# Handling Errors After Partial Output Has Been Written

When writing JSON using the Jackson Streaming API or `ObjectMapper`, export operations do not always succeed cleanly from start to finish. A serializer can fail after some fields have already been written; an `OutputStream` can throw an `IOException` mid-write; an HTTP connection can drop; or an error can surface only when the generator flushes or closes.

The crucial point is that **once some bytes have left the buffer and been written to the target, the application cannot roll them back by default**. When writing a single JSON document, the remaining output may not form complete JSON. How to handle this depends on the target type:

- For files, write to a temporary file and replace the target file only after completion.
- For HTTP responses, check whether the response has already committed; once part of the body has been sent, you usually cannot change the status code or replace the body with a different error JSON.
- For event or log streams, use framing such as NDJSON so each complete record can be processed independently.
- For all targets, define resource ownership clearly, handle errors across `write`, `flush`, and `close`, and design retries to avoid producing duplicate data.

## 1. A JSON Write Can Fail at Multiple Points

Jackson typically converts Java objects into JSON tokens through serializers and `JsonGenerator`. The generator writes tokens into an internal buffer, then pushes bytes or characters down to an `OutputStream`/`Writer`. The target itself may have its own buffer or be a framework-managed network connection.

```mermaid
flowchart TD
    A[Java Object] --> B[Serializer]
    B --> C[JsonGenerator buffer]
    C --> D[OutputStream or Writer]
    D --> E["Target: file, socket, HTTP response"]
    B --> F{Mapping or serializer error?}
    C --> G{Error during flush/close?}
    D --> H{I/O or connection error?}
```

Common failure points:

1. **Before writing:** data validation or serializer initialization fails before any bytes are emitted.
2. **During serialization:** a custom serializer throws an exception while processing a property; earlier fields may already have been written.
3. **During target write:** `OutputStream.write()` or `Writer.write()` throws `IOException`, possibly after some data has already been accepted.
4. **During flush:** the generator buffer or an underlying buffer fails to push remaining data.
5. **During close:** the generator finalizes the JSON structure and flushes remaining data; I/O errors can still occur at this final step.

Because of buffering, the error does not necessarily surface at the exact call that wrote the problematic field. A `writeStringField()` call may write only to a buffer; a network or disk error may surface only on the subsequent flush.

## 2. Why You Cannot Assume Output Was Rolled Back

Suppose a serializer writes an object:

```json
{
  "id": 42,
  "name": "An",
  "details": {
    "address": "..."
  }
}
```

After writing `id` and `name`, the serializer for `details` throws an error. Depending on buffering and target behavior, part or all of the JSON prefix may already have been sent. Jackson has no general mechanism to recall bytes already written to a socket or file.

Even if the generator still holds some tokens in an internal buffer, the application should not rely on being able to recover the exact pre-error state. A serializer or I/O error can leave the document structure incomplete, and the target may already have received partial content.

For instance, a file may end at:

```text
{"id":42,"name":"An","details":{
```

This is a prefix of a JSON object, not a complete JSON document. If the application subsequently writes another error object to the same stream, the result is typically corrupted content or two concatenated documents violating the protocol.

**Rule of practice:** when writing a document fails after emitting data has begun, treat that document as incomplete. Stop writing the current document, release resources, and apply a recovery strategy suited to the target type.

## 3. Distinguishing Mapping Errors from I/O Errors

Errors during JSON writing often surface under the `IOException` hierarchy, yet their root causes differ.

| Error category | Examples | Handling approach |
|---|---|---|
| Data/mapping error | Custom serializer cannot handle a type or value | Fix data, serializer, or JSON contract; do not retry verbatim infinitely. |
| I/O error | Disk full, permission denied, closed socket | Inspect target and infrastructure; determine whether retry is safe. |
| Flush/close error | Buffer cannot write the final segment | Treat the export as failed; do not mark the file/record complete. |
| Client disconnect | HTTP response or socket closed mid-body | Stop writing, release resources; do not attempt sending another response on that connection. |
| File replacement error | Atomic move unsupported or target file locked | Preserve the old file if possible, clean up temp file, and report the error. |

