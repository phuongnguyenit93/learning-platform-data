# Processing Large JSON Files Record-by-Record with Bounded Memory

## 1. Why Should You Avoid Loading an Entire File into the Heap?

A simple way to read JSON is to deserialize the entire document into a `List` or `JsonNode`:

~~~java
List<Event> events = mapper.readValue(
        input,
        new TypeReference<List<Event>>() {}
);

for (Event event : events) {
    process(event);
}
~~~

This is easy to write and works well for small payloads. However, when a file contains millions of records, the entire object graph is created and held in memory simultaneously. The heap must have enough room for:

- Buffers reading the data.
- The list holding all elements.
- Every `Event` object and its child objects.
- Strings, collections, and byte arrays inside each record.
- Intermediate objects created by validation or transformation.
- Buffers or queues for the next processing step.

A 500 MB JSON file does not necessarily require only 500 MB of heap. Java objects usually consume more memory than text JSON because of object headers, references, collection capacities, and string backing data. A payload with many small fields can generate an enormous number of objects.

**Record-by-record streaming** keeps only a single record or a small batch in memory at a time. Once a record is processed and no references remain, it becomes eligible for garbage collection.

Streaming does not make memory usage zero. It bounds the amount of data held concurrently. If a single record is huge, or the application retains every processed result, memory can still grow high.

## 2. Choose Input Structures with Clear Record Boundaries

Before writing a parser, determine which framing style the file uses.

### JSON Array Containing Multiple Records

~~~json
[
  {"id": 1, "type": "created"},
  {"id": 2, "type": "updated"},
  {"id": 3, "type": "deleted"}
]
~~~

The entire array is a single JSON document. Jackson can iterate element by element using `JsonParser`. Each element can be deserialized into a POJO and processed immediately.

### NDJSON: Each Line Is One JSON Document

~~~text
{"id":1,"type":"created"}
{"id":2,"type":"updated"}
{"id":3,"type":"deleted"}
~~~

NDJSON (Newline Delimited JSON) places one JSON value per line. Each line can be parsed independently, making it easier to isolate a malformed line than in a large JSON array.

Producers must obey the convention: each record sits on one physical line; newlines inside strings must be escaped. A pretty-printed multi-line JSON object is not a valid NDJSON record.

### Multiple Sequential JSON Values

Some streams contain consecutive JSON values separated by whitespace:

~~~text
{"id":1} {"id":2} {"id":3}
~~~

Jackson can read sequential root values using a parser. However, if one value has invalid syntax, locating the boundary of the next value is not automatically safe. An explicit framing protocol is required if recovery after syntax errors is desired.

| Structure | Record Boundary | Malformed Record Isolation |
|---|---|---|
| JSON array | Array element | Good for post-parse validation errors; syntax errors usually stop the document |
| NDJSON | Physical line | Can skip a bad line and continue to the next |
| Sequential JSON values | Parser token/whitespace | Depends on full parsing of each value and framing |

## 3. Role of the Jackson Streaming API

Jackson Core provides `JsonParser` to read tokens sequentially instead of constructing an entire JSON tree. Common tokens include:

| Token | Meaning |
|---|---|
| `START_ARRAY` / `END_ARRAY` | Start/end of an array |
| `START_OBJECT` / `END_OBJECT` | Start/end of an object |
| `FIELD_NAME` | Property name in an object |
| `VALUE_STRING` | String value |
| `VALUE_NUMBER_INT` | Integer number |
| `VALUE_NUMBER_FLOAT` | Decimal number |
| `VALUE_TRUE` / `VALUE_FALSE` | Boolean |
| `VALUE_NULL` | Null |

The parser maintains its current position in the document. The application calls `nextToken()` to advance to the next token and deserializes only the values it needs.

When reading a record into a POJO, you can combine the Streaming API with Databind:

~~~java
Event event = mapper.readValue(parser, Event.class);
~~~

