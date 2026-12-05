# Ordering Between Command Name, Subcommands, Options, and Arguments

A Spring Shell command line consists of two recognizable parts: the first part identifies the command to run, and the remaining part supplies data for that command. The command-identification part can consist of a command name and multiple levels of subcommand names. After that part, users pass named options or positional arguments.

Understanding the proper ordering prevents words meant to be subcommand names from being mistaken for input data, while helping you design commands that are easy to read in terminals and scripts. This article uses the default syntax of Spring Shell 4.0.3; if an application registers a custom `CommandParser`, the actual rules may differ.

## General structure of a command line

Spring Shell 4 parses a command line according to the general structure:

```text
CommandSyntax  ::= CommandName [SubCommandName]* [Option | Argument]*
CommandName    ::= String
SubCommandName ::= String
Option         ::= ShortOption | LongOption
ShortOption    ::= '-' Char ['='|' ']? String
LongOption     ::= '--' String ['='|' ']? String
Argument       ::= String
```

You can read this structure in three steps:

1. Start with the registered command name.
2. Follow with zero or more words specifying subcommand levels.
3. Once the command name is complete, supply the options and arguments required by the command.

For example, if an application has the command `customer order show`, the command line:

```text
customer order show --details true ORD-2026-001
```

is interpreted as follows:

| Part | Value | Meaning |
| --- | --- | --- |
| Command name | `customer` | First word of the command name |
| Subcommand | `order show` | Subsequent words completing the registered command name |
| Option | `--details true` | Option named `details` with value `true` |
| Argument | `ORD-2026-001` | Positional argument of the command |

The command name and subcommand words must appear at the beginning of the command line, before the data section. Once the parser has identified the command, subsequent tokens are classified as options or arguments. A word appearing after options/arguments does not loop back to become a subcommand level.

## Command names and subcommand names

In Spring Shell, a command can have a multi-word name. Those words form a command path that users enter in the exact registered order.

For example, an application registers the commands:

```java
@Component
public class CustomerCommands {

    @Command(name = "customer list", description = "List customers")
    public String list() {
        return customerService.listSummary();
    }

    @Command(name = "customer show", description = "Show customer")
    public String show(@Argument(index = 0) String code) {
        return customerService.describe(code);
    }
}
```

Users invoke:

```text
customer list
customer show CUS-123456
```

`customer` is the first word in the command name; `list` or `show` is the next word identifying the specific command. When an application has deeper levels, such as `customer order show`, all the words `customer order show` belong to the command name portion.

Do not place options or arguments between the words forming the command name. For example, if the registered command name is `customer order show`, invoke:

```text
customer order show --details true ORD-2026-001
```

Do not write:

```text
customer --details true order show ORD-2026-001
```

In the second line, the parser encounters an option before completing the command name portion. Therefore, `order show` is no longer read as subcommand words matching the registered command-name structure.

## Named options and positional arguments

After the command name portion, Spring Shell distinguishes two types of data:

- **Options** have names, usually starting with `--` or `-`. The name tells users what the value describes.
- **Arguments** have no option name and are assigned by position among the command's arguments.

Example of an order search command:

```java
@Component
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @Command(name = "order search", description = "Search orders")
    public String search(
            @Argument(index = 0, description = "Search keyword") String keyword,
            @Option(longName = "status", description = "Order status") String status,
            @Option(longName = "limit", defaultValue = "20",
                    description = "Maximum number of results") int limit) {

        return orderService.search(keyword, status, limit);
    }
}
```

Both of the following invocations represent the same data:

```text
order search ORD-2026-001 --status PAID --limit 20
order search --limit=20 --status=PAID ORD-2026-001
```

The `keyword` argument remains the first positional argument. The two options `status` and `limit` are identified by name, so they can appear in different orders and can precede or follow the argument. The `@Argument` index is a 0-based index within the argument group, not the absolute token position from the start of the line and not counting options.

Prefer named options when a command has many parameters or subcommands. Option names let users read the meaning of the data without having to memorize parameter order in the method signature. Use positional arguments for primary, concise, and easily recognizable data such as an order code or file path.

## Two ways to write options

Spring Shell supports both long and short forms. Both forms can attach values with `=` or with whitespace.

| Type | Syntax form | Example |
| --- | --- | --- |
| Long option | `--key=value` | `--status=PAID` |
| Long option | `--key value` | `--status PAID` |
| Short option | `-k=value` | `-s=PAID` |
| Short option | `-k value` | `-s PAID` |

Examples:

```text
order search ORD-2026-001 --status=PAID --limit=20
order search ORD-2026-001 --status PAID --limit 20
order search ORD-2026-001 -s=PAID -l=20
order search ORD-2026-001 -s PAID -l 20
```

Long names can be easier to read in scripts; short names are convenient for manual entry. When declaring both names for an option, describe them in help so users know they are equivalent.

