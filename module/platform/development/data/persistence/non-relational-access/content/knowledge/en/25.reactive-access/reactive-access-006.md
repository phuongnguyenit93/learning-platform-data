# Propagating Errors, Timeouts, and Cancellation Through a Pipeline

A Java API receives an order placement request, reads state from MongoDB, checks a Redis cache, calls a charging service, and logs an event. On the happy path, the asynchronous pipeline looks simple: each step returns a `Mono` or `CompletionStage`, and the next step awaits the data and processes it. Yet what happens if Redis drops its connection, MongoDB responds slowly, the HTTP client disconnects, or a timeout fires **after the server has already applied the write**?

If the application treats every timeout as "definitely not written," retries unboundedly, or catches all errors and returns default data, it can create duplicate payments, lose observable errors, and keep requests running even after the user canceled. **Errors, timeouts, and cancellation are three distinct phenomena**; they must propagate through the pipeline under explicit rules, alongside the understanding that stopping waiting on the client does not mean a database rollback.

The lesson **"Propagating Errors, Timeouts, and Cancellation Through a Pipeline"** belongs to the **Asynchronous and Reactive** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module explores how Java accesses document, key–value, wide-column, and graph NoSQL stores; practicing drivers and read/write design with MongoDB, Redis, Cassandra, and Neo4j while evaluating indexes, consistency, transactions, scaling, and error handling. This lesson centers on **Project Reactor** (`Mono`/`Flux` APIs) and Spring WebFlux; the principles also apply when using `CompletionStage`, asynchronous drivers, or other reactive drivers. Exact APIs depend on the deployed driver/framework versions and must be tested in a real environment.

**Expected outcomes:** learners can design pipelines with explicit deadlines, separate business errors from technical errors, apply fallback/retry appropriately, propagate cancellation signals, manage resources, protect writes with indeterminate outcomes, expose consistent errors at HTTP/API boundaries, and verify with virtual-time tests, network faults, concurrent load, and fault injection.

## 1. Three Outcomes on a Pipeline Are Not One Type of Event

Reactive Streams defines signal flows between `Publisher`, `Subscriber`, and `Subscription`. With Reactor:

- `onNext(value)` delivers a data element. `Flux` can emit 0..N elements; `Mono` typically emits 0 or 1 element.
- `onComplete()` ends successfully; it does not necessarily mean a value was emitted (a `Mono.empty()` is successful yet empty).
- `onError(Throwable)` terminates with failure; afterward the publisher emits no further `onNext`/`onComplete`.
- `cancel()` is a signal traveling **upstream from subscriber to publisher** saying data is no longer wanted. It is not an `onError` signal required to be emitted downstream.

```text
Subscriber / HTTP caller
       |
       | subscribe() / request(n)
       v
MongoDB -> Redis -> External service -> map DTO
       |
       +---- onNext ------------------------------> subscriber
       +---- onComplete --------------------------> subscriber
       +---- onError(exception) ------------------> subscriber
       ^
       |
Subscriber cancel() ----> operators ----> upstream subscription
```

The flow above is a **logical** model, not implying steps run concurrently or that every source can be physically aborted.

### Comparison by Observed Outcome

| Phenomenon | Typical Reactor Signal | What Can Be Asserted | What Must Not Be Inferred |
| --- | --- | --- | --- |
| Data present, finished | `onNext` then `onComplete` | Pipeline returned a successful result | External read models are already synced |
| Record not found | `onComplete` with no `onNext` | Query completed and returned no elements | Cluster went down |
| Validation error | `onError` with input/domain error | Request is invalid per contract | Retry will fix the input |
| Connection/timeout error | `onError` | Client did not receive the desired result | Write definitely rolled back |
| Subscription canceled | `cancel` from downstream | Caller no longer wants more data | Server definitely stopped command or undid changes |
| `timeout` operator | Usually `onError(TimeoutException)` downstream and upstream cancel | Wait exceeded operator clock | Physical database task was successfully aborted |

**Cancellation is not a business outcome.** A committed command can stay committed even if the subscriber cancels. For read-only flows, cancellation saves fetching and releases connections if the driver supports it; for write flows, idempotency and reconciliation are required.

## 2. Lazy Pipelines and the Subscribe Boundary

Most `Mono`/`Flux` instances created by reactive drivers are **cold publishers**: describing work first and executing when subscribed. Example:

```java
Mono<String> query = repository.findById(orderId)
    .map(OrderDocument::status)
    .doOnSubscribe(s -> log.debug("Order query subscribed"));

// Only builds a pipeline here. When subscription occurs,
// the driver begins interacting per the publisher's contract.
return query;
```

This is a snippet inside a service having `repository`, `orderId`, `log`, and record `OrderDocument`; not a standalone class. Do not conclude every publisher is cold: `share()`, `cache()`, hot sources, or manual `subscribe()` calls can change the lifecycle.

**Never call `subscribe()` manually mid-request-handler** and return a "success" response immediately:

```java
// WRONG: creates an independent subscription and loses error/cancel boundaries.
public Mono<String> updateOrder(String orderId) {
    repository.updateStatus(orderId, "PAID")
        .subscribe(); // unmanaged fire-and-forget
    return Mono.just("OK");
}
```

Here the HTTP response has no idea whether the update succeeded, failed, or was canceled. If the client disconnects, the self-created subscription keeps running. For a clearly bounded chain, return the publisher so the framework owns subscription:

```java
// RIGHT DIRECTION: do not subscribe inside the service.
public Mono<String> updateOrder(String orderId) {
    return repository.updateStatus(orderId, "PAID")
        .thenReturn("OK");
}
```

If the business **genuinely** needs a background job, enqueue the command into a queue/outbox/job scheduler with retries and checkpoints rather than treating manual `subscribe()` as a durable execution engine.

## 3. Classify Errors Before Transforming or Retrying

Never write `onErrorResume(e -> Mono.empty())` across an entire chain: it turns database failures into "no order found" and hides signals that require remediation.

| Category | Examples | Meaning | Typically Suitable Policy |
| --- | --- | --- | --- |
| **Validation** | Empty tenant/ID, negative number, wrong vector dimension | Invalid input | Return 400/422 per API; do not retry |
| **Not found** | Authoritative query succeeds with zero rows | Valid result, domain-dependent | `Mono.empty()`/404, do not report outage |
| **Business conflict** | CAS version mismatch, duplicate operation ID with different payload | Business rule unsatisfied | 409 or clear domain error; no blind retry |
| **Authentication/authorization** | Token lacks permission, caller wrong tenant | Unauthorized/forbidden | 401/403 per policy; never fall back across sources |
| **Transient infrastructure** | Node temporarily unavailable, network reset | Potentially recoverable | Bounded retry if operation is safe |
| **Timeout/read budget** | Slow read exceeds SLA | Could not return in time | Deadline error, read fallback if acceptable |
| **Write outcome unknown** | Lost response after sending write | Unknown whether commit occurred | Return UNKNOWN/inspect operation ID, reconcile |
| **Serialization/schema** | Type mismatch, missing field, invalid codec | Contract/code/data bug | Fix producer/schema; never retry infinitely |
| **Cancellation** | Client closed connection, `take` satisfied | No remaining demand | Cleanup, observe; do not treat as business exception |

