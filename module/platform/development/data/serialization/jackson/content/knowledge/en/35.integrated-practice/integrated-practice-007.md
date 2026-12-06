# Streaming JSON Output and Handling Mid-Stream Failures

When serializing a small object, calling `ObjectMapper.writeValueAsString()` and returning a string is very convenient. However, for large batches, file exports, or multi-record responses, building all JSON in a single `String` or byte array can dramatically increase memory usage and latency. Writing directly via `OutputStream` or `JsonGenerator` lets data flow incrementally, reducing the need to hold the entire output in the heap.

Streaming output also introduces an operational problem: if the serializer, data source, or output stream fails mid-way, the destination may have already received partial JSON. Partial JSON is not necessarily a valid document; even if the generator auto-closes brackets upon close, the content may still be missing records. Therefore, the application must clearly define **when a document is considered complete**, **who owns the stream**, and **how to publish output only after writing succeeds**.

This article explains how to stream a JSON document or large array using Jackson, manage `JsonGenerator` and `SequenceWriter`, distinguish a JSON array from a sequence of root values, handle incomplete output failures, perform atomic file publishing, and choose suitable protocols for HTTP or NDJSON.

## 1. What Problem Does Streaming Output Solve?

The naive approach:

~~~java
String json = mapper.writeValueAsString(orders);
Files.writeString(path, json, StandardCharsets.UTF_8);
~~~

This typically creates at least one complete JSON representation in memory. If data is large, the heap may simultaneously hold:

- Source object graph.
- JSON `String`.
- Encoding byte buffers.
- Library or HTTP client buffers.
- Temporary copies created by frameworks.

Writing directly to a stream:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    mapper.writeValue(output, orders);
}
~~~

Jackson can serialize directly to an output stream, avoiding allocating a `String` containing all JSON. However, this example still assumes `orders` already exists completely in memory. Streaming output does not automatically make the source object graph streaming.

If the data source is also read incrementally, an iterator/cursor can be paired with a writer so the entire batch never needs to be collected into a `List`.

### 1.1. Three Types of Memory to Distinguish

| Component | Does Streaming Output Reduce It? |
|---|---|
| `String`/byte array holding full JSON | Yes, when writing directly to stream |
| Fully loaded source object graph | No, requires an iterator/cursor data source |
| Generator and output stream buffers | Still present, but typically bounded in size |

Streaming primarily reduces intermediate output memory. If the application calls repository `.findAll()` and passes the `List` to Jackson, source data can still occupy most of the heap.

### 1.2. When Should You Use Streaming?

Suitable for:

- Exporting hundreds of thousands or millions of records.
- Writing large JSON batches to files.
- Streaming large responses to clients.
- Processing data sequentially from database cursors or message sources.
- Producing NDJSON so consumers can process records independently.
- Pipelines that must avoid holding full outputs in RAM.

For small payloads, `writeValueAsString()` is usually more readable and efficient enough. Switch to streaming when size, memory pressure, or latency demonstrates tangible benefits.

## 2. JSON Writing Flow in Jackson

Jackson can write through `JsonGenerator`, an abstraction emitting JSON tokens to a target. Databind uses serializers to turn Java objects into those tokens.

~~~text
Java object / record iterator
          |
          v
   ObjectWriter / Serializer
          |
          v
      JsonGenerator
          |
          v
  OutputStream / Writer / File
          |
          v
       Destination
~~~

Components have distinct responsibilities:

- `ObjectMapper`: configuration, serializer lookup, and databinding coordination.
- `ObjectWriter`: immutable configuration for a single write operation or root type.
- `SequenceWriter`: writes multiple root values in a sequence, or wraps them in a JSON array.
- `JsonGenerator`: writes low-level tokens such as start object, field name, string, number, start/end array.
- `OutputStream`/`Writer`: receives bytes or characters.

### 2.1. Writing One Object Directly to `OutputStream`

~~~java
ObjectWriter writer = mapper.writerFor(Order.class);

try (OutputStream output = Files.newOutputStream(path)) {
    writer.writeValue(output, order);
}
~~~

This avoids creating an intermediate JSON `String`. `writeValue(OutputStream, value)` manages the internally created generator; consult your Jackson version's documentation regarding closing the target stream. By default, the generator may close the target when the generator closes.

If the stream is owned by the caller and must remain open after Jackson finishes writing, configure ownership explicitly or create the generator from the external stream and disable `AUTO_CLOSE_TARGET` on that generator.

### 2.2. Writing Bytes Instead of `String`

~~~java
byte[] json = mapper.writeValueAsBytes(order);
~~~

This still materializes the full output into a byte array. It is useful when signing payloads, calling APIs expecting byte arrays, or computing hashes, but it is not streaming for large documents.

## 3. Writing a Large JSON Array with `SequenceWriter`

When creating a JSON document whose root is an array, `ObjectWriter.writeValuesAsArray(...)` provides a `SequenceWriter` to write element by element. The writer manages array brackets and writing each root value.

~~~java
ObjectWriter orderWriter = mapper.writerFor(Order.class);

try (SequenceWriter sequence =
        orderWriter.writeValuesAsArray(outputStream)) {
    for (Order order : orderSource) {
        sequence.write(order);
    }
}
~~~

Output shape:

~~~json
[
  {"id":"O-1","amount":10},
  {"id":"O-2","amount":20},
  {"id":"O-3","amount":30}
]
~~~

Each call to `sequence.write(order)` serializes one element. The application does not need to build a `List` holding the entire JSON output.

### 3.1. Why Use `writeValuesAsArray`?

`writeValues(...)` and `writeValuesAsArray(...)` have different contracts:

| API | Root Output Shape | Purpose |
|---|---|---|
| `writeValues(...)` | Consecutive root values separated by root value separator | Protocols accepting multiple consecutive JSON values |
| `writeValuesAsArray(...)` | A single JSON array containing elements | Standard single JSON document with array root |

An unwrapped sequence can look like:

~~~text
{"id":"O-1"} {"id":"O-2"} {"id":"O-3"}
~~~

This is not a single JSON document under normal contracts. A JSON parser expecting one root value will reject this data. If consumers require a single JSON document, use `writeValuesAsArray` or write array tokens via generator.

### 3.2. Writing from an Iterator or Cursor

If the data source supports iteration:

~~~java
try (SequenceWriter sequence =
        mapper.writerFor(Order.class)
                .writeValuesAsArray(outputStream)) {

    while (orderIterator.hasNext()) {
        sequence.write(orderIterator.next());
    }
}
~~~

If the iterator holds a database cursor or another resource, that resource must also be closed in its proper lifecycle. `SequenceWriter` only manages the output side; it does not close the source iterator unless application code does so.

### 3.3. `SequenceWriter` Must Close Successfully

When closing `SequenceWriter`, Jackson finalizes the array and closes the generator according to the writer's lifecycle. Therefore, `close()` is part of serialization, not merely cleanup.

Failures can occur during:

- Writing an element.
- Writing the closing array bracket.
- Flushing buffers.
- Closing the generator.
- Closing the output stream.

Never mark a file or response as complete before the sequence writer closes without exception.

## 4. Writing Tokens Directly with `JsonGenerator`

When token-level control over JSON structure is required, use `JsonGenerator`:

~~~java
try (JsonGenerator generator =
        mapper.getFactory().createGenerator(outputStream)) {

    generator.writeStartObject();
    generator.writeStringField("type", "export");
    generator.writeNumberField("count", 2);

    generator.writeArrayFieldStart("items");

    generator.writeStartObject();
    generator.writeStringField("id", "O-1");
    generator.writeNumberField("amount", 10);
    generator.writeEndObject();

    generator.writeStartObject();
    generator.writeStringField("id", "O-2");
    generator.writeNumberField("amount", 20);
    generator.writeEndObject();

    generator.writeEndArray();
    generator.writeEndObject();
}
~~~

The generator offers exact control over token ordering and avoids building a large DTO just to emit a simple export layout.

### 4.1. Start/End Pairs Must Balance

Common commands:

| Open | Close |
|---|---|
| `writeStartObject()` | `writeEndObject()` |
| `writeStartArray()` | `writeEndArray()` |
| `writeObjectFieldStart(name)` | `writeEndObject()` |
| `writeArrayFieldStart(name)` | `writeEndArray()` |

The generator tracks token structure and throws exceptions if fields/values are written in invalid positions. For nested structures, organize code into small methods responsible for closing whatever structures they open.

### 4.2. Never Concatenate JSON Strings Manually

Do not write:

~~~java
output.write(("{\"id\":\"" + id + "\"}").getBytes(UTF_8));
~~~

String concatenation easily breaks escaping when data contains quotes, backslashes, newlines, or control characters. It also introduces JSON injection risks if values are not properly escaped.

Use `JsonGenerator` for low-level tokens or Databind serializers for objects. Both understand JSON escaping rules.

### 4.3. Combining Generators and Databinding Properly

When writing multiple objects in an array, prefer `SequenceWriter` because it manages sequence state and generator lifecycle. Do not repeatedly call root-value write APIs that close the generator on the same generator without checking that API's contract.

A safe pattern is letting `SequenceWriter` orchestrate root objects; use `JsonGenerator` directly when the application emits tokens itself and manages structure.

## 5. When Is JSON Truly Complete?

A JSON document can be considered complete when:

1. All expected records have been written.
2. Objects/arrays have been structurally closed.
3. The generator/`SequenceWriter` completes without throwing errors.
4. Buffers are flushed per contract.
5. Output resources close cleanly if closing commits the data.
6. The storage or transport layer confirms write success.

For example, an array requires a closing bracket:

~~~json
[
  {"id":"O-1"},
  {"id":"O-2"}
]
~~~

If output stops at:

~~~json
[
  {"id":"O-1"},
  {"id":"O-2"}
~~~

the document is truncated and normal parsers will report a syntax error.

### 5.1. Having Bytes Does Not Mean Having a Complete Document

A file larger than zero bytes does not prove validity. A response that has already sent many kilobytes does not prove the root array closed.

Maintain explicit processing states:

- `WRITING`: output is being generated.
- `COMPLETED`: all data and finalization steps succeeded.
- `FAILED`: an error occurred prior to publishing.
- `ABORTED`: the application intentionally stopped before completion.

Never infer completion state from file existence or a stream having received some bytes.

## 6. What Happens on Mid-Stream Failure?

Suppose the application is writing an array of 100,000 records. At record 40,000, a getter throws an exception or the output stream runs out of disk space.

Some bytes were written; the rest were never produced. Depending on failure point and generator settings, output may:

- End mid-token.
- End mid-object.
- End mid-array.
- Have several complete records while missing subsequent ones.
- Receive extra closing brackets when the generator auto-closes.
- Hit secondary errors during flush or close.

Even if output appears parseable after close, it may still be missing records and violate the business contract.

### 6.1. Distinguishing Serialization Errors from Write Errors

| Error | Example | Origin Layer |
|---|---|---|
| Mapping/serialization | Getter throws exception, custom serializer fails | Jackson Databind |
| Generation | Token written in invalid structural position | `JsonGenerator` |
| I/O | Disk full, socket reset, closed stream | `OutputStream`/`Writer` |
| Source iteration | Database cursor or iterator fails | Data source |
| Finalization | Flush/close fails | Generator/target |

Preserve the original cause for logging and handling. Never turn every error into "invalid JSON" when the real cause might be a full disk or a disconnected client.

### 6.2. Do Not Append Error JSON into a Corrupted Document

An anti-pattern is catching an exception and writing:

~~~json
{"error":"export failed"}
~~~

onto the end of an unfinished array. The result may be invalid JSON or a document with a schema-violating shape. Once output contains partial data, you cannot arbitrarily replace it with a different error document.

Errors must be reported at the protocol layer or job status level as appropriate.

## 7. `AUTO_CLOSE_JSON_CONTENT` Is Not a Recovery Mechanism

Jackson has `JsonGenerator.Feature.AUTO_CLOSE_JSON_CONTENT`. When a generator closes with open objects/arrays remaining, this feature can cause the generator to emit missing closing brackets.

This is useful for closing structures in certain normal scenarios, yet it is not a rollback or document recovery mechanism.

For example, if an array is expected to hold 10,000 records and fails after record 2,000, auto-writing `]` produces a syntactically valid JSON array containing only 2,000 records. Consumers may parse it cleanly yet receive an incomplete batch.

Therefore:

- Record failures prior to finalizing.
- Never publish output if any record fails.
- Never treat successful generator close as proof that all source records were processed.
- Use expected/actual record counts or completion metadata if the contract needs completeness verification.

### 7.1. `writeEndArray` Must Be an Intentional Step

In manual generator code, call `writeEndArray()` only after the loop succeeds. If the loop fails, skip the publish path.

With an array-wrapping `SequenceWriter`, closing the sequence finishes the array. Only mark success after `close()` returns without exception.

## 8. Flush, Close, and Stream Ownership

Three operations carry distinct meanings:

- `flush()`: pushes buffered data down to the target stream as supported by the stream.
- `close()`: finalizes and releases resources; the generator may close the target depending on features.
- `force()`/`sync`: asks the filesystem to flush data to the physical storage device via respective APIs; `flush` is not a durable commit.

### 8.1. `AUTO_CLOSE_TARGET`

By default, `JsonGenerator` may close the target stream when the generator closes. `JsonGenerator.Feature.AUTO_CLOSE_TARGET` controls this behavior.

If the caller owns the stream and needs it kept open:

~~~java
try (JsonGenerator generator =
        mapper.getFactory().createGenerator(outputStream)) {

    generator.disable(JsonGenerator.Feature.AUTO_CLOSE_TARGET);

    generator.writeStartObject();
    generator.writeStringField("status", "complete");
    generator.writeEndObject();
    generator.flush();
}

// outputStream still belongs to the caller and is closed by the caller.
~~~

The generator still closes, while the target is not closed by the generator. The caller remains responsible for flushing/closing the output stream according to its lifecycle.

### 8.2. Whoever Creates a Resource Must Have Clear Responsibility for Closing It

Practical rules:

- If a method accepts an `OutputStream` passed by a caller, API docs must clarify whether the method closes the stream.
- If a method opens a file or socket itself, it usually owns closing it.
- When creating `JsonGenerator` from an external stream, configure `AUTO_CLOSE_TARGET` to match ownership.
- When using `SequenceWriter`, verify whether closing the sequence closes the generator/target.
- Never close the same resource from multiple places with unclear lifecycles.

Double-closing common standard streams is safe, yet never rely on that for arbitrary custom streams.

### 8.3. Flush Per Record or Per Batch?

Flushing after every record lowers observable latency yet increases system calls and reduces throughput. Never flush after every field. Choose policy by protocol:

- File export: typically let buffers work and finalize at the end.
- HTTP streaming: flush per batch or when progress must be pushed.
- NDJSON: may flush per record if consumers need records immediately.
- Message broker: use broker producer batching/ack semantics rather than treating `JsonGenerator.flush()` as a message commit.

Flushing does not guarantee data is durable on disk or received and processed by the client.

## 9. Atomic File Publishing

If an application writes directly to the target file and fails mid-way, the old file may be truncated or overwritten with partial data.

For file exports, a useful pattern is:

1. Create a temporary file in the same directory as the destination file.
2. Write all JSON into the temporary file.
3. Close `SequenceWriter`/generator and stream cleanly.
4. Only then move the temporary file onto the destination file.
5. If any step fails, delete the temporary file and leave the old destination file untouched.

~~~text
target.json (previous complete file)
        |
        | keep available while writing
        |
        +-----------------------------+
                                      |
                                  write to
                                      |
                                      v
                              target.json.tmp
                                      |
                            all writes + close OK?
                                /           \
                              yes            no
                               |              |
                         atomic move       delete temp
                               |
                               v
                      target.json (new complete file)
~~~

### 9.1. Example Writing an Array to a Temporary File

~~~java
public static <T> void writeJsonArrayAtomically(
        ObjectWriter writer,
        Iterable<T> values,
        Path destination
) throws IOException {
    Path target = destination.toAbsolutePath();
    Path parent = target.getParent();

    Files.createDirectories(parent);

    Path temporary = Files.createTempFile(
            parent,
            "json-export-",
            ".tmp"
    );

    boolean published = false;

    try {
        try (SequenceWriter sequence =
                writer.writeValuesAsArray(temporary.toFile())) {
            for (T value : values) {
                sequence.write(value);
            }
        }

        // Publish only after SequenceWriter closes successfully.
        Files.move(
                temporary,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
        );

        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

The temporary file sits in the same directory as `target` to increase the likelihood both share the same filesystem. `SequenceWriter` closes cleanly before moving. If serialization, source iteration, or closing fails, publishing does not run.

### 9.2. Atomic Move Depends on the Filesystem

`ATOMIC_MOVE` is only supported if the underlying filesystem/provider supports that operation. Replacement behavior when `target` already exists must also be tested on the deployment platform.

If atomic move is unsupported, never silently assume a regular move/copy shares the same guarantee. You can:

- Abort publishing and report an explicit error.
- Use immutable versioned filenames and atomically update a manifest/pointer where supported.
- Use a storage API offering transactions or multipart-complete semantics.
- Choose a filesystem/provider supporting atomic rename.

Test the snippet above on the real production filesystem, especially when `target` already exists. Atomic visibility and power-loss durability are two different guarantees.

### 9.3. Cleaning Up Temporary Files When Processes Are Killed

`finally` blocks run only when the JVM has a chance to execute them. If a process is killed or power fails, temporary files can be left behind.

Name temp files with a prefix, record creation timestamps in metadata, and run a cleanup job for stale files. The cleanup job must only delete temp files belonging to the application that are sufficiently old; never delete export files actively being written by another process.

### 9.4. File Flush and Durability

Closing a stream generally flushes Java buffers to the OS, yet does not guarantee data is persisted to the physical storage device. If strict durability is required, use `FileChannel.force(true)` or equivalent mechanisms before publishing, and consider directory sync after rename per platform capabilities.

Do not add force/sync to every export without a durability requirement; it has performance costs and filesystem-dependent behavior.

## 10. Bytes Sent Over HTTP Cannot Be Rolled Back

Temporary files can stay isolated until finished, but HTTP response streaming has another constraint: once a response commits and bytes are sent, the server cannot retract those bytes.

If streaming a JSON array:

~~~json
[
  {"id":"O-1"},
  {"id":"O-2"},
~~~

and the database cursor fails, the server cannot reliably change the status code to 500 and replace the body with an error JSON. Headers/status are already sent; the body already contains a JSON prefix.

### 10.1. Three Strategies for HTTP

| Strategy | How It Works | Trade-off |
|---|---|---|
| Buffer before responding | Serialize completely to memory or temp file, then send | Guarantees no partial JSON sent; increases latency and storage/memory |
| Stream single JSON document | Write array/object directly to response | Minimal buffering; mid-stream failure yields incomplete response |
| Record-based protocol | Independent records, e.g., NDJSON | Consumers can keep complete records prior to failure |

Choose based on API contract and payload size. If clients require an all-or-nothing single JSON document, buffering or spooling completely before committing the response is cleaner.

### 10.2. Never Append Error Objects to an In-Progress JSON Array

Do not do:

~~~text
[
  {"id":"O-1"},
  {"id":"O-2"},
  {"error":"database failed"}
]
~~~

unless the API schema explicitly defines each element as a union of success and error. If the contract specifies an array of `Order`s, an error object breaks the schema and crashes consumers.

If failure state must be communicated in a streaming protocol, design a dedicated protocol with explicit record types or error events.

### 10.3. Once Response Is Committed, Log and Terminate the Stream

When an error occurs post-commit:

- Stop writing further business data.
- Close resources and record the failure.
- Mark the trace/span as failed.
- Log a correlation ID to assist client investigation.
- Never pretend the response completed cleanly.
- Never write another arbitrary JSON root value.

Clients must treat EOF or parse failures as incomplete responses. If the API requires clients to learn the final outcome inside the same stream, design framing and completion records from the beginning.

## 11. NDJSON for Streams of Independent Records

NDJSON (newline-delimited JSON) represents each record as one JSON value per line:

~~~text
{"id":"O-1","amount":10}
{"id":"O-2","amount":20}
{"id":"O-3","amount":30}
~~~

This is not a JSON array. Each line is a separate JSON document separated by a newline. Consumers can parse and process each line upon arrival.

### 11.1. Writing NDJSON Record-by-Record

~~~java
ObjectWriter writer = mapper.writerFor(OrderEvent.class);

try (OutputStream output = Files.newOutputStream(path)) {
    for (OrderEvent event : eventSource) {
        byte[] record = writer.writeValueAsBytes(event);

        output.write(record);
        output.write('\n');
    }

    output.flush();
}
~~~

Each record is serialized completely into a byte array before writing. Intermediate memory is bounded by a single record's size, not the whole batch. The newline is written after the record serializes successfully.

If the output stream fails while writing the byte array, the last line may lack a newline and be incomplete. Consumers should only process lines terminated by the contracted delimiter.

### 11.2. Newlines Inside JSON Strings

JSON serializers escape newlines inside strings as escape sequences, e.g., `\n`. Thus, physical newlines can serve as record delimiters in NDJSON without colliding with newlines inside string values, provided each record is written as one valid JSON value per line.

Never enable a pretty printer per NDJSON record, because pretty-printed JSON introduces physical newlines within a record and breaks line-based framing.

### 11.3. Handling Failures After Several Records

Suppose three complete lines were written and the fourth record failed:

~~~text
{"id":"O-1"}
{"id":"O-2"}
{"id":"O-3"}
{"id":"O-4"
~~~

Consumers can process the first three lines and discard the trailing unterminated line. This differs from a truncated JSON array, where the whole document usually fails to parse.

NDJSON does not guarantee every record was durably processed. Consumers still need idempotency, checkpoints, or acknowledgments when processing causes side effects.

### 11.4. Completion Markers When Normal Stream End Must Be Verified

A protocol can append a final record:

~~~json
{"recordType":"data","id":"O-1"}
{"recordType":"data","id":"O-2"}
{"recordType":"complete","count":2}
~~~

Consumers consider the batch complete only upon receiving the `complete` record and verifying count/metadata per contract. If the stream disconnects prior to the marker, the batch is treated as incomplete even if prior records parsed cleanly.

Completion markers must be part of the schema; never insert them arbitrarily into feeds defined to hold only data records.

## 12. `SequenceWriter` for Multiple Root Values

Jackson's `SequenceWriter` can write multiple root values. Clearly distinguish two modes:

~~~java
ObjectWriter writer = mapper.writerFor(OrderEvent.class);

try (SequenceWriter sequence = writer.writeValues(outputStream)) {
    sequence.write(firstEvent);
    sequence.write(secondEvent);
}
~~~

This emits a sequence of root values; separators are controlled by the writer's root value separator. By default, root values may be separated by spaces. Some parsers/protocols allow multiple root values, whereas a standard JSON document does not allow multiple independent roots.

If NDJSON is needed, a newline separator can be configured:

~~~java
ObjectWriter ndjsonWriter = mapper.writerFor(OrderEvent.class)
        .withRootValueSeparator("\n");

try (SequenceWriter sequence = ndjsonWriter.writeValues(outputStream)) {
    sequence.write(firstEvent);
    sequence.write(secondEvent);
}
~~~

Clearly define trailing newlines and flush policies in the contract. If consumers require a newline after every record including the last, writing per-record byte arrays with explicit newlines as shown earlier makes that behavior unambiguous.

When a single JSON array is needed, always choose `writeValuesAsArray`.

## 13. Backpressure and Output Stream Speed

Streaming does not mean the writer always writes fast. If a consumer reads slowly, network sockets or pipes can block when buffers fill. This is natural backpressure in synchronous streams.

A pipeline:

~~~text
Database cursor
      |
      v
Jackson serializer
      |
      v
Buffered output
      |
      v
Network / file consumer
~~~

When output is slow, the serialization thread can block waiting. This holds resources like database cursors, connections, and request threads longer.

Countermeasures:

- Set timeouts on data sources and networks.
- Limit concurrent exports.
- Use pagination/cursors with appropriate lifecycles.
- Do not prefetch unbounded records into queues.
- Use bounded queues if producer and writer run on separate threads.
- Monitor serialization duration, blocked write duration, and byte counts.
- Cancel queries/cursors on client disconnect when supported by the framework.

### 13.1. Do Not Create Unbounded Queues

If reading the database is faster than the network, an unbounded queue can hold millions of objects in the heap. When decoupling producer and writer, use a bounded queue and define full-queue behavior: block producer, pause source, or cancel job.

### 13.2. Client Disconnect Is an Output Failure

Over HTTP, clients can close sockets mid-stream. Servers typically receive an `IOException` from the response stream or a framework-specific exception. Never retry writing onto the same response.

Record this as a client disconnect/cancellation when distinguishable, not necessarily a serializer bug. Stop the data source and close cursors to avoid continuing useless database reads.

## 14. Buffering and Chunk Sizes

Jackson's generator has an internal buffer; output streams can be further wrapped in `BufferedOutputStream`. No need to flush after every token.

Example:

~~~java
try (OutputStream file = Files.newOutputStream(path);
     BufferedOutputStream buffered = new BufferedOutputStream(file, 64 * 1024);
     SequenceWriter sequence =
             mapper.writerFor(Order.class).writeValuesAsArray(buffered)) {

    for (Order order : source) {
        sequence.write(order);
    }
}
~~~

`SequenceWriter` closes the generator and may close the buffered stream per configuration. Because try-with-resources closes in reverse order, the buffered stream also closes after the sequence writer finishes. Double-closing standard streams generally causes no issues, though if exact ownership matters, use an external generator with `AUTO_CLOSE_TARGET=false`.

Larger buffers can reduce write system calls while increasing memory per concurrent export. Choose based on concurrency and measured throughput rather than arbitrary guesses.

## 15. Serialization Exceptions and I/O Exceptions

When writing, errors typically propagate as `IOException` or Jackson subtypes.

Examples:

- `JsonMappingException`: failure serializing a property or object graph.
- `JsonGenerationException`: structural or generator operation failure.
- `IOException`: output stream cannot write.
- Runtime exceptions: getters, iterators, or business code throwing unexpected errors not wrapped by Jackson.

### 15.1. Preserve Exceptions and Causes

Do not catch everything and throw only:

~~~java
throw new RuntimeException("JSON export failed");
~~~

This discards exception types and useful causes. You can wrap at the application boundary while preserving the cause:

~~~java
try {
    writeExport();
} catch (IOException ex) {
    throw new ExportException("Unable to complete JSON export", ex);
}
~~~

Callers can distinguish mapping failures, source failures, and destination failures via the cause chain or internal exception categories.

### 15.2. Do Not Retry on the Same Output Stream After Error

After an `IOException`, stream state can be indeterminate: partial buffers may have flushed, sockets may be closed, or files may hold a prefix. Never resume writing from the old logical position unless the protocol and destination support offset/checkpoint-based resume.

For files, create a new temporary file and restart or resume using designed versioned chunks. For HTTP, committed responses cannot restart on the same connection.

## 16. Testing Mid-Stream Output Failures

A useful test uses a mock `OutputStream` that allows writing a certain number of bytes before throwing `IOException`. This verifies code does not treat partial output as success.

~~~java
final class FailingOutputStream extends OutputStream {
    private final int byteLimit;
    private final ByteArrayOutputStream captured = new ByteArrayOutputStream();

    FailingOutputStream(int byteLimit) {
        this.byteLimit = byteLimit;
    }

    @Override
    public void write(int value) throws IOException {
        if (captured.size() >= byteLimit) {
            throw new IOException("Simulated output failure");
        }
        captured.write(value);
    }

    @Override
    public void write(byte[] bytes, int offset, int length)
            throws IOException {
        int remaining = byteLimit - captured.size();
        int accepted = Math.min(remaining, length);

        if (accepted > 0) {
            captured.write(bytes, offset, accepted);
        }

        if (accepted < length) {
            throw new IOException("Simulated output failure");
        }
    }

    byte[] capturedBytes() {
        return captured.toByteArray();
    }
}
~~~

Test:

~~~java
@Test
void shouldPropagateFailureWhenOutputStreamStopsAcceptingBytes() {
    FailingOutputStream output = new FailingOutputStream(24);

    assertThrows(IOException.class, () -> {
        try (SequenceWriter sequence =
                mapper.writerFor(Order.class)
                        .writeValuesAsArray(output)) {
            sequence.write(order("O-1"));
            sequence.write(order("O-2"));
        }
    });

    assertEquals(24, output.capturedBytes().length);
}
~~~

This test verifies exceptions propagate when the target stops accepting bytes. It does not claim partial output is usable; that output must be discarded or marked incomplete.

### 16.1. Testing Serializer or Data Source Failures

Besides I/O errors, test:

- Custom serializer throwing an exception.
- Getter throwing an exception.
- Iterator throwing an exception mid-loop.
- Database cursor failing.
- Generator close/flush failing where mockable.
- Client disconnect in HTTP integration tests.

The key invariant is that the job never publishes a successful file/manifest and never writes a completion marker when any step fails.

## 17. Testing Atomic File Output

File tests should start with an existing complete target. After simulating a failure while creating the temporary file, verify the old target was not overwritten by partial JSON.

Idea:

~~~java
@Test
void shouldKeepPreviousFileWhenNewExportFails() throws Exception {
    Path target = tempDir.resolve("orders.json");
    Files.writeString(
            target,
            "[{\"id\":\"previous\"}]",
            StandardCharsets.UTF_8
    );

    assertThrows(
            IOException.class,
            () -> exportUsingFailingSource(target)
    );

    String existing = Files.readString(target, StandardCharsets.UTF_8);
    assertEquals("[{\"id\":\"previous\"}]", existing);
}
~~~

`exportUsingFailingSource` is a test helper using an iterator that throws after several records while running the same temp-file/publish pipeline as production. Tests should also verify no job temp files remain after cleanup.

### 17.1. Testing Move Failures

Verify behavior when atomic move is unsupported or target cannot be replaced:

- Temporary file is deleted or marked for cleanup.
- Old target remains intact when publish fails.
- Job reports failure.
- No fake completion marker is written.
- Does not silently fall back to non-atomic operations when atomicity is required.

Tests on a build agent's local temporary filesystem may not reflect production NFS, container volumes, or object storage. Add integration tests on actual deployment storage when atomicity is a strict requirement.

## 18. Testing Complete JSON After Writing

For successfully written files, read them back with an independent parser or `ObjectMapper` to confirm root structure and record count:

~~~java
@Test
void shouldWriteCompleteArrayThatCanBeReadBack() throws Exception {
    Path file = tempDir.resolve("orders.json");

    try (SequenceWriter sequence =
            mapper.writerFor(Order.class)
                    .writeValuesAsArray(file.toFile())) {
        sequence.write(order("O-1"));
        sequence.write(order("O-2"));
    }

    JsonNode root = mapper.readTree(file.toFile());

    assertTrue(root.isArray());
    assertEquals(2, root.size());
    assertEquals("O-1", root.get(0).path("id").asText());
    assertEquals("O-2", root.get(1).path("id").asText());
}
~~~

This readback checks syntax and some values. If the contract includes counts or checksums, verify them separately. A valid JSON array can still miss records if the source iterator terminated early without raising an error.

### 18.1. Comparing Expected Counts

If expected record count is known, count written records:

~~~java
long expectedCount = source.count();
long writtenCount = 0;

try (SequenceWriter sequence =
        mapper.writerFor(Order.class)
                .writeValuesAsArray(outputStream)) {
    for (Order order : source) {
        sequence.write(order);
        writtenCount++;
    }
}

if (writtenCount != expectedCount) {
    throw new IOException("Export record count does not match expectation");
}
~~~

In real code, do not call `count()` on a stream/cursor if that consumes or re-executes queries undesirably. Obtain expected counts from query metadata or pre-determined batch manifests.

## 19. Writing Manifests or Completion Metadata

For large exports, a manifest can be written alongside the data file:

~~~json
{
  "file": "orders-2026-11-12.json",
  "contractVersion": "v2",
  "recordCount": 250000,
  "status": "complete",
  "checksum": "..."
}
~~~

Workflow:

1. Write temporary data file.
2. Finalize and close writer.
3. Compute record count/checksum.
4. Publish data file.
5. Write temporary manifest.
6. Publish manifest last as the completion signal.

Consumers only process files with manifests in `complete` status. If data was published without a published manifest, consumers ignore it and jobs can retry/reconcile per policy.

A manifest does not create a two-file transaction. If strict consistency between data and manifest is needed, use versioned filenames with a single atomically published pointer/commit record, or storage/databases supporting proper transactions.

## 20. Writing to Object Storage or Message Brokers

Not every destination supports atomic renames like filesystems.

### 20.1. Object Storage

With object storage, you can typically:

- Upload to staging/versioned keys.
- Use multipart uploads.
- Complete multipart only after all parts succeed.
- Verify checksums/sizes.
- Publish a manifest or update a pointer upon completion.
- Abort multipart uploads on failure.

Atomicity, consistency, and overwrite behavior depend on the provider. Do not apply POSIX rename assumptions to object storage.

### 20.2. Message Brokers

When writing JSON to a broker, each message is usually its own commit unit. Do not treat `JsonGenerator.flush()` as a broker acknowledgment. Serialize one complete message before sending, then await producer acknowledgment per broker semantics.

For multi-record batches, define atomicity clearly:

- Independent records: some records may already be published before a failure.
- Atomic batches: requires broker transactions or staging/commit mechanisms.
- At-least-once: consumers must be idempotent because retries can redeliver records.

### 20.3. Database BLOB/CLOB

When storing JSON in a database, write within a transaction and commit after serialization succeeds. If using JDBC streaming APIs, check whether the driver supports streaming as expected and whether transaction rollbacks preserve old rows.

## 21. Compression and Streaming

Output streams can be wrapped in `GZIPOutputStream`:

~~~java
try (OutputStream file = Files.newOutputStream(path);
     GZIPOutputStream gzip = new GZIPOutputStream(file);
     SequenceWriter sequence =
             mapper.writerFor(Order.class).writeValuesAsArray(gzip)) {

    for (Order order : source) {
        sequence.write(order);
    }
}
~~~

When closing `SequenceWriter`, the generator may close the gzip stream; `GZIPOutputStream` must close to write its trailer/checksum. If the gzip stream fails to close cleanly, the compressed file may be corrupt even if nearly all inner JSON was written.

For atomic file output, write compressed data to a temporary file, close all layers cleanly, and only then publish. Never move the file before `GZIPOutputStream` writes its trailer.

### 21.1. Compression Alters Resource Limits

A small compressed file does not mean small decompressed JSON. Consumers must bound decompressed sizes. Producers also need to monitor compression CPU and output throughput.

## 22. Pretty Printing and Streaming

Pretty printers add whitespace and line breaks for readability. They do not change JSON semantics, yet increase output size and break NDJSON framing if enabled per record.

For large JSON arrays, pretty printing can help debug files yet is usually unnecessary for machine-to-machine exchange. For NDJSON, each record must be a single JSON value on one line; never enable a pretty printer.

You can select dedicated writers:

~~~java
ObjectWriter compactWriter = mapper.writerFor(Order.class);
ObjectWriter prettyWriter = mapper.writerFor(Order.class)
        .withDefaultPrettyPrinter();
~~~

Never mutate global mapper settings per concurrent request. Use immutable `ObjectWriter` instances to separate output policies.

## 23. Cancellation

A large export can be cancelled by:

- User cancellation.
- HTTP client disconnect.
- Job deadline.
- Application shutdown.
- Database cursor timeout.
- Destination becoming unavailable.

Upon cancellation:

1. Stop fetching new records.
2. Stop the writer and do not publish the temp file.
3. Close cursors/transactions.
4. Close the generator/stream.
5. Delete the temp file or flag it for cleanup.
6. Record `ABORTED` or `FAILED` outcome per policy.
7. Do not write a completion marker.

Never swallow `InterruptedException` and continue serializing as if nothing happened. Restore the interrupt flag when needed and allow cancellation to propagate across layers.

## 24. Metrics for Streaming Output

Useful metrics to track:

- `json_export_started_total`
- `json_export_completed_total`
- `json_export_failed_total`
- `json_export_aborted_total`
- `json_export_records_written`
- `json_export_bytes_written`
- `json_export_duration_seconds`
- `json_export_output_write_duration_seconds`

Labels should include export type, contract version, normalized destination class, and outcome. Never use filename, user ID, document ID, or exception message as metric labels.

An export succeeds only when close/finalization and publish both succeed. If temp writing succeeds yet move fails, the final outcome is still failed.

### 24.1. Separating Serialization Time from Output Wait Time

When diagnosing bottlenecks, measure separately:

- Time Jackson spends converting objects into tokens.
- Time writes spend blocked on the destination.
- Total export duration.
- Bytes and record counts.
- Time waiting on source iterators/databases.

A single timer wrapping the entire export only shows end-to-end duration, not which stage is slow.

## 25. Common Mistakes

**Building a huge JSON `String` before writing a file.** Spikes heap usage and duplicates output. Use `OutputStream` or `SequenceWriter` for large data.

**Using `writeValues()` when the consumer expects a JSON array.** A sequence of root values is not equivalent to an array document. Use `writeValuesAsArray()`.

**Calling `close()` and assuming output is complete.** The generator may auto-close brackets even though the source supplied fewer records. Publish only after the full loop and finalization succeed.

**Writing directly to the destination file.** Mid-stream failures can corrupt the previous file. Write to a temp file and publish after closing cleanly.

**Falling back from atomic move to regular move without evaluation.** Guarantees may change. Define policies when filesystems lack atomic move support.

**Confusing `flush` with durable storage.** Flush is not `fsync` or a transaction commit.

**Closing streams with unclear ownership.** Generators may close targets. Explicitly set `AUTO_CLOSE_TARGET` and resource lifecycles.

**Appending error JSON to an already started response.** Produces schema-invalid JSON. Design separate error protocols or buffer prior to commit.

**Using NDJSON while pretty-printing records.** Embedded newlines break framing. Use a compact writer.

**Skipping record count verification.** Parseable JSON can still be missing records. Verify counts/checksums or completion manifests.

**Ignoring close errors.** Flush/close is often where write errors surface. Include finalization in success criteria.

**Not stopping the source on output failure.** Database cursors keep reading after the destination died. Cancel sources and release resources.

## 26. Implementation Workflow

When building a large JSON export:

1. Determine whether consumers expect a single JSON document, an array, or a record stream like NDJSON.
2. Choose `ObjectWriter`, `SequenceWriter`, or `JsonGenerator` matching output structure.
3. Read source data via bounded iterators/cursors rather than loading entire batches where suitable.
4. Define `OutputStream` ownership and configure `AUTO_CLOSE_TARGET`.
5. Write record-by-record and manage backpressure.
6. Treat write, flush, and close as fallible steps.
7. For files, write to a temp file on the same filesystem and publish only after closing cleanly.
8. For HTTP, decide whether to buffer/spool prior to commit or accept potentially incomplete streams.
9. For NDJSON, define newline framing and completion semantics.
10. Keep record counts/checksums if completeness must be proven.
11. Write tests simulating serializer, source, and output stream failures.
12. Validate final files with parsers and contract assertions.
13. Measure memory, throughput, output wait times, and cancellation under realistic workloads.
14. Track completion/failure metrics and clean up orphaned temporary files.

## 27. Conclusion

Streaming JSON output avoids materializing entire outputs inside a `String` or byte array. For large root arrays, `SequenceWriter.writeValuesAsArray()` writes elements incrementally while managing array structure; `JsonGenerator` suits direct token-level control. Distinguish array documents from sequences of root values, since the two forms carry different contracts.

Mid-stream failures can leave a JSON prefix behind. A generator automatically closing objects/arrays on `close()` does not prove a document is complete; parseable JSON can still be missing records. Treat output as complete only when the source finishes, the writer finalizes cleanly, and the destination confirms writes. For files, use temp files and publish last; for HTTP, remember committed bytes cannot be rolled back; for NDJSON, define framing and completion markers so consumers distinguish complete records from interrupted streams.

Managing stream ownership, flush/close, backpressure, cancellation, and cleanup is part of serialization design. Testing with intentionally failing output streams, failing source iterators, and pre-existing target files ensures the application never publishes partial output as a successful export.

## References

- [Jackson Databind — ObjectWriter API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectWriter.html)
- [Jackson Databind — SequenceWriter API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/SequenceWriter.html)
- [Jackson Core — JsonGenerator API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/JsonGenerator.html)
- [Jackson Core — JsonGenerator.Feature API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/JsonGenerator.Feature.html)
- [Java OutputStream API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/OutputStream.html)
- [Java Files API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
- [Java StandardCopyOption API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardCopyOption.html)
- [NDJSON specification](https://github.com/ndjson/ndjson-spec)
