# Error Reporting for Missing Values, Missing Arguments, or Unknown Options

## 1. Why distinguish syntax errors?

When invoking a command, users may forget a required option, type an option name without a value, omit a positional argument, or misspell an option name. These errors have different causes and need messages that help users fix the exact part of the input that is wrong.

For example, with the command `user disable`:

| Case | Illustrative command | Meaning |
|---|---|---|
| Missing required option | `user disable alice` | `--reason` was not provided. |
| Missing option value | `user disable alice --reason` | Option name is present without a following value. |
| Missing argument | `user disable --reason="resigned"` | Username at the first position was not provided. |
| Unknown option | `user disable alice --reason=x --reasn=y` | Option name is misspelled or does not belong to the command. |
| Invalid data type | `report run --limit=abc` | Value cannot be converted to the type required by the parameter. |

Do not collapse all of these into a generic message like "invalid command". A helpful message should point out the option or argument name, state the condition that must be met, and suggest how to view the syntax.

## 2. How does Spring Shell process a command line?

In Spring Shell 4.x, the parser transforms a text line into a `ParsedInput` object containing the command name, subcommands, option list, and argument list. The command executor looks up the command in the registry, and then the adapter maps the parsed data onto the parameters of the `@Command` method.

~~~mermaid
flowchart TD
    A[User enters command line] --> B[CommandParser]
    B --> C[ParsedInput: command, options, arguments]
    C --> D[CommandRegistry finds command]
    D --> E[Adapter maps Java parameters]
    E --> F[Bean Validation and type conversion]
    F --> G{Valid input?}
    G -->|Yes| H[Invoke command method]
    G -->|No| I[Error message / Usage error]
    H --> J[Output and ExitStatus]
~~~

The default parser supports two ways to pass options:

~~~text
--key=value
--key value
-k=value
-k value
~~~

Options and arguments can appear in different orders. Arguments are indexed starting at `0` in argument order, excluding options. To avoid confusion when there are multiple parameters, prefer named options.

Ordinary options require a value, placed after `=` or in the next token. Options of type `boolean` or `Boolean` are an exception: they can be used as a flag, e.g., `--notify` sets the value to `true`, or passed explicitly as `--notify=false` or `--notify false`. If the token following a boolean option is neither `true` nor `false`, that token is treated as an argument. Short option names cannot be bundled into groups like `-abc`; pass each option separately.

## 3. Declaring inputs with explicit rules

The following example declares a command with one required argument for the username, one required option for the reason, and one boolean option with a default value:

~~~java
package com.example.users;

import java.util.List;
import java.util.Set;

import jakarta.validation.constraints.NotBlank;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class UserCommands {

    private static final Set<String> SUPPORTED_OPTIONS =
            Set.of("reason", "notify");

    @Command(
            name = "user disable",
            description = "Disable an account",
            group = "User Management",
            help = "Usage: user disable <username> --reason=<text> [--notify=true|false]")
    public String disable(
            @Argument(index = 0, description = "Account username")
            @NotBlank String username,
            @Option(longName = "reason", required = true,
                    description = "Reason for disabling")
            @NotBlank String reason,
            @Option(longName = "notify", defaultValue = "false",
                    description = "Send notification to user")
            boolean notify,
            CommandContext context) {

        rejectUnknownOptions(context);

        // In a real application, call UserService to execute business logic.
        return "Disabled account " + username
                + ". Reason: " + reason
                + ". Notify: " + notify;
    }

    private void rejectUnknownOptions(CommandContext context) {
        List<String> unknown = context.parsedInput().options().stream()
                .map(option -> option.longName() != null
                        ? option.longName()
                        : String.valueOf(option.shortName()))
                .filter(name -> !SUPPORTED_OPTIONS.contains(name))
                .toList();

        if (!unknown.isEmpty()) {
            String names = unknown.stream()
                    .map(name -> name.length() == 1 ? "-" + name : "--" + name)
                    .collect(java.util.stream.Collectors.joining(", "));
            throw new IllegalArgumentException(
                    "Unsupported option: " + names
                            + ". Use 'help user disable' to view syntax.");
        }
    }
}
~~~

For Bean Validation annotations such as `@NotBlank` to work in a Spring Boot application, add a Bean Validation implementation, typically the `spring-boot-starter-validation` dependency. Spring Shell integrates validation on command parameters and checks constraints before invoking the method.

There are three important details in this example:

- `@Option(required = true)` requires the user to provide the `--reason` option. If the option is omitted, the command lacks sufficient input according to its declaration.
- `@NotBlank` also checks for empty or whitespace-only values. `--reason=""` passes a value, but that value is invalid.
- `@Argument` has no `required` attribute. If an argument must have content, add a constraint such as `@NotBlank` or check manually. You can set `defaultValue` if the argument is genuinely allowed to be omitted.

Valid examples:

~~~text
shell:>user disable alice --reason="resigned" --notify=true
Disabled account alice. Reason: resigned. Notify: true

