# Distinguishing Stateless Stages from Stateful Stages

> **Chapter:** Processing State  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation, combining Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while resolving state, time windows, load throttling, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **stateless stages** and **stateful stages** based on whether processing a record depends on data remembered from other records.
2. Identify state in **filter, map, normalize, deduplication, group-by, rolling aggregation, sort, Top-K, window, and join** operations; avoid drawing conclusions solely from API names.
3. Define the **state unit**, **state key**, **time scope**, **update mechanism**, and **state eviction condition** before designing a pipeline.
4. Use **Java 17, Collections, and the Stream API** to illustrate a chain of stateless normalization steps followed by stateful deduplication and summation.
5. Explain why **checkpointing, replay, offsets, idempotency, and sinks** must coordinate to guarantee correct results across failures and restarts.
6. Analyze limits on **memory, key cardinality, open windows, backpressure, and partitioning** across batch, micro-batch, streaming, and distributed processing.
7. Design tests for **duplicate, out-of-order, late-arriving, updated, mid-execution failure**, and state recovery scenarios.

## 2. Scenario: Same Pipeline, Not Every Step Is Alike

Suppose a pipeline receives payment events with the following fields:

| Field | Meaning | Example |
| --- | --- | --- |
| `eventId` | Stable identifier for the event, usable to detect redelivery | EVT-01 |
| `eventType` | Business event type | CAPTURED, FAILED |
| `accountId` | Associated account | A |
| `occurredAt` | Business occurrence timestamp, with offset | 2026-11-29T10:00:05Z |
| `amountVnd` | Integer amount in VND per contract | 100000 |
| `currency` | Currency unit of the record | VND |

The requirement is to filter for **captured payments (CAPTURED)**, prevent double-counting when an `eventId` is replayed, and compute the total amount by **(account, occurrence minute in UTC)**.

A conceptual pipeline:

~~~mermaid
flowchart LR
    S["Source events"] --> P["Parse + validate"]
    P --> N["Normalize type/time/unit"]
    N --> F["Filter CAPTURED"]
    F --> D["Dedup by eventId"]
    D --> G["Group-by accountId + minute"]
    G --> A["Update count and sum"]
    A --> O["Keyed and versioned sink"]
    P --> Q["Data error branch"]
    D -. "Processed ID state" .- K["Dedup state"]
    G -. "Per-group state" .- T["Keyed aggregate state"]
~~~

The **parse, validate, normalize, and filter** steps can be designed as stateless: upon receiving a record, they only need that record's fields together with a fixed contract.

Conversely:

- To know whether `EVT-01` has already been seen, the **dedup** step must remember seen IDs or query an external state source.
- To add a new capture to account A's total in minute 10:00, the **aggregate** step needs the previous total for that exact group key.
- To finalize a 1-minute window, the processor needs to know which windows are open, how **event time** is advancing, and the late-event policy.

Thus, the same pipeline can contain **both stateless and stateful stages**. You should not call an entire pipeline "stateless" simply because most `map` and `filter` operations run record-by-record.

## 3. Core Definitions

### 3.1. Stateless Stages

A **stateless** stage can process record `r` **without needing to remember the results of processing other records**. Given a fixed configuration/contract, the transformation can be expressed as:

\[
y=f(r,c),
\]

where `c` is the fixed configuration of the run, not an accumulator changing with incoming events.

Examples:

- `trim`ming a name allowed to be normalized by the contract.
- Converting a timestamp with an offset to `Instant`.
- Validating `amountVnd >= 0` and `currency == "VND"`.
- Selecting a subset of fields via an allowlist and renaming them.
- Filtering events where `eventType == CAPTURED`.
- Computing `lineTotal = unitPrice * quantity` for a **single** line, with overflow checking and matching units.

A practical property: **if you reorder the records, the corresponding output for each individual record does not change**, provided the configuration is fixed and each record contains sufficient data. However, the **output** emission order may still reflect the input order; that is not business state maintained across records.

**Stateless does not mean zero memory usage.** A parser has local variables and buffers; a `map` function allocates objects; a sink has an output buffer. The core point is **not retaining accumulated business information from earlier records to decide later records**.

### 3.2. Stateful Stages

A **stateful** stage maintains or queries a set of information that changes across records. It can be described as:

\[
(s_{t+1},o_t)=g(s_t,r_t),
\]

where:

- \(s_t\): the state immediately before the \(t\)-th record.
- \(r_t\): the record currently being processed.
- \(s_{t+1}\): the new state after applying the record.
- \(o_t\): the output, which may be an update, a final result, or **no immediate output**.

Summation example:

~~~text
state[(A, 10:00)] = (count=2, sum=150000)
Receive EVT-05: A, 10:00, amount=30000
state[(A, 10:00)] = (count=3, sum=180000)
~~~

It is impossible to compute **180000** solely from `EVT-05` without knowing the group's previous total. State can reside in a **`HashMap`, a heap, an algorithm's buffer, a database, a key-value state store, or a remote storage system**.

**Stateful does not necessarily mean storing all raw records.** To compute count/sum, each group might keep only two numbers. To perform exact deduplication over full history, however, it is necessary to remember seen IDs or use an appropriate durable state store.

### 3.3. "Stateful" Does Not Mean "Having Side Effects"

A function that writes logs, calls an HTTP API, or updates a metric has **side effects**, but that does not automatically make it a **keyed stateful aggregation**. Conversely, `sorted()` in the Stream API can be a **stateful intermediate operation** even though it does not affect external services.

Three perspectives should be distinguished:

| Perspective | Question |
| --- | --- |
| **Business logic** | Does the result for the current record require information from previous records? |
| **Algorithm implementation** | Does the operation keep a buffer, a key set, a heap/queue, or sorting state? |
| **Side effects / external systems** | Does it read or update a database, cache, log, sink, or dynamic configuration? |

