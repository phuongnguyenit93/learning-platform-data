# Bounding Group Counts, Buffers, and Pending Join Data

A pipeline can pass smoothly on 1,000 test records yet run out of memory on 100 million production records. The root cause is often not raw record count alone: a `groupingBy` can spawn too many keys, a queue can accumulate data faster than downstream consumes it, or a join can buffer thousands of unmatched records waiting for partners. In continuous streams, these structures can grow forever without bounds and eviction policies.

In the **Algorithms and Resources** chapter of the **DATA_PROCESSING** module, our objective is designing **resource budgets and limit-handling contracts** for normalization, filtering, transformation, grouping, joining, and aggregation. This lesson bridges Java Collections/Stream API with batch, streaming, and distributed perspectives—clarifying memory, CPU, dwell times, backpressure, error handling, and verifying that bounding resources **never silently corrupts results**.

> Principle: resource bounds must always pair with **semantic decisions**. When full, never silently drop a group, a pending join record, or a queued event while publishing results as if the data were complete.

## 1. Three Bounds Addressing Three Different Risks

| State Type | Unit Occupying Space | Growth Driver | Consequence If Uncontrolled |
|---|---|---|---|
| **Group count** (*group cardinality*) | One group key plus accumulator | Many `customerId`, SKU, tenant, or window values | `HashMap`/state backend bloats, slow checkpoints, OOM |
| **Buffers / queues** (*buffer/backlog*) | One record or message awaiting downstream | Producer outpaces consumer, slow sink, retries | Rising latency, heap/disk exhaustion, cascading backpressure |
| **Pending join data** (*pending join*) | One left/right record awaiting a match | Skewed stream arrival, missing keys, wide windows | Huge join state, overly late matches, or massive fan-out |

These three dimensions are not interchangeable:

- A single hot customer group occupies **one key** yet can receive millions of events/sec, saturating CPU or overflowing accumulators.
- Millions of keys with one event each can consume huge RAM despite modest total volume.
- A queue capped at **1,000 items** can still exhaust RAM if items carry multi-MB payloads.
- A join tracking just 50 keys can still blow up if each key buffers 100,000 waiting records.

Therefore, monitor at least **key count**, **record count**, **estimated bytes**, **oldest record age**, and **growth/drain rates**, while checking output match multiplicity.

## 2. Define Resource Budgets Before Choosing Algorithms

Suppose an operator has a usable memory budget `M_usable`. A preliminary planning model:

\[
M_{\text{state}} + M_{\text{buffers}} +
M_{\text{pendingJoin}} + M_{\text{inFlight}} +
M_{\text{overhead}} \le M_{\text{usable}}.
\]

Where:

- `M_state`: accumulators, keyed state, windows, deduplication markers.
- `M_buffers`: queues, input/output buffers, and unpersisted batches.
- `M_pendingJoin`: unmatched events on either side, time metadata, indexes.
- `M_inFlight`: records actively transforming, serializing, in network transit, or awaiting sink acks.
- `M_overhead`: Java object headers, `HashMap` buckets, GC headroom, thread stacks, runtime, caches, checkpoint buffers, and miscellaneous costs.

This is a **budgeting model**, not a claim that you can measure heap accurately by summing payload sizes. In-memory Java structures typically occupy far more bytes than raw JSON or wire payloads; measure empirically on your target JVM and runtime.

### Example Estimate from Key Creation Rate and TTL

Suppose the system receives an average of **1,200 new group keys/sec**, each group stays alive roughly **5 minutes** without frequent TTL refreshes:

\[
1{,}200 \times 300 = 360{,}000\ \text{active groups (estimated)}.
\]

Assuming each entry takes **256 bytes** including contents and metadata, raw state is roughly:

\[
360{,}000 \times 256 = 92{,}160{,}000\ \text{bytes}
\approx 87.9\ \text{MiB}.
\]

If real memory including objects, indexes, and runtime overhead exceeds this rough estimate, actual usage will be significantly higher. With 8 workers, **do not naively divide 360,000 by 8** if key distribution is skewed: one `hot key`, huge tenant, or overlapping windows can push a single worker over budget while cluster-wide RAM looks fine.

For queues, a simple throughput-based growth estimate:

\[
\Delta backlog \approx (\lambda_{\text{in}}-\lambda_{\text{out}})\times \Delta t
\]

when arrival rate `\lambda_in` exceeds processing rate `\lambda_out` over interval `\Delta t` without throttling or source pauses. If the producer sends 4,000 records/sec while the sink handles 3,000 records/sec for 60 seconds, the backlog grows by roughly **60,000 records**. At 1 KiB average payload, raw payloads alone hit ~58.6 MiB, **excluding** object overhead and above-average payloads.

### Four Quota Categories to Publish

| Quota | Example | What It Protects |
|---|---|---|
| **Count quota** | `maxGroups=50_000`, `maxPending=10_000` | Entry/key counts, indexes, state pressure |
| **Byte quota** | `maxQueuedBytes=64 MiB` | Prevents giant items from bypassing count caps |
| **Age/retention quota** | Max join wait by event-time or defined SLA | Prevents retaining unmatched data forever |
| **Rate/concurrency quota** | In-flight I/O tasks, new-key creation rate | Protects CPU, network, connection pools, and sinks |

