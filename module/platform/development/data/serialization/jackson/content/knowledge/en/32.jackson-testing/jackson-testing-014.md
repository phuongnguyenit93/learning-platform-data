# Testing Resource Closure on Success, Cancellation, and Failure

Jackson frequently interacts with resources that have explicit lifecycles: `InputStream`, `Reader`, `JsonParser`, `OutputStream`, `Writer`, `JsonGenerator`, `MappingIterator`, and `SequenceWriter`. When processing completes, stops early, or throws an error, these resources must be closed properly to release buffers, file handles, sockets, and underlying system resources.

A read/write flow can behave cleanly on the happy path yet leak resources on exceptions or cancellations. For instance, a large import stops at the tenth record because a user cancels the job; if `MappingIterator` and the parser are not closed, file handles remain open. Similarly, a mid-stream export failure can leave generators and output streams unreleased.

This lesson focuses on managing and testing Jackson resource lifecycles across three outcomes: **success, mid-operation cancellation, and failure**. The emphasis is on identifying stream ownership, placing `try-with-resources` accurately, and writing tests proving every exit path closes resources.

## 1. Why Test Resource Lifecycles?

I/O resources differ from ordinary Java objects. They hold operating-system handles or shared off-heap resources:

- File handles.
- Sockets and network connections.
- Internal parser/generator buffers.
- Buffered readers and writers.
- Streams managed by HTTP frameworks or external libraries.
- Resources held by non-blocking or async parsers.

Without proper closure, applications face:
- Files unable to be deleted or overwritten on certain operating systems.
- Gradually leaking socket/file descriptors.
- Memory retained longer than necessary.
- Unflushed buffered writes.
- Hung connections or requests.
- Tests passing in isolation while failing across full suites due to open handles.

A test asserting only that an object deserialized properly is insufficient. Tests must also verify source and target resources close according to ownership policy.

## 2. Common Jackson Resources

| Component | Role | Typical lifecycle management |
|---|---|---|
| `InputStream` | Supplies JSON/CSV/YAML bytes | Closed by stream owner |
| `Reader` | Supplies characters to parser | Closed by reader owner |
| `JsonParser` | Reads tokens sequentially | Closed via `try-with-resources` |
| `MappingIterator` | Reads multiple values/records sequentially | Closed at EOF or early stop |
| `OutputStream` | Receives serialized bytes | Closed by stream owner |
| `Writer` | Receives serialized characters | Closed by writer owner |
| `JsonGenerator` | Writes JSON tokens | Closed via `try-with-resources` |
| `SequenceWriter` | Writes multiple values sequentially | Closed after completion or stop |
| `CsvMapper`/`YAMLMapper` | Format-specific data binding | Manages matching parsers/generators and iterators |

A mapper is typically a long-lived configuration object reused across calls; never close or discard `ObjectMapper` after every request. Parsers, generators, iterators, readers/writers, and streams are the per-operation lifecycle resources.

## 3. Distinguishing Closing the Parser from Closing the Underlying Stream

When creating a parser from an `InputStream`:

~~~java
JsonParser parser = mapper.getFactory().createParser(inputStream);
~~~

The parser reads bytes from the stream. When the parser closes, Jackson may also close the source stream depending on `AUTO_CLOSE_SOURCE`.

In Jackson, `JsonParser.Feature.AUTO_CLOSE_SOURCE` (or `StreamReadFeature.AUTO_CLOSE_SOURCE` in modern builder APIs) is typically enabled by default. This means closing the parser automatically closes the underlying source.

Similarly, closing `JsonGenerator` closes the output target when `AUTO_CLOSE_TARGET` is enabled.

This distinction is essential: **closing the parser/generator and closing the underlying stream are related yet independently configurable behaviors**.

### 3.1. Default Ownership

With default Jackson mappers and factories, auto-close features are normally enabled:

- `AUTO_CLOSE_SOURCE`: parser closes the source when the parser closes.
- `AUTO_CLOSE_TARGET`: generator closes the target when the generator closes.

Consequently, a direct call such as:

~~~java
Order order = mapper.readValue(inputStream, Order.class);
~~~

