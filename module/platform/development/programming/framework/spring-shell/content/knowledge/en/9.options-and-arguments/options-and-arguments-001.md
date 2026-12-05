# Named Options vs. Positional Arguments

When invoking a command, users can pass data in two main ways: **named options** and **positional arguments**. Named options are identified by a key such as `--format` or `-f`; positional arguments are identified by their order of appearance such as `copy <source> <destination>`. Spring Shell supports both approaches and maps them to command parameters.

Properly distinguishing between these two input types makes commands easier to read, easier to use in scripts, and less ambiguous when there are multiple parameters. In Spring Shell 4.x, the `@Option` annotation declares a named parameter, while `@Argument` declares a positional parameter.

## Two Ways to Pass Data

Suppose we have a command to export a customer report. The user needs to specify the data scope, file format, and row limit:

```text
customer-report all --format csv --limit 50
```

In this example:

- `all` is the first positional argument, specifying the report scope.
- `--format csv` is a named option, specifying the format.
- `--limit 50` is a named option, specifying the row limit.

Named options and positional arguments differ in how the parser determines the meaning of a value:

| Criterion | Named option | Positional argument |
|---|---|---|
| Identification | Based on short or long name, usually prefixed with `-` or `--` | Based on position in the argument sequence |
| Examples | `--format csv`, `-f csv` | `all`, `C1024`, `report.csv` |
| Ordering | Order can be changed while preserving meaning | Order determines which parameter receives the value |
| Readability | The key name explains the purpose of the value | The user must know the parameter order |
| Suitable for | Optional settings, filters, modes, configuration values | Resource names, identifiers, or short operation sequences with a natural order |

Positional arguments are usually concise for the primary values of an operation. Named options are suitable for parameters that can vary independently, especially when a command has many settings.

## Declaration in Spring Shell 4.x

Spring Shell 4.x uses `@Argument` and `@Option` on command method parameters. `@Argument` requires an `index`; indexing starts at `0`. `@Option` declares the long name, short name, description, whether it is required, and its default value.

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class CustomerReportCommands {

    @Command(name = "customer-report", description = "Export customer report")
    public String export(
            @Argument(index = 0, description = "Report scope",
                    defaultValue = "all") String scope,
            @Option(shortName = 'f', longName = "format",
                    description = "Output format",
                    defaultValue = "table") String format,
            @Option(longName = "limit",
                    description = "Maximum number of rows",
                    defaultValue = "100") int limit) {

        return "Export report: scope=" + scope
                + ", format=" + format
                + ", limit=" + limit;
    }
}
```

In the method above:

- `scope` is positional argument index `0`. If the user omits this argument, the default value is `all`.
- `format` is an option with long name `--format` and short name `-f`. The default value is `table`.
- `limit` is an option named `--limit`. Spring Shell converts the input value to `int`; if omitted, the default value is `100`.

Users can invoke the command in several ways:

```text
shell:>customer-report all --format csv --limit 50
Export report: scope=all, format=csv, limit=50

shell:>customer-report --limit=50 -f=csv all
Export report: scope=all, format=csv, limit=50

shell:>customer-report
Export report: scope=all, format=table, limit=100
```

Spring Shell 4.x allows placing options and arguments in any order. Even when `--limit` comes before `all`, the parser still recognizes it as a named option and assigns `all` to the first positional argument.

## Option Short Names and Long Names

An option can have both a long name and a short name. The long name usually describes its purpose clearly, while the short name is convenient for quick typing in the terminal.

```java
@Option(shortName = 'f', longName = "format") String format
```

The following two invocations are equivalent:

```text
customer-report --format csv
customer-report -f csv
```

Spring Shell 4.x also supports placing an equals sign between the name and the value:

```text
customer-report --format=csv
customer-report -f=csv
```

Long names are typically used in scripts or documentation because they are easy to read. Short names are useful when users invoke a command frequently and want to reduce typing. Avoid creating hard-to-remember or duplicate short names across options.

In the Spring Shell 4.x annotation API, `@Option` uses singular `longName` and `shortName`. Spring Shell 3.x uses array-based `longNames` and `shortNames`. Make sure to use the right package and attribute names for your project's version.

## Positional Arguments and the Index

Positional arguments are mapped by their order of appearance in the input portion not bound to an option. The `index` in `@Argument` starts at `0`:

```java
@Command(name = "copy")
public String copy(
        @Argument(index = 0, description = "Source path") String source,
        @Argument(index = 1, description = "Destination path") String destination) {
    return "Copy " + source + " -> " + destination;
}
```

The command is invoked as follows:

```text
shell:>copy ./input.csv ./backup/input.csv
Copy ./input.csv -> ./backup/input.csv
```

Swapping the order of the two values changes the meaning of the command:

```text
shell:>copy ./backup/input.csv ./input.csv
```

The parser still assigns the first argument to `source` and the second argument to `destination`. Spring Shell cannot automatically infer that the user intended to swap their roles.

If a command has multiple positional arguments, provide a clear description for each argument and ensure the order has a natural meaning. When the number of parameters grows or a parameter is frequently changed independently, converting it to a named option helps reduce confusion.

## Using @Arguments for Multiple Positional Values

When a command accepts a variable number of arguments, Spring Shell 4.x supports `@Arguments` on an array or collection parameter. By default, this annotation collects all remaining arguments. Starting in Spring Shell 4.0.2, you can set `arity` to limit the number of arguments collected.

```java
import java.util.List;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Arguments;

