# Error Propagation, Recovery, and Conditional Retry Policies

## Learning Objectives

With **Spring Data Cassandra**, reactive data access typically returns Project Reactor's `Mono<T>` or `Flux<T>`. The advantage is coordinating asynchronous operations, streaming data, and managing consumption demand without blocking threads waiting on I/O in the traditional model.

However, **reactive does not automatically make Cassandra queries safe on failure**. Errors can arise from connections, timeouts, data converters, business rules, or consumer cancellations. When using `retryWhen(...)`, Reactor **re-subscribes to the data source**; for a Publisher that executes a query upon subscription, that can re-send CQL. Reading by primary key carries vastly different risks from incrementing a counter, inserting a new event, or running an LWT whose prior outcome is unknown.

This lesson belongs to the **Reactive Access** chapter of the `SPRING_DATA_CASSANDRA` module: accessing Apache Cassandra with entity mapping, repositories, `CassandraTemplate`, and CQL, plus query-driven table design, partition keys, consistency, paging, and distributed performance. The focus here is **semantically accurate error propagation, conditional recovery, and operation-specific retries**.

After this lesson, you will be able to:

- Understand the lifecycle of `onNext`, `onComplete`, and `onError` signals and how errors differ from `Mono.empty()`.
- Use `doOnError`, `onErrorMap`, `onErrorResume`, `switchIfEmpty`, and `retryWhen` according to their distinct responsibilities.
- Classify transient errors, permanent errors, business conflicts, and **indeterminate outcomes**.
- Configure bounded retries, filters, exponential backoff, jitter, timeouts, and total deadlines.
- Avoid duplicating side effects when re-subscribing to a Cassandra write Publisher, especially counters and LWTs.
- Build recovery flows based on fresh reads when an LWT returns a deterministic conflict.
- Integrate `ReactiveCassandraRepository`, `ReactiveCassandraTemplate`, CQL gateways, and WebFlux REST endpoints cleanly.
- Monitor, test with `StepVerifier`, and manage concurrency, paging, cancellation, and load.

## 1. How does a reactive query return results?

In Reactor, `Mono<T>` represents a result of **0 or 1 element**, while `Flux<T>` can emit **0 to many elements**.

```text
Mono<T> succeeds with a value:
  onNext(value) -> onComplete

Mono<T> has no value:
  onComplete

Mono<T> fails:
  onError(exception)

Flux<T>:
  onNext(a) -> onNext(b) -> ... -> onComplete
                                or onError
```

`onError` is a **terminal signal** for the active subscription. Once `onError` is emitted, a Reactive Streams-compliant Publisher must not emit further `onNext` or `onComplete` signals on that subscription.

Cases to distinguish:

| Scenario | Appropriate signal | Necessarily a Cassandra failure? |
| --- | --- | --- |
| Lookup by ID finds entity | `onNext(entity)` then `onComplete` | No. |
| No matching row | `onComplete` without `onNext` | No, depends on query contract. |
| Server timeout | `onError(timeoutException)` | May relate to Cassandra cluster or network. |
| Entity mapping fails to convert value | `onError(mappingException)` | Application/data error; not necessarily transient. |
| Two competing LWTs, one returns `[applied]=false` | **Conditional operation result**, not `onError` by default | Usually a logical conflict to handle. |
| Client closes HTTP connection | Subscription may cancel | Cancellation does not mean Cassandra rolled back. |

### Errors differ from "not found"

With a repository:

```java
Mono<Device> found = repository.findById(deviceId);
```

Typically, a missing ID produces `Mono.empty()`, whereas a Cassandra read failure arrives via `onError`. If you casually convert every error into `Mono.empty()`, the HTTP layer may return `404 Not Found` even while the cluster is unreachable.

**Never equate "no data" with "could not read data."** Those two states call for completely different actions.

## 2. Running example: reading device state by key

Suppose an IoT service reads a device's state. In an illustrative single-tenant setup, the table might be:

```sql
CREATE TABLE device_state_by_id (
    device_id uuid PRIMARY KEY,
    status text,
    last_seen timestamp,
    firmware_version text
);
```

CQL for the read path:

```sql
SELECT device_id, status, last_seen, firmware_version
FROM device_state_by_id
WHERE device_id = 11111111-1111-4111-8111-111111111111;
```

This read path supplies the **full partition key**—a prerequisite for predictable Cassandra query costs. Retrying a flawed query, multi-partition scan, or `ALLOW FILTERING` query **does not** make it a good design.

Basic entity:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_state_by_id")
public class Device {
    @PrimaryKey("device_id")
    private UUID id;

    @Column("status")
    private String status;

    @Column("last_seen")
    private Instant lastSeen;

    @Column("firmware_version")
    private String firmwareVersion;

    // Add constructors, getters/setters per project conventions.
}
```

Reactive repository:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface DeviceRepository
        extends ReactiveCassandraRepository<Device, UUID> {
}
```

Java examples in this lesson use **Java 17+, Project Reactor, and Spring Data Cassandra with reactive repository support**. Verify exact package names, driver options, and behaviors against your deployed Spring Boot/Spring Data version.

### Multi-tenant systems need matching keys

If an application serves multiple tenants, `device_id` alone is often insufficient. Design a composite primary key combining `tenant_id` and `device_id`, or an identification scheme enforcing equivalent isolation. Permission checks must execute in the request path; retries and fallbacks must never alter tenant/query scope or accidentally serve another tenant's cache.

## 3. Reactive repositories do not auto-retry or self-heal errors

A typical method:

```java
public Mono<Device> getDevice(UUID id) {
    return repository.findById(id);
}
```

The code above **does not define**:

- The request deadline.
- Whether to retry on read timeout.
- What to do when Cassandra is unavailable.
- Whether a cache fallback is allowed during degradation.
- Whether to return `404` when ID is absent or `503` on read failure.
- Correlation ID logging/tracing.

Not every problem should be solved with a blanket `retryWhen`. Place policy at the service/gateway layer that understands **the CQL operation type and business semantics**.

### Separating layer responsibilities

```mermaid
flowchart TD
    A["WebFlux controller"] --> B["Service: business contract"]
    B --> C["ReactiveCassandraRepository / ReactiveCassandraTemplate"]
    C --> D["Java Driver async/reactive access"]
    D --> E["Apache Cassandra replicas"]
    E --> D
    D --> C
    C --> B
    B --> F{"Error occurred?"}
    F -- "No" --> G["Return data / result"]
    F -- "Yes" --> H["Classify and select policy"]
    H --> I["Propagate / Recover / Retry"]
```

