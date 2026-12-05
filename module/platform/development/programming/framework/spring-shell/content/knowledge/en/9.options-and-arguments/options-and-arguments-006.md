# Argument Positions in the 3.x Option Model

In Spring Shell 3.x, when declaring commands with `CommandRegistration`, inputs are described primarily as options. Users can pass an option by name such as `--source report.csv`, or enter values directly after the command name such as `file copy report.csv backup/`. For Spring Shell to know which option unnamed tokens belong to, you can assign a position to an option using `position(...)`.

The key point is that `position` does not create a standalone Java parameter. It is a hint for the parser to map arguments not yet bound to a named option into a specific `OptionSpec`. Understanding this mechanism allows you to design concise syntax like `file copy source.txt backup/` while still reading data in `CommandContext` by option name.

This article uses the programmatic `CommandRegistration` API of Spring Shell 3.4.1. Minor 3.x releases may have slight API or parser differences; check the documentation for your exact minor version before applying.

## Distinguishing Options, Option Values, and Positional Arguments

When the parser reads a command line, it distinguishes three types of tokens:

- **Option:** a name prefixed with `--` or `-`, e.g., `--source` or `-s`.
- **Option value:** data accompanying a named option, e.g., `report.csv` in `--source report.csv`.
- **Positional argument:** a token not directly attached to any option, e.g., `report.csv` in `file copy report.csv backup/`.

With named options, the parser knows exactly which option a value belongs to. With positional arguments, the parser needs additional information to decide where that token should be mapped. `position(...)` provides an ordering hint for this secondary mapping.

```text
file copy --source report.csv --destination backup/
          ^^^^^^^^ ^^^^^^^^^^  ^^^^^^^^^^^^^ ^^^^^^^
          option   value       option        value

file copy report.csv backup/
          ^^^^^^^^^^ ^^^^^^^
          positional positional
```

Both invocations can provide the same data to the command, as long as the options are configured properly and positional tokens are mapped by position.

## How Does `position(...)` Work?

`position(Integer position)` is a method on `CommandRegistration.OptionSpec`. It marks the position the parser can use to map a positional argument to that option.

Example declaring a required option named `arg1`:

```java
CommandRegistration.builder()
        .command("greet")
        .withOption()
            .longNames("arg1")
            .type(String.class)
            .required()
            .position(0)
            .and()
        .withTarget()
            .function(context -> {
                String name = context.getOptionValue("arg1");
                return "Hello " + name;
            })
            .and()
        .build();
```

Users can invoke:

```text
greet Linh
greet --arg1 Linh
```

The token `Linh` has no option name, but it is mapped to the `arg1` option thanks to `.position(0)`. The target still reads the value by option name:

```java
String name = context.getOptionValue("arg1");
```

Declaring `position` adds support for positional invocation; it does not remove the option name.

### What Happens When No Position Is Declared?

If a required option has no `position`, the parser has no hint to assign a bare token to that option. The Spring Shell 3.4.1 documentation illustrates this case:

```java
CommandRegistration.builder()
        .command("greet")
        .withOption()
            .longNames("name")
            .type(String.class)
            .required()
            .and()
        .withTarget()
            .function(context -> "Hello " + context.getOptionValue("name"))
            .and()
        .build();
```

When invoking `greet Linh`, the parser may report:

```text
Missing mandatory option --name.
```

The value `Linh` appeared on the command line but was not bound to the required `name` option. Adding `.position(0)` to the option tells the parser it can use the first positional token to fill that option.

This explains why `required()` and `position(...)` play two different roles:

- `required()` requires the option to have a value when the command runs.
- `position(...)` only tells the parser which position it can take an unnamed value from.

Marking an option as required does not automatically make it accept positional arguments. To allow users to omit the option name, you must configure the corresponding position.

## Mapping Multiple Positional Arguments

