# Session Termination, EOF, and Closing ApplicationContext

A Spring Shell application can stop in several ways: the user types `quit`, the terminal signals end-of-input (EOF), the runner is requested to stop, or the Spring `ApplicationContext` is closed. These events are related, but they are not synonymous.

Properly distinguishing each layer helps the application release connections, files, the terminal, and other resources in a controlled manner. In particular, the shell loop terminating does not necessarily mean the JVM process has exited; background threads can still keep the application alive.

This lesson uses the Spring Shell 4.x runner model and configuration, with examples following the 4.0.4 documentation.

## 1. Four concepts to distinguish

| Concept | Meaning | Example |
|---|---|---|
| Shell loop ends | The runner stops reading and executing commands | User types `quit`, or the input provider returns EOF |
| Runner stops | The execution loop driven by `ShellRunner` receives a stop request | Calling `InteractiveShellRunner.stop()` |
| ApplicationContext closes | Spring stops managing beans, publishes close events, and runs destruction callbacks | `quit`, `spring.shell.context.close=true`, or Spring Boot's shutdown hook |
| JVM/process terminates | The Java process exits; the OS reclaims process resources | No non-daemon threads remain or the application exits explicitly |

You can visualize the relationship as follows:

```text
User types quit / input provider hits EOF
                    |
                    v
             Shell loop ends
                    |
                    v
         Shell execution completes
                    |
          +---------+----------+
          |                    |
          v                    v
 Context requested to       Other non-daemon
 close (if configured)      threads left in JVM?
          |                    |
          v                    v
  destruction callbacks     process stays alive
          |                 or exits once threads finish
          v                    |
          +---------+----------+
                    v
              Process exits
```

The diagram shows common milestones in a Spring Boot application. An application with customized runners, lifecycle, or threads may have a different termination flow; check your project's actual configuration.

## 2. Ending a session with `quit` or `exit`

Spring Shell provides the built-in `quit` command; `exit` is an alias for this command. In an interactive shell, the user can type:

```text
shell:>quit
```

Or:

```text
shell:>exit
```

According to the Spring Shell documentation, `quit` requests the shell to exit and gracefully close the Spring application context. When the context closes, Spring executes bean destruction so resource-managing components have a chance to clean up.

If the application uses JLine without customizing history, the `History` bean may persist command history to disk for the next launch. This is part of JLine configuration's lifecycle behavior; do not assume every application enables history or writes to the same location.

`quit` is an explicit exit path for interactive users. In non-interactive mode, the application typically executes a command or script and finishes the runner; an interactive exit command does not carry the same meaning in that mode.

## 3. What is EOF?

EOF stands for *End Of File* or *end of input*. It informs the program that the current input source has no more data to read. EOF is neither a command string nor a blank line.

In Spring Shell 4, `InputProvider.readInput()` returns `null` when end of input is reached. The API explicitly specifies that `null` indicates end of input. The interactive shell loop treats this signal as a request to terminate the shell.

There are three distinct cases:

| Scenario | Data/meaning | Result |
|---|---|---|
| User presses Enter on an empty line | An empty input line | Not EOF; the shell continues the session |
| User enters `quit` | A valid command | Built-in command asks the shell to exit and close the context |
| Input provider returns `null` | No more input data | The shell loop stops due to EOF |

Do not treat an empty string as EOF. If implementing a custom `InputProvider`, return `null` only when the input source truly ends; do not return `null` for blank or whitespace-only lines.

## 4. EOF in an interactive terminal

The key combination that sends EOF depends on the terminal, operating system, and how input is connected. On many Unix-like terminals, `Ctrl+D` at the start of a line sends EOF. On the Windows console, the common combination is `Ctrl+Z` followed by Enter. Some IDE terminals, embedded terminals, or remote environments may behave differently.

The key point is that Spring Shell receives the result from the input provider. When the provider signals end of input with `null`, the runner exits the command-reading loop. Spring Shell does not need a command literally named `EOF`.

