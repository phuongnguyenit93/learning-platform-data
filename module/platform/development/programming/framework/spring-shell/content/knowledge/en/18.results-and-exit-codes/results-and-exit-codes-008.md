# Global Error Handling Scope vs. Per-Command Handling

When a Spring Shell command throws an exception, the application must decide how to turn that error into an understandable message and an appropriate exit status. Some errors appear across many commands, such as service connection failures or authentication errors; others only make sense for a single operation, such as a missing report to export. Placing handlers at the right scope lets you reuse shared rules while preserving each command's specific context.

Spring Shell provides exception-handling mechanisms at both the shell-wide and command-specific scopes. The concrete APIs changed between 3.x and 4.x: the 3.x line uses **CommandExceptionResolver** and **CommandHandlingResult**; the 4.x line uses **ExitStatusExceptionMapper** and **ExitStatus**. Determine your version before applying the examples.

## 1. Choosing scope based on where the rule applies

A global handler fits rules that apply across the whole application:

- Translating infrastructure exceptions into uniform messages.
- Hiding internal details and returning a default error code.
- Logging or attaching correlation IDs for unhandled errors.
- Applying consistent exit status conventions across many commands.

A dedicated handler fits when one command needs to interpret an exception in context:

- **report export** turns **ReportNotFoundException** into "Report to export was not found".
- **user delete** turns **UserInUseException** into a message explaining that the account still has dependent resources.
- **backup restore** explains snapshot version mismatches or checksum errors in terms of the recovery workflow.

| Criterion | Global handler | Per-command handler |
| --- | --- | --- |
| Scope | Many or all commands in the shell | One command or a group of related commands |
| Goal | Uniform error rules, fallback | Messages and codes tailored to the command's business logic |
| Examples | External service errors, general auth errors, unexpected failures | Report not found, account still referenced |
| Risk if misused | May hide command-specific context | Code duplication and inconsistent handling |
| Application order | Typically a fallback after narrower rules | Can take precedence before global handlers |

Do not funnel every exception into one global handler that returns a single generic message. Users then cannot tell whether to fix input, check permissions, retry, or contact an administrator. Likewise, do not duplicate the same infrastructure error handling across every command.

## 2. Classifying exceptions before writing handlers

Identify what kind of problem each exception represents:

| Category | Examples | Typically appropriate handling |
| --- | --- | --- |
| Syntax and input conversion | Missing option, unparseable number, invalid enum value | Let the parser/default resolver report a command usage error; preserve usage error code |
| Data validation | Value outside allowed range or constraint violation | State the field and valid constraint; ask the user to fix input |
| Business rules | Account does not exist, state does not allow deletion | Specific business message; do not blindly retry |
| Potentially transient infrastructure | Timeout, remote service temporarily down, connection error | Service message and retry guidance; retry only when the operation is safe |
| Access permissions | Lacking permission to read or update a resource | Operation denied message; do not leak sensitive details |
| Programming or unexpected bugs | Null dereference, broken invariant | Generic error code, log full stack trace server-side, and provide a correlation ID |

Use dedicated typed exceptions for business errors instead of matching message strings. Exception types remain stable even when message text is translated or reworded.

Example exceptions:

```java
public class ReportNotFoundException extends RuntimeException {
    public ReportNotFoundException(String reportId) {
        super("Report not found: " + reportId);
    }
}

public class RemoteServiceUnavailableException extends RuntimeException {
    public RemoteServiceUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

An exception's message may contain technical details meant for logs, so handlers should build user-facing messages from the exception type and safe fields. Avoid printing sensitive data, tokens, queries, or internal file paths directly to the terminal.

## 3. Global handling mechanism in Spring Shell 3.x

In Spring Shell 3.x's command registration model, **CommandExceptionResolver** is a functional interface accepting an **Exception** and returning a **CommandHandlingResult**. The result can carry both a message and an exit code. A resolver can be registered as a Spring bean for global use or attached to a specific **CommandRegistration**.

A global resolver can be written as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;

@Configuration
public class ShellErrorConfiguration {

    @Bean
    @Order(100)
    CommandExceptionResolver commonExceptionResolver() {
        return exception -> {
            if (exception instanceof RemoteServiceUnavailableException) {
                return CommandHandlingResult.of(
                        "Service is currently unavailable. Please try again later.",
                        4
                );
            }
            return null;
        };
    }
}
```

