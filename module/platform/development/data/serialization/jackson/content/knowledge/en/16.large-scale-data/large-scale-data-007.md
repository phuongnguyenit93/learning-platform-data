# Coordinating Read, Processing, and Write Rates with Backpressure

## 1. The Problem When Processing Large-Scale JSON Data

A JSON processing pipeline typically has three stages:

1. **Read:** obtain bytes from a file, socket, or HTTP request; the parser converts content into tokens or records.
2. **Process:** validate, transform, filter, enrich, or compute over each record.
3. **Write:** serialize the result into JSON and send it to a file, socket, database, or another service.

These three stages rarely operate at the same speed. A parser may read much faster than a processing step that needs to query data; or processing finishes quickly while the destination disk writes slowly. If the application keeps reading continuously and queuing every record in memory to wait, it can exhaust RAM even when each individual record is small.

**Backpressure** is a mechanism that causes an upstream stage to slow down or pause data production when a downstream stage cannot accept more. As a result, read, processing, and write rates are coordinated according to the actual capacity of the entire pipeline.

In Jackson, this is especially important when using the Streaming API. `JsonParser` reads JSON in a pull model: the application actively requests the next token. `JsonGenerator` writes tokens to the target in order. With a well-structured loop, the application can keep only a single record or a bounded amount of data in memory.

## 2. Stage Speeds and Bottlenecks

Let:

- R be the read rate, in records/second.
- P be the processing rate, in records/second.
- W be the write rate, in records/second.

In a sequential pipeline, long-term throughput cannot exceed the slowest stage:

    T = min(R, P, W)

Example:

| Stage | Processing capacity |
|---|---:|
| Read JSON | 25,000 records/second |
| Business processing | 4,000 records/second |
| Write results | 3,000 records/second |

Maximum pipeline throughput is approximately 3,000 records/second. Reading faster does not make results get written faster; it only creates more pending data.

If the pipeline has a queue between stages, let Q(t) be the number of queued items at time t. When the arrival rate exceeds the service rate:

    dQ/dt ≈ R_in - R_out > 0

The queue will grow continuously. If the queue is unbounded, memory usage can climb until the process is killed by the OS or throws `OutOfMemoryError`. If the queue is bounded, once full it can block the producer, reject additional data, or trigger another throttling policy. This is where backpressure takes effect.

## 3. How Does Jackson's Streaming API Create Natural Backpressure?

`JsonParser` is a pull-style parser. The application calls `nextToken()` to request the next token. The parser does not need to read and build the entire JSON document into a tree before the program begins processing.

An ordered loop:

    while (parser.nextToken() != JsonToken.END_ARRAY) {
        JsonNode record = mapper.readTree(parser);
        JsonNode result = process(record);
        mapper.writeTree(generator, result);
    }

The loop only requests the next record after the current record has been read, processed, and written. If `process(...)` is slow, the parser does not call `nextToken()` during that time. If the write operation is slow or `OutputStream` blocks, the loop cannot return to the next read step either.

This is synchronous backpressure: the speed of the whole loop is bounded by the slowest stage. No separate queue is needed, no synchronization across multiple threads is needed, and memory for each record is released before reading the next one.

### Synchronous Processing Diagram

    JSON source
        |
        v
    JsonParser.nextToken()
        |
        v
    Read one record
        |
        v
    Process record
        |
        v
    JsonGenerator writes result
        |
        +---- return to read next record

If the write step is slow, control flow pauses at the write step. Because the parser has not been asked to read more, data does not continue piling up in application memory.

## 4. Example: Transforming a Large JSON Array in Streaming Style

Suppose the input is a JSON array containing millions of objects:

    [
      {"id": 1, "name": "Lan"},
      {"id": 2, "name": "Minh"},
      {"id": 3, "name": "An"}
    ]

