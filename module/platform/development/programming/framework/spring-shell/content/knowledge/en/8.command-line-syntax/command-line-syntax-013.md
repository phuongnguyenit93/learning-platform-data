# Verifying Syntax on Windows, Bash, and Real Target Environments

A Spring Shell command can pass in tests yet fail when a user enters it from PowerShell, Command Prompt, Bash, a remote terminal, or a deployment script. The root cause usually lies in one of three layers: the operating system shell transforms the command line before launching Java, the Spring Shell parser splits the command into name/options/arguments, or the runtime environment handles paths, encoding, permissions, and resources differently.

Therefore, syntax verification must be performed in the exact environment where users will enter commands. This lesson explains how to distinguish the parsing layers, how to verify Spring Shell 4.x syntax, how to run the application from PowerShell, Command Prompt, and Bash, how to test script files, and how to build a verification matrix across deployment environments.

This content falls under the **SPRING_SHELL** scope: building CLI applications with command declarations, argument handling, validation, help, and autocompletion, while ensuring commands work reliably whether users run them interactively or automate them with scripts.

## 1. Why verify on a real environment?

A command line is not always processed directly by Spring Shell. Before the application receives data, the text may pass through the terminal and the operating system shell.

For example, when a user opens PowerShell and runs:

~~~powershell
java -jar "C:\Apps\Customer CLI\customer-cli.jar"
~~~

PowerShell parses the Java invocation, handles quotes, and passes startup arguments to the process. Once the Spring Shell application opens its prompt, the user enters:

~~~text
shell:> report export --file "C:\Data Reports\monthly report.csv" --format json
~~~

This command line is parsed by Spring Shell. PowerShell does not continue parsing content the user types inside the Spring Shell prompt.

This distinction is critical. PowerShell or Bash quoting rules, environment variables, and special characters apply when the OS shell is processing a process invocation. Once the user is inside the Spring Shell prompt, Spring Shell's parser is responsible for processing the command line.

You can visualize the layers as follows:

~~~mermaid
flowchart TD
    U["User / script"] --> H["Operating system shell<br/>PowerShell, cmd.exe, Bash"]
    H --> P["Java process<br/>Spring Boot"]
    P --> T["Terminal / JLine"]
    T --> S["Spring Shell CommandParser"]
    S --> B["Option and argument binding"]
    B --> V["Validation and type conversion"]
    V --> C["Command method / service"]
    C --> O["Output and exit code"]
~~~

If an error occurs before Java starts, inspect the OS shell. If the application receives the input line but reports a missing option or invalid syntax, inspect the parser and command metadata. If the command runs yet fails to open a file, inspect the path, permissions, and working directory.

## 2. Three layers to test separately

| Layer | Handling component | Error example | How to verify |
|---|---|---|---|
| Process invocation | PowerShell, cmd.exe, Bash, wrapper script | JAR file not found; path with spaces gets split | Check startup command and process arguments |
| Command parsing | Spring Shell CommandParser | Command fails to receive the right option or argument | Send raw command to parser or ShellTestClient |
| Execution environment | JVM, OS, filesystem, terminal | Cannot read file, wrong encoding, missing permissions | Run on the target environment with representative data |

Do not use a passing test at one layer to conclude that the other two layers are correct. For example, ShellTestClient can verify that Spring Shell properly understands `report export --file "Monthly Report.csv"`, but it does not verify whether PowerShell passed the JAR path accurately when launching the process.

Conversely, a successful `java -jar` launch only confirms the application starts. It does not prove the `report export` command receives the right arguments or handles files as required.

## 3. Identifying the syntax Spring Shell uses

Before testing, determine the exact Spring Shell version packaged in the application. API generations can differ in annotations, parsers, and command registration.

For Spring Shell 4.0.3, the syntax documentation describes a command path consisting of the command name, subcommand words, options, and arguments. Options can use long or short forms:

~~~text
--key=value
--key value
-k=value
-k value
~~~

Examples:

~~~text
report export --format=json --file "Monthly Report.csv"
report export --format json --file "Monthly Report.csv"
report export -f=json --file "Monthly Report.csv"
report export -f json --file "Monthly Report.csv"
~~~

Options and arguments can appear in different orders. Positional arguments are indexed starting from 0 within the argument group. When there are subcommands or many parameters, prefer named options so invocations are readable and unambiguous.

