# Reading Parameters from the Context of a Programmatically Declared Command

In Spring Shell, a command can be created with annotations or via a programmatic API. With programmatic declaration, the application creates a bean of type Command, describing the command name, arguments, options, and execution behavior using Command.Builder. When the user invokes the command, Spring Shell passes a CommandContext into the execution handler. CommandContext contains data for the current invocation so the command can read parameters without parsing the command string itself.

This lesson focuses on declaring arguments and options for a command using the builder and then retrieving their values through CommandContext. In the annotation model, Spring Shell binds parameters onto method arguments; in the programmatic model, the callback receives a CommandContext and explicitly reads the values it needs. This is an essential skill when building CLIs for deployments, report generation, data administration, or automated tasks. A command can accept command-line input, validate values, and forward normalized data to a business service.

## 1. Data Flow of a Programmatically Declared Command

For programmatically declared commands, definition and parameter reading are two related but distinct stages:

1. At application startup, the Command bean describes the command structure: name, description, arguments, options, and execution handler.
2. Spring Shell registers the command into CommandRegistry.
3. When the user runs the command, the parser parses the command line and creates ParsedInput.
4. The framework creates a CommandContext for the invocation, containing ParsedInput along with supporting services.
5. The execute handler receives CommandContext, retrieves arguments/options, and calls business logic.

~~~mermaid
flowchart TD
    A[Command bean] --> B[CommandRegistry]
    C[User enters command] --> D[CommandParser]
    D --> E[ParsedInput]
    B --> F[CommandExecutor]
    E --> F
    F --> G[CommandContext]
    G --> H[execute handler]
    H --> I[Read arguments and options]
    I --> J[Business service]
    J --> K[Result or output]
~~~

Remember that CommandContext represents data for a single execution. Do not manually instantiate context inside a command bean. The framework passes context into the callback when the command is invoked; read context only within that invocation's scope and never store it as shared bean state.

## 2. Declaring Arguments and Options in Command.Builder

In Spring Shell 4.x, programmatic commands are defined with Command.Builder. The two parameter descriptors are CommandArgument and CommandOption:

- CommandArgument describes positional arguments. Each argument has an index, description, default value, data type, and an optional variadic flag.
- CommandOption describes named options. Each option can have a shortName, longName, description, required status, default value, and data type.

You can create these descriptors using the static with() builder:

~~~java
CommandArgument period = CommandArgument.with()
        .index(0)
        .description("Report period")
        .defaultValue("monthly")
        .type(String.class)
        .build();

CommandOption format = CommandOption.with()
        .shortName('f')
        .longName("format")
        .description("Report format")
        .defaultValue("csv")
        .type(String.class)
        .build();
~~~

Argument indices start at 0. Thus, the first argument is read with getArgumentByIndex(0), and the second with getArgumentByIndex(1). Options are looked up by short name or long name, regardless of where the user places the option on the command line.

Command.Builder accepts these descriptors via arguments(...) and options(...). Once the command is registered, this metadata helps Spring Shell understand syntax, help output, and input parsing.

In a Spring application context, Spring Shell automatically places beans of type Command into CommandRegistry by default. Thus, programmatic commands are usually created by a @Bean method; the registry and executor use that command when the user invokes its name.

## 3. What Does CommandContext Provide?

In Spring Shell 4.x, CommandContext is a record holding runtime details of the current command:

| Member | Type | Purpose |
|---|---|---|
| parsedInput() | ParsedInput | Complete parsed command-line result |
| commandRegistry() | CommandRegistry | Set of registered commands in the application |
| outputWriter() | PrintWriter | Writes content to the shell |
| inputReader() | InputReader | Reads additional user input while the command runs |

CommandContext also provides convenience methods for looking up parameters:

| Method | Lookup Strategy |
|---|---|
| getArgumentByIndex(int index) | Gets argument by index, starting from 0 |
| getOptionByLongName(String longName) | Gets option by long name |
| getOptionByShortName(char shortName) | Gets option by short name character |
| getOptionByName(String optionName) | Gets option by short or long name |

