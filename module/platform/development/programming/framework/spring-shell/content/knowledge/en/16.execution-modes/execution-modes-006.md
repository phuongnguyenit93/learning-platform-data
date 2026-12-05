# SystemShellRunner, JLineShellRunner, and NonInteractiveShellRunner in 4.x

## 1. ShellRunner controls how the application receives and executes commands

In Spring Shell 4.x, **ShellRunner** is the component that controls the shell execution lifecycle. The runner receives the initial argument array, reads commands from the appropriate input source, forwards commands to the parser and command registry, and decides whether the shell stays open for more commands or terminates the process.

The primary contract of a runner is the method:

~~~java
void run(String[] args) throws Exception;
~~~

Spring Shell 4.x provides three implementations:

| Runner | Mode | Input source | Use case |
|---|---|---|---|
| `SystemShellRunner` | Interactive | JDK's `java.io.Console` | Lightweight interactive shell without requiring JLine. |
| `JLineShellRunner` | Interactive | JLine `LineReader` and terminal | Shell needing line editing, history, completion, and a rich terminal experience. |
| `NonInteractiveShellRunner` | Non-interactive | Process arguments or script file | Running a single command or a sequence of commands from a script/CI. |

Each application context selects only one `ShellRunner` to run. In a Spring Boot application, Spring Shell registers an `ApplicationRunner` named `springShellApplicationRunner` to invoke the configured runner when the application starts.

## 2. Distinguishing the two execution modes

Spring Shell 4.x requires selecting interactive or non-interactive mode when the application starts. The controlling property is:

~~~properties
spring.shell.interactive.enabled=true
~~~

The default value is `true`. When enabled, the application starts an interactive shell and continues waiting for the user to enter commands.

To run a command passed via process arguments and exit, set:

~~~properties
spring.shell.interactive.enabled=false
~~~

When set, Spring Shell selects `NonInteractiveShellRunner`. An important change compared to the older branch is that Spring Shell 4.x keeps interactive mode enabled even when the process receives command-line arguments. Having input arguments does not automatically switch the application to non-interactive mode.

Mode selection happens at the application level, not per individual command. The same command can be invoked in an interactive session or from process arguments/scripts. The annotations and `InteractionMode` enum from the old model have been removed. Certain commands like `exit` only make sense in an interactive session because the non-interactive runner terminates after executing its input.

~~~mermaid
flowchart TD
    A[Spring Shell application starts] --> B{spring.shell.interactive.enabled?}
    B -->|true or unset| C{Is JLine on classpath?}
    C -->|Yes| D[JLineShellRunner]
    C -->|No| E[SystemShellRunner]
    D --> F[Read multiple commands in interactive session]
    E --> F
    B -->|false| G[NonInteractiveShellRunner]
    G --> H[Receive command or script from args]
    H --> I[Execute and exit]
~~~

In a Spring Boot application, the simplest approach is to set the property in `application.properties` or configure it via an environment variable. Do not rely on Spring Shell inferring the mode from the number of command-line arguments.

## 3. SystemShellRunner: interactive shell based on JDK Console

`SystemShellRunner` resides in the `org.springframework.shell.core` package and uses `ConsoleInputProvider`, which relies on the JDK's `java.io.Console`. This is a lightweight choice when the application needs a basic command-input loop without the terminal features provided by JLine.

Characteristics:

- Part of the Spring Shell core module.
- Does not require the JLine library.
- Reads input from the system console and executes commands within the same session.
- Shares the same `CommandParser` and `CommandRegistry` as the other runners.
- Suitable for internal tools or simple terminal environments.

Spring Shell 4.x uses `SystemShellRunner` when interactive mode is enabled but JLine is absent from the classpath. Therefore, when using only core without adding the JLine module, this is the interactive runner that auto-configuration selects.

Example experience:

~~~text
shell:>user list
shell:>user show --id=42
shell:>help
shell:>exit
~~~

The commands above merely illustrate a session. Actual commands depend on what the application has registered. `SystemShellRunner` does not provide JLine's advanced input utilities such as command history and Tab completion.

## 4. JLineShellRunner: interactive shell with JLine

`JLineShellRunner` resides in the `org.springframework.shell.jline` package, part of the `spring-shell-jline` module. This runner connects Spring Shell with JLine to read command lines and interact with the terminal.

