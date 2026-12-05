# Distinguishing Runner Selection in 3.x and 4.x

Spring Shell uses `ShellRunner` to determine how an application receives and executes input. In Spring Shell 3.x, an application can enable multiple runners simultaneously; Boot's default runner inspects the startup arguments and selects the appropriate runner in turn. Starting in Spring Shell 4.x, the application selects a single runner for the application context at startup. This is an important change when upgrading, because the same launch command may be handled differently between the two generations.

This lesson focuses on selecting a runner for three needs: opening a terminal session to enter multiple commands, running a single command and exiting, and executing a script file. Understanding the selection mechanism helps configure your CLI appropriately when running manually, in CI/CD, or via scheduled jobs.

## 1. What is a Runner?

`ShellRunner` is the shell execution component. The runner determines how input is received and whether the process stays open waiting for commands or executes the provided input and exits. Spring Shell provides runners for interactive mode, non-interactive mode, and scripts; their class names and registration mechanisms changed between 3.x and 4.x.

| Need | Desired behavior | Typical runner |
| --- | --- | --- |
| User works directly in a terminal | Displays a prompt, waits for multiple commands, and continues after each execution | Interactive runner |
| Script or CI invokes a task | Receives a command from startup arguments, runs it, and exits | Non-interactive runner |
| File contains multiple prepared commands | Reads lines in the file, executes them sequentially, and exits | Script runner in 3.x; scripts are handled by the non-interactive runner in 4.x |

Do not confuse `ShellRunner` with a command handler. A command handler performs business logic such as `user list`; the runner decides whether that input is taken from the terminal, process arguments, or a script file.

## 2. Runner selection in Spring Shell 3.x

In Spring Shell 3.x, `ShellApplicationRunner` receives Spring Boot's `ApplicationArguments` and selects the appropriate `ShellRunner`. An application context has only one `ShellApplicationRunner`, though the runner can be replaced if the application needs to customize startup behavior.

The three representative runners of the 3.x model are:

- `InteractiveShellRunner`: opens an interactive loop, typically using JLine to read command lines and display a prompt.
- `NonInteractiveShellRunner`: processes a command passed via process arguments without opening an input loop.
- `ScriptShellRunner`: accepts an argument pointing to a script file and executes the commands in the file.

### Default changes from 3.2 to 3.3

The runner defaults changed within the 3.x line:

| Version | Runners enabled by default | Configuration implication |
| --- | --- | --- |
| 3.2.x and earlier | Interactive, non-interactive, and script | Multiple runners can participate in selecting how input is handled |
| 3.3.x and 3.4.x | Only `NonInteractiveShellRunner` | You must explicitly enable the corresponding runner to open a prompt or run scripts |

From 3.3.x onward, the properties to enable/disable runners are:

| Property | Controlled runner | Default from 3.3.x |
| --- | --- | --- |
| `spring.shell.interactive.enabled` | `InteractiveShellRunner` | `false` |
| `spring.shell.noninteractive.enabled` | `NonInteractiveShellRunner` | `true` |
| `spring.shell.script.enabled` | `ScriptShellRunner` | `false` |

Example enabling both interactive sessions and script execution:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
```

In the configuration above, the application can serve both terminal users and automated workflows. Runners are evaluated by priority order and ability to handle input; `InteractiveShellRunner` has lower priority than the script and non-interactive runners. Therefore, do not assume that merely enabling interactive mode will ignore all startup arguments and open a prompt.

If the application only needs a single command from arguments, keep non-interactive enabled and disable the other two runners:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: false
```

If the application only uses an interactive prompt:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: false
    script:
      enabled: false
