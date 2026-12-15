# Tracking Events Within a Decoration Layer Using Swing `JLayer` and `LayerUI`

**Topic:** Standard Swing  
**Lesson:** Tracking events within a decoration layer  
**Environment:** Java 17+ (the `java.desktop` API remains present in modern JDK releases).

When you want to paint effects or observe mouse actions across **a group of Swing components** (for example, a form with buttons, text fields, and lists), you can wrap that group with `javax.swing.JLayer`. `JLayer` uses a `javax.swing.plaf.LayerUI` object to manage decoration and receive event notifications from **the layer itself and its child components**. This allows tracking events within the observed UI region without attaching a separate `MouseListener` to each button or input field.

This is a still-supported Swing mechanism useful for instructional overlays, cursor-tracking effects, highlighting interactive regions, local interaction telemetry, and auxiliary UI behaviors. `JLayer` **is not an application-wide logging system** and by default **is not registered to receive any event types**.

## 1. Structure and Event Processing Flow

`JLayer<V>` wraps a `view` component of type `V extends Component`; `LayerUI<V>` is the delegate responsible for painting and handling notifications. `JLayer` also has its own `glassPane`, though you do not need a custom glass pane if the goal is simply observing events and painting an overlay.

Typical flow:

1. Create a `view` containing real components, such as a `JPanel` holding `JButton` and `JTextField`.
2. Create a `LayerUI` and wrap it with `new JLayer<>(view, layerUI)`.
3. In `LayerUI.installUI(JComponent)`, enable **only the required event group** via `layer.setLayerEventMask(mask)`.
4. While `JLayer` is **displayable**, matching AWT events originating within the layer and its child components are forwarded to `LayerUI.eventDispatched(AWTEvent, JLayer)`.
5. The default `LayerUI.eventDispatched` implementation dispatches further by event type to `processMouseEvent`, `processMouseMotionEvent`, `processMouseWheelEvent`, `processKeyEvent`, etc. You typically override the corresponding specialized method.
6. When overlay state changes, call `layer.repaint()`; Swing repaints via `LayerUI.paint(Graphics, JComponent)`.
7. In `uninstallUI`, clear the mask with `setLayerEventMask(0)` and call `super.uninstallUI(c)`.

`JLayer` only observes events matching the **registered mask**. It does not replace child components' event handling: buttons still receive clicks and run their `ActionListener`s normally when the layer only observes. However, code in `LayerUI` can alter events if it explicitly calls `consume()` or intervenes via the glass pane; that must be an intentional decision.

## 2. Choosing the Right Event Mask

`JLayer.setLayerEventMask(long)` accepts the bit masks declared in `java.awt.AWTEvent`. Combine multiple masks using the bitwise OR operator `|`.

| Observation Goal | Mask to Enable | Callback Typically Overridden |
|---|---|---|
| Press, release, click, enter/exit a component | `AWTEvent.MOUSE_EVENT_MASK` | `processMouseEvent` |
| Mouse movement or dragging | `AWTEvent.MOUSE_MOTION_EVENT_MASK` | `processMouseMotionEvent` |
| Mouse wheel scrolling | `AWTEvent.MOUSE_WHEEL_EVENT_MASK` | `processMouseWheelEvent` |
| Keys while a component has focus | `AWTEvent.KEY_EVENT_MASK` | `processKeyEvent` |
| Focus gained/lost | `AWTEvent.FOCUS_EVENT_MASK` | `processFocusEvent` |
| Component visibility, size, position state | `AWTEvent.COMPONENT_EVENT_MASK` | `processComponentEvent` |
| Hierarchy changes | `AWTEvent.HIERARCHY_EVENT_MASK` | `processHierarchyEvent` |
| Input method (complex language input) | `AWTEvent.INPUT_METHOD_EVENT_MASK` | `processInputMethodEvent` |

**Scope notes:**

