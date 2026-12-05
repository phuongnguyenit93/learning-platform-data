# Checking Runner Properties, Debugging, and Available Commands by Version

When a Spring Shell application is upgraded or deployed to another environment, the same startup command can produce different results: the application opens a REPL or runs a command and exits, errors show a single line or print a full stack trace, and a built-in command appears in `help` or does not. These differences usually stem from runner configuration, dependencies on the classpath, and changes between major versions.

Spring Shell 3.4.x has three separate runners for interactive, non-interactive, and script modes. Spring Shell 4.x simplifies this to interactive or non-interactive: there is no longer a separate `ScriptShellRunner`, though the non-interactive runner can still receive a script file via the `@/path/file` argument; inside the REPL, users call the built-in `script --file` command. Error diagnostics also changed: 3.4.x provides `stacktrace`, while 4.x uses debug mode to print stack traces immediately when an error occurs in the interactive shell. Therefore, check the version before applying properties or documenting built-in commands.

This article focuses on Spring Shell 3.4.x and 4.x, how to inspect effective configuration, how to distinguish Spring Shell debugging from Spring Boot debugging, and how to verify available commands at runtime.

## Identify the Version Before Checking Configuration

Before changing `application.yml`, determine the actual Spring Shell version packaged in the application. Do not infer the Spring Shell version solely from the Spring Boot version or an online example.

With Maven, inspect the dependency tree:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell
```

With Gradle:

```bash
./gradlew dependencyInsight \
  --dependency spring-shell \
  --configuration runtimeClasspath
```

If the application is already running, the built-in `version` command reports the Spring Shell version. It can be invoked directly in the REPL or passed as a command in non-interactive mode:

```text
shell:> version
```

Module and package names also changed in Spring Shell 4. The migration guide requires upgrading to the latest 3.4.x release before moving to 4.x. Spring Shell 4 is based on Spring Framework 7 and Spring Boot 4 or newer; the legacy `@ShellComponent`, `@ShellMethod`, and `@ShellOption` annotations have been removed. When reviewing an old configuration, read the documentation matching the running major version.

## Runner Differences Between 3.4.x and 4.x

| Aspect | Spring Shell 3.4.x | Spring Shell 4.x |
| --- | --- | --- |
| Interactive runner | `InteractiveShellRunner` | `SystemShellRunner` or `JLineShellRunner` |
| Non-interactive runner | `NonInteractiveShellRunner` | `NonInteractiveShellRunner` |
| Startup script runner | `ScriptShellRunner` | No separate runner; `NonInteractiveShellRunner` supports `@/path/file` arguments |
| Non-interactive configuration | `spring.shell.noninteractive.enabled=true` | `spring.shell.interactive.enabled=false` |
| Interactive configuration | `spring.shell.interactive.enabled=true` | Interactive is enabled by default |
| Script runner configuration | `spring.shell.script.enabled=true` | This runner property no longer exists |
| `InteractionMode` | Present in `ShellContext` | Removed |
| Debug stack trace | Built-in `stacktrace` shows the last error | `spring.shell.debug.enabled=true` prints stack traces immediately on error in interactive mode |

Spring Shell 3.3.x changed defaults compared to 3.2.x: only `NonInteractiveShellRunner` is enabled by default; interactive and script runners must be explicitly enabled. In Spring Shell 4, interactive mode is enabled by default and can be disabled with `spring.shell.interactive.enabled=false` to run commands from process arguments.

## Configuring Runners in Spring Shell 3.4.x

For a 3.4.x application that needs to support a REPL, one-shot commands, and the script runner, you can declare:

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

These three properties control three separate runners:

- `spring.shell.interactive.enabled`: allows `InteractiveShellRunner` to open a REPL.
- `spring.shell.noninteractive.enabled`: allows `NonInteractiveShellRunner` to execute commands passed via process arguments.
- `spring.shell.script.enabled`: allows `ScriptShellRunner` to read scripts from arguments starting with `@`.

`noninteractive.enabled` is enabled by default in 3.4.x. The other two runners are not enabled by default starting from the 3.3.x line. If the application is strictly a batch CLI, keep the interactive runner disabled to prevent a command missing arguments from dropping into an interactive prompt waiting for user input.

Example running a command via process arguments:

```bash
java -jar app.jar artifact list --environment staging
```

Example running a script via `ScriptShellRunner`:

```bash
java -jar app.jar @/opt/app/nightly.shell
```

`ScriptShellRunner` is a startup runner; it is different from the built-in `script` command that users invoke from an open REPL. Do not confuse `spring.shell.script.enabled` with enabling or disabling the built-in `script` command.

## Configuring Runners in Spring Shell 4.x

Spring Shell 4 selects only one shell runner at startup. By default, the application is interactive. To run a command from process arguments and exit, set:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

When using the Spring Shell starter with JLine, the interactive runner is `JLineShellRunner`. If JLine is not on the classpath, Spring Shell uses `SystemShellRunner` based on `java.io.Console`. Non-interactive mode uses `NonInteractiveShellRunner`.

In 4.x:

- `spring.shell.noninteractive.enabled` no longer exists to enable a parallel runner.
- `spring.shell.script.enabled` and a separate `ScriptShellRunner` no longer exist; `NonInteractiveShellRunner` still supports the `@/path/file` argument to run a script at startup.
- `InteractionMode` has been removed; commands are no longer marked individually as interactive-only or non-interactive-only.
- Every command executes in the mode selected by the application at startup.

To run a script at startup in non-interactive mode, pass `@/path/file` to `NonInteractiveShellRunner`. To run a sequence of commands inside an open REPL session, use the built-in `script --file` command. This is a script-execution command inside the shell, not a separate startup runner like `ScriptShellRunner` in 3.4.x.

## Distinguishing Spring Shell Debugging from Spring Boot Debugging

Starting in Spring Shell 4, shell debug mode is enabled via:

```yaml
spring:
  shell:
    debug:
      enabled: true
