# try-with-resources for Process and Data Streams

When Java launches an operating system process, the application holds several resources simultaneously: the Process object, pipes connecting stdin/stdout/stderr, and the readers/writers used to exchange data. If you forget to close streams or allow a child process to run beyond its managed scope, the application may hold file descriptors, handles, and operating system processes longer than expected.

Starting in JDK 26, java.lang.Process implements Closeable/AutoCloseable and provides a close() method. As a result, Process can be placed directly in try-with-resources. When the try block exits, close() closes the process's read/write streams and then waits for the process to terminate. This is a notable change compared to JDK 25 and earlier releases.

This lesson focuses on Java 26: managing the Process lifecycle, properly closing data streams, concurrently reading stdout/stderr to avoid deadlocks, sending EOF via stdin, retrieving the exit code, and handling timeouts/interruption. The examples use ProcessBuilder because it is the clear way to pass a command and each argument separately.

## 1. Resources That Need Management

A Process created with ProcessBuilder.start() represents an operating system process. By default, the three standard streams of the child process are connected to the calling Java process:

| Stream | Parent Java side | Data direction |
|---|---|---|
| Child process stdin | Process.getOutputStream() or Process.outputWriter() | Parent Java writes, child process reads |
| Child process stdout | Process.getInputStream() or Process.inputReader() | Child process writes, parent Java reads |
| Child process stderr | Process.getErrorStream() or Process.errorReader() | Child process writes errors, parent Java reads |

Visualizing this:

~~~text
Java application
      |
      | ProcessBuilder.start()
      v
  Process object
      |
      +---- outputWriter()  ------> child stdin
      |
      +<--- inputReader()   <------ child stdout
      |
      +<--- errorReader()   <------ child stderr
~~~

Readers/writers and streams hold communication resources between the two processes. Close them when no longer needed. Simply dropping the reference to Process does not make the child process terminate automatically; the child process can continue running asynchronously.

Since Java 17, Process provides convenience methods:

- outputWriter() and outputWriter(Charset) to write text to stdin.
- inputReader() and inputReader(Charset) to read stdout.
- errorReader() and errorReader(Charset) to read stderr.

Starting in Java 26, Process also has close() and can be managed via try-with-resources. The readers/writers above are pre-existing APIs; what is new in JDK 26 is the ability to close the Process object itself under the Closeable contract.

## 2. What Does Process.close() Do?

In JDK 26, Process.close() has a specific contract:

1. Closes the Process's I/O readers and writers/streams.
2. Waits for the operating system process to terminate.
3. If the thread calling close() is interrupted while waiting, the process is destroyed via destroyForcibly(); close() continues waiting until the process terminates.
4. Restores the thread's interrupt status before close() returns or throws IOException.
5. close() is idempotent: calling it again after the Process has already been closed does not trigger closing actions again.

There are several consequences to remember:

- If stdout or stderr data is needed, read the data before calling close(). Content not yet read to EOF will be discarded when close() closes the streams.
- If the exit code is needed, call waitFor() before close(). close() does not return an exit code.
- close() is not a timeout. If the process does not terminate after pipes are closed, close() can wait for a long time or indefinitely.
- If the process only terminates after receiving EOF on stdin, closing the writer can help it finish. However, not every child program exits when stdin closes.
- When an explicit termination deadline is needed, use waitFor(timeout, unit), followed by destroy() and destroyForcibly() according to application policy.

Do not treat close() as a normal termination request equivalent to destroy(). close() closes the I/O channels and then waits; only when waiting is interrupted does the API force the process to terminate with destroyForcibly().

## 3. try-with-resources Structure and Closing Order

Try-with-resources closes resources in the reverse order of declaration. Therefore, declare Process first, and then declare readers/writers created from Process:

~~~java
try (Process process = new ProcessBuilder(command).start();
     BufferedWriter stdin = process.outputWriter(StandardCharsets.UTF_8);
     BufferedReader stdout = process.inputReader(StandardCharsets.UTF_8)) {

    // Use stdin and stdout.
}
~~~

Upon exiting the try block, the closing order is:

1. stdout reader.
2. stdin writer.
3. Process.

