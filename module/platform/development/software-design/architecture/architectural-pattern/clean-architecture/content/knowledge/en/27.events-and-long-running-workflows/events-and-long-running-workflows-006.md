# Handling Duplicate Messages, Out-of-Order Delivery, and Guaranteeing Idempotency

## 1. Why Must Consumers Assume Messages Can Arrive Multiple Times?

A learning platform emits an EnrollmentConfirmed event to billing, analytics, and notification services. The broker may redeliver a message when the consumer has processed it but the ACK was lost; the outbox relay may also resend after a crash. In addition, multiple workers, retries, or partition rebalancing can cause messages to arrive out of order.

Example of a consumer receiving the same message twice:

~~~text
EnrollmentConfirmed(evt-101)
EnrollmentConfirmed(evt-101)  // redelivery
~~~

If each delivery creates an invoice or increments enrollment counts, data will be duplicated.

Another case:

~~~text
EnrollmentUpdated(sequence=12)
EnrollmentUpdated(sequence=11)
~~~

If event 12 overwrites state with newer values and event 11 is applied afterward, the projection can regress to an older state.

In distributed systems, you must design under the assumption of **at-least-once delivery and potentially out-of-order arrival**. The goal is for the business effect to be applied exactly once within the consumer's scope, while detecting and handling invalid ordering.

After this lesson, learners will be able to:

- Distinguish duplicate delivery, duplicate business commands, and out-of-order messages.
- Use event IDs and inbox/deduplication to handle repeated messages.
- Use stream sequences/cursors to detect stale, missing, and out-of-order messages.
- Protect side effects with transactions and idempotency keys.
- Design controlled retries, deferral, replay, and dead-lettering.
- Test concurrency, crash after commit, and duplicate delivery.

## 2. Three Concepts That Must Not Be Conflated

| Concept | Question | Example |
| --- | --- | --- |
| Duplicate delivery | Was the same message delivered multiple times? | event ID evt-101 appears twice |
| Duplicate command | Did the client resend the same business request? | POST to create Enrollment is retried |
| Out-of-order delivery | Did messages in the same stream arrive in the wrong order? | sequence 12 arrives before 11 |

**Event ID** identifies a specific event. **Idempotency key** identifies a logical operation a caller wants performed once. The two values may be related, though not necessarily identical.

For example, a RegisterEnrollment command carries a client-generated idempotency key. After processing, the system emits EnrollmentConfirmed with its own event ID. Retrying the command must return the same logical result; redelivering the event must not apply side effects a second time.

## 3. Designing Message Envelopes with Identity and Sequence

An integration event should carry enough metadata for consumers to identify it, check versions, and verify ordering:

~~~json
{
  "eventId": "evt-101",
  "eventType": "EnrollmentConfirmed",
  "schemaVersion": 1,
  "aggregateId": "enr-42",
  "streamSequence": 12,
  "occurredAt": "2026-12-10T09:00:00Z",
  "payload": {
    "studentId": "stu-7",
    "courseId": "course-42"
  }
}
~~~

Key fields:

- eventId: stable ID of the message across all retries/redeliveries.
- aggregateId: ordering partition key, e.g., Enrollment ID.
- streamSequence: monotonically increasing sequence number within the stream the consumer needs to process.
- schemaVersion: contract version of the payload.
- occurredAt: timestamp when the business event occurred; do not rely on timestamps as the sole ordering mechanism.

**Do not assume aggregate version is a contiguous stream sequence.** An aggregate may increment its version for changes that do not emit an integration event. If consumers require contiguous sequences, the producer must assign a dedicated sequence for that event stream or explicitly publish skipped versions.

## 4. Inbox: Recording Processed Messages in the Same Transaction

A common way to deduplicate is storing the event ID alongside the consumer name:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    stream_sequence BIGINT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id),
    UNIQUE (consumer_name, aggregate_id, stream_sequence)
);
~~~

