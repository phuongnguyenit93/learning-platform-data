# Resource, Session, and Transaction Management in Asynchronous Contexts

## 1. Why Asynchrony Makes Resource and Transaction Management Harder

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph) to implement read/write patterns, consistency controls, indexes, transactions, scaling, and error handling. When migrating from synchronous calls to **non-blocking asynchronous/reactive access**, the challenge is not merely changing return types from `T` to `Mono<T>`, `Flux<T>`, or `CompletionStage<T>`.

Suppose the system receives an order placement request:

```text
HTTP POST /orders
  -> check if Order exists
  -> write Order and outbox event in MongoDB
  -> update Redis cache
  -> add Neo4j graph edges
  -> write Cassandra audit event
  -> return result
```

In blocking code, a method can hold a single thread and bind a transaction to it. In reactive flows, each step may run at a **different time**, across **multiple threads**, be **canceled by the HTTP client**, or be **re-subscribed** on retry. Opening a session and closing it **before** the `Publisher` finishes causes database calls to hit a closed resource. Holding a transaction in a manual `ThreadLocal` risks losing or mixing transaction context after a scheduler switch. Retrying a non-idempotent update risks writing data twice.

**Core question:** *When is a resource created, who owns it, which `Publisher` is allowed to use it, when does commit/rollback/close happen, and what occurs on error or cancel?*

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **Publisher assembly**, **subscription**, **request/demand**, **completion**, **error**, **cancellation**, and **resource cleanup**.
2. Manage **clients, connections, sessions, cursors, and transactions** over appropriate lifecycles rather than the scope of the method creating the `Publisher`.
3. Use `Mono.defer`, `usingWhen`, `doFinally`, `timeout`, `retryWhen`, and `onErrorResume` without leaking resources or corrupting transactions.
4. Distinguish **Reactor Context** from `ThreadLocal` and explain how Spring reactive transactions manage context.
5. Apply properly scoped transactions with **Spring Data Reactive MongoDB**, **Spring Data Neo4j reactive**, and async Redis/Cassandra reads/writes.
6. Explain why `@Transactional` does not create a distributed ACID transaction across MongoDB, Redis, Cassandra, and Neo4j.
7. Design idempotent retries, handle cancellation/timeouts/unknown commit outcomes, and enforce bounded concurrency.
8. Write integration tests with fault injection checking cleanup, commit/rollback, scheduler switches, concurrency, and backpressure.

### 1.2. Version Scope and Terminology

Examples use **Java 17+, Project Reactor 3.x, and Spring Framework 6.x/Spring Boot 3.x** idioms with compatible Spring Data and driver versions. Exact MongoDB, Redis, Cassandra, and Neo4j APIs evolve across generations; every project must verify **BOM/dependency versions and server topology** before applying examples.

**Reactive** here refers primarily to non-blocking Reactive Streams/Reactor interfaces (`Mono`/`Flux`). **Asynchronous** is broader, encompassing driver `CompletionStage`/`CompletableFuture`; an async operation does not automatically deliver end-to-end backpressure, and `Mono.fromFuture` does not turn blocking JDBC/drivers into non-blocking I/O.

## 2. Publisher Lifecycle Differs from Method Call Lifecycle

### 2.1. Assembly Is Not Execution

```java
import reactor.core.publisher.Mono;

Mono<String> order = Mono.defer(() -> {
    System.out.println("Subscription started");
    return MongoOperation.fetchOrder("o-42"); // Illustrative API.
});

System.out.println("Publisher assembled");
// Until here, MongoOperation.fetchOrder(...) has not been called.
```

This illustrates a hypothetical application `MongoOperation` interface. With typical **cold Publishers**, the body inside `defer` executes upon subscription, not when assembling the pipeline. **Hot Publishers** or eager `Future`s behave differently: they may already be running before subscribe.

A `Publisher` can be:

- **Subscribed 0 times**: zero I/O occurs for a genuine cold source.
- **Subscribed 1 time**: executes once.
- **Subscribed 2 times**: can execute twice, including two writes.
- **Canceled** mid-way: upstream receives cancellation, though server-side resources or I/O may still be processing.

**Never treat calling a `Mono<Void>`-returning method as proof a write executed.** Ensure the publisher is returned/composed into a pipeline the framework subscribes to.

### 2.2. Wrong Example: Creating a Session First and Returning a `Publisher`

```java
// ANTI-PATTERN: conceptual code only.
Mono<Order> find() {
    Session session = driver.openSession();
    try {
        return session.findOrder("o-42");
    } finally {
        session.close(); // Closes BEFORE findOrder is subscribed.
    }
}
```

Bug: `session.findOrder(...)` returns a `Publisher` consumed **after `find()` returns**; `finally` runs immediately upon method exit and closes the session prematurely. With real APIs, whether a driver performs I/O immediately or waits for subscribe depends on its contract; never gamble on coincidence.

### 2.3. Standard Lifecycle of a Reactive Operation

```mermaid
flowchart TD
    A[Assembly: build Mono/Flux] --> B[Subscription]
    B --> C[Acquire resource/session]
    C --> D[Run DB Publisher]
    D --> E{Terminal signal}
    E -->|Complete| F[Commit if transactional]
    E -->|Error| G[Rollback/compensation if applicable]
    E -->|Cancel| H[Best-effort cancel/cleanup]
    F --> I[Release resource]
    G --> I
    H --> I
    I --> J[Notify downstream / terminate]
```

This diagram is an **expected model**. In individual drivers, cancel cannot always stop requests already sent to the server, and commits can finish before Java receives a response. Close or rollback operations can themselves fail; classify and monitor them rather than assuming instant, crash-proof execution.

### 2.4. Distinguishing Signals

| Reactor Signal | Typical Meaning | Resource Management Implication |
|---|---|---|
| `onNext` | Publisher emitted an item | Does not imply the transaction committed |
| `onComplete` | Publisher finished successfully | Cleanup/commit steps may run if designed into the pipeline |
| `onError` | Failure occurred | Requires rollback/release per contract |
| `cancel` | Subscriber wants no more items | Requires cancellation cleanup; server may already have written |
| `request(n)` | Subscriber asks upstream for at most `n` items | Backpressure in supporting chains; does not cap external producers |
| `subscribe()` | Starts executing cold source | Can trigger I/O, sessions, and transactions |

Never treat `doOnComplete` as the sole resource-closing hook: it does not run on error or cancel. `doFinally` observes terminal signals, yet if cleanup is **asynchronous**, use a construct that **awaits cleanup publishers** such as `usingWhen`.

## 3. Classifying Resources: Shared vs Per-Request

### 3.1. Resource Layers

| Resource | Typical Sound Lifecycle | Shared Across Requests? |
|---|---|---|
| `MongoClient` / MongoDB reactive client | Application singleton, closed on shutdown | Yes, designed thread-safe |
| `RedisClient`/reactive connection factory/pool | Application lifetime | Factory/client shared; connection depends on API |
| Cassandra `CqlSession` | Application singleton, closed on shutdown | Yes, driver session manages concurrent requests |
| Neo4j `Driver` | Application singleton, closed on shutdown | Yes, uses driver pool |
| MongoDB `ClientSession` for transactions | Per logical transaction/subscription | **No** concurrent sharing across requests/transactions |
| Neo4j driver `Session`/transaction | Per unit of work; closed on completion | **Never** share one session arbitrarily across requests |
| Cursor/result stream | Per query; must consume/cancel/release | Not a permanent in-memory object |
| HTTP request-scoped data | Per subscription/request context | Pass via Reactor Context/parameters; not thread-bound |
| Retry state/operation ID | Per logical command | Stable across attempts; never randomized per subscribe |

Notably, DataStax/Apache Cassandra Java Driver's **`CqlSession`** does not share the lifecycle of **MongoDB `ClientSession`** or **Neo4j `Session`**. `CqlSession` is a long-lived top-level driver object; MongoDB/Neo4j per-transaction sessions have narrow scopes. **Never write a "GenericSession" applying the same close/reuse rule across all four stores.**

### 3.2. Connection Pools Do Not Mean Arbitrary Session Sharing

Driver pools reuse physical sockets/connections. That **does not allow** storing a transaction object, cursor, or `ClientSession` in a static field for all Reactor subscriptions to share.

An application typically has:

```text
Application singleton
  ├─ MongoClient
  ├─ Redis client/connection factory
  ├─ CqlSession
  └─ Neo4j Driver

Per logical operation/subscription
  ├─ transaction context
  ├─ MongoDB ClientSession (if transactional)
  ├─ Neo4j Session / managed transaction
  ├─ query cursor/stream
  └─ deadline / cancellation / operation identity
```

### 3.3. Common Mistake: Closing the Client After One Request

```java
// ANTI-PATTERN
public Mono<Order> find(String id) {
    MongoClient client = MongoClients.create(connectionString);
    return queryWith(client, id)
        .doFinally(signal -> client.close());
}
```

Conceptual snippet (exact `MongoClient` depends on sync/reactive driver), yet architecturally broken: **creating a client/connection pool per request** adds handshakes, sockets, auth overhead, timeouts, and exhaustion risk. Use Spring-managed singleton clients/factories; per-request cleanup focuses on short-lived transactions, cursors, and sessions.

### 3.4. Resources Must Live Long Enough, Not Longer

A connection/transaction:

- **Closed too early:** publisher fails when subscribed/consumed after the method returns.
- **Closed too late:** pools exhaust when slow clients hold streams, subscribers fail to cancel, or error paths skip cleanup.
- **Shared improperly:** concurrent operations reuse a transaction/session not supporting concurrency.
- **Unclosed on error/cancel:** leaks strike precisely during traffic spikes and incidents.

Designs need a clear **owner**: who acquires, who releases, and who logs release failures. In Reactor pipelines, **tie resource scope to subscription**, not the publisher-building method.

## 4. Using `usingWhen` to Manage Asynchronous Resources

### 4.1. Why `try-with-resources` Is Insufficient

`try-with-resources` works when the entire operation stays inside a synchronous block. With a cold `Publisher`:

```java
// ANTI-PATTERN: resource closes before the pipeline runs.
Mono<String> run() {
    try (SessionHandle session = openSession()) {
        return session.read("key-1"); // Returns unexecuted Mono.
    }
}
```

Instead, allocate the resource **at subscribe time**, let the `Publisher` use it, and close it on **terminal signals**. Reactor provides `using` for synchronous cleanup and `usingWhen` when acquisition/cleanup can be asynchronous.

### 4.2. Interface Pattern for Async-Cleanup Resources

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

// Interfaces below are illustrative abstractions, not built-in classes
// from MongoDB/Redis/Cassandra/Neo4j drivers.
interface AsyncSession {
    Flux<String> readKeys();
    Mono<Void> closeAsync();
}

interface AsyncSessionFactory {
    Mono<AsyncSession> open();
}

final class KeyReader {
    Flux<String> readKeys(AsyncSessionFactory factory) {
        return Flux.usingWhen(
            factory.open(),
            AsyncSession::readKeys,
            AsyncSession::closeAsync,
            (session, failure) -> session.closeAsync(),
            AsyncSession::closeAsync
        );
    }
}
```

Parameters of the full overload:

1. **Resource Publisher:** `factory.open()`, subscribed when the resulting stream is subscribed.
2. **Resource closure:** `session.readKeys()` — stream consuming the resource.
3. **`asyncComplete`:** cleanup on stream completion.
4. **`asyncError`:** cleanup on stream error; receives the original failure.
5. **`asyncCancel`:** cleanup on subscriber cancellation.

If two subscriptions attach to `readKeys(factory)`, each typically acquires and releases its own resource **provided** `factory.open()` opens a fresh session per subscription. Never cache `factory.open()` holding one open session and share it unconditionally.

### 4.3. Cleanup Can Fail

One cleanup pattern:

```java
Mono<Void> releaseSafely(AsyncSession session) {
    return session.closeAsync()
        .doOnError(error -> recordCleanupFailure(error));
}

