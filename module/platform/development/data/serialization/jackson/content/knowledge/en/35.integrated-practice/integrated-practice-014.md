# Acceptance Testing Through Correctness, Compatibility, Security, and Performance

A serialization change is ready for release only when data converts with accurate meaning, supported producers and consumers continue interoperating, payloads cannot expose vulnerabilities or exhaust unbounded resources, and processing costs stay within the system's performance budget. A single passing round-trip test proves only a small fraction of those requirements.

With Jackson, the exact same DTO can serialize to JSON differently depending on configuration. Annotations, modules, naming strategies, custom serializers, polymorphic typing, date features, and dependency versions can all alter the wire contract. Consequently, acceptance must evaluate the entire data boundary: input objects, mapper configuration, emitted payloads, consumer parsers/readers, validation, resource consumption, and how the system deploys changes.

This lesson constructs an integrated acceptance approach built on four pillars: **correctness, compatibility, security, and performance**. Each pillar has dedicated goals, evidence, and acceptance criteria. The final decision must be traceable from contract requirements through tests, fixtures, measurements, and the release decision.

## 1. Acceptance Is an Evidence-Based Decision

Acceptance is more than running tests and seeing green checkmarks. Before approving a Jackson or DTO change, the team must answer:

1. Does the payload preserve its exact business meaning?
2. Can existing consumers read the new payload?
3. Can the new reader handle legacy data still stored or queued?
4. Could untrusted payloads trigger dangerous deserialization, leak data, or exhaust resources?
5. Do serialization/deserialization costs meet SLOs under realistic load?
6. During rollout or rollback, can versions coexist safely?
7. Are fixtures, tests, and metrics sufficient for another reviewer to reproduce the decision?

A change can pass one pillar while failing another. For example:

- JSON round-trips preserve `BigDecimal`, yet JavaScript clients round large IDs.
- The new reader handles V1 payloads, yet V2 writers emit an enum old consumers do not understand.
- The API returns accurate JSON, yet Jackson lazy-loads entities and triggers N+1 queries.
- Microbenchmarks show high throughput, yet the parser accepts deeply nested objects that exhaust stack or CPU.
- Payloads shrink, yet logging records access tokens and personal data.

Therefore, never collapse everything into "Does Jackson run?" Each pillar must have independent criteria, and the release gate must demand evidence across all four.

## 2. Define Acceptance Scope Before Making Changes

First, identify the exact boundaries undergoing change:

- HTTP requests or responses.
- Message broker producers/consumers.
- JSON persisted in databases or object storage.
- File imports/exports.
- Cache keys/values.
- Event replay or event sourcing.
- JSON trees or untyped `Map`s.
- XML, Smile, CBOR, or other format modules.
- Internal service-to-service RPC.

Each boundary has distinct consumers, lifecycles, and requirements. A request API may require strict unknown-property handling to catch client field typos. An event consumer may need to ignore or preserve new extension fields for forward compatibility. JSON stored in a database may need to stay readable years later.

Inventory participating components:

| Component | Questions to Answer |
| --- | --- |
| Producer | Which classes, mappers, and dependency versions create payloads? |
| Wire format | JSON, Smile, CBOR, or XML? Which encoding and media type? |
| Contract/schema | Where are fields, types, requiredness, nulls, defaults, and versions defined? |
| Consumer | Which languages, parsers, target types, and versions read payloads? |
| Persistence | How long do payloads live? Is replay required? |
| Transport | What are message boundaries, max sizes, compression, and retry rules? |
| Security boundary | Can payloads originate from clients, partners, or untrusted sources? |
| SLO | Which throughput, latency, memory, and error budgets apply? |

Never accept a mapper in isolation and assume every integration path is safe. You must know where bytes are produced, where they are read, and what sits in between.

## 3. Write Verifiable Acceptance Contracts

A good contract describes observable data and behavior, not merely Java classes.

Payment event example:

```json
{
  "schemaVersion": 2,
  "eventId": "evt-0001042",
  "paymentId": "pay-9007199254740993",
  "amount": 1250.00,
  "currency": "VND",
  "occurredAt": "2026-11-12T03:30:00.123Z",
  "status": "PAID"
}
```

The contract must answer:

- `schemaVersion` is a required integer, and unsupported versions are rejected.
- `eventId` and `paymentId` are strings; leading zeros and all characters are preserved.
- `amount` is a decimal JSON number; consumers must read it using precision-preserving types.
- `currency` is an ISO code accepted by the system.
- `occurredAt` is ISO-8601 UTC, with maximum precision of milliseconds in this contract.
- `status` is a stable external code; unknown codes follow a dedicated policy.
- Which fields are required, and which can be null or missing?
- Are unknown properties rejected, ignored, or preserved?
- What are maximum message size, nesting depth, and element counts?

From the contract, write observable acceptance criteria. Example:

