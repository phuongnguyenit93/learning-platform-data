# Worker-Side Resequencing in Spring Batch: Restoring Order Under Parallel Processing

When scaling Spring Batch from a sequential Step to multiple worker threads or JVMs, processing speed can increase dramatically. However, a new problem emerges: **chunks or messages read in order A, B, C are not necessarily processed, committed, and replied to in that same order**. If the writer only creates independent records, this may be acceptable. If the writer updates history-dependent state — such as account balances, inventory versions, event chains, or ordered reports — results can be wrong even when the Step ends with status `COMPLETED`.

**Worker-side resequencing** is the mechanism of receiving work items arriving **out of order**, holding them, sorting them, and releasing them according to **a defined ordering contract**. The hard part is not calling `sort`, but answering: who issues the sequence, what happens on a missing sequence, is the buffer bounded, when do ACK/commit happen, and how do worker crashes/restarts behave?

This lesson belongs to the **Ordering** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models; learning how to measure bottlenecks, ensure thread safety, handle retries/restarts, and select an architecture matched to real resources.

**Learning Objectives:**

- Distinguish **read order**, **arrival order**, **processing order**, **output order**, **commit order**, and **reply order**.
- Decide whether to maintain **global order**, **per-key order**, or simply **deterministic final output**.
- Design a sequence contract containing `streamId`, `sequence`, `eventId`, `snapshotVersion`, and immutable content.
- Handle out-of-order arrivals, duplicates, gaps, late arrivals, timeouts, and head-of-line blocking.
- Write an **in-RAM resequencer to learn the algorithm**, then upgrade to a **durable inbox + cursor** for restart safety.
- Understand how this applies to local/remote partitioning, multi-threaded Steps, and remote chunking.
- Combine resequencing with bounded queues, transactional writers, idempotency, outboxes, metrics, and fault-injection tests.

## 1. Why Does Parallel Processing Break Ordering?

In a sequential pipeline, the reader fetches item 1, the writer finishes item 1, and only then is item 2 processed. In parallel mode, processing times vary per item/chunk:

```text
Manager dispatches work:      [1] [2] [3] [4]
Worker durations:             80  20  70  10 ms

Worker receive order:         1   2   3   4
Possible completion order:    4   2   3   1
Possible commit order:        2   4   1   3
Possible reply order:         4   2   1   3
```

This example is **illustrative**; do not assume every broker or Step produces that exact schedule. Divergence arises from queues, scheduling, CPU/I/O, transaction locks, retries, networking, and consumer concurrency.

Per Spring Batch 5.2, a multi-threaded Step does not guarantee a fixed item processing order; chunks can even hold non-contiguous items compared to sequential execution. Therefore, **you cannot attach a `TaskExecutor` and assume ordering stays intact**.

### A Business Counterexample

Account A has three events in logical order:

| Sequence | Operation | Hypothetical Impact |
| --- | --- | --- |
| 1 | Deposit 100 | Balance 100 |
| 2 | Debit 40 | Balance 60 |
| 3 | Limit check / withdraw 80 | Rejected if balance is only 60 |

If a worker processes event 3 before event 1 or 2, the decision can differ. For pure addition, final sums commute; yet **validations, fees, limits, ledgers, and side effects** generally do not commute.

**Therefore, ask first: does ordering genuinely need to be preserved?** Never slap a global resequencer onto independent data, as it throws away the benefits of parallelization.

## 2. There Are at Least Six Kinds of Order

| Order Type | Scope | Example | Automatically Guaranteed Under Parallelism? |
| --- | --- | --- | --- |
| **Source order** | Source/snapshot | Ascending ID or CSV line order | Only if the reader/query has deterministic ordering |
| **Dispatch order** | Manager dispatching work | ChunkRequest 1 then 2 | Sending in order does not imply completion in order |
| **Arrival order** | Worker/broker consumer | Worker receives 2 before 1 | Depends on queues, consumers, retries |
| **Processing order** | Processor logic | Processor runs on event 2 before event 1 | No with multiple threads |
| **Commit order** | Output transaction | DB commits event 2 before event 1 | No unless serialized explicitly |
| **Reply/ACK order** | Middleware/manager | Response 3 arrives before response 2 | Does not reliably reflect DB commit order |

**Resequencing message arrival** solves only part of the problem: the worker receives/releases messages in order. To guarantee **commit order**, the worker must constrain or coordinate downstream execution and transactions.

Bad example:

```text
Resequencer emits messages as 1,2,3.
Executor downstream has 3 threads.
Thread handling 3 finishes before 1.
DB commits: 3,2,1.

=> Arrival was ordered, yet commits remain out of order.
```

Thus you must define **at which boundary “ordered completion” applies**, not merely “sorted before the writer”.

## 3. Three Ordering Levels: Global, Per-Key, and Final-Output

### 3.1. Global Order

Every event in the entire batch must commit in a single absolute order. For example, a ledger whose rules depend on events across multiple accounts.

- Very difficult to scale with multiple independent writers.
- A single missing sequence stalls the entire pipeline.
- Requires a **sequencing authority** and a serial commit path or an equivalent transactional model.
- If truly mandatory, verify whether target throughput is feasible through a serialization point.

### 3.2. Per-Key Order

Only events sharing **the same business key** must stay ordered. Distinct keys can run in parallel.

```text
Account A: A1 → A2 → A3   (preserve order)
Account B: B1 → B2       (preserve order)

Allowed:
  A1 runs concurrently with B1
  A2 never commits before A1
  B2 never commits before B1
```

This is usually the more practical option. The key may be `accountId`, `orderId`, `customerId`, `aggregateId`, or another business stream. **Pick the key matching true dependencies**, not an arbitrary field just for load balancing.

### 3.3. Only Final Output Needs Ordering

If each item transforms independently, you can **process and commit in parallel**, then run a final merge/sort Step:

```text
Workers write:
  (sequence=3, result=C)
  (sequence=1, result=A)
  (sequence=2, result=B)

Output/export step:
  SELECT ... ORDER BY sequence
  => A, B, C
```

This approach is usually cheaper and safer than resequencing before every DB write when the business only requires **an ordered final file/report**. Never use it when in-flight state updates depend on prior items.

## 4. Choose the Architecture Before Writing a Resequencer

| Requirement | Preferred Approach | When Is a Resequencer Needed? |
| --- | --- | --- |
| Completely independent items | Parallel workers + idempotent writer | Usually unnecessary |
| Only final file needs sorting | Parallel writes to staging + `ORDER BY` merge | No online resequencer needed |
| Per-key order with stable routing | Partition/shard by key, **one ordered lane per key** | If transport still delivers out of order |
| Per-key order with competing consumers | Durable inbox + per-key cursor | When worker arrivals skew or redeliveries happen |
| Global commit order | Serial commit gate or different architecture | A resequencer cannot avoid the serialization point |
| Short message chain with sequence headers | Spring Integration `Resequencer` | Can be a good fit |
| Huge dataset with large gaps and long replays | Durable staging/index + batch ordered scan | In-memory group stores are usually unsuitable |

**Start with the least stateful solution.** If end-of-batch sorting suffices, online resequencing may be unnecessary complexity.

## 5. Sequence Contracts Must Be Defined at the Source

Without a reliable sequence, a resequencer cannot know what the “right” order is.

A logical event may look like:

```json
{
  "streamId": "B2026-11:account-A",
  "sequence": 103,
  "eventId": "account-A-event-103-v1",
  "snapshotVersion": "orders-2026-11-v3",
  "eventType": "DEBIT",
  "amount": "40.00"
}
```

Each field plays a distinct role:

| Field | Meaning | Required Guarantee |
| --- | --- | --- |
| `streamId` | Scope within which ordering holds | Stable across retries/restarts |
| `sequence` | Order within a stream | Monotonic; gapless if the algorithm demands it |
| `eventId` | Business event identifier | Unchanged across redeliveries |
| `snapshotVersion` | Immutable input version | Constant across the same logical batch |
| `payload`/`payloadHash` | Business content | A `(streamId,sequence)` must never silently mutate payload |
| `jobExecutionId` | Spring Batch run attempt | Used for operations/correlation, **never as a business order key** |

**Never infer business order from arrival timestamps** if multiple producers use separate clocks. Timestamps collide, clocks drift, and networks reorder.

### Gapless vs. Monotonic Sequences?

- **Monotonic:** sequences increase yet may skip numbers, e.g., 10, 20, 30.
- **Gapless:** each stream uses 1,2,3,... or a deterministic successor rule.

A “wait for `nextExpected+1`” algorithm requires **gapless sequences or an expected ID list**. If the source only emits ascending IDs with holes (like DB auto-increment after rollbacks), never treat every missing number as a delayed event. You need an **ordering manifest**, reliable watermark, or predecessor link.

## 6. Who Has Authority to Issue Sequence Numbers?

Correctness depends on the *sequencing authority*:

1. **Event source** assigns versions/sequences inside a transaction tied to the business aggregate.
2. **Manager** reads a deterministically ordered snapshot and assigns sequences before dispatch.
3. **Broker partition** preserves append order within one partition given proper producer/consumer/ack config, though this may not match business order if inputs were published out of order.
4. **Staging database** holds normalized `source_seq`/`batch_seq` enforced as unique.