Two points to verify per Spring Shell 4.0.3 documentation:

- Whenever an option is specified, it always requires a value, including boolean options. For example, `--dry-run true`; do not assume writing `--dry-run` alone is sufficient.
- Short options do not support bundling into groups like `-abc`. Use each option separately, such as `-a true -b value -c 3`.

General structure:

~~~text
CommandSyntax ::= CommandName [SubCommandName]* [Option | Argument]*
~~~

In Spring Shell 4.x, CommandParser is a replaceable API for customizing parsing if default rules do not meet requirements. If the application has a custom parser, tests must run against the actual parser registered in the ApplicationContext, rather than testing assumptions based on the default parser alone.

## 4. Creating a representative command for verification

A syntax verification command should cover data types that commonly cause errors: paths with spaces, named options, Unicode values, values containing hyphens, and positional arguments.

Example with Spring Shell 4.x:

~~~java
package com.example.customercli.command;

import org.springframework.shell.command.annotation.Argument;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    @Command(name = "report export", description = "Export a report")
    public String export(
            @Option(longName = "file") String file,
            @Option(longName = "format", defaultValue = "csv") String format,
            @Option(longName = "dry-run", defaultValue = "false") boolean dryRun,
            @Argument(index = 0, defaultValue = "monthly") String reportType) {

        return "file=" + file
                + "; format=" + format
                + "; dryRun=" + dryRun
                + "; reportType=" + reportType;
    }
}
~~~

Some sample inputs:

~~~text
report export --file "Monthly Reports/sales.csv" --format json --dry-run true
report export monthly --format=csv --file "Monthly Reports/sales.csv"
report export --file "Báo cáo tháng 11.csv" --format json --dry-run false
~~~

Output helps inspect bound values:

~~~text
file=Monthly Reports/sales.csv; format=json; dryRun=true; reportType=monthly
~~~

This is an illustrative command for syntax verification. In a real application, the command should convert the path to `Path` or an appropriate data type and delegate report export to a service.

## 5. Testing from PowerShell on Windows

PowerShell has its own parsing rules. When invoking an external program, PowerShell processes tokens, strings, variables, and special characters before passing arguments to the process.

### 5.1. Launching a JAR whose path contains spaces

You can use the call operator `&` when the executable path contains spaces:

~~~powershell
& 'C:\Program Files\Java\bin\java.exe' -jar 'C:\Apps\Customer CLI\customer-cli.jar'
~~~

In PowerShell:

