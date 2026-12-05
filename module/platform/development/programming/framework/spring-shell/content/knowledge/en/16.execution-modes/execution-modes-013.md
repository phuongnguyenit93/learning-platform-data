# Distinguishing a Finished Command with a Running App from a Stopped Process

A Spring Shell command can finish and return a result while the application continues running. This is normal when the shell is in interactive mode: the command method finishes, yet the REPL waits for the user to enter the next command. In non-interactive mode, the command finishes and the runner may return control to Spring Boot, yet the JVM process can stay alive if non-daemon threads or background resources keep the application running.

This lesson belongs to the **Execution Modes** chapter. It distinguishes the lifecycles of a command, the shell runner, the Spring `ApplicationContext`, and the JVM process; explains `quit`/`exit`, configuring `spring.shell.context.close`, managing background threads, and diagnosing an application that does not exit on its own.

After this lesson, you will be able to:

- Distinguish command completion, shell completion, context shutdown, and JVM termination.
- Explain why a command returns a result yet the prompt remains or the process keeps running.
- Use `quit`/`exit` properly with an interactive shell.
- Configure closing the `ApplicationContext` after the shell finishes.
- Identify schedulers, executors, and non-daemon threads that can keep the JVM alive.
- Manage Spring resource lifecycles and verify process exit.
- Distinguish a command's `ExitStatus` from the operating system process exit code.

## Four milestones in the execution lifecycle

When investigating a CLI application that has not stopped, determine precisely which milestone it has reached. There are four distinct milestones:

| Milestone | Meaning | Observable sign |
| --- | --- | --- |
| Command completed | The command-handling method returned or threw a handled exception. | Command output appears on the terminal. |
| Shell completed | The REPL terminated or the non-interactive runner finished processing input. | The prompt stops accepting commands; the runner has returned. |
| ApplicationContext closed | Spring closes beans and releases resources per lifecycle. | `@PreDestroy`, `DisposableBean.destroy()`, or destroy methods are invoked. |
| JVM terminated | The Java process exits and returns an exit code to the OS. | PID disappears; the terminal regains control. |

These milestones are related but not identical. For example, a command finishing in the REPL does not complete the shell. Likewise, closing `ApplicationContext` cannot automatically stop a non-daemon thread created manually outside Spring's management.

```mermaid
flowchart TD
    A[Command starts] --> B[Command method returns result]
    B --> C{Is shell interactive?}
    C -->|Yes| D[REPL waits for next command]
    D --> A
    C -->|No| E[NonInteractive runner completes]
    E --> F{spring.shell.context.close=true?}
    F -->|Yes| G[Close ApplicationContext]
    F -->|No| H{Any non-daemon threads left?}
    H -->|No| I[JVM shutdown; shutdown hook closes context]
    H -->|Yes| J[Process keeps running]
    G --> K{Any threads outside Spring lifecycle?}
    K -->|No| I
    K -->|Yes| J
    J --> L[Stop remaining threads or resources]
    L --> H
```

## Command finishes while the REPL keeps running

In interactive mode, the shell is designed to execute multiple commands within the same process. When a command method returns, Spring Shell displays the output and returns to the prompt. This is neither an error nor a sign that the application has hung.

Example:

```text
shell:>report list
Found 12 reports

shell:>report status
System is active

shell:>
```

Both commands have finished, yet the REPL remains active to accept the next command. To leave the interactive shell, use the built-in `quit` command or its alias `exit`:

```text
shell:>quit
```

In Spring Shell 4.0.4, `quit`/`exit` terminates the interactive shell loop. The documentation for this version instructs using `spring.shell.context.close=true` if you want to explicitly close the Spring application context after shell execution finishes. In the Spring Shell 3.3.4 documentation, `quit` is described as requesting the shell to exit and gracefully close the application context. Check the documentation for your exact version when relying on specific shutdown behavior.

## Command finishes while the process stays running in non-interactive mode

In non-interactive mode, `NonInteractiveShellRunner` runs the command or script and returns. When the runner finishes, Spring Boot continues completing any other `ApplicationRunner` beans. If no non-daemon threads keep the JVM alive, the process can exit and Spring Boot's shutdown hook closes the application context.