closes the internal parser when done; the parser closes the source via `AUTO_CLOSE_SOURCE`.

Similarly:

~~~java
mapper.writeValue(outputStream, order);
~~~

the mapper creates a generator, writes data, and closes the generator; the generator closes the target via `AUTO_CLOSE_TARGET`.

This default is convenient when the mapper effectively owns the stream. However, when a stream is owned by a servlet container, HTTP client, framework, or caller, the application must consider preventing Jackson from closing external resources prematurely.

### 3.2. When Callers Want to Keep Streams Open

Configure `JsonFactory` prior to use:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.core.StreamWriteFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
        .disable(StreamReadFeature.AUTO_CLOSE_SOURCE)
        .disable(StreamWriteFeature.AUTO_CLOSE_TARGET)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

Then:
- Closing the parser does not close the source stream.
- Closing the generator does not close the target stream.
- The caller retains responsibility for closing streams per their lifecycle.

These builder features exist in modern Jackson Core versions. In older versions, configure the equivalents via `JsonParser.Feature.AUTO_CLOSE_SOURCE` and `JsonGenerator.Feature.AUTO_CLOSE_TARGET`. Match APIs to your actual dependency version.

### 3.3. Maintain One Clear Owner

A simple rule of thumb:
- When Jackson creates/owns the stream/parser/generator for a standalone operation, let Jackson close it by default.
- When a framework or caller owns the stream, configure Jackson not to close source/target and let the external owner close it.
- When you manually create a parser/generator, wrap it in `try-with-resources` so it closes cleanly.
- Avoid multiple layers each assuming ownership and closing resources outside the contract.

Closing twice rarely errors on standard JDK streams, yet never rely on that assumption. Custom streams, wrappers, or external library resources may exhibit specific `close` behaviors.

## 4. Using `try-with-resources` for `JsonParser`

Whenever creating a parser manually, place it in `try-with-resources`:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new JsonParseException(parser, "Expected an object");
    }

    while (parser.nextToken() != JsonToken.END_OBJECT) {
        // Read fields and values.
    }
}
~~~

`try-with-resources` guarantees `parser.close()` runs when:
- Reading finishes normally.
- Application code throws an exception.
- The parser throws `IOException` or a mapping error.
- Execution returns early.
- Control breaks or throws out of the block.

If `AUTO_CLOSE_SOURCE` is enabled, the source stream closes alongside the parser. If disabled, the caller must still close the `InputStream` separately.

### 4.1. When a Parser Comes from a Factory, Who Closes `InputStream`?

There are two valid patterns depending on ownership.

**Pattern A — Parser owns source under default configuration:**

~~~java
JsonParser parser = mapper.getFactory().createParser(inputStream);

try (parser) {
    readDocument(parser);
}
~~~

The parser closes the source when `AUTO_CLOSE_SOURCE` is enabled.

**Pattern B — Caller owns source:**

~~~java
try (InputStream input = Files.newInputStream(path);
     JsonParser parser = mapper.getFactory().createParser(input)) {

    readDocument(parser);
}
~~~

With this pattern, consider disabling `AUTO_CLOSE_SOURCE` so the parser does not close the source ahead of its owner. Leaving it enabled causes both the parser and outer block to call `close`; while idempotent on standard streams, ownership becomes unclear.

Never open a stream in one layer and silently leave another layer to close it unless the resource contract permits it.

## 5. `ObjectMapper.readValue` Manages Its Internal Parser

With a direct call:

~~~java
Order order = mapper.readValue(inputStream, Order.class);
~~~

`ObjectMapper` instantiates an internal parser, performs data binding, and closes the parser when finished. If `AUTO_CLOSE_SOURCE` is enabled, the `InputStream` closes as well.

Therefore, when using `readValue(InputStream, Class)`, callers must realize the stream may no longer be usable afterward. To keep the stream open for further reads or framework management, configure auto-close accordingly or manage the parser explicitly per ownership.

Reading from a `String` has no external stream for callers to close:

~~~java
Order order = mapper.readValue(jsonText, Order.class);
~~~

