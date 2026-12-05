# The script Command and Script File Execution Scope

Spring Shell lets you store multiple commands in a file and execute them sequentially. This is useful when preparing an environment, running a repeatable administrative workflow, or executing an automated sequence of actions. However, you must distinguish two ways to run a file: invoking the built-in `script --file` command inside a running shell, and passing `@file` when launching the application to use the non-interactive runner.

Both approaches read Spring Shell command lines, yet they have different entry points and session scopes. `script --file` runs inside the current shell session; `@file` asks the application to run the command file in non-interactive mode and then exit. Both use commands registered in the application, not a general-purpose OS shell language like Bash or PowerShell.

This lesson uses Spring Shell 4.0.4 syntax and documentation.

## 1. What Is a Spring Shell Script File?

A script file is a text file containing Spring Shell commands, one command per line. Spring Shell reads each line and executes them in the order they appear in the file. Comment lines starting with `//` are ignored.

Example `setup.shell`:

```text
// Prepare test environment
config set environment staging
remote connect --endpoint https://staging.example.com
user list --status ACTIVE
report export --format csv --output ./reports/active-users.csv
```

The `config`, `remote`, `user`, and `report` commands in the example are application-provided commands. Spring Shell does not generate these business commands automatically; they must be registered in `CommandRegistry` before the script invokes them.

A script file is not a Bash or PowerShell program. Each line is parsed using Spring Shell command syntax. Do not assume constructs such as `if`, `for`, environment variables, pipes (`|`), redirection (`>`), or OS commands will work inside the file. If you need conditional logic or loops, place that logic in a Java command/service or use an external orchestrator to invoke the application.

## 2. Running a File with the Built-In `script --file` Command

When already at the Spring Shell prompt, invoke the built-in `script` command with the `--file` option:

```text
shell:>script --file /absolute/path/to/setup.shell
```

`--file` specifies the script file location. Spring Shell 4.0.4 syntax accepts:

- An absolute filesystem path.
- A Spring resource reference such as `file:`.
- A classpath resource using `classpath:`.

Examples:

```text
script --file /opt/admin-cli/scripts/setup.shell
script --file file:/opt/admin-cli/scripts/setup.shell
script --file classpath:scripts/setup.shell
```

When using a classpath reference, the file must be packaged on the application's runtime classpath, such as `src/main/resources/scripts/setup.shell` in a Maven or Gradle project. This fits sample scripts bundled with the application and does not depend on the caller's current working directory.

For filesystem paths, supply an explicit path to avoid working directory confusion. If a path contains spaces, wrap the entire value in quotes per parser rules:

```text
script --file "/opt/admin cli/scripts/setup.shell"
```

Do not pass the filename as a bare positional argument. The current syntax is `script --file <location>`.

## 3. Contents and Execution Order

Spring Shell executes commands in line order within the file. Example:

```text
// Step 1: select environment
config set environment staging
// Step 2: authenticate with the system
remote login --profile staging
// Step 3: check status
remote status
// Step 4: export report
report export --format json --output ./reports/staging.json
```

Commands on later lines may depend on state created by earlier lines. Therefore, order operations according to the business sequence: configure first, connect or authenticate next, and then perform actions requiring that connection.

Comment lines start with `//`:

```text
// This is a comment line
user list
```

Do not substitute `//` with comment syntax from other languages such as `#` or `REM`; Spring Shell documentation specifies `//` as the comment marker in script files.

To reduce risk, each line should contain one complete command. For values with spaces, use quotes per command syntax:

```text
user create --name "Nguyen Minh An" --email an@example.com
```

If multiple actions are needed in one command, design the command to accept appropriate arguments/options instead of chaining multiple OS commands on the same line.

## 4. Execution Scope of `script --file`

The built-in `script --file` command is invoked from an active shell. It reads the file and dispatches each line through Spring Shell's parsing, lookup, and command execution pipeline. It does not spawn a new JVM, nor does it create a new Spring application context per line.

This has several consequences:

- Commands in the script share the current application's command registry.
- Commands continue using Spring beans already initialized in the current application context.
- Singleton beans remain the same instances; state updated by an earlier command can be read by a later command.
- Connections, in-memory configuration, and in-process state changes persist after the script finishes as long as the application keeps running.
- Side effects already written to the filesystem, database, or remote systems are not automatically rolled back simply because the script finishes or a later line fails.

For example, if `remote login` updates state on a singleton `RemoteSessionState`, the `remote status` command on the next line can read that updated state. It is the same application context and registry, not an isolated application session per script line.