Pressing the EOF combination when a line already has content can depend on the line editor and terminal. Test on an empty line in the target terminal and confirm the behavior of JLine or the system console your application uses.

### EOF is not the same as Ctrl+C

`Ctrl+C` typically sends an interrupt signal to the process or foreground terminal process group. It is not the `InputProvider.readInput() == null` contract. How the JVM, terminal, and application handle interrupts depends on the environment and signal handlers.

For normal termination, prefer `quit` or send EOF in the way supported by the terminal. Do not rely on `Ctrl+C` as a substitute for a designed cleanup procedure.

## 5. EOF from a pipe, file, or custom input provider

EOF does not occur only when a user presses keys. An input provider can read from a file, pipe, socket, or another data source. When the source has no more data, the provider returns `null` and the shell loop ends.

In Spring Shell 4, `InputProvider.readInput()` returns a `String` and may throw an exception. An implementation reading lines from a `BufferedReader` can directly return the result of `readLine()`:

```java
import java.io.BufferedReader;
import java.io.IOException;

import org.springframework.shell.core.InputProvider;

class ReaderInputProvider implements InputProvider {

    private final BufferedReader reader;

    ReaderInputProvider(BufferedReader reader) {
        this.reader = reader;
    }

    @Override
    public String readInput() throws IOException {
        // readLine() returns null when the source has no more data.
        return reader.readLine();
    }
}
```

The example above illustrates the EOF contract. In a real application, decide clearly who owns and closes the `BufferedReader`; do not close a stream managed by another component.

With a file input source, once the file is read completely, the provider must signal EOF so the runner stops. With long-lived sources such as sockets or persistent streams, closing the connection and signaling EOF must follow that source's protocol.

## 6. EOF ends the shell loop, not everything about the JVM

When the input provider returns `null`, the shell loop ends. However, whether the JVM exits immediately still depends on the application lifecycle.

In a Spring Boot application, Spring Shell runs command logic through an `ApplicationRunner` bean. When the runner finishes, the JVM can exit if no non-daemon threads keep the process alive. During JVM shutdown, Spring Boot's shutdown hook closes the application context.

If the application has background threads, schedulers, executors, or other components keeping non-daemon threads active, the process may remain alive after the shell loop terminates. In that situation, the user no longer sees a prompt, yet the application has not stopped.

Examples of sources that can keep an application alive:

- `@EnableScheduling` with an active scheduler thread.
- An `ExecutorService` that has not been shut down.
- Background threads created by connection libraries or periodic tasks.
- Another server or listener started in the same application context.

Identify which threads should remain after the shell exits. If the application is strictly a one-shot CLI, executors and connections need an explicit lifecycle so they do not keep the JVM alive unintentionally.

## 7. Configuring `spring.shell.context.close`

Spring Shell provides the property:

```yaml
spring:
  shell:
    context:
      close: true
```

The `spring.shell.context.close` property defaults to `false`. When enabled, Spring Shell registers a listener for `ApplicationReadyEvent` and requests closing the `ApplicationContext` after the shell completes its execution logic.

This setting is useful when the runner finishes yet background threads or other beans might keep the JVM running. Closing the context initiates the shutdown process for beans managed by that context.

Example `application.yml` for a CLI that runs a task and exits:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    context:
      close: true
