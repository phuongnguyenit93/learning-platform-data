# Short Descriptions, Detailed Help, and Parameter Labels

A well-designed command should explain how to use it on its own. When users type `help`, they need to recognize the right command from a short description. When they type `help <command>`, they need to see syntax, parameters, data types, and default values. In the synopsis, a label such as `FILE`, `USERNAME`, or `YYYY-MM-DD` helps users understand what value to pass without guessing from a Java type name.

Spring Shell provides `description` and `help` attributes for commands, along with descriptions for each argument and option. Some versions also support dedicated option labels. It is important to distinguish features by version: Spring Shell 3.4 includes `label` in the new option API, whereas Spring Shell 4.0.3's annotation API and `CommandOption` model no longer have this attribute. This lesson explains the usage and limits of each release line.

## 1. Three Layers of Help Information

A command's help typically has three layers:

| Layer | Purpose | Where declared |
|---|---|---|
| Short description | Helps users recognize the command in a listing | `@Command(description = ...)` or `Command.Builder.description(...)` |
| Detailed help | Explains syntax, caveats, and invocation examples | `@Command(help = ...)` or `Command.Builder.help(...)` |
| Parameter details | Explains arguments/options and hints at expected values | `@Argument(description = ...)`, `@Option(description = ...)`; option `label` in Spring Shell 3.4 |

These three layers complement one another. Description should be brief so command lists are easy to scan. Help should guide users through a concrete task. Parameter descriptions and labels should explain each value right next to the syntax.

## 2. Discovering Help with the help Command

Spring Shell provides the built-in `help` command with three main usages:

| Invocation | Result |
|---|---|
| `help` | Lists registered commands with short descriptions |
| `help report export` | Displays command name, synopsis, arguments, options, types, required status, and defaults |
| `report export --help` or `report export -h` | Displays the short help string declared by the command |

Example command listing:

~~~text
AVAILABLE COMMANDS

Report Management
    report export: Export a report to a file
    report preview: Preview a report

User Management
    user create: Create a user account
~~~

Example detailed help:

~~~text
NAME
    report export - Export a report to a file

SYNOPSIS
    report export <period> --output FILE [--format FORMAT]

OPTIONS
    --output FILE
        Destination file for the exported report.
        [Mandatory]

    --format FORMAT
        Output format.
        [Optional, default = csv]
~~~

This is an illustrative output. Actual content and alignment depend on command metadata, the help template, and the Spring Shell version.

## 3. Writing Short Descriptions with description

For commands declared with annotations, `@Command` has a `description` attribute. This description appears in the `help` listing.

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(
            name = "report export",
            description = "Export a report to a file"
    )
    public String export() {
        return "Report exported.";
    }
}
~~~

A useful description usually answers two questions: what does the command do, and what target does it act on?

| Unclear description | Clearer description |
|---|---|
| `Process data` | `Import customer records from a CSV file` |
| `Run report` | `Export a sales report to a file` |
| `User operation` | `Disable a user account` |
| `Check` | `Show the current connection status` |

Use concrete verbs such as `Create`, `Export`, `List`, `Validate`, `Connect`, or `Delete`. Avoid stuffing full usage guides into `description`, because the command list will become long and hard to scan.

`value` is an alias for `description`, so these two declarations mean the same thing:

~~~java
@Command(name = "report export", description = "Export a report")
~~~

~~~java
@Command(name = "report export", value = "Export a report")
~~~

Prefer `description` in code to make the attribute's intent explicit.

## 4. Writing Detailed Help with help

The `help` attribute on `@Command` is the string displayed when a user passes `--help` or `-h` to the command. Its content should focus on usage:

- Purpose and outcome of the command.
- A copyable Usage line.
- Meaning of important choices.
- Examples of common invocations.
- Notes on prerequisites or side effects of the operation.

Example:

~~~java
@Command(
        name = "report export",
        description = "Export a report to a file",
        help = "Export a report for the selected period.\n"
                + "Usage: report export <period> --output=<file> "
                + "[--format=<csv|json>]\n"
                + "Example: report export monthly "
                + "--output=reports/monthly.csv\n"
                + "Example: report export quarterly "
                + "--output=reports/q1.json --format=json"
)
public String export(/* parameters */) {
    // ...
}
~~~

Users can view this section with:

~~~text
report export --help
report export -h
~~~

The help string is application-authored text. Spring Shell does not automatically synchronize the Usage line inside this string with the method signature. When you change option names, required flags, or default values, update the examples and test them again.

## 5. Describing Arguments and Options

Details in `help <command>` are built from parameter metadata.

For arguments, `@Argument` provides:

- `index`: zero-based argument position.
- `description`: explains the meaning of the value.
- `defaultValue`: value used when the argument is omitted.

For options in Spring Shell 4.x, `@Option` provides:

- `longName` and `shortName`: long and short names.
- `description`: short description of the option.
- `required`: marks an option as required.
- `defaultValue`: default value.

Example:

~~~java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(
        name = "report export",
        description = "Export a report to a file"
)
public String export(
        @Argument(
                index = 0,
                description = "Reporting period, for example monthly or quarterly"
        )
        String period,
        @Option(
                longName = "output",
                description = "Destination path for the exported file",
                required = true
        )
        String output,
        @Option(
                shortName = 'f',
                longName = "format",
                description = "Output format: csv or json",
                defaultValue = "csv"
        )
        String format) {

    return "Exported " + period + " report to " + output
            + " as " + format;
}
~~~

Descriptions should explain meaning to the user rather than merely repeating variable names. For example, `Destination path for the exported file` is more helpful than `The output`.

## 6. Option Labels in Spring Shell 3.4

A parameter label is a word or phrase shown in place of the data type name in the synopsis. For instance, instead of only showing:

~~~text
report export --output String
~~~

help can display:

~~~text
report export --output FILE
~~~

`FILE` tells users that the expected input is a file path. Similarly, you can use `USERNAME`, `EMAIL`, `YYYY-MM-DD`, `PORT`, or `FORMAT`.

Spring Shell 3.4 supports option labels via the new option API:

~~~java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(command = "report export", description = "Export a report")
    public String export(
            @Option(
                    longNames = "output",
                    label = "FILE",
                    description = "Destination file"
            )
            String output) {
        return "Exporting to " + output;
    }
}
~~~

Labels can also be set via the programmatic `CommandRegistration` API:

~~~java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration.Builder builder = CommandRegistration.builder()
        .command("report export");

builder.withOption()
        .longNames("output")
        .label("FILE")
        .description("Destination file")
        .and();

// Add the target and required metadata before calling builder.build().
~~~

When the user runs `help report export`, the label is used in the synopsis and options section instead of the default type name. Example:

~~~text
SYNOPSIS
    report export --output FILE

OPTIONS
    --output FILE
        Destination file
        [Mandatory]
~~~

A label only affects how help describes the value. It does not rename the option, change how the parser reads input, or perform validation on its own. Users still type:

~~~text
report export --output=reports/monthly.csv
~~~

Labels should be short, uppercase, and indicate the expected kind of value. Avoid long sentences or repeating the entire description.

## 7. Important Notes When Using Spring Shell 4.x

Do not copy the `label` attribute from Spring Shell 3.4 examples into 4.x annotations without checking the API.

In Spring Shell 4.0.3:

- `org.springframework.shell.core.command.annotation.Option` has `shortName`, `longName`, `description`, `required`, and `defaultValue`.
- This annotation does not have a `label` attribute.
- `CommandOption` is a record holding name, description, required, default value, value, and type; this record has no label field either.
- `@Argument` has `index`, `description`, and `defaultValue`, with no label.

Spring Shell 3.4's `@Command` also differs from the 4.x API: 3.4 uses the `command` attribute for naming and has no `help` attribute. In 3.4, the `help <command>` page is built from registration metadata; option labels make the synopsis easier to read. The `name` and `help` attributes in the 4.x examples belong to the new 4.x API.

Therefore, code using `@Option(label = "FILE")` from Spring Shell 3.4 will not compile if ported directly to the 4.x annotation API. In 4.x, convey value hints through `description` and give clear syntax in `@Command(help = ...)`:

~~~java
@Command(
        name = "report export",
        description = "Export a report to a file",
        help = "Usage: report export <period> --output=<FILE>\n"
                + "Example: report export monthly "
                + "--output=reports/monthly.csv"
)
public String export(
        @Argument(
                index = 0,
                description = "Reporting period, e.g. monthly"
        )
        String period,
        @Option(
                longName = "output",
                description = "Destination file (FILE)",
                required = true
        )
        String output) {
    return "Exported " + period + " report to " + output;
}
~~~

In the 4.x example, `FILE` is a hint written into help and description, not dedicated parser label metadata. This keeps documentation easy to understand without referencing APIs that do not exist in the running version.

| Version | How commands and option labels are described |
|---|---|
| Spring Shell 3.4 new annotation API | `@Command(command = ...)`; `@Option(label = "FILE")` |
| Spring Shell 3.4 programmatic API | `CommandRegistration.OptionSpec.label("FILE")` |
| Spring Shell 3.4 legacy annotations | Label not supported according to 3.4 docs |
| Spring Shell 4.0.3 | `@Command(name = ..., help = ...)`; no `label` on `@Option`/`CommandOption`, use description and help string |

When upgrading, review package imports. 3.4 annotations use `org.springframework.shell.command.annotation`, while 4.x annotations use `org.springframework.shell.core.command.annotation`. Changing only the package import while keeping `label` will still fail because the 4.x API changed.

## 8. Describing Commands with Command.Builder

For commands registered as `Command` beans, descriptions and help can be set through the builder:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class ReportCommandConfiguration {

    @Bean
    Command reportStatusCommand() {
        return Command.builder()
                .name("report status")
                .group("Report Management")
                .description("Show the report generation status")
                .help("Show the current report generation status.\n"
                        + "Usage: report status\n"
                        + "Example: report status")
                .execute(context -> {
                    context.outputWriter().println("No report is running.");
                })
                .build();
    }
}
~~~

