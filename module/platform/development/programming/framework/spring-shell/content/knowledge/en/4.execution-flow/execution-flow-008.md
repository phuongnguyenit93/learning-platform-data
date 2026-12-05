# Error Handling Flow and Mapping to Exit Status

A reliable CLI must tell users whether a command succeeded or failed, why it failed, and what to do next. When run in a terminal, the result must also be conveyed via an exit code so scripts or CI systems can decide whether to continue or halt. With Spring Shell, you need to distinguish a single command error, a shell session error, and the exit status of the entire process. These three scopes are related, yet not identical.

This lesson traces a command through its lifecycle in a Spring Shell application. You will classify errors from parameter reception through business invocation, organize exception handlers, standardize messages, design exit codes, and test behavior in both interactive and automated modes.

## 1. Looking at the Full Execution Flow

When a user enters a command line, the application goes through several steps before producing an outcome:

1. Spring Shell reads the command line and identifies the command.
2. The parser recognizes options, arguments, and supplied values.
3. The conversion mechanism transforms text values into corresponding Java types.
4. Input preconditions are validated.
5. The command method invokes the service to execute business logic.
6. The result or exception is processed and turned into output.
7. The runner decides whether to wait for the next command or terminate the process.

High-level flow:

```mermaid
flowchart TD
    A[User or script invokes command] --> B[Parse syntax and options]
    B --> C[Convert types]
    C --> D[Validation]
    D --> E[Command calls service]
    E --> F[Execute business logic]
    F --> G[Result or exception]
    G --> H[Handle error and generate output]
    H --> I{Which mode is the runner in?}
    I -->|Interactive| J[Display result and return to prompt]
    I -->|Non-interactive| K[Map result to exit code]
    K --> L[Terminate process]
```

Errors can appear at any step. For example, an unknown command name is caught before the command method runs; the string `abc` failing to convert to `long` may also be rejected before entering the method body; whereas a task-not-found error appears only when the service queries data.

Therefore, do not handle every error in a single `try/catch` inside the command. Let each layer handle the category of errors it understands best, then normalize the result at the user-facing boundary.

## 2. Classifying Errors by Root Cause

Classifying errors determines the message, log level, and exit code. An initial convention table might look like this:

| Error category | Example | Appropriate response |
| --- | --- | --- |
| Syntax | Command name does not exist, missing required option | Display usage or relevant help |
| Conversion | Passing `abc` for a numeric option | Name the invalid option and expected value type |
| Validation | Priority level outside allowed range | State the rule and valid values |
| Business | Task does not exist or is already completed | Explain the business state and how to proceed |
| Authentication/authorization | User is not logged in or lacks permission | Guide login or require proper permissions |
| Dependency | Database or remote service is unavailable | Identify the failing service; suggest retrying only when appropriate |
| Unexpected system | Programming bug, inconsistent data state | Generic message, log details for investigation |
| Startup/configuration | Missing environment variable or invalid configuration | Abort startup with configuration details to fix |

Not every "not found" case is an error. For example, `task-list` returning an empty list can be a successful outcome; `task-done --id 42` not finding the task is usually an unfulfillable request. Determine the semantics from each command's contract rather than relying solely on the exception name.

## 3. Checking Input Before Invoking Business Logic

Spring Shell accepts options and converts values according to the declared parameter types. For example, a command accepting a numeric task ID:

```java
@ShellComponent
public class TaskCommands {

    private final TaskService taskService;

    public TaskCommands(TaskService taskService) {
        this.taskService = taskService;
    }

    @ShellMethod(key = "task-done", value = "Mark a task as completed")
    public String complete(
            @ShellOption(value = "--id") long id) {
        Task task = taskService.complete(id);
        return "Completed task " + task.getId();
    }
}
```

If the user passes a value that cannot be converted to `long`, Spring Shell can reject it at the binding step and the command is never called. This differs from a type-valid `id` that does not exist in the system.

Validation should happen where sufficient information is available:

- **Syntax and data types:** let Spring Shell handle these via option declarations and the conversion mechanism.
- **Command-interface rules:** check constraints tied to invocation, such as `--from` must precede `--to`.
- **Business rules:** check in the service or domain, such as a completed task cannot be completed again.
- **Access permissions:** check in the appropriate business or security layer, not merely by hiding the command from help.

If using Jakarta Bean Validation, you can declare constraints on DTOs or parameters and configure method validation. Verify that the validator is actually active in the application context; adding annotations alone does not guarantee every call path is automatically validated.

Validation messages should identify the option name, value, or violated rule. Avoid showing stack traces for ordinary input mistakes.

## 4. Using Exceptions with Business Meaning

Services should represent failure scenarios understood by the business layer. Example:

```java
public class TaskNotFoundException extends RuntimeException {

    public TaskNotFoundException(long id) {
        super("Task not found with ID " + id);
    }
}

public class TaskAlreadyCompletedException extends RuntimeException {

    public TaskAlreadyCompletedException(long id) {
        super("Task " + id + " is already completed");
    }
}

public class CliAuthorizationException extends RuntimeException {

    public CliAuthorizationException(String message) {
        super(message);
    }
}
```

The service throws exceptions matching the data state:

```java
@Service
public class TaskService {

    private final TaskRepository repository;

    public TaskService(TaskRepository repository) {
        this.repository = repository;
    }

    public Task complete(long id) {
        Task task = repository.findById(id)
                .orElseThrow(() -> new TaskNotFoundException(id));

        if (task.isCompleted()) {
            throw new TaskAlreadyCompletedException(id);
        }

        task.markCompleted();
        return repository.save(task);
    }
}
```

As a result, the service does not need to know whether the caller is Spring Shell, a REST API, or a background job. The command layer catches the exception and decides how to present it for the CLI. If multiple interfaces invoke the same business logic, each interface can translate the same exception into its own message or status code.

Do not use a generic exception such as `RuntimeException("Error")` for everything. Exception names and types should help handlers distinguish predictable failures from unexpected faults.

## 5. Handling Exceptions at the Spring Shell Boundary

Spring Shell provides a mechanism for handling command exceptions. In annotation models that support `@ExceptionHandler`, you can declare handlers inside the command component to turn known exceptions into understandable messages. Illustrative example:

```java
@ShellComponent
public class TaskCommands {

    // Commands calling TaskService are declared here.

    @ExceptionHandler
    public String handleTaskNotFound(TaskNotFoundException exception) {
        return exception.getMessage();
    }

    @ExceptionHandler
    public String handleAlreadyCompleted(TaskAlreadyCompletedException exception) {
        return exception.getMessage();
    }
}
```

This example follows the annotation model using `@ShellComponent` and `@ExceptionHandler`. Spring Shell has different command declaration models and APIs across version generations; package imports, handler lookup scope, handler selection, and return value rendering must match your project's version. If your project uses the newer `@Command` model, use that version's exception-handling mechanism instead of mixing annotations from two models.

Prefer specific handlers for known exceptions and have a fallback handler for unexpected errors. When handling unexpected errors:

- Log the full exception on the application side so stack traces and diagnostic details are preserved.
- Display a brief message without exposing SQL, internal paths, tokens, passwords, or sensitive data.
- Attach a reference code if the system uses correlation IDs so operators can look up logs.
- Do not turn an exception into a success message or continue business logic in an inconsistent state.

Do not log the same exception at every layer. Designate one layer responsible for full logging; other layers may enrich context and rethrow to avoid duplicate log entries.

## 6. Distinguishing Command Errors, Shell Session Errors, and Process Errors

This is the most critical boundary in CLI design:

**Command error** occurs while executing a single command. In an interactive session, the user typically expects an error message and then continues entering other commands. For example, `task-done --id 404` fails to find data, yet the shell can still return to the prompt.

**Shell session error** affects the ability to keep using the shell, such as a severe failure in an interactive component or the terminal becoming unavailable. The application may need to terminate the session rather than continuing to accept commands.

**Process error** is the final outcome received by the operating system and scripts when the program terminates. It is represented by the exit code. A command error caught and displayed by a handler does not automatically mean the process must exit with a non-`0` code; that depends on the runner and application policy.

| Scenario | Interactive session | One-shot script invocation |
| --- | --- | --- |
| Invalid parameter input | Report error and return to prompt | Exit with convention-defined syntax error code |
| Predictable business error | Report error, allow entering another command | Return business error code if scripts need to distinguish it |
| Dependent service temporarily unavailable | Report error; session may continue | Return error code so scripts decide whether to retry or abort |
| Severe system error | May have to terminate the shell | Exit with system error code |

Do not let an individual command call `System.exit(...)` directly. That command may be running inside a long-lived shell session; calling `System.exit` shuts down the entire application and removes the chance to run subsequent commands. Let the runner or process orchestrator decide when to terminate the application.

## 7. Designing an Exit Code Convention

Exit codes are part of the CLI contract. The minimal convention typically uses `0` for success and non-`0` for failure. For tools with multiple error categories, you can establish a dedicated code table:

| Code | Convention name | Meaning |
| --- | --- | --- |
| `0` | `SUCCESS` | Command or script completed successfully |
| `1` | `GENERAL_ERROR` | Unexpected error or general execution failure |
| `2` | `USAGE_ERROR` | Invalid syntax, option, or input value |
| `3` | `BUSINESS_ERROR` | Request cannot be fulfilled given business state |
| `4` | `DEPENDENCY_ERROR` | Dependent service or resource is unavailable |
| `5` | `AUTHORIZATION_ERROR` | Unauthenticated or insufficient permissions |

