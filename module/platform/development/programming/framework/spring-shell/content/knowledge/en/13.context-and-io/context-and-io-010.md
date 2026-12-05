# Cleaning Up I/O Resources That the Command Actually Owns

A Spring Shell command can read files, write reports, open connections, or print content to the terminal. Every resource needs a clear owner so it is obvious who is responsible for closing it and when.

Core rules:

- If a command opens a file or stream for its own invocation, the command must close it.
- If a command receives a stream opened elsewhere, by default it is only borrowing that stream; never close it unilaterally.
- Terminals, writers, readers, and beans managed by Spring Shell/Spring are shared resources tied to the application lifecycle; commands only use them, flush when needed, and never close them.
- When ownership is transferred to an asynchronous task or another component, the handoff contract must explicitly state who will close the resource.

This lesson uses Java 17 and Spring Shell 3.3.x. The shell I/O section is based on JLine `Terminal`, `CommandContext`, and Spring Shell 3.3 command registration.

## 1. Why Must Ownership Be Established?

I/O resources usually represent handles outside Java memory: file descriptors, sockets, connections, pipes, or terminals. The Garbage Collector manages heap memory, not the timely release of these handles.

Failing to close resources opened by a command can cause:

- Files staying locked, unable to be renamed or deleted on some operating systems.
- Sockets and connections remaining occupied, exhausting connection pools or file descriptor limits.
- Temporary files accumulating across multiple runs.
- Unflushed buffers leaving output data incomplete.
- Background tasks holding onto streams after the command has finished.

Conversely, if a command closes a shared resource, failures happen in the opposite direction:

- The shell's terminal is closed, preventing subsequent commands from writing output.
- The reader used by the shell loop can no longer read input.
- `System.in`, `System.out`, or `System.err` is closed for the entire process.
- Shared beans enter an unusable state.

Therefore, the first question is not "does this object have a `close()` method?", but "who opened it and who owns its lifecycle?".

## 2. Classifying Resources by Ownership

Resources used by a command fall into three categories:

| Category | Examples | Command Responsibility |
|---|---|---|
| Owned — owned by the command | `Files.newInputStream(path)`, `Files.newBufferedWriter(path)`, a `Socket` created by the command, a `Connection` obtained directly from `DataSource` | Close when finished |
| Borrowed — borrowed by the command | `CommandContext.getTerminal()`, `Terminal.writer()`, `System.in`, `System.out`, a stream passed in by a caller | Do not close; use only per contract |
| Transferred — ownership handed off | A stream handed to a worker or another object responsible for completing it | Recipient must close; sender stops using or closing it |

Some APIs return objects that are not resources even though they describe resources. For instance, `Path` is just a path, `ResourceLoader` is a shared service, and `DataSource` is a factory managing connections. Calling `close()` on a stream opened from a `Resource` or a connection obtained from a `DataSource` is very different from closing the `Resource` or `DataSource` itself.

Make the contract explicit in parameter names, Javadoc, or method signatures:

~~~java
// Caller opens and closes the stream; this method only borrows it for reading.
long countRows(InputStream borrowedInput) throws IOException;

// Method opens the file itself and is responsible for closing the stream.
long countRows(Path inputFile) throws IOException;
~~~

This contract tells callers how long they must keep the stream open and prevents two places from closing the same resource.

## 3. Using try-with-resources for Command-Opened Resources

Classes such as `InputStream`, `OutputStream`, `Reader`, `Writer`, `Connection`, `Statement`, and many other streams implement `AutoCloseable` or `Closeable`. Java provides `try-with-resources` to automatically invoke `close()` when leaving the block, whether normally or via an exception.

Example reading a file:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public long countRows(Path file) throws IOException {
    try (BufferedReader reader =
            Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        return reader.lines().count();
    }
}
~~~

The command opens `BufferedReader` from the file, so the command owns the reader. When `countRows()` completes or throws an error, the reader is closed and the file handle is released.

There is no need to write `reader.close()` in `finally` when using `try-with-resources`. This construct also handles the case where both the `try` body and `close()` throw exceptions: the exception in the `try` body is preserved as the primary exception, and the close exception is attached as a suppressed exception.