```

With 3.2.x, check the default configuration and actual version before applying 3.3.x assumptions. When you want consistent behavior across environments, explicitly declare which runners to enable rather than relying on version-specific defaults.

## 3. How do 3.x runners receive input?

When the application starts, Spring Boot passes the process arguments to `ShellApplicationRunner`. The matching runner receives its portion of the input:

```text
java -jar app.jar
```

If `InteractiveShellRunner` is enabled and no higher-priority runner claims the input, the application opens a prompt:

```text
shell:> user list
User list
shell:>
```

When passing a command with arguments:

```text
java -jar app.jar user list
```

`NonInteractiveShellRunner` processes the command, prints the result, and terminates the process. If you need to run a script file, enable `spring.shell.script.enabled` and pass the script path using the `@` syntax:

```text
java -jar app.jar @commands.txt
```

Example contents of `commands.txt`:

```text
user list
project list
system status
```

The script runner reads the file and executes the commands according to the prepared content. Check the script syntax, error handling, and exit codes for your specific Spring Shell version; enabling the script runner does not automatically turn any arbitrary file into a valid script.

### Runner order and customization

In 3.x, `ShellRunner` instances can be evaluated by priority. A runner that does not handle the input yields to the next runner; a runner that executes signals that it has handled the input so no further runner is invoked. `InteractiveShellRunner` has lower priority than `ScriptShellRunner` and `NonInteractiveShellRunner`.

Starting in 3.3.x, the `run(String[] args)` method is the primary `ShellRunner` API. Older methods taking `ApplicationArguments` were deprecated to transition gradually to the string-array API. If you implement custom runners or customizers, use the API appropriate for your specific 3.x version and avoid writing new code against deprecated methods.

## 4. Runner selection in Spring Shell 4.x

Spring Shell 4.x changes the model: each application context uses only one `ShellRunner`. The application selects the mode at startup; there is no longer a mechanism to enable three runners simultaneously and have them compete in turn to process the same input.

The three main implementations in 4.x are:

- `SystemShellRunner`: an interactive session based on the JDK's `java.io.Console`, without requiring JLine.
- `JLineShellRunner`: an interactive session based on JLine, offering history, completion, and terminal capabilities provided by JLine; requires the `spring-shell-jline` dependency or a starter that includes JLine.
- `NonInteractiveShellRunner`: executes the passed command or script and then exits.

By default, Spring Shell 4.x runs in interactive mode, even when the process has command-line arguments. If the application uses a Spring Shell starter with JLine on the classpath, the interactive runner is `JLineShellRunner`; if JLine is absent, the framework uses `SystemShellRunner`.

### Switching to non-interactive mode

Set the `spring.shell.interactive.enabled` property to `false` to select `NonInteractiveShellRunner`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Then, pass the command in the process arguments:

```bash
java -jar app.jar user list
```

The runner executes the command and exits. To run a script, use the `@` prefix before the file path:

```bash
java -jar app.jar @commands.txt
```

Unlike 3.x, 4.x does not have a separate `ScriptShellRunner` in the runner list. `NonInteractiveShellRunner` handles both running a single command and reading a script. Do not use the 3.x property `spring.shell.script.enabled` as a way to select an independent runner in 4.x.

### Selecting the interactive runner

To open an interactive shell, keep the default or set it explicitly:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

When JLine is on the classpath, the application uses `JLineShellRunner`; otherwise, it uses `SystemShellRunner`. Thus, dependencies affect the terminal experience even when the `interactive.enabled` property is the same.

If you need to customize startup logic in a Spring Boot application, Spring Shell registers an `ApplicationRunner` bean named `springShellApplicationRunner` to invoke the configured runner. You can provide your own `ApplicationRunner` with the same name to replace the default logic. In applications not using Spring Boot, you can retrieve `ShellRunner` from the application context and call `run(args)` after configuring commands.

## 5. Comparison table of 3.x and 4.x runner selection

| Criterion | Spring Shell 3.x | Spring Shell 4.x |
| --- | --- | --- |
| Number of runners in an application context | Multiple runners can be enabled | Only one `ShellRunner` is used |
| Runner selection component | `ShellApplicationRunner` receives `ApplicationArguments` and picks a matching runner | `ShellRunner` is configured for the application up front; Boot provides an `ApplicationRunner` to invoke it |
| Interactive default | Disabled in 3.3.x/3.4.x unless the property is enabled | Enabled by default |
| Non-interactive default | Enabled from 3.3.x | Selected when `interactive.enabled=false` |
| Scripts | Separate `ScriptShellRunner`, requires `spring.shell.script.enabled=true` from 3.3.x | Scripts are handled by `NonInteractiveShellRunner` via the `@file` argument |
| Choosing interactive vs. single command | Based on enabled runners and which runner claims the input | Set `spring.shell.interactive.enabled` before startup |
| Mode-specific commands | Has `InteractionMode` and corresponding command metadata | `InteractionMode` removed; commands work in both modes |
| Runner API | `run(String[])` is the primary API from 3.3.x; legacy `ApplicationArguments` API deprecated | `ShellRunner.run(String[] args)` |

The most significant change when upgrading is how the mode is chosen. In 3.x, the application could enable multiple runners and rely on processing order; in 4.x, the `interactive.enabled` configuration determines the runner for the entire application.

## 6. Changes to command InteractionMode

Spring Shell 3.x allows restricting certain commands by mode. With legacy annotations, `@ShellMethod` has an `interactionMode` attribute; the `InteractionMode` enum has the following values:

- `INTERACTIVE`: the command is only suitable for interactive sessions.
- `NONINTERACTIVE`: the command is only suitable when run directly or via a script.
- `ALL`: the command can be used in both modes.

Example using the 3.x legacy API:

```java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class SessionCommands {

    @ShellMethod(
        key = "session close",
        value = "Close the interactive session.",
        interactionMode = InteractionMode.INTERACTIVE
    )
    public void closeSession() {
        // End the interactive terminal session.
    }
}
```

When upgrading to Spring Shell 4.x, `InteractionMode` was removed and commands can no longer be marked separately for interactive or non-interactive mode. All commands registered in the application can be invoked in the selected mode. Therefore, review commands that rely on prompts, manual confirmations, or session loops; they must handle the context appropriately themselves or be redesigned for non-interactive mode.

For example, a command that asks the user for confirmation before deleting data may suit an interactive session but not CI. When migrating to 4.x, provide explicit options such as `--confirm` or `--dry-run` and require explicit values in automated runs, instead of relying on `InteractionMode` to hide the command from a runner.

## 7. Sample configurations by target use case

### 3.x: CLI prioritizing single-command execution

```yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: false
```

Invocation command:

```bash
java -jar app.jar report daily --date 2026-11-26
```

### 3.x: supporting terminal and scripts

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
```