In practice, the framework **translates driver exceptions into Spring exception hierarchies**. Therefore, the exception class seen at the service layer may differ from the raw driver exception; test the real execution path instead of assuming everything arrives as a single Java `TimeoutException`.

## 4. doOnError: observation, not swallowing errors

The `doOnError` operator performs a side effect (such as logging or metrics) when an error occurs, **without replacing the error signal with a success value**:

```java
return repository.findById(id)
        .doOnError(ex ->
                log.warn("Cassandra read failed for deviceId={}", id, ex));
```

This helps record failures close to data access. However:

- Never log raw query vectors, access tokens, passwords, or sensitive payloads.
- Avoid duplicate logging at every layer that floods logs for a single request.
- In reactive flows, context can cross threads; tracing must not rely solely on plain `ThreadLocal`.
- Never invoke a blocking service or blocking I/O directly inside a callback on the event loop.
- `doOnError` does not convert errors into results; downstream subscribers still receive the error.

### doOnError must not hold critical business logic

```java
// Dangerous:
source.doOnError(ex -> chargeCreditCardAgain());
```

This callback is meant only for observational side effects; it may run again if the stream is re-subscribed and offers no transactional protection for side effects. Reconciliation, payments, or record creation must be modeled explicitly as idempotent Publishers with proper state management.

## 5. onErrorMap: translating technical errors into domain errors

A service layer may want to hide driver internals from controllers and expose meaningful domain errors:

```java
return repository.findById(id)
        .onErrorMap(
                org.springframework.dao.DataAccessException.class,
                error -> new DeviceStorageException(
                        "Cannot read device state", error));
```

Here `DeviceStorageException` is an **application-defined** exception retaining the original `cause` for investigation.

### Why preserve the underlying cause?

If you only throw:

```java
throw new RuntimeException("Read failed");
```

details of read timeouts, unavailable nodes, invalid queries, and stack traces are lost. Retry classifiers and telemetry can no longer distinguish root causes.

A simple domain exception class:

```java
public final class DeviceStorageException extends RuntimeException {
    public DeviceStorageException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

**Operator order matters:** if you map every Cassandra exception into a single wrapper before checking retries, `retryWhen.filter(...)` may no longer see the original exception type. **Classify first** or build a classifier that carefully inspects the cause chain instead of matching error message substrings.

## 6. onErrorResume: conditional recovery

`onErrorResume` lets you replace an error branch with **another Publisher**, such as an authorized cache lookup:

```java
return repository.findById(id)
        .onErrorResume(
                this::isTransientReadFailure,
                error -> cachedDeviceReader.read(id));
```

Here `cachedDeviceReader.read(id)` is a **hypothetical application API**, not a built-in Spring Data Cassandra class. This fallback is appropriate only if:

1. The read path **permits stale data**.
2. The cache is properly partitioned by tenant and access permissions.
3. Only errors classified as transient trigger the fallback.
4. The client response indicates data freshness if required by the business.
5. A cache miss is never mistaken for "row does not exist in Cassandra" during an infrastructure outage.

### Never mask all errors with default data

```java
// Wrong in most domains:
return repository.findById(id)
        .onErrorReturn(new Device());
```

A default object lacks valid keys, status, and metadata. Controllers return HTTP 200 and users trust fake data while Cassandra is failing.

Similarly:

```java
// Easily masks storage failures as "not found":
return repository.findById(id)
        .onErrorResume(error -> Mono.empty());
```

If the controller uses `switchIfEmpty(...)` to return `404`, the code above turns outages into not-found responses. Fallbacks must rest on **explicit contracts**, not a desire to "always return 200."

## 7. switchIfEmpty: handling missing rows without masking network errors

An ID lookup can be written as:

```java
public Mono<Device> getDevice(UUID id) {
    return repository.findById(id)
            .switchIfEmpty(Mono.error(
                    new DeviceNotFoundException(id)));
}
```

Here `DeviceNotFoundException` is application-defined. This pipeline:

- If the repository emits a `Device`: forwards the value and completes.
- If the repository emits `Mono.empty()`: emits not-found per service contract.
- If the repository emits a Cassandra error: **preserves the error** instead of converting it to not-found.

### Example HTTP mapping

At the WebFlux layer, a policy might map:

| Service outcome | Typical HTTP status | Notes |
| --- | --- | --- |
| `Device` returned | `200 OK` | Return only authorized fields. |
| ID absent after successful read | `404 Not Found` | Not an outage. |
| Invalid query due to code/schema bug | `500` or appropriate internal error | Fix implementation; do not retry. |
| Cassandra temporarily unavailable | `503 Service Unavailable` per contract | May include `Retry-After` if defined by policy. |
| Server-side deadline exceeded | `504` or gateway-appropriate status | Never infer a write did not occur. |
| LWT conflict after retry limit | `409 Conflict` may fit | Keep distinct from timeouts and network errors. |

No single HTTP mapping table is mandatory for every system. What matters is **preserving error semantics so clients can act correctly**.

## 8. retryWhen: re-subscribing can re-execute CQL

In Reactor, `retryWhen(...)` defines a **resubscription** strategy when the source emits a matching `onError`. For **cold/deferred** Cassandra Publishers, a new subscription can re-run the query.

```text
subscribe #1
    |
    +-- SELECT WHERE device_id = ? --> timeout
    |
retryWhen decides to retry
    |
subscribe #2
    |
    +-- SELECT WHERE device_id = ? --> success
```

From the caller's perspective, `Mono<Device>` emits **one Device in the end**, yet Cassandra received **multiple requests**.

### An important distinction

```java
Mono<Device> source = repository.findById(id);
return source.retryWhen(retryPolicy);
```

This retries **subscribing to the source Publisher** on failure—not "re-rendering the response" in WebFlux.

To ensure each retry rebuilds the read operation and related setup cleanly:

```java
return Mono.defer(() -> repository.findById(id))
        .retryWhen(retryPolicy);
