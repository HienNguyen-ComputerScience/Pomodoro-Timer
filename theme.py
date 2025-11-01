import customtkinter as ctk

# ============================================================
# APPEARANCE & COLOR PALETTE (Inspired by your image)
# ============================================================
ctk.set_appearance_mode("dark")

COLORS = {
    # Core layers
    "bg": "#181C14",          # dark olive-black
    "surface": "#3C3D37",     # muted charcoal-green
    "border": "#2E2F29",      # subtle border (darker shade of surface)

    # Accents (muted, natural tones)
    "accent_pomodoro": "#697565",   # mossy gray-green
    "accent_break": "#8A9980",      # softer green for breaks
    "accent_long": "#A4B093",       # pale sage accent for long breaks

    # Text & progress
    "text_primary": "#ECDFCC",      # cream (warm, soft)
    "text_secondary": "#B8B3A9",    # desaturated beige-gray
    "progress_bg": "#2B2D26",       # darker muted background
}

# ============================================================
# FONTS (Default System Fonts)
# ============================================================
FONT_TITLE = ("Segoe UI", 26, "bold")
FONT_UI = ("Segoe UI", 14)
FONT_UI_BOLD = ("Segoe UI", 14, "bold")
FONT_LABEL = ("Segoe UI", 12)
FONT_TIMER = ("Consolas", 88, "bold")

# ============================================================
# THEME HELPERS
# ============================================================
def apply_theme(widget):
    """Apply background theme color."""
    widget.configure(fg_color=COLORS["bg"])

def style_card(widget):
    """Style for main content frames (cards)."""
    widget.configure(
        corner_radius=20,
        fg_color=COLORS["surface"],
        border_width=1,
        border_color=COLORS["border"],
    )

def style_button(widget, color="accent_pomodoro"):
    """Unified button style (muted tones, no hover tint)."""
    widget.configure(
        fg_color=COLORS[color],
        hover_color=COLORS[color],  # 👈 prevents blue tint on hover
        corner_radius=15,
        height=50,
        font=FONT_UI_BOLD,
        text_color=COLORS["text_primary"],
    )
