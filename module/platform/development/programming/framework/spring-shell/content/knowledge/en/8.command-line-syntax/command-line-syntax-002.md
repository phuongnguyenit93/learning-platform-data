# Whitespace, Quotes, and Multi-Word Values

In Spring Shell, whitespace separates command-line tokens. Therefore, if a user's name, a message, or a path contains spaces, you need to indicate which parts belong to the same value. Single quotes (`'`) and double quotes (`"`) keep multiple words together as a single token; the backslash (`\`) lets you include a matching quote or a backslash character inside the value.

Understanding these rules helps avoid errors when entering full names, message strings, file paths, expressions, or data containing quotes. This lesson uses the default Spring Shell 4.x parser and illustrates how the rules apply to both positional arguments and named options.

## 1. Whitespace separates tokens

Spring Shell reads a command line and splits the input into words based on whitespace. For example:

```text
greet Nguyen An
```

The parser sees two tokens `Nguyen` and `An` after the command name. If the command only accepts one argument for the user's name, the data has been split into two parts.

When you want `Nguyen An` treated as a single value, wrap the entire value in a pair of quotes:

```text
greet "Nguyen An"
```

Now, the parser keeps `Nguyen An` as one token. The quotes only mark the value boundaries and are stripped during parsing; the command method receives the string `Nguyen An`.

The same rule applies to many types of data:

| Value to pass | How to write in a command |
|---|---|
| Full name | `greet "Nguyen Minh An"` |
| Project name | `project create "Learning Platform"` |
| Message | `notify --message "Build completed successfully"` |
| Path with spaces | `file show "C:/Work Reports/May report.csv"` |
| Search query | `search --query "spring shell command parser"` |

You do not need to quote a value that is a single token and contains no special characters needing protection. Use quotes when you need to preserve whitespace or characters with syntactic meaning.

## 2. Single quotes and double quotes

Spring Shell supports both quote styles:

- Single quotes: `'...'`
- Double quotes: `"..."`

Both styles behave equivalently when enclosing an entire value. The opening and closing quotes do not appear in the string received by the command.

Example with an argument:

```text
greet 'Nguyen Minh An'
greet "Nguyen Minh An"
```

Both forms pass a single value `Nguyen Minh An`.

Example with an option:

```text
notify --message='Hello World'
notify --message="Hello World"
notify --message 'Hello World'
notify --message "Hello World"
```

All of the above specify the `message` option with the value `Hello World`. Spring Shell supports both `--key=value` and `--key value`; quotes help the parser keep the part containing spaces as a single value.

### Declaring a command that accepts multi-word values

