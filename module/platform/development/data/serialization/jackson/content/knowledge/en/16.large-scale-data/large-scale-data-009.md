# Early Exit, Cancellation, and Closing Active Resources

When processing large JSON with the Jackson streaming API, an application does not always need to read the entire document. It may stop as soon as a needed record is found, skip an irrelevant branch, cancel work upon user request, or terminate when the data source encounters an error.

Early exit saves CPU and I/O, but the lifecycle of the parser, generator, and underlying streams must be managed properly. A `break` statement only exits a loop; it does not automatically release resources. Conversely, closing a parser too early can leave remaining data unread or unvalidated. When writing JSON, cancelling mid-way can also leave an incomplete output document.

This lesson focuses on three tasks: stopping reading at the right moment, propagating cancellation signals safely, and closing every resource owned by the task.

## 1. Early Exit Differs from Reading the Entire Document

Suppose the JSON source is an array with many records:

```json
[
  {"id": 1, "name": "An"},
  {"id": 2, "name": "Bình"},
  {"id": 3, "name": "Chi"}
]
```

If you only need to find the user with `id = 2`, the application can stop after the second element. There is no need to read the third element or the remaining ones.

There are three common actions:

- **Early exit:** exiting the loop or returning a result immediately once what is sought has been found.
- **Branch skipping (skip):** skipping a specific object/array without processing it while continuing to read the outer document.
- **Cancellation:** an external signal requesting a running task to terminate.

These three actions are not identical. Early exit is usually an algorithmic decision; branch skipping continues parsing; cancellation typically originates from a user, a timeout, or another task.

## 2. Stopping Early Once the Result Is Found

For a large array, you can use `JsonParser` to reach each object and let Databind map just that object into a DTO.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.io.InputStream;
import java.util.Optional;

public Optional<User> findUser(
        ObjectMapper mapper,
        InputStream input,
        long wantedId) throws IOException {

    JsonFactory factory = mapper.getFactory();

    try (JsonParser parser = factory.createParser(input)) {
        if (parser.nextToken() != JsonToken.START_ARRAY) {
            throw new IOException("Expected a JSON array");
        }

        while (parser.nextToken() == JsonToken.START_OBJECT) {
            User user = mapper.readValue(parser, User.class);

            if (user.getId() == wantedId) {
                return Optional.of(user);
            }
        }

        if (parser.currentToken() != JsonToken.END_ARRAY) {
            throw new IOException("Unexpected JSON structure");
        }

        return Optional.empty();
    }
}
```

When `mapper.readValue(parser, User.class)` reads an object, the parser is consumed up to the end of that object. The loop continues by calling `nextToken()` to reach the next element.

If the user is found, `return` exits the method. The try-with-resources block still executes parser closing before the method returns. The parser is closed, and the underlying source is also closed according to the active auto-close configuration.

Note: when returning early, the remaining elements of the array have not been parsed. This is appropriate if the goal is merely finding one record. If the requirement is validating the entire file before accepting a result, you must read to the end of the document or perform a separate validation step.

## 3. break Does Not Automatically Close the Parser

A common mistake is assuming exiting a loop means resources have been released.

```java
JsonParser parser = factory.createParser(input);

while (parser.nextToken() != null) {
    if (shouldStop(parser)) {
        break;
    }
}

// The parser still needs to be closed.
```

`break` only exits the loop. The parser may still hold buffers, file descriptors, connections, or references to the input source.

Use try-with-resources:

```java
try (JsonParser parser = factory.createParser(input)) {
    while (parser.nextToken() != null) {
        if (shouldStop(parser)) {
            break;
        }
    }
}
```

Whether the loop finishes naturally, exits via `break`, `return`, or throws an exception, Java still calls `close()` upon leaving the block.

If not using try-with-resources, place parser closing inside `finally`:

```java
JsonParser parser = factory.createParser(input);

