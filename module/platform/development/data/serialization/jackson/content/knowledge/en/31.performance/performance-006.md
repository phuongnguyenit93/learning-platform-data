# Reading or Writing Incrementally for Large Datasets

When an application must read or write hundreds of thousands or millions of JSON objects, calling `readValue()` for the entire list or `writeValueAsString()` for the full result can consume large amounts of memory. Jackson supports stream-based processing so parsers and generators work through data sequentially. An application can obtain one object, inspect it, process it, and move on to the next; when writing, it can emit each object to an output stream without constructing one giant JSON string.

Two concepts often loosely referred to as "chunking data" should be distinguished:

- **Format-level streaming:** Jackson reads tokens or objects from a continuous source and writes tokens/objects to a continuous stream.
- **Application-level batching:** the application groups a number of read objects into a small batch to validate, persist to a database, or call downstream services.

Both techniques can be combined. Streaming governs how data flows through the parser/generator; batching governs work size and application transactions.

This lesson focuses on Jackson Databind and Jackson Core: reading large JSON arrays with `MappingIterator` or `JsonParser`, processing incrementally, writing large arrays with `SequenceWriter`, using NDJSON when clear record boundaries are needed, managing errors and resources, and keeping memory predictable.

## 1. Why Should You Avoid Materializing the Entire Dataset?

Suppose an API returns a JSON array with millions of orders:

~~~json
[
  {"id":"ORD-1","amount":100.00},
  {"id":"ORD-2","amount":250.00},
  {"id":"ORD-3","amount":75.00}
]
~~~

The usual reading approach:

~~~java
List<Order> orders = mapper.readValue(
    input,
    new TypeReference<List<Order>>() {}
);

for (Order order : orders) {
    process(order);
}
~~~

This is convenient for small datasets. However, with very large files, the entire `List<Order>` and child objects remain on the heap until processing finishes. Memory grows with record count and data size.

Similarly, when writing:

~~~java
String json = mapper.writeValueAsString(orders);
output.write(json);
~~~

The application can hold both the object list and a huge JSON string simultaneously. With large data, additional memory copies may occur during encoding or byte conversion.

Key limitations:

- Heap grows with total record count.
- Risk of `OutOfMemoryError` when data exceeds available memory.
- Long wait time before processing the first record.
- Harder to control backpressure on databases or downstream services.
- A late error can fail the whole operation after considerable work has already been done.
- Creating a huge intermediate string increases allocation and garbage collection.

Streaming lets memory depend primarily on parser/generator buffers, the currently processed object, and the active batch rather than the entire dataset.

## 2. Streaming Differs from Splitting a JSON String into Segments

You cannot arbitrarily split a JSON document into byte chunks or character strings and call `readValue()` separately on each segment.

For example, the following JSON object:

~~~json
{
  "id": "ORD-1001",
  "description": "A long description",
  "items": [
    {"sku":"A","quantity":2},
    {"sku":"B","quantity":1}
  ]
}
~~~

If split between `"descrip"` and `"tion"` or inside an escape sequence, neither segment is valid JSON. The parser must maintain state across reads to handle incomplete tokens.

An `InputStream` naturally delivers data in small buffers. Jackson's parser manages buffers, tokens, and syntax state automatically while reading the stream. The application does not need to manually slice bytes at fixed sizes and parse each piece independently.

**Split only at defined structural or framing boundaries.** Examples:

- Direct elements inside a JSON array.
- One JSON value per line in NDJSON.
- Individual messages in a message broker.
- Records in a record-oriented format like CSV.

If an arbitrary JSON document must be transferred in chunks over a network, use a stateful parser or a dedicated framing protocol; never treat each byte chunk as an independent JSON document.

## 3. Choosing the Right Data Structure

There are three common forms when transferring multiple JSON objects.

### 3.1. A Single JSON Array

~~~json
[
  {"id":1,"name":"Lan"},
  {"id":2,"name":"Minh"},
  {"id":3,"name":"An"}
]
~~~

Advantages:

- A standard JSON document.
- Consumers clearly understand it is a collection.
- Elements can be read sequentially with Jackson.
- Well suited for REST APIs and JSON data-exchange files.

