# Return Types, `void` Methods, and Observing Output

A Spring Shell command can perform work and return a result for the user to observe. A command method's return type is part of the command's contract: it declares what data the method hands to the result-handling layer once execution finishes. With a `void` method, the command supplies no return value; if the user needs to be notified, the application must choose an appropriate way to emit that information.

Understanding the distinction between return values, rendered output, logs, and exit status makes commands easier to use in a terminal, easier to test, and reusable in scripts. This lesson focuses on Spring Shell's annotation-based command model, noting that how a specific type renders depends on the version's result handlers and configuration.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of the return type in a command method.
- Choose between `String`, primitive/simple types, structured objects, and `void`.
- Distinguish return values from rendered output, logs, and exit codes.
- Design `void` commands when an operation needs no returned data and provide feedback when needed.
- Observe output in the terminal, across standard stream redirection, and in tests.
- Avoid relying on default Java object stringification when output is part of the user interface.

## 1. The Return Value Is Part of the Command Contract

In the annotation model, a command is typically a Java method discovered and registered by Spring Shell. When a user invokes the command, the framework binds inputs to parameters, invokes the method, and receives whatever result the method returns.

Example:

```java
import org.springframework.shell.command.annotation.Command;

@Command
public class GreetingCommands {

    @Command(command = "hello", description = "Display a greeting")
    public String hello() {
        return "Hello!";
    }
}
```

The `hello()` method returns a `String`. That value passes through Spring Shell's result-handling mechanism to be displayed to the user per the active configuration. The method does not need to manage the prompt or command loop itself.

A command contract can be viewed in three parts:

1. **Input:** the command name, arguments, and options supplied by the user.
2. **Execution:** the method body performing work or calling a business service.
3. **Result:** the return value, error, or side effects produced by the application.

The return type should reflect what the command intends to provide. Lookup commands typically have data to return; a cache refresh command might only perform a side effect; a report export command might return a summary or the path of the generated file.

## 2. Common Return Types

### 2.1. `String`: Direct User Messages

`String` fits when a command needs to display a short message, status, or preformatted content.

```java
@Command
public class CacheCommands {

    private final CacheService cacheService;

    public CacheCommands(CacheService cacheService) {
        this.cacheService = cacheService;
    }

    @Command(command = "cache clear", description = "Clear application cache")
    public String clear() {
        int removed = cacheService.clear();
        return "Removed " + removed + " entries from cache.";
    }
}
```

In this example, the method returns a message containing the count of removed items. This is a straightforward choice for interactive commands because users see the outcome immediately after invoking the command.

When crafting messages, keep content stable, concise, and free of internal details. If the output might be consumed by scripts, avoid adding decorative lines to data that scripts need to parse.

### 2.2. Simple Data Types

A command can return a count, status, or simple value if result handling is configured to render that type.

```java
@Command
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(command = "customer count", description = "Count customers")
    public long count() {
        return customerService.count();
    }
}
```

The `long` value represents the count cleanly in the Java layer. The result-handling layer decides how that value is presented in the shell session. If the application needs specific formatting, such as appending units or labels, return a formatted string instead of relying on default rendering.

### 2.3. Structured Objects

When a command returns multiple fields, you can use a DTO or record to represent structured results:

```java
public record CustomerSummary(long total, long active, long inactive) {
}
```

```java
@Command
public class CustomerSummaryCommands {

    private final CustomerService customerService;

    public CustomerSummaryCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(command = "customer summary", description = "Summarize customers")
    public CustomerSummary summary() {
        return customerService.summarize();
    }
}
```

The `CustomerSummary` object keeps data separate from presentation. This organization helps when multiple callers consume the same result or when the application supports multiple output formats.

However, do not assume every Java object automatically renders into a pretty table. The final presentation depends on the registered and configured result handlers. A handler may only support specific types; unsupported types may not render as desired. When output is part of the public interface, define rendering explicitly instead of relying on a DTO's default `toString()`.

### 2.4. `void`: Commands Returning No Value

`void` fits when the primary goal of a command is a side effect, such as submitting a request, refreshing data, or triggering a workflow.

