# Message Queues, Duplicate Processing, and Delivery Guarantees

Imagine an online store that has just created order `O100`. After saving the order, the sales service wants to emit an event so other systems can deduct inventory, send an email, update analytics, and prepare shipping. Instead of calling all four systems sequentially and waiting for every one of them to finish, the service can **publish a message to a queue or event distribution system** for workers to process later.

This model makes components less coupled to one another's response times, but it introduces a difficult question:

> If a worker successfully deducts inventory and then loses its connection before reporting "processed," should the message delivery system send that message again?

If it **does not resend**, a real failure before processing can lose work. If it **does resend**, the same work may be performed twice. Therefore, a proper design does not stop at "having a queue"; it must distinguish between **message delivery guarantees, data durability, duplicate processing, atomicity, and business effects**.

~~~text
                        Message: OrderCreated
                                |
                                v
 [Order Service] ----publish---> [Broker / queue / log]
        |                               |
        |                               +--> [Consumer A] --> update inventory
        |                               |
        |                               +--> [Consumer B] --> send notification
        |                               |
        |                               +--> [Consumer C] --> analytics data
        v
    Orders database

Questions the system must answer:
- What if publishing fails after the DB has committed?
- What if the broker received the message but the producer did not receive the ACK?
- What if the worker committed the side effect but the ACK was lost?
- What if a message arrives late, duplicated, out of order, or cannot be processed?
~~~

The lesson **"Message Queues, Duplicate Processing, and Delivery Guarantees"** belongs to the **Distributed Systems** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. Its content connects foundations of logic, algorithms, correctness, networking, operating systems, databases, and complexity to systems with multiple processes or machines communicating via messages.

We use illustrative SQL and Python pseudocode examples; we do not assume that any specific broker or DBMS always exhibits identical behavior. Terms such as *at-most-once*, *at-least-once*, *exactly-once*, *acknowledgment*, *idempotency*, *transactional outbox*, *dead-letter queue*, and *backpressure* will be explained through clear failure boundaries. No additional academic notes outside the scope of the course are provided.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **message queues** are used and distinguish synchronous from asynchronous communication.
2. Distinguish **producer, broker, queue, topic, partition, consumer, consumer group**, and message metadata fields.
3. Describe the lifecycle **publish → durable acceptance → delivery → processing → acknowledgment/offset commit**.
4. Distinguish **publisher acknowledgment**, **consumer acknowledgment**, **business commit**, and **retention**.
5. Explain **at-most-once**, **at-least-once**, and the conditional scope of **exactly-once** guarantees.
6. Analyze failure windows that lead to **lost messages, redeliveries, duplicate processing, partial outcomes, or out-of-order execution**.
7. Design an **idempotent consumer** based on business keys, state, and unique constraints.
8. Explain the **transactional outbox** pattern to avoid the failure of writing to the DB without publishing the event.
9. Explain the **inbox/deduplication table** pattern and why deduplication and business updates should reside in the same transaction when appropriate.
10. Distinguish **message retry**, **business operation retry**, and cases where a side effect has already occurred outside the DB.
11. Design **bounded retries, exponential backoff, jitter, poison-message handling**, and a **dead-letter queue (DLQ)**.
12. Identify **ordering** guarantees, key-based partitioning, event version handling, and throughput limits.
13. Understand **consumer groups, fan-out, competing consumers, checkpoints/offsets, visibility timeouts, and leases** depending on the broker model.
14. Interpret metrics such as **queue depth, consumer lag, age of oldest message, retries, DLQ, throughput, and latency**.
15. Use **backpressure** to prevent producers from generating work faster than consumers can process it.
16. Distinguish **broker durability and consistency** from consistency in the DB and external systems.
17. Define an evolvable contract for **event schema, event_id, aggregate_id, version, and correlation_id**.
18. Design test scenarios for failures, duplicate processing, and crash recovery to verify business invariants.
19. Choose queues/logs/streams, parallelism levels, and retry policies based on workload characteristics rather than slogans.
20. State the boundaries of end-to-end guarantees: a message being delivered once **does not automatically mean** an email, payment, or inventory deduction happens only once.

## 2. Why Do Distributed Systems Need Message Queues?

### 2.1. Synchronous Calls: Easy to Understand but Time-Coupled

A service might process an order as follows:

~~~text
Client ──HTTP──> Order Service
                  |
                  ├──HTTP──> Inventory Service
                  ├──HTTP──> Email Service
                  ├──HTTP──> Analytics Service
                  └──HTTP──> Shipping Service
                  |
                  v
              HTTP response
~~~

If it must wait sequentially for all four systems, response latency can grow close to the sum of all call durations plus processing and network overhead. If the Email Service is failing or too slow, order creation may be blocked even though saving the order succeeded.

Synchronous execution is not inherently wrong: steps that require immediate results, atomic constraints, or direct user feedback may need a synchronous/transactional design. However, when many tasks **can complete later** and have a retry policy, a message queue can reduce coupling between services.

### 2.2. Asynchronous Sending via a Broker

~~~text
Client → Order Service → [Order DB] → Publish event → [Broker]
        ← response                                  |
                                                  ├─ Inventory worker
                                                  ├─ Notification worker
                                                  └─ Analytics worker
~~~

The Order Service can respond once the core business logic has committed according to its contract, while secondary tasks complete later. This improves **time decoupling**: the producer does not need to wait for consumers to finish executing every task.

However, the critical question is **what does "order accepted" mean?** If the business promises that the order has been durably saved and the event is guaranteed to have a delivery path, an appropriate transaction/outbox or consistency mechanism must be designed. A fire-and-forget publish call does not fulfill that promise on its own.

### 2.3. Common Benefits

- **Time decoupling:** producers and consumers do not need to be active at the exact same moment.
- **Bounded burst absorption:** the queue temporarily stores incoming work when arrival rates spike.
- **Worker scaling:** multiple consumers can share the load when jobs are independent.
- **Conditional retries:** handles transient failures without forcing the client to hold an open connection.
- **Independent deployment:** the email worker and analytics worker can evolve on separate release cadences.
- **Event reuse:** a single order change can be consumed by multiple interested systems according to the supported topology.

These are **design capabilities**, not automatic guarantees provided simply by adding a queue. A non-durable queue can lose messages; a capacity-bounded broker can become overloaded; a non-idempotent consumer can cause duplicate side effects.

### 2.4. Trade-Offs and Costs

- Data may be **eventually consistent** rather than immediately synchronized across services.
- It becomes harder to trace a single request across multiple components.
- Ordering, versioning, retries, poison messages, and DLQs must be managed.
- Message retention, consumer lag, capacity, and security must be operated.
- Handling "event success" may require transactions, idempotency, and reconciliation.
- Broker, operational, monitoring, and schema evolution costs increase.

If a small feature has two functions running inside the same process and requiring a shared transaction, adding a broker can sometimes make the system **more complex without adding value**.

## 3. Components and Delivery Models

### 3.1. Producer

A **producer** creates and sends messages to a broker. A producer can be a web API, a batch job, another worker, or a CDC (*change data capture*) system.

Messages often carry **immutable facts about an event that already happened**, such as "Order O100 has been confirmed," rather than arbitrary requests like "modify table X with SQL statement Y." Some queues also use **command/job messages** instructing a worker to perform work; it is important to distinguish these two meanings.

### 3.2. Broker

A **message broker** receives, stores, or forwards messages according to its protocol and configuration. It may provide queues, topics, partitions, routing keys, retry/delivery policies, retention, consumer offsets, or acknowledgments.

Do not assume **every broker** provides a durable log, transactions, historical replay, strict FIFO, and exactly-once semantics. Features, limits, and terminology differ across products.

### 3.3. Queue with Competing Consumers

In a common work-queue model:

~~~text
                    [Queue Q]
Producer ──────────────┬───────────────┐
                       |               |
                     Worker 1        Worker 2
                       |               |
                  A job can be delivered
                  to one worker in the group
~~~

The goal is **work distribution**. If the same message is redelivered after a failure, another worker may receive it; "a job goes to one worker at a time" does not mean **it will only ever be delivered once**.

### 3.4. Publish/Subscribe and Fan-Out

In a topic/pub-sub model:

~~~text
                    [Topic: OrderCreated]
                               |
                   +-----------+-----------+
                   |           |           |
                Group A     Group B      Group C
                Inventory   Email        Analytics
~~~

Each **independent subscription/group** can receive a logical copy of the same event. Within a competing-consumers group, members typically split the jobs or partitions owned by that group.

**Two different groups** processing the same event is not a "duplicate bug": it is intentional fan-out. By contrast, **the same group performing a side effect twice unexpectedly** is a duplicate-processing problem that must be prevented.

### 3.5. Traditional Queue vs. Append-Only Log

Two common implementation models differ as follows:

| Aspect | Job-Oriented Work Queue | Partition-Ordered Log/Stream |
|---|---|---|
| Primary data | Pending jobs waiting to be processed | Records with an offset/position per partition |
| Consumer progress | ACK/delete/hide job per policy | Offset/checkpoint per consumer group |
| Replay after processing | Depends on retention/dead-letter/requeue | Can replay while records remain in the log |
| Load sharing | Multiple workers pull/receive jobs | Multiple workers share partitions within a group |
| Ordering | May be FIFO within a guaranteed scope | Typically ordered within each partition |
| Record retention | Depends on ack, TTL, durability | Depends on time/size retention and compaction |
| Duplicates | Can occur on retry/redelivery | Can occur on retry/replay/late offset commit |

These are **generalized models**, not an evaluation of any specific product. Some brokers combine multiple characteristics.

### 3.6. Message Metadata and Payload

An example event:

~~~json
{
  "event_id": "evt-7c21",
  "event_type": "OrderConfirmed",
  "schema_version": 1,
  "aggregate_id": "O100",
  "aggregate_version": 3,
  "occurred_at": "2026-11-28T08:15:00Z",
  "correlation_id": "req-81d4",
  "payload": {
    "order_id": "O100",
    "customer_id": "C01",
    "items": [
      {"product_id": "P01", "quantity": 2}
    ]
  }
}
~~~

The fields serve different purposes:

- `event_id`: identifies **one logical event** to recognize redelivered copies.
- `event_type` and `schema_version`: help consumers interpret the payload.
- `aggregate_id`: the order or entity the event pertains to, which can serve as a partition key.
- `aggregate_version`: a sequential version number **per entity** if guaranteed by the producer.
- `occurred_at`: the timestamp when the event was recorded under defined rules; does not by itself establish global order.
- `correlation_id`: links steps in a request trace.
- `payload`: the event data, which should contain only the fields required by the contract and privacy policies.

Do not place secrets, tokens, or unnecessary personal data in messages just because the broker is "internal." Events may be retained and replayed far longer than HTTP requests.

### 3.7. Events and Commands Differ

**Event:** describes something that has happened, such as `OrderConfirmed`. It can be consumed by multiple services, and each consumer decides how to react.

**Command:** requests that work be performed, such as `SendInvoiceEmail(order_id)`. It usually has a specific owner responsible for executing it and can fail depending on current state.

The same event may trigger multiple commands; do not collapse "order confirmed" and "email sent" into a single state simply because both pass through a queue.

## 4. Message Lifecycle and ACK Milestones

### 4.1. Producer ACK Is Not Consumer ACK

~~~text
Producer                 Broker                  Consumer
   |                       |                         |
   | -- publish(msg) ----> |                         |
   | <--- broker ACK ----- |                         |
   |                       | -- deliver(msg) ------> |
   |                       |                         | process / DB commit
   |                       | <--- consumer ACK ----- |
   |                       |                         |
~~~

**Publisher acknowledgment** typically indicates that the broker has accepted the message according to the **broker's configured guarantee**. It does not mean the consumer has run or the email has been sent.

**Consumer acknowledgment/offset commit** typically indicates that the consumer has reported progress according to the protocol. It does not by itself prove the DB transaction committed if the application ACKs at the wrong time.

### 4.2. "Broker Received" Can Have Multiple Durability Levels

The guarantee behind a publisher ACK depends on the broker and its configuration:

- The message may only be in a node's memory.
- It may have been written to a local journal/log.
- It may have been confirmed by the required replicas/quorum.
- It may still require an fsync flush or other durability constraints.
- Managed service providers may define their own durability contracts.

Therefore, **never equate an ACK with "messages can never be lost."** Always inspect the real system's contract: persistence, replication, quorum, retention, failure model, and acknowledgment policy.

### 4.3. ACKing Too Early Risks Losing Work

~~~text
Consumer receives message
  ├─ ACK immediately
  ├─ begins DB update
  └─ crashes before commit
~~~

The broker believes the message has been processed (or the checkpoint has moved past it), yet the business effect never occurred. Without another replay or recovery mechanism, **work can be lost**.

### 4.4. ACKing After Commit Reduces Lost Work but Creates Duplicates

~~~text
Consumer receives message
  ├─ writes to DB and COMMITs successfully
  ├─ crashes before ACK
  └─ broker/redelivery delivers message again
~~~

Redelivery may cause a worker to attempt the DB update **a second time**. This failure window cannot be eliminated simply by moving the ACK around the COMMIT when the broker and the DB are two independent transactional systems.

The common solution is to **ACK after persisting the business effect**, combined with an **idempotent/deduplicating consumer**. In more tightly integrated setups, an end-to-end transaction mechanism may be used within the scope supported by the actual platform.

