# Closing the UI, Restoring the Terminal, and Releasing Resources

A Terminal UI screen may work fine while the user completes a task, yet still leave the terminal in an abnormal state if the shutdown path is not handled properly. Common symptoms include a missing cursor, typed characters not echoing, Enter not advancing lines normally, or the process keeping threads alive after the UI has closed.

In Spring Shell 3.3, you must separately manage the UI loop, event loop, subscriptions, ViewComponentExecutor, and the JLine Terminal instance. Each component shuts down differently. TerminalUI coordinates the UI and event loop; Terminal is a lower-level resource; the Spring ApplicationContext manages the lifecycle of auto-configured beans.

This lesson uses Spring Shell 3.3.x and JLine 3. The goal is to terminate the UI intentionally, restore terminal attributes when the application modifies them, and release resources according to ownership.

## 1. Distinguishing Lifecycles

Do not treat a "close UI" action as closing every resource. Multiple objects participate in a Spring Shell screen:

| Component | Responsibility | How It Terminates |
|---|---|---|
| `TerminalUI` | Coordinates views, event loop, keys, and mouse | Dispatch an interrupt message to exit `run()` |
| `EventLoop` | Receives and dispatches events | Ends the loop; disposes subscriptions registered with `onDestroy(...)` |
| `ViewComponent` | Runs a view inside a terminal region | Call `exit()` or await/cancel the async run |
| `ViewComponentExecutor` | Runs a view asynchronously | Call `close()` when the application owns the executor |
| JLine `Terminal` | Manages OS terminal input, output, and state | Call `close()` when the terminal's owner finishes |
| Spring `ApplicationContext` | Manages application beans and resources | Closes the context when the application exits |

These classes do not substitute for one another. For instance, stopping `TerminalUI.run()` does not mean the terminal is closed. Conversely, closing the terminal while the event loop is still reading input can crash the UI or prevent the main shell from continuing to use the terminal.

Identify who created and owns each object before deciding where to call `close()`.

## 2. TerminalUI Runs Blocking

`TerminalUI` coordinates the terminal, event loop, key/mouse events, and view tree. You can create it with `TerminalUIBuilder`:

```java
TerminalUI ui = terminalUIBuilder.build();

BoxView root = new BoxView();
root.setTitle("Dashboard");

ui.configure(root);
ui.setRoot(root, true);
ui.run();
```

`ui.run()` is a blocking operation. It returns only after the UI loop ends. Therefore, the command calling `run()` holds the current thread until an appropriate termination signal arrives.

In the Spring Shell 3.3 API, `TerminalUI` does not implement `AutoCloseable` and has no `close()` method. Do not call `ui.close()` or assume closing a `TerminalUI` object releases the terminal. Terminate the event loop via the event mechanism, then handle resources owned by the application.

## 3. Requesting TerminalUI Exit with an Interrupt Message

`EventLoop` receives messages via `dispatch(...)`. Spring Shell provides `ShellMessageBuilder.ofInterrupt()` to create a message asking the UI loop to stop.

For example, binding Ctrl+Q as the exit key:

```java
import org.springframework.shell.component.message.ShellMessageBuilder;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.component.view.event.EventLoop;
import org.springframework.shell.component.view.event.KeyEvent;
import org.springframework.stereotype.Component;

import reactor.core.Disposable;

@Component
public class DashboardCommand {

    private final TerminalUIBuilder terminalUIBuilder;

    public DashboardCommand(TerminalUIBuilder terminalUIBuilder) {
        this.terminalUIBuilder = terminalUIBuilder;
    }

    public void show() {
        TerminalUI ui = terminalUIBuilder.build();

        BoxView root = new BoxView();
        root.setTitle("Dashboard");
        ui.configure(root);
        ui.setRoot(root, true);

        EventLoop eventLoop = ui.getEventLoop();

        Disposable quitOnCtrlQ = eventLoop.keyEvents()
            .filter(event ->
                event.hasCtrl()
                    && event.getPlainKey() == KeyEvent.Key.q
            )
            .subscribe(event ->
                eventLoop.dispatch(ShellMessageBuilder.ofInterrupt())
            );

        eventLoop.onDestroy(quitOnCtrlQ);

        try {
            ui.run();
        }
        finally {
            quitOnCtrlQ.dispose();
        }
    }
}
```

When the user presses Ctrl+Q:

1. `keyEvents()` emits a `KeyEvent`.
2. The filter matches the Ctrl+Q combination.
3. The callback dispatches `ofInterrupt()` into the event loop.
4. `ui.run()` returns when the loop exits.

`eventLoop.onDestroy(quitOnCtrlQ)` registers the subscription so the event loop disposes it automatically when ending. `finally` also disposes the subscription in case `run()` exits via an exception or another control path. Calling `dispose()` more than once is safe on a `Disposable`.

Never use `Thread.stop()` to terminate the UI. Abruptly killing a thread can bypass terminal restoration, corrupt shared state, or leave resources unreleased.

## 4. Tying Subscriptions and Background Tasks to the Event Loop

A view may subscribe to many event sources: keys, mouse, resize, timers, or data streams from services. If a subscription stays alive after the view closes, callbacks can still mutate a closed UI or retain references to objects no longer needed.

`EventLoop.onDestroy(Disposable)` attaches a Reactor `Disposable` to the event loop's lifecycle:

```java
Disposable updates = inventoryService.watchChanges()
    .subscribe(
        update -> eventLoop.dispatch(
            ShellMessageBuilder.ofRedraw()
        ),
        error -> log.warn("Unable to receive inventory updates", error)
    );

eventLoop.onDestroy(updates);
```

When the event loop ends, the subscription is disposed. If a task has multiple subscriptions, group them into a `Disposables.composite()` and register the composite with `onDestroy(...)`.

Example:

```java
import reactor.core.Disposable;
import reactor.core.Disposables;

Disposable.Composite subscriptions = Disposables.composite();

subscriptions.add(eventLoop.keyEvents().subscribe(this::handleKey));
subscriptions.add(eventLoop.mouseEvents().subscribe(this::handleMouse));
subscriptions.add(inventoryService.watchChanges()
    .subscribe(this::updateModel));

eventLoop.onDestroy(subscriptions);
```

Only register tasks that genuinely belong to the view's lifecycle. Background tasks that must continue running after the user closes the screen must be managed by a separate service or lifecycle, not mistakenly bound to the event loop.

## 5. Restoring Terminal Attributes After Modification

A terminal has attributes controlling how the operating system processes input, such as:

- `ECHO`: whether typed characters are echoed back.
- `ICANON`: whether input is processed line-by-line or character-by-character.
- `ISIG`: whether control characters like Ctrl+C are converted into signals.
- `VMIN` and `VTIME`: read return conditions in non-canonical mode.

If the application switches the terminal into raw mode or alters input attributes itself, save the initial state and restore it in `finally`.

JLine provides `enterRawMode()`. It returns the original `Attributes` so the application can restore them later:

```java
import org.jline.terminal.Attributes;
import org.jline.terminal.Terminal;

public void runRawOperation(Terminal terminal) throws Exception {
    Attributes originalAttributes = terminal.enterRawMode();

    try {
        terminal.writer().println("In raw mode. Press any key to continue.");
        terminal.writer().flush();

        int key = terminal.reader().read();
        terminal.writer().printf("Key code: %d%n", key);
        terminal.writer().flush();
    }
    finally {
        terminal.setAttributes(originalAttributes);
        terminal.writer().flush();
    }
}
```

Restore in `finally` so restoration still runs if reading input or business logic throws an exception.

Do not switch the terminal into raw mode manually if JLine or the Spring Shell component using the terminal already manages that input mode. Modify attributes only when the application truly needs lower-level control and understands the effect of each flag.

## 6. Do Not Close Spring Shell's Shared Terminal

In a Spring Shell 3.3 application with JLine auto-configuration, the `org.jline.terminal.Terminal` bean is created by `JLineShellAutoConfiguration`. This bean declares `destroyMethod="close"`, so Spring invokes `close()` when the ApplicationContext closes.

Example command receiving the terminal via constructor:

```java
import org.jline.terminal.Terminal;
import org.springframework.stereotype.Component;

@Component
public class TerminalStatus {

    private final Terminal terminal;

    public TerminalStatus(Terminal terminal) {
        this.terminal = terminal;
    }

    public void printStatus() {
        terminal.writer().println("Terminal is active.");
        terminal.writer().flush();
    }
}
```

The command is merely borrowing the shared terminal. When a dedicated screen ends while the shell continues running, do not call `terminal.close()` in `finally`. Closing the terminal here can leave the prompt, subsequent commands, and other shell components without valid I/O.

