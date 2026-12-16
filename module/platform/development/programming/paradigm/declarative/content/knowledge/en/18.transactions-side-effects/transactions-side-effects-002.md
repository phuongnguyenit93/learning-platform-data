# Evaluation Timing Can Change the Meaning of Side Effects

In declarative programming, we often describe a computation, query, data stream, or desired state and let the engine evaluate that description. However, a description is not always executed immediately where it is created. It may be evaluated eagerly, deferred until demanded, executed multiple times, run in parallel, or published only after a transaction commits.

Differences in timing can change both the result and the meaning of side effects. An expression reading a balance at creation time can yield a different value than one reading the balance when executed later. A logging lambda may not have run when a pipeline is constructed, yet run multiple times when consumed. An email sent before a database commit may announce a transaction that ultimately rolls back. A retried payment operation may create a duplicate charge if the external system does not recognize duplicate requests.

Therefore, when reading or designing a declarative API, it is necessary to determine clearly **when the description is created, when it is evaluated, how many times it may be evaluated, where side effects occur, and which transaction protects them**. This is the foundation for safely understanding Java Streams, SQL, reactive pipelines, constraint solvers, and desired-state controllers.

## 1. Distinguishing creating a description from executing it

A program can perform different kinds of work at different times:

1. Creating an object that describes work, such as a query specification or stream pipeline.
2. Evaluating the description to obtain a result, such as calling `collect`, `execute`, or `solve`.
3. Performing side effects such as writing a file, sending an HTTP request, or updating a database.
4. Committing results within a transaction or publishing results to other systems.

These moments may coincide, but they should not be assumed to always coincide.

```text
Create description
   |
   v
Wait for evaluation demand
   |
   v
Read data and compute result
   |
   v
Execute side effect
   |
   v
Commit / publish / externally observable
```

For instance, `query.where(status == PAID)` may only build a query specification. The database is queried only when the application calls `execute` or the framework runs a repository method. Similarly, `orders.stream().filter(...)` builds a pipeline; filtering runs only when a terminal operation consumes the stream.

When analyzing code, ask: is this line creating data, building a plan, or actually performing I/O? Failing to separate these steps makes it easy to misplace transaction boundaries or assume a side effect has occurred when it has not run yet.

## 2. Pure computation and side effects

A pure computation takes inputs and returns a result without changing external state. Given the same inputs, it produces the same output and causes no other observable effects.

```java
static BigDecimal total(BigDecimal price, int quantity) {
    return price.multiply(BigDecimal.valueOf(quantity));
}
```

The `total` function writes no database records, reads no clock, and mutates no shared object. It can be called repeatedly without changing the system.

A side effect is an impact observable outside the computation, for example:

- Writing or deleting data in a database.
- Writing to a file, log, or shared cache.
- Sending an email, message, webhook, or HTTP request.
- Mutating shared object state.
- Reading the system clock, random numbers, or changing environment state.
- Allocating or releasing resources with external lifecycles such as sockets and transactions.

Not every read is a side effect in the state-mutation sense, yet reading mutable data or external environment still makes results time-dependent. Reading the current time writes no data, but two evaluations can return different results.

## 3. Eager evaluation and lazy evaluation

**Eager evaluation** means an expression is computed immediately when its corresponding statement runs. **Lazy evaluation** means a description or computation is retained and executed only when needed.

Eager example:

```java
Instant createdAt = Instant.now();
String greeting = "Hello, " + loadCustomerName();
```

`Instant.now()` and `loadCustomerName()` are invoked at the time these expressions are evaluated.

Deferred example using `Supplier`:

```java
Supplier<Instant> clock = Instant::now;

// Clock has not been read on the line above.
Instant first = clock.get();
Instant second = clock.get();
```

`Supplier` holds a way to produce a value. Each call to `get()` executes the supplier; the two results may differ. To fix the creation timestamp, store the computed `Instant` instead of storing the supplier.