### 4.5. Consumer ACK and Log Offsets

A work queue may use per-message `ACK/NACK`; a log consumer typically uses `commit offset/checkpoint` to mark progress.

For example, a partition stores offsets 100, 101, and 102. If a consumer has processed 100 and 102 but has not finished 101, **committing progress past 101** can cause 101 to be skipped upon recovery, depending on the protocol and coordination mechanism. When processing in parallel, you must use a strategy that tracks the **contiguous completed offset** or a broker-supported tracking mechanism, rather than committing the highest number just because one job finished first.

### 4.6. ACK Does Not Necessarily Delete the Message Physically

In a log-based system, an offset commit only records a consumer group's progress; the record remains until retention or compaction cleans it up. In a work queue, an ACK may cause the job to be deleted or hidden according to policy.

Do not apply a blanket rule like "ACK means delete the message" to all brokers. **Delivery, durable storage, and historical retention are three distinct concepts that must be kept separate.**

## 5. Three Delivery Guarantees: Understanding Their Exact Scope

### 5.1. At-Most-Once

**At-most-once delivery** means a message is attempted to be delivered **no more than once** within a defined delivery scope; if a failure occurs, work may be **lost** rather than resent.

A simple model: the broker or consumer marks a message as received before processing and does not redeliver if the consumer crashes. Simplicity and avoiding redelivery-induced duplicates come at the cost of potential message loss.

**Do not infer that "at-most-once" means "guaranteed to be processed once."** It allows **zero executions**.

### 5.2. At-Least-Once

**At-least-once delivery** aims **not to give up** after a failure, so a valid message may be redelivered until progress is confirmed, under published availability, retention, and retry-policy conditions.

Advantage: reduces the risk of losing work if a consumer crashes before ACKing.

Trade-off: **duplicate delivery is normal behavior that must be anticipated**. Consumers must be safe if a message is processed again. If a message expires past retention, is routed to a DLQ, or hits a retry limit, one cannot unconditionally promise "every message will eventually succeed."

### 5.3. Exactly-Once: Always Ask "Exactly Once of What?"

A system may provide **exactly-once processing semantics** within a specific scope—for example, reading from a log, computing results, and writing to a destination log along with committing offsets in a platform-supported transaction.

However, that does not automatically guarantee that:

- An email arrives in a recipient's inbox exactly once.
- A timed-out external payment is not executed twice.
- A webhook sent to a third party does not cause a duplicate.
- A database separate from the broker receives all changes atomically by default.

**Exactly-once delivery, exactly-once processing, and exactly-once business effect are not the same guarantee.** You must specify system boundaries, where outcomes are recorded, transaction mechanisms, and failure conditions.

### 5.4. Comparison Table

| Semantics within Defined Scope | Can a Message Be Lost? | Can a Message Be Delivered Twice? | What Must the Consumer Do? |
|---|---|---|---|
| **At-most-once** | Yes, on failure | Model does not actively redeliver | Accept loss or design a recovery source |
| **At-least-once** | Aims to avoid loss while infrastructure conditions hold; not absolute | **Yes** | Idempotency, duplicate detection, retry policy |
| **Exactly-once (supported scope)** | Per platform contract | Internal retries may occur, but observable results within the committed scope are not duplicated | Understand transaction, state, and external side-effect boundaries |

**No single broker setting** magically turns all distributed side effects into "exactly once" under all failures.

### 5.5. "Effectively Once" Is an Application Design Outcome

If the broker delivers **at-least-once**, yet the consumer writes results to the DB using a **unique idempotency key** and an atomic transaction, the business effect in the DB can be **observed as having occurred once**.

For example, processing `OrderConfirmed(evt-7c21)` twice still ends with a single confirmation record and no double inventory deduction. This is practically referred to as an **effectively-once business effect in the DB**, under defined conditions.

The word "effectively" reminds us that the broker may still redeliver; safety comes from **application logic and data constraints**. If there are side effects outside the DB, a separate contract is required.

### 5.6. Correctness Matters More Than Marketing Labels

For each effect:

- **Writing reports:** can tolerate a few minutes of delay and rebuilding.
- **Updating inventory:** must not deduct twice for the same order.
- **Creating payments:** requires idempotency and reconciliation with the provider.
- **Sending notification emails:** duplicates may or may not be acceptable depending on the type; email is not the source of truth for order status.
- **Writing audit logs:** may require guaranteeing no omissions and deduplicating by event ID.

Choose the model based on **business invariants and the failure model**, not merely semantic labels.

## 6. Failure Windows Causing Lost Messages or Duplicate Effects

To reason accurately, track **the order of operations that have durably committed**, not just successful calls or timeouts in logs.

### 6.1. Producer Sends but Receives No ACK

~~~text
Producer                         Broker
   |                               |
   | ------ message M -----------> |  receives and stores M
   |                               |
   | <--- ACK lost on network -----X
   |
   | timeout → retry message M
   | ------ message M -----------> |  may append a second copy
~~~

A timeout **does not prove that publish failed**. If the broker received `M` but the ACK never reached the producer, retrying can create two records unless an appropriate idempotent producer or deduplication mechanism is in place. Keep a **stable event_id across retries of the same event** rather than generating a new event_id on each resend.

### 6.2. DB Commits Before Publish Succeeds

~~~text
Order Service:
  INSERT order O100
  COMMIT DB             → order already exists
  publish OrderCreated  → network/broker error
~~~

If you merely call publish after commit and ignore errors, downstream services **never learn that O100 exists**. This is the **dual-write problem**: wanting two changes in the DB and the broker to remain consistent. A properly designed transactional outbox or CDC is a common solution.

### 6.3. Publish Before DB Commit

~~~text
Order Service:
  publish OrderCreated(O100) → broker accepts
  INSERT/UPDATE order O100    → DB rolls back
~~~

Consumers may observe "order created" before the order actually commits, or even when the order never exists at all. Merely swapping the order of the two operations **does not fix** dual-write.

### 6.4. Consumer Commits DB Then Crashes Before ACK

~~~text
Broker                       Consumer                     DB
  | -- M -------------------> |                             |
  |                           | -- update order ----------> |
  |                           | <------- COMMIT OK --------- |
  |                           X crash / ACK never reaches broker
  | -- redeliver M ---------> | new worker                  |
~~~

If the new worker re-runs `UPDATE stock = stock - qty` without deduplication, inventory can be deducted **twice**. The worker needs a processed marker or unique key **committed together with the business effect**.

### 6.5. ACK Before Commit

~~~text
Consumer receives M
→ ACK M
→ crash
→ DB not written
~~~

The broker may treat `M` as complete and not redeliver it; the work is lost. In an at-least-once model, typically **ACK after the result has committed**, paired with duplicate handling.

### 6.6. Failure Boundary Table

| Failure Point | What May Have Happened | Risk | Protection Strategy |
|---|---|---|---|
| Before broker receives message | Not published yet | Lost event if ignored | Outbox/durable source and retry |
| Broker receives, ACK lost | Message stored, producer unaware | Duplicate publish | Stable Event ID/idempotent producer |
| Source DB commits, broker has not received | Order exists without event | Downstream misses update | Outbox/CDC |
| Broker has event, source DB rolls back | Event has no corresponding truth | Consumer acts on phantom state | Tie publishing to source commit |
| Consumer ACKs before DB commit | Progress ahead of effect | Lost work | ACK after commit |
| Consumer commits DB, ACK lost | DB changed, broker redelivers | Duplicate effect | Inbox/dedup in same transaction |
| External call times out | External party may have executed | Retry causes duplicate | Provider idempotency/reconciliation |
| Prolonged retries, retention expires | Message no longer available for replay | Incomplete workflow | DLQ/durable retry/alerting |

At every "crash" point, ask: **what has definitely committed; what remains unconfirmed; upon recovery, which component will retry?**

## 7. Sources of Duplicates and Meaning of Identity Keys

### 7.1. Producer Retries

A producer times out and resends even though the broker received the first attempt. An idempotent producer per broker contract can reduce duplicate records within a specific session/sequence scope, but you must still understand fencing, restart, and deduplication window conditions.

### 7.2. Broker Redelivery

A consumer takes too long, disconnects, or fails to ACK; the broker redelivers the message according to policy. If a visibility timeout expires while worker A is still running, **worker B may start processing the same message concurrently with A**.

### 7.3. Consumer Restarts and Rebalances

In a log model, a consumer may complete a DB update and crash before committing its offset. Upon restart or partition reassignment, some offsets are re-read. This conforms to at-least-once semantics and **is not by itself a broker bug**.

### 7.4. Intentional Replays

When rebuilding projections or fixing bugs, a system may replay millions of historical events. A consumer written to "add to a running total" without idempotency or a rebuild mode can **double-count data**.

### 7.5. Producer Creates Two Distinct Events for One User Request

~~~text
User clicks place order once
→ API creates O100 successfully
→ response is lost
→ client retries, API creates O101
→ events evt-A and evt-B have different IDs
~~~

Deduplicating by `event_id` **does not block** the two orders `O100` and `O101`, because in data terms these are **two distinct events and two real orders**. Protection must happen at the **order creation boundary** using a request idempotency key, a unique business key, or equivalent rule.

### 7.6. Distinguishing Types of IDs

| ID | Meaning | Should Not Be Used In Place Of |
|---|---|---|
| `event_id` | One logical event, preserved across redeliveries | Identifying every action on an order |
| `order_id` / `aggregate_id` | One business entity | Identifying every event of that entity |
| `idempotency_key` | One request intent across retries | A random tracing ID generated per request |
| `aggregate_version` | Change order within an aggregate per contract | A global clock or total order |
| `correlation_id` | Links trace steps across services | A business uniqueness key |

Two valid events `OrderConfirmed(O100)` and `OrderCancelled(O100)` share the same `order_id` but have different `event_id`s. Deduplicating solely by `order_id` would cause the consumer to drop the cancellation.

### 7.7. One Event Reaching Multiple Consumers Is Valid Fan-Out

Inventory and Email can both read `evt-7c21` because they perform **two different types of effects**. Processed markers typically need a scope such as `(consumer_name, event_id)` or separate tables per consumer. A single system-wide marker keyed only by `event_id` would allow Inventory's mark to cause Email to skip the event.

### 7.8. Duplicate Delivery, Processing, and Effect Differ

- **Duplicate delivery:** the same event is delivered by the broker more than once.
- **Duplicate processing:** the worker re-runs code, potentially checking a marker and performing a no-op.
- **Duplicate business effect:** business state is modified a second time unintentionally.
- **Duplicate event creation:** upstream produced two distinct logical events for one intent.

A system may tolerate multiple deliveries and multiple processing attempts in order to guarantee **no duplicate effects**. Always state the exact scope of the guarantee.

## 8. Idempotency: Reprocessing Without Multiplying Effects

A function \(f\) is **idempotent** if, with respect to the state semantics under consideration:

\[
f(f(x))=f(x).
\]

In message processing, the usual goal is **redelivering the same event without creating additional business effects**.

### 8.1. SET vs. INCREMENT

~~~text
SET order.status = CONFIRMED
SET order.status = CONFIRMED
→ final state remains CONFIRMED

INCREMENT order.confirm_count BY 1
INCREMENT order.confirm_count BY 1
→ incremented twice
~~~

However, even `SET status` is not automatically safe against **an old event arriving after a newer event**: if the order is already `CANCELLED` and a stale `CONFIRMED` event arrives, overwriting it to `CONFIRMED` is an ordering bug. Idempotency for the same event and managing **version/state transitions** are two separate requirements.

### 8.2. Dedup Table and Unique Key

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(80) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The identifier `(inventory-reserver, evt-7c21)` applies only to the inventory worker's effect. The notification worker can maintain a separate marker for the same event.

### 8.3. Marker and Effect Must Share the Same Transaction

A processing pattern within a DB:

~~~text
RECEIVE message M(event_id=E)
BEGIN DATABASE TRANSACTION
    INSERT marker (consumer, E), UNIQUE constraint
    IF duplicate committed before:
         skip effect, end transaction, ACK
    VALIDATE business state
    UPDATE business rows once, with conditions
    IF business check failed:
         ROLLBACK, classify as business/transient failure
    ELSE:
         COMMIT
         ACK broker
~~~

If inserting the marker succeeds but the business update fails, **roll back the marker as well**. If the update succeeds and commits but the ACK is lost, redelivery encounters the duplicate marker and **does not apply the update again**.

### 8.4. Illustrative SQL for One Effect

~~~sql
BEGIN;

INSERT INTO processed_messages(
    consumer_name, event_id, processed_at
)
VALUES (
    'inventory-reserver', 'evt-7c21', CURRENT_TIMESTAMP
);

UPDATE inventory
SET available = available - 2,
    reserved  = reserved + 2
WHERE product_id = 'P01'
  AND available >= 2;

-- Application checks that updated row count = 1.
-- If = 0: ROLLBACK including the marker, handle per business state.
COMMIT;
~~~

These lines **are not a complete self-contained procedure for every DBMS**: you need the `inventory` table, unique-constraint error handling, affected-row checks, rollback handling, and a policy deciding whether insufficient stock is a business error or requires retry.

In a real inventory system, per-order/line reservations with a unique key may be used to ensure one order cannot reserve the same stock twice.

