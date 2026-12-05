# AsyncCassandraTemplate and AsyncCqlTemplate in Spring Data Cassandra

Accessing Cassandra does not necessarily have to block a thread waiting for a response until a statement completes. With **Spring Data Cassandra**, `AsyncCassandraTemplate` and `AsyncCqlTemplate` provide asynchronous operations built on the **Java driver**'s async mechanism, allowing an application to receive a future result and continue processing when the operation completes.

This lesson belongs to the **Asynchronous Access** chapter of the **SPRING_DATA_CASSANDRA** module: accessing Apache Cassandra via entity mapping, repositories, CassandraTemplate, and CQL, while respecting partition keys, consistency, paging, and distributed characteristics. The content distinguishes the two templates, demonstrates how to create beans, read/write entities and CQL, compose multiple tasks, propagate errors, control the number of in-flight requests, as well as scenarios where using the driver directly is needed.

> **Version Scope:** Examples target Spring Data Cassandra using Java driver 4.x and working with `CompletionStage`/`CompletableFuture`. Exact overload signatures or future types may differ between Spring Data versions; check the API for your exact dependency version before copying into production. Code examples assume Spring Boot has already configured a shared `CqlSession`.

## 1. What Does “Asynchronous” Mean in Cassandra Access?

In synchronous mode, a call can hold the current thread waiting for the result:

```java
// Synchronous: the calling thread waits while the query executes.
OrderById order = cassandraTemplate.selectOneById(orderId, OrderById.class);
```

With the asynchronous API, the call returns **a representation of an incomplete result**:

```java
// Asynchronous: receive a future and register a processing step when the result arrives.
CompletionStage<OrderById> stage =
    asyncCassandraTemplate.selectOneById(orderId, OrderById.class);

stage.thenAccept(order -> {
    // Invoked when the read completes successfully.
    // Do not perform heavy blocking work inside this callback.
});
```

Key differences:

- **Does not block the thread on the initial call:** network read/write operations are handled asynchronously by the driver.
- **Does not mean the query finishes instantly:** time for Cassandra replica processing, consistency, and network still exists.
- **Does not mean every callback runs on a new thread:** the thread executing a callback depends on completion state and the executor.
- **Does not mean any code after `thenApply` is safe to block:** callbacks may run on the driver's future-completion thread.
- **Not synonymous with Reactive Streams:** `CompletionStage` represents a single result of one operation, unlike `Flux`/`Mono` with stream semantics and backpressure.

```mermaid
sequenceDiagram
    participant API as Application thread
    participant TEMPLATE as Async template
    participant DRIVER as Java driver
    participant DB as Cassandra cluster
    API->>TEMPLATE: Call selectOneById(...)
    TEMPLATE->>DRIVER: Initiate async request
    DRIVER->>DB: CQL SELECT
    TEMPLATE-->>API: Return CompletionStage immediately
    Note over API: Thread can handle other work
    DB-->>DRIVER: Result/exception
    DRIVER-->>API: Complete future
    Note over API: Callback processes the result
```

**Async cannot fix a broken query design.** If `WHERE` is missing a partition key or requires scanning a very large partition, the query is still expensive—the calling thread simply does not sit around waiting synchronously.

## 2. Comparing AsyncCassandraTemplate and AsyncCqlTemplate

The two abstractions serve **two different levels** of the application:

| Criterion | `AsyncCassandraTemplate` | `AsyncCqlTemplate` |
| --- | --- | --- |
| Level of operation | Entity mapping: Java objects, tables, keys, converters. | CQL close to the Java driver: statements, bind values, callbacks/results. |
| Suitable use cases | Entity CRUD, queries combined with mapping, domain services. | Custom CQL, updating specific columns, conditional CQL, reading driver results. |
| Input data | Entity class, entity instance, ID, query API. | CQL/statement and bind values. |
| Return data | Future containing entities, lists, or operation results depending on the method. | Future containing CQL results or specific mapped results. |
| Who manages mapping? | Spring Data Cassandra mapping/conversion. | The caller handles Row/DTO when using low-level CQL. |
| Automatically chooses an efficient partition key? | No. | No. |
| Automatically creates multi-partition ACID transactions? | No. | No. |
| Automatically closes the session after each request? | No; uses the application-lifecycle session. | Same. |

The classes are typically located in:

```java
import org.springframework.data.cassandra.core.AsyncCassandraTemplate;
import org.springframework.data.cassandra.core.cql.AsyncCqlTemplate;
```

You can think of them as:

- `CassandraTemplate` is the synchronous class for entity operations; **`AsyncCassandraTemplate`** is its corresponding asynchronous abstraction.
- `CqlTemplate` is the synchronous class for CQL operations; **`AsyncCqlTemplate`** is its corresponding asynchronous abstraction.
- **Java driver `CqlSession`** sits underneath and also provides `executeAsync(...)`, `AsyncResultSet`, and low-level statement options.

Do not confuse the template name with “spawning a new thread for every query”. The core mechanism relies on the driver's async requests and completion pipeline.

## 3. Configuring Beans Properly for the Spring Lifecycle

### 3.1. Shared CqlSession

A Spring Boot application typically configures Cassandra using properties:

```yaml
spring:
  cassandra:
    contact-points: cassandra-1.internal:9042,cassandra-2.internal:9042
    local-datacenter: dc1
    keyspace-name: commerce
    # username, password, TLS, and timeouts must come from secure configuration.
```

Hostnames are only examples. Do not create a new `CqlSession` per HTTP request, because a session manages connection pools, cluster metadata, and background resources; repeated initialization causes overhead and resource leaks.

If the application uses existing starters, check which beans are already auto-configured before defining duplicate beans of the same type.

### 3.2. Registering the Two Async Templates

