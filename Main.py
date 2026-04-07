import sys
import csv
import os
from datetime import datetime
from collections import deque
import matplotlib.pyplot as plt
from matplotlib.widgets import Button
import matplotlib.animation as animation
import numpy as np
from labjack import ljm

# Ensure data directory exists
try:
    os.mkdir(".//data")
except OSError:
    pass

# --- Configuration ---
# AIN0=Tank, AIN1=GSE, AIN2=Chamber, AIN3=FuelInlet, AIN4=Thrust, AIN6=NoxInlet
ANALOG_INPUT_CHANNELS = ["AIN0", "AIN1", "AIN2", "AIN3", "AIN4", "AIN6"] 
TIME_WINDOW_S = 30
ANIMATION_INTERVAL_MS = 20
PLOT_HISTORY_SIZE = int(TIME_WINDOW_S * 1000 / ANIMATION_INTERVAL_MS)

# --- Delta Configuration ---
DELTA_WINDOW_S = 5
DELTA_SAMPLES = int(DELTA_WINDOW_S * 1000 / ANIMATION_INTERVAL_MS)
DELTA_SAMPLES = min(DELTA_SAMPLES, PLOT_HISTORY_SIZE)

# --- Filter Configuration ---
FILTER_WINDOW_SAMPLES = 10  # 10 samples * 20ms = 200ms rolling window

# --- Global variables for storing data and managing recording ---
x_vals = np.linspace(0, TIME_WINDOW_S, PLOT_HISTORY_SIZE)
data_tank = [0.0] * PLOT_HISTORY_SIZE
data_gse = [0.0] * PLOT_HISTORY_SIZE
data_chamber = [0.0] * PLOT_HISTORY_SIZE
data_fuelinlet = [0.0] * PLOT_HISTORY_SIZE
data_noxinlet = [0.0] * PLOT_HISTORY_SIZE
data_thrust = [0.0] * PLOT_HISTORY_SIZE

# Buffers for the rolling average filter
buffer_tank = deque([0.0] * FILTER_WINDOW_SAMPLES, maxlen=FILTER_WINDOW_SAMPLES)
buffer_gse = deque([0.0] * FILTER_WINDOW_SAMPLES, maxlen=FILTER_WINDOW_SAMPLES)
buffer_chamber = deque([0.0] * FILTER_WINDOW_SAMPLES, maxlen=FILTER_WINDOW_SAMPLES)
buffer_fuelinlet = deque([0.0] * FILTER_WINDOW_SAMPLES, maxlen=FILTER_WINDOW_SAMPLES)
buffer_noxinlet = deque([0.0] * FILTER_WINDOW_SAMPLES, maxlen=FILTER_WINDOW_SAMPLES)
buffer_thrust = deque([0.0] * FILTER_WINDOW_SAMPLES, maxlen=FILTER_WINDOW_SAMPLES)

# --- Load Cell Calibration Data ---
LC_zero = 5.96 * (5/12) #v
LC_calWeight = 47.5 #kg
LC_calVoltage = 6.73 * (5/12) #v
LC_slope = LC_calWeight / (LC_calVoltage - LC_zero)

# Flags
is_recording = False
csv_file = None
csv_writer = None
recording_start_time = None

# --- Function to initialize and open the LabJack device ---
def initialize_labjack():
    try:
        handle = ljm.openS("T7", "ANY", "ANY")
        info = ljm.getHandleInfo(handle)
        print(f"Successfully connected to LabJack T7 (or T7-Pro).")
        print(f"Device type: {info[0]}, Connection type: {info[1]}")
        print(f"Serial number: {info[2]}, IP address: {ljm.numberToIP(info[3])}, Port: {info[4]}\n")
        return handle
    except ljm.LJMError as e:
        print(f"Failed to connect to LabJack T7/T7-Pro: {e}")
        sys.exit(1)

# --- Initialize LabJack ---
handle = initialize_labjack()

# --- Set up the plot ---
fig, (ax1, ax2) = plt.subplots(nrows=2, ncols=1, figsize=(10, 10))
plt.subplots_adjust(bottom=0.15, hspace=0.3)
fig.suptitle('Real-Time LabJack T7/T7-Pro Data Acquisition', fontsize=16)

# --- Main Plot Configuration (Pressure) ---
ax1.set_title('Pressure Transducers')
ax1.set_ylabel('Pressure (PSI)')
ax1.set_xlabel('Time (s)')
ax1.grid(True)
ax1.set_ylim(0, 2000) 
ax1.set_xlim(0, TIME_WINDOW_S)

