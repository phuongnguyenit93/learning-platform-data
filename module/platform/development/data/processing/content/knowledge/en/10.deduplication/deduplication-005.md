# Using a Set or Map to Track Seen Keys

In a **DATA_PROCESSING** pipeline, an event can appear multiple times because a source redelivers it, a connection drops, a consumer restarts from an older checkpoint, a batch reruns, or data is merged from multiple sources. If every read appends another transaction, revenue, item counts, or alert counts can be **double-counted**. The foundational fix is to store the **keys of already-seen records**, then use those keys to decide whether a new record should be accepted, skipped, or routed to an inspection branch.

This lesson in the **Deduplication** chapter focuses on two Java Collections structures: **`Set<K>`** to know whether a key has appeared and **`Map<K,V>`** to both remember the key and hold information about the record/version to retain. They connect directly to the Stream API and the steps of normalization, filtering, transformation, grouping, joins, and aggregation; when scaling to batch, streaming, and distributed processing, you must add state bounds, arrival ordering, checkpoints, error handling, and result verification.

## 1. Before Using a Set or Map: What Does “Duplicate” Mean?

There is no single definition of duplication that fits all data. Several possibilities:

| Duplicate Type | Key or Criterion | Example | Common Action |
|---|---|---|---|
| **Redelivery of the same event** | Stable `source + eventId` | Broker redelivers `payment-123` | Skip redelivery once safely processed |
| **Same record within a snapshot** | Row key or combination of business fields | CSV file has two rows with the same `invoiceId` | Keep one, fail, or reconcile per contract |
| **Multiple versions of an entity** | `customerId` and `version` | Customer updated a second time | Select the right version by rule; do not treat every update as a duplicate |
| **Two records with equal content** | Normalized content or fingerprint | Two orders both worth 100 | **Insufficient** to conclude they are the same order |
| **Duplicates after splitting data** | Parent key and child element ID | One order has multiple line items | Deduplicate per line without dropping valid lines |
| **Duplicates within a window** | `(windowId, eventKey)` | An event sent twice in a 1-minute window | Remove duplicates within the defined time scope |

Answer at least four questions before implementing:

1. **Which key represents sameness?** `eventId`, business key, child record ID, or a composite key?
2. **What is the check scope?** Within a single page, a batch, each day, per window, per partition, or system-wide?
3. **Which record is kept when two keys match?** The first arrived, the latest by version, the one with the greatest business timestamp, or throw an error for conflicting content?
4. **Does “seen” mean safely processed?** Read into memory, transformed, written to sink, or committed along with a checkpoint?

**Distinguish two business behaviors:** *deduplication* removes copies of **the same event**; *latest-state selection* picks **the most recent state of the same entity**. Both can use a `Map`, yet they must not apply the same retention policy.

## 2. Example: Event Duplicates Differ From Order Updates

Suppose input data arrives in the following order:

| Delivery | source | eventId | orderId | version | amount | Notes |
|---:|---|---|---|---:|---:|---|
| 1 | A | evt-001 | O10 | 1 | 100 | First valid event |
| 2 | A | evt-001 | O10 | 1 | 100 | **Exact replay** of delivery 1 |
| 3 | A | evt-002 | O10 | 2 | 120 | **New update event**, must keep |
| 4 | A | evt-003 | O11 | 1 | 200 | Event for another order |
| 5 | B | evt-001 | O20 | 1 | 50 | Matching raw ID yet **different source**, potentially valid |
| 6 | A | evt-001 | O10 | 1 | 999 | **Same event key, different content**, needs investigation |

If the contract defines the event key as `(source, eventId)`:

- There are **4 distinct keys**.
- Delivery 2 is **1 exact replay**.
- Delivery 6 is **1 data conflict**: same key with a differing payload.
- Delivery 3 **is not a duplicate** of delivery 1 even though both share `orderId`, because it is a distinct event/version.

Using only `orderId` in a `Set` loses the update in delivery 3. Using only `eventId` treats source B's event in delivery 5 as a duplicate of source A. Keys must reflect the actual data contract; this example **assumes the event ID namespace is unique only within each source**.

### Reconciliation Invariant

If every input record belongs to exactly one of four categories—new valid, exact replay, key conflict, or invalid data:

```text
input_count
  = unique_count
  + identical_duplicate_count
  + conflicting_duplicate_count
  + invalid_count

6 = 4 + 1 + 1 + 0
```

This reconciliation holds only when the pipeline has explicit classification branches. A `filter` that keeps only the first record without recording a reason may yield the expected final row count while **hiding** duplicate keys carrying conflicting payloads.