Still, `String` remains an in-heap data representation; having no stream to close does not mean parsing avoids memory allocation.

## 6. `MappingIterator`: Closing on Completion and Early Stop

When reading multiple JSON values or CSV records, Jackson typically returns a `MappingIterator<T>`. This iterator holds an open parser throughout iteration.

Example reading multiple root JSON objects:

~~~java
ObjectReader reader = mapper.readerFor(Event.class);

try (MappingIterator<Event> iterator =
        reader.readValues(inputStream)) {

    while (iterator.hasNextValue()) {
        Event event = iterator.nextValue();
        process(event);
    }
}
~~~

`MappingIterator` implements `Closeable`, so it works directly in `try-with-resources`.

Upon reaching the end of data, the iterator can detect EOF and close the parser automatically. Even so, always close it explicitly via `try-with-resources`. That guarantees closure even when:
- The loop exits early.
- `process()` throws an exception.
- A user cancels the import.
- Code returns mid-iteration.

### 6.1. Cancelling While Reading

Example of a cancellable import job:

~~~java
try (MappingIterator<Event> iterator =
        mapper.readerFor(Event.class).readValues(inputStream)) {

    while (iterator.hasNextValue()) {
        if (cancellationToken.isCancelled()) {
            break;
        }

        Event event = iterator.nextValue();
        process(event);
    }
}
~~~

On `break`, the `try` block exits and closes the iterator. Closing the iterator closes the parser; the source stream also closes if auto-close is enabled.

If processing runs on an interrupted thread, do not assume thread interruption automatically closes `InputStream` or halts blocking I/O. Cancellation must coordinate with the stream owner: cancel the work, close the stream if appropriate, and allow `try-with-resources` to complete cleanup.

### 6.2. Never Return Before Closing the Iterator

Avoid:

~~~java
MappingIterator<Event> iterator =
        mapper.readerFor(Event.class).readValues(inputStream);

while (iterator.hasNextValue()) {
    Event event = iterator.nextValue();

    if (shouldStop(event)) {
        return;
    }
}
~~~

Returning early bypasses iterator cleanup. Use `try-with-resources` so every exit path performs cleanup.

## 7. `SequenceWriter`: Closing After Completion or Stop

When writing multiple objects sequentially, `SequenceWriter` avoids accumulating all objects into a single `List` or `String` prior to serialization.

~~~java
try (SequenceWriter writer = mapper
        .writer()
        .writeValues(outputStream)) {

    for (Event event : events) {
        writer.write(event);
    }
}
~~~

Closing `SequenceWriter` finalizes the writer and generator according to the ownership configured at creation. Whether the generator closes the underlying `OutputStream` depends on `AUTO_CLOSE_TARGET`.

Ensure the writer closes when:
- All records finish writing.
- Export is cancelled explicitly.
- Serializing a record throws an error.
- Writing to the stream throws an I/O error.

Never store a `SequenceWriter` in a long-lived shared field if it is bound to a single task's output stream.

### 7.1. Cancelling an Export Mid-Stream

~~~java
try (SequenceWriter writer = mapper
        .writer()
        .writeValues(outputStream)) {

    for (Event event : events) {
        if (cancellationToken.isCancelled()) {
            break;
        }

        writer.write(event);
    }
}
~~~

On `break`, the writer closes. Closing can flush buffered writes and close the generator/target per configuration. Consequently, an output file after cancellation may contain partial records. Closing a resource does not roll back written content.

If partial files are unacceptable, write to a temporary file and publish the final file only after the entire operation succeeds.

## 8. `JsonGenerator` and `OutputStream`

When creating a generator manually:

~~~java
try (JsonGenerator generator =
        mapper.getFactory().createGenerator(outputStream)) {

    generator.writeStartObject();
    generator.writeStringField("status", "completed");
    generator.writeEndObject();
}
~~~

The `try` block ensures the generator closes on both success and failure. With `AUTO_CLOSE_TARGET` enabled, the generator closes the output stream.

If the caller or framework owns the stream, disable `AUTO_CLOSE_TARGET` and let the external owner close the stream. The generator itself still must be closed to flush buffers and finalize write state.

