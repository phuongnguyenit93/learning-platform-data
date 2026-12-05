# InteractionMode in the Legacy Branch and the Scope of APIs Removed in 4.x

In Spring Shell 3.x versions, `InteractionMode` allowed marking a command so that it only appears when the shell runs in interactive or non-interactive mode. This was useful when a command only makes sense in an open REPL session, while another command is designed for one-shot execution from process arguments or automation.

Spring Shell 4.x changed the model. The application selects the shell mode at startup; commands are no longer labeled as interactive or non-interactive. The `InteractionMode` enum and the mechanism for filtering commands by this enum have been removed. Therefore, when upgrading, separate two decisions: choosing how the shell runs and deciding which commands are registered in the application.

## 1. What problem did InteractionMode solve in 3.x?

A shell can run as a REPL: the application keeps the prompt open for users to enter multiple commands. It can also run as a one-shot CLI: receiving a command via process arguments, executing it, and exiting.

Not every command suits both execution styles. For example:

- `clear-screen` only makes sense when an interactive terminal is active.
- `exit` exits a REPL session; when a command runs once and the process exits on its own, this command has no effect.
- `report export` can run from a terminal, script, or automated pipeline because all inputs are passed via arguments and options.

In Spring Shell 3.x, `InteractionMode` represents the mode scope in which a command is allowed to appear:

| Value | Meaning |
|---|---|
| `ALL` | Command is suitable for all modes |
| `INTERACTIVE` | Command is only for an interactive shell with a continuous session |
| `NONINTERACTIVE` | Command is only for a non-interactive shell that executes and exits |

The enum resides in the `org.springframework.shell.context` package:

~~~java
import org.springframework.shell.context.InteractionMode;
~~~

`InteractionMode` is metadata about command availability by shell mode. It is neither a toggle to enable/disable the entire shell nor a security authorization mechanism.

## 2. Declaring InteractionMode with @Command in 3.4

In Spring Shell 3.4's new annotation API, `@Command` has an `interactionMode` attribute. This attribute is an `InteractionMode[]` array, because a command can be designated for one or more modes.

~~~java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class ShellCommands {

    @Command(
            command = "screen clear",
            description = "Clear the interactive terminal",
            interactionMode = { InteractionMode.INTERACTIVE }
    )
    public void clearScreen() {
        // Operation to clear the terminal screen.
    }

    @Command(
            command = "report export",
            description = "Export a report",
            interactionMode = { InteractionMode.NONINTERACTIVE }
    )
    public void exportReport() {
        // Perform export using the declared arguments/options.
    }

    @Command(
            command = "version",
            description = "Show application version",
            interactionMode = { InteractionMode.ALL }
    )
    public String version() {
        return "1.0.0";
    }
}
~~~

In the example, `screen clear` is only suitable for the REPL, `report export` is meant for non-interactive runs, and `version` works in both modes. The `interactionMode` value can be declared at the class level for enclosed commands to inherit, or declared individually on each method to override the shared scope.

If `interactionMode` is omitted, the 3.4 annotation leaves this array empty, meaning no mode restriction is placed on the command. `ALL` is the explicit value when you want to express that the command supports every mode.

## 3. Declaring it in the legacy API and CommandRegistration

In the legacy annotation API, `@ShellMethod` also has an `interactionMode` attribute. Example:

~~~java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.stereotype.Component;

@Component
class LegacyShellCommands {

    @ShellMethod(
            key = "clear-screen",
            value = "Clear the interactive terminal",
            interactionMode = InteractionMode.INTERACTIVE
    )
    public void clearScreen() {
        // Operation to clear the terminal screen.
    }
}
~~~

`@ShellMethod` is the legacy annotation API of the 3.x line and was removed in 4.x. If the application uses the newer `@Command` annotation of 3.4, use the array attribute as shown in the previous example.

For commands registered programmatically via `CommandRegistration`, Spring Shell 3.x provides `CommandRegistration.Builder.interactionMode(InteractionMode)`:

~~~java
import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.context.InteractionMode;

CommandRegistration.Builder builder = CommandRegistration.builder()
        .command("report export")
        .interactionMode(InteractionMode.NONINTERACTIVE);

// Continue declaring target, arguments, and options for the command,
// then call builder.build() to create the registration.
~~~

The builder takes a single `InteractionMode` value for the command registration. This is an equivalent configuration approach to setting the mode on an annotation.

## 4. How does InteractionMode affect commands?

In the 3.x branch, the framework uses this metadata to filter commands according to the active shell mode. A command marked `INTERACTIVE` is excluded from the command set for `NONINTERACTIVE` mode, and vice versa.

