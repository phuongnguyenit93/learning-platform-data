# Transaction Boundaries Tied to Subscription and Context

In a reactive application, calling a method that returns a Mono or Flux usually only constructs a description of work. Actual execution begins when a subscriber subscribes. Therefore, transaction boundaries must align with the lifecycle of the consumed Publisher: the transaction opens when the pipeline is subscribed to, stays active during processing, and ends according to the signal observed by the transaction boundary.

A reactive transaction also needs to carry context across asynchronous steps. Reactor does not rely on all operations running on the same thread; a pipeline can switch schedulers yet still must use the right connection and transaction. Spring manages this through Reactor Context and reactive transaction managers. Understanding the relationship between subscription, context, and transactions helps avoid bugs like queries running outside transactions, premature commits, unexpected rollbacks, or holding connections too long.

This lesson belongs to the **Data and Transactions** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; the material below applies Mono, Flux, operators, schedulers, error handling, and Java pipeline testing to defining transaction boundaries.

The examples use Project Reactor and Spring reactive transaction support, especially with R2DBC. Names like orderRepository, inventoryRepository, and Order represent application components; add corresponding imports, domain types, and configurations when applying them in a project.

## Learning Objectives

After this lesson, you will be able to:

- Explain why creating a Publisher does not open a transaction and how subscription triggers work.
- Bind a chain of database operations to the same boundary using TransactionalOperator or @Transactional.
- Describe the role of Reactor Context in propagating transactions across asynchronous steps and scheduler switches.
- Distinguish complete, error, and cancel at the transaction boundary.
- Predict the impact of retry, fallback, take, share, and multiple subscriptions on transactions.
- Keep transactions short, manage connections properly, and avoid mixing non-database I/O into transactions unnecessarily.
- Test commit, rollback, and cancellation using StepVerifier and an integrated database.

## 1. Publishers Are Created First, Transactions Start on Subscribe

Mono and Flux are typically lazy. When calling a repository method, the application receives a Publisher describing the operation to perform. Until there is a subscription, reactive operations usually have not run yet:

~~~java
Mono<Order> pending =
    orderRepository.findById(orderId);
~~~

The line above creates a Publisher. With standard Spring Data reactive repositories, the query executes when the Publisher is subscribed to. When wrapping a Publisher in a reactive transaction boundary, the transaction manager also begins work upon that subscription.

~~~java
Mono<Order> transactionalOrder =
    transactionalOperator.transactional(
        orderRepository.findById(orderId)
    );
~~~

TransactionalOperator wraps the Publisher and coordinates the transaction when a subscriber arrives. When the Publisher terminates, the transaction manager decides whether to commit or roll back based on the outcome and terminal signal.

This differs from an imperative transaction, which usually opens immediately when the method is called and binds to the current thread. In reactive code, a method can return a Publisher before the database operation starts; a subscriber may subscribe later, on another thread.

### Each Subscription Has Its Own Transaction Lifecycle

A cold Publisher wrapped with transactional typically creates a separate transaction per subscription:

~~~java
Mono<Order> order =
    transactionalOperator.transactional(
        orderRepository.findById(orderId)
    );

order.subscribe();
order.subscribe();
~~~

Two independent subscriptions can execute two queries and have two separate transactions. If business logic requires executing only once, design result sharing at an appropriate layer; do not accidentally subscribe multiple times just to retrieve the same result.

Also be cautious with share or cache. They alter the number of upstream subscriptions and can cause multiple subscribers to observe the same execution. The transaction then binds to the shared upstream subscription rather than giving each downstream subscriber an independent transaction. Decide explicitly whether each consumer needs its own transaction or whether a single execution should be shared.

## 2. TransactionalOperator: Defining Boundaries by Publisher

TransactionalOperator is the explicit way to wrap a Publisher in a reactive transaction. It is typically created from a ReactiveTransactionManager:

~~~java
@Bean
ReactiveTransactionManager transactionManager(
        ConnectionFactory connectionFactory) {
    return new R2dbcTransactionManager(connectionFactory);
}

@Bean
TransactionalOperator transactionalOperator(
        ReactiveTransactionManager transactionManager) {
    return TransactionalOperator.create(transactionManager);
}
~~~

The example uses R2dbcTransactionManager. The transaction manager and participating repositories/DatabaseClient must use the same ConnectionFactory so Spring can bind the transactional connection into the Reactor Context.