This ordering ensures the streams are closed before Process.close() finishes closing and waits for the process to terminate. If you need to send EOF to the child process before reading the result, close the writer earlier using a nested try-with-resources block.

~~~java
try (Process process = new ProcessBuilder(command).start()) {

    try (BufferedWriter stdin =
                 process.outputWriter(StandardCharsets.UTF_8)) {
        stdin.write("request");
        stdin.newLine();
    } // Closes stdin to signal EOF to the child process.

    try (BufferedReader stdout =
                 process.inputReader(StandardCharsets.UTF_8)) {
        List<String> response = stdout.readAllLines();
        System.out.println(response);
    }

    int exitCode = process.waitFor();
    System.out.println("Exit code: " + exitCode);
}
~~~

After the outer block ends, Process.close() is still called automatically. The streams were already closed in the nested blocks; Process is responsible for closing all remaining streams and waiting for the process to terminate.

If the try body throws an exception, Java still calls close() for the created resources. The exception in the body is preserved as the primary error; errors arising when closing resources are recorded as suppressed exceptions. They can be inspected using getSuppressed() when diagnosing issues.

## 4. Complete Example: Sending stdin, Reading stdout, and Retrieving the Exit Code

The example below launches a Java child process to receive lines of text from stdin and send responses back on stdout. It uses the executable of the currently running JDK to avoid depending on the java path in PATH.

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;

public class ProcessTwrDemo {

    public static void main(String[] args) throws Exception {
        String os = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT);

        String javaName = os.startsWith("windows")
                ? "java.exe"
                : "java";

        Path javaExecutable = Path.of(
                System.getProperty("java.home"),
                "bin",
                javaName);

        List<String> command = List.of(
                javaExecutable.toString(),
                "-cp",
                System.getProperty("java.class.path"),
                EchoChild.class.getName());

        ProcessBuilder builder = new ProcessBuilder(command)
                .redirectErrorStream(true);

        try (Process process = builder.start()) {

            // Send data to the child's stdin.
            try (BufferedWriter stdin =
                         process.outputWriter(StandardCharsets.UTF_8)) {
                stdin.write("Xin chao");
                stdin.newLine();

                stdin.write("Java 26");
                stdin.newLine();
            } // Child receives EOF and exits the read loop.

            // Read stdout. stderr has been merged into stdout.
            List<String> response;

            try (BufferedReader stdout =
                         process.inputReader(StandardCharsets.UTF_8)) {
                response = stdout.readAllLines();
            }

            // Retrieve exit code before Process.close() runs.
            int exitCode = process.waitFor();

            if (exitCode != 0) {
                throw new IOException(
                        "Child process failed with exit code " + exitCode);
            }

            response.forEach(System.out::println);
        }
    }

    public static final class EchoChild {

        public static void main(String[] args) throws IOException {
            BufferedReader stdin = new BufferedReader(
                    new InputStreamReader(
                            System.in,
                            StandardCharsets.UTF_8));

            BufferedWriter stdout = new BufferedWriter(
                    new OutputStreamWriter(
                            System.out,
                            StandardCharsets.UTF_8));

            String line;

            while ((line = stdin.readLine()) != null) {
                stdout.write("echo: " + line);
                stdout.newLine();
                stdout.flush();
            }
        }
    }
}
~~~

Expected output:

~~~text
echo: Xin chao
echo: Java 26
~~~

Execution flow:

1. ProcessBuilder launches the child JVM.
2. Parent Java writes two lines to stdin via BufferedWriter.
3. Closing the writer sends EOF, letting the child know there is no more input data.
4. The child reads until EOF, writes responses, and exits.
5. Parent Java reads stdout until EOF.
6. waitFor() returns the exit code.
7. Upon exiting the try block, Process.close() closes remaining channels and ensures the process has terminated.

The example uses redirectErrorStream(true) to simplify reading a single stream. In production applications, merge stderr into stdout only when mixing error messages with normal results does not corrupt the data protocol.

## 5. Reading stdout and stderr Without Causing Deadlocks

By default, stdout and stderr are two separate pipes. Each pipe has a platform-bounded buffer. If the child process fills a pipe while parent Java is not reading, the child process can block on write. Parent Java can also block waiting for the process to terminate. Both sides waiting on each other creates a deadlock.

