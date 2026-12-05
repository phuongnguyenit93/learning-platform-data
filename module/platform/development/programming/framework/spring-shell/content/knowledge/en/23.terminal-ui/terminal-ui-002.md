# AppView and View Tree Organization

A terminal application with multiple screens often needs a stable layout: a menu bar at the top, a content area in the middle, and a status bar at the bottom. As the number of components grows, drawing everything in a single output block becomes hard to maintain. Spring Shell 3.x provides the Terminal UI framework with a nested `View` model; `AppView` combines the main content area, menu bar, and status bar into an application interface.

This article explains how to organize the view tree, the role of `AppView`, how to use `GridView` to lay out child views, how `TerminalUI` coordinates the lifecycle, and how views exchange events. The running example is a workspace management CLI featuring a project list, details pane, action menu, and current status.

## 1. Terminal UI Is Organized as a Tree

In Spring Shell 3.x, a `View` is a UI element that can render itself and contain zero or more child views. Each view is responsible for rendering content within its assigned rectangular region, and it can also handle focus, keyboard input, mouse input, and its own commands.

A typical view tree:

```text
TerminalUI
└── AppView
    ├── MenuBarView             Menu bar
    ├── GridView                Main content area
    │   ├── ListView            Project list
    │   └── BoxView             Selected project details
    └── StatusBarView           Status and shortcuts
```

The Terminal UI framework distinguishes three concepts:

- **Control:** an object that knows its coordinate region and can draw onto a `Screen`.
- **View:** a control that can display and contain child views, and participate in the focus and event systems.
- **TerminalUI:** the component that coordinates the terminal, event loop, keyboard/mouse events, and view tree throughout the UI lifecycle.

`AppView` is a high-level `View` extending `BoxView`. It provides a built-in application layout and accepts three views: `main`, `menuBar`, and `statusBar`. Thus, you can use `GridView`, `ListView`, `DialogView`, or a custom view as the main content.

## 2. Commonly Used Foundational Views

Spring Shell 3.x includes several built-in views for assembling a terminal application:

| View | Role |
|---|---|
| `BoxView` | Content area with an optional background, title, and border |
| `GridView` | Container that arranges child views by rows, columns, and size breakpoints |
| `ListView<T>` | Vertical list with a current selection and item change/open events |
| `MenuBarView` | Horizontal menu bar, internally using `MenuView` to display menus |
| `MenuView` | Vertical menu supporting regular items and submenus |
| `StatusBarView` | Horizontal status bar with status items and optional actions |
| `InputView` | Text input field in the terminal |
| `ButtonView` | Button with border and content that emits an event when activated |
| `DialogView` | Dialog window with content and buttons |
| `WindowView` | View defining a window region inside the UI |
| `ProgressView` | Displays task progress and status |

All of these views implement `View`, so they can be nested inside a `GridView`, set as the main content of an `AppView`, or displayed as a modal via `TerminalUI.setModal(...)`.

## 3. AppView Builds the Application Frame

The `AppView` constructor accepts three arguments in order:

```java
new AppView(mainView, menuBarView, statusBarView)
```

In terms of layout, the menu bar sits at the top, the main view occupies the center region, and the status bar sits at the bottom:

```text
┌──────────────────────────────────────────────┐
│ File   Workspace   Help                      │  MenuBarView
├──────────────────────────────────────────────┤
│                                              │
│  Project         Selected                    │
│  list            project details             │  Main View
│                                              │
├──────────────────────────────────────────────┤
│ Ready   Project: catalog-api   F1 Help       │  StatusBarView
└──────────────────────────────────────────────┘
```

`AppView` also supports showing/hiding the menu bar and status bar via `setMenuBarVisible`, `setStatusBarVisible`, `toggleMenuBarVisibility`, and `toggleStatusBarVisibility`. It can also accept a theme name and `ThemeResolver` so child views share styling rules.

Crucially, `AppView` only organizes the overall frame. The detailed structure inside the main view is designed by the application, typically using one or more nested `GridView` instances.

## 4. GridView Arranges Child Views

`GridView` is a container that starts with no child views. Views can be added using `addItem(...)`:

```java
grid.addItem(view, row, column, rowSpan, colSpan,
        minGridHeight, minGridWidth);
```

Parameters:

| Parameter | Meaning |
|---|---|
| `view` | View placed into the grid |
| `row`, `column` | Starting cell, 0-based |
| `rowSpan`, `colSpan` | Number of rows and columns the view spans |
| `minGridHeight` | Minimum grid height required for this placement to be selected |
| `minGridWidth` | Minimum grid width required for this placement to be selected |