Argument and option lookup methods may return null if not found. Therefore, commands should check the result before reading value().

## 4. Reading Positional Arguments

getArgumentByIndex() returns a CommandArgument. The user-supplied value is retrieved via value(); description and default value can be read via description() and defaultValue().

~~~java
CommandArgument periodArgument = context.getArgumentByIndex(0);

String period = periodArgument == null
        ? "monthly"
        : periodArgument.value();
~~~

The snippet above illustrates reading the first argument. In real commands, handle blank or null values as well and fall back to the declared defaultValue if needed:

~~~java
private static String argumentValue(
        CommandArgument argument,
        String fallback) {

    if (argument == null) {
        return fallback;
    }

    String value = argument.value();
    if (value != null && !value.isBlank()) {
        return value;
    }

    String defaultValue = argument.defaultValue();
    return defaultValue == null || defaultValue.isBlank()
            ? fallback
            : defaultValue;
}
~~~

For variadic arguments, CommandArgument metadata can mark variadic=true. When multiple values are needed, declare this explicitly on the command and verify how arguments are distributed by index. Do not assume all remaining arguments belong to a single parameter if the command declares multiple distinct arguments.

## 5. Reading Named Options

Options are read by name rather than position. For example, for an option with long name format and short name f, you can use any of three methods:

~~~java
CommandOption byLongName = context.getOptionByLongName("format");
CommandOption byShortName = context.getOptionByShortName('f');
CommandOption byEitherName = context.getOptionByName("format");
~~~

CommandOption provides value() for the runtime value, defaultValue() for the declared default, required() to check whether the option is mandatory, and type() to read the declared data type.

~~~java
private static String optionValue(
        CommandOption option,
        String fallback) {

    if (option == null) {
        return fallback;
    }

    String value = option.value();
    if (value != null && !value.isBlank()) {
        return value;
    }

    String defaultValue = option.defaultValue();
    return defaultValue == null || defaultValue.isBlank()
            ? fallback
            : defaultValue;
}
~~~

When retrieving an option, pass the bare name such as format or the character f. Do not pass strings with `--` or `-` prefixes. When calling getOptionByShortName(), the argument must be a char.

## 6. Complete Example: A Report Generation Command

The following example declares a report command as a Command bean. Users can pass the report period positionally and pick a format or dry-run mode using options:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandArgument;
import org.springframework.shell.core.command.CommandOption;

@Configuration
class ReportCommandConfiguration {

    @Bean
    Command reportCommand(ReportService reportService) {
        return Command.builder()
                .name("report")
                .description("Generate report by period")
                .arguments(
                        CommandArgument.with()
                                .index(0)
                                .description("Report period")
                                .defaultValue("monthly")
                                .type(String.class)
                                .build()
                )
                .options(
                        CommandOption.with()
                                .shortName('f')
                                .longName("format")
                                .description("Format: csv or json")
                                .defaultValue("csv")
                                .type(String.class)
                                .build(),
                        CommandOption.with()
                                .shortName('d')
                                .longName("dry-run")
                                .description("Simulate only, do not write data")
                                .defaultValue("false")
                                .type(Boolean.class)
                                .build()
                )
                .execute(context -> {
                    CommandArgument periodArgument =
                            context.getArgumentByIndex(0);
                    CommandOption formatOption =
                            context.getOptionByLongName("format");
                    CommandOption dryRunOption =
                            context.getOptionByShortName('d');

                    String period = argumentValue(
                            periodArgument, "monthly");
                    String format = optionValue(
                            formatOption, "csv");
                    boolean dryRun = Boolean.parseBoolean(
                            optionValue(dryRunOption, "false"));

                    if (!format.equals("csv") && !format.equals("json")) {
                        throw new IllegalArgumentException(
                                "Format only supports csv or json");
                    }

                    return reportService.generate(period, format, dryRun);
                });
    }

