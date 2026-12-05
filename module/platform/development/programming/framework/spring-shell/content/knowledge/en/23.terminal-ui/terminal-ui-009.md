# Handling Keys, Focus, and Mouse Events When Supported

## 1. Terminal UI Receives Interaction from Multiple Sources

A terminal interface can receive input from the keyboard, mouse, and system signals. Spring Shell 3.x provides `TerminalUI` to connect the terminal, views, and `EventLoop` into an interactive UI application.

In an administrative screen, the user can:

- Use arrow keys to move between items.
- Press Enter to open or confirm a selection.
- Use shortcuts such as `q` to close the screen or `?` to open help.
- Switch focus between the menu bar, content area, and status bar.
- Click a row or button when the terminal supports mouse reporting.
- Use the mouse wheel to scroll a list if both the view and terminal support it.

Spring Shell 3.4's Terminal UI is still marked as an experimental feature whose API may change. When using it in production, pin your Spring Shell version, test on target terminals, and consult the documentation for the exact version running.

## 2. How Do TerminalUI and EventLoop Work Together?

`TerminalUI` is the primary coordinator. It manages the terminal, view tree, focus, modal views, and event loop. `EventLoop` receives events and dispatches them across the UI lifecycle.

Event types in `EventLoop.Type` include:

| Type | Contents |
|---|---|
| `KEY` | Keyboard bindings and key events from the terminal. |
| `MOUSE` | Mouse events from the terminal. |
| `SIGNAL` | Terminal signals such as resize or system signals forwarded into the loop. |
| `SYSTEM` | System events, such as redraw requests. |
| `VIEW` | Events emitted by views, such as selection changes or button activations. |
| `USER` | Custom events dispatched into the loop by the application. |
| `TASK` | Task-related events in the event loop. |

All events in the loop are represented as Spring `Message` instances. When handling a specific category, use filtered streams such as `keyEvents()`, `mouseEvents()`, `signalEvents()`, or `viewEvents(...)` instead of manually parsing every message.

~~~mermaid
flowchart TD
    A[Terminal / JLine] --> B[TerminalUI]
    B --> C[EventLoop]
    C --> D[KEY events]
    C --> E[MOUSE events]
    C --> F[SIGNAL / SYSTEM events]
    C --> G[VIEW / USER / TASK events]
    D --> H[Key handler of focused view]
    E --> I[Mouse handler of view]
    F --> J[Update status / redraw]
    G --> K[Update state and navigate]
    H --> L[View tree re-renders]
    I --> L
    J --> L
    K --> L
~~~

`TerminalUI.run()` starts the execution loop and blocks until the loop ends. Therefore, UI startup code typically calls `run()` after creating views, configuring the root, and registering required listeners.

## 3. Initializing TerminalUI and the Root View

Spring Shell 3.x provides `TerminalUIBuilder` to create `TerminalUI`. A simple view can use `BoxView` as the root:

~~~java
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.BoxView;

public class DashboardScreen {

    private final TerminalUIBuilder terminalUIBuilder;

    public DashboardScreen(TerminalUIBuilder terminalUIBuilder) {
        this.terminalUIBuilder = terminalUIBuilder;
    }

    public void show() {
        TerminalUI ui = terminalUIBuilder.build();
        BoxView root = new BoxView();

        ui.configure(root);
        ui.setRoot(root, true);
        ui.run();
    }
}
~~~

`configure(root)` attaches necessary services such as the event loop, theme resolver, and `ViewService` to the view. `setRoot(root, true)` sets the root view and requests full-screen rendering. `run()` starts receiving events and rendering the interface.

In real applications, the root is typically an `AppView` holding the content area, menu, and status bar, or a `BoxView` containing child views arranged as needed. Do not read keys manually from `Terminal.reader()` when using `TerminalUI`, because the event loop and view handlers own the input stream.

## 4. Subscribing to Global Keyboard Events

`EventLoop.keyEvents()` returns a `Flux<KeyEvent>`. `KeyEvent` is a record containing the key code and input data. Useful methods:

- `isKey(int)` checks whether the event matches a key code.
- `hasCtrl()` checks whether the Ctrl modifier was pressed alongside the key.
- `getPlainKey()` retrieves the key code without modifiers.
- `key()` and `data()` return the raw event data.

Example registering a listener to observe Enter and Ctrl+C:

~~~java
import reactor.core.Disposable;

import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.event.EventLoop;
import org.springframework.shell.component.view.event.KeyEvent;

private void observeKeys(TerminalUI ui) {
    EventLoop eventLoop = ui.getEventLoop();

    Disposable keySubscription = eventLoop.keyEvents()
            .subscribe(event -> {
                if (event.isKey(KeyEvent.Key.Enter)) {
                    logger.debug("User pressed Enter");
                }
                else if (event.hasCtrl()
                        && event.getPlainKey() == KeyEvent.Key.c) {
                    logger.debug("User pressed Ctrl+C");
                }
            });

    // EventLoop automatically disposes the subscription when the loop ends.
    eventLoop.onDestroy(keySubscription);
}
~~~

`logger` is the application logger. Global listeners fit application-level shortcuts, telemetry, or handling events not belonging to a single view. Avoid handling the same action in both a global listener and a view's key binding, as one key press could trigger the action twice.

If only a specific view needs to respond to a key, register the binding on that view instead. This keeps keyboard logic close to the state the view manages and lets the focused view decide how to handle events.

## 5. Key Bindings, Hotkeys, and Precedence

`AbstractView` provides methods to register bindings:

- `registerKeyBinding(...)`: binds a key to a `Runnable`, command, or `KeyBindingConsumer`.
- `registerHotKeyBinding(...)`: binds a shortcut evaluated before regular key bindings.
- `registerViewCommand(...)`: registers an internal view command.

Built-in views already come with default bindings suited to their roles. When creating a custom view or overriding default behavior, bindings are typically registered inside `initInternal()`. For example, a list view supporting Up/Down arrows and `q`:

~~~java
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.component.view.event.KeyEvent;

public class ResultsView extends BoxView {

    private int selectedIndex;

    @Override
    protected void initInternal() {
        super.initInternal();

        registerKeyBinding(KeyEvent.Key.CursorDown, this::selectNext);
        registerKeyBinding(KeyEvent.Key.CursorUp, this::selectPrevious);
        registerHotKeyBinding(KeyEvent.Key.q, this::requestClose);
    }

    private void selectNext() {
        selectedIndex++;
    }

    private void selectPrevious() {
        selectedIndex = Math.max(0, selectedIndex - 1);
    }

    private void requestClose() {
        // Send close-view request or navigate back to the previous screen.
    }
}
~~~

This snippet illustrates binding registration. The application should add an upper bound check for `selectedIndex`, item selection logic, and navigation behavior when closing the view. `KeyEvent.Key` provides constants for special keys like `CursorUp`, `CursorDown`, `Enter`, and `Tab`, alongside regular characters.

Hotkeys are evaluated before a view's regular key bindings. This is helpful for global keys like opening help or requesting exit, but avoid hijacking keys that an input view needs for text entry.

## 6. Focus Determines Which View Receives Keys

Focus determines which view is the target for keyboard interaction. `TerminalUI` implements `ViewService`, providing:

- `setFocus(view)` to move focus to a view.
- `setFocus(null)` to clear current focus.
- `getModal()` and `setModal(view)` to manage modal views.

Every `View` exposes `hasFocus()` to check focus state and a `focus(view, boolean)` callback invoked when the view gains or loses focus.

Example moving focus to a search field after the UI is configured:

`terminalUIBuilder` is an injected bean as shown in section 3; `mainView`, `menuBarView`, `statusBarView`, and `searchView` were created beforehand.

~~~java
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.AppView;
import org.springframework.shell.component.view.control.View;

TerminalUI ui = terminalUIBuilder.build();
AppView root = new AppView(mainView, menuBarView, statusBarView);

ui.configure(root);
ui.setRoot(root, true);
ui.setFocus(searchView);
ui.run();
~~~

