# Painting an Overlay on a Group of Swing Components with `JLayer` and `LayerUI`

A Swing interface typically consists of multiple components placed within a region: a `JPanel` containing `JButton`, `JLabel`, `JTextField`, tables, forms, or nested panels. Sometimes an application needs to **paint a shared overlay effect across the entire region**: status tinting, highlight borders, dimming content, showing a warning badge, or a processing indicator. If each component paints its own effect individually, code becomes duplicated, the effect breaks across gaps between components, and it is hard to manage when the layout changes.

For modern Swing applications, the **`javax.swing.JLayer` + `javax.swing.plaf.LayerUI`** pair is the standard API for visually decorating or observing events across **a component tree** without modifying each child component. The API was added in Java 7 and continues to be present in `java.desktop` of modern JDKs. This article focuses on **visual overlays**; interaction permissions of the underlying components must be handled separately when designing locked or busy states.

## 1. Mechanism: Wrap a Group, Paint Once

`JLayer<V>` takes a `view` component and a `LayerUI` object. If you want an overlay effect covering **multiple components at once**, group them inside a Swing container, typically a `JPanel`, and set that container as the `view` of `JLayer`.

```text
JFrame
└── main layout panel
    ├── overlay toggle control (outside the overlay region)
    └── JLayer<JPanel>                  <- overlay area
        └── view: JPanel
            ├── JButton A
            ├── JButton B
            ├── JLabel
            └── child JPanel (if any)

LayerUI<JPanel>.paint()
    1. Paint JLayer and the entire subtree via super.paint(...)
    2. Paint translucent color, border, label... over the rendered surface
```

In this model:

1. **`JPanel` manages components and layout** (`BorderLayout`, `GridLayout`, `GridBagLayout`...). When children are added or removed in `JPanel`, the overlay still covers the entire area of the view.
2. **`JLayer` is a wrapper** placed into the UI where the `JPanel` would previously have been placed. `JLayer` is a `final` class; the primary way to extend it is to write a `LayerUI`, not to subclass `JLayer`.
3. **`LayerUI.paint(Graphics, JComponent)` is responsible for decoration.** Call `super.paint(g, c)` first to preserve the default rendering of the components and all descendants, then paint your effect.
4. **`repaint()` asks Swing to repaint**, rather than performing immediate painting by having the application call `paint()` directly.
5. **The painted overlay itself does not automatically block events.** Buttons and input fields underneath can still be interacted with. If you need to prevent interaction, a separate interaction-control mechanism is required.

Minimal wrapper creation example:

```java
JPanel group = new JPanel();
group.add(new JButton("A"));
group.add(new JButton("B"));

LayerUI<JPanel> ui = new LayerUI<>();
JLayer<JPanel> decoratedGroup = new JLayer<>(group, ui);

// Add decoratedGroup to the parent container instead of group.
```

The snippet above only illustrates how to wire the classes together; there is no custom overlay yet. The default `LayerUI` simply paints the view as normal.

## 2. Complete Example: Toggling an Overlay for the Whole Group

The program below has two buttons **inside** the overlaid region and a checkbox **outside** the overlaid region. When the checkbox is checked, a semi-transparent blue tint, a rounded border, and a caption are painted across the entire group. Both buttons remain functional; clicking a button updates the status label. This demonstrates that **painting an overlay** and **locking interaction** are two separate concerns.

Save the full code into **`GroupOverlayDemo.java`**:

```java
import java.awt.BasicStroke;
import java.awt.BorderLayout;
import java.awt.Color;
import java.awt.Dimension;
import java.awt.Font;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.GridLayout;
import java.beans.PropertyChangeEvent;

import javax.swing.BorderFactory;
import javax.swing.JButton;
import javax.swing.JCheckBox;
import javax.swing.JComponent;
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.JLayer;
import javax.swing.JPanel;
import javax.swing.SwingUtilities;
import javax.swing.plaf.LayerUI;

public final class GroupOverlayDemo {

    private static final class GroupHighlightUI extends LayerUI<JPanel> {
        private boolean active;

        void setActive(boolean value) {
            if (active == value) {
                return;
            }

            boolean previous = active;
            active = value;

            // Notify that UI state changed so JLayer repaints.
            firePropertyChange("active", previous, active);
        }

        @Override
        public void applyPropertyChange(
                PropertyChangeEvent event,
                JLayer<? extends JPanel> layer) {
            if ("active".equals(event.getPropertyName())) {
                layer.repaint();
            }
        }

        @Override
        public void paint(Graphics graphics, JComponent component) {
            // Paint the panel and all child components before decorating.
            super.paint(graphics, component);

            if (!active) {
                return;
            }

            // Copy Graphics so we do not mutate the state
            // of the graphics context Swing provides to other layers.
            Graphics2D g2 = (Graphics2D) graphics.create();
            try {
                int w = component.getWidth();
                int h = component.getHeight();

                // Cover the entire group with a semi-transparent color layer.
                g2.setColor(new Color(24, 95, 180, 38));
                g2.fillRect(0, 0, w, h);

                // Draw a border identifying the highlighted region.
                g2.setColor(new Color(24, 95, 180));
                g2.setStroke(new BasicStroke(3.0f));
                g2.drawRoundRect(
                        2, 2,
                        Math.max(0, w - 5),
                        Math.max(0, h - 5),
                        16, 16);

                g2.setFont(g2.getFont().deriveFont(Font.BOLD));
                g2.drawString("Highlighted group", 18, 27);
            } finally {
                g2.dispose();
            }
        }
    }

    private static void createAndShow() {
        JFrame frame = new JFrame("JLayer - Group Overlay");
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);

        // Four components belonging to one Swing group.
        JPanel group = new JPanel(new GridLayout(2, 2, 10, 10));
        group.setBorder(
                BorderFactory.createEmptyBorder(50, 20, 22, 20));
        group.setPreferredSize(new Dimension(460, 175));

        JLabel status = new JLabel("Not selected");
        JButton buttonA = new JButton("Component A");
        JButton buttonB = new JButton("Component B");

        buttonA.addActionListener(
                e -> status.setText("You selected A"));
        buttonB.addActionListener(
                e -> status.setText("You selected B"));

        group.add(buttonA);
        group.add(buttonB);
        group.add(new JLabel("Status:"));
        group.add(status);

        // Simply wrap the panel containing the whole group with one JLayer.
        GroupHighlightUI overlay = new GroupHighlightUI();
        JLayer<JPanel> decoratedGroup =
                new JLayer<>(group, overlay);

        JCheckBox show = new JCheckBox(
                "Enable overlay on entire group");
        show.addActionListener(
                e -> overlay.setActive(show.isSelected()));

        JPanel root = new JPanel(new BorderLayout(8, 8));
        root.setBorder(
                BorderFactory.createEmptyBorder(12, 12, 12, 12));
        root.add(show, BorderLayout.NORTH);
        root.add(decoratedGroup, BorderLayout.CENTER);

        frame.setContentPane(root);
        frame.pack();
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);
    }

    public static void main(String[] args) {
        // Initialize and modify Swing UI on the EDT.
        SwingUtilities.invokeLater(GroupOverlayDemo::createAndShow);
    }
}
```

Compile and run with **Java 17+** (the program uses standard Swing in the JDK, with no external libraries required):

```bash
javac -encoding UTF-8 GroupOverlayDemo.java
java GroupOverlayDemo
```

**Observed result on the UI** (the program does not intentionally print to stdout):

- When first opened, the checkbox is unchecked, the group shows two buttons and the status labels; no tint or blue border is visible.
- When **Enable overlay on entire group** is checked, the region containing all four components gets a light blue tint, a blue border, and the text **Highlighted group**.
- When **Component A/B** is clicked, the status label changes to **You selected A/B** even while the overlay is enabled.
- Unchecking the checkbox removes the effect on the next repaint while preserving the state and layout of the child components.

