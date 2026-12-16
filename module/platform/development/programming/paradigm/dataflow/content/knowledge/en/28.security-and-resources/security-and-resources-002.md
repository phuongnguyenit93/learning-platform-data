# Schema, Record Size, and Anomaly Validation

In a dataflow pipeline, data crosses multiple boundaries: sources read from files or brokers, parsers convert bytes into records, operators transform schemas, stateful operators store values, and sinks write to external systems. An invalid or abnormally large record can corrupt computations, slow down a partition, exhaust memory, build up queue backlogs, or crash workers. Therefore, checking schemas, sizes, and data validity is an integral part of pipeline design.

Validation must occur before data travels deep into resource-intensive operators. Sources need to limit payload sizes before parsing; parsers need to limit nesting depth and element counts; validators need to check schemas and business rules; operators need to monitor cardinality, state growth, and data distributions; and sinks need to verify output contracts. When a record fails validation, the pipeline must enforce an explicit policy: reject, quarantine, send to a dead-letter queue (DLQ), retry within limits, or halt the job if the error compromises correctness.

This lesson belongs to the **Security and Resources** chapter of the DATAFLOW_PROGRAMMING module. It focuses on designing validation across boundaries, detecting oversized or anomalous records, protecting resources, and handling invalid records while preserving traceability.

## 1. Why Is Validation Part of Dataflow?

A dataflow graph assumes that nodes receive data conforming to a contract. If a source emits a record with a broken schema, an operator may misread fields, drop data, or throw exceptions. If a record is unusually large, a single deserialization can allocate many objects and cause memory pressure. If values are type-valid but business-anomalous, downstream aggregations can produce incorrect results.

Validation protects three properties:
- **Correctness:** records have structures and values matching the contract.
- **Resource safety:** records do not exceed CPU, memory, queue, state, or I/O limits.
- **Operational safety:** invalid records are classified, traced, and handled under controllable policies.

Validation is not a single check function at the start of a source. Each node that produces a new schema or invariant requires validation at key boundaries: ingress, after major transforms, before stateful operators, and before sinks.

## 2. Defining a Record Contract

A record contract should specify:
- Schema name and version.
- Required, optional, and nullable fields.
- Data types, precision, units, and value ranges.
- Timestamp rules, timezones, and event-time semantics.
- String length, element count, and payload size limits.
- Key, uniqueness, and idempotency rules.
- Compatibility rules when the schema evolves.
- Behavior when fields are missing, unknown, or invalid.

Example contract for `OrderEvent`:

| Field | Type | Rules |
|---|---|---|
| eventId | string | Required, max 64 characters, used for tracing/idempotency |
| schemaVersion | integer | Required, supported version |
| orderId | string | Required, max 64 characters |
| customerId | string | Required, max 64 characters |
| amount | decimal | Non-negative, precision/scale per business rules |
| currency | string | Supported currency code |
| eventTime | timestamp | Required, explicit timezone/UTC semantics |
| items | array | Bounded element count and per-item size |

Contracts must be specific enough for producers and consumers to implement independently. A statement like "amount is a valid number" is insufficient; precision, scale, currency unit, range, and overflow handling must all be defined.

## 3. Validation Across Boundaries

~~~mermaid
flowchart LR
    S["Raw source bytes"] --> L["Byte-size / framing limit"]
    L --> P["Bounded parser"]
    P --> V["Schema + field validation"]
    V --> B["Business invariants"]
    B --> T["Transform / stateful operators"]
    T --> O["Output contract validation"]
    O --> K["Sink"]
    V --> Q["Quarantine / DLQ"]
    B --> Q
    O --> Q
~~~

This ordering rejects oversized payloads before parsing, rejects malformed structures before executing business logic, and verifies outputs after transformation. Depending on the workload, some checks may be combined inside a parser or operator, but boundaries and policies must remain explicit.

Not every error should stop the entire job. A malformed record can be quarantined; an unsupported schema version can be routed to a DLQ; a critical invariant violated across an entire batch may require failing fast. Distinguish localized data errors from configuration or code defects.

## 4. Schema Checks: Structure, Types, and Fields