A common mistake is reading stdout completely before reading stderr:

~~~java
// Can deadlock if the child writes a lot of data to stderr.
List<String> stdout = process.inputReader(UTF_8).readAllLines();
List<String> stderr = process.errorReader(UTF_8).readAllLines();
~~~

If the child writes a lot of stderr before closing stdout, the stderr buffer can fill up. The child stops writing and cannot terminate; parent Java continues waiting for EOF on stdout.

There are three common ways to handle this:

| Approach | When suitable | Notes |
|---|---|---|
| Merge stderr into stdout | Only a single output stream is needed, no need to distinguish sources | Use redirectErrorStream(true); stderr is no longer a separate pipe |
| Redirect to file | Output is large or logs must be stored separately | Java does not need to read pipes; target files must be managed |
| Read both streams concurrently | Need to keep stdout and stderr separate | Use separate threads/executor to continuously drain both |

### Reading Both Streams Concurrently with Virtual Threads

Virtual threads are a convenient choice for blocking I/O read tasks. The example below reads stdout and stderr concurrently while the calling thread manages stdin and waits for the process:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

static void runCommand(List<String> command) throws Exception {

    try (var readers = Executors.newVirtualThreadPerTaskExecutor();
         Process process = new ProcessBuilder(command).start()) {

        Future<List<String>> stdout = readers.submit(() -> {
            try (BufferedReader reader =
                         process.inputReader(StandardCharsets.UTF_8)) {
                return reader.readAllLines();
            }
        });

        Future<List<String>> stderr = readers.submit(() -> {
            try (BufferedReader reader =
                         process.errorReader(StandardCharsets.UTF_8)) {
                return reader.readAllLines();
            }
        });

        // If the child needs data, send it and then close stdin.
        try (BufferedWriter stdin =
                     process.outputWriter(StandardCharsets.UTF_8)) {
            stdin.write("request");
            stdin.newLine();
        }

        int exitCode = process.waitFor();

        List<String> outLines = stdout.get();
        List<String> errorLines = stderr.get();

        System.out.println("stdout: " + outLines);
        System.out.println("stderr: " + errorLines);
        System.out.println("exit: " + exitCode);
    }
}
~~~

The two readers run concurrently so the child can write to both pipes without waiting for parent Java to read sequentially. When the process terminates, both readers receive EOF and the Futures complete. TWR closes Process before closing the executor because Process is declared after the executor; however, the Future results have already been retrieved before leaving the block, so the read tasks have completed.

If the output is very large, do not use readAllLines() to hold all data on the heap. Process line by line, bound the size, write to a file, or forward to a consumer with appropriate backpressure. Also control log size to prevent the child process from producing unbounded output.

### Merging stderr into stdout

When the relative order of messages matters more than distinguishing channels, you can use:

~~~java
ProcessBuilder builder = new ProcessBuilder(command)
        .redirectErrorStream(true);

try (Process process = builder.start();
     BufferedReader output =
             process.inputReader(StandardCharsets.UTF_8)) {

    List<String> lines = output.readAllLines();
    int exitCode = process.waitFor();
}
~~~

When redirectErrorStream(true) is enabled, stderr is sent along into stdout. Process.getErrorStream() or errorReader() returns an empty stream. Do not open an extra errorReader to wait for data in this configuration.

## 6. I/O Redirection and Stream Ownership

Not every process requires parent Java to read or write via pipes. ProcessBuilder allows redirecting each stream:

~~~java
ProcessBuilder builder = new ProcessBuilder(command)
        .redirectInput(inputFile.toFile())
        .redirectOutput(outputFile.toFile())
        .redirectError(errorFile.toFile());

try (Process process = builder.start()) {
    int exitCode = process.waitFor();
}
~~~

In this case, the operating system connects stdin/stdout/stderr to the specified files. The corresponding getters on Process return null streams:

- If stdin is redirected, getOutputStream() returns a null output stream; writing to it throws IOException and close() does nothing.
- If stdout is redirected, getInputStream() returns a null input stream; reading returns EOF.
- If stderr is redirected or merged with stdout, getErrorStream() returns a null input stream.

