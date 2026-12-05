# Support for --help or -h by Model and Version

Spring Shell provides the `help` command to discover commands and view how to use them. In addition to this command, some versions and registration models also support requesting help directly after the command name with `--help` or `-h`. Behavior is not completely identical across Spring Shell 3.x, 4.0.3, and 4.0.4, nor between commands created with annotations and commands created programmatically in Java.

This lesson belongs to the chapter **Help and Built-in Commands**. It explains the three ways to access help, distinguishes mechanisms by version, configures help option names, declares command description content, and verifies behavior in the application.

After this lesson, you can:

- Distinguish `help`, `help <command>`, `<command> --help`, and `<command> -h`.
- Explain the default help option mechanism in Spring Shell 3.x.
- Determine the conditions for `--help` and `-h` support in Spring Shell 4.0.3 and 4.0.4.
- Configure help options globally or per `CommandRegistration` in 3.x.
- Choose the right way to declare commands using annotations, `Command.builder()`, or `AbstractCommand` in 4.x.
- Write descriptions, help text, and option metadata so help is genuinely useful to users.

## Three Ways to Access Help

Spring Shell offers three primary ways for users to learn about a command:

| Invocation | Purpose | Example |
| --- | --- | --- |
| `help` | Lists registered commands and short descriptions. | `help` |
| `help <command>` | Displays detailed command information, including synopsis, options, arguments, and related metadata. | `help report export` |
| `<command> --help` or `<command> -h` | Requests help directly on the invoked command, if the version and command model support help options. | `report export --help` |

The first two rely on the built-in `help` command. The third is a shortcut attached to the command; this is where behavior differs by version and registration approach.

For example, when typing `help`, the shell may list:

```text
AVAILABLE COMMANDS

Built-In Commands
    clear: Clear the terminal screen
    help: Show help about available commands
    quit, exit: Exit the shell
    version: Show version info

Report Commands
    report export: Export a report
```

When typing `help report export`, Spring Shell displays more detailed information:

```text
NAME
    report export - Export a report

DESCRIPTION
    Export report data in the selected format.

SYNOPSIS
    report export --format String [--output String]

OPTIONS
    --format String
        Export file format
        [Mandatory]

    --output String
        Output file path
        [Optional]
```

Actual output depends on the version, command metadata, and configured help template.

## Spring Shell 3.x: Help Options Added by Default

In Spring Shell 3.3.x, the default behavior adds two names `--help` and `-h` to every command. When either option appears, Spring Shell redirects to the `help` command to display help and skips executing the target command.

This applies to commands declared via annotations and commands declared via `CommandRegistration`. Users can invoke:

```text
report export --help
report export -h
```

### Global Configuration

Help option properties in Spring Shell 3.x reside under `spring.shell.help`:

```yaml
spring:
  shell:
    help:
      enabled: true
      long-names: help
      short-names: h
      command: help
```

Meaning:

- `enabled`: enables or disables automatic help options on commands.
- `long-names`: long names added to commands, defaulting to `help`.
- `short-names`: short names, defaulting to `h`.
- `command`: target command receiving the help request, typically `help`.

If you want to disable the shortcut for all commands:

```yaml
spring:
  shell:
    help:
      enabled: false
```

When automatic help options are disabled, the built-in `help` command remains a separate mechanism as long as it has not been disabled by its own command configuration. Users can still run `help report export`.

### Per-CommandRegistration Configuration

With Spring Shell 3.x's programmatic model, you can customize help options per registration using `withHelpOptions()`:

```java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration registration = CommandRegistration.builder()
    .command("report export")
    .withTarget()
        .function(context -> "Report generated")
        .and()
    .withHelpOptions()
        .enabled(true)
        .longNames("help")
        .shortNames('h')
        .command("help")
        .and()
    .build();
```

You can disable the shortcut for a specific registration with `.enabled(false)`, or change the option names and target help command according to your application configuration. This differs from the annotation model: in 3.x, the annotation model only allows enabling/disabling help options globally through configuration, whereas the programmatic model can vary per command.