In Spring Shell 4.x, the builder provides `description(...)`, `help(...)`, `group(...)`, `aliases(...)`, `arguments(...)`, and `options(...)`. The builder's option model does not provide a separate label; use descriptions and help strings to explain expected values.

## 9. Guidelines for Writing description, help, and label

Consistent conventions make help easy to read:

| Element | Write | Avoid |
|---|---|---|
| Description | One short sentence starting with a verb | Long paragraphs or vague sentences |
| Help | Usage, important notes, runnable examples | Repeating description without adding guidance |
| Argument description | Meaning and order of the value | Unexplained Java variable names |
| Option description | Purpose, format, or allowed value set | Merely repeating the option name |
| Label (3.4) | `FILE`, `EMAIL`, `PORT`, `YYYY-MM-DD` | Long sentences or concrete example values |

For labels, choose the data type name or role of the value. `FILE` fits a path; `OUTPUT_PATH` fits when distinguishing an output path from an input file. Do not use `reports/monthly.csv` as a label because that is a sample value, not a parameter type name.

## 10. Testing Help with ShellTestClient

When writing tests, verify both short descriptions and detailed help content. Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = ReportCommands.class)
class ReportCommandsHelpTests {

    @Autowired
    ShellTestClient client;

    @Test
    void listsTheShortCommandDescription() throws Exception {
        ShellScreen screen = client.sendCommand("help");

        ShellAssertions.assertThat(screen)
                .containsText("report export")
                .containsText("Export a report to a file");
    }

    @Test
    void showsDetailedParameterInformation() throws Exception {
        ShellScreen screen = client.sendCommand("help report export");

        ShellAssertions.assertThat(screen)
                .containsText("--output")
                .containsText("Destination path for the exported file");
    }

    @Test
    void showsTheCommandHelpString() throws Exception {
        ShellScreen screen = client.sendCommand("report export --help");

        ShellAssertions.assertThat(screen)
                .containsText("Usage: report export")
                .containsText("reports/monthly.csv");
    }
}
~~~

With Spring Shell 3.4, you can add an assertion for the `FILE` label in the synopsis. With 4.x, check that the description and help string contain the expected value hint. Assert key phrases rather than comparing full output strings, because templates may alter whitespace and alignment.

## 11. Common Mistakes

| Symptom | Cause | How to fix |
|---|---|---|
| `help` list is missing descriptions | `description` is not declared | Add a short description to `@Command` or the builder |
| `help <command>` lacks parameter info | Missing descriptions on arguments/options | Add `@Argument(description = ...)` and `@Option(description = ...)` |
| `--help` displays barebones text | Help string is too short or lacks Usage | Add syntax, caveats, and examples |
| Synopsis shows confusing `String` type | Label not set on a version that supports it | Use `label` in 3.4; use description and help string in 4.x |
| `@Option(label = "FILE")` fails to compile | Using the Spring Shell 4.x annotation API | Remove `label`, move the hint into description/help |
| Label appears but parser does not change | Label only affects help output | Continue using the real option name when invoking the command |
| Examples in help fail | Option names or parameters changed without updating help | Run every example and keep it synced with metadata |
| Help is overly long | Description contains detailed instructions | Move long content to the help string or separate docs |

## 12. Hands-on Exercise

Create a `user import` command with these requirements:

- Description: `Import user records from a CSV file`.
- Help: includes Usage and two examples, one basic and one specifying pre-validation mode.
- First argument is the user group name, with a clear description.
- Option `--file`, required, described as the input CSV file path.
- Option `--mode`, defaults to `validate`, accepts only `validate` or `import`.
- In Spring Shell 3.4, set the `--file` option label to `FILE`.
- In Spring Shell 4.x, convey the `FILE` hint in description and help string.

Try these commands:

~~~text
help
help user import
user import --help
user import customers --file=data/customers.csv
user import customers --file=data/customers.csv --mode=import
~~~

Afterwards, self-check:

1. Is the description short and accurate about the action?
2. Does the help string include Usage and runnable examples?
3. Does `help user import` accurately describe arguments and options?
4. Does the `FILE` label appear properly in Spring Shell 3.4?
5. When using Spring Shell 4.x, does the code avoid the nonexistent `label` attribute?

## References

- [Spring Shell 4.0.3 – Built-in Help](https://docs.spring.io/spring-shell/reference/commands/builtin/help.html)
- [Spring Shell 4.0.3 – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.0.3 API – @Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 4.0.3 API – @Argument](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html)
- [Spring Shell 4.0.3 API – @Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [Spring Shell 4.0.3 API – CommandOption](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html)
- [Spring Shell 3.4.3 – Option label](https://docs.spring.io/spring-shell/reference/options/label.html)
- [Spring Shell 3.4.3 API – @Option](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Option.html)
