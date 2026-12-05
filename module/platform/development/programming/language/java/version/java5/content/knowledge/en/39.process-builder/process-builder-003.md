# Impact of Shells, Spaces, and Special Characters

## 1. How Does ProcessBuilder Pass Commands and Arguments?

`ProcessBuilder` launches a process from a list of command elements. The first element is the program to run; the subsequent elements are the arguments passed to that program. Each element in the list is a separate argument.

Important point: `ProcessBuilder` **does not automatically open a shell** and does not automatically split a command string by spaces. Symbols such as spaces, quotes, semicolons, pipes, greater-than signs, asterisks, or environment variables do not automatically have shell syntax meaning when they are merely the contents of an argument.

Example:

```java
ProcessBuilder builder = new ProcessBuilder(
        "report-tool",
        "--input",
        "annual report.csv",
        "--label",
        "Quarter 1 & 2");
```

The program receives the arguments according to the exact list boundaries:

1. `--input`
2. `annual report.csv`
3. `--label`
4. `Quarter 1 & 2`

Spaces in the filename do not split the argument into multiple parts. The `&` in the label is also just a data character. There is no need to add quotes around these arguments.

After this lesson, you will be able to:

- Distinguish an argument list from shell syntax.
- Pass paths with spaces and arguments containing special characters.
- Understand why quotes inside the list can become literal characters.
- Intentionally invoke a shell when pipelines, redirection, or shell builtins are genuinely needed.
- Recognize differences between Windows Command Prompt, PowerShell, and POSIX shells.
- Reduce command injection risk by separating the executable from input data.

## 2. The Argument List Is the Data Boundary

Two commonly used constructors of `ProcessBuilder` accept a list or a sequence of strings:

```java
ProcessBuilder fromList =
        new ProcessBuilder(commandList);

ProcessBuilder fromArguments =
        new ProcessBuilder("git", "status", "--short");
```

In both cases, each element is an argument. There is no automatic space-splitting step like when a user types a command into a terminal.

### 2.1. Do Not Pass an Entire Command as a Single String

The following snippet is typically wrong:

```java
ProcessBuilder wrong = new ProcessBuilder(
        "git status --short");
```

Java treats the entire `git status --short` as the name of the program to run. It does not automatically recognize `git` as the executable and `status`, `--short` as arguments.

Correct way:

```java
ProcessBuilder correct = new ProcessBuilder(
        "git", "status", "--short");
```

If the executable path contains spaces, the entire path still stays in the first element:

```java
ProcessBuilder builder = new ProcessBuilder(
        "C:\\Program Files\\Acme\\bin\\report-tool.exe",
        "--input",
        "C:\\Data Files\\annual report.csv");
```

Do not split an executable path into multiple elements just because it has spaces. Nor should you add quotes to the path string; the argument list already preserves the boundaries for you.

## 3. Spaces and Quotes in Arguments

When invoking an executable directly, an argument with spaces remains an independent element:

```java
String fileName = "annual report final.csv";
String title = "Report for Q1 and Q2";

ProcessBuilder builder = new ProcessBuilder(
        "report-tool",
        "--file", fileName,
        "--title", title);
```

You should not add quotes to the value:

```java
String fileName = "\"annual report final.csv\"";
```

In a direct invocation, these quotes are no longer syntax wrapping the argument. They may be passed verbatim to the target program, causing it to receive a filename containing quote characters and fail to find the file.

If a filename genuinely contains valid quotes on the corresponding operating system and filesystem, the quotes must be passed as data according to the platform's API. Do not add quotes merely to protect whitespace in an argument list.

### 3.1. Java Strings and Backslashes

On Windows, paths commonly use backslashes. In Java String literals, the `\` character needs to be escaped:

```java
String executable =
        "C:\\Program Files\\Acme\\tool.exe";
String input =
        "C:\\Data Files\\report.csv";

ProcessBuilder builder =
        new ProcessBuilder(executable, "--input", input);
```

Two backslashes in source code produce a single backslash in the String value. This is a Java escaping rule, not a shell quoting rule.

## 4. Special Characters Are Not Automatically Interpreted by a Shell

The following characters often have special meaning in some shells:

| Character/syntax | Possible meaning in a shell | When passed as a direct argument |
| --- | --- | --- |
| `&` | Run command in background or chain commands depending on shell | Data character |
| `;` | Command separator | Data character |
| `|` | Pipe between two commands | Data character |
| `>` / `<` | Output/input redirection | Data character |
| `*` / `?` | Wildcard/glob expansion | Data character |
| `$NAME` | Variable expansion in POSIX shells | Literal string |
| `%NAME%` | Variable expansion in `cmd.exe` | Literal string |
| `$(...)` | Command substitution in POSIX shells | Literal string |
| Single/double quotes | Grouping or protecting words in a shell | Data character |

Example passing an argument with several such characters:

```java
String pattern = "*.csv";
String label = "draft & review; phase 2";
String literal = "$HOME/$(whoami) > output.txt";