JLine adds capabilities commonly expected in an interactive shell:

- Editing the command line before execution.
- Moving the cursor and manipulating text being typed.
- Saving and browsing command history.
- Autocompleting commands, subcommands, options, and supported values.
- Highlighting or formatting the command line according to terminal configuration.
- Integrating Spring Shell's terminal UI components.

Spring Shell 4.x no longer pulls JLine into the core module. If you use a starter with JLine integration, interactive mode uses `JLineShellRunner`. If the application only has core and JLine is not on the classpath, Spring Shell selects `SystemShellRunner`.

When you need to add JLine directly to a Maven project with appropriate dependency management:

~~~xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-jline</artifactId>
</dependency>
~~~

If the project uses a Spring Shell starter that already provides JLine, you do not need to declare this dependency again. Inspect the dependency tree to see which module brings JLine onto the classpath.

Example experience with JLine:

~~~text
shell:>user cr<Tab>
shell:>user create --<Tab>
shell:>history
~~~

Completion results depend on registered commands and providers. JLine supplies the input mechanism and invokes completion; suggestions still come from command metadata or the application's `CompletionProvider`.

## 5. NonInteractiveShellRunner: run a command or script and exit

`NonInteractiveShellRunner` resides in the `org.springframework.shell.core` package. This runner does not open a REPL loop. It receives a command from the argument array, executes it, and terminates the application. This is the right option for scripts, CI/CD jobs, cron jobs, or tools invoked from another program.

Example configuration:

~~~properties
spring.shell.interactive.enabled=false
~~~

After packaging the application, invoke a command:

~~~bash
java -jar target/admin-cli.jar user list
java -jar target/admin-cli.jar user show --id=42
java -jar target/admin-cli.jar user disable --id=42 --reason="account expired"
~~~

The application initializes the Spring context, parses the passed command, invokes the corresponding command, and exits. There is no prompt waiting for the next command.

### Running a script file

`NonInteractiveShellRunner` supports running a file containing multiple commands. Prefix the filename with `@` when passing it to the process:

~~~bash
java -jar target/admin-cli.jar @maintenance.commands
~~~

Example `maintenance.commands` file:

~~~text
user list
user show --id=42
report run --format=json
~~~

The runner reads and executes the commands in the file sequentially. The script file should contain commands registered in the application and use the same syntax as when entered directly into the shell. File paths are resolved relative to the process working directory; when running from another directory, pass the appropriate path.

### Running via environment variable

You can enable non-interactive mode without editing `application.properties`.

On Bash:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false java -jar target/admin-cli.jar user list
~~~

On PowerShell:

~~~powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar .\target\admin-cli.jar user list
Remove-Item Env:SPRING_SHELL_INTERACTIVE_ENABLED
~~~

For pipelines, inspect the process exit code and the `ExitStatus` mapping conventions configured by the application. Do not rely solely on printed output to conclude whether a command succeeded.

## 6. Which runner should you choose?

| Need | Suitable runner | Reason |
|---|---|---|
| Simple CLI, user types commands directly, no JLine needed | `SystemShellRunner` | Uses JDK Console without adding terminal dependencies. |
| Interactive CLI with Tab completion, history, and line editing | `JLineShellRunner` | Integrates JLine and Spring Shell's terminal components. |
| Run exactly one command and exit | `NonInteractiveShellRunner` | Accepts command from process arguments and does not open a REPL. |
| Run a periodic sequence of commands or run in CI | `NonInteractiveShellRunner` | Reads script files via `@file` syntax. |

All runners execute the same registered commands. The main difference lies in how input is received and the session lifecycle, not in command business logic.

## 7. One runner per application context

Spring Shell 4.x uses only one `ShellRunner` per application context. The application chooses the runner through configuration and the modules present on the classpath:

- `spring.shell.interactive.enabled=true` selects interactive mode.
- When JLine integration is present, the interactive runner is `JLineShellRunner`.
- When JLine integration is absent, the interactive runner is `SystemShellRunner`.
- `spring.shell.interactive.enabled=false` selects `NonInteractiveShellRunner`.