For example, a `map(order -> lookupCustomer(order.customerId()))` step looks record-by-record, yet if `lookupCustomer` queries a table that **changes over time**, the result depends on **external state**. To reproduce results accurately, you must pin a **snapshot/version of the reference data** or accept a documented latest-lookup policy.

## 4. Identifying Stages Across Common Operations

| Operation | Usually | What must be kept/looked up | Conditions to watch |
| --- | --- | --- | --- |
| Parse a single record | Stateless | Only the record and parser buffer | Record size limits; decoder may have configuration |
| `map`, projection, rename | Stateless | Current input | Must not read mutable caches or store history |
| `filter` on record fields | Stateless | A fixed predicate | If the predicate depends on mutable quotas/rules, evaluate state |
| `flatMap` over a sub-array of one record | Usually business-stateless | Sub-data of that record | Can multiply row counts; does not inherently buffer the whole stream |
| Exact `distinct` | Stateful | Set of seen values | High cardinality makes state large |
| Dedup by `eventId` | Stateful | Processed ID/payload/version | Define horizon and handle ID conflicts |
| Full-dataset `sorted` | Stateful | Sort buffer/runs | May require external sort when exceeding RAM |
| `groupingBy(key, toList())` | Stateful | Map of key → list of records | Can retain all rows |
| `groupingBy(key, counting())` | Stateful | Map of key → counter | Memory still grows with key count |
| Full-dataset `reduce` sum | Has an accumulator | One total value | Though small, the total still depends on prior rows |
| Exact Top-K | Stateful | Heap/candidate structure | Policy keeping all boundary ties needs extra state |
| Join with a pinned fixed dimension | Needs reference lookup | Snapshot/cache/index | Requires keys, cardinality, and version |
| Stream-to-stream join | Stateful | Pending events on one or both sides | Windows, watermarks, and TTL |
| Window aggregation | Stateful | Key × window × aggregate | Late events and eviction timing |
| Writing to sink | Side-effecting, often operationally stateful | Buffer, transaction, offset | Idempotency/commit does not come from `map` |

**Note on API terminology:** according to the **Java Stream API** classification, intermediate operations such as `filter`, `map`, and `flatMap` are typically **stateless**, whereas `distinct` and `sorted` are **stateful intermediate operations**. `limit` and `skip` also have intermediate semantics that must track element counts; they are not like an independent element-wise `map`. `reduce` and `collect` are terminal operations that maintain an accumulator/state to produce a result. This is a **Stream API** classification, not the checkpoint/distributed state model of a streaming engine.

### 4.1. Avoid Treating API Names as Guarantees About State

For instance, a function named `map` can still use shared state:

~~~java
Map<String, Long> runningTotals = new HashMap<>();

// Do not do this as a pure map operation:
events.stream().map(event -> {
    long old = runningTotals.getOrDefault(
        event.accountId(), 0L
    );
    long updated = Math.addExact(old, event.amountVnd());
    runningTotals.put(event.accountId(), updated);
    return updated;
});
~~~

This snippet is an illustration **within a scope where `events` and the event type already exist**, not a standalone program. The `map` function mutates `runningTotals` and the result depends on **traversal order**; it is especially error-prone under `parallelStream`, retries, or stream re-execution.

In the Java Stream API, side effects on shared state can cause **race conditions**, non-deterministic results, or violations of non-interference expectations. For stateful business logic, use a stage/state machine with an explicit **update** interface, or a streaming framework that supports **keyed state and checkpointing**.

### 4.2. "Grouped" Does Not Always Mean "Aggregated"

Two different implementations:

~~~java
// Stores every record in the group:
Map<String, List<Payment>> all = payments.stream()
    .collect(Collectors.groupingBy(Payment::accountId));

// Keeps only the sum per key:
Map<String, Long> totals = payments.stream()
    .collect(Collectors.toMap(
        Payment::accountId,
        Payment::amountVnd,
        Math::addExact
    ));
~~~

This example uses a `Payment` type in an assumed scope. Both maintain **per-key state**, but the first retains lists of rows (potentially \(O(N)\)), whereas the second keeps one number per key (typically \(O(K)\), where \(K\) is the number of distinct keys). `Math.addExact` is chosen to fail on overflow instead of wrapping around silently.

## 5. Designing State: What to Store, Under Which Key, and for How Long?

### 5.1. Lock Down Grain and Key First

In the scenario, each input record is **one payment capture event**, and the group key is:

~~~text
GroupKey = (accountId, minuteStartUtc)
minuteStartUtc = eventTime truncated to UTC minute
~~~

Account A at 10:00 and A at 10:01 are **two distinct keys**. A at 10:00 and B at 10:00 are also two keys. Grouping only by account mixes time periods; grouping only by minute mixes accounts.

A pipeline can have multiple **state namespaces**:

| State | Key | Value | Purpose |
| --- | --- | --- | --- |
| Dedup state | `eventId` | Fingerprint/payload, source position, retention metadata | Know whether the event has already been applied |
| Aggregate state | `(accountId, minuteStartUtc)` | `count` and `sumVnd` | Accumulate per account–minute |
| Join state | `orderId` | Pending order/payment | Match when the two sides arrive skewed |
| Window metadata | Partition/window | Watermark, deadline, completion status | Emit/finalize/evict |
| Output state | `(groupKey, version)` | Published/committed revision | Support upsert, replay, correction |

**Dedup state is not aggregate state.** Grouping by account does not by itself detect that an `eventId` was already added earlier. Conversely, having seen `eventId`s alone does not tell you each group's total amount.

### 5.2. Local, Keyed, and Global State

