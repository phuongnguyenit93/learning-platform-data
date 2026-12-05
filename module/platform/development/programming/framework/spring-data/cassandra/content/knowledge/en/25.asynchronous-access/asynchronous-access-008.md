# Errors, Timeouts, and Task Cancellation

When using **Spring Data Cassandra** or the **Cassandra Java Driver** asynchronously, an HTTP request can finish before a CQL request is fully applied across the cluster. A call to `executeAsync(...)` can return a `CompletionStage` immediately, yet that **does not mean** the query succeeded, the write is durable, or it will automatically cancel if the client disconnects.

This lesson belongs to the **Asynchronous Access** chapter of the **SPRING_DATA_CASSANDRA** module: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL; building tables by read pattern, partition keys, consistency levels, and paging to control performance in a distributed data system.

We focus on three commonly confused behaviors:

1. **Errors:** Queries can fail due to schema issues, insufficient replicas, timeouts, connection drops, or data-conversion logic. You must separate errors **guaranteed not to be accepted** from **unknown** outcomes.
2. **Timeouts:** Timeouts can arise at the HTTP gateway, service, Java Driver, or Cassandra coordinator. Expiring a deadline at one layer **does not prove** the mutation rolled back at another layer.
3. **Cancellation:** Cancelling a `CompletableFuture`, disposing a Reactor subscription, or closing an HTTP client connection can stop **waiting for or consuming results**; it is not a promise that Cassandra stopped executing CQL or rolled back a dispatched write.

> **Core Message:** In asynchronous Cassandra applications, separate **the Java task outcome**, **the CQL request outcome**, and **the true business state**. Especially for writes, a timeout or cancellation must usually be treated as a **potentially unknown outcome**, never casually assumed to mean “not written”.

## 1. What Does Asynchronous Actually Change?

A synchronous API like:

```java
OrderById order = repository.findById(key).orElseThrow();
```

may hold the calling thread while waiting for Cassandra. An async driver API:

```java
CompletionStage<AsyncResultSet> future =
    session.executeAsync(statement);
```

returns a **representation of an eventual result**, letting the application compose callbacks without blocking the request thread for the entire wait.

**Yet it does not mean:**

- Queries execute inside an auto-rolling-back transaction.
- Cassandra supports unlimited parallel queries.
- Calling `future.cancel(...)` rolls back mutations already applied on replicas.
- The Java Driver retries every operation without risk.
- `CompletionStage` provides backpressure like a reactive stream.
- All errors turn into `Optional.empty()` or `Mono.empty()`.
- Paging automatically loads all data when the first stage finishes.

### An Asynchronous Access Path

```mermaid
flowchart LR
    A["HTTP request / background job"]
    B["Spring service"]
    C["CompletionStage or Mono/Flux"]
    D["Java Driver"]
    E["Cassandra Coordinator"]
    F["Replica"]
    A --> B --> C --> D --> E --> F
    F -.-> E
    E -.-> D
    D -.-> C
    C -.-> B
```

Each link in this chain can disconnect, time out, or cancel. Therefore “the task finished in the service” **is not always equivalent to** “the cluster is doing nothing further”.

## 2. Four Boundaries to Distinguish

| Boundary | What It Controls | Example |
| --- | --- | --- |
| **HTTP / caller deadline** | How long the client or gateway waits for a response | Browser closes tab; gateway returns 504 |
| **Application future/subscription** | Whether code still cares about results or retains an observer | `CompletableFuture.cancel`, `Disposable.dispose` |
| **Driver request** | Whether CQL was sent and which timeout/retry/routing applies | `CqlSession.executeAsync` |
| **Replica & storage** | Whether replicas applied/acknowledged the mutation per CL | `UPDATE` may have persisted even though the client timed out |

If cancellation happens at layer two, it **does not travel back in time** to erase a mutation that already reached layer four.

### Lifecycle Model

```mermaid
flowchart TD
    A["Build key-bound statement"]
    B["Send executeAsync"]
    C{"Client-side outcome"}
    D["SUCCESS: sufficient acks / read result"]
    E["FAILURE: exception"]
    F["CANCELLED: no longer awaiting result"]
    G["Inspect real business state if outcome is unknown"]
    A --> B --> C
    C --> D
    C --> E
    C --> F
    E -.-> G
    F -.-> G
```

Not every `FAILURE` requires reconciliation. For example, invalid CQL syntax or explicit permission denial is handled differently from a write timeout. Error classification is the service layer's responsibility.

## 3. Query-First Design Remains a Prerequisite

Asynchrony only changes **how results are awaited**; it does not turn a query with a wrong partition key into an efficient one.

Consider this table:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    updated_at timestamp,
    total_amount decimal,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Both `tenant_id` and `order_id` form a **composite partition key**; point lookups require both:

```sql
SELECT status, updated_at, total_amount
FROM commerce_ks.orders_by_id
WHERE tenant_id = ?
  AND order_id = ?;
```

This `SELECT` has a keyed access path. Replacing it with `WHERE status = 'PAID'` when `status` is merely a regular column means calling `executeAsync` or `Flux` **neither fixes** CQL limits nor removes cluster-wide filtering cost. You still need a matching index or query-specific read model.

### Write Table Example

```sql
UPDATE commerce_ks.orders_by_id
SET status = ?,
    updated_at = ?
WHERE tenant_id = ? AND order_id = ?;
```

This is an ordinary keyed update/upsert, **not** a conditional transaction. If a business state transition must check the prior status, use a mutation with `IF`/LWT or another workflow.

## 4. Java Driver 4: An Asynchronous Point Read

