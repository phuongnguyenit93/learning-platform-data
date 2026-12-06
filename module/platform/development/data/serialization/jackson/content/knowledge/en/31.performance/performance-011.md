# Monitoring the Performance Impact of Security Limits and Error Handling

Security limits and error handling are part of the data-reading pipeline, so they can affect application CPU, memory, latency, and throughput. In Jackson, mechanisms such as nesting depth limits, string/number length limits, body size limits, unknown-field checks, duplicate detection, validation, and exception handling protect systems against abnormal payloads. Yet every control layer carries its own cost, and poorly chosen limits can reject valid requests or cause the system to consume extra resources when errors occur repeatedly.

The goal is not to disable checks for the highest benchmark score. The goal is to understand each layer's cost, measure on production-like payloads and loads, and choose limits that satisfy data contracts while meeting latency, throughput, and memory SLOs. Both success and failure paths must be measured: a parser rejecting malicious payloads protects memory, yet if thousands of failing requests generate huge stack traces and massive logs, the error-handling path itself becomes the bottleneck.

## 1. Protection Layers and Where Costs Arise

A JSON request typically passes through multiple layers:

~~~text
Client / Producer
       |
       v
Gateway / HTTP server
  - body byte limit
  - timeout / rate limit
       |
       v
Input stream / decompression
  - bounded bytes
  - decompressed-size limit
       |
       v
Jackson Core / JsonFactory
  - nesting depth
  - string / number length
  - parser features
       |
       v
Databind
  - DTO / creator / custom deserializer
  - unknown-property / coercion policy
       |
       v
Application validation
  - collection count
  - field constraints
  - domain rules
       |
       v
Business processing
~~~

Costs can appear at different points:

| Layer | Primary Cost | Risk Without Limits |
|---|---|---|
| Body limit | Counting bytes, buffering, or checking request metadata | Oversized bodies consume network, heap, or disk |
| Decompression limit | Decompressing and counting output bytes | Small compressed payloads expand hugely |
| Parser constraints | Checking tokens, depth, and lengths | Excessively long strings/numbers or overly deep nesting |
| Strict parser features | Tracking token state, seen keys | Duplicate detection adds CPU and memory |
| Databinding | Creating objects, collections, strings, numbers | Many objects or huge collections |
| Validation | Traversing object graphs and building violations | Post-binding validation fails to stop prior allocation |
| Error handling | Creating exceptions, paths, stack traces, logs, and responses | Repeated bad requests can spike CPU/I/O |

No single number describes the total cost. Body limits protect received byte volume; parser constraints protect token characteristics; validation protects data semantics. Combine them rather than expecting one feature to address every load pattern.

## 2. Understanding StreamReadConstraints in the Performance Pipeline

`StreamReadConstraints` belongs to Jackson Core and is attached to `JsonFactory`. It can cap attributes like nesting depth, string length, and number length; some versions also limit property name length or document length.

Example:

~~~java
StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(80)
    .maxStringLength(500_000)
    .maxNumberLength(500)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = JsonMapper.builder(factory).build();
~~~

These checks execute while the parser reads. For valid payloads well below limits, cost is typically tiny per-token or per-buffer checks. Costs differ across constraints: nesting is checked when entering structures; string/number lengths are checked as the parser processes those tokens.

When a limit is exceeded, the parser throws `StreamConstraintsException`. The application avoids continuing to read and map an oversized token/structure. However, do not assume the parser allocates zero memory before detecting an overrun; the parser may have already read and buffered partial content while recognizing the token. Limits give resource usage a clear stopping point rather than making input reading free.

Build the mapper/factory once at application startup. Never create a new `JsonFactory` or `ObjectMapper` per request, as initialization, serializer/deserializer caching, and configuration overhead will increase latency and allocation.

## 3. Choosing Limits Based on Contracts and Data Distribution

Limits set too high weaken protection. Limits set too low reject valid requests. Good thresholds rest on real data and business bounds.

For example, an order-intake endpoint might define:
- Maximum body bytes.
- Maximum items per order.
- Maximum note length.
- Maximum nesting depth for metadata.
- Number token length suited to currency types.
- Overall request timeout.

Parser constraints do not need to match business limits identically. If comments cap at 20,000 characters while other fields may be longer, `maxStringLength` can be set higher as a protective parser guardrail while `@Size(max = 20_000)` enforces the exact limit on comments.