### 8.5. Do Not CHECK and Write in Two Separate Transactions

~~~text
Transaction A: INSERT processed_messages; COMMIT
Transaction B: UPDATE inventory; crash before COMMIT
~~~

If redelivery sees the marker already exists and skips, inventory **has never been deducted**. Reversing the order does not save it either: the effect may commit while the marker is not written, leading to double deduction.

There must be an **atomic commit** of the marker and the effect if they live in the same DB, or an equivalent mechanism per business contract.

### 8.6. Concurrent Races Require a Real Unique Constraint

Two workers might both observe the event as "unprocessed" via `SELECT` before either worker executes `INSERT`. Code like:

~~~text
IF NOT EXISTS(event_id):
    do_side_effect()
    INSERT marker
~~~

is **unsafe** if check/write/effect are not atomic. A DB-enforced unique key and an appropriate transaction can eliminate races at the DB boundary. An in-process lock does not protect workers running across multiple machines.

### 8.7. Keys Must Match the Business Scope

An order can have many events: Created, Confirmed, Cancelled, Refunded; all of them share the same `order_id`. Deduplicating broadly by `order_id` drops valid events. One event might also require multiple effects, such as two emails to two recipients; the key might need to be `(event_id, effect_type, recipient_id)` if that is the contract.

### 8.8. Marker Retention and Replay

If deduplication markers are kept for only 24 hours while replays can resend events a month later, old duplicates will no longer be detected. Marker retention must match the **redelivery window, replay/retention policy, and need to prevent duplicate side effects**.

If very long replays are required, a durable business key, aggregate version, reconciliation, or projection rebuild may be used instead of keeping every marker indefinitely.

### 8.9. Idempotency Does Not Prove Liveness

\[
\text{at-least-once delivery}
+
\text{unique idempotency key}
+
\text{atomic DB effect}
\Rightarrow
\text{at-most-one committed DB effect per key}.
\]

This formula does not by itself prove **there will be one successful commit**, because workers might stay broken forever or the event might be sent to a DLQ. Nor does it cover side effects at external services outside the transaction. Achieving **exactly one successful effect** additionally requires eventual success, a properly scoped key, and external system guarantees.

## 9. Transactional Outbox: Bridging DB Commit and Event Publishing Intent

An order-creation API needs to write to the DB and publish an event; the two systems typically **do not share a single transaction**. If the DB commits and publish fails, downstream misses the event; if publish happens first and the DB rolls back, downstream observes an event without a corresponding fact.

### 9.1. Core Idea

**Transactional outbox** writes **the business change and an intent-to-publish record** inside the same DB transaction. After commit, a relay or CDC worker reads the outbox to publish to the broker. If the API crashes after commit, the outbox remains durable evidence for retries.

~~~text
Order Service transaction:
    INSERT/UPDATE Orders
    INSERT OutboxEvents
    COMMIT
         |
         v
       Relay / CDC → broker → consumer
                |         |
                |       broker ACK
                v
        mark published / checkpoint
~~~

### 9.2. Example Schema

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(30) PRIMARY KEY,
    customer_id VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE outbox_events (
    event_id VARCHAR(80) PRIMARY KEY,
    aggregate_type VARCHAR(50) NOT NULL,
    aggregate_id VARCHAR(60) NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    event_version INTEGER NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP NULL
);
~~~

`published_at` indicates that the relay confirmed publishing according to policy, **not that every consumer has finished processing**.

### 9.3. One Transaction Writing Both Order and Event

~~~sql
BEGIN;

INSERT INTO orders(order_id, customer_id, status)
VALUES ('O100', 'C01', 'CONFIRMED');

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    event_type, event_version, payload, created_at
)
VALUES (
    'evt-7c21', 'Order', 'O100',
    'OrderConfirmed', 1,
    '{"order_id":"O100","customer_id":"C01"}',
    CURRENT_TIMESTAMP
);

COMMIT;
~~~

On rollback, both rows vanish; on commit, **both the business fact and the publishing intent** are saved together.

### 9.4. Duplicate Publish After a Relay Crash

~~~text
Relay publishes E → broker receives and returns ACK
Relay crashes before marking published_at
Another relay reads E again → publishes E a second time
~~~

This is a duplicate that can happen **even when the outbox is implemented properly**. You still need a stable `event_id`, producer idempotence within the scope supported by the broker, consumer deduplication, and proper retry handling.

### 9.5. Multiple Relays, Leases, and Retention

Multiple polling relays may pick up the same row. DB row claims/leases, locks, `SKIP LOCKED` (depending on DBMS), partitioning, or CDC can reduce duplicates. Nevertheless, the boundary between **broker ACK and DB checkpoint** can still produce resends.

Do not delete an outbox row before the broker confirms per contract. Cleanup and retention must consider replays, incident investigation, and reconciliation needs.

### 9.6. Capture Payload and Version at Commit Time

If the relay stores only `order_id` and reads `Orders` **later**, the order might already have transitioned from `CONFIRMED` to `CANCELLED`. The `OrderConfirmed` event would accidentally carry the new status. Store a snapshot or version sufficient to express **the exact event at the time it occurred**, rather than relying arbitrarily on current state.

### 9.7. Polling vs. Change Data Capture

- **Polling:** scans the outbox on a schedule; requires indexes, claims, retries, and cleanup; latency depends on the polling interval.
- **CDC:** reads committed changes from the DB transaction log when supported by the DBMS/tooling; requires checkpoints, schema compatibility, failover, and monitoring.

Both can redeliver; consumers still need duplicate handling. Do not choose a technique based solely on "fewer lines of code."

### 9.8. Outbox Ordering and Lag

If an order creates version 1 and then version 2, parallel relays and different partitions can cause version 2 to arrive before version 1. You need `aggregate_id/aggregate_version`, an appropriate partition key, and consumer versioning when ordering matters.

After the DB commits but before the relay publishes, the DB knows about the order while other services do not. This is an **intentional eventual-consistency window**; outbox lag should be measured and business status displayed accurately.

**Outbox protects the intent to publish an event; it does not make the entire system immediately consistent.**

## 10. Inbox: Protecting Consumer Outcomes When Messages Are Redelivered

### 10.1. Storing Processed Results in the Target DB

An inbox/deduplication table may look like:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(80) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Define `processed_at` as **the time the effect committed in the DB**, not when the worker first received the message.

### 10.2. Combining Marker, Effect, and Downstream Outbox

~~~text
Receive OrderConfirmed(E)
    |
    v
BEGIN DB TRANSACTION
    INSERT consumer_inbox(Inventory, E)   [unique]
    VALIDATE current business state
    INSERT StockReservation(order_id, ...)
    UPDATE available_stock with conditions
    INSERT outbox(InventoryReserved)       [if needed]
COMMIT
    |
    v
ACK inbound E
~~~

When the commit succeeds, all changes in **this DB** are saved alongside the marker. If the worker crashes before commit, the transaction rolls back and retries can proceed. If it commits and crashes before ACK, redelivery hits the unique key and **does not run the effect a second time**.

### 10.3. Duplicate Conflicts Must Be Handled Properly

If the key already exists **because a prior transaction committed successfully**, the worker can skip and ACK. However, if another transaction **currently holds the key** uncommitted, it must wait or resolve the conflict according to isolation/locking policy rather than skipping work while the state is still uncertain.

A two-step `SELECT NOT EXISTS` followed by `INSERT` is non-atomic and can race between two workers. **A DB unique constraint and an appropriate transaction** are stronger than an in-memory flag.

### 10.4. A Marker Does Not Replace Transactions with External Systems

Consider an email-sending worker:

~~~text
COMMIT inbox marker
CALL email provider
  ↳ worker crashes before call: email not sent, yet marker exists
~~~

Reversing the order is also dangerous:

~~~text
CALL email provider
COMMIT inbox marker
  ↳ crash after email: redelivery may send the email again
~~~

A provider supporting an **idempotency key** can help prevent an action from repeating under their contract. If the provider does not support one, you may need **durable send-intent, status lookup, reconciliation**, or accept controlled duplicate possibilities. Do not promise "exactly one email" without protection on the receiving side.

### 10.5. Inbox and Outbox Are Two Different Boundaries

- **Producer outbox:** commits business state and event-publishing intent together.
- **Consumer inbox:** commits event recognition and consumer DB effects together.
- **Consumer's downstream outbox:** commits the current effect and the intent to publish the next event together.

Each service guarantees only **local transactions**. Services communicate through the broker with retries and idempotency, not via an automatic distributed transaction across all machines.

### 10.6. Consumer ID Scope

If Inventory, Notification, and Analytics all read `evt-7c21`, the marker should distinguish the group/effect. `(consumer_name, event_id)` is one approach; when a single event produces multiple independent effects within the same consumer, you may need to add `effect_type/recipient_id`.

A key that is too broad drops valid events; a key that is too narrow allows duplicate effects.

### 10.7. Reconciling Inbox and Business Data

Having only a marker is insufficient to prove that an effect in an external system completed. An audit design can attach the business operation ID, `COMMITTED` status, version number, external request ID, and timestamp to the marker. When an inconsistency is detected, run **reconciliation against the source of truth** rather than blindly deleting all markers and replaying.

## 11. Retries, Backoff, Jitter, and Poison Messages

Retrying is a response to potential transient failures, **not a universal solution for all error types**.

### 11.1. Classify Errors Before Retrying

| Error | Example | Handling Strategy |
|---|---|---|
| **Transient** | DB timeout, API 503, network reset | Bounded retries, backoff, and observability |
| **Resource exhaustion / throttling** | API 429, pool full | Honor `Retry-After`/quota, shed/reduce load |
| **Malformed unprocessable payload** | Invalid JSON schema, missing required field | Quarantine/DLQ, fix producer/schema |
| **Permanent business violation** | Order already cancelled, negative quantity | Business response/compensation, do not retry infinitely |
| **State not ready yet** | Event B arrives before A, missing prerequisite | Buffer/reorder/wait with deadline or reconcile |
| **Unknown outcome** | Provider timeout after POST | Query status/use idempotency before retrying |
| **Consumer bug** | Code exception on every message of type X | Alert, deploy fix, hold in DLQ and replay |

Continuously retrying a data error that cannot self-heal can create a **poison-message loop** that clogs the entire queue.

### 11.2. Exponential Backoff

A common formula for attempt \(k\):

\[
d_k=\min(d_{\max},d_0\cdot 2^{k}),
\]

where \(d_0\) is the initial delay and \(d_{\max}\) is the upper cap. For example, with \(d_0=1\) second and a 30-second cap: 1, 2, 4, 8, 16, 30, 30...

Not every application must use base 2; the goal is **not hammering a failing dependency continuously at high speed**.

### 11.3. Jitter Prevents Synchronized Retries

If 10,000 workers fail together and all retry at exactly 1, 2, and 4 seconds, they create a **thundering herd**, overloading a dependency just as it recovers.

Random jitter can be added over an interval:

\[
d_k \sim \operatorname{Uniform}(0,\min(d_{\max},d_0\,2^k)).
\]

This is an illustrative **full jitter** pattern, not the only policy. When an API returns `Retry-After` or a rate-limit reset time, honor that contract rather than relying solely on a generic formula.

### 11.4. Retry Budgets and Deadlines

A job should never retry indefinitely without an owner, deadline, or limit:

- Maximum retry count.
- Deadline or maximum job age.
- Rate limit on total retries.
- Timeout per attempt.
- State transition when limits are exceeded.
- Alerting when failure counts cross thresholds.
- Attempt count stored in metadata (optionally tracked per error class).

**Attempt counting** must be consistent: does the initial attempt count as 1? After moving through a retry queue or broker, is the metadata preserved or reset? If reset carelessly, retry loops may never terminate.

### 11.5. A DLQ Is Not an Automatic Trash Can

A **dead-letter queue (DLQ)** holds messages that could not be processed under the retry/validation policy for investigation, fixing, or replay.

A well-designed DLQ retains:

- Original event ID, type, schema version, and payload (respecting security).
- Latest error, error code/classification, and attempt count.
- Origination timestamp and DLQ transition timestamp.
- Consumer/group/partition/offset where applicable.
- Correlation ID and aggregate ID/version.
- A process for deciding to replay, skip with approval, or apply compensation.

Never silently drop all DLQ messages after 24 hours if they represent financial transactions or non-reconstructible data.

### 11.6. Replaying from a DLQ Can Also Cause Duplicates

After fixing a bug, replaying an event from a DLQ may overlap with a copy that already succeeded somewhere whose ACK failed. **Consumers must still be idempotent**; a DLQ message does not become "new" just because it moved between queues.

If modifying the schema or payload before replay, distinguish **the same event with corrected encoding** from **a new business event**. Generating a new `event_id` can break deduplication if you are actually replaying the same effect.

### 11.7. Retries and Ordering Conflict with Each Other

If message A fails and the system moves A to a delayed retry queue while processing B immediately, B may complete **before A**. For independent jobs this is fine; for versioned status events of the same order it can cause errors.

Depending on requirements, you may need to:

- Block the partition/key until A succeeds (impacts throughput).
- Check versions and buffer early-arriving events.
- Allow advancement, then retry or reconcile later when predecessors are missing.
- Use a state machine that permits only valid versioned transitions.

None of these options is free.