Fundamental validation layers:
1. **Field presence:** are all required fields present?
2. **Nullability:** is null permitted for the field?
3. **Type:** does the value have the expected type without lossy coercion?
4. **Range/precision:** do numbers fall within allowed ranges and precision/scale?
5. **Format:** do UUIDs, emails, currency codes, timestamps, or enums match valid formats?
6. **Unknown fields:** are unknown fields rejected, ignored, or preserved?
7. **Cross-field constraints:** are two or more fields mutually consistent?

Implicit type coercion requires caution. Converting floating-point numbers to integers can truncate decimals; casting large numbers into narrower types can overflow; parsing timestamps without timezones can produce different instants across environments. For monetary data, prefer fixed-precision decimals over binary floating point.

## 5. Schema Evolution and Compatibility

Schemas evolve over time. A new consumer may read old data; an old consumer may continue receiving new data during a rolling deployment. Choose an appropriate compatibility policy.

| Policy | General meaning | Typical compatible changes |
|---|---|---|
| Backward | New consumer reads data written by old producer | Adding an optional field with a default supported by the format |
| Forward | Old consumer reads data written by new producer | Adding a field that old consumers can ignore |
| Full | Both old and new producers/consumers are compatible within policy scope | Combining backward and forward conditions |

Actual compatibility depends on the schema format and registry. Across Avro, Protobuf, JSON Schema, or internal formats, rules for defaults, optionality, enums, and unknown fields differ. Do not merely bump `schemaVersion` and assume all consumers remain compatible.

Safe rollout process:
- Add new fields in a compatible manner first.
- Deploy consumers capable of reading both old and new schemas.
- Only then emit data using the new schema.
- Remove old fields only after all consumers have transitioned.
- Test fixtures across multiple versions before release.

## 6. Missing, Null, Empty, and Default Are Not the Same

In many schemas, the following states carry distinct semantics:
- Field absent from the record.
- Field present with a `null` value.
- Field is an empty string or empty array.
- Field carries a default value sent by the producer.
- Field is populated with a default by the consumer during parsing.

For example, an absent `discount` may mean discount has not been calculated; `discount: null` may mean unknown; `discount: 0` asserts zero discount. If a consumer silently converts all three to `0`, business logic loses information.

The contract must state whether defaults are applied by the producer or the consumer, and whether a default represents an actual value or merely a fallback.

## 7. Bounding Record Size Before Parsing

Byte limits must be enforced as early as possible, directly at the source/framing layer. Waiting until after deserialization to measure object size means the system has already spent memory allocating the object graph.

Typical required limits:
- Maximum message/frame bytes.
- Maximum decompressed bytes after decompression.
- Maximum string/field bytes.
- Maximum array/list/map entries.
- Maximum nesting depth.
- Maximum number of fields or token count.
- Maximum batch bytes and record count.

For compressed payloads, bound both compressed size and decompressed size. A small payload on the wire can decompress into enormous data. Checking only compressed file size does not protect the parser.

With JSON/XML, streaming parsers can enforce token counts, nesting depth, and string lengths while reading. Avoid parsing an entire payload into an unbounded object tree before validating.

## 8. Serialized Size Differs from Retained Memory

A 10 KB record on the wire does not mean it occupies only 10 KB on the heap. After deserialization, a record may retain byte arrays, Strings, collections, object headers, references, and metadata. A batch also adds its own buffers and wrappers.

For sizing, measure at least:
- Serialized bytes per record: size on the wire or in a file.
- Retained heap bytes per record: size of the live object graph kept in memory.
- Peak bytes per batch: payload plus overhead while building/serializing.
- Decompressed bytes: size after decompression.
- State bytes per key/window: state retained over time.

Prefer measuring p50, p95, p99, and maximum rather than relying solely on averages. A few huge records can dictate peak memory even when most records are tiny.

## 9. Anomalous Data: Structural vs. Business Errors

Not every anomalous record violates a schema. A record may be well-typed yet break invariants or deviate sharply from normal distributions.