- Single-quoted strings preserve inner content literally.
- Double-quoted strings can interpolate variables such as `$env:USERPROFILE`.
- The backtick is PowerShell's escape character.
- The backslash `\` is not PowerShell's escape character.

Example:

~~~powershell
$jar = 'C:\Apps\Customer CLI\customer-cli.jar'
& java -jar $jar
~~~

If a path contains spaces, keep it as a single string value. Do not manually embed quotes inside a variable's value if the goal is simply to pass a path to a program.

### 5.2. Entering commands inside Spring Shell

Once the Spring Shell prompt appears, enter commands using Spring Shell syntax:

~~~text
shell:> report export --file 'C:\Data Reports\monthly report.csv' --format json
~~~

The quotes in this example are processed by Spring Shell's parser. PowerShell does not interpolate variables or interpret quotes in command lines entered inside the REPL.

If the application supports Windows paths with backslashes, verify how the active version's parser handles those values. You can use forward-slash paths if the target API and filesystem support them:

~~~text
shell:> report export --file "C:/Data Reports/monthly report.csv" --format json
~~~

Do not assume PowerShell's escape rules and Spring Shell's escape rules are the same.

### 5.3. Environment variables and special characters

PowerShell accesses environment variables using `$env:NAME`:

~~~powershell
$env:REPORT_DIR = 'C:\Data Reports'
& java -jar 'C:\Apps\customer-cli.jar'
~~~

A Java application can read the environment variable via `System.getenv("REPORT_DIR")`. However, if a user types `$env:REPORT_DIR` at the Spring Shell prompt, the Spring Shell parser does not automatically apply PowerShell's environment variable syntax.

If a command needs an environment variable, read its value inside the application or pass the value expanded by PowerShell before launching the process.

Characters such as `&`, `|`, `<`, and `>` have special meaning in PowerShell or Command Prompt. When passing them in a process launch command, quote or escape according to the shell. When entering them inside Spring Shell, check the application's parser rules.

### 5.4. Differences between PowerShell 5.1 and PowerShell 7.x

PowerShell 7.3 changed how arguments are passed to native programs compared to Windows PowerShell 5.1. This can affect legacy scripts with nested quotes or empty string arguments.

If the application is invoked from PowerShell automation, check the actual PowerShell version:

~~~powershell
$PSVersionTable.PSVersion
~~~

When passing multiple complex arguments, use argument-list APIs or structures rather than concatenating a long command string and manually juggling quotes. PowerShell documentation describes native argument-passing modes and differences across versions.

## 6. Testing from Command Prompt (cmd.exe)

Command Prompt has its own rules and does not use PowerShell's environment variable syntax.

### 6.1. Launching the application

~~~bat
set "APP_JAR=C:\Apps\Customer CLI\customer-cli.jar"
java -jar "%APP_JAR%"
~~~

The `set "NAME=value"` form avoids including trailing spaces in the variable value. When expanding the variable, use `%APP_JAR%`.

Paths with spaces must be enclosed in double quotes when passed to a program:

~~~bat
java -jar "C:\Apps\Customer CLI\customer-cli.jar"
~~~

### 6.2. Control characters in cmd.exe

In Command Prompt, characters such as `&`, `|`, `<`, `>`, and `^` have special meaning. If they must be passed as data, quote or escape them according to `cmd.exe` rules.

For example, `&` can chain two commands. If it appears inside a value passed to a program, do not let `cmd.exe` mistake it for a command separator.

### 6.3. Do not confuse cmd variables with command data

In a batch file, `%REPORT_DIR%` is substituted by `cmd.exe` before invoking the process. When a user types this string at the Spring Shell prompt, it is not automatically replaced with the `cmd.exe` variable value.

If you need to inspect values after startup, let a command display the configuration value Java read from the environment:

~~~java
@Command(name = "config show-report-dir")
public String showReportDirectory() {
    return System.getenv("REPORT_DIR");
}
~~~

## 7. Testing from Bash on Linux or macOS

Bash also processes commands before launching Java, but its quoting and variable expansion differ from PowerShell and `cmd.exe`.

### 7.1. Launching a JAR whose path contains spaces

~~~bash
APP_JAR='/opt/customer cli/customer-cli.jar'
java -jar "$APP_JAR"
~~~

Or:

~~~bash
java -jar "/opt/customer cli/customer-cli.jar"
~~~

In Bash:

- Single quotes preserve every character literally.
- Double quotes still allow variable expansion and command substitution.
- An unquoted backslash can escape the following character.
- Unquoted variable values are subject to word splitting and pathname expansion.

Therefore, when passing a variable as a single argument, quote the variable:

~~~bash
REPORT_FILE='/data/Monthly Reports/sales.csv'
printf '%s\n' "$REPORT_FILE"
~~~

Use `"$REPORT_FILE"` to keep the entire value as one argument.

### 7.2. Entering commands inside Spring Shell

Once Java opens the prompt, enter commands in Spring Shell syntax:

~~~text
shell:> report export --file '/data/Monthly Reports/sales.csv' --format json
~~~

The single quotes here are processed by Spring Shell's parser. Bash does not expand `$HOME`, `$(...)`, or wildcards in lines entered inside the Spring Shell prompt.

If you want to use the home directory, pass the actual path or let the application resolve the home directory in Java:

~~~java
Path home = Path.of(System.getProperty("user.home"));
~~~

Do not rely on `~/reports` always being expanded by Spring Shell the way Bash does. Tilde expansion is an OS shell behavior, not a default rule of every CLI parser.

### 7.3. Wildcards and command substitution

In Bash, wildcards like `*.csv` can be expanded into a list of files before the program receives arguments. Expressions like `$(...)` can execute command substitution. This only occurs when Bash is processing the command line.

If you need to pass a literal wildcard to the application from Bash, quote it:

~~~bash
java -jar customer-cli.jar
~~~

Once the prompt appears, if an application command accepts a pattern, enter the quoted pattern:

~~~text
shell:> report list --pattern '*.csv'
~~~

When entering inside Spring Shell, check whether your application's parser and command support patterns. Do not assume Spring Shell will automatically resolve all files matching a wildcard.

## 8. Quick comparison of OS shells

| Need | PowerShell | cmd.exe | Bash |
|---|---|---|---|
| Literal string | Single quotes | Double quotes | Single quotes |
| String with variable expansion | Double quotes | `%NAME%` is expanded | Double quotes allow `$NAME` |
| Environment variable syntax | `$env:NAME` | `%NAME%` | `$NAME` |
| Common escape | Backtick | Caret `^` | Backslash `\` |
| Pipe character | `\|` is pipeline | `\|` is pipeline | `\|` is pipeline |
| Wildcards | Depends on context and command | Handled per program | Bash performs pathname expansion |
| Home directory | `$HOME` or `$env:USERPROFILE` | `%USERPROFILE%` | `$HOME` or `~` |

This table describes OS shells. Once the user is at the Spring Shell prompt, variable, wildcard, and escape syntax must follow the application's parser and logic.

## 9. Verifying paths and filesystem on the target environment

A command can parse cleanly yet still fail when opening a file. Common differences between Windows and Linux include:

- Directory separators: Windows commonly uses `\`, Linux/macOS use `/`.
- Case sensitivity rules: Windows filesystems are typically case-insensitive by default, while Linux filesystems are typically case-sensitive.
- Permissions: the service or container account may lack read/write permissions for the directory.
- Working directory: relative paths are resolved from the process working directory, not necessarily the directory containing the JAR.
- Network paths: mapped drives on Windows may not exist in a service session or under another account.
- Symlinks and mounts: paths valid on a development machine may not exist inside a container or target host.

### 9.1. Using Path instead of concatenating path strings

In Java, use `Path` and `Files` when working with the filesystem:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

// Assume fileArgument is the value bound from the --file option.
Path outputPath = Path.of(fileArgument).toAbsolutePath().normalize();

if (outputPath.getParent() == null || !Files.isDirectory(outputPath.getParent())) {
    throw new IllegalArgumentException(
            "Output directory does not exist: " + outputPath.getParent());
}
~~~

Do not build paths manually by concatenating strings with `/` or `\`. The `Path` and `Paths` APIs handle paths according to the current OS filesystem.

### 9.2. Checking the working directory

You can display the working directory in a diagnostic command:

~~~java
@Command(name = "environment show-working-directory")
public String showWorkingDirectory() {
    return Path.of("").toAbsolutePath().normalize().toString();
}
~~~

If a command accepts relative paths, document clearly that paths are resolved from the working directory. When deploying services, containers, or scheduled tasks, set the working directory explicitly.

### 9.3. Testing files with spaces and Unicode

Create test files with representative names:

~~~text
report.csv
monthly report.csv
Báo cáo tháng 11.csv
data (final).csv
sales & tax.csv
~~~

Test each file in the target environment. Names with spaces, Vietnamese diacritics, parentheses, or special characters help uncover parsing and encoding bugs that simple filenames do not expose.

## 10. Verifying encoding, terminal, and output

Syntax can be valid while output displays incorrectly if the terminal and process do not share the same encoding or the font lacks required characters.

Verify:

- Which encoding the JVM uses when reading/writing files.
- Whether script files are saved in UTF-8 or another encoding.
- How the terminal supports and displays Vietnamese characters.
- Whether logs and output preserve Vietnamese diacritics.
- When redirecting output to a file, whether the file can be read back properly.
- Whether ANSI colors and control characters are supported by the terminal.

For example, a command may return:

~~~text
Report exported successfully: Báo cáo tháng 11.csv
~~~

Test the output in a real terminal, and also test output redirection if your deployment workflow uses it:

~~~powershell
java -jar 'C:\Apps\customer-cli.jar' *> .\run-output.txt
~~~

~~~bash
java -jar ./customer-cli.jar > ./run-output.txt 2>&1
~~~

Redirection syntax differs across shells. Read back the output file with the appropriate encoding to confirm the contents were actually written properly.

## 11. Verifying Spring Shell script files

Spring Shell includes the built-in `script` command to execute multiple commands from a file. According to Spring Shell 4.0.3 documentation, a script file contains one command per line and lines are executed sequentially. Lines starting with `//` serve as comments.

