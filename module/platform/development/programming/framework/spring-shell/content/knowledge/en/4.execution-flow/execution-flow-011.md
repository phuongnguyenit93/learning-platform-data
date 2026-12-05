# Tracing a Complete Invocation to Understand Processing Order

When a user enters a Spring Shell command, the application performs multiple steps before and after calling the Java method. The shell receives the input line, parses syntax, locates the command, maps parameters, converts types, checks preconditions, and only then executes business logic. Finally, the result is written to the terminal or an error is handled according to the execution mode.

Understanding this order helps pinpoint where a failure occurs. If the user passes `--id abc` for a `long` parameter, the command method may never be called because type conversion fails. If `--id 0` converts successfully yet violates an application rule, the error occurs at the validation step. If the command runs but cannot find a record, the issue lies in business processing or data.

Spring Shell supports building CLIs by declaring commands, handling arguments, validation, help, and auto-completion, while allowing either interactive sessions or script-based execution. This lesson traces a single invocation from input to output so you know what each phase is responsible for and where to inspect.

After this lesson, you will be able to:

- Describe the primary phases of a command invocation.
- Distinguish parsing, parameter mapping, type conversion, and validation.
- Identify when the command method and business service are invoked.
- Trace results, exceptions, and exit codes in interactive or automated mode.
- Design logging and tests to isolate failures by phase.

> The examples use the `org.springframework.shell.standard` annotation API such as `@ShellComponent`, `@ShellMethod`, and `@ShellOption`, found in Spring Shell 2.x/3.x applications. Newer versions also support other command declaration models. Internal class names and runner details may change across versions, yet the observable boundaries in the processing flow remain useful when analyzing an invocation.

## 1. Looking at the Full Execution Flow

Suppose the user enters:

```text
order show --id 42 --verbose
```

The application needs to locate the `order show` command, extract `42` for `id`, enable verbose display mode, validate input, query the order, and display the result. Overall flow:

```mermaid
flowchart TD
    A[Terminal or script sends command line] --> B[Read and tokenize]
    B --> C[Resolve command name]
    C --> D[Map arguments and options]
    D --> E[Convert data types]
    E --> F[Validate input and preconditions]
    F --> G[Invoke command method]
    G --> H[Invoke business service]
    H --> I[Return result or raise error]
    I --> J[Format and display result]
    J --> K[Continue session or finish run]
```

This is a model for tracing behavior. Details such as availability checks, interceptors, exception handling, and exit-code translation are handled by framework components or runner configuration; exact internal ordering may vary by version and execution mode.

## 2. Preparing a Command to Trace

We will use a simple command that displays order information. The command accepts an order ID and an optional flag to select detail level:

```java
import java.util.Optional;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @ShellMethod(key = "order show", value = "Display order information.")
    public String show(
            @ShellOption(value = {"-i", "--id"}, help = "Order ID.") long id,
            @ShellOption(value = {"-v", "--verbose"}, arity = 0, defaultValue = "false",
                    help = "Display detailed information.") boolean verbose) {

        if (id <= 0) {
            throw new IllegalArgumentException("Order ID must be greater than 0.");
        }

        Order order = orderService.findById(id)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order #" + id + " not found"));

        if (verbose) {
            return "Order #" + order.id()
                    + " | Customer: " + order.customer()
                    + " | Status: " + order.status();
        }
        return "Order #" + order.id() + " | " + order.status();
    }
}
```

The domain object and service in this example can be defined as:

```java
import java.util.Optional;

public class Order {
    private final long id;
    private final String customer;
    private final String status;

    public Order(long id, String customer, String status) {
        this.id = id;
        this.customer = customer;
        this.status = status;
    }

    public long id() { return id; }
    public String customer() { return customer; }
    public String status() { return status; }
}

public interface OrderService {
    Optional<Order> findById(long id);
}
```

`OrderCommands` handles CLI input, checks simple preconditions, and delegates work to `OrderService`. The service handles data retrieval and business rules. In a real application, the service is typically an injected Spring bean; storage may be a repository or an external API.

## 3. Phase 1: Receiving the Command Line

