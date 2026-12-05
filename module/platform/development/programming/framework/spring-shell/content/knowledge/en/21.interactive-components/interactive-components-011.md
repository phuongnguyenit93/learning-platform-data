# Exiting or Cancelling a Component Without Corrupting Application State

Interactive components in Spring Shell help commands ask for data, select items, or display a terminal UI. Users can leave a component before finishing. When that happens, the application must stop within the proper scope, release temporary resources, and preserve unconfirmed business data.

Cancelling a UI action does not automatically roll back what the application already wrote to a database, sent over the network, or changed in a service. Therefore, separate in-progress input data from accepted state, commit only after the user finishes and confirms, and design cleanup for every exit path.

This article uses the Spring Shell 3.3.x API. Illustrated packages belong to `org.springframework.shell.component`, `org.springframework.shell.component.flow`, and `org.springframework.shell.component.view`; these differ from the reorganized TUI packages in Spring Shell 4.

## 1. Distinguishing component exit, flow stop, and shell quit

Spring Shell 3.x has multiple interaction layers. Each layer has its own termination mechanism:

| Scope | Mechanism | Outcome |
|---|---|---|
| An input or selector component | `AbstractComponent.OPERATION_EXIT` | Ends the current component's input-reading loop |
| A step in a wizard | `next(...)` function returning `null` or a nonexistent ID | Stops the component flow at that step |
| A running view | `ViewComponent.exit()` | Requests the view execution loop to finish |
| An asynchronously running view | `ViewComponentRun.cancel()` | Cancels the view run; status can be awaited and checked via `await()` and `isDone()` |
| A modal view | `TerminalUI.setModal(null)` | Removes the current modal from the UI |
| Entire Spring Shell session | Built-in `quit` or `exit` command | Exits the shell and enters application shutdown |

Do not use shell exit operations in place of closing a dialog or cancelling a wizard step. Similarly, stopping a component does not mean the application context or JVM process must terminate.

## 2. Basic components with exit operations

Built-in components such as `StringInput`, `PathInput`, `ConfirmationInput`, `SingleItemSelector`, and `MultiItemSelector` inherit shared mechanics from `AbstractComponent` or its support classes.

`AbstractComponent` exposes the `OPERATION_EXIT` constant alongside operations such as `OPERATION_SELECT`, `OPERATION_UP`, `OPERATION_DOWN`, and `OPERATION_BACKSPACE`. Components use a key map to translate terminal keys into operations. The exact key depends on the component's key map and terminal configuration; when customizing the exit key, check bindings for the exact component and version in use.

You can run a component directly and obtain the updated context:

```java
import org.springframework.shell.component.StringInput;
import org.springframework.shell.component.StringInput.StringInputContext;
import org.jline.terminal.Terminal;

class ProjectNamePrompt {

    private final Terminal terminal;

    ProjectNamePrompt(Terminal terminal) {
        this.terminal = terminal;
    }

    String ask() {
        StringInput input = new StringInput(terminal, "Project name", null);
        StringInputContext result = input.run(StringInputContext.empty());

        String projectName = result.getResultValue();
        if (projectName == null || projectName.isBlank()) {
            return null;
        }
        return projectName;
    }
}
```

`run(ComponentContext<?>)` returns the component's specific context. With `StringInput`, you can read `getResultValue()` to find the final value returned by the component. Do not assume an empty value always means the user pressed cancel: depending on business rules, an empty string could be valid input or invalid input. If an explicit distinction is needed, provide a dedicated cancel choice or store a separate decision state.

If the component was created with a `defaultValue`, check how the default value participates in the result before using `null` as a cancellation signal. When you need to distinguish "accepted default value" from "cancelled", store a dedicated decision instead of inferring it from the result string.

`OPERATION_EXIT` is a component operation. It is not the `quit` command, does not close `ApplicationContext`, and does not automatically roll back data the application already wrote earlier.

## 3. Using pre-run and post-run handlers according to their responsibilities

`AbstractComponent` provides `addPreRunHandler(...)` and `addPostRunHandler(...)`. They are suited for preparing or finalizing the component's own state.

```java
import org.springframework.shell.component.StringInput;

StringInput input = new StringInput(terminal, "Project name", null);

input.addPreRunHandler(context -> {
    context.setMessage("Enter name then press Enter to continue");
});

input.addPostRunHandler(context -> {
    // Only handle UI state or temporary component data.
    // Do not save the project to the database here.
});

StringInput.StringInputContext result =
        input.run(StringInput.StringInputContext.empty());
```

