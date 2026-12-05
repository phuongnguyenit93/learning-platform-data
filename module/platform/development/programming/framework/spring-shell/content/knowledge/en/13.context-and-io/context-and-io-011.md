# Designing Output Classes to Be Testable Independently of the Terminal

A Spring Shell command often needs to display data to users: lists of records, reports, status updates, or operation results. If the formatting class calls `System.out` itself, retrieves `Terminal`, or depends directly on `CommandContext`, testing it will require spinning up a shell environment or intercepting global output streams.

A more testable design separates content generation from terminal wiring. The output class accepts a standard Java writing abstraction such as `Writer`; the Spring Shell command passes in the writer obtained from the context. During unit testing, you can pass a `StringWriter` to capture content in memory and assert on the result without starting a terminal.

## The Problem with Coupling Output Classes to the Terminal

A class responsible for formatting a report does not need to know where the report is being sent. If that class directly uses `System.out` or JLine `Terminal`, it becomes tied to a specific runtime environment:

```java
public class CustomerReportPrinter {

    public void print(List<Customer> customers) {
        System.out.println("ID | NAME | STATUS");
        for (Customer customer : customers) {
            System.out.println(customer.id() + " | "
                    + customer.name() + " | "
                    + customer.status());
        }
    }
}
```

The code above works inside a terminal, yet tests struggle to verify output without redirecting `System.out`. Redirecting a global stream can also interfere with parallel tests or other components writing logs. If the class touches `Terminal` or `CommandContext` directly, unit tests must construct Spring Shell/JLine infrastructure objects even when the only goal is verifying formatting.

Signs that an output class is overly coupled to the terminal:

- The class accesses `System.out` or `System.err` directly.
- The class creates or injects JLine `Terminal` merely to write text.
- A business class accepts `CommandContext` just to print a report.
- Tests must boot the shell solely to assert on headers, columns, or a single line's content.
- An output class stores one invocation's writer in a field for reuse in later calls.

The goal is for the output class to care only about the content to write and the destination writer's contract; the command is responsible for bridging that contract to Spring Shell.

## Separating Business Logic, Formatting, and Terminal Adapter

An output pipeline can be split into three parts:

1. **Business service** queries or prepares data, such as a list of customers.
2. **Formatting/output class** turns objects into text in a stable format and writes to a supplied `Writer`.
3. **Command adapter** obtains the writer from `CommandContext`, invokes the output class, and flushes output per the shell lifecycle.

```mermaid
flowchart TD
    U[User invokes command] --> C[Spring Shell command adapter]
    C --> S[CustomerService]
    S --> M[List of CustomerReportRow]
    M --> W[CustomerReportWriter]
    C -->|passes outputWriter| W
    W --> O[Writer]
    O --> T[Terminal or shell output]
    O --> F[File writer]
    O --> X[StringWriter in unit test]
```

`CustomerReportWriter` does not need to know whether the target is a terminal, a file, or memory. All of those environments can be represented by `java.io.Writer`. As a result, the same formatting logic can be reused in commands, file exports, or tests.

## Where Does Spring Shell Provide the Writer?

In Spring Shell 4.x, `CommandContext` is a record holding runtime data for a command invocation. One component of the record is `PrintWriter outputWriter`, accessed via `context.outputWriter()`.

```java
@Command(name = "hello")
public void hello(CommandContext context) {
    context.outputWriter().println("Hello!");
    context.outputWriter().flush();
}
```

Spring Shell documentation recommends using the `PrintWriter` obtained from `CommandContext` to write command output. This lets the shell manage the output stream; writing straight to `System.out` hits the JDK's global stream and can bypass the shell-provided output writer.

In Spring Shell 3.4.x, access differs: `CommandContext` provides the JLine `Terminal`, and you obtain the writer via `context.getTerminal().writer()`. For `Consumer` targets, the context passed to the target also provides the terminal for writing output. When upgrading to 4.x, use `context.outputWriter()`; do not copy 3.x terminal access calls verbatim into the 4.x API.

| Version | How to Obtain Writer from Command Context |
|---|---|
| Spring Shell 3.4.x | `context.getTerminal().writer()` |
| Spring Shell 4.x | `context.outputWriter()` |

`PrintWriter` extends `Writer`, so you can pass `context.outputWriter()` into any class expecting a `Writer`. This creates a clean boundary where the output class does not need to import any Spring Shell or JLine types.

## Designing CustomerReportWriter to Accept a Writer

Suppose a service returns a list of report rows:

```java
public record CustomerReportRow(
        String id,
        String name,
        String status) {
}
```