The example uses one `GroupHighlightUI` for a single `JLayer`. If multiple groups need to toggle independently, create separate `GroupHighlightUI` instances for each group.

## 3. Why Does the Code Work?

### 3.1. Painting Order Determines Overlay Position

The most important part of `paint()` is:

```java
@Override
public void paint(Graphics g, JComponent c) {
    super.paint(g, c); // content of JLayer, including view and children

    Graphics2D g2 = (Graphics2D) g.create();
    try {
        g2.setColor(new Color(30, 110, 210, 45));
        g2.fillRect(0, 0, c.getWidth(), c.getHeight());
    } finally {
        g2.dispose();
    }
}
```

This is an **illustrative method snippet** placed inside a `LayerUI` subclass, not a standalone Java file. When `super.paint(...)` runs first, Swing paints the wrapped component and its subtree using the standard pipeline; subsequent graphics commands paint on top of that result. If you forget to call `super.paint(...)`, the underlying Swing content may fail to render properly.

`Graphics2D.create()` creates a child context so you can change color, font, stroke, composite, clip, or transform without polluting Swing's graphics context. After painting, always call `dispose()` on the child context. The `Graphics` object supplied by Swing is not owned by application code, so do not dispose the original object.

`new Color(red, green, blue, alpha)` uses alpha from **0 to 255**: `0` is completely transparent, `255` is completely opaque. In the example, alpha `38` creates a light overlay. Too opaque an overlay may obscure text or the focus state of underlying buttons; test it on the actual UI.

### 3.2. Overlay Dimensions Come from the Wrapper

The `component` parameter in `LayerUI.paint(Graphics, JComponent)` is the `JLayer` being decorated. `component.getWidth()` and `component.getHeight()` describe the wrapper's bounds, not just a single button's dimensions. Thus, `fillRect(0, 0, width, height)` covers padding, gaps between buttons, and nested containers alike.

The coordinate `(0, 0)` is the top-left corner of the painted region. For panels with resizable layouts, `paint()` is called again whenever painting is needed; the overlay uses the current dimensions, so you do not need to compute coordinates once and hardcode them. If you only want to cover part of the region, compute the target rectangle from the actual dimensions or use `SwingUtilities.convertRectangle(...)` to transform a child component's coordinate system.

### 3.3. Request a Repaint When State Changes

In the example, the checkbox toggles `active` inside `GroupHighlightUI`. `firePropertyChange("active", previous, active)` fires a property change event; the `JLayer` attached to `LayerUI` receives the event and calls `applyPropertyChange(...)`. That method calls `layer.repaint()`.

This yields three benefits: separating state-change logic from painting logic; avoiding direct calls to `paint()`; and making the delegate easier to reuse when needed. For small snippets, you can also keep a reference to `JLayer` in a controller and call `layer.repaint()` when updating state. Do not call `revalidate()` just to update colors or borders; `revalidate()` is appropriate when layout sizes or structure change.

Whichever approach you choose, perform UI state updates on the **Event Dispatch Thread (EDT)**. A Swing `ActionListener` normally already runs on the EDT; if updating from a background task, marshal the UI update back to the EDT with `SwingUtilities.invokeLater(...)` or use `SwingWorker` for long work.

## 4. Common Overlay Targets

| Need | Where to place `JLayer` |
| --- | --- |
| Add a border and tint to a form with multiple input fields | Wrap the `JPanel` containing all input fields and labels |
| Highlight a group of control buttons | Wrap the `JPanel` containing the button group |
| Display a processing state for a single tab | Wrap the content panel of the tab to be overlaid |
| Highlight a subregion inside a Swing dashboard | Wrap the specific panel representing that region |
| Add a visual warning onto a `JScrollPane` | Wrap the `JScrollPane` or its enclosing panel, clearly defining the decorated region |

The key design decision is the **scope of the view**. To overlay three groups as a single block, wrap the parent panel containing all three; to give them three independent states, wrap the three child panels with three separate `JLayer` instances. A single `JLayer` is not an automatic overlay over every Swing window and does not cover separate windows or popups outside the wrapped Swing tree.

