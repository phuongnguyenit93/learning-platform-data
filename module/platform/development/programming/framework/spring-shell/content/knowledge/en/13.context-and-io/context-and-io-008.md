# Flush, Buffering, and When Data Appears

A command may have already called print() or write(), yet the user does not see the data appear immediately in the terminal. The usual cause is that the data is still sitting inside one or more buffers. Buffering groups many small operations into more efficient writes; in return, the application must know when to push the data onward to the next layer.

In Java, flush() instructs a writer or stream to push buffered data down to the underlying stream. close() typically flushes before releasing resources. These two operations serve different purposes: flush makes data available to the consumer at the next layer, whereas close ends usage of the resource. Flushing also does not mean data has been durably persisted to storage or processed by the application on the other side.

Spring Shell receives command results and passes them through its rendering mechanism for terminal display. When a command returns a value, the framework manages result presentation. When a command writes through its own writer or stream, the application must understand that writer's buffering and flush at the right moments. This lesson connects how Java I/O works with when users actually see results in a CLI.

After this lesson, you will be able to:

- Explain why written data does not always appear immediately.
- Distinguish buffer, flush, close, and durable persistence.
- Identify when flushing is needed in interactive commands and long-running tasks.
- Understand auto-flush behavior of PrintStream and PrintWriter.
- Use try-with-resources to close writers and streams properly.
- Avoid flushing too frequently, accidentally closing framework-managed streams, or writing output from unsynchronized threads.

## 1. Data Passes Through Multiple Layers Before Appearing

When a command writes results, data can traverse multiple layers:

1. Application code produces strings or bytes.
2. BufferedWriter or BufferedOutputStream holds data in an application buffer.
3. A writer converts characters to bytes via an encoder such as OutputStreamWriter.
4. The underlying stream transfers bytes to a file, pipe, socket, or terminal.
5. The operating system and device receive the data.
6. The terminal emulator or consuming program renders or processes the data.

~~~mermaid
flowchart LR
    A[Command / service] --> B[Writer or stream]
    B --> C[Application buffer]
    C --> D[Underlying stream]
    D --> E[Operating system]
    E --> F[Terminal / file / pipe / socket]
    F --> G[User or receiving process]
~~~

Not every application involves all of these layers. For instance, writing directly to a ByteArrayOutputStream has no terminal device at the end; writing over a socket adds a network layer and a remote receiving program.

The key point is that write() may only place data into the current buffer. Only when the buffer fills up, flush() is called, or the writer/stream is closed is the data forwarded. After that, lower layers may still buffer it further.

## 2. What Is a Buffer and Why Use One?

A buffer is a temporary memory area holding data before forwarding it to a destination. Instead of writing one character or byte at a time immediately, the application accumulates data and writes in chunks.

For example, writing single bytes to a file can trigger many I/O calls. Using BufferedOutputStream groups bytes in memory and writes them in larger blocks:

~~~java
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public void writeBytes(Path path, byte[] data) throws IOException {
    try (BufferedOutputStream output =
                 new BufferedOutputStream(Files.newOutputStream(path))) {
        for (byte value : data) {
            output.write(value);
        }
    }
}
~~~

Each call to write(value) does not necessarily trigger a filesystem write. The buffer holds bytes until they need to be pushed to the underlying stream. Upon exiting the try block, close() is invoked; the stream flushes remaining data and then releases resources.

| Benefit | Trade-off |
|---|---|
| Reduces the number of small I/O calls | Data may not reach the destination immediately after write() |
| Increases throughput when writing large volumes | Must determine when to flush |
| Batches data for block processing | Uses some memory for the buffer |
| Useful for files, pipes, and sockets | If the process terminates abnormally, buffered data may be lost |

You do not always need to add a buffer yourself. Some APIs already return buffered writers or streams; wrapping unnecessary layers complicates the pipeline and can cause developers to flush the wrong object.

## 3. What Does flush() Do?

flush() requests the output object to push buffered data down to its underlying target. Across chained wrappers, flush is typically propagated down the writer/stream chain so lower buffered layers also get a chance to push their data.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public void writeInStages(Path path) throws IOException {
    try (BufferedWriter writer =
                 Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
        writer.write("Starting processing");
        writer.newLine();
        writer.flush();

        // Another process may need to read what was written at this point.
        writer.write("Processing complete");
        writer.newLine();
    }
}
~~~