`mainView`, `menuBarView`, `statusBarView`, and `searchView` are views already constructed and attached to the appropriate UI tree. `setFocus(searchView)` instructs the search view to receive initial focus.

When focus changes, a view can update its visual state:

~~~java
@Override
public void focus(View view, boolean focus) {
    super.focus(view, focus);
    if (focus) {
        // Mark view as actively receiving keyboard input.
    }
    else {
        // Stop input state or remove focus highlight if needed.
    }
}
~~~

Do not assume focus automatically cycles across components in order when an application has multiple interactive regions. Explicitly define which key moves focus, which view receives keys, and how the user returns to the previous region.

## 7. AppView Coordinates Menu, Content, and Status Bar

`AppView` is an application-level layout view, typically containing:

- `MenuBarView` at the top.
- Main content view in the center.
- `StatusBarView` at the bottom.

Under `AppView`'s rules, when the menu has focus, it is asked to handle keys first; then the main content view is asked. Finally, Left/Right arrow keys can emit an `AppViewEvent` requesting a selection change. Hotkeys are processed in the order of main, menu, and status.

This separates application-level navigation from each view's internal navigation. For example, Up/Down keys can move selection inside the focused menu, while Left/Right can switch menu groups or selection areas at the `AppView` level.

If a view needs to open a dialog, it can call `setModal(dialogView)`. When closing the dialog, call `setModal(null)`. A modal view receives priority interaction while displayed; restore focus to an appropriate view after closing the modal.

## 8. Receiving Mouse Events via EventLoop

`EventLoop.mouseEvents()` returns a `Flux<MouseEvent>`. `MouseEvent` contains:

- `x()` and `y()`: event coordinates.
- `mouse()`: raw mouse data from `org.jline.terminal.MouseEvent`.
- `hasType()`, `hasButton()`, and `hasModifier()` to inspect event flags.
- `has(mask)` to test a specific bit mask.

Event types include `Pressed`, `Released`, `Moved`, `Dragged`, and `Wheel`. Common buttons include `Button1`, `Button2`, `Button3`, `WheelUp`, and `WheelDown`.

Example observing left mouse clicks:

~~~java
import reactor.core.Disposable;

import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.event.EventLoop;
import org.springframework.shell.component.view.event.MouseEvent;

private void observeMouse(TerminalUI ui) {
    EventLoop eventLoop = ui.getEventLoop();

    Disposable mouseSubscription = eventLoop.mouseEvents()
            .subscribe(event -> {
                if (event.has(MouseEvent.Type.Pressed)
                        && event.has(MouseEvent.Button.Button1)) {
                    logger.debug("Click at x={}, y={}", event.x(), event.y());
                }
            });

    eventLoop.onDestroy(mouseSubscription);
}
~~~

This example only logs the click. To select an item, the application must determine which view's bounds contain the coordinates, translate terminal coordinates to local view coordinates, and update selection state. Do not assume every terminal reports coordinates or mouse events identically without testing in the deployment environment.

## 9. Registering Mouse Bindings Directly Inside a View

When a click only applies within a single view, you can use `registerMouseBinding(...)` in `AbstractView`. The first parameter is a mask combining event type and mouse button; the second receives the `MouseEvent`.

~~~java
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.component.view.event.MouseEvent;

public class SelectableListView extends BoxView {

    @Override
    protected void initInternal() {
        super.initInternal();

        registerMouseBinding(
                MouseEvent.Type.Pressed | MouseEvent.Button.Button1,
                event -> {
                    int x = event.x();
                    int y = event.y();
                    selectItemAt(x, y);
                });
    }

    private void selectItemAt(int x, int y) {
        // Map coordinates to a list row and update selection.
    }
}
~~~

This binding maps left-click to item selection. For wheel handling, register masks combining `MouseEvent.Type.Wheel` with `MouseEvent.Button.WheelUp` or `WheelDown`. Only handle actions that the view genuinely supports.

## 10. MouseHandler: Consumed, Focus, and Capture

