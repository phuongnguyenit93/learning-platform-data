# Reading Large Data Incrementally Instead of Loading Everything

When processing a multi-gigabyte file, a query returning millions of records, or an HTTP response with a large payload, reading the entire dataset into a List or byte array can spike memory usage and introduce latency before processing even starts. A reactive pipeline can read and forward chunks of data on downstream demand, thereby keeping active data volume at a controllable level.

Incremental reading is not merely splitting a large list into smaller lists after loading everything. The I/O source must genuinely read incrementally; each chunk enters the pipeline on demand, finishes processing, and only then does reading proceed to the next chunk. For blocking I/O in Java, the read operation must be isolated off the event loop. For non-blocking reactive sources, demand must propagate end-to-end from subscriber to driver or data provider.

This lesson belongs to the **I/O Integration** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; the techniques in this lesson combine Mono, Flux, operators, schedulers, error handling, and Java pipeline testing.

The examples use Project Reactor and modern Java. Names such as repository, importService, or Record represent application components; add the corresponding imports, domain types, and storage APIs when applying them to a project.

## Learning objectives

After this lesson, you will be able to:

- Explain why readAllBytes, readAllLines, and collectList are unsuitable for very large or unbounded data sources.
- Create a Flux that reads a file line by line, opening the resource only upon subscription and closing it on complete, error, or cancel.
- Isolate blocking I/O with boundedElastic and distinguish it from non-blocking reactive I/O.
- Partition data into bounded batches for grouped writes or transmissions.
- Limit the number of concurrently processed batches and estimate retained memory.
- Test incremental reading, read errors, cancellation, and resource closure.

## 1. Why loading all data causes problems

Convenience APIs such as Files.readAllBytes, Files.readAllLines, or readString typically return the entire content after reading completes. Similarly, collectList retains every Flux element and emits a single List only when the source completes.

~~~java
List<String> allLines = Files.readAllLines(path);

Mono<List<Record>> allRecords =
    repository.findAll()
        .collectList();
~~~

For small datasets, this approach is simple and can work well. For large datasets, however, it creates several issues:

- **Memory grows with source size:** all bytes, lines, or objects must live in the heap simultaneously.
- **Latency before processing begins:** downstream starts working only after the entire read or collection finishes.
- **Garbage collection pressure:** allocating and retaining many large objects can increase GC pause time.
- **Unsuitable for long-lived streams:** a Flux that never completes prevents collectList from emitting and keeps accumulating.
- **Hard to cancel reading:** once a synchronous read has loaded all data, a later cancellation cannot reclaim the I/O cost already paid.

Incremental reading lets the pipeline process a smaller amount of data at any given moment. However, simply replacing List with Flux is not enough. If the source still calls readAllLines before constructing the Flux, all data is already loaded before backpressure can take effect.

## 2. Reading a file line by line with Flux

One way to read a file incrementally is to open a BufferedReader and create a Flux that emits one line per request. Reactor provides Flux.generate to produce synchronous signals step by step. Combined with using, the resource is opened per subscription and closed when the subscription ends.

~~~java
Flux<String> readLines(Path path) {
    return Flux.using(
        () -> {
            try {
                return Files.newBufferedReader(
                    path,
                    StandardCharsets.UTF_8
                );
            } catch (IOException error) {
                throw new UncheckedIOException(error);
            }
        },
        reader -> Flux.<String>generate(sink -> {
            try {
                String line = reader.readLine();

                if (line == null) {
                    sink.complete();
                } else {
                    sink.next(line);
                }
            } catch (IOException error) {
                sink.error(error);
            }
        }),
        reader -> {
            try {
                reader.close();
            } catch (IOException error) {
                throw new UncheckedIOException(error);
            }
        }
    ).subscribeOn(Schedulers.boundedElastic());
}
~~~

There are three key parts:

1. The resource supplier opens a fresh BufferedReader upon subscription. If the file cannot be opened, the exception is wrapped as a runtime error so the pipeline emits onError.
2. The source supplier uses Flux.generate to read one line per signal request. When readLine returns null, the source emits onComplete; if reading fails, it emits onError.
3. Cleanup closes the BufferedReader when the source completes, errors, or is canceled.

readLine is a blocking I/O operation. subscribeOn with boundedElastic shifts subscription and demand-driven reads from the synchronous source onto a scheduler suited for potentially blocking tasks. Never run blocking file reads on the WebFlux event loop or on a scheduler meant for short CPU work.

