# stacktrace in Legacy Branches vs. Debug Mode in 4.x

## 1. Why Inspect Stack Traces?

When a command throws an exception, users usually only need to know that the operation failed and a brief reason. For example: "Unable to connect to the server" or "Account A001 not found". This information suits operators, yet it is not enough for developers to determine where the error originated, which methods it passed through, or whether an underlying cause was wrapped inside.

A **stack trace** records the call chain of methods at the moment the exception occurred. It helps identify:

- The class and method that raised the error.
- The line of code to inspect.
- The calling classes leading up to the failure point.
- The `Caused by` chain if the current exception wraps another exception.

Spring Shell changed how stack traces are inspected between version 3.x and 4.x. In the 3.x line, the shell kept the most recent exception so users could run the `stacktrace` command when needed. Starting in 4.x, this command was removed and replaced by debug mode to print the stack trace immediately when an error occurs in an interactive session.

## 2. How It Works in Spring Shell 3.x

In Spring Shell 3.x, when command code throws an exception, the shell catches the exception and prints a brief message in the terminal. The framework stores the most recent exception so users can inspect details afterward with the built-in `stacktrace` command.

Example command intentionally raising an error:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class DiagnosticCommands {

    @ShellMethod(key = "demo fail", value = "Simulate an error to test stack trace")
    public String fail() {
        throw new IllegalStateException("Unable to read service configuration");
    }
}
~~~

When run in the interactive shell, the user may see a short message similar to:

~~~text
shell:>demo fail
Command failed: Unable to read service configuration
~~~

Then invoke:

~~~text
shell:>stacktrace
~~~

The shell prints the stack trace of the most recent exception, including call frames and nested causes if any. Exact wording of the initial error message depends on the result handler and version; the example above illustrates behavior, not a fixed output string.

The `stacktrace` command is designed for interactive mode. It displays the last exception recorded by the shell, so if a new error occurs before the user runs `stacktrace`, the details you wanted to inspect may already be overwritten by the newer error.

### Enabling or Disabling the stacktrace Command in 3.x

In a Spring Boot application using Spring Shell 3.x, the built-in command can be configured with a property:

~~~properties
spring.shell.command.stacktrace.enabled=true
~~~

To disable this command:

~~~properties
spring.shell.command.stacktrace.enabled=false
~~~

By default, auto-configuration registers the command if no replacement command is present and the property is not set to `false`. You can disable it when the application should not expose direct stack trace viewing inside the shell, though the development team still needs a proper diagnostic channel such as application logs.

## 3. Why Did Spring Shell 4.x Remove the stacktrace Command?

The `stacktrace` command in 3.x needed to hold the most recent exception in globally accessible state so the built-in command could read it later. That approach created shared mutable state and forced users to run a second command after hitting an error.

Spring Shell 4.x removed the `stacktrace` command and added **debug mode**. When debug mode is enabled, the shell prints the stack trace immediately when a command throws an error in interactive mode. Users no longer need to run a second command to retrieve details of the error that just occurred.

Here is the change in diagnostic experience:

| Spring Shell 3.x | Spring Shell 4.x |
|---|---|
| Shell prints a short message when a command fails. | In normal mode, the shell still aims for concise error messages. |
| Most recent exception is saved for later querying. | Debug mode prints the stack trace immediately at error time. |
| Users type `stacktrace` to view details. | Built-in `stacktrace` command no longer exists. |
| Command can be disabled via `spring.shell.command.stacktrace.enabled=false`. | Use `spring.shell.debug.enabled` to enable or disable stack trace printing in interactive mode. |

The Spring Shell 4.x migration guide notes that the old command was removed because it required global exception state; debug mode replaces it by printing the stack trace immediately when an error occurs.

## 4. Enabling Debug Mode in Spring Shell 4.x

The property used to enable debug mode is:

~~~properties
spring.shell.debug.enabled=true
~~~

Place it in `src/main/resources/application.properties` if every run using that configuration should print stack traces when commands fail in interactive mode.

When debug mode is enabled, an error can be displayed in an illustrative format like:

~~~text
shell:>demo fail
Command failed: Unable to read service configuration

java.lang.IllegalStateException: Unable to read service configuration
    at com.example.cli.DiagnosticCommands.fail(DiagnosticCommands.java:18)
    at ...
~~~

Exact frames depend on your code and runtime. If the exception has an underlying cause, the stack trace can also display `Caused by` sections.

To disable debug mode, set:

~~~properties
spring.shell.debug.enabled=false
~~~

There is no need to create a custom command or store exceptions in a global variable just to inspect stack traces afterward.

### Enable Debug Only in Development Environments

Do not enable detailed stack traces for every user in every environment. You can create an `application-debug.properties` file:

~~~properties
spring.shell.debug.enabled=true
~~~

When diagnostics are needed, activate the `debug` profile at application startup:

~~~bash
java -Dspring.profiles.active=debug -jar target/my-shell.jar
~~~

Or enable it via an environment variable using Spring Boot's relaxed binding rules:

~~~bash
SPRING_SHELL_DEBUG_ENABLED=true java -jar target/my-shell.jar
~~~

On PowerShell:

~~~powershell
$env:SPRING_SHELL_DEBUG_ENABLED = "true"
java -jar .\target\my-shell.jar
Remove-Item Env:SPRING_SHELL_DEBUG_ENABLED
~~~

The examples above use Spring Boot to load configuration. If a Spring Shell 4.x application does not use Spring Boot, supply the corresponding configuration to `SpringShellProperties` or configure the runner the way the application initializes itself; Boot's property binding does not appear automatically in a plain Spring application context.

## 5. What Scope Does Debug Mode Apply To?

