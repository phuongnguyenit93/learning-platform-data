# Boundaries of `@Transactional` and Choosing Data Guarantee Mechanisms

In **SPRING_DATA_CASSANDRA**, we access Apache Cassandra via Spring Data Cassandra: entity mapping, repositories, `CassandraTemplate`, and CQL query execution. These APIs make coding convenient, yet **they do not turn Cassandra into a relational transactional database**. When designing applications, it is critical to identify exactly which data must be protected, which failure modes threaten it, and which mechanism actually satisfies those requirements.

This lesson belongs to the **Application Design** chapter and focuses on the question: **where are the boundaries of `@Transactional`, and when guaranteeing data correctness with Cassandra, should you choose consistency levels, lightweight transactions, batches, idempotency, or business orchestration?** These choices must go hand in hand with query-driven table design, partition keys, paging, and performance management in a distributed data model.

## 1. A Misleading Scenario

Suppose a booking system must perform three tasks when a user holds a time slot:

1. Mark the time slot as held so nobody else double-books it.
2. Persist the booking request status to display on the user's screen.
3. Submit a payment command or emit an event to another service.

In relational database applications, developers are used to placing `@Transactional` around a service method. When SQL statements share one transaction manager and transactional resource, an error rolls back all changes inside that transaction. Applying the same mental model to Cassandra causes business bugs:

```java
@Service
class BookingService {
    private final BookingRepository bookingRepository;
    private final PaymentGateway paymentGateway;

    BookingService(BookingRepository bookingRepository,
                   PaymentGateway paymentGateway) {
        this.bookingRepository = bookingRepository;
        this.paymentGateway = paymentGateway;
    }

    @Transactional // Does NOT turn Cassandra + payment gateway into an ACID transaction.
    public void createBooking(Booking booking) {
        bookingRepository.save(booking);        // Writes to Cassandra.
        paymentGateway.authorize(booking.id()); // Calls external system.
    }
}
```

If the payment call fails after Cassandra accepted the write, the annotation does not automatically roll back the Cassandra record. In fact, if Spring cannot locate a `PlatformTransactionManager` or `ReactiveTransactionManager` matching the application style, the method may fail immediately when starting the transaction. If a JDBC/JPA transaction manager exists, that manager **only governs resources it supports**—it does not enroll CQL or payment APIs into one shared transaction.

The problem goes beyond rollback. Two concurrent booking requests can both read the slot as free and both write "held." Putting `@Transactional` on two service methods does not create a lock or winner/loser arbitration on a Cassandra partition.

> **Guiding principle:** Before picking an annotation or API, write down the business **invariant** you must uphold—for example, "At any moment, a time slot has at most one active holding request." Then choose an operation Cassandra is actually capable of enforcing that invariant with.

## 2. Properly Understanding `@Transactional` in Spring Data Cassandra

### 2.1. `@Transactional` Is a Spring Orchestration Mechanism, Not a CQL Command

`@Transactional` is metadata telling Spring's transaction infrastructure where to begin, commit, or roll back a transaction. In typical usage, Spring applies proxy interception and delegates to a configured transaction manager. Therefore its actual effect depends on the **transaction manager**, the **managed resource**, and the **call path**.

With JDBC/JPA, the transaction manager typically drives transactions over a database connection. Cassandra operations via Spring Data Cassandra or the Java driver, under the standard CQL model, are not bound to a JDBC/JPA transaction for subsequent rollback. Spring Data Cassandra makes no promise that "every `repository.save()` and `CassandraTemplate.update()` inside a `@Transactional` method commits or rolls back together" as developers expect from an RDBMS.

Consider these three cases:

| Case | What Actually Happens | What Not to Infer |
| --- | --- | --- |
| Cassandra only, no matching transaction manager | Spring may throw an error looking for a transaction manager when intercepting the method. | The annotation does not synthesize Cassandra transactions. |
| `JpaTransactionManager`/`DataSourceTransactionManager` present alongside Cassandra writes | The relational DB transaction is managed; CQL executes separately. | A JPA/JDBC rollback does not roll back Cassandra writes. |
| One method calls Cassandra and payment/HTTP/Kafka APIs | Each system has distinct commit boundaries and failure modes. | `@Transactional` creates no cross-system atomic commit. |

Even in systems supporting Spring transactions, proxy rules—such as internal `this.someMethod()` calls bypassing the proxy—must be understood; however, fixing proxy invocation **does not resolve** Cassandra's transactional boundaries.

Some distributed platform releases may introduce dedicated transactional features. If using such a newer capability, verify the **exact Cassandra version, CQL syntax, driver, and Spring Data support level**. Never assume such behavior is enabled automatically by putting `@Transactional` on a standard repository.

### 2.2. Separating Guarantees Often Lumped Under "Transaction"

| Guarantee Sought | Technical Question | Typically Relevant Mechanism |
| --- | --- | --- |
| Write acknowledgment | How many replicas must respond before a write is considered successful? | Write consistency level and retry/timeout policies. |
| Read-your-writes visibility | How many replicas should a read contact and what lag is tolerated? | Read consistency level, topology, replication factor. |
| Concurrent overwrite prevention | When two actors contend for one resource, who wins? | CQL conditional write / lightweight transaction (LWT). |
| Grouping mutations | Must mutations be dispatched together with a specific guarantee scope? | CQL `BATCH`, distinguishing logged/unlogged and partitions. |
| Multiple partitions or services | If step 3 fails after steps 1 and 2 succeed, how do we recover? | State machines, sagas, outbox/CDC, retries, compensation. |
| Preventing duplicate side effects | Will retrying after a timeout double-book or double-charge? | Idempotency keys, conditional ops, persisted processing outcomes. |
| Multi-entity ACID | Is true atomic commit + isolation across multiple records/resources mandatory? | Evaluate a transaction-capable store; verify what your engine supports. |

A sound design usually **combines multiple scoped mechanisms**. For example: LWT arbitrates slot ownership, consistency levels govern read/write acknowledgments, idempotency protects retries, and a saga recovers payment workflows.

## 3. What Does Consistency Level Guarantee?

Cassandra replicates data across nodes according to the *replication factor* (RF). Consistency level (CL) specifies how many or which replicas must respond to a read or write operation. It is the knob balancing availability, latency, and observed consistency.

Assuming a keyspace with **RF = 3 in one datacenter**, common options are:

| Consistency Level | Practical Meaning When RF = 3 | Key Trade-Off |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in the local datacenter responds. | Lower latency, but may read from an un-updated replica. |
| `LOCAL_QUORUM` | A majority of replicas in the local datacenter (2 of 3) respond. | Raises the chance of reading the latest quorum write; requires enough live replicas. |
| `QUORUM` | Quorum calculated over the relevant replication factor for the consistency scope. | In multi-DC setups, evaluate topology carefully; not identical to `LOCAL_QUORUM`. |
| `EACH_QUORUM` | For writes, requires a quorum in every datacenter holding replicas. | Cross-region dependency; higher latency and unavailability risk. |

Within one datacenter, the classic rule is **R + W > RF** (R: read replicas contacted; W: write replicas acknowledging). When model assumptions hold, read and write quorums overlap, enabling reads to observe quorum-acknowledged values. This rule **does not** provide isolation, compare-and-set, or rollback. Across multiple datacenters, evaluate replication strategy, CL, and routing separately; a `LOCAL_QUORUM` write does not synchronize all regions immediately.

For instance, two requests can both read `state = AVAILABLE` at `LOCAL_QUORUM` and then both run plain `UPDATE`s at `LOCAL_QUORUM`. Both writes can succeed; the final value depends on Cassandra's conflict-resolution rules. Quorum never replaces "update only if state is still AVAILABLE."

