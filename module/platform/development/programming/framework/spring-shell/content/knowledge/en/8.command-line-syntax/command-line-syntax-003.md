# Escaping Special Characters and Paths Containing Whitespace

Spring Shell parses the command line word by word. Whitespace acts as the separator between tokens, so a value containing spaces—such as a user's name or a file path—must be enclosed in quotes. Spring Shell supports both single quotes and double quotes; the surrounding quotes are stripped before the framework passes the data into the command.

When a value needs to contain the same quote character used to enclose it, place a backslash (**\**) before that quote. When you need to keep a literal backslash inside a quoted value, write two backslashes (**\\**). These rules are especially important for Windows paths, because Windows' directory separator is also the backslash.

This lesson uses Spring Shell 4.x syntax, with examples based on the current command API. Distinguish Spring Shell's parser from operating system shells such as PowerShell, Command Prompt, or Bash: each layer can have its own quoting and escaping rules.

## 1. Why enclose values in quotes?

Suppose a command receives a message:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class MessageCommands {

    @Command(name = "echo-message", description = "Display the message.")
    public String echoMessage(
            @Option(longName = "message", required = true) String message) {
        return message;
    }
}
~~~

When invoking a command, regular whitespace separates tokens. If you enter:

~~~text
echo-message --message=Hello Spring Shell
~~~

the parser may split the trailing portion into multiple tokens. The option value is no longer a single string **Hello Spring Shell**. Enclose the entire value in quotes to keep it as one unit:

~~~text
echo-message --message="Hello Spring Shell"
echo-message --message='Hello Spring Shell'
~~~

Both forms pass the string **Hello Spring Shell** to the **message** parameter. The outermost quotes are not part of the value the method receives.

## 2. Quoting rules in Spring Shell 4.x

Spring Shell 4 supports two types of quotes:

| Syntax | Value received by the command |
|---|---|
| **--message="Hello World"** | **Hello World** |
| **--message='Hello World'** | **Hello World** |
| **--message="I'm ready"** | **I'm ready** |
| **--message='He said "Hello"'** | **He said "Hello"** |

When one quote type encloses the entire value, the other quote type can appear inside without escaping. For example, use outer double quotes to preserve an apostrophe in English text, or use outer single quotes to preserve double quotes in the content.

~~~text
echo-message --message="I'm ready"
echo-message --message='He said "Hello"'
~~~

In both cases, the command receives the content inside the quotes, including the inner quote character.

### 2.1. Escaping quotes of the same type

If a value must contain the same type of quote that encloses it, add a backslash before the inner quote:

~~~text
echo-message --message="He said \"Hello\""
echo-message --message='It\'s ready'
~~~

The results are, respectively:

~~~text
He said "Hello"
It's ready
~~~

The backslash indicates that the following quote is part of the value's content, not the closing delimiter of the quoted section.

### 2.2. Preserving a backslash

Inside a quoted value, write two backslashes to represent one literal backslash:

~~~text
echo-message --message="C:\\temp\\new"
~~~

Value received by the command:

~~~text
C:\temp\new
~~~

This rule commonly appears when passing Windows paths or strings containing backslash characters. Escape every backslash you need to preserve.

### 2.3. Quotes must enclose the entire value

Spring Shell only strips quotes when the entire value is enclosed by a pair of quotes. Quotes placed in the middle of a value are kept as ordinary characters. For example:

~~~text
value1"inside"value2
~~~

This is a string with quotes in the middle; the quotes are not automatically removed as they are when enclosing the entire value. To avoid confusion when passing messages or paths, place the pair of quotes at the beginning and end of the whole value.

If you open a quote without closing it, the parser rejects the command line and reports an error. Check opening and closing quotes before investigating type conversion or file-handling errors.

### 2.4. Escapes are only processed inside quoted values

In 4.x syntax, escape sequences are resolved inside quoted values. Do not rely on escaping spaces without quotes, for example:

~~~text
echo-message This\ is\ one\ value
~~~

Some older Spring Shell 2.x documentation shows examples of escaping spaces this way. When writing commands for Spring Shell 4.x, wrap the entire value in quotes:

~~~text
echo-message "This is one value"
~~~

## 3. Passing options and arguments containing spaces

Spring Shell supports both long and short options. An option value can be placed after an equals sign or in the next token:

~~~text
--message="Hello World"
--message "Hello World"
-m="Hello World"
-m "Hello World"
~~~

All of the above represent the same value, provided the command declares the corresponding option. When spaces are present, wrap the value in quotes regardless of whether an equals sign or a space separates the option name and its value.

Arguments are positional values. For an argument containing spaces, enclose the entire argument in quotes:

~~~java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class GreetingCommands {

    @Command(name = "greet", description = "Greet a person.")
    public String greet(@Argument(index = 0) String name) {
        return "Hello " + name;
    }
}
~~~

Invoke the command:

~~~text
greet "Nguyen Van An"
greet 'Nguyen Van An'
~~~

