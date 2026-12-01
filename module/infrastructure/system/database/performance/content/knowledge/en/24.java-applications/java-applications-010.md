# Spring Transaction Boundaries and the Impact of External Service Calls Inside Transactions

In a Java application using Spring, a method can be annotated with **@Transactional** so multiple database operations participate in the same transaction. Trouble arises when that method also makes HTTP calls, RPCs, sends messages, or waits on an external service. Network wait time stretches the transaction, holding connections and locks longer, increasing connection pool occupancy, causing lock waits, and driving down database throughput.

For database performance optimization, transaction boundaries should wrap strictly the unit of work requiring atomicity. Overly broad transactions hold database resources while the application performs non-database work. Overly narrow transactions can break consistency when a business operation requires multiple changes to commit together. Therefore, you must understand how Spring starts and ends transactions, know exactly when connections and locks are held, and select an appropriate external-coordination pattern such as calling before/after the transaction, transactional outbox, or Saga.

This lesson covers Spring's proxy and propagation mechanics, the impact of remote calls inside transactions, timeouts and rollbacks, alternative design patterns, Java/Spring examples, and a measurement workflow using connection pool metrics, database waits, and latency.

## 1. Where Does a Spring Transaction Start and End?

@Transactional declares transaction semantics for a method or class. In a typical Spring transaction setup, Spring uses a PlatformTransactionManager (or a corresponding implementation such as JpaTransactionManager or DataSourceTransactionManager) to begin, join, commit, or roll back transactions.

Example:

~~~java
@Service
public class OrderService {
    private final OrderRepository orderRepository;

    public OrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public Order createOrder(CreateOrderCommand command) {
        Order order = Order.from(command);
        return orderRepository.save(order);
    }
}
~~~

When a call passes through the Spring transaction proxy, the interceptor:

1. Inspects @Transactional metadata.
2. Finds an existing transaction or creates a new one according to propagation rules.
3. Binds transaction resources to the appropriate execution context.
4. Invokes the target method.
5. Commits if the method returns normally.
6. Rolls back if an exception matching rollback rules is thrown.

In imperative apps using JDBC/JPA, resources are typically bound to the current thread for the duration of the transaction. A connection may be acquired eagerly when the transaction starts or lazily on the first data access, depending on the transaction manager, persistence provider, and configuration. Once acquired and bound to the transaction, the connection is normally held until the transaction completes.

Key point: @Transactional does not magically turn every action inside the method into a distributed transaction. An HTTP call to another service does not automatically join your application's JDBC transaction.

## 2. Proxies and Execution Boundaries of @Transactional

In standard proxy mode, Spring applies transaction advice when calls pass through the bean proxy. This has several consequences:

- Calls from another bean to a proxied method can trigger a transaction.
- Internal calls from one method to another within the same instance (self-invocation) normally bypass the proxy, so annotations on the target method may not apply as expected.
- Direct calls via `new` rather than fetching the bean from the Spring container have no transaction proxy.
- Restrictions on private, final, or non-proxiable methods depend on proxy mode and configuration; do not assume annotations are intercepted in every position.

Misleading example:

~~~java
@Service
public class PaymentService {
    public void process() {
        savePayment(); // self-invocation
    }

    @Transactional
    public void savePayment() {
        // write data
    }
}
~~~

Even if `process()` is called through the proxy, calling `savePayment()` inside the same object is still a direct call on `this`; the proxy's transaction advice typically does not run again. Place transaction boundaries on methods invoked by other beans, extract transactional work into a separate bean, or configure your architecture appropriately.

One way to separate responsibilities:

~~~java
@Service
public class PaymentWriter {
    private final PaymentRepository repository;

    public PaymentWriter(PaymentRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void save(Payment payment) {
        repository.save(payment);
    }
}

@Service
public class PaymentFacade {
    private final PaymentWriter writer;

    public PaymentFacade(PaymentWriter writer) {
        this.writer = writer;
    }