Do not register all three runners yourself expecting the framework to switch between them within a single run. If you need custom startup control, Spring Boot has an `ApplicationRunner` bean named `springShellApplicationRunner`; the Spring Shell documentation allows replacing this bean to customize startup logic. When doing so, ensure there is only one runner launch flow and avoid accidentally invoking the shell twice.

## 8. Key changes when moving from 3.x to 4.x

Spring Shell 4.x changes how execution modes are selected and how modules are organized:

| Spring Shell 3.x | Spring Shell 4.x |
|---|---|
| Interactive/non-interactive selection could depend on argument passing and legacy runner configuration. | Interactive mode is enabled by default, even when command-line arguments are present; set `spring.shell.interactive.enabled=false` to run non-interactively. |
| Core was more tightly coupled with JLine configuration in common applications. | Core no longer depends on JLine; add `spring-shell-jline` when JLine is needed. |
| Runner APIs and packages used the old namespaces. | `ShellRunner`, `SystemShellRunner`, and `NonInteractiveShellRunner` reside under `org.springframework.shell.core`; `JLineShellRunner` resides under `org.springframework.shell.jline`. |
| Commands could be marked interactive/non-interactive via `InteractionMode`. | `InteractionMode` has been removed; the mode is selected at the application level at startup. |

Therefore, when upgrading:

1. Check dependencies to determine whether JLine is brought onto the classpath.
2. Explicitly choose interactive or non-interactive via `spring.shell.interactive.enabled`.
3. Update runner imports to 4.x packages.
4. Remove legacy `InteractionMode` configuration from commands.
5. Re-test invocations via process arguments and `@file` scripts.
6. Verify exit codes and output in pipelines after switching runners.

Compatibility note: Spring Shell 4.x is based on Spring Framework 7; when using Spring Boot, Spring Boot 4 or later is required. Check the version compatibility matrix before upgrading existing applications.

## 9. Testing execution modes

Test all three runners according to how the application will be deployed:

**SystemShellRunner or JLineShellRunner:** verify the application opens a prompt, accepts multiple commands in one session, and exits when the user invokes the exit command. With JLine, also test history, completion, and line editing.

**NonInteractiveShellRunner:** verify the command from process arguments executes once and the process terminates; failing commands return an appropriate exit code; `@file` scripts run sequentially without waiting for a prompt.

**Startup configuration:** verify the `spring.shell.interactive.enabled` property is loaded properly in each profile or environment. In particular, test the case where command-line arguments are present while the interactive property remains at its default `true` to avoid mistakenly assuming passing a command is enough to switch to non-interactive mode.

In integration tests, spawn a child process with the corresponding configuration and verify stdout, stderr, exit code, and termination time. Unit testing individual commands cannot replace testing the runner because the runner governs how the process receives input and terminates.

## 10. Workflow for choosing an application mode

Before distributing the CLI, answer these questions:

1. Do users need to enter multiple commands in one session or invoke only one operation per run?
2. Are history, completion, and command-line editing needed? If yes, choose JLine.
3. Does the runtime environment have JLine integration on the classpath? If not, the interactive runner is SystemShellRunner.
4. Is the tool invoked from scripts, CI, or a scheduler? If yes, configure non-interactive mode.
5. Does the script need to run multiple commands? Use a script file and the `@` prefix.
6. Have exit codes and output been tested in the actual deployment environment?

Choose the runner based on how users or systems invoke the tool, then keep configuration consistent across development, testing, and deployment environments.

## Conclusion

Spring Shell 4.x provides three runners with three distinct purposes. `SystemShellRunner` provides an interactive shell based on JDK Console; `JLineShellRunner` adds a rich terminal experience via JLine; `NonInteractiveShellRunner` runs a command or script file and exits. The `spring.shell.interactive.enabled` property determines the execution mode at the application level, while the JLine dependency determines which interactive runner is used. Understanding this choice helps applications behave consistently across terminals, scripts, and automation pipelines.

## References

- [Spring Shell 4.0.4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.0.4 API – ShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/ShellRunner.html)
- [Spring Shell 4.0.4 API – SystemShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/SystemShellRunner.html)
- [Spring Shell 4.0.4 API – JLineShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/JLineShellRunner.html)
- [Spring Shell 4.0.4 API – NonInteractiveShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell 4.x – Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