### Built-in help Command in 3.x

The `help` command can list commands and show details for a single command. You can customize its presentation via properties under `spring.shell.command.help`, for example:

```yaml
spring:
  shell:
    command:
      help:
        enabled: true
        grouping-mode: group
        commands-template: classpath:template/help-commands-default.stg
        command-template: classpath:template/help-command-default.stg
```

`grouping-mode` controls whether commands are grouped or displayed as a flat list. The two templates let you customize how the command list and single-command details are rendered. This configures the presentation of the built-in help command, distinct from `spring.shell.help.enabled` which toggles the `--help` and `-h` shortcuts.

## Spring Shell 4.0.3: Dependent on Command Type

Spring Shell 4.x redesigned the command model. Built-in `help` is still present:

- `help` lists registered commands.
- `help <command>` displays command details.

For command-level shortcuts, the 4.0.3 documentation describes `--help` and `-h` for commands extending `AbstractCommand`. When either option appears, `AbstractCommand` redirects to the help command and does not invoke the command's business logic.

### Annotation-Declared Commands

Command methods annotated with `@Command` are adapted into `MethodInvokerCommandAdapter`. This adapter is a subclass of `AbstractCommand`, so annotation-based commands in Spring Shell 4.0.3 support the help option mechanism:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(
        name = "report export",
        description = "Export a report",
        help = "Export a report to a file. Example: report export --format csv")
    public String export(
            @Option(longName = "format", shortName = 'f',
                    description = "Export file format") String format) {
        return "Exported report in " + format + " format";
    }
}
```

In 4.0.3, you can invoke:

```text
report export --help
report export -h
help report export
```

`description` is the short description line used in the command listing. `help` provides a longer explanation, which can include usage examples. `@Option` metadata lets help describe option names and their meaning.

### Programmatic Commands with AbstractCommand

If you create a programmatic command and want `--help` and `-h` shortcuts in 4.0.3, you can extend `AbstractCommand`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
class ReportCommandConfiguration {

    @Bean
    Command reportExportCommand() {
        return new AbstractCommand(
                "report export",
                "Export a report",
                "Report Commands",
                "Export a report to a file. Example: report export --format csv") {

            @Override
            public ExitStatus doExecute(CommandContext context) {
                println("Report generated", context);
                return ExitStatus.OK;
            }
        };
    }
}
```

`AbstractCommand` provides handling for `--help` and `-h`. Spring Shell 4.0.3's `Command.Builder.execute(...)` overloads return an `AbstractCommand`, so commands built with the builder and given an execution target this way also receive the help shortcuts. If you implement the `Command` interface directly or provide an implementation that does not extend `AbstractCommand`, do not assume it has the same mechanism; use `help report export` or supply appropriate help behavior yourself.

## Spring Shell 4.0.4: Unified Help Across All Commands

Spring Shell 4.0.4 adds `CommandHelpRenderer`, introduced in this release. The renderer generates detailed help content for a command; the exact same content is used by both `help <command>` and the implicit `--help` option on every command.

This makes help across annotation-based and programmatic commands more consistent. Version 4.0.4 also fixes bugs related to:

- Content differences between `mycommand --help` and `help mycommand`.
- Help option detection when a command defines its own options.
- Implicit help option handling on subcommands.
- Missing argument information in help output.

The annotation command example above can be invoked with:

```text
report export --help
report export -h
help report export
```

When using programmatic commands with `Command.builder()`, 4.0.4 also provides an implicit `--help` under the new command model. For a consistent invocation across implementations, use `--help`; `-h` is a short alias in the help model of commands that expose that name, including commands based on `AbstractCommand`. `help <command>` remains a clear and convenient syntax to inspect details.

