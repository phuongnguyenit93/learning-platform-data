# Mono, Flux, and When Operations Execute in Spring Data Cassandra

In **Spring Data Cassandra**, a method returning `Mono<T>` or `Flux<T>` typically provides a **description of an asynchronous operation**, not data that has already been fetched. With reactive repositories and `ReactiveCassandraTemplate`, standard publishers are **cold**: Cassandra access is triggered upon **subscription**, and a new subscription can re-execute the CQL statement.

This distinction directly affects application correctness. Without a subscriber, a write operation may **never be sent**; if subscribed twice, the application may **send the same mutation twice**, altering write timestamps, TTLs, or hitting optimistic-locking conflicts. Calling `block()` in WebFlux can stall threads despite using reactive APIs.

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_CASSANDRA** module. We cover the assembly -> subscription -> signals lifecycle, using `Mono`/`Flux` for entities and CQL queries, cold vs. hot publishers, `Mono.defer` and eager futures, retries, paging/backpressure, concurrency limits, consistency, and `StepVerifier` testing.

> **Scope:** Examples target Spring Boot 3.x, Spring Data Cassandra Reactive, and Project Reactor 3.x. Overloads and return types may vary by version; verify against the APIs in your actual dependencies. The `commerce.*` tables are assumed to be pre-created by migrations in the test environment.

## 1. What are Mono and Flux?

Reactive Streams defines these roles: **Publisher** emits data, **Subscriber** consumes data, and **Subscription** coordinates demand and cancellation.

| Reactor type | `onNext` count per subscription | Cassandra scenario |
| --- | --- | --- |
| `Mono<T>` | 0 or 1 element. | `findById`, `selectOneById`, saving a single entity. |
| `Flux<T>` | 0 to many elements. | Event list within a partition, streaming queries. |
| `Mono<Void>` | Emits no user elements; signals completion or error only. | Waiting for an operation to finish without needing returned data. |

Standard signals:

- `onSubscribe(subscription)`: the subscriber receives the subscription handle to request data or cancel.
- `request(n)`: the subscriber signals its current maximum demand.
- `onNext(value)`: emits a non-`null` value.
- `onComplete()`: normal completion, even if no `onNext` was ever emitted.
- `onError(error)`: terminates with an error, mutually exclusive with `onComplete` on that subscription.

`Mono.empty()` means no value, **not `Mono.just(null)`**: Reactor forbids emitting `null` via `onNext`.

```mermaid
flowchart LR
    A["Subscriber"] -->|"subscribe"| B["Publisher Mono / Flux"]
    B -->|"onSubscribe"| A
    A -->|"request(n)"| B
    B -->|"onNext: 0..1 or 0..N"| A
    B -->|"onComplete or onError"| A
```

**Important:** `Mono` and `Flux` describe the number of data signals, **not the number of network requests**. A `Flux` may receive rows across multiple Cassandra pages; a `Mono` may take multiple internal steps to complete an LWT.

## 2. Assembly, subscription, and execution: three distinct moments

A reactive pipeline typically passes through:

1. **Assembly:** calling a repository to build a publisher and chaining `map`, `filter`, `switchIfEmpty`.
2. **Subscription:** WebFlux, `StepVerifier`, a worker, or code calling `subscribe`/`block`.
3. **Execution/signals:** the source publisher starts work, the driver sends CQL, and as results arrive it emits data, errors, or completion.

```java
Mono<OrderById> source = repository.findById(orderId);
Mono<String> status = source
    .map(OrderById::getStatus)
    .defaultIfEmpty("NOT_FOUND");

// These two lines usually only assemble a cold pipeline.
// There is no basis yet to say the SELECT has completed.
```

A subscription in tests can be created via:

```java
// ONLY for illustration at the blocking boundary of a test/CLI.
String value = status.block();
```

`block()` **creates a subscription and blocks the thread**. It is not a tool to use inside WebFlux controllers or on the Reactor event loop.

### 2.1. Do not absolutize the word "lazy"

A method that creates a publisher can still execute **synchronous** code at assembly time: validating arguments, logging, reading metadata, building statements, generating UUIDs, or even calling an eager API if written that way. Thus:

- `repository.findById(id)` usually returns a cold publisher; CQL executes on subscribe.
- `log.info("calling DB")` placed **outside** `Mono.defer` prints when the publisher is assembled.
- The Java driver's `session.executeAsync(statement)` **starts** an async operation when called, even if nobody has awaited the future yet.

Always ask **how the source publisher is constructed**, rather than looking solely at the `Mono` return type.

### 2.2. Timeline diagram