Jackson mapping exceptions and I/O exceptions can both be surfaced through `IOException` APIs. Catch exceptions at appropriate boundaries, preserve the root cause, and avoid swallowing errors to return a false success.

## 4. Managing the Generator When Errors Occur

`JsonGenerator` is a stateful resource. Once part of an object or array has been written, do not continue reusing the generator after an unrecoverable error. Close the generator in `try-with-resources` to release buffers and handle the target according to your ownership policy.

```java
try (JsonGenerator generator = mapper.getFactory().createGenerator(output)) {
    mapper.writeValue(generator, value);
}
```

If serialization fails, try-with-resources still calls `close()`. However, closing cannot fix a half-written document. The `AUTO_CLOSE_JSON_CONTENT` feature may automatically write closing tokens for open objects/arrays on close, but that does not restore missing fields or ensure business completeness. If an error occurred mid-write, never treat a successful close as proof that the document is valid.

### 4.1. Who owns the target?

By default, `JsonGenerator` may close the target when the generator closes via `AUTO_CLOSE_TARGET`. If the stream is managed by a caller or framework, disable this feature:

```java
JsonGenerator generator = mapper.getFactory().createGenerator(output);
generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);

try (generator) {
    mapper.writeValue(generator, value);
}
// The caller remains responsible for closing output.
```

Pick one place responsible for closing `OutputStream`/`Writer`. If the generator does not own the target, disable `AUTO_CLOSE_TARGET` and let the caller close the stream. If the generator and target are created in the same scope and ownership is delegated, the default can be kept.

### 4.2. Errors during close

`close()` can flush remaining buffers and therefore can also throw `IOException`. With try-with-resources, if the `try` body already threw an exception and `close()` fails too, the close error is normally attached to the original exception as a *suppressed exception*.

When logging errors, record both the primary exception and any suppressed exceptions so you do not lose information indicating cleanup failed as well. Never catch and ignore errors solely because they occurred while closing resources.

## 5. Writing Files Safely with a Temporary File and Post-Completion Replacement

For JSON files where the previous version must be preserved until the new version is written completely, do not overwrite the target file directly. If serialization fails mid-way, the old file may already be truncated or contain half-written JSON.

A common pattern is:

1. Create a temporary file in the same directory as the target file.
2. Write the entire JSON to the temporary file.
3. Close the generator and stream successfully.
4. Replace the target file with the temporary file via `Files.move()` with `ATOMIC_MOVE` if supported by the filesystem.
5. If any step fails before replacement, delete the temporary file and leave the existing target file untouched.

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

public final class SafeJsonFileWriter {
    private SafeJsonFileWriter() {
    }

