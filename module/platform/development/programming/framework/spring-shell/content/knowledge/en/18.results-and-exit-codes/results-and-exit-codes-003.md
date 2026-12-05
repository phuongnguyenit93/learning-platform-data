# Exceptions Reported to the Terminal and Default Handling

A command can fail when reading a file, querying data, calling an external service, or processing input. If a command throws an exception and does not catch it itself, Spring Shell intercepts the error and displays a short message on the terminal. The default handling lets the user know the command failed without flooding the screen with the entire stack trace.

In Spring Shell 3.3, exceptions thrown inside a command are caught by the shell and rendered as a single-line message. The shell stores the most recent exception; the user can run the built-in `stacktrace` command to inspect the full cause details and nested causes. If the application needs friendlier messages, you can add `@ExceptionResolver` methods or register a `CommandExceptionResolver`.

Exception handling and exit codes are related, but they are not the same thing. The message displayed in the terminal helps the user understand the error; the exit code lets an external calling process know whether the command succeeded or failed. Exit codes are mainly meaningful when Spring Shell runs in non-interactive mode.

After this lesson, you will be able to:

- Understand how Spring Shell handles uncaught exceptions from commands.
- Distinguish a single-line error message from a full stack trace.
- Use the built-in `stacktrace` command to diagnose the most recent error.
- Write `@ExceptionResolver` methods for legacy command exceptions.
- Register a global or per-command `CommandExceptionResolver`.
- Understand resolver ordering and how unhandled exceptions are forwarded.
- Distinguish option-parsing errors from errors thrown inside command code.
- Understand default exit codes and choose appropriate exit codes for each error category.

> This lesson uses Spring Shell 3.3.x. Command examples use the legacy `@ShellComponent`, `@ShellMethod`, and `@ShellOption` model; resolver APIs are imported from the corresponding Spring Shell 3.3 packages.

## 1. What happens when a command throws an exception?

Suppose the `customer show` command queries a customer by ID. If the record is not found, the service throws `CustomerNotFoundException`. If the command does not catch this exception, the error passes up to Spring Shell's result-handling mechanism.

General flow:

~~~mermaid
flowchart TD
    A[User invokes command] --> B[Spring Shell parses input]
    B --> C[Execute command method]
    C --> D{Command completed?}
    D -->|Yes| E[Result handler displays result]
    D -->|No, exception thrown| F[Exception resolver chain]
    F --> G{Resolver handles it?}
    G -->|Yes| H[Return message and/or exit code]
    G -->|No| I[Shell default handling]
    I --> J[Display short error message]
    J --> K[Store most recent exception]
    K --> L[User runs stacktrace to inspect details]
~~~

Spring Shell can handle exceptions from command code as well as certain errors raised while parsing the command. Parser exceptions typically have their own default resolvers. Therefore, missing options, invalid data types, and business errors inside the method may flow through different handling branches.

## 2. Default terminal error message

When an exception occurs inside command code, Spring Shell catches the exception and displays a single-line message. The goal is to give a concise failure indicator so the user knows the command did not complete.

Example:

~~~java
@ShellComponent
public class CustomerCommands {

    @ShellMethod(key = "customer show", value = "Display customer by ID.")
    public String show(@ShellOption("--id") long id) {
        if (id <= 0) {
            throw new IllegalArgumentException("Customer ID must be greater than 0.");
        }
        return "Customer details #" + id;
    }
}
~~~

When invoked:

~~~text
shell:>customer show --id 0
~~~

Spring Shell displays a short error message instead of printing the entire stack trace. After displaying the error, the interactive session can continue accepting the next command. A single command failure does not automatically terminate the entire REPL.

A single-line message is suitable for common errors the user can fix themselves, such as an invalid value or a non-existent record. For complex technical errors, inspecting the cause and stack trace is necessary to locate where the failure originated.

### Do not confuse parser errors with business exceptions

For example, if `--id` expects an integer but the user enters `abc`, Spring Shell detects the error during option parsing or conversion before invoking the command method. The `show()` method is never executed.

~~~text
shell:>customer show --id abc
~~~

