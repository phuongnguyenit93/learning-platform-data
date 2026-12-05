# Invoking the Handler Method and Converting the Result into Display Output

## 1. Flow from Command to Output

A command typically begins with a line of text entered by the user, such as `product show SKU-001`. Spring Shell parses the command line, looks up the corresponding command, converts arguments and options into Java parameters, and invokes the handler method. Once the method completes, the result is written to the shell so the user can read it.

In Spring Shell 4.x's annotation model, a method annotated with `@Command` is the business entry point. Spring Shell creates a command adapter for that method. The adapter receives `CommandContext`, maps input data into the method's parameters, invokes the method on the Spring bean, and handles the execution result.

~~~mermaid
flowchart TD
    A[User enters command] --> B[CommandParser parses input]
    B --> C[CommandRegistry finds command]
    C --> D[CommandContext holds parsed input]
    D --> E[MethodInvokerCommandAdapter maps parameters]
    E --> F[Invoke @Command method]
    F --> G[Method calls service and runs business logic]
    G --> H{Return type}
    H -->|Has return value| I[Adapter writes value to shell output]
    H -->|void| J[Method writes via outputWriter]
    I --> K[Command adapter returns ExitStatus]
    J --> K
    K --> L[CommandExecutor passes status to ShellRunner]
~~~

An important distinction is that a **command method's return value** and a **command's `ExitStatus`** serve different purposes. For example, the method might return a `String` to display a message, while the command adapter returns `ExitStatus` to inform the executor whether the operation succeeded or failed.

## 2. How Does Spring Shell Invoke a `@Command` Method?

Example of declaring a command to inspect product details:

~~~java
package com.example.inventory;

import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ProductCommands {

    private final ProductService productService;

    public ProductCommands(ProductService productService) {
        this.productService = productService;
    }

    @Command(
            name = "product show",
            description = "Display information for a product",
            group = "Inventory")
    public String show(
            @Argument(index = 0, description = "Product SKU") String sku) {
        Product product = productService.findBySku(sku);

        return "SKU: " + product.sku()
                + "\nName: " + product.name()
                + "\nStock: " + product.quantity();
    }
}
~~~

Suppose the user enters:

~~~text
shell:>product show SKU-001
~~~

Spring Shell performs the following steps:

1. Parses `product show` as the command name and `SKU-001` as the argument at index 0.
2. Looks up the registered command in `CommandRegistry`.
3. Binds the argument value into the `sku` parameter according to the `@Argument` declaration.
4. Invokes `show(...)` on the Spring-managed `ProductCommands` bean.
5. The method calls `ProductService` to retrieve data, then builds the result string.
6. The returned `String` value is written to the shell's output.

Sample output:

~~~text
SKU: SKU-001
Name: Mechanical keyboard
Stock: 18
~~~

The command class does not need to manually split `product show SKU-001`. Spring Shell handles finding the command and mapping arguments to parameters. The method can focus on calling the service and deciding what content to display.

## 3. Methods Returning a Value: The Shell Displays the Result

For annotation-declared commands, if a method returns a value, Spring Shell sends that value to the shell output. For simple messages, `String` is the easiest return type to control and read.

~~~java
@Command(name = "hello", description = "Greet user")
public String hello(
        @Option(longName = "name", defaultValue = "friend") String name) {
    return "Hello, " + name + "!";
}
~~~

When invoking `hello --name=Lan`, the shell displays:

~~~text
Hello, Lan!
~~~

Other data types can be returned if their content is suitable for display. However, for complex business results, do not rely on an object's default `toString()` to provide a stable UI. Explicitly format a string with clear labels, field ordering, and line breaks.

For example, instead of returning a `Product` object directly, you can construct a display string:

~~~java
@Command(name = "product status")
public String status() {
    Product product = productService.findFeaturedProduct();
    return "Product: " + product.name()
            + "\nSKU: " + product.sku()
            + "\nQuantity: " + product.quantity();
}
~~~

The returned value is content intended for a CLI user. If a command needs to produce data for another system to consume, define a stable output format and handle exit codes explicitly; do not treat printed text as an implicit data protocol.

## 4. `void` Methods: Actively Writing Content via CommandContext

If a method returns `void`, there is no return value for Spring Shell to display automatically. In this case, the command can accept `CommandContext` and write content via `outputWriter()`.

~~~java
import java.io.PrintWriter;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;