If the parser is positioned at the start token of a record, `ObjectMapper` reads that value into `Event`. Upon completion, the parser sits at the end of the value just read; the loop calls `nextToken()` again to reach the next element.

## 4. Prepare a Shared `ObjectMapper`

Never create an `ObjectMapper` per record. The mapper caches serializers/deserializers and should be configured once and reused:

~~~java
private static final ObjectMapper MAPPER =
        JsonMapper.builder().build();
~~~

In a framework-managed application, inject the pre-configured mapper. Do not instantiate a default mapper if production uses custom modules, naming strategies, mix-ins, or coercion policies.

A configured `ObjectMapper` can be shared across multiple threads. However, a specific `JsonParser` instance should only be used by one thread at a time. Never share a parser across multiple workers.

## 5. Reading a JSON Array Record-by-Record

Example `records.json` file containing an array of `Event` objects. Read each object and process it immediately:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.nio.file.Path;

public class LargeArrayReader {
    private final ObjectMapper mapper;

    public LargeArrayReader(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public void process(Path path) throws IOException {
        try (JsonParser parser =
                     mapper.getFactory().createParser(path.toFile())) {

            if (parser.nextToken() != JsonToken.START_ARRAY) {
                throw new IOException("Expected a top-level JSON array");
            }

            long recordNumber = 0;
            JsonToken token;

            while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
                if (token == null) {
                    throw new IOException("Unexpected end of JSON array");
                }

                Event event = mapper.readValue(parser, Event.class);
                recordNumber++;
                processOne(event, recordNumber);
            }

            if (parser.nextToken() != null) {
                throw new IOException(
                        "Unexpected content after the top-level array"
                );
            }
        }
    }

    private void processOne(Event event, long recordNumber) {
        // Validate, transform and persist one record.
    }
}
~~~

The loop holds only the current `Event` and whatever data `processOne` uses. Once processing finishes and no references remain, the record becomes eligible for garbage collection in subsequent GC cycles.

This code assumes every array element is an object compatible with `Event`. If elements can be scalars, nested arrays, or `null`, define the contract and inspect tokens before deserializing.

## 6. Understanding Exact Parser Position After Deserialization

When the parser is at `START_OBJECT`, calling:

~~~java
Event event = mapper.readValue(parser, Event.class);
~~~

reads the entire object, including nested child objects and child arrays. The parser finishes at the record's `END_OBJECT` token. The next `nextToken()` call advances to the following element or `END_ARRAY`.

Do not call `nextToken()` an extra time right after `readValue()` before processing the record without understanding parser state. Advancing past a token can skip the next element.

If using `readTree(parser)`, the same principle applies: Jackson reads one complete JSON value into `JsonNode` and leaves the parser at the end of that value. Tree nodes should only be retained for the processing scope of a single record.

## 7. Isolating Per-Record Mapping and Validation Errors

Two error types must be distinguished:

- **JSON syntax errors:** the parser cannot read tokens or safely determine the boundary of the next record.
- **Mapping/validation errors:** the JSON record parsed completely, yet does not match the DTO or violates business rules.

With a standard JSON array, do not catch every `JsonProcessingException` and continue. If mapping fails mid-object, the parser may not be at the end of the record; calling `nextToken()` may resume from an unsafe position.

To isolate per-record mapping errors, you can first parse each element into a `JsonNode`, then convert the node into a POJO:

~~~java
JsonNode rawRecord = mapper.readTree(parser);

try {
    Event event = mapper.treeToValue(rawRecord, Event.class);
    validate(event);
    processOne(event);
} catch (JsonProcessingException | InvalidRecordException error) {
    quarantine(rawRecord, error);
}
~~~

Here `readTree(parser)` must finish successfully before mapping/validation runs. Syntax errors in `readTree` still stop the document. If `treeToValue` or validation fails, the parser has already consumed the entire record and can safely continue to subsequent elements.

The trade-off is a temporary `JsonNode` tree per record, meaning peak memory is bounded by the largest single record rather than the entire file. If a single record itself is huge, deeper streaming is needed instead of building a tree.