Two unique constraints protect two invariants:
- A consumer never processes the same event ID twice.
- A sequence within the same aggregate stream is never assigned to two different events.

The consumer must write to the inbox and update local state **in the same transaction**:

~~~java
public ProcessResult handle(EnrollmentConfirmed event) {
    return transactions.inTransaction(() -> {
        InboxClaim claim = inbox.claim(
            "billing-projection",
            event.eventId(),
            event.aggregateId(),
            event.streamSequence(),
            hash(event)
        );

        if (claim == InboxClaim.DUPLICATE) {
            return ProcessResult.DUPLICATE;
        }
        if (claim == InboxClaim.ID_REUSED_WITH_DIFFERENT_PAYLOAD) {
            throw new InvalidMessageException("EVENT_ID_PAYLOAD_MISMATCH");
        }

        billingProjection.recordEnrollment(event);
        return ProcessResult.APPLIED;
    });
}
~~~

This outlines an application consumer. The Inbox port and projection repository belong to the application; database adapters implement inserts/unique constraints. If the projection update fails, the transaction rolls back the inbox insert as well, allowing the broker to redeliver.

### Handling Races When Two Workers Receive the Same Event

Do not use a "SELECT first, then INSERT" pattern because two workers may both see the row as absent. Use a single atomic insert:

~~~sql
INSERT INTO processed_messages (
    consumer_name, event_id, aggregate_id,
    stream_sequence, payload_hash, processed_at
)
VALUES (
    :consumer, :event_id, :aggregate_id,
    :sequence, :payload_hash, now()
)
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

If no row is returned, the adapter must query the conflicting record to distinguish:
- Same event ID and same payload hash: valid duplicate.
- Same event ID but different payload: producer contract violation or corrupted/tampered data.
- Same aggregate/sequence but different event ID: sequence collision, requiring quarantine/alert.

In PostgreSQL, ON CONFLICT DO NOTHING does not put the transaction into an aborted state like a regular unique violation. When querying the existing record is needed, you can continue reading within the transaction.

## 5. ACK the Broker After the Local Transaction Commits

Correct order for a consumer updating a local database:

~~~text
receive message
  -> BEGIN local transaction
  -> claim event ID in inbox
  -> apply local business/projection change
  -> COMMIT
  -> ACK broker
~~~

If you ACK before commit and the process crashes, the broker believes the message was processed while the database rolled back: the message is lost from the consumer.

If commit succeeds but the process crashes before ACK, the broker redelivers the message. The inbox detects the duplicate and the consumer ACKs without repeating side effects.

This is **at-least-once delivery with idempotent processing**, not system-wide exactly-once delivery.

If the consumer needs to call an email/payment provider, a local inbox transaction cannot atomically cover the external service. Write an outbox command in the same transaction as the inbox and local state; a relay sends the command with a stable idempotency key. Never invoke external side effects between the inbox insert and local commit assuming a database transaction can roll back that external impact.

## 6. Idempotency Keys for Commands and External Side Effects

Event IDs prevent processing an event twice. Idempotency keys prevent executing a **logical operation** twice at an API/provider.

Example enrollment creation API:

~~~http
POST /courses/course-42/enrollments
Idempotency-Key: register-stu-7-course-42-term-2026
Content-Type: application/json

{ "studentId": "stu-7" }
~~~

The server stores the key, request fingerprint, and result:

~~~sql
CREATE TABLE idempotency_records (
    scope TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('IN_PROGRESS', 'COMPLETED', 'FAILED')),
    response_status INTEGER,
    response_body JSONB,
    operation_id UUID,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (scope, idempotency_key)
);
~~~

Rules:
- Same scope, key, and payload: return the previous operation's result.
- Same key but different payload: reject, do not execute a new operation.
- Two concurrent requests with the same key: only one is allowed to execute; the other waits or receives an IN_PROGRESS status.
- Retain keys longer than the published retry/replay window.
- Never generate a new key on each client retry.

