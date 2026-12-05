# Spring Shell Script Files and Command Language Limitations

Spring Shell provides the ability to read a file containing multiple commands and execute them sequentially. This approach is useful when you need to initialize data, set up an environment, run a repeated sequence of operations, or prepare a working session for operators.

A Spring Shell script file is a list of commands understood by Spring Shell itself. It uses the application's parser, option naming conventions, quoting rules, and command execution mechanism. This file is not a Bash script, a PowerShell script, or a general-purpose programming language. Constructs such as shell variables, `if`, `for`, `&&`, pipes, and redirection do not inherently have meaning inside a Spring Shell script file.

This lesson focuses on the built-in `script` command, the documented file syntax, and the limitations you need to know when automating. Differences are compared between Spring Shell 3.1.3 and Spring Shell 4.0.4.

## 1. What Is a Spring Shell Script File Used For?

A script file contains valid commands for a Spring Shell application. When running the file, the framework reads each line, parses it as a command, and executes them in order.

For example, an inventory management application has the following commands:

- `warehouse list`: view the list of warehouses.
- `product create`: create a product.
- `stock adjust`: adjust inventory levels.
- `stock report`: generate a report.

Instead of typing each command every time you need to prepare test data, you can save the sequence of operations into a file:

```text
// Check the version and warehouse list
version
warehouse list

// Create a sample product
product create --sku SKU-100 --name "Mechanical keyboard"

// Enter initial quantity
stock adjust --sku SKU-100 --warehouse HN --quantity 20

// View the result
stock show --sku SKU-100 --warehouse HN
```

Each command line is executed in the order it appears. The file can be reused in development, testing, or operational tasks if the commands and input data are appropriate.

## 2. The Built-in `script` Command

Spring Shell provides a built-in command named `script`. This command reads a local file and replays the commands found in it. You can run `help script` in the application to see the exact syntax for the version you are using.

In Spring Shell 3.1.x, the documentation describes `script` as accepting a local file as an argument. Common example:

```text
shell:>script --file /opt/inventory/setup.shell
```

In Spring Shell 4.0.4, the documentation specifies the `--file` option and supports absolute paths or Spring resource references:

```text
shell:>script --file /opt/inventory/setup.shell
shell:>script --file file:/opt/inventory/setup.shell
shell:>script --file classpath:scripts/setup.shell
```

`classpath:` is useful when the script file is packaged with the application, such as resources located in `src/main/resources/scripts/`. `file:` explicitly specifies a resource on the filesystem. Classpath reference support was added in Spring Shell 4.0.4; you should not assume this syntax is available in earlier 4.0.x releases.

If the path contains spaces, wrap the option value in quotes according to the parser of the running version:

```text
shell:>script --file "/opt/inventory/scripts/setup warehouse.shell"
```

## 3. Script File Structure and Syntax

The Spring Shell 4.0.4 documentation specifies that a script file contains one command per line and commands are executed in order. Comment lines start with `//`.

```text
// Step 1: check status
version
warehouse list

// Step 2: create data
product create --sku SKU-200 --name "Wireless mouse"
stock adjust --sku SKU-200 --warehouse HCM --quantity 15

// Step 3: verify data
stock show --sku SKU-200 --warehouse HCM
```

Principles to follow:

1. Keep each complete command on a single line so the file is readable and portable across versions.
2. Use `//` at the beginning of a line for notes. This is the comment form described in the Spring Shell documentation.
3. Use quotes around values containing spaces, such as `--name "Wireless mouse"`.
4. Use option names, aliases, and values exactly as declared by the commands in the application.
5. Place verification steps before or after data-modifying operations so operators can easily confirm the results.

Do not assume that `#`, `/* ... */`, or trailing comments at the end of a command line have the same meaning as `//` at the start of a line. Those forms are not part of the script syntax described by the Spring Shell documentation; when you need to add a note, use a separate line starting with `//`.

## 4. Comments and Line Continuation in Spring Shell 3.x

The Spring Shell 3.1.3 documentation explicitly states that lines starting with `//` are ignored and lines ending with a backslash `\` trigger line continuation. Continued lines are treated as a single long command.

Example `setup-3x.shell` file:

```text
// Create product and stock entry
product create --sku SKU-300 \
  --name "Office monitor" \
  --category DISPLAY