Limitation: the consumer must process elements inside the array; if the stream breaks midway, the document as a whole may be incomplete.

### 3.2. Multiple Sequential JSON Root Values

~~~text
{"id":1,"name":"Lan"}
{"id":2,"name":"Minh"}
{"id":3,"name":"An"}
~~~

Jackson can read a sequence of multiple root values via sequence-reading APIs. However, concatenated root values do not form a single standard JSON document per normal JSON syntax. Both sides must agree on framing and separators.

### 3.3. NDJSON / JSON Lines

~~~text
{"id":1,"name":"Lan"}
{"id":2,"name":"Minh"}
{"id":3,"name":"An"}
~~~

NDJSON specifies that each line holds one complete JSON text. This is a useful framing format for logs, event streams, and large files:

- Each line can be processed independently.
- Easy to append records.
- A malformed record can be pinpointed by line number.
- Consumers can read sequentially without waiting for the closing bracket of a massive array.

NDJSON is its own data-transfer convention; do not confuse it with a pretty-printed multi-line JSON array. Publish the format, encoding, and blank-line policy for producers and consumers.

## 4. Preparing Java Types and ObjectMapper

Example using a simple DTO:

~~~java
import java.math.BigDecimal;

public class Order {
    private String id;
    private BigDecimal amount;

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
~~~

Create `ObjectMapper` and reader/writer once:

~~~java
ObjectMapper mapper = new ObjectMapper();

ObjectReader orderReader = mapper.readerFor(Order.class);
ObjectWriter orderWriter = mapper.writerFor(Order.class);
~~~

`ObjectReader` and `ObjectWriter` are immutable, reusable configuration objects. The mapper should be fully configured before sharing across threads. Do not toggle features or register modules on a mapper in concurrent use.

If DTOs need Java Time, custom serializers, or other modules, register them on the mapper used for the read/write flow before creating readers/writers.

## 5. Reading a Large JSON Array with MappingIterator

`MappingIterator<T>` is a convenient API when reading multiple objects of the same type from a source. For a JSON array, you can use `ObjectReader.readValues()`:

~~~java
ObjectReader reader = mapper.readerFor(Order.class);

try (MappingIterator<Order> orders = reader.readValues(input)) {
    while (orders.hasNextValue()) {
        Order order = orders.nextValue();
        process(order);
    }
}
~~~

When the parser encounters a root-level array, the iterator traverses its elements. Each `nextValue()` call maps one element to `Order`. The application does not need to build a `List<Order>` holding the entire array.

When reading from a file:

~~~java
try (InputStream input = Files.newInputStream(path);
     MappingIterator<Order> orders = reader.readValues(input)) {

    while (orders.hasNextValue()) {
        process(orders.nextValue());
    }
}
~~~

`MappingIterator` can manage the parser created by the reader. Closing the iterator is important to release the parser and related resources. If the input stream is owned by the application, you can close both the source and iterator in the same try-with-resources; closing standard streams twice is usually safe, though ownership should be explicitly defined in application abstractions.

Do not call `readAll()` when streaming is the goal, as that method reads remaining items into a collection.

## 6. Reading a JSON Array at Token Level with JsonParser

When explicit control over document structure is required, use Jackson Core directly. `JsonParser` reads tokens sequentially:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
    JsonToken first = parser.nextToken();

    if (first != JsonToken.START_ARRAY) {
        throw new InvalidDataException("Expected a JSON array");
    }

    while (parser.nextToken() != JsonToken.END_ARRAY) {
        if (parser.currentToken() == null) {
            throw new InvalidDataException("Unexpected end of JSON array");
        }

        if (parser.currentToken() != JsonToken.START_OBJECT) {
            throw new InvalidDataException("Expected an order object");
        }

        Order order = mapper.readValue(parser, Order.class);
        process(order);
    }

    if (parser.nextToken() != null) {
        throw new InvalidDataException("Unexpected content after array");
    }
}
~~~

This is useful when:

- You must verify the root is an array.
- You need to inspect tokens or the structure of each element.
- You need to skip an unneeded branch via `skipChildren()`.
- You need to read a large envelope while processing only one section.
- You want to track progress or apply custom logic on specific tokens.

When `mapper.readValue(parser, Order.class)` is invoked at `START_OBJECT`, Jackson reads the current object. The parser rests at the end of that object; the loop calls `nextToken()` to advance to the next element.

Do not call `readValue()` for the whole root array while also manually iterating tokens. Pick one clear reading strategy to avoid consuming the same tokens twice.

## 7. Reading a Large Envelope and Processing Only One Nested Array

Many APIs wrap data inside metadata instead of returning a bare array:

~~~json
{
  "exportId": "EXP-2026-001",
  "createdAt": "2026-11-12T08:00:00Z",
  "orders": [
    {"id":"ORD-1","amount":100.00},
    {"id":"ORD-2","amount":250.00}
  ],
  "summary": {
    "count": 2
  }
}
~~~

If the whole envelope is mapped to a DTO containing `List<Order>`, the entire list is still materialized. You can traverse tokens and bind only each element of `orders`:

~~~java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new InvalidDataException("Expected an object envelope");
    }

    while (parser.nextToken() != JsonToken.END_OBJECT) {
        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if ("orders".equals(fieldName)
                && valueToken == JsonToken.START_ARRAY) {

            while (parser.nextToken() != JsonToken.END_ARRAY) {
                Order order = mapper.readValue(parser, Order.class);
                process(order);
            }

        } else {
            parser.skipChildren();
        }
    }
}
~~~

This snippet illustrates reading only the `orders` array; in a real application, handle retained metadata fields, duplicate field names, required fields, and missing `orders`. `skipChildren()` skips the entire current child object/array without constructing an object tree for it.

If metadata appearing after `orders` must be read, store only the small required values or continue advancing the parser to the end of the envelope. Do not retain the whole JSON tree when memory efficiency is the goal.

## 8. Processing in Small Batches

Streaming fetches objects one at a time; batching groups a set of objects to process together. For instance, a database may be more efficient writing 500 records at once:

~~~java
private static final int BATCH_SIZE = 500;

List<Order> batch = new ArrayList<>(BATCH_SIZE);

try (MappingIterator<Order> orders = reader.readValues(input)) {
    while (orders.hasNextValue()) {
        Order order = orders.nextValue();
        validate(order);
        batch.add(order);

        if (batch.size() == BATCH_SIZE) {
            orderService.saveBatch(List.copyOf(batch));
            batch.clear();
        }
    }

    if (!batch.isEmpty()) {
        orderService.saveBatch(List.copyOf(batch));
    }
}
~~~

Application memory now stays close to batch size plus parser buffers and active objects, rather than total record count. If `saveBatch()` retains references or processes asynchronously, pass a snapshot like `List.copyOf(batch)` so `batch.clear()` does not mutate data downstream is using.

Batch size should be tuned based on:

- Average size of one object.
- Database parameter or packet limits.
- Transaction duration.
- Downstream service throughput.
- Heap and garbage collection.
- Error tolerance and retry capability.

There is no universal batch size for all applications. Start with a moderate value, measure latency, throughput, and memory, and adjust.

## 9. Create Backpressure Instead of Unbounded Queueing

A common mistake is reading very fast and pushing every record into an unbounded queue or list of futures. Even with a streaming parser, the application can run out of memory as the queue grows indefinitely.

Unsafe example:

~~~java
while (orders.hasNextValue()) {
    Order order = orders.nextValue();
    futures.add(CompletableFuture.runAsync(
        () -> process(order),
        executor
    ));
}
~~~

If the producer outpaces the consumer, pending tasks grow with total record count. This turns the pipeline into indirect materialization.

Ways to control this:

- Process synchronously record by record if throughput is sufficient.
- Use a bounded-capacity queue.
- Block the producer or pause reading when the queue is full.
- Allow only a fixed number of in-flight tasks.
- Wait for one batch to finish before reading the next batch.
- Use reactive framework backpressure if the entire pipeline supports it.

