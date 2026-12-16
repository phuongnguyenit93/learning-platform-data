# Joining Unbounded Streams Without Bounding Pending Data

## Lesson Objectives

In **Dataflow Programming**, joining two data streams typically requires retaining records from one side while waiting for matching records from the other side. If the two streams lack time bounds, state retention, or a policy for unmatched records, pending memory can grow continuously. A pipeline may run smoothly for a few minutes and then over hours steadily increase heap, checkpoints, disk usage, and latency until workers become unstable.

The problem is not just queues. A join operator maintains its own state per key, window, and wait duration. Bounded input queues still fail to protect join state if the operator keeps accumulating unmatched records. Conversely, setting an arbitrary TTL just to shrink state can evict records that are still entitled to match under the contract.

After this lesson, learners can:

- Explain why stream-stream joins can produce unbounded state.
- Distinguish equi-joins, interval/window joins, stream-table joins, and temporal joins.
- Estimate retained record counts and bytes from input rates and retention times.
- Identify hot keys, rate skew between streams, and output fan-out.
- Use event time, watermarks, and allowed lateness to determine when state is safe to clean up.
- Distinguish resource TTL from semantic bounds of the join.
- Design bounded state, backpressure, overflow, and late-data policies.
- Test duplicates, out-of-order events, idle partitions, recovery, and state cleanup.
- Monitor join state, unmatched record age, output cardinality, and checkpoint cost.

## 1. Why Can Joining Two Streams Retain Unbounded Data?

With finite tables, a join can read both sides, match by key, and finish. With two unbounded streams, a record on the left side may need to wait for a matching record on the right side arriving in the future.

~~~mermaid
flowchart LR
    L["Left stream"] --> JL["Join state: left"]
    R["Right stream"] --> JR["Join state: right"]
    JL --> J["Join operator"]
    JR --> J
    J --> O["Joined output"]
~~~

Example:

- Stream A receives `OrderCreated` events.
- Stream B receives `PaymentAuthorized` events.
- Join on `orderId`.

If an order has no payment yet, the operator must hold the order to wait. If payment never arrives, the order can sit in state forever. If payment arrives hours later, retention must be long enough to still match per contract.

### Time-unbounded equi-join

With a key-only join:

~~~text
orders JOIN payments ON orders.orderId = payments.orderId
~~~

If any future payment can match an old order, the operator cannot know on its own when an old order can no longer match. Without extra rules such as windows, versioned tables, tombstones, or retention, historical state grows over time.

### One side faster than the other

Suppose orders arrive fast while payments arrive slowly or drop. Order join state grows even if the queue between source and operator is bounded. If the payment stream pauses, pending records keep accumulating until backpressure or state limits kick in.

### Not only unmatched records must be kept

In one-to-many or many-to-many joins, one record can match multiple later records. Even after an initial match, the operator may have to retain that record until the join window closes to catch further valid matches.

Thus, you cannot always delete a record immediately after its first match.

## 2. Distinguishing Streaming Join Types

| Join type | How it matches | State retained | Typical bounds |
|---|---|---|---|
| Stream-stream equi-join | Same key, no time bound | History per key | Retention/TTL or changelog table semantics |
| Window join | Same key within one window | Records of open windows | Window size, watermark, allowed lateness |
| Interval join | Timestamps within a relative range | Records still eligible to match within interval | Before/after bounds and watermark |
| Stream-table join | Stream lookup against current table/state | Table/cache or needed versions | Table lifecycle, version retention |
| Temporal/versioned join | Match by key and version effective at event time | Version history still queryable | Version retention and time bounds |
| Outer join | Retain records to decide whether a match exists | Records not yet proven unmatched | Watermark/timeout and late policy |

### Pick the right semantics before setting TTL

Window joins and interval joins have natural time bounds. A time-unbounded equi-join has no basis to evict history on its own if the contract allows matching records arriving at any time.

If the business actually only needs to match orders with payments within 24 hours, express that bound as an interval/window contract. Do not merely set a 24-hour TTL on the state backend and assume that defines business semantics.

### Stream-table join