Determine:
1. Largest valid payload per contract.
2. p50, p95, and p99 percentiles of payload size and parse time.
3. Peak concurrent requests.
4. Remaining heap and CPU headroom under normal load.
5. Feasibility of splitting batches or switching to streaming.
6. Safety margin for schema growth.

Do not pick thresholds from a tiny fixture or single local run. A 5 MB request may work fine alone yet create substantial pressure when hundreds of requests parse simultaneously.

## 4. Body Byte Limits and Buffer Costs

Body limits should be enforced at the gateway or HTTP server as early as possible. Checking only after reading the entire body into a byte array means the application has already paid the buffering cost for that data.

For small payloads intentionally buffered, you can read at most `MAX_BYTES + 1` bytes to detect overruns:

~~~java
private static final int MAX_BYTES = 2 * 1024 * 1024;

byte[] body = inputStream.readNBytes(MAX_BYTES + 1);

if (body.length > MAX_BYTES) {
    throw new PayloadTooLargeException("Request body exceeds limit");
}

RequestDto request = mapper.readValue(body, RequestDto.class);
~~~

This caps the array around the limit plus one byte, yet still buffers the entire valid body. For large files, avoid this approach.

With streaming, enforce limits at the server/container or use a bounded stream counting actual bytes read. Never trust `Content-Length` blindly: requests may use chunked transfer encoding or misleading metadata. Checking at the transport layer rejects early before Jackson builds tokens and objects.

Body byte limits can also bound how long parsers spend on large payloads. Yet setting limits too low forces clients to split requests into many pieces, increasing handshakes, headers, and application overhead. Weigh one larger request against many smaller ones.

## 5. Compression Alters Size Measurements

A 200 KB gzip request can expand into tens of megabytes. Limiting only compressed bytes still exposes the system to allocating and parsing massive amounts of data after decompression.

Enforce two limits:
- Network bytes received before decompression.
- Output bytes after decompression, right before the parser.

Also enforce timeouts, decompression rate limits, and concurrency limits on compressed requests. Parser constraints continue bounding nesting and token lengths post-decompression.

In benchmarks, explicitly document whether inputs are compressed or decompressed. Measuring `readValue()` on an already-decompressed byte array misses real request networking and decompression costs.

## 6. Costs of `maxNestingDepth`, `maxStringLength`, and `maxNumberLength`

Constraints perform different work:

| Constraint | When Checked | Cost to Observe |
|---|---|---|
| `maxNestingDepth` | When parser enters nested objects/arrays | Structural depth tracking |
| `maxStringLength` | When reading string tokens | Buffering/scanning and length check |
| `maxNumberLength` | When reading number tokens | Token scanning and length check |
| `maxNameLength` | When reading property names, if version supports | Field name processing |
| `maxDocumentLength` | While reading document, if version supports | Tracking total source length |

A flat payload with thousands of fields may have shallow depth yet still consume substantial time and memory. A deeply nested payload may be small in bytes yet tax structural nesting and recursive application code.

Therefore, do not use `maxNestingDepth` as a substitute for element count limits. Nor use `maxStringLength` as a substitute for body limits. Constraints complement one another.

APIs and units can vary by Jackson version. When upgrading, review release notes/Javadoc and re-benchmark rather than assuming identical implementations and defaults across versions.

## 7. Strict Duplicate Detection and Unknown-Property Policy

Strict duplicate detection rejects objects containing the same property name multiple times. The parser must track seen names within the current object, adding CPU and memory overhead, especially for objects with many fields.

Example configuration:

~~~java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();
~~~

Distinguish verbatim duplicate keys from two different alias names mapping to one property. Strict duplicate detection catches exact JSON name repetition; it does not automatically treat `display_name` and `displayName` as the same logical property even if both are declared as aliases.

`FAIL_ON_UNKNOWN_PROPERTIES` checks properties unrecognized by the DTO during binding. Its cost typically ties to handling unknown fields; it does not force the parser to retain a full object tree. Yet if strict mode is enabled and clients repeatedly send unknown fields, the exception path fires frequently.

Choose policies according to contract:
- Strict mode catches typos and schema mismatches.
- Ignore mode preserves compatibility with producers adding fields.
- `@JsonAnySetter` or `JsonNode` retains extension data when required.

