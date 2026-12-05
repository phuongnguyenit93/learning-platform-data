# Binding Options and Arguments to Execution Parameters

When a user enters a command, Spring Shell must convert the tokens in the command line into values that the handler can use. A token may be the value of a named option such as `--username`, or a positional argument such as `lan`. Declaring the correct name, data type, position, and value count allows Spring Shell to map input into `CommandContext` or the parameters of the handler method.

This lesson belongs to the **Execution Flow** chapter of Spring Shell. It focuses on how options and arguments are bound to execution targets in Spring Shell 3.x, from `CommandRegistration` declaration to when the target receives the data.

After this lesson, you will be able to:

- Distinguish named options from positional arguments on the command line.
- Declare options using `CommandRegistration` with long names, short names, types, and positions.
- Map options to target method parameters or read values from `CommandContext`.
- Configure required options, defaults, and arity for single-valued or multi-valued input.
- Identify errors that arise when names, types, positions, or value counts do not match.

## From Command Line to Execution Parameters

Suppose the application has a command that displays user information:

```text
user show --username lan
```

In this command line:

- `user show` is the command name.
- `--username` is the option name.
- `lan` is the value passed to the option.

The user can also enter the argument positionally:

```text
user show lan
```

In this second invocation, `lan` is not preceded by an option name. The registration must tell the parser which option receives that positional token. Once the parser analyzes the input, Spring Shell passes the mapped and type-converted values to the execution target.

Overall processing flow:

```mermaid
flowchart TD
    A[User enters command] --> B[Identify command and tokens]
    B --> C[Parse named options]
    B --> D[Parse positional tokens]
    C --> E[Map by option name]
    D --> F[Map by position and arity]
    E --> G[Check required and default]
    F --> G
    G --> H[Convert data types]
    H --> I[CommandContext or method parameters]
    I --> J[Execute target]
```

The key takeaway is that the registration describes the command's input contract. The parser uses that contract to interpret tokens; the target receives the parsed values. The target does not need to split the command-line string manually.

## Options and Positional Arguments

Spring Shell distinguishes options from positional parameters:

| Input type | Syntax | Meaning |
| --- | --- | --- |
| Long option | `--username lan` | Value is associated with the name `username`. |
| Short option | `-u lan` | Short alias of the option, usually a single character. |
| Assignment-style option | `--username=lan` | Value is written in the same token as the option. |
| Positional argument | `lan` | Value without an option name; the parser needs a positional rule to map it. |

Options suit inputs with explicit meaning that may appear at various positions in a command line. Positional arguments suit primary command values, such as a file name or username, when the order is already obvious.

In Spring Shell 3.x's `CommandRegistration` model, the builder uses `withOption()` to declare inputs. Positional arguments are linked to an option via `position(index)`. Thus, `position(0)` means that option receives the first positional token; it is not necessarily the Java parameter index in all cases.

## Declaring Options with CommandRegistration

Each `withOption()` call opens a new option configuration. An option is typically described by:

- `longNames(...)`: long names, invoked with the `--` prefix.
- `shortNames(...)`: short aliases, invoked with the `-` prefix.
- `type(...)`: target data type after conversion.
- `required()`: requires the user to supply the option.
- `defaultValue(...)`: value used when the user omits the option.
- `position(...)`: position for receiving a token without an option name.
- `arity(...)`: number of values the option can accept.

For example, declaring an option with long name `username` and short name `u`:

```java
CommandRegistration.builder()
    .command("user show")
    .withOption()
        .longNames("username")
        .shortNames('u')
        .type(String.class)
        .required()
        .and()
    .build();
```

With this configuration, the parser recognizes `--username lan` or `-u lan`. The option is marked required, so an invocation omitting both forms will not pass input parsing to execute the target.

### Binding Positional Arguments

If you want to allow users to enter `user show lan`, add `position(0)` to the same option:

```java
CommandRegistration.builder()
    .command("user show")
    .withOption()
        .longNames("username")
        .shortNames('u')
        .type(String.class)
        .required()
        .position(0)
        .and()
    .build();
```

Now all of these invocations bind the value `lan` to the `username` option:

```text
user show --username lan
user show -u lan
user show lan
```

`position(0)` specifies how to interpret the first bare token. If a command has multiple positional tokens, assign positions for each option and consider the ordering so users do not have to guess the input meaning. When there are many values or subcommands, named options are usually easier to read and less ambiguous.

## Passing Options into Target Method Parameters

An execution target can be a method on a Java object. When registering a method via `.method(bean, "methodName")`, Spring Shell binds declared options to method parameters. The simplest approach is to give options the same names as the parameters.

For example, a handler has a method accepting a `username` parameter:

```java
import org.springframework.stereotype.Component;

@Component
class UserCommandHandler {

    String show(String username) {
        return "User information: " + username;
    }
}
```

Register this method as the target and declare an option with the same name:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
class UserCommandConfiguration {

    @Bean
    CommandRegistration userShowCommand(UserCommandHandler handler) {
        return CommandRegistration.builder()
            .command("user show")
            .description("Display user information")
            .withTarget()
                .method(handler, "show")
                .and()
            .withOption()
                .longNames("username")
                .shortNames('u')
                .type(String.class)
                .required()
                .position(0)
                .and()
            .build();
    }
}
```

When the user runs:

```text
shell:>user show --username lan
User information: lan

shell:>user show lan
User information: lan
```

Spring Shell retrieves the value of the `username` option, converts it to `String`, and passes it into the `username` parameter of the `show` method. The handler focuses on business logic and does not need to know whether the user used the long name, short name, or positional argument.

When a method has multiple parameters, declare corresponding options and keep names consistent:

```java
String update(String username, String email, boolean active) {
    // Update the user with the mapped values.
    return "Received update request for " + username;
}
```

For example, the registration can declare `username`, `email`, and `active` as three separate options. Option names should match the parameter names expected by the target method. If the CLI option name differs from the business parameter name, use a Function target for explicit mapping or align the option name with the CLI contract.

## Reading Values via CommandContext

When the target is a `Function` or `Consumer`, Spring Shell passes `CommandContext` to the target. This is useful when you want to explicitly map CLI option names to service parameter names, or when the target needs additional invocation context.

Example of a command accepting a source path, destination path, and overwrite flag:

```java
@Bean
CommandRegistration copyCommand(FileCopyService fileCopyService) {
    return CommandRegistration.builder()
        .command("file copy")
        .description("Copy a file")
        .withOption()
            .longNames("source")
            .type(String.class)
            .required()
            .and()
        .withOption()
            .longNames("destination")
            .type(String.class)
            .required()
            .and()
        .withOption()
            .longNames("overwrite")
            .type(boolean.class)
            .defaultValue("false")
            .and()
        .withTarget()
            .function(ctx -> {
                String source = ctx.getOptionValue("source");
                String destination = ctx.getOptionValue("destination");
                boolean overwrite = ctx.getOptionValue("overwrite");
                return fileCopyService.copy(source, destination, overwrite);
            })
            .and()
        .build();
}
```

Corresponding invocations:

```text
file copy --source ./input.csv --destination ./backup/input.csv
file copy --source ./input.csv --destination ./backup/input.csv --overwrite
```

`ctx.getOptionValue("source")` reads the value by the declared option name. For an option with a default value, the target can directly read the value after the parser applies the default. The Function target returns a result for Spring Shell to process and display via the shell's output mechanism.

`CommandContext` is also suitable when a target needs branching logic or calls multiple services. However, keep the input-mapping logic concise and delegate business logic to a service for easier testing.

## Data Types and Value Conversion

User input starts as strings. Spring Shell uses a conversion mechanism to convert values to the types declared in options or target parameters.

| Data type | Example | Notes |
| --- | --- | --- |
| `String` | `--username lan` | Suitable for text, paths, and identifiers. |
| `int`, `long`, `double` | `--limit 20` | Value must be convertible to the corresponding numeric type. |
| `boolean` / `Boolean` | `--overwrite` or boolean value per configuration | Primitive types cannot represent `null`; wrapper types can represent an unprovided state in certain configurations. |
| `enum` | `--format JSON` | Value must match an enum constant; case-insensitive matching depends on configured conversion. |
| Arrays such as `String[]` | `--tag java spring` | Combined with arity to accept multiple values. |

Example of a numeric option in a complete registration:

```java
CommandRegistration.builder()
    .command("report list")
    .withOption()
        .longNames("limit")
        .type(Integer.class)
        .defaultValue("10")
        .and()
    .withTarget()
        .function(ctx -> {
            Integer limit = ctx.getOptionValue("limit");
            return "Displaying up to " + limit + " reports";
        })
        .and()
    .build();
