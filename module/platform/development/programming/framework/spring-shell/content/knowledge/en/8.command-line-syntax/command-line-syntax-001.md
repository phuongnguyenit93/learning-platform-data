# Distinguishing the Raw Command String from the OS Shell-Parsed Argument List

When a user enters a command in a terminal, the target program usually does not receive the literal character line that the user typed. The operating system shell parses the command line first, handles quotes, environment variables, and special characters, and splits it into arguments. Java then receives a `String[]` array in `main`. Therefore, **the raw string and the argument list are two different representations**.

This matters when building a CLI with Spring Shell. A line entered at the Spring Shell prompt is processed directly by the Spring Shell parser as command text. When running the application from Bash, PowerShell, or `cmd.exe`, the operating system shell's rules have already taken effect before Spring Shell receives the arguments. This article clarifies that boundary, how to inspect the actual data, and how to pass values containing spaces or special characters more safely.

## 1. Two representations to distinguish

Suppose the user types:

```bash
java -jar catalog-cli.jar search --query "spring shell guide"
```

This command can be viewed in two ways:

- **Raw command text:** the entire text entered by the user, including quotes, spaces, escape characters, and shell-specific syntax.
- **Argument vector (commonly called `argv`):** the list of strings the process receives after the shell and launcher process the command.

In the example above, double quotes are used to keep `spring shell guide` as a single argument. The quotes only play a syntactic role; they are usually removed before Java receives the value.

| Representation | Illustrative value |
|---|---|
| Text typed by the user | `java -jar catalog-cli.jar search --query "spring shell guide"` |
| Arguments received by the application | `args[0] = "search"` |
|  | `args[1] = "--query"` |
|  | `args[2] = "spring shell guide"` |

The `args` array preserves the boundaries between arguments, but it does not retain how the user wrote the command line. The application does not know whether the user used single quotes, double quotes, or escape characters to produce the same value.

## 2. The path of a command from the terminal to the command method

When launching a Java application from the operating system shell, data passes through multiple layers:

```text
User enters command line
        |
        v
Bash / PowerShell / cmd.exe parses syntax
        |
        v
Expansion, quote handling, word splitting, escaping
        |
        v
Java launcher receives its own arguments
        |
        v
Java launcher builds String[] for main(String[] args)
        |
        v
Spring Boot receives application arguments
        |
        v
Spring Shell runner receives String[] args
        |
        v
Spring Shell parser parses command, option, and argument
        |
        v
Command method is invoked with bound parameters
```

The layers do not share the same responsibilities:

1. **The operating system shell** handles the syntax of Bash, PowerShell, or `cmd.exe`. This is where quotes are used to group words, environment variables are substituted, or wildcards are expanded.
2. **The Java launcher** distinguishes JVM options, the class/JAR to run, and arguments intended for the application. Arguments after the class name or after `-jar jarfile` are passed to `main`.
3. **The Java application** only receives the `String[] args` array; it is not provided with a universal copy of the raw command line that the user entered.
4. **Spring Shell** parses the input according to its command syntax, then binds tokens to `@Argument`, `@Option`, or `@Arguments`.

Process boundaries also differ across operating systems. On Unix-like systems, the shell typically calls `execve` with a constructed `argv` array. On Windows, the `CreateProcess` API takes a command-line string; the launched program or its runtime must interpret that string into arguments. `CommandLineToArgvW` is a common Windows parsing function, though not every native program is required to use the same parser. The Java launcher proceeds to convert the launch data into `String[]` for `main`.

When running a command in Spring Shell's interactive prompt, the path differs at the first step: Spring Shell reads a line of text from the terminal and passes that line to the command parser. Quotes in that case belong to Spring Shell's syntax, not the syntax used to launch the Java process.

## 3. What data does Java `main(String[] args)` receive?

The Java launcher passes the arguments intended for the application into the `String[]` array. In JAR execution mode, the tokens after `-jar` and the JAR filename are application arguments:

```bash
java [JVM options] -jar catalog-cli.jar [application arguments...]
```

Example:

```bash
java -Xmx512m -Dapp.region=apac -jar catalog-cli.jar search --query "spring shell guide"
```

Where:

- `-Xmx512m` is a JVM option.
- `-Dapp.region=apac` is a Java System Property, also a JVM option.
- `-jar catalog-cli.jar` specifies the application to run.
- `search`, `--query`, and the search value are application arguments passed to `main`.

`args[0]` is the first application argument, not the `java` executable name, not `-jar`, and not the JAR filename.

### Printing each argument to observe actual boundaries

During development, you can temporarily print the content and index of each argument:

```java
public class ArgumentProbe {

    public static void main(String[] args) {
        System.out.println("Argument count: " + args.length);

        for (int i = 0; i < args.length; i++) {
            System.out.printf("args[%d] = <%s>%n", i, args[i]);
        }
    }
}
```

If you run:

```bash
java ArgumentProbe search --query "spring shell guide"
```

The output looks like:

```text
Argument count: 3
args[0] = <search>
args[1] = <--query>
args[2] = <spring shell guide>
```

The `<` and `>` characters in the output are only delimiters printed by the program. They help reveal leading or trailing whitespace in a value if present.

Do not use `args.toString()` to inspect array contents. That prints the array object identity, not its elements. `Arrays.toString(args)` is also useful for quick inspection, though an indexed loop is clearer when you need to detect empty arguments or leading/trailing whitespace.

### Spring Boot `ApplicationArguments` does not recover the original command line

In a Spring Boot application, `ApplicationArguments` is a utility wrapper around application arguments. It lets you read `getSourceArgs()`, option names, option values, and non-option arguments. It is a way to classify the argument array for startup code; it does not preserve quotes or the original operating system shell syntax.

For example, an `ApplicationRunner` can observe:

```java
import java.util.Arrays;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class ArgumentsReporter implements ApplicationRunner {

    @Override
    public void run(ApplicationArguments arguments) {
        System.out.println(Arrays.toString(arguments.getSourceArgs()));
        System.out.println(arguments.getOptionNames());
        System.out.println(arguments.getNonOptionArgs());
    }
}
```

If you need to accurately distinguish which elements are options and which are positional arguments according to Spring Boot's rules, use the `ApplicationArguments` API. If you need the exact original text the user typed, this API does not provide that data.

## 4. Why can't the raw string be reconstructed from `args`?

Different ways of writing a command can produce the exact same argument list. For example, in Bash:

```bash
java ArgumentProbe search --query "spring shell guide"
java ArgumentProbe search --query 'spring shell guide'
java ArgumentProbe search --query spring\ shell\ guide
```

All of the above can produce the same final argument value `spring shell guide`. After Bash performs quote removal and escaping, Java has no remaining information to tell which form the user chose.

Joining the array back with spaces also fails to restore the original data. Two different arrays:

```text
["spring shell", "guide"]
["spring", "shell guide"]
```

can both become the exact same string when using `String.join(" ", args)`:

```text
spring shell guide
```

When joined, the boundaries between elements are lost. Similarly, quotes, escape characters, unexpanded wildcards, and environment variable expressions are not stored in `args`.

Therefore:

- Do not use `String.join(" ", args)` and treat the result as the original command line.
- Do not try to infer what kind of quotes the user used from the values in `args`.
- If the application needs to preserve the exact input text, capture the text at the layer receiving it, such as the input line in the interactive shell, or require the caller to pass a separate explicitly formatted data field.

## 5. What has the operating system shell already processed?

The operating system shell does more than split words on whitespace. Depending on the shell, it may substitute variables, expand wildcards, perform command substitution, handle pipes and redirections, or interpret special characters.

### Bash and POSIX-style shells

Bash performs steps such as brace expansion, tilde expansion, parameter expansion, command substitution, arithmetic expansion, word splitting, pathname expansion, and quote removal before executing a command.

Example:

```bash
QUERY="spring shell"
java -jar catalog-cli.jar search --query "$QUERY"
```

The value of `$QUERY` is substituted before the Java program is launched. Double quotes keep a value containing spaces as a single word; the quotes are not passed as data characters.

Compare:

```bash
java -jar catalog-cli.jar search --query $QUERY
java -jar catalog-cli.jar search --query "$QUERY"
```