The output class accepts the list and a `Writer`. The example below produces tab-separated column output. To prevent cell values from breaking row/column structure, backslashes, tabs, and newline characters in data are escaped according to the report's convention.

```java
import java.io.IOException;
import java.io.Writer;
import java.util.List;

import org.springframework.stereotype.Component;

@Component
public class CustomerReportWriter {

    public void write(List<CustomerReportRow> rows, Writer destination)
            throws IOException {

        destination.write("ID\tNAME\tSTATUS");
        destination.write(System.lineSeparator());

        for (CustomerReportRow row : rows) {
            writeCell(destination, row.id());
            destination.write('\t');
            writeCell(destination, row.name());
            destination.write('\t');
            writeCell(destination, row.status());
            destination.write(System.lineSeparator());
        }
    }

    private void writeCell(Writer destination, String value)
            throws IOException {
        String escaped = value == null ? "" : value
                .replace("\\", "\\\\")
                .replace("\t", "\\t")
                .replace("\r", "\\r")
                .replace("\n", "\\n");
        destination.write(escaped);
    }
}
```

This class has a single responsibility: converting report data into characters according to the chosen format. It creates no terminal, never touches `System.out`, does not accept `CommandContext`, and stores no `Writer` in a field. On each call, the caller provides the destination for that run.

`write()` neither closes nor flushes `destination`. The writer's lifecycle belongs to whoever created it:

- The command uses the Spring Shell-provided writer and flushes when output is complete.
- Tests use `StringWriter` and read its contents after the call.
- A file-writing task opens the writer with try-with-resources and closes it where the file is managed.

Example using the writer to generate a UTF-8 file:

```java
try (Writer fileWriter = Files.newBufferedWriter(
        outputPath, StandardCharsets.UTF_8)) {
    customerReportWriter.write(rows, fileWriter);
}
```

In this example, `CustomerReportWriter` does not need to know the file was opened via `Files.newBufferedWriter`. It only writes to the `Writer` contract; the code opening the file handles charset selection and closing the resource.

## Command Adapter Connecting the Writer to Spring Shell

The command adapter is the only place that needs to know about `CommandContext`. It fetches data from the service, passes the shell's writer to the output class, and flushes after writing:

```java
import java.io.IOException;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class CustomerReportCommands {

    private final CustomerService customerService;
    private final CustomerReportWriter reportWriter;

    public CustomerReportCommands(
            CustomerService customerService,
            CustomerReportWriter reportWriter) {
        this.customerService = customerService;
        this.reportWriter = reportWriter;
    }

    @Command(name = "customer-report", description = "Display customer report")
    public void report(CommandContext context) throws IOException {
        var rows = customerService.findReportRows();
        reportWriter.write(rows, context.outputWriter());
        context.outputWriter().flush();
    }
}
```

`CustomerService` is the application's business service and `findReportRows()` returns `List<CustomerReportRow>`. The command method acts as an adapter: it knows where Spring Shell supplies the writer, without formatting columns itself.

`PrintWriter` does not rethrow `IOException` from certain write operations; it records errors internally. In applications that need to detect output errors, check `checkError()` after flushing and translate failures into an appropriate response. Never let the formatting class close the shell's writer itself.

## Unit Testing with StringWriter

`StringWriter` is a `Writer` that writes into an in-memory string. Tests can instantiate `CustomerReportWriter` directly, pass a dummy list and a `StringWriter`, and assert on the resulting text. This test requires no Spring context, command registry, JLine, or terminal.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.io.StringWriter;
import java.util.List;

import org.junit.jupiter.api.Test;

class CustomerReportWriterTests {

    private final CustomerReportWriter reportWriter = new CustomerReportWriter();

