# Reading Parsed Options and Version-Appropriate Context Data

When a command is executed, Spring Shell does more than just invoke the handler method. The framework also provides information about the current invocation: which options were parsed, which arguments were passed, which command is running, and how to read/write data with the terminal. This information is gathered in `CommandContext`.

`CommandContext` is useful when a command needs to process input dynamically, check whether an option was passed, inspect parser output, or interact directly with the shell. Its API changed significantly between Spring Shell 3.x and 4.x. In 3.x, the context is an interface with `get...()` methods and exposes `ShellContext`; in 4.x, the context is a record containing `ParsedInput`, `CommandRegistry`, `PrintWriter`, and `InputReader`.

Therefore, when reading code examples or upgrading an application, you need to identify the exact major version before choosing packages and methods. You cannot simply replace `getOptionValue(...)` with a similarly named method in 4.x: the data model has been reorganized.

## `CommandContext` Holds Current Invocation Information

Distinguish three scopes of information:

- **Command data:** command name, options, and arguments the user just passed.
- **Execution context:** information related to the shell or command registry, depending on the version.
- **I/O channels:** how the command reads additional data and writes results to the terminal.

The diagram below shows where the context sits in the processing flow:

```mermaid
flowchart TD
    A[User enters command] --> B[Parser tokenizes input]
    B --> C[Option and argument binding]
    C --> D[CommandContext for invocation]
    D --> E[Read options / arguments]
    D --> F[Read state or metadata]
    D --> G[Read additional input]
    D --> H[Write output]
    E --> I[Command method or target]
    F --> I
    G --> I
    I --> H
```

For commands with a fixed input contract, prefer declaring `@Option` and `@Argument` directly on method parameters. Use `CommandContext` when you need access to general parser data, check whether an option is present, read multiple dynamic values, or interact with shell input/output.

## Spring Shell 3.x: Interface and `get...()` Methods

In Spring Shell 3.x, `CommandContext` belongs to the `org.springframework.shell.command` package and is an interface. When using a `Function` or `Consumer` target with `CommandRegistration`, Spring Shell passes the context into the lambda.

Key methods:

| Method | Data Received | When to Use |
| --- | --- | --- |
| `getOptionValue(name)` | Mapped option value | Retrieve value by option name |
| `hasMappedOption(name)` | `true` if the option was mapped | Distinguish options that have a parser-mapped value |
| `getRawArgs()` | Array of raw command argument strings | Diagnostics or cases requiring original tokens |
| `getParserResults()` | Parsed results for options and positional tokens | Inspect parser details, errors, and unmapped tokens |
| `getCommandRegistration()` | Registration of the currently running command | Read command metadata and configuration |
| `getTerminal()` | JLine Terminal | Read/write directly through the terminal |
| `getShellContext()` | Shell context shared across invocations | Inspect interaction mode and PTY status |

### Reading Option Values with `getOptionValue`

