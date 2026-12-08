# Transaction Boundaries Across Multiple Data Sources and Services

A business workflow in a reactive application can read and write across multiple sources: updating an order in a database, reserving inventory in another service, recording payment through an external gateway, and publishing an event to a shipping system. Each operation may return a Mono or Flux, yet composing Publishers into one pipeline does not automatically create a shared ACID transaction.

Proper design clearly identifies which boundaries are protected by a local transaction, which sources can participate in the same transaction, and how to handle cases where one service succeeds while another fails. In the reactive Java ecosystem, Spring manages R2DBC transactions via Reactor Context; meanwhile, workflows spanning multiple databases or services typically require Outbox, Sagas, idempotency, and recovery mechanisms.

## 1. ACID Transactions Have Finite Scope

A database transaction provides a boundary to group multiple read/write operations into one unit. If the transaction commits, changes are confirmed according to database policy; if it rolls back, changes belonging to that transaction are undone.

The four ACID properties commonly referenced:

- **Atomicity:** changes in the transaction are committed or rolled back as one unit.
- **Consistency:** the transaction must preserve data constraints defined by the application and database.
- **Isolation:** concurrent transactions observe and affect each other according to the chosen isolation level.
- **Durability:** committed data is stored durably as guaranteed by the database.

A transaction's scope depends on the transaction manager and the resources it manages. An R2DBC transaction typically ties to one connection factory and one connection bound into the subscription's Reactor Context. It does not automatically extend to another database, HTTP service, message broker, or payment gateway.

For example, the pipeline below is merely an asynchronous processing chain:

~~~java
Mono<Void> workflow =
    orderRepository.save(order)
        .then(inventoryClient.reserve(order))
        .then(paymentClient.charge(order));
~~~

If the payment step fails, propagating the error down to the subscriber does not automatically delete the reservation created in the inventory service or undo an already committed order record. Publishers only describe the ordering and results of operations; they do not create a distributed transaction.

## 2. Local Reactive Transactions with R2DBC

In Spring, reactive transactions typically use a ReactiveTransactionManager, such as R2dbcTransactionManager, along with TransactionalOperator or `@Transactional` on methods returning Publishers.

A typical configuration:

~~~java
@Configuration
class DatabaseConfiguration {
    @Bean
    R2dbcTransactionManager transactionManager(
            ConnectionFactory connectionFactory) {
        return new R2dbcTransactionManager(connectionFactory);
    }

    @Bean
    TransactionalOperator transactionalOperator(
            ReactiveTransactionManager transactionManager) {
        return TransactionalOperator.create(transactionManager);
    }
}
~~~

R2dbcTransactionManager manages transactions for connections obtained from ConnectionFactory. TransactionalOperator wraps a Publisher to start a transaction on subscribe, commit when the Publisher completes normally, and roll back when the Publisher errors or is canceled per transaction manager policy.

Example updating an order and writing an audit record in the same database:

~~~java
Mono<Order> updateOrder(Order order) {
    Mono<Order> work = orderRepository.save(order)
        .flatMap(saved ->
            auditRepository.save(AuditRecord.forOrder(saved))
                .thenReturn(saved)
        );

    return transactionalOperator.transactional(work);
}
~~~

If auditRepository.save fails, the error escapes the Publisher wrapped by the operator and the transaction can roll back both the order save and the audit record, provided both repositories use the same transaction manager and connection factory.

Operations must execute within the same subscription and use resources managed by the transaction manager. If a repository uses a different datasource or opens an independent connection manually, it does not automatically join this transaction.

Types like Order, AuditRecord, repositories, and services in these examples are illustrative application-defined domain types; abbreviated snippets focus on transaction boundaries and may require additional imports for your project.

## 3. Using @Transactional on Reactive Methods

Spring supports @Transactional on methods returning Mono or Flux when the application configures a matching reactive transaction manager:

~~~java
@Service
class OrderService {
    private final OrderRepository orderRepository;
    private final AuditRepository auditRepository;

