# Transaction, Consistency, and Latency Tolerance Requirements

A ticketing system must guarantee that two people cannot confirm the same seat. If a user finishes paying yet the screen still says "unpaid" for several seconds, the experience can cause confusion. A news site can tolerate a new article appearing a few seconds late in some regions. A sensor ingestion system can prioritize receiving data continuously, then aggregating and reconciling discrepancies afterward.

All three systems store data, yet their transaction, consistency, and latency requirements differ significantly. Choosing a database management system or storage architecture based solely on write speed, user counts, or a "SQL/NoSQL" label easily leads to designs that fail business needs.

**Choosing a data solution starts with what the business must guarantee and what the business can tolerate when the system is slow, disconnected, or replicas are out of sync.** We need to determine which operations must be atomic, which data cannot be contradictory, how long users can read stale data, what the maximum response time is, and how the system should behave during a network partition.

This lesson belongs to the **Solution Selection** chapter of the DATABASE_FUNDAMENTALS module. The content helps translate business requirements into transaction and consistency requirements, understand isolation levels and consistency models, evaluate latency under replication and multi-region reads/writes, and choose among local transactions, distributed transactions, Sagas, or asynchronous updates.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify business invariants and which operations must be executed atomically.
- Distinguish data consistency according to business rules from consistency models in distributed systems.
- Explain ACID and select appropriate transaction boundaries.
- Recognize concurrency anomalies and understand isolation level trade-offs.
- Distinguish strong/linearizable consistency, serializability, causal consistency, read-your-writes, bounded staleness, and eventual consistency.
- Evaluate the impact of synchronous/asynchronous replication, quorums, and replica lag.
- Explain CAP and PACELC in terms of behavior during network partitions and normal-condition latency.
- Estimate latency budgets for read/write operations, especially when synchronizing across regions.
- Choose how to handle multi-service workflows using local transactions, outbox, Sagas, or distributed transactions.
- Compare options based on correctness, latency, availability, operability, and cost.
- Write test criteria to verify that the system satisfies chosen commitments.

## 2. Start from Business Requirements

Before comparing DBMSs, describe the critical operations and the consequences if data is wrong or stale.

### 2.1. Identify Invariants

An **invariant** is a condition that must always remain true according to business rules, even when multiple requests occur concurrently or the system encounters failures.

Examples:

- A seat can have at most one confirmed ticket.
- An account balance cannot become negative if the product does not allow overdrafts.
- Total allocated quantity cannot exceed available sellable inventory.
- An external transaction ID can be recorded only once.
- A paid order cannot be reverted to unpaid status by an old event.
- Every order line item must reference an existing order.

Invariants must be written explicitly. "Data must be accurate" is not specific enough to design transactions or constraints.

### 2.2. Identify Operations and Atomicity Boundaries

Describe each operation using these questions:

- Which records must change together?
- If only one step succeeds, is the resulting state acceptable?
- Must data be checked and updated within the same transaction?
- Are there side effects outside the database, such as payment calls, sending emails, or publishing events?
- Can the operation be retried without producing duplicate effects?

For example, confirming an order may require creating the order, creating order items, reserving inventory, and writing an idempotency record. Changes within the same database can reside in a local transaction. Calling an external payment gateway does not automatically sit inside that transaction.

### 2.3. Determine Acceptable Staleness

For each data type, ask:

- How long can users see stale data?
- After a write, must the writer immediately read their own result?
- Do other users need to see the change immediately?
- Are temporary differences in results between two regions acceptable?
- If data is not yet synchronized, what damage could the next operation cause?

Example:

| Data/Operation | Acceptable Staleness | Reason |
|---|---|---|
| Balance before confirming transfer | Stale balance causing overdraft is unacceptable | Protect financial invariant |
| Just-confirmed payment status | The payer needs to see their own result | Prevent resubmissions or confusion |
| Article view count | Can lag by seconds/minutes | Does not govern ownership of money/assets |
| Product listing | Short-term stale cache can be acceptable | Price/stock can usually be verified at order placement |
| Analytics dashboard | Can lag per published refresh schedule | Prioritize aggregation and processing cost |

Do not apply a single consistency model to every table simply because they live in the same application.

### 2.4. Specify Latency and Availability

Requirements need measurable figures:

- Target p50, p95, p99 latencies.
- Read/write throughput and peak load.
- Allowed error or timeout rates.
- Maximum downtime duration.
- RPO: maximum data loss measured in time upon recovery.
- RTO: target time to restore the service.
- Geographic regions of users and data.
- Ability to operate when losing a node, a region, or inter-region connectivity.

A statement like "must be fast and always available" is insufficient for choosing an architecture. Metrics must be quantified and prioritized when goals conflict.

## 3. Separating Two Meanings of "Consistency"

The word *consistency* is often used for two different concepts.

### 3.1. Consistency by Data Rules

In ACID, Consistency refers to a transaction taking a database from one valid state to another valid state, following defined invariants and constraints.

For example, if inventory cannot be negative, a sales transaction must enforce that condition. If there is a foreign key, a child row cannot reference a nonexistent parent row.