Pre-run handlers are called before component execution logic; post-run handlers are used for post-execution steps after the component runs. Keep these handlers short and avoid hard-to-reverse business side effects.

If you need to guarantee cleanup when a component throws an exception or a command aborts in an error branch, place cleanup in a `finally` block at the component call site:

```java
StringInput.StringInputContext result;
try {
    result = input.run(StringInput.StringInputContext.empty());
} finally {
    clearTemporaryPromptState();
}
```

Here `clearTemporaryPromptState()` only cleans up temporary data owned by the command. If a value is needed after the component finishes, keep it in the context or a local variable and validate it before committing.

## 4. Stopping a flow with `next(...)`

When multiple components run sequentially, `ComponentFlow` lets you declare steps and execution order. Each step can supply a `next(...)` function to select the ID of the next component. According to the Spring Shell 3.x API, if the function returns `null` or a nonexistent ID, the flow stops at the current step.

Example conditional flow:

```java
import java.util.Map;

import org.springframework.shell.component.flow.ComponentFlow;

ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withSingleItemSelector("action")
            .name("Choose action")
            .selectItems(Map.of(
                    "Create project", "create",
                    "Cancel", "cancel"))
            .next(context -> "create".equals(
                    context.getResultItem().map(item -> item.getItem()).orElse(null))
                    ? "projectName"
                    : null)
            .and()
        .withStringInput("projectName")
            .name("Project name")
            .and()
        .build();
```

If the user chooses `cancel`, `next` returns `null` and the flow stops without running the name input step. If `create` is chosen, the flow proceeds to the component with ID `projectName`.

Stopping a flow does not automatically mean the entire command was cancelled. The command still receives the flow result and must decide how to process the context.

## 5. Reading flow results and detecting the cancel branch

`ComponentFlow.run()` returns a `ComponentFlowResult`. This API provides `getContext()` to read stored results. `ComponentFlowResult` does not have a dedicated `isCancelled()` method, so the application should record the choice or completion state using a clear convention.

Flow input specs have `storeResult(boolean)`, which defaults to `true`. When enabled, the component result is stored in `ComponentContext` under the component's ID. Values can be read via `get(key, type)`.

A more complete example: the user chooses create or cancel, enters a name, and then confirms before the application calls the service:

```java
import java.util.List;

import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.shell.component.flow.ComponentFlow.ComponentFlowResult;
import org.springframework.shell.component.flow.SelectItem;

// componentFlowBuilder is injected from the Spring context.
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withSingleItemSelector("action")
            .name("What would you like to do?")
            .selectItems(List.of(
                    SelectItem.of("Create project", "create"),
                    SelectItem.of("Cancel", "cancel")))
            .storeResult(true)
            .next(context -> "create".equals(
                    context.getResultItem().map(item -> item.getItem()).orElse(null))
                    ? "projectName"
                    : null)
            .and()
        .withStringInput("projectName")
            .name("Project name")
            .storeResult(true)
            .next(context -> context.getResultValue() != null
                    && !context.getResultValue().isBlank()
                    ? "confirm"
                    : null)
            .and()
        .withConfirmationInput("confirm")
            .name("Confirm project creation?")
            .storeResult(true)
            .and()
        .build();

ComponentFlowResult flowResult = flow.run();
ComponentContext<?> values = flowResult.getContext();

String action = values.get("action", String.class);
String projectName = values.get("projectName", String.class);
Boolean confirmed = values.get("confirm", Boolean.class);

if (!"create".equals(action)
        || projectName == null
        || projectName.isBlank()
        || !Boolean.TRUE.equals(confirmed)) {
    return "Cancelled. No project was created.";
}

projectService.create(projectName);
return "Created project " + projectName;
```

Points to note:

- Component IDs (`action`, `projectName`, `confirm`) serve as keys for reading data from the context.
- `next(...)` stops the flow when the user selects `cancel` or enters a blank project name.
- `Boolean.TRUE.equals(confirmed)` only allows committing when the user explicitly confirms.
- `projectService.create(...)` only runs after all results have been verified.

If business rules allow empty names, do not use an empty string as a cancellation signal. Keep a dedicated flag or cancel choice to distinguish "the user left it blank" from "the user actively cancelled".

