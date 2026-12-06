# Choosing Data Structures by Lookup or Update Operation

## 1. Data Structures Must Serve the Pipeline's Questions

In the **DATA_PROCESSING** module, learners design pipelines for reading, normalizing, filtering, transforming, grouping, joining, and aggregating using Java Collections and the Stream API, alongside batch, streaming, and distributed processing models. A practical reality is that the same dataset can serve vastly different operations:

- Look up an order by `(tenantId, orderId)`.
- Receive a new update for an order and **replace the old state**.
- Check whether an `eventId` has already appeared to avoid reprocessing.
- List orders whose due time falls before a given timestamp.
- Select the **10 highest-priority orders**.
- Buffer events waiting for workers when the sink is slower than the source.
- Aggregate total revenue by region, or join orders with a customer catalog.

If you use `ArrayList` for everything, looking up and updating by key can require scanning millions of elements. If you switch everything to `HashMap`, exact-key lookup becomes fast, yet it does not natively support **ordered range queries**, **top-K**, **FIFO**, or **deterministic output order**.

**Choosing a data structure means choosing how to organize state so critical operations have appropriate cost and semantics.** Decisions must be grounded in actual queries and updates, element counts, key types, RAM limits, worker counts, timing requirements, retries, and checkpoints. Never choose a structure simply because it has theoretical `O(1)` complexity.

### 1.1. Introductory Example

Suppose a service manages 1,000,000 active orders. Every second, it:

- Receives 5,000 status changes keyed by `orderId`.
- Looks up 10,000 specific orders by ID.
- Every 5 seconds, emits the 100 orders with the earliest due dates.
- Every minute, aggregates order values by region.

If you store a `List<Order>` and call `stream().filter(...)` to find an ID, each lookup can perform a linear scan over all orders. If you build a **HashMap index** on the primary key, ID lookups and updates are typically very cheap. However, emitting orders by due date still requires sorting or another **ordered index**.

Therefore, a practical design may combine **one primary state structure** with **one or more secondary indexes**. In return, every update must keep them consistent. Optimizing lookups by adding extra indexes generally **increases update cost and memory usage**.

## 2. Lock Down Four Factors Before Choosing

### 2.1. Record Grain and Keys

First, clarify what each element represents:

- A **current entity**, such as an order after selecting the authoritative revision.
- An **event**, such as an update carrying its own `eventId`.
- A **line item**, such as `(tenantId, orderId, lineNo)`.
- An **aggregated value**, such as `(region, windowId) -> (sum,count)`.

A "one row per order" state table can use `(tenantId, orderId)` as its key. However, a deduplication set keyed by `eventId` answers a different question. Two valid update events for the same order are **not** duplicates merely because they share the same `orderId`.

### 2.2. Read-to-Update Ratio

Workloads that are **read-heavy and write-light** often justify indexes or structural copies to accelerate queries. Workloads that are **update-heavy with few range queries** may favor a hash map over maintaining multiple ordered trees. Estimate:

- How many `lookup(key)` calls occur per second?
- How many `insert/upsert/delete(key)` calls occur per second?
- Are there `min/max`, `range`, `topK`, `prefix`, or pagination queries?
- Does the data need to be traversed in business order?
- Do records frequently modify **fields that participate in indexes**?

### 2.3. Lifetime and Resources

A batch job may retain all data until completion. An unbounded stream cannot keep every event ID and every window in RAM forever. You must decide retention, TTL, eviction, buffer sizing, disk spilling, state stores, and crash recovery.

### 2.4. Concurrency Model

A `HashMap` owned by a single worker has different safety guarantees than a `HashMap` updated by multiple threads. `ConcurrentHashMap` provides key-level concurrent operations, **not** multi-structure transactions. In distributed processing, a map inside one JVM is not automatically shared across machines. You must define ownership, partitioning, and checkpointing.

## 3. Map of Java Data Structure Choices

The table below lists **typical costs** for `n` elements. For hash tables, `O(1)` is the average/expected cost assuming well-distributed hashes, **not** a constant-time guarantee in every scenario.

| Structure | Primary Lookup/Read | Insert/Update/Delete | Suitable For | Unsuitable When |
| --- | --- | --- | --- | --- |
| `ArrayList<E>` | `get(index)`: `O(1)`; value search: `O(n)` | Append: amortized `O(1)`; mid-list insert/remove: `O(n)` | Bounded batches, sequential scans, indexed access | Frequent upserts by ID |
| `HashMap<K,V>` | `get(key)`: average `O(1)` | `put/remove`: average `O(1)` | Current state, primary-key lookup/join | Ordered or range queries by key |
| `HashSet<E>` | `contains`: average `O(1)` | `add/remove`: average `O(1)` | Membership checks, eventId sets | Storing payloads or resolving revisions |
| `TreeMap<K,V>` | `get`, `floorEntry`, `ceilingEntry`: `O(log n)` | `put/remove`: `O(log n)` | Key ranges, ascending iteration, min/max | Exact-key lookup only with heavy updates |
| `TreeSet<E>` | `contains`: `O(log n)` | `add/remove`: `O(log n)` | Ordered sets, finding adjacent elements | Retaining two records the comparator considers equal |
| `LinkedHashMap<K,V>` | `get`: average `O(1)`; ordered iteration | `put/remove`: average `O(1)` | Preserving insertion/access order, simple caches | Range queries on key values |
| `ArrayDeque<E>` | Peek head/tail: typically `O(1)` | Add/remove at both ends: amortized `O(1)` | Single-threaded queues/deques | Unsynchronized multi-thread sharing, middle search |
| `PriorityQueue<E>` | `peek`: `O(1)` | `offer/poll`: `O(log n)` | Retrieving best/worst element, top-K | Arbitrary lookup/modification by ID; full sorted iteration |
| `ArrayBlockingQueue<E>` | FIFO retrieval of queued items | `put/take` may block when full/empty | Bounded producer–consumer, backpressure | Durable storage or random-access lookup by key |
| `ConcurrentHashMap<K,V>` | Concurrent lookup by key | `compute/merge` for per-key updates | State shared across threads | Multi-key transactions or atomic global snapshots |

