# Duplicate Requests, Out-of-Order Delivery, and Late-Arriving Events

## 1. Why Testing Single-Delivery Happy Paths Is Not Enough

A Java application writes order states into a NoSQL store and emits events to a consumer updating a read model. In an ideal world:

~~~text
OrderCreated(v1) -> OrderPaid(v2) -> OrderShipped(v3)
~~~

Reality can look like this:

~~~text
09:00:01  API sends CreateOrder(op-101).
09:00:02  Database commits, but the ACK is lost.
09:00:03  Client times out and retries CreateOrder(op-101).
09:00:04  Event OrderPaid(v2) arrives before OrderCreated(v1).
09:00:05  OrderCreated(v1) is delivered twice.
09:15:00  OrderCancelled(v3) arrives after OrderReopened(v5).
~~~

If a system works only on the happy path, it can create two orders, charge twice, overwrite newer state with older state, send wrong emails, or resurrect deleted records.

**Fault and load testing** must actively inject these conditions instead of waiting for them to happen randomly in production.

This lesson belongs to the **NoSQL Database** module, **Fault and Load Testing** chapter, focusing on three classes of anomalies:

1. **Duplicate requests or events** (*duplicate request/delivery*).
2. **Out-of-order requests or events** (*reordering/out-of-order processing*).
3. **Late-arriving events** (*late arrival*), especially after windows, TTLs, deletes, state transitions, or failover.

Examples use Java with MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and Elasticsearch/OpenSearch; exact capabilities depend on engine, version, and deployment.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish duplicate requests, post-timeout retries, duplicate deliveries, replays, and valid new events.
- Explain why at-least-once delivery requires idempotent consumers and the boundaries of exactly-once guarantees.
- Design idempotency keys, scopes, payload binding, retention, and atomic persistence.
- Use unique constraints, conditional writes, optimistic versions, and inbox/outbox patterns to stop duplicate effects.
- Distinguish arrival order, source order, entity version, event time, and processing time.
- Handle stale/late events without regressing versions or resurrecting deleted data.
- Write JUnit/integration/property tests using fake clocks, failure injection, and load experiments.
- Measure duplicate suppression, stale rejections, pending gaps, lateness, dedup TTLs, and queue lag.
- Separate valid eventual consistency from genuine invariant violations.

## 2. Definitions to Keep Distinct

| Term | Meaning | Necessarily an Error? |
|---|---|---|
| Duplicate request | Same logical operation submitted again | No, client retry can be valid |
| Duplicate delivery | Same `eventId` reaches a consumer multiple times | No, brokers can redeliver |
| Distinct events on same entity | Two new events for one entity | No, may be two valid changes |
| Out-of-order arrival | Newer event arrives before older event | Requires policy |
| Late event | Event arrives past expected time/window | Depends on lateness contract |
| Stale update | Mutation with older version than already applied | Must reject/merge |
| Retry after unknown outcome | Client does not know if commit happened | Never infer uncommitted |
| Replay | Intentional reprocessing of history | Valid if consumer is safe |
| Redelivery | Broker resends due to missing ACK | Normal in many systems |

### 2.1. Duplicate Requests Do Not Equal Duplicate Business Operations

Two `POST` requests with identical payloads may be two distinct orders a user intentionally placed. Two `POST`s sharing the same **idempotency key** and scope typically represent one logical operation. Never rely solely on raw JSON equality.

### 2.2. `messageId` Differs from `operationId`

`eventId` deduplicates message deliveries; `operationId` identifies a business command. One command may emit multiple events, and a republished envelope may carry a new message ID. Choose stable identifiers per business layer.

### 2.3. Late Does Not Always Mean Stale

An event that occurred yesterday and arrives today may still be valid for recalculating an event-time report. A state update `v3` arriving after `v8`, however, is stale. These are two different decisions.

### 2.4. Same Version Does Not Always Mean Same Payload

Two events claiming `entityVersion=8` with different payloads may indicate corruption or a producer bug. Never silently drop the second one merely because the version matches.

## 3. Why Distributed Systems Produce Duplicates and Reordering

~~~mermaid
sequenceDiagram
    participant C as Java Client
    participant DB as NoSQL
    participant B as Broker
    participant W as Consumer
    C->>DB: Write(operationId=op-101)
    DB-->>DB: Commit
    DB--xC: ACK lost / timeout
    C->>DB: Retry(operationId=op-101)
    DB-->>C: Existing result / deduplicated
    DB->>B: Event e1
    B->>W: Deliver e1
    W--xB: ACK lost
    B->>W: Redeliver e1
~~~

Common sources of anomalies:

- Network timeouts, connection resets, dropped responses after commit.
- Consumer crashing after processing and before ACK.
- Client, job scheduler, or queue framework retries/backoff.
- Partition rebalances, failovers, and leader elections.
- Multiple partitions/threads processing concurrently at different speeds.
- CDC snapshot + streaming overlap, checkpoint replays, or restores.
- Late backfills overwriting newer updates.
- Multi-region replication, clock skew, offline/mobile clients.

**Treating event arrival order as ground-truth order is a dangerous assumption** unless the architecture actually guarantees it.

## 4. Delivery Guarantees Do Not Replace Idempotency

### 4.1. At-Most-Once

The system skips retrying on ACK failures—fewer duplicates, yet risk of lost events. Unsuitable when losing `OrderPaid` is unacceptable.

### 4.2. At-Least-Once

The system retries until receiving an ACK or hitting a stop condition; the same event may be delivered multiple times. Consumers must be idempotent so business effects do not duplicate.

### 4.3. Exactly-Once Within a Scope

A broker or stream processor may provide transactional/exactly-once semantics within its supported boundary. That does not automatically guarantee exactly-once across external emails, payments, Redis, MongoDB, or other databases.

### 4.4. End-to-End Correctness

A system can deliver an event twice and still yield **one business outcome** by combining stable keys, transactions/conditional guards, outbox/inbox tables, and downstream idempotency.

### 4.5. Exactly-Once Effect

A logical command applies its business effect at most once per `operationId` within the defined scope and retention window, regardless of how many times requests, ACKs, or deliveries repeat. That is a testable invariant.

## 5. Three Kinds of Ordering

~~~text
Source commit:
  v1 OrderCreated
  v2 OrderPaid
  v3 OrderShipped

Broker arrival:
  v2 OrderPaid
  v1 OrderCreated
  v3 OrderShipped

Consumer completion:
  v2 finishes at t4
  v3 finishes at t5
  v1 finishes at t6
~~~

### 5.1. Source Order

The order in which mutations are accepted by the source of truth—usually per entity/aggregate or partition, not necessarily system-wide.

### 5.2. Delivery Order

The order in which consumers receive events may differ from source order across multiple partitions, network hops, or retries.

### 5.3. Completion Order

Even when `v1`, `v2`, `v3` arrive in order, multi-threaded async processing can finish `v2`, `v3`, `v1`. Broker ordering is not enough if the consumer parallelizes without key-level serialization.

### 5.4. Version Scope

`orderVersion` for `O101` is not automatically comparable with `orderVersion` for `O102`. A global total order is expensive and often unnecessary.

### 5.5. Never Use Client Timestamps as a Global Sequence

Clock skew causes later events to carry smaller timestamps. Use monotonic source versions/sequences or a causal model tied to the true authority.

## 6. Write Invariants Before Designing Fault Schedules

Example for an `Order` aggregate:

1. For the same `tenantId+operationId` and payload, `CreateOrder` creates at most one order.
2. An `operationId` reused with a different payload must return a conflict, never silently reuse the old result.
3. Payment capture executes at most once per payment intent ID, regardless of repeated event deliveries.
4. A projection's `appliedSourceVersion` must never decrease due to an older event.
5. Replaying events must not resend a transactional email per `eventId+purpose`.
6. After a `v8` tombstone/delete, a late-arriving `v6` upsert must never resurrect the record.
7. If delta `v3` depends on `v2`, the consumer buffers or rebuilds rather than blindly applying the delta onto missing state.
8. Late events within allowed lateness update the defined window; events past grace get explicit handling.
9. Once dependencies recover, final state converges to the oracle regardless of allowed arrival permutations.
10. Overload tests must not cause unbounded retry storms, backlogs, or duplicate business effects.

### 6.1. Safety Differs from Liveness

Safety: "never double-charge" or "never regress version." Liveness: "consumer eventually catches up to checkpoint `v9`" when dependencies are healthy. Testing an eventually consistent system should not demand instant projection catch-up, yet must enforce safety at every step.

### 6.2. State Transitions Are Not Necessarily Commutative

`OrderPaid` followed by `OrderCancelled` can mean something different from `OrderCancelled` followed by `OrderPaid`. Deduplicating `eventId` stops duplicate deliveries only; it does not enforce valid transitions by itself.

### 6.3. Commutative Differs from Idempotent

Integer addition is commutative: `+3` then `+2` equals `+2` then `+3`. Yet `+3` applied twice differs from `+3` applied once. Duplicated increments require deduplication or an appropriate data type/protocol.

## 7. Idempotency Keys: Identifying the Logical Operation

~~~text
POST /orders
Idempotency-Key: op-101
Body: {tenantId:"T17", cartId:"C55", ...}
~~~

### 7.1. Scope

Keys must be scoped by `tenantId`, `operationType`, `operationId`, or equivalent. Two tenants using the same key must never receive each other's result.

### 7.2. Payload Binding

Store a canonical request digest or normalized business parameters per policy. Retrying the same key with a different payload must be rejected. Note that low-entropy digests can be guessed if exposed—never treat them as PII encryption.

### 7.3. Atomic Claim

Checking whether a key exists and then inserting an order is a **check-then-act race**: two workers can both see nothing exists. Use unique/conditional claims, transactions, or claim/fencing workflows so only one winner succeeds.

### 7.4. Persist Results

The first call creates `orderId=O101`; retries with the same key must receive the same `orderId`/status or a queryable `PROCESSING`/`UNKNOWN` state—never `O102`.

### 7.5. Dedup TTL

If idempotency records live only 24 hours, a retry at hour 25 may be treated as a new operation. Size retention to cover your retry/replay horizon and business impact; never claim permanent exactly-once with a short TTL.