### Grouping Multiple Operations into One Transaction

Suppose creating an order needs to save the order and decrement inventory. Both operations must succeed or roll back together:

~~~java
Mono<Order> createOrder(CreateOrder command) {
    Mono<Order> work =
        orderRepository.insert(command.toOrder())
            .flatMap(saved ->
                inventoryRepository.decrease(
                    saved.productId(),
                    saved.quantity()
                ).thenReturn(saved)
            );

    return transactionalOperator.transactional(work);
}
~~~

The pipeline has two sequential database steps:

1. insert creates the order and emits the saved object.
2. decrease updates inventory; thenReturn emits the order only after the update completes.

TransactionalOperator wraps the entire chain. If insert succeeds but decrease emits an error, the transaction manager rolls back the insert changes as well, provided both repositories participate in the same transaction manager and reactive connection mechanism.

Do not call subscribe inside createOrder. The method should return the Publisher so the caller decides when to subscribe. If you subscribe internally, the operation may run outside the boundary the caller expects, errors will not propagate to the proper subscriber, and request cancellation can no longer control that work.

### Using execute When TransactionStatus Is Needed

TransactionalOperator can also take a callback via execute:

~~~java
Flux<Order> createdOrders =
    transactionalOperator.execute(status ->
        orderRepository.insertAll(commands)
            .concatMap(saved ->
                inventoryRepository.decrease(
                    saved.productId(),
                    saved.quantity()
                ).thenReturn(saved)
            )
    );
~~~

The callback returns a Publisher. Everything returned from the callback belongs to the transaction created by the operator. TransactionStatus can be used for supported transaction control operations, though you should not mark rollback-only arbitrarily without understanding propagation and how the transaction manager handles it.

execute returns Flux<T>, even if the callback emits only one element or none. If an external API expects a Mono, you can use singleOrEmpty or equivalent operators, provided you explicitly define how multiple results should be handled.

## 3. Reactor Context Carries Transactions Across Asynchronous Steps

A reactive transaction cannot rely on ThreadLocal like traditional imperative transaction management. A pipeline can start on one thread, switch to another scheduler, and then continue querying the database. The current thread changes, yet the transaction must still be recognized correctly.

Spring reactive transaction support binds resources and transaction state to the subscriber's Reactor Context. As Reactor operators forward signals through the pipeline, the context travels with the subscription without depending on a specific thread.

~~~java
Mono<Order> order =
    transactionalOperator.transactional(
        orderRepository.findById(orderId)
            .publishOn(Schedulers.parallel())
            .flatMap(saved ->
                orderRepository.findById(saved.id())
            )
    );
~~~

The example illustrates that publishOn can move subsequent processing to another scheduler while preserving the transaction context. However, database queries typically do not need to switch to parallel just to continue reactive I/O; let the driver coordinate non-blocking I/O and only switch schedulers when there is genuine CPU or blocking work to isolate.

### Context vs. ThreadLocal

| Characteristic | ThreadLocal | Reactor Context |
|---|---|---|
| Scope | Current thread | Subscription |
| When switching schedulers | Values do not automatically follow to the new thread | Context travels with the reactive chain |
| Fit | Some imperative thread-bound APIs | Metadata and resources bound to the subscriber |
| Spring reactive transactions | Not the underlying mechanism | Used to bind transactional resources |

Do not store transaction connections in a ThreadLocal and access them from reactive callbacks. Also do not acquire a new connection directly from ConnectionFactory in the middle of a Spring-managed transaction; that operation may bypass the connection bound to the transaction context.

Use DatabaseClient, Spring Data R2DBC, or ConnectionFactoryUtils following Spring's management mechanism so operations participate in the same transaction.

### ContextWrite Does Not Open a Transaction by Itself

Reactor Context can carry application metadata:

~~~java
Mono<Order> order =
    orderRepository.findById(orderId)
        .contextWrite(context ->
            context.put("requestId", requestId)
        );
~~~

contextWrite updates the subscription context. It does not create a transaction by itself. A transaction opens only when the Publisher is wrapped by a transaction manager or executed within an appropriately annotated reactive `@Transactional` method.

When combining metadata and transactions, let the transaction manager control its internal context keys. Do not overwrite or delete keys that do not belong to the application.

