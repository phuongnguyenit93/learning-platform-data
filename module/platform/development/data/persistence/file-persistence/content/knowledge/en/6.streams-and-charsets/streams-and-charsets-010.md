# Handling Close Failures While Preserving the Root Cause

Closing a stream is part of the I/O operation, not merely cleanup. When closing `BufferedWriter`, Java may have to flush remaining buffered bytes down to the underlying stream; that operation can fail. `InputStream`, `OutputStream`, readers, writers, and channels can also throw errors when releasing resources. If data processing already threw an exception and `close()` then fails as well, the application must preserve both pieces of information.

Java provides *try-with-resources* to handle this case. An exception thrown inside the `try` body is retained as the primary cause; any exception thrown while closing a resource is attached to the primary exception as a **suppressed exception**. If the `try` body finishes without error, the resource-closing error is thrown as the primary exception. This enables complete diagnostics without losing the original error.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on streams, charsets, and reliability when persisting data. Examples require Java 7 or later because try-with-resources and suppressed exceptions were introduced in Java 7. Examples using `Path.of` or `Files.readString` require Java 11 or later.

## Objectives

After this lesson, you will be able to:

- Explain why closing a stream can throw an error.
- Distinguish primary exceptions from suppressed exceptions.
- Use try-with-resources to preserve the primary root cause when `close()` fails.
- Understand closing order with multiple resources and how Java handles multiple close failures.
- Inspect suppressed exceptions when logging, wrapping, or handling exceptions.
- Avoid `finally` patterns that mask the initial failure.

## 1. Why can `close()` fail?

A stream often consists of multiple layered wrappers. For example, `BufferedWriter` holds characters in a buffer; when `close()` is called, it must finish writing buffered data and close the underlying writer. If the disk is full, the device fails, the filesystem disconnects, or the provider rejects the operation, closing can throw `IOException`.

Real-world failure cases:

- `BufferedWriter.close()` pushes remaining data down to `OutputStreamWriter`, and the write fails.
- `OutputStream.close()` encounters a device or filesystem error while finalizing writes.
- `InputStream.close()` reports an error when the provider releases the resource.
- `FileChannel.close()` can report an I/O error while closing the channel.
- A custom resource implements `AutoCloseable.close()` and detects an error when flushing, committing, or releasing a lock.

`AutoCloseable` is the general abstraction for closeable resources; `Closeable` extends `AutoCloseable` and typically declares `IOException` for close errors. Try-with-resources handles both. For custom resources, declare an appropriate close exception type so callers know which error category to expect.

Therefore, never ignore close failures. For output streams, a close-time error can indicate that the final chunk of data was never written successfully. Conversely, a successful `close()` does not by itself prove data will survive a power loss; durability also involves `FileChannel.force`, the filesystem, and storage hardware.

## 2. Errors masked inside `finally`

An error-prone pattern is manually closing a resource inside `finally`:

```java
BufferedReader reader = null;
try {
    reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
    process(reader);
} finally {
    if (reader != null) {
        reader.close();
    }
}
```

Suppose `process(reader)` throws `IOException("Unable to parse record")`, and then `reader.close()` also throws `IOException("Unable to close file")`. The exception thrown in `finally` can replace the original exception on the way out of the method. The caller sees only the close failure and loses sight of the parse error that caused the operation to fail first.

This same problem arises with multiple resources or when a `finally` block performs several cleanup steps. If the final cleanup step throws, it can mask earlier errors.

Do not work around this by swallowing every exception in `finally`:

```java
finally {
    try {
        if (reader != null) {
            reader.close();
        }
    } catch (IOException ignored) {
        // Do not do this: close failures are lost completely.
    }
}
```

A close error can be critical to data integrity. You must retain it while also preserving the exception that occurred beforehand.

## 3. Try-with-resources preserves the primary exception

Try-with-resources automatically closes objects implementing `AutoCloseable`. If the `try` body throws an exception and `close()` also throws an exception, Java retains the `try`-body exception as the primary exception and attaches the close error to its suppressed list.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

