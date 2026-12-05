# Interrupt Keys, Canceling Input Prompts, and Exiting the Process

When working with a CLI, users need to know how to stop a running operation, cancel a mistyped command line, exit when the program is waiting for input, and close the application when finished. These actions may look similar because they involve control keys or make the prompt disappear, but they affect very different parts of the application.

In Spring Shell, the interactive terminal is read via JLine. JLine distinguishes interrupting a line being typed from an end-of-input signal; Spring Shell also has the `quit` command and `exit` alias to ask the shell to close the application context in an orderly fashion. When a Java command is executing, pressing Ctrl+C depends on how the terminal and OS deliver signals to the process. Do not assume that every Ctrl+C press automatically cancels command logic cleanly.

This lesson distinguishes five scenarios: canceling the current input line, interrupting a running operation, ending the input stream, exiting the shell gracefully, and terminating the process at the OS level. You will learn which keys apply, what happens to commands and resources, and how to design long-running commands to stop safely.

After this lesson, you will be able to:

- Distinguish Ctrl+C while typing a command from Ctrl+C while a command is executing.
- Understand `UserInterruptException` and `EndOfFileException` in JLine.
- Use `quit` or `exit` to close a Spring Shell session in an orderly way.
- Distinguish EOF, suspend, and terminate across different terminals.
- Design long-running tasks with cooperative cancellation using interruption or cancellation tokens.
- Handle `InterruptedException` without losing interrupt status.
- Verify behavior across interactive terminals, IDEs, containers, and non-interactive mode.

> API descriptions in this lesson are based on Spring Shell 3.3.x and JLine 3. Actual control keys depend on the OS, terminal emulator, keymap, and how the application initializes the terminal.

## 1. Five actions to distinguish

| Action | Primary effect | Example |
|---|---|---|
| Cancel current input line | Clears unsubmitted input, returns to prompt | Pressing Ctrl+C while typing a command in JLine |
| Interrupt running command | Sends an interrupt signal to the process or triggers application cancellation | Ctrl+C while a command is processing |
| End input (EOF) | Signals to the program that no more input data remains | Ctrl+D in a Unix terminal on an empty input line |
| Gracefully exit the shell | Asks Spring Shell to close the application context | Typing `quit` or `exit` |
| Terminate process | The OS stops the JVM | Terminate signal or external process kill command |

A single key can mean different things depending on state. For example, Ctrl+C while JLine is reading a line typically cancels the current line; while a command is running, the terminal may send SIGINT to the process. Ctrl+D typically denotes EOF on Unix terminals, not a command to cancel an executing command.

~~~mermaid
flowchart TD
    A[User interacts with Spring Shell] --> B{What state is the app in?}
    B -->|Typing a command| C[Ctrl+C]
    C --> D[Discard input buffer / UserInterruptException]
    B -->|Command is running| E[Ctrl+C or OS signal]
    E --> F{Does app have cancellation?}
    F -->|Yes| G[Cooperative cancellation and cleanup]
    F -->|No| H[Command may continue or process gets terminated]
    B -->|Waiting for input| I[EOF or input API cancel]
    I --> J[EndOfFileException or UserInterruptException]
    B -->|Want to close shell| K[quit / exit]
    K --> L[Close Spring application context]
~~~

## 2. Ctrl+C while typing a command

In an interactive session using JLine, the user may be typing a command without having pressed Enter yet. When Ctrl+C is pressed, JLine reports the input line interruption via `UserInterruptException`. A REPL loop typically catches this exception, discards the incomplete buffer, and displays the prompt again for fresh input.

Example:

~~~text
shell:>customer update --id 42 --status
^C
shell:>
~~~

The command was never submitted to Spring Shell, so the command handler method was not called. Text typed on that line is discarded; previous commands have already executed normally.

JLine illustrates handling this in a line-reading loop:

~~~java
import org.jline.reader.EndOfFileException;
import org.jline.reader.LineReader;
import org.jline.reader.UserInterruptException;