- **Local task state:** buffers and counters inside a single task; can be lost if the worker dies.
- **Keyed state:** each business key has its own state, usually partitioned for parallel processing.
- **Operator state:** state tied to an operator instance (e.g., assigned partition/offset list); its redistribution mechanism upon scaling differs from keyed state.
- **Global/shared state:** shared configuration, reference tables, or caches; must have explicit versioning and consistency semantics.
- **External state:** databases, durable key-value stores, remote services; reduces JVM heap usage, but does not make processing semantically stateless.

When moving work from one worker to another, **keyed state** must be migrated/restored consistently with unprocessed data. Changing a hash partitioner without migrating state can lose accumulated totals.

### 5.3. State Lifetime

| State type | When can it be cleaned up? | Risk of premature cleanup |
| --- | --- | --- |
| Parser buffer | After finishing the record | Affects I/O if still in use |
| Sort buffer/runs | Once merged and published properly | Loss of intermediate data |
| Windowed aggregate | After finalization/late-event policy allows | Late events lose their contribution |
| Dedup ID | After the contracted dedup horizon expires | Old replays get counted again |
| Pending join | After deadline or unmatched policy | Valid matching pairs are dropped |
| Reference cache | Once its version is no longer permitted | Replay may pick a different version |
| Commit/output state | Per retention/audit and sink policy | Loss of ability to verify what was published |

**TTL is not a proof of data correctness.** If dedup keeps IDs for only 24 hours, an `eventId` replayed after 25 hours may be treated as new unless the sink or historical store has another mechanism preventing duplicates. State retention policies must be grounded in **replay horizon, maximum acceptable lateness, and business requirements**.

## 6. Java 17 Example: Stateless Steps Before Stateful Ones

The program below simulates a **small, sequential batch**. It reads events in arrival order, uses `map` to normalize, `filter` to keep only `CAPTURED`, and then updates **dedup state** and **aggregate state**.

Assumptions of the example:

- `amountVnd` is an **integer in VND**, and `CAPTURED` has a positive amount.
- `occurredAt` is an ISO-8601 string with an offset, parsed into an `Instant`.
- Each `eventId` always represents **a single stable business payload**. A different payload carrying the same ID is treated as a conflict.
- There are no refunds, chargebacks, revisions, or account reassignments. Those cases require dedicated delta/retraction handling.
- No window finalization occurs in the sample dataset; all keys retain state until the end of the run.

### 6.1. Complete Code

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class StatelessAndStatefulExample {

    enum EventType {
        CAPTURED, FAILED
    }

    record RawEvent(
        String eventId,
        String eventType,
        String accountId,
        String occurredAt,
        String amountText,
        String currency
    ) {}

    record Payment(
        String eventId,
        EventType eventType,
        String accountId,
        Instant eventTime,
        long amountVnd
    ) {}

    record GroupKey(String accountId, Instant minuteStartUtc) {}

    record Aggregate(long count, long totalVnd) {}

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Missing required field: " + field
            );
        }
        return value;
    }

    // STATELESS: depends only on raw and a fixed contract.
    static Payment normalize(RawEvent raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Null raw event");
        }

        String id = required(raw.eventId(), "eventId");
        String account = required(raw.accountId(), "accountId");

        EventType type = EventType.valueOf(
            required(raw.eventType(), "eventType")
        );
        if (!"VND".equals(required(raw.currency(), "currency"))) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        Instant time = Instant.parse(
            required(raw.occurredAt(), "occurredAt")
        );
        long amount = Long.parseLong(
            required(raw.amountText(), "amountText")
        );
        if (amount < 0
                || (type == EventType.CAPTURED && amount == 0)) {
            throw new IllegalArgumentException("Invalid amount");
        }

        return new Payment(id, type, account, time, amount);
    }

    // STATELESS: does not read state from other records.
    static boolean isCaptured(Payment payment) {
        return payment.eventType() == EventType.CAPTURED;
    }

    // STATEFUL: stores processed IDs and per-group totals.
    static final class StatefulAggregator {
        private final Map<String, Payment> acceptedByEventId =
            new HashMap<>();

        private final Map<GroupKey, Aggregate> totals =
            new HashMap<>();

        private long duplicateDeliveries = 0L;

        void accept(Payment payment) {
            // Case where eventId was already applied earlier:
            Payment previous =
                acceptedByEventId.get(payment.eventId());

            if (previous != null) {
                if (!previous.equals(payment)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + payment.eventId()
                    );
                }
                duplicateDeliveries =
                    Math.addExact(duplicateDeliveries, 1L);
                return;
            }

            GroupKey key = new GroupKey(
                payment.accountId(),
                payment.eventTime().truncatedTo(ChronoUnit.MINUTES)
            );

            Aggregate before = totals.getOrDefault(
                key, new Aggregate(0L, 0L)
            );

            Aggregate after = new Aggregate(
                Math.addExact(before.count(), 1L),
                Math.addExact(
                    before.totalVnd(), payment.amountVnd()
                )
            );

            // Validation and arithmetic complete before updating
            // both maps in this single-threaded example.
            acceptedByEventId.put(payment.eventId(), payment);
            totals.put(key, after);
        }

        long uniqueCapturedEvents() {
            return acceptedByEventId.size();
        }

        long duplicates() {
            return duplicateDeliveries;
        }

        void printResults() {
            totals.entrySet().stream()
                .sorted(
                    Comparator.comparing(
                        (Map.Entry<GroupKey, Aggregate> e) ->
                            e.getKey().accountId()
                    ).thenComparing(
                        e -> e.getKey().minuteStartUtc()
                    )
                )
                .forEach(entry -> System.out.printf(
                    "%s | %s | count=%d | total=%d%n",
                    entry.getKey().accountId(),
                    entry.getKey().minuteStartUtc(),
                    entry.getValue().count(),
                    entry.getValue().totalVnd()
                ));

            long grandTotal = totals.values().stream()
                .mapToLong(Aggregate::totalVnd)
                .reduce(0L, Math::addExact);
            System.out.println("Grand total=" + grandTotal);
        }
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            new RawEvent(
                "EVT-01", "CAPTURED", "A",
                "2026-11-29T10:00:05Z", "100000", "VND"
            ),
            new RawEvent(
                "EVT-02", "CAPTURED", "A",
                "2026-11-29T10:00:40Z", "50000", "VND"
            ),
            new RawEvent(
                "EVT-03", "CAPTURED", "B",
                "2026-11-29T10:00:20Z", "70000", "VND"
            ),
            // Same eventId and same payload: duplicate delivery.
            new RawEvent(
                "EVT-02", "CAPTURED", "A",
                "2026-11-29T10:00:40Z", "50000", "VND"
            ),
            new RawEvent(
                "EVT-04", "CAPTURED", "A",
                "2026-11-29T10:01:05Z", "20000", "VND"
            ),
            // Occurred in minute 10:00 but received after 10:01.
            new RawEvent(
                "EVT-05", "CAPTURED", "A",
                "2026-11-29T10:00:50Z", "30000", "VND"
            ),
            // Valid FAILED event, excluded from captured revenue KPI.
            new RawEvent(
                "EVT-06", "FAILED", "A",
                "2026-11-29T10:02:00Z", "99999", "VND"
            )
        );

        StatefulAggregator state = new StatefulAggregator();

        input.stream()
            .map(StatelessAndStatefulExample::normalize)
            .filter(StatelessAndStatefulExample::isCaptured)
            // Must iterate sequentially because state uses a plain HashMap.
            .forEachOrdered(state::accept);

        System.out.println("Input records=" + input.size());
        System.out.println(
            "Unique captures=" + state.uniqueCapturedEvents()
        );
        System.out.println(
            "Duplicate deliveries=" + state.duplicates()
        );
        state.printResults();
    }
}
~~~