Apply quotas at **operator, partition/worker, and job-wide levels**. If each worker allows 20,000 pending items and the job autoscales from 4 to 20 workers, total capacity multiplies 5×; budget cluster-wide totals accordingly.

## 3. What Must the System Do When Limits Are Hit?

No single policy fits every workload. Strategies and impacts:

| Strategy | When Appropriate | Correctness Warning |
|---|---|---|
| **Backpressure / block ingestion** | Source can pause, supports ack/retry | Never ack source before data is durably persisted or handed off |
| **Reject with error code, retry later** | Source supports retries, clear load limits | Unthrottled infinite retries can cause retry storms |
| **Spill to disk / off-heap** | Batch/external sort, huge state | Account for disk capacity, I/O, and crash recovery |
| **Partition/shard by key** | Many keys, divisible ownership | Does not cure hot keys or semantic fan-out |
| **Finalize and evict on schedule** | Closed windows, expired sessions, unneeded state | Evicting early loses late events or breaks replay recomputation |
| **Retain Top-K / approximate sketch** | Only top groups or approx distinct needed | **Changes the question and error bounds**; not exact aggregation |
| **Controlled quarantine / dead-letter** | Malformed records, expired unmatched refs | Error path must durably store items with a remediation process |
| **Fail job safely** | Strict exactness with no lossless fallback | Better than silently emitting incomplete reports |

**Never choose "drop oldest" as a default** for financial transactions, inventory, or mandatory events. When telemetry workloads permit sampling/dropping, publish the sampling rate, dropped counts, and affected scope—never present partial data as complete.

### Admission Control Must Happen Before Side Effects

If the operator knows it cannot hold another pending join event, **rejection/throttling** must occur **before acking** and before triggering irreversible downstream effects. When writing state and emitting output together, design atomicity or idempotency; `if (queue.size() < limit) queue.add()` across threads is not an atomic admission check.

## 4. How Group Count Grows in `groupingBy` and Keyed Aggregation

Suppose a pipeline sums cents by `(tenantId, customerId)`. In Java:

```java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

record Sale(String eventId, String tenantId,
            String customerId, long amountCents) {}
record GroupKey(String tenantId, String customerId) {}

List<Sale> sales = List.of(
    new Sale("e1", "T1", "C1", 100L),
    new Sale("e2", "T1", "C2", 200L),
    new Sale("e3", "T1", "C1", 300L)
);

Map<GroupKey, Long> sums = sales.stream().collect(
    Collectors.groupingBy(
        s -> new GroupKey(s.tenantId(), s.customerId()),
        Collectors.summingLong(Sale::amountCents)
    )
);
// T1/C1 = 400; T1/C2 = 200
```

`Collectors.groupingBy` works well for **bounded in-memory datasets**, yet has no "max K keys" cap. Result map entries grow with distinct keys, unconstrained by any hidden Stream API limit.

For `n` events and `g` distinct keys using a well-hashed map: time averages near `O(n)` and state memory scales with `O(g)` accumulators, plus input memory and overhead. This is not a worst-case guarantee; expensive hashes, data transforms, rehashing, and adversarial collisions increase cost.

Common causes of cardinality explosion:

- Accidentally including unique `eventId`/`traceId` in the business grouping key: nearly **one group per record**.
- Grouping by millisecond/microsecond timestamps without bucketing into windows.
- Omitting `tenantId`, discovering key collisions, then adding extra dimensions that multiply keys.
- Failing to normalize channels, IDs, or locales, splitting one entity across multiple keys.
- Retaining `(key, window)` state where one customer touches many overlapping or open windows.
- Failing to purge closed windows/sessions, accumulating days of history.

**Never "fix too many groups" by dropping essential parts of the business key.** Merging tenants under one `customerId` breaks tenant isolation and corrupts metrics. Define the exact contract first, then enforce bounds/strategies.

## 5. Java 17: Accumulator with `maxGroups` and Explicit Admission Control

The example below shows a **single-threaded batch aggregator** holding total cents per customer. Before admitting **a new key**, it checks `maxGroups`. If full, it **throws before mutating state** instead of silently evicting another group.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class BoundedGroupTotals {
    private final int maxGroups;
    private final Map<GroupKey, Long> totals = new HashMap<>();

    BoundedGroupTotals(int maxGroups) {
        if (maxGroups <= 0) {
            throw new IllegalArgumentException("maxGroups must be positive");
        }
        this.maxGroups = maxGroups;
    }

    void add(Sale sale) {
        Objects.requireNonNull(sale, "sale");
        if (sale.tenantId() == null || sale.tenantId().isBlank()
                || sale.customerId() == null || sale.customerId().isBlank()
                || sale.eventId() == null || sale.eventId().isBlank()
                || sale.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid sale");
        }

        GroupKey key = new GroupKey(
            sale.tenantId(), sale.customerId()
        );
        Long previous = totals.get(key);
        if (previous == null && totals.size() >= maxGroups) {
            throw new IllegalStateException("GROUP_CAPACITY_EXCEEDED");
        }

        // Compute before writing to avoid updating with an overflowed number.
        long next = Math.addExact(
            previous == null ? 0L : previous,
            sale.amountCents()
        );
        totals.put(key, next);
    }

    int groupCount() {
        return totals.size();
    }

    Map<GroupKey, Long> snapshot() {
        return Map.copyOf(totals);
    }
}
```

Usage:

```java
BoundedGroupTotals groups = new BoundedGroupTotals(2);