void recordCleanupFailure(Throwable failure) {
    // Avoid logging secrets; emit metrics/structured logs.
}
```

This snippet **does not swallow cleanup errors**. In `usingWhen`, cleanup failures can affect the terminal signal delivered to the subscriber depending on Reactor rules and outcomes. If business requires failing the request when close/commit errors, keep the error; if the resource is a best-effort cache lease with another policy, document handling explicitly.

Avoid the anti-pattern:

```java
.onErrorResume(error -> Mono.empty())
```

attached to the **entire pipeline** to "never throw errors," as it can swallow write, commit, or cleanup errors and give the illusion an operation succeeded.

### 4.4. `usingWhen` Does Not Replace a Transaction Manager

`usingWhen` handles **acquire/use/release**. It does not know:

- When to call `commitTransaction` vs `abortTransaction`.
- Whether a session is already owned by a Spring transaction manager.
- Whether commit retries are needed after unknown outcomes per driver rules.
- Whether multiple resources belong to two different transaction managers.

When using **Spring's reactive transaction manager**, let the manager own sessions and transactions. Never manually close a MongoDB `ClientSession` managed by the transaction manager inside a separate `usingWhen`. When writing a lower-level coordinator, design every complete/error/cancel path and unknown-commit case carefully.

### 4.5. `doFinally` Suits Metrics, Not Awaiting Async Cleanup

```java
import reactor.core.publisher.SignalType;

Flux<String> observed = keyReader.readKeys(factory)
    .doFinally(signal -> {
        metrics.recordTerminalSignal(signal.name());
    });
```

`doFinally` observes `CANCEL`, `ON_ERROR`, and `ON_COMPLETE` by signal type. It does not **await** a `Mono<Void>` created inside its callback; calling:

```java
.doFinally(signal -> session.closeAsync().subscribe()) // ANTI-PATTERN
```

spawns a detached second subscription outside the main lifecycle with poor error/termination ordering. For async cleanup, use `usingWhen` or dedicated transaction/session management APIs.

## 5. Cancellation and Timeouts: Canceling a Subscription Is Not Confirmed Rollback

### 5.1. Reasons for Cancellation

HTTP client disconnects, downstream `take(10)`, timeouts, load-balancer cutoffs, or disposing a `Disposable` can all send cancellation upstream.

```java
Flux<String> firstTen = keyReader.readKeys(factory)
    .take(10);
```

After 10 items, `take(10)` cancels upstream; `usingWhen` cleanup must fire. Yet a server-side query/cursor may remain active briefly; the driver must manage cancellation and closing properly.

### 5.2. Timeout Is Not Proof Data Was Not Written

```text
T1  Java sends UPDATE/INSERT to database.
T2  Server applies operation and may commit.
T3  Network drops ACK or reactive timeout triggers.
T4  Reactor emits onError(TimeoutException).
T5  Java retries or returns HTTP 504.
```

At T4, **the application is unsure of the server outcome**. Especially with:

- MongoDB updates using `$inc`.
- Redis `INCR`.
- Cassandra non-idempotent counter updates.
- Neo4j Cypher `CREATE` lacking business uniqueness.

re-sending can **multiply side effects**. Designs need operation IDs/idempotency receipts, business keys/conditional writes, or state reconciliation before retrying.

### 5.3. `timeout` Inside vs Outside a Transaction

```java
Mono<OrderResult> result = orderService.createOrder(command)
    .timeout(java.time.Duration.ofSeconds(2));
```

Placing `timeout` outside a reactive transactional method cancels the subscription upon expiry. The framework/driver may attempt rollback/cancellation per contract, yet if commit is already in flight or done, the client **remains unsure of the outcome**. `timeout` never guarantees "the transaction definitely did not commit."

Placing `timeout` **inside** the transaction routes timeout errors down the rollback path, though network/driver deadlines and unknown outcomes still require assessment. For hard whole-request deadlines, combine:

1. Configured network/driver timeouts.
2. Transaction timeouts where supported by API.
3. Reactive pipeline timeouts.
4. Bounded retries and backpressure.
5. Idempotency/resolution for indeterminate outcomes.

Never configure a 2-second application timeout alongside a 5-minute driver/socket timeout without understanding lingering server/pool pileups.

### 5.4. Cancellation Provides No Universal "Undo" Across Datastores

| Store/Operation | What to Remember |
|---|---|
| MongoDB transaction | Commits/aborts within transaction scope, yet cancellation/unknown commits must follow driver/manager handling |
| Redis command | A sent and executed command does not auto-undo when the subscriber cancels |
| Cassandra async write | Future cancellation does not reliably stop a write that reached coordinator/replicas |
| Neo4j reactive transaction | Can roll back before commit per contract; cancel is not confirmed rollback of a committed result |
| Search index / external API | Once ACKed/persisted, canceling in Java does not delete the document |

Keep **client flow control** separate from **database transaction guarantees**.

## 6. Reactor `Context` and `ThreadLocal`: Subscription-Scoped Context

### 6.1. Why `ThreadLocal` Breaks Easily

In blocking Java, transactions/sessions or request IDs often bind to the current thread. In a pipeline:

```java
return database.read(id)
    .publishOn(reactor.core.scheduler.Schedulers.parallel())
    .flatMap(this::enrich)
    .publishOn(reactor.core.scheduler.Schedulers.boundedElastic())
    .flatMap(this::write);
```

Steps do not necessarily run on the same thread. A custom `ThreadLocal<ClientSession>` may be empty on the new scheduler or, worse, hold another request's state on a reused thread pool if cleanup fails.

### 6.2. Reactor `Context` Is Per-Subscriber Context

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> currentTenant = Mono.deferContextual(view ->
    Mono.just(view.get("tenantId"))
);

Mono<String> result = currentTenant
    .contextWrite(Context.of("tenantId", "t-7"));
```

When subscribed, `result` reads `tenantId` from the subscriber context. In Reactor, `Context` flows along the **subscription chain** without tying to one Java thread. `contextWrite` applies upstream per Reactor context-propagation rules; operator placement matters.

**Never stuff a MongoDB `ClientSession` or arbitrary mutable transaction state into Reactor `Context` and call it a Spring transaction.** Spring's `ReactiveTransactionManager` manages framework resource/transaction binding inside the subscriber context; let the proper transaction infrastructure control it.

### 6.3. `Context` Does Not Replace Authorization Logic

Reading `tenantId` from Reactor `Context` is trustworthy only if populated from an **authenticated principal**. If an HTTP client can supply an `X-Tenant: t-admin` header and the service trusts it blindly, `Context` still holds the wrong value.

Prefer:

- Authenticating principal/tenant at the gateway/security layer.
- Passing business identity, tenant, and operation ID as **explicit parameters** at critical boundaries.
- Using `Context` for correlation/tracing/security/transactions per framework mechanisms.
- Never storing large payloads, secrets, or shared mutable state objects in `Context`.

### 6.4. `Context` Across Non-Reactor Callbacks

When calling libraries using `CompletableFuture`, custom executors, event buses, or SDK callbacks outside Reactor chains, **Reactor `Context` may not automatically cross into those callbacks**. Use framework-supported context-propagation bridges and test across thread hops.

Never read `ThreadLocal` inside a driver callback assuming it holds the active transaction. For OpenTelemetry/MDC, use proper propagation bridges instead of overloading logging context with transaction ownership.

### 6.5. `subscribeOn`/`publishOn` Are Not Transaction Boundaries

`subscribeOn` affects subscription/upstream execution context; `publishOn` switches downstream execution. Neither **starts, commits, or rolls back transactions**. Adding `publishOn(Schedulers.parallel())` neither makes a blocking driver non-blocking nor permits concurrent use of a single-threaded session across threads.

## 7. Reactive Transactions in Spring: Boundaries Tied to `Publisher`

### 7.1. Prerequisites

In Spring, reactive transaction management uses **`ReactiveTransactionManager`** and subscriber context, unlike **`PlatformTransactionManager`** which normally binds imperative transactions to the current thread.

A reactive transactional method requires:

1. Framework interception via AOP proxy or explicit `TransactionalOperator`.
2. A matching **`ReactiveTransactionManager`** for the datastore.
3. Returning a **`Publisher`** (`Mono<T>`/`Flux<T>`) managed by the framework.
4. **Composing** all transactional database operations within the publisher chain using supporting infrastructure.
5. **Subscribing** to the `Publisher`.
6. Handling error/cancel/commit/rollback per the transaction manager contract.

Calling a synchronous/async driver outside framework context inside a reactive `@Transactional` method **does not automatically enroll** that operation in the reactive transaction.

### 7.2. `@Transactional` in a Reactive Service