| Requirement | Acceptance Evidence |
| --- | --- |
| IDs lose no characters | Fixtures with leading zeros and large IDs round-trip accurately |
| Decimals are never rounded | `BigDecimal` assertions check published value and scale |
| Timestamps keep exact instants | Tests parse and compare `Instant`/precision |
| New reader supports V1 | Historical V1 fixture suite reads and passes semantic checks |
| Schema-invalid payloads rejected | Negative tests confirm specified exceptions/statuses |
| Policy for unknown enums | Tests cover both known and unknown codes |
| Bounded parser | Over-limit payloads are rejected in a controlled manner |
| Zero N+1 queries | Integration tests measure query counts across multiple records |
| Performance meets SLOs | Benchmarks/load tests record datasets and environments |

Avoid vague criteria like "fast", "secure", or "well-compatible". Tie every criterion to a measurement or test result. Specific numeric thresholds must come from your project's SLOs, baselines, and expected load, rather than arbitrary universal numbers.

## 4. Pillar One: Data Correctness

Correctness answers: after serializing, transmitting/storing, and deserializing, does data still retain the exact same business meaning?

Do not check only that JSON parses. Verify:

- Exact field names and wire types.
- Accurate scalar values.
- Preserved structure for nested objects and collections.
- Clear semantics for null, missing, empty, and defaults.
- Exact instant, offset, and precision for dates/times.
- External codes for enums.
- No improper normalization of map keys.
- Intact bytes for binary data.
- Right subtypes selected for polymorphic types.
- Business validation still enforced.

### 4.1. Verifying Wire Shapes

Use `JsonNode` to check property names, token types, and structure:

```java
JsonNode root = mapper.readTree(json);

assertTrue(root.get("eventId").isTextual());
assertTrue(root.get("amount").isNumber());
assertTrue(root.get("schemaVersion").isIntegralNumber());
assertTrue(root.get("occurredAt").isTextual());
assertTrue(root.get("status").isTextual());
```

Verify required fields and excluded internal fields:

```java
assertTrue(root.hasNonNull("paymentId"));
assertFalse(root.has("passwordHash"));
assertFalse(root.has("internalRiskScore"));
```

Wire-shape tests catch switching numbers to strings, renaming properties, leaking internal fields into responses, or changing nested object shapes.

Never use a single object round-trip as sole proof. If writer and reader both change together in the same buggy way, they still agree with each other while breaking contracts relied upon by external consumers.

### 4.2. Verifying Money Semantics

Use `BigDecimal` instead of `double` when exact decimals are required. Clarify whether scale belongs to the contract:

```java
assertEquals(0, expected.amount().compareTo(actual.amount()));
assertEquals(expected.amount().scale(), actual.amount().scale());
```

If scale does not matter, the first assertion suffices. If scale matters for money or measurement precision, keep the second assertion. Always verify currency alongside amount; `1250` alone cannot say whether it is VND or USD.

Test boundary values: zero, negative if permitted, large numbers, trailing zeros, varying scales, high precision, and rejected values. If JavaScript clients read JSON numbers, test the client path to catch `Number` precision loss.

### 4.3. Verifying Timestamp Semantics

Choose the right types:

- `Instant` for a point on the UTC timeline.
- `OffsetDateTime` when offsets must be kept.
- `ZonedDateTime` or local date/time paired with zone ID when regional rules apply.
- `LocalDate` for dates without times.
- `LocalDateTime` for calendar wall-clock times without timezones.

Test timezones, offsets, and fractional seconds. If the contract keeps only milliseconds, compare after normalizing to milliseconds. If nanoseconds are required, assert full precision. Do not rely on plain string comparison when instant equality is required, and do not compare only instants if the original offset must be preserved.

### 4.4. Verifying IDs and Large Integers

IDs are typically strings even when composed solely of digits. Test leading zeros, casing, separators, Unicode if permitted, and values exceeding JavaScript's safe integer range.

Never let IDs parse as numbers and serialize back. For a code like `"0001042"`, leading zeros are part of the identifier.

### 4.5. Verifying Missing, Null, Empty, and Defaults

These states are not equivalent by default:

```json
{}
```

```json
{"comment": null}
```

```json
{"comment": ""}
```

```json
{"amount": 0}
```

```json
{"amount": 0.00}
```

For each property, specify behavior for missing fields, explicit nulls, empty strings, empty collections, or zeros. Use suitable wrapper types/creators/validation when missing must be separated from null. Never let default coercion decide business behavior.

### 4.6. Verifying Collections, Maps, and Ordering

Specify whether arrays preserve order. JSON objects should not rely on property ordering being meaningful unless explicitly contracted. For `Map`s keyed by codes, keep keys as `String` when lexical form matters.

Test empty collections, null, single-element, multi-element, duplicates if possible, and sizes near limits. For `Set`s, decide whether output order must be deterministic. If canonical output is required, specify sorting rules clearly.

### 4.7. Verifying Polymorphism and Custom Mapping

When using `@JsonTypeInfo`, test every supported type ID, unknown subtypes, and invalid type IDs. Use stable type names instead of Java class names. Custom serializers/deserializers need tests for valid inputs, missing/null, wrong types, and boundary values.