### 8.1. `ObjectMapper.writeValue` Also Closes Its Internal Generator

When calling:

~~~java
mapper.writeValue(outputStream, value);
~~~

`ObjectMapper` creates a generator, serializes the value, and closes the generator afterward. Under default settings, the output stream closes as well due to `AUTO_CLOSE_TARGET`.

To keep the stream open:

~~~java
JsonFactory factory = JsonFactory.builder()
        .disable(StreamWriteFeature.AUTO_CLOSE_TARGET)
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

The caller must then flush/close the stream according to its ownership.

### 8.2. Do Not Confuse `flush` with `close`

- `flush()` pushes buffered data to the target.
- `close()` finalizes the generator, releases resources, and may close the target.
- `close()` normally flushes before closing, yet applications should not use `flush` as a substitute for `close`.

Calling `flush` and forgetting the generator can still leak resources. Always use `try-with-resources` to close.

## 9. Closure Across Success, Cancellation, and Failure

Three scenarios must be tested separately:

| Scenario | Example | What must be proven |
|---|---|---|
| Success | Entire file read or all objects written | Parser/iterator/generator/writer is closed |
| Cancellation | Stopped after several records or cancellation token triggered | Resources close even though read/write ended early |
| Failure | Invalid JSON, serializer error, stream I/O failure | Resources close and original exception is not masked |

A test running only the happy path will not detect leaks on exception or cancellation paths. Test those exit paths independently.

## 10. Creating Close-Tracking Streams in Tests

To verify resources are closed, create test streams that record `close()` invocations.

~~~java
final class TrackingInputStream extends FilterInputStream {

    private boolean closed;

    TrackingInputStream(byte[] data) {
        super(new ByteArrayInputStream(data));
    }

    @Override
    public void close() throws IOException {
        closed = true;
        super.close();
    }

    boolean isClosed() {
        return closed;
    }
}
~~~

Corresponding output stream:

~~~java
final class TrackingOutputStream extends FilterOutputStream {

    private final ByteArrayOutputStream buffer;
    private boolean closed;

    TrackingOutputStream() {
        this(new ByteArrayOutputStream());
    }

    private TrackingOutputStream(ByteArrayOutputStream buffer) {
        super(buffer);
        this.buffer = buffer;
    }

    @Override
    public void close() throws IOException {
        closed = true;
        super.close();
    }

    boolean isClosed() {
        return closed;
    }

    byte[] toByteArray() {
        return buffer.toByteArray();
    }
}
~~~

These streams let tests observe closure without real files or sockets. They fit verifying how your code interacts with Jackson.

One caveat: these wrappers only record `close` calls. They do not simulate all behaviors of real files or sockets, so integration tests may still be warranted where ownership is complex.

## 11. Testing That Successful Reads Close the Source

With a default `ObjectMapper`, the internal parser closes after reading; the source normally closes too because `AUTO_CLOSE_SOURCE` is enabled.

~~~java
@Test
void closesInputAfterSuccessfulRead() throws Exception {
    byte[] json = """
            {"id": 10, "name": "An"}
            """.getBytes(StandardCharsets.UTF_8);

    TrackingInputStream input = new TrackingInputStream(json);

    Person person = mapper.readValue(input, Person.class);

    assertEquals("An", person.getName());
    assertTrue(input.isClosed());
}
~~~

This test verifies both data-binding results and the stream-closing side effect.

If the mapper is configured not to auto-close sources, adjust the `isClosed()` assertion to match the ownership contract. Never write tests expecting streams to close unconditionally regardless of configuration.

## 12. Testing That Failed Deserialization Still Closes the Source

Mistyped data or malformed JSON must fail the operation, yet the parser must still clean up.

~~~java
@Test
void closesInputWhenMappingFails() {
    byte[] json = """
            {"id": "not-a-number", "name": "An"}
            """.getBytes(StandardCharsets.UTF_8);

    TrackingInputStream input = new TrackingInputStream(json);

    assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(input, Person.class)
    );

    assertTrue(input.isClosed());
}
~~~