Skeleton example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class ProductWriteService {
    private final ReactiveProductRepository repository;

    public ProductWriteService(ReactiveProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Mono<Product> updateName(
            String productId, String newName) {
        return repository.findById(productId)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Product not found")))
            .flatMap(product -> {
                product.rename(newName);
                return repository.save(product);
            });
    }
}
```

`ReactiveProductRepository` and `Product` are illustrative application types; this works only when the repository and configured manager belong to the **same matching datastore/transaction infrastructure**. With multiple reactive transaction managers, specify explicit bean qualifiers; an annotation will not guess MongoDB vs Neo4j from class names.

**The transaction begins when the publisher is subscribed**, not necessarily when Java invokes `updateName()` to obtain `Mono<Product>`. Re-subscribing to the publisher can spawn **multiple transaction attempts** for one logical call.

### 7.3. `TransactionalOperator` for Explicit Boundaries

```java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

final class ProductCommandHandler {
    private final TransactionalOperator transactionOperator;
    private final ReactiveProductRepository repository;

    ProductCommandHandler(
            TransactionalOperator transactionOperator,
            ReactiveProductRepository repository) {
        this.transactionOperator = transactionOperator;
        this.repository = repository;
    }

    Mono<Product> rename(String id, String name) {
        Mono<Product> work = repository.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Product not found")))
            .flatMap(current ->
                repository.save(current.withName(name)));

        return work.as(transactionOperator::transactional);
    }
}
```

This example assumes `withName()` creates a new `Product` and the repository/transaction manager are compatible. `TransactionalOperator` makes **which portion of the pipeline sits inside the transaction** explicit, preventing boundary confusion when composing multiple services.

### 7.4. Transactions Do Not Span Manually Subscribed Publishers

Anti-pattern:

```java
@Transactional
public Mono<Order> saveOrder(Order order) {
    auditService.writeAudit(order).subscribe(); // Wrong.
    return repository.save(order);
}
```

The standalone subscription inside the method:

- Has its own lifecycle detached from the returned `Publisher`'s transaction.
- Can persist the audit even if saving the `Order` rolls back.
- Can drop audit errors without reaching the caller and resist retries/monitoring.
- Can run an arbitrary number of times if the method is re-subscribed.

When two writes genuinely belong **inside the same MongoDB transaction**, compose them:

```java
return repository.save(order)
    .flatMap(saved ->
        outboxRepository.save(toOutbox(saved))
            .thenReturn(saved));
```

and ensure both reactive repositories share the same MongoDB `ReactiveTransactionManager`. If the audit goes to Cassandra, it still **does not join the MongoDB transaction** despite `flatMap`. Use an outbox and a separate consumer instead.

### 7.5. `onErrorResume` Can Cause Partial Transaction Commits

Example:

```java
return repository.save(order)
    .flatMap(saved ->
        outboxRepository.save(toOutbox(saved))
            .onErrorResume(error -> Mono.empty())
            .thenReturn(saved));
```

If an outbox failure is converted into **successful completion** before the transaction operator sees it, the manager can commit the `Order` instead of rolling back the unit of work. Never swallow a **mandatory** in-transaction failure just to keep HTTP 200.

Classify failures by business semantics:

- **Must roll back:** outbox write failure, invariant violation, primary document write failure.
- **Skippable:** best-effort cache **outside** the primary transaction, if contract permits.
- **Conflict response:** optimistic locking / conditional write mismatch.
- **Needs reconciliation:** unknown transaction commit outcome.

### 7.6. A Transaction Manager Is Not Automatic Distribution

```mermaid
flowchart TD
    A[Spring reactive request] --> B[Reactive MongoDB transaction]
    B --> C[Order + Outbox]
    C --> D[Commit MongoDB]
    D --> E[Async relay]
    E --> F[Redis cache]
    E --> G[Neo4j graph]
    E --> H[Cassandra audit]
```

The MongoDB transaction protects **Order + Outbox** within MongoDB. Redis cache, Neo4j graph, and Cassandra audit are **separate consumers** with their own failure and retry semantics. Spring provides no cross-four-store ACID transaction merely because steps return `Mono`.

## 8. Spring Data Reactive MongoDB: Sessions and Transactions

### 8.1. When Are Transactions Supported?

MongoDB supports multi-document transactions on suitable topologies, typically **replica sets or sharded clusters** meeting version/setup requirements. Never assume a standalone MongoDB instance supports full replica-set transaction semantics.

Spring Data Reactive MongoDB provides:

- `ReactiveMongoTemplate`: MongoDB read/write APIs returning `Mono`/`Flux`.
- `ReactiveMongoRepository`: reactive document repositories.
- `ReactiveMongoTransactionManager`: manages MongoDB sessions/transactions across subscriber chains where supported.
- `TransactionalOperator`/`@Transactional`: defines transaction boundaries.

### 8.2. Configuring the Transaction Manager

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.ReactiveMongoTransactionManager;
import org.springframework.data.mongodb.ReactiveMongoDatabaseFactory;
import org.springframework.transaction.reactive.TransactionalOperator;

@Configuration
class MongoReactiveTxConfig {
    @Bean
    ReactiveMongoTransactionManager reactiveMongoTransactionManager(
            ReactiveMongoDatabaseFactory factory) {
        return new ReactiveMongoTransactionManager(factory);
    }

    @Bean
    TransactionalOperator mongoTransactionalOperator(
            ReactiveMongoTransactionManager manager) {
        return TransactionalOperator.create(manager);
    }
}
```

This is an **illustrative configuration** when the application has not already configured a transaction manager via auto-configuration. If other beans or multiple transaction managers exist, avoid conflicting duplicate beans. Cluster URIs, TLS, and credentials belong in external config, never hardcoded secrets.

### 8.3. A MongoDB Transaction Writing Order and Outbox

Assume these documents:

```java
record CreateOrder(
    String tenantId,
    String orderId,
    String productId,
    long quantity,
    String operationId
) {}

record OrderDoc(
    String id,
    String tenantId,
    String productId,
    long quantity,
    String state
) {}

record OutboxDoc(
    String id,
    String aggregateId,
    String eventType,
    long revision
) {}

record OrderReceipt(String orderId, String state) {}
```

In a real application, DTOs/documents require proper Spring Data mappings (`@Document`/`@Id`, collection names, constructors), unique constraints/indexes on IDs and operation IDs, and validation. To illustrate **reactive transaction structure**, assume `ReactiveMongoTemplate` is configured for these types and collections.

```java
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

final class OrderMongoWriter {
    private final ReactiveMongoTemplate template;
    private final TransactionalOperator mongoTx;

    OrderMongoWriter(
            ReactiveMongoTemplate template,
            TransactionalOperator mongoTx) {
        this.template = template;
        this.mongoTx = mongoTx;
    }

    Mono<OrderReceipt> create(CreateOrder cmd) {
        // orderId and operationId must be issued/kept stable
        // prior to any retries of the logical command.
        Mono<OrderReceipt> unit = Mono.defer(() -> {
            OrderDoc order = new OrderDoc(
                cmd.orderId(), cmd.tenantId(),
                cmd.productId(), cmd.quantity(), "CREATED");
            OutboxDoc event = new OutboxDoc(
                cmd.operationId(), cmd.orderId(),
                "ORDER_CREATED", 1L);

            return template.insert(order, "orders")
                .flatMap(saved ->
                    template.insert(event, "outbox")
                        .thenReturn(new OrderReceipt(
                            saved.id(), saved.state())));
        });

        return unit.as(mongoTx::transactional);
    }
}
```

**Key points:**

1. Both writes are **composed**, with no manual `subscribe()`.
2. The transaction manager hooks onto the **subscription context** and manages session/commit/abort.
3. If inserting `Outbox` fails and the error **propagates**, the MongoDB transaction rolls back both writes within supported scope.
4. If the commit ACK is lost, the outcome may be **unknown**, so the API resolves by `orderId`/`operationId` instead of generating fresh IDs and blindly retrying.
5. One transaction does not bind broker delivery or downstream Redis/Neo4j updates.

**Model note:** `OrderDoc` and `OutboxDoc` above are illustrative Java records. A complete system needs Spring Data mappings/schemas, beans/config, and request validation; never treat this snippet as runnable standalone without MongoDB and collections configured.

### 8.4. Why Not Parallelize Inside the Same MongoDB Transaction?

Anti-pattern:

```java
return Mono.when(
    template.insert(order, "orders"),
    template.insert(outbox, "outbox")
).as(mongoTx::transactional);
```

This can run both operations **concurrently on the same transaction/session**, which MongoDB drivers/transaction APIs **do not safely support**. Instead, **serialize sequentially**:

```java
return template.insert(order, "orders")
    .then(template.insert(outbox, "outbox"))
    .as(mongoTx::transactional);
```

`then` and `flatMap` preserve sequential dependency when required; reactive non-blocking does not mean every operation on one session can run concurrently.

### 8.5. Manual Sessions Must Not Leak into Application Services

The MongoDB Reactive Streams Driver exposes `ClientSession` and lower-level transaction APIs. When Spring manages transactions, repositories/templates must join the session bound by the transaction manager. Never call a raw driver method **without passing the session** and assume it joins that transaction.

If manual `ClientSession` management is unavoidable:

- Acquire at subscribe time and close on complete/error/cancel.
- Pass the exact session to **every** transactional operation.
- Commit/abort per reactive driver contract and handle transient/unknown errors.
- Never share a session across concurrent subscriptions.
- Avoid retry callbacks containing external side effects outside MongoDB.

Prefer tested framework transaction managers over custom ad-hoc coordinators and cleanup logic.

### 8.6. Consistent Reads Inside and Outside Transactions

MongoDB transactions provide guarantees per configured read/write concerns and isolation semantics; do not assume an outside `ReactiveMongoRepository.findById()` shares the same snapshot as writes inside the transaction.

When committing a transaction, **never publish a Kafka event before commit** just because `onNext` emitted an inserted `OrderDoc`. Outbox relays should read **committed events**; a `doOnNext(sendKafka)` callback before commit can publish an event for a transaction that ultimately rolls back.

## 9. Reactive Neo4j: Driver, Session, Transaction, and Graph Scope

### 9.1. Distinguishing `Driver` from `Session`

In the Neo4j Java Driver:

- **`Driver`** is top-level, thread-safe, and manages connection pools; typically reused for the entire application lifetime.
- **`Session`** defines database/routing context and query scope; typically **short-lived** and never shared concurrently across requests.
- **`Transaction`** commits/rolls back within that Neo4j database; it never covers Redis/Cassandra/MongoDB.
- **Reactive result stream** emits records on demand; the session/transaction must stay valid until consumed or terminated.

Across Neo4j Driver generations, reactive APIs have used names like `rxSession` or `reactiveSession` and varying `Publisher`-returning methods. Never copy legacy `RxSession` snippets into newer drivers without checking version compatibility.

### 9.2. Prefer Spring Data Neo4j Reactive Infrastructure

With Spring Data Neo4j reactive, you can use:

- `ReactiveNeo4jRepository` for entity CRUD.
- `ReactiveNeo4jClient` for parameterized Cypher returning small projections.
- Reactive Neo4j transaction manager when configured; select the right manager explicitly if the app also uses reactive MongoDB.

Parameterized query example:

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import reactor.core.publisher.Mono;

record FollowResult(String fromUid, String toUid) {}

final class GraphFollowWriter {
    private final ReactiveNeo4jClient client;

    GraphFollowWriter(ReactiveNeo4jClient client) {
        this.client = client;
    }

    Mono<FollowResult> follow(
            String tenantId, String fromUid, String toUid) {
        return client.query("""
            MATCH (a:User {tenantId:$tenant, uid:$from})
            MATCH (b:User {tenantId:$tenant, uid:$to})
            WHERE a <> b
            MERGE (a)-[:FOLLOWS]->(b)
            RETURN a.uid AS fromUid, b.uid AS toUid
            """)
            .bind(tenantId).to("tenant")
            .bind(fromUid).to("from")
            .bind(toUid).to("to")
            .fetchAs(FollowResult.class)
            .mappedBy((typeSystem, record) ->
                new FollowResult(
                    record.get("fromUid").asString(),
                    record.get("toUid").asString()))
            .one();
    }
}
```

This assumes constraints/indexes on `User(tenantId,uid)` matching business identity. `MERGE` describes non-duplicating patterns under proper constraints, **not replacing all uniqueness/concurrency constraints and idempotency**; test concurrent requests. An empty result can mean one of the Users does not exist, rather than defaulting to "user does not follow."

### 9.3. Transaction in a Graph Command

A service needing the same Neo4j transaction to create two relationships can compose both queries **sequentially**:

```java
// graphClient is an injected ReactiveNeo4jClient.
// neo4jTx is a TransactionalOperator backed by ReactiveNeo4jTransactionManager.
Mono<Void> graphUnit =
    writeUserToOrderRelationship(orderId, userId)
        .then(writeOrderToProductRelationship(orderId, productId))
        .then();

return graphUnit.as(neo4jTx::transactional);
```

The `write...Relationship` methods are illustrative abstractions, and queries must verify tenant/identity. Note:

1. All queries use the same Neo4j transaction infrastructure.
2. The transaction must not close **before** reactive query results are consumed/finished per contract.
3. Operations on the same transaction/session must be **chained sequentially** rather than run in parallel via `Mono.when` if the driver/transaction API forbids concurrency.
4. An error on the second query must propagate so the manager rolls back the whole unit if business requires all-or-nothing.

### 9.4. Long-Lived Query Streams and Connection Pools

Suppose `Flux<GraphNeighbor>` returns millions of neighbors. If a subscriber reads very slowly, the session/transaction can hold database resources, cursors, and connections for a long time. Therefore:

- Bound hops, result counts, and page sizes in Cypher.
- Enforce deadlines, backpressure, and request cancellation.
- Never pass a `Flux<Record>` tied to a closed `Session` outside its resource scope.
- Return small DTOs rather than huge full graph entities when unnecessary.
- For long jobs, use paging/checkpoints or batched queries instead of keeping one transaction open for hours.

### 9.5. Retries and Transaction Callbacks

Neo4j managed transaction functions across driver versions retry transient errors automatically. Whether using Spring's transaction manager or the raw driver, remember **callbacks/`Publisher`s may re-execute** per the chosen mechanism.

Never place calls such as:

```text
sendEmail()
redis.incr("notificationCount")
chargeCreditCard()
```

inside a Neo4j transaction callback that can re-run. If the graph commit succeeded while the response was lost, retrying a `CREATE` without a stable business ID/constraint can create duplicate relationships. Use deterministic operation IDs, unique keys, outboxes/consumers, and reconciliation.

## 10. Reactive Redis: Single Atomic Commands, Connections, and TTL

### 10.1. Reactive Redis Does Not Mean a Cross-Store Transaction

Spring Data Redis provides `ReactiveRedisTemplate` and `ReactiveStringRedisTemplate`; underlying drivers like Lettuce support async I/O. Yet a pipeline:

```java
redis.opsForValue().set("cache:p-42", value)
    .then(neo4jWrite)
    .then(cassandraWrite);
```

is **not** an atomic transaction across Redis, Neo4j, and Cassandra. If Neo4j fails, the Redis key may already be updated. If Cassandra fails, both earlier steps may already be committed.

### 10.2. `ReactiveStringRedisTemplate` and TTL

```java
import java.time.Duration;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

final class ProductCache {
    private final ReactiveStringRedisTemplate redis;

    ProductCache(ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    Mono<Boolean> cacheForFiveMinutes(
            String tenantId, String productId, String payload) {
        String key = "product:" + tenantId + ":" + productId;
        return redis.opsForValue()
            .set(key, payload, Duration.ofMinutes(5));
    }

    Mono<String> read(String tenantId, String productId) {
        String key = "product:" + tenantId + ":" + productId;
        return redis.opsForValue().get(key);
    }
}
```

`set(key,value,Duration)` aims to set value and TTL in one appropriate Redis command; if the app runs `SET` and `EXPIRE` separately, a timeout/crash in between can leave keys without expiration. Normalize keys/tenants and derive payloads/TTLs from trusted sources.

Redis cache is a **best-effort projection** in many architectures. If a MongoDB Order commits while Redis cache update fails, never pretend MongoDB rolled back; use invalidation/refresh/TTL per consistency contracts.

### 10.3. `SET NX` with TTL for Temporary Locks/Leases

```java
Mono<Boolean> acquired = redis.opsForValue().setIfAbsent(
    "lease:tenant:t-7:job:sync",
    operationId,
    Duration.ofSeconds(30)
);
```

This is a **temporary lease**, not an absolute distributed lock guaranteeing correctness when:

- The lease expires while the worker is still running.
- Another worker acquires the key and executes duplicate work.
- Redis failover/persistence changes lock state.
- A network timeout leaves the caller unsure whether `SET NX` succeeded.

When a lease guards durable writes, enforce **fencing tokens/guards** at the authoritative resource or operation ID + idempotency to stop stale workers from writing after lease expiry. Never rely on Redis `NX TTL` alone for payment/order exactly-once guarantees.

### 10.4. Redis Lua and `MULTI/EXEC` in Reactive Contexts

When you need "check quota then deduct one unit" across **a few Redis keys**, **Lua scripts** or Redis transactions can work within engine limits, yet:

- Redis `MULTI/EXEC` lacks SQL-style rollback on runtime errors and never becomes ACID with MongoDB.
- In Redis Cluster, keys touched by a Lua script or multi-key operation usually must reside in the **same hash slot** per cluster rules.
- Scripts must have bounded runtime/CPU and contain no long blocking operations.
- Any retry after an unknown outcome requires an operation ID/receipt if the script is non-idempotent.
- Command correctness depends on keys, data types, versions, and eviction/expiration behavior.

In Spring Data Redis reactive, transaction support and connection binding do not necessarily behave like imperative `RedisTemplate`. Never copy `redisTemplate.setEnableTransactionSupport(true)` blindly assuming reactive Redis ops share a transaction. For complex atomic commands, use APIs/scripts supported by **your actual reactive client version** and integration-test on matching standalone/cluster Redis.

### 10.5. Pipelining Differs from Transactions

Pipelining puts multiple commands in flight and cuts round trips. **A Redis pipeline sending 10 commands does not commit all-or-nothing.** Using `Flux.flatMap(redisWrite, concurrency)` allows commands to finish out of expected order and cancel mid-way.

When ordering per key is a business invariant, use `concatMap` or per-key serialization/atomic scripts with bounded queues. When durability guarantees are needed, never rely solely on client subscription signal order.

## 11. Cassandra Asynchronous Access: `CqlSession` Differs from a Transaction Session

### 11.1. `CqlSession` Is a Long-Lived Resource

DataStax/Apache Cassandra Java Driver 4.x uses `CqlSession` as a top-level driver/session holding connection pools and metadata. It is normally a **singleton managed bean**, thread-safe for concurrent queries, and closed on application shutdown. This is a **critical difference** from MongoDB `ClientSession` or Neo4j per-request `Session`.

`CqlSession.executeAsync(statement)` returns a `CompletionStage<AsyncResultSet>`. Wrapping it in Reactor composes with application flows; wrapping does not change Cassandra consistency or transaction semantics.

### 11.2. Wrapping `executeAsync` Without Eagerly Sending Before Subscription

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import reactor.core.publisher.Mono;

final class CassandraReactiveBridge {
    private final CqlSession session;

    CassandraReactiveBridge(CqlSession session) {
        this.session = session;
    }

    Mono<AsyncResultSet> execute(BoundStatement statement) {
        return Mono.defer(() ->
            Mono.fromCompletionStage(session.executeAsync(statement)));
    }
}
```

`Mono.defer` ensures `executeAsync` runs **when subscribed**. Writing:

```java
var future = session.executeAsync(statement);
Mono<AsyncResultSet> result = Mono.fromCompletionStage(future);
```

can dispatch the request **before subscription**, leaving `Mono` merely observing an already-started async task. This is the difference between a **cold `Publisher`** and an **eager asynchronous `Future`**.

### 11.3. Cancellation Does Not Guarantee Aborting Cassandra Writes

If downstream cancels `Mono.fromCompletionStage(...)`, the JVM may stop observing the result or try canceling the `Future` per Reactor support, yet **never assume the coordinator/replicas canceled the mutation**. When an `INSERT`/`UPDATE` times out, rely on idempotent statements/keys, conditional semantics, or state reconciliation for safe retries.

### 11.4. Cassandra Provides Consistency/LWT, Not Multi-Store Transactions

Cassandra supports **consistency levels**, idempotent statements, batched writes, and **lightweight transactions (LWT)** such as `INSERT IF NOT EXISTS` for specific invariants. However:

- A `CqlSession` is not an open transaction.
- Cassandra batches are not equivalent to MongoDB multi-document transactions across all semantics.
- LWT incurs latency/coordination cost and scopes strictly to partition/statement/schema rules.
- There is no automatic ACID transaction with MongoDB, Redis, or Neo4j.
- Driver retry policies need to know whether a statement is **idempotent**; counters and conditional operations require separate evaluation.

LWT example:

```cql
INSERT INTO order_receipts (tenant_id, operation_id, order_id, status)
VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

Conditional application outcomes must be read from the response via the DataStax driver API, never treating every successful network response as an inserted row. On `AsyncResultSet`, `wasApplied()` indicates whether the conditional statement applied per driver/statement semantics.

### 11.5. Asynchronous Paging and Resources

A Cassandra async query returns the first page before all results are read. `AsyncResultSet` provides methods to fetch subsequent pages asynchronously per driver API. If Java converts only the first page to a `Flux` and drops continuation, data is **silently truncated**; fetching all pages unboundedly causes heap/network pressure.

Designs need:

- Page size and concurrency budgets.
- Avoiding I/O when demand drops, where the bridge supports it.
- Cancellation/timeout handling and safe API paging state.
- Avoiding deserializing millions of rows into a `List`.
- Keeping `CqlSession` long-lived rather than closing it per page.

### 11.6. Spring Data Cassandra Reactive

Spring Data Cassandra provides reactive abstractions (such as `ReactiveCassandraTemplate`/reactive repositories in matching versions). They expose `Mono`/`Flux` yet **do not turn a chain of CQL writes into an ACID transaction** like reactive MongoDB.

If a Spring context holds `ReactiveMongoTransactionManager` around a `Mono` chain calling a reactive Cassandra repository, Cassandra writes still sit outside the MongoDB transaction unless a separate mechanism is **explicitly designed and verified**. Use outboxes/receipts/reconciliation for cross-store workflows.

## 12. Backpressure, Concurrency, and Pool Exhaustion

### 12.1. Non-Blocking Does Not Mean Infinite Request Processing

Reactive I/O removes the need to hold a blocking thread per request, yet databases and networks remain finite:

- Open sockets and connection pools.
- Concurrent operations per database node/shard.
- CPU/heap and JSON/BSON/row serialization time.
- MongoDB/Neo4j transaction slots, timeouts, and locks.
- Redis command queues and event-loop/server latency.
- Cassandra coordinator/partition hotspots and async request queues.

A `Flux` can emit millions of commands faster than the database processes them. Without **demand/concurrency bounds**, heap, latency, timeouts, and retry storms climb instead of throughput.

### 12.2. `flatMap(concurrency)` Is a Critical Guardrail

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<WriteReceipt> receipts = commands
    .flatMap(command -> writeToMongo(command), 16);
```

`commands` is `Flux<Command>`; `writeToMongo` returns `Mono<WriteReceipt>`. `16` **caps active inner `Publisher`s** inside that operator, not promising 16 sockets or guaranteeing the database cannot overload. Drivers/pools/retries add their own concurrency; size using metrics and latency.

To stop one noisy-neighbor tenant from monopolizing the service, enforce **per-tenant quotas/concurrency caps**, without creating millions of metric labels or a separate scheduler per user.

### 12.3. When Key Ordering Matters

```java
Flux<WriteReceipt> serialized = commands
    .concatMap(command -> writeToMongo(command));
```

`concatMap` processes sequentially within **one subscription**, helpful when business requires events in exact source order. A single service-wide `concatMap` can cause head-of-line blocking where one slow event stalls all users.

Advanced alternatives:

1. Partition Kafka/queues by `(tenantId, aggregateId)` and process sequentially per partition/group.
2. Bound concurrency across distinct keys.
3. Use revision guards so correctness does not rely solely on arrival order.
4. Never promise global ordering across partitions without a dedicated coordinator/sequencer.

### 12.4. `limitRate` and Buffers Do Not Cure Permanent Overload

```java
Flux<Command> bounded = commands
    .limitRate(64)
    .onBackpressureBuffer(1000);
```

`limitRate` shapes demand toward Reactive Streams upstreams; `onBackpressureBuffer(1000)` is an illustrative bounded buffer, yet if the producer persistently outpaces downstream, the buffer fills and errors or follows its overflow policy. Never treat adding buffers as a permanent capacity solution.

If the source is a broker supporting pause/offset commits, enforce backpressure at the **source boundary**. A `Flux.create` reading infinitely in a background thread does not automatically stop producing just because downstream calls `request(1)`.

### 12.5. Never Run a Blocking Driver on the Event Loop

Anti-pattern in Spring WebFlux:

```java
public Mono<Product> getProduct(String id) {
    Product product = blockingRepository.findById(id);
    return Mono.just(product); // Blocking already ran before Mono.
}
```

This blocks the calling thread; if it is a Netty event loop, whole-app throughput collapses. When a reactive driver/adapter is missing, isolate blocking work:

```java
import reactor.core.scheduler.Schedulers;

public Mono<Product> getProduct(String id) {
    return Mono.fromCallable(() -> blockingRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

`boundedElastic` is a **bounded transitional measure**, neither making the driver non-blocking nor granting reactive transaction semantics to blocking repositories. It has finite threads/queues; if requests arrive faster than blocking I/O finishes, rate limiting and capacity planning are still mandatory.

### 12.6. Do Not Push Everything onto the `parallel` Scheduler

`Schedulers.parallel()` suits short CPU-bound tasks. Putting blocking socket I/O, sync drivers, or long CPU-heavy analyses there stalls worker threads. Conversely, non-blocking reactive I/O drivers generally do not need `publishOn(boundedElastic())` just to "make them async."

Operators like `map` run CPU synchronously on signals even with non-blocking upstreams. When deserializing huge BSON/JSON, running heavy regexes, or doing crypto inside `map`, measure latency/event-loop stalls and consider offloading work or bounding inputs.

### 12.7. Pool Exhaustion: Symptoms and Causes

```text
Active DB connections near max
Pending borrow requests rising
p99 DB latency rising
Timeouts rising
Retries rising
 -> Pending requests climb further
```

Common causes:

- Streams/transactions not closed on cancel.
- Holding cursors too long or awaiting slow subscribers.
- Transactions spanning external HTTP calls to other services.
- Excessive `flatMap` inner operations.
- Simultaneous retries across thousands of requests.
- Hot partitions/keys making specific operations unusually slow.

**Never just raise pool size** when the database server is overloaded; more connections worsen contention. Inspect active/idle/pending counts, durations, error types, and workload skew.

## 13. Retries, Timeouts, and Transaction Scope: Where Do Operators Go?

### 13.1. Retry Means Re-Subscribing

A pipeline:

```java
Mono<Receipt> operation = commandWriter.execute(command)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
                3, java.time.Duration.ofMillis(100))
            .jitter(0.5)
            .filter(this::isRetryable)
    );
