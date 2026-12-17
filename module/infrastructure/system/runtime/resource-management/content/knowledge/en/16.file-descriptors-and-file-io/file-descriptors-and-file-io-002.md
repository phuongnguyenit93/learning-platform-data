# Ownership of InputStream, OutputStream, Reader, and Writer

A stream in Java is typically an interface to a resource with its own lifecycle: a file descriptor, socket, pipe, file, native buffer, or a data stream provided by a framework. Finishing reading the data does not mean the resource has been released. If not closed at the right time, file descriptors and sockets can be held longer than necessary, buffers may remain unflushed, connections may not be returned to a pool, or other tasks may not receive an end-of-stream signal.

The key point to establish before calling `close()` is **who owns the stream**. The owner is responsible for ending the lifecycle and closing the resource. A method that merely borrows a stream to read or write should generally not close it on its own; the method that creates the stream or explicitly receives ownership must ensure the stream is closed on every execution path.

Ownership also affects wrappers. `BufferedInputStream`, `InputStreamReader`, `BufferedWriter`, `GZIPInputStream`, and many similar classes wrap another stream. Closing a wrapper typically closes the underlying stream as well. Therefore, without clearly defining the owner at each layer, code can accidentally close a shared resource or redundantly close a wrapper chain.

Within the scope of **RUNTIME_RESOURCE_MANAGEMENT**, this lesson focuses on the lifecycle of `InputStream`, `OutputStream`, `Reader`, and `Writer`; transferring ownership across synchronous/asynchronous APIs; closing wrappers; handling errors on close; and protecting streams whose lifecycles are managed by the process or a framework.

## Learning Objectives

After this lesson, learners can:

- Explain ownership and distinguish an owned stream from a borrowed stream.
- Determine who closes a stream when creating it, receiving it as a parameter, returning it, or handing it off to an asynchronous task.
- Use try-with-resources to close streams on both success and failure paths.
- Understand resource closing order and suppressed exceptions.
- Explain close cascading from wrappers down to the underlying stream.
- Distinguish `flush()` from `close()` on `OutputStream` and `Writer`.
- Manage shared streams such as `System.in`, `System.out`, sockets, and framework-provided streams.
- Handle lazy I/O such as `Files.lines()` without leaking file descriptors.
- Design APIs with clear ownership contracts.
- Avoid double close, premature close, and resource leaks.

## 1. Ownership Is Lifecycle Management Responsibility

Ownership is not simply about which variable holds a reference to a stream. Multiple objects can hold references to the same stream, but there must be one owner responsible for deciding when the stream is closed.

The owner typically has three responsibilities:

1. Ensure the stream is closed when the operation completes or fails.
2. Do not close the stream while other code is still permitted to use it.
3. Handle errors raised during closing without losing the primary operation error.

### 1.1. Streams Created by a Method

If a method calls `Files.newInputStream()`, `new FileInputStream()`, `Socket.getInputStream()`, or opens a new resource under an API contract, that method or the object managing that resource must establish the owner.

Example of a method opening a file itself for processing:

~~~java
public long countBytes(Path path) throws IOException {
    try (InputStream input =
                 new BufferedInputStream(Files.newInputStream(path))) {
        return input.transferTo(OutputStream.nullOutputStream());
    }
}
~~~

The method creates the stream and closes it within the same scope. Closing `BufferedInputStream` closes the wrapped underlying stream. Only the outermost wrapper needs to be managed in try-with-resources.

### 1.2. Streams Passed into a Method

A method receiving an `InputStream` or `Writer` from a caller usually only borrows the stream. The caller opened the resource and remains responsible for closing it after the method finishes.

~~~java
public long countBytes(InputStream input) throws IOException {
    // Read until EOF without closing input.
    return input.transferTo(OutputStream.nullOutputStream());
}
~~~

The contract of the method above is to consume data without taking ownership. `InputStream.transferTo()` does not automatically close either the source or destination stream.

