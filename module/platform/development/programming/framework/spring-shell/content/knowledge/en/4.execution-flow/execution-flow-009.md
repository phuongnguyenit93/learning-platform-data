# The Role of the Runner in the Full Session Lifecycle

Spring Shell provides the infrastructure to build command-line applications using the Spring model: registering commands, reading input, parsing arguments, executing commands, displaying results, and handling errors. The component that orchestrates these steps throughout a shell session is **`ShellRunner`**.

The runner decides whether the application starts an interactive session or runs commands non-interactively, where input comes from, how commands are looped through, and when the execution loop terminates. Consequently, command code can focus on business logic such as creating users, checking service health, or exporting reports. Commands do not need to write their own keyboard-reading loop or manage the overall CLI lifecycle.

This lesson uses the Spring Shell 4.0.4 API model. When working with Spring Shell 3.x, consult the documentation for that branch because runner organization and configuration changed across versions.

## 1. Where Does the Runner Sit in Spring Shell's Architecture?

`ShellRunner` is the primary interface for running a shell. In Spring Shell 4, the interface has a `run(String[] args)` method that receives the raw process arguments. An application context uses **only one `ShellRunner`** to orchestrate the shell at startup.

The runner coordinates with other components:

| Component | Role in the session |
|---|---|
| `InputProvider` | Supplies one input line at a time. The source can be `java.io.Console` or JLine. |
| `CommandParser` | Parses a command line into a `ParsedInput` structure containing the command name, subcommands, arguments, and options. |
| `CommandRegistry` | Holds the list of registered commands and supports looking up the command to execute. |
| `CommandExecutor` | Executes a command given a `CommandContext` and returns an `ExitStatus`. |
| `ShellRunner` | Orchestrates receiving input, turning input into command invocations, displaying results, and ending the session. |
| Spring `ApplicationContext` | Manages beans, services, configuration, and resources throughout the application's lifetime. |

In a Spring Boot application, commands are registered from beans in the application context. With the annotation model, Spring Boot auto-configuration detects `@Command` methods in scanned beans. Outside Spring Boot, `@EnableCommand` can be used to register classes containing commands. With the programmatic model, commands are declared as `Command` beans. `CommandRegistry` collects these commands and supports registering or unregistering commands at runtime.

The runner uses the registry already prepared in the application context. It does not hold per-command business logic and does not replace the parser, registry, or executor.

## 2. Lifecycle of a Shell Session

In a Spring Boot application, the overall lifecycle can be visualized as follows:

```mermaid
flowchart TD
    A[JVM launches application] --> B[Spring Boot creates ApplicationContext]
    B --> C[Initialize beans and register commands]
    C --> D[Prepare CommandRegistry and CommandParser]
    D --> E[Select one ShellRunner per configuration]
    E --> F[ApplicationRunner invokes ShellRunner.run(args)]
    F --> G{Execution mode}
    G -->|Interactive| H[Read command line from InputProvider]
    H --> I[Parse and look up command]
    I --> J[Execute command]
    J --> K[Display result / error]
    K --> L{Continue session?}
    L -->|Yes| H
    L -->|No| M[Exit shell loop]
    G -->|Non-interactive| N[Execute command or script]
    N --> O[Return result and finish runner]
    O --> P[Application finishes or continues per configuration]
    M --> P
    P --> Q[Close ApplicationContext and release resources]
```

What each step means:

1. **Application startup:** the JVM invokes the program entry point. Spring Boot creates the `ApplicationContext`, loads configuration, and initializes the required beans.
2. **Command registration:** commands are discovered from annotated beans or declared directly as `Command` beans. The registry becomes the catalog of commands the shell can invoke.
3. **Runner preparation:** auto-configuration creates a `ShellRunner` matching the classpath and the `spring.shell.interactive.enabled` property.
4. **Execution start:** Spring Shell's `ApplicationRunner` bean invokes `ShellRunner.run(args)` when Spring Boot runs application runners.
5. **Session orchestration:** the runner reads input or processes passed commands, coordinating the parser, registry, and executor.
6. **Termination:** the runner stops the interactive loop or finishes the command/script. Spring Boot and the application context proceed with application shutdown according to configuration and any remaining active threads.