Lazy is not universally "better." It can avoid unnecessary work, support composition, and enable engine optimizations. Yet it also makes the timing of data reads, errors, and side effects harder to see if the API does not make them explicit.

## 4. Same intent, two different data-reading times

Suppose an account balance is 1,000,000 VND at time T1 and 700,000 VND at T2.

```java
BigDecimal capturedBalance = account.getBalance();
Supplier<BigDecimal> currentBalance = account::getBalance;
```

`capturedBalance` stores a value at T1. `currentBalance` holds the action of reading the balance; when `get()` is called, it reads the account state at call time.

```text
T1: account balance = 1,000,000
    capturedBalance = 1,000,000
    currentBalance  = deferred read action

T2: account balance = 700,000
    capturedBalance is still 1,000,000
    currentBalance.get() returns 700,000
```

The two variables differ in type and usage: one holds a value snapshot; the other holds a deferred computation. If an API accepts a `Supplier`, the caller must know when and how many times the supplier is invoked. If the supplier reads mutable data or calls external services, repeated invocations by the engine can change results.

Java lambdas capture local variables under the effectively final rule, but if a variable points to a mutable object, that object can still change. Capturing a reference is not equivalent to capturing an immutable snapshot of the entire object.

## 5. Java Stream: pipeline is built first, terminal operation consumes

Intermediate operations like `filter`, `map`, `sorted`, and `distinct` normally return a new stream without processing all elements yet. Terminal operations like `collect`, `toList`, `count`, `reduce`, `forEach`, `findFirst`, or `anyMatch` trigger pipeline consumption.

```java
List<String> audit = new ArrayList<>();

Stream<Order> pipeline = orders.stream()
    .filter(order -> {
        audit.add("checked:" + order.id());
        return order.total().signum() > 0;
    })
    .map(order -> order.id().toString());

// Pipeline is created, but no elements have been processed yet.
System.out.println(audit.size()); // 0

List<String> ids = pipeline.collect(Collectors.toList());
// Only from here are the intermediate operations evaluated.
```

Crucially, the side effect inside the `filter` lambda has not happened when the pipeline is constructed. It happens when the terminal operation consumes elements.

Do not rely on intermediate operations to execute business side effects. If the terminal operation changes, the pipeline may process a different number of elements, stop early, or fail to run as expected. For auditing, messaging, or state updates, use an explicit processing step with a clear lifecycle.

## 6. Short-circuiting can leave part of a pipeline unevaluated

Short-circuiting terminal operations can stop once enough of a result is available:

```java
boolean hasOverdue = invoices.stream()
    .anyMatch(invoice -> invoice.dueDate().isBefore(today));
```

Upon finding the first overdue invoice, `anyMatch` can stop without inspecting remaining elements. Similarly, `findFirst`, `findAny`, and `limit` can cause a pipeline to consume only part of its source.

Thus, if a lambda in `filter` or `map` has side effects, how many times those side effects occur can depend on the terminal operation and runtime data. Never treat a pipeline like a list of commands where every lambda is guaranteed to run once per element.

Nor should `count()` be used to "force run" a transformation with side effects. Stream implementations can optimize pipelines when size can be determined without executing intermediate operations that do not affect the count. Let terminal operations serve business results rather than acting as hidden side-effect triggers.

## 7. Streams are single-use and may run in parallel

A stream is a single-consumption abstraction. Once a terminal operation runs, the same stream cannot be reused like a collection:

```java
Stream<Order> stream = orders.stream();
List<Order> first = stream.toList();
List<Order> second = stream.toList(); // IllegalStateException
```

If two independent passes are needed, create a new stream from a traversable source, or materialize results into a collection and process that collection.

Parallel streams make side effects even less predictable:

```java
List<String> audit = new ArrayList<>();

orders.parallelStream().forEach(order ->
    audit.add(order.id().toString()));
```

`ArrayList` is not safe for concurrent writes from multiple threads. This code can race, lose data, or fail. Even with a thread-safe collection, write order need not match source order.