try {
    while (parser.nextToken() != null) {
        if (shouldStop(parser)) {
            break;
        }
    }
} finally {
    parser.close();
}
```

Try-with-resources is usually easier to read and also handles the case where both reading and closing throw exceptions properly.

## 4. Skipping a Branch While Continuing to Read

If a nested field is not needed, there is no need to cancel the entire task. When the parser is at `START_OBJECT` or `START_ARRAY`, use `skipChildren()` to skip the child content and continue.

Example skipping the `debug` field while still reading `payload`:

```java
while (parser.nextToken() == JsonToken.FIELD_NAME) {
    String fieldName = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    if ("debug".equals(fieldName)
            && (valueToken == JsonToken.START_OBJECT
                || valueToken == JsonToken.START_ARRAY)) {
        parser.skipChildren();
        continue;
    }

    if ("payload".equals(fieldName)
            && valueToken == JsonToken.START_OBJECT) {
        Payload payload = mapper.readValue(parser, Payload.class);
        process(payload);
    } else if (valueToken == JsonToken.START_OBJECT
            || valueToken == JsonToken.START_ARRAY) {
        parser.skipChildren();
    }
}
```

`skipChildren()` does not close the parser and does not cancel the source. It simply advances the parser through the entire current object/array to its corresponding closing token. Afterward, reading can proceed to the next field.

If you need to inspect the skipped branch's content to validate a schema or detect invalid data, do not skip it.

## 5. Cooperative Cancellation of a Task

In multithreaded applications, one thread may be reading JSON while another thread receives a stop request from a user or a coordinator system.

A simple approach is using an `AtomicBoolean` as a cancellation flag. The reading thread checks the flag at safe points, typically between tokens or between records.

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

public void processUsers(
        ObjectMapper mapper,
        InputStream input,
        AtomicBoolean cancelled) throws IOException {

    try (JsonParser parser = mapper.getFactory().createParser(input)) {
        if (parser.nextToken() != JsonToken.START_ARRAY) {
            throw new IOException("Expected a JSON array");
        }

        while (parser.nextToken() == JsonToken.START_OBJECT) {
            if (cancelled.get()) {
                throw new CancellationException("JSON processing cancelled");
            }

            User user = mapper.readValue(parser, User.class);
            process(user);

            if (cancelled.get()) {
                throw new CancellationException("JSON processing cancelled");
            }
        }
    }
}
```

An external control thread can request cancellation:

```java
AtomicBoolean cancelled = new AtomicBoolean(false);

// JSON reading task runs on a worker thread.
Future<?> task = executor.submit(
    () -> processUsers(mapper, input, cancelled)
);

// When the user clicks Cancel:
cancelled.set(true);
```

In a real example, pass and manage `InputStream` and its lifecycle properly; do not share one stream across multiple concurrent reading tasks.

This is called cooperative cancellation because the task checks the cancellation signal itself. It only reacts at points where the code has an opportunity to check the flag.

### 5.1. CancellationException and Resource Cleanup

`CancellationException` is an unchecked exception. When it escapes the try-with-resources block, the parser is still closed.

You can catch it separately to distinguish task cancellation from parse errors:

```java
try {
    processUsers(mapper, input, cancelled);
} catch (CancellationException ex) {
    // Record CANCELLED status; do not treat this as a JSON parse failure.
} catch (JsonProcessingException ex) {
    // Handle invalid JSON syntax or mapping errors.
} catch (IOException ex) {
    // Handle I/O errors.
}
```

If a method simply needs to return normally on cancellation, it can return a status result such as `CANCELLED`. What matters is not swallowing every exception and reporting success when data was only partially processed.

### 5.2. Check the Flag Before or After nextToken()?

If `nextToken()` returns quickly from a buffer, checking the flag before or after each token is effective. If `nextToken()` is waiting for data from the network or a slow stream, code cannot check the flag until that call returns.

Therefore, cooperative cancellation alone cannot resolve blocking I/O operations. Timeouts or cancellation mechanisms at the data-source layer are needed.

## 6. Cancelling While the Parser Is Blocked on I/O

Jackson's synchronous parser reads data from a source. If the source is a socket, HTTP response body, or pipe, a read call may block waiting for the next byte.

In that case:

- An `AtomicBoolean` flag is only observed once the reading thread returns to application code.
- `Future.cancel(true)` sends an interrupt to the worker, but does not guarantee every `InputStream` or I/O library stops reading.
- Closing the input source can cause a blocked read to terminate, though exact behavior depends on the stream/client implementation.
- For sockets or HTTP clients, use the client's own request/response cancellation API or close the resource owning the connection.
- Configure a read timeout so tasks do not wait indefinitely when a source stops sending data.

Conceptual socket example:

```java
try (Socket socket = new Socket(host, port)) {
    socket.setSoTimeout(5_000);

    try (JsonParser parser = factory.createParser(socket.getInputStream())) {
        // Read JSON from socket
    }
}
```

Here `SO_TIMEOUT` bounds how long a socket read can wait. In real code, clearly identify who owns the socket and who closes it. If the socket is shared or managed by an HTTP client, do not arbitrarily close it from another worker without following the client's contract.

Never call `parser.close()` concurrently from another thread while one thread is still using the parser. A parser is not safe for concurrent manipulation by multiple threads. Signal cancellation to the I/O source owner or use client-supported cancellation, and let the reading worker close the parser in `finally`/try-with-resources.

## 7. Cancelling with Interrupts and Future.cancel()

An executor can send an interrupt to a worker:

```java
Future<?> future = executor.submit(() -> readLargeJson(input));

future.cancel(true);
```

The `true` argument requests interrupting the task if it is running. However, an interrupt is only a signal. Jackson's streaming parser does not guarantee automatic termination at every point solely because the thread was interrupted.

When processing in batches, you can check interrupt status between records:

```java
while (parser.nextToken() == JsonToken.START_OBJECT) {
    if (Thread.currentThread().isInterrupted()) {
        throw new CancellationException("Worker interrupted");
    }

    User user = mapper.readValue(parser, User.class);
    process(user);
}
```

Use `isInterrupted()` to check without clearing the interrupt status. If code catches `InterruptedException`, restore the interrupt flag via `Thread.currentThread().interrupt()` before returning or propagating the signal to callers.

Never use `Thread.stop()` to cancel parsing. Abruptly stopping a thread can leave locks, object state, and resources in an inconsistent state.

## 8. Closing the Parser and InputStream Ownership

When `parser.close()` is called, Jackson releases internal parser resources. Whether it also closes the underlying input source depends on the `AUTO_CLOSE_SOURCE` setting.

In Jackson 2.x, `StreamReadFeature.AUTO_CLOSE_SOURCE` is enabled by default in standard configurations. Thus, closing the parser usually also closes the `InputStream`/`Reader` it is using.

If the application needs to continue using the stream after the parser finishes, disable auto-close on the factory:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;

JsonFactory factory = JsonFactory.builder()
    .disable(StreamReadFeature.AUTO_CLOSE_SOURCE)
    .build();
```

When auto-close is disabled, the parser still must be closed to free internal buffers and resources; however, the application must close the `InputStream`/`Reader` itself according to ownership.

An easy-to-apply rule:

| Who opened the source? | Who should be responsible for closing it? |
|---|---|
| Current method opened the file/stream | That method closes it with try-with-resources |
| Caller passed a stream and still needs it after parsing | Caller retains ownership; configure parser not to auto-close source |
| HTTP client created the response body | Close the response/body via the HTTP client's API |
| Worker created and owns the socket | Worker closes socket/stream upon completion |
| Stream shared under a dedicated abstraction | Follow that abstraction's ownership contract |

Do not rely on closing the parser to close external resources when ownership is unclear.

## 9. Closing the Generator and Target OutputStream

Generators follow a similar rule. `JsonGenerator.close()` releases write resources; whether the underlying `OutputStream`/`Writer` is closed depends on `AUTO_CLOSE_TARGET`.

In Jackson 2.x, `StreamWriteFeature.AUTO_CLOSE_TARGET` is usually enabled by default. You can disable it if the application wants to keep the `OutputStream` open after the generator closes:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamWriteFeature;

JsonFactory factory = JsonFactory.builder()
    .disable(StreamWriteFeature.AUTO_CLOSE_TARGET)
    .build();
```