## 8. NDJSON: Processing Each Line Independently

With NDJSON, you can use `BufferedReader` to fetch one line, parse it, and process it before reading the next line:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class NdjsonReader {
    private final ObjectMapper mapper;

    public NdjsonReader(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public void process(Path path) throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            String line;
            long lineNumber = 0;

            while ((line = reader.readLine()) != null) {
                lineNumber++;

                if (line.isBlank()) {
                    continue;
                }

                try {
                    Event event = mapper.readValue(line, Event.class);
                    validate(event);
                    processOne(event);
                } catch (JsonProcessingException
                         | InvalidRecordException error) {
                    quarantineLine(lineNumber, line, error);
                }
            }
        }
    }

    private void validate(Event event) {
        // Domain validation.
    }

    private void processOne(Event event) {
        // Handle one event.
    }

    private void quarantineLine(
            long lineNumber,
            String rawLine,
            Exception error
    ) {
        // Persist safely with a size and retention limit.
    }
}
~~~

Each line gets a fresh parser inside `readValue(String, ...)`. If one line has invalid syntax, its parser terminates with an exception; the next line still has an independent boundary.

`BufferedReader.readLine()` still allocates a `String` for the entire line. Therefore, memory is bounded by the longest line rather than automatically capped. If individual records can be huge or input is untrusted, bound record lengths or use appropriate framing/streaming.

Never use `Files.readAllLines()` for large files because it loads every line into a `List`.

## 9. Deeper Streaming When a Record Has a Very Large Array

Reading record-by-record is insufficient if one record contains an enormous collection:

~~~json
{
  "batchId": "B-100",
  "events": [
    {"id": 1},
    {"id": 2},
    {"id": 3}
  ]
}
~~~

If `events` contains millions of elements, deserializing the whole object into `Batch` allocates the entire `List` on the heap. You can walk fields with the parser and stream that array individually:

~~~java
try (JsonParser parser =
        mapper.getFactory().createParser(path.toFile())) {

    if (parser.nextToken() != JsonToken.START_OBJECT) {
        throw new IOException("Expected a JSON object");
    }

    String batchId = null;
    JsonToken token;

    while ((token = parser.nextToken()) != JsonToken.END_OBJECT) {
        if (token == null) {
            throw new IOException("Unexpected end of input");
        }

        String fieldName = parser.currentName();
        JsonToken valueToken = parser.nextToken();

        if ("batchId".equals(fieldName)) {
            batchId = parser.getValueAsString();
        } else if ("events".equals(fieldName)
                && valueToken == JsonToken.START_ARRAY) {

            while (parser.nextToken() != JsonToken.END_ARRAY) {
                Event event = mapper.readValue(parser, Event.class);
                process(batchId, event);
            }
        } else {
            parser.skipChildren();
        }
    }
}
~~~

This example assumes `batchId` appears before `events`. If property order is not guaranteed, you must stage `batchId` or design the flow to handle metadata appearing after the array. You can use two passes, temporary staging, or define the schema to require metadata first.

If `events` contains nested child objects that must be kept, only call `skipChildren()` on fields truly not needed. The parser must advance properly across tokens to preserve document state.

## 10. Writing JSON Output Record-by-Record

Streaming reads followed by accumulating all results into a `List` and serializing at once defeats the memory savings. Write each record using `JsonGenerator`:

~~~java
try (OutputStream output = Files.newOutputStream(outputPath);
     JsonGenerator generator =
        mapper.getFactory().createGenerator(output, JsonEncoding.UTF8)) {

    generator.writeStartArray();

    for (Event event : eventSource) {
        Event transformed = transform(event);
        mapper.writeValue(generator, transformed);
    }

    generator.writeEndArray();
}
~~~

The generator writes the array element-by-element. The application does not need to keep the whole output object graph in the heap.