However, the JVM keeps running if non-daemon threads remain, such as:

- A scheduler enabled via `@EnableScheduling`.
- An `ExecutorService` with worker threads still waiting or processing tasks.
- A thread created directly with `new Thread(...)` that has not stopped.
- A background server, listener, or client running an event loop.
- A library spawning its own threads that the application has not closed.

Spring Shell documentation explicitly notes that `@EnableScheduling` and non-terminating threads can keep an application alive after the runner finishes. Therefore, when a command prints its result yet the process does not return the shell prompt, inspect threads and bean lifecycles rather than checking only the command method.

### Example of a scheduler keeping the process alive

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Configuration
@EnableScheduling
class SchedulingConfiguration {
}

@Component
class BackgroundJobs {

    @Scheduled(fixedDelay = 60_000)
    public void refreshCache() {
        // Refresh cache periodically.
    }
}
```

Suppose the application runs a `report export` command in non-interactive mode. The command finishes after writing the file, yet the scheduler is still configured to run periodically. If the application context remains open, the scheduler keeps running and the JVM does not exit.

If the application is only designed to run a single command and stop, evaluate whether the scheduler is needed in that profile. You can separate configurations using Spring profiles or disable background tasks in the one-shot profile.

## Closing ApplicationContext after the shell finishes

Spring Shell provides the `spring.shell.context.close` property. When enabled, Spring Shell registers a listener for `ApplicationReadyEvent` and requests closing the application context after the shell completes its execution logic.

Add to `application.yml`:

```yaml
spring:
  shell:
    context:
      close: true
```

This property is disabled by default. It is useful when an application runs non-interactive commands or scripts and needs managed beans closed after the shell completes. When the context closes, Spring runs lifecycle shutdown for managed beans, such as calling `@PreDestroy`, `DisposableBean.destroy()`, or configured destroy methods.

With Spring Shell 4.x, to actually run a command from process arguments and finish the shell, ensure interactive mode is disabled:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    context:
      close: true
```

Or pass system properties at launch:

```bash
java \
  -Dspring.shell.interactive.enabled=false \
  -Dspring.shell.context.close=true \
  -jar target/report-cli.jar report export --format csv
```

In Spring Shell 4.x, interactive mode is enabled by default even when command arguments are present. If you forget to disable interactive mode, the runner may open a REPL and wait for the next command; in that case the shell has not finished for the context-close listener to take effect.

`spring.shell.context.close=true` asks Spring to close the context after the shell completes. It is not a command that forces the JVM to stop regardless of thread state. If unmanaged non-daemon threads exist or do not stop when the context closes, the process can still remain alive.

## Managing resources with the Spring bean lifecycle

When a bean creates an executor, client, or background resource, bind cleanup to the bean lifecycle. That way, when the application context closes, Spring can invoke the cleanup operation.

Example managing an `ExecutorService`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class WorkerConfiguration {

    @Bean(destroyMethod = "shutdown")
    ExecutorService workerExecutor() {
        return Executors.newFixedThreadPool(2);
    }
}
```

When the context closes, Spring calls `shutdown()` on the executor. This stops accepting new tasks and allows running tasks to finish. If a task blocks indefinitely, the executor still might not terminate; the application must design timeouts, task cancellation, or an appropriate shutdown procedure.

For resources requiring more complex closing logic, use `@PreDestroy`:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
class PollingWorker {

    private volatile boolean running = true;

    void runLoop() {
        while (running) {
            // Perform background work and check stop flag.
        }
    }

    @PreDestroy
    void stop() {
        running = false;
    }
}
```

This snippet illustrates stopping a worker via a state flag. In real applications, the loop needs a bounded wait or interruption mechanism so it does not get stuck during shutdown. If threads are created manually, the bean must retain references to the threads and `join()` or interrupt them under a timeout-bounded procedure.

## Context closes yet the JVM has not stopped

Closing the Spring context releases Spring-managed beans. However, the JVM only exits naturally when no non-daemon threads remain running. A thread created directly by the application and unregistered with the bean lifecycle can keep the process alive after the context closes.

