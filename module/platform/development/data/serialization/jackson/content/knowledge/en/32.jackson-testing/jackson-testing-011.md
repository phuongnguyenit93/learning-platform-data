# Testing Resource Limits with Controlled Data

When an application reads JSON from files, HTTP requests, message brokers, or partner systems, payload size and structure are not fully under its control. Payloads can contain huge strings, numbers with thousands of digits, deeply nested objects, or arrays with millions of elements. Without limits, parsers and application layers can exhaust memory, CPU, time, or downstream resources.

Resource-limit testing must prove that the application accepts data within published thresholds and rejects data exceeding those thresholds predictably. In Jackson, reading limits can be configured via `StreamReadConstraints`. Other limits—such as total request size, record count, batch size, queue capacity, processing time, and concurrency—usually must be enforced in layers wrapping the parser or in application logic.

A key principle is using **controlled generated data**. Unit tests do not need to allocate gigabyte strings or deliberately crash the JVM heap. Configure small thresholds in tests, construct inputs right at the threshold and one unit past it, and assert the behavior. Load testing and memory profiling are separate activities using larger yet still bounded datasets.

## 1. Why Test Resource Limits?

Jackson parses JSON flexibly, but that does not mean every payload is safe to process unboundedly. Several scenarios can cause resource exhaustion:

- A string spanning tens or hundreds of megabytes.
- An integer or decimal with an enormous number of digits.
- Deeply nested objects or arrays forcing the parser to maintain nesting state.
- An array holding a massive number of records.
- An object containing huge numbers of properties.
- A large overall request even when each individual token is valid.
- A small compressed file expanding into massive uncompressed data.
- Concurrent valid requests exhausting aggregate memory or CPU.
- A producer outpacing a consumer, growing queues or task lists without bound.

Checking only that JSON is syntactically valid leaves the application vulnerable to valid yet oversized payloads. Therefore, tests must cover syntax, parser limits, and application-layer limits.

## 2. Distinguishing Parser Limits from Application Limits

Not all limits belong in Jackson. Place each limit at the layer with enough context to enforce it.

| Limit category | Example | Appropriate control layer |
|---|---|---|
| Structural depth | Object nested 30 levels deep | Jackson Core parser |
| String token length | A field with 2 MB of text | Jackson Core parser |
| Number token length | A number with 5,000 digits | Jackson Core parser |
| Total request/file bytes | 100 MB payload | HTTP server, upload layer, or bounded stream |
| Record count | Array with 5 million elements | Application streaming logic |
| Properties per object | Object with too many keys | Parser/token counter or schema/domain validation |
| Batch size | 50,000 objects in one batch | Application service |
| Queue/concurrency | 10,000 pending tasks | Executor, bounded queue, or backpressure |
| Decompressed size | GZIP expanding to gigabytes | Limit on stream after decompression |
| Processing time | Long-running import | Job deadline, timeout, or cancellation |
| Output JSON size | Export exceeding quota | Bounded output stream or storage-layer quota |

`StreamReadConstraints` bounds specific token and structural characteristics of JSON. It does not replace request size limits on reverse proxies, web servers, or API gateways. Nor does it bound how many records a business service processes or how many bytes are written to output files.

## 3. StreamReadConstraints in Jackson

In Jackson Core 2.15 and later, `StreamReadConstraints` provides parser thresholds. Commonly configured limits include:

- `maxNestingDepth`: maximum object/array nesting depth.
- `maxStringLength`: maximum string token length.
- `maxNumberLength`: maximum number token length.

Exact APIs and defaults can vary across Jackson versions. Consult the Javadoc for the dependency version used in your project. The example below uses Jackson Core APIs supporting `StreamReadConstraints`:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(8)
    .maxStringLength(128)
    .maxNumberLength(32)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

This mapper uses a parser factory with those configured limits. You can create separate mappers with different limits for different contracts. Complete mapper/factory configuration before using or sharing across threads.

Do not arbitrarily modify JVM-wide defaults in tests. Some versions expose APIs to override global default constraints; altering them can affect other tests or mappers in the same process. Prefer configuring constraints on the specific `JsonFactory` of the mapper under test.

## 4. Testing at the Limit and One Unit Beyond

A good limit test typically covers at least two cases:

1. Input within the limit, which must be accepted.
2. Input exceeding the limit, which must be rejected with the appropriate exception.

If the string limit is 8 characters, test an 8-character string and a 9-character string. If the number limit is 12 characters, test 12- and 13-character tokens. This verifies the exact boundary far better than using arbitrarily huge data.

Test pattern:

~~~java
@Test
void acceptsStringAtConfiguredLimit() throws Exception {
    ObjectMapper mapper = mapperWithStringLimit(8);

    String value = mapper.readValue("\"12345678\"", String.class);

    assertEquals("12345678", value);
}

@Test
void rejectsStringAboveConfiguredLimit() {
    ObjectMapper mapper = mapperWithStringLimit(8);

    assertThrows(
        StreamConstraintsException.class,
        () -> mapper.readValue("\"123456789\"", String.class)
    );
}
~~~

Mapper helper:

~~~java
private ObjectMapper mapperWithStringLimit(int maxLength) {
    JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
            StreamReadConstraints.builder()
                .maxStringLength(maxLength)
                .build()
        )
        .build();

    return new ObjectMapper(factory);
}
~~~

These examples assume a Jackson version supporting the builder and `StreamConstraintsException`. If your project version differs, adjust imports/APIs per its Javadoc. Tests should assert the exception type or a stable superclass per version contract; avoid relying on exact message strings since wording can change across releases.

## 5. Testing String Token Length

A long string token can create memory pressure while the parser buffers token content. Set the threshold to match the largest field permitted by the contract.

~~~java
private ObjectMapper mapperWithStringLimit(int maxLength) {
    JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
            StreamReadConstraints.builder()
                .maxStringLength(maxLength)
                .build()
        )
        .build();

    return new ObjectMapper(factory);
}
~~~

Boundary test:

~~~java
@Test
void stringLengthBoundaryIsEnforced() throws Exception {
    ObjectMapper mapper = mapperWithStringLimit(16);

    assertEquals(
        "abcdefghijklmnop",
        mapper.readValue("\"abcdefghijklmnop\"", String.class)
    );

    assertThrows(
        StreamConstraintsException.class,
        () -> mapper.readValue(
            "\"abcdefghijklmnopq\"",
            String.class
        )
    );
}
~~~

The string token limit is not a total JSON size limit. A document can contain many strings, each under the threshold, yet consume vast total bytes. Control total request/file size at another layer.

When testing Unicode, verify how your Jackson version measures token length and use ASCII inputs for basic boundary tests. Add separate Unicode tests for multi-byte data and surrogate pairs, without assuming UTF-8 byte length always equals the character units counted by the parser.

## 6. Testing Number Token Length

JSON payloads can contain extremely long number tokens:

~~~json
{
  "accountNumber": 1234567890123456789012345678901234567890
}
~~~

Even when the application does not need that much precision, the parser still processes the token. Use `maxNumberLength` to bound the number of characters in a number token before converting to a Java type.

~~~java
private ObjectMapper mapperWithNumberLimit(int maxLength) {
    JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
            StreamReadConstraints.builder()
                .maxNumberLength(maxLength)
                .build()
        )
        .build();

    return new ObjectMapper(factory);
}
~~~

Test:

~~~java
@Test
void rejectsNumberTokenAboveConfiguredLimit() {
    ObjectMapper mapper = mapperWithNumberLimit(12);

    assertThrows(
        StreamConstraintsException.class,
        () -> mapper.readValue(
            "1234567890123",
            BigInteger.class
        )
    );
}
~~~

Do not confuse token limits with business limits. A short number token can still represent a value exceeding account limits or order quantities. After parsing, domain logic must still validate range, scale, sign, and invariants.

If an API requires monetary values with a specific scale, check `BigDecimal.scale()` or run appropriate validation. `maxNumberLength` does not replace currency rules.

## 7. Testing Nesting Depth

JSON permits nested objects and arrays:

~~~json
{
  "a": {
    "b": {
      "c": {
        "value": 1
      }
    }
  }
}
~~~

Excessive nesting increases parser state and stresses downstream processing. Use `maxNestingDepth` to set a limit.

Helper generating nested arrays of a given depth:

~~~java
private String nestedArray(int depth) {
    return "[".repeat(depth) + "0" + "]".repeat(depth);
}
~~~

Boundary test:

~~~java
@Test
void nestingDepthLimitIsEnforced() throws Exception {
    ObjectMapper mapper = mapperWithNestingLimit(8);

    assertDoesNotThrow(
        () -> mapper.readTree(nestedArray(8))
    );

    assertThrows(
        StreamConstraintsException.class,
        () -> mapper.readTree(nestedArray(9))
    );
}
~~~

Different depth-counting conventions can cause confusion about whether the root structure counts as level 0 or level 1. Use simple structured inputs, verify your Jackson version's semantics, and place tests at the actual boundary. Avoid complex nested examples where levels are hard to count.

Test both objects and arrays if the application accepts both. Nesting constraints apply to the parser, not just a single DTO type.

## 8. Using a Dedicated Factory per Policy

Not every endpoint needs the same thresholds. For instance, a small webhook might enforce an 8 KB string limit, while file imports allow longer description fields. Create distinct mappers:

~~~java
ObjectMapper smallPayloadMapper = mapperWithLimits(
    16,
    8_192,
    64
);

ObjectMapper importMapper = mapperWithLimits(
    32,
    65_536,
    128
);
~~~

Helper:

~~~java
private ObjectMapper mapperWithLimits(
        int maxDepth,
        int maxStringLength,
        int maxNumberLength) {

    JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
            StreamReadConstraints.builder()
                .maxNestingDepth(maxDepth)
                .maxStringLength(maxStringLength)
                .maxNumberLength(maxNumberLength)
                .build()
        )
        .build();

    return new ObjectMapper(factory);
}
~~~

Test verifying independent policies:

~~~java
@Test
void resourcePoliciesAreScopedToTheirMapper() throws Exception {
    ObjectMapper strict = mapperWithLimits(8, 8, 8);
    ObjectMapper import = mapperWithLimits(16, 32, 16);

    String input = "\"a-string-longer-than-eight\"";

    assertThrows(
        StreamConstraintsException.class,
        () -> strict.readValue(input, String.class)
    );

    assertEquals(
        "a-string-longer-than-eight",
        import.readValue(input, String.class)
    );
}
~~~

Per-policy configuration avoids mutating global state. It also clearly expresses the contract boundary of each data flow. Avoid creating a new mapper for every single record; create one per policy and reuse it.

## 9. Generating Controlled Test Data

Do not store huge test files in the repository just to test limits. Generate inputs parametrically:

~~~java
private String repeatedJsonString(int length) {
    return "\"" + "x".repeat(length) + "\"";
}

private String repeatedNumber(int digits) {
    return "7".repeat(digits);
}

private String nestedArray(int depth) {
    return "[".repeat(depth) + "0" + "]".repeat(depth);
}
~~~

These helpers produce deterministic, easy-to-read inputs. Tests can adjust `length`, `digits`, or `depth` to verify right at the threshold and beyond it.

For multi-record datasets, use `JsonGenerator` to stream to a temporary file instead of concatenating all JSON in a `StringBuilder`. That avoids allocating an extra large copy in the test heap.

~~~java
private void writeOrders(Path path, int count) throws IOException {
    try (OutputStream output = Files.newOutputStream(path);
         JsonGenerator generator = mapper.getFactory().createGenerator(output)) {

        generator.writeStartArray();

        for (int i = 0; i < count; i++) {
            generator.writeStartObject();
            generator.writeStringField("id", "ORD-" + i);
            generator.writeNumberField("amount", i * 100L);
            generator.writeEndObject();
        }

        generator.writeEndArray();
    }
}
~~~

This helper can produce 10,000, 100,000, or whatever number of records the test requires. There is no need to instantiate millions of Java objects at once; the generator streams each object directly to the file.

## 10. Testing Record Counts at the Application Layer

`StreamReadConstraints` is not a total array-element counter for every use case. If a contract allows at most 100,000 records, the application must count while streaming:

~~~java
long processed = 0;
long maxRecords = 100_000;

try (MappingIterator<Order> iterator = reader.readValues(input)) {
    while (iterator.hasNextValue()) {
        if (processed >= maxRecords) {
            throw new TooManyRecordsException(maxRecords);
        }

        Order order = iterator.nextValue();
        validate(order);
        process(order);
        processed++;
    }
}
~~~