If `eventSource` is itself a pre-materialized large collection, source memory remains in use. To bound memory end-to-end, the source must supply records sequentially, such as via a `JsonParser`, database cursor, paged API, or message stream.

If the generator fails mid-write, the output may be an unclosed JSON array. Never publish a partial file as a completed result.

## 11. Writing to a Temporary File and Publishing Completed Output

For output files needing to be valid JSON documents, write to a temporary file in the same directory/filesystem:

~~~java
Path target = Path.of("accepted.json").toAbsolutePath();
Path parent = target.getParent();
Path temporary = Files.createTempFile(
        parent,
        "accepted-",
        ".tmp"
);

boolean published = false;

try {
    try (OutputStream output = Files.newOutputStream(temporary);
         JsonGenerator generator =
            mapper.getFactory().createGenerator(output, JsonEncoding.UTF8)) {

        generator.writeStartArray();
        for (Event event : acceptedEvents) {
            mapper.writeValue(generator, event);
        }
        generator.writeEndArray();
    }

    Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
    );
    published = true;
} finally {
    if (!published) {
        // Retain for investigation or delete per operational policy.
    }
}
~~~

In this example, `acceptedEvents` is just a placeholder for a sequential record source; do not build a `List` containing all results in real applications. Replace the loop by reading and processing records directly from the parser.

`ATOMIC_MOVE` depends on the filesystem and may not be supported. If atomicity is required, verify the target filesystem supports that operation. Place temporary files on the same filesystem as the target file to avoid cross-volume issues.

## 12. Small Batches to Balance Memory and I/O

Some downstream systems like databases or HTTP APIs perform better with batches. You can accumulate a fixed number of records and flush:

~~~java
int batchSize = 200;
List<Event> batch = new ArrayList<>(batchSize);

while (hasNextRecord(parser)) {
    Event event = readNextRecord(parser);
    batch.add(event);

    if (batch.size() == batchSize) {
        persistBatch(batch);
        batch.clear();
    }
}

if (!batch.isEmpty()) {
    persistBatch(batch);
    batch.clear();
}
~~~

`clear()` removes references from the list so records can become eligible for GC if no other references exist. It does not force GC to run immediately.

Choose batch size based on:

- Average and p99 record sizes.
- Worker memory budget.
- Downstream transaction or request limits.
- Target throughput and latency.
- Retry cost if a batch fails.

A batch of 200 small records can be lightweight, while 200 records each carrying a large byte array can consume hundreds of MB. If record sizes vary widely, consider bounding by estimated total bytes rather than count alone.

## 13. Bounded Queues and Backpressure in Parallel Processing

You can read sequentially with one parser and dispatch records to a worker pool:

~~~text
Input file
    |
    v
Single parser
    |
    v
Bounded queue
    |
    +------> Worker 1
    +------> Worker 2
    +------> Worker 3
    |
    v
Output
~~~

The queue must be bounded:

~~~java
BlockingQueue<Event> queue = new ArrayBlockingQueue<>(500);
~~~

When the queue is full, the producer must wait or apply backpressure. With an unbounded queue, the parser can outpace workers and hold millions of objects on the heap.

Element count is not an exact memory metric. If record sizes vary, 500 large records can exceed the memory budget. You can use a semaphore or weighted queue to limit total estimated in-flight size.

Only one thread may interact with the parser. Workers receive deserialized POJOs and must never access the original parser.

## 14. Preserving Order During Parallel Processing

A worker pool may finish records in an order different from the input file. If order is part of the contract, attach sequence numbers:

~~~java
record IndexedEvent(long index, Event event) {
}
~~~

The producer pushes `IndexedEvent` onto the queue. The output writer can:

- Write in completion order if order does not matter.
- Use a bounded reorder buffer to wait for the next sequence number.
- Partition inputs with per-partition ordering.
- Parallelize only independent records that do not require ordering.

An unbounded reorder buffer can also grow memory if an early record stalls while later records finish quickly. Bound the sequence window or apply backpressure when the buffer fills.

