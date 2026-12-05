# PrintWriter from CommandContext in the 4.x Model

In Spring Shell 4.x, a command can write content directly to the shell through the **PrintWriter** obtained from **CommandContext**. This is the recommended approach when a command needs to actively control multi-line output, format tables, print results incrementally, or generate structured data. Instead of writing directly to **System.out**, the command uses the writer Spring Shell supplies for the current invocation.

This API lives in the **org.springframework.shell.core.command** package. **CommandContext** is a record containing runtime information for a command execution, including **outputWriter()** which returns **java.io.PrintWriter**. The CommandContext API was introduced in Spring Shell 4.0.0.

```java
@Command(name = "hello")
public void hello(CommandContext context) {
    context.outputWriter().println("Hello!");
    context.outputWriter().flush();
}
```

That short snippet demonstrates two core operations:

1. Obtain the writer from **context.outputWriter()**.
2. Write content using **PrintWriter** methods, then call **flush()** when data must be pushed out immediately.

## 1. Which Writer Does CommandContext Provide?

In Spring Shell 4.x, CommandContext is a record with these main components:

| Component | Type | Role |
| --- | --- | --- |
| **parsedInput()** | ParsedInput | Parsed result of the command entered by the user |
| **commandRegistry()** | CommandRegistry | Registry containing registered commands |
| **outputWriter()** | PrintWriter | Writes command content to the shell output |
| **inputReader()** | InputReader | Reads additional user input during the command |

In addition to the record accessors, the context provides helper methods such as **getOptionByName(...)**, **getOptionByLongName(...)**, **getOptionByShortName(...)**, and **getArgumentByIndex(...)**.

In this lesson, the focus is **outputWriter()**. It returns a PrintWriter bound to the shell execution context. Commands use that writer to send text to the output managed by Spring Shell.

Imports in Spring Shell 4.0.3:

```java
import java.io.PrintWriter;

import org.springframework.shell.core.command.CommandContext;
```

Do not construct **new PrintWriter(System.out)** as a substitute for the provided writer. Doing so bypasses the writer bound to the command execution and can prevent content from going through the same output stream managed by the shell, tests, or runner.

## 2. When to Use outputWriter vs. Returning a Value?

With annotated commands, Spring Shell can automatically print the value returned by the method. If a command only needs to return a short string, that approach is simple:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(name = "hello")
    public String hello() {
        return "Hello from Spring Shell";
    }
}
```

When a method returns a value, Spring Shell turns that value into shell output. Consequently, the command does not need to call **System.out.println(...)** itself.

Use **CommandContext.outputWriter()** when the command needs control over how output is written:

- Printing multiple lines in a specific order.
- Printing aligned tables or reports.
- Writing partial results while processing data.
- Generating JSON, CSV, or an application-defined text format.
- Explicitly calling **flush()** to push content before the command completes.

Example of a void method writing directly:

```java
import java.io.PrintWriter;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    @Command(name = "report summary")
    public void summary(CommandContext context) {
        PrintWriter out = context.outputWriter();
        out.println("Summary report");
        out.println("Project count: 12");
        out.println("Status: READY");
        out.flush();
    }
}
```

Avoid both writing the full result with outputWriter() and returning a string containing the same content. If the method has a return value, Spring Shell may print that value after what was already written, causing duplicated or unpredictable output. Choose one primary approach per command.

## 3. Retrieve the Writer Once and Reuse It Inside the Command

You can store the writer in a local variable for cleaner code:

```java
@Command(name = "project status")
public void status(CommandContext context) {
    PrintWriter out = context.outputWriter();

    out.println("Workspace: demo");
    out.println("Branch: main");
    out.println("Build: SUCCESS");
    out.flush();
}
```

Assigning it to a local variable helps:

- Reduce repeated **context.outputWriter()** calls across lines.
- Pass the writer easily into a helper called within the command.
- Make clear that all command output flows through the same writer.

Example extracting presentation into a helper:

```java
private void printProject(PrintWriter out, Project project) {
    out.println("Project ID: " + project.id());
    out.println("Project name: " + project.name());
    out.println("Status: " + project.status());
}