```

`Mono.defer(...)` recreates the Publisher on each subscription. However, **defer alone does not make a write safe to retry**; it only controls when the source is constructed.

### Cold Publishers vs. cached/hot Publishers

If using `cache()`:

```java
Mono<Device> cached = repository.findById(id).cache();
```

Reactor may share the cached value or error across subscribers depending on the `cache()` overload/TTL. In that case, **you cannot assume every subscription triggers a new query**. Caching also risks returning stale or cross-tenant data if scoped improperly.

In this lesson, "retrying re-executes CQL" refers to **cold reactive query sources that re-run upon resubscription**. Understand your actual Publisher lifecycle rather than applying one assumption across every operator and custom gateway.

## 9. Classify errors before retrying

A sound classifier considers **operation type** and **error semantics**, not just exception class names.

| Scenario | Keyed read (`SELECT`) | Value/conditional/counter write |
| --- | --- | --- |
| Temporary connection drop | Can retry with bounds. | Must verify idempotence/outcome first. |
| Read timeout | Can retry if deadline permits. | N/A (read-specific failure). |
| Write timeout / unknown outcome | N/A for reads. | **Do not retry by default**, because prior write may have applied. |
| Unavailable due to missing replicas | Retry cautiously only if real recovery makes sense. | Never silently downgrade CL or loop endlessly. |
| Query syntax / invalid CQL | Do not retry. | Do not retry. |
| Mapping / converter exception | Do not retry while data/code remains broken. | Do not retry. |
| Permission / authentication error | Do not retry under transient policy. | Do not retry. |
| LWT `[applied]=false` | Not a read error. | Can **re-read and recompute**, not replay the stale write verbatim. |
| Out of stock / business rule failed | Business outcome. | Never retry to force success. |
| Reactor-layer timeout | May reflect an app-imposed deadline. | Does not prove the server cancelled the write. |

### Spring and driver exceptions

Depending on the call path, you may see:

- `org.springframework.dao.TransientDataAccessException` subclasses after Spring exception translation.
- Specific Cassandra Java Driver exceptions for read timeout, write timeout, unavailable, and request timeout.
- `java.util.concurrent.TimeoutException` when a Reactor `timeout(...)` operator terminates the subscription.
- Service-defined business exceptions such as `VersionConflictException`.

**Never assume every Cassandra error inherits from Spring's transient exception hierarchy.** Inspect real exception/cause chains on your driver version and define exactly which failures are recoverable via retry.

## 10. A safer retry policy for SELECT

The pattern below applies to **keyed read queries**. It allows up to **two extra attempts** after the initial call, with exponential backoff, a backoff ceiling, jitter, and selective error filtering.

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeoutException;

import org.springframework.dao.TransientDataAccessException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<Device> findDeviceWithReadRetry(UUID id) {
    return Mono.defer(() -> repository.findById(id))
            .timeout(Duration.ofSeconds(2))
            .retryWhen(
                    Retry.backoff(2, Duration.ofMillis(80))
                            .maxBackoff(Duration.ofMillis(350))
                            .jitter(0.5)
                            .filter(this::isRetryableReadFailure)
                            .doBeforeRetry(signal ->
                                    metrics.recordReadRetry(
                                            signal.totalRetries() + 1)))
            .switchIfEmpty(Mono.error(
                    new DeviceNotFoundException(id)));
}

private boolean isRetryableReadFailure(Throwable error) {
    return error instanceof TransientDataAccessException
            || error instanceof TimeoutException;
}
```

In this snippet:

- `repository`, `metrics`, and `DeviceNotFoundException` belong to the illustrative application.
- `Mono.defer(...)` creates a fresh query on each subscription.
- `timeout(2s)` bounds **each attempt** before `retryWhen` decides whether to retry.
- `Retry.backoff(2, ...)` permits at most **2 retries**, i.e., up to 3 total attempts.
- `filter(...)` restricts which errors are retried.
- `doBeforeRetry(...)` only records telemetry, never sending CQL manually.
- `switchIfEmpty(...)` distinguishes post-read not-found from Cassandra errors.

**This policy is an illustrative template**, not a blanket recommendation to retry every `TransientDataAccessException`. Production needs subtype classification, driver-cause checks, and alignment with SLAs and query costs.

### Do not set per-attempt timeouts while forgetting the total deadline

Suppose each attempt allows 2 seconds, with 2 retries and backoff. Total elapsed time can exceed **6 seconds plus wait time**, even though the HTTP request only has a 3-second budget.

Cap the overall pipeline deadline as well:

```java
return Mono.defer(() -> repository.findById(id))
        .timeout(Duration.ofSeconds(2))
        .retryWhen(readRetryPolicy)
        .timeout(Duration.ofSeconds(3));
```

The outer timeout bounds the **entire pipeline** (including retries and backoff). Still, it cancels the subscription with `TimeoutException`—**it does not prove an in-flight server query was rolled back**.

To prevent HTTP clients, application code, and the driver from stacking unintended retries, design a unified retry budget with one clear owner.

## 11. Backoff, jitter, and load limits

Immediate retries while a cluster is degraded can trigger a **retry storm**:

```text
1,000 read requests
    ↓ timeout
1,000 immediate retries
    ↓ timeout
1,000 more retries
    ↓ cluster gets even more overloaded
```

**Exponential backoff** increases wait time between attempts, while **jitter** spreads retry timings across clients. Together they reduce synchronized spikes, yet cannot fix:

- Oversized or hot partitions.
- Bad key designs or tombstone-heavy reads.
- Sustained loss of replicas.
- Broken data converters.
- Non-idempotent writes.

When error rates climb, combine **admission control, rate limits, circuit breakers, bulkheads, and monitoring**—do not simply crank up retry counts.

### Settings to review

| Parameter | Question to answer |
| --- | --- |
| Max retries | At most how many times can one request hit Cassandra? |
| Initial backoff | Does it ease burst pressure during degradation? |
| Max backoff | Does it stay within SLAs and user patience? |
| Jitter | Does it desynchronize concurrent retrying clients? |
| Retry filter | Are only transient errors on **appropriate operations** retried? |
| Total deadline | Does it cover all attempts plus backoff delays? |
| Per-key fairness | Can one hot tenant or partition starve all resources? |
| Observability | Can you see attempt count, timeout type, and final outcome? |

Never use `Retry.indefinitely()` for Cassandra queries on a request path: during prolonged cluster incidents, requests hold resources indefinitely without ever producing useful responses.

## 12. Retrying writes: the first question is idempotence

A dangerous mistake is copying a `SELECT` retry policy onto every repository method:

```java
// Risky: applying one generic retry policy to all writes.
return repository.save(entity)
        .retryWhen(readRetryPolicy);
```