```java
@Command
public class IndexCommands {

    private final SearchIndexService indexService;

    public IndexCommands(SearchIndexService indexService) {
        this.indexService = indexService;
    }

    @Command(command = "index rebuild", description = "Rebuild the search index")
    public void rebuild() {
        indexService.rebuild();
    }
}
```

The `rebuild()` method returns no value. Spring Shell therefore receives no result object from this method to pass to a result handler. The user may simply see the prompt return with no automatic success message from a return value.

That does not mean the command did nothing. Its effect may be updated data, a written file, or a job dispatched to another system. If the user needs confirmation that the operation finished, provide appropriate feedback or expose the state via another command.

## 3. When to Use `void` vs. Returning a Result?

Decide based on the information users need after the command runs.

| Need | Suggested Return Type | Reason |
|---|---|---|
| Display a short message | `String` | Content is controlled and human-readable |
| Return a count or simple status | Numeric, boolean, or corresponding type | Preserves native data typing in Java |
| Return multiple fields | DTO or record | Separates data from rendering |
| Perform an effect without needing a result | `void` | Clearly signals the command produces no result value |
| Generate a report or file | DTO or descriptive `String` | Can return a path, record count, or summary |

For example, `index rebuild` might return `void` if the job runs silently and operators check progress via `index status`. If the command is run interactively in a terminal and users expect confirmation, returning a message like `Index rebuild request submitted.` or `Rebuilt index with 12,450 documents.` is more helpful.

Never return a success message before the operation has actually succeeded. If a command only enqueues a background task, the message must state clearly that the request was accepted rather than implying completion.

## 4. How Output Is Observed in Spring Shell

Output visible to users can come from several sources. Distinguish them so you choose the right implementation and testing strategy.

### 4.1. Return Values Handled by Spring Shell

This is the natural path for command results: the method returns a value, the runtime captures it, and an appropriate result handler formats and displays it.

For text messages, returning `String` keeps content straightforward. For structured data, choose or configure rendering suited to the data type. If an application returns multiple result shapes, standardize output conventions so users do not have to learn a different output style for every command.

### 4.2. Logging for Operations

Logs serve operators or developers investigating application behavior. Logs can record start times, durations, processed record counts, correlation IDs, or technical errors.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Command
public class ImportCommands {

    private static final Logger log =
            LoggerFactory.getLogger(ImportCommands.class);

    private final ImportService importService;

    public ImportCommands(ImportService importService) {
        this.importService = importService;
    }

    @Command(command = "data import", description = "Import data")
    public String runImport() {
        log.info("Starting data import");
        int imported = importService.run();
        log.info("Data import completed: {} records", imported);
        return "Imported " + imported + " records.";
    }
}
```

Here logs capture technical events, while the return value is the message meant for the CLI user. The two may relate, yet they serve two distinct audiences.

Do not use logs as a substitute for command feedback when the user needs immediate confirmation. Depending on logging configuration, logs may go to a file, a centralized collector, or another stream; a terminal user might never see them.

### 4.3. Writing Directly to the Terminal

Some scenarios require displaying live progress while a long-running command executes. In those cases, the application can use the terminal abstraction or UI APIs provided by the active Spring Shell version and terminal adapter.

Writing directly with `System.out.println()` is rarely the best first choice because it bypasses result handling, can interleave with prompts or other output, and complicates testing. Nor is it guaranteed to behave identically in non-terminal environments.

If progress updates are required, pick an output mechanism compatible with the active adapter, handle flushing explicitly, and account for output redirection. Exact APIs depend on the version and terminal configuration; avoid coupling business logic directly to a terminal object if the domain layer can report progress through its own abstraction.

## 5. Distinguishing Output, Logs, Exceptions, and Exit Codes

These four concepts are frequently confused:

| Concept | Meaning | Primary Consumer |
|---|---|---|
| Output | Results or information presented by the command | CLI user or script |
| Log | Runtime events and diagnostics | Operators, development team |
| Exception | Signals an error condition during execution | Runtime and error-handling pipeline |
| Exit code | Process termination status code | OS shell, scripts, CI pipelines |

Returning the string `"Error occurred"` does not automatically give the process a non-zero exit code. It remains just text output unless the application explicitly translates it. Likewise, logging at `ERROR` level does not automatically mark the command as failed under the CLI contract.

If a command cannot finish due to invalid input, an unavailable service, or a failed operation, use the application's exception/error handling mechanism. When failure status must propagate to scripts, the application must map that error to an exit code at the process orchestration layer.

Avoid catching every exception only to return a generic string like `An error occurred`. Doing so discards information needed by error handlers and can trick scripts into thinking the command succeeded. Log errors with context, then let them flow through configured exception handling to present a safe user message.

## 6. Formatting Structured Results

When a command returns multiple values, there are three common choices.

**Return a DTO or record:** preserves typed data; suited when the application defines custom result handlers or when multiple callers reuse the result.

**Return preformatted text:** fits simple terminal output when formatting must be tightly controlled and callers do not reuse the result as an object.

**Use a dedicated result handler:** fits when many commands return the same type and need consistent rendering, such as formatting a list as a table or a status object as labeled rows.

Example of explicit text formatting:

```java
public record IndexStatus(boolean running, long documents, String updatedAt) {
}
```

```java
@Command
public class IndexStatusCommands {

