# Comparing Built-in Help, History, Stacktrace, and Completion

When upgrading a Spring Shell application from 3.x to 4.x, operator-facing built-in commands also change. `help` remains the place to discover commands and options; `history` depends on JLine; `stacktrace` is replaced by debug mode; and the built-in `completion bash` command is removed while Tab completion in the JLine shell is retained.

The most common point of confusion is that there are two kinds of completion: interactive suggestions in the REPL when the user presses Tab, and generating scripts for external shells like Bash to autocomplete commands. Spring Shell 4 continues to support the first via `CompletionProvider`, but no longer includes the built-in `completion` command for generating Bash scripts like 3.x did. Similarly, not seeing `history` in `help` may be because the application does not include JLine, rather than the entire history feature having been deleted.

This article compares Spring Shell 3.4.x and 4.0.x, focusing on four built-in capabilities: help, command history, stack trace diagnostics, and command/value completion.

## Quick Comparison Between 3.4.x and 4.0.x

| Feature | Spring Shell 3.4.x | Spring Shell 4.0.x |
| --- | --- | --- |
| `help` | Lists commands, including unavailable ones; `help <command>` shows details; supports custom templates | Still has `help`; `help <command>` shows details; commands support `-h`/`--help` |
| History | Built-in `history` displays/exports history; JLine history saved to file per config | History command lives in JLine module; requires `spring-shell-jline`; absent in core-only `SystemShellRunner` |
| Stack trace | Errors show a short message; `stacktrace` prints details of the last exception | Built-in `stacktrace` removed; enable `spring.shell.debug.enabled=true` to print stack traces immediately when errors occur in interactive shell |
| REPL completion | Tab completion via `CompletionResolver`/`ValueProvider` and JLine | Tab completion still available in JLine; uses command-level `CompletionProvider` |
| Bash completion generation | Built-in `completion bash` generates completion script | Built-in `completion` command removed; manage external shell completion scripts via deployment tooling |
| JLine dependency | Usually pulled in by 3.x starter/config | `spring-shell-core` does not depend on JLine; add `spring-shell-jline` when line editing, history, and Tab completion are needed |

These are API and module differences, not just command renames. During migration, inspect the actual dependencies, active shell runner type, and command list from `help` in the built artifact.

## `help`: Discovering Commands and Syntax

### Spring Shell 3.4.x

Type `help` to list registered commands. The list includes currently unavailable commands along with short descriptions so users know the command exists and what condition is blocking it.

```text
shell:> help

AVAILABLE COMMANDS

Built-In Commands
    help: Display help about available commands
    stacktrace: Display the full stacktrace of the last error.
    history: Display or save the history of previously run commands
    completion bash: Generate bash completion script
    version: Show version info

Artifact Commands
    artifact list: List available artifacts
    artifact publish: Publish an artifact
```

The output above only illustrates command grouping. The actual list depends on the beans, modules, and enable properties in your application.

To view a command's syntax:

```text
shell:> help artifact publish

NAME
    artifact publish - Publish an artifact

SYNOPSIS
    artifact publish --name String --repository String

OPTIONS
    --name String
        Artifact name
        [Mandatory]
    --repository String
        Target repository
        [Mandatory]
```

`help <command>` provides the command name, synopsis, parameter types, required/optional flags, and descriptions. It is a quick way to check the CLI contract after adding or modifying options.

In 3.4.x, help output is built from templates. Common settings reside under `spring.shell.command.help`:

```yaml
spring:
  shell:
    command:
      help:
        enabled: true
        grouping-mode: flat
        commands-template: classpath:template/help-commands.stg
        command-template: classpath:template/help-command.stg
```

- `enabled` enables/disables the built-in `help` command.
- `grouping-mode` selects how commands are grouped; `flat` renders a flat list instead of grouped sections.
- `commands-template` customizes the command list output.
- `command-template` customizes the detailed single-command output.

The two templates receive different models: the command list uses `GroupsInfoModel`, while detailed help uses `CommandInfoModel`. The models hold names, aliases, descriptions, parameters, default values, and availability status. When writing custom templates, preserve unavailable command info so operators understand why a command cannot run yet.

### Spring Shell 4.0.x

`help` still lists commands and short descriptions. Help can be requested in two ways:

```text
shell:> help artifact publish
shell:> artifact publish --help
shell:> artifact publish -h
```

