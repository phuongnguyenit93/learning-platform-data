# Preserving Per-Entity Ordering When Publishing Events from an Outbox

Imagine an Order service emitting events in business sequence:

```text
Order(order-42):
  E1 = OrderCreated           (sequence = 1)
  E2 = PaymentAuthorized      (sequence = 2)
  E3 = OrderPacked            (sequence = 3)
  E4 = OrderShipped           (sequence = 4)
```

Billing and Shipping services must observe the same order in sequence E1 → E2 → E3 → E4, whereas distinct orders may advance concurrently. A standard design stores business state and a **transactional outbox** in the same database transaction, then runs a relay publishing outbox events to RabbitMQ.

Yet if two relay instances scan the outbox via `ORDER BY created_at LIMIT 100 FOR UPDATE SKIP LOCKED`, relay A can hold E1 while relay B grabs E2 and successfully publishes E2 ahead of E1. Both events persisted properly in DB and both received publisher confirm ACKs, **yet subscribers see the events out of order**.

This lesson belongs to the **Business Consistency** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The module builds asynchronous RabbitMQ systems with exchanges, queues, bindings, and routing in Java/Spring AMQP, practicing publisher confirms, consumer ACKs, retries, dead-lettering, quorum queues, load throttling, security, and cluster operations. Here the goal is **preserving order per entity/aggregate across DB write → outbox persistence → relay → RabbitMQ → consumer commit**, without mistaking that for imposing a total global order across all messages.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Properly define **per-entity event ordering** and distinguish transaction commit order, outbox row order, publish order, enqueue order, delivery order, and business commit order.
2. Generate monotonic `eventSequence` numbers **with zero gaps across emitted events**, inside transactions protecting the aggregate.
3. Persist business mutations and outbox events **atomically in one DB transaction**, explaining why `created_at`, UUIDs, or global IDs cannot determine commit order.
4. Show why `ORDER BY` paired with `FOR UPDATE SKIP LOCKED` is **insufficient** when relays contend over one aggregate's events.
5. Design **per-aggregate cursors/leases/fencing** or fixed partition ownership so only one relay coordinates events for a given key at any moment.
6. Advance cursors only after **publisher confirm ACK and returned/unroutable checks**, handling lost ACKs, NACKs, timeouts, reconnects, and duplicates.
7. Route by **`aggregateId` keys** to dedicated queue partitions so competing consumers don't scramble execution order.
8. Enforce **consumer idempotency + expected-sequence gates** to block side effects when E3 arrives before E2 commits.
9. Write PostgreSQL, RabbitMQ Java Client, and Spring AMQP examples alongside runbooks, labs, and end-to-end consistency metrics.

## 2. The Right Contract: Order per Aggregate, Not System-Wide

Consider two independent orders:

```text
Order A: A1 -> A2 -> A3
Order B: B1 -> B2 -> B3
```

We require:

\[
\operatorname{apply}(A_1)<\operatorname{apply}(A_2)<\operatorname{apply}(A_3)
\]

and similarly for B; there is **no requirement** for A1 before B1 or A3 before B2. `apply` means **committing valid business side effects at the subscriber**, not merely logging "received."

### Distinct ordering layers

| Layer | What does "in order" mean? | How it breaks |
| --- | --- | --- |
| **Business mutation** | Mutations on one aggregate are serialized | Two transactions read old version and overwrite each other |
| **Event sequence** | E1, E2, E3 receive sequences 1, 2, 3 | Global sequence/DB timestamps or transactions skipping sequence values |
| **Outbox persistence** | Business state and event commit together | Writing business DB first then publishing, or inserting outbox in another TX |
| **Relay selection** | E1 is picked and validly published before E2 | Multiple pollers using `SKIP LOCKED` skip locked E1 |
| **RabbitMQ routing** | Same key's E1, E2 land in the same ordering lane | Bad key hash, changing partition counts, routing version mismatch |
| **Queue delivery** | Broker dispatches messages in expected order | Multiple channels/publishers, priorities, retries, requeues |
| **Consumer execution** | E2 never commits before E1 | Competing consumers, async threads, delayed retries |
| **Subscriber DB** | `lastAppliedSequence` advances strictly from k to k+1 | Missing version checks or premature ACKs |

**Conclusion:** a transactional outbox is an **atomic write foundation**, not an end-to-end ordering guarantee. Ordering demands a **chain of invariants enforced from producer to subscriber**.

### How should "entity" be scoped?

- An order: `(tenantId, "Order", orderId)`.
- An account: `(tenantId, "Account", accountId)`.
- A saga: `(tenantId, "Saga", sagaId)`.
- A device: `(tenantId, "Device", deviceId)`.

Never use `eventId` as the ordering key: each event normally gets a fresh ID, scattering events randomly across lanes. In multi-tenant apps, `order-42` under two tenants represents two **distinct** entities; never group purely by `orderId` or leak tenant IDs into routing keys/logs carelessly.

## 3. Why Doesn't an Outbox Guarantee Ordering on Its Own?

A transactional outbox solves a **dual-write** problem:

```text
Unsafe:
  UPDATE orders SET status='PAID' ...;
  COMMIT DB;
  basic.publish(OrderPaid);
  // Process crashes between COMMIT and publish: DB updated,
  // yet zero event exists at the broker.

With outbox:
  BEGIN;
  UPDATE orders SET status='PAID' ...;
  INSERT INTO outbox_events (..., event_type='OrderPaid', ...);
  COMMIT;
  // Relay can resend after crash recovery.
```

A separate relay reads outbox rows to publish them. When scaling to multiple relay instances, `ORDER BY` sorts only the **rows returned by a single query**, offering no promise across workers for the **aggregate as a whole**.

### Counterexample with two pollers

```mermaid
sequenceDiagram
    participant DB as Outbox DB
    participant A as Relay A
    participant B as Relay B
    participant Q as RabbitMQ queue
    DB-->>A: Claim E1(order-42,seq=1)
    Note over A: Slow network / awaiting confirm
    DB-->>B: SKIP LOCKED skips E1, claims E2(seq=2)
    B->>Q: Publish E2
    Q-->>B: Confirm ACK E2
    A->>Q: Publish E1
    Q-->>A: Confirm ACK E1
    Note over Q: Observed enqueue order: E2, E1
```

**Both statements are true, yet broken:** E1 has an earlier `created_at` than E2, and both relays ordered by `created_at`. `SKIP LOCKED` exists specifically to skip locked rows, offering zero per-aggregate ordering contract.

### Common broken ordering shortcuts

| Approach | Why is it insufficient? |
| --- | --- |
| `ORDER BY created_at` | Wall clocks/timestamps aren't commit order; concurrent transactions can share identical timestamps |
| `ORDER BY outbox_id` using UUID | Random UUIDs carry zero business order |
| `ORDER BY BIGSERIAL id` global | Sequences can allocate before commit while transactions commit in reverse order |
| `ORDER BY aggregateVersion` across multiple pollers | Another poller can still publish a later version ahead of an earlier locked one |
| One direct exchange with one routing key | Routing lands in the same queue, yet **inbound publish order was already inverted** |
| Single consumer with `prefetch=1` | Processes **existing queue order** serially without fixing E2 arriving before E1 |
| Publisher confirms on every channel | Confirms individual publish attempts without coordinating cross-channel order |

## 4. Defining Per-Entity Event Sequences

Each event needs at least:

```json
{
  "eventId": "a01c3f23-11d7-4502-b117-516b03ad11ea",
  "aggregateType": "Order",
  "aggregateId": "order-42",
  "tenantId": "tenant-a",
  "eventSequence": 3,
  "aggregateVersion": 7,
  "eventType": "OrderPacked",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:30:00Z"
}
```

**Distinguish `eventSequence` from `aggregateVersion`:** not every business update emits a public event. If aggregate version 5 modifies an internal field **without emitting an event**, `eventSequence` must still remain contiguous across **emitted outbox events**. Using sparse `aggregateVersion` values 5, 7, 10 as `eventSequence` tricks consumers requiring `k+1` into thinking events were lost.

Two valid options:

1. Every mutation emits **strictly one event** and increments `aggregateVersion` once alongside it → `aggregateVersion` may double as the sequence once enforced.
2. Not every mutation emits, or one mutation emits multiple events → allocate a **dedicated `eventSequence`** atomically inside the aggregate transaction.

**Never rely on JVM clocks, `System.currentTimeMillis`, insert timestamps, or distributed UUIDs for business sequence numbers.** Allocate atomically at the **source of truth**.

### Properties of a sound sequence

- **Contiguously monotonic** per `(tenant,aggregateType,aggregateId)`: 1, 2, 3... for emitted events.
- Never reuse sequence numbers for different business events.
- Use a wide integer (`BIGINT`) backed by DB unique constraints.
- If an entity can be deleted and recreated under the same ID, add a **generation/epoch** or distinct ID namespace to separate old vs. new streams.
- When events evolve schemas, maintain `schemaVersion` independently—never overload it as `eventSequence`.

## 5. Transactional Outbox and Per-Aggregate Cursor: PostgreSQL Schema

Illustrative PostgreSQL design. SQL can be adapted for other engines while keeping the **transaction and ordering contract** intact.