Checking the limit before binding the next element prevents the application from instantiating objects beyond the cap. The parser still advances far enough to check if another element exists; that does not mean it materializes the entire next record.

Tests can use a small threshold such as 3 records:

~~~java
@Test
void stopsBeforeProcessingRecordAboveApplicationLimit() throws Exception {
    Path file = tempDir.resolve("orders.json");
    writeOrders(file, 4);

    AtomicInteger processed = new AtomicInteger();

    assertThrows(
        TooManyRecordsException.class,
        () -> importOrders(file, 3, order -> processed.incrementAndGet())
    );

    assertEquals(3, processed.get());
}
~~~

This test confirms the application stops before processing the fourth record. If the requirement is to reject the entire file before causing any side effects, perform a staging/validation pass before committing; streaming directly into business services does not provide atomicity on its own.

## 11. Testing Bounded Batch Sizes

A pipeline can stream inputs yet still build oversized batches. Assert the invariant that batches never exceed the threshold:

~~~java
@Test
void neverSendsBatchLargerThanConfiguredSize() throws Exception {
    Path file = tempDir.resolve("orders.json");
    writeOrders(file, 1_003);

    List<Integer> observedSizes = new ArrayList<>();

    importInBatches(file, 100, batch -> {
        observedSizes.add(batch.size());
    });

    assertEquals(
        List.of(100, 100, 100, 100, 100, 100, 100, 100, 100, 100, 3),
        observedSizes
    );
}
~~~

This example assumes `importInBatches` flushes full batches and emits a smaller final batch. In real tests, verify additionally:

- Batches are never empty.
- Total sent records equal successfully read records.
- No records are duplicated or dropped.
- Batches are cleared after downstream finishes.
- When downstream throws an error, the pipeline stops or retries per policy.
- No asynchronous task holds a reference to a reused batch list.

If the pipeline uses queues or executors, test in-flight task counts and queue capacity as well, not just batch list sizes.

## 12. Testing Total Input Byte Limits

A JSON document can contain many small fields yet have a huge total byte size. Enforce total byte limits at the HTTP/upload/file boundary. `Content-Length` is useful for early rejection, but should not be the sole defense because chunked/streaming requests or untrusted headers may omit accurate lengths.

You can use a counting/bounded stream at the application layer to track actual bytes read:

~~~text
HTTP upload / file
       |
       v
Byte-counting boundary
       |
       +--> bytes within quota --> Jackson parser
       |
       +--> quota exceeded --> reject and close
~~~

A bounded wrapper must handle reaching the exact limit properly: if the source has another byte available, it must signal quota exceeded; if EOF occurs exactly at the quota, the input remains valid. When the parser does not consume up to EOF, the application must also ensure the upload layer enforces the quota or inspects the full source per contract.

Do not rely on `maxStringLength` as a substitute for total byte limits. An array containing millions of small fields can still consume large amounts of data.

Total-byte tests should use a small stream with a small quota, such as 64 bytes. You do not need gigabyte files to prove a wrapper rejects the 65th byte.

## 13. Testing Decompressed Data Limits

When an application accepts GZIP-compressed JSON, distinguish:

- Compressed input size.
- Decompressed stream size.
- JSON token and structural sizes.

A 1 MB compressed file can expand into hundreds of megabytes. Enforcing limits only on the compressed upload is insufficient. Quotas must apply after `GZIPInputStream` to cap the actual bytes delivered to the parser.

~~~java
try (InputStream file = Files.newInputStream(path);
     InputStream gzip = new GZIPInputStream(file);
     InputStream bounded = new DecompressedByteLimitInputStream(gzip, maxBytes)) {

    parseJson(bounded);
}
~~~

`DecompressedByteLimitInputStream` is an application wrapper, not a built-in Jackson class. It counts bytes returned to the parser and throws when the quota is exceeded.

Tests should generate small compressed payloads whose decompressed output exceeds the threshold. Use a short payload just large enough to trigger the quota logic without creating an actual compression bomb. Also test valid compressed input whose decompressed size equals the exact quota.

## 14. Testing Property and Token Counts

An object can contain massive numbers of properties even when each property is tiny:

~~~json
{
  "field0001": 1,
  "field0002": 2,
  "field0003": 3
}
~~~