If encounter order must be preserved, `forEachOrdered` can preserve observed stream order where applicable, yet still does not turn side effects into an atomic transaction. It is better to collect results with an appropriate collector and execute side effects in a separate, controlled step.

## 8. `peek` is not a business hook

`peek` is intended mainly for observing elements flowing through a pipeline, typically for debugging:

```java
List<String> names = customers.stream()
    .peek(customer -> logger.debug("customer={}", customer.id()))
    .map(Customer::name)
    .toList();
```

Even for logging, understand that `peek` runs only when the pipeline is consumed and may not be called for every element if the pipeline short-circuits or is optimized. Do not use `peek` to send emails, update a database, or emit guaranteed events.

If a side effect is part of the use case, write it as an explicit step:

```java
List<Receipt> receipts = orders.stream()
    .map(orderService::prepareReceipt)
    .toList();

receiptPublisher.publishAll(receipts);
```

This example still requires designing publishing appropriately for transactions and retryability. However, the side-effect intent is explicit and does not depend on an intermediate operation that might never be evaluated.

## 9. SQL: building a query specification vs. executing a query

A query API can construct predicates first and only send the query to the database later:

```java
CriteriaQuery<Order> query = criteriaBuilder.createQuery(Order.class);
Root<Order> root = query.from(Order.class);

query.select(root)
    .where(criteriaBuilder.equal(root.get("status"), OrderStatus.PAID));

// At this point, the query object has been described.
List<Order> result = entityManager.createQuery(query).getResultList();
```

Constructing a `CriteriaQuery` does not mean the database has read data. `getResultList()` triggers execution and result materialization. Likewise, many ORMs provide query builders that construct only an expression tree; I/O occurs when execute, fetch, a terminal operator, or a lazy relationship is accessed.

This matters for transaction placement. If an application builds a query outside a transaction but executes it inside one, the snapshot and connection access are determined at execution time. If a query executes before a transaction starts, it does not automatically become part of the later transaction.

## 10. Lazy loading obscures database read timing

An ORM can defer loading relationships until properties are accessed:

```java
Order order = orderRepository.findById(orderId).orElseThrow();

// order.lines may not have been queried yet if the relationship is LAZY.
int lineCount = order.getLines().size();
```

At the line accessing `getLines()`, the ORM may issue an extra query if the persistence context is still open and the association has not loaded. Hence, what looks like a plain object getter can perform delayed I/O.

This can cause N+1 queries when iterating over entities and touching lazy relations per element. It can also throw `LazyInitializationException` when accessed after the persistence context closes, depending on the ORM and configuration.

Design explicit fetch plans using projections, fetch joins, entity graphs, or dedicated queries. Do not let I/O timing depend on a view or serializer accidentally calling a getter.

## 11. Read timing affects the transaction snapshot

A database transaction defines a read/write scope and consistency rules. When a statement runs and the active isolation level determine what data a query observes. In MVCC-based databases, a transaction or statement can read a snapshot according to database-specific rules and isolation level.

Conceptual example:

```text
T1: Transaction A begins
T2: Transaction A reads balance = 1,000,000
T3: Transaction B updates balance = 700,000 and commits
T4: Transaction A reads balance again
```

The value at T4 depends on isolation level and database semantics. In some configurations, A continues seeing the old snapshot; in others, a new statement may see newly committed data. Do not reason purely from when a Java object was created at T1; understand when the query actually executes and the isolation rules of the database in use.

SQL time functions like `CURRENT_TIMESTAMP` also have DBMS-dependent semantics. Some databases fix the value per transaction, others per statement or per function invocation. When exact timing carries business meaning, check database documentation and consider passing a timestamp pinned by the application.

## 12. `@Transactional` wraps intercepted calls, not annotations on paper

In Spring, `@Transactional` is typically applied via a proxy or transaction interception mechanism. When a method is invoked through the proxy, the transaction interceptor opens or joins a transaction per propagation settings, invokes the method, and then commits or rolls back based on the outcome and rollback rules.