### 7.6. Restores Can Lose the Idempotency Ledger

If a database restores to before the ledger commit while an external payment already captured, retries risk double-charging. Reconcile with the authoritative payment provider using the stable operation ID.

## 8. State Machine for Retries After Timeouts

~~~text
UNSEEN -> CLAIMED -> PROCESSING -> SUCCEEDED
                        |
                        +-----> FAILED_FINAL
                        |
                        +-----> UNKNOWN_NEEDS_RECONCILIATION
~~~

### 8.1. Why `UNKNOWN` Is a Real State

The database or payment provider may commit right before the ACK drops. "No response received" does not prove "nothing happened."

### 8.2. Never Retry Side Effects Blindly

For payments, query status by provider idempotency key or reconcile before issuing another capture. Provider idempotency has its own scope/window limits—know the contract.

### 8.3. Crashing After `CLAIMED`

You need leases/fencing or a sweeper so a claim can be safely taken over without allowing two owners to complete the same side effect simultaneously.

### 8.4. Retry Results May Be "In Progress"

If an operation is `IN_PROGRESS`, the API may return `202` plus a status endpoint rather than blocking. Never treat an unfinished request as permanently failed.

### 8.5. Inject Faults at the Right Boundary

Inject faults **after commit and before response/ACK**. Simulating failures only before the database call misses the hardest problem.

## 9. Consumer Inbox and Processed-Event Ledger

A consumer may store:

~~~text
consumerName
eventId
entityId
sourceVersion
payloadDigest
status
processedAt
~~~

### 9.1. Recording Processed After the Effect Is Not Always Safe

If the effect finishes and the process crashes before writing the inbox, redelivery can run the effect again. Writing the inbox before the effect and then crashing marks the event processed with zero effect applied.

### 9.2. Atomic Boundaries

If inbox claim + business update + outbox event sit inside one engine-supported transaction, you get an atomic boundary. Across multiple stores or third-party APIs, you need separate idempotency, compensation, and reconciliation.

### 9.3. Outbox

Commit the business mutation and outbox record in the same transaction; the publisher may send multiple times while consumers deduplicate. Outboxes prevent lost events between DB commit and broker publish; they do not automatically make external effects exactly-once.

### 9.4. Per-Consumer Identity

A search consumer and a billing consumer must both process the same event, so inbox keys include `consumerName + eventId`. Never use a single global consumed flag that blocks a second consumer.

### 9.5. Retention

If a dedup ledger expires earlier than the broker replay horizon, old effects can rerun. Align retention, backfills, and disaster recovery together.

## 10. Deduplication Options

| Approach | Characteristics | Limitations |
|---|---|---|
| Unique constraint | One record per unique business key | Fails if retries mint a new ID |
| Idempotency ledger | Key → status/result persisted durably | Needs atomic claim and retention |
| Consumer inbox | One `eventId`/consumer applied once | Effect and claim need transaction or reconciliation |
| Version compare-and-set | Blocks stale overwrites | Does not catch a bad payload sharing the same version unless checked |
| Upsert by stable key | Idempotent for deterministic full state | Other side effects can still repeat |
| External provider idempotency | Blocks duplicate effects within provider scope | Window and guarantees depend on provider |
| TTL dedup cache | Low cost for short windows | TTL/eviction/restore can let duplicates slip through |

### 10.1. An Idempotent Record Is Not an Idempotent Workflow

Setting `order.status=PAID` twice leaves the same state, yet `sendPaidEmail()` running twice is still a duplicate effect.

### 10.2. Payloads Are Not Operation Identities

A user placing two identical orders represents two distinct operations. `operationId` must be generated and reused per business command.

## 11. Out-of-Order Updates Need a Version Gate

Current projection:

~~~json
{"orderId":"O101","status":"SHIPPED","appliedVersion":3}
~~~

Later-arriving event:

~~~json
{"eventId":"e-paid","orderId":"O101","status":"PAID","entityVersion":2}
~~~

### 11.1. Last-Arrival-Wins Does Not Equal Latest Source Version

If the consumer overwrites `SHIPPED` with `PAID`, data regresses. For full-state events, apply only when `eventVersion > appliedVersion`; for delta events, enforce sequential constraints.

### 11.2. Snapshot Events vs. Delta Events

Full state `v3` can supersede `v1`/`v2` if self-contained; delta `"increaseQty by 2"` at `v3` may depend on `v2`. Never apply one gap-skipping policy to both.

### 11.3. Active-Active Does Not Always Have a Single Integer Version

Two regions can both mint `v8` without a sequencer. You need ownership/fencing, conflict resolution, vector/causal metadata, or CRDTs depending on design.

### 11.4. Test Both Orderings

~~~text
Case A: v1, v2, v3
Case B: v3, v1, v2
~~~

Final state must match the contract; for deltas, buffer and apply sequentially rather than immediately accepting `v3`.

## 12. When to Use `version > current` vs. `version == current + 1`?

### 12.1. Full Snapshot Replacement

If an event carries the entity's complete canonical state at version `v`, you can use "apply only if `v > current`" and discard older ones. This assumes events are self-contained and versions increase monotonically.

### 12.2. Deltas / Dependent Events

If events describe transitions or increments relative to prior state, require `expectedVersion == current` and apply the next version sequentially; on a gap, buffer, rebuild from source, or re-fetch a snapshot.

### 12.3. Same Version, Different `eventId`

If two updates share the same version, never automatically call it a duplicate. It may indicate split-brain or a producer bug; flag `VERSION_CONFLICT` and halt applying until authority is established.

### 12.4. Sequence Resets

During rebuilds, restores, or ownership changes, version counters can reset if poorly designed. Use `generation`/`epoch + sequence` or stable source versions so old events never look newer post-cutover.

### 12.5. Never Substitute `MAX(timestamp)` for Version

Timestamps from different clients can skew, and event time is not commit order. Pick metadata by purpose: ordering, audit, windowing, or retention.

## 13. Tombstones: Preventing Resurrection of Deleted Data

Timeline:

~~~text
v5: product P1 exists
v6: product P1 deleted, tombstone retained
v4: delayed ProductUpdated arrives
~~~

If deleting physically erases the record and its version, the consumer sees `v4` and recreates `P1` thinking it is new. **A tombstone remembering the deletion alongside `sourceVersion`** blocks stale upserts.

### 13.1. Tombstones Are Projection Business Data

Example:

~~~json
{"productId":"P1","deleted":true,"appliedVersion":6}
~~~

This is not necessarily an engine-internal storage tombstone (such as in Cassandra). Distinguish application-level tombstones from storage-engine tombstones.

### 13.2. Tombstone Retention

If tombstones expire via TTL before all delayed events cease arriving, stale updates can resurrect records. Size TTLs against message retention, max offline delay, replays/backfills, and recovery horizons.

### 13.3. Valid Recreates

If a `productId` is legitimately reused after deletion, require a new incarnation/`generation` and explicit creation event rather than relying on old versions. Many systems are safer never reusing IDs.

### 13.4. Test Duplicate Deletes

A `v6` delete delivered twice must not delete a newly recreated entity of a newer generation; conditional deletes/versions preserve safety.

## 14. "Late" Has Two Important Operational Meanings

**State-late:** Event `v6` arrives when the projection is already at `v9`; reject according to source order.

**Event-time late:** An event occurred at `09:00` and reaches the consumer at `09:20`; it may still need to update the `09:00–09:05` metrics window depending on allowed lateness.

### 14.1. Event Time

When the business event occurred—e.g., when the order was actually created according to the chosen authority—not necessarily when the broker received it.

### 14.2. Processing Time

When the worker processes the event, affected by networks, retries, backlogs, and downtime.

### 14.3. Ingestion Time

When the event enters the pipeline/broker; useful for measuring transport lag, not a substitute for event time.

### 14.4. Watermarks

Some stream processors use watermarks to track event-time progress and decide when to close a window per policy. A watermark does not strictly prove no later-arriving older event exists unless the source/contract guarantees it.

### 14.5. Allowed Lateness

The `09:00–09:05` window may accept late updates until `09:10` under a 5-minute policy, then route anything past grace to a late stream, correction flow, or audit rather than silently dropping it.

## 15. Windowing Example with Late Events

A report sums order value in 10-minute **event-time** windows:

~~~text
Event                     eventTime   arrivalTime   amount
Order O1 confirmed         09:01       09:01        100
Order O2 confirmed         09:04       09:05        200
Order O3 confirmed         09:03       09:12        300
~~~

Window `[09:00,09:10)` has a true total of `600`, yet at `09:10` the system knows only `300`. If allowed lateness is 1 minute, `O3` arriving at `09:12` exceeds the policy.

### 15.1. Four Ways to Handle Late Data

1. **Drop with audit:** only if permitted by the business contract.
2. **Side output/DLQ:** route to a controlled inspection and handling stream.
3. **Correct/retract aggregate:** update the published result and emit a correction event/version.
4. **Recompute window:** recalculate from the authoritative source at a checkpoint and publish a new revision.

### 15.2. Retractions Must Be Idempotent

If a correction event arrives twice, the aggregate must not subtract twice. Attach `windowKey` and `revision`/`eventId`, applying via version gates or atomic dedup.

### 15.3. Never Use Processing-Time Windows for Event-Time Reports

Event `O3` arriving at `09:12` belongs to the `09:00` business window—never to `09:10–09:20` just because the consumer ran then.

### 15.4. Per-Source Late Thresholds

Offline mobile clients, IoT edges, and cross-region replication have different delay distributions. Set allowed lateness from business obligations and measured latency evidence, not guesswork.

### 15.5. Boundary Testing

Inject events at `09:09:59.999` and `09:10:00.000`, watermarks right before/after window close, and events right at the lateness cutoff to catch off-by-one bugs.

## 16. Never Assume the Broker Preserves Global Order

Some brokers preserve ordering **within a partition or key** under defined conditions. Never infer a total order across partitions or consumer groups.

### 16.1. Partition Key by Aggregate

Routing all events for Order `O101` to the same partition improves source-order delivery. Rebalances, retries, parallel workers, and multiple producer paths still require testing.

### 16.2. Multiple Producers

