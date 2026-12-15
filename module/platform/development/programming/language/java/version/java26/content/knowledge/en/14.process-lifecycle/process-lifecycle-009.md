# Exceptions When Closing Streams and Suppressed Exceptions

*API status checked against Java 26 as of 27/11/2026.*

When managing operating system processes with `ProcessBuilder`, a Java application simultaneously manages three I/O channels: the child process's stdin, stdout, and stderr. These channels are represented by streams or readers/writers on the Java side. If reading, writing, or closing a channel raises an error, the application needs to preserve both the original cause and any errors occurring during cleanup.

Java 26 adds `Process.close()` and makes `Process` implement `AutoCloseable`/`Closeable`. This method closes the process's I/O streams and then waits for the process to terminate. When closing multiple streams raises errors, `Process.close()` throws the first `IOException` and attaches subsequent stream-closing errors to it via `Throwable.addSuppressed()`. If the try block body also throws an error, try-with-resources keeps the body's error as the primary exception and attaches the error from `Process.close()` to the suppressed list.

This lesson focuses on reading the exception tree, properly closing I/O channels, avoiding deadlocks, and preserving error details when a child process terminates.

## 1. The Three I/O Channels of Process

When running:

```java
Process process = new ProcessBuilder("some-command").start();
```

Java receives a `Process` object to communicate with the child process. The three stream methods are oriented from the parent Java process's perspective:

| API | Child process channel | Data direction |
|---|---|---|
| `getOutputStream()` | stdin | Java writes data for the child process to read |
| `getInputStream()` | stdout | Java reads data written by the child process |
| `getErrorStream()` | stderr | Java reads error data written by the child process |

Corresponding reader/writer APIs:

- `outputWriter(Charset)` writes characters to stdin.
- `inputReader(Charset)` reads characters from stdout.
- `errorReader(Charset)` reads characters from stderr.

Choose one reading approach per channel. Do not use `getInputStream()` and `inputReader()` simultaneously on the same process, because the reader has its own buffer and may have read ahead bytes not yet seen by the raw stream. The same rule applies to `getErrorStream()` and `errorReader()`.

If stdout is redirected with `ProcessBuilder.redirectOutput()`, `getInputStream()` returns a null input stream. If stderr is redirected or merged with `redirectErrorStream(true)`, `getErrorStream()` returns a null input stream. This is an empty stream, not a Java `null` reference.

## 2. What Does Closing a Stream Mean for the Child Process?

Closing each channel has a different effect:

- Closing the Java stream returned by `getOutputStream()` or its corresponding writer closes stdin on the child process side. Many programs read until EOF before finishing processing, so closing stdin signals that Java will not send more data.
- Closing the stdout reader or stream on the Java side stops receiving output through that channel. It does not directly call `destroy()` on the child process.
- Closing the stderr reader or stream on the Java side stops receiving error messages through that channel. If unread data remains, data may be lost.

The other end of the pipe belongs to the child process. Closing a stream on the Java side ends the communication channel; the child program's subsequent behavior depends on how it handles EOF or write errors. Closing a stream is not a command guaranteeing the child process is killed.

A child process may wait for more input, keep running in the background, or write very large amounts of data to stdout/stderr. If the application does not read the pipes promptly, the operating system's finite buffer can fill up and block the child process. If Java is waiting for the child process to exit while the child process is waiting for Java to read a pipe, both sides can deadlock.

Therefore, timely resource closing must go hand in hand with reading and writing in the proper order.

## 3. Process.close() in Java 26

Starting in Java 26, `Process` implements `AutoCloseable` and provides the method:

```java
public void close() throws IOException
```

Contract of the method:

1. Closes all reader and writer streams of the process.
2. Waits for the process to terminate.
3. If closing streams produces an `IOException`, throws that error after the process has terminated.
4. If multiple streams fail to close, the first error is thrown; subsequent stream-closing errors are added to the first error via `addSuppressed()`.
5. If the thread is interrupted while `close()` waits for the process, the process is forcibly terminated; `close()` continues waiting until the process terminates and restores the interrupt status before returning or throwing `IOException`.

The `close()` method is idempotent: calling it again after the process is already closed does not repeat the closing operation. However, do not generalize this property to every class implementing `AutoCloseable`; the `AutoCloseable` interface does not require every `close()` to be idempotent.

Key point: `Process.close()` does not return an exit code. If the exit code is needed, call `waitFor()` or check `exitValue()` after the process terminates before closing the process.

## 4. How Does try-with-resources Preserve the Primary Exception?

Try-with-resources automatically closes resources when exiting a `try` block, even when the body throws an exception. If both the body and `close()` fail:

- The exception from the body is the **primary exception** thrown outward.
- Exceptions raised when closing resources are attached to the primary exception via `getSuppressed()`.
- If multiple resources are closed and multiple closes fail, each closing error is added to the suppressed list in closing order.

Example:

```java
static final class FailingResource implements AutoCloseable {
    @Override
    public void close() throws IOException {
        throw new IOException("Close failed");
    }
}

static void runTask() throws IOException {
    try (var resource = new FailingResource()) {
        throw new IOException("Task failed");
    }
}
```

If `FailingResource.close()` also throws `IOException`, the caller receives `IOException("Task failed")`. The resource closing error does not replace the original error; it appears in:

```java
catch (IOException e) {
    System.err.println("Primary: " + e);

    for (Throwable suppressed : e.getSuppressed()) {
        System.err.println("Suppressed: " + suppressed);
    }
}
```

This is a critical difference compared to closing manually in `finally`. If `finally` throws a new exception, that exception can mask the exception from the body. Try-with-resources is designed to preserve the primary error and retain cleanup errors as suppressed.

## 5. Closing Order for Multiple Resources

Resources declared in a try-with-resources header are closed in the reverse order of declaration.

```java
try (var first = openFirst();
     var second = openSecond();
     var third = openThird()) {
    doWork();
}
```

The closing order is:

1. `third.close()`
2. `second.close()`
3. `first.close()`

If the body throws an exception, that exception remains primary; all errors from the three closes are added to the suppressed list in closing order. If the body succeeds but all three closes fail, the error from `third.close()` is thrown outward; errors from `second.close()` and `first.close()` are suppressed.

This is useful when resources have dependency relationships: declare lower-level resources first and wrapping resources later, so wrapping resources are closed first. For processes, clearly decide who owns the streams and the process to avoid duplicate closing or closing the process before reading all data.

## 6. Two Levels of Suppressed Exceptions When Closing Process

Two independent levels of suppression can appear:

**Inner level – Process.close():** the process closes multiple readers/writers. If multiple stream-closing operations throw `IOException`, the first stream error is thrown from `Process.close()`; remaining stream errors are added to it.

**Outer level – try-with-resources:** if the block body processing the process already threw an exception, and then `Process.close()` also throws `IOException`, the error from `Process.close()` is added to the block body's exception.

The error tree can look like:

```text
Primary exception: IOException("Parsing process output failed")
└── Suppressed: IOException("Process stream close failed")
    ├── Suppressed: IOException("stdout close failed")
    └── Suppressed: IOException("stderr close failed")
```

This is a model illustrating the error structure. Do not assume every process close produces errors; I/O errors during close typically depend on implementation and stream state.

When investigating incidents, printing only `e.getMessage()` loses information. Preserve the exception object, cause, and all suppressed exceptions. `Throwable.printStackTrace()` normally displays suppressed exceptions, but logging systems must be configured not to record only the message.

## 7. Example: Running a Process and Preserving Resource Closing Errors

The example below runs a command, merges stdout and stderr, sends EOF to stdin, reads all output, and checks the exit code. `Process` is the outermost resource; the reader is closed before `Process.close()` runs.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

record ProcessResult(int exitCode, String output) {}

public class ProcessRunner {
    static ProcessResult run(List<String> command)
            throws IOException, InterruptedException {

        ProcessBuilder builder = new ProcessBuilder(command)
                .redirectErrorStream(true);

        try (Process process = builder.start()) {
            // No input sent; close stdin so the child process receives EOF.
            process.getOutputStream().close();

            String output;
            try (BufferedReader reader =
                         process.inputReader(StandardCharsets.UTF_8)) {
                output = reader.lines()
                        .collect(java.util.stream.Collectors.joining(
                                System.lineSeparator()
                        ));
            }

            int exitCode;
            try {
                exitCode = process.waitFor();
            } catch (InterruptedException e) {
                // waitFor() cleared the interrupt status. Restore before
                // exiting scope so Process.close() observes the interrupt signal.
                Thread.currentThread().interrupt();
                throw e;
            }

            if (exitCode != 0) {
                throw new IOException(
                        "Command failed with exit code " + exitCode
                                + "; output: " + output
                );
            }

            return new ProcessResult(exitCode, output);
        }
    }