**Never let independent workers call `AtomicLong.incrementAndGet()` and treat it as a global business sequence.** Each JVM holds separate state; counters reset on restart, and issuance order reflects arrival rather than canonical source order.

### Keep Scope Names Explicit

```text
businessOrder = (snapshotId, accountId, eventVersion)
transportCorrelation = (stepExecutionId, requestSequence)
workerExecution = (workerNodeId, workerThreadName)
```

Three separate scopes. Middleware-layer sequences can help sort **ChunkRequests** without becoming account versions.

## 7. Why Not Use `ChunkRequest.getSequence()` as the Business Sequence?

Spring Batch Integration provides `org.springframework.batch.integration.chunk.ChunkRequest<T>` with `getSequence()`. It is sequence metadata for the **remote chunking** protocol.

**It can be used to correlate/reorder requests or replies within that protocol**, yet must never be assumed to be:

- The unique version of a business aggregate.
- A stable business deduplication key across all `JobExecution` restarts.
- A permanently gapless series across all workers/JVMs.
- Proof that a chunk committed to the database.
- Dependency ordering of **items inside a chunk**.

If a restart creates a different `JobExecution`/`StepExecution` or the manager re-chunks under a changed plan, request numbering/correlation can change even for the exact same business item.

### Bad Example

```java
// Pseudocode: WRONG if used as a business idempotency key.
String dedupeKey = stepExecutionId + ":" + chunkRequest.getSequence();
```

To prevent double business effects, use `batchId + accountId + sourceEventVersion` or an `eventId` independent of transport dispatch attempts.

## 8. Resequencing Differs From Sorting and Aggregation

| Technique | Input | Output | Risk |
| --- | --- | --- | --- |
| **Sorting** | Entire set to sort available | Sorted set by comparator | High RAM/I/O and must wait for full set |
| **Resequencing** | Events arrive gradually, out of order | Emits events **in sequence** as ready | Gaps, buffer growth, timeouts, duplicates |
| **Aggregation** | Combines multiple events into one group/result | Single message/summary/aggregate | Group completion, memory/state |
| **Ordered commit gate** | Events/operations with known sequences | Lets only the next business op commit | Contention / head-of-line blocking |
| **Post-partition merge** | Outputs from multiple sorted streams | Output merged into total order | Merge buffers, tie-breakers, snapshots |

Spring Integration includes a `Resequencer` component using `CORRELATION_ID` to group messages and `SEQUENCE_NUMBER` to release them in order. Unlike an aggregator, it **does not merge payloads into one output**. Spring Integration docs also note that resequencers suit **relatively short sequences with small gaps**; many fragmented streams or large gaps can hurt performance.

**Do not equate `resequence()` with “exactly-once committed output”.** It handles **message release order** on a channel; transactions, message persistence, delivery, and writer commits must be designed separately.

## 9. Worker Resequencing Pipeline

```mermaid
flowchart LR
    M["Manager / input source\nassign stable sequence"] --> B[("Broker / dispatch")]
    B --> V["Worker validate\nstreamId, seq, hash"]
    V --> I[("Durable inbox\nunique streamId+seq")]
    I --> R["Resequencer\nnextExpected cursor"]
    R --> C["Ordered commit lane\nper stream"]
    C --> O[("Business DB + cursor\nsame transaction")]
    O --> ACK["Completion / reply\naccording to protocol"]
    V --> DLQ["Conflict / invalid envelope\nquarantine"]
    R --> GAP["Gap monitoring\nrecovery from source"]
```

Note: this diagram illustrates an **explicitly engineered application architecture**, not a chain of components automatically created by Spring Batch just by turning on remote chunking.

### Two Steps to Separate

- **Reception:** a message has arrived and been persisted in a durable inbox.
- **Application:** the ordered business effect has committed.

**Reception ACK ≠ business completion ACK.** In a standalone inbox consumer, the broker can be ACKed once the inbox transaction commits, and a drainer applies business effects later. However, in a **remote-chunking worker using `ChunkResponse` to tell the manager a chunk finished**, returning a success reply **merely upon inbox staging** violates the contract if the manager interprets the reply as processor/writer completion.

## 10. Simple Windowed Resequencing Algorithm

Maintain state per stream:

```text
nextExpected: next sequence allowed to release
pending:      map(sequence -> event)
window:       how many future sequences are accepted
maxBuffered:  max unreleased events in RAM
```

Upon receiving an event with sequence `s`:

1. Validate `streamId`, `eventId`, sequence, snapshot, and hash.
2. If `s < nextExpected`: late/duplicate candidate; verify against durable history if needed.
3. If `s > nextExpected + window`: reject/defer via backpressure; never accumulate unboundedly.
4. If `s` is already buffered: matching hash may be a duplicate; differing hash is a **conflict** — never let the later arrival overwrite.
5. Insert into the buffer.
6. While the buffer contains `nextExpected`, pop events in order and advance the “released” cursor.
7. Upon **durable** processing, update a separate **“committed” cursor**; never treat an in-RAM cursor as proof of commit.

### Arrival Example: `3,1,4,2,5`

| Arriving Message | Buffer After Admission | Emitted | `nextExpected` |
| --- | --- | --- | ---: |
| 3 | {3} | None | 1 |
| 1 | {3} | 1 | 2 |
| 4 | {3,4} | None | 2 |
| 2 | {} | 2,3,4 | 5 |
| 5 | {} | 5 | 6 |

This proves only **emission order from a single resequencer**. Passing `[2,3,4]` into three separate executor threads can still **invert commit order**. Route to an ordered lane or protect with locks/cursor transactions.

## 11. Java: In-RAM Resequencer for One JVM

JDK 17+ example using `TreeMap` to buffer early events. It **only illustrates message reordering**, without solving durability, ACKs, checkpoints, or side-effect commit ordering.

```java
package example.batch.ordering;

public record OrderedEvent(
        String streamId,
        long sequence,
        String eventId,
        String payloadHash) {
}
```

```java
package example.batch.ordering;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public final class InMemoryResequencer {

    private static final class StreamWindow {
        long nextToRelease;
        final TreeMap<Long, OrderedEvent> pending = new TreeMap<>();

        StreamWindow(long firstSequence) {
            this.nextToRelease = firstSequence;
        }
    }

    private final Map<String, StreamWindow> streams = new HashMap<>();
    private final int maxBufferedPerStream;
    private final long maxLookAhead;
    private final long initialSequence;

    public InMemoryResequencer(
            long initialSequence,
            int maxBufferedPerStream,
            long maxLookAhead) {

        if (initialSequence <= 0
                || maxBufferedPerStream <= 0
                || maxLookAhead < 0) {
            throw new IllegalArgumentException("Invalid window");
        }
        this.initialSequence = initialSequence;
        this.maxBufferedPerStream = maxBufferedPerStream;
        this.maxLookAhead = maxLookAhead;
    }

    public synchronized List<OrderedEvent> accept(OrderedEvent event) {
        if (event == null || event.streamId() == null
                || event.streamId().isBlank()
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.payloadHash() == null
                || event.payloadHash().isBlank()
                || event.sequence() < initialSequence) {
            throw new IllegalArgumentException("Invalid event");
        }

        StreamWindow window = streams.computeIfAbsent(
                event.streamId(),
                key -> new StreamWindow(initialSequence));

        long expected = window.nextToRelease;

        if (event.sequence() < expected) {
            // Demo ONLY: skip late arrival based on in-RAM cursor.
            // Production must verify durable event ID/payload hash.
            return List.of();
        }

        if (event.sequence() - expected > maxLookAhead) {
            throw new IllegalStateException(
                    "Sequence is outside the admission window");
        }

        OrderedEvent existing = window.pending.get(event.sequence());
        if (existing != null) {
            if (!existing.equals(event)) {
                throw new IllegalStateException(
                        "Same stream/sequence but conflicting payload");
            }
            return List.of();
        }

        // If event matches expected, we can drain pending even if
        // the buffer is full due to a missing earlier expected event.
        if (window.pending.size() >= maxBufferedPerStream
                && event.sequence() != expected) {
            throw new IllegalStateException(
                    "Resequencing buffer is full");
        }

        window.pending.put(event.sequence(), event);
        List<OrderedEvent> ready = new ArrayList<>();

        while (true) {
            OrderedEvent next = window.pending.remove(
                    window.nextToRelease);
            if (next == null) {
                break;
            }
            ready.add(next);
            window.nextToRelease =
                    Math.addExact(window.nextToRelease, 1L);
        }
        return List.copyOf(ready);
    }

    public synchronized int pendingCount(String streamId) {
        StreamWindow window = streams.get(streamId);
        return window == null ? 0 : window.pending.size();
    }
}
```

### What This Code Gets Right

- Each stream has **its own release cursor**.
- Uses sequence numbers rather than arrival time.
- Enforces `maxLookAhead` and `maxBufferedPerStream` per stream's pending events.
- Detects messages buffered at the same sequence with differing payload/hash.
- `synchronized` protects **in-JVM instance state**, preventing two threads from mutating the `TreeMap` concurrently.
- When a missing event finally arrives, emits **multiple contiguous events**.

### What This Code Does Not Guarantee

