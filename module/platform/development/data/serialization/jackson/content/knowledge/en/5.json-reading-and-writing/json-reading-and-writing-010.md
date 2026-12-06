# Distinguishing Generator Closing, Flush, and Storage Durability

When writing JSON with Jackson, calling a method to write a value is only part of the output lifecycle. `JsonGenerator` also has its own buffer, may write to an `OutputStream` that also has a buffer, and ultimately data may pass through operating system buffers before being saved to the storage device. Therefore, three commonly confused actions must be distinguished:

- **`flush()`** pushes data held in the relevant buffers down to the next layer.
- **`close()`** ends the generator's lifecycle, completes any still-open JSON structures according to configuration, and releases resources owned by the generator.
- **Durability** refers to the ability of data to survive a crash or when the process/system stops. Calling `flush()` or `close()` does not automatically mean data has been durably written to the storage device.

Understanding this boundary helps avoid truncated JSON, avoid accidentally closing streams owned by other components, and choose the right level of guarantee when writing files or sending responses over the network.

## 1. Which buffer layers does data pass through?

When Jackson writes an object to JSON, the data flow can pass through multiple layers:

```mermaid
flowchart TD
    A[Java object] --> B[Jackson serializer]
    B --> C[JsonGenerator buffer]
    C --> D[OutputStream or Writer]
    D --> E[Application or library buffer]
    E --> F[Operating system buffer]
    F --> G[Storage device or transport layer]
```

Not every application has every layer. For example, `FileOutputStream` does not add a Java buffer like `BufferedOutputStream`, while an HTTP response may have a buffer managed by a servlet container. Even so, the core point remains the same: data leaving Jackson's buffer has not necessarily left all underlying buffers.

`JsonGenerator` is responsible for producing JSON tokens and managing its own buffer. When the buffer fills up, Jackson can automatically write part of the data down to the target. `flush()` requests pushing any remaining pending data down to the target; the target determines the specific meaning of flush at the next layer.

## 2. What does `flush()` do?

`JsonGenerator.flush()` instructs the generator to push JSON data currently held in its buffer out to the underlying target. For an `OutputStream` or `Writer` that supports flushing, the generator also calls flush on the target if the `FLUSH_PASSED_TO_STREAM` feature is enabled.

In Jackson 2, this feature is named:

```java
JsonGenerator.Feature.FLUSH_PASSED_TO_STREAM
```

This feature is enabled by default. You can disable it if you want `flush()` to only push the generator's internal buffer without calling `flush()` on the target:

```java
generator.disable(JsonGenerator.Feature.FLUSH_PASSED_TO_STREAM);
```

Normally, there is no need to disable this feature. Let flush propagate down to the target when the application genuinely needs data forwarded through buffer layers. However, understand that the target's `flush()` still only means whatever that target's contract specifies.

### 2.1. When is flush needed?

Flushing is useful when the program is writing a long-lived data stream and the receiver needs to see already-generated data before the entire stream ends. For example:

- Writing individual JSON records to a connection or streaming protocol.
- Writing part of a response so the client can begin receiving data early.
- Pushing data through `BufferedOutputStream` before another component reads the same underlying destination.
- Finishing a write segment before handing control of the stream to another component.

If you are only producing one small JSON document and finishing immediately, closing the generator already flushes pending data. Calling flush after every field or token is usually unnecessary and can hurt performance by causing excessive writes to lower layers.

### 2.2. Flush is not close

After calling `flush()`, the generator remains open and can continue writing more tokens. For example, a JSON array can be written in parts:

```java
JsonGenerator generator = factory.createGenerator(outputStream);
generator.writeStartArray();

generator.writeString("first");
generator.flush(); // Existing JSON segment is pushed down to target.

generator.writeString("second");
generator.writeEndArray();
generator.close();
```

Flushing does not end the array, does not mark the generator closed, and does not release resources. The receiver may already see part of the data, yet does not yet have a complete JSON document to parse, depending on the protocol and timing.

## 3. What does `close()` do?

`JsonGenerator.close()` ends the JSON writing lifecycle. This operation releases internal resources and finishes writing any remaining pending data. Behavior toward still-open JSON structures and the underlying target is governed by generator features.

Two features to know are:

| Feature | Meaning | Default in Jackson 2 |
|---|---|---|
| `AUTO_CLOSE_JSON_CONTENT` | When closing the generator, automatically write closing tokens for open objects/arrays | Enabled |
| `AUTO_CLOSE_TARGET` | When closing the generator, close the target managed by the generator if the target supports closing | Enabled |

With `AUTO_CLOSE_JSON_CONTENT`, if code called `writeStartObject()` without calling `writeEndObject()`, closing can automatically write the closing token. This mechanism helps prevent some truncated JSON caused by forgetting to close structures, but should not be relied on to replace explicit structure management. The generator cannot know whether an object already contains all fields required by business logic.

With `AUTO_CLOSE_TARGET`, the generator typically closes the underlying `OutputStream` or `Writer` when the generator itself is closed. This makes sense if the generator owns the target. If the stream is managed by the caller or another component, clearly establish who has the right to close it.