groups.add(new Sale("e1", "T1", "C1", 100L)); // group 1
groups.add(new Sale("e2", "T1", "C2", 200L)); // group 2
groups.add(new Sale("e3", "T1", "C1", 300L)); // update existing group

// groups.groupCount() == 2
// groups.snapshot().get(new GroupKey("T1","C1")) == 400L

try {
    groups.add(new Sale("e4", "T1", "C3", 500L));
} catch (IllegalStateException capacity) {
    // e4 has NOT been processed.
    // Route to retry/spill/fail per pipeline policy.
}
```

After `e4` is rejected, `maxGroups` remains 2 and existing totals stay untouched. **Catching the exception here does not mean acking/dropping e4**: the caller must retain the input for retry or alerting and never publish results as complete.

### Guarantees This Example Does Not Yet Provide

- `HashMap` is not thread-safe; dedicate one thread or owner to state. `synchronized` or `ConcurrentHashMap` still does not handle job-wide limits or checkpoints.
- `maxGroups` bounds **key count only**, not key byte lengths, event rate, JVM overhead, or retained input records.
- `Map.copyOf` copies the map; for huge group counts, snapshotting itself consumes temporary memory. Large outputs require streaming/spilling/backend snapshots.
- `Sale.eventId` is unused in the sum: the code assumes **prior event-identity deduplication** at an earlier boundary. Un-deduplicated replays will double-count.
- No eviction method exists: the example targets bounded finite batches. Streaming requires **windows, state backends, and closing/eviction policies**.
- No atomicity with external sinks. Succeeding in `add` and persisting to a sink are separate steps requiring coordination.

If the requirement is "one group per day," the key becomes `(tenantId, customerId, businessDate)` and groups grow with open dates. Purge older days only once late-data/window policies and downstream revision rules permit.

## 6. When Groups Exceed Budget: Semantically Sound Options

### 6.1. Batch: Partitioning or External Aggregation

When RAM cannot hold all groups:

1. **Hash-partition by group key** into disk buckets so every record sharing `GroupKey` lands in the **same bucket**.
2. Process each appropriately sized bucket via an in-RAM map and emit results.
3. If one bucket still exceeds RAM, sub-partition using another hash or run **external sort by key**, then reduce adjacent identical keys.
4. Reconcile record counts and monetary totals between input and output per contract, checking overflow.

Splitting input into arbitrary chunks and **writing final totals per chunk** fails globally: the same customer can span chunks, requiring a **merge of partial aggregates by key**. For integer `SUM` (with overflow checks) and `COUNT`, partials combine cleanly. For distinct customers or complex top-K, retain enough state to merge accurately.

### 6.2. Streaming: Key/Window State and Timely Cleanup

When groups grow with windows:

- Bound concurrent open windows using window size, slide, and allowed lateness.
- Use keyed state on a backend supporting TTL/timers and checkpoints.
- Purge state **only after** contractual responsibility for late events ends.
- Cap active open groups and reject/backpressure when over budget rather than evicting arbitrary active groups.

**LRU eviction** is valid only when items may safely drop from cache or reload accurately from durable storage. If a group holds an unfinalized revenue total and LRU evicts it, subsequent events restart that total from 0 and corrupt reports.

### 6.3. Only Top-K or Approximation Needed

If the question is genuinely "top 10 customers by revenue," top-K algorithms help, yet on **incrementally updated streams**, keeping only the current top 10 groups is **insufficient** to find the true final top-K if an initially lower-ranked group later receives huge contributions. You need sufficient candidate state or two-pass/exact merging.

When KPIs allow approximation, use sketches/histograms or heavy-hitter algorithms and publish error bounds. This is a **change in metric specification**, never a silent trick to cram exact results into less RAM.

## 7. Bounded Buffers: Item Counts, Bytes, and Wait Times

Buffers absorb short-term mismatches between producers and consumers. Yet unbounded buffers merely turn temporary load spikes into delayed OOM failures.

```text
Reader (fast) -> [bounded queue] -> Transformer -> [bounded queue] -> Sink (slow)
                        ^                                 ^
                  limit & metrics                   limit & metrics
                        |
                 upstream backpressure
```

Questions to answer:

- **Capacity:** max items, max bytes, max in-flight records?
- **Wait time:** max dwell time for the oldest item? Timeouts and expiry handling?
- **Admission:** when full, does the producer block, retry, spill, or fail? Who owns the rejected record?
- **Ack:** when may source offsets/acks commit? Enqueueing in **RAM** is not durable persistence.
- **Stop/restart:** are queued records lost on crash? Can replay recover cleanly?
- **Fairness:** can one tenant or hot key fill the entire queue and starve others?

### Java 17: Bounded `ArrayBlockingQueue`

`ArrayBlockingQueue` has fixed capacity and thread-safe `offer`/`take` coordination. Example:

```java
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