Even when disabling auto-close target, still close the generator to flush/release buffers and complete internal cleanup. Afterward, the `OutputStream` owner is responsible for closing the stream.

If both parser and generator must leave source/target open, configure both features on the same factory:

```java
JsonFactory factory = JsonFactory.builder()
    .disable(StreamReadFeature.AUTO_CLOSE_SOURCE)
    .disable(StreamWriteFeature.AUTO_CLOSE_TARGET)
    .build();
```

Configure the factory before creating parsers/generators and do not change ownership policy arbitrarily between tasks.

## 10. Closing a Generator Mid-Way Can Produce Business-Incomplete JSON

A generator may be mid-way through writing an object or array when a task is cancelled.

Jackson has the `AUTO_CLOSE_JSON_CONTENT` feature, typically enabled by default. When closing the generator, Jackson attempts to close any open objects/arrays so the output is syntactically valid JSON.

For example, suppose the application has written:

```json
{
  "users": [
    {"id": 1},
    {"id": 2}
```

If the generator is closed while the array and object are still open, the auto-close feature can write the closing brackets. The result might be parseable JSON, yet the list contains only partial data.

This introduces a risk: the consumer could mistake a mid-cancellation document for a complete document. Never treat a generator auto-closing containers as proof that a task succeeded.

If incomplete output must be cancelled and discarded:

- Write to a temporary file or separate buffer.
- Publish/rename the file only when the entire document has been written successfully.
- If the task is cancelled or fails, delete the temporary file.
- For HTTP responses where bytes have already been sent to the client, sent bytes cannot be recalled; use a protocol with explicit framing or completion status if needed.

You can disable `AUTO_CLOSE_JSON_CONTENT` so the generator does not auto-close containers, but that does not replace an output commit/rollback strategy. An unfinished document must still be treated as a failure.

## 11. Writing Files Atomically to Avoid Exposing Partial Output

For large JSON files, write to a temporary file in the same directory, close the generator successfully, and only then move the temporary file to the target file.

```java
Path target = Path.of("users.json");
Path temp = target.resolveSibling("users.json.tmp");

boolean completed = false;

try {
    try (OutputStream output = Files.newOutputStream(temp);
         JsonGenerator generator = factory.createGenerator(output)) {

        generator.writeStartArray();

        for (User user : users) {
            if (cancelled.get()) {
                throw new CancellationException("Export cancelled");
            }

            mapper.writeValue(generator, user);
        }

        generator.writeEndArray();
    }

    Files.move(
        temp,
        target,
        StandardCopyOption.REPLACE_EXISTING,
        StandardCopyOption.ATOMIC_MOVE
    );

    completed = true;
} finally {
    if (!completed) {
        Files.deleteIfExists(temp);
    }
}
```

This example demonstrates the commit-after-completion pattern:

1. All data is written to the temporary file.
2. If cancelled or an error occurs, the temporary file is deleted.
3. Only when the generator closes successfully is the temporary file moved to the target file.

`ATOMIC_MOVE` depends on the filesystem; if unsupported, the move operation may fail. The application must decide whether to fall back to a normal move or fail. Placing the temporary file on the same filesystem as the target increases the likelihood that atomic move succeeds.

If data is written to a remote stream or HTTP response, there is no rename operation to roll back. In that case, design a protocol with completion markers, checksums, lengths, or separate commits.

## 12. Stopping Early When Using MappingIterator

When reading a sequence of objects of the same type, Jackson Databind provides `MappingIterator`. This iterator lets you process each object and stop once enough results are obtained.

```java
import com.fasterxml.jackson.databind.MappingIterator;

try (MappingIterator<User> users =
         mapper.readerFor(User.class).readValues(inputStream)) {

    while (users.hasNextValue()) {
        User user = users.nextValue();

        if (matches(user)) {
            processMatch(user);
            break;
        }
    }
}
```

Upon leaving the try block, `MappingIterator` is closed. If the iterator owns the parser/source created from the `InputStream`, closing it closes the parser and source according to Jackson's ownership policy.

