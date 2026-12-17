# Managing Wrappers and Underlying Resources in Stream Chains

In Java, a data processing pipeline is often built from multiple wrapper classes. For example, a `BufferedReader` may wrap an `InputStreamReader`, which in turn wraps an `InputStream` reading a file or socket. Each layer adds a capability such as buffering, converting bytes to characters, decompression, or decryption. Upon completion, closing the wrapper may simultaneously close the underlying resource it uses.

The crucial point is determining **who owns the underlying resource and whether the wrapper has the right to close its delegate**. If the wrapper owns the delegate, closing the outermost wrapper is usually enough to reclaim the entire chain. If the wrapper only borrows a resource owned by the caller, it must not unilaterally close that resource. Properly managing this relationship avoids file descriptor/socket leaks, avoids prematurely closing a stream that still has consumers, and avoids multiple components assuming responsibility for closing a single resource.

In runtime resource management, these decisions directly relate to allocation/reclamation lifecycles, buffers, files, sockets, timeouts, and error handling. Inspect the contract of each specific API rather than assuming all wrappers share identical `close()` behavior.

## 1. What Are Wrappers and Underlying Resources?

A wrapper is an object that provides an additional interface or behavior built on top of another object. The inner object is commonly called the *delegate* or underlying resource.

Example of a file-reading chain:

```mermaid
flowchart TD
    A[File on OS] --> B[FileInputStream]
    B --> C[InputStreamReader]
    C --> D[BufferedReader]
    D --> E[Line-reading code]
```

- `FileInputStream` opens the file and holds the corresponding OS resource.
- `InputStreamReader` converts bytes into characters according to a charset.
- `BufferedReader` adds character buffering and convenience methods like `readLine()`.
- Business code reads data through the outermost wrapper.

A write chain has a similar structure:

```mermaid
flowchart TD
    A[Data-writing code] --> B[BufferedWriter]
    B --> C[OutputStreamWriter]
    C --> D[FileOutputStream]
    D --> E[File on OS]
```

A wrapper can wrap another wrapper or wrap the underlying resource directly. Several common classes:

| Wrapper | Added Capability | Typical Delegate |
|---|---|---|
| `BufferedInputStream` | Byte buffering on read | `InputStream` |
| `BufferedOutputStream` | Byte buffering on write | `OutputStream` |
| `InputStreamReader` | Decodes bytes into characters | `InputStream` |
| `OutputStreamWriter` | Encodes characters into bytes | `OutputStream` |
| `BufferedReader` | Character buffering, line-by-line reading | `Reader` |
| `DataInputStream` / `DataOutputStream` | Reading/writing primitive data types | Byte stream |
| `GZIPInputStream` / `GZIPOutputStream` | GZIP decompression/compression | Byte stream |
| `ZipInputStream` / `ZipOutputStream` | Reading/writing ZIP streams | Byte stream |
| `CipherInputStream` / `CipherOutputStream` | Encryption/decryption | Byte stream |

Many standard wrappers extend `FilterInputStream`, `FilterOutputStream`, `FilterReader`, or `FilterWriter`. These classes forward operations to the delegate and typically forward closing operations as well. However, exact behavior must still be checked in the specific class's API documentation.

## 2. Ownership Relationships in Wrapper Chains

### 2.1. Wrapper Owns the Delegate

In many JDK stream APIs, a wrapper is created to manage another stream. When the caller closes the wrapper, the wrapper closes the underlying delegate. For example, closing `BufferedReader` closes the reader it wraps; if that reader is an `InputStreamReader`, closing continues down to the `InputStream`.

In the chain example above, if `BufferedReader` owns the entire delegate chain, the caller only needs to manage the outermost wrapper. Closing the outermost wrapper will release the inner layers sequentially according to their contracts.

