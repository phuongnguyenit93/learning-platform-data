# Transaction limits across multiple DataSources or external services

A MyBatis local transaction does not automatically cover every operation inside the same Java method. It manages only the resources actually participating in that transaction. When work spans two DataSources or calls an HTTP service, commit and rollback boundaries must be re-evaluated.

For example, creating an order in an order database, reserving stock in an inventory database, and sending a notification are three distinct effects. Rolling back the order database does not automatically undo committed inventory stock or retract a notification already sent by an external service.

This lesson explains those limits, distinguishes local transactions from distributed coordination, and builds a handling approach using business states, outbox, inbox, and compensating actions.

## 1. Boundaries lie in participating resources, not lines of code

In plain MyBatis, a session using JDBC transactions typically works with its configured connection. Multiple mappers obtained from that session can write to multiple tables within the same local transaction scope.

However, the following cases are not equivalent:

| Work | Can share one local transaction? |
| --- | --- |
| Writing multiple tables over one connection on a transactional DB | Yes, if coordinated properly |
| Writing multiple schemas accessible over one DB/connection in one transaction | Possible depending on DB capability and config |
| Two sessions opened independently from two DataSources | Not automatically |
| Two different DataSources pointing to the same DB | Not automatically; may still be two connections and two transactions |
| Writing DB then calling HTTP/gRPC | Network calls do not automatically become JDBC rollback resources |
| Writing DB and mutating application cache | Cache does not automatically join a local transaction just because called in the same method |

Renaming a method `executeAtomically` or placing calls adjacent to each other does not alter these boundaries.

```mermaid
flowchart LR
    S[Service] --> A[Order MyBatis factory]
    S --> B[Inventory MyBatis factory]
    S --> H[HTTP service]
    A --> TA[Local transaction A]
    B --> TB[Local transaction B]
    H --> TH[Effect managed by external service]
```

## 2. One local transaction manager does not control every DataSource

In a Spring application with multiple DataSources, there may be multiple factories, mapper scans, and corresponding transaction managers.

For example, a method using:

```java
@Transactional(transactionManager = "orderTransactionManager")
public void placeOrder(...) {
    // Calls order mapper and another component.
}
```

The annotation selects the transaction manager for that scope. If this is the local manager for the order DataSource, it does not automatically fold the inventory connection into the same atomic transaction.

The behavior of the inventory operation depends on actual configuration: it may belong to its own transaction, execute under auto-commit, or have an unexpected lifecycle if misconfigured. Do not assume the order transaction covers stock simply because both use MyBatis-Spring.

If another bean is called via proxy and opens the inventory local transaction, you can still have two independent commits. An inventory transaction that already committed is not undone by a subsequent rollback of the order transaction.

`REQUIRES_NEW` creates or requests an independent transaction scope under the corresponding management mechanism; it does not fuse two DBs into a distributed transaction.

## 3. Committing two sessions sequentially does not create atomicity

The following flow has a gap:

```text
open order session
open inventory session
  INSERT order
  UPDATE inventory
commit inventory  -> succeeds
commit order      -> fails or outcome ambiguous
```

Once inventory commits, rolling back the order session cannot undo the inventory change. Swapping the commit order merely changes which side can be persisted first.

Similarly, calling rollback on both sessions in a catch block does not grant the ability to rewind an already-committed transaction. It can only handle unfinished portions per each resource's contract.

If a connection fails at commit, you may not even know whether the DB committed or not. A sound strategy needs reconciliation and replay handling rather than assuming an exception means no data was saved.

## 4. Calling an external service mid-transaction has different gaps

Compare two orders:

| Order | Gap |
| --- | --- |
| Write DB, commit, then call service | DB persisted, yet the external call may fail |
| Call service first, then commit DB | Service created an effect, yet the DB may roll back |

If you call the service while holding the DB transaction open, that call still does not automatically roll back with the DB. You also hold connections, locks, and resources while waiting on the network.

An HTTP timeout also does not prove the external service did not process the request. The server may have completed it while the response was lost. Retrying without an idempotency key can create duplicate effects.

Therefore, the question is not just whether to place the HTTP call before or after commit. You must define contracts for retries, intermediate states, outcome reconciliation, and behavior when one side succeeds first.

## 5. When to consider XA/JTA

If requirements genuinely demand one transaction coordinating multiple compliant resources, you can evaluate a coordinator like JTA with properly integrated XA resources.

Requirements go beyond simply having two DataSources:

- Drivers and data sources must support the required participation mechanism.
- The coordinator must be properly configured.
- MyBatis and the framework must acquire connections through the appropriate integration path.
- Recovery, coordinator logs, and handling of in-doubt transactions are required.
- Impact on resource hold times, availability, and operations must be evaluated.

`ManagedTransactionFactory` in MyBatis does not create a JTA coordinator by itself. `SpringManagedTransactionFactory` likewise does not turn a local transaction manager into a distributed transaction manager.

