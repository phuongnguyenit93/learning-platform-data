# Distinguishing Record Exclusion from Error Recording

When processing data, not every record **absent from the final result** is invalid data. An order with status `CANCELLED` may be completely valid yet simply not belong to a "paid revenue" report. Conversely, a `PAID` order with amount `"-500"` violates the data contract and must be recorded as an **error**. If a pipeline merely uses `filter(...)` to drop both, the result looks plausible, yet there is no way to explain why records disappeared.

This lesson belongs to the **Filtering and Routing** chapter of the **DATA_PROCESSING** module. In normalization, filtering, transformation, grouping, join, and aggregation pipelines using Java Collections and the Stream API, designers must understand how **rule-based exclusion** (*exclusion*) differs from **contract-violation rejection** (*rejection*). This mindset carries directly into batch, streaming, and distributed processing when managing state, time windows, backpressure, errors, and proving correctness.

## 1. "Not Counted" Can Have Many Reasons

A record can fail to contribute to a final metric for very different reasons:

| Situation | Example | Meaning | Suggested Path |
| --- | --- | --- | --- |
| **Excluded by business rule** (`EXCLUDED_BY_RULE`) | `CANCELLED` order does not belong to `PAID` revenue | Data is **valid**; not used by current calculation | Count by rule; may still store for other analyses |
| **Rejected invalid data** (`REJECTED`) | `amountVnd = "-500"` under a non-negative contract | Data violates schema/input business constraints | Quarantine, retain source and error code to repair or replay |
| **Redelivered processed event** (`DUPLICATE`) | Same `eventId` and business payload sent a second time | Another **delivery** of the same logical event | Record duplicate delivery; do not add again |
| **Awaiting unmet prerequisite** (`PENDING`) | Valid order, but reference table syncs later | Insufficient basis to accept or permanently reject yet | Hold in bounded pending queue/state with reprocessing policy |
| **Retryable technical error** (`RETRYING`) | Customer lookup hits HTTP 503 | Does not prove the record is invalid | Bounded retry, backoff, status observability |
| **No output due to system failure** | Sink write fails or job crashes | Results uncommitted/incomplete | Halt or recover job and progress per contract |

**Excluding by filter** is a decision about *intended use*. **Recording an error** is a decision about *data quality and validity*. Filters can vary per query; whether a record is valid must rest on the published data contract.

For example, with the exact same `CANCELLED` record:

- For a paid revenue report, it is **valid yet excluded**.
- For a cancellation-rate report, it is **essential input**.
- If status is `"CANCELD"` while the contract supports only `PAID`, `CANCELLED`, `CREATED`, the record is **rejected for invalid enum** until a verified correction rule exists.

**Do not use the word "drop" as the sole decision label.** "Drop" only states that the record did not reach a particular output, without saying whether it was excluded per rule, invalid data, duplicate, or lost by the system.

## 2. Filtering and Routing Address Two Independent Questions

Before writing any `Predicate`, separate:

1. **Validation:** does the record meet the requirements for the system to understand and process it reliably?
2. **Eligibility:** does a validated record fall within the scope of a specific calculation or destination?

For a revenue report, the logic can be described as:

```text
validate(record)
  -> INVALID: REJECTED + reasonCode
  -> VALID:
       deduplicate(eventId)
         -> DUPLICATE
         -> UNIQUE:
              isPaid(record)
                -> true:  INCLUDED -> group/aggregate
                -> false: EXCLUDED_BY_RULE -> audit/metric
```

A system can have multiple business outputs: `CANCELLED` orders go to a "cancelled orders" table; `PAID` orders go to a "revenue" table. Proper **routing** can preserve both groups for two consumers rather than erasing records everywhere.

```mermaid
flowchart LR
    A["Source record + sourceRef"] --> B["Check schema and values"]
    B -->|"Invalid"| R["REJECTED: quarantine + error code"]
    B -->|"Valid"| C["Check duplicate identifier"]
    C -->|"Already processed"| D["DUPLICATE: record duplicate delivery"]
    C -->|"New"| E["Classify by business rule"]
    E -->|"Counted"| F["INCLUDED: join / group / sum"]
    E -->|"Outside metric"| G["EXCLUDED_BY_RULE: still valid"]
    F --> H["Reconcile and publish results"]
    R -.-> I["Audit / operational metrics"]
    D -.-> I
    G -.-> I
    H -.-> I
```

