# State Lifecycle, Capacity Limits, and Retention Duration

In a dataflow pipeline, stateful nodes must retain information across multiple data arrivals. For example, an aggregation node stores totals per account; a dedup node stores processed event IDs; a join node holds records awaiting partners; a window node stores aggregates per time interval.

If state is not managed through a lifecycle, key counts and data volumes can grow endlessly. The system gradually exhausts memory, checkpoints take longer, recovery slows down, and scaling or restarts may fail. Conversely, deleting state too early loses information needed to process late events, retries, or ongoing computations.

**State lifecycle** defines when state is created, read, updated, finalized, expired, cleaned up from storage, and restored. **Capacity limits** bound how much state the system may retain. **Retention duration (TTL)** defines how long state remains valid relative to a defined clock or milestone.

These three concepts must be designed together. TTL alone does not cap all resources; capacity alone does not indicate which state is safe to delete; physical cleanup may occur later than logical expiration.

This lesson belongs to the **Processing State and Feedback** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on designing stateful node lifecycles, distinguishing TTL types, estimating capacity, choosing full-capacity policies, and ensuring state checkpoints, restores, and migrates properly.

## 1. Why does state need a lifecycle?

Consider a node counting orders per account. Each incoming event updates an entry:

~~~text
state[accountId] = {
    orderCount,
    totalAmount,
    lastUpdated
}
~~~

If the system receives a new account ID every second and never deletes state, entry counts grow indefinitely. Even if each entry is small, millions or hundreds of millions of keys can consume vast memory.

Some state has a natural lifecycle:

- State for window 10:00–10:05 can be finalized after the watermark and allowed lateness pass.
- Session state can expire after an inactivity gap.
- Deduplication state can be retained through the retry/replay window.
- Temporary request state can be deleted as soon as the request completes.
- Account balance state may need long-term retention per business requirements.

~~~mermaid
flowchart LR
    C["Create"] --> U["Update / Read"]
    U --> F["Finalize"]
    F --> E["Expire"]
    E --> D["Cleanup"]
    D --> R["Restore from valid snapshot"]
~~~

Not every state passes through all steps in the same order. For instance, session state may expire on timeout without producing a final result; aggregate state may be snapshotted prior to cleanup; account state may have no automatic TTL.

## 2. Stages in the state lifecycle

A stateful operator typically has the following stages:

| Stage | Meaning | What to specify |
|---|---|---|
| **Create** | Initialize state on first sight of key/window/session | Initial value, schema, and owner |
| **Read** | Read state to compute output | Consistency rules and access rights |
| **Update** | Modify state upon input or timer | Atomicity, ordering, and versioning |
| **Finalize** | Close out results for a scope | Completion conditions, e.g., watermark |
| **Expire** | State is no longer contractually valid | Time reference and late-event policy |
| **Cleanup** | Reclaim physical storage space | Immediate delete, lazy cleanup, or compaction |
| **Snapshot/checkpoint** | Persist state for recovery | Consistency with input progress |
| **Restore/migrate** | Recover or transfer state to new owner | Schema, version, partitions, and timers |

Distinguish **expire** from **cleanup**:

- *Expire* is the moment state is no longer semantically valid to use.
- *Cleanup* is when the system actually reclaims physical storage.

An entry may be logically expired yet remain in a file or table until the next compaction cycle. Conversely, if cleanup deletes an entry before expiration, the system can lose data required for correctness.

Example: a dedup key expires after 24 hours. At 24 hours, the consumer no longer treats that key as contractual proof against retries. Deleting the row from storage may happen later; however, reads must recognize the entry has expired and never treat it as live state.

## 3. Choose the right state scope before setting TTL

TTL only makes sense once you know what scope state belongs to.

| Scope | Example | Typical termination condition |
|---|---|---|
| **Per-request** | Temporary data during one execution | Request completion or timeout |
| **Keyed** | Totals by `accountId`, dedup by `eventId` | Key inactive long enough or retention elapsed |
| **Key + window** | Store revenue over 5 minutes | Window finalized and allowed lateness elapsed |
| **Session** | User session state | Session timeout or closing event |
| **Per-partition** | Local state of a shard | Partition deleted or ownership transferred |
| **Operator-wide** | Node-level general statistics | Follows operator lifecycle or business policy |