If a method needs to take ownership, it must state so clearly in its name or API documentation. For example:

~~~java
public void importAndClose(InputStream ownedInput) throws IOException {
    try (InputStream input = ownedInput) {
        parseAndStore(input);
    }
}
~~~

The caller transfers ownership when calling the method and must not continue using or closing the stream after transferring ownership. The parameter name `ownedInput` is only a hint; Javadoc and the contract still need to state this explicitly.

### 1.3. Streams Returned to the Caller

A method that opens a resource and returns the stream typically transfers ownership to the caller:

~~~java
public InputStream openDocument(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream input = repository.openDocument(path)) {
    parseDocument(input);
}
~~~

The method opening the stream is responsible for handling errors if it cannot return the stream to the caller. Once returned successfully, the caller is responsible for closing it.

### 1.4. Streams Borrowed from a Framework or Process

Not every stream belongs to the method using it. `System.in`, `System.out`, `System.err`, and certain streams in a request/response lifecycle are managed by the process or container.

If a method closes a shared stream, other code may lose the ability to read/write. For these streams, follow the framework's contract and close them only if the API specifies that the caller receives ownership.

## 2. Four Common Ownership Scenarios

| Scenario | Typical Owner | Method's Responsibility |
|---|---|---|
| Method opens the stream itself | The method or resource-managing object | Close on every path |
| Caller passes stream for method to process | Caller | Method uses it without closing |
| Method returns a new stream to caller | Caller after successful receipt | Method transfers ownership; caller closes |
| Framework/process provides a shared stream | Framework/process | Do not close unless contract transfers ownership |

### 2.1. Conventions for APIs Accepting Streams

An API should clearly describe:

- Whether the method only borrows the stream or takes ownership.
- Whether the method reads until EOF or stops partway through.
- Whether the method flushes output.
- Whether the method closes wrappers it creates internally.
- If the operation is asynchronous, whether ownership belongs to the caller or the task after submission.

Do not force callers to infer ownership from variable names or internal implementation details.

### 2.2. Ownership and Usage Rights Are Not the Same

An object may be permitted to read a stream without being permitted to close it. A callback may use a stream while the callback is running without retaining a reference after the callback finishes. This is borrowed access: allowed to use within a scope, without the right to end the resource's lifecycle.

Conversely, once ownership has transferred to an asynchronous task, the caller must no longer close the stream right after submission. The task becomes the owner until completion or cleanup after cancellation.

## 3. try-with-resources Is the Default Mechanism

`InputStream`, `OutputStream`, `Reader`, and `Writer` all implement `Closeable`, which extends `AutoCloseable`. try-with-resources ensures `close()` is called automatically upon exiting the scope, even if the body throws an exception or returns early.

### 3.1. Reading a File

~~~java
try (InputStream input = Files.newInputStream(path)) {
    byte[] content = input.readAllBytes();
    process(content);
}
~~~

### 3.2. Writing a File

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    output.write(payload);
}
~~~

Closing an `OutputStream` also completes writing and flushes data according to the implementation's contract. There is no need to call `close()` manually again after the `try` block.

### 3.3. Reading Text Through Multiple Wrappers

~~~java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                Files.newInputStream(path),
                StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

`BufferedReader` is the outermost wrapper. When closed, the close cascades through `InputStreamReader` and then to the `InputStream` opened from the file.

### 3.4. Closing Multiple Resources

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
~~~

Resources are closed in the reverse order of declaration: `output` closes first, then `input`. This is usually appropriate because the destination data is finalized before the source is closed.

If initializing the second resource fails, the first resource that was already initialized is still closed. This is a major advantage over opening multiple resources beforehand and then placing them inside `try`.

## 4. Wrappers and Close Cascading

Wrapper classes add buffering, encoding, compression, checksums, or convenient read/write methods. Many wrappers own the underlying stream and propagate `close()` calls down to it.

### 4.1. Input Wrapper Chains