Flux.generate emits items one at a time in a synchronous loop tied to demand. If the subscriber requests only one item, the source does not need to pre-read the entire file. When the subscriber requests more, the generator keeps reading. This is the core difference compared to calling readAllLines first and wrapping it in a Flux afterward.

### Why must using be used?

If you open a BufferedReader outside and pass it into Flux.generate, the resource may not be closed when the subscriber cancels or a read fails. using binds reader ownership to the subscription:

- Each subscription opens its own reader.
- Complete closes the reader.
- Error closes the reader.
- Cancel closes the reader even before reaching end-of-file.

Do not share the same BufferedReader across multiple subscribers. A reader is mutable state that can only be read sequentially and has its own lifecycle. Placing reader creation inside the resource supplier gives every subscription an independent resource.

### When to use Flux.fromStream

For closeable Java Streams like Files.lines, using can manage the stream:

~~~java
Flux<String> lines =
    Flux.using(
        () -> {
            try {
                return Files.lines(path, StandardCharsets.UTF_8);
            } catch (IOException error) {
                throw new UncheckedIOException(error);
            }
        },
        Flux::fromStream,
        stream -> stream.close()
    ).subscribeOn(Schedulers.boundedElastic());
~~~

Files.lines reads lazily and the Stream must be closed. using guarantees a fresh stream is created for each subscription and closed along the consumption lifecycle. Do not create Files.lines before returning the Publisher and close it right away in a try-with-resources block, because the subscriber would receive an already-closed stream.

Use BufferedReader with Flux.generate when you want explicit per-read control and visibility into read behavior. Use Files.lines when line-oriented processing suffices and the Stream API fits your needs. Both examples use blocking I/O and therefore need an appropriate scheduler.

## 3. Demand and backpressure during reading

In Reactive Streams, downstream sends request(n) to signal how many items it can accept. When the file reader is built as above, each line emitted by the generator is one Flux item. The source can read incrementally on demand instead of loading the entire file.

You can observe demand:

~~~java
Flux<String> lines =
    readLines(path)
        .doOnRequest(n ->
            log.debug("Lines requested by downstream: {}", n)
        );
~~~

If downstream requests only 10 lines and cancels, the pipeline only needs to read the data corresponding to those consumed items, plus whatever buffering operators or the I/O layer may use. Do not assume every source reads strictly n items: some drivers use prefetch, byte-level read buffers, or internal queues.

Backpressure works only if the source can throttle emissions according to requests. For push callbacks that cannot pause, an adapter must choose buffer, drop, latest, or error based on business needs. Reading a file with Flux.generate is a synchronous source capable of honoring demand; a callback SDK continuously pushing data has different characteristics.

### limitRate is not a total memory bound

You can use limitRate to split requests sent upstream:

~~~java
Flux<Record> records =
    repository.findAll()
        .limitRate(128);
~~~

limitRate shapes how data is requested across an operator boundary. It does not impose a byte limit per object, control every internal driver queue, or replace downstream concurrency limits. Use it as part of demand design, then measure actual memory usage and source behavior.

## 4. Processing data in bounded batches

Many target systems perform better when receiving grouped data: writing multiple records in one transaction, sending multiple rows in one request, or processing a group of messages. You can use buffer(n) to gather up to n items into a List:

~~~java
Flux<ImportResult> importResults =
    readLines(path)
        .map(this::parseRecord)
        .buffer(500)
        .concatMap(
            batch -> importRepository.insertBatch(batch),
            1
        );
~~~

The pipeline reads lines incrementally, parses them into Records, batches up to 500 records, and calls the batch write operation. concatMap subscribes to the next batch only after the current batch-write Publisher finishes. This preserves batch processing order and caps in-flight batches sent to the repository at one for this subscription.

buffer(500) does not wait for 500 items before completing the whole pipeline. When the source completes, a partial final batch of fewer than 500 items is still emitted. If the source is a long-lived stream that never completes, an incomplete batch will wait until full; when wait time must be bounded, consider bufferTimeout.

### Limiting concurrency when writing multiple batches

If the repository supports parallel writes, you can use flatMap with bounded concurrency:

~~~java
Flux<ImportResult> importResults =
    readLines(path)
        .map(this::parseRecord)
        .buffer(500)
        .flatMap(
            batch -> importRepository.insertBatch(batch),
            4,
            1
        );
~~~

This example allows at most four batch-write Publishers to be active concurrently and sets prefetch per inner Publisher to one item. The prefetch parameter is not a byte bound; each batch can still be large. This can raise throughput when the target system handles parallelism well, while also increasing retained batches and connection usage.

