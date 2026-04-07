close all; clear; clc;
FileName = "Fire.csv";
data = readtable(FileName);

% Extract Time and Pressure columns
t = data.(1);
tank = data.(2);
GSE = data.(3);
Chamber = data.(4);
Thrust = data.(8);

% =========================================================
% --- Graph plotting boundaries (chop the graph) ---
% =========================================================
plot_t_start = 650; % Set the start time for your graph view
plot_t_end   = 750; % Set the end time for your graph view

% Smooth all three datasets so they look clean on the graph
tank_smoothed = smoothdata(tank, 'gaussian', 15);
GSE_smoothed = smoothdata(GSE, 'gaussian', 15);
Chamber_smoothed = smoothdata(Chamber, 'gaussian', 15);

% =========================================================
% --- Calculate Average Derivative in a Set Region (Tank) ---
% =========================================================
% We'll keep this calculation for the 'tank' data in the console
dt = diff(t);
dp_dt = diff(tank_smoothed) ./ dt;
t_diff = t(1:end-1); 

t_start = 500;  
t_end   = 2000; 

region_indices = (t_diff >= t_start) & (t_diff <= t_end);
avg_derivative = mean(dp_dt(region_indices));

fprintf('The average derivative of the tank between %.2f s and %.2f s is: %.4f PSI/s\n', ...
    t_start, t_end, avg_derivative);

% =========================================================
% --- Plotting ---
% =========================================================
figure;

% Plot all three smoothed pressures
subplot(2,1,1);
hold on;

plot(t, tank_smoothed, 'b', 'LineWidth', 1.5, 'DisplayName', 'Tank'); 
plot(t, GSE_smoothed, 'r', 'LineWidth', 1.5, 'DisplayName', 'GSE'); 
plot(t, Chamber_smoothed, 'g', 'LineWidth', 1.5, 'DisplayName', 'Chamber'); 

% Draw vertical dashed lines to show the derivative calculation boundaries
% (You can delete these two lines if you don't want them on the new graph)
xline(t_start, 'k--', 'HandleVisibility', 'off');
xline(t_end, 'k--', 'HandleVisibility', 'off');

% Apply the x-axis limits to chop the graph
xlim([plot_t_start, plot_t_end]); 

xlabel('Time (s)');
ylabel('Pressure (PSI)');
title(['Pressures']);
legend('Location', 'best');
grid on;
hold off;

subplot(2,1,2);
plot(t, Thrust, 'g', 'LineWidth', 1.5, 'DisplayName', 'Thrust'); 

xline(t_start, 'k--', 'HandleVisibility', 'off');
xline(t_end, 'k--', 'HandleVisibility', 'off');
xlabel('Time (s)');
ylabel('Thrust (Kg)');

% Apply the x-axis limits to chop the graph
xlim([plot_t_start, plot_t_end]); 