Not every Jackson version provides a built-in `StreamReadConstraints` limit directly for total properties or total tokens in a document. If the contract requires bounding these, count tokens while streaming with `JsonParser`, or enforce schema and byte limits at the application layer.

Example simple token counter:

~~~java
long tokenCount = 0;
long maxTokens = 100_000;

try (JsonParser parser = factory.createParser(input)) {
    JsonToken token;

    while ((token = parser.nextToken()) != null) {
        tokenCount++;

        if (tokenCount > maxTokens) {
            throw new JsonTokenLimitException(maxTokens);
        }

        // Bind only required branches.
    }
}
~~~

Token counting is an application-layer processing limit. The parser still reads tokens in order to count them, so it does not replace byte limits or timeouts. If you only need to limit the number of properties per object, count field names per object scope and reset counters when the object closes.

Test with an object having a small limit—for example, limit 10 with an 11-field input. Confirm the parser rejects it before the application processes the object. If binding directly through Databind, you may need a custom deserializer or token-level wrapper to enforce this policy.

## 15. Testing Output Limits

Read limits and write limits are separate concerns. An application can receive valid input yet produce output exceeding storage or response size quotas.

Wrap `OutputStream` to count written bytes. Once bytes exceed the quota, the wrapper throws `IOException`; the writer must close and any temporary file must not be published.

~~~text
SequenceWriter
     |
     v
Byte-counting output stream
     |
     +--> within quota --> temporary file
     |
     +--> over quota --> fail export
~~~

Do not assume `StreamWriteConstraints` caps total output bytes. Jackson versions may offer write-depth constraints, whereas total byte quotas, array element counts, and file sizes generally remain the responsibility of the application or storage layer.

If write nesting constraints are needed and supported by your Jackson version via `StreamWriteConstraints`, configure them on a dedicated factory and check the version's Javadoc. Never confuse write depth limits with total output size limits.

## 16. Testing Write Nesting Limits

An object graph built by internal code may exceed desired nesting depth. If the application needs this protection, check `StreamWriteConstraints` support in your Jackson version.

Example configuration on versions offering the API:

~~~java
StreamWriteConstraints writeConstraints =
    StreamWriteConstraints.builder()
        .maxNestingDepth(8)
        .build();

