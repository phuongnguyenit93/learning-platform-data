# Distinguishing OS Pipe and Redirection Operators from Spring Shell Syntax

When working with command-line applications, you often encounter symbols such as `|`, `>`, `>>`, `2>`, or `<`. These are familiar operators of operating system shells such as Bash, Zsh, PowerShell, or Command Prompt. They let you connect output between processes, write data to files, or read data from files.

Spring Shell also accepts a line of text, parses the command, options, and arguments, and invokes the handler method. However, in Spring Shell 3.1.x, command lines inside the REPL are processed by the Spring Shell/JLine parser. The Spring Shell 3.1.3 documentation describes parsing commands, quotes, escapes, and the `script` command; it does not define `|`, `>`, or `2>` as built-in pipeline/redirection operators in the REPL. Therefore, determine which shell is receiving the command line before using these symbols.

## 1. Two command-line processing layers

A Spring Shell application can be run from the operating system terminal or run in interactive mode. Both execution modes have different processing flows.

```mermaid
flowchart TD
    OS[Operating system terminal] -->|Launches process| APP[Spring Shell application]
    OS -->|Pipe and redirection| PROC[External process / file]
    APP --> REPL[Spring Shell REPL]
    REPL --> PARSER[Spring Shell / JLine parser]
    PARSER --> CMD[Command registration and option binding]
    CMD --> TARGET[Handler method or target]
    TARGET --> OUT[Application output]
    OUT --> OSOUT[Process stdout / stderr]
```

**The operating system shell** is the program a user opens before running the application. It is responsible for reading the entire command statement, handling operators, environment variables, and wildcards, launching processes, and connecting I/O streams.

**The Spring Shell REPL** is the interactive loop inside the Java process. Once the application has started and displays a prompt such as `shell:>`, subsequent lines are sent to Spring Shell's parser. The parser splits words, handles quotes/escapes, and resolves the command against the registry.

For example, when typing `java -jar inventory-shell.jar` in Bash or PowerShell, the operating system shell launches the Java process. Once the application displays `shell:>`, the user is interacting with Spring Shell. The same symbol can have different meanings depending on which layer is processing the command line.

## 2. The OS shell pipe `|`

A pipe connects the standard output (stdout) of the process on the left to the standard input (stdin) of the process on the right. The operating system shell creates this connection when launching the processes.

Example in Bash or Zsh:

```bash
java -jar inventory-shell.jar stock show --sku SKU-123 | grep SKU-123
```

In this example:

1. Bash launches the Spring Shell application in non-interactive mode with the `stock show` command.
2. The stdout output of the Java process is forwarded to the stdin of `grep`.
3. `grep` filters and prints only the lines containing `SKU-123`.

Equivalent example in PowerShell:

```powershell
java -jar .\inventory-shell.jar stock show --sku SKU-123 | Select-String 'SKU-123'
```

PowerShell also uses `|`, though PowerShell pipelines are designed around object streams; for native program output, PowerShell typically converts text lines into string values to pass downstream. Thus, pipeline details can differ from Bash even though the symbol looks the same.

### Pipe inside the Spring Shell REPL

Once at the Spring Shell prompt, the following line does not automatically create a pipeline between two commands:

```text
shell:>stock show --sku SKU-123 | grep SKU-123
```

In Spring Shell 3.1.x, `|` is not documented as a REPL pipe operator. The input line is processed as Spring Shell command input; the `|` symbol may become part of a token/argument or cause the command to report an error due to extra input. It does not ask the OS shell to launch `grep`.

If you need a pipeline, run the Spring Shell command in non-interactive mode from the OS terminal as shown above. If you need to pass the pipe character as data to a command, wrap the value in quotes according to the parser processing the line.

```text
shell:>stock search --filter "status=ACTIVE | region=HN"
```

In this example, `|` is part of the `--filter` value, not an operator connecting two processes.

## 3. Output redirection with `>` and `>>`

In OS shells, `>` redirects stdout into a file. If the file already exists, its previous contents are typically overwritten. `>>` appends stdout to the end of the file.

