# Selecting First, Last, or Latest Records by Explicit Definition

## 1. Why Must "First," "Last," and "Latest" Be Explicitly Defined?

In a **DATA_PROCESSING** pipeline, the need to retain a single representative record comes up constantly: a customer's first event, an order's last update, a product's latest price, or the most recent transaction in a time window. Java Collections, the Stream API, and batch/streaming frameworks all provide supporting tools, yet choosing the **right record** depends first on business definitions.

Consider Customer A's events listed in the **order a reader returns them sequentially**:

| Read index | ID | Event time (UTC) | Received time (UTC) | State revision |
| ---: | --- | --- | --- | ---: |
| 0 | `a-2` | 10:05 | 10:06 | 2 |
| 1 | `a-1` | 10:00 | 10:07 | 1 |
| 2 | `a-3` | 10:05 | 10:08 | 3 |
| 3 | `a-old` | 09:59 | 10:09 | 0 |

From those exact same four records, the answer varies:

- **First in read order:** `a-2`.
- **Last in read order:** `a-old`.
- **Earliest by event time:** `a-old`.
- **Latest by event time**, breaking ties by higher state revision: `a-3`.
- **Received last:** `a-old`, if received time is reliably recorded by the source.
- **Highest state revision:** `a-3`.

No single answer is "right" for every purpose. If asking for the **most recent interaction in event time**, `a-3` is the candidate. If asking for the **record received last by the system**, it is `a-old`. If asking for the order's **current state**, a monotonically increasing `revision` from the source can be more trustworthy than timestamps.

After this lesson, learners can:

1. Distinguish source encounter order, criterion order, event time, ingestion time, and revision number.
2. Construct a **total order** using sort keys and tie-breakers.
3. Use `List`, `Comparator`, `Stream.findFirst`, `min/max`, and `Collectors.toMap` to select one record overall or one per group.
4. Avoid pitfalls when reading from collections, files, queries, and distributed event sources.
5. Design selection in batch, streaming, time windows, and recoverable state.
6. Reconcile and verify results with duplicates, late arrivals, equal timestamps, and delete events.

## 2. The Record Selection Contract

Before writing `sorted()` or `max()`, specify a contract clear enough for someone else to reproduce the exact result.

| Question | What must be specified | Example |
|---|---|---|
| Over what set? | Full source, per customer, per order, or per window? | Pick one record per `customerId` |
| "First/last" by what? | Source order, time, or business order? | By `eventTime` |
| What does "latest" mean? | Event time, ingest time, update time, revision, or offset? | By each order's `revision` |
| When equal? | Deterministic, sufficiently discriminating tie-breaker | `eventTime DESC, revision DESC, eventId DESC` |
| Missing data? | How are null timestamps, missing IDs, invalid versions handled? | Quarantine if `eventTime` is missing |
| Duplicate records? | Does a redelivered event count as two candidates? | Deduplicate by `eventId` |
| Deleted/updated records? | What do tombstones, updates, and stale versions mean? | Latest tombstone means the entity is deleted |
| Termination scope? | Fixed dataset or unbounded stream? | Snapshot at 10:00 or 5-minute window |
| Reproducibility | What metadata and rule versions must be kept? | `selectionPolicyVersion`, `snapshotId` |

A **first record** can be defined when the source has a clear order. A **last record** of an endless event stream does not exist as a final output unless bounded to an interval, snapshot, or completed window.

Convert vague requests like:

> Pick each customer's latest order.

into a verifiable contract:

> In snapshot S, select one order per `customerId` by `eventTime` descending, then `orderRevision` descending, and finally `eventId` descending. Route records missing `eventTime` to the error branch; replayed messages with the same `eventId` count as one event. If two distinct records share the same state revision with conflicting content, report a conflict instead of overwriting arbitrarily.

In some domains, breaking ties by `eventId` only ensures **determinism**; it does not assert that a larger ID truly occurred later. Document that boundary clearly.

## 3. Easily Confused Types of Order

### 3.1. Encounter Order: The Sequence Provided for Traversal

Java Collections do not share one universal ordering guarantee:

| Source | Ordering characteristic | Notes |
| --- | --- | --- |
| `ArrayList`, `List.of(...)` | Indexed element order | `get(0)` and `get(size-1)` are meaningful when non-empty |
| `LinkedHashSet` | Iterates in insertion order | Deduplicates via `equals/hashCode`; remove/reinsert can change order |
| `TreeSet` | Iterates per comparator | "First" follows sort order, not insertion order |
| `HashSet` | No guaranteed iteration order | Never infer a stable first element |
| `HashMap` | No guaranteed key/value order | Never treat `values().stream().findFirst()` as business selection |
| `LinkedHashMap` | Insertion order by default; optional access-order mode | Choose the right mode and avoid mutating during iteration |
| `PriorityQueue` | `peek()` returns highest-priority item | Iterator does not traverse in priority order |
| `Stream` from ordered source | Can preserve encounter order across many ops | `unordered()` and some sources drop order guarantees |