    private final SearchIndexService indexService;

    public IndexStatusCommands(SearchIndexService indexService) {
        this.indexService = indexService;
    }

    @Command(command = "index status", description = "Check index status")
    public String status() {
        IndexStatus status = indexService.status();
        return "Running: " + (status.running() ? "yes" : "no")
                + System.lineSeparator()
                + "Documents: " + status.documents()
                + System.lineSeparator()
                + "Updated at: " + status.updatedAt();
    }
}
```

This formatting produces output readable directly in the terminal. If you need multiple output formats such as text, JSON, and CSV, separate data conversion from the command method. The command can return structured data while a presentation layer or result handler picks the format based on options and configuration.

For machine-readable output, ensure output is not polluted by prompts, logs, or decorative banners. Depending on deployment, route logs to `stderr` or files and reserve `stdout` for contract data.

## 7. Observing Output in Different Environments

Output can be observed in several ways depending on how the application is launched.

### 7.1. In an Interactive Terminal Session

The user enters a command, observes the output, and returns to the prompt. Make sure messages clearly indicate whether the command finished, is running in the background, or merely accepted a request.

### 7.2. Through Standard Stream Redirection

The OS shell can redirect output to a file or pipe it into another program. For example, in PowerShell:

```powershell
java -jar support-cli.jar customer count > customer-count.txt
```

And in Bash:

```bash
java -jar support-cli.jar customer count > customer-count.txt
```

These examples illustrate redirecting process `stdout`. Single-command syntax and how the application accepts commands depend on the CLI's execution configuration. If the application launches a REPL session, input and output behave differently than in single-command non-interactive execution.

`stderr` is conventionally used for diagnostics and errors, while `stdout` is reserved for results. When scripts parse output, keep formatting stable and avoid printing banners or prompts onto the data stream.

### 7.3. In Automated Tests

Output can be verified at multiple levels:

- **Command method unit tests:** invoke the method directly and assert the return value; for `void`, verify the service was called or expected side effects occurred.
- **Command integration tests:** bootstrap the runtime with command configuration and verify the command is registered, invoked, and routed through result handling properly.
- **Process tests:** launch the application as a child process, send input per the app's protocol, capture `stdout` and `stderr`, and assert the exit code.

Example unit test for a string-returning method:

```java
@Test
void returnsMessageWithRemovedCount() {
    when(cacheService.clear()).thenReturn(3);

    String result = commands.clear();

    assertEquals("Removed 3 entries from cache.", result);
}
```

For `void` commands, verify behavior instead of a return value:

```java
@Test
void rebuildsSearchIndex() {
    commands.rebuild();

    verify(indexService).rebuild();
}
```

Both examples above are Java method unit tests. They do not replace integration tests confirming that Spring Shell renders output properly or discovers the command at runtime.

When testing terminal output, avoid coupling assertions to ANSI color codes, decorative whitespace, or prompt formatting unless those details are part of the contract under test. Focus on meaningful content and status.

## 8. Designing Good Output for Users and Scripts

A command may be invoked manually or from a script. Design output with the consumer in mind.

For interactive users:

- Use short sentences stating the action and outcome clearly.
- Include relevant counts, units, and identifiers.
- For asynchronous tasks, distinguish accepted requests from completed work.
- On error, state what the user can fix without leaking stack traces or secrets.

For scripts:

- Maintain a stable format across releases.
- Avoid mixing logs, prompts, and banners into machine-readable streams.
- Use JSON, CSV, or a well-defined schema when downstream tools parse output.
- Use exit codes to signal success or failure rather than forcing scripts to parse prose.
- Document encoding, delimiters, headers, and escaping rules if outputting CSV or structured text.

Avoid making command methods both execute business logic and hardcode excessive terminal presentation details. Return clean data from services, then let the command or result handler turn that data into user-facing output.

## 9. Common Errors

### `void` Method When Users Expect a Message

Because the method returns no result value, nothing is automatically generated from a return value. Return a message, use an appropriate output abstraction, or provide a separate status command.

### Returning a DTO Whose Terminal Output Is Unreadable

Inspect the result handler processing that type. Do not rely on default `toString()` for public output. Format output explicitly or register an appropriate handler.

### Logs Exist but the User Sees No Output

Check logging configuration and destinations. If users need direct feedback, return a result value or write through a terminal-targeted output channel.

### Returning an Error String While Scripts Receive Exit Code 0

A string is just output; it does not set process exit status. Use exception/error handling and map failures to exit codes in the launcher or error-mapping layer.

### Output Mixed with Prompts and Logs

Clearly separate what belongs on `stdout` from diagnostics going to `stderr` or log files. For script usage, consider non-interactive mode and keep prompts out of machine-readable streams.

### Calling `System.out.println()` Across Many Commands

Scattered direct printing makes formatting inconsistent and hard to test. Prefer returning results for result handling or centralizing output through a shared abstraction.

## 10. Return Type and Output Design Checklist

- [ ] Return type accurately reflects the data or status the command must provide.
- [ ] `void` is used when no result value is needed.
- [ ] When using `void`, a clear way for users to observe completion or state is defined if needed.
- [ ] Confirmed that result handlers support the returned type.
- [ ] Public output does not rely on default object `toString()`.
- [ ] Logs serve diagnostics and do not replace direct user feedback.
- [ ] Exceptions and exit codes represent errors under a clear contract.
- [ ] `stdout` and `stderr` are separated consistently when scripts parse output.
- [ ] Unit tests assert return values or corresponding side effects.
- [ ] Integration/process tests verify rendered output and exit codes where applicable.

## 11. Self-Check

**Question 1.** When a command returns a `String`, how is that value handled?

**Suggested Answer:** Spring Shell receives the value and passes it through the result-handling pipeline to display according to the active result handler and application configuration.

**Question 2.** Does a `void` command method mean the command produces no effects?

**Suggested Answer:** No. The command can still update data or invoke services. `void` simply means the method supplies no result value to the result-handling layer.

**Question 3.** Why should you avoid relying on a DTO's default `toString()` for CLI output?

**Suggested Answer:** The representation may be unfriendly, unstable across refactors, or expose internal details. Public output should be intentionally formatted.

**Question 4.** Does logging an `ERROR` message automatically cause the process to exit with a non-zero exit code?

**Suggested Answer:** No. Logging and exit codes are separate mechanisms. The application must route error states through exception handling or exit code mapping per its contract.

**Question 5.** How should a `void` command be verified in a unit test?

**Suggested Answer:** Verify that the expected service was called or that expected side effects occurred, rather than asserting a return value.

## Conclusion

A command's return type defines what data the method hands to the result-handling pipeline. `String` fits direct messages, simple types or DTOs carry structured results, and `void` signals that a command provides no return value. When using `void`, decide intentionally how users observe status if needed.

Output, logs, exceptions, and exit codes serve distinct purposes. Format results clearly, verify result handlers, keep machine-readable streams clean, and test both return values and command side effects. Doing so makes Spring Shell commands intuitive in interactive sessions and dependable in scripts or pipelines.