Bash example:

```bash
java -jar inventory-shell.jar stock show --sku SKU-123 > stock.txt
java -jar inventory-shell.jar stock show --sku SKU-456 >> stock.txt
```

PowerShell example:

```powershell
java -jar .\inventory-shell.jar stock show --sku SKU-123 > .\stock.txt
java -jar .\inventory-shell.jar stock show --sku SKU-456 >> .\stock.txt
```

In both cases, `>` and `>>` are handled by the operating system shell before the Java process runs. The application simply writes output to stdout as normal; the outer shell decides to write that stream to a file.

### Redirection inside the REPL

When entering the following line at the Spring Shell prompt:

```text
shell:>stock show --sku SKU-123 > stock.txt
```

Spring Shell 3.1.x does not interpret `>` as a request to write output to `stock.txt`. The symbol may be treated by the parser as a token/argument on the command line, leading to an error or being passed as data depending on the command signature. If you want a command to write a file itself, design an explicit option such as `--output` and use Java I/O in the handler.

```text
shell:>stock report --format csv --output "C:/reports/stock.csv"
```

In this design, `--output` is an application-defined option. The command is responsible for validating the path, write permissions, and file errors. Using `/` in Windows paths is a convenient way to avoid confusion with escape characters in some parsers.

## 4. Error redirection with `2>` and stream merging with `2>&1`

A standard process has three standard streams:

| Stream | File descriptor | Purpose |
|---|---:|---|
| stdin | `0` | Process input data |
| stdout | `1` | Normal output |
| stderr | `2` | Error and diagnostic messages |

In Bash, `2>` redirects stderr to a file:

```bash
java -jar inventory-shell.jar stock import --file stock.csv 2> import-errors.log
```

You can merge stderr into stdout and pipe both streams:

```bash
java -jar inventory-shell.jar stock import --file stock.csv 2>&1 | tee import-output.log
```

In PowerShell, you can redirect native process errors separately with `2>` and merge with `2>&1`:

```powershell
java -jar .\inventory-shell.jar stock import --file .\stock.csv 2> .\import-errors.log
java -jar .\inventory-shell.jar stock import --file .\stock.csv 2>&1 | Tee-Object .\import-output.log
```

These redirection operators only take effect in the OS shell. When entering `2>` into the Spring Shell REPL, Spring Shell does not automatically redirect command stderr to a file.

## 5. Reading data from a file with `<`

In Bash, `<` redirects file contents into the process's stdin:

```bash
java -jar inventory-shell.jar stock import < stock.csv
```

This example is only useful if the command or application is designed to read data from stdin. If the command requires a `--file` option, pass the path according to the command's contract:

```bash
java -jar inventory-shell.jar stock import --file stock.csv
```

PowerShell does not use `<` as an stdin redirection operator in the same way as Bash. Use an input mechanism suitable for PowerShell and native programs, or pass the path via an option. If Spring Shell needs to read a file, the clearest approach is usually to define a `--file` option and let the command read it using Java I/O.

## 6. Quotes and escapes: each layer has its own rules

When invoking the application from an OS terminal, quotes are handled first by the outer shell. If the application subsequently parses a command line inside the REPL, the Spring Shell/JLine parser applies its own rules.

Spring Shell 3.1.3 uses `ExtendedDefaultParser` from package `org.springframework.shell.jline`. This parser implements `org.jline.reader.Parser`; the API documentation notes that the default delimiter is whitespace, and the parser includes quote and escape recognition. Quotes group text containing spaces into a single token.

Examples in the Spring Shell REPL:

```text
shell:>report create --title "November Inventory Report"
shell:>report search --expression "status=ACTIVE | region=HN"
shell:>user note --text 'User said "goods received"'
```

In the second example, the pipe lies inside the option value. In the third example, outer single quotes preserve the double quotes inside the string.

When running from Bash, you can use single quotes to keep an expression containing a pipe intact:

```bash
java -jar inventory-shell.jar report search --expression 'status=ACTIVE | region=HN'
```