## 15. Handling Errors Without Breaking Parser State

For JSON arrays, classify errors by when they occur:

| Error | Usually Appropriate Action |
|---|---|
| Parser encounters invalid JSON syntax | Abort the entire document |
| EOF mid-object/array/string | Abort; document is incomplete |
| Mapping failure when reading POJO directly | Abort unless a safe boundary mechanism exists |
| Mapping failure after `JsonNode` record parsed completely | Quarantine record and continue |
| Business validation failure after POJO construction | Quarantine record and continue if contract allows |
| Output stream failure | Stop pipeline and do not publish partial output |
| Quarantine/DLQ write failure | Stop or backpressure; never silently drop records |

NDJSON has the advantage that each line is a separate parser session. A malformed line can be isolated without corrupting parser state for the next line.

Never scan for closing braces with regex or raw string scanning after a parse error. Braces can appear inside escaped strings; a parser must track string, escape, and nesting states.

## 16. Bounded Quarantine Error Storage

Error records should include enough metadata to investigate and replay:

| Field | Meaning |
|---|---|
| `batchId` | Identifies the import run |
| `recordIndex`/`lineNumber` | Position in source |
| `sourceFile` | Source name or ID |
| `errorCategory` | Syntax, mapping, validation, or dependency |
| `errorCode` | Stable error code |
| `errorPath` | Property path if provided by Jackson |
| `rawPayload` | Original payload if permitted to store |
| `occurredAt` | Timestamp of failure |

Quarantine storage needs size, retention, and access limits. Payloads may contain personal data or secrets; never log them verbatim to public logs.

If a record is huge, avoid copying it multiple times across logs, exception messages, and DLQs. Store the payload in dedicated storage and keep only a reference plus metadata in the DLQ.

## 17. Bounding Input Size and Complexity

Streaming lowers memory by not materializing the whole file, yet does not stop a single oversized record. Enforce limits on:

- Total file/request size.
- Maximum single record size.
- Object nesting depth.
- String length.
- Number length.
- Array element count.
- Parse and processing time.

Jackson Core provides `StreamReadConstraints` in supported versions:

~~~java
JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNestingDepth(100)
                        .maxStringLength(1_000_000)
                        .maxNumberLength(1_000)
                        .build()
        )
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

These numbers are examples. Choose limits based on actual schemas and workloads. A huge file can still be valid if made of many small records; total file limits and per-record limits are separate policies.

## 18. Realistic Streaming Memory Footprint

For sequentially processed JSON arrays, peak memory can be approximated as:

~~~text
Peak memory
  ≈ parser buffers
    + largest record object graph
    + current transformation state
    + bounded batch
    + bounded queue
    + output buffers
    + shared application state
~~~

This is an estimation model, not an exact formula. Object headers, `String` representations, collection capacities, and JVM layout affect actual sizes.

Streaming usually causes memory to scale with the largest record or bounded batch/queue rather than total records in the file. However, if `processOne` appends every record to a static `List`, cache, or uncompleted future, memory will still grow with total records.

Measure retained heap after queues drain and batches clear. Do not judge memory solely right after reading the file, since GC does not necessarily run immediately when objects lose references.

## 19. Avoid Creating Large Payload Copies

Patterns like the following create large copies:

~~~java
byte[] bytes = Files.readAllBytes(path);
String json = new String(bytes, StandardCharsets.UTF_8);
List<Event> events = mapper.readValue(
        json,
        new TypeReference<List<Event>>() {}
);
~~~

During processing, `bytes`, `json`, and the entire object graph can coexist in memory.

Read directly from the file:

~~~java
try (JsonParser parser =
        mapper.getFactory().createParser(path.toFile())) {
    // Parse sequentially.
}
~~~

Avoid serializing entire outputs to a `String` and converting to `byte[]` when you can write directly via `JsonGenerator` or `OutputStream`.