This is the question: **does the data satisfy business and structural rules?**

### 3.2. Consistency Models in Distributed Systems

A consistency model describes the observations a client can receive when data is replicated or concurrently updated across multiple nodes.

For example, a client just wrote a new value but reads from an out-of-sync replica and receives an old value. The data may be valid with respect to constraints, yet the client still observes a stale version.

This is the question: **which versions do clients see, in what order, and when?**

The two meanings are related but not interchangeable. A system can protect constraints strictly on the write node while still allowing stale reads from replicas. Conversely, a system providing read-after-write can still store invalid business values if validation and transactions are poorly designed.

## 4. Transactions and ACID

### 4.1. Atomicity

A transaction containing multiple operations is treated as a single unit: either all commit together, or the changes within the transaction are rolled back.

Internal money transfer example:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 101
  AND balance >= 500000;

-- The application must verify exactly one row was updated.
-- If not, roll back and return an appropriate business result.

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 202;

INSERT INTO transfers (
    transfer_id, from_account, to_account, amount, status
)
VALUES (
    :transfer_id, 101, 202, 500000, 'COMPLETED'
);

COMMIT;
```

In production, this example needs row-count checks, concurrency locking/conditions, idempotency, and error handling. The key point is that both balance updates and the transfer record must succeed as a single unit within the same database.

### 4.2. Consistency — Preserving Invariants

Transactions must uphold defined rules. Constraints such as `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, and `NOT NULL` enable the database to reject invalid states. Some complex invariants require transaction logic, locks, isolation, or appropriate data modeling.

### 4.3. Isolation — Concurrent Isolation

Multiple transactions can execute concurrently without observing disallowed intermediate states. The isolation level determines how transactions interact and which anomalies may occur.

Stronger isolation generally reduces certain anomalies, but can increase locking, retries, latency, or reduce throughput depending on the DBMS and workload.

### 4.4. Durability

Once a commit is acknowledged according to the durability configuration, data must survive failures covered by the system's guarantees. Durability depends on write-ahead/redo logs, flushing to storage, replica sync settings, storage types, and backup/recovery policies.

A transaction committed on a primary that is only asynchronously replicated to another region can still lose recent records if the primary and its storage suffer a severe failure before the replica receives the logs. Therefore, read durability alongside RPO and replication policies.

### 4.5. ACID Does Not Automatically Guarantee Things Outside the Transaction

A database rollback cannot unsend an email, undo a payment API call, or recall a message already processed by a consumer. Those side effects require idempotency, an outbox, a Saga, or separate reconciliation mechanisms.

## 5. Choosing Transaction Boundaries

### 5.1. Group Changes That Must Be Correct Together into One Transaction

A transaction is usually appropriate when:

- Changes belong to the same database/transaction manager.
- There is an invariant requiring concurrent protection.
- Operations are short enough to hold locks and connections reasonably.
- It can commit or roll back quickly.
- Failures can be handled with a clear outcome.

Example: creating an order header, order items, and a reservation row in the same database.

### 5.2. Avoid Overly Broad Transactions

Transactions spanning user interactions or network calls can hold connections/locks, increase deadlocks, bloat logs, and make rollbacks expensive.

Do not open a transaction before calling a payment provider and wait several seconds for a response if it can be split into a workflow. Instead, record the required state in a short transaction, execute the external step outside the database, and then update the result in a subsequent transaction with an idempotency key.

### 5.3. Define Data Boundaries Before Code Boundaries

An application function may call multiple repositories, but that does not guarantee they use the same connection or the same transaction. Conversely, a single database transaction can update multiple tables.

Clearly specify which transaction manager/connection owns the transaction, which statements participate in it, which operations live outside it, who rolls back on exceptions, and how to look up outcomes if a timeout occurs around `COMMIT`.

### 5.4. Use Idempotency for Retryable Requests

Clients, gateways, or workers may resend a request after a timeout. A stable idempotency key helps identify the same business intent.

Design pattern:

1. The client generates/sends an operation key.
2. The database stores the key along with state and result inside the business transaction when possible.
3. A unique constraint prevents the key from being processed as a new operation a second time.
4. Repeated requests look up and return the recorded result.
5. If the same key arrives with a different payload, reject or handle it according to a clear contract.

Idempotency does not replace transactions; it handles the same intent being submitted multiple times.

## 6. Isolation Levels and Anomalies

Common SQL isolation level names are Read Uncommitted, Read Committed, Repeatable Read, and Serializable. Snapshot/MVCC is a common implementation mechanism, though exact semantics vary across DBMSs and versions.

### 6.1. Dirty Read

Transaction A reads data modified by transaction B that has not yet committed. If B rolls back, A has read a value that never became committed state.

Read Committed and above generally prevent dirty reads, though you should verify your DBMS's semantics.

### 6.2. Non-Repeatable Read

Transaction A reads a row twice. Between the two reads, transaction B commits a change to that row. A reads a different value the second time.

Higher isolation levels or snapshot transactions can ensure A sees the same version within the transaction scope, depending on the DBMS.