Standard HTTP or gRPC calls are not automatically XA participants. Choosing XA for two DBs does not mean an email, a notification, or arbitrary external APIs commit/roll back in the same protocol.

Verify across the real combination of resources, rather than concluding from a test where both DataSources accidentally hit one simple local resource.

## 6. Alternative: local transactions and explicit business states

Many cross-service workflows can be modeled as local steps, accepting intermediate states and having mechanisms to continue or compensate.

For example, an order needing inventory confirmation:

```text
PENDING_STOCK
  -> CONFIRMED when inventory reserves stock successfully
  -> REJECTED when inventory determines stock cannot be reserved
```

Order creation must not report stock reservation complete merely because the first local transaction committed. The API can return a processing state and allow status lookup per product contract.

This is designed eventual consistency, not ignoring discrepancies. You need durable records of pending work, retries, duplicate protection, and detection of stalled states.

## 7. Transactional outbox: persisting outbound work alongside business data

A common failure mode:

```text
commit order
process stops before sending event
```

If the message to send lived only in memory, there is no reliable basis to resume.

Outbox solves a specific boundary: inside the same local transaction of the order DB, persist both the order and the event to publish.

```text
local transaction of order DB
  INSERT purchase_order(status = PENDING_STOCK)
  INSERT outbox_event(type = StockReservationRequested)
commit
```

If the transaction rolls back, neither the order nor that attempt's outbox record is kept. If commit succeeds, a durable record exists for a worker to process onward.

Illustrative PostgreSQL schema:

```sql
CREATE TABLE outbox_event (
    event_id     VARCHAR(36) PRIMARY KEY,
    aggregate_id BIGINT NOT NULL,
    event_type   VARCHAR(100) NOT NULL,
    payload      TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ NULL
);
```

This is only a minimal structure. Real systems may need leases, attempt counts, next-retry timestamps, payload versions, and error tracking.

MyBatis executes both INSERTs through the same session or appropriate Spring transaction. Do not place the outbox on another DataSource and assume it is atomic with the order without an appropriate coordination mechanism.

## 8. Outbox does not make event publishing exactly-once

A worker can:

1. Claim a batch of outbox records in a short transaction.
2. Publish the events over the appropriate channel.
3. Mark them published in a subsequent durable step.

There is a gap after successful publishing and before marking published. If the worker stops there, the same event may be sent again.

Therefore:

- Keep the persisted `event_id` unchanged on retries.
- Design receivers to handle duplicates safely.
- Implement claiming and lease expiration so a crashed worker does not leave events stuck forever.
- Do not treat marking published before sending as a solution, as that can lose events when sending fails.

Claiming or locking mechanics must suit the DB and worker count. Do not hold a lock-retaining transaction open waiting on an unbounded network call unless the architecture explicitly requires it.

## 9. Inbox and idempotency on the receiving side

The inventory side also needs a local boundary. A stock-reservation event can be processed transactionally:

```text
local transaction of stock DB
  record unprocessed event_id in inbox
  execute stock reservation or record rejection result
  save outcome event in inventory's outbox
commit
```

The unique key for the inbox can combine consumer name and event ID, depending on responsibility boundaries.

With PostgreSQL, a duplicate-detection operation can use an appropriate construct such as:

```sql
INSERT INTO inbox_event (consumer_name, event_id)
VALUES (#{consumerName}, #{eventId})
ON CONFLICT (consumer_name, event_id) DO NOTHING
```

The affected row count indicates whether a new record was created per that statement's contract. If already processed, do not perform the stock deduction again.

Do not catch an arbitrary unique error and assume you can keep running in the same transaction on every DBMS. Some DBs render a transaction unusable after a statement error until rollback; use a compatible duplicate-handling strategy.

### Inbox must be atomic with the protected change

If you mark the inbox processed and commit before updating inventory, the worker may stop and retries will skip the event even though stock never changed. If you deduct stock and mark the inbox in a separate transaction, the same event can deduct stock multiple times.

Both parts must reside in the same local transaction of the inventory DB to establish duplicate protection for that effect.

## 10. Distinguish business rejections from technical failures

Insufficient stock is a business outcome that can complete event processing with `StockReservationRejected`. There is no reason to infinitely retry the same request as though every stock shortage were a transient connection error.

One handling approach:

| Outcome at inventory | Local transaction completion |
| --- | --- |
| Stock reserved | Inbox + stock change + StockReserved outbox commit together |
| Insufficient stock per contract | Inbox + rejection outcome + StockReservationRejected outbox commit together |
| Technical error preventing reliable outcome | Roll back incomplete processing so appropriate retry can occur |

The order side receives the outcome event and transitions state in a separate local transaction. It must also handle duplicates, check current state, and prevent late events from illegally regressing state.