A common chain is `Files.newInputStream()` wrapped by `BufferedInputStream`, then `GZIPInputStream`. `GZIPInputStream` is the outermost wrapper; closing it closes the underlying stream chain.

For wrappers whose constructor performs I/O and can throw an exception, nesting multiple constructors inside a single resource initializer still leaves one edge case to handle: the raw stream may have opened while the outermost wrapper failed to construct. You can encapsulate opening the wrapper chain in a factory to close the raw stream if initialization fails:

~~~java
static InputStream openGzip(Path path) throws IOException {
    InputStream raw = Files.newInputStream(path);
    try {
        return new GZIPInputStream(new BufferedInputStream(raw));
    } catch (IOException | RuntimeException | Error failure) {
        try {
            raw.close();
        } catch (IOException closeFailure) {
            failure.addSuppressed(closeFailure);
        }
        throw failure;
    }
}

try (InputStream input = openGzip(path)) {
    parseCompressedDocument(input);
}
~~~

The factory transfers ownership of the wrapper chain to the caller only when initialization succeeds. If a constructor fails, the factory closes the raw stream and preserves any close error as a suppressed exception.

### 4.2. Output Wrappers

~~~java
try (Writer writer = new BufferedWriter(
        new OutputStreamWriter(
                Files.newOutputStream(path),
                StandardCharsets.UTF_8))) {
    writer.write("runtime resource ownership");
}
~~~

Closing `BufferedWriter` flushes data remaining in the buffer, closes `OutputStreamWriter` to finalize encoding, and then closes the underlying `OutputStream`.

### 4.3. Manage Only One Owner in a Wrapper Chain

Avoid declaring both the raw stream and its wrapper as two independent resources:

~~~java
// Avoid: wrapper closes underlying, then try-with-resources closes input again.
try (InputStream input = Files.newInputStream(path);
     InputStream buffered = new BufferedInputStream(input)) {
    parse(buffered);
}
~~~

When exiting the scope, `buffered` closes `input` first; then try-with-resources calls `close()` on `input` a second time. Many standard streams tolerate repeated close calls, but you should not rely on that with custom implementations or resources with special semantics.

Prefer letting the resource variable representing the outermost wrapper act as the sole owner. If you need a reference to the raw stream for another purpose, design explicit ownership rather than registering both as separate owners.

### 4.4. Do Not Assume All Wrappers Behave Identically

Most standard stream wrappers forward `close()` to the underlying resource, but the specific contract still depends on the class. Some in-memory streams may not hold OS resources; some adapters may close an associated channel or socket. Read the Javadoc of the implementation in use, especially for third-party libraries.

## 5. close(), flush(), and Data Completion

`close()` and `flush()` serve different purposes:

- `flush()` requests pushing buffered data down to the next layer while the stream remains open.
- `close()` ends the stream's lifecycle; wrappers typically flush necessary data and then release the underlying resource.

### 5.1. When Is Flush Needed?

Flushing may be needed when the producer continues using the stream while the consumer must see the data written so far. For example, a protocol needs to send a message and then wait for a response on the same socket.

~~~java
writer.write(message);
writer.flush();
Response response = readResponse(reader);
~~~

Flushing does not release a file descriptor, close a socket, or terminate a writer. It only pushes buffered data according to the implementation's semantics.

### 5.2. close() May Perform Finalization Work

Some wrappers require `close()` to finalize the data format, such as a compression stream writing a trailer/checksum, an encoder finalizing characters, or a writer flushing final data. Calling `flush()` alone does not replace `close()` in these cases.

### 5.3. Special Behavior of PrintWriter

`PrintWriter` typically does not throw `IOException` from write methods. It records errors internally; callers can use `checkError()` to inspect them. If you need to detect write errors, do not assume a `println()` call that does not throw an exception means the data was written successfully.

## 6. Exceptions When Closing Resources

`close()` can throw `IOException`. Close error handling must preserve the primary exception of the operation.

### 6.1. Suppressed Exceptions in try-with-resources