Do not disable strict mode solely for prettier benchmarks. Measure both performance and the rate of bad data silently ignored.

## 8. Coercion and Validation Affect CPU

Coercion lets Jackson convert certain tokens into different target types, such as numeric strings to integers or floats to integers. Coercion can improve compatibility yet makes contracts less predictable and adds conversion steps.

Post-binding validation typically walks objects and can build a `ConstraintViolation` per error. On large objects with many errors, violation sets can consume considerable memory. If rejecting immediately upon failing a basic condition is enough, check inside a custom deserializer or adapter before building large structures.

However, do not push all business rules into deserializers. Separate concerns:
- Syntax and token types: parser/Databind.
- Structural limits protecting resources: parser or streaming deserializer.
- Field/domain constraints: Bean Validation or domain models.
- Rules requiring databases/services: business layer.

Placing validation at the right layer keeps costs predictable and error messages clear.

## 9. Tree Model and Databinding Have Different Memory Profiles

`readTree()` builds a `JsonNode` tree. Every object, array, scalar, field name, and collection entry adds Java overhead. Heap footprint of the tree can greatly exceed input JSON bytes.

Direct `readValue()` into a DTO avoids retaining an intermediate tree, yet still constructs the target object graph. If the DTO contains large collections, object counts still scale with element count.

| Read Style | Characteristics | When Appropriate |
|---|---|---|
| `readTree()` | Retains full node tree | Need branch selection, inspection, or normalization |
| `readValue()` | Binds directly to DTO | Stable schema, target object needed |
| Streaming parser | Processes tokens or individual records | Large payloads, sequential processing |
| `MappingIterator` | Reads multiple root values/records sequentially | CSV or record-based batches |
| `readValues()` / iterator | Iterates values from parser | Stream of same-typed items |

To process a large list, parsing into an `ArrayNode` and converting nodes one by one still keeps the whole array on the heap. Streaming item by item reduces peak memory, though you must consider transactions: if item 501 fails, the first 500 items may already be processed.

## 10. Streaming Example to Limit Item Count

Suppose root JSON is an array and an endpoint accepts at most 500 items:

~~~java
private static final int MAX_ITEMS = 500;

void processItems(InputStream input, ObjectMapper mapper) throws IOException {
    try (JsonParser parser = mapper.getFactory().createParser(input)) {
        if (parser.nextToken() != JsonToken.START_ARRAY) {
            throw JsonMappingException.from(parser, "Expected an array");
        }

        int count = 0;

        while (parser.nextToken() != JsonToken.END_ARRAY) {
            if (count >= MAX_ITEMS) {
                throw JsonMappingException.from(
                    parser,
                    "Array contains too many items"
                );
            }

            ItemRequest item = mapper.readValue(parser, ItemRequest.class);
            process(item);
            count++;
        }
    }
}
~~~

The loop reads and processes one element before advancing to the next. Peak memory can be much lower than constructing `List<ItemRequest>` for the entire array.

In exchange, `process(item)` can trigger side effects before knowing whether the whole document is valid. If the API requires all-or-nothing semantics, use transactions, staging, or validate/stage before committing. Streaming is a memory-management strategy; it does not automatically solve business atomicity.

## 11. Cost of the Error-Handling Path

The success path typically executes parsing, binding, and business logic. The failure path can add:
- Instantiating exception objects.
- Capturing stack traces.
- Building mapping paths.
- Formatting error messages.
- Translating exceptions into responses.
- Writing logs or emitting traces/events.
- Serializing error responses.

Repeated bad requests can consume substantial CPU even for tiny payloads. If every error logs a full stack trace at `ERROR` level, log volume and I/O can become a bottleneck.

Never use exceptions as normal control flow—such as trying multiple format parsers sequentially by catching exceptions until one succeeds. If content types or schemas can be identified upfront, select the parser explicitly.

For expected input errors like malformed JSON or quota violations, return standardized responses and log concisely. For unexpected code/configuration bugs, preserve causes and stack traces for investigation.

## 12. Do Not Log Entire Payloads in Every Exception

Raw JSON can contain tokens, passwords, emails, phone numbers, or financial data. Logging entire bodies increases I/O and storage while creating data-exposure risks.