In PowerShell, single quotes are also appropriate for passing literal strings:

```powershell
java -jar .\inventory-shell.jar report search --expression 'status=ACTIVE | region=HN'
```

If you need to pass a string containing quotes of the same type as the outer quotes, use the escape rules of the layer processing the string. Do not assume Bash, PowerShell, and JLine escape syntax are completely identical.

## 7. Spring Shell `script` command vs. OS shell scripts

Spring Shell 3.1.3 provides a built-in `script` command to read a local file and execute each command sequentially. The file contents are processed as if typed in the REPL: lines starting with `//` are comments, and lines ending with `\` continue onto the next line.

Example contents of `inventory-setup.shell`:

```text
// Check application version
version

// Check inventory status
stock show --sku SKU-123

// Generate report
stock report --format csv
```

In Spring Shell, run `help script` to see the exact way to pass a file path in your version, then run the `script` command accordingly.

The file above is a list of Spring Shell commands. It is not a Bash script or PowerShell script. OS operators such as `|`, `>`, `&&`, environment variables, and wildcards do not automatically carry the same meaning in this file. When you need process orchestration, pipelines, and redirection, write an OS shell script and invoke the Spring Shell application in non-interactive mode.

Example Bash script `run-stock-report.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

java -jar inventory-shell.jar stock report --format csv > stock-report.csv
grep -i "SKU-123" stock-report.csv > selected-stock.txt
```

Example PowerShell script `run-stock-report.ps1`:

```powershell
$ErrorActionPreference = 'Stop'

java -jar .\inventory-shell.jar stock report --format csv > .\stock-report.csv
Get-Content .\stock-report.csv | Select-String 'SKU-123' | Set-Content .\selected-stock.txt
```

These scripts are interpreted by Bash or PowerShell. Spring Shell only receives the command and options passed to the Java process.

## 8. Choosing the right way to output files or pass data

There are three common approaches, each suited to a different layer of responsibility:

| Approach | Handled by? | When to use |
|---|---|---|
| `command ... > file.txt` | OS shell | You want to save all stdout of a single non-interactive run |
| `command ... 2> errors.log` | OS shell | You want to separate process error messages from normal output |
| `command --output file.csv` | Spring Shell command and Java I/O | You want the application to format, validate, and write the file per business rules |
| Spring Shell built-in `script` | Spring Shell | You want to replay commands sequentially inside the REPL |
| `.sh` or `.ps1` | OS shell | You want to combine multiple processes, pipes, conditionals, variables, and redirection |

For example, if a report export command must guarantee CSV formatting, check write permissions, and write metadata into the file, an `--output` option is a clearer interface. If you only need to save whatever output the command prints, OS shell stdout redirection is sufficient.

## 9. Keeping stdout clean when using pipelines

When a command's output is piped into `grep`, `jq`, `Select-String`, or another process, every line written to stdout can become input for the downstream process. If Spring Boot startup logs, banners, debug messages, or diagnostics mix with the data, the pipeline can produce wrong results.

Spring Shell 3.1.3 notes that default console logging can interfere with command output. You can configure logging to a file:

```yaml
logging:
  file:
    name: inventory-shell.log
```

Or disable the console log pattern if the application needs stdout dedicated exclusively to command data:

```yaml
logging:
  pattern:
    console:
```

Choose the approach suited to your deployment environment and make sure errors are still logged somewhere inspectable. For commands used in pipelines, return a stable format such as CSV or JSON and avoid printing extra greetings, progress text, or non-data messages.

## 10. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `grep` or `Select-String` does not run when entered after `shell:>` | You are in the Spring Shell REPL, not the OS shell | Run the command non-interactively from an external terminal |
| `stock.txt` is not created when typing `> stock.txt` in the REPL | Spring Shell 3.1.x does not use `>` as a built-in redirection operator | Use `>` in the OS terminal or an `--output` option supported by the command |
| Command reports extra arguments after `|` | Spring Shell parser interprets the line as command input | Remove the operator from the REPL or place the pipe inside a quoted string if it is data |
| Option value is split into multiple parts | String containing spaces was not quoted | Use quotes matching the shell/parser handling the line |
| Pipeline receives both logs and data | Console logs mix with command stdout | Write logs to a file or configure console logging appropriately |
| Script fails on lines containing `>` or `|` | Treating a Spring Shell command file as an OS shell script | Use built-in `script` for Spring Shell commands; use `.sh`/`.ps1` for pipelines and redirection |
| Windows path loses `\` characters | Escape characters were processed by the parser | Try `/` in paths or escape according to the active parser |

## 11. Layer-by-layer troubleshooting workflow

When a command with pipes or redirection fails to work, check in order:

1. **Identify the current prompt.** If you see `PS>` or a Bash prompt, you are in the OS shell. If you see `shell:>`, you are in the Spring Shell REPL.
2. **Identify which process receives the command line.** Commands typed before starting the Java application are parsed by the OS shell; lines typed after the Spring Shell prompt are processed by the application's parser.
3. **Check whether the command runs non-interactively.** For example, `java -jar inventory-shell.jar stock show --sku SKU-123` executes one command and exits according to the execution mode.
4. **Check quotes and escapes.** If values contain spaces, pipes, or quotes, determine at which stage the outer shell and inner parser process the string.
5. **Inspect stdout/stderr.** Test the command without pipes, redirect each stream separately, and inspect file contents.
6. **Verify the right script type.** Spring Shell command files contain only Spring Shell commands; `.sh` or `.ps1` files use the respective OS shell syntax.

## 12. Hands-on exercise

Suppose an application has a `stock report --format csv` command that outputs an inventory list.

1. Run the command from Bash and redirect stdout into `stock.csv` using `>`.
2. Use `grep` to filter lines containing `SKU-123` and write the result to `selected-stock.csv`.
3. Run an import command from PowerShell and redirect stderr into `import-errors.log` using `2>`.
4. Open the Spring Shell REPL and try `stock report --format csv > stock.csv`. Observe the result, then explain why `>` does not perform redirection like in an OS terminal.
5. Write a Spring Shell command file containing `version`, `stock show`, and `stock report`, then run it with built-in `script` per your version's help.
6. Write a Bash or PowerShell script to invoke the command non-interactively, save output, and filter results with a pipe.

## 13. Summary

`|`, `>`, `>>`, `2>`, and `<` are operating system shell operators. They connect processes and data streams when an outer shell launches an application. Spring Shell 3.1.x has its own REPL, its own parser, and the `script` command for replaying commands; do not assume Bash or PowerShell pipeline/redirection operators work at the `shell:>` prompt.

Use pipes and redirection when running Spring Shell commands non-interactively from the OS terminal. Use quotes when you need to preserve values containing spaces or special characters. If you want a command to write a file itself, design an option like `--output` and handle it with Java I/O. When you need to automate multiple commands inside the REPL, use Spring Shell's `script`; when you need pipelines, conditionals, and redirection across processes, use a Bash or PowerShell script.

## References

- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — sections 1, 2.1, 4.8.5 Script, 4.9 Writing, chapter 5 Options, 10 Execution, and Appendix A.2 Command Parser.
- [ExtendedDefaultParser API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/jline/ExtendedDefaultParser.html) — Spring Shell's JLine-based parser handling delimiters, quotes, and escapes.
- [JLine 3 API Overview](https://jline.org/versions/3.x/docs/api/overview/) — roles of `LineReader`, `Parser`, and `ParsedLine`.
- [Bash Reference Manual: Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html) — how Bash connects stdout and stdin between commands.
- [Bash Reference Manual: Redirections](https://www.gnu.org/software/bash/manual/html_node/Redirections.html) — redirecting stdin, stdout, and stderr.
- [Microsoft PowerShell: about_Redirection](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_redirection) — redirection operators and streams in PowerShell.
- [Microsoft PowerShell: about_Pipelines](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_pipelines) — how PowerShell pipelines pass data between commands.
