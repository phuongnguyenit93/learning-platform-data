# Returning a Result from the Handler Method vs. Writing Output Directly

A Spring Shell command can produce displayed content in two ways. The first is returning a value from the handler method so Spring Shell passes it through the result-handling mechanism. The second is writing content directly to the terminal using JLine's writer. Both approaches can deliver information to the user, but they differ in execution flow, formatting capabilities, testability, and how results are processed.

If a command only needs to display a final result such as a customer name, a total amount, or a formatted list, returning a value is usually the simplest approach. If a command needs to display multiple progress messages, status updates, or control when output is written and flushed, writing directly to the terminal is more suitable.

Spring Shell 3.3 has a ResultHandler mechanism to process return values. For ordinary data types, DefaultResultHandler acts as the fallback handler and uses Object.toString(). For special types, Spring Shell provides dedicated handlers, such as for AttributedCharSequence, TerminalSizeAware, and errors. If you need custom rendering for a domain result type, the application can register a corresponding ResultHandler<T>.

This lesson helps you:

- Describe the processing flow of a return value in Spring Shell.
- Distinguish return values from content written directly to the terminal.
- Choose an appropriate return type for commands that produce a single final result.
- Use Terminal.writer() or CommandContext.getTerminal() to write output.
- Use PrintWriter.flush() at the right moment when content must appear immediately.
- Avoid duplicate printing caused by both writing directly and returning a value.
- Customize how a result type is displayed using ResultHandler.
- Test rendered results and directly written output.
- Distinguish displayed messages from the command's exit code.

> Examples use Spring Shell 3.3.x and JLine 3.x. The CommandContext, ResultHandler, DefaultResultHandler, and ResultHandlerService APIs follow the Spring Shell 3.3.0 Javadoc; output writing follows the Spring Shell 3.3.4 documentation.

## 1. Two Ways for a Command to Produce Output

Suppose the user runs:

~~~text
orders total --id 1024
~~~

The command needs to display the order total. It can return a string:

~~~java
@ShellComponent
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @ShellMethod(key = "orders total", value = "Display order total.")
    public String total(@ShellOption("--id") long orderId) {
        BigDecimal total = orderService.totalOf(orderId);
        return "Total amount: " + total.toPlainString();
    }
}
~~~

The method does not call println itself. It returns a string. Spring Shell receives the return value and passes it to the result-handling mechanism for display.

Another command might write directly:

~~~java
@ShellComponent
public class ExportCommands {

    private final ExportService exportService;
    private final Terminal terminal;

    public ExportCommands(ExportService exportService, Terminal terminal) {
        this.exportService = exportService;
        this.terminal = terminal;
    }

    @ShellMethod(key = "orders export", value = "Export orders to a file.")
    public void export(@ShellOption("--file") Path file) throws IOException {
        PrintWriter writer = terminal.writer();
        writer.println("Preparing data...");
        writer.flush();

        exportService.exportTo(file);

        writer.println("Exported data to " + file);
        writer.flush();
    }
}
~~~

This method has a void return type. It uses the terminal's writer to print each message to the shell session. Because no final result is returned, Spring Shell does not need to render an additional value from this method.

## 2. Processing Flow When a Method Returns a Value

For a command returning a value, the processing flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[User invokes command] --> B[Spring Shell parses input and binds parameters]
    B --> C[Invoke command method]
    C --> D[Method returns object]
    D --> E[ResultHandlerService]
    E --> F{Find matching ResultHandler}
    F -->|Dedicated handler exists| G[Handler renders by result type]
    F -->|No dedicated handler| H[DefaultResultHandler]
    G --> I[Terminal output]
    H --> I
~~~

ResultHandler<T> is the contract for handling results from a method invocation. ResultHandlerService receives the result and selects an appropriate handler. Spring Shell 3.3 provides default handlers in ResultHandlerConfig.

Representative handlers:

| Result Type | Handler | Role |
|---|---|---|
| AttributedCharSequence | AttributedCharSequenceResultHandler | Renders JLine styled content |
| TerminalSizeAware | TerminalSizeAwareResultHandler | Renders results that adapt to terminal dimensions |
| Throwable | ThrowableResultHandler | Displays error messages |
| Parameter validation error | ParameterValidationExceptionResultHandler | Displays validation errors |
| General Object | DefaultResultHandler | Uses Object.toString() as fallback handler |

DefaultResultHandler is the fallback choice for objects without a dedicated handler. That means if you return a business object such as Order, the user may see the object's toString() string. That string is usually meant for debugging rather than a CLI interface.

Therefore, for simple results, return a formatted string. For domain data types that require consistent presentation across multiple commands, consider a dedicated ResultHandler.

## 3. When Should You Return a Result?

Returning a result fits when a command produces a final value that can be represented as an object:

