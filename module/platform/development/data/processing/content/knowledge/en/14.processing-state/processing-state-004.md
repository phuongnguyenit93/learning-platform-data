# Buffers, Hash Tables, and Queues in Data Processing

## 1. Why Do Pipelines Need to Hold State During Processing?

In the **DATA_PROCESSING** module, data is read from sources and flows through normalization, filtering, transformation, sorting, joining, grouping, and aggregation using Java Collections, the Stream API, or batch, streaming, and distributed engines. Not every step can finish the instant a single record arrives. Sometimes a pipeline must **buffer data temporarily**, **remember a seen key**, or **wait for processing resources**.

Consider an order-event ingestion service:

- The source emits events faster than the database can write; a **bounded queue** is needed to decouple read and write rates.
- Each order may be redelivered after a retry; a **hash table** keyed by `eventId` or business key is needed to recognize duplicates.
- The system wants to write 100 records in one batch instead of one by one; a **batch buffer** is needed to gather records before flushing.
- Revenue must be aggregated by `region`; a **keyed state table** is needed to store sums and counts before publishing results.
- If the service stops mid-run, in-RAM contents may be lost; **checkpointing, durable storage, and replay** mechanisms independent of those three structures are required.

These situations are related yet have **distinct responsibilities**. Using a single structure for every role commonly leads to RAM bloat, lost ordering, hard-to-control load, or duplicate results on restart.

This lesson focuses on three tools: **buffers**, **hash tables**, and **queues**. The goal is to select and coordinate them effectively, understand state lifetimes, and identify the conditions required for pipelines to remain correct under batch, streaming, and concurrent worker execution.

## 2. Comparing Buffers, Hash Tables, and Queues

| Structure | Core Question | Typical Operations | Representative Java Types | What It Does **Not** Guarantee Automatically |
| --- | --- | --- | --- | --- |
| **Buffer** | Which records are held temporarily before processing/forwarding? | Append, take batch, flush, release | `ArrayList`, `ByteBuffer`, I/O buffers | Does not automatically persist durably or deduplicate |
| **Hash Table** | What is the current state of **key K**? | `put`, `get`, `compute`, `remove` | `HashMap`, `ConcurrentHashMap` | Does not automatically provide business ordering, TTL, or transactions |
| **Queue** | Which work items are **waiting** to be processed? | `offer`, `put`, `poll`, `take` | `ArrayDeque`, `ArrayBlockingQueue` | Does not automatically prevent crash data loss or guarantee FIFO completion |

**Buffer** describes the role of temporary retention; **queue** describes the mechanism of handing off work in service order; **hash table** optimizes key-based lookup. An in-memory queue can act as a buffer between two stages, yet not every buffer has FIFO semantics and not every buffered item is a queued "job."

### 2.1. Example Processing Flow

~~~mermaid
flowchart LR
    S["Data source"] --> R["Read + validate schema"]
    R --> Q["Bounded queue"]
    Q --> W["Normalize / filter workers"]
    W --> H["Hash table: dedup, keyed state"]
    H --> B["Output batch buffer"]
    B --> K["Durable sink"]
    H -. "Consistent checkpoint" .-> C["State / checkpoint store"]
    K -. "Commit results" .-> C
~~~

This is a **functional diagram**, not a guarantee that arranging boxes in this order provides exactly-once semantics. Commit ordering between output data and source positions must be designed explicitly: never checkpoint "done" while corresponding records remain buffered without durable persistence.

## 3. Buffers: Batching Data to Lower Overhead and Smooth Bursts

A **buffer** holds data briefly before bulk processing or forwarding downstream.

Common purposes:

1. **Reduce I/O operations:** collect multiple records and write once.
2. **Block-oriented conversion:** read byte chunks, decode, and parse records that may span block boundaries.
3. **Short-term smoothing:** absorb brief spikes when downstream lags behind.
4. **Preparing transformations:** retain enough data for a computation step, such as a window subset.

### 3.1. Count-Based and Time-Based Flushing

A writer might flush whenever either threshold is reached:

- `maxBatchRecords = 100`: 100 records have accumulated.
- `maxWait = 200 ms`: the batch is not full yet, but a record has waited long enough.

You must balance **throughput**, **latency**, and **memory**. Large batches typically reduce per-row sink call cost, yet increase the amount of work that may need re-execution after a crash. Very small batches reduce latency, yet can generate excessive request overhead.

