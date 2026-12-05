# Interacting in a REPL and One-Shot Execution

Spring Shell supports two ways of running a CLI application. In interactive mode, the application opens a REPL (Read-Eval-Print Loop), displays a prompt, and continues accepting multiple commands within the same process. In non-interactive mode, the application receives a command from the launch arguments, executes it, and exits. The default mode selection changed between Spring Shell 3.x and 4.x, so it must be configured according to the version you are using.

This lesson belongs to the **Execution Modes** chapter. It explains REPL and one-shot execution, `ShellRunner` implementations, version-specific configuration, how to run commands or scripts from the terminal, and how to test the application in automated environments.

After this lesson, you will be able to:

- Distinguish between interactive mode and non-interactive mode.
- Describe the role of `ShellRunner` and its implementations by version.
- Enable the REPL in Spring Shell 3.3.x and 4.x.
- Run a command from process arguments and exit.
- Run a script from a file using the appropriate runner.
- Recognize the differences in `InteractionMode` between Spring Shell 3.x and 4.x.
- Choose the right mode for terminals, CI/CD, containers, and automated tasks.

## REPL and one-shot execution

A REPL is a loop that reads input, parses and executes the command, displays the result, and waits for the next input. The shell process remains active after each command until the user exits.

Example of an interactive session:

```text
$ java -jar target/report-cli.jar

shell:>help
AVAILABLE COMMANDS
...

shell:>report list
Found 12 reports

shell:>report export --format csv
Report exported

shell:>exit
```

One-shot execution takes a command directly from the process arguments, runs that command, and terminates the application:

```text
$ java -jar target/report-cli.jar report export --format csv
Report exported
$
```

Both modes share the same command registry and command handlers. The difference lies in how the runner receives input and manages the shell lifecycle:

| Characteristic | Interactive / REPL | Non-interactive / one-shot |
| --- | --- | --- |
| Input source | Keyboard or terminal input provider. | Process arguments or script file. |
| Number of commands | Multiple commands in the same session. | A single command or a sequence of commands from a script. |
| Lifecycle | Continues running until the user exits. | Exits after processing the provided input. |
| Terminal features | Has a prompt, history, and continuous command entry. | Does not require an interactive prompt. |
| Use cases | Manual administration, command exploration, multi-step operations. | CI/CD, cron, shell scripts, container jobs, and automation. |

## ShellRunner coordinates execution

`ShellRunner` is the shell execution interface. Each version has its own implementations and runner selection rules. In a Spring Boot application, a Spring Shell application runner typically invokes the appropriate runner when the application context starts.

High-level flow:

```mermaid
flowchart TD
    A[Start application] --> B[Read configuration and process arguments]
    B --> C{Select ShellRunner}
    C -->|Interactive| D[Interactive runner]
    C -->|Non-interactive| E[NonInteractive runner]
    C -->|Script| F[Script runner or script input]
    D --> G[Read commands repeatedly]
    G --> H[Parse and execute]
    H --> G
    E --> I[Parse and execute command]
    F --> J[Read and execute commands in file]
    I --> K[Terminate process]
    J --> K
```

Do not infer the mode solely from the presence or absence of command arguments. Runner selection rules vary by version and configuration properties. In particular, Spring Shell 4.x opens interactive mode by default even when process arguments contain a command name.

## Spring Shell 3.3.x: non-interactive by default

In Spring Shell 3.3.x, there are three implementations:

| Runner | Role | Enable/disable property |
| --- | --- | --- |
| `InteractiveShellRunner` | Opens a REPL to accept multiple commands. | `spring.shell.interactive.enabled` |
| `NonInteractiveShellRunner` | Runs a command passed via process arguments and exits. | `spring.shell.noninteractive.enabled` |
| `ScriptShellRunner` | Accepts an argument starting with `@` to read and run a script file. | `spring.shell.script.enabled` |

Starting in Spring Shell 3.3.x, only `NonInteractiveShellRunner` is enabled by default. Versions up to 3.2.x enabled all three runners by default. Therefore, when upgrading from 3.2 to 3.3, an application that previously opened a REPL automatically may no longer do so unless the interactive runner is enabled.

