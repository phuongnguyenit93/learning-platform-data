# Line Execution Order and Comment Rules

## 1. What Is a Script in Spring Shell?

A script is a text file containing multiple Spring Shell commands. Instead of typing each command in the terminal, users prepare the list of commands in advance and instruct the shell to read and execute that file. This approach fits repetitive tasks such as initializing data, checking status, configuring environments, or running a maintenance procedure.

A Spring Shell 4.x script follows basic rules:

- Each line contains one command.
- Commands are executed in the order they appear in the file, from top to bottom.
- A line starting with `//` is a comment line.
- Blank lines can be used to separate groups of commands in releases where blank-line handling has been fixed.

Example:

~~~text
// Prepare user data
user create --email=linh@example.com --role=ADMIN
user create --email=nam@example.com --role=USER

// Verify newly created data
user list
user show --id=1001
~~~

The shell reads lines in order. Therefore, the user creation commands run before the listing and detail commands. If a later command depends on the result of an earlier command, the order in the file must accurately reflect that dependency.

## 2. Two Ways to Run a Script File

Spring Shell 4.x supports two common ways to execute commands in a file. These two methods use different runners and suit different contexts.

| Execution method | Context | Syntax |
|---|---|---|
| Built-in `script` command | User is inside an interactive shell session | `script --file <path>` |
| Script via `NonInteractiveShellRunner` | Automated execution from terminal, scheduler, or CI | `java -jar ... @<path>` with interactive mode disabled |

Do not confuse the built-in `script` command with the `@` prefix of the non-interactive runner. Both accept a file containing commands, but the invocation style and process lifecycle differ.

## 3. Running a Script from an Interactive Session

Once the application has started and displays a prompt, use the built-in `script` command with the `--file` option.

Example with a file at an absolute path:

~~~text
shell:>script --file /opt/admin/scripts/maintenance.txt
~~~

On Windows, you can use an absolute filesystem path:

~~~text
shell:>script --file C:/admin/scripts/maintenance.txt
~~~

In Spring Shell 4.0.4, the `--file` option also accepts Spring resource references, such as `classpath:` or `file:`:

~~~text
shell:>script --file classpath:scripts/maintenance.txt
shell:>script --file file:/opt/admin/scripts/maintenance.txt
~~~

`classpath:` paths are useful when the script file is packaged with the application in resources. `file:` paths point to an external file. For files in the working directory or an operator-managed directory, choose an explicit path to avoid depending on the current working directory.

When the `script` command completes, the user remains in the interactive shell session and can continue typing other commands.

## 4. Running a Script in Non-Interactive Mode

When you want to run a command file from an OS script or CI pipeline, use `NonInteractiveShellRunner`. Spring Shell 4.x enables interactive mode by default, so you must set:

~~~properties
spring.shell.interactive.enabled=false
~~~

Then pass the file name prefixed with `@` to the process:

~~~bash
java -jar target/admin-cli.jar @/opt/admin/scripts/maintenance.txt
~~~

If the file is in the current working directory:

~~~bash
java -jar target/admin-cli.jar @maintenance.txt
~~~

`NonInteractiveShellRunner` reads the commands in the file, executes them, and then exits the application. This approach is appropriate when no prompt or further interactive input is needed after the script finishes.

You can set the property in `application.properties` or pass it via an environment variable:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false java -jar target/admin-cli.jar @maintenance.txt
~~~

If you pass `@maintenance.txt` but the application still starts in interactive mode, check the `spring.shell.interactive.enabled` setting. Spring Shell 4.x does not automatically switch to non-interactive mode just because the process receives command-line arguments.

## 5. Execution Order and Dependencies Between Commands

A script file is read from start to finish. An earlier command line is processed before a later one. Example:

~~~text
// Step 1: create user group
group create --name=operators

// Step 2: create account
user create --email=ops@example.com --role=OPERATOR

// Step 3: add account to group
group member add --group=operators --user=ops@example.com

// Step 4: verify result
group member list --group=operators
~~~

