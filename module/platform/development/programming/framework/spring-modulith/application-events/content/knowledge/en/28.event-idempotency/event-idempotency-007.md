# Consumer-scoped idempotency

Consumer-scoped idempotency is the ability of a consumer to receive and process the same event multiple times while producing only one effective business outcome. This is an essential requirement in event-driven systems because delivery is typically *at-least-once*: brokers, listeners, or recovery mechanisms may redeliver messages on timeouts, lost acknowledgements, or mid-flight process stops.

In Spring Modulith, application events enable modules to communicate through stable contracts. `@ApplicationModuleListener` processes events asynchronously after commit; the Event Publication Registry tracks publication delivery status to listeners. While the registry helps detect and recover incomplete publications, consumers must still tolerate being invoked multiple times. Idempotency protects business effects when a publication is executed repeatedly.

## 1. Why must consumers be idempotent?

Suppose the Order module emits `OrderConfirmed` and the Inventory listener reserves stock. The listener updates the database successfully, yet the process stops before the system records the publication as completed. When the publication is redelivered, the listener can execute again. If each execution deducts stock, the same order will reserve inventory twice.

Common situations producing duplicate deliveries:

- The listener commits to the database, then the process stops before confirming completion.
- The consumer finishes processing, but acknowledgement or offset commit times out.
- The broker does not receive the acknowledgement and redelivers the message.
- The Event Publication Registry recovers an incomplete publication after application restart.
- Operators replay messages to resolve incidents or rebuild data.
- Multi-layer retries deliver the same event to the handler multiple times.

With at-least-once processing, duplicates are a normal occurrence. Never rely on an assumption that "every event arrives only once." Consumers must ensure the second execution does not repeat the side effects committed during the first.

## 2. What does idempotency mean?

An operation `f` is idempotent if applying the same input multiple times to the same state yields the same result as applying it once:

\[
f(f(s, e), e) = f(s, e)
\]

Where `s` is the current state and `e` is the event. For instance, setting a projection's status to `CONFIRMED` from a snapshot can be idempotent. Conversely, "add 100 to total amount" is not idempotent if executed twice.

| Handling approach | On receiving the same event again | Idempotent? |
| --- | --- | --- |
| `status = 'CONFIRMED'` from snapshot | Reassigns the same status | Usually yes, if no other side effects occur |
| `available = available - quantity` | Deducts inventory again | No |
| `INSERT` reservation without deduplication key | Creates an extra reservation | No |
| Upsert by `event_id` or unique business key | Existing record is recognized | Yes, if related changes share the transaction |
| Write inbox then update business state in same transaction | Repeated event does not re-run effect | Yes within that transaction scope |

Idempotency differs from pure deduplication. Deduplication detects duplicate messages; idempotency guarantees the business outcome does not change unintendedly when a message is reprocessed. A handler can combine both: an inbox to recognize already-processed events and idempotent business operations as an extra safeguard.

## 3. Event identifier and consumer scope

Consumers need a stable identifier to recognize the same event across redeliveries. The publisher generates `event_id` once when the business event is formed. Retries, redeliveries, and replays of the same event must preserve that ID.

Example:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long orderVersion,
        BigDecimal totalAmount,
        Instant occurredAt
) {}
```

Do not use Kafka offsets as global event IDs. An offset only has meaning within one partition of a topic; republishing or routing to another topic changes the offset. Keep `event_id` inside the payload or message header and propagate it across every hop.

The idempotency key is typically the pair `(consumer_name, event_id)`, because two different consumers may need to process the same event for two independent purposes. For example, Inventory reserves stock and Billing generates an invoice; Inventory having processed the event must not cause Billing to skip it.

If the system is multi-tenant or a single consumer hosts multiple independent projections, include tenant/projection in the key scope when required. The identifier must accurately reflect the unit of work being deduplicated.

## 4. Inbox pattern: recording processed events

An inbox is a table recording events a consumer has successfully applied. A unique key prevents the same consumer from applying the same event multiple times.

Example SQL schema:

```sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(150) NOT NULL,
    event_id       UUID NOT NULL,
    event_type     VARCHAR(200) NOT NULL,
    aggregate_id   VARCHAR(200),
    payload_hash   VARCHAR(128),
    processed_at   TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

`consumer_name` identifies the handler or projection owning the execution. `event_id` is the stable ID created by the publisher. `payload_hash` is optional yet useful for detecting cases where the same ID arrives with a different payload. Do not store full payloads if the consumer does not need them or if payloads contain sensitive data.

