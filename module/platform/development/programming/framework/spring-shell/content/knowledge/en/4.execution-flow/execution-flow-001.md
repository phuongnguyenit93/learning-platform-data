# From User Input Line to Parser Tokens

A command line starts as a line of characters entered by a user in the terminal or read from a script. Spring Shell must understand that line structurally: the command name, subcommands, named options, and positional arguments. This process is called parsing. The parsing result is passed to the execution layer to locate the matching command and supply input values to it.

In Spring Shell, the parser is the boundary between raw user-entered text and data structures that the application can process. Understanding this boundary helps design clear CLI syntax, handle spaces and quotes properly, and diagnose why a command does not receive the expected values.

## 1. Position of the Parser in the Input Flow

Spring Shell separates receiving a command line from analyzing the command line. The input component knows how to obtain a line from a terminal or file; the parser understands the syntactic meaning of that line.

~~~text
User enters a command or a script provides a line
                 |
                 v
      Terminal / InputProvider
                 |
                 v
       InteractiveShellRunner
                 |
                 v
       CommandParser.parse(line)
                 |
                 v
         DefaultCommandParser
                 |
                 v
             ParsedInput
                 |
                 v
Execution layer looks up command and processes parameters
~~~

Key components:

| Component | Role in the flow |
|---|---|
| Terminal and JLine | Captures keystrokes, displays the prompt, supports line editing, history, and command completion when the application runs interactively |
| InputProvider | Provides a line of input through the readInput() method |
| InteractiveShellRunner | Orchestrates the interactive loop; connects the input provider, parser, and command registry |
| CommandParser | API that receives a raw input string and parses it into a ParsedInput structure |
| DefaultCommandParser | The default parser in Spring Shell 4.x; uses CommandRegistry to recognize registered commands and subcommands |
| ParsedInput | Structured result containing the command name, subcommands, options, and arguments |

InputProvider is an abstraction. With a JLine terminal, JLineInputProvider retrieves the line confirmed by the user from LineReader. ConsoleInputProvider reads from the Java Console, while FileInputProvider provides input from a file. These providers share the same contract: return a command line or null when input is exhausted. Because of this, commands can be fed into the shell via keyboard or script without rewriting the parser.

InteractiveShellRunner is constructed with three dependencies: InputProvider, CommandParser, and CommandRegistry. In a Spring Boot application, auto-configuration usually creates the runner and required beans; typical applications do not need to instantiate the runner manually.

## 2. Two Parsers with Different Roles When Using JLine

When JLine integration is enabled, you may encounter the term “parser” at two different layers:

- The JLine parser works on the buffer currently being edited by the user. It supports recognizing quoted regions, quote state, and the information needed to complete commands or insert candidates with valid syntax. Spring Shell includes ExtendedDefaultParser, which is based on JLine DefaultParser and produces a CompletingParsedLine.
- Spring Shell's CommandParser receives the entire command line after the user presses Enter and produces a ParsedInput. This is the command-syntax parser processed in the execution step.

These two layers cooperate but do not replace each other. The JLine parser enhances the input and completion experience; CommandParser turns the received command line into a command name, subcommands, options, and arguments. When running from a file, the input provider may bypass the JLine interface, yet the command line is still parsed by CommandParser.

## 3. CommandParser and DefaultCommandParser

Spring Shell 4.x defines the CommandParser contract in the org.springframework.shell.core.command package. Its core API is very concise:

~~~java
public interface CommandParser {
    ParsedInput parse(String input);
}
~~~

The parse method receives a raw string and returns a ParsedInput. The default implementation is DefaultCommandParser. It is constructed with a CommandRegistry to identify the command names and subcommand sequences that can be recognized in the application:

~~~java
import org.springframework.shell.core.command.CommandParser;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.shell.core.command.DefaultCommandParser;
import org.springframework.shell.core.command.ParsedInput;

class ParserDemo {
    ParsedInput parseLine(CommandRegistry commandRegistry, String inputLine) {
        CommandParser parser = new DefaultCommandParser(commandRegistry);
        return parser.parse(inputLine);
    }
}
~~~

In real applications, the parser is typically configured as a bean for the runner to use. The snippet above illustrates the API contract and how to invoke the parser directly, which is useful when inspecting or understanding parsing results.

ParsedInput is a record containing four parts:

| Field | Data type | Meaning |
|---|---|---|
| commandName | String | Root command name |
| subCommands | List<String> | Subcommand components in order |
| options | List<CommandOption> | Recognized options along with their values and metadata |
| arguments | List<CommandArgument> | Positional arguments, indexed starting from 0 |

CommandOption describes an option and its runtime value, including short name, long name, description, required flag, default value, received value, and data type. CommandArgument represents a runtime argument with an index and value. As a result, downstream layers do not need to re-parse the original text string.

## 4. Word Splitting and Preserving Values Containing Spaces

