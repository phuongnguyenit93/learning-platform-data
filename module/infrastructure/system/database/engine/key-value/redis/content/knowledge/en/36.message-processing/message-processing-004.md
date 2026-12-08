# At-Least-Once Processing and Deduplication

## Objectives and Scenario

In the **Message Processing** chapter, this lesson explains how to build a Redis consumer that can recover from failures without duplicating business side effects. The focus is on Redis Streams, consumer groups, event identification, and idempotency design; List and Pub/Sub are used to clarify each mechanism's limits.

Suppose a Java service receives `OrderConfirmed` events to update an order summary table. A worker updates the database but dies before acknowledging Redis. Another worker receives the event again. If every delivery increments a counter, an order is counted twice. If it acknowledges before updating, a crash can cause the order not to be counted at all.

Two requirements must be solved together:

- **Do not drop unfinished work:** allow redelivery after failures.
- **Do not repeat completed side effects:** identify the event and apply changes safely on retry.

After this lesson, you will be able to identify failure windows, structure Streams read and recovery loops, scope deduplication keys, combine an inbox with a transaction, and design retention lifetimes for processed markers.

Redis examples use commands available in Redis 6.2 and later for `XAUTOCLAIM`. CLI commands are for a test environment, entered in an interactive `redis-cli` session. Displayed entry IDs are examples; when running, use the actual IDs returned by Redis.

## 1. What Does "At-Least-Once" Mean?

### 1.1. Delivery Differs from Processing

A message can pass through several milestones:

```text
Producer creates event
    -> Redis accepts data
    -> Redis delivers entry to worker
    -> worker applies business side effect
    -> worker acknowledges completion to Redis
```

**At-least-once delivery** is a design approach that allows redelivering a message when completion acknowledgement is missing. Consumers may therefore run multiple times for the same event. **At-least-once processing** also requires the application to retry properly and be able to finish the task; merely receiving the payload does not prove successful processing.

This guarantee is conditional: the message must still exist, have a recovery policy, not be dropped by retention, and the system must remain capable of continuing work. An event that always fails does not magically succeed via infinite retries.

**Idempotency** means applying the same request again produces no extra business side effect beyond the existing result. **Deduplication** is typically the mechanism that detects repeats to skip creating a new side effect. Deduplication helps implement idempotency, though an ephemeral store of IDs does not by itself create an end-to-end guarantee.

### 1.2. Scope of Each Redis Mechanism

| Mechanism | What Happens After Read | What Is Needed to Recover? |
|---|---|---|
| List with `BLPOP` | Element is removed from List | A regeneration source or other application mechanism; no built-in ack |
| List with `BLMOVE` to a processing List | Job remains in the processing list | Application-built ownership metadata, reaper, retries, and confirmation |
| Pub/Sub | Sent to actively listening subscribers | No channel replay history |
| Streams with consumer group | Entry can be recorded as pending | Ack after success, read pending, and claim abandoned work |