Example using Java 17+, Java Driver 4, and `CompletionStage`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class AsyncOrderReader {

    private final CqlSession session;
    private final PreparedStatement findById;

    public AsyncOrderReader(CqlSession session) {
        this.session = session;
        this.findById = session.prepare("""
            SELECT status, updated_at, total_amount
            FROM commerce_ks.orders_by_id
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    public CompletionStage<Optional<OrderSummary>> find(
            UUID tenantId, UUID orderId) {

        BoundStatement statement = findById
            .bind(tenantId, orderId)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM
            )
            .setIdempotent(true);

        return session.executeAsync(statement)
            .thenApply(result -> {
                Row row = result.one();
                if (row == null) {
                    return Optional.empty();
                }
                return Optional.of(new OrderSummary(
                    row.getString("status"),
                    row.getInstant("updated_at"),
                    row.getBigDecimal("total_amount")
                ));
            });
    }

    public record OrderSummary(
        String status,
        Instant updatedAt,
        BigDecimal totalAmount
    ) {}
}
```

In this code:

- `PreparedStatement` is prepared once when initializing the component, never re-prepared per HTTP request.
- `BoundStatement` carries the **full partition key** and consistency policy for the request.
- `setIdempotent(true)` fits a **side-effect-free point SELECT**; re-evaluate if the query changes.
- `executeAsync` returns a stage, and `thenApply` processes results **after the stage completes**.
- For this point lookup, one row from the first page suffices. For multi-row queries, `AsyncResultSet` is a **paging** interface, not a list of all rows.
- If Cassandra returns an error, the stage completes **exceptionally**; `thenApply` does not run normally and the error propagates.

### Never Block Immediately After executeAsync

```java
// Avoid on request paths designed to be non-blocking:
AsyncResultSet result = session.executeAsync(statement)
    .toCompletableFuture()
    .join();
```

`join()` blocks the calling thread waiting for the result; if invoked on a web/reactive stack event loop, it stalls handling of other requests. Block only at intentionally designed synchronous boundaries, such as sync admin tools or tests, with explicit timeouts and policies.

**Async only pays off when the full pipeline avoids accidentally reverting to blocking.**

## 5. CompletionStage Completing Normally, Exceptionally, or Cancelled

From Java's perspective:

- **Success:** Stage holds an `AsyncResultSet` or mapped value.
- **Exceptional completion:** Stage holds an exception from the driver or callback.
- **Cancellation:** A `CompletableFuture`/view can transition to cancelled state; this governs **client-side future lifecycle**, not server-side request abortion.

`CompletionStage` is a composition interface; not every implementation exposes `cancel` directly. Only `CompletableFuture` has `cancel(...)`.

### Callbacks and Exception Propagation

```java
CompletionStage<Optional<AsyncOrderReader.OrderSummary>> stage =
    reader.find(tenantId, orderId);

stage.whenComplete((value, error) -> {
    if (error != null) {
        // Record metrics/classify error; avoid logging sensitive data.
        return;
    }
    // value may be Optional.empty(): no row found.
});
```

**`Optional.empty()` is solely for “query succeeded with no row”** in this example. If the stage fails, never catch-all and return empty, as that turns a Cassandra outage into HTTP 404.

### CompletionException Is a Wrapper

When composing stages, callbacks may observe `CompletionException`; when using certain blocking APIs, code may observe `ExecutionException`. Extract the root cause before classifying:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

public static Throwable unwrapCompletion(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

This is a **helper for root-cause classification**; preserve stack traces and context. Do not unwrap arbitrary exceptions indefinitely; the code unwraps only the two standard wrappers.

### Never Use exceptionally to Mask Critical Failures

```java
// Invites business bugs by treating infrastructure errors as "order not found":
return session.executeAsync(statement)
    .thenApply(this::mapRow)
    .exceptionally(error -> Optional.empty());
```

In an order system, returning “order not found” for `WriteTimeout`, `Unavailable`, or network failures is **semantically wrong**. Map errors into controlled responses, reporting pending or 5xx per contract.

## 6. Classifying Errors: Not All Exceptions Mean the Same Thing

| Error Group | Typical Examples | Valid Inference |
| --- | --- | --- |
| **Input/schema** | Invalid query, bad column/table, invalid bind type | Fix code/schema; identical retries rarely help |
| **Authorization** | Missing keyspace/table permission, bad credentials | Never lower CL or retry infinitely |
| **Unavailable** | Coordinator lacks enough suitable replicas for CL | Confirmation requirements unmet at evaluation time |
| **Read timeout** | Insufficient read responses before timeout | Read failed; never conclude “row does not exist” |
| **Write timeout** | Insufficient write acks/conditions before timeout | **Mutation outcome may be unknown** |
| **Driver/client timeout** | Request exceeded driver deadline | Unsure what the server is still doing |
| **Connection/transport** | Closed connection, network partition, dropped node | Depends on how far the request traveled/was accepted |
| **Overload** | Coordinator/replica overloaded, too many requests | Apply backpressure, capacity limits, bounded retries |
| **Mapping/codec** | Java type mismatch with CQL column | Fix codec/mapping; not a replica failure |
| **Cancellation** | Subscription disposed or future cancelled | Observer stopped waiting; **does not prove rollback** |

The Java Driver provides exception families like `UnavailableException`, `ReadTimeoutException`, `WriteTimeoutException`, `DriverTimeoutException`, and `AllNodesFailedException` in corresponding releases. **Exact class names, wrappers, and execution info vary across driver releases**. Spring Data may also translate exceptions into `DataAccessException` hierarchies, so services must verify real exceptions on their target version.

### A Useful Set of Business States

```text
CONFIRMED
  Client received success per CL; mutation/query satisfied its conditions.

REJECTED
  Request explicitly rejected due to invalid input/CQL/permission/condition.

UNKNOWN
  Timeout, transport loss, or cancellation after request may have been sent;
  insufficient evidence to conclude the mutation was not applied.
```

For reads, an unknown outcome means “no trustworthy result to return”; for writes, there is the added question of **whether the mutation already applied**. Both cases require different handling.

## 7. Read Timeouts and Write Timeouts Have Different Boundaries

### Read Timeout

If a point read times out:

```text
Client sends keyed SELECT
  -> coordinator queries replicas
  -> insufficient results before deadline
  -> read future fails
```

No row returns to the client. Yet that **does not prove the row does not exist**. Never convert timeouts into null/empty results when handling orders, payments, or authorization.

A **conditional** retry can suit pure `SELECT`s with idempotence and remaining deadline budget; avoid triggering retry storms when the cluster is overloaded.

### Write Timeout

If a mutation times out:

```text
Client sends UPDATE status=PAID
  -> one or more replicas may have applied it
  -> ack arrives late or response path breaks
  -> write future fails
```

From the client side, **you cannot conclude “the write definitely failed, so retry the entire business flow”**. Especially if a workflow charged a payment gateway before saving to Cassandra, retrying the whole workflow can charge twice.

### An Illustrative Timeline

```mermaid
sequenceDiagram
    participant H as HTTP Client
    participant S as Spring Service
    participant D as Java Driver
    participant C as Coordinator
    participant R as Replica
    H->>S: Confirm order
    S->>D: executeAsync UPDATE
    D->>C: CQL request
    C->>R: Mutation
    R-->>C: May have persisted mutation
    Note over D,S: Driver deadline expires
    D-->>S: Timeout exception
    S-->>H: 503/PENDING per policy
    Note over H,R: Actual write state requires reconciliation
```

Never equate `503` with “rollback”, and never promise a request was confirmed simply because one replica holds the mutation. Distinguish **met CL** from **partial effect**.

## 8. Three Timeouts Not to Conflate

| Timeout | Who Defines It? | What Happens on Expiry? |
| --- | --- | --- |
| **HTTP/gateway deadline** | Client, load balancer, API gateway | Caller may receive 504 or drop connection while service/driver keep running |
| **Application deadline** | Service, Reactor `timeout`, or job logic | Service stops waiting/marks error; dispatched mutations may continue |
| **Driver request timeout** | Java Driver config/statement | Stage fails or driver stops waiting per mechanism; no server rollback guaranteed |

Cassandra also has **server-side timeouts** and separate timeouts for read/write/batch/conditional operations depending on configuration/version. Each layer can hold a different deadline.

### “2-Second Timeout” Is Not the End-to-End Request SLA

Example:

```text
Gateway timeout:           3 seconds
Application timeout:       2.5 seconds
Driver request timeout:    2 seconds
Retries/backoff:           can add extra time
Mapping/business logic:    still consumes time
```

If a service also calls a payment system, the total deadline must accommodate that too. Never give every dependency a 5-second timeout and expect a 3-second end-to-end API SLO to hold.

### Deadline Budgets

Rather than resetting a fresh timeout on every retry, the service should track **how much time remains in the overall budget**. With only 20 ms left, dispatching another non-idempotent write risks unwanted side effects with no time left for the caller to receive the outcome.

```mermaid
flowchart TD
    A["Receive request and overall deadline"]
    B["Subtract validation/auth time"]
    C["Subtract initial DB call budget"]
    D{"Budget remains for safe retry?"}
    E["Bounded/backoff retry if permitted"]
    F["Stop; return error or PENDING/UNKNOWN"]
    A --> B --> C --> D
    D -->|Yes| E
    D -->|No| F
```

## 9. Configuring Request Timeouts in Spring Boot / Java Driver

Spring Boot example using `spring.cassandra` properties on supported versions:

```yaml
spring:
  cassandra:
    contact-points:
      - 127.0.0.1:9042
    local-datacenter: dc_hcm
    keyspace-name: commerce_ks
    request:
      consistency: LOCAL_QUORUM
      timeout: 2s
```

This is an **illustrative configuration**, not a default production setting. Check property names and precedence for your exact **Spring Boot, Spring Data Cassandra, and Java Driver** versions, and configure real auth, TLS, and contact points.

When configuring DataStax Java Driver 4 directly, the corresponding HOCON format is:

```hocon
datastax-java-driver {
  basic.request {
    timeout = 2 seconds
    consistency = LOCAL_QUORUM
  }
}
```

**Do not set both configuration styles and guess which wins.** Inspect the effective driver configuration and statement options, as sources have specific precedence rules.

### Per-Statement Timeouts

Some Java Driver 4 versions support setting request timeouts per statement/options:

```java
BoundStatement statement = findById.bind(tenantId, orderId)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    );
```

Per-statement timeouts must use the **API matching your driver release** and be verified with real timeout tests rather than assuming every setter exists in every version. In this lesson, default request timeout is a straightforward starting point.

### Timeout Duration Is Not Consistency Availability

If an RF3 local DC has only one responsive replica, `LOCAL_QUORUM` needs two. Raising driver timeout from 2 seconds to 20 seconds **does not create an extra replica**. Restore nodes, adjust topology, or apply an intentional degraded mode per business policy—never try to fix `Unavailable` by waiting longer.

## 10. Does Cancelling CompletableFuture Actually Cancel CQL?

`CompletionStage` provides no mandatory cancellation API. Converting to `CompletableFuture` exposes `cancel(...)`:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<AsyncResultSet> future =
    session.executeAsync(statement).toCompletableFuture();

boolean cancelled = future.cancel(true);
```

**What is certain:** `cancel(...)` can transition the `CompletableFuture` into cancelled state if not yet complete; dependent code may observe `CancellationException`. `mayInterruptIfRunning=true` **is neither a CQL `CANCEL` command** nor an order forcing replicas to undo a mutation.

**What must never be promised:** Cassandra stops the query immediately, the request stops consuming resources, a batch fails to finish, or a write was not applied.

Depending on implementation, cancellation affects driver tasks or client resources differently—check your Java Driver version. For business logic, the rule always holds: **cancellation must never serve as proof of commit/rollback**.

### Cancelling a Dependent Future Differs from Cancelling the Source

```java
CompletionStage<AsyncResultSet> source =
    session.executeAsync(statement);

CompletableFuture<Boolean> mapped = source
    .thenApply(rs -> rs.one() != null)
    .toCompletableFuture();

mapped.cancel(true);
```

This snippet demonstrates a **dependent future**: `mapped` merely turns the current page into a signal of whether a first row exists. Cancelling `mapped` does not establish a contract that `source` or the Cassandra request was cancelled. For multi-row queries, handle `AsyncResultSet` with proper paging semantics rather than concluding all results were scanned.

### Cancelling Before Sending Differs from Cancelling After Sending

- **Before creating/sending the request:** The application can skip calling `executeAsync` altogether, sending no CQL.
- **After calling `executeAsync`:** The driver may already have put the request on the wire. Cancelling the observer cannot prove the request never reached the coordinator.
- **After a success response:** Cancelling an already-completed future performs no undo.
- **After a timeout:** Even though the client stopped waiting, the mutation may still apply or require reconciliation.

## 11. Cancellation of a Read vs. a Write Are Not the Same

### For SELECT

If a user scrolls a page and navigates away, the service no longer needs subsequent read results. It can stop **consuming rows / fetching further pages** to avoid wasted work.

Still, CQL pages already dispatched may continue processing briefly on the server. Size pages, deadlines, and backpressure so the cost of stray requests stays tolerable.

### For UPDATE

If a user closes the tab right after clicking “Confirm payment”, cancelling the response future **must not be treated as cancelling an already-accepted payment intent**. The transaction may already have reached the payment gateway, CQL write, or downstream steps.

A solid design can:
1. Accept a stable **operation ID**.
2. Validate/persist the request per contract.
3. Process the business operation with its own state.
4. Let clients poll results by ID, even after HTTP disconnects.
5. Use idempotency/reconciliation for side effects.

### Cancellation Does Not Equal Rollback

```text
User closes screen     ->  HTTP request cancelled
Service stops waiting  ->  future/subscription cancelled
Cassandra              ->  dispatched mutation may have applied or still be running
```

Do not name a method `cancelOrderWrite()` if it merely calls `future.cancel(true)`. A more accurate name is `stopWaitingForResult()`, while truly cancelling an order must be a **separate business mutation**.

## 12. Spring Data Reactive: What Do Mono and Flux Represent?

Spring Data Cassandra provides **reactive** access paths via abstractions like `ReactiveCassandraRepository` and `ReactiveCassandraTemplate` on supported versions. Reactor represents:

- `Mono<T>`: 0 or 1 successful element, or an error.
- `Flux<T>`: 0 to many elements, or an error.
- `subscribe()` initiates or connects consumption depending on publisher type.
- `cancel/dispose`: subscriber no longer wants signals.
- `onError`: terminal signal, not a `null` value.

Distinguish **Reactive Streams demand/cancellation** from **Cassandra driver requests**. A reactive publisher can stop emitting items and stop fetching subsequent pages, yet cannot promise previously dispatched CQL rolls back.

### Reactive Repository

Example entity `OrderById` with composite key `OrderKey` properly mapped to schema:

```java
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ReactiveOrderRepository
        extends ReactiveCassandraRepository<OrderById, OrderKey> {
}
```

A read service:

```java
import reactor.core.publisher.Mono;

public final class ReactiveOrderService {

    private final ReactiveOrderRepository repository;

    public ReactiveOrderService(ReactiveOrderRepository repository) {
        this.repository = repository;
    }

    public Mono<OrderById> findOrder(OrderKey key) {
        return repository.findById(key);
    }
}
```

`findById` may complete with:

- `onNext(order)` then `onComplete` when found.
- `onComplete` with no item when not found.
- `onError(exception)` when query/driver/mapping fails.

**Never turn `onError` into `Mono.empty()`** on critical read paths, as that equates outages with “does not exist”.

### ReactiveCassandraTemplate

A corresponding call, depending on Spring Data Cassandra version:

```java
Mono<OrderById> result =
    reactiveCassandraTemplate.selectOneById(key, OrderById.class);
```

This is an **in-service call snippet** assuming an injected template, not a standalone program. To ensure timeout/CL overrides apply, verify APIs and driver configuration on your exact release.

### When to Use Templates, Repositories, or the Raw Driver?

| Tool | Best Suited When | Caveats |
| --- | --- | --- |
| `ReactiveCassandraRepository` | Entity-mapped CRUD/derived queries in a Reactor service | Method names do not fix missing partition keys; CL/timeouts remain on request/driver |
| `ReactiveCassandraTemplate` | Flexible queries needing Spring mapping | Query options and APIs vary by version |
| `CqlSession.executeAsync` | Fine control over CQL, prepared statements, CL, idempotence, paging | Manual Row/cell mapping, error classification, deadline handling |
| Synchronous `CassandraTemplate` | Truly synchronous layers needing simple mapping | Never call on event loops if blocking threads |

**Spring Data reactive does not give Cassandra cross-partition reactive transactions.** CQL semantics still govern.

## 13. Bridging CompletionStage to Reactor

Suppose you want to use the Java Driver directly while returning `Mono` to WebFlux.

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import reactor.core.publisher.Mono;

public final class DriverToReactorReader {

    private final CqlSession session;
    private final PreparedStatement findStatus;

    public DriverToReactorReader(CqlSession session) {
        this.session = session;
        this.findStatus = session.prepare("""
            SELECT status
            FROM commerce_ks.orders_by_id
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    public Mono<String> findStatus(UUID tenantId, UUID orderId) {
        return Mono.defer(() -> {
            BoundStatement bound = findStatus.bind(
                tenantId, orderId
            );

            return Mono.fromCompletionStage(
                session.executeAsync(bound)
            );
        }).flatMap(result -> {
            var row = result.one();
            return row == null
                ? Mono.empty()
                : Mono.justOrEmpty(row.getString("status"));
        });
    }
}
```

Here:

- `Mono.defer` creates/dispatches the request **at subscription time**, rather than when the service constructs the Mono.
- `Mono.fromCompletionStage` bridges the future/stage to Reactor per your Reactor version's API.
- If the subscriber cancels, Reactor may stop waiting or cancel the future depending on adapter/implementation; **it does not guarantee dispatched CQL stops on the server**.
- `Mono.empty` strictly corresponds to success with no row/status in this example.
- CQL is prepared once, with keys bound per subscription.
- If the Mono is subscribed multiple times, **each subscription can fire a new request**. This is especially dangerous when switching from `SELECT` to `UPDATE` or counter increments.

### Cold Publishers and Double-Write Risk

```java
Mono<?> write = Mono.defer(() ->
    Mono.fromCompletionStage(session.executeAsync(updateStatement))
);

write.subscribe();
write.subscribe();
```

This creates **two subscriptions** and can execute **two CQL writes**. For an ordinary `SET status = 'PAID'`, retries must account for timestamps/TTL/races. For `counter = counter + 1`, two subscriptions can directly increment twice.

When sharing one result across multiple consumers, understand `cache()`/`share()`/multicasting semantics, publisher lifecycle, and durability. Never treat `cache()` as durable exactly-once execution: in-memory caches vanish on process restart.

## 14. Reactor Timeouts and Subscription Cancellation

A WebFlux service snippet:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Mono;

Mono<String> response = reader.findStatus(tenantId, orderId)
    .timeout(Duration.ofSeconds(2))
    .onErrorMap(
        TimeoutException.class,
        error -> new IllegalStateException(
            "Cassandra read did not meet service deadline", error
        )
    );
```

`timeout(Duration.ofSeconds(2))` is an **application-layer reactive chain** deadline. Upon expiry, Reactor emits a timeout error and cancels the upstream subscription per operator semantics. It **never** sends a “delete applied mutation” command to Cassandra.

**Note:** This example throws `IllegalStateException` for illustration. In real web APIs, use appropriate exception types and handlers (e.g., 503/504), record correlation IDs, and avoid leaking internal details to clients.

### Mono Timeout Differs from Driver Timeout

The same `Mono` can surface two different timeout failures:

1. Reactor `TimeoutException` because the `timeout` operator fired first.
2. A Java Driver exception because the Cassandra request exceeded its timeout or lacked replicas.

Looking only at a generic “timeout” message easily leads to misdiagnosis and wrong retry behavior. Record the **source/stage** of timeouts in metrics and logs.

### Cancellation When HTTP Clients Disconnect

In WebFlux, when a client disconnects, downstream can cancel the subscription. If upstream is a streaming read, early cancellation stops further page fetches; if upstream already sent a write, cancellation never proves the write did not apply.

**Never assume** a gateway's HTTP 499/closed connection represents a rollback. For critical mutations, operations need independent lifecycles and status-lookup APIs.

## 15. Error Mapping: onErrorResume Must Have a Clear Purpose

Two very different behaviors:

```java
// WRONG for critical APIs: masks every Cassandra error as order-not-found.
Mono<OrderById> order = repository.findById(key)
    .onErrorResume(error -> Mono.empty());
```

versus:

```java
// Provide fallback only when business policy permits stale cache reads.
Mono<OrderById> order = repository.findById(key)
    .onErrorResume(error -> {
        if (isTransientInfrastructureError(error)) {
            return cache.findLastKnownOrder(key);
        }
        return Mono.error(error);
    });
```

`isTransientInfrastructureError` and `cache.findLastKnownOrder` are **project-defined illustrative APIs**, not built-in Spring Data methods. Scope fallbacks strictly to appropriate use cases; never serve stale data for authorization, inventory, or payment decisions unless policy explicitly allows it.

### A Clear Response Strategy

| Operation | Row Missing | Timeout / Infrastructure Error | Cancellation |
| --- | --- | --- | --- |
| Read order by ID | 404 or empty per contract | 503/504; never turn into 404 | Caller stopped waiting; stop unneeded fetches |
| Fetch recommendations | Empty list acceptable | Stale cache allowed if policy permits | Stop emitting items |
| Persist payment status | Not “not found” if update was sent | PENDING/UNKNOWN + reconciliation | Never auto-rollback; query by operation ID |
| Increment counter | N/A | UNKNOWN; no blind retries | May have incremented; measure/tolerate drift |
| LWT state transition | `[applied] = false` is conflict | Timeout may require query/reconcile | Never infer “not applied” from cancel |

Never reuse the same catch-all `onErrorResume` across every repository. Error contracts must be tailored by **read, write, LWT, counter**, and criticality.

## 16. Retries: Only After Understanding Idempotency

A retry can launch **a brand-new CQL request**, not merely “re-request the old response”. Determine whether a query is safe to repeat.

### Operation Classification

| Operation | Retryable? | Conditions |
| --- | --- | --- |
| Keyed point `SELECT` | Usually yes | Bounded attempts, deadline, avoid overload |
| `INSERT` same values, stable key | Worth evaluating | Timestamps/TTL, concurrent writers, side effects |
| `UPDATE status = 'PAID'` | Depends on contract | Must not clobber newer states, TTL/timestamps |
| `UPDATE counter = counter + 1` | **Never auto-retry** | Non-idempotent |
| LWT `IF status = 'PENDING'` | Needs custom interpretation | Unknown outcome, applied/not-applied, Paxos |
| Logged multi-partition batch | Handle with care | Timeout may mean batchlog accepted; retry is not rollback |
| External payment-triggering request | Never retry blindly | Payment operation ID and cross-system idempotency |

### Reactor retryWhen for Pure Reads

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> read = reader.findStatus(tenantId, orderId)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isRetryableReadFailure)
    );