| Anomaly category | Example | Risk |
|---|---|---|
| Structural | Missing required field, type mismatch, unknown schema version | Parser/operator crash or dropped data |
| Range | Negative amount, excessive quantity, out-of-range timestamp | Wrong business outcomes |
| Cross-field | Currency mismatches country, `endTime` before `startTime` | Data inconsistency |
| Size/cardinality | Oversized string, huge array, too many tags | Memory/CPU spike, state bloat |
| Temporal | Stale event, future timestamp, out-of-order | Incorrect windows/state or prolonged retention |
| Duplicate | Repeated `eventId`, redelivered retry | Double-counted aggregates/side effects |
| Distributional | Value suddenly jumps 100x, one key dominates traffic | Skew, overload, or upstream bug |
| Security-related | Unexpected payload content, field injection | Downstream risk if handled unsafely |

Classification drives policy. Schema errors may be rejected; duplicates may be deduplicated; late events may follow watermark/allowed-lateness rules; anomalous values may trigger alerts or quarantine depending on severity.

## 10. Checking Business Invariants

Invariants state conditions that must always hold within the business domain. For example:
- Quantity must be greater than 0 and below the order limit.
- Amount must be non-negative with a valid currency.
- `eventTime` must not exceed the defined future bound.
- `endTime` must be greater than or equal to `startTime`.
- An `eventId` must not apply side effects more than once within the idempotency window.
- Allocated parts must sum to the source total within an agreed tolerance.

Cross-field checks are often more important than single-field checks. For instance, `amount = 100` and `currency = USD` are individually valid, yet if the account only supports `VND`, the record violates that account's contract.

Do not embed all business rules inside the parser. The parser converts bytes into typed data; the validator checks schemas and invariants; domain operators enforce context-dependent rules. This layering makes errors unambiguous and easier to test.

## 11. Detecting Distributional Anomalies

A value may lie within allowed bounds yet still be anomalous compared to history. For example, a customer normally emits 10 events/minute and suddenly emits 50,000 events/minute; a region normally accounts for 5% of traffic and spikes to 90%.

Metrics to track:
- Count/rate by source, tenant, key, or event type.
- Mean, median, percentiles, and variance.
- Rates of nulls, invalids, duplicates, and unknown enums.
- Record size distribution.
- Key cardinality and rate of new keys.
- Event-time lag and skew between event time and processing time.

Do not apply a single global threshold across all tenants or keys when natural distributions differ. Use group-level baselines, rolling windows, or robust statistics such as median and median absolute deviation (MAD). In sensitive systems, anomaly thresholds should emit signals for investigation; do not automatically discard data merely because a point falls outside a distribution without an explicit policy.

## 12. Duplicates, Ordering, and Anomalous Timestamps

Distributed dataflows regularly experience retries, redeliveries, and multiple partitions. Records can arrive duplicated or out of event-time order.

Handling duplicates:
- Use a stable `eventId` or idempotency key.
- Define deduplication scope: job-wide, per-key, per-window, or over a bounded duration.
- Retain deduplication state long enough to cover the retry/redelivery horizon.
- Make sinks idempotent or use transactional writes when required.
- Measure duplicate rates and dropped record counts.

Handling ordering/time:
- Distinguish event time, ingestion time, and processing time.
- Define watermarks and allowed lateness.
- Specify whether excessively late records are dropped, update state, go to a side output, or go to quarantine.
- Check for missing timezones, wrong units (seconds/milliseconds), or clock skew.
- Never use `eventTime` alone as a deduplication key when multiple valid events can share the same timestamp.

## 13. Poison Records and Retry Limits

A poison record is a record that consistently fails an operator, causing the same partition or batch to loop repeatedly. Examples include a string exceeding parser limits, an unsupported enum, or a value causing numeric overflow.

With unbounded retries, a single record can keep workers busy, increase lag, and block valid records behind it. Distinguish:
- **Transient failure:** timeout, network reset, or temporary service unavailability; retry with backoff and limits.
- **Permanent data failure:** invalid schema, missing required field, or invalid value; typically do not retry the same payload.
- **Code/configuration failure:** logic or configuration defect; mass retries increase load without fixing the root cause.

Configure max attempts, exponential backoff, jitter, and a retry budget. Beyond the threshold, route the record to quarantine/DLQ, or halt the pipeline if continuing could corrupt data. Avoid synchronous retries on the same thread when that ties up workers and starves the executor.

## 14. Quarantine and Dead-Letter Queues