final class BoundedInbox<T> {
    private final ArrayBlockingQueue<T> queue;

    BoundedInbox(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        queue = new ArrayBlockingQueue<>(capacity);
    }

    void submit(T item, long maxWaitMillis)
            throws InterruptedException {
        Objects.requireNonNull(item, "item");
        if (maxWaitMillis < 0) {
            throw new IllegalArgumentException("Negative wait");
        }
        boolean accepted = queue.offer(
            item, maxWaitMillis, TimeUnit.MILLISECONDS
        );
        if (!accepted) {
            throw new IllegalStateException("INBOX_CAPACITY_EXCEEDED");
        }
    }

    T take() throws InterruptedException {
        return queue.take();
    }

    int queuedCount() {
        return queue.size();
    }
}
```

Between two threads, the producer calls `submit` and the consumer calls `take`. If full, the producer waits up to `maxWaitMillis`; if still full, it throws explicitly. **The caller must retain the unaccepted record for retry or durable spooling**, never swallow the exception and ack anyway.

In real applications:

- Never block inside non-blocking event loops; use async/reactive backpressure APIs instead.
- Handle `InterruptedException` at the coordinator level, restoring the interrupt flag or cancelling cleanly; never swallow interrupts and keep accepting infinitely.
- A queue bounds **waiting items**, excluding items dequeued by consumers not yet written to the sink. Maintain a separate `inFlight` quota.
- Counting items does not bound **bytes**, especially with variable-size payloads.
- An in-RAM queue adds zero durability. Lossless replay requires source offsets or durable queues with accurate ack policies.

### Controlling Bytes

A byte-quota design can track `reservedBytes`. Before enqueueing a payload, compute its size in the **chosen representation**, reject payloads exceeding `maxItemBytes`, and **atomically reserve quota**. Upon dequeuing/completing or controlled cancellation, release the reservation exactly once.

Counting raw JSON bytes does not match Java heap usage (objects/headers/arrays/GC). Tune empirically with headroom, and clarify whether `queuedBytes` covers serialized bytes, indexes, or payload only. Sequence reservation before `queue.offer` so failed offers **refund quota**, avoiding reservation leaks or multi-producer races.

## 8. Pending Join Data: Risks Distinct from Plain Queues

Joining two streams must decide how long a left record stays buffered waiting for a right-hand match. For example, purchases arriving before the product catalog loads:

```text
Order O1 (SKU-X) ---> [pending by SKU-X] -----+
                                               |
Catalog SKU-X (category=BOOK) -----------------+---> Enriched O1
```

Not every join needs per-record buffering. When a reference table is small and snapshotted, build `Map<SKU, Reference>` upfront and look up directly; if a reference never arrives, waiting records need a **timeout/rejection path** or explicit missing-reference policy.

A pending join may require these limits:

| Limit | Example | Purpose |
|---|---|---|
| Total pending per worker | 10,000 orders | Prevents consuming whole heap |
| Pending per key | 100 orders/SKU | Prevents one missing SKU from starving others |
| Bytes per order / buffer | 16 KiB/order, 64 MiB total | Blocks giant payloads |
| Pending age | 5 min processing-time or watermark-based | Avoids holding unmatchable keys forever |
| Emitted matches per batch | 500 output/in-flight | Prevents output buffer spikes when one catalog unblocks many orders |
| Reference cache keys | Per snapshot/version | Bounds dimension cache separately from pending items |

**Bounding pending records does not bound fan-out:** in an N:M join, one key with 1,000 left events and 300 right events generates **300,000 output pairs** from a single key. Control **match multiplicity**, output quotas, and business grain—not just pending record or key counts.

## 9. Java 17: Waiting for Reference Data with Global and Per-Key Quotas

The example below models **N:1 enrichment**, where each SKU has **one immutable catalog entry per snapshot**. Catalog entries may arrive after purchases. The store buffers waiting purchases by SKU, enforcing both **total pending** and **per-SKU pending** limits. When the catalog entry arrives, waiting purchases are released to the caller.

This is an exercise in *admission and cardinality*, **not** a production streaming join: it lacks event-time windows, TTLs, checkpoints, sink transactions, and durability. If prices or categories change over time, use a temporal/as-of join by effective version rather than one "latest" cache.

### Data Model

```java
record Purchase(String purchaseId, String sku, long amountCents) {}
record Catalog(String sku, String category) {}
record EnrichedPurchase(Purchase purchase, String category) {}
```

### Bounded Join Buffer

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class BoundedCatalogJoin {
    private final int maxPendingTotal;
    private final int maxPendingPerSku;
    private final Map<String, Catalog> references = new HashMap<>();
    private final Map<String, ArrayDeque<Purchase>> pending = new HashMap<>();
    private int pendingTotal;

    BoundedCatalogJoin(int maxPendingTotal, int maxPendingPerSku) {
        if (maxPendingTotal <= 0 || maxPendingPerSku <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }
        this.maxPendingTotal = maxPendingTotal;
        this.maxPendingPerSku = maxPendingPerSku;
    }

    private static void validatePurchase(Purchase p) {
        if (p == null || p.purchaseId() == null
                || p.purchaseId().isBlank()
                || p.sku() == null || p.sku().isBlank()
                || p.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid purchase");
        }
    }

    Optional<EnrichedPurchase> accept(Purchase purchase) {
        validatePurchase(purchase);
        Catalog ref = references.get(purchase.sku());
        if (ref != null) {
            return Optional.of(
                new EnrichedPurchase(purchase, ref.category())
            );
        }

        ArrayDeque<Purchase> queue = pending.get(purchase.sku());
        int perSku = queue == null ? 0 : queue.size();
        if (pendingTotal >= maxPendingTotal
                || perSku >= maxPendingPerSku) {
            // Do not enqueue into pending; caller must retry/spill.
            throw new IllegalStateException("JOIN_PENDING_CAPACITY");
        }
        if (queue == null) {
            queue = new ArrayDeque<>();
            pending.put(purchase.sku(), queue);
        }
        queue.addLast(purchase);
        pendingTotal++;
        return Optional.empty();
    }

    List<EnrichedPurchase> onCatalog(Catalog ref) {
        if (ref == null || ref.sku() == null
                || ref.sku().isBlank()
                || ref.category() == null
                || ref.category().isBlank()) {
            throw new IllegalArgumentException("Invalid catalog");
        }

        Catalog existing = references.get(ref.sku());
        if (existing != null && !existing.equals(ref)) {
            throw new IllegalStateException(
                "CONFLICTING_CATALOG_SNAPSHOT"
            );
        }
        if (existing != null) {
            return List.of(); // Identical catalog already received.
        }

        references.put(ref.sku(), ref);
        ArrayDeque<Purchase> waiting = pending.remove(ref.sku());
        if (waiting == null) {
            return List.of();
        }
        List<EnrichedPurchase> output = new ArrayList<>(waiting.size());
        for (Purchase purchase : waiting) {
            output.add(new EnrichedPurchase(
                purchase, ref.category()
            ));
        }
        pendingTotal -= waiting.size();
        return List.copyOf(output);
    }

    int pendingCount() {
        return pendingTotal;
    }
}
```