    private static String argumentValue(
            CommandArgument argument,
            String fallback) {
        if (argument == null) {
            return fallback;
        }
        String value = argument.value();
        if (value != null && !value.isBlank()) {
            return value;
        }
        String defaultValue = argument.defaultValue();
        return defaultValue == null || defaultValue.isBlank()
                ? fallback
                : defaultValue;
    }

    private static String optionValue(
            CommandOption option,
            String fallback) {
        if (option == null) {
            return fallback;
        }
        String value = option.value();
        if (value != null && !value.isBlank()) {
            return value;
        }
        String defaultValue = option.defaultValue();
        return defaultValue == null || defaultValue.isBlank()
                ? fallback
                : defaultValue;
    }
}
~~~

Assume ReportService is a Spring-managed business service. The command simply reads input data, validates the format, and forwards values to the service.

Users can invoke:

~~~text
report quarterly --format=json --dry-run=true
report yearly -f=csv -d=false
report
~~~

In the first command, argument index 0 is quarterly; the two options have values json and true. The second command uses short names f and d. The last command passes no parameters, so the command uses the declared default values.

The execute handler in the example returns a String. Spring Shell writes the return value to shell output. If you want to print multiple lines or control output directly, use context.outputWriter().println(...). In that case, the callback can use the Consumer form:

~~~java
.execute(context -> {
    context.outputWriter().println("Processing command...");
})
~~~

Command.Builder has two execute overloads: one accepting Consumer<CommandContext> and one accepting Function<CommandContext, String>. Choose Consumer when writing output yourself; choose Function when returning a string for the framework to display.

## 7. Reading the Full ParsedInput When Flexible Handling Is Needed

When you only need a few known parameters, getOptionByLongName(), getOptionByShortName(), and getArgumentByIndex() are the most concise ways to read them. When you need to inspect all input data, use parsedInput():

~~~java
ParsedInput input = context.parsedInput();

String commandName = input.commandName();
List<String> subCommands = input.subCommands();
List<CommandArgument> arguments = input.arguments();
List<CommandOption> options = input.options();
~~~

Example iterating over options:

~~~java
for (CommandOption option : context.parsedInput().options()) {
    context.outputWriter().printf(
            "Option %s has value %s%n",
            option.longName(),
            option.value()
    );
}
~~~

This iteration is useful for generic commands, diagnostic commands, or tools that handle many options. Avoid printing the full context or all option values in production if a command might receive tokens, passwords, or sensitive data.

## 8. CommandContext Also Supports Interactive Output and Input

CommandContext contains more than arguments and options. Its inputReader() and outputWriter() members support interactive communication with the user:

- outputWriter() returns a PrintWriter for writing messages or results.
- inputReader() returns an InputReader for prompting for an extra line of input while the command is running.
- readPassword() can be used when secrets need to be entered; it returns a char[].

Example reading an additional confirmation:

~~~java
String confirmation;
try {
    confirmation = context.inputReader()
            .readInput("Confirm deployment? (yes/no): ");
} catch (Exception exception) {
    throw new IllegalStateException(
            "Unable to read confirmation from terminal", exception);
}
~~~

InputReader serves data entered after the command has started. It differs from command-line arguments and options. When running scripts or in non-interactive mode, do not depend on prompts for mandatory values; supply them via command arguments or options.

## 9. Data Types, Defaults, and Validation

CommandArgument and CommandOption store value as a String in the runtime API. The type() property describes the declared parameter type, while command code should still convert and validate values before passing them to business logic.

Example converting a limit option to an integer:

~~~java
CommandOption limitOption = context.getOptionByLongName("limit");
String rawLimit = optionValue(limitOption, "20");

int limit;
try {
    limit = Integer.parseInt(rawLimit);
} catch (NumberFormatException exception) {
    throw new IllegalArgumentException(
            "limit must be an integer", exception);
}

