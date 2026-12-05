# The `clear`, `exit`, and `version` Commands Across Runtime Environments

Spring Shell provides several built-in commands for users to control a session and inspect runtime information. Three common ones are `clear`, `exit`, and `version`. They serve distinct purposes: `clear` clears the terminal screen, `exit` terminates the interactive shell loop, and `version` displays the Spring Shell version in use.

When building a CLI, you must understand whether the runtime environment is interactive or non-interactive. A command that is useful at a prompt may make no sense when running a single command from a script or CI. This article explains how to use these three commands, configure enabling/disabling, distinguish Spring Shell commands from OS commands, and verify behavior in each environment.

## 1. The Three Built-In Commands and Their Purposes

| Spring Shell Command | Effect | Suitable context |
|---|---|---|
| `clear` | Clears the terminal screen and moves the prompt to the top-left corner | Interactive session with a terminal |
| `exit` | Alias of `quit`, terminates the interactive shell loop | When the user wants to leave the REPL |
| `quit` | Requests the shell to terminate the interactive loop | Equivalent to `exit` |
| `version` | Displays the current Spring Shell version | Interactive or non-interactive |

These commands belong to Spring Shell's built-in commands group. When the application uses standard commands configuration, users can inspect them with `help` and view detailed descriptions with `help clear`, `help quit`, or `help version`.

Example:

```text
shell:>help

Built-In Commands
    clear: Clear the terminal screen
    help: Display help about available commands
    quit, exit: Exit the shell
    version: Show version info
```

The actual list depends on the version, dependencies, and application configuration. Additional commands such as `script`, `history`, `stacktrace`, or other built-in commands may also appear.

## 2. Distinguishing Interactive and Non-Interactive Modes

Spring Shell has two main execution modes:

- **Interactive mode:** the application opens a REPL (Read-Eval-Print Loop) session. Users enter multiple commands at the prompt until the session ends.
- **Non-interactive mode:** the application receives one command from process arguments, executes that command, and finishes the run. This mode suits scripts, automation, and CI.

In Spring Shell 4.x, interactive mode is enabled by default, even when the process is launched with command-line arguments. To execute a command from process arguments, set `spring.shell.interactive.enabled=false`.

Example non-interactive configuration in `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

You can then invoke a command from the terminal:

```bash
java -jar catalog-cli.jar version
```

If interactive mode is not disabled, passing `version` after the JAR name does not guarantee the command executes immediately; the application may open the interactive prompt under default configuration.

### Meaning of the Three Commands in Each Mode

| Command | Interactive | Non-interactive |
|---|---|---|
| `clear` | Useful for cleaning the screen between operations | Usually meaningless when output is redirected or run once |
| `exit` / `quit` | Ends the shell loop so the user leaves the prompt | Unnecessary because the runner completes after the command |
| `version` | Shows version info directly inside the session | Can run as a standalone command and return output to scripts |

Do not use `exit` as the final step in every script. In non-interactive mode, the process is governed by the runner and application lifecycle; let the command finish through that mechanism.

## 3. Using `clear` to Clear the Terminal Screen

Spring Shell's `clear` command clears the screen and places the prompt at the top-left corner. It helps users start a new operation with a cleaner screen, especially after viewing a large table or long output.

Example in an interactive session:

```text
shell:>report-list
ID       NAME                 STATUS
101      Monthly report       READY
102      Quarterly report     READY
103      Annual report        PROCESSING

shell:>clear
```

After running `clear`, the previously displayed content is cleared from the terminal screen and the prompt appears at the top of the screen.

### Distinguishing Spring Shell's `clear` from OS Commands

The same word can be interpreted by different layers:

| Where entered | Common command | Handling component |
|---|---|---|
| Spring Shell prompt | `clear` | Spring Shell built-in command |
| Bash or POSIX shell | `clear` | OS terminal environment command/utility |
| PowerShell | `Clear-Host` or alias `clear` | PowerShell cmdlet |
| Windows `cmd.exe` | `cls` | Built-in `cmd.exe` command |

While at the Spring Shell prompt, `clear` is dispatched to Spring Shell's command registry. Once you have exited back to the OS terminal, the same character string may be handled by the OS shell.

### When Is `clear` Inappropriate?

In non-interactive mode, output is typically written to stdout, log files, or pipelines. Clearing the screen does not help readers of an output file and may discard content a script needs to capture. Therefore, automation commands should print structured results and keep stdout predictable instead of invoking `clear` mid-stream.

If a terminal does not support screen control sequences as expected, check the terminal type, terminal emulator, and JLine configuration. Do not assume `clear` can clear every console window or redirected output file.

## 4. Using `exit` or `quit` to End an Interactive Session

In Spring Shell, `quit` is the built-in command that asks the interactive shell loop to terminate. `exit` is an alias of `quit`, so both invocations serve the same purpose:

```text
shell:>quit
```

or:

```text
shell:>exit
```

When the user invokes either command, Spring Shell exits the interactive loop. If no other component keeps the process alive, the application terminates following its normal runtime lifecycle.

### Ending the Shell Loop vs. Closing the Spring ApplicationContext

These two actions are related but distinct:

- `quit` / `exit` terminates the interactive shell loop.
- `spring.shell.context.close=true` instructs Spring Shell to close the `ApplicationContext` after the shell finishes executing.

`spring.shell.context.close` is not enabled by default. It can be configured as:

```yaml
spring:
  shell:
    context:
      close: true