A bounded queue model:

~~~java
BlockingQueue<Order> queue = new ArrayBlockingQueue<>(1_000);
~~~

When the queue is full, `put()` waits for consumers to drain elements. Reading speed is thus throttled to processing speed. Establish shutdown, cancellation, and error propagation policies between producer and consumer so threads do not hang.

## 10. Reading NDJSON Line by Line

If the input format is NDJSON, each line holds an independent JSON object. You can read line by line and bind each object:

~~~java
try (BufferedReader lines = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8)) {

    String line;
    long lineNumber = 0;

    while ((line = lines.readLine()) != null) {
        lineNumber++;

        if (line.isBlank()) {
            continue; // Only if the contract allows blank lines.
        }

        Order order;
        try {
            order = mapper.readValue(line, Order.class);
        } catch (JsonProcessingException exception) {
            throw new InvalidNdjsonRecordException(
                lineNumber,
                exception
            );
        }

        process(order);
    }
}
~~~

This approach is valid only when the file strictly follows NDJSON. Never use `readLine()` to read a multi-line formatted JSON array, because one physical line may only be a fragment of an object.

NDJSON forbids raw unescaped newlines inside string values within a record's JSON text. Newlines inside strings must be escaped as `\n`, allowing physical newlines to act as record delimiters.

If a file may contain extremely long lines, bound record length. `readLine()` can allocate a large string matching the whole line; per-record streaming does not stop a single huge record from consuming substantial memory.

## 11. Reading Multiple Root Values with MappingIterator

Some streams use multiple sequential JSON root values instead of an array:

~~~text
{"id":"ORD-1","amount":100.00}
{"id":"ORD-2","amount":250.00}
{"id":"ORD-3","amount":75.00}
~~~

You can use `readValues()` to read the sequence:

~~~java
try (MappingIterator<Order> orders = reader.readValues(input)) {
    while (orders.hasNextValue()) {
        process(orders.nextValue());
    }
}
~~~

In this case, each root value is a separate JSON object. Agree with the producer on record separation, whitespace handling, mid-sequence errors, and the fact that a single stream contains multiple root values.

If the format is NDJSON, line-based reading often makes framing and error reporting clearer. If it is a JSON sequence per a custom protocol, use an appropriate parser/reader and document the exact format.

Do not send multiple root JSON values and call `readValue()` once as if they were a JSON array. Standard `readValue()` reads one root value; `readValues()` is designed for sequences.

## 12. Writing a Large JSON Array with SequenceWriter

When writing a large collection, use `SequenceWriter` to emit objects one by one into a JSON array:

~~~java
ObjectWriter writer = mapper.writerFor(Order.class);

try (SequenceWriter sequence = writer.writeValuesAsArray(output)) {
    for (Order order : source) {
        sequence.write(order);
    }
}
~~~

`writeValuesAsArray()` creates a sequence writer with an array wrapper. Jackson writes the opening bracket, each `write()` emits an element, and closing the writer completes the array.

If data comes from a database, there is no need to load everything into a `List`:

~~~java
try (Writer output = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8);
     SequenceWriter sequence = mapper
        .writerFor(Order.class)
        .writeValuesAsArray(output);
     Stream<Order> source = repository.streamOrders()) {

    Iterator<Order> iterator = source.iterator();

    while (iterator.hasNext()) {
        sequence.write(iterator.next());
    }
}
~~~

A stream from a repository must be consumed while the transaction/session remains open. Do not return a stream outside the transaction and start writing the file afterward if the cursor depends on the session.

`SequenceWriter` can target `OutputStream`, `Writer`, or `JsonGenerator`. Choose the overload fitting your application's encoding and stream ownership.

## 13. Writing NDJSON or Root Sequences

If the consumer expects one JSON object per line, configure the root value separator as a newline:

~~~java
ObjectWriter ndjsonWriter = mapper.writerFor(Order.class)
    .withRootValueSeparator("\n");

try (SequenceWriter sequence = ndjsonWriter.writeValues(output)) {
    for (Order order : source) {
        sequence.write(order);
    }
}
~~~

