# ButtonView, MenuView, and MenuBarView

Spring Shell 3.x provides views for building terminal interfaces that can be navigated by keyboard and mouse. Three commonly used components are **ButtonView**, **MenuView**, and **MenuBarView**. They belong to the **View** hierarchy, can be placed inside a layout, and are coordinated by **TerminalUI**, but each serves a distinct kind of interaction:

- **ButtonView** represents a button that triggers an action.
- **MenuView** displays a vertical list of choices, which may contain submenus.
- **MenuBarView** displays menu groups horizontally, typically at the top of the screen.

Spring Shell 3.4.3 documentation marks Terminal UI as an experimental feature that may change in future releases. Always check the API of the exact minor version you use and test on the target terminal before releasing.

## 1. Where the Three Views Fit in Terminal UI

Terminal UI is a toolkit for building stateful, interactive terminal interfaces. A view can render content, receive focus, and handle keyboard or mouse events. **TerminalUI** connects the terminal, event loop, and view structure to display a complete screen.

All three views in this lesson extend **BoxView**, so they support common features like borders, titles, colors, and padding:

| View | Visual Form | Primary Role |
| --- | --- | --- |
| **ButtonView** | A bordered button with a label | Triggers a specific action |
| **MenuView** | Vertical list of items | Navigates to a feature or feature group |
| **MenuBarView** | Horizontal menu items | Builds a top-level menu bar like File, View, Help |

You can visualize the layout of a terminal application:

```text
┌──────────────────────────────────────────────────────────┐
│ File  Project  Help                         MenuBarView  │
├──────────────────────────────────────────────────────────┤
│ ┌──────────────────────┐  ┌────────────────────────────┐ │
│ │ Workspace            │  │                            │ │
│ │   Overview           │  │   Screen content           │ │
│ │   Build              │  │                            │ │
│ │   Deploy             │  │   [ Deploy ]               │ │
│ └──────────────────────┘  └────────────────────────────┘ │
│             MenuView                  ButtonView         │
└──────────────────────────────────────────────────────────┘
```

**MenuBarView** provides entry points into functional groups, **MenuView** lets users select a feature from a list, and **ButtonView** executes an action currently displayed on screen. An application may use just one of the three views; they do not all have to be used together.

## 2. API Packages in Spring Shell 3.x

Core classes in the 3.x branch live in the following packages:

| Component | Package |
| --- | --- |
| **TerminalUI** | **org.springframework.shell.component.view** |
| **ButtonView**, **MenuView**, **MenuBarView**, **GridView** | **org.springframework.shell.component.view.control** |
| **KeyEvent**, **MouseEvent**, and event types | **org.springframework.shell.component.view.event** |

Example imports:

```java
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.control.ButtonView;
import org.springframework.shell.component.view.control.MenuView;
import org.springframework.shell.component.view.control.MenuBarView;
import org.springframework.shell.component.view.control.GridView;
```

When reading documentation or upgrading, do not mix 3.x imports with Spring Shell 4.x's **org.springframework.shell.jline.tui...** packages. Class names may look similar, while packages and APIs differ.

## 3. ButtonView: Action Trigger Button

**ButtonView** is a view with a border and label that behaves like a button. You can instantiate an empty button and set its label and action via setters, or pass both to the constructor:

```java
import org.springframework.shell.component.view.control.ButtonView;

ButtonView saveButton = new ButtonView();
saveButton.setText("Save configuration");
saveButton.setAction(() -> configurationService.save());
```

Shorthand form:

```java
ButtonView deployButton = new ButtonView(
        "Deploy",
        () -> deploymentService.deploy()
);
```

When the user selects the button, the registered **Runnable** is invoked. In this example, the action delegates to a business service; the view only receives interaction and triggers the action.

### Default Keyboard and Mouse Bindings

**ButtonView** comes with default bindings:

| Device | Action | Result |
| --- | --- | --- |
| Keyboard | **Enter** | Selects the button |
| Mouse | Left button release (**Button1**) | Selects the button |