The method receives one argument with the value **Nguyen Van An**. If you omit the quotes, the parser sees multiple tokens and may assign them as separate arguments or report extra arguments, depending on the command declaration.

If a command accepts multiple values via **@Arguments**, each value containing spaces still needs to be quoted individually:

~~~text
greet-many "Nguyen Van An" "Tran Thi Binh"
~~~

Each pair of quotes keeps one full name as a single element of the collection or array. Do not put the entire list inside one pair of quotes if the goal is to pass multiple distinct elements.

## 4. Windows paths containing spaces

Windows paths often have the form **C:\Users\User Name\Documents\Folder Name\file.csv**. There are two issues to handle:

1. Spaces in the user name or folder name cause the parser to split the path into multiple tokens.
2. Backslashes in the path must be escaped when inside a quoted value.

Suppose a command accepts a **path** option:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class FileCommands {

    @Command(name = "inspect-file", description = "Inspect input file.")
    public String inspectFile(
            @Option(longName = "path", required = true) String path) {

        Path file = Path.of(path);
        if (!Files.isRegularFile(file)) {
            return "File not found: " + file;
        }

        return "Valid file: " + file.toAbsolutePath();
    }
}
~~~

Invoke the command with a path:

~~~text
inspect-file --path="C:\\Users\\Linh\\My Documents\\Sales Report\\report.csv"
~~~

After Spring Shell processes quotes and escapes, the **path** parameter receives the path:

~~~text
C:\Users\Linh\My Documents\Sales Report\report.csv
~~~

You can use the space-separated option and value form:

~~~text
inspect-file --path "C:\\Users\\Linh\\My Documents\\Sales Report\\report.csv"
~~~

The key point is that the pair of quotes encloses the entire path, while each backslash to preserve is written as two backslashes in the Spring Shell command line.

### 4.1. Using forward slashes on Windows

Java on Windows accepts forward slashes as path separators in APIs such as **Path.of()**. Therefore, you can write the path as:

~~~text
inspect-file --path="C:/Users/Linh/My Documents/Sales Report/report.csv"
~~~

This approach avoids having to escape each backslash. However, make sure the component receiving the path actually uses Java path-handling APIs or accepts this separator format. If the application passes the raw string to an external program with its own rules, check that program's requirements.

## 5. POSIX paths containing spaces

On Linux and macOS, paths typically use forward slashes. Simply enclose the entire path in quotes:

~~~text
inspect-file --path="/home/linh/Project Files/Sales Report/report.csv"
inspect-file --path='/home/linh/Project Files/Sales Report/report.csv'
~~~

Value passed into Java:

~~~text
/home/linh/Project Files/Sales Report/report.csv
~~~

If the filename contains a single quote, you can use outer double quotes:

~~~text
inspect-file --path="/home/linh/linh's files/report.csv"
~~~

If the filename contains double quotes, use outer single quotes:

~~~text
inspect-file --path='/home/linh/He said "final"/report.csv'
~~~

If the value contains both kinds of quotes, choose one type as the outer quote and escape inner occurrences of that same type.

## 6. Special characters inside values

When passing a string containing quotes, backslashes, or spaces, apply the parser's rules accurately:

| Content to pass | How to write in Spring Shell 4.x |
|---|---|
| Value with spaces | **--message="Hello Spring Shell"** |
| String containing double quotes | **--message='He said "Hello"'** |
| String containing single quotes | **--message="It's ready"** |
| String containing both quote types | **--message="He said \"I'm ready\"."** |
| String containing backslashes | **--message="C:\\temp\\new"** |
| Filename with parentheses and spaces | **--path="C:\\Data\\Reports (final)\\report.csv"** |

Spring Shell is not Bash or PowerShell. Do not assume that environment variables, command substitution, pipelines, redirection, or OS shell wildcards are also performed by Spring Shell. Spring Shell's parser handles command and value syntax; if the command forwards the string to an operating system program, the invoked program or shell may introduce an additional interpretation layer.

For example, characters like **&**, **|**, **$**, **;**, **<**, **>**, **\***, or **?** may appear in filenames or content. When entering them directly at the Spring Shell prompt, ensure they are inside a quoted value if spaces are present. When launching the application from PowerShell, Command Prompt, or Bash, also check the external terminal's rules, because that terminal processes the command line before the JVM receives arguments.

Do not manually concatenate input strings into an operating system command and assume Spring Shell's quotes have protected the string at the next layer. If you need to invoke an external program, prefer an API that takes a separate argument list such as **ProcessBuilder(List<String>)** instead of assembling a command string and passing it through an OS shell.

## 7. Distinguishing the Spring Shell prompt, scripts, and the OS terminal

A command can pass through different layers:

~~~mermaid
flowchart TD
    A["User enters command"] --> B{"Where does the input come from?"}
    B --> C["Spring Shell prompt"]
    B --> D["Spring Shell script file"]
    B --> E["PowerShell / CMD / Bash"]
    C --> F["Spring Shell CommandParser"]
    D --> F
    E --> G["OS shell parser"]
    G --> H["JVM receives arguments"]
    F --> I["Parsed options and arguments"]
    H --> J["Application processes startup arguments"]
    I --> K["Command method"]
    J --> K