**Before retrying a write, know the exact CQL and the effect of repeating it.** An `UPDATE` assigning a fixed value behaves differently from an `INSERT` generating a new ID, an `UPDATE` modifying TTL/timestamps, a counter increment, or a conditional write.

| Operation type | Risk on re-submission | Approach |
| --- | --- | --- |
| Keyed `SELECT` | Extra read load; data may shift between attempts. | Bounded transient retries are reasonable. |
| Write with same key, values, and controlled timestamps | Relatively safe **if** free of side effects and concurrent-writer conflicts. | Analyze CQL, LWW/TTL, and idempotence before allowing retries. |
| `INSERT` generating a random UUID per attempt | Can create multiple distinct rows. | Generate stable ID outside retry loop; design dedup if needed. |
| Counter `SET views = views + 1` | Can double-increment if the first attempt succeeded. | Never blindly retry; use operation IDs and reconciliation/alternatives. |
| LWT `IF version = ?` | Timeout does not prove condition failed. | Separate deterministic conflicts from unknown outcomes. |
| Multi-system payment/order creation | Can repeat side effects or leave partial writes. | Idempotent workflows, outbox, and reconciliation. |

### Why having the same key isn't always enough

Suppose a client writes `status = 'PAID'` and times out. Meanwhile, another service transitions the order to `REFUNDED`. If the first client retries `PAID` with a **newer** write timestamp, LWW overwrites the refund state even though the Java input stayed identical.

Therefore, never conclude from "the request sends the exact same UUID and status" that retrying is safe for **business ordering**. Technical idempotency must be evaluated alongside timestamps, TTLs, concurrent writes, and side effects.

## 13. Counters: the clearest example of unsafe retries

A daily counter table:

```sql
CREATE TABLE page_views_by_day (
    page_id uuid,
    view_day date,
    views counter,
    PRIMARY KEY ((page_id), view_day)
);
```

Increment statement:

```sql
UPDATE page_views_by_day
SET views = views + 1
WHERE page_id = 11111111-1111-4111-8111-111111111111
  AND view_day = '2026-11-25';
```

If the first increment succeeds on Cassandra while the response is lost:

```text
Initial views=20

Attempt #1:
  Cassandra actually adds +1 -> views=21
  Response lost -> application sees timeout

retryWhen re-subscribes to source:
Attempt #2:
  Cassandra adds +1 again -> views=22

One page view produced two increments.
```

Because counters are **non-idempotent**, never write:

```java
// WRONG: automatically retrying counter increments on error.
return counterGateway.increment(pageId, day)
        .retryWhen(Retry.backoff(3, Duration.ofMillis(100)));
```

Setting `setIdempotent(false)` on the driver statement informs the driver's internal retry policy, yet **does not stop** application-level `retryWhen` or HTTP clients from re-sending the request.

### Illustrative async counter gateway

With Java Driver 4.x, adapt `CompletionStage` from `CqlSession.executeAsync(...)` into Reactor:

```java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import reactor.core.publisher.Mono;

public final class AsyncCounterGateway {

    private final CqlSession session;
    private final PreparedStatement increment;

    public AsyncCounterGateway(CqlSession session) {
        this.session = session;
        this.increment = session.prepare("""
            UPDATE page_views_by_day
            SET views = views + 1
            WHERE page_id = ?
              AND view_day = ?
            """);
    }

    public Mono<Void> increment(UUID pageId, LocalDate day) {
        return Mono.defer(() -> {
            BoundStatement statement = increment
                    .bind(pageId, day)
                    .setIdempotent(false);

            return Mono.fromCompletionStage(
                    session.executeAsync(statement)).then();
        });
    }
}
```

This is an **illustrative gateway**, not guidance to use counters when strict exactness is needed. `executeAsync(...)` does not block waiting for completion like synchronous `execute(...)`. `Mono.defer(...)` defers calling the driver until subscription. If anything re-subscribes to `increment(...)`, the CQL **can execute again**; your design must prevent execution outside allowed policy.

### Never turn errors into success with onErrorComplete

```java
// Wrong if the API must accurately confirm the view was recorded:
return counterGateway.increment(pageId, day)
        .onErrorComplete();
```

This makes the controller report success even when the request timed out. If analytics tolerates dropping some events, document and measure that loss policy explicitly instead of masking errors to avoid error responses.

## 14. LWT: deterministic conflicts vs. network errors

Another use case is updating inventory with a **lightweight transaction (LWT)**:

```sql
CREATE TABLE stock_by_sku (
    sku text PRIMARY KEY,
    remaining int,
    version bigint
);
```

A request reads `remaining=5, version=10` and wants to reserve two units:

```sql
UPDATE stock_by_sku
SET remaining = 3,
    version = 11
WHERE sku = 'SKU-001'
IF version = 10;
```

The LWT result includes **`[applied]`**:

- `true`: the conditional update succeeded.
- `false`: the condition failed, typically because another writer changed state.
- **Timeout**: the client does not know whether the LWT applied.

Returning `[applied]=false` is fundamentally a **data outcome**, not an `onError` by default. The service layer can translate it into a domain exception **to trigger a conflict-specific retry loop**, but must never map timeouts into that same exception class.

### Never retry the stale SET against the new version

```text
Initial state:
  remaining=5, version=10

Request A reserves 2:
  CAS succeeds -> remaining=3, version=11

Request B wants to reserve 3:
  read (5,10), computed SET remaining=2
  IF version=10 -> applied=false

CORRECT retry:
  re-read (3,11)
  recompute 3-3=0
  SET remaining=0, version=12 IF version=11

WRONG retry:
  keep old SET remaining=2
  only change IF version=11
```

The loop must **re-read, recompute, and retry**, not blindly "retry the same Publisher" after business state changed.

## 15. Reactive CAS: retry only on deterministic conflicts

Suppose we have a gateway interface:

```java
import reactor.core.publisher.Mono;

public record StockSnapshot(int remaining, long version) {}

public interface ReactiveStockGateway {
    Mono<StockSnapshot> read(String sku);

    // true: LWT applied; false: IF condition did not match.
    // Exception/timeout: let onError propagate; DO NOT convert to false.
    Mono<Boolean> compareAndSet(
            String sku,
            int nextRemaining,
            long nextVersion,
            long expectedVersion);
}
```

With that contract, the service can be written as:

```java
import java.time.Duration;

import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<ReservationResult> reserve(String sku, int quantity) {
    if (quantity <= 0) {
        return Mono.error(
                new IllegalArgumentException("quantity must be positive"));
    }

    return Mono.defer(() -> gateway.read(sku)
            .switchIfEmpty(
                    Mono.error(new StockNotFoundException(sku)))
            .flatMap(current -> {
                if (current.remaining() < quantity) {
                    return Mono.just(ReservationResult.OUT_OF_STOCK);
                }

                int next = Math.subtractExact(
                        current.remaining(), quantity);
                long version = Math.addExact(current.version(), 1L);

                return gateway.compareAndSet(
                        sku, next, version, current.version())
                    .flatMap(applied -> {
                        if (applied) {
                            return Mono.just(ReservationResult.RESERVED);
                        }
                        return Mono.error(new VersionConflictException());
                    });
            }))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(25))
                    .maxBackoff(Duration.ofMillis(150))
                    .filter(error ->
                            error instanceof VersionConflictException)
                    .onRetryExhaustedThrow((spec, signal) ->
                            new ConflictBudgetExhaustedException()))
            .onErrorResume(
                    ConflictBudgetExhaustedException.class,
                    error -> Mono.just(
                            ReservationResult.CONFLICT_RETRY_EXHAUSTED));
}
```

Here `gateway`, `ReservationResult`, `StockNotFoundException`, `VersionConflictException`, and `ConflictBudgetExhaustedException` are domain types to define in your project. The snippet focuses on the **service algorithm**, not a standalone Java class with full imports and dependencies.

### Why this loop handles conflicts cleanly

1. `Mono.defer(...)` wraps **both the read and the calculation**, so every conflict retry re-invokes `gateway.read(sku)`.
2. Each attempt re-checks `remaining >= quantity`.
3. `nextRemaining` and `nextVersion` are computed from **that attempt's** snapshot.
4. `compareAndSet(...)` emits `false` only when LWT explicitly reports the condition was not met.
5. `retryWhen.filter(...)` retries **only** `VersionConflictException`, never timeouts or infrastructure errors.
6. When retries are exhausted, the error converts into an explicit conflict outcome per policy.

`Retry.backoff(2, ...)` means **two extra retries after the initial attempt**, not two attempts total.

### Why not retry LWT timeouts?

An LWT may have applied in Cassandra while the response was lost. If the gateway emits `onError(timeout)`, the service **cannot know for certain** whether the command committed. Even reading back an incremented version does not prove this request performed that write when other writers exist.

Retrying the same reservation intent without an **operation ID / idempotency protocol** can deduct stock twice. Therefore, this policy **intentionally avoids retrying timeouts**, surfacing them to the unknown-outcome layer.

### Gateway adapting AsyncResultSet.wasApplied()

Java Driver 4.x provides an async API. A gateway method can look like:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import reactor.core.publisher.Mono;

public Mono<Boolean> compareAndSet(
        String sku,
        int nextRemaining,
        long nextVersion,
        long expectedVersion) {

    return Mono.defer(() -> {
        BoundStatement bound = conditionalUpdate.bind(
                nextRemaining, nextVersion, sku, expectedVersion)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

        return Mono.fromCompletionStage(session.executeAsync(bound))
                .map(AsyncResultSet::wasApplied);
    });
}
```

This is an **illustrative method inside a gateway** holding `session` and the `conditionalUpdate` prepared statement:

```sql
UPDATE stock_by_sku
SET remaining = ?, version = ?
WHERE sku = ?
IF version = ?;
```

`wasApplied()` is preserved as `Boolean`; exceptions flow through `onError`. `LOCAL_QUORUM + LOCAL_SERIAL` is an **illustrative setting for local-DC scope**. When coordinating across multiple DCs, verify serial consistency and routing policy rather than assuming two local quorums yield global serializability.

## 16. Idempotency does not emerge automatically from reactive or LWT

Suppose an API looks like:

```text
POST /reservations
Idempotency-Key: 7b7e2a48-3f9a-4fea-8c28-a7d5bd72990f

Body:
{
  "sku": "SKU-001",
  "quantity": 2
}
```

If a reservation times out after applying, the client or API gateway may resend the identical request. To avoid reserving twice, the system must track a **stable operation ID**, execution state/log, and outcome verification.

Storing only `last_operation_id` on the stock row is insufficient, because another operation can overwrite that field before the stale request retries. Writing the operation ID to another table via LWT and updating a stock counter in a separate partition is also insufficient: two operations do not create a cross-partition ACID transaction.

### Decisions to make

- Is the operation ID generated by the client or service, and how is it preserved across retries?
- If a request reuses an ID with a different payload, should it be rejected or what should be returned?
- How long are result records retained, is there a TTL, and what happens upon expiration?
- Are `PENDING/APPLIED/FAILED/UNKNOWN` states tracked for reconciliation?
- If the app crashes between two write steps, which worker completes or compensates?
- Do external side effects (emails, payments, queues) have their own idempotency?

**A reactive pipeline is an I/O execution model, not an exactly-once protocol.**

## 17. Where does recovery belong in the operator chain?

Operator order changes the scope of retries and fallbacks.

### Recovery before retry

```java
return repository.findById(id)
        .onErrorResume(error -> cachedDeviceReader.read(id))
        .retryWhen(readRetryPolicy);
```

Here, Cassandra errors **already handled by the fallback** never reach `retryWhen`. Conversely, if the fallback cache throws a matching error, the whole branch gets retried in unintended ways.

### Retry before recovery

```java
return Mono.defer(() -> repository.findById(id))
        .retryWhen(readRetryPolicy)
        .onErrorResume(
                this::isTransientReadFailure,
                error -> cachedDeviceReader.read(id));
```

Here, policy tries **retrying Cassandra first**, then falls back to cache if an eligible failure persists. Note: once `Retry` exhausts its budget, Reactor may emit a **retry-exhausted wrapper exception containing the cause**, so post-retry classifiers must unwrap or inspect causes according to your Reactor version.

### Never put onErrorReturn before classification

```java
// Unsuitable for APIs requiring accurate data:
return repository.findById(id)
        .onErrorReturn(defaultDevice)
        .retryWhen(readRetryPolicy);