public void readCommands(LineReader reader) {
    while (true) {
        try {
            String line = reader.readLine("shell:> ");
            process(line);
        } catch (UserInterruptException ex) {
            // Cancel current input line and keep showing the prompt.
        } catch (EndOfFileException ex) {
            // Exit the loop when input has ended.
            return;
        }
    }
}
~~~

This is a standalone JLine loop example illustrating the two exception types. A Spring Shell application already has its own loop and JLine integration; normally you do not need to create a `LineReader` or write your own REPL just to cancel an input line.

### Canceling an incomplete line differs from canceling a command

Suppose a user types `invoice delete --id 42` without pressing Enter. Ctrl+C cancels this line and the command never runs. If the user already pressed Enter and the command started deleting data, Ctrl+C cannot undo work already completed. To support undo, design transactions, pre-action confirmation, or compensating commands according to business requirements.

## 3. Ctrl+C while a command is running

Once a command has been submitted and the Java method is executing, JLine is no longer at the line-reading step to receive `UserInterruptException` as above. The terminal may send an interrupt signal to the foreground process. Behavior depends on the OS, terminal provider, and installed signal handlers.

On POSIX terminals, Ctrl+C typically generates SIGINT for the foreground process group. On Windows, JLine documentation warns that Ctrl+C may terminate the application by default if the terminal lacks an appropriate signal handler. IDE consoles, SSH, containers, and terminal emulators may also handle signals differently.

Crucial point: **Ctrl+C does not automatically turn every Java command into a safely cancellable task.** A tight computation loop, a library call that ignores interrupts, or a blocking I/O call may not stop immediately. If the signal follows default OS/JVM handling, the entire process may terminate instead of canceling only the current command.

Therefore, distinguish:

- **Signal handling:** the terminal and OS deliver an interrupt signal to the process.
- **Thread interruption:** a thread receives interrupt status in Java.
- **Cancellation:** application logic detects the cancel request, stops work, and releases resources properly.

These three mechanisms are related but not automatically wired together. To make Ctrl+C stop a running command while keeping the shell alive, the application must connect the signal or cancel action to the command's cancellation mechanism and handle cleanup.

## 4. Designing long-running commands for cooperative cancellation

A long-running command should split work into steps that check for cancellation requests. For tasks running on a separate thread, interruption or a cancellation token can be used. For tasks running directly on the command-handling thread, be extra careful because blocking the shell thread can make the prompt unresponsive.

Example of a service checking interrupt status between batches:

~~~java
import java.util.List;

public class ImportService {

    public int importRows(List<String> rows) throws InterruptedException {
        int imported = 0;

        for (String row : rows) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Requested to stop import task.");
            }

            importOne(row);
            imported++;
        }

        return imported;
    }

    private void importOne(String row) {
        // Validate, transform, and save a single record.
    }
}
~~~

`isInterrupted()` reads the interrupt status without clearing the flag. Upon detecting a cancel request, the service stops at a safe boundary and notifies the caller. If an inner operation throws `InterruptedException`, the caller must also handle that status properly.

### Do not swallow InterruptedException

A common mistake is catching `InterruptedException` and ignoring it:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException ex) {
    // Do nothing.
}
~~~

`InterruptedException` normally clears the interrupt status when thrown. If the current layer cannot propagate the exception, restore the interrupt flag:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

If the method can declare `throws InterruptedException`, propagating the exception is usually better so the caller decides how to terminate. Never keep processing as if the task succeeded normally after receiving an interrupt request.

### Canceling background tasks with Future

If a command launches work on an executor and holds a `Future`, the cancellation coordinator can call `cancel(true)` to ask for the executing thread to be interrupted:

~~~java
Future<Integer> future = executor.submit(() -> importService.importRows(rows));

// At the application's cancellation control point:
future.cancel(true);
~~~

`cancel(true)` only requests interrupting the running thread. The task still needs to cooperate by checking interruption or calling interruptible APIs. It neither guarantees rollback of committed writes nor safely forces code that ignores interruption to stop.

