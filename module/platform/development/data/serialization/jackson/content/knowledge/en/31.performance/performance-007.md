# Controlling Buffers and Concurrent Live Object Counts

## 1. Why Do Buffers and Object Lifetimes Affect Performance?

When Jackson reads or writes JSON, Smile, CBOR, or another format, it has to manage multiple kinds of temporary data:

- Byte or character buffers for reading from sources and writing to sinks.
- Buffers accumulating string contents, field names, or tokens.
- Java objects constructed from the payload.
- Intermediate objects created during conversion, validation, or mapping.
- Application buffers such as byte arrays, `ByteArrayOutputStream`, and queues.

Performance does not depend solely on parser speed. A pipeline can parse quickly yet still consume substantial heap if it holds the payload `byte[]`, a `JsonNode` tree, and the object graph simultaneously. Conversely, a pipeline can reduce allocation by reusing mappers, streaming, and bounding the number of records processed concurrently.

Two concepts must be distinguished:

- **Buffer recycling:** reusing temporary memory regions that parsers/generators use to read and write data.
- **Object lifetime:** how long a Java object remains referenced and cannot yet be reclaimed by the garbage collector.

Jackson includes mechanisms to recycle certain internal buffers. Those mechanisms do not automatically solve an application holding too many business objects, unbounded queues, or huge byte arrays. Controlling memory requires designing the mapper, parser/generator lifecycle, processing flow, and concurrency together.

## 2. Types of Buffers Jackson Commonly Uses

During reads and writes, Jackson Core can use buffers for:

| Buffer Group | Role |
|---|---|
| Input byte buffer | Reads bytes in chunks from `InputStream` |
| Output byte buffer | Accumulates bytes before writing to `OutputStream` |
| Input character buffer | Supports parsers reading from `Reader` |
| Output character buffer | Supports generators writing to `Writer` |
| Token/text buffer | Accumulates large string or token contents |
| Name-copy buffer | Supports storing or processing property names |

Class names and internal buffer organization may vary across Jackson Core versions. From the application perspective, the key point is that parsers/generators generally do not need to allocate a new buffer per byte or character; certain buffers can be reused through the factory's recycler mechanism.

Internal buffers reduce allocation frequency and garbage collection pressure. However, buffers still occupy memory while active or when retained for reuse.

## 3. Buffer Recycling and Parser/Generator Lifecycle

Jackson Core manages temporary memory regions through contexts and a buffer recycler mechanism. When a parser or generator finishes, managed buffers can be returned to the reuse mechanism rather than forcing the application to manage byte/character arrays manually.

Therefore, parsers and generators must be closed properly:

~~~java
try (JsonParser parser = factory.createParser(inputStream)) {
    // Read tokens and process data.
}

try (JsonGenerator generator = factory.createGenerator(outputStream)) {
    // Write tokens and data.
}
~~~

Closing a parser/generator releases resources tied to that session and lets Jackson execute its buffer-release procedure. Depending on configuration, closing may also close the underlying `InputStream` or `OutputStream`.

Do not retain a parser or generator in shared fields, caches, or collections after processing finishes. They represent a specific read/write session and hold their own token state, position, and buffers.

Closing a parser does not mean every buffer byte immediately vanishes from the heap. Buffers may be returned to a pool for reuse; subsequent lifetime depends on the recycler mechanism, Jackson version, factory settings, and the garbage collector.

## 4. Reusing ObjectMapper and JsonFactory

`ObjectMapper` holds serializer/deserializer caches and configuration structures. Creating a new mapper per request loses cache benefits and can create unnecessary allocations.

Create the mapper once after completing configuration:

~~~java
public final class JsonSupport {
    public static final ObjectMapper MAPPER =
            JsonMapper.builder().build();

    private JsonSupport() {
    }
}
~~~

Or manage the mapper via dependency injection:

~~~java
@Configuration
public class JacksonConfiguration {
    @Bean
    ObjectMapper objectMapper() {
        return JsonMapper.builder()
                .build();
    }
}
~~~

`ObjectMapper` can be shared across threads if configuration is finalized before concurrent use begins. Do not modify features, modules, or mix-ins on a mapper actively serving requests.

`ObjectReader` and `ObjectWriter` are immutable configuration objects that can be pre-created and reused:

~~~java
private final ObjectReader eventReader =
        mapper.readerFor(Event.class);

private final ObjectWriter eventWriter =
        mapper.writerFor(Event.class);
~~~

`JsonFactory` is also designed to be reused when creating parsers/generators across multiple flows. Parsers and generators created from the factory carry their own state and should not be used concurrently by multiple threads.

## 5. Do Not Confuse Internal Buffers with Application Object Pools

Because Jackson recycles internal buffers does not mean an application should pool every POJO itself.

Object pools for domain objects can introduce extra problems:

- Objects stay alive longer than necessary.
- Stale state can leak if every field is not reset.
- Multiple threads contend on the pool.
- Resetting an object can be more complex than allocating a new one.
- Pools can retain large objects long after a traffic spike.

The JVM garbage collector is tuned for many short-lived objects. For most DTOs and object graphs constructed by Jackson, start with normal allocation and let GC reclaim them once unreferenced.

Consider object pooling only when profiling proves allocation of a specific object type is a bottleneck and the benefit outweighs synchronization, reset, and memory-retention costs.

## 6. Concurrent Live Object Count Is the Critical Limit

An object can only be collected by GC when no reachable reference path remains from GC roots. If an application adds every record to a `List` and holds that `List` until the end of a batch, every object in the list remains alive even after it has been processed.

Example accumulating all data:

~~~java
List<Event> events = mapper.readValue(
        inputStream,
        new TypeReference<List<Event>>() {}
);

for (Event event : events) {
    process(event);
}
~~~

This code constructs both the list and the object graphs for the entire payload. For large files, the heap must accommodate all records simultaneously.

If processing record by record and dropping references:

~~~java
while (parser.nextToken() != JsonToken.END_ARRAY) {
    Event event = mapper.readValue(parser, Event.class);
    process(event);
    // Once the loop advances to the next record and no reference remains,
    // event becomes eligible for GC reclamation.
}
~~~

The application no longer needs to keep every record in a list. GC still decides when collection occurs; dropping references merely makes objects eligible for collection.

Streaming does not mean zero memory or that the parser allocates no objects. It means the application bounds the amount of data kept alive simultaneously instead of materializing the whole document.

## 7. Streaming a JSON Array with JsonParser

Here is how to read a large array element by element:

~~~java
JsonFactory factory = mapper.getFactory();

try (JsonParser parser = factory.createParser(inputStream)) {
    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IOException("Expected a JSON array");
    }

    JsonToken token;
    while ((token = parser.nextToken()) != JsonToken.END_ARRAY) {
        if (token == null) {
            throw new IOException("Unexpected end of JSON input");
        }

        Event event = mapper.readValue(parser, Event.class);
        process(event);
    }
}
~~~

When the parser sits at `START_OBJECT` or the token beginning a value, the mapper reads the complete value into an `Event`. The loop then moves to the next token. Only the current record's object graph and processing-step resources need to stay live at once.

If `process(event)` enqueues `event` into an asynchronous queue, the object stays alive until the consumer finishes with it. Therefore, a streaming parser needs bounded queues and backpressure; if the producer reads faster than an unbounded consumer queue drains, heap still grows.

For a JSON array with a syntax error midway, the parser may be unable to continue safely. Streaming lowers memory usage, yet does not automatically provide recovery from every syntax error.

## 8. Streaming When Writing a JSON Array

There is no need to build a `List` holding all objects before serializing. You can write each object via `JsonGenerator`:

~~~java
try (JsonGenerator generator =
        mapper.getFactory().createGenerator(outputStream)) {

    generator.writeStartArray();

    for (Event event : eventSource) {
        mapper.writeValue(generator, event);
    }

    generator.writeEndArray();
}
~~~

Output is emitted incrementally per record. Required memory depends on the current object, write buffers, and whatever data the source/sink retains.

If `eventSource` is a massive collection already loaded into the heap upfront, streaming writes cannot erase that collection's memory footprint. Full benefits appear when the data source is also read as a stream or paged.

If output requires integrity, write to a temporary file or staging/transaction destination and publish only after the generator closes cleanly. Streaming does not automatically make partially written output a valid JSON document.

## 9. Tree Model and POJOs Can Increase Peak Memory