~~~

**At the Spring Shell prompt:** Spring Shell's parser processes quotes and escapes according to the framework version's rules. For example, Windows paths must be quoted and backslashes escaped as shown in the examples above.

**In a script file executed by Spring Shell:** each command line is processed by the shell according to the application's command syntax. Keep Spring Shell's quoting and escaping rules. If the script is generated from another language or automatically produced, make sure the file-generation layer does not strip backslashes before Spring Shell reads the file.

**When launching the application from an OS terminal:** PowerShell, Command Prompt, or Bash processes quotes, backslashes, and special characters before passing arguments to the Java process. Quotes may already have been stripped by the external terminal before Spring Shell receives the data. Write using the syntax of the terminal in use and verify the actual values the application receives; do not mechanically apply the Spring Shell prompt's backslash count to JVM launch commands.

If the application receives a command string and passes that string through **CommandParser.parse(String)**, Spring Shell's parser processes the string according to its rules at that point. Clearly identify whether the data is already a split JVM argument or a raw command line that needs parsing again.

## 8. Verifying syntax with an echo command

When unsure how a value is preserved by the parser, create a temporary test command or use a diagnostic command to print the received value:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class SyntaxCommands {

    @Command(name = "show-value", description = "Display value after parsing.")
    public String showValue(
            @Option(longName = "value", required = true) String value) {
        return "[" + value + "]";
    }
}
~~~

Test the inputs:

~~~text
show-value --value="Hello World"
show-value --value='He said "Hello"'
show-value --value="He said \"Hello\""
show-value --value="C:\\Users\\Linh\\My Documents\\report.csv"
~~~

Wrapping the output in square brackets makes leading/trailing spaces, quotes, and backslashes clearly visible. When testing paths, you can also print **Path.of(value).toAbsolutePath()** to check how Java interprets the path.

## 9. Common errors and solutions

| Symptom | Common cause | Resolution |
|---|---|---|
| Path is split into multiple parts | Contains spaces without enclosing the whole path in quotes | Use **--path="..."** or **--path "..."** |
| Windows path contains wrong backslashes | Backslashes were not escaped inside a quoted value | Write **\\** for each backslash you want to keep |
| Unexpected quotes appear in the result | Quotes appear mid-value instead of enclosing the entire value | Place quotes at the beginning and end of the entire value |
| Parser reports a quote error | Missing closing quote or improperly escaped inner quote | Check quote pairs and escape matching inner quotes |
| String loses backslashes | Escape sequences were processed inside a quoted value | Write **\\\\** to keep one literal backslash |
| Script behaves differently from prompt | Script generator or editor altered escape characters | Inspect raw script file contents before running |
| Running from PowerShell/CMD differs from Spring Shell prompt | External terminal processed the string before the JVM received arguments | Identify which layer is parsing and write syntax for that layer |
| Filename with special characters is misinterpreted by an external program | String was forwarded through another shell | Pass separated arguments via a process API; avoid concatenating a command string |

### Note about version 4.0.4

Spring Shell 4.0.4 includes a bug fix for handling escaped quotes in **DefaultCommandParser**. If the application uses an earlier 4.0.x version and encounters inconsistent behavior with escaped quotes, check the release notes and update to an appropriate patch release. After upgrading, re-test commands and scripts containing nested quotes.

## 10. Checklist before passing paths

- Does the path contain spaces? If so, enclose the entire value in quotes.
- Are you using a Windows path with backslashes? If so, escape each backslash inside the quoted value.
- Does the content contain quotes of the same type as the outer quotes? If so, add a backslash before those quotes.
- Are you using old syntax that escapes spaces without quotes? Switch to Spring Shell 4.x quoting rules.
- Is the command entered at the Spring Shell prompt, in a script, or from an OS terminal? Identify the exact parser layer.
- Does the command turn the string into an OS command? If so, control the external execution layer separately.
- Does the file actually exist and does the process have read permission? Even after proper parsing, still check the filesystem and access permissions.

## 11. References

- [Spring Shell 4.0.3 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) — option, argument, and parser syntax rules in Spring Shell 4.
- [Spring Shell 4.0.4 — Release Notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4) — bug fix for escaped quote handling in **DefaultCommandParser**.
- [Spring Shell 4.0.4 — CommandParser API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html) — contract for parsing an input string into **ParsedInput**.
- [Spring Shell 4.0-SNAPSHOT — Quoting and Escaping](https://docs.spring.io/spring-shell/reference/4.0-SNAPSHOT/commands/syntax.html) — detailed description of single quotes, double quotes, quote escaping, and backslashes. Cross-check against the release notes of the stable version in use before applying.
- [Spring Shell 2.1.0-M3 — Quotes Handling](https://docs.spring.io/spring-shell/docs/2.1.0-M3/site/reference/htmlsingle/) — historical documentation illustrating escaping in the 2.x line; do not use in place of 4.x rules.
