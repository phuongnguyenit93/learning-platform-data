# Composing Multiple Operations with Clear Lifecycle Ownership

## Learning Objectives

By the end of this lesson, you will be able to:

1. Distinguish **resource lifecycle** (Cluster, connection, Template), **single-operation lifecycle** (query, mutation), **transaction lifecycle**, **reactive publisher lifecycle**, and **document lifecycle** (TTL).
2. Compose multiple `CouchbaseOperations` or repository operations into a use case with clear responsibilities for reads, writes, validation, errors, retries, and responses.
3. Recognize when a *read → check → write* sequence with optimistic locking is sufficient, and when **multiple documents must commit together** via Couchbase Transactions.
4. Avoid creating/closing connections per request, subscribing to publishers inside services, or performing non-database side effects inside a transaction callback that can re-run.
5. Coordinate bucket/scope/collection, SQL++, secondary indexes, TTL, CAS, durability, timeouts, and scan consistency without confusing their guarantee boundaries.
6. Design tests and operational metrics to prove lifecycle ownership and data contracts are enforced properly.

**Module context:** `SPRING_DATA_COUCHBASE` aims to build the Couchbase data access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries. In the **Template** chapter, composing multiple operations is more than stringing Java statements together; you must know who manages bucket/scope/collection, indexes, TTL, CAS, transactions, and reactive APIs to keep the system efficient, consistent, and operable.

## 1. What Does "Lifecycle Ownership" Mean?

Within a single use case, multiple objects and lifecycles can coexist:

- One `Cluster` maintains connections and network resources for the **entire application**.
- One `CouchbaseTemplate`/`CouchbaseOperations` is typically created and managed as a **reusable Spring bean**.
- A `Query` and mutable entities being edited are created for **a single business call**.
- A `@Transactional` boundary or `TransactionAttemptContext` defines the **transaction** boundary when atomicity is needed.
- A `Mono`/`Flux` describes a **pipeline** whose execution and cancellation timing are driven by its subscriber.
- A document carries **CAS** to detect contention and may carry **expiry** managed by Couchbase.

Lifecycle ownership answers: **Who creates it? Who is allowed to use it? When does it start and end? Who is responsible on failure? Who is allowed to retry or close resources?**

| Object / Scope | Who Should Own It | When Does It End? | Failure If Ownership Is Misplaced |
| --- | --- | --- | --- |
| `ClusterEnvironment`, `Cluster`, `Bucket`, `Scope`, `Collection` | Spring/SDK at the application level | At application shutdown | Connections created repeatedly or closed while other requests are using them |
| `CouchbaseOperations` / repository | Spring container | When application context stops | Services manually `new`/close it or rely on inconsistent configs |
| `Query`, criteria, mutable entity | One use-case invocation | After the operation completes | Sharing queries/entities across requests, leaking state accidentally |
| Business validation flow and multi-operation orchestration | Application service | When the use case finishes | Controllers owning consistency logic; different write paths having conflicting rules |
| Transaction | Transaction manager or transaction context | Commit/rollback, including internal retries | Thinking two separate writes are atomic; side effects running twice |
| `Stream<T>` when using stream terminal | Caller consuming the Stream | After processing; close via try-with-resources | Holding resources open too long or leaking unclosed streams |
| `Mono<T>`/`Flux<T>` | Subscriber at the system boundary (e.g., WebFlux) | Complete/error/cancel | Fire-and-forget; repeated execution from multiple subscriptions |
| Document TTL | Data policy + Couchbase | When the document expires | Long-lived documents deleted prematurely or expired tokens resurrected |

An operation *finishing in Java* does not necessarily mean *the entire use case succeeded*: for instance, `insertById` returns successfully but the subsequent audit write fails. Similarly, an HTTP request timeout is insufficient to know whether the mutation on Couchbase was committed.

```mermaid
flowchart TD
    A["Spring application context<br/>owns Cluster and Template"] --> B["Application service<br/>owns use case"]
    B --> C["Operation 1: read data"]
    C --> D["Validate business rules"]
    D --> E{"One or multiple documents<br/>need atomicity?"}
    E -- "One document" --> F["CAS/optimistic locking<br/>on mutation"]
    E -- "Multiple documents" --> G["Transaction manager / context"]
    F --> H["Return result or error"]
    G --> H
    H --> I["Controller / subscriber<br/>owns response"]
```

## 2. Connection Lifecycle Belongs to the Application, Not a Request

The Couchbase Java SDK recommends **sharing and reusing** `ClusterEnvironment`, `Cluster`, `Bucket`, `Scope`, and `Collection` instances because they are designed for concurrent multi-threaded use. Creating a new `Cluster` for each HTTP request wastes resources, increases latency, and complicates shutdown management.

### 2.1. Spring Boot Manages the Infrastructure