```

When the user enters `--limit 25`, the target receives the `Integer` value `25`. When the option is omitted, the parser uses the default string `10` and converts it to the declared type. If the user enters `--limit many`, conversion fails and the target should not be invoked with an invalid value.

For enums, declare the specific enum type instead of accepting a string and comparing it manually in multiple places:

```java
enum ExportFormat {
    CSV, JSON
}

CommandRegistration.builder()
    .command("report export")
    .withOption()
        .longNames("format")
        .type(ExportFormat.class)
        .defaultValue("CSV")
        .and()
    .withTarget()
        .function(ctx -> {
            ExportFormat format = ctx.getOptionValue("format");
            return "Export format: " + format;
        })
        .and()
    .build();
```

The target can accept `ExportFormat` directly or read the converted value from `CommandContext`.

## Validation Before Execution

Mapping and type conversion determine the values the target will receive. If you need to enforce simple input rules directly on parameters, Spring Shell integrates with Bean Validation to perform validation before invoking the command method. For example, with a method target you can place constraints on parameters:

```java
import jakarta.validation.constraints.Size;

String changePassword(@Size(min = 8, max = 40) String password) {
    return "New password received";
}
```

When a value fails a constraint, Spring Shell reports a validation error and does not invoke the method body. The application needs a Bean Validation implementation on the classpath for constraints to be enforced. Use validation for input data rules; checks that depend on system state or access permissions should still live in business services.

## Arity: Number of Values for an Option

Arity determines how many value tokens the parser consumes for an option. For an option taking exactly one value, the default configuration is usually sufficient. When an option accepts multiple values, declare an array or appropriate type and constrain the arity.

Example of a `tag add` command accepting one to three tags:

```java
CommandRegistration.builder()
    .command("tag add")
    .withOption()
        .longNames("tags")
        .type(String[].class)
        .required()
        .arity(1, 3)
        .and()
    .withTarget()
        .function(ctx -> {
            String[] tags = ctx.getOptionValue("tags");
            return "Tags: " + String.join(", ", tags);
        })
        .and()
    .build();