## 3. How `Set` Works

`Set<K>` represents a collection of non-duplicate keys under the structure's equality rules. For `HashSet`, the key operation is:

```java
Set<String> seen = new HashSet<>();

boolean first = seen.add("evt-001");   // true: key not yet present
boolean again = seen.add("evt-001");   // false: key already present
```

The return value of `add` combines **checking and inserting the key** in a single call, convenient for sequential processing. On a regular `HashSet`, this is **not thread-safe**; choose a concurrent structure if multiple threads truly update concurrently.

### Common `Set` Implementations

| Structure | Duplicate Criterion | Characteristics | When Suitable |
|---|---|---|---|
| `HashSet<K>` | `equals/hashCode` | No iteration-order guarantee; `add/contains` typically O(1) average | Checking seen keys when iteration order does not matter |
| `LinkedHashSet<K>` | `equals/hashCode` | Preserves insertion order during iteration | Need unique key set and first-encountered order |
| `TreeSet<K>` | `Comparator` or `Comparable` | Keys kept sorted; operations typically O(log N) | Need ordered traversal with a tightly defined comparator |
| `ConcurrentHashMap.newKeySet()` | `equals/hashCode` | Thread-safe add/check across threads | Multiple threads sharing a key set within **one process** |

Complexity depends on implementation and hash distribution; `HashSet` does not guarantee worst-case O(1) in all situations. `TreeSet` deserves extra care: if the comparator returns `0` for two keys that differ under `equals` (for instance, case-insensitive comparison), the set **treats them as one key**. That may be intended, but it must be stated explicitly in the deduplication contract.

### Correctness of Java Keys

For `HashSet` and `HashMap`:

- If `a.equals(b)` is `true`, then **necessarily** `a.hashCode() == b.hashCode()`.
- Keys should be **immutable** for as long as they remain in the `Set`/`Map`. Mutating a field involved in hashing after insertion can break `contains` lookups.
- `HashSet` allows at most one `null` element. That is a technical capability, **not** a good policy for mandatory event IDs. `ConcurrentHashMap` disallows `null` keys and values.
- For composite keys, a Java `record` generally provides consistent `equals`/`hashCode` across all components.

Example combining source name and ID:

```java
record EventKey(String source, String eventId) {}

EventKey a = new EventKey("A", "evt-001");
EventKey b = new EventKey("A", "evt-001");
EventKey c = new EventKey("B", "evt-001");

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // false
```

The rules by which keys are normalized must also be defined upfront. For instance, are `" abc "` and `"abc"` the same ID? Are `"ABC"` and `"abc"` case-sensitive? Do **not** implicitly `trim`, lowercase, or strip accents when source-issued IDs carry distinguishing significance.

## 4. Java 17: Using `HashSet` to Keep the First Occurrence