### 3.1. Closing in Reverse Order

When multiple resources are declared, Java closes them in the reverse order of declaration:

~~~java
try (DataInputStream data = new DataInputStream(
        new BufferedInputStream(Files.newInputStream(file)))) {

    return data.readInt();
}
~~~

In this example, only the outermost wrapper is declared. `data.close()` closes `buffered`, and `buffered.close()` closes the file stream. When multiple independent resources are declared, Java closes them in reverse order of declaration:

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
~~~

In the second example, `output` is closed before `input`. Avoid declaring both a wrapper and the underlying stream as separate variables if the wrapper already assumes responsibility for closing that stream.

### 3.2. Do Not Rely on Garbage Collection

Letting a stream go out of scope or setting a variable to `null` does not guarantee timely release of a file or socket. The Garbage Collector may run late or not at all while the application needs handles. Close resources immediately when done.

## 4. Reading Files and Streams Properly

`Files` APIs have differing lifecycle behaviors:

| API | Return Value | Does the Command Need to Close? |
|---|---|---|
| `Files.readString(path)` | `String` | No; API closes the file itself |
| `Files.readAllBytes(path)` | `byte[]` | No; API closes the file itself |
| `Files.readAllLines(path)` | `List<String>` | No; API closes the file itself |
| `Files.newInputStream(path)` | `InputStream` | Yes |
| `Files.newBufferedReader(path)` | `BufferedReader` | Yes |
| `Files.newOutputStream(path)` | `OutputStream` | Yes |
| `Files.newBufferedWriter(path)` | `BufferedWriter` | Yes |
| `Files.lines(path)` | `Stream<String>` holding the file open | Yes |
| `Files.list(path)` / `Files.walk(path)` | `Stream<Path>` holding directory handle | Yes |

For small files, `readString` or `readAllLines` is convenient because the API closes the file itself. For large files, process as a stream and close the stream:

~~~java
public long countMatchingLines(Path file, String keyword)
        throws IOException {
    try (var lines = Files.lines(file, StandardCharsets.UTF_8)) {
        return lines.filter(line -> line.contains(keyword)).count();
    }
}
~~~

`Files.lines()` reads lazily and keeps the file open while the stream is consumed. Calling `count()` without closing the stream can still leak a file handle. `Files.walk()` and `Files.list()` must also be placed inside `try-with-resources`.

Never return a stream backed by an already-closed file from a method:

~~~java
// Wrong: stream is returned after the file is closed when the method exits.
public Stream<String> lines(Path file) throws IOException {
    try (var lines = Files.lines(file)) {
        return lines.filter(line -> !line.isBlank());
    }
}
~~~

If you want to return a stream to the caller, transfer ownership and let the caller close it:

~~~java
// Contract: caller must close the returned Stream.
public Stream<String> openLines(Path file) throws IOException {
    return Files.lines(file, StandardCharsets.UTF_8)
            .filter(line -> !line.isBlank());
}
~~~

Caller usage:

~~~java
try (Stream<String> lines = openLines(file)) {
    lines.forEach(System.out::println);
}
~~~

Inside a Spring Shell command, it is usually simpler and safer to consume the stream completely inside the method and return a computed result.

## 5. Wrappers Can Close the Underlying Resource

Wrappers typically forward `close()` down to the wrapped stream/reader/writer:

- `BufferedReader.close()` closes the underlying reader.
- `InputStreamReader.close()` closes the underlying input stream.
- `BufferedOutputStream.close()` flushes and closes the underlying output stream.
- `PrintWriter.close()` closes the underlying writer.
- `ZipInputStream.close()` closes the source stream.

Therefore, do not create a wrapper inside `try-with-resources` if the original stream belongs to the caller:

~~~java
// Unsafe if borrowedInput belongs to the caller.
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(borrowedInput, StandardCharsets.UTF_8))) {
    return reader.readLine();
}
~~~

When the `try` block finishes, the reader closes `InputStreamReader`, which in turn closes `borrowedInput`. The caller may no longer be able to keep reading.

