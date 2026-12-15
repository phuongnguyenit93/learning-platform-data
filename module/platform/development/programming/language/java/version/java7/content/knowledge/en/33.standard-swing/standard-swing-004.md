# Registering and Removing Event Masks Following the Swing UI Lifecycle

## 1. Problem Statement and Goal

A Swing application can create multiple windows, open/close dialogs, show/hide a view, or switch between tabs. If you register an `AWTEventListener` when opening a screen without removing it when the screen ends, the listener keeps receiving irrelevant events, retains references to the view/controller, runs duplicate logic, or gradually slows down the GUI. Removing it too early stops observation while the view is still active.

This lesson focuses on the AWT API pair that remains supported in modern Java:

~~~java
Toolkit.getDefaultToolkit().addAWTEventListener(observer, eventMask);
Toolkit.getDefaultToolkit().removeAWTEventListener(observer);
~~~

Goal: understand the meaning of `eventMask`, distinguish Toolkit-level listeners from component listeners, manage start/stop/close along the lifecycle, handle the EDT properly, and verify there are no duplicate registrations or leaks.

**Practical scope note:** The `Toolkit.addAWTEventListener` Javadoc treats Toolkit-level listeners as tools for special needs such as accessibility, event tracing, and diagnostics. For everyday actions on a button, form, or Swing shortcut, prefer `addActionListener`, `addMouseListener`, `addFocusListener`, or `InputMap`/`ActionMap`. Use a Toolkit-wide event mask only when you genuinely need to observe many components under a shared policy.

## 2. What Is an Event Mask?

`java.awt.AWTEvent` defines `long` masks, each representing an **event group**. Select multiple groups using the bitwise OR operator `|`:

~~~java
long mask = AWTEvent.MOUSE_EVENT_MASK
          | AWTEvent.MOUSE_MOTION_EVENT_MASK
          | AWTEvent.KEY_EVENT_MASK;
~~~

| Mask | Event Group | Notes |
| --- | --- | --- |
| `MOUSE_EVENT_MASK` | Mouse pressed, released, clicked, entered, exited | Does not include mouse moved/dragged or wheel. |
| `MOUSE_MOTION_EVENT_MASK` | Mouse moved, dragged | High frequency; do not log indiscriminately. |
| `MOUSE_WHEEL_EVENT_MASK` | Mouse wheel | Has its own mask. |
| `KEY_EVENT_MASK` | Key pressed, released, typed | Easily receives events from many text fields; avoid logging keystrokes. |
| `FOCUS_EVENT_MASK` | Component focus gained/lost | Distinct from window focus. |
| `WINDOW_EVENT_MASK` | Window opened, closing, closed, activated... | `WINDOW_CLOSING` and `WINDOW_CLOSED` are different. |
| `HIERARCHY_EVENT_MASK` | UI tree changes, displayable/showing state | For a single panel's lifecycle, a local `HierarchyListener` is easier to control. |

**Masks differ from event IDs.** `AWTEvent.MOUSE_EVENT_MASK` asks the Toolkit to call the observer for a group of mouse events; `MouseEvent.MOUSE_PRESSED` is the ID of a specific mouse-press event. Use the mask at **registration** time, then check `event instanceof MouseEvent` and `event.getID()` in the callback if fine-grained filtering is needed.

A Toolkit mask only filters **event types**, not the source window. `Toolkit.addAWTEventListener` observes AWT events dispatched through the application's Toolkit; it is not an OS-wide keyboard/mouse hook or a hook for other processes. If the observer should serve only one window, you must filter `event.getSource()` down to that specific window.

### Comparing Three Registration Mechanisms

| Mechanism | Register / Unregister | Scope |
| --- | --- | --- |
| Component listeners | `button.addActionListener(a)` / `button.removeActionListener(a)`, `panel.addMouseListener(m)` / `panel.removeMouseListener(m)` | One component and its corresponding event type. |
| Toolkit observer | `toolkit.addAWTEventListener(listener, mask)` / `toolkit.removeAWTEventListener(listener)` | Multiple components/windows within the Toolkit scope; must filter source if targeting one view. |
| `Component.enableEvents(mask)` | `enableEvents(mask)` / `disableEvents(mask)` inside a subclass; typically override `processEvent` or the corresponding handler | Low-level event reception for that component itself; does not register a Toolkit-level observer. |

