# Eventual Order in Spring Batch Remote Chunking

> **Chapter:** Ordering
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and suitable distributed processing. This lesson focuses on ordering when multiple workers process chunks concurrently, retry/restart safety, side-effect accuracy, and choosing an architecture based on actual resources.

In a sequential step, it is easy to picture items being read, processed, and written one after another. When deploying **remote chunking**, the manager reads inputs and sends chunks over middleware to multiple workers, each with its own speed, latency, and failures. A chunk dispatched first **does not necessarily finish first**, and a reply arriving first **does not prove** that chunk's business result may be published first.

**Eventual order** in this lesson is a pragmatic term for a model that **allows intermediate processing/results to arrive out of order, then sorts, validates, or applies them according to a defined business rule**. It is **not a default ordering guarantee** of Spring Batch or a standard broker consistency level. You must state explicitly where order is preserved: **output file order**, **state transition order of an order entity**, **commit order**, or **order observed by users**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **input/read**, **chunk dispatch**, **broker delivery**, **worker processing**, **business commit**, **reply arrival**, and **publish** order.
2. Explain why multi-worker remote chunking does not automatically guarantee global ordering, even when the reader queries with `ORDER BY`.
3. Choose among **no ordering**, **per-key order**, **output-file order**, and **global strict order** based on business invariants.
4. Design **event ID + aggregate key + sequence/version + durable inbox + ordered projector** to tolerate out-of-order arrivals, duplicates, and gaps.
5. Structure retries, rollbacks, timeouts, redeliveries, and restarts without dropping late events or producing double side effects.
6. Measure backlog/reorder lag, head-of-line blocking, and throughput, and build concurrency tests with deliberately inverted completion orders.

## 1. Problem: Manager Reads in Order, Yet Workers Finish Skewed

Suppose a job reads an order state-change file already sorted by sequence:

~~~text
Input:
  event 101: order-42 CREATED
  event 102: order-42 PAID
  event 103: order-42 SHIPPED
  event 104: order-55 CREATED
  event 105: order-55 CANCELLED
~~~

The manager sends:

~~~text
Chunk C-01 -> [101, 102] -> worker A (slow processing)
Chunk C-02 -> [103, 104] -> worker B (fast processing)
Chunk C-03 -> [105]      -> worker C

Dispatch order:   C-01, C-02, C-03
Completion order: C-02, C-03, C-01
Reply order:      C-03, C-02, C-01 (could also differ)
~~~

If worker B immediately writes `SHIPPED` before worker A writes `CREATED`/`PAID`, target state can move backward logically. If all three workers write to one shared file, line order can also invert or writes can overlap.

~~~mermaid
sequenceDiagram
    participant M as Manager / reader
    participant Q as Broker
    participant A as Worker A
    participant B as Worker B
    participant D as Business DB
    M->>Q: Chunk C-01 [seq 1..100]
    M->>Q: Chunk C-02 [seq 101..200]
    Q->>A: Deliver C-01
    Q->>B: Deliver C-02
    Note over A: Slow API / DB lock
    B->>D: Commit C-02 first
    B-->>M: Reply C-02
    A->>D: Commit C-01 later
    A-->>M: Reply C-01
    Note over M,D: Reading in order does not mean committing in order
~~~

**Never deduce** “item order is preserved because the manager has one `ItemReader`” when workers process concurrently. A chunk itself can hold multiple items, and side-effect execution order inside a chunk still depends on processor/writer logic and application concurrency.

## 2. Seven Kinds of Order to Distinguish

| Type | Explanation | Guaranteed When Scaling Remote Workers? |
| --- | --- | --- |
| **Source order** | Physical/logical item position in the snapshot | Knowable if source has stable key/sort; does not imply completion order |
| **Read order** | Order the reader returns items to the manager | Depends on reader/SQL/snapshot; needs `ORDER BY` or file order |
| **Dispatch order** | Order the manager sends chunk requests | Can be ordered at producer; middleware/concurrency can change delivery |
| **Delivery order** | Order workers receive requests | Depends on broker/partition/consumer/ack/redelivery |
| **Completion/commit order** | Which worker finishes and commits first | **Not** guaranteed across independent workers |
| **Reply arrival order** | Which acknowledgement the manager receives first | Depends on network, broker, concurrency; **not** commit order |
| **Publish/visible order** | Order downstream observes results | Must be designed explicitly if business requires it |

For instance, in Kafka, order is defined **within a single topic partition**, with no global FIFO across partitions. Even when the broker delivers messages by offset within a partition, **parallel application processing after receipt** or retries/redeliveries can still complete side effects out of order.

With RabbitMQ, a queue can dispatch deliveries in a certain order depending on consumer setup, yet **multiple consumers, prefetch, requeues, and async processing** forbid treating business commits as global FIFO. Verify both the broker/adapter contract **and** worker execution behavior.

### Reader SQL Must Also Be Deterministically Ordered

~~~sql
-- A stable sort key is recommended; created_at alone can have duplicates.
SELECT id, aggregate_id, aggregate_seq, payload
FROM input_event
WHERE source_version = :sourceVersion
ORDER BY aggregate_id, aggregate_seq, id;
~~~

`ORDER BY` defines query order; if inputs mutate across chunks/pages, item order or membership can **drift**. Use appropriate snapshots/manifests, watermarks, and stable keys. Even when the reader returns rows in order, **worker commits** can still skew.

## 3. At What Level Does Remote Chunking Operate?

Under the common Spring Batch Integration remote chunking pattern:

1. The manager owns the `ItemReader` and assembles chunks from read items.
2. The manager sends **chunk requests** to middleware.
3. Workers receive chunks and run processing/writing using configured components.
4. Workers reply with outcomes so the manager coordinates progress/status.
5. `JobRepository`/`StepExecution` reflects step lifecycle according to configuration and version.

~~~mermaid
flowchart LR
    S[("Source snapshot")] --> R["Manager ItemReader"]
    R --> C["Chunk requests C-01, C-02, C-03"]
    C --> B["Message broker"]
    B --> W1["Worker 1"]
    B --> W2["Worker 2"]
    B --> W3["Worker 3"]
    W1 --> D[("Business output / inbox")]
    W2 --> D
    W3 --> D
    W1 --> Q["Replies"]
    W2 --> Q
    W3 --> Q
    Q --> M["Manager step"]
~~~

