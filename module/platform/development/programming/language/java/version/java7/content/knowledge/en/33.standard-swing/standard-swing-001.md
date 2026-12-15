# JLayer and LayerUI in Maintained Swing Desktop Applications

## 1. When Is JLayer Still Valuable?

`javax.swing.JLayer` and `javax.swing.plaf.LayerUI` are official Swing APIs introduced in Java 7 that **still exist and work in modern JDKs** such as Java 17, 21, and 25. In desktop applications built with Swing, they allow adding a presentation layer and receiving event notifications for **an entire UI region composed of multiple components** without having to modify each `JButton`, `JTextField`, or `JPanel` individually.

Practical use cases that remain suitable:
- Drawing highlight borders, warnings, guidance icons, or status overlays above a form.
- Tracking mouse movement, focus, or a group of AWT events within a specific component tree.
- Adding states such as "loading" or "validation required" to an existing UI while preserving its existing structure and listeners.
- Encapsulating reusable UI effects inside a `LayerUI` class.

**Scope limitation:** `JLayer` is a Swing *decoration and event-observation tool*; it is not a separate window, does not automatically lock interaction, and does not replace application-layer validation or authorization rules. This topic uses only capabilities still supported in `java.desktop`, without relying on removed desktop mechanisms.

## 2. How Do the Two Classes Work Together?

Basic model:

```text
JFrame
  └── JLayer<JPanel>                   ← wrapper for a UI region
        ├── view: JPanel               ← actual form and child components
        │     ├── JButton
        │     └── JLabel
        └── UI delegate: LayerUI<JPanel>
              ├── paint(...)           ← draws the additional layer
              ├── installUI(...)       ← registers event types to observe
              ├── process...Event(...) ← receives event notifications
              └── uninstallUI(...)     ← reverts the setup
```

- **`JLayer<V extends Component>`** is a component that wraps a `view`. Create it with `new JLayer<>(view, layerUI)`, or set `view` / `LayerUI` using `setView` / `setUI`. You still add `JLayer` into a Swing layout like a normal `JComponent`.
- **`LayerUI<V extends Component>`** is the object that determines how `JLayer` paints and how it receives event notifications. Subclass it when a custom effect is needed.
- **`paint(Graphics, JComponent)`** is called when `JLayer` paints. Common pattern: call `super.paint(g, c)` to paint the original UI, then paint the overlay. If you omit `super.paint`, the actual content may disappear.
- **`setLayerEventMask(long)`** selects the group of events forwarded to `LayerUI`. By default the mask is `0`, meaning no event notifications are received through this mechanism.
- **`installUI`/`uninstallUI`** are where the event mask is configured and cleaned up. Always call the `super` version to maintain the standard UI delegate lifecycle.

`JLayer` is a `final` class; you neither need to nor can subclass it to decorate a UI. You normally subclass **`LayerUI`** and supply that object to `JLayer`. `JLayer` manages the layout of its `view` and `glassPane` itself; do not install an arbitrary `LayoutManager` directly on `JLayer`.

### How Does JLayer Differ from Similar UI Classes?

| Tool | When to use | Scope |
| --- | --- | --- |
| `JLayer + LayerUI` | Need an overlay or event notifications for an entire existing component region | A component tree wrapped by `JLayer` |
| `JPanel.paintComponent(...)` | You own a panel and only need to paint that panel's own content | That panel itself |
| `JLayeredPane` | Need to arrange real components into layers with overlapping z-order | The `JLayeredPane` region |
| `JRootPane` / `JFrame` glass pane | Need window-level coverage or interaction | The corresponding root pane area |

These tools serve different responsibilities; choose `JLayer` when you want to **attach effects onto existing components** while preserving their logic.

## 3. Java 17+ Example: Overlay and Mouse Movement Tracking

The following program fully demonstrates the key points to learn:

1. Wrap a `JPanel` containing a `JButton` and a `JLabel` with `JLayer<JPanel>`.
2. `PointerLayerUI.paint` draws a semi-transparent blue bar above the form.
3. `installUI` registers `AWTEvent.MOUSE_MOTION_EVENT_MASK`; `processMouseMotionEvent` updates coordinates as the mouse pointer moves across components inside the layer.
4. `JButton` still receives `ActionEvent` normally; the overlay layer only paints and observes.
5. The `--check` mode verifies registering/clearing the event mask **without opening a graphical window**.

Create a file named **`JLayerDemo.java`** in UTF-8:

```java
import java.awt.AWTEvent;
import java.awt.BorderLayout;
import java.awt.Color;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.Point;
import java.awt.event.MouseEvent;
import javax.swing.BorderFactory;
import javax.swing.JButton;
import javax.swing.JComponent;
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.JLayer;
import javax.swing.JPanel;
import javax.swing.SwingUtilities;
import javax.swing.plaf.LayerUI;

public class JLayerDemo {
    private static final class PointerLayerUI extends LayerUI<JPanel> {
        private String caption = "Move mouse inside the frame";

        @Override
        public void paint(Graphics g, JComponent c) {
            super.paint(g, c);
            Graphics2D g2 = (Graphics2D) g.create();
            try {
                g2.setColor(new Color(25, 75, 135, 220));
                g2.fillRoundRect(8, 8, Math.max(1, c.getWidth() - 16), 36, 12, 12);
                g2.setColor(Color.WHITE);
                g2.drawString(caption, 18, 31);
            } finally {
                g2.dispose();
            }
        }

        @Override
        public void installUI(JComponent c) {
            super.installUI(c);
            ((JLayer<?>) c).setLayerEventMask(AWTEvent.MOUSE_MOTION_EVENT_MASK);
        }

        @Override
        public void uninstallUI(JComponent c) {
            ((JLayer<?>) c).setLayerEventMask(0);
            super.uninstallUI(c);
        }

        @Override
        protected void processMouseMotionEvent(
                MouseEvent e, JLayer<? extends JPanel> layer) {
            if (e.getID() == MouseEvent.MOUSE_MOVED
                    || e.getID() == MouseEvent.MOUSE_DRAGGED) {
                Point p = SwingUtilities.convertPoint(
                        e.getComponent(), e.getPoint(), layer);
                caption = "Mouse: x=" + p.x + ", y=" + p.y;
                layer.repaint();
            }
        }
    }

    private static void showWindow() {
        JPanel view = new JPanel(new BorderLayout(12, 12));
        view.setBorder(BorderFactory.createEmptyBorder(56, 16, 16, 16));

        JLabel status = new JLabel("Button inside JLayer still works.");
        JButton button = new JButton("Click me");
        button.addActionListener(e -> status.setText("JButton received ActionEvent."));
        view.add(button, BorderLayout.NORTH);
        view.add(status, BorderLayout.CENTER);

        JLayer<JPanel> layer = new JLayer<>(view, new PointerLayerUI());
        JFrame frame = new JFrame("JLayer + LayerUI");
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        frame.add(layer);
        frame.setSize(430, 225);
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "--check".equals(args[0])) {
            SwingUtilities.invokeAndWait(() -> {
                JLayer<JPanel> layer =
                        new JLayer<>(new JPanel(), new PointerLayerUI());
                System.out.println("Event mask active: "
                        + (layer.getLayerEventMask() == AWTEvent.MOUSE_MOTION_EVENT_MASK));
                layer.setUI(null);
                System.out.println("Event mask cleared: "
                        + (layer.getLayerEventMask() == 0));
            });
        } else {
            SwingUtilities.invokeLater(JLayerDemo::showWindow);
        }
    }
}
```