Two services emitting events for the same order without a version authority create races. Broker offsets in two partitions do not form a shared business sequence.

### 16.3. Key-Level Serial Executors

Dispatching by entity key inside a consumer serializes updates per entity; you still need dedup for redeliveries and version gates for producers/restores.

### 16.4. Retry Partitions

Sending failed events to a retry topic lets subsequent events overtake them. Test this explicitly rather than assuming retries keep order.

### 16.5. Backfills Can Bypass the Broker

Direct backfills may write `v3` after CDC already wrote `v9`. A DB conditional gate is the last line of defense.

## 17. Gap Detection and Pending Buffers

A delta consumer at `appliedVersion=4` receives `v6`, missing `v5`:

~~~text
State at v4
Incoming v6
Expected v5
~~~

### 17.1. Do Not Apply Delta `v6` Immediately

If `v6` is "subtract 2 reserved units," it may depend on `v5`'s change. Wait for `v5`, fetch an authoritative snapshot, or replay from a checkpoint.

### 17.2. Bounded Pending Buffers

Hold `v6` in a bounded store with a deadline, max pending items per entity, and max global bytes. Never let a missing event grow buffers unboundedly.

### 17.3. If `v5` Never Arrives

After a gap timeout, transition to `GAPPED`/`NEEDS_REBUILD` and trigger a recovery workflow reading a fresh authoritative snapshot. Never skip silently and advance the checkpoint as complete.

### 17.4. Duplicates in Pending

If `v6` arrives three times, the pending store keeps one entry keyed by `eventId+digest`. Same version with a different digest triggers `VERSION_CONFLICT`.

### 17.5. Applying `v5` Then Draining

Once `v5` commits, apply pending `v6` guarded by `expectedVersion`. Updating the checkpoint and clearing pending entries must be crash/retry-safe.

## 18. Negative Tests: Deliberately Breaking Assumptions

Do not test only valid schedules. Send:

- Duplicate `eventId` with a different `payloadDigest`.
- Same `entityVersion` with two distinct `eventId`s.
- Event `v3` before `v1` in a delta-only consumer.
- Delete `v7` followed by late update `v6`.
- Recreate `generation=2` followed by delete `generation=1`.
- Event time past allowed lateness.
- Event `tenantId` mismatching partition key.
- Retry with same idempotency key but altered payload or principal.
- Lease expired while old worker keeps running.
- Invalid event signature/schema.

### 18.1. Expected Result Is Not Always HTTP 400

A consumer may quarantine/DLQ or classify pending while managing offsets per policy. Never drop data merely to keep broker offsets advancing.

### 18.2. Poison Events Must Not Cause Retry Storms

Permanently invalid payloads belong in a DLQ/quarantine with alerts—never retried infinitely at high speed.

### 18.3. Safe Metadata Logging

Log error category, event reference, schema version, and restricted evidence; never leak auth tokens or PII into logs.

## 19. Test Harness Controlling the Delivery Schedule

Testing requires three parts:

1. **Events:** `eventId`, `entityId`, `sourceVersion`, `eventTime`, `payload`.
2. **Schedule:** delivery order, duplicates, delays, crashes.
3. **Oracle:** state, side-effect counts, tombstones, gaps, metrics, checkpoints.

~~~text
Given: events e1(v1), e2(v2), e3(v3)
Schedule: [e2, e1, e2, e3, e1]
Expected after convergence:
  appliedVersion = 3
  no duplicate payment capture
  no version regression
  duplicate deliveries classified
~~~

### 19.1. Do Not Rely on `Thread.sleep`

Arbitrary sleeps make tests flaky. Use deterministic schedulers, fake clocks, and explicit queues to control delivery and execution.

### 19.2. Assert Side Effects Too

A handler might send duplicate emails yet finish with the right DB state. Verify external call counts, outbox events, and charge IDs.

### 19.3. Crash Points

Crash after inbox claim, after business write, before outbox insert, after publish before ACK, and after external capture—each boundary yields a distinct failure mode.

### 19.4. Interleaved Keys

A per-key executor must still process different entities concurrently without starvation or cross-entity version mixing.

## 20. Java: Representing Events and Immutable State

~~~java
import java.time.Instant;

public record OrderEvent(
        String eventId,
        String tenantId,
        String orderId,
        long generation,
        long version,
        Instant eventTime,
        String status,
        String payloadDigest
) {}

public record OrderState(
        String tenantId,
        String orderId,
        long generation,
        long appliedVersion,
        String status,
        boolean deleted
) {}
~~~

### 20.1. Generation

Separates lifecycles when an entity ID is recreated after delete/restore. `v1` of `generation=2` is not `v1` of `generation=1`.

### 20.2. Version

Per-aggregate increasing sequence within a generation, assigned by the authority; consumers must never invent versions from arrival order.

### 20.3. `EventId`

Identifies delivery/replay. Same `eventId` with a different `payloadDigest` must raise a conflict.

### 20.4. `EventTime`

Used for windowing/audits, never assumed to be commit order.

### 20.5. Records Do Not Deep-Copy Nested Collections

If a payload holds mutable `List` or `Map` instances, make defensive copies before comparing or storing test events.

## 21. Java: Pure Reducer Guarding Against Stale Overwrites

Example for **full-state events** with monotonic versions and stable generations; do not copy verbatim for delta events.

~~~java
public enum ApplyKind {
    APPLIED,
    DUPLICATE_OR_STALE,
    REQUIRES_NEW_GENERATION,
    REJECTED_INVALID
}

public record Reduction(ApplyKind kind, OrderState state) {}

public final class OrderReducer {
    public Reduction reduce(OrderState current, OrderEvent event) {
        if (event.version() <= 0 || event.generation() <= 0) {
            return new Reduction(ApplyKind.REJECTED_INVALID, current);
        }

        if (current == null) {
            if (event.version() != 1) {
                return new Reduction(ApplyKind.REJECTED_INVALID, null);
            }
            return new Reduction(ApplyKind.APPLIED, stateOf(event));
        }

        if (!current.tenantId().equals(event.tenantId())
                || !current.orderId().equals(event.orderId())) {
            return new Reduction(ApplyKind.REJECTED_INVALID, current);
        }

        if (event.generation() < current.generation()) {
            return new Reduction(ApplyKind.DUPLICATE_OR_STALE, current);
        }
        if (event.generation() > current.generation()) {
            return new Reduction(
                    ApplyKind.REQUIRES_NEW_GENERATION, current
            );
        }
        if (event.version() <= current.appliedVersion()) {
            return new Reduction(ApplyKind.DUPLICATE_OR_STALE, current);
        }
        return new Reduction(ApplyKind.APPLIED, stateOf(event));
    }

    private OrderState stateOf(OrderEvent event) {
        boolean deleted = "DELETED".equals(event.status());
        return new OrderState(
                event.tenantId(), event.orderId(),
                event.generation(), event.version(),
                event.status(), deleted
        );
    }
}
~~~

### 21.1. Scope Limits of This Example

This code demonstrates a version gate only—it does not validate a full business state machine. Enforcing `CREATED→PAID→SHIPPED` requires dedicated rules.

### 21.2. Gaps

The reducer lets `v4` replace `v2` if the event contains valid full state. A `v4` delta requires `v3`; never apply a full-state reducer to delta arithmetic.

### 21.3. Equal Version Does Not Prove Duplicate

The reducer does not retain the `eventId`/`digest` of `appliedVersion`. A production projection/inbox needs that metadata to catch a different `eventId` claiming the same version.

### 21.4. Two-Worker Race

Two workers both reading `v2` can still write `v3` and `v4` out of order even if the pure reducer is correct. Persist via an atomic conditional update/transaction checking `currentVersion`.

## 22. Java JUnit: Repeated Events Must Leave Final State Unchanged

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class OrderReducerTest {
    private final OrderReducer reducer = new OrderReducer();

    private OrderEvent event(String id, long v, String status) {
        return new OrderEvent(
                id, "T17", "O101", 1L, v,
                Instant.parse("2026-11-14T08:00:00Z"),
                status, "digest-" + id
        );
    }

    @Test
    void repeatedFullStateEventDoesNotRegress() {
        OrderEvent created = event("e1", 1L, "CREATED");
        OrderEvent paid = event("e2", 2L, "PAID");

        OrderState s1 = reducer.reduce(null, created).state();
        OrderState s2 = reducer.reduce(s1, paid).state();
        Reduction duplicate = reducer.reduce(s2, paid);
        Reduction older = reducer.reduce(s2, created);

        assertEquals(ApplyKind.DUPLICATE_OR_STALE, duplicate.kind());
        assertEquals(ApplyKind.DUPLICATE_OR_STALE, older.kind());
        assertEquals(2L, duplicate.state().appliedVersion());
        assertEquals("PAID", older.state().status());
    }
}
~~~

### 22.1. Pure Function Tests Are Only the First Layer

Reducer tests do not prove atomic persistence, broker ACKs, external effects, or dedup ledger durability. Integration tests and fault injection are still required.

### 22.2. Add Same-Version Conflicting-Payload Cases

The pure reducer above folds conflicts into `DUPLICATE_OR_STALE`. A production consumer must check metadata to flag `VERSION_CONFLICT` when `eventId`/payload differs at the same version.

### 22.3. Never Use Wall Clock in Assertions

Fixed event times in fixtures keep tests reproducible. Clock-dependent logic needs a fake clock.

## 23. Java JUnit: Reordered Full-State Events

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class ReorderTest {
    @Test
    void applyingV3ThenV2MustNotRevert() {
        OrderReducer r = new OrderReducer();
        Instant t = Instant.parse("2026-11-14T08:00:00Z");
        OrderEvent v1 = new OrderEvent(
                "e1", "T17", "O101", 1, 1, t, "CREATED", "d1"
        );
        OrderEvent v3 = new OrderEvent(
                "e3", "T17", "O101", 1, 3, t, "SHIPPED", "d3"
        );
        OrderEvent v2 = new OrderEvent(
                "e2", "T17", "O101", 1, 2, t, "PAID", "d2"
        );

        OrderState s = r.reduce(null, v1).state();
        s = r.reduce(s, v3).state();
        Reduction stale = r.reduce(s, v2);

        assertEquals("SHIPPED", stale.state().status());
        assertEquals(3L, stale.state().appliedVersion());
        assertEquals(ApplyKind.DUPLICATE_OR_STALE, stale.kind());
    }
}
~~~