Example to avoid:

```java
new Thread(() -> {
    while (true) {
        // Infinite loop with no stop signal.
    }
}).start();
```

The thread above is non-daemon by default and has no termination condition. Even when the Spring context closes, the thread continues running. Manage threads with `ExecutorService`, keep references, provide a stop signal, and tie shutdown to bean lifecycle.

Do not convert background threads into daemon threads merely to hide shutdown bugs. Daemon threads do not keep the JVM alive, but they can be terminated abruptly when the JVM exits without completing work or releasing resources properly.

## `quit`, `exit`, context close, and JVM exit

These actions have different meanings:

| Action | Effect | Guarantees JVM termination? |
| --- | --- | --- |
| Command method returns | Finishes the current command invocation. | No. |
| `quit` or `exit` in REPL | Ends the interactive shell loop. | Not an independent guarantee of JVM termination. |
| `spring.shell.context.close=true` | Requests Spring to close the context after shell completion. | No if non-daemon threads remain outside the lifecycle. |
| `ApplicationContext.close()` | Closes beans and resources managed by the context. | No if other threads or resources hold the JVM. |
| Natural JVM exit | Occurs when no active non-daemon threads remain. | Yes; the process stops and the OS reclaims it. |
| `System.exit(code)` | Requests the JVM to initiate shutdown with the specified exit code. | Yes, after shutdown hooks complete; this is drastic and requires caution. |

In Spring Shell 4.0.4, the `quit` documentation states that this command terminates the interactive loop and recommends `spring.shell.context.close=true` to close the application context after shell execution completes. In Spring Shell 3.3.4, the docs describe `quit`/`exit` as requesting the shell to exit and gracefully close the context. This is a version-specific documentation difference to keep in mind when upgrading.

Avoid calling `System.exit()` inside normal commands. Doing so terminates the entire JVM, affects all running tasks and components, and can bypass designed shutdown handling. When setting a process exit code for a one-shot CLI, configure the bootstrap/runner flow to translate execution results into an exit code at the entry point.

## Command ExitStatus and process exit code

Spring Shell has `ExitStatus` to describe a command result or mapped error. However, command status is not identical to the JVM process exit code. For instance, `ExitStatusExceptionMapper` can convert an exception into an `ExitStatus` with its own code, yet configuring the mapper alone does not configure the process exit code.

This matters for CI/CD:

- A command can report an error in its output while the process keeps running if the shell is in REPL mode.
- A non-interactive command can return a failing `ExitStatus`, yet the entry point needs a mechanism to translate that outcome into a process exit code readable by pipelines.
- A process can exit with code `0` even when business execution failed if the application does not map errors properly.

Test output, command status, and process exit code separately. Never treat the terminal returning a prompt as sole proof of command success or failure.

## Diagnostic workflow when the application does not stop on its own

When a command has printed its output yet the process persists, check in order:

1. **Verify mode:** in Spring Shell 4.x, verify `spring.shell.interactive.enabled=false` if one-shot execution is intended. If a prompt still appears, the shell has not finished.
2. **Verify runner returned:** inspect logs after the command completes and check whether any `ShellRunner` or other runner is still waiting for input.
3. **Check context:** confirm `spring.shell.context.close=true` if the application must close the context immediately after shell execution.
4. **Check background beans:** look for `@EnableScheduling`, `@Scheduled`, executors, listeners, clients, or servers started with the context.
5. **Check lifecycle:** verify beans have appropriate `@PreDestroy`, `destroyMethod`, or `close()` methods.
6. **Capture a thread dump:** use `jcmd <pid> Thread.print` or `jstack <pid>` to see which threads are alive and where they are waiting.
7. **Check manually spawned threads:** look for `new Thread`, unmanaged executors, or background libraries lacking shutdown calls.
8. **Check process exit code:** once the process actually exits, read the exit code from the shell or pipeline.

On Linux/macOS, you can inspect the process with:

```bash
ps -ef | grep report-cli
jcmd <pid> Thread.print
```

On Windows PowerShell:

```powershell
Get-Process java
jcmd <pid> Thread.print
```