- A confirmation message indicating a successful save.
- A metric such as a total amount, record count, or status.
- A formatted line or table.
- An object whose type has a registered result handler in the application.
- Content that can be tested independently prior to rendering.

Example service returning a result object:

~~~java
public record OrderTotal(long orderId, BigDecimal amount, String currency) {
}
~~~

The command can format that object into a human-readable string:

~~~java
@ShellMethod(key = "orders total")
public String total(@ShellOption("--id") long orderId) {
    OrderTotal result = orderService.calculateTotal(orderId);
    return "Order %d: %s %s".formatted(
            result.orderId(),
            result.amount().toPlainString(),
            result.currency());
}
~~~

Formatting stays in the command or a dedicated formatter. The service is only responsible for business logic and returning structured data.

### Do Not Rely on Object.toString() for User Output

You should not assume that every returned object will render in a user-friendly format. For example:

~~~java
public record Customer(String id, String name, String email) {
}

@ShellMethod(key = "customer find")
public Customer find(@ShellOption("--id") String id) {
    return customerService.findById(id);
}
~~~

Without a custom handler, the fallback handler may print something like:

~~~text
Customer[id=C102, name=Nguyen An, email=an@example.test]
~~~

This format exposes Java structure and can change whenever the record or class changes. If output is part of the CLI's public interface, format it explicitly or write a dedicated result handler.

## 4. When Should You Write Directly to the Terminal?

Writing directly fits when a command needs to control the timing of output:

- Displaying a message before starting a long-running operation.
- Printing multiple lines across stages.
- Updating progress or status while the command is running.
- Displaying content without creating a final result object.
- Using the JLine terminal API to write styled output or interact with the terminal.

Spring Shell 3.3 lets you retrieve the terminal from CommandContext:

~~~java
import java.io.PrintWriter;

import org.jline.terminal.Terminal;
import org.springframework.shell.command.CommandContext;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class MaintenanceCommands {

    @ShellMethod(key = "maintenance rebuild")
    public void rebuild(CommandContext context) {
        Terminal terminal = context.getTerminal();
        PrintWriter writer = terminal.writer();

        writer.println("Starting index rebuild...");
        writer.flush();

        // Perform work.

        writer.println("Index rebuild complete.");
        writer.flush();
    }
}
~~~

With @ShellMethod commands, you can also inject Terminal via the constructor as shown in the earlier example. Spring Shell 3.3 documentation illustrates both ways: retrieving the terminal from CommandContext or autowiring Terminal.

When using a Consumer<CommandContext> target in programmatic registration, the consumer returns no value. It can obtain the terminal from the context and write output:

~~~java
CommandRegistration.builder()
        .command("maintenance rebuild")
        .withTarget()
            .consumer(context -> {
                PrintWriter writer = context.getTerminal().writer();
                writer.println("Rebuilding index...");
                writer.flush();
            })
            .and()
        .build();
~~~

A Function<CommandContext, ?> target returns a value for Spring Shell to handle as the command result. A Consumer has no return value; if it needs to display content, the consumer writes to the terminal itself.

## 5. Terminal.writer() and System.out

You can write directly to the JVM's output using System.out. Spring Shell documentation notes this option as well. However, inside a Spring Shell command, Terminal.writer() is usually the better choice because it goes through the terminal used by the shell.

| Criterion | Terminal.writer() | System.out |
|---|---|---|
| Bound to the shell's terminal | Yes | Writes to JVM standard output |
| Available in CommandContext | Yes, via getTerminal() | Does not require context |
| Integrated with JLine terminal | Yes | Not directly |
| Suitable for command output | Recommended in Spring Shell documentation | Usable for simple output or environments needing no terminal abstraction |
| Testing with simulated terminal | Works well when writing to the test-provided terminal | May go to a stream different from the simulated screen |

If you mix System.out and Terminal.writer() in the same command, output ordering can become unpredictable because the two writers have separate buffers and paths. Pick one primary output channel per command.

Do not use System.out.println() as a replacement for a logger. Operational, debug, and diagnostic logs should go through a logging framework; terminal output is for the person using the CLI.

## 6. Using PrintWriter and flush

Terminal.writer() returns a PrintWriter. You can use print, println, printf, or other text-writing methods:

~~~java
PrintWriter writer = terminal.writer();

writer.println("Connecting...");
writer.printf("Read %d records.%n", count);
writer.flush();
~~~

println writes the content and a newline. printf allows template-based formatting. flush() pushes buffered data out to the underlying writer.

### When Should You Flush?

If a command prints a message and then performs a time-consuming operation, flush before that operation so the user sees the message immediately:

~~~java
writer.println("Loading data...");
writer.flush();

List<Order> orders = orderService.loadAll();

writer.printf("Loaded %d orders.%n", orders.size());
writer.flush();
~~~