When parsing files byte-by-byte, a buffer may contain only **part of a CSV or JSON record**, so the parser must retain incomplete fragments across reads. Never assume every read block equals whole records.

### 3.2. Buffers Must Have Explicit Bounds

Suppose a buffer holds up to 5,000 records, averaging 2 KiB per parsed record. **Estimated payload capacity:**

\[
5{,}000\times2\ \mathrm{KiB}
=10{,}000\ \mathrm{KiB}\approx9.77\ \mathrm{MiB}
\]

This is **only an estimated payload size**, excluding Java object overhead, references, hash tables, backing arrays, strings, auxiliary buffers, and intermediate copies. In practice, profile memory/heap with representative data; bounding item count does not bound byte size if item sizes vary wildly.

Buffers need a full-buffer policy: **wait**, slow down the source, spill to managed disk, or reject data traceably per contract. Raising buffer sizes endlessly merely turns a "slow sink" issue into an "out of memory" crash.

### 3.3. Flush Is Not Commit

~~~text
accepted into buffer ≠ finished processing
transferred from buffer to sink ≠ durably committed
output committed ≠ source checkpoint persisted
~~~

If a writer appends 100 rows to an `ArrayList` and crashes before flushing, all 100 rows can be lost from RAM. If the source supports replay from a safely committed offset, the job can re-read and reprocess them. Conversely, if the pipeline acknowledged offsets past unflushed rows, data can be lost.

For transactional sinks, establish explicit flush, write confirmation, and checkpoint rules. For files, account for application buffer flushes, OS buffer flushes, file closing, atomic renames, or manifest commits according to durability targets. **Calling `flush()` does not automatically equate to committing a transaction or guaranteeing data reached durable storage.**

## 4. Hash Tables: Storing Per-Key State

A **hash table** provides fast key-based lookups in typical workloads. In Java, `HashMap<K,V>` uses `hashCode()` to bucket entries and `equals()` to determine key equality. Basic operations average roughly `O(1)` under good key distribution, though constant time is not guaranteed in every scenario or under adversarial collisions.

Three common pipeline uses:

| Task | Key K | Value V | What Must Be Guaranteed |
| --- | --- | --- | --- |
| **Redelivery dedup** | `eventId` | Payload / processed marker | Do not mix distinct event IDs; detect same-ID conflicts |
| **GroupBy / aggregation** | `(region, windowId)` | `(sum, count)` | Every contribution counted accurately per contract |
| **Join / enrichment** | `(tenantId, customerId)` | Customer reference | One key matches one active record for N:1 joins |

### 4.1. Proper Keys: Never Concatenate Strings Blindly

For example, `(tenantId, customerId)` should be modeled as a record:

~~~java
record CustomerKey(String tenantId, String customerId) {}

CustomerKey a = new CustomerKey("AB", "C");
CustomerKey b = new CustomerKey("A", "BC");
System.out.println(a.equals(b)); // false
~~~

Direct concatenation `tenantId + customerId` produces `"ABC"` for both cases, breaking lookups. Define composite keys with explicit types, per-component normalization rules, and immutable domains.

**Never use objects whose fields participating in `hashCode()/equals()` mutate after insertion into a `HashMap`.** The key may become unreachable in its original bucket. Java `record`s with immutable components are a solid choice; if a component references a mutable object, ensure the equality-defining contents remain unchanged.

### 4.2. `HashMap` Is Not for Unprotected Concurrent Updates

In a single thread:

~~~java
Map<String, Long> counts = new HashMap<>();

for (String region : List.of("HCM", "HN", "HCM")) {
    counts.merge(region, 1L, Long::sum);
}
// HCM=2, HN=1
~~~

This works when one thread owns the map without concurrent modification. **`HashMap` is not thread-safe**; concurrent updates from multiple workers can cause lost updates or undefined behavior. `Collections.synchronizedMap` protects only individual calls; multi-step "read then increment" sequences still need synchronization around the whole compound operation.

With concurrent workers, `ConcurrentHashMap.compute` or `merge` can update **atomically per key**:

~~~java
ConcurrentHashMap<String, Long> counts = new ConcurrentHashMap<>();
counts.merge("HCM", 1L, Math::addExact);
~~~