When partitioning state by key, specify whether keys are globally unique or only unique per tenant/source. If keys are only unique within a tenant, the state key may need to be `(tenantId, key)`. Otherwise, two tenants sharing an ID could overwrite each other's state.

Per-partition state also depends on ownership. When a partition moves to another worker, state must transfer or restore from the backend before the new worker processes matching inputs.

## 4. Distinguishing TTL and retention types

No single TTL suits all state. Specify which reference point TTL measures from and which events refresh it.

### 4.1. Inactivity/idle TTL

An entry expires if untouched for a duration.

~~~text
expired when:
  now - lastUpdated >= idleTTL
~~~

For example, a session stays active for 30 minutes after the last activity. Each valid event updates `lastUpdated`, resetting the inactivity deadline.

Specify whether reads refresh TTL or only writes do. If a dashboard polls state continuously, refresh-on-read can prevent entries from ever expiring despite zero business events.

### 4.2. Absolute TTL from creation

An entry expires after a fixed duration from creation time, regardless of updates or reads.

~~~text
expired when:
  now - createdAt >= absoluteTTL
~~~

This fits temporary tokens, intermediate results, or fixed-lifetime metadata. Even if an entry is updated frequently, do not accidentally reset TTL on writes if it must expire relative to creation time.

### 4.3. Event-time retention

In stream processing, state can be retained by event time. For example, window 10:00–10:05 is held until the watermark passes window end plus allowed lateness.

~~~text
state can be finalized when:
  watermark >= windowEnd + allowedLateness
~~~

Watermarks indicate engine event-time progress, not an absolute guarantee no older events remain. If an event arrives after finalization and cleanup, specify policy: drop, side output, correction, or reconciliation.

### 4.4. Business retention

Some state must be retained per regulation or business contract, independent of last access. For instance, idempotency keys must stay valid for the entire window clients may retry; reconciliation records must survive statutory retention periods.

Business retention typically requires durable expiry timestamps and controlled deletion. Do not substitute short cache TTLs.

### 4.5. Comparison

| Type | Start anchor | Refreshable? | Example |
|---|---|---|---|
| Idle TTL | Last update/activity | Per refresh rules | Inactive sessions |
| Absolute TTL | Creation time | Typically no | Temporary tokens |
| Event-time retention | Event time/window boundary | Follows watermark and lateness | Window aggregates |
| Business retention | Defined business milestone | Follows business rules | Idempotency, reconciliation |

Never write merely "TTL = 24 hours" in design docs. Specify 24 hours from creation, last write, last access, event time, or which business milestone.

## 5. Clocks and time units

For measuring elapsed durations within a single process, **`System.nanoTime()`** is preferable to wall-clock time because it measures elapsed time unaffected by system clock adjustments. Never persist `nanoTime` for durability or cross-machine comparison.

For expiry persisted to a database or compared across processes, store an absolute UTC timestamp (e.g., epoch milliseconds or timezone-aware timestamp). Account for clock skew across hosts and clock adjustments.

For event-time windows, use event timestamps and engine watermarks. Never replace watermarks with **`System.currentTimeMillis()`**, as processing time and event time carry different semantics.

Always specify units: seconds, milliseconds, or nanoseconds. A value of `30000` is 30 seconds in milliseconds, or just 30 microseconds in nanoseconds.

## 6. Bounding state capacity across dimensions

Capping key counts alone may be insufficient. A single key can hold a huge collection, many windows, or complex payloads.

| Limit | What it protects | Example |
|---|---|---|
| **Max keys/entries** | Cardinality | At most 1 million account keys |
| **Max bytes** | Total state footprint | Max 2 GiB state per partition |
| **Max value size** | Single entry | One join key holds max 1 MiB |
| **Max windows per key** | Temporal state | At most 20 open windows per account |
| **Max active sessions** | Concurrent sessions | Max 50,000 sessions |
| **Max timers** | Scheduled callbacks | Cap on registered timers |
| **Max pending updates** | State mutation backlog | Max 10,000 queued updates |
| **Checkpoint budget** | Snapshot overhead | Max snapshot size and duration |

Budget at the **node, partition, and operator-wide** levels. If each worker is allowed 1 GiB across 20 workers, total state can reach 20 GiB before accounting for checkpoints and recovery replicas.

### 6.1. Estimating entry counts

Suppose a pipeline creates 1,500 new keys per second and retains each key for 10 minutes:

~~~text
activeKeys ≈ 1,500 × 600 = 900,000 keys
~~~