## 4. @Transactional on Methods Returning Mono or Flux

Spring supports @Transactional on methods returning a reactive Publisher when a matching ReactiveTransactionManager is configured. Example:

~~~java
@Service
class OrderService {
    private final OrderRepository orderRepository;
    private final InventoryRepository inventoryRepository;

    @Transactional
    public Mono<Order> createOrder(CreateOrder command) {
        return orderRepository.insert(command.toOrder())
            .flatMap(saved ->
                inventoryRepository.decrease(
                    saved.productId(),
                    saved.quantity()
                ).thenReturn(saved)
            );
    }
}
~~~

When the method is called through a Spring proxy, the transaction boundary is applied to the returned Publisher. With reactive return types, transaction execution ties to subscription and the Publisher's termination signals.

Conditions to uphold:

- The method must be invoked through Spring's configured proxy or interception mechanism. Self-invocation within the same bean can bypass the proxy and thus fail to apply the transaction annotation as expected.
- A ReactiveTransactionManager must be configured, such as R2dbcTransactionManager for R2DBC.
- Participating operations must use the corresponding reactive infrastructure and ConnectionFactory.
- Do not call block or subscribe inside the transactional method.
- Do not mix an imperative transaction manager with a reactive Publisher assuming the transaction context propagates across both models.

Use @Transactional when the transaction boundary belongs naturally to a service method. Use TransactionalOperator when you need an explicit boundary inside a pipeline, want to wrap a specific Publisher segment, or need finer placement control.

## 5. Complete, Error, and Cancel at the Transaction Boundary

The transaction manager needs to know how the Publisher ends to decide the transaction state. The three main termination paths carry different meanings:

| Signal at Boundary | Typical Expected Transaction Behavior |
|---|---|
| Normal completion | Commit |
| Error | Rollback |
| Subscriber cancel | Rollback and release resources |

Detailed behavior still depends on the transaction manager, rollback rule configuration, and how inner operators propagate signals. Therefore, test with the real driver and manager, especially for cancellation.

### Errors Must Reach the Transaction Boundary

If a database operation emits an error and the error passes through TransactionalOperator, the transaction manager can roll back:

~~~java
Mono<Order> result =
    transactionalOperator.transactional(
        orderRepository.insert(order)
            .flatMap(saved ->
                inventoryRepository.decrease(
                    saved.productId(),
                    saved.quantity()
                ).thenReturn(saved)
            )
    );
~~~

If decrease fails, the error propagates outside the operator after the transaction rolls back. Callers can handle the error outside the transaction boundary.

### Placement of onErrorResume Changes Transaction Outcomes

These two pipelines are not equivalent:

~~~java
Mono<Order> handledInside =
    transactionalOperator.transactional(
        orderRepository.insert(order)
            .flatMap(saved -> failIfInventoryUnavailable(saved))
            .onErrorResume(error -> Mono.just(order))
    );

Mono<Order> handledOutside =
    transactionalOperator.transactional(
        orderRepository.insert(order)
            .flatMap(saved -> failIfInventoryUnavailable(saved))
    ).onErrorResume(error -> Mono.just(order));
~~~

In handledInside, onErrorResume turns the error into a normal result before the error reaches the transaction boundary. The transaction manager may observe completion and commit earlier changes, unless the transaction was already marked rollback-only or the database itself failed the transaction.

In handledOutside, the error passes through TransactionalOperator first. The operator gets the chance to roll back; only afterward does the fallback produce a substitute result for the caller.

If a fallback is solely meant to return a friendly error response, place it outside the transaction boundary so business errors still trigger rollback. If you intentionally handle an error inside a transaction and continue, decide explicitly on rollback-only status and the validity of changes already made.

### Cancellation and the take Operator

Subscriber cancellation outside TransactionalOperator causes the operator to receive cancel and perform cleanup/rollback according to the transaction manager. However, not every upstream cancellation means the transaction boundary receives cancel.

Example:

~~~java
Mono<List<Order>> firstOrders =
    transactionalOperator.transactional(
        orderRepository.findAll()
            .take(10)
            .collectList()
    );
~~~

take(10) cancels the upstream subscription after ten elements, but take itself emits complete down to collectList. TransactionalOperator may observe normal completion and commit the completed work. This may be the intended behavior if business logic deliberately processes the first ten orders; it is not a rollback just because take canceled upstream.