Example of a command that accepts a user's name as a positional argument and a greeting message as an option:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class GreetingCommands {

    @Command(name = "greet", description = "Greet a user")
    public String greet(
            @Argument(index = 0, description = "Full name") String name,
            @Option(longName = "message", description = "Additional message") String message) {
        return "Hello " + name + ". " + message;
    }
}
```

The command can be invoked as follows:

```text
greet "Nguyen Minh An" --message "Welcome to Spring Shell"
greet 'Nguyen Minh An' --message='Welcome to Spring Shell'
```

`@Argument(index = 0)` receives the first positional token after the command path. `@Option(longName = "message")` receives the value named `message`. Quotes keep the entire name and message as single values, so the method receives the exact two strings as intended.

## 3. Choosing quote style to include inner quotes

One quote style can appear normally inside a value enclosed by the other quote style.

If a message contains a single quote, enclose it in double quotes:

```text
notify --message="I'm ready!"
```

Value received by the command:

```text
I'm ready!
```

If a message contains double quotes, enclose it in single quotes:

```text
notify --message='He said "Start the deployment!"'
```

Value received by the command:

```text
He said "Start the deployment!"
```

This is usually the most readable approach because inner quotes do not need escaping. Choose the outer quote style so that the character occurring more frequently in the content can stay as-is.

## 4. Escaping quotes of the same type with `\`

If a value needs to contain the same type of quote used to enclose it, place a backslash (`\`) before that quote.

Example enclosing with double quotes and needing inner double quotes:

```text
notify --message="He said \"Deploy now!\""
```

Value received by the command:

```text
He said "Deploy now!"
```

Example enclosing with single quotes and needing an inner single quote:

```text
notify --message='It\'s ready for review'
```

Value received by the command:

```text
It's ready for review
```

Only escape quotes that match the enclosing quote style. If the value is enclosed in double quotes, inner single quotes can be left unescaped; if enclosed in single quotes, inner double quotes can be left unescaped.

## 5. Preserving backslashes inside a value

Inside a quoted value, the backslash acts as an escape character. If you want to pass a literal `\` character to the command, write two consecutive backslashes (`\\`).

Example with a Windows path:

```text
file show --path="C:\\Work\\Reports\\May.csv"
```

The command receives the value:

```text
C:\Work\Reports\May.csv
```

This is especially important for Windows paths, regular expressions, or data with many backslashes. If you need to pass a literal `\` inside a quoted value, escape it as `\\`.

## 6. Quotes must enclose the entire value

Spring Shell only strips quotes when the entire value is enclosed by a matching pair of quotes. Quotes appearing in the middle of a value are not automatically treated as delimiters to join parts together.

For example:

```text
echo value1"inside"value2
```

The quoted portion in the middle is kept verbatim as part of the content:

```text
value1"inside"value2
```

The parser does not turn that string into `value1insidevalue2`. If the goal is a single value containing spaces, put quotes at the start and end of the entire value:

```text
echo "value1 inside value2"
```

This rule helps the parser clearly identify value boundaries. Do not place quotes arbitrarily inside a token and expect them to be concatenated.

## 7. Unbalanced quotes cause errors

Every opening quote needs a closing quote of the same type. The following example is invalid:

```text
notify --message="Deployment completed
```

The value lacks a closing double quote, so the parser rejects the input. When encountering this error:

1. Check whether the opening and closing quotes are the same type.
2. Check whether inner quotes of the same type as the outer quote have been escaped.
3. Check whether a trailing `\` at the end of the value accidentally escaped the closing quote.
4. Try re-entering a complete line before running the command.

In the interactive shell, parse errors are reported to the user so the command line can be fixed. In scripts, a line with unbalanced quotes must also be fixed in the file before re-running.

## 8. Escapes are only processed inside quoted values

Spring Shell processes escape sequences within the context of quoted values. Do not assume that a `\` outside a pair of quotes will be interpreted the same way as inside.

Recommended example:

```text
echo "Line with a \"quoted phrase\""
```

When you need a string containing multiple quotes or backslashes, wrap the entire value first and then escape the characters inside. This approach is easier to read and reduces confusion when the parser processes tokens.

## 9. Multi-word values with `@Arguments`

If a command needs to collect multiple remaining tokens rather than one fixed argument, Spring Shell provides `@Arguments` for array or collection parameters. Each quoted phrase still counts as one token when placed into the collection.

```java
import java.util.Arrays;
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class LabelCommands {

    @Command(name = "labels", description = "Display labels")
    public String labels(@Arguments String[] labels) {
        return Arrays.toString(labels);
    }
}
```

Invoke the command:

```text
labels urgent "needs review" "customer request"
```

The received array has three elements:

```text
["urgent", "needs review", "customer request"]
```

By default, `@Arguments` collects remaining arguments. The `arity` attribute can limit how many tokens are collected into that parameter. If you need to pass a multi-word phrase as a single element, quote that phrase; the parser will keep it as one token before binding it to the array or collection.

## 10. Distinguishing the Spring Shell parser from the OS shell

When typing commands at the Spring Shell prompt, Spring Shell's own parser processes quotes and escapes. However, when starting the application from Bash, PowerShell, or Command Prompt, the operating system shell may process quotes before the JVM receives the arguments.

Therefore, there can be two parsing layers:

```text
Command entered by user
        |
        v
Operating system shell (if launched from an external terminal)
        |
        v