**Do not equate** remote chunking with remote partitioning:

| Pattern | Who Reads Input? | Dispatched Unit | Ordering Implication |
| --- | --- | --- | --- |
| **Remote chunking** | Typically manager | Chunk items | Chunks dispatch sequentially, yet worker completion can skew |
| **Remote partitioning** | Worker step | `StepExecution`/`ExecutionContext` per partition | Each partition reads its own slice; no total order across partitions |
| **Local multi-threaded step** | One step with chunk threads | Chunk tasks in JVM | Can skew order even without a broker |
| **Parallel steps** | Each step/flow has its own reader | Flow/step executions | No order across flows without explicit dependencies |

Request/reply message types, correlation, timeouts, and transactions depend on **Spring Batch/Spring Integration versions and adapters**. Never infer from an assumed `sequence` class/field name that the framework provides an automatic **business event reorderer**.

## 4. Defining Order Accurately by Business Domain

Before choosing a solution, answer **“order of what?”**.

### 4.1. No Ordering Needed

For example, each item updates an independent customer, yielding a set of rows whose order does not matter. Then:

- Workers can commit in any order.
- Unique business keys / idempotency prevent duplicates on replay.
- Before publishing, verify **full input/output coverage** rather than forcing FIFO commits.

**This is usually the most scalable option** when business rules permit.

### 4.2. Per-Key Order

For example, events for **the same `orderId`**:

~~~text
order-42, seq 1: CREATED
order-42, seq 2: PAID
order-42, seq 3: SHIPPED
~~~

Goal:

~~~text
For each (tenantId, orderId):
  apply seq=1 before seq=2 before seq=3.
No requirement that order-42 and order-55 synchronize order with each other.
~~~

This is **per-aggregate-key ordering**. Shard/route by key, keep one sequential worker per key, or **accept out-of-order arrivals and re-order them** in a durable inbox/sequencer.

### 4.3. Output File/Report Order

If a single final CSV must be sorted by `(businessDate, orderId)`, workers **do not need to commit in order**. They can write separate staged objects/rows, and a final merge/sort step produces the deterministically ordered report.

### 4.4. Global Strict Order

Some workflows require **all side effects** to happen strictly in global order 1, 2, 3, ... system-wide.

That is a strong constraint; use an appropriate **sequencer/serial execution or centralized ordering protocol**, accepting constrained parallelism. You cannot achieve strict global business commit order merely by reading FIFO and scattering chunks freely to 20 workers.

### 4.5. “Eventual Order” Is Not Eventual Consistency

- *Eventual consistency* describes replica/read convergence under system contracts.
- *Out-of-order processing* describes **execution/observation order** of events.
- *Eventual ordered publication* in this lesson is **an application design**: durably buffer results and publish/apply them in sequence when preconditions hold.

**A system can be eventually consistent yet stay permanently misordered** without sequence tracking and reconciliation logic. Conversely, you can process chunks out of order yet produce a properly ordered final output via a merge step.

## 5. Why Not Rely on Timestamps as Ordering?

Suppose two producers emit events:

~~~text
2026-11-26T08:15:10.001Z event A
2026-11-26T08:15:10.001Z event B
~~~

Timestamps collide; clocks drift across hosts; network delays cause late arrivals. `eventTime` is useful for analytics and windowing, yet **is not a unique total order** unless the business protocol explicitly defines tie-breakers and producer consistency.

### Recommended Metadata

~~~json
{
  "tenantId": "tenant-A",
  "aggregateType": "ORDER",
  "aggregateId": "order-42",
  "eventId": "event-42-v3",
  "sequence": 3,
  "sourceVersion": "orders-cdc-snapshot-v1",
  "eventType": "ORDER_SHIPPED",
  "payloadHash": "sha256-of-canonical-payload",
  "eventTime": "2026-11-26T08:15:10Z"
}
~~~

This is an illustrative data sample; `payloadHash` is a placeholder, not a valid SHA-256 digest. Real systems need canonical payload representations and stable source identities.

**Every event needs:**

- `eventId` stable across retries/redeliveries.
- `aggregateId` (plus tenant/namespace) indicating **which chain has its own order**.
- `sequence` or version issued by **an authoritative source** under consistent rules.
- `sourceVersion`/manifest if the source set must be frozen for restarts.
- Payload fingerprint to detect **same `eventId` with mutated payload**.

### Must Sequences Be Contiguous?

Not every data stream emits contiguous 1, 2, 3 numbers. A global CDC offset can jump relative to a single aggregate. Without contiguous per-aggregate sequences, you cannot mechanically apply a `lastSeq+1` rule.

Options to define explicitly:

1. Issue **contiguous per-aggregate sequences** at the source.
2. Attach `previousEventId` or predecessor version to declare dependencies.
3. Use a frozen watermark/end-of-stream/manifest and sort by ordered key, with checks for missing events.

**Never assume “higher seq is enough”** when an intermediate event carries a mandatory side effect.

## 6. Anti-Pattern: Workers Updating Order State Directly

Suppose the processor receives an event and the writer runs:

~~~java
// DANGEROUS if event 3 arrives before events 1, 2:
jdbc.update(
    "UPDATE orders SET status=? WHERE tenant_id=? AND order_id=?",
    event.newStatus(), event.tenantId(), event.orderId());
~~~

Scenario:

~~~text
Worker B writes order-42 SHIPPED (seq 3)
Worker A writes order-42 PAID    (seq 2) arriving late

Final state can regress from SHIPPED back to PAID.
~~~

Adding `synchronized` inside one worker JVM **does not** protect other worker JVMs. A unique constraint on `eventId` is also **insufficient**, because event 2 and event 3 are **two distinct valid events** that merely arrived out of order.

### When Is a Conditional Monotonic Version Update Enough?

If each event carries **a complete snapshot of the new state** and business rules permit skipping old states once a newer state has applied, you can use:

~~~sql
UPDATE orders
SET status = :newStatus, last_version = :newVersion
WHERE tenant_id = :tenantId
  AND order_id = :orderId
  AND last_version < :newVersion;
~~~

However, this is **last-version-wins**:

- Version 3 can apply before 2, after which version 2 is ignored.
- This is **valid only** if event 2 carries no mandatory side effect (e.g., payment capture, ledger entry, email).
- If events are **commands/deltas** that must execute sequentially, dropping event 2 loses effects.