When a command has multiple positional inputs, declare options with different positions. For example, a file copy command needs a source and a destination:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class FileCommandConfiguration {

    @Bean
    CommandRegistration copyFileCommand(FileService fileService) {
        return CommandRegistration.builder()
                .command("file copy")
                .description("Copy a file")
                .withOption()
                    .longNames("source")
                    .type(String.class)
                    .required()
                    .position(0)
                    .description("Source file path")
                    .and()
                .withOption()
                    .longNames("destination")
                    .type(String.class)
                    .required()
                    .position(1)
                    .description("Destination path")
                    .and()
                .withTarget()
                    .function(context -> {
                        String source = context.getOptionValue("source");
                        String destination = context.getOptionValue("destination");
                        return fileService.copy(source, destination);
                    })
                    .and()
                .build();
    }
}
```

In this example, `source` receives the positional argument at position `0`, and `destination` receives the positional argument at position `1`. Thus, the shorthand syntax is:

```text
file copy report.csv backup/report.csv
```

Both values are still read by the names `source` and `destination` in the target. This keeps the processing logic independent of whether the user entered options by name or by position.

Users can also pass them explicitly:

```text
file copy --source report.csv --destination backup/report.csv
```

When option names are used, the parser maps directly by name. Only when unnamed tokens are used does the parser rely on the `position` hint.

### Choosing Position Numbers Systematically

Number positions in the order users see the data in the syntax:

| Position | Option | Meaning |
| --- | --- | --- |
| `0` | `source` | First positional value |
| `1` | `destination` | Second positional value |
| `2` | `format` | Third positional value, if the command truly needs it |

Positions should be unique and predictable. Avoid assigning multiple options to the same position or creating unnecessary gaps in the position sequence. When there are many optional inputs, consider requiring users to write explicit option names instead of trying to map every value positionally.

## Combining `position(...)` with `arity(...)`

`position(...)` determines where the parser can begin mapping positional tokens to an option. `arity(min, max)` determines how many values an option can accept. The two attributes complement each other, especially when an option accepts an array or collection.

For example, a command accepting one or two user names:

```java
CommandRegistration.builder()
        .command("greet")
        .withOption()
            .longNames("names")
            .type(String[].class)
            .required()
            .arity(1, 2)
            .position(0)
            .description("One or two names")
            .and()
        .withTarget()
            .function(context -> {
                String[] names = context.getOptionValue("names");
                return "Hello " + String.join(" and ", names);
            })
            .and()
        .build();
```

Example invocations:

```text
greet Linh
greet Linh An
greet --names Linh
greet --names Linh An
```

With `position(0)`, positional tokens begin mapping into the `names` option. With `arity(1, 2)`, the option accepts a minimum of one and a maximum of two values. Using `String[].class`, the target receives an array; using a single type like `String.class`, the command accepts only one value for that option.

The Spring Shell 3.4.1 documentation also illustrates `arity(0, 2)` combined with `position(0)`: the first one or two positional tokens are collected into the array. When the token count exceeds the maximum arity, the excess tokens are not placed into that option's value. Because how remaining tokens are handled can affect command parsing, test excess-argument cases explicitly instead of relying on assumptions.

### When to Use Fixed Arity?

If a command has multiple positional options, fixed arity tells the parser how many tokens each option consumes before moving to the next position. For example, a command needing two coordinates can use an array option with `arity(2, 2)`.

```java
.withOption()
    .longNames("coordinates")
    .type(Integer[].class)
    .required()
    .arity(2, 2)
    .position(0)
    .and()
