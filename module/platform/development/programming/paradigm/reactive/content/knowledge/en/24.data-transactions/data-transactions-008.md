# Avoiding Unintended Multiple Transactions from Repeated Subscriptions

In the **Data and Transactions** chapter, this lesson explains why subscribing to a reactive publisher multiple times can cause the same business operation to run repeatedly and open multiple transactions. This phenomenon commonly occurs when a service calls `subscribe()` inside a pipeline, multiple components subscribe to the same publisher, or a retry operator re-subscribes to the source.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guides: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." For reactive transactions, it is essential to understand that transactions bind to subscriptions and Reactor Context. Each independent subscription can trigger a separate business execution and a separate transaction.

## 1. Why Can Repeated Subscriptions Open Multiple Transactions?

Publishers from reactive repositories are typically cold sources (*cold publishers*). When a subscriber subscribes, the publisher starts executing work. A new subscription typically re-executes the query or write operation.

Example:

```java
Mono<Order> saveOrder =
    orderRepository.save(order)
        .as(transactionalOperator::transactional);

saveOrder.subscribe(order -> log.info("A: {}", order.id()));
saveOrder.subscribe(order -> log.info("B: {}", order.id()));
```

Two `subscribe()` calls create two independent subscriptions. With a publisher wrapped by `TransactionalOperator`, each subscription can initiate its own transaction, execute the save operation, and finish that transaction. If the operation creates an order, the system may create two records or trigger associated side effects twice.

Lifecycle diagram:

```mermaid
flowchart TD
    A["Publisher is assembled"] --> B{"Subscribers arrive"}
    B --> C["Subscription A"]
    B --> D["Subscription B"]
    C --> E["Transaction A"]
    D --> F["Transaction B"]
    E --> G["Save data / commit"]
    F --> H["Save data / commit"]
```

A publisher is a description of work that executes per subscription. Holding a publisher in a variable does not mean its result was computed once or that its transaction is shared automatically.

## 2. Reactive Transactions Start When Subscription Occurs

With Spring Reactive Transaction Management, a transaction is bound to publisher execution. When a subscriber subscribes to a publisher wrapped by a transaction operator or managed by reactive `@Transactional`, the transaction manager starts and associates transactional resources with the subscription's Reactor Context.

A typical transaction follows these steps:

1. A subscriber subscribes to the publisher.
2. The transaction manager begins the transaction and attaches resources such as a connection to the Context.
3. Repository operations within the same pipeline use that transactional resource.
4. When the pipeline completes normally, the transaction is committed.
5. When the pipeline emits an error or is canceled per transaction policy, the transaction manager performs rollback or cleanup accordingly.

Because transactions attach to subscriptions, two separate subscribers do not share one transaction merely because they subscribe to the same publisher variable.

This differs from the synchronous mindset of "calling a service method opens a transaction immediately." With reactive transactions, a method can return a publisher first; the transaction is actually managed when the publisher is subscribed to. Therefore, if the same publisher is subscribed to twice, transaction logic can run twice.

## 3. Let the Caller Manage Subscription

In a reactive service, generally return the publisher so the caller composes steps and decides when to subscribe. Avoid calling `subscribe()` inside the service.

Error-prone approach:

```java
public Mono<Order> createOrder(Order order) {
    Mono<Order> saved =
        orderRepository.save(order)
            .as(transactionalOperator::transactional);

    saved.subscribe(); // Creates an independent subscription
    return saved;      // Caller will subscribe a second time
}
```

If a controller or caller subscribes to the returned publisher, the save operation can execute a second time. The internal subscribe also creates a detached processing stream: its errors, cancellation, and results are no longer coordinated cleanly by the returned publisher.

Proper approach:

```java
public Mono<Order> createOrder(Order order) {
    return orderRepository.save(order)
        .as(transactionalOperator::transactional);
}
```

The controller or orchestration layer receives the publisher and lets WebFlux manage subscription:

```java
@PostMapping("/orders")
public Mono<OrderView> create(@RequestBody CreateOrderRequest request) {
    return orderService.createOrder(toOrder(request))
        .map(OrderView::from);
}
```

One subscription at the request boundary triggers one execution. The service does not spawn an extra subscription.