    public static void main(String[] args) {
        try {
            ProcessResult result = run(List.of("java", "-version"));
            System.out.println(result.output());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Waiting for child process was interrupted");
        } catch (IOException e) {
            System.err.println("Process operation failed: " + e);
            for (Throwable suppressed : e.getSuppressed()) {
                System.err.println("Cleanup failure: " + suppressed);
            }
        }
    }
}
```

Key points to understand:

- `redirectErrorStream(true)` merges stderr into stdout so only one pipe needs to be read. If the two channels must be kept separate, read both concurrently.
- Close stdin before waiting for output so the child program knows no more input data will arrive.
- Read output until EOF before calling `waitFor()` to avoid full pipes blocking the child process.
- `waitFor()` retrieves the exit code; `Process.close()` at the end of the block closes remaining streams and ensures the process has terminated.
- The reader was already closed by the inner try block. `Process.close()` continues managing the process's streams; re-closing an already closed stream usually has no effect, though specific stream behavior depends on the implementation.
- If the exit code check fails and the body throws `IOException`, that error remains primary. Any error arising from `Process.close()` is added to suppressed.

In production, avoid placing the entire process output into an exception if output may contain tokens, passwords, or sensitive data. You can store output in a file with protected access permissions, cap the number of bytes held in memory, or include only the trailing portion needed for diagnostics.

## 8. When stdout and stderr Are Separate

If `redirectErrorStream(true)` is not used, the process has two independent pipes. They must be read concurrently to avoid one pipe filling up while Java waits on the other pipe.

Safe model:

```text
Java parent
  ├── reader task A: continuously drains child stdout
  ├── reader task B: continuously drains child stderr
  └── coordinator: writes stdin, closes it, waits for process,
                   then joins both reader tasks
```

You can use virtual threads or an appropriate executor to run the two reader tasks. Each reader reads only one channel. Do not share one reader for both stdout and stderr, and do not sequentially read one pipe to EOF if the child process can write large amounts of data to the other pipe.

If a reader task fails, the coordinator must retain that exception, close or cancel the associated channels according to policy, terminate the process if needed, and still wait for the process to terminate. When multiple cleanup tasks fail, record all exceptions instead of keeping only the last error.

## 9. Process.close() Does Not Replace destroy() and waitFor()

The four APIs have distinct purposes:

| API | Purpose | Guaranteed to return exit code? |
|---|---|---|
| `waitFor()` | Waits for process to terminate | Yes, returns exit code |
| `destroy()` | Requests OS to terminate process | No |
| `destroyForcibly()` | Requests forcible termination of process | No |
| `close()` | Closes reader/writer streams and waits for process to terminate | No |

`close()` is not a timeout API. If the child process does not terminate after streams are closed, `close()` can wait for a long time. If the application needs to bound time, use `waitFor(timeout, unit)` to observe the process; upon expiration, decide whether to call `destroy()` and then `destroyForcibly()`, and wait for the process to terminate before leaving scope.

Example timeout policy:

```java
boolean finished = process.waitFor(10, java.util.concurrent.TimeUnit.SECONDS);