Builder example declaring description and help text:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class ReportCommandConfiguration {

    @Bean
    Command reportExportCommand() {
        return Command.builder()
            .name("report export")
            .description("Export a report")
            .help("Export a report to a file. Example: report export --format csv")
            .execute(context -> {
                context.outputWriter().println("Report generated");
            });
    }
}
```

`CommandHelpRenderer` produces the NAME, DESCRIPTION, SYNOPSIS, and sections for options, arguments, and aliases declared by the command. Therefore, declare complete metadata so both `help <command>` and `--help` display useful information.

## Behavior Matrix by Version and Model

| Version | Command model | `--help` | `-h` | Notes |
| --- | --- | --- | --- | --- |
| 3.3.x | Annotation | Yes, enabled by default | Yes, enabled by default | Can be disabled globally with `spring.shell.help.enabled=false`. |
| 3.3.x | `CommandRegistration` | Yes, enabled by default | Yes, enabled by default | Can be customized per command with `withHelpOptions()`. |
| 4.0.3 | `@Command` method | Yes | Yes | Method adapter extends `AbstractCommand`. |
| 4.0.3 | `AbstractCommand` | Yes | Yes | Behavior is provided by the base class. |
| 4.0.3 | `Command.builder().execute(...)` | Yes | Yes | Builder returns `AbstractCommand`; custom `Command` implementations not extending the base class must be verified separately. |
| 4.0.4 | Any command | Yes, implicit | Yes when the short name is exposed by the help model | `CommandHelpRenderer` unifies help content; this release fixes implicit help handling in subcommands. |

The matrix above describes the behavior of the specified version lines. If your application uses a different minor version or a custom command adapter, inspect the output of `help <command>` to verify actual shortcut names.

## Writing Useful Help Content

Spring Shell can generate the synopsis and option list from command metadata, but authors still need to provide context for users.

| Metadata | Purpose | Example |
| --- | --- | --- |
| `name` | Command name used to invoke it. | `report export` |
| `description` | Short description in the `help` listing. | `Export a report` |
| `help` | Longer explanation, which may include examples. | `Export a report to CSV. Example: report export --format csv` |
| Option description | Explains what the option means. | `Export file format` |
| Argument description | Explains positional data. | `Month to export the report for` |

Good help text should answer:

1. What does the command do?
2. Which input values are required?
3. Which options are commonly used and which values are accepted?
4. Is there a complete command example users can copy?
5. Where is the output created or how is it displayed?

Avoid repeating `description` verbatim inside `help`. The description should stay short for quick scanning; help text should add usage instructions, examples, and caveats.

## Built-in help Command and Separate Configuration

Do not confuse these two configuration mechanisms:

- Help options attached to a command, such as `--help` or `-h`.
- The built-in command named `help`, used to list and look up commands.

In Spring Shell 3.x, `spring.shell.help.enabled` controls adding automatic help options. The `spring.shell.command.help.enabled` configuration controls enabling/disabling the built-in `help` command, and its presentation is adjusted with the corresponding template properties.

In Spring Shell 4.x, built-in `help` remains an independent lookup path. You can disable the built-in command with:

```yaml
spring:
  shell:
    command:
      help:
        enabled: false