The processing List pattern is described in [LMOVE](https://redis.io/docs/latest/commands/lmove/). Pub/Sub has at-most-once semantics and provides no replay when a subscriber misses messages; see [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/). Streams provides the state needed to build redelivery, without making side effects outside Redis atomic.

## 2. Why Duplicate Processing Is Normal

### 2.1. Producer Does Not Know Whether Enqueue Succeeded

```text
Producer       Redis
   | XADD        |
   |------------>|
   |             | entry added
   |   response lost
   X<------------|
```

The producer sees a timeout while the entry may already exist. If it retries with `XADD ... *`, Redis can create a new entry with a different ID. Therefore, two different Stream IDs can carry the same business event.

### 2.2. Consumer Dies After Side Effect but Before Ack

```text
Worker A           Database           Redis
   | update            |                 |
   |------------------>|                 |
   |<------ commit ----|                 |
   X dies before XACK                    |
                                         |
Worker B claims same entry <-------------|
   | reapply?                            |
```

Redis only knows the entry has not been acked; Redis cannot know the database committed. Redelivery is necessary to avoid dropping work, yet causes duplicates if the consumer is not designed for reprocessing.

### 2.3. Slow Worker and Recovery Worker Run Concurrently

Worker A pauses for a long time due to GC or a slow dependency call. Worker B sees the entry exceeded idle threshold and claims it. A then resumes running. Claiming changes ownership in Redis but cannot cancel code or a remote call A is already executing.

`XAUTOCLAIM` uses idle time to transfer eligible pending entries to another consumer; this is not proof that the old process died. See [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

### 2.4. Ack Can Also Have an Ambiguous Outcome

`XACK` was executed by Redis, yet the response to the client was lost. A worker retrying ack may receive `0` because the entry is no longer pending. That value does not by itself prove the business side effect succeeded; the application must know from its own processing outcome. `XACK` removes the ID from the group's Pending Entries List, not from a transaction with external systems. See [XACK](https://redis.io/docs/latest/commands/xack/).

## 3. State Model and Operation Order

A single processing attempt can be modeled as:

```mermaid
stateDiagram-v2
    [*] --> Undelivered
    Undelivered --> Pending: XREADGROUP
    Pending --> Processing: worker starts
    Processing --> Committed: side effect and processed marker commit
    Committed --> Acked: XACK
    Processing --> Pending: error or worker crash
    Committed --> Pending: worker dies before ack
    Pending --> Processing: re-read or claim
    Acked --> [*]
```

`Committed` is a state in the application model, not a state Redis observes directly. When an entry returns after commit, the consumer checks the durable marker to conclude the side effect completed and then acks that entry.

Standard ordering for a side effect stored in a transactional database:

```text
receive message
    -> validate identity and payload
    -> inside one transaction:
           record event marker if not previously processed
           apply business change if first time
    -> commit
    -> XACK
```

| Failure Point | Desired Outcome on Redelivery |
|---|---|
| Before transaction | No side effect yet; process normally |
| After writing marker but before commit | Transaction rolls back; retry allowed |
| After business change but before commit | Both marker and change roll back together |
| After commit but before ack | Detect already processed, create no new side effect, then ack |
| After ack but response lost | Safely retry ack per contract; do not rerun business logic just for ack timeout |

If commit times out, the outcome may be ambiguous. Never infer from an exception that the database definitely rolled back. Subsequent attempts use the same identifier and unique constraint to determine the outcome rather than generating a new event ID.

## 4. Get Identification Right Before Picking Marker Storage

An envelope may include:

```json
{
  "eventId": "evt-8f0f2c",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateId": "order-42",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T08:30:00Z",
  "traceId": "trace-a93b",
  "data": {
    "customerId": "customer-17"
  }
}
```

Each field serves a distinct role:

| Field | Role |
|---|---|
| `eventId` | Identifies the same event across retries, redeliveries, and forwarding |
| Stream entry ID | Identifies one entry within one Stream; used for reading and acking |
| `aggregateId` | Identifies the related business entity |
| `aggregateVersion` | Supports checking entity order or version |
| `traceId` | Traces an execution flow; not used by default for deduplication |
| `schemaVersion` | Selects how to decode the payload |

Producers must keep `eventId` unchanged when resending the same event. Generating a new ID on every retry makes consumers treat them as independent events. The identifier should be stored with the source record or outbox so it survives producer restarts.

Do not deduplicate solely by hashing the entire payload: two valid events can have identical contents, and the same event can change JSON serialization. Hashing can help detect cases where the same ID carries conflicting payloads, given a clearly defined canonicalization rule.

### Deduplication Scope

If both the summary service and the notification service need to process `evt-8f0f2c`, they should not block each other with a global "this event is processed" marker. The logical key is usually:

```text
(handler or side-effect purpose, eventId)
```

For example, `order-summary + evt-8f0f2c` is independent of `customer-notification + evt-8f0f2c`. Avoid putting ephemeral consumer names into the scope: two workers of the same handler must share the same deduplication barrier.

When changing handler versions or replaying history, explicitly decide whether to preserve the same side effect or produce a new outcome. Changing the marker prefix just to "rerun cleanly" can duplicate external side effects.

## 5. Organizing Redelivery with Redis Streams

### 5.1. Reading New Entries and Keeping Pending State

Initialize in a fresh test namespace:

```text
XGROUP CREATE demo:{orders}:events order-summary 0 MKSTREAM
XADD demo:{orders}:events * eventId evt-501 orderId order-42 eventType OrderConfirmed
XREADGROUP GROUP order-summary worker-a COUNT 10 BLOCK 5000 STREAMS demo:{orders}:events >
```

`>` reads entries never delivered to the group. On normal reads, Redis adds delivered entries to the **Pending Entries List**, abbreviated **PEL**. Do not use `NOACK` when unfinished work must be tracked. `BLOCK 5000` waits up to 5,000 milliseconds when appropriate; a read timeout does not imply a business error. See [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/).

After commit succeeds, ack the actual ID received:

```text
XACK demo:{orders}:events order-summary 1730000000000-0
```

Ack only affects this group's PEL. The payload can remain in the Stream to serve other groups or replays; see [XACK](https://redis.io/docs/latest/commands/xack/).

### 5.2. Reading Pending and Recovering Other Workers

Inspect:

```text
XPENDING demo:{orders}:events order-summary
XPENDING demo:{orders}:events order-summary - + 10
```

The detailed form lets you view owning consumer, idle time, and delivery count; see [XPENDING](https://redis.io/docs/latest/commands/xpending/).

Read pending entries belonging to the same consumer name:

```text
XREADGROUP GROUP order-summary worker-a COUNT 10 STREAMS demo:{orders}:events 0
```

To take over work left overly idle by another consumer:

```text
XAUTOCLAIM demo:{orders}:events order-summary worker-b 60000 0-0 COUNT 10
```

The application must process returned entries, then continue scanning using the returned cursor. When the cursor is `0-0`, one scan pass completes; that does not mean all pending entries have been processed. After an interval, scan again to catch newly overdue entries. Response structures vary by version; use a compatible client. See [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

The 60-second threshold is illustrative. Choose the threshold based on processing duration, dependency timeouts, and possible outages. Reclaiming too early increases concurrent execution; reclaiming too late prolongs recovery.

### 5.3. Do Not Write Only a `>` Read Loop

A complete worker needs three entry paths feeding the same idempotent handler:

```text
new entries from > -----------------\
                                     -> handle(event) -> commit or detect duplicate -> ack
current consumer's pending ---------/
entries recovered via claim --------/
```

If you only read new entries, pending entries from a dead worker can sit stranded while new workers process normally. If you only reclaim without retry/backoff management, a persistently failing message can be retried continuously.

## 6. Inbox in the Same Database as the Business Side Effect

### 6.1. Why Share a Transaction?

An **inbox** table records events a handler has applied. A unique constraint acts as the barrier preventing two workers from applying side effects for the same identifier.

PostgreSQL example:

```sql
CREATE TABLE processed_event (
    handler_name varchar(100) NOT NULL,
    event_id varchar(200) NOT NULL,
    payload_hash varchar(64) NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (handler_name, event_id)
);

CREATE TABLE order_summary (
    order_id varchar(200) PRIMARY KEY,
    observed_events bigint NOT NULL
);
```

`payload_hash` in the example is the hex SHA-256 of content canonicalized per contract. It is used to detect ID reuse with different content; the primary identifier remains the handler and event ID pair.

Inside one transaction:

```sql
INSERT INTO processed_event (handler_name, event_id, payload_hash)
VALUES ('order-summary', 'evt-501', 'HASH_DA_TINH')
ON CONFLICT (handler_name, event_id) DO NOTHING;
```

If one row was inserted, apply the business update. If no row was inserted due to conflict, read the existing record, verify the hash, and treat it as a redelivery. `ON CONFLICT DO NOTHING` and conflict targets are described in [PostgreSQL INSERT](https://www.postgresql.org/docs/current/sql-insert.html).

The processed marker and business update must commit together. Transactions wrap changes under all-or-nothing principles; see [PostgreSQL Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html).

Do not use `SELECT not exists -> process -> INSERT marker` without a unique constraint and proper transaction. Two workers can both read "not exists" and both apply the side effect.

### 6.2. JDBC Example for PostgreSQL

The Java snippet below illustrates the database side effect. It uses a configured `DataSource`, `READ_COMMITTED` transaction isolation or a setting compatible with the flow, and PostgreSQL syntax. Redis client calls sit outside the method so transaction boundaries stay explicit.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLTransientException;

public final class OrderSummaryHandler {
    private static final String HANDLER = "order-summary";

    public record Event(String eventId, String orderId, String payloadHash) {}

    public enum Outcome { APPLIED, ALREADY_APPLIED }

    public static Outcome applyOnce(DataSource dataSource, Event event)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement statement = connection.prepareStatement("""
                    INSERT INTO processed_event
                        (handler_name, event_id, payload_hash)
                    VALUES (?, ?, ?)
                    ON CONFLICT (handler_name, event_id) DO NOTHING
                    """)) {
                    statement.setString(1, HANDLER);
                    statement.setString(2, event.eventId());
                    statement.setString(3, event.payloadHash());
                    inserted = statement.executeUpdate();
                }

                if (inserted == 0) {
                    verifyExistingHash(connection, event);
                    connection.commit();
                    return Outcome.ALREADY_APPLIED;
                }

                try (PreparedStatement statement = connection.prepareStatement("""
                    INSERT INTO order_summary (order_id, observed_events)
                    VALUES (?, 1)
                    ON CONFLICT (order_id) DO UPDATE
                    SET observed_events = order_summary.observed_events + 1
                    """)) {
                    statement.setString(1, event.orderId());
                    statement.executeUpdate();
                }

                connection.commit();
                return Outcome.APPLIED;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void verifyExistingHash(Connection connection, Event event)
            throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement("""
            SELECT payload_hash FROM processed_event
            WHERE handler_name = ? AND event_id = ?
            """)) {
            statement.setString(1, HANDLER);
            statement.setString(2, event.eventId());
            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    throw new SQLTransientException("Retry inbox transaction");
                }
                if (!event.payloadHash().equals(result.getString(1))) {
                    throw new IllegalArgumentException(
                        "Same eventId with different payload");
                }
            }
        }
    }
}
```

Inputs must be validated before calling the method: non-empty IDs, contract-computed hash, and supported event type. The example uses text blocks and records, suitable for Java 17 and later. This illustrates database processing, not a standalone Redis consumer program.

The Redis processing loop calls `applyOnce` and only then calls `XACK`. Both `APPLIED` and `ALREADY_APPLIED` allow acknowledging the current entry. If the same `eventId` was published as two distinct entries, acknowledge each entry after processing, even though the side effect occurred only once.

If `applyOnce` throws because commit is ambiguous, preserve retry capability with the same ID. Never mark success merely because rollback was attempted. Hash-mismatch errors should be quarantined or investigated, not silently treated as valid duplicates.

JDBC controls transactions via `setAutoCommit(false)`, `commit`, and `rollback`; see [JDBC Transactions](https://docs.oracle.com/javase/tutorial/jdbc/basics/transactions.html). When using connection pools or framework transactions, follow the pool or framework's connection and state rules; do not mix manual transactions with framework transactions without clear ownership.

## 7. Why `SET NX EX` Alone Is Not Enough

A common approach:

```text
SET demo:done:order-summary:evt-501 1 NX EX 86400
```

If it succeeds, the worker executes business logic; otherwise, it skips. `NX` creates the key only when absent, and `EX` sets TTL in seconds; see [SET](https://redis.io/docs/latest/commands/set/).

### Writing Marker Before Side Effect

```text
SET marker succeeds
    -> worker dies
    -> side effect has not occurred
    -> next delivery sees marker and skips