This table primarily describes core operations; real cost also depends on object size, GC, CPU caches, allocators, hash distribution, locking, I/O, and engine partitioning.

`LinkedList` is generally **not the default replacement** for `ArrayList`. It has `O(n)` indexed access and extra per-node object/pointer overhead. Mid-list insertion can be cheap if you already hold the exact node/iterator, yet **locating the insertion point still costs time**. For single-threaded queues, `ArrayDeque` typically offers better memory efficiency and cache locality.

## 4. Query Group 1: Exact-Key Lookup and Update

### 4.1. HashMap for Current State

When the dominant operations are "fetch order with key K" or "update order with key K," `HashMap<K,V>` is usually appropriate:

~~~java
record OrderKey(String tenantId, String orderId) {}
record OrderState(long revision, long amountDong) {}

Map<OrderKey, OrderState> state = new HashMap<>();
OrderKey key = new OrderKey("A", "DH01");

state.put(key, new OrderState(1, 100_000));
OrderState current = state.get(key); // Exact-key lookup.
~~~

In Java, a `record` automatically provides `equals` and `hashCode` based on **every component**. Thus `("A", "DH01")` and `("B", "DH01")` are distinct keys. Avoid concatenating components directly into a string key without explicit encoding: `("AB","C")` and `("A","BC")` both yield `"ABC"` under plain concatenation.

**Critical condition:** fields used to compute `equals/hashCode` must not mutate after inserting the key into the map. A mutable key object whose value changes may become unfindable in its old bucket. While a record's fields are final, if a record component points to a mutable object, you must still guard against mutating **identity-bearing contents**.

### 4.2. Updates and Revisions Are More Than `put`

When changes can arrive out of order, writing:

~~~java
state.put(key, incoming);
~~~

can allow a late revision 2 to overwrite an already stored revision 3. `HashMap` only provides **keyed access**—it does not know which business rule is valid. You need an update function with an explicit contract:

~~~java
static OrderState keepNewest(
        OrderState oldValue, OrderState incoming) {
    if (oldValue == null
            || incoming.revision() > oldValue.revision()) {
        return incoming;
    }
    if (incoming.revision() == oldValue.revision()
            && !incoming.equals(oldValue)) {
        throw new IllegalStateException("Revision conflict");
    }
    return oldValue;
}

state.merge(key, new OrderState(3, 130_000),
        (oldValue, incoming) -> keepNewest(oldValue, incoming));
~~~

In this example, `merge` runs on a sequential map and assumes identical revisions must have identical payloads. With multiple workers, you need a concurrent structure or a single owner per key; if also updating a **secondary index**, a single `ConcurrentHashMap.merge` is insufficient to protect both structures together.

### 4.3. HashSet for "Have I Seen It?"; Map for "What Did I See?"

`HashSet<String> seenEventIds` answers "has event E07 appeared yet?". However, when the same `eventId` arrives with a different payload, a set does not retain enough information to detect the conflict. When sources may violate ID reuse rules or require auditing, store `Map<EventId, PayloadFingerprint>` or authoritative source metadata.

Do not use an unbounded `HashSet` in streaming for deduplication. The key count grows with every event encountered; use appropriate retention and a state store, or a sink that is idempotent by source key.

### 4.4. When the State Table Exceeds RAM

With millions to billions of entities, a `HashMap` inside each worker can exceed heap or trigger heavy GC. If results must be durable and shared across processes, use a database with a **primary-key index**, a key-value store, or the engine's state backend. Choosing between **local memory** and **external storage** depends on lookup latency, durability, capacity, consistency, scalability, and operational cost.

"HashMap is faster than SQL" is not a universal conclusion: reading from RAM has less I/O overhead, but a database provides indexes, transactions, versioning, durability, and shared state across services that a standalone map does not.

## 5. Query Group 2: Range, Order, and Neighbor Queries

### 5.1. TreeMap for Range Queries

If the requirement is "find orders with `dueAt` before 09:00," you need access **ordered by due date**. `HashMap<OrderKey, Order>` forces a full scan of every order to check `dueAt`, whereas a `TreeMap<Instant,...>` can locate the relevant key range directly:

~~~java
NavigableMap<java.time.Instant, List<String>> dueIndex =
        new TreeMap<>();

var t0800 = java.time.Instant.parse("2026-12-01T08:00:00Z");
var t0830 = java.time.Instant.parse("2026-12-01T08:30:00Z");

dueIndex.put(t0800, new ArrayList<>(List.of("DH01")));
dueIndex.put(t0830, new ArrayList<>(List.of("DH02")));

var beforeNine = dueIndex.headMap(
        java.time.Instant.parse("2026-12-01T09:00:00Z"),
        false);
~~~

`headMap(cutoff,false)` returns a **view** of entries with keys strictly less than the cutoff, not an independent copy. If the backing map is mutated, the view changes; when publishing a snapshot, create a separate structure and guard consistency. When multiple orders share a timestamp key, the index must store a **set/list of IDs**, not a single value where `put` overwrites earlier orders at the same due time.

Range query cost generally consists of `O(log n)` to find the starting point plus iterating **k** returned entries; think of it as roughly `O(log n + k)`, plus bucket and inner-structure access costs.

### 5.2. TreeMap and TreeSet Have a "Comparator Equality" Trap

In ordered structures, two elements where `compare(a,b)==0` are usually treated as occupying the same key position. If you use a comparator comparing only `dueAt` in a `TreeSet<Order>`, two orders with the same due time may be treated as **one**, causing one order to be dropped from the set.

Add an authoritative **tie-breaker key**:

~~~java
Comparator<Order> byDueAndId =
        Comparator.comparing(Order::dueAt)
                  .thenComparing(Order::orderId);
~~~

This example assumes `Order` exposes those two accessors and `orderId` is unique within the set. In multi-tenant datasets, the tie-breaker should include `tenantId` and `orderId`. Never generate a random UUID on each read just to avoid ties, as that makes results non-reproducible.

### 5.3. Full Sort or Continuously Maintained Index?

If you **only emit one report at the end of the day**, keeping an `ArrayList` and running `sort` once can be simpler and save update overhead. If you **query the earliest due orders every second**, a `TreeMap` index updated incrementally on changes can cut read cost.

In return, whenever an order changes its due time, you must:

1. Remove the order's key from the **old** due-time bucket.
2. Delete the bucket if it becomes empty.
3. Update the primary order state.
4. Insert the order's key into the **new** due-time bucket.

Forgetting step 1 leaves the **stale index entry** alongside the new one. Queries may then return the same order twice or report its old due date even though the primary `HashMap` is up to date.

## 6. Query Group 3: Top-K, Extrema, and Priority Processing

### 6.1. PriorityQueue for the Highest-Priority Pending Item

`PriorityQueue` keeps the leading element according to a comparator, making it suitable for retrieving the best or worst item by a criterion. Key operations:

- `peek()`: inspect the highest-priority element, typically `O(1)`.
- `offer()` / `poll()`: insert/remove the head, `O(log n)`.
- Searching for or removing **an arbitrary item by ID** is typically `O(n)`, because the queue maintains no ID lookup index.
- `PriorityQueue`'s iterator **does not guarantee sorted order**, even though repeated `poll` calls extract items in priority order.

For example, finding the 3 highest-value orders in a snapshot:

~~~java
record Candidate(String orderId, long amountDong) {}

Comparator<Candidate> bestFirst =
        Comparator.comparingLong(Candidate::amountDong)
                .reversed()
                .thenComparing(Candidate::orderId);

int k = 3;
PriorityQueue<Candidate> worstFirst =
        new PriorityQueue<>(bestFirst.reversed());

for (Candidate item : candidates) {
    if (worstFirst.size() < k) {
        worstFirst.offer(item);
    } else if (bestFirst.compare(item, worstFirst.peek()) < 0) {
        worstFirst.poll();
        worstFirst.offer(item);
    }
}

List<Candidate> topK =
        worstFirst.stream().sorted(bestFirst).toList();
~~~

This assumes `candidates` is a valid collection without unresolved duplicates. With `n` candidates and small K, the heap uses `O(K)` auxiliary memory and roughly `O(n log K)` time to maintain candidates, rather than `O(n log n)` full sorting. This snippet applies strictly to **top-K selection over a bounded dataset**.

### 6.2. When Candidates Must Be Updated or Removed by ID

An order's `priority` can rise or fall in streaming. `PriorityQueue` does not automatically reposition a mutable element modified in place. You must **remove then re-add**, rebuild the heap, or use a structure combining an ID index with ordering; arbitrary `remove(Object)` can still cost `O(n)`.

Another option is a `TreeSet<OrderRank>` with a total deterministic comparator paired with a `Map<OrderKey, OrderRank>` to locate the old entry for removal. On update, remove the old rank first, then insert the new rank. This supports ID-based updates via the map and ordering via the set, at the cost of **keeping every record synchronized across two structures**.

## 7. Query Group 4: FIFO, LIFO, and Bounded Queues

If the question is "which record arrived first so a worker can pick it up first?", the primary structure is neither a map nor a tree, but a **queue/deque**.