### Boolean options still require a value

In Spring Shell 4's default parser, every option when present must have a value, including options of type `boolean` or `Boolean`. This rule helps the parser distinguish an option value from the next argument.

Examples:

```text
customer show CUS-123456 --details true
customer show CUS-123456 --details=false
```

Do not use a bare option-name-only form like:

```text
customer show CUS-123456 --details
```

If you want a default value of `false`, declare `defaultValue = "false"` on `@Option` or `.defaultValue("false")` in `CommandRegistration`. When the user omits the option, the command receives the default value; when passing it, the user must explicitly specify `true` or `false`.

### Do not bundle multiple short options into one token

The default parser does not support bundling short option names into a single string such as `-abc`. Each short option must be written separately along with its value:

```text
tool run -a true -b 10 -c fast
```

Do not write:

```text
tool run -abc
```

This rule differs from some common CLIs that can bundle boolean flags. With Spring Shell, keep each short option as a clear name-and-value pair.

## Combining options and arguments in different orders

Once the command name is complete, the parser allows mixing options and arguments. For example, with a command taking two arguments `source` and `destination`, plus the `--overwrite` option:

```java
@Command(name = "file copy", description = "Copy file")
public String copy(
        @Argument(index = 0, description = "Source file") String source,
        @Argument(index = 1, description = "Destination path") String destination,
        @Option(longName = "overwrite", defaultValue = "false") boolean overwrite) {
    return fileService.copy(source, destination, overwrite);
}
```

The following invocations are all valid in terms of ordering:

```text
file copy source.txt backup/source.txt --overwrite true
file copy --overwrite true source.txt backup/source.txt
file copy source.txt --overwrite=true backup/source.txt
```

Arguments are assigned in order of appearance within the argument group, regardless of interleaved options. In the example, `source.txt` is the first argument and `backup/source.txt` is the second argument.

This does not mean every string can be placed arbitrarily. An option's value must sit adjacent to the option using either `--key=value` or `--key value`. When using the space-separated form, the token immediately following the option name is treated as that option's value. Write options clearly so you do not accidentally consume a word intended as an argument.

## Collecting multiple arguments with `@Arguments`

When a command accepts a variable number of arguments, use `@Arguments` on an array or collection parameter. By default, this annotation collects all remaining tokens intended as arguments:

```java
@Command(name = "label add", description = "Add multiple labels to an item")
public String addLabels(
        @Argument(index = 0, description = "Item code") String code,
        @Arguments List<String> labels) {

    return labelService.add(code, labels);
}
```

Users invoke:

```text
label add ITEM-42 urgent review customer-visible
```

`ITEM-42` is assigned to `code`; the remaining arguments are collected into `labels`. Named options can still appear alongside the command, but design explicit arity if you need to mark boundaries between token groups.

`@Arguments(arity = n)` limits the number of tokens collected into that parameter. For example:

```java
@Command(name = "math complex real-part", description = "Compute real part of the product of two complex numbers")
public double realPart(
        @Arguments(arity = 2) double[] realParts,
        @Arguments(arity = 2) double[] imaginaryParts) {
    return realParts[0] * realParts[1]
            - imaginaryParts[0] * imaginaryParts[1];
}
```

Command:

```text
math complex real-part 1 2 3 4
```

The first two arguments are collected into `realParts`, and the next two into `imaginaryParts`. When using multiple `@Arguments` parameters, declare `arity` so the parser knows how many tokens each parameter receives. Without a limit, a parameter can consume all remaining arguments and leave subsequent parameters without data.

## Strings containing spaces: use quotes

The parser splits the command line into words based on whitespace. If an option value or argument contains spaces, wrap the entire value in single or double quotes.

```text
message send --text="Hello Spring Shell"
message send --text 'Hello Spring Shell'
file search "monthly sales report.csv"
```

In the examples above, the received value does not contain the enclosing quotes. Both quote types are supported; the other quote type can be used inside the value:

```text
message send --text="I'm here!"
message send --text='He said "Hi!"'
```