Spring Shell 4.x documentation describes `spring.shell.debug.enabled=true` as a mode adding diagnostic output in **interactive mode** by printing the stack trace of command errors. Therefore, check the execution mode before concluding the property does not work.

Spring Shell 4.x distinguishes interactive shell and non-interactive execution. In a Spring Boot application, interactive mode is enabled by default; to run a command from process arguments and exit, configure `spring.shell.interactive.enabled=false`.

In non-interactive mode, there is no shell session for a user to type `stacktrace`. Spring Shell 4.x debug mode documentation specifically describes printing stack traces in interactive mode; do not extrapolate this property into a toggle controlling all error output of the non-interactive runner. For scripts, check the output, exit code, and logs of the exact runner/version you are using.

Example configuration to run a single command from process arguments:

~~~properties
spring.shell.interactive.enabled=false
~~~

Do not confuse this property with debug mode. `spring.shell.interactive.enabled` selects the runner and how the application accepts commands; `spring.shell.debug.enabled` controls printing stack trace details in the interactive shell's debug mode.

## 6. Debug Mode Is Not the DEBUG Logging Level

These two settings serve different purposes:

| Configuration | Effect |
|---|---|
| `spring.shell.debug.enabled=true` | Enables Spring Shell's debug mode to print stack traces when commands fail in interactive mode. |
| `logging.level.root=DEBUG` | Raises the log level of application loggers per logging configuration. |
| `logging.level.com.example=DEBUG` | Raises the log level for the specified application package. |

For example, setting the log level for an application package:

~~~properties
logging.level.com.example=DEBUG
~~~

This is not a direct substitute for `spring.shell.debug.enabled`. Conversely, enabling debug mode does not automatically switch every logger in the application to DEBUG level.

When diagnosing a bug, you may need both: a stack trace to inspect the call chain and logs at an appropriate level to understand data or state at each step. Configure each mechanism as needed, avoiding overly verbose logs when unnecessary.

## 7. Stack Traces vs. User-Facing Error Messages

Stack traces are helpful for developers, yet they are usually too long and expose internal details. Do not treat them as the default business error message for operators or end users.

For example, a command may let a typed business exception propagate out of the method:

~~~java
@Command(name = "account show", description = "Display account")
public String show(@Option(longName = "id", required = true) long id) {
    Account account = accountService.findById(id)
            .orElseThrow(() -> new AccountNotFoundException(id));
    return account.toDisplayString();
}
~~~

This is an illustrative command body; `Account`, `accountService`, and `AccountNotFoundException` are application types. Typed exceptions can be handled or mapped into appropriate messages and `ExitStatus` values. In real-world applications, distinguish expected errors from unexpected errors:

- Expected business errors, such as an account not found or an operation disallowed by state, should yield a clear message and appropriate exit code.
- Unexpected technical errors, such as `NullPointerException`, connection failures, or programming bugs, should be logged with their cause and stack trace for developers to investigate.
- Never place passwords, tokens, connection strings, personal data, or sensitive content into messages or logs without sound justification and proper safeguards.

In Spring Shell 4.x, exception mapping and `ExitStatus` help control command outcomes. Debug mode only adds diagnostic detail; it does not replace error classification, business exception handling, or exit code design for scripts.

## 8. What to Watch Out For When Upgrading from 3.x to 4.x

When upgrading, audit operational docs and scripts that invoke the `stacktrace` command:

1. Remove instructions telling users to run `stacktrace` after hitting an error, because that command no longer exists in 4.x.
2. Switch diagnostic configuration to `spring.shell.debug.enabled=true` when immediate stack traces are needed in interactive mode.
3. Only enable debug mode in development environments or during targeted investigations.
4. Review how the application handles exceptions, including messages, `ExitStatus`, and logs.
5. Test interactive and non-interactive modes separately because they present errors differently.
6. Update onboarding documentation and runbooks so outdated references to the `stacktrace` command are removed.

Do not try to re-create the legacy command solely to preserve old habits once the application moves to 4.x. If a special requirement demands querying a history of multiple exceptions, design a dedicated diagnostic mechanism with clear access controls, lifecycle, and retention policies.

## 9. Command Error Diagnostic Workflow

When a command fails, you can follow this sequence:

1. Read the short error message to identify the command and failure condition.
2. Confirm whether the running Spring Shell version is 3.x or 4.x.
3. With 3.x interactive, invoke `stacktrace` to inspect the most recent exception.
4. With 4.x interactive, enable `spring.shell.debug.enabled=true` and rerun the operation to receive the stack trace as soon as the error occurs.
5. Read the first frame belonging to an application package and trace upward through calling frames.
6. Find the deepest relevant `Caused by` section to pinpoint the root cause.
7. Cross-check against application logs, system state, and input data at the time of failure.
8. After investigating, turn off debug mode if no longer needed and retain processed logs per environment policy.

## Conclusion

Spring Shell 3.x stores the most recent exception and provides the `stacktrace` command so users can proactively inspect details after an error occurs. Spring Shell 4.x removes this command and replaces it with debug mode, enabled via `spring.shell.debug.enabled=true`, to print stack traces immediately when a command fails in interactive mode. When upgrading, update runbooks and diagnostic configuration; also keep developer stack traces separate from user-facing business messages, logging levels, and exit codes consumed by scripts.

## References

- [Spring Shell 3.4 – Stacktrace command](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/stacktrace.html)
- [Spring Shell 3.4 API – Stacktrace](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Stacktrace.html)
- [Spring Shell 3.4 API – Stacktrace.Command](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Stacktrace.Command.html)
- [Spring Shell 4.0.4 – Execution and Debug Mode](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell – v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
