# Scope of TerminalUI and Differences from Sequential Command Lines

Spring Shell is commonly used as a REPL: the user enters a command, the shell parses the command name and options, executes it, and displays the result before accepting the next line. This approach works well for administrative operations, lookups, and automation. However, some applications require a screen with multiple simultaneous regions, selectable lists, status bars, dialogs, focus management, and continuous key handling. For these needs, Spring Shell 3.x provides the Terminal UI API.

`TerminalUI` is the coordinator for a terminal interface built on a view and event-loop model. It connects the terminal, keyboard/mouse events, the view tree, and screen redraws. A view can contain multiple child views; views receive focus and handle their own events. Because of this, Terminal UI operates more like a GUI application than a command that simply prints output to the terminal.

This lesson defines the scope of TerminalUI and how to choose among three levels of interaction:

- **Command REPL:** a command line is parsed and executed turn by turn.
- **ComponentFlow:** a wizard consisting of sequential input or selection steps.
- **TerminalUI:** an interactive screen with multiple views, layouts, and an event loop.

After this lesson, you will be able to:

- Explain the responsibilities of `TerminalUI`, `View`, `EventLoop`, and `ViewService`.
- Distinguish screen-based interfaces from sequential command lines.
- Recognize built-in views such as `GridView`, `ListView`, `MenuView`, `InputView`, `ProgressView`, and `DialogView`.
- Initialize `TerminalUI`, attach a root view, and run the event loop.
- Understand when to use `ViewComponent` for a view that does not occupy the full screen.
- Choose the right tool among REPL, `ComponentFlow`, and TerminalUI.
- Identify the requirements of an interactive terminal and fallback strategies for non-interactive mode.

> This content uses the Spring Shell 3.3.x API in the `org.springframework.shell.component.view` and `org.springframework.shell.component.view.control` packages. This is the Spring Shell 3.x Terminal UI API, not an HTML/web UI API.

## 1. Command REPL and TerminalUI Solve Two Styles of Interaction

In a REPL, the user enters a line and presses Enter. The shell receives the input, parses the command and arguments, invokes the corresponding method, handles the result, and returns to the prompt. Each command is usually an independent operation.

For example:

~~~text
shell:>orders list --status OPEN
shell:>orders show --id 1024
shell:>orders close --id 1024
~~~

TerminalUI uses a screen that persists across an interaction session. Instead of typing a command for every action, the user can move focus between regions, select a row in a list, open a dialog, or monitor progress in another view.

Example layout of an order management screen:

~~~text
+----------------------------------------------------------------+
| ORDERS       Dashboard   Orders   Customers   Settings         |
+-------------------------------+--------------------------------+
| Order List                    | Order Details                  |
| > #1024  OPEN   Nguyen An     | ID: 1024                       |
|   #1023  PAID   Tran Binh     | Customer: Nguyen An            |
|   #1022  OPEN   Le Chi        | Status: OPEN                   |
|                               |                                |
|                               | [Open] [Close] [Cancel]        |
+-------------------------------+--------------------------------+
| ↑↓ Move   Enter Open   Esc Back                  Connecting    |
+----------------------------------------------------------------+
~~~

In this example, the list and details pane appear together. The user switches focus, selects an order, and triggers an action without returning to the prompt after each operation.

| Aspect | Command REPL | TerminalUI |
|---|---|---|
| Unit of interaction | A single command line | A screen composed of multiple views |
| Control flow | Input → parse → run → display → prompt | Event loop receives events and updates views |
| Navigation | Command names, options, arguments | Focus, shortcuts, keyboard/mouse events |
| Layout | Sequential text output | Grid, menu, list, dialog, status bar |
| State | Typically lives in command parameters/results | Views and models hold state during the UI session |
| Automation | Well suited for scripts and pipes | Requires an interactive terminal for full use |

TerminalUI does not replace Spring Shell's parser, command catalog, help, or option completion mechanism. It provides an additional UI layer for presenting and controlling interaction.

## 2. Three Levels of Interaction in Spring Shell

Not every application needs to build a multi-region screen. Spring Shell provides different levels of abstraction:

| Need | Tool | How It Works |
|---|---|---|
| Run an operation and return a result | `@ShellMethod` or `CommandRegistration` | The user invokes a command; the shell executes it and displays the result |
| Collect a set of inputs step by step | `ComponentFlow` | Runs a wizard consisting of input, confirmation, and selector prompts |
| Maintain a multi-region screen with continuous interaction | `TerminalUI` | An event loop coordinates views, focus, key/mouse input, and redraws |

Example using the same project-creation workflow:

- With REPL: `project create --name billing --region ap-southeast-1`.
- With `ComponentFlow`: prompt for name, select region, confirm, and return the result.
- With TerminalUI: display the project list, details pane, and action menu on the same screen.

`ComponentFlow` fits when the user needs to complete a short input workflow. TerminalUI fits when the user needs to observe and control multiple pieces of state within the same session. If you only need a list or table of results before returning to the prompt, a command REPL is usually simpler.

## 3. TerminalUI as the Screen Coordinator

`TerminalUI` is created with an `org.jline.terminal.Terminal`. It provides the following core capabilities:

- Holding the application's root view.
- Creating and managing the `EventLoop`.
- Dispatching keyboard and mouse events.
- Managing focus and modal views.
- Passing the `ThemeResolver`, theme name, and `ViewService` configuration down to views.
- Redrawing the entire screen when state changes.
- Running the interaction loop until an exit is requested.

Component diagram:

~~~mermaid
flowchart TD
    A[Terminal / JLine] <--> B[TerminalUI]
    B <--> C[EventLoop]
    B --> D[Root View]
    D --> E[Child Views: Grid / List / Input]
    D --> F[Menu / Status bar]
    D --> G[Modal / Dialog]
    C --> H[Key events]
    C --> I[Mouse events]
    H --> D
    I --> D
    D --> J[Screen redraw]
    J --> A
~~~

`TerminalUI` is not a view itself. It is the coordinator; `View` is the component that renders content. Each view can draw content, contain child views, receive focus, and register handlers for keys or mouse input.

## 4. Views and the UI Tree

The `View` interface is the base contract for visual components. A view can render itself and contain zero or more child views. Commonly used views:

| View | Role |
|---|---|
| `BoxView` | Content area that can have a border and title |
| `GridView` | Arranges child views by rows and columns |
| `AppView` | Application frame with main area, menu bar, status bar, and modal system |
| `MenuBarView` | Displays menu items horizontally |
| `MenuView` | Displays a menu or submenu |
| `ListView` | Vertical selectable list |
| `InputView` | Text input area |
| `ButtonView` | Activatable button |
| `DialogView` | Dialog box with content and action buttons |
| `ProgressView` | Progress bar or indicator |
| `StatusBarView` | Displays status items horizontally |
| `WindowView` | Window container holding other content |

`AppView` is a convenient choice for organizing an application screen. Its constructor accepts three views: the main area, the menu bar, and the status bar. `AppView` also manages a modal window system to display dialogs or overlays when needed.

Example UI frame:

~~~java
import org.springframework.shell.component.view.control.AppView;
import org.springframework.shell.component.view.control.GridView;
import org.springframework.shell.component.view.control.MenuBarView;
import org.springframework.shell.component.view.control.StatusBarView;
import org.springframework.shell.component.view.control.View;

GridView mainView = new GridView();
mainView.setTitle("Order Management");

MenuBarView menuBar = MenuBarView.of();
StatusBarView statusBar = new StatusBarView();

View rootView = new AppView(mainView, menuBar, statusBar);
~~~

This example builds a frame with a main content area, an empty menu bar, and a status bar. A real application will add child views to `GridView` and create menu items and status items according to business requirements.

### GridView and Adaptive Layout

`GridView` is a container for placing views at row/column coordinates. The `addItem(...)` method accepts a view, position, row/column span, and minimum screen dimensions required to apply that layout.

~~~java
GridView grid = new GridView();
grid.setTitle("Dashboard");
grid.setColumnSize(2, -3);
~~~

`setColumnSize(...)` controls how width is distributed:

- Values greater than 0 specify an absolute column width.
- Values less than or equal to 0 represent a proportion of the remaining space.
- A value of `-3` receives three times the width of a `-1` column.

You can add the same view at multiple positions with different minimum size thresholds. This allows the layout to use a single column on narrow terminals and multiple columns when the screen is wide enough.

## 5. EventLoop and Interactive Events

`EventLoop` is the event dispatch hub during a component's lifecycle. It receives Spring `Message` instances and provides specialized event streams such as:

- `keyEvents()` for keyboard events.
- `mouseEvents()` for mouse events.
- `viewEvents(...)` for events emitted by views.
- `signalEvents()` and `systemEvents()` for their respective event types.

A view can provide a `KeyHandler`, `MouseHandler`, and hotkey handler. `TerminalUI` wires the event loop and `ViewService` into views when configuring the UI tree.

Example interaction flow:

1. The user presses the Down arrow key.
2. Terminal/JLine translates the action into a key event.
3. The event loop forwards the event to the handler of the currently focused view.
4. The handler updates the selected item.
5. The view requests a redraw to reflect the new state.

~~~mermaid
sequenceDiagram
    participant U as User
    participant T as Terminal/JLine
    participant E as EventLoop
    participant V as Focused View
    participant S as Screen
    U->>T: Press Down key
    T->>E: KeyEvent
    E->>V: Dispatch event
    V->>V: Update selection
    V->>S: Request redraw
    S-->>U: Display selected row
~~~

You should not handle interactions by reading `System.in` directly alongside TerminalUI. The terminal and event loop already manage the input stream; another reader can contend for input and cause key presses to be lost or misprocessed.

## 6. Initializing TerminalUI and Running a Screen

You can create `TerminalUI` directly or use `TerminalUIBuilder`. The builder lets you provide a customizer, a `ThemeResolver`, and a theme name. After creating the UI, attach the root view and call `run()`:

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.View;
import org.springframework.shell.style.ThemeResolver;

public void showDashboard(
        Terminal terminal,
        ThemeResolver themeResolver,
        View rootView) {

    TerminalUI terminalUI = new TerminalUIBuilder(terminal)
            .themeResolver(themeResolver)
            .themeName("default")
            .build();

    terminalUI.setRoot(rootView, true);
    terminalUI.run();
}
~~~

`setRoot(rootView, true)` instructs the root view to use full-screen mode. `run()` starts the event loop and blocks the calling thread until the loop terminates. If you do not want to occupy the entire terminal, you can set `fullScreen` to `false` or customize the display area with `setNonfullScreenViewRect(...)` and `setFullScreenViewRect(...)`.

While the UI is running, the application should not continue printing arbitrary log lines to the same terminal, as that output can corrupt the screen layout. Use views, the status bar, or the UI's notification mechanism to update displayed information.

## 7. Running a Non-Fullscreen View with ViewComponent

Not every view needs a full-screen application. Spring Shell 3.x provides `ViewComponent` to run a view in non-fullscreen mode. It can run synchronously via `runBlocking()` or asynchronously via `runAsync()`.

`ViewComponentBuilder` accepts a `TerminalUIBuilder`, `ViewComponentExecutor`, and `Terminal`, then creates a `ViewComponent` for a view:

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.component.ViewComponent;
import org.springframework.shell.component.ViewComponentBuilder;
import org.springframework.shell.component.ViewComponentExecutor;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.View;

public void showInlineView(Terminal terminal, View view) throws Exception {
    try (ViewComponentExecutor executor = new ViewComponentExecutor()) {
        ViewComponent component = new ViewComponentBuilder(
                new TerminalUIBuilder(terminal),
                executor,
                terminal)
                .build(view);

        component.setUseTerminalWidth(true);
        component.runBlocking();
    }
}
~~~

`ViewComponent` is appropriate when a command needs to display a view in the regular terminal area and then return control to the shell. The executor can be managed with try-with-resources because it implements `AutoCloseable`.