```

`isRetryableReadFailure(Throwable)` is a **service-defined predicate** filtering transient errors while excluding input/schema/permission/cancellation errors. This is a **structural example**, not a complete production retry policy: add an overall operation deadline, jitter, request concurrency limits, and metrics.

**Never copy this `retryWhen` onto counter increments, payment workflows, or LWTs** without idempotency controls.

### Multi-Layer Retries Multiply Attempts

A single request might be retried by:

1. Java Driver retry policy.
2. Reactor `retryWhen`.
3. HTTP client/API gateway.
4. Job queue or message consumer.

If each layer retries three times, actual attempts explode beyond expectations. Establish **one unified policy** and track attempt counts to prevent retry storms under load.

## 17. Idempotency Keys and Unknown Write Outcomes

Critical business operations need a **stable operation ID** reused across retries of the same request.

Example:

```text
operation_id = "confirm-order-2222-v3"
tenant_id    = ...
order_id     = ...
action       = "CONFIRM_PAID"
request_hash = ...
```

An operation-state table might look like:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.order_operations_by_id (
    tenant_id uuid,
    operation_id text,
    order_id uuid,
    state text,
    requested_at timestamp,
    PRIMARY KEY ((tenant_id, operation_id))
);
```

A conditional claim might be:

```sql
INSERT INTO commerce_ks.order_operations_by_id (
    tenant_id, operation_id, order_id, state, requested_at
)
VALUES (?, ?, ?, 'PENDING', ?)
IF NOT EXISTS;
```