Illustrative configuration:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: app_user
    password: REPLACE_WITH_SECRET_FROM_ENV
  data:
    couchbase:
      bucket-name: appdata
```

In production, never hardcode passwords. Load them via environment variables or a secret manager as integrated with Spring Boot. The `appdata` bucket must exist, and the account must have appropriate permissions.

A service using dependency injection:

```java
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {

    private final CouchbaseOperations operations;

    public OrderLookupService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    public OrderDocument find(String id) {
        return operations
                .findById(OrderDocument.class)
                .one(id);
    }
}
```

The service does **not** call `Cluster.connect()`, does not instantiate `new CouchbaseTemplate(…)`, and does not close the client at the end of `find`. The connection lifecycle is managed by the Spring container and Couchbase SDK according to configuration; the service simply borrows the interface to execute operations.

### 2.2. When Using the SDK Directly, Closing Responsibility Follows Creation

Applications initializing `Cluster` outside Spring must explicitly call `cluster.disconnect()` when the **entire application stops**, not after each operation. If creating and sharing a custom `ClusterEnvironment`, shut down the environment after all clusters using it have disconnected.

Rules:

- **Spring-created resources:** consume via injection; never arbitrarily call `disconnect()` from a service.
- **Application-created resources:** the bootstrap-level owner is responsible for closing them on shutdown.
- **Collection handles obtained from SDK Cluster:** reusable; not separate connections requiring per-request closing.
- **Query results or JSON data:** do not represent a separate connection needing manual closing unless the API actually returns a closeable resource contract.

> Never wrap every `operations.findById(...)` call in `try/finally { cluster.disconnect(); }`. Doing so breaks concurrent requests sharing the client.

## 3. Layering Responsibilities When Composing Multiple Operations

A practical architecture separates three responsibility groups:

| Layer | Primary Responsibility | Should NOT Take On |
| --- | --- | --- |
| Controller / message consumer | Authentication, input reception, request context creation, returning HTTP response/ack | Directly choosing CAS, managing connections, firing arbitrary mutations |
| Application service | Orchestrating use case, business rules, transaction boundaries, idempotency | Opening/closing `Cluster` per request; hiding all errors as `null` |
| Repository / Template adapter | Reading/writing documents, mapping, querying, locating scope/collection | Deciding business side effects, retrying infinitely, calling payment APIs |
| Spring container / SDK | Managing clients, connection pools, default timeouts, shutdown | Understanding business key uniqueness or valid order state transitions |

Repositories and Template can **coexist**: repositories fit standard CRUD and fixed queries, while `CouchbaseOperations` shines for fluent APIs, dynamic queries, or options like `withExpiry`/`withDurability`/`withConsistency`.

Reasonable composition example:

```java
@Service
public class OrderReadFacade {

    private final OrderRepository repository;
    private final CouchbaseOperations operations;

    public OrderReadFacade(OrderRepository repository,
                           CouchbaseOperations operations) {
        this.repository = repository;
        this.operations = operations;
    }

    public OrderSummary getSummary(String orderId) {
        OrderDocument order = repository.findById(orderId)
                .orElseThrow(() -> new java.util.NoSuchElementException(
                        "Order not found: " + orderId));

        Query query = Query.query(
                QueryCriteria.where("orderId").is(orderId))
                .limit(20);

        List<OrderEventDocument> events = operations
                .findByQuery(OrderEventDocument.class)
                .matching(query)
                .all();

        return new OrderSummary(
                order.getId(), order.getStatus(), events.size());
    }
}
```

*This example assumes `OrderRepository` is the repository for `OrderDocument`, `OrderEventDocument` is an event entity with an `orderId` field, and `OrderSummary` is the returned DTO. Corresponding imports include `List`, `Query`, and `QueryCriteria`.*

Two read operations **do not automatically share a snapshot**. If an event is added between reading the order and querying events, `events.size()` can reflect a different point in time than `order.status`. Put both inside a transaction only when that consistency is genuinely required by business rules and your framework version supports the corresponding operations.

## 4. Entities, IDs, and Collections: A Unified Data Model

The next examples use two collections in bucket `appdata` and scope `commerce`:

```text
appdata.commerce.orders
    order::1001        -> order status

appdata.commerce.order_events
    order-event::cmd-9 -> business audit trail that modified the order
```

### 4.1. Order Entity

```java
package com.example.commerce;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String status;

    @Field
    private String lastCommandId;

    @Version
    private Long version;

    public OrderDocument() {}

    public OrderDocument(String id, String tenantId, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String value) { id = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public String getLastCommandId() { return lastCommandId; }
    public void setLastCommandId(String value) {
        lastCommandId = value;
    }

    public Long getVersion() { return version; }
    // CAS is read by Spring Data from metadata; do not increment or edit manually.
}
```

### 4.2. Audit/Event Entity

```java
package com.example.commerce;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("order_events")
public class OrderEventDocument {