### 23.1. Does Not Prove Every Transition Under Every Schedule

This example holds **only if `v3` is a full-state event** and the domain permits the projection to skip `v2`. If events are transitions/deltas, `v3` must not apply before `v2`.

### 23.2. Use Parameterized Permutations

Generate all permutations of `e1`/`e2`/`e3` with bounded duplicates. For full-state snapshot events with matching initialization policies, final state must converge; for deltas, test buffer + drain behavior.

### 23.3. Assert Invariants at Every Intermediate Step

Verify `appliedVersion` never decreases between steps, not just at the final state. A transient regression can make API reads serve wrong data even if the end of the test looks right.

## 24. Java: Fake Clock for Late-Event Tests

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;

public final class FixedTestClock extends Clock {
    private final Instant time;
    private final ZoneId zone;

    public FixedTestClock(Instant time, ZoneId zone) {
        this.time = time;
        this.zone = zone;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new FixedTestClock(time, newZone);
    }

    @Override
    public Instant instant() {
        return time;
    }
}
~~~

### 24.1. You Can Use `Clock.fixed`

The JDK already ships `Clock.fixed(instant, zone)` for tests. The class above simply shows dependency injection; no need to reimplement it in every project.

### 24.2. Clocks Do Not Alter Event Time

A fake processing clock tests receipt deadlines, while event-time timestamps come from the event itself. Watermarks must be driven separately.

### 24.3. Test Exact Thresholds

If the cutoff is `10:10:00`, test arrivals at `10:09:59.999`, `10:10:00.000`, and `10:10:00.001` against inclusive/exclusive policy rules.

### 24.4. Do Not Sleep for Minutes to "Wait for Late"

Advance virtual clocks or test harness watermarks instead of making the test suite slow and flaky.

## 25. Java: Deterministic Delivery Schedule Driver

A conceptual harness:

~~~java
import java.util.List;

public final class ScheduledDelivery {
    public static OrderState replayFullStates(
            List<OrderEvent> schedule, OrderReducer reducer
    ) {
        OrderState state = null;
        for (OrderEvent event : schedule) {
            Reduction result = reducer.reduce(state, event);
            state = result.state();
        }
        return state;
    }
}
~~~

### 25.1. Do Not Equate In-Memory Replay with Distributed Commits

This harness is deterministic and great for testing the reducer, yet it does not test database races, connection resets, ACK loss, transaction atomicity, or inbox durability.

### 25.2. Event `v3` Arriving Before the Initialization Event

With the illustrative reducer, `v3` against `null` state returns `REJECTED_INVALID` rather than buffering. Production consumers need pending/re-fetch policies; the harness must assert the right decision rather than expecting every permutation to self-converge.

### 25.3. Inject Controlled Duplicates

Schedule `[e1,e2,e2,e3,e1]` tests idempotency; `[e1,e3,e2]` tests reordering; `[e2,e1,e3]` tests gaps and policies.

## 26. MongoDB: Unique Indexes to Prevent Duplicate Creates

Example idempotency collection:

~~~javascript
db.idempotency.createIndex(
  {tenantId: 1, operationType: 1, operationId: 1},
  {unique: true}
)
~~~

A `CreateOrder` command binds the key to the result instead of minting a random new order on retry.

### 26.1. Atomic Duplicate-Key Rejection

When two concurrent requests with the same key try to insert a claim, the unique index lets only one succeed. The loser gets a duplicate-key error and reads the existing claim/result. Distinguish duplicate-key errors from other DB errors.

### 26.2. When Claim and Order Live in Separate Collections

If inserting the claim succeeds and inserting the order fails, you have a dangling claim. When atomicity is required, use a MongoDB transaction supported by the deployment or a claim state/recovery workflow—never assume a unique index alone spans both writes.

### 26.3. `findOneAndUpdate` and Expected Version

A projection can update only when `appliedVersion < incomingVersion`, or use compare-and-set against the current version. The conditional predicate must execute inside **one atomic write**, never an app-side read followed by an unconditional write.

### 26.4. MongoDB Retryable Writes

Drivers support retryable writes within defined boundaries, yet these do not replace business idempotency across multi-step workflows or external payments/emails. Test post-commit timeouts at the application boundary.

### 26.5. Change Streams

Change streams and resume tokens help CDC consumers resume, yet consumers can still encounter replays or snapshot overlaps and must deduplicate via stable entity/event metadata. Never treat a resume token as a business operation ID.

### 26.6. Testing TTL Ledgers

MongoDB TTL indexes run on a background schedule, not at exact millisecond cutoffs. Test behavior against the logical dedup contract deadline rather than expecting physical document disappearance at the exact second.

## 27. MongoDB: Testing Two Concurrent Out-of-Order Updates

Current state:

~~~json
{"_id":"O101","status":"PAID","appliedVersion":2}
~~~

Two workers receive `v4` and `v3`.

### 27.1. Test Schedule

~~~text
W1 reads current v2; holds event v4.
W2 reads current v2; holds event v3.
W1 attempts atomic conditional update v4.
W2 attempts atomic conditional update v3.
Final should be v4 for full-state updates.
~~~

### 27.2. Filter and Update in One Statement

An update predicated on `appliedVersion < 4` prevents a race from overwriting a higher version. Observe `matchedCount`/`modifiedCount` and resulting state.

### 27.3. Equal-Version Payload Conflicts

If `v4'` carries a different status, verify the stored digest/eventId and flag a conflict. Never treat `matchedCount=0` alone as proof of a harmless duplicate.

### 27.4. Consequence of Read-Then-Save

If `W1` reads `v2`, `W2` reads `v2`, `W1` writes `v4`, and `W2` runs an unconditional `replaceOne` by `_id` writing `v3`, the final state wrongly ends at `v3`. Run this exact schedule to prove CAS is necessary.

### 27.5. Write Concern

Replication/failover tests must verify acknowledged durability under the chosen write concern. A write ACKed at a weak level can roll back under engine semantics; never claim cluster-wide durability from one thread succeeding.

## 28. DynamoDB: Conditional `PutItem` for Idempotency Claims

An item:

~~~text
PK=TENANT#T17#OP#op-101
requestDigest=...
status=PROCESSING
resultOrderId=O101
ttlEpochSeconds=...
~~~

Example condition expression:

~~~text
ConditionExpression: attribute_not_exists(PK)
~~~

### 28.1. One Winner

Two `PutItem` calls with the same `PK` and `attribute_not_exists(PK)`: only one creates the item; the other receives `ConditionalCheckFailedException` because the condition no longer holds.

### 28.2. Failures Are Not Always Retryable

`ConditionalCheckFailed` can be the normal outcome of a duplicate or stale request; do not retry blindly—read the existing claim and verify payload/owner.

### 28.3. TTL Is Cleanup, Not Exact Expiry

DynamoDB TTL deletion runs asynchronously; application code must check logical expiration and key-reuse policies rather than expecting TTL to delete items at the exact second.

### 28.4. `TransactWriteItems`

When the claim and order item fit within transaction limits, `TransactWriteItems` binds them within DynamoDB's ACID boundary. Understand limits and conflict behavior; a transaction's client request token has its own scope/window and does not replace a permanent operation ledger.

### 28.5. Updating Projections by Version

A `ConditionExpression` on `appliedVersion` stops stale `v3` from overwriting current `v4`; same version with different payload requires metadata conflict detection, optionally using return values or follow-up reads per protocol.

### 28.6. GSIs and Eventual Reads

A consumer checking idempotency against an eventually consistent GSI might miss a freshly written claim. Pick appropriate key lookups/consistency; conditions on the base item remain the enforcement mechanism for uniqueness.

## 29. DynamoDB: Testing Crash After Transaction and Before Response

~~~text
1. Client TransactWriteItems(op-101) commits.
2. Network drops response.
3. Client retries with same business operation ID.
4. App detects duplicate claim and reads stored result.
5. Exactly one order and one payment intent exist.
~~~

### 29.1. SDK Retries

The SDK automatically retries certain transient errors per policy, yet the app must bound attempt counts, timeouts, and unknown-outcome handling. Never equate an HTTP timeout with transaction cancellation.

### 29.2. Conditional Conflicts Are Not Data Corruption

A duplicate may trigger a conditional write failure by design. Alert on anomalies/bursts and classify properly rather than paging on every conditional failure as downtime.

### 29.3. Transaction Token Windows

If relying on finite-retention request tokens, test retries occurring past the window and after restores; business keys need independent policies.

### 29.4. Interactions with TTL

Test the same `operationId` before TTL, at exact logical expiry, and after physical cleanup; document when keys may be reused.

## 30. Cassandra/ScyllaDB: LWT and Conditional State Transitions

In Cassandra, a statement like:

~~~sql
INSERT INTO processed_events (
    consumer_name, event_id, processed_at
) VALUES (?, ?, ?) IF NOT EXISTS;
~~~

can use lightweight transactions (LWT) where supported to prevent duplicate event claims. Use carefully since LWT carries latency, cost, and availability tradeoffs.

### 30.1. LWT Does Not Automatically Span External Tables

Inserting an inbox claim via LWT and updating another table in a separate write still leaves a crash gap. Architect effect boundaries and recovery carefully.

### 30.2. Timestamp-Based Last-Write-Wins Differs from Business Version

Cassandra writes carry cell timestamps for conflict resolution. An older event processed later can win if its write timestamp is newer, even with a lower business version. Never rely on physical LWW to preserve source order.

### 30.3. Tombstones

Deletes in Cassandra write storage tombstones. Compaction, repair, `gc_grace_seconds`, and replica outages interact subtly with data resurrection; application-level version/tombstone policies are still needed for business event replay.

### 30.4. Client Retries May Be Unsafe for Counter Operations

A counter increment can execute twice if a client times out and retries without an idempotency guard. Model counters from unique events or ledgers/aggregations when exact business effects are required.

### 30.5. Test Consistency Levels