@Command(name = "project show")
public void show(CommandContext context) {
    Project project = projectService.findCurrent();
    PrintWriter out = context.outputWriter();

    printProject(out, project);
    out.flush();
}
```

The helper only takes a writer to present data. It does not need to know whether the writer comes from a terminal, a test, or another runner.

Do not store CommandContext or PrintWriter in a field of a Spring singleton for reuse across subsequent command invocations. The context describes one specific execution; obtain the writer inside the command handler method and pass it down to helpers only within the scope of that invocation.

## 4. Common Writing Methods

**PrintWriter** is a JDK utility class for writing text and formatted data. Commonly used methods include:

| Method | Effect | Example |
| --- | --- | --- |
| **print(value)** | Writes value without adding a newline | **out.print("Running");** |
| **println(value)** | Writes value and terminates the line | **out.println("Done");** |
| **write(text)** | Writes a string without adding a newline | **out.write("READY");** |
| **append(text)** | Appends characters or a string | **out.append("OK");** |
| **printf(format, args...)** | Writes a formatted string | **out.printf("Total: %d%n", total);** |
| **format(format, args...)** | Writes a formatted string | **out.format("%-12s %d%n", name, count);** |
| **flush()** | Flushes buffered data to the destination | **out.flush();** |
| **checkError()** | Flushes and checks write error status | **boolean failed = out.checkError();** |

### print and println

**print(...)** does not automatically end the line:

```java
out.print("Processing ");
out.print(25);
out.println("%");
out.flush();
```

Output:

```text
Processing 25%
```

**println(...)** writes the value followed by the operating system's line separator. When each piece of information belongs on its own line, this is the most readable choice:

```java
out.println("Name: api-service");
out.println("Status: RUNNING");
out.println("Version: 1.4.2");
out.flush();
```

### write and append

**write(...)** writes the exact string passed without appending a newline:

```java
out.write("id,name,status\n");
out.write("P101,Portal,READY\n");
out.flush();
```

**append(...)** is handy when chaining multiple text segments:

```java
out.append("Project ")
        .append(project.id())
        .append(" transitioned to ")
        .append(project.status())
        .println();
out.flush();
```

**append(...)** returns the writer itself, allowing chained calls. For data requiring complex formatting, **printf(...)** is usually easier to read.

## 5. Formatting Output with printf and format

**printf(...)** uses format strings similar to **String.format(...)**. For example, **%s** is for strings, **%d** for integers, **%f** for floating-point numbers, and **%n** inserts the platform line separator:

```java
out.printf("Project: %s%n", project.name());
out.printf("Task count: %d%n", taskCount);
out.printf("Completion rate: %.1f%%%n", completionRate);
out.flush();
```

Inside a format string, **%%** produces a literal **%** character. Thus, **%.1f%%** displays a floating-point number with one decimal place followed by a percent sign.

### Aligning Columns for Reports

You can use field widths to build text tables:

```java
out.printf("%-12s %-24s %10s%n", "ID", "PROJECT", "TASKS");
out.printf("%-12s %-24s %10d%n", "P101", "Customer Portal", 18);
out.printf("%-12s %-24s %10d%n", "P102", "Inventory API", 7);
out.flush();
```

Sample output:

```text
ID           PROJECT                       TASKS
P101         Customer Portal                  18
P102         Inventory API                     7
```

In the format string:

- **%-12s** left-aligns the string in a 12-character field.
- **%-24s** left-aligns the project name in a 24-character field.
- **%10d** right-aligns the integer in a 10-character field.

Format widths are measured in the character units used by the formatter, which does not guarantee that every Unicode character occupies exactly one terminal display cell. If a table contains accented characters, emoji, or CJK characters, test directly on the target terminal; for complex tables, consider a table library that supports Unicode display width.

### Choosing a Locale When Formatting Numbers

**printf(...)** has an overload accepting a **Locale**. Use an explicit locale when results must stay consistent across machines:

```java
import java.util.Locale;

out.printf(
        Locale.ROOT,
        "Completion: %.2f%%%n",
        completionRate
);
out.flush();
```

**Locale.ROOT** is useful for technical output or machine-readable data because it does not depend on the host's default locale. When generating user-facing reports, you can pick the locale matching the language and numeric conventions declared by the application.

## 6. Writing Multi-Part Output and When to Flush

**PrintWriter** may write through a buffer. **flush()** instructs the writer to push buffered data to its current destination. Spring Shell documentation illustrates calling **flush()** after writing output.

Example writing multiple lines and flushing once:

```java
PrintWriter out = context.outputWriter();

out.println("Checking configuration...");
out.println("Connecting to repository...");
out.println("Loaded 42 projects.");
out.flush();
```

For milestone-based output, flush after each group of messages the user needs to see immediately:

```java
out.println("Starting synchronization...");
out.flush();

syncService.prepare();
out.println("Data prepared.");
out.flush();

syncService.execute();
out.println("Synchronization complete.");
out.flush();
```

There is no need to call **flush()** after every character or tiny operation when multiple lines can be batched. Flushing too frequently can hurt performance. Flush at meaningful boundaries: after a report, after a group of results, or after a progress update that the user needs to see right away.

### Distinguishing Newline from Flush

**println(...)** ends a line; that does not guarantee the data has been flushed. Auto-flushing depends on how the writer was created. Because a command should not assume the auto-flush configuration of the framework-provided writer, call **flush()** explicitly whenever data must be pushed out.

## 7. Checking Write Errors with checkError()

Unlike many other writing APIs, **PrintWriter** methods do not throw **IOException** when a write operation fails. PrintWriter tracks an internal error flag that can be inspected with **checkError()**.

```java
PrintWriter out = context.outputWriter();
out.println("Report exported.");
out.flush();