Quarantine/DLQ storage retains rejected records for investigation or reprocessing. A DLQ envelope should include:
- Source/topic/file and partition/offset or record location.
- Event ID/correlation ID if safely readable.
- Schema version and parser/validator version.
- Error code and failing field path.
- Receive timestamp and attempt count.
- Original payload, or an encrypted/access-controlled version per policy.
- Run ID and operator where the record was rejected.

DLQs also require resource limits. Set retention, quotas, maximum payload bytes, encryption, access controls, and alerts on backlog growth. Define a policy if the DLQ fills up: pause the source, fail closed, spill to durable storage, or apply approved load shedding. Never silently drop failed records.

Replaying from a DLQ must pass through the current validator and enforce idempotency. If schemas or business rules were updated, record the validator version and replay run to track which records were accepted after the fix.

## 15. Safe Logging on Validation Failures

Logs must help locate the record and root cause without leaking sensitive data. Never log full payloads, tokens, passwords, access keys, payment data, or personal information by default.

Log controlled metadata:
- Masked/hashed `eventId` or correlation ID.
- Source, partition, offset, and schema version.
- Operator/validator name and version.
- Error code, field path, and rule name.
- Payload size and parser depth/count where relevant.
- Action taken: rejected, quarantined, retried, or dropped per policy.

Limit error message and field value lengths in logs. Sanitize newlines and control characters to prevent log injection. Enforce access controls and retention on DLQs and logs; apply encryption when original payloads must be retained for investigation.

Metrics must not use `eventId`, `customerId`, or raw fields as labels because cardinality can grow without bound. Use low-cardinality labels such as `source`, `validator`, `error_code`, `schema_version`, and `action`; per-record identifiers belong in access-controlled logs/traces.

## 16. Schema Registries and Contract Governance

With multiple producers and consumers, a schema registry or versioned contract store centralizes schema management. A registry can store schemas, versions, compatibility policies, and metadata; producers and consumers fetch schemas by ID or subject.

Recommended workflow:
1. Producers register new schemas in CI or release workflows.
2. Verify compatibility against active versions.
3. Run contract tests between producers and consumers.
4. Release consumers capable of handling the new version.
5. Migrate producers to the new schema under a rollout plan.
6. Monitor unknown versions, parse errors, and rejection rates.

A registry alone does not guarantee that runtime data obeys the schema. Producers may mis-serialize, or sources may contain legacy or corrupted records. Consumers still need boundary validation and policies for unknown schema IDs/versions.

## 17. Testing Validation and Anomaly Detection

Validation tests must cover valid, boundary, and error cases. A useful test suite includes:
- Valid schemas for every supported version.
- Each required field missing.
- Null, empty, and default values.
- Type mismatches and numeric overflows.
- Strings, arrays, maps, and payloads just below and above limits.
- Nesting depth and token counts exceeding limits.
- Malformed UTF-8 or incorrect frame lengths.
- Future, stale, and out-of-order timestamps.
- Duplicate `eventId`s and post-retry replays.
- Unknown enums/fields and new schema versions.
- Violated cross-field invariants.
- Full DLQs or DLQ write timeouts.

Fuzz testing generates random inputs to uncover parser crashes, stack overflows, or validation gaps. Property-based testing verifies invariants such as: any payload exceeding `MAX_PAYLOAD_BYTES` is always rejected before parsing; every accepted record has a valid `eventId`; item counts never exceed `MAX_ITEMS`.

For anomaly detectors, use time-series fixtures to evaluate false positives and false negatives. Test seasonal traffic, peak hours, new tenants, and legitimate post-rollout shifts.

## 18. Validation Metrics and Alerts

Instrument validation to track data quality and catch regressions:
- Records received and records accepted.
- Rejected count/rate by error code.
- Quarantine/DLQ write count and backlog bytes.
- Payload size histograms before and after decompression.
- Parser latency and validation latency.
- Unknown schema version counts.
- Duplicate rate and late-event rate.
- Unknown field/enum counts.
- Per-source/per-tenant rates using bounded-cardinality labels.
- Rate limit hits, admission rejections, and circuit breaker openings.

Alerts should rely on rates and trends rather than absolute counts alone. For example, a rejection rate jumping from 0.01% to 8% after deployment likely signals a producer/consumer schema mismatch. A steadily growing DLQ backlog indicates unaddressed data defects or investigation processes falling behind.