Compile with JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 JLayerDemo.java
java JLayerDemo --check
```

Output of `--check` (no display required):

```text
Event mask active: true
Event mask cleared: true
```

To view the Swing window, run on a machine with a desktop GUI:

```bash
java JLayerDemo
```

**UI behavior:** the blue bar at the top displays the mouse pointer position within the wrapped region; clicking **Click me** changes `JLabel` to “JButton received ActionEvent.”. GUI mode does not prescribe a fixed stdout string. The `--check` output above is the deterministic stdout that has been verified.

## 4. Exact Explanation of the Example's Lifecycle

### Step 1 — Paint the Original UI First, Then Paint the Overlay

`LayerUI.paint(...)` calls `super.paint(g,c)` first so that `JLayer` and its child components appear normally. Then:
- `(Graphics2D) g.create()` creates a separate copy of the graphics state for the decoration layer.
- The color `new Color(25, 75, 135, 220)` has an alpha of 220/255, creating a translucent effect.
- `fillRoundRect` and `drawString` paint the additional caption area; `dispose()` releases the `Graphics2D` copy without closing the `Graphics` provided by Swing.

Do not store `Graphics` in a field to reuse on a later repaint; each time Swing calls `paint`, it must redraw from the current state. For size-dependent effects, read `c.getWidth()`/`c.getHeight()` during painting instead of assuming a fixed size.

### Step 2 — Enable Only the Right Event Group

`installUI(JComponent c)` is called when `LayerUI` is installed on `JLayer`. The line:

```java
((JLayer<?>) c).setLayerEventMask(AWTEvent.MOUSE_MOTION_EVENT_MASK);
```

registers only mouse move/drag notifications. If you also need mouse press/release events, you can combine `AWTEvent.MOUSE_EVENT_MASK` using the bitwise `|` operator. You should not enable all masks just "in case they are needed."

**Very important condition:** events received by `LayerUI` via `eventDispatched` are forwarded when `JLayer` **is displayable** (part of a realized UI tree). Constructing a `JLayer` in memory is not enough to test receiving real mouse events. Therefore, `--check` mode only verifies the mask configuration and does not pretend to test real mouse interaction.

### Step 3 — Receive Events from Child Components

By default, `LayerUI.eventDispatched(AWTEvent, JLayer)` classifies events and invokes the appropriate `process...Event` methods. For example, override `processMouseMotionEvent` with the exact generic `JLayer<? extends JPanel>`.

A `MouseEvent` originating from `JButton` contains coordinates local to the button, which differ from the layer's coordinates. Therefore:

```java
Point p = SwingUtilities.convertPoint(
        e.getComponent(), e.getPoint(), layer);