```

`isRetryable(Throwable)` is an application-implemented classifier per datastore/driver. `retryWhen` **re-subscribes** to the source; for typical cold Publishers, write code executes again. This is not "waiting longer for the same response."

Therefore:

- Generate `commandId`/`orderId` **before** retries and keep it constant.
- Never generate `UUID.randomUUID()` inside each `Mono.defer` when it alters business identity.
- Never blindly retry validation, authorization, or business-conflict failures.
- Retry transient errors within deadlines/budgets and track attempt counts.
- On **unknown outcomes**, resolve/enforce idempotency rather than checking exception classes alone.

### 13.2. Retry Inside vs Outside a Transaction

Two placements behave differently:

```java
// A: Transactional unit completes before retryWhen;
// each re-subscription starts a new transaction attempt.
Mono<Receipt> a = writeUnit(command)
    .as(mongoTx::transactional)
    .retryWhen(retryPolicy);

// B: retryWhen sits inside the transactional Publisher;
// may retry a step inside the same transaction context,
// not equivalent to a fresh transaction.
Mono<Receipt> b = writeUnit(command)
    .retryWhen(retryPolicy)
    .as(mongoTx::transactional);
```

**A** is usually clearer when retrying an **entire transaction** after a safely classified transient failure: each subscription begins a new unit of work and reconciles unknown commits as needed. **B** can retry inside an already-failed or aborted transaction, especially if the driver/transaction aborted. Never pick B just to write fewer lines.

Note: exact subscription and execution order depends on the transaction manager and API. Test actual exception types emitted by your driver. MongoDB attaches transient transaction error / unknown commit result labels under specific conditions; never treat every network failure as safe to replay an entire transaction.

### 13.3. Do Not Retry Half a Transaction and Break Invariants

Suppose a transaction runs:

```text
1. INSERT Order
2. INSERT OutboxEvent
3. COMMIT
```

Retrying step 2 alone when step 1's outcome is unknown can yield invalid state. Define the **unit of retry** clearly as the logical command and transaction, or use receipts to detect already-completed work. Never stack retries across SDK, repository, service, and HTTP gateway without knowing total attempts.

### 13.4. Timeout + Retry Can Spawn Zombie Work

An HTTP request timing out while a fresh subscriber retries as the old DB request finishes can create two competing writes. Client signal cancellation **is not a fencing token**.

When workflows use temporary leases or locks:

- Attach a stable **operation ID**.
- Enforce fencing tokens/versions on the target resource.
- Prevent stale workers from committing expired state after a new worker starts.
- Design dedup/compensation if side effects cannot be aborted.

### 13.5. Place `onErrorResume` After the Transaction When Mapping Errors to HTTP

Example:

```java
return orderWriter.create(command)
    .onErrorResume(DuplicateOrderException.class,
        error -> resolveExistingReceipt(command.operationId()))
    .onErrorMap(this::toPublicError);
