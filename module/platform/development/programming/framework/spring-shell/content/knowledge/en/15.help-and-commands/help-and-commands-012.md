# Keeping Help and Examples Synchronized with the Execution Contract

Users typically read help before running a command for the first time. They rely on the command name, description, options, arguments, default values, and examples to decide what syntax to enter. If help says `--customer-code` while the command actually accepts `--code`, or an example uses an option that has been removed, users will encounter errors even when the business logic itself works properly.

Spring Shell provides the `help` command and metadata on commands, options, and arguments to generate guidance right in the terminal. The best way to keep help accurate is to treat command declaration metadata as part of the public contract, then test examples against the live parser and command. This article uses the Spring Shell 4.x annotation model.

## Ways to View Help in Spring Shell

A Spring Shell application includes the built-in `help` command. Users have three common ways to access it:

```text
help
help customer create
customer create --help
```

`help` lists the commands registered with the shell, along with their short descriptions and corresponding groups. `help customer create` displays command details, including name, syntax, options, data types, and required information. For commands based on `AbstractCommand`, `-h` and `--help` switch to the help display flow instead of executing the command. Command methods are wrapped by Spring Shell using `MethodInvokerCommandAdapter`, a subclass of `AbstractCommand`, so they support this invocation style.

Example:

```text
shell:> help
Available commands:

Built-In Commands
    clear: Clear the terminal screen
    help: Show help about available commands
    version: Show version info

Customers
    customer create: Create a new customer profile.
    customer show: View customer information.

shell:> help customer create
NAME
    customer create - Create a new customer profile.

SYNOPSIS
    customer create --code String --name String [--note String]

OPTIONS
    --code      Customer code [Mandatory]
    --name      Display name [Mandatory]
    --note      Optional note [Optional]
```

This is an illustrative example of information structure, not a fixed output for every version or configuration. Section titles, alignment, and how default values are presented may vary. When writing tests, verify that essential information is present rather than locking the entire output string down to every space.

## Metadata Is the Source of Help

In the 4.x annotation model, `@Command` describes a command at the method level. Key attributes include:

| Attribute | Purpose | How to use |
| --- | --- | --- |
| `name` | Command name typed by users | Use short, consistent, and stable names |
| `description` | Short description appearing in the command list | Write a single sentence clearly stating its effect |
| `help` | More detailed instructions for the command | Explain purpose, prerequisites, and examples |
| `group` | Command group in the help listing | Group by business capability |
| `alias` | Alternative invocation names | Only add aliases intended for long-term support |
| `hidden` | Marks the command to be omitted from the help listing | Use for internal or support commands, never as a substitute for authorization |

Parameter metadata also directly shapes help output:

| Annotation | Metadata | Generated help content |
| --- | --- | --- |
| `@Option` | `longName`, `shortName` | Long and short option names |
| `@Option` | `description` | Meaning of the option |
| `@Option` | `required` | Whether the option is required or optional |
| `@Option` | `defaultValue` | Declared default value |
| `@Argument` | `index` | Position of the argument |
| `@Argument` | `description` | Meaning of the argument |
| `@Argument` | `defaultValue` | Default value of the argument |
| `@Arguments` | `description`, `arity` | Description and number of tokens collected |

`description` should stay short because it is used in the command listing. `help` should add the details users need to use the command, such as a complete example or important prerequisites. Do not copy a long paragraph into both attributes, or the `help` listing becomes hard to read.

## Declaring Commands with Consistent Descriptions and Examples

The example below registers a customer creation command. Option names, descriptions, required flags, constraints, and examples in `help` are all derived from the same method signature.

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(
            name = "customer create",
            description = "Create a new customer profile.",
            group = "Customers",
            alias = {"customer add"},
            help = "Create a new customer. Example: customer create "
                    + "--code CUS-123456 --name \"Nguyen Van An\" "
                    + "[--note \"Enterprise customer\"]. "
                    + "Customer code is 6 to 20 characters; name is 2 to 80 characters.")
    public String create(
            @Option(longName = "code", shortName = 'c', required = true,
                    description = "Customer code")
            @NotBlank(message = "Customer code must not be blank.")
            @Size(min = 6, max = 20,
                    message = "Customer code must be between 6 and 20 characters.")
            String code,

            @Option(longName = "name", shortName = 'n', required = true,
                    description = "Display name")
            @NotBlank(message = "Customer name must not be blank.")
            @Size(min = 2, max = 80,
                    message = "Customer name must be between 2 and 80 characters.")
            String name,

            @Option(longName = "note",
                    description = "Optional note, up to 250 characters")
            @Size(max = 250,
                    message = "Note must not exceed 250 characters.")
            String note) {

        customerService.create(code, name, note);
        return "Created customer " + code;
    }
}
```

Valid invocations:

```text
customer create --code CUS-123456 --name "Nguyen Van An"
customer create -c CUS-123456 -n "Nguyen Van An" --note "Enterprise customer"
customer add --code CUS-123456 --name "Nguyen Van An"
```

The example in `help` uses the primary command name `customer create`, the two required options `--code` and `--name`, and the optional `--note` option. The short names `-c` and `-n` also match the declarations. Alias `customer add` is an alternative invocation path; if an alias is documented, ensure it remains registered and tested.

When users run:

```text
help customer create
customer create --help
```

they can view the short instructions and parameter metadata. If they enter a blank string for `--name`, Bean Validation rejects it before calling the service. Describing constraints in `help` lets users know limits up front, while validation messages pinpoint the unmet condition when they enter invalid input.

## Distinguishing `description` and `help`

The two attributes serve two different moments:

```java
@Command(
        name = "order cancel",
        description = "Cancel an order.",
        help = "Cancel an order currently in a cancellable state. "
                + "Example: order cancel --code ORD-2026-001. "
                + "Delivered orders cannot be cancelled.")
