# Determining Event Emission Timing Before or After Commit and Failure Consequences

## 1. When Does an Event Become an External Fact?

A learner registers for a course. The use case transitions Enrollment from PENDING to CONFIRMED, and then the system needs to notify the billing, analytics, and email services.

If EnrollmentConfirmed is emitted **before commit**, consumers may receive the event while the transaction subsequently rolls back. Consumers believe the registration has been confirmed, yet the database does not have that state.

If the event is only emitted **after commit**, the database has saved successfully, but the process may crash before sending the message. The Enrollment state exists, yet other systems never find out.

Therefore, the question is not merely "emit before or after commit," but rather **what must be atomic, what can be eventual, and how the system recovers when failures occur between the two operations**.

This lesson belongs to the **Events and Long-Running Workflows** chapter of Clean Architecture. After this lesson, learners will be able to:

- Distinguish domain events from integration events.
- Explain the consequences of emitting events before commit versus after commit.
- Choose between same-transaction handlers, post-commit callbacks, or a transactional outbox.
- Keep events and business changes consistent across transactions.
- Design relays/consumers resilient to duplicates and retries.
- Test rollbacks, commits, publish failures, and idempotency.

## 2. Domain Events, Integration Events, and Messages

| Concept | Meaning | Example |
| --- | --- | --- |
| Domain event | Business event raised within the domain model | EnrollmentConfirmed |
| Integration event | Contract published for other systems/bounded contexts | EnrollmentConfirmedV1 |
| Message | Unit of transport across a broker/queue | Envelope with event ID, type, payload |
| Callback | In-process signal after a lifecycle point | Handler running after commit |

Domain events are typically created when an aggregate performs a valid transition. They may exist in memory before the transaction commits. **Creating an event in the domain does not mean the event has been published externally.**

Integration events should express a committed fact and have a stable contract. They should not be JPA entities, ORM proxies, or internal objects containing every aggregate field.

Example envelope:

~~~json
{
  "eventId": "evt-901",
  "eventType": "EnrollmentConfirmed",
  "schemaVersion": 1,
  "aggregateId": "enr-42",
  "aggregateVersion": 8,
  "occurredAt": "2026-12-10T09:00:00Z",
  "payload": {
    "studentId": "stu-7",
    "courseId": "course-42"
  }
}
~~~

occurredAt is the time the business event happened; publishedAt is the time the relay sends the message. The two timestamps can differ significantly.

## 3. Emitting Events Before Commit: The Phantom Event Risk

~~~mermaid
sequenceDiagram
    participant U as Use case
    participant DB as Database
    participant B as Broker
    participant C as Consumer
    U->>DB: BEGIN
    U->>DB: UPDATE Enrollment = CONFIRMED
    U->>B: Publish EnrollmentConfirmed
    B->>C: Deliver event
    U->>DB: COMMIT
    Note over DB: COMMIT fails / rolls back
    C->>C: Consumer has already processed event
~~~

If the broker receives the event before the database commits, consumers may act on state that does not exist. Billing might issue an invoice or send a success email even though the transaction was rolled back.

**Do not publish integration events to external systems before commit** if the event claims a change has succeeded.

### Pre-Commit Handlers Can Be Valid in a Narrow Scope

Handlers running synchronously within the **same local transaction** can update projections/other tables in the same database. If the handler fails, the transaction rolls back both the original change and the handler's work.

Conditions:
- The handler uses the same transaction/resource manager.
- Side effects stay strictly within that transaction.
- No calls to email, HTTP APIs, or brokers that do not participate in the same atomic transaction.
- The handler does not create uncontrollable loops or overly prolong the transaction.

This is an internal coordination mechanism, not a published integration event.

## 4. Publishing Directly After Commit: Avoiding Phantom Events but Risking Lost Events

~~~mermaid
sequenceDiagram
    participant U as Use case
    participant DB as Database
    participant B as Broker
    U->>DB: BEGIN
    U->>DB: UPDATE Enrollment
    U->>DB: COMMIT
    U->>B: Publish event
    B-->>U: ACK
~~~

Advantage: consumers receive the event only after the original state has committed.

However, there are two failure windows:

1. Database commit succeeds, process crashes before publishing: **lost event**.
2. Publishing succeeds, process crashes before recording that it was sent: recovery may publish again, creating a **duplicate**.

Callbacks such as afterCommit guarantee callback ordering within the transaction lifecycle, but an in-memory callback is not a durable queue. For important events, you cannot rely solely on callbacks.

Use post-commit callbacks for best-effort tasks where loss is acceptable, such as refreshing a cache with a TTL or secondary metrics. For integration events affecting billing, inventory, entitlements, or other workflows, the event must be persisted durably in the same transaction.

## 5. Transactional Outbox: State and Event Commit Together

The outbox resolves the dual-write between database and broker by **performing a single commit in the database**:

~~~mermaid
flowchart TD
    UC["Use case / domain transition"] --> TX["One database transaction"]
    TX --> A[("Enrollment state")]
    TX --> O[("Outbox event")]
    O --> R["Outbox relay"]
    R --> B["Message broker"]
    B --> C["Consumer"]
~~~

Within one transaction:
1. Save Enrollment in the CONFIRMED state.
2. Insert an outbox row containing the integration event.
3. Commit.

If the transaction rolls back, neither the state nor the outbox row exists. If the commit succeeds, the relay can send the event after process recovery.

The outbox does not require the database and broker to participate in a distributed transaction. It creates a **durable handoff**: the database stores events to be emitted; the relay forwards them to the broker.

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    claim_owner TEXT,
    lease_until TIMESTAMPTZ
);

CREATE INDEX ix_outbox_pending
    ON outbox_events(next_attempt_at, occurred_at)
    WHERE published_at IS NULL;
~~~

The payload is the serialized integration contract, not a persistence object. Store the schema version so consumers can handle message versions.

## 6. Writing Domain Changes and Outbox Through the Same Transaction Boundary

The Application owns the ports:

~~~java
public interface TransactionRunner {
    <T> T inTransaction(java.util.function.Supplier<T> work);
}

public interface EnrollmentRepository {
    Enrollment load(UUID enrollmentId);
    void save(Enrollment enrollment);
}

public interface Outbox {
    void append(IntegrationEvent event);
}
~~~

The domain aggregate creates the event on a valid transition:

~~~java
public final class Enrollment {
    private final UUID id;
    private final UUID studentId;
    private final UUID courseId;
    private Status status;
    private long version;

    public EnrollmentConfirmed confirm(Clock clock) {
        if (status != Status.PENDING) {
            throw new IllegalStateException("INVALID_TRANSITION");
        }
        status = Status.CONFIRMED;
        version++;
        return new EnrollmentConfirmed(
            id, studentId, courseId, version, clock.instant()
        );
    }
}
~~~

Use case:

~~~java
public final class ConfirmEnrollment {
    private final TransactionRunner transactions;
    private final EnrollmentRepository enrollments;
    private final Outbox outbox;
    private final Clock clock;

    public ConfirmEnrollment(
        TransactionRunner transactions,
        EnrollmentRepository enrollments,
        Outbox outbox,
        Clock clock
    ) {
        this.transactions = transactions;
        this.enrollments = enrollments;
        this.outbox = outbox;
        this.clock = clock;
    }

    public void execute(UUID enrollmentId) {
        transactions.inTransaction(() -> {
            Enrollment enrollment = enrollments.load(enrollmentId);
            EnrollmentConfirmed event = enrollment.confirm(clock);

            enrollments.save(enrollment);
            outbox.append(EnrollmentConfirmedV1.from(event));
            return null;
        });
    }
}
~~~

Critical condition: EnrollmentRepository and Outbox must participate in the **same transaction** configured by the composition root/adapter. Outbox.append only inserts a row; it does not send to the broker. If the two adapters use two different databases/transaction managers, this example is no longer atomic.

Another option is for the application to collect domain events and let a transaction-aware mapper convert them into outbox records. Either way, the integration event must be persisted in the same transaction as the state it describes.

## 7. Relay Sends After Commit and Accepts At-Least-Once

The relay selects unpublished rows, claims them with a lease in a short transaction, commits the claim, and then sends them to the broker. With PostgreSQL, multiple relays can use FOR UPDATE SKIP LOCKED:

~~~sql
BEGIN;

WITH candidates AS (
    SELECT event_id
    FROM outbox_events
    WHERE published_at IS NULL
      AND next_attempt_at <= now()
      AND (lease_until IS NULL OR lease_until < now())
    ORDER BY occurred_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events AS o
SET claim_owner = :worker_id,
    lease_until = now() + interval '30 seconds'
FROM candidates AS c
WHERE o.event_id = c.event_id
RETURNING o.event_id, o.event_type, o.payload;

COMMIT;
~~~

After committing, the relay publishes the claimed rows outside the database transaction. When the broker ACKs, the relay updates published_at and clears the lease provided event_id and claim_owner still belong to the current worker. When sending fails, the relay increments attempts, sets next_attempt_at according to backoff, and clears the lease. If the relay crashes, the lease expires so another worker can reclaim the row. Do not hold row locks/DB transactions while waiting on the network.

If publishing takes longer than the lease, another worker may reclaim the row and send a duplicate. Choose an appropriate lease duration, extend leases when needed, and keep consumers idempotent; leases reduce concurrent processing but do not replace deduplication.

A crash can happen after the broker has received the event but before the relay marks published_at. The relay will resend the same event ID. This is **at-least-once delivery**.

The outbox does not guarantee end-to-end exactly-once. Consumers must tolerate duplicates.

For multiple events of the same aggregate, if ordering matters, partition by aggregate ID, store the aggregate version/sequence, and have consumers detect out-of-order or missing events. Simply using ORDER BY occurred_at does not guarantee ordering across multiple relays/partitions.

## 8. Consumer Idempotency via Inbox/Deduplication

Consumers store processed event IDs in the same transaction as local changes:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Pseudo flow:

~~~java
void handle(EnrollmentConfirmedV1 event) {
    transactions.inTransaction(() -> {
        boolean firstDelivery =
            inbox.tryInsert("billing-projection", event.eventId());

        if (!firstDelivery) {
            return null; // Duplicate: do not apply side effect again.
        }

        billingProjection.recordEnrollment(event);
        return null;
    });
}
~~~

tryInsert must use a unique constraint and return false when the event already exists; in PostgreSQL, you can use INSERT ... ON CONFLICT DO NOTHING and check the number of inserted rows. Inserting into the inbox and updating the projection must share the same transaction. If processing fails, both roll back so the message can be redelivered.

If a consumer calls an external provider, the inbox transaction cannot atomically cover the provider. The consumer needs to pass the event ID/idempotency key to the provider or create a separate outbox for the subsequent side effect.

## 9. Failure Matrix: Different Failure Points Have Different Consequences

| Point in Time | Database State | Event/Message | Recovery Mechanism |
| --- | --- | --- | --- |
| Before transaction commit | Rolled back | No outbox row | Retry command with idempotency |
| State + outbox commit succeeds | Saved | Not yet sent | Relay reads outbox |
| Relay crashes before publish | Saved | Not yet sent | Relay retries |
| Broker receives, relay crashes before mark | Saved | Sent but unmarked | Resend; consumer dedupes |
| Consumer processes then crashes before ACK | Local state committed | Broker may redeliver | Inbox dedupe |
| Consumer fails before commit | Local state rolled back | Message not ACKed | Retry/DLQ per policy |
| Prolonged broker outage | Outbox backlog grows | Not delivered | Backlog monitoring, retry, and alerting |

Messages in a dead-letter queue do not mean the business issue has been resolved. Controlled replay or manual recovery is required, preserving the event ID and audit trail.

## 10. Choosing Before-Commit, After-Commit, or Outbox?

| Mechanism | Use When | Risks to Understand |
| --- | --- | --- |
| Pre-commit handler in the same transaction | Updating local data that must be atomic with the aggregate | Handler lengthens transaction; must not call external services |
| Post-commit in-process callback | Best-effort side effects where loss is acceptable | Process crash loses callback; callback error does not roll back commit |
| Transactional outbox | Events must be emitted durably to other systems | Relay is at-least-once; consumers need idempotency |
| Distributed transaction/2PC | Resource managers support it and true atomicity is required | Operational/dependency complexity; not the default choice |

Frameworks provide AFTER_COMMIT hooks or transaction synchronization. Hooks guarantee callback ordering within the transaction lifecycle; **they do not automatically turn callbacks into durable delivery**.

Do not emit events before commit hoping consumers will wait for the database. Do not publish after commit with an independent call assuming the event will never be lost.

## 11. Testing Emission Timing and Failure Windows

### Rollback Must Not Leave an Outbox Event

Integration test with a real database:
1. Begin transaction.
2. Save Enrollment CONFIRMED.
3. Insert outbox event.
4. Throw an exception before commit.
5. Read with a new connection: Enrollment is unchanged and the outbox has no row.

### Commit Must Create Both State and Outbox

Run the use case successfully; read with a new connection and verify Enrollment CONFIRMED along with an outbox event having the corresponding aggregate ID/version.

### Broker Failure Must Not Lose Events

Fake broker throws an error:
- The outbox row remains pending.
- Attempts/next retry are updated per policy.
- When the broker recovers, the relay sends the event with the **same event ID**.
- After ACK, the row is marked published.

### Duplicate Delivery Must Not Apply Side Effects Twice

Send the same event ID twice to the consumer; the inbox has only one record and the projection increments only once.

### Post-Publish Crash Window

Simulate a successful broker ACK and then stop the relay before updating published_at. Restart the relay; the broker may receive a duplicate, while the consumer still applies the side effect only once.

### Do Not Rely Exclusively on Mocks

Mocks can verify that the use case calls Outbox.append, but they do not prove that two repositories share the same transaction. Integration tests for rollback/commit using the same database transaction manager are required.

## 12. Anti-Patterns and Checklist

| Anti-pattern | Consequence | Adjustment |
| --- | --- | --- |
| Publishing integration events before commit | Consumers see uncommitted facts | Outbox inside transaction |
| Treating post-commit callbacks as durable | Crashes lose events | Durable outbox/queue |
| Writing state then publishing via independent call | Dual-write with event-loss window | Atomic state + outbox |
| Holding DB transaction during broker publish | Long locks, connection exhaustion | Commit first, relay outside transaction |
| Consumer assumes at-most-once delivery | Duplicate side effects | Inbox/idempotency |
| Treating every domain event as an integration event | Exposes internal model, unstable contract | Map to integration schema |
| Payload contains ORM entities | Lazy loading, schema coupling, PII | Explicit versioned DTO |
| Relying on occurred_at for ordering | Timestamps are insufficient to guarantee order | Aggregate version/partition |
| Deleting events immediately upon publish | Loses audit/replay capability | Retention/archival policy |
| Dead-lettering and forgetting | Workflows get stuck | Alerts, replay, and manual recovery |

Review checklist:
- Is the event a domain event or an integration event?
- Does it describe a fact that happened or a command requesting action?
- Should consumers ever be allowed to see the event before commit?
- Do pre-commit handlers share the same local transaction?
- Can after-commit callbacks tolerate loss on process crash?
- If durable delivery is required, do state and outbox share the same transaction?
- Does the relay retry with the same event ID?
- Does the consumer deduplicate in the same transaction as local side effects?
- Are version/schema evolution and ordering strategies in place?
- Are outbox backlog, retry counts, and dead-letters monitored?
- Are rollback, commit, broker failure, duplicates, and crash windows tested?

## 13. Summary

**Emitting before commit** risks publishing events whose transactions have not succeeded. **Publishing directly after commit** avoids phantom events but can lose events if the process crashes between commit and publish.

For critical integration events, a transactional outbox is usually the balanced choice: write business state and event in the same transaction, relay after commit, and have consumers process idempotently. Pre-commit handlers fit local impacts sharing the same transaction; post-commit callbacks fit when best-effort is acceptable or another durable mechanism already exists.

In Clean Architecture, the domain creates business facts, the application coordinates transactions and ports, persistence adapters write state/outbox, relay adapters send messages, and consumer adapters verify/dedupe. **Event emission timing is a decision about consistency and recoverability, not just where to place a publish function call.**