For payment providers, use a stable key per logical authorize/capture attempt. If a timeout leaves the outcome unknown, query the operation or retry with the same key per the provider's contract; never send a new command with a different key.

## 7. Detecting Stale and Out-of-Order Messages Using Cursors

An inbox resolves duplicate event IDs, but it is not enough to enforce ordering. Consumers need to persist the last applied sequence per aggregate:

Producers should use the aggregate ID as the broker partition key when transport ordering within a partition is needed. This is a delivery optimization layer; consumer-side cursors remain the final safeguard because retries, replays, multiple partitions, or operational interventions can still change observed ordering.

~~~sql
CREATE TABLE consumer_cursors (
    consumer_name TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    last_sequence BIGINT NOT NULL,
    PRIMARY KEY (consumer_name, aggregate_id)
);
~~~

Suppose the cursor is at sequence 10:

| Incoming Message | Handling |
| --- | --- |
| sequence 10 | Stale/already applied; skip safely |
| sequence 11 | Next expected; process and advance cursor to 11 |
| sequence 12 | Process once cursor has reached 11 |
| sequence 13 when cursor is 11 | Gap detected: sequence 12 has not arrived yet |
| sequence 9 | Stale; do not reapply |

Inside the transaction, lock the cursor row:

~~~sql
SELECT last_sequence
FROM consumer_cursors
WHERE consumer_name = :consumer
  AND aggregate_id = :aggregate_id
FOR UPDATE;
~~~

A consumer handling delta events can combine inbox and cursor in the same transaction:

~~~java
public ProcessResult handleOrdered(Envelope event) {
    return transactions.inTransaction(() -> {
        InboxClaim claim = inbox.claim(event);
        if (claim == InboxClaim.DUPLICATE) {
            return ProcessResult.DUPLICATE;
        }
        if (claim == InboxClaim.PAYLOAD_MISMATCH) {
            throw new InvalidMessageException("EVENT_ID_PAYLOAD_MISMATCH");
        }

        long last = cursors.lockAndRead(CONSUMER, event.aggregateId());
        if (event.streamSequence() <= last) {
            return ProcessResult.STALE;
        }
        if (event.streamSequence() != last + 1) {
            // Exception rolls back the inbox claim too; message is not ACKed.
            throw new SequenceGapException(last + 1, event.streamSequence());
        }

        projection.apply(event);
        cursors.advance(CONSUMER, event.aggregateId(), last,
                        event.streamSequence());
        return ProcessResult.APPLIED;
    });
}
~~~

`inbox.claim` uses unique constraints for event ID and stream sequence. `lockAndRead` locks the cursor row; `advance` updates it in the same transaction. If there is a gap, the exception rolls back the inbox claim so the message is not marked processed. Cursors initialize to the stream's starting sequence (typically 0); if a new consumer joins mid-stream, it must bootstrap a snapshot and cursor watermark before receiving subsequent deltas.

Then:
- If sequence is less than or equal to last_sequence: mark duplicate/stale and do not reapply the projection.
- If sequence equals last_sequence + 1: apply the event, record inbox, and update the cursor in the same transaction.
- If sequence is greater than last_sequence + 1: **do not mark processed**; roll back/defer to wait for the gap to be filled.

Cursor rows must be provisioned or safely created when a consumer encounters an aggregate for the first time. All workers for the same consumer/aggregate must lock the same row. If the event stream is filtered, sequences must be contiguous within the stream the consumer actually receives; do not use an aggregate version that can skip numbers.

### Why Not Just Sort by occurredAt?

Timestamps can skew across machines, have coarse resolution, or reflect delayed publishing. Broker partition ordering also guarantees order only within a partition under specific producer conditions. A producer-assigned sequence per aggregate stream is a far clearer source of truth.

## 8. Handling Gaps: Retry, Durable Inbox, or Replay