    @Test
    void writesHeaderAndRows() throws Exception {
        var rows = List.of(
                new CustomerReportRow("C001", "Lan Nguyen", "ACTIVE"),
                new CustomerReportRow("C002", "Minh Tran", "INACTIVE")
        );
        var destination = new StringWriter();

        reportWriter.write(rows, destination);

        String expected = String.join(System.lineSeparator(),
                "ID\tNAME\tSTATUS",
                "C001\tLan Nguyen\tACTIVE",
                "C002\tMinh Tran\tINACTIVE",
                "");
        assertThat(destination.toString()).isEqualTo(expected);
    }
}
```

The test directly verifies the output contract: column order, header, row data, and line separators. When a test fails, you see the exact generated string without inspecting terminal screenshots.

### Testing an Empty List

A list with zero records still needs defined behavior. Under the current design, the writer outputs the header and no data rows:

```java
@Test
void writesOnlyHeaderWhenThereAreNoRows() throws Exception {
    var destination = new StringWriter();

    reportWriter.write(List.of(), destination);

    assertThat(destination.toString()).isEqualTo(
            "ID\tNAME\tSTATUS" + System.lineSeparator());
}
```

If product requirements call for displaying `No data available`, put that rule into the formatter/writer and add a corresponding test. The key is that empty output must have well-defined behavior independent of the terminal.

### Testing Special Characters

Values containing tabs or newlines can break table structure if left unhandled. Tests can verify escaping rules:

```java
@Test
void escapesTabsAndNewLinesInsideCells() throws Exception {
    var rows = List.of(
            new CustomerReportRow("C003", "Lan\tNguyen", "ACTIVE\nREVIEW")
    );
    var destination = new StringWriter();

    reportWriter.write(rows, destination);

    assertThat(destination.toString()).contains("Lan\\tNguyen");
    assertThat(destination.toString()).contains("ACTIVE\\nREVIEW");
}
```

The escaping rules in the example are an application-specific text format. If output must conform to CSV, JSON, or another interchange standard, use a dedicated library for that format rather than rolling a homegrown near-standard escaper.

## Testing the Command Adapter with ShellTestClient

Writer unit tests prove that formatting is independent of the terminal. However, they do not verify that Spring Shell registered the command, invoked the right service, and wired `CommandContext.outputWriter()` to the writer. That is the job of integration tests.

Spring Shell 4.x provides `@ShellTest`, `ShellTestClient`, `ShellScreen`, and `ShellAssertions` to execute commands as a user would and inspect displayed content.

```java
import static org.springframework.shell.test.ShellAssertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = CustomerCliTestConfiguration.class)
class CustomerReportCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void commandWritesReportToShellOutput() throws Exception {
        ShellScreen screen = client.sendCommand("customer-report");

        assertThat(screen).containsText("C001");
        assertThat(screen).containsText("Lan Nguyen");
        assertThat(screen).containsText("ACTIVE");
    }
}
```

`CustomerCliTestConfiguration` is a test configuration registering the command, writer, and a stub `CustomerService` returning fixed data. This test exercises the path from command invocation to shell output without needing a real terminal.

Split tests into layers:

| Test Layer | Components Verified | Tool / Output Target |
|---|---|---|
| Unit test | Formatting rules and content generation | `StringWriter` |
| Integration test | Command registration, service injection, and output context wiring | `@ShellTest`, `ShellTestClient` |
| End-to-end test | Process behavior and real terminal environment | Run the app as a process and capture output |

Do not run end-to-end tests for every formatting tweak. Only add end-to-end tests when requirements depend on real terminal properties, such as ANSI colors, window-width alignment, cursor movement, or interactive behavior.

## When to Return String Instead of Accepting a Writer?

Not every command needs a class writing directly to a writer. If output is small and can be assembled cleanly in memory, a pure formatter returning `String` is even simpler:

```java
public class CustomerReportFormatter {