In interactive mode, the terminal reader receives what the user types. Spring Shell commonly uses JLine to read lines, display prompts, handle keystrokes, and provide terminal features. In non-interactive mode, the command may come from startup arguments, a script, or another runner mechanism.

At this step, the shell obtains an input line such as:

```text
order show --id 42 --verbose
```

If the user types only part of a command and presses Enter, the shell still receives that line and the subsequent parsing step determines whether the syntax is valid. If the terminal cannot read input or the runner does not forward the line to the shell, the command method cannot be called yet.

## 4. Phase 2: Parsing Syntax and Tokenizing

The parser splits the input line into parts the shell can understand: command name, option names, option values, and positional arguments. Quotes let a string containing spaces count as a single value:

```text
customer create --name "Nguyen An" --note "Priority customer"
```

The value `Nguyen An` is a single logical token despite containing a space. Omitting quotes could cause the parser to split it into multiple tokens and map them incorrectly.

The parser must also handle quotes, escape characters, delimiters, and option syntax according to the version's configuration. Do not assume every terminal shell has identical quoting rules; test syntax in the actual terminals your application supports.

Errors in this phase typically include:

- Incomplete command-line syntax.
- Misspelled option names or missing option values.
- Values with spaces not enclosed in quotes.
- Token counts incompatible with parameter arity.

## 5. Phase 3: Resolving the Command

After tokenizing, Spring Shell identifies which command the user intends to invoke. Commands are registered in the command catalog via the application's declaration mechanism. With the legacy annotation API, `@ShellComponent` enables class discovery and `@ShellMethod` publishes methods as commands.

In our example, the primary command name is `order show`. If the method declares multiple keys, users can invoke it via any valid alias:

```java
@ShellMethod(
        key = {"order show", "order get"},
        value = "Display order information.")
public String show(@ShellOption(value = {"-i", "--id"}) long id) {
    return "Displaying order #" + id;
}
```

Both `order show` and `order get` route to the same method. If the name does not exist, the shell reports that the command is unrecognized; the method body is not executed.

When investigating resolution failures, compare the name the user typed with registered keys and verify whether Spring scanned the command class. The `help` command is a quick way to inspect the command catalog.

## 6. Phase 4: Mapping Arguments and Options to Parameters

Once the command is identified, Spring Shell matches input values to method parameters. Positional arguments match by order; named options match by declared names and aliases.

Given the signature:

```java
public String show(
        @ShellOption(value = {"-i", "--id"}) long id,
        @ShellOption(value = {"-v", "--verbose"}, arity = 0,
                defaultValue = "false") boolean verbose)
```

The command line:

```text
order show --id 42 --verbose
```

is mapped to:

| Java parameter | Received value | Source |
|---|---|---|
| `id` | `42` | `--id 42` |
| `verbose` | `true` | `--verbose` flag supplied |

If the user omits `--verbose`, the default value is `false`. If the user omits `--id` when that parameter is required, the shell reports missing input and does not invoke the command method.

For positional arguments, parameter ordering is critical. For named options, long names make scripts readable and less order-dependent:

```text
order show 42
order show --id 42
```

Design a consistent syntax style per command. When combining positional arguments and options, help documentation must clarify what the user needs to supply.

## 7. Phase 5: Converting Data Types

Tokens from the terminal start out as text. Spring Shell uses its conversion mechanism to turn values into Java parameter types. For instance, the string `42` is converted to `long`, while `true` or the presence of a boolean flag maps to `boolean` according to supported syntax.

Several examples:

| Input token | Parameter type | Result |
|---|---|---|
| `42` | `long` | `42L` |
| `20` | `int` | `20` |
| `true` | `boolean` | `true` |
| `2026-11-26` | `LocalDate` | November 26, 2026 if a matching converter is registered |
| `abc` | `long` | Conversion fails |

Common types are typically supported by the framework; custom application domain types may require a custom converter. If conversion fails, the shell can report an error before invoking the command method.

Distinguish these two situations:

```text
order show --id abc
order show --id -1
```

In the first line, `abc` cannot convert to `long`, so the error occurs in type conversion. In the second line, `-1` is a valid integer in terms of data type; the application must enforce the positive `id` rule in the validation step.

