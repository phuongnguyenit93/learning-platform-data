# Conventions for Success, Input Errors, and Execution Errors

A CLI command needs to tell the user whether an operation succeeded or failed, while also providing a status code clear enough for scripts, CI/CD, or calling processes to decide the next step. Spring Shell supports displaying results, handling exceptions, and mapping errors to exit codes. The representation changes between Spring Shell 3.x and 4.x, especially when distinguishing a command's status from the Java process exit code.

This lesson focuses on three main result categories: **success**, **input/usage errors**, and **execution errors**. The final sections expand on the command-unavailable status and how to integrate process-level exit codes.

## 1. Distinguishing display results and exit codes

When a command runs, there are several different kinds of information:

| Component | Meaning | Example |
|---|---|---|
| Result content | Text or data displayed to the user | "Stock updated." |
| Error message | Explains why the command did not complete | "SKU does not exist." |
| Command status | Execution outcome recorded by the framework | Success, usage error, execution error |
| Command exit code | Integer attached to the command result, most meaningful in non-interactive runs | 0, 1, 2 |
| Process exit code | Integer received by the operating system when the Java process exits | java -jar ... exits with status 2 |

Do not treat a message line as the sole evidence that a command succeeded. A command might print the string "Cannot update" and return normally; without another error-handling mechanism, the framework can still treat it as a successful execution. Conversely, a command might write partial output and then throw an exception, being marked as an error.

**Display results are for human readers; exit codes are for programs invoking the command.** Design both consistently.

## 2. Three fundamental result categories

### 2.1. Success

A command succeeds when it completes its intended goal and raises no error that needs to be reported to the caller. By common CLI convention and Spring Shell 3.x defaults, code **0** denotes success.

~~~text
shell:>stock adjust --sku SKU-123 --quantity 5
Adjusted stock for SKU-123: +5.
~~~

A success message should clearly state the completed action and the affected target. For create or update operations, returning an identifier or the count of processed records helps the user verify the result.

### 2.2. Input or usage errors

Input errors occur before business logic can execute properly, typically because the command, option, or value violates the contract:

- Omitting a required option.
- Using a non-existent option name.
- Passing a value that cannot be converted to the required type.
- Wrong number of tokens (arity mismatch).
- Passing a value that violates a constraint such as **@NotBlank**, **@Min**, or **@Pattern**.

Example:

~~~text
shell:>stock adjust --sku SKU-123 --quantity abc
Cannot convert 'abc' to Integer for option '--quantity'.
~~~

Or:

~~~text
shell:>stock adjust --sku SKU-123 --quantity 0
The following constraints were not met:
  --quantity: must be greater than or equal to 1
~~~

The message should pinpoint the invalid option or value and how to fix it. Avoid generic messages like "Command failed" when you can clearly indicate that **--quantity** must be greater than or equal to 1.

### 2.3. Execution errors

Execution errors occur after the input has been parsed and converted, when the business operation cannot be completed:

- Product or order not found.
- Cannot connect to the database or a remote service.
- User lacks permission to perform the operation.
- File write failure or transaction rollback.
- An unexpected bug in code stops the command mid-way.

Example:

~~~text
shell:>stock adjust --sku SKU-123 --quantity 5
Cannot adjust stock: warehouse HN is currently unavailable.
~~~

User-facing messages should be specific enough to show the next step, without exposing stack traces, SQL, internal paths, tokens, or sensitive data. Technical details should be written to an appropriate log.

## 3. Default exit codes in Spring Shell 3.x

The Spring Shell 3.1.x documentation describes the default exit codes when a command runs in non-interactive mode:

| Scenario | Default code | Meaning |
|---|---:|---|
| Command completes normally | **0** | Success |
| Option parsing error | **2** | Invalid invocation or input |
| General error | **1** | Execution error or uncategorized failure |

This is the default convention explicitly stated in the Spring Shell 3.1.x documentation. Exit codes matter to the environment invoking the application in non-interactive mode; when a user is in the REPL, the shell continues accepting commands after displaying an error.

Example running a command from an OS terminal:

~~~bash
java -jar inventory-shell.jar stock adjust --sku SKU-123 --quantity 5
echo $?
~~~

In Bash, **$?** holds the exit code of the last executed process. If the command succeeds, the default code is **0**. If the parser rejects an option or value, the default code is **2**; if a general error occurs, the default code is **1**.

On PowerShell, you can check **$LASTEXITCODE** after running a native process:

~~~powershell
java -jar .\inventory-shell.jar stock adjust --sku SKU-123 --quantity 5
$LASTEXITCODE
~~~

Do not confuse a command's exit code with the exit code of a line inside the REPL. In the REPL, users can run multiple commands in the same process; an error in one command does not mean the application has exited.

## 4. Exception handling in Spring Shell 3.x

Spring Shell 3.x uses a chain of **CommandExceptionResolver** instances to handle exceptions not caught by the command itself. A resolver can return a **CommandHandlingResult** containing a message and an exit code.

### 4.1. Global resolver

You can register a resolver as a Spring bean to handle a shared group of exceptions:

~~~java
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.stereotype.Component;

@Component
public class InventoryExceptionResolver implements CommandExceptionResolver {

    @Override
    public CommandHandlingResult resolve(Exception exception) {
        if (exception instanceof ProductNotFoundException ex) {
            return CommandHandlingResult.of(
                    "Product not found: " + ex.getSku(), 1);
        }

        if (exception instanceof InvalidStockInputException ex) {
            return CommandHandlingResult.of(
                    "Invalid stock input: " + ex.getMessage(), 2);
        }

        return null;
    }
}
~~~

If a resolver does not handle the exception, return **null** so the next resolver in the chain can attempt to handle it. Resolvers declared directly on **CommandRegistration** run before global resolvers. With multiple resolver beans, you can control their order using **@Order** or **Ordered**.

In a real application, classify exceptions by meaning. **ProductNotFoundException** may be a business or missing-data error; do not turn every **RuntimeException** into an input error just to have a single exit code.

### 4.2. @ExceptionResolver for the legacy annotation model

In a **@ShellComponent** class, you can define **@ExceptionResolver** methods to handle exceptions thrown by command methods in the same component. Both the resolver and exit-code annotations reside in package **org.springframework.shell.command.annotation**; legacy commands still use annotations in **org.springframework.shell.standard**.