In Spring Boot, the default orchestrating bean is named `springShellApplicationRunner`. If you need to alter shell startup logic, you can supply your own `ApplicationRunner` with that exact bean name. Only customize the entry point when you truly need to change how startup happens or coordinate with another startup workflow.

## 3. Selecting a Runner by Execution Mode

Spring Shell 4 provides three primary implementations:

| Runner | Mode | How commands are received | Use case |
|---|---|---|---|
| `SystemShellRunner` | Interactive | Reads from the JDK's `java.io.Console` | Simple CLIs that do not need advanced JLine features |
| `JLineShellRunner` | Interactive | Reads through JLine | Needs prompts, command history, completion, highlighting, or a rich terminal experience |
| `NonInteractiveShellRunner` | Non-interactive | Receives commands from process arguments or a specified script file | Scripts, CI/CD, automation, and one-shot tasks |

When using the Spring Shell starter, interactive mode uses `JLineShellRunner` if JLine is on the classpath. If JLine is absent, Spring Shell uses `SystemShellRunner`. To run commands non-interactively, set `spring.shell.interactive.enabled=false`; `NonInteractiveShellRunner` is then used.

Example configuration in `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Then pass the command and arguments at startup:

```bash
java -jar target/admin-cli.jar user show --id 42
```

You can also pass the property directly on the Spring Boot command line:

```bash
java -jar target/admin-cli.jar \
  --spring.shell.interactive.enabled=false \
  user show --id 42
```

**Note on Spring Shell 4:** interactive mode is enabled by default, even when the process receives command-line arguments. Therefore, merely passing `user show --id 42` does not automatically cause the shell to run the command and exit. You must explicitly disable interactive mode if the goal is to run commands in a pipeline or script.

## 4. The Interactive Runner Orchestrates the REPL Loop

REPL stands for *Read–Eval–Print Loop*. The interactive runner maintains this loop until the user requests to exit or the runner is stopped.

A typical cycle consists of:

1. **Read:** `InputProvider` reads a line from the console or JLine. JLine also supports command history, completion, and line editing.
2. **Parse:** `CommandParser` parses the raw string into a `ParsedInput`. The parser identifies the command name, subcommands, arguments, and options according to the configured syntax.
3. **Resolve:** the shell looks up the command in `CommandRegistry`, checking whether the command exists and is available.
4. **Execute:** `CommandExecutor` invokes the command with a `CommandContext` containing data for the current invocation. The command performs business logic and can return an `ExitStatus`.
5. **Print:** the result or error message is sent to the shell output. The runner flushes output so the user sees the result.
6. **Loop:** the runner proceeds to read a new line and process the next command.

Example session:

```text
shell:>user show --id 42
ID: 42
Name: Linh
Status: ACTIVE

shell:>user disable --id 42
User 42 has been disabled.

shell:>help
AVAILABLE COMMANDS
...