# Add the 1500 PSI Redline
ax1.axhline(y=700, color='red', linestyle='--', linewidth=2, label='1500 PSI Limit')

# Plot lines for AIN0 through AIN3 and AIN6
line_tank, = ax1.plot([], [], 'b-', markersize=3, label='Tank')
line_gse, = ax1.plot([], [], 'g-', markersize=3, label='GSE')
line_chamber, = ax1.plot([], [], 'm-', markersize=3, label='Chamber')
line_fuelinlet, = ax1.plot([], [], 'c-', markersize=3, label='FuelInlet')
line_noxinlet, = ax1.plot([], [], color='orange', linestyle='-', markersize=3, label='NoxInlet')

ax1.legend(loc='upper right')

# Display text for the channels and 5s change
text1 = ax1.text(0.02, 0.98, '', transform=ax1.transAxes, va='top', ha='left',
                 bbox=dict(boxstyle='round,pad=0.5', fc='wheat', alpha=0.5))

# --- Second Plot Configuration (Thrust) ---
ax2.set_title('Thrust Load Cell')
ax2.set_ylabel('Thrust (lbs)')
ax2.set_xlabel('Time (s)')
ax2.grid(True)
ax2.set_ylim(0, 1000) 
ax2.set_xlim(0, TIME_WINDOW_S)

# Plot line for AIN4
line_thrust, = ax2.plot([], [], 'r-', markersize=3, label='Thrust')
ax2.legend(loc='upper right')

# Display text for the thrust channel
text2 = ax2.text(0.02, 0.98, '', transform=ax2.transAxes, va='top', ha='left',
                 bbox=dict(boxstyle='round,pad=0.5', fc='wheat', alpha=0.5))

# --- Button Callback Functions ---
def start_recording(event):
    global is_recording, csv_file, csv_writer, recording_start_time
    if not is_recording:
        is_recording = True
        recording_start_time = datetime.now()
        script_dir = os.path.dirname(os.path.abspath(__file__))
        file_basename = f"\\data\\labjack_data_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.csv"
        filename = os.path.join(script_dir, file_basename)
        
        csv_file = open(filename, 'w', newline='')
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow([
            'Elapsed Time (s)', 'Tank Pressure (PSI)', 'GSE Pressure (PSI)', 
            'Chamber Pressure (PSI)', 'FuelInlet Pressure (PSI)', 'NoxInlet Pressure (PSI)', 'Thrust (lbs)'
        ])
        print(f"Started recording data to {filename}")
        btn_start.color = 'lightcoral'
        btn_stop.color = 'lightgoldenrodyellow'

def stop_recording(event):
    global is_recording, csv_file, recording_start_time
    if is_recording:
        is_recording = False
        recording_start_time = None
        if csv_file:
            csv_file.close()
        print("Stopped recording data.")
        btn_start.color = 'lightgoldenrodyellow'
        btn_stop.color = 'lightcoral'

# --- Add Buttons to the Plot ---
ax_start = plt.axes([0.7, 0.05, 0.1, 0.05])
btn_start = Button(ax_start, 'Start', color='lightgoldenrodyellow')
btn_start.on_clicked(start_recording)

ax_stop = plt.axes([0.81, 0.05, 0.1, 0.05])
btn_stop = Button(ax_stop, 'Stop', color='lightcoral')
btn_stop.on_clicked(stop_recording)