If a method only borrows a stream, make it explicit that the method does not close the stream or its wrappers. If a library insists on closing a wrapper itself, you can supply a non-closing wrapper around the original stream:

~~~java
import java.io.FilterInputStream;
import java.io.InputStream;

final class NonClosingInputStream extends FilterInputStream {

    NonClosingInputStream(InputStream delegate) {
        super(delegate);
    }

    @Override
    public void close() {
        // Caller retains ownership of delegate.
    }
}
~~~

Only use this kind of wrapper when the borrowing contract is clear. Never use it to mask a resource leak for something the command actually owns.

## 6. Do Not Close Terminal and Writers Provided by Spring Shell

Spring Shell 3.3.4 lets commands write output via `CommandContext` and JLine `Terminal`. `Terminal` is the running shell's terminal; the writer retrieved from it is a shared output channel.

Example with a consumer command registration:

~~~java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration registration = CommandRegistration.builder()
        .command("report status")
        .withTarget()
            .consumer(context -> {
                var writer = context.getTerminal().writer();
                writer.println("Report is ready.");
                writer.flush();
            })
            .and()
        .build();
~~~

Here the command borrows `Terminal` and `PrintWriter`. You can call `flush()` to push buffered data to the terminal, but never call `close()`:

~~~java
// Right: flush the shared writer.
writer.flush();

// Wrong: can close output for the entire shell.
writer.close();
~~~

Similarly, never close the `Terminal` retrieved from `CommandContext`, never close an injected `Terminal` bean, and never close `System.out`/`System.err`. Those objects belong to the shell or application process lifecycle.

If a command only needs to return a text result, prefer returning `String` so Spring Shell's result handler displays it:

~~~java
@ShellMethod(key = "report status")
public String status() {
    return "Report is ready.";
}
~~~

This avoids managing a writer manually. Only obtain the writer directly when writing incrementally, showing progress, or handling special output.

### 6.1. PrintWriter Does Not Throw IOException on Write

JDK `PrintWriter` records errors internally instead of throwing `IOException` from `print`, `println`, or `write` methods. If you need to detect output errors:

~~~java
var writer = context.getTerminal().writer();
writer.println("Exporting report...");
writer.flush();

if (writer.checkError()) {
    throw new IllegalStateException("Unable to write output to terminal.");
}
~~~

Do not close the writer after checking for errors. `checkError()` can flush and inspect the error flag; it does not transfer writer ownership to the command.

## 7. Shell Input Is Also a Shared Resource

In Spring Shell, the shell loop reads input lines through runners and JLine components. `CommandContext` 3.3.x provides the terminal for the invocation; the shell and runner manage the application's terminal/input lifecycle.

A command must not:

- Call `System.in.close()` or close a reader wrapping `System.in`.
- Close a shared `LineReader` created by shell configuration.
- Create a second reader concurrently reading from the same terminal while the shell still manages input.
- Reassign `System.in`, `System.out`, or `System.err` inside a command.

For user input, prefer declaring command arguments/options so Spring Shell's parser receives input. For multi-step interactive flows, use Spring Shell components or flows so the framework coordinates prompts and the terminal.

If the application integrates JLine `LineReader` directly, distinguish whether the reader was created by the command or configured by Spring as shared. A shared reader is a borrowed resource: the command calls reading APIs without closing the reader or underlying terminal.

Do not mistake `CommandContext` for a resource handle that must be closed. Context supplies per-invocation data; receiving context does not grant ownership over the shell's terminal or input.

## 8. Separating Data-Processing Services from Stream Lifecycle Management

A clean, controllable design has the command open the file, while the service receives an already-open reader/writer and focuses purely on business logic.

~~~java
@Service
public class CsvImportService {

    public int importRows(BufferedReader reader) throws IOException {
        int imported = 0;
        String line;

        while ((line = reader.readLine()) != null) {
            if (line.isBlank()) {
                continue;
            }
            // Parse and save record.
            imported++;
        }

        return imported;
    }
}
~~~