    public String format(List<CustomerReportRow> rows) {
        StringBuilder result = new StringBuilder();
        result.append("ID\tNAME\tSTATUS");

        for (CustomerReportRow row : rows) {
            result.append(System.lineSeparator())
                    .append(row.id()).append('\t')
                    .append(row.name()).append('\t')
                    .append(row.status());
        }
        return result.toString();
    }
}
```

The command simply writes the result:

```java
@Command(name = "customer-report")
public void report(CommandContext context) {
    String text = formatter.format(customerService.findReportRows());
    context.outputWriter().println(text);
    context.outputWriter().flush();
}
```

Formatter tests can call `format()` and compare the returned string. This approach is easy to read and works well for small reports or moderately sized output.

| Design | Advantage | Best Fit |
|---|---|---|
| `format(...) -> String` | Simple, pure logic, trivial to test | Small output where building the full text up front is fine |
| `write(..., Writer)` | Writes sequentially without holding entire output in one String | Large reports, file exports, or potentially long output |
| Injecting `PrintWriter`/`Terminal` into formatter | Easy to call directly in one command, but coupled to shell environment | Only suitable for adapters or presentation layers genuinely needing terminal APIs |

If a formatter returns `String`, keep it from calling `System.out` itself. If a writer class takes a `Writer`, keep it from creating an internal `StringWriter` just to copy it out afterward; the caller chose the destination and should control it.

## Do Not Store a Command's Writer in a Singleton Bean

Spring beans are singleton-scoped by default. A writer obtained from `CommandContext` belongs to one specific command execution. Never store that writer in a field of a singleton bean for reuse:

```java
// Do not do this: writer belongs to a single command call yet is retained in the bean.
private Writer currentWriter;
```

The right design accepts the writer as a method parameter of `write()` on each call. That way, two independent executions can use two different writers and tests never share output state.

Likewise, never close `context.outputWriter()` inside the output class. Spring Shell manages the shell session's writer. Closing it mid-session can prevent subsequent commands from writing output.

## Distinguishing Content Output from Terminal Effects

Some output is pure textual data; other output controls how the terminal renders it:

| Output Type | Examples | Where to Handle |
|---|---|---|
| Plain content | Headers, data rows, messages | Terminal-independent formatter/writer |
| Structured format | TSV, CSV, JSON, plain-text tables | Dedicated formatter or formatting library |
| Colors, cursor, dynamic screen | ANSI colors, progress bars, terminal UI | Presentation adapter depending on terminal/JLine |
| File output | UTF-8 reports, file exports | Adapter opens the file and passes `Writer` to formatter |

If a formatting class decides colors, terminal width, or cursor coordinates, it is taking on UI responsibilities. You can extract a separate `TerminalPresenter` to apply colors/effects after the formatter produces the core content. Formatter unit tests need not check ANSI codes; presenter tests can use mock writers or integration tests as needed.

## Handling Errors When Writing Output

When an output class accepts a `Writer`, write operations can throw `IOException`. The class should propagate the error so the caller decides how to handle it, instead of printing stack traces or exiting the process itself.

With `StringWriter`, tests rarely hit I/O errors. With file writers, errors can arise from permissions, disk space, or devices. With Spring Shell's `PrintWriter`, I/O errors are recorded inside the writer; use `checkError()` after flushing if the application needs to verify writes succeeded.

Responsibilities should be divided as follows:

- The writer/formatter raises or propagates write errors.
- The command adapter decides how to turn errors into shell responses.
- Business services stay unaware of specific terminals or writers.
- Tests verify both expected output and error handling at the appropriate layer.

Never write error messages into the same machine-readable output stream if a command emits CSV/JSON to a pipeline. In that case, use a separate error channel or return an appropriate status code so the output format is not corrupted.

## Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Tests must redirect `System.out` | Output class writes directly to global stream | Pass a `Writer` or return `String` |
| Unit tests must boot Spring Shell | Formatter depends on `CommandContext` or `Terminal` | Move shell dependencies into the command adapter |
| Output only appears after another command runs | Writer was not flushed in the adapter | Flush `context.outputWriter()` after writing |
| Subsequent commands fail to print output | Writer class closed the shell-managed writer | Do not close a passed-in writer; only the resource owner closes |
| Two commands interleave output | Singleton bean kept a prior call's writer or used a static field | Pass the writer per invocation instead of holding it in a field |
| Data with tabs/newlines breaks columns | Missing escaping rules | Escape according to format or use standard CSV/JSON libraries |
| Formatting tests via ShellTestClient are overly complex | Using integration tests to verify string details | Test formatting with `StringWriter`; use ShellTestClient only for the adapter |
| Using `getTerminal()` in 4.x code | Copying 3.x output access API | Use `CommandContext.outputWriter()` in 4.x |

## Design and Testing Workflow

When building a command with complex output, follow this sequence:

1. Identify the data to display and the format expected by human users or scripts.
2. Separate business data from presentation; services return models instead of writing to the terminal.
3. Choose a formatter returning `String` for small output or a writer accepting `Writer` for streaming writes.
4. Keep `CommandContext` inside the command adapter and pass `context.outputWriter()` into the output class.
5. Let the command adapter flush the writer; never let the output class close a caller-owned writer.
6. Write unit tests with `StringWriter` covering headers, rows, empty lists, special characters, and formatting edge cases.
7. Write integration tests with `@ShellTest` and `ShellTestClient` to verify the command actually sends output to the shell.
8. Only add end-to-end tests with a real terminal when output depends on colors, cursor control, window dimensions, or JLine behavior.

When formatting is decoupled from the terminal, tests can verify content quickly and reliably. The command adapter still leverages the output writer managed by Spring Shell, while the exact same output class can target files or any other writer without changing formatting logic.

## References

- [Spring Shell 4.0.4 — Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html): recommends using `PrintWriter` from `CommandContext` and flushing after writing.
- [Spring Shell 4.0.3 API — CommandContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html): context record with `PrintWriter outputWriter()`.
- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html): `@ShellTest`, `ShellTestClient`, `ShellScreen`, and `ShellAssertions`.
- [Spring Shell 4.0.3 API — ShellTestClient](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html): sending commands and capturing screen output in tests.
- [Spring Shell 3.4.3 — Writing](https://docs.spring.io/spring-shell/reference/3.4/commands/writing.html): accessing the writer via JLine `Terminal` in the 3.x model.
