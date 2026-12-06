# Managing Buffers, Flushing, and Resource Closing

When writing JSON with the Jackson Streaming API, `JsonGenerator` does not necessarily write every character or byte to the destination at the exact moment `writeString()`, `writeNumber()`, or `writeFieldName()` is called. The generator normally holds data in an internal buffer and writes it out in batches. This reduces the number of I/O calls and improves performance, though it also means recently written data may still reside in a buffer.

Three operations must be clearly understood:

- **Buffering:** temporarily holding data before passing it down to an `OutputStream` or `Writer`.
- **`flush()`:** pushing pending data from the generator down to the destination; depending on configuration, the flush call may also be forwarded to the underlying stream/writer.
- **`close()`:** terminating the generator, handling any open JSON structures per configuration, and closing or yielding management of the output resource according to the generator's policy.

Managing these three parts properly prevents data from staying stuck in buffers, avoids accidentally closing a stream owned by another component, and ensures resources are released even when writing throws an exception.

## 1. JsonGenerator Writes Data Through Buffer Layers

A JSON write flow typically involves these components:

```text
Application
   │ writeStartObject(), writeStringField(), ...
   ▼
JsonGenerator
   │ Jackson internal buffer
   ▼
OutputStream or Writer
   │ possibly BufferedOutputStream / BufferedWriter
   ▼
Operating system, file, or network connection
```

`JsonGenerator` converts write calls into JSON syntax and may hold bytes/characters in an internal buffer. When the buffer fills up, the generator automatically flushes part of the data to the output target. When the application calls `flush()`, the generator pushes pending data down to the target.

If the target is itself a buffered wrapper, such as `BufferedOutputStream` or `BufferedWriter`, data leaving Jackson's buffer can still sit in the wrapper's buffer. Whether flushing the generator forwards the flush call to the target depends on the `FLUSH_PASSED_TO_STREAM` feature.

Example creating a generator from an output stream:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonGenerator;

import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

JsonFactory factory = new JsonFactory();

try (OutputStream output = Files.newOutputStream(Path.of("order.json"));
     JsonGenerator generator = factory.createGenerator(output)) {

    generator.writeStartObject();
    generator.writeStringField("id", "ORD-1001");
    generator.writeNumberField("total", 250.00);
    generator.writeEndObject();
}
```

When the `try` block ends, try-with-resources calls `close()` on the generator and then on the output stream. The generator finishes writing its portion; the output stream is then closed. This fits cases where the same code block creates and owns both resources.

## 2. How Does Buffering Help?

If the generator wrote to the stream after every single character, the number of I/O calls would be huge. A buffer groups multiple pieces of data and writes them in chunks, reducing overhead.

Example:

```java
generator.writeStartObject();
generator.writeStringField("name", "An");
generator.writeNumberField("age", 28);
generator.writeBooleanField("active", true);
generator.writeEndObject();
```

These calls update the generator's output stream. The application does not need to build a complete JSON string before writing; the generator manages buffering and JSON character escaping.

Jackson has an internal buffer through its factory's I/O management. You can wrap the target with `BufferedOutputStream` or `BufferedWriter`, though that is not always necessary. Adding extra buffer layers can complicate resource lifecycles and force the application to track flushing across every layer.

Start with a generator and an appropriate output target. Add external buffering only when justified by measurements or specific I/O requirements.

## 3. What Does flush() Do?

`JsonGenerator.flush()` asks the generator to push data currently held in its internal buffer down to the output target. `flush()` does not close any JSON object/array, does not terminate the generator, and does not close the output stream.

Example:

```java
generator.writeStartObject();
generator.writeStringField("status", "PROCESSING");
generator.flush();

// The generator can still continue writing.
generator.writeNumberField("progress", 50);
generator.writeEndObject();
generator.flush();
```

The first flush pushes the data written up to that point down to the target, while the JSON object remains open. The application continues writing `progress` and then closes the object. The second flush pushes the remaining data down to the target.

For an ordinary JSON document, it is usually sufficient to let the generator flush automatically as buffers fill and call `close()` upon completion. Calling `flush()` after every field creates unnecessary I/O operations and can degrade throughput.

### 3.1. When should flush() be called?

Flushing is useful when data needs to reach the target before the generator finishes, such as:

- Writing partial results to an open connection where the receiver needs early delivery.
- Writing individual records over a streaming protocol with explicit record boundaries.
- After writing a log entry or output segment when lower layers need to receive the data immediately.
- Using `BufferedOutputStream`/`BufferedWriter` and wanting to push the wrapper's buffer down to the next layer.

For a regular JSON document written to a file, flushing before closing is usually unnecessary because `close()` completes writing. Call flush at boundaries meaningful to the protocol or application, not mechanically on every write.

## 4. FLUSH_PASSED_TO_STREAM Controls Flush Forwarding

Jackson provides `JsonGenerator.Feature.FLUSH_PASSED_TO_STREAM`. This feature determines whether calling `JsonGenerator.flush()` forwards `flush()` to the underlying output target.

- When enabled, the generator flushes its internal buffer and then calls flush on the target `OutputStream` or `Writer`.
- When disabled, the generator still pushes its internal buffer down to the target, but does not ask the target to flush its own buffer.

This feature is enabled by default in standard Jackson Core.

Example disabling flush forwarding:

```java
import com.fasterxml.jackson.core.JsonGenerator;