Expected output:

~~~text
Input records=7
Unique captures=5
Duplicate deliveries=1
A | 2026-11-29T10:00:00Z | count=3 | total=180000
A | 2026-11-29T10:01:00Z | count=1 | total=20000
B | 2026-11-29T10:00:00Z | count=1 | total=70000
Grand total=270000
~~~

### 6.2. Which Steps Are Stateless and Which Are Stateful?

**`normalize`** takes a `RawEvent` and parses/validates/converts it into a `Payment`. It does not need to remember other events; the same raw input and contract produce the same canonical payment.

**`isCaptured`** only checks `eventType` inside each `Payment`. It does not need prior data; `FAILED` records are excluded from the captured revenue KPI.

**`StatefulAggregator.accept`** must remember two things:

1. `acceptedByEventId` to know whether an event has already been added and to detect an ID appearing with conflicting payloads.
2. `totals` to update `(count, sum)` by `(accountId, minuteStartUtc)`.

`EVT-02` appears twice but contributes **50000 VND only once**. `EVT-05` arrives after the 10:01 event yet has an event time in minute 10:00, so it is added to **(A, 10:00)**; arrival order itself must not alter the business grain.

**Inherent limitation of the example:** `acceptedByEventId` keeps every accepted record and `totals` retains every key without eviction. Memory grows with the **number of distinct eventIds** and the **number of group keys**, making it unsuitable as an endlessly running stream processor without adding a state store, retention/TTL, and checkpointing.

### 6.3. Sample Code Does Not Automatically Guarantee Exactly-Once

Both `HashMap`s are updated sequentially **within a single JVM and a single thread**; they are not persisted durably. If the process is killed, all state is lost. The code makes no external calls, has no transactional sink, and stores no offsets.

When building a real system:

- Define how to **persist** and **restore** dedup state, aggregate state, and read positions together.
- Ensure an ID marked as processed is **not committed ahead of** its corresponding sum update.
- Do not share an unsynchronized `HashMap` across workers and assume `parallelStream()` is safe.
- Choose how to handle bad records: this example **fails fast** on invalid normalization; production may require quarantine/metrics instead of halting the entire pipeline, yet must never silently default amounts to 0 or timestamps to the current time.
- For revisions/updates, **retract the old contribution and apply the new contribution** per contract; in this example, the same `eventId` with a different payload raises a conflict rather than being assumed to be a valid update.

## 7. Common Stateful Operations in Data Pipelines

### 7.1. Deduplication — Has This ID Been Processed Already?

To handle **at-least-once** delivery, the same event may be redelivered. You must remember a stable ID or **idempotency key**:

~~~text
if eventId is not in state:
    validate version and payload
    apply contribution
    record processed state
else:
    if payload matches and is replay: skip redelivery
    if payload conflicts: raise error/reconcile
~~~

Do not blindly substitute `distinct()` over the entire object: two records with the same `eventId` but different delivery metadata may fail `equals`, while two records with different IDs but identical amounts may still be two legitimate events.

The **dedup horizon** must be defined. If full-history accuracy is required, you need a durable ID/state store or the ability to recompute/dedup over stored data. If deduplicating only within a 48-hour window, you must accept and document what happens when redeliveries occur past that horizon.

### 7.2. Group-By and Incremental Aggregation

For example `(accountId, minute) → (count, sum)`. Each valid record modifies **one group state**. If there are very many accounts/windows, the number of map entries grows.

**Partial aggregation** can reduce shuffle volume in distributed systems: workers compute local totals and then merge by key. However, the combine function must be sound and records must not be double-counted. Exact integer `SUM/COUNT` is associative (barring overflow); **average** must merge `(sum,count)` rather than taking an unweighted average of local averages.