ProcessBuilder builder = new ProcessBuilder(
        "tool",
        "--pattern", pattern,
        "--label", label,
        "--description", literal);
```

When `tool` is run directly, Java does not ask a shell to expand `*.csv`, substitute `$HOME`, execute `whoami`, or redirect `> output.txt`. The target program receives these strings and decides their meaning according to its own syntax.

Note: the target program may still interpret an argument as a glob, expression, option name, or query. Not having a shell only removes the shell parsing step; it does not automatically validate data against the target program's rules.

## 5. Quotes Are Not Something You Manually Add When Using ProcessBuilder

A common mistake is manually concatenating quotes onto each argument thinking Java will join all elements into a terminal line:

```java
String path = "C:\\Data Files\\report.csv";

// Không nên: dấu nháy trở thành một phần của argument.
ProcessBuilder wrong = new ProcessBuilder(
        "tool", "--input", "\"" + path + "\"");

// Đúng: giữ nguyên giá trị argument.
ProcessBuilder right = new ProcessBuilder(
        "tool", "--input", path);
```

With direct invocation, the list of elements already expresses argument boundaries. Adding quotes manually may cause the target program to receive unwanted extra characters.

### 5.1. Note About Windows

On many POSIX systems, the process creation API accepts a separate list of arguments. On Windows, launching a process typically goes through a string-based command line; the target program parses that string into arguments according to its runtime or application rules.

Java handles translating the argument list to the platform's launch mechanism, yet Windows programs can use different command-line parsing rules. Therefore:

- Still pass each argument using the `ProcessBuilder` list.
- Do not manually build a command line by concatenating spaces.
- Test with the actual target executable, especially when it uses a custom argument parser.
- Do not assume quoting rules of `cmd.exe`, PowerShell, and the target program's parser are identical.

The argument list is the right way to express intent at the Java layer; it does not eliminate differences between operating systems and executable parsers.

## 6. Shells Do Not Run Builtin Commands or Pipeline Syntax Automatically

Commands like `cd`, `dir` in `cmd.exe`, `copy`, or pipelines are not necessarily standalone executables that can be invoked directly. Some commands are shell builtins.

The following example does not mean running a shell command:

```java
ProcessBuilder builder = new ProcessBuilder(
        "echo", "hello", ">", "output.txt");
```

If the environment has an executable named `echo`, Java will run it and pass `hello`, `>`, `output.txt` as arguments. On Windows, `echo` is usually a `cmd.exe` builtin, so invoking it directly as an executable might fail to run. In both cases, `>` does not automatically redirect output.

If you want to write output to a file, you can use Java I/O APIs. ProcessBuilder's direct file redirection APIs were added in Java 7; when Java 5 compatibility is needed, manually read/write the process's streams. If pipelines, shell environment variables, or builtins are needed, you must intentionally invoke a specific shell.

## 7. Intentionally Invoking a Shell When Truly Needed

When shell syntax is required, explicitly include the shell executable in the command list. The script string is a separate argument parsed by the shell:

- POSIX: typically invoke `/bin/sh -c`.
- Windows Command Prompt: typically invoke `cmd.exe /c`.
- PowerShell: invoke the PowerShell executable with appropriate parameters.

Shells do not share quoting, escaping, environment variable, or pipeline syntax. Choose the right shell according to the platform and deployment requirements.

### 7.1. POSIX Shell Example with a Fixed Script

The following example uses a pipeline in a fixed script:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/bin/sh",
        "-c",
        "printf '%s\\n' 'first line' | tr a-z A-Z");
```

`/bin/sh` is the program being run; `-c` tells the shell to parse the next argument as a script. Only then do the pipe `|`, quotes, and other constructs take on shell meaning.

### 7.2. Passing Dynamic Data to a POSIX Shell

If you need to pass a dynamic value into a POSIX script, do not concatenate that value directly into the script string. Pass it as a positional argument and reference it quoted in the script:

```java
String fileName = "report & review; final.txt";

ProcessBuilder builder = new ProcessBuilder(
        "/bin/sh",
        "-c",
        "printf '%s\\n' \"$1\"",
        "sh",
        fileName);
```

With the invocation form `sh -c command_string command_name argument...`, the string `sh` is used as `$0`, while `fileName` becomes `$1`. In the script, `"$1"` is quoted so the variable's content is treated as a single value and is not re-parsed into `&`, `;`, or new shell commands.