### Distinguishing Three Commonly Confused Mechanisms

- **`JLayer` + `LayerUI`:** decorates or observes events within a *component tree*; suitable for applying a shared effect to a group without changing the group's layout logic.
- **`JLayeredPane`:** a container that manages components at different **z-order layers**; useful when you genuinely need to stack independent UI objects on top of one another and position them manually.
- **`JRootPane`/`JFrame` glass pane:** a pane above the window's content area, suitable for effects or interaction mechanisms spanning nearly the entire window. Its scope and event reception differ from a `JLayer` wrapping a child panel.

In addition, `JLayer` has its own `getGlassPane()`/`setGlassPane(...)`, used when you want to supply an overlay component scoped to that `JLayer`. For simple visual effects, overriding `LayerUI.paint()` is usually more direct and involves fewer extra components.

## 5. Mouse Events, Keyboard Events, and Interactive Overlays

The visual-only example **does not need** event listening configured. Both buttons receive clicks as usual. If you need to **observe** events from the entire group, `JLayer` lets you call `setLayerEventMask(...)` and handle `LayerUI.eventDispatched(AWTEvent, JLayer<? extends V>)`.

Implementation sketch when mouse event interception is genuinely needed:

```java
// Snippet to integrate into a LayerUI<JPanel> class; requires importing java.awt.AWTEvent.
@Override
public void installUI(JComponent c) {
    super.installUI(c);
    ((JLayer<?>) c).setLayerEventMask(AWTEvent.MOUSE_EVENT_MASK);
}

@Override
public void uninstallUI(JComponent c) {
    ((JLayer<?>) c).setLayerEventMask(0L);
    super.uninstallUI(c);
}
```

When configured properly and `JLayer` is displayable, `eventDispatched(...)` can receive events of the registered type occurring within the layer and its descendants. In a real application, add `eventDispatched(...)` for the event types you need to handle, and reset the event mask to `0` when uninstalling the UI to avoid leaving unused configuration active.

**Do not equate event observation with blocking interaction:** registering an event mask does not automatically turn an overlay into a modal lock, nor is it an authorization control mechanism. If the application truly needs to prevent user interaction while processing, design an explicit policy: toggle control enabled states, use an appropriate event-blocking pane, manage keyboard focus, and expose accessible status notifications. Do not simply paint a gray tint and assume the buttons underneath are disabled.

## 6. Good Practices in Modern Swing

### Keep the UI Responsive

`paint()` can be called frequently due to window resizing, control updates, or system repaint requests. Therefore:

- Perform only fast drawing operations inside `paint()`; do not make HTTP calls, query databases, read large files, or wait on background tasks there.
- Do not modify layout structure, add/remove controls, or call `repaint()` continuously inside `paint()`; this easily causes repaint loops or poor performance.
- If animation is needed, use `javax.swing.Timer` to update state and repaint at an appropriate cadence. Do not use a sleeping loop that blocks the EDT.
- For heavy visual effects, consider caching appropriately sized resources and invalidating the cache when dimensions change. Avoid allocating large new images on every paint.
- Prefer moderate colors and borders so users can still read text, recognize focus/selection, and understand button states.

### Isolate State per Group

A single `LayerUI` instance can be attached to multiple `JLayer`s, but instance fields like `active` will be **shared** across those layers. If each group has its own state, create a separate `LayerUI` per group or model state per view. Do not use global state merely because the application uses a similar overlay style everywhere.

### Check Drawing Bounds and Graphics Order