When processing an event, the consumer performs three steps within the same database transaction:

1. Attempt to insert the `(consumer_name, event_id)` key into the inbox.
2. If the insert succeeds, apply the business changes.
3. Commit the inbox record and business changes together.

If the key already exists, the event was processed successfully earlier; the handler can exit without repeating effects. If the business step fails, the transaction rolls back the inbox record as well, allowing a redelivery to retry.

## 5. Atomic inbox implementation

Do not simply call `existsByEventId()` before inserting. Two consumers running concurrently could both see the event absent and both apply the business effect. A database unique constraint must serve as the final decision mechanism.

With PostgreSQL, you can use `INSERT ... ON CONFLICT DO NOTHING`:

```sql
INSERT INTO consumer_inbox (
    consumer_name,
    event_id,
    event_type,
    aggregate_id,
    processed_at
)
VALUES (
    :consumer_name,
    :event_id,
    :event_type,
    :aggregate_id,
    CURRENT_TIMESTAMP
)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

The repository should return the number of inserted rows. If `1`, the consumer just claimed the event; if `0`, the event has already been recorded. Exact syntax depends on the database; use conditional inserts or equivalent unique constraints on other engines.

Example handler service:

```java
@Service
public class InventoryEventHandler {

    private static final String CONSUMER = "inventory.order-confirmed";

    private final InboxRepository inbox;
    private final InventoryService inventory;

    public InventoryEventHandler(
            InboxRepository inbox,
            InventoryService inventory) {
        this.inbox = inbox;
        this.inventory = inventory;
    }

    @Transactional
    public void handle(OrderConfirmed event) {
        boolean firstDelivery = inbox.insertIfAbsent(
                CONSUMER,
                event.eventId(),
                "OrderConfirmed",
                event.orderId().toString()
        );

        if (!firstDelivery) {
            return;
        }

        inventory.reserveFor(event.orderId(), event.totalAmount());
    }
}
```

`insertIfAbsent` must execute an atomic insert inside the same transaction as `reserveFor`. If `reserveFor` throws an exception, the inbox record rolls back too. When the transaction commits, both the processed marker and the reservation persist together.

A Spring Modulith listener can call this service:

```java
@Component
public class InventoryProjectionListener {

    private final InventoryEventHandler handler;

    public InventoryProjectionListener(InventoryEventHandler handler) {
        this.handler = handler;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        handler.handle(event);
    }
}
```

`@ApplicationModuleListener` delivers the event asynchronously after commit via Spring Modulith's mechanism. `InventoryEventHandler`'s transaction protects both the inbox and Inventory updates. If the publication is redelivered, the inbox key causes the handler to skip already-committed effects.

## 6. Why inbox and business logic must share a transaction

Two incorrect write orderings commonly cause data loss or duplication.

**Writing inbox first, business logic second, using two independent transactions:**

1. Inbox commits `event_id`.
2. Inventory update fails.
3. Event is redelivered.
4. Inbox reports the event already exists; handler skips it.
5. Inventory was never updated, yet the event will never be processed.

**Writing business logic first, inbox second, using two independent transactions:**

1. Inventory is updated and committed.
2. Process stops before writing to the inbox.
3. Event is redelivered.
4. Inventory is updated a second time.

The solution is writing the inbox and business changes inside the same database transaction. When it commits, both exist; when it rolls back, neither exists.

This requires both operations to participate in the same transaction manager and transactional resource. If the inbox resides in another database or the handler uses `REQUIRES_NEW` for the inbox, shared atomicity is lost.

## 7. Handling concurrent duplicates

An event can be delivered concurrently to two threads due to retries, redeliveries, or multiple workers. The unique constraint on `(consumer_name, event_id)` ensures only one transaction inserts successfully. The competing transaction waits for conflict resolution per database semantics and then sees the event is already recorded.

Do not handle unique constraint errors by continuing business execution. If the insert fails because the key already exists, the handler should exit as a duplicate. If the database error is of another kind, let the transaction fail so it can retry or surface the error.

For databases lacking `ON CONFLICT` syntax, insert and catch unique constraint violations at an appropriate boundary, or use an atomic merge/upsert statement. Test concurrency against a real database because locking and isolation behavior can vary across database engines.

If two different events update the same aggregate, the inbox does not guarantee ordering by itself. Add an aggregate version or sequence to prevent older events from overwriting newer state.

## 8. Idempotency via state and version

Not every handler needs a dedicated inbox. For events carrying complete snapshots, projections can use aggregate version to apply only newer snapshots:

```sql
UPDATE order_summary
SET status = :status,
    total_amount = :total_amount,
    source_version = :event_version,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id
  AND source_version < :event_version;