Conversely, if the final subscriber cancels the subscription of a Publisher wrapped by TransactionalOperator, the transaction boundary receives cancel. Distinguish internal cancellation from early-terminating operators from subscriber cancellation outside the boundary.

## 6. Retries Must Sit on the Right Side of the Transaction Boundary

Retry re-subscribes to a Publisher. Retry placement determines whether each attempt gets a new transaction or re-runs inside the same transaction.

~~~java
Mono<Order> retryWithNewTransaction =
    transactionalOperator.transactional(
        createOrderWork(command)
    ).retryWhen(
        Retry.max(2)
            .filter(this::isTransientFailure)
    );
~~~

retryWhen sits outside TransactionalOperator. When an attempt errors, the transaction boundary ends that attempt; retry re-subscribes to the wrapped Publisher and starts a new transaction execution. This is usually the right choice for transient database errors, provided the operation is idempotent or protected against duplicate writes.

~~~java
Mono<Order> retryInsideTransaction =
    transactionalOperator.transactional(
        createOrderWork(command)
            .retryWhen(
                Retry.max(2)
                    .filter(this::isTransientFailure)
            )
    );
~~~

In the second approach, retry sits inside the transaction. If a database error already marked the transaction rollback-only or rendered the connection unusable, retrying inside the same transaction may fail and the transaction will still roll back at the end.

Not every error should be retried. Only retry well-defined transient errors, cap retry attempts, and consider backoff. For write operations, use idempotency keys, unique constraints, or a reconciliation mechanism so retries do not create duplicate transactions.

## 7. Transaction Boundaries Should Not Stretch Across Unbounded Streams

A transaction typically holds a connection, snapshot, or locks throughout its lifetime. Wrapping a long-lived Flux or a non-completing source can hold resources for a very long time:

~~~java
Flux<Event> events =
    transactionalOperator.transactional(
        eventRepository.streamAllChanges()
    );
~~~

If the stream does not complete, the transaction may never commit and the connection remains pinned. For unbounded sources, this is usually an inappropriate boundary.

If data must be aggregated or written in batches, create a separate transaction for each bounded batch:

~~~java
Flux<WriteResult> writes =
    eventSource
        .bufferTimeout(200, Duration.ofSeconds(1))
        .concatMap(batch ->
            transactionalOperator.transactional(
                repository.saveBatch(batch)
            )
        );
~~~

Each batch has its own transaction. When a batch saves successfully, the transaction commits before the pipeline moves to the next batch. If a batch errors, that batch's transaction rolls back; whether to continue or stop must be decided at the application layer.

Batch design does not make the entire source atomic. If the third batch fails after the first two committed, the first two remain persisted. Choose transaction scope according to business requirements: a single small operation, a batch, an order, or a bounded session.

## 8. Do Not Mix External Operations into Atomic Expectations

A database transaction only controls resources participating in the same transaction manager. It does not automatically roll back an email already sent, an HTTP request that succeeded, or a message published to a broker outside the transaction.

Example:

~~~java
Mono<Order> unsafeWorkflow =
    transactionalOperator.transactional(
        orderRepository.insert(order)
            .flatMap(saved ->
                emailClient.sendConfirmation(saved)
                    .thenReturn(saved)
            )
    );
~~~

If the email sends successfully but a subsequent database step fails, the database can roll back while the email cannot be recalled. Transactions do not turn two independent systems into a distributed transaction.

For events that must be emitted alongside database changes, consider the transactional outbox:

1. In the same database transaction, write the order and an outbox record.
2. Commit both changes.
3. A separate worker reads the outbox and sends the message/email.
4. Mark the outbox record as processed idempotently.
5. Retry sending if the broker or target service experiences transient failures.

This approach does not make message delivery strictly exactly-once; it creates a retryable and reconcilable flow, typically achieving at-least-once delivery with idempotent consumers.

Also avoid calling slow HTTP APIs inside a transaction unless necessary. Prolonged transactions keep connections held during network waits and can increase lock durations. Only keep operations needing database-level atomicity inside the transaction.

## 9. Multiple Concurrent Operations Within the Same Transaction

flatMap allows multiple inner Publishers to execute concurrently. That does not guarantee the database driver can execute concurrent operations over the same connection or transaction.

~~~java
Mono<Void> work =
    Flux.fromIterable(commands)
        .flatMap(repository::save, 8)
        .then();