The button also emits **ButtonViewSelectEvent** when selected. You can use the **Runnable** passed to the constructor or **setAction(...)** to handle it directly. If you need to observe the selection at the event-loop level, register a subscriber for this event. Avoid executing the same business logic in both the callback and the subscriber, or the operation may run twice.

Example observing the event only:

```java
ui.getEventLoop().events()
        .map(message -> message.getPayload())
        .ofType(ButtonView.ButtonViewSelectEvent.class)
        .subscribe(event ->
                logger.info("Button selected: {}", event.view())
        );
```

**ButtonViewSelectEvent** holds the emitting view and **ButtonViewItemEventArgs**. The args currently carry no extra payload; you can use **event.view()** to identify which button emitted the event.

### When Should You Use ButtonView?

Use **ButtonView** when there is an explicit action for the user to trigger, such as:

- Saving changes.
- Running a build or deployment.
- Refreshing data.
- Confirming a prepared operation.

Do not create many buttons for every feature when the user needs to navigate a long list. In that case, **MenuView** is a better fit.

## 4. MenuView: Vertical Selection List

**MenuView** displays items vertically. Each entry is a **MenuView.MenuItem**, which can have a title, check style, and action. You can initialize a menu using a constructor taking a list or array of items:

```java
import java.util.List;
import org.springframework.shell.component.view.control.MenuView;

MenuView menu = new MenuView(List.of(
        MenuView.MenuItem.of(
                "Refresh",
                MenuView.MenuItemCheckStyle.NOCHECK,
                () -> projectService.refresh()
        ),
        MenuView.MenuItem.of(
                "View builds",
                MenuView.MenuItemCheckStyle.NOCHECK,
                () -> projectService.showBuilds()
        ),
        MenuView.MenuItem.of(
                "Deploy",
                MenuView.MenuItemCheckStyle.NOCHECK,
                () -> deploymentService.deploy()
        )
));
```

**MenuView** also supports updating the list after creation:

```java
menu.setItems(List.of(
        MenuView.MenuItem.of("Overview"),
        MenuView.MenuItem.of("Configuration"),
        MenuView.MenuItem.of("Logs")
));
```

**setItems(...)** replaces the current item list. Passing **null** makes the list empty.

### Default Keyboard and Mouse Bindings

| Device | Action | Result |
| --- | --- | --- |
| Keyboard | **CursorUp** | Moves selection up |
| Keyboard | **CursorDown** | Moves selection down |
| Keyboard | **Enter** | Opens or selects the active item |
| Mouse | Scroll up/down | Moves selection |
| Mouse | Left button release (**Button1**) | Selects item |

A menu emits two types of events:

- **MenuViewSelectedItemChangedEvent**: the highlighted item changed.
- **MenuViewOpenSelectedItemEvent**: the user requested to open the selected item.

The event carries **MenuViewItemEventArgs**; read the item via **event.args().item()**. The first event suits updating a preview or status bar as the user moves across choices. The second suits reacting when an item is opened or chosen.

### Submenus with MenuView.Menu

**MenuView.Menu** is a special type of **MenuItem** that can hold a list of child menu items. Use it to group related choices:

```java
MenuView menu = new MenuView(List.of(
        MenuView.MenuItem.of(
                "Overview",
                MenuView.MenuItemCheckStyle.NOCHECK,
                () -> screenService.showOverview()
        ),
        MenuView.Menu.of(
                "Export data",
                MenuView.MenuItem.of(
                        "CSV",
                        MenuView.MenuItemCheckStyle.NOCHECK,
                        () -> exportService.exportCsv()
                ),
                MenuView.MenuItem.of(
                        "JSON",
                        MenuView.MenuItemCheckStyle.NOCHECK,
                        () -> exportService.exportJson()
                )
        )
));
```

Here, **Export data** is the parent menu; **CSV** and **JSON** are child items. Use submenus when a group has multiple actions on the same topic, but avoid nesting too deeply so users do not lose track of where features live.