### 7.3. Stateful Joins

A **stream–stream join** on `orderId` may need to hold `OrderCreated` until `PaymentCaptured` arrives, or vice versa. Without a defined wait interval, state can grow unboundedly. You must define **event time, watermarks, timeouts, handling of unmatched records, late events, and corrections**.

A lookup against a **current customer table** also depends on reference data. If a run needs reproducible results, **pin a snapshot/version** of the dimension rather than reading latest inconsistently.

### 7.4. Sort and Top-K

`sorted()` typically must inspect a large dataset before emitting a global order, so it maintains a **buffer/state**. Exact Top-K with a total comparator can maintain a min-heap of size K, whereas **Top-K including all boundary ties** may need to return more than K items.

Updates/deletes make Top-K harder than append-only streams: removing an item in the Top-K may require finding the next-best item **outside K**; keeping only K items is insufficient if you cannot reread the data or query external state.

### 7.5. Externalizing State Does Not Automatically Make a Stage Stateless

A step like:

~~~text
enrich(order):
    segment = customerService.lookup(order.customerId)
    return order + segment
~~~

may process each order independently in control flow, yet its output can change whenever `customerService` mutates its data. This is an **external reference state dependency**, and its consistency policy must be chosen: pinned snapshot, as-of event time, or latest lookup.

Do not confuse **stateless processing** with a **stateless application server**: a server may keep no in-memory session state while still reading and writing database state on every request.

## 8. Event Time, Windows, and State Lifecycle

### 8.1. Why Do Windows Create State?

Suppose you need total captured payments per `(accountId, minuteWindow)`. State holds the minute groups that **cannot yet be finalized**. As the watermark and allowed lateness advance, the engine can emit results, hold them for a period to accept updates, and then evict them.

An example event sequence:

~~~text
Receive EVT-01: A / 10:00:05 / 100000
  state[(A, 10:00)] = 100000

Receive EVT-04: A / 10:01:05 / 20000
  state[(A, 10:01)] = 20000

Receive EVT-05: A / 10:00:50 / 30000
  state[(A, 10:00)] = 130000 (excluding EVT-02)

If window 10:00 was already evicted before receiving EVT-05,
  an explicit late-event/correction policy is needed.
~~~

There is no single "universally right" wait duration in minutes. The decision depends on source latency, state cost, correctness requirements, and the ability to publish corrections.

### 8.2. Event Time Differs from Processing Time

- **Event time:** the time the event actually occurred according to validated source data.
- **Ingestion time:** the time the system received the event.
- **Processing time:** the time the stage performs the computation.

An event occurring at 10:00:50 but processed at 10:03:10 must land in **minute 10:00** when the requirement is total amount by transaction time. Using processing time causes KPIs to shift with network lag or restart durations.

### 8.3. A Watermark Is Not a Guarantee That Late Data Has Stopped

A **watermark** typically describes event-time progress according to the engine's and source's strategy; the engine uses it to drive timers and windows. It does **not prove absolutely** that every earlier event has arrived.

You must lock down:

1. Is the window **tumbling, sliding, or session**?
2. Under which timezone and unit is event time parsed/normalized?
3. When are **provisional results** emitted and when are windows finalized?
4. Do events arriving after finalization trigger updates, retractions, or backfills?
5. At **what threshold** is state cleaned up, and are dedup IDs kept longer than aggregate state?
6. How do consumers know the **revision** of a published result?

**A subtle bug:** aggregate state is kept for 2 hours, while dedup IDs are kept for only 30 minutes. An event replayed after 1 hour can add **a second time** into the aggregate while the aggregate is still alive. Both retention policies must align with the replay contract.

### 8.4. Closing State Does Not Mean Erasing All Traces

Once a window is finalized, its in-memory state can be evicted to save resources, yet you still need:

- The published total in the sink.
- Result version and commit/checkpoint state.
- Sufficient source records or manifests to backfill/reconcile if corrections arise.
- A retention policy aligned with business and security requirements.

Low memory is an operational constraint, not a justification for evicting state so early that valid data is miscalculated.

## 9. Batch, Micro-Batch, Streaming, and Distributed Processing

### 9.1. Bounded Batch

For a batch job over a finalized snapshot, a pipeline may follow:

~~~text
Read source snapshot
 -> normalize/filter (stateless)
 -> dedup and select revision (stateful or external sort)
 -> group-by/join (stateful)
 -> write results (sink)
~~~

Even though the source dataset is finite, `sorted` and `groupingBy` remain algorithmically stateful; do not call them stateless merely because the job runs once.

If the job fails, it can be **restarted from the beginning** against the same snapshot/rule version and write outputs via `overwrite/upsert`. That can simplify mid-job checkpointing, but it **does not mean skipping idempotency on reruns**.

### 9.2. Micro-Batch

Data for the same group can span multiple micro-batches:

~~~text
batch-001: EVT-01 -> A/10:00 += 100000
batch-002: EVT-02 -> A/10:00 += 50000
batch-003: replay EVT-02 -> must not add again
~~~

If each batch simply groups its own records and **appends** results as final totals, you will end up with multiple partial totals for the same key. You need **cross-batch state merging**, keyed/versioned sink updates, or consolidation of stored outputs.

A micro-batch job with small batch sizes can still grow memory unboundedly if it retains **all historical keys/IDs** without eviction or a state backend.

### 9.3. Continuous Streaming

A streaming processor must compute when the **end of the stream is unknown**. Stateless steps like normalize/filter can typically process each record immediately across multiple partitions, provided no side-effect or ordering contract is violated.

Stateful steps require:

- **Key partitioning:** records with the same key route to the location holding that key's state.
- **State backend:** durable, bounded keyed state storage that can spill when needed.
- **Timers/windows:** triggering outputs by event time or processing time.
- **Watermarks/late data:** rules for closing windows and updating late data.
- **Checkpoint/recovery:** restoring state and read progress consistently.
- **Output semantics:** upsert, changelog, retraction, or append-only under appropriate finalization conditions.

Do not infer that `java.util.stream.Stream` over a `List` provides checkpointing, watermarks, or distribution. Those capabilities require a dedicated **streaming architecture**.

### 9.4. Distributed Processing and Keyed State

A dataset may be split across multiple workers. With `GroupKey=(accountId,minuteStartUtc)`, all contributions for the **same key** must be merged accurately. Typically:

1. Normalize/filter on each worker.
2. Compute the group key.
3. Shuffle/partition by key, or pre-combine locally then shuffle.
4. Update the key's state on the worker owning that key.
5. Checkpoint state and emit versioned results to the sink.

**Skew / hot keys:** a very large account can route most events to a single worker. Adding more workers **does not help on its own** if all hot records share one key. You can use local combining, two-stage aggregation, or deterministic sub-key splitting followed by merging, while preserving correctness and deduplication for the final group.

**Rescaling:** when the worker/partition count changes, **keyed state** and read progress must be redistributed consistently—not just new records routed to different workers. Otherwise, two workers may hold split partial totals and emit conflicting results for the same key.

## 10. Memory, Backpressure, and Scalability

### 10.1. Estimating State by Cardinality

Let:

- \(N\): total number of arriving events.
- \(K\): number of open aggregate keys.
- \(D\): number of `eventId`s retained for dedup within the retention horizon.
- \(W\): number of open windows.
- \(Q\): number of items waiting in queues/buffers.

A conceptual estimate:

\[
M \approx M_{\text{runtime}}+
K\times M_{\text{aggregate/key}}+
D\times M_{\text{dedup entry}}+
M_{\text{window/timer}}(W)+M_{\text{queue}}(Q).
\]

Do not use this formula to predict exact JVM bytes; object headers, strings, `HashMap` buckets, metadata, GC, and off-heap memory vary by runtime and data. Its purpose is to highlight **which quantities can grow**.

If 10 million events hit only 10 keys, `count/sum` stays tiny, yet full-history dedup may need to remember **10 million IDs**. If 10 million events span 10 million keys, the aggregate map also grows huge even if it stores just one number per key.

### 10.2. Streaming Reads Do Not Save Unbounded Downstream State

~~~java
try (var lines = java.nio.file.Files.lines(path)) {
    var all = lines.toList();
}
~~~

`Files.lines` reads lazily, yet `toList()` holds the entire resulting dataset. `sorted()` may need to retain the dataset to sort; `distinct()` may retain all seen values; `groupingBy(...,toList())` retains every group element.

A pipeline can read line-by-line and still **exhaust the heap at the aggregator** if key cardinality is unbounded. Options include:

- Aggregate by keeping only **minimal state** rather than all records.
- Use **external sort + group scan** when input is finite and larger than RAM.
- Use **partitioned aggregation**, spilling, or a keyed state backend.
- Configure **meaningful state TTL and window retention**.
- Measure cardinality and **state growth rate** rather than counting only events.

### 10.3. Backpressure

Suppose a producer emits 12,000 events/second while the consumer processes only 9,000 events/second. If sustained, the backlog grows by roughly **3,000 events/second**. After one minute, **180,000 additional events** will be queued, excluding state.

A bounded queue:

~~~java
java.util.concurrent.BlockingQueue<Payment> queue =
    new java.util.concurrent.ArrayBlockingQueue<>(2000);

// Producer: blocks when queue is full.
queue.put(payment);

// Consumer: blocks when queue is empty.
Payment next = queue.take();
~~~

This illustrates the concept within a scope defining `Payment`; it omits worker lifecycle, interruption, and exception handling. A queue of `2000` **bounds element count**, not total bytes if individual items are huge. You need **record size limits, queue/worker bounds, and a way to throttle the source**.

Never silently drop a valid financial event simply to solve out-of-memory errors. For sources that cannot pause, use durable brokers/buffers, retry policies, quotas, and contracted load control.

## 11. Checkpointing, Replay, and Correctness Across Failures

### 11.1. Why Does Checkpointing Matter for Stateful Stages?

A stateless step can usually reapply `f(r)` to a source record on retry, **provided the function is deterministic and the source and config remain unchanged**. A stateful step must restore **both prior state and processed input positions**, otherwise you risk:

- **Lost contributions:** offsets committed while totals were not persisted.
- **Double-counting:** totals persisted while offsets/checkpoints were not committed, causing the same event to be reprocessed.
- **Broken dedup:** aggregates restored without the set of already-processed IDs.
- **State version mismatch:** reference snapshot, rules, or state schema changed between checkpoint and replay.

### 11.2. Example Failure Window Between Two Steps

~~~text
1. Receive EVT-01, not yet in dedup state
2. Update total (A, 10:00) += 100000
3. Write result to sink
4. Crash before checkpointing offset and state
5. Source replays EVT-01
~~~

If the sink only receives an "add 100000" command without idempotency, the total can reach **200000**. If the dedup map lived only on the heap, the crash also erases the fact that EVT-01 was already applied.

Design strategies:

1. **Consistent checkpoints:** state and source progress captured at aligned boundaries.
2. **Idempotent outputs:** sinks use keys such as `(groupKey, outputRevision)` or properly designed upsert/transactional mechanisms; never append replayed "deltas" as fresh events.
3. **Transactional publish / outbox** when coupling source/state updates with publishing.
4. **Deterministic replay:** pin schema, reference, and rule versions; identical snapshots/offsets and initial state yield identical logical results.
5. **Recovery testing:** intentionally crash between receiving, updating state, writing to sink, and committing, then reconcile.