**Never use last-version-wins for financial transactions** where each event represents an independent monetary change. Preserve every operation and its contractual sequence.

## 7. Solution A: Sequential Processing per Aggregate Key

One possible design:

~~~text
Route key = (tenantId, orderId)

All events for the same orderId
  -> same logical shard/consumer
  -> processed sequentially in source sequence order

Different orderIds
  -> multiple shards/consumers running in parallel
~~~

### Conditions to Truly Preserve Order

| Condition | Why |
| --- | --- |
| Authoritative producer sequences | Workers know which event must go first |
| Same aggregate key enters same ordered lane | No two independent workers race on the same aggregate |
| One lane does not run concurrent side effects | Delivery FIFO does not guarantee commit FIFO |
| Retrying a failed event blocks later events | Avoids skipping predecessors |
| Worker failover preserves checkpoints and lock ownership | Old and new workers never apply concurrently |
| Business writer is idempotent | Redelivery / lost ACKs can still replay events |

**Note:** Remote chunking managers split by **read chunk size**, not automatically grouping all events of one `orderId` into the same broker partition or worker. Setting Kafka message keys solely to `chunkId` will not protect per-order ordering if an order spans chunks.

### When Routing Cannot Be Guaranteed

When order events interleave in a file and multiple chunk workers process concurrently, forcing one worker/aggregate via custom adapters can be complex. **Durable inbox + ordered projector** is often simpler to reason about and test: remote workers process chunks to **stage** events, while a separate layer applies them in per-key order.

## 8. Solution B: Receive in Any Order, Persist to Durable Inbox, Then Apply in Sequence

This is a practical architecture when remote chunking needs high throughput while the target requires **ordered per-order state transitions**.

~~~mermaid
flowchart LR
    R["Manager Reader"] --> C["Remote chunk requests"]
    C --> W1["Worker A"]
    C --> W2["Worker B"]
    C --> W3["Worker C"]
    W1 --> I[("Durable inbox<br/>eventId + orderId + seq")]
    W2 --> I
    W3 --> I
    I --> K["Per-order sequencer<br/>find next expected seq"]
    K --> P[("Order projection / ledger")]
    P --> M["Reconciliation / publish gate"]
~~~

**Core idea:**

1. Manager/workers may transport and receive events out of order.
2. Remote workers **only persist events with durable identities** into the inbox transactionally, preventing duplicate writes.
3. The ordered projector reads **the next applicable event** per aggregate, locks state/claims properly, and commits effects.
4. Early future events remain `PENDING`; predecessors are never skipped automatically.
5. A remote chunk finishing proves only **inbox staging**, not yet that final business state has applied completely.

### Two Different Completion Criteria

| Stage | Complete When | What Can Be Reported? |
| --- | --- | --- |
| **Remote chunk ingestion** | All snapshot items are persisted in inbox / classified per contract | `INGESTED` or ingestion Batch step `COMPLETED` |
| **Ordered projection** | All applicable events applied after predecessors; no unresolved gaps | `APPLIED/RECONCILED` |
| **Publication** | Data audit and side effects pass quality gates | Safe to publish downstream |

If business users interpret `BatchStatus.COMPLETED` as “orders are in their final state”, **do not** let the job finish ingestion alone and report business success. Add orchestration/steps checking projection completeness or separate clearly named workflow states.

## 9. PostgreSQL Inbox and Projection Design

For illustration, assume the source guarantees **contiguous `sequence` starting from 1 per `(tenantId, orderId)`**. If the source does not guarantee this, switch to predecessor/watermark algorithms rather than copying `last_sequence+1`.

### 9.1. Table Receiving Events Regardless of Arrival Order

~~~sql
CREATE TABLE order_event_inbox (
    tenant_id       VARCHAR(80) NOT NULL,
    event_id        VARCHAR(160) NOT NULL,
    order_id        VARCHAR(160) NOT NULL,
    source_version  VARCHAR(160) NOT NULL,
    event_seq       BIGINT NOT NULL CHECK (event_seq >= 1),
    new_status      VARCHAR(40) NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    arrived_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    applied_at      TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, event_id),
    UNIQUE (tenant_id, order_id, event_seq)
);

CREATE INDEX idx_order_inbox_pending
ON order_event_inbox (tenant_id, order_id, event_seq)
WHERE applied_at IS NULL;
~~~

The two constraints serve distinct purposes:

- `PRIMARY KEY(tenant_id, event_id)` blocks **the same event** from duplicate ingestion.
- `UNIQUE(tenant_id, order_id, event_seq)` blocks **two different events from claiming the same sequence slot** of an order.

Never blindly `ON CONFLICT DO NOTHING` across all constraints, because same sequence with differing event ID/payload is an **identity conflict** requiring investigation.

### 9.2. Current State Table

~~~sql
CREATE TABLE order_projection (
    tenant_id         VARCHAR(80) NOT NULL,
    order_id          VARCHAR(160) NOT NULL,
    last_sequence     BIGINT NOT NULL DEFAULT 0,
    current_status    VARCHAR(40) NOT NULL DEFAULT 'UNINITIALIZED',
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, order_id)
);
~~~

`last_sequence` is the **applied watermark**, not the highest received sequence. If the inbox holds seq 3 without seq 2, `last_sequence` stays at 1.

### 9.3. State Evolution Example Under Skewed Arrival

| Time | Newly Received Inbox Event | `last_sequence` | Projection |
| --- | --- | ---: | --- |
| T0 | None | 0 | `UNINITIALIZED` |
| T1 | seq 3 (`SHIPPED`) | 0 | Not applied yet |
| T2 | seq 1 (`CREATED`) | 1 | `CREATED` |
| T3 | seq 2 (`PAID`) | 3 after draining 2 then 3 | `SHIPPED` |
| T4 | redelivery seq 2 | 3 | Duplicate no-op (payload must match) |

This is an outcome **of the projector designed here**, not Spring Batch automatically reordering chunks.

## 10. Remote Worker `ItemWriter` Writes Only Idempotently to Inbox

Java 17, Spring Batch 5.x, Spring JDBC, and PostgreSQL example:

~~~java
public record OrderStatusEvent(
        String tenantId,
        String orderId,
        String eventId,
        String sourceVersion,
        long sequence,
        String newStatus,
        String payloadHash) {}
~~~

These fields must come from a **validated/frozen source**; never generate `eventId = UUID.randomUUID()` inside `process(...)` if the same business event can be resent.

