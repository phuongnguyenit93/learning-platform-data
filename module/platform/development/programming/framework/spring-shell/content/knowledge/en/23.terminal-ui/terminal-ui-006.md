# DialogView and Contextual Interaction

A command sometimes needs to display information related to an operation and then ask the user to choose whether to proceed or cancel. For example, before deploying, the CLI needs to show which project, environment, and version will be released. A simple `yes/no` question may not provide enough context; `DialogView` allows placing arbitrary content alongside action buttons inside a terminal window.

In Spring Shell 3.x, `DialogView` is a `View` with a border, a content area, and a list of `ButtonView` controls. `TerminalUI` coordinates views, the event loop, focus, and modals. Business data should be prepared into a clear context object and passed into the dialog's content and callbacks. When the user selects a button, the event indicates which view originated the interaction so the application can update its decision accordingly.

## 1. Where Does DialogView Fit in Terminal UI?

Spring Shell 3.4 provides foundational views for building terminal interfaces:

| View | Role |
| --- | --- |
| `BoxView` | Content frame with optional title, background, and border |
| `GridView` | Arranges multiple views by rows and columns |
| `InputView` | Enters and edits text within a region |
| `ListView<T>` | Displays a selectable list |
| `ButtonView` | Button with a label and an action when selected |
| `DialogView` | Window with main content and a button area at the bottom |
| `AppView` | Application layout combining menu, main content, and status bar |

`DialogView` extends `WindowView` and accepts a `View` as its content along with a list or array of `ButtonView` instances. This structure fits confirmation dialogs, error messages, change previews, or asking the user to choose an action. <Link url="https://docs.spring.io/spring-shell/reference/3.4/tui/views/dialog.html" title="DialogView — Spring Shell 3.4.3"/>.

## 2. Separating Three Layers: Business Data, View, and EventLoop

When building a contextual dialog, divide responsibilities into three layers:

1. **Business data:** information to display and use for decision-making, such as project ID, project name, environment, version, and requester.
2. **View:** how data and choices are presented to the user, such as `BoxView`, `DialogView`, and `ButtonView`.
3. **EventLoop:** receives keyboard/mouse and view events, dispatches callbacks, updates state, and triggers redraws.

`DialogView` does not inherently know what a project or deployment environment is. The application supplies data to the view. When the user picks a button, the application reads the event and decides whether to proceed or cancel. Do not place data queries or authorization checks inside view rendering code.

A business context can be an immutable record:

```java
public record DeploymentDialogContext(
        String projectId,
        String projectName,
        String environmentId,
        String environmentName,
        String version) {
}
```

The decision after user interaction can be represented by an enum:

```java
public enum DeploymentDecision {
    CONFIRM,
    CANCEL
}
```

Create the context after the service has verified the data to display. The dialog uses this same snapshot for both its content and its action, ensuring the user sees the exact target the command is asking to confirm.

## 3. Creating TerminalUI with TerminalUIBuilder

`TerminalUI` coordinates the terminal, event loop, keyboard/mouse events, and view hierarchy. Spring Shell 3.4 recommends using the auto-configured `TerminalUIBuilder` instead of manually assembling every supporting service.

```java
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.stereotype.Component;

@Component
public class DialogSupport {

    private final TerminalUIBuilder terminalUIBuilder;

    public DialogSupport(TerminalUIBuilder terminalUIBuilder) {
        this.terminalUIBuilder = terminalUIBuilder;
    }

    public TerminalUI createTerminalUI() {
        return terminalUIBuilder.build();
    }
}
```

`TerminalUIBuilder.build()` creates a new `TerminalUI` and applies configured customizers, the theme resolver, and the theme name. When you need to configure an already created UI, the builder also provides `configure(terminalUI)`. <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/TerminalUIBuilder.html" title="TerminalUIBuilder API — Spring Shell 3.4.3"/>.

## 4. Building Dialog Content with BoxView