# --- Animation update function ---
def update(frame):
    try:
        results = ljm.eReadNames(handle, len(ANALOG_INPUT_CHANNELS), ANALOG_INPUT_CHANNELS)
        
        v_tank, v_gse, v_chamber = results[0], results[1], results[2]
        v_fuelinlet, v_thrust, v_noxinlet = results[3], results[4], results[5]
        
        # Raw Pressure calculation
        raw_tank = (v_tank - 0.5) / 4 * 1500
        raw_gse = (v_gse - 0.5) / 4 * 2000
        raw_chamber = (v_chamber - 0.5) / 4 * 2000 
        raw_fuelinlet = (v_fuelinlet - 0.5) / 4 * 2000
        raw_noxinlet = (v_noxinlet - 0.5) / 4 * 2000

        # Raw Thrust calculation
        raw_t = v_thrust / 5 * 1000 #lbs

        # --- Rolling Average Filter ---
        buffer_tank.append(raw_tank)
        buffer_gse.append(raw_gse)
        buffer_chamber.append(raw_chamber)
        buffer_fuelinlet.append(raw_fuelinlet)
        buffer_noxinlet.append(raw_noxinlet)
        buffer_thrust.append(raw_t)
        
        filt_tank = sum(buffer_tank) / len(buffer_tank)
        filt_gse = sum(buffer_gse) / len(buffer_gse)
        filt_chamber = sum(buffer_chamber) / len(buffer_chamber)
        filt_fuelinlet = sum(buffer_fuelinlet) / len(buffer_fuelinlet)
        filt_noxinlet = sum(buffer_noxinlet) / len(buffer_noxinlet)
        filt_thrust = sum(buffer_thrust) / len(buffer_thrust)

        # Update data lists for the plot
        data_tank.pop(0)
        data_tank.append(filt_tank)
        
        data_gse.pop(0)
        data_gse.append(filt_gse)
        
        data_chamber.pop(0)
        data_chamber.append(filt_chamber)
        
        data_fuelinlet.pop(0)
        data_fuelinlet.append(filt_fuelinlet)
        
        data_noxinlet.pop(0)
        data_noxinlet.append(filt_noxinlet)
        
        data_thrust.pop(0)
        data_thrust.append(filt_thrust)
        
        # --- Calculate 5-second Change ---
        d5_tank = data_tank[-1] - data_tank[-DELTA_SAMPLES]
        d5_gse = data_gse[-1] - data_gse[-DELTA_SAMPLES]
        d5_chamber = data_chamber[-1] - data_chamber[-DELTA_SAMPLES]
        d5_fuelinlet = data_fuelinlet[-1] - data_fuelinlet[-DELTA_SAMPLES]
        d5_noxinlet = data_noxinlet[-1] - data_noxinlet[-DELTA_SAMPLES]

        # Update plot lines
        line_tank.set_data(x_vals, data_tank)
        line_gse.set_data(x_vals, data_gse)
        line_chamber.set_data(x_vals, data_chamber)
        line_fuelinlet.set_data(x_vals, data_fuelinlet)
        line_noxinlet.set_data(x_vals, data_noxinlet)
        line_thrust.set_data(x_vals, data_thrust)

        # Update display text
        display_str1 = (f'Tank:    {filt_tank:7.2f} PSI  (\u03945s: {d5_tank:+7.2f})\n'
                        f'GSE:     {filt_gse:7.2f} PSI  (\u03945s: {d5_gse:+7.2f})\n'
                        f'Chamber: {filt_chamber:7.2f} PSI  (\u03945s: {d5_chamber:+7.2f})\n'
                        f'Fuel:    {filt_fuelinlet:7.2f} PSI  (\u03945s: {d5_fuelinlet:+7.2f})\n'
                        f'Nox:     {filt_noxinlet:7.2f} PSI  (\u03945s: {d5_noxinlet:+7.2f})')
        text1.set_text(display_str1)
        
        display_str2 = (f'Thrust: {filt_thrust:7.2f} (lbs)')
        text2.set_text(display_str2)

        # Record filtered channels to CSV
        if is_recording and csv_writer and recording_start_time:
            elapsed_time = (datetime.now() - recording_start_time).total_seconds()
            csv_writer.writerow([
                f'{elapsed_time:.6f}', f'{filt_tank:.6f}', f'{filt_gse:.6f}', 
                f'{filt_chamber:.6f}', f'{filt_fuelinlet:.6f}', f'{filt_noxinlet:.6f}', f'{filt_thrust:.6f}'
            ])
        
        return line_tank, line_gse, line_chamber, line_fuelinlet, line_noxinlet, line_thrust, text1, text2

    except ljm.LJMError as e:
        print(f"LJM Error: {e}", file=sys.stderr)
        return line_tank, line_gse, line_chamber, line_fuelinlet, line_noxinlet, line_thrust, text1, text2
    except Exception as e:
        print(f"An unexpected error occurred: {e}", file=sys.stderr)
        return line_tank, line_gse, line_chamber, line_fuelinlet, line_noxinlet, line_thrust, text1, text2

# --- Create and start the animation ---
ani = animation.FuncAnimation(fig, update,
                              interval=ANIMATION_INTERVAL_MS,
                              blit=True,
                              save_count=50)

# --- Show the plot ---
try:
    plt.show()
finally:
    if is_recording:
        stop_recording(None)
    print("\nClosing LabJack connection.")
    ljm.close(handle)