Test under deployed CLs (e.g., `LOCAL_QUORUM`), node outages, and write timeouts; never assume every CL immediately sees the exact same state.

### 30.6. ScyllaDB Version Semantics

ScyllaDB LWT/conditional behavior and tooling depend on version and managed offering. Verify exact feature support before relying on specific commands in real environments.

## 31. Redis: `SET NX` and Atomic Scripts

Short-lived dedup example:

~~~text
SET processed:consumer-A:e1 1 NX EX 3600
~~~

`NX` creates the key only if absent, and `EX` sets a TTL. This works as a 1-hour idempotency claim **if Redis persistence and failure semantics fit the risk**, though it does not automatically guarantee permanent exactly-once processing.

### 31.1. Claim-Before-Effect Gap

If Redis `SET NX` succeeds and the worker crashes before applying the effect, retries see the key and skip the effect. Use `PROCESSING`/`SUCCEEDED` states, leases/recovery, and idempotent effects.

### 31.2. Redis Persistence and Failover

An acknowledged claim may not survive failover depending on persistence and replication settings. If the claim disappears on failover, duplicates slip through.

### 31.3. Lua/Script Atomics

Redis Lua or Redis Functions can check versions and update state atomically within script scope, yet a script cannot form a transaction with an external payment provider. In Redis Cluster, multi-key scripts are constrained by hash slots.

### 31.4. Too-Short TTLs

A broker replay 48 hours later against a 1-hour dedup key TTL will look brand new. For non-repeatable effects, use a persistent ledger with adequate retention.

### 31.5. Redis Stream Consumer Groups

Pending entries, reclaims, ACKs, and redeliveries can produce duplicates; process idempotently before or atomically with ACKs per a crash-safe contract, and test worker crashes at every point.

### 31.6. `INCR` Is Not Idempotent

Incrementing a counter once differs from incrementing twice. Never retry `INCR` after a timeout without an `operationId`-keyed protocol preventing double increments.

## 32. Elasticsearch/OpenSearch: Reordered Events Regress the Index

A search projection receives:

~~~text
ProductUpdated(P1, price=200, version=9)
ProductUpdated(P1, price=100, version=8)  // late arrival
~~~

If the indexer uses last-arrival-wins, search returns price `100` instead of `200`.

### 32.1. External Versioning

Some search engines/APIs support external versioning/concurrency control within defined limits. Key index writes on source version, `seq_no`/`primary_term`, or equivalent update protocols; never conflate internal search versions with domain versions.

### 32.2. Eventual Index Refresh

An acknowledged index write is not immediately visible to queries before refresh. Test with refresh semantics rather than assuming an event was lost from an immediate search.

### 32.3. Deletes and Late Updates

A `v10` delete followed by a late `v8` update can resurrect a document unless durable tombstones/version gates block it. Test across index rollovers and rebuilds too.

### 32.4. Reindex Replays

Building a new index from a snapshot and replaying overlapping CDC requires idempotent versioned writes. Test repeated backfill rows and concurrent updates.

### 32.5. Semantic Correctness

Compare source of truth vs. search index after convergence watermarks. Search scoring/analyzers may legitimately vary, yet indexed business fields and versions must never regress.

## 33. CDC, Outbox, and Partition Migration

~~~text
Source NoSQL --> Outbox/CDC --> Broker --> Projection B
      |                             |
      +---------- Backfill ---------+
~~~

### 33.1. Snapshot Overlap

Backfill reads Order `O101` at `v5`, CDC applies `v7` to `B`, and backfill writes `v5` late. Without a version guard, `B` regresses.

### 33.2. CDC Start Position

If backfill snapshots at `t0` while CDC starts at `t1 > t0`, writes between `t0` and `t1` disappear. Test checkpoint capture and replay from the snapshot boundary.

### 33.3. CDC Duplicates

Resume tokens or offsets can redeliver batches of events. Consumer inboxes and version guards must block duplicates without repeating side effects on reprocessing.

### 33.4. Shard/Partition Rebalances

Routing shifts can briefly expose an entity to two owners during migration. Generations/fencing and stable event versions protect invariants; test dual-owner races explicitly.

### 33.5. End-to-End Reconciliation

Never count only consumed events; compare source counts, hashes, and business invariants against projections per partition and committed checkpoint.

## 34. Restore and Replay: Old Events Returning Weeks Later

A system restores a projection from last week's backup, then replays the event archive up to the present.

### 34.1. Restores Can Lose Inbox History

If the inbox ledger does not match the business state's point in time, previously executed effects can replay as if new.

### 34.2. External Effects Do Not Roll Back with the Database

Captured payments and sent emails remain external facts. Consumer replays must suppress side effects or reconcile with providers—never re-fire live webhooks just because an event reappeared.

### 34.3. Version Epochs After Restore

If sequences reset, old events can look newer; preserve generations/epochs/fencing and source authority.

### 34.4. Late Events Exceeding TTL

Restores/replays often span longer than normal dedup TTLs. Define explicit replay modes or persistent dedup registries instead of short-lived cache keys.

### 34.5. Checkpointed Replays

Track source offsets/checkpoints, last applied versions, and corruption/gap metrics so replays resume idempotently after restarts.

## 35. Active-Active Multi-Region and Conflicts Unsolvable by Arrival Order

Region A writes `status=APPROVED` while Region B writes `status=CANCELLED` nearly simultaneously.

### 35.1. Version Collisions

If both regions increment a local integer to `8`, both claim `v8` with different payloads. You cannot treat "last event to arrive wins" as business truth without an explicit conflict policy.

### 35.2. Ownership/Fencing

Assigning a primary owner/epoch per entity rejects writes from a stale owner after failover. Test an old owner resuming late writes after losing its lease.

### 35.3. Causal Metadata

Lamport/vector clocks identify causal order or concurrent updates; they do not decide the business winner automatically. You need a domain-specific resolver.

### 35.4. CRDTs Where Appropriate

Set unions or counters designed as CRDTs converge under reordering and duplicates per their semantics; never force CRDTs arbitrarily onto payments, ownership transfers, or constrained order states.

### 35.5. Split-Brain Tests

Sever links between regions, accept writes on both sides, and heal. Assert safety and conflict resolution per policy rather than assuming eventual equality suffices.

## 36. Test Matrix: Duplicates, Reordering, Late Events, and ACK Faults

| Case | Injection | Oracle to Verify |
|---|---|---|
| D1 | Same HTTP command twice sequentially | Same result/operation ID |
| D2 | Same command 100 times concurrently | At most one business effect |
| D3 | Lost ACK after DB commit | Retry creates no second record |
| D4 | Same `eventId` 10 times | At most one semantic effect |
| D5 | Same `eventId`, different payload | `VERSION`/`DEDUP CONFLICT` |
| R1 | `v3` arrives before `v2` | No regression / proper gap policy |
| R2 | `v2` finishes after `v3` | Conditional write blocks stale overwrite |
| R3 | Two producers emit same version | Conflict detected |
| R4 | Backfill `v5` arrives after CDC `v9` | `B` stays at `v9` |
| L1 | Event right at window boundary | Window `[start,end)` accurate |
| L2 | Late event within grace | Proper correction/retraction |
| L3 | Late event past grace | DLQ/late stream/explicit policy |
| L4 | Stale upsert after delete | Tombstone prevents resurrection |
| F1 | Crash after inbox claim | Effect not lost permanently |
| F2 | Crash after side effect before ACK | Effect not repeated |
| F3 | Redis dedup key expires/restarts | Retention contract verified |
| F4 | Failover/owner epoch changes | Old worker cannot write stale state |
| P1 | Retry storm + overload | Bounded concurrency/queues |
| P2 | Consumer lag of several hours | Recovery, TTL, backlogs safe |

### 36.1. Inject Faults by Phase

Place faults before commit, after-commit/before-ACK, after-effect/before-inbox-complete, before-broker-ACK, and during rebalance. One generic network timeout test cannot cover all of them.

### 36.2. Test Permanent Message Loss

Under at-least-once, never assume every missing event arrives before deadline if a source/broker fails or retention expires. Create an unrecoverable gap to verify DLQ/rebuild runbooks.

### 36.3. Test Corrupt Data

Same `eventId` with different payload or invalid schema must never be silently dropped just to "keep throughput up"; quarantine and alert.

## 37. Deterministic Tests Before Random Chaos

~~~text
Schedule A: e1, e1, e2, e3
Schedule B: e1, e3, e2, e2
Schedule C: e2, e1, e3
Schedule D: e3, e2, e1
Schedule E: e1, delete(v4), stale update(v2)
~~~

### 37.1. Fixed Schedules

Bind each schedule to expected behavior under full-state or delta semantics. Use fixed seeds, fake clocks, and controlled executors for reproducibility.

### 37.2. Exhaustive Permutations for Small `n`

With three events and bounded duplicate counts, many schedules can be tested exhaustively. For larger `n`, permutations explode; use property-based generators or selective model checking.

### 37.3. Seeded Random Tests

Record random seeds, generated schedule IDs, injected fault points, and engine/test versions. Non-reproducible race failures are hard to fix.

### 37.4. Shrinking

When a property test finds a failing 200-event schedule, shrink it to the minimal failing sequence such as `[v2,v3,duplicate v2]` for easy debugging.

### 37.5. Independent Oracles

Test oracles should rely on a simple specification model and invariants—never copy the production reducer verbatim so both fail identically on the same bug.

## 38. Property-Based Tests for Essential Invariants

~~~text
P1: insert duplicate delivery -> no extra business effect.
P2: shuffle independent full-state events -> max version wins.
P3: append any stale version -> state must not regress.
P4: tombstone vN then event v<N -> no resurrect.
P5: crash at any supported point -> no double external effect.
P6: gap resolved and retries stop -> projection converges.
~~~

### 38.1. Preconditions

`P2` holds for self-contained full-state events within the same generation. For deltas, arbitrary shuffling must buffer or rebuild rather than applying immediately.

### 38.2. Payload-Bound Idempotency

Hold `operationId` constant and mutate payload to assert rejection; never treat every request with the same key as a valid duplicate.

### 38.3. Tombstone Retention