```java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

`Files.newBufferedReader` returns a reader already composed of the layers needed to read a file with the given charset. The caller owns the returned reader and closes it upon completion. There is no need to manually open an extra `FileInputStream` just to close it in a separate scope.

### 2.2. Wrapper Only Borrows the Delegate

Not every wrapper is authorized to close the underlying resource. A component may receive a stream from the caller for temporary processing; the caller retains ownership and will continue using or close the stream itself afterward.

For example, the following method only reads data from the passed-in stream:

```java
long countLines(InputStream input) throws IOException {
    BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, StandardCharsets.UTF_8));

    long count = 0;
    while (reader.readLine() != null) {
        count++;
    }
    return count;
}
```

Under this method's contract, `input` belongs to the caller. If the method closed `reader` itself, it could also close `input` via the delegate chain. Therefore, the method must clarify that it only borrows the stream and does not close a wrapper that owns the delegate. A clearer approach is using the reader only within the method scope without calling `close()` on that reader; the caller closes `input` after the method returns.

If the method needs to own the stream, express that in the API: have the method open the stream from `Path` itself or accept transferred ownership per a clearly stated contract. Avoid letting both caller and callee believe they are the owner.

### 2.3. Do Not Guess Ownership from Class Names

Names like `Wrapper`, `Reader`, or `Stream` are insufficient to determine whether `close()` closes the delegate. Check:

- The Javadoc of the `close()` method on the specific class.
- Whether the class extends `FilterInputStream`/`FilterOutputStream` or a similar forwarding class.
- Whether the constructor taking the delegate transfers ownership or only borrows it.
- Whether there is a flag or configuration mode controlling delegate closure.
- Whether the API has specific documentation on closing related streams/channels/sockets.

For third-party libraries, read the contract of the exact version in use. Do not rely on incidental behavior observed in one version to design long-term ownership.

## 3. Closing the Outermost Wrapper with try-with-resources

Java supports `try-with-resources` for objects implementing `AutoCloseable`. `Closeable` is a subinterface of `AutoCloseable` for closable resources. Upon exiting the `try` block, resources are closed in reverse order of initialization.

For a wrapper chain with nested ownership, the simplest approach is placing the outermost wrapper in the resource scope:

```java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                Files.newInputStream(path), StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

Here, `reader` is the owner of the wrapper chain. When `reader.close()` runs, it closes the inner reader, and then `InputStreamReader` closes the `InputStream`. The file descriptor is released when the underlying stream closes.

This can be simplified with high-level APIs like `Files.newBufferedReader`, `Files.newBufferedWriter`, or `Files.lines` (with a `Stream` that needs closing). Prefer APIs that make resource scope and ownership explicit so code has fewer chances to close wrongly.

### 3.1. Avoid Registering the Same Delegate Multiple Times

Look at this example:

```java
try (InputStream raw = Files.newInputStream(path);
     InputStream buffered = new BufferedInputStream(raw)) {
    consume(buffered);
}
```

Upon leaving the scope, Java closes `buffered` first. `BufferedInputStream.close()` usually closes `raw` underneath. Then the `raw` resource is closed a second time by `try-with-resources`.

Standard JDK streams generally have repeated-close behavior compliant with the `Closeable` contract, but do not turn that into a universal assumption for every `AutoCloseable` or custom wrapper. Repeated closing can cause errors or side effects if a custom class does not support idempotency.

If the wrapper owns the delegate, only register the outermost wrapper as the resource owner. If the caller needs to keep the delegate open, use a wrapper that does not close the delegate or an API with a documented ownership mode. Never simultaneously declare the wrapper as owning the delegate while letting another scope independently close the delegate.

### 3.2. Errors When Constructing a Wrapper

A situation requiring attention is when the underlying resource is already open, yet the wrapper's constructor can fail. For instance, `GZIPInputStream` must read the header immediately during initialization. If the constructor throws an exception before the wrapper finishes constructing, the wrapper's resource variable is not yet registered with `try-with-resources`; the underlying stream might remain unclosed.

A helper can be used to transfer ownership only after the wrapper is successfully constructed:

```java
static InputStream openGzip(Path path) throws IOException {
    InputStream raw = Files.newInputStream(path);
    try {
        return new GZIPInputStream(raw);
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
    consume(input);
}
```

The helper is responsible for closing `raw` if wrapper creation fails. Upon successful return, ownership is transferred to the wrapper and the caller manages the wrapper with `try-with-resources`. For other wrappers, verify whether the constructor can fail after receiving the resource and whether it closes the delegate itself upon failure.

## 4. `close()`, `flush()`, and `finish()` Have Different Roles

These three operations are not interchangeable:

| Operation | Purpose | Releases delegate? |
|---|---|---|
| `flush()` | Pushes buffered data down to the lower layer when supported by the API | No; stream remains open |
| `finish()` | Completes the format or transformation being written, e.g., GZIP/ZIP | Typically does not close the underlying stream |
| `close()` | Ends the resource lifecycle; wrapper may flush/finalize and then close the delegate | Possibly, depending on class contract |

With `BufferedOutputStream` or `BufferedWriter`, data may still sit in the buffer. Closing the wrapper typically performs the necessary flush before closing the delegate. Calling only `flush()` will not release the file descriptor or socket.