For commands registered with the builder, `getOptionValue("...")` retrieves the value by declared option name. For example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class OrderCommandConfiguration {

    @Bean
    CommandRegistration orderShowCommand(OrderService orderService) {
        return CommandRegistration.builder()
                .command("order show")
                .withOption()
                    .longNames("code")
                    .type(String.class)
                    .required()
                    .and()
                .withOption()
                    .longNames("include-items")
                    .type(Boolean.class)
                    .defaultValue("false")
                    .and()
                .withTarget()
                    .function(context -> {
                        String code = context.getOptionValue("code");
                        Boolean includeItems =
                                context.getOptionValue("include-items");

                        return orderService.describe(
                                code, Boolean.TRUE.equals(includeItems));
                    })
                    .and()
                .build();
    }
}
```

The user invokes:

```text
order show --code ORD-2026-001
order show --code ORD-2026-001 --include-items true
```

The target reads options by logical names `code` and `include-items`, without needing to locate token positions on the command line. The target type is declared via `.type(...)`; the value returned by `getOptionValue(...)` is mapped according to the option configuration and Spring Shell's conversion service.

`getOptionValue(...)` does not replace declaring `required`, `defaultValue`, data type, or validation. Those rules should be described in the registration so the parser and help system understand the input contract properly.

### Checking Whether an Option Was Mapped

Some commands need to distinguish between a user omitting an option and passing it. Use `hasMappedOption(name)` to ask the parser whether that option was mapped:

```java
.function(context -> {
    boolean includeItemsWasMapped =
            context.hasMappedOption("include-items");

    Boolean includeItems = context.getOptionValue("include-items");

    if (!includeItemsWasMapped) {
        return "User did not provide --include-items";
    }

    return "Value of include-items: " + includeItems;
})
```

This method is helpful when you need to check mapping status, but do not infer every detail about value origin from a single boolean alone. When an option has a `defaultValue`, test the behavior of your exact version to see how the parser marks default values. If business logic only needs the final value, reading `getOptionValue(...)` is sufficient.

### Reading Parser Results and Positional Tokens

`getParserResults()` returns `CommandParser.CommandParserResults`. This result provides:

- `registration()`: the registration used to parse the command.
- `results()`: list of mapped option results and their corresponding values.
- `positional()`: positional tokens not mapped to an option.
- `errors()`: recorded syntax parsing errors.

Example checking leftover tokens:

```java
.function(context -> {
    var parserResults = context.getParserResults();

    if (!parserResults.positional().isEmpty()) {
        return "Unprocessed arguments present: "
                + String.join(", ", parserResults.positional());
    }

    return "Options were parsed successfully.";
})
```

Normally, the parser and option configuration already handle missing-value or syntax errors before the target runs. `getParserResults()` is more useful when a command needs to observe detailed parser output or when the application uses a custom parser. You should not rewrite a parser by iterating over `getRawArgs()` if the data is already available in the parsed results.

### Reading Raw Arguments and Registration

`getRawArgs()` returns the raw argument strings passed to the command. This data is useful for diagnostics, but it should not be treated as the primary API for retrieving named options. Syntax forms, option ordering, and quoting rules can vary; use `getOptionValue(...)` and `getParserResults()` to work with data already understood by the parser.

`getCommandRegistration()` returns the current registration. You can use it when checking metadata such as the command name or option configuration. If you only need user-entered values, read the options directly instead of traversing the registration.

### Reading Shell Context with `getShellContext`

In 3.x, `getShellContext()` returns `ShellContext`, a shell-level context that can be used to share certain information across components and across command invocations. Two properties commonly checked are:

```java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.context.ShellContext;

ShellContext shellContext = context.getShellContext();
InteractionMode mode = shellContext.getInteractionMode();
boolean hasPty = shellContext.hasPty();
```

`InteractionMode` has the values `INTERACTIVE`, `NONINTERACTIVE`, and `ALL`. `hasPty()` indicates whether the terminal has a pseudo-terminal; this value can be `false` when output is piped to a file or when a command runs in CI without a real terminal.

Do not confuse `ShellContext` with `CommandContext`: `CommandContext` describes the current invocation; `ShellContext` describes shell state that can persist across multiple invocations. Do not store important business data or secrets in the shell context just because it outlives a single command.

### Reading and Writing Through Terminal in 3.x

`getTerminal()` returns `org.jline.terminal.Terminal`. With a `Consumer` target, you can write via the terminal's writer:

```java
.consumer(context -> {
    String code = context.getOptionValue("code");
    context.getTerminal().writer()
            .println("Processing order " + code);
    context.getTerminal().writer().flush();
})
```

Reading and writing through the context's terminal allows the command to work with the current shell's I/O. Avoid using `System.out` or `System.in` for every situation if the application needs terminal testing, output redirection, or execution in environments with custom I/O configuration.

## Spring Shell 4.x: Record and Parsed Data

In Spring Shell 4.x, `CommandContext` moved to the `org.springframework.shell.core.command` package and is defined as a record:

```java
public record CommandContext(
        ParsedInput parsedInput,
        CommandRegistry commandRegistry,
        PrintWriter outputWriter,
        InputReader inputReader) {
}
```

This record provides four components:

| Component | Type | Meaning |
| --- | --- | --- |
| `parsedInput()` | `ParsedInput` | Parser output separating command name, subcommands, options, and arguments |
| `commandRegistry()` | `CommandRegistry` | Registry containing commands registered by the application |
| `outputWriter()` | `PrintWriter` | Writer dedicated to command output |
| `inputReader()` | `InputReader` | API for reading additional input from the user |

In addition to the record accessors, the context provides convenience methods:

- `getOptionByName(String)`: finds an option by short or long name.
- `getOptionByLongName(String)`: finds an option by long name.
- `getOptionByShortName(char)`: finds an option by short name.
- `getArgumentByIndex(int)`: finds an argument by index.

The option and argument lookup methods return `null` if not found, so check for null before reading data.

### Reading Options and Arguments in 4.x

Example of a command receiving `CommandContext` directly:

```java
import org.springframework.shell.core.command.CommandArgument;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.annotation.Command;