## 8. Phase 6: Validation and Availability Preconditions

Successful conversion only proves a value can be represented by the Java type. It does not prove the value is valid under business rules. For example, `id = -1` is a valid `long` yet may not be an acceptable order ID.

Simple input rules can be checked directly inside the command:

```java
if (id <= 0) {
    throw new IllegalArgumentException("Order ID must be greater than 0.");
}
```

For rules belonging to business logic, place checks inside the service so other callers such as REST APIs, batch jobs, or commands share one rule. If the project integrates Bean Validation or method validation, configure the corresponding validation mechanism properly; do not assume parameter constraint annotations run automatically if the application has not enabled that integration.

### Checking Command Availability

A command may only be allowed to run when the application is in an appropriate state. Spring Shell provides `Availability` and `@ShellMethodAvailability` in the legacy annotation model:

```java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellMethodAvailability;

private boolean exportReady;

@ShellMethod(key = "order export", value = "Export order data.")
@ShellMethodAvailability("exportAvailability")
public String export() {
    return "Exporting order data.";
}

public Availability exportAvailability() {
    return exportReady
            ? Availability.available()
            : Availability.unavailable("data source is not configured");
}
```

Availability indicates whether the command can be invoked in the current state and may be queried by the framework during operations such as help, auto-completion, or execution. Therefore, do not assume the provider is invoked only once per command entry. Providers should be fast, side-effect free, and read only the necessary state.

Availability also does not replace validation or business authorization checks. State can change between the check and when the service performs the action; the service must still verify critical preconditions before mutating data.

## 9. Phase 7: Invoking the Command Method and Service

Once the command is resolved, parameters are mapped, and required preconditions are met, Spring Shell invokes the Java method. From here, application code begins executing command logic.

In the `order show` example, the method performs three steps:

1. Checks that `id` is greater than 0.
2. Calls `orderService.findById(id)` to retrieve the order.
3. Builds the result string based on the value of `verbose`.

The service may query repositories, call APIs, check permissions, apply domain rules, or execute transactions. If an operation requires a transaction, place the transaction boundary on the appropriate service, such as with `@Transactional`; invoking a method from the shell does not automatically make the entire execution transactional.

Keep command methods thin so the invocation flow stays easy to follow. Reusable business rules belong in services. This also allows unit-testing services without spinning up a terminal or command parser.

## 10. Phase 8: Processing Results and Display

The command method returns a value. In the example above, the return type is `String`, so the shell can render that content in the terminal. For structured data or tables, the application can use result types and rendering mechanisms suited to its Spring Shell version.

Sample output:

```text
my-shell:> order show --id 42
Order #42 | SHIPPED

my-shell:> order show --id 42 --verbose
Order #42 | Customer: Nguyen An | Status: SHIPPED
```

Return values and display presentation are related but distinct concepts. The command produces the result; the shell or renderer decides how to write it to the terminal. If output forms a stable interface that scripts or users parse, keep formatting consistent and consider providing machine-readable formats such as JSON or CSV.

## 11. Phase 9: Handling Exceptions and Exit Codes

Errors can occur in multiple phases, and not every error passes through the command method:

| Phase | Error example | Has the command method run? |
|---|---|---|
| Reading/parsing command line | Invalid syntax, unclosed quote | Not yet |
| Command resolution | `order show` does not exist | Not yet |
| Parameter mapping | Missing `--id`, unsupported option | Not yet |
| Type conversion | `--id abc` cannot convert to `long` | Not yet |
| Validation inside command | `id <= 0` | Entered method |
| Service/business logic | Order not found or database error | Entered method |
| Output rendering | Renderer cannot handle return type | Method may have finished |

Spring Shell handles exceptions to surface errors to the user according to the version's mechanisms and configuration. In real applications, distinguish syntax/input errors, predictable business errors, and unexpected system errors. Messages should be clear enough for users to know how to fix them, without leaking stack traces, connection details, or sensitive data in production environments.

In interactive mode, after displaying a result or error, the shell typically waits for the next command. In script or non-interactive mode, the runner may exit after processing; the process exit code must reflect success or failure per application policy. Do not infer exit codes solely from printed text. Inspect the exit-code mechanism of your runner and write tests for both success and failure cases.