- **FIFO:** `ArrayDeque.addLast` and `removeFirst` within a single thread, or `ArrayBlockingQueue.put/take` across threads.
- **LIFO:** `ArrayDeque.push/pop` when an algorithm requires a stack.
- **Deadline priority:** a priority queue instead of FIFO, provided the contract allows reordering work.
- **Durable queue:** a dedicated message broker/log when crash recovery, multi-process delivery, and acknowledgments are required.

If a source emits 1,000 events/sec and downstream processes 800 events/sec, backlog grows at **roughly 200 events/sec** under steady rates. An initially empty queue with capacity 2,000 fills in about `2000/200 = 10` seconds. A bounded queue applies **backpressure**; it does not make downstream faster.

With multiple workers, **dequeue order** differs from **completion order**. An earlier task may commit after a later task. If order updates require revision sequencing, partition by key, check versions, or use an appropriate serialization mechanism.

## 8. Combining Primary and Secondary Indexes: Complete Java 17 Example

The example below designs an **in-JVM current order state** store. Contract:

- Each order is keyed by `(tenantId, orderId)`, with monotonically increasing revisions per order.
- `HashMap<OrderKey, Current>` is the **in-memory source of truth** for current state, including tombstones.
- `TreeMap<Instant, TreeSet<OrderKey>>` is a **secondary index** to find active orders in ascending due-date order; orders sharing a due date are sorted by tenant and orderId.
- When `dueAt` changes or an order is deleted, the **old index entry must be removed before adding the new one**.
- A lower revision must not overwrite a higher revision; an identical revision with a differing payload is a conflict.
- The `Map` and `TreeMap` in this example are **not thread-safe** and must be called sequentially by a single worker; there are no database transactions, checkpoints, or crash durability.

~~~java
import java.math.BigInteger;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public final class DataStructureChoiceExample {
    private DataStructureChoiceExample() {}

    public record OrderKey(String tenantId, String orderId) {
        public OrderKey {
            if (tenantId == null || tenantId.isBlank()
                    || orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Blank order key");
            }
        }
    }

    public record Change(
            OrderKey key,
            long revision,
            Instant dueAt,
            String region,
            long amountDong,
            boolean deleted) {}

    public record Current(
            long revision,
            Instant dueAt,
            String region,
            long amountDong,
            boolean deleted) {}

    public record OrderView(
            OrderKey key,
            Instant dueAt,
            String region,
            long amountDong) {}

    public static final class Store {
        private static final Comparator<OrderKey> KEY_ORDER =
                Comparator.comparing(OrderKey::tenantId)
                          .thenComparing(OrderKey::orderId);

        // Primary index: lookup or update by entity key.
        private final Map<OrderKey, Current> current = new HashMap<>();

        // Secondary index: due-date range queries with stable ordering.
        private final NavigableMap<Instant, NavigableSet<OrderKey>> byDue =
                new TreeMap<>();

        private static Current checked(Change c) {
            Objects.requireNonNull(c, "change");
            Objects.requireNonNull(c.key(), "key");
            Objects.requireNonNull(c.dueAt(), "dueAt");

            if (c.revision() <= 0
                    || c.region() == null || c.region().isBlank()
                    || c.amountDong() < 0) {
                throw new IllegalArgumentException("Invalid change: " + c);
            }
            return new Current(
                    c.revision(), c.dueAt(), c.region(),
                    c.amountDong(), c.deleted());
        }

        private void removeIndex(OrderKey key, Current old) {
            if (old == null || old.deleted()) return;

            NavigableSet<OrderKey> keys = byDue.get(old.dueAt());
            if (keys == null || !keys.remove(key)) {
                throw new IllegalStateException(
                        "Missing old index for " + key);
            }
            if (keys.isEmpty()) {
                byDue.remove(old.dueAt());
            }
        }

        private void addIndex(OrderKey key, Current state) {
            if (state.deleted()) return;
            byDue.computeIfAbsent(
                    state.dueAt(),
                    unused -> new TreeSet<>(KEY_ORDER))
                    .add(key);
        }

        public void apply(Change change) {
            Current incoming = checked(change);
            OrderKey key = change.key();
            Current old = current.get(key);

            if (old != null) {
                if (incoming.revision() < old.revision()) {
                    return; // Late stale change.
                }
                if (incoming.revision() == old.revision()) {
                    if (!incoming.equals(old)) {
                        throw new IllegalStateException(
                                "Conflicting revision for " + key);
                    }
                    return; // Retry with identical payload.
                }
            }

            // Single JVM and single owner: update both indexes sequentially.
            removeIndex(key, old);
            current.put(key, incoming);
            addIndex(key, incoming);
        }

        public Optional<Current> find(OrderKey key) {
            return Optional.ofNullable(current.get(key));
        }

        // Exclusive upper bound, ordered by dueAt then tenantId/orderId.
        public List<OrderView> dueBefore(
                Instant exclusiveCutoff, int limit) {
            Objects.requireNonNull(exclusiveCutoff, "cutoff");
            if (limit < 0) {
                throw new IllegalArgumentException("Negative limit");
            }
            if (limit == 0) return List.of();

            List<OrderView> output = new ArrayList<>();
            for (var entry :
                    byDue.headMap(exclusiveCutoff, false).entrySet()) {
                for (OrderKey key : entry.getValue()) {
                    Current state = current.get(key);
                    if (state == null || state.deleted()
                            || !state.dueAt().equals(entry.getKey())) {
                        throw new IllegalStateException(
                                "Stale index for " + key);
                    }
                    output.add(new OrderView(
                            key, state.dueAt(), state.region(),
                            state.amountDong()));
                    if (output.size() == limit) {
                        return List.copyOf(output);
                    }
                }
            }
            return List.copyOf(output);
        }

        // Sum over active current state, excluding tombstones.
        public SortedMap<String, BigInteger> totalByRegion() {
            SortedMap<String, BigInteger> sums =
                    current.values().stream()
                    .filter(value -> !value.deleted())
                    .collect(Collectors.groupingBy(
                            Current::region,
                            TreeMap::new,
                            Collectors.reducing(
                                    BigInteger.ZERO,
                                    value -> BigInteger.valueOf(
                                            value.amountDong()),
                                    BigInteger::add)));
            return Collections.unmodifiableSortedMap(sums);
        }
    }

    public static void main(String[] args) {
        Store store = new Store();
        var a1 = new OrderKey("A", "DH01");
        var a2 = new OrderKey("A", "DH02");
        var a3 = new OrderKey("A", "DH03");
        var b1 = new OrderKey("B", "DH01");

        Instant t0030 = Instant.parse("2026-12-01T00:30:00Z");
        Instant t0100 = Instant.parse("2026-12-01T01:00:00Z");
        Instant t0200 = Instant.parse("2026-12-01T02:00:00Z");

        store.apply(new Change(a1, 1, t0200, "HCM", 100_000, false));
        store.apply(new Change(a2, 1, t0100, "HCM", 200_000, false));
        store.apply(new Change(b1, 1, t0100, "HN", 300_000, false));
        store.apply(new Change(a3, 1, t0100, "HCM", 50_000, false));

        // Change due date and amount: must update both primary and secondary indexes.
        store.apply(new Change(a1, 2, t0030, "HCM", 120_000, false));
        store.apply(new Change(a2, 2, t0100, "HCM", 200_000, true));

        // Older revision arriving later must not overwrite version 2.
        store.apply(new Change(a1, 1, t0200, "HCM", 100_000, false));

        System.out.println(store.find(a1).orElseThrow().revision());
        // 2

        System.out.println(store.dueBefore(t0200, 10).stream()
                .map(view -> view.key().tenantId() + "/"
                        + view.key().orderId()).toList());
        // [A/DH01, A/DH03, B/DH01]

        System.out.println(store.totalByRegion());
        // {HCM=170000, HN=300000}
    }
}
~~~