`DialogView` accepts content as a `View`, without requiring the content to be a specific component class. `BoxView` is well suited for displaying summary details using `setDrawFunction(...)`.

```java
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.geom.HorizontalAlign;
import org.springframework.shell.geom.VerticalAlign;

private BoxView createDeploymentSummary(DeploymentDialogContext context) {
    BoxView content = new BoxView();
    content.setTitle("Deployment information");
    content.setDrawFunction((screen, rect) -> {
        String details = "Project: " + context.projectName()
                + "\nEnvironment: " + context.environmentName()
                + "\nVersion: " + context.version();

        screen.writerBuilder().build().text(
                details, rect, HorizontalAlign.LEFT, VerticalAlign.TOP);
        return rect;
    });
    return content;
}
```

`setDrawFunction` receives a callback to draw content inside the rectangle assigned to the view. The callback returns the rectangle per the renderer contract. In this example, the data is prepared beforehand; the renderer simply formats it into displayed text.

## 5. Adding Buttons to DialogView

`ButtonView` can be created with a label and a `Runnable`:

```java
ButtonView confirmButton = new ButtonView("Deploy");
ButtonView cancelButton = new ButtonView("Cancel");

DialogView dialog = new DialogView(
        createDeploymentSummary(context),
        confirmButton,
        cancelButton);
```

`DialogView` also has a constructor taking `List<ButtonView>`. `ButtonView` supports `setAction(...)` or the constructor `ButtonView(String, Runnable)` if you want to attach actions directly. By default, Enter selects the focused button and left-clicking with the mouse also selects it. <Link url="https://docs.spring.io/spring-shell/reference/3.4/tui/views/button.html" title="ButtonView — Spring Shell 3.4.3"/>.

`DialogView` has no built-in default bindings of its own. Confirmation, cancellation, and closing behaviors must be explicitly defined by the application via button actions or appropriate event handling.

## 6. Configuring Views and Opening the Dialog as a Modal

`TerminalUI.configure(view)` attaches necessary integrations to a view such as `EventLoop`, `ThemeResolver`, theme name, and `ViewService`. Once configured, a view can be set as root or as a modal.

```java
TerminalUI ui = terminalUIBuilder.build();

BoxView root = new BoxView();
root.setTitle("Deployment management");

DialogView dialog = new DialogView(
        createDeploymentSummary(context),
        confirmButton,
        cancelButton);

ui.configure(root);
ui.configure(dialog);
ui.setRoot(root, true);
ui.setModal(dialog);
```

A modal is layered above the background view and receives all input while open. `setModal(null)` clears the current modal. This lets you keep the main screen intact while the dialog appears, then return to it once the dialog closes. <Link url="https://docs.spring.io/spring-shell/reference/3.4/tui/intro/terminalui.html" title="TerminalUI — Spring Shell 3.4.3"/>.

## 7. Running the Event Loop and Receiving Interaction Results

`TerminalUI.run()` starts the UI loop and blocks until the loop terminates. The event loop provides typed event streams, including `keyEvents()`, `mouseEvents()`, and `viewEvents(...)`.

`ButtonViewSelectEvent` indicates a button was selected. Its `view()` method returns the view that emitted the event; the application can compare it against the created buttons to determine which action the user chose.

Example handling selection via the event loop:

```java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.Disposable;
import org.springframework.shell.component.message.ShellMessageBuilder;
import org.springframework.shell.component.view.event.EventLoop;
import org.springframework.shell.component.view.control.ButtonView;

AtomicReference<DeploymentDecision> decision =
        new AtomicReference<>(DeploymentDecision.CANCEL);
EventLoop eventLoop = ui.getEventLoop();

Disposable selectionSubscription = eventLoop
        .viewEvents(ButtonView.ButtonViewSelectEvent.class)
        .subscribe(event -> {
            if (event.view() == confirmButton) {
                decision.set(DeploymentDecision.CONFIRM);
                dialog.getViewService().setModal(null);
            } else if (event.view() == cancelButton) {
                decision.set(DeploymentDecision.CANCEL);
                dialog.getViewService().setModal(null);
            }
        });

eventLoop.onDestroy(selectionSubscription);
```

