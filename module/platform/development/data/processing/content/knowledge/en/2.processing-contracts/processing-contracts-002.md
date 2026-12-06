# Defining Inputs, Outputs, and Invariants to Preserve

In a data pipeline, being able to write `filter`, `map`, `groupBy`, or `join` only solves **how to compute**. To make results trustworthy, you must also answer: **what data is allowed in, what shape and meaning must the output have, and which conditions must never be violated after each step?** Together, these rules form a **data processing contract**.

This lesson belongs to the **Processing Contracts** chapter of the **DATA_PROCESSING** module. The examples use Java Collections and the Stream API to illustrate normalization, filtering, transformation, joining, grouping, and aggregation. Once you master these foundational contracts, we extend them to batch, continuous streaming, and distributed processing, where state, time windows, backpressure, replay, and result verification become especially critical.

## 1. What Is a Processing Contract?

A processing contract describes what the **data producer**, the **processing step**, and the **downstream consumer** mutually commit to. A contract is clear enough when someone else can write tests against it, observe the system at runtime, and distinguish a source failure from a transformation bug or a sink write failure.

You can think of a processing step as a function:

```text
process: (Input, Configuration, ReferenceData) -> (AcceptedOutput, RejectedOutput, Metrics)
```

Where:

- **Preconditions:** conditions that must hold on the input or configuration before the processing step can operate as specified.
- **Postconditions:** conditions that must hold on the output if the processing step completes successfully.
- **Invariants:** properties that must be preserved or upheld throughout transformations; these may include uniqueness, count conservation, currency units, grouping keys, or resource bounds.
- **Exception policy:** how contract violations are handled: reject the whole batch, quarantine a single record, retry, wait for reference data, or halt the pipeline.

For example: “`amountVnd` is a non-negative integer amount in VND” is an input constraint; “each `(day, segment)` has exactly one total revenue” is a postcondition; “no `eventId` is added to revenue twice” is a business invariant. These conditions can be verified with code, sample datasets, and operational metrics.

```mermaid
flowchart LR
    A["Data source"] --> B["Validate input contract"]
    B -->|"Valid"| C["Normalize, filter, join, aggregate"]
    B -->|"Invalid"| D["Quarantined output + reason"]
    C --> E["Check invariants"]
    E -->|"Pass"| F["Published / persisted output"]
    E -->|"Violation"| G["Halt, alert, or compensate"]
```

The diagram shows a separation of responsibilities. In real systems, some checks run before reading, some per record, and others—like total revenue reconciliation—can only be verified after grouping.

## 2. Defining the Input Contract

Do not stop at saying “the input is JSON” or “the input is a list of orders”. The contract must explicitly state **schema, semantics, scope, trust level, and source behavior**.

### 2.1. Structure and Field-Level Semantics

Suppose a pipeline calculates revenue from paid order events. An illustrative input contract:

| Field | Logical type | Required condition | Meaning |
| --- | --- | --- | --- |
| `eventId` | Identifier string | Non-empty; unique per business event | Key to prevent duplicate delivery/replay |
| `orderId` | Identifier string | Non-empty | Order reference; one order may have multiple events |
| `customerId` | Identifier string | Non-empty; policy defined for missing reference | Join key to customer attributes |
| `amountVnd` | Monetary string | Non-negative; integer value in VND; no thousands separators | Monetary amount per the event's business rule |
| `status` | String enum | After normalization, `PAID` or `CANCELLED` | Only `PAID` contributes to the example revenue metric |
| `eventTime` | ISO-8601 with offset | Parseable; specifies business occurrence time | Used to determine business day or aggregation window |
| `schemaVersion` | Integer/version string | Must be a supported version | Selects the right parsing and schema validation rules |

Beyond data types, specify:

1. **Required fields, `null`, empty strings, defaults:** for instance, missing `amountVnd` is an error; do not silently substitute `0` because that skews revenue.
2. **Units and precision:** `100000` means 100,000 VND, not 100,000 cents or 100,000 USD; use `BigDecimal` for money rather than defaulting to `double`.
3. **Time and time zone:** `eventTime` represents an instant with an offset; the reporting day converts to `Asia/Ho_Chi_Minh`. *Ingestion time* is a separate piece of information.
4. **Record scope:** are only new order events included, or also updates, adjustments, and refunds? If refunds exist, they require explicit rules rather than silently subtracting arbitrary negative `amount` values.
5. **Origin and versioning:** which source emits the events, which schema version, which offset/file/partition, which data date, and what access permissions apply.

`eventId` and `orderId` have different meanings. If an order has `ORDER_CREATED`, `PAID`, and `REFUNDED` events, using `orderId` as the deduplication key across **all event types** can drop legitimate records. Only use `orderId` to enforce single revenue recognition if the business explicitly defines it that way. The deduplication key must match the **business unit being counted**.

### 2.2. Input Set Boundaries

For **batch**, the contract must specify how the dataset is bounded: file names and checksums, snapshot version, date range, or offset range `[start, end)`. You need to know whether a rerun can read the exact same source and when the input is considered complete.

For **streaming**, add: identity key, ordering within a partition, event types, whether the source can redeliver, retention period, and late-event acceptance policy. “Received all events up to 10:00” is only a meaningful guarantee when there is a mechanism to prove source progress, such as offsets, watermarks, or cutoff markers provided by the producer.

### 2.3. Reference Data Used for Joins Also Has a Contract

Suppose a `customerId -> segment` lookup table is used when aggregating revenue by segment. The contract for this table must specify: is the key unique, does every customer have a record, which version applies at a given time, and how are missing keys handled?

If the reference table contains **two rows for the same customer**, a one-to-many join can double transactions before aggregation. If segments change over time, joining against the *current* customer table can yield different historical figures than joining against the version effective at `eventTime`. Those are two different metric definitions; pick one and state it in the contract.

## 3. Defining the Output Contract

The output contract is the specification consumers rely on to store, query, chart, or verify results. Alongside structure, it must define **metric semantics, freshness, and update mechanics**.

For the revenue example, an output row looks like:

| Output field | Type | Commitment |
| --- | --- | --- |
| `businessDay` | `LocalDate` | Calendar date in `Asia/Ho_Chi_Minh` derived from `eventTime` |
| `customerSegment` | String | Segment from the reference table per the chosen join policy |
| `paidOrderCount` | Non-negative integer | Count of valid, unique `PAID` events included in the group; rename if counting units other than orders |
| `totalAmountVnd` | Non-negative `BigDecimal` | Sum of VND amounts from the exact set of included events, without `double` rounding |
| `metricVersion` | Version | Calculation rule version to explain changes in results |
| `updatedAt` | Timestamp | Timestamp when the result was written/updated, distinct from business day |
| `isFinal` or `resultStatus` | Status | Marks provisional vs. final if streaming results can arrive late |

The business key of an aggregated row could be `(businessDay, customerSegment, metricVersion)`. If the contract specifies one row per key, the sink should enforce a uniqueness constraint and support **upsert** on recomputation, rather than appending duplicate rows that cause dashboards to double count.

The output specification should describe at least three streams:

- **Primary output (accepted/curated):** records or groups that satisfy all published conditions.
- **Quarantined data (rejected/quarantine):** rejected events with reason codes (`INVALID_AMOUNT`, `UNKNOWN_CUSTOMER`, `CONFLICTING_EVENT_ID`, etc.), source, and ingestion time. Manage sensitive data according to access controls and retention policies.
- **Control metrics (metrics/audit):** counts of received, valid, duplicate, business-excluded, and quarantined records, output group count, processing duration, rule version, and checkpoints if applicable.

A **business-excluded record** is not necessarily an **invalid record**. For example, `CANCELLED` may be completely valid yet not contribute to `totalAmountVnd`. Separate `excludedByRule` from `rejectedInvalid` so statistics and reconciliation are not misleading.