Example usage:

```java
BoundedCatalogJoin join = new BoundedCatalogJoin(3, 2);

Optional<EnrichedPurchase> p1 =
    join.accept(new Purchase("P1", "SKU-X", 1000));
Optional<EnrichedPurchase> p2 =
    join.accept(new Purchase("P2", "SKU-X", 2000));
// p1/p2 = Optional.empty(): pending; pendingCount() == 2

try {
    join.accept(new Purchase("P3", "SKU-X", 3000));
} catch (IllegalStateException capacity) {
    // Per-SKU quota hit; P3 is NOT acked as processed.
}

List<EnrichedPurchase> matched =
    join.onCatalog(new Catalog("SKU-X", "BOOK"));
// matched.size() == 2; pendingCount() == 0

Optional<EnrichedPurchase> p4 =
    join.accept(new Purchase("P4", "SKU-X", 4000));
// p4.isPresent() == true since catalog is present.
```

### Limitations Left Unaddressed in This Code

- Single-threaded: `HashMap`, `ArrayDeque`, and `pendingTotal` cannot be accessed concurrently across threads.
- `Optional.empty()` means "**accepted into in-RAM pending state**," not durably persisted or emitted.
- `onCatalog` removes pending items before the caller persists outputs; crashing right after can lose those purchases. Production needs **durable state/checkpoints + replay or outbox/idempotent sinks**, never acking simply upon queue removal.
- A single `onCatalog` call can return a huge list; stream/batch outputs with backpressure and avoid purging state prematurely at large scale.
- No deadline/TTL: if a catalog entry never arrives, records sit until quotas fill. Add timeouts routing unmatched records to a controlled dead-letter/fallback path.
- `references` also grows with SKU count; enforce separate quotas/snapshot versions/eviction. If catalogs update across revisions, use temporal lookup rather than "last received wins."
- `Purchase` deliveries may replay; the code does not deduplicate `purchaseId`. Without upstream or sink deduplication, a purchase can be joined and emitted twice.

**Key takeaway:** global and per-key quotas only prevent **unbounded pending item counts in this structure**. They do not prevent data loss on crash, bound per-record bytes, or preserve join correctness when time, versions, or cardinality change.

## 10. TTL and Watermarks: Releasing Pending State at the Right Time

In **stream–stream joins**, both sides can arrive out of order. Knowing how long to hold a record until no valid partner can match requires a **completion condition** tied to join type and time bounds.

Suppose a left event has `eventTime = t_L` and matches a right event when:

\[
t_L - 2\text{ minutes} \le t_R \le t_L + 5\text{ minutes}.
\]

To know a left record will receive **no further matches**, the system relies on the **right stream's watermark**, allowed lateness, and window rules. Conceptually, release left state only after the right side passes **the latest matchable timestamp** `t_L + 5 minutes`, plus any runtime allowed-lateness margin. Exact `>` vs `>=` boundary semantics and timer firing follow the specific engine.

