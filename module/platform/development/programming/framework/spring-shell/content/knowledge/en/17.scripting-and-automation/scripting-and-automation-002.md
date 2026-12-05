# Invoking Scripts Using the Syntax of Your Running Version

Spring Shell can run a sequence of commands stored in a file. This approach is suitable when you need to initialize test data, configure an environment, perform a repeated operational workflow, or run multiple steps from CI. A script file typically contains commands in execution order; the shell reads each line and passes it through the parser just as when a user types commands in the terminal.

The syntax for invoking a script changed between Spring Shell 3.x and 4.x. In 3.4.x, the built-in `script` command takes the file path as a positional argument. In 4.x, this command takes the path via the `--file` option. Spring Shell 4.0.4 also supports Spring resource references such as `classpath:` and `file:`. Beyond the `script` command in the REPL, both generations provide a way to run a file from startup arguments with the `@` prefix, though the runner mechanism and execution-mode configuration differ.

## How Is a Script File Structured?

A Spring Shell script is a text file containing commands that the application has registered. For example, `bootstrap.shell`:

```text
// Check the application before configuring
system status

// Create initial data
customer create --code CUS-100001 --name "Nguyen Van An"
customer create --code CUS-100002 --name "Tran Thi Binh"

// Review the data
customer list
```

Command lines are executed in the order they appear in the file. Lines starting with `//` are comments and are ignored. For data containing spaces, use quotes just as when typing directly in the shell. Command names, options, arguments, and values must match what the application has registered.

Some guidelines when writing scripts:

- Keep one complete command per line for readability and easier error diagnosis.
- Do not include prompts such as `shell:>` in the file; write only commands.
- Use `//` comments to explain the purpose of each group of commands.
- Use paths and option names that match the target execution environment.
- Do not write passwords, tokens, or secrets directly into script files if the file may be committed or shared.

Spring Shell 3.4.x supports line continuation when a line ends with a backslash `\`. For example:

```text
customer create --code CUS-100003 \
  --name "Le Minh Chau" \
  --note "Enterprise customer"
```

The Spring Shell 4.0.4 documentation describes script files with the rule of one command per line and `//` comments. To make scripts easy to port across versions, prefer writing each command on a single line and do not rely on line continuation without verifying the parser in your running version.

## Invoking a Script Inside the Interactive Shell

Once the shell has started and is displaying a prompt, users can invoke the built-in `script` command. The syntax of this command is an important difference between the two generations.

### Spring Shell 3.4.x: The Path Is a Positional Argument

In Spring Shell 3.4.x, the `script` command takes a local file as a positional argument:

```text
shell:> script ./scripts/bootstrap.shell
```

On Windows, for example:

```text
shell:> script "C:\work\spring-shell\scripts\bootstrap.shell"
```

Relative paths are resolved against the process working directory. You can use an absolute path when the script is invoked from different directories. Wrap the path in quotes if it contains spaces.

Do not write `script --file ...` using 4.x syntax when running 3.4.x. On the 3.4 branch, the command method takes a `File` parameter, so the path is passed directly as a positional argument.

### Spring Shell 4.x: Use the `--file` Option

In Spring Shell 4.x, the file is passed via a named option:

```text
shell:> script --file /absolute/path/to/bootstrap.shell
```

On Windows:

```text
shell:> script --file "C:\work\spring-shell\scripts\bootstrap.shell"
```

Spring Shell 4.0.3 documents absolute file paths. Starting in Spring Shell 4.0.4, the `--file` option also accepts Spring resource references:

```text
shell:> script --file classpath:scripts/bootstrap.shell
shell:> script --file file:/opt/my-app/scripts/bootstrap.shell
```

`classpath:` is suitable when the script is packaged with the application on the classpath, such as inside a JAR. `file:` references a file on the filesystem. When using resource references, make sure the resource is actually present in the artifact or the file path exists on the machine running the application.

Do not confuse `script --file ...` with the `@`-prefixed startup argument syntax for running a script. This is a command typed inside the REPL; users can invoke it after the shell has started and is interactive.

## Quick Comparison of `script` Syntax