@Command(name = "greet-many", description = "Greet multiple people")
public String greetMany(@Arguments List<String> names) {
    return "Hello " + String.join(", ", names);
}
```

Example invocation:

```text
shell:>greet-many Lan Minh An
Hello Lan, Minh, An
```

If the command also has options, the parser still recognizes options by name and collects the positional tokens into the collection:

```java
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "greet-many")
public String greetMany(
        @Option(shortName = 's', longName = "suffix",
                defaultValue = "!") String suffix,
        @Arguments List<String> names) {
    return "Hello " + String.join(", ", names) + suffix;
}
```

```text
shell:>greet-many Lan Minh --suffix=.
Hello Lan, Minh.
```

When setting `arity`, clearly define how many elements the collection receives. If a command has multiple groups of arguments, you can use collections with separate arities to avoid capturing the wrong data. Avoid using a positional collection for every case; when each value has its own distinct meaning, `@Argument(index)` is clearer.

## Required, Optional Options and Default Values

`@Option` in Spring Shell 4.x has `required` and `defaultValue`. Per the 4.0.3 API, `required` defaults to `false`. Explicitly declare required options so the shell can report an error when the user omits them.

```java
@Command(name = "user-find")
public String find(
        @Option(longName = "id", required = true,
                description = "User ID") String id,
        @Option(longName = "detail", defaultValue = "false",
                description = "Show detailed information") boolean detail) {
    return "id=" + id + ", detail=" + detail;
}
```

Example invocations:

```text
shell:>user-find --id U1024
id=U1024, detail=false

shell:>user-find --detail true --id U1024
id=U1024, detail=true
```

If `--id` is missing, Spring Shell reports an error because it is a required option. If `--detail` is omitted, the default value `false` is used.

In Spring Shell 4.x's default parser syntax, options always require a value, including boolean options. Therefore, pass `--detail true` or `--detail=false`; writing just `--detail` without a value is not a boolean flag syntax supported by the default parser. Option names are used to distinguish them from positional arguments.

`@Argument` can also declare `defaultValue`. However, positional arguments usually represent the primary data of the operation. Only set a default when there is a genuinely sensible value if the user omits it, such as a default report scope of `all`.

## How the Parser Distinguishes Options and Arguments

Spring Shell 4.x supports the following syntax forms:

| Syntax | Example | Meaning |
|---|---|---|
| Long option, space-separated | `--format csv` | `csv` is the value of `format` |
| Long option, equals sign | `--format=csv` | `csv` is the value of `format` |
| Short option, space-separated | `-f csv` | `csv` is the value of option `f` |
| Short option, equals sign | `-f=csv` | `csv` is the value of option `f` |
| Positional argument | `copy source.txt target.txt` | `source.txt` is argument index 0, `target.txt` is index 1 |

The parser allows mixing options and arguments on the same line, for example:

```text
customer-report all --format csv --limit 50
customer-report --format csv all --limit 50
customer-report --limit 50 all --format csv
```

All three forms assign `all` to `scope`, `csv` to `format`, and `50` to `limit`. Arguments are indexed separately in their own order; options do not occupy an argument position.

Short options cannot be grouped together like `-abc` in the default 4.x parser. Write each option separately, such as `-a true -b value -c 10` if the command declares the corresponding options. For options whose values start with a hyphen, use the equals-sign form or wrap the value in quotes to avoid mistaking it for a new option.

## When to Choose Which Type?

Choose positional arguments when the value is primary, required, and has a natural order. For example:

```text
copy <source> <destination>
user-find <user-id>
```

Choose named options when the value is an additional setting, can change independently, or needs to be easy to read in scripts:

```text
copy input.csv backup.csv --overwrite true
user-find U1024 --detail true --format json
```

In the `copy` example, `source` and `destination` are the two primary subjects of the operation. `overwrite` is an execution policy, so it uses a named option. For `user-find`, `user-id` is the target to look up, while `detail` and `format` control how the result is presented.

| Scenario | Recommendation |
|---|---|
| One or two primary values with a natural order | Use `@Argument(index = ...)` |
| Multiple optional settings | Use `@Option` |
| Users frequently need to change parameter order | Prefer named options |
| Accepting a variable-length list of values | Use `@Arguments` |
| Many positional arguments that are easily swapped | Convert some parameters into named options |
| Need long-term script compatibility | Use clear option names and keep argument order stable |

Spring Shell documentation recommends preferring named options when possible, especially when a command has subcommands, because multiple bare values next to each other easily become ambiguous.

## Notes When Using Spring Shell 3.x

Spring Shell 3.x has two annotation models during its transition period: the new model uses `@Command` and `@Option`, and the legacy model uses `@ShellMethod` and `@ShellOption`. The programmatic model uses `CommandRegistration`.

In the 3.x programmatic model, `CommandRegistration.Builder` can declare an option with `withOption()`. If you need to map a bare token (without `--name`) to a specific option, the builder provides `position(int)`:

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("greet")
        .withOption()
            .longNames("name")
            .required()
            .position(0)
            .and()
        .withTarget()
            .function(context -> "Hello " + context.getOptionValue("name"))
            .and()
        .build();
```

