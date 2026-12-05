# Checking Runners, Interactive Defaults, and Changed InteractionMode APIs

## 1. Runners Determine How the Application Executes

Spring Shell has two main execution modes:

- **Interactive mode:** the application opens a REPL, displays a prompt, and waits for the user to enter multiple commands in the same session.
- **Non-interactive mode:** the application accepts a command from process arguments, executes that command, and exits. This mode is suited for scripts, CI/CD, and automation.

Spring Shell implements these two flows using `InteractiveShellRunner` and `NonInteractiveShellRunner`. Runners are launched by Spring Boot after the application context has been created. Each runner has a distinct responsibility: the interactive runner manages the terminal loop; the non-interactive runner turns process arguments into a single command invocation.

When upgrading Spring Shell, check which runners are enabled by default. An application might still compile and register commands properly while its startup behavior changes: previously running a command and exiting, after upgrading it opens a prompt and waits for input; or conversely, the application exits immediately instead of opening the REPL.

## 2. The Two Execution Modes and Use Cases

| Criterion | Interactive | Non-interactive |
|---|---|---|
| How to start | Run the application and open a prompt | Pass the command after the JAR name or via process arguments |
| Lifecycle | Continues until the user exits or the process stops | Executes one command and terminates |
| Input | Can prompt for additional input via terminal | Should receive all data from options, arguments, or configuration |
| Output | Includes prompt, help, messages, and results across multiple commands | Output of a single execution, often redirected or piped |
| Best suited for | Manual operator work, multi-step tools | Scripts, schedulers, CI/CD, container jobs |
| Primary risk | Unexpected prompts or actions requiring user confirmation | Missing options causing command failure or unexpected input waits |

Do not view the two modes as merely display styles. They affect process lifecycle, how input is collected, how scripts retrieve exit status, and whether the application stays open waiting for a user.

## 3. Runner Defaults Changed Between Spring Shell 3.4 and 4.x

A critical migration detail is that the default activation of the interactive runner changed:

| Version | Interactive default | To run commands from process arguments |
|---|---|---|
| Spring Shell 3.4.x | Disabled by default configuration; non-interactive runner handles the command line | Use default or explicitly set `spring.shell.interactive.enabled=false` |
| Spring Shell 4.0.x | Enabled by default configuration | Set `spring.shell.interactive.enabled=false` to disable the REPL and use the non-interactive runner |

With Spring Shell 3.4.x, enable the REPL with:

~~~properties
spring.shell.interactive.enabled=true
~~~

With Spring Shell 4.0.x, if you need to execute a command and exit, set:

~~~properties
spring.shell.interactive.enabled=false
~~~

Do not rely on a major version's default when deploying. Set the property explicitly according to each artifact's or environment's purpose, especially for automated scripts.

## 4. Running Interactive Mode After Upgrading

In Spring Shell 3.4.x, if the interactive runner is not enabled, the application may start and exit without opening the REPL. Enable it via property:

~~~bash
java -jar build-cli.jar --spring.shell.interactive.enabled=true
~~~

Or set it in `application.properties`:

~~~properties
spring.shell.interactive.enabled=true
~~~

In Spring Shell 4.0.x, interactive mode is enabled by default. It can be started with:

~~~bash
java -jar build-cli.jar
~~~

If a profile or external configuration file disabled interactive mode, re-enable it explicitly:

~~~bash
java -jar build-cli.jar --spring.shell.interactive.enabled=true
~~~

When the REPL is active, users can run multiple commands in sequence, inspect help, and use terminal features. Commands that need to read additional input can use terminal APIs in this mode.

## 5. Running Non-Interactive Mode from Process Arguments

With Spring Shell 3.4.x, the non-interactive runner is used for commands passed from the command line. Example:

~~~bash
java -jar build-cli.jar project status
~~~

With Spring Shell 4.0.x, interactive mode is enabled by default. When you want to execute a command from process arguments and exit, disable the interactive runner:

~~~bash
java -jar build-cli.jar --spring.shell.interactive.enabled=false project status
~~~

Options for the command can be passed after the command name:

~~~bash
java -jar build-cli.jar --spring.shell.interactive.enabled=false project list --owner=team-a
~~~

Spring Boot properties should be placed before the command part so they are processed as application configuration. When wrapping in scripts, preserve argument order and test with the exact OS shell users will run.

## 6. Configuring Runners with Application Properties and Environment Variables

`spring.shell.interactive.enabled` is the property controlling the interactive runner. It can be configured via files, environment variables, system properties, or Spring Boot command-line properties.

In `application.yml`:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

Via environment variable:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false java -jar build-cli.jar project status
~~~

In PowerShell:

~~~powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar .\build-cli.jar project status
~~~

Via JVM system property:

~~~bash
java -Dspring.shell.interactive.enabled=false -jar build-cli.jar project status
~~~

Properties passed with `-D` must precede `-jar`. Spring Boot `--...` properties are placed after the JAR name. Choose one consistent configuration style in deployment scripts to avoid multiple sources overriding one another.

## 7. Separate Configuration by Environment

An application might use a REPL in development while running non-interactively in production jobs. Use profiles to express intent:

`application-dev.yml`:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
~~~

`application-ci.yml`:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

Activate a profile at runtime:

~~~bash
java -jar build-cli.jar --spring.profiles.active=ci project status
~~~

With Spring Shell 4.0.x, setting false in the `ci` profile guarantees the REPL does not open and the non-interactive runner can process commands. With Spring Shell 3.4.x, the `dev` profile explicitly enables the REPL; CI configuration can keep the non-interactive default or set false to document intent.

Do not share one default profile across developer machines and pipelines if the two environments have different runner requirements. A production profile could be activated automatically on a host and inadvertently put an admin terminal session into an unintended mode.

## 8. InteractionMode in Spring Shell 3.x

In Spring Shell 3.x, `InteractionMode` allowed attaching interactivity requirements to command metadata. Common values were:

| Value | Meaning |
|---|---|
| `ALL` | Command can be used in both modes. |
| `INTERACTIVE` | Command is only for interactive REPL sessions. |
| `NONINTERACTIVE` | Command is intended for single invocations from process arguments or automation. |

Examples of design intent:

- `wizard setup` needs prompts, selections, and multi-step navigation, so it fits interactive mode only.
- `project status --id=...` receives all input through options, so it fits non-interactive mode.
- `project list` can be used in both REPL and scripts, so it fits `ALL`.

In Spring Shell 3.x, `InteractionMode` could appear in legacy annotations or programmatic `CommandRegistration` metadata depending on the registration model. It acts as a command-level filter describing which runner types are allowed to execute the command.

## 9. InteractionMode Removed in Spring Shell 4

Spring Shell 4 removes the `InteractionMode` API. Commands are no longer tagged as `INTERACTIVE`, `NONINTERACTIVE`, or `ALL` in registration. Runner selection is moved to application configuration.

| Spring Shell 3.x | Spring Shell 4.x |
|---|---|
| Commands could declare `InteractionMode` | No `InteractionMode` API remains |
| Runner and command metadata jointly determined eligibility | Runner properties determine the process mode |
| Commands could be classified as interactive/non-interactive | Command registration is independent of runner mode |
| A command could be restricted to one runner type | Must design commands and guard input by environment explicitly |

Do not try to keep importing `InteractionMode` by re-adding old dependencies. The API was removed from Spring Shell 4; old dependencies can cause version conflicts and will not restore compatible behavior.

## 10. Replacing InteractionMode-Based Command Classification

When migrating to Spring Shell 4, classify commands by input requirements and side effects instead of trying to recreate the old enum.

**Commands receiving all data from parameters:** can run in both REPL and non-interactive mode. Example:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommands {

@Command(name = "project status", description = "Show project status")
public String status(@Option(longName = "id", required = true) String projectId) {
    return projectService.status(projectId);
}
}
~~~

**Commands requiring prompts:** check the runner mode or an application-managed interactive setting before reading from the terminal. In non-interactive mode, require callers to pass necessary options and return a clear error if missing.