```

This setting is useful when the application has background threads or schedulers that keep the JVM alive after the shell loop terminates. If the application intentionally keeps background tasks running after a shell session, evaluate that lifecycle before enabling automatic context closing.

### `quit.enabled` in Non-Interactive Mode

In non-interactive mode, you can exclude the `quit` command from the command registry and help with the configuration:

```yaml
spring:
  shell:
    command:
      quit:
        enabled: false
```

This property only takes effect in non-interactive mode. In interactive mode, typing `quit` or `exit` still ends the shell loop; the command remains in help so users always have a way to leave the session.

## 5. Using `version` to Check the Spring Shell Version

The built-in `version` command shows the current Spring Shell version used by the application.

In interactive mode:

```text
shell:>version
Spring Shell 4.0.4
```

In non-interactive mode:

```bash
java -jar catalog-cli.jar version
```

Exact output depends on the library version and metadata present in the artifact. The `version` command is not equivalent to a command showing the Java version or Spring Boot version. If full runtime diagnostics are needed, add an application-specific environment info command.

### Build Metadata and Git Metadata

Spring Shell can pick up `BuildProperties` and `GitProperties` provided by Spring Boot. When these metadata beans exist and the corresponding fields are enabled, the version command can also show build or Git information such as:

- Artifact name, group, or build name.
- Build version and build timestamp.
- Git branch.
- Git commit ID or short commit ID.
- Commit timestamp.

Example configuration selecting several metadata fields:

```yaml
spring:
  shell:
    command:
      version:
        enabled: true
        show-build-version: true
        show-build-time: true
        show-git-branch: true
        show-git-short-commit-id: true
```

These properties only produce data when the application supplies the corresponding metadata. If `BuildProperties` or `GitProperties` does not exist, enabling the display flags will not synthesize build/Git info.

### If You Need the Application's Own Product Version

Do not assume built-in `version` is the CLI's business or release version. If you want to display a stable product version, you can:

1. Generate build metadata in the packaging pipeline and provide `BuildProperties`.
2. Define a custom property such as `app.version` from the build configuration.
3. Create a custom command, such as `app-version` or `about`, to display the application version alongside selected runtime details.

Example simple command reading the application version from configuration:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ApplicationInfoCommands {

    private final String applicationVersion;

    public ApplicationInfoCommands(
            @Value("${app.version:unknown}") String applicationVersion) {
        this.applicationVersion = applicationVersion;
    }

    @Command(name = "app-version", description = "Show the application version")
    public String version() {
        return "Catalog CLI " + applicationVersion;
    }
}
```

The property can be placed in `application.yml` or injected by the build pipeline:

```yaml
app:
  version: 1.4.2
```

In production systems, source the version from a single build origin so the output of `app-version`, the manifest, and the artifact never drift apart.

## 6. Enabling or Disabling Built-In Commands

The standard commands `clear` and `version` can be controlled via their respective properties. Under Spring Shell 4.x auto-configuration, they are enabled when the property is omitted; they can be explicitly disabled in `application.yml`.

Example disabling `clear` and `version`:

```yaml
spring:
  shell:
    command:
      clear:
        enabled: false
      version:
        enabled: false
```

Commonly used properties:

| Property | Effect |
|---|---|
| `spring.shell.command.clear.enabled` | Enables/disables built-in `clear` |
| `spring.shell.command.version.enabled` | Enables/disables built-in `version` |
| `spring.shell.command.quit.enabled` | Can exclude `quit` from the registry in non-interactive mode; does not disable `exit`/`quit` in interactive mode |
| `spring.shell.interactive.enabled` | Selects interactive or non-interactive runner |
| `spring.shell.context.close` | Requests closing ApplicationContext after the shell completes |

Do not disable a command solely because its name matches an OS command. Before changing configuration, determine whether users are typing at the Spring Shell prompt or in the OS terminal.

## 7. Environment-Specific Configuration Examples

### Interactive Development Environment

The goal is to let developers use the prompt, clear the screen, check the version, and exit the session easily:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    command:
      clear:
        enabled: true
      version:
        enabled: true
```

Launch:

```bash
java -jar catalog-cli.jar
```

Then try:

```text
shell:>version
shell:>clear
shell:>quit
```

### Script or CI Environment

The goal is to run a command once, capture its output, and let the process exit:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    context:
      close: true
    command:
      version:
        enabled: true
      quit:
        enabled: false
```

Invoke the command:

```bash
java -jar catalog-cli.jar version
```

In this environment, `version` is useful for verifying which artifact is deployed. `clear` is usually unnecessary because output may be redirected to logs or pipelines; `quit` is unnecessary to terminate a non-interactive command.