When receiving sequence 13 while waiting for 12, there are three options:

1. **Retry/defer message:** roll back the transaction, do not ACK, or redeliver after a delay. Suitable when gaps are short and the broker supports retries without blocking an entire partition.
2. **Durable pending inbox:** store the received message in a pending table, ACK the broker after durable storage; a sequencer worker applies only the next contiguous sequence. When event 12 arrives, the worker processes 12 and then 13.
3. **Replay from source of truth:** request the producer/event store to re-emit the missing sequence; suitable when a persisted event log exists.

Example pending table:

~~~sql
CREATE TABLE pending_messages (
    consumer_name TEXT NOT NULL,
    aggregate_id UUID NOT NULL,
    stream_sequence BIGINT NOT NULL,
    event_id UUID NOT NULL,
    payload JSONB NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id),
    UNIQUE (consumer_name, aggregate_id, stream_sequence)
);
~~~

A durable inbox separates two moments: **durably received** and **business-applied**. Never mark a message processed merely upon receipt. The sequencer worker must transactionally update the projection, cursor, and pending-to-processed status together.

If a gap persists, alert and escalate to replay/manual investigation; never silently skip sequences.

## 9. Snapshot Events and Delta Events Need Different Ordering Strategies

Not every event requires waiting for a contiguous sequence.

- **Delta events** describe a change that must be applied in exact order, e.g., BalanceDebited(amount=20). Skipping sequence 11 can corrupt the balance; gap detection is required.
- **Snapshot events** contain the full relevant state, e.g., CourseAvailabilityChanged(remainingSeats=8). Consumers can accept a snapshot with a newer version and discard older ones, provided the contract guarantees snapshots are complete and supersede prior state.

Example conditional update for a snapshot:

~~~sql
UPDATE course_projection
SET remaining_seats = :remaining,
    last_sequence = :sequence
WHERE course_id = :course_id
  AND last_sequence < :sequence;
~~~

This update statement is only appropriate when the payload is a complete snapshot for that projection. Never use it to apply delta events or skip events carrying independent side effects.

## 10. Protecting Downstream Side Effects with Outbox and Idempotency

A billing consumer may receive EnrollmentConfirmed and emit a command to create an invoice. If the consumer commits its inbox first but calling the billing API subsequently fails, the outgoing work must be persisted:

~~~text
consumer transaction:
  insert inbox(eventId)
  update billing projection
  insert outbox(CreateInvoice, idempotencyKey=eventId)
  COMMIT

outbox relay:
  send CreateInvoice with same key on every retry
  mark delivered after provider ACK
~~~

Thus local state, inbox, and outgoing commands commit together. External providers must support idempotency or provide an operation lookup API; otherwise, an unknown outcome remains possible on timeout.

Idempotency is a chain of protection at each boundary, not a single global flag. Each consumer/operation needs an appropriate key scope and retention period.

## 11. Testing Duplicates, Ordering, and Concurrency

### Duplicate Delivery Applies Local Effect Only Once

Send the same event ID twice. Verify:
- Inbox has one record for the consumer/event ID.
- Projection changes only once.
- The second delivery returns DUPLICATE and is ACKed after the transaction.

### Two Workers Processing the Same Event Concurrently

Use two database connections/transactions receiving the same event ID simultaneously. Verify the unique constraint allows one transaction to claim; the other receives duplicate after the first commits. If the first transaction rolls back, the second can claim and process.

### Out-of-Order and Gaps

Seed the cursor at sequence 10:
1. Send event 12; consumer does not apply it and does not mark it processed.
2. Send event 11; consumer applies it, cursor becomes 11.
3. Replay event 12; consumer applies it, cursor becomes 12.
4. Resend event 11; consumer treats it as stale/duplicate and does not change the projection.