```

If the update affects zero rows, it may be a stale event or a duplicate. Distinguish the two cases if diagnostics matter. When events carry deltas such as "increment quantity by 1," a version check alone cannot skip stale events without risking missed updates; detect sequence gaps or use an event-ID inbox.

| Event pattern | Suitable idempotency approach |
| --- | --- |
| Latest state snapshot | Conditional upsert by aggregate version. |
| Delta/cumulative effect | Inbox by event ID, applying the delta in the same transaction. |
| Resource creation command with business key | Unique constraint on business key and handling already-exists outcomes. |
| Event with multiple side effects | Same-transaction inbox for internal effects; outbox or idempotency key for external effects. |

## 9. Idempotency for side effects outside the database

An inbox only protects changes inside the consumer's database transaction. It cannot roll back a completed HTTP call, a sent email, or a message published to another broker.

For example, a handler updates inventory and then calls a payment gateway. If the gateway processes payment but the response times out, the consumer does not know whether the transaction succeeded. Retrying could create a second charge.

Ways to handle this:

- Pass a stable idempotency key to downstream APIs if supported.
- Write the outgoing request to an outbox in the same transaction as internal changes.
- Use a separate worker reading the outbox, executing side effects, and retrying with the same operation ID.
- Persist outcome status and reconcile with the external system when responses are ambiguous.

For example, the key for a payment capture operation might be `billing.capture:<eventId>`. Retries of the same event must send the same key. If a single event triggers multiple distinct operations, include the operation name so keys do not collide.

If the target system supports neither idempotency nor a status-query API, it is impossible to guarantee a side effect occurred only once across all timeout scenarios. Design reconciliation or unknown-state handling workflows.

## 10. Idempotency with Kafka consumers

Kafka consumers typically achieve at-least-once delivery by processing records, committing to the database, and then committing offsets. If the process stops after database commit but before offset commit, Kafka re-reads records from the previous offset.

An inbox handles this cleanly:

1. Consumer receives a record containing `event_id`.
2. Database transaction inserts the inbox row and updates business data.
3. Transaction commits.
4. Consumer commits the offset.
5. If the process stops between steps 3 and 4, the record is redelivered, yet the inbox recognizes the duplicate.

Do not commit offsets before the database transaction if business effects must not be lost. Also never treat offsets as event IDs: the same event can be republished at a different offset, whereas `event_id` remains the end-to-end idempotency key.

With Spring Kafka, acknowledgement modes and error handlers determine when offsets commit. Explicitly configure `enable.auto.commit`, `AckMode`, and retry/DLT behavior for your Spring Kafka version. An inbox remains necessary even when using producer idempotence or Kafka transactions if side effects occur in a database outside the Kafka transaction.

## 11. Role of the Event Publication Registry in Spring Modulith

The Event Publication Registry tracks publications to transactional listeners. When a listener completes, the registry marks the publication completed; if the listener fails or the process stops before completion, the publication can be detected and recovered according to persistence configuration and your Spring Modulith version's mechanisms.

The registry and inbox answer two different questions:

| Mechanism | Question |
| --- | --- |
| Event Publication Registry | Has the publication been delivered and has the listener finished? Which publications remain incomplete? |
| Consumer inbox | Has this consumer already applied the business effect of this event ID? |

The registry does not replace an inbox. The registry manages publication delivery state; the inbox protects the consumer's business effects. A listener may have updated the database yet not been marked completed by the registry due to a failure at the processing boundary. When the publication is redelivered, the inbox prevents duplicate updates.

Never update the registry's internal tables directly to force completion or clear error states. Use the public APIs and operational mechanisms of your Spring Modulith version. If a listener catches an exception and returns normally, the framework may consider the listener completed; swallow errors only when business logic has legitimately handled the error into a valid outcome.

## 12. Retention, replay, and rebuild

Inbox records must be retained long enough to cover the window during which messages can be redelivered or replayed. If inbox records are deleted too early, an old re-driven event can apply effects a second time.

When choosing retention, consider:

- Kafka topic or broker retention.
- Retry and DLQ retention windows.
- Operational replay windows.
- Backup/restore recovery policies.
- Business audit and archival requirements.

If you need to replay all events to rebuild a projection, create a new consumer/projection identity so it has its own inbox namespace. Never delete an active inbox just to force a consumer to reprocess, as that can duplicate business side effects. Rebuilds should use a dedicated read model, watermarks/versions, and reconciliation checks.

For data requiring indefinite retention where the inbox table grows too large, store tombstones or processed keys in a suitable store, partition by time, or maintain aggregate checkpoints/versions. Data pruning must preserve deduplication guarantees across the entire replay window.

## 13. Payload conflicts and incorrect idempotency keys

A dangerous bug occurs when a publisher emits two different payloads using the same `event_id`. If the consumer merely sees the key exists and skips it, a contract violation may be masked.

You can store `event_type`, `aggregate_id`, and payload hash in the inbox. On seeing the same ID again:

- If event type and hash match, it is a normal duplicate.
- If ID matches yet hash differs, record a conflict and route it for investigation.
- Never overwrite the inbox or execute the new payload under the same ID.

Compute hashes only over canonical payload representations that remain stable across serializations. If JSON field order or timestamp formatting changes, raw byte hashes can differ for logically equivalent data. Compare key contract/identifying fields rather than relying on arbitrary serialization output.

## 14. Testing consumer-scoped idempotency

Tests should cover sequential duplicates, concurrent duplicates, and failures between commits:

1. Send the same event twice; business changes happen only once.
2. Send the same event concurrently from two workers; the unique constraint allows only one transaction to apply.
3. Fail the handler after inserting the inbox row but before commit; both inbox and business state roll back.
4. Commit the database and simulate a process stop before acknowledgement/offset commit; redelivery does not repeat side effects.
5. Two different consumers receive the same event; each processes it once independently.
6. An older event arrives after a newer event; version or sequence prevents projection regression.
7. Same event ID with a different payload; the system detects a conflict.
8. Retries and replays after a long delay; inbox retention still protects against duplicate impact.
9. External side effects are retried with the same idempotency key or reconciled.
10. Event Publication Registry resubmits an incomplete publication; the handler does not duplicate committed effects.

Concurrency and transaction tests should use a real database or Testcontainers. Mocking repositories cannot prove unique constraints, isolation, and rollbacks work correctly. For Kafka, verify group offsets after processing, after errors, and after rebalances.

## 15. Observability and operations

Useful metrics include:

- duplicate events detected by the inbox per consumer;
- conflict count when the same event ID carries a different payload;
- first-attempt and post-retry processing success rates;
- incomplete publication count and age of the oldest publication;
- message counts in retry/DLT and replay wait times;
- end-to-end latency from event emission to consumer commit;
- unexpected unique constraint errors and transaction failures.

Logs should include `consumer_name`, `event_id`, event type, aggregate ID, attempt, correlation/trace ID, and outcome (`FIRST_DELIVERY`, `DUPLICATE`, or `CONFLICT`). Do not use event ID as a high-cardinality metric label; keep it in logs and traces for correlation. Do not log full sensitive payloads.

When investigating a repeated event, cross-check the inbox, business state, publication registry, and broker acknowledgements/offsets. This clarifies whether the consumer already committed the effect and which hop triggered the redelivery.

## 16. Implementation checklist

- [ ] Events have a stable ID preserved across retries, redeliveries, and replays.
- [ ] Idempotency keys have an explicit consumer scope.
- [ ] Inbox enforces a unique constraint on consumer and event ID.
- [ ] Inbox writes and business changes run in the same database transaction.
- [ ] `exists` followed by `insert` is not used as the sole deduplication guard.
- [ ] Concurrent duplicates are handled safely.
- [ ] Version/sequence checks handle stale or out-of-order events where needed.
- [ ] External side effects use idempotency keys or a dedicated outbox.
- [ ] Event Publication Registry is kept distinct from the consumer inbox.
- [ ] Inbox retention covers retry, DLQ, and replay windows.
- [ ] Tests cover rollbacks, crash windows, concurrent duplicates, and payload conflicts.
- [ ] Metrics, logs, and duplicate investigation procedures are in place.

Consumer-scoped idempotency is a necessary safeguard whenever events can be delivered multiple times. In Spring Modulith, the Event Publication Registry assists with tracking and recovering publications, while a consumer inbox with a unique constraint protects business effects inside the transaction. When event IDs are stable, inbox writes commit atomically with business state, and external side effects have dedicated mechanisms, systems can retry and replay without unintended duplicate effects.