```

When the built-in command is disabled, do not expect `help <command>` to work. With Spring Shell 4.0.4, implicit `--help` remains each command's own help mechanism. Check the configuration for your exact version before disabling either mechanism.

## Common Mistakes

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| `--help` is reported as a nonexistent option in 3.x | Automatic help options were disabled globally or the registration set `enabled(false)`. | Check `spring.shell.help.enabled` and `withHelpOptions()`. |
| `-h` does not work in 4.0.3 | Command implements `Command` directly without extending `AbstractCommand`. | Use `Command.builder().execute(...)`, extend `AbstractCommand`, or call `help <command>`. |
| `--help` does not work in 4.0.3 with a custom command | The implementation does not go through an adapter or base class with help handling. | Use `help <command>` or add help handling to the implementation yourself. |
| `help` is not recognized | The built-in help command is disabled or overridden. | Check `spring.shell.command.help.enabled` and the bean providing the help command. |
| Help shows only a single short line | Only `description` was declared without detailed help text. | Add `help` on `@Command` or the command builder. |
| `--help` and `help <command>` render differently in 4.0.3 | That version still had output-generation differences; bugs were fixed in 4.0.4. | Upgrade to 4.0.4 or use `help <command>` to view the full synopsis and options. |
| Subcommand help is wrong | Implicit help detection bug in an earlier version. | Use 4.0.4, which fixes help option handling for subcommands. |
| Business option conflicts with `help` or `h` | Command declares its own option with a name reserved for help. | Choose another name for the business option and keep help names reserved. |

## Testing Help

Whenever you add or modify a command, test all three help access paths:

1. Type `help` and confirm the command appears with an appropriate description.
2. Type `help report export` and confirm synopsis, options, arguments, aliases, and help text are displayed.
3. Type `report export --help`; for models supporting short aliases, also check `report export -h`.
4. Confirm the business target is not invoked when the user requests help.
5. In Spring Shell 3.x, test global enable/disable configuration and per-command customization.
6. In Spring Shell 4.0.3, test annotation commands and programmatic commands separately.
7. In Spring Shell 4.0.4, test both top-level commands and subcommands to verify consistent help output.

Manual testing example:

```text
help
help report export
report export --help
report export -h
```

If a command has side effects such as writing files or calling APIs, use a spy/mock in integration tests to confirm the help branch does not execute business logic.

## Pre-Release CLI Checklist

- [ ] Identified the actual Spring Shell version in the dependency tree.
- [ ] Identified whether commands use annotations, `CommandRegistration`, `AbstractCommand`, or `Command.builder()`.
- [ ] Verified `help` lists commands and descriptions accurately.
- [ ] Verified `help <command>` displays synopsis, options, and arguments.
- [ ] Verified `--help` and `-h` according to the exact version/model.
- [ ] Help text includes a copyable command example.
- [ ] Options and arguments have clear descriptions.
- [ ] No business option collides with help shortcut names.
- [ ] Verified help for subcommands and commands with aliases.
- [ ] Confirmed help requests do not run business logic or cause side effects.

## Key Takeaways

Spring Shell can always use built-in `help` to list commands and `help <command>` to view details. In Spring Shell 3.x, `--help` and `-h` are added by default to every command and can be configured globally or per `CommandRegistration`. In Spring Shell 4.0.3, shortcuts depend on whether the command extends `AbstractCommand`; annotation-based commands are wrapped by a method adapter in this hierarchy. Starting in 4.0.4, implicit `--help` is standardized across all commands and `CommandHelpRenderer` makes content consistent between both ways of invoking help. Always check your exact version and registration model before relying on shortcuts.

## References

- [Spring Shell 3.3.4 — Help Options](https://docs.spring.io/spring-shell/reference/3.3/commands/helpoptions.html): default `--help`/`-h`, global configuration, and `withHelpOptions()`.
- [Spring Shell 3.3.4 — Built-in Help](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/help.html): listing commands, `help <command>`, and template customization.
- [Spring Shell 4.0.3 — Option Help](https://docs.spring.io/spring-shell/reference/commands/help.html): help shortcuts in `AbstractCommand`.
- [Spring Shell 4.0.3 — Built-in Help](https://docs.spring.io/spring-shell/reference/commands/builtin/help.html): using `help` and `help <command>`.
- [Spring Shell 4.0.3 API — `AbstractCommand`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html): base class and extending adapters.
- [Spring Shell 4.0.3 API — `Command.Builder` using `AbstractCommand`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/class-use/AbstractCommand.html): `Command.Builder.execute(...)` overloads returning `AbstractCommand`.
- [Spring Shell 4.0.4 API — `CommandHelpRenderer`](https://docs.spring.io/spring-shell/reference/4.0-SNAPSHOT/api/org/springframework/shell/core/command/CommandHelpRenderer.html): shared content for `help <command>` and implicit `--help` across all commands; API introduced in 4.0.4.
- [Spring Shell 4.0.4 Release Notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4): fixes for help output, detection, and subcommands.
- [Spring Shell 4.0.4 Available Now](https://spring.io/blog/2026/11/19/spring-shell-4-0-4-available-now/): 4.0.4 release announcement.
