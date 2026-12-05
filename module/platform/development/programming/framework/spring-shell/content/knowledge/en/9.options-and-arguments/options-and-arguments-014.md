# Value Labels in Help Output and Changes in 4.x

When a user runs `help <command>`, Spring Shell presents the syntax and parameters accepted by the command. For an option, help output often needs to indicate what kind of value the user must provide. For example, `--output` needs a file path, `--date` needs a date, and `--limit` needs an integer.

In Spring Shell 3.x, the `label` attribute let you replace generic Java type names with an intuitive label in help output. Spring Shell 4.x removed this attribute. When upgrading, it is important to understand the exact role of labels and use the remaining supported help metadata to express syntax clearly.

## What Is a Label?

`label` is text representing an option's value in help content. It helps readers understand the expected value without inferring it from the Java type. For instance, instead of displaying `--output String`, help can display `--output FILE_PATH`.

Labels serve help presentation only. They do not rename options, convert values, set default values, make options required, or change how the parser reads the command line.

| Metadata | Purpose | Example |
|---|---|---|
| `label` (3.x) | Mnemonic placeholder name for the value in help | `FILE_PATH`, `ISO_DATE`, `PAGE_SIZE` |
| `description` | Explains the meaning of the option | `Path of the report file to generate` |
| `defaultValue` | Actual value used when the user omits the option | `./reports/today.csv` |
| `required` | Specifies whether the user must pass the option | `true` |
| Java type | Data type Spring Shell converts the input value into | `String`, `LocalDate`, `Integer` |

For example, `label = "FILE_PATH"` does not mean the application automatically creates a file or assigns the string `FILE_PATH` to the parameter. The user still passes a real path, such as `--output ./reports/today.csv`.

## Labels in Spring Shell 3.x

Spring Shell 3.x has two common ways to declare commands: the new annotation model and programmatic registration via `CommandRegistration`. Both models can assign labels to options. The legacy `@ShellOption` annotation does not support the label attribute.

### Using the @Option Annotation

In the new annotation model of Spring Shell 3.x, `@Option` has a `label` attribute:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(command = "report-export", description = "Export report")
    public String export(
            @Option(
                    longNames = "output",
                    label = "FILE_PATH",
                    description = "Path of the report file to generate",
                    required = true
            ) String output) {
        return "Created report at " + output;
    }
}
```

When a user runs `help report-export`, the label is used in the syntax summary and option list. According to the example in the Spring Shell 3.4.1 documentation, help output looks like:

```text
NAME
       report-export -

SYNOPSIS
       report-export --output FILE_PATH

OPTIONS
       --output FILE_PATH
       [Mandatory]
```

The name `FILE_PATH` is only a visual hint for readers. The actual command still passes a real value:

```text
shell:>report-export --output ./reports/today.csv
Created report at ./reports/today.csv
```

### Using CommandRegistration

With the programmatic model, call `label(...)` on the option spec of `CommandRegistration.Builder`:

```java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration exportCommand = CommandRegistration.builder()
        .command("report-export")
        .description("Export report")
        .withOption()
            .longNames("output")
            .type(String.class)
            .label("FILE_PATH")
            .description("Path of the report file to generate")
            .required()
            .and()
        .withTarget()
            .function(context -> {
                String output = context.getOptionValue("output");
                return "Created report at " + output;
            })
            .and()
        .build();
```

`label("FILE_PATH")` adjusts how the option appears in help. `longNames("output")` is what users actually type after `--`; `type(String.class)` defines the data type; `required()` marks the option mandatory. Each setting has its own distinct role.

### Labels Are Not Supported with Legacy Annotations

The legacy model uses `@ShellMethod` and `@ShellOption`. Spring Shell 3.x documentation states explicitly that labels are not supported with legacy annotations. Do not add `label` to `@ShellOption` expecting it to change help output.

If an application still uses legacy annotations but needs custom labels, migrate that command to the new annotation model (`@Command` and `@Option`) or register it with `CommandRegistration`. Migrate according to the exact 3.x version in use and re-test `help` output.

## A Label Is Neither an Option Name nor an Option Description

These three pieces of information are frequently confused:

```text
report-export --output FILE_PATH
             |        |
             |        +-- label: expected value hint, used in help only (3.x)
             +----------- option name: key recognized by the parser