Example configuration when explicit declaration is needed:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.AsyncCassandraTemplate;
import org.springframework.data.cassandra.core.convert.CassandraConverter;
import org.springframework.data.cassandra.core.cql.AsyncCqlTemplate;

@Configuration
public class AsyncCassandraConfig {

    @Bean
    AsyncCqlTemplate asyncCqlTemplate(CqlSession session) {
        return new AsyncCqlTemplate(session);
    }

    @Bean
    AsyncCassandraTemplate asyncCassandraTemplate(
            CqlSession session, CassandraConverter converter) {
        return new AsyncCassandraTemplate(session, converter);
    }
}
```

Configuration principles:

1. Accept the Spring-managed `CqlSession` and `CassandraConverter`.
2. Use the **same session** for both abstractions.
3. Let the ApplicationContext manage closing the session on application shutdown.
4. Never call `session.close()` inside a service or a query callback.
5. Check the constructors supported by your version of Spring Data Cassandra; some versions have different overloads or already auto-configure async beans.

`CassandraConverter` handles Java type conversion, entity metadata, and the application's custom converters. You should use the same converter if the async service must maintain consistent mapping with repositories and synchronous templates.

## 4. Query-Driven Table Design Before Writing Async Code

Suppose the application exposes the following APIs:

- `GET /orders/{id}`: look up an order by ID.
- `POST /orders`: create an order.
- `PATCH /orders/{id}/state`: conditionally update a status.

Table serving queries by ID:

```sql
-- Keyspace commerce is assumed to already exist and be selected in the session.
CREATE TABLE commerce.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    total_amount decimal,
    created_at timestamp,
    version bigint
);
```

Columns and roles:

| CQL Column | Role | Corresponding Java Type |
| --- | --- | --- |
| `order_id uuid` | Partition key and full primary key. | `UUID` |
| `customer_id uuid` | Business reference data. | `UUID` |
| `status text` | Order status. | `String` |
| `total_amount decimal` | Total amount. | `BigDecimal` |
| `created_at timestamp` | Order creation timestamp. | `Instant` |
| `version bigint` | Business version for CAS when used. | `Long` |

Efficient read path:

```sql
SELECT *
FROM commerce.orders_by_id
WHERE order_id = 11111111-1111-1111-1111-111111111111;
```

Conversely, the query:

```sql
-- customer_id is not a partition key in this table.
SELECT * FROM commerce.orders_by_id
WHERE customer_id = 22222222-2222-2222-2222-222222222222;
```

does not automatically become valid just because a service invokes it through `AsyncCassandraTemplate`. If you need to list orders by customer, design an **appropriate query table** or an index suitable for your workload and Cassandra version.

## 5. Entity Mapping for AsyncCassandraTemplate

An entity mapping the `orders_by_id` table:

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

    @Column("customer_id")
    private UUID customerId;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Column("created_at")
    private Instant createdAt;

    @Column("version")
    private Long version;

    public OrderById() {}

    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID id) { orderId = id; }

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID id) { customerId = id; }

    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }

    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal value) { totalAmount = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }

    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }
}
```

In this example, `version` **does not yet carry `@Version`** because this lesson separates basic async entity operations from the framework's optimistic locking strategy. If you use `@Version`, you must understand new-state detection and LWT; do not blindly add the annotation while also updating the version with unconditional CQL.

### 5.1. Reading by Full Primary Key

```java
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import org.springframework.data.cassandra.core.AsyncCassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class AsyncOrderReader {

    private final AsyncCassandraTemplate template;

    public AsyncOrderReader(AsyncCassandraTemplate template) {
        this.template = template;
    }

    public CompletionStage<OrderById> load(UUID orderId) {
        // The call does not hold the thread waiting for SELECT to finish.
        return template.selectOneById(orderId, OrderById.class);
    }
}
```

`CompletionStage` describes **the ability to continue processing** once a result is available; calling code does not need to know how a concrete `CompletableFuture` is implemented. For your API/version, verify the **row-not-found contract** (for example, a `null` result or another wrapper) so it can be translated into an appropriate HTTP 404.

Do not write `return template.selectOneById(...).toCompletableFuture().join();` in a service and call it async: `join()` turns the call into a **blocking wait**.

### 5.2. Writing an Entity and Handling the Result

```java
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import org.springframework.data.cassandra.core.AsyncCassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class AsyncOrderWriter {

    private final AsyncCassandraTemplate template;

    public AsyncOrderWriter(AsyncCassandraTemplate template) {
        this.template = template;
    }

    public CompletionStage<OrderById> create(
            UUID customerId, java.math.BigDecimal amount) {
        OrderById row = new OrderById();
        row.setOrderId(UUID.randomUUID());
        row.setCustomerId(customerId);
        row.setStatus("NEW");
        row.setTotalAmount(amount);
        row.setCreatedAt(Instant.now());

        return template.insert(row);
    }
}
```

In this example:

- `insert(row)` is an async operation at the mapping layer; it does not manually spawn a blocking thread.
- The `UUID` is generated **once before sending the request**.
- When retrying at the business layer, you must keep the same `orderId` if you want to avoid creating duplicate orders.
- Do not assume a plain `insert` is equivalent to `INSERT IF NOT EXISTS`; if you need create-only semantics, use the supported condition according to the version's protocol or CQL LWT.
- Do not mutate properties of `row` from multiple concurrent threads while the request is using that object.

## 6. AsyncCqlTemplate: Writing Raw CQL and Binding Values

`AsyncCqlTemplate` is suitable when you need direct control over the CQL statement, especially for **partial updates** or conditions that are awkward to express via entity mapping.

### 6.1. Updating Status with a CQL Statement