## 4. Invariants to Preserve Across Transformations

An **invariant** is only meaningful when its scope is specified. You cannot demand that “every step preserves row count” because `filter` intentionally reduces rows, `join` may increase rows in a one-to-many relationship, and `groupBy` intentionally collapses multiple rows into one. Instead, define an appropriate condition for **each transformation**.

| Processing step | Condition to preserve / verify | Common pitfalls |
| --- | --- | --- |
| **Normalization** | Same business value produces the same canonical value; preserves `eventId` and lineage | Changing time zones in a way that shifts the actual instant; rounding monetary amounts |
| **Validation** | Every input is either accepted or quarantined with a reason; nothing vanishes silently | Catching exceptions and dropping records without recording metrics |
| **Filtering** | Remaining records satisfy the predicate; rule-excluded records are counted separately | Confusing valid canceled records with malformed data |
| **Mapping (`map`)** | Preserves trace keys; new representation does not lose business meaning | Using `double` for currency, coercing `null` to `0` |
| **Joining** | Keys, data versions, and join multiplicity match the contract | Duplicate reference keys doubling revenue |
| **Grouping** | Every eligible record belongs to the exact group defined | Computing dates in a different time zone; unnormalized group keys |
| **Aggregating** | Sums/counts across groups match the eligible input set | Double-counting events on retry; incorrect rounding |
| **Writing output** | Unique keys, valid schema, rewrites yield the committed result | Reruns appending duplicate rows, half-written batches |

### 4.1. Count Conservation Under Routing Rules

Suppose every received record must enter exactly one of three buckets: valid unique records, known duplicate deliveries, or quarantined records. Then:

```text
receivedCount = acceptedUniqueCount + duplicateDeliveryCount + rejectedCount
acceptedUniqueCount = includedByBusinessRuleCount + excludedByBusinessRuleCount
```

The first equation does **not hold automatically in every design**. It holds only if mutually exclusive buckets, duplicate handling rules, and the counting boundary are clearly defined. If the system also has a “pending missing reference data” queue, add `pendingCount` or decide which bucket owns those records. In streaming, only reconcile counts within the **same offset/checkpoint range**; never compare cumulative totals taken at different points in time.

### 4.2. Value Conservation During Aggregation

Let `P` be the set of valid, unique `PAID` events, with monetary amount `amountVnd(e)` and a function `group(e)` assigning each event to exactly one group. When no other business adjustments apply:

```text
sum(totalAmountVnd across all groups) = sum(amountVnd(e) for e in P)
sum(paidOrderCount across all groups) = cardinality of P
```

If an event is allowed to contribute to **multiple groups** (such as overlapping sliding windows), adjust the invariant to match that rule. If currency conversion, fees, taxes, or refunds are involved, state the exact formulas and rounding points; you cannot assume input sums equal output sums across arbitrary transformations.

### 4.3. Preserving Uniqueness and Repeatability

- **Uniqueness:** each `eventId` is counted at most once within the defined scope; each output key has one current row.
- **Idempotency:** rerunning the same write with the same data, keys, and rule version produces no change in final effect. For example, using `upsert` by composite key rather than unconditional inserts.
- **Determinism within input scope:** the same data, configuration, code version, and reference snapshot yield the same business result. For `double` sums, different addition orders can cause precision drift; `BigDecimal` and explicit scale/rounding policies keep this under control.
- **Traceability:** from an output row, you can trace back to the source, processing time, metric version, and dataset/offset range used, at the granularity required by the system.

Idempotency of individual operations alone is not enough to guarantee **exactly-once effects** for the whole pipeline: you must also coordinate the source, checkpoint/state, sink, and crash scenarios between writing output and committing progress.

## 5. Writing a Concrete Contract Before Coding

A concise specification for the revenue example can be written as follows. This is an **illustrative contract for this lesson**, not a default schema for every system:

```yaml
contract: daily_paid_revenue_by_segment
version: 1
input:
  identity: eventId
  required: [eventId, orderId, customerId, amountVnd, status, eventTime]
  amount: VND, integer, non-negative
  acceptedStatus: [PAID, CANCELLED]
  eventTime: ISO-8601 with UTC offset
  duplicatePolicy: same-eventId-same-payload => count-once
  conflictingIdPolicy: quarantine
reference:
  dataset: customerSegmentSnapshot
  customerId: unique
  missingCustomerPolicy: quarantine
processing:
  includeStatus: PAID
  businessTimezone: Asia/Ho_Chi_Minh
  groupKey: [businessDay, customerSegment]
  aggregation: [sum(amountVnd), count(events)]
output:
  uniqueKey: [businessDay, customerSegment, metricVersion]
  writeMode: upsert
  rejectedEvents: retained-with-reason
checks:
  - received = acceptedUnique + duplicateDelivery + rejected
  - acceptedUnique = included + excluded
  - sum(groupTotals) = sum(includedAmounts)
```

For production systems, add source/sink details, schema paths, retention, SLAs, owners, versioning policies, late-data handling, and finality markers. A contract can live in documentation, a schema registry, configuration code, or a combination; what matters is that **all parties share a single definition** and can verify it automatically.

## 6. Java 17: Enforcing and Reconciling the Contract