This sequence reflects dependency relationships: the group must exist before adding members; the account must exist before linking it to the group. If you swap the order of lines, a command may fail because the required resource has not been created yet.

Some organizational principles:

- Place preparation steps before steps that use the resources.
- Place verification steps after state-changing steps to confirm the result.
- Group commands with the same purpose into sections, using comment lines as headings.
- Do not rely on commands running in parallel; scripts are documented as executing sequentially line by line.
- For commands with side effects, consider re-runnability and avoid creating duplicate data.

A script only sequences command invocations. It does not automatically create a single shared transaction for the entire file. If the third command fails after the first two commands updated the database, earlier changes are not automatically rolled back simply because the script errored.

## 6. Comment Rules with `//`

In a script file for the built-in `script` command, a line is treated as a comment when it begins with two forward slashes `//`.

Example:

~~~text
// Seed baseline data
catalog seed --source=default

// Synchronize data
catalog sync --target=staging
~~~

Comment lines help break a script into readable sections. They are not commands and are not sent to the command parser for execution.

### Place Comments on Their Own Lines

The Spring Shell documentation describes comments by starting a line with `//`. Therefore, place comments on their own lines:

~~~text
// Export report after synchronization
report export --format=json
~~~

Do not rely on trailing comment syntax at the end of a command such as:

~~~text
report export --format=json // export report
~~~

This is not a comment form confirmed by the 4.x script documentation. The parser may treat the trailing part after the command as input tokens and cause the command to fail.

### Do Not Replace `//` with `#`

The Spring Shell 4.x documentation only describes comment lines starting with `//`. Do not assume that the `#` syntax from Bash, PowerShell, or YAML is also a valid comment in Spring Shell command files.

~~~text
// This is a comment in Spring Shell syntax
user list

# Do not use this syntax as a Spring Shell comment without custom handling
report run
~~~

If you need to share the same file across multiple tools, agree on a comment syntax supported by all tools or transform the file before passing it to Spring Shell.

## 7. Blank Lines and Spring Shell Versions

Blank lines can be used to separate command groups, making scripts easier to read. However, Spring Shell 4.0.1 had a bug where blank lines in a script could display the command list instead of being ignored.

Spring Shell 4.0.2 fixed the blank-line issue as well as a bug that caused scripts to stop when encountering a comment line. Therefore, when using comments and blank lines in scripts, use Spring Shell 4.0.2 or later; the examples in this lesson are verified against the 4.0.4 line.

Example layout:

~~~text
// Part 1: check environment
system status
database ping

// Part 2: update data
catalog sync --target=staging
cache clear

// Part 3: verify
catalog status
~~~

If your application is running 4.0.0 or 4.0.1, upgrade to an appropriate bugfix release before relying on comment lines or blank lines to structure scripts. Do not delete comment lines as a workaround if operators need them to understand the workflow.

## 8. One Command per Line and Formatting Long Commands

The Spring Shell 4.x documentation describes script files as having one command per line. Keep each command on one physical line so readers can easily pinpoint error locations and execution order.

Example:

~~~text
report export --type=monthly --from=2026-01-01 --to=2026-01-31 --format=json
~~~

If a command is long, arrange options in a readable order and use meaningful option names. Do not assume a trailing `\` at the end of a line provides line continuation in Spring Shell 4.x scripts; continuation syntax existed in older 3.x documentation but is not described in current 4.x script rules.

Values containing spaces must be placed in quotes according to parser syntax:

~~~text
user create --display-name="Nguyen Van An" --email=an@example.com
~~~

Do not break lines between an option name and its value. Check `help <command>` to confirm command syntax before putting a command into a shared script.

## 9. How Do Built-in `script` and `@file` Differ?

Both mechanisms use text files, but they serve different purposes:

| Criterion | `script --file` | `@file` |
|---|---|---|
| Invocation | Typed at the interactive prompt | Passed to the process at startup |
| Runner | Running interactive session | `NonInteractiveShellRunner` |
| Termination | Returns to prompt after running the script | Process exits after running the script |
| Path | Absolute path or Spring resource such as `classpath:` and `file:` | File name/path following the `@` prefix |
| Use case | Operator runs a batch of commands and continues working | CI, scheduler, or automation requiring no prompt |

For `script --file`, the 4.0.4 documentation explicitly specifies `//` comment lines and one command per line. The `NonInteractiveShellRunner` API describes running a script with the `@` prefix; if you need to rely on specific behavior for comments, blank lines, or mid-script errors in `@file`, test with the exact runner version being deployed rather than extrapolating details not separately specified by the runner API.