Replace `<pid>` with the actual process ID. Thread dumps help distinguish whether the shell is waiting for input, a scheduler is running, an executor is waiting for tasks, or an application-created thread has not stopped.

## Example one-shot lifecycle test

An integration test should verify both command behavior and resource cleanup. You can inject a lifecycle-tracking bean and verify its shutdown callback ran when the context closed.

```java
import jakarta.annotation.PreDestroy;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.stereotype.Component;

@Component
class ShutdownProbe {

    private final AtomicBoolean closed = new AtomicBoolean();

    @PreDestroy
    void close() {
        closed.set(true);
    }

    boolean isClosed() {
        return closed.get();
    }
}
```

The test can close the application context and assert `isClosed()` returns `true`. For a process integration test, launch the child application with a timeout, wait for the process to exit, and check the exit code. If a timeout occurs, capture a thread dump of the child process before failing the test to pinpoint the cause.

## Common issues

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Command returns output yet prompt still appears | Application is running in REPL mode. | Use `quit`/`exit` to leave the interactive shell. |
| One-shot command finishes yet JVM stays alive | Non-daemon threads or background tasks remain. | Capture a thread dump and manage thread lifecycles. |
| Context does not close after shell execution | `spring.shell.context.close` is not enabled or runner has not finished. | Check mode and set `spring.shell.context.close=true` when appropriate. |
| Context closed yet process stays alive | Threads outside Spring lifecycle are still running. | Manage and stop manual threads/executors. |
| Scheduler keeps application running | `@EnableScheduling` or scheduler beans remain active. | Disable scheduling in the one-shot profile or close the context properly. |
| `quit` has no effect in one-shot mode | `quit` is meant to exit the interactive shell loop. | Let the non-interactive runner complete and configure context lifecycle appropriately. |
| CI receives success exit code even though command failed | Command `ExitStatus` was not mapped to the process exit code. | Configure exit code mapping at the runner/entry point and test with a real process. |
| Shutdown hangs | Tasks are blocking or destroy methods fail to stop workers. | Use timeouts, interrupts, and bounded shutdown procedures. |

## Pre-release CLI checklist

- [ ] Determined whether commands run in REPL or one-shot mode.
- [ ] Distinguished command completion from shell completion.
- [ ] Verified how the shell exits via `quit`/`exit` for the target version.
- [ ] Decided whether to enable `spring.shell.context.close=true`.
- [ ] Schedulers, executors, and listeners have explicit shutdown lifecycles.
- [ ] No manually created non-daemon threads are left unmanaged.
- [ ] Background beans have appropriate `@PreDestroy` or destroy methods.
- [ ] Verified context close and JVM process termination separately.
- [ ] Process exit code reflects one-shot command outcomes as required by CI/CD.
- [ ] Configured timeouts and thread dumps when testing hung processes.

## Key takeaways

A finished command only means that a single command invocation has completed. In a REPL, the shell continues waiting for commands; in one-shot mode, the runner may return while the JVM keeps running if non-daemon threads remain. Spring Shell provides `spring.shell.context.close=true` to request closing the application context after the shell finishes, but context shutdown and JVM termination remain two distinct steps. Manage schedulers, executors, and threads within Spring's lifecycle, and verify the process exit code separately from the command's `ExitStatus`.

## References

- [Spring Shell 4.0.4 — Context Close](https://docs.spring.io/spring-shell/reference/customization/contextclose.html): why the runner finishes while the JVM can stay alive and configuring `spring.shell.context.close`.
- [Spring Shell 4.0.4 — Exit](https://docs.spring.io/spring-shell/reference/commands/builtin/exit.html): `quit`/`exit` behavior in interactive shells and context closing.
- [Spring Shell 4.0.4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html): interactive and non-interactive runners.
- [Spring Shell 4.0.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html): distinguishing command `ExitStatus` from JVM process exit codes.
- [Spring Shell 3.3.4 — Context Close](https://docs.spring.io/spring-shell/reference/3.3/customization/contextclose.html): mechanism for closing context after shell execution and default state.
- [Spring Shell 3.3.4 — Exit](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/exit.html): description of `quit`/`exit` in the 3.3.x line.