@Command(name = "product list", description = "List products")
public void list(CommandContext context) {
    PrintWriter writer = context.outputWriter();

    writer.println("SKU-001  Mechanical keyboard  18");
    writer.println("SKU-002  Wireless mouse  32");
    writer.flush();
}
~~~

`CommandContext` holds information for the current invocation. In Spring Shell 4.x, the context provides components such as:

- `parsedInput()`: the command-line data after parsing.
- `commandRegistry()`: the registry holding the application's commands.
- `outputWriter()`: a `PrintWriter` for writing content to the shell.
- `inputReader()`: the component for reading input within the shell session.
- Methods such as `getOptionByName(...)`, `getOptionByLongName(...)`, `getOptionByShortName(...)`, and `getArgumentByIndex(...)` to manually read parsed options or arguments when the command accesses data through the context.

For annotated commands, declare `@Option` and `@Argument` on method parameters when you want Spring Shell to map inputs directly. `CommandContext` is useful when reading runtime metadata or writing custom output.

Use the `PrintWriter` from the context rather than writing directly to `System.out`, because this writer is wired into the shell's output mechanism and is much easier to control in tests. Call `flush()` after writing to ensure content is pushed to the output stream when needed.

## 5. Choosing Between a Return Value and outputWriter

Both approaches send results to the terminal, but they suit different situations.

| Need | Recommended approach | Reason |
|---|---|---|
| Returning a short message or computed result | Method returning `String` or an appropriate value | Concise code; the output is centered at the `return` statement. |
| Presenting multiple lines incrementally | `void` and `CommandContext.outputWriter()` | Allows writing parts step by step during processing. |
| Printing tables or long lists | `outputWriter()` combined with formatting logic | Full control over column alignment, headers, and line wrapping. |
| Displaying progress while a task is running | `outputWriter()` | Allows writing and flushing multiple times while processing. |
| Producing tightly controlled output | Building a formatted string or using the writer | Full control over labels, field ordering, and formatting. |

Avoid both returning a value and writing the same content through `outputWriter()`, as the user might see duplicate output. Choose one primary output channel per command.

## 6. Distinguishing Display Output from ExitStatus

In Spring Shell 4.x, the execution contract at the `Command` layer is:

~~~java
ExitStatus execute(CommandContext commandContext) throws Exception;
~~~

`ExitStatus` describes the execution status of a command, consisting of a code and a description. It is not the result string the user wants to read. For annotation-declared commands, `MethodInvokerCommandAdapter` performs the method invocation and adapts the result into the `Command` contract; `CommandExecutor` receives the `ExitStatus` from the command.

Example of the difference:

~~~java
@Command(name = "stock check")
public String checkStock() {
    return "Stock is sufficient";
}
~~~

Here:

- `"Stock is sufficient"` is the method's return value, used as display content.
- `ExitStatus` is the status returned by the command adapter to `CommandExecutor` to indicate whether execution succeeded or errored.

If you build a command manually with `AbstractCommand`, you directly implement `doExecute(CommandContext)` and return an `ExitStatus`:

~~~java
@Bean
Command stockCheckCommand(StockService stockService) {
    return new AbstractCommand("stock check", "Check stock") {
        @Override
        public ExitStatus doExecute(CommandContext context) {
            int quantity = stockService.availableQuantity();
            println("Available quantity: " + quantity, context);
            return ExitStatus.OK;
        }
    };
}
~~~

With this programmatic style, `println(...)` writes the output content and `ExitStatus.OK` indicates the command finished successfully. This is a different model from an annotated method returning `String`, though both ultimately converge onto the `Command` contract for shell execution.

## 7. Handling Exceptions During Method Invocation

Command methods can encounter errors when calling services, reading files, accessing databases, or communicating with external systems. If an exception escapes the method, command execution enters the error branch.

