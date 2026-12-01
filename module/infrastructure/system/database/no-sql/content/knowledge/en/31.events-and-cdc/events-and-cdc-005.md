# At-Most-Once, At-Least-Once, and the Scope of Exactly-Once Claims

In NoSQL systems, a business change can emit events delivered via Kafka, MongoDB Change Streams, DynamoDB Streams, Cassandra CDC, or a transactional outbox. Consumers receive these events to update search indexes, write reports, award loyalty points, or send notifications. Trouble strikes when **a consumer commits an effect and loses connectivity before acknowledging to the broker**: the broker may redeliver the same message. Without duplicate protection in the handler, a single business intent gets processed twice.

**At-most-once**, **at-least-once**, and **exactly-once** are guarantees on the number of times a unit of work is delivered or processed **within a defined scope**. They are not three modes you can unconditionally apply end-to-end from a source database through a broker to every external system.

In the **Events and CDC** chapter of the **NoSQL Database** module, this lesson analyzes message delivery, handler execution, and business effects; crash/ACK schedules; outbox, CDC, inbox, Kafka transactions, event ordering, replay, retention, external side effects, along with Java and SQL examples and exercises.

> **Rule of thumb:** Whenever you read an “exactly-once” claim, ask: **“Exactly once for what, at which commit boundary, and under what assumptions about retries, retention, and failures?”**

## 1. One Event Can Be Observed at Multiple Layers

The Booking Service emits:

~~~json
{
  "eventId": "evt-801",
  "eventType": "ReservationConfirmed",
  "reservationId": "res-420",
  "aggregateVersion": 12,
  "occurredAt": "2026-11-14T08:00:00Z",
  "data": {
    "listingId": "L42",
    "status": "CONFIRMED"
  }
}
~~~

~~~text
Booking DB → Outbox/CDC → Event broker
                              |
                              +→ Search projector
                              +→ Loyalty database
                              +→ Email provider
                              +→ Analytics warehouse
~~~

For `evt-801`, there are five distinct counts:

1. How many times does the broker **deliver the message**?
2. How many times is the Java handler `onEvent` **invoked**?
3. How many times does the Loyalty DB **commit reward points**?
4. How many times does the email provider **receive a send request**?
5. How many times did the Booking Service **confirm the reservation intent**?

These counts can differ. A handler invoked three times while the database commits only once is a case of **message redelivery without duplicate business effects**.

## 2. Three Semantic Layers to Distinguish

| Layer | What is counted | Example |
| --- | --- | --- |
| Delivery semantics | Times the broker/source delivers a message | Event E is redelivered |
| Execution semantics | Times the computation/handler runs | `onEvent(E)` executes twice |
| Effect semantics | Times a state change is committed | One award row is created |

Never vaguely say “the consumer processes exactly once” without clarifying whether you mean **method invocation**, **database transaction**, or **external API side effect**.

A more precise statement:

> The broker delivers events with at-least-once delivery. The Loyalty consumer uses a unique inbox marker and updates points within the same transaction, so a single event ID produces at most one effect in the Loyalty DB.

That is an **effect-once guarantee within the scope of the Loyalty DB**, not exactly-once delivery over the network.

## 3. At-Most-Once: No Duplicates, but Possible Loss

At-most-once delivery:

\[
\operatorname{deliveryCount}(m)\in\{0,1\}
\]

A consumer commits its offset before applying the effect:

~~~text
Broker                  Consumer                 Database
   |                        |                        |
   |------ Event E -------->|                        |
   |<-- ACK offset E -------|                        |
   |                        X crash                  |
   |                                                 |
   |                  Business effect never happened |
~~~

On restart, the consumer resumes after offset E. **Processing of E can be lost**, though no duplicate occurs.

### Appropriate Uses

- Telemetry/sampled metrics where occasional loss is acceptable.
- State that can be recomputed from another source.
- Scenarios where duplicate processing is riskier than dropping an unimportant record.

This is not the default choice for payment ledgers, booking confirmations, or data where drops are unacceptable.

## 4. At-Least-Once: No Unintended Drops, but Possible Repeats

At-least-once delivery:

\[
\operatorname{deliveryCount}(m)\ge1
\]

assuming the source/broker persisted the message durably, the message remains within retention, the consumer can recover, retries are active, and there is no permanent partition.

~~~text
Broker                  Consumer                 Database
   |                        |                        |
   |------ Event E -------->|                        |
   |                        |--- COMMIT effect ----->|
   |                        |<--------- OK ----------|
   |                        X crash before ACK       |
   |                                                 |
   |------ Redeliver E ---->|                        |
   |                        |--- effect again? ----->|
~~~

If the handler executes `points += 100`, two commits produce **200 points** instead of 100.

### Limits of “At Least Once”

Unconditional liveness cannot be promised: a broker can lose unpersisted records, retention can expire before replay, a consumer can fail persistently on a poison event, or permissions can be revoked. Therefore, you must document **failure assumptions, retry policies, and recovery plans**.

## 5. Exactly-Once: A Guarantee Must Have a Scope

For a clearly defined business effect, the goal:

\[
\operatorname{committedEffects}(m)=1
\]

consists of two parts:

- **Safety:** never commit more than once.
- **Liveness:** eventually commit at least once, under conditions where the system can complete work.

Example:

~~~text
Broker delivers E three times
   |
   +→ Attempt 1: atomic INSERT inbox + UPDATE points → COMMIT
   +→ Attempt 2: inbox conflict → NO-OP
   +→ Attempt 3: inbox conflict → NO-OP
~~~

Three handler executions can correspond to **one committed business effect**.

### What Is Not Automatically Guaranteed

A Kafka transaction does not automatically include PostgreSQL, MongoDB, Redis, email, or a payment provider. Each has its own commit/ACK. Never advertise “end-to-end exactly-once” without specifying how each boundary is handled.

## 6. Comparison Table of the Three Semantics

| Property | At-most-once | At-least-once | Exactly-once effect in a defined scope |
| --- | --- | --- | --- |
| Can messages/effects be lost? | Yes | No while liveness assumptions hold | No while valid work eventually completes |
| Can deliveries repeat? | No within delivery scope | Yes | Possible |
| Can handlers re-run? | Depends on implementation/scope | Yes | Possible |
| Can business effects repeat? | No if no retries | Yes if not idempotent | No within the proven boundary |
| Common mechanism | ACK/checkpoint before processing | ACK after processing, retries | Atomic dedup+effect or transaction protocol |

Fewer messages does not prove a system is “better.” Latency, correctness, throughput, and transaction cost determine the business trade-off.

## 7. What Is an ACK Actually Acknowledging?

~~~text
Producer → Broker ACK
Consumer → Broker offset commit
Database → Caller transaction ACK
Provider → Service HTTP response
~~~

| Signal | What it indicates | What it does not prove on its own |
| --- | --- | --- |
| Broker accepts record | Record accepted per broker policy | Sink has processed it |
| Offset commit | Group persisted progress | DB effect committed |
| Database ACK | DB reports commit per consistency/durability policy | Caller reliably received response |
| Payment API response | Provider reports status per contract | Shared transaction with broker |

An `ACKed` log entry is incomplete without knowing sender/receiver, pre-/post-ACK state, durability, and business identity.

## 8. Timeouts Create Unknown Outcomes

~~~text
Schedule A:
  Request is lost before reaching the server.
  No effect.

Schedule B:
  Server COMMITs the effect.
  Response is lost on the return path.
~~~

The caller observes the exact same `TimeoutException`. You cannot conclude the action did not happen.

~~~text
Client                       Server
  |-------- request --------->|
  |                            | COMMIT
  |<-------- response -----X   |
  | timeout                    |
~~~

Retries must carry a **stable operation identity**. If each retry generates a new `requestId`, the server may treat it as a separate business intent.

### Three Kinds of Identity

- `eventId`: identifies one logical event.
- `businessIntentId` or `idempotencyKey`: identifies one business intent.
- `aggregateVersion`: ordering of committed state for an aggregate.

These three values serve distinct functions; never substitute them arbitrarily.

## 9. At-Most-Once via Commit-Offset-First Ordering

~~~text
1. Fetch E at offset 52.
2. Commit offset 53.
3. Process E.
~~~

Crash between steps 2–3: E can be skipped forever. If the business cannot tolerate lost events, this protocol is unsuitable.

## 10. At-Least-Once via Commit-Offset-Last Ordering

~~~text
1. Fetch E at offset 52.
2. Process E and COMMIT sink effect.
3. Commit offset 53.
~~~

Crash between steps 2–3: the effect already occurred, the offset has not advanced, so E is redelivered.

Rebalances, ACK losses, or slow consumers can also cause redelivery. **Offsets manage progress, not deduplication locks in the sink database.**

## 11. Failure Windows Across the Pipeline

~~~text
Source DB → Outbox → CDC/Relay → Broker → Consumer → Sink
     A          B         C        D         E        F
~~~

| Failure point | Example | What must be protected? |
| --- | --- | --- |
| A | Source transaction rollback | Do not emit fake success events |
| B | DB commits, then process crashes | Outbox record must survive |
| C | Broker ACK lost after publish | Stable event ID, retry/dedup |
| D | Broker retention expires | Replay/rebuild/reconciliation |
| E | Handler crashes before effect commit | Retries must not lose intent |
| F | Sink COMMITs then crashes before offset ACK | Atomic idempotency |

**An ACK at C does not guarantee the effect at F.** Testing a generic network fault does not replace injecting faults right at each boundary.

## 12. Transactional Outbox

Unsafe dual-write pattern:

~~~text
UPDATE reservation in DB
COMMIT
PUBLISH ReservationConfirmed
~~~

If a crash occurs after COMMIT before PUBLISH, business state changed without emitting the event.

Outbox pattern:

~~~text
BEGIN source DB transaction
  UPDATE reservation = CONFIRMED
  INSERT outbox(eventId, type, payload)
COMMIT

Later: relay or CDC publishes outbox record
~~~

Source business state and event intent commit **within the same local transaction**. However, broker publication still sits outside that transaction.

### Why Can a Relay Publish Duplicates?

~~~text
T0: Read outbox event E.
T1: Publish E, broker ACKs.
T2: Crash before marking E published.
T3: Restart and publish E again.
~~~