- **Paint before or after `super.paint(...)`:** to overlay components, usually paint **after** `super.paint(...)`; painting before may be covered by the view's own content.
- **Correct coordinate system:** use wrapper dimensions or convert coordinates when highlighting an inner component. Never assume a button is always at a fixed coordinate.
- **Colors with alpha:** use `Color(..., alpha)` or `AlphaComposite` intentionally; too high an alpha obscures text, too low fails to convey state.
- **Clean up graphics resources:** call `dispose()` on the `Graphics2D` copy; do not dispose the `Graphics` passed in by Swing.
- **Correct scope:** wrap the parent panel when overlaying multiple children, rather than putting individual controls directly into `JLayer` (the wrapper has one primary `view`).
- **When UI structure changes:** Swing layout needs `revalidate()`, while visual state changes only need `repaint()`.
- **Accessibility:** use real UI labels/states and announcements understandable by assistive technologies; color or an overlay shape alone is insufficient as the sole signal.

## 7. Common Errors and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Enabled overlay but nothing appears | Forgot to call repaint, alpha too low, or `paint()` does not draw the overlay | Request repaint on state change; check alpha and overridden method |
| Only button A has a border, other buttons do not | `JLayer` is wrapping button A alone | Put the buttons into one `JPanel`, wrap that panel |
| Entire group turns blank after applying `LayerUI` | Overrode `paint()` and forgot to call `super.paint(...)` | Call `super.paint(g, c)` before painting the overlay |
| Resizing window misaligns the overlay | Used hardcoded coordinates/sizes computed once | Use `c.getWidth()`, `c.getHeight()` or convert coordinates during paint |
| Buttons are still clickable under a gray overlay | Only painting decoration, no interaction-blocking policy | Control button/keyboard state or use an appropriate interactive pane |
| Group A's effect also appears on group B | Both groups share the same mutable `LayerUI` instance | Use independent UI instances per group |
| UI stutters/freezes when animation is enabled | Heavy work inside `paint()` or blocking the EDT | Move heavy work to background, use Swing Timer and lightweight repaints |
| Overlay does not appear over popups/other windows | `JLayer` only decorates the wrapped component tree | Apply the overlay to the appropriate container/window where it should appear |

## 8. Practice Testing Checklist

After running `GroupOverlayDemo.java`, verify:

1. **Scope:** checking the box must cover the entire `JPanel` containing both buttons and both labels, including gaps created by the layout.
2. **Toggle:** toggle the checkbox repeatedly; the overlay appears and disappears cleanly without leaving stale paint artifacts.
3. **Interaction:** while the overlay is enabled, click each button; the status label still updates accurately.
4. **Resize:** resize the window; the border and color tint still conform to the actual dimensions of the wrapped region.
5. **EDT:** initialize the UI via `SwingUtilities.invokeLater(...)` and update Swing only from the EDT.
6. **UX policy:** if switching to a "processing" state, decide explicitly whether clicks are allowed; implement it via event/state mechanisms rather than inferring it from overlay colors.
7. **Performance:** when adding motion effects or multiple layers, measure responsiveness and repaint only when state actually changes.

## Conclusion

To **paint a shared overlay across a group of Swing components**, place the controls into a `JPanel`, create a `JLayer<JPanel>` wrapping that panel, and put the painting logic in `LayerUI<JPanel>.paint()`. Always paint the original content with `super.paint(...)`, then draw the decoration using a `Graphics2D` copy; update state and request a repaint on the EDT. This is a standard Java API still supported in modern JDKs. When you need to block interaction or span multiple windows, add interaction controls and choose an overlay scope appropriate for the application.

## Official References

- [JLayer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/swing/JLayer.html): wrapper class for a Swing region, `getView()`, `setLayerEventMask()`, `getGlassPane()`.
- [LayerUI — Java SE API](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/plaf/LayerUI.html): `paint()`, `applyPropertyChange()`, `installUI()`, `uninstallUI()`, and events.
- [SwingUtilities — Java SE API](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/SwingUtilities.html): `invokeLater()` to initialize/update UI properly on the EDT.
- [How to Decorate Components with JLayer — Oracle Java Tutorials](https://docs.oracle.com/javase/tutorial/uiswing/misc/jlayer.html): guide to the `JLayer`/`LayerUI` mechanism; the concepts remain relevant, though tutorial examples target JDK 8, so prefer current API docs for reference.