generator.disable(JsonGenerator.Feature.FLUSH_PASSED_TO_STREAM);
```

Suppose the target is a `BufferedOutputStream`. When `generator.flush()` is called with this feature disabled, bytes may move from Jackson's buffer into `BufferedOutputStream`'s buffer, yet the wrapper has not pushed bytes to the underlying stream. If the wrapper layer must be flushed too, the application can call `output.flush()` directly or leave flush forwarding enabled.

Normally, there is no need to disable this feature. Change it only when the application actively manages multiple buffer layers and knows exactly when data must be pushed to each layer.

## 5. How Does close() Differ from flush()?

`close()` ends the lifecycle of `JsonGenerator`. Once a generator is closed, no further write methods may be called on it.

Operations involved in closing include:

1. Completing any still-open JSON content according to the `AUTO_CLOSE_JSON_CONTENT` policy.
2. Pushing any remaining data in the generator's buffer to the target.
3. Closing the target if the generator is responsible for managing it under `AUTO_CLOSE_TARGET` or factory-managed resource rules.
4. Releasing the generator's internal resources.

`flush()` only pushes pending data; the generator stays open for further writing. `close()` terminates the generator and performs necessary finalization steps.

| Operation | Pushes generator buffer | Terminates generator | Closes target per configuration |
| --- | --- | --- | --- |
| `flush()` | Yes | No | No |
| `close()` | Yes, as part of closing | Yes | Possibly, depending on target ownership and feature |

Do not use `flush()` as a substitute for `close()`. If the generator is not closed, internal resources may leak and the target may not be finalized properly.

## 6. AUTO_CLOSE_TARGET and Stream Ownership

`JsonGenerator.Feature.AUTO_CLOSE_TARGET` controls whether the generator closes the output target when the generator itself closes. In typical configurations, this feature is enabled by default.

When the generator is created from a stream owned by the same block of code, keeping the default makes sense:

```java
try (OutputStream output = Files.newOutputStream(path);
     JsonGenerator generator = factory.createGenerator(output)) {
    generator.writeStartObject();
    generator.writeStringField("status", "DONE");
    generator.writeEndObject();
}
```

When the generator is created from a stream owned by another component, letting the generator close the stream can cause errors. For instance, a library receives an `OutputStream` from a caller to write one JSON segment, and the caller still needs to use the stream after the generator finishes.

In that case, disable auto-close target:

```java
try (OutputStream output = Files.newOutputStream(path)) {
    JsonGenerator generator = factory.createGenerator(output);
    generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);

    try (generator) {
        generator.writeStartObject();
        generator.writeStringField("message", "part of a larger stream");
        generator.writeEndObject();
    }

    // The generator is closed, while output remains managed by the outer block.
    output.write('\n');
}
```

This example illustrates resource ownership: the outer block creates and closes `output`; the generator merely uses it and does not close the target when closing itself. Only when the outer block exits is `output` closed.

In newer Jackson versions, stream feature configuration can be expressed via `StreamWriteFeature.AUTO_CLOSE_TARGET` in the newer builder/configuration API. Use the API matching your project's dependency version; `JsonGenerator.Feature.AUTO_CLOSE_TARGET` remains familiar across many Jackson 2.x examples.

Note: if the factory itself opens a stream from a `File` or another factory-managed resource, the factory may treat it as a managed resource and close it when the generator closes. If the caller must manage the lifecycle, pass a caller-created `OutputStream`/`Writer` and configure ownership explicitly.

## 7. AUTO_CLOSE_JSON_CONTENT: Closing Open JSON Structures

`JsonGenerator.Feature.AUTO_CLOSE_JSON_CONTENT` controls whether the generator automatically completes unclosed objects or arrays when `close()` is called. This feature is enabled by default in standard Jackson Core.

Example:

```java
JsonGenerator generator = factory.createGenerator(output);
generator.writeStartObject();
generator.writeStringField("id", "ORD-1001");
// Forgot writeEndObject()
generator.close();
```

With `AUTO_CLOSE_JSON_CONTENT` enabled, the generator can automatically write the closing token for the open object before closing. This helps produce syntactically complete JSON in certain cases, but should not replace proper management of start/end pairs.

For arrays nested inside objects, the generator closes open structures in the order required to finish the containers. However, auto-closing cannot fix every logic error, such as a field still waiting for a value or an application writing an invalid token sequence that violates the contract.

If the feature is disabled:

```java
generator.disable(JsonGenerator.Feature.AUTO_CLOSE_JSON_CONTENT);
```

the generator will not automatically append closing tokens for unclosed containers on close. If code omits `writeEndObject()` or `writeEndArray()`, the output may be incomplete JSON and the receiving parser will report an error.

Therefore, it is normally best to keep the default feature enabled while still explicitly writing `writeEndObject()`/`writeEndArray()`. Explicit start/end structures make code easier to read, easier to test, and independent of the generator auto-fixing the tail.

## 8. Combining try-with-resources to Prevent Resource Leaks

Java try-with-resources automatically invokes `close()` on resources when exiting the block, even if an exception is thrown. `JsonGenerator` implements `Closeable`, so it can be used directly.

```java
try (JsonGenerator generator = factory.createGenerator(output)) {
    generator.writeStartArray();
    generator.writeString("Java");
    generator.writeString("Jackson");
    generator.writeEndArray();
}
```

When the generator is the only resource owned by the code snippet, this is simple. If the output target is also owned by the code and closing order must be explicit, declare both resources in the same try-with-resources statement:

```java
try (OutputStream output = Files.newOutputStream(path);
     JsonGenerator generator = factory.createGenerator(output)) {
    generator.writeStartArray();
    generator.writeNumber(10);
    generator.writeNumber(20);
    generator.writeEndArray();
}
```

Java closes resources in reverse order of declaration: the generator closes first, and then `output` closes. This works well because the generator needs the target to remain open while finalizing writes.

If the generator closes the target automatically by default, closing `output` a second time via try-with-resources is generally idempotent on standard streams, though explicit ownership management avoids relying on the behavior of a particular stream implementation.

## 9. BufferedOutputStream and BufferedWriter

An application can wrap a target in an external buffer:

```java
try (OutputStream file = Files.newOutputStream(path);
     BufferedOutputStream buffered = new BufferedOutputStream(file);
     JsonGenerator generator = factory.createGenerator(buffered)) {

    generator.writeStartObject();
    generator.writeStringField("status", "READY");
    generator.writeEndObject();
    generator.flush();
}
```

Here at least two buffer layers may exist: the generator's buffer and `BufferedOutputStream`'s buffer. With `FLUSH_PASSED_TO_STREAM` enabled, `generator.flush()` forwards the flush down to the wrapper, causing the wrapper to push its buffered data to the file stream.

If this feature is disabled, `generator.flush()` pushes Jackson's buffer into `BufferedOutputStream`, and the wrapper may still retain the data. In that case, call `buffered.flush()` if the application truly needs the wrapper buffer pushed at that moment.

For `Writer`, the same principle applies to `BufferedWriter`. Distinguish encoding and target type: when writing JSON to an `OutputStream`, the factory can use `JsonEncoding.UTF8`; when writing through a `Writer`, the encoding has already been chosen by the caller-provided writer.

Do not stack multiple buffer layers out of habit. Measure performance and pick a simple setup with clear ownership.

## 10. Flush Does Not Mean Data Is Durable on Disk

Flushing generally means data residing in generator/wrapper buffers is handed down to the underlying layer. It does not necessarily mean data has been durably persisted to physical storage.

For instance, `OutputStream.flush()` is not a physical synchronization API equivalent to `FileDescriptor.sync()` or `FileChannel.force(...)`. If the application requires file data to be synced to storage for durability, it must use the appropriate file/OS-level mechanism.

Likewise, flushing an HTTP response does not guarantee the client has received and processed the data. It only tells output layers to push buffered data toward the connection; network errors or client disconnects can still occur.

Therefore, use accurate terminology: flush pushes buffers; close finalizes resources; durability and delivery are concerns at other layers.

## 11. Writing Partial JSON Over an Open Connection

In a long-running response stream or record-streaming protocol, an application may need to write partial data and flush so the receiver can start processing. For instance, if the system uses NDJSON (each line is an independent JSON document), you can write an object, append a newline, and flush at record boundaries:

```java
try (JsonGenerator generator = factory.createGenerator(output)) {
    generator.writeStartObject();
    generator.writeStringField("event", "started");
    generator.writeEndObject();
    generator.writeRaw('\n');
    generator.flush();

    generator.writeStartObject();
    generator.writeStringField("event", "completed");
    generator.writeEndObject();
    generator.writeRaw('\n');
    generator.flush();
}
```

This is an example of an application-chosen NDJSON protocol. A standard JSON document normally has only one root value; consecutive objects require explicit framing conventions such as newline-delimited JSON or length-prefixing. `flush()` does not create record boundaries and does not make an incomplete JSON document valid.

With NDJSON, each record must be written completely before the newline and flush. If the application needs a single JSON array, keep the array open, write each element according to array syntax, and close the array before finishing the generator.

## 12. Exception Handling During Writing

JSON writing can fail due to I/O errors, prematurely closed streams, client disconnects, or data errors when a serializer converts properties. Try-with-resources ensures `close()` is called even when the block body throws an exception.

Example:

```java
try (JsonGenerator generator = factory.createGenerator(output)) {
    generator.writeStartObject();
    generator.writeStringField("id", order.getId());
    generator.writeNumberField("total", order.getTotal().doubleValue());
    generator.writeEndObject();
} catch (IOException e) {
    // Log the I/O error and handle it in the application's context.
    throw new UncheckedIOException("Failed to write JSON", e);
}
```

In production code, avoid converting `BigDecimal` to `double` if exact decimal precision must be preserved; the example above merely illustrates exception flow. Use `generator.writeNumber(order.getTotal().toPlainString())` or an appropriate numeric write API to preserve the decimal value per contract.

If `close()` also throws an error while another exception is already being propagated, try-with-resources attaches the close error as a suppressed exception. This preserves the original exception from the block body.

## 13. Where to Configure Features?

Features governing the generator lifecycle can usually be set on a specific generator or configured on the factory to apply to generators created from that factory.

Example configuring directly on the generator:

```java
generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);
generator.enable(JsonGenerator.Feature.FLUSH_PASSED_TO_STREAM);
generator.enable(JsonGenerator.Feature.AUTO_CLOSE_JSON_CONTENT);
```

Or configuring the factory before creating generators:

```java
JsonFactory factory = JsonFactory.builder()
        .configure(StreamWriteFeature.AUTO_CLOSE_TARGET, false)
        .build();