According to Spring Shell 4.x syntax, whitespace separates words in a command line. If an argument or option value contains spaces, the entire value must be enclosed in single or double quotes.

Example:

~~~text
report -- "Quarterly sales"
report --message='Quarterly sales'
report --message="Quarterly sales"
~~~

In all three cases, the forwarded value does not contain the outer enclosing quotes:

~~~text
Quarterly sales
~~~

The two quote types can be nested. When double quotes are used on the outside, inner single quotes are treated as ordinary characters; when single quotes are used on the outside, inner double quotes are also preserved:

~~~text
report --message="I'm ready"
report --message='He said "Run the report"'
~~~

If you need to include the same quote character as the outer enclosing quote inside a value, use a backslash to escape it. A literal backslash inside a quoted value must also be escaped:

~~~text
report --message="He said \"Run it!\""
report --message='It\'s ready'
report --path="C:\\reports\\Q4"
~~~

Corresponding results:

| Input | Value retained by the parser |
|---|---|
| --message="He said \"Run it!\"" | He said "Run it!" |
| --message='It\'s ready' | It's ready |
| --path="C:\\reports\\Q4" | C:\reports\Q4 |

Several rules to remember:

- Quotes are stripped only when the entire value is enclosed by a matching pair of quotes.
- Quotes in the middle of a value are not automatically removed. For example, value1"inside"value2 keeps the inner quotes intact.
- Escape sequences are only processed inside quoted values.
- A line with an opening quote but no closing quote is rejected with a parsing error.

These rules apply to Spring Shell syntax. You should not assume that Bash or PowerShell expansion mechanisms such as environment variables, globs, command substitution, or pipes will automatically work in the Spring Shell command line.

## 5. Recognizing Commands, Subcommands, Options, and Arguments

After determining word boundaries, DefaultCommandParser classifies them according to the command syntax. General structure:

~~~text
CommandSyntax ::= CommandName [SubCommandName]* [Option | Argument]*
CommandName ::= String
SubCommandName ::= String
Option ::= ShortOption | LongOption
ShortOption ::= '-' Char ['=' | ' ']? String
LongOption ::= '--' String ['=' | ' ']? String
Argument ::= String
~~~

The command and subcommands appear at the beginning of the line. Subsequent tokens can be options or arguments; options and arguments may be interleaved. Arguments are indexed starting at 0 in the order the arguments appear, excluding options.

Example:

~~~text
catalog product find --tag="release candidate" page-42 --limit=10
~~~

If CommandRegistry contains the command catalog and the subcommand sequence product find, the result has the following conceptual structure:

~~~yaml
commandName: catalog
subCommands:
  - product
  - find
options:
  - name: tag
    value: release candidate
  - name: limit
    value: "10"
arguments:
  - index: 0
    value: page-42
~~~

This is a representation for reading the result, not a YAML format returned by the parser. The actual API returns a ParsedInput with a list of CommandOption and CommandArgument instances.

### 5.1. Short and Long Options

Long-name options begin with two dashes; short options begin with a single dash and one character:

~~~text
report --format=csv
report --format csv
report -f=csv
report -f csv
~~~

All of these forms express the same meaning when the option is registered with the long name format and short name f. Options can be placed before or after arguments:

~~~text
report "Quarterly sales" --format=csv
report --format=csv "Quarterly sales"
~~~

Grouping multiple short options into a single token such as -abc is not supported. Write each option explicitly, for example -a -b -c.

To avoid ambiguity, the documented syntax requires options to have an accompanying value, including boolean options. Explicit syntax such as --verbose=true helps the parser distinguish an option value from a positional argument.

### 5.2. The -- Separator for Arguments

When a command declares no options, or has subcommands without using options, you need to use the -- separator before arguments so the parser does not mistake them for subcommand names:

~~~text
search -- report-final
catalog product -- report-final
~~~

The -- marker indicates that the following words are arguments. This syntax is also useful when an argument starts with a dash:

~~~text
search -- --archived
~~~

If a command has multiple arguments, their order determines their index. Example:

~~~text
copy source.txt backup/source.txt --overwrite=true
~~~

The two arguments have index 0 and 1; overwrite is a named option.

### 5.3. Multiple Arguments with @Arguments

When a command needs to receive a list of values instead of a single argument, you can use the @Arguments annotation on an array or collection parameter. By default, this parameter collects all remaining arguments. The arity attribute limits the number of arguments collected when a command has multiple parameter groups:

~~~java
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class GreetingCommands {

    @Command(name = "greet")
    void greet(@Arguments String[] names) {
        System.out.println(String.join(", ", names));
    }
}
~~~

With the command greet -- Lan Minh An, the parser creates the arguments in order; the binding step places them into the names array. If an element contains spaces, that element must still be enclosed in quotes, for example greet -- "Lan Minh" An. Quotes keep one value as a single argument; @Arguments gathers multiple arguments into one collection. These are two distinct mechanisms.

## 6. End-to-End Example: From Input Line to ParsedInput