```java
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import org.springframework.data.cassandra.core.cql.AsyncCqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class AsyncOrderStateWriter {

    private final AsyncCqlTemplate cql;

    public AsyncOrderStateWriter(AsyncCqlTemplate cql) {
        this.cql = cql;
    }

    public CompletionStage<Boolean> markPaid(UUID orderId) {
        return cql.execute(
            "UPDATE commerce.orders_by_id " +
            "SET status = ? WHERE order_id = ?",
            "PAID", orderId
        );
    }
}
```

The `?` marker in `AsyncCqlTemplate.execute(...)` represents a **CQL value** bound positionally. It differs from `?0`/`?1` in repository `@Query` annotations: do not mix the two API layers.

**Do not interpret `Boolean true` as “updated exactly one existing row”.** For an UPDATE without `IF`, Cassandra can upsert by key; the applied boolean is not JDBC's `affectedRows`.

### 6.2. Conditional Update with LWT

If business rules only allow `NEW → PAID`:

```java
import java.util.UUID;
import java.util.concurrent.CompletionStage;

public CompletionStage<Boolean> markPaidIfNew(UUID orderId) {
    return cql.execute(
        "UPDATE commerce.orders_by_id " +
        "SET status = ? WHERE order_id = ? IF status = ?",
        "PAID", orderId, "NEW"
    );
}
```

This snippet assumes it lives inside a service with an `AsyncCqlTemplate cql` field.

Results:

| Future Completion | Meaning |
| --- | --- |
| `true` | The LWT condition was applied. |
| `false` | The condition was not satisfied; the requested mutation was not applied. |
| Future completes with an exception | A CQL/driver/network/timeout error occurred; **not equivalent to false**. |

LWT incurs extra round-trips and coordination (Paxos). Use it when you have a specific concurrency reason, rather than enabling it on every write simply because the service uses an async API.

### 6.3. Binding Cannot Be Used for Table/Column Names

Valid:

```sql
UPDATE commerce.orders_by_id
SET status = ?
WHERE order_id = ?;
```

Invalid as a way to parameterize identifiers:

```sql
-- Cannot bind table/column names as values.
UPDATE ? SET ? = ? WHERE order_id = ?;
```

If you need to choose among multiple tables, select from an **allowlist of identifiers** and construct the statement explicitly. Never accept raw CQL or table names from untrusted requests.

## 7. CompletionStage: Chaining Non-Blocking Processing Steps

`CompletionStage`/`CompletableFuture` provides many composition operators. Three key methods to master:

| Method | When to Use | Returns |
| --- | --- | --- |
| `thenApply(fn)` | Transform an available result into a new value **synchronously and quickly**. | A stage of the transformed value. |
| `thenCompose(fn)` | The next step is **also asynchronous**, requiring nested futures to be “flattened”. | A sequential stage of the new operation. |
| `thenCombine(other, fn)` | Two independent results combined after both complete. | A stage holding the combined value. |
| `whenComplete(action)` | Observe success/failure for lightweight logging/metrics/cleanup. | A stage preserving the original result or error (unless the callback throws). |
| `handle(fn)` | Transform both success and failure paths into a new result. | A stage of the value returned by the function. |

### 7.1. thenApply: Mapping an Entity to a DTO

```java
public record OrderView(
    UUID orderId,
    String status,
    java.math.BigDecimal amount
) {}

public CompletionStage<OrderView> getView(UUID id) {
    return template.selectOneById(id, OrderById.class)
        .thenApply(row -> {
            if (row == null) {
                return null; // The HTTP layer will translate this to 404.
            }
            return new OrderView(
                row.getOrderId(),
                row.getStatus(),
                row.getTotalAmount()
            );
        });
}
```

Small, non-blocking DTO mapping fits `thenApply`. Do not invoke JDBC, synchronous REST calls, or `Thread.sleep(...)` inside the callback.

### 7.2. thenCompose: Next Step Depends on the Previous Step's Result

Suppose when creating an order, the application wants to verify it with an independent query after writing:

```java
public CompletionStage<OrderById> createThenRead(OrderById row) {
    return template.insert(row)
        .thenCompose(saved ->
            template.selectOneById(saved.getOrderId(), OrderById.class)
        );
}
```

**Do not write:**

```java
// Wrong return type: creates nested futures.
var nested = template.insert(row)
    .thenApply(saved ->
        template.selectOneById(saved.getOrderId(), OrderById.class)
    );
```

`thenApply` here produces a stage of a stage; `thenCompose` is the right operator to **chain** two asynchronous operations.

**Warning:** Reading back after writing is not a mechanism that guarantees absolute consistency across every topology. With distributed data, the outcome depends on read/write consistency levels, replica convergence, and concurrent writers. Do not add an extra SELECT just to “be sure it was written” without a concrete business requirement.

### 7.3. Two Independent Queries with thenCombine

```java
CompletionStage<OrderById> first =
    template.selectOneById(firstId, OrderById.class);
CompletionStage<OrderById> second =
    template.selectOneById(secondId, OrderById.class);

CompletionStage<Integer> countFound = first.thenCombine(
    second,
    (a, b) -> (a != null ? 1 : 0) + (b != null ? 1 : 0)
);
```

The two SELECT queries can execute concurrently. However, **unbounded fan-out** (for instance, 100,000 async queries in a `for` loop) can overload the driver/coordinator/cluster. You must bound the number of in-flight requests—covered in section 11.

## 8. Where Do Completion Callbacks Run? Do Not Block I/O Threads

A dangerous assumption is that “a CompletableFuture callback always runs on a dedicated business thread”. In reality:

- Callbacks like `thenApply`/`thenAccept` without the `Async` suffix may execute immediately on the thread completing the stage or the registering thread, depending on timing.
- When the future is completed by the driver, a fast callback may run on the driver's completion thread.
- Callbacks like `thenApplyAsync`/`thenComposeAsync` can use a supplied executor; if none is specified, behavior depends on Java's default executor.
- Spawning a new thread for each Cassandra request is **not** an efficient async implementation.

### 8.1. Offload Heavy CPU Work to a Dedicated Executor

For example, an entity requiring CPU-intensive transformation after the query:

```java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public CompletionStage<HeavyReport> loadAndTransform(
        UUID id, Executor computeExecutor) {

    return template.selectOneById(id, OrderById.class)
        .thenApplyAsync(row -> {
            if (row == null) {
                throw new IllegalArgumentException("Order not found");
            }
            return heavyTransform(row);
        }, computeExecutor);
}
```

Here `heavyTransform(row)` is an application-defined business function and `computeExecutor` is an executor with a **bounded** pool/queue. Do not run large CPU transformations on a driver I/O thread. Likewise, do not use an unbounded executor to “cure” a bottleneck: that just shifts pressure onto application CPU/memory.

### 8.2. Operations to Avoid Inside Callbacks

- `future.get()`/`future.join()` waiting on another request.
- `Thread.sleep(...)` waiting for data convergence.
- Synchronous REST clients or JDBC queries that may wait a long time.
- Writing files or compressing/serializing very large payloads directly on the callback thread.
- Iterating over millions of results into an unbounded `List`.

If you genuinely must integrate a blocking library, offload it to a managed executor and calculate resource bounds, or consider a different workflow.

## 9. Asynchronous Errors: Failures Live in the Future, Not Necessarily at the Call Site

An async query may return a future **successfully in terms of request creation**, and only later **complete exceptionally** due to a Cassandra timeout, missing permissions, invalid CQL, or insufficient replicas.

```java
CompletionStage<OrderById> operation =
    template.selectOneById(orderId, OrderById.class);

operation.whenComplete((row, error) -> {
    if (error != null) {
        // Record metrics and trace; do not log sensitive data.
        logger.warn("Cassandra async read failed for requestId={}",
                    requestId, error);
    }
});
```

`logger` and `requestId` are variables from the service/observability context, not beans created by the template. `whenComplete` should primarily observe; if you need to turn an error into another result, use `handle` or `exceptionally` with care.

### 9.1. Unwrapping Exceptions Properly

In some Java async code paths, exceptions may be wrapped in `CompletionException` or `ExecutionException`. When classifying errors:

```java
import java.util.concurrent.CompletionException;

static Throwable rootCompletionCause(Throwable error) {
    Throwable current = error;
    while (current instanceof CompletionException
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

If test results are retrieved via `future.get(...)`, Java may use `ExecutionException`; handle the corresponding wrapper. Do not catch all `RuntimeException` and retry blindly, because that can include programming errors, converter/mapping bugs, and permanent failures.

### 9.2. Distinguishing Conflict, Timeout, and Unavailable

| Outcome | Interpretation | Handling Direction |
| --- | --- | --- |
| LWT completes with `applied=false` | Condition not satisfied. | Return conflict or re-read business state. |
| `WriteTimeoutException` | Insufficient write responses before deadline. | **Not certain the mutation was not applied**; reconcile/idempotency. |
| `UnavailableException` | Not enough replicas to meet required consistency. | Check RF, CL, topology; retry per policy. |
| `ReadTimeoutException` | Insufficient read responses. | Do not conclude “row does not exist”. |
| Driver/connection timeout | Client received no complete response. | Possible unknown outcome; investigate. |
| Invalid query / missing table / permission | Schema/CQL or authorization error. | Fix the root cause; do not retry blindly. |

**Especially on the write path:** a timeout does not mean Cassandra rolled back. An exceptional future result can mask an unknown server-side outcome. Before retrying, verify that the mutation is **idempotent** and that external side effects are not executed twice.

## 10. Cancellation and Timeouts on the Application Side

Do not assume that cancelling a `CompletableFuture` means Cassandra stopped processing the mutation.

Suppose an HTTP request times out while Cassandra is processing:

1. The HTTP layer may stop waiting and mark the request timed out.
2. The Java driver/Cassandra may still continue the work or have already applied the mutation.
3. A subsequent retry can write duplicates or hit a conflict because the first attempt succeeded.
4. A cancelled/timed-out future on the client **is not proof of rollback**.

```mermaid
flowchart TD
    START["HTTP request"] --> SEND["Async INSERT/UPDATE"]
    SEND --> Q{"Result arrives before HTTP deadline?"}
    Q -->|"Yes"| RESULT["Return success/conflict per result"]
    Q -->|"No"| UNKNOWN["Client timed out waiting"]
    UNKNOWN --> CHECK["Reconcile by operationId and primary key"]
    CHECK --> NEXT["Safe retry or transition to next handling"]