```

If `orderWriter.create()` encapsulates the transaction and completes only after proper commit/rollback semantics, the API layer can translate select errors into domain responses. However, `resolveExistingReceipt` must read authoritative state to separate successful duplicates from conflicts; never treat every duplicate as success.

**Never swallow an outbox write error inside a transaction** by returning `Mono.empty()`, because the manager will see a successful stream completion and commit the remaining work.

## 14. Consistency and Transaction Rules Across the Four Stores

### 14.1. Four Stores, Four Guarantee Models

| Store | Common Async Tools | Primary Atomicity/Transaction Guarantees | Limits to Remember |
|---|---|---|---|
| MongoDB | `ReactiveMongoTemplate`/Repository, reactive driver | Single-document atomicity and multi-document transactions on supported topologies | Transaction/session scope, read/write concerns; never covers other stores |
| Redis | `ReactiveRedisTemplate`/Lettuce | Atomic commands, Lua, or `MULTI/EXEC` within Redis support | No SQL rollback; TTL/failover; not distributed ACID |
| Cassandra | `CqlSession.executeAsync`, reactive template/repository | Atomicity/consistency per row/partition/statement, LWT for conditional invariants | Never assume general multi-partition ACID transactions |
| Neo4j | `ReactiveNeo4jClient`/Repository, reactive driver | Graph transactions within Neo4j database | Session/transaction lifecycle, retries; never covers MongoDB/Redis/Cassandra |

**API call ordering** never creates cross-store atomicity, even when chained inside one Reactor pipeline.

### 14.2. `Mono.when` Is Not Two-Phase Commit

```java
return Mono.when(
    mongoWriter.writeOrder(order),
    redisWriter.invalidateCache(order.id()),
    cassandraWriter.insertAudit(order),
    neo4jWriter.addOrderEdge(order)
);
```

This pipeline can run multiple writes concurrently. If one `Publisher` fails, Reactor cancels the others per operator semantics, yet **cancellation cannot undo already-committed side effects**. The outcome can be:

```text
MongoDB   -> Order committed
Redis     -> Cache invalidated
Cassandra -> Audit not written
Neo4j     -> Edge committed
Mono.when -> onError
```

Thus `Mono.when` is not a "four-store transaction." Use source transactions + outbox and idempotent consumers.

### 14.3. MongoDB Transaction + Outbox

Architectural diagram:

```mermaid
flowchart TD
    A[HTTP Order command] --> B[Stable operation ID]
    B --> C[MongoDB reactive transaction]
    C --> D[Order + OutboxEvent]
    D --> E[Commit / resolve unknown outcome]
    E --> F[Outbox relay]
    F --> G[Redis cache invalidation]
    F --> H[Neo4j graph projection]
    F --> I[Cassandra audit projection]
    G --> J[Retry / reconcile]
    H --> J
    I --> J
```

Outbox relays can redeliver events; consumers must:

- Use event IDs and revisions to deduplicate.
- Enforce stable keys and store-specific conditional/uniqueness guards.
- Support replay/out-of-order policies and DLQs.
- Checkpoint only after outcomes are durably processed.
- Run reconciliation jobs to repair missed projections.

### 14.4. Command Receipt State Model

A business receipt can contain:

```text
operationId    = op-20261129-42
aggregateId    = order-o-42
status         = IN_PROGRESS | COMPLETED | REJECTED
payloadHash    = SHA256(canonical command)
sourceRevision = 7
updatedAt      = source timestamp
```

Rules:

1. Reusing an `operationId` with a **different payload** must be rejected.
2. `COMPLETED` operations can return the persisted result.
3. `IN_PROGRESS` operations require lease/recovery policies rather than infinite retries.
4. Unknown timeout errors must query the receipt/source to resolve.
5. Receipt retention must exceed the documented retry/replay window.

If these fields live in Redis with a TTL, remember they can expire/evict and are **insufficient alone** as durable financial command receipts.

### 14.5. Projection Consistency Differences

Example:

```text
MongoDB Order = CREATED (committed at T0)
Redis cache   = old value until T0+1s
Neo4j edge    = absent until T0+3s
Cassandra log = visible per CL at T0+2s
```

This can be a **valid** state if the system documents eventual consistency/lag SLAs for projections. Yet if an API returns `ORDER_NOT_FOUND` solely because the Neo4j edge is missing, it mistakes "projection lag" for "nonexistent Order." Base business decisions on the source of truth and document read-model freshness.

### 14.6. When Are Sagas/Compensation Needed?

For workflows spanning multiple datastores that are **each authoritative for a slice** (e.g., Order in MongoDB, external payment provider, inventory in Cassandra), simple outbox projections do not enforce cross-system invariants. A **saga** may be required:

```text
CREATE_ORDER -> RESERVE_STOCK -> CHARGE_PAYMENT -> CONFIRM_ORDER
                     |                  |
                  rollback/          refund/
                  release           compensate
```

Steps require:

- Command IDs/idempotency keys.
- Clear state machines and durable logs.
- Retry budgets, timeouts, confirmation/correction.
- Compensation semantics (not ACID rollback).
- Observability for stuck states and manual reconciliation.

A reactive pipeline is **I/O orchestration**, not a distributed transaction protocol.

## 15. Streaming, Cursors, and HTTP Request Boundaries

### 15.1. Never Return a Stream Bound to a Closed Session

An endpoint may return:

```java
Flux<EventDto> readEvents(String tenantId, String userId);
```

If queries to MongoDB/Cassandra/Neo4j return lazy cursors, **keep resources valid for the entire consumption duration**, not just while `readEvents` returns. With Spring-managed reactive repositories/templates, the driver/framework typically binds cursors to the `Publisher`; with raw sessions/cursors, use `usingWhen` or proper lifecycle APIs.

Long-lived streaming endpoints:

- Can hold connections/cursors for minutes.
- Face slow or disconnecting clients.
- Can see authentication/authorization revoked mid-stream.
- Can exhaust pools if clients hold open transactions too long.

For large datasets, **cursor/checkpoint pagination** usually fits better than keeping a transaction/cursor open for the user's whole session.

### 15.2. Never Span a Database Transaction Across HTTP Streaming Time

Suppose an endpoint streams 10,000 records in a `Flux` while the HTTP client consumes 1 item/s. If the transaction commits only when the `Publisher` finishes, the transaction stays open for **hours**, holding locks/snapshots/resources and risking timeouts.

Alternatives:

1. Query small DTOs/pages in short read transactions.
2. Build snapshots/materialized read models for reports.
3. Use bounded-lifetime paging state/cursors in the API.
4. If strong multi-page read consistency is required, design an explicit snapshot/continuation protocol rather than treating an HTTP stream as one DB transaction.

### 15.3. Cursors Are Not Lists

Anti-pattern:

```java
Mono<List<EventDto>> all = repository.findAllByTenantId(tenantId)
    .collectList();