```java
@Service
class OrderService {
    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm();
        orders.save(order);
    }
}
```

The transaction begins when the call passes through the appropriate interception mechanism. In default proxy setups, self-invocation (one method in the same object calling another `@Transactional` method) usually bypasses the proxy, so the annotation on the internal method may not start a new transaction as expected.

The annotation does not turn all code inside the method into a global transaction. It governs enlisted transactional resources, typically a database transaction. HTTP calls, emails, or file writes do not automatically roll back with the database simply by happening inside a `@Transactional` method.

By common Spring defaults, unchecked exceptions (`RuntimeException`) and `Error` trigger rollback; checked exceptions do not automatically roll back unless configured via attributes such as `rollbackFor`. Declare rollback policies suited to the use case's exceptions, or a method may throw an error while its database transaction still commits.

## 13. Pre-commit side effects can survive rollback

Consider an order confirmation use case:

```java
@Transactional
public void confirmOrder(UUID orderId) {
    Order order = orderRepository.findById(orderId).orElseThrow();
    order.confirm();
    orderRepository.save(order);

    emailClient.sendConfirmation(order.customerEmail());

    throw new IllegalStateException("Error after sending email");
}
```

The database can roll back the order status, but the email already sent to an external system cannot be recalled by database rollback. The customer receives a confirmation email while the order remains unconfirmed.

This demonstrates how execution order changes the meaning of side effects. Placing email sending inside a transactional method does not make the email an atomic part of the database transaction.

Conversely, sending email only after commit introduces a gap: the database commits successfully, and the process crashes before sending the email. The order is confirmed, yet the customer never receives notification.

## 14. Transactional outbox bridges commit and event emission

A common solution writes business data and an outbox record within the same database transaction:

```java
@Transactional
public void confirmOrder(UUID orderId) {
    Order order = orderRepository.findById(orderId).orElseThrow();
    order.confirm();
    orderRepository.save(order);

    outboxRepository.save(new OutboxEvent(
        UUID.randomUUID(),
        "OrderConfirmed",
        order.id().toString(),
        serialize(order.confirmationData())
    ));
}
```

After the transaction commits, a separate publisher reads unsent outbox records and dispatches events to a message broker or external service. If the transaction rolls back, both the order update and outbox record roll back. If the process crashes after commit, the outbox record remains for the publisher to resend.

Model:

```text
Application transaction
       |
       +---- update order
       |
       +---- insert outbox event
       |
       v
     COMMIT
       |
       v
Outbox publisher reads pending event
       |
       v
Publish to broker / external system
       |
       v
Mark event delivered (or record retry state)
```

Outbox usually provides at-least-once guarantees, not automatic end-to-end exactly-once guarantees across all systems. The publisher can send successfully and crash before marking delivered; on retry, the event may be resent. Consumers need idempotency or deduplication by event ID to handle duplicates safely.

## 15. Retries can cause side effects to happen multiple times

Retries help with transient failures, but they change execution count. If an operation has side effects and is retried, those side effects can repeat.

```java
retryTemplate.execute(context -> {
    paymentGateway.charge(orderId, amount);
    return null;
});
```

If the gateway already charged the card but the response was lost due to a timeout, the client does not know whether the first request succeeded. A retry may charge the card a second time.

Never assume an exception means a side effect did not occur. Timeouts, connection resets, and process crashes can occur after the target system processed the request but before the caller received the result.

### Idempotency keys

One approach is passing a stable idempotency key for the same business operation:

```java
paymentGateway.charge(
    orderId.toString(), // idempotency key
    amount
);
```

The gateway stores the result by key and skips issuing a new charge when receiving the same key again per its contract. The key must represent a logical operation—do not generate a fresh UUID on every retry. Understand the key retention period and gateway semantics.

### Consumer-side deduplication

For events, consumers can store processed event IDs in the same transaction as business updates. When an event is redelivered, the consumer detects the existing ID and avoids applying the side effect a second time.

Idempotency does not mean no side effect occurs; it ensures repeating the same request yields an observable outcome equivalent to executing once under the contract.

