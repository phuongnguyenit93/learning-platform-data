# Restoring Terminal State on Errors or Interruptions

## 1. Why Can a Terminal Get Stuck in an Unwanted State?

An interactive CLI may change how the terminal receives keys and renders content. For example, when displaying a full-screen UI, reading a single key, entering a password, or enabling mouse tracking, the application may modify terminal attributes or send ANSI control sequences.

If the command finishes normally, users rarely notice any issue. However, if an exception occurs, the user presses Ctrl+C, the thread is interrupted, or the application exits abruptly before restoring those changes, the terminal can retain the altered state:

- Typed characters no longer appear because echo mode remains disabled.
- Keys are only delivered after pressing Enter because the terminal stays in canonical mode, or vice versa.
- Ctrl+C no longer behaves as expected because signal handling was modified.
- The cursor remains hidden, text color is not reset, or the display remains in the alternate screen.
- Mouse tracking or a special keyboard mode stays active.

The key principle is that every terminal state change must have a corresponding restoration path. Place restoration inside `finally` so it runs both when the operation succeeds and when an exception or cancellation occurs.

## 2. Multiple Layers of State Must Be Restored

Not all display state is stored in the same place. When diagnosing issues, distinguish three layers:

| Layer | Examples | How to Restore |
|---|---|---|
| OS terminal attributes | Echo, canonical mode, signal handling, and control characters | Save `Attributes`, then call `Terminal.setAttributes(...)`. |
| Terminal emulator display state | Text color, cursor, alternate screen, mouse tracking | Send the corresponding exit control sequence or use JLine/TerminalUI lifecycle. |
| Application resources and lifecycle | Terminal, LineReader, event loop, listeners, background tasks | Close or dispose resources owned by the application; let Spring manage framework beans. |

Restoring `Attributes` does not automatically reset every ANSI mode the application enabled. Conversely, sending a color reset code does not restore OS-level echo or canonical mode. You need to know which layer a command modified so you restore the right one.

## 3. Using `try/finally` When Modifying Terminal Attributes

JLine provides `Terminal` and `Attributes` to read, modify, and restore terminal attributes. Before making changes, capture a snapshot of the current state. Afterward, reapply that snapshot inside `finally`.

The following example temporarily switches the terminal to raw mode to read a single key:

~~~java
import java.io.IOException;

import org.jline.terminal.Attributes;
import org.jline.terminal.Terminal;
import org.springframework.stereotype.Component;

@Component
public class KeyReader {

    private final Terminal terminal;

    public KeyReader(Terminal terminal) {
        this.terminal = terminal;
    }

    public int readOneKey() throws IOException {
        // enterRawMode changes attributes and returns the original state.
        Attributes original = terminal.enterRawMode();

        try {
            terminal.writer().println("Press any key...");
            terminal.flush();

            return terminal.reader().read();
        }
        finally {
            // Restore even if read() throws IOException or the thread is cancelled.
            terminal.setAttributes(original);
            terminal.flush();
        }
    }
}
~~~

`Terminal.enterRawMode()` returns the original `Attributes` before switching to raw mode. Raw mode allows reading character by character while altering how the terminal handles echo, line buffering, and signals. Call `setAttributes(original)` in `finally` to restore the exact prior state.

If you only need to temporarily disable echo when entering sensitive data, JLine also provides `terminal.echo(false)`. This method returns the previous echo state; save and restore that exact value:

~~~java
boolean previousEcho = terminal.echo(false);
try {
    // Read sensitive data using an appropriate input reader.
}
finally {
    terminal.echo(previousEcho);
}
~~~

Do not assume echo was initially enabled. Restore the actual saved value so you do not overwrite state set earlier by another component.

## 4. Do Not Close a Spring Shell–Managed Terminal Inside a Command

In a Spring Shell 4.x application with JLine integration, `JLineShellAutoConfiguration` creates the `org.jline.terminal.Terminal` bean and uses it to build `LineReader`, `JLineInputProvider`, and `JLineShellRunner`. Auto-configuration handles closing the terminal when the application context receives its close event.