The reactive boundary should map driver exceptions to **stable error types at the application boundary**. Do not let the business layer treat every error containing the word "timeout" identically. A pre-send timeout and a post-commit timeout require different handling, yet an exception alone sometimes lacks proof to distinguish them: that is why `operationId` and read-back are necessary.

### Defining Explicit Outcomes for Write Commands

```java
public sealed interface WriteOutcome
        permits WriteOutcome.Applied,
                WriteOutcome.PreconditionFailed,
                WriteOutcome.Unknown {
    record Applied(String operationId, long newVersion)
            implements WriteOutcome {}
    record PreconditionFailed(String reasonCode)
            implements WriteOutcome {}
    record Unknown(String operationId)
            implements WriteOutcome {}
}
```

`Unknown` is neither "definitely failed" nor "already succeeded." It requires a status-lookup path anchored on a durable operation identifier.

## 4. Error-Handling Operators in Reactor: Choose the Right Placement

Key operators:

| Operator | Effect | Note |
| --- | --- | --- |
| `doOnError` | Observe/log/record error metrics, **never swallows error** | Avoid logging secrets or raw payloads |
| `onErrorMap` | Translate technical error into another exception type | Preserve `cause` and safe context |
| `onErrorResume` | Replace error branch with another publisher | Apply only to error classes with valid fallbacks |
| `onErrorReturn` | Emit a default value after error | Can mask bad data in critical business paths |
| `onErrorComplete` | Turn error into empty completion | Only when data loss is explicitly acceptable |
| `doFinally` | Observe terminal reason: complete/error/cancel | Upstream vs downstream of `timeout` may see different reasons |
| `retryWhen` | Re-subscribe upstream on selected errors | Can re-run upstream side effects |
| `timeout` | Turn overdue wait into error or fallback branch | Usually cancels upstream; does not guarantee DB rollback |

### Example: Redis Cache Can Be Skipped, MongoDB Cannot

```java
Mono<OrderView> fromCache = redis.get(cacheKey)
    .map(value -> mapCachedOrder(value))
    .onErrorResume(CacheTemporarilyUnavailable.class,
        error -> Mono.empty());

Mono<OrderView> fromSource = Mono.defer(
    () -> mongo.findOrder(authorizedTenant, orderId));

return fromCache.switchIfEmpty(fromSource);
```

This is pseudocode using `redis`/`mongo`/`mapCachedOrder` abstractions, not a specific Java driver's API methods. Policy: **only on transient cache failure or cache miss**, read from source. An authorization or cache-decryption failure must not silently count as a miss if doing so hides security alerts.

### Operator Placement Changes Scope

```java
return redisLookup()
    .onErrorResume(CacheConnectionFailure.class, e -> Mono.empty())
    .switchIfEmpty(mongoLookup());
```

The fallback covers only Redis failures. By contrast:

```java
return redisLookup()
    .switchIfEmpty(mongoLookup())
    .onErrorResume(e -> Mono.empty()); // DANGEROUS if applied to all errors
```

The second version can mask MongoDB failures and cause the API to return false 404s. Across multiple stores, **operator scope is an architectural decision**, not mere syntax.

### Why Avoid Arbitrary `onErrorContinue`?

`onErrorContinue` has operator-dependent semantics, can affect upstream unpredictably, and silently drops records without complete reporting. When processing independent events where one bad item may be skipped, handle errors **inside each inner branch** of `flatMap`/`concatMap`, emit a `Success/Failure` outcome carrying the event ID, and aggregate in a controlled way. Never turn arbitrary errors into silent data loss.

## 5. Timeouts at Three Layers: Driver, Operation, and Whole-Request Deadline

An HTTP request may call Redis, MongoDB, and another HTTP service. There are at least three time concepts:

1. **Connect/pool timeout:** wait time for DNS/TCP/TLS or borrowing a connection from the pool; client/driver-dependent.
2. **Operation timeout:** wait time for a read/write command to return (sometimes complemented by server-side max-time/statement timeout).
3. **End-to-end deadline:** maximum total time a request may spend, covering all steps, retries, backoff, and serialization.

Example SLO: whole request max `900 ms`, Redis max `120 ms`, MongoDB max `500 ms`, remainder for mapping, queueing, network, and overhead.

```text
HTTP request budget:                      900 ms
  Redis cache attempt:      max 120 ms
    |
    +-- cache hit -> return
    |
    +-- cache miss/failure allowed -> MongoDB
                                         max 500 ms
  Service overhead / mapping / response: remaining budget

Any operation waiting beyond outer 900 ms -> request timeout
```

This is an **illustrative budget**, not a fixed standard. Never sum all timeouts as if every step always starts at T0; deadlines must be tracked on a monotonic clock against remaining time and propagated or enforced across components as needed.

### Reactor `timeout(Duration)`

```java
return repository.findById(orderId)
    .timeout(Duration.ofMillis(300));
```

If the source does not signal in time, Reactor produces `TimeoutException` and typically cancels the upstream subscription. That **does not prove** the driver physically aborted the request or that the database skipped executing the command.

Reactor's `timeout` does not replace connect timeouts, request timeouts, or server-side deadlines. Enforce bounds at **multiple layers** to avoid connection-pool accumulation and wasted overdue work.

### Note on `timeout` Over `Flux`

With `Flux`, the `Duration` timeout overload usually measures **idle gap until the next signal**, not necessarily total duration to emit a million rows. A `Flux` emitting every 100 ms can run forever despite `timeout(Duration.ofSeconds(1))`. To enforce a hard deadline on long streams, add contextual deadlines/cancellations or split into timed pages/chunks. Do not confuse "never idle over 1 second" with "total request under 1 second."

## 6. Timeout Inside vs Outside Retry: Order Changes the Budget