In this example, the callback only updates the decision and closes the modal. If the dialog is running as a standalone UI, you need to stop the loop after recording the choice; the next section shows how. If the dialog is inside a larger TUI application, only close the modal to return control to the background view.

## 8. Closing the Dialog and Exiting a Standalone UI

When a dialog is a modal within a running application, calling `ViewService.setModal(null)` is enough to close it. `ViewService` provides `getModal()`, `setModal(...)`, and `setFocus(...)`, allowing views to manage modals or focus without directly depending on `TerminalUI`.

If a command launches its own standalone UI for a dialog, it must stop the loop after the user makes a choice. You can dispatch an interrupt message to the event loop:

```java
eventLoop.dispatch(ShellMessageBuilder.ofInterrupt());
```

When used inside the previous section's subscription, add this line after updating the decision and closing the modal. Then call `ui.run()` and read the result once the loop finishes:

```java
ui.run();
return decision.get();
```

Do not send an interrupt when the dialog is merely a modal of a long-lived TUI application, because that terminates the entire UI loop instead of just closing the dialog. <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/EventLoop.html" title="EventLoop API — Spring Shell 3.4.3"/> · <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ViewService.html" title="ViewService API — Spring Shell 3.4.3"/>.

## 9. Complete Example: Contextual Deployment Confirmation

The example below puts all steps together: building a context from preview data, constructing dialog content, capturing the choice via events, closing the modal, and calling the deployment service only after user confirmation.

```java
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.Disposable;
import org.springframework.shell.component.message.ShellMessageBuilder;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.component.view.control.ButtonView;
import org.springframework.shell.component.view.control.DialogView;
import org.springframework.shell.component.view.event.EventLoop;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class DeploymentCommands {

    private final TerminalUIBuilder terminalUIBuilder;
    private final DeploymentService deploymentService;

    public DeploymentCommands(
            TerminalUIBuilder terminalUIBuilder,
            DeploymentService deploymentService) {
        this.terminalUIBuilder = terminalUIBuilder;
        this.deploymentService = deploymentService;
    }

    @ShellMethod(key = "deploy-confirmed", value = "Deploy after confirmation")
    public String deploy(String projectId, String environmentId) {
        DeploymentDialogContext context =
                deploymentService.createPreview(projectId, environmentId);

        if (showConfirmation(context) != DeploymentDecision.CONFIRM) {
            return "Deployment cancelled.";
        }

        deploymentService.deploy(context.projectId(), context.environmentId());
        return "Deployment request submitted for " + context.projectName();
    }

    private DeploymentDecision showConfirmation(DeploymentDialogContext context) {
        TerminalUI ui = terminalUIBuilder.build();
        EventLoop eventLoop = ui.getEventLoop();
        AtomicReference<DeploymentDecision> decision =
                new AtomicReference<>(DeploymentDecision.CANCEL);

        BoxView root = new BoxView();
        root.setTitle("Deployment Console");

        BoxView content = createDeploymentSummary(context);
        ButtonView confirm = new ButtonView("Deploy");
        ButtonView cancel = new ButtonView("Cancel");
        DialogView dialog = new DialogView(content, confirm, cancel);

        ui.configure(root);
        ui.configure(dialog);
        ui.setRoot(root, true);
        ui.setModal(dialog);

        Disposable subscription = eventLoop
                .viewEvents(ButtonView.ButtonViewSelectEvent.class)
                .subscribe(event -> {
                    if (event.view() == confirm) {
                        decision.set(DeploymentDecision.CONFIRM);
                    } else if (event.view() == cancel) {
                        decision.set(DeploymentDecision.CANCEL);
                    } else {
                        return;
                    }

                    dialog.getViewService().setModal(null);
                    eventLoop.dispatch(ShellMessageBuilder.ofInterrupt());
                });
        eventLoop.onDestroy(subscription);

        ui.run();
        return decision.get();
    }

    private BoxView createDeploymentSummary(DeploymentDialogContext context) {
        BoxView content = new BoxView();
        content.setTitle("Confirm deployment");
        content.setDrawFunction((screen, rect) -> {
            String details = "Project: " + context.projectName()
                    + "\nEnvironment: " + context.environmentName()
                    + "\nVersion: " + context.version();
            screen.writerBuilder().build().text(
                    details, rect,
                    org.springframework.shell.geom.HorizontalAlign.LEFT,
                    org.springframework.shell.geom.VerticalAlign.TOP);
            return rect;
        });
        return content;
    }
}
```