Do not call `readTree(input)` for the entire document if the goal is processing record by record with bounded memory. You can read element by element and write element by element to the output:

    import com.fasterxml.jackson.core.JsonGenerator;
    import com.fasterxml.jackson.core.JsonParser;
    import com.fasterxml.jackson.core.JsonToken;
    import com.fasterxml.jackson.databind.JsonNode;
    import com.fasterxml.jackson.databind.ObjectMapper;
    import com.fasterxml.jackson.databind.node.ObjectNode;

    import java.io.InputStream;
    import java.io.OutputStream;
    import java.nio.file.Files;
    import java.nio.file.Path;

    public class StreamingTransform {
        public static void main(String[] args) throws Exception {
            ObjectMapper mapper = new ObjectMapper();

            try (InputStream input = Files.newInputStream(Path.of("input.json"));
                 OutputStream output = Files.newOutputStream(Path.of("output.json"));
                 JsonParser parser = mapper.getFactory().createParser(input);
                 JsonGenerator generator = mapper.getFactory().createGenerator(output)) {

                if (parser.nextToken() != JsonToken.START_ARRAY) {
                    throw new IllegalArgumentException("Expected a JSON array");
                }

                generator.writeStartArray();

                while (parser.nextToken() != JsonToken.END_ARRAY) {
                    JsonNode record = mapper.readTree(parser);
                    if (record == null || !record.isObject()) {
                        throw new IllegalArgumentException(
                                "Every array item must be a JSON object"
                        );
                    }

                    ObjectNode result = ((ObjectNode) record).deepCopy();
                    result.put("processed", true);

                    // Finish writing the current record before requesting the next one.
                    mapper.writeTree(generator, result);
                }

                generator.writeEndArray();
            }
        }
    }

This example keeps at most one record tree under processing in application code. Memory is still needed for internal parser/generator buffers and for the current record itself, but does not grow with the total number of elements in the array. If an individual object is very large, that object's size remains a factor to manage.

`mapper.readTree(parser)` starts at the current token and reads the corresponding JSON node. When input is an array of objects, the loop advances to the start token of the next element and reads that whole node. Once processing and writing complete, the next `parser.nextToken()` call retrieves the following element.

The example assumes every array element is an object. If the schema allows strings, numbers, booleans, or `null` at the element level, replace the `isObject()` check with logic handling each JSON type.

## 5. When Is a Queue Needed Between Stages?

Synchronous processing is simple and memory-efficient, but may underutilize multiple CPU cores if the processing step is independent and CPU-heavy. When separating reading, processing, and writing onto different threads, a queue is usually placed between producer and consumer:

    Producer reads JSON
          |
          v
    Bounded queue
          |
          v
    Processing workers
          |
          v
    Bounded result queue
          |
          v
    Consumer writes JSON

The queue must have a finite capacity. Using an unbounded queue allows the producer to read faster than the consumer and accumulate records without bound. Backpressure only works when there is a real bound and when a full state propagates back to the producer.

In Java, `ArrayBlockingQueue` or `LinkedBlockingQueue` with finite capacity can serve as buffers. `queue.put(item)` blocks if the queue is full; `queue.take()` blocks if the queue is empty.

## 6. Producer-Consumer Example with a Bounded Queue