In this setup, responsibilities are divided as follows:

- The command terminates the `TerminalUI` loop.
- View subscriptions are disposed.
- Terminal attributes modified by the command are restored.
- Spring keeps the terminal open for the shell to use on subsequent commands.
- When the application closes the ApplicationContext, Spring invokes `Terminal.close()` per the bean configuration.

Closing a view does not mean closing the shell.

## 7. Closing an Application-Created Terminal

If the application creates its own terminal via `TerminalBuilder`, the application owns that resource and must close it when finished.

You can use try-with-resources:

```java
import org.jline.terminal.Terminal;
import org.jline.terminal.TerminalBuilder;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.BoxView;

public void runStandaloneUi() throws Exception {
    try (Terminal terminal = TerminalBuilder.builder().build()) {
        TerminalUI ui = new TerminalUIBuilder(terminal).build();

        BoxView root = new BoxView();
        root.setTitle("Standalone UI");
        ui.configure(root);
        ui.setRoot(root, true);

        // Attach handler sending ShellMessageBuilder.ofInterrupt()
        // to EventLoop before running the UI.
        ui.run();
    }
}
```

When the `try` block exits, `Terminal.close()` is invoked even if `ui.run()` throws an exception. The terminal must be closed only after the UI loop has finished, since the UI uses it to read input and write output.

Do not create a new system terminal every time a screen opens if the application already has a shared terminal from Spring. JLine interacts with the process terminal; multiple instances driving the same terminal can conflict over input, cursor, and state.

## 8. Using ViewComponent for Non-Fullscreen UIs

`ViewComponent` runs a view in non-fullscreen mode. You can construct it via the auto-configured `ViewComponentBuilder`:

```java
import org.springframework.shell.component.ViewComponent;
import org.springframework.shell.component.ViewComponentBuilder;
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.stereotype.Component;

@Component
public class StatusPanel {

    private final ViewComponentBuilder viewComponentBuilder;

    public StatusPanel(ViewComponentBuilder viewComponentBuilder) {
        this.viewComponentBuilder = viewComponentBuilder;
    }

    public void show() {
        BoxView view = new BoxView();
        view.setTitle("Status");

        ViewComponent component = viewComponentBuilder.build(view);
        component.runBlocking();
    }
}
```

`runBlocking()` runs the component loop on the current thread. To finish the component, call `component.exit()` from a view action or appropriate control logic. This method asks the component loop to exit; it does not close the shared terminal.

For asynchronous execution:

```java
ViewComponent component = viewComponentBuilder.build(view);
ViewComponent.ViewComponentRun run = component.runAsync();

// You can continue other work while the view is displayed.

run.await();
```

`ViewComponentRun` provides:

- `await()`: waits for the component to finish.
- `cancel()`: cancels the asynchronous run.
- `isDone()`: checks whether the run has completed.

Prefer `component.exit()` for normal user-initiated exit paths. Use `cancel()` when an asynchronous run must be aborted. Always await or confirm completion before closing executors or resources used by the view.

## 9. Releasing ViewComponentExecutor

`ViewComponentExecutor` runs a view on a thread so the command does not block while the component is active. This class implements `AutoCloseable` and provides `close()` to release the executor.

If the application creates the executor itself, close it:

```java
import org.jline.terminal.Terminal;
import org.springframework.shell.component.ViewComponent;
import org.springframework.shell.component.ViewComponentExecutor;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.control.View;

public void runOwnedComponent(
        TerminalUI terminalUI,
        Terminal terminal,
        View view) throws Exception {

    try (ViewComponentExecutor executor = new ViewComponentExecutor()) {
        ViewComponent component = new ViewComponent(
            terminalUI, terminal, executor, view
        );

        ViewComponent.ViewComponentRun run = component.runAsync();

        try {
            run.await();
        }
        finally {
            if (!run.isDone()) {
                run.cancel();
            }
        }
    }
}
```

This example applies only when the executor is created and owned within the same scope. When using a Spring-injected `ViewComponentBuilder`, the builder uses the `ViewComponentExecutor` provided by `TerminalUIAutoConfiguration`. Let the ApplicationContext manage that bean; do not close the shared executor after every command.