In the Java Stream API:

- `findFirst()` returns the first element **if the Stream has an encounter order**; if unordered, any element may be chosen.
- `findAny()` may return any element, especially in parallel runs.
- `limit(n)` on an ordered source takes the encounter-order prefix; on an unordered source, you cannot treat it as "the first n elements" in business terms.
- `sorted(comparator)` creates comparator order. On ordered streams, stable sorting preserves relative order of elements considered equal by the comparator; on unordered streams, that stability is not guaranteed.

**Do not equate `stream()` with event streaming.** Java `Stream` is an in-program traversal/processing API; it does not manage offsets, checkpoints, late events, or unbounded completion.

### 3.2. Temporal Orders: Event, Ingestion, and Processing Time

A pipeline typically sees at least three timestamps:

1. **Event time:** when the business event occurred. An event at 09:59 can arrive after an event at 10:05.
2. **Ingest/receive time:** when the system accepted it; depends on source, network latency, and where timestamps are stamped.
3. **Processing/decision time:** when a worker processes or acts on it; depends on load, retries, backpressure, and scheduling.

Calling `Instant.now()` inside `map()` does not prove an event just happened, and it changes on replay. To make "last received record" reproducible, you need **durably persisted** ingestion metadata together with a tie-breaker or reliable sequence number.

With `ZonedDateTime` or `LocalDateTime`, clarify timezones and repeated local hours during DST. Normalize real instants to `Instant` before comparing order whenever the source contract defines a unique instant.

### 3.3. Version and Log Position

`revision` can reflect entity mutation order more accurately than event time, **provided the source guarantees** monotonically increasing, unique version numbers within that entity key.

A message broker `offset` usually defines order only **within one partition**. Never compare offset 100 in partition A against offset 90 in partition B to claim A's event is newer in business time. Similarly, filenames, file modification times, and paginated query order do not create a global event order on their own.

## 4. Selecting First/Last on an Ordered List

On a `List` that already has a defined order and does not mutate during processing, positional first/last selection is simple:

~~~java
import java.util.List;
import java.util.Optional;

public class FirstLastExample {
    static <T> Optional<T> first(List<T> rows) {
        return rows.isEmpty()
            ? Optional.empty()
            : Optional.of(rows.get(0));
    }

    static <T> Optional<T> last(List<T> rows) {
        return rows.isEmpty()
            ? Optional.empty()
            : Optional.of(rows.get(rows.size() - 1));
    }

    public static void main(String[] args) {
        List<String> ids = List.of("a-2", "a-1", "a-3", "a-old");

        System.out.println(first(ids).orElse("none")); // a-2
        System.out.println(last(ids).orElse("none"));  // a-old
        System.out.println(ids.stream().findFirst().orElse("none")); // a-2
    }
}
~~~

These are **positional first and last in the list**. If the list is not sorted chronologically, they are not necessarily the earliest or latest in time.

When picking the "last" item of an arbitrary Stream, do not treat `reduce((a, b) -> b)` as a universal business contract, especially on unordered sources or parallel pipelines. If the source supports indexing, use position. If order is defined by business fields, use an explicit comparator and `max()`.

### 4.1. Selecting First/Last Seen per Key While Preserving Read Order

Suppose a `List<Event>` interleaves records from multiple customers, and we want each customer's **first appearance** and **last appearance** in list traversal order.

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

record Event(String eventId, String customerId) {}

List<Event> rows = List.of(
    new Event("a-2", "A"),
    new Event("b-1", "B"),
    new Event("a-1", "A"),
    new Event("a-3", "A")
);

Map<String, Event> firstSeen = new LinkedHashMap<>();
Map<String, Event> lastSeen = new LinkedHashMap<>();

for (Event event : rows) {
    firstSeen.putIfAbsent(event.customerId(), event);
    lastSeen.put(event.customerId(), event);
}

// firstSeen["A"] -> a-2; lastSeen["A"] -> a-3.
~~~

`putIfAbsent` retains the first item seen; `put` overwrites on each appearance, leaving the last item encountered. `LinkedHashMap` preserves first-appearance order of **keys when iterating results**, without implying that `lastSeen` entries are sorted by last update time.

If data arrives across multiple partitions with no published global order, "globally first/last seen" is underspecified for reliable implementation.

## 5. Selecting Earliest or Latest via Comparator

Instead of sorting everything and taking the first/last item, when only **one element** is needed, use `min(comparator)` or `max(comparator)`.

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Optional;

record Event(String eventId, Instant eventTime, long revision) {}

Comparator<Event> byEventTime =
    Comparator.comparing(Event::eventTime)
        .thenComparingLong(Event::revision)
        .thenComparing(Event::eventId);

Optional<Event> earliest = events.stream().min(byEventTime);
Optional<Event> latest = events.stream().max(byEventTime);
~~~

Here `events` denotes a program-supplied `List<Event>`. Effective rules:

- `max` prioritizes the greatest event time.
- On equal event times, higher `revision` wins.
- If both match, lexicographically larger `eventId` wins.