When joining a stream with a dimension table, the operator may only need the latest record per key. Still, clarify:

- Does the table have a changelog or only a snapshot?
- Are events joined against the version at processing time or event time?
- Are updates and deletes propagated to the operator?
- How stale can the cache be?
- Upon restore, which snapshot/version is used?

If version history is required, keeping only the latest value will change results.

## 3. Estimating Join State from Rates and Retention Time

A first-order estimate for left-side state:

\[
N_L \approx \lambda_L \times T_L
\]

where:

- \(N_L\): average number of left records retained.
- \(\lambda_L\): rate of left records needing retention, in records/second.
- \(T_L\): average duration a record must wait before matching or expiring as unmatchable.

Similarly:

\[
N_R \approx \lambda_R \times T_R
\]

### Example

Suppose:

- Orders arrive to be retained at 2,000 records/second.
- Payments arrive to be retained at 1,500 records/second.
- Each side waits an average of 120 seconds.

Average state record count:

\[
N_L + N_R \approx (2{,}000 + 1{,}500) \times 120 = 420{,}000
\]

If each record after deserialization and state metadata takes an average of 1.5 KiB:

\[
M \approx 420{,}000 \times 1.5\,KiB \approx 615.2\,MiB
\]

This estimates raw state payload. Add indexes, hash tables, serialization buffers, checkpoint overhead, object references, and runtime copies.

### Measure percentiles instead of averages alone

Record sizes and wait durations can be heavily skewed. Some keys carry huge event volumes, or some records have late counterparts. When budgeting, measure:

- p50/p95/p99 record size.
- p50/p95/p99 unmatched age.
- State bytes per partition and per key group.
- Active key count.
- Pending records on the largest key.
- Fraction of records expiring unmatched.

### Output cardinality

For a key in a window with \(n_L\) left records and \(n_R\) right records, a many-to-many join can emit up to:

\[
N_{output} = n_L \times n_R
\]

A hot key with 1,000 orders and 800 payments in one interval can emit up to 800,000 output pairs. Bounding state does not automatically bound output explosion; verify cardinality and business uniqueness rules.

## 4. Windows, Intervals, and Retention

### Window join

A window join matches only records with the same key falling in the same time window.

~~~mermaid
flowchart TD
    L["Left events"] --> W["Window assignment"]
    R["Right events"] --> W
    W --> J["Join matching keys in window"]
    J --> O["Joined records"]
    W --> C["Cleanup after completeness frontier"]
~~~

Example 5-minute tumbling window:

- Order and payment must fall into the same 5-minute window.
- Once the window closes and allowed lateness expires, state can be cleaned up.
- Events arriving after cleanup are handled per late-data policy.

Windows clarify matching bounds, though longer windows increase state and latency.

### Interval join

An interval join uses a relative time range between two events. Example:

~~~text
payment.eventTime ∈
[order.eventTime - 10 minutes,
 order.eventTime + 2 hours]
~~~

An order can match a payment occurring up to 10 minutes earlier or up to 2 hours later. This range is a business rule and the basis for calculating retention.

### Retention on the two sides can differ

For an asymmetric interval join:

- Left records wait for right records up to the future bound.
- Right records wait for left records up to the backward bound.

Do not assume both sides share the same TTL. Determine cleanup times from interval bounds and the opposite stream's watermark.

For example, if the condition is:

~~~text
left.time - 10 minutes <= right.time
right.time <= left.time + 2 hours
~~~

then a left record at time `t` can no longer match once the right watermark passes `t + 2 hours`, plus allowed lateness per policy. A right record at time `t` can no longer match once the left watermark passes `t + 10 minutes`, plus allowed lateness per policy.

This follows from the stated interval; specific runtimes may define watermark cleanup and boundary inclusivity differently. Check your engine's semantics and test right at boundary timestamps.

### TTL does not replace window semantics

Processing-time TTL can expire records during outages or consumer slowdowns even while event time remains inside the valid interval. Conversely, overly long TTL retains records long after watermarks prove no valid match remains.

Separate clearly:

- **Semantic retention:** how long a record remains eligible to match.
- **Resource TTL:** runtime resource-bounding and cleanup policy.

Both values must align, yet resource TTL must never silently alter join results.

## 5. Event Time, Watermarks, and Late Events

### Event time and processing time

- Event time is when the event actually happened according to source data.
- Processing time is when a worker processes the record.

For event-time joins, late-arriving records can still be valid. Using processing-time timeouts to evict state can drop valid matches during broker lag or network outages.

### Watermarks

A watermark is a time-progress signal indicating the runtime believes events prior to a timestamp have mostly arrived per source policy.

With two inputs, the combined watermark is typically governed by the slower input. If one partition goes silent and the runtime does not mark it idle, the watermark can stall and join state will not clean up.

### Idle partitions

When a partition has no data, decide whether the runtime should mark it idle. Marking idle lets watermarks advance, though late records from that partition may then be treated as late. Test:

- Inactivity duration before marking idle.
- Watermark handling when the partition resumes.
- Whether late events are accepted, side-output, or rejected.
- Whether corrections/retractions can be emitted for already-emitted outputs.

### Allowed lateness

Allowed lateness lets events arrive for an extra grace period after the watermark. It extends state retention and can trigger updates to previously emitted outputs.

For cleanup, determine:

- Which watermark decides a record can no longer match?
- How is allowed lateness added to the interval/window?
- Where are late events routed after cleanup?
- Does downstream understand updates/retractions?

### Watermarks are not wall-clock time

A watermark tracks logical progress based on event time and source policy. Never replace it with `Instant.now()` when deciding event-time join cleanup.

## 6. Stalled Watermarks and Rate Skew Between Streams

One input can run much faster than the other. Join state for the fast side grows while the operator waits for the slow side's watermark.

~~~mermaid
flowchart LR
    A["Fast input"] --> J["Join state grows"]
    B["Slow / idle input"] --> J
    B -. "watermark stalls" .-> J
    J --> S["State / checkpoint pressure"]
~~~

### Symptoms

- Large gap between input rates on the two sides.
- Watermark stalled on one side.
- Growing unmatched record age.
- Growing state bytes over time.
- Rising checkpoint duration.
- Rising disk state or compaction backlog.
- Join output drops even as input rises.

### How to investigate

1. Compare input rates per partition and key.
2. Inspect watermarks per input/partition.
3. Find idle, lagging, or backpressured partitions.
4. Measure unmatched records and oldest unmatched age per side.
5. Check abnormal event timestamps or clock skew.
6. Cross-check broker lag and downstream latency.

### Do not merely raise state limits

Raising state limits delays failure without fixing the root cause if watermarks are stalled or one stream stopped emitting. Fix the slow source, idle policy, partition skew, or retention contract.

## 7. Hot Keys and Skew in Joins

Keyed joins partition data so both sides sharing a key land on the same operator instance. If one key appears far too often, that partition can hold most of the state and CPU load.

### Causes

- One tenant or customer generates unusually high traffic.
- Null/default keys funnel too many records into one partition.
- Poor hash distribution.
- One key has many duplicate or retried records.
- Overly broad join conditions producing many matches.

### How to detect

Track:

- State bytes per partition/key group.
- Max/median records per key.
- Join output count per key group.
- CPU and processing latency per subtask.
- Queue depth and watermark lag per partition.

Do not expose raw customer IDs as metric labels when cardinality is high. Log masked keys or use controlled top-N diagnostics.

### Key salting

Salting splits a hot key into multiple subkeys to increase parallelism. For joins, both sides must use compatible salting rules so matching records still meet.

If the two sides salt independently, valid matches scatter to different partitions and never meet. If one side is replicated across all salts, outputs can multiply. You must prove:

- Deterministic salt generation.
- How both sides are partitioned/replicated.
- Zero missed matching pairs.
- Zero duplicate outputs beyond the multiplicity contract.
- Sufficient state and budget in any final merge.

Do not apply salting as a mere routing change without join-equivalence tests.

## 8. Join Keys, Nulls, and Multiplicity

### Keys need stable semantics

Specify:

- Data types and canonical representation.
- Trimming/case folding/normalization.
- Meaning of null and missing fields.
- How schema versions affect keys.
- Whether hashing/serialization stays stable across restarts and rescales.

In SQL, `NULL = NULL` typically does not evaluate to true; some APIs or custom operators handle nulls differently. Do not rely on assumptions without defining the contract.

### Duplicate inputs

If an at-least-once source replays the same event, joins can emit duplicate outputs. One duplicate on the left can match multiple right records and multiply outputs.

If business logic requires deduplication:

- Use stable event IDs.
- Deduplicate before joining or inside state per contract.
- Keep deduplication retention long enough to cover replays.
- Do not deduplicate purely by payload equality if two valid distinct events can look identical.

### One-to-one or many-to-many?

Business stakeholders may assume one payment per order, yet actual data may contain authorizations, captures, refunds, or retry events. Define cardinality explicitly:

- One-to-one.
- One-to-many.
- Many-to-one.
- Many-to-many.

If uniqueness is required, assert it as an invariant and route violations for handling. Never silently pick the first or last record unless specified by contract.

## 9. Inner Joins and Outer Joins Conclude at Different Times

### Inner join

Emits output only when a match is found. Unmatched records can be kept until no valid match can arrive; afterward they can be cleaned up or routed per policy.

### Left outer join

An unmatched left record cannot immediately emit with a null right side if a match may arrive later. The operator must wait until the watermark/interval proves no valid match remains.

### Full outer join

Must track unmatched records on both sides. State can exceed an inner join because both unmatched sets must be held.

### Output corrections

Some engines emit provisional results and later update/retract them when late events arrive. Downstream must support changelogs/retractions. If the sink is append-only, corrections can produce corrupted or duplicate data.

## 10. Backpressure and Bounding Join State

Backpressure throttles record entry into the operator, yet three locations must be separated:

1. Queue before the join.
2. Join state awaiting matches.
3. Output buffer after the join.

Bounding the queue does not automatically bound join state. Join state needs its own budgets for records, bytes, keys, and retention.

### Layers of protection

| Layer | Limit | Action when threshold hit |
|---|---|---|
| Source | Rate, partition lag | Pause/slow polling or quota |
| Input queue | Records and bytes | Backpressure/reject per contract |
| Join state | Total bytes, records, per-key | Pause, spill, or route overflow |
| In-flight join output | Concurrent emits/writes | Reduce demand and bound output buffer |
| State backend | Disk/quota/checkpoint | Alert, throttle, or fail cleanly |

### Overflow policy

When join state hits its limit:

- Pause inputs if the source supports it and semantics allow.
- Lower upstream demand.
- Spill to storage with quotas and durability contracts.
- Reject/quarantine new records and emit alerts.
- Route unmatched/late records to a side output or DLQ per business policy.
- Stop the job cleanly if continuing would corrupt data.

Never silently drop or evict the oldest record just to keep the process alive if that record is still eligible to match.

### Fairness between the two inputs

If only one side is polled continuously, state can skew heavily toward that side. You may need fetch-rate limits, balanced input consumption, or pausing whichever side grows state too fast. Still, pausing must be designed alongside watermarks and source semantics so progress does not deadlock.

## 11. Checkpoints and State Backends

Join state often dominates checkpoint size when windows are long, key cardinality is high, or unmatched records accumulate.

Track:

- State bytes per input side.
- Checkpoint size and duration.
- Snapshot/restore throughput.
- Incremental state churn.
- Compaction and disk I/O.
- Expired/unmatched records cleaned up.

### Heap state vs. disk state

Moving state from heap to RocksDB or a disk-backed backend reduces heap pressure yet does not make unbounded state safe. Disk, compaction, checkpoints, and restores still have limits.

### Recovery

After restart:

- Restore state accurately for both sides.
- Restore source offsets/positions consistently.
- Restore watermarks/timers if supported by the runtime.
- Do not prematurely expire records still eligible to match.
- Do not replay committed side effects beyond the delivery contract.

### Rescaling

When changing parallelism, state across key groups must be redistributed. Test hot keys, key serialization, and pending records before and after rescaling.