```

In this case, the `coordinates` option is designed to take exactly two positional values. If a command has multiple options all accepting an unlimited number of values, the parser has difficulty determining boundaries between them. Move subsequent ones to named options or limit arity explicitly.

## Combining Positional Arguments with Named Options

Not every input should be positional. A command typically has a few primary, predictable values and several additional options. You can assign positions to the primary values while declaring additional options as named-only.

Example interface idea:

```text
file copy report.csv backup/report.csv --overwrite true
```

Where:

- `report.csv` is the positional argument for the `source` option.
- `backup/report.csv` is the positional argument for the `destination` option.
- `--overwrite true` is a named option, requiring no position.

For commands combining both input styles, test both positional and explicit named invocations to be sure the parser does not misassign tokens. When syntax becomes hard to read, require users to pass `--source` and `--destination` to avoid ambiguity.

## When Should You Avoid Positional Mapping?

Positional mapping is convenient for short commands with a natural input order and few values. However, it can cause confusion when a command has many parameters or options that accept multiple values.

| Situation | Recommendation |
| --- | --- |
| Command needs only one identifier | Can use `position(0)` for concise syntax |
| Command needs source and destination in a familiar order | Use `position(0)` and `position(1)` |
| Command has many optional options | Use option names so users don't have to memorize order |
| Multiple options take arrays or variable counts | Declare explicit arity or convert some options to named form |
| Command is mainly invoked from long scripts | Prefer named options so commands are self-documenting |
| Value can easily be confused with other tokens | Use named options so the parser doesn't have to guess |

Spring Shell documentation warns that positional parameters can quickly become confusing because both users and the parser must determine which option a bare token maps to. Keep positional mapping to a minimum and use option names for less obvious data.

## Testing Positional Mapping

A command may work with named options yet fail when passed positionally, or vice versa. Therefore, test both invocation forms as two input contracts of the same command.

| Case | Example | What to verify |
| --- | --- | --- |
| Single positional | `greet Linh` | First token is assigned to the option with `position(0)` |
| Multiple positional | `file copy a.txt backup/` | Tokens 0 and 1 are assigned to the right options |
| Named option | `file copy --source a.txt --destination backup/` | Option names map to the right values |
| Missing required positional | `greet` | Parser reports missing required option |
| Wrong data type | Numeric option receives `abc` | Conversion error is reported before target runs |
| Minimum arity | Array needs at least one element but none given | Parser reports missing value |
| Maximum arity | Passing more tokens than the limit | Verify exactly how parser handles excess tokens |
| Positional and named option | `file copy a.txt backup/ --overwrite true` | Both paths and the additional option are bound correctly |

In unit tests, you can test target logic with `CommandContext` or invoke the service with normalized data. In integration tests, initialize the command catalog and execute real syntax to confirm the parser maps positional tokens as configured.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming a `required()` option accepts bare tokens automatically | Parser still reports missing option | Add `.position(...)` if you want to accept positional arguments |
| Confusing `position` with option declaration order | Tokens are mapped wrongly | Set positions according to the input order users will type |
| Omitting explicit `type(...)` | Values may not convert as expected | Declare the appropriate Java type |
| Using an array without limiting arity | One option may consume more tokens than intended | Set `arity(min, max)` |
| Multiple positional options with unbounded arity | Parser struggles to determine data boundaries | Limit arity or use named options |
| Assigning multiple options to the same position | Bare tokens become ambiguous | Use unique, sequential positions |
| Testing only named invocations | Positional mapping bugs go undetected | Test both positional syntax and named syntax |

## Workflow for Declaring Positional Options

1. Identify which values are truly suitable for positional input.
2. Create an `OptionSpec` for each value and give it a meaningful option name.
3. Declare the data type, requirement, and description for each option.
4. Use `position(0)`, `position(1)` following the order of positional tokens to accept.
5. Use `arity(...)` when an option accepts an array or multiple values.
6. In the target, read values via `CommandContext.getOptionValue("...")`.
7. Test positional invocation, named invocation, missing values, wrong types, and extra tokens.

In Spring Shell 3.x, positional arguments are not a parameter kind separate from options in the `CommandRegistration` model. You define options first, then use `position(...)` to tell the parser which option an unnamed token can be assigned to. This approach maintains a unified data contract in the target while allowing the CLI to offer concise syntax when the input order is clear enough.

## References

- [Positional – Spring Shell 3.4.1](https://docs.spring.io/spring-shell/reference/options/positional.html)
- [Programmatic Option Registration – Spring Shell 3.4.1](https://docs.spring.io/spring-shell/reference/options/basics/programmatic.html)
- [CommandRegistration.OptionSpec API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.OptionSpec.html)