For custom serializers, inspect JSON trees/fixtures independently; never rely solely on reading output back through the paired deserializer. Two buggy implementations can still round-trip cleanly.

## 5. Pillar Two: Compatibility

Compatibility answers: can producers and consumers across different versions exchange data throughout the payload's lifecycle?

Distinguish:

- Backward compatibility: new readers read data produced by old writers.
- Forward compatibility: old readers handle data produced by new writers.
- Same-version compatibility: matching writer and reader versions work properly.
- Persistence compatibility: current code reads persisted data from earlier releases.
- Replay compatibility: new consumers read historical events from queues/logs.
- Rolling-deployment compatibility: mixed versions coexist during gradual rollouts.

### 5.1. Building a Writer/Reader Matrix

Example:

| Writer | Reader | Meaning |
| --- | --- | --- |
| V1 | V1 | Legacy baseline |
| V1 | V2 | New reader supporting legacy data |
| V2 | V2 | Current contract |
| V2 | V1 | Old reader handling new payload, if required by rollout |
| V1 | Current migration | Migrating historical data |
| Invalid | Current | Invalid payloads rejected per policy |

Not every system needs every cell. Mark the pairs that can genuinely arise during rollouts, rollbacks, replays, or persistence reads.

### 5.2. Keeping Independent Historical Fixtures

Store V1/V2 payloads in test resources. Old fixtures should come from older releases, published artifacts, or verified contract samples. Never generate historical fixtures using the current mapper and call them legacy data.

Document each fixture's schema version, producer/release, represented scenario, and expected semantics. You can anonymize production data or craft synthetic samples matching the same structure.

Example:

```text
src/test/resources/compatibility/payment-event/
  v1/
    minimal.json
    complete.json
    null-fields.json
  v2/
    minimal.json
    complete.json
  invalid/
    unknown-version.json
    invalid-amount.json
```

### 5.3. Checking Schema Evolution

Common changes:

- Adding optional fields.
- Adding required fields.
- Renaming fields.
- Changing field types.
- Changing enum codes.
- Adding subtypes.
- Changing null/default rules.
- Changing timestamp formats or units.
- Switching objects to arrays or vice versa.

Adding optional fields is usually more compatible than adding required fields. Renaming may require `@JsonAlias` so readers accept old names. Changing types usually requires versioned DTOs or migration functions. Unknown-property policies must match the boundary.

For new enums, choose explicitly among rejection, `UNKNOWN` fallback, or retaining raw codes. Never map unknown values onto side-effect-bearing states like `PAID` just to avoid deserialization failures.

### 5.4. Schema Version and Jackson Version Are Two Different Things

Schema version describes message structure and semantics. Jackson version describes the library reading/writing messages. Upgrading Jackson does not upgrade schemas; changing schemas does not necessarily require upgrading Jackson.

When upgrading dependencies, re-run historical fixtures, golden outputs, and negative tests on the new version. Align Core, Databind, Annotations, and format modules via a BOM or framework dependency management.

### 5.5. Verifying Rolling Deployments and Rollbacks

A common deployment sequence:

1. Upgrade consumers first so readers support both V1 and V2.
2. Wait for old consumers to drain out.
3. Begin emitting V2 from producers.
4. Monitor decode errors, unknown fields/types, and dead-letter queues.
5. Remove V1 support only after V1 data has expired or migrated.

This expands read capabilities before changing writers. If rolling back code remains possible, check whether new writers emit data unreadable by old readers. If so, maintain compatibility or prepare a data rollback plan.

### 5.6. Persistence and Replay

Database JSON, object storage, caches, and event logs have distinct lifecycles. Identify data retention periods, replay requirements, and projection rebuild workflows. For event sourcing, keep historical raw events intact as audit records; use upcasters or migration mappings to transform into current models.

Never drop old readers just because new producers deployed. Confirm legacy payloads no longer exist or have verified transformations.

## 6. Pillar Three: Security When Reading and Writing Data

Payloads are untrusted input at any boundary receiving data from clients, partners, queues, or files. Parsing cleanly does not imply safety. Jackson must be paired with validation, resource limits, and explicit type policies.

### 6.1. Never Enable Broad Polymorphic Default Typing for Untrusted Inputs

Polymorphic typing lets payloads carry type metadata for Jackson to choose subtypes. Broad configs or arbitrary class resolution let inputs instantiate disallowed classes.

Rules:

- Use explicit subtype allowlists.
- Prefer `@JsonTypeInfo` with `Id.NAME` and stable type IDs.
- Register allowed subtypes via `@JsonSubTypes` or an appropriate `SubtypeResolver`.
- Never trust class/package names supplied by external payloads.
- Never enable broad default typing for untrusted data.
- Test known, unknown, and forbidden type IDs.