Do not call `block()`, `blockOptional()`, or `toFuture()` and spawn another consumption path inside a service just to extract an intermediate result in a pipeline. Terminal operations like `block()` also subscribe to the publisher; repeated calls can re-execute the source and transaction while losing non-blocking benefits.

## 4. Combine Multiple Steps Within One Transaction

If a business operation needs to save an order and write an audit record in the same transaction, chain the publishers with `flatMap`, `then`, or other composition operators and wrap the entire chain in the transaction operator.

```java
public Mono<Order> createOrder(Order order) {
    Mono<Order> work =
        orderRepository.save(order)
            .flatMap(saved ->
                auditRepository.save(
                    AuditRecord.orderCreated(saved.id())
                )
                .thenReturn(saved)
            );

    return work.as(transactionalOperator::transactional);
}
```

Within one subscription, the transaction operator encompasses all the work. If saving the audit record emits an error, the error propagates to the transaction boundary and the transaction can roll back saving the order as well, depending on the transaction manager and rollback configuration.

Do not split audit into a separate subscription:

```java
// Avoid: audit runs in its own independent subscription
return orderRepository.save(order)
    .doOnSuccess(saved ->
        auditRepository.save(AuditRecord.orderCreated(saved.id()))
            .subscribe()
    );
```

The audit subscription may not participate in the order-saving transaction, may run after the outer transaction ends, and has a separate error/cancellation lifecycle. Use `flatMap` to keep audit in the same pipeline and the same transaction context.

## 5. Multiple Consumers Needing the Same Result: Compose Before Subscribing

Sometimes a result is used for multiple steps, such as producing a response and feeding information to another step. If each step subscribes independently to the same publisher, the source work can run multiple times.

Approach prone to duplicate execution:

```java
Mono<Order> created = orderService.createOrder(command);

created.subscribe(this::sendNotification);
created.subscribe(this::updateMetrics);
```

If `created` is a cold publisher, two subscribers can trigger two executions of the business operation. Compose steps into the same pipeline when they belong to the same request and share the same result:

```java
Mono<OrderView> createAndPrepare(Order order) {
    return orderService.createOrder(order)
        .flatMap(saved ->
            notificationService.prepare(saved)
                .thenReturn(OrderView.from(saved))
        );
}
```

If notification is a side effect outside the database transaction, decide explicitly whether it runs before or after commit and how errors are handled. Not all I/O belongs inside a database transaction; long transactions hold connections and locks too long. Still, keep the work chained in the pipeline so errors and cancellation remain managed.

When multiple consumers genuinely need to observe the same execution, consider sharing or caching the publisher. However, sharing operators change lifecycle and data semantics; they are not a default bandage for accidental duplicate subscriptions.

## 6. Distinguishing share, cache, and Transactions

Sharing publishers can reduce upstream executions, though you must choose based on data semantics:

- `share()` shares a single upstream subscription among subscribers joining during the connection lifecycle. Late subscribers do not automatically receive full history.
- `cache()` caches emitted signals so later subscribers receive the result without re-running the source while the cache remains valid. It can cache completion or errors depending on overloads and policies.
- `publish().refCount(...)` or multicast variants let you control subscriber thresholds and connection lifecycles.

Example caching a read result:

```java
Mono<ProductCatalog> catalog =
    catalogRepository.loadCurrentCatalog()
        .cache();
```

Multiple subscribers can receive the cached result without re-querying the source after the initial load. However, caching can retain stale data, retain errors, and bypass later subscribers' distinct contexts. If results depend on tenant, permissions, or user data, using a shared cache without proper partitioning keys can leak data across requests.

In particular, never mechanically apply `cache()` to prevent multiple transactions. If business logic requires each request to have its own transaction, caching the result alters that behavior. If a single write should be shared across multiple consumers, define the operation's owner, result lifetime, and error policy before picking a sharing mechanism.

## 7. Retry and Repeat Can Also Create New Subscriptions

The `retry` and `retryWhen` operators re-subscribe upstream upon errors according to a policy. `repeat` can re-subscribe after the source completes. If upstream contains a transaction boundary, operator placement determines the scope at which transactions are recreated.