```

When enabled, Spring Shell prints the stack trace of a command error immediately when the error occurs in interactive mode. This replaces having to run `stacktrace` after a command error in 3.x.

Do not confuse this property with Spring Boot's debug mode:

| Configuration | Effect |
| --- | --- |
| `spring.shell.debug.enabled=true` | Spring Shell 4 prints command error stack traces immediately in the interactive shell |
| `logging.level.org.springframework.shell=DEBUG` | Enables DEBUG logging for Spring Shell loggers |
| Spring Boot `--debug` or `debug=true` | Enables a core set of loggers and Boot's condition evaluation report; does not switch all loggers to DEBUG |

For Spring Shell 3.4.x, the execution documentation uses the built-in `stacktrace` command to view the full most recent exception. To investigate framework behavior, you can enable the logger:

```yaml
logging:
  level:
    org.springframework.shell: DEBUG
```

If console logs interfere with prompts or command output, redirect logs to a file:

```yaml
logging:
  file:
    name: logs/shell.log
```

Or disable console logging with an empty pattern if operational policy requires it:

```yaml
logging:
  pattern:
    console:
```

Spring Boot's `--debug` is helpful for seeing which auto-configuration conditions were applied, but it does not replace `logging.level.org.springframework.shell=DEBUG`. Likewise, DEBUG logging does not replace Spring Shell 4's debug mode when the goal is printing command stack traces directly in the terminal.

### When Should Debug Be Enabled?

- During development or when reproducing a bug: enable debug for detailed stack traces and logs.
- In production: enable only for the time window needed for investigation; check that logs do not contain paths, parameters, or sensitive data.
- In CI: prefer saving logs to pipeline artifacts and keep stdout reserved for output that subsequent steps need to parse.
- When shell output becomes garbled: redirect framework logs to a file rather than printing DEBUG logs to the same stream as the prompt.

## Built-In Commands in Spring Shell 3.4.x

A 3.4.x application typically includes the following built-in commands, depending on dependencies and configuration:

| Command | Purpose |
| --- | --- |
| `help` | Lists commands and views detailed help |
| `clear` | Clears the terminal screen |
| `quit`, `exit` | Exits the REPL and shuts down the application context gracefully |
| `stacktrace` | Prints the stack trace of the most recent exception |
| `script` | Reads and executes commands from a file inside the current shell |
| `history` | Displays or saves command history |
| `completion bash` | Generates a completion script for Bash |
| `version` | Displays the Spring Shell version and configured build info |

The `help` command lists even unavailable commands. Therefore, appearing in `help` does not necessarily mean a command can run immediately; check its availability reason or detailed help.

## Built-In Commands in Spring Shell 4.x

Spring Shell 4 changes the list and behavior of several commands:

| Command | Status in 4.x | Notes |
| --- | --- | --- |
| `help` | Present | Lists commands; `help <command>` shows details; commands also support `-h`/`--help` |
| `clear` | Present | Clears the screen |
| `quit`, `exit` | Present | Exits the interactive shell |
| `version` | Present | Displays the Spring Shell version |
| `script` | Present | Use `script --file <path>` to run a file |
| `history` | Present with JLine | Command belongs to `spring-shell-jline`; core-only does not pull in JLine by default |
| `stacktrace` | Removed | Use `spring.shell.debug.enabled=true` to print stack traces immediately on error in interactive mode |
| `completion` | Removed | Command to generate Bash completion scripts was removed; internal Spring Shell completion providers remain a separate feature |

In Spring Shell 4, `spring-shell-core` no longer depends on JLine. If you need line editing, JLine history, or the built-in `history` command, add the `spring-shell-jline` module or the appropriate starter. Do not conclude `history` was removed solely because the reference built-in index omits it; check the classpath and `help` in the actual application.

### `script` Syntax Changes

Spring Shell 3.4.x uses the `script` command with a local file as an argument. In Spring Shell 4, the script file is passed via the `--file` option and can use a filesystem path or a Spring resource:

```text
shell:> script --file /opt/app/nightly.shell
shell:> script --file classpath:scripts/seed.shell
shell:> script --file file:/opt/app/nightly.shell
```

The file contains one command per line; lines starting with `//` are treated as comments. When upgrading automation scripts from 3.4 to 4.x, update the invocation syntax and re-verify command ordering, output, and exit status.