This is a rule for POSIX shells. Do not copy this positional-argument passing pattern to `cmd.exe` or PowerShell expecting the same semantics.

### 7.3. Windows Command Prompt Example

When needing to invoke a Command Prompt builtin or syntax, you can invoke `cmd.exe /c` with a fixed script:

```java
ProcessBuilder builder = new ProcessBuilder(
        "cmd.exe",
        "/c",
        "echo First & echo Second");
```

Here `&` is parsed by `cmd.exe` to run two commands. If `cmd.exe /c` is omitted, `&` is just a regular argument element.

The rules for handling quotes, `%`, `^`, `&`, `|`, and parentheses in `cmd.exe` are quite complex, and are also affected by how Windows builds the command line. Do not write a generic escape function for all shells. If dynamic data can come from users, prefer invoking executables directly and passing each argument; only use a shell when there is a clear reason and input handling rules specific to that shell.

## 8. Spaces in Executable Paths and Working Directories

A program path with spaces is still the first element:

```java
String executable =
        "C:\\Program Files\\Vendor\\bin\\converter.exe";

ProcessBuilder builder = new ProcessBuilder(
        executable,
        "--format",
        "pdf");
```

There is no need to put the path in quotes. If the executable is not in `PATH`, use a clearly defined path instead of relying on the current directory.

The subprocess's working directory can be set using `directory()`:

```java
import java.io.File;

ProcessBuilder builder = new ProcessBuilder(
        "converter", "--input", "source file.txt");

builder.directory(new File("C:\\Work Area\\job 17"));
```

This is how you set the working directory for the subprocess. There is no need to invoke a shell with `cd` just to change directories before running the program.

## 9. Environment Variables Are Not Automatically Expanded

`ProcessBuilder.environment()` allows reading and modifying the subprocess's environment map:

```java
ProcessBuilder builder = new ProcessBuilder(
        "tool", "--config", "config file.json");

builder.environment().put("APP_MODE", "production");
```

In a direct invocation, an argument `"$HOME/config"` or `"%USERPROFILE%\\config"` is not automatically replaced by Java with the environment variable's value. If you want to pass an expanded value, read the variable from `System.getenv()` and construct the concrete argument. If you want a shell to expand variables, you must invoke a shell and accept that shell's semantics.

Do not write secrets onto the command line or into logs if avoidable. Arguments can be observed by system administration tools or process monitoring systems depending on the platform. For sensitive data, consider configuration mechanisms or secure exchange channels supported by the target program.

## 10. Avoiding Command Injection and Argument Injection

Command injection commonly occurs when an application concatenates untrusted data into a script string and passes that string to a shell:

```java
String userInput = "report.txt; remove-important-data";

// Nguy hiểm: dữ liệu trở thành một phần của cú pháp shell.
String script = "tool --input " + userInput;
ProcessBuilder unsafe = new ProcessBuilder(
        "/bin/sh", "-c", script);
```

The shell can parse the semicolon as a command separator. The user can therefore alter the command structure that the application intended to run.

Prefer invoking the executable directly and passing data as an argument:

```java
String userInput = "report.txt; remove-important-data";

ProcessBuilder safer = new ProcessBuilder(
        "tool",
        "--input",
        userInput);
```

In this case the semicolon does not become shell syntax. However, validation according to `tool`'s rules is still needed: if the target program treats values starting with `-` as options, the data can cause **argument injection** even without a shell.

Measures to apply:

- Use a fixed executable or an allowlist of permitted executables.
- Pass each argument as a separate element; do not build command lines via string concatenation.
- Validate data against expected types and value domains.
- If the program supports it, place `--` before data arguments to end option parsing.
- Use controlled paths and check file access permissions.
- Avoid putting untrusted data into shell scripts; if a shell is mandatory, use a separate argument-passing mechanism and quote accurately for that specific shell's syntax.
- Do not rely on a single shared escape function for POSIX shells, `cmd.exe`, and PowerShell.

### 10.1. The -- Marker Only Works When Supported by the Target Program

Example:

```java
ProcessBuilder builder = new ProcessBuilder(
        "file-tool",
        "--delete",
        "--",
        userSuppliedFileName);
```

For programs supporting the `--` convention, values after this marker are treated as operands rather than options. This is not a rule enforced by ProcessBuilder; you need to read the executable's CLI contract.

## 11. Differences Between POSIX Shells, cmd.exe, and PowerShell

There is no single quoting rule applicable to all shells:

| Feature | POSIX shell (sh, bash) | Windows cmd.exe | PowerShell |
| --- | --- | --- | --- |
| Run script | `-c` | `/c` | `-Command` or corresponding parameter |
| Environment variable | `$NAME` | `%NAME%` | `$env:NAME` |
| Pipeline | `|` | `|` | `|` |
| Command separator | `;` | `&` or other syntax | `;` |
| Common quoting | `'...'`, `"..."` | Custom rules, with `^` and `%` | `'...'`, `"..."` with PowerShell semantics |

The table only outlines general syntax. Escaping details also depend on the shell version, invocation method, expansion, and the final executable's parser.

For cross-platform applications, a simpler and safer approach is usually not to invoke a shell: determine the appropriate executable per operating system and pass an argument list. If the product truly needs a shell, write and test the integration separately for each supported shell.

## 12. ProcessBuilder Does Not Replace the Target Program's Parser

Once an argument reaches the subprocess, that program may continue interpreting it according to its own rules:

- An argument starting with `-` may be an option.
- An argument with `*` may be treated as a pattern by the program.
- A string with commas may be parsed as a list.
- A path with `..` may access parent directories if unchecked.
- An SQL query or expression can still suffer injection in its own language.

Therefore, omitting a shell only addresses one layer of syntax parsing. The application still needs to validate data and use parameterized APIs of the target program if available.

## 13. Common Mistakes

| Mistake | Cause | Solution |
| --- | --- | --- |
| Passing `"git status"` as a single element | ProcessBuilder does not split by spaces | Pass `"git"`, `"status"` as two elements |
| Manually adding quotes around paths | Quotes may become literal data | Pass the raw path as an argument |
| Thinking `>` automatically redirects output | No shell is parsing syntax | Use I/O APIs or explicitly invoke a shell |
| Thinking `*.txt` automatically expands | Wildcard expansion is the job of a shell or target program | Pass pattern to a program supporting it or invoke a shell intentionally |
| Thinking `$HOME` or `%TEMP%` is auto-substituted | ProcessBuilder does not expand variables | Read values from Java or invoke an appropriate shell |
| Concatenating input into `sh -c`/`cmd /c` strings | Input can alter command syntax | Avoid shell; pass data separately and validate |
| Using the same escaping across all OSes | Shells and command-line parsers differ | Integrate specifically per shell |
| Thinking no shell means no injection | Target executable can still interpret options/patterns/queries | Validate arguments against the CLI contract |
| Using a builtin command name as a standalone executable | The command may only exist inside a shell | Invoke a specific shell or use an equivalent Java API |
| Relying on default working directory | Results depend on where the app was launched | Set `directory()` explicitly when needed |

## 14. Self-Check Exercises

1. Create a ProcessBuilder running an executable whose path has spaces and two different arguments.
2. Why is `new ProcessBuilder("git status")` not equivalent to `new ProcessBuilder("git", "status")`?
3. Pass the string `report & review; *.csv` as one argument and explain which characters are interpreted by a shell when no shell is used.
4. Why should you not manually add quotes to a path before passing it to ProcessBuilder?
5. Write an example invoking `/bin/sh -c` with a fixed pipeline script.
6. Pass a dynamic filename into a POSIX shell using positional argument `$1` and quote it properly.
7. Explain why the same escaping function cannot be used for POSIX shells and `cmd.exe`.
8. Set a working directory using `ProcessBuilder.directory()`.
9. Set an environment variable for a subprocess using `environment()`.
10. Distinguish command injection from argument injection.
11. When can `--` protect a value starting with `-`?
12. Design a way to run a cross-platform tool without depending on a shell.

## 15. Principles for Applying in Modern Java

- Use ProcessBuilder's argument list; each element corresponds to one argument value.
- Do not pass an entire command as a single String expecting Java to tokenize it automatically.
- Do not add quotes to protect spaces when invoking an executable directly.
- Treat spaces and shell special characters as ordinary data when no shell is present.
- Use `directory()` and `environment()` to configure the working directory and subprocess environment.
- Only invoke `/bin/sh`, `cmd.exe`, or PowerShell when shell syntax/builtins are genuinely needed.
- Do not concatenate untrusted data into scripts; with POSIX shells, pass data as positional arguments and quote variables properly.
- Do not assume identical quoting rules across shells or executable parsers.
- Check for argument injection according to the target program's syntax as well; use `--` if the CLI supports it.
- Prefer controlled executables and paths, and validate data before launching.

## References

- [Java SE 25 API – ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html) — command list, working directory, environment, and process launch.
- [Java SE 25 API – Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html) — process lifecycle and I/O streams.
- [POSIX sh utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/sh.html) — -c option, positional parameters, and shell command language.
- [Microsoft cmd](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd) — how to invoke Command Prompt and the /c parameter.
- [Microsoft PowerShell quoting rules](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules) — quoting rules in PowerShell.