### 11.8. Combine Circuit Breakers and Admission Control

If an external API is severely degraded, adding consumers and retries only spreads overload. **Circuit breakers**, retry budgets, bounded concurrency, rate limiters, and backpressure reduce the load pushed onto a failing dependency.

Consumers should avoid holding messages "in flight" indefinitely when an external API is unresponsive; enforce deadlines and release resources according to contract.

## 12. Visibility Timeouts, Leases, Heartbeats, and Fencing

### 12.1. Visibility Timeouts in Work Queues

In some queues, when a worker receives a message, the message is **temporarily hidden** from other workers. If the worker ACKs/deletes it before the deadline, the job finishes; otherwise, the message becomes visible again for redelivery.

~~~text
t0:      Worker A receives M, visibility = 30 s
t0+25s:  A is still processing
t0+30s:  M can become visible again
t0+31s:  Worker B receives M
t0+40s:  Worker A is still running; both A and B may apply effects
~~~

Visibility timeout expiration **does not automatically kill worker A**. It only changes delivery eligibility in the queue mechanism. Therefore, you must design idempotency or fencing at the state store.

### 12.2. Lease Renewal and Heartbeats

If a job is expected to take several minutes, the worker can periodically **extend the visibility/lease** as supported by the queue. However, heartbeats are not absolute guarantees:

- Networks can slow down, or workers can pause due to GC or hangs.
- Renewal can fail after the lease has already expired.
- A may keep executing after B has taken over.
- Long-running jobs may need smaller checkpoints rather than holding a multi-hour lease.

Long timeouts slow down dead-worker detection; short timeouts increase duplicate or concurrent processing. This is a **trade-off between recovery latency and redelivery risk**.

### 12.3. Fencing Tokens

When two owners might simultaneously believe they hold a lease, one solution is a **monotonically increasing fencing token**:

~~~text
A receives lease token=41 → starts processing
A's lease expires
B receives lease token=42 → becomes new owner
A continues sending writes with token=41
Storage rejects any token < highest accepted token
~~~

Fencing works only if **the final write target checks the token atomically** with the effect, not merely if the worker checks it beforehand. Tokens must increase monotonically from a proper authority, and storage must enforce rejection of stale tokens.

### 12.4. Fencing Differs from Idempotency

- **Fencing** prevents a stale owner from writing after a lease has moved on.
- **Idempotency** prevents the same intent from creating duplicate effects.
- **Version checks** prevent an old event from overwriting newer state.
- **Transactions** bundle related changes into one atomic commit.

A critical job-processing system may require several of these mechanisms together.

### 12.5. Offset Commits and Rebalances Differ from Visibility

Log consumers may use offset/partition ownership instead of per-message visibility timeouts. During a rebalance, an old consumer may still have an in-flight async task; if both old and new consumers write to the same aggregate, appropriate idempotency, versioning, or fencing is still required.

Do not apply the term "visibility timeout" to **every broker**; use the exact model of the platform being deployed.

## 13. Ordering, Partitions, and Aggregate Versions

### 13.1. No Automatic Global Order

A system with multiple producers, partitions, and consumers does not naturally have **a single total order of all events**. Machine clocks can skew; an earlier timestamp does not prove an event was processed first.

In an append-only log, the broker typically orders records **within each partition**, but there is no default global ordering across partitions.

### 13.2. Partitioning by Aggregate Key

If all events for order `O100` are sent with key `O100` to the same partition, a consumer group can process them in partition log order **if the application preserves processing/checkpoint order**.

~~~text
Partition 0: O100.v1 → O100.v2 → O100.v3
Partition 1: O200.v1 → O200.v2
Partition 2: O300.v1 → O400.v1
~~~

However, if the producer does not guarantee emit order, retries reorder publishes, or a worker processes multiple messages from one partition concurrently and commits out of order, routing to the same partition **is not enough to protect the state machine**.

### 13.3. Aggregate Versions and Conditional State Transitions

An order at `version=3` receives a late `version=2` event. A consumer may:

- Ignore it if it was already processed and its corresponding effect committed.
- Use the version to avoid overwriting newer state with older state.
- Buffer or schedule a retry if `version=3` arrives while `version=2` is missing.
- Reconcile from an authoritative source if a gap persists too long.

Conceptual conditional update example:

~~~sql
UPDATE order_projection
SET status = 'CONFIRMED', version = 2
WHERE order_id = 'O100'
  AND version = 1;
~~~

You must check the updated row count. If currently `version=3`, a `version=2` event must not overwrite it. If the state does not exist yet, a separate create/upsert rule is needed. If an event version represents a transformation that cannot be skipped, detecting a gap requires **fetching, buffering, or rebuilding**, rather than blindly dropping every old event.

### 13.4. Ordering vs. Parallelism

Processing all events of an aggregate strictly in order may require serializing execution per key. If a single "hot key" generates 90% of event volume, the partition holding that key becomes a bottleneck even while other partitions sit idle.

Splitting a very hot aggregate across multiple partitions can raise throughput but **breaks simple ordering**; this requires redesigning invariants, sub-keying, or using a domain-level coordinator.

### 13.5. Do Not Naively Use Timestamps as a Total Order

Two machines can emit events with skewed timestamps due to clock drift, network delays, or clock adjustments. An event with an earlier `occurred_at` is not guaranteed to reach the broker first or be the cause of another event.

When business ordering is required, use **a sequence/version assigned by an authoritative commit owner** or appropriate logical clock mechanisms, rather than relying solely on wall-clock time.

### 13.6. Delivery Order vs. Processing Order

A broker may deliver `M1` then `M2` in order, yet the consumer does:

~~~text
receive M1 → start async work (slow)
receive M2 → start async work (fast)
M2 commits before M1
~~~

Delivery order does not automatically guarantee **effect completion order**. If effects depend on one another, serialize per key, commit contiguously, or enforce version checks and buffering.

### 13.7. Ordering and Duplicates Happen Together

Message `M1` may be processed and later redelivered after `M2` has committed. The consumer must both **deduplicate M1** and prevent state from regressing from version 2 back to version 1. Idempotency by `event_id` only protects against repeating `M1`'s effect, whereas **version and transition checks** protect proper state ordering.

## 14. Consumer Groups, Competing Consumers, and Fan-Out

### 14.1. One Group Sharing Work

In a work queue or log consumer group, multiple workers in the same **logical group** share messages to increase throughput:

~~~text
Topic / Queue: ShipOrder
          |
        Group shipping
        ├── Worker A
        ├── Worker B
        └── Worker C
~~~

With 100 independent jobs, the group can divide the work to finish faster than a single worker, up to CPU, DB, network, and broker limits. Still, **a retried message** may be picked up by a different worker, so idempotency across the entire group is mandatory.

### 14.2. Multiple Groups Receiving the Same Event

~~~text
Topic OrderConfirmed
      |
      ├── consumer group inventory
      ├── consumer group notification
      ├── consumer group analytics
      └── consumer group fraud-detection
~~~

If three groups all need the event, do not merge them into **one** competing group just to "share load," because each group would miss events if the broker delivers each logical record to only one worker in that group. Conversely, multiple instances within one group exist to **share the workload of the same responsibility**.

### 14.3. Worker Count vs. Partition Count

In log systems with one active consumer per partition per group, a topic with four partitions typically cannot run eight workers independently processing the same partition simultaneously under the standard mechanism. Excess workers beyond the partition count sit idle.

Adding partitions increases parallelism but alters key-to-partition mapping, ordering, and routing stability. In traditional work queues, parallelism limits may depend on in-flight messages, prefetch, connections, and concurrency caps rather than partition counts.

### 14.4. Rebalances and In-Flight Work

When workers join or leave or partition ownership shifts, a partition can move to a new worker. The old worker may still have an **in-flight** HTTP request or DB job even after read ownership has moved. Lifecycle control, pause/cancel handling, checkpoints, and appropriate idempotency or fencing are required.

Never promise "the broker will never deliver the same event to two workers" across all network splits, timeouts, and crashes.

### 14.5. Prefetch and Unacknowledged Messages

A consumer that prefetches 100 messages while executing only 5 concurrently holds 95 messages waiting in memory/lease. If the worker crashes, those messages must be redelivered; if timeouts are short, duplicates can happen before those messages were ever processed.

Prefetch must align with **memory budget, processing time, heartbeats/visibility timeouts, and throughput**, rather than merely maximizing fetch speed.

### 14.6. Pull vs. Push Consumers

- **Push:** the broker actively sends messages to consumers per configured policy; requires flow control to avoid overwhelming consumers.
- **Pull:** the consumer requests batches/messages based on capacity; allows self-pacing but can still over-fetch or over-prefetch.
- **Long polling/streaming:** avoids aggressive polling loops when queues are empty.

Either model can overload without bounded concurrency and retry budgets.

## 15. Backpressure, Queue Growth, and Resource Limits

A queue decouples emission time from processing time, yet it **does not turn finite processing capacity into infinite capacity**.

### 15.1. When Arrival Rate Exceeds Service Rate

Let \(\lambda\) be the message arrival rate and \(\mu\) be the combined completion rate of all consumers.

Over an interval where \(\lambda>\mu\), the idealized backlog grows by approximately:

\[
\Delta Q \approx (\lambda-\mu)\,\Delta t.
\]

For example, if a producer emits 500 messages/second and the consumer group processes 300 messages/second for 60 seconds:

\[
\Delta Q \approx (500-300)\times60=12\,000.
\]

This rough calculation ignores retries, varying message sizes, and rate fluctuations. It explains why **a continuously growing queue** signals that the system cannot keep up under those conditions.

### 15.2. Little's Law and Time in the System

For a **stable** system with a consistent measurement boundary, Little's Law states:

\[
L=\lambda W,
\]

where \(L\) is the average number of jobs currently in the system, \(\lambda\) is the steady-state throughput, and \(W\) is the average time a job spends in the system.

If a system steadily completes 100 jobs/second and each job takes 0.5 seconds on average from entry to completion, there are roughly 50 jobs in the system on average. Do not conclude from this that pushing 500 jobs in flight will multiply throughput by 10 if the downstream dependency is already saturated.

### 15.3. What Is Backpressure?

**Backpressure** is a signal or mechanism that causes upstream components to **slow down work creation or acceptance** when downstream lacks capacity.

It can be implemented via:

- Bounded queues or backlog quotas.
- Rate limiters/admission control at the producer API.
- Limiting batch sizes, prefetch counts, and consumer concurrency.
- Returning HTTP 429/503 or signaling wait states per contract.
- Spilling work to another durable storage tier with quotas.
- Pausing producers/partitions or throttling fetch rates.
- Autoscaling consumers (within bounds) only when **the underlying dependency still has capacity**.

An unbounded queue merely hides overload until memory, disk, or retention hits a limit, causing a failure that is much harder to recover from.

### 15.4. Adding Workers Alone May Not Help

If the bottleneck is a DB capable of only 100 transactions/second, scaling consumers from 10 to 100 can cause:

- Exhausted connection pools.
- Increased DB lock contention and waits.
- Rising retries and timeouts.
- Higher p99 tail latency.
- Little or no reduction in queue depth.

Measure the **service rate of the slowest stage**, rather than scaling workers blindly.

### 15.5. Retry Storms Contribute to Backlog

If 500 new messages/second plus 200 retries/second hit a dependency that can process only 400/second, the effective arrival rate is 700/second and the backlog grows even faster. Track **new messages, retries, and redeliveries** separately, cap total traffic to dependencies, and apply backoff with jitter.

### 15.6. Message Size and Storage Costs

A queue with 100,000 messages does not carry uniform cost: 100,000 events of 1 KiB differ vastly from 100,000 events of 1 MiB. For large payloads, consider storing the object in object storage and sending a **controlled reference**:

~~~text
message:
  event_id: evt-7c21
  object_key: bucket/orders/O100/report.json
  checksum: ...
  expires_at: ...
~~~

However, the referenced object must remain intact long enough with proper access permissions and retry support; if the object is deleted while the message is still within retention, consumers will fail.

### 15.7. Queue Age and User Experience

A message sitting in a queue for 30 minutes may still succeed from the broker's perspective, but for a user expecting a confirmation email within 1 minute it is a **business SLA/SLO violation**. Monitor **age of the oldest unprocessed message**, end-to-end completion time, and deadlines—not just the unacknowledged message count.

## 16. Exactly-Once in Log Systems: Transaction Scope and External Side Effects

### 16.1. Reading from One Log and Writing to Another

A stream platform may support transactions encompassing **output records and consumer offsets**. When configured and implemented properly, a read–process–write operation **within that log system** can achieve exactly-once processing semantics per contract.

~~~text
Input topic → stream processor → Output topic
                 |
          Transaction:
           output records
           + consumed offsets
~~~

This prevents output records from being written twice when the processor retries, within the transaction and consumer-isolation scope provided by the broker.

### 16.2. Writing to an Independent DB Is a Different Problem

If a processor both commits to an output topic and calls an external DB outside the transaction, a crash between the two still produces a partial result. You cannot take the label "exactly once" from a stream framework and assume the DB, email service, or payment API is updated atomically.

To protect DB effects, you still need **idempotency keys, transactional inbox/outbox, versioned upserts, or supported external transaction mechanisms**.

### 16.3. Producer Idempotence and Transactional Producers