**Important:** This is only the **operation-identity claim step**; it does not automatically make an entire payment workflow execute exactly-once. If the claim succeeds and the service crashes before updating the order, a worker/reconciler must recover; if payment charged while the DB write timed out, reconcile with the payment system using that same ID.

### Simplified Recovery Flow

```mermaid
flowchart TD
    A["Request with stable operation ID"]
    B["Lookup or claim operation state"]
    C{"Already completed?"}
    D["Return recorded outcome"]
    E["Execute controlled mutation/workflow"]
    F{"Outcome"}
    G["CONFIRMED"]
    H["Explicitly REJECTED"]
    I["UNKNOWN"]
    J["Reconciler reads authoritative state"]
    K["Complete / safe retry / report PENDING"]
    A --> B --> C
    C -->|Yes| D
    C -->|No| E --> F
    F --> G
    F --> H
    F --> I --> J --> K
```

Never store a local Java `boolean success` and treat it as distributed truth after a timeout. **Operation lifecycle** must persist beyond the lifetime of an HTTP request.

## 18. LWT and Conditional Application

When conditional state transitions are required:

```sql
UPDATE commerce_ks.orders_by_id
SET status = 'PAID'
WHERE tenant_id = ?
  AND order_id = ?
IF status = 'PENDING';
```