The Tree Model is useful when traversing, editing, or checking dynamic JSON structures. Yet `JsonNode` allocates an object representing each node and can retain the whole tree on the heap.

Example:

~~~java
JsonNode root = mapper.readTree(inputStream);
Event event = mapper.treeToValue(root, Event.class);
process(event);
~~~

During conversion, both the `JsonNode` tree and the `Event` object graph can coexist. If `root` remains referenced after conversion, both continue occupying memory.

For payloads with a stable schema, reading directly into a POJO typically avoids the intermediate tree:

~~~java
Event event = mapper.readValue(inputStream, Event.class);
~~~

For very large multi-record payloads, read record by record using the Streaming API rather than building a `JsonNode` for the whole document.

The Tree Model still fits when handling flexible schemas, editing unknown fields, or acting as a gateway. When using it, bound document size and how long the root node is retained.

## 10. Avoid Unnecessary Intermediate `byte[]` and `String` Allocations

Convenience APIs like `writeValueAsBytes()` and `writeValueAsString()` build a complete result in memory. For large payloads, this can raise peak memory.

Example:

~~~java
byte[] bytes = mapper.writeValueAsBytes(largeObject);
outputStream.write(bytes);
~~~

During the write, the `byte[]` holding the whole payload remains alive. If using `ByteArrayOutputStream` and then calling `toByteArray()`, the copy operation can allocate another byte array.

If the destination is a stream, write directly:

~~~java
mapper.writeValue(outputStream, largeObject);
~~~

Likewise, avoid:

~~~java
String json = mapper.writeValueAsString(largeObject);
byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
send(bytes);
~~~

This keeps `String` and `byte[]` alive simultaneously during conversion. If the transport accepts an `OutputStream`, serialize directly into the stream. If the API mandates `byte[]`, estimate maximum payload size and enforce input limits.

On the read side, avoid reading an entire file into a `byte[]` or `String` before calling the mapper when the source can be passed as an `InputStream`:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Event event = mapper.readValue(input, Event.class);
}
~~~

Reading directly from `InputStream` avoids an application-allocated copy of the whole payload. The target object graph is still materialized if `readValue` reads a single huge object.

## 11. Large Buffers and Large String/Binary Data

A very large string field may require accumulation buffers before becoming a Java `String`. A large `byte[]` field also needs memory matching the decoded data.

Example:

~~~java
public class Attachment {
    private String description;
    private byte[] content;
}
~~~

If `content` holds a large file encoded as Base64 in JSON, the parser and Databind must process the encoded string and then allocate the target `byte[]`. Peak memory can include:

- Read buffers.
- Token/string accumulation buffers.
- Base64 content as a `String` or intermediate buffer depending on the binding path.
- The decoded `byte[]`.
- Any copies created by the application in subsequent steps.

For large files, consider storing the file in object storage and passing metadata/URI in JSON. If the protocol requires Base64, consider streaming-decode APIs into an `OutputStream` instead of materializing the full `byte[]` when supported by your parser and format.

Do not retain attachment contents in logs, caches, or DTOs longer than needed. Enforce size limits on both fields and entire requests.

## 12. Buffer Recycling Does Not Replace Parser Limits

Buffer recyclers reduce repeated allocations, yet do not protect an application from oversized or malicious payloads. A gigantic string can still force the parser to allocate large buffers; an array with millions of elements still creates numerous objects.

Jackson Core provides `StreamReadConstraints` in supported versions to cap certain input characteristics:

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

These limits are only examples. Pick values based on your schema and realistic workload. APIs and defaults can vary by Jackson Core version; verify against the exact dependency version your project uses.

In addition to parser constraints, bound:

- Total HTTP request or message size.
- Number of records in a batch.
- Maximum size of a single record.
- Collection element counts per business rules.
- Acceptable object graph depth.
- Parse and processing timeouts.

## 13. Concurrent Parser/Generator Count Affects Memory

Each active parser/generator can retain its own context and buffers. If an application processes 100 messages in parallel, memory requirements differ from having a single parser.

An estimation model:

~~~text
Peak heap
  ≈ active task count
      × (parser/generator buffers
         + active object graph
         + transformation objects
         + output buffers)
    + queue backlog
    + shared caches
    + application state
~~~