Here is a standalone Java 17 example. It uses the key `(source,eventId)`, preserves the order of accepted input records, counts repeated keys, and does not turn `orderId` updates into duplicates.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class DeduplicateWithSet {
    record Event(
            String source,
            String eventId,
            String orderId,
            int version,
            long amountCents) {
        Event {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(orderId, "orderId");
            if (source.isBlank() || eventId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("IDs must be nonblank");
            }
        }
    }

    record EventKey(String source, String eventId) {}

    record Result(List<Event> unique, int duplicateKeyCount) {}

    static Result keepFirst(List<Event> input) {
        Set<EventKey> seen = new HashSet<>();
        List<Event> output = new ArrayList<>();
        int duplicateCount = 0;

        for (Event event : input) {
            EventKey key = new EventKey(event.source(), event.eventId());
            if (seen.add(key)) {
                output.add(event);
            } else {
                duplicateCount++;
            }
        }
        return new Result(List.copyOf(output), duplicateCount);
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
                new Event("A", "evt-001", "O10", 1, 100),
                new Event("A", "evt-001", "O10", 1, 100),
                new Event("A", "evt-002", "O10", 2, 120),
                new Event("A", "evt-003", "O11", 1, 200),
                new Event("B", "evt-001", "O20", 1, 50),
                new Event("A", "evt-001", "O10", 1, 999)
        );

        Result result = keepFirst(input);
        System.out.println("Input: " + input.size());
        System.out.println("Unique: " + result.unique().size());
        System.out.println("Repeated keys: " + result.duplicateKeyCount());
        result.unique().forEach(System.out::println);
    }
}
```

Counts output:

```text
Input: 6
Unique: 4
Repeated keys: 2
```

Here `duplicateKeyCount=2` includes **both** the identical repeat and the **conflicting** record sharing the key with a different amount. `Set` stores only “keys seen,” not payloads for comparison. Hence this example applies when the source guarantees **an event ID cannot change content**, or when an earlier stage already checks conflicts.

If a source can send two differing payloads with the same key, choose a conflict-monitoring/blocking mechanism; using a `Map` is usually more appropriate.

**Output order** in the example comes from the sequential loop and `ArrayList`, not from any ordering guarantee of `HashSet`. Do not rely directly on `HashSet` iteration order.

## 5. When to Use `Map` Instead of `Set`?

`Map<K,V>` stores keys alongside a **representative value**. It answers more questions than “seen before?”:

- Did the earlier record have the **same payload** or a different one?
- Which record is the **latest version**?
- **How many times** did the key appear?
- **When** was the record seen, for TTL expiration?
- Which **stage or checkpoint** has been processed?
- What state must be retained to decide replays?

| Need | Reference Structure | Notes |
|---|---|---|
| Only know whether key was seen | `Set<EventKey>` | Compact model, stores no payload |
| Keep first event | `LinkedHashMap<EventKey,Event>` | Preserves insertion order and original record |
| Select latest record by version | `Map<EntityKey,VersionedValue>` | Requires version-comparison and conflict rules |
| Count occurrences | `Map<Key,Long>` | Separates arrival attempts from unique events |
| Store state expiration time | `Map<Key,ExpiryMetadata>` | Requires cleanup mechanism and TTL rules |
| Share across multiple threads | `ConcurrentHashMap<K,V>` | Protects state only within one JVM; does not replace output transactions |

Storing full payloads in a `Map` uses more memory than storing keys alone. If only conflict detection is needed, you can store a sufficiently strong fingerprint plus metadata; hashes do not completely eliminate collisions and may lack full evidence for investigation.

## 6. Java 17: Using `Map` to Separate True Repeats From Key Conflicts

This standalone example redeclares `Event` and `EventKey` so you can copy it into `DeduplicateWithMap.java` and run it without depending on `DeduplicateWithSet` from Section 4.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class DeduplicateWithMap {
    record Event(
            String source,
            String eventId,
            String orderId,
            int version,
            long amountCents) {}

    record EventKey(String source, String eventId) {}

    record Conflict(EventKey key, Event first, Event conflicting) {}

    record AuditResult(
            List<Event> accepted,
            int identicalDuplicates,
            List<Conflict> conflicts) {}

    static AuditResult classify(List<Event> input) {
        Map<EventKey, Event> firstByKey = new LinkedHashMap<>();
        List<Conflict> conflicts = new ArrayList<>();
        int identicalCount = 0;

        for (Event event : input) {
            EventKey key = new EventKey(event.source(), event.eventId());

            Event first = firstByKey.putIfAbsent(key, event);
            if (first == null) {                 // New key
                continue;
            }
            if (first.equals(event)) {          // Exact replay
                identicalCount++;
            } else {                            // Same key, differing payload
                conflicts.add(new Conflict(key, first, event));
            }
        }
        return new AuditResult(
                List.copyOf(firstByKey.values()),
                identicalCount,
                List.copyOf(conflicts));
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
                new Event("A", "evt-001", "O10", 1, 100),
                new Event("A", "evt-001", "O10", 1, 100),
                new Event("A", "evt-002", "O10", 2, 120),
                new Event("A", "evt-003", "O11", 1, 200),
                new Event("B", "evt-001", "O20", 1, 50),
                new Event("A", "evt-001", "O10", 1, 999)
        );
        AuditResult result = classify(input);
        System.out.println("Accepted: " + result.accepted().size());
        System.out.println("Exact repeats: "
                + result.identicalDuplicates());
        System.out.println("Conflicts: " + result.conflicts().size());
    }
}
```

Result with the 6 events from Section 4:

```text
accepted.size()        = 4
identicalDuplicates    = 1
conflicts.size()       = 1
```

**Why use `LinkedHashMap`?** It preserves key insertion order so first records can be emitted in input order during sequential processing. However, distributed processing lacks an inherent global input order; “keep first arrived” may become nondeterministic across workers.

**API note:** `Map.putIfAbsent(key, value)` returns `null` either when the key is absent or when it currently maps to `null`. The example guarantees **never storing `null` values**; if `null` is allowed, check `containsKey` or adopt a different protocol. `LinkedHashMap` is not thread-safe, so never use this method to claim atomic behavior across multiple threads.

### Conflicts Must Be Resolved by Policy

For key `(A,evt-001)`, there are two payloads with differing amounts. Possible treatments:

1. **Fail/quarantine** the conflict, recording raw payloads and event ID for reconciliation with the source.
2. **Keep the first record** while raising a critical conflict flag; justified only if the first record is the contracted source of truth.
3. **Select the highest valid version** if this is genuinely a versioned stream with keys/versions defined for that purpose.
4. **Emit a data fix / compensating event** with a new identifier if the source intentionally issues an adjusting event.

Never default to `Map.put(key, event)` so later arrivals overwrite earlier ones. When arrival order shifts due to retries or partitioning, final state changes without anyone knowing why.

## 7. `Map` for Selecting Entity Versions: A Different Problem From Event Dedup

An order `O10` can have `OrderCreated`, `OrderPaid`, and `OrderCancelled`. They share `orderId` yet are **distinct events**. If the goal is building the **latest state of the order**, use a `Map` keyed by `orderId` and a versioning contract:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class LatestStateByMap {
    record OrderState(
            String orderId,
            long version,
            String status) {
        OrderState {
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(status);
            if (version < 0) {
                throw new IllegalArgumentException("Negative version");
            }
        }
    }

    static Map<String, OrderState> latestState(
            Iterable<OrderState> updates) {

        Map<String, OrderState> result = new HashMap<>();

        for (OrderState incoming : updates) {
            result.merge(incoming.orderId(), incoming, (old, next) -> {
                if (next.version() > old.version()) {
                    return next;
                }
                if (next.version() < old.version()) {
                    return old;
                }
                if (!next.equals(old)) {
                    throw new IllegalStateException(
                            "Conflicting payload for equal version: "
                            + old.orderId() + "/" + old.version());
                }
                return old;   // Replay with same version, same content.
            });
        }
        return result;
    }
}
```

If two updates share `orderId` with `version=3` yet have different statuses, the example **refuses to pick by arrival order**. It halts to require the source contract to resolve the conflict.

Points to note:

- Versions must support reliable comparisons; timestamps from skewed clocks may fail to represent true event order.
- If updates are **deltas** (“add 5”, “subtract 2”), you cannot pick just the highest-version record instead of applying the proper change sequence.
- If an event carries a deletion, define a tombstone or deleted status; never silently discard it.
- If `version=5` arrives before `version=3`, a full version-5 snapshot can remain intact; with deltas, missing 3 and 4 corrupts state.
- Tracking state by `orderId` does not automatically eliminate **event ID** duplicates; many systems need both layers.

## 8. Java Stream API: `distinct()` vs. `filter(seen::add)`

### `distinct()` Deduplicates by the Element Itself

```java
List<String> ids = List.of("E1", "E2", "E1", "E3");

List<String> unique = ids.stream()
        .distinct()
        .toList(); // [E1, E2, E3]
```

`Stream.distinct()` uses `equals`/`hashCode` of the input objects. Calling `events.stream().distinct()` on the `Event` record in Section 4 compares **every field of the record**, not just `source + eventId`. Thus a conflicting record with the same event ID and differing `amountCents` is **not** removed.

To deduplicate by key, perform explicit keyed dedup such as the `HashSet` loop in Section 4 or the `Map` approach in Section 6.

### Filter With an External `Set`

```java
Set<EventKey> seen = new HashSet<>();

List<Event> unique = events.stream()
        .filter(e -> seen.add(new EventKey(
                e.source(), e.eventId())))
        .toList();
```

This snippet works for a **single-run sequential stream**, with caveats:

- `seen.add(...)` mutates external state inside a `Predicate`, violating the Stream API's standard **stateless/non-interfering** assumptions.
- Never blindly switch to `parallelStream()`. `HashSet` is not thread-safe; even with a concurrent `Set`, which element is “first” under parallel execution can vary.
- Results depend on the `Set`'s usage history; reusing `seen` for another run can drop valid records.
- If the sink fails mid-way, a `Set` that already marked “seen” can lose records on retry unless rolled back/reinitialized with a checkpoint.

For auditable, recoverable pipelines, an explicit loop or a framework-managed stateful stage is easier to control. **`distinct()` does not solve end-to-end exactly-once writes to external systems.**

### Collecting Into a `Map`

In a finite batch, `Collectors.toMap` with a merge function can be used:

```java
Map<EventKey, Event> firstById = events.stream()
        .collect(java.util.stream.Collectors.toMap(
                e -> new EventKey(e.source(), e.eventId()),
                java.util.function.Function.identity(),
                (first, later) -> first,
                java.util.LinkedHashMap::new));