```

If a tenant has 20 million events, `collectList()` causes OOM even though the database driver streams non-blockingly. Reactive streaming **saves no memory** if downstream collects every element.

Prefer:

- `take(maxResults)` paired with database-level query limits.
- `buffer(100)` when chunk processing is truly needed, with bounded concurrency.
- Paged APIs with deadlines and cursors.
- Export jobs writing chunk-by-chunk to durable sinks rather than building one huge in-memory `List`.

### 15.4. Data Changes Between Pages

MongoDB, Cassandra, Neo4j, and Redis have different pagination semantics. If inserts/deletes happen between page 1 and page 2:

- Offset pagination can duplicate or skip items.
- Driver continuation tokens/cursors are not necessarily immutable snapshots.
- Transactional snapshots carry cost and time limits.
- Expired/invalid tokens must fail transparently.

Define the API contract: "latest eventually consistent list" vs "point-in-time snapshot," sort fields/tie-breakers, and cursor TTL. **Never promise exactly-once page traversal simply because `Flux` is used.**

### 15.5. Cancellation on HTTP Disconnect

When a client disconnects, the server can cancel the response `Publisher`. Commands already sent to the database may still complete. For read-only queries, clean up resources; for write transactions, enforce timeouts/rollback policies and idempotency/unknown-outcome resolution. For outbox relays/long-running consumers, **never tie durable background work to a short-lived HTTP connection lifecycle** if work must continue after disconnect.

## 16. Observability and Operational Failure Management

### 16.1. Track State, Not Just Request Duration

| Observation Area | Metrics / Questions |
|---|---|
| Client pools | Active/idle connections, pending borrows, pool timeouts, connection lifetimes |
| Reactive streams | Subscriptions, cancellations, errors, completions, in-flight operations |
| Transactions | Begun, committed, rolled back, commit failures, unknown outcomes, duration |
| Session cleanup | Sessions opened/closed, close errors, unexpectedly retained resources |
| Backpressure | Buffer depth, overflows, paused sources, hot producers, demand saturation |
| Retries | Attempts by reason, cumulative latency, retry budget exhaustion |
| MongoDB | Transaction duration, conflicts, driver pool, replica set health |
| Redis | Latency, command queues, connections/failovers, evictions/expirations |
| Cassandra | In-flight requests, coordinator latency, timeouts, LWT contention |
| Neo4j | Active transactions, pool waits, query time, page cache/DB hits |
| Cross-store | Outbox lag, queue age, DLQ, projection revision lag, reconciliation failures |

Never attach `userId`/`operationId` as per-request metric labels: cardinality explodes and risks leaking data. Use low-cardinality labels like service, datastore, operation type, error class, tenant tier, and sampled trace IDs per policy.

### 16.2. Transaction Duration and Connection Pools Are Coupled

An estimate via **Little's Law**:

\[
\text{average in-flight operations}
\;\approx\;
\text{arrival rate per second}\times
\text{average operation duration in seconds}.
\]

For example, 500 requests/s holding connections for 0.1 s averages roughly 50 operations in flight in steady state. If latency rises to 0.5 s, the estimate climbs to 250. **Never use this example as a rigid pool-sizing formula**, since request mix, multiplexing, server processing, percentiles, timeouts, and concurrency per connection differ.

Holding a transaction open during external HTTP calls inflates duration far beyond DB I/O itself. Shortening transaction scope usually matters more than enlarging pools.

### 16.3. Pool Exhaustion Runbook

1. Identify which datastore and resource type: Mongo sessions, Neo4j sessions, Redis connections, or Cassandra driver pool.
2. Measure active/pending/idle counts, in-flight requests, timeouts, and cancellations.
3. Hunt for overly long-lived transactions/cursors.
4. Check for `collectList()` on large streams, excessive `flatMap` concurrency, and unbounded queues.
5. Audit manual `subscribe()` calls or `usingWhen` missing error/cancel cleanup.
6. If blocking calls sit on the event loop, isolate them and measure impact.
7. Throttle upstream concurrency and pause consumers/brokers when needed.
8. Check whether the database server is overloaded or hitting hot partitions.
9. Recover in order: cut errors/retries, drain queue lag, restore p99, stabilize active sessions.
10. Add fault-injection tests catching leaks before future rollouts.

**Never just raise pool size mid-incident**: more connections can worsen server contention and extend downtime.

### 16.4. Runbook When Transaction "Succeeded" Yet Data Is Wrong

Symptom:

```text
HTTP 200, MongoDB Order exists,
yet OutboxEvent is missing or Neo4j/Redis is un-updated.
```

Inspect:

- Was the outbox really inside the **same MongoDB transaction**?
- Did `onErrorResume(Mono.empty())` mask an outbox failure?
- Did a detached `subscribe()` perform an audit write?
- Was the right `ReactiveTransactionManager` wired and the publisher Spring-proxy-managed?
- Did a raw driver API bypass the transactional session?
- Was async projection lag expected while the business contract promised too much synchronicity?
- Were events replayed/out-of-order or idempotency receipts broken?

Never jump to "Reactor lost data"; verify transaction scope and actual write paths first.

### 16.5. Runbook When a Timeout Causes Duplicates

1. Locate the logical `operationId` and all attempts.
2. Determine whether the timeout fired at client, proxy, driver, or server.
3. Check when the server committed/acked if telemetry exists.
4. Check whether retries minted new UUIDs/keys or repeated non-idempotent updates.
5. Read receipts/source-of-truth by business key; never repair state from stale caches.
6. Add uniqueness/conditional guards and consumer deduplication.
7. Test post-commit ACK loss, not solely pre-send timeouts.

Represent indeterminate outcomes clearly in logs/state machines rather than forcing `FAILED_NOT_APPLIED` without proof.

### 16.6. Shutdown Must Be Ordered

On application shutdown:

```text
1. Stop accepting new jobs/HTTP writes where possible.
2. Pause upstream/brokers and stop scheduling new subscriptions.
3. Give in-flight operations a bounded drain window to finish.
4. Cancel/release remaining streams per policy.
5. Flush/checkpoint durable outbox/retry queues per contract.
6. Close client pools/Drivers/CqlSession once no operations remain.
```

Closing `MongoClient` or Neo4j `Driver` while active streams run causes errors and unknown outcomes. Never promise all requests finish if a pod gets `SIGKILL`/crashes; outboxes, idempotency, and recovery must survive ungraceful stops.

## 17. Security in Asynchronous Sessions and Tracing Contexts

### 17.1. Never Mix Tenants Across Subscriptions

A Tenant A request must never use a MongoDB/Neo4j session holding Tenant B state. Anti-patterns:

```java
static String currentTenant;           // Wrong: shared mutable.
static Object currentTransaction;       // Wrong: shared state.
static ThreadLocal<String> TENANT = new ThreadLocal<>(); // Fails across thread hops.
```

Use **authenticated principals**, explicit tenant parameters, framework-contract Reactor Security Context, and per-datastore query filters/permissions. Singleton `Driver`/`CqlSession` instances are shared safely, yet **transaction state or tenant-specific authorization context** must never be shared arbitrarily.

### 17.2. Never Put Secrets or Raw Payloads in `Context` or Logs

Reactor `Context`, MDC, and tracing baggage **are not secret vaults**. Never store full JWTs, passwords, API keys, raw payment payloads, or customer PII. When logging session/transaction failures, redact connection strings and bind parameters per policy.

### 17.3. Timeouts/Rollbacks Do Not Revoke Access

If a user loses permissions while a long-running stream is open, an already-read transaction or lingering cursor may still hold results. For sensitive resources:

- Limit stream lifetimes.
- Re-check authorization before critical actions.
- Keep permission cache TTLs short.
- Enforce revocation and auditing protocols per business rules.

Canceling an HTTP response does not purge data from caches, audit logs, or projections. Transaction lifecycles and privacy deletion are distinct concerns.

## 18. Testing Resource Lifecycles, Context, Transactions, and Cancellation

Tests asserting only `onNext` values are insufficient. Verify **resources are released**, cleanup errors propagate, transactions roll back, retries do not multiply side effects, and downstream cancellation leaks nothing.

### 18.1. `StepVerifier` for Completion + Cleanup

`reactor-test` provides `StepVerifier` to assert `Publisher` signals. Self-contained example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ResourceLifecycleTest {
    @Test
    void closesOnceAfterSuccessfulStream() {
        AtomicInteger opened = new AtomicInteger();
        AtomicInteger closed = new AtomicInteger();

        Flux<String> stream = Flux.usingWhen(
            Mono.fromSupplier(() -> {
                opened.incrementAndGet();
                return "session-1";
            }),
            session -> Flux.just("a", "b"),
            session -> Mono.fromRunnable(() ->
                closed.incrementAndGet()),
            (session, failure) -> Mono.fromRunnable(() ->
                closed.incrementAndGet()),
            session -> Mono.fromRunnable(() ->
                closed.incrementAndGet())
        );

        StepVerifier.create(stream)
            .expectNext("a", "b")
            .verifyComplete();

        assertEquals(1, opened.get());
        assertEquals(1, closed.get());
    }
}
```

In this test the resource is just a String marker. The goal is verifying **`usingWhen` structure**, not simulating MongoDB transactions. Real drivers require measuring connections/sessions in integration tests.

### 18.2. Testing the Error Branch

```java
Flux<String> stream = Flux.usingWhen(
    resourceFactory.open(),
    session -> session.readKeys()
        .concatWith(Mono.error(
            new IllegalStateException("injected failure"))),
    AsyncSession::closeAsync,
    (session, failure) -> session.closeAsync(),
    AsyncSession::closeAsync
);
```

Assume `resourceFactory` returns instrumented sessions. Tests must verify:

1. Upstream emits the injected failure.
2. Error cleanup branch runs on the **exact session**.
3. No session leaks after completion.
4. If cleanup also fails, the resulting exception is logged/alerted properly (without swallowing root cause).

Never slap `onErrorResume(Mono.empty())` across the pipeline in a test and treat `verifyComplete()` as proof the write succeeded.

### 18.3. Testing Cancellation

For a multi-item stream:

```java
Flux<String> first = keyReader.readKeys(factory)
    .take(1);

StepVerifier.create(first)
    .expectNextCount(1)
    .verifyComplete();
```

`take(1)` cancels upstream after the first item; tests must verify cancellation cleanup via instrumentation/connection pools and **await async cleanup confirmation if it finishes after the cancel signal**. Never blindly assert `closeAsync` finishes synchronously across every driver.

Add another test where the subscriber explicitly cancels before the first element; verify sessions/transactions are released and no cursor lingers beyond budget.

### 18.4. `Context` Across Scheduler Switches

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class ContextTest {
    @Test
    void tenantComesFromSubscriberContext() {
        Mono<String> result = Mono.deferContextual(view ->
                Mono.just(view.get("tenantId")))
            .publishOn(Schedulers.parallel())
            .contextWrite(Context.of("tenantId", "t-7"));

        StepVerifier.create(result)
            .expectNext("t-7")
            .verifyComplete();
    }
}
```

This test shows Reactor `Context` does not require **the same Java thread** to read values, yet it **does not verify authorization**. Pair with integration tests using real security principals and tenant-scoped database queries.

### 18.5. Virtual Time for Backoff

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class RetryTest {
    @Test
    void retriesBoundedly() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
            Mono.defer(() -> {
                if (attempts.incrementAndGet() < 3) {
                    return Mono.error(
                        new IllegalStateException("transient"));
                }
                return Mono.just("ok");
            }).retryWhen(Retry.fixedDelay(2, Duration.ofSeconds(1))))
            .thenAwait(Duration.ofSeconds(2))
            .expectNext("ok")
            .verifyComplete();

        org.junit.jupiter.api.Assertions.assertEquals(
            3, attempts.get());
    }
}
```

This tests **subscribe/retry counts under a virtual clock**, not proving retrying a database write is safe. Add fixed operation IDs and database-backed tests ensuring **no duplicate side effects** when responses are lost.

### 18.6. Transaction Integration Test Matrix