Invocation commands:

```bash
java -jar app.jar
java -jar app.jar @commands.txt
```

### 4.x: default interactive

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

Invocation command:

```bash
java -jar app.jar
```

### 4.x: command or script execution only

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Invocation commands:

```bash
java -jar app.jar user list
java -jar app.jar @commands.txt
```

During deployment, separate configuration by profile or environment variables. For example, a `terminal` profile enables interactive mode, while an `automation` profile sets `spring.shell.interactive.enabled=false`. This keeps CI/CD behavior independent of developer machine settings.

## 8. Common errors when selecting runners

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| 3.3.x/3.4.x application starts but does not show a prompt | `InteractiveShellRunner` is not enabled | Set `spring.shell.interactive.enabled=true` |
| 3.x runs a single command but does not recognize a script | `ScriptShellRunner` is not enabled | Set `spring.shell.script.enabled=true` |
| Script is not recognized | Missing `@` prefix, wrong path, or script runner not enabled | Check the argument, path, and script configuration |
| 3.x opens a prompt even though a single command was intended | Interactive runner is enabled and config/input did not pick the expected runner | Check enabled runners and priority order; disable interactive if only automated runs are needed |
| 4.x opens a prompt even though a command was passed | Interactive is still enabled by default | Set `spring.shell.interactive.enabled=false` |
| 4.x lacks expected history or completion | Application is using `SystemShellRunner` because JLine is not on the classpath | Add `spring-shell-jline` or an appropriate starter if JLine is needed |
| `InteractionMode` fails to compile after upgrade | The enum was removed in 4.x | Remove mode metadata and design the command to fit execution modes |
| `spring.shell.script.enabled` not found in 4.x configuration | The separate 3.x script runner no longer exists | Use `NonInteractiveShellRunner` with the `@file` argument |

## 9. Pre-deployment checklist

- Verify whether the application uses Spring Shell 3.x or 4.x.
- For 3.x, check the default differences between 3.2.x and 3.3.x+.
- List the runners to enable and set the corresponding properties explicitly.
- For 3.x, check the priority order and input-handling capability of each runner.
- For 4.x, choose interactive or non-interactive before starting the application context.
- If JLine is required in 4.x, ensure the JLine/starter dependency is on the classpath.
- Convert scripts to the `@file` syntax appropriate for the version.
- Review commands using `InteractionMode` in 3.x code before upgrading.
- Test launching with no arguments, with command arguments, and with a script file.
- Verify behavior when running from a terminal, CI/CD, and the actual deployment environment.

## References

- [Spring Shell 3.3 — Execution and Shell Runners](https://docs.spring.io/spring-shell/reference/3.3/execution.html)
- [Spring Shell 3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Spring Shell 4.0.4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.x — Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 4.0.4 — ShellRunnerAutoConfiguration API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/ShellRunnerAutoConfiguration.html)
- [Spring Shell 4.0.3 — NonInteractiveShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