```

On an **ordered sequential stream**, this retains the first value per encounter order. It **does not** classify payload conflicts; and if consistent “first arrival” is needed across workers, order-based merge policies fail in distributed/parallel processing. Use rules based on stable versions/IDs or define ordering prior to selection.

## 9. Choosing Deduplication Keys Without Dropping Valid Data

### Event IDs vs. Business Keys

| Suggested Key | When Valid | Risk |
|---|---|---|
| `eventId` | Globally unique ID per source contract | ID collisions across sources |
| `(source,eventId)` | ID unique only within each source | Misses the same event arriving via two channels if sources do not share IDs |
| `orderId` | Selecting one representative per order | Drops updates, payments, cancellations |
| `(orderId,version)` | Selecting one record per order version | Distinct event types sharing a version need differentiation |
| `(orderId,lineId)` | Identifying an order line within a version | If lines are edited, add version or upsert policy |
| Payload hash | Detecting identical content | Two independent transactions with identical content; collisions and serialization differences |

For instance, two customers both buy the same book for 100 in the same second. Using `(sku,amount,second)` as a key can merge **two valid transactions**. Keys built from data values that can naturally repeat must be checked for business uniqueness.

### Null and Missing Values

`HashSet` accepts `null`, yet in event dedup, if `eventId` is missing and all such records receive a `null` key, unrelated records get collapsed into one. Recommended flow:

1. Parse and validate schema/version.
2. Verify `source`, `eventId`, and mandatory key components are present, non-null, correctly typed, and properly formatted.
3. Normalize keys **strictly per published rules**.
4. Route invalid keys to `QUARANTINE` or an error branch with reason codes.
5. Pass only records with validated keys to the `Set`/`Map`.

If a key contains email addresses or phone numbers, account for sensitive data, identifier changes, and normalization rules; avoid substituting them by default for system-issued event IDs.

### Splitting One Record Into Multiple Elements

If an order creates three line items, deduplicating by `orderId` **after splitting** keeps one line and loses two. You should:

- Deduplicate the parent event before splitting, **or**
- Assign durable IDs to each child element (e.g., `(orderId,orderVersion,lineId)`) and deduplicate by **child key**.

Verify whether child element order is stable. `lineIndex` is unsafe as a long-term ID if arrays can be reordered across redeliveries.

## 10. `Set`/`Map` Resources and State Bounds

Given `N` records and `U` retained unique keys:

- A single pass inserting into `HashSet`/`HashMap` takes roughly **O(N)** average time with a well-distributed hash.
- State memory grows roughly as **O(U)**, excluding payloads, buffers, collection internals, garbage collection, and auxiliary metadata.
- `LinkedHashMap` stores extra links for ordering; `TreeMap` uses tree nodes and key comparisons.

That is why **an in-memory `Set`/`Map` cannot hold every key of an unbounded stream** without eviction or external state storage. For example, one million unique keys at an observed cost of roughly **150 bytes/key** takes around **150 MB** just for the structures involved; this is an illustrative estimate, not a fixed JVM footprint.

### Approaches to Bounding Memory

| Approach | When Applied | Trade-Offs |
|---|---|---|
| Dedup within each batch/chunk | Key uniqueness needed only per chunk or already properly sorted/partitioned | Cross-chunk duplicates can be missed |
| Sort by key then drop adjacent duplicates | Finite batches; external sort when data exceeds RAM | Sort cost O(N log N), I/O, and temp disk |
| Store state in TTL-enabled store | Streaming needs finite memory horizon | Replays past TTL may be treated as new |
| Dedup via sink unique index/constraint | Durable per-key uniqueness required | I/O overhead, transaction/retention dependencies |
| Stable partitioning by key | Partition state across workers in distributed systems | Requires handling rebalances and checkpoints |
| Probabilistic structures like Bloom filters | False-positive probability acceptable for **suitable use cases** | Never use to silently drop critical transactions if data loss is unacceptable |

When only a **hint that a record may have appeared** is needed, a Bloom filter cuts lookups against durable storage. Because standard Bloom filters can report “seen” for unseen keys (false positives), never treat them as absolute proof to delete financial events.

### When Exceeding Budgets

When state exceeds RAM, disk, or time limits, pipelines should apply backpressure, spill to a capable state store, repartition, or fail explicitly—never randomly evict seen keys and continue claiming full dedup. If the policy uses TTL/eviction, outputs must be interpreted as **deduplicated within the declared horizon**.

## 11. Streaming: How Long to Track Seen Keys?

In continuous streaming, state retention must answer the **dedup horizon**—how long a key is considered already seen. For example:

```text
Dedup key:            (source, eventId)
Time basis:           event time or processing time
Retention:            24 hours per policy
Late-event handling:  side output / update / reject by threshold
Checkpoint:           persist state alongside input progress
```

Retry scenario:

```text
10:00  Receive E-100 -> write output -> record key in state
10:05  Receive E-100 again -> drop duplicate
Next day, TTL expired -> receive E-100 again
```

On the final arrival, once the key is evicted from state, the pipeline **cannot tell from the current `Set` alone** that this is an old event. Durable deduplication beyond TTL requires unique constraints, durable indexes, or sufficiently long key retention.

### Processing-Time TTL vs. Event-Time Retention

- **Processing-time TTL:** retains keys for a period since the worker updated state. Easier to implement in many systems, yet replaying historical data after state expiration may treat old events as new.
- **Event-time retention:** ties dedup scope to business timestamps and watermark progress. Must decide handling for late records, missing/unreliable timestamps, and when state cleanup is safe.
- **Window-scoped dedup:** the key is effectively `(windowId,eventKey)`; the same event key appearing in another window **may** be treated as new. Use only when business rules permit.

**Watermarks** merely indicate event-time progress per engine policy; they do not prove no older events remain. Purging state at watermarks trades completeness for resources. Allowed lateness and TTL must align: if state is purged before the late-arrival window closes, a redelivery can slip through.

### Windows and Aggregated Outputs

Suppose an order occurs at `10:00:58` and arrives at `10:01:12`. It belongs to window `[10:00,10:01)` under **event-time** aggregation. If redelivered at `10:03`, both copies must share the same ID and original event time to deduplicate properly.

Deduplicating only after adding into an aggregate lets duplicates inflate interim totals or require retractions. Usually deduplicate before aggregation **when the rule requires each event ID to count once**, while checkpointing state to prevent recounting after crashes.

## 12. Interruptions, Checkpoints, and Output Guarantees

An in-memory `Set` only answers “this current process has seen this key.” It neither ensures data was durably written nor survives restarts.

### Failure Sequence A: Lost Key While Sink Already Wrote

```text
Receive E-100
  -> write sink successfully
  -> worker crashes before committing checkpoint/state