`ViewComponentExecutor.stop()` stops a component launched by the executor. `close()` shuts down the executor and should be called after runs have completed or been cancelled.

## 10. Restoring Screen and Output After the UI Ends

After a full-screen UI stops, the shell typically needs to resume displaying its prompt. A few practices keep the transition clean:

- Terminate the event loop before the command prints its final message.
- Restore any terminal attributes modified by the application.
- Write a newline if the UI ended mid-line.
- Flush the writer so final output reaches the terminal.
- Do not clear the screen or emit arbitrary control sequences if the main shell is about to show its prompt.

Example command cleanup:

```java
Attributes originalAttributes = terminal.getAttributes();

try {
    ui.run();
}
finally {
    quitSubscription.dispose();

    // Only restore state that this command modified.
    terminal.setAttributes(originalAttributes);

    terminal.writer().println();
    terminal.writer().flush();
}
```

Do not call `setAttributes(...)` to restore state if the command never altered terminal attributes or if another component owns that change. Only restore state introduced within your own scope.

If a view uses colors, cursor changes, or special display modes, verify the outcome on the target terminal emulator. Not all terminals support the same capabilities; provide fallback rendering when needed.

## 11. Closing the UI on Exceptions or Signals

Normal exit is not the only path. `ui.run()` can end due to errors during view handling, terminal read errors, or interrupt signals.

Keep cleanup operations inside `finally`:

- Dispose view subscriptions and timers.
- Restore modified terminal attributes.
- Stop asynchronously running components.
- Write final output and flush if the terminal is still usable.
- Let Spring close the terminal bean when the ApplicationContext ends.

Do not swallow exceptions just to hide display errors. If reporting is needed, log the exception at the appropriate layer and let the command's error-handling flow continue.

For Ctrl+C or OS signals, clarify whether the application wants to cancel the view, exit the shell, or terminate the whole process. Avoid replacing JLine's signal handler simply to ignore signals. If registering a custom handler, retain and restore the previous handler using the JLine API your application uses.

## 12. Distinguishing Closing a View from Closing ApplicationContext

Spring Shell manages resources according to the ApplicationContext lifecycle. The built-in `quit` or `exit` command requests the shell to exit and closes the Spring application context. When the context closes, Spring runs bean destroy callbacks, including JLine `Terminal` configured with `destroyMethod="close"`.

If you only want to close a dashboard and return to the prompt, do not close the context. Terminate `TerminalUI` or `ViewComponent`, dispose subscriptions, and return control to the command handler.

If the application needs to exit completely:

1. Request the UI loop to stop.
2. Wait for or cancel asynchronous components.
3. Dispose subscriptions and view-bound tasks.
4. Return control to the shell.
5. Let the standard quit/exit mechanism close the ApplicationContext.
6. Spring closes beans with lifecycle cleanup, including the shared terminal.

Do not call `System.exit()` as a substitute for this flow. `System.exit()` can terminate the JVM before Spring and other resources finish cleaning up.

## 13. Testing Lifecycle and Terminal Restoration

A test that only verifies UI content renders is not enough. You must also test exit paths and post-close state.

| Case | What to Verify |
|---|---|
| User presses Ctrl+Q | `TerminalUI.run()` terminates |
| View throws an exception | Subscriptions are disposed and terminal attributes are restored |
| Blocking component | `exit()` ends the loop |
| Async component | `await()` completes or `cancel()` is invoked |
| View with background subscription | Subscription is disposed when the event loop finishes |
| Command finishes while shell continues | Shared terminal remains operational |
| ApplicationContext closes | JLine terminal bean is closed |
| Application-created terminal | `close()` is called when the owning block finishes |

To test terminal attributes, save state before modifying:

```java
Attributes before = terminal.getAttributes();

try {
    // Run operation or UI that modifies terminal.
}
finally {
    terminal.setAttributes(before);
}

Attributes after = terminal.getAttributes();
// Compare important flags between before and after.
```

For realistic interactive tests, use a pseudo-terminal (PTY) to send Ctrl+Q or Ctrl+C and inspect the prompt after the UI exits. Stream-based mock terminals can verify event-loop logic and output, but they do not prove the OS terminal properly restored its attributes.

Also test the exception path: have a view or callback throw a controlled error and verify `finally` still disposes subscriptions and restores state.

## 14. Common Mistakes