~~~java
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderInboxWriter
        implements ItemWriter<OrderStatusEvent> {

    private final JdbcTemplate jdbc;

    public OrderInboxWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends OrderStatusEvent> chunk) {
        for (OrderStatusEvent event : chunk) {
            int inserted = jdbc.update(
                    """
                    INSERT INTO order_event_inbox
                      (tenant_id, event_id, order_id, source_version,
                       event_seq, new_status, payload_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (tenant_id, event_id) DO NOTHING
                    """,
                    event.tenantId(),
                    event.eventId(),
                    event.orderId(),
                    event.sourceVersion(),
                    event.sequence(),
                    event.newStatus(),
                    event.payloadHash());

            if (inserted == 1) {
                continue; // New event, does not mean already applied.
            }

            Boolean same = jdbc.queryForObject(
                    """
                    SELECT order_id = ?
                       AND source_version = ?
                       AND event_seq = ?
                       AND new_status = ?
                       AND payload_hash = ?
                    FROM order_event_inbox
                    WHERE tenant_id = ? AND event_id = ?
                    """,
                    Boolean.class,
                    event.orderId(),
                    event.sourceVersion(),
                    event.sequence(),
                    event.newStatus(),
                    event.payloadHash(),
                    event.tenantId(),
                    event.eventId());

            if (!Boolean.TRUE.equals(same)) {
                throw new IllegalStateException(
                        "Duplicate eventId with different payload/sequence");
            }
            // Valid duplicate delivery: preserve existing applied_at.
        }
    }
}
~~~

**Limits and conditions:**

1. The two public top-level types in the two code blocks belong in **separate Java files**; this snippet omits full beans and imports.
2. The writer must run inside a **transaction bound to the inbox table's DataSource**; test timeouts/rollbacks on the real database.
3. `ON CONFLICT (tenant_id,event_id) DO NOTHING` handles only duplicate keys; if `UNIQUE(tenant_id,order_id,event_seq)` fails due to another event, the transaction fails — a conflict signal **never to skip automatically**.
4. For previously committed duplicates, verify payloads **match** before no-op. Never clear or reset `applied_at` on restart.
5. Test concurrent inserts and visibility under your exact isolation level/driver; this SQL is not portable across every DBMS.
6. `ItemWriter.write` returning does not mean the transaction committed. Only after commit is the event durably in the inbox.
7. This is an **ingestion writer**, not yet executing order-state side effects. The downstream projector decides when to apply.

### Why Not Store Received Count as Sequence?

`event_seq` expresses source business order; `arrived_at` or a DB identity column reflects only **arrival order**, which transport/retries can scramble. Using insertion order as a “new sequence” legitimizes out-of-order delivery into permanent wrong order.

## 11. Ordered Projector: Apply Only Next Expected Sequence

In this example, `order_projection.last_sequence` initializes to 0. A per-aggregate projector processes received-but-unapplied events:

~~~sql
-- PostgreSQL, simulating an APPLY transaction for one order.
BEGIN;

-- Create initial state row if missing.
INSERT INTO order_projection
    (tenant_id, order_id, last_sequence, current_status)
VALUES (:tenantId, :orderId, 0, 'UNINITIALIZED')
ON CONFLICT (tenant_id, order_id) DO NOTHING;

-- Lock the aggregate row so another projector cannot apply concurrently.
SELECT last_sequence
FROM order_projection
WHERE tenant_id = :tenantId AND order_id = :orderId
FOR UPDATE;

-- Application extracts last_sequence and computes next = last_sequence + 1.
SELECT event_id, event_seq, new_status
FROM order_event_inbox
WHERE tenant_id = :tenantId
  AND order_id = :orderId
  AND event_seq = :nextSequence
  AND applied_at IS NULL
FOR UPDATE;

-- Only if next event is found and transition validates:
UPDATE order_projection
SET current_status = :newStatus,
    last_sequence = :nextSequence,
    updated_at = NOW()
WHERE tenant_id = :tenantId
  AND order_id = :orderId
  AND last_sequence = :previousSequence;

UPDATE order_event_inbox
SET applied_at = NOW()
WHERE tenant_id = :tenantId
  AND event_id = :eventId
  AND applied_at IS NULL;

COMMIT;
~~~

This is an **illustrative SQL sequence**, not a standalone runnable script: `:nextSequence`, `:previousSequence`, and `:eventId` are computed by the application from `SELECT` results; if no next event exists, **skip the UPDATEs** and end/commit cleanly. Always check affected row counts and transaction outcomes; never treat `UPDATE ... WHERE last_sequence=...` affecting 0 rows as success.

### Why Lock the Aggregate Row?

If projectors A and B both read `last_sequence=1` and apply seq 2, an effect can run twice. `SELECT ... FOR UPDATE` on **the same projection row** inside the transaction serializes updates for that aggregate, while distinct aggregates run in parallel.

When an aggregate lacks a row yet, `INSERT ... ON CONFLICT DO NOTHING` followed by locking establishes the exact row to lock. Test concurrent inserts/transactions on real PostgreSQL.

### Validate State Transitions, Not Only Sequence Numbers

~~~text
CREATED -> PAID -> SHIPPED

CREATED -> SHIPPED may be invalid
SHIPPED -> PAID may also be invalid
~~~

Even when seq 2 follows seq 1, event types/payloads can still violate domain rules. If the projector hits an invalid event, record a clear business error and route to quarantine/review; **never silently increment `last_sequence`** and skip a mandatory event.

### Draining Multiple Events

After applying seq 2, if seq 3 already waits in the inbox, the projector can:

- Apply seq 3 in the next transaction, or
- Apply a short contiguous batch inside an appropriately bounded transaction.

Never hold one massive transaction/lock across millions of events for a hot order. Balance lock duration, batch size, throughput, and retryability; measure **head-of-line blocking** per aggregate.

### Side Effects Outside the Database

If seq 2 also calls a payment API or publishes to Kafka:

- Never invoke external side effects directly under the row lock assuming `ROLLBACK` will undo them.
- Persist an **outbox / durable intent** in the same transaction as the DB state update, then have a dispatcher emit it with a **stable operation ID / idempotency key**.
- Downstream may still receive duplicate events; consumer inbox/dedup/ordering remains necessary.
- Before provider confirmation, never mark business outcome `CONFIRMED` merely because an HTTP request was sent.