if (out.checkError()) {
    logger.warn("Unable to write complete command output.");
}
```

**checkError()** also flushes the writer if it is not closed, then returns **true** if a write error has occurred. This is useful when output flows through a pipe or a closed terminal. Do not assume that every **println(...)** call throws an exception if the output device fails.

For routine output, checking after every single line is unnecessary. For critical data exports or large outputs, check at the end of a logical write unit so errors can be detected and logged.

## 8. Do Not Close the Writer Provided by CommandContext

The command did not create this PrintWriter and does not own the underlying resource. Therefore, do not call **close()** on **context.outputWriter()**:

```java
// Do not do this:
try (PrintWriter out = context.outputWriter()) {
    out.println("Result");
}
```

Closing the writer can close the output stream the shell uses for the current execution or subsequent operations. Only write and flush; let the framework manage the writer's lifecycle.

If the command opens a file itself to write a report, that is an application-owned resource. In that case, use **Files.newBufferedWriter(...)**, **BufferedWriter**, or a self-created **PrintWriter** for the file, and close the command-created resource with try-with-resources. Do not confuse the file's writer with the shell's writer.

Example writing a separate file:

```java
Path reportFile = Path.of("report.txt");

try (BufferedWriter fileWriter = Files.newBufferedWriter(reportFile)) {
    fileWriter.write("Project report");
    fileWriter.newLine();
    fileWriter.write("Status: READY");
}

context.outputWriter().println(
        "Saved report to " + reportFile.toAbsolutePath()
);
context.outputWriter().flush();
```

Here, **BufferedWriter** is owned by the command and closed after writing. **context.outputWriter()** remains intact to report the outcome to the shell.

## 9. Why Prefer outputWriter Over System.out?

The JDK allows writing directly with **System.out**, but Spring Shell recommends obtaining **PrintWriter** from **CommandContext**. The reason is that the writer provided in the context belongs to the output stream of that command invocation.

| Writing Mechanism | Characteristics | Recommendation |
| --- | --- | --- |
| **context.outputWriter()** | Writes through the command's shell output writer | Preferred inside commands |
| **System.out.println(...)** | Writes straight to JVM standard output | Avoid for printing command results |
| Logger | Writes diagnostic info according to logging config | Use for operational logs |
| Self-created file writer | Writes data to an application-managed file | Use when exporting separate files |

Writing directly to **System.out** can send content outside the output stream collected by the shell or test harness. When testing commands, output written via CommandContext can be observed through Spring Shell's test infrastructure; content written straight to standard output may not appear in the same test result.

Do not use PrintWriter to write binary bytes. It is a character writer. If a command needs to produce archives, images, or binary files, use byte stream APIs or **Files** to write the file.

## 10. Writing JSON or CSV via outputWriter

When a command is used in scripts, its output may serve as data for another program to parse. You can serialize data into a string and write it via the writer:

```java
@Command(name = "project export-json")
public void exportJson(CommandContext context) throws JsonProcessingException {
    String json = objectMapper.writeValueAsString(projectService.findAll());

    PrintWriter out = context.outputWriter();
    out.println(json);
    out.flush();
}
```

For CSV, you can write the header and each record:

```java
@Command(name = "project export-csv")
public void exportCsv(CommandContext context) {
    PrintWriter out = context.outputWriter();

    out.println("id,name,status");
    for (Project project : projectService.findAll()) {
        out.printf(
                "%s,%s,%s%n",
                csv(project.id()),
                csv(project.name()),
                csv(project.status())
        );
    }
    out.flush();
}
```

The **csv(...)** helper must escape double quotes and wrap fields in quotes whenever values contain commas, quotes, or newlines. The illustration above assumes the application already provides a compliant CSV escaping function; do not concatenate CSV strings directly with arbitrary data.

If output is a machine-readable contract, write only the published data to the writer. Move debug details, greetings, or status messages to a logger. Banners, prompts, or logs from application configuration can also corrupt data if written to the same stream; configure runners and logging appropriately for non-interactive mode.

## 11. Separating Presentation from Business Services

Services should return business data or domain results. Commands are responsible for turning data into shell output. This separation allows services to be reused from REST APIs, batch jobs, tests, or other commands without depending on CommandContext.

Example service returning data:

```java
public record ProjectSummary(
        String id,
        String name,
        String status,
        int openTasks) {
}
```

The command formats the data using the writer:

```java
@Command(name = "project summary")
public void summary(CommandContext context) {
    List<ProjectSummary> summaries = projectService.getSummaries();
    PrintWriter out = context.outputWriter();

    out.printf("%-10s %-22s %-12s %8s%n",
            "ID", "NAME", "STATUS", "OPEN");

    for (ProjectSummary item : summaries) {
        out.printf("%-10s %-22s %-12s %8d%n",
                item.id(),
                item.name(),
                item.status(),
                item.openTasks());
    }
    out.flush();
}
```

The service has no knowledge of PrintWriter. The command can change table formatting without modifying how data is fetched or business rules in the service.

## 12. Using the Writer in Declarative and Programmatic Commands

Spring Shell 4.x supports two ways of defining commands. Both can use **CommandContext.outputWriter()**.

### Annotation Model

Place **@Command** on a method of a Spring bean:

```java
import java.io.PrintWriter;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class BuildCommands {

    @Command(name = "build report")
    public void report(CommandContext context) {
        PrintWriter out = context.outputWriter();
        out.println("Build: SUCCESS");
        out.println("Duration: 18 seconds");
        out.flush();
    }
}
```

In a Spring Boot application, auto-configuration registers annotated commands found in the application context. Without Spring Boot, enable command registration with **@EnableCommand** on an appropriate configuration class.

### Programmatic Model

You can declare a command as a **Command** bean using **AbstractCommand**:

```java
import java.io.PrintWriter;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
public class BuildCommandConfiguration {

