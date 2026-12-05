# CommandParser and Parsing Rule Customization Points in 4.x

When a user enters a command line, Spring Shell must identify the command name, subcommands, options, and arguments before invoking the handler. In Spring Shell 4.x, `CommandParser` is the API responsible for parsing a raw input string into a `ParsedInput` structure. If the default syntax does not fit your application, you can replace the parser with a custom implementation registered in the Spring application context.

This lesson belongs to the **Command-Line Syntax** chapter of Spring Shell. It explains the role of `CommandParser`, the default rules, the parsed result structure, and how to customize parsing by wrapping `DefaultCommandParser` or constructing `ParsedInput` directly.

After this lesson, you will be able to:

- Describe where the parsing step sits in the command execution flow.
- Read the default option, argument, quoting, and escaping syntax of Spring Shell 4.x.
- Explain the roles of `CommandParser`, `DefaultCommandParser`, and `ParsedInput`.
- Register a custom parser as a Spring bean.
- Extend syntax by normalizing input and delegating the rest to the default parser.
- Recognize when you need to construct `ParsedInput` manually and how to test the parser.

## Where does parsing sit in the execution flow?

The parser sits between command registration and command execution. The command registry holds command definitions, including names, aliases, options, and arguments. The parser uses raw input together with those definitions to produce a parsed result. Then the command executor uses that result to locate the matching command and invoke the handler.

```mermaid
flowchart TD
    A[User enters command line] --> B[CommandParser.parse input]
    C[CommandRegistry: commands and metadata] --> B
    B --> D[ParsedInput]
    D --> E[CommandExecutor]
    C --> E
    E --> F[CommandContext and mapped parameters]
    F --> G[Validation]
    G --> H[Execute command]
    H --> I[Result and exit status]
```

Suppose the user enters:

```text
report export --format=csv monthly.csv
```

The parser must identify:

- Primary command: `report`.
- Subcommand: `export`.
- Option `format` with value `csv`.
- First positional argument with value `monthly.csv`.

The parser handles input syntax and structure. Executing business logic belongs to the execution target. Data constraints such as password length or quantity bounds are checked at the command-parameter validation step.

## Default rules in Spring Shell 4.x

`DefaultCommandParser` is the default implementation of `CommandParser`. It supports multi-level commands, short or long options, and positional arguments.

### Command, option, and argument syntax

General syntax model:

```text
CommandSyntax ::= CommandName [SubCommandName]* [Option | Argument]*
CommandName ::= String
SubCommandName ::= String
Option ::= ShortOption | LongOption
ShortOption ::= '-' Char ['=' | ' ']? String
LongOption ::= '--' String ['=' | ' ']? String
Argument ::= String
```

All of the following ways to pass options are valid:

```text
report export --format=csv
report export --format csv
report export -f=csv
report export -f csv
```

Options and arguments can appear in different positions in the remaining input:

```text
report export --format=csv monthly.csv --compress true
report export monthly.csv --compress=true --format csv
```

Arguments are indexed starting at `0` in order of appearance within the argument group. Options are named data; arguments are positional data. For commands with subcommands or many parameters, named options usually make commands clearer.

Key rules to remember:

- Options are always expected to have a value, including boolean options. For example, `--compress true` or `--compress=false`.
- Bundling multiple short options into one string such as `-abc` is not supported.
- Long option names start with `--`; short options use a single character after `-`.
- Arguments are tokens not recognized as options and are indexed in order of appearance.

### Quoting and escaping

Input is split into words by whitespace. If a value contains spaces, wrap the entire value in single or double quotes:

```text
message send --text="Hello Spring Shell"
message send --text='Hello Spring Shell'
file inspect "monthly report.csv"
```

Either quote type allows the other quote type to appear inside the value:

```text
message send --text="I'm ready"
message send --text='He said "Hello"'
```

If you need to include the same quote character used to enclose the value, escape it with a backslash:

```text
message send --text="He said \"Hello\""
message send --text='I\'m ready'
```