**Ordering and idempotency are two distinct properties.** An operation can run in order yet twice; or each event can run once yet out of order.

## 12. Gaps, Late Arrivals, and Head-of-Line Blocking

Suppose `order-42` applied seq 10 and received seq 12 without seq 11:

~~~text
lastSequence = 10
inbox        = {12}
nextExpected = 11

Safe decision:
  - keep 12 as PENDING;
  - record gap at 11;
  - do not apply 12 when strict per-key order is required;
  - investigate or request replay of seq 11.
~~~

### No Single Gap Timeout Fits Every Business

| Option | When Reasonable? | Risk |
| --- | --- | --- |
| **Wait for predecessor** | State transitions strictly require order | Hot aggregates can stall for a long time |
| **Request replay from source** | Source keeps reliable event log/manifest | Source retention may expire |
| **Quarantine and human review** | Missing event cannot be inferred | Adds latency; needs a clear runbook |
| **Skip gap with proof** | Source confirms that sequence never existed / was voided | Never guess “missing number doesn't matter” |
| **Rebuild projection from immutable snapshot** | Full source history/snapshot exists | Compute-heavy; still needs publish gate |
| **Apply max version** | Events are full-state snapshots and contract allows it | Drops intermediate side effects if misused |

### Head-of-Line Blocking

If `order-42` waits on seq 11, events 12..500 accumulate behind it. Yet other orders **keep progressing** as long as the sequencer locks per aggregate rather than holding a global mutex.

Signals to watch:

- `next_expected_seq` and `max_received_seq`.
- Age of the oldest gap.
- Number of blocked aggregates.
- Count and max age of unapplied inbox events.
- Apply throughput per key/shard.

Never treat `MAX(event_seq)` as “processed up to” while gaps exist.

## 13. Out-of-Order Replies Are Not Errors

In remote chunking, the manager can receive a reply for chunk C-02 before C-01. If the system/adapter permits multiple in-flight requests, this can be **normal behavior**:

~~~text
Dispatch:
  C-01 -> C-02 -> C-03

Reply arrival:
  C-02 <- C-03 <- C-01

Business inbox:
  each chunk committed its own events transactionally.
~~~

Do not:

- Match C-02's reply to C-01's checkpoint merely because it arrived first.
- Substitute “reply #2” for **request correlation ID**.
- Treat a late reply as a **new business event**.
- Use reply arrival order as the write order of a final report.

### Identifiers to Keep Distinct

| ID | Scope | Purpose |
| --- | --- | --- |
| `JobInstanceId` | Logical job + identifying parameters | Links restarts together |
| `JobExecutionId` | One job run attempt | Traces an attempt |
| `StepExecutionId` | One step execution | Metadata/counters/checkpoints |
| `chunkRequestId`/logical sequence | Chunk request per adapter/application | Matches reply to request |
| `messageId` | Broker delivery | Investigates transport/redelivery |
| `eventId` | Business event | Deduplicates inbox across retries/restarts |
| `aggregateId + sequence` | Business order | Projects the exact next event |

`chunkRequestId` here is a conceptual name, **not an assertion** that every Spring Batch version exposes a field with that exact name. Use the IDs/correlations and sequences provided by your actual Spring Batch Integration adapter.

### Lost Reply Scenario

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant I as Inbox DB
    M->>B: Chunk C-05
    B->>W: Deliver C-05
    W->>I: INSERT events (transaction)
    I-->>W: COMMIT
    W--xM: Reply/ACK lost
    Note over M: Timeout does not prove commit failed
    B->>W: Redelivery (if transport requires)
    W->>I: INSERT same event IDs
    I-->>W: Duplicate with matching payload -> no-op
    W-->>M: Correlated reply
~~~

Exact broker redelivery/ACK behavior depends on middleware/configuration. **Do not** treat the diagram as a guarantee that every adapter always redelivers and the manager always auto-reconciles. Test the real flow.

## 14. Retry, Rollback, Restart: Ordering Must Hold Across Replays

### Worker Retry

If a worker hits a transient DB error and retries a chunk:

- It may re-run `ItemProcessor`/`ItemWriter` for those items.
- Items in the chunk do not become **new business events**.
- Keep `eventId`/`aggregate_seq` stable.
- If the inbox committed on the first try and the reply was lost, the second try must recognize duplicates.

### Transaction Rollback

If the worker writes into the same business database transaction and rolls back before commit, uncommitted inbox rows vanish. Retries can re-insert them. However, if the writer called external APIs, published messages, or wrote another database **outside the transaction**, rollback does not undo those side effects.

### Restarting the Same `JobInstance`

`JobExecutionId`/`StepExecutionId` can change. The manager's reader may re-read some items depending on checkpoints and how middleware confirms chunk requests. **Event identities must stay identical** because each event originates from the source snapshot:

~~~text
Before restart:
  eventId=event-42-v2, seq=2

After restart:
  eventId=event-42-v2, seq=2    (unchanged)

JobExecutionId / StepExecutionId may change.
~~~

Never generate `UUID.randomUUID()` per processor call or use `StepExecutionId` as the event ID; doing so turns a duplicate delivery into a brand-new event that can apply twice.

### Partitioned Input and Ordering

If input is an ordered event log:

- Fix a **snapshot/watermark** so contents never shift across runs.
- If partitioning sources by business aggregate, each aggregate needs consistent worker ownership.
- If chunks mix events from multiple aggregates, the ordered projector must coordinate by key post-ingestion.
- A `COMPLETED` Batch partition does not prove all downstream projections applied when ingestion and projection are separate phases.

## 15. Defining Atomic Completion and Publish Gates

A system typically has three separate questions:

1. **Received all inputs?** Every event in the snapshot has a valid inbox row or permitted outcome.
2. **Applied in order?** Every aggregate has contiguous applied sequences up to its target watermark with no critical gaps.
3. **Published results?** Downstream sees a consistent, approved snapshot/report.

~~~mermaid
flowchart TD
    S["Sealed source manifest / expected events"] --> I["Remote chunk ingestion"]
    I --> A["Inbox reconciliation"]
    A --> G{"Expected events received?<br/>duplicates/conflicts resolved?"}
    G -- "No" --> H["Fail/hold + replay missing events"]
    G -- "Yes" --> P["Ordered projector"]
    P --> O{"All aggregate watermarks reached?<br/>no blocking gaps?"}
    O -- "No" --> H
    O -- "Yes" --> V["Validate business output"]
    V --> U{"Quality gate passed?"}
    U -- "No" --> H
    U -- "Yes" --> M["Publish / accept"]