For advanced mouse handling, `View.getMouseHandler()` returns a `MouseHandler`. The handler receives `MouseHandlerArgs` and returns a `MouseHandlerResult` containing three key decisions:

- `consumed`: whether the event was handled by the view.
- `focus`: the view requesting focus after the event.
- `capture`: the view requesting to continue receiving related events, such as during a drag operation.

`MouseHandler.resultOf(event, consumed, focus, capture)` constructs the result. Multiple handlers can be composed via `thenIfConsumed(...)`, `thenIfNotConsumed(...)`, or `thenConditionally(...)`.

Example processing flow:

1. The user presses the mouse button over a view.
2. The view checks coordinates to see if the event falls inside its interactive bounds.
3. If handled, the handler returns `consumed=true`.
4. If the click should transfer focus, return that view in the `focus` field.
5. If a drag operation needs to keep receiving events when the cursor moves outside the initial bounds, set `capture` accordingly.

Do not mark every event as consumed. If a view does not handle the click, let the event continue to other handlers or parent views.

## 11. Mouse Support Depends on the Terminal and Runtime Environment

Spring Shell provides the API to receive and handle `MouseEvent`, yet whether events actually arrive depends on the terminal emulator, connection protocol, and mouse reporting support. Some environments only forward keystrokes; others support clicks but not full drag or wheel events.

Scenarios to test:

- Whether the terminal emulator sends mouse reporting sequences.
- Whether the application runs inside SSH, tmux, screen, or an IDE's integrated terminal.
- Whether left-click, right-click, wheel, and drag map to expected events.
- Whether click coordinates align with the layout after terminal resizing.
- Whether the user can still complete operations using the keyboard when mouse events do not arrive.

Design interfaces keyboard-first: every critical action must have a keyboard path. The mouse is an enhancement when supported by the environment; never rely on clicking as the sole way to select, confirm, or close a screen.

## 12. Redrawing and Updating State in the Event Loop

`TerminalUI.redraw()` queues a full-screen repaint request onto the event loop. This is how you ask the UI to update after state changes. Typically, view bindings are dispatched through the event loop to preserve update and rendering order.

Example after receiving data from a background task:

~~~java
viewModel.setStatus("Sync completed");
terminalUI.redraw();
~~~

This snippet assumes state is updated on a UI-safe control thread. If data arrives from a worker thread, dispatch a typed Spring `Message<?>` via `EventLoop.dispatch(...)` and let a processor or subscriber handle that message on the event loop before mutating the view model. The `dispatch(...)` API accepts a message or `Publisher<Message<?>>`, not a raw `Runnable`. Never mutate view state directly from multiple threads unless the view is explicitly designed to be thread-safe.

When sending custom events, `EventLoop.dispatch(Message<?>)` pushes a message onto the loop. With Reactor streams, you can dispatch a `Publisher` such as `Mono` or `Flux`. Tie listeners to the view lifecycle and dispose subscriptions when the view or event loop exits.

## 13. Common Issues

**Keys do not reach the right view:** verify which view has focus using `hasFocus()` and check where the application calls `setFocus(...)`. If using `AppView`, check whether the menu currently holds focus.

**Hotkey does not trigger:** check that the binding was registered inside `initInternal()` and is not intercepted earlier by a higher-priority handler. Avoid assigning the same key to a global hotkey and regular text-entry actions.

**One key press triggers twice:** check whether the application handles the same event in both `keyEvents()` and `registerKeyBinding(...)`.

**Clicks have no effect:** confirm the terminal emits mouse events, the view has a mouse handler registered, and click coordinates fall within the view bounds. If the environment lacks mouse support, provide keyboard navigation alternatives.

**Click selects the wrong row after resize:** recompute layout and hit-test regions from the view's current rectangle; do not retain stale coordinates after the terminal changes size.

**Subscription keeps running after UI closes:** retain the `Disposable` returned by `subscribe()` and register it with `eventLoop.onDestroy(...)` or the view lifecycle.

**UI does not redraw after data updates:** mutate state via the event loop or call `TerminalUI.redraw()` after state has been updated on the proper thread.