An idempotent producer can prevent duplicate records caused by retries within a broker-defined **scope** using session/sequence/partition/producer IDs. Transactional producers can group multiple writes and offset commits according to platform contracts.

However:

- An API can still create two events with different IDs for a single user click.
- Consumers can still replay historical events.
- Side effects outside the broker are outside the transaction.
- Retention expiration and schema changes can still fail jobs.

**An idempotent producer does not replace business idempotency.**

### 16.4. "Exactly Once" Does Not Eliminate All Failures

Even when an output log is written exactly-once, an event may be classified as invalid and routed to a DLQ; a dependency may be down past a deadline; or a service may require compensation when changes have already committed elsewhere. *Exactly once* describes the **semantics of an operation within a specific scope**, not a guarantee that every workflow always completes.

### 16.5. A Checklist for Evaluating Exactly-Once Claims

Ask the designer or check the platform documentation:

1. Does **"once"** mean "delivery," "record appearance," or "business effect"?
2. Which brokers, DBs, object stores, email services, and external providers are inside the scope?
3. Does the guarantee hold across producer restarts, consumer rebalances, and network partitions?
4. What are the retention, retry, and failure-model conditions?
5. When a message is intentionally replayed, how do the semantics behave?
6. What idempotency key or transaction protects external effects?
7. How is reconciliation measured and executed to detect discrepancies against the source of truth?

If these cannot be answered, do not rely on an "exactly-once" label to design critical transactions.

## 17. Event Schemas, Versioning, and Data Contracts

An event may remain in the broker/retention while multiple versions of consumers are running simultaneously. Uncontrolled payload changes by a producer can turn old or new messages into **poison messages**.

### 17.1. Commonly Needed Contract Fields

~~~json
{
  "event_id": "evt-7c21",
  "event_type": "OrderConfirmed",
  "schema_version": 2,
  "aggregate_id": "O100",
  "aggregate_version": 3,
  "occurred_at": "2026-11-29T09:00:00Z",
  "correlation_id": "req-9d31",
  "payload": {
    "order_id": "O100",
    "currency": "VND",
    "total_amount": "65000.00",
    "items": [{"product_id": "P01", "quantity": 2}]
  }
}
~~~

Representing monetary amounts as decimal strings is an **illustrative contract choice** to avoid binary floating-point rounding surprises; production schemas must explicitly define scale, currency, precision, and validation rules.

### 17.2. Backward and Forward Compatibility

- **Backward compatibility:** newer consumers/readers can read data/events emitted by older producers under defined rules.
- **Forward compatibility:** older consumers/readers can process newer data or safely ignore new fields per contract.
- **Breaking changes:** renaming fields, changing types, altering currency units, or redefining status semantics can break consumers even if the JSON still parses.

Do not assume every schema registry defines backward/forward compatibility identically; check the schema format and compatibility rules.

### 17.3. Adding Optional Fields

Changing from v1 to v2 by adding `currency` can remain compatible if older consumers ignore unknown fields and newer consumers provide appropriate defaults/validation for older events. However, changing the unit of `total_amount` from VND to thousands of VND without changing the version or semantics is a **severe bug** even though the JSON shape looks identical.

### 17.4. New Consumers Must Account for Old Messages

A consumer deployed today may read events published six months ago during a replay. If you test only new payloads, older records may land in the DLQ. Maintain versioned test fixtures, data upcasters/converters, and a clear version deprecation policy.

### 17.5. Event Types and Semantic Stability

Do not reuse the same `OrderConfirmed` name to mean "DB saved DRAFT" in one release and "payment settled" in another if downstream consumers ship goods based on that name. An event type is a **business contract**, not merely an internal class name.

### 17.6. Avoid Packing Sensitive Data into Events

Brokers can retain events, replicate them to multiple subscriptions, and allow replays. Minimize payloads and omit passwords, tokens, or unnecessary personal data. When an event carries only reference IDs, consumers can fetch details via authorized APIs if needed, though availability and post-event data mutations must be considered.

### 17.7. Updating Consumers Without Breaking Active Queues

A deployment plan should verify: new producer ↔ old consumer, old producer ↔ new consumer, historical events in retention, and messages in DLQs. If a single consumer cannot support all versions, consider running versioned handlers side-by-side or performing controlled migrations/replays.

## 18. Operational Observability: Knowing When a Queue Is Healthy

A queue with "no red errors" is not necessarily healthy if messages are waiting too long or being processed repeatedly. Key metrics must be tagged by **service, consumer group, topic/queue, and effect type**.

### 18.1. Queue Depth

The count of pending/unacknowledged messages indicates remaining work, but its meaning differs between queues and logs: a log that retains processed records within retention still holds a huge physical record count; use **consumer lag** rather than total record count to measure backlog.

### 18.2. Consumer Lag

For offset-based logs, conceptually:

\[
\text{lag} \approx \text{latest available offset} - \text{committed consumer progress}.
\]

Offsets, transaction isolation, and partition counts vary by broker; rely on the platform's exact metric definitions. High lag can stem from traffic spikes, slow workers, or a stalled partition.

### 18.3. Age of Oldest Message

Useful latency metrics include:

- Age of the oldest unprocessed message.
- Time from producer business commit to event publish.
- Time from event publish to consumer effect commit.
- End-to-end duration of a multi-service business workflow.
- p50/p95/p99 percentiles for each stage.

High throughput can still coexist with **a subset of messages stuck for a very long time**. Looking only at averages hides user-facing pain.

### 18.4. Retry, Duplicate, and DLQ Metrics

Track by `event_type` and consumer:

- Attempt rate and redelivery count.
- Transient vs. permanent error counts.
- DLQ ingress rate, age, and unresolved count.
- Dedup hit rate (genuine duplicate deliveries).
- Unexpected idempotency conflicts.
- Unpublished outbox backlog.
- Business reconciliation mismatches.

A sudden spike in dedup hits may indicate overly short visibility timeouts, consumer restarts, producer retry storms, or relay checkpoint failures.

### 18.5. Cross-Service Tracing

`correlation_id` links traces across the API, outbox, relay, broker, and consumer. However, **`event_id`** and **business operation ID** are what detect duplicates; a correlation ID does not provide uniqueness on its own. Logging must omit sensitive payloads and comply with retention rules.

### 18.6. SLOs Defined by Business Outcomes

Examples:

- 99% of confirmed orders have an inventory reservation within 2 minutes.
- 99.9% of notification emails are recorded as dispatched within 5 minutes.
- Zero cases of more than one inventory deduction for the same reservation business key.
- Critical DLQ entries do not remain unresolved beyond a defined threshold.
- p99 outbox lag stays below a managed threshold.

These percentages and thresholds are **illustrative targets**, not universal defaults. Measure real baseline data and define success boundaries explicitly.

### 18.7. Alert on Trends, Not Just Single Spikes

A brief queue-depth spike during peak traffic may be harmless if the system absorbs and drains the backlog before deadlines. Conversely, continuously climbing lag or aging DLQ items require investigation. Combine **backlog growth rate, message age, error rates, and resource saturation** in alerts to reduce noise.

## 19. Security, Access Control, and Safe Operations

### 19.1. Producer/Consumer Identity

Brokers need authentication and authorization policies per service: who may publish to which topic, subscribe to which group, replay how far back, and manage DLQs. Do not grant every worker read access to every topic merely because they share a cluster.

### 19.2. Encryption and Sensitive Data

Use appropriate transport encryption in transit, protect stored broker data according to the threat model, manage secrets properly, and minimize sensitive payloads. Long retention and fan-out can spread personal data across more systems than anticipated.

### 19.3. Multi-Tenant Isolation

If a queue carries messages for multiple tenants, include tenant identity in the contract and verify authorization before applying side effects. A consumer acting solely on `aggregate_id` without checking tenant scope can corrupt another tenant's data if IDs collide.

Idempotency keys may need to include `tenant_id`, such as `(tenant_id, consumer_name, event_id)`, depending on ID generation and authorization scope.

### 19.4. Replay Is an Action with Side Effects

Allowing historical event replays can cause downstream services to re-send emails, trigger webhooks, or re-charge payments if consumers are not idempotent. Restrict replay and DLQ-clearing permissions, support dry runs or scoped selection, and require audit trails plus rollback/compensation plans.

### 19.5. DLQs May Contain Malicious or Corrupted Data

Unparseable, oversized, or client-controlled payloads still require validation, schema checks, and rate limits during replay. Never copy raw malformed messages verbatim into logs or admin dashboards without redacting sensitive fields.

### 19.6. Protecting the Broker and Operational Paths

Maintain proper backup/replication policies, monitor disk/network capacity, rotate certificates, enforce least privilege, configure resource quotas, plan capacity, and test failover runbooks. Using a queue to decouple services **does not eliminate** the need to operate the broker as critical infrastructure.

## 20. Case Study: Order Lifecycle Across Multiple Services

Consider a system with Order Service, Inventory Service, Payment Service, Notification Service, and Analytics Service. Each service owns its own database and exchanges events via a broker. We must preserve these invariants: **one order-creation intent never creates multiple orders; one order confirmation never deducts inventory multiple times; payments are never charged twice; analytics data may lag but must be repairable**.

### 20.1. Define Boundaries from the Initial Request

| Task | Required Correctness Level | Can It Lag? | How Are Duplicates Prevented? |
|---|---|---|---|
| Create Order from user request | One order per idempotency key | Cannot be lost after reporting success | Unique request key in DB |
| Publish OrderCreated | Must have a delivery path from committed order | Bounded lag allowed | Transactional outbox |
| Reserve inventory | One valid reservation per line | Can wait | Business key + atomic DB transaction |
| Call payment provider | Never double-charge a payment intent | Per business deadline | Provider idempotency + reconciliation |
| Send notification | Explicit policy on duplicates and delay | Usually yes | Send intent, provider key if available |
| Update Analytics | Can rebuild/lag | Yes | Version, dedup, reconcile |

**"Once" must be bound to the right key:** an order can legitimately have multiple partial refunds, and multiple valid emails can go to different recipients; never lock all effects solely to `order_id` when multiple valid actions exist.

### 20.2. Processing Flow Diagram

~~~text
Client
  |
  | POST /orders (Idempotency-Key = K)
  v
Order Service
  | DB transaction:
  |   unique(K) -> create O100
  |   insert outbox OrderCreated(evt-A)
  v
Order Database
  |
  | Outbox relay
  v
Broker [OrderCreated]
  |
  +--> Inventory group:
  |      DB transaction:
  |        inbox(evt-A)
  |        reservation unique(O100, item_key)
  |        outbox InventoryReserved(evt-B)
  |
  +--> Analytics group:
  |      idempotent read model/projection
  |
  v
Broker [InventoryReserved]
  |
  v
Order/Payment coordinator:
    check state/version
    create PaymentIntent unique(O100, payment_kind)
    durable send intent -> call provider with idempotency key
    reconcile status, then emit PaymentSettled
  |
  v
Order status → Notification outbox → Email worker
~~~

This diagram illustrates **one viable architecture**, not a single global transaction. Payment workflows depend on concrete provider contracts, limits, security rules, and failure states.

### 20.3. Idempotency at the Entry Request

Suppose a client times out and retries the order-creation request with the same idempotency key `K`:

~~~text
Request 1: K → creates O100, DB commits; response is lost
Request 2: K → reads committed result O100; does not create O101
~~~

Use a unique constraint at the **business write point** to guard against two concurrent requests. Store a hash of the original payload alongside `K` to reject requests that reuse the same key with different inputs rather than returning the wrong response.

### 20.4. Reservations as the Source of Truth

If `OrderCreated` is delivered three times, Inventory Service must not create three reservations. One design uses a table:

~~~text
StockReservations(
  order_id, line_id, product_id, warehouse_id,
  quantity, state
)

Unique business key: (order_id, line_id, reservation_kind)
~~~

An already-committed reservation can return the same outcome when handling redeliveries. Note that **canceling a reservation** is a separate valid event/state transition; do not drop it simply because `order_id` was seen before.

### 20.5. Insufficient Stock Is a Business Failure, Not an Infinite Retry

If only 1 unit remains while the order requests 2, the consumer should treat **insufficient inventory** as a terminal business outcome—for example, emitting `InventoryRejected`. Infinite retries do not create stock; if the system supports restock waiting, it must follow an explicit contract workflow.

Conversely, a DB timeout can be retried because it is unknown whether the transaction committed; use idempotency/reconciliation to determine the true state.

### 20.6. Payments and Unknown Outcomes

A worker calls the Payment Provider with key `pay-O100-first-charge`; the provider executes the charge, but the response is lost. The worker must **not** generate a new key and charge again. It retries with the same key or queries transaction status via the provider's API, handling timeouts per contract. If the provider supports neither idempotency nor status queries, state clearly that exactly-once business effects cannot be guaranteed by a message queue alone.

### 20.7. Compensation in Long-Running Workflows

A payment may settle before reservation fails, or reservation may succeed before payment is declined. Local transactions do not synchronously roll back across services. The system requires a stateful workflow or saga with appropriate **compensating actions**, such as releasing reservations or issuing refunds per policy.

Compensation is not always an "exact undo": a sent email cannot be unsent; a refund may incur fees and take days. Each step needs idempotency, retries, and observability.

### 20.8. Consumers Do Not Unilaterally Decide Every Truth