Restart
  -> reread E-100 from old checkpoint
  -> state does not see E-100
  -> risk of writing sink a second time
```

An **idempotent unique-key/upsert sink** or coordinated source-state-sink transaction prevents duplicate writes. If the sink runs “add 100” every time it sees the event, retries double the addition.

### Failure Sequence B: Marked Seen Too Early

```text
Receive E-100
  -> add key to checkpointed state
  -> sink write fails
Restart
  -> key already exists so skip E-100
  -> valid output lost
```

Design a progress-confirmation protocol:

1. Receive record and extract key.
2. Check seen/committed status per policy.
3. Transform, filter, join, aggregate, and write output.
4. **Consider processing complete only** once outputs and dedup state/checkpoints are saved to match the required guarantee level.
5. On partial commit failure, replay must remain safe.

When the state store, sink, and source support coordinated transactions/checkpoints, stronger guarantees are achievable. When independent, the common design is **at-least-once delivery + idempotent sink**. Calling `Set.add` alone does not create exactly-once semantics.

### Selection Table by Goal

| Goal | Required Components |
|---|---|
| Avoid double counting in a single batch run | Keyed `Set`/`Map`, clear input scope, reconciliation |
| Safe batch restarts | Snapshots/offsets, idempotent writes, post-commit checkpoints |
| Streaming dedup for 24 hours | State store/TTL, watermarks if event-time, checkpoints, late/replay policies |
| Zero duplicate writes across restarts | Sink unique constraints or durable transaction/idempotency protocol |
| Pick final entity state | `Map` by entity ID + version and conflict rules |
| Verify zero data loss | Counts, audit/side outputs, retries, source-to-sink reconciliation |

## 13. Distributed Execution: A Local `Set` Is Not a Global `Set`

Suppose event `(A,evt-001)` lands on **worker 1**, and its copy lands on **worker 2**. If both workers maintain separate `HashSet`s, both see a new key and both can write outputs.

```text
Source event(A,evt-001)
              |
         load split
         /        \
     Worker 1    Worker 2
     seen={}     seen={}
     add -> OK   add -> OK    => both write, duplicated