The following example is a standalone Java 17 program. It takes a **bounded batch** of events, normalizes inputs, checks customer reference data, detects `eventId` duplicates and conflicts, quarantines invalid records, and uses the **Stream API** to filter, group, and aggregate. Each decision is represented by explicit variables or conditions, making it straightforward to verify invariants at the end of the program.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ProcessingContractDemo {
    record RawOrder(String eventId, String orderId, String customerId,
                    String amountVnd, String status, String eventTime) {}

    record Order(String eventId, String orderId, String customerId,
                 BigDecimal amountVnd, String status, Instant eventTime,
                 LocalDate businessDay) {}

    record Key(LocalDate businessDay, String segment)
            implements Comparable<Key> {
        @Override
        public int compareTo(Key other) {
            int byDay = businessDay.compareTo(other.businessDay);
            return byDay != 0 ? byDay : segment.compareTo(other.segment);
        }
    }

    record Aggregate(BigDecimal totalAmountVnd, long paidEventCount) {
        static Aggregate combine(Aggregate left, Aggregate right) {
            return new Aggregate(left.totalAmountVnd.add(right.totalAmountVnd),
                                 left.paidEventCount + right.paidEventCount);
        }
    }

    record Rejected(String eventId, String reason) {}

    record Result(Map<Key, Aggregate> totals, List<Rejected> rejected,
                  int acceptedUnique, int duplicateDelivery,
                  long excludedByRule) {}

    private static final ZoneId REPORT_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_" + field);
        }
        return value.trim();
    }

    static Order normalize(RawOrder raw) {
        String id = required(raw.eventId(), "eventId");
        String orderId = required(raw.orderId(), "orderId");
        String customerId = required(raw.customerId(), "customerId");
        String moneyText = required(raw.amountVnd(), "amountVnd");

        // Example accepts integer VND values: 100000 or 100000.00.
        // Rejects thousands separators, negative numbers, or non-zero fractions.
        if (!moneyText.matches("[0-9]+(?:\\.0+)?")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(moneyText).setScale(0);

        String status = required(raw.status(), "status")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("INVALID_STATUS");
        }

        // Offset is required to determine the exact business instant.
        Instant occurredAt = OffsetDateTime.parse(
            required(raw.eventTime(), "eventTime")).toInstant();
        LocalDate day = occurredAt.atZone(REPORT_ZONE).toLocalDate();
        return new Order(id, orderId, customerId, amount, status,
                         occurredAt, day);
    }

    static Result process(List<RawOrder> received,
                          Map<String, String> customerSegments) {
        Map<String, Order> acceptedById = new HashMap<>();
        List<Rejected> rejected = new ArrayList<>();
        int duplicateDelivery = 0;

        for (RawOrder raw : received) {
            Order order;
            try {
                order = normalize(raw);
            } catch (IllegalArgumentException | DateTimeParseException ex) {
                rejected.add(new Rejected(raw.eventId(),
                                          "INVALID_INPUT: " + ex.getMessage()));
                continue;
            }

            if (!customerSegments.containsKey(order.customerId())) {
                rejected.add(new Rejected(order.eventId(), "UNKNOWN_CUSTOMER"));
                continue;
            }

            Order previous = acceptedById.putIfAbsent(order.eventId(), order);
            if (previous != null) {
                if (previous.equals(order)) {
                    duplicateDelivery++;
                } else {
                    rejected.add(new Rejected(order.eventId(),
                                              "CONFLICTING_EVENT_ID"));
                }
            }
        }

        long excludedByRule = acceptedById.values().stream()
            .filter(order -> !order.status().equals("PAID"))
            .count();

        // Each valid, unique PAID event contributes to exactly one group.
        Map<Key, Aggregate> totals = acceptedById.values().stream()
            .filter(order -> order.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                order -> new Key(order.businessDay(),
                    customerSegments.get(order.customerId())),
                TreeMap::new,
                Collectors.reducing(
                    new Aggregate(BigDecimal.ZERO, 0),
                    order -> new Aggregate(order.amountVnd(), 1),
                    Aggregate::combine
                )
            ));

        return new Result(totals, List.copyOf(rejected),
            acceptedById.size(), duplicateDelivery, excludedByRule);
    }

    public static void main(String[] args) {
        Map<String, String> segments = Map.of(
            "C-1", "Loyal", "C-2", "New"
        ); // Reference snapshot; each customerId has exactly one segment.

        List<RawOrder> received = List.of(
            new RawOrder("E-101", "O-101", "C-1", "100000", "paid",
                         "2026-11-28T09:01:00+07:00"),
            new RawOrder("E-102", "O-102", "C-2", "50000", "PAID",
                         "2026-11-28T10:00:00+07:00"),
            new RawOrder("E-103", "O-103", "C-1", "30000", "CANCELLED",
                         "2026-11-28T10:30:00+07:00"),
            new RawOrder("E-104", "O-104", "C-1", "20000", "PAID",
                         "2026-11-29T09:00:00+07:00"),
            new RawOrder("E-102", "O-102", "C-2", "50000", "PAID",
                         "2026-11-28T10:00:00+07:00"), // duplicate delivery
            new RawOrder("E-105", "O-105", "C-9", "25000", "PAID",
                         "2026-11-29T10:00:00+07:00"), // unknown customer
            new RawOrder("E-106", "O-106", "C-2", "-1000", "PAID",
                         "2026-11-29T11:00:00+07:00"), // invalid amount
            new RawOrder("E-104", "O-104", "C-1", "22000", "PAID",
                         "2026-11-29T09:00:00+07:00")  // same ID, different amount
        );

        Result result = process(received, segments);
        result.totals().forEach((key, aggregate) ->
            System.out.printf("%s | %s | %s VND | %d event%n",
                key.businessDay(), key.segment(),
                aggregate.totalAmountVnd().toPlainString(),
                aggregate.paidEventCount()));

        long included = result.totals().values().stream()
            .mapToLong(Aggregate::paidEventCount).sum();
        BigDecimal revenue = result.totals().values().stream()
            .map(Aggregate::totalAmountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Verify the two count conservation invariants under the defined routing rules.
        if (received.size() != result.acceptedUnique()
                + result.duplicateDelivery() + result.rejected().size()) {
            throw new IllegalStateException("Input reconciliation violated");
        }
        if (result.acceptedUnique() != included + result.excludedByRule()) {
            throw new IllegalStateException("Business filter reconciliation violated");
        }

        System.out.printf("received=%d accepted=%d duplicate=%d rejected=%d "
                + "excluded=%d included=%d totalVnd=%s%n",
            received.size(), result.acceptedUnique(),
            result.duplicateDelivery(), result.rejected().size(),
            result.excludedByRule(), included, revenue.toPlainString());
    }
}
```

Expected output:

```text
2026-11-28 | New | 50000 VND | 1 event
2026-11-28 | Loyal | 100000 VND | 1 event
2026-11-29 | Loyal | 20000 VND | 1 event
received=8 accepted=4 duplicate=1 rejected=3 excluded=1 included=3 totalVnd=170000
```

Meaning of the counts:

- There were **8 deliveries** from the source, of which **4 were unique valid events** (`E-101` through `E-104`).
- There was **1 duplicate delivery** (`E-102`) and **3 quarantined records**: unknown customer reference, negative amount, and same `eventId` with a different payload.
- Among the 4 unique valid events, **3 `PAID` events** were included and **1 `CANCELLED` event** was excluded by business rule.
- The sum across the three output groups is **170,000 VND**, which also equals `100000 + 50000 + 20000` for the eligible events.

To keep the lesson simple, the program holds valid records, invalid records, and the reference map in RAM. It assumes a consistent segment snapshot and immutable source events after receipt. A production pipeline also needs real schema/version handling, structured logging, durable quarantine storage, sensitive data protection, transactions, retry mechanisms, offset observability, and output version checks. In the example, `paidEventCount` counts **events**, without assuming each order has only one payment event; to count **orders**, the contract must specify `orderId` as the key and define order-level counting rules separately.

## 7. How Batch and Streaming Change the Contract

Business invariants can remain the same across both execution modes. However, *when* you are allowed to declare a result correct or incorrect differs significantly.

| Contract component | Bounded batch | Continuous streaming |
| --- | --- | --- |
| Verification scope | Snapshot/file/offset with explicit start and end | An offset range, checkpoint, or time window |
| Completeness | Complete once the committed input set is read | Results often update incrementally; requires “provisional/final” policy |
| Deduplication | Can deduplicate across the entire loaded set | Retains deduplication state long enough to handle replays |
| Joins | Deterministic reference snapshot | Must choose current snapshot, historical version, or temporal join |
| Aggregation | Group after the input set is available | Maintain state per key/window and update per event |
| Recovery | Rerun the batch against the snapshot/cutoff | Restore state and reread from appropriate checkpoint/offset |
| Output writes | Write by batch/partition with atomic commit | Upsert, changelog, or explicitly identified updates |

### 7.1. Time and Window Contracts

For streaming, the contract must specify:

1. **Event time:** the business occurrence time recorded inside the event; distinct from *ingestion time* (when received) and *processing time* (when processed).
2. **Window definition:** e.g., 5-minute tumbling windows `[10:00, 10:05)` and `[10:05, 10:10)`; exclusive upper bound ensures each event falls into exactly one tumbling window.
3. **Watermark and allowed lateness:** how the engine estimates event-time progress and what conditions allow emitting final results.
4. **Late events:** drop/quarantine, update the window, or backfill in batch; how previously displayed figures are revised.
5. **State lifecycle:** how long aggregation state and seen IDs are retained, when they are evicted, and how they are recovered.

For example, the 10:00–10:05 window by `eventTime` may emit a provisional total at 10:06; an event occurring at 10:03 that arrives at 10:08 must be handled according to the late-event policy. A watermark **does not strictly guarantee** no older event will arrive. If the design permits updates, results need stable keys, versions, and replacement writes so dashboards do not double count.

### 7.2. Replay and Idempotency Contracts

Suppose a worker writes a result to the sink and crashes before committing the offset. Upon restart, the same event may be redelivered. The contract must state **where processing progress is persisted** and how a replay affects the output.

| System guarantee | Practical meaning for the contract |
| --- | --- |
| **At-most-once** | By delivery semantics, data may be lost on failure; use only when the business permits it |
| **At-least-once** | Redelivery may occur; requires state-level deduplication or idempotent sink writes |
| **Exactly-once effects** | External output reflects each event once via coordinated source, state, sink, and commits |

Do not assume “exactly once” simply because the code processes an event once under normal conditions. Furthermore, **not every operation is commutative**: summing `BigDecimal` amounts works naturally with partial aggregation, whereas taking the “latest record” requires deterministic ordering; joins against time-varying reference data require version management.

### 7.3. Backpressure and State Contracts

Continuous input rates can exceed processing capacity. Beyond the schema contract, you need an **operational contract**: target throughput, latency budget, maximum queued items, retention window, recovery time, and overload behavior.

For example, if events arrive at **12,000/sec** while the sink sustains **8,000/sec** over a prolonged period, the backlog grows by roughly **4,000/sec** unless the system throttles the source, sheds load, or scales out. An unbounded in-memory queue violates memory bounds even when every business record has a valid schema. Backpressure must propagate slowdown signals, bound concurrency, use bounded buffers, and/or scale resources by design. Never silently drop financial events just to hit a throughput target.

## 8. Distributed Processing: Contracts Must Hold Across Nodes

In distributed processing, multiple workers independently process partitions and merge results. To preserve global invariants, specify:

- **Partition key:** do records sharing a group key route to the same place? If not, a final stage must combine partial aggregates by key.
- **Join multiplicity:** can distributed joins duplicate or drop records due to mismatched partitioning?
- **Associativity and ordering:** `sum`/`count` naturally support partial aggregation, whereas `median`, “latest event”, or order-dependent operations require specific structures or ordering.
- **Checkpoint boundaries:** are state, source offsets, and sink writes committed consistently across workers on failures or rebalances?
- **Key skew:** a hot key can slow down one partition and delay results even when overall cluster capacity has headroom.

For example, when grouping by `(businessDay, segment)`, if workers compute partial sums using `BigDecimal`, you can safely sum those partial aggregates **when event sets are disjoint** and each event enters exactly one partition. If the same event enters two partitions, partial summing still “runs without error” yet violates uniqueness. Invariants can be checked via counts of unique valid events, sample ID lists, and reconciliation against the bounded source.

## 9. Testing Contracts with Examples, Properties, and Reconciliation

Testing a contract requires more than a few happy-path inputs. Test the **valid path**, **boundaries**, **invalid data**, **redeliveries**, and **system failures**.

| Scenario | Expected contract behavior |
| --- | --- |
| `status = " paid "` | Normalized to `PAID` before filtering |
| `amountVnd = "100000.00"` | Accepted, scaled to `BigDecimal` at scale 0 |
| `amountVnd = "100000.50"` or `"-1000"` | Quarantined as `INVALID_AMOUNT`; not silently rounded |
| `eventTime` missing offset or malformed | Quarantined because canonical instant cannot be determined |
| `customerId` missing from lookup table | Quarantined as `UNKNOWN_CUSTOMER` per the illustrative contract |
| Same `eventId`, same payload, received twice | Counted once and duplicate metric incremented |
| Same `eventId`, different payload | Quarantined as `CONFLICTING_EVENT_ID` and source investigated |
| Valid `CANCELLED` | Accepted into valid set, but excluded from revenue |
| Event at exact timestamp `10:05` | With windows `[10:00,10:05)` and `[10:05,10:10)`, placed in the second window |
| Late event arriving after result emission | Follows late-event policy and emits update if permitted |
| Rerun same snapshot or replay offsets | Final result does not double count; reconciliation counts have clear scope |
| Worker crashes after sink write but before source commit | Recovery and replay do not corrupt final totals |

### 9.1. Properties That Can Be Checked Automatically

Given a fixed dataset and rule version, include these assertions in tests:

```text
received = acceptedUnique + duplicateDelivery + rejected
acceptedUnique = includedByRule + excludedByRule
sum(group.paidEventCount) = includedByRule
sum(group.totalAmountVnd) = sum(amountVnd of included events)
all(group.totalAmountVnd >= 0)  # under this example's non-negative money model
all(group keys are unique)
reprocess(same input, same reference snapshot) => same business output
```

Avoid confusing **batch testing** with **testing moving state**. For streaming, record the offset and watermark checkpoints, then verify state and output at those points. If provisional outputs are emitted, test both intermediate updates and final locked outputs. When comparing `BigDecimal` amounts, use `compareTo(...) == 0` to compare **numerical values** when different scales may be valid; `BigDecimal.equals()` also checks scale.

### 9.2. Quality Checks as Part of Operations

Continuously monitor received counts, schema errors, missing reference lookups, duplicates and ID conflicts, event lag, checkpoint duration, state size, backlog, and output freshness. Alert when quarantine rates spike, source-to-output totals diverge outside rules, or updates lag behind SLA. Logs should carry trace identifiers while avoiding unnecessary sensitive payload exposure.

When a contract changes—for instance, adding `REFUNDED` or changing how dates are computed—bump `metricVersion`/schema version, plan consumer compatibility, and decide whether historical data needs backfill. Never let adding a field or tweaking an enum silently change the meaning of existing charts.

## 10. Common Contract Design Mistakes

| Error-prone practice | Consequence | What to define instead |
| --- | --- | --- |
| “Any JSON is fine” | Schema drift breaks code or misreads values | Fields, types, versions, and compatibility policy |
| Replacing `null` money with `0` | Revenue reports undercount silently | Quarantine or validly backfill per explicit rule |
| Counting records after a many-to-many join | Revenue is double-counted | Unique keys and expected join multiplicity |
| Filtering out all errors without logging | Impossible to tell where data went | Rejected output, reason codes, audit metrics |
| Using server clock instead of `eventTime` | Daily metrics shift on retries or lag | Time zone and timestamp semantics for the metric |
| Always `INSERT`ing aggregates on retry | Multiple rows created for the same report key | Upsert/idempotency and result versioning |
| Keeping all keys/windows in RAM forever | Out-of-memory failures in long-running pipelines | TTL, watermarks, state backend, and checkpoints |
| Checking only that code runs without exceptions | Can still miscalculate sums or drop records | Invariants and source-to-target reconciliation |

## 11. Practice Exercise

**Scenario:** A system receives payment events via a message broker; customers span multiple time zones, and the customer segment table updates daily. The dashboard needs revenue by **Vietnam business day × segment** within about one minute of transaction occurrence. The source may replay events, records can arrive late up to an operational assumption, and reference data is occasionally missing.

Draft a contract specifying: (1) input schema and identity keys, (2) revenue inclusion criteria, (3) which version of the segment table is joined, (4) output schema/key and write semantics, (5) at least four reconcilable invariants, and (6) policies for duplicates, invalid records, late events, and overload.

**Self-review hints:** start with `eventId`, `orderId`, `amountVnd`, `status`, `eventTime`; choose `eventTime` and `Asia/Ho_Chi_Minh` to derive business day; explicitly choose current-snapshot vs. historical-version segment join; use a stable output key for upsert; separate `rejected`, `duplicateDelivery`, and `excludedByRule` metrics; persist offsets/checkpoints and deduplicate on replay; define the cutoff window for late updates; bound backlogs and monitor latency. The “maximum lateness” bound must be verified against actual source behavior, never guessed from average processing speed.

### Key Takeaways

**Inputs** require schema, field semantics, keys, units, timestamps, source identity, and violation policies. **Outputs** require schema, metric semantics, unique keys, versions, freshness, and update semantics. **Invariants** must be stated per step—normalization, filtering, joining, grouping, aggregation, and writing—with observable formulas or checks.

A processing contract does not end at the return value of a Java method: moving from Collections and the Stream API to batch, streaming, or distributed execution still requires defining input bounds, uniqueness, time/windows, state, checkpoints, backpressure, and post-failure reconciliation. A pipeline can run fast and throw zero exceptions yet still be wrong; **a contract defines what “correct” means and proves the output meets it**.