This example only illustrates the Java mechanism. Spring Shell does not automatically wire Ctrl+C to your application's `Future.cancel(true)`. To support canceling from the terminal, build and test the cancellation signal path explicitly while ensuring terminals and signal handlers managed by Spring Shell/JLine are not arbitrarily overwritten.

## 5. Canceling when a command is waiting for input

A command may prompt for additional information after starting, such as asking the user to confirm or enter an OTP code. Here you must distinguish canceling the answer being typed from signaling end of input.

With JLine `LineReader`, the two situations are represented by:

| Exception | Meaning |
|---|---|
| `UserInterruptException` | User pressed Ctrl+C while JLine was reading a line |
| `EndOfFileException` | Input ended; on Unix terminals usually via Ctrl+D |

Example handling input with JLine:

~~~java
String confirmation;
try {
    confirmation = reader.readLine("Confirm deployment (yes/no): ");
} catch (UserInterruptException ex) {
    return "Confirmation step canceled.";
} catch (EndOfFileException ex) {
    return "Input ended; deployment will not proceed.";
}
~~~

The example above is for code that owns a `LineReader`. In Spring Shell, use the interactive mechanisms supported by the application and running version; do not read `System.in` directly or create a second terminal if the framework already manages the input stream.

If a command is waiting for input from a pipe or file, Ctrl+D may be seen as EOF rather than a cancel signal. If a command is waiting on a network call or database query, Ctrl+C in the terminal does not necessarily stop that call immediately. Configure explicit timeouts and cancellation for external resources.

## 6. Ctrl+D, EOF, and Ctrl+Z

EOF (end of file) indicates that the input stream has no more data. It does not mean canceling a running command.

### Ctrl+D on Unix-like terminals

In a POSIX terminal in canonical mode, Ctrl+D is usually the VEOF character. When the input line is empty, it causes the read operation to see EOF. In JLine, EOF is represented by `EndOfFileException`; a REPL loop normally terminates upon receiving this exception.

If typing a line that already has content, VEOF behavior can differ from an empty buffer because the terminal line discipline processes already-typed bytes. Do not use Ctrl+D to clear an incomplete command line; use the appropriate line-cancel key.

### Ctrl+Z on POSIX

In many POSIX terminals, Ctrl+Z is the VSUSP character and sends SIGTSTP, suspending the foreground process. This is suspend, not exiting the shell. Users can usually bring the process back to the foreground with `fg` in the OS shell.

Do not use Ctrl+Z as a way to exit a Spring Shell application. A suspended process still exists and holds resources.

### Windows and other terminals

Windows Console, Windows Terminal, PowerShell, Git Bash, WSL, and IDE terminals may map control keys differently. JLine can use native terminal providers to read control characters; Ctrl+C on Windows can terminate the application by default if no signal handler is installed. Ctrl+Z also does not carry the same suspend semantics as POSIX terminals.

When you need to accept EOF on Windows, check the documentation of the terminal/console in use and test with a small app before adopting it in operational procedures. Do not assume Ctrl+D or Ctrl+Z behaves identically across all environments.

## 7. Exiting Spring Shell with quit or exit

Spring Shell provides the built-in `quit` command and `exit` alias. This command asks the shell to exit and close the Spring application context in an orderly fashion:

~~~text
shell:>quit
~~~

Or:

~~~text
shell:>exit
~~~

Closing the application context lets beans execute lifecycle callbacks such as `@PreDestroy`, `DisposableBean`, or registered resource-closing hooks. JLine history can also save command history when the shell terminates depending on configuration.

This is the recommended normal exit path in an interactive session. It differs from killing the JVM externally or calling `Runtime.getRuntime().halt(...)`, which can skip most of the shutdown sequence.

### Do not call System.exit() in business commands

Avoid using `System.exit(0)` inside normal commands just to exit the shell. That call terminates the JVM and affects the entire application, preventing other commands from continuing. It also makes testing commands difficult.