You do not need to flush after every character or every field within a line. For short output, you can write multiple pieces and flush once. For continuous progress updates, flush at meaningful progress checkpoints.

## 7. Do Not Write Directly and Return the Same Message

A common mistake is both writing content to the terminal and returning a string containing that exact same content:

~~~java
@ShellMethod(key = "orders create")
public String create() {
    terminal.writer().println("Creating order...");
    terminal.writer().flush();

    Order order = orderService.create();

    return "Created order " + order.id();
}
~~~

This can be intentional if the command wants to show progress and then display a final result. But if you write directly and return the exact same content, the user will see duplicate messages:

~~~text
Created order 1024
Created order 1024
~~~

Clearly separate what is progress output from what is the final result. If only one final message is needed, return a string. If multiple messages are needed during execution, write progress directly and optionally return a distinct final result. If all content was written directly, use void so no extra result is rendered.

## 8. Customizing Display with ResultHandler

When multiple commands return the same object type and need the same formatting, you can register a ResultHandler<T> for that type. Spring Shell 3.3 auto-configuration collects ResultHandler<?> beans and registers them with ResultHandlerService.

For example, a command returning OrderReport:

~~~java
public record OrderReport(
        long orderId,
        String customerName,
        BigDecimal total,
        String status) {
}
~~~

The handler responsible for rendering:

~~~java
import java.io.PrintWriter;

import org.jline.terminal.Terminal;
import org.springframework.shell.ResultHandler;
import org.springframework.stereotype.Component;

@Component
public class OrderReportResultHandler implements ResultHandler<OrderReport> {

    private final Terminal terminal;

    public OrderReportResultHandler(Terminal terminal) {
        this.terminal = terminal;
    }

    @Override
    public void handleResult(OrderReport report) {
        PrintWriter writer = terminal.writer();
        writer.println("Order: " + report.orderId());
        writer.println("Customer: " + report.customerName());
        writer.println("Total: " + report.total().toPlainString());
        writer.println("Status: " + report.status());
        writer.flush();
    }
}
~~~

The command simply returns the object:

~~~java
@ShellMethod(key = "orders report")
public OrderReport report(@ShellOption("--id") long orderId) {
    return orderService.report(orderId);
}
~~~

Now the command method returns business data, while OrderReportResultHandler handles presentation. Other commands returning OrderReport can reuse the same rendering rules.

Only create a custom handler when the result type has a shared format or needs special handling. For a simple one-off message, returning a String is usually easier to read and maintain.

## 9. How Do Returning Results vs. Writing Directly Affect Testing?

For commands returning a value, you can unit-test the method to verify the generated data or string. However, a direct Java unit test does not prove that Spring Shell selected the right ResultHandler or rendered properly to the terminal.

For commands that write directly, calling the Java method and inspecting a return value is unhelpful because the method returns void. You must test through a simulated terminal to verify the writer emitted the expected content.

Spring Shell provides @ShellTest, ShellTestClient, and ShellScreen to run commands and inspect displayed output. For example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class OrderCommandsShellTest {

    @Autowired
    ShellTestClient client;

    @Test
    void displaysTheCommandResult() {
        var session = client.nonInterative("orders total --id 1024").run();

        assertThat(session.screen().lines())
                .anySatisfy(line ->
                        assertThat(line).contains("Total amount:"));
    }
}
~~~

The method name nonInterative in the Spring Shell 3.3.0 API is spelled as shown above. When upgrading to a newer version, check the corresponding API because the method name may have been fixed or deprecated.

To test commands that write directly, continue using ShellTestClient and inspect session.screen() after the command finishes. Since output flows through the shell's terminal, the test can verify messages written by Terminal.writer().

### Testing Each Layer Separately

| What to Verify | How to Test |
|---|---|
| Service produces accurate data | Unit-test the service |
| Command returns the right object/string | Unit-test the command method |
| Result handler formats properly | Unit-test the handler with a mock terminal/writer or test helper |
| Spring Shell renders the result properly | @ShellTest and ShellTestClient |
| Direct output appears in the right order | Test through simulated terminal |
| Colors, cursor, or complex layout | Test screen/terminal behavior and manually verify on target terminal when needed |

Do not merely test that a method returns a string and conclude terminal output is correct. Final output also depends on the result handler, terminal, and how the runner renders it.

## 10. Output and Exit Code Are Separate Concerns

A command can print an error message and still terminate with a success exit code if the application simply returns an ordinary string:

~~~java
@ShellMethod(key = "orders delete")
public String delete(@ShellOption("--id") long orderId) {
    if (!orderService.exists(orderId)) {
        return "Order not found: " + orderId;
    }
    orderService.delete(orderId);
    return "Deleted order " + orderId;
}
~~~

The string Order not found... is just result content. It does not automatically mean the command failed for scripts or CI.