## 14. Testing Keys, Focus, and Mouse Input

Test at both view-logic level and real-terminal level:

1. Arrow keys move selection by exactly one step.
2. Enter activates the currently selected item.
3. Hotkeys are evaluated before regular key bindings as designed.
4. Moving focus to an input view routes keystrokes to that view.
5. `AppView` processes keys in menu, main, and app-level navigation order.
6. Left-clicking at a row's coordinates selects the right item.
7. Mouse wheel scrolls in the expected direction when the terminal sends wheel events.
8. Dragging continues receiving events when the view requests mouse capture.
9. Terminal resizing recalculates layouts and hit-test areas.
10. Event subscriptions are disposed when the event loop ends.
11. All critical operations remain usable via keyboard alone.

Integration tests should run inside a pseudo-terminal or real terminal emulator to verify that JLine actually receives mouse reporting and special keys. Unit tests on `KeyEvent` or `MouseEvent` only verify event-handling logic; they do not prove the terminal emulator will emit those events in deployment.

## 15. Interaction Implementation Workflow

1. Create `TerminalUI` and configure the root view.
2. Set the initial focused view with `setFocus(...)`.
3. Rely on built-in views' default bindings when they already meet requirements.
4. Register custom key bindings and hotkeys inside `AbstractView.initInternal()` when custom behavior is needed.
5. Use `EventLoop.keyEvents()` for global key handling or event observation.
6. Use `EventLoop.mouseEvents()` or `registerMouseBinding(...)` when the terminal supports mouse input.
7. Explicitly define which view receives focus and which view captures mouse actions.
8. Dispose subscriptions according to the event loop or view lifecycle.
9. Test on target terminals both with and without mouse support.
10. Ensure every critical operation remains operable via keyboard.

## Summary

In Spring Shell 3.x, `TerminalUI` coordinates the view tree and `EventLoop` to process keyboard, mouse, and system events. `keyEvents()` and `mouseEvents()` provide typed event streams; `AbstractView` supports registering key bindings, hotkeys, and mouse bindings; `setFocus(...)` determines which view receives keyboard input. `MouseHandler` can also mark events as consumed, request focus, or capture drag operations. Mouse input works only when the terminal and transport support mouse reporting, so design keyboard-first and test on real runtime environments.

## References

- [Spring Shell 3.4 – Terminal UI Introduction](https://docs.spring.io/spring-shell/reference/3.4/tui/intro/index.html)
- [Spring Shell 3.4 – EventLoop](https://docs.spring.io/spring-shell/reference/3.4/tui/events/eventloop.html)
- [Spring Shell 3.4 – Key Handling](https://docs.spring.io/spring-shell/reference/3.4/tui/events/key.html)
- [Spring Shell 3.4 – Mouse Handling](https://docs.spring.io/spring-shell/reference/3.4/tui/events/mouse.html)
- [Spring Shell 3.4 – AppView](https://docs.spring.io/spring-shell/reference/3.4/tui/views/app.html)
- [Spring Shell 3.4 – View Development and Bindings](https://docs.spring.io/spring-shell/reference/3.4/appendices/tui/viewdev.html)
- [Spring Shell 3.4 API – TerminalUI](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/TerminalUI.html)
- [Spring Shell 3.4 API – TerminalUIBuilder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/TerminalUIBuilder.html)
- [Spring Shell 3.4 API – EventLoop](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/EventLoop.html)
- [Spring Shell 3.4 API – KeyEvent](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/KeyEvent.html)
- [Spring Shell 3.4 API – MouseEvent](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/MouseEvent.html)
- [Spring Shell 3.4 API – AbstractView](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/AbstractView.html)
- [Spring Shell 3.4 API – AppView](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/AppView.html)
- [Spring Shell 3.4 API – ViewService](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ViewService.html)
- [Spring Shell 3.4 API – MouseHandler](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/MouseHandler.html)
- [Spring Shell 3.4 API – MouseHandlerResult](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/MouseHandler.MouseHandlerResult.html)