| Test | Environment | Must Verify |
|---|---|---|
| MongoDB commits two writes | Matching replica set/sharded test | Both `Order` and `Outbox` exist |
| MongoDB outbox insert fails | Same-session transaction | Both `Order` and `Outbox` roll back or obey contract |
| MongoDB transaction cancellation | Controlled timeout/disconnect | Cleanup occurs, outcome reconciled |
| MongoDB unknown commit ACK | Fault injection cutting after commit | Stable IDs/receipts; no duplicate orders |
| Neo4j two relationship writes | Neo4j test instance | Transaction creates both or rolls back |
| Neo4j writer with cycles/supernodes | Representative large graph | Bounded results/timeouts |
| Redis `SET NX TTL` | Matching Redis test | Two writers never hold lock simultaneously under normal conditions |
| Redis lease expires | Stale worker keeps running | Fencing/idempotency blocks stale side effect |
| Cassandra LWT duplicate insert | Cassandra test instance | One logical receipt applied; inspects `wasApplied()` |
| Cassandra timeout | Controlled network fault | Unknown outcome never treated as unwritten |
| Cross-store MongoDB + Redis failure | Mongo commits, Redis down | Outbox/replay repairs cache; never pretends Mongo rolled back |
| Two subscribers to same `Mono` | Cold write source | Understands duplicate executions; business dedup works |
| Pipeline with inner `subscribe()` | Fake/stub services | Test catches side effect escaping transaction |
| Wrong `ReactiveTransactionManager` | Multi-DB Spring config | Transaction never binds wrong resource |
| Pool exhaustion | Many slow/canceled `Flux`es | Bounded concurrency, cleanup, and alerts trigger |

### 18.7. Fakes/Mocks Do Not Prove Transaction Semantics

A mocked repository can return `Mono.just(order)` without any MongoDB session. That test cannot verify transaction rollback or proper session binding. MongoDB integration tests must run on a transaction-capable topology (e.g., Testcontainers replica set), Neo4j tests on a compatible server/harness, and Cassandra/Redis tests with matching features.

Never use a Redis mock to claim proof of lease/failover atomicity. Never use a local Cassandra fake to assume LWT behavior under concurrent coordinators matches production.

### 18.8. Testing Event-Loop Blocking

In WebFlux/Netty, unexpected calls like:

```java
Thread.sleep(1000);
future.get();
mono.block();
synchronousDatabaseQuery();
```

in the reactive request path tie up event-loop threads. Use profiling/BlockHound in test environments where supported (matching JDK/version), measuring stalled event loops and scheduler timing. Never wait until production p99 spikes to discover an interceptor or logging callback performs blocking I/O.

### 18.9. Invariant-Based Tests, Not Just `onNext` Counts

For an Order creation command, assert:

```text
1 logical operationId
  -> at most 1 authoritative Order
  -> at most 1 committed OutboxEvent for command
  -> eventual Redis/Neo4j/Cassandra projections at exact revision
  -> zero leaked sessions/transactions
```

A test asserting only `expectNextCount(1)` misses Orders created twice through retries or Redis counters double-incremented.

## 19. Common Design Mistakes

### 19.1. `Publisher` Lifecycle and Cleanup

| Mistake | Why Wrong | Fix |
|---|---|---|
| Open session in method, close in `finally`, return `Mono` | `Publisher` can run after session closed | Acquire/release per subscription with `usingWhen` or transaction manager |
| Use `doOnComplete` to close | Skipped on error/cancel | Use full three-branch resource scope |
| Call `session.closeAsync().subscribe()` in `doFinally` | Detached cleanup subscription; poor error/ordering control | Compose async cleanup with `usingWhen` |
| Share one MongoDB `ClientSession` across all requests | Mixes transaction state; concurrency-unsafe | Per-logical-transaction session |
| Close singleton `MongoClient`/`CqlSession` per call | Pool churn, handshakes, in-flight failures | App-scoped client/top-level session |
| Share static Neo4j `Session` | Race/broken resource lifecycle | Singleton `Driver`, short-lived sessions |
| Return raw cursor after closing transaction | Stream needs expired resource | Consume/stream inside resource scope |
| `collectList()` on millions of documents | OOM despite reactive upstream | Paging/streaming/bounded windows |
| Forget cancellation cleanup | Pool leaks on client disconnect/`take(1)` | Test complete/error/cancel |

### 19.2. Context and Execution

| Mistake | Consequence | Fix |
|---|---|---|
| Custom `ThreadLocal` holding transaction in reactive chain | Scheduler shifts lose or mix state | `ReactiveTransactionManager`/Reactor `Context` |
| Using Reactor `Context` as large cache or secret store | Memory/privacy risk; awkward propagation | Keep `Context` small, immutable, controlled |
| Putting untrusted HTTP header tenant into `Context` | Cross-tenant access | Authenticate principal, domain authorization |
| Calling `subscribe()` inside service | Detaches work from lifecycle/transaction | Compose `Publisher` and return |
| Calling `block()` on WebFlux event loop | Thread starvation and deadlock risk | Reactive flows or `boundedElastic` for legacy blocking |
| `Mono.just(blockingCall())` | Blocking runs before subscription | `fromCallable` + `boundedElastic` or real reactive driver |
| Assuming `publishOn` creates DB transactions | No commit/rollback | `ReactiveTransactionManager`/`TransactionalOperator` |
| Calling `Mono.fromFuture(alreadyStartedFuture)` cold | I/O ran before subscription | `Mono.defer` around async call |

### 19.3. Transactions, Retries, and Data

| Mistake | Consequence | Fix |
|---|---|---|
| `@Transactional` returning `Mono` without reactive manager | Broken/no-op transaction | Wire proper manager and test transactions |
| Self-invocation to `@Transactional` method | Spring proxy may miss interception | Call through bean/proxy or `TransactionalOperator` |
| `Mono.when` for two Mongo writes in one transaction | Concurrent ops on one session unsupported | Sequence via `then`/`flatMap` |
| `onErrorResume(Mono.empty())` hiding outbox errors | Order commits without event | Propagate mandatory errors to manager |
| Same `Mono` subscribed twice without dedup | Two logical attempts, duplicate side effects | Stable IDs, transactions/idempotency receipts |
| Retrying `$inc`, Redis `INCR`, Cassandra counter on timeout | Multiplies side effects | Event ledger/conditional updates |
| Generating new UUID inside each retry | One command creates multiple Orders | Mint ID before retries, store receipts |
| Treating cancellation as confirmed rollback | Server may have committed | Unknown-outcome resolution |
| Treating Cassandra `CqlSession` like Mongo transaction session | Confused lifecycle and ACID guarantees | Singleton `CqlSession`, scoped LWT |
| Treating Redis `MULTI/EXEC` as cross-store transaction | Partial cross-store state | Outbox/saga/reconciliation |
| Treating Neo4j `MERGE` as whole-workflow exactly-once | External side effects still duplicate | Constraints, operation IDs, consumer dedup |
| One Spring `@Transactional` spanning all four stores | No automatic distributed ACID | Source of truth, outbox, and sagas where needed |
| Retrying inside an already-aborted transaction | Transaction is invalid | Retry whole transaction outside boundary with guards |

### 19.4. Performance, Operations, and Security

| Mistake | Consequence | Fix |
|---|---|---|
| Unbounded `flatMap` under heavy traffic | Pool saturation/OOM/retry storms | Cap concurrency, queues, backpressure |
| Global `concatMap` for all user events | One slow key stalls everyone | Per-key ordering/partitioned processing |
| Unbounded buffers without pausing broker | Unbounded memory growth | Bounded queues + source backpressure |
| Raising pool size for database hot partitions | Worsens server contention | Measure key skew, capacity, and latency |
| Holding transaction open during HTTP payment call | Long locks and pool contention | Sagas + short separate DB transactions |
| Logging full DB URI or JWT on failure | Secret/PII leak | Redaction, structured metrics, least privilege |
| Ignoring cleanup errors/cancellations | Leaks appear only under load | Terminal signal metrics and resource counts |
| Closing driver with in-flight requests | Unknown writes spike on shutdown | Graceful drain + durable recovery |

## 20. Hands-On Exercises

### Exercise 1 — Spot Premature Session Closing

Given:

```java
Mono<String> load() {
    SessionHandle s = factory.open();
    try {
        return s.readOne();
    } finally {
        s.close();
    }
}
```

1. Explain the order of **assembly, return, close, subscribe**.
2. Predict what happens when `readOne()` is a cold `Publisher`.
3. Rewrite using `Mono.usingWhen` with complete/error/cancel cleanup.
4. Write a `StepVerifier` test verifying the session closes strictly once.
5. Add cases for `take(1)` and canceling before the first item.
6. Explain why a fake test with `Mono.just("ok")` does not prove a real driver manages sessions properly.

### Exercise 2 — Spring Reactive Transaction: Order and Outbox

System uses a MongoDB replica set:

```text
Order {
  orderId, tenantId, state, version
}
OutboxEvent {
  operationId, orderId, type, revision
}
```

1. Configure `ReactiveMongoTransactionManager` and `TransactionalOperator`.
2. Write a method returning `Mono<OrderReceipt>` inserting `Order` then `Outbox`.
3. Do not call `subscribe()` inside the method.
4. Inject an `Outbox` insert failure and verify the whole transaction rolls back.
5. Try `onErrorResume(Mono.empty())` inside the transaction and explain the hazard.
6. Subscribe twice to the returned `Mono`; what business keys/constraints prevent duplicates?
7. If commit ACK is lost, design receipt lookup by `operationId` to resolve.

### Exercise 3 — `Context` Across `publishOn`

A request carries `tenantId` and `correlationId`:

1. Use `Mono.deferContextual` to read both values.
2. Insert `publishOn(Schedulers.parallel())` between steps.
3. Test with `StepVerifier` confirming `Context` remains intact.
4. Swap in `ThreadLocal` and demonstrate what breaks.
5. Show why `tenantId` must be checked against the principal, never raw headers.
6. For external `CompletableFuture` calls outside Reactor, explain when a context-propagation bridge is required.

### Exercise 4 — Cancellation and Timeout

Suppose:

```text
T1  MongoDB write sent.
T2  Server may commit.
T3  HTTP client disconnects.
T4  Publisher is canceled.
T5  User re-sends the same POST.
```

1. Why is `cancel` not confirmation of rollback?
2. Propose an operation ID and receipt.
3. Add `timeout(2s)` and driver timeouts; contrast them.
4. Write a fault-injection test dropping the ACK after commit.
5. If the command uses `$inc`, why is retrying dangerous?
6. Design an API returning an indeterminate status and letting clients poll status by `requestId`.

### Exercise 5 — Backpressure and Hot Keys

A Kafka consumer receives 50,000 events/s while Cassandra handles 10,000 writes/s for the current payload:

1. Write a pipeline using `flatMap(command -> write(command), 16)`.
2. Measure in-flight requests and queue age.
3. Propose how to pause partitions and avoid premature offset commits.
4. Why does adding `onBackpressureBuffer(1_000_000)` fail to solve sustained rate mismatch?
5. If one Cassandra partition key receives 80% of traffic, list solutions beyond adding threads.
6. If events for the same aggregate must stay ordered, what flaw does a global `concatMap` have?

### Exercise 6 — Redis Lease and Fencing

Two workers race to execute a sync task:

1. Use `setIfAbsent(key, operationId, TTL)` to acquire a lease.
2. Simulate Worker A stalling longer than TTL while Worker B acquires a fresh lease.
3. Show both workers can believe they hold ownership briefly.
4. Propose fencing/version guards at the authoritative store.
5. Implement release strictly when the stored value matches the old owner's `operationId` (atomic op), avoiding deleting another owner's lease.
6. Explain why a Redis lease does not merge MongoDB + Neo4j into one transaction.