This emits a root sequence with a newline separator. An NDJSON contract should also specify encoding, blank-line handling, malformed records, and trailing newline behavior. Verify actual output using the consumer's NDJSON parser.

Use `writeValuesAsArray()` when output must be a JSON array; use `writeValues()` with an appropriate separator when output is a sequence of root values. Do not confuse the two formats as their framing differs.

## 14. Writing by Batch and Flushing

You can write a batch, flush output, and then fetch the next batch:

~~~java
try (SequenceWriter sequence = mapper
        .writerFor(Order.class)
        .writeValuesAsArray(output)) {

    while (true) {
        List<Order> batch = repository.fetchPage(page++, 500);
        if (batch.isEmpty()) {
            break;
        }

        for (Order order : batch) {
            sequence.write(order);
        }

        sequence.flush();
    }
}
~~~

Flushing pushes buffered writer data to the underlying stream according to the contract of the involved layers. It does not necessarily mean data is durably persisted to disk or already received and processed by the consumer.

For files, `flush()` does not replace closing the stream and checking close errors. For HTTP responses, flushing can send bytes to the client; once the response has started, the application usually cannot change the status code to report errors as it could before sending the body.

Flushing too frequently can reduce throughput by increasing system write calls. Flush by batch or latency requirements, not necessarily after every single object.

## 15. Incremental Reading/Writing Does Not Automatically Make Transactions Safe

Streaming and batching govern how data moves through memory. They do not automatically govern database transactions or file atomicity.

For example, importing 1 million records in batches of 500:

- Batch 1 may have committed.
- Batch 2 may have committed.
- Record 1,234 fails.
- The import stops.

The database now contains partial data. Choose a policy:

- Entire file must succeed or roll back.
- Allow per-batch commits and report partial success.
- Write to a staging table and validate everything before publishing.
- Use job IDs, checkpoints, and idempotency to resume.
- Write an error report and let users fix and resubmit.

A single long-running transaction for an entire file can hold locks long, bloat undo logs, and pressure the database. Staging is often helpful when the entire file must be validated before altering primary data.

## 16. Mid-Stream Parse Errors and Partial Output

When reading a large array, the parser may fail midway due to malformed JSON or an unmappable object. Earlier objects may already have been processed.

When writing, an I/O error can occur after part of the JSON has already been emitted. If output is a file, the target file may contain incomplete JSON. If output is an HTTP response, bytes already sent cannot be recalled.

Strategies:

### For File Exports

1. Write to a temporary file, e.g., `export.json.part`.
2. Close `SequenceWriter` and stream to finalize JSON and catch close errors.
3. Only upon success, rename/move to the official target name.
4. On failure, delete the temporary file per cleanup policy.
5. Use `ATOMIC_MOVE` when the filesystem supports it, with an intentional fallback when unsupported.

### For HTTP Responses

- Validate and prepare metadata before sending the body.
- If atomicity is required, write to a temporary file/object storage first and return a link.
- If streaming directly, accept that a mid-body error may deliver a truncated response to the client.
- Provide a checksum, content length if known upfront, or a protocol completion status so clients detect incomplete output.

### For Messages/Events

- Use messages with clear record boundaries and acknowledgements.
- Design idempotent consumers so retries do not create duplicate side effects.
- Do not ack a message before its data has been processed successfully per broker semantics.

## 17. Skipping Unneeded Branches with `skipChildren`

When reading large JSON, only certain fields may be needed. `JsonParser.skipChildren()` skips an entire child object or array without building a `JsonNode` tree for that branch.

Example needing only `orders` and skipping `debugMetadata`:

~~~java
while (parser.nextToken() != JsonToken.END_OBJECT) {
    String field = parser.currentName();
    JsonToken valueToken = parser.nextToken();

    if ("orders".equals(field)
            && valueToken == JsonToken.START_ARRAY) {
        readOrders(parser);
    } else {
        parser.skipChildren();
    }
}
~~~

For scalars, `skipChildren()` does not need to descend; for objects/arrays, the parser consumes tokens up to the matching closing token. After skipping, the loop continues at the next field.