Consider an HTTP read:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public final class CatalogReader {
    private final WebClient webClient;

    public CatalogReader(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<String> getCatalog(String productId) {
        return webClient.get()
            .uri(uriBuilder -> uriBuilder
                .path("/catalog/{id}")
                .build(productId))
            .retrieve()
            .bodyToMono(String.class)
            // Bound wait per attempt.
            .timeout(Duration.ofMillis(180))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(60))
                .maxBackoff(Duration.ofMillis(150))
                .jitter(0.5)
                .filter(error ->
                    error instanceof TimeoutException
                    || error instanceof WebClientRequestException))
            // Bound all attempts + backoff.
            .timeout(Duration.ofMillis(600));
    }
}
```

This example retries only a **GET defined as read-only** upon timeout or request network failure deemed eligible by the adapter. It **does not retry arbitrary HTTP 4xx/5xx**; retrying 429/503 requires strict classification and honoring `Retry-After`/rate limits. Whether empty responses are valid depends on the API contract, requiring application-level status/body checks.

`Retry.backoff(2, ...)` allows **at most two retries after the initial attempt** per standard Reactor contracts; actual total elapsed time also depends on scheduling, transport, and attempt durations. `timeout(600 ms)` placed **after** `retryWhen` caps the total chain in this example.

### Two Timeout Placements Are Not Equivalent

```java
// Timeout for EACH subscribe/attempt:
source.timeout(Duration.ofMillis(200))
      .retryWhen(retrySpec);

// Timeout for the ENTIRE chain including all retries:
source.retryWhen(retrySpec)
      .timeout(Duration.ofMillis(500));
```

With only the first placement, every retry gets a fresh wait window and total duration easily blows the budget. With only the second, one attempt can consume nearly the whole budget before failing. Real systems usually need **both per-attempt budgets and an end-to-end deadline**, alongside driver limits.

### Retries Can Repeat Already-Executed Work

`retryWhen` re-subscribes to the entire upstream within its scope. If upstream contains `chargeCard()`, creates an event with a new ID, or performs a non-idempotent write, retries multiply side effects. The broader the retry scope, the more steps risk re-execution. Valid policies must tie to **operation idempotency** and transaction boundaries, not just exception classes.

## 7. How Cancellation Propagates Through a Pipeline

Cancellation can come from:

- An HTTP client closing the connection, or the framework deciding the response has no recipient left.
- Downstream using `take(1)`, `next()`, or `switchMap` switching to a newer request.
- `timeout` requesting upstream cancellation after expiration.
- One `flatMap` branch failing and the combinator canceling sibling branches.
- The application explicitly disposing a subscription on shutdown or reassignment.

```text
HTTP client disconnect
        |
        v
WebFlux response subscriber cancels
        |
        v
Mono/Flux operators (if cancellation is propagated)
        |
        v
Reactive Redis/MongoDB subscription
        |
        v
Driver attempts to release resources/stop further work
        |
        +--> may stop pending fetch
        +--> MAY NOT undo a write already applied by server
```

The crucial condition is "**if cancellation is propagated**." Operators making streams hot/shared, future-bridging libraries, or manual `subscribe()` calls can keep real work running. In WebFlux, subscriptions normally bind to request/response lifecycles, yet proxies, filters, clients, or drivers are not guaranteed to halt immediately at the instant of TCP disconnect.

### `doOnCancel` and `doFinally`

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<String> source = Mono.<String>never()
    .doOnCancel(() -> metrics.increment("db.cancel.requested"))
    .doFinally(signal -> metrics.count("db.terminal", signal.name()));

return source
    .timeout(Duration.ofMillis(250))
    .doFinally(signal ->
        metrics.count("http.pipeline.terminal", signal.name()));
```

This snippet uses an application `metrics` abstraction. When `timeout` fires, `source` **upstream** observes `CANCEL`, whereas `doFinally` **downstream of timeout** typically observes `ON_ERROR` from `TimeoutException`. Never measure "client cancellations" by counting every timeout error as a client-initiated cancel.

### Never Confuse `dispose()` with Rollback

A snippet such as:

```java
Disposable d = mongoUpdate.subscribe();
d.dispose();
```

does not automatically trigger a transaction rollback. If MongoDB already received and applied the update before `dispose()`, the mutation persists. This code is also an anti-pattern because it subscribes manually without managing the result. Similarly, `CompletableFuture.cancel(true)` is not a guaranteed rollback for Cassandra or Neo4j.

## 8. Managing Resources on Completion, Error, and Cancellation

Resources needing release can include cursors, sessions, transactions, stream decoders, network connections, or leases. Never test only the happy path. Reactive APIs generally manage resource lifecycles when subscriptions end, yet if the application **creates asynchronous resources manually**, it must use proper lifecycle constructs.

`Flux.usingWhen` structures acquire/use/cleanup across complete, error, and cancel. Illustrative contract example:

```java
import java.util.Objects;
import java.util.function.Supplier;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

interface AsyncCursor {
    Flux<String> records();
    Mono<Void> close();
}

public final class CursorStream {
    private final Supplier<Mono<AsyncCursor>> cursorFactory;

    public CursorStream(Supplier<Mono<AsyncCursor>> cursorFactory) {
        this.cursorFactory = Objects.requireNonNull(cursorFactory);
    }

    public Flux<String> records() {
        return Flux.usingWhen(
            Mono.defer(cursorFactory),
            AsyncCursor::records,
            AsyncCursor::close,
            (cursor, error) -> cursor.close(),
            AsyncCursor::close
        );
    }
}
```

This **illustrates the abstraction**: a real adapter must supply a `Supplier<Mono<AsyncCursor>>` opening cursors per driver lifecycle and make `close()` idempotent per contract. `Mono.defer` invokes the factory only upon subscription. This shows the three cleanup branches of `usingWhen`; whether closing succeeds or errors still depends on source and network.

Distinguish:

- **Resource cleanup**: closing cursors/sessions, releasing buffers, freeing threads/connections.
- **Transaction rollback**: server/backend mechanism canceling uncommitted mutations within transaction scope.
- **Business compensation**: undoing effects outside a transaction, e.g., issuing refunds or canceling reservations, usually via an independent workflow.

One `close()` or `cancel()` call does not perform all three at once.

### Do Not Leak `Result` Outside Transaction Lifetime

Never create a reactive/async stream wrapping `Result` and close the session before the caller consumes everything. With MongoDB Reactive Streams, Neo4j reactive APIs, and Cassandra paging, verify which lifecycle owns the publisher/cursor and whether cancellation releases resources cleanly. For long flows, use paging/chunks and short deadlines rather than holding transactions open for hours.

## 9. Complete Java Example: Redis Cache Is Optional, MongoDB Is Authoritative

A read-only order status query can use Redis for speed, yet when Redis is unavailable it may still read from MongoDB. Conversely, if MongoDB — the authoritative source — fails, **never** return "order not found" just to hide the error.

Using Spring Data MongoDB Reactive and Spring Data Redis Reactive:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Mono;

// Separate file or persistence adapter package.
@Document("orders")
record OrderDocument(
    @Id String id,
    String tenantId,
    String orderId,
    String status
) {}