`help <command>` shows detailed content. Depending on the command implementation, `-h`/`--help` is handled as a help request and skips business execution. Starting in Spring Shell 4.0.4, `CommandHelpRenderer` uses the same content for `help <command>` and the implicit command help option, keeping both access paths consistent.

In the new command model, declare both a short description and longer help text directly on the command:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ArtifactCommands {

    @Command(
            name = {"artifact", "publish"},
            description = "Publish an artifact",
            help = "Publish an artifact to a repository. "
                    + "Use --repository to select the target repository.")
    public String publish(
            @Option(longName = "name", description = "Artifact name") String name,
            @Option(longName = "repository", description = "Target repository") String repository) {
        return "Published " + name + " to " + repository;
    }
}
```

`description` is the short line used in the command list; `help` is for the longer explanation. Option descriptions help users understand what data to pass when viewing help.

In 4.x, the property enabling the help command remains `spring.shell.command.help.enabled`. However, do not assume the 3.x `commands-template`/`command-template` hooks remain unchanged. 4.x help uses the new command model and renderer; check the API of the exact 4.x version before migrating a custom 3.x template. If you only need per-command guidance, declaring `description` and `help` directly on the command is simpler and more stable.

## `history`: Viewing and Persisting Command History

### Spring Shell 3.4.x

The built-in `history` command displays previously executed commands. You can pass a file to save the command list into a file reusable with `script`:

```text
shell:> history
1  help
2  remote connect staging
3  artifact list

shell:> history --file ./session.shell
```

History is persisted to a file by default. Key properties:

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

| Property | Effect |
| --- | --- |
| `spring.shell.history.enabled` | Enables/disables saving history to file |
| `spring.shell.history.name` | History filename; defaults based on `spring.application.name`, or `spring-shell.log` |
| `spring.shell.config.location` | Config/history directory; defaults to working directory and supports the `{userconfig}` placeholder |
| `spring.shell.command.history.enabled` | Enables/disables the built-in `history` command |

The two properties `history.enabled` and `command.history.enabled` serve different purposes. Disabling the `history` command does not necessarily disable history persistence; conversely, keeping the command while disabling persistence may cause the history command to show only data from the current session.

### Spring Shell 4.0.x

Spring Shell 4 separates JLine out of `spring-shell-core`. `history` is a command in the `spring-shell-jline` module, implemented by `org.springframework.shell.jline.command.History`. `JLineShellAutoConfiguration` registers the history command when JLine is on the classpath and `spring.shell.command.history.enabled` is not disabled.

This produces two scenarios:

- **JLine shell:** provides line editing, Tab completion, and the history command; the JLine `History` bean can persist history to a file across runs.
- **System shell/core-only:** uses `java.io.Console`; has no JLine history command, no advanced line editing, and no Tab completion.

If history is needed in 4.x, add the corresponding JLine dependency, usually through a JLine starter or `spring-shell-jline`:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-jline</artifactId>
</dependency>
```

History properties are still represented in `SpringShellProperties.History`, including `enabled` and `name`; the command has its own configuration `spring.shell.command.history.enabled`. Example:

```yaml
spring:
  shell:
    history:
      enabled: true
      name: inventory-history.log
    command:
      history:
        enabled: true
```

If `history` does not appear in `help` after upgrading, check whether `spring-shell-jline` is on the runtime classpath before concluding the command was removed. Also check whether the command property was set to `false` and whether the user running the application has write permissions to the config directory.

### History and Sensitive Data

History can record entire command lines, including usernames, paths, identifiers, and options. Never pass passwords, access tokens, private keys, or secrets directly on the command line if the shell saves history. Use an appropriate secret prompt mechanism or secret provider; if an environment forbids saving commands, disable persistence:

```yaml
spring:
  shell:
    history:
      enabled: false
```

Disabling persistence does not automatically delete old history files. When saved history must be removed, handle the file according to operational policy and OS user permissions.

## `stacktrace`: Error Diagnostics in 3.x and 4.x

### How It Works in Spring Shell 3.4.x

When a command throws an exception, the shell usually displays a short message to avoid flooding the terminal. Spring Shell retains the most recent exception; users can run:

```text
shell:> artifact publish --name duplicate
Artifact already exists

shell:> stacktrace
org.example.ArtifactAlreadyExistsException: Artifact already exists
    at org.example.ArtifactService.publish(ArtifactService.java:42)
    at org.example.ArtifactCommands.publish(ArtifactCommands.java:27)
    ...
```