Do not call `removeAWTEventListener` in place of `disableEvents`, or vice versa. These two pairs serve different mechanisms.

## 3. Registration Lifecycle

An **owner** (window, panel, or controller) should own the exact listener it creates. The owner maintains state so that start/stop commands are **idempotent**: calling them multiple times in succession still leaves at most one registration managed by the owner.

| Moment | Action | Reason |
| --- | --- | --- |
| Controller/view created but not yet shown | No need to add yet | No active observation session is running. |
| Window/panel becomes visible | `start()` if not yet registered | Enable the required mask. |
| Window hidden, view leaves screen | `stop()` if observing only while visible | Avoid events outside the active session. |
| Window/panel becomes visible again | Idempotent `start()` | Re-enable without stacking duplicate adds. |
| View disposed / permanently destroyed | `close()` and detach lifecycle listeners if needed | Prevent Toolkit from holding references to an ended controller/view. |

**Window-closing events:**
- `windowClosing` is a close request from user interaction; the application can veto closing.
- `windowClosed` is fired after the window is `dispose()`d. This is the appropriate final cleanup point for a scope tied to a `JFrame`.
- `JFrame.HIDE_ON_CLOSE` only hides the window and does not guarantee `windowClosed`; if you want to stop observing when hidden, handle the hidden event or call stop explicitly.
- Calling `frame.dispose()` programmatically does not require the user to click the X button, so cleanup should not be attached solely to `windowClosing`.

**Mandatory rule:** store **the exact same listener object** for both add and remove. Two identical-looking lambda expressions such as `e -> handle(e)` created at two different points may be two distinct instances. Never create a new lambda inside the remove call. A Toolkit-level listener can keep referencing a controller or window even after `dispose()`; GC does not replace active cleanup.

## 4. Java 17+ Example: Observer Tied to JFrame Lifecycle

The following complete program observes mouse presses **only inside one JFrame**. It uses `componentShown` to start, `componentHidden` to stop, and `windowClosed` to permanently close. Repeated calls remain safe thanks to `registered`/`closed` flags.

**File `EventMaskLifecycleDemo.java`:**

~~~java
import java.awt.AWTEvent;
import java.awt.BorderLayout;
import java.awt.Component;
import java.awt.Toolkit;
import java.awt.event.AWTEventListener;
import java.awt.event.ComponentAdapter;
import java.awt.event.ComponentEvent;
import java.awt.event.MouseEvent;
import java.awt.event.WindowAdapter;
import java.awt.event.WindowEvent;
import javax.swing.JButton;
import javax.swing.JFrame;
import javax.swing.JPanel;
import javax.swing.SwingUtilities;

public final class EventMaskLifecycleDemo {
    private static final long MASK = AWTEvent.MOUSE_EVENT_MASK;

    private static final class MouseMaskScope implements AutoCloseable {
        private final JFrame owner;
        private final Toolkit toolkit = Toolkit.getDefaultToolkit();
        private final AWTEventListener listener = this::onEvent;
        private boolean registered;
        private boolean closed;

        MouseMaskScope(JFrame owner) {
            this.owner = owner;
        }

        void start() {
            requireEdt();
            if (closed || registered) {
                return;
            }
            toolkit.addAWTEventListener(listener, MASK);
            registered = true;
            System.out.println("Mask: ON");
        }

        void stop() {
            requireEdt();
            if (!registered) {
                return;
            }
            toolkit.removeAWTEventListener(listener);
            registered = false;
            System.out.println("Mask: OFF");
        }

        @Override
        public void close() {
            requireEdt();
            if (closed) {
                return;
            }
            closed = true;
            stop();
        }

        private void onEvent(AWTEvent event) {
            if (!(event instanceof MouseEvent mouse)
                    || mouse.getID() != MouseEvent.MOUSE_PRESSED) {
                return;
            }
            if (!(event.getSource() instanceof Component source)) {
                return;
            }
            if (SwingUtilities.getWindowAncestor(source) != owner) {
                return;
            }
            System.out.println("Mouse press inside tracked window");
        }