interface ReactiveOrderRepository
        extends ReactiveCrudRepository<OrderDocument, String> {
    Mono<OrderDocument> findByTenantIdAndOrderId(
        String tenantId, String orderId);
}
```

Service with controlled timeouts and fallback:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

public final class ReactiveOrderReader {
    private final ReactiveStringRedisTemplate cache;
    private final ReactiveOrderRepository orders;

    public ReactiveOrderReader(
            ReactiveStringRedisTemplate cache,
            ReactiveOrderRepository orders) {
        this.cache = cache;
        this.orders = orders;
    }

    public Mono<OrderView> get(
            String authorizedTenant, String orderId) {
        checkKey(authorizedTenant, "tenantId");
        checkKey(orderId, "orderId");

        // Use this format only because inputs are character-whitelisted.
        String cacheKey = "order-status:"
            + authorizedTenant + ":" + orderId;

        Mono<OrderView> fromCache = cache.opsForValue()
            .get(cacheKey)
            .map(status -> new OrderView(orderId, status, "REDIS"))
            .timeout(Duration.ofMillis(120))
            .onErrorResume(error ->
                    error instanceof TimeoutException
                    || error instanceof DataAccessResourceFailureException,
                error -> Mono.empty());

        return fromCache
            .switchIfEmpty(Mono.defer(() ->
                orders.findByTenantIdAndOrderId(
                        authorizedTenant, orderId)
                    .map(doc -> new OrderView(
                        doc.orderId(), doc.status(), "MONGO"))
                    .timeout(Duration.ofMillis(500))))
            .timeout(Duration.ofMillis(800));
    }

    private static void checkKey(String value, String name) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                name + " has invalid format");
        }
    }

    public record OrderView(
        String orderId, String status, String source
    ) {}
}
```

**Assumptions in this example:**

- `authorizedTenant` comes from a backend-authenticated security context; never trust arbitrary client-supplied tenants.
- The regex suits only the **illustrative ID contract**. If real IDs allow `:`, Unicode, or longer values, design a canonical cache-key encoder instead of silently truncating valid data.
- `ReactiveOrderRepository` and the MongoDB schema define matching fields; create an index on `(tenantId,orderId)` per the access pattern and a unique constraint if this is a unique business key.
- Redis acts as a **skippable** cache in this use case. Fallback applies strictly to selected timeout/resource failures. Decode errors, permission errors, and unexpected logic bugs are **not** silently swallowed.
- The cache can lag behind MongoDB. If a request requires read-your-write or strict freshness, do not serve cache just because it is healthy; use a versioning/invalidation policy and a different read contract.
- `switchIfEmpty(Mono.defer(...))` ensures the MongoDB branch is subscribed only on cache miss or converted cache error.
- The outermost timeout protects total pipeline duration. If an HTTP gateway enforces a shorter deadline, align budgets consistently.
- This is a **read path** where cache can be skipped. Never copy this policy verbatim onto payment writes.

### Why Not Return `onErrorReturn("UNKNOWN")`?

If MongoDB times out, `OrderView(status="UNKNOWN")` can be mistaken for a real business status. "Unknown due to system error" differs from "order stored in state UNKNOWN." The API must represent **source unavailable** or indeterminate outcomes distinctly instead of fabricating domain state.

## 10. Write Timeout: Indeterminate Outcomes and Idempotency

Slow reads can often be retried (within deadlines and consistency rules), whereas writes may have taken effect right before the client timed out.

```text
T0  API receives operationId=op-9001
T1  MongoDB receives UPDATE Order version=4 -> 5
T2  MongoDB commits change
T3  Network response is lost
T4  Reactor times out, cancels subscription
T5  Client re-sends operation
```

If the retry uses a new `operationId` or runs `counter += 1` unconditionally, it can double-increment. If the command updates two documents, having `then(...)` in a Reactor chain does not wrap both operations in a transaction.

### Conditional Update Example on One MongoDB Document

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import reactor.core.publisher.Mono;

public final class ReactiveOrderWriter {
    private final ReactiveMongoTemplate mongo;

    public ReactiveOrderWriter(ReactiveMongoTemplate mongo) {
        this.mongo = mongo;
    }

    public Mono<WriteReceipt> confirm(
            String authorizedTenant,
            String orderId,
            long expectedVersion,
            String operationId) {

        Query condition = Query.query(
            Criteria.where("tenantId").is(authorizedTenant)
                .and("orderId").is(orderId)
                .and("status").is("CREATED")
                .and("version").is(expectedVersion)
        );
        Update mutation = new Update()
            .set("status", "CONFIRMED")
            .inc("version", 1L)
            .set("lastOperationId", operationId);

        return mongo.updateFirst(
                condition, mutation, "orders")
            .map(result -> {
                if (result.getModifiedCount() == 1) {
                    return new WriteReceipt(
                        operationId, "APPLIED");
                }
                return new WriteReceipt(
                    operationId, "PRECONDITION_NOT_MET");
            })
            .timeout(Duration.ofMillis(500))
            .onErrorMap(TimeoutException.class,
                error -> new UnknownWriteOutcomeException(
                    operationId, error));
    }

    public record WriteReceipt(
        String operationId, String status
    ) {}