When the user needs to exit the shell, use built-in `quit` or `exit`. When the application needs to ask the shell to close programmatically, use the shutdown/exit mechanism provided by your Spring Shell version instead of terminating the JVM directly.

## 8. Are exiting the shell and terminating the process the same thing?

In a standard Spring Boot application, Spring Shell runs inside the same JVM. When `quit` or `exit` closes the application context, Spring Boot and runners finish the application lifecycle. If the application still has non-daemon threads or unclosed custom resources, the JVM may stay alive after the shell stops.

| Scenario | Outcome |
|---|---|
| `quit` / `exit` in interactive shell | Requests closing the shell and application context |
| Non-interactive command finishes | Runner returns result; application exits per startup lifecycle |
| Ctrl+C with signal handler performing graceful shutdown | Application gets a chance to run shutdown hooks and close context |
| Ctrl+C under default terminate behavior | JVM may initiate shutdown or be terminated depending on environment |
| Forcefully killing the process | May skip application cleanup callbacks |
| Non-daemon threads still running after context closes | JVM may not exit yet |

If a command creates an `ExecutorService`, custom threads, sockets, or watchers, close them when the task completes or on context shutdown. Use bean lifecycle methods, `@PreDestroy`, or try-with-resources for resource management.

## 9. Interactive and non-interactive modes

In interactive mode, Spring Shell maintains a REPL session so users can enter multiple commands and exit with `quit` or `exit`. JLine control keys only apply while the application is reading interactive input from a supported terminal.

In non-interactive mode, the application typically receives a command from launch arguments or an input source, executes it, and exits via the runner. Built-in `quit` does not have the same role because there is no waiting REPL to exit. Exit codes are typically important in this mode because scripts or the OS need to know whether the command succeeded or failed.

Example:

~~~powershell
java -jar app.jar customer list --status ACTIVE
~~~

The command above runs one command and exits the process via the runner. You cannot press Up or type `exit` after the command finishes because the shell is no longer in an interactive state.

In Spring Shell 3.3, the `spring.shell.interactive.enabled` property controls interactive mode. When designing commands, determine whether a command fits both modes or only interactive mode; the legacy `@ShellMethod` annotation has an `interactionMode` attribute to describe availability conditions.

## 10. Handling resources on cancellation or exit

When a command is canceled, the application must determine which resources must be released and what data may already have been written:

- Use try-with-resources for streams, readers, writers, and file handles opened by the command.
- Close transactions or roll back when business rules allow and the transaction is not yet committed.
- Do not delete already-committed data solely because the user pressed Ctrl+C afterward.
- Cancel network requests or database queries using the corresponding cancellation/timeout APIs.
- Shut down application-owned executors and threads when the context shuts down.
- Record incomplete task state if resume or retry is required.
- Do not close the terminal or shared `System.in`/`System.out` owned by the framework.

Example:

~~~java
public void copyFile(Path source, Path target) throws IOException {
    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        input.transferTo(output);
    }
}
~~~

Try-with-resources guarantees streams are closed when the method returns normally or throws an exception. However, it does not automatically delete a partially written target file. If leaving partial files behind is unacceptable, write to a temporary file and atomically rename it upon completion, cleaning up the temporary file on cancellation.

## 11. Common issues and resolutions