**End-to-end exactly-once** does not appear automatically just because a pipeline calls `distinct()` or a framework checkpoints internal operator state. Consistency must be verified across **sources, state, delivery paths, and every sink**.

### 11.3. State Under Data Updates and Corrections

If EVT-01 was initially 100000 VND and the source later emits a **replacement revision** changing it to 80000 VND:

~~~text
Old total: 100000
Correct new total: 80000
Wrong if adding the revision directly: 100000 + 80000 = 180000
~~~

The pipeline must know whether the message is a **snapshot update**, a **delta event**, or a **separate business event**. For snapshot replacements, retract the old contribution `-100000` and apply `+80000` to the appropriate group, or recompute from current entity state.

If an update also changes `accountId` or event time, the contribution must be retracted from the **old key** and added to the **new key**. Storing only per-key final totals without linking each business key to its prior contribution can make corrections difficult or impossible.

### 11.4. State Schema Evolution

Checkpoints/state store structured types. If older code stored `Aggregate(count, sumVnd)` and new code adds `refundVnd` or changes `long` to `BigDecimal`, old checkpoints may not always deserialize directly.

Manage **state serializers/versions, migrations, rollback paths, snapshot backups, and historical reprocessing rules**. A successful code deployment does not guarantee old state remains compatible.

## 12. Verifying Stateless and Stateful Stages

### 12.1. Test Matrix

| Scenario | Expected behavior | Bug to catch |
| --- | --- | --- |
| Same RawEvent, same contract | Normalize yields identical canonical record | Function depends on processing clock or mutable cache |
| Swap order of two independent events | Each event's normalized values are unchanged | Normalize reads prior state |
| Two CAPTURED events, same account/minute | Sum and count increment properly | Wrong GroupKey used |
| Two CAPTURED events, different minutes | Two separate groups | Grouping by accountId only |
| Same eventId and payload replayed | Single contribution, duplicate count increases | Double-counting |
| Same eventId with conflicting payload | Reject/conflict per contract | Silently ignoring conflict |
| Valid FAILED event | Excluded from CAPTURED KPI | Wrong filter predicate |
| Event time 10:00 arrives after 10:01 | Still belongs to 10:00 group while state is open | Using processing time |
| Event after window eviction | Handled per late/correction policy | Wrongly added to a new group |
| Dedup TTL shorter than replay horizon | No double-count per contract | Forgotten IDs get recounted |
| Growth to millions of group keys | State stays bounded or spills appropriately | Unbounded heap growth |
| Consumer slower than producer | Bounded queue and backpressure | Unbounded RAM backlog |
| Worker crash between sink write and checkpoint | Recovery neither drops nor double-counts | Offset/state/sink mismatch |
| Scale from 2 to 8 workers | State redistributed cleanly | Two independent totals for one key |
| Revision modifies amount/account | Old value retracted and new group updated | Wrong delta addition |
| State schema changes | Migration or backfill plan exists | Inability to read checkpoint |

### 12.2. Invariants of the Example

**Invariant 1 — Clean stage separation.** `normalize` and `isCaptured` keep no cross-event state; dedup/aggregate hold state explicitly. Moving state into a `map` lambda does not make it stateless.

**Invariant 2 — Dedup.** Each valid CAPTURED `eventId` contributes **at most once** to the total under the demo's policy scope. Different payloads sharing an ID must signal a conflict.

**Invariant 3 — Group key.** Each valid deduplicated CAPTURED event belongs to **exactly one `GroupKey=(accountId, minuteStartUtc)`**.

**Invariant 4 — Sum conservation.** The total across the **five** distinct CAPTURED events equals the sum of group totals:

\[
100000+50000+70000+20000+30000=270000.
\]

**Invariant 5 — Count conservation.** Total group count equals **5**, not **6** raw CAPTURED records (which includes one redelivery) and not **7** input records (which includes one `FAILED`).

**Invariant 6 — Event-time grouping.** EVT-05 belongs to minute 10:00 despite being read after EVT-04 from minute 10:01. Once a window closes, a late policy must apply rather than altering time semantics.

**Invariant 7 — Sound replay.** Given complete checkpoints/manifests and an idempotent sink, rerunning the same input does not alter the logical result of the published snapshot.

### 12.3. Sample Dataset Reconciliation

~~~text
Physical inputs:                       7 records
CAPTURED before dedup:                 6 records
FAILED filtered from revenue KPI:      1 record
Duplicate replay of EVT-02:            1 record
Distinct CAPTURED applied:             5 records

Aggregates:
  A / 10:00: count=3, sum=180000
  A / 10:01: count=1, sum=20000
  B / 10:00: count=1, sum=70000

Total contributions:                   3 + 1 + 1 = 5
Total captured amount:                 180000+20000+70000
                                    = 270000 VND
~~~

Skipping dedup inflates the total by **50000 VND** due to the repeated EVT-02. Using `processingTime` for EVT-05 corrupts the A/10:00 and A/10:01 buckets even though the overall sum remains 270000; therefore, checking **only the grand total is insufficient**.

### 12.4. Operational Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| `inputRecords`, `validRecords`, `filteredRecords` | Volume passing through stateless stages |
| `duplicateEventIds`, `conflictingEventIds` | Dedup effectiveness and redeliveries |
| `activeKeys`, `activeWindows` | State cardinality |
| `stateBytes`, `checkpointBytes` | State storage footprint |
| `lateEvents`, `expiredStateHits` | Retention adequacy |
| `inputRate`, `processRate`, `queueDepth`, `lag` | Backpressure and bottlenecks |
| `checkpointDuration`, `restoredOffsets` | Recovery readiness |
| `sinkUpserts`, `sinkRetries`, `outputRevisions` | Idempotency and correction emission |
| `heap/RSS`, `GC pause`, `spillBytes` | Resource pressure |