The following code illustrates coordination between producer and consumer. The producer only continues reading after placing the current record into the queue. When the queue is full, `put` blocks the producer; the consumer removes items and frees space.

    import com.fasterxml.jackson.core.JsonParser;
    import com.fasterxml.jackson.core.JsonToken;
    import com.fasterxml.jackson.databind.JsonNode;
    import com.fasterxml.jackson.databind.ObjectMapper;

    import java.io.IOException;
    import java.util.concurrent.ArrayBlockingQueue;
    import java.util.concurrent.BlockingQueue;

    public class BoundedQueuePattern {
        private static final int CAPACITY = 64;

        public static void main(String[] args) throws Exception {
            ObjectMapper mapper = new ObjectMapper();
            BlockingQueue<JsonNode> queue = new ArrayBlockingQueue<>(CAPACITY);

            // Producer: runs on the reader thread.
            Thread producer = new Thread(() -> {
                try (JsonParser parser = mapper.getFactory()
                        .createParser("input.json")) {
                    if (parser.nextToken() != JsonToken.START_ARRAY) {
                        throw new IOException("Expected a JSON array");
                    }

                    while (parser.nextToken() != JsonToken.END_ARRAY) {
                        JsonNode item = mapper.readTree(parser);
                        queue.put(item); // Producer waits when the queue is full.
                    }
                } catch (Exception error) {
                    throw new RuntimeException(error);
                }
            });

            // Consumer: runs on the processing/writing thread.
            Thread consumer = new Thread(() -> {
                try {
                    while (true) {
                        JsonNode item = queue.take(); // Waits when the queue is empty.
                        processAndWrite(item);
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            });

            producer.start();
            consumer.start();
        }

        private static void processAndWrite(JsonNode item) {
            // Replace with actual processing and writing logic.
        }
    }

This snippet demonstrates the blocking mechanism of a queue, not a complete program for managing a pipeline lifecycle: a real implementation needs end-of-stream signaling, propagating producer errors to the consumer, waiting for both threads to finish, and closing parser/generator properly. Do not use an infinite consumer loop like the example without a termination protocol.

### Sentinel for Signaling Completion

A common approach is using a typed termination message (sentinel). For example, instead of queuing `JsonNode` directly, define a wrapper:

    record WorkItem(JsonNode value, boolean end) {
        static WorkItem data(JsonNode value) {
            return new WorkItem(value, false);
        }

        static WorkItem endMarker() {
            return new WorkItem(null, true);
        }
    }

The producer puts `WorkItem.endMarker()` into the queue after finishing reading. The consumer exits the loop upon receiving the marker. Because queues do not accept Java `null`, this wrapper also distinguishes a valid JSON `null` record from the end-of-stream signal.

If there are multiple consumers, one marker per consumer or an equivalent shutdown coordination mechanism is needed. If the producer fails with an error, it must still report the error and wake up the consumer; otherwise, the consumer could wait indefinitely.

## 7. Why Must Queues Be Bounded?

Suppose each parsed record takes an average of 8 KB and the queue holds 10,000 records. The data inside the queue alone is roughly:

    8 KB × 10,000 ≈ 80 MB

The actual figure can be higher due to object headers, references, node structures, strings, and collection overhead. If the queue is unbounded and the read rate exceeds the write rate over a long period, heap usage will keep growing.

With queue capacity C and average size S, pending data memory can be roughly estimated as:

    M_queue ≈ C × S

This is only an estimate. JSON records vary considerably in size; a 100-item queue might hold 100 tiny objects or 100 multi-megabyte objects. For highly variable data, bounding by item count alone is insufficient to guarantee a byte bound.

Options to control memory:

- Bound the number of records in the queue.
- Bound request or record size at the input layer.
- Use a semaphore or byte counter to bound total bytes waiting.
- Avoid holding the original JSON string, node tree, and new serialized form simultaneously when unnecessary.
- Release references to records after writing completes.

## 8. Choosing Capacity and Batch Size

A queue that is too small can cause producer and consumer to block and wake repeatedly, reducing CPU utilization. A queue that is too large increases memory usage and increases queueing latency.

One way to start is measuring:

- Average and percentile times of the parse step.
- Processing time per record.
- Write time per record or per batch.
- Average and peak number of queued items.
- Heap usage and garbage collection.

Then choose a capacity just large enough to absorb short-term fluctuations. A queue should act as a buffer, not a long-term backlog store. If the queue is constantly near full, that signals the consumer cannot keep up or downstream is slow; increasing capacity only delays filling up and increases memory.

If writing in batches, balance:

- Larger batches reduce I/O calls and can increase throughput.
- Larger batches increase temporary memory and wait time before data is flushed.
- Smaller batches reduce latency but can generate many small I/O operations.

Batches should also be bounded by bytes or time, not solely by record count, when record sizes are uneven.

## 9. Ways to Propagate Backpressure

Backpressure can be implemented in several ways depending on architecture:

| Mechanism | How it works | When suitable |
|---|---|---|
| Synchronous in-loop | Read the next item only after processing and writing the current one | Simple pipelines, low memory, no parallel processing needed |
| Bounded blocking queue | Producer blocks when the queue is full | Producer/consumer running on different threads |
| Demand/request-N | Consumer signals how many items it is ready to receive; producer emits only within demand | Reactive Streams or asynchronous pipelines |
| Pause/resume | Pause reading the source when buffers exceed threshold, resume when queue drains | Sources supporting flow control like sockets or message consumers |
| Reject/drop | Reject or drop data when capacity is exhausted | Only when the contract permits dropping or rejecting messages |

Not every application is allowed to drop data. For transactions, orders, or audit events, dropping records to shed load is usually unacceptable. Instead, you must block, slow down ingestion, write to a durable queue, or return an error for the sender to retry per policy.

## 10. Backpressure with Reactive Streams

Reactive Streams models backpressure using demand. The subscriber calls `request(n)` to indicate it is ready to receive at most n items. The publisher may emit only within the requested demand.

In Java, `java.util.concurrent.Flow` provides the corresponding interfaces since Java 9. Libraries such as Reactor or RxJava also implement demand/backpressure models. Jackson Core itself is not a Reactive Streams publisher; the application needs an adapter to turn pull-based parser output into a publisher or feed publisher items into a generator.

A reactive pipeline might conceptually look like:

    Byte stream
        |
        v
    Jackson parser adapter
        |
        v
    Publisher<JsonNode>
        |
        v
    map / filter / async processing
        |
        v
    bounded concurrency + demand
        |
        v
    JsonGenerator sink

When the sink writes slowly, it reduces demand. Upstream stages emit fewer items; the adapter continues parsing only when downstream has demand. Check how adapter libraries manage internal buffers: a pipeline with async operators using unbounded internal queues can still lose effective backpressure.

If using Reactor, concurrency limits and prefetch settings affect how many items are requested ahead. Do not pick an arbitrarily large prefetch value; it forms part of the entire pipeline's memory budget.

## 11. Parallelizing Processing While Preserving Order

Reading and writing JSON usually have a sequential control flow, while per-record processing can run in parallel if records are independent. Two issues must be considered:

1. **Bounding in-flight work:** do not submit unlimited tasks to an executor with an unbounded queue.
2. **Preserving output order:** workers finish out of arrival order; if output JSON must preserve input order, a sequence number and a bounded reordering mechanism are needed.

For example, the parser emits records 1, 2, 3; a worker finishes record 3 before record 1. If written immediately upon worker completion, the output order becomes 3, 1, 2. If order must be preserved, the consumer must wait for the next result by sequence number. This can build up additional backlog, so the reorder buffer must also be bounded.

One usable design:

    Parser
      |
      v
    Bounded input queue
      |
      v
    N worker threads
      |
      v
    Bounded completion/reorder buffer
      |
      v
    Single JsonGenerator writer

Only one thread should own a `JsonGenerator` at any time. Never share a generator across multiple workers writing concurrently; that can interleave tokens and corrupt JSON. Workers return results to a queue; a single writer writes them in the required order.

If order does not need to be preserved, results can be written in completion order, provided the data contract allows it. For JSON arrays, element order often carries meaning, so decide explicitly.

## 12. Error Handling and Pipeline Cancellation

A multi-stage pipeline must propagate errors in both directions:

- Parser hits malformed JSON or an I/O error: stop emitting records, notify workers/writer, and close resources.
- Worker hits a business error: policy may stop the whole pipeline, record the error for that record and continue, or send the record to a dead-letter store.
- Generator hits a write error: stop reading further as soon as possible; continuing to parse when unable to write only builds up pending data.
- Thread is interrupted: restore the interrupt flag when appropriate and release resources.

With bounded queues, consumer failure needs to wake a producer blocked on `put`. You can use `Future.cancel(true)`, interruption, a cancellation token, or a shared pipeline shutdown mechanism. A producer finishing normally must send an end marker; a producer failing abnormally must propagate the error cause, not merely send a normal marker.

If output is a file, writing directly to the destination file can leave incomplete JSON when the pipeline fails. A safer strategy is writing to a temporary file and renaming to the destination only after the entire JSON has been closed and written successfully. For network output streams, already-sent bytes cannot be rolled back; the API must define how to retry or mark incomplete results.

## 13. Time-Based Throttling and Downstream Limits

Some downstream systems enforce requests/second or connection limits. In those cases, backpressure depends not only on queues, but also on quotas.

For example:

- If the target service accepts only 100 requests/second, workers must rate-limit sending.
- If the database allows only 20 concurrent transactions, limit concurrency at the write layer.
- If an HTTP response stream slows down, the writer blocks; the producer must slow down parsing.

Token buckets or rate limiters can be used to throttle. A rate limiter caps average rate; a bounded queue caps pending work. The two mechanisms solve different problems and often need to be combined.

Do not handle a slow downstream by spawning unlimited workers. Doing so increases connections and contention, overloading downstream even further and worsening latency.

## 14. Monitoring Pipeline Health

To verify backpressure is working and locate bottlenecks, measure each stage separately:

| Metric | What it tells you |
|---|---|
| Records parsed/second | Parser reading speed |
| Records processed/second | Business processing capacity |
| Records written/second | Sink acceptance speed |
| Queue depth | Number of items waiting |
| Queue wait time | How long producer/consumer waits on the queue |
| Processing latency | Time to process a single record |
| Write latency | Time to write a record or batch |
| Bytes read/written | Byte throughput, useful when record sizes vary |
| Heap usage and GC pauses | Memory pressure and garbage collection impact |
| Error/retry count | Number of errors, retries, and rejected records |

A queue that is frequently nearly full indicates downstream cannot keep up. A queue that is always empty may show the consumer is faster than the producer, or the producer is bottlenecked by the input source. If the queue fluctuates around a steady level and latency stays within thresholds, capacity is likely well matched.

Record both averages and percentiles such as p95/p99. A low average can hide a few huge records or occasional long downstream stalls.

## 15. Backpressure Does Not Replace Input Size Limits

Backpressure limits the amount of data waiting between stages, but does not automatically limit the size of a single token or individual record. A single JSON string gigabytes long can still require massive memory if the application asks the parser to materialize it as a Java `String`.

With Jackson Core versions that support it, configure `StreamReadConstraints` to set limits for nesting depth, string length, and number length. Example:

    import com.fasterxml.jackson.core.JsonFactory;
    import com.fasterxml.jackson.core.StreamReadConstraints;
    import com.fasterxml.jackson.databind.ObjectMapper;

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

Limits must be chosen according to the data contract and the Jackson version in use. In addition to parser constraints, the HTTP/file upload layer should also limit total body size. Total document size and individual token size are two separate limits.

## 16. Choosing a Model by Requirement

| Scenario | Typically suitable design |
|---|---|
| Reading large file, light processing, sequential file write | Single `JsonParser` → `process` → `JsonGenerator` loop |
| CPU-heavy processing independent per record | Parser + bounded input queue + worker pool + bounded output queue |
| Array order must be preserved | Attach sequence numbers and bounded reorder buffer before a single writer |
| Downstream has a quota | Rate limiter combined with bounded queue |
| Asynchronous source and sink | Reactive Streams with explicit demand and bounded buffers |
| Highly variable record sizes | Bound by bytes or weight instead of item count alone |
| JSON contains huge individual tokens | Stream sub-content if possible and set appropriate `StreamReadConstraints` |

There is no single capacity or worker count right for every application. Start with the simplest model, measure throughput and latency, and add concurrency only after identifying the stage that needs parallelization.

## 17. Conclusion

Backpressure coordinates read, processing, and write rates by limiting how far data is allowed to get ahead of a slow stage. With Jackson, a pull loop using `JsonParser`, processing, and writing with `JsonGenerator` already creates natural synchronous backpressure: the parser only reads further when the program requests it. When splitting stages across multiple threads, use bounded queues or demand-based flow; a full queue must make the producer wait or apply a contract-approved policy. Queue limits, record sizes, concurrency, and batches must be measured alongside throughput, latency, and memory. As a result, the pipeline can process large data stably without turning high read speed into an unbounded backlog in the heap.