if (limit < 1 || limit > 500) {
    throw new IllegalArgumentException(
            "limit must be between 1 and 500");
}
~~~

Process inputs in order:

1. Look up the argument or option with the right method.
2. Handle the missing-value case.
3. Apply defaultValue if the command permits it.
4. Convert the string to a domain type such as number, boolean, date, or enum.
5. Validate value ranges and business rules.
6. Forward only valid data to the service.

Declare required(true) for mandatory options and defaultValue(...) for optional options that have defaults. Even after declaring required, keep validation at the command boundary for critical business invariants.

## 10. Common Pitfalls

| Error | Cause | Resolution |
|---|---|---|
| getArgumentByIndex() returns null | Index does not exist or command does not receive that argument | Check index and metadata in arguments(...) |
| getOptionByLongName() returns null | Wrong option name or option was not declared | Use the bare name and check longName(...) |
| Option value is blank | User omitted the option or default value was not applied as expected | Check value() and defaultValue() separately |
| Reading the wrong argument | Using a 1-based index | Argument indices start at 0 |
| Option not found by short name | Passing a string instead of a char | Use getOptionByShortName('f') |
| Type conversion fails | Input is not in the expected format | Parse and report a helpful error to the user |
| Command hangs waiting for a prompt in scripts | Using InputReader for parameters needed upfront | Move inputs into arguments or options |
| Sensitive data exposure | Logging the entire ParsedInput or all option values | Read and log only required fields |

A common design mistake is mixing parameter reading with business logic. Keep the command callback short: read inputs, apply defaults, check formatting, and call a service. Large business rules belong in services so they can be reused and tested independently.

## 11. Testing Commands That Read Parameters

Tests should cover at least these cases:

- Passing all arguments and options.
- Omitting parameters that have defaultValue.
- Passing options using both short and long names.
- Missing required arguments or options.
- Passing malformed strings for numeric or boolean parameters.
- Passing values outside valid business bounds.

For Spring Shell integration tests, use ShellTestClient to send commands and assert output. Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.mockito.BDDMockito.given;

@ShellTest
@ContextConfiguration(classes = ReportCommandConfiguration.class)
class ReportCommandTests {

    @Autowired
    ShellTestClient client;

    @MockitoBean
    ReportService reportService;

    @Test
    void readsArgumentAndOptions() throws Exception {
        given(reportService.generate("quarterly", "json", true))
                .willReturn("Generated quarterly report");

        ShellScreen screen = client.sendCommand(
                "report quarterly --format=json --dry-run=true");

        ShellAssertions.assertThat(screen)
                .containsText("Generated quarterly report");
    }
}
~~~

Mock ReportService when the test's goal is verifying parameter reading and forwarding. To test business rules, write dedicated unit tests for the service. This separation makes it easy to pinpoint whether a failure lies in command registration, reading data from context, or business logic.

## 12. Practice Exercise

Create a backup command using Command.Builder with this structure:

- Argument index 0: source directory path, defaulting to current.
- Option --destination, short name -t: destination directory, defaulting to backup.
- Option --compress, short name -c: boolean, defaulting to false.
- Execute handler reads all three values via CommandContext and returns a message describing the backup plan.

Try these commands:

~~~text
backup
backup documents
backup documents --destination=archive
backup documents -t=archive --compress=true
~~~

After completing it, verify:

1. Is the argument retrieved using index 0?
2. Can options be read by both long name and short name?
3. When parameters are omitted, is defaultValue applied properly?
4. When compress receives an invalid value, does the command report a clear error?
5. Does the callback forward validated data to a service rather than implementing all business logic itself?

## References

- [Spring Shell – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell – Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [Spring Shell API – CommandContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html)
- [Spring Shell API – CommandArgument](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandArgument.html)
- [Spring Shell API – CommandOption](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html)
- [Spring Shell API – Command.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.Builder.html)
- [Spring Shell – Reading Input](https://docs.spring.io/spring-shell/reference/commands/reading.html)