If the input is gzipped, wrap `GZIPInputStream` and pass it to the parser. Streaming decompression avoids intermediate files or byte arrays:

~~~java
try (InputStream file = Files.newInputStream(gzipPath);
     InputStream decompressed = new GZIPInputStream(file);
     JsonParser parser = mapper.getFactory().createParser(decompressed)) {
    // Parse sequentially from the decompressed stream.
}
~~~

When nesting try-with-resources, understand stream ownership: the parser may close the source on `close()` by default. Simplify by letting the parser own the stream or configuring `AUTO_CLOSE_SOURCE` per application policy to avoid redundant multi-site closing.

## 20. Checkpoints and Restartability

For huge files, restarting from scratch after a crash can be costly. You can store checkpoints:

- Committed record index.
- Last processed business ID.
- Line number or byte offset for NDJSON.
- Batch ID and output status.
- Accepted/rejected counts.

JSON arrays are harder to resume directly than NDJSON. Byte offsets inside a JSON array depend on encoding, compression, and parser state; never save an offset and seek into the middle of a document without establishing valid token boundaries.

NDJSON is friendlier for checkpoints because every line is an independent record. Line numbers or byte offsets at line boundaries can be saved, provided the file is immutable and encoding/framing are fixed.

Checkpoints must only be committed after corresponding output is durably persisted. Marking a record complete prior to persistence risks data loss on crash. Persisting before crashing prior to checkpointing can cause duplicates on replay; idempotent sinks or unique constraints on record ID are required.

## 21. Instrumenting Metrics for Streaming Pipelines

Large pipelines need metrics to verify memory stays bounded:

- Total records read.
- Succeeded and quarantined record counts.
- Parse and processing time per record.
- Throughput in records/second.
- Average and p95/p99 record sizes.
- Queue depth and queue wait time.
- Batch size.
- In-flight record count.
- Heap used, allocation rate, and GC pauses.
- Output bytes and write duration.

Never put high-cardinality record IDs or unique file paths in metric labels. Place those identifiers in controlled logs or traces.

Attaching `batchId`/`correlationId` to logs connects read, process, quarantine, and output events.

## 22. Profiling and Verifying Bounded Memory

Useful tools:

- Java Flight Recorder (JFR) to track allocations, GC, threads, and latency.
- Java Mission Control to analyze JFR recordings.
- Heap dumps and Eclipse MAT to locate objects retaining memory.
- async-profiler to measure CPU and allocations.
- JMH to measure per-record parse or serialization cost.

A proper load test should:

1. Use a file with many times more records than would fit in the memory budget if loaded entirely.
2. Keep record sizes and data distributions close to production.
3. Run with expected concurrency and queue sizes.
4. Monitor heap, allocations, queue depth, and GC throughout the run.
5. Wait for the pipeline to drain and compare retained heap.
6. Repeat across multiple files to catch unbounded memory growth.

If heap grows linearly with total records despite a streaming parser, inspect where references are held: `List`s, caches, queues, futures, static collections, log buffers, or uncleared batches.

## 23. Testing Streaming Correctness

Do not only test that the program finishes reading a file. Verify:

| Test Case | Expected Outcome |
|---|---|
| Empty array | Completes with 0 records |
| Single record | Processed exactly once |
| Multiple records | None missed or duplicated |
| Record with nested objects/arrays | Mapped accurately |
| Invalid JSON mid-array | Aborts per document policy |
| Post-parse validation error | Quarantines right record if permitted |
| NDJSON with one bad line | Subsequent lines still processed |
| File truncated mid-record | Reports incomplete input |
| Full queue | Producer experiences backpressure |
| Mid-stream output failure | Partial file not published |
| Oversized record exceeding limit | Rejected per constraint |
| Very large file | Memory does not grow linearly with total records |

For parallel processing, add tests for output ordering, duplicates, retries, and worker failures. For checkpoints, test crashes/restarts before and after commit to ensure no data loss or duplication.