Advance the fake clock before TTL, right at TTL, and past TTL, then emit stale events. If policy stops protecting after TTL, document the limitation and monitor replay windows.

### 38.4. Liveness

Once gaps are filled and workers/sources recover, pending buffers must drain within the defined deadline. Do not prove zero bad writes while overlooking a permanently wedged consumer.

## 39. Concurrency Test: Two Workers on the Same Key

~~~text
Worker A read version=5
Worker B read version=5
Barrier releases both
A tries to apply version=6
B tries to apply version=7
~~~

With unconditional replaces, final state could land on `v6`. With a database conditional gate, final state never regresses per policy.

### 39.1. Deliberate Barriers

Synchronize both workers right before their conditional writes using `CountDownLatch` or `Phaser` rather than `Thread.sleep`. Repeat many times and inspect applied versions.

### 39.2. Include Real Databases

Mock repositories do not mirror transaction isolation, network timeouts, or failover. Combine pure reducer unit tests with real-engine integration tests for core guarantees.

### 39.3. Intermediate States

After every committed write, read with matching consistency to confirm versions never regress. Distinguish legitimate replication lag on eventual replicas.

### 39.4. Fencing Tokens

An old worker past lease expiration must be blocked from writing. Store epoch/owner in the conditional predicate, and test an old worker resuming after a new owner commits.

## 40. Fault Injection Must Have Scope and Stop Conditions

A test plan specifies:

- Isolated/staging environment or approved controlled experiment.
- Faulted component: client, DB, network proxy, broker, worker.
- Injection points before/after commit/ACK.
- Duration, max QPS, max outstanding tasks.
- Expected invariants and monitoring.
- Kill switch, stop conditions, recovery owner.
- Test data cleanup and PII protection.

### 40.1. Never Test with Real Payments

Double-charge tests use sandbox providers/fixtures—never capture real customer payments to test bugs.

### 40.2. Test Recovery Too

After clearing network/broker faults, verify pending queues/lag drop, no retry storm occurs, final state converges, and zero duplicate effects exist.

### 40.3. Crashes Differ from Exceptions

Catching an exception does not simulate a process kill mid-commit. Use process termination/container restarts, network proxies, and real DB boundaries in integration/chaos tests.

### 40.4. Independent Evidence

Write checkpoints/audits to durable storage for post-crash verification; if the metrics recorder dies with the process, authoritative DB/provider evidence remains intact.

## 41. Load Tests: Duplicates and Retry Amplification

Suppose 10,000 logical operations/second experience a 20% timeout rate, each retrying once:

\[
\mathrm{AttemptRate}=10{,}000 + 0.2\times10{,}000 = 12{,}000/s.
\]

This `1.2×` amplification holds only when each timed-out operation performs **one** extra retry. Multi-layer or multi-attempt retries overload systems much faster.

### 41.1. Measure More Than Accepted QPS

Track logical operations, physical attempts, duplicate claims, conditional conflicts, broker redeliveries, and external effects. 12,000 attempts must not create 12,000 orders when only 10,000 commands were issued.

### 41.2. Retry Storms

Transient failures causing synchronized client retries can push an overloaded DB over the edge. Apply exponential backoff + jitter, max attempts, deadlines, rate limits, and retry budgets.

### 41.3. Multi-Layer Retries

Gateways, HTTP clients, SDKs, and worker frameworks may all retry. Three layers at 3 attempts each can multiply a single operation many times in worst cases; inventory total end-to-end calls.

### 41.4. Conditional Failures Are Not Always Retryable

`ConditionalCheckFailed` caused by duplicates or stale writes is a logical outcome to handle, not something to retry endlessly like throttling or network errors.

### 41.5. Dedup Stores Under Load

Unique constraints, conditional claims, and LWTs can become hot-partition or lock bottlenecks. Measure p99 and contention when many retries target the same `operationId`.

## 42. Hot Keys Differ from Distributed Keys

100,000 events/s across 100,000 distinct `orderId`s behaves completely differently from 100,000 events/s on `O101`.

### 42.1. Hot Entities

Key-level serial processing can build deep queues on `O101`. Enforce per-entity backpressure, fair scheduling, and gap timeouts.

### 42.2. Duplicate Storms

If 1,000 clients retry `op-101`, produce one winner and a stable result—never 1,000 orders or 1,000 heavy transactions/sec indefinitely.

### 42.3. Many-Key Fairness

Keep throughput flowing for `O102`/`O103` when `O101` hits a poison event or gap. Never let one key starve all worker slots.

### 42.4. Broker Lag and Retention

Consumer lag approaching event-log retention expiry can make gaps unrecoverable. Monitor time-to-expiry and trigger recovery early.

### 42.5. Pending Buffer Sizes

Cap pending events per key and globally by count, bytes, and age; once breached, switch to a recovery path instead of OOMing.

## 43. Batch Delivery and Partial Success

A batch `e1,e2,e3` is sent; `e1`/`e2` commit and the client times out. Retrying the whole batch can re-execute `e1`/`e2`.

### 43.1. Batches Are Not Atomic by Default

NoSQL batch APIs optimize transport without necessarily guaranteeing atomicity across all items/partitions. Check per-engine contracts and per-item responses.

### 43.2. Per-Event Dedup

Never deduplicate solely by `batchId` when partial success is possible. Store stable `eventId`/item `operationId`s to reprocess only undetermined items.

### 43.3. Batch Splits Reorder Items

Splitting a batch across partitions/requests can complete items out of source order. Key-level version gates remain necessary.

### 43.4. Retrying with Unknown Outcomes

Reconcile committed items by stable IDs before replaying side-effecting items; never equate HTTP call count with business outcome count.

## 44. Consistency Level Governs the Test Oracle

### 44.1. An Eventual Read Missing a Write Does Not Prove Loss

A replica may sit at `v7` while the source committed `v8`. Tests must honor the consistency contract and convergence deadline rather than failing immediately.

### 44.2. Safety at the Write Authority

Unique constraints, conditional writes, and LWTs must be evaluated via commit semantics and authoritative outcomes. A stale read does not prove a condition failed.

### 44.3. Do Not Assume Linearizability

If the engine is configured for eventual or quorum consistency, tests must not demand a stronger total order than promised.

### 44.4. Temporal Properties

Safety: never double-charge. Liveness: within 30s after network recovery, projection catches up to checkpoint `N`. Both assertions have distinct time semantics.

### 44.5. Quorum Does Not Fix Business Event Ordering

Quorum ACKs strengthen durability/consistency guarantees, yet do not automatically make operations idempotent or make `v3` apply safely when `v2` is missing.

## 45. Side Effects Outside NoSQL

~~~text
OrderPaid event
  -> update MongoDB order
  -> send email
  -> call loyalty provider
  -> emit analytics event
~~~

### 45.1. One Duplicate Event Can Trigger Multiple Effects

The MongoDB update may be idempotent while loyalty points are added twice and emails are sent twice. Test every external boundary.

### 45.2. Outbox for Outbound Messages

Persist outbound events alongside the business mutation and dispatch retryably. Downstream consumers still need stable `eventId`s and deduplication.

### 45.3. External Provider Idempotency

Pass a stable business operation ID where providers support it rather than minting a fresh key per retry; verify scope/window limits and reconcile `UNKNOWN`s.

### 45.4. Notification Intents

A durable notification intent with status, retries, and a dedup key prevents duplicate sends within contract bounds; provider timeouts still leave unknown outcomes requiring resolution.

### 45.5. Test Counts

Use a sandbox provider/spy keyed by stable IDs; assert at most one effect across duplicate, reorder, and crash schedules.

## 46. Metrics for Diagnosing Anomalies

| Category | Suggested Metric | Meaning |
|---|---|---|
| Logical calls | `logical_operations_total` | Operations excluding retries |
| Attempts | `request_attempts_total` | Physical attempts |
| Retries | `retry_attempts_total{reason}` | Retry volume and reasons |
| Dedup | `duplicate_claims_total` | Claims detected as duplicates |
| Conflicts | `idempotency_payload_conflicts_total` | Same key with different payload |
| Consumer | `duplicate_events_total{consumer}` | Duplicate event deliveries |
| Reorder | `stale_events_rejected_total` | Old events blocked |
| Gaps | `sequence_gap_detected_total` | Missing versions |
| Pending | `pending_gap_events` | Gap buffer depth |
| Lateness | `event_lateness_seconds` | Delay from `eventTime` to processing |
| Windows | `late_events_total{policy}` | Late events dropped/corrected |
| Tombstones | `resurrection_blocked_total` | Stale updates blocked post-delete |
| Outcomes | `unknown_outcome_total` | Undetermined commit results |
| External | `business_effects_total{type}` | Actual effects per stable key |
| DLQ | `poison_events_total` | Invalid events quarantined without infinite retries |

Metric names are application-instrumented examples, not product defaults.

### 46.1. Never Attach `eventId`/`orderId` as Labels

High-cardinality labels exhaust memory and risk leaking PII. Use query class, consumer, error category, deployment version, and scope buckets; store raw IDs only in controlled evidence stores.

### 46.2. Keep Denominators Explicit

`DuplicateRate = duplicate deliveries / total delivery attempts` differs from duplicate business effect rate. Never mix the two denominators.

### 46.3. Track Age, Not Just Depth

A pending queue of 10 items stuck for 2 days is far more dangerous than 10,000 items that arrived in the last second. Track `oldest_pending_age` and `max_gap_age`.

### 46.4. Lateness Histograms

Measure p50/p95/p99 event lateness, late-after-grace share, and DLQ trends per source instead of sizing allowed lateness from averages.

### 46.5. Measure Business Ground Truth

Seeing dedup cache hits climb does not prove "zero double charges." Audit effect IDs and reconcile with authoritative external services.

## 47. Alert Thresholds and Cutover Gates

An experiment passes only when:

- Zero business invariant violations occur across the test workload.
- Atomic claim/conditional guards hold under concurrency.
- Duplicate suppression holds across the full promised retry/replay horizon.
- `appliedVersion` never regresses and tombstones never resurrect.
- Gap/late-event classifications work; DLQs have owners and runbooks.
- Liveness is measured post-fault recovery.
- Retry amplification and backlogs stay within budget.
- Business p95/p99 latency and error rates stay within SLOs.
- External side-effect counts match operation IDs.
- Replays from backups/checkpoints produce acceptable state.

