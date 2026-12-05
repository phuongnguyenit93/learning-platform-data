# Long Options and Short Options

A command often needs extra information to know the output format, file save path, processing scope, or execution mode. Spring Shell represents these values using named options. Users can pass an option by its long name, which is easy to read in scripts and documentation, or by its short name, which is convenient when typing in a terminal.

For example, the same format option can be invoked with `--format` or `-f`:

~~~text
report --format=json
report -f=json
~~~

Both of these forms pass the value `json` to the same command parameter. To design an easy-to-use CLI, you need to understand how to declare both names, value-passing syntax, Boolean rules, and the limits of the Spring Shell parser.

## 1. How is an option different from an argument?

An argument is a positional value. An option is a value identified by a name and a prefix:

| Input type | How it is written | How the framework identifies it |
|---|---|---|
| Argument | `report quarterly` | Based on the position of `quarterly` |
| Long option | `--format=json` | Based on the long name `format` |
| Short option | `-f=json` | Based on the short-name character `f` |

When a command has multiple parameters, options make the command line more self-descriptive. For example, `deploy production --region=ap-southeast-1` clearly shows that `production` is a positional argument, while the deployment region is bound to the name `region`.

In Spring Shell 4.x, an option is declared with the `@Option` annotation on a command method parameter. An argument is declared with `@Argument`. Options have names, while arguments have an index.

## 2. Long names and short names

A long name begins with two hyphens (`--`) and usually consists of multiple characters. A short name begins with a single hyphen (`-`) and consists of only one character:

~~~text
--format
-f
--output
-o
--dry-run
-d
~~~

Long names express the parameter's purpose, making them easy to read in documentation, terminal history, and scripts. Short names help users type faster during frequent operations. Both names can point to the same parameter:

~~~java
@Option(
        shortName = 'f',
        longName = "format",
        description = "Output file format"
)
String format
~~~

With this declaration, `--format` and `-f` are two ways to specify the same `format` option. Users do not have to pass both names; they only choose one form per invocation.

An option can also declare only a long name or only a short name. When one of the two is omitted, users can only invoke it using the remaining name. It is best to provide both for important options when a short name is meaningful and does not cause collisions.

## 3. Declaring with @Option in Spring Shell 4.x

`@Option` provides the following main attributes:

| Attribute | Type | Meaning |
|---|---|---|
| `longName` | `String` | Long name of the option, excluding the `--` prefix |
| `shortName` | `char` | Short-name character, excluding the `-` prefix |
| `description` | `String` | Short description displayed in help |
| `required` | `boolean` | Marks the option as required |
| `defaultValue` | `String` | Default value when the user does not pass the option |

Example of a command with both long and short options:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(name = "report", description = "Export report")
    public String export(
            @Option(
                    shortName = 'f',
                    longName = "format",
                    description = "Format csv or json",
                    defaultValue = "csv"
            )
            String format,
            @Option(
                    shortName = 'o',
                    longName = "output",
                    description = "Output file path",
                    required = true
            )
            String output) {

        return "Exporting report in " + format
                + " format to " + output;
    }
}
~~~

In this example, `format` is optional because it has `defaultValue`, whereas `output` is required. When the user omits `format`, the command receives the default value `csv`. If `output` is missing, the framework reports an input error because the option is marked `required = true`.

## 4. Ways to pass values

Spring Shell 4.x supports two ways of writing each name form:

| Option form | Attached with `=` | Separated by whitespace |
|---|---|---|
| Long name | `--format=json` | `--format json` |
| Short name | `-f=json` | `-f json` |

Therefore, the following commands are equivalent:

~~~text
report --format=json --output=reports/q1.json
report --format json --output reports/q1.json
report -f=json -o=reports/q1.json
report -f json -o reports/q1.json
~~~

Do not include prefixes in annotation attributes. Declare `longName = "format"` and `shortName = 'f'`; do not declare `longName = "--format"` or `shortName = '-f'`.

## 5. Options can appear in multiple positions

Options and arguments can be written in different orders. The parser identifies an option by its name rather than its position:

~~~text
report quarterly --format=json --output=q1.json
report --format=json quarterly --output=q1.json
report --output=q1.json quarterly -f=json
~~~

In all three commands, `quarterly` remains the positional argument, `format` still receives `json`, and `output` still receives `q1.json`.

For commands with multiple arguments or subcommands, prefer named options for values that could easily be confused. This makes the command line clearer when read back in scripts or logs.

## 6. Values with spaces and quotes

If an option value contains spaces, enclose the entire value in single or double quotes:

~~~text
report --output="reports/quarter one.json"
report -o 'reports/quarter one.json'
~~~

The outer quotes do not become part of the value. You can use the other quote style inside the value:

~~~text
report --label="Director's report"
report --label='Report named "Quarter One"'
~~~

If you need to include the same quote style as the outer quotes inside the value, escape that quote with a backslash:

~~~text
report --label="The \"final\" report"
report --label='It\'s final'
~~~

These rules belong to Spring Shell's parser. Do not assume that the operating system shell will expand environment variables, wildcards, or command substitutions in strings passed to Spring Shell.

## 7. Boolean options must have a value in 4.x syntax

A common point of confusion is that Boolean options are often called "flags" in CLI tools. However, Spring Shell 4.x's default parser syntax requires every specified option to have a value, including Boolean options. The explicit syntax is:

~~~text
deploy --dry-run=true
deploy --dry-run=false
deploy -d=true
deploy -d false
~~~

Example declaration:

~~~java
@Option(
        shortName = 'd',
        longName = "dry-run",
        description = "Dry run, do not write changes",
        defaultValue = "false"
)
boolean dryRun
~~~

When the user omits the option, the default value is `false`. When dry-run mode needs to be enabled, pass `--dry-run=true` or `-d=true`.

Do not write `-abc` to bundle three short options in the default 4.x parser. Short options do not support character bundling; write each option separately and pass its corresponding value. For example, if `a`, `b`, and `c` are all Boolean options:

~~~text
tool -a=true -b=true -c=false
~~~

Some older Spring Shell 3.x documentation or examples describe using Booleans as valueless flags and bundling short options. When working with Spring Shell 4.x, follow the 4.x parser syntax above; do not apply legacy version behavior to new applications.

## 8. Naming conventions for user-friendly options

Keep naming consistent across the entire CLI:

- Use long names that clearly describe the purpose, such as `--output`, `--format`, `--dry-run`, `--page-size`.
- Use memorable short names for frequently used options, such as `-o`, `-f`, `-d`, `-p`.
- Avoid using the same short character for two different meanings in the same command.
- Avoid overly generic names like `--value` or `--type` when more specific names are possible.
- Keep the same meaning for options shared across multiple commands. For example, `-o` can consistently mean output where appropriate.
- Describe options in a short sentence, specifying units or valid value sets if important.

Long names should use kebab-case for readability, such as `--output-file` or `--include-headers`. Short names are only a single character, so choose them carefully; not every option needs a short name.

## 9. Default values, required options, and validation

An option can be marked required with `required = true`, or given a default value with `defaultValue`. These two approaches serve different scenarios:

| Requirement | Declaration | Behavior |
|---|---|---|
| User must specify | `required = true` | Missing option makes input invalid |
| A ready-to-use fallback exists | `defaultValue = "csv"` | Omitting the option uses `csv` |
| Value needs checking | Bean Validation or check in command/service | Rejects out-of-rule values |

Example restricting format:

~~~java
import jakarta.validation.constraints.Pattern;

@Option(
        shortName = 'f',
        longName = "format",
        defaultValue = "csv",
        description = "Format csv or json"
)
@Pattern(regexp = "csv|json")
String format
~~~

Bean Validation must be configured in the application. If validation is not yet enabled, you can validate directly inside the command and return a clear message. Do not rely solely on help descriptions to protect business data.

## 10. Help and option discoverability

`description` helps users understand an option's meaning when viewing command help. Write specific descriptions and keep them consistent with actual usage:

~~~java
@Option(
        shortName = 'o',
        longName = "output",
        description = "Destination file to write report",
        required = true
)
String output
~~~

An option with both long and short names still represents a single value. In usage documentation, show both forms side by side, such as `--output`, `-o`, so users know they are interchangeable.

When testing a new command, run the shell's `help` or help for that command to confirm that option names, descriptions, and required status are published accurately. If an option does not appear, check that the command bean is registered and the annotation is placed on the right command method parameter.

## 11. Usage examples and results

With `ReportCommands` above, the following commands are valid:

~~~text
report --output=reports/monthly.csv
report -o reports/monthly.csv
report --format=json --output=reports/annual.json
report -f=json -o=reports/annual.json
~~~

The first two commands use the default value `csv`. The last two choose `json`. If `--output` or `-o` is omitted, the command fails validation because output is a required option.

When reading a command line, you can analyze it in sequence:

1. Identify the command and subcommand.
2. Find long options starting with `--` and short options starting with `-`.
3. Read the value after `=` or in the next token.
4. Strip outer quotes from quoted values.
5. Check whether the option is declared, required, or has a default value.
6. Perform type conversion and validation before calling business logic.

## 12. Common errors

| Symptom | Cause | Fix |
|---|---|---|
| `--format` is not recognized | Long name declared differently or not declared | Check `longName` and spelling |
| `-f` is not recognized | `shortName` not declared or wrong character used | Check `shortName = 'f'` |
| Value is split into multiple parts | Value contains spaces without quotes | Enclose the value in single or double quotes |
| Boolean option reports missing value | Option invoked without passing `true` or `false` | Use `--dry-run=true` or `-d=false` |
| `-abc` does not work | Trying to bundle multiple short options | Write each option separately |
| Missing required option | Option declared `required = true` but not provided | Add the option or adjust command requirements |
| Prefix mistakenly used in annotation | Included `--` or `-` in the name attribute | Write only the bare name or single character |
| Default value not as expected | `defaultValue` not declared or checking the wrong parameter | Check metadata and the actual received value |

## 13. Hands-on exercise

Create a `backup` command that accepts the following options:

- `--source`, short name `-s`: source directory, required.
- `--destination`, short name `-d`: destination directory, defaults to `backup`.
- `--compress`, short name `-c`: Boolean, defaults to `false`.
- `--format`, short name `-f`: `zip` or `tar` format, defaults to `zip`.

Try the following invocations:

~~~text
backup --source=documents
backup -s documents -d archive
backup --source=documents --compress=true --format=tar
backup -s=documents -c=false -f=zip
~~~

Then verify for yourself:

1. Do the long name and short name map to the same parameter?
2. When `--destination` is omitted, is the default value used?
3. When `--source` is omitted, does the framework report a missing required option?
4. Does `--compress` require passing `true` or `false` in 4.x syntax?
5. Is the line `backup -sc` accepted? Why?

## References

- [Spring Shell – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell API – @Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [Spring Shell – Options](https://docs.spring.io/spring-shell/reference/options/index.html)
- [Spring Shell – Option Types](https://docs.spring.io/spring-shell/reference/options/types.html)