    @Id
    private String id;

    @Field
    private String orderId;

    @Field
    private String eventType;

    @Field
    private String commandId;

    @Version
    private Long version;

    public OrderEventDocument() {}

    public OrderEventDocument(String id, String orderId,
                              String eventType, String commandId) {
        this.id = id;
        this.orderId = orderId;
        this.eventType = eventType;
        this.commandId = commandId;
    }

    public String getId() { return id; }
    public void setId(String value) { id = value; }

    public String getOrderId() { return orderId; }
    public void setOrderId(String value) { orderId = value; }

    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }

    public String getCommandId() { return commandId; }
    public void setCommandId(String value) { commandId = value; }

    public Long getVersion() { return version; }
}
```

`@Id` is the key within the exact collection, `@Scope`/`@Collection` set the default location, and `@Version Long` holds CAS for optimistic locking. For Spring Data Couchbase Transactions, documentation requires entities to have a `@Version Long` property. Do not change its type or manually set CAS without verifying the contract of your framework version.

**Event ID:** `order-event::cmd-9` embeds a command ID generated/validated by the system before running the transaction. A deterministic key helps safely handle retries of the same request; however, checking business-level duplication still belongs to the application service.

## 5. Composing Multiple Reads: When Is a Transaction Unnecessary?

Suppose a UI needs to display both an order by ID and its events. You can run:

1. `findById(OrderDocument.class).one(orderId)` — KV by key.
2. `findByQuery(OrderEventDocument.class).matching(query).all()` — SQL++ by `orderId`.
3. Map into an aggregated DTO.

Advantages: simple to understand, easy to cap item counts, avoids holding a transaction when *best-effort* info suffices. To query events efficiently, create an appropriate index:

```sql
CREATE INDEX `idx_order_events_order_id`
ON `appdata`.`commerce`.`order_events`(orderId);
```

**Point to communicate clearly to callers:** the two results might not reflect the exact same point in time because mutations may be ongoing or secondary indexes update asynchronously. When the goal is merely displaying approximate progress, that can be an acceptable contract.

If the query needs to see recently written mutations, consider `withConsistency(QueryScanConsistency.REQUEST_PLUS)` on the `findByQuery` branch. This option waits for matching indexes to reach the requested scan level, which can increase latency; it does not create an atomic snapshot across two separate commands.

### Do Not Use SQL++ to Fetch a Known Key

When you have ID `order::1001`, reading via `findById` is typically more efficient than querying:

```java
OrderDocument order = operations
        .findById(OrderDocument.class)
        .one("order::1001");
```

Attribute queries use SQL++ and require indexes, whereas KV by ID goes directly to the collection. Pick the right access path before tuning transactions and timeouts.

## 6. Read–Modify–Write on One Document: CAS Owns Concurrency

For a single order updated by multiple actors, the clean sequence is:

1. Read the document and its current CAS.
2. Validate business rules.
3. Mutate the entity.
4. Write with version condition (optimistic locking).
5. On CAS conflict, re-read and recompute conditions.

```java
import java.util.NoSuchElementException;

import org.springframework.data.couchbase.core.CouchbaseOperations;

public OrderDocument confirmSingleOrder(String id) {
    OrderDocument current = operations
            .findById(OrderDocument.class)
            .one(id);

    if (current == null) {
        throw new NoSuchElementException("Order does not exist: " + id);
    }
    if (!"NEW".equals(current.getStatus())) {
        throw new IllegalStateException(
                "Only orders in NEW status can be confirmed");
    }

    current.setStatus("CONFIRMED");
    return operations.save(current);
}
```

*Illustrative method belonging to a service that already has an injected `CouchbaseOperations operations` field.*

When `@Version` is read from Couchbase, `save` uses optimistic locking per Spring Data's contract. If another worker modified the document, `OptimisticLockingFailureException` can be thrown. This is a **valid data conflict to classify properly**, not a reason to switch to `upsertById` to force an overwrite.

### Why Doesn't CAS Solve "Order + Audit Event"?

A CAS mutation protects **that specific order document**. If, after updating the order, the service calls `insertById` for another audit event and the second call fails, the system can end up in this state:

```text
Order: CONFIRMED   (write succeeded)
Audit: missing     (write failed)
```

That is **partial success across two documents**. Two commands inside one Java method do not automatically create a transaction. If the requirement is "status change and event insertion must both succeed or both fail", a transaction is needed.

## 7. Transaction Lifecycle: Who Opens, Commits, Rolls Back, and Retries?

Couchbase supports multi-document transactions. Spring Data Couchbase can participate in transactions via `@Transactional` or transactional operators on supported versions; the Couchbase Java SDK also provides `cluster.transactions().run(ctx -> …)`.

Right mental model:

- **Application service** defines the transaction boundary for a use case.
- **Transaction manager/context** executes commit/rollback mechanics.
- **Operations inside the transaction** must participate in that exact context.
- **Transaction callbacks can re-run** due to library conflict/retry handling; code inside must be designed to execute safely on retries.
- **Emails, payment gateway calls, direct message broker publishes** are not automatically rolled back by Couchbase when a transaction fails.

### 7.1. Spring Data: @Transactional at the Public Service Boundary

Business example confirming an order and creating an audit trail in the same transaction:

```java
package com.example.commerce;