`stacktrace` prints exception details and nested causes of the last error. It is useful when an operator needs to inspect an error without restarting the shell with DEBUG framework logging.

You can disable the built-in command with a property:

```yaml
spring:
  shell:
    command:
      stacktrace:
        enabled: false
```

### The Replacement in Spring Shell 4.0.x

Spring Shell 4 removes the built-in `stacktrace` command. The migration guide states the reason: the old command had to maintain global mutable state to remember the last exception. Instead, enable debug mode so stack traces print immediately when an error occurs:

```yaml
spring:
  shell:
    debug:
      enabled: true
```

Or pass the property at startup:

```bash
java -jar app.jar --spring.shell.debug.enabled=true
```

In 4.x, debug mode lets you see each error's stack trace at the moment it occurs, rather than running `stacktrace` afterward. This suits troubleshooting in an interactive session. In production environments, enable it only when needed and control log output because stack traces can reveal class names, paths, internal structure, or data inside exception messages.

Do not confuse `spring.shell.debug.enabled` with Spring Boot's `--debug` or `logging.level.org.springframework.shell=DEBUG`:

| Configuration | Effect |
| --- | --- |
| `spring.shell.debug.enabled=true` | Spring Shell 4 prints command error stack traces immediately when an error occurs in the interactive shell |
| `logging.level.org.springframework.shell=DEBUG` | Enables DEBUG logging for Spring Shell loggers |
| Spring Boot `--debug` | Enables a core set of loggers and Boot's condition evaluation report; does not automatically enable Spring Shell's debug mode |

In 3.4.x, use `stacktrace` to inspect the latest exception; in 4.x, enable debug mode before reproducing the error. If framework logging is needed in both generations, configure loggers separately.

## Completion: Distinguishing Tab Completion from Built-in `completion bash`

Completion serves two purposes:

1. Suggesting commands, options, or values while the user types in the REPL and presses Tab.
2. Generating integration scripts for OS shells such as Bash to complete commands when users invoke the application from the command line.

These two purposes have different APIs and lifecycles. Removing the built-in `completion` command in 4.x does not mean Tab completion was removed.

### Spring Shell 3.4.x: Completion in the REPL

For interactive shells, Spring Shell uses `CompletionContext` to know cursor position, command, and option being typed. Resolvers return a list of `CompletionProposal` items for the shell to display as suggestions.

In the legacy annotation model, you could supply a `ValueProvider` for an option:

```java
import java.util.List;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.stereotype.Component;

@Component
public class EnvironmentValueProvider implements ValueProvider {

    @Override
    public List<CompletionProposal> complete(CompletionContext context) {
        return List.of(
                new CompletionProposal("development"),
                new CompletionProposal("staging"),
                new CompletionProposal("production"));
    }
}

@ShellComponent
public class DeployCommands {

    @ShellMethod(key = "deploy", value = "Deploy an application")
    public String deploy(
            @ShellOption(valueProvider = EnvironmentValueProvider.class)
            String environment) {
        return "Deploying to " + environment;
    }
}
```

`ValueProvider` must be registered as a Spring bean according to the active annotation model's rules. For commands declared with `CommandRegistration.Builder`, completion could be attached directly to an option with `.completion(...)`. Both mechanisms supply interactive session suggestions; neither generates Bash completion scripts.

### Spring Shell 3.4.x: Built-in Command to Generate Bash Completion

In 3.4.x, the built-in command:

```text
shell:> completion bash
```

generates a script that can be loaded into Bash to complete commands when invoking the application from the OS shell. 3.4.x documentation describes Bash as the supported implementation for this command. It is a utility for command-line completion outside the REPL, especially helpful when the application typically runs non-interactively.

Generating the script is only one part of the workflow. Users still need to install or source the script using their machine's Bash completion mechanism. If a script was generated from one CLI version, regenerate it after commands, aliases, or options change.

### Spring Shell 4.0.x: `CompletionProvider`

In 4.x, the built-in `completion` command has been removed. REPL completion remains supported by the JLine shell and is configured centrally at the command level using `CompletionProvider`.

Available providers:

| Provider | Suggestions |
| --- | --- |
| `DefaultCompletionProvider` | Command options and enum values based on context |
| `EnumCompletionProvider` | Values of an enum |
| `FileNameCompletionProvider` | File and directory names |
| `CompositeCompletionProvider` | Combines multiple providers |
| Custom `CompletionProvider` | Suggestions based on command, options, and entered content |

Example attaching a provider to a new command:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeployCommands {

    enum Environment {
        DEVELOPMENT, STAGING, PRODUCTION
    }

    @Command(
            name = "deploy",
            description = "Deploy an application",
            completionProvider = "deployCompletionProvider")
    public String deploy(
            @Option(longName = "environment") Environment environment,
            @Option(longName = "service") String service) {
        return "Deploying " + service + " to " + environment;
    }

    @Bean
    CompletionProvider deployCompletionProvider() {
        CompletionProvider environments =
                new EnumCompletionProvider(Environment.class, "--environment");

        CompletionProvider services = context -> List.of(
                new CompletionProposal("--service=api"),
                new CompletionProposal("--service=worker"));

        return new CompositeCompletionProvider(environments, services);
    }
}
```

The provider is declared as a bean and referenced by name in `@Command`. With programmatic registration, the provider can be set via `Command.Builder.completionProvider(...)`.

When suggestions depend on a previously entered option, the provider can read `CompletionContext` to inspect the current command option and buffer words. For example, the list of services can vary depending on `--environment`. This improves over 3.x's isolated per-option completion: a command-level provider can inspect multi-option context to produce correlated suggestions.

### JLine Is Required for Tab Completion

Tab completion in Spring Shell depends on a JLine-based shell. `SystemShellRunner` uses Java Console and provides only basic terminal capabilities; it does not support Tab completion, history, and rich text like JLine. In Spring Shell 4, `spring-shell-core` does not pull in JLine automatically. If interactive completion is required, add `spring-shell-jline` or a starter integrating JLine and select the JLine runner.

For non-interactive commands, there is no REPL session for users to press Tab. To get completion in Bash/Zsh, external shell integration must be used. Spring Shell 4 does not provide the built-in `completion bash` command like 3.x did; manage completion scripts using your application's tooling and distribution process.

## Completion API Changes When Upgrading

| Spring Shell 3.x | Spring Shell 4.x |
| --- | --- |
| `CompletionResolver`/`ValueProvider` across 3.x command models | Command-level `CompletionProvider` |
| `@ShellOption(valueProvider = ...)` in legacy annotation model | `@Command(completionProvider = "beanName")` |
| Per-option completion attachments | Centralized provider able to inspect multi-option context |
| `@OptionValues` not a general 3.4 API | `@OptionValues` removed; use `CompletionProvider` |
| Built-in `completion bash` generating Bash scripts | Built-in command removed; external shell integration managed by app |

When upgrading, migrate suggestion logic from individual options to a command-level provider. Do not just rename classes: check how the provider reads `CompletionContext`, how it returns `CompletionProposal`, and how the bean is registered. If the application does not use the JLine runner, the provider will not deliver Tab completion in the terminal.

## Enable/Disable Configuration and Replacing Built-in Commands

Built-in commands have their own enable properties. In both generations, help/history commands can be disabled via corresponding properties; however, command names and containing modules changed between 3.x and 4.x.

Example disabling some commands in 3.4.x:

```yaml
spring:
  shell:
    command:
      help:
        enabled: true
      history:
        enabled: false
      stacktrace:
        enabled: true
      completion:
        enabled: true
```

In 4.x, the `stacktrace` and `completion` commands no longer exist to be re-enabled. `history` is only present when JLine is on the runtime classpath; the command can be disabled with:

```yaml
spring:
  shell:
    command:
      help:
        enabled: true
      history:
        enabled: false