```

In this example:

- `interactive.enabled: false` selects `NonInteractiveShellRunner`.
- The runner executes the command passed at startup.
- Once shell execution finishes, `context.close: true` asks Spring to close the application context.

Do not enable this property mechanically for applications intentionally meant to keep running after the shell exits, such as a CLI app that also hosts a server or listener. Closing the context destroys the beans and resources belonging to that context.

## 8. What does closing ApplicationContext mean?

`ApplicationContext` is the container managing beans, dependencies, and the lifecycle of a Spring application. When the context closes, Spring publishes a close event and invokes registered destruction callbacks for singleton beans.

Common cleanup mechanisms:

- `@PreDestroy` on a method to run when the bean is destroyed.
- `DisposableBean.destroy()` if the bean implements that interface.
- `destroyMethod` on `@Bean` to specify a resource-closing method.
- Destruction callbacks registered by the framework or libraries when creating the bean.

Example:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
class ConnectionManager {

    private RemoteConnection connection;

    @PreDestroy
    void closeConnection() {
        if (connection != null) {
            connection.close();
            connection = null;
        }
    }
}
```

`RemoteConnection` is an illustrative type for an application connection resource. In real code, use the corresponding close API and handle exceptions according to the library's contract.

If the resource is created by a `@Bean`, you can specify a destroy method:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ClientConfiguration {

    @Bean(destroyMethod = "close")
    RemoteClient remoteClient() {
        return new RemoteClient();
    }
}
```

Spring invokes destruction callbacks when the context managing the bean closes. Let the container own the resource lifecycle; avoid closing the same resource in multiple places without clear ownership rules.

## 9. Stopping the runner is not the same as closing the context

`InteractiveShellRunner` has a `stop()` method to signal the runner to stop and wait briefly for the runner thread to finish. The API also provides a mechanism to wake up a blocked `InputProvider.readInput()` call.

This is a runner control operation. Calling `stop()` by itself is not a command to close `ApplicationContext`. If an application manages the runner in a custom way, design the sequence for stopping the runner, closing the input provider, and closing the context separately.

Normally, Spring Boot applications let `springShellApplicationRunner` coordinate the runner and use built-in `quit` for user-initiated exits. Only customize `stop()` when the application genuinely needs to control the runner from another component.

## 10. Shutdown sequence should be explicitly designed

A CLI application can own many kinds of resources: network connections, files, executors, the terminal, temporary directories, and in-memory state. At exit, clearly define who is responsible for closing each resource.

A common sequence:

1. Stop accepting new commands or request the runner to terminate.
2. Stop accepting new work from background components.
3. Wait for in-flight tasks to finish within a timeout.
4. Close connections, streams, executors, and bean-managed resources.
5. Let Spring close `ApplicationContext` and run destruction callbacks.
6. Verify the process exits and returns the appropriate exit code.

Not every application needs to hand-code all these steps. For a simple CLI, `quit` and Spring Boot's default lifecycle are usually enough. For applications with background threads or long-lived resources, configure explicit shutdown and test it.

## 11. Avoid bypassing the lifecycle to terminate the process

Do not call `Runtime.getRuntime().halt(...)` in normal commands. `halt` stops the JVM immediately and skips shutdown hooks, so Spring may not get a chance to run cleanup.

Avoid calling `System.exit(...)` from command methods as a substitute for `quit`. `System.exit` initiates the JVM shutdown sequence, but burying exit calls deep inside business logic makes commands hard to test and reuse. Let the runner and application lifecycle coordinate termination; if an exit code is needed, use Spring Boot's exit code mechanism and test at the process level.

Do not close `ApplicationContext` directly from a regular command if that command only needs to ask the shell to exit. Use `quit` for interactive shells or configure the appropriate lifecycle for non-interactive execution.

## 12. Command history and terminal resources

If the application uses JLine, the terminal and history have their own lifecycle. Spring Shell auto-configuration can register related beans to release the terminal when the context closes. Do not create a second terminal yourself or close a Spring-managed terminal from command code.

History is also data that must be handled carefully. Built-in `quit` writes command history via the JLine `History` bean if that bean is configured and not replaced. Never record tokens, passwords, or sensitive data into command history; if a command accepts secrets via options, consider safe input mechanisms and appropriate history configuration.

## 13. Testing session termination and cleanup

Testing that a command returns a successful result is not enough to verify lifecycle behavior. Test the shell loop, context, and process as well.

| Scenario | What to verify |
|---|---|
| Type `quit` | Interactive shell exits and context is requested to close gracefully |
| Type `exit` | Alias exhibits the same behavior as `quit` |
| Press Enter on an empty line | Shell does not mistake an empty line for EOF |
| Input provider returns `null` | Shell loop stops due to EOF |
| Using `spring.shell.context.close=true` | Context closes after the shell completes execution logic |
| Background scheduler or executor present | Verify whether the process stays alive after the runner exits |
| Context closes | `@PreDestroy`/destroy methods release resources |
| Using JLine | Terminal and history are handled per actual configuration |
| Cleanup error | Logs/diagnostics are sufficient to identify unclosed resources |

Example bean for verifying callbacks in an integration test:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
class LifecycleProbe {

    private boolean destroyed;

    @PreDestroy
    void onDestroy() {
        destroyed = true;
    }

    boolean isDestroyed() {
        return destroyed;
    }
}
```

