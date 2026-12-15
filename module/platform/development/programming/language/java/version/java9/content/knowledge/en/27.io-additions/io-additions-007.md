# Stream Closing Responsibility: Who Owns and Who Is Responsible?

In Java, `InputStream` and `OutputStream` typically represent resources that must be released, such as files, sockets, or pipes. Calling `close()` ends usage of the stream according to the implementation's contract and can release system resources. When multiple methods use the same stream, it must be clear which method is responsible for closing it.

Java has no ownership mechanism in its type system to automatically prevent a method from closing a stream opened elsewhere. This responsibility is defined by API contracts: the place that creates and owns a resource usually closes it; a place that only receives a stream to process typically borrows the stream and lets the caller decide when to close it, unless the method's documentation explicitly states that ownership is transferred.

## 1. What Does `close()` Do?

Both `InputStream` and `OutputStream` implement `Closeable` and `AutoCloseable`. Therefore, they can be managed with `try-with-resources`. `close()` typically releases the resource attached to the stream, such as a file descriptor or connection. After closing, subsequent read/write operations are generally no longer valid under the implementation's contract and may throw `IOException`.

Closing an input stream and closing an output stream are two separate operations. For files, a program may open an independent input stream and output stream and must close both. For some resource types such as sockets, streams obtained from a socket share a lifecycle with the socket; closing the stream may also close the associated socket. Read the documentation of the API creating the stream to understand the exact scope of `close()`.

`close()` is not the same as `flush()`. `flush()` requests that buffered output data be pushed down to the underlying layer, whereas `close()` ends usage of the resource. Buffering classes like `BufferedOutputStream` and `BufferedWriter` flush remaining data upon closing. If data needs to be pushed out while continuing to use the stream, call `flush()` per the application's contract; flushing does not replace the responsibility to close the resource.

## 2. Ownership Rules: Whoever Opens It, Closes It

You can apply the following practical rules:

1. **A method opens a resource itself:** that method owns the resource and must close it, typically with `try-with-resources` right within the opening scope.
2. **A method receives a stream passed by the caller:** by default, the method only borrows the stream. It reads/writes as tasked but does not close the stream; the caller still owns it and is responsible for closing it.
3. **A method returns a newly opened stream:** the caller receives lifecycle management responsibility and must close the stream after use.
4. **A method takes ownership by explicit agreement:** if an API intentionally takes ownership and closes the stream itself, that must be clearly documented in the method's documentation. The caller must not continue using the stream after transfer.

This is an API design convention, not a permission checked by the compiler. Method names, Javadoc, and documentation should state clearly whether a method closes the passed-in stream. Callers should never have to guess.

## 3. Methods Borrowing a Stream Should Not Close It

Consider a function that copies data from input to output. Both streams are passed in by the caller, so the function only performs reads and writes:

```java
static void copy(InputStream input, OutputStream output) throws IOException {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
```

The `copy` function neither opens the streams nor closes them. The caller can continue reading from input or writing more to output after `copy` finishes. If the function placed the passed-in streams inside `try-with-resources`, it would close resources owned by the caller and could break subsequent operations.