If the `try` body throws an exception and `close()` also throws an exception, the exception from the body is kept as the primary exception; the exception from `close()` is attached to the suppressed list.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    parse(input); // May throw IOException
} catch (IOException e) {
    logPrimaryFailure(e);
    for (Throwable suppressed : e.getSuppressed()) {
        logCloseFailure(suppressed);
    }
    throw e;
}
~~~

If the body completes but `close()` fails, the close error can be thrown directly. Therefore, do not ignore exceptions from try-with-resources when writing/closing data matters.

### 6.2. Avoid finally Masking the Original Exception

Error-prone manual pattern:

~~~java
InputStream input = Files.newInputStream(path);
try {
    parse(input);
} finally {
    input.close(); // Close error can mask error from parse().
}
~~~

try-with-resources handles suppressed exceptions more consistently. If you must manage close manually due to a special contract, preserve the primary exception and attach the close error via `addSuppressed()`.

### 6.3. Closing Multiple Resources

With multiple resources in the same `try`, Java closes them in reverse order. If multiple `close()` calls fail, the first exception encountered during closing is reported according to try-with-resources rules; subsequent close errors are attached as suppressed.

When investigating incidents, inspect both the primary exception and `getSuppressed()`, not just the first logged message.

## 7. Ownership in APIs Accepting InputStream or Reader

A method receiving a stream must make clear whether the stream is borrowed or ownership is transferred.

### 7.1. Methods That Only Borrow the Stream

~~~java
public Document parseDocument(InputStream input) throws IOException {
    // Method reads data but does not close input.
    return parser.parse(input);
}
~~~

Caller manages it:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Document document = parseDocument(input);
    store(document);
}
~~~

The parse method does not close `input` so the caller can continue reading, use the stream across multiple steps, or decide when to terminate it.

### 7.2. Methods That Take Ownership

~~~java
public Document parseAndClose(InputStream ownedInput) throws IOException {
    try (InputStream input = ownedInput) {
        return parser.parse(input);
    }
}
~~~

The contract must state clearly that the method will close the stream even if parsing fails. The caller must not continue using the stream after the call.

### 7.3. Passed-In Reader and Writer

The same borrowed rules apply to character streams. A method receiving a `Reader` generally does not close the caller's reader; a method receiving a `Writer` generally writes to it without closing it itself:

~~~java
public Document parse(Reader input) throws IOException {
    // Read data without closing the Reader owned by the caller.
    return parser.parse(input);
}

public void writeSummary(Report report, Writer output) throws IOException {
    output.write(render(report));
    output.flush();
    // Do not close caller's output.
}
~~~

If the `Reader` or `Writer` is opened from a file by the method itself, the method must manage them with try-with-resources. When a `Reader`/`Writer` is a wrapper like `BufferedReader` or `OutputStreamWriter`, `close()` can close the underlying character or byte stream.

### 7.4. Passed-In OutputStream

A method writing data to an `OutputStream` supplied by the caller generally does not close the stream:

~~~java
public void writeReport(Report report, OutputStream output)
        throws IOException {
    Writer writer = new OutputStreamWriter(
            output, StandardCharsets.UTF_8);
    writer.write(render(report));
    writer.flush();
    // Do not close writer because close will close caller's output.
}
~~~

The method may flush if the contract requires data to be pushed out before returning. It must not close the `writer` wrapper in this example because close cascading would close the `OutputStream` owned by the caller.

If the method needs buffering, it can wrap `output` with `BufferedWriter` and flush before returning. However, it must ensure the wrapper does not close the raw stream; either use a non-closing wrapper with an explicit contract or let the caller be responsible for creating and closing the outermost wrapper.

### 7.5. Two-Stream Copy APIs

~~~java
public void copy(InputStream input, OutputStream output)
        throws IOException {
    input.transferTo(output);
}
~~~

The `copy` method borrows both streams and does not close them. The caller owns both source and destination:

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    copy(input, output);
}
~~~