Example contract using public type names:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType"
)
@JsonSubTypes({
    @JsonSubTypes.Type(
        value = PaymentCreated.class,
        name = "payment.created"
    ),
    @JsonSubTypes.Type(
        value = PaymentCancelled.class,
        name = "payment.cancelled"
    )
})
public interface PaymentEvent {
}
```

Type IDs must be validated before executing side effects. Unknown types can be rejected, stored as raw payloads, or sent to dead-letter queues per policy.

### 6.2. Limiting Input Size and Depth

Oversized or deeply nested payloads can exhaust CPU, heap, or stack. Cap:

- Total request/message size.
- Object/array nesting depth.
- String and field-name lengths.
- Number token lengths where applicable.
- Collection element counts.
- Byte array/binary payload sizes.
- Processing time and concurrency.

Recent Jackson versions provide `StreamReadConstraints` to bound parser characteristics. Illustrative configuration:

```java
JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(
        StreamReadConstraints.builder()
            .maxNestingDepth(100)
            .maxStringLength(1_000_000)
            .maxNumberLength(1_000)
            .build()
    )
    .build();

ObjectMapper mapper = JsonMapper.builder(factory).build();
```

These numbers are examples, not universal safe defaults. Pick limits matching valid payloads and SLOs. Check your Jackson version for supported APIs and enforce transport limits before buffering entire bodies into memory.

Parser limits do not replace HTTP/broker limits, post-binding collection caps, or concurrency controls. Multiple defense layers are needed.

### 6.3. Intentionally Rejecting Mistyped Input

Coercion can convert strings to numbers, numbers to strings, or empty strings to null depending on configuration. At sensitive boundaries, define accepted token shapes and test mistyped inputs.

For example, `amount` must be a JSON number. If a client sends `"amount": "100"`, the contract may require rejecting it rather than silently converting it. Coercion policies should be designed per boundary and Jackson version.

After deserialization, run Bean Validation/domain validation for ranges, currencies, ID formats, required fields, and business relationships. Jackson maps structure; it does not verify that a payment amount is valid or that the sender is authorized to use an account ID.

### 6.4. Preventing Mass Assignment

Never bind request JSON directly into JPA entities or domain aggregates holding administrative fields. Clients can send `id`, `role`, `ownerId`, `status`, `passwordHash`, or internal fields.

Use allowlisted request DTOs:

```java
public record CreatePaymentRequest(
    @NotBlank String customerId,
    @NotNull @Positive BigDecimal amount,
    @NotBlank String currency
) {}
```

The service assigns server-managed fields such as status, owner, audit user, and `createdAt`. Check permissions per resource; never rely on whether a field appeared in JSON.

### 6.5. Protecting Sensitive Data in Responses and Logs

Verify responses never inadvertently emit:

- Passwords or password hashes.
- Access/refresh tokens.
- Secret keys and credentials.
- Internal risk scores.
- Internal audit fields.
- Personal data unnecessary for the endpoint.

Never serialize full entities or object graphs out of convenience. Use endpoint-specific response DTOs. Log controlled metadata like event type, schema version, correlation ID, and byte length; log specific fields only after redaction. Never dump secret-bearing payloads into logs on parse errors.

### 6.6. Parser Errors and Internal Details

Never expose stack traces, internal class names, file paths, SQL, or mapper configs in public HTTP errors. Translate parse/validation failures into stable error responses carrying correlation IDs for internal log lookup.

Distinguish client errors (malformed/contract-violating payloads) from system errors (dependency mismatches, serializer bugs, database outages). Never turn every `JsonProcessingException` into HTTP 500, nor leak internal parser details to clients.

### 6.7. Checking XML When Using `XmlMapper`

If using Jackson XML, security also depends on the XML parser/factory and DTD/external-entity policies. Never assume JSON parser protections automatically cover XML. Inspect the active parser, disable DTDs/external entities per stack, cap size/depth, and test with `DOCTYPE`/entity fixtures to confirm enforcement.

### 6.8. Fuzz and Negative Testing

Craft malformed and adversarial inputs:

- Truncated JSON mid-stream.
- Duplicate properties.
- Deeply nested arrays/objects.
- Huge strings.
- Huge numbers or extreme exponents.
- Huge collections.
- Disallowed type IDs.
- Unknown enums.
- Invalid UTF-8 or malformed boundary byte sequences.
- Payloads with privilege-escalation fields.
- Payloads exceeding domain bounds.

Expected outcomes are controlled rejections without process crashes, infinite hangs, data leaks, or partial side effects.

## 7. Pillar Four: Performance and Resources

Performance is more than operations per second in a microbenchmark. Systems must satisfy throughput, latency, memory, GC, and payload size targets under real workloads.

### 7.1. Measuring the Right Workload

Keep mapper config and DTOs identical to production:

- Same Jackson versions and modules.
- Same `ObjectMapper` features, naming strategies, and custom serializers.
- Same Java target types and generic types.
- Same I/O paths: `String`, byte array, `InputStream`, `OutputStream`.
- Same mix of small/medium/large payloads.
- Same rates of nulls, nested objects, collections, maps, and polymorphic subtypes.

Construct `ObjectMapper` during setup for steady-state benchmarks; never instantiate inside every measured operation unless measuring startup. Prepare fixtures outside measured regions. Use JMH for JVM microbenchmarks and load/integration tests for full pipelines.

### 7.2. Separating Reads, Writes, and End-to-End

Measure separately:

- Serializing POJOs to `String`/bytes.
- Deserializing bytes/`String` to DTOs.
- Token parsing without object binding if analyzing parser overhead.
- Tree binding vs. POJO binding.
- Streaming directly to outputs.
- Compression/decompression.
- Validation and business mapping.
- End-to-end transport.

Comparing JSON `String` output against Smile byte output mixes different I/O paths. Compare apples-to-apples and report exactly what was measured.

### 7.3. Tracking Multiple Metrics

| Metric | Question |
| --- | --- |
| Throughput | How many messages/operations per second? |
| p50/p95/p99 latency | How long do typical and tail requests take? |
| Allocation/op | How many bytes does each message allocate? |
| GC count/time | How do GC frequency and pause duration shift? |
| Peak heap | How does memory grow with concurrent messages? |
| Payload size | What are byte sizes before/after serialization and compression? |
| CPU | How much CPU goes into parsing, binding, and encoding? |
| Error rate | Are there timeouts, decode errors, or rejections under load? |

High throughput does not guarantee low tail latency. Smaller payloads do not always mean less CPU. Evaluate metrics together.

### 7.4. JMH for Microbenchmarks

Basic setup example:

```java
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
@State(Scope.Thread)
public class JacksonBenchmark {
    // Mapper and fixtures prepared in setup.
}
```

Running the GC profiler:

```bash
java -jar target/benchmarks.jar JacksonBenchmark -prof gc
```

Warmup/fork counts above are starting points. Run long enough to reach steady state and record raw results alongside runtime conditions. Never draw conclusions from brief multi-millisecond runs or benchmarks run alongside background CPU contention.

### 7.5. Load Testing Concurrency and Tail Latency

JMH measures isolated pieces under controlled conditions. Load tests must exercise:

- High request/message concurrency.
- Production-like payload mixes.
- Realistic buffers and thread pools.
- Backpressure and queue growth.
- Timeouts/retries.
- Heap and GC under sustained load.
- Consumer lag and dead-letter rates.
- Bursts of oversized payloads.

Never substitute microbenchmarks for load tests. A mapper fast in single-threaded runs can allocate heavily and trigger GC pauses under concurrency.

### 7.6. Streaming and Memory Limits

For large payloads, consider streaming reads/writes rather than materializing full `String`s or byte arrays. However, streaming does not automatically mean constant memory if Databind still builds a large object graph. For millions of records, process item-by-item or page-by-page instead of loading an entire `List`.

Measure buffer reuse and allocations matching production. If benchmarks reuse a `ByteArrayOutputStream` while production allocates a fresh buffer per request, results are unrepresentative.

### 7.7. Compression and Format Must Be Measured Separately

JSON, Smile, and CBOR are data encodings. Gzip/zstd are compression. Separate measurements for:

- Serialization time.
- Compression time.
- Compressed bytes.
- Decompression time.
- Deserialization time.

Compact binary encodings may shrink less under compression, while JSON often compresses heavily due to repeated field names. Only benchmarking representative payloads reveals real trade-offs.

## 8. Multi-Layered Testing to Build Evidence

No single test type covers all four pillars. An acceptance suite combines multiple layers.

| Layer | Goal | Example |
| --- | --- | --- |
| Unit tests | Serializer/deserializer and migration semantics | `BigDecimal`, `Instant`, IDs, enums |
| Contract tests | Stable wire shapes | JSON trees, golden fixtures, schemas |
| Compatibility tests | Cross-version readers/writers | V1 fixtures on V2 readers |
| Integration tests | Jackson within Spring, DB, and transport | `MockMvc`, brokers, persistence |
| Security tests | Malicious inputs and limits | Unknown types, deep nesting, huge strings |
| Performance tests | Resources and latency | JMH, load tests, GC profiler |
| Deployment tests | Rolling upgrades/rollbacks | Old/new consumers running concurrently |

### 8.1. Unit Tests

Verify custom serializers/deserializers, value objects, coercion, dates/times, and decimals. Test valid, boundary, and invalid inputs. Use independent expected values rather than re-reading output with the same logic and only checking for zero exceptions.

### 8.2. Contract Tests

Maintain golden JSON or schemas. Compare trees when whitespace/property ordering is outside the contract. When canonical bytes are used for signatures/hashes, test exact byte representations under specified canonicalization rules.

### 8.3. Compatibility Tests

Read historical fixtures using current code. When forward compatibility is required, read new payloads with older readers. Keep fixtures immutable unless an intentional contract change is reviewed.

### 8.4. Integration Tests

Verify the actual Spring Boot–configured mapper, request/response converters, validation, transactions, JPA fetch plans, message converters, and broker serialization. Never create a separate test `ObjectMapper` with features differing from production and assume the application context behaves identically.

### 8.5. Security Tests

Verify malformed inputs, parser constraints, unknown subtypes, privilege-spoofing fields, sensitive fields in responses, and error messages. Confirm failing requests leave zero side effects or partial writes.

### 8.6. Performance Tests

Run benchmarks on representative DTOs/payloads, then load-test end-to-end paths. Archive results, environment specs, dependency versions, and commits. Evaluate tail latency, allocation rates, and GC together.

## 9. Building a Four-Pillar Acceptance Matrix

A matrix lets release reviewers verify every requirement and piece of evidence:

| Pillar | Item | Required Evidence | Pass Condition |
| --- | --- | --- | --- |
| Correctness | Wire shape | Contract tests/golden files | Fields and token types match schema |
| Correctness | Decimal/time/ID | Semantic round-trip tests | Values, precision, and lexical IDs match |
| Correctness | Null/enum/polymorphism | Boundary tests | Defined policies enforced |
| Compatibility | Historical payloads | Historical fixtures | New reader handles all supported versions |
| Compatibility | Producer/consumer matrix | Cross-version tests | Required pairs pass |
| Compatibility | Jackson upgrades | Regression fixtures | Zero unexpected behavior drift |
| Security | Type handling | Unknown/disallowed type tests | Only allowlisted subtypes bind |
| Security | Parser/resource limits | Adversarial payload tests | Over-limit payloads rejected cleanly |
| Security | Data exposure | Response/log assertions | Zero non-contract fields or secrets leaked |
| Performance | Microbenchmarks | Raw JMH results | Within defined budgets |
| Performance | Concurrent load | Load reports | Latency/throughput/GC within SLOs |
| Performance | Payload size | Size reports | Within transport/storage budgets |

Status can be `PASS`, `FAIL`, or `NOT APPLICABLE`, with `NOT APPLICABLE` requiring justification. Never treat "not tested yet" as passing.

Performance thresholds must be agreed upon before running. Latency p95/p99, minimum throughput, allocation/message, payload caps, and error rates must come from system SLOs or baselines. If no SLO exists, document that as a gap needing a decision rather than inventing arbitrary standards.

## 10. Example Acceptance Test Suite for `PaymentEvent`

DTO:

```java
public record PaymentEvent(
    int schemaVersion,
    String eventId,
    String paymentId,
    BigDecimal amount,
    String currency,
    Instant occurredAt,
    PaymentStatus status
) {}
```

Mapper configured once matching production:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();
```