`DeploymentDialogContext`, `DeploymentDecision`, and `DeploymentService` belong to the application. The example assumes `createPreview(...)` has already loaded and validated the data to display. `deploy(...)` is called only when the decision is `CONFIRM`; the cancellation branch performs no business state changes.

In a real application, extract `createDeploymentSummary(...)` and dialog construction into a helper class if multiple commands share them. You can replace the event subscription with `ButtonView.setAction(...)` when the action is simple and centralized event processing is unnecessary.

## 10. Dialog Events and Button Events

Spring Shell defines typed events for each view:

| Event | Meaning | Key Data |
| --- | --- | --- |
| `ButtonViewSelectEvent` | A button was selected | `view()` is the emitting `ButtonView` |
| `DialogViewCloseEvent` | Dialog requested to close | `view()` is the emitting dialog |
| `InputViewTextChangeEvent` | Input text changed | View and input change details |
| `ListViewSelectedItemChangedEvent` | Selected item in list changed | View and selected item data |
| `ListViewOpenSelectedItemEvent` | User requested to open the selected item | View and current item |

You can subscribe to each type individually via `eventLoop.viewEvents(EventClass.class)`. When you need to scope to a specific view, an overload also takes a `View` filter. Handle events by their concrete type rather than collapsing every event into an untyped message.

## 11. Passing Data and Updating Content During Interaction

A dialog can change its content in response to user actions. For example, when selecting a different environment, the summary area should display the corresponding region and version.

One way to organize this is to keep a dedicated state object for the dialog session:

```java
public record DeploymentDialogState(
        DeploymentDialogContext context,
        String selectedRegion,
        boolean acknowledged) {
}
```

When receiving an event:

1. Read the source view and relevant value.
2. Update the dialog state.
3. Request an event-loop redraw if the displayed content changed.
4. Call the business service only once the user confirms and the data has been validated.

`TerminalUI.redraw()` sends a full-screen repaint request via the event loop. If updating state from a background task, dispatch back to the event loop to avoid mutating views directly while the renderer is drawing.

## 12. Modals, Focus, and Background Views

`TerminalUI` supports one active modal view at a time. The modal sits above other views and receives input. When the modal is cleared, background views resume receiving interaction.

`ViewService.setFocus(view)` moves focus to the desired view. This is useful after closing a dialog or when a dialog contains multiple interactive regions such as `InputView`, `ListView`, and `ButtonView`.

In an application using `AppView`, the menu, main content, and status bar can remain visible while a modal is open. Use a modal for short tasks requiring confirmation; switch the main view when the user is navigating to a new workspace screen.

## 13. ViewComponent for Running a Single View Standalone

If you only want to run one view inside a non-fullscreen terminal region, Spring Shell 3.4 provides `ViewComponent`. It takes `TerminalUI`, JLine `Terminal`, `ViewComponentExecutor`, and a `View`, and supports `runBlocking()` or `runAsync()`.