```

### 10.1. Managing Multiple Timeout Layers

Distinguish between:

- **Driver request timeout**: deadline waiting for Cassandra's response.
- **Spring MVC/WebFlux/HTTP server timeout**: deadline for handling the API request.
- **Client timeout**: browser/gateway stops waiting.
- **Workflow deadline**: duration the business flow accepts a request as in-progress.

If each layer retries independently, total actual queries can multiply several times over. Design a unified retry/backoff policy and an **idempotency key** across layers.

Do not return HTTP 200 “saved” simply because a stage was created. Success must come from a **successfully completed future** and its corresponding business contract.

## 11. Concurrency and Backpressure: Async Does Not Mean Unbounded Sending

An application can spawn thousands of futures very quickly:

```java
// Anti-pattern: unbounded fan-out.
for (OrderById row : aMillionOrders) {
    asyncCassandraTemplate.insert(row);
}
```

This does not block the calling thread for long, yet it still increases:

- Outstanding request count and memory holding statements/futures/callbacks.
- Queues and traffic between the application and the driver/coordinator.
- p95/p99 latency, timeouts, and retry storms.
- Hot partitions when many requests hit the same partition key.
- Risk of the application shutting down before futures finish, leaving outcomes unknown.

### 11.1. Bounding Concurrent Requests

A simple approach is to process data in **small bounded groups**, awaiting each group's completion in a managed background task:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public CompletionStage<Void> insertSmallBatchOfIndependentRows(
        List<OrderById> rows) {

    // Demo method accepts input ALREADY bounded by the caller,
    // e.g., at most 20 elements, never one million rows.
    if (rows.size() > 20) {
        throw new IllegalArgumentException("Too many rows");
    }

    List<CompletableFuture<?>> pending = new ArrayList<>();

    for (OrderById row : rows) {
        pending.add(
            asyncCassandraTemplate.insert(row).toCompletableFuture()
        );
    }

    // Not a CQL BATCH: these are 20 separate requests.
    return CompletableFuture.allOf(
        pending.toArray(new CompletableFuture[0])
    );
}
```

This snippet illustrates a **pre-bounded group of requests**. `allOf(...)` completes when all futures finish; if one future fails, the combined stage may fail—but **the remaining requests do not automatically roll back**.

If callers supply millions of records, you need a pipeline with **admission control**, a finite outstanding window, or a worker queue with bounded concurrency; do not split into groups and launch all groups concurrently. For bulk ingestion, measure driver/cluster load and partition distribution.

### 11.2. Async Requests Differ from CQL BATCH

Multiple parallel `insert(row)` calls are **not** a `BEGIN BATCH ... APPLY BATCH`:

- Each query has its own timeout, CL, retry, and outcome.
- `CompletableFuture.allOf` does not provide atomicity.
- CQL batches have their own semantics (logged/unlogged/counter), and likewise do not provide ACID transactions across multiple partitions.
- Stuffing many independent records into a large logged batch **does not automatically increase throughput**.

Bounding concurrency typically yields better real-world results than “batching everything” when the goal is ingesting independent data.

## 12. Asynchronous Paging: AsyncResultSet and Stateful Continuation

A query can return thousands of rows within the same partition. With Java driver 4.x, `executeAsync` returns an `AsyncResultSet`, allowing you to process the **current page** and fetch the **next page** in a controlled manner.

### 12.1. CQL by Composite Partition Key

Example events table:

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

Query:

```sql
SELECT occurred_at, event_id, event_type
FROM commerce.events_by_tenant_day
WHERE tenant_id = 'shop-42'
  AND event_day = '2026-11-25';
```

The two columns `tenant_id` and `event_day` identify **a single partition**. `AsyncResultSet` does not make a query missing a partition key valid or efficient.

### 12.2. Reading One Page with Driver 4.x

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletionStage;

public record EventBrief(
    java.time.Instant occurredAt,
    java.util.UUID eventId,
    String eventType
) {}

public CompletionStage<List<EventBrief>> firstPage(
        CqlSession session, String tenantId, LocalDate day) {

    PreparedStatement prepared = session.prepare(
        "SELECT occurred_at, event_id, event_type " +
        "FROM commerce.events_by_tenant_day " +
        "WHERE tenant_id = ? AND event_day = ?"
    );

    BoundStatement stmt = prepared
        .bind(tenantId, day)
        .setPageSize(20);

    return session.executeAsync(stmt).thenApply(asyncRows -> {
        List<EventBrief> result = new ArrayList<>();

        for (Row row : asyncRows.currentPage()) {
            result.add(new EventBrief(
                row.getInstant("occurred_at"),
                row.getUuid("event_id"),
                row.getString("event_type")
            ));
        }

        // Only convert rows from the first page to DTOs.
        // APIs needing a nextCursor must store/represent the paging state properly.
        return result;
    });
}
```

In this example, `session.prepare` is inline for illustration; in a production service you should **cache/prepare once** for repeated queries rather than preparing on every HTTP request. Statement preparation can be a blocking operation; do not perform it inside a driver completion callback.

### 12.3. Fetching the Next Page

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import java.util.concurrent.CompletionStage;

// page is the AsyncResultSet just received from executeAsync.
public CompletionStage<AsyncResultSet> nextPage(AsyncResultSet page) {
    if (!page.hasMorePages()) {
        return java.util.concurrent.CompletableFuture.completedFuture(page);
    }
    return page.fetchNextPage();
}
```

Once the next `AsyncResultSet` arrives, read `currentPage()` of the **new page**. A chain of `fetchNextPage()` calls does not block threads like `get()`/`join()`, but you still need to bound the number of pages and total data volume.

**Do not infer that data has ended because `currentPage()` has fewer than `pageSize` rows**: Cassandra may return shorter pages depending on conditions. Always rely on `hasMorePages()` or the API's continuation signal.

### 12.4. PagingState Is Not OFFSET

- Cassandra does not support arbitrary `OFFSET` like an RDBMS.
- PagingState is an **opaque** continuation state tied to the statement and bound values.
- Never reuse one tenant/day's state to read another tenant/day.
- Paging across multiple HTTP requests requires a **nextCursor** protected for integrity, expiry, query fingerprint, and tenant authorization checks.
- Paging **does not provide a snapshot** of the entire dataset when writes/deletes/TTLs occur between pages.

An async method returning `CompletionStage<List<T>>` may have already **collected multiple pages** if the high-level API was designed that way. To control individual pages and memory budgets, choose an API explicit about paging, such as the driver's `AsyncResultSet` or a version-appropriate `Slice` mechanism.

## 13. Consistency and Statement Options in Async Access