### 6.3. Phantom Read

Transaction A runs the same query condition twice. Transaction B inserts or deletes rows matching the condition in between; A sees the result set change.

How phantoms are prevented depends on the DBMS's isolation implementation, predicate/range locking, and snapshot semantics.

### 6.4. Lost Update

Two transactions read the same initial value and then write new values based on what they read. The later write can overwrite the earlier write's change if proper controls are absent.

This can be mitigated with atomic updates, optimistic concurrency/version columns, appropriate locking, or stronger isolation.

### 6.5. Write Skew

Two transactions read the same snapshot and update different rows, yet the combination of the two updates violates a shared invariant.

For example, a rule states at least one doctor must remain on call. Two transactions both see two doctors on call and each takes one off call; because they update different rows, both may commit under some snapshot isolation mechanisms.

Invariants spanning multiple rows need protection via Serializable, appropriate locks/coordination, or a data model that surfaces the conflict.

## 7. Comparing Isolation Levels by Need

| Isolation Level | General Meaning | Risks/Costs to Consider |
|---|---|---|
| Read Uncommitted | May allow reading uncommitted data in some DBMSs | Dirty reads and unstable results; many DBMSs implement it differently from the standard name |
| Read Committed | Each statement reads committed data per DBMS semantics | Non-repeatable/phantom reads possible between statements |
| Repeatable Read | Keeps read results more stable within a transaction | Phantom/write skew scope depends on DBMS and implementation |
| Serializable | Result is equivalent to some valid serial execution order | May lock more or produce serialization retries |
| Snapshot Isolation | Reads typically use a consistent snapshot | Write skew may still occur; not synonymous with Serializable |

### 7.1. Choose by Invariant, Not by Name

- Read-only reports over a single snapshot may require snapshot consistency.
- Inventory updates need atomic conditional updates or locks to avoid overselling.
- Money transfers need protection of both sides and the ledger in the same transaction.
- Multi-row rules may require Serializable or an explicit locking mechanism.
- Read-heavy, write-light workloads can benefit from MVCC/read replicas, but read staleness must be evaluated.

### 7.2. Measure Isolation Costs

When testing isolation levels, measure completed transaction throughput, p95/p99 latency, lock waits and deadlocks, serialization failure/retry rates, CPU/I/O/memory, transaction rollback rates, and invariant preservation under concurrency.

Do not lower isolation merely to reduce latency without proving invariants remain protected.

## 8. Consistency Models in Distributed Systems

### 8.1. Strong Consistency and Linearizability

A read/write operation can be observed as if it took place at a single instant between its start and completion, respecting the real-time order of completed operations.

Linearizability is useful for operations needing to observe a single latest state, but can require cross-node coordination and increase latency or reduce availability during network partitions.

### 8.2. Serializability and Strict Serializability

Serializability states that the outcome of transactions is equivalent to some serial execution order. It does not by itself require that serial order to respect all real-time ordering relationships between completed transactions.

Strict serializability combines serializability with real-time requirements close to linearizable transaction semantics. Do not conflate these two terms.

### 8.3. Read-Your-Writes

After a client writes a value, subsequent reads by that same client must see at least the change it just wrote.

This can be achieved by reading from the leader/primary after writes, session affinity, tokens/versions to wait for replicas to catch up, or session-based routing. This is a useful guarantee when a user edits their profile and reloads the page.

### 8.4. Monotonic Reads

A client must not see a version of data move backward to an older version than one the same client already observed earlier.

For example, if a client saw an order in `SHIPPED` status, a subsequent request should not read another replica and see `PAID` again.

### 8.5. Causal Consistency

Causally related operations must be observed in the appropriate order. If someone posts a comment after an article, a client should not see the comment before seeing the article it depends on.

Causal consistency can be useful for collaborative apps, yet does not necessarily require a single global order across all independent operations system-wide.

### 8.6. Eventual Consistency

If new updates stop and propagation/reconciliation continues successfully, replicas can eventually converge to the same state.

Eventual consistency does not guarantee every read is fresh, nor does it automatically resolve conflicts when multiple locations write concurrently. Conflict resolution rules, versioning, idempotency, and repair mechanisms are required.

### 8.7. Bounded Staleness

The system allows reading stale data within defined limits, such as no older than 2 seconds or no more than a fixed number of versions.

This turns "it can lag a bit" into a testable criterion. You must define how data age is measured, behavior when bounds are exceeded, and whether requests wait, read from the leader, or return an error.

### 8.8. Consistency Is Not a Single Switch

A product can provide different consistency levels by request type, read preference, session token, transaction, or configuration. When evaluating a DBMS, inspect the API and specific semantics of the operations used, not just marketing labels.

## 9. Replication: Synchronous or Asynchronous?

### 9.1. Synchronous Replication

The primary acknowledges commit only after a replica or replica group meets configured acknowledgment conditions.

Advantages can include shrinking the window for losing acknowledged data when the primary node fails and supporting more consistent reads depending on the protocol.

Costs:

- Adds network round-trip(s) to commit.
- Latency depends on the farthest node in the acknowledgment group.
- A slow replica or poor network link can slow commits.
- When connectivity drops, the system may block or reject writes depending on design.

Synchronous does not automatically mean every read on every replica is linearizable. Inspect commit acknowledgments, read routing, failover, and fencing.

### 9.2. Asynchronous Replication

The primary can acknowledge commit before replicas receive and apply changes.

Advantages:

- Commits typically have lower latency.
- Slow replicas have less direct impact on primary writes.
- Fits read scaling and some analytical needs.

Risks:

- Replica lag causes stale reads.
- Primary failure before logs are shipped can lose some acknowledged writes.
- Failover may require choosing a replica and accepting a non-zero RPO.
- Clients performing read-after-write from a replica may not see their changes yet.

### 9.3. Read Replicas and Read-After-Write

A common pattern is writing to the primary and reading reports from replicas. If a client writes and immediately reads from an asynchronous replica, it may see stale data.

Ways to handle this:

- Route read-after-write to the primary for a time window or per session.
- Wait for the replica to apply up to the required log position/version.
- Return a version token to the client and read only from replicas that have caught up.
- Allow the UI to show a "syncing" state if acceptable to the business.
- Do not use replicas for decisions requiring the latest state without appropriate guarantees.

### 9.4. Quorum Reads/Writes

In some distributed systems, read/write operations require acknowledgments from a subset of nodes. With $N$ replicas, $R$ read acknowledgments, and $W$ write acknowledgments, the condition $R + W > N$ can ensure overlap between the read node set and write node set.

However, **$R + W > N$ does not by itself guarantee linearizability**. It also depends on the protocol, version ordering, leader/lease mechanisms, conflict resolution, read repair, and how concurrent writes are handled. Inspect the guarantees promised by the specific system.

## 10. CAP and PACELC in Architectural Decisions

### 10.1. CAP Addresses Network Partitions

In a distributed system, when a network partition prevents nodes from communicating with each other, it is impossible to simultaneously guarantee:

- **Consistency** in the sense of strong/linearizable consistency.
- **Availability** in the sense that every request to a non-failing node receives a valid response.
- **Partition tolerance:** the system continues operating when a network partition occurs.

Because network partitions are a real possibility, systems must decide how to behave when coordination is impossible.

- Consistency-oriented behavior may reject, block, or time out operations that cannot verify the latest state.
- Availability-oriented behavior may accept operations on multiple sides and require resolving conflicts/converging afterward.

Do not interpret CAP simplistically as "pick two out of three" for all normal situations. The critical trade-off appears when a partition occurs.

### 10.2. PACELC Adds Trade-Offs Without Partitions

PACELC further expresses that:

- If there is a Partition (P), the system must trade off Availability (A) or Consistency (C).
- Else (E), under normal conditions, the system still must trade off Latency (L) or Consistency (C).

Even when the network works normally, waiting for acknowledgments from distant nodes for stronger guarantees increases latency. Reading a faster local replica can mean accepting stale data.

### 10.3. Write Desired Behavior Instead of Just Labeling CP/AP

Instead of saying "this app must be CP", write:

- When contact with the leader is lost, money transfers must return an error or wait; writes must not occur on both sides.
- Catalog pages continue serving reads from replicas up to a maximum of 5 seconds of staleness.
- When a replica exceeds the lag threshold, critical reads shift to the primary.
- If a region is isolated, users in that region can view synced data but cannot confirm seat bookings.

These criteria are testable and help select a concrete architecture.

## 11. Latency and Geography

### 11.1. An Operation's Latency Has Multiple Components

A database request may incur:

- Connection pool wait time.
- Network round-trip between application and DBMS.
- Query execution time.
- Lock/queue wait time.
- Log write and flush time.
- Replica/quorum acknowledgment wait time.
- Serialization/deserialization and application processing.

If each step adds another round-trip, total latency can climb quickly. Reduce sequential round-trips and keep transactions short.

### 11.2. Multi-Region Synchronization Has Physical Costs

An application in Asia with a primary in Europe may pay a transcontinental network round-trip for every operation. If commits also wait for a synchronous replica in a third region, latency increases further.

You cannot configure away physical signal propagation time. You can co-locate compute near data, use regional leaders, batch transactions, or accept stale replica reads for suitable flows.

### 11.3. Distinguish User Latency from Durability Latency

An API can respond quickly after writing to a queue or local log, yet the data is not necessarily durably committed to the main database or replicas.

Define what a "success" response means:

- Request received into memory?
- Written to a durable local log?
- Committed on the primary?
- Acknowledged by a quorum?
- Applied in the DR region?

Do not call all of these states "saved" if business requirements demand different guarantees.

### 11.4. Latency Optimization Must Not Break Invariants

For example, inventory counts can be cached for fast display. However, the order confirmation step must verify and reserve stock using an atomic operation at the authoritative source. Caches can serve user experience; they should not be the final authority for a financial/inventory invariant if stale cache data could cause overselling.

## 12. Multi-Service Transactions

### 12.1. Why Local Transactions Cannot Span the Whole System