After the first flush(), the writer pushes the first part downward without closing the file. The second part is written afterward and flushed when the writer closes at the end of the try block.

Flushing does not append a newline character. If you write "Processing" and then flush, the data is pushed out, but the terminal cursor may remain on the same line. To move to a new line, call newLine() or write a newline according to your application's format.

### Flush Propagates Through Wrapped Layers

Example writer chain:

~~~text
BufferedWriter
    -> OutputStreamWriter
        -> BufferedOutputStream
            -> FileOutputStream
~~~

Calling flush() on BufferedWriter pushes buffered characters through OutputStreamWriter; the writer encodes characters to bytes and flushes the underlying stream. If you only flush an inner stream while an outer writer still holds unencoded characters, those characters have not been sent yet. Therefore, flush at the outermost layer the application writes to.

Some underlying classes may implement flush() as a no-op if they themselves do not buffer. The actual behavior depends on the specific class; not every flush call corresponds to a physical write command.

## 4. How Does close() Differ from flush()?

close() ends usage of the resource. For buffered writers and streams, closing usually flushes remaining data first and then closes the underlying resource. Once closed, you cannot write further to that writer or stream.

| Operation | Pushes Buffered Data | Releases Resource | Can Continue Writing? |
|---|---:|---:|---:|
| write() | Possibly not | No | Yes |
| flush() | Yes | No | Yes |
| close() | Usually yes | Yes | No |

For files opened by a command, use try-with-resources to guarantee closing even when an exception occurs:

~~~java
try (BufferedWriter writer =
             Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    writer.write("Report data");
}
~~~

There is no need to call flush() immediately before close() if intermediate data visibility is not required. Closing the writer performs the final flush.

### Do Not Close Runtime- or Framework-Owned Streams

Do not close System.out, System.err, terminal writers, or streams managed by Spring Shell/JLine. These are shared resources for the entire shell session. If one command closes them, subsequent commands may fail to write output.

Close resources opened by the command itself, such as Files.newBufferedWriter(...), Files.newInputStream(...), or sockets created by the command. For framework-injected writers/terminals, follow the framework-managed lifecycle; flush only when the API contract calls for it and never close them yourself.

## 5. When Does Data Appear on the Terminal?

When users see data depends on the writer/stream type and how the terminal is configured:

| Write Action | What Can Happen |
|---|---|
| write() to BufferedWriter | Data may stay in buffer until buffer fills, flush, or close |
| print() to non-auto-flush writer | Data may not be pushed yet, even without a newline |
| println() to PrintWriter with autoFlush = true | PrintWriter flushes after the println() call |
| Writing a newline to PrintWriter | Does not auto-flush merely for a newline; PrintWriter auto-flush ties to println, printf, or format |
| Writing a newline to auto-flush PrintStream | May trigger a flush according to PrintStream's contract |
| Calling flush() | Requests pushing data through the output object's buffer layers |
| Calling close() | Flushes remaining data and closes the resource |

Do not assume a newline always makes data appear immediately. Behavior depends on the stream type and auto-flush configuration.

### PrintWriter and Auto-Flush

PrintWriter has a constructor accepting an autoFlush flag. When this flag is true, the println, printf, and format methods flush after writing:

~~~java
import java.io.IOException;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public void writeLog(Path path) throws IOException {
    try (PrintWriter writer = new PrintWriter(
            Files.newBufferedWriter(path, StandardCharsets.UTF_8),
            true)) {
        writer.println("Started");
        writer.printf("Processed %d items%n", 10);
        if (writer.checkError()) {
            throw new IOException("Unable to write log.");
        }
    }
}
~~~

PrintWriter is convenient for printing strings and formatting, but remember one quirk: many I/O errors are recorded internally rather than thrown directly as IOException from write methods. You can call checkError() to inspect write errors afterward. If you need I/O errors handled via exceptions, use Writer/BufferedWriter directly or check checkError() when using PrintWriter.

### PrintStream and Auto-Flush

PrintStream supports auto-flush mode. When created with autoFlush = true, the JDK specification flushes on events such as writing a byte array, calling println, or writing a newline character. Do not rely on this behavior if the stream was created elsewhere without knowing its configuration.