    public void process(Payment payment) {
        writer.save(payment); // goes through bean proxy
    }
}
~~~

Splitting beans is only one way to clarify boundaries. The final design must still ensure the transaction wraps all database operations requiring atomicity.

## 3. @Transactional Does Not Encompass External Services

Consider this method:

~~~java
@Service
public class OrderService {
    private final OrderRepository orderRepository;
    private final InventoryClient inventoryClient;

    @Transactional
    public void placeOrder(PlaceOrderCommand command) {
        Order order = orderRepository.save(Order.pending(command));
        inventoryClient.reserve(command.items());
        order.markConfirmed();
        orderRepository.save(order);
    }
}
~~~

The database transaction opens when the call enters the proxy. While `inventoryClient.reserve()` executes HTTP/RPC, the database transaction stays open. If the inventory service takes 2 seconds to respond, the transaction can hold its connection and acquired locks for that entire time.

If the external service times out after 10 seconds, the transaction can remain open nearly 10 seconds even though SQL work only needed a few milliseconds. During this time:

- The connection may stay checked out of the pool.
- Acquired row locks or key locks may continue to be held.
- MVCC snapshots/transactions stay alive longer.
- Transaction log and transaction state are not released.
- Other requests may have to wait for locks or connections.
- When an error occurs, rollback may have to undo more changes.

Not every transaction acquires a connection or takes locks the instant the interceptor begins. If a remote call occurs before the first database access and connection acquisition is lazy, no connection/lock may be held yet. However, the transaction boundary is still stretched; once data is accessed, acquired resources remain held until commit/rollback. Verify operation ordering and connection acquisition mechanics for your exact stack.

## 4. Impact on Connection Pools

Pools have a finite number of connections. Each active transaction normally occupies one database connection for as long as needed. If transactions hold connections while waiting on external services, connections available for other requests shrink.

Example:

- Pool max is 30 connections.
- 20 requests are inside transactions.
- Each request updated the database and is now waiting 1.5 seconds on the payment service.
- At most 10 connections remain for all other requests, even though the database executes SQL quickly.

By Little's Law, average held connections relate to throughput and checkout hold duration:

\[
C_{avg}\approx \lambda\times T_{hold}
\]

Where \(\lambda\) is transactions per second and \(T_{hold}\) is connection hold duration. At the same throughput of 100 transactions/s, raising hold duration from 20 ms to 1.5 s drives theoretical average concurrency from 2 up to 150 connections. With a 30-connection pool, requests queue or time out.

This calculation is illustrative. Actual behavior depends on when transactions acquire connections, connections per request, concurrency, bursts, and latency distributions. Still, it shows how a slow remote call inside a transaction can exhaust the pool even when the database itself is lightly loaded.

### 4.1. Signs the Pool Is Tied Up by Long Transactions

- Active/in-use connections pinned near max pool size.
- Rising pending/acquire queue and acquire wait times.
- Low DB query execution time paired with long application checkout duration.
- Many `idle in transaction` sessions or high transaction age.
- Requests holding connections far longer than SQL runtime.
- Low database CPU while the application reports pool timeouts.

To isolate the cause, correlate application traces with database sessions/transactions by request or correlation ID.

## 5. Impact on Locks, MVCC, and Throughput

### 5.1. Locks Are Held Until Transaction Completion

For UPDATE/DELETE operations and many other locks, locks are normally held until COMMIT or ROLLBACK per DBMS rules and isolation level. If a transaction calls an external service after modifying data, locks can remain held across the entire network wait.

Example:

~~~sql
BEGIN;

UPDATE inventory
SET reserved_quantity = reserved_quantity + 1
WHERE product_id = 100;

-- Application calls shipping service while transaction remains open

COMMIT;
~~~

Other transactions needing to update the same `product_id` must wait. A slow HTTP call turns a brief update into a long lock duration.

### 5.2. MVCC and Long Transactions/Snapshots

In MVCC engines, long transactions or snapshots pin row versions other queries no longer need. This can delay vacuum/purge or old-version reclamation, growing table/index bloat or undo history and straining storage. Exact mechanics depend on PostgreSQL, InnoDB, Oracle, or your DBMS.

`idle in transaction` sessions deserve special attention: the application runs no SQL while the transaction remains open. It can hold snapshots, locks, or connections and stall cleanup work.

### 5.3. Throughput Drops Due to Queuing

When transactions stretch out:

1. Connections remain occupied longer.
2. Locks release later.
3. Incoming requests wait on connections or locks.
4. Request latency rises and work-in-progress accumulates.
5. Retries or timeouts can amplify load further.

Consequently, shortening transaction hold duration often improves throughput and tail latency even when total SQL statements stay unchanged.

## 6. Distinguishing Database Timeouts from External Service Timeouts

A transaction can involve multiple independent timeouts:

| Timeout | Scope | What to Understand |
|---|---|---|
| Transaction timeout | Transaction manager / DBMS | Caps transaction duration per stack capabilities |
| Query/statement timeout | SQL statement | Caps statement execution duration |
| Lock wait timeout | Lock waiting | Caps time spent waiting for a lock |
| HTTP connect timeout | Establishing service connection | Caps TCP/TLS handshake and connect wait |
| HTTP read/response timeout | Waiting for response | Caps time waiting for response data |
| Application request timeout | Whole request | Caps overall request handling at app/gateway tier |
| Pool acquire timeout | Borrowing connection | Caps time waiting for the pool to provide a connection |

Do not assume `@Transactional(timeout = ...)` automatically sets timeouts on every HTTP client. Transaction timeout may be propagated to JDBC statements by the transaction manager or enforced by DBMS mechanisms; remote clients need their own connect/read/call timeouts.

Example:

~~~java
@Transactional(timeout = 3)
public void updateOrder() {
    // 3-second transaction timeout per transaction manager support
    // does not automatically set a 3-second HTTP timeout on external clients
}
~~~

Arrange timeouts in a sensible hierarchy. Dependency timeouts should be shorter than the overall request deadline so the application has time to handle errors. If an HTTP timeout exceeds the transaction timeout, the database transaction may roll back while the external call continues or succeeds. If the gateway times out a request while the server keeps running, work may continue after the client gives up.

## 7. Rollback Rules and Failures from External Services

By default in Spring declarative transactions, `RuntimeException` and `Error` trigger rollback; checked exceptions do not automatically trigger rollback without explicit configuration. Use `rollbackFor` or `noRollbackFor` to adjust behavior.

Example:

~~~java
@Transactional(rollbackFor = PaymentDeclinedException.class)
public void confirmPayment() throws PaymentDeclinedException {
    // write data and run payment logic
}
~~~

If an HTTP client throws a runtime exception, the transaction normally rolls back as the exception exits the transactional method. However, if application code catches the exception and does not rethrow it, Spring may see normal method completion and commit—unless the transaction was already marked rollback-only.

Error-prone example:

~~~java
@Transactional
public void placeOrder() {
    orderRepository.save(new Order());
    try {
        paymentClient.charge();
    } catch (PaymentException ex) {
        log.warn("Payment failed", ex);
        // Not rethrown; transaction may commit
    }
}
~~~

If business rules forbid committing the order when payment fails, exception handling must explicitly enforce rollback. If you intend to persist a `PAYMENT_FAILED` state for follow-up processing, design explicit states and transactions rather than casually swallowing exceptions.

Another critical point: rolling back the database cannot undo an external service call that already succeeded. If the payment service already charged funds while the local transaction rolls back, the two systems do not automatically return to a consistent state. That is a distributed consistency problem that `@Transactional` alone cannot solve.

## 8. Anti-Pattern: Calling External Services Inside a Long Transaction

~~~java
@Transactional
public void checkout(CheckoutCommand command) {
    Order order = orderRepository.save(Order.pending(command));
    inventoryClient.reserve(command.items());   // network
    paymentClient.authorize(command.payment()); // network
    shippingClient.createShipment(order);       // network
    order.confirm();
}
~~~

This method packs multiple systems into one synchronous flow while holding a database transaction across all remote calls. If each dependency takes 500 ms, the transaction lasts over 1.5 seconds plus SQL and application processing time.

Risks:

- Extended connection and lock hold durations.
- Coupling local availability and latency to multiple downstream services.
- One slow dependency stalls local transactions.
- Timeouts leave remote execution status indeterminate.
- Local rollbacks do not revert remote side effects.
- Full-request retries can double-charge payments or double-reserve stock.

## 9. Pattern 1: Calling External Services Before the Transaction

If the external call does not depend on data written in the transaction, call it first, then open a short transaction to persist the outcome:

~~~java
@Service
public class CheckoutService {
    private final PaymentClient paymentClient;
    private final OrderWriter orderWriter;