Arguments received by the JVM
        |
        v
Spring Shell parser
        |
        v
Values bound to command parameters
```

An escape example that works at the Spring Shell prompt cannot always be copied verbatim into a `java -jar ...` command in PowerShell or Bash. When running from external scripts, check the quoting rules of the operating system shell in use and verify the actual values received by the command.

To debug, you can write a temporary command that prints each value and string length, or logs every element of `@Arguments`. Do not look only at how the command line was typed; inspect the data after the parser and parameter binding have processed it.

## 11. Troubleshooting workflow when passing multi-word values

When a command receives incorrect content, check in order:

1. **Identify the parameter:** is the data binding to `@Argument`, `@Option`, or `@Arguments`?
2. **Count tokens:** did whitespace cause one value to be split into multiple tokens?
3. **Check quotes:** do the quotes enclose the entire value?
4. **Check escapes:** are matching quotes and `\` characters properly escaped?
5. **Check the terminal layer:** was the command entered inside Spring Shell or passed through Bash/PowerShell?
6. **Check received values:** log or print the data after binding to confirm the parser produced the expected string.

Common errors table:

| Symptom | Cause | Fix |
|---|---|---|
| User name is split into multiple parts | Value with spaces was not quoted | Use `"Nguyen Minh An"` or `'Nguyen Minh An'` |
| Option only receives the first word | Option value contains spaces but is unquoted | Use `--message "Hello World"` |
| Quotes appear in the resulting string | Quotes do not enclose the entire value or appear mid-string | Place a pair of quotes around the entire value |
| Parser reports an unclosed quote | Missing closing quote or closing quote accidentally escaped | Balance quotes and check `\` |
| Double quotes inside text are lost or cause errors | Used the same quote style without escaping | Use the opposite quote style or `\"` |
| Windows path loses `\` characters | Backslashes were not escaped in a quoted value | Use `\\` for each `\` to preserve |
| Different results between prompt and PowerShell | Two parsers handle quotes at two different layers | Check the OS terminal's quoting rules |

## 12. Hands-on exercise

Build a `message send` command that accepts a recipient name and message content. The command should support multi-word names, content containing single or double quotes, and an attachment file path.

Perform the following steps:

1. Declare `recipient` using `@Argument(index = 0)`.
2. Declare `text` using `@Option(longName = "text")`.
3. Declare `attachment` using `@Option(longName = "attachment")`.
4. Invoke the command with name `"Nguyen Minh An"` and content `"I'll send the report today"`.
5. Invoke the command again with content containing the quote `He said "approved"`.
6. Pass a Windows path containing `\` and verify the received string preserves the path accurately.
7. Create a second command using `@Arguments String[]` to collect multiple labels; test one single-word label and two labels containing spaces.
8. Test a command line missing a closing quote, note the parser error, and fix it.
9. Run the same command in the Spring Shell prompt and from PowerShell/Bash; compare the received data.

**Expected deliverables:** command source code, the tested command lines, actual values received after binding, and a table describing the results of each quoting/escaping case.

## 13. Checklist before using multi-word values

- [ ] Identified whitespace as the token separator.
- [ ] Enclosed multi-word values in single or double quotes.
- [ ] Enclosed the entire value with quotes.
- [ ] Chose the appropriate quote style to preserve inner quotes.
- [ ] Escaped quotes of the same type as the outer quotes with `\`.
- [ ] Wrote backslashes to be preserved inside quoted values as `\\`.
- [ ] Left no unclosed opening quotes.
- [ ] Checked each token when using `@Arguments`.
- [ ] Accounted for differences between the Spring Shell parser and the OS shell.
- [ ] Verified actual values after the command receives its parameters.

## References

- [Spring Shell Reference Documentation — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell API — `@Argument`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html)
- [Spring Shell API — `@Arguments`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Arguments.html)
- [Spring Shell API — `@Option`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [Spring Shell API — `DefaultCommandParser`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/DefaultCommandParser.html)
- [Spring Shell 4.0.4 Release Notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4)