### Enabling the REPL

Add the configuration to `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

After building, run the application without passing a command:

```bash
java -jar target/report-cli.jar
```

The application opens the prompt. The user can run `help`, business commands, and `exit` in the same session.

If you want to explicitly configure both the interactive runner and the non-interactive runner, you can declare:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
```

Spring Shell 3.x uses `ShellApplicationRunner` to select the runner matching the process arguments and the enabled state of each runner.

### Running a single command and exiting

With the default 3.3.x configuration, `NonInteractiveShellRunner` is already enabled. Pass the command name and options after the JAR name:

```bash
java -jar target/report-cli.jar report export --format csv
```

The application parses the command, executes the target, and exits. You do not need to enable the interactive runner for one-shot tasks.

If the application has multiple runners enabled, check the configuration and runner selection order to ensure arguments are handled as intended. For automated deployments, test the exact launch command in a realistic environment.

### Running scripts with ScriptShellRunner

In 3.3.x, `ScriptShellRunner` can accept a process argument starting with `@`. The part after `@` is the path to the script file. The runner has high priority to recognize scripts before other runners.

Enable the script runner:

```yaml
spring:
  shell:
    script:
      enabled: true
```

Example `commands.txt` file:

```text
report list
report export --format csv
report status
```

Run the file:

```bash
java -jar target/report-cli.jar @commands.txt
```

The script runner reads and executes the commands in the file and then exits. Relative paths are resolved from the process working directory; when running in CI/CD, set the working directory or use an appropriate path.

## Spring Shell 4.x: interactive by default

Spring Shell 4.x changes the startup rules. Interactive mode is enabled by default, even when process arguments already include a command. To run a command from arguments and exit, disable interactive mode with the property:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

When `spring.shell.interactive.enabled=false`, Spring Shell switches to `NonInteractiveShellRunner`. This runner can process a single command or a script file specified with the `@` prefix.

### Opening the REPL by default

With the default Spring Shell 4.x configuration, run:

```bash
java -jar target/report-cli.jar
```

If using a Spring Shell starter with JLine, interactive mode uses `JLineShellRunner`. If JLine is not on the classpath, Spring Shell uses `SystemShellRunner` based on the JDK's `java.io.Console`.

JLine provides a richer terminal experience, such as history and line input handling. If you need JLine in an application that only uses core, add the `spring-shell-jline` module. Whether JLine is present changes the interactive runner implementation, not the semantics of one-shot mode.

### Running a single command and exiting

You can disable interactive mode using a system property at runtime:

```bash
java -Dspring.shell.interactive.enabled=false \
     -jar target/report-cli.jar \
     report export --format csv
```

Or set an environment variable:

```bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar target/report-cli.jar report export --format csv
```

On PowerShell:

```powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar target/report-cli.jar report export --format csv
```

The command above runs `report export`, passes the `--format csv` option, and then terminates the process. When using a system property, place `-D...` before `-jar`. When using an environment variable, the value must exist in the Java process environment.

You can set the property in `application.yml` or a deployment profile if the application is always used as a one-shot tool. If the same artifact needs to run both ways, select the configuration at startup via a system property, environment variable, or profile.

### Running scripts with NonInteractiveShellRunner

Spring Shell 4.x supports passing a script file by prefixing the path with `@`:

```text
commands.txt
```

File contents:

```text
report list
report export --format csv
report status
```

Run the script in non-interactive mode:

```bash
java -Dspring.shell.interactive.enabled=false \
     -jar target/report-cli.jar @commands.txt
```

`NonInteractiveShellRunner` reads and executes the commands in the file without opening a REPL prompt. This is the right approach for reusing a sequence of CLI operations in a pipeline or scheduled job.

## Key differences between 3.x and 4.x