```

The result is a lost side effect despite redelivery. Here the marker only proves "someone started", not "completed".

### Writing Marker After Side Effect

```text
Side effect succeeds
    -> worker dies
    -> marker absent
    -> next delivery runs side effect again
```

The result is a repeated side effect. Swapping the two operations does not close the failure window between two independent systems.

### Using Marker as an In-Progress Lock

A lease can reduce the number of concurrent workers, but distinguish:

| State | Meaning |
|---|---|
| `PROCESSING` | One worker has permission to try for a configured duration |
| `COMPLETED` | Side effect committed with evidence for recognition |
| Lease expired | May allow retry; does not prove the old side effect did not happen |

A busy worker can outlive the lease. A new worker acquires the lease and both apply side effects. Owner tokens and owner-checked release help manage the lock, yet side effects outside Redis still need idempotency, version checks, or fencing enforced by the target itself.

### When Side Effects Live Entirely in Redis

If both business data and the marker reside in the same Redis, you can design a script or Redis Function to check the marker and update state as an operation un-interleaved with other clients. In cluster mode, involved keys must satisfy slot constraints.

However, atomic execution does not mean a failing script rolls back writes executed beforehand. Validate key types, arguments, and error paths; avoid thinking of Lua like a relational database transaction. Scripts must also never make an HTTP call expecting it to be atomic with Redis. See [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/) and [Redis transactions on errors and rollback](https://redis.io/docs/latest/develop/using-commands/transactions/).

When a Redis marker only serves as an accelerating cache over a durable inbox, cache misses must fall back to the source of truth. A cache marker must never decide to skip a side effect not yet proven complete. Also account for database restores to an earlier snapshot while the cache still holds newer markers.

## 8. External Side Effects: Email, HTTP, and Partner Systems

One database transaction cannot enclose remote side effects. For example:

```text
BEGIN
    write inbox
    call create-shipment API