## 10. Error Handling in a Command Sequence

Line order does not imply atomicity. Each command may read or update state independently. If one command fails, changes already committed by earlier commands are not automatically undone.

The script documentation guarantees execution order, but does not fully specify a universal policy on whether every runner and every error type continues or stops on a failing line. Therefore, for critical workflows, verify error behavior through integration tests on your specific Spring Shell version.

Ways to reduce risk:

- Split long procedures into smaller phase-based scripts.
- Add status-check commands before and after update steps.
- Design commands to be safely re-runnable where appropriate (idempotent).
- Log the ID or outcome of each step so operators know how far execution progressed.
- In pipelines, check the process exit code and stop the pipeline when a mandatory step fails.
- Do not assume the entire script file runs inside one database transaction.

If a command performs an irreversible operation, such as sending notifications or deleting data, place confirmation and precondition checks before invoking that command.

## 11. Complete Script Example

Create `release-check.commands`:

~~~text
// 1. Confirm system readiness
system status
database ping

// 2. Validate the release to publish
release show --id=42
release validate --id=42

// 3. Export information for archiving
release export --id=42 --format=json

// 4. Confirm final status
release status --id=42
~~~

Run from an interactive session:

~~~text
shell:>script --file /opt/admin/scripts/release-check.commands
~~~

Or configure non-interactive mode and run from the terminal:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar target/admin-cli.jar @/opt/admin/scripts/release-check.commands
~~~

The commands are invoked in order from step 1 to step 4. If `release validate` depends on the output or checks of `release show`, placing it after the read command keeps the workflow easy to follow. If the validate step fails, confirm the runner's stop/continue policy via testing before using the script in a live environment.

## 12. Testing Execution Order and Comments

A script should be tested as part of your automation suite. You can create test commands that record invocation order or use mock services to verify operations happen in the exact sequence.

Cases to test:

1. Two consecutive commands are invoked in the order they appear in the file.
2. Comment lines starting with `//` do not invoke any command.
3. Blank lines do not trigger unintended commands on fixed versions.
4. Commands with options containing spaces are parsed properly when quoted.
5. Script files are resolved via absolute paths, `file:`, and `classpath:` when using built-in `script`.
6. `@file` scripts execute when `spring.shell.interactive.enabled=false`.
7. Errors in a command produce output and exit codes matching the application's policy.
8. Re-running the script does not create duplicate data or unexpected side effects.

Spring Shell 4.0.2 fixed bugs where scripts stopped at comment lines and mishandled blank lines. If tests for these cases fail, check the actual runtime dependency version, not only the version declared in the build file.

## Conclusion

Spring Shell 4.x scripts execute commands in the line order of the file. For the built-in `script` command, each line holds one command and comment lines start with `//`; Spring Shell 4.0.2 and later fixed comment and blank-line handling bugs from the earliest 4.0 releases. Users can run files from the prompt with `script --file` or run them automatically via `NonInteractiveShellRunner` with the `@` prefix. Keep syntax clear, test error behavior, and remember that command ordering does not create a single shared transaction for the entire script.

## References

- [Spring Shell 4.0.4 – Script command](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Shell 4.0.4 – NonInteractiveShellRunner API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell 4.0.4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.x – v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell – Releases and fixes in 4.0.2 and 4.0.4](https://github.com/spring-projects/spring-shell/releases)