```

Once the error is replaced by a value, `retryWhen` sees no `onError` signal to trigger on. The caller receives `defaultDevice` with HTTP 200, hiding the entire outage.

**Principle:** follow the order **observe -> classify -> bounded retry (if safe) -> fallback (if permitted) -> domain/HTTP mapping**, rather than chaining operators arbitrarily and hoping all cases work out.

## 18. Cancellation and timeouts do not guarantee server cancellation

In WebFlux, a client may stop listening or the server may emit a `timeout`:

```text
HTTP request arrives
      |
      v
subscribe to reactive Cassandra Publisher
      |
      +--> CQL sent to coordinator
      |
      +--> Client closes connection / subscription cancels
      |
      +--> Cassandra may still finish the received operation
```

Cancelling the subscription can release client-side resources depending on the driver and operators, yet **cancellation cannot be treated as rolling back the CQL request**.

### A rare but severe bug

```java
// Dangerous if deducting stock or charging payments:
return gateway.writeReservation(request)
        .timeout(Duration.ofSeconds(1))
        .retryWhen(Retry.max(3));
```

A Reactor timeout **does not mean the first write never ran**. Re-subscribing can send the write again. Even if the method is named `writeReservation`, inspect the real CQL: is it a regular write, LWT, counter increment, or multi-table workflow?

### Client retries at the HTTP layer

Even if the service omits `retryWhen`, a reverse proxy, SDK, or mobile app can still resend the HTTP POST. Thus, **omitting Reactor retries** is only half the safety story; endpoint idempotency must cover the entire path whenever side effects must not repeat.

## 19. Flux streams, backpressure, and paging

Reactive Spring Data Cassandra returns `Flux<T>` for multi-row reads:

```java
Flux<Device> devices = repository.findAll();
```

That statement reveals neither whether a partition key is present nor any business bound on total results. On a table with millions of rows, the stream can run long and trigger many fetches.

### Backpressure is not LIMIT

```java
return repository.findAll()
        .limitRate(128);
```

`limitRate(128)` shapes **item demand** between Reactor operators; it is not CQL `LIMIT 128` and **does not guarantee the server reads at most 128 rows**.

To bound results:

- Design tables with proper **partition keys and clustering order**.
- Issue queries with valid `WHERE` clauses and `LIMIT`.
- Use paging/cursors supported by Spring Data Cassandra and the driver.
- Cap concurrency, row counts, and processing deadlines.

### Is take() enough?

```java
return someQueryFlux.take(100);
```

`take(100)` terminates after 100 emitted items, yet **does not replace** server-side CQL limits or a query-driven schema. It cancels upstream after 100 items, while prior fetches or buffering depend on the driver and operators.

### Retrying a Flux mid-stream can duplicate data

```text
Subscription #1:
  onNext(A), onNext(B), onNext(C)
  onError(timeout)

retryWhen -> Subscription #2:
  onNext(A), onNext(B), onNext(C), onNext(D), ...
```

Consumers can see `A, B, C` **twice** if you retry a `Flux` from the start without cursor, checkpoint, or deduplication logic. That differs from a single-item `Mono` `SELECT`.

Accordingly, for exports/ETL:

1. Identify a stable key and read order.
2. Persist checkpoints or paging state when needed, keeping query context fixed.
3. Make downstream idempotent by record ID, since items may replay.
4. Bound rows per run.
5. Distinguish a mid-page failure from a full-query failure.

`retryWhen` over an **entire `Flux`** is not an automatic resume-from-last-item mechanism.

## 20. flatMap concurrency and controlling Cassandra load

Reactive makes launching concurrent async operations easy, which does not mean sending unbounded requests:

```java
return Flux.fromIterable(deviceIds)
        .flatMap(id -> repository.findById(id));
```

Under heavy load, default `flatMap` concurrency/prefetch can violate SLAs or overload the cluster. Set explicit bounds:

```java
return Flux.fromIterable(deviceIds)
        .flatMap(
                id -> findDeviceWithReadRetry(id),
                16);
```

`16` is an **illustrative value**. Measure throughput, p95/p99 latency, timeouts, and partition key distribution. If many IDs hit the same hot partition, even concurrency `16` can overload replicas.

### flatMap and ordering

- `flatMap` allows requests to finish out of input order.
- `concatMap` serializes in source order and reduces concurrency, increasing total duration.
- `flatMapSequential` preserves output order while executing concurrently, trading off buffering memory.

Pick operators for **business correctness**. Never treat near-simultaneous completion as proof that Cassandra provides ordered cross-partition transactions.

### Do not block the event loop

```java
// Never use on normal reactive request paths:
Device device = repository.findById(id).block();
```

Calling `block()` stalls the processing thread and defeats non-blocking execution. Likewise, never switch to synchronous `CqlSession.execute(...)` inside a pipeline `map(...)` without proper scheduler isolation.

When integrating an unavoidable blocking API, isolate it on a bounded elastic scheduler with capped concurrency and account for the cost; prefer Spring Data and driver reactive/async APIs whenever possible.

## 21. Separating technical errors from business errors

When designing services, application-defined exceptions prevent "catch everything and retry":

```java
public final class DeviceNotFoundException extends RuntimeException {
    public DeviceNotFoundException(Object id) {
        super("Device not found: " + id);
    }
}

public final class VersionConflictException extends RuntimeException {
    public VersionConflictException() {
        super("Version condition was not applied");
    }
}

public final class ConflictBudgetExhaustedException
        extends RuntimeException {
    public ConflictBudgetExhaustedException() {
        super("Too many concurrent updates");
    }
}
```

These three error types drive three distinct decisions:

- **Not found:** query succeeded with no ID; never retry searching for a non-existent row.
- **Version conflict:** LWT returned not-applied; re-read and recompute per business rules.
- **Conflict budget exhausted:** too much contention; return a clear status instead of spinning forever.

Never lump timeouts, auth failures, or invalid CQL into `VersionConflictException` just to reuse a convenient conflict retry loop.

### Error handling by layer

| Layer | Should do | Should not do |
| --- | --- | --- |
| Cassandra gateway | Preserve exceptions/causes; map Row/CQL and LWT outcomes. | Swallow all errors into `Mono.empty()`. |
| Service | Classify by operation, apply conditional retries/fallbacks, enforce business rules. | Retry every write just because the exception is a timeout. |
| WebFlux controller/advice | Translate domain results/errors into clear HTTP statuses. | Silently turn infrastructure failures into 404 or 200. |
| Monitoring | Record attempts, latency, outcomes, and correlation IDs. | Log sensitive payloads or inflate errors via duplicate logs. |

## 22. Production observability for errors and retries

Without metrics, an endpoint can "succeed" after two retries while generating 3x load on Cassandra and inflating p99 latency.

Measure:

| Metric | Meaning |
| --- | --- |
| Attempts/operation | Total queries actually sent per logical request. |
| Retry attempts by cause | How many came from timeouts, unavailable nodes, transient resources, or conflicts? |
| Retry success rate | How many requests recovered after retrying? |
| Retry-exhausted rate | How many requests exhausted their budget without recovering? |
| Read/write p50, p95, p99 | Are retries inflating tail latency? |
| Cassandra timeouts/errors by CL | Which CL, datacenter, and nodes are involved? |
| LWT `applied=false` ratio | Business contention rate; keep separate from infrastructure errors. |
| Unknown-outcome writes | How many writes ended indeterminate after timeouts? |
| Cancelled subscriptions | How often clients closed or deadlines cancelled requests? |
| Fallback/cache hits and staleness | Is stale data masking an underlying incident? |
| Active requests/concurrency | Are threads, pools, or the cluster saturating? |

### Tracing an operation

```text
requestId=R123
tenant=T7
operation=read-device
partitionKeyHash=...