## Using `help` to Check Available Commands

`help` is the fastest runtime check after startup:

```text
shell:> help
shell:> help version
shell:> help script
shell:> help artifact import
```

In 3.4.x, `help <command>` displays the name, synopsis, options, data types, whether options are required, and default values. The help list is grouped by command group; you can switch to a flat format with:

```yaml
spring:
  shell:
    command:
      help:
        grouping-mode: flat
```

List and detail templates can be customized via `spring.shell.command.help.commands-template` and `spring.shell.command.help.command-template`. Template variables contain the command name, aliases, description, parameters, and availability status.

In 4.x, commands can also display short help directly:

```text
shell:> artifact import --help
shell:> artifact import -h
```

This is a way to verify a command is registered and inspect its options without executing business logic. If a command does not appear, check the version, dependencies, command scanning/registration, and its corresponding `enabled` property.

## Enabling or Disabling Built-In Commands

In Spring Shell 3.4.x, built-in commands are created by auto-configuration when no replacement bean exists and properties allow it. A command can be disabled with `spring.shell.command.<command>.enabled=false`.

Example:

```yaml
spring:
  shell:
    command:
      help:
        enabled: true
      clear:
        enabled: true
      history:
        enabled: false
      stacktrace:
        enabled: true
      version:
        enabled: true
```

Command properties and history persistence properties are two separate groups. `spring.shell.command.history.enabled=false` disables the `history` command; `spring.shell.history.enabled=false` disables saving history to disk. Disabling one does not automatically disable the other.