Do not call `readTree()` on a huge branch if random access across that entire branch is unnecessary. `JsonNode` creates an object graph and can negate streaming benefits.

## 18. Choosing Chunk Size

Too small a chunk size increases database, RPC, or commit calls. Too large a chunk size increases heap usage, latency, and retry cost.

Start with a small-to-medium size, such as 100–1,000 records, and measure on real data. Factors:

| Factor | Impact as Batch Grows |
|---|---|
| Heap | Increases with number of objects in batch |
| DB throughput | May rise due to fewer round trips |
| Transaction duration | Usually longer |
| First-record latency | May rise if waiting to fill the batch |
| Retry cost | May rise if a batch fails |
| Downstream pressure | Increases if consumer cannot keep up |
| Request/message size | May hit system limits |

The final batch may be smaller than the standard batch. Do not pad or wait to fill a full batch if latency matters or the file ends early.

If record sizes vary dramatically, record count is an imperfect memory metric. You may need to cap total bytes or estimated batch weight.

## 19. Managing InputStream, JsonParser, and OutputStream

Streaming extends resource lifetime. Use try-with-resources to close resources promptly:

~~~java
try (InputStream input = Files.newInputStream(path);
     JsonParser parser = mapper.getFactory().createParser(input)) {

    // Parse sequentially.
}
~~~

When using `MappingIterator`, close the iterator when done:

~~~java
try (InputStream input = Files.newInputStream(path);
     MappingIterator<Order> iterator = reader.readValues(input)) {

    while (iterator.hasNextValue()) {
        process(iterator.nextValue());
    }
}
~~~

When writing:

~~~java
try (OutputStream output = Files.newOutputStream(path);
     SequenceWriter sequence = mapper.writerFor(Order.class)
         .writeValuesAsArray(output)) {

    for (Order order : source) {
        sequence.write(order);
    }
}
~~~

Understand resource ownership: Jackson may close parsers/generators or target streams depending on auto-close settings. Closing both wrappers and outer sources in try-with-resources is normally safe for standard streams, though custom abstractions must clearly specify who owns and closes each resource.

Never keep a parser or generator open across multiple requests when bound to a specific stream. Mappers/readers/writers are reusable; parsers/generators normally belong to a single processing run.

## 20. Compressing Data While Streaming

You can combine Jackson with gzip to reduce transfer or storage size:

~~~java
try (OutputStream file = Files.newOutputStream(path);
     GZIPOutputStream gzip = new GZIPOutputStream(file);
     SequenceWriter sequence = mapper.writerFor(Order.class)
         .writeValuesAsArray(gzip)) {

    for (Order order : source) {
        sequence.write(order);
    }
}
~~~

When reading:

~~~java
try (InputStream file = Files.newInputStream(path);
     GZIPInputStream gzip = new GZIPInputStream(file);
     MappingIterator<Order> orders = reader.readValues(gzip)) {

    while (orders.hasNextValue()) {
        process(orders.nextValue());
    }
}
~~~

Compression reduces transferred/stored bytes at a CPU cost. Enforce limits on decompressed size to prevent small compressed payloads from expanding into huge data. Measure end-to-end throughput rather than just comparing file sizes.

## 21. Async/Non-Blocking Parsing When Input Arrives Buffer by Buffer

In most applications, blocking `InputStream` or `Reader` is sufficient. Jackson Core also offers a non-blocking parser when bytes arrive buffer by buffer via a network event loop.

A non-blocking parser can return `NOT_AVAILABLE` when insufficient data has arrived. The producer feeds more bytes via a feeder and resumes parsing. Conceptual flow:

~~~text
Network buffer
     |
     v
ByteArrayFeeder.feedInput(...)
     |
     v
Non-blocking JsonParser
     |
     +--> token available --> consume token
     |
     +--> NOT_AVAILABLE --> wait for more bytes
     |
     v
endOfInput()
~~~

Exact APIs depend on Jackson Core version and feeder type, such as `ByteArrayFeeder` or `ByteBufferFeeder`. Non-blocking parsing does not mean the application can ignore partial token state; retain parser state and feed only valid buffer slices.