### 10.1. Testing Round-Trip Semantics

```java
@Test
void preservesPaymentSemantics() throws Exception {
    PaymentEvent original = new PaymentEvent(
        2,
        "evt-0001042",
        "pay-9007199254740993",
        new BigDecimal("1250.00"),
        "VND",
        Instant.parse("2026-11-12T03:30:00.123Z"),
        PaymentStatus.PAID
    );

    String json = mapper.writeValueAsString(original);
    PaymentEvent actual = mapper.readValue(json, PaymentEvent.class);

    assertEquals(original.schemaVersion(), actual.schemaVersion());
    assertEquals(original.eventId(), actual.eventId());
    assertEquals(original.paymentId(), actual.paymentId());
    assertEquals(0, original.amount().compareTo(actual.amount()));
    assertEquals(original.amount().scale(), actual.amount().scale());
    assertEquals(original.currency(), actual.currency());
    assertEquals(original.occurredAt(), actual.occurredAt());
    assertEquals(original.status(), actual.status());
}
```

### 10.2. Testing Wire Types

```java
@Test
void emitsContractedJsonTypes() throws Exception {
    String json = mapper.writeValueAsString(samplePayment());
    JsonNode root = mapper.readTree(json);

    assertTrue(root.get("schemaVersion").isIntegralNumber());
    assertTrue(root.get("eventId").isTextual());
    assertTrue(root.get("paymentId").isTextual());
    assertTrue(root.get("amount").isNumber());
    assertTrue(root.get("currency").isTextual());
    assertTrue(root.get("occurredAt").isTextual());
    assertTrue(root.get("status").isTextual());
}
```