**Calling `ui.close()` after `ui.run()`.** Spring Shell 3.3 `TerminalUI` has no `close()` API. Terminate the loop via an interrupt message and clean up associated resources.

**Closing the terminal inside every command.** The Spring-managed terminal is shared by the shell. Closing it when a single command finishes breaks subsequent commands.

**Forgetting to dispose subscriptions.** Reactive streams can retain threads, callbacks, and references to stale views. Use `EventLoop.onDestroy(...)` or `finally`.

**Cleaning up only on normal user exit.** Exceptions can skip code after `run()`. Place cleanup inside `finally`.

**Switching to raw mode without restoring.** `ECHO` or `ICANON` may remain in the wrong state after the view closes. Save the initial `Attributes` and call `setAttributes(...)` in `finally`.

**Closing ViewComponentExecutor too early.** The executor may still have running tasks. Finish or cancel the component before closing the executor.

**Using `cancel()` for every exit path.** `cancel()` aborts an async run. For normal user-initiated exits, use `ViewComponent.exit()` to ask the loop to finish.

**Calling `System.exit()` from a view.** The JVM may exit before Spring closes the context and resources. Exit the UI, return to the shell, and use the standard quit/exit flow.

**Creating multiple system terminals.** Multiple terminals driving the same JVM terminal session can conflict. Prefer the shared terminal bean provided by Spring Shell.

**Ignoring unsupported terminal capabilities.** Colors, cursors, and screen modes vary across terminal emulators. Check capabilities and provide fallbacks.

## 15. Terminal UI Pre-Release Checklist

- [ ] Clearly identify whether the terminal is managed by Spring or created by the application.
- [ ] Build the UI from `TerminalUIBuilder` or `ViewComponentBuilder` as appropriate.
- [ ] Provide a key or action to request loop termination.
- [ ] Use `ShellMessageBuilder.ofInterrupt()` to exit `TerminalUI.run()`.
- [ ] Register subscriptions with `EventLoop.onDestroy(...)`.
- [ ] Dispose subscriptions in `finally` to cover exception paths.
- [ ] Call `ViewComponent.exit()` for normal exit paths.
- [ ] For async components, await or cancel the run before releasing the executor.
- [ ] Save and restore `Attributes` if code modifies terminal mode directly.
- [ ] Never close the shared terminal from an individual command.
- [ ] Close application-created terminals via try-with-resources.
- [ ] Let Spring close the terminal bean when the ApplicationContext closes.
- [ ] Flush output after final messages and restore the prompt.
- [ ] Test normal exit, exception, and signal paths.
- [ ] Test on a PTY or the target OS terminal emulator.

## 16. Official References

- [Spring Shell 3.3 API — TerminalUI](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUI.html): `run()`, `getEventLoop()`, `configure(...)`, and `setRoot(...)`.
- [Spring Shell 3.3 API — TerminalUIBuilder](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUIBuilder.html): creating and configuring `TerminalUI`.
- [Spring Shell 3.3 API — EventLoop](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/event/EventLoop.html): event streams and `onDestroy(Disposable)`.
- [Spring Shell 3.3 API — ShellMessageBuilder](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/message/ShellMessageBuilder.html): creating interrupt messages via `ofInterrupt()`.
- [Spring Shell 3.3 API — JLineShellAutoConfiguration](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/JLineShellAutoConfiguration.html): `Terminal` bean with `destroyMethod="close"`.
- [Spring Shell 3.3 API — TerminalUIAutoConfiguration](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/TerminalUIAutoConfiguration.html): builder and executor beans for Terminal UI.
- [Spring Shell 3.3 API — ViewComponent](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponent.html), [ViewComponentExecutor](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponentExecutor.html), and [ViewComponentRun](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponent.ViewComponentRun.html): terminating views and managing async runs.
- [JLine 3 — Terminal](https://jline.org/versions/3.x/docs/terminal/): creating and managing terminals, signals, capabilities, and resource lifecycles.
- [JLine 3 — Terminal Attributes](https://jline.org/versions/3.x/docs/advanced/terminal-attributes/): saving, modifying, and restoring terminal attributes.

A UI is only cleanly closed when its loop has stopped, view-specific subscriptions and tasks have been released, terminal state modified by the application has been restored, and resources have been closed by their rightful owners. Keep the shared terminal open until Spring Shell closes the ApplicationContext so users can return to the prompt and keep working.