## 16. Avoid holding database transactions open while waiting on external systems unnecessarily

A transactional method might call an HTTP service, wait several seconds, and only then commit. During that wait, database connections and locks are held longer than needed. If the external service times out, the transaction may roll back even though the external service already processed the request.

Instead of packing everything into one long transaction, split the use case into explicit steps:

1. Validate and persist initial internal state in a short transaction.
2. Record a command/outbox entry requesting the external work.
3. A worker executes the external call with controlled timeouts and retries.
4. Persist success/failure outcomes in another transaction.
5. Use a state machine to represent in-progress, succeeded, or reconciliation-needed states.

For distributed flows spanning multiple services, sagas can coordinate local transactions and compensating actions. Compensation is a new business action to restore logical state; it is not a physical rollback of already-executed side effects.

## 17. Deferred lambdas and callbacks can retain mutable references

A lambda may be created at one time and run at another. If it captures a mutable object, the values read when running depend on the object's state at execution time.

```java
List<String> messages = new ArrayList<>();
Runnable deferred = () -> messages.add("processed");

messages.add("created");
deferred.run();
```

The lambda retains a reference to `messages` rather than snapshotting the list. When `run()` executes, it mutates the existing list.

If a callback is registered with an event loop or executor, execution can happen much later. Other threads may also mutate the object before the callback runs. Consider:

- Capturing immutable values instead of mutable objects when snapshots are needed.
- Passing copies or immutable DTOs across clear time boundaries.
- Synchronizing when mutable state is shared across threads.
- Never assuming a callback runs exactly once or in registration order unless the API guarantees it.
- Managing cancellation and lifecycles so callbacks do not run after resources close.

## 18. Reactive pipelines: assembly time vs. subscription time

In reactive programming, building a publisher normally does not execute work yet. In Reactor, we distinguish assembly time (constructing the pipeline) from subscription time (when a subscriber requests data).

```java
Mono<Instant> captured = Mono.just(Instant.now());
Mono<Instant> evaluatedLater = Mono.defer(() -> Mono.just(Instant.now()));
```

`Mono.just(Instant.now())` invokes `Instant.now()` immediately when the expression is constructed; the publisher holds the generated value. `Mono.defer(...)` defers creating the inner publisher until each subscription, so the value can be recomputed at subscription time.

Similarly, `Mono.just(callRemoteService())` invokes `callRemoteService()` immediately when assembling the pipeline, even though emission occurs later. To defer the call, use `Mono.defer(() -> Mono.just(callRemoteService()))` for synchronous APIs, or `Mono.defer`/`fromCallable`/`fromFuture` appropriate to the source type.

A cold publisher typically starts separate work per subscriber; a hot publisher can emit independently of subscribers, and multiple subscribers can observe the same running source. `cache()` or sharing subscriptions can change how many times the source executes. Understand operator semantics rather than assuming every method call triggers one side effect.

## 19. Repeated subscriptions and cancellation

If the same cold publisher containing an HTTP call is subscribed to twice, the source can be called twice:

```java
Mono<PaymentResult> payment = Mono.defer(() ->
    paymentClient.charge(command)
);

payment.subscribe();
payment.subscribe(); // May send a second request.
```

If the operation is not idempotent, two subscriptions can create two transactions. Clarify where publishers are subscribed, whether resubscription is allowed, and who owns the subscription.

Cancellation also affects side effects. A subscriber canceling a subscription does not guarantee the external system canceled the in-flight operation. An HTTP request may already have reached the server; a database command may already have committed. Cancellation semantics apply only within the limits of each publisher, driver, and target system.

Avoid calling `subscribe()` casually inside services just to "run in the background." Doing so detaches errors and lifecycle from the request, drops backpressure, and invalidates transaction context. In Spring WebFlux, typically return the publisher for the framework to manage instead of subscribing manually.

## 20. Desired state and reconciliation can evaluate repeatedly