## 6. Do not write business state while the user is still typing

A common design mistake is updating the database or service state directly inside each input step. If the user cancels at the final step, earlier steps have already mutated real data and cannot be rolled back merely by stopping the flow.

Split data into two stages:

1. **Draft:** temporary data held in local variables, a DTO, or `ComponentContext`.
2. **Committed:** data that has passed validation and user confirmation; only now invoke the write service.

Example DTO for a new project:

```java
record ProjectDraft(String name) {
}
```

Building the draft from flow results:

```java
ProjectDraft draft = new ProjectDraft(
        values.get("projectName", String.class));

validate(draft);
projectService.create(draft);
```

If the flow terminates early or confirmation is `false`, discard the draft and return a cancellation message. There is no need to delete records from the database because no write occurred.

For workflows with multiple write steps, place the commit logic in a transactional service. The UI only collects input and asks for confirmation; the service is responsible for enforcing business invariants.

## 7. Using `ViewComponent.exit()` to end a view loop

Spring Shell 3.x has `ViewComponent` to run a `View` within a non-fullscreen terminal region. `runBlocking()` runs a synchronous loop; `exit()` requests that loop to finish.

```java
import org.jline.terminal.Terminal;
import org.springframework.shell.component.ViewComponent;
import org.springframework.shell.component.ViewComponentExecutor;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.control.View;

ViewComponent viewComponent = new ViewComponent(
        terminalUI,
        terminal,
        viewComponentExecutor,
        view);

viewComponent.runBlocking();
```

From a view callback or the component owning the loop, you can call `viewComponent.exit()` when the user selects Cancel or when the application wants to close the view. `exit()` only requests stopping that view's execution loop; it is not a command to exit Spring Shell.

`TerminalUI.run()` is the application-level terminal UI loop and is also a blocking operation. If you only want to close a window or modal, close that specific view rather than stopping the root UI loop.

## 8. Cancelling an asynchronously running view

`ViewComponent.runAsync()` returns `ViewComponent.ViewComponentRun`. This status object provides:

- `cancel()` to cancel the component run.
- `await()` to wait for the component to finish.
- `isDone()` to check whether the component has completed.

Example managing the lifecycle of a background view:

```java
import org.jline.terminal.Terminal;
import org.springframework.shell.component.ViewComponent;
import org.springframework.shell.component.ViewComponent.ViewComponentRun;
import org.springframework.shell.component.ViewComponentExecutor;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.control.AbstractView;
import org.springframework.shell.component.view.control.View;

ViewComponent viewComponent = new ViewComponent(
        terminalUI,
        terminal,
        viewComponentExecutor,
        view);

ViewComponentRun run = viewComponent.runAsync();
try {
    // Coordinator waits for confirmation event or cancellation request.
    if (cancelRequested()) {
        run.cancel();
    }
    run.await();
} finally {
    if (!run.isDone()) {
        run.cancel();
        run.await();
    }
    if (view instanceof AbstractView abstractView) {
        abstractView.destroy();
    }
}
```

`cancelRequested()` in the example is an application method representing a cancellation event coming from a button, keystroke, or coordinator. Do not leave an infinite polling loop in the main command; wire cancellation events to real callbacks or the event loop.

If the application created its own `ViewComponentExecutor`, close the executor when no views remain using it. `ViewComponentExecutor` implements `AutoCloseable`; do not close a shared executor when a single component ends.

## 9. Dismissing a modal while keeping the main screen

`TerminalUI` supports an active modal view. The modal sits above other views and receives input. When the user cancels the dialog, call `setModal(null)` to clear the current modal:

```java
terminalUI.setModal(dialogView);

// When the user chooses Cancel or closes the dialog:
terminalUI.setModal(null);
```

This call only removes the modal from the UI. It does not decide on its own whether draft data should be saved; the command/service must still check the result before committing.

If the dialog is an `AbstractView` that registered subscriptions or internal state, call `destroy()` when the view lifecycle ends to clean up running state. Do not clear the root view or stop `TerminalUI` when the goal is merely to close a dialog.

## 10. Cleaning up subscriptions and resources with the view lifecycle

Views can subscribe to keyboard, mouse, or message events via `EventLoop`. Subscriptions must be released when the event loop ends.