Instead, log low-cardinality fields:
- Correlation/request ID.
- Endpoint or operation name.
- Exception class.
- Length-bounded mapping path.
- `JsonLocation` if available.
- Body size.
- Type of constraint exceeded.
- Application version and mapper profile.

Avoid using raw property values, exception messages embedding input values, request IDs, or arbitrary paths as metric labels. Values varying per request cause high cardinality and bloat metrics systems' memory.

If reproducing errors is necessary, store synthetic fixtures or redacted payloads per data policy. Never log raw bodies by default solely for debugging convenience.

## 13. Classifying Errors Reduces Cost and Improves Operations

Not every Jackson exception is a client error. Proper classification ensures fitting responses and logging:

| Error Type | Typical Interpretation | Action |
|---|---|---|
| `JsonParseException` | Malformed JSON syntax | Return input error, log concisely |
| `StreamConstraintsException` | Parser limit exceeded | Reject request, increment constraint metric |
| `MismatchedInputException` | Shape/token incompatible with target type | Return field/contract error |
| `InvalidFormatException` | Value cannot be converted | Return format/range error |
| `UnrecognizedPropertyException` | Unknown field in strict mode | Check contract/version |
| `InvalidDefinitionException` | Unusable DTO/module/serializer config | Treat as server error, keep stack trace |
| `IOException` | Read source failure or client disconnect | Distinguish transport from parsing |
| `ConstraintViolationException` | Bean Validation failure | Return standardized validation error |

These groups are general classification guidelines. Inspect the cause, path, and originating layer. For example, `ValueInstantiationException` can stem from input violating an invariant or from a constructor bug.

If server configuration errors return `400`, teams may miss regressions. If client errors log full `ERROR` stack traces thousands of times, log noise masks real outages.

## 14. Designing Error Responses Without Unnecessary Load

Error responses should have a stable structure without dumping entire exceptions:

~~~json
{
  "code": "INVALID_JSON",
  "message": "Request body is not valid for this endpoint",
  "path": "items[2].quantity",
  "requestId": "req-123"
}
~~~

Never expose stack traces, internal class names, or full inputs in responses. If there are many validation violations, cap the returned count or total response length so a huge malformed payload does not trigger a huge response.

You can preserve the original exception as the cause when throwing application exceptions:

~~~java
try {
    return mapper.readValue(input, RequestDto.class);
} catch (StreamConstraintsException exception) {
    throw new PayloadLimitException("JSON exceeds parser limits", exception);
} catch (JsonProcessingException exception) {
    throw new InvalidRequestException("Invalid JSON request", exception);
}
~~~

In real code, catch order must respect the inheritance hierarchy of your Jackson version. `StreamConstraintsException` belongs to Jackson Core's exception hierarchy; check imports and hierarchy in your dependency version to avoid unreachable catches or misclassification.

If an error occurs while serializing a server response, never translate it into a request `INVALID_JSON`. That is an output-generation failure and normally must be handled as a server error.

## 15. What Should Metrics Track?

A useful metric set captures size, duration, outcome, and resources:

| Metric | Meaning |
|---|---|
| Request body bytes | Actual input size received |
| Decompressed bytes | Size after decompression |
| Parse/bind duration | Time from starting read until DTO is ready |
| End-to-end request duration | Total request duration |
| Parse success/failure count | Rate of successfully parsed requests |
| Constraint rejection count | Requests rejected per limit category |
| Mapping error count | Shape, format, or unknown-property errors |
| Validation failure count | Requests bound yet failing validation |
| Heap/GC allocation | Memory pressure under growing load |
| Concurrent parsing requests | Requests currently parsing simultaneously |
| Error log volume | I/O load caused by errors |

You can use Micrometer `Timer`/`Counter` if already using a metrics framework. Use only labels with bounded values such as `exception_type`, `endpoint_group`, or `limit_kind`. Never use raw URLs containing IDs, request IDs, property values, or exception messages as labels.

Track rejections by body limit, parser constraint, validation failure, and server errors from `InvalidDefinitionException`/custom handlers separately. Those counts show whether to tune limits, fix client contracts, or fix configuration.

## 16. Measuring Time Properly

Do not infer performance from a single `System.nanoTime()` around one request. Results can be skewed by JIT compilation, class loading, GC, warm/cold caches, OS scheduling, and concurrent requests.