### MenuItem Check Styles

**MenuView.MenuItemCheckStyle** controls how selection state is displayed:

| Style | Meaning | Use Case |
| --- | --- | --- |
| **NOCHECK** | Normal display, no check marker | Standard commands or actions |
| **CHECKED** | Shows checked/unchecked state | Options that can be toggled on or off |
| **RADIO** | Shows selection state in a radio group | Mutually exclusive options |

Example:

```java
MenuView.MenuItem verboseItem = MenuView.MenuItem.of(
        "Verbose output",
        MenuView.MenuItemCheckStyle.CHECKED,
        () -> settings.toggleVerbose(),
        true
);
```

The last argument is the initial checked state. **MenuView.toggle(item)** can be used to flip an item's check state. Keep the displayed state synchronized with actual application configuration; check markers should only reflect saved state or determinable current state.

## 5. MenuBarView: Horizontal Menu Bar

**MenuBarView** displays menu groups horizontally. Each element is a **MenuBarView.MenuBarItem**, having a title and an inner list of **MenuView.MenuItem** entries. When the user opens a group, its items are displayed via **MenuView**'s menu mechanism.

Example:

```java
import org.springframework.shell.component.view.control.MenuBarView;
import org.springframework.shell.component.view.control.MenuView;
import org.springframework.shell.component.view.event.KeyEvent.Key;
import org.springframework.shell.component.view.event.KeyEvent.KeyMask;

MenuBarView menuBar = MenuBarView.of(
        MenuBarView.MenuBarItem.of(
                "File",
                MenuView.MenuItem.of(
                        "Refresh",
                        MenuView.MenuItemCheckStyle.NOCHECK,
                        () -> projectService.refresh()
                )
        ).setHotKey(Key.f | KeyMask.AltMask),
        MenuBarView.MenuBarItem.of(
                "Help",
                MenuView.MenuItem.of(
                        "About",
                        MenuView.MenuItemCheckStyle.NOCHECK,
                        () -> screenService.showAbout()
                )
        ).setHotKey(Key.h | KeyMask.AltMask)
);
```

**MenuBarItem.setHotKey(...)** assigns a shortcut to activate a menu group. For instance, **Alt+F** opens **File**, and **Alt+H** opens **Help**. Child items still use their own **Runnable** to perform actions.

### Default Keyboard and Mouse Bindings

| Device | Action | Result |
| --- | --- | --- |
| Keyboard | **CursorLeft** | Moves selection to the menu group on the left |
| Keyboard | **CursorRight** | Moves selection to the menu group on the right |
| Mouse | Left button release (**Button1**) | Selects the menu group |
| Keyboard | Configured hot key | Activates the corresponding menu group |

**MenuBarView** does not emit its own events. Actions are handled by the **Runnable** on each **MenuItem** inside a **MenuBarItem**. If you need to observe item selections, use the events of the underlying **MenuView** used inside the menu.

**MenuBarView.setSelected(index)** sets the selected group by index. If the index is out of range, no group is selected. When updating menus dynamically, recheck the index to avoid keeping a stale invalid selection.

## 6. Comparing the Three Views

| Criterion | ButtonView | MenuView | MenuBarView |
| --- | --- | --- | --- |
| Appearance | A bordered button with a label | Vertical list | Horizontal menu bar |
| Content structure | Text and one action | Multiple MenuItems, optional submenus | Multiple MenuBarItems, each holding MenuItems |
| Default keys | Enter | Up/Down, Enter | Left/Right |
| Default mouse | Left click | Scroll and click | Click menu group |
| Own events | ButtonViewSelectEvent | Selection changed and open selected | None |
| Use when | Single primary action | Choosing a feature from a list | Navigating across feature groups |

The three views can work together: **MenuBarView** provides top-level menus, **MenuView** lists features in a side pane, and **ButtonView** places a prominent action in a clear spot.