If you need to include the same quote character used to enclose the value, escape it with a backslash (`\`). You can escape a backslash inside a quoted value by writing `\\`:

```text
message send --text="He said \"Hi!\""
message send --text='I\'m here!'
file open --path="C:\\reports\\2026"
```

Outer quotes are only stripped when the entire value is enclosed by quotes. Quotes appearing in the middle of a token are not treated as value delimiters; for example, `value1"inside"value2` retains the inner quote characters. Escape sequences are only processed inside quoted values. Command lines with unbalanced quotes are rejected.

## Separating syntax from conversion and validation

The parser decides which tokens are the command name, options, or arguments. Next, Spring Shell converts text values to the declared Java types. These two phases should not be confused with business validation.

Command example:

```java
import jakarta.validation.constraints.Min;

@Command(name = "report export", description = "Export report")
public String export(
        @Argument(index = 0, description = "Report year") @Min(2000) int year,
        @Option(longName = "format", defaultValue = "CSV") ReportFormat format) {
    return reportService.export(year, format);
}
```

When invoked:

```text
report export 2026 --format JSON
```

the parser recognizes `report export` as the command name, `2026` as the argument, and `--format JSON` as the option. Then `2026` is converted to `int`, and `JSON` is converted to `ReportFormat.JSON`. The `@Min(2000)` constraint checks the year value via Bean Validation if a validation provider is configured.

Errors can occur at different stages:

| Error | Example | Detection stage |
| --- | --- | --- |
| Command not found | `customer unknown` | Registered command name lookup |
| Invalid option structure | `--status` with no value | Syntax parsing |
| Wrong data type | `--limit many` when an integer is expected | Type conversion |
| Constraint violation | Year below `@Min` limit | Validation |
| Business rule failure | Cannot export report because reporting period is locked | Application service/domain |

Error messages should pinpoint the offending syntax or value. For scripts, make sure command errors map to appropriate exit codes so the calling process knows the operation failed.

## When the default syntax does not fit

Spring Shell 4 provides the `CommandParser` interface to replace the default parsing rules. If an application needs custom syntax, you can implement `CommandParser` and register that implementation as a bean in the Spring `ApplicationContext` for Spring Shell to use.

Do not customize the parser merely to reorder a few options. The default syntax already allows options and arguments to appear in different orders after the command name. A custom parser changes the communication contract of the entire CLI; before adopting one, define the new grammar clearly and test command names, options, arguments, quotes, escapes, and syntax errors.

## Comprehensive example

Suppose a CLI has a `customer order search` command with the following inputs:

- First argument: search keyword.
- Option `--status` or `-s`: order status.
- Option `--limit` or `-l`: maximum number of results, defaulting to `20`.
- Option `--include-items`: boolean value, defaulting to `false`.

Declaration:

```java
@Command(name = "customer order search", description = "Search customer orders")
public String search(
        @Argument(index = 0, description = "Search keyword") String keyword,
        @Option(shortName = 's', longName = "status") String status,
        @Option(shortName = 'l', longName = "limit", defaultValue = "20") int limit,
        @Option(longName = "include-items", defaultValue = "false") boolean includeItems) {

    return orderService.search(keyword, status, limit, includeItems);
}
```

All of the following commands keep the command name at the start and supply data in valid syntax:

```text
customer order search ORD-2026 --status PAID --limit 10 --include-items true
customer order search --limit=10 ORD-2026 --status=PAID --include-items=false
customer order search -s=PAID -l 10 ORD-2026 --include-items true
```

For readability in scripts, use long option names with `--key=value` or `--key value` syntax. When typing manually, you can use short names. If a value contains spaces, enclose the value in quotes. For boolean options, always pass `true` or `false` explicitly whenever the option appears.

## Common mistakes

| Mistake | Why it is wrong | Correct way to write it |
| --- | --- | --- |
| Placing an option between words of the command name | Parser must resolve command/subcommand before data | Write the entire command name before options and arguments |
| Assuming options must precede arguments | Parser allows mixing options and arguments after the command name | Choose a readable order while keeping option values intact |
| Using arguments as if they were named | Arguments are assigned by position | Use `@Option` when invocation by name is needed |
| Omitting a boolean option's value | Parser requires a value to distinguish options from arguments | Write `--details true` or `--details false` |
| Combining `-a -b -c` into `-abc` | Short options do not support bundling | Write each option separately |
| Not quoting values containing spaces | Parser splits into multiple tokens | Use single or double quotes around the entire value |
| Using multiple `@Arguments` without arity | Parser does not know token boundaries between parameters | Declare `arity` for each parameter |
| Confusing type errors with business errors | Errors happen at different stages | Distinguish parse, conversion, validation, and domain errors |

## Checklist when designing command syntax

1. Choose short, consistent command and subcommand names that accurately reflect functionality.
2. Place the entire command/subcommand name at the start of the line before input data.
3. Use named options for optional data or when a command has many parameters.
4. Use positional arguments for primary, concise, and predictable data.
5. Check option types, default values, and the rule that boolean options require a value.
6. Quote all values containing spaces and escape quotes when needed.
7. Set `arity` when collecting multiple arguments or multiple argument groups.
8. Test different option/argument orderings, invalid inputs, and exit codes when running from scripts.

By following this structure, users can recognize the command right from the start of the line, pass options by name and arguments by position without memorizing a rigid order across input fields. Consistent syntax also makes help output, testing, and scripts operate more reliably.

## References

- [Command Syntax – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [CommandParser API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html)
- [DefaultCommandParser API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/DefaultCommandParser.html)
- [Positional Options – Spring Shell 3.4.1](https://docs.spring.io/spring-shell/reference/options/positional.html)