Symmetrically, right-side state stays until the left watermark passes its match window. **Never apply a naive 5-minute processing-time TTL** to both sides assuming no matches remain, since delayed events may still fall inside the valid event-time window.

### Expiration Timing and Output Decisions

| Scenario | Valid Behavior |
|---|---|
| INNER JOIN, no match on expiry | Emit nothing; record expired/unmatched counts for reconciliation |
| LEFT OUTER JOIN, no match on expiry | Emit left record with null/default reference per policy |
| Provisional outer join followed by late match | May require updating or retracting the prior emitted row |
| Late event within allowed lateness | Emit additional match and revise updatable output |
| Late event past published horizon | Route to side output / quarantine / historical backfill per contract |

**Watermarks do not guarantee zero late events**; they track policy-driven progress. If business requires correcting history regardless of how late an event arrives, short pending-join TTLs are insufficient: use changelogs, snapshots, or backfill/reconciliation paths that can rebuild outputs.

### Evicting State Must Pair with Correction Capability

Join state can expire after normal processing windows, yet emitted outputs may persist long-term in sinks. When replaying history, the pipeline must know which snapshot it is recomputing and which outputs to replace. **Pending join TTL** and **business data retention** are separate policies.

## 11. Avoiding Join Output Explosion from Fan-Out

Even with bounded pending buffers, joins can generate massive outputs when one key has many records on both sides:

\[
\text{matches}(k)=L(k)\times R(k)
\]

under simple equality joins where every same-key pair matches without stricter time or type filters.

For instance, a key with 1,000 left rows and 300 right rows emits **300,000 output pairs**. When the right-hand match arrives at once, a `flatMap` building a `List` of all matches before writing can spike heap sharply. Bounding `maxPending=1_300` **does not bound** `matches=300_000`.

Engineering options:

1. **Audit business cardinality:** was it meant to be N:1, or truly N:M? Are `tenantId`, version, currency, or event-time predicates missing?
2. **Semi-join / EXISTS** if you only need to know a partner exists; avoid emitting all pairs.
3. **Single unique reference version lookup** when N:1 enrichment is intended.
4. **Chunked emission and backpressure** if all pairs are genuinely required; guard in-flight output buffers and sinks.
5. **Match caps or quotas** only when contractually approved; never silently truncate 300,000 down to 1,000 and call it exact.
6. **Monitor hot keys and fan-out ratios**; isolate heavy keys/partitions without changing semantics.

Hot keys can saturate CPU and network even when state occupies few bytes. Quotas must track **matches/sec, in-flight output counts, and per-key processing time**.

## 12. Algorithmic Cost: Count Both State and Intermediate Data

| Stage | Implementation | Typical Cost | Risks to Monitor |
|---|---|---|---|
| Group sum in hash map | One accumulator/key | `O(n)` average time, `O(g)` state | Growing groups `g`, long keys, hot keys |
| Full sort | `stream.sorted(...)` | `O(n log n)` time; memory varies by source/impl | Data exceeds RAM, stateful buffering |
| Top-K via heap | Hold K candidates | `O(n log(K+1))`, `O(K)` heap | Large K; per-group mutable Top-K increases state complexity |
| Exact distinct | `HashSet<Key>` | `O(n)` average, `O(d)` state | Distinct count `d` grows unboundedly |
| Approx distinct | Compatible sketch | Configured fixed memory | Error margin; unsuitable for exact dedup |
| Bounded queue | `ArrayBlockingQueue` | Usually `O(1)` per offer/take | Item count cap does not bound bytes |
| Bounded hash join | Index then lookup | Fast average lookup; output scales with matches | Two-sided state, fan-out, late data |
| Unindexed nested-loop join | Scan one side per row of other side | Can approach `O(L×R)` | Exploding CPU and pair counts |
| External sort/aggregation | Spill, sort, merge | Dominated by I/O and merge passes | Temp disk space, checkpoints, file cleanup |

These complexities describe algorithmic scaling, **not latency guarantees**. In Java, `Collectors.groupingBy` and `sorted` can retain substantial intermediate data; in distributed streaming, network shuffle, serialization, state backends, checkpoints, and GC often dominate resources.

### Why Bound CPU, I/O, and In-Flight Tasks Together?

An operator with `maxGroups` where every event makes a 200 ms lookup API call backs up queues fast if concurrent requests are unbounded. Raising concurrency blindly can exhaust connection pools, file descriptors, or partner rate limits. Cap in-flight calls, timeouts, backoff/jitter retries, and circuit breakers; always track **ingress rate, egress rate, and wait times**.

## 13. Batch, Streaming, and Distributed Systems Require Different Bounds

### 13.1. Bounded Batch

In batch jobs, you can inspect row counts, file sizes, estimated groups, and memory limits before picking algorithms. For huge datasets:

- Stream via chunked readers; never `readAllBytes` then `stream()` on files larger than RAM.
- Hash-partition or external-sort to limit concurrently held groups.
- Write keyed partial results with checkpoints/resume for long jobs; merge associatively over normalized data.
- Write temporary outputs and publish only after reconciliation, preventing half-written reports on failure.
- Quarantine bad files/records with metadata; never let an error publish partial results as complete.