In microservices, Order Service, Inventory Service, and Payment Service may own separate databases. A SQL transaction in Order DB cannot automatically roll back committed changes in Inventory DB or a transaction completed at a payment gateway.

If a workflow spans multiple services, intermediate states, orchestration, and recovery must be designed.

### 12.2. Distributed Transactions and Two-Phase Commit

Two-phase commit (2PC) coordinates multiple resource managers:

1. **Prepare:** the coordinator asks participants to prepare to commit and hold the required state.
2. **Commit/Abort:** if all participants are ready, the coordinator instructs commit; if any participant refuses, the coordinator instructs abort.

The advantage is providing atomic commit across participants when all components properly support the protocol.

Costs and risks:

- The coordinator or a participant can fail during the decision phase.
- Transactions can enter an in-doubt state and hold resources.
- Network round-trips and lock durations increase.
- All participating systems must support the protocol and recovery operations.
- Unsuitable for keeping transactions open across user interactions or long network calls.

Do not assume 2PC is the best choice for every multi-service workflow.

### 12.3. Saga

A Saga splits a workflow into multiple local transactions. Each step can have a compensating action if a later step fails.

Order placement example:

1. Create order in `PENDING` status.
2. Reserve inventory.
3. Request payment authorization.
4. Confirm the order.
5. If payment fails, release inventory and mark the order failed.

Compensation is a new business action aimed at restoring an acceptable state; it is not a physical rollback of every side effect. For example, an already-sent email cannot be "recalled", and a refund may be a new transaction with fees/delays.

Sagas require durable workflow state, timeouts, retries, idempotency, duplicate event handling, and reconciliation processes when compensation fails.

### 12.4. Transactional Outbox

When a service must both update a database and emit an event, there is a risk that the commit succeeds while publishing fails, or publishing succeeds and the transaction rolls back.

The transactional outbox solves this by writing business data and the outbox event in the same local transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id;

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :event_id, :order_id, 'OrderConfirmed', :payload, CURRENT_TIMESTAMP
);

COMMIT;
```

A relay reads the outbox and publishes messages after commit. The relay can publish duplicates if an ACK is lost, so consumers must be idempotent by event ID. Outbox guarantees events are saved alongside business changes; it does not automatically create end-to-end exactly-once delivery across all brokers and consumers.

### 12.5. Choosing 2PC or Saga?

- Use a local transaction if the data belongs to the same database boundary.
- Consider 2PC when atomic commit across resources is a hard requirement, participants support the protocol, and latency/availability trade-offs are acceptable.
- Consider Saga when workflows are long, span independent services, and the business can express compensating steps/intermediate states.
- Use outbox to persist events durably alongside local changes.
- Regardless of choice, idempotency, timeouts, observability, and reconciliation are still required.

## 13. Selection Matrix by Workload

| Workload | Transaction/Consistency Needs | Acceptable Latency | Often Suitable Architecture Direction |
|---|---|---|---|
| Internal money transfer | Atomic debit/credit and ledger updates; balance protection | Can wait for strong confirmation within reasonable bounds | ACID transactions in authoritative store; concurrency control and idempotency |
| Seat/room reservation | One resource cannot be confirmed for two guests | Can reject/wait when state cannot be verified | Atomic reservation, unique/conditional updates, clear lease/expiry |
| Product catalog | Read-heavy, infrequent writes; short-term stale cache acceptable | Seconds may fit depending on price/stock | Primary for updates, cache/read replicas for non-authoritative reads |
| Feed/comments | Causal order within a thread can matter; global convergence not always needed | A few seconds acceptable | Event-driven, causal/read-your-writes where needed, eventual consistency for fan-out |
| Telemetry/events | Fast ingestion, duplicates possible, aggregated later | Can process in batch/stream | Append/event ingestion, idempotent processing, partitioning and aggregation |
| BI reports | Point-in-time snapshots, immediate latest data not mandatory | Minutes/hours per SLA | Warehouse/replicas, ETL/ELT, and reconciliation |
| User profile | Users need to see changes they just made; secondary data can lag | Read-your-writes often helpful | Primary/sticky session or version-aware replica reads |
| Price/stock at checkout | Stale data causing wrong sales commitments unacceptable | Wait to check authoritative state | Re-verify and reserve atomically at authoritative source |

These are common directions, not rigid formulas. A single workload can need multiple read/write paths with different guarantees.

## 14. Case Study: Choosing a Solution for a Ticketing System

Suppose the system has three functions:

- Search events and view seat maps.
- Hold a seat for a period while the user pays.
- Confirm the ticket after payment succeeds.

### 14.1. Write Invariants

- A seat cannot have two active reservations at the same time.
- Expired reservations can be released.
- A payment provider transaction can be applied only once.
- A ticket is confirmed only when the reservation is valid and payment is verified.
- An old event cannot revert a confirmed reservation back to pending.

### 14.2. Classify Consistency Levels

- Event search/seat map: can use read replicas/caches with short lag, as it is a reference screen.
- Holding a seat: must check authoritative state and update atomically.
- Payment: use idempotency keys, payment state, and provider reconciliation.
- Displaying newly bought tickets: needs read-your-writes so buyers see their own results.

### 14.3. Seat Holding Model

```sql
BEGIN;