The **resolve** method returns **null** when the resolver does not handle that exception. Spring Shell continues down the resolver chain, letting another handler or default handling decide the outcome. Once an exception is recognized, the resolver returns a **CommandHandlingResult** supplying the message and exit code.

Spring Shell's default resolvers handle common errors, including command parsing errors. You can use **@Order** or **Ordered** to control the relative order of custom resolvers against others. Do not create a global resolver that catches every **Exception** and always returns a result; doing so blocks specialized resolvers and default handling from running.

## 4. Attaching a dedicated resolver to a command in Spring Shell 3.x

If only one command needs specialized handling, attach a resolver directly to **CommandRegistration**:

```java
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.CommandRegistration;

CommandExceptionResolver exportResolver = exception -> {
    if (exception instanceof ReportNotFoundException) {
        return CommandHandlingResult.of(
                "Report not found. Check the report ID and try again.",
                3
        );
    }
    return null;
};

CommandRegistration exportCommand = CommandRegistration.builder()
        .command("report export")
        .withErrorHandling()
            .resolver(exportResolver)
            .and()
        .build();
```

This snippet focuses on illustrating the error-handling configuration; when completing the command, add options, descriptions, and the executor per your application's logic.

In Spring Shell 3.x's processing chain, command-attached resolvers are evaluated before global resolvers. Thus, the command can handle **ReportNotFoundException** with an appropriate message; if the exception falls outside its scope, the resolver returns **null** so global rules can continue processing.

This model is useful when an exception only makes sense for one command, or when a command needs a dedicated error code for an automation caller. Do not attach the same resolver to every command if it only holds general infrastructure rules; register it as a shell-wide bean instead.

## 5. Using @ExceptionResolver in the 3.x annotation model

In the legacy model using **@ShellComponent** and **@ShellMethod**, you can declare **@ExceptionResolver** methods inside the component containing the commands. These methods handle exceptions thrown by command methods in that component:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;

@ShellComponent
public class ReportCommands {

    @ShellMethod(key = "report export", value = "Export a report.")
    public String export(String reportId) {
        return reportService.export(reportId);
    }

    @ExceptionResolver
    CommandHandlingResult handleMissingReport(ReportNotFoundException ex) {
        return CommandHandlingResult.of(
                "Report to export was not found.",
                3
        );
    }
}
```

**@ExceptionResolver** can restrict exception types via the annotation value or infer them from the method parameter type. Declare a specific exception type in the parameter so Spring Shell picks the right handler. When multiple handlers match, the exception closest to the thrown type normally takes precedence; nested causes can also be considered.

The scope of this annotated method is the corresponding command component. If you want shared exception handling across multiple components, use 3.x's shell-wide resolver bean mechanism rather than copying an **@ExceptionResolver** method into every component.

Resolver methods can return:

- **CommandHandlingResult**: controls both message and exit code.
- **String**: writes content to the shell; unless another code is set, the documented exit code is **1**.
- **void**: treats the exception as handled; to write content, it can accept **Terminal** and use **@ExitCode** to set the code.

Do not return **void** if your intention is for the exception to continue to another handler. A resolver method that accepts and handles the exception concludes that handling branch.

## 6. Per-command handling in Spring Shell 4.x

Spring Shell 4.x uses **ExitStatusExceptionMapper** to convert exceptions into **ExitStatus**. A mapper is a function taking an **Exception** and returning a command status code and description.

```java
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;
import org.springframework.stereotype.Component;

@Component("reportExportExceptionMapper")
public class ReportExportExceptionMapper implements ExitStatusExceptionMapper {

    @Override
    public ExitStatus apply(Exception exception) {
        if (exception instanceof ReportNotFoundException) {
            return new ExitStatus(
                    3,
                    "Report to export was not found."
            );
        }
        return new ExitStatus(
                1,
                "Unable to export report due to an unexpected error."
        );
    }
}
```

Attach the mapper to a command by bean name in **@Command**:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    private final ReportService reportService;

    public ReportCommands(ReportService reportService) {
        this.reportService = reportService;
    }

    @Command(
        name = "report export",
        description = "Export a report.",
        exitStatusExceptionMapper = "reportExportExceptionMapper"
    )
    public String export(
            @Option(longName = "id", required = true) String reportId) {
        return reportService.export(reportId);
    }
}
```

