# Distinguishing Business Results, Display Output, and Process Exit Codes

## 1. A command has multiple kinds of results

When a command finishes running, the user may see a message, the application may receive a business object, the shell may record an execution status, and the operating system may receive a process exit code. These values are related, but they are not synonymous.

For example, consider the command `invoice show --id=42`:

- **Business result:** the invoice with ID `42`, its total amount, and its payment status.
- **Display output:** the string or JSON printed to the terminal for a human to read or a script to parse.
- **Command status:** indicates whether the command invocation succeeded or failed according to the Spring Shell contract.
- **Process exit code:** the value the Java process returns to the terminal, scheduler, or CI when the application terminates.

In Spring Shell 4.x, it is important to clearly distinguish a command's `ExitStatus` from the JVM's exit code. The Spring Shell documentation explicitly states that `ExitStatusExceptionMapper` only maps exceptions to a command status; configuring this mapper does not automatically configure the process exit code.

## 2. Four concepts to keep separate

| Concept | What does it represent? | Examples |
|---|---|---|
| Business result | Data or decision produced by a service | `Invoice`, `TransferReceipt`, `ImportSummary` |
| Output | Content written to the terminal or stdout | `Created invoice 42`, JSON, result table |
| `ExitStatus` | Execution result of a single command in Spring Shell | `ExitStatus.OK`, `ExitStatus.USAGE_ERROR` |
| Process exit code | Process code returned to the operating system on exit | `0`, `1`, `2`, `4` per application convention |

~~~mermaid
flowchart TD
    A[User invokes command] --> B[Command receives input]
    B --> C[Service processes business logic]
    C --> D[Business result]
    D --> E[Command formats output]
    E --> F[Terminal / stdout]
    C --> G[Command returns ExitStatus]
    G --> H[Spring Shell handles status]
    H --> I[Runner / application lifecycle]
    I --> J[Process exit code when process exits]
~~~

The diagram illustrates the conceptual flow. In interactive mode, the process typically keeps running after each command, so there is no new process exit code for each individual invocation. In non-interactive mode, the runner executes the command and then terminates the process; only then is the process exit code observed by an external caller.

## 3. Business results are created in the service

A service should return data that is meaningful to the business, rather than deciding how it should be presented on the terminal. For example, an invoice-creation service can return a record:

~~~java
package com.example.billing;

import java.math.BigDecimal;

public record InvoiceReceipt(
        long invoiceId,
        BigDecimal total,
        String currency,
        String status) {
}
~~~

The service performs the business logic and returns the result:

~~~java
package com.example.billing;

import org.springframework.stereotype.Service;

@Service
public class InvoiceService {

    public InvoiceReceipt create(CreateInvoiceRequest request) {
        // Validate business rules, persist the invoice, and retrieve the generated ID.
        return new InvoiceReceipt(
                42L,
                request.total(),
                request.currency(),
                "CREATED");
    }
}
~~~

`CreateInvoiceRequest` is a request type belonging to the example application. In a real application, the service validates the data, persists the invoice, and returns the actual information from the storage system.

The command receives that result and decides how to present it. The same `InvoiceReceipt` can be displayed as text for an operator or as JSON for a script. Changing the format does not require changing the invoice-creation business logic.

## 4. Output: content displayed to the user

### `@Command` methods returning a value

In the Spring Shell 4.x annotation model, if a command method returns a value, that value is printed to the shell output. For example:

~~~java
package com.example.billing;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class InvoiceCommands {

    private final InvoiceService invoiceService;

    public InvoiceCommands(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @Command(name = "invoice create", description = "Create an invoice")
    public String create(
            @Option(longName = "total", required = true) java.math.BigDecimal total,
            @Option(longName = "currency", defaultValue = "VND") String currency) {

        InvoiceReceipt receipt = invoiceService.create(
                new CreateInvoiceRequest(total, currency));

        return "Created invoice " + receipt.invoiceId()
                + ", total " + receipt.total() + " " + receipt.currency()
                + ", status " + receipt.status();
    }
}
~~~

Here:

- `InvoiceReceipt` is the business result.
- The string returned from `create(...)` is the display output.
- The fact that the method returns a `String` does not mean that `String` is the command status code.

Keep messages concise and meaningful. If output needs to be read by a script, provide a dedicated machine-readable format instead of forcing scripts to parse human-oriented sentences.

### Writing output via `CommandContext`

If a command needs to print multiple lines or control the output content, declare a `void` method and use the `PrintWriter` from `CommandContext`:

~~~java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class SystemCommands {

    @Command(name = "system status", description = "Display system status")
    public void status(CommandContext context) {
        context.outputWriter().println("Service: billing");
        context.outputWriter().println("Status: UP");
        context.outputWriter().println("Version: 1.4.0");
        context.outputWriter().flush();
    }
}
~~~

Spring Shell recommends using `commandContext.outputWriter()` to write command output. This approach uses the writer provided by the shell, works cleanly with the terminal, and makes testing output easier to control. Avoid scattering `System.out.println()` calls inside commands, because output may go directly to the system stream instead of the shell-managed writer.

## 5. Choosing output formats for humans and machines

A command can provide a `--format` option to select the display style:

~~~java
@Command(name = "invoice show", description = "Display an invoice")
public String show(
        @Option(longName = "id", required = true) long id,
        @Option(longName = "format", defaultValue = "plain") String format) {

    InvoiceReceipt invoice = invoiceService.findReceipt(id);

    return switch (format.toLowerCase(java.util.Locale.ROOT)) {
        case "plain" -> "Invoice " + invoice.invoiceId()
                + " | " + invoice.total() + " " + invoice.currency()
                + " | " + invoice.status();
        case "json" -> objectMapper.writeValueAsString(invoice);
        default -> throw new IllegalArgumentException(
                "--format only accepts plain or json");
    };
}
~~~

The example above assumes the command has `invoiceService` and `objectMapper` injected via constructor; `findReceipt(...)` is a service method belonging to the sample application.

| Format | Recipient | Characteristics |
|---|---|---|
| `plain` | Human operator | Clear labels, easy to read on the terminal. |
| `json` | Script or integration tool | Data structure parseable by a JSON parser. |

When providing JSON to scripts, treat field names, data types, units, and the meaning of `null` as a contract. Do not mix banners, logs, or progress messages into the same stdout stream that contains JSON. Use logging for diagnostics and keep the output payload strictly in the published format.

## 6. `ExitStatus`: command status in Spring Shell 4.x

In Spring Shell 4.x, `Command` is a functional interface with the method:

~~~java
ExitStatus execute(CommandContext commandContext) throws Exception;
~~~

`ExitStatus` is a record consisting of two components:

- `code`: the status code of the command execution.
- `description`: the status description.

Spring Shell provides built-in statuses:

| Constant | Meaning |
|---|---|
| `ExitStatus.OK` | The command completed successfully. |
| `ExitStatus.USAGE_ERROR` | The input or command usage is invalid. |
| `ExitStatus.EXECUTION_ERROR` | The command encountered an error during execution. |
| `ExitStatus.AVAILABILITY_ERROR` | The command is unavailable at the time it was invoked. |

Do not guess the numeric values of these constants. When you need business-specific codes, you can create `new ExitStatus(code, description)` and document that convention in the CLI documentation.

### Returning ExitStatus with AbstractCommand

For commands created with the programmatic API, `AbstractCommand` lets you implement the status explicitly:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.ExitStatus;

@Bean
Command invoiceCheckCommand(InvoiceService invoiceService) {
    AbstractCommand command = new AbstractCommand(
            "invoice check",
            "Check invoice status",
            "Billing") {

        @Override
        public ExitStatus doExecute(CommandContext context) {
            long id = Long.parseLong(
                    context.getOptionByName("id").value());
            boolean exists = invoiceService.exists(id);

            println(exists ? "Invoice exists" : "Invoice not found", context);

            return exists
                    ? ExitStatus.OK
                    : new ExitStatus(4, "Invoice not found");
        }
    };

    command.setOptions(List.of(
            CommandOption.with()
                    .longName("id")
                    .description("Invoice ID")
                    .type(Long.class)
                    .required(true)
                    .build()));

    return command;
}
~~~

`InvoiceService.exists(...)` is a service method belonging to the example application. The `id` option is declared in metadata so the parser knows its type and input requirements. The key point is that `doExecute(...)` returns a dedicated `ExitStatus`, independent of the printed message.

A command can print a user-friendly message and still return a failure status. For example, "Invoice not found" is the output; code `4` in the example is the command status. Scripts should not parse prose text to guess success or failure.

## 7. Mapping exceptions to ExitStatus

In many commands, errors are represented by typed exceptions. `ExitStatusExceptionMapper` translates exceptions thrown during execution into an appropriate `ExitStatus` and description.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class BillingCommandConfiguration {

    @Bean
    ExitStatusExceptionMapper billingExitStatusMapper() {
        return exception -> {
            if (exception instanceof InvoiceNotFoundException) {
                return new ExitStatus(4, "Invoice not found");
            }
            if (exception instanceof IllegalArgumentException) {
                return ExitStatus.USAGE_ERROR;
            }
            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
~~~

Attach the mapper to an annotated command by bean name:

~~~java
@Command(
        name = "invoice show",
        description = "Display an invoice",
        exitStatusExceptionMapper = "billingExitStatusMapper")
public String show(@Option(longName = "id", required = true) long id) {
    InvoiceReceipt invoice = invoiceService.findReceipt(id);
    return "Invoice " + invoice.invoiceId();
}
~~~

For commands created with `Command.Builder`, you can configure the mapper via `exitStatusExceptionMapper(...)`. When using annotations, the mapper must be a Spring bean and its name is referenced in `@Command`.

A mapper helps standardize command statuses and error descriptions. It does not replace logging, does not determine output formatting, and does not automatically set the JVM exit code.

## 8. Process exit code is the application result upon termination

A process exit code is an integer received by the operating system when a process terminates. This is the signal that Bash, PowerShell, cron, CI/CD, or a parent program invoking the CLI uses to decide the next step.

Common convention:

| Example code | Application meaning | What does the caller typically do? |
|---:|---|---|
| `0` | Success | Continue the pipeline. |
| `1` | Unexpected execution error | Stop and log the failure. |
| `2` | Invalid syntax or input data | Report parameter error. |
| `4` | Resource not found | Handle the corresponding business branch. |
| `10` | Business state conflict | Ask the operator to inspect or retry. |

This is an illustrative convention table for an application. Not all of the codes above are fixed Spring Shell codes. Publish your actual code table and keep the meaning of each code stable across versions.

### Interactive mode vs. non-interactive mode

In interactive mode, the shell keeps waiting for commands after one command completes. `ExitStatus` describes the current command invocation; a process exit code only appears when the entire application terminates.

In non-interactive mode, Spring Shell executes the command passed via process arguments and then exits. This mode is suitable for scripts and CI. Configuration:

~~~properties
spring.shell.interactive.enabled=false
~~~

Then you can invoke:

~~~bash
java -jar target/billing-cli.jar invoice show --id=42
~~~

When checking in an OS shell, use `$?` on Bash or `$LASTEXITCODE` on PowerShell to read the code of the process that just exited. Do not use output text as a substitute for checking the exit code.

## 9. ExitStatus does not automatically equal the JVM process exit code

This is the easiest point to confuse when building a CLI for automation.

- `ExitStatus` is the status of a command inside Spring Shell.
- `ExitStatusExceptionMapper` maps exceptions to `ExitStatus`.
- Process exit code is the result at the process boundary, determined by the runner and the application shutdown mechanism.

The Spring Shell 4.0.4 documentation explicitly states that configuring `ExitStatusExceptionMapper` does not automatically configure the JVM exit code. At the Spring Boot layer, applications have mechanisms such as `ExitCodeGenerator` and `ExitCodeExceptionMapper`; when managing the termination point in `main`, Spring Boot also provides the `System.exit(SpringApplication.exit(...))` pattern to return the application code to the operating system.

Because how the non-interactive runner terminates the application depends on the Spring Shell version and how the application is launched, test the process exit code by running the JAR as a child process. Do not infer the process exit code solely from unit tests of `ExitStatusExceptionMapper`.

### Runner version notes

Spring Shell 4.0.2 fixed a bug that caused the non-interactive runner to always return `0` in certain error execution scenarios. However, at the time of writing, issue #1391 is still reported open for Spring Shell 4.0.4: command parse errors in `NonInteractiveShellRunner` may be logged and ignored, causing the process to return `0`. Therefore, test valid commands, business errors, and parse errors on the exact Spring Shell version your application ships with.

## 10. Using exit codes in scripts

### Bash

~~~bash
java -jar target/billing-cli.jar invoice show --id=42 --format=json
status=$?

if [ "$status" -eq 0 ]; then
  echo "Invoice query succeeded"
else
  echo "Invoice query failed with code $status" >&2
  exit "$status"
fi
~~~

### PowerShell

~~~powershell
java -jar .\target\billing-cli.jar invoice show --id=42 --format=json
$status = $LASTEXITCODE

if ($status -eq 0) {
    Write-Output "Invoice query succeeded"
} else {
    Write-Error "Invoice query failed with code $status"
    exit $status
}
~~~

In both examples, the script reads the Java process exit code immediately after the process terminates. If you need to keep JSON output clean, do not write extra progress messages to the same stdout stream before the script parses JSON; diagnostic messages can be written to stderr.

## 11. Testing each kind of result separately

A command test suite should verify each layer independently:

1. **Business result:** the service returns the expected object or throws the expected exception for the given input.
2. **Output:** the command prints the expected information, format, and published schema.
3. **ExitStatus:** the command returns `ExitStatus.OK` on success and the appropriate status on failure.
4. **Process exit code:** the non-interactive application returns the code expected by scripts/CI when the JAR exits.

### Testing output and commands

Spring Shell provides `@ShellTest`, `ShellTestClient`, and `ShellAssertions` to send commands and assert terminal content. You can use them to verify the output of `invoice show`, error messages, and that the command does not invoke the service when input is invalid.

### Testing process exit codes

Process exit codes should be tested at the process level. Spawn a child process running the JAR for these cases:

| Test case | Command | What to verify |
|---|---|---|
| Success | `invoice show --id=42` with an existing invoice | Output is correct and process code equals `0`. |
| Business error | Non-existent ID | Message is correct and process code is non-zero per the application contract. |
| Invalid syntax | Missing option or wrong data type | Runner must not silently treat it as success. |
| Unknown command | Typo in command name | Process code reflects the command invocation failure. |
| JSON output | `--format=json` | stdout is parseable and the exit code remains accurate. |

In process-level tests, read `Process.exitValue()` after `waitFor()` completes. Also capture stdout and stderr separately to confirm machine-readable output is not mixed with logs.

## 12. Result design rules for CLIs

- Have services return strongly typed business results.
- Have commands decide how to present results to the user.
- Use `CommandContext.outputWriter()` when you need to explicitly write output.
- Use `ExitStatus` to represent the execution status of a command.
- Use `ExitStatusExceptionMapper` to map expected exceptions to consistent statuses and descriptions.
- Define the process exit code policy separately at the application boundary.
- Keep stdout reserved for payloads that scripts parse; use logging/stderr for diagnostics.
- Test both command-level status and process-level exit codes.
- Maintain a stable exit code table and document how to handle each code.

## Conclusion

Business results, output, `ExitStatus`, and process exit codes serve four different purposes. The service produces business data; the command formats and writes content; Spring Shell uses `ExitStatus` to represent execution outcomes; and the operating system receives the process exit code when the application terminates. `ExitStatusExceptionMapper` helps standardize command errors, but it does not automatically configure the JVM exit code. When building a CLI for scripts or CI, design each layer clearly and test the non-interactive process as a real application.

## References

- [Spring Shell 4.0.4 – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.0.4 – Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html)
- [Spring Shell 4.0.4 – Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [Spring Shell 4.0.4 – Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.0.4 API – Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html)
- [Spring Shell 4.0.4 API – ExitStatus](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html)
- [Spring Shell 4.0.4 API – ExitStatusExceptionMapper](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/exit/ExitStatusExceptionMapper.html)
- [Spring Shell 4.0.4 API – CommandExecutionException](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutionException.html)
- [Spring Shell 4.x – Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell issue #1391 – NonInteractiveShellRunner wrong exit value on parse errors](https://github.com/spring-projects/spring-shell/issues/1391)
- [Spring Boot – Application Exit and ExitCodeGenerator](https://docs.spring.io/spring-boot/reference/features/spring-application.html)