    @Bean
    Command buildReport() {
        return new AbstractCommand("build report", "Print build report") {
            @Override
            public ExitStatus doExecute(CommandContext context) {
                PrintWriter out = context.outputWriter();
                out.println("Build: SUCCESS");
                out.println("Duration: 18 seconds");
                out.flush();
                return ExitStatus.OK;
            }
        };
    }
}
```

**AbstractCommand** also provides the helper **println(message, commandContext)** when only a single message needs to be printed. When multiple lines, formatting, or explicit flushing are required, grabbing the PrintWriter is more flexible.

## 13. Testing outputWriter

When testing commands in Spring Shell 4.x, you can use **ShellTestClient** to send commands and receive **ShellScreen**. Output written via **CommandContext.outputWriter()** becomes part of the shell output that the test client can inspect.

Example:

```java
@Test
void printsBuildReport() throws Exception {
    ShellScreen screen = shellTestClient.sendCommand("build report");

    ShellAssertions.assertThat(screen)
            .containsText("Build: SUCCESS")
            .containsText("Duration: 18 seconds");
}
```

Assert on the important content users need to see rather than relying on exact whitespace or padding unless that is part of the output contract. For tabular reports, you can assert on headers and representative values.

If a command writes with **System.out**, the test client might not capture the content the same way as the shell-provided writer. Therefore, using outputWriter() also keeps command tests consistent with how the command writes output inside the shell.

## 14. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Output does not appear immediately | Writer was not flushed | Call **flush()** after content groups that should be shown |
| Content appears twice | Both writing via writer and returning the same string | Pick one output approach for the command |
| Output missing from ShellScreen | Writing directly with System.out | Use **context.outputWriter()** |
| Next command cannot write output | Previous command called close() on the context's writer | Do not close framework-provided writers |
| Table formatting is misaligned | Insufficient column width or Unicode characters have different display width | Adjust format and test on the real terminal |
| Percentages show wrong decimal separator | Using an unsuitable default locale | Use **printf(Locale.ROOT, ...)** or the desired locale |
| IOException not caught | PrintWriter does not throw IOException from standard write methods | Use **checkError()** when write errors must be checked |
| JSON/CSV fails to parse | Mixing logs, prompts, or free-form messages into output | Keep writer for data; move logs to logger and use non-interactive mode |
| Writer used after command finishes | Storing writer in a bean or passing to a long-lived background task | Keep writer scoped to command; use an appropriate output channel for background tasks |

## 15. Checklist for Using PrintWriter from CommandContext

- Obtain the writer with **context.outputWriter()** inside the command method.
- Prefer this writer over **System.out** when writing command output.
- Use **println(...)** for separate lines.
- Use **printf(...)** or **format(...)** to align columns and format numbers.
- Use an explicit locale if output must be consistent across machines.
- Call **flush()** after an output group or progress milestone that must appear immediately.
- Use **checkError()** if write failures must be detected.
- Never call **close()** on the framework-provided writer.
- Never store CommandContext or the writer in a singleton field.
- Never mix diagnostic logs into JSON/CSV output emitted by a command.
- Keep business services separate from the terminal presentation layer.
- Verify output using **ShellTestClient** and **ShellScreen**.

## References

- [Spring Shell 4.0.3 — Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html)
- [Spring Shell 4.0.3 — Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [Spring Shell 4.0.3 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.0.3 — CommandContext API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html)
- [Spring Shell 4.0.3 — AbstractCommand API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html)
- [Java SE 21 — PrintWriter API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/PrintWriter.html)