@Command(name = "order inspect", description = "Inspect order input data")
public void inspect(CommandContext context) {
    CommandOption statusOption = context.getOptionByLongName("status");
    CommandArgument codeArgument = context.getArgumentByIndex(0);

    String status = statusOption == null ? null : statusOption.value();
    String orderCode = codeArgument == null ? null : codeArgument.value();

    context.outputWriter().println("Order code: " + orderCode);
    context.outputWriter().println("Status: " + status);
    context.outputWriter().flush();
}
```

In 4.x, `CommandOption` and `CommandArgument` are records describing both metadata and runtime values. Commonly used accessors:

| Record | Accessor | Meaning |
| --- | --- | --- |
| `CommandOption` | `longName()`, `shortName()` | Long and short names of the option |
| `CommandOption` | `value()` | Option value recorded by the parser |
| `CommandOption` | `defaultValue()`, `required()`, `type()` | Option metadata |
| `CommandArgument` | `index()` | Argument position |
| `CommandArgument` | `value()` | Argument value recorded by the parser |
| `CommandArgument` | `defaultValue()`, `type()`, `variadic()` | Argument metadata |

In the 4.x API, `value()` on these records has type `String`. If a command needs a value converted to `Long`, `LocalDate`, an enum, or a domain type, declare the type directly on the `@Option`/`@Argument` parameter so Spring Shell performs binding and conversion. Only read `value()` when you need to inspect the raw parser-recorded data or when intentionally converting with custom rules.

Example with explicit parameter types:

```java
@Command(name = "order show", description = "Display order")
public String show(
        @Argument(index = 0) Long orderId,
        @Option(longName = "status") OrderStatus status) {

    return orderService.describe(orderId, status);
}
```

Here, `orderId` and `status` are received via method binding. There is no need to access `CommandContext` just to convert a string into a Java type.

### Reading the Full Structure via `ParsedInput`

`context.parsedInput()` returns a `ParsedInput` record, consisting of:

- `commandName()`: main command name.
- `subCommands()`: list of words forming the subcommand part.
- `options()`: list of parsed `CommandOption` items.
- `arguments()`: list of parsed `CommandArgument` items.

Example:

```java
@Command(name = "command inspect", description = "Display parsed command structure")
public void inspect(CommandContext context) {
    var parsed = context.parsedInput();

    context.outputWriter().println("Command: " + parsed.commandName());
    context.outputWriter().println("Subcommands: " + parsed.subCommands());

    parsed.options().forEach(option ->
            context.outputWriter().println(
                    "Option --" + option.longName() + " = " + option.value()));

    parsed.arguments().forEach(argument ->
            context.outputWriter().println(
                    "Argument[" + argument.index() + "] = " + argument.value()));

    context.outputWriter().flush();
}
```

`ParsedInput` is suitable when a command needs to iterate over a set of options or arguments that varies by configuration. For typical commands, using `getOptionByLongName(...)` or `getArgumentByIndex(...)` is more direct.

### Looking Up Commands in `CommandRegistry`

`commandRegistry()` provides the application's command registry. It can be used to look up a registered command:

```java
var command = context.commandRegistry().getCommandByName("order show");

