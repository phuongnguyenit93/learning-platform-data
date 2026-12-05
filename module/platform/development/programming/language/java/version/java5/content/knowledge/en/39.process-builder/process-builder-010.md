# Buffer Full Deadlocks When Subprocess Output Is Not Consumed

## 1. Context and Objectives

When Java runs an external program with `ProcessBuilder`, the subprocess typically sends results via standard output (stdout) and errors via standard error (stderr). These two streams are represented in Java by `Process.getInputStream()` and `Process.getErrorStream()`.

Output usually travels through operating system pipes with finite buffers. If the subprocess writes more data than the pipe can hold while the parent JVM does not read, the subprocess can block right at the write operation. If the parent JVM simultaneously calls `waitFor()` and waits for the process to exit, both sides can wait for each other indefinitely: this is a form of deadlock.

The issue still applies to modern Java because `ProcessBuilder` and `Process` streams remain the standard API. The core solution is consuming stdout and stderr while the process runs, or merging them with `redirectErrorStream(true)` and reading a single stream. If the program needs no stdin data, close the subprocess's stdin so it receives EOF.

After this lesson, you will be able to:

- Explain why a finite pipe buffer can block a subprocess.
- Identify the bug of calling `waitFor()` before reading output.
- Understand why reading stdout completely before reading stderr can still deadlock.
- Choose between merging stderr into stdout and reading both streams concurrently.
- Close stdin at the right time and avoid two-way deadlocks.
- Choose where to store output so the heap does not fill up.
- Handle stream read/write errors, interrupts, and process lifecycle.

## 2. Three Streams of Process

Seen from the parent JVM, the three streams have the following meanings:

| API | Data direction | Content |
| --- | --- | --- |
| `process.getOutputStream()` | Parent JVM → subprocess | Standard input (stdin) of the subprocess. |
| `process.getInputStream()` | Subprocess → parent JVM | Standard output (stdout) of the subprocess. |
| `process.getErrorStream()` | Subprocess → parent JVM | Standard error (stderr) of the subprocess. |

The naming can be confusing: `getInputStream()` is a stream for the parent JVM to read, because data is sent out by the subprocess. `getOutputStream()` is a stream for the parent JVM to write, because data goes into the subprocess.

Example:

~~~java
Process process = new ProcessBuilder("tool", "--version").start();

OutputStream childStdin = process.getOutputStream();
InputStream childStdout = process.getInputStream();
InputStream childStderr = process.getErrorStream();
~~~

At launch, the operating system connects these streams to pipes or corresponding forwarding mechanisms. Pipe capacity is finite and platform-dependent; do not rely on a fixed buffer size number.

## 3. Why Does a Full Pipe Block the Process?

Suppose the subprocess writes continuously to stdout:

1. Data is placed into the pipe connecting the child's stdout with the parent's input stream.
2. The parent JVM does not read `process.getInputStream()`.
3. The pipe buffer fills up.
4. The subprocess's next write call must wait until space becomes available.
5. The subprocess cannot exit because it is blocked on write.

If the parent JVM calls `waitFor()` before reading the stream, the parent waits for the subprocess to finish while the child waits for the parent to read data. Neither side progresses.

~~~text
JVM cha                         Tiến trình con
-------                         -------------
waitFor() --------------------> chờ process exit
không đọc stdout                 ghi stdout
                                |
                                v
                         pipe buffer đầy
                                |
                                v
                         bị chặn khi ghi

Cha chờ con kết thúc; con chờ cha tiêu thụ pipe.
~~~

A program may succeed when output is small because the pipe has not filled yet. When output grows, data changes, or the runtime/operating system differs, the bug appears. This is why testing with a few lines of output should not be taken as proof of safety.

## 4. Common Mistake: waitFor Before Reading Output

The following code risks deadlock:

~~~java
Process process = new ProcessBuilder("verbose-tool").start();

int exitCode = process.waitFor();

BufferedReader reader = new BufferedReader(
        new InputStreamReader(process.getInputStream()));
String line;
while ((line = reader.readLine()) != null) {
    System.out.println(line);
}
~~~

The parent JVM only starts reading stdout after the subprocess has finished. If output exceeds pipe capacity, the subprocess cannot finish for `waitFor()` to return.

Reading after `waitFor()` only appears to work with small output. The right approach is starting to consume streams before or concurrently with the process's execution.

## 5. Reading stdout First and Then stderr Can Also Deadlock

A subtler bug is reading stdout to EOF and only then reading stderr:

~~~java
// Có nguy cơ deadlock: không dùng cách tuần tự này cho output không giới hạn.
copy(process.getInputStream(), stdoutSink);
copy(process.getErrorStream(), stderrSink);
int exitCode = process.waitFor();
~~~