### 10.3. Testing Invalid Inputs

```java
@Test
void rejectsAmountWithWrongWireType() {
    String invalid = """
        {
          "schemaVersion": 2,
          "eventId": "evt-1",
          "paymentId": "pay-1",
          "amount": "1250.00",
          "currency": "VND",
          "occurredAt": "2026-11-12T03:30:00Z",
          "status": "PAID"
        }
        """;

    assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue(invalid, PaymentEvent.class)
    );
}
```

This test assumes the contract requires `amount` as a JSON number and the mapper disables string-to-number coercion. Actual coercion settings must be verified on the production mapper.

### 10.4. Testing Historical Payloads

```java
@Test
void readsVersionOneFixture() throws Exception {
    PaymentEventV1 oldEvent = mapper.readValue(
        resourceBytes("/compatibility/payment-event/v1/complete.json"),
        PaymentEventV1.class
    );

    PaymentEvent current = migration.fromV1(oldEvent);

    assertEquals("evt-0001042", current.eventId());
    assertEquals("pay-9007199254740993", current.paymentId());
    assertEquals(0, new BigDecimal("1250.00")
        .compareTo(current.amount()));
}
```

Fixtures must be independent historical artifacts, never regenerated inside tests by the current mapper.

### 10.5. Testing Resource Limits