When measuring:
- Separate byte reading, parse/bind, validation, and business processing if needed.
- Use identical payloads and target types when comparing.
- Initialize `ObjectMapper` before the measured region.
- Run sufficient warmup.
- Measure multiple iterations and multiple forks.
- Track allocation/GC alongside latency.
- Measure p50, p95, and p99 in load tests.
- Record CPU, heap, JDK, Jackson version, and configuration.

A benchmark measuring only `readTree()` cannot represent a real endpoint if production also decompresses, validates, logs, and hits a database. Conversely, an end-to-end benchmark struggles to tell which parser constraint caused overhead. Both microbenchmarks and controlled load tests are needed.

## 17. Using JMH to Compare Parsers and Policies

JMH suits measuring repeatable Java processing snippets. A minimal benchmark can compare a default mapper against a constrained mapper:

~~~java
@State(Scope.Thread)
public class JacksonReadBenchmark {

    private ObjectMapper baseline;
    private ObjectMapper constrained;
    private byte[] payload;

    @Setup
    public void setup() throws Exception {
        payload = Files.readAllBytes(Path.of("fixture.json"));

        baseline = new ObjectMapper();

        StreamReadConstraints limits = StreamReadConstraints.builder()
            .maxNestingDepth(80)
            .maxStringLength(500_000)
            .maxNumberLength(500)
            .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(limits)
            .build();

        constrained = JsonMapper.builder(factory).build();
    }

    @Benchmark
    public RequestDto baselineRead() throws Exception {
        return baseline.readValue(payload, RequestDto.class);
    }

    @Benchmark
    public RequestDto constrainedRead() throws Exception {
        return constrained.readValue(payload, RequestDto.class);
    }
}
~~~

Place this example inside a JMH project with the proper dependencies and plugins. The fixture must fit within the limits so both benchmarks measure equivalent successful work. Never construct `ObjectMapper` inside each benchmark invocation.

Configure JMH warmup, measurement, forks, and profilers appropriately. Allocation profilers help compare bytes/op; GC profilers highlight allocation costs. Never look solely at average throughput: if tail latency or allocation climbs sharply, endpoints may still suffer under high concurrency.

This is an illustrative benchmark. Add the exact modules, custom deserializers, naming strategies, and features used by your production mapper whenever they affect binding.

## 18. Benchmark Failure Paths Separately from Success Paths

Do not mix valid and invalid requests in a single benchmark without stating the ratio. Failure paths instantiate exceptions and can traverse error serialization/logging.

Separate scenarios:

| Scenario | Goal |
|---|---|
| Valid payload, near p50 | Typical cost |
| Valid payload, near p99 | Cost at large sizes |
| String exceeds limit early | Cost of catching oversized token |
| Nesting exceeds limit early | Cost of rejecting deep structure |
| Nesting exceeds limit near end | Cost when parser already read most input |
| Type error on first field | Early mapping-error cost |
| Type error on last field | Cost after processing most of the payload |
| Unknown property | Cost of strict policy |
| Duplicate key | Cost of detection and rejection |
| Validation with many violations | Cost of building and serializing errors |

For failure benchmarks, avoid printing stack traces to the console inside the timed loop when isolating the parser. Afterward, run a separate benchmark or load test including real error handlers and logging. Omitting logging from every measurement misses a major part of production failure cost.

## 19. Measure Memory and Allocation, Not Just Post-GC Heap

Point-in-time heap usage is insufficient to compare parsers. One request may allocate many temporary objects and get GC'd before you sample metrics. Observe:
- Allocation rate.
- Bytes allocated per operation.
- GC count and duration.
- Peak live set.
- Old-generation pressure.
- Concurrent requests retaining bodies/trees/DTOs.

Tree Model typically allocates many node objects. Direct databinding allocates DTOs and collections. Streaming can lower concurrent live objects, though it still allocates per-item objects when needed by the application.

Body buffers, decompressed buffers, and `JsonNode` trees can coexist within one request. If code retains all three, peak memory is far higher than file size alone suggests.

Verify ownership and lifecycles as well: never retain references to `JsonNode`, byte arrays, or exceptions too long in caches, async tasks, or log events.

## 20. Post-Binding Validation Can Raise Peak Memory