Suppose the subprocess writes stdout and stderr interleaved:

1. The parent JVM is reading stdout and waiting for EOF.
2. The subprocess writes a lot of stderr; the stderr pipe fills up.
3. The subprocess blocks when writing stderr.
4. Because the subprocess has not exited, stdout is not closed; the parent JVM never receives EOF to move on to reading stderr.

The result is both sides waiting on each other. Reading each stream to EOF sequentially is unsafe if the process can write significant data onto the other stream.

If stdout and stderr must be kept separate, both must be consumed concurrently. If distinguishing them is unnecessary, stderr can be merged into stdout before starting.

## 6. Simple Approach: Merge stderr into stdout

`redirectErrorStream(true)` instructs ProcessBuilder to route the subprocess's stderr into the same stream as stdout:

~~~java
ProcessBuilder builder =
        new ProcessBuilder("verbose-tool", "--report");
builder.redirectErrorStream(true);

Process process = builder.start();
process.getOutputStream().close(); // Tool không cần stdin.

BufferedReader reader = new BufferedReader(
        new InputStreamReader(process.getInputStream()));
try {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
} finally {
    reader.close();
}

int exitCode = process.waitFor();
~~~

Here:

- stderr is merged into stdout when creating the process.
- The parent JVM only needs to read `getInputStream()`.
- The reader consumes data while the process is running.
- stdin is closed because the example assumes the tool needs no input.
- `waitFor()` is only called after the stream has been read to EOF.

`redirectErrorStream(true)` exists in Java 5. It does not write output to a file and does not cap data volume; the parent JVM still has to read the stream. When merged, the application no longer receives stdout and stderr as two separate streams. Observed order is the order data enters the merged stream and should not be used to infer exact chronological order of operations across multiple threads inside the subprocess.

### 6.1. Reading by Bytes When Output Is Not Line-Based Text

If output is binary or may contain very long lines, do not use `readLine()` to accumulate an entire line in memory. You can copy via a buffer:

~~~java
InputStream input = process.getInputStream();
OutputStream sink = new FileOutputStream("combined-output.bin");

try {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        sink.write(buffer, 0, count);
    }
    sink.flush();
} finally {
    input.close();
    sink.close();
}

int exitCode = process.waitFor();
~~~

Buffered reading caps intermediate memory. The destination file still requires quotas, free space, and an appropriate rotation/deletion policy.

## 7. Keeping stdout and stderr Separate: Concurrent Reading

If the application needs to classify logs or handle stderr differently from stdout, create one reading thread per stream. Both reading threads must run while the subprocess is still active.

Diagram:

~~~text
                  Process
              +-------------+
stdout pipe <-| stdout      |----> StreamDrainer stdout
stderr pipe <-| stderr      |----> StreamDrainer stderr
stdin  pipe ->| stdin       |<---- JVM cha đóng/gửi input
              +-------------+

                waitFor()
          sau khi hai drainer đã chạy
~~~

A minimal drainer class can continuously read and transfer data to a file:

~~~java
import java.io.Closeable;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class StreamDrainer extends Thread {
    private final InputStream source;
    private final OutputStream sink;
    private volatile IOException failure;

    public StreamDrainer(InputStream source, OutputStream sink) {
        this.source = source;
        this.sink = sink;
    }

    public IOException getFailure() {
        return failure;
    }

    public void run() {
        byte[] buffer = new byte[8192];
        boolean sinkAvailable = true;

        try {
            int count;
            while ((count = source.read(buffer)) != -1) {
                if (sinkAvailable) {
                    try {
                        sink.write(buffer, 0, count);
                    } catch (IOException e) {
                        failure = e;
                        sinkAvailable = false;
                        closeQuietly(sink);
                        // Vẫn đọc và bỏ dữ liệu còn lại để pipe không đầy.
                    }
                }
            }

            if (sinkAvailable) {
                sink.flush();
            }
        } catch (IOException e) {
            if (failure == null) {
                failure = e;
            }
        } finally {
            closeQuietly(source);
            closeQuietly(sink);
        }
    }

    private static void closeQuietly(Closeable closeable) {
        try {
            closeable.close();
        } catch (IOException ignored) {
            // Lỗi đóng được bỏ qua ở ví dụ tối giản này.
        }
    }
}
~~~

An important point in this class is that if writing to the file fails, the drainer continues reading source and discarding remaining data. If the thread stopped reading immediately when the disk filled up, the subprocess's pipe could fill up again and cause deadlock. Real applications must record sink errors, cap sizes, decide whether to cancel the process or continue discarding output, and report errors to the caller.

### 7.1. Launching Two Drainers

~~~java
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Arrays;

ProcessBuilder builder = new ProcessBuilder(
        Arrays.asList("verbose-tool", "--run"));