| Version | Invocation in REPL | Documented path types supported |
| --- | --- | --- |
| Spring Shell 3.4.x | `script ./scripts/bootstrap.shell` | Local file |
| Spring Shell 4.0.0–4.0.3 | `script --file /absolute/path/bootstrap.shell` | Absolute filesystem path |
| Spring Shell 4.0.4+ | `script --file /absolute/path/bootstrap.shell` | Absolute path or `classpath:`/`file:` resource |

If you are unsure which version is running, run `version` in the shell or check the resolved dependency in Maven/Gradle. Do not rely on the Spring Boot version to guess the Spring Shell syntax, because the two dependencies can be upgraded independently.

## Running a Script at Application Startup with `@file`

In addition to entering the `script` command in the REPL, Spring Shell can read a script from process arguments. This invocation method is useful for batch jobs, CI, or automated tasks that do not need to open an interactive prompt. The file name is placed after the `@` character:

```text
@/absolute/path/to/bootstrap.shell
```

### Spring Shell 3.4.x: `ScriptShellRunner`

In 3.4.x, `ScriptShellRunner` inspects process arguments starting with `@`. If found, the runner reads the script file, executes the commands, and exits instead of opening the REPL.

Example configuration enabling the script runner in `application.yml`:

```yaml
spring:
  shell:
    script:
      enabled: true
```

Launching the JAR:

```bash
java -jar app.jar @/opt/my-app/scripts/bootstrap.shell
```

On Windows PowerShell, wrap the `@`-prefixed argument in quotes to pass the literal string to the Java process:

```powershell
java -jar app.jar '@C:\work\spring-shell\scripts\bootstrap.shell'
```

Starting in Spring Shell 3.3.x, how `ShellRunner` implementations are enabled changed compared to earlier releases. `spring.shell.script.enabled` is the property for `ScriptShellRunner`; do not assume this runner is always active just because the `script` command appears in `help`. If the application does not accept `@file` arguments, check the runner configuration and the exact 3.x version in use.

### Spring Shell 4.x: `NonInteractiveShellRunner`

In 4.x, `NonInteractiveShellRunner` handles both single commands and script files specified with the `@` prefix. For example:

```bash
java -jar app.jar @/opt/my-app/scripts/bootstrap.shell
```

On Windows PowerShell:

```powershell
java -jar app.jar '@C:\work\spring-shell\scripts\bootstrap.shell'
```

A key point to note is that Spring Shell 4 enables interactive mode by default, even when the process is launched with arguments. To have arguments processed in non-interactive mode, set:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

With that setting, `NonInteractiveShellRunner` can receive a command or script from startup arguments. This is an important difference when migrating an automation command from 3.x to 4.x: the `@file` syntax still exists, but the responsible runner and how execution mode is selected have changed.

### Distinguishing the Two Ways to Enable Scripts

Do not mix up the properties below:

| Property | Role | Relevant version |
| --- | --- | --- |
| `spring.shell.script.enabled` | Enables/disables `ScriptShellRunner` handling `@file` arguments | Spring Shell 3.x |
| `spring.shell.interactive.enabled` | Selects interactive shell or `NonInteractiveShellRunner` | Spring Shell 4.x; also present in 3.x runner configuration |
| `spring.shell.command.script.enabled` | Enables/disables the built-in `script` command in the REPL | Versions with the standard script command |

The `script` command in the REPL and the runner handling `@file` are two separate mechanisms. Disabling the `script` command does not mean disabling all ways of running scripts from startup arguments; conversely, enabling the `script` command does not automatically enable the `@file` runner.

## Running a Single Command vs. Running a Script File

In non-interactive mode, the application can execute one command from process arguments or read multiple commands from a file. Spring Shell 4 example:

First, configure the application in non-interactive mode in `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Then invoke a single command or a script file:

```bash
# Single command
java -jar app.jar customer list

# A script file containing multiple commands
java -jar app.jar @/opt/my-app/scripts/bootstrap.shell
```

A single command is suitable when a scheduler or CI only needs one operation. A script file is suitable when multiple steps need to run sequentially within a single shell startup. For long scripts, split them into files by purpose and clearly document the invocation order in the pipeline.

## Complete Example for Both Versions

Suppose you have the file `scripts/release-check.shell`:

```text
// Verify the application and data
system status
customer list