void importFile(Path path) throws IOException {
    try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            processRecord(line);
        }
    }
}
```

If `processRecord` throws `IOException` and `reader.close()` also fails, the exception from `processRecord` remains the exception thrown outward. The close failure is stored in that exception's `getSuppressed()`.

### Example observing a suppressed exception

To see this behavior clearly, consider a sample resource where both processing and closing can fail:

```java
import java.io.IOException;

final class DemoResource implements AutoCloseable {
    void process() throws IOException {
        throw new IOException("Primary error while processing data");
    }

    @Override
    public void close() throws IOException {
        throw new IOException("Secondary error while closing resource");
    }
}

void demonstrateSuppressed() {
    try (DemoResource resource = new DemoResource()) {
        resource.process();
    } catch (IOException primary) {
        System.out.println("Primary exception: " + primary.getMessage());

        for (Throwable suppressed : primary.getSuppressed()) {
            System.out.println("Suppressed exception: "
                    + suppressed.getMessage());
        }
    }
}
```

Output looks like:

```text
Primary exception: Primary error while processing data
Suppressed exception: Secondary error while closing resource
```

`getSuppressed()` returns an array of suppressed `Throwable` instances. This method has been available since Java 7. Suppressed exceptions are not the `cause` of the primary exception: `getCause()` and `getSuppressed()` represent two distinct relationships.

## 4. When the `try` body has no error

If data processing finishes normally yet `close()` fails, there is no primary exception from the `try` body to preserve. In that case, the close exception is thrown directly as the primary exception:

```java
try (DemoResource resource = new DemoResource()) {
    System.out.println("Processing succeeded");
} catch (IOException closeFailure) {
    System.err.println("Closing resource failed: "
            + closeFailure.getMessage());
}
```

In this example, `process()` is not called, so only `close()` throws an error. The close exception is not inside another exception's suppressed list; it is the caught exception itself.

This is especially important for writers: the `try` body may have called `write()` without errors, yet `close()` fails while flushing buffered data. The application must treat the write operation as failed and never report success merely because earlier `write()` calls returned normally.

## 5. Multiple resources close in reverse order

When declaring multiple resources in a try-with-resources statement, Java closes them in the reverse order of initialization. The resource declared last is closed first.

```java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

The closing order is `output` first, then `input`. This is useful when a later resource depends on an earlier resource during use, such as a writer wrapping a stream or a resource created from another resource.

If the `try` body throws an exception:

1. The `try`-body exception becomes the primary exception.
2. Java calls `close()` on `output`; if it fails, that error is added to the suppressed list.
3. Java calls `close()` on `input`; if it fails, that error is also added to the suppressed list.
4. The primary exception is thrown outward with the list of close failures in closing order.

If the `try` body finishes normally but both closes fail, the failure closing `output` occurs first and becomes the primary exception; the failure closing `input` is attached as suppressed on the `output` close exception.

### Illustrating multiple close failures

```java
import java.io.IOException;

final class NamedResource implements AutoCloseable {
    private final String name;

    NamedResource(String name) {
        this.name = name;
    }

    @Override
    public void close() throws IOException {
        throw new IOException("Unable to close " + name);
    }
}

void demonstrateSeveralCloseFailures() {
    try (NamedResource first = new NamedResource("first");
         NamedResource second = new NamedResource("second")) {
        throw new IOException("Error inside try body");
    } catch (IOException primary) {
        System.out.println(primary.getMessage());
        for (Throwable suppressed : primary.getSuppressed()) {
            System.out.println(suppressed.getMessage());
        }
    }
}
```

In this case, `second` closes before `first`. Because the `try` body already threw an error, both close failures are attached to the primary exception in order: `second`, then `first`.

## 6. Resources are initialized step by step

Resource initialization expressions in `try (...)` are evaluated from left to right. If an initialization fails, any resources already initialized successfully beforehand are still closed.

Example:

```java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(target)) {
    copy(input, output);
}
```