```

- `description` appears when users run `help` to browse the command list. It needs to be short enough to scan quickly.
- `help` provides a longer explanation, including examples and important preconditions.

Do not use `description` to list every option. Options already have their own `description`, and Spring Shell can display them in the details section. Do not use `help` to advertise syntax that the parser does not accept.

## Describing Options and Arguments Accurately for the Parser

Each option should have a description that answers: what is this value used for? Option names should describe the data rather than merely repeating Java variable names.

```java
@Command(name = "report export", description = "Export a report in the specified format.")
public String export(
        @Option(longName = "format", shortName = 'f', required = true,
                description = "Export format: CSV, JSON, or XML") ReportFormat format,
        @Option(longName = "output", shortName = 'o',
                description = "Destination file path") File output,
        @Option(longName = "overwrite", defaultValue = "false",
                description = "Allow overwriting an existing file") boolean overwrite) {

    return reportService.export(format, output, overwrite);
}
```

Invocation examples must accurately reflect parameter types and requirements:

```text
report export --format CSV
report export -f JSON --output ./reports/orders.json
report export --format XML --output ./reports/orders.xml --overwrite true
```

When using an enum, list valid values so users do not have to guess. When an option takes a `File`, specify whether it is a source or destination file. When an option has a default, explain the default behavior if it affects the outcome. If an option is mandatory, mark `required = true` so both the parser and help express the requirement.

### Positional Arguments

If a command uses `@Argument`, describe its data and position accurately:

```java
@Command(
        name = "customer show",
        description = "View a customer profile by code.",
        help = "Example: customer show CUS-123456")
public String show(
        @Argument(index = 0, description = "Customer code") String code) {
    return customerService.describe(code);
}
```

Examples must place the argument after the command name:

```text
customer show CUS-123456
```

Do not describe `code` as a `--code` option if the method declares it as a positional argument. If you want users to pass it by name, switch the parameter to `@Option` and update the examples accordingly.

### Multiple Arguments with `@Arguments`

For a command accepting multiple tokens, `@Arguments` can collect the remaining arguments into an array or collection. If `arity` is set, examples must pass the exact expected number of tokens:

```java
import java.util.List;

import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;

@Command(
        name = "label add",
        description = "Add multiple labels to an item.",
        help = "Example: label add ITEM-42 urgent review customer-visible")
public String add(
        @Argument(index = 0, description = "Item code") String itemCode,
        @Arguments(description = "List of labels") List<String> labels) {
    return labelService.add(itemCode, labels);
}
```

If you change from a single argument to `@Arguments`, update `help`, sample scripts, external docs, and syntax tests. Changing arity is also a contract change because it determines how many tokens the parser consumes.

## Keeping Command Builders Synchronized with Help

If an application registers commands using `Command.Builder`, the corresponding metadata still needs to be declared on the command object:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandOption;

@Configuration
public class OrderCommandConfiguration {

    @Bean
    Command orderStatusCommand(OrderService orderService) {
        CommandOption code = CommandOption.with()
                .longName("code")
                .description("Order code")
                .required(true)
                .type(String.class)
                .build();

        return Command.builder()
                .name("order status")
                .description("View order status.")
                .group("Orders")
                .help("Example: order status --code ORD-2026-001")
                .options(code)
                .execute(context -> orderService.describe(
                        context.getOptionByLongName("code").value()))
                .build();
    }
}
```

`Command.Builder` provides matching methods such as `name`, `description`, `group`, `help`, `aliases`, `options`, and `arguments`. If metadata is only partially declared, help can only display partial details. Therefore, when building commands with the builder, do not focus solely on the execution lambda; supply full names, descriptions, and option/argument descriptions.

In the example, the `code` option is marked required and given a description; `help` uses the exact command name and option name. The target reads the value by option name after the parser has processed input. If you rename the option to `order-code`, update both the lookup in the target and the example in help.

## Hidden Commands, Aliases, and Usability

`alias` lets a command have additional invocation names. Choose memorable aliases that do not collide with other commands and keep them stable once users put them into scripts. When an alias exists only for compatibility with an older name, state in help that the primary name is recommended.