Never log sensitive payloads when debugging state. You may log run IDs, protected keys, state versions, error codes, and source positions according to security policies.

## 13. Pre-Implementation Design Checklist

For **each stage** of the pipeline, answer in order:

1. **Does it look at one record or require multiple records?** If it needs prior data, where does or will state reside?
2. **Is the computation deterministic?** Given identical inputs, contract/version, and reference snapshot, does it yield the same result?
3. **What is the state key?** Are single/composite keys, tenant, event time, and partitioning consistent?
4. **What value must be stored?** Full records, count/sum, Top-K heap, dedup IDs, pending join records, or timers?
5. **What is the estimated maximum size?** How many keys, windows, IDs, queued requests, and workers?
6. **When is state evicted?** Are TTL, watermarks, allowed lateness, and replay/dedup horizons aligned?
7. **How are mid-run failures handled?** Are state, offsets, and output commits synchronized via checkpoints, transactions, or idempotency?
8. **Is output updated or append-only?** How do consumers handle upserts, retractions, corrections, and versions?
9. **What happens during scaling/rebalancing?** How are state and partition keys migrated, and do hot keys skew load?
10. **How is it verified?** Duplicates, late arrivals, updates, crash/replay, input growth, and memory measurement.

A good design specification does not stop at "`groupBy accountId`"; it states clearly:

> "Accept only validated `CAPTURED` events, dedup by `eventId` within the approved scope; keyed state is `(accountId, minuteStartUtc) → (count, sumVnd)`, with event time taken from `occurredAt`. Windows define watermark/late-event policies and output versioning. Source progress, state, and sinks are recoverable/idempotent on replay; track active keys, state size, duplicate rate, and reconcile totals before and after."

That is a specification capable of distinguishing **stateless stages** from **stateful stages** both functionally and operationally.

## 14. Practice Exercises

**Exercise 1 — Identifying state.** Given the steps `map(x -> x.trim())`, `filter(amount > 0)`, `distinct()`, `sorted()`, and `groupingBy(accountId, counting())`, which steps typically require cross-element state?

**Answer:** `map` and `filter` with fixed predicates are usually stateless; `distinct` and `sorted` are stateful intermediate operations; `groupingBy` accumulates state per key. `filter` can become state-dependent if its predicate reads a mutable counter or quota outside the record.

**Exercise 2 — Stateful or side effect?** A `map` calls an API to fetch the current customer segment. Can reruns guarantee identical output?

**Answer:** Not by default. Even though each record is processed individually, the result depends on **external state** and may change when reference data changes. You must pin a snapshot/valid-time policy or accept latest lookups per contract.

**Exercise 3 — Duplicate data.** `EVT-02` is sent twice with the same payload, 50000 VND each. If you only `groupingBy` and sum, how can the total go wrong?

**Answer:** It gets overcounted by 50000 VND. You need event-level deduplication or appropriate sink/idempotency **before** summing, along with defined behavior when the same ID carries a different payload.

**Exercise 4 — TTL.** Aggregate windows are kept for 3 hours, while dedup IDs are kept for only 20 minutes; the source can replay after 2 hours. What is the risk?

**Answer:** Old IDs are forgotten while aggregate state is still alive, so replays can cause double-counting. Retention must match the replay horizon or rely on another durable deduplication layer.

**Exercise 5 — Grouping late events.** EVT-05 occurred at 10:00:50 but arrives after a record from 10:01. If the KPI is per event minute, which group should it join?

**Answer:** `(A, 10:00)`, not 10:01. If the 10:00 window has already been finalized/evicted, follow the late-event/correction policy.

**Exercise 6 — Crash.** A job writes totals to the sink successfully but dies before checkpointing. After restart, records are replayed. Is restoring a fresh `HashMap` enough?

**Answer:** No. Source offsets, dedup/aggregate state, checkpoints, and an idempotent/transactional sink must coordinate; otherwise you risk double-counting or lost contributions.

**Exercise 7 — Memory.** A dataset of 100 million events has only 10 accounts, yet every event has a distinct ID. Do `groupBy(accountId, sum)` and exact full-history dedup require the same state size?

**Answer:** No. Per-account summation may need only 10 accumulators; full-history dedup may have to retain information for 100 million IDs or use external storage/algorithms. Memory depends on the **type of state**, not solely the number of groups.

**Exercise 8 — Distributed.** Scaling from 2 to 8 workers moves account A's records to a new worker, while its prior total lives on the old worker. What must happen?

**Answer:** Redistribute/restore **keyed state** consistently with partition mapping and source progress. Two workers must never emit independent totals for the same key.

**Exercise 9 — Correction.** Payment PAY-1 rev1 was 100000 VND, and rev2 replaces it with 80000 VND. Why can't rev2 simply be treated as a new payment?

**Answer:** If revisions are replacement snapshots, adding rev1 and rev2 produces an erroneous 180000. You must retract the old contribution and apply the new one, or recompute state according to the delta/snapshot definition in the contract.

---

**Takeaway:** **Stateless** means each record can be processed by a transformation relying only on that record and a fixed contract; **stateful** means results depend on information remembered or looked up from other records or state. In DATA_PROCESSING, the challenge lies not only in calling `map`, `filter`, `groupingBy`, or `join`, but in designing **keys, state lifecycles, memory budgets, event time, checkpointing, idempotency, and reconciliation** so processing remains accurate when data is large, out of order, or replayed.