**ExitStatusExceptionMapper** must be a Spring bean to be referenced in the annotation. For commands registered with the Java builder, attach the mapper directly via **Command.Builder.exitStatusExceptionMapper(...)**.

### Reusing a shared mapper across multiple commands

If multiple commands need the same policy, create one shared mapper bean and reference its bean name in each **@Command**. Each command still declares explicitly which mapper it uses:

```java
@Command(
    name = "user list",
    exitStatusExceptionMapper = "commonExceptionMapper"
)
public String list() {
    // ...
}

@Command(
    name = "project list",
    exitStatusExceptionMapper = "commonExceptionMapper"
)
public String listProjects() {
    // ...
}
```

This is how you reuse a common policy in the 4.x API. The 4.x documentation describes attaching mappers per command via the **exitStatusExceptionMapper** attribute or builder; do not assume a mapper bean automatically acts as a global fallback chain like 3.x's **CommandExceptionResolver**.

If one command needs dedicated rules, create a dedicated mapper and attach its bean name to that command. Reserve shared mappers for universal errors such as connection failures or unexpected errors.

## 7. Comparing scope and APIs between 3.x and 4.x

| Topic | Spring Shell 3.x | Spring Shell 4.x |
| --- | --- | --- |
| Exception handler type | **CommandExceptionResolver** | **ExitStatusExceptionMapper** |
| Result | **CommandHandlingResult** containing message/exit code | **ExitStatus** containing code/description |
| Global handling | Register a resolver bean in the application context | Create a shared mapper bean and reference it in each command |
| Per-command handling | Resolver on **CommandRegistration**; or **@ExceptionResolver** in **@ShellComponent** | **@Command(exitStatusExceptionMapper = "beanName")** or **Command.Builder** |
| Ordering | Command-attached resolvers run before global resolvers; resolver chain has precedence | Mapper is selected per command; do not assume a 3.x-style global resolver chain |
| Skipping an exception | Resolver returns **null** to delegate onward | Mapper returns **ExitStatus**; design the mapper to classify the exceptions the command handles |

When upgrading, you cannot merely rename **CommandExceptionResolver** to **ExitStatusExceptionMapper**. You must migrate **CommandHandlingResult** creation to **ExitStatus** and switch global/per-command registration to match the 4.x command model.

## 8. Distinguishing command exit status from process exit code

A command's result code and the JVM exit code are two concepts that must be tested separately.

In Spring Shell 3.x, **CommandHandlingResult.exitCode()** only matters when the shell runs in non-interactive mode. The defaults documented in 3.4 are:

| Scenario | Default exit code |
| --- | ---: |
| Option/command parsing error | **2** |
| General error | **1** |
| Success | **0** |

In an interactive session, the shell keeps accepting commands after displaying an error; a command's exit code should not be treated as a process exit code at that moment.

In Spring Shell 4.x, **ExitStatus** represents the command's status. The documentation states that command status is separate from the JVM process exit code; configuring **ExitStatusExceptionMapper** alone does not configure the process exit code. If CI/CD needs a process exit code, configure and test Spring Boot's application-exit/runner mechanism separately.

Therefore, when designing a CLI for automation:

- Choose a stable error code convention for commands.
- Distinguish command usage errors from business errors and system errors.
- Verify the actual process exit code using the shell or CI runner on the target deployment version.
- Do not assume that a mapper returning code **3** causes every launch mode to automatically exit the process with code **3**.

## 9. Designing error codes usable in automation

Error codes should stay stable by problem category rather than depending on message wording. A simple convention:

| Code | Suggested meaning | Caller action |
| ---: | --- | --- |
| **0** | Success | Proceed to the next step |
| **1** | Unexpected error | Stop the workflow and inspect logs |
| **2** | Invalid syntax or usage | Fix command/options |
| **3** | Business resource does not exist or invalid state | Check ID or data state |
| **4** | Dependent service temporarily unavailable | May retry according to policy |
| **5** | Insufficient permissions | Check identity and access rights |