Bean Validation can produce many `ConstraintViolation` objects if an object has thousands of invalid fields. Collecting all violations into a list and serializing them in full can also produce a large response.

Options:
- Cap the number of returned violations.
- Enforce collection bounds before binding if element count impacts memory heavily.
- Validate per batch/record when streaming.
- Fail fast if the contract only needs to know the request is invalid.
- Keep error messages short and omit raw input from violations.

Do not reduce returned errors by skipping critical constraints. You can validate thoroughly on the backend while returning only a representative subset of errors, or stop early once rejection is certain.

When all-or-nothing semantics are required, separate validation from side effects. Never interleave parsing with irreversible writes only to discover the final item violates a limit.

## 21. Concurrency and Backpressure Affect Total Resource Usage

A valid payload may parse rapidly in isolation yet become problematic under high concurrency. Peak memory depends on:
- Body size retained per request.
- Decompression buffers.
- Object graphs or trees.
- Concurrent requests parsing simultaneously.
- Queues and async tasks holding references to data.

Therefore, body limits and parser constraints must pair with concurrency limits, rate limits, and backpressure. If a server allows too many large requests to parse concurrently, each individual request complies with limits while total heap still overflows.

For batch imports, use bounded worker pools, bounded queues, and streaming. Avoid spawning one future per record in a million-line file without backpressure.

Near saturation, rejecting early or throttling intake is better than accepting everything and letting GC/timeouts collapse throughput.

## 22. Impact of Logging and Tracing

Logging can be the costliest part of the failure path if every request logs stack traces, raw bodies, and verbose metadata. Check:
- Does the formatter serialize objects or exceptions multiple times?
- Is the log appender synchronous or asynchronous?
- Is the log queue bounded?
- Are stack traces logged repeatedly across multiple layers?
- Do trace spans attach raw payloads or huge exception messages?

A good pattern:
- At boundaries, translate errors into error codes and status codes.
- Log once at the layer responsible for handling the request.
- Preserve full causes for unexpected server errors.
- For expected input errors, log class/path/location and metrics; stack traces per request are not always needed.
- Use log sampling or rate limiting for high-frequency recurring errors.

Never swallow errors silently. When trimming logs, compensate with counters/metrics so error rates and trends remain visible.

## 23. Avoid Building Error Messages from Huge Payloads

Error-handling code may inadvertently call `exception.getMessage()` and echo the entire message into responses or logs. Depending on the exception and custom deserializer, messages may embed input values, long paths, or sensitive contents.

Best practices:
- Standardize error codes.
- Bound path/message lengths.
- Never echo raw values.
- Avoid serializing entire `JsonNode` objects into logs.
- Keep exception causes in internal logs where needed.
- Never build responses carrying tens of thousands of validation errors.

When pointing to a location, `JsonLocation` and a mapping path are usually helpful enough without returning the raw payload. Inspect what data enters paths/messages before logging.

## 24. Set Thresholds Based on SLOs and Production Load

A structured policy-selection process:

1. Collect size and processing-time distributions for valid payloads.
2. Define contract thresholds for body, strings, collections, and nesting.
3. Benchmark baseline vs. constrained mappers.
4. Load test at production-like concurrency.
5. Measure p95/p99 latency, throughput, allocation, and GC.
6. Increase out-of-bounds request ratio in staging to measure the failure path.
7. Verify error responses and logging do not become bottlenecks.
8. Deploy initial thresholds with a safety margin.
9. Monitor rejection rates and tune through controlled releases.

For instance, if p99 of valid payloads is 1.2 MB, do not automatically set the limit to 1.3 MB. Account for variance over time, encoding, compression, concurrency, and resource budgets. You can intentionally pick a higher cutoff, provided peak memory is tested when many requests hit that threshold together.

Do not apply one body limit across every endpoint if data profiles differ. Small webhooks, CRUD APIs, and batch imports have different needs.

## 25. Test Performance and Correctness Together

A fast benchmark yielding wrong results has no value. For every policy change, test:
- Previously valid payloads still parse cleanly.
- Out-of-bounds payloads are rejected with the right error category.
- No silent truncation or unintended default values occur.
- Parsers stop properly on error.
- Streams close according to defined lifecycles.
- Error responses leak no data.
- Metrics increment under the right categories.
- Repeated errors do not trigger log storms.