Proper calling pattern when the caller opens both files:

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    copy(input, output);
}
```

The caller opens both streams and also closes both. When the `try` block exits, Java closes the resources in reverse declaration order: `output` is closed first, then `input`. If `copy` throws an exception, both streams are still closed.

If `copy` needs to flush output before returning, document that explicitly in its contract or let the caller invoke `flush()`. Do not close output arbitrarily just to force data to be flushed.

## 4. Methods Opening a Stream Must Close It

When a method creates a stream from a `Path` itself, it is also responsible for releasing that resource:

```java
static void printFile(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[4096];
        int count;
        while ((count = input.read(buffer)) != -1) {
            System.out.write(buffer, 0, count);
        }
    }
}
```

Here the method opens `input` itself, so it closes the stream when done, even if the loop throws an exception. `System.out` is the process's standard stream and is not owned by the method; the example does not close `System.out`.

Another case is a factory that opens a stream and returns it:

```java
static InputStream openFile(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

The caller receives an open stream and must manage it:

```java
try (InputStream input = openFile(path)) {
    // Read data here.
}
```

Do not close the stream before returning, because the caller needs to use it. Also do not return a stream that was already closed within the factory scope.

## 5. Wrappers Usually Close the Underlying Stream Too

Classes such as `BufferedInputStream`, `BufferedOutputStream`, `DataInputStream`, `DataOutputStream`, `InputStreamReader`, and `BufferedReader` typically wrap another stream or reader. When the wrapper is closed, the `close()` operation is forwarded to the underlying resource per the wrapper class's contract.

Example:

```java
InputStream raw = Files.newInputStream(path);
try (InputStream input = new BufferedInputStream(raw)) {
    // Read from input.
}
```

When `input` is closed, `BufferedInputStream` closes `raw` along with it. The wrapper manages the underlying stream.

There is no need to declare both `raw` and `input` as two independent resources in the same `try-with-resources` if the wrapper already takes responsibility for closing its delegate:

```java
// Avoid closing the same delegate twice via two resource variables.
InputStream raw = Files.newInputStream(path);
try (InputStream input = new BufferedInputStream(raw)) {
    // Read data.
}
```

An even more important point is when a wrapper is created around a stream borrowed from a caller. If the method closes the wrapper, it may also close the caller's stream. Do not treat a wrapper as independent from its delegate if the wrapper's `close()` propagates downward.

## 6. In What Order Does `try-with-resources` Close?

Java calls `close()` automatically when leaving a `try` block, whether the block finishes normally or due to an exception. If there are multiple resources, they are closed in reverse order of declaration. This is useful when the second resource depends on the first: the dependent resource is closed first.

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    copy(input, output);
} // output closes first, input closes second
```

If the `try` body throws an exception and `close()` also throws an exception, the exception from the body remains the primary exception. The exception thrown while closing is recorded as a *suppressed exception* and can be retrieved via `getSuppressed()`. If the body throws no exception but `close()` fails, the closing error is propagated to the caller.

Do not write a sloppy `finally { input.close(); }` that ignores closing errors or accidentally masks the original exception. `try-with-resources` handles closing order and suppressed exceptions more consistently.

## 7. Do Not Close Process-Shared Streams

`System.in`, `System.out`, and `System.err` are shared standard streams across the entire Java process. A normal library or helper should not close them, because doing so can prevent the rest of the application from reading standard input or writing to standard output/error.

Be careful when wrapping standard streams:

```java
BufferedReader reader = new BufferedReader(
        new InputStreamReader(System.in, StandardCharsets.UTF_8)
);
```

If `reader` is closed, the close operation can propagate down to `System.in`. In an application that needs to keep standard input open for other components, do not close this wrapper; let the component managing the process lifecycle decide when to finish using standard streams. The same rule applies to wrappers around `System.out` and `System.err`.

For sockets, treat streams as part of the connection lifecycle: the `Socket` documentation specifies that closing a stream obtained from a socket closes the associated socket. If multiple components share a connection, one component must manage ownership and close the socket when no other component needs it.

## 8. Repeated Closing and Custom Stream Classes

`Closeable` specifies that if a stream is already closed, calling `close()` again has no effect. Many standard streams follow this contract. However, you should not rely on repeated closing as a way to organize ownership: managing a wrapper and its delegate separately can be confusing, and custom `AutoCloseable` implementations are not required to be idempotent like `Closeable`.

Design one clear place responsible for closing each resource. If writing your own resource class, clearly define the post-close state, behavior on a second close, and exceptions that may be thrown; document those rules in Javadoc.

## 9. Complete Example: Verifying Ownership and Closing Order

The example below uses streams that track `close()` calls to demonstrate three points: a function that borrows streams does not close resources, closing a wrapper also closes its delegate, and `try-with-resources` closes in reverse order. The final part illustrates that an exception from `close()` is retained as suppressed when the `try` body has already failed.

Create the file `StreamOwnershipDemo.java`:

```java
import java.io.BufferedInputStream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public class StreamOwnershipDemo {
    private static final class TrackingInputStream extends ByteArrayInputStream {
        private boolean closed;
        TrackingInputStream(byte[] data) { super(data); }
        @Override public void close() { closed = true; }
        boolean isClosed() { return closed; }
    }

    private static final class TrackingOutputStream extends ByteArrayOutputStream {
        private boolean closed;
        @Override public void close() { closed = true; }
        boolean isClosed() { return closed; }
    }

    private static final class NamedResource implements AutoCloseable {
        private final String name;
        private final List<String> events;
        NamedResource(String name, List<String> events) {
            this.name = name;
            this.events = events;
        }
        @Override public void close() { events.add(name); }
    }

    // Borrows both streams: the caller remains responsible for closing them.
    private static void copy(InputStream input, java.io.OutputStream output)
            throws IOException {
        byte[] buffer = new byte[4];
        int count;
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }
    }

    @SuppressWarnings("try")
    public static void main(String[] args) throws Exception {
        TrackingInputStream input = new TrackingInputStream(
                "Java".getBytes(StandardCharsets.UTF_8));
        TrackingOutputStream output = new TrackingOutputStream();
        copy(input, output);
        System.out.println("Copied: " + new String(output.toByteArray(), StandardCharsets.UTF_8));
        System.out.println("Caller streams still open: " + (!input.isClosed() && !output.isClosed()));
        input.close();
        output.close();

        TrackingInputStream delegate = new TrackingInputStream(new byte[] {1, 2, 3});
        try (InputStream buffered = new BufferedInputStream(delegate)) {
            buffered.read();
        }
        System.out.println("Wrapper closed delegate: " + delegate.isClosed());

        List<String> closeOrder = new ArrayList<>();
        try (NamedResource first = new NamedResource("first", closeOrder);
             NamedResource second = new NamedResource("second", closeOrder)) {
            closeOrder.add("body");
        }
        System.out.println("Try-with-resources order: " + String.join(" -> ", closeOrder));

        try (AutoCloseable resource = () -> {
            throw new IOException("close failure");
        }) {
            throw new IOException("body failure");
        } catch (Exception ex) {
            System.out.println("Primary exception: " + ex.getMessage());
            System.out.println("Suppressed exception: " + ex.getSuppressed()[0].getMessage());
        }
    }
}
```

Compile with JDK 9 or later:

```bash
javac --release 9 -Xlint:all StreamOwnershipDemo.java
java StreamOwnershipDemo
```

Stdout output:

```text
Copied: Java
Caller streams still open: true
Wrapper closed delegate: true
Try-with-resources order: body -> second -> first
Primary exception: body failure
Suppressed exception: close failure
```

`copy()` only borrows the two streams, so after the function returns, both remain open. Closing `BufferedInputStream` causes the delegate to be closed as well. The two `NamedResource` instances are closed in order `second` then `first`. Finally, the error in the `try` body is preserved as the primary exception and the resource-closing error is attached via `getSuppressed()`.

## 10. Checklist When Designing APIs That Accept or Return Streams

1. Document clearly whether the method opens a stream or accepts a caller-provided stream.
2. If the method opens a resource itself, close it with `try-with-resources` in the same scope.
3. If only borrowing an input/output stream, do not close the stream or a wrapper that could close the caller's delegate.
4. If returning an open stream, state clearly that the caller must close it.
5. If transferring ownership to another method, document the transfer point and which party is responsible for closing.
6. Determine whether a wrapper forwards `close()` to its delegate; avoid managing a delegate as two separate resources.
7. Use `try-with-resources` to guarantee closing on exceptions and preserve suppressed exceptions.
8. Distinguish `flush()` from `close()`; do not close standard streams or shared application streams.

Stream closing responsibility in Java is part of the ownership contract. The component that opens a resource is normally responsible for closing it; a component that merely borrows a stream must respect the lifecycle managed by the caller. When this contract is clear, wrappers, I/O streams, and exception handling work together safely.