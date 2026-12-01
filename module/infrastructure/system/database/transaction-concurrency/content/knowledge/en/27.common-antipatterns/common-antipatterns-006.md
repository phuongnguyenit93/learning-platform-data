# Keeping a Transaction Open During Network Calls or User Interaction

A database transaction is designed to group related data changes into an atomic unit: either everything commits or everything rolls back. A common design mistake is opening a transaction, updating data, and then keeping the transaction open while the application makes an HTTP call, waits on a message broker, calls a payment service, or waits for user confirmation. These activities have unpredictable completion times and are outside the control of an ordinary database transaction.

Holding a transaction open during external waits ties up connections and transaction resources longer than necessary. If the transaction acquired locks, other transactions may be blocked. If a network request times out, a database rollback cannot automatically undo side effects already performed by an external service. If the application waits for user input, a transaction can stay open for tens of seconds or several minutes even though the database is doing no useful work.

The design principle is to **keep transactions short and wrap only the database operations that must commit together**. Finish the transaction before waiting on networks or user interaction; if a workflow requires multiple steps, persist intermediate state and continue via a new transaction, an outbox, or a Saga.

## 1. Why should transactions be short?

When a transaction starts, the transaction manager may acquire a connection immediately or when the first SQL statement executes, depending on the framework and configuration. Once database resources are engaged, the transaction may hold:

- A connection from the connection pool.
- Row locks, page locks, table locks, index locks, or range locks depending on statements and isolation level.
- Snapshots or row-versioning metadata needed to uphold read semantics.
- Transaction log, undo records, or version records required for rollback and recovery.
- Transaction state in the transaction manager, driver, and database session.

A transaction that runs SQL for only 20 ms but waits on HTTP for 5 seconds can still hold a connection and acquired locks for nearly 5 seconds. Waiting does not cause the transaction to release resources on its own.

For example:

```text
BEGIN
  UPDATE account ...             20 ms, acquires lock
  call Payment API               5 seconds, still holding transaction
  UPDATE payment_record ...      15 ms
COMMIT

Total transaction duration: ~5 seconds
Actual SQL execution time: ~35 ms
```

That 5-second wait can force other transactions needing the same row to wait. A connection is also kept out of the pool for the entire period, reducing connections available to serve other requests.

## 2. What risks does making network calls inside a transaction create?

A network call can encounter many states the application cannot accurately predict:

- The target service responds quickly, slowly, or not at all.
- DNS, TCP, TLS, or authentication fails.
- The target service succeeds, but the response is lost in transit.
- The target service returns a transient error, business error, or rate limit.
- The client times out and stops waiting while the target server keeps processing.
- A retry sends a second request while the outcome of the first remains unknown.

A database transaction does not control the lifecycle of an ordinary HTTP call. If the HTTP call already charged the customer and then the application times out, `ROLLBACK` only undoes changes belonging to the current database transaction. It cannot automatically issue a refund at the payment gateway.

### Timeline: database rolls back while external side effects remain

```text
Application / Database              Payment Service
----------------------------------------------------------------
BEGIN
UPDATE orders -> PAYMENT_PENDING
                                    receives charge request
                                    charge succeeds
                                    returns result
Application hits error before COMMIT
ROLLBACK

Database: order change rolled back
Payment: charge still exists
```

The system can end up in an inconsistent state: the customer was charged while the order remains in its old state. This is not an error a database transaction can resolve on its own.

### Timeline: timeout with unknown remote outcome

```text
Application                      External Service
--------------------------------------------------------------
Send POST /payments
                                 receives request
                                 processes and commits payment
                                 sends response
Client times out before receiving response
```

The application cannot conclude the payment failed simply because the client timed out. If it retries with a brand-new request, the customer could be charged twice. A stable idempotency key and a transaction-status lookup mechanism are needed.

## 3. Holding locks while waiting increases lock contention

Suppose transaction T1 updates an order status and then calls a shipping service while keeping the transaction open. T2 needs to update the same order or read it with a lock mode that cannot be granted immediately.

```text
T1                                      T2
----------------------------------------------------------------
BEGIN
UPDATE orders, holds lock
Call Shipping API
  (waits 4 seconds)                     BEGIN
                                        UPDATE orders
                                        Waits on T1's lock
Shipping API returns result
UPDATE orders
COMMIT
                                        Lock granted, continues
```

While T1 waits on the network, T2 cannot progress. If many requests do this simultaneously, lock-wait queues grow, p95/p99 latency spikes, and the connection pool can be exhausted.