        private static void requireEdt() {
            if (!SwingUtilities.isEventDispatchThread()) {
                throw new IllegalStateException("Use Swing EDT");
            }
        }
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(EventMaskLifecycleDemo::createAndShowUi);
    }

    private static void createAndShowUi() {
        JFrame frame = new JFrame("Event mask lifecycle");
        frame.setDefaultCloseOperation(JFrame.DISPOSE_ON_CLOSE);

        JButton click = new JButton("Click inside");
        JButton close = new JButton("Dispose window");
        close.addActionListener(e -> frame.dispose());

        JPanel controls = new JPanel();
        controls.add(click);
        controls.add(close);
        frame.add(controls, BorderLayout.CENTER);

        MouseMaskScope scope = new MouseMaskScope(frame);

        frame.addComponentListener(new ComponentAdapter() {
            @Override
            public void componentShown(ComponentEvent event) {
                scope.start();
            }

            @Override
            public void componentHidden(ComponentEvent event) {
                scope.stop();
            }
        });

        frame.addWindowListener(new WindowAdapter() {
            @Override
            public void windowClosed(WindowEvent event) {
                scope.close();
            }
        });

        frame.setSize(420, 160);
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);
    }
}
~~~

Compile and run on a machine with a graphical interface:

~~~bash
javac -encoding UTF-8 EventMaskLifecycleDemo.java
java EventMaskLifecycleDemo
~~~

The application requires a desktop environment; running in headless CI cannot create a `JFrame`. Click `Click inside` a few times and then `Dispose window`. Sample trace when the user presses the mouse twice inside the window:

~~~text
Mask: ON
Mouse press inside tracked window
Mouse press inside tracked window
Mask: OFF
~~~

This is a **sample trace, not fixed stdout**: the close button can also emit `MOUSE_PRESSED`, and the number of mouse lines depends on actual clicks. Expect only one `Mask: ON` line per actual scope registration and one `Mask: OFF` line per actual removal; repeated `stop()` calls produce no extra lines.

### Why Does the Example Need Multiple Layers of Protection?

- `MouseMaskScope.listener` is **a stable field** reused in both `addAWTEventListener` and `removeAWTEventListener`.
- `registered` prevents repeated `componentShown` callbacks from adding multiple times; `closed` prevents resurrecting a closed scope.
- `SwingUtilities.getWindowAncestor(source) == owner` ignores events from other windows. If the app opens separate dialogs or popups, you must define explicitly whether the scope should include those windows.
- `componentHidden` unregisters when hidden; `windowClosed` guarantees cleanup after dispose. Regardless of callback order, stop/close logic is idempotent.
- `requireEdt()` helps catch start/stop calls on the wrong thread; `SwingUtilities.invokeLater` moves UI creation from `main` to the EDT.
- The mask is only `MOUSE_EVENT_MASK`. Filtering specifically for `MOUSE_PRESSED` avoids logging unnecessary mouse entered/exited/released/clicked events.

### Considerations When Using a Source Filter

A Toolkit-level `AWTEventListener` can see events from many components in the same process, including multiple `JFrame`s. The ancestor check in the example works when targeting a single window. However, it does not automatically include a `JDialog` owned by that window (a dialog is a separate `Window`), does not distinguish tab behavior on its own, and is not a security filter. If you need to observe a `JPanel` tree, use `SwingUtilities.isDescendingFrom(source, panel)` (or `source == panel`) to restrict to that exact tree; when the panel leaves the tree or is replaced, update the scope accordingly.

## 5. Lifecycle of a JPanel, Tab, or Dynamic View

A `JPanel` can be attached to an already-shown frame, switched to another tab, or removed from a container while the frame stays alive. Relying only on the frame's `windowClosed` is too late if the observer is meant only for one panel. In this case, `HierarchyListener` + `panel.isShowing()` is usually suitable:

~~~java
// Illustrative snippet placed in a controller that already holds panel and scope.
HierarchyListener lifecycleListener = event -> {
    long flags = event.getChangeFlags();
    boolean changed =
            (flags & (HierarchyEvent.SHOWING_CHANGED
                    | HierarchyEvent.DISPLAYABILITY_CHANGED)) != 0;
    if (!changed) {
        return;
    }
    if (panel.isShowing()) {
        scope.start();
    } else {
        scope.stop();
    }
};
panel.addHierarchyListener(lifecycleListener);

// When the controller ends permanently:
panel.removeHierarchyListener(lifecycleListener);
scope.close();
~~~

This snippet **is not a standalone program**; it requires `panel`, `scope`, and imports for `java.awt.event.HierarchyEvent` and `java.awt.event.HierarchyListener`. The final cleanup lines run only when **destroying the controller**, not immediately after `addHierarchyListener` while the view is still active. In Swing, `isShowing()` also checks ancestors' states, making it more reliable than `isVisible()` when a parent is hidden. `DISPLAYABILITY_CHANGED` describes resource/displayability changes, while `SHOWING_CHANGED` describes transitions in actual showing state.

If you only need pause/resume per tab, you can also manage lifecycle centrally in the controller when selecting/deselecting tabs; the important thing is having a single place responsible for `start/stop`. If a view is removed and re-added, decide whether to reuse the scope or create a new one based on **controller lifetime**, not merely the number of component add/remove calls.

### `enableEvents` / `disableEvents` in Custom Components

A custom subclass can opt in to low-level events for **that component itself** using `enableEvents(mask)` and overriding the appropriate handler method. This API is still current, but it is a completely different case from a Toolkit-wide observer:

~~~java
// Illustrative snippet inside a JComponent subclass:
enableEvents(AWTEvent.MOUSE_EVENT_MASK);
// ... the subclass can override processMouseEvent(MouseEvent event).
disableEvents(AWTEvent.MOUSE_EVENT_MASK);
~~~

Only subclasses can call these `protected` methods. Do not try calling `disableEvents` to cancel `Toolkit.addAWTEventListener`, and do not use this approach when `addMouseListener` is sufficient. When a subclass receives events, remember to preserve proper handling behavior (for example, when overriding `processMouseEvent`, consider calling `super.processMouseEvent(event)` so regular listeners are not cut off).

## 6. EDT, Performance, and Observed Data

Swing is largely **not thread-safe**. Create/mutate component state and manage hooks tied to the UI lifecycle on the **Event Dispatch Thread (EDT)**. If a background worker outside the EDT needs to start or stop observation, marshal the call:

~~~java
SwingUtilities.invokeLater(scope::stop);
~~~

This is an **illustrative snippet** with an existing `scope`; do not use `invokeLater` to evade lifecycle management or turn the listener into hard-to-control shared mutable state.

Toolkit-wide callbacks run on the event-dispatch thread and can be invoked very frequently. Do not perform long I/O, HTTP calls, `Thread.sleep`, lock waiting, DB queries, or log every mouse-move inside the callback. Filter by event ID and owner first, then perform lightweight work; if long work is needed, offload to a background worker and return to the EDT when updating the GUI.

**Keyboard events are especially sensitive:** `KEY_EVENT_MASK` can see keys typed into input fields across the application. Do not use it to record password contents or confidential information. For screen-local keyboard shortcuts, use Swing's `InputMap`/`ActionMap` and `KeyStroke` instead of Toolkit-wide observation.

**Event masks are not an event-blocking mechanism.** `AWTEventListener` observes dispatched events; to prevent interaction, use `setEnabled(false)`, focus policies, or appropriate component interaction logic. Do not assume seeing a `MouseEvent` in a Toolkit observer lets you block all user actions.

## 7. Verifying Proper Registration and Removal

When running the application in a desktop environment, test the following scenarios:

1. **Initial open:** `start()` is called when the UI becomes visible, resulting in only one actual add.
2. **Event reception:** pressing the mouse inside the owner triggers the callback; actions in another window do not trigger this owner's logic.
3. **Repeated hide/show:** each active transition produces at most one ON and one OFF; after showing again, observation works.
4. **Dispose via multiple paths:** the X button, a button calling `frame.dispose()`, and programmatic shutdown all lead to cleanup; do not rely solely on `windowClosing`.
5. **Creating a new instance:** the observer from the old instance no longer receives events; the new observer does not mix with the old instance.
6. **Dynamic screens:** when a panel is removed from the tree, tabs are switched, or an ancestor is hidden, `isShowing()` stays synchronized with the scope.
7. **Correct EDT:** never update Swing UI directly from a worker thread; listeners run briefly without freezing the UI.

`Toolkit.getAWTEventListeners()` and `getAWTEventListeners(mask)` help inspect active observers when debugging; results may contain `AWTEventListenerProxy` entries with masks. However, the same listener added multiple times may still appear **only once** in the returned array. Therefore, **array length is not proof that double-registration was avoided**. Managing owner state explicitly and measuring callback counts in a controlled scenario is more reliable. Never remove listeners owned by frameworks or other owners.

A visual Swing test requires a real display or virtual display; running `JFrame` under `java.awt.headless=true` fails due to environment constraints and does not prove that `AWTEventListener` has been removed.

## 8. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding listener inside `paintComponent`, `actionPerformed`, or on every refresh | Duplicate registrations and redundant processing | Tie to owner's start lifecycle, check `registered`. |
| Removing with a different lambda instance | Old listener is never removed | Store exact instance in a field and remove that field. |
| Using mask alone without filtering source | Processes events from other windows | Filter component/ancestor/window inside callback. |
| Cleaning up only in `windowClosing` | Misses programmatic `dispose()`, mishandles canceled close | Use `windowClosed` for dispose, hidden for pause. |
| Cleaning up only in `windowClosed` when UI is temporarily hidden | Listener keeps running while hidden | Use component/hierarchy visibility lifecycle or explicit stop. |
| Using `isVisible()` for a panel inside a hidden tab/parent | Misreads active state | Use `isShowing()` and hierarchy changes as appropriate. |
| Blocking EDT with logging or heavy work | UI stutters/freezes | Narrow mask, filter early, offload long work to background. |
| Removing all Toolkit listeners to clean up | Breaks third-party libraries or other owners | Remove only listeners owned by your own scope. |
| Using Toolkit observer for simple shortcuts | Overly broad scope and complex logic | Use `InputMap`/`ActionMap` and local listeners. |

## 9. Project Adoption Checklist

- [ ] Identify the exact owner: component, panel, `JFrame`, or application-wide diagnostic tool.
- [ ] Distinguish mask (`AWTEvent.*_EVENT_MASK`) from ID (`MouseEvent.MOUSE_PRESSED`).
- [ ] Keep a single listener instance; make start/stop idempotent; close when the owner ends permanently.
- [ ] Filter source and owner immediately inside the Toolkit listener callback.
- [ ] Hook the right lifecycle: visible/hidden, hierarchy showing, or dispose, depending on the owner.
- [ ] Remove local lifecycle listeners too when the controller truly ends, if needed.
- [ ] Update Swing on the EDT; keep callbacks fast and avoid sensitive keystroke data.
- [ ] Test repeated hide/show, open/close, multiple windows, and programmatic dispose.
- [ ] Choose local listeners or key bindings for most ordinary UI requirements.

## Active API Documentation

- [Oracle JDK 25: `Toolkit.addAWTEventListener`, `removeAWTEventListener`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/Toolkit.html).
- [Oracle JDK 25: `AWTEvent` and event masks](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/AWTEvent.html).
- [Oracle JDK 25: `Component` — showing, displayability, enableEvents/disableEvents](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/Component.html).
- [Oracle JDK 25: `HierarchyEvent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/event/HierarchyEvent.html) and [`WindowEvent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/event/WindowEvent.html).
- [Oracle JDK 25: `javax.swing` — Swing threading policy](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/package-summary.html).

**Remember:** the event mask determines the **event group**; a Toolkit-level listener observes more broadly than a single view; and **owner lifecycle** decides when to add, stop, and remove the exact instance.