~~~java
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.command.annotation.ExitCode;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class StockCommands {

    private final InventoryService inventoryService;

    public StockCommands(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @ShellMethod(key = "stock adjust", value = "Adjust stock quantity.")
    public String adjust(
            @ShellOption("--sku") String sku,
            @ShellOption("--quantity") int quantity) {
        return inventoryService.adjust(sku, quantity);
    }

    @ExceptionResolver
    CommandHandlingResult handleStockError(ProductNotFoundException exception) {
        return CommandHandlingResult.of(
                "Product not found: " + exception.getSku(), 1);
    }

    @ExceptionResolver
    @ExitCode(code = 2)
    String handleInvalidInput(InvalidStockInputException exception) {
        return "Invalid input: " + exception.getMessage();
    }
}
~~~

**@ExceptionResolver** can return **CommandHandlingResult**, **String**, or **void**:

- **CommandHandlingResult** allows specifying both a message and an exit code.
- **String** is printed to the shell; without **@ExitCode**, the default exit code for this handler branch is **1**.
- **void** is treated as having handled the exception; the default exit code is **0**. You can use **@ExitCode** to specify another code and use **Terminal** to write a message.

When multiple resolver methods match an exception, Spring Shell prioritizes the root exception match over exceptions deeper in the cause chain. Declare specific exception types in method parameters rather than catching every error with **Exception**.

### 4.3. Customizing exit codes with CommandRegistration

In the Spring Shell 3.x programmatic model, you can map exceptions to exit codes directly in the builder:

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("stock adjust")
        .withExitCode()
            .map(InvalidStockInputException.class, 2)
            .map(ProductNotFoundException.class, 1)
            .map(InventoryUnavailableException.class, 3)
            .and()
        .withTarget()
            .function(context -> inventoryService.adjust(
                    context.getOptionValue("sku"),
                    context.getOptionValue("quantity")))
            .and()
        .build();
~~~

In the example, code **3** for **InventoryUnavailableException** is an application-specific convention; it is not a Spring Shell default code. The Spring Shell 3.x documentation states that **withExitCode()** mappings cannot be customized via annotation-based configuration. For annotated commands, use **@ExceptionResolver**/**@ExitCode** or handle exceptions with an appropriate resolver.

## 5. Spring Shell 4.x: ExitStatus and ExitStatusExceptionMapper

Spring Shell 4 replaces the 3.x exception-handling model with the **ExitStatus** and **ExitStatusExceptionMapper** APIs.

**ExitStatus** is a record with two components:

- **code**: integer status code.
- **description**: status description.

The framework provides standard statuses:

| Constant | Meaning |
|---|---|
| **ExitStatus.OK** | Command succeeded |
| **ExitStatus.USAGE_ERROR** | Usage or input error |
| **ExitStatus.EXECUTION_ERROR** | Error during command execution |
| **ExitStatus.AVAILABILITY_ERROR** | Command is currently unavailable |

Use these constants when classifying errors according to the framework's standard semantics. When you need a custom code or description, you can create **new ExitStatus(code, description)**. Do not assume the numeric values of these constants if your application only needs API-level classification; read **code()** from the status or check the exact library version running.

### 5.1. Registering ExitStatusExceptionMapper

A mapper accepts an exception and returns an **ExitStatus**. You can register a mapper as a bean and reference it by name in **@Command**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Bean
ExitStatusExceptionMapper stockExceptionMapper() {
    return exception -> {
        if (exception instanceof InvalidStockInputException) {
            return ExitStatus.USAGE_ERROR;
        }
        if (exception instanceof InventoryUnavailableException) {
            return ExitStatus.AVAILABILITY_ERROR;
        }
        return ExitStatus.EXECUTION_ERROR;
    };
}
~~~

Attach the mapper to a command:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class StockCommands {

    private final InventoryService inventoryService;

    public StockCommands(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Command(
        name = "stock adjust",
        description = "Adjust stock quantity.",
        exitStatusExceptionMapper = "stockExceptionMapper"
    )
    public String adjust(
            @Option(longName = "sku") String sku,
            @Option(longName = "quantity") int quantity) {
        return inventoryService.adjust(sku, quantity);
    }
}
~~~

The mapper name in **exitStatusExceptionMapper** must match the Spring bean name. In the programmatic model, you can pass the mapper directly via **Command.Builder.exitStatusExceptionMapper(...)**.

The mapper helps the framework produce the appropriate command status and message. It replaces Spring Shell 3.x's **CommandExceptionResolver**; do not continue using **CommandHandlingResult** in the 4.x model.

### 5.2. Programmatic commands returning ExitStatus

In Spring Shell 4, the **Command.execute(CommandContext)** contract returns an **ExitStatus**. You can use **AbstractCommand** to explicitly define a successful result:

~~~java
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Bean
Command stockReportCommand(InventoryService inventoryService) {
    return new AbstractCommand("stock report", "Generate stock report.") {

        @Override
        public ExitStatus doExecute(CommandContext context) {
            String report = inventoryService.createReport();
            println(report, context);
            return ExitStatus.OK;
        }
    };
}
~~~

If a business error occurs, the command can throw an exception handled by the mapper. For specific execution errors requiring an explicit numeric code, Spring Shell 4.0.2+ provides **CommandExecutionException(message, exitCode)**. Be sure to distinguish the code attached to an exception from the Java process exit code in the next section.

## 6. Command results and writing output

In the annotation model, when a command method returns a value such as **String**, Spring Shell displays that value in the shell output. If the method returns **void**, the command writes its own output through a writer or appropriate display API.

In the programmatic model, **Function<CommandContext, ?>** in Spring Shell 3.x returns a value printed to the shell; **Consumer<CommandContext>** writes content directly via the **Terminal** writer. In Spring Shell 4, **CommandContext.outputWriter()** is the recommended way to write output.

Spring Shell 4 example:

~~~java
@Command(name = "stock report", description = "Generate stock report.")
public void report(CommandContext context) {
    context.outputWriter().println("Stock report generated.");
    context.outputWriter().flush();
}
~~~

Keep output conventions consistent:

- Success: describe the result and key data such as record IDs or processed counts.
- Input errors: point out the invalid option/value and how to fix it.
- Execution errors: explain which operation failed and the next troubleshooting step.
- Pipeline data: use a stable format, without mixing banners, progress indicators, or logs into the data output.

Do not print passwords, access tokens, secrets, or sensitive personal data to the terminal. Do not print stack traces for regular users; use logs and debug mode when diagnostics are needed.

## 7. Command exit status differs from process exit code in Spring Shell 4

This is a key point to watch when upgrading from 3.x to 4.x. In Spring Shell 4.0.4, the documentation clearly states that **ExitStatus** is the command's status and is distinct from the JVM process exit code. Merely configuring **ExitStatusExceptionMapper** does not automatically set the process exit code.

Therefore, separate two goals:

1. **Feedback inside Spring Shell:** display messages and command status using **ExitStatus**.
2. **Feedback for the operating system:** when the application terminates, the Java process returns an exit code readable by Bash, PowerShell, CI/CD, or schedulers.

Spring Boot provides **ExitCodeGenerator** and **SpringApplication.exit(...)** to compute the application exit code. In a self-managed launcher, the return value can be passed to **System.exit(...)**:

~~~java
public static void main(String[] args) {
    ConfigurableApplicationContext context =
            SpringApplication.run(InventoryShellApplication.class, args);

    int exitCode = SpringApplication.exit(context);
    System.exit(exitCode);
}
~~~

For the exit code to reflect command results, the application must bridge command outcomes to Spring Boot's **ExitCodeGenerator** mechanism or coordinate the runner and exit code in its launcher. Do not assume Spring Shell's mapper does this automatically. When using the Spring Boot starter and the default **springShellApplicationRunner**, verify your own application's non-interactive behavior and test **$?**/**$LASTEXITCODE** at the process level.

## 8. How do interactive and non-interactive modes affect this?

In the interactive REPL, users can run multiple commands in succession. A failing command displays a message; the shell stays active to accept the next command. The exit code is not the primary signal used to control a REPL session.

In non-interactive mode, a single command or script runs from process arguments and then terminates. At that point, the exit code matters to the environment invoking the application.

Spring Shell 4 enables interactive mode by default, even when command arguments are passed. To run commands from process arguments, set:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

Example:

~~~bash
java -jar inventory-shell.jar stock report
echo $?
~~~

Test both execution paths separately: running the command at the **shell:>** prompt and invoking the application from the OS terminal. A test inside the REPL does not prove the process exit code is right.

## 9. Recommended code convention for applications

With Spring Shell 3.x, stick to the defaults **0**, **2**, **1** unless the application has a clear reason to classify further. When custom codes are needed, publish a stable code table for scripts and operators.

Example of an extended application convention (codes **3** and **4** are application choices, not Spring Shell defaults):

| Code | Category | Meaning |
|---|---|---|
| **0** | Success | Command completed |
| **1** | Execution error | Uncategorized or system error |
| **2** | Usage error | Missing/invalid option, parse error, or invalid input data |
| **3** | Unavailable | Service or current state does not allow the operation |
| **4** | Data not found | Requested entity does not exist |

In Spring Shell 4, use standard **ExitStatus** values for semantic classification; if an application- or OS-specific numeric table is required, map it explicitly at the application and launcher layers. Do not change codes already relied upon by external scripts without updating callers first.

## 10. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Printing "Failed" and returning normally | Callers may receive a success code | Throw an appropriate exception or return a failure status per the model in use |
| Using code **0** for handled errors | Scripts assume the command succeeded and continue erroneously | Only use **0** when the operation truly succeeded or when a resolver intentionally treats a handled error as success |
| Lumping parse errors and database errors together | Users cannot tell whether to fix the command or check the system | Classify input errors and execution errors separately |
| Using generic exceptions for all situations | Hard to map to stable codes | Create specific business exceptions such as **InvalidStockInputException**, **InventoryUnavailableException** |
| Relying on **ExitStatusExceptionMapper** expecting JVM exit code changes | External scripts still receive an unexpected process code | Connect command outcomes to Spring Boot **ExitCodeGenerator**/launcher and test process exit |
| Using 3.x APIs in 4.x commands | Fails to compile or is never invoked | Migrate **CommandExceptionResolver** to **ExitStatusExceptionMapper** |
| Using exit-code builder with 3.x annotations | Mapping is not applied as expected | Use **@ExceptionResolver**/**@ExitCode** for annotations or **withExitCode()** for programmatic registration |
| Printing stack traces to normal output | Output is hard to read and may leak internal details | Return a concise message, write details to logs, and enable debug when needed |
| Testing only output without checking exit codes | CI/CD may receive the wrong status | Test both output content and process exit code |

## 11. Testing results and exit codes

Test display messages, command status, and process exit codes. You can use **ShellTestClient** to test command output, then use process integration tests to verify the actual exit code.

Minimum test matrix for **stock adjust**:

| Case | Expected output | Expected code/category |
|---|---|---|
| Valid SKU, valid quantity | Confirmation of update | Success (**0** per 3.x convention) |
| Missing **--sku** | Reports missing option | Usage error; 3.x default is **2** |
| **--quantity abc** | Reports type conversion failure | Parse error; 3.x default is **2** |
| **--quantity 0** | Reports constraint violation | Input error; handled by validation/resolver |
| Non-existent SKU | Reports product not found | Execution/business error; 3.x generic default is **1** unless mapped |
| Warehouse service disconnected | Reports service unavailable | Execution or availability error per application convention |
| Unexpected exception | Safe message, details in logs | Execution error; 3.x default is **1** |

Testing steps:

1. Unit test the service to confirm the right business exceptions are thrown.
2. Test resolvers/mappers to confirm each exception maps to the expected result or code.
3. Integration test with **ShellTestClient** to verify the command displays the expected message and does not invoke the service when parsing/validation fails.
4. Process integration test launching the artifact with command arguments, reading stdout/stderr, and asserting the exit code.
5. Verify both success and failure cases in Bash (**$?**) or PowerShell (**$LASTEXITCODE**).
6. Test the command in the REPL to ensure errors do not terminate the shell session unexpectedly.

## 12. Error-handling workflow inside a command

1. Let the parser handle syntax errors, missing options, and type conversions.
2. Use Bean Validation or input checks for command-level constraints.
3. Use specific business exceptions for execution errors.
4. Map exceptions to appropriate messages and statuses using the API of your Spring Shell version.
5. Print only necessary information for the user; write technical details to logs.
6. If callers need process exit codes, connect command results to the application's exit-code mechanism and test from the OS.

## 13. Version boundaries

| Topic | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|
| Command result | Return value is handled via result handler; **CommandHandlingResult** can carry message and exit code | **Command.execute** returns **ExitStatus**; annotated methods can return display output |
| Exception handling | **CommandExceptionResolver**, **@ExceptionResolver** | **ExitStatusExceptionMapper** |
| Standard statuses | Defaults: code **0**, parse **2**, generic **1** in non-interactive mode | **ExitStatus.OK**, **USAGE_ERROR**, **EXECUTION_ERROR**, **AVAILABILITY_ERROR** |
| Per-command mapping | **CommandRegistration.withExitCode()** or resolver | **Command.Builder.exitStatusExceptionMapper(...)** or **@Command(exitStatusExceptionMapper = ...)** |
| Process exit code | 3.x docs describe exit codes for non-interactive shell | 4.x docs emphasize command status differs from JVM process exit code |

Spring Shell 4 replaces **CommandExceptionResolver** with **ExitStatusExceptionMapper** and **CommandHandlingResult** with **ExitStatus**. For **CommandExecutionException(message, exitCode)**, the constructor accepting a specific code was introduced in 4.0.2. When upgrading, update both exception mappings and any scripts depending on old exit codes.

## 14. Summary

Keep conventions simple: **0** for success, input/usage errors distinct from execution errors, and messages that clearly indicate what the user should do next. In Spring Shell 3.x, the documentation defines defaults of **0** for success, **2** for option parse errors, and **1** for general errors; **CommandExceptionResolver**, **@ExceptionResolver**, and **CommandRegistration.withExitCode()** are the primary customization points.

In Spring Shell 4.x, use **ExitStatus** and **ExitStatusExceptionMapper** to represent command status. Distinguish command status from the JVM exit code: the mapper does not automatically configure the process exit code. When scripts or CI/CD rely on accurate exit results, connect command status to Spring Boot's **ExitCodeGenerator**/launcher and test the actual process exit code.

## References

- [Spring Shell 3.1.6 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html) — sections 4.4 Exception Handling, 4.4.1 Exception Resolving, 4.4.2 Exit Code Mappings, and 4.4.3 ExceptionResolver.
- [CommandHandlingResult API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandHandlingResult.html) — handling result containing message and exit code.
- [CommandRegistration API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandRegistration.html) — configuring exception resolvers and exit-code mappings per command.
- [Spring Shell 4.x Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — exception handling changes from CommandExceptionResolver to ExitStatusExceptionMapper and ExitStatus.
- [Spring Shell 4.0.4 Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html) — registering ExitStatusExceptionMapper in annotation and programmatic models; distinguishing command status from JVM process exit code.
- [ExitStatus API 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html) — standard statuses OK, USAGE_ERROR, EXECUTION_ERROR, and AVAILABILITY_ERROR.
- [CommandExecutionException API 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutionException.html) — exception capable of carrying a specific error code since Spring Shell 4.0.2.
- [Spring Boot Application Exit](https://docs.spring.io/spring-boot/reference/features/spring-application.html) — ExitCodeGenerator, SpringApplication.exit(), and returning codes to the process via System.exit().