With `runAsync()`, the return value is a `ViewComponentRun`, which allows tracking status or requesting cancellation of the run. Use asynchronous mode when the command needs to continue coordinating other work while the view is active; make sure it is clear who owns the executor and when it should be closed.

## 8. When to Choose TerminalUI Instead of ComponentFlow?

Both APIs support interactivity, but they serve different levels of complexity:

| Criterion | ComponentFlow | TerminalUI |
|---|---|---|
| Goal | Step-by-step input wizard | Interactive screen-based application |
| Layout | Usually one component at a time | Multiple views displayed simultaneously |
| Navigation | Step order and next branch | Focus, keys, mouse, menus, modals |
| State | Context per component and flow result | View state and application model |
| Customization | Component templates/renderers | View tree, layout, event handlers, and theme |
| Complexity | Low to medium | Medium to high |

Choose `ComponentFlow` when you need to ask for a name, select an environment, and confirm. Choose TerminalUI when the user needs to view a list and details at the same time, interact across multiple regions, update progress, or open dialogs in a long-lived screen.

There is no need to build a TerminalUI just to ask a single confirmation question or pick one value. Higher-level interactive components already exist for those cases.

## 9. TerminalUI and Spring Shell's Command Loop

Spring Shell's REPL and TerminalUI can share a terminal, but they are two distinct control loops:

| Loop | Responsibility |
|---|---|
| Shell REPL | Reads command lines, parses, looks up commands, binds arguments, executes, and displays results |
| TerminalUI EventLoop | Receives key/mouse events, updates views, manages focus/modals, and redraws |

An application can launch a UI screen from a command. When the screen closes, the command method resumes or finishes, and the shell can display the prompt again. When designing this integration, clearly define who controls the terminal at any given moment and avoid having both loops read input simultaneously.

Example call flow:

~~~text
shell:>dashboard
        |
        v
TerminalUI.run()
        |
        v
User interacts with the screen
        |
        v
Event loop ends
        |
        v
Command returns result
        |
        v
shell:>
~~~

TerminalUI does not automatically translate key presses into Spring Shell commands. If the user selects Orders in a menu, the view's handler must update the screen or call the corresponding service. If you want to execute a shell command, the application must explicitly integrate with the command layer by design.

## 10. Terminal Requirements and Non-Interactive Mode

TerminalUI requires an interactive terminal capable of receiving keys, redrawing display regions, and managing the cursor. Environments such as CI, schedulers, pipes, or redirected output typically do not provide a full TTY experience.

Before launching the UI, the application should determine whether the command is running in an interactive or automated environment. When no interactive terminal is available:

- Return plain text output.
- Provide options to select items or pass values directly.
- Use tables, JSON, or CSV for structured output.
- Do not wait for key presses or open dialogs.
- Keep exit codes meaningful for the calling process.

For example, instead of requiring the user to open a menu to choose a status:

~~~text
orders browse
~~~

an automated command should accept the status via an option:

~~~text
orders list --status OPEN --page 0 --size 50
~~~

Do not assume the terminal supports mouse input. Important operations should have corresponding navigation keys or keyboard shortcuts so they remain usable on keyboard-only terminals.

## 11. Lifecycle and Resource Cleanup

A TerminalUI may hold an event loop, views, subscriptions, and terminal resources throughout a session. When the screen ends, ensure that:

- The event loop and subscriptions attached to views are released.
- Background tasks or timers do not continue emitting events to destroyed views.
- Executors created by the application are closed in a timely manner.
- Modals and focus are restored to a valid state before exiting.
- The terminal is not left in raw mode or with a hidden cursor after the command finishes.
- Commands do not continue writing data to the terminal while the UI holds display control.

`AbstractView` provides `onDestroy(...)` to register a `Disposable` that should be disposed when the view ends. Use this mechanism for subscriptions or reactive tasks whose lifecycle is tied to the view. For executors, use lifecycle beans or try-with-resources when ownership scope is short.

Do not keep a global subscription alive indefinitely if it only serves a single screen. When the user closes the screen, any work dedicated solely to that screen should also stop or be cleanly handed off.