Test fixtures right at the limit and at `limit + 1`. For collection limits, test exactly `max` and `max + 1` items. For body limits, test actual received bytes rather than just tweaking `Content-Length`. For gzip, test both compressed and decompressed sizes.

Performance tests must run on the exact JDK/Jackson versions and production-target mapper configuration. Benchmarking a default mapper will not represent an application enabling custom modules, strict duplicate detection, or validation.

## 26. Example Measuring and Recording Parse Duration

You can use a Micrometer `Timer` if the project already uses it:

~~~java
Timer parseTimer = registry.timer("jackson.databind.duration");

RequestDto read(byte[] body, ObjectMapper mapper) throws IOException {
    return parseTimer.recordCallable(
        () -> mapper.readValue(body, RequestDto.class)
    );
}
~~~

Counter for constraint rejections:

~~~java
Counter nestingRejected =
    registry.counter("jackson.read.rejected", "reason", "nesting");

try {
    return mapper.readValue(body, RequestDto.class);
} catch (StreamConstraintsException exception) {
    nestingRejected.increment();
    throw exception;
}
~~~

This example simplifies classification. If you need to distinguish string, number, name, and document limits, inspect the constraint type via the exact version's API/exception or classify at the adapter layer enforcing each limit. Never parse exception messages with fragile string matching to emit metrics.

Wrap the `Timer` tightly around what you intend to measure. Wrapping the entire endpoint mixes in networking, authentication, business logic, and response serialization. To isolate parse/bind, place the timer closely around the mapper call and keep a separate end-to-end metric.

## 27. Common Anti-Patterns

| Anti-Pattern | Consequence | Alternative |
|---|---|---|
| Disabling constraints for speed | Abnormal payloads can exhaust resources | Measure overhead and pick sensible limits |
| Setting every limit huge | Protection loses practical value | Base limits on contracts and load |
| Creating `ObjectMapper` per request | Raises allocation and loses caching | Reuse mapper after configuration |
| Parsing huge files into a tree | High peak memory | Streaming or `MappingIterator` |
| Using exceptions to probe formats | Wastes stack traces and blurs errors | Choose parser from content type/schema |
| Logging raw bodies and stack traces on every error | I/O, storage, and data risk | Safe metadata logging, metrics, and sampling |
| Catching all exceptions and returning an empty DTO | Masks errors and feeds bad data downstream | Classify and reject explicitly |
| Benchmarking only small payloads | Misses p99 and memory pressure | Test large payloads and concurrency |
| Measuring only the success path | Ignores error-storm cost | Benchmark failure paths separately |
| Relying only on `@Size` post-binding against huge arrays | Collection is already allocated | Streaming/custom deserializer quotas |

## 28. Pre- and Post-Deployment Monitoring Checklist

Before deployment:
- Define byte limits for bodies and post-decompression output.
- Configure `StreamReadConstraints` on the actual `JsonFactory`.
- Define collection and property quotas.
- Specify unknown-field, duplicate-key, coercion, and null policies.
- Standardize client/server error categories.
- Ensure logging and metrics exclude sensitive data.
- Benchmark both valid and rejected payloads.
- Load test concurrency, GC, and p95/p99.

After deployment:
- Monitor body-size distribution.
- Monitor parse/bind duration.
- Monitor rejections per constraint kind.
- Monitor mapping and validation failures.
- Monitor allocation rate, GC pauses, and heap pressure.
- Monitor log volume and queue saturation.
- Check whether valid clients are being rejected.
- Adjust thresholds via controlled releases rather than hot-mutating global mappers.

## Conclusion

Security limits bound the work Jackson must perform, while error handling determines the cost when inputs are invalid. `StreamReadConstraints`, body limits, post-decompression limits, collection quotas, and concurrency controls protect distinct layers. Strict duplicate detection, unknown-property policies, and validation can add cost yet catch ambiguous or contract-breaking data. Error paths also carry costs for creating exceptions, paths, responses, logs, and traces.

Measure success and failure paths separately, track allocation/GC alongside latency, reuse configured mappers, and avoid logging raw payloads. Use JMH to isolate parser/databinding costs, load tests to see concurrency effects, and then pick thresholds aligned with valid data and SLOs. Security and performance are not mutually exclusive goals: a good policy has clear limits, is measured under realistic load, and rejects abnormal data at bounded cost.