`SERIAL` and `LOCAL_SERIAL` are **serial consistency levels** for Paxos-backed LWTs; they differ from `LOCAL_QUORUM` for ordinary reads and writes. You cannot raise regular CL to `ALL` and call it an LWT. For conditional operations, configure **both regular consistency and serial consistency** appropriately for your datacenter topology and fault tolerance.

Timeouts must also be interpreted accurately: a client missing a response **does not prove** the mutation never applied. Retry flows must handle cases where the earlier mutation already persisted or is completing.

## 4. LWT: When the Invariant Lives on One Contended Key

Lightweight transactions (LWT) power conditional CQL statements such as `IF NOT EXISTS`, `IF EXISTS`, and `IF column = value`. They run a consensus protocol for the conditional mutation and report whether the condition applied. Cost is higher than ordinary writes due to extra replica round-trips.

LWT fits when concurrent requests must **arbitrate ownership of a value or state in the same partition**. Partition key design determines whether competing requests actually meet on the same guarded scope.

### 4.1. Table Design Around "One Owner Per Slot"

```sql
CREATE TABLE reservation_by_slot (
    resource_id  uuid,
    slot_start   timestamp,
    request_id   uuid,
    state        text,
    PRIMARY KEY ((resource_id), slot_start)
);
```

In this simplified example, `resource_id` is the partition key and `slot_start` is the clustering key. A slot is identified by `(resource_id, slot_start)`. Two requests for the same resource and start time contend on **the exact same row and partition**.

```sql
INSERT INTO reservation_by_slot
    (resource_id, slot_start, request_id, state)
VALUES (?, ?, ?, 'HELD')
IF NOT EXISTS;
```

- If the condition holds, the server creates the row and returns `[applied] = true`.
- If the row already exists, the write does not overwrite it and returns `[applied] = false`.
- On timeout or disconnect, state may be **indeterminate**; never assume failure or success blindly.

Inspecting `[applied]` matters more than merely checking whether CQL threw an exception. Using the Java driver behind Spring Data Cassandra, we can issue the conditional write directly:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Repository;

@Repository
public class SlotReservationDao {
    private final CqlSession session;
    private final PreparedStatement reserveStatement;

    public SlotReservationDao(CqlSession session) {
        this.session = session;
        this.reserveStatement = session.prepare("""
            INSERT INTO reservation_by_slot
              (resource_id, slot_start, request_id, state)
            VALUES (?, ?, ?, 'HELD') IF NOT EXISTS
            """);
    }