With this registration, a bare token at position `0` can be mapped to the `name` option. This is a secondary mapping mechanism for arguments not yet recognized by name. Without declaring `position`, the command may report a missing required option when the user only enters a bare token:

```text
shell:>greet Lan
Hello Lan
```

Do not confuse `position(0)` of `CommandRegistration` in 3.x with `@Argument(index = 0)` in the 4.x annotation API. `position` assigns the position of a bare token to an option registration; `@Argument` explicitly marks a method parameter as a positional argument. Both mechanisms serve a similar purpose but belong to different models and have different configuration styles.

Annotation attribute names also differ across versions:

| Version | Option declaration |
|---|---|
| Spring Shell 3.4.x new annotation model | `@Option(longNames = "format", shortNames = 'f')` |
| Spring Shell 3.4.x programmatic | `withOption().longNames("format").shortNames('f')` |
| Spring Shell 4.0.x | `@Option(longName = "format", shortName = 'f')` |

Always check the package and Javadoc for the exact version before copying examples. The 4.x API uses the `org.springframework.shell.core.command.annotation` package; Spring Shell 3.x uses `org.springframework.shell.command.annotation`.

## Testing Input Mapping

When testing a command that has both named options and positional arguments, verify that the parser assigns each value properly in these cases:

1. Passing all arguments and options in the usual order.
2. Moving options before or after the arguments.
3. Using both the long name and short name of an option.
4. Using both `--key=value` and `--key value` forms.
5. Omitting options that have default values.
6. Omitting required options and confirming a clear error message.
7. Omitting arguments without default values and confirming the shell handles it properly.
8. Passing too many or too few values to `@Arguments` with a limited arity.
9. Passing a value containing spaces in quotes to confirm a single value is not split into multiple tokens.
10. With Spring Shell 3.x programmatic commands, testing both with and without `position`.

Example test cases for the report command:

| Input | Expected result |
|---|---|
| `customer-report all --format csv --limit 50` | `scope=all`, `format=csv`, `limit=50` |
| `customer-report --limit 50 --format=csv all` | Same result as above |
| `customer-report` | Uses `all`, `table`, `100` |
| `customer-report all --limit many` | Conversion error because `limit` requires an integer |
| `customer-report --unknown x all` | Error for undeclared option |

You should test both the command method and parser integration. Calling the Java method directly does not test whether Spring Shell properly distinguishes options from arguments on the command line.

## Common Errors

| Symptom | Possible cause | Solution |
|---|---|---|
| Value assigned to the wrong parameter | Too many positional arguments or incorrect index | Name them clearly in `@Option`, check `@Argument` indices |
| Reordering values causes the command to behave incorrectly | Values are positional arguments | Use named options for parameters whose order may change |
| Shell reports missing option despite entering a bare token | Option registration lacks `position` mapping in the 3.x programmatic model | Add `.position(index)` if intending to map a bare token to the option |
| `--flag` reports a missing value | Default 4.x parser requires a value even for boolean options | Pass `--flag true` or `--flag=false` |
| `-abc` does not work | Default 4.x parser does not support grouped short options | Write each option separately |
| Value with spaces gets split | Value is not wrapped in quotes | Use `--message "Hello Spring Shell"` or `"Customer Name"` |
| `longName` or `longNames` fails to compile | Using attribute name from another version | 3.x uses `longNames`, 4.x uses `longName` |

## References

- [Spring Shell 4.0.3 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): how to declare `@Option`, `@Argument`, `@Arguments`, parsing rules, and option/argument ordering.
- [Spring Shell 4.0.3 API — Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html): long name, short name, required, and defaultValue.
- [Spring Shell 4.0.3 API — Argument](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html): index, description, and default value of positional arguments.
- [Spring Shell 4.0.3 API — Arguments](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Arguments.html): mapping multiple arguments into an array or collection and arity.
- [Spring Shell 3.4.1 — Positional](https://docs.spring.io/spring-shell/reference/options/positional.html): mapping bare tokens using `CommandRegistration.Builder.position(int)`.
- [Spring Shell 3.4.3 API — Option](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Option.html): option attribute names in the 3.x annotation model.
- [Spring Shell 3.4.3 — Programmatic Option](https://docs.spring.io/spring-shell/reference/3.4/options/basics/programmatic.html): declaring options using `CommandRegistration`.