~~~

If all commands need the same transaction and repositories share a connection bound in Reactor Context, concurrent execution may be incompatible with driver capabilities or produce unpredictable update ordering.

When operations depend on each other or require explicit ordering, use concatMap:

~~~java
Mono<Void> work =
    Flux.fromIterable(commands)
        .concatMap(repository::save)
        .then();
~~~

concatMap subscribes to and waits for each inner Publisher in order. This is usually easier to reason about for write operations sharing one transaction.

If parallelization is desired, check the driver, transaction manager, and isolation requirements. You can split independent tasks into separate transactions, though they will no longer share a single atomic transaction for the whole group. Do not increase concurrency solely because the APIs return Mono.

## 10. Isolation, Propagation, and Connection Ownership

Reactive transactions still follow familiar transaction concepts like isolation, propagation, timeout, and rollback rules, while context propagation happens via Reactor Context.

Key distinctions:

- **Isolation:** determines visibility of concurrent changes depending on database and driver capabilities.
- **Propagation:** determines how an operation joins an existing transaction, creates a new one, or behaves when none exists.
- **Timeout:** limits how long a transaction is allowed to live per manager configuration.
- **Rollback rules:** determine which errors roll back a transaction in annotation/configuration models.
- **Connection ownership:** the connection belongs to the transaction manager within the transaction scope; the application does not close that connection mid-pipeline.

Do not open a new connection directly via driver APIs expecting it to join a Spring-created transaction automatically. Use Spring Data R2DBC or DatabaseClient configured with the same ConnectionFactory, or use ConnectionFactoryUtils to obtain the context-bound connection according to Spring APIs.

Across multiple databases or multiple ConnectionFactories, a single TransactionalOperator does not automatically create an atomic transaction across systems. Identify which resources are managed by that transaction manager and choose an appropriate coordination pattern if business logic spans multiple systems.

## 11. Testing Commit and Rollback with StepVerifier

Unit tests with mocks can confirm a pipeline invokes the expected repositories, but cannot prove a real database committed or rolled back. For transaction boundaries, write integration tests using the target database and reactive transaction manager.

### Testing Commit

~~~java
StepVerifier.create(orderService.createOrder(command))
    .assertNext(saved -> assertEquals(command.orderId(), saved.id()))
    .verifyComplete();
~~~

After the Publisher completes, query using an independent transaction or connection to verify the record exists. Ensure the verification query does not participate in the transaction under test.

### Testing Rollback When a Later Step Fails

~~~java
Mono<Void> work =
    databaseClient.sql("""
        INSERT INTO orders(id, status)
        VALUES (:id, 'NEW')
        """)
        .bind("id", orderId)
        .fetch()
        .rowsUpdated()
        .then(Mono.error(
            new IllegalStateException("inventory update failed")
        ));

StepVerifier.create(
        transactionalOperator.transactional(work)
    )
    .expectErrorMessage("inventory update failed")
    .verify();
~~~

After the test receives the error, use an independent query to confirm the orders row with orderId does not exist. Tests must run on a database supporting real transactions; mocking a repository cannot verify rollback at the storage layer.

### Testing Cancellation

You can create a Publisher that never completes after making a change inside a transaction:

~~~java
Mono<Void> work =
    databaseClient.sql("""
        INSERT INTO audit_log(id, message)
        VALUES (:id, 'pending')
        """)
        .bind("id", auditId)
        .fetch()
        .rowsUpdated()
        .then(Mono.never());

StepVerifier.create(
        transactionalOperator.transactional(work)
    )
    .thenAwait(Duration.ofMillis(100))
    .thenCancel()
    .verify();
~~~

After cancellation, query via an independent connection to verify the change was not committed and resources were returned. In real integration tests, do not rely on an arbitrary delay to know whether the statement has executed; use synchronization signals, latches, or hooks confirming the insert completed before calling thenCancel.

### Testing Context Across Schedulers

If a pipeline uses publishOn or subscribeOn, verify that operations still join the same transaction by checking database commit/rollback. Do not check only thread names. Reactive transactions rely on subscriber context; thread changes do not break the transaction as long as operations remain in the same reactive chain.

## 12. Common Design Mistakes

**Opening transactions when creating a Publisher.** Publishers are typically lazy; transactions begin on subscribe. Do not infer when database operations run from when the method is called.