~~~java
@Test
void sequenceGapRollsBackInboxClaim() {
    fixture.seedCursor(CONSUMER, aggregateId, 10);

    assertThrows(SequenceGapException.class,
        () -> consumer.handleOrdered(event(aggregateId, 12)));

    assertFalse(fixture.inboxContains(CONSUMER, eventId(12)));
    assertEquals(10, fixture.lastSequence(CONSUMER, aggregateId));

    consumer.handleOrdered(event(aggregateId, 11));
    consumer.handleOrdered(event(aggregateId, 12));
    assertEquals(12, fixture.lastSequence(CONSUMER, aggregateId));
}
~~~

`fixture`, `consumer`, and `event(...)` are test helpers; integration tests must run against a real transaction/database to prove the inbox insert rolls back along with the cursor/projection.

### Crash After Commit Before ACK

Let the consumer commit inbox + projection, then simulate a crash before ACK. Broker redelivers; consumer dedupes, avoids repeating effects, and ACKs.

### Payload/Key Mismatch

Send the same event ID with a different payload hash; the consumer must quarantine/alert rather than treat it as a valid duplicate. Send the same idempotency key with a different request hash; the API must reject it.

### External Side Effects

Simulate a provider having processed the request while the response was lost. Consumer retries with the same idempotency key or queries the operation; verify the provider creates only one logical invoice/payment.

Use a real database (e.g., PostgreSQL/Testcontainers) for unique constraints, row locks, and concurrent transactions. Mocks alone do not prove these properties.

## 12. Anti-Patterns and Checklist

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Assuming the broker delivers only once | Duplicate side effects | Inbox + idempotent consumer |
| SELECT inbox then INSERT | Race condition between workers | Unique constraint + atomic insert |
| ACK before local commit | Messages lost on rollback | ACK after commit |
| Deduplicating event ID only without checking sequence | Projections can regress/apply out of order | Cursor/stream sequence |
| Using timestamp as ordering key | Clock skew and publish delays | Producer-assigned sequence |
| Marking processed when a gap exists | Missing events are permanently skipped | Rollback/defer or pending inbox |
| Using non-contiguous aggregate versions | False gap errors | Dedicated sequence for integration stream |
| Retrying external APIs with new keys | Duplicated side effects | Stable idempotency key |
| Consumer calling provider before local commit | DB rolls back while provider already executed | Local outbox then relay |
| Purging inbox too early | Old replays re-trigger side effects | Retention matching replay window |
| Treating snapshots as deltas (or vice versa) | Wrongly dropped events or corrupted state | Define payload semantics explicitly |

Review checklist:
- Is the Event ID stable across retries/redeliveries?
- Does a payload hash detect same ID with different content?
- Do inbox and local effects share the same transaction?
- Does the broker ACK only after commit?
- Does the event stream have contiguous sequences with a clear scope?
- Is the cursor locked when processing the same aggregate concurrently?
- Are gaps handled via defer/replay or a pending inbox?
- Do snapshots and deltas have separate semantics?
- Do external side effects use an outbox/idempotency key?
- Is retention long enough for replays and disaster recovery?
- Are there metrics for duplicates, stale events, gaps, retries, and pending backlogs?
- Do tests cover concurrency, crash-before-ACK, gaps, and payload mismatches?

## 13. Summary

**Inbox/event ID** prevents the same message from being applied repeatedly; **idempotency keys** protect a logical command or external side effect; **stream sequence/cursor** detects stale, out-of-order, or missing messages. Three mechanisms solve three distinct problems.

In Clean Architecture, the consumer adapter receives messages and validates envelopes; the application coordinates use cases/ports; persistence adapters write inbox, cursor, and local state inside transactions; and the outbox relay dispatches subsequent side effects. Never assume broker exactly-once, never substitute timestamps for sequences, and never mark a message processed while a gap remains unresolved.

A reliable consumer must survive duplicates, concurrency, crashes, and replays while preserving business invariants. **Idempotency does not come from an annotation; it comes from stable identity, transactions, constraints, and explicitly designed failure handling.**