| Symptom | Possible cause | Resolution |
|---|---|---|
| Ctrl+C while typing discards the line | JLine detected a user interrupt | This is input buffer cancellation behavior; retype the command if needed |
| Ctrl+C while a command runs shuts down the whole app | Terminal sent SIGINT to the process with no custom handler | Check terminal provider, signal handling, and cancellation design |
| Ctrl+C does not stop a Java loop | Code does not check interruption or is inside an uninterruptible API | Add cancellation checks, timeouts, or interruptible APIs |
| Caught InterruptedException yet task keeps running | Code swallowed the exception and lost interrupt status | Propagate the exception or restore the flag with `Thread.currentThread().interrupt()` |
| Ctrl+D does not exit the shell | Terminal does not map the key to EOF or input is not interactive | Check terminal, JLine, and active input type |
| Ctrl+Z freezes the application | On POSIX, the process is suspended instead of exiting | Use `fg` to resume or `quit` to exit the shell |
| `exit` has no effect after a single-run command | Application ran non-interactively with no REPL | Let the runner exit or handle the command's exit code |
| Shell exited yet JVM keeps running | Non-daemon threads or unclosed custom resources remain | Manage executors, watchers, and bean lifecycles |
| Partial data written on cancellation | Task wrote part of the output before receiving stop request | Use transactions, temporary files, checkpoints, or resume logic |
| IDE handles Ctrl+C differently from terminal | IDE console has its own signal rules | Test on target terminals and do not generalize from a single environment |

## 12. Checklist for designing interrupt and exit behavior

- Clarify whether Ctrl+C is meant to cancel an input line or interrupt a running command.
- Distinguish `UserInterruptException` from `EndOfFileException`.
- Do not treat EOF as task cancellation.
- Provide `quit` or `exit` for users to exit the interactive shell gracefully.
- Do not call `System.exit()` from business commands.
- Design long-running tasks with cancellation checkpoints.
- Never swallow `InterruptedException`; propagate it or restore the interrupt flag.
- Configure timeouts and cancellation for I/O, database, and HTTP requests.
- Clean up resources and handle partial data on cancellation.
- Test behavior on Windows, POSIX, IDEs, SSH, and containers with/without TTY.
- Distinguish the interactive runner from the non-interactive runner and exit codes.

## 13. Hands-on exercise

Create a `data import --file <path>` command capable of processing a large file:

1. Start typing the command and mistype an option before pressing Enter; press Ctrl+C to confirm only the input buffer is discarded.
2. Run the command again and have the service process in batches of 100 records.
3. Add a `Thread.currentThread().isInterrupted()` check between batches and stop cleanly when a cancellation request arrives.
4. Write a task running on an `ExecutorService`, hold its `Future`, and try calling `cancel(true)` from a separate control mechanism.
5. Catch `InterruptedException` in one layer and confirm the interrupt flag is restored if that layer does not propagate the exception.
6. Test Ctrl+D at the prompt on a Unix terminal or an EOF-capable terminal; compare with Ctrl+C.
7. Use `quit` and `exit`, then verify a bean's `@PreDestroy` callback is invoked.
8. Run the same application in non-interactive mode and explain why there is no prompt to enter `quit`.
9. Test in Windows and POSIX terminals if available; record differences between Ctrl+C, Ctrl+D, and Ctrl+Z.
10. If the task writes a file, add a temporary file and rename it to the target file only upon completion to avoid leaving partial output.

When finished, describe which mechanism cancels the input line, which requests stopping a command, and which closes the entire application.

## References

- [Spring Shell 3.3 – Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): interactive and non-interactive modes, shell runners, and the scope of the `exit` command.
- [Spring Shell 3.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): built-in `quit` and `exit` commands.
- [Spring Shell 3.3 – Quit API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/commands/Quit.html): shell exit command.
- [JLine 3 – Line Reader](https://jline.org/versions/3.x/docs/line-reader/): `UserInterruptException`, `EndOfFileException`, and input reading loop.
- [JLine 3 – Terminal](https://jline.org/versions/3.x/docs/terminal/): terminal signals, handlers, and control characters.
- [JLine 3 – Terminal Attributes](https://jline.org/versions/3.x/docs/advanced/terminal-attributes/): `VINTR`, `VEOF`, `VSUSP`, and control characters.
- [JLine 3 – Troubleshooting](https://jline.org/versions/3.x/docs/troubleshooting/): differences in Ctrl+C handling on Windows and terminal issues.
- [Java SE 21 – Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): interrupt flag, `isInterrupted()`, and `InterruptedException`.
- [Java SE 21 – Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): canceling tasks with `cancel(boolean)`.