### 47.1. 99.99% Success Does Not Excuse One Double-Charge

Domain severity outweighs average error rates. One double payment can be a stop-the-line defect regardless of attractive throughput numbers.

### 47.2. Never Treat "No Bugs Seen" as an Absolute Guarantee

Document test coverage, fault matrices, seeds, scale, engine versions, and limitations. A property test of `n` samples does not prove every possible schedule was covered.

### 47.3. Maintain Rollback and Kill Switches

If a production canary test spikes latency or triggers unexpected effects, you need a fast way to halt injection and reconcile in-flight operations.

## 48. Runbook: Retry Storm After Timeouts

### Step 1 — Diagnose the Pattern

Measure logical QPS, physical attempts, retry reasons, DB throttling, conditional conflicts, p99, and idempotency claims.

### Step 2 — Relieve Pressure

Lower concurrency/retry budgets, add jitter, halt retries on non-retryable conflicts, and shield the authoritative store from overload.

### Step 3 — Verify Outcomes

Separate failed-before-send, failed-before-commit, committed-but-ACK-lost, and `UNKNOWN`. Never replay external effects prior to reconciliation.

### Step 4 — Inspect the Claim Ledger

Check for stale `PROCESSING` claims, duplicate payload conflicts, TTL expirations, hot keys, and version collisions.

### Step 5 — Recover

Route unknown operations through an idempotent/fenced reconciliation worker rather than resetting the entire ledger.

### Step 6 — Root-Cause Analysis

Were client timeouts too tight, SDK retries stacked, latency spiking, networks failing, or the DB overloaded? Capture evidence to refine retry policies and test matrices.

## 49. Runbook: Projection Regressed After Reordering

### Step 1 — Scope the Impact

Which entities saw `appliedVersion` drop, in which keyspaces/tables, and starting from which deployment/version?

### Step 2 — Halt the Faulty Writer

Pause consumers or enforce conditional version gates on writes; stop blind replays that worsen corruption.

### Step 3 — Reconstruct the Timeline

Cross-check source version sequences, `eventId`s, broker offsets, completion orders, backfill checkpoints, and actual DB mutations.

### Step 4 — Classify the Cause

Last-arrival-wins bug, read-then-write race, same-version conflict, missing tombstone, generation reset, or CDC/backfill overlap?

### Step 5 — Controlled Repair

Rebuild projections from the authoritative source at a checkpoint or run version-aware repairs; never let read comparators mutate state inline on production read paths.

### Step 6 — Verify

Reconcile counts, hashes, business states, version monotonicity, and zero duplicate external effects; add the failing schedule as a regression test.

## 50. Runbook: Late Events Exceeding Allowed Lateness

### Step 1 — Do Not Drop Silently

Record category, source/partition, `eventTime`, arrival delay, and protected event reference; route to a late stream/DLQ per policy.

### Step 2 — Assess Business Impact

Is this non-critical telemetry or revenue/ledger data that must be exact? Decide on correction, recomputation, or compensation with the owner.

### Step 3 — Inspect Upstream

Clock skew, offline clients, queue backlogs, cross-region networks, stuck consumers, or misconfigured watermarks?

### Step 4 — Fix with Version/Revision

If recomputing windows, publish a corrected aggregate revision and prevent duplicate corrections. If rejected past cutoff, retain an audit trail.

### Step 5 — Tune Thresholds

Use lateness distributions and business deadlines to size allowed lateness instead of widening windows endlessly to hide pipeline lag.

## 51. Exercise 1 — Retry After Commit with Lost ACK

A user sends `POST /orders` with `operationId=op-101`. MongoDB commits order `O101`, the network drops the response, and the Java HTTP client retries.

1. Why can you not assume the first attempt failed to commit?
2. If the code generates a fresh UUID as `orderId` each time, what can happen?
3. Design a unique idempotency claim keyed by `tenantId+operationType+operationId`.
4. What should a retry return if the first attempt is still `PROCESSING`?
5. What prevents a crash gap between the claim and order creation?
6. If the retry has a different payload with the same key, what should the response be?
7. Should fault injection sit before or after DB commit to catch the riskiest bug?

## 52. Exercise 2 — Same Request Sent 100 Times Concurrently

A load generator fires 100 HTTP `POST`s with the same idempotency key simultaneously at a barrier.

1. Write invariants for order count and `resultOrderId`.
2. How does a two-step check-then-insert race fail here?
3. How do unique indexes or conditional `PutItem` select one winner?
4. When 99 requests hit duplicate-key errors, should they retry creating or read the existing result?
5. How do you measure physical attempts separately from logical operations?
6. If the first winner crashes after claiming and before creating, how does the system recover?
7. Would running 100 sequential requests expose this race completely?

## 53. Exercise 3 — Reusing an Idempotency Key with a Different Payload

~~~text
Request 1:
  operationId=op-101
  tenantId=T17
  amountMinor=50000

Request 2:
  operationId=op-101
  tenantId=T17
  amountMinor=90000
~~~

1. Are these two requests valid duplicates?
2. Which normalized fields should bind to the operation key?
3. How do you store `payloadDigest` without logging raw payment data?
4. If a user changes `tenantId=T18` while keeping the same key, how do you prevent returning `T17`'s result?
5. If the idempotency record expires after a 24-hour TTL, what happens on a retry at hour 25?
6. Propose a retention policy for a charge operation with long-lived consequences.

## 54. Exercise 4 — Duplicate Events in a Consumer

A broker delivers `eventId=e-paid` to the billing consumer three times after the first ACK drops:

~~~text
Delivery e-paid #1 -> effect success -> ACK lost
Delivery e-paid #2 -> consumer restart
Delivery e-paid #3 -> retry topic
~~~

1. Which fields belong in the inbox key?
2. Why does writing the inbox processed marker **after** payment capture still leave a crash gap?
3. Why does writing it **before** payment capture also leave a gap?
4. From which business identifier should the provider idempotency key be derived?
5. Should a separate search consumer still be allowed to process `e-paid`?
6. What data proves the business effect count is at most one?

## 55. Exercise 5 — Out-of-Order Full-State Events

Source commits:

~~~text
e1(v1) status=CREATED
e2(v2) status=PAID
e3(v3) status=SHIPPED
~~~

Consumer receives: `[e1,e3,e2,e2,e1]`.

1. If events carry full state, how does a version gate handle this?
2. What must the final state and version be?
3. Which deliveries are classified as stale or duplicate?
4. If `e3` were a delta `"increment shipmentCount"`, could it apply right after `e1`?
5. Why is using processing timestamps as versions unreliable?
6. Write a JUnit test verifying intermediate `appliedVersion` never regresses.

## 56. Exercise 6 — Two Workers Race and Write Out of Order

Two workers both read projection `v5`:

~~~text
W1 handles e6(version=6).
W2 handles e7(version=7).
W2 writes v7 first.
W1 writes v6 later.
~~~

1. With unconditional `replaceOne`/updates, how can final state go wrong?
2. Design a MongoDB conditional filter or DynamoDB `ConditionExpression` blocking `v6` from overwriting `v7`.
3. Why is a correct pure reducer alone not enough?
4. How do you use `CountDownLatch`/`Phaser` to make this race deterministic?
5. Select an appropriate consistency level/read preference to assert committed state.
6. When `v7` is already committed, what outcome should `W1` log?

## 57. Exercise 7 — A Missing Sequence Number

A consumer uses delta events applying `v1→v2→v3`. Currently at `v1`, it receives `v3` first while `v2` sits in a retry topic.

1. May `v3` apply immediately?
2. Design a per-entity/version pending buffer with max size and TTL.
3. Once `v2` arrives, in what order should the consumer drain pending events?
4. If `v2` never arrives, what is the recovery action?
5. When `v3` is redelivered three times, how should the pending store deduplicate?
6. Why is it dangerous for one entity's gap to stall a single global queue?
7. Propose metrics for `oldest_gap_age` and `pending_count`.

## 58. Exercise 8 — Tombstones and Stale Events

~~~text
v5 ProductUpdated(P1)
v6 ProductDeleted(P1)
v4 ProductUpdated(P1) arrives late
~~~

1. If the projection simply deletes the document at `v6`, what bug can `v4` trigger?
2. Which metadata should an application-level tombstone retain?
3. How must tombstone TTL relate to broker retention and replay horizons?
4. If `P1` is validly recreated, how is a new `generation`/epoch used?
5. How do Cassandra storage tombstones differ from business-projection tombstones?
6. Design a test sending late `v4` both after delete and after advancing a fake clock.

## 59. Exercise 9 — Late Events Within a Window

Window `[09:00,09:10)`, allowed lateness 5 minutes:

~~~text
e1 eventTime=09:01, arrival=09:02, amount=100
e2 eventTime=09:04, arrival=09:05, amount=200
e3 eventTime=09:03, arrival=09:12, amount=300
~~~

1. Which window does `e3` belong to by event time?
2. If the watermark advances per engine policy and `e3` is still within allowed lateness, what is the corrected aggregate?
3. If `e3` arrives past grace, what policies exist besides silent dropping?
4. If correction `e3` redelivers, how do you avoid adding `300` twice?
5. Why would processing-time windows corrupt this report?
6. Design boundary tests at `09:09:59.999` and `09:10:00`.

## 60. Exercise 10 — Source Event Time vs. Processing Time

An offline device records `eventTime=10:00` and delivers it to the server at `15:00`. Device clocks can drift by 20 minutes.

1. Is `eventTime` strictly trustworthy?
2. Design `ingestTime`, `sourceClockQuality`, or timestamp-authority metadata.
3. How do you configure allowed lateness per device/offline cohort?
4. For real-time fraud detection, how might late-event compensation differ from historical reporting?
5. Why does arrival order not define causal order?
6. How should lateness histogram metrics be grouped without leaking device IDs?

## 61. Exercise 11 — MongoDB Unique Indexes and Transaction Boundaries

An application has `idempotency` and `orders` collections. Two concurrent `POST`s share the same `operationId`.