FileOutputStream stdoutFile =
        new FileOutputStream("stdout.log");
FileOutputStream stderrFile =
        new FileOutputStream("stderr.log");

Process process = builder.start();
StreamDrainer stdoutDrainer =
        new StreamDrainer(process.getInputStream(), stdoutFile);
StreamDrainer stderrDrainer =
        new StreamDrainer(process.getErrorStream(), stderrFile);

stdoutDrainer.start();
stderrDrainer.start();

// Ví dụ giả định tiến trình con không cần dữ liệu stdin.
process.getOutputStream().close();

int exitCode;
try {
    exitCode = process.waitFor();
    stdoutDrainer.join();
    stderrDrainer.join();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}

if (stdoutDrainer.getFailure() != null) {
    throw stdoutDrainer.getFailure();
}
if (stderrDrainer.getFailure() != null) {
    throw stderrDrainer.getFailure();
}
~~~

The example shows the main sequence:

1. Open output destinations.
2. Launch the process.
3. Create and start both drainers.
4. Close stdin if sending no data.
5. Wait for the process to exit.
6. Join both threads to ensure they finished reading and closed files.
7. Check read/write errors after threads finish.

In production code, close file sinks if `start()` fails before creating drainers; clean up streams and the process in every exception branch. If one sink fails, the drainer above continues discarding output to prevent full pipes while reporting the error via `getFailure()`. Policy may differ if output must be strictly preserved: in that case, cancel the process and fail rather than continuing to run while losing logs.

## 8. Closing stdin to Prevent the Subprocess from Waiting for Input

A process may read stdin until EOF before processing or exiting. If the parent JVM sends no data yet also does not close `process.getOutputStream()`, the subprocess may wait forever.

Example:

~~~java
Process process = new ProcessBuilder("read-until-eof-tool").start();

// Không gửi input; đóng stream để child nhận EOF.
process.getOutputStream().close();
~~~

If input needs to be sent, write the data and close the stream:

~~~java
OutputStream childStdin = process.getOutputStream();
try {
    childStdin.write("job=42\n".getBytes("UTF-8"));
    childStdin.flush();
} finally {
    childStdin.close();
}
~~~

Do not keep stdin open after finishing sending data if the subprocess needs EOF to proceed.

## 9. Two-Way Deadlock When Both Sending Input and Receiving Output

A full-duplex protocol can deadlock if the parent JVM writes a large amount of stdin before reading stdout/stderr:

1. The parent JVM keeps writing stdin; the subprocess's stdin pipe fills up.
2. The subprocess is writing stdout; the stdout pipe also fills up because the parent JVM has not read it.
3. The parent JVM blocks on writing stdin.
4. The subprocess blocks on writing stdout and reads no more stdin.

Both sides wait on each other. When needing to transmit large input while receiving large output concurrently, a dedicated writer thread and drainer threads for stdout/stderr are required. Do not write all input synchronously before starting to read output.

If input is small and the program's protocol guarantees it reads all input before writing output, writing and then closing stdin may suffice. Yet with uncontrolled tools or unbounded output, design concurrent consumption in both directions.

## 10. Do Not Let Output Fill the Heap

Reading streams continuously does not mean keeping all data in RAM. For example, using `ByteArrayOutputStream` to capture all output can grow the heap proportionally to output size:

~~~java
ByteArrayOutputStream capture = new ByteArrayOutputStream();
copy(process.getInputStream(), capture);
byte[] allOutput = capture.toByteArray();
~~~

This approach suits small output with clear limits. For large output:

- Write to a file or log sink with quota/rotation.
- Keep only a trailing portion (tail) if the goal is diagnostics.
- Count bytes and reject/cancel the task when limits are exceeded.
- Discard unneeded output while still reading the stream to EOF.
- Do not use readLine() if a single line can be arbitrarily long.

There is no Java 5 method in `ProcessBuilder` to redirect stdout/stderr directly to a file. `redirectOutput(File)` and `redirectError(File)` were added in Java 7; they can be used in applications running on Java 7+ if the runtime contract permits. Java 5 needs to read streams manually and forward data to a sink.

## 11. Handling Drainer and Process Errors

Errors can appear in different places:

| Error | Meaning and handling |
| --- | --- |
| `IOException` from `start()` | Cannot create process, e.g. invalid executable or working directory. |
| `IOException` while reading stream | Stream connection failed; record and decide whether to cancel process or fail. |
| `IOException` while writing sink | Destination file/log may be full or lose permissions; continue drain-and-discard or cancel process per policy. |
| `InterruptedException` from `waitFor()/join()` | Coordinating thread interrupted; stop process per policy, restore interrupt flag, and propagate error. |
| Non-zero exit code | Process exited yet reported failure per executable contract. |