UPDATE seats
SET reservation_id = :reservation_id,
    reserved_until = :expires_at,
    status = 'RESERVED'
WHERE seat_id = :seat_id
  AND (
      status = 'AVAILABLE'
      OR (
          status = 'RESERVED'
          AND reserved_until < CURRENT_TIMESTAMP
      )
  );

-- Succeeds only if exactly one row is updated.
-- Otherwise, the seat was already held/confirmed by another request.

INSERT INTO reservations (
    reservation_id, seat_id, customer_id, status, expires_at
)
VALUES (
    :reservation_id, :seat_id, :customer_id, 'PENDING', :expires_at
);

COMMIT;
```

This illustrative example needs appropriate constraints/design so seats and reservations do not diverge; check row counts and handle every branch in the transaction. The DBMS can use row locks, conditional updates, or unique constraints on active reservations depending on the model.

### 14.4. Payment Lives Outside the Seat-Holding SQL Transaction

A suitable workflow:

1. Commit the reservation with an expiry.
2. Send payment request with an idempotency key.
3. Receive payment callback/event.
4. Verify signature and status from the provider.
5. In a local transaction, verify the reservation is still valid, record the payment result, and confirm the ticket.
6. If failed/expired, run compensation: cancel reservation or refund per policy.
7. Reconcile cases of delayed or lost callbacks.

If payment succeeds after the reservation expired and the seat was sold to someone else, this is a business case requiring handling rules (refund, seat exchange, or review)—it cannot be solved merely by raising the isolation level.

### 14.5. Choosing Latency by Step

Search can return fast from cache. Reserve needs an authoritative transaction, which can be slightly slower. The payment provider has its own latency and failures; the UI should show a processing status instead of assuming instant synchronous completion. Confirmed tickets need reads with read-your-writes semantics.

This separation places strong consistency where invariants are protected, and accepts stale data where consequences are lower.

## 15. Data Requirements for Multi-Region Systems

### 15.1. Single Leader or Multi-Leader?

- **Single leader/primary:** centralized writes simplify update ordering and invariants, though requests from distant regions can be slower and failover needs design.
- **Multi-leader:** writes are closer to users, but the same data can be updated in multiple places; requires conflict resolution and protecting global invariants.
- **Leader per partition/shard:** each data group has its own leader, improving locality, though multi-shard transactions are more complex.

Do not choose multi-leader merely to cut latency if the same resource can be concurrently updated across multiple regions.

### 15.2. Partition Data by Ownership

Data can be partitioned by tenant, account, region, or aggregate so most transactions occur within a single shard/region. Choosing a partition key must consider:

- Which data do operations usually access together?
- Are there hot keys or skewed distributions?
- Are cross-partition transactions required?
- Can tenants/partitions be moved?
- Do residency or locality rules restrict data placement?

Good partitioning reduces cross-node coordination, but does not automatically satisfy all consistency requirements.

### 15.3. Failover and Fencing

When an old primary loses connectivity, the system must prevent both the old primary and the new primary from accepting writes simultaneously (split brain). You need leader election, leases/epochs/fencing tokens, or equivalent mechanisms supported by the DBMS/cluster.

Switching a DNS endpoint to a new node is not enough if the old node can still receive requests. Failover must confirm which node has write authority and how to handle ambiguous transactions.

## 16. How to Write Testable Requirements

Avoid vague phrases like "strong consistency", "low latency", or "high availability" without specifying scope.

Concrete examples:

| Vague Requirement | Testable Requirement |
|---|---|
| Data must be fresh | After updating a profile successfully, a read by the same client must see the version just written. |
| Seat booking must be safe | Under all concurrent tests, at most one active reservation is confirmed per `seat_id`. |
| Near real-time reports | 99% of source changes appear in the dashboard within 60 seconds. |
| Database must be fast | Product read p95 is under 150 ms at target load and p99 is under 400 ms. |
| System must survive region loss | When one region is lost, search continues working; seat confirmation may reject rather than create uncertain bookings. |
| No lost transactions | Every transaction acknowledged per the durability contract must be recoverable within the defined RPO. |

Numbers are illustrative examples; they must be determined from actual needs and benchmarks.

## 17. Testing Consistency, Transactions, and Latency

### 17.1. Concurrency Testing

Run multiple concurrent clients targeting the same invariant:

- Multiple users holding the same seat.
- Two requests debiting the same balance.
- Two workers processing the same event.
- Two transactions updating status conditionally at the same time.

Verify the final outcome and side-effect count, not just whether each request returned HTTP 200.

### 17.2. Testing Stale Reads

After a write, read from the primary, same-region replicas, cross-region replicas, caches, and API read models. Measure the time until every required place sees the new version. Verify read-your-writes and monotonic reads if promised.

### 17.3. Testing Network Partitions and Node Failures

Verify behavior when:

- Connectivity drops between application and database.
- Connectivity drops between primary and replica.
- A replica slows down or stops responding.
- Leader failover occurs while a transaction is in flight.
- The client loses the ACK right after `COMMIT`.
- A consumer processes an event, loses the ACK, and receives the event again.

Document which operations are accepted, which are rejected, and how ambiguous outcomes are queried.

### 17.4. Latency and Throughput Benchmarking

Measure p50/p95/p99 at normal load and peak load. Separate connect, pool wait, query, lock wait, commit, and replication acknowledgment where possible. Benchmarks must use realistic data and distributions, not empty tables or warm-only caches.

### 17.5. Recovery Testing

- Restore backups.
- Promote replicas.
- Verify log/event replay.
- Reconcile committed and ambiguous transactions.
- Verify side effects are not executed twice.
- Measure actual RPO/RTO against targets.

## 18. Comprehensive Decision Matrix

Before choosing a solution, score each option against these criteria:

| Criterion | Evaluation Question |
|---|---|
| Atomicity | Are transactions available for all changes that must succeed together? |
| Isolation | Are invariants protected when multiple requests compete? |
| Read consistency | Does the client need strong, read-your-writes, causal, or eventual consistency? |
| Staleness budget | How stale can data be at most, and in which flows? |
| Commit durability | When is returning success allowed? Is synchronous replica/quorum required? |
| Latency | Are p95/p99 met in user regions and at target load? |
| Availability | When a node/region fails, which operations continue and which must reject? |
| Conflict handling | If multiple sites write, how are conflicts resolved? |
| Distributed workflow | Are 2PC, Saga, outbox, or only local transactions needed? |
| Operations | Can it be backed up, restored, failed over, monitored, and debugged? |
| Cost | What are the compute, storage, network, replica, and operational costs? |
| Portability | Is there heavy dependence on vendor-specific APIs/consistency semantics? |

The option with the highest score on every criterion is not automatically the right choice. Identify mandatory criteria, trade-off criteria, and acceptable thresholds.

## 19. Common Mistakes

| Mistake | Consequence | Appropriate Practice |
|---|---|---|
| Choosing a DB before writing invariants | Architecture fails to protect critical rules | Write invariants and transaction scope first |
| Equating ACID consistency with distributed consistency | Confusing valid constraints with reading the latest version | Specify both requirements separately |
| Assuming Serializable is always required for every query | Reduces throughput and adds unnecessary retries | Choose isolation by anomaly/invariant |
| Assuming Repeatable Read behaves identically across all DBMSs | Surprises around phantoms/write skew | Verify semantics and test on the specific engine |
| Reading a replica immediately after write without guarantees | Users see stale state | Read-your-writes routing/version tokens |
| Choosing eventual consistency without a conflict policy | Replicas may fail to converge meaningfully for the business | Versioning, merge rules, and reconciliation |
| Thinking quorum $R + W > N$ guarantees linearizability | Can overlook concurrent writes and protocol semantics | Read the specific algorithm's guarantees |
| Calling external APIs inside a long transaction | Holds locks/connections, increases latency | Stateful workflows, Sagas, and outbox |
| Retrying requests with a new key after a timeout | Creates duplicate transactions | Keep the same operation/idempotency key |
| Using cache as the source for inventory decisions | Can oversell or confirm invalidly | Check authoritative state at commit |
| Benchmarking averages only | Hides tail latency and peak load | Measure percentiles and realistic workloads |
| Testing only the happy path | Misses partitions, failover, and ambiguous commits | Fault injection and recovery testing |

## 20. Solution Selection Process

You can follow this sequence in a project:

1. List critical read/write business operations.
2. Write invariants and determine consequences if violated.
3. Group changes requiring atomicity into transaction boundaries.
4. Identify anomalies to prevent and appropriate isolation.
5. Classify data by consistency model and staleness budget.
6. Set target latency, throughput, availability, RPO, and RTO.
7. Choose topology: single-region, primary/replica, sharding, or multi-region.
8. Evaluate sync/async replication and failover behavior.
9. Design cross-service workflows: local transactions, outbox, Saga, or 2PC.
10. Benchmark and run failure tests under realistic load.
11. Evaluate operability, recoverability, security, and cost.
12. Document decisions, trade-offs, assumptions, and revisit criteria.

```mermaid
flowchart TD
    A["Business requirements and workload"] --> B["Write invariants"]
    B --> C["Define transaction boundaries"]
    C --> D["Choose isolation / concurrency control"]
    D --> E["Define consistency and stale-read budget"]
    E --> F["Set latency, availability, RPO/RTO"]
    F --> G["Choose topology and replication"]
    G --> H["Design distributed workflows"]
    H --> I["Benchmark and failure testing"]
    I --> J{"Meets criteria?"}
    J -->|"No"| K["Adjust assumptions / architecture"]
    K --> C
    J -->|"Yes"| L["Document decision and operate"]