attempt=1
result=read-timeout
elapsed=550ms

attempt=2
result=success
elapsed=120ms

final=success
retryCount=1
```

Log entries are illustrative. Use **correlation IDs and safe key hashes/identifiers** rather than raw sensitive payloads. Fields like tenant ID or device ID may also require restricted log access.

### Reactor Context

In reactive pipelines, context like request IDs should propagate via `Reactor Context` instead of relying on `ThreadLocal` across scheduler callbacks. Exact MDC/tracing integration depends on your observability stack; verify trace propagation across retries, fallbacks, paging, and gateways.

## 23. Testing with StepVerifier and simulated failures

`reactor-test`'s **`StepVerifier`** verifies which signals a Publisher emits, though you must distinguish **unit tests of Reactor logic** from **integration tests against Cassandra/the driver**.

### 23.1. Retrying a SELECT once on transient failure

Unit test example with a cold Publisher source:

```java
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReadRetryTest {

    @Test
    void retriesOnceAfterTransientTimeout() {
        AtomicInteger subscriptions = new AtomicInteger();

        Mono<String> source = Mono.defer(() -> {
            if (subscriptions.incrementAndGet() == 1) {
                return Mono.error(new TimeoutException("temporary"));
            }
            return Mono.just("READY");
        });

        StepVerifier.create(
                source.retryWhen(
                        Retry.max(1)
                                .filter(error ->
                                        error instanceof TimeoutException)))
                .expectNext("READY")
                .verifyComplete();

        assertEquals(2, subscriptions.get());
    }
}
```

This proves `retryWhen` subscribes twice and ultimately emits a value. It **does not prove** every read timeout from Cassandra is transient or safe to retry under the same production policy.

### 23.2. Errors that must never be retried

Another test should emit a data/mapping error:

```java
AtomicInteger attempts = new AtomicInteger();
Mono<String> invalid = Mono.defer(() -> {
    attempts.incrementAndGet();
    return Mono.error(
            new IllegalArgumentException("Invalid mapped value"));
});

StepVerifier.create(invalid.retryWhen(
        Retry.max(3).filter(error ->
                error instanceof java.util.concurrent.TimeoutException)))
        .expectError(IllegalArgumentException.class)
        .verify();

assertEquals(1, attempts.get());
```

If a classifier is too broad, this test catches retries of errors that cannot be fixed by re-sending the same query.

### 23.3. onErrorResume must not mask out-of-policy errors

Test both branches:

- On read timeout when contract permits cache, fallback returns data for the right tenant and ID.
- On authentication errors or invalid queries, the error propagates without hitting cache.
- When the repository emits `Mono.empty()`, the `onError`-only fallback does not trigger.
- When the cache also fails, HTTP mapping reflects the real failure rather than faking `200 OK`.

### 23.4. LWT conflicts must re-read

Mock a `ReactiveStockGateway` with this sequence:

```text
read #1 -> remaining=5, version=10
CAS #1  -> applied=false

read #2 -> remaining=3, version=11
CAS #2  -> receives newRemaining=0, newVersion=12,
           expectedVersion=11
           -> applied=true

Expectation:
  Reserve result = RESERVED
  Only CAS #2 uses the version=11 snapshot.
  Never re-sends remaining=2 from the stale snapshot.