Spring Shell only strips quotes when the entire value is enclosed by that pair of quotes. Quotes appearing mid-token are preserved verbatim. Escape sequences are also only resolved inside quoted values. If an opening quote has no matching closing quote, the parser rejects the input and reports an error.

## CommandParser and ParsedInput

In Spring Shell 4.x, `CommandParser` resides in package:

```java
org.springframework.shell.core.command.CommandParser
```

This interface has one primary method:

```java
ParsedInput parse(String input);
```

The method takes a raw input string and returns `ParsedInput`. This result is a record consisting of four components:

| Component | Type | Meaning |
| --- | --- | --- |
| `commandName` | `String` | Recognized primary command name. |
| `subCommands` | `List<String>` | Subcommand levels in order. |
| `options` | `List<CommandOption>` | Recognized options and their corresponding values. |
| `arguments` | `List<CommandArgument>` | Arguments with their indices and values. |

`CommandOption` holds metadata and runtime values such as short name, long name, description, required status, default value, user-supplied value, and data type. `CommandArgument` holds the index and value of an argument.

Example creating a parsed result with the builder:

```java
import org.springframework.shell.core.command.CommandArgument;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.ParsedInput;

ParsedInput parsed = ParsedInput.builder()
    .commandName("report")
    .addSubCommand("export")
    .addOption(CommandOption.with()
        .longName("format")
        .value("csv")
        .type(String.class)
        .build())
    .addArgument(CommandArgument.with()
        .index(0)
        .value("monthly.csv")
        .type(String.class)
        .build())
    .build();
```

This code snippet illustrates the structure a parser must return. When building a custom parser, ensure command names, subcommands, options, and arguments match the definitions registered in `CommandRegistry`.

## DefaultCommandParser

`DefaultCommandParser` is the built-in implementation of `CommandParser`. Its constructor accepts `CommandRegistry`:

```java
CommandParser parser = new DefaultCommandParser(commandRegistry);
ParsedInput parsed = parser.parse("report export --format=csv monthly.csv");
```

The default parser uses the registry to understand command metadata and registered options. It also handles token splitting, quotes, and escapes according to Spring Shell syntax.

In most applications, the default parser meets all needs. Replace it only when the application truly requires custom syntax, such as supporting `:` as an option separator or conforming to an internal tool's input convention.

## Customizing by wrapping DefaultCommandParser

A safe extension pattern is to normalize the custom syntax portion and then delegate the normalized input to `DefaultCommandParser`. This preserves default rules for subcommands, options, arguments, quotes, and escaping.

For example, suppose an application wants to accept:

```text
deploy --region:ap-southeast-1
deploy --message:"Deploy to staging"
```

where `:` after a long option name means the same as `=`. You can normalize the separator before calling the default parser:

```java
import java.util.regex.Pattern;

import org.springframework.shell.core.command.CommandParser;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.shell.core.command.DefaultCommandParser;
import org.springframework.shell.core.command.ParsedInput;
import org.springframework.stereotype.Component;

@Component
class ColonOptionCommandParser implements CommandParser {

    private static final Pattern LONG_OPTION_COLON = Pattern.compile(
        "(?<!\\S)(--[A-Za-z][A-Za-z0-9-]*):(?=\\S)");

    private final CommandParser delegate;

    ColonOptionCommandParser(CommandRegistry commandRegistry) {
        this.delegate = new DefaultCommandParser(commandRegistry);
    }

    @Override
    public ParsedInput parse(String input) {
        String normalized = LONG_OPTION_COLON
            .matcher(input)
            .replaceAll("$1=");
        return delegate.parse(normalized);
    }
}
```

The pattern only matches `:` immediately after a long option name at the start of a token when a value follows. It does not replace `:` characters inside values. After normalization, the default parser handles the rest.

With this implementation, the following commands are normalized as:

| User input | Input forwarded to default parser |
| --- | --- |
| `deploy --region:prod` | `deploy --region=prod` |
| `deploy --message:"Hello world"` | `deploy --message="Hello world"` |
| `deploy --path:reports:daily.csv` | `deploy --path=reports:daily.csv` |