## 12. Common Mistakes When Joining Two Streams

| Mistake | Consequence | Remedy |
|---|---|---|
| Time-unbounded equi-join | State grows continuously | Define windows/intervals/retention |
| Arbitrary TTL | Drops valid matches | Tie retention to business semantics |
| Bounding only the input queue | Join state still bloats | Separate budget for join state |
| Stalled watermark | Cleanup never runs | Inspect slow inputs/idle partitions |
| Using processing time for event-time joins | Valid records expire prematurely | Use watermarks/event-time frontiers |
| Ignoring hot keys | One subtask OOMs | Skew metrics, key strategies, proven salting |
| Null keys landing on one partition | Hot partition and wrong matches | Define null semantics |
| Deleting records after first match | Loses many-to-many outputs | Retain until window/interval closes |
| Outer join emitting nulls too early | Late matches create conflicts | Wait for watermark/timeout per contract |
| Unhandled source duplicates | Duplicate join outputs | Event identities and deduplication |
| Incompatible salting across sides | Missed matching pairs | Deterministic compatible routing |
| Watching only heap | Disk/checkpoints keep growing | Monitor state backends and checkpoints |
| Silent eviction when full | Lost records | Explicit overflow/late-data policies |
| Skipping restore/rescale tests | Lost or duplicated state/outputs | Stateful recovery tests |

## 13. Java 17: Key-Bounded Pending State

The example below demonstrates a buffer holding records awaiting matches. It caps total records and per-key records. Callers supply expiration timestamps computed from join semantics; for event-time joins, this timestamp must be based on watermarks/intervals/allowed lateness. The example does not replace a full join engine or checkpointed state backend.

~~~java
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class BoundedPendingByKey<K, V> {
    private record Pending<V>(V value, Instant expiresAt) {}
    record Expired<K, V>(K key, V value) {}

    private final Map<K, Deque<Pending<V>>> pending = new HashMap<>();
    private final int maxTotal;
    private final int maxPerKey;
    private int total;

    BoundedPendingByKey(int maxTotal, int maxPerKey) {
        if (maxTotal <= 0 || maxPerKey <= 0 || maxPerKey > maxTotal) {
            throw new IllegalArgumentException("Invalid state limits");
        }
        this.maxTotal = maxTotal;
        this.maxPerKey = maxPerKey;
    }

    synchronized boolean add(K key, V value, Instant expiresAt) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(value);
        Objects.requireNonNull(expiresAt);

        Deque<Pending<V>> entries = pending.get(key);
        if (total >= maxTotal ||
                (entries != null && entries.size() >= maxPerKey)) {
            return false;
        }

        if (entries == null) {
            entries = new ArrayDeque<>();
            pending.put(key, entries);
        }
        entries.addLast(new Pending<>(value, expiresAt));
        total++;
        return true;
    }

    synchronized List<V> valuesFor(K key) {
        Deque<Pending<V>> entries = pending.get(key);
        if (entries == null) {
            return List.of();
        }
        return entries.stream().map(Pending::value).toList();
    }

    synchronized List<Expired<K, V>> expireThrough(Instant safeThrough) {
        Objects.requireNonNull(safeThrough);
        List<Expired<K, V>> expired = new ArrayList<>();
        Iterator<Map.Entry<K, Deque<Pending<V>>>> keys =
            pending.entrySet().iterator();

        while (keys.hasNext()) {
            Map.Entry<K, Deque<Pending<V>>> keyEntry = keys.next();
            Iterator<Pending<V>> values = keyEntry.getValue().iterator();

            while (values.hasNext()) {
                Pending<V> item = values.next();
                if (!item.expiresAt().isAfter(safeThrough)) {
                    expired.add(new Expired<>(keyEntry.getKey(), item.value()));
                    values.remove();
                    total--;
                }
            }

            if (keyEntry.getValue().isEmpty()) {
                keys.remove();
            }
        }
        return List.copyOf(expired);
    }

    synchronized int pendingCount() {
        return total;
    }
}
~~~