The Java Driver returns `[applied]` status. With conditional queries, a successful request returning `[applied] = false` is a **business outcome**, not a network failure.

```java
CompletionStage<Boolean> applied = session.executeAsync(casStatement)
    .thenApply(AsyncResultSet::wasApplied);
```

This assumes `casStatement` is an `UPDATE ... IF` statement bound with proper keys and regular/serial CL suited to your Cassandra version.

### What If an LWT Times Out?

On a client timeout, you cannot tell whether the condition applied or not. Immediate retries may observe `[applied] = false` either because the first attempt already succeeded or because another writer changed status.

Never treat “not applied” on a retry as proof that the original operation failed. Reconcile **state/operation ID/version**, especially for payments or one-shot transitions.

### Serial Consistency Is Not a Timeout

`SERIAL` and `LOCAL_SERIAL` govern the scope/semantics of the serial/Paxos phase; **regular CL** like `LOCAL_QUORUM` governs ordinary ack phases. They are not timeout settings. Never switch from `SERIAL` to `LOCAL_SERIAL` merely to speed up slow queries without understanding multi-datacenter writes.

## 19. AsyncResultSet: First-Page Completion Is Not All Data

`AsyncResultSet` represents a paginated asynchronous result:

- `currentPage()`: rows in the current page.
- `hasMorePages()`: whether another page can be fetched.
- `fetchNextPage()`: returns a stage for the next page.
- `one()`: convenient when reading a single row from the current page.