The command owns the reader because the command opened the file:

~~~java
@ShellComponent
public class ImportCommands {

    private final CsvImportService importService;

    public ImportCommands(CsvImportService importService) {
        this.importService = importService;
    }

    @ShellMethod(key = "inventory import")
    public String importFile(Path file) throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            int imported = importService.importRows(reader);
            return "Imported " + imported + " rows.";
        }
    }
}
~~~

The service does not close the reader. The contract of `importRows` is to borrow the reader for the duration of the method call. The command closes the reader when the service returns or throws an exception.

Benefits of this split:

- The service is easy to unit test using `StringReader` or mock readers.
- The command handles opening/closing resources at a clear boundary.
- The service does not depend on file paths or shell lifecycles.
- One service can be invoked from commands, batch jobs, or tests with different data sources.

If a service needs to open files itself, change the parameter to `Path` and let the service own the stream. Do not pass an open stream and expect the service to close it while the command also believes it owns the stream.

## 9. Writing Output Files and Finalizing Data

A command that opens a writer to produce a report must close the writer after writing finishes. `close()` flushes remaining buffered data and then releases the file handle:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;

public void writeReport(Path output, List<String> rows)
        throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            output,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {

        for (String row : rows) {
            writer.write(row);
            writer.newLine();
        }
    }
}
~~~

The options in the example mean:

- `CREATE`: create the file if it does not exist.
- `TRUNCATE_EXISTING`: clear existing contents before writing.
- `WRITE`: open the file for writing.

If you do not want to overwrite an existing file, use `CREATE_NEW` to fail when the file already exists. Choosing open options is part of the command contract, not an ignorable detail.

For large outputs, do not buffer all data into a single `String` or `byte[]` when you can write record by record. Streams and buffers keep memory under control, while `try-with-resources` guarantees the file is closed.

## 10. Cleaning Up Temporary Files Created by the Command

If a command creates a temporary file to stage results, the command must delete that file when no longer needed. Place the temporary file in the destination directory if an atomic move on the same filesystem is required.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;

public void exportAtomically(Path target, List<String> rows)
        throws IOException {

    Path absoluteTarget = target.toAbsolutePath();
    Path directory = absoluteTarget.getParent();
    Files.createDirectories(directory);
    Path temporary = Files.createTempFile(
            directory, "report-", ".tmp");

    try {
        try (BufferedWriter writer = Files.newBufferedWriter(
                temporary, StandardCharsets.UTF_8)) {
            for (String row : rows) {
                writer.write(row);
                writer.newLine();
            }
        }

        try {
            Files.move(
                    temporary,
                    absoluteTarget,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        }
        catch (AtomicMoveNotSupportedException ex) {
            Files.move(
                    temporary,
                    absoluteTarget,
                    StandardCopyOption.REPLACE_EXISTING);
        }
    }
    finally {
        Files.deleteIfExists(temporary);
    }
}
~~~

The writer is closed before the temporary file is moved. `finally` deletes the temporary file if writing or moving fails. If the move succeeds, the temporary file is no longer at the old path so `deleteIfExists` does nothing. Whether replacing an existing destination in a single `ATOMIC_MOVE` is supported depends on the filesystem provider; if behavior when the destination already exists matters, test on the target deployment filesystem.

A command must only delete temporary files it created. Never delete user-provided input files, shared files, or output files already handed over to the user.

If a command returns the path of a temporary file for another task to use, ownership of that file has been transferred. The recipient becomes responsible for deleting it after use; the command must not delete it immediately in `finally`.

## 11. Spring-Managed Connections and Factory-Obtained Resources

Some objects are shared factories or clients; the objects obtained from them are the per-operation resources.

| Object | Typical Ownership | Action |
|---|---|---|
| Spring `DataSource` bean | Application context | Do not close inside commands |
| `Connection` obtained from `DataSource.getConnection()` | Command if acquired directly | Close to return to pool |
| `PreparedStatement` | Command | Close |
| `ResultSet` | Command | Close |
| `JdbcTemplate` | Application context | Do not close inside commands; let template manage connections |
| `RestClient`/HTTP client bean | Application context | Do not close after each command |
| Response body `InputStream` | Command if fetched and read directly | Close after processing |
| `ResourceLoader` or `Resource` | Bean/descriptor | Do not close `Resource`; close the stream opened from `getInputStream()` |

JDBC example when a command manages connections directly:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public int countActiveItems(DataSource dataSource) throws SQLException {
    String sql = "select count(*) from inventory where active = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setBoolean(1, true);

        try (ResultSet resultSet = statement.executeQuery()) {
            resultSet.next();
            return resultSet.getInt(1);
        }
    }
}
~~~