## 8. Verifying Behavior Upon Deployment

Do not only check that commands appear in `help`. Confirm that commands work in the exact mode and terminal the application will use.

| Check | How to perform | Expected verification |
|---|---|---|
| Built-in commands registered | Run `help` | `clear`, `quit`/`exit`, and `version` appear per configuration |
| Command details | Run `help clear`, `help quit`, `help version` | Descriptions match current behavior |
| Clear in terminal | Run `clear` at the interactive prompt | Screen is cleared and prompt resets |
| Exit alias | Run `quit` and `exit` in separate test sessions | Both terminate the interactive loop |
| Context close | Enable `spring.shell.context.close=true`, exit shell | ApplicationContext is requested to close after the shell completes |
| Version | Run `version` | Displays the expected Spring Shell version |
| Build/Git metadata | Enable `show-*` fields and package metadata | Only fields with available metadata are displayed |
| Non-interactive | Set `interactive.enabled=false`, run `version` from process args | Command executes once and the runner completes |
| Disable built-ins | Set `clear.enabled=false` or `version.enabled=false` | Corresponding command is no longer in registry/help |

If `version` does not display build metadata, check whether the artifact generates `BuildProperties` or `GitProperties` and whether `show-*` properties are properly enabled. If `exit` still works despite `quit.enabled=false`, confirm whether the application is running in interactive mode; that property does not disable exiting the interactive shell.

## 9. Common Mistakes

| Symptom | Cause | How to fix |
|---|---|---|
| Typing `clear` in a terminal outside the app does not run Spring Shell's built-in command | Command is sent to the OS shell | Launch the application and enter it at the Spring Shell prompt |
| Running `java -jar app.jar version` opens the prompt instead | Interactive mode is still enabled by default | Set `spring.shell.interactive.enabled=false` |
| Using `exit` in a script has no meaningful effect | `exit` is designed to leave the interactive loop | Let the non-interactive runner finish the command and process |
| `quit.enabled=false` yet `exit` still exits | Running in interactive mode | This is intended behavior; the property only affects the non-interactive registry |
| After `exit`, JVM keeps running | Background threads or schedulers keep the process alive | Review `spring.shell.context.close=true` and background task lifecycles |
| `version` only shows the Spring Shell version | Missing build/Git metadata or fields not enabled | Generate `BuildProperties`/`GitProperties` and configure `show-*` |
| Confusing Shell version with application version | Built-in `version` is not an app release command by default | Create an `app.version` property or a custom `app-version` command |
| `clear` does not clear the screen as expected | Terminal emulator or environment lacks screen control support | Check terminal/JLine and avoid using clear in redirected output |

## 10. Checklist for Using `clear`, `exit`, and `version`

- [ ] Determined whether the application runs interactively or non-interactively.
- [ ] Use `clear` at the interactive prompt when the screen needs to be cleaned.
- [ ] Distinguish Spring Shell's `clear` from the OS's `clear`, `Clear-Host`, or `cls`.
- [ ] Use `quit` or its alias `exit` to terminate the interactive shell loop.
- [ ] Only enable `spring.shell.context.close=true` when the application lifecycle needs the context closed after the shell.
- [ ] Do not use `exit` for control flow in non-interactive scripts.
- [ ] Use `version` to verify the Spring Shell version.
- [ ] Provide `BuildProperties`/`GitProperties` if build and Git metadata should be displayed.
- [ ] Create a dedicated command if the application's own product version must be displayed.
- [ ] Check enable/disable properties in the right deployment profile.
- [ ] Tested `help` and built-in commands in a real terminal.

## References

1. [Spring Shell 4 – Built-In Commands](https://docs.spring.io/spring-shell/reference/commands/builtin/index.html) – list of built-in commands.
2. [Spring Shell 4 – Clear](https://docs.spring.io/spring-shell/reference/commands/builtin/clear.html) – terminal screen clearing behavior.
3. [Spring Shell 4 – Exit](https://docs.spring.io/spring-shell/reference/commands/builtin/exit.html) – `quit`, alias `exit`, configuration in non-interactive mode.
4. [Spring Shell 4 – Version](https://docs.spring.io/spring-shell/reference/commands/builtin/version.html) – Spring Shell version in use.
5. [Spring Shell 4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html) – interactive/non-interactive modes and `ShellRunner`.
6. [Spring Shell 4 – Context Close](https://docs.spring.io/spring-shell/reference/customization/contextclose.html) – `spring.shell.context.close` configuration.
7. [Spring Shell 4 – `StandardCommandsAutoConfiguration` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/StandardCommandsAutoConfiguration.html) – auto-configuration and properties to enable/disable standard commands.

Choose commands based on the execution environment: `clear` supports interactive terminal sessions, `exit`/`quit` terminates the REPL, and `version` provides version details to verify artifacts. When moving a CLI to scripts or CI, clearly define the runner and ApplicationContext lifecycle so process termination behavior stays predictable.