In Spring Shell 4.x, you can use `ExitStatusExceptionMapper` to translate exceptions into an `ExitStatus` with an appropriate code and description. The mapper can be declared as a Spring bean and referenced by name in `@Command`.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class ShellErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper commandErrorMapper() {
        return exception -> {
            if (exception instanceof ProductNotFoundException) {
                return new ExitStatus(4, "Product not found");
            }
            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
~~~

Attach the mapper to the command:

~~~java
@Command(
        name = "product show",
        description = "Display product information",
        exitStatusExceptionMapper = "commandErrorMapper")
public String show(@Argument(index = 0) String sku) {
    Product product = productService.findBySku(sku);
    return "Product: " + product.name();
}
~~~

In production applications, distinguish user-recoverable errors, such as a nonexistent product code or invalid input, from infrastructure errors such as a lost database connection. Do not expose stack traces or secrets like connection strings and tokens to end users. Technical details can be written to logs while returning a concise message and appropriate status code.

The mapper determines `ExitStatus`; if you want to print additional specific guidance to the terminal, write the message via the output writer where appropriate or organize an error-handling layer following a consistent application convention.

## 8. Formatting Display Output

Command results should be designed for the reader. A simple message may need only one line. When displaying business data, keep field ordering consistent and use labels to avoid confusion.

Example of formatting a product:

~~~java
private String formatProduct(Product product) {
    return "Product SKU : " + product.sku() + "\n"
            + "Name        : " + product.name() + "\n"
            + "Stock       : " + product.quantity() + "\n"
            + "Status      : " + product.status();
}
~~~

When output includes many records, avoid ad-hoc string concatenation scattered across business classes. Extract formatting into a dedicated method or specialized formatter so presentation can change without altering business rules.

Some helpful principles:

- Include units of measurement in output, such as `18 items`, `2.5 GB`, or `350 ms`.
- Use clear labels for easily confused values.
- For long lists, print column headers and align columns consistently.
- When there is no data, display a clear empty state instead of blank output.
- Keep machine-readable output stable if the command is called from scripts; avoid adding banners or decorative lines to formats that scripts parse.
- Do not include passwords, tokens, personal information, or sensitive data in ordinary output.

## 9. Testing the Handler Method and Output Content

Test two parts separately: the business logic performed by the service, and the command's behavior when calling the service and producing output.

For Spring Shell commands, you can use Spring Shell testing utilities such as `@ShellTest`, `ShellTestClient`, and `ShellAssertions` to send commands and inspect the rendered display. Illustrative example:

~~~java
@SpringBootApplication
class InventoryApplication {

    @Command(name = "hello")
    public String hello() {
        return "Hello from shell";
    }
}

@ShellTest
@ContextConfiguration(classes = InventoryApplication.class)
class GreetingCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void shouldDisplayGreeting() throws Exception {
        ShellScreen screen = client.sendCommand("hello");

        ShellAssertions.assertThat(screen)
                .containsText("Hello from shell");
    }
}
~~~

Testing should cover:

1. Invoking the command with valid input and verifying the handler method executes.
2. Verifying returned content renders properly, including line breaks and labels.
3. For commands using `outputWriter()`, confirming all content was written to the shell.
4. Simulating the service throwing an exception and confirming the error maps to a message or `ExitStatus` as configured.
5. Testing not-found cases and empty-list cases.

When testing a full Spring Boot application, pick an appropriate shell mode so the runner does not block waiting for interactive input in an automated test environment. Focused command tests with `ShellTestClient` let you send multiple commands in the same test context and assert on the screen after each invocation.

## 10. Workflow for Implementing a Command with Clear Output

When creating a new command, you can follow this sequence:

1. Identify the inputs provided by the user and declare them with `@Argument` or `@Option`.
2. Call the business service from the command method; keep business rules in the service.
3. Choose the return style. Use `String` when returning a single display result; use `void` and `CommandContext.outputWriter()` when writing multiple parts or controlling the output stream.
4. Format data into messages with clear labels, units, and field ordering.
5. Define exception handling and `ExitStatus` codes so scripts can detect success or failure.
6. Test both display content and execution status.

## Conclusion

Spring Shell 4.x parses the command line, finds the command, and invokes the handler method via a command adapter. For `@Command` methods, the return value is sent to the shell output; `void` methods can actively write via `CommandContext.outputWriter()`. `ExitStatus` represents the command's execution status, separate from the text visible to the user. By cleanly separating business logic, output formatting, and exit status, commands remain readable, testable, and reliable both interactively and in scripts.

## References

- [Spring Shell 4.x – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.x – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.x – Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [Spring Shell 4.x – Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html)
- [Spring Shell 4.x – Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.x API – MethodInvokerCommandAdapter](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/adapter/MethodInvokerCommandAdapter.html)
- [Spring Shell 4.x API – CommandExecutor](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutor.html)
- [Spring Shell 4.x – Testing](https://docs.spring.io/spring-shell/reference/testing.html)