- Persists no durable state; a crash wipes the map and cursors.
- Does not bound **the number of stream IDs**, allowing unbounded RAM growth across many keys; production needs quotas/eviction or durable storage.
- Does not prove `payloadHash` genuinely matches the payload; validate at ingress.
- Does not compare hashes of late duplicates already released because the demo retains no durable history.
- Returning `List<OrderedEvent>` only means “eligible for **release**”, **not that business effects committed**.
- If multiple threads take emitted lists and write DB concurrently, commit order can still invert.
- Never drop this demo in as a standalone `ItemProcessor` and assume Spring Batch now provides transactional resequencing.

**This is an algorithmic learning tool, not a production worker component ready to deploy for correctness.**

## 12. Unit Testing the `3,1,4,2` Arrival Algorithm

```java
package example.batch.ordering;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class InMemoryResequencerTest {

    private OrderedEvent event(long seq) {
        return new OrderedEvent(
                "B2026-11:account-A",
                seq,
                "evt-" + seq,
                "sha-" + seq);
    }

    @Test
    void releasesOnlyContiguousSequence() {
        var reorder = new InMemoryResequencer(1, 4, 8);

        assertEquals(List.of(), reorder.accept(event(3)));
        assertEquals(List.of(1L),
                reorder.accept(event(1))
                        .stream().map(OrderedEvent::sequence).toList());
        assertEquals(List.of(), reorder.accept(event(4)));
        assertEquals(List.of(2L, 3L, 4L),
                reorder.accept(event(2))
                        .stream().map(OrderedEvent::sequence).toList());
        assertEquals(0,
                reorder.pendingCount("B2026-11:account-A"));
    }

    @Test
    void rejectsConflictingPendingSequence() {
        var reorder = new InMemoryResequencer(1, 4, 8);
        reorder.accept(event(3));

        var changed = new OrderedEvent(
                "B2026-11:account-A", 3,
                "another-event", "different-hash");

        assertThrows(IllegalStateException.class,
                () -> reorder.accept(changed));
    }

    @Test
    void rejectsBeyondWindow() {
        var reorder = new InMemoryResequencer(1, 2, 4);

        assertThrows(IllegalStateException.class,
                () -> reorder.accept(event(7)));
    }

    @Test
    void handlesExactDuplicateWhilePending() {
        var reorder = new InMemoryResequencer(1, 4, 8);
        reorder.accept(event(3));
        assertEquals(List.of(), reorder.accept(event(3)));
        assertEquals(1,
                reorder.pendingCount("B2026-11:account-A"));
    }
}
```

These tests **have no Spring Batch `JobRepository`, database, or broker**. They verify map/window logic and formatting; separate integration tests are required for commits/restarts/ACKs.

## 13. Why Can In-Order Emission Still Write Out of Order?

Suppose the resequencer emits 1,2,3 into a 3-thread executor:

```mermaid
sequenceDiagram
    participant R as Resequencer
    participant W1 as Worker thread 1
    participant W2 as Worker thread 2
    participant W3 as Worker thread 3
    participant DB as Business DB
    R->>W1: Event 1
    R->>W2: Event 2
    R->>W3: Event 3
    W3->>DB: Commit event 3 (fast)
    W2->>DB: Commit event 2
    W1->>DB: Commit event 1 (slow)
    Note over DB: Message release order != commit order
```

**If the business requires ordered effects**, there are two directions:

1. **Per-stream serial consumer/lane:** only one operation for a given `streamId` may write/commit at a time; distinct streams run concurrently.
2. **Transactional ordered cursor:** the DB allows applying only `nextSeq=lastCommitted+1` under row locks/CAS, updating business state and cursor in the same transaction.

The second option fits when multiple worker processes can receive events for the same stream without relying on in-memory locks.

## 14. Resequencing Creates Head-of-Line Blocking

If a stream receives `1,3,4,5,6` while sequence 2 disappears, events 3–6 must all wait. This is **head-of-line (HOL) blocking**.

```text
nextExpected = 2
buffer       = {3,4,5,6}
event #2     = missing

If "never skip sequence #2":
    None of events 3..6 can commit.
```

Consequences:

- Buffers/queues grow; p99 latency climbs.
- Workers can sit idle despite having received many messages.
- If a hot stream stalls, overall partition throughput can drop.
- Retries/redeliveries trigger repeated attempts.
- If the manager awaits replies for a blocked chunk, the **in-flight window** can fill and throttle the producer.

### Never “Fix” It by Increasing Timeouts Infinitely

Long timeouts wait for late arrivals at the cost of memory and delayed failure detection. Short timeouts catch gaps quickly at the risk of false alarms. You need:

- Gap-age metrics measured from arrival of the first future event.
- Caps on `maxBuffered`, `maxLookAhead`, and in-flight requests/bytes.
- Mechanisms to recover missing sequences from a **durable source/snapshot**.
- Processes to confirm business cancellation of a sequence using an **authenticated tombstone/no-op**.
- Skipping gaps only when **explicitly permitted by the business contract**, with auditing and versioning.

## 15. Gapless vs. Watermark vs. Tombstone

### Sources With Gapless Sequences

If the source guarantees `1,2,3,...`, a missing 2 indicates a late arrival, transmission failure, or producer crash. Wait and retry fetching 2.

### Sources With Only Monotonic Sequences

If the source only guarantees `10,20,30`, a `+1` algorithm will wait forever for 11–19. You need:

- A `manifest` listing expected sequence IDs.
- Ordering over a frozen snapshot to determine the next expected item.
- Predecessor sequence links/offsets from a source with a clear contract.

### Watermarks

A watermark helps only if the source provides a **progress guarantee**: “no event with sequence lower than X can ever arrive again” or equivalent semantics. A worker arbitrarily declaring “I waited 10 seconds” **is not a trustworthy watermark**.

### Tombstones

A tombstone for `sequence=2` is an **explicitly versioned/identified event** confirming the business canceled/voided item 2. If the domain permits, the resequencer advances to 3 once tombstone 2 is processed/committed. Never fabricate tombstones simply because a queue is backed up.

## 16. Resequencing Windows and Backpressure

Let:

- \(N\): number of active streams.
- \(B_k\): number of pending events for stream \(k\).
- \(S_k\): average in-RAM payload size for stream \(k\).

Raw memory for pending events:

\[
M_{\mathrm{pending}} \approx \sum_{k=1}^{N} B_k S_k
\]

This excludes object headers, map overhead, serializer copies, retry state, broker prefetch, database buffers, thread stacks, and GC.

With 1,000 streams, 50 pending events per stream, 4 KiB payload/event:

\[
M_{\mathrm{payload}} \approx 1000 \times 50 \times 4\,\text{KiB}
\approx 195\,\text{MiB}
\]

This is a **payload estimate only**, not actual heap usage. If every stream has an unbounded window and some sequences vanish permanently, memory grows without bound.

### Backpressure in the Right Places

1. Cap **bytes or events** per stream.
2. Cap **active streams** / message groups.
3. Throttle producers/broker consumers via bounded admission or spill to a **durable inbox** with quotas/retention.
4. Never treat a per-JVM limit as a global limit across 20 worker pods.
5. On overload, apply contractual retry-after/backoff/throttling; **never silently discard** uncommitted sequences.
6. In remote chunking, the manager must bound outstanding `ChunkRequest`s; worker resequencers do not automatically throttle manager publishing.

**Never release a broker message early unless durable recovery storage already holds it.**

## 17. Measuring Resequencing Throughput and Latency

Separate metrics such as:

| Metric | Type | Meaning |
| --- | --- | --- |
| `resequence_received_total` | Counter | Message arrivals, including retries/duplicates |
| `resequence_duplicate_total` | Counter | Duplicate sequences/event IDs after validation |
| `resequence_conflict_total` | Counter | Same sequence with differing payload/hash |
| `resequence_pending_events` | Gauge | Events currently waiting on gaps |
| `resequence_active_streams` | Gauge | Streams holding state |
| `resequence_gap_age_seconds` | Gauge/histogram | Age of the oldest missing sequence |
| `resequence_release_total` | Counter | Messages released from the resequencer |
| `business_applied_total` | Durable counter/ledger | Committed business effects |
| `inbox_oldest_pending_age` | Gauge | Pending dwell time in durable inbox |
| `stream_commit_cursor_lag` | Gauge | Distance between max received and last applied |
| `stream_lock_wait_seconds` | Timer | Contention on cursor row locks |
| `broker_redelivery_total` | Counter | Attempts redelivered by broker |
| `chunk_reply_timeout_total` | Counter | Manager missed reply; **does not imply DB rollback** |

These are **application-defined metric names**, not Spring Batch built-ins.

**Release rate ≠ committed throughput.** If the resequencer emits 1,000 events/s while the ordered writer commits only 300/s, queues behind the resequencer still grow. Measure **arrival → durable apply** and **inbox → applied** separately.

## 18. From In-RAM Buffers to Durable Inbox and Ordered Cursor

An in-RAM resequencer works for short chains when replays are acceptable, yet **if correctness demands surviving crashes without losing state**, workers need durable storage tracking **which sequences have already applied successfully**.

A PostgreSQL design:

```mermaid
flowchart TB
    B[("Broker / source")] --> IN["Inbox receiver\nvalidate + idempotent insert"]
    IN --> I[("ordered_worker_inbox\nPENDING / APPLIED")]
    I --> D["Ordered drainer\nper stream"]
    D --> LOCK["SELECT cursor FOR UPDATE"]
    LOCK --> NEED{"Has nextSeq = lastApplied+1?"}
    NEED -- "No" --> GAP["Wait for gap / fetch / alert"]
    NEED -- "Yes" --> TX["Single transaction:\napply business + advance cursor"]
    TX --> OUT[("Business state DB")]
    TX --> C[("ordered_stream_cursor")]
    TX --> I
    OUT --> NEXT["Repeat for next sequence"]
```

**Two distinct durable objects:**

- **Inbox:** messages received, not yet necessarily applied to business state.
- **Cursor:** highest **contiguously committed business sequence** in the stream.

For example, if the inbox holds `1,2,4,5`, the cursor stays at 2; never advance the cursor to 5 merely because message 5 arrived.

### Invariants to Maintain

1. `(streamId,seq)` is unique and bound to immutable payload/event identity.
2. The cursor never advances without a valid business effect for the next sequence.
3. Business effects and cursor updates share **the same DB transaction** whenever exactly-once state updates are required.
4. On missing sequences, the drainer **never jumps across the gap** without an audited business decision.
5. Retrying/redelivering the same message never causes a **second business effect**.
6. Worker restarts reconstruct state from durable inbox + cursor, never from RAM.

**Exactly-once effect applies strictly within the defined transaction and business key scope**, not transport-level exactly-once or exactly-once HTTP/email.

## 19. Reference SQL Schema for Inbox + Cursor

Example where a stream is an account within a batch, sequences start at 1, and business logic updates balance via `delta_amount`. PostgreSQL:

```sql
CREATE TABLE ordered_stream_cursor (
    stream_id varchar(160) PRIMARY KEY,
    last_applied_seq bigint NOT NULL DEFAULT 0
        CHECK (last_applied_seq >= 0)
);

CREATE TABLE ordered_worker_inbox (
    stream_id varchar(160) NOT NULL,
    seq bigint NOT NULL CHECK (seq >= 1),
    event_id varchar(160) NOT NULL,
    payload_hash varchar(64) NOT NULL,
    delta_amount numeric(18,2) NOT NULL,
    state varchar(16) NOT NULL DEFAULT 'PENDING'
        CHECK (state IN ('PENDING','APPLIED')),
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    applied_at timestamptz NULL,
    PRIMARY KEY (stream_id, seq),
    UNIQUE (stream_id, event_id)
);

CREATE INDEX ordered_inbox_pending_idx
    ON ordered_worker_inbox (stream_id, seq)
    WHERE state = 'PENDING';

CREATE TABLE account_balance (
    stream_id varchar(160) PRIMARY KEY,
    balance numeric(18,2) NOT NULL DEFAULT 0
);
```

**Model limitations:**

- Balance addition illustrates transactions/ordering; production may require currency, precision, negative-balance guards, immutable ledgers, and auditing.
- `stream_id` must include version/snapshot scope if sequences reset across batches; never reuse an ID across incompatible histories.
- `payload_hash` must be computed from canonical payload **at a trusted boundary**, never trusting caller-spoofable headers.
- `UNIQUE(stream_id,event_id)` stops the same `eventId` from appearing at a different sequence in a stream; collisions must be treated as data errors.
- If each stream accumulates millions of inbox rows, plan indexes, partitioning, retention, and vacuuming; avoid storing huge object graphs in metadata.
- The inbox is not an `ExecutionContext`; it is **business/delivery state** stored separately.

### Why `UNIQUE(streamId,seq)` Alone Is Insufficient

Two messages sharing `(streamId,seq)` with different payloads can silently disappear under `INSERT ... ON CONFLICT DO NOTHING`. Skipping without checking **masks data corruption**.

At ingest time:

1. Insert message with unique constraints.
2. On conflict, read the existing row.
3. Compare `eventId`, `payloadHash`, snapshot/contract, and canonical payload if needed.
4. If identical identity: record duplicate metric, follow idempotent protocol.
5. If different: **quarantine/alert**; never overwrite old content or blindly keep the newer arrival.

## 20. Ingest: Persist Into Inbox Before Confirming Reception

Event ingestion SQL:

```sql
INSERT INTO ordered_worker_inbox (
    stream_id, seq, event_id, payload_hash, delta_amount
)
VALUES (
    :streamId, :seq, :eventId, :payloadHash, :deltaAmount
)
ON CONFLICT (stream_id, seq) DO NOTHING;
```

**Never decide solely from the returned row count.**

- If 1 row inserted: message accepted for processing.
- If 0 rows inserted: sequence already exists. Compare identity/hash to distinguish duplicate vs. conflict.
- If `(stream_id,event_id)` unique constraint fails: same `eventId` at a different sequence — fail/quarantine.
- If DB errors before commit: **do not ACK reception** based on an uncommitted `jdbc.update`.

### Two Kinds of ACK Across Two Protocols

**Standalone inbox consumer protocol:** with an at-least-once broker, you can ACK **broker reception** after the inbox insert transaction commits cleanly. A separate drainer then applies business effects. Broker redelivery before ACK is safe thanks to inbox deduplication.

**Spring Batch remote chunking protocol:** the worker receives a `ChunkRequest`, and the manager expects a `ChunkResponse` representing chunk execution outcome. **Never return a success `ChunkResponse` merely because the inbox staged the request** if actual processor/writer logic has not committed and the integration contract does not support deferred completion. Deferred execution requires **a different protocol** or redesigned manager/worker completion semantics.

A request sitting in the inbox does not mean the Step manager can advance reader checkpoints past that request.

## 21. Ordered Apply Algorithm Under a Row Lock

Instead of “sorting and handing off to multiple writers to commit freely”, give each stream a **cursor row** to serialize transactions by sequence.

Inside one transaction:

1. `INSERT cursor row if absent`.
2. `SELECT last_applied_seq FOR UPDATE` to lock the stream.
3. Compute `next = last_applied_seq + 1`.
4. `SELECT inbox[streamId,next] FOR UPDATE`.
5. If missing: end transaction without changing cursor.
6. If present: apply the business effect of `next`.
7. Update inbox to `APPLIED` and cursor `last_applied_seq=next`.
8. **COMMIT everything together**.

```mermaid
sequenceDiagram
    participant W as Worker A
    participant DB as Business DB
    participant C as ordered_stream_cursor
    participant I as ordered_worker_inbox
    W->>DB: BEGIN transaction
    W->>C: SELECT last_applied_seq FOR UPDATE
    C-->>W: 41
    W->>I: SELECT event seq=42 FOR UPDATE
    I-->>W: Event 42 PENDING
    W->>DB: Apply business event 42
    W->>I: UPDATE state=APPLIED
    W->>C: UPDATE last_applied_seq=42
    W->>DB: COMMIT
    Note over DB,C: Event 43 can apply only after transaction 42
```

If worker B also handles this stream, it waits on the cursor lock; once worker A commits, worker B reads the updated cursor. If A rolls back, B sees the old cursor and applies sequence 42 in a clean transaction.

### Conditions for This Reasoning to Hold

- Cursor row, inbox row, and output share **one DB transaction** (same real DataSource and transaction manager).
- Every code path writing the same business state obeys the ordered-cursor contract; no other writer bypasses the cursor.
- Never open `REQUIRES_NEW` transactions to commit business state ahead of the cursor.
- Never make external HTTP/email calls while holding the cursor lock and assume external side effects roll back.
- Never use `READ UNCOMMITTED` or custom data flows that nullify locks.
- If serial order is required across **multiple databases**, a row lock in DB-A does not serialize DB-B commits; a different architecture and reconciliation are required.

## 22. Java: Ordered Apply Service With `TransactionTemplate`

Java 17+, Spring JDBC, and Spring Batch 5.x sample; assumes `JdbcTemplate` and `TransactionTemplate` manage **one PostgreSQL DataSource** holding inbox/cursor/business output.