The getters still exist so the API can be used consistently, but they no longer represent active data-transferring pipes. Do not open a reader and conclude the child produced no output when you have already redirected output to a file.

Other options:

- redirectErrorStream(true): merges stderr into stdout.
- inheritIO(): uses stdin/stdout/stderr of the parent Java process.
- redirectOutput(file): writes stdout directly to a file.
- redirectError(file): writes stderr directly to a file.
- redirectInput(file): reads stdin from a file.

ProcessBuilder is a configuration object for launching; it is not a resource that needs to be closed. Process is the resource representing the created process.

## 7. Choosing Reader/Writer vs. InputStream/OutputStream

Process provides both byte streams and character APIs. Choose one approach per pipe and use it consistently:

| Need | Recommended API |
|---|---|
| Text protocol with a defined charset | outputWriter(Charset), inputReader(Charset), errorReader(Charset) |
| Binary data | getOutputStream(), getInputStream(), getErrorStream() |
| Reading text in the OS default encoding | outputWriter(), inputReader(), errorReader() |
| Line-oriented reading/writing | BufferedReader.readLine(), BufferedWriter.write()/newLine() |

Do not use a reader and a raw stream simultaneously on the same channel. A reader may read ahead and hold data in its buffer; subsequent code reading directly from the InputStream will not see bytes already consumed into the reader's buffer.

Example of what not to do:

~~~java
BufferedReader reader = process.inputReader(StandardCharsets.UTF_8);
InputStream raw = process.getInputStream();

// Do not mix two read approaches on the same stdout.
String line = reader.readLine();
int nextByte = raw.read();
~~~

If the child sends JSON, XML, or a text protocol, choose a charset agreed upon by both sides. UTF-8 is a common choice, though not automatically right for every native program. If the child uses the OS encoding, you can use the overloads without a Charset parameter or explicitly configure the child.

When using BufferedWriter, remember to call flush() if the child needs to receive data before the writer closes. close() also flushes before closing per the Writer contract, but if the protocol requires incremental responses while the connection stays open, you must flush after each appropriate message.

## 8. Closing stdin Is a Protocol Signal

Closing the writer attached to stdin does more than release the stream. It notifies the child process that the parent side has finished sending data and no more bytes will follow.

Example of a child reading until EOF:

~~~java
String line;

while ((line = stdin.readLine()) != null) {
    handle(line);
}
~~~

If parent Java finishes writing but does not close stdin, the child may keep waiting for new data and never exit the loop. When parent Java calls readAllLines() on stdout, both can end up waiting on each other.

Workflow for a "send all, then receive result" protocol:

1. Launch Process.
2. Open writer for stdin.
3. Write the entire request.
4. Flush if data needs to be sent immediately.
5. Close the writer to send EOF.
6. Read stdout/stderr until EOF.
7. Call waitFor() and check the exit code.
8. Exit the try block so Process.close() completes cleanup.

For a long-lived interactive protocol, do not close stdin after every message. Instead, define clear message boundaries such as newlines, length prefixes, or frames. You need to read output and write input concurrently so pipes do not fill up.

## 9. Timeouts and Controlled Process Termination

Process.close() does not accept a timeout. It closes the streams and waits for the process to terminate. If the child does not respond to EOF or continues running, close() can wait indefinitely.

If the application needs a time limit, manage the timeout before leaving the TWR block:

~~~java
boolean exited = process.waitFor(30, TimeUnit.SECONDS);

if (!exited) {
    // Request normal termination.
    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        // Force termination if the child is still running.
        process.destroyForcibly();
        process.waitFor();
    }
}

int exitCode = process.exitValue();
~~~

waitFor(timeout, unit) returns true if the process terminated within the deadline and false if the wait timed out. destroy() requests the OS to terminate the process; whether that is normal or forcible depends on the platform and implementation. destroyForcibly() requests forcible termination, though the process may not have stopped yet when the method returns. Call waitFor() to confirm it has terminated.

While waiting for the timeout, continue draining stdout/stderr. Otherwise, the child may block on a full pipe and be unable to reach termination.

Do not call exitValue() before the process terminates. If the process is still alive, the method throws IllegalThreadStateException.