shell:>quit
```

In this example, the runner manages the session from reading `user show` until receiving `quit`. Each command is parsed and executed individually. The `user show` command does not need to know `user disable` will be called afterward, and neither needs to read the next line from the terminal itself.

`InteractiveShellRunner` is the base class for interactive runners. It takes `InputProvider`, `CommandParser`, and `CommandRegistry`; concrete implementations supply how input is read and output is printed and flushed. `SystemShellRunner` uses the standard JVM console. `JLineShellRunner` uses `JLineInputProvider` to integrate JLine. The base class also provides `stop()` to request stopping the runner and wake up a waiting input read, along with `destroy()` to participate in bean destruction lifecycle.

## 5. The Non-Interactive Runner Handles Single-Run Execution

`NonInteractiveShellRunner` does not open a prompt and does not wait for the user to type line by line. The runner takes process arguments, parses commands, and executes them. The Spring Shell 4 Javadoc describes two input forms:

- A single command passed via process arguments.
- A file containing commands, referenced by prefixing the file name with `@`.

Example `maintenance.shell` file:

```text
user list --status INACTIVE
report export --format csv --output ./inactive-users.csv
```

The runner can be invoked using the file-reference form:

```bash
java -jar target/admin-cli.jar @maintenance.shell
```

The file path must resolve properly relative to the working directory or be passed as a path suited to the runtime environment. For scripts run in CI, use explicit paths and ensure the file has been placed in the workspace before starting the application.

Do not confuse the runner's `@file` invocation with the built-in `script` command. The `script --file /path/to/file` command can be invoked inside a shell session to run command lines sequentially from a file. `@file` passes a script file as a process argument so the non-interactive runner executes it right when the application starts.

## 6. The Runner, Command Results, and Errors

The runner orchestrates execution; the command handles business logic and returns a result. In Spring Shell 4, `Command.execute(CommandContext)` returns an `ExitStatus`, consisting of `code` and `description`. Built-in statuses include `OK`, `USAGE_ERROR`, `EXECUTION_ERROR`, and `AVAILABILITY_ERROR`.

Example of declaring a command programmatically:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
class StatusCommandConfiguration {

    @Bean
    Command serviceStatus() {
        return Command.builder()
                .name("service-status")
                .description("Display service status")
                .execute(context -> {
                    context.outputWriter().println("Service is healthy");
                    return ExitStatus.OK;
                })
                .build();
    }
}
```

When a command throws an exception, `ExitStatusExceptionMapper` lets you map exceptions to an `ExitStatus` with an appropriate code and message. You can declare a mapper as a Spring bean and reference it from the `exitStatusExceptionMapper` attribute of `@Command`, or attach the mapper to `Command.Builder`.

Example of a shared mapper:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class ShellErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper shellExceptionMapper() {
        return exception -> new ExitStatus(42, "Command failed: " + exception.getMessage());
    }
}
```

In interactive mode, error messages help users fix input or try another command in the same session. In non-interactive mode, the status code is key information for scripts or CI to decide the next step. Design stable error codes and test the process exit code by running the actual built artifact in the target environment.

When you need to inspect stack traces during development, enable debug mode:

```yaml
spring:
  shell:
    debug:
      enabled: true
```

Debug mode displays error stack traces in interactive mode. Do not rely on stack traces as an output protocol for scripts; use structured messages and status codes.

## 7. Ending the Session and Closing the Application Context

Ending the shell loop and closing the `ApplicationContext` are related but distinct actions.

In interactive mode, the built-in `quit` command (alias `exit`) requests exiting the interactive shell loop. Spring Shell 4.0.4 describes `quit` as exiting the interactive loop. If you need to explicitly close the Spring application context after the shell finishes, enable the property:

```yaml
spring:
  shell:
    context:
      close: true