Async does not change Cassandra's consistency semantics. A `LOCAL_QUORUM` operation still requires the corresponding replicas in the local DC, even though the future returns immediately to the calling thread.

If per-request consistency is needed, the Java driver supports statement options:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement query = SimpleStatement.builder(
        "SELECT status FROM commerce.orders_by_id WHERE order_id = ?")
    .addPositionalValue(orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(20)
    .build();

CompletionStage<com.datastax.oss.driver.api.core.cql.AsyncResultSet> stage =
    session.executeAsync(query);
```

`orderId` and `session` are variables in the service using the driver. `LOCAL_QUORUM` only achieves the expected threshold when the keyspace RF and topology match; do not pick a CL without understanding cluster configuration.

### 13.1. An Async Request Can Still Have an Unknown Outcome

Suppose a service writes `status='PAID'` with CL `LOCAL_QUORUM`:

1. The driver sends the statement.
2. Replicas receive the mutation.
3. The response is lost, and the future fails due to timeout.
4. An HTTP retry performs the write again.

If re-writing the exact same value, the final state may match intent, yet **timestamps, TTLs, versions, and business side effects** can differ. With counters, list appends, or LWT, blind retries are especially dangerous.

Therefore:

- Place an **idempotency key** at the business layer.
- Keep the business primary key stable across retries.
- Distinguish **CAS false** from timeouts.
- Measure and cap retries, using backoff/jitter.
- Design reconciliation when you cannot be sure whether a mutation applied.

### 13.2. LWT with the Async Driver

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement changeIfNew = SimpleStatement.builder(
        "UPDATE commerce.orders_by_id " +
        "SET status = ? WHERE order_id = ? IF status = ?")
    .addPositionalValues("PAID", orderId, "NEW")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .build();

CompletionStage<Boolean> applied =
    session.executeAsync(changeIfNew)
        .thenApply(result -> result.wasApplied());
```

`wasApplied()` confirms the LWT condition was applied when **a valid response exists**. If the stage fails with a timeout, **do not** treat the result as `false`. `LOCAL_SERIAL` must be evaluated against your topology/multi-DC setup and application consistency policy, not assumed for every system.

## 14. Spring MVC/WebFlux: Keeping Async from Persistence to HTTP

If the persistence layer returns a future but the controller immediately calls `join()`, the benefits of an asynchronous architecture are reduced or lost.

### 14.1. Spring MVC Returning Async Results

```java
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final AsyncOrderReader reader;

    public OrderController(AsyncOrderReader reader) {
        this.reader = reader;
    }

    @GetMapping("/{id}")
    public CompletionStage<ResponseEntity<OrderById>> get(
            @PathVariable UUID id) {
        return reader.load(id)
            .thenApply(order -> order == null
                ? ResponseEntity.notFound().build()
                : ResponseEntity.ok(order));
    }
}
```

In Spring MVC versions supporting asynchronous return values, a controller can return `CompletionStage`/`CompletableFuture` so the framework completes the HTTP response when the result is ready. **Check your framework version** and web-layer async timeout configuration.

Do not call `.get()` in the controller; do not use `Thread.sleep` to wait. Stage exceptions should be translated into appropriate HTTP errors via Spring's exception handler/async mechanism, never returning 200 before Cassandra responds.

### 14.2. Async Templates vs. ReactiveCassandraTemplate

If the application uses WebFlux, you can bridge a future to a `Mono` when needed:

```java
import reactor.core.publisher.Mono;

// reader.load(id) returns CompletionStage<OrderById>.
Mono<OrderById> mono = Mono.fromCompletionStage(reader.load(id));
```

This is an **integration example** when a project already uses Reactor. It does not turn a `CompletionStage` into a query natively supporting row-level Reactive Streams backpressure. Furthermore, because `reader.load(id)` is invoked immediately when creating the `Mono` above, the Cassandra request **may already have started before a subscriber subscribes**.

If you want to defer future creation until subscription time:

```java
Mono<OrderById> deferred =
    Mono.defer(() -> Mono.fromCompletionStage(reader.load(id)));
```

When the pipeline is fully reactive and requires streaming/backpressure per Reactor conventions, consider **ReactiveCassandraTemplate** or reactive repositories instead of mixing large numbers of CompletableFutures into the event loop without control.

## 15. Context Propagation, Logging, and Tracing

In async code, data stored in `ThreadLocal` may **not automatically follow callbacks** because callbacks can execute on different threads.

Common context examples:

- Trace ID/span to correlate requests.
- Request ID and correlation ID.
- Authenticated user identity and tenant ID.
- Locale or audit metadata.
- Transaction context from other frameworks.

Do not assume a `SecurityContextHolder`/MDC set on the HTTP thread remains intact when a driver callback completes.

### 15.1. Prefer Immutable Parameters

An approach less dependent on thread-local context:

```java
public record ReadOrderContext(
    UUID requestId,
    UUID tenantId,
    UUID orderId
) {}

public CompletionStage<OrderById> loadForTenant(ReadOrderContext context) {
    // Check tenant authorization before calling the DB.
    // The demo orders_by_id table does not use tenantId as a partition key;
    // proper authorization checks must happen before returning data.
    return template.selectOneById(context.orderId(), OrderById.class);
}
```

In multi-tenant environments, **do not treat holding `tenantId` in a context object as performing authorization**. A table keyed solely by ID could allow cross-tenant access if the service does not enforce authorization. A tenant-scoped schema design or authorization layer must handle that.

### 15.2. Observability: What Should Be Measured?

| Group | Metrics / Attributes |
| --- | --- |
| Client | Request rate, p50/p95/p99 latency, timeouts, retries, cancellations. |
| Outstanding | Number of incomplete futures/requests, queue depth, saturation. |
| Query | CQL shape/hash, partition key pattern, page size, result size. |
| Cluster | Coordinator load, replica latency, unavailable errors, hot partitions. |
| Paging | Number of pages fetched, row/byte counts, cursor continuation failures. |
| Business | Operation ID, idempotency state, CAS conflicts, stale results. |

Avoid logging raw CQL together with sensitive data. Use driver/Spring statement tracing and telemetry according to company policy, avoiding secrets/passwords or PII payloads.

## 16. Testing AsyncCassandraTemplate and AsyncCqlTemplate

**Unit tests** are useful for verifying composition and exception handlers. However, to verify mapping, bind parameters, CQL, CL, and LWT, you need **integration tests running against real Cassandra** matching your project version.

### 16.1. Testing Async Insert Then Select with a Future Deadline

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.AsyncCassandraTemplate;

@SpringBootTest
class AsyncOrderIntegrationTest {

    @Autowired
    AsyncCassandraTemplate template;

    @Test
    void insertAndReadByPrimaryKey() throws Exception {
        UUID id = UUID.randomUUID();

        OrderById row = new OrderById();
        row.setOrderId(id);
        row.setCustomerId(UUID.randomUUID());
        row.setStatus("NEW");
        row.setTotalAmount(new BigDecimal("150000.00"));
        row.setCreatedAt(Instant.now());

        var stage = template.insert(row)
            .thenCompose(saved ->
                template.selectOneById(saved.getOrderId(), OrderById.class)
            );

        // Blocking only at the JUnit test boundary with an explicit timeout.
        OrderById loaded = stage.toCompletableFuture()
            .get(10, TimeUnit.SECONDS);

        assertNotNull(loaded);
        assertEquals(id, loaded.getOrderId());
        assertEquals("NEW", loaded.getStatus());
    }
}
```

**Do not copy this `get(10, TimeUnit.SECONDS)` call into controllers or driver callbacks.** In a JUnit test it is a bounded way to await assertions; in production the async chain must be propagated onward.

### 16.2. Testing AsyncCqlTemplate with IF and Boolean Result

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.cassandra.core.cql.AsyncCqlTemplate;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class AsyncCqlConditionalIntegrationTest {

    @Autowired
    AsyncCqlTemplate asyncCql;

    @Test
    void conditionalUpdateOnlyAppliesOnce() throws Exception {
        UUID id = UUID.randomUUID();

        asyncCql.execute(
            "INSERT INTO commerce.orders_by_id (order_id, status) " +
            "VALUES (?, ?)", id, "NEW"
        ).get(10, TimeUnit.SECONDS);

        boolean first = asyncCql.execute(
            "UPDATE commerce.orders_by_id SET status=? " +
            "WHERE order_id=? IF status=?",
            "PAID", id, "NEW"
        ).get(10, TimeUnit.SECONDS);

        boolean second = asyncCql.execute(
            "UPDATE commerce.orders_by_id SET status=? " +
            "WHERE order_id=? IF status=?",
            "CANCELLED", id, "NEW"
        ).get(10, TimeUnit.SECONDS);

        assertTrue(first);
        assertFalse(second);
    }
}
```

This test assumes the `execute` overload returns `CompletableFuture<Boolean>` in your Spring Data version. If your project's API exposes only `CompletionStage`, use `toCompletableFuture().get(...)` at the test boundary. Confirm the exact return type in your current version's API.

**Do not test timeouts** by mocking `execute` to throw an exception and concluding the row does not exist in Cassandra. Mocks only verify Java handlers; observing unknown outcomes requires fault injection against a real cluster.

### 16.3. Additional Mandatory Test Cases

1. **ID not found:** API returns 404/empty per contract, without accidentally sending HTTP 200 with `null`.
2. **Mismatched bind data types:** UUID, date, timestamp, custom converters.
3. **CQL errors / missing permissions:** future completes exceptionally, not swallowed or converted into a successful result.
4. **LWT condition false:** verify `false` is mapped to conflict, not a network error.
5. **Write timeout:** handler produces an uncertain state and triggers reconciliation rather than blind retries.
6. **Fan-out:** enforce outstanding limits, measure memory and latency under high load.
7. **Paging:** read multiple pages, stop accurately on `hasMorePages()`, do not mix tenant or query state.
8. **Cluster node failure:** verify CL, retries, and recovery in a multi-replica environment; a single Cassandra container is insufficient to prove quorum fault tolerance.
9. **Application context shutdown:** session closes once after managed tasks, never closed prematurely by a service.
10. **Context propagation:** trace/request ID inside callbacks matches the chosen telemetry mechanism.

## 17. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| “Async makes Cassandra faster” | Async saves thread waiting time, not replica/network cost automatically. | Benchmark against real SLAs and workloads. |
| Calling `join()` in a controller | Turns the execution path blocking. | Return the future/CompletionStage to the web framework. |
| Using `thenApply` when callback returns a future | Produces nested futures. | Use `thenCompose`. |
| Calling blocking JDBC/HTTP inside completion callbacks | Can block I/O/completion threads. | Use a dedicated bounded executor or matching async APIs. |
| Launching hundreds of thousands of futures at once | Exhausts memory/queues/connections, causing timeout storms. | Bounded concurrency, logical batching, backpressure. |
| Creating a `CqlSession` per request | Wastes resources and breaks lifecycle management. | ApplicationContext-scoped session/bean. |
| Closing the session when one future completes | Breaks other queries sharing the session. | Let Spring manage closing. |
| Interpreting `execute()=true` as an update count | Cassandra updates can upsert. | Understand the exact statement/result contract. |
| Changing CL to fix a bad partition key | CL does not create an access path. | Design tables around queries. |
| Using repository `?0` syntax with raw CQL driver | Mixes placeholders across two layers. | Use `?` or the bind syntax of the respective API. |
| Treating future timeout as rollback | The server may have already applied the mutation. | Idempotency and reconciliation. |
| Assuming `allOf` forms an atomic batch | Independent futures do not create a transaction. | Design an explicit business workflow. |
| Fetching all pages into a `List` | Still causes memory pressure despite async requests. | Process page-by-page and enforce result limits. |
| Assuming `Mono.fromCompletionStage` is always a lazy Cassandra request | The future may start before subscription. | Use `Mono.defer` when needed, or `ReactiveCassandraTemplate`. |
| Assuming thread-local MDC/Security propagates automatically | Callbacks can run on different threads. | Pass context explicitly or use propagation mechanisms. |
| Ignoring versioning in concurrent updates | Async does not guarantee business concurrency safety. | Use LWT/optimistic protocols when needed. |

## 18. Exercises and Scenarios

**Exercise 1 — Real or Fake Async?** A service calls `asyncTemplate.selectOneById(...)` but immediately calls `join()` and returns the entity. Why does this request still hold a waiting thread? Refactor the service interface to return `CompletionStage<T>`.

**Exercise 2 — Two Dependent Steps.** After inserting an entity, the application wants to select the newly saved entity by primary key. Should it use `thenApply` or `thenCompose`? Explain the resulting return type.

**Exercise 3 — CQL vs. Mapping.** When should you choose `AsyncCassandraTemplate` over `AsyncCqlTemplate` for a single read by ID, and when do you need `AsyncCqlTemplate` to update a column with an `IF` condition?

**Exercise 4 — Fan-out.** An endpoint receives 30,000 IDs and fires 30,000 `selectOneById` futures simultaneously. Which resources are impacted? Design limits for outstanding requests and response size.

**Exercise 5 — Timeout.** An async UPDATE `status=PAID` completes exceptionally due to a driver timeout. Can you be sure the status did not change? If the payment service already charged funds, what protocol is needed to avoid charging twice?

**Exercise 6 — Paging.** `AsyncResultSet.currentPage()` returns 12 rows even though page size is set to 20. Has the data ended? How do you fetch the next page without blocking threads?

**Exercise 7 — Consistency.** A write at `LOCAL_QUORUM` with RF=3 is followed by a read at `LOCAL_ONE` returning stale data. Could the async template have caused a mapping bug? What should you check?

**Exercise 8 — Completion Thread.** Inside a `thenApply` callback, code calls a synchronous REST API taking 2 seconds. Why can this hurt throughput? Move the blocking/CPU-heavy work to an appropriate execution context.

**Exercise 9 — WebFlux.** When does `Mono.fromCompletionStage(reader.load(id))` start the query, and when is `Mono.defer(() -> Mono.fromCompletionStage(reader.load(id)))` preferable?

**Exercise 10 — LWT.** `AsyncCqlTemplate.execute("UPDATE ... IF status=?", ...)` returns `false`. Is this an exception? Should you return HTTP 409 or retry blindly?

**Exercise 11 — Testing.** Why does mocking a successful future not prove a CQL query actually works? What integration test is needed and why shouldn't `Thread.sleep` be used for synchronization?

**Exercise 12 — Session Lifecycle.** If two templates create two new CqlSessions per request and close them in callbacks, what happens as concurrent requests scale up?

### Suggested Answers

1. `join()` blocks the thread; keep interactions asynchronous by returning the stage and letting the caller/controller handle completion.
2. Use `thenCompose` because the select step also returns a future; `thenApply` creates nested stages.
3. Routine entity CRUD uses the async mapping template; custom CQL/partial updates/LWT can use the async CQL template or the driver when deeper options are needed.
4. Outstanding requests, queues, memory, coordinators, and replicas all take load. Bound concurrency, split into pages/groups, enforce result budgets, and apply backoff.
5. No. The server may have applied the mutation; use an operationId/idempotency key, reconciliation, and a workflow that prevents duplicate external side effects.
6. Not necessarily. Check `hasMorePages()` and call `fetchNextPage()` if more exist, rather than relying solely on row count.
7. It can be due to replicas not yet converged, a lower read CL, write timestamps, and concurrent writes; inspect RF/CL/topology and logs before concluding.
8. Callbacks may run on driver completion threads; blocking slows processing of other requests. Use a bounded executor or non-blocking APIs.
9. The future in the first expression can be created immediately; `Mono.defer` postpones future creation until subscription.
10. `false` means the condition was not satisfied when a response arrived; handle it via conflict/state machine rather than treating it as a network error.
11. Mocks do not test the driver, schema, partition key, or mapping. Use Cassandra integration tests with explicit future deadlines; do not rely on sleep.
12. Repeated session creation/closing causes overhead, connection churn, and can break in-flight requests. Scope `CqlSession` to the Spring context lifecycle.

**Key Takeaway:** `AsyncCassandraTemplate` is convenient when you want **entity mapping** access through an async API; `AsyncCqlTemplate` fits when you need **explicit CQL and parameter binding**. Both rely on the async driver and complete via futures/stages; they **do not automatically fix** queries missing a partition key, increase consistency, or create multi-partition transactions. Compose tasks with `thenCompose`, avoid blocking callbacks, bound concurrent requests, page with `AsyncResultSet` when needed, classify timeouts vs. conflicts, and ensure the session is managed by Spring.

### Version-Specific References

- [Spring Data Cassandra — Reference Documentation](https://docs.spring.io/spring-data/cassandra/reference/)
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
- [Spring Data Cassandra — Cassandra Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — AsyncCassandraTemplate API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/AsyncCassandraTemplate.html)
- [Spring Data Cassandra — AsyncCqlTemplate API](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/cql/AsyncCqlTemplate.html)
- [Java Driver 4.x — Asynchronous execution and paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