Do not pick a non-blocking parser just because a file is large. Blocking streaming with `InputStream` is usually simpler. Non-blocking is useful when integrating directly with an event loop or network framework where thread blocking must be avoided.

## 22. Size Limits and Resource Protection

Streaming avoids holding the whole document on the heap, yet does not automatically protect against oversized payloads or malicious structures.

Consider:

- Request/file byte limit.
- Nesting depth limit.
- String/number length limits.
- Array element count limit.
- Processing time limit.
- Concurrent job limit.
- Batch and queue limits.
- Decompressed size limit.
- Limit on logged errors.

Recent Jackson Core versions provide `StreamReadConstraints` to cap characteristics such as nesting depth, string length, and number length. APIs and defaults vary by version; configure based on your actual dependency and still enforce limits at the HTTP/file-upload layer.

Do not log entire large payloads on parse errors. Log request ID, record index, parser location, and controlled metadata. Payloads may contain personal or secret data.

## 23. Testing Streaming

Test reading multiple objects in an array:

~~~java
@Test
void readsLargeArrayIncrementally() throws Exception {
    String json = """
        [
          {"id":"ORD-1","amount":100.00},
          {"id":"ORD-2","amount":250.00}
        ]
        """;

    ObjectReader reader = mapper.readerFor(Order.class);
    List<String> ids = new ArrayList<>();

    try (MappingIterator<Order> orders =
            reader.readValues(new StringReader(json))) {
        while (orders.hasNextValue()) {
            ids.add(orders.nextValue().getId());
        }
    }

    assertEquals(List.of("ORD-1", "ORD-2"), ids);
}
~~~

Test writing multiple objects as an array:

~~~java
@Test
void writesSequenceAsJsonArray() throws Exception {
    StringWriter output = new StringWriter();

    try (SequenceWriter sequence = mapper
            .writerFor(Order.class)
            .writeValuesAsArray(output)) {
        sequence.write(new Order("ORD-1", new BigDecimal("100.00")));
        sequence.write(new Order("ORD-2", new BigDecimal("250.00")));
    }

    JsonNode root = mapper.readTree(output.toString());

    assertTrue(root.isArray());
    assertEquals(2, root.size());
    assertEquals("ORD-1", root.get(0).get("id").asText());
}
~~~

Beyond basic tests, include tests for:

- Empty arrays.
- Non-array roots when the contract requires an array.
- JSON truncated mid-object.
- An unmappable object.
- A very long field or excessive nesting.
- Mid-stream I/O errors.
- Final batch having fewer records than batch size.
- Slow downstream causing the queue to reach capacity.
- Writer failing before completing the array.
- Temporary files not being published when export fails.
- NDJSON with blank lines or a malformed record.
- Broken gzip streams or decompressed size exceeding limits.

To confirm memory stays bounded, run integration/performance tests with large datasets and measure heap/GC. Small unit tests only verify API behavior; they do not prove production throughput or memory consumption.

## 24. Measuring Performance Properly

When comparing full-document reads against streaming, measure:

- Completion time.
- Time to first record.
- Peak heap and allocation rate.
- Garbage collection pauses.
- Record/second throughput.
- Batch and downstream latency.
- Input/output size.
- CPU cost if compression is used.

Streaming typically lowers peak memory, yet is not guaranteed faster in every scenario. If downstream is slow, overall throughput remains downstream-bound. If per-record processing calls the database individually, batching may yield larger gains than parser streaming itself.

Benchmark with representative data: field sizes, field counts, nested structures, error rates, and downstream speeds close to production. Avoid drawing conclusions from a small file sitting completely in cache.

## 25. Common Mistakes

### Reading the Entire Array into a `List`

This keeps all objects on the heap. Use `MappingIterator` or `JsonParser` to process sequentially.

### Slicing JSON by Fixed Byte Counts

Cuts may fall mid-token, mid-escape, or mid-object. Let Jackson manage buffers and parser state.

### Calling `readAll()` and Calling It Streaming

`readAll()` materializes all remaining items. Iterate the iterator directly.