Example `setup-shell.txt`:

~~~text
// Prepare the working session
project select --name demo
config set --key output-format --value json
report export --file "reports/monthly report.csv"
~~~

At the Spring Shell prompt, invoke the script:

~~~text
shell:> script --file "C:/Apps/Customer CLI/scripts/setup-shell.txt"
~~~

On Linux or macOS:

~~~text
shell:> script --file "/opt/customer-cli/scripts/setup-shell.txt"
~~~

Distinguish Spring Shell script files from operating system script files:

| File type | Processed by | Contents |
|---|---|---|
| Spring Shell script, e.g. `.txt` | Spring Shell `script` command | Each line is a Spring Shell command |
| PowerShell script, `.ps1` | PowerShell | Java launch commands, variable setup, and process orchestration |
| Batch file, `.bat` or `.cmd` | `cmd.exe` | Commands for Windows Command Processor |
| Shell script, `.sh` | Bash or compatible shell | Java launch commands and Unix environment handling |

`.ps1`, `.cmd`, and `.sh` files have their own syntax. You cannot take the syntax of a Spring Shell script file and run it directly in Bash or PowerShell.

### 11.1. Checking script line endings and encoding

When running scripts across multiple operating systems, verify:

- The file is saved as UTF-8.
- Each command is on its own line.
- There are no unclosed quotes.
- There are no stray control characters at the end of lines.
- Paths inside the script exist on the target machine.
- Command order matches application state.
- The script does not rely on an implicit working directory.