import java.util.NoSuchElementException;

import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWorkflowService {

    private final CouchbaseOperations operations;

    public OrderWorkflowService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    @Transactional
    public void confirm(String tenantId,
                        String orderId,
                        String commandId) {

        OrderDocument order = operations
                .findById(OrderDocument.class)
                .one(orderId);

        if (order == null) {
            throw new NoSuchElementException(
                    "Order not found: " + orderId);
        }
        if (!tenantId.equals(order.getTenantId())) {
            throw new SecurityException(
                    "Not authorized to operate on this order");
        }

        // Repeating the same commandId can be treated as already processed.
        if ("CONFIRMED".equals(order.getStatus())
                && commandId.equals(order.getLastCommandId())) {
            return;
        }
        if (!"NEW".equals(order.getStatus())) {
            throw new IllegalStateException(
                    "Status does not allow confirmation");
        }

        order.setStatus("CONFIRMED");
        order.setLastCommandId(commandId);

        operations.save(order);

        operations.insertById(OrderEventDocument.class)
                .one(new OrderEventDocument(
                        "order-event::" + commandId,
                        orderId,
                        "ORDER_CONFIRMED",
                        commandId));
    }
}
```

With a **configured and enabled Spring Data Couchbase transaction manager**, the two Template operations above can participate in the same transaction. Spring Data Couchbase documentation requires transactional entities to have `@Version Long` to store CAS.

Conditions to verify before using this example in production:

1. The application has transaction management enabled and an appropriate `CouchbaseTransactionManager`; if multiple transaction managers exist, explicitly select the Couchbase manager.
2. The `@Transactional` method is invoked through a **Spring proxy** from another bean, not via self-invocation (e.g., `this.confirm(...)`) which bypasses proxy advice in default proxy mode.
3. The Template/repository operations used in the method are actually supported by your Spring Data version for transaction participation; do not arbitrarily mix plain SDK calls into a transaction.
4. Every entity has `@Version Long` and maps to the right collection.
5. `commandId` is server-validated and immutable for a request. Keep only pure work logic inside the body since the framework may replay the transaction.
6. Production idempotency must also handle concurrent requests, timeout/ambiguous commits, and the possibility of a command ID being misused for a different order.

**Note:** `@Transactional` does not make every arbitrary operation transactional. Queries/operations outside the supported set, or executed on a client not participating in the context, must be evaluated separately; never infer transactionality from annotation syntax alone.

### 7.2. Do Not Manually Commit When Spring Owns the Transaction

Inside the `@Transactional` method above, the code does **not** manually call `commit()` or `rollback()`. It returns or throws an exception; the transaction manager manages the lifecycle per contract. Never open a second nested SDK transaction arbitrarily just because a helper wants to feel "safer".

A helper method invoked on the same thread within the same Spring context should simply perform the appropriate data operations. Complex boundaries such as propagation, isolation, or combining with JDBC must be designed and verified against the exact transaction manager; never assume an automatic distributed transaction spans Couchbase and another database.

### 7.3. SDK: Transaction Callback Owns Its Operation Group via ctx

Pure Couchbase Java SDK example without Spring Data converters in the same snippet:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public class DirectOrderTransaction {

    private final Cluster cluster;
    private final Collection orders;
    private final Collection events;

    public DirectOrderTransaction(Cluster cluster) {
        this.cluster = cluster;
        this.orders = cluster.bucket("appdata")
                .scope("commerce")
                .collection("orders");
        this.events = cluster.bucket("appdata")
                .scope("commerce")
                .collection("order_events");
    }

    public void confirm(String orderId, String commandId) {
        cluster.transactions().run(ctx -> {
            TransactionGetResult existing =
                    ctx.get(orders, orderId);

            JsonObject content =
                    existing.contentAs(JsonObject.class);

            if (!"NEW".equals(content.getString("status"))) {
                throw new IllegalStateException(
                        "Order is no longer in NEW status");
            }

            content.put("status", "CONFIRMED");
            content.put("lastCommandId", commandId);

            ctx.replace(existing, content);
            ctx.insert(
                    events,
                    "order-event::" + commandId,
                    JsonObject.create()
                            .put("orderId", orderId)
                            .put("eventType", "ORDER_CONFIRMED")
                            .put("commandId", commandId));
        });
    }
}
```