If each entry averages 160 bytes:

~~~text
stateBytes ≈ 900,000 × 160
           = 144,000,000 bytes
           ≈ 137.3 MiB
~~~

This is only an estimate. Inside a JVM, object headers, `HashMap` tables, references, alignment, and allocators enlarge actual footprints. Serialized state backends also incur index, key-encoding, metadata, and write-amplification overhead. Measure with representative data and use P95/P99 entry sizes when payloads vary.

## 7. Capacity pressure does not mean state expired

This is a vital correctness decision.

Suppose deduplication state for an event must be kept 48 hours because producers can retry within that window. After 12 hours, memory fills up. Evicting the oldest entry to make room turns a valid retry during the next 36 hours into an apparent new event. Side effects can execute twice.

Therefore:

- **Expired state:** contractually invalid; safe to clean up.
- **Live state:** still needed for correctness; do not auto-evict merely due to full capacity.
- **Cache state:** regenerable and safe to evict if cache misses are acceptable.
- **Approximate state:** may lose accuracy under a published policy.
- **Durable business state:** must be kept per business retention and deleted in a controlled manner.

When capacity hits its limit while state remains live, consider options in system-appropriate order:

1. Clean up expired state.
2. Compress or compact representations without altering semantics.
3. Spill state to durable storage.
4. Add partitions/workers if state can be distributed.
5. Apply backpressure or slow down sources.
6. Reject/admission-control new load when safe capacity is exhausted.
7. Evict live state only if business rules allow and a clear recovery policy exists.

Never default to LRU eviction for correctness-critical state. LRU reflects recent access, not whether an event can still replay.

## 8. Cleanup: lazy, eager, and compaction

Logically expired state can be cleaned up in several ways:

- **Lazy cleanup:** check expiry on key read/write; delete immediately upon access if expired.
- **Periodic cleanup:** run background tasks scanning for expired entries.
- **Timer-based cleanup:** register per-key/window/session timers.
- **Backend TTL/compaction:** storage marks expired entries and reclaims space during compaction.
- **Partition cleanup:** delete all state when a partition or scope ends.

Each approach carries trade-offs:

| Cleanup method | Pros | Cons |
|---|---|---|
| Lazy | Low background work | Unaccessed entries occupy space indefinitely |
| Periodic scan | Simple, batchable | Large scans cause CPU/I/O spikes |
| Timer | Cleans close to expiry | Too many timers consume state and scheduler overhead |
| Compaction | Suits log-structured backends | Physical disk usage drops only after compaction runs |
| Partition cleanup | Fast bulk deletion | Safe only when the whole partition truly ends |

Designs often combine approaches: check expiry on reads for semantic correctness, run periodic cleanup to reclaim unaccessed entries, and rely on backend compaction to free physical bytes.

Avoid scanning the entire state in one giant sweep during peak traffic. Batch work, bound execution time, or shard scans across partitions.

## 9. State backends: RAM, local disk, or shared store?

| Backend | Characteristics | Best suited when |
|---|---|---|
| **In-memory** | Low latency, simple, lost on restart without snapshots | Temporary, regenerable, or demo state |
| **Embedded/local disk** | State near worker, supports snapshots/compaction | Large state needing fast per-partition access |
| **Remote key-value/database** | Shared across instances, can be durable | Multiple workers need shared state or durability |
| **Append-only log + materialized state** | Retains change history and replayability | Event sourcing, auditing, and recovery |

No backend fits every workload. Evaluate latency, throughput, consistency, durability, checkpoint cost, backup/restore capability, migration, and operational complexity.

If state resides in RAM yet must survive restarts, reliable checkpointing/snapshots or source reconstruction is mandatory. If state sits in a remote store, bound requests, size connection pools, and handle network errors; a shared store does not automatically eliminate race conditions.

## 10. Checkpointing, restore, and retention must align

Checkpoints save state at a processing progress boundary. On recovery, state must match the corresponding input offset/sequence.

~~~mermaid
flowchart LR
    I["Input offset k"] --> P["Stateful operator"]
    P --> S["State version k"]
    P --> O["Output / sink"]
    S --> C["Checkpoint"]
    I --> C
    C --> R["Restore state + offset"]
    R --> N["Continue from next input"]
~~~

If a checkpoint captures state reflecting event E while the offset still allows re-reading E, E may be double-applied. If the offset advances past state, events can be skipped.