The method name or Javadoc should state clearly that `copy` does not close the streams. If you want an API that opens and closes both resources itself, accepting `Path` or resource factories can express ownership more clearly.

## 8. Do Not Close Process-Shared Streams

`System.in`, `System.out`, and `System.err` are shared streams for the lifetime of the process. A helper closing these streams can break the rest of the application.

### 8.1. System.in

If you need to create a local `Reader` without closing `System.in` when the reader finishes, use a wrapper that does not close the raw stream:

~~~java
InputStream borrowedInput = new FilterInputStream(System.in) {
    @Override
    public void close() {
        // Do not close System.in managed by the process.
    }
};

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                borrowedInput, StandardCharsets.UTF_8))) {
    processConsoleInput(reader);
}
~~~

Closing `BufferedReader` calls `close()` on the wrapper; the wrapper does not propagate the close down to `System.in`. Use this pattern only when the contract establishes that the helper does not own the raw stream.

### 8.2. System.out and System.err

Do not close a `PrintWriter` or `OutputStreamWriter` wrapping `System.out` if other parts of the process still need to write. If you need to close a local wrapper, use an adapter whose `close()` only flushes without closing the raw stream, or let a higher-level owner manage the wrapper throughout.

### 8.3. Do Not Change Ownership by Storing Static References

Storing `System.in` or `System.out` in a static field does not create new ownership. The lifecycle still belongs to the process. A class must not assume it has the right to close a resource simply because it holds a reference.

## 9. Sockets and Streams with Coupled Lifecycles

`InputStream` and `OutputStream` obtained from a `Socket` are typically bound to the lifecycle of the `Socket` itself. The socket is the higher-level owner; closing the socket closes the associated streams and releases the connection resources.

By `Socket` contract, closing the `InputStream` or `OutputStream` obtained from a socket also closes the associated socket. Therefore, closing one stream individually can make the remaining stream unusable. If the protocol needs to terminate one direction while keeping the other open, use `shutdownInput()` or `shutdownOutput()` instead of closing the stream.

~~~java
try (Socket socket = new Socket(host, port)) {
    InputStream input = socket.getInputStream();
    OutputStream output = socket.getOutputStream();

    sendRequest(output);
    readResponse(input);
}
~~~

In this example, `socket` is the managed resource. There is no need to register `input` and `output` as independent owners in the same try-with-resources.

`Socket` supports half-close operations such as `shutdownInput()` and `shutdownOutput()`. They alter one direction of communication but are not equivalent to closing the entire socket. Choose the API according to the protocol and let the owner manage when the socket is fully closed.

## 10. Framework-Provided Streams

A framework may provide streams within a lifecycle broader than a single request or response. Applications must read the framework's contract before closing.

### 10.1. Servlet Requests and Responses

A Servlet container manages the request/response lifecycle. The request `InputStream` and response `OutputStream` are typically tied to the current request. Do not close them arbitrarily in shared helpers if the framework contract expects the container to complete the lifecycle.

If a specific framework or API requires the application to close the stream, follow that contract. Do not apply the general rule of `Files.newInputStream()` to container-managed streams.

### 10.2. HTTP Response Bodies as InputStream

An HTTP client may return the response body as an `InputStream`. The caller typically must close the body stream to release or reuse the connection per the client contract:

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    processResponse(body);
}
~~~

Reading to EOF does not replace closing the body. If the body is not fully consumed, closing is still required so the client can release resources according to the implementation's policy.

### 10.3. Callbacks and Framework Adapters

If a framework passes a stream into a callback, determine how long the callback is allowed to use the stream and who closes it. Do not retain a reference to read after the callback finishes if the framework only guarantees stream validity within the callback scope.

If the callback needs to continue asynchronous processing, it must transfer ownership per the contract or copy the data into an application-managed resource before the callback returns.

## 11. Lazy I/O and Streams Returned from APIs

Some APIs return an object that looks like a collection but actually holds a resource open and reads data as elements are consumed.