That is a legitimate schedule for an at-least-once relay. Consumers must handle duplicates.

## 13. SQL Illustration of an Outbox

~~~sql
CREATE TABLE reservation (
    reservation_id UUID PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ
);
~~~

A logical transaction:

~~~sql
BEGIN;

UPDATE reservation
SET status = 'CONFIRMED', version = version + 1
WHERE reservation_id =
    '11111111-1111-4111-8111-111111111111'
  AND status = 'PENDING'
RETURNING version;

-- If not exactly one row updated: ROLLBACK.
-- Must use the actual version from RETURNING.

INSERT INTO outbox_event (
  event_id, reservation_id, aggregate_version,
  event_type, payload
) VALUES (
  '22222222-2222-4222-8222-222222222222',
  '11111111-1111-4111-8111-111111111111',
  12,
  'ReservationConfirmed',
  '{"reservationId":"11111111-1111-4111-8111-111111111111",
    "version":12}'::jsonb
);

COMMIT;
~~~

**Note:** Version 12 is an illustrative value. Real implementations must use the committed `RETURNING` value rather than hardcoding. Source request retries require a stable `request_id`, state-transition checks, and idempotency.

## 14. CDC: Change Data Capture

CDC collects committed changes from a database's log/change stream:

~~~text
Authoritative DB
      |
      v
Commit log / change stream
      |
      v
CDC connector
      |
      v
Broker topic
      |
      v
Consumer
~~~

Outbox and CDC are **not mutually exclusive**: an application can write an outbox in a transaction, and CDC publishes committed outbox rows.

### Checkpoint Schedules

If a CDC connector publishes E and crashes **before saving its source offset**, it can publish E again. If it checkpoints **before publishing**, a crash can skip E.

CDC also depends on source log retention, per-shard/partition ordering, resumability, and snapshot bootstrapping. A raw row change does not automatically form a domain event with a stable schema/semantics.

## 15. Concurrent Snapshot and CDC

During projection backfills:

~~~text
T0: Snapshot reads product version 10.
T1: Source commits version 11.
T2: CDC version 11 arrives at sink.
T3: Snapshot version 10 arrives late.
~~~

If the sink upserts in arrival order, state regresses v11 → v10.

**This is out-of-order delivery across two valid updates**, not a duplicate of the same event ID. You need snapshot watermarks, version guards, CDC catch-up, and protocol-backed reconciliation.

## 16. Transactional Inbox

At the sink, an effect-once pattern:

~~~text
Consumer receives E
       |
       v
BEGIN sink DB transaction
  INSERT unique processed_event(consumer, eventId)
  IF marker newly inserted:
      apply business mutation
  ELSE:
      skip duplicate
COMMIT
       |
       v
ACK broker offset
~~~

**The marker and effect must commit within the same atomic boundary.** If the marker lives in Redis while the effect lives in PostgreSQL, two independent writes can cause partial success or false completion.

## 17. SQL Inbox and Ledger Mutation