TTLs also need restore rules:

- If storing **absolute expiry timestamps**, entries may have expired during downtime; restore must evaluate expiry against the chosen clock.
- If storing **remaining TTL**, specify whether downtime counts toward TTL.
- With **event-time state**, restore watermarks and associated timers.
- With **business retention**, never reset retention simply because a job restarted.
- With **idle TTL**, specify whether downtime counts as inactivity.

Checkpoints can temporarily spike storage because snapshots and active state coexist. Budget for checkpoint storage, incremental snapshots, and compaction.

## 11. State migration during scale out/in

When a partition moves to another worker, state and its metadata must travel together.

A safe procedure typically includes:

1. Identifying partitions/key ranges to move.
2. Pausing new input delivery to the old owner or setting a handoff boundary.
3. Snapshotting state consistently with offsets/sequences.
4. Transferring state, timers, watermarks, and required TTL metadata.
5. Restoring on the new owner and verifying schema/version.
6. Switching ownership and resuming input consumption.
7. Monitoring duplicates, late events, lag, and recovery duration.

Do not transfer aggregate values alone. Window state may hold timers, triggers, watermarks, and allowed-lateness metadata. Dedup stores need expiry timestamps. Missing this metadata causes restored state to live too long or vanish prematurely.

## 12. Schema evolution and state compatibility

Long-lived state can span many deployments. When state structure changes, new code must read old state or run a migration step.

Old state example:

~~~json
{
  "accountId": "AC-7",
  "totalMinor": 125000
}
~~~

New state adding transaction count:

~~~json
{
  "accountId": "AC-7",
  "totalMinor": 125000,
  "transactionCount": 3
}
~~~

Define defaults/migrations for new fields, handling of removed/changed fields, and rollback plans. For large state stores, migrating everything at once can spike I/O and prolong downtime; consider lazy per-key migration or partitioned migration jobs.

Every snapshot/state record should carry a schema version or equivalent metadata so decoders know how to parse it. Never reuse a field number or repurpose an old field without a compatibility plan.

## 13. Java 17 example: keyed state with idle TTL and key limit

The example below illustrates a single-JVM state store:

- State is created when a key first arrives.
- Every update refreshes idle TTL.
- Expired entries are purged before adding a new key.
- If still full of live entries, adding a new key is rejected.
- Live state is never silently evicted.

~~~java
import java.time.Duration;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.OptionalLong;

public class BoundedStateStoreDemo {
    record Entry(long totalMinor, long lastUpdatedNanos) {}

    static final class CapacityExceededException
            extends RuntimeException {
        CapacityExceededException(String message) {
            super(message);
        }
    }

    static final class KeyedStateStore {
        private final Map<String, Entry> states = new HashMap<>();
        private final long idleTtlNanos;
        private final int maxKeys;

        KeyedStateStore(Duration idleTtl, int maxKeys) {
            if (idleTtl.isZero() || idleTtl.isNegative() || maxKeys <= 0) {
                throw new IllegalArgumentException("Invalid TTL/capacity");
            }
            this.idleTtlNanos = idleTtl.toNanos();
            this.maxKeys = maxKeys;
        }

        // Every successful update refreshes idle TTL.
        synchronized long add(
                String key, long amountMinor, long nowNanos) {
            if (key == null || key.isBlank() || amountMinor <= 0) {
                throw new IllegalArgumentException("Invalid input");
            }

            expireIdleEntries(nowNanos);

            Entry previous = states.get(key);
            if (previous == null && states.size() >= maxKeys) {
                throw new CapacityExceededException(
                        "State store is full; refusing to evict live keys");
            }

            long oldTotal = previous == null ? 0 : previous.totalMinor();
            long newTotal = Math.addExact(oldTotal, amountMinor);
            states.put(key, new Entry(newTotal, nowNanos));
            return newTotal;
        }

        synchronized OptionalLong get(String key, long nowNanos) {
            Entry entry = states.get(key);
            if (entry == null) {
                return OptionalLong.empty();
            }

            if (isExpired(entry, nowNanos)) {
                states.remove(key);
                return OptionalLong.empty();
            }

            // Reads do not refresh TTL in this example.
            return OptionalLong.of(entry.totalMinor());
        }

        synchronized int cleanup(long nowNanos) {
            return expireIdleEntries(nowNanos);
        }