This is an application convention, not a complete list of mandatory Spring Shell defaults. Document the codes in your CLI documentation and preserve their meaning across releases so scripts never break due to message changes.

Only retry errors identified as transient when the operation is idempotent or protected against duplicate execution. Never automatically retry syntax errors, missing-resource errors, or permission failures.

## 10. Rules for designing global vs. per-command handlers

A maintainable organization:

1. Commands/services throw clearly typed exceptions.
2. Per-command handlers turn specialized exceptions into concise business messages.
3. Global handlers turn known infrastructure errors into uniform messages.
4. Unrecognized exceptions go to default fallback handling or become a general error with a correlation ID.
5. Internal logs retain stack traces and sanitized diagnostic data.

Handlers should focus on converting errors into presentation results. Avoid putting business logic such as deleting data, long retries, or updating domain state inside an exception resolver. When recovery is needed, place that logic in the service/orchestrator before an exception reaches the presentation layer.

Avoid:

- Catching **Exception** in every command, printing **getMessage()**, and returning success.
- Returning exit code **0** for an error merely because a message was displayed.
- Swallowing exceptions so CI assumes the workflow succeeded.
- Printing stack traces, SQL, tokens, or secret paths to the terminal.
- Using the same error code for every case when automation needs to branch differently.
- Letting a global handler intercept every exception before per-command handlers can run.

## 11. Testing handler order and scope

Test not only message content, but also which resolver handled the exception and what status code was produced.

**Testing a global resolver:**

- Known infrastructure exceptions produce the right message and error code.
- Out-of-scope exceptions return **null** in the 3.x resolver chain model.
- Unexpected exceptions reach the appropriate fallback.
- The resolver does not leak sensitive messages or data.

**Testing a per-command resolver:**

- **report export** handles **ReportNotFoundException** with its tailored message.
- Exceptions outside that command's scope are delegated to the global resolver in 3.x.
- Other commands do not accidentally receive **report export**'s specialized message.
- In 4.x, the command references the right mapper bean and returns the expected **ExitStatus**.

**Testing exit codes:**

- Success returns code **0**.
- Syntax errors and business errors yield distinct codes per convention.
- Run non-interactively and confirm the actual process exit code.
- Run interactively and confirm the shell continues accepting commands after an error.
- In 4.x, verify command status and process exit code independently.

Example test-case matrix:

| Command | Exception | Expected handler | Outcome |
| --- | --- | --- | --- |
| **report export** | **ReportNotFoundException** | Export-specific handler | Report not found message, code **3** |
| **report export** | **RemoteServiceUnavailableException** | Global handler | Service temporarily unavailable message, code **4** |
| **user list** | **RemoteServiceUnavailableException** | Global handler | Same message and code **4** |
| **user list** | Unexpected exception | Global/default fallback | Generic error message, code **1** |
| **report export** | Invalid or missing option | Parser/default resolver | Usage message, usage code |

## 12. Implementation checklist

- Identify your Spring Shell version before choosing APIs.
- Classify exceptions into syntax, validation, business, infrastructure, and unexpected errors.
- Use global handlers for broadly applicable policies.
- Use dedicated handlers when a command needs tailored messages or error codes.
- In 3.x, register a **CommandExceptionResolver** bean or attach a resolver on **CommandRegistration**.
- In legacy 3.x annotations, scope **@ExceptionResolver** within the appropriate component.
- In 4.x, attach an **ExitStatusExceptionMapper** bean to each command via annotation or builder.
- In a 3.x resolver chain, return **null** when unhandled to pass to the next handler.
- Preserve unknown exceptions for fallback logging and generic error reporting.
- Never let a handler swallow an error and report success.
- Separate command exit status from process exit code, especially in 4.x.
- Test resolver order, message content, error codes, and interactive/non-interactive behavior.

## References

- [Spring Shell 3.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/index.html)
- [Spring Shell 3.4 — Exception Resolving](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/resolving.html)
- [Spring Shell 3.4 — ExceptionResolver](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/annotation.html)
- [Spring Shell 3.4 — Exit Code Mappings](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/mappings.html)
- [Spring Shell 4.0.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.0.3 — ExitStatusExceptionMapper API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/exit/ExitStatusExceptionMapper.html)
- [Spring Shell 4.0.3 — Command API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