Some compression streams provide `finish()`. For example, `GZIPOutputStream.finish()` completes the GZIP data and writes the format trailer without closing the underlying stream itself. This is useful when additional data must be written to the same underlying stream after the GZIP portion. After all content is complete, the wrapper and the owner of the underlying stream must still be closed according to the designed ownership.

```java
try (OutputStream raw = Files.newOutputStream(path)) {
    try (GZIPOutputStream gzip = new GZIPOutputStream(
            new NonClosingOutputStream(raw))) {
        gzip.write(payload);
        gzip.finish();
    }
    // gzip is closed; the close shield keeps raw open for writing the next part.
    // The next part can be written per the enclosing protocol.
    raw.write(footer);
}
```

The example uses `NonClosingOutputStream` defined in the next section. `GZIPOutputStream.close()` finishes and closes the intermediate wrapper; the close shield only flushes so `raw` stays open for the caller to write the next part. When the outer scope ends, the caller closes `raw` exactly once.

## 5. Keeping the Underlying Resource Open with a Close-Shield Wrapper

Sometimes a component needs a wrapper for reading/writing but must not close the underlying resource. For example, a method creates a `GZIPOutputStream` to write a compressed segment into a stream owned by the caller. If the method closes `GZIPOutputStream`, the underlying stream might be closed as well.

An intermediate wrapper whose `close()` only flushes without closing the delegate can be used:

```java
final class NonClosingOutputStream extends FilterOutputStream {
    NonClosingOutputStream(OutputStream delegate) {
        super(delegate);
    }

    @Override
    public void close() throws IOException {
        flush();
    }
}
```

Then:

```java
void writeCompressedPart(OutputStream callerOwned, byte[] data)
        throws IOException {
    try (GZIPOutputStream gzip = new GZIPOutputStream(
            new NonClosingOutputStream(callerOwned))) {
        gzip.write(data);
    }
    // callerOwned remains open; caller is responsible for final flush/close.
}
```

When `gzip.close()` runs, the GZIP stream finishes the compressed data and closes `NonClosingOutputStream`. This wrapper only flushes and keeps `callerOwned` open. The caller continues to be responsible for closing the underlying stream.

This technique is *close shielding*. Java SE does not provide a universal `CloseShieldOutputStream` class in `java.io`; some third-party libraries provide a similar class. If writing one manually, document clearly in the contract that `close()` does not close the delegate. For output streams, the wrapper should handle flushing according to protocol goals. Do not use a close shield to hide ambiguous ownership or to keep sockets/files open unexpectedly.

A `NonClosingInputStream` can be created similarly if a reading wrapper needs to finish without closing input owned by the caller:

```java
final class NonClosingInputStream extends FilterInputStream {
    NonClosingInputStream(InputStream delegate) {
        super(delegate);
    }

    @Override
    public void close() {
        // Intentionally does not close delegate; caller remains owner.
    }
}
```

Only apply this when the invoked API can function properly without owning the input. If the wrapper needs to keep the underlying resource alive for a long duration, the caller must ensure the delegate is not closed until the wrapper finishes.

## 6. Sockets, Channels, and Stream Adapters

Not every stream starts from a file. Many streams are obtained from sockets or channels, and closing the adapter can close the underlying resource.

### 6.1. Socket Streams

`Socket.getInputStream()` and `Socket.getOutputStream()` return streams tied to the socket. By `Socket`'s contract, closing an associated stream can close the socket. Therefore, decide whether the socket or the stream is the owner in the current scope.

For example, if the scope owns the socket:

```java
try (Socket socket = new Socket(host, port)) {
    InputStream input = socket.getInputStream();
    OutputStream output = socket.getOutputStream();
    exchange(input, output);
}
```

Here, the code only borrows the streams; closing the socket upon leaving scope releases the connection and related streams. If an API requires closing a stream to terminate the protocol, do so according to the socket and application protocol contract. For connections shared across multiple threads, stop in-flight operations before closing the socket.

### 6.2. Channel Adapters

`Channels.newInputStream(channel)` and `Channels.newOutputStream(channel)` create stream adapters over a channel. Closing the adapter may close the channel per the API contract. When creating an adapter, treat it as part of the same ownership chain or keep the channel caller-owned and design a non-closing wrapper if continued usage is needed.

Do not close both the channel and the adapter in independent scopes without a clear owner. Check the Javadoc of the specific adapter, especially when working with selectable channels or shared channels.