Callers must invoke `expireThrough` with the current completeness frontier and handle the returned list before continuing admission. `add` does not auto-evict expired records because silent deletion would lose the chance to route them to an unmatched/late side output.

### How to use inside a join operator

1. Determine the expiration frontier from the appropriate window/interval and watermark.
2. Call `expireThrough` as the completeness frontier advances.
3. Route expired records to an unmatched/late side output per contract.
4. When a new record arrives, find all same-key records still within the interval.
5. Emit every valid matching pair per the multiplicity contract.
6. Add the new record to state if it can still match future events.
7. If `add` returns false, execute an observable overflow policy; do not discard records silently.

### What the example leaves unaddressed

The buffer bounds item count, not bytes; production needs byte budgets and max record sizes. It also uses an in-memory map without checkpoints/restore, partitioning, or concurrent state backends. Expiration is only safe when callers compute bounds from true semantics; do not pass arbitrary wall-clock times for event-time joins.

## 14. Java 17: Testing Per-Key Limits, Global Limits, and Expiration

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

class BoundedPendingByKeyTest {
    @Test
    void enforcesPerKeyAndGlobalLimits() {
        Instant expiry = Instant.parse("2026-12-06T12:00:00Z");
        BoundedPendingByKey<String, String> state =
            new BoundedPendingByKey<>(3, 2);

        assertTrue(state.add("customer-1", "left-1", expiry));
        assertTrue(state.add("customer-1", "left-2", expiry));
        assertFalse(state.add("customer-1", "left-3", expiry));
        assertTrue(state.add("customer-2", "right-1", expiry));
        assertFalse(state.add("customer-3", "other-1", expiry));

        assertEquals(3, state.pendingCount());
        assertEquals(
            List.of("left-1", "left-2"),
            state.valuesFor("customer-1")
        );
    }

    @Test
    void returnsExpiredRecordsForExplicitRouting() {
        Instant start = Instant.parse("2026-12-06T12:00:00Z");
        BoundedPendingByKey<String, String> state =
            new BoundedPendingByKey<>(10, 5);

        assertTrue(state.add(
            "order-42", "unmatched-order", start.plusSeconds(10)
        ));
        assertTrue(state.expireThrough(start.plusSeconds(9)).isEmpty());

        List<BoundedPendingByKey.Expired<String, String>> expired =
            state.expireThrough(start.plusSeconds(10));

        assertEquals(1, expired.size());
        assertEquals("order-42", expired.get(0).key());
        assertEquals("unmatched-order", expired.get(0).value());
        assertEquals(0, state.pendingCount());
    }
}
~~~

The tests verify state never exceeds per-key/global bounds and expired records are returned for explicit routing. They do not prove a specific engine's watermark logic; that requires integration tests with real runtimes and source watermarks.

## 15. Testing Join State in Real Pipelines

### Cardinality and matching tests

- One left matches one right.
- One left matches many right.
- Many left match one right.
- Many-to-many within the same interval.
- Same key outside the interval.
- Null/missing keys per contract.
- Duplicate event IDs.
- Different keys with identical payloads.

Compare both output values and multiplicity. Do not compare only distinct outputs if the contract permits multiple matches.

### Event-time and watermark tests

- Events arriving in order.
- Left event arriving first, right event later.
- Right event arriving first, left event later.
- Events arriving right before/after the watermark.
- Events arriving within allowed lateness.
- Events arriving after the cleanup frontier.
- An input partition going idle then resuming.
- Skewed timestamps or clock skew.

### Skew and overload tests

- A hot key with thousands of records.
- Sudden rate spike on one side.
- One side stopping emission for an interval.
- Join output producing heavy fan-out.
- State hitting max total or max per-key.
- Spill storage nearly full.
- Slow or failing checkpoints.

### Recovery tests

1. Emit records on both sides.
2. Wait until join state holds unmatched records.
3. Trigger a checkpoint.
4. Emit more records and form some matches.
5. Stop a worker at a failure boundary.
6. Restore from checkpoint.
7. Replay records per source recovery semantics.
8. Compare outputs, state, unmatched side outputs, and side-effect ledgers.