In desired-state systems, operators describe a target state, such as three replicas of a service. A controller reads desired state and observed state, then applies changes to bring the system closer to the desired state.

```text
Desired state: replicas = 3
Observed state: replicas = 2
          |
          v
Reconcile: create one replica
          |
          v
Observed state: replicas = 3
          |
          v
Reconcile again: no change required
```

Reconciliation is often triggered repeatedly by events or periodic loops. A controller must not interpret each run as "create one more replica." It must compare desired against observed state and determine remaining differences.

A good controller is convergent and idempotent: if the system already matches the desired state, running reconcile again creates no unnecessary changes. If a previous pass created a resource before recording the outcome, the next pass must observe actual state before creating another.

This clearly illustrates repeated evaluation timing: the same specification is evaluated repeatedly against changing observed states. Side effects must be designed to converge rather than duplicate unintentionally.

## 21. Constraint solvers: building a model vs. solving a model

A constraint model can be constructed first:

```java
// Example following a constraint solver API like Choco.
Model model = new Model();
IntVar x = model.intVar("x", 0, 10);
IntVar y = model.intVar("y", 0, 10);

model.arithm(x, "+", y, "=", 12).post();
model.arithm(x, ">", 2).post();

// No solution has been found until the solver is invoked.
boolean hasSolution = model.getSolver().solve();
```

`Model` and its constraints describe the solution space. The solver evaluates the model only when `findSolution()` or `solve()` is called. If the model is modified before solving, the solution set can change. If the solver runs multiple times with different strategies or solver states, outcomes may also vary.

Do not put side effects like database writes or notifications inside constraint evaluators if the solver can evaluate a constraint many times during search. Constraints should describe conditions; only after a solution is selected and verified should the application persist results inside an appropriate transaction.

## 22. Side effects inside callbacks can execute multiple times

Many declarative APIs accept callbacks for the engine to invoke as needed. A callback may be called:

- Once per element, but only when the element is consumed.
- Multiple times if a computation is re-evaluated.
- Zero times if a branch is unused or computation short-circuits.
- On another thread if the engine supports parallel execution.
- After the object holding the callback was created.

If a callback performs only pure computation, these differences are usually easy to manage. If it sends emails, writes audit logs, updates databases, or increments shared counters, call count and ordering become part of semantics.

When an API does not promise invocation counts, assume callbacks can be called again. Do not put non-idempotent operations inside callbacks unless the engine guarantees it and the application contract requires it.

## 23. Memoization and caching also shift evaluation timing

Memoization caches computation results to avoid recomputation. This helps pure computations, yet breaks semantics if the computation reads time, randomness, or mutable state.

```java
Supplier<Instant> now = memoize(Instant::now);
```

Here `memoize` is an illustrative helper, not a standard JDK API. If the helper invokes the supplier only once and retains the result, subsequent `get()` calls return the same timestamp. That differs from `Instant::now` directly, which reads the clock each time.

Caching faces the same issue when underlying data changes. A query or policy cached at T1 may not reflect state at T2. Cache keys, expiration, invalidation, and consistency requirements must be defined. Do not cache computations with side effects just to "avoid re-running" unless there is an explicit contract governing outcomes and repeatability.

## 24. Side effects and observable order

Two independent computations can be reordered or run in parallel by the engine. If they are pure, ordering generally does not affect results. If they write to the same external state or have time dependencies, order can change outcomes.

Example:

```text
Task A: write status = STARTED
Task B: write status = COMPLETED
```

If A and B run concurrently without an ordering relationship, the final status can depend on which task writes last. If B truly requires A to finish first, declare the dependency or synchronize appropriately. Yet if both update the same row in separate transactions, isolation and concurrency control also matter; ordering tasks within one process does not protect against other processes.

Good design practices:

- Separate pure computations from side-effecting writes.
- Identify which data needs snapshotting.
- Declare ordering or transactions where real dependencies exist.
- Use idempotency/deduplication when operations can repeat.
- Keep genuinely independent tasks independent so engines can optimize safely.