    public static final class UnknownWriteOutcomeException
            extends RuntimeException {
        private final String operationId;

        public UnknownWriteOutcomeException(
                String operationId, Throwable cause) {
            super("Write outcome unknown", cause);
            this.operationId = operationId;
        }

        public String operationId() {
            return operationId;
        }
    }
}
```

This uses `ReactiveMongoTemplate.updateFirst(Query,Update,String collectionName)` and assumes `orders` matches the schema. **You must still add** input/tenant validation, `operationId` reconciliation, business-key constraints, handling of other network errors, logging, and authorization. It protects atomic conditions on **one document** only, without creating an outbox transaction with another document.

If `getModifiedCount()==0`, the order may be missing, version/status mismatched, or tenant wrong. The repository must not label all of them "already written"; perform an authorized read-back to classify business conflicts. If the update times out, `UnknownWriteOutcomeException` signals only **unknown**, not confirming rollback. Beyond timeouts, certain transport failures also leave unknown outcomes and must be classified per driver error semantics.

### A Write Must Carry a Durable `operationId`

For safe long-term retries:

1. Caller provides or receives a stable `operationId` tied to one business intent.
2. Server records `operationId`/payload hash and outcome in an appropriate marker/ledger, ideally **within the same transaction** as the mutation when the datastore supports it.
3. On timeout, the API returns an unknown status or reconciles marker and business version.
4. Reusing the same ID with a different payload must raise **IDEMPOTENCY_CONFLICT**.
5. Retry only operations with idempotent descriptions and bounded time/attempt limits.

When using a MongoDB multi-document transaction for Order + Outbox, configure the reactive transaction manager/session context and compatible topology; on timeout/cancel, never assume the client knows the commit outcome. Redis, Cassandra, Neo4j, and payment providers remain outside the MongoDB transaction.

## 11. Reactive Drivers Are Not Uniform Across Async APIs

In this module, drivers differ in programming models and capabilities:

| Technology | Common Java Path | What to Verify When Propagating Errors/Cancellations |
| --- | --- | --- |
| **MongoDB** | MongoDB Reactive Streams Driver or Spring Data `ReactiveMongoTemplate` | Subscription/cursor lifecycle, operation timeout, write concern/transaction outcome |
| **Redis** | Lettuce reactive API, Spring Data Reactive Redis | Cache fallback vs mandatory command, TCP/pool timeout, dispatched commands and cancellation |
| **Cassandra** | Java Driver async `CompletionStage`; library-dependent reactive wrappers | Does future cancellation actually stop in-flight CQL? Page fetching, CL, and unknown write outcomes |
| **Neo4j** | Neo4j Java Driver reactive/async API per version; Spring Data Neo4j reactive | Session/transaction lifecycle, managed retries, commit/cancel, paging, and resource release |
| **External HTTP** | Spring `WebClient`/Reactor Netty | Connect/response timeouts, disconnects, 429/503, and `Retry-After` |
| **Vector/search store** | Reactive client or HTTP adapter | Retrieval timeouts, partial results, model/version/schema validation |

**Never** claim a method returning `Mono` gives backend transaction cancellation. Some libraries merely **wrap an already-started future**, making the API look reactive without controlling execution, threads, or dispatched commands.

### `CompletableFuture` and `orTimeout`

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> future = issueAsyncRead();

CompletableFuture<String> timed =
    future.orTimeout(300, TimeUnit.MILLISECONDS);
```

This snippet assumes `issueAsyncRead()` implemented by an adapter. `orTimeout` completes the future exceptionally if overdue; it **does not guarantee** the underlying driver halts network I/O or the server aborts the query. Likewise, `future.cancel(true)` expresses cancellation at the `Future` abstraction, not a distributed rollback mechanism. Details of `Mono.fromFuture(...)`/`fromCompletionStage(...)`, propagating cancellation to the future, and `suppressCancel` depend on overload/Reactor version; select and test against the real contract.

### A Blocking Adapter Does Not Become Non-Blocking Just by Returning `Mono`

```java
// WRONG on an event loop: calling blocking JDBC/driver right before returning Mono.
Mono<String> wrong() {
    String result = blockingClient.read();
    return Mono.just(result);
}
```

When forced to use a blocking library, an adapter can schedule work on a dedicated scheduler:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> adapted = Mono.fromCallable(
        () -> blockingClient.read())
    .subscribeOn(Schedulers.boundedElastic());
```

This **isolates blocking from the event loop**, without turning blocking I/O into non-blocking I/O or guaranteeing interrupt/cancel aborts started work. Enforce task caps, deadlines, and load shedding; when a real reactive driver is available, generally prefer it for purely reactive chains.

## 12. An Error in One `flatMap` Branch Can Cancel Sibling Branches

When processing 100 tenant-scoped IDs:

```java
return Flux.fromIterable(orderIds)
    .flatMap(id -> repository.findByTenantIdAndOrderId(
        authorizedTenant, id), 4)
    .map(this::toDto)
    .collectList();
```

This limits **at most 4 concurrent inner publishers** per `flatMap` semantics. If one inner publisher emits an error, default `flatMap` terminates the entire stream and **cancels running inner subscriptions**. Inner branches that already wrote external side effects (if any) are not rolled back automatically.

### Deliberate Partial Error Handling

If this is a batch of **independent reads** where the API allows returning both found items and per-ID errors, convert errors into an `ItemResult` **inside each inner publisher**:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public sealed interface ItemResult
        permits ItemResult.Found,
                ItemResult.Missing,
                ItemResult.Failed {
    record Found(String id, OrderDto value)
            implements ItemResult {}
    record Missing(String id)
            implements ItemResult {}
    record Failed(String id, String errorCode)
            implements ItemResult {}
}

// Pseudocode inside a service having repository, mapper, and IDs:
Flux<ItemResult> results = Flux.fromIterable(orderIds)
    .flatMap(id ->
        repository.findByTenantIdAndOrderId(authorizedTenant, id)
            .map(doc -> (ItemResult) new ItemResult.Found(
                id, toDto(doc)))
            .switchIfEmpty(Mono.just(
                new ItemResult.Missing(id)))
            .onErrorResume(error ->
                Mono.just(new ItemResult.Failed(
                    id, classifySafeCode(error)))),
        4
    );
```

This is **illustrative code with abstractions to implement** (`OrderDto`, `toDto`, `classifySafeCode`); add corresponding imports/classes in your project. If only transient read errors per item should be tolerated, filter `onErrorResume` by error class; **never** turn authorization or data-integrity failures into `Failed` if that breaks your API security contract. Use `concatMap` if ordering and concurrency 1 are required; `flatMap` does not preserve input order by default.

### When Is Partial Success Disallowed?

A workflow requiring "write all 10 mutations or none" cannot be achieved with `Flux.flatMap(write...)` + `collectList()`. Several writes may already succeed before one branch fails. Use a **database transaction** where supported or design a saga/compensation; Reactor operators only coordinate signals, **creating no atomicity**.

## 13. `switchMap`, `take`, `cache`, and Backpressure Change Cancellation Behavior

Several common operators carry critical semantics:

- `take(n)`: after receiving `n` elements, downstream can cancel upstream; helpful for bounded streams, though not a replacement for database `LIMIT`/paging.
- `switchMap`: when new input arrives, cancels the prior inner branch per operator semantics; fits **typeahead search** where a new query supersedes the old, never for arbitrarily canceling an in-flight payment transaction.
- `flatMap`: runs multiple branches concurrently; requires concurrency caps and explicit ordering/partial-failure behavior.
- `concatMap`: processes in order, typically one inner at a time; lowers concurrency yet does not create a transaction.
- `cache()`/`share()`: alters cold/hot behavior, subscription counts, and cancellation; do not assume one subscriber canceling stops the source if other subscribers remain or the source is cached.
- `publishOn`/`subscribeOn`: shifts thread/scheduler context for part of the stream; never fixes blocking I/O, deadlines, or rollback capability by itself.

### Typeahead Search: Canceling the Old Request Makes Sense

```java
Flux<String> queries = userInputChanges();

return queries
    .distinctUntilChanged()
    .switchMap(text ->
        searchReadOnly(text)
            .timeout(Duration.ofMillis(200))
            .onErrorResume(TimeoutException.class,
                error -> Mono.empty()));
```