## 16. Metrics and Alerts for Stream Joins

| Metric | Meaning |
|---|---|
| join_left_input_total | Records entering from the left side |
| join_right_input_total | Records entering from the right side |
| join_left_pending_records | Left records awaiting match |
| join_right_pending_records | Right records awaiting match |
| join_state_bytes | Bytes of join state |
| join_active_keys | Keys currently holding state |
| join_max_records_per_key | Largest pending count on any single key |
| join_unmatched_age | Age of unmatched records |
| join_match_total | Matched pairs found |
| join_output_total | Outputs emitted |
| join_late_event_total | Late events received |
| join_expired_unmatched_total | Records expired unmatched |
| join_overflow_total | Times state limits were hit |
| input_watermark_lag | Watermark lag per input |
| join_checkpoint_bytes | Checkpoint size of join state |

### Alerts should be trend-based

- State bytes climbing continuously across multiple window cycles.
- Unmatched age approaching retention bounds.
- One side's watermark stalled for an abnormal duration.
- Persistent input-rate imbalance between sides.
- One key/partition holding an excessive share of state.
- Sudden spike in overflows or late events.
- Checkpoint duration climbing alongside state size.

Do not use raw keys as metric labels when key cardinality is high. Use partitions, key groups, top-N diagnostics, or masked logs for detailed investigation.

## 17. Applied Exercises

### Exercise 1 — Unbounded equi-join

Two streams are joined on `customerId` with no time bound. Explain why state can grow forever and propose semantics to add.

### Exercise 2 — State estimation

Stream A runs at 4,000 records/second and Stream B at 2,500 records/second; each side retains records for 90 seconds on average. Estimate total state records. If each record takes 2 KiB, compute raw payload memory.

### Exercise 3 — Stalled watermark

One partition of the payment stream receives zero data for 20 minutes. The global watermark stalls and order state grows. Explain how to distinguish an idle partition from broker lag or a backpressured consumer.

### Exercise 4 — Interval join

Payments can arrive up to 5 minutes before an order or up to 90 minutes after an order. Determine until when records on each side must be kept and which watermark triggers cleanup.

### Exercise 5 — Outer join

A left outer join emits an order with `payment=null` immediately upon receiving the order. The payment arrives 2 minutes later. Analyze why the initial output may be wrong and how watermarks/allowed lateness handle this.

### Exercise 6 — Hot key

One customer generates 40% of all events. Propose metrics and skew mitigations. If salting is used, prove both sides still match all pairs.

### Exercise 7 — Many-to-many output

In one window, there are 300 left records and 200 right records sharing the same key. Compute the maximum output pairs and propose ways to cap cardinality per business rules.

### Exercise 8 — Recovery

A worker restarts after join output was written yet before the source offset committed. Design a test verifying duplicate output does not repeat side effects.

### Production Readiness Checklist for Stream Joins

- Does the join have a clear time-bound/window/interval or version-retention contract?
- Is retention on each side sized from input rates and wait times?
- Is state bounded by total records, bytes, and per-key limits?
- Are max record size and join output cardinality controlled?
- Are watermarks monitored per input/partition?
- Are idle partition and late-event policies explicit?
- Does TTL align with semantic retention?
- Does an outer join wait long enough before emitting unmatched results?
- Are key normalization, null, and duplicate semantics clear?
- Are hot keys/skew detected and handled safely?
- Does backpressure reach sources without creating another unbounded buffer?
- Do overflow/expired records have observable side outputs, DLQs, or rejections?
- Do checkpoints/restores/rescales keep state and source positions consistent?
- Do load tests cover input imbalance, hot keys, and output fan-out?
- Do metrics track join state bytes, unmatched age, watermark lag, and overflows?

A stream join needs a finite rule to know when records can no longer match. Windows, intervals, watermarks, and retention provide that rule; state budgets, backpressure, and overflow policies protect resources under rate skew or hot keys. When these bounds align with business contracts and are tested across late events, duplicates, recovery, and many-to-many outputs, join operators can run long-term without accumulating unbounded pending data or silently corrupting results.