Closing a pooled `Connection` normally returns the connection to the pool rather than closing the physical socket. Never call `dataSource.close()` inside a command because the DataSource belongs to the application context.

When using `JdbcTemplate`, Spring manages acquiring/closing connections and statements. Do not manually acquire extra connections just to close a resource already managed by the framework.

## 12. Closing Response Bodies and Streams from External Systems

When an HTTP client returns a body as an `InputStream`, that stream must be closed after reading. The client/factory may be shared, whereas the body stream belongs to a specific response.

Example with JDK `HttpClient` and `BodyHandlers.ofInputStream()`:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

HttpResponse<InputStream> response = httpClient.send(
        request,
        HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() >= 400) {
        throw new IOException("HTTP status " + response.statusCode());
    }

    Files.copy(body, target, StandardCopyOption.REPLACE_EXISTING);
}
~~~

Do not leave the body stream open after the command finishes processing the response. For other HTTP APIs, read the body handler documentation to know whether bodies are buffered automatically or must be closed manually.

Similarly, streams obtained from `Resource.getInputStream()` must be closed:

~~~java
try (InputStream input = resource.getInputStream()) {
    return new String(input.readAllBytes(), StandardCharsets.UTF_8);
}
~~~

`Resource` describes the location of a resource; `InputStream` is the handle opened for reading. Close the stream, not the `ResourceLoader` or resource-managing bean.

## 13. Resources Passed into Commands or Services Are Borrowed

A method receiving an `InputStream` or `OutputStream` from a caller should by default leave them open. The caller knows where the stream came from and whether it is still needed afterward.

~~~java
public long copy(InputStream input, OutputStream output)
        throws IOException {
    return input.transferTo(output);
}
~~~

This method closes neither `input` nor `output`. The caller owns both and controls their lifecycle:

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    copyService.copy(input, output);
}
~~~

If `copyService.copy` closes output, the caller cannot keep writing. If the caller closes the stream before the service finishes, the service reads/writes against a closed resource. Agree explicitly on when borrowing begins and ends.

When an API must take ownership, make it unmistakable in naming or documentation, such as `consumeAndClose(InputStream ownedInput)`. Only use that pattern when the caller agrees to hand over closing responsibility.

## 14. Asynchronous Tasks and Resource Lifecycles

Never open a stream in a command and close it before an asynchronous worker finishes:

~~~java
// Wrong: stream closes when command method exits while the task is still reading.
CompletableFuture<Void> startImport(Path file) throws IOException {
    try (InputStream input = Files.newInputStream(file)) {
        return CompletableFuture.runAsync(() -> importService.read(input));
    }
}
~~~

Open the resource inside the task so the task owns and closes it:

~~~java
CompletableFuture<Integer> startImport(Path file) {
    return CompletableFuture.supplyAsync(() -> {
        try (BufferedReader reader = Files.newBufferedReader(
                file, StandardCharsets.UTF_8)) {
            return importService.importRows(reader);
        }
        catch (IOException ex) {
            throw new CompletionException(ex);
        }
    }, taskExecutor);
}
~~~

In the example, the worker opens, uses, and closes the reader in the same scope. The command does not hold a file handle past the method return.

If a caller passes a stream into an asynchronous task, choose one of two contracts:

- The caller keeps the stream open and waits for the future to complete before closing it.
- The caller transfers stream ownership to the worker; the worker closes the stream inside `try-with-resources`.