    public CheckoutService(
            PaymentClient paymentClient,
            OrderWriter orderWriter) {
        this.paymentClient = paymentClient;
        this.orderWriter = orderWriter;
    }

    public OrderResult checkout(CheckoutCommand command) {
        PaymentAuthorization authorization =
                paymentClient.authorize(command.payment());

        return orderWriter.saveAuthorizedOrder(command, authorization);
    }
}

@Service
public class OrderWriter {
    private final OrderRepository orderRepository;

    public OrderWriter(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public OrderResult saveAuthorizedOrder(
            CheckoutCommand command,
            PaymentAuthorization authorization) {
        Order order = Order.authorized(command, authorization.reference());
        orderRepository.save(order);
        return OrderResult.from(order);
    }
}
~~~

The database transaction wraps only saving the order. Still, payment authorization could succeed and the local save could fail. You need idempotency keys, void/reversal mechanisms, or reconciliation processes for that failure window. Calling before the transaction fits only when business rules tolerate that gap between systems and provide compensation.

## 10. Pattern 2: Commit Data First, Call External Services Afterward

If the external service needs persisted data, write local data in a short transaction, commit, then call the dependency afterward:

~~~java
public OrderId createOrder(PlaceOrderCommand command) {
    return orderWriter.createPendingOrder(command);
}

@Service
public class OrderWriter {
    private final OrderRepository repository;