    public static void writeAtomically(
            ObjectMapper mapper,
            Path target,
            Object value
    ) throws IOException {
        Path absoluteTarget = target.toAbsolutePath();
        Path directory = absoluteTarget.getParent();
        if (directory == null || !Files.isDirectory(directory)) {
            throw new IOException("Target directory does not exist");
        }

        Path temporary = Files.createTempFile(
                directory,
                "json-write-",
                ".tmp"
        );
        boolean moved = false;

        try {
            try (OutputStream output = Files.newOutputStream(
                    temporary,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING
            ); JsonGenerator generator = mapper.getFactory().createGenerator(output)) {
                // OutputStream is managed by the method; generator only manages the JSON buffer.
                generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);
                mapper.writeValue(generator, value);
            }

            try {
                Files.move(
                        temporary,
                        absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING
                );
                moved = true;
            } catch (AtomicMoveNotSupportedException ex) {
                throw new IOException(
                        "File system does not support atomic replacement",
                        ex
                );
            }
        } finally {
            if (!moved) {
                Files.deleteIfExists(temporary);
            }
        }
    }
}
```

In this example, the generator is closed before the output stream because try-with-resources closes resources in reverse declaration order. `AUTO_CLOSE_TARGET` is disabled so the generator does not close the stream managed by the method. Only after both the generator and stream close successfully does the program replace the target file.

`ATOMIC_MOVE` depends on the filesystem and file location. Placing the temporary file in the same directory increases the likelihood that atomic replacement is supported. Per the Java NIO contract, when `ATOMIC_MOVE` is requested, other move options may be ignored; if the target file already exists, the provider determines whether replacement succeeds or fails. Therefore, test behavior on the actual deployment filesystem. If the filesystem does not support atomic move, this example explicitly throws an error rather than silently falling back to a regular move. If the application permits fallback, document clearly that atomicity is no longer guaranteed.

### 5.1. Atomic move vs. durability

Atomic replacement ensures readers observe either the old complete file or the new complete file, rather than a partially written file. However, an atomic move does not automatically guarantee bytes have been durably synced to storage across power loss.

If high durability is required, design additional file content synchronization—such as calling `FileChannel.force(true)` after writing and before replacing, and considering directory metadata syncing where supported by the platform. Final guarantees still depend on the operating system, filesystem, and storage hardware.

## 6. Why Avoid Writing JSON Directly to the Target File?

Suppose `data.json` holds a valid dataset. If you open the file with `TRUNCATE_EXISTING`, the old contents are wiped as soon as it opens. If the serializer then throws an exception, the application can leave behind an empty file or partial JSON.

```java
try (OutputStream output = Files.newOutputStream(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
)) {
    mapper.writeValue(output, value);
}
```

This snippet fits cases where preserving the old copy is unnecessary and a corrupted file on write failure is acceptable. For important stored data or configuration, write to a temporary file and replace it. If the target file can be updated by multiple processes, add locking or version control to prevent concurrent writes from overwriting each other's results.

## 7. Handling Errors When Writing HTTP Responses

An HTTP response has a different lifecycle from a file. The server can set status/headers and write body bytes into the servlet container's buffer. Before the response is committed, the container may still allow resetting the buffer or changing the response. Once headers/body bytes have been sent to the client, the response is committed and the server cannot alter the status code or replace already-sent body content.

A JSON write flow may unfold as follows:

```mermaid
flowchart TD
    A[Controller starts writing JSON] --> B[Container holds response in buffer]
    B --> C{Response committed?}
    C -->|No| D[Error occurs]
    D --> E[Can reset buffer and return error if framework allows]
    C -->|Yes| F[Error occurs after partial body]
    F --> G[Cannot change status or sent body]
    G --> H[Stop writing and close connection/stream]