Construct payloads exceeding configured nesting or string length limits. Tests must confirm the parser rejects the input, the API returns an appropriate error, and no side effects remain. Avoid allocating giant payloads that crash the test runner; use sizes just above configured thresholds.

## 11. Performance Must Be Accepted Under Equal Semantics

When comparing mapper versions or formats, verify business-equivalent outputs first. If one serializer drops fields, rounds numbers, or omits timestamps, it may run faster simply by doing less work.

Workflow:

1. Use identical fixtures and DTOs.
2. Configure mappers equivalently per contract.
3. Verify semantic outputs before benchmarking.
4. Separate reads from writes.
5. Measure payload sizes independently.
6. Run JMH warmup/measurement/forks.
7. Collect allocation/GC data.
8. Run load tests with realistic concurrency and payload mixes.
9. Compare against baselines in the same environment.
10. Document trade-offs among latency, throughput, memory, and size.

Never judge solely by one ops/second number. A change might raise throughput while worsening allocations or p99 latency. Decide against overall SLOs.

## 12. Post-Deployment Observability

Pre-release acceptance does not end responsibility. Post-deploy, monitor signals showing contracts and runtime health:

- Deserialization error rates by schema version and event type.
- Unknown field, enum, and subtype counts.
- Dead-letter queue depth and consumer lag.
- Request validation failure counts.
- Payload size distributions.
- Serialization/deserialization latencies.
- CPU, heap, allocations, and GC.
- Database query counts/latencies if entity mapping is involved.
- Response error rates and timeouts.
- Log redaction and sensitive data checks.

Never log full payloads for monitoring. Emit controlled metadata like schema version, event type, byte length, and correlation ID. When sampling payloads for debugging, apply redaction, access controls, and retention limits.

Set alerts relative to baselines and SLOs. A sudden spike in unknown enums may indicate producers shipped new code before consumers upgraded. Unexpected payload size jumps may indicate new fields or unintended object graphs.

## 13. Rollout, Rollback, and Failure Plans

Before release, clarify:

- Do new readers support old payloads?
- Do new producers emit data old readers cannot parse?
- Can code roll back without rolling back persisted data?
- Must a V1 writer remain active during transition?
- On deserialization failure, do messages retry or route to dead-letter?
- Could retries cause duplicate side effects?
- Can payloads be replayed after fixing consumers?
- Which data must be kept untouched for auditing?

In event-driven systems, never discard failed messages just to keep consumer lag low. Store errors, schema versions, and correlation IDs; ensure controlled retries/dead-lettering. For API requests, return clear contract errors and avoid partial writes when validation fails.

Rollbacks must be tested against data already written by new writers. Rolling back application binaries does not automatically revert data schemas to older versions.

## 14. Reasons Acceptance Becomes Illusory

| Incomplete Check | What Is Missed |
| --- | --- |
| Round-trip on a single mapper | Shared writer/reader bugs still pass |
| Testing one sample payload | Misses missing/null/boundary/large collections |
| Checking only that JSON parses | Misses semantics or wire contracts |
| Testing only Java consumers | Misses precision and coercion in other clients |
| Testing only new schemas | Misses historical payloads |
| Turning on `ignoreUnknown` globally | Can silently drop extension fields |
| Checking only status 200 | Misses N+1 queries or leaked fields |
| Testing only valid payloads | Misses unsafe parser and type handling |
| Single-threaded JMH only | Misses tail latency/GC under concurrency |
| Comparing only payload sizes | Misses CPU, memory, and compression costs |
| Testing only pre-deploy | Misses real consumer lag and runtime errors |
| Auto-updating golden files | Can lock in a broken contract change |

Acceptance requires independent fixtures, negative tests, cross-version tests, and real measurements. Every check proves only the scope it actually exercises.

## 15. Pre-Release Acceptance Workflow

A practical workflow can be structured as:

1. **Lock scope:** list involved producers, consumers, storage, transport, formats, and versions.
2. **Lock contract:** fields, wire types, null/defaults, decimal/time/ID semantics, unknown fields, and schema version.
3. **Prepare fixtures:** historical payloads, new payloads, boundaries, and invalid inputs.
4. **Verify correctness:** wire shapes, semantic round-trips, validation, and custom mappings.
5. **Verify compatibility:** writer/reader matrix, migrations, replay, and rolling deployments.
6. **Verify security:** subtype allowlists, parser constraints, malformed payloads, mass assignment, and response/log redaction.
7. **Verify performance:** JMH, load tests, payload sizes, allocations, GC, and tail latency.
8. **Verify integration:** Spring mappers, HTTP/message converters, databases, and transaction boundaries.
9. **Review evidence:** link every acceptance criterion to concrete tests/reports/fixtures.
10. **Decide release:** mark `PASS`, `FAIL`, or `NOT APPLICABLE` with rationale for every item.
11. **Prepare rollout/rollback:** producer/consumer upgrade order, retries, dead-lettering, and replay.
12. **Monitor post-deploy:** schema errors, latencies, payload sizes, resources, and consumer lag.