    @Transactional
    public OrderId createPendingOrder(PlaceOrderCommand command) {
        Order order = Order.pending(command);
        repository.save(order);
        return order.getId();
    }
}

public void continueCheckout(OrderId orderId) {
    OrderSnapshot snapshot = orderReader.load(orderId);
    inventoryClient.reserve(snapshot.items());
}
~~~

After commit, the database no longer holds the order-creation transaction open while calling inventory. However, if the process crashes after commit and before the external call, follow-up work might never run. When that follow-up work is critical, persist a durable work record in the same transaction—typically via a transactional outbox.

## 11. Pattern 3: Transactional Outbox

A transactional outbox writes the business change and an outbound event record inside the same local transaction. A separate relay reads the outbox and delivers events to a message broker or external service after commit.

Example:

~~~java
@Service
public class OrderCommandService {
    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;

    public OrderCommandService(
            OrderRepository orderRepository,
            OutboxRepository outboxRepository) {
        this.orderRepository = orderRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public OrderId createOrder(CreateOrderCommand command) {
        Order order = Order.pending(command);
        orderRepository.save(order);

        OutboxEvent event = OutboxEvent.orderCreated(
                order.getId(),
                command.requestId());
        outboxRepository.save(event);

        return order.getId();
    }
}
~~~

Committing the transaction makes both the order and the outbox event durable atomically. The relay can run via polling or CDC to publish the event afterward.

Flow:

~~~text
Application
    |
    v
BEGIN local transaction
    |-- INSERT/UPDATE order
    |-- INSERT outbox event
    v
COMMIT
    |
    v
Outbox relay reads committed event
    |
    v
Message broker / remote service
    |
    v
Consumer handles event idempotently
~~~

The outbox closes the dangerous gap between committing data and recording the intent to emit an event. If the process crashes before commit, both order and outbox roll back. If it crashes after commit, the relay still finds and delivers the event.

### 11.1. Outboxes Normally Provide At-Least-Once Delivery

A relay can publish successfully yet crash before marking the event published. Upon restart, it may send the event again. Therefore, consumers need idempotency:

- Every event carries a unique ID.
- Consumers record processed IDs or enforce unique business keys.
- Re-processing must not produce duplicate side effects.
- When calling downstream services, propagate idempotency keys end to end.

Do not assume an outbox automatically provides end-to-end exactly-once semantics. Normally design for at-least-once delivery paired with idempotent consumers.

### 11.2. Operating an Outbox

Monitor:

- Pending event count.
- Age of the oldest unpublished event.
- Creation rate vs. dispatch rate.
- Retry counts and errors by category.
- Outbox table size.
- Event retention and archive/purge policies.
- Lock contention when multiple relays claim events.

Relays should claim small batches with proper leasing/locking and avoid holding database transactions open during remote calls. A common pattern claims a batch in a short transaction, commits the claim state, dispatches externally, and records results in another short transaction. Handle crashes and lease expiration so events never get stuck forever.

## 12. @TransactionalEventListener and Limits of Post-Commit Callbacks

Spring supports `@TransactionalEventListener` with phases such as `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`.

Example:

~~~java
@Component
public class OrderEventListener {
    private final NotificationClient notificationClient;