```

The builder API with `StreamWriteFeature` is available in newer Jackson versions; on older versions, use `JsonGenerator.Feature` via the corresponding factory/generator APIs. Check your project's dependency version before selecting the configuration style.

Key features:

| Feature | Typical default | Effect |
| --- | --- | --- |
| `AUTO_CLOSE_TARGET` | Enabled | Generator closes the target on close if the generator manages the target |
| `AUTO_CLOSE_JSON_CONTENT` | Enabled | Generator auto-closes open objects/arrays on close |
| `FLUSH_PASSED_TO_STREAM` | Enabled | Forwards `flush()` to the underlying output target |

Do not toggle features merely to work around a lifecycle bug. First determine who owns the target, when the receiver needs data, and whether the generator is allowed to finalize open JSON structures.

## 14. Practical Decision Workflow

When implementing streaming JSON writes, you can decide in this order:

1. **Who created the target?** If your code created the `OutputStream`/`Writer`, it normally owns closing it. If the target was passed from a caller, determine whether the generator is allowed to close it.
2. **Must data appear before completion?** If not, let the generator buffer and close upon finishing. If yes, flush at meaningful application boundaries.
3. **Is there an external buffer?** If so, check `FLUSH_PASSED_TO_STREAM` and clarify which layer needs to be flushed.
4. **Are JSON structures fully closed?** Call `writeEndObject()` and `writeEndArray()` explicitly before closing.
5. **Should the generator auto-close the target?** Set `AUTO_CLOSE_TARGET` according to ownership.
6. **Are resource limits needed?** Avoid flushing too frequently, avoid holding streams open too long, and handle exceptions with try-with-resources.

## 15. Key Takeaways

- `JsonGenerator` uses an internal buffer to batch data before writing to an `OutputStream` or `Writer`.
- `flush()` pushes pending data to the target without terminating the generator or closing the target.
- `FLUSH_PASSED_TO_STREAM` controls whether flush calls are forwarded to the underlying stream/writer.
- `close()` terminates the generator, finalizes remaining data, and handles the target according to resource management policy.
- `AUTO_CLOSE_TARGET` determines whether the generator closes the output target; set it according to stream ownership.
- `AUTO_CLOSE_JSON_CONTENT` lets the generator close open JSON containers on close, though code should still write explicit closing tokens.
- Try-with-resources ensures the generator and target are closed in the right order even when exceptions occur.
- Flushing does not guarantee data is durable on disk or received by the client.
- Flush only at meaningful boundaries; flushing after every field can hurt performance.

When using the Jackson Streaming API, manage three questions separately: which buffer currently holds the data, when data needs to be pushed to the target, and who is responsible for closing the target. A clear ownership convention combined with try-with-resources prevents unflushed data loss, accidental stream closure, and resource leaks.