## 10. Handling Interruption and Errors During Close

### Owner Interrupted While Waiting

Process.close() has specific behavior: if the thread calling close() is interrupted while waiting for the process, the process is destroyed via destroyForcibly(), close() continues waiting until the process terminates, and then restores the interrupt status.

If waitFor() inside the try body is interrupted, it throws InterruptedException and clears the interrupt status per Java rules. To ensure Process.close() receives the interrupt signal when TWR begins cleanup, restore the status before letting the exception propagate out:

~~~java
try (Process process = new ProcessBuilder(command).start()) {
    try {
        int exitCode = process.waitFor();
        System.out.println(exitCode);
    } catch (InterruptedException exception) {
        Thread.currentThread().interrupt();
        throw exception;
    }
}
~~~

When the exception leaves the try block, Process.close() is invoked while the thread is marked interrupted. close() will forcibly terminate the process if interrupted while waiting, continue waiting, and restore the interrupt status.

If the application has its own cancellation policy, you can explicitly call destroy() or destroyForcibly() before exiting the try block. Do not swallow InterruptedException and keep waiting as if no cancellation occurred.

### IOException When Closing Streams

Process.close() may throw IOException if a stream fails to close. According to the Javadoc, stream closing errors are reported after the process has terminated; additional closing errors are attached to the first IOException as suppressed exceptions.

If the try body already threw an exception, the error from close() is stored by Java in getSuppressed(). When investigating failures, inspect both the primary exception and the suppressed exceptions.

### Do Not Rely on Garbage Collection

When no references remain to Process, the child process is not automatically killed. It can continue running asynchronously. Stream handles/descriptors may be cleaned up by the implementation when unreferenced, but that is no substitute for deterministic resource closing.

Use try-with-resources or manage close() explicitly. Do not use finalize() or wait for GC to stop processes.

## 11. Process and Child Processes It Spawns

Process.close() manages the Process representing the launched process. If that command itself spawns additional child processes, do not assume that closing the parent Process will always terminate the entire process tree.

When a program may spawn child processes or pipelines:

- Determine which process owns each child.
- Use ProcessHandle.children() or descendants() to observe the process tree when needed.
- Have a policy to stop children before or alongside the parent.
- Wait for the necessary processes to terminate and confirm resources are released.
- Test behavioral differences across Windows, Linux, and macOS.

ProcessBuilder.startPipeline() creates a pipeline of Processes. Pipes between intermediate processes are managed by the API and cannot be accessed directly. If launching a pipeline, you still need to close each returned Process and manage the lifecycle of the entire pipeline in an appropriate order.

Do not treat Process.close() on a single Process as a mechanism to manage an entire process tree.

## 12. Common Pitfalls and Solutions

| Symptom | Cause | Solution |
|---|---|---|
| Child waits forever even after parent Java wrote data | stdin was not closed so the child never received EOF | Close outputWriter() after finishing sending the request |
| Parent Java waits on stdout while child does not exit | Child is waiting for more input or the stderr pipe is full | Close stdin and drain stdout/stderr concurrently |
| Child blocks when writing stderr | Parent Java only reads stdout | Read both pipes concurrently or redirect/merge stderr |
| Partial output lost when closing Process | close() closed streams before all data was read | Read stdout/stderr to EOF before closing Process |
| Unable to retrieve exit code | Called close() before waitFor() | Call waitFor() and get exitValue before leaving TWR |
| Process.close() waits indefinitely | Child does not exit when pipes close | Use timeout, destroy(), destroyForcibly(), and waitFor() |
| Process does not exit when parent Java drops reference | GC does not automatically kill child processes | Explicitly close Process with TWR |
| getErrorStream() is always EOF | stderr was redirected or merged into stdout | Check ProcessBuilder.redirectError() and redirectErrorStream() |
| getInputStream() is always EOF | stdout was redirected to a file or inherited | Read the target file or use the appropriate redirect mechanism |
| Text data has garbled characters | Parent and child charsets do not match | Explicitly agree on a charset on both sides |
| Code misses data after using a Reader | Read the same pipe with both Reader and InputStream | Choose one abstraction per pipe |
| Using Process in TWR fails to compile on JDK 25 | Process.close() was added in JDK 26 | Compile with JDK 26 or later, or manage lifecycle with older JDK APIs |