```

- The option name is `output`, entered as `--output`.
- The label is `FILE_PATH`, helping users understand the value to pass.
- Description explains what the option does, e.g., `Path of the report file to generate`.

Do not use a label as a substitute for a description. A label like `DATE` can be concise in the synopsis, yet it does not explain which date format is accepted. The description should clarify that, e.g., `Report date in yyyy-MM-dd format`.

## What Changed in Spring Shell 4.x?

Spring Shell 4 removes option labels. The migration guide explains that labels were not used for sorting, filtering, or grouping options; they were only used in help strings. Consequently, the 4.x API no longer includes a label attribute in `@Option`, `CommandOption`, or their builders.

| Component | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|
| Option annotation | `org.springframework.shell.command.annotation.Option` | `org.springframework.shell.core.command.annotation.Option` |
| Long option name | `longNames` (array, aliases allowed) | `longName` (single name) |
| Short option name | `shortNames` (array, aliases allowed) | `shortName` (single name) |
| Value label | Has `label` | Removed |
| Option description | `description` | `description` still supported |
| Default value | `defaultValue` | `defaultValue` still supported |
| Legacy model | `@ShellOption` still exists | Legacy annotations removed |

The `@Option` API in Spring Shell 4.x keeps attributes such as `longName`, `shortName`, `description`, `required`, and `defaultValue`. `CommandOption` likewise stores short name, long name, description, required flag, default value, current value, and data type; there is no label field.

Therefore, the following code is valid in the 3.x annotation model but will not compile in 4.x:

```java
// Spring Shell 3.x
@Option(longNames = "output", label = "FILE_PATH") String output
```

In Spring Shell 4.x, there is no direct replacement attribute for `label`:

```java
// Spring Shell 4.x
@Option(
        longName = "output",
        description = "Path of the report file to generate",
        required = true
) String output
```

Do not mechanically convert `label` into `description`. The two attributes have different purposes: `description` is a sentence explaining the option, not a placeholder displayed in place of the data type in the synopsis.

## Writing Clear Help in Spring Shell 4.x

Without labels, use the option's `description` to explain the value and the command's `help` to show syntax or concrete examples. `@Command(help = "...")` adds dedicated guidance for the command; the programmatic model has the corresponding `Command.Builder.help(String)`.

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(
            name = "report-export",
            description = "Export report to a file",
            help = """
                    Export a report to the specified path.

                    Syntax:
                      report-export --output=<file-path>

                    Example:
                      report-export --output=./reports/today.csv
                    """
    )
    public String export(
            @Option(
                    longName = "output",
                    description = "Path of the report file to generate",
                    required = true
            ) String output) {
        return "Created report at " + output;
    }
}
```

In this example:

- `description` concisely explains the meaning of the `--output` option.
- `help` provides usage with a `<file-path>` placeholder and a copyable sample command.
- `required = true` still controls whether the user must supply the option.

In Spring Shell 4.0.4, the detailed help builder generates sections for NAME, DESCRIPTION, SYNOPSIS, and sections for options, arguments, and aliases. The command's `help` content is placed inside the DESCRIPTION section. Thus, placeholders you write in `help` are textual guidance; they do not modify metadata or auto-generated placeholders in SYNOPSIS.

### How to Write Effective Help

When replacing labels with help text, prioritize the following details:

1. Write a short description focused on the business meaning of the option.
2. State the value format if there is a specific convention, e.g., `Date in ISO-8601 format (yyyy-MM-dd)`.
3. Include a complete syntax line in `help`, using intuitive placeholders like `<file-path>`, `<iso-date>`, or `<page-size>`.
4. Add at least one runnable command example with realistic values.
5. If an option has a default value, note the default clearly in the description when users need to know it.

Example help content:

```text
report-export --output=<file-path> --date=<yyyy-MM-dd>

Example:
report-export --output=./reports/sales.csv --date=2026-11-26
```

Users can immediately see the required format even though the auto-generated synopsis no longer carries custom placeholders.

## Registering Commands in Code in 4.x

The 4.x programmatic model also has no label on `CommandOption.Builder`. You can set `description` for each option and `help` for the whole command:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.CommandContext;