`waitFor()` does not automatically consume stdout/stderr. It only waits for the process to exit and returns the exit code. Streams must be managed independently.

When interrupted, do not swallow the exception and keep waiting. You can call `destroy()` to request process termination, then restore the interrupt status:

~~~java
try {
    int exitCode = process.waitFor();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

`destroy()` requests terminating the process; do not assume every program or descendant process will stop instantaneously. Java 5 lacks a `waitFor(timeout, TimeUnit)` overload; timed wait overloads were added in Java 8. On Java 5, timeouts must be designed with a custom coordination mechanism and must consider race conditions between status checks, destroy, and process exit.

## 12. Choosing an Output Consumption Strategy

| Need | Strategy |
| --- | --- |
| No need to distinguish stdout and stderr | `redirectErrorStream(true)` then drain one stream. |
| Need to classify stdout and stderr | Two drainer threads running concurrently. |
| Large or binary output | Copy via byte buffer to a file/sink with quota. |
| Only need a few diagnostic lines | Bounded capture; still drain the remainder. |
| Output not needed | Drain and discard data, or redirect to an appropriate sink; do not neglect pipes. |
| Need to send large input and receive large output | Writer thread and reader threads operating concurrently. |
| Program waits for EOF on stdin | Close getOutputStream() after sending. |

## 13. Common Mistakes

| False assumption | Reality |
| --- | --- |
| `waitFor()` reads output automatically. | It only waits for process exit; stdout/stderr must still be consumed separately. |
| If small output works, large output is also safe. | Pipe buffers are finite; bugs may only appear when thresholds are exceeded. |
| Reading stdout completely then reading stderr is always safe. | stderr pipe can fill up while parent JVM waits for stdout EOF. |
| Only one thread reading stdout is needed. | If separate stderr can fill up, stderr must be read concurrently or streams merged. |
| redirectErrorStream(true) eliminates the need to read output. | It only merges two streams; the resulting pipe is still finite. |
| All output can always be kept in ByteArrayOutputStream. | Large output can exhaust the heap; need limits or off-heap/disk sinks. |
| Sending no stdin means the stream can stay open. | Child may wait for EOF; close stdin when unused. |
| Sending all stdin before reading stdout is always fine. | Both directions can fill pipes and wait for each other. |
| Stopping the drainer on file sink error is harmless. | Pipe can fill up again; continue drain-and-discard or cancel process. |
| destroy() definitely terminates the entire process tree. | Behavior depends on platform and descendant processes; needs a separate management policy. |
| Java 5 has waitFor(timeout, unit). | Timeout overloads were added in Java 8. |

## 14. Self-Check Exercises

**Question 1.** Why can calling `waitFor()` before reading stdout hang?

**Answer:** The stdout pipe can fill up; the subprocess blocks when writing and therefore does not exit, while the parent JVM waits for it to exit.

**Question 2.** Why can reading stdout to EOF and then reading stderr still deadlock?

**Answer:** stderr can fill up and block the child before the child closes stdout; the parent waits for stdout EOF and never moves on to read stderr.

**Question 3.** When do you use redirectErrorStream(true)?

**Answer:** When distinguishing the two output types is unnecessary and you want to read only a single stream.

**Question 4.** If stdout and stderr must be kept separate, how do you do it?

**Answer:** Use two concurrently running readers/drainers, each consuming one stream.

**Question 5.** Why must getOutputStream() be closed when not sending stdin?

**Answer:** So the subprocess receives EOF if it is waiting for input to end.

**Question 6.** If writing to a log file fails, what should the drainer do to avoid filling the pipe?

**Answer:** According to the chosen policy, continue reading and discarding the excess or request stopping the process; do not simply stop reading while letting the child run.

**Question 7.** Why not capture large output entirely into ByteArrayOutputStream?

**Answer:** Memory grows with output and can exhaust the heap; use files/quotas, a tail buffer, or byte limits.

## Key Takeaways

A subprocess's stdout and stderr pass through streams with finite buffers. If the parent JVM does not read, full pipes can block the child; calling waitFor before draining or reading the two streams sequentially can cause deadlock. Merge stderr with redirectErrorStream(true) when distinction is unnecessary, or use two concurrent drainers when separating streams is needed. Close stdin when unused, handle full-duplex with concurrent writer/readers, and cap output storage destinations to protect heap and disk. waitFor only waits for exit; it does not replace stream consumption.

### References

- [Java SE API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): stdin/stdout/stderr streams, waitFor, and destroy.
- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): redirectErrorStream and process configuration.
- [Java SE API — InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html): buffered reading and stream management.
- [Java SE API — OutputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStream.html): writing data and flush/close.