In a test, retrieve the bean before closing the context, call `context.close()`, and assert the callback ran. When testing process exit or shutdown hooks, use an integration test that launches the application in a separate process; do not call `System.exit` inside the test JVM.

## 14. Hands-on exercise

Build a CLI that manages connections to a remote server. The application has `remote connect`, `remote status`, `remote disconnect`, and built-in `quit`.

Carry out the following:

1. Create a singleton `ConnectionManager` that holds a connection and closes it in `@PreDestroy`.
2. Run the application in interactive mode; invoke `connect`, `status`, `disconnect`, and then `quit`.
3. Invoke `exit` to verify the alias for `quit`.
4. Trigger EOF in the target terminal on an empty input line; record how the shell loop terminates.
5. Create an `InputProvider` reading from a `BufferedReader`; verify `readLine()` returning `null` ends the shell.
6. Add a background executor with a non-daemon thread and observe the process after the shell loop terminates.
7. Try `spring.shell.context.close=true`; confirm `@PreDestroy` is invoked after the shell finishes.
8. Compare default context close behavior with enabling the property.
9. Inspect terminal/history when using JLine and ensure no secret data is written to history.

**Deliverables:** a lifecycle diagram, logs of `quit`/EOF/context close, cleanup callback output, and an explanation of why runner termination does not always mean the JVM has exited.

## 15. Pre-release CLI checklist

- [ ] Distinguished `quit`/`exit`, EOF, runner stop, context close, and process exit.
- [ ] Built-in `quit`/`exit` works properly in interactive mode.
- [ ] Input provider returns `null` only when the input source ends.
- [ ] Blank lines are not mistaken for EOF.
- [ ] Tested EOF on the target terminal and actual deployment environment.
- [ ] Verified behavior of `spring.shell.context.close` and its `false` default.
- [ ] Identified any background threads that could keep the JVM alive after the runner ends.
- [ ] Singleton beans release resources with appropriate destruction callbacks.
- [ ] Spring-managed resources are not closed from multiple places without clear ownership.
- [ ] Avoided `Runtime.halt` and `System.exit` inside business commands.
- [ ] Tested cleanup on normal exit, EOF, and errors.
- [ ] Stored no secrets in history or shutdown messages.

## References

- [Spring Shell Reference — Exit](https://docs.spring.io/spring-shell/reference/commands/builtin/exit.html)
- [Spring Shell Reference — Context Close](https://docs.spring.io/spring-shell/reference/customization/contextclose.html)
- [Spring Shell Reference — Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell API — `InputProvider`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InputProvider.html)
- [Spring Shell API — `InteractiveShellRunner`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InteractiveShellRunner.html)
- [Spring Shell API — `ShellRunner`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/ShellRunner.html)
- [Spring Framework Reference — Bean Scopes and Lifecycle](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [Spring Framework Reference — Lifecycle Callbacks](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html#beans-factory-lifecycle)