This example intentionally supports only long options and disallows spaces between `:` and the value. If a broader grammar is needed, define explicit tokenization and escaping rules instead of arbitrarily expanding regular expressions.

### Registering a custom parser

Spring Shell uses the `CommandParser` provided as a bean in the application context. In a Spring Boot application, auto-configuration declares the default parser bean with `@ConditionalOnMissingBean`. When an application-defined `CommandParser` bean is present, auto-configuration yields to the custom implementation.

You can declare the parser with `@Component` as shown above or with `@Bean` in a configuration class:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.CommandParser;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.shell.core.command.DefaultCommandParser;

@Configuration
class ShellParserConfiguration {

    @Bean
    CommandParser commandParser(CommandRegistry commandRegistry) {
        DefaultCommandParser delegate =
            new DefaultCommandParser(commandRegistry);

        return input -> delegate.parse(
            input.replaceAll("(?<!\\S)(--[A-Za-z][A-Za-z0-9-]*):(?=\\S)", "$1="));
    }
}
```

Choose only one way to register the custom parser. Do not register multiple beans of type `CommandParser` simultaneously, because the runner needs a single unambiguous parser to analyze input.

In a plain Spring Framework application, make sure the configuration creating `CommandRegistry`, the parser, and `ShellRunner` all belong to the application context. Spring Shell documentation instructs registering the custom parser as a bean; if the application configures runners manually, pass that parser into the created runner.

### Distinguishing the parser API between Spring Shell 3.x and 4.x

The `CommandParser` in this article is the Spring Shell 4.x API, residing in package `org.springframework.shell.core.command` and returning `ParsedInput`. Spring Shell 3.x also has an interface named `CommandParser` in package `org.springframework.shell.command`, but that API serves `CommandRegistration` and the 3.x AST parser model. The two interfaces share the same name yet differ in package, data types, and command model; always use the API matching your project's dependency version.

## Implementing CommandParser from scratch

If the grammar differs substantially, you can implement `CommandParser` directly without using `DefaultCommandParser`. The implementation is responsible for:

1. Splitting input into tokens without losing content inside quoted values.
2. Recognizing the primary command and subcommand levels.
3. Recognizing long options, short options, and their corresponding values.
4. Identifying arguments in order and assigning indices starting from `0`.
5. Matching option names against command metadata in the registry.
6. Returning `ParsedInput` populated with all required components.
7. Detecting invalid input, such as an option missing a value or unbalanced quotes.

A custom parser can construct results using `ParsedInput.builder()`, `CommandOption.with()`, and `CommandArgument.with()`. The earlier example illustrates creating each component. When a parser builds `CommandOption` manually, keep `longName`, `shortName`, `type`, `required`, `defaultValue`, and `value` aligned with the command definition; if metadata is missing or incorrect, downstream binding and execution may malfunction.

Do not place business logic inside the parser. The parser should not query databases, check user permissions, or perform deployment actions. Those belong in the command handler or service. The parser only determines what an input string means according to CLI grammar.

## Parsing, type conversion, and validation are separate steps

These three steps are related but carry distinct responsibilities:

| Step | Question to answer | Example |
| --- | --- | --- |
| Parsing | Which token is the command, option, or argument? | `--limit=20` is option `limit` with value `20`. |
| Binding and conversion | Which Java parameter receives the parsed value and with what type? | String `20` is converted to `Integer`. |
| Validation | Does the value satisfy parameter constraints? | `@Min(1)` rejects the value `0`. |

Spring Shell integrates Bean Validation to check constraints on command parameters before executing the method. Therefore, do not write parser logic to enforce rules like password length or page limits. If the parser tries to handle those checks, it becomes tightly coupled to individual commands and hard to reuse.

## Testing a custom parser

Because a parser handles syntax, test it directly against representative input strings. For a parser wrapping `DefaultCommandParser`, test both the extended syntax and the default syntax forms that must continue to work:

| Test group | Example input | Expected result |
| --- | --- | --- |
| Custom `:` separator | `deploy --region:prod` | Option `region` has value `prod`. |
| Value with spaces | `deploy --message:"Hello world"` | Value is preserved as one token `Hello world`. |
| `:` inside value | `deploy --path:reports:daily.csv` | Value is `reports:daily.csv`. |
| Default syntax | `deploy --region=prod` | Still parses as before. |
| Space-separated option value | `deploy --region prod` | Still parses as before. |
| Short option | `deploy -r prod` | Still recognizes short option if declared by the command. |
| Positional argument | `report export monthly.csv` | Argument has index `0`. |
| Unbalanced quote | `deploy --message="hello` | Parser rejects input with a syntax error. |
| Non-existent option | `deploy --unknown=value` | Must not silently turn into an argument; handled per command definition and reported as an error. |