```

One approach is **partitioning by a stable dedup key** so copies sharing a key reach one state owner, then checkpointing that state. Distributed systems still must handle rebalances, crashes, delays, and in-flight data. Another approach checks/writes keys in a shared store with atomic primitives or durable unique constraints.

### Scaling Hazards

- **Changing partition counts or hash strategies:** the same key can move to another worker; if state is not migrated/restored, dedup loses history.
- **Two workers briefly owning a key simultaneously:** use fencing/transactions or enforce exclusive partition ownership to prevent duplicate writes.
- **Inconsistent key definitions:** worker A lowercases `eventId` while worker B preserves case, yielding diverging results.
- **Differing TTLs across workers:** a copy may be dropped in one partition yet accepted in another.
- **Unsynchronized clocks:** event-time/expiry comparisons across machines fail if relying on unreliable clocks.
- **Joins multiplying outputs:** a deduplicated input record can still produce multiple rows after a 1–N join; do not count all of them as “duplicates” if the join contract permits them.

### How Far Does a Concurrent `Set` in One JVM Go?

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

Set<EventKey> sharedSeen = ConcurrentHashMap.newKeySet();

boolean first = sharedSeen.add(
        new EventKey("A", "evt-001"));
```

Operations on a concurrent `Set` identify the first thread to insert a key **within that process**. It does not prevent history loss across restarts, synchronize state across multiple JVMs, or turn **sink write + Set update** into a single transaction.

## 14. Where to Place Deduplication in a Pipeline

Example payment-event pipeline:

```mermaid
flowchart TD
    A[Read source and obtain offset] --> B[Parse, validate schema and ID]
    B -->|Invalid data or missing key| Q[Quarantine with reason]
    B -->|Valid| C[Normalize fields per contract]
    C --> D{Key seen?}
    D -->|No| E[Transform, filter, and join]
    D -->|Seen identically| F[Record duplicate metric/audit]
    D -->|Same key, different content| X[Conflict to investigate]
    E --> G[Group/aggregate by event time]
    G --> H[Write/commit main sink]
    Q --> I[Commit side output]
    X --> J[Commit conflict output]
    F --> K[Finalize redelivery per policy]
    H --> L[Checkpoint state and offset consistently]
    I --> L
    J --> L
    K --> L
```

This diagram shows logical flow; **checking keys before writing** is safe only when dedup state updates and sink writes coordinate with checkpoints or durable idempotency. Do not infer atomicity from arrows in a diagram.

Processing-order rules:

- **Validate keys before dedup:** so ID-less records do not collapse onto a single `null` key.
- **Normalize keys before dedup** when business rules define equivalence; never alter IDs arbitrarily by intuition.
- **Dedup before non-idempotent aggregations** to avoid double-counting the same event.
- **Dedup at the right parent or child grain** when using `flatMap`.
- **Dedup before/after joins by design:** drop source event duplicates before joins, yet do not delete valid rows produced by 1–N relationships.
- **Preserve source and error info:** do not erase duplicate/conflict trails so audits can still track how many times data arrived.

## 15. Measuring and Verifying Results

### Reference Metrics

| Metric | Role |
|---|---|
| `records_received_total` | Total records received |
| `records_valid_total` | Records with valid key/schema |
| `records_unique_total` | First-seen records within dedup horizon |
| `duplicate_identical_total` | Redeliveries with matching key and payload |
| `duplicate_conflict_total` | Occurrences with matching key yet conflicting data |
| `records_quarantined_total` | Missing/invalid keys or data errors |
| `dedup_state_entries` | Number of retained keys/values |
| `dedup_state_bytes` | Actual state footprint |
| `dedup_evictions_total` | Keys evicted per TTL/quota policy |
| `dedup_lookup_latency_seconds` | Key lookup latency |
| `replay_records_total` | Records reread during restarts/retries |
| `sink_idempotency_conflict_total` | Duplicate/conflict writes rejected or caught by sink |
| `checkpoint_age_seconds` | Checkpoint staleness and backlog risk |

Do not attach individual `eventId` or `orderId` values as metric labels due to high cardinality; use controlled logs/traces/audits to inspect specific keys. Distinguish counting **deliveries** from **unique keys**. One event may be read 5 times yet committed only once per contract.

### Minimal Test Suite