### 8.1. Why Use Both HashMap and TreeMap?

**Exact lookup by ID:** `current.get(key)` typically has near `O(1)` average cost.

**Listing orders due before cutoff:** `byDue.headMap(cutoff,false)` traverses only buckets within range; each bucket uses a `TreeSet<OrderKey>` to return deterministic ordering among same-due orders. Cost depends on the number of distinct due dates, returned record count, and maintaining sorted keys per bucket.

**Updating due date:** must remove the key's old position in `byDue` and add the new position. With `d` distinct due dates and bucket size `b`, tree costs generally involve `O(log d)` to locate the bucket and `O(log b)` for the set operation. A standalone `HashMap` avoids this secondary index overhead, yet every due-date query would have to scan all `n` orders.

**Order deletion:** tombstones remain in `current` so a deleted revision cannot be "resurrected" by a late older revision, while being excluded from `byDue` and active totals.

**Duplicates:** when key, revision, and payload match, `apply` leaves state unchanged; this is idempotent for that update. Lower revisions do not regress state, though they cannot replace pipeline-wide checkpointing/event deduplication.

### 8.2. Limitations and Production Improvements

The `apply` method in the example updates two structures **sequentially in RAM**. If a severe error occurs between removing and adding index entries, the secondary index may temporarily become inconsistent. If multiple threads call it concurrently, race conditions can occur. In production:

- Use a **single sequential owner** per partition/key, or a lock/transaction wrapping all related mutations; do not simply swap `HashMap` for `ConcurrentHashMap` and consider it done.
- For large state or durability requirements, use a database with **secondary indexes** and transactions, or an engine state backend with proper snapshots/checkpoints.
- If consistent snapshot reads are required alongside concurrent updates, synchronize reads or use immutable/MVCC versioning so readers never observe the primary map and secondary index at different points in time.
- If order counts grow very large, secondary indexes can consume substantial RAM; measure real memory cost, optimize bucket storage, or offload to external store indexes.
- The code lacks cleanup/TTL for tombstones; tombstone retention must align with the replay horizon for stale updates.

## 9. Algorithmic and Resource Trade-Offs

### 9.1. More Indexes Mean More Expensive Updates

Suppose every order has `Map<OrderKey,Current>`, an index by `dueAt`, an index by `region`, and an index by `priority`. A single update changing all three fields may need to **remove three old links and insert three new links**, check uniqueness constraints, and commit consistently.