This is not a multi-key transaction. Moving an order from HCM to HN by subtracting and adding across two separate calls lets concurrent snapshot readers observe an **in-between state**. If consistent snapshots are required, coordinate synchronized reads/writes or use an engine's state store and checkpoints.

### 4.3. Key Bloat: Memory and State Lifetime

A map storing `eventId -> seen` without eviction grows with every event ever seen. In unbounded streaming, this is an architectural bug. Define:

- **Dedup scope:** full lifetime, 24 hours, an event-time window, or source retention duration?
- **TTL and cleanup:** when may a key be deleted? Is treating a post-TTL redelivery as new acceptable?
- **Key bounds:** maximum number of tenants, regions, devices, or window groups.
- **Checkpointing:** which state must persist durably so restarts do not treat old events as new?
- **Late data:** can late events affect expired windows or state?

In-RAM maps do not automatically enforce TTL; you need eviction policies or a TTL-capable state store. Evicting too early lets old events reappear; evicting too late exhausts the heap. Memory retention policy is therefore **part of the business and operational contract**, not merely a performance tweak.

## 5. Queues: Decoupling Source and Worker Rates

A **queue** manages work items waiting to be processed. In a FIFO queue, items entered first are dequeued first. However, **dequeue order** does not mean **completion order** when multiple workers are active.

| Java Structure | Characteristics | Use Case |
| --- | --- | --- |
| `ArrayDeque` | Single-threaded deque; not thread-safe, no fixed capacity contract | BFS or local queuing |
| `ArrayBlockingQueue` | FIFO queue with **fixed capacity**, blocks on full/empty | Single-JVM producer–consumer with backpressure |
| `LinkedBlockingQueue` | Linked queue; optional capacity, huge default capacity | Cross-thread handoff; must configure bounded |
| `ConcurrentLinkedQueue` | Non-blocking basic ops; no built-in backpressure | Load bounded externally requiring concurrent access |
| `PriorityBlockingQueue` | Dequeues by comparator priority, **not FIFO**; typically unbounded | Prioritized tasks with external capacity control |
| External broker | Durable queue/log depending on config and ack/offset protocol | Multi-process/multi-node workers, restart recovery |

**Never treat an in-RAM queue as proof of processing.** Once `take()` returns an item, it leaves the queue; if the worker dies before writing results, the item does not reappear on its own. Message brokers with ack/redelivery have different semantics, requiring explicit idempotency and acknowledgment timing.

### 5.1. Key Operations

~~~java
ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

queue.put("E01");             // Blocks if full.
boolean accepted = queue.offer("E02"); // Returns true if inserted.
String first = queue.take();  // Blocks if empty.
String next = queue.poll();   // Returns null if empty.
~~~

For source records, **`offer` returning false must not be treated as successful processing**. Dropping items under overload is acceptable only under an explicit, permitted lossy policy; for typical business transactions, **wait**, retry, or signal overload upstream.

You can use `offer(item, timeout, unit)` for bounded waits, monitor timeouts, and decide whether to retry or pause reading; avoid blocking indefinitely when graceful shutdown or worker failure detection is needed.

### 5.2. Bounded Queues Create Backpressure

Suppose a source produces 1,000 events/second on average while the sink processes 700 events/second. Without throttling, the backlog grows by roughly **300 events/second**. After 60 seconds, roughly **18,000 events** wait in backlog, assuming steady rates.

If an initially empty queue has capacity 2,000, this rate gap fills it in roughly:

\[
\frac{2{,}000}{1{,}000-700}\approx6.67\ \text{seconds}
\]

That is a **simple estimate** ignoring processing-time variance, bursts, or source fluctuations. A bounded queue **does not make the sink faster**: it caps RAM backlog and creates the signal for the source to slow down or pause safely.

If upstream keeps accepting data while dropping items due to a full queue, a performance bottleneck turns into **data loss**. For replayable sources, pause reading or hold read positions back from uncommitted work. For HTTP ingestion, return overload/throttling responses per protocol and retry policy.

### 5.3. FIFO Is Not Global Result Ordering

Two workers dequeue consecutive events E01 and E02. Processing E01 takes 200 ms, while E02 takes 10 ms. **E02 can write its result before E01**, even though E01 was dequeued first. If the business requires ordered state updates **per `orderId`**, you need:

- Key-based partitioning so updates for the same entity reach one sequential worker;
- Or authoritative version numbers, checking versions and rejecting stale updates;
- Or sink-side serialization/transactions per key.

Never assume a FIFO queue guarantees global FIFO output across multiple consumers.

## 6. Java 17 Example: Pairing a Bounded Queue with Hash-Table State

Illustrative problem: ingest a list of **parsed events**, each having `eventId`, `region`, and `amountCents`. An event may appear twice due to retries. The pipeline will:

1. Validate required fields and dedup by `eventId` in a sequential producer.
2. Enqueue valid events into an **`ArrayBlockingQueue` of capacity 3** using `put` so full queues never silently drop items.
3. Have two workers dequeue items and update a **`ConcurrentHashMap<String, Stats>`** by `region`.
4. Terminate input with a **Stop sentinel per worker**, wait for workers to finish, and publish the aggregated snapshot.

Calculations use `long` in uniform **cents**; `Math.addExact` catches overflow instead of wrapping silently.

~~~java
import java.util.*;
import java.util.concurrent.*;

public final class QueueAndHashStateExample {
    private QueueAndHashStateExample() {}

    public record Order(String eventId, String region, long amountCents) {}

    public record Stats(long sumCents, long count) {
        public Stats add(long amount) {
            return new Stats(
                    Math.addExact(sumCents, amount),
                    Math.addExact(count, 1L));
        }
    }

    private sealed interface Work permits Data, Stop {}
    private record Data(Order order) implements Work {}
    private enum Stop implements Work { END }

    private static void consume(
            BlockingQueue<Work> queue,
            ConcurrentHashMap<String, Stats> totals)
            throws InterruptedException {
        while (true) {
            Work item = queue.take();
            if (item instanceof Stop) return;

            Data data = (Data) item;
            Order order = data.order();
            totals.compute(order.region(), (key, prior) ->
                    (prior == null ? new Stats(0L, 0L) : prior)
                            .add(order.amountCents()));
        }
    }