`ctx.get`, `ctx.replace`, and `ctx.insert` are the SDK's transactional APIs. **Never call `orders.upsert(…)` or `events.insert(…)` (standard SDK calls) inside the callback assuming they belong to the transaction.** Because the callback may re-run, never charge payments, send emails, or generate new UUIDs inside it.

This pure SDK path sends/receives `JsonObject`. It does not automatically apply `@Document`, `@Field`, `@Version`, or Spring Data entity callbacks. Spring Data supports transactions via Template in certain integrations, yet you must pick **one primary transaction path per use case** and verify every operation participates in the right context.

## 8. Outside the Transaction: Side Effects and Transactional Outbox

Suppose after confirming an order, the application must send an email and publish an event to a shipping system. An error-prone way to write it:

```java
@Transactional
public void confirmAndNotify(...) {
    // Read and write order...
    // Send email right here: WRONG if transaction retries/rolls back.
    // Publish message to broker right here: WRONG before commit.
}
```

If the callback re-runs, two emails can be sent. If the email succeeds and the database rolls back, the customer receives a notification for an unconfirmed order.

**Outbox strategy:** inside the transaction, only update the order and insert an **outbox event document** with a deterministic ID. A separate worker reads the outbox after commit and publishes/notifies; it marks delivery status or retries alongside consumer idempotency.

```mermaid
flowchart LR
    A["OrderWorkflowService"] --> B["Transaction"]
    B --> C["Update OrderDocument"]
    B --> D["Insert OutboxEvent"]
    C --> E["Commit"]
    D --> E
    E --> F["Outbox worker"]
    F --> G["Publish message / email"]
    G --> H["Delivery reconciliation and deduplication"]
```

Outbox does not automatically guarantee exactly-once delivery. A worker can publish successfully and then time out while marking status, causing a duplicate publish. Downstream idempotency keys and retry/observability design are mandatory for critical tasks. Outbox TTL must also align with retention/audit policies rather than expiring prematurely before delivery is confirmed.

## 9. Reactive Lifecycle: Return the Publisher, Do Not Own Subscriptions in the Service

In WebFlux, `ReactiveCouchbaseOperations` returns `Mono<T>`/`Flux<T>`. The application service **builds the pipeline**, while the framework/subscriber at the system boundary is responsible for triggering and canceling it appropriately.

Example updating **one** document:

```java
import java.util.NoSuchElementException;

import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import reactor.core.publisher.Mono;

public class ReactiveOrderWorkflow {

    private final ReactiveCouchbaseOperations operations;

    public ReactiveOrderWorkflow(
            ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Mono<OrderDocument> confirmSingle(String id) {
        return operations.findById(OrderDocument.class)
                .one(id)
                .switchIfEmpty(Mono.error(
                        new NoSuchElementException(
                                "Order not found: " + id)))
                .flatMap(current -> {
                    if (!"NEW".equals(current.getStatus())) {
                        return Mono.error(
                                new IllegalStateException(
                                        "Invalid status"));
                    }

                    current.setStatus("CONFIRMED");
                    return operations.save(current);
                });
    }
}
```

In this method:

- `findById(...).one(id)` emits the entity if found; otherwise `Mono.empty()`.
- `switchIfEmpty` turns the absent-document case into a clear business error.
- `flatMap` writes only after obtaining a valid entity; the `save` result is chained into one pipeline.
- The method does **not** call `subscribe()`, `block()`, or start a detached thread and return before the write completes.

A WebFlux controller can return the publisher to the framework:

```java
@PostMapping("/orders/{id}/confirm")
public Mono<OrderResponse> confirm(@PathVariable String id) {
    return workflow.confirmSingle(id)
            .map(order -> new OrderResponse(
                    order.getId(), order.getStatus()));
}
```

*The controller sample above assumes `workflow` is an injected `ReactiveOrderWorkflow` bean, `OrderResponse` is a DTO, and Spring WebFlux annotations/imports are present in the project.*

### 9.1. Chaining Two Reactive Mutations Is Not Yet a Transaction

```java
public Mono<OrderDocument> confirmAndAudit(String id,
                                            String commandId) {
    return confirmSingle(id)
            .flatMap(saved -> operations
                    .insertById(OrderEventDocument.class)
                    .one(new OrderEventDocument(
                            "order-event::" + commandId,
                            id,
                            "ORDER_CONFIRMED",
                            commandId))
                    .thenReturn(saved));
}
```

The snippet above guarantees **execution order in the pipeline**: the order write succeeds before creating the event. However, if event insertion fails, the order is already updated; this is not atomicity. If committing together is mandatory, use **reactive Couchbase transactions** or `@Transactional` supported for reactive with the proper transaction manager/operator configuration for your version.