shell:>user disable alice --reason="resigned" --notify
Disabled account alice. Reason: resigned. Notify: true
~~~

## 4. Missing required option

An option can be marked required with `required = true` in `@Option`. When the user omits that option, Spring Shell reports a usage error and does not execute the command's business logic.

With the command above, the following command is missing `--reason`:

~~~text
shell:>user disable alice --notify=true
~~~

The message may look like:

~~~text
Missing required option: --reason
~~~

This text illustrates the error meaning; exact wording depends on the version, adapter, and result handler in use. What matters is that the message identifies the exact missing option name.

Do not set `required = true` on an option while also expecting users to omit it because `defaultValue` is set. Pick a clear policy:

- Required option: use `required = true` without a default value.
- Optional option: leave `required` at its default `false`, optionally providing `defaultValue`.

If a command needs to know whether the user actually entered the option, inspect option state in `CommandContext` rather than merely comparing the value after defaults have been applied.

## 5. Missing option value

Missing an option and missing an option's value are two different errors. For example:

~~~text
user disable alice
~~~

does not include the `--reason` option; whereas:

~~~text
user disable alice --reason
~~~

includes the option name without an explicitly provided value.

Under Spring Shell 4.x syntax, options are written with the value right after `=` or in the next token. If you use the space-separated form and forget the value, the next token may be consumed by the parser as the option's value. Therefore, prefer `--key=value` in scripts, especially for options taking multiple values or values that might start with a hyphen.

An explicitly passed empty value, for example:

~~~text
user disable alice --reason=""
~~~

is different from omitting the value altogether. This case is passed into the parameter and then rejected by `@NotBlank`. Validation messages usually pinpoint which parameter failed the constraint, for example:

~~~text
The following constraints were not met:
    --reason: must not be blank
~~~

For values containing spaces, enclose the entire value in single or double quotes:

~~~text
user disable alice --reason="resigned upon request"
~~~