By contrast, if the user enters `--id 0`, the parser converts it to `long` successfully; the command method runs and throws `IllegalArgumentException`. This is an exception from command logic.

| Scenario | Stage | Example |
|---|---|---|
| Missing required option | Command parsing | Omitting `--id` |
| Invalid type format | Option conversion | `--id abc` when parameter is `long` |
| Business-invalid value | Command execution | `--id 0` |
| Data not found | Service/domain execution | Syntactically valid ID that does not exist |
| Infrastructure error | Service/I/O execution | Database timeout or unreadable file |

Distinguishing these stages helps you choose the right place to handle errors. Do not write `try/catch` inside a command to catch parser errors, because the method has not been called when the parser fails.

## 3. Viewing details with the stacktrace command

Spring Shell stores the most recent exception thrown in a command. When you need to inspect the full cause, run:

~~~text
shell:>stacktrace
~~~

The `stacktrace` command prints exception details to the console, including the stack trace and any nested causes. This is helpful when the single-line message only reports a high-level error while the root cause lies deeper.

Example exception chain:

~~~text
CustomerImportException
  caused by IllegalStateException
    caused by IOException
~~~

The short message might only show `CustomerImportException`. The stack trace lets you trace `IllegalStateException`, `IOException`, and the exact line of code that initially raised the error.

### When should you use stacktrace?

- When the short message is not enough to identify the cause.
- When the exception has nested causes.
- When you need to locate the class and line number where the error occurred.
- When reproducing a bug in development or testing environments.

In production environments, stack traces can expose file paths, internal class names, SQL, or configuration details. Only personnel authorized for diagnostics should view detailed traces. Do not include full stack traces in default messages shown to end users.

The `stacktrace` command displays the most recent exception retained by the shell in the current session. If the application has already exited in non-interactive mode, the user no longer has that shell session to invoke `stacktrace`; for investigation, rely on application logs or appropriate monitoring tools.

## 4. Handling exceptions with @ExceptionResolver

For commands registered via `@ShellComponent`, you can declare `@ExceptionResolver` methods in the same component to handle exceptions thrown by its command methods.

Example creating a custom exception:

~~~java
public class CustomerNotFoundException extends RuntimeException {

    public CustomerNotFoundException(long customerId) {
        super("Customer not found with ID " + customerId);
    }
}
~~~

Command and resolver:

~~~java
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.command.annotation.ExitCode;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @ShellMethod(key = "customer show", value = "Display customer by ID.")
    public String show(@ShellOption("--id") long id) {
        return customerService.findById(id)
                .map(Customer::toString)
                .orElseThrow(() -> new CustomerNotFoundException(id));
    }

    @ExceptionResolver
    @ExitCode(code = 4)
    public String handleCustomerNotFound(CustomerNotFoundException ex) {
        return ex.getMessage();
    }
}
~~~

The resolver accepts the exact exception type to handle and returns a `String`. Spring Shell displays that string on the terminal. `@ExitCode(code = 4)` sets the exit code for this exception-handling outcome in non-interactive mode.

If you do not need a custom exit code, you can omit `@ExitCode`; when a resolver returns `String`, the default exit code for this return type is `1`.

### Resolvers can match nested exceptions

The exception to handle can be the root exception thrown directly or a cause inside a wrapper exception. Spring Shell can search for a matching exception across cause levels.

When multiple resolver methods match, a root-level exception is normally prioritized over an exception appearing only as a cause. Spring Shell uses `ExceptionDepthComparator` to sort by exception depth. Declare specific exception types in resolver method parameters so matching stays unambiguous.

### Resolver return types

`@ExceptionResolver` supports three common return types:

| Return type | Meaning |
|---|---|
| `String` | String displayed on the shell; default exit code is `1` |
| `CommandHandlingResult` | Returns an explicit message and exit code |
| `void` | The resolver is considered to have handled the exception; default exit code is `0` |

Example returning `CommandHandlingResult`:

~~~java
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;

@ExceptionResolver
public CommandHandlingResult handleCustomerNotFound(
        CustomerNotFoundException ex) {
    return CommandHandlingResult.of(
            "Customer not found. Please check the ID.",
            4);
}
~~~