**Distinction:** `thenReturn(saved)` merely waits for the mutation publisher to complete and then returns `saved`; it neither creates a transaction nor rolls back earlier operations. Also never chain `flatMap` after a `Mono<Void>` expecting the lambda to run: an empty publisher only signals completion, so `then(...)` is required.

### 9.2. A Publisher Can Execute Multiple Times

A `Mono` is typically lazy. If subscribed twice, the pipeline can execute reads/writes twice. On insert, the second run can hit duplicate ID; on update, stale CAS can cause conflict; on sending events, duplicate side effects can happen.

Never call `subscribe()` inside a service like this:

```java
// ANTI-PATTERN: fire-and-forget; caller does not know when it finishes.
public Mono<OrderDocument> unsafe(String id) {
    Mono<OrderDocument> work = confirmSingle(id);
    work.subscribe();
    return work; // Caller's subscriber may run work a second time.
}
```

**Right approach:** return the publisher itself and let the caller/controller/worker coordinate subscription, timeouts, retries, and errors. For background jobs with their own orchestrator, subscription sits at the job boundary with explicit lifecycle rules rather than scattered in helpers.

### 9.3. flatMap, concatMap, and Ordering When Processing Multiple IDs

`flatMap` can process multiple items concurrently and does not preserve source order. `concatMap` serializes processing and preserves pipeline order:

```java
public Flux<OrderDocument> confirmSequentially(
        Flux<String> orderIds) {
    return orderIds
            .concatMap(this::confirmSingle);
}
```

Use `concatMap` when ordering or avoiding excessive concurrent mutations matters. Use `flatMap` with bounded concurrency when IDs are independent and ordering is unnecessary; if multiple items point to the **same document**, CAS conflicts can still occur. Even when processed sequentially in a `Flux`, multiple documents still do not belong to a transaction without an explicit transaction context.

### 9.4. Cancellation and Timeout Do Not Mean Rollback

Reactor's `timeout(Duration)` limits how long to wait for publisher signals. It does not guarantee a mutation already accepted by the server is undone. An HTTP client closing its connection can cancel the subscriber, while a write already sent to Couchbase may complete or remain in an ambiguous state.

Therefore, idempotency, unified deadlines, and result-reconciliation rules are needed when callers retry. Avoid calling `block()` on a WebFlux event loop.

## 10. Lifecycle of Queries, Streams, and Memory

### 10.1. Create a Query Per Call

`Query` and criteria builders are created for the current operation. Do not share a `Query` object whose skip/limit/sort config could be mutated across multiple requests.

```java
public List<OrderEventDocument> recentEvents(String orderId) {
    Query query = Query.query(
            QueryCriteria.where("orderId").is(orderId))
            .limit(50);

    return operations
            .findByQuery(OrderEventDocument.class)
            .matching(query)
            .all();
}
```

Do not run an unbounded query and then call `list.subList(0, 50)` in Java: that loads all data before slicing. If paging is needed, pass `Pageable`/limit/sort into `Query` and design matching indexes.

### 10.2. Streams Have Their Own Usage Scope

With the `stream()` terminal, the caller owns `Stream<T>` and should close it per Java's resource contract:

```java
try (java.util.stream.Stream<OrderEventDocument> stream =
        operations.findByQuery(OrderEventDocument.class)
                .matching(Query.query(
                        QueryCriteria.where("orderId").is(orderId))
                        .limit(100))
                .stream()) {

    long count = stream
            .filter(e -> "ORDER_CONFIRMED".equals(e.getEventType()))
            .count();
}
```

*The snippet above assumes valid `orderId` and `operations` variables.*

Never keep a Stream in a singleton field or return it to a controller where resource scope can no longer be controlled. `stream()` is not a shortcut to bypass query, index, or memory costs for massive datasets.

### 10.3. Scope/Collection Must Stay Consistent Within a Use Case

Entities already carry `@Scope("commerce")` and their corresponding `@Collection`. If a write call overrides to `archive.orders` while a subsequent read falls back to default `commerce.orders`, the same ID accesses **two independent documents**.

Follow clear conventions:

- Entity metadata matches the default storage location.
- Override `inScope`/`inCollection` only in use cases that explicitly require it and use the same validated resolver.
- In multi-tenant setups, derive tenant from the security context; never accept arbitrary raw collection names from HTTP clients.
- Operations inside a transaction must target the **exact right collections**. Transactions do not automatically detect wrong tenants or wrong namespaces.

## 11. TTL and CAS: Document Lifecycles Belong to Data Policy

A document's lifecycle is completely separate from a request's lifecycle. Documents may live for years, a few hours, or expire automatically after minutes.

### 11.1. TTL Defines Retention, Not Request Timeout

Example verification token lasting only 10 minutes:

```java
import java.time.Duration;

CheckoutToken token = new CheckoutToken(
        "checkout::1001", "order::1001", "PENDING");

operations.insertById(CheckoutToken.class)
        .withExpiry(Duration.ofMinutes(10))
        .one(token);
```