```mermaid
sequenceDiagram
    participant H as HTTP Handler
    participant P as Mono/Flux cold publisher
    participant D as Cassandra Driver
    participant C as Cassandra Cluster
    H->>P: Assembly: repository.findById(...).map(...)
    P-->>H: Return Publisher
    Note over P: SELECT not necessarily sent yet
    H->>P: Framework subscribes
    P->>D: Trigger CQL execution
    D->>C: SELECT by partition key
    C-->>D: Row or empty/error
    D-->>P: Completion
    P-->>H: onNext + onComplete, or onError
```

## 3. Cold publishers: why subscribing twice can run two CQL statements

Cold publishers typically start a fresh execution flow **for each subscriber**.

```java
Mono<OrderById> read = repository.findById(orderId);

// Each block() is a new subscription: may send two SELECTs.
OrderById a = read.block();
OrderById b = read.block();
```

If a write or delete happens between the two reads, `a` and `b` can differ. Do not treat a `Mono` variable as a variable holding cached data.

More dangerous are write operations:

```java
Mono<OrderById> write = repository.save(order);

write.subscribe(); // May send mutation 1st time.
write.subscribe(); // May send mutation 2nd time.
```

- With the same primary key, Cassandra may upsert the same row, yet write timestamps or TTLs can still change.
- With `@Version` or LWT, the second subscription can fail because the new version condition no longer matches.
- If the source generates a different ID per subscription, it can create two rows.
- If there are business side effects, operations may execute twice without idempotency.

**Do not subscribe multiple times as a way to "double-check that an operation ran."** To inspect results, retain/combine signals within a single pipeline or issue an explicit reconciliation query.

## 4. Pure Reactor example proving when a supplier runs

`Mono.defer` creates a new source **on every subscription**.

```java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;

AtomicInteger attempts = new AtomicInteger();

Mono<Integer> source = Mono.defer(() -> {
    attempts.incrementAndGet();
    return Mono.just(42);
});

// Assembly: attempts is still 0.
System.out.println(attempts.get()); // 0

source.subscribe(System.out::println); // Prints 42.
System.out.println(attempts.get());     // 1

source.subscribe(System.out::println); // Prints 42 again.
System.out.println(attempts.get());     // 2
```

This snippet does not connect to Cassandra, yet it accurately demonstrates **resubscription triggering a new execution**.

Distinguish:

| Factory | When value/source creation runs |
| --- | --- |
| `Mono.just(value)` | `value` is already evaluated before the `Mono` is created. |
| `Mono.fromSupplier(supplier)` | The supplier runs upon subscription. |
| `Mono.defer(() -> publisher)` | The publisher factory runs upon subscription. |
| `repository.findById(id)` | Typically builds a cold publisher on method call; CQL executes on subscribe. |
| `Mono.fromCompletionStage(stage)` with an existing `stage` | The stage may already be running; wrapping does not rewind when it started. |

## 5. Configuring reactive Spring Data Cassandra

In a Maven project using the Spring Boot starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra-reactive</artifactId>
</dependency>
```

If HTTP uses WebFlux, add:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

WebFlux **is not required solely to use the Cassandra reactive API**. A background application can use Reactor and reactive repositories without exposing HTTP endpoints.

Illustrative connection configuration:

```yaml
spring:
  cassandra:
    contact-points: node-a.internal:9042,node-b.internal:9042
    local-datacenter: dc1
    keyspace-name: commerce
```

In real systems, add TLS, authentication/secrets, and timeouts per policy. Spring Boot manages `CqlSession` and the appropriate reactive mapping/session beans for your version. Never create/close a session **per subscription**: the session holds connection pools, cluster metadata, and background resources.

### 5.1. Common classes

```java
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import org.springframework.data.cassandra.core.ReactiveCassandraOperations;
import org.springframework.data.cassandra.core.ReactiveCassandraTemplate;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;
```

- **Reactive repository**: entity CRUD and query abstractions.
- **`ReactiveCassandraTemplate`/`ReactiveCassandraOperations`**: entity mapping and explicit reactive Cassandra operations.
- **Async Java driver**: `CompletionStage`/`AsyncResultSet` for low-level CQL operations when needed.

## 6. Query-first schema: single-row Mono, multi-row Flux

Reactive access does not eliminate Cassandra's **partition key** rules.

Single-order lookup table by ID:

```sql
-- Assume the commerce keyspace already exists.
CREATE TABLE commerce.orders_by_id (
    order_id uuid PRIMARY KEY,
    tenant_id text,
    status text,
    total_amount decimal,
    created_at timestamp
);
```

CQL statement:

```sql
SELECT * FROM commerce.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

A single `order_id` is the full primary key, so at most one row matches. Fits `Mono<OrderById>`.

Event log table by tenant/day:

```sql
CREATE TABLE commerce.events_by_tenant_day (
    tenant_id text,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Valid query:

```sql
SELECT * FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25'
LIMIT 50;
```

The pair `(tenant_id, event_day)` is a **composite partition key**; the query can return up to 50 rows, fitting `Flux<TenantEvent>`.

It is wrong to think `Flux` makes the following valid or efficient:

```sql
-- Missing event_day; lacks the table's full partition key.
SELECT * FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42';
```

Do not use `ALLOW FILTERING` to patch a flawed partition key design on large workloads.

## 7. Entity mapping and reactive repositories with Mono

Simple entity:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("tenant_id")
    private String tenantId;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("created_at")
    private Instant createdAt;

    public OrderById() {}

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal value) { totalAmount = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
}
```

Repository:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface OrderRepository
        extends ReactiveCassandraRepository<OrderById, UUID> {
}
```

Reading via a method returning `Mono`:

```java
import java.util.UUID;
import reactor.core.publisher.Mono;

public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    public Mono<OrderById> findById(UUID id) {
        return orders.findById(id);
    }
}
```

Before subscription, the method only returns a publisher. When subscribed by WebFlux or `StepVerifier`, the CQL query begins. If no row exists, the `Mono` **completes empty**; it never emits Java `null`.

### 7.1. Using ReactiveCassandraTemplate

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.ReactiveCassandraOperations;
import reactor.core.publisher.Mono;

public class OrderTemplateService {
    private final ReactiveCassandraOperations template;

    public OrderTemplateService(ReactiveCassandraOperations template) {
        this.template = template;
    }

    public Mono<OrderById> load(UUID id) {
        return template.selectOneById(id, OrderById.class);
    }

    public Mono<OrderById> insert(OrderById row) {
        return template.insert(row);
    }
}
```

The template layer maps entities and keys via metadata; it still does not turn an unconditional `insert` into insert-only. If you need duplicate prevention, design an LWT or appropriate optimistic protocol.

## 8. Flux and querying via composite keys

Key mapping:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class TenantEventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    public TenantEventKey() {}

    public String getTenantId() { return tenantId; }
    public void setTenantId(String v) { tenantId = v; }
    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate v) { eventDay = v; }
    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant v) { occurredAt = v; }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID v) { eventId = v; }

    @Override public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantEventKey)) return false;
        TenantEventKey that = (TenantEventKey) other;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(occurredAt, that.occurredAt)
            && Objects.equals(eventId, that.eventId);
    }

    @Override public int hashCode() {
        return Objects.hash(tenantId, eventDay, occurredAt, eventId);
    }
}
```

Entity and repository:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class TenantEvent {
    @PrimaryKey
    private TenantEventKey key;

    @Column("event_type")
    private String eventType;

    public TenantEvent() {}

    public TenantEventKey getKey() { return key; }
    public void setKey(TenantEventKey key) { this.key = key; }
    public String getEventType() { return eventType; }
    public void setEventType(String type) { eventType = type; }
}
```

```java
import java.time.LocalDate;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import reactor.core.publisher.Flux;

public interface TenantEventRepository
        extends ReactiveCassandraRepository<TenantEvent, TenantEventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 LIMIT 50")
    Flux<TenantEvent> findForDay(String tenantId, LocalDate day);
}
```

`?0`/`?1` is repository `@Query` parameter syntax. In raw driver CQL, the `?` bind marker is a separate concept.

Creating the pipeline:

```java
Flux<TenantEvent> eventStream = repository.findForDay(
    "shop-42", java.time.LocalDate.parse("2026-11-25")
);
```

Upon subscription, the driver may fetch **multiple pages**, while `Flux` emits one entity at a time. There is no rule that "one `onNext` equals one network round-trip."

## 9. Mono.defer and eager futures: a common pitfall

With driver 4.x:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import java.util.concurrent.CompletionStage;
import reactor.core.publisher.Mono;

CompletionStage<AsyncResultSet> stage = session.executeAsync(statement);