Spring Shell 3.x provides `EventLoop.onDestroy(Disposable)` to register a disposable that gets disposed when the event loop terminates.

```java
import reactor.core.Disposable;

Disposable keySubscription = eventLoop.keyEvents()
        .subscribe(event -> handleKey(event));

eventLoop.onDestroy(keySubscription);
```

For views extending `AbstractView`, you can use the view's `onDestroy(Disposable)` to bind cleanup to the view's lifecycle:

```java
import org.springframework.shell.component.view.control.AbstractView;
import reactor.core.Disposable;

@Override
protected void initInternal() {
    Disposable subscription = getEventLoop().keyEvents()
            .subscribe(this::handleKey);
    onDestroy(subscription);
}
```

When the view is destroyed, the subscription is disposed according to the registered lifecycle. This prevents old listeners from continuing to receive events after the user has closed a dialog or switched to another view.

Do not register a new subscription on every redraw. Register during view initialization and attach cleanup immediately when creating the subscription.

## 11. Cancelling the UI does not cancel external side effects

If a command already sent an HTTP request, wrote a file, or updated a database before the user cancelled the view, stopping the component does not automatically undo that side effect.

Classify actions accordingly:

| Action | Cancel Before Commit | Cancel After Execution |
|---|---|---|
| Typing name in `StringInput` | Discard draft value | No impact on business data if not saved yet |
| Picking item in selector | Discard temporary choice | Does not undo operations already sent to a service |
| Creating temporary file | Delete temp file in cleanup | Delete or retain file per recovery policy |
| Sending request to remote system | Can cancel if request has not been sent | Need to check status or invoke compensating API |
| Database write | Do not write before confirmation | Use transactions or appropriate compensating actions |

For asynchronous tasks, propagate a cancellation signal down to the service or API client if the library supports it. Cancelling a `ViewComponentRun` does not automatically cancel every external task the view launched.

If a remote request has already been sent, the client might simply stop waiting for the response while the server still completes the operation. Use request IDs, idempotency keys, or status-checking mechanisms to avoid assuming "UI cancelled" means "operation was cancelled on the server".

## 12. Distinguishing cancelled, declined, and failed

These three states should have distinct meanings:

| Status | Meaning | Handling |
|---|---|---|
| `CANCELLED` | User actively exited the operation | Discard draft, clean up temp resources, and return early |
| `DECLINED` | User answered No to the confirmation question | Do not commit; display a clear declined result |
| `FAILED` | Component or business logic encountered an error | Display error message, log diagnostics, and clean up |
| `COMPLETED` | User finished and data is valid | Commit once and display the result |

Do not catch every exception and treat it as a user cancellation. File read errors, connection errors, or programming errors must be recorded as execution failures so they can be diagnosed.

An enum can help model the outcome:

```java
enum InteractionStatus {
    COMPLETED,
    CANCELLED,
    DECLINED,
    FAILED
}
```

The command result can hold the status alongside the draft data. Only `COMPLETED` status is allowed to proceed to the commit step.

## 13. Handling multi-step cancellation and back navigation

In long flows, users may want to go back to the previous step instead of cancelling everything. Distinguish three actions:

- **Back:** return to the previous step while preserving the current draft if still valid.
- **Cancel:** stop the flow and discard the entire draft.
- **Confirm:** accept the draft and move to the commit step.

`next(...)` controls the ID of the next component. You can return the ID of an earlier component to create a back branch, or return `null` to stop the flow. If you need to keep the draft when going back, store results in `ComponentContext` and overwrite only when the user enters a new value.

Do not use `null` for both Back and Cancel if business logic needs to distinguish the two actions. Provide an explicit choice in the selector or a dedicated navigation state.

Example diagram:

```text
       [Enter name]
            |
            v
       [Choose action]
        /    |     \
       /     |      \
    Back   Cancel   Continue
     |       |         |
     v       v         v
 [Enter name] [Stop]  [Confirm]
                        |
                  +-----+-----+
                  |           |
                 No          Yes
                  |           |
                [Stop]     [Commit]
```

## 14. Testing exit paths

Do not only test the case where the user completes the form. Verify mid-flow stopping and cleanup as well.