## 24. Choosing JSON Array vs. NDJSON for Large Pipelines

| Criterion | JSON Array | NDJSON |
|---|---|---|
| Validity | Single JSON document | Each line is a JSON document |
| Streaming read | Yes, via token parser | Yes, line-by-line or record parser |
| Syntax error isolation | Difficult after mid-document error | Easier due to explicit line boundaries |
| Checkpointing | Needs careful parser position/framing | Easy via line/record boundaries |
| Pretty-printing | Possible | Incompatible if objects span multiple lines |
| Line-oriented tools | Less convenient | Easy with grep/awk and line pipelines |
| Common API exchange | Very common | Well-suited for log/event streams and import/export |

Choose JSON array when the contract mandates a single JSON document and both producer and consumer support streaming. Choose NDJSON when records are independent, replay/checkpointing is needed, and per-record fault isolation is desired.

## 25. Common Mistakes

### Using `readValue` into a `List` for Huge Files

The entire object graph is held on the heap. Iterate with `JsonParser` and deserialize record-by-record.

### Using `readAllLines` or `readAllBytes`

The entire source content is materialized prior to parsing. Use sequential `InputStream`/`BufferedReader`.

### Streaming Parser Yet Accumulating All Records in a `List`

The parser does not hold the file, yet the application retains every object. Process, persist, and drop references per record or batch.

### Unbounded Queues

Producers outpacing consumers cause backlogs to grow endlessly. Use bounded queues and backpressure.

### Catching All Exceptions and Continuing in a JSON Array

The parser may no longer be at a record boundary. Only continue when the record parsed cleanly or independent framing like NDJSON guarantees boundaries.

### Not Bounding Single-Record Size

A single massive record can still exhaust the heap. Set request, string, number, nesting, and record size constraints.

### Writing Output Directly to the Target File

Mid-way failures leave incomplete JSON. Write to a temporary file and publish only after closing the generator successfully.

### Sharing One Parser Across Multiple Threads

`JsonParser` is stateful and not thread-safe. Have one producer read sequentially and pass POJOs to workers.

### Not Preserving Sequence in Parallel Processing

Workers can complete out of order. Attach indexes and use a bounded reorder buffer when needed.

## 26. Practical Implementation Workflow

When building a streaming pipeline for large JSON files:

1. Identify the framing: JSON array, NDJSON, or message stream.
2. Establish record boundaries and error-handling rules.
3. Reuse a configured `ObjectMapper`.
4. Read directly from `InputStream`/`File` via `JsonParser` or NDJSON lines.
5. Deserialize one record into a POJO; use `JsonNode` only when isolating mapping errors or handling dynamic structures.
6. Validate and process immediately without holding all records.
7. If batching, bound by both count and estimated size.
8. If parallelizing, use bounded queues and backpressure.
9. Write output sequentially via `JsonGenerator` or an NDJSON writer.
10. Write to a temporary file and publish upon completion.
11. Configure parser constraints and record size limits.
12. Add checkpoints/idempotency if resumability is needed.
13. Monitor metrics, JFR, and heap during load tests.
14. Test large datasets, mid-stream errors, and restarts.

## 27. Conclusion

Processing large JSON files with bounded memory requires reading and handling records one by one rather than deserializing the entire file into a `List` or `JsonNode`. For JSON arrays, iterate elements with `JsonParser` and bind each record with `ObjectMapper`; for NDJSON, parse lines independently for easier fault isolation and checkpointing. If a single record contains an enormous array, stream that array itself. Keep batches and queues bounded, apply backpressure when consumers lag, restrict parser access to a single thread, and stream output via `JsonGenerator`. Enforce limits on record size, strings, numbers, and nesting; use temporary files to avoid publishing incomplete output. Streaming truly stabilizes memory only when the application avoids retaining objects in `List`s, caches, queues, or futures. Measure heap, allocations, GC, and queue depth under heavy workloads to confirm memory scales with in-flight records/batches rather than total file record count.