Ensure **`eventId` is unique and non-null** per contract. If the comparator returns 0 for two distinct records, `max()` can pick either—not fully deterministic when input order shifts.

### 5.1. Total Order and Tie-Breaking Rules

Distinguish:

- **Primary criterion key:** the field directly expressing the business requirement, e.g., `eventTime`.
- **Business-meaningful tie-breaker:** `revision`, status precedence, or sequence number from the same ordered source.
- **Technical tie-breaker:** unique `eventId`, forcing one deterministic winner when business criteria do not distinguish.

Picking the lexicographically largest ID ensures **determinism**, yet a larger ID does not inherently mean the event occurred later. If the contract demands "truly latest," add reliable ordering metadata or route tied records to an inspection branch.

A comparator suitable for unique selection should:

1. Compare consistently and transitively.
2. Handle all required fields or reject missing inputs before selection.
3. Distinguish remaining candidates or enforce a rule for indistinguishable candidates.
4. Be identical across every node and run.
5. Never depend on current wall-clock time or state that mutates mid-comparison.

### 5.2. Reversing and Null Placement

`Comparator.reversed()` reverses **every level**, including `nullsFirst/nullsLast` wrappers inside the reversed comparator. Specify null placement explicitly and test the resulting sort direction.

For an optional date field, consider two distinct policies:

- Records missing `eventTime` are **ineligible** to determine "latest": route to quarantine or REVIEW.
- Records missing `eventTime` are allowed yet placed after all timed records: wrap with `nullsLast` in the proper direction and justify why they are permitted.

In transactional pipelines, the first option is usually easier to audit. `null` does not mean epoch zero or "very old" unless the contract explicitly says so.

### 5.3. Select One Element or Sort Everything?

| Need | Implementation | Typical cost |
| --- | --- | --- |
| Pick one min/max from `n` items | `stream().min/max(comparator)` | O(n) time, minimal extra memory |
| Pick top k largest items | K-sized heap or appropriate top-k collector | O(n log k) time, O(k) memory |
| Sort all `n` items | `List.sort` or `stream().sorted` | O(n log n) time, appropriate buffer memory |
| Pick max for each of k keys | `toMap` with max merge, or `groupingBy` | O(n) average time, O(k) retained candidates |
| Pick first/last record by index | `get(0)`, `get(size-1)` | O(1) for `ArrayList`, varies by `List` implementation |

Complexities are reference models; actual cost depends on comparator work, key counts, data structures, I/O, and distributed execution. When only one latest record is needed, sorting millions of rows just to read the head is usually wasteful.

## 6. Complete Java 17 Example: Comparing Definitions on the Same Data

The example uses records with `eventTime`, `receivedAt`, and `revision`. All compared fields are assumed non-null, and `eventId` is unique in the sample set.

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.stream.Collectors;

public class SelectingRecordsExample {

    record Activity(
        String eventId,
        String customerId,
        Instant eventTime,
        Instant receivedAt,
        long revision
    ) {}

    // "Latest by event time".
    static final Comparator<Activity> BY_EVENT_TIME =
        Comparator.comparing(Activity::eventTime)
            .thenComparingLong(Activity::revision)
            .thenComparing(Activity::eventId);

    // "Received last" by recorded ingestion timestamp.
    static final Comparator<Activity> BY_RECEIVED_TIME =
        Comparator.comparing(Activity::receivedAt)
            .thenComparing(Activity::eventId);

    // "Highest state revision" (valid only if revision is guaranteed
    // monotonically increasing by the source per customerId).
    static final Comparator<Activity> BY_REVISION =
        Comparator.comparingLong(Activity::revision)
            .thenComparing(Activity::eventId);

    static Map<String, Activity> latestPerCustomer(
            List<Activity> rows) {
        return rows.stream()
            .collect(Collectors.toMap(
                Activity::customerId,
                Function.identity(),
                BinaryOperator.maxBy(BY_EVENT_TIME)
            ));
    }

    public static void main(String[] args) {
        List<Activity> rows = List.of(
            new Activity("a-2", "A",
                Instant.parse("2026-11-29T10:05:00Z"),
                Instant.parse("2026-11-29T10:06:00Z"), 2),
            new Activity("b-1", "B",
                Instant.parse("2026-11-29T10:02:00Z"),
                Instant.parse("2026-11-29T10:06:10Z"), 1),
            new Activity("a-1", "A",
                Instant.parse("2026-11-29T10:00:00Z"),
                Instant.parse("2026-11-29T10:07:00Z"), 1),
            new Activity("a-3", "A",
                Instant.parse("2026-11-29T10:05:00Z"),
                Instant.parse("2026-11-29T10:08:00Z"), 3),
            new Activity("a-old", "A",
                Instant.parse("2026-11-29T09:59:00Z"),
                Instant.parse("2026-11-29T10:09:00Z"), 0)
        );

        System.out.println(rows.get(0).eventId()); // a-2
        System.out.println(rows.get(rows.size() - 1).eventId());
        // a-old (last by read position)

        System.out.println(rows.stream()
            .min(BY_EVENT_TIME).orElseThrow().eventId());
        // a-old (earliest by eventTime)

        System.out.println(rows.stream()
            .max(BY_EVENT_TIME).orElseThrow().eventId());
        // a-3 (eventTime 10:05, wins tie via revision=3)

        System.out.println(rows.stream()
            .max(BY_RECEIVED_TIME).orElseThrow().eventId());
        // a-old (receivedAt 10:09)

        System.out.println(rows.stream()
            .max(BY_REVISION).orElseThrow().eventId());
        // a-3 (revision=3)

        Map<String, Activity> selected = latestPerCustomer(rows);
        System.out.println(selected.get("A").eventId()); // a-3
        System.out.println(selected.get("B").eventId()); // b-1
    }
}
~~~