| Item | Spring Shell 3.3.x | Spring Shell 4.x |
| --- | --- | --- |
| Default runner | Only `NonInteractiveShellRunner` is enabled by default. | Interactive mode is enabled by default. |
| Opening the REPL | Enable `spring.shell.interactive.enabled=true`. | Runs by default; no extra configuration needed. |
| One-shot | Pass the command in process arguments; non-interactive runner is enabled by default. | Disable interactive with `spring.shell.interactive.enabled=false`, then pass the command. |
| Script runner | Has `ScriptShellRunner`, enabled via `spring.shell.script.enabled=true`. | `NonInteractiveShellRunner` accepts a script file via the `@file` argument. |
| Interactive implementation | `InteractiveShellRunner`. | `JLineShellRunner` when JLine is available; otherwise `SystemShellRunner`. |
| Selecting commands by mode | Has `InteractionMode` in some declaration models. | `InteractionMode` is removed; commands are available in both modes. |

This is an important change to watch for when upgrading applications. A command like `java -jar app.jar command ...` that used to run and exit in 3.3.x may open a REPL in 4.x if interactive mode is not disabled.

## InteractionMode in 3.x and changes in 4.x

Spring Shell 3.x has `InteractionMode` to restrict a command to appear only in interactive mode, non-interactive mode, or both. With legacy annotations, use the `interactionMode` attribute of `@ShellMethod`; the newer `@Command` annotation model also has an `interactionMode` attribute. With programmatic registration, use `.interactionMode(...)`.

Example in 3.x:

```java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
class AdminCommands {

    @ShellMethod(
        key = "wizard",
        interactionMode = InteractionMode.INTERACTIVE)
    public void wizard() {
        // Multi-step guided flow for REPL.
    }
}
```

The exact package and annotation names depend on the 3.x annotation model the project uses. With `CommandRegistration`, the equivalent configuration is:

```java
CommandRegistration.builder()
    .command("wizard")
    .interactionMode(InteractionMode.INTERACTIVE)
    .build();
```

In Spring Shell 4.x, `InteractionMode` has been removed. All commands can be invoked in both interactive and non-interactive modes; they run in whichever mode the application was started with. If a command requires multiple input turns or depends on a terminal, design appropriate input validation and error reporting when run in one-shot mode. Do not port 3.x `InteractionMode` configuration directly to 4.x.

## Choosing a mode by scenario

| Scenario | Recommended mode | Reason |
| --- | --- | --- |
| Administrator wants to explore commands and run multiple operations | Interactive | Provides prompt, help, completion, and multi-turn input. |
| CI/CD runs a report export job | Non-interactive | Can pass all input via arguments, receive output, and exit. |
| Cron runs a periodic sequence of commands | Script/non-interactive | Stores the command sequence in a file for reuse and review. |
| Container job runs a single command and exits | Non-interactive | Process has a clear lifecycle without waiting for terminal input. |
| Task needs to prompt for a password or interactively select data | Interactive | Can read input from the terminal within an active session. |

If a command needs input but is run in CI, pass the data via options, environment variables, or an appropriate secret store. Avoid letting a job wait for terminal input because pipelines typically have no interactive user.

## Checking the active mode and runner

When the application does not run as expected, check:

1. The actual Spring Shell version in the dependency tree.
2. The value of `spring.shell.interactive.enabled` in configuration files, profiles, environment variables, and system properties.
3. For Spring Shell 3.x, the state of the `interactive`, `noninteractive`, and `script` runners.
4. For Spring Shell 4.x, whether the starter/JLine is present or only core is used to determine the interactive implementation.
5. Whether process arguments contain the command or `@file` script argument in the right position.
6. The working directory and file read permissions when running a script.
7. Whether the command is waiting for terminal input that non-interactive mode cannot provide.

In Spring Boot, Spring Shell registers an `ApplicationRunner` named `springShellApplicationRunner` to invoke the configured `ShellRunner`. If the application needs to control startup logic itself, you can provide an `ApplicationRunner` with the same name following the extension mechanism described in the Spring Shell documentation. Only replace the runner when you truly need custom startup flow control.

## Testing both modes