If opening `input` succeeds but opening `output` fails, Java still closes `input`. If closing `input` also fails, that close error is suppressed on the exception thrown while initializing `output`. This prevents leaking already-opened resources when a subsequent initialization step fails.

Resources can be declared directly in the resource specification. Starting in Java 9, you can also reference a previously declared variable if it is `final` or effectively final:

```java
var input = Files.newInputStream(source);
try (input) {
    process(input);
}
```

For code targeting Java 7 or Java 8, declaring resource variables directly inside `try (...)` is more broadly compatible.

## 7. Reading suppressed exceptions when handling and logging

When catching a primary exception, log or inspect suppressed exceptions too. `Throwable.printStackTrace()` prints suppressed exceptions by default. However, some loggers or monitoring tools display only shallow message/cause fields; in those cases, inspect `getSuppressed()` explicitly.

```java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    process(reader);
} catch (IOException primary) {
    logger.error("Failed to process file {}", path, primary);

    for (Throwable closeFailure : primary.getSuppressed()) {
        logger.warn("Error closing resource for file {}", path,
                closeFailure);
    }

    throw primary;
}
```

`logger` is the application's logger. If the logger already prints the full stack trace including suppressed exceptions, do not log the same error twice; verify how your configured logger renders `Throwable`.

### Distinguishing cause and suppressed

| Relationship | Meaning | How to access |
|---|---|---|
| Cause | Another exception explaining why the current exception was created or thrown | `getCause()` |
| Suppressed | A secondary error occurring while another exception was already primary, typically a close error | `getSuppressed()` |

For example, if the persistence layer translates an I/O error into a domain exception:

```java
try {
    readAndValidate(path);
} catch (IOException primary) {
    throw new RecordStoreException("Unable to read record", primary);
}
```

Suppressed exceptions remain attached to `primary` and can be accessed via `RecordStoreException.getCause().getSuppressed()`. When wrapping exceptions, preserve the cause. Never construct a new exception with only a message, as doing so discards the original failure details and its suppressed exceptions.

## 8. Managing closing manually when try-with-resources cannot be used

For resources implementing `AutoCloseable`, prefer try-with-resources. Use manual closing only when a specific design constraint prevents placing the resource directly inside a resource specification.

When manual closing is unavoidable, the rules are:

- Remember the first exception thrown during processing.
- Attempt to close the resource in all cases.
- If a primary exception already exists, add the close error to its suppressed list and keep the primary exception.
- If no prior error occurred, allow the close error to be thrown.
- Never suppress an exception onto itself.

The pattern below illustrates those rules; it uses `throws Throwable` to cover checked, unchecked, and `Error` failures, so it is not a typical business API signature:

```java
void processManually(AutoCloseable resource) throws Throwable {
    Throwable primary = null;
    try {
        performWork();
    } catch (Throwable failure) {
        primary = failure;
        throw failure;
    } finally {
        if (primary == null) {
            resource.close();
        } else {
            try {
                resource.close();
            } catch (Throwable closeFailure) {
                if (closeFailure != primary) {
                    primary.addSuppressed(closeFailure);
                }
            }
        }
    }
}
```

`performWork()` is an illustrative business method. This code shows the exception-preservation logic, yet becomes error-prone with multiple resources, multiple return paths, or multiple cleanup steps. Try-with-resources implements this logic and handles closing order automatically, so prefer it in normal code.

## 9. Important scenarios for output streams

### Buffered writers

`BufferedWriter.write()` may only write into Java's buffer. Device or filesystem errors may surface only when the buffer flushes or when the writer closes. Therefore, consider a write successful only after the try-with-resources block exits normally.

```java
try (var writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    writer.write("record=1001");
    writer.newLine();
}
// Control reaches here only when both write and close succeeded normally.
```

If `write()` throws and `close()` also throws, the `write()` error remains primary and the close error is suppressed. If `write()` succeeds yet `close()` fails during flush, the close error is thrown and statements after `try` do not execute.