This is an application-chosen convention, not a mandatory code set imposed by Spring Shell or the operating system. Keep the table small, stable, and clearly documented in the README. Avoid changing the meaning of a code across versions because external scripts may depend on it.

You can represent the codes in Java with an enum:

```java
public enum CliExitCode {
    SUCCESS(0),
    GENERAL_ERROR(1),
    USAGE_ERROR(2),
    BUSINESS_ERROR(3),
    DEPENDENCY_ERROR(4),
    AUTHORIZATION_ERROR(5);

    private final int value;

    CliExitCode(int value) {
        this.value = value;
    }

    public int value() {
        return value;
    }
}
```

A centralized mapping function avoids each command picking arbitrary codes:

```java
public final class CliExitCodes {

    private CliExitCodes() {
    }

    public static int from(Throwable error) {
        if (error instanceof CliUsageException) {
            return CliExitCode.USAGE_ERROR.value();
        }
        if (error instanceof TaskNotFoundException
                || error instanceof TaskAlreadyCompletedException) {
            return CliExitCode.BUSINESS_ERROR.value();
        }
        if (error instanceof DependencyUnavailableException) {
            return CliExitCode.DEPENDENCY_ERROR.value();
        }
        if (error instanceof CliAuthorizationException) {
            return CliExitCode.AUTHORIZATION_ERROR.value();
        }
        return CliExitCode.GENERAL_ERROR.value();
    }
}
```

The exceptions in this example are application-defined or chosen from appropriate libraries. In real code, also inspect nested causes (`cause`) when libraries wrap exceptions, while avoiding overly broad mappings that could misclassify programming bugs as user input errors.

## 8. Mapping Command Results to Application Exit Status

There are two orchestration layers to consider:

- **Spring Shell runner:** orchestrates the interactive session or non-interactive command execution. The runner can handle command exceptions and decide whether to continue or exit depending on the mode.
- **Spring Boot/application lifecycle:** manages starting and closing the application context. Spring Boot provides mechanisms such as `ExitCodeGenerator`, `ExitCodeExceptionMapper`, and `SpringApplication.exit(...)` to generate an exit code when the application shuts down.

Do not assume Spring Boot's `ExitCodeExceptionMapper` automatically sees every command exception. If Spring Shell already caught the exception to display it and continue the session, that exception no longer escapes the `SpringApplication` lifecycle for the mapper to process. For scripts to receive a non-`0` code, the application must connect failures from the runner or non-interactive command to the process exit-code policy.

Conceptually, a single-run orchestration flow can be structured like this:

```java
public int runOneShotCommand(CommandInvocation invocation) {
    try {
        invocation.execute();
        return CliExitCode.SUCCESS.value();
    } catch (Exception exception) {
        int code = CliExitCodes.from(exception);
        reportFailure(exception, code);
        return code;
    }
}
```

This is pseudocode illustrating the orchestration boundary, not a built-in Spring Shell runner API. When implementing, use the extension point or runner appropriate for your project's Spring Shell version to capture the execution outcome. If a command was handled by `@ExceptionHandler` and the handler only returned a message string, you need a structured result or another policy so the runner still knows the command failed.

For errors occurring during startup, such as missing required configuration or failure to build the application context, you can configure `ExitCodeExceptionMapper` or an exception implementing `ExitCodeGenerator` via Spring Boot's mechanism. For intentional shutdown, `SpringApplication.exit(context, ...)` can compute the exit code from provided `ExitCodeGenerator` beans. Calling `System.exit` should sit at the process entry point after the context has been closed and the final code determined, not inside services or commands.

## 9. Policy When Running Multiple Commands in a Script

If the application supports running multiple commands in a scripted flow, clearly define what happens when one command fails. Three common policies are:

| Policy | Behavior | When appropriate |
| --- | --- | --- |
| Fail fast | Stop immediately at the first failing command and return its error code | Sequential dependent steps where an earlier failure makes later steps unsafe |
| Continue | Record the error and proceed with independent commands | Reporting on multiple items or tasks that can be processed independently |
| Aggregate | Proceed according to rules while aggregating the final status | Batch jobs that must process all inputs and return one combined status |

If you choose aggregate, define how the final code is selected: the first error code, the most severe error, or a dedicated composite code. Never blindly take "the code of the last command" because a succeeding command at the end would mask an earlier failure.

A script calling the CLI can inspect the exit code and decide the next action:

```bash
java -jar task-cli.jar task-done --id 42
status=$?

if [ "$status" -eq 0 ]; then
    echo "Completed"
elif [ "$status" -eq 3 ]; then
    echo "Cannot execute due to business state"
else
    echo "CLI failed with exit code $status" >&2
    exit "$status"
fi
```

Exit codes should convey only information useful to the calling program. Detailed error messages, technical causes, and reference codes belong in appropriate output or logs.