- `MOUSE_EVENT_MASK` **does not include** `MOUSE_MOTION_EVENT_MASK` or `MOUSE_WHEEL_EVENT_MASK`; to observe all three types, all of them must be enabled.
- `KEY_EVENT_MASK` only receives keyboard events **actually generated** inside the layer's region; it does not guarantee the layer sees every key. Events also depend on focus, the target component, and Swing's input mechanism. For shortcuts and control keys, prefer `InputMap`/`ActionMap` and proper key bindings instead of relying on capturing `KeyEvent` at the layer.
- Callbacks are triggered by events originating on **child components** as well as on `JLayer` itself. For example, pressing the mouse on a `JButton` produces an event whose `e.getComponent()` is that `JButton`.
- Do not override `eventDispatched` alongside `process...Event` methods and skip calling `super.eventDispatched(e, layer)`: if you completely replace default dispatching, the specialized callbacks will no longer be invoked automatically.
- `JLayer` must have a `LayerUI` and be `displayable` for actual AWT dispatch to work. Instantiating objects in a headless environment can only test configuration/lifecycle and **cannot verify real GUI event flow**.

## 3. Common Pitfalls: Event Coordinates and UI Lifecycle

`MouseEvent.getPoint()` is always interpreted in the **source component's coordinate system**. If the overlay paints onto the layer, coordinates must be converted to `JLayer`'s coordinate system:

```java
Point p = SwingUtilities.convertPoint(e.getComponent(), e.getPoint(), layer);
```

This is an **illustrative snippet inside a callback**: `e` is a `MouseEvent`; `layer` is the `JLayer<? extends JPanel>` parameter passed to the callback. Do not use `e.getX()`/`e.getY()` directly to paint on the layer when the event source may be a button positioned elsewhere inside the panel.

**Lifecycle:** enable masks in `installUI`, and reset the mask to `0` in `uninstallUI`. When replacing `LayerUI` or releasing a view, clearing the mask avoids keeping unwanted tracking active. Do not also call `addMouseListener` on every child component if `LayerUI` is already used for that scope. Do not attempt `layer.add(button)`; `JLayer` manages its content through `setView(...)` or the constructor.

**Decoration painting:** override `paint`, call `super.paint(g, c)` so the original components remain visible, then use `Graphics2D copy = (Graphics2D) g.create()` to draw the overlay. Ensure `copy.dispose()` in `finally`; do not retain `Graphics` across repaints. Only update state in callbacks; do not build new UI or perform heavy I/O inside `paint`.

## 4. Complete Example: Tracking Mouse Presses and Movement Across a Panel

The program below:

- Wraps a `JPanel` containing two buttons with `JLayer<JPanel>`.
- `MonitorUI` registers only **mouse** and **mouse motion**.
- When the user **presses** the mouse on any component inside the layer, increments a counter and displays the event source class name on the overlay.
- When moving or dragging the mouse, draws a circle at the coordinates converted to the layer's coordinate system.
- The `Save` button still has its own `ActionListener` to demonstrate observation without blocking original behavior.
- Includes a `--self-test` mode to verify enabling and clearing masks without opening a window.

Create **`LayerEventMonitorDemo.java`** and save as UTF-8:

```java
import java.awt.AWTEvent;
import java.awt.Color;
import java.awt.Dimension;
import java.awt.FlowLayout;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.Point;
import java.awt.event.MouseEvent;
import javax.swing.JButton;
import javax.swing.JComponent;
import javax.swing.JFrame;
import javax.swing.JLayer;
import javax.swing.JPanel;
import javax.swing.SwingUtilities;
import javax.swing.WindowConstants;
import javax.swing.plaf.LayerUI;

public class LayerEventMonitorDemo {
    static final class MonitorUI extends LayerUI<JPanel> {
        private int presses;
        private Point pointer;
        private String message = "No mouse press events yet";

        @Override
        public void installUI(JComponent c) {
            super.installUI(c);
            ((JLayer<?>) c).setLayerEventMask(
                AWTEvent.MOUSE_EVENT_MASK | AWTEvent.MOUSE_MOTION_EVENT_MASK
            );
        }

        @Override
        public void uninstallUI(JComponent c) {
            ((JLayer<?>) c).setLayerEventMask(0);
            super.uninstallUI(c);
        }

        @Override
        protected void processMouseEvent(
                MouseEvent e, JLayer<? extends JPanel> layer) {
            if (e.getID() == MouseEvent.MOUSE_PRESSED) {
                presses++;
                pointer = SwingUtilities.convertPoint(
                    e.getComponent(), e.getPoint(), layer
                );
                message = "Press #" + presses + " on " +
                          e.getComponent().getClass().getSimpleName();
                layer.repaint();
            }
        }

        @Override
        protected void processMouseMotionEvent(
                MouseEvent e, JLayer<? extends JPanel> layer) {
            if (e.getID() == MouseEvent.MOUSE_MOVED ||
                e.getID() == MouseEvent.MOUSE_DRAGGED) {
                pointer = SwingUtilities.convertPoint(
                    e.getComponent(), e.getPoint(), layer
                );
                layer.repaint();
            }
        }

        @Override
        public void paint(Graphics g, JComponent c) {
            super.paint(g, c);
            Graphics2D g2 = (Graphics2D) g.create();
            try {
                g2.setColor(new Color(24, 49, 82, 220));
                g2.fillRoundRect(8, 8, 350, 30, 10, 10);
                g2.setColor(Color.WHITE);
                g2.drawString(message, 16, 28);

                if (pointer != null) {
                    g2.setColor(new Color(0, 150, 240, 190));
                    g2.drawOval(pointer.x - 12, pointer.y - 12, 24, 24);
                }
            } finally {
                g2.dispose();
            }
        }
    }

    private static JFrame createFrame() {
        JPanel view = new JPanel(new FlowLayout(FlowLayout.CENTER, 20, 68));
        JButton save = new JButton("Save");
        save.addActionListener(e -> System.out.println("Action: Save"));
        view.add(save);
        view.add(new JButton("Cancel"));
        view.setPreferredSize(new Dimension(440, 200));

        JLayer<JPanel> layer = new JLayer<>(view, new MonitorUI());
        JFrame frame = new JFrame("JLayer event monitor");
        frame.setDefaultCloseOperation(WindowConstants.EXIT_ON_CLOSE);
        frame.setContentPane(layer);
        frame.pack();
        frame.setLocationRelativeTo(null);
        return frame;
    }

    private static void selfTest() {
        JLayer<JPanel> layer = new JLayer<>(new JPanel(), new MonitorUI());
        long expected = AWTEvent.MOUSE_EVENT_MASK |
                        AWTEvent.MOUSE_MOTION_EVENT_MASK;

        if (layer.getLayerEventMask() != expected) {
            throw new AssertionError("missing mouse event masks");
        }
        layer.setUI(null); // invokes uninstallUI, clears mask
        if (layer.getLayerEventMask() != 0) {
            throw new AssertionError("mask was not removed");
        }
        System.out.println("SELF_TEST_OK");
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "--self-test".equals(args[0])) {
            SwingUtilities.invokeAndWait(LayerEventMonitorDemo::selfTest);
            return;
        }
        SwingUtilities.invokeLater(() -> createFrame().setVisible(true));
    }
}
```

Compile with **JDK 17 or later** (`--release 17` ensures the code targets Java 17 APIs):

```bash
javac --release 17 -encoding UTF-8 LayerEventMonitorDemo.java
java LayerEventMonitorDemo --self-test
java LayerEventMonitorDemo
```

The `--self-test` command prints exactly:

```text
SELF_TEST_OK
```