        private int expireIdleEntries(long nowNanos) {
            int removed = 0;
            Iterator<Map.Entry<String, Entry>> iterator =
                    states.entrySet().iterator();

            while (iterator.hasNext()) {
                Entry entry = iterator.next().getValue();
                if (isExpired(entry, nowNanos)) {
                    iterator.remove();
                    removed++;
                }
            }
            return removed;
        }

        private boolean isExpired(Entry entry, long nowNanos) {
            // Suitable for elapsed-time checks within the same process.
            return nowNanos - entry.lastUpdatedNanos() >= idleTtlNanos;
        }

        synchronized int size() {
            return states.size();
        }
    }

    public static void main(String[] args) {
        long second = 1_000_000_000L;
        KeyedStateStore store =
                new KeyedStateStore(Duration.ofSeconds(10), 2);

        System.out.println(store.add("AC-1", 100_000, 0));
        System.out.println(store.add("AC-2", 50_000, second));

        try {
            store.add("AC-3", 20_000, 2 * second);
        } catch (CapacityExceededException ex) {
            System.out.println("Rejected: " + ex.getMessage());
        }

        // After 11 seconds, both AC-1 and AC-2 have been idle past TTL.
        System.out.println("Expired entries: "
                + store.cleanup(11 * second));

        System.out.println(store.add("AC-3", 20_000, 11 * second));
        System.out.println("Active keys: " + store.size());
        System.out.println("AC-3 total: "
                + store.get("AC-3", 12 * second).orElseThrow());
    }
}
~~~

Save as **BoundedStateStoreDemo.java**, then run **javac BoundedStateStoreDemo.java** and **java BoundedStateStoreDemo** (Java 17 or later). Sample output:

~~~text
100000
50000
Rejected: State store is full; refusing to evict live keys
Expired entries: 2
20000
Active keys: 1
AC-3 total: 20000
~~~

**What the example illustrates:**

- The store holds at most two keys.
- TTL is 10 seconds from the last update.
- Adding AC-3 at second 2 finds AC-1 and AC-2 still live, so the operation is rejected.
- Cleaning up at second 11 finds both keys past idle TTL and removes them.
- AC-3 is then created successfully.

**Limitation:** this is an in-memory state store inside a single JVM, without checkpointing, persistence, distribution, timer backends, or event-time watermarks. **`System.nanoTime()`** is suitable only for elapsed time inside one process; never persist it to snapshots for post-restart comparison. Real systems must store expiry timestamps under a durable convention, or restore TTLs per published policy. Scanning the entire map during cleanup costs O(n), suitable only for demos or small state.

## 14. Observing state and alerting on capacity

Metrics to track per operator and partition:

| Metric | Meaning | Alert when |
|---|---|---|
| Active keys/entries | Live entries currently held | Growing steadily or exceeding budget |
| State bytes | Logical/physical footprint | Approaching quota |
| Entry size P95/P99 | Entry size distribution | Certain keys bloat abnormally |
| Oldest state age | Age of oldest entry | Exceeds expected retention |
| Expired entries | Count of expired entries | Spikes or cleanup stalls |
| Cleanup lag | Gap between expire and cleanup | Physical space stops shrinking |
| Eviction/rejection count | Dropped state or rejected updates | Rises unexpectedly |
| Checkpoint bytes/duration | Snapshot overhead | Trends upward over time |
| Restore duration | Recovery time | Exceeds recovery objective |
| Migration bytes/time | Partition transfer cost | Rebalance drags on |
| Late-event count | Events arriving past watermark/finality | Spikes abnormally |
| State update failures | Errors updating state | Risks corrupting progress |

Alert on both **utilization ratio** and **growth trend**. Steady state growth forecasts trouble before hitting 100% capacity. On log-structured backends, track both logical size and physical disk size; tombstone deletes may not free bytes until compaction runs.