## 10. Error Output, Logging, and Security

User messages and operator logs serve two different audiences. CLI messages should be concise and actionable; logs need enough context for investigation.

Example of a good message:

```text
Task with ID 42 was not found. Check the ID with the task-list command.
```

Example internal logs may include the exception type, task ID, correlation ID, and stack trace. Do not log tokens, passwords, unnecessary personal data, or full sensitive inputs.

When a command outputs machine-readable data such as JSON or CSV, reserve stdout for contract data. Send error and diagnostic messages to stderr/logs per configuration. In an interactive shell, you can use Spring Shell's renderer or terminal writer to display messages; avoid mixing presentation text into data streams parsed by scripts.

Do not return full stack traces for validation errors or predictable business failures. For unexpected system errors, provide a generic message and reference code; keep stack traces in access-controlled logs.

## 11. Testing the Error Flow and Exit Codes

Testing must verify both output messages and process status. Divide tests into scopes:

**Service unit tests** verify that the right exception is thrown for the business state:

```java
@Test
void throwsWhenTaskDoesNotExist() {
    when(repository.findById(42L)).thenReturn(Optional.empty());

    assertThrows(TaskNotFoundException.class, () -> service.complete(42L));
}
```

**Mapper unit tests** verify each exception type maps to the expected code:

```java
@Test
void mapsTaskNotFoundToBusinessError() {
    assertEquals(
            CliExitCode.BUSINESS_ERROR.value(),
            CliExitCodes.from(new TaskNotFoundException(42L)));
}
```

**Spring Shell integration tests** start the application context and execute commands via the test support of the version in use, such as `ShellTestClient` when available in that release. Verify that commands are registered, handlers select the right exceptions, messages render appropriately, and the interactive shell continues accepting subsequent commands after a recoverable error.

**End-to-end tests** launch the executable JAR as a child process with `ProcessBuilder`. Capture stdout, stderr, and the exit code; verify that a succeeding command returns `0`, a business error returns the defined code, a syntax error returns its own code, and a startup error returns the configured code. Test interactive and non-interactive modes separately because the two runners may have different termination behaviors.

The test matrix should include:

| Case | What to verify |
| --- | --- |
| Command does not exist | Appropriate help/usage and correct error status |
| Missing or wrong-type option | Command does not execute; message identifies the input |
| Validation failure | No data is mutated; error code follows convention |
| Data not found | Business exception is handled properly |
| Unauthorized user | Resources are not leaked; appropriate authorization code |
| Dependent service failure | Diagnostic log emitted; script receives dependency error code |
| Unexpected error | Stack trace is not leaked to user output; investigation log recorded |
| Command error in interactive shell | Shell continues if policy permits |
| Command error in one-shot mode | Process terminates with a non-`0` exit code |
| Multiple commands in script | Fail-fast/continue/aggregate policy is respected |

Do not merely assert that the string "Error" appears in output. Verify that data remains unchanged when validation fails, stdout/stderr are used properly, and the process returns the exact code a script will receive.

## 12. Comprehensive Practice Exercise

Complete the error flow for a task-management CLI:

1. Create `TaskNotFoundException`, `TaskAlreadyCompletedException`, and an exception representing an unavailable dependent service.
2. Ensure `TaskService` throws the right exception when a task is not found or is already completed.
3. Add Spring Shell exception handlers following your project's annotation model and version; display clear, easy-to-understand messages.
4. Define a stable exit code table for success, syntax errors, business errors, dependency errors, and system errors.
5. Connect non-interactive failure outcomes to the process exit code. Verify that command errors already rendered by a handler are not accidentally turned into a success code.
6. Specify how a script running multiple commands behaves: fail fast, continue, or aggregate.
7. Write unit tests for the service and mapper, integration tests for shell handlers, and end-to-end tests for exit codes.
8. Document the exit code table and usage examples in the README.

Once finished, run one succeeding command and one failing command from the terminal. Inspect the messages, logs, stdout, stderr, and process exit code. Then run them again in the interactive shell to confirm a single command error does not unexpectedly terminate the session.

## 13. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Error classification | Distinguishes syntax, conversion, validation, business, dependency, and system errors |
| Exceptions | Service throws meaningful exceptions; commands convert them into appropriate responses |
| Shell handling | Handlers neither mask errors nor leak sensitive data |
| Termination scope | Distinguishes command failure, session failure, and process exit |
| Exit codes | Uses a stable code table and centralized mapping |
| Scripting | Multi-command policy and final status are clearly defined |
| Testing | Verifies messages, data integrity, streams, and process-level exit codes |

When the error flow is clearly designed, users can fix input or continue their shell session, while scripts can rely on exit codes to orchestrate workflows. This is what makes a Spring Shell CLI predictable in both interactive terminals and automation pipelines.