~~~

### Reconciliation Invariants

For a frozen snapshot:

~~~text
Expected source event IDs
    = received distinct event IDs
      ∪ explicitly rejected event IDs (if policy permits)

Applied per aggregate:
    [1 .. targetSequence]  (when source specifies contiguous seq)

Forbidden:
    eventId A applied twice
    sequence 3 applied before sequence 2 when strict order is required
    event received with no recorded outcome
~~~

If one event spawns multiple business operations, extend invariants across operation keys; never use one `eventId` as proof that all downstream side effects completed.

### Never Equate Step `COMPLETED` With Publish `COMPLETED`

A manager step that finishes sending/receiving chunks per adapter semantics may have achieved only **ingestion complete**. If the business needs ordered projections and a final report, use a **post-ingestion verification step** or separate workflow orchestrator with clear status names instead of displaying “order updates complete” while inbox gaps remain.

## 16. Final Report/CSV: Sorting Can Happen at the Merge Step

A common scenario is needing **only the final file sorted**, with no event-order side effects. You do not need to serialize all workers:

~~~text
Worker A -> staging/attempt-501/chunk-C01.csv
Worker B -> staging/attempt-501/chunk-C02.csv
Worker C -> staging/attempt-501/chunk-C03.csv

Reconciler:
  verify chunks, dedupe, choose accepted result

Merger:
  sort by (businessDate, orderId, sourceSequence)
  write immutable final report

Publisher:
  point final manifest to verified report
~~~

### What Must Be Verified

- Does data have a **stable sort key and unique tie-breaker**?
- Are all source records/events from the manifest present?
- Did a re-dispatched chunk create two staged files? Pick one accepted result.
- Is there enough RAM for sorting? For millions of records, use external merge sort, a staging table/index, or an appropriate data-processing framework.
- Does the output store support atomic manifest/pointer publication? Never treat multi-object copies as a multi-file transaction.
- A merge step **cannot fix** external side effects already applied out of order earlier.

**Decoupling output order from commit order** significantly increases throughput when the business cares only about data presentation rather than global FIFO worker writes.

## 17. Performance: Stricter Ordering Bounds Parallelism

Suppose 12 workers each average 1,000 events/s when not waiting on predecessors. A global serial coordinator caps at 1,500 events/s.

~~~text
Worker potential (theoretical):
  12 × 1,000 = 12,000 events/s

If every event must pass through one 1,500 events/s sequencer:
  end-to-end throughput ≤ 1,500 events/s
~~~

These numbers are hypothetical illustrations of **final bottlenecks**, not Spring Batch benchmarks. You can shard the sequencer **by aggregate key** if ordering is required only per key. A very hot aggregate remains bounded by its single ordered lane.

### Head-of-Line Blocking Across Layers

| Layer | Cause | Mitigation |
| --- | --- | --- |
| Manager | Waits on earlier chunk/reply per adapter | Track outstanding requests, timeouts, correlation design |
| Broker | One queue/partition stuck retrying a message | Poison-message policy, partitioning, backpressure |
| Worker | Slow HTTP/DB inside a chunk | Timeouts, bounded retries, split ops if contract allows |
| Inbox | Missing predecessor event | Replay gaps, source watermarks, quarantine |
| Sequencer | Hot aggregate / row lock | Shard by key, batch contiguous events within bounds |
| Output merge | External sort/I/O | Parallel sort then ordered merge, optimize staging |
| Publish | Quality gate unmet | Detect errors/quarantine early rather than waiting until the end |

### What Impact Does Chunk Size Have?

- Larger chunks cut messaging overhead yet lengthen per-request execution and replay cost on failure.
- Smaller chunks balance distribution better yet increase broker traffic, metadata/correlation, and overhead.
- Chunk size **does not enforce commit order**. Small C-01 and large C-02 can still finish in any order if workloads differ.
- If a chunk mixes many aggregates, rolling back for one event delays unrelated aggregates; measure coupling.

### Never Open Unbounded Concurrency

~~~text
Manager active chunk requests
  × worker consumers
  × concurrent DB/HTTP calls per worker
~~~

This illustrates load amplification, not an exact connection formula. Measure DB pools, lock waits, broker lag, worker CPU, inbox/outbox write IOPS, and downstream quotas. Adding workers while the sequencer is saturated only inflates backlogs.

## 18. Observing Eventual Order With Metrics and Logs

Metrics should separate **ingestion, sequencing, and application** as three distinct activities:

| Metric / Signal | Meaning |
| --- | --- |
| `chunk_requests_dispatched_total` | Requests sent by manager |
| `chunk_replies_received_total` | Replies received (may include retries/duplicates per adapter) |
| `chunk_inflight_count` | Unconfirmed work units |
| `chunk_reply_out_of_order_total` | Replies arriving out of dispatch order; **not automatically an error** |
| `inbox_unique_events_total` | Unique event identities committed to inbox |
| `inbox_duplicate_deliveries_total` | Valid duplicates deduplicated |
| `inbox_identity_conflicts_total` | Same ID/seq with differing payloads |
| `ordered_events_applied_total` | Validly applied events |
| `ordering_gap_aggregates_count` | Aggregates currently missing predecessors |
| `ordering_gap_age_seconds` | Age of existing gaps |
| `max_received_minus_applied_seq` | Sequence distance, meaningful only under matching source semantics |
| `reconciliation_mismatch_total` | Discrepancies across input/inbox/projection/output |
| `worker_retry_exhausted_total` | Worker requests exhausting retry budgets |
| `publish_blocked_total` | Publications blocked by missing/uncertain outcomes |

### Event Logging With Proper Correlation

~~~json
{
  "event": "ordered_projection_gap",
  "jobExecutionId": 502,
  "stepExecutionId": 719,
  "sourceVersion": "orders-cdc-snapshot-v1",
  "partitionName": "remote-chunk-manager",
  "aggregateType": "ORDER",
  "aggregateId": "order-42",
  "lastAppliedSequence": 10,
  "nextExpectedSequence": 11,
  "maxReceivedSequence": 12,
  "errorCode": "MISSING_PREDECESSOR"
}
~~~