This test confirms cleanup on the failure path. If code creates a parser manually rather than calling `readValue(InputStream, Type)`, make sure the parser sits inside `try-with-resources`.

Do not catch exceptions and return a default object simply to avoid test failure. A mapping exception is the right outcome when input violates the contract.

## 13. Testing Cancellation When Iterating with `MappingIterator`

Read multiple root JSON values, then stop after the first record:

~~~java
@Test
void closesInputWhenIterationStopsEarly() throws Exception {
    String sequence = """
            {"id": 1, "name": "An"}
            {"id": 2, "name": "Binh"}
            {"id": 3, "name": "Chi"}
            """;

    TrackingInputStream input = new TrackingInputStream(
            sequence.getBytes(StandardCharsets.UTF_8)
    );

    try (MappingIterator<Person> iterator = mapper
            .readerFor(Person.class)
            .readValues(input)) {

        assertTrue(iterator.hasNextValue());

        Person first = iterator.nextValue();
        assertEquals(1L, first.getId());

        // Simulate user cancellation after the first record.
    }

    assertTrue(input.isClosed());
}
~~~

The key check is that exiting the `try` block closes the iterator even when unread data remains. This represents `break`, cancellation, or early returns during imports.

If the system reads a single root JSON array instead of a sequence of root values, use a parser loop or suitable wrapper. Write tests matching the exact framing the application receives.

## 14. Testing Mid-Sequence Record Failures

Errors can happen after several records have already been processed:

~~~java
@Test
void closesInputWhenAnIteratedRecordFails() throws Exception {
    String sequence = """
            {"id": 1, "name": "An"}
            {"id": "invalid", "name": "Binh"}
            """;

    TrackingInputStream input = new TrackingInputStream(
            sequence.getBytes(StandardCharsets.UTF_8)
    );

    assertThrows(
            JsonMappingException.class,
            () -> {
                try (MappingIterator<Person> iterator = mapper
                        .readerFor(Person.class)
                        .readValues(input)) {

                    assertEquals(1L, iterator.nextValue().getId());
                    iterator.nextValue();
                }
            }
    );

    assertTrue(input.isClosed());
}
~~~

This test proves a failure on the second record does not leave the parser open once the exception propagates. Always use `try-with-resources` even though `MappingIterator` auto-closes at EOF; errors are not EOF and callers must ensure cleanup.

## 15. Testing That Successful Writes Close the Target

With a default `ObjectMapper`, the internal generator closes after serialization and the target normally closes due to `AUTO_CLOSE_TARGET`.

~~~java
@Test
void closesOutputAfterSuccessfulWrite() throws Exception {
    TrackingOutputStream output = new TrackingOutputStream();

    mapper.writeValue(
            output,
            new Person(10L, "An", 28)
    );

    assertTrue(output.isClosed());

    String json = new String(
            output.toByteArray(),
            StandardCharsets.UTF_8
    );
    assertTrue(json.contains("\"name\":\"An\""));
}
~~~

If the caller owns the stream and the mapper disables auto-close target, tests should assert the stream stays open after writing and closes only when the caller closes it.

## 16. Testing That Failed Writes Still Close the Target

You can create an `OutputStream` that intentionally throws `IOException`:

~~~java
final class FailingOutputStream extends OutputStream {

    private boolean closed;

    @Override
    public void write(int value) throws IOException {
        throw new IOException("simulated write failure");
    }

    @Override
    public void close() {
        closed = true;
    }

    boolean isClosed() {
        return closed;
    }
}
~~~

Test:

~~~java
@Test
void closesOutputWhenWriteFails() {
    FailingOutputStream output = new FailingOutputStream();

    assertThrows(
            IOException.class,
            () -> mapper.writeValue(
                    output,
                    new Person(10L, "An", 28)
            )
    );

    assertTrue(output.isClosed());
}
~~~

Depending on Jackson version and serialization path, I/O errors may be wrapped in a Jackson exception that subclasses `IOException`. Tests can assert `IOException` or the specific exception confirmed for the project's dependencies.

The key point is proving the target cleans up even when writing fails partway through.

## 17. Testing Caller-Owned Streams Stay Open