```

Common arity settings:

| Arity | Min / max values | Use case |
| --- | --- | --- |
| `ZERO` | 0 / 0 | Option acts strictly as a flag. |
| `ZERO_OR_ONE` | 0 / 1 | Optional value. |
| `EXACTLY_ONE` | 1 / 1 | Option requires exactly one value. |
| `ZERO_OR_MORE` | 0 / practically unbounded | List may be empty. |
| `ONE_OR_MORE` | 1 / practically unbounded | List must contain at least one element. |

You can use `arity(min, max)` or the corresponding `CommandRegistration.OptionArity` constants. When the number of tokens is fewer or greater than the bounds, the parser reports an arity error before invoking the target.

## Required and Default Value

`required()` and `defaultValue(...)` govern behavior when the user omits an option.

| Configuration | Behavior |
| --- | --- |
| `.required()` | User must pass the option or supply a value via the mapped position. |
| `.required(false)` | Option may be absent; target must handle the missing-value case. |
| `.defaultValue("...")` | Parser supplies a default value when the user omits the option. |

Do not use default values to mask required data. For instance, `destination` in a file copy command should typically be supplied explicitly, whereas `overwrite` can default to `false`.

For optional options, distinguish between “user omitted it” and “user passed an empty value” if business logic requires telling them apart. Wrapper types like `Boolean` can help represent an unset state; primitive types like `boolean` must always hold an actual value.

## Declaring via Annotations

Spring Shell 3.x also supports an annotation model for command methods. In the legacy model, `@ShellMethod` marks a method as a command and `@ShellOption` customizes parameter mapping.

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class UserCommands {

    @ShellMethod(key = "user-show", value = "Show user")
    String show(
            @ShellOption(value = {"--username", "-u"}) String username) {
        return "User information: " + username;
    }
}
```

The `username` method parameter receives its value from `--username` or `-u`. If no aliases are specified via `@ShellOption`, the method parameter name is used to derive the option name according to the annotation model's rules. Remember this is the legacy annotation model in Spring Shell 3.x; for detailed configuration and Java-built commands, `CommandRegistration` provides direct descriptive control.

## Common Binding Errors

| Symptom | Cause | How to check |
| --- | --- | --- |
| Reports missing required option | Wrong option name or positional token is unmapped. | Check `longNames`, `shortNames`, `required()`, and `position(...)`. |
| Method receives wrong or missing value | Option name does not match target method parameter name. | Align option name with parameter name or switch to a Function target to read explicitly with `getOptionValue(...)`. |
| Value cannot be converted | Input is incompatible with `type(...)` or parameter type. | Check declared type, input format, and conversion service. |
| Reports too few or too many arguments | Arity does not match the number of tokens passed. | Check `.arity(min, max)` and array type if accepting multiple values. |
| Positional argument assigned to wrong option | Multiple options accept bare tokens or position order is unclear. | Design simple positional ordering; prefer named options for complex commands. |
| Optional value causes null error | Target assumes option is always present despite being optional with no default. | Handle absence or set an appropriate default value. |

When debugging, inspect three things in order: the actual input entered by the user, the option metadata in the registration, and the target signature. Checking at the right layer pinpoints whether the error belongs to parsing, type conversion, or parameter binding.

## Command Input Design Checklist

Before finalizing a command, verify:

1. Are option names meaningful and consistent with help documentation?
2. Do options have short names where quick usage is helpful?
3. Do declared types match what the target expects to receive?
4. Which options are required, and which have default values?
5. Do multi-valued options declare the proper array type and arity?
6. Are positional arguments explicitly bound with `position(...)` without ambiguity?
7. Do option names match target method parameter names, or does a Function target read the right keys?
8. Have missing, wrong-type, wrong-arity, and valid-value cases been tested?

When binding rules are declared consistently, Spring Shell can turn input into execution parameters under a clear contract. Handlers receive parsed and converted data, allowing them to focus on command behavior instead of manually handling command-line syntax.

## References

- [Spring Shell 3.0.10 — Options](https://docs.spring.io/spring-shell/docs/3.0.10/docs/index.html#options): declaring options, arity, positions, default values, and validation.
- [Spring Shell 3.0.10 — Command Registration](https://docs.spring.io/spring-shell/docs/3.0.10/docs/index.html#appendix-a-command-registration): method, Function, and Consumer targets.
- [Spring Shell 3.3.4 — Types](https://docs.spring.io/spring-shell/reference/3.3/options/types.html): type conversion for String, boolean, numbers, enums, and arrays.
- [Spring Shell 3.3 — Options](https://docs.spring.io/spring-shell/reference/3.3/options/): distinguishing options and positional parameters in the 3.3.x line.