    public OrderEventListener(NotificationClient notificationClient) {
        this.notificationClient = notificationClient;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCreated(OrderCreatedEvent event) {
        notificationClient.notifyOrderCreated(event.orderId());
    }
}
~~~

An `AFTER_COMMIT` listener runs only after the transaction commits successfully, so the external call no longer extends lock hold duration of the preceding transaction the way a pre-commit call does. However, it remains an in-process callback:

- If the process crashes after commit before the listener executes, the in-memory event is lost.
- If the listener calls a slow service, the request or publishing thread may still wait depending on dispatch mode.
- Remote failures cannot roll back an already-committed transaction.
- If the callback needs to write to the database post-commit, beware that transaction resources may still be bound during completion; open an appropriate new transaction when extra writes are needed.

Thus, `@TransactionalEventListener(AFTER_COMMIT)` works well for best-effort side effects or internal signals, but does not replace an outbox when outbound delivery must never be lost.

You can combine `AFTER_COMMIT` to wake the outbox relay promptly while keeping the outbox record as the durable source of truth.

## 13. When Business Flows Span Multiple Services: Sagas and Compensation

When a workflow must update multiple independent systems, you cannot rely on a single JDBC transaction to roll back everything. A Saga splits the workflow into local transaction steps; each step commits in its own system. When a later step fails, the system executes compensating actions to bring business state back to a valid outcome.

Order placement example:

1. Create order in `PENDING` state.
2. Reserve stock in inventory.
3. Authorize payment.
4. Confirm order.
5. If payment fails, ask inventory to release the reservation.
6. If final confirmation fails after authorization, void the authorization per payment provider rules.

Each step needs:

- Short local transactions.
- An explicit state machine or business status.
- Commands/events with IDs to prevent duplicate execution.
- Bounded timeouts and retries.
- Safe, idempotent compensation actions.
- Tracking of current workflow step and handling of indeterminate states.

Compensation does not necessarily erase every effect literally. For instance, refunding money is not identical to never charging it; a sent notification cannot be unsent. Sagas ensure workflows have a path to a well-defined terminal or intervention state, rather than providing single-transaction distributed atomicity.

## 14. Propagation and Opening Additional Transactions

Spring supports multiple propagation behaviors. Common options:

| Propagation | General Behavior | Caveat |
|---|---|---|
| REQUIRED | Joins existing transaction or creates a new one | Default; nested calls normally share the same transaction |
| REQUIRES_NEW | Suspends current transaction and starts a new one | May require a second connection while the outer transaction keeps holding resources |
| NESTED | Uses nested transaction/savepoint if supported by transaction manager | Not an independent transaction that commits durably on its own |
| SUPPORTS | Joins if active, otherwise runs non-transactionally | Behavior depends on whether a caller transaction exists |
| NOT_SUPPORTED | Suspends current transaction and runs non-transactionally | Outer transaction is suspended; its resources may remain held |
| MANDATORY | Requires an active transaction | Throws an exception if none exists |
| NEVER | Requires no active transaction | Throws an exception if one is active |

### 14.1. Do Not Use REQUIRES_NEW to Release Connections

Example:

~~~java
@Transactional
public void process() {
    updateMainRecord();
    auditService.writeAudit(); // REQUIRES_NEW
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAudit() {
    auditRepository.save(...);
}
~~~

`REQUIRES_NEW` suspends the outer transaction and opens a new one. The outer transaction may still hold its already-acquired connection; the inner transaction requires a second connection. When many requests do this concurrently on a small pool, the pool can exhaust or deadlock on connection acquisition.

`REQUIRES_NEW` fits when an operation must commit independently by business requirement—such as persisting an audit record even if the main transaction rolls back. It is not a trick to isolate HTTP calls or shrink lock durations. Check connection pool capacity and nested transaction depth.

### 14.2. NESTED Is Not Equivalent to a Saga

Nested transactions normally rely on savepoints within the same physical transaction. Rolling back the nested scope reverts to the savepoint, yet committing the nested scope does not make data durable independently of the outer transaction. If the outer transaction rolls back, committed nested work still rolls back with it.

Never use `NESTED` to coordinate external services or replace distributed transactions.

## 15. Async and Thread Boundaries

In standard imperative models, Spring transaction context is bound to the current thread. Tasks dispatched via `@Async`, an executor, or a new thread do not automatically join the caller thread's open transaction.

Example:

~~~java
@Transactional
public void createOrder() {
    orderRepository.save(...);
    notificationService.sendAsync(...);
}
~~~

If `sendAsync` runs on another thread, it does not share the current thread's JDBC transaction. The async task might run before the outer transaction commits, or keep running after the transaction rolls back. If it reads newly written data, that data may not yet be visible.

Options:

- Emit events post-commit using an appropriate mechanism.
- Use an outbox to ensure durable event delivery.
- If an async task needs its own transaction, put `@Transactional` on a proxied method invoked on the worker thread.
- Never pass non-thread-safe connections or EntityManagers across threads.

With reactive transaction management, context travels via Reactor Context rather than ThreadLocal. Do not apply thread-bound imperative assumptions to reactive stacks; use the corresponding reactive APIs and transaction managers.

## 16. Preserving Correctness When Calling External Services

Moving remote calls outside transactions does not mean ignoring consistency. Define intermediate states and error handling.

### 16.1. Idempotency Keys

Each business request carries a stable ID. On retry, resend the same ID so the receiving service recognizes it as the same request and avoids applying side effects twice.

Example:

~~~http
POST /payments/authorize
Idempotency-Key: order-8450-authorize-v1
~~~

Idempotency keys must be stored and processed atomically by the receiving service. Simply sending a header without server-side state tracking does not prevent duplicates.

### 16.2. Timeouts Leave Outcomes Indeterminate

When a client times out:

- The request may never have reached the server.
- The server may have received it without processing it yet.
- The server may have succeeded while the response was lost.
- The server may still be processing and finish after the client gives up.

Never assume a timeout means the operation failed. Use idempotency keys, status lookup APIs, or reconciliation to determine the true outcome.

### 16.3. Bounded Retries and Backoff

Immediate rapid retries can overload an already struggling service. Use exponential backoff, jitter, retry caps, and overall deadlines. Separate retryable errors like transient network failures from non-retryable business errors like declined cards.

### 16.4. Outbox/Inbox

An outbox guarantees intent to publish is persisted with the local transaction. An inbox or processed-message table on the consumer identifies already-handled events. Combining both yields idempotent at-least-once processing.

## 17. Complete Example: Placing Orders with an Outbox

A simple model:

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        Order order = Order.pending(
                command.customerId(),
                command.items(),
                command.requestId());
        orders.save(order);

        outbox.save(OutboxMessage.create(
                UUID.randomUUID(),
                "OrderPlaced",
                order.getId().toString(),
                command.requestId()));

        return order.getId();
    }
}
~~~

Relay:

~~~java
@Component
public class OutboxRelay {
    private final OutboxReader reader;
    private final InventoryClient inventoryClient;
    private final OutboxMarker marker;