This snippet uses application-defined `userInputChanges()` and `searchReadOnly()`. For autocomplete, replacing stale queries makes sense. Still, `switchMap` canceling a subscription **does not guarantee** every search request stops on the cluster; enforce server-side bounds/limits to prevent lingering load. Never apply this pattern to charges, payments, or inventory updates whose effects cannot be canceled arbitrarily.

### Backpressure Cannot Undo Already-Allocated Resources

Reactive Streams coordinates demand via `request(n)`, yet a server-side query may sort/aggregate huge amounts of data before emitting the first element. `collectList()` in Java collects the entire output and can cause OOM. When reading millions of records from MongoDB/Cassandra/Neo4j, use paging/chunking, bounded buffers, DB query limits, and clear resource scopes.

## 14. Reactor Context and Error Correlation: Do Not Rely on `ThreadLocal`

Within a reactive chain, execution can hop threads repeatedly. A `ThreadLocal` set in an HTTP filter does not automatically ride across every scheduler. Reactor provides subscription-bound `Context` to carry metadata such as correlation IDs, authenticated tenants, or logical deadlines.

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> pipeline = Mono.deferContextual(context -> {
    String tenant = context.get("authorizedTenant");
    String traceId = context.get("traceId");

    return repository.findTenantScoped(tenant)
        .doOnError(error -> logger.warn(
            "traceId={} operation=findTenantScoped errorType={}",
            traceId, error.getClass().getSimpleName()))
        .map(this::toSafeResponse);
});

return pipeline.contextWrite(Context.of(
    "authorizedTenant", authorizedTenantFromSecurity,
    "traceId", trustedCorrelationId
));
```

This snippet resides in a service with `repository`, `logger`, `toSafeResponse`, and verified security attributes; not a standalone class. Never let a user pass an arbitrary `tenantId` string and place it into `Context` as proof of authorization.

### `Context` Is Not a Transaction Boundary

`Context` carries data, yet putting `"transactionId"` inside does not enroll MongoDB/Neo4j in a transaction automatically. Spring reactive transaction managers use framework-specific context/session mechanisms with proper configuration, covering only resources owned by that transaction manager. Never call `block()` or detach subscriptions arbitrarily in transactional flows expecting context to propagate across every adapter.

### Deadline Context Across Layers

An HTTP deadline can be represented by a target timestamp on a suitable monotonic clock. Before each step, the adapter computes remaining time and sets `timeout(min(perHopBudget, remaining))`. If expired, return a deadline error without firing a pointless request. When calling downstream HTTP services, pass deadlines/headers via trusted protocols where supported; never trust arbitrary unvalidated client timestamps.

## 15. HTTP Boundary: Map Errors Clearly Without Masking Incomplete Outcomes

The API should translate the error taxonomy into stable responses instead of exposing raw driver exceptions verbatim.

| Case | Typically Considered HTTP Status | Payload to Return |
| --- | --- | --- |
| Invalid input | 400/422 | Validation code, valid/invalid fields |
| Entity absent in scope | 404 | Do not reveal whether another tenant owns the entity |
| Version/operation conflict | 409 | Business conflict, optionally current version if permitted |
| Forbidden | 403 | Permission code, no internal details leaked |
| Cache error yet source succeeded | 200 | Source DTO; cache-fallback metrics |
| Source read timeout | 503/504 per gateway/API contract | Source temporarily unavailable or deadline code |
| Write outcome unknown | Dedicated business status (e.g. 202 + operation lookup) | `operationId`, status-check endpoint |
| Request canceled by client | Response may not be sent | Cleanup/metrics; do not try sending extra body |

**HTTP 202 does not itself prove the server durably persisted a job.** Return 202 with operation lookup only when the backend genuinely maintains a status ledger/queue/protocol. For unverified write timeouts, you may return an `OUTCOME_UNKNOWN` error code with reconciliation instructions depending on API design. Do not claim every gateway uses the same status for timeouts; what matters is that the contract **never equates `UNKNOWN` with `FAILED`**.

### Partially Sent HTTP Streams

```text
Server -> client:
  {"id":"O-1"}
  {"id":"O-2"}
  <network disconnects>
```

Two lines already sent cannot be recalled. If this is a data export API, provide cursors/checkpoints/idempotent consumers to resume, and distinguish "complete response" from "partially received." If business requires an all-or-nothing response, return a bounded page after the query completes or use a job with a manifest/checksum rather than an unrecoverable long stream.

### Never Expose Stack Traces in Responses

Log error type, phase, sanitized driver code, operation ID, deadline, and source path; return stable error codes to clients. Never put connection strings, credentials, CQL/Cypher containing sensitive data, raw Redis cache keys, or full MongoDB documents in HTTP errors.

## 16. Multiple Datastores: Signal Propagation Does Not Create Distributed Transactions

A reactive pipeline may chain multiple systems:

```text
HTTP
  |
  v
MongoDB (Order update)
  |
  v
Redis (invalidate cache)
  |
  v
Cassandra (append history)
  |
  v
Neo4j (MERGE graph projection)
  |
  v
return success
```

In code, `then`/`flatMap` preserves call **order** and propagates errors: if Neo4j fails, downstream receives `onError`. However, earlier MongoDB/Redis/Cassandra operations **are not rolled back automatically**. Timeouts or cancellations make step outcomes even harder to observe.

### Distinguish Transactions, Workflows, and Projections

- **MongoDB single-document update**: atomic at the single-document level per MongoDB.
- **MongoDB multi-document transaction**: requires compatible session/topology and transaction manager; scoped strictly to supported MongoDB deployments.
- **Redis `MULTI/EXEC`/Lua**: has Redis-specific semantics, never covering MongoDB/Neo4j.
- **Cassandra batch/LWT**: not equivalent to multi-store SQL transactions.
- **Neo4j transaction**: covers graph mutations within the supported Neo4j database/cluster.
- **Reactor chain**: orchestrates subscription timing and success/error/cancel signals; **adds no cross-store atomicity**.

Sound approach for multiple read models:

```text
MongoDB source transaction
  update Order + insert Outbox(eventId, aggregateVersion)
                   |
                   v
              publisher
                   |
                   +--> Redis invalidation
                   +--> Cassandra append/dedup
                   +--> Neo4j projection/idempotency marker
                   |
                   v
             reconciliation