Beyond parser unit tests, write integration tests with `ShellTestClient` or the real runner to verify Spring injects the parser properly and commands receive expected values. Run tests against both interactive input and non-interactive or script input if the application supports those modes.

## Common pitfalls when customizing the parser

| Symptom | Cause | Fix |
| --- | --- | --- |
| Custom parser is not used | Parser bean is missing from context or multiple beans of the same type exist. | Check bean configuration and ensure only one parser is used by the runner. |
| Command is not found | Parser returns incorrect `commandName` or `subCommands`. | Compare input structure against registered command names. |
| Option does not reach handler | Parser produces wrong option name, short name, or value. | Compare `CommandOption` against command metadata in the registry. |
| Value with spaces gets split | Custom parser fails to keep quoted token groups intact. | Preserve quoting/escaping or delegate tokenization to `DefaultCommandParser`. |
| Unclosed quote causes misbehavior | Parser fails to detect incomplete input. | Report a clear syntax error instead of returning a guessed parse result. |
| Boolean option fails to work | Parser assumes booleans are valueless flags, contradicting default syntax. | Follow the application's boolean value rules or clearly define and test custom syntax. |
| New syntax breaks legacy scripts | Parser replaces the entire default grammar. | Wrap the default parser when only a minor extension is needed; run script regression tests. |
| Business validation appears in parser | Mixing parsing with business logic. | Move constraints to Bean Validation or command services. |

## When should you customize?

Use `DefaultCommandParser` if default syntax meets your requirements. Implement a custom parser only when there is a specific reason, such as:

- Maintaining compatibility with an existing CLI syntax in your organization.
- Supporting a custom option separator for an internal tool.
- Requiring special tokenization rules not supported by the default parser.
- Embedding a small DSL or domain-specific syntax into the command line.

If you only need to rename commands, add aliases, or add options or arguments, declare them in command metadata. There is no need to replace the parser for capabilities already supported by the command model.

## Summary

In Spring Shell 4.x, `CommandParser` is the official extension point for command-line syntax. `DefaultCommandParser` already handles multi-level commands, long/short options, arguments, token ordering, quoting, and escaping. When only a small tweak is needed, normalize the custom input portion and delegate to the default parser. When writing one from scratch, return a `ParsedInput` consistent with `CommandRegistry` metadata and keep parsing separate from binding, validation, and business logic.

## References

- [Spring Shell 4.0.3 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): default syntax, quoting, escaping, and `CommandParser` customization.
- [Spring Shell 4.x API — CommandParser](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html): interface and `parse(String)` method.
- [Spring Shell 4.x API — DefaultCommandParser](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/DefaultCommandParser.html): default parser and constructor taking `CommandRegistry`.
- [Spring Shell 4.x API — ParsedInput](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ParsedInput.html): parsed result structure.
- [Spring Shell 4.x API — CommandOption](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html): option metadata and runtime values.
- [Spring Shell 4.x API — ShellRunnerAutoConfiguration](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/ShellRunnerAutoConfiguration.html): default parser bean created when no other `CommandParser` is present.
- [Spring Shell 4.0.3 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html): parameter validation prior to command execution.