| Command | Shell mode | Result per metadata |
|---|---|---|
| `clear-screen` (`INTERACTIVE`) | Interactive | Available |
| `clear-screen` (`INTERACTIVE`) | Non-interactive | Not available in this mode |
| `report export` (`NONINTERACTIVE`) | Non-interactive | Available |
| `report export` (`NONINTERACTIVE`) | Interactive | Not available in this mode |
| `version` (`ALL`) | Interactive or non-interactive | Available in both |

This is a command discovery and availability rule, not protection for sensitive operations. If a command deletes data or modifies accounts, the application must still enforce permission checks in the service layer even if the command is only registered for one mode.

## 5. Distinguishing InteractionMode from ShellRunner

These two concepts are related but address two different layers:

- `ShellRunner` decides how the application receives and processes input.
- `InteractionMode` in 3.x restricts which commands are appropriate for the running shell mode.

In Spring Shell 3.3 and 3.4, the runners include `InteractiveShellRunner`, `NonInteractiveShellRunner`, and `ScriptShellRunner`. The corresponding configuration properties are under `spring.shell.interactive.enabled`, `spring.shell.noninteractive.enabled`, and `spring.shell.script.enabled`. Starting in 3.3.x, only `NonInteractiveShellRunner` is enabled by default; the others must be enabled via application configuration.

Example enabling the interactive runner and script runner:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    script:
      enabled: true
~~~

Only after the runner is selected does `InteractionMode` determine which commands are considered valid for that mode. Do not use `InteractionMode` to enable a runner, and do not use runner properties to replace command metadata in a 3.x application.

## 6. Changes in Spring Shell 4.x

Spring Shell 4.x transitions to a model where each application chooses a single shell mode at startup:

- Interactive mode is enabled by default.
- To run a command from process arguments and exit, set `spring.shell.interactive.enabled=false`.
- The application uses a single `ShellRunner` selected at startup.
- All registered commands can be used in both modes.
- Commands no longer have an attribute to mark `INTERACTIVE` or `NONINTERACTIVE` separately.

Example configuration for non-interactive execution:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

When this configuration is applied, `NonInteractiveShellRunner` executes the command passed via process arguments and terminates the application. In 4.0.4, interactive mode remains the default even when command-line arguments are present; if you want to process commands from process arguments, you must explicitly disable interactive mode.

The key change is the scope of selection. In 3.x, you could enable multiple runners and assign a scope to each command. In 4.x, you choose one execution mode for the whole application, and commands run in that mode.

## 7. InteractionMode was removed from the 4.x API

The 4.x migration guide explicitly states that commands are no longer marked interactive or non-interactive. All commands can be used in both modes and execute in whichever mode the shell started with. Therefore, the `InteractionMode` enum is no longer used and has been removed.

The following 3.x snippets are no longer valid when ported verbatim to 4.x:

~~~java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.command.annotation.Command;

@Command(
        command = "screen clear",
        interactionMode = { InteractionMode.INTERACTIVE }
)
public void clearScreen() {
    // ...
}
~~~

~~~java
CommandRegistration.builder()
        .command("report export")
        .interactionMode(InteractionMode.NONINTERACTIVE);
~~~

The 4.x annotation API uses `org.springframework.shell.core.command.annotation.Command` and has no `interactionMode` attribute. The 4.x programmatic command model uses `Command.Builder` and `CommandRegistry`; the builder likewise does not provide an `interactionMode(...)` method.

Do not merely delete the `InteractionMode` import to make the code compile. Identify why the command was previously restricted to one mode, then choose a design that fits the 4.x model.

## 8. Choosing alternatives when upgrading to 4.x

There is no direct 4.x property equivalent to `InteractionMode`. The replacement depends on the command's purpose:

| Goal in 3.x code | How to handle in 4.x |
|---|---|
| Choose interactive or non-interactive for the whole application | Configure `spring.shell.interactive.enabled` |
| Register a command only in the interactive build/run of the app | Conditionalize the command bean using a profile or `@ConditionalOnProperty` |
| Command works in both modes but needs different inputs | Use explicit arguments/options; avoid relying on prompts in batch |
| Command only makes sense with an interactive terminal | Check terminal capability at runtime and return a clear message if unsupported |
| Command depends on runtime state such as login/connection | Use `AvailabilityProvider` for state conditions; do not treat it as a direct mode replacement |

If you want to register terminal-UI commands only when interactive mode is enabled, you can make the command bean conditional:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
        prefix = "spring.shell.interactive",
        name = "enabled",
        havingValue = "true",
        matchIfMissing = true
)
class InteractiveOnlyCommands {

    @Command(
            name = "screen clear",
            description = "Clear the interactive terminal"
    )
    public void clearScreen() {
        // Invoke screen-clearing functionality when a suitable terminal is available.
    }
}
~~~