~~~sql
CREATE TABLE processed_event (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE booking_stats (
    listing_id TEXT PRIMARY KEY,
    confirmed_count BIGINT NOT NULL DEFAULT 0
);
~~~

Protocol:

~~~sql
BEGIN;

INSERT INTO processed_event(
    consumer_name, event_id, payload_hash
) VALUES (
    'booking-analytics',
    '22222222-2222-4222-8222-222222222222',
    'canonical-payload-hash'
)
ON CONFLICT DO NOTHING;

-- Execute the mutation below ONLY IF
-- the INSERT affected row count = 1.

INSERT INTO booking_stats(listing_id, confirmed_count)
VALUES ('L42', 1)
ON CONFLICT (listing_id)
DO UPDATE SET confirmed_count =
    booking_stats.confirmed_count + 1;

COMMIT;
~~~

**The UPDATE is a conditional application step** and must never execute unconditionally after an insert conflict. If `eventId` already exists with a **different payload hash**, raise an integrity error/quarantine rather than silently ignoring it.

### Crash Before COMMIT

Both marker and effect roll back; E retries validly.

### Crash After COMMIT, Before ACK

Broker redelivers E; the unique marker conflicts, so the effect does not repeat.

This guarantees **one sink DB transaction**, not an entire email/payment workflow.

## 18. Race Condition Between Two Consumer Workers

A check-then-act bug:

~~~text
Worker A: SELECT marker E → absent
Worker B: SELECT marker E → absent
Worker A: UPDATE points +100
Worker B: UPDATE points +100
~~~

Reading with SELECT first and updating afterward is unsafe. Use a **unique conditional INSERT/CAS** inside the same transaction as the business mutation.

In NoSQL, an atomic single-document update only protects the single-document scope promised by the DBMS. Keeping the marker and effect in **two documents** may require a multi-document transaction or a different aggregate design. Lock TTLs also do not replace unique effect guards because a stale worker can wake up after lease expiry.

## 19. Java Demo of Three Processing Schedules

The following example runs on Java 17+, simulating **at-most-once lost effect**, **at-least-once duplication**, and **at-least-once delivery with an inbox guarding against duplicate effects**.

Create `DeliverySemanticsDemo.java`:

~~~java
import java.util.HashSet;
import java.util.Set;

public final class DeliverySemanticsDemo {
    record Event(String id, int points) {}

    static final class NaiveSink {
        private int points;

        void apply(Event event) {
            points += event.points();
        }

        int value() {
            return points;
        }
    }

    static final class InboxSink {
        private final Set<String> processed = new HashSet<>();
        private int points;

        synchronized boolean applyOnce(Event event) {
            if (processed.contains(event.id())) {
                return false;
            }
            // Atomic critical section only within one JVM.
            points += event.points();
            processed.add(event.id());
            return true;
        }

        synchronized int value() {
            return points;
        }
    }

    public static void main(String[] args) {
        Event event = new Event("evt-801", 100);

        // ACK before effect, then crash:
        NaiveSink atMostOnce = new NaiveSink();
        System.out.println("At-most-once points="
                + atMostOnce.value());

        // Effect before ACK, crash, then redeliver:
        NaiveSink atLeastOnce = new NaiveSink();
        atLeastOnce.apply(event);
        atLeastOnce.apply(event);
        System.out.println("At-least-once points="
                + atLeastOnce.value());

        // Handler runs again; effect applies only once.
        InboxSink guarded = new InboxSink();
        boolean first = guarded.applyOnce(event);
        boolean again = guarded.applyOnce(event);
        System.out.println("Inbox first=" + first
                + ", redeliveryApplied=" + again
                + ", points=" + guarded.value());
    }
}
~~~

Compile and run:

~~~bash
javac DeliverySemanticsDemo.java
java DeliverySemanticsDemo
~~~

Sample output:

~~~text
At-most-once points=0
At-least-once points=200
Inbox first=true, redeliveryApplied=false, points=100
~~~

### Limitations

- No real broker, network, disk, or DB transactions.
- `HashSet` is not durable across restarts, and `synchronized` only protects a single JVM.
- Production must persist the marker and effect in the same durable transaction/conditional state.
- The demo does not prove exactly-once delivery; it illustrates **effect-once** with deduplication.

## 20. JDBC Skeleton for an Atomic Inbox

Example for PostgreSQL:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

final class AnalyticsConsumer {
    static boolean applyOnce(Connection db, UUID eventId,
                             String listingId, String payloadHash)
            throws SQLException {
        db.setAutoCommit(false);
        try {
            int inserted;
            try (PreparedStatement claim = db.prepareStatement(
                    "INSERT INTO processed_event "
                  + "(consumer_name,event_id,payload_hash) "
                  + "VALUES ('booking-analytics',?,?) "
                  + "ON CONFLICT DO NOTHING")) {
                claim.setObject(1, eventId);
                claim.setString(2, payloadHash);
                inserted = claim.executeUpdate();
            }
            if (inserted == 0) {
                // Production: verify stored payload hash.
                db.commit();
                return false;
            }
            try (PreparedStatement update = db.prepareStatement(
                    "INSERT INTO booking_stats "
                  + "(listing_id,confirmed_count) VALUES (?,1) "
                  + "ON CONFLICT (listing_id) DO UPDATE SET "
                  + "confirmed_count = "
                  + "booking_stats.confirmed_count + 1")) {
                update.setString(1, listingId);
                update.executeUpdate();
            }
            db.commit();
            return true;
        } catch (SQLException | RuntimeException failure) {
            try {
                db.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}
~~~

This is a **skeleton**: the caller manages connection lifecycle/restoring auto-commit; real code must check hashes on duplicates, manage isolation levels, and only ACK the broker **after** the sink transaction commits. Never place external HTTP side effects inside a SQL transaction and assume they are atomic with the DB.

## 21. Inbox Retention and Replay Horizon

~~~text
Day 1:  E processed; inbox marker stored.
Day 8:  Marker expired (7-day TTL).
Day 20: Operator replays E from 30-day broker log.
~~~

If the effect is `counter += 1`, E may be added a second time. You need:

- Deduplication retention aligned with the maximum replay/redelivery horizon.
- Or business-unique ledger keys with a sufficiently long lifecycle.
- Or replaying into a **new projection** and cutting over, rather than adding onto old results.
- Reconciliation to catch duplicates after manual replays.

**Inbox TTL is part of the consistency contract**, not merely a storage optimization.

## 22. Event ID Differs from Business Intent ID

Faulty client payment retry:

~~~text
Payment intent P1 captured.
HTTP ACK lost.
Client retries with NEW intent P2.
P2 captured.

Event A: PaymentCaptured(P1), eventId=evt-101
Event B: PaymentCaptured(P2), eventId=evt-102
~~~

An `eventId`-keyed inbox sees **two distinct events** and fails to stop the double charge.

Protection must happen at the payment authority using a **stable business idempotency key**, unique intent/payment states, and reconciliation. Event IDs prevent duplicate delivery; business IDs prevent duplicate intent.

## 23. Ordering Is Independent of Deduplication

Source:

~~~text
Inventory v10: remaining=3
Inventory v11: remaining=2
Inventory v12: remaining=1
~~~

Consumer receives `v12, v10, v11`. There is no repeated event ID, yet blind-upserting in arrival order causes state to regress.

Three layers of defense:

1. **Event ID deduplication:** prevents the same event from applying twice.
2. **Version/order:** prevents stale events from overwriting newer state.
3. **Gap/completeness:** detects missing intermediate events.

### Snapshots Differ from Deltas

`SetRemaining(1,version=12)` can replace older snapshots if the payload is complete. `Decrement(1,version=12)` is a delta: skipping version 11 yields wrong state. You need replay/gap handling and atomic updates matching the semantics.

## 24. Kafka Idempotent Producers and Transactions

In Apache Kafka:

- **Idempotent producer:** the broker can avoid duplicate records from producer batch retries per producer identity/sequence under supported conditions.
- **Transactional producer:** writes multiple Kafka records with commit/abort visibility.
- **Consumer offsets in transactions:** a Kafka→Kafka processor can commit outputs and source offsets inside the same Kafka transaction.
- **`read_committed`:** consumers skip aborted transactional records per protocol.

Producer idempotence **does not prevent application code from emitting two different business events** for one intent. Nor do Kafka transactions place PostgreSQL, Redis, or a payment provider into the same commit boundary.

## 25. Kafka Exactly-Once Processing for Kafka→Kafka

~~~text
Topic IN → Consumer/Transformer → Topic OUT
             |
             + Kafka transaction:
                 output records
                 consumed offsets
~~~

Logically, the processor does:

~~~text
beginTransaction
produce output for IN offset 52
send source offset 53 in same transaction
commitTransaction
~~~

Crash before transaction commit: uncommitted outputs are aborted/fenced per protocol; offsets are uncommitted; the processor can re-read the input.

Commit succeeds: outputs and consumed offsets are recorded in one Kafka transaction, given proper isolation/fencing/consumer-group configuration.

**The scope of the claim is Kafka records and offsets of the Kafka→Kafka pipeline**, not external sinks by default.

## 26. Kafka Transactions Do Not Include External DBs

~~~text
1. Consume Kafka E.
2. UPDATE PostgreSQL points += 100; COMMIT.
3. Produce output and COMMIT Kafka transaction.
~~~

Crash after step 2 but before step 3:

~~~text
PostgreSQL effect: committed.
Kafka input offset: not committed.
Replay E: possible.
~~~

Without an inbox in PostgreSQL, the effect is added again. Use a sink transaction unique marker or a distributed protocol supported by all participants if cross-system atomicity is required.

**Kafka EOS does not automatically give you PostgreSQL EOS.**

## 27. What Are the Limits of Stream Processing Frameworks?

Flink, Kafka Streams, and connector frameworks can provide exactly-once processing across **compatible source positions, state, and sinks**.

Before trusting that label, ask:

1. What does the checkpoint cover?
2. Does the output sink have a transaction/commit protocol participating in the checkpoint?
3. If a callback executes a non-idempotent HTTP POST, can the framework roll back that POST?
4. What happens on a crash after a side effect and before a checkpoint?
5. Will multi-day retention/replays exceed the deduplication window?

**A framework's guarantee holds only for the connectors and transaction boundaries it actually coordinates.**

## 28. NoSQL Change Streams and Checkpoint Semantics

- **MongoDB Change Streams:** resume tokens allow continuing reads, yet when the token is saved relative to the sink commit trades off loss vs. duplicates; check retention/change stream guarantees.
- **DynamoDB Streams:** sequences/shards, retention, and consumers via Lambda/KCL or custom code each have their own retry/checkpoint semantics.
- **Cassandra CDC:** ordering and replay depend on logs/connectors/versions; a raw row change is not an atomic multi-table business event by itself.

For any source:

~~~text
Where did source COMMIT?
Can the source replay?
Which key identifies each event?
Where is the checkpoint?
Where does sink COMMIT?
What if retention expires?
~~~

## 29. Batches and Partial Progress

A consumer processes E1–E100, commits E1–E60, and crashes before ACKing the batch. The broker can redeliver all of E1–E100.

Options:

- Per-event atomic inbox+effect.
- Batch transaction inside the same sink DB where appropriate.
- Idempotent business keys.
- Bounded batches/checkpointing after durable work.
- Retry/poison-message handling.

Never keep a `batchProcessed=true` flag in RAM and assume crashes will not change outcomes.

## 30. In-Progress Markers Differ from Completed Markers

Bug:

~~~text
1. Write inbox(E, IN_PROGRESS).
2. Crash before effect.
3. Retry sees marker and skips E.
~~~

If marker and effect do not share a transaction, use a state machine:

~~~text
CLAIMED → COMPLETED
       ↘ FAILED_RETRYABLE
       ↘ FAILED_PERMANENT
~~~

Add leases/recovery for in-progress work, recognizing a stale worker may wake up after lease expiry. Therefore, fencing or idempotent effects at the sink are still required.

## 31. External Payments and Notifications

### Payment

A payment API timeout could mean **the request never arrived** or **it captured and the ACK was lost**. Retrying with a new intent ID can charge twice. You need stable provider idempotency keys, state lookups, workflow logs, and reconciliation.

### Notification

An email provider returning `202 Accepted` may only mean **queued**, not proving the user receives exactly one physical email. You can guarantee **one notification intent in the database**, while actual delivery still depends on the provider and network.

**Do not advertise end-to-end exactly-once payments/emails without proof from every external boundary.**

## 32. Poison Events and Liveness

A malformed-schema event:

~~~json
{
  "eventId": "bad-55",
  "eventType": "PaymentCaptured",
  "amountMinor": "not-a-number"
}
~~~

Consumer retries forever and always fails parsing. The pipeline can stall.

Design:

- Distinguish transient from deterministic errors.
- Bound retries with budgets/backoff.
- Quarantine/DLQ with owner, reason, and replay capability.
- Fix producer/consumer and reprocess affected events.
- Never silently commit the offset and drop a business-critical event while still claiming exception-free “at-least-once effect.”

## 33. Consumer Group Rebalances

~~~text
Worker A owns partition P.
A processes E slowly.
Group rebalances P to B.
B processes E from last committed offset.
A resumes and tries to commit.
~~~

Both workers may attempt to apply the effect. Partition ownership is not an absolute lock inside an external database. Enforce unique/conditional effect guards, cancellation/fencing, and idempotency.

In multi-partition streams, ordering is guaranteed only within the corresponding partition/protocol scope—**there is no shared total order across all aggregates**. Partition by aggregate key if business ordering is required.

## 34. Observability: Track Effects, Not Just Messages

| Metric | What it reflects |
| --- | --- |
| Outbox oldest pending age | Stuck event intents |
| CDC lag/source position | How far behind source commits the connector is |
| Broker consumer lag | Unconsumed records |
| Delivery attempts per event | Redeliveries/duplicates |
| Inbox conflict rate | Deduplication activity |
| Sink commits/failures | Whether effects actually committed |
| Offset/checkpoint age | Durability of saved progress |
| DLQ size/oldest age | Unresolved poison events |
| Applied aggregate version | Is the state projection keeping up with source? |
| Source/sink reconciliation drift | Lost/duplicate business effects |

Traces should link `businessIntentId`, `sourceCommitId`, `eventId`, `brokerPartition/Offset`, `sinkTransactionId`, `inboxResult`, and `offsetCommitStatus`.

Never log sensitive payment data or PII just to trace retries.

## 35. Fault Matrix to Execute in the Lab

| ID | Fault injection | Expected outcome |
| --- | --- | --- |
| F1 | Producer crashes before broker accepts | Retry/repair from source intent |
| F2 | Publish succeeds, ACK lost | Event can republish with same ID |
| F3 | Source commits, app crashes before publish | Outbox/CDC recovers |
| F4 | Relay publishes, crashes before published flag | Consumer deduplicates |
| F5 | Consumer crashes before sink COMMIT | Marker/effect rolls back, retries |
| F6 | Consumer crashes after sink COMMIT before offset ACK | Redelivery without duplicate effect |
| F7 | Two workers process E concurrently | Unique marker wins once |
| F8 | Event v12 arrives before v11 | Version/gap handling |
| F9 | Snapshot v10 arrives after CDC v11 | Does not overwrite newer version |
| F10 | Rebalance while Worker A is committing | Late worker does not duplicate effect |
| F11 | CDC retention expires before recovery | Gap detected, rebuild triggered |
| F12 | Replay after inbox TTL | Deduplication limit detected |
| F13 | Payment provider commits, HTTP ACK lost | Stable payment intent and status query |
| F14 | Poison event fails repeatedly | DLQ/remediation, no infinite stall |

**Every test needs an oracle from authoritative business state**, not just counting ACKed messages.

## 36. Reconciliation by Business Identity

Suppose the source has 1,000 confirmed reservations and the sink ACKed 1,000 events. You cannot conclude there are 1,000 accurate effects: one reservation could be missing while another was counted twice.

Example invariant:

\[
\forall r\in ConfirmedReservations:
\quad \operatorname{loyaltyAwardCount}(r)=1
\]

if every confirmed reservation receives one reward. Across multiple campaigns, identity can be `(reservationId,campaignId)`.

Reconciliation should compare **sets of IDs, versions, and ledger rows**, not merely total counts. At scale, use partitioned comparisons/checksums, sampling, and rate-limited targeted repairs.

## 37. Processing Guarantee Specification Template

~~~yaml
pipeline: "booking-to-loyalty"
source:
  authority: "booking database"
  eventIntent: "transactional outbox"
  capture: "CDC of committed outbox"
delivery:
  semantics: "at-least-once under retention/recovery assumptions"
consumer:
  name: "loyalty"
  dedupeKey: ["consumer", "eventId"]
  effectBoundary: "loyalty DB transaction"
  effectGuard: "unique business award ID"
  checkpoint: "after sink commit"
guarantees:
  safety: "at most one award per business key"
  liveness: "eventual processing under stated assumptions"
exclusions:
  - "Network delivery and handler execution may repeat"
  - "External email and payment effects not covered"
operations:
  - "DLQ/replay and reconciliation"
  - "Inbox retention aligned to replay horizon"
~~~

This is a scope/precondition specification, not a drop-in broker configuration. It is far more meaningful than a `exactlyOnce: true` flag that omits transaction boundaries.

## 38. Common Misconceptions

| Misconception | Why it is wrong | Right direction |
| --- | --- | --- |
| ACK means the business effect committed | Multiple types of ACKs exist | Identify the exact commit boundary |
| At-most-once has no downside | Events can be lost | Accept loss or change semantics |
| At-least-once has no duplicates | Redelivery is normal | Idempotent sink |
| Exactly-once means the handler runs once | Handlers can replay | Prove committed effect count |
| Kafka EOS protects PostgreSQL | DB is outside Kafka transaction | Inbox/unique guard |
| Outbox guarantees broker publishes once | Relay can crash after publish | Stable event ID |
| CDC never duplicates | Checkpoints/restarts cause replays | Deduplicate/reconcile |
| Event ID equals business intent ID | Two events can share one intent | Stable business key |
| Inbox marker before effect is enough | Crash causes false completion | Atomic marker+effect |
| SELECT before UPDATE is safe | Concurrent workers race | Conditional unique claim |
| Arbitrary dedup TTL | Replay past TTL causes duplicates | Align retention |
| Highest version suffices for all events | Deltas require gap handling | Snapshot/delta policy |
| Deduplication guarantees ordering | Valid distinct events still arrive out of order | Version/partition discipline |
| Offset ACK proves sink commit | Offsets differ from sink state | ACK after commit + idempotency |
| Infinite poison-event retries | Blocks liveness | DLQ/remediation |
| One passing test is complete proof | Fails to cover all crash schedules | Crash matrix and reconciliation |
| Exactly-once email is easy to prove | Provider/recipient sit outside transactions | Specify notification intent scope |

## 39. Hands-on Exercises

### Exercise 1 — Three Layers

Broker delivers E three times, handler runs three times, sink commits once. Is this exactly-once delivery or exactly-once effect?

**Hint:** count committed effects.

### Exercise 2 — At-Most-Once

Consumer ACKs offset then crashes before processing. State the outcome and what is lost.

**Hint:** no duplicates, but effects can be missing.

### Exercise 3 — At-Least-Once

Consumer adds 100 points then crashes before ACK. Broker redelivers. Without an inbox, how do points change?

**Hint:** 200.

### Exercise 4 — Timeouts

Construct two schedules both causing a timeout: one uncommitted, one committed with a lost ACK. Why must the client not generate a new request ID on retry?

**Hint:** unknown outcome.

### Exercise 5 — Outbox

Write a local transaction updating a booking and inserting an outbox event. Describe the state on crashes before and after COMMIT.

**Hint:** shared source transaction.

### Exercise 6 — Relay Duplicates

Relay finishes publishing then crashes before recording the published flag. How must the event ID be preserved?

**Hint:** keep the same ID on retries.

### Exercise 7 — CDC Checkpoints

If a connector checkpoints before publishing and crashes, what can be lost? What if it checkpoints after?

**Hint:** loss vs. duplicate.

### Exercise 8 — Snapshots

Snapshot v10 arrives after CDC v11. Why is deduplicating by event ID insufficient?

**Hint:** two distinct updates, ordering.

### Exercise 9 — Inbox Atomicity

Marker commits separately before the effect. What happens on a crash in between? Move marker and mutation into the same transaction.

**Hint:** avoid false completion.

### Exercise 10 — Unique Constraints

Two workers both SELECT and see no marker for E. Why is check-then-act insufficient?

**Hint:** atomic conflict winner.

### Exercise 11 — Payload Mismatch

Same `eventId` with different payloads. Should it be ignored silently?

**Hint:** integrity violation.

### Exercise 12 — Business Identity

Two `PaymentCaptured` events have different IDs but the same business intent. Does an `eventId` inbox stop a double charge?

**Hint:** idempotency at the payment authority.

### Exercise 13 — Snapshot vs. Delta

If v12 arrives before v11, how does handling `SetRemaining(1,v12)` differ from `Decrement(1,v12)`?

**Hint:** snapshots can discard older state; deltas need the full sequence.

### Exercise 14 — Kafka Transactions

A processor consumes topic A, produces to topic B, and commits offsets in one Kafka transaction. What is the scope of exactly-once?

**Hint:** Kafka records and offsets.

### Exercise 15 — External Sinks

A processor updates PostgreSQL before the Kafka transaction commits and crashes. What can happen?

**Hint:** duplicate DB effect on replay; inbox.

### Exercise 16 — Framework Checkpoints

Flink checkpoints state, while a custom sink sends a non-idempotent HTTP POST. Can you promise an exactly-once external effect?

**Hint:** the external API does not participate in the sink commit protocol.

### Exercise 17 — MongoDB Resume

Saving resume tokens before sink COMMIT vs. after sink COMMIT introduces which two risks?

**Hint:** loss and duplicates.

### Exercise 18 — NoSQL Transaction Boundaries

A NoSQL store performs a conditional put on a marker while the effect updates a different document outside a transaction. Does this guarantee an atomic effect?

**Hint:** a conditional write on one document does not cover another document.

### Exercise 19 — Inbox Retention

Inbox TTL is 7 days, broker replay is 30 days. Construct a duplicate-effect schedule on day 20.

**Hint:** marker already expired.

### Exercise 20 — Poison Events

A malformed event causes the consumer to retry endlessly. Design a DLQ and post-fix replay without silently dropping business events.

**Hint:** remediation and explicit exceptions.

### Exercise 21 — Rebalances

Worker A processes E slowly, the partition moves to B, and A returns to commit late. What guard does the sink need?

**Hint:** unique business effect.

### Exercise 22 — Payments

Payment API captured the charge, then the response timed out. Why can Kafka transactions not prevent a double capture?

**Hint:** provider idempotency/status query.

### Exercise 23 — Email

Explain the difference between a notification intent in a DB and a physical email received by the recipient.

**Hint:** provider boundary.

### Exercise 24 — Reconciliation

Source has 1,000 reservations, sink has 1,000 ACKs. Why could one record still be missing and another duplicated?

**Hint:** compare sets, not just counts.

### Exercise 25 — Java Demo

Run `DeliverySemanticsDemo.java`, and explain the outputs 0, 200, and 100. What happens if `InboxSink.applyOnce` adds without checking the marker?

**Hint:** execution count differs from effect count.

### Exercise 26 — JDBC

In the JDBC skeleton, if inserting the marker succeeds while updating stats fails, what must the transaction do? What if the broker ACK is lost after the DB commits?

**Hint:** rollback or duplicate no-op.

### Exercise 27 — Metrics

Choose 8–10 metrics and IDs to investigate a reservation awarded points twice. Include `sourceCommitId`, `eventId`, `businessIntentId`, sink transaction, and consumer offset.

**Hint:** trace across boundaries.

### Exercise 28 — End-of-Chapter Design

Design a `ReservationConfirmed` pipeline from a NoSQL source through outbox/CDC, Kafka, a PostgreSQL loyalty ledger, and an email provider. Requirements:

1. Never lose event intent after source COMMIT.
2. Broker delivers at-least-once.
3. Loyalty effects never duplicate per business key.
4. Handle duplicates/out-of-order events and replays.
5. Align deduplication retention.
6. Describe email within its true scope.
7. Include a crash fault matrix and business reconciliation.
8. Write an exactly-once statement with clear conditions and exclusions.

**Hint:** map every commit boundary before picking a framework.

## 40. Design Checklist

1. Does “once” count delivery, execution, or business effect?
2. Is the business intent ID separate from the event ID?
3. Do source state and outbox commit in the same transaction?
4. Can the relay emit duplicates with the same event ID?
5. What durability level does the broker ACK indicate?
6. Does consumer offset commit before or after the sink effect?
7. Are inbox markers and business mutations atomic?
8. Can concurrent workers bypass check-then-act?
9. Are duplicate event IDs with mismatched payloads detected?
10. Does deduplication retention match the replay horizon?
11. Do per-aggregate ordering and gap handling match semantics?
12. Do snapshot+CDC pipelines have watermarks/version guards?
13. Is Kafka EOS claimed strictly within Kafka scope?
14. Do external payments/emails have separate idempotency/status contracts?
15. Do poison events have a DLQ and remediation path?
16. Can consumer rebalances cause late duplicate effects?
17. Is there a rebuild/reconciliation path when source log retention expires?
18. Do metrics track effect commits, lag, duplicates, checkpoints, and drift?
19. Have you fault-tested crashes before/after COMMIT and ACK losses?
20. Does the exactly-once statement clearly list assumptions and exclusions?

**If a design only sets `enableExactlyOnce=true` without specifying event identities, transaction boundaries, and crash handling between commit and ACK, the guarantee has no verifiable technical substance.**

## 41. Summary

1. **At-most-once** avoids duplicate delivery/processing within its defined scope, yet can drop work when checkpoints advance before effects.
2. **At-least-once** retries under durability/retention/recovery assumptions, making duplicate deliveries and handler re-executions normal events.
3. **Exactly-once effect** counts committed effects within a boundary, not necessarily exactly-once network delivery.
4. **ACKs and checkpoints live at multiple layers.** Timeouts can happen after commit, so retries need stable identities.
5. **Transactional outbox** binds business state to event intent at the source; relays/CDC can still emit duplicates.
6. **Atomic inbox + business mutation** at the sink protects effects from redelivery; unique keys, concurrency races, payload mismatches, and retention all matter.
7. **Kafka transactions are scoped to Kafka records/offsets**, never automatically encompassing PostgreSQL, MongoDB, Redis, payments, or email.
8. **Deduplication, ordering, and completeness are distinct problems.** Having zero duplicate event IDs can still yield wrong state if events arrive out of order or missing.
9. **Business idempotency and reconciliation** keep business intent accurate across multiple systems.
10. **Fault injection must test commit and ACK boundaries**, then verify against authoritative state rather than merely counting ACKs.

**Practical rule:** Whenever a CDC pipeline or event bus is promoted as “exactly-once,” draw the chain **source COMMIT → event intent → publish → consumer checkpoint → sink COMMIT → external effects**. Test the two hardest schedules: **crash before sink COMMIT** and **crash after sink COMMIT but before ACK**. Only when both schedules behave accurately under the stated assumptions does the processing guarantee hold real-world value.