```sql
CREATE TABLE orders (
    tenant_id        TEXT NOT NULL,
    order_id         TEXT NOT NULL,
    state            TEXT NOT NULL,
    version          BIGINT NOT NULL DEFAULT 0,
    event_sequence   BIGINT NOT NULL DEFAULT 0,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE outbox_events (
    event_id         UUID PRIMARY KEY,
    tenant_id        TEXT NOT NULL,
    aggregate_type   TEXT NOT NULL,
    aggregate_id     TEXT NOT NULL,
    event_sequence   BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type       TEXT NOT NULL,
    schema_version   INTEGER NOT NULL,
    payload          JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    publish_status   TEXT NOT NULL DEFAULT 'PENDING',
    published_at     TIMESTAMPTZ,
    CONSTRAINT uq_outbox_aggregate_seq
        UNIQUE (tenant_id, aggregate_type, aggregate_id, event_sequence),
    CONSTRAINT ck_outbox_sequence_positive CHECK (event_sequence > 0)
);

CREATE INDEX ix_outbox_pending
    ON outbox_events (publish_status, tenant_id, aggregate_type,
                      aggregate_id, event_sequence);

CREATE TABLE outbox_dispatch_cursor (
    tenant_id             TEXT NOT NULL,
    aggregate_type        TEXT NOT NULL,
    aggregate_id          TEXT NOT NULL,
    last_confirmed_seq    BIGINT NOT NULL DEFAULT 0,
    lease_owner           TEXT,
    lease_epoch           BIGINT NOT NULL DEFAULT 0,
    lease_until           TIMESTAMPTZ,
    routing_version       INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, aggregate_type, aggregate_id)
);
```

**Critical distinction:** `last_confirmed_seq` tracks the sequence **confirmed as published by the relay**, **not** the sequence committed by subscribers. Avoid naming this cursor `lastAppliedVersion`, which confuses broker confirmations with downstream business commits.

Every aggregate must have a cursor initialized at `last_confirmed_seq=0` (or an audited initial checkpoint during migrations). If no cursor exists and a poller scans `outbox_events` directly, ordering protection is bypassed.

### One transaction generating properly sequenced events

```sql
BEGIN;

-- Lock only the aggregate row, never the entire orders table.
SELECT version, event_sequence, state
FROM orders
WHERE tenant_id = 'tenant-a' AND order_id = 'order-42'
FOR UPDATE;

-- App validates state transition and computes newSequence.
UPDATE orders
SET state = 'PAID',
    version = version + 1,
    event_sequence = event_sequence + 1,
    updated_at = now()
WHERE tenant_id = 'tenant-a' AND order_id = 'order-42'
RETURNING version, event_sequence;

-- Here assume UPDATE returned version=7, event_sequence=3.
INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_type, aggregate_id,
    event_sequence, aggregate_version, event_type,
    schema_version, payload
)
VALUES (
    'a01c3f23-11d7-4502-b117-516b03ad11ea',
    'tenant-a', 'Order', 'order-42',
    3, 7, 'PaymentAuthorized', 1,
    '{"eventId":"a01c3f23-11d7-4502-b117-516b03ad11ea",
      "aggregateId":"order-42","eventSequence":3,
      "eventType":"PaymentAuthorized"}'::jsonb
);

INSERT INTO outbox_dispatch_cursor (
    tenant_id, aggregate_type, aggregate_id, last_confirmed_seq)
VALUES ('tenant-a', 'Order', 'order-42', 0)
ON CONFLICT (tenant_id, aggregate_type, aggregate_id) DO NOTHING;

COMMIT;
```

**Never run fixed literal sequence examples verbatim on real DBs.** Applications read `event_sequence` returned from the update and bind via prepared statements within the **same transaction**. Literals 3 and 7 above only show example values. Add business validation, authorization, optimistic locking or `SELECT FOR UPDATE`, and never build SQL via string interpolation from payloads.

If one transaction emits **two events** for the same aggregate, allocate **two consecutive sequences** and insert both ordered rows within that same transaction. On rollback, **both state updates and outbox rows roll back**—no "events without business commits."

### Relationship between locking and commit order

Locking `orders(tenant-a, order-42)` via `FOR UPDATE` prevents a second transaction from altering that row before the first commits or rolls back. Sequence allocation for the **same aggregate** is thus serialized per transaction, while distinct aggregates proceed concurrently.

When substituting optimistic locking for `FOR UPDATE`, use `UPDATE ... WHERE version = expectedVersion RETURNING ...` and retry the entire transaction if 0 rows update; never emit events for a failed optimistic update.

## 6. The Most Common Bug with Multiple Outbox Relay Workers

An intuitive-looking query:

```sql
-- ANTI-PATTERN when strict per-aggregate publish order is needed.
BEGIN;
SELECT event_id, aggregate_id, event_sequence
FROM outbox_events
WHERE publish_status = 'PENDING'
ORDER BY created_at
LIMIT 100
FOR UPDATE SKIP LOCKED;
-- Publish each selected row, then update status.
COMMIT;
```

The flaw: **row selection order does not serialize the aggregate.** Two workers run like this:

```text
T0  E1(Order A,seq=1), E2(Order A,seq=2) sit in outbox.
T1  Worker W1: locks E1, publish still in progress.
T2  Worker W2: SELECT ... SKIP LOCKED -> skips E1.
T3  Worker W2: claims E2 and receives confirm ACK.
T4  Worker W1: publishes E1 afterward.
T5  RabbitMQ can enqueue E2 ahead of E1.
```

**Even a FIFO queue cannot cure inverted input order.** Using separate channels/connections lets RabbitMQ interleave publish streams; per-channel publisher confirms never enforce a total order across channels.

### Incomplete workarounds

- **Adding `ORDER BY aggregate_id, event_sequence` alone:** W2 still skips locked E1.
- **Adding `UNIQUE(aggregate_id,event_sequence)` alone:** prevents duplicate sequence allocation, not out-of-order relay sends.
- **Per-instance distributed locks alone:** still requires handling lease expiry and stale publishers.
- **Routing by `hash(orderId)` to one queue alone:** E2 may already have published ahead of E1.
- **Enabling Single Active Consumer alone:** serializes existing queue order without fixing queue inversion.
- **Batch-waiting publisher confirms alone:** does not substitute for a per-aggregate cursor.

To keep emit order intact, **block E2 from overtaking E1 at the relay**; to keep business effect order intact, add a **sequence gate at the subscriber**.

## 7. Per-Aggregate Dispatch Cursor Mechanism

Suppose `outbox_dispatch_cursor` records:

```text
(tenant-a,Order,order-42)
    last_confirmed_seq = 2
    lease_owner        = null
    lease_epoch        = 11
    lease_until        = null

outbox_events:
    E1 seq=1 -> CONFIRMED
    E2 seq=2 -> CONFIRMED
    E3 seq=3 -> PENDING
    E4 seq=4 -> PENDING
```

The relay may select **only E3**, because `E3.sequence == cursor.last_confirmed_seq + 1`. E4 is **ineligible** despite having committed in the outbox. Only after E3 gets confirmed and verified as routed does the relay advance the cursor from 2 to 3, unlocking E4.

### State diagram

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CLAIMED: Claim cursor/lease/epoch
    CLAIMED --> PUBLISHING: Publish next eventSequence
    PUBLISHING --> CONFIRMED: Broker confirm ACK, not returned
    PUBLISHING --> RETRY: NACK/RETURNED/UNKNOWN/connection lost
    RETRY --> CLAIMED: Reclaim after lease/retry budget
    CONFIRMED --> ADVANCED: DB transaction CAS cursor + mark event
    ADVANCED --> PENDING: Unlocks next sequence
    RETRY --> QUARANTINE: Permanent config/data error
    QUARANTINE --> CLAIMED: Manual resolution/replay
```

This is an **application state machine**, not built-in RabbitMQ states. `CONFIRMED` denotes **publish confirmation**: broker acceptance per queue semantics, **not subscriber business commit**.

### Leasing the cursor, not individual event rows

In PostgreSQL, claim **one cursor per aggregate** rather than running `SKIP LOCKED` directly across event rows:

```sql
-- Illustrative: each claim acquires a batch of CURSORS for distinct aggregates.
-- Uses database clock to prevent skew across workers.
BEGIN;

WITH ready_cursor AS (
    SELECT c.tenant_id, c.aggregate_type, c.aggregate_id
    FROM outbox_dispatch_cursor AS c
    WHERE (c.lease_until IS NULL
           OR c.lease_until <= clock_timestamp())
      AND EXISTS (
          SELECT 1
          FROM outbox_events AS e
          WHERE e.tenant_id = c.tenant_id
            AND e.aggregate_type = c.aggregate_type
            AND e.aggregate_id = c.aggregate_id
            AND e.event_sequence = c.last_confirmed_seq + 1
            AND e.publish_status = 'PENDING'
      )
    ORDER BY c.tenant_id, c.aggregate_type, c.aggregate_id
    LIMIT 10
    FOR UPDATE OF c SKIP LOCKED
)
UPDATE outbox_dispatch_cursor AS c
SET lease_owner = :worker_id,
    lease_epoch = c.lease_epoch + 1,
    lease_until = clock_timestamp() + interval '30 seconds'
FROM ready_cursor AS r
WHERE c.tenant_id = r.tenant_id
  AND c.aggregate_type = r.aggregate_type
  AND c.aggregate_id = r.aggregate_id
RETURNING
    c.tenant_id, c.aggregate_type, c.aggregate_id,
    c.lease_epoch, c.lease_owner, c.lease_until,
    c.routing_version, c.last_confirmed_seq + 1 AS next_event_seq;