If a value needs to contain the same quote character used to enclose it, escape that quote with `\` or choose the other quote type. Unbalanced quotes are also an input syntax error.

## 6. Missing positional argument

Arguments are values without option names and are mapped by index. With the declaration:

~~~java
@Argument(index = 0, description = "Account username")
@NotBlank String username
~~~

the first value after the command name is mapped to `username`. When invoking:

~~~text
shell:>user disable --reason="resigned"
~~~

the `username` argument is missing. Because the parameter is annotated with `@NotBlank`, validation rejects null or empty strings before the method body runs.

Illustrative message:

~~~text
The following constraints were not met:
    username: must not be blank
~~~

Do not add `required = true` to `@Argument`: that annotation does not have that attribute. Use `@NotBlank`, `@NotNull`, `@Size`, or business checks appropriate for the data type. If the argument is genuinely optional, declare `defaultValue` and handle the default explicitly.

When a command accepts a list of arguments, use `@Arguments` on an array or collection. You can limit the number of arguments with the `arity` attribute; if the command requires at least one element, check for an empty collection before processing.

## 7. Encountering unknown options or misspelled option names

A common mistake is misspelling an option name, such as `--reasn` instead of `--reason`. An unknown option is a name not in the option list declared by the command. This is not a "command not found" error: the command name is still valid, but the trailing input does not match the command's contract.

In Spring Shell 4.x, `CommandContext` provides `parsedInput()` to read the options the parser received. The example in section 3 compares entered option names against `SUPPORTED_OPTIONS` and throws an exception with a clear message if an unknown name is found. Illustrative output:

~~~text
shell:>user disable alice --reason="resigned" --reasn=x
Unsupported option: --reasn. Use 'help user disable' to view syntax.
~~~

This is an explicit application check after input has been parsed and the command method is invoked. A parser or adapter may also reject undeclared options before the method runs; in that case, the shell's default message appears and the check inside the method is not executed. If the application needs a uniform parsing policy across the entire shell, Spring Shell 4.x allows replacing the default parser by implementing `CommandParser` and registering the custom parser as a Spring bean.

When writing manual option-name checks:

- Retrieve parsed options from `context.parsedInput().options()`.
- Compare long names or short names against the options permitted by the command.
- Report all unknown names in a single message if possible.
- Suggest `help <command>` so users can see valid names.
- Do not silently ignore unknown options, because a typo could cause the command to run with an unintended default value.

If the command defines short option names, include those short names in the allowed list as well. Do not check only `longName()` and overlook single-character options.

## 8. Wrong data types and validation violations

Even when the option name is valid and a value has been provided, the data can still be invalid.

For example, a command accepting a record limit:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "report run", description = "Run report")
public String run(
        @Option(longName = "limit", defaultValue = "100")
        @Min(1) @Max(1000) int limit) {
    return "Generating report with at most " + limit + " records";
}
~~~

Different cases:

| Input | Error |
|---|---|
| `report run --limit=abc` | Cannot convert string `abc` to `int`. |
| `report run --limit=0` | Conversion succeeds, but violates `@Min(1)`. |
| `report run --limit=5000` | Conversion succeeds, but violates `@Max(1000)`. |
| `report run` | Uses default value `100`. |

Type conversion and validation are two distinct steps. Conversion verifies that data can be represented as the Java type; validation verifies whether that value lies within the accepted business domain.

## 9. Writing actionable error messages

Error messages should tell the user what needs to be fixed. A useful pattern is:

~~~text
Error: <specific problem>
Fix: <accepted syntax or value>
Help: help <command-name>
~~~

Example:

~~~text
Error: missing required option --reason.
Fix: user disable <username> --reason=<text>.
Help: help user disable
~~~

For validation errors, state the parameter name and the constraint to satisfy, such as "`--limit` must be between 1 and 1000". For type conversion errors, state the expected type, such as "`--limit` must be an integer". For unknown options, repeat the entered name and list valid names if the list is short.

Do not expose stack traces, connection details, tokens, or sensitive data in regular messages. Technical details can be written to logs, with debug mode assisting diagnostics during development.

### Mapping exceptions to usage status

`ExitStatusExceptionMapper` maps exceptions thrown during command execution to an appropriate `ExitStatus` and message. The following example treats `IllegalArgumentException` from input checks as a usage error:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.ParameterValidationException;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class CliErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper cliExitStatusMapper() {
        return exception -> {
            if (exception instanceof IllegalArgumentException) {
                return new ExitStatus(2, exception.getMessage());
            }
            if (exception instanceof ParameterValidationException) {
                return new ExitStatus(2, exception.getMessage());
            }
            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
~~~

Reference the mapper in `@Command`:

~~~java
@Command(
        name = "user disable",
        description = "Disable an account",
        exitStatusExceptionMapper = "cliExitStatusMapper")
~~~

Code `2` in the example is an application convention, not a mandatory code for all usage errors across all Spring Shell applications. Publish your CLI's exit code table and keep it stable for scripts. This mapper handles exceptions during command execution; syntax or input parsing errors may be handled by the shell at an earlier stage.

## 10. Using help and testing error cases

The built-in `help` command lets users inspect the command list and syntax details:

~~~text
shell:>help
shell:>help user disable
~~~

Help information should describe required options, data types, default values, and positional arguments. The `description` and `help` attributes on `@Command`, along with descriptions on `@Option` and `@Argument`, allow documentation to be generated directly from command declarations.

Command tests should cover both valid and invalid inputs:

1. Valid input: command is invoked and returns expected output.
2. Missing required option: message identifies the exact missing option name.
3. Option without value: command does not execute business logic with missing data.
4. Empty or whitespace-only value: Bean Validation rejects it per constraints.
5. Missing argument: message specifies the required positional parameter.
6. Unknown option: misspelled name is detected and guidance to check help is shown.
7. Wrong type or out-of-range value: message specifies expected type or bounds.
8. Non-interactive mode: verify the command returns a non-zero exit code on invalid input.

Spring Shell provides `@ShellTest`, `ShellTestClient`, and `ShellAssertions` to send commands and assert screen output. For contract tests, verify both the message content and that business methods are not invoked when input is invalid. For unknown-option checks using `CommandContext`, include tests with misspelled long option names and unsupported short option names.

## 11. When should you replace the default parser?

Most applications can use the default parser and declare clear options and arguments. Replace the parser only when your application's overall syntax has special requirements, such as custom token grouping, custom quoting rules, or a strict policy regarding unrecognized tokens.

Spring Shell 4.x provides the `CommandParser` interface with the `parse(String)` method returning `ParsedInput`. You can implement a custom parser and register it as a bean in the Spring context. A custom parser must preserve the command, option, and argument data structures expected by the command executor; therefore, thoroughly test cases with spaces, quotes, hyphens, booleans, options missing values, and positional arguments.

Do not replace the parser just to tweak a single message. First, properly declare `required`, `defaultValue`, `@Argument`, validation, and help. Use a custom parser when token-parsing policy genuinely differs from default rules.

## Conclusion

Good error reporting starts with accurately distinguishing the root cause: missing required option, missing option value, missing argument, unsupported option name, wrong type, or validation failure. Spring Shell 4.x provides `@Option`, `@Argument`, Bean Validation, `CommandContext`, `ParsedInput`, and `CommandParser` to build clear input rules. Declare requirements directly on parameters, provide actionable messages, test every error case, and keep exit codes consistent so both users and scripts know how to respond.

## References

- [Spring Shell 4.x – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.x – Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Shell 4.x – Option Help](https://docs.spring.io/spring-shell/reference/commands/help.html)
- [Spring Shell 4.x – Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.0.4 API – CommandContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html)
- [Spring Shell 4.0.4 API – ParsedInput](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ParsedInput.html)
- [Spring Shell 4.0.4 API – CommandParser](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html)
- [Spring Shell 4.x – Testing](https://docs.spring.io/spring-shell/reference/testing.html)