```

The `spring.shell.context.close` property is not enabled by default. The Spring Shell documentation explains that commands run via `ApplicationRunner` beans. Once the runners finish, the JVM can exit if no non-daemon threads keep the process alive; Spring Boot's shutdown hook closes the application context. Background threads, such as threads from scheduling, can keep the process running. Enabling `spring.shell.context.close=true` registers a listener requesting context closure once the shell finishes its execution logic.

With JLine, the terminal is a resource that must be closed. JLine auto-configuration registers handling for `ContextClosedEvent` and the terminal bean has a destroy method to release resources. When creating a custom runner or terminal yourself, ensure corresponding resources are also closed during the bean lifecycle.

In non-interactive mode, the runner completes after the command or script. If the application is intended only to run a one-shot task, verify that the application exits promptly, especially when `@EnableScheduling`, executors, or other background threads are present. Do not call `System.exit()` inside a command to force process termination because that bypasses Spring's managed bean and resource shutdown mechanisms.

## 8. When Should You Customize the Runner?

Usually, you only need to pick the mode via configuration and let auto-configuration create the right runner. Customizing a runner or `ApplicationRunner` is only helpful when the application has special startup requirements, such as:

- Checking environment prerequisites before opening the shell.
- Loading initial configuration or data before the runner reads the first command.
- Replacing how input is obtained or how output is rendered.
- Coordinating a custom startup task with when the shell session begins.

In Spring Boot, you can replace the `springShellApplicationRunner` bean to control when the runner is invoked. If you only need to switch between interactive and non-interactive modes, use `spring.shell.interactive.enabled` rather than rewriting `ApplicationRunner`.

Spring Shell 4 uses only one `ShellRunner` per application context. If an application needs both interactive and automation usage, select the mode when launching each process. You can package the same application and run it with different configurations for user terminals versus CI pipelines.

## 9. Testing the Runner Lifecycle

Testing individual commands in isolation is not enough to validate the entire CLI application. You must test the runner in the exact mode production will use.

| Scenario | What to verify |
|---|---|
| Interactive startup | The appropriate runner is created and the prompt appears |
| Valid command input | Input is parsed, command is invoked, and output displays |
| Nonexistent command or invalid option | Error is clearly presented and the interactive session can continue |
| Non-interactive run with one command | Command executes and the runner finishes |
| Running a script file | Command lines are processed in the expected order |
| Typing `quit` or `exit` | Interactive loop stops as requested |
| Closing the application context | Terminal, threads, and bean-managed resources are released |
| Running from CI | Exit code and output are suitable for scripts to check |

For example, when testing non-interactive mode, set `spring.shell.interactive.enabled=false`, pass the command to `ShellTestClient` or launch the application with actual arguments, and verify the result. For integration tests, ensure you do not accidentally start an interactive runner during testing because the runner could wait for input and hang the test suite.

## 10. Hands-On Exercise

You are building an administration application named `admin-cli` with two usage patterns:

- Support staff open a terminal and enter multiple commands to view info, lock accounts, or check services.
- A CI pipeline runs a single command or a script file to export reports every night.

Complete the following requirements:

1. Declare at least two commands using `@Command` or `Command` beans, then verify they appear in `CommandRegistry`.
2. Run the application in default interactive mode. Trace a full cycle of read, parse, execute, and display output.
3. Type an invalid command and then a valid command. Verify the error does not break the interactive session.
4. Create a script file with two commands and run it using `NonInteractiveShellRunner` with the `@file` syntax.
5. Set `spring.shell.interactive.enabled=false`, pass a command via process arguments, and verify the application does not wait at a prompt.
6. Create an `ExitStatusExceptionMapper` to map a business exception to a custom status code. Trigger the failing command and record the message and return code.
7. Type `quit` in an interactive session. Also try `spring.shell.context.close=true` and observe when the application context closes.
8. Run the application from a script or CI to verify the exit code and ensure the process is not kept alive by background threads.

**Deliverables:** a session lifecycle diagram, configurations for both execution modes, the script file, test results for failing/succeeding commands, and evidence that the application context closes as expected.

## 11. Session Lifecycle Design Checklist

- [ ] Clearly separated responsibilities among `ShellRunner`, `InputProvider`, `CommandParser`, `CommandRegistry`, and `CommandExecutor`.
- [ ] Determined whether the application uses interactive or non-interactive mode.
- [ ] Checked `spring.shell.interactive.enabled`; did not assume passing command-line arguments automatically switches to non-interactive mode.
- [ ] Only one `ShellRunner` is used in the application context.
- [ ] Commands are registered before the runner begins processing input.
- [ ] Commands focus on business logic; the runner manages the loop and session.
- [ ] Exceptions map to appropriate messages and `ExitStatus`.
- [ ] Verified `quit`/`exit` behavior and application context closing configuration.
- [ ] Verified terminal resources and background threads are released.
- [ ] Tested non-interactive commands/scripts and verified exit codes in a production-like environment.

## References

- [Spring Shell Reference Documentation — Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell API — ShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/ShellRunner.html)
- [Spring Shell API — InteractiveShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InteractiveShellRunner.html)
- [Spring Shell API — NonInteractiveShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell API — CommandParser](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html)
- [Spring Shell API — CommandExecutor](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutor.html)
- [Spring Shell — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell — Exit](https://docs.spring.io/spring-shell/reference/commands/builtin/exit.html)
- [Spring Shell — Script](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Shell — Context Close](https://docs.spring.io/spring-shell/reference/customization/contextclose.html)