If events can arrive out of order, use versions, sequences, or proper state-transition rules. A single boolean "event received" cannot describe all concurrent flows.

## 11. Event ID and business request ID protect against different duplicates

A re-delivered event typically keeps the same event ID. An inbox prevents the same event from reapplying effects.

However, a client can resend the same business request and the system might generate a new event ID. If deduplicating solely by event ID, inventory could still reserve stock twice for the same logical operation.

Hence, depending on the contract, maintain stable business keys such as:

```text
request_key
order_id
reservation_operation_id
```

Use unique constraints or atomic state checks on the right key. When the same key arrives with a different payload, determine whether it is valid, a conflict, or a new operation; do not blindly return success.

Idempotency is a property of effects and business contracts, not merely placing a UUID at the start of every request.

## 12. Sagas and compensating actions are not cross-service JDBC rollbacks

Suppose inventory reserved stock and then another business step fails. Because the inventory transaction already committed, a local rollback in orders cannot undo it.

A compensating workflow can ask inventory to release the reservation in a new transaction. That requires:

- Identifying the reservation to compensate.
- An idempotent release operation.
- States indicating compensation pending or compensation failed.
- Retries and reconciliation capability.
- Rules for late-arriving or duplicate events.

Do not mark an order fully canceled if the required release has not yet been confirmed. States like `CANCELLATION_PENDING` may be needed until compensation completes per contract.

Compensation is a new business action; it can fail and cannot always restore everything as if it never happened. For example, a notification already read by the recipient cannot be rolled back in the JDBC sense.

## 13. MyBatis's specific responsibilities in these models

MyBatis remains vital at each local boundary:

| Boundary | Work MyBatis can perform |
| --- | --- |
| Order DB | Write order and outbox in the same transaction |
| Stock DB | Write inbox, update stock, and write outcome outbox in the same transaction |
| Outcome consumer | Check state, write inbox, and transition order state |
| Event publisher worker | Claim work and record publication status per designed contract |

Configure the right factory, DataSource, and transaction manager for each scope. MyBatis and application caches must likewise respect the corresponding data boundaries; clearing one session's local cache does not give every service fresh state.

Do not hold a raw session across event waits or multiple requests. Long-lived workflow state resides in durable data, not in an open connection.

## 14. Testing at actual gaps

| Failure injection point | Expectation to verify |
| --- | --- |
| Before order + outbox commit | No new partial data persisted alone |
| After commit but before publishing | Outbox retains work to continue |
| Published successfully, not yet marked published | Resending same event ID creates no duplicate business effect |
| Stock committed, response or ack lost | Retry does not reserve stock a second time |
| Insufficient stock | Clear rejection outcome; order not treated as confirmed |
| Late or out-of-order events | State transition rules remain intact |
| Compensating step temporarily unavailable | Compensation-pending state preserved with proper retries and observability |
| XA if chosen | Recovery and mid-coordination failures tested on real resources |

Do not simulate only an exception before any commit. Failures after commit or after an external service already produced effects are where local rollback limits appear.

Use fault injection in test environments to stop workers at specific milestones, replay the same events, and reconcile actual inventory mutation counts.

## 15. Observing state and reconciliation capability

A multi-resource workflow needs data to answer:

- Which business request is currently in progress?
- Which local transactions have completed?
- Which events were created, published, or remain pending?
- Which consumer has processed that event?
- Is a compensating step pending or failing?

Use correlation IDs, request keys, event IDs, and per-aggregate states to link logs with durable data. Do not rely on an HTTP 200 response to assume all downstream steps finished.

Establish a reconciliation mechanism for work not progressing per contract, rather than leaving pending states unnoticed indefinitely. Timeouts and retry policies depend on the application's operational requirements.

## 16. Choosing a model based on consistency requirements

| Need | Evaluation direction |
| --- | --- |
| Multiple tables on one local resource | Appropriate JDBC or local Spring transaction |
| Multiple XA-compliant resources needing atomic coordination | Evaluate coordinator, drivers, recovery, and operational cost |
| DB + messaging or external API, stepwise processing acceptable | Outbox, idempotency, explicit states, and retries |
| Long-running business flow across services | State-driven coordination; possibly saga and compensation |
| Irreversible external side effects | Design execution timing and appropriate recovery contract |

No MyBatis annotation eliminates the trade-offs among atomicity, distributed resources, availability, and operability. Choose the contract first, then configure local transactions and coordination mechanisms to implement that contract.

## 17. Key takeaways

Local transactions roll back only uncommitted changes that truly participate in their scope. Two DataSources, two local transaction managers, or an HTTP call do not automatically become a shared transaction.

When not using an appropriate distributed transaction mechanism, model local steps explicitly, persist work needed to continue in durable data, and design for duplicate handling. Outbox/inbox protect specific boundaries; sagas and compensating actions resolve committed steps through new business actions rather than assuming rollback can cross every service.