**Calling subscribe inside a transactional service.** This detaches work from the subscription managed by the transaction boundary. Return the Publisher to the caller.

**Using ThreadLocal to locate transactions.** Threads can change between steps. Use Spring reactive transaction support and Reactor Context.

**Swallowing errors inside a transaction.** onErrorResume placed inside the boundary can turn an error into completion and cause the transaction to commit. Place fallbacks outside the boundary if the error must trigger rollback.

**Retrying inside a broken transaction.** Database errors can mark a transaction rollback-only. Place retries outside the boundary so each attempt gets a fresh transaction when required.

**Using take and assuming the transaction rolls back.** take may cancel upstream while emitting complete down to the transaction boundary. Analyze what signal the boundary actually receives.

**Wrapping an unbounded Flux in a transaction.** Transactions and connections can be held indefinitely. Break work into bounded scopes such as batches.

**Using concurrent flatMap in the same transaction without checking the driver.** Ordering and concurrent connection support vary. Prefer concatMap when write steps depend on one another.

**Expecting database transactions to roll back emails or HTTP calls.** External systems do not participate in that transaction. Use outbox or saga/compensation when coordination is required.

**Manually closing connections owned by the transaction manager.** Closing at the wrong time breaks remaining operations. Let the transaction manager own connections within the transaction scope.

## 13. Workflow for Defining Transaction Boundaries

Before wrapping a pipeline, answer:

1. **Which business unit must be atomic?** A single operation, an order, a batch, or a session?
2. **When does the Publisher start?** Identify which subscription actually triggers work.
3. **Which operations share the same database and transaction manager?** Verify ConnectionFactory and repositories/clients.
4. **Is context preserved across the pipeline?** Avoid manual subscribe, block, or bridging to imperative callbacks outside the chain.
5. **What signal reaches the transaction boundary?** Complete, error, or cancel; check operators like take and onErrorResume too.
6. **Where does retry sit?** If each attempt needs a fresh transaction, place retry outside the transactional wrapper.
7. **How long does the transaction stay open?** Avoid unbounded Fluxes and unnecessary non-database I/O.
8. **Are there non-database operations?** Separate email, HTTP, and message publishing using outbox or compensation.
9. **Does the driver support concurrency inside a transaction?** Choose concatMap or a suitable strategy.
10. **Has it been verified against a real database?** Test commit, rollback, cancel, connection cleanup, and context across scheduler switches.

A good transaction boundary is short, has a clear owner, and terminates with predictable signals. Do not open broad transactions simply because multiple steps appear in the same method.

## 14. Practice Exercise

An order creation endpoint must perform three database changes: insert the order, decrement inventory, and record status history. After committing, the system must publish an ORDER_CREATED event to a message broker. Clients may disconnect while the request is running.

Design the boundaries and answer:

1. Which three database operations must sit in the same transaction to preserve invariants?
2. Where should TransactionalOperator or @Transactional be placed to encompass the Publishers?
3. Why shouldn't subscribe be called inside the service method?
4. If inventory decrement emits an error, how must the transaction terminate?
5. If onErrorResume sits inside the transaction and replaces the error with a default value, what can happen regarding commit?
6. If retrying a transient error, should retry be placed inside or outside the transactional wrapper so each attempt gets a fresh transaction?
7. If the client cancels, how do you distinguish cancellation outside the boundary from take terminating early inside the pipeline?
8. Why shouldn't the broker message be sent before the database transaction commits?
9. Use an outbox to ensure the event can be re-sent after commit.
10. Write StepVerifier integration tests for commit, rollback on inventory decrement failure, and mid-flight cancellation.

The exercise should be tested against the project's real reactive database. A mock can verify method invocation order, but only integration tests verify transaction context, connection binding, and database-level rollback.

## Conclusion

Reactive transaction boundaries are tied to subscription and Reactor Context. TransactionalOperator or @Transactional coordinates opening, committing, rolling back, and releasing resources along the Publisher lifecycle. Context allows transactions to cross asynchronous steps and scheduler switches without relying on ThreadLocal. The placement of onErrorResume, retry, take, and share can change the signals observed by the transaction boundary. Keep transactions short, ensure database operations share the same transaction manager, separate external side effects with an outbox when needed, and verify commit, rollback, and cancellation via integration tests.