```

### 7.1. Before the response commits

If no bytes have been committed yet, the framework can handle the exception and produce a different error response. In the Servlet API, `HttpServletResponse.isCommitted()` indicates whether the response has committed. `resetBuffer()` clears the buffered body while keeping status/headers; `reset()` clears buffer, status, and headers per the Servlet contract.

Resetting must occur before commit and respect the framework's response ownership. In Spring MVC, let the exception handler or framework error-handling mechanism manage the response; avoid resetting the response across multiple layers.

### 7.2. After the response commits

If part of the JSON has already been sent to the client, you cannot change the status to `500` and send a new error JSON on the same response. Appending:

```json
{"error":"serialization failed"}
```

to the end of the earlier JSON prefix typically yields an invalid body. Stop writing, release resources, and let the client detect the truncated response through a read/parse error or closed connection.

For streaming responses, determine whether the protocol allows independent partial chunks. If it is just a single JSON array/document, the client normally cannot consider the document complete until receiving the final closing token.

### 7.3. Do not close container-owned streams manually

The HTTP response output stream is normally managed by the servlet container. Controllers or serializers should not close that stream arbitrarily. Let the framework coordinate the response lifecycle; if creating a `JsonGenerator` directly, configure `AUTO_CLOSE_TARGET` appropriately or use framework abstractions that already manage the stream.

`flush()` can cause the container to commit the response earlier. Therefore, flush mid-way only when a streaming protocol truly needs the client to receive data immediately. Frequent flushing reduces the ability to replace the response before commit and can increase transmission overhead.

## 8. Designing Protocols So Partial Output Remains Meaningful

When an application must transmit many consecutive records, a single JSON document may not be the right framing. NDJSON (Newline Delimited JSON) is one option: each line is an independent JSON document.

Example:

```text
{"sequence":1,"event":"STARTED"}
{"sequence":2,"event":"PROGRESS","percent":40}
{"sequence":3,"event":"COMPLETED"}
```

If an error occurs while writing the third line, the first two lines remain complete JSON records. The consumer can process complete lines and discard the truncated last line. This does not automatically solve retries or duplicates, yet record boundaries are far clearer than a large unclosed JSON array.

### 8.1. Writing record by record and batch flushing

```java
public static void writeEvents(
        ObjectMapper mapper,
        OutputStream output,
        Iterable<Event> events
) throws IOException {
    for (Event event : events) {
        byte[] line = mapper.writeValueAsBytes(event);
        output.write(line);
        output.write('\n');
    }
    output.flush();
}
```

Here each event is serialized into a byte array before writing, so serialization errors for that event occur before starting to write the line. Still, `output.write(line)` or writing the newline can fail mid-way, truncating the current line. The consumer must handle an incomplete trailing line.

For large record counts, flush in batches or whenever the consumer needs data. Flushing after every record lowers latency but increases I/O operations; batch flushing usually improves throughput. This trade-off depends on latency requirements and protocol buffering capabilities.

### 8.2. Adding sequence IDs and idempotency keys

During streaming, the server might send a record without receiving acknowledgment from the client. If the server retries, the client may receive duplicate records. Consider:

- Giving each record a unique `eventId`.
- Maintaining an incrementing `sequence` number per stream.
- Having the client persist a checkpoint of the last successfully processed record.
- Ensuring the client processes records idempotently using `eventId` or a business key.
- Having the server mark completion only after protocol acknowledgment conditions are met.

You cannot infer that the client has processed data just because the server's `flush()` succeeded. Flushing only pushes data through server/target buffers per the API contract; business confirmation requires its own protocol.

## 9. Serializing into Memory Before Sending When Payload Size Is Bounded

For small or medium payloads with a well-bounded size, you can serialize completely into a `byte[]` before writing to the target:

```java
byte[] jsonBytes = mapper.writeValueAsBytes(value);