For OS shell scripts on Linux, `.sh` files usually require LF line endings and appropriate execute permissions. This is an OS shell requirement; do not apply it mechanically to Spring Shell script files.

## 12. Testing the parser with ShellTestClient

Spring Shell 4.0.3 provides `ShellTestClient`, `ShellScreen`, and `ShellAssertions` to simulate a user sending commands and assert output.

Example:

~~~java
@ShellTest
@ContextConfiguration(classes = CustomerCliApplication.class)
class ReportCommandSyntaxTests {

    @Autowired
    private ShellTestClient client;

    @Test
    void shouldAcceptQuotedPathWithSpaces() throws Exception {
        ShellScreen screen = client.sendCommand(
                "report export --file 'Monthly Reports/sales.csv' --format json");

        ShellAssertions.assertThat(screen)
                .containsText("Monthly Reports/sales.csv");
        ShellAssertions.assertThat(screen)
                .containsText("format=json");
    }

    @Test
    void shouldAcceptOptionsInDifferentOrder() throws Exception {
        ShellScreen screen = client.sendCommand(
                "report export monthly --format=csv --file report.csv");

        ShellAssertions.assertThat(screen)
                .containsText("reportType=monthly");
        ShellAssertions.assertThat(screen)
                .containsText("format=csv");
    }
}
~~~

The test client sends strings directly into the shell parser and captures output. It verifies how Spring Shell interprets the command line, binds options/arguments, and executes the command.

This test does not launch PowerShell, `cmd.exe`, or Bash. Therefore, it does not verify that OS shells pass arguments accurately when starting the process.

### 12.1. Testing invalid commands

Add cases for missing options or wrong types:

~~~java
@Test
void shouldRejectUnknownCommand() {
    Assertions.assertThatThrownBy(() -> client.sendCommand("report unknown"))
            .isInstanceOf(CommandNotFoundException.class);
}
~~~

Validation and type conversion errors should be tested separately. For instance, passing a string to an option requiring an integer, omitting a required option, or passing an out-of-range value.

### 12.2. Testing a custom parser

If the application replaces `CommandParser`, tests must verify that the actual parser bean is used. The `CommandParser.parse(String)` API receives raw input and returns `ParsedInput`. You can write unit tests for custom rules, then use `ShellTestClient` for integration testing from input to command output.

## 13. Verifying how the Java process is launched

If another program invokes Spring Shell, check how that program passes arguments.

When using Java `ProcessBuilder`, pass each argument as a separate element:

~~~java
ProcessBuilder processBuilder = new ProcessBuilder(
        "java",
        "-jar",
        "C:/Apps/Customer CLI/customer-cli.jar"
);