    OrderService(
            OrderRepository orderRepository,
            AuditRepository auditRepository) {
        this.orderRepository = orderRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public Mono<Order> update(Order order) {
        return orderRepository.save(order)
            .flatMap(saved ->
                auditRepository.save(AuditRecord.forOrder(saved))
                    .thenReturn(saved)
            );
    }
}
~~~

With reactive transactions, the transaction binds to the subscription via Reactor Context. The method returns a Publisher; the transaction executes when the Publisher is subscribed to. Therefore, do not call subscribe() inside a transactional method and return immediately: the detached subscription can run outside the proxy-managed transaction scope.

Invoke the method through a Spring proxy so the annotation is applied. Self-invocation—where one method in the same bean directly calls another @Transactional method—typically bypasses the proxy and can prevent the transaction annotation from taking effect as expected. When explicit boundaries are needed, extract a separate service or use TransactionalOperator directly.

Do not use R2DBC reactive transactions for blocking JDBC. JDBC relies on thread-bound transactions and blocking operations; R2DBC uses a reactive transaction manager and Reactor Context. If JDBC integration is required, isolate blocking calls on a suitable scheduler and design transaction boundaries using the technology that actually manages that resource.

## 4. TransactionalOperator and Operator Placement

TransactionalOperator can be applied functionally via `as`:

~~~java
Mono<Order> update =
    orderRepository.findById(orderId)
        .switchIfEmpty(Mono.error(new OrderNotFoundException(orderId)))
        .flatMap(order -> orderRepository.save(order.confirm()))
        .as(transactionalOperator::transactional);
~~~

The entire Publisher preceding `as` sits inside the operator-managed transaction. This style is helpful when you want transaction boundaries clearly visible in the pipeline.

You can also wrap only the segment of work requiring a transaction:

~~~java
Mono<InventoryRow> reserveLocally =
    Mono.defer(() -> inventoryRepository.lockAndReserve(sku, quantity))
        .as(transactionalOperator::transactional);

Mono<Receipt> workflow =
    reserveLocally.flatMap(reservation ->
        notificationClient.sendReservation(reservation)
            .thenReturn(Receipt.from(reservation))
    );
~~~

In this example, the local transaction covers only the database reservation step. The notification call runs after the transactional Publisher finishes. This avoids holding database connections and locks during network wait times.

If the notification must be emitted reliably alongside database changes, save an outbox record inside the transaction and publish it after commit. Do not prolong transactions to wait for HTTP or message broker responses.

## 5. Keep Transactions Short and Avoid Calling Services from Inside

A long transaction can hold connections, row locks, or snapshots longer than needed. In a reactive system, an HTTP call can wait on the network for an indeterminate time; if placed inside a database transaction, the connection stays pinned for that entire wait.

Example to avoid:

~~~java
@Transactional
Mono<Order> placeOrder(Order order) {
    return orderRepository.save(order)
        .flatMap(saved ->
            inventoryClient.reserve(saved)
                .then(paymentClient.charge(saved))
                .thenReturn(saved)
        );
}
~~~

This transaction mixes database operations with network requests. When inventory or payment is slow, the database transaction remains open; when an external service fails, the database transaction may roll back while side effects in external services are not automatically undone.

A better organization separates the local transaction from the orchestration workflow:

~~~java
Mono<Order> createPendingOrder(Order order) {
    return orderRepository.save(order.withStatus(PENDING))
        .as(transactionalOperator::transactional);
}

Mono<Reservation> reserveInventory(Order order) {
    return inventoryClient.reserve(order.id(), order.lines());
}
~~~

After saving the pending state and committing, the orchestration layer calls inventory. If a later step fails, the workflow can update status or run compensation in a separate transaction.

## 6. Do Multiple Repositories Share the Same Transaction?

Two repositories can join the same transaction if they use the same transaction manager and resources managed by that manager. Being two separate repository interfaces does not determine transaction boundaries; connection factory and transaction manager configuration do.

| Resource Combination | Can Share Local Transaction? | Condition |
|---|---|---|
| Two R2DBC repositories on the same ConnectionFactory | Yes | Same reactive transaction manager and subscription context. |
| R2DBC repository with JDBC repository | Not automatically | The two technologies have different transaction managers and context models. |
| Two independent R2DBC datasources | Not automatically | Each datasource usually has its own transaction manager/connection. |
| Database and HTTP service | No | HTTP services do not join standard R2DBC transactions. |
| Database and message broker | Not automatically | Requires separate coordination or a transaction protocol supported by both systems. |

If an application has two independent databases, placing both operations in a Mono.zip or Mono.when only coordinates completion timing. It does not create an atomic commit across two transaction managers.

Example:

~~~java
Mono.zip(
    accountRepository.updateBalance(accountId, amount),
    ledgerRepository.insertEntry(entry)
);
~~~

If each repository uses a separate datasource, one operation can commit successfully while the other fails. zip cannot automatically roll back an already committed resource. Decide clearly which data is the source of truth and use outbox, sagas, or a true distributed coordinator if business rules demand it.

If operations only need to complete without combining return values, Mono.when expresses that intent more clearly. Both zip and when only coordinate signals; they do not replace a transaction manager. Furthermore, Mono.zip requires each source to emit a value to build a tuple, making it unsuitable for combining `Mono<Void>` operations that complete empty.

In theory, a system can use distributed transactions or two-phase commit if every resource manager supports the protocol, a coordinator exists, and everything is configured to enlist in the same transaction. This is a specific infrastructure requirement carrying latency, availability, and operational costs. A chain of HTTP calls across microservices does not become a distributed transaction just because the caller uses Reactor; do not assume R2DBC, HTTP clients, and brokers participate in XA or 2PC.

## 7. Transaction Boundaries Across Multiple Services

A service typically owns its own database and exposes APIs for other services to interact with. A single request sequentially calling multiple services does not turn those databases into a shared transaction.

Order placement example:

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant DB as Order DB
    participant I as Inventory Service
    participant P as Payment Service