1. Create a unique index on `tenantId+operationType+operationId`.
2. If the claim inserts first and the process crashes before creating the order, what state remains?
3. If the order creates first and the claim insert fails, what happens?
4. Design a MongoDB transaction or appropriate state machine + reconciler.
5. Inject ACK loss after commit and verify a stable result.
6. If `mongodump`/restore rolls back past some claims, what must you reconcile?
7. Why do driver retryable writes not replace a business `operationId`?

## 62. Exercise 12 — DynamoDB Conditional Claims and TTL

A DynamoDB `Idempotency` table has `PK=tenant#operationId`, `status`, and `expiresAt`.

1. Write a `ConditionExpression` creating the claim only when the key does not exist.
2. What do two competing `PutItem` calls return?
3. Distinguish `ConditionalCheckFailedException` from duplicates versus throttling errors.
4. If an item is logically expired while async TTL cleanup hasn't deleted it yet, how must the app handle it?
5. If `TransactWriteItems` binds the claim and order item, what business boundaries remain outside the transaction?
6. Test requests 1 ms before expiry, at exact expiry, and after expiry.
7. Why does an eventually consistent GSI lookup not replace an atomic condition on the base key?

## 63. Exercise 13 — Cassandra/ScyllaDB LWT and Counters

A CQL consumer uses `INSERT IF NOT EXISTS` to claim `eventId`, then updates a counter.

1. What duplication does LWT block?
2. If the counter update executes and the process crashes before ACK, what can a retry produce?
3. If the LWT claim succeeds before the counter updates and the process crashes, how do you recover?
4. Why is incrementing a counter twice not idempotent even though addition is commutative?
5. Does physical-timestamp last-write-wins stop stale business versions?
6. Write tests with duplicates, retries, and node outages at your real CL.
7. Why can you not treat a multi-partition batch as a system-wide transaction?

## 64. Exercise 14 — Redis `SET NX` and Stream Redelivery

A Redis worker calls `SET processed:e1 1 NX EX 3600` before running an effect, then ACKs a Redis Stream entry.

1. If it crashes after `SET NX` and before the effect, can the event's effect be lost?
2. If it crashes after the effect and before the ACK, what issue does redelivery cause?
3. If a Redis failover loses `processed:e1`, how are duplicates handled?
4. When the broker redelivers `e1` 2 hours later, does a 1-hour TTL still protect it?
5. Design `PROCESSING`/`SUCCEEDED` leases and reconciliation.
6. Even using Lua for atomic claim + state updates in Redis, what remains non-atomic with external APIs?
7. Test pending-entry reclamation across multiple concurrent workers.

## 65. Exercise 15 — Document Resurrection in a Search Projection

Events arriving at an indexer:

~~~text
ProductUpdated(P1, v8)
ProductDeleted(P1, v10)
ProductUpdated(P1, v9)  // late
~~~

1. If the indexer uses last-arrival-wins, how does search state break?
2. How should business `sourceVersion` and tombstones be stored?
3. Does a search engine's internal `_version` always equal `sourceVersion`?
4. During index rollovers or reindexing, what metadata must be copied/replayed?
5. How do you distinguish index refresh lag from a lost update?
6. Write tests querying after convergence and testing duplicate `v9`.

## 66. Exercise 16 — CDC + Backfill Collisions

Projection `B` is backfilled from a snapshot of `O101` at `v5`. Before the backfill writes, CDC updates `B` to `v7`.

1. With unconditional writes, what wrong final version can occur?
2. Which field must a version-aware conditional apply check?
3. If the CDC stream has a gap between the snapshot checkpoint and its start offset, what is the risk?
4. When a consumer restarts from an older checkpoint and replays events, how should it handle them?
5. Test backfill `e5` arriving after CDC `e7`.
6. Which watermark/consistency must source-vs-`B` reconciliation use?
7. Why is comparing equal record counts insufficient?

## 67. Exercise 17 — Leases/Fencing Across Two Owners

Worker A holds lease `epoch=12` for tenant `T17`. A is partitioned; worker B gets lease `epoch=13` and processes `v8`. A recovers and attempts to write `v7`.

1. Does checking lease TTL only in A's memory stop the old owner?
2. How must the fencing token/epoch appear in conditional writes?
3. If A retries an old payment command, how do reconciliation and provider idempotency protect it?
4. Write a test injecting a network partition and resuming at that exact point.
5. If both B and A hold valid access tokens, is IAM alone enough to establish active ownership?
6. Which metrics detect stale owner attempts?

## 68. Exercise 18 — Retry Amplification and Load Budgets

A system receives 8,000 logical operations/s. 25% of requests time out, and each of those retries up to two more times.

1. Calculate the physical attempt rate if all 25% perform both retries.
2. Calculate the amplification factor.
3. If an HTTP gateway also retries each SDK call, how can attempts multiply?
4. Write a backoff + jitter, deadline, and retry budget policy.
5. Build a load test mixing 1,000 retries on the same `operationId` with 7,000 distinct operations.
6. Assert business effect counts, p99, and bounded queues.
7. If conditional conflicts make up most errors, should they be auto-retried?

## 69. Exercise 19 — Testing Backup Restores and Replays

Projection `B` restores to checkpoint `c100` and replays events `c101..c200`. Before the incident, the business had already sent emails and captured payments up through `c190`.

1. Should the replay resend emails or recapture payments?
2. What might the inbox ledger at checkpoint `c100` be missing?
3. How do you reconcile external effects by provider IDs?
4. If Product `P1`'s tombstone expired via TTL before the replay, what is the risk?
5. If `eventId` changes across archive/replay envelopes, which dedup key must stay stable?
6. Test crashing at `c150` and resuming without duplicate effects.
7. After restore, if the authoritative source already holds newer versions, how should merging/ownership be decided?

## 70. Exercise 20 — Designing an End-to-End Test Plan

A Java service runs an Order API on MongoDB, idempotency claims on DynamoDB, a Redis cache, outbox/Kafka for events, a search projection, and an external payment provider.

Design a test plan runnable in an isolated environment:

1. Specify command/event IDs, source versions, generation, and event-time fields.
2. Write 5 safety invariants covering order creation, payments, tenant isolation, stale updates, and deletes.
3. Write 3 liveness invariants covering CDC convergence, pending gaps, and replays.
4. List test cases for duplicate HTTP calls, ACK loss, and same-key changed payloads.
5. List reorder schedules `[v1,v3,v2]`, `[v2,v1,v3]`, and `[delete(v8), update(v6)]`.
6. Design event-time window late-boundary tests and corrections.
7. Define inbox/outbox/idempotency ledger retention vs. broker replay windows.
8. State which boundaries use conditions, transactions, LWTs, or Redis scripts, and each mechanism's limits.
9. Inject process kills after DB commit, after external effects, and before broker ACK.
10. Design fake clocks, deterministic schedulers, random seeds, and shrinking of failing schedules.
11. Load test hot-key contention, physical attempts/logical ops, and bounded buffers.
12. Define metrics/tags and stop conditions without leaking raw PII.
13. Design reconciliation when a rollback/restore loses inbox history.
14. Specify what evidence must be saved to prove zero double-charges after a chaos campaign.
15. When an unexpected version conflict occurs across active-active regions, who is the business authority deciding resolution?

## 71. Summary

A resilient NoSQL system cannot rely on receiving every request or event exactly once and in order. Across client timeouts, lost ACKs, broker redeliveries, CDC replays, backfills, partition rebalances, and offline clients, the system must treat **duplicates, reordering, and late arrivals as normal inputs to handle safely**.

Key principles:

1. **Define logical operations** using stable idempotency keys with tenant/operation scope and payload binding; identical payloads alone do not imply the same operation.
2. **A lost ACK does not prove uncommitted state.** Test commit-before-response-loss, `UNKNOWN` states, and reconciliation.
3. **Atomic claims and conditional guards** beat check-then-act in application memory.
4. **Exactly-once applies only within a boundary.** A broker transaction does not automatically make emails or payments once-only.
5. **Inboxes and outboxes serve distinct roles.** Outboxes prevent lost publishes after commit; inboxes/dedup shield consumers from redelivery, and both require crash-safe design.
6. **Both business state and side effects must be idempotent.** A valid order status does not prove zero double-charges.
7. **Arrival order is not source order.** Key-level ordering helps, yet versions and fencing remain essential.
8. **Full-state and delta events need different gap policies.** Newer full snapshots can supersede older ones; deltas require sequential dependencies.
9. **Never overwrite newer versions with older ones.** Persist via conditional updates/CAS/LWT or equivalent; a correct pure reducer alone is not enough.
10. **Tombstones and generations prevent resurrection.** Deletes are not merely dropping documents if stale events can still arrive.
11. **Event-time late events differ from stale state updates.** Use watermarks, allowed lateness, corrections/retractions, and audits.
12. **Dedup TTLs must span the replay/recovery contract.** Restores, delayed deliveries, and offline clients often outlive short cache TTLs.
13. **Deterministic schedules expose reproducible bugs.** Fake clocks, barriers, injected ACK loss, and property-based tests outperform random `Thread.sleep` calls.
14. **Test both safety and liveness.** Never double-charging and eventually converging are two distinct checks.
15. **Test concurrency and failover against real databases.** Mocks cannot replicate atomicity, durability, or replication semantics.
16. **Account for retry amplification and hot-key contention.** Many physical attempts must not turn into many business operations.
17. **Keep denominators accurate.** Never mix duplicate deliveries, duplicate effects, stale rejections, pending ages, and external outcomes.
18. **Never drop poison events or gaps silently.** Quarantines/DLQs and recovery workflows need owners, policies, and alerts.
19. **Respect each engine's guarantees.** MongoDB unique indexes/transactions, DynamoDB conditional writes, Cassandra LWT/timestamps, Redis `NX`/TTL, and search versioning each have distinct limits.
20. **Restores are a risky form of replay.** Backup/CDC restorations must never re-trigger irreversible external effects.

Final question when evaluating any NoSQL handler:

> **"If the same command or event is delivered ten times, arrives in any valid order, sits delayed for hours, and reappears after failover or restore, what guarantees ensure state never regresses, deleted data never resurrects, and business effects never execute twice?"**