COMMIT;
```

`:worker_id` is a driver-bound parameter, not a literal `psql` constant. Production needs retry backoff scheduling, per-tenant fairness, per-worker claim caps, and matching indexes; this SQL demonstrates the **claim invariant**, not benchmarked production DDL.

**Key insight:** cursors sharing an aggregate serialize through **one row lock**; `SKIP LOCKED` skips **aggregates currently owned by another worker**, **never jumping ahead to the next event of the same aggregate**. While W1 processes Order A, W2 freely handles Orders B, C, etc. concurrently.

### What must the relay do after claiming?

1. Fetch the `outbox_events` row matching `event_sequence = next_event_seq` for that aggregate key.
2. Validate `eventId`, payload, and schema; never mint a new ID on retries.
3. Publish to the resolved exchange/routing key as a **persistent message** with `mandatory=true` and publisher confirms/returns.
4. If confirmed ACK and **not returned**, persist completion using a **fenced** transaction.
5. On NACK/RETURNED/UNKNOWN, **do not advance cursor**; keep retry state / release lease / await expiry per policy.
6. When retrying an `UNKNOWN` event, preserve the **same event ID and sequence**, accepting that the broker may already hold the prior attempt.

### Advance cursor and event status in the same DB transaction

```sql
BEGIN;

-- Only the current unexpired lease/epoch owner may advance.
UPDATE outbox_dispatch_cursor
SET last_confirmed_seq = :confirmed_seq,
    lease_owner = NULL,
    lease_until = NULL
WHERE tenant_id = :tenant_id
  AND aggregate_type = :aggregate_type
  AND aggregate_id = :aggregate_id
  AND lease_owner = :worker_id
  AND lease_epoch = :lease_epoch
  AND lease_until > clock_timestamp()
  AND last_confirmed_seq = :confirmed_seq - 1
RETURNING last_confirmed_seq;

-- If the UPDATE returns ZERO rows: ROLLBACK and report stale/lease conflict.
-- If exactly 1 row returns, run in the same transaction:
UPDATE outbox_events
SET publish_status = 'CONFIRMED',
    published_at = clock_timestamp()
WHERE tenant_id = :tenant_id
  AND aggregate_type = :aggregate_type
  AND aggregate_id = :aggregate_id
  AND event_sequence = :confirmed_seq
  AND publish_status = 'PENDING';

-- If the second UPDATE does not touch 1 row: ROLLBACK,
-- leaving the cursor unchanged for reconciliation rather than claiming success.
COMMIT;
```

**Never split those two UPDATEs across two transactions**: advancing the cursor while failing to mark the event causes the relay to skip an unrecorded event. Check row counts, commit/roll back atomically, and handle connection errors. PostgreSQL CTEs or stored procedures can also enforce this invariant atomically.

### Why is `lease_epoch` needed?

While W1 holds lease epoch 11, a 30+ second GC pause can occur. W2 takes over epoch 12. If W1 wakes up and updates the cursor checking only `lease_owner` (or nothing), it could advance the cursor illegally. **Fencing token `lease_epoch`** prevents stale workers from **mutating DB state**.

Yet note one unavoidable limit: **RabbitMQ does not verify database lease epochs**. An un-terminated stale W1 can still send `basic.publish`, letting an old E3 arrive after W2 already sent E4. Therefore:

- Close the old owner's channel immediately when ownership loss is detected, if possible.
- Permit publishing only while the lease stays valid, renewing if operations run long.
- Prevent uncompleted in-flight publishes across ownership handovers, or explicitly handle the duplicate window.
- Attach `eventId`, `eventSequence`, and `producerEpoch` for diagnostics; **never trust payload-supplied epochs as broker-level fencing**.
- **Consumer sequence gates and idempotency** form the final defense for business commits.

### Never hold a DB transaction open while calling RabbitMQ

Avoid:

```text
BEGIN; SELECT order FOR UPDATE;
RabbitMQ basic.publish(...);
waitForConfirms(30s);
COMMIT;
```

Holding DB locks across network/confirm waits stalls business writers, raises deadlocks, exhausts connection pools, and adds latency. Prefer: **brief TX to claim lease → publish outside TX → brief TX to CAS/advance**. The inter-transaction window is handled through leases, epochs, retries, and idempotency rather than pretending distributed 2PC exists.

## 8. Can Partition Ownership Replace Per-Key Leases?

With millions of aggregates, maintaining and cleaning per-aggregate cursor/lease rows can carry substantial indexing cost. An alternative is **fixed partition ownership**:

```text
partition = stableHash(tenantId + aggregateType + aggregateId) mod N

Partition 0 -> Dispatcher lane 0 (strictly one active owner)
Partition 1 -> Dispatcher lane 1
...
Partition N-1 -> Dispatcher lane N-1
```

Each lane maintains a work queue with **at most one active publisher per lane**; aggregates on distinct lanes publish concurrently. Within a lane, serialize E1 before E2 for each aggregate while interleaving distinct aggregates freely.

| Approach | Strengths | Tradeoffs |
| --- | --- | --- |
| **Per-aggregate cursor + lease** | Parallel across keys, straightforward expected sequence | Many cursors/leases; trickier recovery/fairness |
| **Fixed partition ownership** | Fewer owners, maps cleanly to partitioned queues | One hot key can block an entire lane; rebalancing needs fencing |
| **Single global relay instance** | Easy to reason about serial publishing | Throughput bottleneck; logical SPOF without standby |
| **CDC/outbox stream keyed by aggregate** | Leverages commit log & partition order | Requires verifying connector/bridge semantics to RabbitMQ |

**Warning:** when routing via `hash(key) mod N`, scaling `N=8` to `N=16` shifts keys across lanes. During a rolling deployment, old and new dispatchers can concurrently route the same aggregate to two lanes/queues. You need **routing versions, draining/checkpointing, and fencing**—never just tweak config and do a rolling restart.

### Does CDC automatically preserve RabbitMQ ordering?

CDC tails the transaction log in commit order and keys events by aggregate ID into a partitioned stream. Yet if **two bridge workers** afterward publish from that stream to RabbitMQ over separate channels, RabbitMQ ordering breaks again. Per-key invariants must hold across every bridge.

Never confuse **Kafka partition ordering** (common in Debezium Outbox Event Router setups) with **RabbitMQ queue ordering**; they are different brokers with different routing rules. In RabbitMQ-only stacks, relay designs like Section 7 are still needed.

## 9. RabbitMQ Topology: Routing the Same Aggregate to the Same Ordering Lane

Preserving outbox publish order isn't enough if one aggregate's events fan across **multiple queues with competing consumers**. To maintain subscriber order, split into a finite set of partitioned queues routed by stable key hash:

```mermaid
flowchart LR
    DB[("Order DB + outbox")] --> RELAY["Per-aggregate sequenced relay"]
    RELAY --> H["StableHash(tenant,Order,orderId) mod 8"]
    H --> E["orders.by-key / direct exchange"]
    E -->|"orders.p00"| Q0[("orders.partition.00")]
    E -->|"orders.p01"| Q1[("orders.partition.01")]
    E -->|"orders.p02"| Q2[("orders.partition.02")]
    E -->|"..."| QX[("orders.partition.03..07")]
    Q0 --> C0["Active consumer 00"]
    Q1 --> C1["Active consumer 01"]
    Q2 --> C2["Active consumer 02"]
    QX --> CX["Other partition consumers"]
    C0 --> S[("Subscriber DB / version gate")]
    C1 --> S
    C2 --> S
    CX --> S
```

Every event for `(tenant-a, Order, order-42)` sharing the same **routing version**, hash function, and partition count lands in the **exact same queue**. Use a direct exchange with routing key `orders.pNN` bound to one queue. **Never confuse exchange type with ordering guarantees**: direct exchanges do not automatically serialize concurrent publisher instances.

### Queue and consumer requirements

| Factor | Recommendation | Rationale |
| --- | --- | --- |
| **Routing key** | `StableHash` over normalized aggregate key | Prevents versions of one aggregate scattering across queues |
| **Partition count** | Fixed/versioned within an epoch | Changing `N` moves keys to different queues |
| **Queue type** | Durable; quorum where needed for replication | Reliability, not exactly-once magic |
| **Consumer concurrency** | One business processing lane per partition | Two consumers on one queue can commit out of order |
| **Single Active Consumer** | `x-single-active-consumer=true` when standby failover is needed | Broker dispatches new deliveries to only one active consumer per queue |
| **Prefetch** | `basic.qos(1)` or container prefetch 1 for clearer ordering | Reduces concurrent in-flight deliveries per queue |
| **Async handling** | Never fire-and-forget within a partition | A single consumer's callbacks can still race concurrent side effects |
| **Message priority / requeue** | Never use to encode event sequence | Reorders effective queue order |
| **Subscriber DB** | Unique event ID + expected `eventSequence` | Last line of defense against out-of-order commits or duplicates |

### Java Client 8-partition topology example

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;

import java.util.Locale;
import java.util.Map;

public final class OrderedEventsTopology {
    public static void declare(Channel channel, int partitions)
            throws java.io.IOException {
        channel.exchangeDeclare(
                "orders.by-key", BuiltinExchangeType.DIRECT, true);

        for (int i = 0; i < partitions; i++) {
            String queue = String.format(
                    Locale.ROOT, "orders.partition.%02d", i);
            String key = String.format(
                    Locale.ROOT, "orders.p%02d", i);

            channel.queueDeclare(
                    queue, true, false, false,
                    Map.of("x-queue-type", "quorum",
                           "x-single-active-consumer", true));
            channel.queueBind(queue, "orders.by-key", key);
        }
    }
}
```

Java 11+ snippet using `Map.of`. Provision topology on your lab vhost/via admin prior to live traffic; redeclaring existing queues with altered `x-queue-type` or arguments raises `PRECONDITION_FAILED`. A single-node cluster cannot verify replicated quorum survival under node failures.

### Cross-language stable routing function

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Locale;

public final class AggregateRouter {
    private final int partitionCount;