Never use raw payloads, `eventId`, or `customerId` as metric labels. Unbounded-cardinality labels exhaust metrics backend memory and can cause observability outages.

## 19. Workflow for Handling an Invalid Record

1. Receive frame and check byte size before parsing.
2. Parse using a parser bounded on depth/tokens/strings.
3. Validate schema version, field presence, types, and ranges.
4. Check business invariants and key/time semantics.
5. If valid, admit the record into the graph.
6. If invalid, build an error envelope containing only necessary metadata.
7. Durably write to DLQ/quarantine before committing source offsets if required by contract.
8. Emit metrics and structured logs with correlation IDs; never log raw secrets/payloads.
9. Monitor retries, DLQ backlog, and rejection rates.
10. Once the producer/validator is fixed, replay in a controlled, idempotent manner.

~~~mermaid
flowchart TD
    A["Receive frame"] --> B["Check bytes and framing"]
    B --> C["Bounded parse"]
    C --> D["Schema validation"]
    D --> E["Business invariants"]
    E --> F["Accept into graph"]
    B --> Q["Reject / quarantine"]
    C --> Q
    D --> Q
    E --> Q
    Q --> L["Durable DLQ + safe metadata"]
~~~

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Validating only after deserialization | Oversized payloads already occupy memory | Enforce byte and decompressed size limits before parsing |
| Checking only wire size | Object graphs can be far larger | Measure retained size and allocations |
| Allowing unbounded arrays/depth | CPU/stack/memory exhaustion | Limit tokens, depth, fields, and entry counts |
| Silent type coercion | Precision loss or overflow | Validate types, ranges, and precision explicitly |
| Conflating missing, null, and zero | Loss of semantics | Define each state explicitly in the contract |
| Retrying poison records infinitely | Partition stalls, lag grows | Bound retries, quarantine permanent failures |
| Dropping invalid records silently | Data loss and poor auditability | Route to DLQ or reject per durability policy |
| Committing offsets before DLQ writes | Records may be lost | Coordinate offset commits with durable quarantine |
| Logging full payloads | Data exposure and log injection | Log safe metadata, sanitize, and mask |
| Metric labels with event/customer ID | Unbounded cardinality growth | Use low-cardinality label sets |
| Rigid anomaly thresholds | False positives on legitimate traffic shifts | Group-based baselines and policy reviews |

## 21. Practice Exercise

A pipeline consumes `OrderEvent` messages from a broker. The JSON payload contains `eventId`, `schemaVersion`, `customerId`, `amount`, `currency`, `eventTime`, and `items`. The source currently permits messages up to 10 MB; the parser builds a full object tree; the validator only checks that `amount` is non-negative; failing records are retried infinitely.

**Questions:**

1. Which limits should be enforced before parsing?
2. Why is a 10 MB wire limit insufficient to protect memory?
3. Which fields and invariants belong in the `OrderEvent` contract?
4. How do you distinguish missing, null, empty, and default?
5. How should unsupported `schemaVersion` values be handled?
6. How do you detect duplicates and late events?
7. Should schema-invalid records be retried infinitely?
8. What metadata should the DLQ store, and how should it be protected?
9. When should you quarantine, alert, or fail the entire job?
10. Which metrics help detect when a producer starts sending oversized payloads or widespread schema errors?

**Suggested Answers:**

1. Limit frame bytes, decompressed bytes, nesting depth, token count, string length, array/map entries, and parsing time.
2. Deserialization can produce object graphs, collections, and strings much larger than the wire payload; compressed payloads can also expand many-fold.
3. Specify required/nullable fields, types, ID lengths, amount precision/scale/range, currency enum, timestamp timezone/future bounds, and max item count.
4. Specify distinct semantics in the schema and never coerce all states into zero or empty.
5. Reject or route to DLQ/quarantine; pause the source if unknown versions appear widely and risk misinterpreting data.
6. Use `eventId`/idempotency keys with appropriate retention; distinguish event time, ingestion time, and processing time; define watermarks/allowed lateness.
7. No. Schema errors are usually permanent failures; retries apply only to transient failures and must be bounded.
8. Source, partition/offset, safe event ID, schema version, validator version, error code/field path, timestamp, attempts, and encrypted/access-controlled payload if retained.
9. Quarantine localized errors; alert on rising error rates; fail/pause on widespread schema regressions or when durable DLQ writes fail.
10. Payload size histograms, decompressed size, rejection rates by error code/schema version/source, parser latency, and DLQ backlog.