`CommandHandlingResult.of(message, exitCode)` lets you return both the message and exit code in one result. Use this when you want to express both the error content and the command status explicitly.

If a resolver returns `void`, it is treated as having completely handled the exception. It can also accept `Terminal` to write a message via JLine's writer:

~~~java
import java.io.PrintWriter;

import org.jline.terminal.Terminal;
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.command.annotation.ExitCode;

@ExceptionResolver
@ExitCode(code = 5)
public void handleStorageFailure(StorageUnavailableException ex,
                                 Terminal terminal) {
    PrintWriter writer = terminal.writer();
    writer.println("Storage service is currently unavailable.");
    writer.flush();
}
~~~

When writing directly through `Terminal`, use the writer provided by the framework and flush after writing. Do not close the terminal writer, because it is a shared resource for the shell session.

## 5. Shared CommandExceptionResolver

`@ExceptionResolver` works well for command methods inside a single `@ShellComponent`. If you need application-wide exception handling or shared handling for programmatically registered commands, you can implement the `CommandExceptionResolver` interface.

The resolver receives an exception and returns a `CommandHandlingResult`. If it does not handle that exception, return `null` to pass it to the next resolver:

~~~java
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.stereotype.Component;

@Component
public class DomainExceptionResolver implements CommandExceptionResolver {

    @Override
    public CommandHandlingResult resolve(Exception ex) {
        if (ex instanceof CustomerNotFoundException) {
            return CommandHandlingResult.of(
                    "Requested customer was not found.",
                    4);
        }

        if (ex instanceof StorageUnavailableException) {
            return CommandHandlingResult.of(
                    "Storage service is temporarily unavailable.",
                    5);
        }

        return null;
    }
}
~~~

When registered as a Spring bean, the resolver applies globally. If only a single programmatic command needs a dedicated resolver, add the following configuration to that command's builder:

~~~java
.withErrorHandling()
    .resolver(new CustomerExceptionResolver())
    .and()
~~~

Resolvers attached directly to a command run before global resolvers. Spring Shell's built-in resolvers also participate in the chain to handle common failures such as command parsing errors. Resolver order can be tuned with `@Order` or the `Ordered` interface, just like other Spring beans.

Do not write a resolver that catches every exception and returns a generic message. A resolver should only accept exceptions it understands and can translate into a meaningful result. Return `null` for exceptions outside its responsibility so subsequent resolvers get a chance to handle them.

## 6. Default handling mechanism and resolver ordering

When an exception is not yet handled, it travels up to `ResultHandlerService` and is then processed by the appropriate `ResultHandler`. The `CommandExceptionResolver` chain allows converting exceptions into a message and/or exit code in `CommandHandlingResult`.

Several default resolvers are registered to handle common errors during command parsing. These resolvers use a precedence order based on `CommandExceptionResolver.DEFAULT_PRECEDENCE`. You can use `@Order` or `Ordered` to place custom resolvers before or after default resolvers when truly needed.

| Stage | Component | Result |
|---|---|---|
| Option parsing | Parser and default parser resolvers | Syntax/conversion error message |
| Command execution | Command method or service | Result or exception |
| Exception handling | Per-command, global, and default resolvers | Message and/or exit code |
| Display | Result handler | Renders the handling result to the terminal |
| Diagnostics | Built-in `stacktrace` | Displays details of the most recent exception |

When using a custom resolver, decide which scope it should cover and whether it should process exceptions before default resolvers. An overly broad resolver can swallow helpful parser messages or obscure the real cause.

## 7. Default exit codes in non-interactive runs

An exit code is an integer returned to the calling environment after a command completes. Shell scripts, CI pipelines, schedulers, or parent processes can rely on this code to decide what to do next.

Spring Shell 3.3 has the following default behavior:

| Outcome | Default exit code |
|---|---:|
| Command option parsing error | `2` |
| General error while processing command | `1` |
| No error | `0` |

Exit codes are primarily meaningful in non-interactive mode. In the interactive shell, the user keeps entering commands after one command fails; the exit code does not indicate that the entire shell session has ended.

Example running the application:

~~~powershell
java -jar customer-shell.jar customer show --id abc
Write-Output $LASTEXITCODE
~~~

In the example above, the `--id` option requires a numeric type but receives `abc`, so the option parsing/conversion error has a default exit code of `2`. If the command runs and throws an unhandled general exception, the default exit code is `1`. If the command succeeds, the exit code is `0`.

On Bash or a Unix shell, you can check the exit code with:

~~~bash
java -jar customer-shell.jar customer show --id 42
echo $?
~~~

Do not use exit code `0` for an error merely because a resolver displayed a message. A resolver treated as having handled an exception can default to exit code `0` if the method returns `void`; if the command still failed in a business sense, set `@ExitCode` or return a `CommandHandlingResult` with a non-zero code.

## 8. Customizing exit codes

There are two common ways in Spring Shell 3.3:

- With annotation-based resolvers, use `@ExitCode` on the method or return a `CommandHandlingResult` with a specific code.
- With programmatic commands, configure exception-to-exit-code mappings on `CommandRegistration`.

In an existing programmatic command builder, add the mapping configuration:

~~~java
.withExitCode()
    .map(CustomerNotFoundException.class, 4)
    .map(StorageUnavailableException.class, 5)
    .and()
~~~

You can map using a function accepting `Throwable` when you need to determine the code dynamically from the exception. The `.withExitCode()` mapping is a `CommandRegistration` configuration; the Spring Shell 3.3 documentation does not provide the same mapping form in annotation-based registration. With legacy `@ExceptionResolver`, use `@ExitCode` or `CommandHandlingResult` to return the code for the handled case.

### Exceptions that carry their own exit code

Spring Shell integrates with Spring Boot's exit-code mechanism. You can use a custom exception implementing `ExitCodeGenerator` to supply the code:

~~~java
import org.springframework.boot.ExitCodeGenerator;

public class CustomerImportException extends RuntimeException
        implements ExitCodeGenerator {

    private final int exitCode;

    public CustomerImportException(String message, int exitCode) {
        super(message);
        this.exitCode = exitCode;
    }

    @Override
    public int getExitCode() {
        return exitCode;
    }
}
~~~

This approach fits when the exit code is part of the exception's contract and shared across multiple calling layers. If the exit code only makes sense for one specific command, configuring it in a resolver or `CommandRegistration` is usually easier to read.

## 9. Choosing where to handle exceptions

Not every exception needs to be caught at the same layer:

| Handling layer | When it fits |
|---|---|
| Service/domain | When technical errors must be translated into business errors or shared rules apply across multiple channels |
| `@ExceptionResolver` in `@ShellComponent` | When turning exceptions from a legacy command group into friendly messages |
| Global `CommandExceptionResolver` | When the same handling rules apply across many commands |
| Resolver in `CommandRegistration` | When only one programmatic command has dedicated error rules |
| Spring Shell default mechanism | When no custom formatting or exit code is needed |

For example, `CustomerNotFoundException` can be handled in the service layer so both REST APIs and CLI receive the same business error. If only terminal presentation needs to change, a shell-layer resolver can convert that exception into a message tailored for CLI users.

Avoid catching `Exception` in every command and returning `ex.getMessage()`. This makes infrastructure errors, programming bugs, and business errors look identical, and can discard useful causes and stack traces.

## 10. Writing good error messages for users

Error messages on the terminal should help users understand what happened and what they can do next. A good message typically includes:

- The affected entity or operation.
- The cause at a user-understandable level.
- The value to check or corrective action.
- A reference ID if they need to check logs or contact support.

Examples:

| Unhelpful message | Better message |
|---|---|
| `RuntimeException` | `Customer not found with ID 42.` |
| `Invalid input` | `Value for --limit must be between 1 and 100.` |
| `Access denied` | `Cannot read the input file. Check read permissions for the account running the application.` |
| `Database error` | `Cannot connect to the database. Try again later or contact an administrator if the problem persists.` |

Avoid exposing stack traces, SQL, tokens, passwords, connection strings, or internal details in default user-facing messages. Write technical details to controlled logs and provide a reference ID for tracing when needed.