When a framework or caller manages streams, configure Jackson not to close source/target and test that contract.

~~~java
JsonFactory factory = JsonFactory.builder()
        .disable(StreamReadFeature.AUTO_CLOSE_SOURCE)
        .disable(StreamWriteFeature.AUTO_CLOSE_TARGET)
        .build();

ObjectMapper nonClosingMapper = new ObjectMapper(factory);
~~~

Read test:

~~~java
@Test
void doesNotCloseCallerOwnedInput() throws Exception {
    TrackingInputStream input = new TrackingInputStream(
            """
            {"id": 1, "name": "An"}
            """.getBytes(StandardCharsets.UTF_8)
    );

    try (input) {
        nonClosingMapper.readValue(input, Person.class);
        assertFalse(input.isClosed());
    }

    assertTrue(input.isClosed());
}
~~~

Write test:

~~~java
@Test
void doesNotCloseCallerOwnedOutput() throws Exception {
    TrackingOutputStream output = new TrackingOutputStream();

    try (output) {
        nonClosingMapper.writeValue(
                output,
                new Person(1L, "An", 28)
        );

        assertFalse(output.isClosed());
    }

    assertTrue(output.isClosed());
}
~~~

These two tests explicitly verify ownership:
- Jackson finishes the parser/generator.
- The caller retains stream ownership.
- The caller closes the stream at its own lifecycle boundary.

Do not use a mapper with the wrong ownership configuration across all sources/targets. If an application deals with multiple stream ownership models, build dedicated mappers/factories or readers/writers up front per contract.

## 18. `try-with-resources` Preserves the Primary Exception if `close()` Fails

Suppose processing inside `try` throws an exception, and `close()` also throws `IOException`. Java `try-with-resources` retains the body exception as the primary exception and attaches any `close()` failure to suppressed exceptions.

Example:

~~~java
try (JsonParser parser = factory.createParser(inputStream)) {
    readAndValidate(parser);
} catch (IOException exception) {
    logger.error("JSON processing failed", exception);

    for (Throwable suppressed : exception.getSuppressed()) {
        logger.warn(
                "Resource cleanup also failed: {}",
                suppressed.getClass().getSimpleName()
        );
    }

    throw exception;
}
~~~

In production, filter logged messages/stack traces per sensitive-data logging policy. This example shows how cleanup failures are preserved without masking root errors.

Never write a manual `finally` block that accidentally replaces the original exception with a `close` exception:

~~~java
JsonParser parser = factory.createParser(inputStream);
try {
    readAndValidate(parser);
} finally {
    parser.close(); // If close throws, it can mask the body exception.
}
~~~

If a manual `try/finally` is unavoidable, manage suppressed exceptions explicitly. In modern Java, `try-with-resources` is clearer and safer.

## 19. Partial Outputs on Cancellation or Failure

Closing a generator cannot undo bytes already written. During large exports, if a job cancels after 500 records or disk fills up at record 501, the output may hold a partial file.

This is an output-integrity concern, separate from resource closure.

### 19.1. Write to a Temporary File and Publish Only After Success

A common strategy:

~~~java
Path temporary = target.resolveSibling(
        target.getFileName() + ".tmp"
);

try {
    try (OutputStream output = Files.newOutputStream(temporary)) {
        mapper.writeValue(output, report);
    }

    Files.move(
            temporary,
            target,
            StandardCopyOption.REPLACE_EXISTING,
            StandardCopyOption.ATOMIC_MOVE
    );
} catch (Exception exception) {
    Files.deleteIfExists(temporary);
    throw exception;
}
~~~

In production systems, handle filesystems that do not support `ATOMIC_MOVE`, destination overwrite rules, and orphan cleanup if a process is killed. Place temp files on the same filesystem as the target so atomic moves succeed.

With `SequenceWriter`, move the file only after `writer` closes cleanly and all records are written.

### 19.2. HTTP Responses Cannot Easily Roll Back

Once bytes have been flushed to a client, the server cannot retract them. If response serialization fails mid-way, the connection may terminate with an incomplete body.