@Bean
Command reportExportCommand() {
    CommandOption outputOption = CommandOption.with()
            .longName("output")
            .description("Path of the report file to generate")
            .required(true)
            .type(String.class)
            .build();

    return Command.builder()
            .name("report-export")
            .description("Export report to a file")
            .help("Syntax: report-export --output=<file-path>. "
                    + "Example: report-export --output=./reports/today.csv")
            .options(outputOption)
            .execute((CommandContext context) -> {
                context.outputWriter().println("Report export request received.");
            });
}
```

`CommandOption.with()` provides a builder for option metadata. Available methods include `longName`, `shortName`, `description`, `required`, `defaultValue`, `value`, and `type`; there is no `label`. `Command.Builder.help(...)` holds command-level guidance, suitable for describing syntax and examples.

## Related Changes When Upgrading from 3.x to 4.x

In addition to removing labels, the migration guide lists several changes that often appear alongside them in option declarations:

| Item | Before 4.x | In 4.x |
|---|---|---|
| New annotation package | `org.springframework.shell.command.annotation` | `org.springframework.shell.core.command.annotation` |
| Command name attribute | `command` | `name` |
| Multiple long/short names per option | Arrays `longNames`/`shortNames` allowed | Single `longName` and `shortName` |
| Label | Available in help | Removed |
| Legacy `@ShellOption` | Present in 3.x | Removed |
| Command description and guidance | `description`, `help` | Continues using `description`, `help` |

Example migrating a method from 3.x to 4.x:

```java
// Spring Shell 3.x
@Command(command = "report-export")
public String export(
        @Option(longNames = "output", label = "FILE_PATH") String output) {
    return output;
}
```

```java
// Spring Shell 4.x
@Command(
        name = "report-export",
        help = "Syntax: report-export --output=<file-path>"
)
public String export(
        @Option(
                longName = "output",
                description = "Path of the report file to generate"
        ) String output) {
    return output;
}
```

During migration, check every occurrence of `label`, `longNames`, `shortNames`, `@ShellOption`, and the `command` attribute of `@Command`. Do not simply update imports while leaving old attributes unchanged.

## Testing Help Output

Test help output in both versions to ensure users understand what values to supply:

1. In 3.x, invoke `help <command>` and verify the label appears in SYNOPSIS and OPTIONS.
2. Verify that changing a label does not alter the option name or the value received by the parser.
3. With legacy `@ShellOption`, verify nothing relies on `label` because that model does not support it.
4. In 4.x, invoke `help <command>` and verify the option description is displayed.
5. Verify `@Command(help = ...)` or `Command.Builder.help(...)` content appears in the command guidance section.
6. Run the examples written in help to ensure documented syntax matches the parser.
7. Verify required options, default values, and type conversion still work independently of help text.
8. After upgrading versions, search for and remove any leftover `label` attributes to avoid compilation errors.

If your product needs to customize the entire help layout, inspect the extension points of your Spring Shell version and write tests for that output. Do not patch help strings to pretend labels are still option metadata.

## Common Errors

| Symptom | Possible cause | Solution |
|---|---|---|
| `label` is not recognized in `@Option` | Using Spring Shell 4.x | Remove `label`; use `description` and `@Command(help = ...)` |
| `.label(...)` fails to compile | 4.x `CommandOption.Builder` has no such method | Move explanatory content into `description` or `help` |
| Help still displays Java type instead of `FILE_PATH` | Expecting 3.x label behavior in 4.x | Write syntax with placeholders in command help text |
| Users mistake label for default value | Confusing label with `defaultValue` | Only use `defaultValue` to set runtime fallback values |
| Description is too long and hard to scan | Using description for the entire user guide | Keep description short; move examples and syntax to `help` |
| Legacy annotation does not show label | `@ShellOption` never supported labels | Switch to the new annotation model or programmatic registration in 3.x |
| 3.x code fails to compile after upgrade | Leftover `longNames`, `shortNames`, `command`, or `@ShellOption` | Switch to `longName`, `shortName`, `name`, and 4.x annotation package |

## References

- [Spring Shell 3.4.1 — Label](https://docs.spring.io/spring-shell/reference/options/label.html): purpose of labels, programmatic/annotation declarations, and help output examples.
- [Spring Shell 3.4.3 API — Option](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Option.html): the `label` attribute in the 3.x annotation model.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): rationale for removing option labels and option naming changes in 4.x.
- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): declaring options, descriptions, and command help.
- [Spring Shell 4.0.3 API — Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html): attributes still supported on `@Option` in 4.x.
- [Spring Shell 4.0.4 API — CommandOption](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html): option metadata structure without the label component.
- [Spring Shell 4.0.4 API — CommandOption.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.Builder.html): programmatic builder methods for options.
- [Spring Shell 4.0.3 API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html): `Command.Builder` and the command's help attribute.