Spring Shell 4.0.4 also includes a fix for `IllegalStateException: Terminal has been closed` when exiting a shell application from an IDE (issue #1363). If you encounter this error, verify your actual runtime version and check whether application code is closing the shared terminal before the context shuts down.

Because the terminal is a shared shell resource, commands should only modify attributes temporarily and restore them. Do not call `terminal.close()` inside a running command. If a command closes the shared terminal, subsequent commands may fail with errors like `IllegalStateException: Terminal has been closed`.

Distinguish resource ownership:

- **Terminal injected by Spring:** do not close it inside commands; only restore attributes that the command modified.
- **Terminal created by your own code with `TerminalBuilder`:** the code that creates it is responsible for closing it, preferably via try-with-resources.
- **Spring Shell's terminal:** let the application context lifecycle and auto-configuration manage it.

Example of a terminal created by a standalone program:

~~~java
import org.jline.terminal.Terminal;
import org.jline.terminal.TerminalBuilder;

public class StandaloneTerminalTask {

    public void run() throws Exception {
        try (Terminal terminal = TerminalBuilder.builder().build()) {
            terminal.writer().println("Running standalone terminal task");
            terminal.flush();
        }
        // close() is called automatically upon leaving the try block.
    }
}
~~~

This example is for a resource created by your own code. Do not apply try-with-resources to the shared `Terminal` bean managed by Spring Shell.

## 5. Restoring When a Command Throws an Exception

When a command modifies terminal state and then throws an exception, the `finally` block must still run before the exception propagates to the shell. Keep the terminal-manipulation region as short as possible, and never place restoration logic after a `return` statement in the success branch.

~~~java
public String showInteractivePanel() throws IOException {
    Attributes original = terminal.enterRawMode();

    try {
        return renderAndReadSelection();
    }
    finally {
        terminal.setAttributes(original);
        terminal.flush();
    }
}
~~~

If restoration itself can throw an exception, log or record that failure without masking the original cause. For resources with multiple cleanup steps, extract separate helper methods and handle each step independently so one cleanup failure does not prevent the remaining steps.

Do not call `System.exit(...)` inside a command to exit on error. Doing so terminates the JVM immediately at the call site and bypasses normal command, Spring, and JLine cleanup. Throw an appropriate exception or return an error status so the shell and application lifecycle handle it.

## 6. Handling Ctrl+C and Terminal Signals

JLine represents terminal signals using `Terminal.Signal`. Some common signals:

| Signal | Common Trigger | Meaning |
|---|---|---|
| `INT` | Ctrl+C | Interrupt current operation or request termination. |
| `TSTP` | Ctrl+Z on supported systems | Suspend the process. |
| `CONT` | Resume process after suspension | Process resumes execution. |
| `WINCH` | Terminal resize | Layout update or UI redraw needed. |

JLine lets you register a handler with `terminal.handle(signal, handler)`. This method returns the previous handler. Handlers should be short and non-blocking; JLine documentation recommends avoiding operations that could cause deadlocks inside signal handlers.

Signals and how terminals translate control keys into signals can vary across operating systems, terminal emulators, and connection types. Test on the environments your CLI supports; do not assume Ctrl+Z or all POSIX signals behave identically on Windows.

If the application truly needs to replace the `INT` handler temporarily, save the previous handler and restore it in `finally`:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

import org.jline.terminal.Terminal;
import org.jline.terminal.Terminal.Signal;
import org.jline.terminal.Terminal.SignalHandler;

public void runCancelableOperation(Terminal terminal) {
    AtomicBoolean cancelRequested = new AtomicBoolean(false);

    SignalHandler previous = terminal.handle(
            Signal.INT,
            signal -> cancelRequested.set(true));

    try {
        while (!operationFinished()) {
            if (cancelRequested.get()) {
                throw new OperationCancelledException("Operation interrupted by user");
            }

            performOneStep();
        }
    }
    finally {
        // Restore the INT handler to the exact previously registered handler.
        terminal.handle(Signal.INT, previous);
    }
}
~~~

`operationFinished()`, `performOneStep()`, and `OperationCancelledException` are illustrative application components. Only install a custom handler when a command has special Ctrl+C handling requirements. If you replace the global handler without restoring it, JLine's or the shell's Ctrl+C behavior may be altered for subsequent commands.

The handler in the example only sets a cancellation flag. The main processing loop observes the flag and runs cleanup in `finally`. Avoid printing multiple lines, waiting on other threads, or closing the terminal directly inside a signal handler.

## 7. Distinguishing Signals from Java Thread Interruption

Ctrl+C can be represented by JLine as `Terminal.Signal.INT`. Java thread interruption is a separate JVM mechanism, typically triggered when `interrupt()` is called on a waiting thread.

If a blocking method throws `InterruptedException`, restore the interrupt status after handling cleanup:

~~~java
public Result executeTask() {
    try {
        return longRunningService.execute();
    }
    catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new TaskInterruptedException("Task interrupted", ex);
    }
    finally {
        releaseTemporaryResources();
    }
}
~~~