This path is **one illustrative contract**, not a mandatory sequence for every system. For instance, a pipeline might detect duplicates at ingestion or check eligibility before a join to cut cost. Regardless of order optimization, preserve committed conditions and keep final decisions explainable.

## 3. Designing Contracts for Excluded and Error Records

Consider an order event with:

```text
sourceRef, eventId, customerId, status, amountVnd, eventTime
```

Illustrative contract:

| Condition | When Valid | When Invalid |
| --- | --- | --- |
| `eventId` | Non-blank, stable across retries, unique within a source | `MISSING_EVENT_ID` or `CONFLICTING_EVENT_ID` |
| `customerId` | Non-blank and present in **complete reference snapshot** | `MISSING_CUSTOMER_ID` or `UNKNOWN_CUSTOMER` |
| `status` | After `trim` and uppercasing, is `PAID`, `CANCELLED`, `CREATED` | `INVALID_STATUS` |
| `amountVnd` | Non-negative integer string, unit VND | `INVALID_AMOUNT` |
| `eventTime` | ISO-8601 with offset, resolvable to an `Instant` | `INVALID_TIMESTAMP` |
| `sourceRef` | Identifies file version + line or topic/partition/offset | Ingestion-layer error; halt or handle per source policy |

Once a record **has passed validation**:

| Canonical `status` | Belongs to Paid Revenue? | Right Decision |
| --- | --- | --- |
| `PAID` | Yes | `INCLUDED` |
| `CANCELLED` | No | `EXCLUDED_BY_RULE: STATUS_CANCELLED` |
| `CREATED` | No | `EXCLUDED_BY_RULE: STATUS_CREATED` |
| `REFUNDED` | Undefined in example | `REJECTED: INVALID_STATUS` under current contract version; do not assume "negative revenue" |

A `CREATED` record **differs from the pipeline's technical `PENDING` state**. `CREATED` describes a valid order status, whereas `PENDING` in a data flow may describe waiting for reference data or reprocessing. Name metrics with context to avoid confusion.

### 3.1. Definite Errors vs. Insufficient Evidence

If a customer snapshot is guaranteed complete, `customerId=C99` absent from the snapshot can be `UNKNOWN_CUSTOMER` and quarantined. Yet if customer data syncs with lag, absence may simply mean **not arrived yet**. The contract must pick:

- **Quarantine immediately:** when the reference catalog must be complete at processing time.
- **Bounded wait:** when joins may wait for the reference table; specify TTL, retries, and transitions from `PENDING_REFERENCE` to `REJECTED`.
- **Assign an "Unknown" group:** only when business accepts analysis missing that dimension; reports must disclose this definition publicly.

Do not turn a network error during lookup into `UNKNOWN_CUSTOMER`. HTTP 503 says the service did not answer reliably, not that the customer does not exist.

### 3.2. Raw Data Needs a Trace Path

Each decision should carry `sourceRef`, event identifier, `ruleVersion`, `decision`, `reasonCode`, and an appropriate timestamp or `runId`. For `REJECTED`, raw payloads can live in quarantine referenced from audit. For `EXCLUDED`, normalized records can be retained for other consumers. Access controls and retention periods must suit sensitive data.

## 4. Reconciling Counts: Define Denominator and Branches

For a finite batch, if **each delivery** receives exactly one decision among `ACCEPTED_UNIQUE`, `DUPLICATE_DELIVERY`, or `REJECTED`, we have:

```text
received = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule
```

These are **two reconciliation equations at two distinct layers**. `acceptedUnique` is the count of valid logical events; `received` is the count of deliveries/arrivals. `EXCLUDED_BY_RULE` is a subset of accepted, so **do not add `excluded` a second time to the first equation**.

Example:

```text
received = 11
acceptedUnique = 6
duplicateDeliveries = 1
rejected = 4
includedByRule = 4
excludedByRule = 2

11 = 6 + 1 + 4
 6 = 4 + 2
```

When a system holds records waiting for reference data or retries, the formula must adapt to the decision model:

```text
received = acceptedUnique + duplicateDeliveries + rejected + pending
```

Yet this holds only if `pending` is a **terminal bucket at measurement time** and is not simultaneously counted in `accepted` or `rejected`. When states evolve over time, measure groups at **the same checkpoint/offset and state snapshot**; never compare the latest `received` against `rejected` from an older snapshot.

### Value Conservation Across Filtering and Aggregation

Suppose each valid, unique `PAID` event is counted **exactly once** under a group key `(businessDay, segment)`:

```text
sum(revenue of all groups)
    = sum(amountVnd of all included logical events)

sum(paidEventCount of all groups)
    = includedByRule
```

Conditional invariants: with **overlapping sliding windows**, one event can contribute to multiple windows per contract; in that case do not compare the sum across windows against the unique sum without accounting for multiplicity. If refunds, fees, or currency conversions exist, state the formulas and rounding rules explicitly.

## 5. Java 17: Separating Errors, Duplicates, and Rule Exclusions

The following example processes a set of **11 deliveries** from a finalized source. Steps include: normalization, validation, customer reference lookup, deduplication, filtering `PAID` orders with the Java Stream API, building group keys, and aggregating. Each delivery receives an audit decision; valid but excluded records are counted separately.

Example assumptions:

- `eventId` is unique within this lesson's source and not reused for new events. With multiple sources/tenants, use a composite key scoped to the real boundary.
- `customerId -> segment` is a complete snapshot, with one segment per customer.
- Same `eventId` and same **normalized content** is a replay. If different, the conflicting delivery is quarantined while retaining the first accepted record under the illustrative contract.
- `PAID` contributes to revenue; `CANCELLED` and `CREATED` are valid yet excluded. Refunds or revisions of the same order are not handled here.
- Reporting date is derived from `eventTime` in `Asia/Ho_Chi_Minh`. Money uses `BigDecimal` in whole non-negative VND.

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

public class FilteringVsRejectionDemo {
    record RawEvent(
        String sourceRef, String eventId, String customerId,
        String status, String amountVnd, String eventTime
    ) {}

    record Event(
        String eventId, String customerId, String status,
        BigDecimal amountVnd, Instant eventTime,
        LocalDate businessDay, String segment
    ) {}