In Spring Shell 4, commands still have corresponding enable properties, except `quit` has a special rule. In non-interactive mode, setting `spring.shell.command.quit.enabled=false` removes the command from the registry and from `help` output. In the interactive shell, `quit`/`exit` still work so users can exit even if this property is set to false.

Do not disable `help` or `quit` just to shorten the command list if operators still need a way to discover commands or exit the REPL. If replacing a built-in command with a custom implementation, check bean overrides and command names to avoid duplicate registrations.

## Configuring History and File Storage Location

In 3.4.x, history is saved to a log file by default. It can be configured as:

```yaml
spring:
  application:
    name: inventory-shell
  shell:
    history:
      enabled: true
      name: inventory-history.log
    config:
      location: "{userconfig}/inventory-shell"
```

- `spring.shell.history.enabled` enables or disables saving history.
- `spring.shell.history.name` sets the history filename.
- `spring.shell.config.location` specifies the config/history directory; `{userconfig}` represents the user's shared configuration directory.
- If no custom filename is set, the default name is derived from `spring.application.name`, or `spring-shell.log`.

In 4.x, history relies on JLine. `spring-shell-core` does not include JLine on the classpath by default; use `spring-shell-jline` if you want the history command and JLine-provided history features. Verify write permissions on the config directory when running as a service user or inside a container.

History can contain command arguments. Do not pass passwords, access tokens, private keys, or secrets on the command line if the shell may record history. For sensitive data, use a secure input mechanism or secret provider rather than passing secrets directly in commands.

## Step-by-Step Procedure to Check Version and Built-In Commands

A short diagnostic procedure when a developer machine behaves differently from CI:

1. Run `mvn dependency:tree` or `gradle dependencyInsight` to determine the exact Spring Shell runtime version.
2. Run `version` to confirm the version inside the running artifact.
3. Run `help` to view the list of commands registered at runtime.
4. Run `help <command>` or `<command> --help` to verify options and descriptions.
5. Match runner properties to the major version: 3.4.x uses three runners; 4.x selects only interactive/non-interactive.
6. When errors occur: 3.4.x uses `stacktrace`; 4.x enables `spring.shell.debug.enabled` in environments under investigation.
7. If `history` is missing, check `spring-shell-jline` and `spring.shell.command.history.enabled`.
8. If `completion bash` is missing, check the major version; this completion-script generation command was removed in 4.x, though internal completion providers can still be used.
9. Check `spring.shell.history.enabled` and the config directory if history is not being saved.

Version-specific configurations should be separated into profiles rather than kept in a single shared file with every property:

```yaml
# application-shell-3.yml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
```

```yaml
# application-shell-4.yml
spring:
  shell:
    interactive:
      enabled: true
    debug:
      enabled: false
```

Do not reuse a 3.4.x configuration file verbatim for 4.x. Old properties may be ignored because they no longer have matching bindings, causing the application to start successfully while behaving differently than expected.

## Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| 3.4.x does not open REPL | `InteractiveShellRunner` is not enabled | Set `spring.shell.interactive.enabled=true` |
| 3.4.x does not run `@/script` | `ScriptShellRunner` is not enabled | Set `spring.shell.script.enabled=true` |
| 3.4.x runs non-interactively unexpectedly | Non-interactive runner is enabled and receives command args | Check `spring.shell.noninteractive.enabled` and how the process is invoked |
| 4.x does not open REPL | `spring.shell.interactive.enabled=false` | Set back to `true` or remove the property to use the default |
| 4.x ignores `spring.shell.script.enabled` | 4.x no longer has `ScriptShellRunner` | Call built-in `script --file` inside the shell |
| No `stacktrace` in 4.x | Command was removed | Enable `spring.shell.debug.enabled=true` when stack traces are needed |
| No `completion bash` in 4.x | Built-in completion command was removed | Configure external Bash/Zsh completion |
| `history` not found in 4.x | Missing `spring-shell-jline` or command disabled | Add the JLine module and check `help`/properties |
| `history` exists but file is not written | History persistence disabled or directory not writable | Check `spring.shell.history.enabled`, `name`, and `config.location` |
| `--debug` does not print command stack trace | Confusing Spring Boot debug with Spring Shell debug | Use `spring.shell.debug.enabled` in 4.x or `stacktrace` in 3.4.x |
| `help` missing custom command | Bean not scanned/registered or profile inactive | Check command registration and runtime profile |
| `help` shows command but execution is rejected | Command is unavailable | Inspect availability reason and application state |
| `quit` still works even when disabled in 4.x | Interactive shell always keeps an exit path | This is intentional interactive shell behavior |