The final command opens a Swing window in a graphical environment. Moving the mouse inside the panel moves the circle; pressing the mouse on a button or the panel background updates the status bar with the counter; clicking **Save** also prints `Action: Save` to the console when the button is triggered. **That is manual observation**, not fixed stdout from GUI mode.

**Analysis of key parts of the code:**

- `installUI`/`uninstallUI` handle the mask lifecycle properly on `JLayer` without modifying the inner buttons directly.
- `processMouseEvent` counts only `MOUSE_PRESSED`; a typical click generates other events such as `MOUSE_RELEASED` and `MOUSE_CLICKED`, so it will not be counted three times.
- `processMouseMotionEvent` receives `MOUSE_MOVED`/`MOUSE_DRAGGED` because `MOUSE_MOTION_EVENT_MASK` is enabled.
- `SwingUtilities.convertPoint` keeps the overlay position accurate even when the event comes from a child button.
- `super.paint(g, c)` draws the view, and the layer's graphics are painted on top. Because `e.consume()` is not called, the button's `ActionListener` still works.
- `SwingUtilities.invokeLater` and `invokeAndWait` schedule Swing operations on the **Event Dispatch Thread (EDT)**. GUI mode requires a display; mask verification can run without opening a window.

## 5. Observing Events Without Breaking Child Component Behavior

The common case is **observation**, not intercepting events. Follow these rules:

1. **Enable only the masks you need.** Pointer tracking can generate a high volume of events; if you only need mouse presses, omit `MOUSE_MOTION_EVENT_MASK`.
2. **Do not call `consume()` out of habit.** If blocking button interaction is a real business requirement, design an explicit UI lock state; do not treat listening to events as equivalent to locking the whole interface.
3. **Do not perform heavy work on the EDT.** Callbacks should only record state, update display, and schedule work. If I/O or heavy computation is required, use `SwingWorker` or an appropriate asynchronous mechanism; update Swing only from the EDT.
4. **Do not log sensitive data.** If you add `KEY_EVENT_MASK`, do not log raw keystrokes from password fields, verification codes, or forms containing private data. Interaction telemetry usually needs only event types, component identifiers, and aggregate counts.
5. **Isolate state per layer.** `LayerUI` can be shared by design, but if the class holds fields like `presses`, `pointer`, and `message` as in the example, create one instance per `JLayer` or store state per layer; do not accidentally share state across multiple panels.
6. **Be careful with custom glass panes.** `JLayer` has its own `glassPane`; a glass pane with mouse event handling enabled can affect hit-testing and view interaction. This example paints only via `LayerUI.paint` and therefore does not replace the glass pane.
7. **Respect focus semantics.** For keyboard shortcuts, use Swing key bindings; to measure key events, identify the proper focus owner. A layer mask does not automatically grant focus to `JLayer`.

## 6. How to Test Event Tracking Properly

A test suite should separate **lifecycle configuration** from **actual GUI interaction**, because you cannot prove the AWT dispatch path merely by instantiating a non-displayable `JLayer`.

| Test Group | Action | Expectation |
|---|---|---|
| Initial mask | Create `JLayer` with `MonitorUI` | `getLayerEventMask()` equals OR of both mouse masks |
| Uninstall UI | Call `layer.setUI(null)` in `--self-test` | Mask returns to `0` |
| Panel background press | Press in an empty area of the visible panel | Counter increments once for `MOUSE_PRESSED` |
| Child button press | Press `Save` | Overlay still records it; button's `ActionListener` still fires |
| Mouse movement | Move between panel background and button | Circle follows pointer in layer coordinates |
| Other event types | Only mouse/motion masks enabled | Do not expect wheel/key/focus callbacks to fire under current masks |
| Not displayable | Only construct objects in a headless unit test | Can verify configuration, **cannot** conclude anything about real dispatch |
| Multiple layers | Two `JLayer`s with two `MonitorUI` instances | Counters/overlays do not share state |
| EDT check | Use `SwingUtilities.isEventDispatchThread()` in GUI callbacks when diagnosing | Example's state/paint updates occur on the Swing EDT |
| JDK upgrade | Recompile and rerun tests on target JDK | Confirm no behavioral changes that the application depends on |