    public void publishBatch() {
        List<OutboxMessage> batch = reader.claimNextBatch(50);

        for (OutboxMessage message : batch) {
            try {
                inventoryClient.reserve(
                        message.aggregateId(),
                        message.messageId().toString());
                marker.markPublished(message.messageId());
            } catch (TransientRemoteException ex) {
                // Keep pending/retry status per policy
            }
        }
    }
}
~~~

This is an illustrative structure, not a complete production implementation. Production code needs safe claiming/leasing across concurrent relays, avoiding open transactions across remote calls, updating published status in a short transaction, retry scheduling, dead-letter or manual-intervention states, and idempotent consumers.

If the relay marks messages published inside a transaction that keeps locks held across the HTTP call, the long-transaction problem returns. Claim batches in a short transaction, commit the claim, invoke the remote service outside any transaction, then open another short transaction to record the outcome.

## 18. Measuring Impact Before and After Splitting Transactions

A design change only proves its worth when measured across both application and database layers.

### 18.1. Application Metrics

- Request latency p50/p95/p99.
- Connection checkout and check-in duration.
- Pool active, idle, pending, and acquire wait times.
- Transaction duration.
- HTTP/RPC latency, timeouts, and retry counts.
- Pre- and post-transaction processing times.
- Rejected or timed-out request counts.

### 18.2. Database Metrics

- Active sessions and idle-in-transaction counts.
- Transaction age and longest-running transactions.
- Lock waits, blocked sessions, and deadlocks.
- CPU, I/O latency, logical/physical reads.
- Connection count and worker availability.
- WAL/redo/log generation and flush latency.
- MVCC cleanup/vacuum/purge pressure depending on DBMS.
- Replication lag if writes are replicated.

### 18.3. Comparing a Scenario

Suppose order creation consists of:

- SQL writing the order: 8 ms.
- HTTP reserving inventory: 700 ms.
- SQL confirming status: 4 ms.

If all three steps sit in one transaction, the connection can be held roughly 712 ms or longer depending on processing and acquisition time. Splitting into two short transactions with the remote call between them holds the connection roughly 8 ms and 4 ms, plus transaction overhead. However, business state now requires a PENDING/RESERVED/CONFIRMED model and compensation handling.

Do not measure endpoint response time alone. Check whether connection hold time and lock duration fell, whether replicas keep up, and whether errors and intermediate states are handled accurately.

## 19. Testing Transaction Boundaries

Scenarios to test:

1. Remote service responds quickly and succeeds.
2. Remote service returns a business error.
3. Remote service times out before processing.
4. Remote service processes the request, but the response is lost.
5. Database commit fails after the remote call succeeded.
6. Process crashes after commit before publishing the event.
7. Relay publishes the event successfully yet crashes before marking published.
8. Consumer receives the same event multiple times.
9. Two requests update the same aggregate concurrently.
10. Pool saturates when concurrent transactions call a slow remote service.

For each case, verify database state, external service state, retry behavior, compensation, and recoverability. Test both correctness and latency/connection utilization.

## 20. Common Mistakes

- **Making HTTP calls inside a transaction after an UPDATE.** Locks and connections stay held across the entire network wait.
- **Thinking @Transactional covers external services.** Local transaction managers do not roll back HTTP/RPC calls.
- **Assuming every annotated method is intercepted.** Self-invocation or non-Spring objects bypass proxies.
- **Catching exceptions and accidentally committing.** Explicit rollback rules and business state handling are required.
- **Assuming a timeout means remote failure.** The outcome may be indeterminate.
- **Using REQUIRES_NEW to free connections.** The outer transaction can still hold resources while the inner one grabs another connection.
- **Using AFTER_COMMIT like an outbox.** In-memory callbacks are lost if the process crashes right after commit.
- **Triggering async work pre-commit that reads new data.** Workers may execute before data becomes visible.
- **Retrying without idempotency.** Can charge funds, reserve stock, or send notifications multiple times.
- **Holding transactions open during file/API processing or user waits.** Connections and snapshots stay pinned unnecessarily.
- **Splitting transactions without modeling intermediate states.** Partial state becomes visible without application handling.

## 21. Design and Optimization Workflow

1. **Map the business flow.** List database writes, remote calls, message publishes, and atomicity boundaries.
2. **Place local transaction boundaries.** Group database operations that must commit/roll back together; exclude network waits where unnecessary.
3. **Verify Spring proxies.** Check self-invocation, bean lifecycles, transaction managers, and actual propagation.
4. **Measure connection hold time.** Compare checkout duration against SQL execution time and remote latency.
5. **Measure locks/snapshots.** Inspect lock waits, transaction age, and idle-in-transaction counts.
6. **Pick a coordination strategy.** Call before/after transactions if business rules allow; use an outbox for durable events; use a Saga for multi-step local transactions and compensation.
7. **Design idempotency.** Give every command/event a stable ID, safe retries, and deduplicating consumers.
8. **Layer timeouts.** Align query, lock, transaction, HTTP connect/read, pool acquire, and request deadlines.
9. **Test distributed failures.** Cover indeterminate timeouts, process crashes, duplicate deliveries, and rollbacks.
10. **Benchmark under load.** Compare throughput, p95/p99, pool waits, transaction durations, lock waits, and replication lag.
11. **Monitor post-deploy.** Alert on long transactions, pool pending queues, outbox backlogs, retry storms, and stuck Saga states.

## 22. Production Verification Checklist

- [ ] Transactions wrap strictly the database changes requiring atomicity.
- [ ] Remote calls are kept outside long transactions unless explicitly required.
- [ ] Verified `@Transactional` methods actually execute through proxies.
- [ ] Checked self-invocation, propagation, and transaction manager configuration.
- [ ] Distinguished SQL execution time from connection hold duration.
- [ ] Measured lock durations, transaction age, and idle-in-transaction sessions.
- [ ] Configured separate timeouts for transactions, queries, locks, HTTP, and pool acquisition.
- [ ] Defined rollback behavior for checked and unchecked exceptions.
- [ ] Never assumed local rollback undoes remote side effects.
- [ ] Added idempotency keys and rules for indeterminate timeouts.
- [ ] When using an outbox, events are persisted inside the business transaction.
- [ ] Outbox relay does not hold transactions/connections open while waiting on remote services.
- [ ] Consumers handle duplicates safely.
- [ ] When using AFTER_COMMIT, evaluated callback loss risk on process crashes.
- [ ] When using a Saga, implemented state machines, retries, compensations, and progress monitoring.
- [ ] Checked async/thread boundaries and avoided unsafe connection sharing.
- [ ] Benchmarked pool active/pending, p95/p99, DB waits, and replication lag.

Spring transaction boundaries dictate how long connections, locks, and snapshots remain held, so they should wrap only the database mutations genuinely needing atomicity. Calling external services inside a transaction turns a few milliseconds of SQL into hundreds of milliseconds or seconds of resource retention. Moving remote calls outside transactions relieves database pressure while requiring proper state modeling, idempotency, and compensation. For work triggered after commit, a transactional outbox preserves durable intent; Sagas fit workflows spanning multiple local transactions. Verify Spring proxies and propagation, and measure connection hold time, lock waits, pool queues, and latency under realistic load before concluding a change improved performance.