This is an **application-designed log schema**, not fields emitted automatically by Spring Batch. `aggregateId` or `orderId` may be sensitive/high-cardinality identifiers; apply masking and proper access controls.

**Never** attach unbounded `aggregateId`, `eventId`, or `StepExecutionId` labels to Prometheus metrics. Aggregate metrics by job/errorCode/shard, keeping detailed identity records in indexed, retention-managed logs/audits/inboxes.

## 19. Testing With Intentionally Inverted Chunk Completion

Testing a single sequential worker proves nothing about remote ordering. Spin up **two real workers/connections** or an equivalent broker setup, using latches/fault injection to invert completion order relative to dispatch.

### 19.1. Fixture With Expected Outcomes

~~~text
Source snapshot:
  order-A seq 1 CREATED
  order-A seq 2 PAID
  order-A seq 3 SHIPPED
  order-B seq 1 CREATED
  order-B seq 2 CANCELLED

Workers receive:
  C-1 -> order-A seq 1, order-B seq 1
  C-2 -> order-A seq 2, order-B seq 2
  C-3 -> order-A seq 3

Force completion:
  C-3, C-2, C-1

Expected inbox:
  all 5 unique event IDs present

Expected projection after drain:
  order-A: lastSeq=3, status=SHIPPED
  order-B: lastSeq=2, status=CANCELLED
~~~

### 19.2. Unit Test for Duplicate-Receiving Writer

Against a test database with the schema above:

~~~java
@Test
void cungEventIdDuocGhiInboxMotLan() {
    OrderStatusEvent event = new OrderStatusEvent(
            "tenant-A", "order-42", "event-42-v2",
            "snapshot-001", 2L, "PAID", "hash-v2");

    Chunk<OrderStatusEvent> chunk = new Chunk<>(List.of(event));

    transactionTemplate.executeWithoutResult(
            status -> writer.write(chunk));

    transactionTemplate.executeWithoutResult(
            status -> writer.write(chunk)); // Redelivery.

    Integer count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM order_event_inbox
            WHERE tenant_id=? AND event_id=?
            """,
            Integer.class, "tenant-A", "event-42-v2");

    assertEquals(1, count);
}
~~~

This is an **illustrative integration test snippet**, requiring JUnit 5, Spring JDBC, `TransactionTemplate`, `Chunk`, `List`, and real database schema/beans. Two `transactionTemplate.executeWithoutResult` calls create two independent committed transactions rather than masking bugs inside a single rolled-back test transaction. Also test that the same `eventId` with a different `payloadHash` **fails**.

### 19.3. Testing the Sequencer With Gaps

1. Insert inbox seq 3 ahead of seq 1 and 2.
2. Run projector: `last_sequence` must not jump from 0 to 3.
3. Insert seq 1, run projector: advances only to 1.
4. Insert seq 2, run projector: advances to 2, then 3 if draining permits.
5. Redeliver seq 2: status remains at seq 3 with zero duplicate side effects.
6. Insert a different event for `(tenant,order,seq=2)`: unique constraint must flag conflict.

### 19.4. Contention Test With Two Projectors

Run two connections/transactions processing `order-42` using a barrier/latch so they start nearly simultaneously:

- Never apply seq 2 twice.
- `last_sequence` increments by exactly 1 per event.
- Row locks/transactions enforce serialization on the production DBMS.
- If one transaction rolls back or crashes, the event stays in the inbox for continuation.
- No lock is held across external HTTP calls outside the transaction unnecessarily.

A mocked `ConcurrentHashMap` cannot prove cross-JVM uniqueness or locking.

### 19.5. Fault-Injection Matrix

| Scenario | What Must Be Proven |
| --- | --- |
| C-02 commits before C-01 | Inbox complete, business projection follows per-key order |
| Reply C-03 arrives before C-02 | Manager correlates accurately without mixing requests |
| Broker redelivers C-02 | No duplicate business events added |
| Worker crashes after inbox commit, before ACK | Redelivery/restart is no-op by `eventId` |
| Worker crashes before inbox commit | Next attempt cleanly writes uncommitted events |
| Event seq 5 arrives while 4 is missing | Seq 5 stays pending; predecessor never skipped |
| Missing event exceeds SLA | Alert/replay/review triggered; sequence never jumps |
| Same `eventId` with differing payload | Identity conflict flagged; no “last writer wins” |
| Same aggregate sequence with differing event IDs | Unique constraint detects conflict |
| Two projectors on same aggregate | Locks/versions protect state |
| Stale worker still alive after timeout | Claim/fencing/idempotency blocks double effects |
| Manager restarts from old checkpoint | Event IDs and sequences remain unchanged |
| Source snapshot mutates across restart | Fails version check rather than mixing inputs |
| External API times out after commit | UNKNOWN/reconciliation, retry with same operation key |
| Final CSV needs ordering despite skewed chunks | Final sort/merge produces exact order |
| Publish attempted with gaps/unknowns | Quality gate blocks publication |
| Hot aggregate with 10,000 events | Throughput/lag measurable without blocking other aggregates |
| DB connection pool saturated | Backpressure / bounded retries, never switches to skip |

### 19.6. Real Remote Testing

Local unit tests do not fully simulate broker redeliveries, transport serialization, or reply timeouts. Include at least one integration test suite with:

- Manager and workers in **separate processes/containers**.
- Broker/adapters matching production deployment.
- Business DB with real unique constraints and an actual `JobRepository`.
- Injected worker delays, post-commit worker kills, dropped/duplicated replies, or equivalent simulations.
- Verification of both **`StepExecution` statuses** and **business outputs**, not merely chunk log counts.

## 20. Runbook When Out-of-Order State Appears

1. **Identify the data:** pin `JobInstance`, `JobExecution`, `sourceVersion`/manifest, aggregate ID, and expected sequence.
2. **Inspect inputs:** which `eventId`s did the reader observe? Does the source guarantee contiguous sequences or predecessor metadata?
3. **Inspect dispatch:** chunk requests/IDs, broker partitions/queues, message correlations, and worker owners.
4. **Inspect completion/replies:** which chunks committed, which replies arrived, and what retries/redeliveries occurred? Never treat arrival order as commit order.
5. **Inspect inbox:** missing events, duplicates, sequence conflicts, payload mismatches, and `applied_at`.
6. **Inspect projection:** `last_sequence`, current state, expected next event, and transaction/lock failures.
7. **Inspect external side effects:** did any API/ledger/outbox operation execute while its ACK/response was lost?
8. **Scope the blast radius:** one aggregate, one chunk, one worker, or multiple partitions/DBs/brokers?
9. **Halt publication if needed:** never release data with violated mandatory ordering downstream.
10. **Recover from authoritative sources:** replay missing predecessors, resolve identity conflicts via approved workflows; never fabricate events.
11. **Restart cleanly:** preserve identifying parameters, checkpoints, and business keys; never open a new `JobInstance` with a timestamp to bypass errors.
12. **Reconcile before publishing:** expected `eventId`s, contiguous applied watermarks, business state/output, and UNKNOWN operations.
13. **Add tests:** reproduce the delay, lost reply, out-of-order execution, rollback, and concurrency bug.

### “Quick Fixes” to Avoid

- Adding a fixed `Thread.sleep` between chunks and calling it an ordering guarantee.
- Assuming a broker FIFO queue guarantees **worker commit order** with multiple consumers.
- Sorting replies by chunk ID and assuming external API side effects ran in reverse/correct order.
- Setting `last_sequence = MAX(received_sequence)` while gaps remain.
- Using event timestamps as unique sequences across multiple producers.
- Deduplicating solely by `chunkId` without deduplicating **per-item `eventId`**.
- Resending a timed-out payment under a brand-new operation ID.
- Skipping a late-arriving event merely because its sequence is lower than a wrongly written value.
- Deleting pending inbox events just to clear dashboard backlogs.

## 21. Solution Selection Checklist

| Question | Decision / Verification |
| --- | --- |
| Do items depend on each other's order? | If not, allow out-of-order execution and maximize throughput |
| Is only per-key order needed? | Shard/serialize by aggregate key or use a durable ordered projector |
| Is only a sorted output file needed? | Stage separately then external sort/merge before publish |
| Is global strict commit order needed? | Use a sequencer/serial path and accept the bottleneck |
| Does the source supply stable `eventId` and sequence? | If not, add them at source/manifest before scaling |
| Are sequences contiguous per key? | Verify before adopting `lastSeq+1` |
| Can the broker redeliver? | Design dedupe/replay and test your exact transport |
| Do workers cause non-DB side effects? | Outbox/durable intent/provider idempotency + reconciliation |
| Is there an immutable input snapshot? | Preserve `sourceVersion` and restart the right `JobInstance` |
| Is the inbox durable with unique constraints? | Test concurrency and payload conflicts |
| Can publication happen with gaps/unknowns? | Enforce quality gates per business contract |
| Are backlogs and lags observable? | Dashboards by shard/error reason, alerts, and runbooks |

## 22. Case Study Exercise

A Spring Batch job reads **30 million CDC events** sorted by `(orderId, sequence)`. The manager builds 500-item chunks and distributes them over RabbitMQ to **20 remote chunk workers**. Workers directly update `orders.status`. In production:

- Worker B receives a chunk with `order-77 seq 9` and finishes before worker A handling `seq 8`.
- `SHIPPED` from seq 9 gets overwritten by `PAID` from late seq 8.
- The manager loses worker B's reply, the broker redelivers the old chunk, and an email is sent twice.
- Engineering plans to fix it by setting `prefetch=1`, adding `synchronized` inside each JVM, and adding `ORDER BY` when querying the output table.
- A `FAILED` worker job is restarted with a fresh `run.id`, while the source snapshot continues mutating.

**Questions:**

1. Why does `ORDER BY` on the manager not guarantee worker commit order?
2. Are broker `prefetch=1` and per-JVM `synchronized` enough? What do they depend on?
3. Which identifiers are needed to separate chunk replies, event duplicates, and per-order sequences?
4. If seq 9 arrives before seq 8, how should both be stored/applied when both side effects matter?
5. Can out-of-order states already written be fixed by sorting the output table at job end?
6. How do you prevent sending the email twice after ACK/reply loss?
7. If an order permanently lacks seq 8, what happens to seq 9 and the publish gate?
8. On restart, how must `JobInstance`/`sourceVersion`/partition plans be preserved?
9. Which integration tests and metrics prove the solution holds when scaling to 40 workers?

**Answer guidance:** Read/dispatch order does not dictate completion/commit order. Broker prefetch and local synchronization are execution details, not distributed invariants; when business rules require per-order state transitions, the source must supply `eventId + orderId + contiguous sequence` or predecessor metadata. Workers stage events into a **durable inbox with unique constraints**, and a projector locks the aggregate row to apply the **next expected sequence** transactionally. Future events wait on predecessors; gaps require replay/review rather than blind skipping. Email/APIs use an outbox, stable operation IDs, and idempotent downstreams; end-of-job sorting fixes only **presentation order**, never undoing corrupted side effects. Restarts keep `JobInstance`/input snapshots and event identities intact, validating real data before publication. Test inverted chunk completion, duplicate replies, worker crashes, sequence gaps, concurrency, and reconciliation.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and concurrency concerns.
- [Spring Batch Reference — Remote Chunking](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-chunking.html): manager/worker request-reply model.
- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote chunking/partitioning models.
- [Spring Batch Reference — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk commits and transactions.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and post-failure replay.
- [Spring Batch Reference — JobRepository Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): metadata, `StepExecution`, and counters.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message channels, correlation, and transport adapters.
- [Apache Kafka Documentation — Consumer Concepts](https://kafka.apache.org/documentation/): in-partition ordering and consumer semantics.
- [RabbitMQ Documentation — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): prefetch and concurrent consumers.
- [RabbitMQ Documentation — Message Ordering](https://www.rabbitmq.com/docs/queues#message-ordering): ordering, redelivery, and exceptions.
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction visibility and concurrency.
- [PostgreSQL Documentation — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks, deadlocks, and transaction boundaries.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction scopes and external side effects.

> **Remember:** Remote chunking achieves throughput by allowing multiple chunks to process concurrently, so **dispatch order, commit order, and reply order can all diverge**. Define explicitly whether the business needs **per-key order, global order, or merely sorted output**. For order-dependent events, enforce **stable event identities, sequence/predecessor contracts, durable inboxes, ordered application, idempotency, and reconciliation**. Never treat broker FIFO, reader `ORDER BY`, or a completed `JobExecution` as proof that side effects occurred in order.