If `rowSpan` or `colSpan` is `0`, the view will not be drawn at that placement. You can add the same view multiple times at different positions to adapt the layout to terminal dimensions.

### Dividing Width and Height

`setColumnSize(int...)` and `setRowSize(int...)` specify how dimensions are divided:

- Values greater than `0` represent an absolute size in terminal columns or rows.
- Values equal to `0` or less represent a proportional share of the remaining space.
- `0` is treated as `-1`; `-3` receives three times the space of a `-1` column.
- If `setColumnSize` is not called, active columns share the width equally.

For example, allocating a fixed 24-character left column and the rest for details:

```java
GridView main = new GridView();
main.setColumnSize(24, -1);
main.addItem(projectList, 0, 0, 1, 1, 0, 0);
main.addItem(projectDetails, 0, 1, 1, 1, 0, 0);
```

Here, `projectList` occupies the 24-unit left column, and `projectDetails` takes the remaining space. If the terminal is narrower than the sum of the views' minimum sizes, the grid can overflow the display region; design breakpoints or an alternate layout for small screens.

## 5. Creating MenuBarView and StatusBarView

`MenuBarView` displays menu items horizontally. Each `MenuBarItem` contains one or more `MenuView.MenuItem` entries. A menu item can attach a `Runnable` to execute an action when the user selects it.

Example:

```java
import org.springframework.shell.component.view.control.MenuBarView;
import org.springframework.shell.component.view.control.MenuView;

MenuBarView menuBar = MenuBarView.of(
        MenuBarView.MenuBarItem.of(
                "File",
                MenuView.MenuItem.of(
                        "Refresh",
                        MenuView.MenuItemCheckStyle.NOCHECK,
                        refreshAction),
                MenuView.MenuItem.of(
                        "Quit",
                        MenuView.MenuItemCheckStyle.NOCHECK,
                        quitAction)),
        MenuBarView.MenuBarItem.of(
                "Help",
                MenuView.MenuItem.of(
                        "About",
                        MenuView.MenuItemCheckStyle.NOCHECK,
                        aboutAction)));
```

`MenuBarItem.setHotKey(...)` can assign a hotkey to open a menu. By default, Left/Right arrows move between menus and a left mouse click selects an item. `MenuBarView` does not emit its own `ViewEvent`; actions are executed through the `MenuItem`'s `Runnable`.

`StatusBarView` displays status items horizontally:

```java
import java.util.List;
import org.springframework.shell.component.view.control.StatusBarView;

StatusBarView statusBar = new StatusBarView(List.of(
        StatusBarView.StatusItem.of("Ready"),
        StatusBarView.StatusItem.of("Workspace: default")));
```

A `StatusItem` can have an action and a hotkey. When the status changes, call `statusBar.setItems(...)` and request `TerminalUI.redraw()` to update the screen.

## 6. Initializing TerminalUI and Running AppView

`TerminalUIBuilder` is the recommended way to create `TerminalUI`. The builder is auto-configured by Spring Shell and wired with required services such as the terminal, theme resolver, and customizers.

Complete example of a workspace management view tree:

```java
import java.util.List;

import reactor.core.Disposable;
import org.springframework.shell.component.message.ShellMessageBuilder;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.AppView;
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.component.view.control.GridView;
import org.springframework.shell.component.view.control.ListView;
import org.springframework.shell.component.view.control.MenuBarView;
import org.springframework.shell.component.view.control.MenuView;
import org.springframework.shell.component.view.control.StatusBarView;
import org.springframework.shell.component.view.control.MenuView.MenuItem;
import org.springframework.stereotype.Component;

@Component
public class WorkspaceTerminalApp {

    private final TerminalUIBuilder terminalUIBuilder;

    public WorkspaceTerminalApp(TerminalUIBuilder terminalUIBuilder) {
        this.terminalUIBuilder = terminalUIBuilder;
    }

    public void run() {
        TerminalUI ui = terminalUIBuilder.build();

        ListView<String> projects = new ListView<>();
        projects.setTitle("Projects");
        projects.setItems(List.of("catalog-api", "billing-api", "identity"));

        BoxView details = new BoxView();
        details.setTitle("Select a project");

        GridView main = new GridView();
        main.setColumnSize(24, -1);
        main.addItem(projects, 0, 0, 1, 1, 0, 0);
        main.addItem(details, 0, 1, 1, 1, 0, 0);

        StatusBarView status = new StatusBarView(List.of(
                StatusBarView.StatusItem.of("Ready")));

        Runnable refreshAction = () -> {
            projects.setItems(List.of("catalog-api", "billing-api", "identity"));
            status.setItems(List.of(StatusBarView.StatusItem.of("Projects refreshed")));
            ui.redraw();
        };

        Runnable aboutAction = () -> {
            status.setItems(List.of(StatusBarView.StatusItem.of("Workspace CLI 1.0")));
            ui.redraw();
        };

        Runnable quitAction = () ->
                ui.getEventLoop().dispatch(ShellMessageBuilder.ofInterrupt());

        MenuBarView menu = MenuBarView.of(
                MenuBarView.MenuBarItem.of("File",
                        MenuItem.of("Refresh", MenuView.MenuItemCheckStyle.NOCHECK, refreshAction),
                        MenuItem.of("Quit", MenuView.MenuItemCheckStyle.NOCHECK, quitAction)),
                MenuBarView.MenuBarItem.of("Help",
                        MenuItem.of("About", MenuView.MenuItemCheckStyle.NOCHECK, aboutAction)));

        AppView appView = new AppView(main, menu, status);
        ui.configure(appView);
        ui.setRoot(appView, true);

        Disposable selectionSubscription = ui.getEventLoop()
                .viewEvents(ListView.ListViewSelectedItemChangedEvent.class, projects)
                .subscribe(event -> {
                    details.setTitle("Project: " + event.args().item());
                    status.setItems(List.of(
                            StatusBarView.StatusItem.of("Selected: " + event.args().item())));
                    ui.redraw();
                });
        ui.getEventLoop().onDestroy(selectionSubscription);

        ui.run();
    }
}
```

This example demonstrates the key points:

1. `TerminalUIBuilder.build()` creates the UI coordinator.
2. `GridView` organizes the project list and the details area.
3. `MenuBarView` provides Refresh, Quit, and About actions.
4. `StatusBarView` displays the current status.
5. `AppView` combines the three areas into the application frame.
6. `ui.configure(appView)` attaches the event loop, theme resolver, and `ViewService` to the view tree.
7. `ui.setRoot(appView, true)` sets the root view in full-screen mode.
8. `ui.run()` starts the event loop and blocks the calling thread until the loop ends.

`ShellMessageBuilder.ofInterrupt()` creates an interrupt message to request that the event loop stop. In a real application, the Quit action can prompt for confirmation before dispatching this message.

## 7. Understanding Focus and Key Handling Order in AppView

`AppView` has its own keyboard dispatch rules:

- If the menu currently has focus, key handling is processed by the menu first.
- Next, the main view is asked to handle the key.
- Finally, Left/Right keys may be translated into an `AppViewEvent` with direction `NEXT` or `PREVIOUS`.

Hotkeys are checked in the order of main view, menu bar, and then status bar. This allows shortcuts in the main content to take precedence over menu or status shortcuts.

In the workspace example, when the user navigates in `ListView`, the view receives focus and handles Up/Down keys. When focus is on the menu bar, Left/Right arrows move between menus. Avoid registering the same key in multiple views without defining priority order and fallback behavior when a view does not consume the key.

`View` provides methods related to focus and input:

- `hasFocus()` checks whether the view currently has focus.
- `focus(view, boolean)` notifies a view that it gained or lost focus.
- `getKeyHandler()` and `getHotKeyHandler()` provide handlers for regular keys and hotkeys.
- `getMouseHandler()` provides the handler for mouse events.
- `setEventLoop(...)` and `setViewService(...)` attach the view to the dispatch infrastructure.

## 8. EventLoop Connects Views in the Tree

`EventLoop` is the central event dispatcher in the Terminal UI lifecycle. It receives messages, emits typed event streams, and coordinates state updates with redraws.

Commonly used event streams:

| API | Data |
|---|---|
| `events()` | All messages in the event loop |
| `keyEvents()` | Keyboard events |
| `mouseEvents()` | Mouse events |
| `viewEvents(Class)` | View events of a specific type |
| `viewEvents(Class, View)` | View events of a type, filtered to a specific view |
| `systemEvents()` | System events such as redraw |
| `signalEvents()` | Signal events |

Example listening for the selected item in a `ListView`:

```java
ui.getEventLoop()
        .viewEvents(ListView.ListViewSelectedItemChangedEvent.class, projects)
        .subscribe(event -> {
            Object selected = event.args().item();
            details.setTitle("Selected: " + selected);
            ui.redraw();
        });
```

`ListViewSelectedItemChangedEvent` carries the source view and `ListViewItemEventArgs`; `args().item()` returns the newly selected item. `ListViewOpenSelectedItemEvent` indicates that the user requested to open the selected item, which is suited for navigating to a details screen.

If a subscription has a shorter lifetime than the whole application, keep the `Disposable` returned by `subscribe()` and cancel it when the view is no longer used. `EventLoop.onDestroy(disposable)` registers a disposable to be automatically disposed when the event loop ends.

Do not run network queries or long-running tasks directly on the input-handling thread. Offload the work to an appropriate service or scheduler, then update the view state and request a redraw when the result arrives.

## 9. Multi-Level Organization with Nested GridViews

When a screen grows larger, you can create multiple child grids to keep the layout clear. For example:

```text
AppView
└── GridView (main)
    ├── GridView (navigation)
    │   ├── MenuView (workspace)
    │   └── ListView (resources)
    └── GridView (content)
        ├── BoxView (details)
        └── ProgressView (task progress)
```

Each child grid manages an independent layout region. This makes it possible to resize or replace content in the details region without rewriting the entire main view.

Avoid nesting grids too deeply when a single simple grid suffices. Every container level adds complexity to sizing, focus management, and navigation order.

## 10. Adaptive Layout for Terminal Size

`GridView.addItem(...)` supports `minGridWidth` and `minGridHeight`. You can add the same view at multiple positions with different size conditions. When the terminal is wide enough, the list and details can sit side by side; when the terminal is narrow, the application can switch to a single-column layout.

Strategy example:

```java
GridView main = new GridView();

// Single-column layout when the terminal is narrow.
main.addItem(projects, 0, 0, 1, 2, 0, 0);
main.addItem(details, 1, 0, 1, 2, 0, 0);

// Two-column layout when the terminal is wide enough.
main.addItem(projects, 0, 0, 2, 1, 0, 100);
main.addItem(details, 0, 1, 2, 1, 0, 100);
```

Placements for the same view are selected based on the overall dimensions of the grid. Test the thresholds in a real terminal, especially when borders, padding, and menu/status bars are present.

If a layout needs multiple breakpoints, sketch out a clear placement diagram before adding views to the grid. Avoid having two configurations match simultaneously with unintended precedence; the API specification defines placement selection by minimum thresholds and insertion order when conditions tie.

## 11. Modals and Dialogs

`TerminalUI` supports one active modal view at a time. The modal is layered above the remaining views and receives input while open.

Opening a modal:

```java
DialogView dialog = new DialogView(dialogContent, confirmButton, cancelButton);
ui.setModal(dialog);
```

Closing a modal:

```java
ui.setModal(null);
```

`DialogView` extends `WindowView` and accepts a content view along with a list of `ButtonView` controls. Modals can be used for delete confirmations, error alerts, or short choices. When the modal closes, the application returns to the root view tree and resumes processing input on the focused view.

Do not stack multiple modals on top of one another. If multiple confirmation steps are needed, manage dialog state and swap content or open the next dialog after the current one closes.

## 12. Updating Data and Redrawing

Views display the current state of the application. When data changes, update the relevant views and request `TerminalUI.redraw()` to repaint the screen.

Example:

```java
projects.setItems(updatedProjects);
status.setItems(List.of(StatusBarView.StatusItem.of("Loaded 12 projects")));
ui.redraw();
```

Guidelines:

- Update only the views affected by the data change.
- Do not rebuild the entire view tree on every keystroke if only a title or list needs updating.
- Use `setItems(...)` when list contents change.
- Call `redraw()` after state has been updated.
- Do not call redraw continuously in a tight loop; batch changes into a single update.
- Keep business logic in services/models so views only render data and forward user actions.

## 13. Testing the View Tree and Navigation

Terminal UI testing should cover structure, events, and terminal behavior.

| Case | What to Verify |
|---|---|
| AppView composition | Main, menu bar, and status bar are attached in the proper positions |
| Grid layout | Columns and rows are sized according to configuration |
| Responsive breakpoint | Layout switches properly when the terminal narrows/widens |
| Focus | Active view receives keyboard input |
| Menu action | Menu `Runnable` executes the expected action |
| List selection | Event carries the newly selected item |
| View event filter | Only events from the specified view are received |
| Status update | Status bar content updates after actions |
| Modal | Modal receives input and closes back to the root view |
| Redraw | State changes are reflected on screen |
| Exit | Interrupt message terminates the UI loop |
| Small terminal | Content is not clipped or overflowing unexpectedly |