### 11.1. Files.lines()

`Files.lines()` returns a `Stream<String>` read lazily from the file. This stream holds the file open and must be closed:

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> !line.isBlank())
         .forEach(this::process);
}
~~~

Do not assume terminal operations such as `forEach()` automatically close the stream. try-with-resources is the explicit way to terminate the file handle.

### 11.2. BufferedReader.lines()

`BufferedReader.lines()` creates a stream read lazily from the reader. The owner remains `BufferedReader`; close the reader in try-with-resources after processing finishes.

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    reader.lines().forEach(this::process);
}
~~~

### 11.3. Do Not Return a Lazy Stream After Closing the Source Resource

A common mistake is opening a file, creating a lazy stream, closing the file, and returning the stream to the caller. When the caller consumes it, the source is already closed:

~~~java
// Incorrect: resource is closed before the caller consumes the stream.
public Stream<String> lines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(this::isRelevant);
    }
}
~~~

If returning a lazy stream, ownership of the stream and underlying resource must be transferred to the caller; the caller must close the stream. Otherwise, the method should materialize the data into a collection and close the file before returning the result.

## 12. Ownership in Asynchronous Processing

Asynchronous lifecycles make ownership boundaries easy to confuse. A caller may submit a task and return from the method while the task is still reading or writing the stream.

### 12.1. Transferring Ownership to a Task

~~~java
Future<?> task = executor.submit(() -> {
    try (InputStream input = ownedInput) {
        parseAndStore(input);
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
});
~~~

Upon successful submission, the task takes ownership and closes the stream when finished. The caller must not close the stream immediately after submission.

If submission is rejected before the task receives ownership, the caller remains the owner and must close the resource. Design the handoff boundary clearly, especially when the executor can reject tasks or shut down.

### 12.2. Cancellation Does Not Mean the Stream Has Stopped Being Used

`Future.cancel(true)` may interrupt the thread running the task, but it does not guarantee that every `InputStream` or native I/O operation stops immediately. The task must finish using the stream before the owner closes or reuses the resource.

If the caller needs to cancel an operation, determine who holds ownership, whether interrupt/close mechanisms are supported by the API, and when it can be confirmed that the resource is safe to release.

### 12.3. Do Not Arbitrarily Share the Same Stream Across Multiple Consumers

`InputStream` and `Reader` typically have a read position that mutates over time. Multiple consumers reading concurrently can contend over data, corrupt framing, or cause premature closure. If multiple consumers are needed, have one owner read and distribute parsed messages/data, or create independent streams from a re-readable source.

## 13. API Contracts and Safe Helper Design

Ownership should be expressed directly in the API. You can use conventions such as:

| API Pattern | Recommended Contract |
|---|---|
| `openX()` returning `InputStream` | Caller owns and must close |
| `parse(InputStream borrowed)` | Method only borrows, does not close |
| `parseAndClose(InputStream owned)` | Method takes ownership and closes |
| `write(OutputStream borrowed)` | Method writes/flushes per contract, does not close |
| `copy(input, output)` | Borrows both, does not close |
| `submit(InputStream owned)` | Task takes ownership after successful submission |
| `withReader(callback)` | Factory/helper opens, callback uses within scope; helper closes after callback |

### 13.1. Helper Opening and Closing Within the Same Scope

~~~java
public void withReader(
        Path path,
        Consumer<BufferedReader> action) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        action.accept(reader);
    }
}
~~~

The callback may use `reader` only while the callback is executing. Do not retain `reader` for use after `action` returns. For callbacks that can throw checked exceptions or need to return a result, design an appropriate functional interface rather than losing the exception.

### 13.2. Non-Closing Wrappers

When calling a library whose contract closes the stream itself while the application still owns the original stream, you can pass a wrapper whose `close()` does not close the underlying stream:

~~~java
OutputStream nonClosing = new FilterOutputStream(callerOutput) {
    @Override
    public void close() throws IOException {
        flush();
    }
};