## 22. Java 17 Example: Validating Size and Schema of OrderEvent

The following example illustrates two separate steps: checking bytes before parsing, then validating the typed record. Real-world parsers must also enforce their own token/depth/string limits; a byte-size gate does not replace those limits.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Set;

public class OrderEventValidator {
    private static final int MAX_PAYLOAD_BYTES = 256 * 1024;
    private static final int MAX_ID_LENGTH = 64;
    private static final int MAX_ITEMS = 100;
    private static final Set<String> CURRENCIES = Set.of("VND", "USD", "EUR");

    public record OrderEvent(
            String eventId,
            int schemaVersion,
            String orderId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime,
            List<String> items) {}

    public record ValidationResult(boolean accepted, String errorCode) {
        static ValidationResult ok() {
            return new ValidationResult(true, "OK");
        }

        static ValidationResult reject(String code) {
            return new ValidationResult(false, code);
        }
    }

    public static ValidationResult checkPayloadSize(byte[] payload) {
        if (payload == null) return ValidationResult.reject("NULL_PAYLOAD");
        if (payload.length > MAX_PAYLOAD_BYTES) {
            return ValidationResult.reject("PAYLOAD_TOO_LARGE");
        }
        return ValidationResult.ok();
    }

    public static ValidationResult validate(OrderEvent event, Instant now) {
        if (event == null) return ValidationResult.reject("NULL_RECORD");
        if (now == null) return ValidationResult.reject("MISSING_VALIDATION_TIME");
        if (!validId(event.eventId())) return ValidationResult.reject("INVALID_EVENT_ID");
        if (!validId(event.orderId())) return ValidationResult.reject("INVALID_ORDER_ID");
        if (!validId(event.customerId())) return ValidationResult.reject("INVALID_CUSTOMER_ID");
        if (event.schemaVersion() != 1 && event.schemaVersion() != 2) {
            return ValidationResult.reject("UNSUPPORTED_SCHEMA_VERSION");
        }
        if (event.amount() == null || event.amount().signum() < 0
                || event.amount().precision() > 14 || event.amount().scale() > 2) {
            return ValidationResult.reject("INVALID_AMOUNT");
        }
        if (event.currency() == null || !CURRENCIES.contains(event.currency())) {
            return ValidationResult.reject("UNSUPPORTED_CURRENCY");
        }
        if (event.eventTime() == null
                || event.eventTime().isAfter(now.plusSeconds(300))) {
            return ValidationResult.reject("INVALID_EVENT_TIME");
        }
        if (event.items() == null || event.items().size() > MAX_ITEMS) {
            return ValidationResult.reject("INVALID_ITEM_COUNT");
        }
        for (String item : event.items()) {
            if (item == null || item.isBlank() || item.length() > 128) {
                return ValidationResult.reject("INVALID_ITEM");
            }
        }
        return ValidationResult.ok();
    }

    private static boolean validId(String value) {
        return value != null && !value.isBlank() && value.length() <= MAX_ID_LENGTH;
    }
}
~~~

This example uses `BigDecimal` to enforce precision/scale on `amount` and takes `now` from the caller so tests can pin the clock. In production, currency, precision, timestamp, and schema version limits must come from the actual contract; constants in the example are illustrative only.

The processing flow should call `checkPayloadSize` before the parser. Only when the payload satisfies the size limit should it be parsed into an `OrderEvent` and passed to `validate`. On parse errors, return a structured error code instead of writing raw exceptions or payloads to logs.

In the example, the byte array has already been constructed by a framing layer. For untrusted payloads, the transport/framing layer must validate length prefixes and count bytes received before allocating the full array; `checkPayloadSize` is an extra pre-parser guard, not a substitute for allocation limits at the read layer.

## 23. Parsers Must Enforce Resource Limits