System.out and System.err are standard streams provided by the runtime. They are commonly used for output and error messages, though they can be redirected to files or pipes at launch. If you need to ensure a progress message is pushed out of the current buffer, call flush explicitly:

~~~java
System.out.print("Processing data...");
System.out.flush();
~~~

Never call System.out.close() inside a command. When running under Spring Shell, prefer returning results to the framework rather than writing directly to System.out for ordinary output.

## 6. Command Results in Spring Shell

For Spring Shell commands, the standard pattern is returning a result from the method:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class StatusCommands {

    @ShellMethod(key = "job status", value = "Display job status.")
    public String status() {
        return "Job completed.";
    }
}
~~~

Spring Shell receives the return value and passes it through the result-handling mechanism for display. The command does not call flush() on the returned string; a string is not a writer or stream. The framework's rendering layer is responsible for delivering the result to the terminal.

If a command needs to write progress while still running, select an output mechanism appropriate for your version and terminal type. When managing a Writer yourself, flush it at progress milestones users should see. When using JLine Terminal or LineReader, never close the terminal-owned writer; also avoid writing from background threads where output can interleave with user prompts or input.

Pure Java example illustrating progress that must appear before the next step continues:

~~~java
public void processWithProgress() throws InterruptedException {
    System.out.print("Preparing...");
    System.out.flush();

    Thread.sleep(500);

    System.out.println(" done.");
}
~~~

In real Spring Shell commands, do not use Thread.sleep() to fabricate progress. The example only shows why flushing is needed when a message without a newline must be visible before the next step.

## 7. Flushing in Long-Running Commands and Streaming Output

A command may process thousands of records, export a report, or monitor a long-running job. If you only flush when closing the writer, the user or a file-reading process will not see intermediate results.

You can flush at milestones:

- After writing a header or startup banner.
- After each meaningful batch, such as 100 or 1,000 records.
- When printing a status requiring user response before the next step.
- Before waiting for input or an external operation.
- Before writing an error message to another output channel if display ordering matters.

Example writing a file in batches:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public void exportRows(Path path, List<String> rows) throws IOException {
    try (BufferedWriter writer =
                 Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
        writer.write("id,name");
        writer.newLine();

        int count = 0;
        for (String row : rows) {
            writer.write(row);
            writer.newLine();
            count++;

            if (count % 500 == 0) {
                writer.flush();
            }
        }
    }
}
~~~

Flushing every 500 rows is an illustrative choice, not an optimal constant for every system. Pick batch sizes based on data volume, latency requirements, target speed, and I/O overhead.

### Flushing Too Frequently

Flushing after every character or every line can degrade performance because it prevents the buffer from coalescing writes. For large files, it is usually best to write in blocks and let close handle the final flush. For interactive progress, flush only at milestones the user genuinely needs to observe.

| Need | Strategy |
|---|---|
| Exporting a large file, no concurrent reader needed | Write buffered, flush as needed, close at the end |
| Writing logs monitored near real-time | Flush per line or small batch depending on latency needs |
| Displaying a prompt before waiting for input | Flush prompt writer before reading input |
| Printing progress of a long task | Flush at progress checkpoints |
| Writing to a pipe consumed by another process | Flush per record or batch unit required by the protocol |

## 8. Flush Does Not Mean Durable Storage

Flushing only instructs output objects to push data through their buffers to the underlying layer. It does not guarantee bytes have been physically written to the storage device. The operating system, device controller, or filesystem may still maintain its own caches.

For files, distinguish:

1. writer.flush(): pushes characters/bytes through the writer and stream buffers.
2. writer.close(): flushes and closes the writer and underlying stream.
3. FileChannel.force(...) or FileDescriptor.sync(): asks the operating system to synchronize file changes to the storage device per the API contract.

Example using FileChannel when the application has an explicit file-durability requirement:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public void writeAndForce(Path path, String content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = StandardCharsets.UTF_8.encode(content);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }
}
~~~

force(true) requests synchronizing both file contents and associated metadata. This operation is more expensive than an ordinary flush; use it only when data durability truly requires it. Nor does it replace transactional design, backups, or application consistency guarantees.

For sockets, flushing does not guarantee the receiving application has read or processed the data. It merely pushes data through the local stream layer; TCP and the OS still manage transmission. If confirmation of remote processing is needed, the protocol must include an application-level response or acknowledgement.

## 9. Standard Output, Error Stream, and Message Ordering