// Check order status
order list --status PAID --limit 20
```

Invoking in the REPL:

```text
# Spring Shell 3.4.x
script ./scripts/release-check.shell

# Spring Shell 4.x
script --file /absolute/path/to/scripts/release-check.shell
```

Invoking at application startup:

```bash
# Spring Shell 3.4.x: ScriptShellRunner must be enabled in configuration
java -jar app.jar @/opt/my-app/scripts/release-check.shell

# Spring Shell 4.x: application.yml has spring.shell.interactive.enabled=false
java -jar app.jar @/opt/my-app/scripts/release-check.shell
```

The two startup examples above use files on the filesystem. If you want to package the script inside a JAR, use `classpath:` with Spring Shell 4.0.4+'s `script --file` command; do not infer from that capability that the `@file` runner also accepts Spring resource references.

## Common Errors When Invoking Scripts

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| 3.4.x reports an unexpected/extra option for `script --file ...` | The 3.4.x command takes the file as a positional argument | Run `script ./path/file` |
| 4.x reports a missing option for `script ./path/file` | The 4.x command requires the `--file` option | Run `script --file /absolute/path/file` |
| File not found | Relative path resolved from an unexpected working directory | Use an absolute path or check the working directory |
| `classpath:` does not work in 4.0.3 | Classpath reference support was added in 4.0.4 | Upgrade to 4.0.4+ or use an absolute file path |
| `@file` does not trigger in 3.4.x | `ScriptShellRunner` is not enabled | Check `spring.shell.script.enabled=true` |
| 4.x opens the REPL instead of running arguments | Interactive mode is still enabled | Set `spring.shell.interactive.enabled=false` |
| File is read but commands do not run | Command names, options, or syntax in the file are invalid | Run each line in the REPL and fix according to `help` |
| Script works on dev machine but fails in CI | Working directory, file location, or permissions differ | Use deterministic paths and grant required permissions |
| Script does not run expected commands after an error | Continue/stop behavior can depend on the runner and error type | Test actual errors and define clear verification steps after each command |

## Testing Scripts Before Automation

Before putting a file into CI or a scheduler, test it in the exact Spring Shell version and deployment environment:

1. Confirm the `script` command appears in `help` if using the REPL.
2. Use the exact syntax for your major/minor version to invoke the file.
3. Check the working directory, absolute paths, file read permissions, and whether resources are packaged.
4. Confirm comments, blank lines, quotes, and multi-option command lines are handled properly by the parser.
5. Test a succeeding command, a command with invalid input, and a missing-file case.
6. If invoking from an automated process, verify both output and process exit code on the exact running version.
7. Re-run the script to determine whether operations are safe to repeat or need checks before creating/updating data.

Do not use production data or real secrets when testing an unverified script. If a script performs data-modifying operations, use a test environment and verify results before putting it on an automated schedule.

## Checklist for Choosing Version-Appropriate Syntax

- [ ] Identify the exact Spring Shell version in resolved dependencies.
- [ ] If using 3.4.x in the REPL, invoke `script <file>`.
- [ ] If using 4.x in the REPL, invoke `script --file <file>`.
- [ ] If using `classpath:` or `file:` with `--file`, confirm you are on 4.0.4+.
- [ ] If using `@file` in 3.4.x, enable `spring.shell.script.enabled`.
- [ ] If using `@file` in 4.x, set `spring.shell.interactive.enabled=false`.
- [ ] Distinguish runner properties from the property that enables/disables the `script` command.
- [ ] Test the file in the exact working directory, OS, and runtime environment.
- [ ] Verify results, errors, and exit codes before putting into CI/scheduler.

When invoking a script, first determine whether you are using the command inside the REPL or a runner accepting startup arguments. Then apply the corresponding syntax: `script <file>` for 3.4.x, `script --file <file>` for 4.x, and the appropriate runner configuration if using `@file`. This keeps scripts running consistently across development, deployment, and automation.

## References

- [Script Command – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Script Command – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/script.html)
- [Execution – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/execution.html)
- [Execution – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [NonInteractiveShellRunner API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [ScriptShellRunner API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/ScriptShellRunner.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