stock adjust --sku SKU-300 \
  --warehouse HN \
  --quantity 8
```

The parser joins continued lines into a single command before execution. The `\` character must be at the end of the line to indicate continuation. If this character appears as option data or part of a path, use appropriate quoting/escaping so it is not interpreted as a line continuation marker.

### 4.1. Differences When Moving to 4.x

The Spring Shell 4.0.4 script documentation describes one command per line and comments starting with `//`; it does not state a guarantee for line continuation with `\` as the 3.1.3 documentation does. Therefore, if a file needs to run on both 3.x and 4.x, write each command on a single complete line. If you want to use line continuation in a specific version, check directly with `help script` and test on the exact patch version before putting it into an operational workflow.

## 5. Quotes, Spaces, and the Parser

Content in a script file is parsed according to Spring Shell's command rules, similar to typing commands at the prompt. Quotes group multiple words into a single option value; the parser handles tokenization and passes values to the command.

Example:

```text
product create --sku SKU-400 --name "Oak office desk"
user note --username linh --text "Delivery schedule confirmed"
report export --format csv --output "/tmp/reports/stock november.csv"
```

You do not need to add quotes to every value. Use them only when a value contains spaces or characters that have special meaning to the parser. When you need to include quotes inside a string, test the escaping rules of the parser for your exact version and keep an example in your test suite.

File paths in a command file are also regular option values. They do not automatically become relative to the directory containing the script. If a command takes a relative path, resolution usually depends on the process working directory or the command's own logic; use absolute paths when consistent results are needed.

## 6. Script Files Are Not Bash or PowerShell

A Spring Shell script file only replays commands registered by the application. The parser is not an operating system shell and does not provide the full control structures of Bash, Zsh, or PowerShell.

| Common OS shell syntax | Meaning in Bash/PowerShell | In a Spring Shell script file |
|---|---|---|
| `$NAME` or `$env:NAME` | Read an environment variable | No shell variable interpolation mechanism supported by the script documentation |
| `if ...; then ...; fi` or `if (...) { ... }` | Conditional branching | Not a control structure of Spring Shell scripts |
| `for`, `while`, `foreach` | Loop operations | No built-in loops in the file syntax |
| `command1 && command2` | Run the next command after the previous succeeds | Not defined as a command chaining operator in Spring Shell files |
| `command1 | command2` | Pipe stdout to the stdin of the next process | Does not create a pipeline between Spring Shell commands |
| `command > output.txt` | Redirect stdout to a file | Does not write output to a file using OS redirection syntax |
| `$(command)` | Substitute a command with its output | No built-in command substitution |
| `# comment` | Comment in Bash/PowerShell | Use a line starting with `//` per Spring Shell syntax |

If you put these symbols into the file, the parser may treat them as tokens or data for the current command and report a parse error, command error, or parameter error. They do not invoke the operating system shell automatically.

The following example is Bash syntax, not a Spring Shell script file:

```bash
if [ "$ENVIRONMENT" = "test" ]; then
  java -jar inventory-shell.jar stock report --format csv > stock.csv
fi
```

In a Spring Shell script file, put only the commands:

```text
stock report --format csv
```

If you need conditions, loops, variables, pipes, or redirection, write an external Bash/PowerShell script to invoke the application in non-interactive mode, or implement a Java command that performs that workflow in a service/use case.

## 7. Running a File with `@file` in Non-Interactive Mode

Besides the built-in `script` command, Spring Shell also provides a way to instruct a runner to execute a file from process arguments using the `@` prefix.

### 7.1. Spring Shell 3.1.x

Spring Shell 3.1.x includes `ScriptShellRunner`. The API describes this runner as looking for process arguments starting with `@` and treating the remainder as a reference to a script file to run and then exit.

Example:

```bash
java -jar inventory-shell.jar @/opt/inventory/setup.shell
```

In Spring Shell 3.1.x, `InteractiveShellRunner`, `NonInteractiveShellRunner`, and `ScriptShellRunner` are configured separately. The `spring.shell.script.enabled` property controls the script runner; check the application configuration if `@file` is not being processed.

### 7.2. Spring Shell 4.x