### Using `readLine()` for Multi-Line JSON Arrays

One physical line is not one JSON value. Use line framing only when input is genuinely NDJSON.

### Using Unbounded Queues or Futures

The parser streams, yet pending tasks grow indefinitely. Use bounded queues and cap in-flight tasks.

### Building a Large JSON String Before Sending

`writeValueAsString()` allocates a large copy of the data. Write directly using `SequenceWriter` or `JsonGenerator`.

### Assuming a Batch Is a Transaction

A batch is merely a unit of work. Define commit, rollback, partial success, and idempotency separately.

### Flushing After Every Object

This can degrade throughput. Flush by batch or latency requirements.

### Failing to Handle Incomplete Output

Mid-stream errors can leave a JSON array without a closing bracket. Use temporary files or a protocol with completion status.

### Storing All Errors in Memory

An error list can become a new source of heap growth. Write to an error sink or cap retained error count.

### Assuming Streaming Caps Individual Object Size

A single record can still be huge. Configure parser constraints and input limits.

### Picking a Non-Blocking Parser Prematurely

The API is more complex and requires buffer-state management. Use it only when a network/event-loop architecture demands it.

## 26. Workflow for Designing Incremental Read/Write Flows

1. Identify the framing format: JSON array, root sequence, NDJSON, or discrete messages.
2. Determine whether data can be processed independently per object.
3. Choose `MappingIterator` for simple sequences or `JsonParser` when token control is needed.
4. Never slice raw JSON into independent segments by byte offset.
5. Use a reusable `ObjectReader` for the record type.
6. Validate objects immediately after parsing.
7. Group bounded batches if downstream benefits from bulk processing.
8. Apply backpressure via synchronous processing, bounded queues, or in-flight task limits.
9. Write output with `SequenceWriter` or `JsonGenerator` instead of building a full string.
10. Pick an array wrapper or root separator matching consumer contracts.
11. Define partial failure, retries, transactions, and idempotency.
12. Close parsers, iterators, writers, and streams according to ownership.
13. Use temporary files if output must only become visible upon completion.
14. Enforce limits on file size, fields, nesting, batch, queue, concurrency, and time.
15. Measure heap, throughput, latency, and GC using representative data.

## 27. Quick Reference Table

| Need | Approach |
|---|---|
| Reading a JSON array of many objects | `ObjectReader.readValues(...)` |
| Iterating object by object | `MappingIterator<T>` |
| Controlling tokens and root structure | `JsonParser` |
| Skipping child objects/arrays | `JsonParser.skipChildren()` |
| Avoiding materializing the full array | Do not call `readAll()` |
| Grouping records for processing | Bounded-size batch |
| Throttling producer/consumer | Bounded queue or backpressure |
| Writing a large JSON array | `ObjectWriter.writeValuesAsArray(...)` |
| Writing a root sequence | `ObjectWriter.writeValues(...)` with explicit separator |
| Writing data from a database | Cursor/stream/page, do not load a full `List` |
| Publishing a file only when complete | Temp file then move/rename |
| Sending JSON as independent records | NDJSON or message framing |
| Receiving async buffer-by-buffer data | Non-blocking parser and feeder |
| Protecting the parser | Byte, nesting, string, number, and time limits |
| Verifying performance | Benchmark heap, GC, throughput, and latency |

## 28. Conclusion

Incremental reading and writing is a way to structure data flows so an application does not have to hold an entire collection of objects or an entire JSON string in memory. In Jackson, `MappingIterator` reads values sequentially, `JsonParser` provides token-level control, and `SequenceWriter` writes multiple objects into a JSON array or root sequence. Application-level batching bounds work per step; bounded queues and backpressure stop producers from building unbounded backlogs when consumers are slow.

Choose framing matching the consumer, let the parser manage tokens rather than slicing JSON by bytes, and clearly define mid-stream error handling, transactions, retries, and partial output. Streaming lowers peak memory, yet does not replace per-record size limits, parser constraints, batch sizing, and concurrency control. Measure heap, throughput, latency, and garbage collection on representative data to pick settings suited to your real workload.