In production, `latestPerCustomer` runs after **parse → normalize → validate → dedup**. If the source redelivers the same `eventId` with two different payloads, that is a data conflict to investigate rather than leaving it to an `eventId` comparator.

### 6.1. Why Per-Group Selection Does Not Require Grouping All Records

`Collectors.toMap(keyMapper, valueMapper, mergeFunction)` retains one value per key and invokes `mergeFunction` on new candidates. `BinaryOperator.maxBy(BY_EVENT_TIME)` retains the greatest record under the published order.

This avoids building `Map<String, List<Activity>>` and rescanning lists. Keep in mind:

- Ensure the comparator yields deterministic outcomes or resolves ties.
- Key cardinality can be huge; memory still grows with **unique customer count**.
- With `parallelStream()`, the merge operator must be properly associative. Selecting `max` under a fixed total order is mathematically sound, whereas selecting arbitrarily between elements deemed equal by the comparator can produce non-deterministic results if payloads differ.
- The returned `Map` makes no key-display order guarantee. Add an explicit sort step if an ordered report is needed.

### 6.2. Alternative: Sort Then Pick

On a small set, sorting can be readable:

~~~java
List<Activity> sorted = rows.stream()
    .sorted(BY_EVENT_TIME.reversed())
    .toList();

Activity latest = sorted.get(0);
~~~

If `rows` is empty, `get(0)` throws an exception; handle `Optional` or check size. Moreover, full sorting costs more than `max()` when only one item is needed. Use `sorted()` when **the entire ordered list**, ordered pagination, or multiple top entries are needed.

## 7. Selecting the Latest Record by State Revision

For **state transitions** of an order, event time order and version order can diverge. If a source emits update v3 and a delayed v2 arrives afterward, picking by "just arrived" overwrites newer state with stale data.

Suppose each order mutation has:

- `orderId` as entity key.
- `revision` monotonically increasing per `orderId`.
- `deleted` flagging deleted state.
- `eventId` identifying messages for deduplication.

We keep the **highest revision**; if the same revision arrives with conflicting contents, raise a conflict.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class LatestStateExample {
    record OrderUpdate(
        String orderId,
        long revision,
        boolean deleted,
        String status
    ) {}

    static OrderUpdate choose(OrderUpdate oldValue,
                              OrderUpdate incoming) {
        if (incoming.revision() > oldValue.revision()) {
            return incoming;
        }
        if (incoming.revision() < oldValue.revision()) {
            return oldValue;
        }
        if (!oldValue.equals(incoming)) {
            throw new IllegalStateException(
                "Conflicting updates for " + oldValue.orderId()
                + " revision " + oldValue.revision()
            );
        }
        return oldValue; // Same revision, identical payload: idempotent retry.
    }

    static Map<String, OrderUpdate> latest(List<OrderUpdate> rows) {
        Map<String, OrderUpdate> result = new HashMap<>();
        for (OrderUpdate row : rows) {
            Objects.requireNonNull(row.orderId(), "orderId");
            result.merge(row.orderId(), row,
                LatestStateExample::choose);
        }
        return result;
    }

    public static void main(String[] args) {
        List<OrderUpdate> rows = List.of(
            new OrderUpdate("o-1", 1, false, "CREATED"),
            new OrderUpdate("o-1", 3, true, "DELETED"),
            new OrderUpdate("o-1", 2, false, "PAID")
        );

        OrderUpdate state = latest(rows).get("o-1");
        System.out.println(state.revision()); // 3
        System.out.println(state.deleted());  // true
    }
}
~~~

**Crucial point:** to know current state, pick the latest update **before** filtering out `deleted=true` records. Filtering tombstones first and taking max afterward can accidentally resurrect a stale status while the entity was actually deleted.

The code above illustrates `status` as a string; production needs a state schema, update permissions, and valid-transition checks. In particular, matching revisions with differing payloads must be handled as data conflicts rather than silently picking by encounter order.

### 7.1. Business Events Differ from State Snapshots

In a payment system, multiple events are all valid and must be recorded: `PAYMENT_CREATED`, `PAYMENT_CAPTURED`, `PAYMENT_REFUNDED`. Picking **one latest record** to replace all historical events destroys accounting semantics.