Spring Shell 4 reorganizes the runners. `NonInteractiveShellRunner` can execute a single command or a script file specified by prefixing the file name with `@`. For the application to select non-interactive mode, set:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Then invoke:

```bash
java -jar inventory-shell.jar @/opt/inventory/setup.shell
```

In Spring Shell 4, interactive mode is enabled by default even when command-line arguments are present. Therefore, if you want `NonInteractiveShellRunner` to process a command or `@file`, explicitly configure non-interactive mode. `@file` is a runner input mechanism; it differs from starting the REPL and typing the built-in `script --file ...` command.

## 8. Distinguishing the Three Ways to Run a File

| Execution method | Context | Version and purpose |
|---|---|---|
| `script --file ...` at the prompt | Running REPL | Reads and replays a file from inside the shell; available in 3.x and 4.x |
| `java -jar app.jar @commands.shell` | Runner handling process arguments | 3.1.x uses `ScriptShellRunner`; 4.x uses `NonInteractiveShellRunner` in non-interactive mode |
| `bash setup.sh` or `pwsh setup.ps1` | Operating system shell | Runs the OS scripting language; can invoke the Spring Shell application multiple times |

These three methods can be used together in a workflow, but their file contents and syntax are not interchangeable. Put Spring Shell commands in `.shell` or `.txt` files; put OS control logic in `.sh` or `.ps1` files so readers immediately recognize the file type.

## 9. Limitations on Control Flow and State

A Spring Shell file executes a list of commands sequentially. The file syntax has no local variables, conditional expressions, loops, functions, imports, or mechanism to pass data between lines like a general-purpose scripting language.

For example, if you need to create multiple products with different codes, you cannot use a Bash `for` loop directly inside a `.shell` file. You can write each command explicitly:

```text
product create --sku SKU-501 --name "Product A"
product create --sku SKU-502 --name "Product B"
product create --sku SKU-503 --name "Product C"
```

If the list is large or changes frequently, create a command such as `product import --file products.csv` so the command reads data in Java, validates each row, and calls the service. This keeps data-processing logic inside the application, where it can be tested and errors handled more effectively.

A script file also does not create a single shared transaction across all commands. If the first command writes data and the next command fails, do not assume earlier changes are automatically rolled back. Design each command to be safe to re-run, verify state after each critical step, and use transactions in the service layer for business units that require atomicity.

The documentation describes sequential command execution order, but does not define a general contract for whole-file rollback or line-by-line `try/catch` syntax. For workflows requiring conditional error handling, implement orchestration logic in Java or in an OS shell script.

## 10. Common Errors When Running Scripts

| Symptom | Possible cause | How to resolve |
|---|---|---|
| File not found | Relative path resolved from a different working directory than expected | Use an absolute path or check the working directory |
| `script --file classpath:...` fails on older versions | Classpath resource support was added in 4.0.4 | Use a file path supported by your version or upgrade to 4.0.4+ |
| Command with spaces splits parameters | Value is not wrapped in quotes | Quote the value according to the Spring Shell parser |
| Long line splits into two commands in 4.x | Relying on line continuation documented explicitly only in 3.1.3 | Write each command on a single complete line or test on the exact patch version |
| `if`, `for`, or `$VAR` does not work | Using Bash/PowerShell syntax inside a Spring Shell file | Move control logic to `.sh`/`.ps1` or a Java command |
| `>` does not create an output file | The Spring Shell parser does not handle OS redirection | Use the OS shell or an `--output` option provided by the command |
| `@file` is not executed in 4.x | The application is still in interactive mode | Set `spring.shell.interactive.enabled=false` to select the non-interactive runner |
| Script stops or produces partial results | A command errored after earlier steps produced side effects | Inspect output per step, design idempotent commands, and handle errors in the service/runner |
| Comment lines cause errors on 4.0.0–4.0.1 | Early 4.x releases had bugs handling comments/empty lines in scripts | Use a newer bugfix release; Spring Shell 4.0.2 includes script-related fixes |

## 11. Designing Maintainable Script Files

**Name files by purpose.** Use names like `setup-demo-data.shell`, `verify-stock.shell`, or `prepare-test-environment.shell` instead of `script1.txt`.

**Add comments before each group of operations.** Use `//` so operators understand the purpose of the upcoming commands.