## 7. High-Level Stream APIs Also Need Closing

Some APIs return objects not named `InputStream` that still hold underlying resources:

- `Files.lines(path)` returns a `Stream<String>` tied to a file; `close()` must be called after processing.
- `Files.list(path)` and `Files.walk(path)` return streams that need closing to release directory resources.
- `Scanner` can close the underlying source when `Scanner.close()` is called.
- `BufferedReader.lines()` returns a stream reading over the reader; the stream does not automatically replace the responsibility to close the reader, so manage `BufferedReader` in `try-with-resources`.

Example:

```java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.filter(line -> !line.isBlank())
         .forEach(this::process);
}
```

A `Stream` object in Java does not close automatically simply because a terminal operation like `forEach()` completes. When a stream is created from a resource-holding API, manage it with `try-with-resources`.

## 8. Error Handling When Closing Wrappers and Delegates

When closing a wrapper chain, errors can occur at the outer layer or in the underlying delegate. For example, flushing the buffer fails, writing the GZIP trailer fails, or closing the file/socket throws `IOException`.

With `try-with-resources`, Java attempts to close registered resources. If the `try` body already threw an exception, that exception is the primary error; errors raised during closing are stored as suppressed exceptions. If the `try` body did not fail but `close()` fails, the closing error may be thrown to the caller.

When writing custom wrappers:

- Specify clearly whether the wrapper owns the delegate.
- Ensure `close()` performs cleanup in order and only closes the delegate per contract.
- If the wrapper needs to flush/finalize, do so before closing the delegate.
- If multiple cleanup steps can fail, attempt to complete all required steps and preserve the original error along with suppressed errors.
- Only guarantee idempotent close if the class is designed and tested for that behavior.
- Do not swallow `IOException` without reason and without recording the error.

Some classes like `PrintWriter` have special behavior: they record I/O errors internally instead of throwing `IOException` directly from write methods. After writing or flushing, use `checkError()` if error verification is needed per class contract.

## 9. Common Ownership Mistakes

- **Closing the outer wrapper and then closing the delegate again in another scope.** This creates a double-close and can cause side effects with custom wrappers.
- **Not closing the wrapper because of thinking only the underlying resource needs closing.** Wrappers can hold buffers or state that must be released.
- **Closing a wrapper that borrows a caller's resource.** The caller continues using an already-closed stream.
- **Keeping a delegate open with no clear owner.** File descriptors or sockets leak.
- **Closing a stream tied to a socket/channel without knowing it also closes the underlying resource.** Shared connections drop unexpectedly.
- **Flushing without closing.** Buffers are pushed out, but OS resources remain open.
- **Closing the raw stream before the wrapper.** The wrapper may fail to flush buffered data or fail to finalize the format.
- **Wrapper constructor fails after opening the raw stream.** The underlying resource can be abandoned if ownership was not transferred safely.
- **Treating every `AutoCloseable` as idempotent.** Some implementations may error or produce side effects when closed multiple times.
- **Failing to close `Stream` from `Files.lines`, `Files.walk`, or `Files.list`.** File/directory resources can remain held.

## 10. Checklist Before Closing a Stream Chain

- [ ] Identify the underlying resource and all wrappers wrapping it.
- [ ] Identify which wrappers own the delegate and which only borrow.
- [ ] Ensure only one owner is responsible for closing the underlying resource.
- [ ] Close the outermost wrapper first so it finishes and closes the delegate per contract.
- [ ] Do not register the same delegate across multiple independent scopes unless repeated closing was deliberately designed.
- [ ] For wrapper constructors that can fail, ensure the raw resource is still closed.
- [ ] Clearly distinguish `flush()`, `finish()`, and `close()`.
- [ ] For socket/channel adapters, verify whether closing the stream also closes the socket/channel.
- [ ] For high-level streams from `Files`, manage the stream with `try-with-resources`.
- [ ] Record cleanup errors and preserve the primary exception.
- [ ] Use a close shield only when the caller needs to keep the delegate open and ownership is clearly defined.

When working with stream chains, trace from the outermost wrapper down to the delegate to understand data flow, then determine ownership in the reverse direction. If the wrapper owns the delegate, manage the outermost wrapper in a single scope and let it close the inner layers per the API contract. If the delegate belongs to the caller, the wrapper must be designed to borrow the resource or use an appropriate close shield. Combining `try-with-resources`, understanding `flush`/`finish`/`close`, and checking socket/channel adapter contracts will ensure the right resources are released without accidentally closing the underlying resource.