| Scenario | Input | Expected Outcome |
|---|---|---|
| Exact duplicate | Two events with same `source,eventId` and payload | Keep one; duplicate counter increments by 1 |
| Same key, different payload | Two events with same key yet different amount | Conflict detected, not silently overwritten |
| Different source, same `eventId` | `A/evt-001` and `B/evt-001` | Two keys if namespaced by source |
| Entity update | Same `orderId`, different event ID/version | Valid update not dropped |
| Missing/null key | Record lacking `eventId` | Quarantined; never merged arbitrarily with others |
| Differing case/whitespace | `ID-01` and `id-01` | Follows declared key-normalization policy |
| Duplicate across chunks | One in chunk 1, another in chunk 2 | Caught when dedup spans the entire batch |
| Replay after checkpoint | Source rereads already-committed record | No duplicate write at sink |
| Sink fails after marking seen | Output write failure | Record not lost upon retry |
| TTL expired | Duplicate appears past retention window | Matches horizon policy; never falsely claim infinite guarantee |
| Late event | Event time older than watermark | Routed to side output/update/drop per contract |
| Distributed execution | Two copies arrive at different partitions | Global/keyed dedup remains consistent |
| Hot key | One key with very high duplicate rate | Does not exhaust worker resources |
| Many unique keys | Cardinality grows rapidly | State size and eviction/backpressure stay bounded |
| Post-`flatMap` data | One parent contains multiple children | Valid children not dropped due to shared parent ID |

With a 6-record batch like the example, expected output is: **4 unique keys + 1 exact repeat + 1 conflict**. Verify beyond output row counts: compare payloads, reason codes, and durable storage state across every branch.

### Post-Failure State Verification

When interrupting workers at sensitive points, compare **final sink state** against **checkpoints/dedup state**. A test asserting only `Set.contains(key)==true` can miss that the sink never actually received the data. Test crashing after sink write before checkpointing, and after checkpointing before writing (if permitted by design), to prove idempotency/transactions work properly.

## 16. Common Implementation Pitfalls

1. **Over-broad keys:** deduplicating by `orderId` and dropping payment/cancellation/update events.
2. **Over-narrow keys:** `eventId` colliding across namespaces yet merged due to missing `source`.
3. **Treating matching content as sole uniqueness proof:** can collapse two independent valid transactions.
4. **Using `Set` without detecting key conflicts:** same ID with two amounts treated like a harmless repeat.
5. **Misunderstanding `equals/hashCode`:** mutable keys, missing components in records, `TreeSet` comparator merging wrong items.
6. **Mapping all missing keys to `null`:** multiple bad records collapse into one `HashSet` entry.
7. **Using `distinct()` across full records when business dedup keys on event key:** misses duplicates with altered metadata.
8. **Using `filter(seen::add)` in parallel streams:** side effects, thread races, unstable “first.”
9. **Keeping unbounded `Set`/`Map` in continuous streams:** state grows until RAM/checkpoints fail.
10. **Assuming TTL guarantees uniqueness forever:** post-eviction copies can slip through.
11. **Keeping only worker-local `Set`s:** misses copies on other partitions/workers.
12. **Marking seen before safely writing:** failures can drop uncommitted records.
13. **Assuming deduplicated input guarantees non-duplicated output:** joins, expansions, and sink retries can multiply rows.
14. **Picking “last” by unregulated arrival order:** retries and network timing change state across runs.
15. **Not reconciling duplicate/conflict/quarantine branches:** output counts look right while upstream errors go unnoticed.

## 17. Design Checklist for Using `Set` or `Map`

- [ ] Exact **key** and **duplication scope** defined; event dedup separated from entity latest-state selection.
- [ ] Checked for missing/null/malformed types and normalized keys per schema without corrupting keys.
- [ ] Selected policy for first-kept, highest-version, or conflict detection.
- [ ] Keys are immutable with valid `equals/hashCode`; if using sorted sets/maps, comparator matches equivalence semantics.
- [ ] Aware that `Set` stores only keys while `Map` can hold payloads/versions/TTL/audits with memory trade-offs.
- [ ] Aware for Java Stream API that `distinct()` compares full elements and `seen::add` carries side-effect caveats.
- [ ] Cardinality, memory, latency, backpressure, TTL, and limit-breach policies estimated.
- [ ] Batch pipelines have snapshot/chunk scope, reconciliation, and rerun handling.
- [ ] Streaming pipelines have dedup horizon, watermark/late-event rules, and state checkpoints tied to source progress.
- [ ] Distributed pipelines partition by key or use sufficiently strong shared stores, handling rebalances and worker failover.
- [ ] Idempotent sinks or appropriate transactions designed; never infer exactly-once from `Set`/`Map` alone.
- [ ] Metrics, logs/audits, and crash/retry/late/conflict test scenarios verify real outcomes.

**Key takeaway:** `Set` fits when you only need to ask **“have I seen this key?”**, whereas `Map` fits when you need to know **“which key was seen, with what content/version/status?”**. In `DATA_PROCESSING`, choosing `Set` or `Map` is only the first step: proper deduplication also requires **stable keys, clear retention scope, conflict rules, bounded state, and coordination across dedup, output writes, and checkpoints** so batch, streaming, and distributed pipelines never drop or double-count data.