## 13. Test Matrix

The following cases can be tested on JDK 26:

| Test case | How to execute | Expected outcome |
|---|---|---|
| Process terminates normally | Child reads stdin until EOF then exits | Writer closes, stdout is fully read, waitFor() returns exit code, Process.close() completes |
| Body throws exception | Intentionally throw an exception in the try block | Process.close() is still called |
| Child does not exit after EOF | Child ignores stdin EOF and keeps running | close() waits; timeout and destroy must be used if a time limit is needed |
| Child writes large stdout | Produce output larger than the pipe buffer | Parent Java must drain output while child runs |
| Child writes large stderr | Write large data to stderr | Read stderr in parallel or redirect |
| Merged stdout/stderr | Enable redirectErrorStream(true) | Read both via inputReader(); errorReader() is empty |
| Redirect to files | redirectOutput and redirectError | Corresponding stream getters return null streams; data is in the files |
| Owner thread interrupted while close waits | Interrupt the thread closing Process | Process is destroyed via destroyForcibly(), close waits for exit and restores interrupt |
| Child spawns child processes | Child spawns additional processes | Inspect descendants and manage lifecycle separately |
| Different charsets | Intentionally use mismatched charsets | Observe decoding errors and standardize encoding |

**Completion criteria:** ability to explain JDK 26's Process.close(); properly order resources in try-with-resources; know to close stdin to send EOF; read stdout and stderr without creating deadlocks; choose appropriate redirects; retrieve the exit code before close; handle timeouts and interruption; not rely on GC to stop processes; understand the limits of Process.close() regarding child processes.

## 14. Version Differences and Upgrade Notes

| Version | Relevant capability |
|---|---|
| JDK 17 | Has outputWriter(), inputReader(), and errorReader() with Charset overloads |
| JDK 25 and earlier | Process does not have close() under JDK 26's Closeable contract; cannot put Process directly in try-with-resources |
| JDK 26 | Process implements Closeable/AutoCloseable; close() closes reader/writer streams and waits for process exit |
| JDK 27 | Continues to provide Process.close() with the same published API contract |

When building with JDK 26, you can write:

~~~java
try (Process process = new ProcessBuilder(command).start()) {
    // ...
}
~~~

If the project must run on JDK 25 or lower, the code above will not compile with Process as a resource because the close() API does not exist in those releases. You must provide an adapter layer that manages streams and stops processes in a way compatible with the target release, or set the runtime baseline to JDK 26.

When upgrading from JDK 26 to JDK 27, retain the same principles: read data before close, get the exit code via waitFor, close the writer to send EOF, drain stdout/stderr, and set a separate timeout if needed. Check the Javadoc of your exact JDK and Process implementation if using a non-standard HotSpot provider.

## 15. Official References

- [Java 26 Process API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html) — Process.close(), reader/writer streams, waitFor(), exitValue(), destroy(), and interruption.
- [Java 26 ProcessBuilder API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html) — launching processes, redirecting stdin/stdout/stderr, merging error streams, and startPipeline().
- [Java 26 Process API – New API List](https://docs.oracle.com/en/java/javase/26/docs/api/new-list.html) — confirms Process.close() is a new API in JDK 26.
- [Java 25 Process API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html) — comparison of the API before Process had close().
- [Java 27 Process API Index](https://docs.oracle.com/en/java/javase/27/docs/api/index-files/index-3.html) — confirms Process.close() continues to exist in JDK 27.
- [Java 26 AutoCloseable API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html) — try-with-resources mechanism and error handling when closing resources.
- [Java 26 Closeable API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Closeable.html) — I/O resource closing contract.
- [Java Language Specification 26 – try-with-resources](https://docs.oracle.com/en/java/javase/26/docs/specs/jls26.pdf) — initialization order and reverse closing order of resources.

Process.close() is a lifecycle management API added in JDK 26. Read all necessary data and retrieve the exit code before closing Process. For processes that may hang or produce large output, you must manage timeouts and read pipes properly; try-with-resources guarantees resource closure but does not replace I/O protocol design and process termination policy.