**Chunk size must never alter business output**: given identical inputs, contract, dedup rules, and associative merges, any batch size must produce equivalent totals. For Top-K or approximations, document bounds and error margins.

### 13.2. Continuous Streaming

Streaming usually has no final length; "waiting for all events" is infeasible. Apply limits to:

- Inter-stage queues/buffers, including in-flight records.
- `(key,window)` state and pending join buffers per watermark/allowed lateness.
- New key creation rate and state retention duration.
- Retry counts and error age—never retry endlessly without limits.
- Sink throughput and upstream backpressure.
- Checkpoint sizes, restore durations, and state backend bytes.

A window that **emitted output** cannot always purge state immediately; late events may need updates or retractions. When supporting late updates, sink via `UPSERT` on result keys like `(tenantId,key,windowStart,windowEnd)` or explicit replacement protocols; blind appends cause consumers to double-count updates.

### 13.3. Distributed Processing

State shards by key, yet per-worker and job-wide quotas must align:

```text
Source -> partition by key
          |         |         |
        Worker A  Worker B  Worker C
          |         |         |
        state A   state B   state C
          |         |         |
        sink with explicit output key/version
```

Watch carefully:

- **Ownership:** identical `GroupKey` or join keys must route to the same state owner or atomic store.
- **Rescaling:** migrate/restore state cleanly per key; losing dedup state turns replays into fresh events.
- **Hot keys/skew:** one massive key can trip per-key quotas before job-wide limits fill.
- **Snapshot versions:** broadcast reference tables must share the same version across workers to prevent divergent join matches.
- **Aggregate quotas:** a 10,000-pending/worker quota across 20 workers allows up to 200,000 pending items; both budgets and sinks must handle that peak.
- **Exactly-once:** state quotas, checkpoints, and idempotent sinks are distinct mechanisms; bounding queues does not deliver exactly-once guarantees.

`parallelStream()` in a single JVM provides none of the cross-machine distribution, watermarks, checkpoints, or backpressure of a distributed streaming engine.

## 14. Observing and Reconciling When Quotas Are Reached

Track metrics **at each stage** by category/scope—never use raw event IDs as high-cardinality metric labels.

| Metric | Definition & Action |
|---|---|
| `active_group_keys` | Retained group keys vs `maxGroups` |
| `group_key_create_rate` | Rate of new keys; forecasts state pressure |
| `state_bytes_estimate` / `checkpoint_bytes` | State footprint and save/restore cost |
| `queue_depth` / `queue_bytes` | Queued element count and byte footprint |
| `queue_oldest_age` | Oldest queued item age, tracking accumulated lag |
| `inflight_count` / `inflight_bytes` | Dequeued records not yet finished/acked at sink |
| `pending_join_total` | Total records awaiting join match |
| `pending_join_per_key_max` | Spots hot keys hogging join state |
| `join_pending_expired` | Records expired without match per policy |
| `join_matched` / `join_unmatched` | Reconciles join output and exceptions |
| `max_matches_per_event` | Detects sudden join fan-out spikes |
| `backpressure_duration` | Time spent blocked by downstream |
| `capacity_rejections{reason}` | Quota rejections and whether retryable |
| `retry_age` / `retry_count` | Identifies stuck retrying backlogs |
| `input_count` / `accepted_count` / `rejected_count` | Balances flows across a single boundary |
| `sink_commit_lag` / `checkpoint_duration` | Sink health and recovery speed |

**Never equate "accepted into RAM" with "processed."** Separate `accepted_to_queue` from `processed_successfully`, while `rejected_due_to_capacity` merely means the stage declined entry. If the source retains and retries the record, it is not lost—provided ownership and retry responsibility are explicit.

### Verifiable Invariants

For a closed batch where each record passes classification exactly once:

\[
\text{inputRows} =
\text{processedRows}+\text{pendingRows}+
\text{rejectedRows}
\]

**only when** categories are **mutually exclusive at the same cutoff** and pending items are never double-counted across state transitions. In streaming with replays, separate **delivery attempts** from **unique business events**; never apply single-pass batch equations to cumulative multi-retry counters and mistake them for data loss.

In a one-to-one join with an immutable reference, every purchase sits in exactly one state: **matched**, **pending**, **expired to side output**, or **rejected at admission**. If one purchase appears in two states due to races or replays, inspect checkpoint/ack and idempotency logic. In N:M joins, **output rows** can exceed purchase count, so never apply one-to-one equations to match counts.

## 15. Testing Limits and Worst-Case Scenarios

A test running tiny datasets well below quotas will miss production data-loss bugs under heavy load.