`hidden = true` marks a command so it does not appear in standard help listings. Do not use this attribute as a security mechanism: anyone who knows the command name can still attempt to invoke it. Permission checks must live in the application service or an appropriate security layer. Commands important to user workflows should not be hidden unless other documentation explains how to invoke them.

## Keeping Usage Examples Aligned with the Execution Contract

Examples are part of the command interface. Before putting an example into `help`, verify every piece:

| Example component | Must match |
| --- | --- |
| Command name | `@Command(name = ...)` or `Command.Builder.name(...)` |
| Aliases | `@Command(alias = ...)` or `Command.Builder.aliases(...)` |
| Long/short option names | `@Option(longName, shortName)` or `CommandOption` metadata |
| Arguments | `@Argument(index = ...)` or `CommandArgument` |
| Required values | `required` and the current parser |
| Default values | `defaultValue` and actual behavior when the option is omitted |
| Data types | Java types, converters, and valid values |
| Quoting | Parser rules for strings with spaces or special characters |
| Validation | Constraints and actual error messages |
| Output | Actual output or exit status returned by the command |

In Spring Shell 4.x, named options and positional arguments can appear in various orders after the command name. Nevertheless, examples should stick to one consistent, readable style. Strings containing spaces must be wrapped in single or double quotes. Boolean options can be written as flags or passed explicitly as `true`/`false` per the 4.x parser; if a command uses a default or needs to distinguish an omitted state, clearly describe that behavior.

Do not copy examples from a different Spring Shell version without running them. Parser syntax, annotations, and help rendering can change across major versions.

## Testing Help Against the Live Command

A simple workflow helps catch stale documentation:

1. Run `help` and confirm the command appears under the right group with a clear short description.
2. Run `help <command>` and verify name, synopsis, options, arguments, types, required flags, and default values.
3. Run `<command> --help` or `<command> -h` to verify the short help flow works.
4. Copy every example in the `help` attribute into the shell and execute it with test data.
5. Try omitting a required option, passing a wrong type, and violating a constraint to inspect error messages.
6. Whenever changing a method signature or option name, update metadata, examples, and tests in the same change.

Example for the customer creation command:

```text
help customer create
customer create --help
customer create --code CUS-123456 --name "Nguyen Van An"
customer create --code CUS-123456 --name "Nguyen Van An" --note "Enterprise customer"
```

Tests should focus on what users need to know, such as:

- The help listing contains the command name and short description.
- Detailed help shows option names, descriptions, required status, and defaults.
- Examples in help are accepted by the parser and invoke the intended command.
- Nonexistent option names are rejected.
- Missing required options produce clear messages.
- Constraint-violating input does not call the application service.

Avoid asserting the entire help output against a rigid snapshot string if ordering or alignment can change across versions. Assert meaningful sections or normalize output before comparing. If a project must preserve exact help formatting for users or automated scripts, treat it as a compatibility interface to test during upgrades.

## Example Bug Caused by Out-of-Sync Help

Suppose a command originally declared:

```java
@Option(longName = "customer-code", required = true)
String code
```

After a refactoring, the team renamed the option to `code` yet forgot to update the example in `help`:

```text
customer create --customer-code CUS-123456 --name "Nguyen Van An"
```

Users copy the example and hit an unrecognized option error. The fix must update all three places together:

```java
@Option(longName = "code", required = true,
        description = "Customer code") String code
```

```text
customer create --code CUS-123456 --name "Nguyen Van An"
```

And test executing the new example. If the old syntax must be preserved to avoid breaking released scripts, declare `customer-code` as an option alias if your version's API supports it, or maintain a compatible command alias; never let help keep advertising syntax the parser rejects.

## Pre-Release Command Checklist

- [ ] Command name and group accurately reflect its functionality.
- [ ] `description` is short, clear, and ends with consistent punctuation.
- [ ] `help` explains key preconditions and includes a tested example.
- [ ] Each option has an appropriate name, description, and type.
- [ ] Required and optional options are marked accurately.
- [ ] Default values in help match actual runtime behavior.
- [ ] Arguments have accurate index positions and descriptions.
- [ ] `@Arguments` has an arity matching the examples.
- [ ] Aliases are tested and free of conflicts.
- [ ] Hidden commands are not used as a substitute for permission checks.
- [ ] `help`, `help <command>`, and `--help` have all been verified.
- [ ] Both success and error examples have been executed on the target Spring Shell version.

When metadata, help text, and examples all describe a single contract, users can self-discover commands directly in the terminal and copy examples with predictable results. Any change to a parameter's name, type, required status, or validation must also be treated as a CLI interface change, so update documentation and tests alongside the implementation.

## References

- [Help – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/commands/builtin/help.html)
- [Option Help – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/commands/help.html)
- [Command Syntax – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [@Command API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [@Option API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [@Argument API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html)
- [Command API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html)
- [MethodInvokerCommandAdapter API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/adapter/MethodInvokerCommandAdapter.html)