```

converts coordinates from the source component to `JLayer` before displaying them. After updating `caption`, call `layer.repaint()` so Swing schedules painting the new overlay. Do not call `paint` directly and do not create a `Graphics` object outside the painting lifecycle just to update mouse coordinates.

### Step 4 — Cleanly Uninstall the UI Delegate

When `LayerUI` is uninstalled or replaced, `uninstallUI` sets the mask to `0` and then calls `super.uninstallUI(c)`. In `--check`, `layer.setUI(null)` is used intentionally to trigger UI delegate removal and demonstrate that the mask is cleared. **Do not clear the UI of a layer in active window use** unless you genuinely want to remove the decoration.

## 5. Practical Rules in Modern Swing

### Keep UI Operations on the Event Dispatch Thread (EDT)

Swing requires most component creation, reading, and state updates to run on the **EDT**. `SwingUtilities.invokeLater(JLayerDemo::showWindow)` creates the window on the EDT; `ActionListener` and mouse event handling also run within AWT/Swing dispatch. Do not block the EDT with network queries, thread sleeps, or large file processing. For long-running work, use `SwingWorker` or an appropriate background mechanism, then update the UI on the EDT.

### A Visible Overlay Does Not Mean Controls Are Locked

A gray layer or spinner drawn by `paint` is only **visual**. It does not automatically block button clicks, text input, or keyboard shortcuts. When you want to block interaction while saving data, you must control `setEnabled(false)` on the relevant buttons/fields or implement an intentional interaction-control mechanism, and restore them upon completion. Do not rely on an overlay to protect business logic.

### State and Reusing LayerUI

In the example, `caption` is private state of **one** `PointerLayerUI` attached to **one** `JLayer`. If a single `LayerUI` with mutable fields is shared across multiple layers, state can interfere across them. For shared UI delegates, design them without mutable state or store state per layer; for stateful UI delegates, usually create a separate instance per layer.

For time-progressing effects, you can use `javax.swing.Timer` to update state and call `repaint` on the EDT. Do not create infinite loops or call `Thread.sleep` inside `paint`.

### Interaction with Look and Feel

`LayerUI` is a custom UI delegate **independent of Look and Feel**; it is not automatically replaced by a new delegate when the system changes Look and Feel like many standard Swing components. If the application allows runtime theme switching, recheck color contrast, fonts, overlay dimensions, and how child components render after the theme update.

### Keep Performance and Observation Scope Reasonable

- Wrap only the region that actually needs the effect. `JLayer` receives events from the entire registered subtree, and excessive repaints can be costly.
- Avoid heavy computation, file access, or network calls in `paint` or `processMouseMotionEvent`; these calls can occur continuously.
- Enable specific masks and clear them when uninstalling the UI; do not retain listeners or references to closed windows.
- When painting, avoid obscuring important content; test with different fonts, small window sizes, scaling/HiDPI, and supported Look and Feels.

## 6. Common Errors and How to Verify

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| GUI opens but underlying view is not visible | Overrode `paint` and forgot `super.paint(g,c)` | Paint the view first, then the overlay |
| Layer does not receive motion events | Mask not registered, wrong group registered, or layer not displayable | `setLayerEventMask(AWTEvent.MOUSE_MOTION_EVENT_MASK)` in `installUI` and test with a real window |
| Wrong pointer coordinates when hovering a child button | `e.getPoint()` is in the source component's coordinates | Use `SwingUtilities.convertPoint(..., layer)` |
| Overlay label does not update | Modified field without requesting repaint | Call `layer.repaint()` after updating state |
| Button still receives clicks underneath the overlay | Painting only changes visuals | Disable controls or design dedicated interaction control |
| Child components lag when moving mouse | Heavy work or repainting the whole region too frequently | Keep callbacks short, limit repaint region when needed |
| Mask remains active after replacing UI | Missing cleanup in `uninstallUI` | Reset mask to `0`, call `super.uninstallUI` |
| Overlays of multiple regions show wrong state | Sharing one stateful `LayerUI` across multiple layers | Create separate instances or make it stateless |

**Manual test plan for windowed mode:**

1. Run `java JLayerDemo` and confirm the blue title bar and form content are visible.
2. Move the mouse over the background, button, and label; the coordinates in the blue bar must change.
3. Click **Click me** and verify the label text changes, proving the overlay does not intercept `ActionEvent`.
4. Resize the window and observe that the overlay redraws to match the current width.
5. Run `java JLayerDemo --check` and confirm both lines output `true`.

## 7. Key Takeaways

- In maintained Swing desktop applications, `JLayer` remains the official way to **wrap a component region**, while `LayerUI` adds **painting** and **event notifications** for that region.
- Call `super.paint` before drawing additions; create and dispose the `Graphics2D` copy carefully.
- Events are received only when the appropriate mask is registered; event delivery requires `JLayer` to be displayable, and the mask must be cleared in `uninstallUI`.
- Swing UIs operate on the EDT; use `repaint` to update visuals, and use listeners and component state to control interaction.
- Overlays do not replace listeners, validation, or interaction-blocking mechanisms; design each feature for its intended purpose.

### Official Supported APIs

- [Java SE 25: `javax.swing.JLayer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/JLayer.html)
- [Java SE 25: `javax.swing.plaf.LayerUI`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/plaf/LayerUI.html)
- [Java SE 25: `javax.swing.SwingUtilities`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/SwingUtilities.html)
