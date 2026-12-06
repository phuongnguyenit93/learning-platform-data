# Controlling Exceptions and Conversion Errors Per Record

In a data pipeline, a record with an invalid amount, malformed timestamp, or missing customer ID can appear among millions of valid records. If a single bad row halts the entire batch, results may never be produced; if every exception is caught and ignored, the pipeline appears to succeed while silently dropping data. **Per-record error control** designs each input record to receive an explicit decision while real system-level failures are still surfaced and handled at the proper scope.

This lesson belongs to the **Data Transformation** chapter of the **DATA_PROCESSING** module. Learners apply normalization, filtering, transformation, joining, grouping, and aggregation using Java Collections and the Stream API, then extend error contracts to batch, streaming, and distributed environments involving state, time windows, backpressure, checkpoints, replays, and output verification.

## 1. Why Must Exceptions Be Classified Before Handling?

Consider a pipeline computing daily revenue by segment:

```mermaid
flowchart LR
    A["Read source record"] --> B["Validate / normalize / cast"]
    B -->|Valid| C["Lookup customer, business filter"]
    B -->|Data error| D["Quarantine + error code"]
    C -->|Eligible| E["Group + sum"]
    C -->|Excluded from metric| F["Excluded + reason"]
    C -->|Reference error| D
    E --> G["Write results + reconcile"]
```

In this flow, **not everything excluded from revenue is an exception**. A `CANCELLED` order is valid yet excluded by the metric rule; a negative amount may violate the data contract; an unreachable database is an infrastructure failure. Three distinct situations call for three distinct responses.

| Situation Category | Example | Appropriate Handling Scope | Outcome or Action |
| --- | --- | --- | --- |
| **Identifiable invalid data** | Missing `eventId`, `amountVnd=-900`, timestamp missing offset | Per record | Quarantine record, log reason code and source |
| **Valid data outside metric scope** | `CANCELLED` in paid revenue report | Per business rule | `EXCLUDED_BY_RULE`, counted separately from errors |
| **Identity or version conflict** | Same `eventId` with differing business payload | Per record, key, or affected group | Quarantine/review conflict; may block key publication |
| **Missing contract reference** | `customerId` absent from finalized customer snapshot | Per record, if snapshot is trusted | Quarantine or wait for reference per policy |
| **Transient infrastructure error** | DB pool exhausted, broker interruption, HTTP 503 | Task, partition, or job | Bounded retry, backoff, preserve progress; do not mislabel data |
| **Code/configuration bug** | Code `NullPointerException`, broken schema mapping | Task or job | Fail loudly, fix code/config, reprocess under control |
| **Resource exhaustion** | Out of memory, queue overflow | Pipeline | Backpressure, bounded buffers, stop/recover by design |

Key insight: **classify by root cause and recoverability**, never solely by exception class name. A customer lookup failure may be `UNKNOWN_CUSTOMER` against a complete snapshot, or a transient infrastructure fault if the lookup service is down.

## 2. Inputs and Outputs of a Fallible Transformation Step

Instead of assuming a function always returns a valid object, define a contract:

```text
transform(rawRecord, config, referenceSnapshot)
  -> Converted(value, metadata)
   | Rejected(field, reasonCode, sourceRef)
```

For operational failures not attributable to a single record, the function or caller should **throw an exception for runtime supervision to handle**, rather than faking a `Rejected` result. In practice, keep the transformation layer as **pure** as possible: never send messages, commit offsets, or write to databases inside a `map` branch.

Minimal input contract for the order example:

| Field | Condition | On Violation |
| --- | --- | --- |
| `sourceRef` | Identifies file/version/line or topic/partition/offset | Ingestion contract error; record must remain locatable |
| `eventId` | Non-blank, stable across replays, unique per source scope | `MISSING_FIELD` or `CONFLICTING_EVENT_ID` |
| `customerId` | Non-blank, exists in chosen reference snapshot | `MISSING_FIELD` / `UNKNOWN_CUSTOMER` |
| `status` | After `trim` and uppercasing, equals `PAID` or `CANCELLED` | `INVALID_STATUS` |
| `amountVnd` | Non-negative integer in VND | `INVALID_AMOUNT` |
| `eventTime` | ISO-8601 string with explicit offset | `INVALID_TIMESTAMP` |