## 11. Common pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| Only a single error line appears, no stack trace | This is Spring Shell's default behavior | Run `stacktrace` right after the error in an interactive session |
| `stacktrace` does not show the expected error | Another command threw an exception after the one you wanted to inspect | Run `stacktrace` immediately after the failing command |
| `@ExceptionResolver` is not invoked | Resolver is not inside the matching `@ShellComponent` or exception type does not match | Check component scanning, resolver parameters, and cause chain |
| Resolver receives wrapper exception instead of business exception | Business exception is in a nested cause | Declare the specific exception type and verify cause matching |
| Resolver handles errors outside its scope | Method parameter type is too broad | Accept only the specific exception types to handle; leave others to other resolvers |
| Message handled, but scripts still treat it as success | `void` resolver defaults to exit code `0` | Add `@ExitCode` or return `CommandHandlingResult` with a non-zero code |
| Option error returns an unexpected code | Error occurred in the parser before the command method was called | Check the parsing error category; default parsing exit code is `2` |
| Command fails yet returns code `0` | Exception was caught and turned into a normal result, or resolver returned `void` | Explicitly specify exit codes according to the command's contract |
| Custom resolver does not run before default resolvers | Resolver ordering follows precedence | Adjust `@Order` or `Ordered` after determining the required order |
| Stack trace contains internal data | Exception message/cause holds sensitive information | Restrict viewing access, sanitize messages, and manage logs |

## 12. Exception-handling checklist

- Identify whether the error originates in the parser, command method, service, or infrastructure.
- Let Spring Shell's default handling work when custom messages or exit codes are not needed.
- Use `stacktrace` to inspect details of the most recent exception in an interactive session.
- Use specific business exceptions rather than throwing generic `RuntimeException`.
- Use `@ExceptionResolver` for legacy command groups requiring custom messages.
- Use `CommandExceptionResolver` when handling is needed globally or programmatically.
- Return `null` from a global resolver if an exception is not its responsibility.
- Verify resolver ordering when multiple resolvers match.
- Set a non-zero exit code for failed commands in non-interactive mode.
- Never let error messages leak stack traces or sensitive data to end users.
- Log controlled details to support diagnostics.
- Test both displayed messages and actual process exit codes.

## 13. Hands-on exercise

Build a `customer import --file <path>` command and handle the following errors:

1. File does not exist: throw `ImportFileNotFoundException`.
2. File exists but has an invalid format: throw `InvalidImportFormatException`.
3. Database is unavailable: throw `StorageUnavailableException`.
4. Run once without custom resolvers and observe the default single-line message.
5. Run `stacktrace` to view the full exception and causes.
6. Add an `@ExceptionResolver` in `@ShellComponent` to handle `ImportFileNotFoundException`, returning a message guiding the user to fix the path and exit code `4`.
7. Add a global `CommandExceptionResolver` to handle `StorageUnavailableException`, returning a message and exit code `5`.
8. For exceptions other than those two, return `null` from the global resolver and verify default handling still applies.
9. Run the application in non-interactive mode and verify exit codes for parser errors, general errors, and success.
10. Confirm that terminal messages do not leak stack traces or database connection details.

Once finished, explain the differences between the default error message, stack trace, custom resolver output, and the exit code received by the parent process.

## References

- [Spring Shell 3.3 – Exception Handling](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/index.html): overview of exception handling and the scope of exit codes.
- [Spring Shell 3.3 – Stacktrace](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/stacktrace.html): single-line exception message and the command to view the most recent stack trace.
- [Spring Shell 3.3 – Exception Resolving](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/resolving.html): `CommandExceptionResolver` chain, `CommandHandlingResult`, and resolver ordering.
- [Spring Shell 3.3 – @ExceptionResolver](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/annotation.html): handling exceptions in `@ShellComponent`, return types, and `@ExitCode`.
- [Spring Shell 3.3 – Exit Code Mappings](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/mappings.html): default exit codes and exception mappings in `CommandRegistration`.
- [Spring Shell 3.3 – CommandHandlingResult API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandHandlingResult.html): handling result message and exit code.
- [Spring Boot – ExitCodeGenerator](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/ExitCodeGenerator.html): providing an exit code from an exception or application object.