if (!finished) {
    process.destroy();

    if (!process.waitFor(2, java.util.concurrent.TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor();
    }
}
```

This is a process control policy, not automatic behavior of `close()`. When `waitFor()` throws `InterruptedException`, the exception clears the interrupt status. If the process is inside try-with-resources, restore the interrupt status **before leaving the scope** if you want `Process.close()` to recognize the interruption and apply forcible-destroy behavior per the Java 26 contract. If you only restore it in a catch outside the scope, resource closing has already happened and may have waited on the process indefinitely.

Example handling inside the owning scope:

```java
try (Process process = builder.start()) {
    try {
        if (!process.waitFor(10, java.util.concurrent.TimeUnit.SECONDS)) {
            process.destroy();
            if (!process.waitFor(2, java.util.concurrent.TimeUnit.SECONDS)) {
                process.destroyForcibly();
                process.waitFor();
            }
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw e; // Process.close() runs during unwind and sees interrupt status
    }
}
```

If the thread is interrupted while `Process.close()` itself is waiting, the Java 26 contract requires the process to be destroyed via destroyForcibly, `close()` to continue waiting until termination, and then the interrupt status to be re-asserted. Do not catch `InterruptedException` and ignore the interrupt signal.

## 10. Reading Exit Code and Output Before Closing

If the exit code matters, call `waitFor()` before `close()`. If the output matters, read stdout/stderr to EOF before `close()`. The Java 26 API explicitly states that unread data from process input/error streams is discarded when `close()` runs.

A common sequence:

1. Launch the process.
2. Start reading stdout and stderr.
3. Send input if needed.
4. Close stdin when done sending to signal EOF.
5. Read output until EOF.
6. Call `waitFor()` to retrieve the exit code.
7. Evaluate the result.
8. Exit the try block so `Process.close()` closes remaining channels and confirms the process has terminated.

If the child process does not close stdout/stderr because another child process still holds the pipe open, reading until EOF can wait for a long time. In the case of a process tree, consider managing descendants via `ProcessHandle.descendants()` and an appropriate child termination policy; do not assume `Process.close()` automatically manages all descendants.

## 11. Reading Suppressed Exceptions Recursively

Suppressed exceptions can be nested. For example, the primary exception from the block body contains the `Process.close()` error, while the `Process.close()` error contains stdout/stderr closing errors. Traversing recursively ensures deep inner errors are not missed:

```java
static void printExceptionTree(Throwable error, String indent) {
    System.err.println(indent + error.getClass().getName()
            + ": " + error.getMessage());

    for (Throwable suppressed : error.getSuppressed()) {
        System.err.println(indent + "Suppressed:");
        printExceptionTree(suppressed, indent + "  ");
    }

    Throwable cause = error.getCause();
    if (cause != null) {
        System.err.println(indent + "Caused by:");
        printExceptionTree(cause, indent + "  ");
    }
}
```

Guard against cycles when an exception has unusual self-created cause/suppressed relationships. For standard exceptions from try-with-resources, the structure is a tree and the traversal above is suitable. In production logging systems, use a logger that supports `Throwable` to retain full stack traces while filtering sensitive data.

Do not only call `getSuppressed()` on the outermost exception and ignore cause. If an API wraps the original error inside another exception, suppressed exceptions may reside on the primary exception or on a node along the cause chain.

## 12. Why You Should Not Close Manually in finally

Pattern prone to losing errors:

```java
Process process = builder.start();

try {
    doWork(process);
} finally {
    process.close();
}
```

If `doWork()` throws `IOException A` and `process.close()` throws `IOException B`, error B from `finally` can replace error A. The log then contains only the cleanup error, losing the reason the primary operation failed.

Recommended pattern:

```java
try (Process process = builder.start()) {
    doWork(process);
}
```

Try-with-resources preserves the error from `doWork()` as primary and adds the error from `close()` to suppressed. If there was no error in the body, the close error becomes the primary error and is thrown outward.

You do not need to manually call `process.close()` at the end of the try block if `process` is already declared as a resource. Calling close manually inside the body and then letting try-with-resources close it again can make code harder to read; even though `Process.close()` is idempotent, keep one clear place responsible.

## 13. Notes on AutoCloseable and InterruptedException

`AutoCloseable.close()` declares that it may throw `Exception`. The API documentation recommends concrete implementations declare a narrower exception type and avoid throwing `InterruptedException` from `close()` because that exception interacts with the interrupt status. If `InterruptedException` becomes suppressed, the interrupt status may be handled incorrectly.

Java 26's `Process.close()` declares `IOException`, not `InterruptedException`. When a thread is interrupted while close is waiting for the process, the implementation performs forcible destroy, continues waiting, and restores the interrupt status. This is specific to `Process.close()`, not a general contract of every `AutoCloseable`.

When writing your own resource wrapper around a process or stream:

- Prefer making `close()` idempotent.
- Release resources before throwing a close error if possible.
- Do not throw `InterruptedException` from close.
- If interruption must be reported, design a separate control API and maintain interrupt status per contract.
- Do not mask the primary exception with a cleanup exception.

## 14. Checklist for Error Handling When Closing Process

- [ ] Clearly identified the process's stdin, stdout, and stderr.
- [ ] Used only one read/write API per channel: stream or the corresponding reader/writer.
- [ ] Read stdout and stderr concurrently if they are two separate pipes.
- [ ] Closed stdin after finishing sending input so the child process receives EOF.
- [ ] Read needed output data before calling `Process.close()`.
- [ ] Called `waitFor()` if the exit code is needed.
- [ ] Understood that `Process.close()` waits for process termination and is not a timeout API.
- [ ] Used try-with-resources to keep body errors as primary.
- [ ] Checked `getSuppressed()` and `getCause()` when handling errors.
- [ ] Configured timeout, destroy, and destroyForcibly policies if the process may hang.
- [ ] Restored interrupt status when catching `InterruptedException`.
- [ ] Did not write tokens, passwords, or sensitive data from stdout/stderr into logs.

## References

1. [Oracle Java SE 26 API – Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html)
2. [Oracle Java SE 26 API – AutoCloseable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html)
3. [Oracle Java SE 26 API – Throwable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html)
4. [Oracle Java Tutorials – The try-with-resources Statement and Suppressed Exceptions](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html)
5. [Oracle Java SE 26 Core Libraries Developer Guide – Process API Classes and Interfaces](https://docs.oracle.com/en/java/javase/26/core/java-core-libraries-developer-guide.pdf)