```

If you want to replace a built-in command with a custom implementation, register the command/bean using the active major version's mechanism and check `help` to avoid name collisions. In 4.x, new commands use `@Command` or `Command` beans; legacy `@ShellComponent`/`@ShellMethod` annotations have been removed.

## Testing the Four Features After Migration

Do not only verify compilation. Confirm the commands exist at runtime and behave as expected for your runner and dependencies.

| Test | Spring Shell 3.4.x | Spring Shell 4.0.x |
| --- | --- | --- |
| Help list | `help` lists built-in and business commands | `help` lists commands in runtime; verify history based on JLine |
| Detailed help | `help artifact publish` | `help artifact publish` and `artifact publish --help` |
| Availability | Unavailable commands still display with reason | Verify status under the new command model |
| History command | `history` displays and exports file | Include `spring-shell-jline`; then verify `history` |
| History persistence | Check file per `spring.shell.history.*` | Check JLine history, write permissions, and `spring.shell.history.*` |
| Stack trace | Trigger error then run `stacktrace` | Enable `spring.shell.debug.enabled=true`, trigger error, and check immediate stack trace |
| Tab completion | With JLine, press Tab on command/option/value | With JLine, press Tab; verify `CompletionProvider` |
| Bash completion | `completion bash` generates script | Command no longer exists; verify completion script distributed by app |
| Core-only/System shell | Not applicable to old JLine config | Confirm history/Tab completion are not expected without JLine |

Tests should verify both output and side effects. For example, after disabling the `history` command, `help` should no longer list it; after disabling persistence, the history file should not be updated. For completion, verify the proposal list returned by the provider in unit tests and test Tab behavior in JLine integration tests.

## Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| `help` does not show business commands | Commands not registered or marked hidden | Check component scan, registration, and hidden attribute |
| Unavailable commands still appear in 3.4 help | Help intentionally lists unavailable commands | Read availability reason rather than treating it as a registration bug |
| `help <command>` differs from `--help` after upgrade | Renderer or command metadata changed | Check `description`, `help`, option metadata, and 4.0.4 API |
| Old help templates have no effect | 4.x help rendering changed | Review config/templates; declare help on commands or write custom help command |
| No `history` in 4.x | Missing `spring-shell-jline` or command disabled | Add JLine module and check `spring.shell.command.history.enabled` |
| `history` command exists but does not write file | Persistence disabled or config directory not writable | Check `spring.shell.history.enabled`, `name`, and directory permissions |
| `stacktrace` not found in 4.x | Command was removed | Enable `spring.shell.debug.enabled=true` when stack traces are needed |
| Enabled `logging.level...DEBUG` without seeing command stack trace | Confused DEBUG logger with shell debug mode | Use `spring.shell.debug.enabled` in 4.x |
| `completion bash` does not exist in 4.x | Built-in command was removed | Manage Bash/Zsh completion scripts externally |
| Pressing Tab gives no suggestions in 4.x | Using `SystemShellRunner` or missing JLine | Add `spring-shell-jline` and select JLine shell |
| Completion provider is not called | Wrong bean name in `@Command` or bean not registered | Check `completionProvider` and Spring context |
| Provider returns suggestions for wrong option | Not inspecting `CompletionContext` | Inspect command options and buffer to choose proposals |
| History stores secrets | Users passed secrets on the command line | Never pass secrets via arguments; disable history if needed |

## Migration Workflow for Help, History, Stacktrace, and Completion

1. Identify the Spring Shell version and runtime classpath; check whether `spring-shell-jline` is present.
2. Record built-in commands currently used by checking `help` in 3.4.x.
3. Audit custom help templates and move guidance into new command metadata.
4. Confirm whether history is required; if so, add the JLine module and verify path/persistence.
5. Replace the `stacktrace` workflow with debug mode in 4.x; enable only during troubleshooting.
6. Classify completion usage: Tab in REPL vs. completion scripts for Bash.
7. Migrate `ValueProvider`/completion resolvers to command-level `CompletionProvider`.
8. Replace built-in `completion bash` with an external completion script generation/installation process if needed.
9. Smoke-test `help`, history, errors with stack traces, and Tab completion on the real JLine runner.
10. Re-check `help` and the dependency tree on the release artifact.

## References

- [Help – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/help.html)
- [History – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/history.html)
- [Stacktrace – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/stacktrace.html)
- [Completion command – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/completion.html)
- [Completion in REPL and command line – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/completion.html)
- [History API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/History.html)
- [ValueProvider API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/standard/ValueProvider.html)
- [Help – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/commands/builtin/help.html)
- [Built-in commands – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/commands/builtin/index.html)
- [Command completion – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/commands/completion.html)
- [History API – Spring Shell 4.x JLine module](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/command/History.html)
- [JLineShellAutoConfiguration API – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/JLineShellAutoConfiguration.html)
- [CommandHelpRenderer API – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/4.0-SNAPSHOT/api/org/springframework/shell/core/command/CommandHelpRenderer.html)
- [CompletionProvider API – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/CompletionProvider.html)
- [Spring Shell v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