CLI applications typically have two channels:

- System.out: normal results, data that scripts may pipe or save.
- System.err: error messages, warnings, and diagnostics.

Both channels can be redirected independently:

~~~powershell
java -jar app.jar > result.txt 2> error.txt
~~~

When output is redirected, users no longer see data directly on the terminal. Another process can read the file or pipe once data is flushed. Do not assume stdout is always line-buffered like some C environments; behavior depends on Java streams, wrappers, and launch environment.

If clear ordering between the two channels is needed, flush stdout before writing an error to stderr:

~~~java
System.out.println("Processed 10 records.");
System.out.flush();

System.err.println("Unable to process next record.");
System.err.flush();
~~~

The two channels are independent streams; when redirected or collected by another system, observed order may differ from write-call order without flushing or synchronization. If strict ordering is required, consider writing through a single writer or adding timestamps/sequence numbers.

## 10. Common Pitfalls and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Wrote data yet no output appears | Data still sits in buffer | Flush the writer/stream owning the buffer or close the resource if done |
| Added newline yet data still missing | Writer does not auto-flush | Call flush() or use an appropriate auto-flushing API |
| Cannot continue writing after closing writer | close() terminated the resource | Open a new writer or keep the writer open across the full write scope |
| End of file missing on abnormal exit | Not flushed/closed or process killed abruptly | Use try-with-resources and define durability requirements |
| PrintWriter does not throw IOException | Class stores error state internally | Call checkError() or use a writer that throws IOException |
| Subsequent command fails to print results | Previous command closed shared System.out or terminal writer | Never close runtime/framework-owned streams |
| Progress updates lag | Only flushing at command end or buffer not full | Flush at progress checkpoints that need to be observed |
| Slow logging after every line | Flushing too aggressively | Batch writes or configure an appropriate log appender |
| File flushed yet not durable | Flush does not sync device caches | Use FileChannel.force() when durability is required |
| Output interleaves with prompt | Writing from background thread or multiple writers on same terminal | Synchronize output and use appropriate terminal mechanisms |

## 11. Checklist for Choosing When to Flush

- Identify which writer/stream holds the buffer.
- Flush the outermost layer the application writes to.
- Do not assume a newline always auto-flushes.
- Use auto-flush only when its behavior fits output frequency.
- Flush prompts or progress messages before waiting or running a slow operation.
- Write in batches when throughput matters.
- Let try-with-resources close writers opened by the command.
- Never close System.out, System.err, or framework-owned terminal writers.
- Check errors if using PrintWriter.
- Use FileChannel.force() when file synchronization to storage is required.
- Do not treat a socket flush as confirmation of remote processing.
- Avoid writing directly from background threads to a terminal with an active prompt.

## 12. Hands-On Exercise

Create a report export command that exports a list of data to a file:

1. Write a header and 2,000 rows using BufferedWriter.
2. On the first run, close only at the end and observe when the file becomes readable.
3. On the second run, flush every 500 rows; use another process to watch the file and observe data appearing in batches.
4. Add terminal progress messages before each batch and flush the progress output.
5. Test PrintWriter with autoFlush = true and false; compare println() with write() containing a newline.
6. Trigger a write-failure case to observe how PrintWriter.checkError() differs from BufferedWriter throwing IOException.
7. Do not close System.out; run a subsequent command to verify the terminal still works.
8. If the exercise requires data to be synced to the device before reporting success, try FileChannel.force(true) and compare the cost with an ordinary flush.

When finished, clearly explain which layers data passes through on each flush and why that still does not guarantee the user has seen it or that it is durable on storage.

## References

- [Java SE 21 – Writer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Writer.html): contract for writing characters, flush, and close.
- [Java SE 21 – BufferedWriter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/BufferedWriter.html): buffered character writing and flush method.
- [Java SE 21 – PrintWriter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/PrintWriter.html): auto-flush, println/printf/format, and checkError.
- [Java SE 21 – PrintStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/PrintStream.html): auto-flush and print stream behavior.
- [Java SE 21 – FileChannel.force](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/FileChannel.html#force(boolean)): requesting synchronization of file updates to storage.
- [Spring Shell 3.3 – Command Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): how Spring Shell executes commands across execution modes.
- [JLine 3 – Terminal](https://jline.org/docs/terminal/): terminal abstraction and writers in interactive environments.