Distinguish:

- **Event log:** retains every business event, typically for audit, replay, and computing deltas.
- **Latest-state projection:** current-state view derived from an event log or revisioned snapshots.
- **Latest-event query:** a query picking one most recent event by specific criteria.

Apply single-record selection only when the true goal is latest-state or latest-event; never substitute it for event aggregations with dedicated add/subtract semantics.

## 8. Handling Ties and Missing Keys

### 8.1. Equal Timestamps Are Common

Timestamps may be truncated to seconds or milliseconds. A customer can trigger multiple transactions within the same time unit; across multiple sources, clocks also vary in precision and skew.

If you write only:

~~~java
Comparator<Activity> byTime =
    Comparator.comparing(Activity::eventTime);
~~~

two records sharing `eventTime` compare equal. Depending on traversal and grouping, `max(byTime)` can return different winners. Publish a **stable tie-breaker** or return the tied candidate set for business resolution.

Suitable tie-breakers, depending on the contract:

| Tie-breaker | Precondition to use | Limitation |
| --- | --- | --- |
| `revision` | Monotonically increasing within the same entity | Not necessarily comparable across entities |
| `sourceSequence` | Same reliable ordered source/partition | Not directly comparable across partitions |
| `eventId` | Unique, stable | Ensures determinism, does not signify recency |
| `receivedAt` | Durably recorded at ingest with clock policy | Can reflect network lag rather than occurrence time |
| Line position | Bounded batch with committed, immutable order | Changing files/partitions alters result |

A rule picking "largest ID" must be documented as a **tie-breaking rule**, never labeled "event occurred later" without proof.

### 8.2. Null Keys and Contract Violations

Records missing `customerId`, `eventTime`, or `revision` must follow the source contract:

- **REJECTED** if a mandatory field is missing and ordering cannot be defined.
- **REVIEW** if timestamps/keys can be backfilled from a trusted source.
- **Default** only when business logic confirms its meaning, e.g., an event type lacking revision yet carrying a dedicated source sequence.

Never default `eventTime` to `Instant.now()`, as "latest" would change on every replay. Likewise, turning a `null` revision into 0 breaks ordering if 0 is already a valid revision.

### 8.3. Normalize Keys Before Grouping Selection

If `customerId` arrives from multiple sources with differing Unicode NFC/NFD forms or casing conventions, `Collectors.toMap(Activity::customerId,...)` can split one business customer into two groups. Publish and enforce a **canonical key** at the normalization boundary.

Never arbitrarily strip accents or lowercase every key, which can merge distinct identifiers. Selecting the latest record per group is only right when **group identity** is right too.

## 9. Batch: Pinning the Input Set and Reconciling Selection

When running batch over files, tables, or collections, fix the **input snapshot**. Reading a file still being written or paginating across a mutating table alters the candidate set across runs.

Reference flow:

~~~mermaid
flowchart TD
    A["Batch source: file / query / collection"] --> B["Pin snapshot and scope"]
    B --> C["Parse + validate + normalize key"]
    C --> D["Deduplicate per contract"]
    D --> E["Select by comparator + tie-break"]
    E --> F["Reconcile and write results"]
    F --> G["Commit batch progress"]
    C --> X["Quarantine + reason"]
~~~

In batch jobs with files or queries:

- Files need commit/manifest conventions; never infer business order from directory listing order.
- Queries need **`ORDER BY` with enough columns for deterministic order** if selecting by query order.
- When paginating, use a snapshot/boundary and unique pagination key so changing data causes no skips or duplicates.
- When selecting the latest record as of a point in time, specify an **as-of timestamp** or snapshot ID rather than vague "current data."
- On recomputation, retain the same `selectionPolicyVersion`, schema version, and source metadata.

### 9.1. SQL Approach

Given table `events(customer_id, event_id, event_time, revision, ...)`, to pick each customer's latest record by `event_time DESC`, `revision DESC`, `event_id DESC`, use a window function (in engines supporting `ROW_NUMBER`):

~~~sql
WITH ranked AS (
    SELECT e.*,
           ROW_NUMBER() OVER (
               PARTITION BY customer_id
               ORDER BY event_time DESC,
                        revision DESC,
                        event_id DESC
           ) AS rn
    FROM events e
    WHERE event_time IS NOT NULL
)
SELECT *
FROM ranked
WHERE rn = 1;
~~~

Filtering `event_time IS NOT NULL` is valid only if **published policy excludes/quarantines missing timestamps**; the SQL snippet illustrates selection only and does not route invalid rows to quarantine. `event_id` must be stable and unique within tie scopes to pick one deterministic row.

Common SQL mistakes:

- `SELECT ... LIMIT 1` without `ORDER BY`: result has no guarantee.
- `GROUP BY customer_id, MAX(event_time)` while selecting non-grouped columns unrelated to that exact max-timestamp row: can mix values across rows; join back or use a window function.
- Ordering only by `event_time DESC` when rows share timestamps: leaves ties non-deterministic.
- Using `ORDER BY` with `OFFSET` pagination on changing data: pages can duplicate or miss rows.