try (OutputStream output = Files.newOutputStream(target)) {
    output.write(jsonBytes);
}
```

The advantage is that mapping/serializer errors surface before opening or writing to the target. Once the byte array is built successfully, the application has a complete JSON document in memory.

However, writing `byte[]` to the target can still fail partially due to an I/O error. This approach also consumes memory proportional to the JSON size, which can cause heap pressure or latency spikes for large payloads. For files that need the previous copy protected, still combine this with a temporary file and atomic move. For HTTP, pre-building the byte array reduces the chance of serializer failure after response commit, though it cannot prevent network drops mid-body.

## 10. Do Not Continue Using the Generator After an Error as If Nothing Happened

When a serializer or target throws an exception, the generator may be in the middle of an object/array. Catching the error and continuing to write another field is usually unsafe:

```java
try {
    generator.writeObjectField("payload", value);
} catch (IOException ex) {
    // Do not assume the generator is still in a continuable state.
    generator.writeStringField("status", "ERROR");
}
```

If `payload` was partially written, the `status` field can be written into the middle of an incomplete structure. If the target failed, subsequent writes may continue failing or produce unparseable output.

A safer pattern is letting the exception escape the document-writing scope, closing the generator, and handling the error at the layer owning the target:

```java
try (JsonGenerator generator = mapper.getFactory().createGenerator(output)) {
    mapper.writeValue(generator, value);
} catch (IOException ex) {
    // Mark the write as failed and handle the target according to resource type.
    throw ex;
}
```

If an error message must be written, write it to a new target/response or using a pre-designed independent framing format. Never splice a JSON error object into the middle of an already-started document.

## 11. Retries Must Account for Error Type and Idempotency

Not every write error should be retried immediately.

| Scenario | Should retry? | Conditions |
|---|---|---|
| Serializer does not support type or invalid data | Do not retry verbatim | Fix data or serializer first. |
| Temporary file write failed due to disk/permissions | Only after fixing root cause | Delete partial temp file; keep old target file. |
| HTTP connection dropped mid-body | Can resend request on a new connection | Endpoint and operation must be safe to repeat or use an idempotency key. |
| Consumer did not acknowledge processed record | Can replay from checkpoint | Consumer must recognize duplicate records. |
| Error occurred only on close/flush | Treat write as failed | Do not mark data complete just because most of the body was written. |

For HTTP POST requests creating transactions, retries can create duplicate records if the server already processed the business logic before the response dropped mid-way. Use an idempotency key or status-lookup mechanism before retrying. For file downloads, the client can re-download the whole file if supported by the server; for large uploads, use a resumable protocol with explicit offsets or chunk IDs.

## 12. Logging and Observing Partial Failures

When a write fails, logs should provide enough context for investigation without exposing sensitive content.

Useful information may include:

- Target type: file, HTTP response, socket, message stream.
- Request, event, or batch identifier.
- Operation name and data type being serialized.
- Failure stage: serialize, write, flush, close, or move.
- Exception class and root cause (`cause`).
- Number of completed records when using record framing.
- Whether the response was already committed, if applicable.
- Temporary file path or storage transaction ID, if needed for tracking cleanup.

Do not log the entire JSON body by default. Payloads can contain passwords, tokens, personal data, or sensitive business information. If diagnostics are needed, log sanitized metadata or a correlation ID/checksum.

## 13. Design Checklist by Target Type

| Target | Risk mitigation | Action on write failure |
|---|---|---|
| Config/data file needing old copy preserved | Write temp file in same directory, close cleanly, atomic move | Delete temp file; keep old target file; report error. |
| Temp file or reproducible data | Can write directly if partial loss is acceptable | Delete or mark file as incomplete. |
| Standard HTTP JSON response | Validate first, avoid early flush, let framework manage response | Before commit: framework returns error; after commit: stop body and close stream. |
| HTTP streaming | Use explicit framing like NDJSON/SSE and record IDs | Terminate stream; client discards incomplete trailing record and resumes from checkpoint. |
| Message broker/socket | Use message boundaries, sequences, and acknowledgements | Retry per delivery policy; consumer handles idempotently. |
| Writing to transactional datastore | Serialize and write within appropriate transaction boundaries | Roll back transaction if supported; do not report success before commit. |

## 14. Choosing a Strategy by Requirement

- **Must preserve the existing file:** serialize to a temporary file, close successfully, and replace via atomic move. Do not overwrite active files directly.
- **Need a standard HTTP JSON response:** validate data before starting writes, limit early flushing, and let the framework manage the response lifecycle.
- **Error occurs after HTTP response has committed:** do not attempt to alter status/body; stop writing, release resources, and let the client detect the truncated body.
- **Need to stream multiple independent records:** use NDJSON or equivalent framing, add event IDs/sequences, and define resume rules.
- **Small payload, complex serializer:** consider serializing into a byte array before writing to the target to catch mapping errors early; still handle partial I/O failure.
- **Need retries:** distinguish data errors from infrastructure errors and ensure operations are idempotent or protected by an idempotency key.
- **Need data durability:** distinguish flush, close, atomic replacement, and storage sync mechanisms such as `FileChannel.force()`; they solve problems at different layers.

Once Jackson has written partial output, there is no universal rollback operation across every `OutputStream`, file, or HTTP response. Treat the current document as incomplete if serialize/flush/close fails, close the generator according to ownership, and recover based on target characteristics. Files should be protected with temporary writes and post-completion replacement; committed HTTP responses cannot change their content; multi-record streams need dedicated framing and acknowledgement mechanisms. Designing write boundaries, cleanup, and retries upfront keeps applications from mistaking a half-finished write for successfully saved or delivered data.