    public boolean tryHold(UUID resourceId, Instant slotStart, UUID requestId) {
        BoundStatement statement = reserveStatement.bind(
                resourceId, slotStart, requestId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        return session.execute(statement).wasApplied();
    }
}
```

This snippet illustrates checking the conditional result; place it in an app with configured keyspace, `CqlSession`, and repository wiring. `LOCAL_QUORUM`/`LOCAL_SERIAL` are local-DC examples, not universal defaults for every topology. In async/reactive flows, use the driver's async variant; never block reactive pipeline threads just to reuse this synchronous example.

**Data modeling note:** a partition holding the entire slot history of one `resource_id` can grow too wide and turn into a hot spot for high-traffic resources. In production, bucket by day/week or bounded intervals—such as partition key `((resource_id, slot_day))`—while ensuring requests competing for **the same slot** derive the exact same bucket key. Writing two different keys and expecting per-key LWTs to prevent global duplicates leaves the invariant unprotected.

### 4.2. Lifecycle Management via Conditional Updates

After winning the hold, only the request owning the slot may confirm it:

```sql
UPDATE reservation_by_slot
SET state = 'CONFIRMED'
WHERE resource_id = ? AND slot_start = ?
IF state = 'HELD' AND request_id = ?;
```

If payment fails and the slot must be freed, use an analogous condition to transition `HELD` to `RELEASED`. Note carefully: **the `RELEASED` row still exists**; `INSERT ... IF NOT EXISTS` will not automatically reclaim an open slot. To reuse the slot, design a conditional transition from `RELEASED` to `HELD` with the new `request_id` or an alternative data strategy verified by concurrency tests.

```sql
UPDATE reservation_by_slot
SET state = 'HELD', request_id = ?
WHERE resource_id = ? AND slot_start = ?
IF state = 'RELEASED';
```

This workflow must clearly define who may release holds, hold expirations, late arrivals, and how to prevent a stale callback from confirming ownership that already passed to someone else. Including `request_id` in the `IF` clause identifies the rightful owner.

### 4.3. Retries After Timeouts Need a Stable Identifier

Suppose a client calls `INSERT ... IF NOT EXISTS` and disconnects before receiving `[applied]`. A retry may see `[applied] = false` because **its own prior request succeeded**. Thus, you cannot map every `false` to "someone else holds the slot."

A recovery strategy:

1. Client generates a unique `request_id` and reuses it across retries of the same action.
2. Send LWT; if applied, record the hold.
3. On `false` or timeout, read the current row at matching consistency; if `request_id` matches this request and state is valid, recognize prior success.
4. If the row belongs to another request, return conflict; if still indeterminate, perform bounded backoff retries and state reconciliation.

LWT resolves races at the data key; idempotency handles **replays of the same request**. They are related but distinct. If using TTL to expire `request_id` or hold rows, retain records longer than the entire retry and callback window; premature TTL expiry makes the system treat old requests as brand new.

## 5. Cassandra `BATCH` Is Not an RDBMS Transaction

CQL lets you group mutations:

```sql
BEGIN LOGGED BATCH
    INSERT INTO booking_by_id (booking_id, state)
    VALUES (11111111-1111-4111-8111-111111111111, 'HELD');