### Exercise 7 — Cassandra Async Bridge

With `CqlSession.executeAsync(BoundStatement)`:

1. Write `Mono.defer(() -> Mono.fromCompletionStage(...))` in Java.
2. Contrast with creating the `Future` before `Mono.fromCompletionStage(future)`.
3. Test 0, 1, and 2 subscriptions and count actual requests.
4. For `INSERT ... IF NOT EXISTS`, read `AsyncResultSet.wasApplied()` properly.
5. Inject a timeout after the coordinator receives the command; explain unknown outcomes.
6. Design multi-page reading without collecting all rows into RAM.
7. Explain why `CqlSession` is not a per-request transaction-scoped object.

### Exercise 8 — Neo4j Graph Writes in a Reactive Transaction

A use case needs:

```text
(User)-[:PLACED]->(Order)-[:CONTAINS]->(Product)
```

1. Write two parameterized Cypher queries with business identity constraints.
2. Compose both queries sequentially inside one reactive Neo4j transaction.
3. Avoid `Mono.when` running both writes concurrently on the same session transaction.
4. Inject an error in the second query and verify full unit rollback.
5. Simulate retry after timeout and verify no unintended duplicate edges.
6. With `Order` authoritative in MongoDB, explain why the Neo4j transaction still does not commit MongoDB.

### Exercise 9 — Transactions Across Four Stores

Architecture:

```text
MongoDB: Order + Outbox (authoritative)
Redis: Order cache
Cassandra: Audit event timeline
Neo4j: User-Order graph
```

1. Draw transaction boundaries.
2. Explain what goes wrong using `Mono.when` across all four writes.
3. Design the outbox event and `sourceRevision`.
4. Define idempotent consumers per store.
5. When Redis fails while Neo4j succeeds, how does the system recover?
6. When Cassandra events arrive out of order, how is state stored/rebuilt?
7. If an Order is deleted at revision 8 while revision 7 arrives late, prevent projection resurrection.
8. Design DLQ, checkpoint, and reconciliation policies.

### Exercise 10 — Blocking Bridge and Resource Measurement

A service uses the synchronous MongoDB driver inside Spring WebFlux:

1. Point out the bug in `Mono.just(syncClient.findById(...))`.
2. Fix with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`.
3. Measure event-loop stalls, `boundedElastic` queues, and p99 latency.
4. Migrate to a genuine reactive driver and compare resource behavior.
5. Explain why `boundedElastic` does not automatically create reactive MongoDB transactions.
6. Measure active Mongo clients/connections before and after the fix.

### Exercise 11 — Preparing an Integration Test Suite

Build a matrix of at least 12 cases covering:

1. Complete cleanup.
2. Error cleanup.
3. Cancel cleanup.
4. Duplicate subscription.
5. Concurrent transaction conflict.
6. Unknown commit result.
7. MongoDB outbox rollback.
8. Neo4j graph rollback.
9. Redis lease expiry/fencing.
10. Cassandra LWT condition false.
11. Queue/backpressure under overload.
12. Multi-tenant Context isolation.

For each case, specify setup, fault injection method, observable metrics, expected database state, and cleanup evidence. Tests must run on **semantically valid topologies**; mocks alone cannot prove transaction correctness.

### Self-Check Questions

1. What is the difference between assembly and subscription?
2. Can subscribing twice to a cold `Publisher` trigger two writes?
3. Why does `try-with-resources` around a `Mono`-returning method close sessions too early?
4. Which cleanup branches does `usingWhen` support?
5. Does `doFinally` automatically await a cleanup `Publisher`?
6. Why does cancellation not prove a mutation never reached the database?
7. Should `MongoClient` be instantiated per HTTP request?
8. Why does Cassandra `CqlSession` have a different lifecycle from MongoDB `ClientSession`?
9. How does Reactor `Context` differ from `ThreadLocal`?
10. Where does Spring's reactive transaction manager bind the transaction?
11. Has an unsubscribed `@Transactional` `Publisher` committed yet?
12. Why can self-invoking a `@Transactional` method bypass interception?
13. Why does calling `subscribe()` inside a service break transaction composition?
14. What can `onErrorResume(Mono.empty())` inside a Mongo transaction cause?
15. Why avoid `Mono.when` for two Mongo operations sharing one transaction?
16. How does placing `retryWhen` outside a transaction differ from placing it inside?
17. Why can retrying Redis `INCR` after a timeout produce wrong counts?
18. What does `SET NX` with TTL guarantee and what does it not?
19. Does Cassandra LWT replace multi-document ACID transactions?
20. How does a singleton Neo4j `Driver` differ in lifecycle from a Neo4j `Session`?
21. What does `flatMap(concurrency)` limit and what does it not limit?
22. Why can `collectList()` cause OOM even on a non-blocking `Flux`?
23. Does `publishOn` turn a sync driver into a reactive driver?
24. When is `boundedElastic` appropriate as a transitional measure?
25. Does reactive cancellation roll back an executed Redis command?
26. Why is transactional outbox preferable to dual-writes?
27. When the Neo4j projection lacks an edge, can you conclude the MongoDB Order does not exist?
28. What should be measured when a connection pool exhausts?
29. Why must a source `operationId` stay constant across retries?
30. What must integration tests prove beyond `StepVerifier.expectNextCount(1)`?

## 21. Implementation Checklist and Conclusion

### 21.1. Design Workflow for an Asynchronous Transactional Operation

```mermaid
flowchart TD
    A[Business command + stable operation ID] --> B[Choose source of truth / transaction scope]
    B --> C[Choose driver/reactive API matching datastore]
    C --> D[Singleton Client/Driver and pool settings]
    D --> E[Subscription-scoped resource acquisition]
    E --> F[Compose operations, no manual subscribe]
    F --> G[Transaction boundary + version/condition guard]
    G --> H[Complete / error / cancel cleanup]
    H --> I[Retry budget, timeout, unknown-outcome resolution]
    I --> J[Outbox / idempotent consumers for cross-store]
    J --> K[Integration tests + metrics + runbooks]
```

### 21.2. Resource Checklist

| Question | Implementation Evidence |
|---|---|
| Are top-level Clients/Drivers reused properly? | Spring beans/lifecycle, pool metrics, shutdown hooks |
| When are sessions/transactions opened? | Subscription-scoped acquisition, not eagerly before subscribe |
| Who closes resources? | Clear owner, `usingWhen`/transaction manager |
| Do complete/error/cancel all clean up? | `StepVerifier` and leak integration tests |
| Is any async close manually subscribed? | Code review: no `subscribe` inside `doFinally` |
| Is `ThreadLocal` used for transactions/tenants in reactive chains? | Reactor `Context`/`ReactiveTransactionManager` |
| Are Publishers reused/subscribed multiple times? | Source identity and idempotency tests |
| Are cursors/streams bounded? | Page sizes, max items, deadlines, timeouts |
| Are blocking calls kept off event loops? | Profiling/BlockHound/tests and scheduler config |
| Can slow readers exhaust pools? | Bounded concurrency, duration metrics, cancellation |

### 21.3. Transaction and Retry Checklist

| Question | Implementation Evidence |
|---|---|
| Correct MongoDB/Neo4j transaction manager wired? | Bean config, qualifiers, and rollback integration tests |
| Are parallel ops run on the same session? | Review `Mono.when`/`flatMap` in transactions; sequential order |
| Are errors swallowed before transaction boundary? | Fault injection on outbox write failure |
| Are external side effects inside transaction callbacks? | Outbox instead of inline email/payment/cache updates |
| Is retry outside or inside the transaction? | Operator placement and verified recovery semantics |
| Do Command IDs/revisions remain stable across retries? | Duplicate subscription + ACK-loss tests |
| Do timeouts/cancels have an unknown-outcome policy? | Receipt lookup, conflict resolution, zero duplicate writes |
| Do stores have explicit sources of truth? | Data ownership contract |
| Do cross-store workflows use outbox/saga where needed? | Event schemas, checkpoints, DLQs, reconciliation |
| Do transactions/streams have timeouts and max durations? | Configured budgets and metrics/alerts |

### 21.4. Per-Store Checklist

| Datastore | Verify Before Production |
|---|---|
| **MongoDB** | Replica set/sharded transaction support; read/write concerns; `ReactiveMongoTransactionManager`; session participation; unknown commit outcomes |
| **Redis** | Reactive client API; atomic commands/Lua; TTL/leases; cluster hash slots; failover/eviction; no assumed cross-store rollback |
| **Cassandra** | Singleton `CqlSession`; async stage lifecycle; statement idempotence; CL/LWT; paging; timeouts/unknown writes |
| **Neo4j** | Singleton `Driver`; short-lived sessions/transactions; reactive manager; query result consumption; constraints; graph fan-out |
| **Consumers** | Stable event IDs/revisions; at-least-once retries; out-of-order policies; metrics and reconciliation |

### 21.5. Summary of Differences Across Three Layers

**Layer 1 — Reactive execution:** `Mono`/`Flux` govern when I/O starts, how demand/cancellation propagates, when a `Publisher` terminates, and how async cleanup runs.

**Layer 2 — Database transactions:** MongoDB/Neo4j provide transaction management within their respective scopes; Redis/Cassandra provide atomicity/consistency via their own mechanisms. Transactions do not spill from one store to another across a Reactor chain.

**Layer 3 — Business correctness:** Idempotency, revisions, sources of truth, outboxes, compensation, and reconciliation protect workflows from retries, cancellations, lost ACKs, and cross-store partial success.

All three layers are related yet **non-interchangeable**. A codebase can be completely non-blocking and still break business rules via non-idempotent retries; a pipeline can have proper cleanup yet fail because the transaction manager never bound a raw driver write; a MongoDB unit of work can commit cleanly while the Neo4j projection lags behind.

### 21.6. Principles to Remember

1. **A `Publisher` is not an already-executed result**: receiving a `Mono` does not guarantee I/O ran, and re-subscribing can re-run I/O.
2. **Resources live by subscription/transaction**, not method scope. Clients/Drivers are normally shared; sessions/cursors/transactions are short-lived.
3. **Cleanup must cover complete, error, and cancel**. For async cleanup, use `usingWhen` or framework lifecycles.
4. **Reactive transactions depend on subscriber `Context` and `ReactiveTransactionManager`**, not custom `ThreadLocal`s.
5. **A single-store transaction is not a distributed transaction**: `Mono.when`, `flatMap`, and `@Transactional` do not ensure atomicity across MongoDB, Redis, Cassandra, and Neo4j.
6. **Cancel/timeout does not prove non-commit**. Keep `operationId` and versions/receipts stable, retrying only under safe policies.
7. **Backpressure must exist at boundaries**: cap concurrent operations/queues and measure pool/server capacity rather than just adding threads.
8. **Test both failures and resources**: rollback, conflicts, cancellation, unknown outcomes, tenant context, and DB state must all be evidenced.

**Conclusion:** Managing resources, sessions, and transactions in asynchronous contexts requires treating **subscription lifecycle, database resource lifecycle, and business command lifecycle** as three distinct concerns. In Java systems accessing MongoDB, Redis, Cassandra, and Neo4j, use clients/drivers with proper lifecycles, transaction managers matching each datastore, composed pipelines free of hidden subscriptions, thorough resource cleanup, and controlled backpressure and retries. When synchronizing multiple stores, place the authoritative source and outbox/idempotent consumers at the core of the architecture; **Reactive Streams organizes I/O efficiently, yet transactional correctness must still be safeguarded by data boundaries and test evidence.**