This is a mental model, not an exact measurement formula. Actual footprint varies by payload, buffer capacities, object layout, JVM, and recycler.

Raising a thread pool from 8 to 64 while each task holds a large record can sharply raise heap usage even without code changes. Concurrency is part of the memory budget.

Set in-flight task limits based on memory budget, latency, and downstream speed. Do not increase concurrency simply to achieve a larger thread count.

## 14. Using Bounded Queues and Backpressure

An asynchronous pipeline often pairs a producer reading JSON with consumers processing records:

~~~text
JSON source
    |
    v
Parser / producer
    |
    v
Bounded queue
    |
    v
Worker pool
    |
    v
Output
~~~

If the queue is unbounded, the producer can outpace consumers and keep thousands of objects alive on the heap.

Example:

~~~java
BlockingQueue<Event> queue = new ArrayBlockingQueue<>(500);
~~~

When the queue fills, the producer must wait or apply a backpressure policy. Bounded queues make read rate self-adjust to processing speed.

Size queues based on per-record memory, not count alone. 500 small records may be light; 500 records carrying large `byte[]` fields can blow the heap budget.

If record sizes vary widely, consider bounding by total in-flight bytes or a weighted semaphore rather than element count alone.

## 15. Batch Processing Without Holding Entire Datasets

Some database or network operations perform better when grouping multiple records into a batch. You can use small batches and clear references after each submission:

~~~java
int batchSize = 200;
List<Event> batch = new ArrayList<>(batchSize);

while (hasNextRecord(parser)) {
    Event event = readNextEvent(parser);
    batch.add(event);

    if (batch.size() == batchSize) {
        persist(batch);
        batch.clear();
    }
}

if (!batch.isEmpty()) {
    persist(batch);
    batch.clear();
}
~~~

`clear()` removes references from the list so `Event` objects become eligible for GC if nothing else retains them. It does not force GC to run immediately.

Batch size is a trade-off:

- Too small a batch increases database or network call overhead.
- Too large a batch increases peak memory and latency waiting to fill the batch.
- Batches must fit transaction, retry, and recovery constraints.

If `persist()` retains the list or copies records into a cache, `clear()` will not allow objects to be reclaimed. Inspect downstream references.

## 16. Avoiding Unintended Object Retention

A finished object remains alive if still referenced by:

- Static collections or singleton caches.
- `ThreadLocal`.
- Queues or pending executor tasks.
- Incomplete `Future`/`CompletableFuture`.
- Listeners or callbacks capturing closures.
- Log buffers or tracing spans retaining payloads.
- Un-cleared batch collections.
- Exceptions or diagnostic contexts holding large objects.

Risky example:

~~~java
static final List<Event> DEBUG_EVENTS = new ArrayList<>();

void process(Event event) {
    DEBUG_EVENTS.add(event);
    handle(event);
}
~~~

The static list retains every `Event` added. Even after the parser closes and the loop ends, the objects stay alive.

Do not store full DTOs in debug/log history. Store small metadata such as ID, status, timestamp, and error code. If payloads must be kept for investigation, use dedicated bounded storage with retention policies.

## 17. ThreadLocal and Recycled Buffers

Some Jackson Core buffer-recycling mechanisms across versions may use `ThreadLocal` or recycler pools to retain buffers between parser/generator creations. Exact implementation and defaults depend on the version.

This lowers allocation cost when the same thread repeatedly processes messages. However, application thread pools typically keep worker threads alive for long periods; data in `ThreadLocal` can also persist as long as the thread or recycler lives.

Points to consider:

- Do not introduce large `ThreadLocal` `byte[]` or `char[]` buffers yourself without measured justification.
- Never store parsers/generators in `ThreadLocal`.
- With long-lived executors, monitor heap after bursts of large payloads.
- If running in containers or multi-classloader setups, check thread and classloader lifecycles on redeploy.
- Read documentation for your exact Jackson Core version before changing recycler pools or buffer-recycling features.

Do not disable buffer recycling simply because buffers appear in a heap dump. Buffers may be intentionally retained for reuse. Distinguish bounded retained memory from continuously growing memory caused by leaks.

## 18. Limiting Concurrent Tasks

You can use a fixed thread pool to cap worker count:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(8);
~~~