The situation worsens if transactions acquire multiple locks in different orders. One transaction waits on an external service while holding lock A; another holds lock B and needs A; the first then needs B after the remote call finishes. Those dependencies can cause deadlocks.

Not every long-running transaction causes lock waits. A read-only transaction or one that has not acquired conflicting locks may not block writers that way. Even so, long transactions still incur connection, snapshot, version-retention, and operational costs; evaluate them based on operation type and isolation level.

## 4. Connection pool exhaustion even when the database is idle

A connection pool has a finite number of connections. If every request holds a connection while waiting on HTTP, concurrent requests can rapidly exhaust the pool.

Example with a 20-connection pool:

| Scenario | Connections held | Connections free |
|---|---:|---:|
| 5 requests running short SQL | 5 | 15 |
| 20 requests all waiting on external APIs inside transactions | 20 | 0 |
| 21st request needing a quick query | Must wait on pool | 0 |

The database may still have plenty of CPU and I/O headroom, yet the application cannot obtain a connection to send new queries. Increasing pool size only delays the symptom without fixing the root cause; if the database has session limits or high load, enlarging the pool can make things worse.

Monitor:

- Pool `active`, `idle`, `pending`, and `max` metrics.
- Connection acquisition time and connection hold duration.
- Transaction duration from start to commit/rollback.
- HTTP or message-broker call durations occurring inside transactions.
- Stack traces of long-held connections if the pool supports leak detection.

## 5. Waiting on user input inside a transaction is even more dangerous

Human response times have no predictable upper bound. A form may stay open for minutes; a user might re-read details, switch tabs, ask someone else, or abandon the flow.

Do not implement the following flow:

```text
BEGIN
  SELECT account FOR UPDATE
  display data to user
  wait for user confirmation
  UPDATE account
COMMIT
```

The transaction and locks could remain open for as long as the user takes to think. Other requests are blocked, the connection pool is tied up, and the database retains snapshots/transactions far longer than needed.

Instead, split it into two requests or two phases:

1. Read the data and return it to the UI, closing the transaction before or as the response completes.
2. When the user confirms, open a new transaction, verify the data is still valid, and perform the update.

Because data can change between the two phases, check a version or business conditions when saving. Optimistic locking is a standard choice for long-lived editing forms.

## 6. Bad Spring example: calling a REST API inside @Transactional

The following code holds a database transaction open for the entire duration of calling the Payment API:

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final PaymentClient paymentClient;
    private final PaymentRecordRepository paymentRecords;

    @Transactional
    public void checkout(long orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.markPaymentPending();

        // Network call runs inside an open transaction.
        PaymentResult result = paymentClient.charge(
            order.getCustomerId(),
            order.getTotalAmount()
        );

        paymentRecords.save(PaymentRecord.from(order, result));
        order.markPaid(result.paymentId());
    }
}
```

Problems with this code:

- Connections and acquired locks may be held while `paymentClient.charge` waits on the network.
- If the Payment API succeeds but `paymentRecords.save` or the database commit fails, the payment is not automatically reversed.
- If the client times out after the Payment API already processed the charge, a retry can charge again.
- If the API is slow, other checkout requests may wait long on connections or locks.
- A database transaction timeout does not cancel or compensate side effects at the Payment API.

`@Transactional` only manages resources supported by the current transaction manager. It does not turn a REST call into a participant in the same database transaction.

## 7. Separating orchestration from local transactions

A cleaner structure is keeping the orchestration layer non-transactional across the whole flow. Each specialized service executes a short transaction; network calls happen between those transactions.

```java
@Service
public class CheckoutApplicationService {
    private final OrderTransactionService orderTransactions;
    private final PaymentClient paymentClient;

    public void checkout(long orderId) {
        // Method returns after the transaction creating pending state has committed.
        PaymentRequest request = orderTransactions.preparePayment(orderId);

        // No database transaction from preparePayment is open here.
        PaymentResult result = paymentClient.charge(
            request.customerId(),
            request.amount(),
            request.idempotencyKey()
        );

        // Open a new transaction to record the result.
        orderTransactions.recordPaymentResult(orderId, result);
    }
}

@Service
public class OrderTransactionService {
    private final OrderRepository orders;

    @Transactional
    public PaymentRequest preparePayment(long orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.markPaymentPending();
        return PaymentRequest.from(order);
    }