    public AggregateRouter(int partitionCount) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("invalid partitionCount");
        }
        this.partitionCount = partitionCount;
    }

    public String routingKey(
            String tenantId, String aggregateType, String aggregateId) {
        try {
            // Length-prefix components to avoid ambiguous concatenation
            // collisions such as (ab,c) vs (a,bc).
            String canonical = encode(tenantId) +
                    encode(aggregateType) + encode(aggregateId);
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(canonical.getBytes(StandardCharsets.UTF_8));
            int hash = ByteBuffer.wrap(digest).getInt();
            int partition = Math.floorMod(hash, partitionCount);
            return String.format(
                    Locale.ROOT, "orders.p%02d", partition);
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private String encode(String value) {
        if (value == null || value.isEmpty()) {
            throw new IllegalArgumentException("key component missing");
        }
        // Java String.length() counts UTF-16 code units.
        // Cross-language contracts must document this encoding explicitly
        // or switch to UTF-8 byte lengths with shared test vectors.
        return value.length() + ":" + value;
    }
}
```

**Compatibility note:** this encodes length using Java `String.length()` (UTF-16 code units), so Go/Python services need matching test vectors or should standardize the contract on UTF-8 byte lengths. Every publisher and outbox relay must share the **exact same hash, canonicalization, and `routingVersion`**. Never call native `hashCode()` in another language assuming parity with Java.

## 10. Java Client: Publishing an Outbox Event and Waiting Properly for Confirm

The Java snippet below performs **one publish attempt** on a dedicated channel with **zero concurrent outstanding messages on that channel**. It distinguishes `CONFIRMED_AND_ROUTED`, `RETURNED`, `NACKED`, and `UNKNOWN` before deciding whether to advance the cursor.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ReturnListener;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class OrderedOutboxPublisher {

    public record Event(
            String eventId, String tenantId,
            String aggregateType, String aggregateId,
            long eventSequence, String routingKey, String jsonBody) {}

    public enum Result { CONFIRMED_AND_ROUTED, RETURNED, NACKED }

    public static Result sendOne(Channel channel, Event event)
            throws java.io.IOException,
                   InterruptedException, TimeoutException {

        // Contract: only ONE in-flight publish on this channel.
        // confirmSelect must run prior to basicPublish.
        channel.confirmSelect();

        AtomicBoolean returned = new AtomicBoolean(false);
        ReturnListener returnListener = (replyCode, replyText,
                exchange, routingKey, props, body) -> {
            returned.set(true);
        };
        channel.addReturnListener(returnListener);

        try {
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(event.eventId())
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2) // Persistent.
                            .headers(Map.of(
                                    "aggregateId", event.aggregateId(),
                                    "eventSequence", event.eventSequence()))
                            .build();

            channel.basicPublish(
                    "orders.by-key",
                    event.routingKey(),
                    true, // mandatory: notify if no queue matches
                    props,
                    event.jsonBody().getBytes(StandardCharsets.UTF_8));

            boolean ack = channel.waitForConfirms(10_000L);
            if (!ack) {
                return Result.NACKED;
            }
            // With mandatory unroutable messages, basic.return precedes confirm.
            if (returned.get()) {
                return Result.RETURNED;
            }
            return Result.CONFIRMED_AND_ROUTED;

        } finally {
            channel.removeReturnListener(returnListener);
        }
    }
}
```

Uses Java 17+ `record`. `Event` is an illustrative DTO; production validates tenant, `eventId`, schema, and routing key. With one message in flight per channel, the return listener needs no complex correlation; with **multiple concurrent messages on one channel**, correlate returns/confirms cleanly by message/channel sequence rather than sharing one `AtomicBoolean`.

### Boundary of `CONFIRMED_AND_ROUTED`

With `mandatory=true` and an exchange matching zero queues, RabbitMQ emits `basic.return` **before** publisher confirm ACK. Therefore ACK **alone** isn't enough—check returns too. For persistent messages sent to durable/quorum queues, confirm ACK proves broker acceptance under that queue's contract. It **does not prove routing reached the intended business queue** if bindings point elsewhere—verify with topology checks and synthetic tests.

**If `waitForConfirms` times out or the channel/connection fails**, the call throws. Treat the attempt as **`UNKNOWN`**—the broker may have persisted the message while the confirm was lost. Never mark `CONFIRMED` or advance the cursor merely because `basicPublish` ran. Upon recovery, retry with the **exact same event ID and sequence** while consumers dedupe.

### Relay combining Java Client and cursor

```text
loop:
  claim one aggregate cursor with (owner, epoch, expectedSeq)
  read outbox event expectedSeq
  validate owner/epoch/lease and route version

  try:
    result = sendOne(dedicatedChannel, event)
    if result == CONFIRMED_AND_ROUTED:
      DB transaction:
        CAS cursor(lastConfirmed=expectedSeq-1,
                   owner, epoch, unexpired lease)
        mark event CONFIRMED
      COMMIT
    else:
      schedule retry or alert; DO NOT advance

  catch timeout/IO/connection failure:
    record UNKNOWN attempt if possible
    release/recover lease per policy; DO NOT advance

  always:
    bound retry frequency, respect downstream/broker alarms
```

Never let a stale relay call `basicPublish` after lease expiry; if an event already hit the network beforehand, consumer idempotency and version gates protect business state.

## 11. Spring Boot: Writing Business State and Outbox in One Transaction

Example using `JdbcTemplate`, Spring transaction management, and Jackson. To isolate core mechanics, the sample updates an **existing order**, allocates `eventSequence` under row lock, and inserts the outbox row before commit.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Map;
import java.util.UUID;

@Service
public class OrderEventWriter {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public OrderEventWriter(JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public UUID authorizePayment(String tenantId, String orderId) {
        Long previousSeq = jdbc.queryForObject(
                "SELECT event_sequence FROM orders " +
                "WHERE tenant_id=? AND order_id=? FOR UPDATE",
                Long.class, tenantId, orderId);
        if (previousSeq == null) {
            throw new IllegalStateException("Order not found");
        }

        // In production check state, permissions, invariants,
        // and only increment sequence for events actually emitted.
        long nextSeq = previousSeq + 1;
        int updated = jdbc.update(
                "UPDATE orders SET state='PAID', version=version+1," +
                "event_sequence=?, updated_at=now() " +
                "WHERE tenant_id=? AND order_id=?",
                nextSeq, tenantId, orderId);
        if (updated != 1) {
            throw new IllegalStateException("Order update failed");
        }

        Long newVersion = jdbc.queryForObject(
                "SELECT version FROM orders " +
                "WHERE tenant_id=? AND order_id=?",
                Long.class, tenantId, orderId);

        UUID eventId = UUID.randomUUID();
        String payload;
        try {
            payload = json.writeValueAsString(Map.of(
                    "eventId", eventId.toString(),
                    "tenantId", tenantId,
                    "aggregateType", "Order",
                    "aggregateId", orderId,
                    "eventSequence", nextSeq,
                    "eventType", "PaymentAuthorized"));
        } catch (JsonProcessingException e) {
            // Runtime exception triggers Spring's default rollback.
            throw new IllegalStateException("Cannot encode event", e);
        }

        jdbc.update(
                "INSERT INTO outbox_events " +
                "(event_id,tenant_id,aggregate_type,aggregate_id," +
                "event_sequence,aggregate_version,event_type," +
                "schema_version,payload) " +
                "VALUES (?,?, 'Order', ?,?,?, 'PaymentAuthorized'," +
                "1, ?::jsonb)",
                eventId, tenantId, orderId, nextSeq, newVersion, payload);

        jdbc.update(
                "INSERT INTO outbox_dispatch_cursor " +
                "(tenant_id,aggregate_type,aggregate_id,last_confirmed_seq) " +
                "VALUES (?, 'Order', ?, 0) " +
                "ON CONFLICT (tenant_id,aggregate_type,aggregate_id) DO NOTHING",
                tenantId, orderId);

        return eventId;
    }
}
```

**Atomicity:** all `JdbcTemplate` operations must share the **same datasource and transaction manager**. `@Transactional` offers no protection if calls hit a separate DB outside the transaction or bypass the AOP proxy via `this.method()`. Write tests proving that an outbox insert failure rolls back the order update too.

**Never invoke `RabbitTemplate.convertAndSend` directly inside a business transaction pretending DB and broker commit atomically.** The outbox relay runs **after commit**, managing publishes/retries separately. Publishing during the transaction followed by a DB rollback exposes subscribers to events whose business state **never committed**.

## 12. Spring AMQP: Publisher Confirms/Returns for the Relay

Sample config:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Once the **relay has claimed a cursor**, publish one event with `CorrelationData`:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

@Component
public final class SpringOutboxSender {
    private final RabbitTemplate rabbitTemplate;

    public SpringOutboxSender(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public boolean sendOne(
            String eventId, String routingKey, String payload)
            throws Exception {
        CorrelationData correlation = new CorrelationData(eventId);

        rabbitTemplate.convertAndSend(
                "orders.by-key",
                routingKey,
                payload.getBytes(StandardCharsets.UTF_8),
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType(
                            "application/json");
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        // Returned message can arrive ahead of positive publisher confirm.
        return confirm.isAck() && correlation.getReturned() == null;
    }
}
```

This handles **one publish attempt**, not the entire relay. Spring AMQP `CorrelationData.getReturned()` exists in versions supporting correlated returns; verify your version's API. With `publisher-returns=true` and `mandatory=true`, a non-null returned message flags unroutable publishing. Never interpret `correlation.getFuture().get(...)` timing out or throwing as "broker rejected"—classify as **`UNKNOWN`** and retry with the exact same event ID.

**Critical note on the Spring snippet:** returning `true` **only authorizes the relay to perform the DB CAS/advance** from Section 7. `false` forbids advancing. If CAS fails due to lease loss or DB error, the broker may already hold the event; the next relay must tolerate publishing a duplicate—requiring consumer idempotency.

### Why avoid `@Async` across multiple outbox events of the same key?

```java
// Anti-pattern:
for (OutboxEvent e : sortedEvents) {
    asyncPublisher.publish(e); // concurrent execution loses per-key order
}
```

`sortedEvents` only orders submission. Thread pools can dispatch E2 ahead of E1, and channels confirm out of order. To parallelize safely, run **independent aggregates** concurrently while keeping **at most one in-flight event per aggregate** or an ordered lane with equivalent checkpointing/fencing.

## 13. Why Do Consumers Still Need Sequence Gates?

Suppose the relay publishes E1, the broker accepts E1, and the confirm drops. The relay resends E1 with the same `eventId`, gets confirm ACK, and publishes E2. If a lingering stale worker sends another delayed E1, the queue receives:

```text
E1 (first attempt) -> E1 (retry) -> E2 -> E1 (stale relay)
```

Those extra copies are **duplicates**, not fresh business events; consumers identify them via `eventId`. In trickier scenarios (wrong routing version, migration drift, stale publishers), E2 can even arrive before E1. **Never treat queue arrival order as sufficient validation for committing business state.**

### Subscriber DB: projection and processed events

```sql
CREATE TABLE subscriber_projection (
    subscriber       TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    aggregate_type   TEXT NOT NULL,
    aggregate_id     TEXT NOT NULL,
    last_applied_seq BIGINT NOT NULL DEFAULT 0,
    business_state   TEXT NOT NULL,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, tenant_id, aggregate_type, aggregate_id)
);

CREATE TABLE subscriber_processed_events (
    subscriber       TEXT NOT NULL,
    event_id         UUID NOT NULL,
    tenant_id        TEXT NOT NULL,
    aggregate_type   TEXT NOT NULL,
    aggregate_id     TEXT NOT NULL,
    event_sequence   BIGINT NOT NULL,
    payload_hash     TEXT NOT NULL,
    processed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, event_id),
    CONSTRAINT uq_subscriber_stream_sequence
        UNIQUE (subscriber, tenant_id, aggregate_type,
                aggregate_id, event_sequence)
);

CREATE TABLE subscriber_gap_inbox (
    subscriber       TEXT NOT NULL,
    event_id         UUID NOT NULL,
    tenant_id        TEXT NOT NULL,
    aggregate_type   TEXT NOT NULL,
    aggregate_id     TEXT NOT NULL,
    event_sequence   BIGINT NOT NULL,
    payload          JSONB NOT NULL,
    received_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, event_id),
    CONSTRAINT uq_gap_stream_sequence
        UNIQUE (subscriber, tenant_id, aggregate_type,
                aggregate_id, event_sequence)
);
```

**This schema models streams emitting one valid event per `eventSequence`.** If business semantics allow multiple valid events sharing a sequence number, revise the contract before applying these unique constraints. Compute `payload_hash` over a canonical payload representation to catch reused `eventId`s carrying altered content.

`subscriber_gap_inbox` is **optional**. Without a robust gap-reconciliation setup, a simpler option is **pausing the partition, retaining/replaying the source event**, and resolving gaps via runbook. A gap inbox allows ACKing a message once stored **durably for deferred execution**, though ACK then **no longer means "business effect committed"**—monitor buffered states independently.

### Algorithm inside one transaction

```text
applyOrBuffer(event):
  BEGIN DB TRANSACTION

  ensure projection row for (subscriber, tenant, type, aggregate)
  SELECT projection FOR UPDATE
  read lastAppliedSeq

  if processed_events contains same eventId:
      verify payloadHash + sequence + aggregate match
      COMMIT
      return VERIFIED_DUPLICATE

  if eventSequence == lastAppliedSeq + 1:
      validate business state transition
      persist side effect and projection.lastAppliedSeq
      insert subscriber_processed_events(eventId, seq, hash)
      COMMIT
      return APPLIED

  if eventSequence > lastAppliedSeq + 1:
      insert subscriber_gap_inbox(eventId, seq, payload)
      COMMIT
      return BUFFERED_WITH_GAP

  if eventSequence <= lastAppliedSeq but eventId not recorded:
      ROLLBACK
      raise UNVERIFIED_OLD_EVENT
      // Never blindly ACK an unknown event with an old sequence.
```

**Order-preserving gate:** subscribers never commit side effects for E3 while `lastAppliedSeq=1`; E3 is **durably buffered** or paused and applied strictly after E2 commits. Redelivered processed events safely ACK **after verifying ID/sequence/hash**.

### Reconciling buffered events

A recovery job operating under aggregate row locks:

1. Reads `expected = lastAppliedSeq + 1`.
2. Looks up `expected` inside `subscriber_gap_inbox` or from a **trusted replay source** (producer outbox/event store).
3. Verifies event ID, payload, schema, and business transition.
4. Applies effect + inserts processed-event row + updates projection + deletes matching inbox entry in **one transaction**.
5. Loops over a **bounded batch** so row locks aren't held indefinitely.
6. If `expected` cannot be found, preserves the gap state and alerts—**never jump `lastAppliedSeq` straight to E5 merely to clear backlog**.

Domains permitting full-state snapshots or compensating overrides must declare explicit resync contracts and audits rather than calling it "strict FIFO event application."

## 14. Spring AMQP: ACK After Commit or Durable Inbox Handoff

Suppose a listener handles `orders.partition.03`, where `OrderedApplyService` executes Section 13's **DB transaction** and returns only after commit.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public final class OrderedPartitionListener {
    private final ObjectMapper mapper;
    private final OrderedApplyService applyService;
    private final GapAlertService alerts;

    public OrderedPartitionListener(
            ObjectMapper mapper,
            OrderedApplyService applyService,
            GapAlertService alerts) {
        this.mapper = mapper;
        this.applyService = applyService;
        this.alerts = alerts;
    }

    public record EventEnvelope(
            String eventId, String tenantId,
            String aggregateType, String aggregateId,
            long eventSequence, String eventType) {}

    @RabbitListener(
            queues = "orders.partition.03",
            concurrency = "1",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        EventEnvelope event = mapper.readValue(
                message.getBody(), EventEnvelope.class);

        // Returns only after the DB transaction commits:
        // APPLIED, VERIFIED_DUPLICATE, or BUFFERED_WITH_GAP.
        ApplyResult result = applyService.applyOrBuffer(
                event, message.getBody());

        if (result == ApplyResult.BUFFERED_WITH_GAP) {
            try {
                alerts.notifyGap(event.aggregateId(),
                        event.eventSequence());
            } catch (RuntimeException alertFailure) {
                // Gap is already durably stored in DB.
                // Monitoring/reconcilers scan the gap inbox even
                // if immediate alert delivery fails.
            }
        }

        // ACK only after business commit or durable inbox commit.
        channel.basicAck(tag, false);
    }
}
```

`OrderedApplyService`, `ApplyResult`, and `GapAlertService` are application interfaces/types you implement; this code demonstrates **ACK boundaries**, not complete persistence wiring. Isolate `alerts.notifyGap` failures from the ACK path (e.g., via an outbox alert in DB or isolated best-effort async), so a failing HTTP alert **after saving the inbox** doesn't trigger a hot requeue.

### Callback and exception considerations

- On JSON parsing failures, never call `basicAck`; enforce a **fatal-schema/quarantine policy** rather than infinite `requeue=true`.
- On DB failures, never ACK; use designed container error policies, pausing/backoff, or bounded retries.
- If DB committed and ACK dropped over the network, RabbitMQ redelivers; unique keys in `processed_events` / `gap_inbox` stop duplicate side effects/buffering.
- `concurrency="1"` on a **single partition** does not fuse multiple queues into one globally ordered stream.
- `prefetch=1` tidies delivery concurrency as backpressure, yet never fixes out-of-order producer publishes.
- For SAC failover, declare queues with `x-single-active-consumer=true`. SAC bounds active queue consumers; **it does not fence an old stalled process executing external side effects**.
- Never dispatch `@Async` fire-and-forget work and return from the listener: containers can ACK before the async task commits.

Example Spring Boot configuration:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
```

Inspect actual container factory configuration: multiple pods subscribing to one queue act as **competing consumers** without SAC even when each pod sets `concurrency=1`. With SAC, standby pods stay idle while one active consumer receives new deliveries—yet projection version gates remain essential.

## 15. Failure Matrix: When Does Ordering Hold?

| Failure point | What can happen | Right response |
| --- | --- | --- |
| Order update transaction rolls back | Outbox event rolls back with it | Never publish uncommitted business events |
| DB commit succeeds, service dies before publish | `PENDING` outbox row remains in DB | Restarted relay publishes in sequence order |
| W1 claims E1 and crashes | Lease expires, cursor stays at prior seq | W2 reclaims and retries E1 without jumping to E2 |
| W1 publishes E1, broker accepts, confirm ACK lost | W1 uncertain if accepted | `UNKNOWN`; retry same `eventId`, consumer dedupes |
| RabbitMQ confirms NACK | Broker rejects publish responsibility | Do not advance cursor; retry within budget |
| `mandatory=true` returns `basic.return` | Event hit no destination queue | Do not advance cursor; fix topology / retry |
| Broker confirms ACK yet routes to wrong queue | Landed in an **unintended queue** | Validate topology/audit; confirm never verifies business destination |
| W1 gets ACK, DB advance TX fails | Broker may hold event; cursor unadvanced | Retry E1; valid duplicate |
| W1 lease expires, W2 takes over | Stale W1 might still publish | DB fencing + close stale channel + subscriber version gate |
| W1/W2 run mismatched `routing_version` | E2 lands on a different queue from E1 | Block rollout, drain/migrate, version routing |
| Subscriber commits E1 then loses ACK | E1 redelivered | Idempotent processed-event ledger, ACK duplicate |
| E3 arrives before E2 | Queue order inverted or gap exists | Persist to durable inbox / pause; do not commit E3 |
| E2 expires via TTL/DLX/retry | E3 arrives while E2 vanished | Alert/reconcile sequence gap; never treat expiry as applied |
| Quorum target loses majority | Confirms delay, NACK, or `UNKNOWN` | Do not advance; retry after recovery |
| Outbox retention purges E2 while E1 stuck | Missing E2 for subsequent send | Quarantine/alert; never jump cursor |
| Same event ID with altered body | Producer bug or data tampering | Hash/schema check; never blindly ACK as duplicate |

### Why don't publisher confirms create exactly-once?

A relay cannot atomically commit **two independent sources of truth**: "RabbitMQ received the event" and "PostgreSQL cursor advanced." If the broker received the message and the process dies before recording `CONFIRMED`, the event republishes. The real architecture is:

\[
\text{Transactional Outbox} +
\text{At-least-once Publish} +
\text{Consumer Idempotency} +
\text{Sequence Gate}
\]

This achieves **transactionally effectively-once business effects** inside the subscriber DB when tightly engineered—not "RabbitMQ physically transmits each message once."

### External HTTP / payment API side effects

If a consumer updates its projection DB and then calls a payment API **without an idempotency key**, redelivery charges twice despite DB deduplication. When side effects cross outside DB boundaries:

- Pass a provider-supported **idempotency key**, stable per business operation / event ID.
- Or write a **consumer transactional outbox** handled by a worker saving external results.
- Track `UNKNOWN` states and query provider status before retrying.
- Enforce fencing/leases across multiple workers executing long-running operations.

RabbitMQ SAC, prefetch, and publisher confirms **never form distributed transactions with HTTP APIs**. Never promise "end-to-end exactly-once" unless targets support idempotency and reconciliation.

## 16. Preserving Order Across Multiple Subscribers

An `OrderPacked` event may **fan out** to Billing, Email, and Analytics, each with distinct speeds and SLAs:

```text
Orders producer:
  E1 -> E2 -> E3    (same aggregateId)

Billing subscriber:
  lastAppliedSeq = 3
Email subscriber:
  lastAppliedSeq = 2  (E3 not yet committed)
Analytics subscriber:
  lastAppliedSeq = 1  (currently replaying)
```

This is a completely valid state under **eventual consistency**. Each subscriber maintains its **own processed-event ledger and `lastAppliedSeq`**, never treating Billing finishing E3 as proof Email finished too.

When fanning out to multiple subscriber groups, each group ensures proper **key-based routing and ordering lanes**. Never bind the same partition key to two queues feeding the same logical subscriber expecting exactly-once execution; RabbitMQ copies the event into both queues.

### When is global ordering needed?

If requirements state "every transaction across all accounts must commit in a single global order," per-aggregate partitioning is **insufficient**. You need an explicit transactional sequencer/global log—weighing bottlenecks, crash recovery, throughput, and cross-aggregate consistency. Never claim global order from per-aggregate outbox sequences.

## 17. How Retries, DLX, and TTL Can Break Ordering

If E2 fails and moves to a TTL retry queue, the primary consumer keeps reading and receives E3. When E3 reaches the subscriber DB at `lastAppliedSeq=1`, the sequence gate must **refuse to apply E3**.

```mermaid
flowchart LR
    P["Relay: E1 -> E2 -> E3"] --> Q[("orders.partition.03")]
    Q -->|"E1 applied"| DB[("Subscriber DB: lastSeq=1")]
    Q -->|"E2 transient error"| DELAY[("Retry queue / TTL")]
    Q -->|"E3 arrives"| GATE{"Expected seq = 2?"}
    GATE -->|"E3 > 2"| BUFFER[("Durable gap inbox")]
    DELAY -->|"E2 returns"| Q
    Q -->|"E2 applied"| DB2[("lastSeq=2")]
    BUFFER -->|"Ordered E3 replay"| DB3[("lastSeq=3")]
```

Design options:

1. **Strict partition pause:** stall the entire partition until E2 completes so E3 never advances. Tradeoff: unrelated aggregates sharing that queue stall too (*head-of-line blocking*).
2. **Per-aggregate durable gap buffer:** accept and durably store E3, ACK after durable handoff, and apply strictly after E2 commits. Raises inbox/reconciler complexity.
3. **Commutative/snapshot design:** certain domains support merging or out-of-order application under explicit contracts. **Never label it "strict ordered event application"** if events skip ahead.

**Never spin `basic.nack(requeue=true)` tightly to "wait for E2"**: it creates hot requeue loops, spikes CPU, and trips quorum delivery limits / poison handling. Choose pausing, delayed retries, or durable buffering backed by an owned runbook.

## 18. Hot Aggregates, Fairness, and Relay Load Limits

Enforcing per-entity order imposes an **intentional concurrency limit**: the same `orderId` cannot simultaneously send E5 ahead of E4 and promise E4 → E5 order. If one ultra-hot customer/account generates 50,000 events/minute while the relay enforces **one in-flight event per aggregate**, that account's stream throttles cleanly at its own limit.

A well-engineered relay distinguishes:

- **Parallelism across distinct aggregates:** scale cursor claims/lanes while keeping each key serial.
- **No arbitrary parallelism within one aggregate:** higher single-key throughput requires rethinking the domain/event model, not spawning threads.
- **Fairness:** one hot aggregate must not monopolize publisher channels or confirm windows, starving quieter keys.
- **Byte budgets:** cap both in-flight message counts and byte volumes for large payloads.
- **Graceful shutdown:** stop new claims, drain published inflights, preserve `UNKNOWN` for unresolved confirms, and hand off safely on lease expiration.
- **Backpressure:** on broker alarms or `connection.blocked`, slash inflight counts/rates and back off retries instead of hammering thousands of publishes.

### Rough capacity estimate example

Suppose:

- 200 active aggregates.
- Each aggregate averages 5 ms to receive publisher confirm serially.
- 10 independent worker lanes, each holding one outstanding publish at a time.

Under ideal conditions, raw relay throughput sits near:

\[
\operatorname{throughput}_{\text{ideal}}
\approx \frac{10}{0.005}=2000\ \text{events/s}
\]

This reflects **confirm time alone**, ignoring DB lease/transaction overhead, disk/quorum replication, TLS, payload bytes, RTT, and hot-key skew. Never treat this formula as a SLA guarantee. Measure **p95/p99 confirm latency, pending age, bytes/s, and per-partition fairness**.

### Does batching destroy order?

Not necessarily, if batches **combine events from distinct aggregates** or maintain controlled ordered confirm semantics per key. Note that a batched confirm can settle some messages while **one specific event** gets returned, NACKed, or timed out:

1. Map **channel publish sequence number → `eventId`/aggregate/sequence**.
2. Handle `multiple=true` accurately across all outstanding sequences `≤ deliveryTag`.
3. Advance **only the cursors whose events confirmed and routed cleanly**.
4. If E3 of the same key awaits E2, never mark E3 published just because a neighboring batch confirmed.
5. On timeout/connection drop, flag affected in-flight attempts cleanly for controlled retries.

For a simple, verifiable v1, keep **one in-flight event per aggregate** while parallelizing across keys. Add batch optimizations afterward without altering core invariants.

## 19. Outbox Retention, Replay, and Snapshots

A costly operational mistake: purging `CONFIRMED` outbox rows right after broker ACK, only to learn a month later that a subscriber missed E2 via TTL/DLX loss or accidental purge—leaving zero source records to replay.

**Publisher confirm ACK never proves every subscriber committed.** Base retention on:

- Business reconciliation windows.
- Consumer outage recovery and DR windows.
- Durable CDC/event-log archives if trimming the primary outbox table.
- Verified subscription checkpoints/snapshots and retention rules.
- Security and PII minimization regulations.

### Never delete an event creating a gap

```text
Cursor: lastConfirmedSeq = 7
Outbox: E8=PENDING, E9=PENDING, E10=PENDING

Wrong:
  Delete E8 because created_at > 7 days.
  Relay asks for expected seq=8, row gone => permanently wedged.

Right:
  Flag stalled gap / retention violation.
  Restore E8 from authoritative source or issue contracted correction.
  Resume only after expected event resolves durably.
```

Never manually force `last_confirmed_seq=10` just because E8/E9 were deleted unless every business obligation was verified as completed or safely skippable. Audit any snapshot/reconciliation overrides.

### Producer vs. subscriber retention differ

Producers may compact/archive `outbox_events` on one schedule while `subscriber_processed_events` keeps another. If a consumer purged E2's dedupe record and a stale E2 later arrives, checking `eventSequence < lastApplied` **is not enough to blindly ACK** without verifying event ID/payload. Maintain snapshot checkpoints, replay watermarks, and explicit policies for stale events.

### Procedure for replaying an event range

1. Identify **tenant, aggregateType, aggregateId**, and exact `eventSequence` range to recover.
2. Verify source events/transactions, schemas, and payload hashes.
3. Preserve original **`eventId`s**; only publish attempt IDs change.
4. Fence against concurrent regular relays on that aggregate.
5. Route under matching ordering partition version, or route through a dedicated repair lane respecting subscriber sequence gates.
6. Rate-limit and cap in-flight messages to protect broker and subscribers.
7. Audit operator, timestamp, justification, event range, confirm results, and business commits.
8. Close the incident only after zero gaps remain, zero duplicate side effects occurred, and checkpoints match.

## 20. Resharding / Migration and `routing_version` Changes

Scaling `stableHash(key) mod 8` to `mod 16` moves aggregates across queues:

```text
Before:
  order-42 E7 -> orders.v1.partition.03
After:
  order-42 E8 -> orders.v2.partition.11

Two queues with independent consumers:
  E8 can commit before E7 finishes.
```

Changing partition counts or hash algorithms is therefore a **consistency migration**, not a trivial scaling toggle.

### Drain-and-checkpoint cutover

1. Provision v2 exchange/partition queues on authorized cluster/vhosts—never redeclare v1 queues with altered types.
2. Freeze **new dispatch claims** targeting v1 while business transactions continue inserting `PENDING` outbox rows.
3. Drain all v1 in-flight publishes, confirms/returns/`UNKNOWN` retries, and active leases.
4. Wait for consumer checkpoints to catch up to the cutover watermark; verify **`Unacked` and gap inbox**, **never `messages_ready=0` alone**.
5. Atomically update `routing_version=2` in cursors and update producer config consistently.
6. Resume dispatching under v2 `stableHash` starting from `last_confirmed_seq+1`.
7. Audit aggregate sequences and subscriber `lastAppliedSeq`, watching for duplicates or gaps post-cutover.
8. Decommission v1 only after confirming zero unrecovered events remain.

**Zero-downtime migration** demands per-key handoffs, ownership epochs, and broker-spanning fencing—design and test explicitly rather than trusting a blind `rolling deployment`.

## 21. Per-Aggregate Observability: Metrics That Actually Matter

| Metric / signal | Source | Meaning |
| --- | --- | --- |
| `outbox_pending_events` | Producer DB | Events awaiting publish |
| `outbox_oldest_pending_age_seconds` | Producer DB | Oldest unconfirmed event age |
| `outbox_expected_sequence_gap_total` | Relay DB | Cursor awaiting sequence with missing outbox row |
| `outbox_claim_conflict_total` | Relay | Workers competing for cursors/leases |
| `outbox_lease_expired_total` | Relay | Worker timeouts, recovery, failovers |
| `outbox_stale_epoch_attempt_total` | Relay | Stale worker attempted action after losing ownership |
| `outbox_confirm_ack_total` | RabbitMQ publisher | Publish attempts ACKed by broker |
| `outbox_publish_returned_total` | RabbitMQ publisher | Mandatory unroutable messages |
| `outbox_publish_nack_total` | RabbitMQ publisher | Broker rejected publish |
| `outbox_confirm_unknown_total` / `outbox_publish_unknown_total` | Publisher/outbox | Timeouts / connection drops |
| `outbox_confirm_latency_seconds` | Publisher | p95/p99 confirm latency |
| `per_partition_publish_lag_seconds` | Relay/queue | Pinpoints hot partitions / backpressure |
| `subscriber_sequence_gap_total` | Subscriber DB | E3 arrived before E2 or E2 missing |
| `subscriber_gap_oldest_age_seconds` | Subscriber DB | Lingering sequence gap age |
| `subscriber_duplicate_events_total` | Subscriber DB | Redeliveries / publisher retries |
| `subscriber_invalid_commit_total` | Subscriber DB audit | **Must stay 0** when version gate holds |
| `subscriber_business_completion_total` | Subscriber DB | End business results, not mere publishes |
| `routing_version_in_use` | Producer/relay | Detects v1/v2 config drift |

Metrics prefixed `outbox_`/`subscriber_` are **suggested application instrumentation names**, not built-in RabbitMQ exporter defaults. RabbitMQ Management/Prometheus exports queue metrics, rates, consumer counts, ready/unacked counts, resource alarms, and quorum health. **Per-aggregate commit order cannot be inferred from queue depth alone**; measure it via DB/inbox/business checkpoints.

### Ordering SLI

\[
\operatorname{orderingViolationRate}
=
\frac{\#\text{commits with invalid eventSequence}}
{\#\text{business event commits across ordered aggregates}}
\]

With strict sequence gates, the numerator should equal 0. Without audits or transaction guards, a reading of "0" can simply mean **unmeasured**, not proven correct.

**Never use `aggregateId` or `eventId` as high-cardinality Prometheus labels**; restrict labels to partition, service, `eventType`, result, or bounded tenant tiers. Put individual IDs into access-controlled, masked, retention-bound logs/traces/DB audits. Never dump raw PII payloads just to debug ordering.

## 22. Runbook: Subscriber Receives E5 While Only E3 Was Applied

Scenario: `(tenant-a, Order, order-42)` sits at `lastAppliedSeq=3`, yet the queue delivers E5 with E4 nowhere in sight.

1. **Do not apply E5.** Buffer into durable gap inbox or pause the partition per contract; never ACK E5 as applied.
2. **Inspect source order DB:** current version, latest `eventSequence`, and whether E4 actually committed to the outbox.
3. **Inspect outbox rows** E3/E4/E5: event IDs, `PENDING`/`CONFIRMED` states, `createdAt`/`publishedAt`, and cursor `last_confirmed_seq`.
4. **Inspect cursor ownership:** `lease_owner`, `lease_epoch`, `lease_until`, and takeover history.
5. **Inspect publisher attempts:** confirm ACK, RETURNED, NACKED, `UNKNOWN`, and check if stale W1 published after lease loss.
6. **Inspect routing:** exchange/queue bindings, `routing_version`, partition hash, and vhost. Check whether two code versions routed the same aggregate differently.
7. **Inspect RabbitMQ:** quorum availability, queue Ready/Unacked, consumer count/SAC, prefetch, retry/DLX, and TTL. Check whether E4 dead-lettered, expired, or landed on another queue.
8. **Inspect subscriber `processed_event` ledger:** E4 may have committed before an ACK loss, or E5 may be a corrupted/duplicate payload.
9. **Recover E4 controllably** from outbox/event log preserving original ID/sequence through a fenced, idempotent repair lane.
10. **Apply E4 then E5**, flushing the buffered gap inbox in strict sequence within transactions; verify business state and sequence.
11. **Monitor post-recovery:** gap age, duplicate attempts, pending age, business completions; fix root cause.
12. **Update incident record:** root cause, owners, routing/lease adjustments, and regression tests added.

### Read-only RabbitMQ inspection commands

```bash
# Example targeting vhost /; replace with an authorized vhost.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_queues -p / \
  name type arguments consumers messages_ready messages_unacknowledged
rabbitmqctl list_consumers -p /

# Node/quorum health:
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

CLI flags/columns vary across RabbitMQ releases. **Never purge queues or wipe production DLQs to "unblock ordering"**—you could permanently lose E4 and make the gap unrecoverable if source replay retention expired.

## 23. Architectural Decision Matrix

| Requirement | Choice | What must be controlled |
| --- | --- | --- |
| Never lose events after DB commit | Transactional outbox | Same DB TX, relay retries, retention |
| Concurrent mutations on one aggregate | Row lock/optimistic version + `eventSequence` | Never allocate sequences via wall clocks |
| Multi-instance relays | Per-aggregate cursor/lease or fixed partition owner | Stop E2 overtaking E1, fencing, failover |
| Millions of aggregates | Partition ownership + cursor/checkpoint pruning | Hot keys, key migrations, fairness |
| Reliable RabbitMQ publishing | Publisher confirms + mandatory returns | `UNKNOWN`/duplicates, topology checks |
| Ordered subscribers | Stable partition routing + serial lanes + version gates | Retries/requeues/competing consumers |
| Independent multiple subscribers | Per-subscription checkpoints & processed-events | Eventual consistency, fanout queues |
| Long-running external side effects | Durable workflow/outbox + idempotency keys | Never hold RabbitMQ deliveries Unacked indefinitely |
| Resharding partitions | Versioned topology, drain/handoff | No concurrent dual-routing per aggregate |
| E4 lost in retry/DLQ | Durable gap inbox + replay/repair | Never skip mandatory events |
| Global transaction order required | Explicit global sequencer/log | Throughput bottlenecks & failure recovery |

## 24. Layered Verification Tests

### Lab A — Atomic business + outbox commit

1. Create synthetic Order aggregate and PostgreSQL outbox.
2. Update status and insert `eventSequence=1` in one transaction.
3. Force the outbox insert to fail on a unique constraint.
4. Verify **business state rolled back too**.
5. Add to CI to catch dual-write regressions.

### Lab B — Concurrent transactions on one aggregate

1. Launch two concurrent DB sessions updating `order-42`.
2. Enforce `SELECT FOR UPDATE` or optimistic versioning.
3. Verify sequences are **contiguous, unique, and aligned with commit order**.
4. Contrast against global `BIGSERIAL` allocated pre-commit.

### Lab C — `SKIP LOCKED` anti-pattern

1. Insert E1 and E2 for the same `order-42`.
2. Let W1 lock E1 and stall publishing artificially.
3. Have W2 run `ORDER BY ... FOR UPDATE SKIP LOCKED` and observe it pick up E2.
4. Publish E2 ahead of E1 on two channels.
5. Demonstrate RabbitMQ receiving inverted queue order despite accurate DB sequence numbers.

### Lab D — Correct cursor claim

1. Initialize cursor `last_confirmed_seq=0` alongside E1, E2.
2. Run two concurrent workers executing the cursor claim (Section 7).
3. Verify only one worker holds `order-42` at a time.
4. Verify the peer worker can still claim an independent aggregate B.
5. Advance strictly after valid publisher confirm.

### Lab E — Lost publisher confirm

1. For outbox E1, publish then simulate connection loss before client receives confirm.
2. Keep cursor unadvanced.
3. Retry with **identical `eventId`/seq**, verifying the queue may hold a duplicate.
4. Subscriber applies business effect once and ACKs the verified duplicate.

### Lab F — `mandatory` and broken bindings

1. Declare direct exchange intentionally omitting a partition binding in a lab vhost.
2. Publish E1 with `mandatory=true` and confirms.
3. Observe `basic.return` arriving ahead of confirm ACK.
4. Verify relay **never advances cursor** despite the ACK.
5. Restore binding and retry E1 before moving to E2.

### Lab G — DB CAS fails after publish ACK

1. Publish E3 and obtain confirm ACK.
2. Simulate a DB outage right before the cursor advance transaction.
3. Let lease expire; new worker retries E3 with the same `eventId`.
4. Consumer idempotency preserves a single business effect.
5. Verify cursor never advances to E4 prior to E3 completion.

### Lab H — Stale publisher / lease epoch

1. W1 claims lease epoch=11 and pauses past expiry.
2. W2 takes over epoch=12.
3. Resume W1 and verify its CAS update **fails**.
4. Simulate W1's delayed publish still hitting RabbitMQ.
5. Prove consumer version gates reject out-of-order/duplicate commits.

### Lab I — Stable per-aggregate routing

1. Provision 8 partition queues and a direct exchange.
2. Publish 100 events spanning 10 orders.
3. Verify every event per aggregate lands in the same queue.
4. Verify serial consumption within lanes and concurrency across lanes.
5. Simulate changing `N` in the lab to demonstrate resharding hazards without handoffs.

### Lab J — Subscriber gap inbox

1. Deliver E1, then deliberately deliver E3 before E2.
2. Verify E1 commits while E3 is **durably buffered** unapplied.
3. Replay E2; reconciler commits E2 then E3 in order.
4. Redeliver E3 and confirm zero duplicate side effects.
5. Restart subscriber mid-gap and verify gap inbox durability.

### Lab K — TTL/DLX retries and ordering

1. Fail E2 into a TTL retry queue.
2. Let E3 reach the work queue ahead of E2.
3. Sequence gate detects gap and holds E3.
4. Test missing DLX bindings in the lab vhost to see how E2 could vanish.
5. Recover via outbox/repair lane without hot NACK loops.

### Lab L — Spring listener and async anti-pattern

1. Compare `@RabbitListener(concurrency="1")` with post-commit ACK against returning immediately after `@Async` submission.
2. Simulate crash before async task finishes.
3. Demonstrate early ACK losing business updates.
4. Fix boundaries using transactional commits + post-commit ACK.

### Lab M — Migrating 8 → 16 partitions

1. Provision v1 and v2 topologies on the lab cluster.
2. Freeze claims, drain v1, record checkpoints.
3. Flip `routing_version=2` and resume.
4. Verify zero out-of-order commits when keys shift queues.
5. Contrast with naive rolling `N` edits to articulate race risks.

### Lab N — Hot aggregates and fairness

1. Generate 10,000 events for one hot account alongside 1,000 events across 100 quiet accounts.
2. Measure pending age, confirm latency, and bytes with a single global relay.
3. Switch to per-aggregate cursors/partition lanes with rate caps.
4. Measure fairness and business completion, not raw publish/s alone.
5. Preserve strict order on the hot account instead of breaking order to boost numbers.

### Lab O — End-to-end failure matrix

Inject controlled faults: DB rollbacks, broker outages, mandatory returns, lost ACKs, relay crashes after confirm, subscriber crashes between commit and ACK, DLX-delayed E2, and stale relay takeovers. For each fault, record `last_confirmed_seq`, `lastAppliedSeq`, outbox status, event IDs, and business effects. Systems PASS only with zero lost business obligations and **zero out-of-order commits**.

## 25. Self-Check Questions

1. How does a transactional outbox fix dual writes, and what does it still leave unsolved?
2. How does **per-entity** ordering differ from global system ordering?
3. Why isn't `ORDER BY created_at` proof of transaction commit order?
4. Do ascending `BIGSERIAL` IDs automatically reflect commit order across concurrent transactions?
5. Why can `FOR UPDATE SKIP LOCKED` on outbox events publish E2 ahead of E1?
6. What bugs does `UNIQUE(aggregateId,eventSequence)` catch, and what does it miss?
7. When some mutations emit no events, why separate `eventSequence` from `aggregateVersion`?
8. If one transaction emits three events, how must sequences allocate so consumers see no gaps?
9. How do `SELECT FOR UPDATE` / optimistic locking prevent two transactions from assigning identical sequences to one aggregate?
10. Why must business row updates and outbox inserts share one DB transaction?
11. Why shouldn't `basic.publish` run inside a business transaction assuming broker and DB commit atomically?
12. In `outbox_dispatch_cursor`, how does `last_confirmed_seq` differ from `lastAppliedSeq`?
13. Which event may a cursor pick if `last_confirmed_seq=4` and E5, E6 are `PENDING`?
14. Why does claiming an **aggregate cursor row** instead of an **event row** block W2 from taking E2 while W1 sends E1?
15. How do lease TTLs and fencing epochs help when W1 hits a GC pause and W2 takes over?
16. Does PostgreSQL fencing stop a stale W1 from still calling `basic.publish` to RabbitMQ?
17. On publisher confirm timeout, should the relay mark the publish definitely failed?
18. Why must retries keep the **same event ID/sequence** while allowing distinct publish attempt IDs?
19. What do `mandatory=true` and `basic.return` add beyond publisher confirm ACK?
20. Does confirm ACK prove a message arrived at the **right queue per business contract**?
21. If broker confirm ACK arrives yet cursor advance fails, can relay recovery publish a duplicate?
22. Why can multiple producer channels interleave events even if each channel publishes sequentially?
23. Why route by `aggregateId` rather than `eventId`?
24. How can changing `hash(key) mod 8` to `mod 16` in a rolling deployment break order?
25. What do Single Active Consumer and `prefetch=1` guarantee, and what do they miss?
26. What should a consumer do upon receiving E5 when `lastAppliedSeq=3`?
27. Why not blindly ACK an unrecognized event carrying seq=2 when DB is already at seq=5?
28. What must commit together in the subscriber DB for post-commit ACK to remain safe?
29. Does ACKing a message **saved to a durable gap inbox** mean the business event applied?
30. How can retrying E2 via TTL/DLX cause E3 to arrive before E2?
31. When business effects call an external payment API, how do you stop double charges on redelivery?
32. Once the publisher confirms E3, can you assume every subscriber processed E3?
33. Should `CONFIRMED` outbox rows be deleted immediately if subscribers may need 30-day replays?
34. If E4 vanishes and E5 waits, may an operator set `lastAppliedSeq=5` to silence alerts?
35. Which metrics measure **business ordering** beyond queue depth and publish rate?
36. Why can't a hot aggregate bottleneck be solved simply by increasing concurrency on that same aggregate?
37. Under batch publishing, how should `multiple=true` confirms handle channel sequences?
38. Before increasing partitions, which states besides `messages_ready` must finish draining/checkpointing?
39. Does Debezium/Kafka keyed ordering guarantee a downstream RabbitMQ bridge won't reorder events?
40. Summarize the three primary layers preventing **out-of-order business commits** amid stale relays and duplicate deliveries.

## 26. References

- [Transactional Outbox Pattern — microservices.io](https://microservices.io/patterns/data/transactional-outbox): atomic business/outbox updates, message relays, and preserving per-aggregate publish order across multi-instance services.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): FIFO semantics, single-channel vs. multi-channel/connection publish ordering, priorities, and redeliveries.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK, publisher confirms, mandatory returns preceding confirms, and confirmation limits.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing strategies, batching, confirm handlers, and recoverability.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct exchanges, routing keys, bindings, and alternate exchanges.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, Single Active Consumer, and failover boundaries.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): bounding un-ACKed deliveries, not business sequencing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, leader failover, poison handling, and queue-level limits.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, redeliveries, publisher recovery, and idempotency.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering, retry loops, and transfer loss/duplication risks.
- [Spring AMQP — AmqpTemplate/RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated publisher confirms, returns, `CorrelationData`, and channels.
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener`, concurrency, consumer ACK modes, and error handling.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks and guarantees under concurrent transactions.
- [PostgreSQL — SELECT](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE` and `SKIP LOCKED`, useful for queue-like tables without enforcing aggregate order.
- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/transformations/outbox-event-router.html): keying by aggregate ID for partition order without guaranteeing downstream RabbitMQ bridge order.

## 27. Takeaways

**A transactional outbox ensures business state and events commit atomically, yet never guarantees relay ordering by itself.** When multiple workers run `ORDER BY ... FOR UPDATE SKIP LOCKED` on event rows, one worker can grab E2 while E1 is locked and publish E2 ahead of E1. Queue FIFO, direct exchanges, publisher confirms, and Single Active Consumer **cannot repair inverted publish order**.

To preserve **per-entity ordering**, allocate **monotonic, contiguous, unique `eventSequence` numbers** during the business transaction; use **per-aggregate dispatch cursors/leases/fencing or ordered partition ownership** so the next sequence publishes only after the prior one confirms and routes properly; and publish with **stable `eventId`s, publisher confirms, and mandatory returns**. When confirms drop or relays crash after publish before advancing cursors, **retry with the same event ID** and tolerate controlled duplicates.

**The subscriber is the final safeguard:** route matching `aggregateId`s to consistent lanes, consume serially, and enforce **expected-sequence gates + idempotent processed-event ledgers** inside the same transaction as side effects. When E3 arrives while awaiting E2, **never commit E3**; buffer durably for reconciliation or pause the lane while recovering E2 from a trusted source. Retries, DLXs, quorum replication, SAC, and DB fencing support the architecture without ever replacing this validation layer.

Engineering all three layers—**atomic outbox writes → per-key ordered relays → subscriber version gates**—lets systems scale concurrency across independent aggregates while preserving strict causal order inside each entity. Completion is proven by **committed business sequences and failure recovery**, never merely by broker ACKs or empty queues.