*`CheckoutToken` in the example is a separate entity for a token collection with `@Id`; declare its corresponding mapping in the project.*

- `withExpiry` sets the document's expiry metadata, not the timeout of the insert command.
- Never attach short TTLs to order documents that must be kept per retention policies.
- Subsequent mutations may reset or preserve TTL depending on options/APIs; fixed expiry and sliding expiry are two different policies.
- If a document has expired, a `replace` can fail; do not automatically `upsert` to resurrect a token removed by policy.

### 11.2. CAS Is a Condition on One Mutation, Not a Lock for the Entire Use Case

`@Version` holds the entity's CAS. An old CAS can stop matching when another worker modifies the document, even when both workers act on the same business status.

When a conflict happens, the retry decision belongs to the use case. For instance, handling "new order → confirmed" can re-read and allow the transition only if status is still `NEW`. Never retry indefinitely with an entity holding a stale CAS.

### 11.3. Durability and Transactions Have Different Scopes

An `insertById(OrderDocument.class).withDurability(DurabilityLevel.MAJORITY).one(order)` call requests cluster write acknowledgment for that mutation. However, durability does **not** turn two consecutive document writes into a transaction and does not create a CAS check. Inside transactions, let the transaction manager/SDK manage durability/timeout settings per your version; never pull a mutation out of the transaction context just to pass a custom option.

## 12. Deadlines, Errors, and Retries: Responsibility of the Use Case

An API may run two Couchbase commands and one business step. If each command has a five-second timeout, the total request can exceed five seconds; retries add even more time. Break down the latency budget and avoid duplicate work.

| Situation | Meaning | Responsibility |
| --- | --- | --- |
| Document not found on KV read | May be wrong key, wrong collection, or expired by TTL | Service distinguishes business 404 from infrastructure errors |
| `OptimisticLockingFailureException` | CAS changed since read | Application service re-reads, recomputes rules, bounded retry or return 409 |
| Transaction failed | Operation group did not commit per confirmed outcome | Transaction manager/context handles rollback/retry; service classifies error |
| Commit ambiguous | Cannot confirm whether transaction committed | Reconcile by command ID/state before running again |
| SQL++ query misses recent mutation | Secondary index may update asynchronously | Choose KV by ID or REQUEST_PLUS when appropriate |
| Write timeout | Server may have received or completed the write | Do not conclude failure with certainty; idempotency and reconciliation |
| Reactive client cancels | Subscriber stops waiting for result | Do not assume server rolled back the mutation |
| Sending email inside transaction callback | Side effect can repeat or happen before commit | Move outside transaction, typically via outbox |

### Retry Decision Pattern

1. Determine whether the operation definitely failed or its outcome is **uncertain**.
2. Check if the error is recoverable by retry (permission errors and missing indexes cannot be fixed by blind retries).
3. Verify the operation already has an **idempotency key** or proper CAS/transaction conditions.
4. On CAS conflicts, **re-read the document** and re-evaluate all business rules.
5. On ambiguous transaction commits, **reconcile state** by command ID before starting a new transaction.
6. Bound retry counts, backoff/jitter, and overall deadline.

Never catch all `Exception` types and return `null` or `Collections.emptyList()`. Doing so leaves callers unable to tell whether the use case succeeded, failed, or simply had no data.

## 13. Do Not Mix Consistency Guarantees

The following scenarios are easily conflated:

| Desired Guarantee | Right Mechanism | Do NOT Use as a Substitute |
| --- | --- | --- |
| One document is not overwritten from a stale read | CAS/optimistic locking | High durability |
| Two documents commit or roll back together | Couchbase Transactions | Two calls inside one Java method |
| Attribute query sees newly updated indexes | Query scan consistency `REQUEST_PLUS` when appropriate | CAS |
| Mutation reaches replication/persistence acknowledgment | Durability | Transactions or uniqueness |
| Document auto-expires after a duration | TTL/expiry | Request timeouts |
| Avoid duplicate processing when client retries | Idempotency key + business reconciliation | Relying solely on HTTP timeout or single subscription |
| Attribute query runs fast enough | Secondary index + query plan | Raising timeouts infinitely |
| Multiple requests share connection resources safely | Client reused and managed by Spring/SDK | Opening/closing Cluster per request |

When a use case needs **multiple** guarantees simultaneously, combine them within their exact scopes. For example, "update two documents, record an audit, and notify an external shipping system" typically needs a transaction for the two documents, an outbox for messaging, and idempotency downstream. Increasing durability alone does not replace the remaining mechanisms.

## 14. Lifecycle Testing and Data Testing

A test that only checks final output on the happy path will miss boundary bugs. Include scenarios such as:

| Test | How to Run | What to Verify |
| --- | --- | --- |
| Connection reuse | Send many parallel requests through Spring service | No new Cluster per request; client not closed mid-flight |
| One doc, two workers | Concurrently read CAS then write different statuses | Stale-CAS mutation is rejected; no lost updates |
| Two docs, no transaction | Trigger error when inserting audit after saving order | Partial success occurs, demonstrating the risk |
| Two docs, with transaction | Deliberately fail during audit insert | No partial-commit state when transaction rolls back |
| Transaction callback retry | Force conflict in test environment | No duplicate emails or messages sent from callback |
| Self invocation | Call `this.confirm(...)` within same bean | Verify transaction advice is not accidentally bypassed |
| Reactive double subscribe | Subscribe twice to a write publisher in test environment | Observe potential re-execution and how idempotency protects |
| Reactive cancel/timeout | Simulate slow request, cancel | Do not assume server did not write; reconciliation works |
| TTL document | Create test token with short expiry | Expires per policy without deleting orders |
| Wrong scope/collection | Same ID in active/archive | No accidental cross-collection or cross-tenant access |
| SQL++ index lag | Write KV then query by field | Understand REQUEST_PLUS impact on data and latency |
| Stream resource scope | Open stream, process inside try-with-resources | No resource leaks in long-running processing flows |

Never deliberately corrupt production data to verify rollbacks or timeouts. Use an integration environment with isolated clusters/collections capable of data isolation and reset.

## 15. Comprehensive Hands-On Lab

Prepare bucket `appdata`, scope `commerce`, and collections `orders` and `order_events`. Configure Spring Data Couchbase and a transaction manager appropriate for your library version, along with an account having required permissions.

1. **Ownership map:** Draw a diagram showing who creates/closes `Cluster`, who creates `Template`, and who owns each `Query`, transaction, and reactive subscription.
2. **Mapping:** Create `OrderDocument` and `OrderEventDocument` entities with `@Version Long`; verify ID metadata, CAS, and collection mapping.
3. **Combined reads:** Call `findById` for an order, then `findByQuery` for events. Create index `(orderId)` and inspect the query plan.
4. **CAS:** Have two threads read and modify the same order. Verify conflict and write a retry policy that does not overwrite illegally.
5. **Without transaction:** Write an order then deliberately fail inserting the event. Explain partial success.
6. **With transaction:** Put both mutations in a `@Transactional` method called via Spring proxy; trigger an error to verify rollback.
7. **Idempotency:** Resend the same `commandId` and verify no extra business event is created. Try a new `commandId` with an invalid status to confirm rejection.
8. **SDK transaction:** Rewrite the use case using `cluster.transactions().run(ctx -> …)`; verify every mutation inside the callback goes through `ctx`.
9. **Side effects:** Replace direct publish calls with an outbox event; design a worker reconciling delivery and handling republication.
10. **Reactive:** Return `Mono<OrderDocument>` from a read–modify–write method without calling `subscribe()` internally. Try `thenReturn` after event insert and confirm it is not yet a transaction.
11. **TTL:** Create a temporary token document with expiry; explain why an expired token must not be auto-upserted after a replace failure.
12. **Operations:** Design a latency budget, operation/collection logging, retry counts, CAS conflict rates, failed/ambiguous transaction metrics, and timeouts; propose alerts.

### Self-Check Questions

- If `OrderLookupService` receives an injected `CouchbaseOperations` from Spring, who is responsible for closing `Cluster`?
- Are `operations.save(order)` and `operations.insertById(event).one(event)` inside the same method implicitly atomic?
- Does `@Transactional` on a public method take effect when called via `this.confirm(...)` under standard Spring proxy mode?
- Why must a transaction callback never send emails or generate a fresh command ID on every run?
- Does CAS protect two documents in different collections within the same use case?
- Does `REQUEST_PLUS` create a consistent snapshot across separately executed `findById` and `findByQuery` calls?
- Why does `Mono.thenReturn(…)` only express ordering and not provide rollback?
- When subscribing twice to a write publisher, what behaviors can arise?
- When an HTTP request times out after a durable write, why is reconciliation via an idempotency key necessary?
- How does the resource scope of `Stream<T>` differ from the lifecycle of the `CouchbaseTemplate` Spring bean?

## Official References

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html).
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html).
- [Spring Data Couchbase — Repository Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).
- [Couchbase Java SDK — Using Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html).
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/).

> **Implementation limits:** Examples illustrate how to establish ownership and compose operations. Cross-check the Javadoc/transaction support of the exact Spring Data Couchbase, Couchbase Java SDK, and Spring Boot versions used by your project—especially `@Transactional`, `@Version Long` entities, manager beans, transaction-supported commands, and retries. This content belongs to Knowledge authoring (STEP 4) and does not replace integration testing or Content QA in STEP 6.