Spring Shell includes `ShellTestClient` to simulate a shell session, send input, and inspect `ShellScreen`. For custom Terminal UI applications, test event handler logic and view structure separately first; then run integration tests against a simulated or target terminal to verify focus, keys, and actual dimensions.

## 14. Common View Tree Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| View does not receive keyboard input | Not configured on TerminalUI or lacks focus | Call `ui.configure(root)` and check focus |
| Menu or status bar not visible | Wrong arguments passed to AppView constructor | Pass arguments in order: `main`, `menuBar`, `statusBar` |
| Grid overflows horizontally | Total column widths or min sizes exceed terminal width | Design breakpoints and test on small terminals |
| View is not drawn | `rowSpan` or `colSpan` is 0, or breakpoint is not met | Check placement and minGridWidth/minGridHeight |
| Selecting an item does not update details | Not subscribed to event or forgot redraw | Observe `ListViewSelectedItemChangedEvent`, update state, and call redraw |
| Menu action does not run | Menu item has no Runnable attached | Create `MenuItem` with an action and check key/mouse bindings |
| UI does not exit | `TerminalUI.run()` is blocking and no interrupt is sent | Dispatch `ShellMessageBuilder.ofInterrupt()` from the exit action |
| Modal does not disappear | `setModal(null)` was not called | Clear the modal on confirm or cancel |
| Events handled multiple times | Subscription is recreated on every render | Register subscriptions once per view/app lifecycle and dispose properly |
| Main view is overly complex | All content lives in one large view | Split regions into GridViews and specialized views |

## 15. AppView Design Checklist

- [ ] Clearly defined the root view and child view tree.
- [ ] Used `AppView(main, menuBar, statusBar)` in the right argument order.
- [ ] Used `GridView` to divide the main content area.
- [ ] Chosen column/row sizes appropriate for the terminal.
- [ ] Configured `TerminalUI` with `TerminalUIBuilder`.
- [ ] Called `ui.configure(root)` before running.
- [ ] Called `ui.setRoot(root, fullScreen)`.
- [ ] Defined focus rules and key-handling precedence.
- [ ] Menu items have clear actions; status bar displays useful state.
- [ ] EventLoop subscriptions are filtered by view and lifecycle-managed.
- [ ] Modals are opened/closed through TerminalUI's `ViewService`.
- [ ] Data changes are reflected with `redraw()`.
- [ ] Fallback layout exists for small terminals.
- [ ] Clear exit path exists for the `ui.run()` loop.
- [ ] Tested focus, events, menus, modals, and terminal sizes.

## References

1. [Spring Shell 3.3 – AppView API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/AppView.html) – constructor, key/hotkey handling, menu/status visibility, and theme.
2. [Spring Shell 3.3 – TerminalUI API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUI.html) – configure, root view, modal, event loop, redraw, and run.
3. [Spring Shell 3.3 – TerminalUIBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUIBuilder.html) – creating and configuring TerminalUI.
4. [Spring Shell 3.3 – View API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/View.html) – view contract, focus, key/mouse handlers, and event loop.
5. [Spring Shell 3.3 – GridView API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/GridView.html) – addItem, row/column size, and responsive layout.
6. [Spring Shell 3.3 – MenuBarView API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/MenuBarView.html) and [MenuBarItem API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/MenuBarView.MenuBarItem.html) – horizontal menu, submenus, and hotkeys.
7. [Spring Shell 3.3 – StatusBarView API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/StatusBarView.html) – status items and actions.
8. [Spring Shell 3.3 – EventLoop API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/event/EventLoop.html) – event streams, view events, and dispatch.
9. [Spring Shell 3.3 – ShellMessageBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/message/ShellMessageBuilder.html) – redraw and interrupt messages.
10. [Spring Shell 3.3 – Terminal UI AppView guide](https://docs.spring.io/spring-shell/reference/3.3/tui/views/app.html) – AppView structure and key dispatch rules.

`AppView` provides the terminal application frame, while the internal `View` tree determines how content is divided, navigated, and kept up to date. Start with a clear root view, use `GridView` for layout, let `TerminalUI` coordinate the event loop, and add nesting levels only when they help separate responsibilities or adapt to terminal sizes.