    record GroupKey(LocalDate day, String segment)
        implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0 ? byDay : segment.compareTo(other.segment);
        }
    }

    record Summary(BigDecimal revenueVnd, long paidEventCount) {
        static Summary combine(Summary a, Summary b) {
            return new Summary(
                a.revenueVnd().add(b.revenueVnd()),
                a.paidEventCount() + b.paidEventCount()
            );
        }
    }

    record Decision(
        String sourceRef, String eventId, String kind, String reasonCode
    ) {}

    static final class InvalidData extends RuntimeException {
        final String reasonCode;

        InvalidData(String reasonCode) {
            super(reasonCode);
            this.reasonCode = reasonCode;
        }
    }

    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String text, String reasonCode) {
        if (text == null || text.isBlank()) {
            throw new InvalidData(reasonCode);
        }
        return text.trim();
    }

    static Event normalize(
        RawEvent raw, Map<String, String> segmentByCustomer
    ) {
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(
            raw.customerId(), "MISSING_CUSTOMER_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!List.of("PAID", "CANCELLED", "CREATED").contains(status)) {
            throw new InvalidData("INVALID_STATUS");
        }

        String moneyText = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!moneyText.matches("[0-9]+")) {
            throw new InvalidData("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(moneyText);

        String timeText = required(raw.eventTime(), "MISSING_TIMESTAMP");
        Instant instant;
        try {
            instant = OffsetDateTime.parse(timeText).toInstant();
        } catch (DateTimeParseException ex) {
            throw new InvalidData("INVALID_TIMESTAMP");
        }

        String segment = segmentByCustomer.get(customer);
        if (segment == null) {
            throw new InvalidData("UNKNOWN_CUSTOMER");
        }

        LocalDate day = instant.atZone(REPORT_ZONE).toLocalDate();
        return new Event(id, customer, status, amount,
                         instant, day, segment);
    }

    public static void main(String[] args) {
        Map<String, String> segmentByCustomer = Map.of(
            "C1", "VIP", "C2", "NEW"
        );
        List<RawEvent> received = List.of(
            new RawEvent("orders@v1#1", "E1", "C1", " paid ",
                         "100000", "2026-11-28T17:05:00Z"),
            new RawEvent("orders@v1#2", "E2", "C2", "CANCELLED",
                         "20000", "2026-11-28T15:00:00Z"),
            new RawEvent("orders@v1#3", "E3", "C1", "PAID",
                         "-500", "2026-11-29T08:00:00+07:00"),
            new RawEvent("orders@v1#4", "E4", "C1", "PAID",
                         "80000", "2026-11-29T00:10:00"),
            new RawEvent("orders@v1#5", "E5", "C9", "PAID",
                         "12000", "2026-11-29T00:12:00+07:00"),
            new RawEvent("orders@v1#6", "E6", "C2", "PAID",
                         "75000", "2026-11-28T23:30:00+07:00"),
            new RawEvent("orders@v1#7", "E1", "C1", "PAID",
                         "100000", "2026-11-29T00:05:00+07:00"),
            new RawEvent("orders@v1#8", "E1", "C1", "PAID",
                         "105000", "2026-11-28T17:05:00Z"),
            new RawEvent("orders@v1#9", "E7", "C1", "CREATED",
                         "40000", "2026-11-29T08:00:00+07:00"),
            new RawEvent("orders@v1#10", "E8", "C2", "PAID",
                         "25000", "2026-11-29T09:00:00+07:00"),
            new RawEvent("orders@v1#11", "E9", "C1", "PAID",
                         "15000", "2026-11-29T09:15:00+07:00")
        );

        Map<String, Event> acceptedById = new LinkedHashMap<>();
        List<Decision> audit = new ArrayList<>();

        // Record one decision per delivery.
        for (RawEvent raw : received) {
            Event event;
            try {
                event = normalize(raw, segmentByCustomer);
            } catch (InvalidData ex) {
                audit.add(new Decision(
                    raw.sourceRef(), raw.eventId(),
                    "REJECTED", ex.reasonCode));
                continue;
            }

            Event previous = acceptedById.putIfAbsent(
                event.eventId(), event);
            if (previous == null) {
                audit.add(new Decision(
                    raw.sourceRef(), event.eventId(),
                    "ACCEPTED", "VALID_UNIQUE"));
            } else if (previous.equals(event)) {
                audit.add(new Decision(
                    raw.sourceRef(), event.eventId(),
                    "DUPLICATE", "SAME_NORMALIZED_EVENT"));
            } else {
                audit.add(new Decision(
                    raw.sourceRef(), event.eventId(),
                    "REJECTED", "CONFLICTING_EVENT_ID"));
            }
        }

        // Eligibility: not an error. All three statuses are valid.
        Map<Boolean, List<Event>> partitions = acceptedById.values()
            .stream()
            .collect(Collectors.partitioningBy(
                event -> event.status().equals("PAID")));
        List<Event> included = partitions.get(true);
        List<Event> excluded = partitions.get(false);

        // Group only business-eligible events.
        Map<GroupKey, Summary> revenueByGroup = included.stream()
            .collect(Collectors.groupingBy(
                event -> new GroupKey(
                    event.businessDay(), event.segment()),
                TreeMap::new,
                Collectors.reducing(
                    new Summary(BigDecimal.ZERO, 0),
                    event -> new Summary(event.amountVnd(), 1),
                    Summary::combine
                )
            ));

        long acceptedCount = audit.stream()
            .filter(d -> d.kind().equals("ACCEPTED")).count();
        long duplicateCount = audit.stream()
            .filter(d -> d.kind().equals("DUPLICATE")).count();
        long rejectedCount = audit.stream()
            .filter(d -> d.kind().equals("REJECTED")).count();

        BigDecimal expectedRevenue = included.stream()
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal actualRevenue = revenueByGroup.values().stream()
            .map(Summary::revenueVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        long groupedCount = revenueByGroup.values().stream()
            .mapToLong(Summary::paidEventCount).sum();

        if (audit.size() != received.size()
                || acceptedCount != acceptedById.size()
                || received.size()
                    != acceptedCount + duplicateCount + rejectedCount
                || acceptedCount != included.size() + excluded.size()
                || groupedCount != included.size()
                || actualRevenue.compareTo(expectedRevenue) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueByGroup.forEach((group, summary) ->
            System.out.printf(
                "%s | %s | count=%d | revenue=%s VND%n",
                group.day(), group.segment(),
                summary.paidEventCount(),
                summary.revenueVnd().toPlainString()
            )
        );
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
                + "included=%d excluded=%d revenue=%s VND%n",
            received.size(), acceptedCount, duplicateCount,
            rejectedCount, included.size(), excluded.size(),
            actualRevenue.toPlainString()
        );
        audit.stream()
            .filter(d -> d.kind().equals("REJECTED"))
            .forEach(d -> System.out.printf(
                "%s | %s | %s%n",
                d.sourceRef(), d.kind(), d.reasonCode()
            ));
    }
}
```

Expected output, with group keys sorted by `TreeMap`:

```text
2026-11-28 | NEW | count=1 | revenue=75000 VND
2026-11-29 | NEW | count=1 | revenue=25000 VND
2026-11-29 | VIP | count=2 | revenue=115000 VND
received=11 accepted=6 duplicate=1 rejected=4 included=4 excluded=2 revenue=215000 VND
orders@v1#3 | REJECTED | INVALID_AMOUNT
orders@v1#4 | REJECTED | INVALID_TIMESTAMP
orders@v1#5 | REJECTED | UNKNOWN_CUSTOMER
orders@v1#8 | REJECTED | CONFLICTING_EVENT_ID
```

**Explanation of each group:**

- **6 accepted**: `E1`, `E2`, `E6`, `E7`, `E8`, `E9`. All passed schema, data-type, status, and reference-table checks.
- **2 excluded**: `E2` (`CANCELLED`) and `E7` (`CREATED`). These are **valid data** usable in other metrics.
- **4 included**: `E1` 100,000, `E6` 75,000, `E8` 25,000, and `E9` 15,000 VND. Total **215,000 VND**.
- **1 duplicate**: record `E1` on line 7 has a timestamp with a different offset that resolves to the same `Instant`, with identical normalized content, so it is not counted again.
- **4 rejected**: negative amount, timestamp missing offset, customer absent from snapshot, and same `eventId` with conflicting amount. Each rejected delivery has its own `sourceRef` and reason.

Two clean reconciliations: **11 = 6 + 1 + 4** by delivery; **6 = 4 + 2** by unique valid event. Group sum `75000 + 25000 + 115000 = 215000` matches the total amount of `included`.

**Example limitations:** lists and audit exist only in RAM; the program lacks durable quarantine writes, transactions, schema registry, source offsets/checkpoints, dedup TTL, or recovery mechanisms. `eventId` is assumed unique within a single source and the segment table is assumed complete. A production system must verify those assumptions; otherwise `UNKNOWN_CUSTOMER` or `DUPLICATE` conclusions can be wrong.

## 6. Why Using `filter` Alone Can Mask Invalid Data

In the Java Stream API, `filter(Predicate)` **only retains elements whose predicate is `true`**. It neither records why other elements were dropped nor separates errors from valid data.

```java
List<String> amounts = List.of("100", "bad", "200");

// Loses track of "bad" if simply checking numeric strings and dropping.
List<String> numericOnly = amounts.stream()
    .filter(text -> text.matches("[0-9]+"))
    .toList(); // ["100", "200"]
```

If input is specified to be integers, `"bad"` is invalid data and must be recorded as an error. A simple way:

```java
record ParseResult(String raw, Integer value, String errorCode) {}

List<ParseResult> classified = amounts.stream()
    .map(raw -> {
        try {
            return new ParseResult(raw, Integer.valueOf(raw), null);
        } catch (NumberFormatException ex) {
            return new ParseResult(raw, null, "INVALID_INTEGER");
        }
    })
    .toList();

int validSum = classified.stream()
    .filter(r -> r.errorCode() == null)
    .mapToInt(ParseResult::value)
    .sum(); // 300

long invalidCount = classified.stream()
    .filter(r -> r.errorCode() != null)
    .count(); // 1
```

This example demonstrates **classifying before filtering**. In business data, add `sourceRef`, reason codes, identifiers, and rule versions; for money, use `BigDecimal`. Never catch a broad `Exception` and treat every error as `INVALID_INTEGER`, because programming, configuration, or infrastructure connection failures do not prove the input is invalid.

### Using `filter` for Business Exclusion Remains Completely Valid

Once records are determined to be **valid**, `event.status().equals("PAID")` is a completely legitimate filter for computing revenue. The mistake lies in applying **the same "dropped" label** to both invalid data and valid data outside the metric.

When multiple routes are needed, use `Collectors.partitioningBy` for binary predicates as in the main example, or `groupingBy` by reason code/status for multiple output kinds. For large inputs, route as records are read and write to appropriate sinks instead of collecting everything into one `List`.

## 7. Ordering Validation, Dedup, Filtering, and Joins

Stage order affects both performance and result semantics.

| Order or Decision | Benefit | Risk to Control |
| --- | --- | --- |
| Validate schema before transforms | Avoid building groups or sums from poorly understood data | Checking syntax only while forgetting business rules |
| Dedup by stable ID before aggregation | Prevents summing the same event multiple times | Unclear ID scope; same ID with differing payloads |
| Filter `PAID` before dimension join when join serves only the report | Reduces join cost for other orders | May skip reference-quality checks on excluded records; must document contract |
| Join before filtering when full validation across all records is required | Detects missing references across entire set | Costly lookups; must separate source errors from API errors |
| Group after normalizing timezone and keys | Every event lands in the right day/group | Mixing UTC dates with business dates |
| Aggregate after removing invalid and duplicate records | Preserves defined totals | Cannot reconcile discrepancies without audit |

For **error counts**, order alters the denominator. For instance, if you filter out `CANCELLED` before checking customer references, you will **not know** how many cancelled orders lacked customer IDs. That may be acceptable if the contract only evaluates quality on revenue-eligible records; unacceptable if the business requires quality control across **all** order data.

With one-to-many joins, one event can produce multiple result rows. If the contract allows each event to contribute only once, check join multiplicity before aggregating. Never slap `distinct()` at the end to "fix" a bad join without knowing how it affected amounts or group keys.

## 8. Error Routing Needs Destinations, Owners, and Recovery

Simply building a `List<Rejected>` in RAM is insufficient for real pipelines. Each branch needs an operational contract:

| Route | Content to Write | Next-Step Handling Criteria |
| --- | --- | --- |
| `included` | Normalized record, group key, rule version | Record exactly one business contribution, verifiable aggregates |
| `excluded` | Valid record, `excludedReason`, `sourceRef` | Usable for other metrics; retention per policy |
| `quarantine/rejected` | Raw reference, `eventId`, `reasonCode`, schema/rule version | Fix data or code then replay under control |
| `duplicate` | Logical event key, replay source, count | Do not re-add; alert when retries spike abnormally |
| `retry queue` | Key, attempt count, next retry time, technical error | Backoff, attempt cap, detect prolonged outages |
| `pending` | Awaited reference, deadline/TTL, current state | Resolve at expiry or move to another branch per contract |

A **Dead-letter queue (DLQ)** typically holds messages that cannot be processed normally after retry policies or permanent errors. It needs an owner, retention, monitoring, fix workflow, and replay. If a supporting API goes down, dumping all valid events into a DLQ as if they were data errors misrepresents the problem.

In financial systems, **never arbitrarily discard invalid data forever to declare totals complete**. You may publish provisional numbers alongside completeness and error lists, or halt publication until reconciliation meets business criteria.

## 9. Batch, Streaming, and Distributed Processing: How Does "Excluded" Change?

### Bounded Batch

In batch, you can pin a snapshot/file and reconcile after reading completely. For example, `runId=2026-11-29-A` processes a fixed file: `received`, `accepted`, `duplicate`, `rejected`, `included`, `excluded` must share the exact same snapshot scope.

When a batch is huge, read in chunks, write staging per branch, then commit results by key and version. On task retries, avoid double-counting chunks already committed. A file with a broken schema throughout may require failing **the entire batch**, even if the program can log per-row errors.

### Streaming and Event Windows

In continuous streams, events arrive over time and can arrive late or out of order. A record occurring at **10:03** yet arriving at **10:12** still belongs to window `[10:00, 10:05)` when reporting on `eventTime`. If the window already emitted numbers, policy must clarify:

- **Allow late updates:** retain state within allowed lateness and upsert metrics by window key.
- **Reject as too late:** use a distinct reason code like `LATE_BEYOND_POLICY`, not `INVALID_TIMESTAMP`.
- **Recompute from raw:** run a historical batch to correct results, publishing a new metric version.

**Watermarks** reflect the engine's assumed progress of event time; they do not strictly guarantee no older data remains. An event can be schema-valid yet exceed the lateness policy. Hence "excluded from the window" is not necessarily a data-quality error; late-event policies must be published separately.

### State, Checkpoints, and Replays

In streaming, processed `eventId`s, keyed state, window sums, offsets, and checkpoints must be managed consistently. If a worker writes totals then crashes before committing offsets, events can be redelivered. Counting `DUPLICATE` at the data layer is part of the solution, yet **does not by itself create end-to-end exactly-once guarantees** across source, state, and sink.

A dedup TTL that is too short allows older events to be counted again on replay. Keeping every ID forever grows state unboundedly. Contracts must define replay horizons, TTLs, compensation mechanisms, checkpoints, and idempotent writes.

### Backpressure and Distributed Processing

If arrival rate exceeds processing capacity, backlogs grow; never silently mark unprocessed events as "excluded". Bound queues, throttle reads, buffer durably, scale workers, or apply load shedding **only when the contract permits data loss**.

In distributed systems, branch counts must reconcile by **partition and checkpoint**, avoiding counting outputs from both failed task attempts and committed attempts. Records with the same business key may need routing to the same worker for deduplication or state updates. Joins/groups may require shuffles; all workers must run the exact same schema, `ruleVersion`, and designated reference table.

## 10. Monitoring to Catch Unwanted Record Drops

A low final row count alone cannot tell whether the system is right or wrong. Include metrics and corresponding alert thresholds:

| Metric | Question Answered | Warning Sign to Investigate |
| --- | --- | --- |
| `received_count` | How many deliveries arrived in the measured scope? | Mismatch against expected source/offsets |
| `accepted_unique_count` | How many valid, unique logical events? | Abnormal drop |
| `excluded_count{rule}` | Which valid records fell outside each metric? | Sudden spike in `CANCELLED` share |
| `rejected_count{reason}` | Which data violated the contract? | `INVALID_TIMESTAMP` spikes after an upstream change |
| `duplicate_count` | How many redeliveries of the same event occurred? | Abnormal retries/broker reprocessing |
| `pending_count` and `pending_age` | How long are records waiting? | Waiting on reference data beyond SLA |
| `retry_count` and `dlq_count` | Have transient errors recovered? | DLQ steadily growing, retries not progressing |
| `lag`/watermark/window status | Are current results still incomplete due to lag? | Report marked `FINAL` too early |
| `input_amount` vs `group_total` | Are monetary values conserved across filter/join/aggregate? | Sum discrepancy or duplication after join |

Configure alerts using ratios and proper scopes, such as `rejected_count / received_count` by source and schema version, rather than raw error counts alone. When business rules change (e.g., adding `REFUNDED`), update contracts, tests, and metric versions; never let `excluded` or `rejected` silently change meaning.

## 11. Common Mistakes

| Practice | Consequence | Fix |
| --- | --- | --- |
| `filter` dropping unparseable data | No error counts or raw copies to fix | Parse into valid/error outcomes with reason codes |
| Treating `CANCELLED` as an error | Skews error rates, loses input for cancellation reports | Count `EXCLUDED_BY_RULE` separately |
| Replacing invalid amounts with `0` | Report understates revenue with no error alert | Quarantine per record, preserve raw value |
| Treating HTTP 503 as unknown customer | Masses of valid records get rejected | Retry/halt on technical errors, preserve state |
| Counting duplicates in `accepted` and still summing | Retries inflate revenue | Stable event keys, idempotency, and reconciliation |
| Adding `excluded` to the received equation despite already being in `accepted` | Reconciliation double-counts | Separate delivery equation from valid-event equation |
| Using `COUNT(*)` after one-to-many join as event count | Inflates record counts and totals | Verify cardinality, keys, and dimension versions |
| Using `processingTime` to reject events as "too late" per business rules | Results shift under backlog or replay | Use event time with explicit lateness policies |
| Writing DLQ yet committing offset before write succeeds | Error records can lose their trail | Coordinate quarantine writes and progress commits |
| Testing only that the program throws no exceptions | Can still drop, miss, or duplicate data | Assert invariants and per-branch audit records |

## 12. Practice Exercises

**Exercise 1 — Classification.** For a `PAID` report, classify five cases: `CANCELLED` order; `PAID` order missing `amountVnd`; `CREATED` order; `PAID` event re-sent with the same `eventId`; and customer lookup failing with HTTP 503. Which are `EXCLUDED_BY_RULE`, `REJECTED`, `DUPLICATE`, or `RETRYING`?

**Exercise 2 — Write reconciliation equations.** A batch has 2,000 deliveries: 1,700 unique valid events, 50 duplicate deliveries, 180 schema-invalid records, and 70 records missing customers in a complete snapshot. Among the 1,700 valid events, there are 200 cancelled orders and 100 newly created orders. Compute `rejected`, `included`, `excluded`, and write the two reconciliation equations.

**Exercise 3 — Order of filter and join.** One team proposes filtering only `PAID` before checking customer IDs to save queries; another wants to check all source data. When is each appropriate? How must data-quality metric scope be defined to avoid wrong conclusions?

**Exercise 4 — Late streaming arrival.** A 5-minute windowed revenue report already published `[10:00, 10:05)`. A valid `PAID` event with `eventTime=10:03` arrives at 10:12. Distinguish schema errors from allowed-lateness policy violations and design the handling/quarantine path with reason codes.

**Exercise 5 — Tracing a total mismatch.** A pipeline receives exactly 500 deliveries and branch counts sum up cleanly, yet total revenue is 25% higher than the source. List what to inspect: dedup keys, join cardinality, order-version selection rules, group keys, timezone, currency units, and sink re-writes.

**Self-check hints:** Exercise 1 has two excluded (`CANCELLED`, `CREATED`), one rejected (missing amount), one duplicate, and one technical retry; Exercise 2 has `rejected=250`, `included=1400`, `excluded=300`, so `2000=1700+50+250` and `1700=1400+300`. Exercise 3 depends on whether the contract checks quality only on the eligible set or the whole source. Exercise 4 uses `LATE_BEYOND_POLICY` if exceeding acceptance bounds rather than assigning `INVALID_TIMESTAMP`.

### Key Takeaways

- **Excluding valid records by rule** is a calculation-scope decision; **rejecting error records** is a data-contract violation decision. The two branches must have separate names and counts.
- **Duplicate deliveries**, **pending records**, **transient errors needing retry**, and **invalid data** cannot share a single "drop" label.
- With Java Collections and the Stream API, **validate/classify before filtering** to retain reason codes and `sourceRef`; `partitioningBy` and `groupingBy` help route classified results.
- Reconcile at the right layer: `received = acceptedUnique + duplicate + rejected` and `acceptedUnique = included + excluded`, adding `pending`/other branches when contracted.
- In batch, streaming, and distributed processing, preserve validation boundaries, state, watermarks, checkpoints, backpressure, replays, and idempotent writes so valid records are never lost or double-counted; audits explain decisions, and invariants catch wrong results.