| Scenario | What to Verify |
|---|---|
| Exit at the first component | Flow stops, commit service is not called |
| Choose Cancel in selector | `next` stops the flow; context is inspected before use |
| Leave required field blank | Does not proceed to next step or commit |
| Decline confirmation | Create/update service is not called |
| Cancel modal | Modal is removed, root view keeps functioning |
| Call `ViewComponent.exit()` | View loop ends, command/shell keeps running |
| Call `ViewComponentRun.cancel()` | Run is cancelled and completion status is checked |
| Exception inside component | Cleanup runs and error is reported with proper status |
| Event loop ends | Registered subscriptions are disposed |
| Cancel after sending request | Status check or compensation exists if server already executed |

For business logic, test the orchestrating service separately with mocks to assert the commit service is not called when status is `CANCELLED` or `DECLINED`:

```java
if (interactionStatus != InteractionStatus.COMPLETED) {
    return "Operation stopped; data was not saved.";
}

projectService.create(draft);
```

For the UI layer, use a terminal test harness or integration test matching your Spring Shell version to send key sequences and confirm the component stops. Also test cases where a view is cancelled while holding active subscriptions or background tasks.

## 15. Practice exercise

Build a wizard to create a deployment environment with these steps:

1. Enter environment name.
2. Select deployment region.
3. Select resource configuration.
4. Confirm before creating the environment.

Requirements:

- Allow cancelling at every step.
- Allow going back to the previous step without losing valid draft values.
- When Cancel is chosen or confirmation is No, do not call the environment creation service.
- Call the service only after all data is valid and the user confirms Yes.
- If using `ViewComponent`, close the view and dispose subscriptions when finished.
- If the environment creation task already sent a remote request, store the request ID to look up status when the user leaves the UI.
- Test completion, cancellation at each step, declining confirmation, exceptions, and cleanup.

**Deliverables:** flow builder, draft DTO, commit service, state diagram, test cases, and logs proving no side effects occurred when cancelling before commit.

## 16. Pre-release checklist for interactive components

- [ ] Distinguished component exit, flow stop, view exit/cancel, and shell quit.
- [ ] Aware of `OPERATION_EXIT` and the key map of the component in use.
- [ ] Do not assume `ComponentFlowResult` has an `isCancelled()` flag.
- [ ] Flow has an explicit cancel branch and checks context after execution.
- [ ] `null`, blank, and default values are distinguished according to business rules.
- [ ] User-entered data is held in a draft until confirmed.
- [ ] Commit only after validation and confirmation succeed.
- [ ] `ViewComponent.exit()` or `ViewComponentRun.cancel()` is used at the proper scope.
- [ ] Modals are dismissed without stopping the root UI when only closing a dialog.
- [ ] Event subscriptions and view state are cleaned up when the component ends.
- [ ] Executors are closed only by the component that owns them.
- [ ] Cancellation signals are propagated to background tasks if needed.
- [ ] Do not assume cancelling the UI rolls back already-written requests, files, or database rows.
- [ ] Tested all cancellation points, exceptions, and cleanup paths.

## References

- [Spring Shell 3.3 — Flow Components](https://docs.spring.io/spring-shell/reference/3.3/components/ui/index.html)
- [Spring Shell 3.3 — Flow](https://docs.spring.io/spring-shell/reference/3.3/components/flow/index.html)
- [Spring Shell 3.3 — Component Render](https://docs.spring.io/spring-shell/reference/3.3/components/ui/render.html)
- [Spring Shell 3.3 API — `AbstractComponent`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/support/AbstractComponent.html)
- [Spring Shell 3.3 API — `ComponentFlow.ComponentFlowResult`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html)
- [Spring Shell 3.3 API — `ComponentContext`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/context/ComponentContext.html)
- [Spring Shell 3.3 API — `ViewComponent`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponent.html)
- [Spring Shell 3.3 API — `ViewComponent.ViewComponentRun`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponent.ViewComponentRun.html)
- [Spring Shell 3.3 API — `ViewComponentExecutor`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponentExecutor.html)
- [Spring Shell 3.3 API — `TerminalUI`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUI.html)
- [Spring Shell 3.3 API — `EventLoop`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/event/EventLoop.html)
- [Spring Shell 3.3 API — `AbstractView`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/AbstractView.html)
- [Spring Shell 3.3 API — `SingleItemSelectorSpec`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/SingleItemSelectorSpec.html)
- [Spring Shell 3.3 API — `ConfirmationInputSpec`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ConfirmationInputSpec.html)