    @Transactional
    public void recordPaymentResult(long orderId, PaymentResult result) {
        Order order = orders.findById(orderId).orElseThrow();
        order.applyPaymentResult(result);
    }
}
```

Here `CheckoutApplicationService` orchestrates the workflow. `preparePayment` and `recordPaymentResult` are two separate transactions. Once `preparePayment` returns through the Spring proxy, the first transaction is already finished before the application makes the network call.

This example assumes transactional methods are invoked via a Spring proxy from another bean. In proxy mode, self-invocation such as `this.preparePayment()` bypasses transaction advice. If explicit boundaries are needed, `TransactionTemplate` can be used.

If the Payment API returns an error or times out, the order remains in the intermediate `PAYMENT_PENDING` state. A worker can retry with the same idempotency key or query the status. Once a final failure is confirmed, a new transaction updates the order to `PAYMENT_FAILED` or triggers business compensation.

## 8. Avoiding the dual-write gap with Transactional Outbox

If you need to publish an event or ask a worker to call an external service after writing to the database, do not perform two independent operations sequentially:

```text
UPDATE orders ...
COMMIT
PUBLISH OrderPaymentRequested
```

If the process crashes after commit but before publishing, the event is lost. If it publishes before commit and the transaction rolls back, consumers receive an event for an unconfirmed change.

Transactional Outbox records the business change and the event to be published in the same local transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'PAYMENT_PENDING'
WHERE id = 9001;

INSERT INTO outbox_event
    (event_id, aggregate_id, event_type, payload, created_at)
VALUES
    ('evt-payment-9001', 9001, 'PaymentRequested',
     '{"orderId":9001}', CURRENT_TIMESTAMP);

COMMIT;
```

After commit, a relay reads the outbox and publishes the message. A worker receives the message, calls the Payment API outside a database transaction, and then opens a separate transaction to record the result.

```text
Local transaction
  update order -> PAYMENT_PENDING
  insert outbox event
COMMIT
      |
      v
Outbox relay publishes event
      |
      v
Payment worker receives event
      |
      +-- calls Payment API outside transaction
      |
      v
Local transaction records result
```

The relay may publish duplicates if it crashes after publishing but before marking the event as sent. Therefore, consumers and the Payment API must handle idempotency. The outbox ensures database changes and publishing intent are saved atomically; it does not create an XA transaction between the database and the broker.

## 9. Post-commit callbacks: useful but not durable guarantees

Spring can invoke a listener after a transaction commits successfully:

```java
@Component
public class OrderEventListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCreated(OrderCreated event) {
        // Runs after the event-publishing transaction has committed.
        notificationClient.notifyOrderCreated(event.orderId());
    }
}
```

This avoids calling the notification service while the parent transaction is still open. If the transaction rolls back, a listener in the `AFTER_COMMIT` phase does not run.

However, post-commit callbacks are typically only an in-process dispatch mechanism. If the process crashes after commit but before the callback completes, the event may go unprocessed. When event delivery must be durable, use an outbox. Post-commit callbacks are suited for best-effort tasks or waking up a worker that has durable work pending.

If the listener needs to write to the database, open an appropriate transaction in the listener or invoked service. The original transaction has already ended; do not assume it can still be joined.

## 10. Waiting on users: use optimistic locking

For editing forms, return a `version` alongside the data. When the user submits changes, the update succeeds only if the version has not changed.

Example table:

```sql
CREATE TABLE customer_profile (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    address VARCHAR(300),
    version BIGINT NOT NULL DEFAULT 0
);
```

When loading the form:

```sql
SELECT id, display_name, address, version
FROM customer_profile
WHERE id = 42;
```

Suppose the UI receives `version = 7`. When the user saves, open a short transaction and perform a conditional update:

```sql
UPDATE customer_profile
SET display_name = :display_name,
    address = :address,
    version = version + 1
WHERE id = 42
  AND version = 7;
```

- If 1 row is affected, the save succeeds.
- If 0 rows are affected, the data was modified or the record no longer exists. The application reloads the data and asks the user to resolve the conflict.

Do not hold `SELECT ... FOR UPDATE` while the user has the form open. An optimistic check shifts the waiting period off the database to a validation step at save time, without holding connections or locks while the user thinks.

In JPA, `@Version` lets the ORM generate version checks and raise `OptimisticLockException` upon conflict:

```java
@Entity
public class CustomerProfile {
    @Id
    private Long id;

    @Version
    private long version;

    private String displayName;
    private String address;
}
```

The application must handle optimistic lock conflicts at the transaction boundary and respond appropriately to the user; do not blindly overwrite newer data with the entire stale form.

## 11. Long-running tasks should use state and workers, not long transactions

A workflow that may take several seconds or minutes should be modeled as durable states:

```text
PENDING
   |
   v
RUNNING
   |
   +-- success --> SUCCEEDED
   |
   +-- transient error --> RETRY_WAIT --> RUNNING
   |
   +-- permanent error --> FAILED
   |
   +-- unknown external outcome --> RECONCILIATION_REQUIRED
```

Database transactions are used only for short state transitions and recording results. Workers execute external work after the claim transaction commits. If a worker crashes, a lease or job scheduler can return the job to the queue.

For workflows spanning multiple services, each step has its own local transaction and state. If a later step fails after an earlier step committed, a Saga runs compensating actions or escalates to manual review. Never hold a single database transaction open across the entire workflow.

## 12. Do not wait on a Future while holding locks

Another variant of this antipattern is submitting async work and calling `get()` or `join()` while the parent transaction remains open:

```java
@Transactional
public void updateOrder(long orderId) {
    orderRepository.updateStatus(orderId, "PROCESSING");

    CompletableFuture<Void> future = CompletableFuture.runAsync(
        () -> auditService.write(orderId), executor
    );

    future.join(); // Caller still holds the transaction while waiting.
}
```

The worker thread might need to read or update the exact row the parent transaction is locking. The caller waits on the worker; the worker waits on the caller to release the lock. This can create a blocking cycle or timeout even without two SQL statements on the same thread.

Even if the worker does not need the caller's locks, calling `join()` still holds the transaction and connection for the entire duration of the worker's execution. If the async result is not required for the current commit, dispatch the work post-commit via an outbox or appropriate callback. If the result must belong to the same atomic unit, execute the database operation synchronously inside the same transaction instead of offloading to another thread.

## 13. What if you must call a network service in a transactional flow?

Sometimes business rules require checking or reserving with an external service before confirming in the database. In that case, design explicit steps rather than holding a database transaction open while waiting.

Several approaches:

- **Read first, verify later:** fetch needed data in a short read transaction, commit, call the external service, then open a new transaction and re-verify conditions before writing. Handle concurrent changes between the two phases.
- **Reservation/lease:** create a time-bounded reservation in the database, commit, call the external service; if it expires or fails, release the reservation in a new transaction.
- **Authorization then capture:** for payments, if supported by the gateway, authorize first and capture only after internal conditions are ready; if it fails, void the authorization. This is a business workflow, not an SQL rollback.
- **Saga:** persist per-step state and run compensation when needed.
- **Distributed transaction:** consider only when all resources genuinely support XA/JTA or a distributed commit protocol and the need for atomic commit justifies the cost. Standard REST APIs do not automatically participate in 2PC.

Do not turn large timeouts or oversized connection pools into an excuse for holding transactions while waiting. If business requirements cannot tolerate intermediate states, revisit the inter-system protocol or use a resource manager supporting shared transactions.

## 14. Timeouts and retries for external calls

Once network calls live outside database transactions, they still require time bounds and retry policies:

- Configure connect timeout, response/read timeout, and an overall request deadline.
- Cap the retry count and use exponential backoff with jitter.
- Retry only errors considered transient; do not retry business rejections or invalid data.
- Use a stable idempotency key for the same operation across all attempts.
- If a timeout leaves the outcome unknown, query status by idempotency key or business reference before sending a new request.
- Log attempt number, error category, duration, correlation ID, and final outcome.
- Never retry infinitely; route to a dead-letter queue or reconciliation once the budget is exhausted.

Example:

```text
Payment request with idempotency key = order-9001-charge
       |
       +-- success response --> record result in new transaction
       |
       +-- clear transient error --> retry with same key after backoff
       |
       +-- timeout, unknown outcome
               |
               +-- query status by key
                       |
                       +-- already charged --> record success
                       +-- not charged --> retry with same key
                       +-- still undetermined --> reconciliation
```

## 15. Observing transactions held open too long

To detect this antipattern in a system, monitor:

- Transaction age: elapsed time from start to commit/rollback.
- Connection hold time from the pool.
- HTTP/RPC call durations and whether their spans sit inside a transaction span.
- Sessions `idle in transaction` or transactions open with no active statement.
- Lock wait duration, blocking chains, and number of waiters per blocker.
- Connection pool `active`, `pending`, `acquire time`, and `usage time`.
- Rates of transaction timeouts, lock timeouts, and deadlocks.
- Number of requests waiting on user interaction while connections/transactions stay open.

In PostgreSQL, `pg_stat_activity` exposes `xact_start`, `state`, and `state = 'idle in transaction'`. In SQL Server, transaction age can be inspected via transaction/session DMVs. At the application layer, distributed tracing should create separate spans for database transactions and remote calls to make it obvious when remote calls extend transactions.