    O->>DB: Create PENDING order
    DB-->>O: Commit
    O->>I: Reserve stock
    I-->>O: Reservation OK
    O->>P: Charge payment
    P-->>O: Payment declined
    O->>DB: Mark order FAILED
    O->>I: Release reservation
~~~

In this scenario, Order Service's transaction only protects changes in Order DB. Reservation and payment are side effects in other services. If payment fails, Order Service must invoke a compensating action to release the reservation and update status.

Do not describe this chain as a single ACID transaction. Each service commits its own local transaction; end-to-end workflow consistency is achieved through forward steps, retries, events, and compensation.

## 8. Saga: Coordinating Local Transactions

A Saga breaks a long workflow into steps, each executing a local transaction. When a step fails, the system executes compensating actions for preceding steps that already succeeded.

A Saga can be coordinated centrally (orchestration) or via events between services (choreography).

| Aspect | Orchestration | Choreography |
|---|---|---|
| Coordination | One orchestrator decides the next step. | Each service reacts to events from other services. |
| Workflow visibility | Easy to see full Saga state in one place. | State is distributed across events and services. |
| Coupling | Orchestrator knows steps and service contracts. | Services depend on event contracts. |
| Fit | Multi-step flows needing clear tracking and decisions. | Simple flows where steps react independently. |

Example forward steps and compensations:

| Forward Step | Local Transaction | Compensating Action |
|---|---|---|
| Create order | Save order in PENDING status | Mark order CANCELLED |
| Reserve inventory | Create reservation | Cancel reservation |
| Charge payment | Create payment capture | Refund or void payment per payment gateway capability |
| Confirm order | Update order to CONFIRMED | Transition to a manual/compensating resolution state if irreversible |

Compensation is not an instant rollback of a committed transaction. It is a new business operation that can fail and require retries or manual handling. For instance, a refund might not succeed immediately; the Saga needs a REFUND_PENDING state and a mechanism to resume processing.

Not every side effect can be completely reversed. Sent emails, dispatched notifications, or initiated deliveries may only be compensated by another action such as sending a correction notice or creating a recall request. Design states and compensations according to real business rules.

## 9. Transactional Outbox: Saving Changes and Events Together

A common problem is a database update succeeding while message sending fails, or a message being sent while the database transaction rolls back. If database writes and message publishing happen as two independent operations, the system can enter an out-of-sync state.

Transactional Outbox solves the write half by persisting business data and an outbox record inside the same local transaction:

~~~java
Mono<Order> createOrder(Order order) {
    Mono<Order> work = orderRepository.save(order)
        .flatMap(saved ->
            outboxRepository.save(
                OutboxEvent.orderCreated(saved)
            ).thenReturn(saved)
        );

    return transactionalOperator.transactional(work);
}
~~~

If the transaction commits, both the order and the outbox event exist. If it rolls back, neither is written. A separate publisher reads unsent outbox entries and forwards messages to the broker afterward.

~~~mermaid
flowchart LR
    A["Order command"] --> T["Local DB transaction"]
    T --> D["Order row"]
    T --> O["Outbox row"]
    O --> P["Outbox publisher / CDC"]
    P --> B["Message broker"]
    B --> C["Consumer service"]
~~~

An outbox publisher can resend an event if it published the message before marking the entry sent. Hence, the pattern typically provides at-least-once delivery rather than guaranteeing end-to-end exactly-once delivery automatically.

Every event should carry a stable ID. Consumers must track processed event IDs or use idempotent operations so duplicate deliveries still yield correct business outcomes. If a consumer updates a database, writing the deduplication marker and business changes should sit in the same local transaction.

Outbox solves consistency between database changes and the intent to emit events. It does not solve an entire Saga on its own or guarantee every consumer processed successfully; retries, dead-letter handling, monitoring, and recovery procedures are still required.

## 10. Idempotency and Deduplication

In distributed systems, retries can resend the same command or event. Consumers must recognize an already processed operation to avoid charging twice, creating two reservations, or inserting duplicate records.

A request can carry an idempotency key:

~~~java
Mono<PaymentResult> charge(PaymentCommand command) {
    Mono<PaymentAttempt> claim = transactionalOperator.transactional(
        paymentRepository.insertPendingIfAbsent(
            command.idempotencyKey(),
            command.payloadHash()
        ).then(
            paymentRepository.findByIdempotencyKey(command.idempotencyKey())
        )
    );

    return claim.flatMap(attempt -> {
        if (attempt.isCompleted()) {
            return Mono.just(attempt.result());
        }

        return paymentGateway.charge(
                command,
                command.idempotencyKey()
            )
            .flatMap(result -> transactionalOperator.transactional(
                paymentRepository.markCompleted(attempt.id(), result)
                    .thenReturn(result)
            ));
    });
}
~~~

The example uses an insert-if-absent operation backed by a unique constraint on the idempotency key to create a durable claim before calling the payment gateway. Afterward, the result is persisted in a separate local transaction. The payment gateway also receives the same key to recognize duplicate calls. Two concurrent requests could still both observe PENDING and both call the gateway; gateway-side idempotency or a lease/worker ownership mechanism is needed to prevent two charges.

A robust design typically:

- Generates a stable idempotency key at the command boundary.
- Places a unique constraint on the key in the owning service's database.
- Stores processing state and result to return on repeated requests.
- Passes the same key downstream if downstream supports idempotency.
- If downstream lacks idempotency support, uses a lease, lock, or worker claim so only one process executes the side effect at a time.
- Distinguishes a retry of the same command from a new business command.

Idempotency does not mean every repeated operation is simply ignored. Define key scope, retention window, and how to handle the same key arriving with a different payload.

## 11. Retrying at the Right Transaction Boundary

Retries are needed for transient errors like deadlocks, serialization failures, or temporary unavailability of external services. However, where retryWhen is placed determines the transaction scope recreated on retries.

If each attempt should get a fresh transaction, place retry outside the Publisher wrapped by TransactionalOperator:

~~~java
Mono<Order> attempt = transactionalOperator.transactional(
    orderRepository.findById(orderId)
        .flatMap(orderRepository::confirm)
);

Mono<Order> result = attempt.retryWhen(
    Retry.max(2)
        .filter(this::isTransientDatabaseError)
);
~~~

When the transaction fails, the operator terminates the attempt and rolls back. Retry re-subscribes to the wrapped Publisher, starting a fresh transaction lifecycle via the operator.

If retry is placed inside the wrapped work block, attempts can run within the same transaction depending on operator placement and transaction context. After a database error, the transaction may already be marked rollback-only or the connection may no longer be usable to proceed. Never keep querying inside a broken transaction just because onErrorResume or retry masked the error.

Only retry errors identified as transient. Never retry validation errors, authorization errors, or business rule violations as though they will resolve on their own. For operations that have already called an external service, retries must carry an idempotency key or status verification mechanism to avoid repeating side effects.

## 12. Error Recovery Can Cause a Transaction to Commit

An important detail: transaction operators normally commit when the inner Publisher completes normally. If an error is converted into a fallback value right inside the transaction boundary, the transaction manager may observe completion and commit earlier changes.

Example:

~~~java
Mono<Order> result = transactionalOperator.transactional(
    orderRepository.save(order)
        .flatMap(saved ->
            auditRepository.save(AuditRecord.forOrder(saved))
                .thenReturn(saved)
        )
        .onErrorResume(error -> Mono.just(order))
);
~~~

If saving the audit entry fails but onErrorResume turns the error into a normal value before the Publisher reaches TransactionalOperator, the operator may commit the order change. This is only appropriate if business logic genuinely accepts saving the order without an audit entry.

If audit is mandatory and errors must roll back, let the error escape the transaction:

~~~java
Mono<Order> result = transactionalOperator.transactional(
    orderRepository.save(order)
        .flatMap(saved ->
            auditRepository.save(AuditRecord.forOrder(saved))
                .thenReturn(saved)
        )
);
~~~

Then, if you need to convert the error into a response, handle it outside:

~~~java
Mono<OrderResult> response = result
    .map(OrderResult::success)
    .onErrorResume(error ->
        Mono.just(OrderResult.failure(error))
    );
~~~

This way, the transaction operator observes the error and gets to roll back before the response layer maps the error to data. If you must continue inside the same transaction after a recoverable error, thoroughly understand the transaction state and database/driver rollback-only marking rules; do not assume every error can be swallowed safely.

## 13. Cancellation and Transaction Lifetime

Reactive transactions are bound to subscriptions. When downstream cancels, cancellation propagates upstream and the transaction manager can roll back rather than commit. This often happens when an HTTP client disconnects, a timeout triggers, or an operator like `take` terminates early.

Therefore:

- Do not create detached subscriptions inside a transaction.
- Do not store a transactional Publisher and subscribe multiple times without understanding that each subscription can start a separate transaction.
- Keep transactions short; avoid waiting on external services.
- Configure timeouts aligned with the connection pool and database.
- Ensure sources and drivers support cancellation; some operations may take time to actually stop.
- Never treat client disconnect as proof that every non-database side effect was canceled.

If a transaction already sent an HTTP request to an external service and was then canceled, the database may roll back while the external service keeps processing. This is another reason to move cross-service side effects outside local transactions and manage them with Sagas/Outbox.

## 14. Isolation, Locks, and Concurrency in Pipelines

Transaction managers may let you choose isolation levels and timeouts, though exact support depends on the database and R2DBC driver. Do not assume every database supports the same isolation levels or enforces every setting identically.

When a transaction uses one R2DBC connection, be careful with parallel operations on the same connection:

~~~java
// Avoid defaulting to concurrent queries on the same transaction connection.
Mono<Tuple2<Account, Ledger>> unsafeParallelWork =
    Mono.zip(
        accountRepository.findById(accountId),
        ledgerRepository.findLatest(accountId)
    );
~~~

Some drivers or connections do not support multiple concurrent statements on the same connection. Behavior can be an error, internal queuing, or driver-specific. When operations belong to the same transaction and share a connection, sequential chaining is clearer:

~~~java
Mono<AccountSnapshot> snapshot =
    accountRepository.findById(accountId)
        .flatMap(account ->
            ledgerRepository.findLatest(accountId)
                .map(ledger -> new AccountSnapshot(account, ledger))
        )
        .as(transactionalOperator::transactional);
~~~

If two queries are genuinely independent and must run in parallel, consider reading under separate transactions/connections or designing a combined query. Once connections are separated, however, they no longer automatically share the same ACID transaction.

Minimize lock hold durations, add appropriate indexes, and choose isolation according to business invariants. Never lower isolation just to boost throughput if doing so permits lost updates, dirty reads, or invariant violations.

## 15. Testing Transactions and Cross-Service Workflows

Transaction tests must verify both emitted results and database state after completion or error. StepVerifier controls subscriptions and signals; integration tests against a real database or container confirm driver and transaction manager commit/rollback behavior.

Example structure for testing a unit of work:

~~~java
@Test
void rollsBackWhenAuditFails() {
    Mono<Order> work = orderService.updateOrderAndAudit(order);

    StepVerifier.create(work)
        .expectError(AuditWriteException.class)
        .verify();

    StepVerifier.create(orderRepository.findById(order.id()))
        .verifyComplete();
}
~~~

The test assumes the database is arranged so the audit insert fails and checks that the order is no longer persisted. If repositories use different datasources or transaction managers, they may not roll back together; that is precisely the boundary to verify.

Scenarios to test:

- All operations within the same datasource commit on success.
- An error in one operation inside the transaction rolls back prior changes.
- Errors handled outside the transaction do not cause unintended commits.
- Cancellation before transaction completion triggers cleanup/rollback per configuration.
- Two independent datasources can enter a state where one succeeds and the other fails.
- Outbox records and business data commit or roll back together.
- Consumers handle duplicate events without producing duplicate side effects.
- Sagas run compensations when a later step fails.
- Retries repeat only transient errors and create fresh transactions when needed.

For Outbox and Sagas, also test crash windows: the publisher sends an event but has not marked it sent yet; the consumer finishes processing but the acknowledgment is lost; compensation fails and requires retries. These scenarios determine workflow reliability in production.

## 16. Checklist for Defining Transaction Boundaries

Before deploying a pipeline spanning multiple data sources or services, answer:

1. Which operations must commit or roll back together?
2. Do they share the same database, connection factory, and transaction manager?
3. Are there HTTP calls, message broker operations, or external side effects inside the transaction?
4. Can the transaction be prolonged by network I/O or an unbounded Publisher?
5. When one service fails after another already committed, what is the compensating action?
6. Is an Outbox needed so events are not lost between database and broker?
7. Are retries safe thanks to idempotency keys or unique constraints?
8. Are errors recovered inside or outside the transaction boundary?
9. Where can cancellation occur and which resources need cleanup?
10. Do tests verify persisted state after commit, rollback, and crash/retry?

In reactive Java applications, TransactionalOperator and reactive `@Transactional` protect operations belonging to the same transaction manager and resource. When business workflows span multiple databases or services, Mono.zip, Mono.when, or a chain of flatMap calls only coordinates asynchronous outcomes; they do not create distributed atomic commits. Bounding local transactions, keeping transactions short, using Outbox and Sagas, and designing idempotency alongside controlled retries help systems maintain consistency without assuming every service sits in a single transaction.