```java
package example.batch.ordering;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

public final class OrderedApplyService {

    private record PendingEvent(
            long sequence, BigDecimal delta) {}

    private final JdbcTemplate jdbc;
    private final TransactionTemplate transaction;

    public OrderedApplyService(
            JdbcTemplate jdbc,
            TransactionTemplate transaction) {

        this.jdbc = Objects.requireNonNull(jdbc);
        this.transaction = Objects.requireNonNull(transaction);
    }

    public boolean applyOne(String streamId) {
        if (streamId == null || streamId.isBlank()) {
            throw new IllegalArgumentException("Missing streamId");
        }

        Boolean applied = transaction.execute(status -> {
            // Idempotent initialization; do not reset existing cursor.
            jdbc.update("""
                INSERT INTO ordered_stream_cursor (
                    stream_id, last_applied_seq
                )
                VALUES (?, 0)
                ON CONFLICT (stream_id) DO NOTHING
                """, streamId);

            Long last = jdbc.queryForObject("""
                SELECT last_applied_seq
                FROM ordered_stream_cursor
                WHERE stream_id = ?
                FOR UPDATE
                """, Long.class, streamId);

            if (last == null) {
                throw new IllegalStateException("Missing cursor row");
            }

            long next = Math.addExact(last, 1L);

            List<PendingEvent> rows = jdbc.query("""
                SELECT seq, delta_amount
                FROM ordered_worker_inbox
                WHERE stream_id = ?
                  AND seq = ?
                  AND state = 'PENDING'
                FOR UPDATE
                """, (rs, rowNum) -> new PendingEvent(
                        rs.getLong("seq"),
                        rs.getBigDecimal("delta_amount")),
                    streamId, next);

            if (rows.isEmpty()) {
                // Gap: do not apply a higher seq just to "unblock the queue".
                return false;
            }

            PendingEvent event = rows.get(0);

            // Business side effect in the same database/transaction.
            jdbc.update("""
                INSERT INTO account_balance (stream_id, balance)
                VALUES (?, ?)
                ON CONFLICT (stream_id)
                DO UPDATE SET balance =
                    account_balance.balance + EXCLUDED.balance
                """, streamId, event.delta());

            int inboxUpdated = jdbc.update("""
                UPDATE ordered_worker_inbox
                SET state = 'APPLIED',
                    applied_at = clock_timestamp()
                WHERE stream_id = ?
                  AND seq = ?
                  AND state = 'PENDING'
                """, streamId, next);

            if (inboxUpdated != 1) {
                throw new IllegalStateException(
                        "Inbox update lost the expected event");
            }

            int cursorUpdated = jdbc.update("""
                UPDATE ordered_stream_cursor
                SET last_applied_seq = ?
                WHERE stream_id = ?
                  AND last_applied_seq = ?
                """, next, streamId, last);

            if (cursorUpdated != 1) {
                throw new IllegalStateException(
                        "Cursor changed unexpectedly");
            }

            return true; // TransactionTemplate commits after callback
        });

        return Boolean.TRUE.equals(applied);
    }
}
```

### Why Is This Tighter Than an In-RAM Buffer?

- `FOR UPDATE` on the cursor row serializes transactions for **the same stream** even across separate worker JVMs.
- Reads/applies only `last+1`; never jumps a gap.
- Business state, inbox status, and cursor update inside **one DB transaction**.
- If an exception is thrown before commit, Spring transactions roll back all three.
- If the JVM crashes **after commit** and the broker redelivers, the cursor has already advanced; the old event is not applied again.
- Separate streams have separate cursor rows and run concurrently as DB capacity allows.

**Important:** callers invoke `applyOne` only after the inbox event has persisted. While the ingest transaction has not yet committed, `applyOne` seeing no event is expected and must be re-awakened once the event commits.

### When Many Contiguous Events Are Available

Never use one giant transaction to drain 1 million events for a stream, as long locks, huge rollbacks, and WAL/latency spikes hurt stability. Loop **outside the transaction**:

```java
public int drainAvailable(
        OrderedApplyService service,
        String streamId,
        int maxEventsPerWakeUp) {

    if (maxEventsPerWakeUp <= 0) {
        throw new IllegalArgumentException("Invalid drain budget");
    }

    int committed = 0;
    while (committed < maxEventsPerWakeUp
            && service.applyOne(streamId)) {
        committed++;
    }
    return committed;
}
```

Each `applyOne` runs in its own transaction, preserving fairness across streams. When `applyOne` returns `false` on a gap, **do not busy-spin**; wait for incoming events, scheduled polling, or wake-up signals after inbox commits.

A worker crashing mid-loop never loses committed cursors; the next cycle resumes at the next sequence.

## 23. Ordered Cursor Correctness Across Crash Windows

| Crash Point | What Is in the DB? | On Restart / Redelivery |
| --- | --- | --- |
| Before inbox insert commit | No durable message yet | Broker redelivers / producer retries |
| After inbox commit, before broker ACK | Message sits in inbox, may arrive again | Deduplicated by stream+seq+hash |
| After inbox commit, before drainer wake-up | Inbox PENDING | Sweeper/poll recovers |
| Waiting on cursor row lock | No business effect from this transaction | Retries / re-reads cursor |
| After balance DML, before cursor update | Transaction not yet COMMITted | Both DML and cursor roll back together |
| After cursor update, before COMMIT | Durability uncertain | DB commit/rollback decides; idempotent retry |
| After COMMIT, before reply/ACK | Business effect and cursor committed | Duplicate arrival does not double-add |
| After reply sent, before manager persists state | Worker finished, manager may replay | Durable cursor/inbox protects side effects |
| During schema upgrade | Old context and cursor remain in DB | Migration/compatibility tests required |

**No method reading logs alone can know for sure whether a commit succeeded if the connection dropped right at COMMIT.** Query durable DB state by business key/cursor and replay idempotently.

## 24. Continuous Balance and Invariant Verification

A healthy cursor should be reconciled against applied records.

```sql
-- Find inbox records marked APPLIED beyond the cursor.
SELECT i.stream_id, i.seq, c.last_applied_seq
FROM ordered_worker_inbox i
JOIN ordered_stream_cursor c
  ON c.stream_id = i.stream_id
WHERE i.state = 'APPLIED'
  AND i.seq > c.last_applied_seq;

-- Find records passed by cursor yet not marked APPLIED.
SELECT i.stream_id, i.seq, c.last_applied_seq
FROM ordered_worker_inbox i
JOIN ordered_stream_cursor c
  ON c.stream_id = i.stream_id
WHERE i.state <> 'APPLIED'
  AND i.seq <= c.last_applied_seq;

-- Streams with received events waiting ahead of the cursor:
SELECT i.stream_id,
       c.last_applied_seq,
       MIN(i.seq) AS earliest_pending_seq,
       MAX(i.seq) AS latest_pending_seq,
       COUNT(*) AS pending_count
FROM ordered_worker_inbox i
JOIN ordered_stream_cursor c
  ON c.stream_id = i.stream_id
WHERE i.state = 'PENDING'
GROUP BY i.stream_id, c.last_applied_seq
ORDER BY pending_count DESC;
```

The **first** queries detect inconsistencies between inbox state and cursor per contract. They cannot prove all expected sequences exist: **a completely missing event has no row** to query.

### Verifying Gaps Against the Source of Truth

To know which sequence a stream is missing, you need:

- Expected range/sequence manifest from the source.
- Confirmed producer high watermark with clear semantics.
- Replayable durable event log / CDC offsets.
- Source-signed/authorized tombstones.

For example, `last_applied_seq=41`, inbox holds `43,44`, and the producer confirms version 44 exists ⇒ sequence 42 is missing and requires investigation. If the producer merely reports “max seen 44”, it is still uncertain whether 42 ever existed in a non-gapless source.

## 25. Resequencing With Spring Integration

Spring Integration provides `Resequencer`, operating on message headers such as:

- `CORRELATION_ID` to group messages in one logical sequence.
- `SEQUENCE_NUMBER` to order messages inside the group.
- `SEQUENCE_SIZE` when total sequence length is known.

An illustrative Java DSL snippet:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;