Never let both caller and worker think they own the stream. For long-running tasks, add cancellation and timeouts. When a task terminates due to an exception or cancellation, ensure `try-with-resources` exits to release resources.

## 15. Command Cancellation and Error Handling During I/O

`try-with-resources` closes resources when control leaves the `try` block, even on exceptions. However, it does not automatically create a cancellation mechanism for an indefinitely blocking I/O call.

For long tasks:

- Use timeouts for network/database operations.
- Check interrupt status or a cancellation token inside processing loops.
- Never swallow `InterruptedException`; restore interrupt status if wrapping the exception.
- Keep resource scopes as narrow as possible.
- Ensure error paths also pass through `close()`.

Example:

~~~java
try (InputStream input = Files.newInputStream(file)) {
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedIOException("Task was cancelled.");
        }
        processChunk(buffer, count);
    }
}
~~~

When an interrupt is detected, the exception exits the `try` block and the stream is closed. For certain blocking I/O operations, interrupting the thread may not stop immediately; use APIs supporting timeouts or owner-controlled socket/handle closing.

## 16. Things a Command Should Not Do

| Action | Why Not | Proper Approach |
|---|---|---|
| `System.in.close()` | Closes input for the entire process | Use options or shell-managed input APIs |
| `System.out.close()` | Breaks output for the shell and other components | Write via result handler or terminal writer |
| `context.getTerminal().close()` | Closes the shared terminal | Only use the terminal and flush the writer |
| `terminal.writer().close()` | Closes the shared writer | Call `flush()` when needed |
| Closing `DataSource` bean | Breaks the connection pool for other commands | Close connections acquired from DataSource |
| Closing shared `RestClient` | Breaks the application-context client lifecycle | Close response bodies/streams per API |
| Returning a closed stream | Caller cannot consume the result | Hand over an open stream and document caller close responsibility |
| Closing a borrowed stream | Caller loses ability to continue reading/writing | Do not close, or use a non-closing wrapper when needed |
| Holding streams in singleton services | Long-lived resources, hard to manage and prone to conflicts | Open/close within a single execution scope |
| Deleting user-supplied files | Exceeds command ownership | Only delete temporary files created by the command |

## 17. Testing Closing and Non-Closing Resource Behavior

I/O testing must verify more than correct content. Verify correct resource lifecycles on both success and failure paths.

### 17.1. Using a Temporary Directory

JUnit 5 provides `@TempDir` to create a temporary directory for tests:

~~~java
@Test
void commandReadsFileAndReleasesIt(@TempDir Path directory)
        throws Exception {
    Path file = directory.resolve("items.txt");
    Files.writeString(file, "A\nB\n", StandardCharsets.UTF_8);

    String result = commands.importFile(file);

    assertThat(result).contains("2");
    Files.delete(file);
    assertThat(Files.exists(file)).isFalse();
}
~~~

This test checks both the result and that the file can be deleted after the command finishes. On operating systems that allow deleting open files, supplement with direct stream tracking when verifying close behavior.

### 17.2. Tracking Whether a Stream Was Closed

Create a mock stream with a flag recording `close()`:

~~~java
import java.io.ByteArrayInputStream;

final class TrackingInputStream extends ByteArrayInputStream {

    private boolean closed;

    TrackingInputStream(byte[] bytes) {
        super(bytes);
    }

    @Override
    public void close() {
        closed = true;
        super.close();
    }

    boolean isClosed() {
        return closed;
    }
}
~~~

If a method only borrows a stream, the test must verify the stream remains open:

~~~java
@Test
void serviceDoesNotCloseBorrowedInput() throws Exception {
    TrackingInputStream input = new TrackingInputStream(
            "A\nB\n".getBytes(StandardCharsets.UTF_8));

    service.countRows(input);

    assertThat(input.isClosed()).isFalse();
}
~~~

If a command opens a stream via a factory or adapter, verify the stream is closed even when the service throws an exception. You can mock the factory to return `TrackingInputStream`, invoke the command, and assert `isClosed()` is `true`.

### 17.3. Verifying Terminal Writer Remains Usable