More indexes accelerate diverse queries, yet they:

- Consume additional **references and memory**.
- Increase **write latency**.
- Increase the risk of **stale indexes** on partial failure.
- Increase state recovery and checkpointing costs.
- Increase complexity during schema or rule version changes.

Only build indexes for queries that are **frequent or critical enough** that read gains outweigh write and maintenance costs.

### 9.2. RAM Estimation Example

If you have 1,000,000 keys and **assuming you measured** each entry in a structure (including key/value and allocated overhead) at roughly **200 bytes**, the estimated footprint for that single structure is:

\[
1{,}000{,}000\times200
=200{,}000{,}000\ \mathrm{bytes}
\approx190.7\ \mathrm{MiB}
\]

This is an **illustrative assumption, not a universal size for a Java HashMap**. Real RAM depends on JVM object layout, compressed references, string sizes, field counts, capacity, load factor, shared objects, index count, and GC. If data is copied multiple times or sits in queues/buffers, total heap can be substantially higher.

Measure using representative data and set **key limits, byte limits, retention, and alert thresholds**, rather than treating an average per-entry number from documentation as a resource guarantee.

### 9.3. Cost on Paper vs Real Cost

Big-O describes growth with n, not absolute latency. Scanning a small `ArrayList` sequentially can outperform a `HashMap` for a few dozen elements due to cache locality, hashing overhead, and allocation. Conversely, performing thousands of ID lookups per second across a million orders makes scanning a List prohibitively slow.

Real-world conditions to measure:

- Collection size and the mix of `get/put/delete/range/topK` operations.
- Key distribution and hot key ratios (**hot key/skew**).
- Value sizes, allocation rates, and GC pressure.
- Locking/synchronization cost when threads share state.
- Sink I/O speed, network shuffle, and checkpoint storage.
- Data freshness and deterministic output ordering requirements.

Do not benchmark with a tiny input when production runs 10 million records across multiple workers. Do not use a `get`-only benchmark to choose the optimal structure for an `update`-heavy workload.

## 10. Batch, Streaming, and Distributed: Where to Choose Which Structure?

### 10.1. Bounded Batch

In batch processing, you can read into an `ArrayList` for chunked processing, use `HashMap` for hash joins, `Collectors.groupingBy` for grouping, and `sort` when emitting output. If only a single sorted output is needed at the end of the batch, maintaining a `TreeMap` throughout may be unnecessary overhead.

When data exceeds RAM, choices must account for **external sort**, key partitioning, spill to disk, and database indexes. `Stream.sorted()` may buffer many elements and does not provide bounded-memory streaming sort over unbounded sources.

In parallel batch processing, partition-local maps followed by a merge step can reduce contention. For additive aggregates like `(sum,count)`, branches can combine cleanly, though using `double` can introduce minor rounding differences across addition orders. For money, use integers or properly scaled `BigDecimal`.

### 10.2. Continuous Streaming

An unbounded stream cannot retain all events in a `List` or `HashSet` forever. Typically:

- Use a **keyed state store** for current state or bounded-retention deduplication.
- Use a **bounded queue** for pending work and backpressure.
- Use **(key, window) state** for event-time aggregations; close and evict according to watermarks and late-data policies.
- Use **bounded secondary indexes** when frequent range/top-K queries run over active state.
- Use **checkpoints paired with source offsets/positions** for recovery, not arbitrary snapshots of an in-memory map.

A TTL that is too short can allow replayed events past the TTL to be counted as new. A TTL that is too long bloats state. If an event updates an amount or region, subtract the old contribution before applying the new one rather than blindly adding.

### 10.3. Distributed Processing

In distributed systems, worker A's `HashMap` **does not share memory** with worker B. Data is typically partitioned by key so related updates route to the proper owner. If joining on `(tenantId, customerId)`, both sides must partition/lookup by the **same full composite key**; do not hash only `customerId` on one side.

Common strategies:

| Need | Viable Strategy | Correctness Condition |
| --- | --- | --- |
| Large hash join | Shuffle by key, build hash index on appropriate side | Consistent keys, control row multiplication during join |
| Small, read-heavy dimension | Broadcast lookup table | Consistent dimension snapshot across workers |
| Global top-K | Local top-K then merge candidates | Identical comparator and deterministic tie-breaker |
| Distributed GroupBy | Pre-aggregate by key then merge | Sound merge function without double counting |
| State update by ID | Partitioned keyed state with owner | Rebalancing migrates state and offsets consistently |
| Global range query | Range partitioning / global sort / external index | Do not confuse local order with global order |

**Hot keys:** if 70% of events belong to one customer or region, the partition holding that key can overload even while other workers remain idle. Adjusting partitioning or pre-aggregating can mitigate skew if the operation allows. Never salt an entity key without merging or properly sequencing updates for that entity.

## 11. Concurrency, Durability, and Commit Boundaries

### 11.1. ConcurrentHashMap Only Protects Per-Key Updates

For example, `ConcurrentHashMap.merge(key, delta, Long::sum)` can prevent lost updates on **a single key**. However, moving an order from HCM to HN requires subtracting from HCM and adding to HN. Two separate operations can be observed in an **inconsistent half-applied state**.