However, a fixed thread pool alone is insufficient if its internal task queue is unbounded. Under heavy message volume, the executor queue can retain huge numbers of tasks and objects.

You can use `ThreadPoolExecutor` with a bounded queue:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

`CallerRunsPolicy` makes the submitting thread execute the task when the queue is full, creating simple backpressure. In real systems, choose a rejection policy fitting the data source, timeouts, and zero-loss requirements.

If the parser reads records and submits tasks, the producer must handle submission rejection without silently dropping records. It can wait for a slot, write to a backlog, or pause intake depending on contract.

## 19. Using JFR and Profilers to Find Memory Bottlenecks

Do not conclude a memory leak just because heap does not drop immediately after a batch. GC may simply not have run yet, or the buffer recycler may be holding memory for reuse.

Useful tools:

- Java Flight Recorder (JFR): observe allocations, GC, threads, locks, and events over time.
- Java Mission Control: analyze JFR recordings.
- Heap dump: inspect which objects hold references to large memory regions.
- Eclipse MAT: examine dominator trees, retained sizes, and reference paths.
- async-profiler: measure allocation and CPU profiles.
- JMH: benchmark allocation/op and operation-level performance.

When investigating:

1. Record baseline heap after warmup.
2. Run a representative workload with fixed concurrency.
3. Record heap after the pipeline drains queues.
4. Compare allocation rate and retained heap.
5. Inspect which objects retain `byte[]`, `JsonNode`, DTOs, or large buffers.
6. Repeat across multiple batches to see whether memory grows unboundedly or stabilizes at a plateau.

A buffer retained by a recycler may be intentional retained memory. A static `List` growing indefinitely with message count is usually a logic leak. Heap dumps and reference paths distinguish the two cases.

## 20. Benchmarking Buffers and Object Lifetimes

A benchmark should vary one factor at a time:

| Experiment | Configuration | What to Observe |
|---|---|---|
| Mapper lifecycle | One shared mapper vs new mapper per call | Allocation, throughput, caching |
| Input mode | `byte[]`/`String` vs `InputStream` | Payload copies and peak memory |
| Materialization | `readValue` full `List` vs per-record parser | Retained heap |
| Tree vs POJO | `readTree` then `treeToValue` vs direct `readValue` | Intermediate objects and peak heap |
| Concurrency | 1, 4, 8, 16, 32 tasks | Buffers and in-flight objects |
| Queue | Unbounded vs bounded queue | Backlog and memory stability |
| Payload size | Small, medium, very large | Buffer growth and constraints |
| Buffer recycling | Default vs documented configuration | Allocation and retained memory |

Do not change multiple factors at once. Changing format, mapper, thread pool, and batch size simultaneously makes it hard to identify which change caused the result.

For microbenchmarks, use JMH and measure allocations. For peak memory and queue backlogs, run longer load tests in a production-like environment.

## 21. Reading and Writing Streams with Managed Resources

Example reading a large file record by record:

~~~java
try (InputStream input = Files.newInputStream(path);
     JsonParser parser = mapper.getFactory().createParser(input)) {

    if (parser.nextToken() != JsonToken.START_ARRAY) {
        throw new IOException("Expected array");
    }

    while (parser.nextToken() != JsonToken.END_ARRAY) {
        Event event = mapper.readValue(parser, Event.class);
        process(event);
    }
}
~~~

Example writing results to a stream:

~~~java
try (OutputStream output = Files.newOutputStream(target);
     JsonGenerator generator =
             mapper.getFactory().createGenerator(output)) {

    generator.writeStartArray();
    for (Event event : eventSource) {
        mapper.writeValue(generator, event);
    }
    generator.writeEndArray();
}
~~~

Try-with-resources ensures resources close even when processing throws an exception. If the stream is managed by the caller and must not be closed here, configure ownership/auto-close or wrap appropriately. Clearly define who is responsible for closing `InputStream` and `OutputStream`.

Do not swallow exceptions in `finally` or ignore close errors when flushing/closing is required for complete output.

## 22. Considerations When Using `ObjectReader` and `MappingIterator`

`ObjectReader` can read multiple values via `MappingIterator`:

~~~java
try (MappingIterator<Event> iterator =
        mapper.readerFor(Event.class).readValues(inputStream)) {

    while (iterator.hasNextValue()) {
        Event event = iterator.nextValue();
        process(event);
    }
}
~~~

`MappingIterator` reads sequentially and closes the parser/resources with the iterator lifecycle. Close the iterator via try-with-resources whenever it manages a parser or stream.

Do not call `readAll()` if memory bounding is the goal; that method collects values into a collection. Process values one by one and retain only bounded batches if downstream needs grouping.

For JSON arrays, verify how the reader is configured and parser positioning for your exact Jackson API/version. When the clearest token boundary control is required, a direct `JsonParser` loop is easy to inspect.

## 23. Setting a Memory Budget for the Pipeline

Before choosing concurrency, estimate:

- Maximum heap allocated to the service.
- Number of in-flight requests or records.
- Average and p99 object graph size.
- Parser/generator buffers per task.
- Queue and batch sizes.
- Memory for caches, sessions, and business state.
- Overhead for thread stacks, direct buffers, and native memory.

For example, if one deserialized record occupies roughly 200 KB and the pipeline permits 100 concurrent live records, the object graphs alone can take around 20 MB, excluding buffers, transformations, and queue overhead. This is only an estimate; measure with a profiler because actual object size depends on JVM layout and data.

Do not consume the entire heap with object graphs. Leave headroom for GC, traffic bursts, large payloads, and other application components.

## 24. Common Mistakes

### Creating `ObjectMapper` in Every Request

Loses cache benefits and allocates extra configuration objects. Create the mapper once after configuring it.

### Failing to Close Parsers/Generators

Buffers and resources may not be released in their proper lifecycle. Use try-with-resources.

### Reading an Entire File into `byte[]` Before Parsing

Creates an extra large copy on the heap. Use `InputStream` and the Streaming API for large payloads.

### Using `readTree` for Very Large Documents

The entire tree stays on the heap. Use streaming or read record by record when the schema allows.

### Creating `String` Then Converting to `byte[]`

`String` and `byte[]` may coexist during conversion. Write directly to an `OutputStream` when possible.

### Unbounded Queues or Executors

Producers can generate objects faster than consumers and hold an unbounded backlog. Use bounded queues and backpressure.

### Pooling POJOs Prematurely

Pooling can increase retained memory and introduce stale-state bugs. Profile first.

### Assuming Close Immediately Frees All Buffers

Buffers may be returned to a recycler for reuse. Inspect retained heap and lifecycle before concluding a leak.

### Raising Concurrency Without Accounting for Memory

Each task owns its own parser/context and object graphs. Cap concurrency according to memory budget and payload size.

## 25. Practical Optimization Workflow

When a Jackson pipeline consumes too much memory or GC:

1. Measure heap, allocation rate, GC pauses, and in-flight object count.
2. Verify mapper/factory reuse.
3. Verify parsers/generators are closed properly.
4. Check whether entire payloads are materialized via `List` or `JsonNode`.
5. Eliminate intermediate `byte[]`/`String` copies if direct stream reads/writes are possible.
6. Cap record size, string length, nesting, and element count.
7. Bound queues, batches, and concurrency.
8. Find collections, caches, `ThreadLocal`s, or tasks retaining objects after processing.
9. Use JFR/heap dumps to distinguish high allocation from retained-memory leaks.
10. Adjust recycler/buffer settings only after measuring and reading documentation for your exact Jackson Core version.

After each change, re-run the same workload and compare peak memory, allocation, throughput, latency, and GC. Never optimize based on a single post-run heap number.

## 26. Conclusion

Jackson uses internal buffers and recycler mechanisms to curb repeated allocations, yet the application still must close parsers/generators, reuse `ObjectMapper`/`JsonFactory`, and bound concurrent live objects. Reading full payloads into `List` or `JsonNode`, routing through intermediate `byte[]`/`String` copies, unbounded queues, and excessive concurrency can all drive peak memory up sharply. Per-record streaming, bounded queues, small batches, direct `InputStream`/`OutputStream` usage, and releasing references keep in-flight objects within limits. Recycled buffers may remain on the heap after close; use JFR and heap dumps to distinguish intentional buffer retention from genuine leaks. Change recycler or buffer settings only after benchmarking on your exact Jackson version and production workload.