For commands writing via the terminal, use a test terminal or mock to confirm the command calls `flush()` without calling `close()`. One command must never prevent the next command from writing output.

### 17.4. Testing Error Paths

Create an input stream that throws `IOException` after a few bytes, then verify:

- The exception is translated into an appropriate error result.
- Opened streams are closed.
- Temporary files are deleted if the command created any.
- No partial output is published as a complete report.

## 18. Common Lifecycle Management Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| File cannot be deleted after command | Reader or stream was not closed | Wrap file-opened streams in `try-with-resources` |
| Subsequent commands cannot write output | Command closed the terminal writer | Only flush shared writers |
| Shell cannot read the next line | Command closed shared input/LineReader | Let the shell runner manage input |
| Connection pool exhausted | Connections from DataSource were not closed | Close `Connection`, `Statement`, `ResultSet` |
| Service operates on a closed stream | Command closed the stream before service finished | Keep scope spanning the entire operation |
| Background worker reports stream closed | Command returned and closed stream before worker finished | Open resource inside worker or transfer ownership |
| Temporary file left behind on error | Cleanup only existed on the success branch | Delete in `finally` |
| End of output missing | Writer opened by command was not flushed/closed | Close command-owned writers; flush borrowed writers |
| Close exception hides processing error | Manual closing in `finally` overwrote original exception | Use `try-with-resources` |
| File handle held despite calling `count()` | `Files.lines()` or `Files.walk()` was not closed | Place the stream inside `try-with-resources` |

## 19. Workflow for Deciding Who Must Close

Before adding `close()`, answer in order:

1. Who created or opened the resource?
2. Does the API document that ownership transfers to the caller?
3. Is the resource managed by Spring Shell/Spring across the application lifecycle?
4. Will any wrapper close the underlying resource?
5. Is the resource used synchronously or shared with another worker?
6. When the command returns or throws an exception, who closes it?
7. If a temporary file or stream is returned outward, does the recipient accept close/delete responsibility?

Then apply:

- Resources opened by the command: wrap in `try-with-resources`.
- Borrowed resources: do not close; flush if output needs pushing.
- Transferred resources: document clearly that the recipient must close and the sender stops using it.
- Spring-managed resources: let the application context manage them; only close per-operation handles obtained from factories.
- Temporary files created by the command: delete in `finally`, unless ownership was transferred.

## 20. Summary

I/O management in Spring Shell starts with ownership. A command must close files, streams, response bodies, JDBC handles, and temporary files that it opens or creates itself. A command only borrows the terminal, writers, input, and shared beans; never close those resources.

`try-with-resources` is the default choice for `AutoCloseable` resources owned by a command because it closes whether the method returns or throws an exception. Watch out for wrappers that close underlying streams, `Files.lines()`/`Files.walk()` holding handles inside lazy streams, and asynchronous tasks having their own resource lifecycles.

In Spring Shell 3.3.x, `CommandContext.getTerminal()` provides the shell's terminal. Write output via its writer, call `flush()` when needed, and let the shell manage the terminal lifecycle. When commands cleanly separate owned resources from borrowed resources, consecutive runs are more stable, files and sockets do not leak, and services are easier to test.

## References

- [Spring Shell 3.3.4 — Writing](https://docs.spring.io/spring-shell/reference/3.3/commands/writing.html) — writing output via `CommandContext` and JLine `Terminal`.
- [Spring Shell 3.3.0 — CommandContext API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandContext.html) — command execution info and terminal access.
- [Spring Shell 3.3.0 — Shell API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/Shell.html) — input-reading and command-evaluation loop.
- [Java 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html) — resource closing contract and `try-with-resources`.
- [The Java Tutorials — The try-with-resources Statement](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html) — automatic closing, closing order, and suppressed exceptions.
- [Java 17 — Files API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html) — file streams, directory streams, and self-closing file APIs.
- [Java 17 — Stream API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html) — streams backed by I/O channels that must be closed.
- [Java 17 — PrintWriter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/PrintWriter.html) — `flush()`, `close()`, and `checkError()`.