To minimize risk:
- Validate data before beginning to stream.
- Avoid late-failing steps once streaming starts if they can run beforehand.
- Use protocol-appropriate error handling.
- Never assume a fresh JSON error body can be written after the response commits.
- Ensure generators and streams clean up if clients disconnect.

## 20. Resources in CSV and Other Jackson Formats

Resource management principles are not limited to JSON.

`CsvMapper` and `YAMLMapper` use the same Jackson parser/generator and data-binding model. Multi-record read APIs return `MappingIterator`; multi-value write APIs use `SequenceWriter`.

CSV example:

~~~java
CsvMapper csvMapper = new CsvMapper();

try (MappingIterator<Person> iterator = csvMapper
        .readerFor(Person.class)
        .with(schema)
        .readValues(inputStream)) {

    while (iterator.hasNextValue()) {
        Person person = iterator.nextValue();
        importOne(person);
    }
}
~~~

YAML example:

~~~java
ObjectMapper yamlMapper = new ObjectMapper(new YAMLFactory());

try (JsonParser parser = yamlMapper.getFactory()
        .createParser(inputStream)) {

    Config config = yamlMapper.readValue(parser, Config.class);
}
~~~

In the YAML example, if you create the parser manually, assign one clear place responsible for closing the parser and source per configuration. Avoid closing both parser and stream across multiple layers without clear ownership.

Whether the format is JSON, CSV, or YAML, still test:
- Successful reads.
- Full reads and early stops.
- Parser/deserializer failures.
- Successful writes.
- Generator/serializer or output stream failures.
- Whether caller-owned streams remain open per contract.

## 21. Async and Non-Blocking Parsers: Cancellation Must Trigger Cleanup

Jackson Core provides non-blocking parser APIs for incrementally arriving data. In this mode, the parser asks for more input via a feeder before emitting subsequent tokens.

The lifecycle is more complex than blocking parsers:
- The application or framework manages the input feeder.
- The parser maintains buffers and token state.
- When a request cancels, feeding additional input must stop.
- The parser must close to release state and buffers.
- Underlying network sockets must be closed or cancelled by their owners.

Never assume `Thread.interrupt()` automatically closes parsers, feeders, or sockets. Wire cancellation into the framework or async task lifecycle.

Safe designs provide a single cleanup path, usually via `finally`, resource scopes, or framework cancellation hooks. Tests should simulate:
- Cancellation before the first token.
- Cancellation mid-object.
- Unexpected end of input.
- Parser errors.
- `close` invoked once per contract.

Exact APIs depend on the non-blocking parser kind and Jackson Core version; consult your version's APIs instead of applying blocking patterns blindly.

## 22. Never Close `ObjectMapper` After Each Operation

`ObjectMapper` is not a per-request I/O resource. Mappers are configured once and reused.

Do not instantiate and discard a mapper per operation:

~~~java
ObjectMapper mapper = new ObjectMapper();
return mapper.readValue(inputStream, Order.class);
~~~

`ObjectMapper` should not be treated like a parser or stream. Configure the mapper before sharing, then reuse `mapper`, `ObjectReader`, and `ObjectWriter`. Close parsers, generators, iterators, and streams per operation.

Separate clearly:
- **Shared configuration:** `ObjectMapper`, `JsonFactory`, modules, configured readers/writers.
- **Per-operation resources:** parsers, generators, iterators, sequence writers, streams, and I/O readers/writers.

## 23. Common Resource Management Mistakes

| Practice | Problem | Resolution |
|---|---|---|
| Not closing `MappingIterator` on `break` | Parser and source may remain open | Use `try-with-resources` |
| Creating `JsonParser` and returning early | Cleanup skipped | Place parser in a resource scope |
| Closing only stream, forgetting generator | Buffers and generator state unfinalized | Close generator/writer |
| Calling `flush` and forgetting `close` | Resources remain open | Use `try-with-resources` |
| Assuming cancellation closes blocking streams | Blocking I/O often ignores interrupts | Wire cancellation to owner and close resource |
| Letting Jackson close framework-owned streams | Breaks framework lifecycle | Disable `AUTO_CLOSE_SOURCE`/`TARGET` appropriately |
| Disabling auto-close without closing in caller | Stream leak | Document owner and close in owning layer |
| Swallowing exceptions | Processing and cleanup failures hidden | Preserve primary exception and suppressed list |
| Writing directly to target file then cancelling | Leaves partial file behind | Write to temp file and publish after success |
| Closing streams in multiple layers | Ambiguous ownership, potential double-close | Designate one owner |
| Discarding `ObjectMapper` per request | Confusing mapper with I/O resources | Reuse mapper; close per-operation resources |