A secondary index introduces even more update points. When consistent snapshots or multi-key transactions are needed, use proper locking/ownership, transactions, MVCC, or the engine's consistent checkpointing mechanism. Do not extrapolate "thread-safe map" into "exactly-once pipeline."

### 11.2. An In-Memory Queue Is Not a Checkpoint

If a worker takes an event from `ArrayBlockingQueue` and crashes, the event does not automatically return to the queue. If the reader already committed the offset before the sink succeeded, data can be lost.

Distinguish clearly:

~~~text
read/enqueue event
    != apply state successfully
    != sink commit successfully
    != checkpoint position + state durably committed
~~~

Upon restart, the source may replay uncommitted events. Safe outcomes require **idempotent upserts**, version guards, deduplication, or proper transactions/checkpoints. Durability is a property of **state persistence and commit protocols**, not an inherent property of `HashMap`, `TreeMap`, or `PriorityQueue`.

### 11.3. Strategies to Prevent Multi-Index Inconsistency

For the primary + secondary index example:

1. **Single writer/owner per JVM:** simple, predictable ordering; requires locking or snapshotting for consistent reads.
2. **Locks guarding updates and reads:** supports in-process consistency at the cost of contention; still requires independent crash handling.
3. **Transactional database with secondary indexes:** appropriate when durability, multi-version reads, and multi-process access are required.
4. **Stream engine state backend:** can provide keyed state and consistent checkpoints within tool boundaries.
5. **Rebuilding indexes from primary state:** useful when secondary indexes are derived data, enabling safe recovery after failure. Must define rebuild timing and source version locking.

Some engines offer exactly-once checkpoints within specific state/connector boundaries; do not assume arbitrary external sinks receive the same guarantee automatically.

## 12. Correctness Testing and Performance Benchmarking

### 12.1. Functional Test Matrix

| Case | What to Verify |
| --- | --- |
| Lookup `OrderKey(A,DH01)` and `OrderKey(B,DH01)` | Tenants do not collide |
| Higher-revision update | Primary state updates properly, secondary index updates |
| Late lower revision | Does not overwrite newer value |
| Same revision and same payload | Does not alter state or duplicate index entries |
| Same revision, different payload | Detects conflict instead of picking arbitrarily |
| Change `dueAt` | Old key vanishes from old bucket and appears in new bucket |
| Tombstone/delete | Old entry gone from active index; deletion revision still recorded |
| Two orders with identical due date | Not merged/dropped; deterministic tie-breaker |
| Exclusive cutoff query | Order with `dueAt == cutoff` is excluded |
| `limit = 0` | Returns empty list |
| `limit < 0` | Rejected per contract |
| Region update | Region total reflects **new state**, does not re-add old amount |
| Shuffled state iteration order | Index query results still match defined ordering |
| Multiple workers | No race or dirty index under proper ownership protocol |
| Restart from checkpoint | No lost or duplicated committed results |
| Empty dataset | Empty lookup, empty top-K, empty range query |
| Scale to millions of items | Memory, GC, latency, and update rate stay within measured limits |

### 12.2. Two-Index Invariants

Let `M` be the primary state map and `I` be the due-date index. For the Section 8 example, verify:

1. **Every key with a non-deleted current record in M appears exactly once in I**, under the exact `dueAt` bucket.
2. **No deleted key or key absent from M** appears in I.
3. No empty buckets persist after removing their last element, if that is the memory management rule.
4. Within a bucket, keys are sorted by `(tenantId, orderId)`; the same `OrderKey` never appears twice.
5. `dueBefore(cutoff, limit)` results are sorted by due date then ID, and every element has a due date **strictly less than cutoff**.
6. Regional totals count only **non-deleted current state**, once per entity.
7. Identical sequences of authoritative changes under the same rule version yield equivalent final state after retries.
8. Inputs with conflicting revisions raise an error instead of silently corrupting the index.

### 12.3. Illustrative Java Test

~~~java
// Place inside a test method alongside DataStructureChoiceExample.
var store = new DataStructureChoiceExample.Store();
var key = new DataStructureChoiceExample.OrderKey("A", "DH01");
var oldDue = java.time.Instant.parse("2026-12-01T02:00:00Z");
var newDue = java.time.Instant.parse("2026-12-01T00:30:00Z");

store.apply(new DataStructureChoiceExample.Change(
        key, 1, oldDue, "HCM", 100_000, false));
store.apply(new DataStructureChoiceExample.Change(
        key, 2, newDue, "HCM", 120_000, false));
store.apply(new DataStructureChoiceExample.Change(
        key, 1, oldDue, "HCM", 100_000, false));

var allBeforeThree = store.dueBefore(
        java.time.Instant.parse("2026-12-01T03:00:00Z"), 10);
if (allBeforeThree.size() != 1
        || !allBeforeThree.get(0).dueAt().equals(newDue)
        || store.find(key).orElseThrow().revision() != 2) {
    throw new AssertionError("Stale or duplicated due index");
}

store.apply(new DataStructureChoiceExample.Change(
        key, 3, newDue, "HCM", 120_000, true));