Example with retry outside the transaction wrapper:

```java
Mono<Order> retryWithNewTransactionPerAttempt =
    orderRepository.save(order)
        .as(transactionalOperator::transactional)
        .retryWhen(Retry.max(2));
```

When an error causes `retryWhen` to re-subscribe to the upstream publisher, the new subscription crosses the transaction wrapper and can start a fresh transaction for the next attempt. With two retries, there are up to three executions including the initial attempt.

If retry is placed inside the transaction boundary:

```java
Mono<Order> retryInsideOneTransaction =
    orderRepository.save(order)
        .retryWhen(Retry.max(2))
        .as(transactionalOperator::transactional);
```

The transaction wraps the retry chain. Attempts run inside the same transaction scope; if a database error already rendered the transaction unable to continue or marked it rollback-only, subsequent attempts may fail immediately or behave unexpectedly. Choose the boundary based on error type, transaction manager, and consistency requirements.

For write operations, retries also risk repeating side effects if the first attempt succeeded in an external system while the response was lost. Use idempotency keys or deduplication at the business boundary. Never assume a database rollback undoes emails, HTTP requests, or messages already sent to other systems.

## 8. Reactive @Transactional Also Depends on Subscription

Spring supports declarative reactive transactions with `@Transactional` on methods returning a publisher, paired with a matching reactive transaction manager.

```java
@Service
public class OrderService {

    @Transactional
    public Mono<Order> create(Order order) {
        return orderRepository.save(order)
            .flatMap(saved ->
                auditRepository.save(
                    AuditRecord.orderCreated(saved.id())
                )
                .thenReturn(saved)
            );
    }
}
```

When a Spring proxy intercepts the call and the returned publisher is subscribed to, the reactive transaction is applied via the transaction manager. If the returned publisher is subscribed to multiple times, each subscription can trigger a corresponding execution and transaction.

Do not call `subscribe()` inside a `@Transactional` method:

```java
@Transactional
public Mono<Order> createIncorrectly(Order order) {
    Mono<Order> saved = orderRepository.save(order);
    saved.subscribe(); // Creates a subscription detached from the transaction boundary
    return saved;
}
```

The manually created subscription does not necessarily join the returned publisher's transaction. It has its own Context and lifecycle. Return the publisher intact and let the outer layer manage subscription.

If combining `@Transactional` with `TransactionalOperator`, or nesting transactional service calls, clarify the transaction manager and propagation. With the default `REQUIRED` propagation, operations sharing the same reactive transaction context generally join the current transaction; `REQUIRES_NEW` requests an independent transaction. Do not stack multiple boundaries just to "be sure" a transaction exists without understanding propagation.

## 9. Reactor Context Holds Transactional Resources per Subscription

Reactive transactions do not rely on a single thread holding a connection throughout execution. Spring binds transactional resources into Reactor Context so related reactive operations can locate those resources even across thread switches.

Therefore:

- Reactive repositories sharing the same transaction manager and Context can join the same transaction.
- Switching schedulers with `publishOn` does not automatically start a new transaction.
- Creating a new subscription via `subscribe()` creates a separate Context and does not automatically inherit the parent pipeline's transaction.
- Self-subscribing inside callbacks breaks transaction, error, and cancellation coordination.

A valid pipeline keeps related database operations inside the same publisher chain:

```java
Mono<Order> work =
    orderRepository.save(order)
        .flatMap(saved ->
            lineItemRepository.saveAll(saved.items())
                .then(auditRepository.save(
                    AuditRecord.orderCreated(saved.id())
                ))
                .thenReturn(saved)
        )
        .as(transactionalOperator::transactional);
```

If a step calls `subscribe()` on its own, it is no longer attached as a child step of the transactional publisher. Even if the callback runs at nearly the same time or on the same thread, that subscription remains an independent execution boundary.

## 10. Measuring and Testing How Many Times a Transaction Starts

To catch repeated subscriptions, tests need to observe how many times the source operation or transaction manager starts. Do not check only the final value, because two identical writes might still return a superficially valid result.

You can use a counter inside a test publisher to verify subscription count:

```java
AtomicInteger subscriptions = new AtomicInteger();

Mono<String> source =
    Mono.defer(() -> {
        subscriptions.incrementAndGet();
        return Mono.just("saved");
    });

StepVerifier.create(source)
    .expectNext("saved")
    .verifyComplete();

assertEquals(1, subscriptions.get());
```

If subscribed again, the counter increments further. For transaction integration, you can use a test transaction manager or an appropriate spy/mock to count calls to `getReactiveTransaction`, commit, and rollback. In integration tests, also verify the actual record count afterward.

Example testing a pipeline executes only once:

```java
AtomicInteger writes = new AtomicInteger();

Mono<String> writeOnce =
    Mono.defer(() -> {
        writes.incrementAndGet();
        return Mono.just("created");
    });

StepVerifier.create(
        writeOnce.flatMap(value -> Mono.just(value + "-view"))
    )
    .expectNext("created-view")
    .verifyComplete();

assertEquals(1, writes.get());
```

For retries, verify attempt counts and transaction counts relative to transaction boundary placement. For cancellation, verify that the transaction rolls back or cleans up per the transaction manager's contract when the subscriber cancels before completion.

## 11. Signs of Repeatedly Opened Transactions

In logs and metrics, you may observe:

- One request ID corresponding to multiple transaction begin/commit pairs even though the business operation only writes once.
- An insert or update statement appearing multiple times with identical data.
- Duplicate records created after a single request or a single retry.
- Multiple connections held in the connection pool by identical operations.
- A service calling `subscribe()` or `block()` while still returning a publisher.
- One publisher passed to multiple terminal operations such as `subscribe`, `block`, or `toFuture`.
- Retries wrapping a transaction boundary unintentionally or lacking idempotency.

Attach trace IDs, request IDs, and transaction correlation to logs to link transactions with subscriptions and requests. Never use thread names as transaction identifiers because reactive pipelines can switch threads while staying in the same transaction context.

## 12. Common Mistakes

- **Subscribing to the same publisher multiple times.** Cold publishers can re-run queries/writes and open a new transaction per subscription.
- **Self-subscribing inside a service.** Extra subscriptions have separate Context, errors, and cancellation; return the publisher to the caller.
- **Using `block()` to grab intermediate results in a pipeline.** This is a subscription and can trigger duplicate operations/transactions.
- **Splitting one business operation into multiple unintended subscriptions.** Use `flatMap`, `then`, `zipWhen`, or suitable operators to chain steps.
- **Using cache to hide repeated subscriptions.** Caching alters semantics and can retain stale data or Context-dependent results.
- **Ignoring retry placement.** Retries can open a new transaction per attempt or run attempts inside one transaction, depending on boundaries.
- **Assuming rollback undoes external systems.** Emails, HTTP calls, and sent messages are normally not undone by database transactions.
- **Stacking unnecessary transaction boundaries.** Check propagation and transaction managers before adding extra boundaries.
- **Checking only return values.** Count subscriptions, transaction begin/commit/rollback calls, and actual database writes.

## 13. Practice Exercise

An order creation endpoint must save the order, save line items, and write an audit entry. Afterward, another step sends a notification. The development team notices that occasionally two identical orders appear even though the client sent only one request.

Review the design and answer:

1. Does any service call `subscribe()` or `block()` inside a method returning `Mono`?
2. Is the order-creation publisher being subscribed to by two independent branches?
3. How can saving the order, line items, and audit be chained inside the same transaction using `flatMap`/`then`?
4. Should notification run before or after commit? How do you avoid sending duplicate notifications on retry?
5. If using `retryWhen`, should retry be placed inside or outside the transaction boundary given the error policy?
6. How can an idempotency key prevent a repeated request from creating two orders?
7. What test can count subscriptions, transaction begins/commits, and created records?

Rewrite the service to return a single publisher, keep atomic database operations in one transaction, and let WebFlux manage subscription at the request boundary. Then use integration tests simulating retries, cancellation, and repeated requests to verify transaction counts and data outcomes match the business contract.

When working with reactive transactions, always treat a subscription as an execution with its own lifecycle. Keep one business operation inside one clearly managed publisher chain, define the transaction boundary explicitly, and only use sharing mechanisms when you genuinely want multiple consumers to observe the same result.