    public static SortedMap<String, Stats> run(List<Order> source)
            throws InterruptedException, ExecutionException {
        Objects.requireNonNull(source, "source");

        final int workers = 2;
        BlockingQueue<Work> queue = new ArrayBlockingQueue<>(3);
        ConcurrentHashMap<String, Stats> totals =
                new ConcurrentHashMap<>();
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        List<Future<?>> futures = new ArrayList<>();
        Set<String> validRegions = Set.of("HCM", "HN");

        try {
            for (int i = 0; i < workers; i++) {
                futures.add(pool.submit(() -> {
                    try {
                        consume(queue, totals);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(
                                "Consumer interrupted", e);
                    }
                }));
            }

            // Producer runs sequentially: same ID/payload is a retry.
            Map<String, Order> seen = new HashMap<>();
            for (Order order : source) {
                Objects.requireNonNull(order, "order");
                if (order.eventId() == null || order.eventId().isBlank()
                        || !validRegions.contains(order.region())
                        || order.amountCents() < 0) {
                    throw new IllegalArgumentException(
                            "Invalid order: " + order);
                }

                Order earlier = seen.putIfAbsent(order.eventId(), order);
                if (earlier != null) {
                    if (!earlier.equals(order)) {
                        throw new IllegalArgumentException(
                                "Conflicting eventId: " + order.eventId());
                    }
                    continue; // Same ID and payload: redelivery.
                }
                queue.put(new Data(order)); // Backpressure when full.
            }

            for (int i = 0; i < workers; i++) {
                queue.put(Stop.END);
            }

            // Do not publish before all workers complete.
            for (Future<?> future : futures) {
                future.get();
            }
            return Collections.unmodifiableSortedMap(
                    new TreeMap<>(totals));
        } finally {
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Order> input = List.of(
                new Order("E01", "HCM", 10000),
                new Order("E02", "HCM", 20000),
                new Order("E03", "HN", 5000),
                new Order("E02", "HCM", 20000), // Identical retry.
                new Order("E04", "HN", 7000),
                new Order("E05", "HCM", 3000));

        SortedMap<String, Stats> result = run(input);
        result.forEach((region, stats) -> System.out.println(
                region + " -> sum=" + stats.sumCents()
                        + ", count=" + stats.count()));
    }
}
~~~

Expected output, regardless of which worker finishes first:

~~~text
HCM -> sum=33000, count=3
HN -> sum=12000, count=2
~~~

**Explaining the boundaries:**

- `HashMap<String, Order> seen` is accessed only by the **sequential producer**, making it suitable for holding event IDs within this illustrative run.
- `ArrayBlockingQueue` holds at most 3 pending items in the queue; workers may simultaneously hold dequeued items in flight, and `seen`/`totals` consume their own memory.
- `ConcurrentHashMap.compute` updates an immutable `Stats` **atomically per region**; two workers never lose a `count` increment on the same region.
- `Stop.END` is enqueued **once per worker** after data items, and `Future.get()` waits for completion before creating the final snapshot. This only **closes a finite stream**. A continuous streaming job needs dedicated shutdown and recovery protocols.
- When encountering the same `eventId` with a **different** payload, the producer throws rather than picking one arbitrarily. Real systems may need `revision` or dedicated update policies; never treat every event sharing an entity ID as a duplicate.

### 6.1. Limitations of the Example

This is an **in-JVM demonstration over finite input**. It lacks durable queues, retrying items after worker crashes, rollbacks, checkpoint persistence, acks, and sink transactions. On small valid inputs, workers complete; in real systems, if workers die while the producer blocks on `put`, the producer can hang. Monitor health, enforce timeouts/cancellations, propagate errors between producers and consumers, and publish/commit only after all items succeed.

Moreover, `seen` stores every eventId and payload; it is unsuitable for unbounded streams. Use dedup with appropriate **retention** and a recoverable state store. An in-RAM `ConcurrentHashMap` neither recovers across crashes nor makes total updates, sink writes, and source offset acks atomic.

### 6.2. Pairing a Batch Write Buffer with a Queue

After processing, workers may send normalized records to a writer stage. The writer buffers up to 100 rows in an `ArrayList` before flushing once. Yet a **write buffer** differs from a **work queue**:

- A queue holds **work not yet completed by workers**; items dequeued but not yet confirmed must still be tracked.
- A write buffer holds **data awaiting sink commit**; source progress may be acknowledged only once the sink achieves contracted durability.
- If multiple workers write to one `ArrayList`, synchronize access or use an output queue feeding a single writer owning the buffer; `ArrayList` is not thread-safe.

Separating these roles keeps ordering, retries, checkpoints, and backpressure clear.

## 7. Choosing Structures by Requirement

| Requirement | Viable Choice | Pitfall to Avoid |
| --- | --- | --- |
| Batch 500 rows before writing | `ArrayList`, byte buffer, or sink batch | Checkpointing before flush/commit |
| Store state per region code | `HashMap` or keyed state store | Unnormalized keys; unbounded key growth |
| Two threads passing work in one JVM | Bounded `ArrayBlockingQueue` | Unbounded queue causing OOM |
| Multiple workers summing by region | `ConcurrentHashMap.compute` | Unsynchronized shared `HashMap` |
| Multiple workers needing order per `orderId` | Key-based partition, single sequential handler per key | Trusting a global FIFO queue to preserve write order |
| Recover job after power loss | Durable broker / state store / checkpoints | Relying solely on in-RAM buffers/HashMaps |
| Deduplicate over 24 hours | Store by `eventId` with retention ≥ closed window | Early TTL eviction while claiming infinite dedup |
| Prioritize by deadline | Priority queue or comparator-based selector | Assuming priority queues stay FIFO |
| Many-to-one join with small reference table | Hash index on composite key with uniqueness check | `put` silently overwriting duplicate keys |
| Produce sorted end-of-period list | Sort finalized results, never `HashMap` iteration order | Treating map iteration order as business order |

A hash table offers fast lookups, yet cannot store all historical data when RAM is limited. A bounded queue applies backpressure, yet **cannot** slow external event generation if connectors keep accepting and acknowledging events. Limits must reach the true ingestion boundary.

## 8. Transient State vs. Durable State: Where Do Checkpoints Belong?

To behave accurately across failures, distinguish three categories of state:

1. **Transient in-flight state:** queued items, bytes in buffers, in-progress batches.
2. **Business/processing state:** dedup sets, per-key sums/counts, window contents, pending join records.
3. **Recovery state:** committed source checkpoints/offsets with matching state snapshots, logic versions, and sink commit records.

A system guaranteeing no data loss must be able to **replay uncommitted work**. A system preventing double-counting must ensure replays do not re-apply contributions: event-ID dedup, consistent state/checkpoints, idempotent sinks, or supported transactions.

~~~text
Source read up to offset 120
Queue holds items 116, 117, 118
Worker is processing 115
Sink committed only through 114
Durable checkpoint remains at next position 115
~~~

If a crash hits, recovering from 115 **re-reads 115–119**. That is the right behavior because uncommitted items were never confirmed complete. If the sink already wrote partially before the checkpoint updated, duplicate side effects must be prevented on replay.

Conversely, saving checkpoint 120 merely because the reader pulled rows through 119 **skips** items still sitting in queues/buffers and loses data. Resume points must never outrun outputs proven durably committed per contract.

### 8.1. Snapshot Consistency of State

In the code example, `totals` is read after all workers finish. If a dashboard reads `totals` while two workers are actively updating it, individual keys may be read from **different points in time**. `ConcurrentHashMap` protects per-key operations, yet does not provide an atomic snapshot of the **entire map**.

To checkpoint multi-key aggregates, align a consistent state snapshot with source positions: input keys, window states, dedup sets, and unflushed mutations. Streaming engines typically coordinate checkpoints across tasks; taking an ad-hoc map snapshot while workers run **is not enough** to claim accurate recovery.

## 9. How Batch, Streaming, and Distributed Systems Use These Structures

### 9.1. Bounded Batch

In batch jobs, buffers read/write chunks, queues distribute work among threads, and hash tables group/join. A file can be split into chunks where each worker builds a local `Map<Key, Aggregate>`, followed by merging maps by key.

When aggregate state is `(sum, count)` using exact arithmetic, merging is associative; changing batch sizes or worker counts yields the same totals **provided data is neither duplicated nor dropped**. With `double`, merge order can introduce rounding differences; set tolerances or use stable algorithms. If processing depends on order, parallel chunks need a corresponding sort/merge step.

At batch end, flush remaining items in buffers below the batch threshold. Never flush only upon hitting 100 rows, because the final batch might contain just 17 rows; forgetting them drops the tail.

### 9.2. Continuous Streaming

In streaming, event counts can be unbounded, so queues and state tables require **bounds or retention policies**. For `(key, timeWindow)` aggregations, keep sums/counts until watermarks and late-event rules allow closing the window. Retaining every historical window forever causes state to grow endlessly.

Events can arrive late or repeated; buffers do not resolve **event time**, watermarks do not stop duplicates, and FIFO queues do not define "happened-before." Separate arrival order, event timestamps, data versions, and window update policies.

If sources outpace downstream, backpressure must propagate to consumers/connectors; in Kafka, for example, adjust `poll`/pause behavior by design and commit offsets only once processing meets safety conditions. Specific log and broker systems have distinct retention, partitioning, and ack semantics; never generalize Java's in-memory queues onto every broker.

### 9.3. Distributed Processing

In distributed systems, each machine has separate RAM. A `HashMap` on worker A is invisible to worker B; an in-JVM `ArrayBlockingQueue` is not shared across machines. Consistent state and work require **key partitioning, network shuffles, partition ownership management, and checkpointing**.

Example computing regional revenue:

1. Choose `region` (or another appropriate partition key) so related contributions reach the right state.
2. Each worker maintains a slice of aggregate maps and bounded internal queues.
3. If global results are required, merge states with valid associative functions.
4. On worker scaling, **transfer ownership and state alongside source positions**; never allow old and new workers to update the same key simultaneously without fencing/versioning.
5. Under skewed distributions (`skew`), a massive hot key can saturate one worker while others sit idle.

Local pre-aggregation can cut network traffic when the aggregation permits combining, provided **dedup, state transitions, and uniqueness** still obey the contract. Distributed state does not become consistent merely because all workers share the same Java classes.

## 10. Capacity, Throughput, and Operational Monitoring

Do not watch only CPU; measure both arrival and processing rates:

| Metric | Meaning |
| --- | --- |
| `input_rate` | Records or bytes entering from sources per second |
| `processed_rate` | Records completing processing per second |
| `queue_depth` / `queue_capacity` | Queued items and utilization ratio |
| `queue_wait_time` | Time an event waits before a worker picks it up |
| `worker_busy_ratio` | Worker utilization, helping spot slow downstream dependencies |
| `buffer_records` / `buffer_bytes` | Rows/bytes held before flush |
| `flush_latency` / `flush_failure_count` | Latency and errors during batch writes |
| `state_key_count` / `state_size_bytes` | Key count and keyed state memory |
| `dedup_hit_count` / `state_eviction_count` | Recognized duplicates and evicted state |
| `checkpoint_age` / `checkpoint_duration` | Lag and cost of committing state checkpoints |
| `source_lag` | Committed read progress relative to source; per partition as needed |
| `quarantine_count` / `retry_count` | Bad records and retry frequency |

**A persistently nearly-full queue** usually signals downstream cannot keep up—not that the system is "using RAM efficiently." If `state_key_count` keeps climbing when active windows should be bounded, TTL/eviction may be missing. Growing `checkpoint_age` increases how much data must be replayed after a crash.

Size capacity against multiple scenarios: normal load, short bursts, partially slow sinks, completely stalled sinks, and post-outage catch-up rates. Increase queue sizes only after understanding full-queue behavior and real RAM limits.

## 11. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using unbounded queues because "load is unknown" | Heap grows until OOM when downstream slows | Bounded queues and backpressure |
| Committing offsets as soon as items are enqueued | Crash loses uncommitted in-flight items | Tie checkpoints to committed outputs/state |
| Worker pops item then dies, assuming RAM queue redelivers | Work in RAM queue is lost | Durable broker or source replay |
| Sharing one `HashMap` across multiple workers | Races, lost updates | Per-key state ownership or concurrent structure |
| Using `get` then `put` to increment concurrent counters | Two workers read same old value and overwrite | `compute`/`merge`/atomic per-key update |
| Treating HashMap iteration order as business order | Output ordering shifts across runs | Explicitly sort keys or use ordered structures |
| Dedup map with no TTL/retention | Unbounded state growth | Define dedup horizon and eviction |
| TTL shorter than retry horizon | Old events recounted as new | Align retention, replay, and idempotent sinks |
| Buffer flushes only when batch is full | Final partial batch lost or stuck indefinitely | Flush on batch end or timeout |
| Changing worker count without migrating state/checkpoints | Lost or duplicated contributions on rebalance | Transfer ownership with fencing/checkpoints |
| Treating lookup timeout as "not found" | Corrupts enrichment and data quality | Distinguish technical errors from missing keys |
| Reusing one metric number across mixed keys/groups | Confuses observation units or conflates groups | Lock down grain, keys, and aggregate rules |

## 12. Testing Individual Structures and the Whole Pipeline

### 12.1. Test Matrix

| Scenario | Expectation |
| --- | --- |
| Buffer not full when batch ends | Remaining items still flush |
| Very large record enters buffer | Byte limit respected or explicit handling triggered |
| Bounded queue is full | Producer waits or signals overload safely; **never drops silently** |
| Queue is empty | Consumer waits or times out per policy |
| Two workers dequeue FIFO yet finish out of order | Never assume write order matches dequeue order |
| Two workers update same region | Totals and counts match with no lost updates |
| Composite keys `(AB,C)` and `(A,BC)` | No collision when modeled with a record |
| Duplicate `eventId` with identical payload | Contribution counted only once |
| Duplicate `eventId` with differing payload | Conflict detected, not picked randomly |
| State map spans multiple windows | TTL/retention operates per contract |
| Restart while items sit in queue | Re-read from checkpoint without loss or duplication |
| Sink wrote, checkpoint not saved | Replay produces no duplicate side effects |
| Prolonged slow sink | Backpressure propagates upstream; RAM stays bounded |
| Partition reassigned between workers | State/key ownership remains consistent |
| Changing batch size or worker count | Equivalent results by business key |
| Quarantined rows | Counted and traced, never silently skipped |

### 12.2. Reconciliation Invariants

For the Java example in section 6:

\[
N_{\text{physical}}=6,\qquad
N_{\text{unique events}}=5
\]

\[
N_{\text{aggregated}}=
N_{\text{HCM}}+N_{\text{HN}}=3+2=5
\]

\[
S_{\text{aggregated}}=
33{,}000+12{,}000=45{,}000\ \text{cents}
\]

Check **both counts and sums**, never just one. If a zero-amount event is applied twice, the sum stays unchanged while the count becomes wrong. When invalid data exists, invariants must include quarantined or rejected counts rather than silently omitting them.

Key operational invariants:

1. **Queues stay within configured capacity**; full/empty handling behaves predictably.
2. **Checkpoints never advance ahead of committed data** under the source–sink contract.
3. **No valid event is silently dropped** when buffers/queues fill.
4. **Every aggregation key has an explicit ownership and update policy.**
5. **Identical inputs, rule versions, and dedup scopes** yield equivalent results across retries.
6. **State never grows unboundedly** when business windows/retention are finite.
7. **Input, valid, error, and committed output counts** reconcile under a consistent unit of observation.

### 12.3. Illustrative Java Test

~~~java
// Place inside a test method in a suitable class or package.
var input = java.util.List.of(
        new QueueAndHashStateExample.Order("E01", "HCM", 10000),
        new QueueAndHashStateExample.Order("E02", "HCM", 20000),
        new QueueAndHashStateExample.Order("E03", "HN", 5000),
        new QueueAndHashStateExample.Order("E02", "HCM", 20000),
        new QueueAndHashStateExample.Order("E04", "HN", 7000),
        new QueueAndHashStateExample.Order("E05", "HCM", 3000));

var results = QueueAndHashStateExample.run(input);

if (results.get("HCM").sumCents() != 33000
        || results.get("HCM").count() != 3
        || results.get("HN").sumCents() != 12000
        || results.get("HN").count() != 2) {
    throw new AssertionError("Wrong aggregation state");
}
~~~

This snippet belongs in a method declaring `throws Exception` (or handling exceptions) because `run` can wait on or propagate worker errors. In real projects, use JUnit, repeat runs across varied schedules, inject worker/sink failures, enforce memory limits, and verify checkpoint recovery. **These illustrative checks do not replace specialized Content QA or full system integration testing.**

## 13. Practice Exercise: Choosing Structures and Commit Timing

A system consumes events from a partitioned log; each event carries `eventId`, `orderId`, `region`, and `amountCents`. Requirements: write outputs in batches of 100 rows, deduplicate redeliveries within a contracted retention window, aggregate by region, tolerate slow downstream sinks, and recover from restarts without losing records.

**Question 1.** Which structures serve these roles?

- **Bounded queue:** passes work from reader to workers and enforces backpressure.
- **Keyed state table:** deduplicates by `eventId` and aggregates by `region` or `(region, window)`, backed by suitable durable state.
- **Batch writer buffer:** holds up to 100 rows before writing; also flushes at completion or wait timeout.

**Question 2.** Queue capacity is 1,000, source emits 500 events/s, downstream processes 400 events/s. Starting empty, roughly how much backlog accumulates after 10 seconds? — About **1,000 events**; at that point the queue hits capacity and must apply backpressure or a safe overload policy. This is a constant-rate estimate, not a real-time guarantee.

**Question 3.** A worker takes event E17 from the queue and crashes before writing. Does the queue automatically return E17? — **No**, for an in-RAM `ArrayBlockingQueue`. Source replay from a checkpoint, a durable broker, or an explicit retry mechanism is required.

**Question 4.** Two workers update `sumHCM` from 100 by adding 20 and 30 respectively using `HashMap.get` then `put`. What can happen? — Both read 100 and write 120/130, **losing one update**. A single per-key owner or atomic update such as `ConcurrentHashMap.compute` is required.

**Question 5.** Why not commit the offset right after placing E17 into the queue? — Because the event is still queued or in flight; a crash wipes the RAM queue while the source already thinks it is done. Offsets must track safely committed outputs/state.

**Question 6.** If dedup retains 24 hours yet the source can replay 3-day-old events, does that dedup alone prevent duplicates? — **Not by itself.** You must extend retention or pair it with idempotent sink keys and an aligned replay policy.

When designing **processing state**, pick **buffers for temporary batching, hash tables for keyed lookups, and queues for controlled work handoff**, and always pair them with **memory bounds, required ordering, retention, backpressure, commit timing, and failure recovery**. These three structures work well alongside Java Collections, the Stream API, batch, streaming, and distributed systems when each structure's role and commit boundary are explicitly verified.