| Scenario | How to Simulate | What Must Be Proven |
|---|---|---|
| Exact `maxGroups` reached | Feed exactly K new keys | All K keys stored and summed accurately |
| Exceeding group quota | Introduce key K+1 | Existing groups intact; new event retried/spilled/failed explicitly |
| Updating existing group when full | Send more events for existing key | Updates succeed unless hitting overflow or other quotas |
| Oversized key/payload | Giant key or body | Byte quota and validation block OOM despite low item count |
| Full queue | Producer outpaces sink | Timeout/backpressure engages; uncommitted records never acked |
| Consumer crash | Dequeue item and kill before sink commit | Replay/idempotency avoids loss and duplication |
| Total pending full | Many SKUs missing references | Clear admission failure; global quota respected |
| Per-key pending full | One SKU floods orders | Does not starve other SKUs' pending slots |
| Delayed catalog | Orders wait, then catalog arrives | Matches properly, pending drops, zero duplicate emits |
| Catalog never arrives | No match within retention | Expires to side output per contract, never stuck forever |
| Reference conflict | Two distinct payloads for same key in snapshot | Throws conflict; never picks last-received silently |
| 1:N or N:M join | One key matches multiple rows | Matches grain contract or blocked by cardinality checks |
| Late event near watermark | Event on window boundary | Matches or expires per documented engine rules |
| Rescale | Migrate state ownership across workers | Zero lost pending/group/dedup state |
| Skew | One tenant drives 90% load | Per-key quotas, latency, and fairness verified |
| Byte quota | One huge message among tiny ones | Count cap cannot bypass byte budget |
| Sum overflow | Cent totals exceed `long` | Caught before partial state update |
| Repeated retries | Same event resent after quota errors | Final output neither double-counts nor double-joins |

### Java Test at Group Quota Boundary

```java
BoundedGroupTotals agg = new BoundedGroupTotals(2);
agg.add(new Sale("e1", "T1", "C1", 100L));
agg.add(new Sale("e2", "T1", "C2", 200L));
agg.add(new Sale("e3", "T1", "C1", 300L));

if (agg.groupCount() != 2
        || agg.snapshot().get(new GroupKey("T1", "C1")) != 400L) {
    throw new AssertionError("Existing group update failed");
}

boolean refused = false;
try {
    agg.add(new Sale("e4", "T1", "C3", 500L));
} catch (IllegalStateException expected) {
    refused = true;
}
if (!refused || agg.groupCount() != 2
        || agg.snapshot().containsKey(new GroupKey("T1", "C3"))) {
    throw new AssertionError("New group bypassed quota");
}
```

### Java Test at Pending Join Boundary

```java
BoundedCatalogJoin join = new BoundedCatalogJoin(3, 2);
join.accept(new Purchase("P1", "SKU-X", 1000));
join.accept(new Purchase("P2", "SKU-X", 2000));

boolean refusedHotSku = false;
try {
    join.accept(new Purchase("P3", "SKU-X", 3000));
} catch (IllegalStateException expected) {
    refusedHotSku = true;
}
if (!refusedHotSku || join.pendingCount() != 2) {
    throw new AssertionError("Per-SKU quota failed");
}

List<EnrichedPurchase> released =
    join.onCatalog(new Catalog("SKU-X", "BOOK"));
if (released.size() != 2 || join.pendingCount() != 0) {
    throw new AssertionError("Pending join drain failed");
}
```

**These tests verify only local logic boundaries.** Production suites must also test concurrent producers, crashes between pending release and sink write, checkpoint/restore, byte quotas, TTLs, watermarks, hot keys, prolonged sink slowdowns, and historical backfills. Compare outputs against an exact batch reference over **identical events, schema, and time policies**—never check row counts alone.

## 16. Pre-Deployment Checklist for Resource Bounds

1. **What is the state grain?** A group, `(key,window)`, a pending join event, or a queued item?
2. **Are count, byte, age, and concurrency limits** enforced at per-key, worker, and job-wide levels?
3. **Were max item sizes and hot keys** tested explicitly rather than relying on averages?
4. When quotas fill, does the system **wait, retry, spill, side-output, or fail**? Are there any silent drops?
5. **When do acks/offsets commit?** Is RAM queue admission mistakenly treated as durable processing?
6. Can active groups be **evicted** without losing totals, or only purged after window finalization?
7. How long must each join side stay buffered per **event-time, watermarks, allowed lateness, and join type**?
8. Does the join exhibit **N:M fan-out**? Are output/in-flight quotas and cardinality checks enforced?
9. Across **checkpoint/restore/rescale**, are ownership, deadlines, and unacked items preserved?
10. Which arithmetic operations can **overflow** or leave partial state? Are values validated before atomic writes?
11. Do `queueDepth`, `pendingAge`, `activeGroups`, `capacityRejections`, `lateEvents`, and `sinkLag` share consistent scopes?
12. Have you tested **extreme load, key skew, giant payloads, late inputs, crashes, and retries** against an exact reference?
13. If using **approximation/Top-K/sampling**, do consumers explicitly know results are neither complete nor exact?

**Conclusion:** Bounding group counts, buffers, and pending join data sits at the intersection of **algorithms, resources, and data semantics**. Count quotas protect entry counts; byte quotas protect memory size; age/window/TTL caps bound dwell times; backpressure and concurrency quotas control flow rates. Yet every limit must pair with an explicit full-capacity contract: hold waiting data safely, route to verified retries/spills/side-outputs, or fail safely. Only by controlling cardinality, fan-out, checkpoints, and ack boundaries can DATA_PROCESSING pipelines scale cleanly **without sacrificing result accuracy**.