Notification receives `evt-OrderConfirmed` late after the order has already been cancelled. It must check the contract: does the event mean "send the confirmation email for what occurred then" or "send only if the order is currently `CONFIRMED`"? The answer is a **business rule**, not something inferred solely from the topic name.

### 20.9. Workflow Completion Does Not Mean the Broker Is Empty

An order may already be `DELIVERED` while events still sit in the log due to retention, or copies remain in a DLQ. Those records do not recreate transactions when consumers implement idempotency properly. **Business progress** is governed by authoritative state and constraints, not by physical deletion of every broker record.

## 21. Code Example: Designing an Idempotent Consumer with SQLite

The small example below uses **SQLite to demonstrate local DB atomicity** without connecting to a real broker. Its purpose is to help learners understand exact deduplication logic. Production systems require configuring isolation levels, schemas, concurrency, connection pools, and error handling for the chosen DBMS.

### 21.1. Creating the Schema

~~~python
import sqlite3


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS inventory (
            product_id TEXT PRIMARY KEY,
            available INTEGER NOT NULL CHECK (available >= 0),
            reserved INTEGER NOT NULL CHECK (reserved >= 0)
        );

        CREATE TABLE IF NOT EXISTS processed_messages (
            consumer_name TEXT NOT NULL,
            event_id TEXT NOT NULL,
            PRIMARY KEY (consumer_name, event_id)
        );

        CREATE TABLE IF NOT EXISTS reservations (
            order_id TEXT NOT NULL,
            line_no INTEGER NOT NULL,
            product_id TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            PRIMARY KEY (order_id, line_no)
        );
    """)
~~~

### 21.2. Processing an Event in a Single Transaction

~~~python
def reserve_once(
    conn: sqlite3.Connection,
    *,
    event_id: str,
    order_id: str,
    line_no: int,
    product_id: str,
    quantity: int,
) -> str:
    if not event_id or not order_id or not product_id:
        raise ValueError("IDs must not be empty")
    if line_no < 1 or quantity < 1:
        raise ValueError("line_no and quantity must be positive integers")

    # Assumes this conn is not used concurrently across multiple threads.
    try:
        conn.execute("BEGIN IMMEDIATE")
        marker = conn.execute(
            "INSERT OR IGNORE INTO processed_messages "
            "(consumer_name, event_id) VALUES (?, ?)",
            ("inventory-reserver", event_id),
        )
        if marker.rowcount == 0:
            conn.rollback()
            return "DUPLICATE"

        # Enforce the invariant of one reservation per (order_id, line_no).
        conn.execute(
            "INSERT INTO reservations "
            "(order_id, line_no, product_id, quantity) "
            "VALUES (?, ?, ?, ?)",
            (order_id, line_no, product_id, quantity),
        )

        changed = conn.execute(
            "UPDATE inventory SET available = available - ?, "
            "reserved = reserved + ? "
            "WHERE product_id = ? AND available >= ?",
            (quantity, quantity, product_id, quantity),
        )
        if changed.rowcount != 1:
            conn.rollback()  # Both marker and reservation are rolled back.
            return "INSUFFICIENT_OR_UNKNOWN_PRODUCT"

        conn.commit()
        return "RESERVED"

    except Exception:
        conn.rollback()
        raise
~~~

In a real broker consumer: **ACK only after `RESERVED` commits or `DUPLICATE` is known to have committed previously**. For `INSUFFICIENT_OR_UNKNOWN_PRODUCT`, business policy may emit a rejection and commit a durable failure state; do not ACK as success or retry infinitely without a workflow for that state.

### 21.3. Calling Twice with the Same Event

~~~python
def demo() -> None:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    try:
        create_schema(conn)
        conn.execute(
            "INSERT INTO inventory(product_id, available, reserved) "
            "VALUES ('P01', 5, 0)"
        )

        first = reserve_once(
            conn, event_id="evt-A", order_id="O100",
            line_no=1, product_id="P01", quantity=2,
        )
        again = reserve_once(
            conn, event_id="evt-A", order_id="O100",
            line_no=1, product_id="P01", quantity=2,
        )

        assert first == "RESERVED"
        assert again == "DUPLICATE"

        stock = conn.execute(
            "SELECT available, reserved FROM inventory "
            "WHERE product_id = 'P01'"
        ).fetchone()
        assert stock == (3, 2)
    finally:
        conn.close()


if __name__ == "__main__":
    demo()
~~~

This example uses a single connection and does not exercise multi-process races. A real DBMS still requires testing concurrency/locking, unique-conflict handling, transaction errors, timeouts, and aligning business keys with event payloads.

### 21.4. Why Do We Need a Business Key Beyond Event ID?

If the same user request generates **two different `event_id`s** for the same reservation, deduplicating by `event_id` will not catch it. `PRIMARY KEY (order_id, line_no)` on `reservations` prevents creating two reservations for one order line under this model, and the transaction rolls back the marker as well on a unique conflict. Additional logic is needed to distinguish "replaying the same operation under a new ID" from a "serious data conflict" per contract.

### 21.5. No-Op Behavior and Observable Outcomes

Receiving `evt-A` again does not reduce stock from 3 down to 1. However, if a **different** event requests adding 1 more unit to the same order, it needs a distinct business key or operation version; do not treat every mutation on an order as a duplicate merely because `order_id` matches.

### 21.6. Limitations of the Demo

- No real broker or ACK exists, so it illustrates only transactions and idempotency.
- An in-memory SQLite DB lacks crash recovery across process restarts unlike disk-persisted DBs.
- No multi-warehouse stock, refunds, partial reservations, or sagas are included.
- No DB/lock timeouts or retry policies are implemented.
- `INSERT OR IGNORE` is SQLite syntax; other DBMSs handle conflicts differently.
- Strict event schema validation should occur before DB writes.

The learning goal is to see **the business effect and marker sharing one transaction**, not to claim this snippet implements a full production inventory system.

## 22. Testing Failures, Crashes, and Invariants

Testing only a happy path does not prove a system survives duplicates. You must actively inject faults at **commit and ACK boundaries**.

### 22.1. Fault-Injection Matrix

| Fault Injection Point | Expected Outcome | Verification |
|---|---|---|
| Before source DB commit | Neither order nor outbox exists | Transaction rollback |
| After DB commit, before relay reads | Order and outbox persist; relay recovers | Outbox backlog drains and publishes later |
| Broker receives, producer ACK lost | May publish twice | Stable Event ID, consumer dedup |
| Relay publishes then crashes before checkpoint | May republish | No duplicate DB effect |
| Consumer receives then crashes before BEGIN | Redelivery | No effect written |
| Consumer rolls back between marker and effect | Retry executes again | No "fake completion" marker |
| Consumer commits effect then crashes before ACK | Redelivery | Only one effect committed |
| Two consumers receive same event concurrently | One transaction wins / other handles conflict | Business state not duplicated |
| Event version 3 arrives before version 2 | Must not regress or corrupt state arbitrarily | Gap buffering/retry/reconciliation |
| Broker/DB down longer than deadline | Job incomplete; alerts/DLQ triggered | No silent state loss |
| Provider times out after charging | Must not charge twice | Provider key/status reconciliation |
| Replaying one-month-old event | Business effect remains accurate | Retention/dedup horizon |

### 22.2. Properties to Test

- **Safety:** the same idempotency key never creates multiple unintended effects.
- **Liveness:** if dependencies recover and retry policies remain valid, work has a path to finish.
- **Ordering:** versions never go backward; state transitions remain valid.
- **Durability:** after committing per contract, crashes do not lose the source of truth.
- **Isolation:** two racing workers cannot bypass unique constraints or atomic updates.
- **Observability:** errors are never swallowed silently; traces, metrics, DLQ entries, or business statuses record them.
- **Recoverability:** replays and rebuilds can run without corrupting state.

### 22.3. Assert Outcomes Rather Than Call Counts

A worker may execute its handler three times for the same message and still be correct if only one transaction creates the reservation. Tests should assert **reservation row counts, final inventory balances, order status, actual provider charge counts, and effective downstream events**, rather than merely asserting "the handler was called once."

### 22.4. Testing Out-of-Order Consumers

Generate events `OrderCreated(v1)`, `OrderConfirmed(v2)`, and `OrderCancelled(v3)` and test delivery permutations:

~~~text
v1, v2, v3
v1, v3, v2
v2, v1, v3
v3, v2, v1
v1, v1, v2, v3, v2
~~~

Expected behavior must be **defined by the state machine and source of truth**. For instance, if `v3` arrives before `v2`, buffer or reconcile rather than applying `v3` without its predecessor. If `v2` arrives late after `v3`, it must never revert the state back to `CONFIRMED`.

### 22.5. Testing Prolonged Redeliveries

Force a message to take longer than the visibility timeout, simulate lease expiration, and let a second worker pick it up. Observe both A and B executing; verify that fencing, idempotency, or transactions protect the outcome. Never use normal-case latency to assume timeouts cannot be exceeded during GC pauses, DB locks, or network stalls.

### 22.6. Testing DLQ and Replay

- Malformed schema message → routed to DLQ with useful metadata.
- Fix consumer/schema → replay one record in a controlled manner.
- If an event partially committed in an external system, replaying must not create duplicate effects.
- When replaying large batches, rate-limit replays to avoid overloading downstream systems.
- Verify DLQ drainage aligns with resolved business state rather than physical deletion alone.

### 22.7. Chaos Testing Must Have Guardrails

Intentionally killing workers, severing networks, or pausing DBs is valuable in controlled test environments. Never run fault injection in production without formal approval, runbooks, and strict blast-radius limits. This lesson explains the methodology, not an instruction to disrupt live systems.

## 23. Process for Choosing Queue, Delivery, and Deduplication Models

No single broker or guarantee fits every problem. Start with **business truths and failure conditions**, then pick the technology.

### 23.1. Step 1 — Write Down the Exact Operation

For each message, determine:

- Is this an **event** announcing a committed fact or a **command** requesting an action?
- Is there a single primary owner or multiple independent consumers?
- Is the business effect a DB write, file creation, HTTP call, email, or payment charge?
- If executed a second time, what is the consequence?
- Who is the source of truth, and can current status be queried?
- When a job cannot finish, does the business want cancellation, compensation, or waiting?

If you do not know whether repeating the effect is dangerous, you do not have enough information to choose between at-most-once, at-least-once, and exactly-once.

### 23.2. Step 2 — Define the Loss Budget

Some systems tolerate losing low-value telemetry events to save resources. Others cannot lose a single order confirmation or accounting ledger entry.

- **Partial loss acceptable:** at-most-once or best-effort may fit when explicitly approved.
- **Must not drop silently:** requires durable publishing/outbox and at-least-once with retries/DLQ.
- **Must not duplicate effects:** add business idempotency, markers/constraints, or transactional sinks.
- **Requires once-only external outcome:** verify whether the provider supports idempotency/reconciliation, rather than relying solely on broker settings.

### 23.3. Step 3 — Separate Work Queues from Fan-Out

- One job owned by one worker → work queue/competing consumers with per-job idempotency.
- One event needed by multiple services → pub/sub topic with separate subscriptions/groups.
- Need historical replay or read-model rebuilds → retained log/stream with checkpoints.
- Need synchronous execution committed in the same DB → consider a local transaction before introducing a broker.

Do not place Inventory and Email in the same competing group if **both need the event**.

### 23.4. Step 4 — Choose the Ordering Scope

- If events are independent, maximize throughput across multiple workers/partitions.
- If events must be ordered **per order**, partition by order key and enforce versions/state machines.
- If system-wide total order is required, understand how strictly it limits throughput and verify the business justification first.
- If retries can reorder messages, design buffers/versions/reconciliation instead of assuming strict FIFO.

### 23.5. Step 5 — Design Both Success and Failure Paths

A message should not have only two states ("unreceived" and "done"). Define the lifecycle:

~~~text
NEW → ENQUEUED → DELIVERED → PROCESSING
                               |
                     +---------+----------+
                     |                    |
                 COMMITTED             FAILED
                     |                    |
                    ACK               retryable?
                                          |
                               +----------+----------+
                               |                     |
                              Yes                    No
                               |                     |
                        delay/backoff             DLQ/reject/
                          + retry                 compensation
~~~

This is a **conceptual state model**. Real brokers may not track every state, and moving a message to a DLQ does not mean the business operation was handled.

### 23.6. Step 6 — Identify Transaction Boundaries

Identify the three independent commits that may occur:

1. Source DB commit.
2. Broker publish ACK/durable commit.
3. Target DB commit (and possibly external providers).

Apply an **outbox** between steps 1 and 2, an **inbox/unique key** between 2 and 3, and **provider idempotency/reconciliation** for any fourth external side effect outside the DB. Never assume one DB transaction spans all of them automatically.

### 23.7. Step 7 — Calculate Capacity and Deadlines

Document arrival rates, processing costs, backlog capacity, retention, worker counts, partition counts, retry rates, and business deadlines. If a service can process only 50 jobs/s while sustained input is 200 jobs/s, the queue will grow; no TTL or limit turns insufficient capacity into sufficient capacity.

### 23.8. Step 8 — Plan Operations Before Launch

Are there alerts for outbox lag, queue age, consumer lag, and DLQ growth? Who is authorized to replay? Can new consumers parse old messages? If a broker region fails, which services reject requests and which enter degraded mode?

A queued system **without a runbook for stuck messages** remains a major operational risk.

### 23.9. Quick Selection Table

| Need | Model to Consider | Required Additions |
|---|---|---|
| Independent background jobs, retryable | Durable work queue | Idempotent worker, ACK after effect, DLQ |
| One event read by multiple groups | Pub/sub topic, independent groups/subscriptions | Consumer-scoped deduplication |
| Replay or re-index historical data | Retained log/stream | Offset management, deterministic rebuilds |
| DB commit must include event intent | Transactional outbox/CDC | Relay retries, stable `event_id` |
| DB consumer must never apply effect twice | Transactional inbox/unique business key | Transactions, concurrency tests |
| External payment API | Provider idempotency + status reconciliation | Deadlines, compensation, auditing |
| Telemetry where loss is acceptable | Best-effort with explicit loss budget | Sampling/loss monitoring |
| Aggregate events must stay ordered | Partition key + aggregate version | State machine, gap/reorder policy |
| Heavy bursts, rate-limited dependency | Bounded queue + backpressure | Rate limits, retry budgets, capacity planning |
| Long-lived event schemas | Versioned event contracts | Compatibility tests, replay fixtures |

## 24. Common Misconceptions and Pitfalls

| Misconception | Why It Is Wrong | Correct Mental Model |
|---|---|---|
| "Having a queue means data is never lost" | Brokers have retention, durability, and failure modes | Check storage, ACKs, replication, and quotas |
| "Publish ACK means the consumer finished" | Publish ACK only confirms broker acceptance per contract | Track consumer and business commits |
| "Consumer ACK means side effects committed" | Consumers can ACK too early | ACK only after durable effects commit |
| "At-most-once means exactly once" | It allows zero executions on failure | Accept loss or choose another model |
| "At-least-once has no duplicates" | Retries and redeliveries are inherent to the semantics | Build idempotent consumers |
| "Broker exactly-once = payment exactly-once" | Payments lie outside broker transactions | Provider keys and reconciliation |
| "A timeout means the operation didn't run" | ACKs/responses can be lost after commit | Query status, retry with the same key |
| "Unique `event_id` on producer stops double-clicks" | Two requests can generate two distinct event IDs | Use API business idempotency keys |
| "Deduping by `order_id` works for all events" | Orders have multiple valid events | Use event ID + version/operation scope |
| "Global dedup by `event_id` across all services" | Independent consumers each need the event | Use consumer-scoped markers |
| "If `SELECT` finds no marker, writing is safe" | Two workers can check concurrently before inserting | Unique constraint + transaction |
| "Inserting the marker first, then effect later is safe" | A crash between transactions creates false completion | Atomic marker + DB effect |
| "Outbox eliminates duplicate publishing" | A relay crashing after publish before checkpoint resends | Consumer deduplication |
| "Outbox makes all services immediately consistent" | Relays and consumers run asynchronously after commit | Eventual consistency + SLOs |
| "No versioning needed because broker is FIFO" | FIFO has boundaries and apps run concurrently | Partition/order + aggregate version |
| "Timestamps give global causal order" | Clock skew and network reordering break wall clocks | Authoritative sequences/state machines |
| "Adding consumers always increases throughput" | DBs, brokers, and partitions become bottlenecks | Measure capacity, quotas, and hot keys |
| "An unbounded queue absorbs every burst" | Memory, disk, and retention are finite | Backpressure/bounded backlogs |
| "Retrying as fast as possible is best" | Triggers retry storms | Backoff, jitter, and retry budgets |
| "Keep retrying schema errors until they work" | Poison messages never heal themselves | Route to DLQ, fix, and replay |
| "DLQ means business success" | Messages are merely quarantined | Alert, triage, and reconcile |
| "Clearing the DLQ fixes the incident" | Unfinished business effects may be silently dropped | Triage/replay/compensate |
| "Expiring visibility timeout stops old workers" | Old workers can keep executing | Idempotency/fencing |
| "A lease guarantees permanent exclusivity" | Leases can expire while code continues running | Storage-level fencing |
| "Committing the highest offset is enough" | Lower unfinished offsets can be skipped | Contiguous progress/checkpoints |
| "In-order delivery = in-order commits" | Async handlers can finish out of order | Serialize per key/version checks |
| "Same event in two groups is a bug" | Pub/sub fan-out is intentional | Separate group responsibilities |
| "Consumers don't need validation for internal events" | Producers, schemas, or attackers can still break invariants | Schema validation, least privilege |
| "Replays can be run casually in production" | May resend emails, charge twice, or inflate totals | Idempotency + scoped replays |
| "Queue count = consumer lag in every broker" | Retained logs keep processed records | Use model-appropriate lag metrics |
| "High throughput means every job has low latency" | Tail messages can get stuck for long periods | Track age, p99, and deadlines |
| "A correlation ID prevents duplicates" | Correlation is for tracing, not action identity | Business/event idempotency keys |
| "Adding fields to schemas is always safe" | Older consumers may fail parsing or validation | Compatibility tests |
| "Having an event log removes the need for DB transactions" | Business updates still require atomicity | Transactions at the source of truth |
| "Broker replication removes all risks" | Logic bugs, auth flaws, corruption, and retention remain | Backups, audits, recovery plans |
| "Kafka/RabbitMQ/SQS are identical queues" | Semantics, ACKs, ordering, and replay differ | Read the specific broker's contract |
| "If a consumer crashes, the broker fixes everything" | External side effects or duplicates may persist | Reconciliation and invariants |

## 25. Practice Exercises with Guided Solutions

These exercises focus on **failure windows**, **business invariants**, and guarantee boundaries. Before choosing "at-least-once" or "exactly-once," write down what a message can mutate and **who owns the source of truth**.

### Exercise 1 — Queues vs. Synchronous HTTP Calls

Order Service calls Email Service synchronously, typically waiting 3 seconds before responding to the customer.

**Prompt:** If switched to a queue, which part can be decoupled in time? When must you avoid returning "email sent"?

**Guided Solution:** You can commit the order and a durable email-send intent, then respond "order received" while a worker sends the email asynchronously. Never return "email sent" merely upon enqueueing, because a publish ACK does not prove the consumer or email provider succeeded.

### Exercise 2 — Producer, Broker, and Consumer

An API publishes `OrderConfirmed` to a topic; an Inventory worker and an Analytics worker process it.

**Prompt:** Who is the producer? Who are the consumers? Must the message be processed only once **across all consumers**?

**Guided Solution:** The API is the producer, the broker stores/distributes the event, and Inventory and Analytics are two consumers with distinct responsibilities. Both processing the same event is **intentional fan-out**, not a duplicate bug.

### Exercise 3 — Work Queue vs. Pub/Sub

One queue holds `GenerateThumbnail(image_id)` jobs where each image needs one worker to create its thumbnail. One topic `ImageUploaded` must reach both Search and Analytics.

**Prompt:** Choose the topology for both workloads.

**Guided Solution:** `GenerateThumbnail` fits a work queue/competing consumers with idempotency by image/job key. `ImageUploaded` fits pub/sub with two independent subscriptions/groups; each group can scale multiple workers to share its own workload.

### Exercise 4 — What Does a Publisher ACK Mean?

A producer receives an ACK from the broker after publishing `OrderCreated`, while consumers have not run yet because the queue backlog is deep.

**Prompt:** Can we claim the order has been confirmed by Inventory?

**Guided Solution:** No. A broker ACK only indicates the broker accepted the message per its durability policy; consumer business effects and consumer ACKs happen later. Rely on authoritative business state and downstream metrics.

### Exercise 5 — At-Most-Once and Lost Messages

A consumer ACKs immediately upon receipt, then crashes before writing to the DB. The broker does not redeliver.

**Prompt:** What is the consequence, and which delivery semantics does this illustrate?

**Guided Solution:** Work can be lost; this matches the risk profile of at-most-once semantics. It is not "exactly once," because **zero successful executions** can occur.

### Exercise 6 — At-Least-Once and Duplicates

A consumer writes to the DB successfully and then disconnects before ACKing; the broker redelivers the message.

**Prompt:** Did the broker behave incorrectly? What does the worker need?

**Guided Solution:** Not necessarily. Redelivery is normal under at-least-once semantics. The worker needs idempotency, unique markers, and transactions so the effect is not applied twice.

### Exercise 7 — Producer Timeout

A producer sends `E`, the broker stores `E`, and the ACK is lost. The producer retries `E`.

**Prompt:** Does a timeout prove publishing failed? Should `event_id` be changed or preserved?

**Guided Solution:** A timeout does not tell the producer whether the broker received the message. Preserve a **stable `event_id`** for the same logical event; an idempotent producer/dedup mechanism may also help within the broker's supported scope.

### Exercise 8 — Dual-Write: DB Before Broker

Order Service commits `O100` and crashes before publishing `OrderCreated`.

**Prompt:** What inconsistency occurs? Propose a mechanism to prevent it.

**Guided Solution:** The DB has the order, yet downstream services never hear about it. Write an **`OutboxEvent` in the same transaction as `Orders`** and have a relay publish afterward; consumers stay idempotent because the relay may republish.

### Exercise 9 — Dual-Write: Broker Before DB

An API publishes `OrderConfirmed(O100)` successfully, and then the `Orders` transaction rolls back.

**Prompt:** Does reordering publish before commit solve dual-write?

**Guided Solution:** No. Consumers may process an event for an order that does not validly exist in the DB. Use outbox/CDC tied to committed state.

### Exercise 10 — Relay Crash After Publishing

A relay publishes `E`, the broker ACKs, and the relay crashes before updating `published_at`.

**Prompt:** What can happen after restart? Should outbox rows be deleted early?

**Guided Solution:** `E` may be published again; do not delete outbox rows before proper broker confirmation. Consumers must deduplicate by event ID/business key in addition to any producer idempotence.

### Exercise 11 — Idempotency of SET vs. INCREMENT

A message `SetOrderStatus(CONFIRMED)` arrives twice; a message `IncrementSalesCount(1)` arrives twice.

**Prompt:** Which one can be naturally state-idempotent? Why are versions still needed?

**Guided Solution:** `SET` to the same value can be idempotent; `INCREMENT` doubles the count. However, a stale `SET` event can overwrite a newer status (`CANCELLED`), so version/state-transition checks are still needed to preserve order.

### Exercise 12 — Inbox Marker Outside the Transaction

A worker commits a "processed `E`" marker, then crashes before running `UPDATE inventory`.

**Prompt:** What goes wrong upon redelivery?

**Guided Solution:** Redelivery sees the marker and skips processing even though inventory never changed. Marker and effect must commit **in the same transaction**, or an equivalent stateful recovery mechanism is required.

### Exercise 13 — Two Consumers Processing the Same Event

Workers A and B both read that `E` is missing from the marker table, and both attempt to deduct 2 units.

**Prompt:** Why is `SELECT` followed by `INSERT` insufficient? What is the fix?

**Guided Solution:** There is a race window between checking and writing. Enforce a DB unique constraint, wrap marker and effect in one transaction, and handle unique conflicts/rollbacks—do not rely on in-memory locks inside a single process.

### Exercise 14 — Overly Broad Dedup Key

Inventory and Email share `processed_events(event_id PRIMARY KEY)`. Inventory processes `E` first; Email sees `E` already exists and skips it.

**Prompt:** What is the design flaw?

**Guided Solution:** The marker fails to distinguish **consumer/effect scope**. Use a composite key like `(consumer_name, event_id)` or separate tables; the two services have independent responsibilities for the same event.

### Exercise 15 — Business-Wise Overly Narrow Dedup Key

A client retries an order-creation request, and the server generates a brand-new `event_id` and `order_id` each time.

**Prompt:** Does consumer inbox deduplication by `event_id` prevent creating two orders?

**Guided Solution:** No. This is a duplicate **business operation** at the entry API. You need a request idempotency key and uniqueness/transactions at the order creation point.

### Exercise 16 — DLQ for Poison Messages

A consumer fails to parse a message due to a missing required field; 10,000 retries all fail identically.

**Prompt:** What should be done instead of infinite retries?

**Guided Solution:** Classify it as a permanent schema error, route it to a DLQ/quarantine per policy, retain event ID/version/error metadata, alert, fix the schema/consumer, and replay safely. Do not silently drop important business events.

### Exercise 17 — Exponential Backoff

Retry delays follow \(d_k=\min(30,2^k)\) seconds for \(k=0,1,2,3,4,5\).

**Prompt:** What are the delays?

**Guided Solution:** 1, 2, 4, 8, 16, and 30 seconds. Add jitter to avoid synchronized retries, and set an overall retry budget/deadline.

### Exercise 18 — Jitter and Thundering Herd

5,000 workers simultaneously receive HTTP 503 and all retry at exactly 1 second later.

**Prompt:** What is the risk? How can it be improved?

**Guided Solution:** Synchronized retries can immediately overload the recovering service again. Add random jitter, rate limiting, circuit breakers, retry budgets, and honor `Retry-After` when provided by the API.

### Exercise 19 — Visibility Timeout

A job takes 45 seconds. The queue visibility timeout is 30 seconds. Worker A receives it at `t=0`, Worker B receives it again at `t=31`, while A is still running.

**Prompt:** Can two workers process it concurrently? What protects the state?

**Guided Solution:** Yes. Expiring visibility does not halt A. Use heartbeats/lease extensions, idempotency/atomic effects, or storage-level fencing; tune timeouts according to workload and recovery trade-offs.

### Exercise 20 — Fencing Tokens

A holds lease token 41, which expires; B acquires token 42. A reaches storage after B and tries to write with 41.

**Prompt:** What condition lets storage block A's write?

**Guided Solution:** Storage must atomically validate a **monotonic fencing token** on the write itself and reject stale tokens. Having the worker check "do I still hold the lease?" before making the call is insufficient due to races.

### Exercise 21 — Partitions and Ordering

Events `O100.v1`, `v2`, and `v3` are sent with the same key `O100` to one partition.

**Prompt:** Does that guarantee DB effects commit in order `1, 2, 3` if the consumer spawns 3 parallel async tasks?

**Guided Solution:** No. Partition delivery is ordered, yet async handlers can finish out of order. Serialize processing per key or enforce versioned conditional updates and gap handling.

### Exercise 22 — Out-of-Order Events

The projection for `O100` is currently at version 3/`CANCELLED`; a late event version 2/`CONFIRMED` arrives.

**Prompt:** Should `CONFIRMED` be written?

**Guided Solution:** Never regress versions. Skip if v2's effect was already applied, or reconcile gaps per contract using version checks and a state machine. Deduplication by `event_id` alone does not replace version checks.

### Exercise 23 — Calculating Backlog

A producer emits 600 messages/second; consumers process 400 messages/second for 120 seconds, assuming no retries or drops.

**Prompt:** Roughly how much does the backlog grow?

**Guided Solution:** \((600-400)\times120=24\,000\) messages. If this rate persists, the queue will keep growing; apply backpressure or add real processing capacity rather than expanding storage indefinitely.

### Exercise 24 — Little's Law

A stable system processes 150 jobs/second on average; average time from enqueue to completion is 0.4 seconds.

**Prompt:** How many jobs are in the system on average?

**Guided Solution:** \(L=\lambda W=150\times0.4=60\) jobs, assuming consistent measurement boundaries and steady state. Do not assume pushing 600 jobs in flight will increase throughput tenfold.

### Exercise 25 — DLQ Shrinks While Business Operations Remain Incomplete

Ops purges all DLQ messages so the dashboard turns green; several messages were unreconciled payment transactions.

**Prompt:** Why can this not be considered resolved?

**Guided Solution:** Deleting queue entries does not complete business effects and destroys diagnostic evidence. Triage by error class, reconcile with the source of truth/provider, perform approved replays or compensations, and retain audit records.

### Exercise 26 — Exactly-Once Streams vs. External DBs

A stream processor uses transactions to write to an output topic and commit input offsets. Next, it calls an external API to award loyalty points.

**Prompt:** Is the points API automatically guaranteed exactly-once execution?

**Guided Solution:** No. Broker transactions cover only supported broker resources. The external API requires an idempotency key, its own conditional write/transaction, and reconciliation on timeouts.

### Exercise 27 — Schema Evolution and Replay

A new consumer accepts only `schema_version=3`, while the topic still holds v1 and v2 events from several months ago.

**Prompt:** What are the risks and mitigations?

**Guided Solution:** Replays can trigger poison messages/DLQs or drop business events. Use versioned handlers, converters, compatibility tests, and an explicit support/migration policy for older versions.

### Exercise 28 — Consumer Lag vs. Log Retention

A log retains 10 million records within its retention window, while a consumer group has committed up to the latest offset.

**Prompt:** Is the consumer's backlog 10 million?

**Guided Solution:** No. Physical records kept for retention do not equal backlog. Measure **consumer lag / unprocessed progress** per group and partition rather than counting total log records.

### Exercise 29 — Tail Latency

A consumer processes 99% of messages in 1 second, and 1% in 30 minutes due to retries. The dashboard shows only healthy average throughput.

**Prompt:** Which metrics are missing?

**Guided Solution:** Age of oldest pending message, p95/p99 end-to-end completion time, retry/DLQ rates, deadline misses, and outbox lag. High throughput does not prove every order completes on time.

### Exercise 30 — Comprehensive Design

An order system includes Order DB, Inventory DB, Payment Provider, Notification, and Analytics. Crashes can occur anywhere; the broker delivers at-least-once; events may duplicate or arrive out of order.

**Prompt:** Propose at least six safeguards to preserve business correctness, along with a testing strategy.

**Guided Solution:** (1) Entry API uses a stable idempotency key so one intent never creates two orders; (2) Order DB commits the order and outbox row in the same transaction; (3) relay retries publishing with a stable `event_id`; (4) Inventory consumer uses an inbox/unique reservation business key and atomic DB updates; (5) aggregate versions/state machines prevent stale events from overwriting newer state; (6) Payment Provider is called with an idempotency key and queried on timeouts; (7) retry backoff/jitter/budgets/DLQ; (8) bounded concurrency/backpressure; (9) event schema versioning; (10) metrics/reconciliation. Test crashes before/after commits and ACKs, concurrent duplicate deliveries, producer retries, reordering, provider timeouts, DLQs, and replays. Measure correctness by **actual order counts, reservation counts, real provider charges, and final states**, not just handler invocation counts.

## 26. Summary and Reliable Delivery Design Checklist

### 26.1. Boundaries Never to Confuse

| Boundary | Who Confirms It? | What Does It Guarantee per Contract? | What Does It Not Guarantee Automatically? |
|---|---|---|---|
| API request accepted | Order Service | Order/request accepted in defined state | Downstream tasks completed |
| DB commit | DBMS | Changes in that transaction persisted | Broker/external systems received event |
| Producer publish ACK | Broker | Message accepted per durability policy | Consumer executed |
| Consumer receive | Broker/transport | Message delivered to a worker | Effect committed |
| Consumer business commit | DB/external sink | Effect committed within target system | Broker ACK arrived |
| Consumer ACK/offset commit | Broker/group | Progress recorded per protocol | No prior or future duplicates |
| Email/payment provider response | External system | Outcome per provider's API contract | Rest of workflow is consistent |
| DLQ insertion | Retry/dead-letter policy | Message quarantined for follow-up | Business operation succeeded |
| Log retention | Broker | Records kept per time/size policy | Unprocessed messages stay forever |

Before calling a workflow "done," pick the **true business completion milestone**, not an easily observed intermediate milestone.

### 26.2. Producer and Source Storage Checklist

- [ ] Does every message carry a **stable `event_id`** across all retries of the same event?
- [ ] Does the entry API enforce an idempotency key per **business intent** where needed?
- [ ] Are source DB mutations and event-publishing intent atomic via outbox/CDC or an equivalent mechanism?
- [ ] Do you avoid publishing "committed facts" before the source transaction commits without a coordination contract?
- [ ] Are the durability, replication, and quorum semantics of broker ACKs explicitly understood?
- [ ] Are retention and replay policies defined for both the outbox and event logs?
- [ ] Is the failure mode defined if the broker stays unavailable past deadlines?
- [ ] Are outbox dwell time and relay retry counts monitored?
- [ ] If multiple relays run, is there a claim/lease/partitioning policy to reduce contention?
- [ ] Do outbox payloads and versions capture **the exact event at occurrence time**?

### 26.3. Consumer and Correctness Checklist

- [ ] Is the consumer designed assuming messages can be **redelivered** and processed concurrently?
- [ ] Does the idempotency key match the exact **consumer/effect/business scope**?
- [ ] Do the marker and business effect in the same DB commit **atomically**?
- [ ] Are real unique constraints enforced by the DB rather than in-memory checks alone?
- [ ] Do consumer ACKs/offset commits occur only after the durable completion milestone?
- [ ] Are previously committed duplicates ACKed/no-oped according to contract?
- [ ] Are conflicts with active concurrent transactions waited on or retried per isolation level?
- [ ] Do version checks or state machines prevent stale events from overwriting newer state?
- [ ] When predecessor events are missing, is there a buffering, retry, or reconciliation rule?
- [ ] When a consumer emits downstream events, does it write to an outbox in the same transaction?
- [ ] For external side effects, are appropriate provider idempotency and reconciliation mechanisms in place?
- [ ] Are timeouts from external systems never treated as proof that the effect did not occur?

### 26.4. Errors, Retries, and DLQ Checklist

- [ ] Are failures classified into transient, permanent, business failure, and "unknown outcome"?
- [ ] Do retries enforce **attempt limits, deadlines, backoff, and jitter**?
- [ ] Are downstream rate limits and `Retry-After` headers respected?
- [ ] Are poison messages prevented from looping indefinitely and blocking the queue?
- [ ] Does the DLQ capture metadata needed for investigation and authorized replays?
- [ ] Is there an owner, alerting, and resolution workflow for DLQ business states?
- [ ] Do replays preserve the original event ID/key when replaying the same logical event?
- [ ] Are sensitive side effects protected against accidental re-execution during replays without state checks?
- [ ] Is deduplication marker retention at least as long as the redelivery/replay horizon?
- [ ] When retries reorder messages, is there an aggregate/version ordering strategy?

### 26.5. Capacity and Observability Checklist

- [ ] Have arrival rate \(\lambda\) and completion rate \(\mu\) been measured?
- [ ] Are bounded queues/backlogs and **backpressure** enforced when \(\lambda>\mu\) persists?
- [ ] Are worker and partition counts matched to real bottlenecks rather than oversubscribing DBs/APIs?
- [ ] Is prefetch tuned to processing time, visibility timeouts, and memory budgets?
- [ ] Are queue age, consumer lag, outbox lag, retries, DLQ, and dedup hits tracked?
- [ ] Are p95/p99 end-to-end completion times and deadline misses monitored?
- [ ] Do alerts catch a stalled partition or hot key even when aggregate throughput looks high?
- [ ] Do logs and traces correlate `event_id`, `correlation_id`, and business operation IDs?
- [ ] Is sensitive data minimized or redacted across messages, logs, and DLQs?
- [ ] Are publish, subscribe, replay, and DLQ-management permissions separated?

### 26.6. Pre-Production Testing Checklist

- [ ] Crash before and after source DB commit.
- [ ] Publish succeeds while producer ACK is lost.
- [ ] Relay publishes successfully then crashes before checkpointing.
- [ ] Consumer crashes before `BEGIN`, mid-transaction, and after `COMMIT` before ACK.
- [ ] Two consumers process the same message concurrently when a lease expires.
- [ ] Duplicate business requests generate two event IDs when API idempotency is missing.
- [ ] Rebalance/consumer restart causes older offsets to be re-read.
- [ ] Out-of-order delivery, version gaps, and stale event replays.
- [ ] Poison message handling, retry exhaustion, DLQ routing, bug fix, and replay.
- [ ] External provider timeout after the effect already committed.
- [ ] Broker or DB unavailability exceeding deadlines.
- [ ] Older schema versions remaining in retention when new consumers deploy.
- [ ] Verifying business invariants after each fault rather than merely checking ACKs.

### 26.7. Ten Key Takeaways

1. **Queues decouple processing time**, but they do not eliminate packet loss, downtime, transactions, or concurrency.
2. **Publisher ACKs, consumer ACKs, and business commits are separate milestones**.
3. **At-most-once** can lose work; **at-least-once** can deliver duplicates; **exactly-once** is meaningful only when transaction and effect boundaries are stated explicitly.
4. **Duplicates are normal** during retries, rebalances, lease expirations, and replays; safe reprocessing must be designed in.
5. **Event IDs, request idempotency keys, and business keys are not interchangeable**: they identify different scopes.
6. **Transactional outbox** binds event-publishing intent to the source DB commit; relays can still publish duplicates.
7. **Transactional inbox/unique business keys** help a consumer avoid duplicating DB effects; external side effects need their own contracts.
8. **Bounded retries, DLQs, and backpressure** keep systems stable; adding workers endlessly cannot fix a saturated dependency.
9. **Per-partition ordering does not guarantee ordered side effects**; versions and state machines protect state against late or duplicate events.
10. **Correctness must be verified via fault injection, business invariants, and reconciliation**, not just delivery counts or average throughput.

### 26.8. Knowledge Connection Diagram

~~~text
     Producer request
             |
        Business key
             |
     Source DB transaction
       |             |
  Business row   Outbox row
       |             |
       |         Relay / CDC
       |             |
       +------> Message broker
                     |
               Consumer group
                     |
                Receive/retry
                     |
               Inbox + idempotency
                     |
             Business DB transaction
                |             |
             Effect      Next outbox
                |             |
               ACK          Relay
                |
           Observability
   (lag / DLQ / p99 / reconciliation)
~~~

Every arrow in this diagram can fail. Reliable design begins by defining **where committed truth resides**, and then establishing retry and deduplication mechanisms at every boundary.

**Conclusion:** A distributed system cannot assume that packets, ACKs, messages, and business effects always happen exactly once or in the same order. Message queues enable asynchronous communication across services, yet they also introduce retries, redeliveries, and intermediate states into the problem. The pragmatic approach is **relying on durable sources of truth, local transactions, outboxes so publishing intent is never lost, inboxes or business idempotency so effects are never duplicated, versioning to protect order, and retries/DLQs/backpressure for bounded recovery**. Only when these invariants are observed and tested across crash boundaries can we credibly claim a messaging system is reliable.