    UPDATE resource_summary
    SET last_booking_id = 11111111-1111-4111-8111-111111111111
    WHERE resource_id = 22222222-2222-4222-8222-222222222222;
APPLY BATCH;
```

With a **logged batch**, Cassandra persists a batch log so mutations eventually complete even under partial failures. This is a mutation-completion guarantee; **it provides neither relational isolation nor business-level rollback**. When a batch spans partitions, concurrent readers can observe intermediate states; mid-flight reads must never be assumed to see every row atomically at once.

| Batch Type | When to Consider | Limits to Remember |
| --- | --- | --- |
| `LOGGED BATCH` | A small group of mutations genuinely needs batch-log completion guarantees, especially across partitions. | Adds coordination and batch-log overhead; provides no multi-partition isolation and never replaces sagas. |
| `UNLOGGED BATCH` | Grouping eligible mutations, typically within one partition, to avoid unnecessary batch-log overhead. | Across multiple partitions, provides no logged-batch recovery guarantees. |
| `COUNTER BATCH` | Dedicated counter updates. | Never mix counter and non-counter ops; counters are not idempotent deduplication tools. |

Single-partition batches carry narrower, stronger guarantees than cross-partition batches; check exact isolation scope against your Cassandra version and mutation shapes. Even then, batches **do not** automatically evaluate business contention checks like `IF NOT EXISTS` on a unique lock row.

Avoid wrapping arbitrary cross-partition writes into huge logged batches to "optimize" throughput. Cassandra batching primarily serves specific consistency goals with suitable data layouts. Large multi-partition batches overload coordinators and batch logs, inflating latency and worsening hot partitions. Independent writes are usually better paced via concurrency control rather than forced into a batch.

A batch handles only Cassandra mutations. It cannot commit atomically with an HTTP payment call, another service's database, or a Kafka publish.

## 6. When Workflows Cross Multiple Partitions or Systems

In booking workflows, you might keep one table as **source of truth for slot ownership** (`reservation_by_slot`) and another optimized for "user booking history" (`reservation_by_user`). Both serve distinct query patterns. When their partition keys differ, never treat two writes as an ACID transaction via annotations.

A practical architecture:

```mermaid
flowchart TD
    A[Receive request with request_id] --> B{LWT hold slot}
    B -->|Did not win| C[Return conflict or check retry]
    B -->|Won| D[Persist HELD state]
    D --> E[Call payment with idempotency key]
    E -->|Success| F{LWT confirm matching owner}
    E -->|Failure or expired| G[Conditionally move to RELEASED]
    F -->|Success| H[Emit event and update read tables]
    F -->|Indeterminate| I[Route to reconciliation and retry]
    G --> J[Route to reconciliation if outcome unclear]
    H --> K[Read eventually consistent models]
```

In this flow, **LWT protects ownership**, while state orchestration runs as a saga. Each step has distinct outcomes and recovery paths:

| Step | Where It Fails | Design Response |
| --- | --- | --- |
| Claim hold | LWT timeout; unknown if applied. | Inspect by `request_id`, bounded retries, never re-hold under a new ID. |
| Payment call | Gateway timeout after accepting request. | Pass payment idempotency key; query/reconcile status before issuing another charge. |
| Confirm booking | Funds authorized/captured, yet slot cannot move to `CONFIRMED`. | Needs reconciliation; per business rules, refund, void authorization, or escalate manually. |
| Write `reservation_by_user` | Canonical source confirmed, query table not updated yet. | Retry projection update; expose controlled UI lag tolerance. |
| Publish event | Cassandra persisted, producer crashes before publishing. | Use durable event mechanisms, CDC, outbox with proven atomic scope, or independent event sources. |

### 6.1. Sagas Are Not Automatic Rollback

A saga models a sequence of business transitions: hold → payment → confirm; if needed, run compensating steps such as releasing the slot or voiding payment authorization. Compensations themselves can fail and must be retried. Not every action reverses cleanly: a sent email cannot be physically "unsent," and a captured payment may require a refund rather than an undo.

In Spring Boot, sagas can run via workflow workers or event consumers. Whatever framework you pick, store `request_id`, current state, timestamps, retry counts, failure reasons, and deadlines in durable state storage. Workers can restart, scan expired requests, and resume from verified state rather than assuming every flow runs once cleanly.

### 6.2. Be Careful Saying "Just Use Outbox"

An outbox is reliable when the business change and the outbox event are written inside **one genuine atomic commit boundary**. In relational databases, an entity and an outbox row share a single DB transaction. A relay then publishes events, and consumers process idempotently under at-least-once delivery.

In Cassandra, placing an entity and an outbox in two different partitions and saving both with two repository calls **does not create an atomic commit**. Explicitly design a provably supported write scope (e.g., co-partitioning under an exact model) or use CDC / durable event sources with reconciliation. Even when outbox writes are atomic, broker publishing can still duplicate messages, so consumers still need idempotency.

Another option is keeping a transactional engine or durable event log as the source of truth and materializing read views into Cassandra for fast queries. This fits when ACID requirements exceed single-partition Cassandra constraints.

## 7. Query-Driven Data Design and Guarantee Boundaries

In Cassandra, table design starts from read paths. Yet under concurrency, you must also determine **which key protects each invariant**. Solve both together:

- **Reads:** Will users query by resource, day, user, or booking ID? Is chronological paging needed?
- **Writes:** Do all requests capable of violating the same invariant meet at the same partition and condition?

For example: `reservation_by_slot` protects the slot, while `reservation_by_user` serves booking history pages. When paging `reservation_by_user`, each page reflects data as of that query; paging state is not a multi-partition transactional snapshot. Account for newly added rows, status transitions, and lagging projections. To avoid unpredictable ordering, design stable clustering keys and use driver/Spring Data paging mechanisms rather than incrementing SQL-style `OFFSET`.

Design verification principles:

1. **Identify the source of truth.** Which record decides "who owns the slot"? Every projection must be recoverable from it.
2. **State invariants as testable assertions.** E.g., "each `(resource_id, slot_start)` has at most one active owner," "one `request_id` never triggers two charges."
3. **Place contention in the right spot.** LWT protects only writes actually colliding on the chosen partition/CQL scope; multiple independent partitions cannot guard global uniqueness.
4. **Bound partitions.** When bucketing by day, keep bucket derivation deterministic, query ranges bounded, and partition growth controlled.
5. **Do not confuse ordering with isolation.** Clustering order gives ordered reads inside a partition; it does not roll back sequences of writes.
6. **Document acceptable staleness.** Ownership checks need strict guarantees; history lists may tolerate seconds of lag per product needs.

## 8. Choosing a Mechanism by Requirement

| Business Requirement | Priority Option to Evaluate | Why | Conditions to Verify |
| --- | --- | --- | --- |
| Append-only logs/events without contention | Plain `INSERT`, SLO-aligned CL, stable event ID. | Avoids Paxos overhead when no contended invariant exists. | Idempotent retries, retention, partition size. |
| Single-DC read-after-write | Matching read/write CL and single-partition read path. | Overlapping quorums improve visibility of acknowledged writes. | RF, topology, latency, timeouts; never mistake quorum for isolation. |
| Only one request may hold a slot | `INSERT ... IF NOT EXISTS` or `UPDATE ... IF ...`. | Arbitrates contention right at the shared key via LWT. | Key design, serial CL, `[applied]` checks, throughput under high contention. |
| Owner-guarded state transitions | LWT checking prior status and `request_id`. | Prevents late callbacks from overwriting a different owner's state. | State machine rules, release/expire/re-acquire paths. |
| Purposeful Cassandra mutation grouping | `BATCH` with appropriate scope and type. | Can reduce round-trips or provide batch-log completion guarantees. | Same partition or cross-partition, logged/unlogged, isolation, batch size. |
| Syncing multiple query tables | Pick authoritative record; update projections async with retries. | Avoids relying on unguaranteed cross-partition atomic commits. | Projection lag, rebuilds, reconciliation. |
| Cassandra + payments/external APIs | Durable saga/workflow and idempotency keys. | Separate commit domains require stateful recovery. | Expirations, retries, compensations, per-step observability. |
| Strict multi-resource ACID | Evaluate a transactional store or verified transactional features in your exact version. | Invariant cannot be guarded by isolated single-partition ops. | Isolation level, rollback behavior, driver limits, operational cost. |

Never choose based on slogans like "strongest setting equals safest." For example, `LOCAL_QUORUM` raises replica acknowledgment thresholds yet does not resolve races; LWT guards conditions yet raises latency and does not cover external payments; batches group mutations yet do not replace recovery workflows.

## 9. Design Bugs to Catch Early

### 9.1. Read-Then-Write Without Conditionals

```text
Request A                         Request B
Read: slot = AVAILABLE            Read: slot = AVAILABLE
Decide to hold                    Decide to hold
UPDATE state = HELD               UPDATE state = HELD
Return success                    Return success
```

This is a *check-then-act* race. Even if every operation uses quorum, both decisions rest on the same stale read. For single-owner invariants, use conditional CQL and inspect `[applied]`.

### 9.2. "Just Put `@Transactional` Around It"

The annotation does not pull Cassandra, JDBC, and external APIs into one shared rollback boundary. Identify what the transaction manager actually governs, then design compensation or eventual consistency for everything else.

### 9.3. Shoving Everything into Logged Batches

Large multi-partition batches slow down clusters without delivering relational isolation. Separate throughput optimizations from data-integrity mechanisms; measure batch sizes and partition counts instead of assuming batches are faster.

### 9.4. Infinite Retries with Fresh Request IDs

If every timeout mints a new `request_id`, the system cannot tell a retry apart from a brand-new intent. One logical business action must keep the same idempotency key; bound retries, use backoff, and recover indeterminate states.

### 9.5. Relying Solely on Message Broker "Exactly-Once"

Messages can still arrive twice, or consumers can crash after writing Cassandra before committing offsets. Protect at the *write destination* with operation keys and idempotent mutations alongside broker delivery guarantees. One component's "exactly-once" never turns HTTP → broker → Cassandra into a cross-system transaction.

### 9.6. Picking a Partition Key Convenient for Reads, Wrong for Invariants

If two records representing the same time slot use partition keys based on two `user_id`s, each request can win an LWT inside its own partition. That will not stop global double-booking. Put the contended resource's unique key in the authoritative table; user-keyed tables remain projections.

## 10. Testing Correctness and Operational Observability

A feature that looks fine single-threaded can fail under timeouts, contention, or node outages. At minimum simulate these scenarios with isolated test data and realistic cluster topology:

| Test Scenario | Expected Outcome |
| --- | --- |
| Concurrent requests holding the same `(resource_id, slot_start)`. | At most one request becomes valid owner; others receive conflict or verification status. |
| Resending the same `request_id` after losing the first response. | No duplicate reservation or double charge; client reconciles original outcome. |
| Stale confirmation callback after slot changed owners. | Conditional update fails; new owner is never overwritten. |
| Payment succeeds, Cassandra confirmation times out. | Intermediate state persists for recovery; payment is never silently lost. |
| `reservation_by_user` projection lags. | Canonical source stays accurate; projections retry/rebuild cleanly. |
| Replicas slow or unreachable. | App handles timeouts/unavailable per CL without equating failure with "unwritten." |
| Data bucket grows and new rows arrive during paging. | Ordering and pagination behavior are documented; no transactional snapshot promised. |

Operational signals to monitor include: p95/p99 latency of reads, writes, and LWTs; `applied = false` rates; per-partition contention; timeouts/unavailable counts by CL; pending saga counts; aging `HELD` states; projection lag; partition sizes/hotspots; and failed reconciliation jobs.

During chaos or failover drills, assert **business invariants**, not merely HTTP 200 counts. A system can return fast 200s while corrupting state or dropping records on retry.

## 11. Decision Workflow in a New Application

When given a "needs transactions" requirement on Cassandra, follow this sequence:

1. **Write down the invariant and data scope.** Single-row uniqueness, conditional state transition, read-your-writes, or multi-service commit?
2. **Designate source of truth and query patterns.** Pick the table/partition where competing requests actually intersect; add dedicated read tables if needed.
3. **Choose the smallest provable primitive.** Plain writes for independent appends; LWT for contended conditions; batches only for specific batch guarantees; sagas for multi-step failure recovery.
4. **Define the retry contract.** Specify `request_id`, unknown states, max attempts, backoff, deadlines, and reconciliation; make destination side effects idempotent.
5. **Tune CL to topology and SLOs.** Define RF, datacenters, read/write CL, and LWT serial CL; measure real latency and availability.
6. **Test races and failures before scaling traffic.** Use concurrency tests and fault injection to prove invariants hold; watch hot partitions and projection lag as traffic grows.

### Self-Check Questions

1. If a `@Transactional` method writes to both JPA and `CassandraTemplate`, will a JDBC rollback revert the Cassandra write? Why or why not?
2. Why does using `LOCAL_QUORUM` for both reads and writes still fail to stop two processes from booking the same slot?
3. After an `INSERT ... IF NOT EXISTS` timeout, does `applied = false` on retry always mean "someone else booked the slot"?
4. Why cannot a multi-partition logged batch replace transactional isolation or sagas for payments?
5. If an app needs to list bookings by user while preventing double-booked time slots, which table is the source of truth and which is a projection?

**Key Takeaway:** In Spring Data Cassandra, `@Transactional` must be evaluated by the transaction manager and resources actually managed. Business correctness comes from combining **invariant-aligned partition design**, **appropriate consistency levels**, **conditional CQL/LWT**, **idempotency**, and **stateful recovery workflows**. Each mechanism addresses a specific failure mode; knowing their exact boundaries is what makes Cassandra applications safe and effective.