## 15. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Writing "TTL 24h" without an anchor | Producers and consumers interpret differently | Specify create time, last write, event time, or business time |
| Using idle TTL for business-retained state | Low-activity keys deleted while still needed | Retain per business contract |
| Using processing-time TTL for event-time windows | State purged before valid late events arrive | Watermark + allowed lateness |
| Evicting via LRU when full | Retries/replays repeat side effects | Keep live state; spill, backpressure, or reject |
| Bounding only key count | One key holds a massive collection | Bound bytes/value size/windows per key |
| Expiring logically without physical cleanup | Physical storage keeps growing | Lazy/periodic cleanup and compaction |
| Sweeping all state in one huge batch | CPU/I/O and latency spikes | Batch or shard cleanup by partition |
| Unintended TTL refresh on read | Entries never expire | Explicitly define refresh-on-read vs. write-only |
| Restoring state while resetting TTL | State outlives retention | Persist expiry or apply downtime policy |
| Migrating state without timers/watermarks | Windows/sessions misbehave post-migration | Transfer full metadata and progress |
| State checkpoint misaligned with offset | Lost or double-processed inputs | Consistent snapshot of state + input progress |
| Evicting live state on capacity pressure | Incorrect business results | Explicit capacity failure policy |

## 16. Process for designing state lifecycle and capacity

Before implementing a stateful node, define:

1. **State scope:** operator-wide, key, partition, window, or session?
2. **State schema:** fields, types, versions, and defaults?
3. **Lifecycle:** when are create, update, finalize, expire, and cleanup triggered?
4. **TTL semantics:** idle, absolute, event-time, or business retention? Do reads refresh?
5. **Late/replay horizon:** how long can sources replay or deliver late?
6. **Capacity:** max keys, bytes, value sizes, timers, windows, and checkpoint budgets?
7. **Capacity pressure:** expire cleanup, spill, backpressure, reject, or permitted eviction?
8. **Backend:** RAM, local disk, or remote store? What durability and consistency?
9. **Recovery:** how are state, offsets, watermarks, timers, and TTLs restored?
10. **Migration:** how are partition ownership and state handed off?
11. **Observability:** which metrics warn early of state growth, cleanup lag, and slow restores?
12. **Testing:** test large state, hot keys, clocks/late events, crashes, replays, expiry, and full capacity.

A solid state contract states not only what state holds, but **who owns it, how long it lives, how big it can grow, and what happens when space runs out**.

## 17. Applied exercise

A payment event pipeline has the following requirements:

- Deduplication state keyed by `(tenantId, eventId)`.
- Producers may retry for up to 48 hours.
- Each tenant can emit 2,000 new events per minute.
- Each entry averages 180 bytes in initial estimates.
- The system runs 4 workers, with state partitioned by tenant.
- Total state memory allocated is capped at 512 MiB for the entire operator.

**Questions:**

1. Why does a 6-hour TTL fail the 48-hour retry requirement?
2. Keeping 2,000 keys/minute for 48 hours for one tenant, what is the max key count assuming constant rate?
3. What is the estimated state payload in bytes/MiB for that key count, excluding overhead?
4. Should the oldest entries be evicted upon hitting 512 MiB?
5. If cleanup runs only every 10 minutes, what can happen to physical storage?
6. When scaling from 4 to 8 workers, what metadata must migrate alongside dedup keys?
7. If a checkpoint is restored after 12 hours of downtime, how should TTL be calculated?

**Suggested answers:**

1. Valid retries can arrive after 6 hours and within 48 hours; deleted keys will no longer block duplicate processing.
2. 2,000 × 60 × 48 = 5,760,000 keys for one tenant, assuming a continuous constant rate.
3. 5,760,000 × 180 = 1,036,800,000 bytes, about 988.8 MiB, excluding overhead. One tenant alone exceeds the 512 MiB budget under these assumptions; reassess rates, retention, representation, quotas, or backend.
4. No, if entries remain within the retry horizon and are required for correctness. Spill to disk, expand/partition capacity, apply backpressure, or reject per policy.
5. Expired entries may still occupy physical space until the next cleanup sweep; cleanup lag can fill the state backend even as live entry counts drop.
6. Dedup key/value, expiry metadata, partition ownership, checkpoint/offset progress, and schema version; any timers must also move.
7. Follow the published policy: absolute expiry may expire during downtime; idle TTL may or may not count downtime; event-time retention requires restoring watermarks. Never arbitrarily reset TTL on restart.

### Key takeaways

**State needs an explicit lifecycle, multi-dimensional capacity bounds, and semantically sound retention.** Distinguish idle TTL, absolute TTL, event-time retention, and business retention; distinguish expired state from mere memory pressure. Clean up state only when the contract allows, cap both keys and bytes, and coordinate cleanup with checkpointing, restore, and migration. Under capacity pressure with live state, backpressure, spilling, or rejection is safer than silently deleting data needed for correctness.