**Keep commands safe to re-run.** If a script creates data, use stable identifiers and design commands to detect existing data or report clear errors.

**Separate data from orchestration.** For long lists, use a business command's `--file` option to read CSV/JSON; do not copy hundreds of commands into a script file.

**Avoid writing secrets directly.** Do not store passwords, tokens, or access keys in script files committed to Git. Use appropriate configuration/secret mechanisms and ensure commands do not print sensitive values to output.

**Verify before running on real environments.** Read the entire file, confirm the active profile and endpoints, test on non-critical data, and only then run in environments with real impact.

## 12. Script File Testing Workflow

A script file should be tested as part of the application, not just visually inspected.

1. Confirm each command exists using `help` and `help <command>`.
2. Run each command individually to verify options, quoting, default values, and permissions.
3. Run the entire script in a test environment with recoverable data.
4. Check state after each data-writing step and identify which commands completed if an error occurs.
5. Re-run the script to evaluate idempotency and how the application handles duplicate data.
6. Separately test `script --file ...` inside the REPL and `@file` via the runner if the application supports both.
7. If supporting both 3.x and 4.x, maintain a single file using only common syntax: one command per line, `//` comments, and no reliance on line continuation.
8. If the script uses a `classpath:` resource, verify the file is actually packaged inside the built artifact.

You can test individual commands with `ShellTestClient` and test services with unit/integration tests. However, testing commands individually does not replace testing the whole file because ordering, data produced by earlier steps, and idempotency only surface when executed sequentially.

## 13. Hands-On Exercises

Suppose the application has the commands `warehouse list`, `product create`, `stock adjust`, and `stock show`.

1. Create a `prepare-stock.shell` file with `//` comments, a command to list warehouses, a command to create a product, and a command to adjust stock.
2. Run the file in the REPL using the built-in `script` command and verify the results.
3. Add a value with spaces such as `--name "Mechanical keyboard"` and confirm the parser preserves it as a single value.
4. On Spring Shell 3.1.x, continue a long command using `\` at the end of the line. Re-run to observe the result.
5. Use `@prepare-stock.shell` with the appropriate runner; on Spring Shell 4, enable non-interactive mode before invoking `@file`.
6. Try putting `if`, `for`, or `> output.txt` inside the `.shell` file. Explain why they are not processed like Bash syntax.
7. Write a separate Bash or PowerShell file to check an environment variable, invoke the Spring Shell application, and redirect output.
8. Run the script twice in a test environment and note which commands need to be designed as idempotent.

## 14. Summary

A Spring Shell script file is a list of commands read and executed sequentially by the Spring Shell parser. The documented form consists of one command per line and comments starting with `//`; Spring Shell 3.1.3 also documents line continuation with `\`. Spring Shell 4.0.4 supports the built-in `script --file` command with absolute paths, `file:`, and `classpath:` resources; the non-interactive runner can also accept a file via the `@file` argument.

The key limitation is that a `.shell` file is not Bash or PowerShell: it does not provide shell variables, conditionals, loops, pipelines, redirection, or command substitution. Use it to sequence Spring Shell commands. When you need control logic, large data file processing, or OS process coordination, move that part into a Java command or an appropriate OS shell script.

## References

- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — sections 4.8.5 Script and 10.2 Shell Runners.
- [Spring Shell 3.1.x Script API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/commands/Script.html) — built-in command that reads and executes commands from a file.
- [Spring Shell 3.1.x JLine package API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/jline/package-summary.html) — `ScriptShellRunner` handling arguments starting with `@`.
- [Spring Shell 4.0.4 Script Documentation](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html) — `--file` option, absolute paths, `file:` and `classpath:` resources, command-per-line, and comments.
- [Spring Shell 4.0.4 NonInteractiveShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html) — executing a single command or script file via the `@` prefix.
- [Spring Shell 4.0.4 Execution Documentation](https://docs.spring.io/spring-shell/reference/execution.html) — selecting interactive/non-interactive runners.
- [Spring Shell 4.x Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — runner and execution model changes when upgrading from 3.x to 4.x.
- [Spring Shell Releases](https://github.com/spring-projects/spring-shell/releases) — script bug fixes in Spring Shell 4.0.2 and classpath reference support in 4.0.4.