thirdPartyWriter.writeDocument(nonClosing);
~~~

This example allows the library to close the wrapper while only flushing the caller-owned output. Use this only when the library's contract actually requires or may invoke `close()`; the wrapper does not replace the caller closing `callerOutput` after the entire operation finishes.

## 14. Common Ownership Mistakes

- **Method opens a stream without closing it:** file descriptors, sockets, or native resources are retained.
- **Method closes the caller's stream:** the caller can no longer use the resource per contract.
- **Closing both wrapper and raw stream as two owners:** can cause repeated close or errors on custom implementations.
- **Reading to completion without closing:** EOF does not automatically release all resources.
- **Only flushing output:** data may have been pushed, but the resource remains open.
- **Closing `System.in`/`System.out` in a helper:** breaks process-wide streams.
- **Closing framework-managed streams:** breaks the request/response lifecycle.
- **Returning a lazy stream after closing its source:** the caller receives an unusable stream.
- **Submitting a task and then having the caller close the stream:** the async task may read an already-closed resource.
- **Cancelling a task and immediately releasing the resource:** the operation may still be using the stream.
- **Swallowing close errors:** write/data-finalization errors are hidden.
- **Using `PrintWriter` without `checkError()`:** write errors may not be reported via `IOException`.
- **Not documenting ownership in Javadoc:** caller and callee each assume the other will close.

## 15. Process for Determining the Owner

**1. Identify the stream source.** Note whether the stream is opened from a file, socket, process, HTTP response, servlet container, or passed in by the caller.

**2. Identify who creates the resource.** The method creating the stream generally starts with ownership, unless the resource belongs to the lifecycle of a higher-level object/framework.

**3. Define the API contract.** Is the stream borrowed, owned, or is ownership transferred? State this clearly in Javadoc and method names when needed.

**4. Trace the wrapper chain.** List the outermost wrapper and underlying resources; understand the close cascade of each class.

**5. Place the close scope.** Use try-with-resources at the exact owner boundary and keep the resource within its usage scope.

**6. Handle errors.** Preserve the primary exception, check suppressed exceptions, and do not ignore meaningful close errors.

**7. Check async lifecycles.** If an asynchronous task uses the stream, determine when ownership transfers and handle rejection/cancellation.

**8. Check shared resources.** Do not close process/framework streams unless the contract transfers ownership.

**9. Monitor for leaks.** Track file descriptors, sockets, connections, and open resource counts over time.

## 16. Operational Checklist

- [ ] Identified the owner for every `InputStream`, `OutputStream`, `Reader`, and `Writer`.
- [ ] APIs accepting streams clearly document borrowed vs. ownership transfer.
- [ ] APIs returning streams clearly state that the caller must close them.
- [ ] Resources opened by a method are managed with try-with-resources.
- [ ] The outermost wrapper closes the underlying chain properly.
- [ ] Wrapper and underlying stream are not declared as two independent owners unnecessarily.
- [ ] Distinguished `flush()` from `close()`.
- [ ] Handled `IOException` and suppressed exceptions when close fails.
- [ ] `System.in`, `System.out`, and `System.err` are not closed arbitrarily.
- [ ] Followed contracts for sockets, HTTP clients, and framework streams.
- [ ] Lazy streams such as `Files.lines()` are closed explicitly.
- [ ] Asynchronous ownership transfers only after successful submission.
- [ ] Cancellation does not cause resources to be closed while tasks are still using them.
- [ ] Mutable streams are not shared across multiple consumers without synchronization.
- [ ] File descriptors, sockets, and open resources are monitored in production.

Ownership determines who is responsible for ending a stream's lifecycle. A method that creates a resource must close it; a method that borrows a stream must respect its owner; a method that returns a stream must transfer responsibility to the caller; and wrappers generally propagate close down to the underlying resource. Using try-with-resources at the exact ownership boundaries and documenting API contracts clearly prevents leaks, premature closes, and double closes in both synchronous and asynchronous processing.