You should have tests for both REPL and one-shot execution:

- **Interactive test:** start an interactive session, send multiple commands sequentially, and verify the prompt remains active between calls.
- **Non-interactive test:** pass a command name with options and verify output and execution result.
- **Script test:** provide a file with multiple commands and verify the commands execute in order.
- **No-terminal test:** run in an environment without a TTY to detect commands that accidentally wait for input.
- **Configuration test:** verify that the CI profile disables interactive mode in Spring Shell 4.x.
- **Migration test:** when upgrading from 3.x to 4.x, rerun old startup commands to catch cases where command args unexpectedly open the REPL.

Spring Shell Test provides `ShellTestClient` with interactive and non-interactive sessions. Choose the right session type in tests so results reflect the mode in which the application will run.

## Common issues

| Symptom | Cause | Resolution |
| --- | --- | --- |
| 3.3.x application exits immediately instead of opening REPL | `InteractiveShellRunner` is not enabled by default. | Set `spring.shell.interactive.enabled=true`. |
| 4.x application opens REPL even though a command was passed | Interactive mode is enabled by default in 4.x. | Set `spring.shell.interactive.enabled=false`. |
| Script does not run in 3.3.x | `ScriptShellRunner` is not enabled or argument does not start with `@`. | Enable `spring.shell.script.enabled=true` and pass `@path`. |
| Script file not found | Working directory differs from expected or path is wrong. | Use the correct path and verify file read permissions. |
| CI job hangs | Application is waiting for interactive input. | Use non-interactive mode and pass all required input via arguments or configuration. |
| Command depending on `InteractionMode` fails to compile after upgrade | `InteractionMode` was removed in 4.x. | Refactor logic to work in both modes or validate input conditions inside the command. |
| 4.x application lacks expected command-line history | Only `SystemShellRunner` is active because JLine is not on the classpath. | Add `spring-shell-jline` if a JLine console is needed. |
| One-shot command runs but does not exit | Interactive mode is still enabled or the command starts background threads. | Disable interactive mode and check tasks/beans keeping the process alive. |

## Pre-deployment checklist

- [ ] Identified the Spring Shell version in use.
- [ ] Clearly decided whether the application needs to open a REPL or run one-shot.
- [ ] Configured `spring.shell.interactive.enabled` appropriately for the version.
- [ ] For 3.3.x, enabled the `interactive` or `script` runner if needed.
- [ ] For 4.x, disabled interactive mode when running commands from process arguments.
- [ ] Script path starts with `@` and is readable from the deployment working directory.
- [ ] No non-interactive command waits for terminal input.
- [ ] Pipeline tests output, errors, and process exit status.
- [ ] When upgrading from 3.x to 4.x, re-verified startup behavior.

## Key takeaways

A REPL keeps the shell active so users can run multiple commands in a single session; one-shot execution runs a command from process arguments and exits. Spring Shell 3.3.x only enables the non-interactive runner by default, so you must set `spring.shell.interactive.enabled=true` to open the REPL. Spring Shell 4.x enables interactive mode by default even when command arguments are provided; to run once and exit, set `spring.shell.interactive.enabled=false`. Starting in 4.x, commands are no longer restricted with `InteractionMode`; they run in whichever mode the application is launched with. Always check the version and runner configuration before deploying a CLI to CI/CD or production.

## References

- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): 3.x runners, defaults starting in 3.3.x, and configuration properties.
- [Spring Shell 4.0.4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html): default interactive mode, non-interactive mode, and `ShellRunner` implementations.
- [Spring Shell 4.0.3 API — `NonInteractiveShellRunner`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html): running a single command or script file via the `@file` argument.
- [Spring Shell 4.0.4 API — `ShellRunner`](https://docs.spring.io/spring-shell/reference/4.0-SNAPSHOT/api/org/springframework/shell/core/ShellRunner.html): interface for running the shell with raw process arguments.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): interactive default changes and `InteractionMode` removal.
- [Spring Shell 3.3.4 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): enabling the REPL and application run examples.