```

Once the MongoDB transaction commits, the outbox record exists; each consumer uses `eventId`/version to handle replays, lag, out-of-order arrival, and failures. If the HTTP request timed out after commit, the backend can still resolve state via `operationId`. If the worker receives cancel, the event stays in the outbox to be processed later by a durable worker.

**A fast reactive pipeline does not guarantee "exactly once."** Exactly-once business effects require event identities, unique/conditional write constraints, per-store transactions, retry policies, and reconciliation.

## 17. Observability: Know Which Layer Emitted the Error and Who Canceled

A well-operated system reveals not only exception counts, but also **phase**, **unit of work**, and **business outcome**.

| Metric / Log Field | Purpose | Watch Out |
| --- | --- | --- |
| `request_total_duration` | Whole API duration, P50/P95/P99 | Include retry/backoff, not just DB calls |
| `mongo_read_timeout_total` | Timeouts on source reads | Do not merge with not-found |
| `redis_cache_fallback_total` | Cache errors/misses leading to source | Separate timeouts, connection errors, and misses |
| `reactive_cancel_total` | Subscriber/upstream cancellations | Never equate with rollback |
| `write_unknown_outcome_total` | Writes losing commit proof | Needs operation ID for reconciliation |
| `retry_attempt_total` | Re-subscriptions by error class | Watch for retry storms |
| `in_flight_requests` | Active load per adapter | Tie to concurrency/pools/backpressure |
| `connection_pool_wait` | Wait time to acquire connections | Measure per store/role |
| `projection_lag_seconds` | Lag of Redis/Cassandra/Neo4j read models | Do not infer freshness from HTTP success |
| `event_replay_detected_total` | Already-applied events re-received | Separate normal replays from conflicts |
| `resource_cleanup_error_total` | Cursors/sessions/leases failing to close | Investigate around cancels/timeouts |

Never put `tenantId`, `orderId`, raw queries, emails, or payloads into **high-cardinality metric labels**. In access-controlled traces/logs, use correlation IDs and sanitized operation codes. To avoid double-counting logs on retries, separate **attempt-level metrics** from **business-operation outcomes**.

### Reading an Error Trace

```text
traceId=req-123, opId=op-9001
  0ms   HTTP request accepted
  15ms  Redis lookup started
  135ms Redis lookup timed out (cache fallback)
  139ms MongoDB read started
  410ms MongoDB read completed
  422ms Response sent

Final outcome: SUCCESS_FROM_SOURCE
Cache incident: REDIS_TIMEOUT
Business write outcome: NOT_APPLICABLE
```

Another trace:

```text
traceId=req-124, opId=op-9002
  0ms   confirm write subscribed
  280ms MongoDB command sent
  500ms HTTP deadline exceeded
  501ms upstream cancellation requested
  ?     MongoDB commit outcome not observed

Final outcome: UNKNOWN
Required next step: reconcile operationId=op-9002
```

Never turn the second trace into "ROLLBACK SUCCESS" simply because `CANCEL` appeared.

## 18. Testing Errors, Timeouts, and Cancellation with Reactor Test

Unit tests must prove **signal order and operator behavior**. Integration tests must prove what unit tests cannot: whether the driver really cancels cursors, whether writes committed, whether connection pools were freed, and what exceptions failover produces.

### 18.1. `StepVerifier` Checking Terminal Errors

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(
        () -> Mono.<String>never()
            .timeout(Duration.ofSeconds(3)))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectError(TimeoutException.class)
    .verify();
```

With `VirtualTimeScheduler` controlled by `withVirtualTime`, the test does not sleep 3 real seconds. Construct operators inside the supplier so the time-based scheduler binds properly; never treat virtual-time tests as proof MongoDB/Redis actually aborts network I/O.

### 18.2. Distinguishing Upstream Cancel from Downstream Error

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

AtomicBoolean sourceCancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(
        () -> Mono.<String>never()
            .doOnCancel(() -> sourceCancelled.set(true))
            .timeout(Duration.ofSeconds(2)))
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(2))
    .expectError(TimeoutException.class)
    .verify();

if (!sourceCancelled.get()) {
    throw new AssertionError("Upstream was not cancelled");
}
```

Checking `sourceCancelled` confirms the operator **sent cancellation upstream**. It **does not** prove a CQL write or MongoDB update rolled back on the server.

### 18.3. Testing Fallback Strictly for the Intended Error Types

```java
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<String> cache = Mono.error(
    new TimeoutException("cache timeout"));

Mono<String> result = cache
    .onErrorResume(TimeoutException.class,
        error -> Mono.empty())
    .switchIfEmpty(Mono.just("MONGO_SOURCE"));

StepVerifier.create(result)
    .expectNext("MONGO_SOURCE")
    .verifyComplete();