## 25. End-to-end example: retryable order processing

Suppose a user places an order. The system must deduct inventory, save the order, and send notifications.

An error-prone design:

```java
@Transactional
public OrderResult placeOrder(PlaceOrderCommand command) {
    inventoryClient.reserve(command.items());
    Order order = orderRepository.save(Order.from(command));
    emailClient.sendOrderConfirmation(order);
    return OrderResult.from(order);
}
```

If the database rolls back after reserving inventory or sending email, external systems may still remain changed. If the method is retried, reservations or emails can duplicate. `@Transactional` protects only enlisted transactional resources; it does not magically create a distributed transaction with HTTP clients.

A design with clearer boundaries:

1. Create the order in `PENDING` state and write an outbox command within the same database transaction.
2. Commit the transaction.
3. A worker reads the command and calls the inventory service with a stable idempotency key.
4. The worker records the reservation outcome and order status in another transaction.
5. When confirmed, write an `OrderConfirmed` event to the outbox.
6. The publisher dispatches events/emails; consumers handle redeliveries safely using event IDs or idempotency keys.
7. If a step fails, the state machine records `RETRYING`, `FAILED`, or compensation needed.

This workflow is more involved than a single method, yet clarifies commit points, side-effect execution timing, and retry handling. If business rules require releasing reservations when an order fails, an idempotent compensating action is needed.

## 26. How to test evaluation timing and invocation counts

Testing side effects requires verifying not only final outputs, but also when and how many times they execute.

| Scenario | What to verify |
|---|---|
| Lazy stream | No side effects occur before the terminal operation |
| Short-circuiting | Only needed elements are consumed; code does not depend on side effects of skipped elements |
| Stream reuse | Streams are not consumed again outside contract |
| Parallel stream | No races on mutable state; ordering is not wrongly assumed |
| Deferred lambda | Whether captured value is a snapshot or call-time state is explicit |
| Transaction rollback | Out-of-database side effects are not mistakenly assumed rolled back |
| Retry | Same idempotency key produces no duplicate business operations |
| Outbox publisher | Events can be resent; consumers deduplicate properly |
| Reactive subscription | Clarify whether work runs at assembly or subscription and how many subscribers exist |
| Cancellation | Subscription cancellation is not mistaken for guaranteed cancellation of external side effects |
| Reconciliation | Re-running when desired state is already reached creates no extra resources |
| Cache/memoization | Stale results are not served when fresh data is required |

For time-dependent tests, inject a `Clock` instead of calling `Instant.now()` directly. For retries, use fake gateways simulating cases where the server succeeded but responses timed out. For outbox, test crashes/retries across the publish and mark-delivered boundary.

## 27. Questions for reading a potentially deferred computation

When inspecting a stream, query, lambda, publisher, or specification, ask:

1. Does this line produce a value or build a description to execute later?
2. What triggers evaluation: terminal operation, execute, solve, subscribe, or callback?
3. Is data read when building the description or when executing it?
4. Can the computation be evaluated multiple times or zero times?
5. Are short-circuiting, caching, memoization, or parallel execution involved?
6. Does a lambda/callback capture a snapshot or a mutable reference?
7. What side effects occur, and does the system guarantee ordering?
8. Which transaction protects database changes, and when does commit happen?
9. Can out-of-database side effects happen before rollback or repeat on retry?
10. Are appropriate idempotency keys, deduplication, outbox, or compensation present?
11. If computation is canceled or the process crashes, how are resources and state cleaned up?
12. Does re-running the same description converge to the same state or create extra side effects?

Evaluation timing is part of program semantics. An eager expression reads an immediate snapshot; a lazy computation may observe newer state upon consumption; a callback may execute multiple times; a transaction protects only its enlisted resources; a retry may repeat side effects; and a desired-state controller may reconcile the same description over many cycles. Only by making creation time, evaluation time, invocation counts, commit boundaries, and idempotency explicit can declarative models be used safely without turning optimizations or deferred execution into data consistency bugs.