processBuilder.directory(new File("C:/Apps/Customer CLI"));
Process process = processBuilder.start();
~~~

You do not need to manually add quotes around individual elements of the argument list. `ProcessBuilder` takes individual arguments and handles creating a platform-appropriate process invocation.

If intentionally invoking via a shell such as `cmd.exe /c` or `bash -lc`, the intermediate shell parses a single command string. Quote according to the chosen shell. Avoid adding an intermediate shell unless you actually need expansion, pipes, or redirection.

## 14. Environment verification matrix

Not every project needs to test every terminal combination. Choose a matrix matching the operating systems and how users actually run the application.

| Environment | How it is launched | Key test cases |
|---|---|---|
| Windows PowerShell 5.1 | `java -jar ...` from PowerShell | Paths with spaces, environment variables, nested quotes |
| PowerShell 7.x | `java -jar ...` from pwsh | Native argument passing, empty strings, quote characters |
| Windows cmd.exe | `java -jar ...` from Command Prompt | `%VAR%`, `&`/pipe characters, paths with spaces |
| Linux Bash | `java -jar ...` from Bash | Variable quoting, wildcards, command substitution, Unix paths |
| macOS terminal | `java -jar ...` from zsh or Bash | Paths, file permissions, encoding, and Java version |
| Container/SSH | Entrypoint command or remote shell | Working directory, environment, mounts, permissions, and non-interactive terminal |

For each environment, verify at least:

1. The application starts and displays the prompt.
2. Basic commands execute.
3. Multi-option commands work in both `--key=value` and `--key value` forms.
4. Values containing spaces remain intact.
5. File paths with spaces and Unicode open properly.
6. Boolean values and default values bind accurately.
7. Syntax errors display understandable messages.
8. Help commands and completion work in interactive terminals.
9. Spring Shell scripts execute in order.
10. Output and exit codes match how the application is invoked.

## 15. Diagnostic workflow when syntax behaves differently

When the same command works on one machine yet fails on another, gather information before modifying the parser.

### Step 1: Record the environment

Note:

- Operating system and version.
- Shell in use: PowerShell, `cmd.exe`, Bash, zsh, or another shell.
- PowerShell version if on Windows.
- Java version.
- Actual Spring Shell version in dependencies/package.
- Interactive terminal, SSH, container, or non-terminal process.
- Working directory and account running the application.

### Step 2: Confirm what the application receives

If a command receives wrong values, create a temporary diagnostic command or log bound values. Display each value with delimiters so leading/trailing spaces are visible:

~~~java
@Command(name = "debug show-arguments")
public String showArguments(
        @Option(longName = "value") String value) {
    return "value=[" + value + "], length=" + value.length();
}
~~~

Example output:

~~~text
value=[Monthly Reports/sales.csv], length=25
~~~

If the value is already wrong before reaching the command, determine whether the bug lies in the OS shell or the Spring Shell parser.

### Step 3: Isolate small test cases

Try sequentially:

~~~text
report export --file report.csv
report export --file "Monthly Reports/sales.csv"
report export --file "Báo cáo tháng 11.csv"
report export --format=json --file report.csv
report export --file report.csv --format json
~~~

Start with simple strings, then add spaces, Unicode, options, and paths. Do not change multiple factors in a single test run, as that makes isolating the cause difficult.

### Step 4: Inspect filesystem and permissions

If the command receives the right path yet cannot open the file, check:

- Does the file exist on the target machine?
- Which directory are relative paths resolved against?
- Does the application account have read/write permissions?
- Does the parent directory exist?
- Is the file locked by another process?
- Has the container or service mounted the right volume?

### Step 5: Compare parser and configuration

If only one Spring Shell version fails, check:

- Is the dependency the expected version?
- Is a custom `CommandParser` registered?
- Are different parsers or converters active per profile?
- Did option/argument metadata change?
- Is there a difference between the test classpath and the runtime package?

Do not add special-case handling for Windows or Bash before identifying which layer actually altered the input.

## 16. Common errors and solutions