if (command != null) {
    context.outputWriter().println(command.getDescription());
}
```

`CommandRegistry` is a registry of commands, not shell-wide state like `ShellContext` in 3.x. If the application needs to store shared business state across multiple commands, place that state in a Spring bean/service with an appropriate lifecycle scope rather than treating the registry as session storage.

## Reading Additional Input and Writing Output in 4.x

Spring Shell 4.x separates I/O into two APIs in the context: `InputReader` and `PrintWriter`.

### Reading a Line of Input

`InputReader.readInput(...)` reads a line from the user and can display a prompt:

```java
@Command(name = "customer note", description = "Enter a note for a customer")
public String addNote(CommandContext context) throws Exception {
    String note = context.inputReader().readInput("Note: ");
    customerService.addNote(note);
    return "Note saved.";
}
```

Only request additional input when the execution flow can interact with a user. For commands invoked from scripts or pipelines, define behavior in advance for when interactive input is unavailable and test EOF or redirected stdin cases.

### Reading Passwords

`InputReader.readPassword(...)` returns `char[]`, which is safer than `String` when reading secrets because the application can clear the array contents after use:

```java
import java.util.Arrays;

@Command(name = "account authenticate", description = "Authenticate account")
public String authenticate(CommandContext context) throws Exception {
    char[] password = context.inputReader().readPassword("Password: ");

    try {
        accountService.authenticate(password);
        return "Authentication succeeded.";
    }
    finally {
        Arrays.fill(password, '\0');
    }
}
```

Do not convert passwords to `String` unless necessary, do not print them to the terminal, and do not write them to logs. Clearing the array reduces the time secret data remains in application memory.

### Writing Output

Use `outputWriter()` to write results to the current shell's output stream:

```java
@Command(name = "system status", description = "Display system status")
public void status(CommandContext context) {
    context.outputWriter().println("Customer service: available");
    context.outputWriter().println("Order service: available");
    context.outputWriter().flush();
}
```

`PrintWriter` is the output channel provided by Spring Shell to commands. Using it instead of calling `System.out` directly ensures output flows through the shell configuration and makes testing easier.

## API Comparison Table: 3.x vs. 4.x

| Need | Spring Shell 3.x | Spring Shell 4.x |
| --- | --- | --- |
| `CommandContext` package | `org.springframework.shell.command.CommandContext` | `org.springframework.shell.core.command.CommandContext` |
| Context type | Interface | Record |
| Read option by name | `getOptionValue("name")` | `getOptionByName("name").value()` or declare method parameter |
| Check if option was mapped | `hasMappedOption("name")` | Check whether `getOptionByName(...)` is `null` and inspect `ParsedInput` |
| Read arguments | Via target method, parser results, or raw args | `getArgumentByIndex(index)` or `parsedInput().arguments()` |
| Parser results | `getParserResults()` | `parsedInput()` |
| Registration/registry | `getCommandRegistration()` | `commandRegistry()` |
| Terminal/output | `getTerminal()` then obtain writer | `outputWriter()` |
| Read additional input | Typically via terminal/LineReader depending on configuration | `inputReader().readInput(...)` |
| Read password | Depending on terminal/LineReader integration | `inputReader().readPassword(...)` returning `char[]` |
| Shell-wide context | `getShellContext()` | No equivalent component in the `CommandContext` record |

These changes are API changes, not mere method renames. When migrating 3.x code to 4.x, you must update package imports, how parser data is accessed, and how terminal I/O is performed.

## Migrating 3.x Code to 4.x

Suppose 3.x code reads options as follows:

```java
String code = context.getOptionValue("code");
boolean mapped = context.hasMappedOption("details");
String[] rawArgs = context.getRawArgs();
Terminal terminal = context.getTerminal();
```

In 4.x, if you want to read the corresponding parser data:

```java
CommandOption codeOption = context.getOptionByLongName("code");
CommandOption detailsOption = context.getOptionByLongName("details");
String code = codeOption == null ? null : codeOption.value();
boolean detailsWasParsed = detailsOption != null;