if (!store.dueBefore(
        java.time.Instant.parse("2026-12-01T03:00:00Z"), 10).isEmpty()
        || !store.find(key).orElseThrow().deleted()) {
    throw new AssertionError("Tombstone did not clear active index");
}
~~~

This is an illustrative functional test and does not replace testing across execution schedules, crashes mid-update, checkpoints, and real databases. In production projects, add JUnit, property-based tests, datasets with thousands of keys sharing timestamps, and checks for schema or normalization rule changes.

### 12.4. Workload-Accurate Benchmarking

To benchmark which structure fits best, prepare at least:

- **Dataset:** element count, key string lengths, payload size, tenant count, and distribution skew.
- **Workload mix:** ratio of `get/upsert/delete/range/topK` and frequency of indexed-field mutations.
- **Environment:** heap, GC, thread count, partitions, warm-up, and JDK version.
- **Measurements:** p50/p95/p99 latency per operation type, throughput, steady-state RAM, GC pauses, allocation count, queue depth, and checkpoint cost.
- **Verification:** compare output against a trusted reference implementation before optimizing.

Java microbenchmarks should use a proper harness (such as JMH) for quantitative conclusions; never infer performance from a single `System.nanoTime()` measurement over a few elements. When optimizing a lookup, check whether **index updates** become the new bottleneck.

## 13. Practice Exercise: Choosing the Right Structure for Each Requirement

A shipping platform manages 500,000 active orders, 200,000 events/hour, and the following requirements:

- A: Fetch an order by `(tenantId, orderId)`.
- B: Receive a new version and replace old info; block older versions from overwriting.
- C: Display the 100 orders with the earliest due dates.
- D: Fetch the 10 highest-priority orders in an end-of-day report.
- E: Pass events from a reader to two workers within one JVM without unbounded RAM growth.
- F: Sum monetary totals by region and recover after a crash.

**Question 1.** For A and B, which structure? — **HashMap or keyed state store** by composite key. Application logic decides which version wins; the map does not enforce that automatically.

**Question 2.** For C, is `HashMap` enough? — You could scan the map and sort if queries are rare. If queried continuously and due-date updates are moderate, adding a **TreeMap keyed by dueAt** with ordered key sets is suitable. On update, remove the old index entry and add the new one.

**Question 3.** For D, must you sort all 500,000 orders? — **No**, when you only need top 10 over a bounded set: a K-element heap works. Use a comparator with a deterministic tie-breaker to handle boundary ties properly.

**Question 4.** For E, choose `ArrayDeque` or `ArrayBlockingQueue`? — With a reader and multiple worker threads sharing a queue, a bounded **ArrayBlockingQueue** provides safe producer–consumer coordination and backpressure. `ArrayDeque` is not thread-safe under unprotected concurrent access.

**Question 5.** For F, is `ConcurrentHashMap<Region, Long>` enough to guarantee safety after power loss? — **No**. It supports concurrent in-memory updates, but you still need **durable state/checkpoints**, proper source–sink commit ordering, and replay/idempotency mechanisms.

**Question 6.** As data grows, is adding every kind of index best? — **No**. Indexes speed up specific reads at the cost of RAM, write latency, and more consistency points. Maintain only indexes justified by measured needs.

**Question 7.** If a worker updates primary state and crashes before updating the due-date index, what happens? — **State and index diverge**. You need in-process locking/transactions, a store with atomic multi-index updates, or the ability to rebuild indexes from primary state and checkpoints.

**Question 8.** In a distributed system, does using the same `HashMap` class across workers mean they share state? — **No**. Each JVM has separate memory; you need key partitioning, a state backend/broker, and protocols for ownership handoff and checkpointing.

## 14. Data Structure Decision Checklist

Before finalizing a data structure, verify:

1. **What is the primary query?** Exact key lookup, ordered scan, range, top-K, queue, or aggregation?
2. **What is the scale and read/write ratio?** Small dataset, bounded batch, or continuous stream?
3. **Is the key correct and immutable?** Any missing tenant, bad normalization, or comparator lacking a tie-breaker?
4. **Are secondary indexes needed?** If so, how are updates and old-entry removals kept consistent?
5. **Is memory bounded?** What are the retention, TTL, eviction, spill, and state-growth alerts?
6. **Who owns the data?** One thread, multiple threads, or distributed workers?
7. **Is crash recovery needed?** How do RAM, durable state, checkpoints, and sink commits coordinate?
8. **Is it verifiable?** Are results accurate by key/grain and reconcilable across retries, worker counts, or batch re-chunking?

**Conclusion:** `ArrayList` fits storing and iterating an ordered batch, `HashMap`/`HashSet` fit key lookup and membership checks, `TreeMap`/`TreeSet` fit ordered and range queries, `PriorityQueue` fits extrema/top-K, and bounded queues regulate work flow. Yet in real pipelines, **picking the right data structure is not enough**: what decides success are key contracts, update costs, resource bounds, and consistency across state, checkpoints, and emitted output. When chosen around actual workloads and verified against invariants, Java Collections and Stream API pipelines across batch, streaming, and distributed processing remain both efficient and reliable.