~~~java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ProjectWizardCommands {

@Command(name = "project wizard", description = "Configure project in multiple steps")
public String wizard(CommandContext context) {
    if (!interactiveAllowed) {
        throw new IllegalStateException(
                "This command requires an interactive session; run it in the REPL");
    }
    return runWizard(context.getTerminal());
}
}
~~~

`interactiveAllowed` is an injected application configuration setting; `runWizard(...)` is the input logic using the current terminal. This example illustrates the boundary to guard, not a built-in replacement API for `InteractionMode`.

If an operation supports both usage styles, you can split it into an interactive command and an automation command sharing the same business service. For example, `project wizard` gathers input and calls the service; `project create --name ... --profile ...` accepts full parameters and calls the same service. This keeps script contracts clear.

## 11. Ensure Commands Do Not Accidentally Prompt in Automation

A command might work in the REPL yet hang in CI because `LineReader.readLine(...)` is waiting for input. During migration, audit every place using:

- `LineReader.readLine(...)` or `Terminal.reader().read()`.
- Components requiring confirmation or item selection.
- Multi-step wizards or `ComponentFlow`.
- Reading passwords, tokens, or secrets from the terminal.
- Waiting for keystrokes or confirmation before writing data.

For each command, define its non-interactive behavior. For instance, a delete command can require `--yes` in automation instead of prompting for confirmation. Without `--yes`, the command must reject before mutating and return an appropriate message.

Do not treat the existence of a terminal bean as proof that a human is typing. A terminal may be attached to a pipe or redirected input. Runner mode and application configuration must determine behavior.

## 12. Check Command-Line Arguments and Spring Boot Properties

When running non-interactively, Spring Shell receives the command name and argument tokens from the process. At the same time, Spring Boot reads arguments formatted as `--property=value` as application properties. Check ordering and separation in wrapper scripts so runner properties are not mistaken for command tokens.

Example running Spring Shell 4:

~~~bash
java -jar build-cli.jar \
  --spring.shell.interactive.enabled=false \
  project status --id=demo
~~~

In scripts, do not concatenate the whole command into a single string where the shell might split tokens incorrectly. In Bash, use an argument array; in PowerShell, pass each argument individually or use splatting to avoid quoting bugs when values contain spaces.

If a command accepts strings with spaces, also test:

~~~bash
java -jar build-cli.jar --spring.shell.interactive.enabled=false project create --name "demo project"
~~~

Test with the exact wrapper script users will run; typing a command directly in a terminal does not guarantee a CI script passes arguments identically.

## 13. Runner Mode and Exit Status

Non-interactive mode is typically used by scripts, so exit status is part of the contract. During migration, verify:

- Successful commands return a success exit status.
- Validation failures return an appropriate error status.
- System errors map to a non-zero exit status.
- Unavailable commands are not mistaken for successful execution.
- Rejected prompts in non-interactive mode also return an appropriate status to callers.

Spring Shell 4 changes several result and exception handling APIs compared to 3.x. If the application used `CommandExceptionResolver`, `CommandHandlingResult`, or `CommandExitCode`, migrate per the migration guide to `ExitStatusExceptionMapper` and `ExitStatus`. Test exit status by running the executable JAR as a child process and reading the real exit code, rather than only asserting text on the shell screen.

## 14. Testing Runners After Migration

Build a test matrix for each version and launch style:

| Version | Configuration | Launch style | Expected result |
|---|---|---|---|
| 3.4.x | Default | Start with no command | Does not auto-start REPL under this configuration's default. |
| 3.4.x | `interactive.enabled=true` | Start with no command | Opens REPL and displays prompt. |
| 3.4.x | Non-interactive | Pass `project status` | Executes command and terminates. |
| 4.0.x | Default | Start with no command | Opens REPL. |
| 4.0.x | Default | Pass command in process arguments | Interactive runner remains enabled; does not rely on args to auto-disable REPL. |
| 4.0.x | `interactive.enabled=false` | Pass command in process arguments | Executes command and terminates. |
| 4.0.x | `interactive.enabled=false` | Command missing required option | Returns clear error without waiting for prompt. |

Beyond runner tests, verify:

1. Help and completion in the REPL.
2. Key commands running via the non-interactive runner.
3. Prompt-requiring commands being blocked or reporting clear errors in automation.
4. Scripts receiving accurate stdout/stderr and exit status.
5. Properties from profiles, environment variables, and command line overriding in the right order.
6. Command aliases, options, and arguments not changing unexpectedly.
7. The application exiting after non-interactive commands without leftover threads or runners keeping the process alive unexpectedly.

`@ShellTest` and `ShellTestClient` are useful for testing commands inside the shell context. However, to verify runner and process exit behavior, include smoke tests launching the real JAR with `ProcessBuilder` or OS test scripts.

## 15. Common Upgrade Errors

**Upgraded to 4.x and scripts open the REPL:** the interactive runner is enabled by default. Set `spring.shell.interactive.enabled=false` for automation processes.

**Upgraded to 3.4 and no prompt appears:** the interactive runner is not enabled. Set `spring.shell.interactive.enabled=true` for environments needing a REPL.

**Keeping `InteractionMode` in 4.x code:** the API has been removed. Remove old metadata and move the decision to runner/configuration.

**Assuming commands auto-detect a TTY:** a terminal object does not guarantee interactive user input. Use runner mode or explicit configuration.

**Automation command calls `readLine()`:** scripts can hang. Require options/arguments or split out interactive commands.

**Placing properties in the wrong position in the invocation:** Spring Boot fails to pick up properties as expected or the shell passes wrong tokens to commands. Test the real command line with wrapper scripts.

**Testing output only, skipping exit codes:** scripts may continue even when a command fails. Run the JAR as a process and verify the exit code.

**Using one profile for all environments:** runner mode may not fit both local REPL usage and CI automation. Separate configuration by environment.

## 16. Migration Workflow and Release Checklist

1. Inventory uses of `InteractionMode`, runners, prompts, and terminal readers.
2. Record current startup behavior on 3.x: with args, without args, and with property overrides.
3. Convert prompt-based commands to commands with explicit guards; add options for automation.
4. Remove `InteractionMode` when upgrading to 4.x and move runner decisions to `spring.shell.interactive.enabled`.
5. Explicitly configure runners for dev, production, CI, and wrapper scripts.
6. Migrate exception/exit mappings if using old APIs.
7. Run the test matrix for interactive and non-interactive modes.
8. Run the executable JAR from a clean terminal and verify the process exits promptly.
9. Verify stdout, stderr, and exit status using real scripts.
10. Update operations docs, run commands, and user examples.

Checklist:

- [ ] Verified the default runner of the exact target Spring Shell version.
- [ ] Set `spring.shell.interactive.enabled` explicitly per environment.
- [ ] No references to `InteractionMode` remain in 4.x source code.
- [ ] Commands requiring prompts cannot be invoked outside interactive mode.
- [ ] Automation commands receive all required data via options/arguments.
- [ ] Scripts pass properties and command arguments in the right order.
- [ ] Exit status is tested on a real OS process.
- [ ] REPL, help, and completion still work in interactive mode.
- [ ] Non-interactive commands terminate the process upon completion.
- [ ] Deployment documentation reflects how to enable/disable the REPL.

## Conclusion

When upgrading Spring Shell from 3.x to 4.x, re-verify both runner defaults and the `InteractionMode` API. Spring Shell 3.4 favors the non-interactive runner by default; opening the REPL requires `spring.shell.interactive.enabled=true`. Spring Shell 4 enables interactive mode by default; running commands from process arguments requires setting this property to `false`. Per-command `InteractionMode` has been removed, so applications move mode selection to runner configuration and guard prompt-dependent commands themselves. Test REPL, scripts, process exits, and environment-specific configs before releasing.

## References

- [Spring Shell 3.4.3 – Execution](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Spring Shell 3.4.3 – Command Registration](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html)
- [Spring Shell 3.4.3 API – ShellMethod](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/ShellMethod.html)
- [Spring Shell 3.4.3 API – CommandRegistration](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.html)
- [Spring Shell 4.0.4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.0 – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Boot 4.0 – Externalized Configuration](https://docs.spring.io/spring-boot/4.0/reference/features/external-config.html)