## 12. Tracing the Flow with Logs

Structured logging connects events across an invocation. You can log when the command starts, when the service finishes, and the overall outcome:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

private static final Logger log = LoggerFactory.getLogger(OrderCommands.class);

@ShellMethod(key = "order show", value = "Display order information.")
public String show(
        @ShellOption(value = {"-i", "--id"}) long id) {
    long startedAt = System.nanoTime();
    log.info("Starting order show, id={}", id);
    try {
        Order order = orderService.findById(id)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order #" + id + " not found"));
        return "Order #" + order.id() + " | " + order.status();
    } catch (RuntimeException ex) {
        log.warn("order show failed, id={}, reason={}", id, ex.getMessage());
        throw ex;
    } finally {
        long elapsedMs = (System.nanoTime() - startedAt) / 1_000_000;
        log.info("Finished order show, id={}, elapsedMs={}", id, elapsedMs);
    }
}
```

This logging snippet measures execution time of the command body and the synchronous service call inside it. It does not measure how long the user spent typing the command or the parser steps before the method began. To observe the full lifecycle, combine logs across the runner, command, service, and integration components.

When logging:

- Use a correlation ID or request ID if the application handles concurrent invocations.
- Log the command name, appropriate resource identifier, and execution duration.
- Avoid logging passwords, tokens, personal data, or the full command line if it might contain secrets.
- Do not log the same exception at every layer if that produces duplicate entries; pick one layer responsible for recording errors.
- Use `DEBUG` for detailed diagnostic traces and `WARN`/`ERROR` for situations needing attention.

## 13. Testing Each Boundary in the Flow

Good tests clearly target their scope: testing the command method, the service, or full shell integration. You do not need to spin up a terminal for every unit test.

| Test type | Scope | Example |
|---|---|---|
| Service unit test | Business rules and data access using mocked dependencies | `findById` returns an order, returns empty, or repository throws an error. |
| Command unit test | Validation and how the command calls the service | `id <= 0` is rejected; valid `id` is forwarded to the service. |
| Shell integration test | Parser, command registration, binding, converters, and output | Invoke `order show --id 42` via the version's test client or test harness. |
| Non-interactive test | Result and exit code during automated execution | Succeeding command returns code 0; failing command maps to non-0 code per configuration. |

Scenarios to include in the test suite:

1. Valid command with all options provided.
2. Valid command omitting options that have default values.
3. Missing required option.
4. Value that cannot convert to the parameter type.
5. Convertible value that violates validation.
6. Unavailable command.
7. Service failing to find data or raising an infrastructure error.
8. Output and exit code in script mode.

Integration tests should use the test client/harness documented for your exact Spring Shell version. Testing API names can change; verify project dependencies and version before choosing specific test classes.

## 14. Hands-On Exercise

Create an `invoice show` command to display an invoice. Requirements:

1. Accept `--id` of type `long` and `--detail` of type `boolean`, defaulting to `false`.
2. Test with a valid ID, negative ID, nonexistent ID, and non-numeric value.
3. Record clearly which cases reached the command method and which cases were rejected earlier by the parser or converter.
4. Extract invoice lookup into `InvoiceService`.
5. Add an availability condition so exporting invoices is permitted only when the data source is ready.
6. Log processing duration and invoice ID while avoiding sensitive information.
7. Write unit tests for the service and integration tests for command syntax.
8. Run the command in both interactive and script modes, verifying output and exit code.

When reviewing results, explain at which step any error occurred, which components ran, and whether subsequent steps executed.

## References

- [Spring Shell 3.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): declaring and executing commands.
- [Spring Shell 3.3 – Command Availability](https://docs.spring.io/spring-shell/reference/3.3/commands/availability.html): controlling command availability by state.
- [Spring Shell 3.3 – Command Syntax](https://docs.spring.io/spring-shell/reference/3.3/commands/syntax.html): argument and option syntax and input parsing in the new command model.
- [Spring Framework – Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html): integrating Bean Validation in Spring applications.
- [Spring Framework – Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): placing transaction boundaries at the service layer.