COMMIT
```

If the API succeeds while the transaction rolls back, retries can still create another shipment. Holding a transaction open during an API call also increases lock and database-connection hold times.

Depending on the receiving system's contract, you can choose one of these directions:

1. **Idempotency key at receiver:** use `eventId` or a stable operation ID. The receiver must store outcomes and enforce rules when the same key arrives with a different payload.
2. **Outbox for side-effect intent:** consumer writes inbox, state changes, and an outbound request record in the same transaction. A dispatcher reads the outbox and calls externally with retries. The dispatcher still needs idempotency or reconciliation because it also has a "sent but not yet marked" window.
3. **Reconciliation by business ID:** when a response is lost, query shipment by request ID before creating a new one, if the API supports it and consistency rules allow.

These are application design patterns, not Redis commands you turn on. Verify idempotency-key retention lifetimes, outcome query capabilities, and side-effect scope on the partner system.

If the receiver lacks a suitable mechanism, document what duplication can occur and how to compensate. Never claim an exactly-once effect just because the Redis consumer placed `XACK` correctly.

## 9. Deduplication Marker Lifetime Is Part of Correctness

A one-day TTL is not automatically safe just because messages usually process in seconds. The same event can return due to:

- A worker staying pending for a long time.
- Extended producer retries after an outage.
- A backup or event store being replayed.
- A DLQ being reprocessed after several days.
- An operational tool republishing old events.

Determine **how long an event can still be redelivered**. In a bounded system, set marker retention longer than that horizon plus a safety margin. Do not mechanically add numbers if a replay process already exceeds the original window.

If old events can be replayed indefinitely, a finite TTL cannot guarantee deduplication forever. You may need a durable ledger, unique constraints on the business entity itself, or a rule that out-of-window events undergo separate verification.

| Marker Storage | Advantage | What Must Be Designed |
|---|---|---|
| String with TTL in Redis | Compact, auto-expiring | TTL window, eviction, data loss, and atomicity with side effect |
| Set of event IDs | Convenient membership check | Growing size; TTL usually applies to the whole key rather than each member |
| Hash storing processing state | Can hold owner, status, timestamps | State transitions, mid-operation crashes, and cleanup policy |
| Inbox in business database | Shares transaction with side effect | Storage, indexes, and archiving/cleanup rules |
| Unique constraint on side effect | Attached directly to business entity | Must pick the right logical key and rule for differing payloads |

Do not purge inbox rows simply because an entry was acked: another copy with the same `eventId` could still be published afterward. Before deleting markers, prove old events can no longer return or that another protective layer takes over.

## 10. Redis Persistence and Limits of Guarantees

PEL, payloads, and Redis markers all depend on the system's data retention capability. Distinguish:

- **Worker failure:** pending entries and claiming can help recover.
- **Redis data loss:** without payloads, pending entries cannot reconstruct lost content.
- **Failover:** asynchronous replication can leave a window losing some updates already replied as successful.
- **Retention:** Stream trimming or deletion can remove payloads still needing processing.
- **Eviction/TTL:** a marker or queue can vanish under memory and expiration policies.

Design RDB/AOF for acceptable data loss and test recovery; see [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/). Evaluate replication and failover windows separately; see [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Do not use length-only trimming and assume all groups have finished the dropped entries. `XTRIM MAXLEN` caps entry count, without proving data age or completion across all consumers; see [XTRIM](https://redis.io/docs/latest/commands/xtrim/). Acknowledged-aware retention features depend on Redis version and must be verified against the running server.

With Redis Cluster, a multi-key script or transaction must align on hash slots. For instance, source Stream `demo:{orders}:events` and DLQ `demo:{orders}:dlq` share a hash tag when related updates must run in one slot; see [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

A database inbox for deduplication does not recover events lost before first processing. Evaluate the producer path, persistence, and source replayability as well.

## 11. Bounded Retries and Unprocessable Messages

Do not treat all exceptions identically:

| Error Category | Recommended Response |
|---|---|
| Temporary database disconnect | Retry with the same event ID, with backoff and load limits |
| Deadlock or serialization failure | Retry entire transaction per database policy |
| Ack timeout after commit | Retry ack; on redelivery, inbox detects duplicate |
| Malformed schema payload | Quarantine, record reason, and alert |
| Same event ID with different payload | Halt side effect for that message and investigate conflict |
| Business error waiting on prior data | Apply dedicated wait or ordering policy; avoid rapid retries |
| Message exceeds retry limit | Move to DLQ per policy, preserving full identifiers |

Streams delivery count reflects delivery tracking, not always actual business attempts. Re-reading pending or claiming can affect delivery counts. Do not rely on this single number as the entire business retry ledger; see [Streams and delivery counter](https://redis.io/docs/latest/develop/data-types/streams/).

Moving to a DLQ also has a failure window. Persist the message and reason before relinquishing responsibility in the original group, while preventing duplicate DLQ records on crashes between write and ack. When reprocessing from the DLQ, retain `eventId` to deduplicate prior side effects; create a new request only when the business genuinely considers it a new action.

## 12. Observability and Testing Failure Windows

Separate metrics clearly:

- New, redelivered, and claimed entry counts.
- Actually committed new side effects.
- Valid duplicates skipped by the inbox.
- ID/payload conflicts.
- Oldest pending age, per-group lag, and completion duration.
- Transaction errors, ack errors, DLQ counts, and inbox growth rate.

Rising duplicates can stem from slow dependencies or overly aggressive reclaiming. They do not automatically prove the producer is broken. Log `eventId`, Stream key, entry ID, handler, and outcome, while avoiding logging unnecessary sensitive payloads.

### Controlled Practice Exercise

Use a dedicated namespace and simulate side effects with the `order_summary` table:

1. Publish an event, process, and ack. Verify `observed_events = 1`.
2. Republish the same `eventId` in a new entry. Verify the counter stays at 1 and both entries are acked.
3. Stop a worker before commit. Redeliver and verify the side effect appears only after a successful transaction.
4. Stop a worker after commit but before ack. Claim with another consumer; verify the outcome is `ALREADY_APPLIED`.
5. Have two workers process the same event concurrently. Verify the unique constraint prevents incrementing twice.
6. Use the same `eventId` with a different payload hash. Verify the message is not silently ignored as a valid duplicate.
7. Simulate an ack timeout. Verify the consumer neither mints a new event ID nor reruns side effects unchecked.
8. Test purging markers and replaying on test data to observe the deduplication lifetime boundary.

The verification goal is business state after failure and recovery, not merely how many times the handler ran. For the counting example, the invariant to maintain is:

```text
observed_events = number of distinct valid eventIds committed for that handler and order
```

A function may execute multiple times yet produce only one committed side effect. A complete design must specify where that evidence lives, how long it is kept, how entries are recovered, and how ambiguous send or commit outcomes are handled.