This condition is evaluated when Spring creates the application context. It works well when the application knows its startup mode from configuration. If the same command bean must exist in both modes, keep the command registered and check execution capability at runtime.

For commands used in scripts or CI, accept all data via arguments/options rather than waiting for additional user input via prompts. Example:

~~~text
report export --period=monthly --output=reports/monthly.csv
~~~

If a command requires confirmation for a dangerous operation, provide an explicit option such as `--confirm=true` or design a separate confirmation step in the workflow. Do not assume a prompt always has a user to respond when running in automation.

## 9. AvailabilityProvider is not the new InteractionMode

Spring Shell 4.x has `Availability` and `AvailabilityProvider` to decide whether a command can run based on current state—for example, whether the user is logged in, connected, or has selected a project.

This is an application runtime condition. It differs from the old `InteractionMode`:

| Mechanism | Condition checked |
|---|---|
| `InteractionMode` in 3.x | Whether the shell is interactive or non-interactive |
| `AvailabilityProvider` in 4.x | Whether the current application state allows the command to run |
| `spring.shell.interactive.enabled` in 4.x | Whether the entire application starts with an interactive or non-interactive runner |

Do not create an `AvailabilityProvider` merely to emulate `InteractionMode`. In 4.x, if the requirement is choosing the execution mode, configure the runner. If the requirement is business state, use availability. If the requirement is registering different commands by configuration, conditionalize the beans or application configuration.

## 10. Checklist for migrating from 3.x to 4.x

When upgrading, review in order:

1. Search for imports of `org.springframework.shell.context.InteractionMode`.
2. Search for the `interactionMode` attribute on `@Command` or `@ShellMethod`.
3. Search for `.interactionMode(...)` calls on `CommandRegistration.Builder`.
4. Classify commands by purpose: REPL commands, automation commands, or shared commands.
5. Select the application-wide mode via `spring.shell.interactive.enabled`.
6. If a command must be registered conditionally, use Spring profiles or `@ConditionalOnProperty`.
7. For automation commands, ensure all required inputs are passed via arguments/options.
8. Verify commands no longer depend on prompts, history, or terminal state when running non-interactively.
9. Test both interactive and non-interactive applications after conversion.

## 11. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Does not compile after upgrading to 4.x | Remaining imports or references to `InteractionMode` | Remove old mode metadata and redesign registration/execution conditions |
| `@Command` reports no `interactionMode` attribute | Using the 4.x annotation API while keeping 3.x configuration | Select application-wide mode or conditionalize the bean |
| `.interactionMode(...)` no longer exists | Using the old `CommandRegistration.Builder` API | Migrate commands to `Command.Builder`/`CommandRegistry` |
| Application still opens a prompt even with command-line arguments | In 4.x interactive mode is enabled by default | Set `spring.shell.interactive.enabled=false` |
| REPL command still appears in batch runs | 4.x registers shared commands for both modes | Use a profile or `@ConditionalOnProperty` if the command must be excluded from batch |
| Automation command hangs waiting for input | Code relies on prompts or interactive input | Pass data via arguments/options and handle missing input explicitly |
| Using AvailabilityProvider to replace InteractionMode | Confusing business state with shell mode | Use the runner for mode, availability for business state |
| Treating a hidden command as secured | Confusing command filtering with authorization | Enforce permissions in the service or target system |

## 12. Hands-on exercise

Suppose a Spring Shell 3.4 application has three commands:

- `clear-screen`: used only in the REPL.
- `report export`: run from a script or process arguments.
- `version`: used in both modes.

Steps:

1. Declare `clear-screen` with `InteractionMode.INTERACTIVE`.
2. Declare `report export` with `InteractionMode.NONINTERACTIVE`.
3. Declare `version` with `InteractionMode.ALL`.
4. Try invoking each command in the interactive and non-interactive runners to observe which commands are available.
5. Migrate the project to Spring Shell 4.x and remove all `InteractionMode` references.
6. Configure non-interactive mode with `spring.shell.interactive.enabled=false`.
7. If you want to exclude `clear-screen` from batch runs, conditionalize the command bean with `@ConditionalOnProperty`.
8. Re-run `report export` in batch and `version` in both modes.

Sample commands:

~~~text
clear-screen
report export --period=monthly --output=reports/monthly.csv
version
~~~

After the exercise, explain why `InteractionMode` was command-level metadata in 3.x, while `spring.shell.interactive.enabled` is an application-wide runner selection in 4.x.

## References

- [Spring Shell 3.4 – InteractionMode API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/context/InteractionMode.html)
- [Spring Shell 3.4 – @Command API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html)
- [Spring Shell 3.4 – CommandRegistration.Builder API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.Builder.html)
- [Spring Shell 3.4 – Execution and Shell Runners](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Spring Shell 4.x – Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 4.0.4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html)