## 7. Placing All Three Views on the Same Screen

Individual views do not form a full terminal application by themselves. You need a root view to arrange them and **TerminalUI** to drive the interaction loop. **GridView** is a layout container that positions views by rows and columns.

The following example places a menu bar in the top row, a vertical menu on the left, and a deploy button in the content area:

```java
import java.util.List;
import org.jline.terminal.Terminal;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.control.ButtonView;
import org.springframework.shell.component.view.control.GridView;
import org.springframework.shell.component.view.control.MenuBarView;
import org.springframework.shell.component.view.control.MenuView;

public class ProjectTerminalScreen {

    public void run(
            Terminal terminal,
            Runnable refreshAction,
            Runnable exportAction,
            Runnable deployAction,
            Runnable aboutAction) {

        MenuView menu = new MenuView(List.of(
                MenuView.MenuItem.of(
                        "Overview",
                        MenuView.MenuItemCheckStyle.NOCHECK,
                        refreshAction
                ),
                MenuView.MenuItem.of(
                        "Export data",
                        MenuView.MenuItemCheckStyle.NOCHECK,
                        exportAction
                )
        ));

        MenuBarView menuBar = MenuBarView.of(
                MenuBarView.MenuBarItem.of(
                        "Project",
                        MenuView.MenuItem.of(
                                "Refresh",
                                MenuView.MenuItemCheckStyle.NOCHECK,
                                refreshAction
                        )
                ),
                MenuBarView.MenuBarItem.of(
                        "Help",
                        MenuView.MenuItem.of(
                                "About",
                                MenuView.MenuItemCheckStyle.NOCHECK,
                                aboutAction
                        )
                )
        );

        ButtonView deployButton = new ButtonView(
                "Deploy",
                deployAction
        );

        GridView root = new GridView();
        root.addItem(menuBar, 0, 0, 1, 2, 0, 0);
        root.addItem(menu, 1, 0, 1, 1, 0, 0);
        root.addItem(deployButton, 1, 1, 1, 1, 0, 0);

        TerminalUI ui = new TerminalUI(terminal);
        ui.configure(menuBar);
        ui.configure(menu);
        ui.configure(deployButton);
        ui.configure(root);
        ui.setRoot(root, true);
        ui.setFocus(menu);
        ui.run();
    }
}
```

This snippet accepts an application-managed **Terminal** and **Runnable** business actions. **TerminalUI.run()** starts the event loop and blocks the calling thread until the loop ends. **setRoot(root, true)** sets the root view in full-screen mode; **setFocus(menu)** gives initial focus to the vertical menu.

**GridView.addItem(...)** takes the view, row/column coordinates, row/column spans, and layout size thresholds. In this example, all thresholds are **0**, meaning the placements apply at any terminal size. For complex UIs, you can set **minGridWidth** or **minGridHeight** to non-zero values to switch layouts when the terminal is wide or tall enough.

When the application already has a **Terminal** managed by Spring Shell/JLine, reuse that terminal instead of creating a separate one. Never run two **TerminalUI** instances concurrently on the same terminal; they will compete to read input and write screen output.

## 8. EventLoop and Observing Events

**TerminalUI** owns an **EventLoop** that coordinates events and redraw timing. Events in the event loop are represented as Spring **Message** objects. You can register subscribers to observe events:

```java
ui.getEventLoop().events()
        .map(message -> message.getPayload())
        .ofType(MenuView.MenuViewOpenSelectedItemEvent.class)
        .subscribe(event -> {
            String title = event.args().item().getTitle();
            logger.info("User opened menu item: {}", title);
        });
```

**MenuViewOpenSelectedItemEvent** indicates the user requested to open an item; **MenuViewSelectedItemChangedEvent** indicates the active selection changed. **ButtonViewSelectEvent** indicates a button was selected. Subscribers are useful for updating telemetry, status bars, or coordinating views; avoid duplicating critical business logic in multiple places.