If an error must be represented as a failure, use exception handling or Spring Shell's exit-code mapping mechanism. Do not rely on red text, an ERROR: prefix, or writing to System.err as the sole signal to calling systems.

Similarly, a command that directly writes a success message does not automatically produce a success or failure exit code based on the message text. Output is the interface for human readers; exit status is the control signal for shell scripts and external processes.

## 11. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Object renders as a Java-style string | No custom result handler; DefaultResultHandler uses toString() | Return a formatted string or register a ResultHandler<T> |
| Message appears twice | Writing to terminal and also returning the same content | Pick one approach per output piece; use void if everything was written |
| Progress messages only appear after command finishes | Writer is still buffering | Call flush() after checkpoints that should appear immediately |
| Output missing from test screen | Writing with System.out instead of simulated terminal | Use Terminal.writer() or test the proper standard output stream |
| Output and logs interleaved | Using multiple output channels without convention | Use terminal for user messages, logger for operational logs |
| Method test passes but terminal displays incorrectly | Tested return value only, not the result handler | Add @ShellTest and inspect ShellScreen |
| Table/object rendered via toString() | Returning a data type without a formatter | Write a formatter or dedicated result handler |
| Error message shown yet CI receives exit code 0 | Merely returning an error string | Use exception resolvers or exit-code mapping |
| Unstable output ordering | Mixing System.out and Terminal.writer() | Use one primary writer for the command |
| Background task writes to terminal after command finishes | Worker thread kept writer and keeps writing | Manage task lifecycle; only write while shell session is valid |
| Final line missing from output | Not flushing before stream ends or context closes | Flush after final content and check writer lifecycle |

## 12. Checklist for Choosing Output Approach

- Determine whether the command needs one final result or multiple messages during execution.
- Prefer returning String or a formatted type when only a single result is needed.
- Remember that Spring Shell routes return values through ResultHandlerService.
- Do not rely on Object.toString() as a public CLI contract if formatting must stay stable.
- Use ResultHandler<T> when a result type needs shared rendering logic.
- Use Terminal.writer() or the terminal from CommandContext when direct writing is needed.
- Use void if the command already wrote all of its content directly.
- Call flush() after progress messages that should appear right away.
- Do not write the same message via the terminal and return it redundantly.
- Do not mix System.out and Terminal.writer() without a clear reason.
- Use a logger for technical logs and the terminal for user-facing information.
- Test final output with @ShellTest and ShellTestClient.
- Verify exit codes separately from message text.
- Manage output writes from asynchronous tasks to avoid writing after the command ends.

## 13. Hands-On Exercise

Build two commands for orders:

1. Create the command orders total --id <id> returning a formatted total string.
2. Create the command orders export --file <path> writing start and completion messages via Terminal.writer().
3. Use PrintWriter.flush() after the start message so users see it before export completes.
4. Write a unit test for the service that calculates totals.
5. Write a unit test for the orders total method to check the returned string.
6. Write a @ShellTest to confirm the result string is rendered on the shell screen.
7. Write a test for the export command to confirm both messages appear through the simulated terminal.
8. Try removing flush() on the start message and observe the difference in tests or the terminal.
9. Create an OrderReport record and a ResultHandler<OrderReport> to render a multi-line report.
10. Have the command return OrderReport; verify Spring Shell invokes the registered handler.
11. Try returning an object without a custom handler and observe the toString() fallback.
12. Create a missing-order scenario; decide whether it is a normal business result or a command failure requiring a non-zero exit code.
13. Verify the command neither writes directly nor returns the same message twice.

Once completed, explain why return "File exported" and terminal.writer().println("File exported") follow different processing paths, and why a string containing error text does not automatically fail a command in scripts.

## References

- [Spring Shell 3.3 – Writing](https://docs.spring.io/spring-shell/reference/3.3/commands/writing.html): writing output using System.out, Terminal.writer(), and CommandContext.
- [Spring Shell 3.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): command methods returning values and results rendered in the shell.
- [Spring Shell 3.3.0 – CommandContext API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandContext.html): command context and the getTerminal() method.
- [Spring Shell 3.3.0 – ResultHandler API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/ResultHandler.html): contract for handling method invocation results.
- [Spring Shell 3.3.0 – DefaultResultHandler API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/result/DefaultResultHandler.html): fallback handler using Object.toString().
- [Spring Shell 3.3.0 – ResultHandlerConfig API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/result/ResultHandlerConfig.html): default result handlers.
- [Spring Shell 3.3.0 – SpringShellAutoConfiguration API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/SpringShellAutoConfiguration.html): registering ResultHandlerService from ResultHandler beans.
- [Spring Shell 3.3 – Testing](https://docs.spring.io/spring-shell/reference/3.3/testing.html): testing commands and output via test support.