Parsers process untrusted input. You must configure or enforce:
- Maximum bytes before decompression and maximum decompressed bytes.
- Maximum nesting depth.
- Maximum token count and object field count.
- Maximum string length and numeric token length.
- Maximum array/map entries.
- Maximum parsing time or cancellation deadline if supported by the parser.
- Valid charsets and handling of malformed UTF-8.

Avoid parsers that allow unbounded entity expansion or external entity resolution when unneeded. For XML, disable external entities/DTDs as appropriate and bound expansion. For JSON, bound nesting and token counts. For binary formats, validate length prefixes before allocating buffers.

Do not trust producer-declared lengths blindly. Compare declared lengths against actual bytes received and configured limits before allocating. When reading streams, handle frames split across network chunks and avoid allocating based on unvalidated lengths.

## 24. Validation in Streaming vs. Batch Pipelines

In streaming, validation runs continuously on each record or micro-batch. Avoid letting a single invalid record fail an entire batch when policy allows per-record isolation.

In batch processing, you can choose:
- **All-or-nothing:** the whole batch fails if any record is invalid; suitable when atomicity is required.
- **Partial acceptance:** valid records proceed while invalid records are quarantined; accepted/rejected counts must be reported.
- **Threshold-based failure:** proceed if error rate stays below a threshold, fail the job if exceeded.

With partial acceptance, sinks and checkpoints must remain consistent. Do not commit source offsets for a batch containing rejected records until those records have been durably written to the DLQ/quarantine per contract. Committing first and then failing a DLQ write can lose records.

## 25. Placing Validation Before Stateful Operators

The later validation runs, the more wasted work has occurred and the higher the risk of polluting state with bad data. Run cheap checks early:
1. Byte/frame size before parsing.
2. Schema, field types, and field counts after parsing.
3. Ranges and cross-field invariants before heavy transforms.
4. Key/time validation before partitioning, windowing, or keyed state.
5. Output schema validation before sinks.

Some rules depend on reference data or state and cannot be evaluated at ingress. For example, checking whether `customerId` exists requires a lookup; detecting duplicate `eventId`s requires deduplication state. Distinguish static validation from contextual validation and place each where sufficient information is available.

## 26. Resource Protection and Admission Control

Validation alone is insufficient if the system accepts more valid records than it has capacity to process. Resource protection requires combining:
- Maximum payload bytes and decompressed bytes.
- Queues bounded by record count and bytes.
- Per-tenant rate limits and concurrency limits.
- Batch size and in-flight request caps.
- State size/TTL/cardinality limits.
- Timeouts, retry budgets, and circuit breakers for dependencies.
- Disk quotas for spill and DLQs.
- Admission control when downstream is overloaded.

Per-tenant rate limiting prevents one producer from exhausting shared resources. Quotas require fairness and explicit policies; never rely on self-declared client fields as identity without authentication.

## 27. Anomaly Response: Alert, Quarantine, or Fail Job?

Choose actions based on severity:

| Situation | Recommended action | Rationale |
|---|---|---|
| Optional field missing with valid default | Accept and record metric | Does not violate contract |
| Unknown field in forward-compatible schema | Ignore/preserve per policy | Supports rolling deployments |
| Payload exceeds hard byte limit | Reject before parse, quarantine metadata | Protects memory/CPU |
| Unsupported schema version | DLQ or pause source per policy | Avoids misinterpreting structure |
| Single record fails business invariant | Quarantine or reject | Isolates bad data |
| Sudden spike in error rate across many records | Alert and consider failing fast | Likely producer/schema regression |
| Single key generates abnormal traffic/state | Rate limit or isolate key/tenant | Protects other partitions |
| DLQ write fails | Pause/fail per durability policy | Avoids losing failed records |

Do not automatically drop data simply because a detector flags an anomaly. For financial or operational data, quarantine and human review may be safer; for non-critical telemetry, load shedding may be acceptable if policy allows.

### Key Takeaways

**Schema, size, and anomaly validation must happen before records consume excessive resources or corrupt downstream state.** Enforce byte limits before parsing, structural limits inside parsers, schema and invariant validation at boundaries, track duplicates/time/distributions, and handle permanent failures via controlled quarantine/DLQs. Combine validation with bounded queues, rate limits, concurrency limits, retry budgets, and metrics to protect both correctness and pipeline resources.