| Symptom | Possible cause | Resolution direction |
|---|---|---|
| Java cannot find the JAR | OS shell split a path containing spaces | Quote the path in the launch command |
| Option value is split into multiple parts | Missing quotes where the active parser handles input | Quote the value per that layer's parser |
| Environment variable is not expanded | OS shell variable syntax typed inside the Spring Shell prompt | Read the variable in Java or pass the literal value |
| Bash passes multiple files instead of one wildcard | Pathname expansion ran before launching the process | Quote the wildcard if it must be passed literally |
| PowerShell passes quotes unexpectedly | Native argument-passing differences across versions | Check PowerShell 5.1/7.x and native invocation |
| cmd.exe executes the part after `&` | Control character was interpreted as an operator | Quote or escape per `cmd.exe` rules |
| File cannot be opened on Linux | Case difference or permissions | Verify exact filename and permissions |
| Relative path is wrong | Different working directory | Use absolute paths or set the working directory explicitly |
| Vietnamese text renders garbled | Encoding, code page, or terminal font | Check input/output encodings and terminal |
| Script stops partway through | One command failed or prior state was not ready | Check each line and execution order |
| Parser tests pass yet real environment fails | Tests do not run through the OS shell | Add smoke tests on the target OS/terminal |

## 17. Hands-on exercise: verifying an export command on Windows and Bash

Build a `report export` command accepting three options:

- `--file`: output file path.
- `--format`: `csv` or `json` format.
- `--dry-run`: boolean value for dry-run mode.

Complete these tasks:

1. Test the parser using `ShellTestClient` with a simple path.
2. Test a path containing spaces.
3. Test a filename containing Vietnamese characters.
4. Test both `--format=json` and `--format json`.
5. Launch the application from PowerShell and enter the command at the prompt.
6. Launch the application from `cmd.exe` and repeat the test cases.
7. Launch the application from Bash and repeat the test cases.
8. Run a Spring Shell script file containing multiple commands.
9. Run in a real deployment environment or container.
10. Compare bound values, output files, and error messages across environments.

Sample scenario:

~~~text
report export --file "Monthly Reports/sales.csv" --format csv --dry-run false
report export --file "Báo cáo tháng 11.csv" --format json --dry-run true
report export --format=json --file report.json --dry-run false
~~~

Record the operating system, terminal, Java version, Spring Shell version, input, output, and results. If a case fails in only one environment, pinpoint which processing layer differs before changing code.

## 18. Pre-release checklist

- [ ] Identified the active Spring Shell version and parser.
- [ ] Tested long option syntax, short option syntax, and option ordering.
- [ ] Tested boolean options with explicit values per version rules.
- [ ] Tested positional arguments and named options.
- [ ] Tested values containing spaces, quotes, and Unicode.
- [ ] Tested Windows and POSIX paths on the actual filesystems.
- [ ] Verified environment variables at both the OS shell layer and application layer.
- [ ] Tested special characters in PowerShell, `cmd.exe`, or Bash.
- [ ] Tested Spring Shell scripts and OS wrapper scripts separately.
- [ ] Checked line endings and encoding of script files.
- [ ] Verified working directory, access permissions, and volume mounts.
- [ ] Ran `ShellTestClient` to verify parser and output.
- [ ] Ran smoke tests on supported OSes/terminals.
- [ ] Verified output, logs, and exit codes in the target environment.
- [ ] Documented the environment and reproduction commands for errors.

## 19. Conclusion

Verifying Spring Shell syntax on Windows, Bash, and deployment environments requires clearly distinguishing the operating system shell, the Spring Shell parser, and the Java execution environment. PowerShell, `cmd.exe`, and Bash differ in quoting, variable expansion, and special-character handling. Once the user is at the Spring Shell prompt, the application's parser handles the command line.

Test the parser with `ShellTestClient`, verify process startup on each operating system, and then run smoke tests with real paths, encodings, permissions, and scripts. A layered approach locates the true root cause and ensures commands operate reliably wherever users run them.

## References

- [Spring Shell 4.0.3 Reference: Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.0.3 Reference: Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell 4.0.3 API: CommandParser](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html)
- [Spring Shell 4.0.3 Reference: Script command](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Microsoft Learn: about_Parsing (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing)
- [Microsoft Learn: about_Quoting_Rules (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_quoting_rules)
- [Microsoft Learn: cmd command](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd)
- [GNU Bash Reference Manual: Quoting](https://www.gnu.org/software/bash/manual/html_node/Quoting.html)
- [GNU Bash Reference Manual: Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html)