A script does not create a single overarching transaction wrapping the entire file. If the first line updates the database successfully and the second line fails, the application does not automatically roll back the first line merely because both live in one file. If a workflow requires atomicity, implement transactions in the business service for a single operation or design explicit compensating steps.

## 5. Running a File with `@file` at Application Startup

Spring Shell 4 provides `NonInteractiveShellRunner` to execute commands without opening a prompt. This runner can accept a single command or a script file. To specify a file, prepend `@` to the filename in the startup arguments:

```bash
java -jar target/admin-cli.jar \
  --spring.shell.interactive.enabled=false \
  @/opt/admin-cli/scripts/setup.shell
```

In this example:

- `spring.shell.interactive.enabled=false` selects non-interactive mode.
- `@/opt/admin-cli/scripts/setup.shell` instructs the runner to read and execute the script file.
- The application runs commands in order from the file and then ends shell execution.

In Spring Shell 4, interactive mode is enabled by default. When the goal is automation and running a script from process arguments, explicitly configure `spring.shell.interactive.enabled=false` instead of assuming that merely passing command-line arguments makes the application exit after execution.

You can set the property in `application.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Then invoke:

```bash
java -jar target/admin-cli.jar @/opt/admin-cli/scripts/setup.shell
```

When using PowerShell or another OS shell, ensure the argument starting with `@` is passed verbatim to the JVM. If the outer shell interprets that character, quote the argument according to the outer shell's rules.

## 6. Comparing the Two Ways to Run Scripts

| Criterion | `script --file` | `@file` |
|---|---|---|
| Starting point | User invokes command at an open prompt | Caller passes the file at application startup |
| Runner/mode | Current interactive shell | `NonInteractiveShellRunner` |
| File specification | `--file` option | `@` prefix before the filename in process arguments |
| Resource reference | Supports filesystem path, `file:`, and `classpath:` in Spring Shell 4.0.4 | Runner API describes filenames prefixed with `@`; does not automatically apply `script --file` resource reference syntax |
| After completion | Returns to the current session's prompt | Completes the shell run and the application exits per process lifecycle |
| Best fit | User is working interactively and wants to run a command sequence | CI/CD, automation, batch tasks, or scheduled runs |

Both approaches share the command model and application context of the respective run. The main difference lies in how the session starts and finishes.

## 7. Packaging Scripts in the Classpath

Spring Shell 4.0.4 adds support for the built-in `script` command to accept classpath references. Place the file under `src/main/resources`:

```text
src/main/resources/
└── scripts/
    └── bootstrap.shell
```

Contents of `bootstrap.shell`:

```text
// Initialize default configuration
config set environment local
user list
```

After building the application, invoke at the prompt:

```text
script --file classpath:scripts/bootstrap.shell
```

Classpath files suit workflows distributed with the application. If operators need to edit contents without rebuilding the JAR, use an external filesystem file and pass a `file:` or absolute path.

Note: classpath reference support is documented in Spring Shell 4.0.4 release notes for the built-in `script` command. Do not infer that `@classpath:scripts/bootstrap.shell` is supported by `@file` syntax; use the exact mechanism documented for each runner.

## 8. Working Directory and Relative Paths

Relative paths depend on the process's working directory or how resources are resolved. Running the same JAR twice from two different directories can read two different files if relative filenames are used.

To avoid confusion:

1. Use absolute paths or explicit Spring resource references for `script --file`.
2. For commands inside the script that accept file paths, clarify which working directory those paths are resolved against.
3. In CI, set the working directory explicitly before running the JAR.
4. Do not assume the directory containing the JAR is also the working directory.
5. Log the resolved path when a command reads or writes a file.

For example, if a script contains:

```text
report export --output ./reports/daily.csv
```

The path `./reports/daily.csv` is resolved by the command relative to the working directory seen by the application. If it must always write to a fixed location, pass an absolute path or configure a root directory in the application.

## 9. Error Handling and Script Outcomes

A script file only defines the list and order of commands. Each command can still succeed, return a non-success `ExitStatus`, or throw an exception. Spring Shell provides `ExitStatusExceptionMapper` to map exceptions into appropriate codes and descriptions.

Do not assume that an error on one line always follows the same stop-or-continue policy across all configurations. Script documentation describes execution order without defining a single universal fail-fast policy for every error type. Verify the behavior of your exact version using a script that intentionally triggers an error in the middle.

For automation, design commands with clear outputs and statuses:

- Validate inputs before performing side effects.
- Return a meaningful `ExitStatus` for business success or failure.
- Map known exceptions to appropriate messages and exit statuses.
- Never swallow errors and return success if that step affects subsequent steps.
- Test the actual process exit code in CI, not just terminal text output.

Example mapper configuration that maps business errors to execution failures:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class DeploymentCommands {

    @Command(name = "deploy run", exitStatusExceptionMapper = "deploymentExitMapper")
    public String run() {
        // Perform deployment; throw an exception if business rules fail.
        return "Deployment completed";
    }
}

```