```

Assert **the arguments passed to every `compareAndSet` call**, not just the final outcome. In timeout tests, make the mock gateway emit a timeout on CAS and confirm the service **does not re-subscribe** as it would for `VersionConflictException`.

### 23.5. Testing retries and backoff with virtual time

`StepVerifier.withVirtualTime(...)` can verify backoff schedules without real-time waiting, provided Publishers and schedulers are created inside the supplier controlled by the virtual scheduler. Still, virtual time **does not simulate** how Cassandra nodes time out, lose replicas, apply CQL before responses drop, or how driver retries behave.

For those behaviors, run **integration and fault-injection tests** against a test cluster on your real versions.

## 24. Integration test suite for Spring Data Cassandra

| Test case | Expectation |
| --- | --- |
| `SELECT` by partition key with existing data | `Mono<Device>` emits the entity and completes. |
| `SELECT` by non-existent key | `Mono.empty()`; only `switchIfEmpty` turns it into domain not-found. |
| Driver read timeout | Retries only if classifier/policy permits, up to exact attempt cap. |
| Invalid CQL / mapping | Never retried; propagates exception with root cause. |
| Cache fallback with stale data | Triggers only when contract permits and tenant/scope match. |
| `Flux` emits partial items then fails | Full-stream retry may replay initial items; downstream handles dedup/checkpoints. |
| Reactor timeout after write was sent | Cancellation is not treated as rollback; non-idempotent writes do not retry. |
| Counter increment times out after server may have applied | Never re-incremented automatically; enters unknown-outcome handling. |
| LWT `[applied]=false` | Bounded re-read/recompute; never repeats stale `SET`. |
| LWT timeout after applying | Timeout is not converted to `false`; uses idempotency/outcome tracking. |
| Retries exceed request deadline | Pipeline terminates per policy with proper error without hanging indefinitely. |
| Multi-DC consistency | Verify reads/writes under real routing, `LOCAL_QUORUM`, and serial CL. |
| Hot partition or heavy tombstones | Observe latency and retry amplification under load. |
| Cache/context across tenants | Never serves cursors or fallbacks from another tenant. |

### Controlled failure-injection testing

To verify unsafe write retries are blocked, stage a scenario:

```text
1. Send a counter increment.
2. Server applies the increment.
3. Drop the response in the network/test harness.
4. Client receives a timeout.
5. Verify the application does not resend the increment.
6. Verify the business path handles the unknown outcome.
```

Run this strictly in test environments—never inject artificial timeouts or skewed timestamps in production. A trivial test mocking `Mono.error(new TimeoutException())` **does not exercise** the case where the server already committed while the response was lost.

## 25. Step-by-step error handling workflow

When a reactive Cassandra endpoint fails:

1. **Identify the operation:** keyed `SELECT`, multi-row query, regular write, counter, LWT, or multi-table workflow?
2. **Inspect exception/cause:** transient, permanent, mapping, validation, timeout, or domain conflict?
3. **Determine outcome:** for writes, do you know whether it applied? Timeouts usually leave this unknown.
4. **Capture context:** partition key, tenant, CL, DC, query paging, and request/operation ID.
5. **Assess idempotence:** what side effects could re-subscribing repeat?
6. **Pick action:** propagate, conditional fallback, bounded retry, or reconciliation.
7. **Enforce total deadline:** never let cumulative attempts exceed SLAs.
8. **Protect infrastructure:** concurrency caps, jitter/backoff, and retry-storm safeguards.
9. **Emit telemetry:** attempt count, latency, cause, and final outcome.
10. **Test failure paths:** post-write timeouts, CAS conflicts, cancellation, and multi-DC behavior.

### Short decision table

| If you observe... | Preferred action |
| --- | --- |
| `Mono.empty()` from keyed read | Handle as not-found; not a storage failure. |
| Mapping error / invalid CQL | Propagate and fix code/schema; do not retry. |
| Transient failure on keyed read within deadline | Bounded `retryWhen` with filter, backoff, and jitter. |
| Read failure when authorized cache exists | Conditional `onErrorResume` scoped to tenant permissions. |
| Counter write timeout | Unknown outcome; never blindly resend `+1`. |
| LWT `[applied]=false` | Re-read, re-validate, recompute, then bounded CAS retry. |
| LWT timeout | Verify outcome via operation protocol; do not treat as conflict. |
| `Flux` fails after emitting some rows | Re-evaluate stream-wide retries, cursors, and deduplication. |
| HTTP cancellation | Never treat as a CQL rollback. |
| Requests overloading the cluster | Backpressure, rate limiting, circuit breakers—not infinite retries. |

## 26. Practice exercises

**Question 1 — Missing data.** `repository.findById(id)` completes without emitting an item. Should `onErrorResume` handle this the same way as a Cassandra timeout?

**Hint:** No. `Mono.empty()` is not `onError`. Use `switchIfEmpty` for not-found policies.

**Question 2 — Masked errors.** `onErrorResume(error -> Mono.empty())` wraps every read, and the controller converts empty to 404. What happens when the cluster is unavailable?

**Hint:** An outage gets disguised as missing data. Fall back only for explicit error classes and contracts.

**Question 3 — Retry count.** How many subscriptions can `Retry.backoff(2, ...)` trigger at most when the initial call fails and both retries are eligible?

**Hint:** Up to three attempts: one initial try plus two retries.

**Question 4 — Operator order.** What happens if `onErrorReturn(defaultValue)` is placed before `retryWhen`?

**Hint:** The error is converted into a value, so `retryWhen` never sees `onError` to trigger on.

**Question 5 — Counters.** A counter increment times out, though the server may have applied it. Should you attach `retryWhen(Retry.max(3))`?

**Hint:** No. Increments are non-idempotent; retrying can over-count.

**Question 6 — CAS.** An LWT returns `[applied]=false` because the version changed. Can you retry with the old `SET remaining` while simply updating `IF version`?

**Hint:** No. You must re-read and recompute quantity, business rules, and version from the fresh snapshot.

**Question 7 — LWT timeouts.** If a CAS request times out, why shouldn't you map it to `VersionConflictException` to reuse conflict retries?

**Hint:** Because the CAS may already have succeeded. Retrying the same intent can trigger the side effect twice.

**Question 8 — Flux.** A `Flux` emits 100 rows and errors; `retryWhen` restarts the query from the beginning. What can consumers receive?

**Hint:** Previously emitted rows may arrive again. Use deduplication, cursors/checkpoints, and idempotent consumers.

**Question 9 — Backpressure.** Is `limitRate(128)` equivalent to CQL `LIMIT 128`?

**Hint:** No. One regulates Reactor item demand; the other caps CQL results.

**Question 10 — Cancellation.** A client closes the connection before receiving a write response. Can you conclude Cassandra rolled back the write?

**Hint:** No. The CQL may still execute or already have applied.

**Question 11 — Multi-tenant.** A fallback cache is keyed only by `deviceId` even though data belongs to multiple tenants. What is the risk?

**Hint:** Serving another tenant's data. Bind tenant/permission scope into keys, authorization, and caches.

**Question 12 — Deadlines.** A `SELECT` has a 2-second timeout, two retries, and backoff delays. The HTTP deadline is 3 seconds. What is missing?

**Hint:** An overall pipeline deadline bounding total elapsed time, paired with a matching retry budget.

## Summary

In **Spring Data Cassandra reactive**, `onError` terminates a subscription, whereas `Mono.empty()` completes **with no result**. `doOnError` handles observation, `onErrorMap` translates error semantics, `onErrorResume` provides conditional recovery, `switchIfEmpty` handles missing rows, and `retryWhen` re-subscribes to the Publisher when retry criteria match.

**Re-subscribing to a query can re-execute CQL.** Consequently, safe retries for **SELECT** can use bounded filters, backoff, jitter, and deadlines, whereas **counter increments, regular writes with side effects, and LWT timeouts** must never be retried blindly. For LWT `[applied]=false`, **re-read, recompute, and retry conditionally**; for indeterminate timeouts, enforce idempotency and verification/reconciliation paths.

Reactive helps organize I/O and control demand, **without automatically providing transactions, exactly-once execution, snapshot pagination, or query optimization**. Sound design still starts with partition keys, consistency, paging, concurrency limits, and business invariants. Place recovery policies in the right layer, preserve each error's semantics, test distributed failure modes, and observe live metrics and traces before scaling traffic.