The example assumes `longRunningService.execute()` may throw `InterruptedException`. Restoring the interrupt flag lets upper callers know the thread was interrupted. Never catch `InterruptedException` and swallow it, as doing so can lose the application's stop signal.

When a command uses both a signal handler and thread cancellation, define a clear cancellation mechanism to propagate the stop request to the running work. Cleanup must still execute on a control path that runs `finally`.

## 8. Restoring ANSI Display Modes and Full-Screen UIs

JLine terminal attributes manage input behavior at the terminal level. Certain display modes are instead managed by the terminal emulator, such as:

- Colors and text attributes (bold, underline, inverse).
- Hiding or showing the cursor.
- Alternate screen buffer.
- Mouse tracking.
- Special keyboard modes.

If your code enables a display mode directly, send the corresponding exit sequence when leaving that mode, even when an exception occurs. You can use terminal capabilities exposed through JLine instead of assuming every terminal supports the exact same ANSI sequence.

For example, when changing colors or text attributes directly, reset the style after printing:

~~~java
try {
    terminal.puts(InfoCmp.Capability.enter_bold_mode);
    terminal.writer().println("Processing...");
}
finally {
    terminal.puts(InfoCmp.Capability.exit_attribute_mode);
    terminal.flush();
}
~~~

This snippet requires importing `org.jline.utils.InfoCmp`. Specific capabilities depend on terminfo and terminal type; verify whether a capability is supported before relying on it. When using Spring Shell's `TerminalUI` or the framework's TUI components, prefer the component lifecycle to terminate the event loop and clean up UI state instead of emitting scattered control sequences manually.

For full-screen interfaces, JLine provides `enter_ca_mode` and `exit_ca_mode` capabilities to enter/exit the alternate screen. For the cursor, there are `cursor_invisible` and `cursor_normal`. Pair every enable call with its matching exit call inside the same `try/finally`; if the application uses `TerminalUI`, let the UI component manage the modes it owns.

Do not assume resetting colors also restores the cursor, alternate screen, or mouse tracking. Each mode requires its own exit operation or must be managed by the UI component that owns it.

## 9. Closing the Shell and Closing ApplicationContext

In Spring Shell 4.x, the built-in `quit` command (aliased as `exit`) ends the interactive shell loop. When the application context closes, Spring Shell's JLine components have the opportunity to perform cleanup and close the terminal.

If you need to instruct the Spring application context to close after the shell finishes executing, you can configure:

~~~properties
spring.shell.context.close=true
~~~

This property is not enabled by default. Spring Shell documentation describes it as registering a listener to request context closure after the shell completes its execution logic. This is useful for applications with background threads or resources that would otherwise keep the context alive after the runner finishes.

`quit` exits the shell loop; `spring.shell.context.close=true` controls closing the application context after the shell completes. When the context closes, JLine auto-configuration performs terminal cleanup according to its lifecycle. You do not need to call `close()` yourself on the shared terminal from `quit` or business commands.

## 10. What Happens When the Application Is Terminated Abruptly?

`finally`, `AutoCloseable.close()`, and shutdown hooks enable cleanup along controlled termination paths. However, no Java mechanism guarantees cleanup runs when a process is forcibly killed.

| Situation | Cleanup Likelihood |
|---|---|
| Command completes normally | `finally` runs. |
| Command throws an exception | `finally` runs during stack unwinding. |
| Thread is interrupted | Cleanup runs if code handles interruption and exits through `finally`. |
| User invokes `quit`/`exit` | Shell exits via normal shutdown flow; Spring/JLine clean up via lifecycle. |
| JVM receives a catchable shutdown signal | Shutdown hooks may run, but do not replace `finally` cleanup. |
| Process is forcibly killed, JVM crashes, or power fails | Cleanup cannot be guaranteed to run. |