A timeline query:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.order_events_by_customer_day (
    tenant_id uuid,
    customer_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
```

```sql
SELECT event_time, event_id, event_type
FROM commerce_ks.order_events_by_customer_day
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_day = ?;
```

A stage completing with **the first page** does not mean the driver read every event in the partition.

### Fetch the Next Page Only When Needed

```java
CompletionStage<AsyncResultSet> first =
    session.executeAsync(boundTimelineStatement);

CompletionStage<AsyncResultSet> second = first.thenCompose(page -> {
    if (!page.hasMorePages()) {
        return java.util.concurrent.CompletableFuture
            .completedFuture(page);
    }
    return page.fetchNextPage();
});
```

This example **fetches at most one additional page**; it does not collect all data. Real paths should bound page size, page processing, backpressure, and max pages/work.

### What If the Caller Cancels Between Pages?

**Stop issuing new `fetchNextPage()` calls** once no consumer remains. This avoids wasted load. Pages already requested before cancellation **may still be executing**, and page-by-page reads are never an immutable snapshot while underlying data changes.

### Beware Recursive Fetches

Writing recursive `thenCompose` loops that fetch millions of pages and collect everything into a `List` causes:

- Heap/memory pressure.
- Too many in-flight requests if unchecked.
- Long-running timeout chains.
- Missing stop signals on client disconnect.
- Unbounded work per request.
- Instability under concurrent writes/TTLs.

Prefer **consumer-driven demand** and explicit cursors/page states instead of turning async into unbounded bulk scans.

## 20. Backpressure and Bounding Concurrent Requests

One of the biggest operational mistakes is assuming `executeAsync` is cheap and firing tens of thousands of futures at once.

```java
// Avoid: creating unbounded requests upfront.
List<CompletionStage<AsyncResultSet>> stages = keys.stream()
    .map(key -> session.executeAsync(statementFor(key)))
    .toList();
```

This pushes many requests into the driver before the application even begins awaiting results. Cassandra absorbs load across coordinators and replicas, causing queues, timeouts, and elevated retries.

### Bounding Concurrency

With Reactor:

```java
import reactor.core.publisher.Flux;

Flux<OrderById> orders = Flux.fromIterable(keys)
    .flatMap(
        key -> repository.findById(key),
        16
    );
```

Here `16` is an **illustrative concurrency level**, not optimal for every cluster. Tune based on partition distribution, bytes/row, driver connection pools, CPU, GC, P95/P99, and replica count.

If input order matters, `flatMap` can emit results **out of input order**; consider `concatMap`, `flatMapSequential`, or a different contract, accounting for latency trade-offs.

### Backpressure Does Not Fix Hot Partitions

If all 16 requests target the same hot partition, `flatMap(..., 16)` still causes contention. Design schemas/buckets/shards around queries to spread load. **Concurrency limits are defensive guardrails, not a substitute for data modeling.**

## 21. CompletionStage Callbacks Can Block Critical Threads

An asynchronous callback must never run heavy CPU or blocking I/O on a driver callback thread.

```java
session.executeAsync(statement).thenApply(result -> {
    // Light mapping: normally acceptable.
    return result.one();
});
```

Whereas:

```java
session.executeAsync(statement).thenApply(result -> {
    // Wrong here: external calls / file reads / heavy blocking I/O.
    blockingPaymentGatewayCall();
    return result.one();
});
```

can stall the executor or completion thread. Separate work cleanly:

- Keep callbacks short to map rows or record light metrics.
- Run heavy CPU on managed/bounded executors with queue monitoring.
- Offload blocking I/O to proper schedulers, never on event loops.
- Keep external side effects in idempotent workflows rather than hiding them inside unmonitored callbacks.
- `thenApplyAsync` without a custom executor uses the unbounded/shared common pool; pass a configured executor instead.

### Future Completion Does Not Guarantee Exactly-Once Execution Business-Wide

A callback attached to one specific `Future` obeys Java's single-completion rules; however, **business requests** can be submitted multiple times via HTTP retries, re-subscriptions, or job replays. Never rely on one object's callback semantics as an exactly-once guarantee across workflow retries.

## 22. HTTP Disconnects, Background Jobs, and Cancellation Tokens

An API must distinguish **abandonable work** from **committed work the system took responsibility for**.

### Display-Only Queries

Suppose a user scrolls order history and a next-page query is in flight. When the user closes the screen:

- Stop the subscription and **do not fetch additional pages**.
- Discard late results since no consumer remains.
- Avoid saving cursors/state for the stopped session.
- Still track requests sent that went unused.

If a query is actively executing inside Cassandra, client cancellation may not stop the server immediately. Set proper page sizes, query budgets, and keyed access paths upfront.

### State-Mutating Commands

Example `POST /orders/{id}/confirm`:

1. Receive request and authorize tenant/permissions.
2. Generate/accept an **idempotency key**.
3. Persist or claim the operation per workflow.
4. Execute writes/reconciliation steps.
5. Let callers poll status by operation ID.

If the user disconnects during step 4, **do not assume cancellation triggers automatic rollback**. An accepted operation needs a **lifecycle independent of the HTTP observer**, or an explicit business cancellation rule.

### What Should a Cancellation Token Express?

An application token should let code check at safe checkpoints:

```text
if (requestAlreadyCancelled && cqlNotSentYet) {
    skipSending();
}
```

This is **pseudocode**, not a built-in Java API. Once CQL is sent, tokens can skip **unnecessary** read/compute follow-ups, but cannot automatically “undo” mutations.

### Never Close a Shared CqlSession to Cancel One Request

`CqlSession` is normally a shared Spring-managed resource. Closing the session to cancel one query disrupts **every other request** in the service and still does not guarantee dispatched mutations roll back.

To control load, use deadlines, bounded concurrency, driver-supported query cancellation, and ingress rate limits—never destroy the shared session over one disconnected caller.

## 23. Circuit Breakers, Bulkheads, and Degraded Mode

An overloaded Cassandra cluster can pile up pending async futures. If the service keeps sending new work and retrying infinitely, it enters a feedback loop:

```mermaid
flowchart TD
    A["Slow replicas"]
    B["Request latency rises"]
    C["Timeouts"]
    D["Unbounded retries"]
    E["In-flight requests climb"]
    F["Coordinators/replicas overload further"]
    A --> B --> C --> D --> E --> F --> A
```

Three lines of defense:

| Mechanism | Purpose | Limitation |
| --- | --- | --- |
| **Concurrency limit/bulkhead** | Bounds dispatched/waiting requests | If all requests hit one hot partition, contention still occurs |
| **Circuit breaker** | Temporarily rejects requests when dependencies fail repeatedly | Does not fix data corruption or roll back writes |
| **Rate limit/backpressure** | Keeps incoming load within tolerable bounds | Requires tracking queues, dropped events, and SLAs |
| **Deadline budget** | Avoids expired work | Does not auto-cancel writes already at replicas |
| **Conditional fallback** | Serves cached/stale data when business allows | Unsuitable for every use case |

### Never Apply a Single Blanket Fallback

- `GET /recommendations` can return stale cache if product rules allow.
- `GET /orders/{id}` on Cassandra timeout should report an infrastructure error rather than 404.
- `POST /payments/confirm` on unknown outcome can return `PENDING` with an operation ID, never “cancelled”.
- `POST /counters/views` may tolerate slight under-counting per policy, rather than blindly retrying counters.
- Authorization checks must never rely on stale cache if doing so could grant improper access.

**Circuit breakers protect responsiveness; they do not repair data consistency.**

## 24. Observability: Know Which Layer Failed

If every failure logs as `Cassandra timeout`, teams cannot tell apart:
- A slow query caused by a huge partition.
- A `LOCAL_QUORUM` read lacking replicas.
- An HTTP gateway deadline expiring before the driver timeout.
- A future cancelled when a user closed their browser tab.
- A write applied while its response dropped on the network.
- A retry double-incrementing a counter.

### Metrics to Collect

| Metric / Label | What to Observe |
| --- | --- |
| `operation` | `get-order`, `confirm-order`, `read-timeline`, `increment-counter` |
| `outcome` | `confirmed`, `rejected`, `unknown`, `cancelled-observer` |
| `error_category` | invalid, unavailable, read-timeout, write-timeout, driver-timeout, transport, overload, mapping |
| `client_deadline_ms` | Remaining service-side budget |
| `request_latency_ms` | Driver request and app-path duration |
| `consistency_level` | CL used for the request, including overrides |
| `attempt_count` | Total attempts across driver and app retries |
| `active_in_flight` | Incomplete queries currently active |
| `cancelled_subscription_count` | How many consumers stopped early |
| `pages_fetched` | Whether paging is over-fetching |
| `rows_returned / bytes_estimate` | Whether excessive data is returned |
| `operation_unknown_age` | Age of unresolved unknown write outcomes |
| `reconciliation_count` | Writes verified after timeouts |

Metrics must use **low-cardinality labels**. Never put `order_id`, `tenant_id`, emails, or CQL bind values into metric labels, which explodes cardinality and leaks data.

### Useful Logging

```text
event=cassandra_async_failure
operation=confirm-order
attempt=1
cl=LOCAL_QUORUM
stage=driver
category=write_timeout
outcome=unknown
correlation_id=<opaque id>
elapsed_ms=...
```

This is an **illustrative log format**. Never log plaintext payment references, tokens, passwords, PII, or raw CQL with bind values. For drill-downs, use trace/correlation IDs or policy-protected keys.

### Separating App Latency from Cassandra Latency

```text
HTTP elapsed time
  = auth/validation
  + application queue
  + driver queue/network/Cassandra processing
  + mapping/serialization
  + retry/backoff
  + response overhead
```

Never blame Cassandra solely because HTTP P99 is high. Server-side tracing and driver request metrics pinpoint whether bottlenecks sit in replicas, coordinators, or the driver.

## 25. Integration Testing: Real Failure Modes Cannot Be Proven with Mocks

A unit test mocking an exceptionally completed `CompletionStage` verifies error mapping, yet **cannot** prove what write timeout means to Cassandra, how node failures impact CL, or whether cancellation halts server queries.

### Test A — Independent Read Success, Empty, and Failure

1. Create a test keyspace and `orders_by_id` table.
2. Seed one row with a valid composite key.
3. Call `executeAsync` and assert stage success with accurate `status` mapping.
4. Query a non-existent key; assert `Optional.empty()` or `Mono.empty()`.
5. Simulate read timeout/network failure; assert **onError/exceptional completion**, never empty.
6. Verify logs/metrics contain zero sensitive data.

### Test B — Exception Wrapper

1. Create a `CompletableFuture` completed exceptionally with `CompletionException` wrapping a test error.
2. Call `unwrapCompletion`.
3. Assert the expected root cause.
4. Never extrapolate from this test to cover all driver exception classes in production.
5. Verify error mappers preserve stack traces/correlation IDs.

### Test C — Driver vs. Application Timeouts

1. Configure a short driver timeout in test config.
2. Create a controlled slow-request environment safely.
3. Compare with a `Mono.timeout` shorter than the driver timeout.
4. Verify **error sources** are classified differently.
5. Never assert solely on message strings, as wording changes across versions.
6. Confirm the service does not accumulate unbounded in-flight requests after timeouts.

### Test D — SELECT Cancellation

1. Dispatch a paginated read query.
2. Subscribe and cancel after page one or when the user stops consuming.
3. Verify the service **stops calling `fetchNextPage()`** after cancellation in the tested pipeline.
4. Do not assert Cassandra definitely cancelled an in-flight page if the driver makes no such guarantee.
5. Measure pages fetched and resource consumption.

### Test E — Write Timeout / Ambiguous Outcome

On a test cluster with proper RF/topology:

1. Seed an order with status `PENDING`.
2. Dispatch update `status=PAID`.
3. Use controlled fault injection/network proxy to drop or time out the response.
4. Verify the service marks outcome `UNKNOWN` rather than assuming rollback.
5. Re-read/reconcile state after the cluster stabilizes.
6. Verify workflow retries do not call the payment gateway twice.

### Test F — LWT

1. Seed `status=PENDING`.
2. Send `UPDATE ... IF status='PENDING'`.
3. Assert `[applied]=true`.
4. Send again; assert the condition fails once status changed.
5. Simulate a lost response and verify the service does not conclude from `[applied]=false` on retry that the first attempt never applied.
6. Verify serial consistency policy matches deployment topology.

### Test G — Counter Non-Idempotency

1. Seed a fresh counter key.
2. Intentionally send `+1` twice; observe total increases by two.
3. Simulate a timeout after the first send.
4. Verify policy prevents automatic retries if business rules disallow over-counting.
5. If backed by a ledger, test reconciliation/rebuild.

### Test H — Concurrency and Backpressure

1. Build a list of many point-read keys.
2. Test `flatMap(..., 4)`, `flatMap(..., 16)`, and higher concurrency on the test cluster.
3. Measure throughput, P95/P99, and in-flight counts.
4. Compare hot-partition queries against evenly distributed keys.
5. Never run destructive load benchmarks on production to validate documentation.

## 26. Unit Testing Reactor with StepVerifier: Test Boundaries

`StepVerifier` helps verify how a pipeline reacts to success/error/cancellation. However, **virtual time does not simulate a Cassandra cluster** and never proves the server stops mutations.

### Testing Timeout of a Silent Publisher

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<String> neverResponds = Mono.<String>never()
    .timeout(Duration.ofSeconds(2));

StepVerifier.create(neverResponds)
    .expectError(TimeoutException.class)
    .verify(Duration.ofSeconds(5));
```

This tests the **Reactor `timeout` operator**, not the Java Driver or CQL. Real time can slow down tests; projects can use `StepVerifier.withVirtualTime(...)` when publishers are supplied lazily, without extrapolating real Cassandra latency.

### Testing Cancellation Stops Consumption

```java
import java.util.concurrent.atomic.AtomicBoolean;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean(false);

Flux<Integer> source = Flux.range(1, 100)
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenCancel()
    .verify();

assert cancelled.get();
```

`assert` here is a standard Java assertion active when assertions are enabled. In project tests, replace with explicit JUnit/AssertJ assertions. The test proves only that a **subscription cancel signal** fired, not that an active Cassandra query stopped.

### When Are Integration Tests Needed?

Whenever you need to verify:

- Which exception a driver timeout throws on your version.
- How Spring Data translates exceptions.
- Which CL/serial CL actually gets sent.
- Whether a query/driver fetches another page after cancellation.
- Whether replicas still apply mutations after client timeouts.
- How much load backpressure helps the cluster absorb.

Mocks and virtual-time tests cannot answer these: run against a matching Cassandra test topology.

## 27. Case Study: User Clicks Confirm Then Closes the Tab

**Context:** Endpoint `POST /orders/{id}/confirm` uses WebFlux and Cassandra. Gateway timeout is 3 seconds, driver timeout is 2 seconds, and the service calls an external payment gateway. The user clicks confirm and closes the tab after 1 second.

### Error-Prone Design

```text
HTTP POST
  -> charge payment gateway
  -> Mono.fromCompletionStage(cassandra UPDATE)
  -> doOnCancel(() -> cancel future)
  -> assume payment failed and auto-rollback/re-charge next time
```

Wrong on multiple counts:

- The payment gateway may already have charged.
- The Cassandra write may already have applied despite subscription cancellation.
- `future.cancel` provides no transactional rollback.
- Re-subscribing a cold Mono can fire the mutation again.
- No operation ID exists for reconciliation.

### Controlled Design

```mermaid
flowchart TD
    A["HTTP POST with idempotency key"]
    B["Authenticate & validate"]
    C["Record/lookup operation"]
    D{"Already finished?"}
    E["Return recorded outcome"]
    F["Execute payment/Cassandra workflow"]
    G{"Outcome certain?"}
    H["Mark CONFIRMED/REJECTED"]
    I["Mark UNKNOWN / PENDING"]
    J["Reconcile by operation ID"]
    K["GET operation status"]
    A --> B --> C --> D
    D -->|Yes| E
    D -->|No| F --> G
    G -->|Yes| H --> K
    G -->|No| I --> J --> K
```

When the user closes the tab, the HTTP observer disappears while the operation retains durable state and a completion/reconciliation workflow. This pattern **does not achieve exactly-once purely from one Cassandra table**; every external step needs matching idempotency.

### Defining Clear HTTP Endpoint Responsibilities

- `202 Accepted` + operation ID fits asynchronous processing whose outcome is not yet final.
- `200/201` only once the outcome is confirmed per business contract.
- `409 Conflict` for an unmet business precondition, never for outages.
- `503/504` for infrastructure failures when confirmation fails, alongside status-polling if the request may have been accepted.
- Never turn a client-side `CancellationException` into “order cancelled”.

HTTP status codes must adhere to your API contract rather than a default one-to-one mapping from Cassandra exceptions.

## 28. Common Failures and Root Causes Table

| Symptom | Likely Cause | How to Investigate |
| --- | --- | --- |
| `executeAsync` returns fast yet HTTP times out later | Stage is only a promise; request/mapping/retries still run | Compare end-to-end vs. driver latency |
| `join()` slows down WebFlux broadly | Event-loop blocking | Remove blocking; return Mono/CompletionStage |
| Cassandra timeout turned into 404 | `onErrorResume(... empty)` or catch-all | Separate not-found from infrastructure errors |
| Write persisted even though frontend saw timeout | Request reached replicas; response lost/delayed | Reconcile by operation ID |
| Retries double-increment counters | Non-idempotent counter | Disable blind retries; use ledger/dedup |
| Cancelled Mono yet CQL write still applied | Cancelling subscription does not roll back | Design business operation lifecycles |
| Query repeats on second subscribe | Cold publisher creates a request per subscription | Manage subscriptions and operation identity |
| `ReadTimeout` at `LOCAL_QUORUM` during node outage | Insufficient responses / slow replicas | Check RF, CL, topology, metrics |
| `Unavailable` even after increasing timeout | Insufficient replicas for CL | Restore replicas; do not merely raise timeouts |
| `AllNodesFailedException` | Driver found no node able to succeed | Inspect per-node causes, routing, auth/network |
| Response time climbs after `retryWhen` | Retries add attempts/backoff | Enforce overall deadline and retry budget |
| `AsyncResultSet` returns only partial data | Read only current page | Check `hasMorePages`/`fetchNextPage` |
| API fetches thousands of pages after client leaves | Cancellation/demand not wired to paging | Stop requesting new pages after cancel |
| `flatMap` emits out of order | Concurrent execution ignores input order | Choose appropriate operator/order contract |
| Unbounded `flatMap` overloads Cassandra | Unlimited in-flight requests | Bounded concurrency/backpressure |
| LWT times out then retry returns not-applied | First attempt may have succeeded | Query state/version/operation ID |
| Blocking callbacks slow down driver | Heavy I/O inside completion callback | Offload to managed executor/scheduler |
| Unclear whether Reactor or driver threw error | Collapsed all errors into “timeout” | Log stage, exception type, request metadata |
| Cancelling by closing shared session | Disrupts all other requests | Never close shared session for one request |
| Stale cache despite updated Cassandra | Cache invalidation/TTL | Inspect full read path, not just CL |

## 29. Self-Check Exercises

### Exercise 1 — Does Returning a Stage Mean the Write Succeeded?

`session.executeAsync(update)` immediately returns `CompletionStage<AsyncResultSet>`. Can you return HTTP 200 before the stage completes?

<details>
<summary>Suggested Answer</summary>

No—creating a stage is not success. Observe completion and classify the outcome per CL and business contract. A write timeout may require `PENDING`/`UNKNOWN` state and reconciliation.

</details>

### Exercise 2 — A Timed-Out SELECT

`repository.findById(key)` fails with `ReadTimeout`. The service converts it to `Mono.empty()` and returns 404. What is wrong?

<details>
<summary>Suggested Answer</summary>

A timeout does not prove the row is absent. Returning 404 masks an outage and risks incorrect business decisions. Separate success-with-no-row from `onError`.

</details>

### Exercise 3 — future.cancel(true)

A caller invokes `future.cancel(true)` right after sending an `UPDATE`. Is it certain the mutation did not apply in Cassandra?

<details>
<summary>Suggested Answer</summary>

No. Cancelling a future affects client-side waiting and completion state, providing no server rollback. Inspect the operation outcome if the write matters.

</details>

### Exercise 4 — Two Subscriptions to Mono.defer

A `Mono.defer(() -> Mono.fromCompletionStage(session.executeAsync(counterUpdate)))` is subscribed twice. Can the counter increment twice?

<details>
<summary>Suggested Answer</summary>

Yes. `defer` creates/registers a new request per subscription. Counter increments are non-idempotent. Manage request lifecycles and event identities instead of assuming one Mono variable equals one unique operation.

</details>

### Exercise 5 — Two-Layer Timeouts

Reactor `timeout(1s)` and driver timeout 3 seconds. After 1 second the service stops waiting. Have the driver and server definitely stopped?

<details>
<summary>Suggested Answer</summary>

No. Reactor emits a timeout and cancels the subscription, yet the dispatched request may continue depending on adapter/driver/server. Separate application deadlines from driver/server outcomes.

</details>

### Exercise 6 — retryWhen on a Counter

A worker uses `retryWhen(Retry.backoff(3,...))` on `UPDATE views = views + 1` when timeouts occur. Can it double-count?

<details>
<summary>Suggested Answer</summary>

Yes. A timeout does not prove the prior increment missed; each retry can apply another delta. Remove blind retries and use event IDs/ledgers or accept bounded drift per policy.

</details>

### Exercise 7 — Pagination After Cancellation

A service loops over `AsyncResultSet.fetchNextPage()`. The user disconnects after page two. Should it continue fetching pages 3–100?

<details>
<summary>Suggested Answer</summary>

No, if it is a display-only query with no remaining consumer. Stop issuing new `fetchNextPage` calls; previously sent pages may still complete, and cancellation never rolls back server queries.

</details>

### Exercise 8 — LWT Not-Applied After Timeout

`UPDATE ... IF status='PENDING'` times out. Retrying returns `[applied]=false`. Does that prove the first operation failed?

<details>
<summary>Suggested Answer</summary>

No. The first attempt may have succeeded, causing the second to fail the condition; another writer could also have changed state. Reconcile operation ID/version and business state.

</details>

### Exercise 9 — 10,000 Concurrent Futures

A service invokes `executeAsync` for 10,000 keys and combines them with `CompletableFuture.allOf(...)`. What risks arise?

<details>
<summary>Suggested Answer</summary>

It can flood drivers and coordinators with in-flight requests and queues, spiking latency and timeouts. Apply bounded concurrency/backpressure, chunk work into suitable batches, and monitor per-partition load.

</details>

### Exercise 10 — HTTP Client Disconnect During Payment

A client closes the tab after submitting a payment request. The service cancels the subscription and reports the operation rolled back. Is this sound design?

<details>
<summary>Suggested Answer</summary>

No. The payment gateway or Cassandra may already have processed it. Observer cancellation is not business cancellation. Use idempotency keys, durable operation lifecycles, and status/reconciliation APIs.

</details>

## 30. Pre-Deployment Checklist for Async Cassandra Access

- [ ] Distinguished creating a `CompletionStage` from **a query completing successfully**.
- [ ] Full partition key/clustering schema supplied; never hiding broken queries behind async.
- [ ] Prepared statements used with proper types and a shared `CqlSession`.
- [ ] No `join()/get()` on event loops or non-blocking threads.
- [ ] Understood `Mono.empty()` differs from `Mono.error(...)`, never turning timeouts into 404.
- [ ] Controlled unwrapping of `CompletionException`/`ExecutionException` before error classification.
- [ ] Error categories, timeout sources, and correlation IDs recorded.
- [ ] End-to-end deadlines aligned across HTTP, service, driver, and Cassandra.
- [ ] Never assuming larger timeouts fix missing quorum replicas.
- [ ] Cancelling `CompletableFuture`/Reactor subscriptions **never treated as CQL rollback**.
- [ ] For reads without consumers, new page fetches stopped.
- [ ] For critical writes, **operation ID/idempotency** decoupled from HTTP observers.
- [ ] Never closing the shared `CqlSession` to cancel one query.
- [ ] Never retrying counter increments or financial side effects when outcomes are unknown.
- [ ] Separate retry policies for reads, ordinary writes, LWTs, batches, and counters.
- [ ] Audited how driver retries, Reactor retries, HTTP retries, and job replays stack.
- [ ] `setIdempotent(true/false)` set accurately per statement.
- [ ] Understood cold Mono re-subscriptions can re-send CQL.
- [ ] No catch-all `onErrorResume` turning outages into empty results.
- [ ] Fallbacks/degraded modes strictly aligned with business policy, especially for auth/payments.
- [ ] For LWTs, `[applied]` checked and timeouts/unknown outcomes handled separately.
- [ ] Paging uses `currentPage()/hasMorePages()/fetchNextPage()` driven by real demand.
- [ ] Page size, max pages, bytes, and in-flight requests bounded.
- [ ] `flatMap` concurrency bounded; difference between emission order and input order understood.
- [ ] No blocking I/O or heavy CPU inside callbacks/driver event loops.
- [ ] Metrics recorded for P95/P99, retries, in-flight counts, cancellations, and unknown operation age.
- [ ] Empty/success/error/cancel cases tested with Reactor/CompletionStage unit tests.
- [ ] Timeouts, node failures, ambiguous writes, and failovers tested on a Cassandra test cluster.
- [ ] No destructive fault injection on production outside approved procedures.
- [ ] Runbook in place to isolate faults across HTTP, cache, app, driver, coordinators, and replicas.
- [ ] Distinguished “task cancelled”, “request timed out”, and “business operation cancelled”.

**Conclusion:** Asynchronous Cassandra access frees services from blocking threads while enabling finer control over demand, paging, and concurrency. Yet **async does not alter Cassandra semantics**: timeouts do not roll back writes, cancellation does not prove mutations never applied, and retries can duplicate side effects on non-idempotent mutations. In **Spring Data Cassandra**, classify errors by layer, budget end-to-end deadlines, bound in-flight work, halt reads with no remaining consumers, and govern critical writes with **operation IDs, consistency policies, idempotency, and reconciliation**. By separating **future/subscription lifecycles** from **true replica state**, applications stay both responsive and reliable in distributed environments.
