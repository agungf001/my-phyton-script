import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, RadioButtons
from matplotlib.ticker import ScalarFormatter
from matplotlib.animation import FuncAnimation
import sys, os

# --- Beep function (single beep) ---
def beep():
    try:
        if sys.platform.startswith("win"):
            import winsound
            winsound.Beep(1000, 200)
        else:
            os.system("printf '\a'")
    except:
        pass

# --- IEC Curve Parameters (without Definite Time) ---
curve_params = {
    "Normal Inv": (0.14, 0.02),
    "Very Inv": (13.5, 1.0),
    "Extremely Inv": (80.0, 2.0)
}

# Initial settings
pickup_init, TMS_init = 1050.0, 0.28  # TMS 0.28, Pickup 1050
I_initial_init, Tau_init = 10000.0, 0.8  # Inrush 10000, Tau 0.8

# Time axis for inrush (increased resolution)
t_inrush = np.linspace(0, 10, 10000)  # Increase number of points for higher resolution
dt = t_inrush[1] - t_inrush[0]

# Current axis
I = np.logspace(1, 5, 500)

# --- IEC curve calculation ---
def calc_curve(TMS, pickup, mode):
    alpha, beta = curve_params[mode]
    M = I / pickup
    t = np.where(M > 1, TMS * (alpha / (M**beta - 1)), np.inf)
    I_flat = 20 * pickup
    t_flat = np.min(t[I <= I_flat])
    t = np.where(I >= I_flat, t_flat, t)
    return t, I_flat, t_flat

# --- Plot setup ---
fig, ax = plt.subplots(figsize=(10, 6))
plt.subplots_adjust(left=0.35, bottom=0.25)  # Increased left margin

t_curve, I_flat, t_flat = calc_curve(TMS_init, pickup_init, "Normal Inv")
[line] = ax.plot(I, t_curve, 'b-', lw=2, label="IEC Normal Inv")

I_inrush = I_initial_init * np.exp(-t_inrush / Tau_init)
[inrush_line] = ax.plot(I_inrush, t_inrush, 'm--', lw=2, label="Inrush")
[trip_marker] = ax.plot([], [], 'ro', markersize=10, label="Trip Point")

ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlim(10, 100000); ax.set_ylim(0.01, 100)
ax.set_xlabel("Current (A)"); ax.set_ylabel("Time (s)")
ax.set_title("Relay Operating Time Calculator due to Transformer Inrush Current")
ax.xaxis.set_major_formatter(ScalarFormatter())
ax.yaxis.set_major_formatter(ScalarFormatter())
ax.grid(True, which="both", ls="-", color="green", alpha=0.3)
ax.legend()

# --- Sliders at bottom ---
axcolor = 'lightgoldenrodyellow'
slider_tms = Slider(plt.axes([0.25, 0.18, 0.65, 0.03], fc=axcolor),
                    'TMS', 0.05, 10.0, valinit=TMS_init, valstep=0.01)
slider_pickup = Slider(plt.axes([0.25, 0.13, 0.65, 0.03], fc=axcolor),
                       'Pickup (A)', 100, 5000, valinit=pickup_init, valstep=10)
slider_iinit = Slider(plt.axes([0.25, 0.08, 0.65, 0.03], fc=axcolor),
                      'Peak Inrush Current (A)', 100, 10000, valinit=I_initial_init, valstep=10)
slider_tau = Slider(plt.axes([0.25, 0.03, 0.65, 0.03], fc=axcolor),
                    'Inrush Time Constant (s)', 0.1, 3.0, valinit=Tau_init, valstep=0.1)

# --- Relay curve selection at left (only IEC curves) ---
rax = plt.axes([0.05, 0.3, 0.15, 0.25], facecolor=axcolor)
radio = RadioButtons(rax, ["Normal Inv", "Very Inv", "Extremely Inv"])
rax.set_title("IEC Relay Curves:")

# --- Yellow box for trip status (reduced length) ---
ax_status = plt.axes([0.05, 0.11, 0.12, 0.08], facecolor="lightgoldenrodyellow")  # Reduced height to 0.08
ax_status.set_aspect("equal", adjustable="box")
ax_status.axis("off")

# --- Trip circle outside the yellow box (moved position to the right and upwards) ---
circle_ax = plt.axes([0.05 + 0.01, 0.05 + 0.02, 0.06, 0.06], facecolor='none')  # Moved position 1 cm right and 2 cm up
circle_ax.set_aspect("equal", adjustable="box")
circle_ax.axis("off")
status_circle = plt.Circle((0.5, 0.5), 0.5, color="green", transform=circle_ax.transAxes)
circle_ax.add_patch(status_circle)

# Text label below the circle (no change in position)
status_text = circle_ax.text(0.5, -0.2, "No Trip", ha="center", va="center",
                             transform=circle_ax.transAxes, fontsize=9)

# --- Display Trip Time --- 
# Adding a label for the trip time, moved further to the left (outside the plot area)
trip_time_label = ax.text(-0.5, 0.05, "Relay Tripping Time: N/A", transform=ax.transAxes,
                          fontsize=10, verticalalignment='top', horizontalalignment='left', color='blue')

trip_state = {"flag": False, "blink": False, "trip_time": None}

# --- Update function ---
def update(val):
    TMS, pickup = slider_tms.val, slider_pickup.val
    I_init, Tau = slider_iinit.val, slider_tau.val  # No division by sqrt(2) here
    mode = radio.value_selected

    t_curve, I_flat, t_flat = calc_curve(TMS, pickup, mode)
    line.set_ydata(t_curve); line.set_label(f"IEC {mode}")

    I_inrush = I_init * np.exp(-t_inrush / Tau)
    inrush_line.set_xdata(I_inrush)

    energy = 0; trip_time = None; trip_current = None
    for ti, Ii in zip(t_inrush, I_inrush):
        if Ii >= pickup:
            T_oper = np.interp(Ii, I, t_curve)
            if T_oper > 0 and np.isfinite(T_oper):
                energy += (dt / T_oper)
            if energy >= 1.0:
                trip_time, trip_current = ti, Ii
                break

    if trip_time is not None:
        trip_marker.set_data([trip_current], [trip_time])
        trip_state["trip_time"] = trip_time
        if not trip_state["flag"]:
            beep()
        trip_state["flag"] = True
    else:
        trip_marker.set_data([], [])
        trip_state["flag"] = False
        trip_state["trip_time"] = None

    # Update the Trip Time Label
    if trip_state["trip_time"] is not None:
        trip_time_label.set_text(f"Relay Tripping Time: {trip_state['trip_time']:.3f} s")
    else:
        trip_time_label.set_text("Relay Tripping Time: N/A")
    
    ax.legend(loc="upper right")
    fig.canvas.draw_idle()

# --- Blinking animation ---
def animate(frame):
    if trip_state["flag"]:
        trip_state["blink"] = not trip_state["blink"]
        color = "red" if trip_state["blink"] else "white"
        text = "TRIPPED" if trip_state["blink"] else ""
        status_circle.set_facecolor(color)
        status_text.set_text(text)
    else:
        status_circle.set_facecolor("green")
        status_text.set_text("No Trip")
    return status_circle, status_text

# --- Connect sliders & radio ---
for s in [slider_tms, slider_pickup, slider_iinit, slider_tau]:
    s.on_changed(update)
radio.on_clicked(update)

ani = FuncAnimation(fig, animate, interval=300)
plt.show()