### 3.1. Using try-with-resources when the generator owns the stream

If the application creates both the stream and the generator to write a dedicated file, try-with-resources is a clear way to manage lifecycles:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class JsonFileWriter {
    public static void write(Path path, Object value) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        JsonFactory factory = mapper.getFactory();

        try (OutputStream output = Files.newOutputStream(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE
        ); JsonGenerator generator = factory.createGenerator(output)) {
            mapper.writeValue(generator, value);
        }
    }
}
```

In the example, the generator is created from a stream owned by the method. Upon exiting the `try` block, the generator is closed first, then the stream is closed. Closing the generator finalizes the JSON and pushes remaining data; closing the stream releases the file resource. If an exception occurs during writing, try-with-resources still attempts to close the opened resources.

### 3.2. When another component owns the stream

There are cases where the caller provides a stream to a write method and still needs to keep using the stream after the method returns. For example, a data segment is written to an archive or a response whose lifecycle is managed by a framework.

In that case, disable `AUTO_CLOSE_TARGET` on the generator:

```java
public static void writeValue(
        ObjectMapper mapper,
        OutputStream output,
        Object value
) throws IOException {
    JsonGenerator generator = mapper.getFactory().createGenerator(output);
    generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);

    try (generator) {
        mapper.writeValue(generator, value);
        generator.flush();
    }
}
```

The generator is still closed to finalize the JSON segment and release its buffer, while the underlying target is not closed along with it. Stream ownership remains with the caller. If the caller wants to terminate the stream, the caller closes it at the place managing its lifecycle.

Do not disable `AUTO_CLOSE_TARGET` mechanically. If the function creating the stream is also the sole place responsible for closing it, let the generator close the target or close the stream explicitly in the corresponding resource management block.

## 4. Do flush and close guarantee data durability?

**No.** Flush and close primarily address pushing data through buffers and releasing resources. They are not a general guarantee that bytes have been durably written to physical hardware.

For example, with a file:

1. Jackson writes tokens to `JsonGenerator`'s buffer.
2. `flush()` pushes data down to `FileOutputStream` or `BufferedOutputStream`.
3. The stream may push data down to the operating system.
4. The operating system may hold data in the page cache before writing to the storage device.
5. The storage device or controller may in turn have its own cache.

When step 2 or 3 finishes, the application has moved data out of its own buffers. That does not necessarily mean data has cleared every cache and is guaranteed after a power loss or hardware failure.

### 4.1. Requesting file data synchronization with `FileChannel.force()`

If the application requires requesting the operating system to synchronize file contents to the storage device, Java NIO provides `FileChannel.force()`:

- `force(false)` requests syncing file contents.
- `force(true)` requests syncing both file contents and metadata.

The example below writes JSON to a `FileChannel`, closes the generator while keeping the channel open, and then requests synchronization:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.OutputStream;
import java.nio.channels.Channels;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class DurableJsonFileWriter {
    public static void write(Path path, Object value) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE
        )) {
            OutputStream output = Channels.newOutputStream(channel);
            JsonGenerator generator = mapper.getFactory().createGenerator(output);

            // Generator is closed, without closing the caller-owned channel.
            generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);
            try (generator) {
                mapper.writeValue(generator, value);
            }

            // Request the OS to synchronize file contents and metadata.
            channel.force(true);
        }
    }
}
```

Ordering is critical: the generator must finalize and push the last bytes before calling `force(true)`. The channel must only be closed after force completes. If the generator closes the channel first, the program cannot call `force()` on an already-closed channel.

`force(true)` is a synchronization request at the OS and device API level. The ultimate guarantee still depends on the filesystem, device, controller, and runtime environment. For critical storage requirements, the application also needs proper transaction design, write-error checking, safe file-replacement strategies, and crash recovery.

### 4.2. `flush()` on BufferedOutputStream

If the target is `BufferedOutputStream`, calling `flush()` on the generator with `FLUSH_PASSED_TO_STREAM` enabled will in turn call `flush()` on `BufferedOutputStream`. The stream's Java buffer is pushed down to the underlying stream.

```java
try (OutputStream file = Files.newOutputStream(path);
     BufferedOutputStream buffered = new BufferedOutputStream(file);
     JsonGenerator generator = mapper.getFactory().createGenerator(buffered)) {
    mapper.writeValue(generator, value);
    generator.flush();
}
```

In this example, flush pushes the generator's buffer and then `BufferedOutputStream`'s buffer. When the resources are closed, they finalize and release in reverse order. Yet even after that, data may still reside in the OS page cache. If file synchronization is needed, a mechanism like `FileChannel.force()` is required.

## 5. Flushing in an HTTP response differs from file durability

When Jackson writes JSON to an HTTP response, the target is usually managed by a servlet container or web framework. Calling flush may cause the response buffer to be forwarded down to the socket layer earlier. This is useful for streaming, yet does not prove the client has received or processed the data.

Distinct milestones can be separated:

| Milestone | What can be concluded |
|---|---|
| Jackson generator flush | The generator's buffer was pushed down to the target per configuration. |
| HTTP response flush | The framework/container was asked to push the response buffer down to the transport layer. |
| Bytes sent to socket | Data was handed off to the local system's network stack. |
| Client receives bytes | The client received the data at the corresponding network/application layer. |
| Client processes and stores successfully | Requires protocol- or business-layer confirmation, such as a response/acknowledgement. |

Client-side milestones cannot be inferred merely from the server calling `flush()`. If you need to guarantee the client processed the data, design an application-layer confirmation mechanism, such as the client sending an acknowledgement containing the record ID or transaction ID.

With Spring MVC, usually let the framework manage the response stream. Controllers should not manually close the output stream provided by the container. With response streaming, flush should only be performed when pushing partial data is required by the protocol design; flushing too frequently can increase network writes and degrade performance.

## 6. Does closing a generator automatically complete JSON?

JSON objects and arrays require matching start/end tokens. The generator has the `AUTO_CLOSE_JSON_CONTENT` feature to automatically write closing tokens for open structures upon closing.

Example:

```java
JsonGenerator generator = factory.createGenerator(outputStream);
generator.writeStartObject();
generator.writeStringField("status", "ready");

// If AUTO_CLOSE_JSON_CONTENT is enabled, close may write END_OBJECT.
generator.close();
```

However, you should write balanced structures explicitly:

```java
try (JsonGenerator generator = factory.createGenerator(outputStream)) {
    generator.writeStartObject();
    generator.writeStringField("status", "ready");
    generator.writeEndObject();
}
```

Auto-closing only handles closing delimiters for open JSON structures. It cannot recover forgotten fields, fix wrong data, or know that the content satisfies business requirements. In complex JSON generation code, ensure every control branch writes valid structural tokens and handles exceptions properly.

## 7. Exception handling and resource ownership

Writing JSON can fail partway through due to I/O errors, serializer errors, closed streams, or client disconnects. When that happens, the already-written data may be only an incomplete JSON document.

Some resource management principles:

- The component that creates the `OutputStream` is usually responsible for closing that stream.
- The component that creates the `JsonGenerator` is responsible for closing the generator to finalize and release buffers.
- If the generator must not close the target, disable `AUTO_CLOSE_TARGET` and let the caller close the target.
- Use try-with-resources so closing happens even when an exception occurs.
- Do not consider a file complete merely because the write method started or partially flushed.
- If updating a critical file without exposing half-written content to readers, consider writing to a temporary file, finalizing/syncing, and then replacing the target file with a move operation suited to the filesystem.

An example of writing a temporary file and renaming prevents readers from opening the target file while new content is still being written:

```java
Path temporary = target.resolveSibling(target.getFileName() + ".tmp");

try (OutputStream output = Files.newOutputStream(
        temporary,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
)) {
    mapper.writeValue(output, value);
}

Files.move(
        temporary,
        target,
        StandardCopyOption.REPLACE_EXISTING,
        StandardCopyOption.ATOMIC_MOVE
);
```

`ATOMIC_MOVE` depends on filesystem capabilities and the locations of the two files. If the filesystem does not support it, the operation may fail; the application must explicitly decide whether falling back to a regular move is allowed. Atomic renaming is also a separate concern from ensuring data has been forced down to the device.

## 8. Comparing flush, close, and force

| Operation | Primary goal | Can generator still be used afterward? | Guarantees data durability? |
|---|---|---|---|
| `JsonGenerator.flush()` | Pushes generator buffer and, per feature, flushes target | Yes | No |
| `OutputStream.flush()` | Pushes stream buffer down to lower layer per implementation | Stream stays open | No |
| `JsonGenerator.close()` | Ends generator, completes structures per config, releases resources | No | Not guaranteed by itself |
| `OutputStream.close()` | Closes stream and releases associated resources | No | Not guaranteed by itself |
| `FileChannel.force(true)` | Requests syncing file contents and metadata to storage device | Channel stays open after successful call | Increases file sync guarantee per OS contract, still depends on storage layer |

## 9. Choosing an operation by goal

- **Writing a single JSON document to a normal file:** create generator/stream in try-with-resources, write the document, then close resources. No need to flush after every field.
- **Writing parts of an open stream:** call flush at boundaries where the receiver needs to observe data, while continuing to manage the generator until the document or protocol completes.
- **Using a stream provided by a framework or caller:** determine ownership clearly. Disable `AUTO_CLOSE_TARGET` if the generator must not close the underlying stream.
- **Writing a file needing a sync request:** finalize the generator, keep `FileChannel` open, and call `force(true)` before closing the channel.
- **Sending data over HTTP:** flush can push the response buffer, yet acknowledgement is needed if business logic must know the client received or processed it.
- **Updating critical files:** combine writing to a temporary file, closing/forcing as required, and replacing the target file; handle cases where the filesystem does not support atomic move.

`flush()` answers whether data has been pushed out of the current buffer; `close()` answers whether the generator and its owned resources have ended; and durability answers whether data is guaranteed to survive a crash. These three questions belong to different layers. When designing JSON write operations with Jackson, explicitly choose the flush boundaries, the stream owner, and the storage synchronization level the application actually needs.