If the iterator was created from a caller-supplied parser, consult the API documentation and clearly establish who owns the parser; when strict control is required, manage the parser with try-with-resources in the caller layer.

`MappingIterator` suits sequences of values of the same type. For a JSON array nested inside a complex envelope, or when skipping and processing other fields is needed, using the parser directly provides clearer control.

## 13. Distinguishing Early Exit, Cancellation, and Failure

Applications should distinguish these outcomes:

| Outcome | Meaning | Typical handling |
|---|---|---|
| COMPLETED | All required data read/processed | Commit results |
| STOPPED_EARLY | Obtained enough results and intentionally stopped | Close parser; note incomplete read if relevant |
| CANCELLED | External cancellation signal received | Close resources; do not publish partial results |
| FAILED | Parse, mapping, or I/O failure | Close resources; report error and preserve cause |

Do not conflate `STOPPED_EARLY` and `CANCELLED` if callers need to know why work ended. For example, finding a record is a valid result; a user clicking Cancel may represent an unfinished task.

If the system needs to validate the entire JSON, only `COMPLETED` after reading to the end and checking the trailing content proves the whole document was parsed.

## 14. Common Mistakes

**Using break without closing the parser.** Exiting the loop does not release buffers, streams, or connections. Use try-with-resources.

**Assuming Future.cancel(true) always stops I/O.** Interrupts do not guarantee every stream responds. Use timeouts and HTTP client/socket cancellation APIs.

**Closing a parser from another thread while it is in use.** Parsers are not designed for concurrent multi-threaded access. Signal cancellation and let the worker owning the parser clean up, or cancel the I/O source via its API.

**Calling skipChildren() to cancel the whole task.** `skipChildren` only skips one branch and continues parsing.

**Closing a generator and treating the output as complete.** The generator may auto-close containers while business data is still incomplete. Commit output only when the task completes.

**Disabling AUTO_CLOSE_SOURCE and forgetting to close the stream.** The parser no longer closes the source on the application's behalf; the owner must close the `InputStream`/`Reader`.

**Disabling AUTO_CLOSE_TARGET and forgetting to close the output.** The generator frees its buffers, while the target stream remains the application's responsibility.

**Swallowing CancellationException or IOException.** Callers may mistake a cancelled or failed task for success. Represent completion states explicitly.

**Sharing one parser across multiple threads.** Parsers are stateful and not thread-safe. Each reading task should own its own parser.

## 15. Operational Checklist for Streaming Tasks

Before deploying a large JSON read/write pipeline to production, determine:

- Who creates and owns the `InputStream`/`Reader`?
- Who creates and owns the `OutputStream`/`Writer`?
- Are parsers and generators closed using try-with-resources?
- On early exit, does unread data need validation?
- Can the task block on I/O, and where are timeouts configured?
- Is cancellation checked between records/tokens?
- Does the HTTP client or socket have its own cancellation API?
- If cancelled mid-write, how is partial output discarded or marked?
- Does the task conclude with `COMPLETED`, `STOPPED_EARLY`, `CANCELLED`, or `FAILED`?
- Are appropriate size limits, JSON depth limits, and processing timeouts enforced?

## 16. Key Takeaways

- `break` and `return` stop control flow, but only try-with-resources or `finally` guarantees closing the parser.
- `skipChildren()` skips one object/array and continues reading; it does not cancel the whole task.
- Use a cancellation flag or interrupt for cooperative stopping; check between tokens or records.
- If `nextToken()` is blocked, cancellation flags cannot be checked until I/O returns; use timeouts or source cancellation APIs.
- Do not operate on the same parser concurrently from multiple threads.
- `AUTO_CLOSE_SOURCE` and `AUTO_CLOSE_TARGET` govern whether the parser/generator closes the underlying source/target.
- Closing a generator can auto-close containers under `AUTO_CLOSE_JSON_CONTENT`; JSON may be syntactically valid yet contain only partial data.
- Write output to a temporary file and commit only after completion; delete the temporary file upon cancellation or failure.
- Distinguish valid early exit, external cancellation, and parse/I/O failures so callers do not misinterpret the status.