In the first line, the value is unquoted and therefore subject to word splitting and pathname expansion. In the second line, the expansion result is kept within one argument. If the variable contains `spring shell`, the first line can produce two arguments `spring` and `shell`, while the second line produces one argument `spring shell`.

Another example with a wildcard:

```bash
java -jar catalog-cli.jar import *.csv
```

If the current directory contains CSV files, Bash can expand `*.csv` into a list of filenames before Java receives the arguments. If you want to pass the literal string `*.csv` to the application so the application handles it itself, you need to quote or escape the wildcard:

```bash
java -jar catalog-cli.jar import '*.csv'
```

### PowerShell on Windows

PowerShell parses commands into tokens in expression mode or argument mode. Single quotes create literal strings; double quotes allow variable and expression interpolation. For native executables, PowerShell converts parsed arguments into an appropriate representation for passing to the target process.

Example:

```powershell
$query = "spring shell guide"
java -jar .\catalog-cli.jar search --query "$query"
```

The variable value is interpolated inside the double-quoted string. Use single quotes if you want to keep `$query` literal:

```powershell
java -jar .\catalog-cli.jar search --query '$query'
```

In PowerShell, the backtick (`` ` ``) is the language's escape character. The backslash `\` is not PowerShell's general escape character; it has its own role in how native processes receive strings on Windows.

PowerShell 7.3 changed how arguments are passed to native commands and added `$PSNativeCommandArgumentPassing` with `Legacy`, `Standard`, and `Windows` modes. Windows PowerShell 5.1 uses the legacy behavior. Therefore, scripts that handle nested quotes, empty strings, or special characters should be tested on the exact PowerShell version used in the deployment environment.

### cmd.exe

`cmd.exe` has different quoting and escaping rules from Bash and PowerShell. Double quotes are commonly used to group paths or values with spaces; single quotes do not act as quotes like in Bash.

Example:

```bat
java -jar catalog-cli.jar search --query "spring shell guide"
```

Do not copy Bash or PowerShell escape syntax verbatim into batch files. If a script needs multiple layers of quoting or complex data passing, reduce the number of parsing layers by using a script file or invoking the process from a program with an explicit argument list.

Because Windows creates a process with a command-line string, how an executable parses quotes and backslashes can depend on the runtime or library the program uses. The Java launcher applies its own rules to build `main(String[] args)`; another native executable might produce different results when given the same string.

## 6. Which shell do the quotes belong to?

A Spring Shell application can go through two different parsing passes depending on how it is run:

| Execution mode | Component reading syntax first | Where are quotes handled? |
|---|---|---|
| User types `search --query "spring shell"` at the Spring Shell prompt | Spring Shell | Spring Shell's `CommandParser` |
| User runs `java -jar app.jar search --query "spring shell"` from Bash | Bash, then Java launcher and Spring Shell runner | Bash handles launch-line quotes; Spring Shell only sees the remaining data |
| User runs the same command from PowerShell | PowerShell, then native argument passing and Java launcher | PowerShell handles quotes/expansion per version; Java receives arguments after native passing |
| Another Java process invokes the CLI via `ProcessBuilder` | `ProcessBuilder` and the OS process creation mechanism | Each element in the command list is used as one argument per the API |

In interactive mode, Spring Shell can receive the literal input line, for example:

```text
shell:>search --query="spring shell guide"
```

`CommandParser.parse(String input)` receives the raw input string, and the parser handles quotes, spaces, options, and arguments according to Spring Shell syntax. Quotes used to group a value are not part of the value's content after parsing.

When running non-interactively, `ShellRunner.run(String[] args)` receives the process argument array. This API does not provide the original command line that Bash or PowerShell received. Do not assume that interactive prompt quote handling is identical to how the runner handles a startup argument array; test against the exact runner and Spring Shell version in use.

## 7. Spring Shell's parser processes its own raw input

Spring Shell 4 provides `CommandParser` to parse command text into `ParsedInput`. The default parser supports:

- Command names and multi-token subcommands.
- Long options in `--key=value` or `--key value` form.
- Short options in `-k=value` or `-k value` form.
- Positional arguments and options appearing in different orders.
- Single or double quotes to group values containing spaces in an input line.
- Escaping quotes with a backslash inside quoted values.

Examples of input lines that the Spring Shell parser can process:

```text
search --query="spring shell guide"
search --query='spring shell guide'
search "spring shell guide"
search --query="He said \"hello\""
```

These examples describe the rules of the Spring Shell parser when it receives a raw input line. If the same quotes are used on the launch command line from Bash or PowerShell, the operating system shell may strip them first. Thus, you cannot take a quoting example from the Spring Shell prompt and assume `main(String[] args)` will see the exact same string.

Spring Shell 4 provides the `CommandParser` interface; if the default syntax does not meet your needs, you can implement a custom parser and register it as a bean. A custom parser only controls Spring Shell's parsing step. It does not change how Bash, PowerShell, or Windows builds arguments for the Java process.

## 8. Spring Shell command example and how to test

Suppose there is a search command:

```java
@Component
public class SearchCommands {

    @Command(name = "search", description = "Search catalog entries")
    public String search(
            @Option(longName = "query", description = "Text to search") String query) {
        return "Searching for: [" + query + "]";
    }
}
```

In the Spring Shell interactive prompt, enter:

```text
shell:>search --query="spring shell guide"
Searching for: [spring shell guide]
```

To inspect process arguments when launching the application, print `args` directly in `main` before calling `SpringApplication.run`:

```java
@SpringBootApplication
public class CatalogCliApplication {

    public static void main(String[] args) {
        for (int i = 0; i < args.length; i++) {
            System.out.printf("args[%d]=<%s>%n", i, args[i]);
        }
        SpringApplication.run(CatalogCliApplication.class, args);
    }
}
```

Run from PowerShell:

```powershell
java -jar .\catalog-cli.jar search --query 'spring shell guide'
```

Run from Bash:

```bash
java -jar ./catalog-cli.jar search --query 'spring shell guide'
```

Observe `args` to confirm actual boundaries. Then test the command in non-interactive mode on the exact Spring Shell version. If values contain spaces, nested quotes, or special characters, add end-to-end tests rather than inferring behavior from how the command line is written.

## 9. Invoking a CLI from another Java process

If a Java application needs to launch another CLI, use `ProcessBuilder` with a list of arguments. Avoid concatenating the entire command into a single string and relying on an external shell to re-parse it.

```java
import java.io.IOException;

public class CliProcessLauncher {

    public static int runCatalogCli() throws IOException, InterruptedException {
        ProcessBuilder processBuilder = new ProcessBuilder(
                "java",
                "-jar",
                "catalog-cli.jar",
                "search",
                "--query",
                "spring shell guide"
        );

        processBuilder.inheritIO();
        Process process = processBuilder.start();
        return process.waitFor();
    }
}
```

Each element in the list is one part of the command: the executable, a JVM option, the JAR name, or an application argument. The value `spring shell guide` is a single element; `ProcessBuilder` is responsible for passing this list to the operating system's process creation mechanism.

Do not use the following approach for data containing spaces:

```java
Runtime.getRuntime().exec(
        "java -jar catalog-cli.jar search --query spring shell guide");
```

This string depends on platform parsing rules and the overload being called. It does not clearly express the boundary of whether `spring shell guide` is one argument or three arguments. Using `ProcessBuilder` with separate elements makes the program's intent clear.

## 10. When you need to preserve the exact command text, store it at the right layer

If a business requirement needs to save the exact content the user entered, you cannot simply store `String[] args` and call it the raw command line. There are several options:

1. **In interactive Spring Shell:** capture the input line before or at the terminal reading layer, if the application truly needs to preserve quotes and original formatting. Do not store only `ParsedInput`, as that is the post-parse result.
2. **In non-interactive mode:** require the caller to send a separate field if the original command string must be saved, or write commands to a script file to preserve line-by-line text.
3. **When a Java process calls another Java process:** store a structured argument list, such as a JSON array, instead of joining it into a string without clear quoting rules.

Spring Shell's `NonInteractiveShellRunner` supports running scripts by passing a filename prefixed with `@` as an argument. Example:

```bash
java -jar catalog-cli.jar @commands.txt
```

The contents of `commands.txt` can contain Spring Shell command lines:

```text
search --query="spring shell guide"
search --query='command parser'
```

Here, quotes are stored in the file and processed by the Spring Shell parser as it reads each line. Script files are suitable when you need to run multiple commands or preserve quoted command syntax across runs. Verify script syntax and file encoding in the actual deployment environment.

## 11. Common errors when confusing the raw string and argv

| Symptom | Cause | Resolution |
|---|---|---|
| Java receives two arguments `spring` and `shell` instead of one | A value containing spaces was not quoted in the OS shell | Quote the value according to Bash, PowerShell, or `cmd.exe` syntax |
| `args` no longer contains the typed quotes | The shell used the quotes to group tokens and removed them | This is normal behavior; do not look for quotes inside `args` |
| Using `String.join(" ", args)` fails to reconstruct the original command | Element boundaries and original quoting were lost | Keep `String[]` as structured data or save raw input at the receiving layer |
| A wildcard passed to Java turns into multiple filenames | Bash expanded the pathname pattern before running Java | Quote the wildcard if you want to pass the literal pattern to the application |
| An environment variable appears expanded inside an argument | The shell interpolated the variable before creating the process | Use appropriate quoting or pass data via a separate configuration mechanism |
| A script behaves differently between Windows PowerShell 5.1 and PowerShell 7.3+ | Native argument passing changed across PowerShell versions | Check `$PSNativeCommandArgumentPassing` and run tests on the exact version |
| Spring Shell prompt parses quotes fine, but non-interactive mode fails | The two execution paths receive input in two different forms: raw input line vs. `String[]` | Test the exact `ShellRunner`; consider using a script file `@commands.txt` for complex commands |
| Using `args.toString()` does not show individual values | Array `toString()` does not print element contents | Use a loop or `Arrays.toString(args)` for debugging |

## 12. Checklist for designing and testing arguments

- [ ] Distinguished user-typed text from Java's `String[] args`.
- [ ] Identified the actual operating system shell: Bash, PowerShell, or `cmd.exe`.
- [ ] Quoted values containing spaces according to that shell's syntax.
- [ ] Checked whether environment variables, wildcards, command substitution, and special characters are expanded by the shell.
- [ ] Printed each `args` element to confirm argument count and boundaries.
- [ ] Did not assume quotes typed in the terminal will remain intact in `args`.
- [ ] Did not use `String.join(" ", args)` to reconstruct the original command string.
- [ ] Distinguished Spring Shell's input-line parser from `ShellRunner.run(String[] args)`.
- [ ] Tested non-interactive commands with spaces and quotes on the exact OS shell version.
- [ ] Used `ProcessBuilder` with an argument list when Java invokes another process.
- [ ] Used script files or structured data formats when complex inputs need to be saved and re-executed.

## References

1. [Java Tutorials – Command-Line Arguments](https://docs.oracle.com/javase/tutorial/essential/environment/cmdLineArgs.html) – how Java passes arguments into `main(String[] args)`.
2. [Java Language Specification – JVM Startup](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-12.html#jls-12.1) – startup rules and passing the string array to `main`.
3. [Java – ProcessBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html) – creating processes with a list of executable and arguments.
4. [Bash Reference Manual – Shell Expansions](https://www.gnu.org/software/bash/manual/bash.html#Shell-Expansions) and [Quote Removal](https://www.gnu.org/software/bash/manual/html_node/Quote-Removal.html) – expansion, word splitting, and quote removal.
5. [Microsoft Learn – about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing) – PowerShell tokenization, argument mode, and native argument passing.
6. [Microsoft Learn – CommandLineToArgvW](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-commandlinetoargvw) – a Windows command-line string parsing rule.
7. [Spring Shell 4 – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) – option, argument, quote, and escape syntax of the Spring Shell parser.
8. [Spring Shell 4 – CommandParser API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html) – parser that takes a raw input string and returns `ParsedInput`.
9. [Spring Shell 4 – ShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/ShellRunner.html) and [NonInteractiveShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html) – runners that receive `String[] args` and execute commands/scripts.

When troubleshooting argument errors, inspect data at the first boundary your application controls: `String[] args` in Java or the raw input line in Spring Shell interactive mode. If the data has already changed before that boundary, fix the invocation in the operating system shell or how the parent program creates the process; the Spring Shell parser cannot recover information that was stripped in an earlier step.