## 24. Recommended Lifecycle Test Suite

A resource-management test suite should include at least these categories:

| Group | Required tests |
|---|---|
| Read success | Reads object properly and confirms source closes/stays open per config |
| Read failure | Invalid syntax or mistyped JSON still cleans up source |
| Read cancellation | Stopping `MappingIterator` early closes parser and source |
| Iterator failure | Mid-sequence record error still closes iterator |
| Write success | Writes output properly and handles target per ownership |
| Write failure | `OutputStream` or serializer error still cleans up generator/target |
| Write cancellation | Stopping `SequenceWriter` closes writer and handles partial output |
| Caller-owned stream | Jackson closes parser/generator without closing external source/target |
| Close failure | `close` error does not mask primary exception |
| Async cancellation | Parser/feeder/stream clean up when async task cancels |

Not every project needs tests for every stream type and format. Select tests matching how the application uses Jackson, especially cancellation and failure paths active in production.

## 25. Safe Coding and Testing Workflow

When adding a Jackson read/write operation:

1. Identify who creates and owns the source/target stream.
2. Choose the right direct overload: `InputStream`, `Reader`, `OutputStream`, or `Writer`.
3. When creating parsers/generators manually, wrap in `try-with-resources`.
4. When using `MappingIterator`/`SequenceWriter`, close them on completion or early exit.
5. Configure `AUTO_CLOSE_SOURCE` and `AUTO_CLOSE_TARGET` to match ownership.
6. Never assume cancellation automatically closes blocking resources.
7. When output requires atomicity, write to a temp file and publish after success.
8. Preserve primary exceptions and inspect suppressed exceptions when `close` fails.
9. Use close-tracking streams in tests.
10. Test success, early stop/cancellation, and failure.
11. Test both Jackson-owned and caller-owned stream modes if the application uses both.
12. Never instantiate a new `ObjectMapper` per operation just for lifecycle management.

## 26. Key Takeaways

- Parsers, generators, `MappingIterator`, and `SequenceWriter` must be closed according to lifecycle.
- Mappers are configured and reused; never close or discard `ObjectMapper` per request.
- `AUTO_CLOSE_SOURCE` controls whether parsers close their sources.
- `AUTO_CLOSE_TARGET` controls whether generators close their targets.
- `ObjectMapper.readValue(InputStream, Type)` and `writeValue(OutputStream, value)` manage internal parsers/generators; underlying streams may close per auto-close features.
- `MappingIterator` must close on early exit, cancellation, or error.
- `SequenceWriter` must close on completion, cancellation, or error.
- `try-with-resources` guarantees cleanup on success, exception, `return`, and `break`.
- Cancellation does not roll back written bytes; exported files can still contain partial data.
- Write to temporary files when only complete outputs should be published after success.
- When callers or frameworks own streams, disable the matching auto-close setting and let the owner close them.
- `try-with-resources` retains the body exception as primary and records `close` errors as suppressed.
- Use close-tracking test streams to verify real lifecycle behavior.
- Test success, cancellation/early stop, and failure independently.
- The same principles apply to Jackson CSV/YAML and non-blocking parsers/generators, though async lifecycles must coordinate with the host framework.

Proper resource management is more than calling `close()` at the end of a happy path. Applications must establish clear stream ownership, close parsers/iterators/generators/writers on every exit path, and test both cancellation and failure modes. When ownership is explicit and cleanup sits in `try-with-resources` or matching lifecycle scopes, Jackson I/O flows become predictable, avoid file/socket leaks, and prevent partial outputs from being mistaken for complete results.