@Bean
public IntegrationFlow workerResequenceFlow() {
    return IntegrationFlow.from("unorderedWorkerInput")
            .resequence()
            .channel("workerOrderedOutput")
            .get();
}
```

**This is a minimal flow sketch**, not a full durable/production configuration:

1. Producers must populate accurate correlation/sequence headers; never assume middleware deduces business order.
2. Each message group needs an appropriate **completion/release strategy**. If `SEQUENCE_SIZE` is fixed and a message goes missing, the group may never finish.
3. Select a persistent `MessageGroupStore` if state must survive JVM crashes; the default in-memory store is not durable.
4. Define explicit expiration/timeout/partial-release policies. **Partial release does not imply “permitted to skip gaps” under business rules**.
5. If the downstream output channel uses a parallel executor, **message release order ≠ DB commit order**.
6. Spring Integration documentation recommends resequencers for **relatively short sequences with small gaps**, not unbounded message groups.

### When Sequence Size Is Unknown in Advance

If a worker consumes continuous events for an account, no fixed `SEQUENCE_SIZE` may exist. Complete-group resequencers do not always fit well here; **durable inbox + continuous cursor** or stream-keyed routing/partitioning is often clearer.

### When Multiple Batches Reuse Correlation IDs

If `CORRELATION_ID=account-A` every month, last month's messages can collide with next month's, and sequence resets will conflict. Include version/snapshot scope or keep one true global cursor per account. **Correlation scope is part of correctness.**

## 26. Does the Spring Batch Worker Process Items or Chunks?

Do not confuse the two places to place a resequencer:

### Item Resequencing

Events within a stream have their own sequences:

```text
Message/chunk #17 contains [A103, B9, A104]
Message/chunk #18 contains [B10, A102]
```

If account A requires A102 → A103 → A104, **merely ordering chunks #17 and #18 is not enough**, because items of the same stream span different chunks and dispatch order can diverge from business sequence.

### Chunk Resequencing

`ChunkRequest`s carry a sequence assigned by manager/protocol:

```text
ChunkRequest sequences 17, 18, 19
Workers finish: 19, 17, 18
```

A resequencer can help **observe/merge replies in sequence** or coordinate chunk application, yet it is business-correct only when **chunk boundaries and item order** are already structured under a suitable contract.

**A chunk can hold multiple stream keys.** Waiting for chunk 17 before committing chunk 18 inadvertently serializes all keys, causing head-of-line blocking. When business order is only per-key, route by key or use an inbox + per-stream cursor.

## 27. Multi-Threaded Step: Never Use `ItemProcessor` for Global Sorting

An `ItemProcessor` normally processes one item at a time without visibility into future events or control over when other chunks commit.

```java
// Anti-pattern: does not guarantee commit order in a multi-threaded Step.
public NormalizedOrder process(RawOrder item) {
    synchronized (someSharedLock) {
        return normalize(item);
    }
}
```

`synchronized` guards only the processor snippet, not ensuring that an earlier thread's **chunk writer transaction** commits before a later thread's. After leaving the lock, multiple threads can still hit the DB concurrently and commit out of order.

### Better Approaches

- If strict global order is required, a **sequential Step** may be more appropriate.
- If only per-key order is needed, partition input into **separate worker Steps by key/range** with sequential reader/writer per lane.
- If arrivals are out of order, feed into a durable inbox and ordered drainer.
- If only final output order is needed, use staging + final sort/merge.
- Ensure stateful/`ItemStream` readers restart cleanly when concurrent chunks commit out of order.
- `@StepScope` scopes beans per `StepExecution`, **not per thread**.

Never alter concurrency without crash/restart testing: higher throughput with lost records is failure.

## 28. Local and Remote Partitioning: Ordering Within Each Partition

Partitioning gives each worker its own `StepExecution` and `ExecutionContext`. Workers routinely finish out of partition-name order.

Example:

```text
range-000: rows 1..1000, finishes at t=20s
range-001: rows 1001..2000, finishes at t=35s
range-002: rows 2001..3000, finishes at t=10s
```

If only the final CSV must be sorted by ID, **do not force `range-002` to wait for `range-000` before writing staging**. Once all partitions finish, a merge Step exports:

```sql
SELECT id, normalized_amount
FROM staging_normalized_orders
WHERE batch_id = :batchId
ORDER BY id;
```

If business effects require ordering, each partition must contain complete dependency streams. `hash(accountId) % bucketCount` places an account's events in one bucket, yet **does not preserve order inside the bucket** if the consumer runs multiple chunk threads or the source query lacks deterministic sorting.

### Partition Plan Must Stay Stable Across Restarts

Never alter `bucketCount`, hash version, or partition-name → logical-subset mappings when restarting a `JobInstance` that already has completed `StepExecution`s. Changing `bucketCount` from 16 to 32 while reusing old statuses can skip or misprocess data.

### Remote Partitioning

Worker JVMs must read matching `StepExecutionContext` and input snapshots compatible with the `JobRepository`/serializer. An in-memory stateful resequencer inside worker A **does not transfer automatically to worker B** when a partition restarts. If ordering state must survive, use a durable DB/message store and proper lease/claim handling.

## 29. Remote Chunking: Highest Risk Point

Remote chunking typically has a **manager reader** sending `ChunkRequest`s via a broker, multiple remote workers running `ItemProcessor`/`ItemWriter`, and returning `ChunkResponse`s. The manager may send requests in one order while workers finish in another.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W1 as Worker 1
    participant W2 as Worker 2
    participant DB as Worker output DB
    M->>Q: ChunkRequest #10 (events A1,A2)
    M->>Q: ChunkRequest #11 (events B1,A3)
    Q->>W1: Request #10
    Q->>W2: Request #11
    W2->>DB: Commit request #11 first
    W1->>DB: Commit request #10
    W2-->>M: ChunkResponse #11
    W1-->>M: ChunkResponse #10
    Note over M,DB: Request sequence != commit order
```

If A3 depends on A1/A2, DB state can break. **The manager reordering replies #10 and #11 post-commit cannot undo an already-corrupted commit on the worker.**

### Mitigation Strategies

1. **No dependencies:** let workers process concurrently with idempotent writers; simply correlate replies accurately.
2. **Per-key dependencies:** design chunks/routing per key or use durable per-key inboxes/cursors; never send dependent events to freely committing workers without a gate.
3. **Global dependencies:** accept an ordered commit bottleneck or redesign business logic; consider staging + merge Step if only final output order matters.
4. **Manager/worker protocol:** if workers defer application due to gaps, ensure success replies fire only upon contractual completion; if the manager blocks waiting, account for backpressure/timeouts.

### A Timeout Does Not Mean the Worker Did Not Commit

Request #11 may have committed to the DB while its reply was lost. The manager can replay #11 on restart; only durable business keys/cursors/idempotency prevent double effects. `ChunkRequest`'s sequence field does not replace a durable `eventId`.

## 30. Transaction Boundaries, ACKs, and Outbox

Distinguish at least four points in time:

```text
A. Broker message received by worker
B. Inbox insert committed in DB
C. Business effect + ordered cursor committed in DB
D. Manager reply received / broker ACKed / downstream event emitted
```

These milestones **are not automatically atomic with one another**.

### Durable Inbox + Broker ACK

In a typical inbox consumer, the worker can:

1. Receive message.
2. Idempotently insert into inbox under a local DB transaction.
3. Commit inbox.
4. ACK broker reception.
5. Drainer executes B → C asynchronously afterward.

If the worker crashes between steps 3 and 4, the broker redelivers and inbox deduplication handles it. However, **ACKing reception** proves only durable staging, not business application.

### Ordered Business Effect + Outbox

If processing an event must emit a Kafka/HTTP message, write an **outbox event** in the same transaction as the business effect + cursor:

```sql
CREATE TABLE ordered_outbox (
    stream_id varchar(160) NOT NULL,
    seq bigint NOT NULL,
    event_id varchar(160) NOT NULL,
    payload jsonb NOT NULL,
    sent_at timestamptz NULL,
    PRIMARY KEY (stream_id, seq)
);
```

A separate publisher sends outbox rows post-commit. It can double-send if crashing after publish before setting `sent_at`; consumers must deduplicate by `event_id` or operation ID.

**Important:** if downstream also requires per-stream ordered delivery, the publisher needs an **ordered send/ack policy** or downstream ordered cursor. A DB outbox by itself guarantees only **durable existence tied to the business transaction**; a multi-threaded publisher can still dispatch rows out of order.

## 31. Missing Sequences, Poison Messages, and DLQs

Not all failures share the same remedy:

| Situation | State | Handling Strategy |
| --- | --- | --- |
| Event 42 not arrived yet, 43 pending | Temporary gap | Wait/fetch from source; track gap age |
| Event 42 lost on broker | Delivery failure | Replay from durable producer/outbox |
| Event 42 never existed in domain | Faulty gapless assumption | Fix sequence contract or use a manifest |
| Event 42 malformed | Poison message | Quarantine, alert, tombstone policy if business permits |
| Event 42 triggers SQL deadlock | Transient failure | Bounded retry + backoff |
| Event 42 fails validation permanently | Permanent business error | Fail stream/compensate/tombstone per explicit decision |
| Event 42 already APPLIED, broker redelivers | Duplicate delivery | Check durable cursor/inbox; do not re-apply |
| Same `seq=42`, different payload hash | Data conflict | Quarantine; never overwrite |
| Event 41 arrives late when `cursor=45` | Late/duplicate/corruption | Check durable history; never treat blindly as new |

**Never skip a poison event merely because 3 retries failed.** If sequences carry causal meaning, skipping event 42 can invalidate events 43+. Skipping requires a business owner, audit trail, and explicit status event.

### DLQs Do Not Solve Gaps by Themselves

Moving 42 to a DLQ unblocks the broker consumer, yet the ordered cursor must stay stopped at 41 if 42 is mandatory. You need a workflow to repair and replay 42 or confirm business cancellation before the stream resumes.

## 32. SLOs, Backpressure, and Head-of-Line Trade-Offs

Resequencing increases correctness while creating a **per-stream serialization point**.

Suppose:

- Workers can preprocess 1,000 events/s.
- One hot stream can commit sequentially at only 50 events/s.
- 20 balanced streams theoretically approach 1,000 events/s if DB and CPU suffice; yet if 95% of traffic hits one stream, effective throughput is capped by that hot stream.

**Do not infinitely scale workers to fix a hot key.** The cursor row for that stream remains a legitimate serialization point.

### Measuring Latency Components

\[
T_{\text{end-to-end}} =
T_{\text{broker}} +
T_{\text{inbox}} +
T_{\text{waiting-for-gap}} +
T_{\text{lock-wait}} +
T_{\text{business-commit}}
\]

This is a conceptual decomposition assuming non-overlapping instrumented stages. Never add individual phase p95s to claim overall p95; measure end-to-end latency directly.

### Tuning Knobs to Benchmark

- Stream key granularity (true dependencies, never splitting one aggregate improperly).
- Max pending events/bytes and max active streams.
- Poll/wake-up frequency when gaps fill.
- Drainer `maxEventsPerWakeUp` for fairness.
- JDBC pool, `(stream_id,seq)` indexes, row lock contention.
- Producer/manager outstanding windows and broker prefetch.
- Retry backoffs, dead-letter policies, retention.
- Output transaction duration and outbox publisher ordering.

## 33. Micrometer + PromQL for Observing Ordering

An example application-defined metric set:

```text
batch_resequence_received_total{result="accepted"}
batch_resequence_received_total{result="duplicate"}
batch_resequence_received_total{result="conflict"}
batch_resequence_pending_events{pool="worker"}
batch_resequence_gap_age_seconds{pool="worker"}
batch_resequence_applied_total{result="success"}
batch_resequence_cursor_lock_seconds_bucket{le="..."}
batch_resequence_deadletter_total{reason_group="invalid"}
batch_resequence_replay_total{source="broker"}
batch_resequence_inbox_oldest_age_seconds{pool="worker"}
```

**Never tag every time series with `streamId`, `eventId`, `JobExecutionId`, or `ChunkRequest.sequence`**; cardinality can explode and leak business metadata. Use bounded tags like `job_type`, `worker_pool`, `outcome`, and `reason_group`. Keep specific IDs in authorized structured logs/traces.

PromQL examples (assuming exporters use these names):

```promql
# Pending messages per worker pool.
sum by (pool) (batch_resequence_pending_events)
```

```promql
# Rate of business-applied events per instrumentation.
sum (
  rate(batch_resequence_applied_total{result="success"}[5m])
)
```

```promql
# Duplicate deliveries/s.
sum (
  rate(batch_resequence_received_total{result="duplicate"}[5m])
)
```

Counters updated via Micrometer are not atomic with DB commits. For **authoritative business-applied counts**, query committed ledgers/cursors/inboxes and reconcile periodically; real-time metrics are for operations.

## 34. Fault Injection: Testing Ordering and Restarts

| Test | Simulated Event Sequence | Pass Criteria |
| --- | --- | --- |
| Reordered arrival | 3,1,4,2 | Released 1,2,3,4 |
| Pending duplicate | 3,3,1,2 | Sequence 3 applied once only |
| Post-commit duplicate | 1,2,3,2 | Not applied twice; hash/ID match |
| Payload conflict | Seq=3 with two hashes | Quarantined, never overwritten |
| Permanent gap | 1,3,4 without 2 | Cursor stops at 1; alert/recovery triggered |
| Valid tombstone | 1, tombstone(2), 3 | Advances past 2 only if policy allows |
| Workers A/B race cursor | Two workers try applying seq=2 | Serialized lock; single business effect |
| Crash before inbox commit | Message not yet durable | Redelivery does not lose event |
| Crash after inbox commit | ACK not sent yet | Inbox dedupes; worker resumes |
| Crash mid business DML/cursor | Transaction rolls back | Zero partial effects |
| Crash after DB commit before reply | Reply lost | Restart/replay does not double-apply |
| Transaction commit uncertainty | Connection drops at COMMIT | Queries cursor and state to resolve |
| Worker JVM changes | Recovers on another host | No reliance on in-RAM `TreeMap`/`AtomicLong` |
| Source sequence gap | Valid IDs 1,3 without 2 | Detects contract mismatch, does not hang forever |
| Multi-threaded Step | Event 3 finishes faster than 2 | Never commits 3 before 2 on same stream |
| Partition mapping changes | Hash/bucket count altered on restart | Prevents reusing invalid plan |
| Out-of-order remote chunk reply | Reply 11 before 10 | Correlates accurately; reply order not treated as commit order |
| Hot key | One stream carries 90% of traffic | Backpressure, no OOM, fairness across other streams |
| Outbox publisher sends out of order | Stream seq 2 before 1 | Downstream gate or publisher ordering policy catches it |
| Serializer upgrade | Old `ExecutionContext`/`MessageGroupStore` | Compatible recovery or fail-safe |
| Broker DLQ | Poison event 42 | Cursor does not jump past 42 against business policy |

A test asserting only that the buffer sorted items **is insufficient**. Inspect output/ledger/cursor **inside the database post-commit**, duplicate effects, crashes/restarts, and recovery.

## 35. Integration Test for a Durable Cursor

Use a PostgreSQL test database (or Testcontainers PostgreSQL), with `JdbcTemplate` and `TransactionTemplate` on the same DataSource. Fixture:

```sql
-- Initial state:
INSERT INTO ordered_stream_cursor
    (stream_id, last_applied_seq)
VALUES ('B2026-11:account-A', 0);

-- Events arriving out of order:
INSERT INTO ordered_worker_inbox (
    stream_id, seq, event_id, payload_hash, delta_amount
)
VALUES
    ('B2026-11:account-A', 3, 'evt3', 'h3', -80.00),
    ('B2026-11:account-A', 1, 'evt1', 'h1', 100.00);
```

Test logic:

```java
// Pseudocode at test-method level:
// Each service.applyOne() executes one DB transaction.
assertTrue(service.applyOne("B2026-11:account-A"));
// Cursor = 1, balance = 100; event 3 remains PENDING.
assertFalse(service.applyOne("B2026-11:account-A"));
// Event 2 missing -> does not advance to 3.

// Ingest event 2 in a transaction and commit.
insertEvent(2, -40.00);

assertTrue(service.applyOne("B2026-11:account-A"));
// Cursor = 2, balance = 60.
assertTrue(service.applyOne("B2026-11:account-A"));
// Cursor = 3, balance = -20 under simple arithmetic model.

// Redeliver event 2:
assertFalse(service.applyOne("B2026-11:account-A"));
// Does not double-apply -40 delta.
```

**Test notes:** `insertEvent` is a test helper you must implement; each `applyOne` call runs its own transaction. Because the example only performs arithmetic balance updates, `-20` has no overdraft validation; real account logic must enforce business constraints inside the same sequenced transaction.

### Two-Worker Race Test

- Seed events `seq=1,2`.
- Use two threads calling `applyOne(streamId)` concurrently over **two separate database connections**.
- Wait for both to finish.
- Verify `cursor=2`, inbox 1 and 2 both `APPLIED`, and balance equals the exact sum.
- Repeat while injecting an error/rollback on the first worker and verify the second worker never jumps a gap.
- Run across **two separate JVMs/containers** if production deployment is distributed, not merely threads sharing one connection.

**Important:** not every interleaving will cause each thread to apply one event; one thread may hold the lock while the next event isn't ready yet. The crucial assertion is **zero duplicates/gaps and a monotonic cursor**, never forcing a brittle thread schedule.

## 36. Decision Table: When Should You Drop the Resequencer?

| Signal | Usually Suitable Solution |
| --- | --- |
| Input rows independent, idempotent UPSERT writer | No resequencing needed; scale partitioning cleanly |
| Only final CSV output needs sorting | Parallel stage → merge/sort Step |
| Per-key consumer lane + verified ordered broker partition | Separate resequencer may be unneeded; still keep dedupe/restart |
| Multiple events per key arriving out of order | Per-key durable inbox/cursor or resequencer |
| Source sequences lack reliable semantics | Fix source contract before attempting resequencing |
| Global order mandatory | Accept serial commit bottleneck or redesign domain |
| Workers hitting missing sequences from upstream | Replay/gap handling; never grow buffers unboundedly |
| Traffic has millions of streams with large gaps | Durable staging/index; avoid unbounded RAM group stores |
| Writer only needs latest state by version | Version-checked update/CAS without applying every event, **if** domain permits dropping intermediate effects |
| Need exactly-once external API side effects | Idempotency/outbox/consumer contracts; a standalone resequencer is insufficient |

**Never over-engineer “ordering guarantees” stricter than business needs.** Wider ordering scopes almost always reduce useful parallelism.

## 37. Common Design Mistakes

| Anti-Pattern | Why It Is Wrong | Replacement |
| --- | --- | --- |
| `sort(chunk.items)` and assuming the whole Job is ordered | Chunks can commit out of order | Per-stream ordered gate or final merge |
| Using worker receive timestamp as sequence | Networks/schedulers reorder, clocks skew | Source-issued business version |
| Using `ChunkRequest.getSequence()` as business event ID | Transport scope differs from business | Stable `eventId` / stream version |
| Using per-JVM `AtomicLong` as global sequence | State is not shared; resets on restart | Durable sequencing authority |
| Running parallel output executor after resequencer | Release order differs from commit order | Serial lane / per-stream cursor |
| Guarding only `ItemProcessor` with `synchronized` | Does not protect transaction commits | Ordered transaction boundary |
| Unbounded message groups | OOM / HOL blocking | Bounded memory + durable inbox |
| Skipping gaps on every timeout | Dropping events breaks causality | Business-governed replay / tombstone |
| Applying seq=43 while 42 sits in DLQ | Can invert business effects | Stream stays blocked + recovery |
| `ON CONFLICT DO NOTHING` on every duplicate seq | Masks payload conflicts | Verify `eventId`/hash/version |
| Advancing cursor before output commits | Crashes lose events | Same transaction for cursor + output |
| ACKing broker before inbox durability | Crashes lose events | ACK after inbox commit per protocol |
| Returning success `ChunkResponse` on inbox staging alone | Manager checkpoints prematurely | Success only after actual chunk completion |
| Force-releasing semaphores on worker timeout | Worker might still commit | UNKNOWN state; reconciliation/idempotency |
| Storing full pending buffers in `ExecutionContext` | Bloat metadata and break races/restarts | Separate inbox table; context holds pointers only |
| Using a singleton worker `HashMap` for all keys | Concurrency/memory/tenant issues | Sharded/durable state per stream |
| Adding workers during hot-key contention | Row-lock serialization remains the bottleneck | Measure key skew and business sharding |
| Assuming an outbox guarantees publish order | Multi-threaded publishers can send out of order | Ordered publisher / downstream cursor |
| Testing only `1,2,3` inputs | Hides gaps, duplicates, and crashes | Shuffling / fault injection |
| Trusting `Job COMPLETED` proves ordering | Business effects may already be corrupt | Query ledgers/cursors and side effects |