## Testing Configuration Before Release

Do not only verify that the application starts successfully. Verify actual behavior per version:

| Case | Verification |
| --- | --- |
| 3.4.x interactive | REPL appears and accepts multiple commands |
| 3.4.x non-interactive | A command passed via process args runs and the application exits |
| 3.4.x script runner | `@/path/file` runs the script when `spring.shell.script.enabled=true` |
| 4.x interactive | REPL is enabled by default |
| 4.x non-interactive | `spring.shell.interactive.enabled=false` runs a command from args and exits |
| Built-in help | Command list matches configured dependencies and properties |
| Debug 3.4.x | Command error shows a concise message and `stacktrace` prints details |
| Debug 4.x | Enabling debug mode prints the stack trace immediately after an error in the interactive shell |
| History | Command history is saved to the expected file or omitted per policy |
| JLine | History and line editing work when the JLine module is present |
| Version | `version` reports the right Spring Shell version in the release artifact |
| Disabled built-in command | Command does not appear/register per property, except the `quit` rule in interactive 4.x |

Run smoke tests on the actual JAR or container image to be released. Unit testing configuration beans does not prove that the right runner is chosen when `ApplicationRunner` handles real process arguments.

## Version-Aware Operational Workflow

1. Determine the Spring Shell version from the dependency tree and the `version` command.
2. Choose runner properties matching the major version; do not carry 3.4's `script.enabled` over to 4.x.
3. Decide whether JLine is needed, especially for history and terminal line editing in 4.x.
4. Choose the debugging approach: `stacktrace`/DEBUG loggers in 3.4.x; `spring.shell.debug.enabled` in 4.x.
5. Use `help` to verify registered built-in and business commands.
6. Disable built-in commands with `spring.shell.command.<name>.enabled` only for clear operational reasons.
7. Configure history location and retention policy while avoiding writing secrets to history.
8. Run smoke tests for interactive, non-interactive, script, error handling, and shutdown before release.

When inspecting Spring Shell configuration, version is the starting point for understanding runners, debugging, and built-in commands. Spring Shell 3.4.x still has three runners and `stacktrace`/`completion`; Spring Shell 4.x defaults to interactive, uses debug mode for stack traces, and changes how scripts run. Combining dependency inspection, `version`, `help`, and testing against the actual artifact catches stale configuration or missing dependencies early before putting the CLI into operation.

## References

- [Execution – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Shell Context – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/shellcontext.html)
- [Help – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/help.html)
- [Stacktrace – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/stacktrace.html)
- [History – Spring Shell 3.3](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/history.html)
- [Script – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/script.html)
- [ScriptShellRunner API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/ScriptShellRunner.html)
- [Logging – Spring Shell 3.4.2](https://docs.spring.io/spring-shell/reference/3.4/customization/logging.html)
- [StandardCommandsAutoConfiguration API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/boot/StandardCommandsAutoConfiguration.html)
- [Execution – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/execution.html)
- [Built-In Commands – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/commands/builtin/index.html)
- [Help – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/commands/builtin/help.html)
- [Script – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [NonInteractiveShellRunner API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Exit – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/commands/builtin/exit.html)
- [Version – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/commands/builtin/version.html)
- [Spring Shell v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