Never equate "tests pass" with "release approved". The release owner must review the evidence, accept residual risks, and confirm dependent systems.

## 16. Sample Acceptance Record

A concise yet traceable record:

```text
Change:
  Mapper/configuration:
  DTO/schema version:
  Producer:
  Consumer:
  Jackson dependency versions:

Correctness:
  Wire contract:
  Round-trip fixtures:
  Edge cases:
  Result:

Compatibility:
  Historical versions:
  Writer/reader matrix:
  Migration:
  Result:

Security:
  Allowed subtype policy:
  Parser/resource limits:
  Validation and authorization:
  Redaction:
  Negative tests:
  Result:

Performance:
  JDK/JVM/hardware:
  Dataset/profile:
  JMH result:
  Load test result:
  p95/p99:
  Allocation/GC:
  Payload size:
  Result:

Deployment:
  Rollout order:
  Rollback compatibility:
  Retry/dead-letter:
  Monitoring:
  Owner/decision:
```

Records must link to raw JMH results, test reports, fixtures, schemas, and exact commits. Never write just "all tests passed", as reviewers cannot tell which tests ran or on which dependency versions.

## 17. Comprehensive Practice Exercise

Build a change for `PaymentEvent` at schema version 2. The payload holds event ID, payment ID, amount, currency, `occurredAt`, and status. The system includes a REST API, a message consumer, and JSON persistence.

Steps:

1. Write the V2 contract specifying JSON types, requiredness, null/defaults, and schema version.
2. Choose `BigDecimal` for amount, `String` for IDs, and `Instant` for event timestamps.
3. Register `JavaTimeModule` and configure the production mapper.
4. Store V1 fixtures from the old producer and independent V2 fixtures.
5. Write wire-shape tests for V2.
6. Write semantic round-trip tests for decimals, timestamps, and IDs.
7. Write tests for missing/null/zero/empty and unknown enums.
8. Write V1 migration to the current domain model.
9. Run the writer/reader compatibility matrix across required pairs.
10. Verify older readers encountering new fields or enums.
11. Define unknown-subtype policies and allow only registered subtypes.
12. Set limits for nesting, strings, numbers, and message size matching valid payloads.
13. Send malformed/deep/oversized payloads and confirm controlled rejections.
14. Confirm request DTOs prevent clients from setting administrative fields.
15. Confirm responses and logs contain no secrets or internal fields.
16. Build JMH benchmarks for read/write across small/medium/large fixtures.
17. Measure throughput, load-test p95/p99, allocations, GC, and output sizes.
18. Run integration tests through Spring HTTP/message converters.
19. Simulate rolling deployments and rollbacks.
20. Compile the evidence record, marking `PASS`/`FAIL`/`NOT APPLICABLE` with reasons.
21. Identify metrics to monitor post-deploy.
22. Issue a release decision only when gates have evidence and the owner accepts remaining risks.

The exercise is complete when the team can demonstrate that V2 payloads match the contract, V1 data still reads with exact semantics, untrusted inputs are bounded, performance fits system budgets, and rollout has clear error/rollback paths.

## 18. Key Takeaways

- Serialization acceptance rests on four pillars: correctness, compatibility, security, and performance.
- Passing round-trips proves only one read/write path; it does not prove contracts against independent consumers.
- Write measurable acceptance criteria before running tests; take performance thresholds from SLOs/baselines.
- Verify both JSON wire shapes and semantic values.
- Preserve `BigDecimal`, currency, `Instant`/offset/precision, and lexical IDs per contract.
- Distinguish missing, null, empty, zero, and defaults.
- Maintain independent historical fixtures and test writer/reader matrices.
- Schema version differs from Jackson version; re-run fixtures when upgrading dependencies.
- Use subtype allowlists; never enable broad default typing for untrusted inputs.
- Bound message size, nesting, strings, numbers, collections, and concurrency.
- Deserialization does not replace validation, authorization, or mass-assignment defenses.
- Never leak secrets in responses, exceptions, or logs.
- Measure throughput, tail latency, allocations, GC, and payload sizes under representative workloads.
- Use JMH for microbenchmarks and load/integration tests for end-to-end paths.
- Verify both JSON contracts and SQL/transport behavior when persistence or brokers are involved.
- Prepare rollout, rollback, retries, dead-lettering, and replay before releasing.
- Archive test reports, fixtures, raw benchmarks, dependency versions, and commits so decisions are reproducible.
- Post-deploy, keep monitoring schema errors, consumer lag, latencies, payload sizes, and resource usage.

A Jackson change is accepted only when data remains accurate, supported versions still interoperate, payloads cannot trivially compromise safety or exhaust resources, and performance satisfies real-world requirements. Turn every condition into an evidence-backed acceptance criterion, then use the four-pillar matrix to make a clear, auditable release decision.