### Flush does not replace close or force

`flush()` pushes data out of the writer/stream buffer to the underlying layer. It neither releases handles nor guarantees durability on the storage device. `close()` finalizes and releases the resource; `FileChannel.force(true)` is the API requesting synchronization of file content and metadata within provider capabilities. These guarantees operate at different levels.

### Do not report success before closing completes

Avoid updating business state to `COMPLETED`, sending success notifications, or publishing a new file before the write resource closes cleanly. If close fails, the write operation cannot be considered complete. Under atomic write workflows, publish the temporary file only after writing, closing/forcing, and verification per policy.

## 10. Common mistakes

### Closing in `finally` without preserving the primary error

Close errors can hide exceptions from the `try` body. Use try-with-resources or implement full suppressed-exception logic when manual management is truly required.

### Catching and ignoring close errors

This can hide unflushed buffers or leaked resources. Ignore only after business policy explicitly evaluates the impact and records it appropriately.

### Checking only `getCause()`

Close failures in try-with-resources live in `getSuppressed()`, not `getCause()`. Check both relationships during incident investigation.

### Assuming close failures are always suppressed

If the `try` body ends normally, a close failure is the primary exception. It becomes suppressed only when another primary exception is already propagating.

### Ignoring the closing order of multiple resources

Resources close in reverse declaration order. This affects both the order and placement of suppressed exceptions.

### Creating a new exception while dropping the cause

Keeping only the message discards the stack trace, error type, and original suppressed exceptions. When wrapping errors, pass the original exception to the constructor accepting `cause`.

## 11. Testing close failure handling

Do not test only happy-path reads and writes. Create a mock `AutoCloseable` resource that deliberately fails `close()` so you can verify how your code preserves errors.

Test cases should include:

1. `try` body succeeds, `close()` succeeds: no exception thrown.
2. `try` body fails, `close()` succeeds: `try`-body exception is thrown.
3. `try` body succeeds, `close()` fails: close exception is thrown as primary.
4. `try` body fails, `close()` fails: `try`-body error is primary, close error is in `getSuppressed()`.
5. Multiple resources fail on close: verify close order and suppressed order.
6. Second resource initialization fails: verify the first resource still closes and its close error is suppressed on the initialization error.
7. Buffered writer fails on flush/close: verify the application does not report write success.
8. Exception wrapped at the persistence layer: verify both cause and suppressed exceptions remain accessible.

For integration tests, use a fault-injecting filesystem or an isolated test environment with quotas/devices to observe real I/O failures. Never induce errors by corrupting production data. Capture the primary exception, cause, suppressed list, and close order.

## 12. Practical rules

- Treat `close()` as part of the I/O operation; it can fail.
- Prefer try-with-resources for every resource implementing `AutoCloseable`.
- When both `try` body and `close()` fail, the `try`-body exception stays primary and the close error is suppressed.
- When `try` body succeeds and `close()` fails, the close error becomes the primary exception.
- Multiple resources close in reverse order of declaration.
- Inspect `getSuppressed()` during error diagnostics; distinguish it from `getCause()`.
- When wrapping exceptions, preserve the cause so suppressed exceptions on the root failure are not lost.
- Never acknowledge a write as complete until the output resource finishes closing cleanly.

## Hands-on exercise

Create a `FailingCloseResource` class implementing `AutoCloseable`. Make `process()` optionally throw `IOException`, and make `close()` optionally throw a different `IOException`. Write four test cases covering the four combinations of success and failure. Verify which exception is primary and inspect `getSuppressed()` in each case.

Next, create two differently named resources, declare them in one try-with-resources block, and make both `close()` calls fail. Verify the close order and suppressed order. Then make initialization of the second resource fail and confirm the first resource still closes.

Finally, use `BufferedWriter` to write a temporary file and design a persistence helper that reports success only after try-with-resources completes normally. Write tests verifying that an error in `write()` is not masked by a `close()` failure, and that an error occurring only during close also causes the operation to fail.