To automate testing of pointer movement or mouse clicks, run in a real GUI environment with an appropriate UI testing tool. `java.awt.Robot` is a built-in API, but actual behavior depends on the OS, focus, timing, scaling, and desktop permissions; do not treat it like an ordinary headless unit test. For logic with complex conditions, extract event-data processing into pure functions that can be unit tested separately.

## 7. Comparison with Other Tracking Approaches

| Need | Appropriate Mechanism |
|---|---|
| Only one button needs to handle clicks to execute a command | `ActionListener` on the button |
| One component needs specific mouse interaction | `MouseListener`/`MouseMotionListener` or corresponding adapter |
| Observe events across **an entire group of components** and draw a unified overlay | `JLayer` + `LayerUI` |
| Keyboard shortcuts in a window or form | Swing key bindings (`InputMap`/`ActionMap`) |
| Show an overlay covering the entire root window | `JRootPane` glass pane when scope is the whole root pane |

Do not use `JLayer` for every event simply because you can. Its strength is scoping to a **wrapped component tree** together with decoration; business-action events on buttons still belong in their respective handlers.

## 8. Common Errors and Fixes

- **Not receiving events:** forgot `setLayerEventMask`; layer is not displayable; accidentally enabled `MOUSE_EVENT_MASK` when `MOUSE_MOTION_EVENT_MASK` was needed.
- **Overlay painted offset from mouse position:** used `e.getX()/getY()` directly from a child button; need `SwingUtilities.convertPoint(...)`.
- **View disappears:** overrode `paint` without calling `super.paint(g, c)`.
- **Click counted multiple times:** counted `PRESSED`, `RELEASED`, and `CLICKED` as three separate actions; choose one representative event according to business semantics.
- **Specialized callbacks never run:** overrode `eventDispatched` without calling `super.eventDispatched(...)` and without dispatching manually.
- **Events stop working after replacing UI:** mask was not configured in the new `installUI`; if observing additional types, reconfigure the mask.
- **Leaks or unpredictable behavior:** forgot to clear mask in `uninstallUI`, retained references outside the lifecycle, or shared a mutable `LayerUI`.
- **UI lags when moving mouse:** logging, file reads, or heavy work on every `MOUSE_MOVED`; keep only the latest state, throttle frequency, or repaint only the dirty region when optimizing.
- **Wrong observation scope:** assumed the layer captures all events across the entire application; in reality it only covers `JLayer` and its child components.
- **Focus/keyboard confusion:** enabled key mask while focus is outside the layer, or the interaction calls for key bindings rather than raw key capture.

## 9. Self-Check Questions After the Lesson

1. Why use `JLayer` to observe a `JPanel` containing multiple buttons instead of attaching a `MouseListener` to each button? When is attaching listeners directly simpler?
2. If you want to observe **mouse wheel** events in addition to clicks and movement, which mask must be added, and which callback overridden?
3. Why is `SwingUtilities.convertPoint` necessary when drawing an effect following the cursor?
4. If `eventDispatched` is overridden, what must be done so `processMouseEvent` is still invoked?
5. Why can a unit test in a headless environment prove that the mask was set correctly without proving events will arrive from a child button?
6. What is the consequence of sharing one `LayerUI` with a mutable counter across two `JLayer`s? How would you fix the design?
7. How can you reduce overhead when hundreds of `MOUSE_MOVED` events occur per second and keep the EDT responsive?

**Official API documentation (still supported):** [JLayer — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/JLayer.html), [LayerUI — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/plaf/LayerUI.html), [SwingUtilities — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/SwingUtilities.html), [AWTEvent — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/AWTEvent.html).