```

## 21. Case Scenarios

**Scenario 1 — Money transfer.** Two accounts reside in the same database. A transaction must debit the sender and credit the receiver. Which changes belong inside the transaction?

**Hint:** both balance updates and the ledger/transfer record must commit as one unit. Add balance checks, concurrency control, and idempotency for repeated requests.

**Scenario 2 — Seat map display.** The seat map can lag by 2 seconds, but seat confirmation must never duplicate. Do both flows need the same consistency level?

**Hint:** no. The view screen can use a cache/replica with a staleness budget; the reserve operation must check authoritative state and update atomically.

**Scenario 3 — Read replica.** A user updates their address, the API writes successfully, but the next GET request reads a replica and returns the old address. Which guarantee is missing?

**Hint:** read-your-writes. You can route the session to the primary, use version tokens, or wait for the replica to apply the newly written version.

**Scenario 4 — Write skew.** Two doctors are on call for the same shift. Each transaction sees two doctors still on call and lets one take leave; the result leaves nobody on call. Why might snapshot reads be insufficient?

**Hint:** two transactions update different rows yet violate a shared invariant. Serializable isolation, locks/coordination, or a data model that exposes the conflict is needed.

**Scenario 5 — Dashboard.** A business dashboard accepts 5-minute data lag but requires p95 under 1 second. Which requirement should be prioritized?

**Hint:** read from a warehouse/replica or precomputed aggregates; a 5-minute freshness SLA allows decoupling analytics from OLTP transactions.

**Scenario 6 — Network outage between regions.** Region A cannot reach Region B. What can happen if seat bookings for the same event occur in both regions?

**Hint:** if both regions accept writes independently, the same seat can be confirmed twice. You can designate one leader/owner for the resource or reject confirmations in regions unable to coordinate.

**Scenario 7 — Distant synchronous replica.** Commits must wait for a replica thousands of kilometers away. What happens to latency?

**Hint:** network round-trips and replica flush/apply/ack time add directly to the commit path. Measure p95/p99; consider closer replicas, a different acknowledgment quorum, or ownership partitioning.

**Scenario 8 — Async failover.** The primary commits and then fails before the replica receives the last transaction. What is the risk?

**Hint:** some acknowledged writes can be lost when promoting the replica. RPO depends on replication lag and failover policy; publish the durability contract clearly.

**Scenario 9 — Outbox.** A service updates an order and then publishes an event directly. The database commit succeeds, but the broker is unavailable. What can happen?

**Hint:** the order status changed, but the event was never emitted. Write to an outbox in the same transaction and relay after commit; consumers handle events idempotently.

**Scenario 10 — Saga.** Payment has been captured, but reserving inventory fails. Can the payment be rolled back using SQL `ROLLBACK`?

**Hint:** no. That is an external side effect. You need compensation such as void/refund via the provider API, workflow state tracking, and reconciliation.

**Scenario 11 — Quorum.** A team has $N=5$, $W=3$, $R=3$ and concludes they have linearizability because $R+W>5$. Is that conclusion sufficient?

**Hint:** not yet. Quorum overlap does not by itself define concurrent write ordering or read semantics. Inspect the protocol, versioning, leader/fencing, and conflict handling.

**Scenario 12 — Eventual consistency.** Two regions update an address profile during a partition. When connectivity recovers, what must the system do?

**Hint:** apply a business-meaningful conflict policy, version/causal metadata, or review. Do not simply pick the larger timestamp if clocks can skew or updates have distinct meanings.

**Scenario 13 — Overly long transaction.** An application opens a transaction, calls the payment provider, and waits 8 seconds. What are the potential consequences?

**Hint:** holds connections/locks for a long time, increases contention and timeouts. Split the workflow into durable states, external non-DB calls, and short local transactions.

**Scenario 14 — Ambiguous commit.** A client disconnects after `COMMIT` and does not know whether the transaction succeeded. How do you avoid creating the transaction twice?

**Hint:** look up using the same operation ID/idempotency key; do not generate a new key for the same intent. Store the result and key inside the business transaction when possible.

**Scenario 15 — Choosing isolation.** An aggregate reporting screen does not write data, yet runs long queries. Must it use Serializable?

**Hint:** not by default. Determine snapshot/freshness requirements and whether any anomaly affects the report; use appropriate isolation to avoid unnecessary cost.

## Summary

**Transaction, consistency, and latency requirements must be determined per business workflow before choosing a DBMS or architecture.** Start from invariants, identify changes needing atomicity, choose isolation to protect against concurrency, and determine whether clients require strong consistency, read-your-writes, causal consistency, bounded staleness, or eventual consistency.

Replication and topology further determine latency, RPO, and failure behavior across nodes/regions. Synchronous replication can increase durability per configuration while adding round-trips; asynchronous replication typically lowers latency while introducing windows for stale reads and failover data loss. CAP/PACELC frame trade-offs during partitions and normal operation, but practical decisions must be written as testable behaviors.

For multi-service workflows, local transactions combined with outbox/Sagas usually require explicit state tracking and compensations; 2PC fits only when cross-participant atomic commit is strictly required and coordination overhead is acceptable. **A good solution protects critical invariants, meets committed staleness and latency bounds, and remains operable and recoverable across expected failure scenarios.**