A long transaction is not automatically a bug; large batches may take time. Inspect lock hold duration, connections, snapshots, and impact on other workloads, then decide whether work can be chunked or moved outside the transaction.

## 16. Testing network-wait or user-wait scenarios

You can test for this antipattern by adding controlled latency to remote calls in a test environment:

1. Start a transaction that updates a row and keeps the transaction open.
2. Inject a simulated HTTP call with a multi-second delay.
3. From another session, attempt to update the same row.
4. Observe lock waits, transaction age, active pool connections, and request latency.
5. Move the HTTP call outside the transaction, re-run, and compare.

For user forms, simulate the gap between GET and POST using two independent requests. Submit an update with an old version after another request modified the data; the application should return a conflict instead of holding locks while waiting on the user.

Also test failure scenarios:

- Remote call returns an error before causing side effects.
- Remote call succeeds, but the response is lost.
- Database commit fails after remote success.
- Worker crashes after receiving a message but before recording the result.
- The same event or request is delivered multiple times.
- A user submits a form with a stale version.

## 17. Common design mistakes

- **Opening a transaction before making an HTTP call:** connections and locks may be held throughout slow network calls.
- **Waiting for user confirmation inside a transaction:** human think time makes transaction lifetime effectively unbounded.
- **Believing a database rollback undoes a REST call:** remote side effects require compensation or a dedicated business workflow.
- **Calling async and `join()` inside a transaction:** the caller still holds connections/locks while waiting on the worker.
- **Publishing messages before commit:** consumers may process unconfirmed data.
- **Publishing messages after commit without an outbox:** the process can crash between commit and publish.
- **Retrying with a new idempotency key:** the target service may treat each attempt as a brand-new operation.
- **Splitting transactions without re-checking state:** data can change between phases, invalidating prior assumptions.
- **Using after-commit callbacks as a durable mechanism:** a process crash can lose undispatched work.
- **Holding transactions to feel like the workflow is atomic:** a local transaction does not cover external services unless they participate in a shared transaction protocol.

## 18. Safe design workflow

1. **Identify what must be atomic:** list the exact database changes that must commit or roll back together.
2. **Keep transaction boundaries small:** wrap only the required database operations.
3. **Move network calls outside:** invoke HTTP, RPC, brokers, and external services after the transaction completes.
4. **Never hold transactions across user interaction:** read data, return the response, then open a new transaction upon user confirmation.
5. **Protect against changes between steps:** use version checks, conditional updates, reservations, or constraints.
6. **Persist intermediate states:** such as `PENDING`, `PAYMENT_PENDING`, `PROCESSING` so flows can resume or recover.
7. **Use outbox/inbox for messaging:** ensure publishing intent is saved with data and consumers handle duplicates safely.
8. **Use Sagas for multi-service workflows:** define local transactions, compensations, and pending/manual-review states.
9. **Set timeouts and idempotency:** bound network calls and prevent duplicate effects on retries.
10. **Observe transaction age and connection usage:** confirm transactions no longer span unintended wait periods.

## 19. Key takeaways

- Transactions should wrap database changes that must commit together, not network call durations or human wait times.
- Long transactions can hold connections, locks, snapshots, and log/version resources; actual impact depends on the database and isolation level.
- An HTTP timeout does not prove the target service did not execute the action; a database rollback cannot undo remote side effects.
- Holding transactions during network calls can raise lock contention, deadlocks, connection pool exhaustion, and tail latency.
- Separate orchestration from local transactions: short transaction first, network call outside the transaction, short transaction afterward to record the outcome.
- For long-lived forms, use optimistic locking/version checks instead of holding `SELECT FOR UPDATE` while waiting on the user.
- Use an outbox to persist message-publishing intent in the same transaction; plain after-commit callbacks do not guarantee durability across process crashes.
- For multi-service workflows, use Sagas and compensation; each step commits separately and has recovery states.
- Use stable idempotency keys, bounded retries, and reconciliation for uncertain remote outcomes.
- Monitor transaction age, connection usage, remote-call spans, lock waits, and pending pool requests to catch transactions held across wait times.

A database transaction should not become a wrapper around the entire elapsed time of a business workflow. Let the database quickly commit the data it owns, then coordinate external steps via durable state, outboxes, workers, or Sagas. For user interactions, read upfront and re-validate via versions on save. This structure reduces lock and connection hold times while making recovery explicit when networks, external services, or users fail to respond as expected.