// I/O may already have started in executeAsync, before Mono was created.
Mono<AsyncResultSet> eager = Mono.fromCompletionStage(stage);
```

`Mono.fromCompletionStage` only wraps an **existing stage**. If you want the async operation to **start only upon subscription**:

```java
Mono<AsyncResultSet> lazy = Mono.defer(() ->
    Mono.fromCompletionStage(session.executeAsync(statement))
);
```

With `lazy`, each subscription can invoke a fresh `executeAsync`. With `eager` wrapping an already created stage, multiple subscribers typically observe the **same** stage and do not automatically send extra CQL just because a second subscriber arrived.

| Expression | When the source work starts | Two subscribers |
| --- | --- | --- |
| `repository.findById(id)` | Usually when subscribing to the cold publisher. | May execute two SELECTs. |
| `session.executeAsync(stmt)` | When the driver method is called. | Not tied to a Mono yet. |
| `Mono.fromCompletionStage(stage)` | The stage may already have started. | Observe the same created stage. |
| `Mono.defer(() -> Mono.fromCompletionStage(session.executeAsync(stmt)))` | Creates a new stage on subscribe. | May send two requests. |

Also note that `Mono.defer` defers **publisher creation**. If the factory generates a new UUID:

```java
Mono<OrderById> create = Mono.defer(() -> {
    OrderById row = new OrderById();
    row.setOrderId(UUID.randomUUID());
    row.setStatus("NEW");
    return repository.save(row);
});
```

then two subscriptions can create **two different UUIDs and two separate orders**. To protect business invariants, keep the `operationId` and primary key **fixed across retries**; use LWT/reconciliation when duplicate prevention is required.

## 10. Who actually subscribes?

### 10.1. WebFlux owns the subscription

```java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderRepository orders;

    public OrderController(OrderRepository orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<OrderById>> find(@PathVariable UUID id) {
        return orders.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

The controller **returns** the publisher, and Spring WebFlux subscribes to produce the HTTP response. If the order does not exist, the empty publisher becomes a 404; if Cassandra times out or is unavailable, the error must be mapped via HTTP exception handling, **not** turned into a 404.

Wrong:

```java
// Avoid: fire-and-forget breaks the link between DB and HTTP result.
public Mono<String> createWrong(OrderById row) {
    repository.save(row).subscribe();
    return Mono.just("SAVED");
}
```

HTTP may return "SAVED" **before Cassandra acknowledges the operation**. Save errors are also detached from the pipeline returned by the controller.

Structurally right signal flow:

```java
public Mono<OrderById> create(OrderById row) {
    return repository.save(row);
}
```

This snippet still needs validation, authorization, and a create-only protocol/idempotency in a real API.

### 10.2. StepVerifier is the test subscriber

`StepVerifier.create(publisher).expectNext(...).verifyComplete()` subscribes to observe signals inside `verifyComplete`. Calling `StepVerifier.create` without calling `verify` means the test **has not consumed** the pipeline yet.

### 10.3. Background workers must manage subscription lifecycles

If a background worker subscribes manually, it must manage completion/errors/timeouts, retries, demand, cancellation, and shutdown. With a message broker, ACK the message only after the persistence result satisfies the contract; never fire-and-forget a `Mono` and assume the event was processed successfully.

## 11. map, flatMap, then, and zip: when the next step runs

### 11.1. map only transforms emitted data

```java
public record OrderSummary(UUID orderId, String status) {}

Mono<OrderSummary> result = repository.findById(id)
    .map(row -> new OrderSummary(row.getOrderId(), row.getStatus()));
```

The `map` function is not invoked if the upstream `Mono` completes empty or errors.

### 11.2. flatMap chains a dependent reactive operation

```java
Mono<OrderById> markPaid(UUID id) {
    return repository.findById(id)
        .switchIfEmpty(Mono.error(
            new IllegalArgumentException("Order not found")))
        .flatMap(row -> {
            row.setStatus("PAID");
            return repository.save(row);
        });
}
```

`flatMap` subscribes to the save publisher after receiving the row. It **does not** imply read-modify-write optimistic locking: concurrent writers can overwrite each other without `@Version` or LWT.

### 11.3. then only cares about completion

```java
Mono<Void> saveAndFinish(OrderById row) {
    return repository.save(row).then();
}
```

`then()` drops emitted elements while preserving completion/errors. Do not assume `Mono<Void>` completing means all replicas have converged or other read-model tables are updated.

```java
Mono<OrderById> saveThenRead(OrderById row) {
    return repository.save(row)
        .then(repository.findById(row.getOrderId()));
}
```

The two operations are sequenced **in order within the pipeline**, but they do not form an ACID transaction or snapshot.

### 11.4. zip requires each source to emit a value

```java
Mono<String> statuses = Mono.zip(
    repository.findById(firstId),
    repository.findById(secondId)
).map(tuple ->
    tuple.getT1().getStatus() + "/" + tuple.getT2().getStatus()
);
```

If either `findById` returns `Mono.empty()`, `zip` can complete empty and cancel the other source. If business logic needs to know which one is missing, map empty to an explicit result before zipping.

## 12. doOn... hooks are for logging, not commit guarantees

Observing a pipeline:

```java
public Mono<OrderById> observed(UUID id) {
    System.out.println("Assembly for " + id);

    return repository.findById(id)
        .doOnSubscribe(s -> System.out.println("Subscribed"))
        .doOnNext(row -> System.out.println("Row received"))
        .doOnSuccess(row -> System.out.println(
            row == null ? "Completed empty" : "Completed with value"))
        .doOnError(err -> System.out.println("Cassandra error"))
        .doFinally(signal -> System.out.println("End: " + signal));
}
```

- The `Assembly` line can run **before subscription**.
- `doOnSubscribe` reflects subscription, **not that CQL was acknowledged**.
- `doOnNext` runs when an entity is emitted; empty completions do not trigger it.
- `Mono.doOnSuccess` runs even when empty (its argument can be `null`).
- `doFinally` also fires on cancellation; it does not mean "committed."
- `doOnError` receives pipeline errors; a write timeout does not prove rollback.

Avoid turning `doOnNext`/`doOnSuccess` into places that send emails or trigger payments, because retries and resubscriptions can re-run side effects. For business events, use durable workflows and idempotency.

## 13. retry, repeat, and multiple subscriptions increase request volume

```java
Mono<OrderById> read = repository.findById(id)
    .retry(2); // On error, up to 2 retries.
```

With cold sources, `retry` can re-run the SELECT; one logical call can generate up to **three executions** if failures persist.

```java
Flux<OrderById> again = repository.findById(id)
    .repeat(2); // Re-subscribes after successful completion.
```

`repeat` re-subscribes after completion; it does not merely replay a cached object.

| Case | Risk |
| --- | --- |
| Retrying SELECT | Increases cluster load; retry may observe newer data. |
| Retrying INSERT with same ID | May re-upsert, refresh TTL, or alter write timestamps. |
| Retrying counter UPDATE | May increment twice; not idempotent. |
| Retrying LWT after timeout | First attempt may have succeeded; retry gets condition false. |
| Retrying when UUID is generated in `defer` | May create a second business entity. |

**Do not** retry every exception. Classify transient vs. permanent failures, bound attempt counts and deadlines, apply backoff with jitter, and keep business keys stable. When a write times out, the outcome can be **indeterminate**; reconcile before deciding to retry.

## 14. cache and share: warming publishers involves trade-offs

```java
Mono<OrderById> cached = repository.findById(id)
    .cache(java.time.Duration.ofSeconds(10));
```

`Mono.cache(Duration)` can share results or errors across subscribers for the cache duration, avoiding repeated queries. However:

- Data may become **stale** during the cache TTL.
- The cache may retain empty/error states depending on operator rules.
- Sharing a cached publisher across tenants/users risks **data leaks** without proper scoping and authorization.
- Never use caching to fake exactly-once semantics for create/payment workflows.

For `Flux`:

```java
Flux<TenantEvent> shared =
    eventRepository.findForDay("shop-42", day).share();
```

`share()` multicasts while active subscribers exist; **late subscribers may miss elements**. It does not replay the full query result. Use it only when subscriber lifecycles, cancellation, and data consistency are explicitly designed.

## 15. Backpressure and paging do not mean reading strictly n rows

`Flux` supports backpressure via `request(n)`. However:

- Cassandra and the driver use **paging**; one page usually contains multiple rows.
- `request(1)` in Reactor does not mean Cassandra reads only one row or sends only one RPC.
- The driver may already have fetched/buffered rows according to page size.
- `PagingState` is a **forward-only** opaque cursor, not an arbitrary `OFFSET`.
- Multi-page reads do not create a snapshot; inserts, deletes, and TTLs can change observed data while paging.

```mermaid
flowchart LR
    C["Subscriber request(n)"] --> F["Flux<TenantEvent>"]
    F --> P["Driver paging / buffers"]
    P --> R["Cassandra replicas"]
    R --> P
    P --> F
    F -->|"onNext per demand"| C
```

### 15.1. take(20) differs from CQL LIMIT 20

```java
Flux<TenantEvent> limited = eventRepository
    .findForDay(tenantId, day)
    .take(20);
```

`take(20)` stops the pipeline after receiving up to 20 items and cancels upstream; CQL may already have fetched more based on page size. To cap the **total rows queried**, set an appropriate `LIMIT` directly in CQL (such as the `@Query` in Section 8 with `LIMIT 50`).

### 15.2. collectList() can negate streaming benefits

```java
Mono<java.util.List<TenantEvent>> all =
    eventRepository.findForDay(tenantId, day).collectList();
```

`collectList` retains **all received elements** in RAM to build a list. If the query is unbounded and a partition holds millions of rows, OOM risk remains even though the API is reactive.

Prioritize good partition keys, CQL `LIMIT`, page size, response budgets, and proper streaming. Never use an unbounded `onBackpressureBuffer()` to paper over an oversized data source.

### 15.3. Cancellation is not rollback

When a client disconnects, `take` finishes, or `timeout` cancels upstream:

- The subscription stops requesting more data, potentially avoiding further page fetches depending on the implementation.
- Requests already sent to Cassandra **may still complete**.
- An accepted mutation **is not undone simply because the consumer cancelled**.

Therefore, cancellation cannot replace transactions or compensating workflows.

## 16. flatMap concurrency, concatMap, and business ordering

When writing multiple entities:

```java
Flux<OrderById> writes = Flux.fromIterable(orders)
    .flatMap(repository::save, 8);
```

`flatMap(..., 8)` limits concurrent inner publishers at the operator level, though results may emit **out of input order** as requests finish at different times.

```java
Flux<OrderById> sequential = Flux.fromIterable(orders)
    .concatMap(repository::save);
```

`concatMap` subscribes to each operation sequentially within **one pipeline**, but:

- It does not create multi-partition ACID transactions.
- It does not prevent other writers on other JVMs/nodes.
- It does not guarantee readers see all mutations simultaneously.
- If upstream sends one write and then fails, earlier operations do not automatically roll back.

If you need CAS or state-machine guarantees, use optimistic locking or LWT on the appropriate primary key. If you need throughput, benchmark an allowable concurrency limit instead of firing thousands of unbounded queries.

## 17. Do not block on the WebFlux event loop

Anti-pattern:

```java
public Mono<OrderById> broken(UUID id) {
    OrderById found = repository.findById(id).block();
    return Mono.just(found);
}
```

`block()` blocks the thread and may be rejected on non-blocking threads. If no row is found, `found` is `null` and `Mono.just(null)` throws an error as well.

Correct:

```java
public Mono<OrderById> load(UUID id) {
    return repository.findById(id);
}
```

If calling an unrelated blocking library is unavoidable, offload it to an appropriate scheduler:

```java
import reactor.core.scheduler.Schedulers;

Mono<ExternalResult> callLegacy(OrderById row) {
    return Mono.fromCallable(() -> blockingExternalCall(row))
        .subscribeOn(Schedulers.boundedElastic());
}

Mono<ExternalResult> work = repository.findById(id)
    .flatMap(this::callLegacy);
```

`blockingExternalCall` is an illustrative application function. `boundedElastic` is an adapter for blocking code, **not a reason to offload every reactive Cassandra query onto a worker pool**. Functions inside `map`/`flatMap` must not execute blocking I/O or heavy CPU work directly on driver completion threads.

### 17.1. Reactor Context instead of ThreadLocal assumptions

```java
Mono<OrderById> guarded = Mono.deferContextual(ctx -> {
    String tenant = ctx.get("tenantId");
    return repository.findById(id)
        .filter(order -> tenant.equals(order.getTenantId()));
}).contextWrite(ctx -> ctx.put("tenantId", trustedTenant));
```

`trustedTenant` must come from a trusted authentication context. This snippet only illustrates subscription-scoped `Context`: **filtering after reading does not replace proper authorization or schema design** in multi-tenant systems. Never assume ThreadLocal-based MDC or `SecurityContext` propagates across all callbacks automatically.

## 18. Empty, error, timeout, and unknown outcomes

Distinguishing outcomes:

| Publisher outcome | Interpretation | Action |
| --- | --- | --- |
| `Mono.empty()` after `findById` | No row found for a valid query. | Can return HTTP 404. |
| `onNext(row)` then complete | Result emitted. | Return data per contract. |
| `onError(UnavailableException)` | Insufficient replicas/CL available at that moment. | Report system error; inspect RF/CL. |
| `onError(ReadTimeoutException)` | Read timed out. | Do not treat as "row does not exist." |
| `onError(WriteTimeoutException)` | Write did not receive enough ACKs before timeout. | **Do not assume rollback**; reconcile. |
| `onError` from invalid CQL/permissions | Misconfiguration or bad query. | Fix root cause; do not blindly retry. |
| Cancel | Downstream stopped the subscription. | Do not assume the mutation was cancelled on the server. |

```java
Mono<OrderById> required = repository.findById(id)
    .switchIfEmpty(Mono.error(
        new IllegalArgumentException("Order not found")));
```

Do not do this:

```java
// Wrong: turns all Cassandra errors into "not found."
Mono<OrderById> hidden = repository.findById(id)
    .onErrorResume(error -> Mono.empty());
```

Reactor-level timeout:

```java
import java.time.Duration;

Mono<OrderById> bounded = repository.findById(id)
    .timeout(Duration.ofSeconds(3));
```

Deadline expiration cancels the subscription and emits an error, yet Cassandra may still complete the submitted request. For writes, **business state is indeterminate at that moment**. If using `retryWhen`, enforce error classification and idempotency.

## 19. Testing subscriptions with StepVerifier

Add the test dependency:

```xml
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 19.1. Unit test proving defer is lazy

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorSubscriptionTest {

    @Test
    void deferRunsOnEachSubscription() {
        AtomicInteger count = new AtomicInteger();
        Mono<Integer> source = Mono.defer(() -> {
            count.incrementAndGet();
            return Mono.just(7);
        });

        assertEquals(0, count.get()); // Not subscribed yet.

        StepVerifier.create(source)
            .expectNext(7)
            .verifyComplete();

        assertEquals(1, count.get());

        StepVerifier.create(source)
            .expectNext(7)
            .verifyComplete();

        assertEquals(2, count.get());
    }
}
```

This tests **Reactor mechanics**; it does not assert Cassandra mapping correctness.

### 19.2. Integration test: repository + real Cassandra

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveOrderIntegrationTest {

    @Autowired
    OrderRepository repository;

    @Test
    void saveAndReadUsingSubscriptions() {
        UUID id = UUID.randomUUID();

        OrderById order = new OrderById();
        order.setOrderId(id);
        order.setTenantId("shop-42");
        order.setStatus("NEW");
        order.setTotalAmount(new BigDecimal("150000.00"));
        order.setCreatedAt(Instant.now());

        Mono<OrderById> write = repository.save(order);

        // verify subscribes; deadline is for test safety only.
        StepVerifier.create(write)
            .assertNext(saved ->
                assertEquals(id, saved.getOrderId()))
            .expectComplete()
            .verify(Duration.ofSeconds(10));

        // Independent subscription to verify via SELECT.
        StepVerifier.create(repository.findById(id))
            .assertNext(loaded -> {
                assertEquals("NEW", loaded.getStatus());
                assertEquals("shop-42", loaded.getTenantId());
            })
            .expectComplete()
            .verify(Duration.ofSeconds(10));
    }
}
```

Test prerequisites: an actual keyspace/table, reactive session, read/write permissions, isolated test data, valid mapping, and no competing writers on the same key.

**Do not call `Thread.sleep` and claim the query was sent.** Await reactive signals using `StepVerifier` with a deadline or consume the publisher per protocol. Mocked tests only validate signal logic, not real Cassandra CQL, CL, or operations.

### 19.3. Testing Flux by partition key

```java
@Test
void eventFluxOnlyReadsChosenPartition() {
    StepVerifier.create(
        events.findForDay("shop-42",
            java.time.LocalDate.parse("2026-11-25"))
    )
        .thenConsumeWhile(event -> {
            assertEquals("shop-42", event.getKey().getTenantId());
            return true;
        })
        .expectComplete()
        .verify(Duration.ofSeconds(10));
}
```

This example sits in a test class with `TenantEventRepository events` injected. To prove rows exist, **seed data and assert specific IDs**: `thenConsumeWhile` also passes on an empty `Flux`.

### 19.4. Additional tests to write

1. Omitting `verify` -> the test does not subscribe automatically.
2. Two subscriptions -> verify two executions via logs/metrics or a controlled test source.
3. `Mono.empty()` when ID is absent -> controller returns 404.
4. Cassandra error -> publisher emits `onError`, not masked as empty.
5. `Flux.take(n)` and paging -> response contains at most `n` items, with no cross-tenant leakage.
6. `flatMap` concurrency -> measure outstanding requests and resource bounds.
7. `retry` with writes -> verify stable business ID/idempotency and TTLs.
8. Client cancellation -> verify code does not assume write rollback.
9. `cache`/`share` -> ensure isolation across tenants/users.
10. Node/CL fault injection -> requires a multi-replica cluster; a single Cassandra container cannot prove quorum failures.

## 20. Common mistakes and deployment checklist

| Issue | Cause | Resolution |
| --- | --- | --- |
| Called `save` but no data persisted | Created a cold `Mono` without subscribing. | Return the pipeline to WebFlux or an owned worker. |
| Two SELECTs despite one `Mono` variable | Two `block`/`subscribe` calls or a `retry`. | Track subscriptions; cache only when justified. |
| Duplicate orders on one retried request | New UUID generated inside `defer` or client retry. | Stable `orderId`/`operationId` and idempotent protocol. |
| Returned HTTP 200 before DB finished | Controller subscribed manually and returned a different `Mono`. | Return the actual save `Mono`. |
| `Mono.just(null)` fails | Reactor forbids null emissions. | Use `Mono.empty` or `justOrEmpty` as appropriate. |
| `zip` completes empty | One source `Mono` returned no row. | Handle missing values before zipping. |
| `block()` stalls WebFlux | Blocking on the event loop. | Return the publisher; use a scheduler only for blocking libraries. |
| `Flux` reads whole partition and OOMs | `collectList` or unbounded buffer. | Proper partition key, CQL `LIMIT`, paging/stream budgets. |
| `request(1)` still reads more rows | Driver fetches by page. | Distinguish Reactor demand from page size. |
| `flatMap` emits out of order | Concurrent inner publishers. | Use `concatMap` if sequential stream order is needed. |
| `onErrorResume(Mono.empty)` hides downtime | Confuses DB outages with not-found. | Classify exceptions; return 503/timeout when appropriate. |
| Retrying counter/TTL corrupts data | Write is not idempotent. | Reconcile and establish proven retry protocols. |
| `cache()` causes stale or leaked data | Wrong tenant scope, missing TTL/invalidation. | Scope keys and authorization, or avoid caching. |
| `Mono.fromCompletionStage` called DB early | Source future already started. | Wrap `executeAsync` inside `Mono.defer`. |
| Test only has `StepVerifier.create` | Missing `verify`, so never subscribed. | Call `verify` with a deadline. |

**Checklist before merging a reactive API:**

1. Is the source publisher **cold or hot**? Where does I/O start?
2. Who owns the **subscription**, completion/error handling, cancellation, and shutdown?
3. Does the pipeline contain `block`, `get`/`join`, or blocking I/O in callbacks?
4. Does the query use the proper **partition key**, CQL `LIMIT`, and query-driven schema?
5. Is `Flux` collected with `collectList` or buffered unboundedly?
6. Could there be **multiple subscribers, `retry`, `repeat`, `cache`, or `share`**?
7. Do writes carry a **stable business ID** and duplicate-prevention mechanism?
8. Are timeouts and cancellations on writes treated as **indeterminate outcomes**?
9. Is `flatMap` concurrency bounded and business ordering protected?
10. Does the HTTP response wait for actual persistence completion signals?
11. Have empty, error, subscription, paging, and data consistency cases been tested?
12. Have p95/p99 latency, outstanding requests, timeouts, GC, and hot partitions been measured?

## 21. Exercises and scenarios

**A — Unsubscribed.** A service calls `repository.save(order)` and ignores the return value. Is Cassandra guaranteed to have written the row? What should be returned to the controller?

**B — Two subscribers.** A `findById` `Mono` has `block()` called in middleware, and then WebFlux subscribes again. How many SELECTs may run? How can you observe signals without blocking?

**C — Eager future.** `session.executeAsync(stmt)` is called first, then wrapped in `Mono.fromCompletionStage`. When does the query start? Rewrite it to start on subscribe.

**D — Retried create.** `Mono.defer` generates a UUID inside its factory and is subscribed twice. Why does this risk creating two orders instead of upserting one?

**E — Empty vs. error.** When `findById` completes empty, is HTTP 404 reasonable? When Cassandra throws `UnavailableException`, should the same 404 branch be used?

**F — Zip.** What does `Mono.zip(findById(a), findById(b))` do if `b` does not exist? How should you handle it if you still need to report `a`'s result?

**G — Paging.** A subscriber calls `request(1)`, while the driver page size is 50. Can you claim the server read only one row?

**H — Cancelled write.** A client disconnects while an order is being created. Does subscription cancellation roll back the Cassandra mutation? What is the reconciliation approach?

**I — CollectList.** An API calls `Flux.collectList()` on a partition with millions of rows. Why doesn't reactive prevent OOM on its own?

**J — Concurrency.** Does `flatMap(repository::save, 8)` guarantee business ordering? Does `concatMap` create a transaction?

**K — Cache.** What freshness and authorization risks arise from putting `Mono.cache(Duration.ofMinutes(5))` on payment status?

**L — Test.** `StepVerifier.create(repository.save(row))` is called without `verify`. Is this an integration test confirming the write succeeded?

### Suggested answers

1. No, with cold publishers there is usually no subscription yet. Return the save `Mono` itself to WebFlux or a managed worker.
2. Potentially two SELECTs. Use `doOnSubscribe`/`doOnNext`/metrics in the same pipeline instead of calling `block` to log.
3. `executeAsync` may already have sent the query; use `Mono.defer(() -> Mono.fromCompletionStage(session.executeAsync(stmt)))`.
4. Each subscription generates a new ID. Keep business IDs/context stable across retries, and use idempotency/LWT when insert-only is required.
5. Empty can map to 404; Unavailable is a cluster error, not a missing row.
6. `zip` can complete empty. Convert empty to an explicit marker via `switchIfEmpty` before zipping.
7. No, the driver may fetch/buffer multiple rows per page; `request(n)` is a Reactive Streams demand signal.
8. No. An already sent mutation can complete; use operation IDs, reconciliation, and safe retries.
9. `collectList` retains every element in RAM; you need `LIMIT`, paging, good partitioning, and response budgets.
10. `flatMap` can complete out of order; `concatMap` is sequential within one pipeline and does not create an ACID transaction.
11. Can serve stale data, leak across tenants, and cache errors/empties; enforce TTLs, cache-key/authorization scoping, and invalidation.
12. No. `StepVerifier.create` only defines the test scenario; call `verify` to subscribe and await signals, then verify DB state as required.

**Remember:** `Mono` emits **0–1** elements, and `Flux` emits **0–N** elements. In Spring Data Cassandra Reactive, cold publishers typically **do not send CQL at assembly time** but execute upon **subscription**. Multiple subscribers, `retry`, or `repeat` can re-execute; an already started future does not become lazy just by wrapping it in `Mono`. WebFlux should own the subscription; applications must avoid blocking, bound concurrency and result sizes, use proper partition keys, distinguish empty from errors, and treat write timeouts or cancellations as **potentially indeterminate outcomes**.

### Version-matched references

- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories.html)
- [Spring Data Cassandra — Cassandra template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Project Reactor — Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html)
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/)
- [Reactive Streams Specification](https://www.reactive-streams.org/)
- [Apache Cassandra Java Driver 4 — Paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