### 9.2. Select Latest Then Filter, or Filter Then Select?

Step order changes result meaning.

Suppose a product has two versions:

| Revision | Status | Price |
| ---: | --- | ---: |
| 4 | ACTIVE | 100 |
| 5 | DELETED | — |

- To know whether the **product is currently active**, select revision 5 first, then conclude the product is deleted.
- Filtering `status=ACTIVE` before picking the max revision finds revision 4 and "resurrects" a deleted product.
- If the question genuinely asks for the **latest ACTIVE version in history**, filtering ACTIVE before selecting is right.

Thus, the contract must clarify whether selection scans **full history** or a **filtered subset**.

## 10. Streaming: "Last" Is Meaningful Only Within a Scope

Event streams can run indefinitely. A record that is latest at 10:00 may be superseded at 10:01. There is no "permanent last record" on an active topic unless a valid termination signal exists.

Three common patterns:

1. **Latest-so-far:** retain the latest candidate seen up to now, updating/retracting as new events arrive.
2. **Latest within a window:** pick one record per key and time window, publishing when the window completes per watermark/allowed lateness.
3. **Current state by revision:** use state versions, accepting late events without letting stale revisions overwrite newer ones.

### 10.1. Per-Key State Updates

A streaming processor can store:

~~~text
state[customerId] = selected record + comparison key + policyVersion
~~~

Upon receiving a new candidate:

~~~text
if input is invalid:
    route to error or review branch
if state is absent:
    store candidate
else if comparator(input, state) > 0:
    replace state with input and emit update if needed
else if comparator(input, state) == 0 and payload conflicts:
    alert or quarantine per policy
else:
    keep current state
~~~

This is an **algorithmic outline**, not a framework-specific API for Kafka Streams, Flink, or Spark Structured Streaming. Frameworks differ in checkpoints, state stores, transactions, and changelog emission.

With `maxBy(eventTime)`, a late event with a smaller timestamp does not replace state, yet it may still matter for auditing or other aggregations. Do not confuse **not becoming latest** with **safe to drop silently**.

### 10.2. Watermarks and Allowed Lateness

Suppose selecting the last event by `eventTime` in 5-minute windows:

- `[10:00, 10:05)` is a half-open window, inclusive on the left and exclusive on the right.
- An event at 10:04:59 may reach a worker at 10:07.
- If the watermark has not crossed the window's completion threshold per policy, late events can still replace the candidate.
- Once the window closes, define a policy to **re-emit updates (retraction/upsert), route to a side output, or drop with metrics**.

A watermark is not an automatic timestamp provided by every source. It is an event-time progress signal in the processing engine with an explicit strategy and tolerance for late arrivals. Never deduce window completion from `Instant.now()` in Java.

For "latest-so-far" per customer on an unbounded stream, keyed state grows with customer count. Define **TTL, state cleanup, and recovery**. TTL also changes semantics: after state expires, a late old event could falsely become "latest" without solid version or window boundaries.

### 10.3. Partitions, Ordering, and Distributed Execution

In partitioned brokers, separate **intra-partition order** from **cross-partition order**. If all events for a `customerId` land in the same partition and the source guarantees partition order, log offset can indicate emission order within that scope. If partition keys change or partition count scales, re-evaluate that assumption.

To compute global max by timestamp, distributed systems can merge per-partition local maxima **when the comparator defines a consistent order with complete tie-breaking**. However, picking "last record by worker processing time" cannot be reproduced reliably because workers differ in scheduling and lag.

### 10.4. Checkpoints, Replay, and Idempotency

If the sink persists latest-state via `upsert`, use stable keys and guard against older revisions overwriting newer ones. An upsert relying solely on "whichever packet arrives last" can regress state on retries.

Conceptual conditional update:

~~~sql
UPDATE order_state
SET revision = :new_revision,
    status = :new_status
WHERE order_id = :order_id
  AND revision < :new_revision;
~~~

This SQL **illustrates updating an existing row only**. Production code must handle missing rows, same-revision duplicates, same-version payload conflicts, and write concurrency/transactions per DB capabilities—such as `INSERT ... ON CONFLICT ... DO UPDATE` with a version guard where supported.

Commit checkpoints/offsets only after corresponding writes are durable under the chosen guarantee. If replay regenerates the same update, the sink must be idempotent; if a newer version is already stored, replaying an older version must never overwrite it.

## 11. Handling Deletes, Updates, and Duplicates

### 11.1. Delete Records Remain Candidates

In CDC, deletes may be represented as **tombstones** or `DELETE` operations. Never strip all delete events before finding latest-state. A `DELETE` at the highest revision proves the entity **no longer exists**.

Depending on the source, a Kafka tombstone with `null` payload also drives log compaction differently from regular CDC change events. Understand the log contract rather than treating `null` payloads automatically as malformed records.

### 11.2. Duplicates, Retries, and Conflicts

An event can be redelivered due to at-least-once delivery or batch reruns. Rules:

- **Same `eventId` and same payload:** treat as an equivalent retry; make no extra change.
- **Same `eventId` with different payload:** integrity violation or conflicting data; log and investigate.
- **Different `eventId` with same entity revision:** logical duplicate or conflict; follow the revision contract.
- **Newer revision with older `eventTime`:** newer in state, not newer in event occurrence time. Do not conflate the two definitions.

Never call `distinct()` over the whole record when deduplicating by `eventId`: `distinct()` uses object-wide `equals/hashCode`, retaining two records with differing payloads and identical IDs that the contract considers a conflict.

### 11.3. Retroactive Event-Time Corrections

A source may emit timestamp corrections after reports have been computed. If "latest" uses `eventTime`, a correction can shift which candidate wins in either direction. Design correction handling for materialized views and trace `selectionPolicyVersion`.

Do not assume taking max at ingest guarantees every historical report stays accurate forever. If **backfills**, historical fixes, and contract updates happen, ensure the pipeline can recompute over a defined source set.

## 12. Correctness and Performance in DATA_PROCESSING Pipelines

### 12.1. Place Selection at the Right Stage

Reference processing chain:

~~~mermaid
flowchart LR
    A["Source: file / query / collection / event"] --> B["Parse and validate"]
    B --> C["Normalize ID + timestamp"]
    C --> D["Deduplicate / detect conflicts"]
    D --> E["Select first, last, latest"]
    E --> F["Filter / join / transform"]
    F --> G["Group / aggregate / sink"]
    E --> H["Metrics + lineage"]
    B --> X["Quarantine"]
    C --> X
    D --> X
~~~

Ordering varies by problem:

- For **latest valid record**, validate before selecting.
- For **current entity state** including `DELETE` events, select by revision first, then decide whether to keep or exclude.
- For **most recent transaction with `amount > 0`**, filtering `amount` beforehand is part of the definition.
- For **all transactions** contributing to revenue, selecting latest-event drops valid transactions; use single-record selection only for state/snapshots where needed.

Reordering filter and select without updating the business specification easily introduces subtle bugs.

### 12.2. Safety Under Parallel Execution

`parallelStream()` does not preserve global "first" or "last" when the source is unordered. For latest-by-comparator, `max` selection composes safely when:

1. Every worker runs the same comparator version.
2. The comparator has a consistent order and deterministic tie-breaker.
3. No side effects depend on traversal order.
4. Invalid or review-needed records are never dropped silently from metrics.

On distributed platforms, local maxima merge cleanly when the selection criterion is associative. Account for each framework's state storage and checkpoint semantics; the Java Stream API does not manage them.

### 12.3. Controlling Memory and Backpressure

Running `max` on an in-RAM `List` does not save the memory already holding that `List`. For large inputs, stream row by row from JDBC or line by line from files while updating a single retained candidate:

~~~text
candidate = null
for each row read:
    validate/normalize row
    if candidate is null or compare(row, candidate) > 0:
        candidate = row
return candidate
~~~

Per-key selection keeps one candidate per key, so memory scales with key count; under high cardinality, use a state store, sharding, disk spill, or database-side aggregation.

In streaming with a slow sink, bound in-flight records, buffers, retries, and lag. Even "one candidate per key" consumes significant state across millions of keys or multiple concurrent time windows.

## 13. Testing Definitions and Reconciling Selection

Testing must go beyond "some record was returned." Verify **the exact ordering semantics** under adversarial scenarios.

| Test case | Input / condition | Expectation |
| --- | --- | --- |
| Empty set | `List.of()` | Returns `Optional.empty()` or handles empty explicitly |
| Single record | Only `a-1` | First, last, min, and max all pick it |
| Encounter order | `[a-2, a-1, a-3, a-old]` | First = `a-2`, last = `a-old` |
| Event time differs from arrival | `a-old` arrives last with oldest `eventTime` | Latest event time never picks `a-old` |
| Timestamp tie | `a-2` and `a-3` both at 10:05 | Picks `a-3` when breaking ties by revision |
| Missing tie-breaker | Two distinct records sharing timestamp | Reject or apply published tie policy |
| Missing `eventTime` | Null | Quarantine/REVIEW per contract; never use `now()` |
| Duplicates | Same `eventId` redelivered | Never emits duplicate decisions or sink writes outside policy |
| Revision conflict | Same `orderId`/revision, differing payload | Conflict detected; never picks one arbitrarily |
| Active delete | v4 ACTIVE, v5 DELETE | Latest-state represents deleted |
| Out-of-order events | v3 arrives before v2 | State stays at v3 when selecting by revision |
| Multiple partitions | Differing offsets across partitions | Never compares offsets as global order |
| Multiple keys | A and B interleaved | Each key gets its right candidate |
| Multiple schema versions | Timestamps in seconds vs. milliseconds | Normalize to common unit before comparator |
| Database without `ORDER BY` | Query has only `LIMIT 1` | Never relied upon as deterministic result |
| Watermark and late event | Event belongs to closed window | Correction/side output per contract |
| Batch replay | Same snapshot + `policyVersion` | Identical selection results |
| Policy change | From `eventTime` to `revision` | Deliberate comparison and new version tag |