```java
ViewComponent component = new ViewComponent(
        terminalUI,
        terminal,
        viewComponentExecutor,
        dialog);

component.runBlocking();
```

`runAsync()` returns a `ViewComponentRun`, allowing you to wait, cancel, or check whether the component has completed. `ViewComponent` fits when you need to execute an isolated view; `TerminalUI` fits when the application manages multiple views, modals, and a shared event loop. <Link url="https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ViewComponent.html" title="ViewComponent API — Spring Shell 3.4.3"/>.

## 14. Resource Management and View Lifecycle

Event subscriptions should be disposed when the event loop ends. You can register a `Disposable` with `eventLoop.onDestroy(...)`; when a view is destroyed, `AbstractView.onDestroy(...)` also provides a hook to register resources requiring disposal.

When creating UI per command invocation:

- Create `TerminalUI` and the views for that run.
- Register event handlers before calling `run()`.
- Dispose subscriptions when the event loop finishes.
- Do not retain old `DialogView` or `ButtonView` instances in singleton services after the dialog closes.
- Do not let callbacks hold references to sensitive data longer than necessary.

If using long-lived views inside a TUI application, manage the lifecycle explicitly: when switching screens, call `destroy()` on views no longer in use if they hold subscriptions or private resources.

## 15. Error Handling and Operation Cancellation

A dialog only collects the user's decision. Services must still verify permissions, state, and data right before executing the operation.

Scenarios to handle:

- User selects `Cancel`: close the dialog and return the cancel decision.
- User closes the dialog via an application-supported close mechanism: treat as cancel if not yet confirmed.
- Preview data expires while the dialog is open: the service revalidates and asks the user to review the refreshed preview.
- Deployment service fails after confirmation: show an error message via another dialog or status view.
- Terminal is interrupted or the event loop exits abnormally: never default to treating the operation as confirmed.

Initializing the default result to `CANCEL` ensures unexpected exit paths cannot accidentally execute the operation. Only switch to `CONFIRM` when the explicit event from the confirm button is received.

## 16. DialogView in Interactive and Non-Interactive Modes

`DialogView` requires an interactive terminal to receive keystrokes and button activations. Do not open a dialog when a command runs from a script or CI without a TTY.

For automated commands, provide explicit parameters such as `--yes` or `--confirm`, while validating permissions and data in the service. For high-impact operations, require the operator to pass an explicit confirmation flag in non-interactive mode.

An interactive command can show a dialog for the user to review details; a non-interactive command invokes the same service but takes the decision from parameters. Never couple business services to `TerminalUI` or `DialogView`.

## 17. Testing Dialogs and Event Flows

Test view construction, event dispatching, and business behavior separately:

| Case | What to Verify |
| --- | --- |
| Dialog content | Displays the expected preview data and operation context |
| Confirm button | Event identifies the right `ButtonView` and returns `CONFIRM` |
| Cancel button | Event returns `CANCEL` and does not call write services |
| Modal | Dialog receives input while open and is cleared when closed |
| Focus | Focus returns to the background view or specified target view |
| Event disposal | Subscriptions are disposed when the event loop terminates |
| Stale data | Service rechecks state before executing |
| Standalone UI | Interrupt terminates `TerminalUI.run()` after a decision is made |
| Embedded UI | Closing the modal does not terminate the application's event loop |
| Non-interactive | Command uses options/arguments instead of DialogView |

Unit tests can verify context builders, preview formatting, and decision mapping. Integration tests should use a simulated terminal or pseudo-terminal to verify Enter key handling, focus navigation, button selection, and closing modals. Do not check text output alone; verify the service is invoked only in the confirmed branch.