Register subscribers before calling **ui.run()** so you do not miss initial events. If views are created and destroyed repeatedly, tie subscriptions to the view lifecycle and dispose of them when no longer needed.

## 9. Separating UI Actions from Business Logic

A **Runnable** attached to a button or menu item should call a service or coordinator layer. Avoid putting full business logic inside lambdas:

```java
ButtonView deployButton = new ButtonView(
        "Deploy",
        () -> deploymentService.deploy(projectId, environment)
);
```

The service should handle authorization checks, validation, current state checks, and error handling. The view should only trigger the operation and update the UI according to the result.

For long-running tasks, do not execute blocking work synchronously on the event loop, as the UI will become unresponsive. Run the task via an async executor/service, then send updates back to the event loop and call **ui.redraw()** when the new state needs to be displayed.

Handle exceptions inside UI actions:

```java
ButtonView deployButton = new ButtonView("Deploy", () -> {
    try {
        deploymentService.deploy(projectId, environment);
        statusService.setMessage("Deployment succeeded");
    }
    catch (DeploymentException ex) {
        statusService.setMessage("Deployment failed: " + ex.getMessage());
    }
});
```

This example illustrates separating success and failure handling; **statusService** represents the component updating the screen's status. Messages shown to users should be sanitized so they do not expose tokens, internal paths, or infrastructure details.

## 10. Updating Menus at Runtime

Views support updating items after initialization:

- **MenuView.setItems(...)** replaces the entire menu list.
- **MenuView.toggle(item)** toggles the check state of an item.
- **MenuBarView.setItems(...)** replaces the list of menu groups.
- **MenuBarView.setSelected(index)** changes the currently selected group.
- **ButtonView.setText(...)** changes the button label.
- **ButtonView.setAction(...)** replaces the action invoked when the button is selected.

Example updating menu items after loading user permissions:

```java
if (authorizationService.canDeploy()) {
    menu.setItems(List.of(
            MenuView.MenuItem.of("Overview"),
            MenuView.MenuItem.of("Deploy")
    ));
}
else {
    menu.setItems(List.of(
            MenuView.MenuItem.of("Overview")
    ));
}
ui.redraw();
```

Hiding a menu item does not replace service-layer authorization checks. Users can still invoke commands or other APIs; the business layer must enforce permissions where operations are executed.

## 11. Keyboard Bindings, Hot Keys, and Mouse Input

Default bindings cover most standard interactions. When custom shortcuts are needed, some views allow registering hot keys or custom bindings. Hot keys are evaluated before regular key bindings.

Example menu bar with hot keys:

```java
MenuBarView.MenuBarItem fileMenu = MenuBarView.MenuBarItem
        .of("File", MenuView.MenuItem.of("Refresh"))
        .setHotKey(Key.f | KeyMask.AltMask);
```

When customizing keys, preserve familiar navigation actions such as Up/Down, Left/Right, and Enter if they still make sense in the view. Avoid assigning the same key combination to competing actions within the same focus region.

For mouse input, test both press and release behavior according to what the view supports. Default documentation specifies selection on left-button release; do not assume every terminal or SSH session fully supports mouse reporting.

## 12. Terminal Environment Constraints

**ButtonView**, **MenuView**, and **MenuBarView** require a terminal capable of receiving interactive input. They fit direct CLI sessions where users can press arrow keys, Enter, or use a mouse.

For CI/CD, scripts, or non-interactive runners:

- Do not require users to navigate menus.
- Provide explicit commands and options for automation.
- Keep business logic in services so regular commands and TUIs can share it.
- Do not assume mouse support works over SSH or emulated terminals.
- Provide a clear exit or back path when screens have multiple levels.

Terminal UI is an optional experience layer on top of the CLI. Critical operations should still expose corresponding commands so they can be automated, logged, and tested without simulating keystrokes.

## 13. Testing the Three Views

Testing should cover both interactive behavior and business actions:

| Component | Test Cases to Cover |
| --- | --- |
| **ButtonView** | Enter triggers action; click triggers action; action handles errors; changing text/action at runtime |
| **MenuView** | Up/Down changes selection; Enter opens item; submenu navigation works; selection/open events emit properly |
| **MenuBarView** | Left/Right switches group; click opens group; hot key activates right menu; child items invoke right actions |
| Layout | Initial focus is right; views do not overlap; terminal resize keeps interactive areas intact |
| EventLoop | Subscribers receive expected events; subscriptions are cleaned up when the screen exits |
| Service | Business logic is called properly; errors do not break the UI loop; permissions are checked in service |

Separating business logic from views lets you unit test services without constructing a terminal. Then run UI integration tests on a real terminal or a test terminal suited for your build environment. Test narrow terminals, wide terminals, Unicode, and SSH sessions if users will run there.

## 14. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Pressing Enter does not activate button | View lacks focus or action is not set | Check **setAction(...)** and focus |
| Menu does not move with arrow keys | Focus is on another view or key bindings were overridden | Set focus on MenuView and check bindings |
| Submenu does not appear | Used regular MenuItem instead of MenuView.Menu | Declare parent menu with **MenuView.Menu.of(...)** |
| Check mark does not match config | Item state and business state are out of sync | Update check state from the true data source |
| Hot key does not trigger menu | Incorrect key value or mask | Use **Key** and **KeyMask** from the 3.x package |
| MenuBarView has no events to subscribe to | This view does not emit its own events | Put actions on MenuItem; observe MenuView events if needed |
| Screen freezes when clicking a button | Runnable runs a long task directly on the event loop | Move long work to an executor and update UI afterwards |
| Two screens overwrite each other | Multiple TerminalUI instances control the same terminal | Run only one UI loop per terminal |
| UI fails in CI | No interactive terminal input available | Use explicit commands/options for automation |

## 15. Implementation Checklist

- Confirm you are using Spring Shell 3.x Terminal UI packages.
- Keep in mind that Terminal UI 3.4.3 is marked experimental.
- Use **ButtonView** for single actions, **MenuView** for vertical lists, and **MenuBarView** for horizontal menu groups.
- Use **MenuView.Menu** to create submenus.
- Choose **NOCHECK**, **CHECKED**, or **RADIO** according to semantics.
- Attach actions to buttons or menu items using **Runnable**.
- Use proper default key bindings and hot keys.
- Place views into the root layout and launch with **TerminalUI**.
- Set initial focus on the appropriate view.
- Manage event subscriptions along with the UI lifecycle.
- Avoid running long business operations directly on the event loop.
- Enforce permissions and validation in services.
- Keep commands/options available so automation does not require interactive keystrokes.
- Test keyboard, mouse, terminal resizing, and error handling behavior.

## References

- [Spring Shell 3.4.3 — Terminal UI](https://docs.spring.io/spring-shell/reference/3.4/tui/index.html)
- [Spring Shell 3.4.3 — Views](https://docs.spring.io/spring-shell/reference/3.4/tui/views/index.html)
- [Spring Shell 3.4.3 — ButtonView](https://docs.spring.io/spring-shell/reference/3.4/tui/views/button.html)
- [Spring Shell 3.4.3 — MenuView](https://docs.spring.io/spring-shell/reference/3.4/tui/views/menu.html)
- [Spring Shell 3.4.3 — MenuBarView](https://docs.spring.io/spring-shell/reference/3.4/tui/views/menubar.html)
- [Spring Shell 3.4.3 — ButtonView API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ButtonView.html)
- [Spring Shell 3.4.3 — MenuView.MenuItem API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/MenuView.MenuItem.html)
- [Spring Shell 3.4.3 — MenuBarView.MenuBarItem API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/MenuBarView.MenuBarItem.html)
- [Spring Shell 3.4.3 — TerminalUI API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/TerminalUI.html)
- [Spring Shell 3.4.3 — EventLoop](https://docs.spring.io/spring-shell/reference/3.4/tui/events/eventloop.html)