ParsedInput parsed = context.parsedInput();
List<CommandArgument> arguments = parsed.arguments();
PrintWriter writer = context.outputWriter();
```

If you only need Java-typed values, the simplest migration path is usually declaring `@Option` or `@Argument` on method parameters and letting Spring Shell bind the data. Do not try to reconstruct `getRawArgs()` by concatenating `ParsedInput`, because parsed data structures do not necessarily preserve the user's original typing, whitespace, or quotes.

There is no `getShellContext()` method in the 4.x record. If legacy code used `ShellContext` to hold application state across commands, identify the exact data that needs to be shared and move it into a Spring bean/service with an appropriate lifecycle scope. If you only need to know which environment a command is running in, design explicit configuration or inputs for the application; do not assume `CommandRegistry` replaces `ShellContext`.

## Common Pitfalls

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Importing `org.springframework.shell.command.CommandContext` in 4.x | Class not found in the new package | Use `org.springframework.shell.core.command.CommandContext` |
| Calling `getOptionValue(...)` in 4.x | Method does not exist | Use `getOptionByName(...)` or declare method parameters |
| Calling `getTerminal()` in 4.x | New context API does not expose terminal | Use `outputWriter()` and `inputReader()` |
| Assuming `CommandOption.value()` is already converted | May receive a string instead of a domain type | Use method parameter binding or explicit conversion |
| Omitting `null` checks on option/argument lookups in 4.x | Can throw `NullPointerException` | Check results of `getOption...()` and `getArgumentByIndex()` |
| Using `getRawArgs()` to re-parse options | Creates a second parser that easily diverges from framework rules | Use `getOptionValue()` and `getParserResults()` in 3.x |
| Confusing `ShellContext` with `CommandContext` | Mixes shell state with single-invocation data | Separate shell-wide state from command invocation context |
| Writing output directly via `System.out` in all commands | Hard to test and may bypass the shell output writer | Use terminal writer in 3.x or `outputWriter()` in 4.x |
| Reading passwords into `String` and keeping them long | Secrets linger longer in memory | Use `readPassword()` returning `char[]` in 4.x and clear the array after use |

## Workflow for Choosing Context APIs

1. Confirm the resolved Spring Shell major/minor version in dependencies.
2. Select the matching `CommandContext` package and API for that version.
3. If inputs are fixed, prefer declaring `@Option` and `@Argument` on method parameters.
4. If parser data access is needed, use the version-appropriate context methods.
5. If additional input or output is needed, use Terminal in 3.x and `InputReader`/`PrintWriter` in 4.x.
6. If shared state across commands is needed, clearly distinguish shell context from application state.
7. Test commands in both interactive terminal and script/non-interactive modes if the application supports both.

`CommandContext` enables commands to work with parsed data and shell I/O resources. Using the right API for your version prevents compilation errors during upgrades, keeps option reading consistent, and cleanly separates per-invocation data from shared application state.

## References

- [Command Context – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [CommandContext API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html)
- [ParsedInput API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ParsedInput.html)
- [CommandOption API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html)
- [CommandArgument API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandArgument.html)
- [InputReader API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InputReader.html)
- [Reading Input – Spring Shell 4.0.2](https://docs.spring.io/spring-shell/reference/commands/reading.html)
- [Writing Output – Spring Shell 4.0.2](https://docs.spring.io/spring-shell/reference/commands/writing.html)
- [Command Registration – Spring Shell 3.4.2](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html)
- [CommandContext API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandContext.html)
- [ShellContext API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/context/ShellContext.html)