Choose concatMap when order is needed and load is low. The concatMap overload above sets prefetch to one to limit how many batches are pre-requested from upstream. Choose flatMap with bounded concurrency when batches are independent and the target system has sufficient capacity. Do not use high concurrency merely to make the reader faster; if the target database or API is already overloaded, high concurrency inflates queues and latency.

### Estimating batch memory

A simple estimate:

\[
\text{Payload memory} \approx
\text{batch size}
\times
\text{average record size}
\times
\text{active batch count}
\]

If a batch holds 500 records, each averaging 2 KB, with up to four batches in flight, payload alone is around 4 MB. Real memory usage also includes object headers, references, strings, List structures, operator queues, prefetched items, and driver memory.

Besides item count, control record size. A single abnormally long CSV or JSON line of hundreds of megabytes can still consume huge memory even with a batch size of one. If record sizes are untrusted, enforce length limits or process by byte/chunk instead of reading full lines.

## 5. Reading by bytes or DataBuffer

Not all data fits line boundaries. Binary files, videos, images, or HTTP bodies can be read in byte chunks. In Spring WebFlux, DataBufferUtils can read a Resource into a Flux<DataBuffer> with a configurable buffer size:

~~~java
Flux<DataBuffer> chunks =
    DataBufferUtils.read(
        resource,
        bufferFactory,
        16 * 1024
    );
~~~

Each DataBuffer holds one chunk of data. The 16 KB size here is the read buffer size, not a total memory limit for the entire pipeline. If downstream processes slowly or maintains deep queues, many DataBuffers can still coexist.

DataBuffer has its own memory management rules, especially with pooled buffers. The consumer must release each buffer after reading, or retain it properly when transferring ownership to another asynchronous step. Never release too early while a later step still needs the data; likewise, never forget to release on error or cancellation. Whenever possible, prefer WebFlux APIs that already manage DataBuffer lifecycle rather than manipulating reference counts without understanding the contract.

### UTF-8 boundaries can span two chunks

When reading by bytes, never assume each chunk ends cleanly on a character or line boundary. A multi-byte UTF-8 character can be split across two DataBuffers. Likewise, a line of text can span multiple chunks.

To convert byte chunks into text, use a decoder that preserves incomplete trailing bytes across reads while handling line delimiters across buffer boundaries. Do not call new String(chunk, UTF_8) independently per chunk if data can be sliced mid-character. For ordinary line-delimited text files, BufferedReader already handles decoding and line boundaries and is usually simpler.

## 6. Reading database results incrementally

A database query can return a huge number of rows. If the driver supports reactive streaming, keep the result as a Flux so demand propagates to the driver:

~~~java
Flux<CustomerRecord> customers =
    customerRepository.findAllActive()
        .map(this::toCustomerRecord);
~~~

Do not call collectList if the application can process records one by one or in batches. If you need to write to another system, combine buffer and bounded concatMap/flatMap as shown above.

However, a Flux return signature does not guarantee the driver does not load the entire result set into memory. Verify the driver and fetch/cursor settings:

- Does the driver genuinely fetch incrementally from the database?
- Is fetch size or cursor mode configured appropriately?
- Does the connection remain open throughout consumption?
- Does cancellation close the cursor and return the connection to the pool?
- Does the transaction remain valid while downstream processes slowly?

With traditional JDBC, ResultSet is typically a blocking API requiring connection, statement, and cursor management. You can isolate it on boundedElastic and close resources in using, but you must verify the driver genuinely streams per fetch size. Wrapping an already fully buffered ResultSet into a Flux does not reduce memory usage.

With R2DBC or other reactive drivers, demand can propagate to the data source, yet you still must consult driver documentation on fetch, prefetch, and transaction lifecycle. A sound reactive pipeline manages both resources and data retained in the driver, not just Reactor operators.

## 7. Streaming large HTTP responses

In WebFlux, a controller can return a Flux instead of building a large List:

~~~java
@GetMapping(value = "/export", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ExportRow> exportRows() {
    return exportService.streamRows();
}
~~~

WebFlux can write elements incrementally as downstream and the network connection are ready to accept them. This avoids allocating a full collection in the controller. For JSON arrays or file downloads, choose a media type and encoder matching the protocol expected by clients; TEXT_EVENT_STREAM is only an example for event streams, not the default format for every file export.

A streaming response does not guarantee the whole system chain uses bounded memory. Check:

- Does the service return a genuinely incremental Flux, or did it call collectList earlier?
- Does the encoder buffer the entire content or write incrementally?
- If the client reads slowly, does backpressure propagate back to the source?
- Does any proxy or gateway buffer the response?
- When the client disconnects, are the database query or file read canceled and released?

If clients download files, consider streaming DataBuffers or byte chunks with clear release rules. If the response requires Content-Length, the size may need to be known beforehand; for unknown lengths, use chunked transfer encoding or an appropriate streaming protocol.

## 8. Handling errors during incremental reading

I/O errors can happen when opening a file, midway through reading, or when closing resources. The pipeline must preserve the original error and decide whether one error stops the entire job or only skips a single record.

In the Flux.generate example, read errors are emitted via sink.error. Then using closes the reader and downstream receives onError. If an invalid line may be skipped, handle the error in the parse step per an explicit policy:

~~~java
Flux<ParsedRecord> parsed =
    readLines(path)
        .index()
        .flatMap(tuple -> {
            long lineNumber = tuple.getT1();
            String line = tuple.getT2();

            return Mono.fromCallable(() -> parse(line))
                .onErrorResume(error -> {
                    log.warn(
                        "Skipping line {} due to invalid data",
                        lineNumber,
                        error
                    );
                    return Mono.empty();
                });
        });
~~~

This example skips the malformed record and continues with the next line. Use this only when business rules allow skipping invalid lines and there is somewhere to record the details for correction or reconciliation. For financial or audit data, you may need to abort the entire import or route errors to a dead-letter stream rather than silently dropping them.

If errors come from the database or network, retries are safe only when the operation is idempotent or uses deduplication keys. When a batch was partially written before retrying the entire batch, understand the transaction boundaries and idempotency of the target API.

## 9. Cancellation must stop reading and release resources

A subscriber may stop needing data—for example, when a client disconnects or a user cancels an import. Cancellation should propagate upstream through the pipeline to stop the source if supported.

For a reader managed by using, cancellation closes the BufferedReader. For a database cursor, the driver should receive cancellation and release the cursor/connection. For DataBuffers, held buffers must be released according to ownership. For callback SDKs, the adapter must unregister.

Not every already-started I/O operation stops immediately. A blocking read may be waiting inside the OS or driver; cancellation may only take effect after the call returns. Configure timeouts and choose cancellable APIs when stop latency is important.

Avoid using doOnCancel as the sole ownership mechanism for resources created outside the pipeline. Use using or usingWhen to tie resources to the subscription; use hooks like doOnCancel for observation or supplementary metrics.

## 10. Testing incremental reading and resource cleanup

Test at least these cases:

- Reading the entire file and receiving completion.
- Empty file.
- File-open error or mid-stream read error.
- Subscriber requesting only a few lines and then canceling.
- Multiple subscriptions opening separate readers.
- Partial final batch still being processed.
- Slow downstream and bounded concurrency.

You can verify demand on a simple Flux source before integrating file I/O:

~~~java
AtomicInteger produced = new AtomicInteger();

Flux<Integer> source =
    Flux.range(1, 100)
        .doOnNext(value -> produced.incrementAndGet());

StepVerifier.create(source, 0)
    .thenRequest(3)
    .expectNext(1, 2, 3)
    .thenCancel()
    .verify();

assertEquals(3, produced.get());
~~~

This example confirms the range source emits only three items when the subscriber requests three items and cancels. With real file sources, buffering or prefetch layers can make actual read counts differ from items observed downstream; therefore, measure at the exact boundary under test.

### Testing that the reader closes on cancel

You can extract the resource supplier to test with a fake reader or wrapper tracking close:

~~~java
AtomicBoolean closed = new AtomicBoolean();

Flux<String> source = Flux.using(
    () -> new BufferedReader(new StringReader("one\ntwo\nthree")) {
        @Override
        public void close() throws IOException {
            closed.set(true);
            super.close();
        }
    },
    reader -> Flux.<String>generate(sink -> {
        try {
            String line = reader.readLine();
            if (line == null) {
                sink.complete();
            } else {
                sink.next(line);
            }
        } catch (IOException error) {
            sink.error(error);
        }
    }),
    reader -> {
        try {
            reader.close();
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }
);

StepVerifier.create(source)
    .expectNext("one")
    .thenCancel()
    .verify();

assertTrue(closed.get());
~~~

The test reads one line and cancels. The closed flag confirms cleanup ran. In integration tests, use real temporary files and verify the file can be reopened or deleted after cancellation, especially on Windows where an open handle prevents deletion.

### Testing the final batch

~~~java
StepVerifier.create(
        Flux.range(1, 7)
            .buffer(3)
    )
    .expectNext(List.of(1, 2, 3))
    .expectNext(List.of(4, 5, 6))
    .expectNext(List.of(7))
    .verifyComplete();
~~~

The source has seven items, so it emits two full batches of three items and a final batch of one item upon completion. This prevents losing trailing items when the last batch is partial.

## 11. Common mistakes when reading large data

**Creating a Flux after loading the entire content.** Flux.just(Files.readAllLines(path)) still holds the whole List in memory. Create an incremental source instead.

**Using collectList to turn a large source into a List.** Use only when there is an explicit bound and the size fits in memory.

**Running blocking I/O on the event loop.** Move blocking operations onto boundedElastic or choose non-blocking reactive I/O APIs.

**Not closing streams on cancel.** Manage readers, streams, cursors, and connections with using/usingWhen.

**Using large buffers without accounting for item size.** Bounding item count is insufficient if individual items can be huge; consider byte limits or record size limits.

**Using unbounded flatMap for batch writes.** High concurrency can overload the database, connection pool, and memory. Pick limits grounded in target system capacity.

**Assuming a Flux-returning driver always streams truly.** Check fetch size, cursors, prefetch, and cancellation in driver documentation.

**Decoding chunks independently.** UTF-8 characters and text lines can split across two buffers. Use stateful decoders or line-oriented reading APIs.

**Skipping parse errors without an audit trail.** Record line numbers, causes, and data needed for reconciliation; skip only when business rules permit.

## 12. Workflow for designing an incremental I/O pipeline

Before implementing, verify:

1. **Does the source genuinely stream?** Inspect the read API, database driver, or HTTP client; avoid building a full List before constructing the Flux.
2. **What is the unit of data?** Line, record, byte chunk, DataBuffer, or batch.
3. **Is the I/O blocking?** Use boundedElastic to isolate blocking operations; keep native reactive APIs if the source supports non-blocking I/O.
4. **Who owns the resource?** Open per subscription and close on complete, error, and cancel.
5. **How far does demand propagate?** Check prefetch and queues across operators, drivers, clients, and proxies.
6. **How are batches and concurrency bounded?** Choose batch size, concurrent task limits, and slow-downstream policies.
7. **What is the peak retained memory?** Include payloads, object graphs, queues, and active buffers.
8. **At which layer are errors handled?** Distinguish whole-source I/O errors from single-record errors.
9. **Does cancellation stop actual work?** Check cancellation capabilities of drivers and external APIs.
10. **Have edge cases been tested?** Empty files, very long lines, mid-stream errors, final partial batch, cancellation, and slow consumers.

Incremental reading is an end-to-end pipeline property. If any layer collects all data, introduces unbounded queues, or leaks resources after cancellation, memory and stop-latency benefits are lost.

## 13. Practice exercise

A service needs to import an 8 GB CSV file into a database. The file has one header line, and each data line represents a transaction. The database has a reactive batch-write API; each batch should hold at most 400 records. The client can cancel the import, and some lines may be malformed.

Design a pipeline that satisfies these requirements:

1. Use BufferedReader or Files.lines for incremental reading; explain why readAllLines is unsuitable.
2. Skip the header line without loading the entire file.
3. Parse each line and record the line number if parsing fails.
4. Group at most 400 records per batch.
5. Choose concatMap or flatMap with bounded concurrency for database writes; explain the impact on ordering and active batch count.
6. Ensure the reader is closed when the import completes, fails, or is canceled by the client.
7. Define how a final partial batch of fewer than 400 items is handled.
8. Propose metrics: bytes/lines read, valid records, failed lines, successful batches, write duration, and cancellation count.
9. Write StepVerifier tests for a small file, parse failures, and cancellation after a few lines.

A solid design keeps data incremental from source to database, sets explicit limits on batches and concurrent work, and releases resources on every termination path. If the import must continue after the client disconnects, decouple the import job from the HTTP request lifecycle and manage it as a stateful background job.

## Conclusion

Reading large data incrementally avoids holding a full copy of the source in the heap and lets downstream start processing early. For blocking I/O, you can combine BufferedReader or Files.lines with using and boundedElastic; for reactive sources, verify that the driver genuinely supports streaming and demand. buffer creates bounded batches, while concatMap or concurrency-limited flatMap controls in-flight batches. End-to-end management of resources, backpressure, errors, and cancellation is what makes incremental reading reliable in reactive Java applications.