## 18. Common Issues

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Dialog does not appear | `ui.configure(dialog)` or `ui.setModal(dialog)` was not called | Configure the view and set the modal before starting the UI loop |
| Button does not respond | No action attached and `ButtonViewSelectEvent` not handled | Attach `setAction` or subscribe on the event loop |
| Dialog remains after selecting a button | Callback did not call `ViewService.setModal(null)` | Clear the modal after recording the decision |
| Standalone UI does not exit | Modal was closed without interrupting the loop | Dispatch `ShellMessageBuilder.ofInterrupt()` in standalone UIs |
| Entire TUI stops when only trying to close a dialog | Sent an interrupt inside an app with a long-lived event loop | Only clear the modal and keep the event loop running |
| Action runs even when user cancels | Wrong default decision or service called prior to confirmation | Default to cancel and call the service only after checking confirm |
| Dialog shows stale content | Reused snapshot or views from a previous run | Create fresh context and views for each operation |
| Event handler still runs after closing | Subscription was not disposed | Register the Disposable with `eventLoop.onDestroy(...)` |
| Dialog does not receive input | Modal was not set or focus is incorrect | Check `setModal` and `setFocus` |

## 19. Comprehensive Practice Exercise

Build a `deploy-review` command that displays a confirmation dialog before deploying:

1. Create a `DeploymentDialogContext` holding project, environment, and version.
2. Create `TerminalUI` from the Spring-configured `TerminalUIBuilder`.
3. Create a root `BoxView` and dialog content using another `BoxView`.
4. Create a `DialogView` with two buttons: `Deploy` and `Cancel`.
5. Subscribe to `ButtonViewSelectEvent` on the event loop and identify the button via `event.view()`.
6. On confirm, record `CONFIRM`; on cancel, keep `CANCEL`.
7. Clear the modal with `dialog.getViewService().setModal(null)`.
8. For a standalone UI, dispatch an interrupt to end `ui.run()`; for an embedded modal, only close the modal.
9. Call `DeploymentService.deploy(...)` only when the decision is `CONFIRM`.
10. Write tests verifying that the cancel button does not invoke the service and that the non-interactive command accepts `--confirm`.

After completing the exercise, you should be able to explain how business data enters the dialog, how `ViewEvent` identifies the originating view, how modals differ from the root view, and why cancelling a dialog must not trigger the operation.

## 20. Completion Criteria

| Competency | Criterion |
| --- | --- |
| DialogView | Constructs dialogs from a content View and ButtonViews |
| TerminalUI | Creates UI via TerminalUIBuilder and configures views |
| Modal | Opens and closes modals while keeping background views intact |
| Context | Passes business data into content and callbacks |
| EventLoop | Subscribes to typed events and identifies sources via `view()` |
| Button | Handles confirm/cancel via actions or events |
| Lifecycle | Terminates standalone UIs and disposes subscriptions |
| ViewService | Manages modals/focus without tightly coupling views to TerminalUI |
| Business rule | Executes business operations only after confirmation and revalidation |
| Automation | Supports non-interactive execution without a dialog |
| Testing | Tests events, modals, cancellation, and service invocation |

## References

- [Spring Shell 3.4.3 — DialogView](https://docs.spring.io/spring-shell/reference/3.4/tui/views/dialog.html)
- [Spring Shell 3.4.3 — TerminalUI](https://docs.spring.io/spring-shell/reference/3.4/tui/intro/terminalui.html)
- [Spring Shell 3.4.3 — ButtonView](https://docs.spring.io/spring-shell/reference/3.4/tui/views/button.html)
- [Spring Shell 3.4.3 — `DialogView` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/DialogView.html)
- [Spring Shell 3.4.3 — `ButtonView` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ButtonView.html)
- [Spring Shell 3.4.3 — `TerminalUI` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/TerminalUI.html)
- [Spring Shell 3.4.3 — `TerminalUIBuilder` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/TerminalUIBuilder.html)
- [Spring Shell 3.4.3 — `EventLoop` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/EventLoop.html)
- [Spring Shell 3.4.3 — `ViewService` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ViewService.html)
- [Spring Shell 3.4.3 — `ViewComponent` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ViewComponent.html)