## 12. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Screen does not appear | `setRoot(...)` or `run()` was not called | Attach the root view before running the event loop |
| UI occupies the full terminal unexpectedly | `setRoot(view, true)` enables fullscreen | Use `false` or `ViewComponent` for non-fullscreen views |
| Key presses do not control the view | View has no handler or does not have focus | Check key handlers, focus, and the event loop |
| Screen layout breaks when another command prints output | Multiple components write to the terminal at once | Let only the UI manage output while the event loop is running |
| Dialog does not close or receive focus | `ViewService`/modal is not used or handler does not emit the right event | Check `setModal`, focus, and view events |
| UI runs but does not update | View modifies the model without redrawing or events do not reach the handler | Check dispatch, event loop, and redraw calls |
| Application does not exit after closing the view | Subscriptions, executors, or background tasks are still active | Dispose resources along with the view lifecycle and close executors |
| UI does not work in CI | No TTY or interactive input available | Use command options and plain output |
| Mouse does not work | Terminal or environment does not support mouse reporting | Provide alternative key bindings |
| Hard to test because UI takes over the screen | Business logic is tightly coupled to views | Separate services/models from views and test event handlers independently |

## 13. Checklist for Choosing the Right Scope

- Use command REPL for single-shot operations with clear inputs and outputs.
- Use `ComponentFlow` for step-by-step input wizards.
- Use `TerminalUI` when multiple display regions, focus, key/mouse input, and an event loop are needed.
- Use `AppView` when you need a main/menu/status/modal frame.
- Use `GridView` to lay out child views according to terminal size.
- Attach the root view and configure the theme before calling `run()`.
- Decide between fullscreen and non-fullscreen mode.
- Use `ViewComponent` for a view that does not occupy the whole screen.
- Do not let REPL and TerminalUI read from the same terminal simultaneously.
- Provide a text/script fallback when no TTY is available.
- Release subscriptions, executors, and resources along with the view lifecycle.
- Separate business logic from views for easier testing.

## 14. Practice Exercise

Create a simple `orders dashboard` screen:

1. Create a `GridView` as the main content area.
2. Use `AppView` to combine the main area, `MenuBarView`, and `StatusBarView`.
3. Create `TerminalUI` via `TerminalUIBuilder`, set a theme, and attach the root view.
4. Run `TerminalUI.run()` inside a `dashboard` command.
5. Add a `ListView` displaying orders and a details view.
6. Arrange both views in `GridView`; use `setColumnSize(...)` so the details area is wider than the list.
7. Register handlers for navigation keys and selecting a row.
8. When the selected row changes, update the details area and request a redraw.
9. Add a `DialogView` to confirm closing an order.
10. Close the event loop and verify the command returns to the prompt.
11. Create another command that displays a non-fullscreen view using `ViewComponent.runBlocking()`.
12. Run the application in a non-TTY environment and provide the `orders list --status OPEN` command as a fallback path.

Once finished, explain why the dashboard screen needs TerminalUI while listing orders can use a command REPL.

## References

- [Spring Shell 3.3 – TerminalUI API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUI.html): role in coordinating the terminal, event loop, root view, modals, and redraws.
- [Spring Shell 3.3 – TerminalUIBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUIBuilder.html): building and configuring TerminalUI.
- [Spring Shell 3.3 – View API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/View.html): view contract, focus, key/mouse handlers, and event loop.
- [Spring Shell 3.3 – EventLoop API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/event/EventLoop.html): dispatching events in the component lifecycle.
- [Spring Shell 3.3 – View controls](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/package-summary.html): built-in views such as AppView, GridView, ListView, MenuView, DialogView, and ProgressView.
- [Spring Shell 3.3 – AppView API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/AppView.html): main region, menu bar, status bar, and modal window system.
- [Spring Shell 3.3 – GridView API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/GridView.html): row/column layout and adaptive sizing.
- [Spring Shell 3.3 – ViewComponent API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponent.html): executing a view in non-fullscreen, blocking, or asynchronous mode.
- [Spring Shell 3.3 – ViewComponentBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponentBuilder.html): creating a ViewComponent from terminal, builder, and executor.