Successful outputs must preserve `eventId` and lookup keys for lineage; rejected results need a **machine-readable error code**, offending field, and `sourceRef`. Never expose `Exception.getMessage()` as a long-term API: messages vary across libraries/JDK versions, may leak sensitive values, or grow overly long. Technical details belong in protected logs, while error codes stay contract-controlled.

### Distinguishing Decision Branches

| Decision | Meaning | Impact on Reconciliation |
| --- | --- | --- |
| `ACCEPTED` | Valid, unique record ready for business stages | Counts as one logical event |
| `DUPLICATE` | Redelivery of an already accepted logical record | Not counted again |
| `REJECTED` | Delivery failing data checks or conflicting | Carries reason code; stored for investigation or source fix |
| `EXCLUDED_BY_RULE` | Accepted record outside the target metric | Subset of `ACCEPTED`, **not** `REJECTED` |

If states like `PENDING_REFERENCE`, `WAITING_RETRY`, or `LATE_EVENT` exist, define them as separate reconciliation buckets so no record gets counted in two categories.

## 3. Where Should Error Boundaries Sit?

A practical approach places the **per-record error boundary** tightly around parse/validate/normalize and reference joins whose completeness is guaranteed. At that layer, anticipated data errors become explicitly typed `Rejected` outcomes.

Avoid:

```java
for (String row : rows) {
    try {
        processAndSave(row);
    } catch (Exception ignored) {
        // Unknown which row failed, or whether caused by data or DB.
    }
}
```

This hides both infrastructure failures and code bugs. Even printing the exception to the console while continuing lets a job report success despite missing data.

Separate responsibilities cleanly:

1. **Ingestion layer:** preserve raw payloads, source keys, and read progress; verify chunk integrity.
2. **Record transformation layer:** enforce contracts, returning `Converted` or `Rejected` for anticipated data errors.
3. **Business decision layer:** filter eligible records, deduplicate, join, and manage pending/quarantine states if needed.
4. **Aggregation layer:** accept only validated records, grouping and reducing by defined keys.
5. **Sink and orchestration layer:** manage retries, transactions, checkpoints/offsets, and result publication; never disguise a sink outage as a per-record data error.

### Not All Parse Errors Are Safe to Skip

If an entire file arrives under an unknown new schema version, quarantining **every single row** wipes out almost the whole report. Contracts should define systemic error thresholds—such as a spike in `INVALID_SCHEMA`, unsupported schema versions, or unreadable headers. In those cases, **halt the batch**, alert operators, and reprocess, even though individual records triggered the detection.

Conversely, one isolated invalid `amountVnd` should not necessarily derail other records. That choice reflects business requirements: operational dashboards may allow partial results with warnings, whereas financial ledgers may reject publishing any batch unless 100% passes controls.

## 4. Java 17: Explicit Result Modeling per Record

The example below uses `record` and `sealed interface` (Java 17) to represent conversion success or rejection. `convert` catches only the intentional `DataProblem` type; programming bugs or infrastructure errors from other layers still surface at operational boundaries.

Example rules:

- The `customerId -> segment` table is a finalized in-memory snapshot. Missing keys are per-record reference errors. If fetched from a failing live service, treat outages as infrastructure errors **rather than** rejecting records the same way.
- `eventId` is unique within the source scope. Replayed deliveries must match after normalization; identical IDs with differing values are conflicts.
- `PAID` counts toward revenue; `CANCELLED` is valid but excluded. Amounts are non-negative integer VND; refunds are out of scope in this example.
- Reporting date derives from `eventTime` in `Asia/Ho_Chi_Minh`. Outputs are deterministic for a fixed reference snapshot and ruleset.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class PerRecordConversionDemo {
    record RawEvent(String sourceRef, String eventId, String customerId,
                    String status, String amountVnd, String eventTime) {}

    record NormalizedEvent(String eventId, String customerId,
                           String status, BigDecimal amountVnd,
                           Instant eventTime, LocalDate businessDay,
                           String segment) {}

    record GroupKey(LocalDate day, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0 ? byDay : segment.compareTo(other.segment);
        }
    }

    sealed interface ConversionResult permits Converted, Rejected {}
    record Converted(NormalizedEvent event) implements ConversionResult {}
    record Rejected(String field, String code) implements ConversionResult {}

    record Audit(String sourceRef, String eventId,
                 String decision, String field, String reasonCode) {}

    // Represents only data errors anticipated by the conversion contract.
    static final class DataProblem extends RuntimeException {
        final String field;
        final String code;

        DataProblem(String field, String code) {
            super(code);
            this.field = field;
            this.code = code;
        }
    }

    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(field, "MISSING_FIELD");
        }
        return value.trim();
    }

    static ConversionResult convert(RawEvent raw,
                                    Map<String, String> segments) {
        try {
            String id = required(raw.eventId(), "eventId");
            String customer = required(raw.customerId(), "customerId");
            String status = required(raw.status(), "status")
                    .toUpperCase(Locale.ROOT);
            if (!status.equals("PAID") && !status.equals("CANCELLED")) {
                throw new DataProblem("status", "INVALID_STATUS");
            }

            String rawAmount = required(raw.amountVnd(), "amountVnd");
            if (!rawAmount.matches("[0-9]+")) {
                throw new DataProblem("amountVnd", "INVALID_AMOUNT");
            }
            BigDecimal amount = new BigDecimal(rawAmount);

            String rawTime = required(raw.eventTime(), "eventTime");
            Instant when;
            try {
                when = OffsetDateTime.parse(rawTime).toInstant();
            } catch (DateTimeParseException ex) {
                throw new DataProblem("eventTime", "INVALID_TIMESTAMP");
            }

            // Lookup against a snapshot guaranteed complete per contract.
            String segment = segments.get(customer);
            if (segment == null) {
                throw new DataProblem("customerId", "UNKNOWN_CUSTOMER");
            }

            LocalDate day = when.atZone(REPORT_ZONE).toLocalDate();
            return new Converted(new NormalizedEvent(
                    id, customer, status, amount, when, day, segment));
        } catch (DataProblem ex) {
            return new Rejected(ex.field, ex.code);
        }
    }

    public static void main(String[] args) {
        Map<String, String> segments = Map.of(
            "C1", "VIP", "C2", "NEW"
        );
        List<RawEvent> received = List.of(
            new RawEvent("orders@v1#1", "E1", "C1", "PAID", "100000",
                         "2026-11-28T17:05:00Z"),
            new RawEvent("orders@v1#2", "E2", "C2", " paid ", " 45000 ",
                         "2026-11-28T16:50:00Z"),
            new RawEvent("orders@v1#3", "E3", "C1", "CANCELLED", "70000",
                         "2026-11-28T17:06:00Z"),
            new RawEvent("orders@v1#4", "E4", "C1", "PAID", "-900",
                         "2026-11-28T17:07:00Z"),
            new RawEvent("orders@v1#5", "E5", "C3", "PAID", "30000",
                         "2026-11-28T17:10:00Z"),
            new RawEvent("orders@v1#6", "E6", "C1", "PAID", "25000",
                         "2026-11-29T00:15:00"),
            new RawEvent("orders@v1#7", "E2", "C2", "PAID", "45000",
                         "2026-11-28T23:50:00+07:00"),
            new RawEvent("orders@v1#8", "E2", "C2", "PAID", "49000",
                         "2026-11-28T16:50:00Z"),
            new RawEvent("orders@v1#9", "E7", "C2", "PAID", "55000",
                         "2026-11-28T17:20:00Z"),
            new RawEvent("orders@v1#10", "E8", "C1", "PAID", "5000",
                         "2026-11-28T17:25:00Z")
        );

        Map<String, NormalizedEvent> acceptedById = new LinkedHashMap<>();
        List<Audit> audit = new ArrayList<>();
        for (RawEvent raw : received) {
            ConversionResult result = convert(raw, segments);
            if (result instanceof Rejected rejection) {
                audit.add(new Audit(raw.sourceRef(), raw.eventId(),
                        "REJECTED", rejection.field(), rejection.code()));
                continue;
            }

            NormalizedEvent event = ((Converted) result).event();
            NormalizedEvent old = acceptedById.putIfAbsent(
                    event.eventId(), event);
            if (old == null) {
                audit.add(new Audit(raw.sourceRef(), event.eventId(),
                        "ACCEPTED", "-", "VALID_UNIQUE"));
            } else if (old.equals(event)) {
                audit.add(new Audit(raw.sourceRef(), event.eventId(),
                        "DUPLICATE", "eventId", "SAME_NORMALIZED_EVENT"));
            } else {
                audit.add(new Audit(raw.sourceRef(), event.eventId(),
                        "REJECTED", "eventId", "CONFLICTING_EVENT_ID"));
            }
        }

        // Only valid, unique, PAID events contribute to totals.
        Map<GroupKey, BigDecimal> revenueByGroup =
            acceptedById.values().stream()
                .filter(e -> e.status().equals("PAID"))
                .collect(Collectors.groupingBy(
                    e -> new GroupKey(e.businessDay(), e.segment()),
                    TreeMap::new,
                    Collectors.reducing(
                        BigDecimal.ZERO, NormalizedEvent::amountVnd,
                        BigDecimal::add
                    )
                ));

        long accepted = audit.stream()
            .filter(a -> a.decision().equals("ACCEPTED")).count();
        long duplicates = audit.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = audit.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();
        long excluded = acceptedById.values().stream()
            .filter(e -> !e.status().equals("PAID")).count();
        long included = acceptedById.size() - excluded;

        BigDecimal expected = acceptedById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .map(NormalizedEvent::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal actual = revenueByGroup.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Verify against the same snapshot and delivery set.
        if (audit.size() != received.size()
                || accepted != acceptedById.size()
                || received.size() != accepted + duplicates + rejected
                || accepted != included + excluded
                || actual.compareTo(expected) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueByGroup.forEach((key, total) ->
            System.out.printf("%s | %s | %s VND%n",
                key.day(), key.segment(), total.toPlainString()));
        System.out.printf("received=%d accepted=%d duplicate=%d "
                + "rejected=%d included=%d excluded=%d total=%s VND%n",
            received.size(), accepted, duplicates, rejected,
            included, excluded, actual.toPlainString());
        audit.stream().filter(a -> a.decision().equals("REJECTED"))
            .forEach(a -> System.out.printf("%s | %s | %s%n",
                a.sourceRef(), a.field(), a.reasonCode()));
    }
}
```

Expected output:

```text
2026-11-28 | NEW | 45000 VND
2026-11-29 | NEW | 55000 VND
2026-11-29 | VIP | 105000 VND
received=10 accepted=5 duplicate=1 rejected=4 included=4 excluded=1 total=205000 VND
orders@v1#4 | amountVnd | INVALID_AMOUNT
orders@v1#5 | customerId | UNKNOWN_CUSTOMER
orders@v1#6 | eventTime | INVALID_TIMESTAMP
orders@v1#8 | eventId | CONFLICTING_EVENT_ID
```

**Explanation of figures:** Across 10 deliveries, there are 5 unique valid events (`E1`, `E2`, `E3`, `E7`, `E8`), 1 duplicate delivery of `E2`, and 4 rejected deliveries. Valid `E3` carries status `CANCELLED`, leaving 4 events contributing to revenue. Vietnam business-day boundaries assign `E2` to Nov 28 and `E1`, `E7`, `E8` to Nov 29, totaling `45000 + 55000 + 100000 + 5000 = 205000` VND.

In this example, `convert` makes no database calls; `segments` is a stable in-memory snapshot. If replaced with an API lookup, distinguish **customer genuinely does not exist** from **API outage**. Storing `audit` in RAM keeps the lesson concise; production systems need durable raw/audit storage, appropriate access control, and coordinated output writes with read progress to avoid corruption on crash.

## 5. Common Mistakes When Using the Stream API

The Java Stream API supports `map`, `filter`, `flatMap`, and `collect`, yet **a conversion error in one element aborts the terminal operation** unless explicitly handled.

```java
List<String> amounts = List.of("100", "bad", "200");

// Sum fails at "bad"; returns no partial or complete total.
int total = amounts.stream()
    .mapToInt(Integer::parseInt)
    .sum();
```

Never patch this with `catch (Exception ignored)` returning `0` inside `map`: invalid amounts quietly become 0 VND transactions with zero error trail. With classified result objects, separate both streams cleanly:

```java
record ParsedAmount(Integer value, String error) {}

List<ParsedAmount> classified = amounts.stream()
    .map(text -> {
        try {
            return new ParsedAmount(Integer.parseInt(text), null);
        } catch (NumberFormatException ex) {
            return new ParsedAmount(null, "INVALID_INTEGER");
        }
    })
    .toList();

int validSum = classified.stream()
    .filter(r -> r.error() == null)
    .mapToInt(ParsedAmount::value)
    .sum(); // 300

long invalidCount = classified.stream()
    .filter(r -> r.error() != null)
    .count(); // 1
```

This is a short illustration of **success/failure result tagging**. When full metadata is required, use result types like `Converted`/`Rejected` carrying `sourceRef` and reason codes. For real monetary values, use `BigDecimal` governed by unit, precision, and rounding contracts.

### Why Avoid Side Effects Inside `map` or `peek`?

Patterns like `stream().map(... write DB ...)` mix transformation with external mutations; if a terminal operation throws mid-stream, partial rows may already be committed. Under parallel streams, execution order and duplicate invocation risks become hard to reason about. `peek` is primarily for debugging/observation; never rely on it to guarantee audit persistence.

A more verifiable design **transforms data into immutable results**, branches successes from errors, checks invariants, and hands outputs to a sink layer with proper transactions/idempotency. For massive batches, process bounded chunks with checkpoints rather than collecting every record into one `List`.

## 6. When to Retry, When to Quarantine, and When to Stop

| Situation | Sensible Default Decision | Condition That Changes the Decision |
| --- | --- | --- |
| Unparseable amount under known schema | Quarantine per record | If entire schema drifted or error rate exceeds threshold, halt batch |
| Timestamp missing required zone/offset | Quarantine `INVALID_TIMESTAMP` | If source has a trusted documented zone policy, apply published rule |
| Customer ID missing from complete snapshot | Quarantine or mark `PENDING_REFERENCE` | If late dimensions are allowed to backfill later |
| HTTP 503 from lookup service | Retry with backoff, jitter, timeout, and budget | If retry budget exhausted: pause or send to retry queue; never mark `UNKNOWN_CUSTOMER` |
| Sink write failure | Retry at sink layer or hold checkpoint | If sink supports transactions/idempotency, recover and replay safely |
| Same `eventId`, differing payload | Quarantine conflict and alert | Per business policy, may also quarantine the originally accepted key |
| Common file schema unparseable | Halt batch, flag config/schema | After updating schema, reprocess from raw |

**Infinite retries are not a complete recovery strategy.** Enforce max attempts or time budgets, backoff (often with jitter), timeouts, circuit-breaking/pausing, bounded retry queues, and operator alerts. Retrying a deterministic data defect such as `"-900"` will never make it valid.

### Poison Messages and Dead-Letter Queues

In streaming, an event that repeatedly crashes a consumer forces the partition to re-read the same offset indefinitely: a *poison message*. Route the record to a quarantine stream / dead-letter queue (**DLQ**) with reason, raw reference, schema version, key, and attempt count, then advance **when policy allows**. Committing the source offset before the DLQ write succeeds loses error lineage. Coordinate source progress with quarantine persistence according to system capabilities.

Never treat a DLQ as an unmonitored trash bin. Assign an owner, retention policy, error-rate dashboards, remediation workflows, and idempotent replay tooling. Widespread infrastructure outages should pause consumers rather than dumping millions of valid events into a DLQ.

## 7. Preserving Inputs and Proving Results

After branching, verify that *every delivery receives a decision* and *every total contribution is valid*. For the example model:

```text
received = acceptedUnique + duplicateDelivery + rejected
acceptedUnique = includedByRule + excludedByRule
sum(groupTotals) = sum(amountVnd of eligible logical events)
count(auditDecisions) = received
```

These identities hold only when branches are **mutually exclusive** and measured at the **same input boundary**. If records sit in `PENDING` or `RETRYING`, add those buckets to the balance equation rather than padding `rejected` to force numbers to match.

Aggregation also requires checking invariants:

- **No lost identity:** accepted records carry event/business keys and traceable sources.
- **Correct units and types:** money in integer VND using `BigDecimal`, never defaulting to `double`.
- **No join duplication:** reference snapshots yield at most one match per expected many-to-one key.
- **Correct date and window:** convert `eventTime` to `Asia/Ho_Chi_Minh` before computing `businessDay` per contract.
- **Delivery deduplication:** one valid logical event contributes the exact contracted number of times regardless of redeliveries.
- **Write idempotency:** rerunning the same input and `ruleVersion` produces no duplicate revenue rows for the same result key.

Useful monitoring table:

| Metric | Meaning | Alertable Anomaly |
| --- | --- | --- |
| `received_count` | Input deliveries in fixed scope | Diverges from expected source event count |
| `accepted_unique_count` | Unique valid records | Drops unexpectedly relative to source |
| `rejected_count{reason}` | Rejected deliveries by reason code | Sudden spike in `INVALID_TIMESTAMP` |
| `duplicate_count` | Duplicate deliveries | Unexpected surge in retries or replays |
| `excluded_count{rule}` | Valid records excluded from metric | Exclusion ratio shifts unexpectedly |
| `source_to_sink_lag` | Latency from source to result | Climbs during backlogs |
| `retry_count`, `dlq_count` | Recovery health and error backlog | DLQ or retry queue grows unboundedly |

Row counts and total revenue **never replace business-quality verification**. A pipeline can balance counts cleanly while using the wrong time zone or wrong join key. Combine known-answer tests, error-rate alerts, and independent source reconciliations.

## 8. Batch, Streaming, and Distributed Processing: How Per-Record Errors Propagate

### Batch: Whole-Batch Publication Decisions

In a bounded batch, build `accepted`, `excluded`, and `rejected` sets and reconcile before publishing. If contracts allow incomplete output, publish alongside error counts and a `PARTIAL` status. If strict completeness is required, **even one invalid record can block publication**, while the pipeline still classifies and stores every failure reason.

For millions of rows, do not hold everything in memory as in the demo. Read in chunks, stage outputs and errors, aggregate incrementally, and **commit a bounded snapshot** once all invariants pass. Reruns over the same snapshot must overwrite or key writes to avoid duplicates.

### Streaming: Per-Event Errors, Keyed State, and Windows

Continuous streams have no universal end point. Track errors by partition/offset or checkpoint, while `eventTime` aggregations may use tumbling windows such as `[10:00, 10:05)`. Late-arriving events still belong to windows based on **occurrence time**, never processing time.

Essential mechanisms:

1. **State and checkpoints:** per-key/window totals, seen IDs, and offsets must persist together for crash recovery.
2. **Watermarks and allowed lateness:** define when a window is sufficiently complete and whether post-publication updates are permitted.
3. **Separate data errors from infra errors:** malformed records may route to a DLQ, whereas sink outages pause consumption or trigger bounded retries.
4. **Backpressure:** if sources outrun processing, bound buffers, throttle reads, or scale capacity; never silently drop critical events.
5. **Idempotency:** if a worker crashes after writing to the sink but before committing offsets, redelivered events must not cause double effects.

**Watermarks never guarantee zero older events remain.** For example, a payment from 10:03 arrives at 10:12 after the 10:00–10:05 window was already emitted. If policy allows late updates, update state, upsert/replace the output keyed by `windowKey`, and record output versioning.

### Distributed Execution: Never Turn One Failure into Multiple Contributions

Across multiple workers, records cross shuffles and joins. When a failed task retries, never include outputs from **both the failed attempt and the succeeding attempt**. Coordinate `runId`, task attempt IDs, partition/offsets, checkpoints, and engine commit protocols. For `groupBy`, route same-key events consistently or merge partial sums safely; for `join`, verify cardinality so totals never multiply.

If bad records concentrate on one source or hot key, one worker can lag behind the rest. Break down error metrics **by partition, source, `schemaVersion`, and reason code** to isolate root causes while watching state size, retry lag, and DLQ throughput. Adding workers helps only when bottlenecks and partitioning permit scaling.

## 9. Minimal Test Suite for Per-Record Error Handling

| Input / Scenario | Expected Result |
| --- | --- |
| `status=" paid "` and offset timestamp | Normalized to `PAID`, parsed to `Instant` |
| `amountVnd="-900"`, `"12.5"`, or blank | `INVALID_AMOUNT` or `MISSING_FIELD`; never replaced with `0` |
| `eventTime="2026-11-29T00:15:00"` missing offset | `INVALID_TIMESTAMP` with `sourceRef` |
| `customerId` not found in complete snapshot | `UNKNOWN_CUSTOMER` per contract |
| Reference API returns HTTP 503 | Infrastructure error, bounded retry; never faked as `UNKNOWN_CUSTOMER` |
| Two deliveries with same `eventId`, identical after normalization | One accepted, one duplicate; counted once |
| Same `eventId`, different normalized payload | Conflicting record quarantined/alerted per policy |
| Valid `CANCELLED` record | Accepted and excluded, not rejected |
| Bad records interspersed among good records | Valid records still convert; error metrics reconcile |
| All records fail schema after new deploy | Systemic spike detected; publication halted past threshold |
| Sink retry and worker restart | Final output not duplicated; offsets/checkpoints consistent |
| Events on window boundary or late | Grouped by event time; updated or quarantined cleanly per lateness policy |

Tests must assert **classification outcomes and numeric invariants**, not merely that an exception was caught. With Java Streams, never depend on parallel processing order unless explicitly defined; rules like "keep first seen" require ordered sources and deterministic tie-breakers.

## 10. Practice Exercises

**Exercise 1 — Designing conversion outcomes.** Inputs have `orderId`, `amountVnd`, `eventTime`, and `status`. Propose success and failure result types containing the fields needed to trace back to the source. When should raw payloads be retained instead of just exception messages?

**Exercise 2 — Classifying errors.** A pipeline joins customers via an API. One record has `customerId=C99` and the API returns HTTP 503; another has `customerId=C98` and the API confirms the customer does not exist. Should both be handled identically? If retries exhaust, what must be stored to avoid losing progress?

**Exercise 3 — Reconciling records.** A batch receives 1,000 deliveries: 850 valid unique records, 25 duplicates, 75 conversion errors, 30 missing references, and 20 ID conflicts. Out of the 850 valid records, 100 are `CANCELLED`. Calculate `rejected`, `included`, `excluded`, and write the two count balance equations across the defined buckets.

**Exercise 4 — Error handling and checkpoints.** A consumer processes a transaction, writes total revenue, and crashes before committing its offset. On restart, the record arrives again. Explain why wrapping `map` in `try/catch` does not solve this and how idempotency keys, state, and source progress work together.

**Reference hints:** Exercise 2: HTTP 503 is transient whereas a missing customer in an authoritative source is a data error or pending state; Exercise 3: `rejected=75+30+20=125`, `included=850-100=750`, `excluded=100`, giving `1000=850+25+125` and `850=750+100`; Exercise 4: requires controlling sink write effects and replays, not just parsing exceptions.

### Key Takeaway

- **Per-record data errors** need reason codes, source identifiers, and a reprocessable quarantine path; **valid records excluded by business rules** must be counted separately.
- **Infrastructure errors, code bugs, and systemic config failures** must be handled at task/job boundaries with bounded retries, pausing, backpressure, and alerts; never convert everything into `REJECTED`.
- With Java Collections and the Stream API, **explicit success/failure result types** enable cleaner branching and verification than swallowing `catch(Exception)` or returning dummy values.
- Error control must uphold invariants over **deliveries, uniqueness, included records, and totals after filter/join/group/aggregate**; every decision must leave a trail.
- Across batch, streaming, and distributed pipelines, account for **pre-publish completeness, state, time windows, watermarks, checkpoints, retries, DLQs, idempotency, and replayability**. Simply avoiding thrown exceptions does not prove pipeline output is right.