JsonFactory factory = JsonFactory.builder()
    .streamWriteConstraints(writeConstraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

Construct a nested object/collection at controlled depth and assert serialization succeeds at the threshold and fails beyond it. Keep test structures small so tests do not depend on JVM stack exhaustion.

If your current version lacks `StreamWriteConstraints`, do not assume the API exists. Validate object-graph depth at the domain layer before serializing, or upgrade Jackson following your project's dependency process.

## 17. Never Test by Waiting for OutOfMemoryError

A test like this is unreliable:

~~~java
@Test
void hugeJsonEventuallyRunsOutOfMemory() {
    String huge = "x".repeat(Integer.MAX_VALUE);
    mapper.readValue(huge, String.class);
}
~~~

It can crash the entire test JVM before reaching an assertion. Outcomes depend on heap size, garbage collector, JDK, CI machine, and timing. `OutOfMemoryError` can also leave subsequent tests running in a corrupted environment.

Never use OOM as a pass/fail criterion for unit tests. Instead:

- Configure small parser limits in tests.
- Generate inputs at the limit and one unit past the limit.
- Assert the specific exception.
- Verify the application processes no records beyond the limit.
- Measure peak heap in dedicated performance tests.
- Run benchmarks in separate processes/JVMs with controlled heap and timeouts.

The goal of unit tests is verifying policy enforcement, not exhausting JVM memory.

## 18. Testing Streaming Without Building a Huge List

To verify that an application streams records sequentially, generate a temporary file with `JsonGenerator`, then read via `MappingIterator` while keeping only a counter or a small batch.

~~~java
@Test
void streamsGeneratedArrayWithoutCollectingAllRows() throws Exception {
    Path file = tempDir.resolve("orders.json");
    int expected = 20_000;
    writeOrders(file, expected);

    long processed = 0;
    int batchSize = 250;
    List<Order> batch = new ArrayList<>(batchSize);

    try (InputStream input = Files.newInputStream(file);
         MappingIterator<Order> rows =
             mapper.readerFor(Order.class).readValues(input)) {

        while (rows.hasNextValue()) {
            batch.add(rows.nextValue());

            if (batch.size() == batchSize) {
                processed += batch.size();
                batch.clear();
            }
        }

        processed += batch.size();
    }

    assertEquals(expected, processed);
}
~~~

This test does not prove absolute peak heap, yet it proves the code path reads sequentially and batches without accumulating all records in one collection. To verify memory profiles, run dedicated performance tests with larger datasets, explicit heap caps, and profiling tools.

Do not write tests that internally call `readAll()` or accumulate all rows into a list while claiming to verify `MappingIterator` streaming. When testing streaming, the test harness itself must stay bounded in memory.

## 19. Testing InputStreams That Deliver Small Chunks

Network and file streams do not always deliver all requested bytes in a single `read()` call. A valid `InputStream` can return one or a few bytes at a time before continuing.

Create a test wrapper returning at most one or a few bytes per read to verify the parser handles buffer boundaries cleanly:

~~~java
final class SmallChunkInputStream extends FilterInputStream {
    private final int maxChunk;

    SmallChunkInputStream(InputStream delegate, int maxChunk) {
        super(delegate);
        this.maxChunk = maxChunk;
    }

    @Override
    public int read(byte[] buffer, int offset, int length)
            throws IOException {
        return super.read(
            buffer,
            offset,
            Math.min(length, maxChunk)
        );
    }
}
~~~

Test usage:

~~~java
@Test
void parserHandlesInputDeliveredInSmallChunks() throws Exception {
    byte[] json = """
        [{"id":"ORD-1","amount":100.00},
         {"id":"ORD-2","amount":200.00}]
        """.getBytes(StandardCharsets.UTF_8);

    try (InputStream source = new ByteArrayInputStream(json);
         InputStream chunked = new SmallChunkInputStream(source, 2);
         MappingIterator<Order> rows =
             mapper.readerFor(Order.class).readValues(chunked)) {

        assertEquals("ORD-1", rows.nextValue().getId());
        assertEquals("ORD-2", rows.nextValue().getId());
        assertFalse(rows.hasNextValue());
    }
}
~~~

This tests reading across buffer boundaries, not throughput or memory limits. It also catches custom code that erroneously assumes `read()` always fills the entire requested buffer.

## 20. Testing Multiple Concurrent Requests

A single payload may remain within limits while concurrent payloads overload the system. Test concurrency policies at the service/executor layer.

Example limiting concurrent import jobs with a semaphore:

~~~java
private final Semaphore permits = new Semaphore(4);

public ImportResult importFile(Path path) {
    if (!permits.tryAcquire()) {
        throw new ImportCapacityExceededException();
    }

    try {
        return doImport(path);
    } finally {
        permits.release();
    }
}
~~~

Tests use latches to hold active jobs, confirming at most four jobs enter processing and the next request is rejected or queued per policy. Do not use arbitrary `Thread.sleep()` calls to test race conditions; use `CountDownLatch`, `CyclicBarrier`, or controlled test executors.

If a service runs across multiple instances, an in-JVM semaphore limits only each instance. System-wide quotas belong at gateways, distributed rate limiters, queues, or schedulers.

## 21. Bounded Property-Based Testing and Fuzzing

Beyond hand-written boundary tests, property-based testing can generate diverse structured inputs:

- Strings with lengths from 0 up to threshold plus a small margin.
- Number tokens with minus signs, decimals, and exponents.
- Objects/arrays with varying nesting depths.
- Arrays mixing valid records with invalid records.
- Unknown field names, duplicate fields, and missing fields.
- Unicode, escape sequences, and valid control characters.

Use fixed seeds or log seeds on failure to reproduce bugs. Bound generated data sizes and iteration counts so tests stay fast and stable in CI.

Fuzzing should not run unboundedly inside regular unit-test suites. Separate it into nightly jobs or dedicated security tests with timeouts, memory limits, and saved failure corpora.

## 22. Testing Processing Time

A payload might violate zero token limits yet still force business logic to run far too long—for example, triggering a database query or external service call per record.

Jackson is not the only place for timeouts. Bound:

- Total import/export execution time.
- Stream reading duration.
- Per-record or per-batch processing time.
- Downstream wait time.
- Queue or semaphore wait time.
- Retry duration.

Timeout tests should use mock/stub dependencies that block deterministically via latches or inject controlled delays. Avoid real network calls or long sleeps in unit tests. On timeout or cancellation, verify streams, parsers, writers, and transactions close or roll back per policy.

## 23. Checking Exceptions and Logs When Limits Are Exceeded

When input violates `StreamReadConstraints`, Jackson can throw `StreamConstraintsException` while reading. Application boundaries can translate this into a stable client-facing exception:

~~~java
try {
    return mapper.readValue(input, RequestDto.class);
} catch (StreamConstraintsException exception) {
    throw new PayloadLimitExceededException(
        "The JSON payload exceeds an allowed structural limit",
        exception
    );
} catch (JsonProcessingException exception) {
    throw new InvalidPayloadException(
        "The JSON payload is invalid",
        exception
    );
}
~~~

Keep the original exception as the cause so internal logs retain traceability. HTTP responses should return only stable error codes and public messages, never stack traces or detailed parser internals.

Do not log entire payloads when limit errors occur. Log request ID, endpoint, limit category, configured threshold, and parser location if available. Avoid logging raw values of oversized tokens, as logs themselves can become a resource sink or leak sensitive data.

Tests can verify that the application exception wraps `StreamConstraintsException` as its cause and that the response contains no internal class names or stack traces.

## 24. Performance Testing and Memory Profiling

Unit boundary tests do not prove the application handles 10 million records within a 512 MB heap. That is the goal of performance and integration tests.

A performance test should specify upfront:

- Record count and average record size.
- Distribution of large/small fields.
- Object nesting depth.
- Error-record ratio.
- Batch and queue sizes.
- Downstream throughput.
- JVM heap limit.
- Maximum execution duration.
- Expected throughput and peak memory.

Use JFR, Java Mission Control, VisualVM, or benchmark harnesses such as JMH depending on the target. JMH suits microbenchmarks while avoiding common measurement pitfalls; end-to-end file import tests must observe I/O, database, and downstream costs together.

Never compare results from a single wall-clock run. Warm-up, filesystem caches, GC, CPU contention, and CI environments all skew timings. Record JDK version, Jackson version, heap settings, GC, and dataset details for meaningful comparisons.

## 25. Sample Test Suite for Parser Limits

You can group parser limit tests in a single class:

~~~java
class JacksonResourceLimitTest {
    private ObjectMapper mapperWithLimits(
            int depth,
            int stringLength,
            int numberLength) {

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(
                StreamReadConstraints.builder()
                    .maxNestingDepth(depth)
                    .maxStringLength(stringLength)
                    .maxNumberLength(numberLength)
                    .build()
            )
            .build();

        return new ObjectMapper(factory);
    }

    @Test
    void acceptsStringWithinLimit() throws Exception {
        ObjectMapper mapper = mapperWithLimits(8, 8, 8);

        assertEquals(
            "12345678",
            mapper.readValue("\"12345678\"", String.class)
        );
    }

    @Test
    void rejectsStringOverLimit() {
        ObjectMapper mapper = mapperWithLimits(8, 8, 8);

        assertThrows(
            StreamConstraintsException.class,
            () -> mapper.readValue("\"123456789\"", String.class)
        );
    }

    @Test
    void rejectsNumberOverLimit() {
        ObjectMapper mapper = mapperWithLimits(8, 8, 8);

        assertThrows(
            StreamConstraintsException.class,
            () -> mapper.readValue("123456789", BigInteger.class)
        );
    }

    @Test
    void rejectsNestingOverLimit() {
        ObjectMapper mapper = mapperWithLimits(4, 64, 16);

        String nested = "[[[[[0]]]]]";

        assertThrows(
            StreamConstraintsException.class,
            () -> mapper.readTree(nested)
        );
    }
}
~~~

This class uses small thresholds for fast tests independent of CI machine heap. When applying, add JUnit/Jackson imports and verify APIs against your project version. For exact depth boundary checks, use a `nestedArray(depth)` helper to express depth clearly rather than counting brackets manually.

## 26. Common Mistakes When Testing Limits

### Using Huge Payloads to Trigger OOM

Tests can crash the entire JVM and behave inconsistently across machines. Use small thresholds and inputs right at and just past the threshold.

### Testing Only Tiny Data

This fails to prove the parser rejects inputs exceeding limits. Add boundary tests at `N` and `N + 1`.

### Assuming `StreamReadConstraints` Bounds the Whole Request

It limits specific parser/token properties, not total request bytes, record counts, queue sizes, or timeouts.

### Building Large Inputs with `StringBuilder`

The test itself materializes the entire payload and skews memory profiling. For large datasets, stream synthetic data to a file or stream with `JsonGenerator`.

### Calling `readAll()` in Streaming Tests

The test holds the full collection, failing to prove bounded-memory streaming. Retain only counters or small batches.

### Mutating Global Defaults in Tests

This makes other tests sensitive to execution order. Configure separate factories/mappers per policy.

### Asserting Overly Detailed Exception Messages

Messages can change across Jackson releases. Prefer exception classes, causes, and stable contract details.

### Skipping Checks After Decompression

Small compressed size does not guarantee small decompressed size. Enforce quotas on the decompressed stream.

### Leaving Concurrency Unbounded

Individual valid requests can still exhaust resources collectively. Test admission control and bounded queues.

### Measuring Only Time, Not Heap

A fast pipeline can still allocate excessive memory. Measure allocation, peak heap, GC, and throughput.

### Confusing Parser Errors with Business Errors

Mistyped records, validation failures, and database errors must be categorized separately. Do not turn every failure into payload-too-large.

## 27. Resource-Limit Testing Workflow

1. List resources to protect: bytes, strings, numbers, nesting, records, fields, batches, queues, concurrency, and time.
2. Identify the layer responsible for enforcing each limit.
3. Configure small, explicit thresholds in tests to avoid machine dependency.
4. Generate inputs at the threshold and one unit past it.
5. Configure `StreamReadConstraints` on a dedicated `JsonFactory` for parser tests.
6. Test string length, number length, and nesting depth.
7. Use `JsonGenerator` to stream multi-record datasets to files/streams instead of holding full payloads in `String`.
8. Test record counts, batch sizes, and queue capacities at the application layer.
9. Test byte quotas both before and after decompression.
10. Test output quotas and temp-file handling when writes fail.
11. Verify stable exceptions, causes, and public error responses.
12. Use latches/barriers for controlled concurrency and cancellation tests.
13. Separate deterministic boundary unit tests from performance/profiling tests.
14. Record Jackson version, JDK, heap, and datasets for benchmarks.
15. Keep unit tests deterministic, time-bounded, and free of OOM checks.

## 28. Quick Reference Table

| Need | Approach |
|---|---|
| Limit nesting while reading | `StreamReadConstraints.maxNestingDepth(...)` |
| Limit string tokens | `StreamReadConstraints.maxStringLength(...)` |
| Limit number tokens | `StreamReadConstraints.maxNumberLength(...)` |
| Isolate parser config | `JsonFactory.builder().streamReadConstraints(...)` |
| Verify boundaries | Test `N` and `N + 1` |
| Limit total request bytes | HTTP/upload boundary or bounded stream |
| Limit bytes after GZIP | Wrapper around decompressed stream |
| Limit element counts | Counter inside streaming loop |
| Limit fields/tokens | Token counter or custom parsing policy |
| Limit batches | Application service and batch-invariant tests |
| Limit queues/concurrency | Bounded queue, semaphore, or admission control |
| Limit output | Counting/bounded `OutputStream` or storage quota |
| Limit nesting while writing | `StreamWriteConstraints` if supported by version |
| Test large datasets | `JsonGenerator` writing synthetic files/streams |
| Measure real memory | JFR/profiling/performance tests |
| Avoid OOM tests | Small thresholds, deterministic boundary assertions |

## 29. Conclusion

Testing resource limits with Jackson combines parser limits and application limits. `StreamReadConstraints` guards nesting depth, string length, and number length in supported Jackson versions. Total request bytes, record counts, field counts, batches, queues, concurrency, decompressed streams, processing time, and output sizes must be protected at their respective layers.

Generate test data using parameterized helpers, test at the threshold and one unit past it, use `JsonGenerator` for multi-record datasets, and keep test harnesses bounded in memory. Never use `OutOfMemoryError` as a unit test assertion. Separate deterministic boundary tests from performance/profiling tests, then measure heap, GC, throughput, and latency with representative datasets. This approach keeps resource policies reproducible, CI-friendly, and independent of runtime environments.