Suppose the application declares a command as follows:

~~~java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(name = "report", description = "Generate a report")
    String generate(
            @Argument(index = 0, description = "Report name") String title,
            @Option(longName = "format", defaultValue = "txt") String format,
            @Option(longName = "output") String output) {
        return "Report generated: " + title;
    }
}
~~~

The user enters:

~~~text
report "Quarterly sales" --format=csv --output="reports/Q4 report.csv"
~~~

We can trace the process as follows:

1. JLine captures the keystrokes, updates the buffer, and displays the command line. When the user presses Enter, JLineInputProvider returns the entered line.
2. InputProvider passes that line to the shell runner loop.
3. CommandParser receives the raw string and DefaultCommandParser parses the syntax.
4. The parser recognizes report as commandName. There are no subcommands.
5. The parser recognizes format and output as two options. Their values are csv and reports/Q4 report.csv, respectively.
6. The parser recognizes Quarterly sales as an argument with index 0.
7. The parser returns ParsedInput. The execution layer uses this structure together with command metadata to continue processing the invocation.

The resulting ParsedInput can be summarized as:

~~~text
commandName = "report"
subCommands = []
options = [
  CommandOption(longName="format", value="csv", type=String),
  CommandOption(longName="output", value="reports/Q4 report.csv", type=String)
]
arguments = [
  CommandArgument(index=0, value="Quarterly sales")
]
~~~

The parser has finished understanding the syntactic structure. Assigning the argument to the title parameter, assigning options to format and output, applying default values, converting types, checking required options, and validation belong to subsequent parameter-processing steps. Word splitting should not be confused with business-data validation.

## 7. When Should You Customize CommandParser?

DefaultCommandParser satisfies common option and argument syntax. Spring Shell 4.x allows changing the rules by implementing CommandParser and registering the appropriate implementation in the Spring application context. The framework will use the configured parser for command parsing.

Customization is only necessary when the product genuinely has its own command language, for example:

- You want to use different delimiters or quoting rules from the default syntax.
- You need to represent a specialized command structure that the current command/subcommand/option syntax cannot express.
- You must maintain compatibility with the syntax of a legacy CLI tool.

Before writing a custom parser, check whether the requirement can be expressed using commands, subcommands, @Argument, @Option, or @Arguments. A custom parser is an infrastructure component: a bug here can affect every command in the application. You should write tests for quotes, escapes, options, arguments, subcommands, and invalid input.

## 8. Common Errors When Parsing Command Lines

| Symptom | Cause | How to fix |
|---|---|---|
| Value is split into multiple arguments | The value contains spaces but is not enclosed in quotes | Wrap the entire value in single or double quotes |
| Parser reports an error even though the command exists | A quote was opened but not closed | Check matching quote pairs and escape characters |
| Option does not receive the expected value | Wrong option name or missing value after the option | Verify registered short/long names and pass the value explicitly |
| A combined short-option string does not work | Options are combined like -abc | Split into -a -b -c |
| Argument is interpreted as a subcommand | Command declares no options or subcommand syntax is ambiguous | Use -- before the argument list |
| Quotes appear unexpectedly inside the value | Quotes are in the middle of a token instead of wrapping the entire value | Place quotes around the entire value |
| Escape sequence has no effect | Escape sequence is outside a quoted region | Enclose the value in quotes and escape the proper character |

When investigating an issue, record the exact input line submitted by the user, then inspect in order: quotes and escapes, command/subcommand boundaries, option syntax, argument positions, and finally command metadata. This approach helps determine whether the issue lies in syntax parsing or in parameter binding.

## 9. Hands-On Exercise

Suppose the application has a deploy command, a staging subcommand, and region and tag options. Analyze the following line:

~~~text
deploy staging --region=ap-southeast-1 "release candidate" --tag="build 42"
~~~

Determine for yourself:

1. What is commandName?
2. What values does subCommands contain?
3. How many options are there, and what is the value of each option?
4. How many arguments are there? What are the index and value of each argument?
5. Why is release candidate only a single argument?

Expected result:

~~~text
commandName = "deploy"
subCommands = ["staging"]
options = [
  ("region", "ap-southeast-1"),
  ("tag", "build 42")
]
arguments = [
  (index=0, value="release candidate")
]
~~~

Bonus exercise: try report --message=value1"inside"value2 and observe that quotes in the middle of a token are preserved. Then try report --message="release candidate without a closing quote to observe the parsing error.

## 10. References

- [Spring Shell – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell API – CommandParser](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html)
- [Spring Shell API – DefaultCommandParser](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/DefaultCommandParser.html)
- [Spring Shell API – ParsedInput](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ParsedInput.html)
- [Spring Shell API – InputProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InputProvider.html)
- [Spring Shell API – JLineInputProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/JLineInputProvider.html)
- [Spring Shell API – ExtendedDefaultParser](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/ExtendedDefaultParser.html)