```

Add another test for `IllegalArgumentException` or authorization errors: verify it emits `onError` and **does not** fall back to MongoDB. That is essential for error preservation.

### 18.4. Testing Backpressure and Cancellation

Using `TestPublisher`, `PublisherProbe`, or instrumented fake publishers, verify:

- `take(1)` cancels upstream once requested items are received per operator semantics.
- `switchMap` drops old read requests when new inputs arrive.
- `flatMap` cancels sibling branches according to policy when one inner fails.
- `onErrorResume` does not subscribe the fallback branch on the happy path.
- `timeout`/client disconnects trigger resource cleanup without leaking connections.
- Partially emitted data is never recorded as a completed page/export.

### Integration / Fault Test Matrix

| Scenario | Setup | Oracle |
| --- | --- | --- |
| Redis cache hit | Redis holds scoped record | MongoDB not called; valid DTO |
| Redis cache timeout | Cache slower than 120 ms | Falls back to MongoDB; does not hide source errors |
| MongoDB missing order | Authoritative query completes empty | 404/empty; does not report outage |
| MongoDB timeout | Slower than operation deadline | Source timeout error; never returns `NOT_FOUND` |
| Cross-tenant same order ID | Two tenants have identical IDs | No cross-tenant reads |
| Operator retry on GET | Transient network error | Bounded retry within total deadline |
| Retry on validation error | Invalid ID | Zero retries |
| Client disconnect before read | Cancel subscription | Upstream cleanup per driver contract |
| Cancel after write sent | Response severed before commit ACK | `UNKNOWN`; reconcile by operation ID |
| Commit succeeds, response lost | Controlled fault proxy | No duplicate write when retrying same operation |
| Two writers at version=4 | Same order, racing CAS | Never both transition state |
| Flux 100 IDs, one error | One inner fails | Proper error policy and cancellation/partial-result behavior |
| Unbounded source | Use `take`, bounded buffers | Does not hold entire flux in RAM |
| Blocking call on event loop | Deliberately blocking adapter | Thread/latency test detects it; shift or use reactive driver |
| Cassandra async Future canceled | Request sent before cancel | Never assume backend rolled back |
| Neo4j transaction callback retry | Transient failover | No repeated external side effects |
| Outbox publisher retry | Event emitted twice | Consumer applies exactly one business effect |
| Gateway timeout before source timeout | Shorter outer deadline | Source does not run indefinitely past need |
| HTTP stream interrupted mid-way | Client receives partial items then closes | Resume/partial contract evidenced |
| High-concurrency load test | High concurrency, transient failures | No OOM, no retry storm, P95/P99 within SLO |

**Never** cite unit tests mocking `Mono.just(...)` as proof the real driver stopped server queries. Fault injection must occur in authorized environments; tests losing network right at commit are hard to classify without markers/operation ledgers, in which case record **INCONCLUSIVE** instead of arbitrarily marking PASS/FAIL.

## 19. Troubleshooting Runbook for Reactive Pipelines

When API timeout/cancellation rates spike suddenly:

1. **Confirm endpoint and contract:** is this an optional/cached read, authoritative read, or mandatory write?
2. **Locate the failing layer:** validation, auth, pool acquisition, connect, query execution, cursor fetch, mapping, or response serialization?
3. **Read the deadline tree:** how much time remains, where are per-attempt and total timeouts set, and do retries multiply duration?
4. **Inspect signals:** `onError`, empty `onComplete`, or `cancel`? Are there stray manual `subscribe()` calls outside lifecycle?
5. **For writes:** classify `APPLIED`, `PRECONDITION_FAILED`, or `UNKNOWN` from evidence; read back by `operationId`/version rather than guessing rollback.
6. **For caches:** enable fallback only per business contract; never let stale data or auth errors turn into fake 404s.
7. **Check in-flight/connection pools:** pending requests, queues, GC, blocking calls on event loops, or leaked sessions/cursors?
8. **Audit retries:** transient vs permanent, HTTP 429/`Retry-After`, attempt counts, and jitter; disable self-amplifying retry loops if needed.
9. **Verify consistency:** if MongoDB source committed while Redis/Cassandra/Neo4j projections lag, check watermarks/event versions instead of uncontrolled HTTP retries.
10. **Fix and re-verify:** reproduce via controlled integration/chaos tests, confirming cleanup, latency, data, and invariants—not merely zero exceptions.

A dashboard showing "cancellations up" does not prove more users canceled: Reactor `timeout` also cancels upstream. Inspect **operator placement and terminal reasons** to separate timeouts, client disconnects, `switchMap`, and shutdowns.

## 20. Capstone Exercise: Java Order API with Redis, MongoDB, and Projections

A Java/Spring WebFlux service uses:

- MongoDB as the **authoritative store** for `Order` and `OutboxEvent`.
- Redis caching `OrderStatus`, though reads may fall back to MongoDB if Redis fails.
- Cassandra storing event history for display; Neo4j storing customer–order relationships for recommendations.
- Endpoint `GET /orders/{orderId}` with an 800 ms total budget.
- Endpoint `POST /orders/{orderId}/confirm` taking `operationId` and `expectedVersion`, writing Order + Outbox in a MongoDB transaction when properly configured.
- An outbox worker updating Redis/Cassandra/Neo4j asynchronously. Clients may cancel, and proxies may drop responses after commit.

**Practice tasks:**

1. Trace `onNext`/`onComplete`/`onError`/`cancel` signals on the GET path for Redis hit, Redis timeout, MongoDB missing record, and client disconnect.
2. Design `Mono<OrderView>` with timeouts of 120 ms for Redis, 500 ms for MongoDB, and 800 ms total. Explain why fallback applies strictly to transient cache failures.
3. Write `onErrorMap` translating MongoDB transport errors into a stable source error code, preserving causes in logs without leaking secrets to the API.
4. Write a `StepVerifier.withVirtualTime` test for `Mono.never().timeout(300 ms)`; verify source receives cancel and downstream receives `TimeoutException`.
5. Experiment placing `retryWhen` before vs after `timeout`, calculate attempts and worst-case deadlines, and prevent infinite GET retries.
6. With 100 order IDs, use `flatMap(..., 4)` and design two contracts: "fail-fast whole request" vs "per-item outcomes"; contrast cancellation and result behavior.
7. Demonstrate how `onErrorResume(error -> Mono.empty())` at the end of the whole chain turns MongoDB errors into fake 404s.
8. Write a conditional MongoDB update by `tenantId + orderId + expectedVersion` and show how to maintain the `operationId`/outbox marker. Explain why `timeout` does not guarantee rollback.
9. When the POST response is lost after MongoDB commits, design `GET /operations/{operationId}` and read-back distinguishing `ALREADY_APPLIED` from `IDEMPOTENCY_CONFLICT`.
10. Design publisher/consumer updates to Redis, Cassandra, and Neo4j with `eventId`/version deduplication and watermarks; explain why `then()` provides no distributed transaction.
11. Try `switchMap` for Neo4j autocomplete and explain why it must not cancel payment side effects.
12. Propagate `traceId`/authorized tenant in Reactor `Context`, contrast with `ThreadLocal`, and never treat `Context` as authorization proof for unauthenticated input.
13. Build a test matrix covering gateway timeouts, cache outages, DB failovers, post-write cancels, event replays, partial streams, cleanup, and high concurrency.
14. Define metrics separating **user cancellations**, **deadline timeouts**, **unknown write outcomes**, and **source failures**.

### Reference Solutions

- **Read path:** cache is an optional optimization; MongoDB is authoritative. Classified Redis failures may trigger fallback, whereas MongoDB failures must surface via source-unavailable codes rather than not-found.
- **Deadlines:** enforce per-step and overall budgets; `timeout` cancels waiting on subscriptions without promising to halt network/server commands. On `Flux`, separate idle timeouts from total duration.
- **Error propagation:** scope `onErrorResume` by error class and **exact placement**; `doOnError` only observes; `onErrorMap` preserves cause; avoid `onErrorContinue` and defaults that hide critical failures.
- **Write commands:** conditional updates/transactions uphold invariants inside MongoDB; `operationId`/ledgers and outboxes guard against replays/unknown commits; never treat post-send cancel as rollback.
- **Multi-store:** Redis/Cassandra/Neo4j projections update via events with idempotency/reconciliation, never joining an ACID transaction just by sharing a Reactor chain.
- **Testing:** `StepVerifier` proves operator semantics; integration/fault-injection tests verify driver cancellation, resource cleanup, and actual server state.
- **Security:** obtain tenants from authentication and enforce them in every query/cache key; never leak raw payloads or driver traces to clients.

**Key takeaway:** a sound asynchronous pipeline is more than chained `flatMap` calls. You must **keep errors accurately typed, scope timeouts precisely, propagate cancellation deliberately, close resources, and never infer rollback just because the client stopped waiting**. On read paths, tie fallbacks and retries to source authority; on write paths, idempotency, per-store transactions, and `operationId` reconciliation protect state across timeouts and cancellations. A Reactor pipeline can carry signals across MongoDB, Redis, Cassandra, and Neo4j, yet **never creates distributed transactions or guarantees a server-side operation was aborted**.