### 13.1. Invariants to Monitor

When selecting at most one element per key from a defined dataset:

\[
0 \le N_{\mathrm{selected}} \le N_{\mathrm{distinctKeys}} \le N_{\mathrm{validInput}}
\]

If every valid key has at least one candidate and none are filtered post-selection, then:

\[
N_{\mathrm{selected}} = N_{\mathrm{distinctKeys}}
\]

With `max(comparator)`, the core invariant is that no valid candidate in the same scope orders **greater than** the selected record. If tied records have conflicting payloads, enforce a dedicated conflict/tie policy.

Track:

- `input_records`, `invalid_records`, `duplicate_event_ids`, `conflicting_revisions`.
- `distinct_keys`, `selected_records`, `tie_count`, `missing_order_fields`.
- `late_events`, `state_updates`, `state_evictions`, `watermark_lag`.
- `replay_count`, `checkpoint_failures`, `sink_upsert_conflicts`.
- `schemaVersion`, `selectionPolicyVersion`, `snapshotId`, and source/partition.

Separate attempt-level metrics from unique logical event counts so retries do not inflate business stats.

## 14. Practice Exercises

### Scenario A: Most Recent Payment

An e-commerce marketplace has historical transaction files plus live broker events. Each record has `paymentId`, `customerId`, `eventTime`, `receivedAt`, `amount`, and `currency`. Late events and redelivered transactions occur.

Tasks:

1. Define **"each customer's most recent payment"** precisely using event time.
2. Design a tie-breaker when two payments share a timestamp and specify missing-timestamp handling.
3. Write a Java method selecting one record per `customerId` without sorting the entire dataset.
4. Ensure USD and EUR amounts are never mixed if downstream reporting aggregates selected amounts.
5. Design tests verifying invariance under input reordering and replay.

Hint: normalize schema, timestamps, and IDs first; deduplicate by `paymentId`; use `Collectors.toMap` with a max selector over a tie-broken comparator. If selecting "most recent successful payment," **filter successful status before selecting**, and publish rules for reversals or refunds on that transaction.

### Scenario B: Current Order State

A CDC source emits order updates in arrival order: revision 1 CREATED, revision 3 DELETED, revision 2 SHIPPED. Later, revision 3 may be redelivered on retry.

Tasks:

1. Select current state by `revision`, regardless of arrival order.
2. Explain why filtering out `DELETE` before selecting is wrong.
3. Design detection for same-revision duplicates versus same-revision conflicting payloads.
4. Write state to an idempotent/upsert sink; describe checkpointing if the process crashes after writing.
5. Build tests for out-of-order revisions, retries, and state-store recovery.

**Reference outcome:** final state is **DELETED, revision 3**. Late revision 2 must not resurrect the order. If two differing payloads arrive for revision 3, the processor must raise a conflict per contract.

### Scenario C: Last Event in a 5-Minute Window

A temperature stream emits readings per `deviceId`; select the latest reading by **event time** in each `[10:00,10:05)`, `[10:05,10:10)`, etc. window.

Describe how to define the `(deviceId, windowStart)` key, select max with `measurementId` tie-breaking, configure watermarks and allowed lateness, and handle events arriving after window publication. Distinguish **provisional emissions** from **finalized results**.

## 15. Pre-Deployment Checklist

- [ ] Defined the exact candidate set and selection scope: global, per-key, snapshot, or window.
- [ ] "First," "last," and "latest" specify sort field, direction, and business semantics.
- [ ] Included a stable tie-breaker or tie/conflict resolution policy.
- [ ] Specified handling for nulls, malformed schemas, mismatched timestamp units, and duplicate IDs.
- [ ] Distinguished `eventTime`, `receivedAt`, `processingTime`, and `revision`.
- [ ] No reliance on `HashMap`/`HashSet` iteration order or SQL queries lacking `ORDER BY`.
- [ ] Shared canonical keys and comparator across all workers; evaluated collisions and partitioning.
- [ ] Clarified whether selection happens before or after filters, tombstones, joins, and deduplication.
- [ ] Established snapshot, watermark, late-event, TTL/state, and replay policies for batch/streaming.
- [ ] Bounded sorting cost, per-key state, backpressure, and sink load.
- [ ] Tested ties, late arrivals, deletes/updates, and multi-partition outputs.
- [ ] Added reconciliation metrics, decision lineage, and `selectionPolicyVersion`.

**Conclusion:** "First record," "last record," and "latest record" are **three potentially distinct requirements**. In DATA_PROCESSING, accurate selection requires specifying source order or business criteria, tie-breakers, data scope, and behavior under late arrivals or updates/deletes. Java Collections and the Stream API provide `findFirst`, `min/max`, `Comparator`, and collectors to implement this, while batch and distributed streaming further demand snapshots, keyed state, watermarks, checkpoints, and idempotency so outputs remain both right and reproducible.