## 38. Runbook When Workers Stall Due to Resequencing

1. **Confirm exact scope:** global order or `streamId`/partition per-key? Which source owns the ordering contract?
2. **Check job metadata:** `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, reader snapshot, and protocol version.
3. **Read durable cursor** for the stalled stream: `last_applied_seq`, pending inbox sequences, newest receive timestamp.
4. **Locate the gap:** is `expected=last+1` in the inbox? Did the producer emit it? Is there a valid tombstone?
5. **Check broker/workers:** queue lag, DLQ, redeliveries, prefetch, consumer concurrency, reply timeouts.
6. **Check infrastructure issues:** DB lock waits, transaction deadlocks, pool exhaustion, storage/WAL, and worker restarts.
7. **Never manually edit the cursor** to “push past” a gap; doing so loses events and corrupts balances.
8. **Recover the missing event from source snapshot/outbox/log**, re-injecting with the **unchanged** `eventId`/sequence.
9. **If unrecoverable**, request an audited business decision for poison/tombstone/compensation.
10. **Resume the drainer** and watch the cursor increment by 1 while backlog/gap age drops.
11. **Reconcile business output:** inbox APPLIED ↔ cursor, balances/ledgers, external outbox events, zero duplicate side effects.
12. **Monitor on scale-up:** bound per-stream concurrency, active streams, queue windows, and serialization bottlenecks.
13. **Add a regression test** for the exact failure mode encountered.

**Security warning:** Never log raw payloads, private keys, access tokens, or entire `ExecutionContext`s. Use allowlisted metadata, authorized trace correlation, and read-only diagnostic queries.

## 39. Production Checklist for Worker Resequencing

- [ ] Explicitly defined global, per-key, or final-output ordering.
- [ ] Avoided a resequencer wherever a final sort/merge suffices.
- [ ] Sequence has a trusted authority scoped by `streamId`/snapshot version.
- [ ] Stable `eventId` exists independently of `JobExecutionId`/`ChunkRequest` sequences.
- [ ] Sequences are gapless or governed by a next-expected manifest/watermark contract.
- [ ] Validation catches duplicates, payload hash conflicts, and late arrivals.
- [ ] Per-stream buffers/windows and total active streams/bytes are bounded.
- [ ] Backpressure and overload policies exist without silently dropping events.
- [ ] Behaviors defined for gap timeouts, poison messages, DLQs, and tombstones.
- [ ] Message release order is never confused with business commit order.
- [ ] When strict effects are needed, serial lanes or per-stream transactional cursors exist.
- [ ] Durable inbox and cursors live in restart-capable storage.
- [ ] Cursors advance strictly in the same transaction as business effects.
- [ ] No alternate code path bypasses the cursor to mutate the same state.
- [ ] Non-idempotent external side effects are never invoked inside the cursor DB transaction.
- [ ] Outbox and publisher/downstream ordering semantics are verified if required.
- [ ] Broker reception ACKs and manager `ChunkResponse` business successes are separated cleanly.
- [ ] Remote chunking workers never return success merely for staging into an inbox.
- [ ] Idempotency covers lost replies, redeliveries, retries, and restarts.
- [ ] Contexts hold only checkpoint/snapshot/partition metadata, never large pending payloads.
- [ ] Multi-threaded Steps are verified for reader/writer thread safety and commit order.
- [ ] Local/remote partition plans stay stable per `JobInstance` across restarts.
- [ ] Spring Integration `Resequencer`/`releaseStrategy`/`MessageGroupStore` are configured properly if used.
- [ ] Default in-memory stores are not used when state must survive crashes.
- [ ] Metrics track pending counts, gap age, duplicates, conflicts, cursor lag, and lock waits.
- [ ] Metrics use low-cardinality tags rather than attaching `eventId`/`streamId` to every series.
- [ ] SQL reconciliation covers inbox/cursor/business state.
- [ ] Tests cover reordered arrivals, duplicates, gaps, payload conflicts, and tombstones.
- [ ] Tests cover crashes before/after inbox commits and before/after business commits.
- [ ] Tests cover two worker JVMs racing on the same stream, reboots/restarts, and remote reply timeouts.
- [ ] Runbooks exist to recover gaps from source snapshots without blindly editing cursors.
- [ ] Jobs are considered complete only when both business invariants and ordering evidence pass.

## 40. Self-Check Questions and Exercises

1. Distinguish **arrival order**, **release order**, **processing order**, and **commit order**.
2. If a worker receives `3,1,4,2`, in what order will a gapless resequencer starting at 1 emit them?
3. Why does releasing messages in order `1,2,3` not guarantee DB commits happen as `1,2,3`?
4. Compare global ordering vs. per-key ordering; when does per-key increase throughput?
5. If source sequences are `10,20,30`, can you use `nextExpected+1`? Why or why not?
6. When can worker-assigned timestamps be wrong as a sequence?
7. Why is `ChunkRequest.getSequence()` not a business operation ID for deduplication across restarts?
8. How does resequencing differ from sorting and aggregation?
9. Why is a `TreeMap` with `synchronized` still not a durable worker resequencer?
10. Suppose event #2 is lost while `#3..#100` arrive properly. What happens to HOL blocking and memory?
11. Name three metrics that reveal prolonged gaps and growing backlogs.
12. Why isn't releasing across a gap on timeout necessarily valid?
13. What must a watermark guarantee to be meaningful for skipping a sequence?
14. How does a tombstone differ from “arbitrarily skipping a seq”?
15. Describe the invariant of `ordered_stream_cursor.last_applied_seq`.
16. Why must you `SELECT cursor FOR UPDATE` before applying `last+1`?
17. If business DML commits before updating the cursor in another transaction, what risk does a crash create?
18. If an inbox insert commits yet the broker ACK is lost, what is the expected outcome on redelivery?
19. If a remote chunk worker stores a request in an inbox and immediately returns a success `ChunkResponse`, where do semantics break?
20. Can inbox and cursor live in two separate DBs and still be treated as one transaction?
21. Why must `ON CONFLICT DO NOTHING` be paired with `eventId`/hash verification?
22. For accounts A and B, how do you allow parallelism while keeping per-account order?
23. If account A represents 90% of traffic, will adding 100 workers necessarily boost throughput?
24. Does an outbox guarantee events publish in order? If not, what else is needed?
25. Does remote partitioning guarantee sorted input solely via `gridSize`?
26. Does a multi-threaded Step using `synchronized read()` guarantee chunk commit order?
27. When a Job restarts on a new worker JVM, where must cursors and inboxes reside?
28. When `cursor=41` and inbox holds `43,44`, what steps are needed before `43` may apply?
29. Design an integration test where two workers concurrently try applying sequence 42; verify only one business effect occurs.
30. Design a fault-injection test crashing post-commit before reply and reconcile zero duplicates.
31. When should you use a final `ORDER BY` instead of online resequencing?
32. Why should you never store an entire resequencing buffer inside `StepExecutionContext`?
33. How does measuring resequencer release/s differ from business applied/s?
34. Describe a policy when a poison message gets stuck at 42 while downstream waits on 43+.
35. Design a dashboard showing pending counts, gap age, applied/s, lock waits, and replay rates.

## 41. References and Version Notes

This lesson uses Spring Batch **5.x** models to explain multi-threaded Steps, remote partitioning, and remote chunking, combined with Spring Integration resequencer concepts. `OrderedEvent`, `InMemoryResequencer`, and `OrderedApplyService` are **illustrative application components**, not built-in Spring Batch APIs.

Official sources to consult during implementation:

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Integration — Resequencer](https://docs.spring.io/spring-integration/reference/resequencer.html)
- [Spring Integration — Aggregator, ReleaseStrategy, and MessageGroupStore](https://docs.spring.io/spring-integration/reference/aggregator.html)
- [Spring Batch — ChunkRequest API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/chunk/ChunkRequest.html)

**Version difference note:** Spring Batch 6.x introduces changes to scaling models and configuration APIs; never copy a 6.x snippet into a 5.x project without checking migration guides. Pin dependency versions and test integrations against your real broker/DB.

## Conclusion

**Worker-side resequencing is valuable only when the order to protect is precisely defined and backed by trustworthy sequences.** For independent workloads, resequencing may be unnecessary; for per-key requirements, favor stable routing and ordered lanes; for out-of-order arrivals, use bounded buffers or **a durable inbox + transactional cursor**. Sorting messages ahead of a writer without controlling **commit order** creates only an illusion of correctness.

When scaling Spring Batch with multi-threaded steps, partitioning, or remote chunking, separate **transport order** from **business event order**, keep replay/idempotency state durable, handle gaps and timeouts by policy, measure head-of-line blocking and backpressure, and verify crashes/restarts alongside business reconciliation. A genuinely safe pipeline achieves target throughput while proving **zero omissions, zero duplicates, and zero out-of-order business effects**.