Register the mapper as a Spring bean and reference the bean by name in `@Command`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class ShellErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper deploymentExitMapper() {
        return exception -> new ExitStatus(
                20,
                "Unable to execute command: " + exception.getMessage());
    }
}
```

Code `20` in the example is an application convention; define a stable exit code table so external scripts can handle failures. Never include passwords, tokens, or secrets in error messages.

## 10. Designing Safe and Re-Runnable Scripts

A script can create data, update configuration, send requests, or delete resources. Before using it in production:

- **Identify the environment:** commands should require or clearly display the target environment.
- **Pre-checks:** verify permissions, connection state, and business preconditions before modifying data.
- **Minimize repeated side effects:** design idempotent commands if a workflow might be rerun after a failure.
- **Do not store secrets in files:** fetch tokens or passwords from a secret store or secure configuration mechanism.
- **Restrict permissions:** grant the process only the filesystem and service permissions it needs.
- **Record results:** log the running step, result, and task identifier; avoid logging sensitive data.
- **Have a recovery plan:** define how to handle a mid-script failure after earlier steps have already completed.

Do not place destructive commands such as deleting data or resetting environments into automated scripts without explicit target and permission checks. Consider adding a `plan` command or `--dry-run` option to preview planned actions before executing them for real.

## 11. Testing Scripts

Test both file contents and execution behavior:

1. **Verify command existence:** every command name in the file must be registered in the application.
2. **Verify ordering:** confirm dependent steps are ordered correctly.
3. **Verify parameters:** test values with spaces, required options, defaults, and data types.
4. **Verify comments:** use `//` and confirm comment lines are not executed as commands.
5. **Verify file sources:** test filesystem paths, `file:`, and `classpath:` with built-in `script`.
6. **Verify mid-script failures:** intentionally fail one command, observe subsequent lines, and record the exit status.
7. **Verify state:** confirm state beans are shared within the same run and external side effects are recorded properly.
8. **Verify automation:** run via `@file` in non-interactive mode, confirm the process exits and returns the expected exit code.
9. **Verify working directory:** run from a different directory to catch environment-dependent relative paths.

Do not run scripts only on a developer machine. Run them using the packaged JAR in a production-like environment with the expected configuration, permissions, and working directory.

## 12. Hands-on Exercise

Build a script to deploy a sample application to a staging environment. The application provides `config set`, `remote login`, `remote status`, `artifact verify`, and `deploy run` commands.

Perform the following:

1. Create `deploy-staging.shell` with one command per line.
2. Add `//` comments explaining the purpose of each step.
3. Order the configuration, login, artifact verification, and deployment steps.
4. Run the script with `script --file /absolute/path/to/deploy-staging.shell` in the interactive shell.
5. Place a copy of the sample script in `src/main/resources/scripts` and run it with `script --file classpath:scripts/deploy-staging.shell`.
6. Disable interactive mode and run the script via the `@file` argument when launching the JAR.
7. Intentionally make `artifact verify` fail, observe how your version handles subsequent lines and the exit code.
8. Rerun the script after fixing the error; confirm commands do not create duplicate data or unintended repeated deployments.
9. Run from a different working directory and check all input/output paths.

**Deliverables:** both invocation forms, file contents, command sequence log, failure test results and exit codes, plus notes on working directory and side effects.

## 13. Pre-Production Script Checklist

- [ ] Selected the right execution mode: `script --file` or `@file`.
- [ ] File contains Spring Shell commands, one command per line.
- [ ] Comments use `//`.
- [ ] All commands are registered in the application.
- [ ] File paths resolve unambiguously; classpath resources are packaged if using `classpath:`.
- [ ] Working directory is defined for relative paths inside commands.
- [ ] Understood that commands share the application context and bean state of the run.
- [ ] Defined how mid-script errors are handled and verified exit codes.
- [ ] Critical commands are safe to rerun or have compensating actions.
- [ ] No secrets are stored in scripts or logs.
- [ ] Tested with the packaged JAR and production-like configuration.

## References

- [Spring Shell Reference — Script](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Shell Reference — Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell API — `NonInteractiveShellRunner`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell Reference — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell Releases — v4.0.4](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