Do not rely on shutdown hooks as the sole mechanism for restoring the terminal. Restore immediately after every block that alters state using `finally`; shutdown hooks are only an extra safety layer for application-owned resources.

## 11. Manually Recovering a Terminal When the Screen Is Already Broken

If a program is forcibly terminated after disabling echo or switching the terminal to raw mode, the current terminal may no longer accept commands normally.

On a POSIX terminal, if commands can still be typed, you can try:

~~~bash
stty sane
~~~

This command resets the terminal line discipline back to standard settings, usually restoring echo and line-oriented input. If the screen still has leftover colors, hidden cursor, or broken layout, you can additionally run:

~~~bash
reset
~~~

On Windows Terminal, PowerShell, or an IDE integrated terminal, the simplest option may be opening a new terminal session or using the application's reset-terminal function. Exact recovery steps depend on the terminal emulator and operating system.

This is an incident recovery measure. The application itself must still clean up state during normal execution paths so users are never forced to repair their terminal manually.

## 12. Testing Cleanup Paths

Do not only test the happy path where a command succeeds. Actively trigger exceptions and interruptions while the terminal is in a temporary state.

Required test cases:

1. Raw mode is enabled and the command finishes normally; `ECHO` and `ICANON` return to their initial values.
2. Reading input throws `IOException`; attributes are still restored.
3. Command throws a runtime exception; the shell continues accepting commands and the terminal remains usable for input.
4. Thread is interrupted during a blocking operation; cleanup runs and the interrupt flag is preserved.
5. Ctrl+C during an operation with a custom handler; the previous handler is restored after the command finishes.
6. TUI exits normally and via error; event loop, cursor, alternate screen, and mouse mode are cleaned up.
7. Invoking `quit` or closing the application context; the terminal is closed per lifecycle.
8. Run tests across the terminal emulators and operating systems supported by the application.

With JLine, run integration tests using a pseudo-terminal (PTY) to observe terminal state before and after a command finishes. Checking the `Attributes` object in unit tests is useful, yet insufficient to prove a terminal emulator actually exited the alternate screen or restored the cursor.

## 13. Workflow for Designing Safe Cleanup

1. Identify which terminal attributes or display modes the code needs to modify.
2. Save the original state before making changes.
3. Wrap the modifying operations in a short `try/finally` block.
4. Restore the exact original state inside `finally`.
5. If registering a signal handler, save and restore the previous handler.
6. If catching `InterruptedException`, clean up resources and preserve the interrupt flag.
7. Only close a `Terminal` created by your own code; let Spring manage the shared terminal.
8. Rely on the Spring Shell/JLine lifecycle when closing the REPL or application context.
9. Test errors, Ctrl+C, thread interruption, and application shutdown.

## Conclusion

Terminal restoration is part of resource management. In Spring Shell 4.x with JLine, save `Attributes` before entering raw mode, restore them with `setAttributes()` in `finally`, and restore any signal handler you replaced. Terminals managed by Spring Shell should be closed by the application context lifecycle; commands should only restore temporary state they changed themselves. For colors, cursor visibility, alternate screen, and mouse tracking, exit each corresponding mode. Cleanup in `finally` is the primary line of defense; shutdown hooks and manual reset commands only assist when a process stops outside normal control flow.

## References

- [Spring Shell – Context Close](https://docs.spring.io/spring-shell/reference/customization/contextclose.html)
- [Spring Shell 4.0.4 – Quit and Exit](https://docs.spring.io/spring-shell/reference/commands/builtin/exit.html)
- [Spring Shell API – JLineShellAutoConfiguration](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/JLineShellAutoConfiguration.html)
- [Spring Shell API – InteractiveShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InteractiveShellRunner.html)
- [JLine 3 – Terminal Attributes](https://jline.org/versions/3.x/docs/advanced/terminal-attributes/)
- [JLine 3 – Terminal and Signal Handling](https://jline.org/versions/3.x/docs/terminal/)
- [Spring Shell 4.0.4 – Release Notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4)
