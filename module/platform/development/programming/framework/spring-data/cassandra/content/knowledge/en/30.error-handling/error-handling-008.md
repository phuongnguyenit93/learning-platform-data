# Driver Retry Policies and Application-Layer Retries

In **Spring Data Cassandra**, a call to `CassandraRepository`, `CassandraTemplate`, or `ReactiveCassandraRepository` is ultimately translated into a CQL request sent via the **Apache Cassandra Java Driver**. When a node is slow, a connection drops, or insufficient replicas respond, a request may fail even though the operation was partially processed or completed in the cluster. Therefore, deciding **whether to retry, where to retry, and how many times to retry** directly affects data correctness, latency, and system load.

This lesson belongs to the **Error Handling** chapter and focuses on two layers:

- **Driver retry policy:** decides how to handle specific errors of *a single CQL statement execution* at the Cassandra communication layer.
- **Application-layer retry:** decides whether to re-execute *a business operation*, based on read/write semantics, processing deadlines, idempotency, and the state of prior steps.

After this lesson, you will be able to distinguish error groups, choose the right retry layer, implement bounded retries with Spring Retry or Reactor, and design writes so retries do not corrupt data.

## 1. Where Does Retry Sit in the Request Path?

Suppose an order lookup API calls `OrderRepository.findById(orderId)`. The typical execution flow is:

```mermaid
flowchart TD
    A[HTTP / Job / Consumer] --> B[Service: business logic and app retry]
    B --> C[Spring Data Cassandra: Repository / Template]
    C --> D[Java Driver: CQL execution and retry policy]
    D --> E[Cassandra coordinator]
    E --> F[Cluster replicas]
    D -- Error returned after Driver handling --> C
    C -- Exception --> B
    B -- Attempts remaining, eligible error --> C
    B -- Budget exhausted or non-retryable error --> G[Return error / record failure]
```

| Layer | Unit Retried | What It Knows | Best Suited When |
| --- | --- | --- | --- |
| **Java Driver** | A single CQL request, possibly via another coordinator | Connection health, Cassandra error responses, statement config | Handling specific short-lived request errors with a safe policy |
| **Spring Service / use case** | A repository call or a retry-designed workflow | Business intent, idempotency key, deadline, risk of duplicate side effects | Needing backoff, total time bounds, and operation-type decisions |
| **Job / message consumer** | A task redelivered at a later time | Delivery attempt count, processing state, dead-letter queue | Longer outages needing delayed retry without holding sync requests |

**Driver retries and application retries can happen together.** If the application retries up to 3 times and the Driver also sends additional attempts each time, total CQL executions can exceed 3. Speculative execution (sending an extra request to cut tail latency at the Driver level) is a **separate** mechanism from retries and can also increase execution counts; it requires statements safe for multiple executions.

## 2. Understanding Errors Before Deciding to Retry

### 2.1. A Timeout Does Not Mean Cassandra Rolled Back

Cassandra is a distributed database. For a write, the coordinator forwards the request to replicas and waits for enough responses per the *consistency level* (e.g., `LOCAL_QUORUM`). If the timeout expires before enough acknowledgments arrive, the client receives a timeout. Yet one or more replicas **may have already written the data**; the entire operation may even complete after the client received the error.

Therefore, distinguish:

1. **Error confirmed before execution:** for instance, a coordinator reports `UnavailableException` because insufficient replicas are available to meet the requested consistency level.
2. **Final outcome uncertain:** for instance, `WriteTimeoutException`, connection loss after sending the request, or client-side timeout.
3. **Errors unfixable by waiting briefly:** invalid CQL, permission denied, improper mapping, or invalid data.

Group (2) is the primary reason write retries must rely on **idempotency**, rather than asking "does this error look transient?".

### 2.2. Error Matrix and Initial Handling Direction

| Signal | Common Interpretation | Handling Approach |
| --- | --- | --- |
| `ReadTimeoutException` | Did not receive enough responses or read data within timeout | Can retry reads with bounds and backoff; review load and consistency level |
| `WriteTimeoutException` | Insufficient write acknowledgments arrived; **write may already be in effect** | Retry only when the write is safe to repeat or verification/deduplication exists |
| `UnavailableException` | Coordinator sees insufficient replicas for consistency level | Bounded retry may help if cluster disruption is brief; do not lower consistency level automatically |
| `OverloadedException` / overload error | Node is rejecting or failing to keep up with requests | Shed load, use jittered backoff; aggressive retries worsen the overload |
| `DriverTimeoutException`, dropped connection, `AllNodesFailedException` | Client/Driver received no reliable outcome; detailed causes may lie in `cause` | Evaluate whether the request may have been sent; read retries are generally simpler than write retries |
| Invalid query, wrong data type, missing permissions, bad auth config | Deterministic failure until code/config is fixed | **Do not retry** the same request |

Exact exception names depend on Java Driver version, call path, and how Spring Data translates errors. A `DataAccessException` at the repository layer may wrap an underlying Driver exception. When classifying errors, inspect the actual `cause` chain in your active versions.

> **Do not automatically downgrade `LOCAL_QUORUM` to `LOCAL_ONE` just to make retries succeed.** Changing consistency level changes the application's read/write guarantees and must be a deliberate business design decision.

## 3. Cassandra Java Driver Retry Policy

### 3.1. What Does the Driver Handle?

The Java Driver provides the `RetryPolicy` interface to decide how to proceed when a request hits errors like read timeout, write timeout, unavailable, request aborted, or certain error responses from a coordinator. Depending on the situation, the policy can decide to **retry on the same node**, **retry on another node**, or **stop and surface the error**.

Commonly mentioned policies include:

- **`DefaultRetryPolicy`:** the Driver's default policy, geared toward bounded choices in well-defined scenarios. It is not a guarantee that every timeout will be retried.
- **`FallthroughRetryPolicy`:** performs no retries at the retry policy level; errors pass directly back to the caller for application-level handling.
- **Custom policy:** can be used when request-level rules are needed beyond built-in policies, though retry cases and duplicate-execution risks must be tightly controlled.

Exact decisions of `DefaultRetryPolicy` depend on error type, response metadata, and Driver version. For example, when a read timeout occurs after receiving enough responses without the actual data payload, the Driver may retry the read; on write timeouts, the Driver acts more conservatively because writes may have already occurred. Never write business logic assuming "the Driver always retries once".

### 3.2. Declaring Statement Idempotency

The Driver uses a statement's **idempotent** flag to assess whether replaying a request is safe for mechanisms that can cause repeated execution. Set `true` only when you clearly understand the CQL statement's effects:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT order_id, status " +
        "FROM orders_by_customer " +
        "WHERE customer_id = ? AND order_id = ?")
    .addPositionalValues(customerId, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setIdempotent(true) // Pure read SELECT: safe to resend.
    .build();

Row row = cqlSession.execute(statement).one();
```

This example uses `CqlSession` directly to illustrate the Driver attribute. With `CassandraRepository`/`CassandraTemplate`, Spring Data generates statements and setting application may vary across versions; **do not assume** every repository query is automatically marked idempotent. If you need explicit control over this attribute for a specific CQL statement, check your Spring Data version's API or execute a statement configured directly via the Driver.

### 3.3. A Retry Policy Does Not Replace Other Mechanisms

- **Reconnection policy** attempts to restore connections/sessions when hosts drop; it does not mean an old request is automatically re-executed until success.
- **Request timeout** caps how long a request waits; timing out can leave write operations in an indeterminate state.
- **Speculative execution** may fire a second attempt before the first finishes to cut tail latency; never use it for non-idempotent operations.
- **Consistency level** sets how many replicas must respond; retries do not fix an unsuitable consistency design.

Do not write a custom `RetryPolicy` just to "retry all errors"; start with the default policy, observe real behavior, and lift business-aware retries up to the service layer.

## 4. Designing Retries at the Spring Data Cassandra Application Layer

### 4.1. Defining the Retry Boundary

A service method that only reads a record can retry the `repository.findById(...)` call directly. However, in a use case with **write to Cassandra → call external service → publish event**, retrying the entire method could invoke the external service or publish the event twice.

Pick the smallest meaningful scope: retry a specific read operation, or retry a write designed to be idempotent. For multi-step workflows, establish orchestration, idempotency keys, completion state, and compensation/recovery before retrying the whole flow.

### 4.2. Synchronous Example with Spring Retry `RetryTemplate`

Suppose the app defines `OrderRepository extends CassandraRepository<Order, OrderKey>`. The example below caps execution at **3 total attempts** (initial attempt + up to 2 retries), using exponential backoff and jitter:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.support.RetryTemplate;

@Configuration
public class CassandraReadRetryConfig {

    @Bean
    RetryTemplate cassandraReadRetryTemplate() {
        return RetryTemplate.builder()
            .maxAttempts(3)
            .exponentialBackoff(100L, 2.0, 800L, true)
            .retryOn(TransientDataAccessException.class)
            .build();
    }
}
```

```java
import java.util.Optional;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {

    private final OrderRepository repository;
    private final RetryTemplate cassandraReadRetryTemplate;

    public OrderLookupService(OrderRepository repository,
                              RetryTemplate cassandraReadRetryTemplate) {
        this.repository = repository;
        this.cassandraReadRetryTemplate = cassandraReadRetryTemplate;
    }

    public Optional<Order> findOrder(OrderKey key) {
        return cassandraReadRetryTemplate.execute(
            context -> repository.findById(key));
    }
}
```

Preconditions for this pattern:

1. The project includes a **Spring Retry** dependency compatible with the running Spring version; `Order`, `OrderKey`, and `OrderRepository` are domain types defined by the app.
2. Only errors translated to `TransientDataAccessException` match the filter in this example. **Not every transient Cassandra error automatically maps to this type**. Test actual exceptions and configure an accurate classifier for your project's Driver/Spring Data versions.
3. `RetryTemplate` is **blocking**: suited for synchronous flows; never place `Thread.sleep()` or this blocking pattern on a Reactor event loop.
4. Place retries at the **service boundary** so the same error is not retried independently across multiple layers via uncoordinated configs.

If you want to retry `UnavailableException` or connection errors wrapped in `DataAccessException`, build a classifier inspecting **observed error types and the cause chain**, rather than broadly configuring `.retryOn(Exception.class)` or `.retryOn(DataAccessException.class)`. Always exclude schema, query, and authorization errors from retryable categories.

### 4.3. Reactive Cassandra Example with Reactor

With `ReactiveCassandraRepository`, attach retries to the publisher instead of blocking threads:

```java
import java.time.Duration;
import org.springframework.dao.TransientDataAccessException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<Order> findOrderReactive(OrderKey key) {
    return reactiveOrderRepository.findById(key)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofMillis(800))
                .jitter(0.5)
                .filter(this::isRetryableReadFailure)
        );
}

private boolean isRetryableReadFailure(Throwable error) {
    return error instanceof TransientDataAccessException;
}
```

In Reactor, `Retry.backoff(2, ...)` means **up to 2 retries** after the initial subscription—up to 3 total query executions. The publisher is re-subscribed, so any side effects inside the reactive source also re-run; this example uses a read-only operation. When a business-wide deadline is needed, combine `timeout(...)` with a retry policy so total elapsed time stays within the API SLA. The exception filter above must also be tuned to the actual exceptions seen in your system.

## 5. Idempotency: Essential Requirement for Write Retries

An **idempotent** operation can execute multiple times with the same inputs without producing unintended additional business effects. For Cassandra, evaluate CQL statements, timestamps, TTLs, counters, collections, LWTs, and external side effects.

| Operation | Safe to Blindly Retry? | Explanation |
| --- | --- | --- |
| `SELECT` with no side effects | Usually yes | Re-running does not mutate data; returned data may change if concurrent writes occur |
| `UPDATE ... SET status = 'PAID'` on the same key | Conditional | Repeating the same value is near-idempotent; check timestamp, TTL, concurrent writes, and emitted events |
| `INSERT`/upsert with same key and same content | Conditional | Cassandra upserts by key; note timestamps/TTLs can affect precedence or expiration |
| `INSERT ... IF NOT EXISTS` with **fixed business key** | Can be designed safely | Second attempt may return `applied=false` because the first succeeded; handle result and inspect existing record |
| `UPDATE ... SET total = total + 1` on a counter | **No** | Each replay can increment the counter again |
| Append/prepend to a `list` | **No** | Replay can add duplicate elements or alter ordering |
| Writing with an ID newly generated **on each retry** | **No** | Can create multiple records for a single business request |
| Cassandra write coupled with email/payment/message publish | **No without explicit design** | Retrying the full workflow can duplicate external side effects |

### Example: Creating an Order with a Stable Key

Suppose the client sends a fixed `requestId` for an order-creation request. The application maps it to a fixed `orderId` and uses a single-row lightweight transaction (LWT):

```sql
INSERT INTO orders_by_id (order_id, customer_id, status)
VALUES (?, ?, 'CREATED')
IF NOT EXISTS;
```

If the response is lost after Cassandra created the row, a retry with the **same `order_id`** may receive `[applied] = false`. This is not necessarily a business failure; read or compare existing values to confirm the row belongs to the same request. If existing data differs from expected values, handle it as a conflict instead of treating it as success. LWT carries its own cost and semantics and is not the default answer for every query.

A separate "processed requestId" table written independently from the business table **does not automatically deliver exactly-once**. The system can fail between the two writes. Across multiple Cassandra tables or services, design consistent progress tracking, recovery, and idempotent side effects; never infer cross-system atomicity from a single `IF NOT EXISTS`.

> With Cassandra, "CQL-idempotent" and "business-idempotent" are two distinct questions. Even when an upsert does not duplicate rows, retrying can still send extra notifications, extend TTLs, or overwrite newer updates.

## 6. Choosing Retry Bounds, Backoff, and Deadlines

Retries help with brief glitches, yet when a cluster is overloaded, clients retrying simultaneously can trigger a **retry storm**. Configure limits together:

| Parameter | Meaning | Design Guidance |
| --- | --- | --- |
| `maxAttempts` | Total executions including the first attempt | Start small (e.g., 2–3) and measure under realistic load |
| Backoff | Delay between consecutive attempts | Exponential growth with an upper cap |
| Jitter | Randomization of retry timing | Prevents synchronized bursts from hitting together |
| Deadline / total timeout | Maximum time for the entire operation | Prevent chained timeouts from exceeding the API SLA |
| Retry budget | Allowed extra load contributed by retries | Throttle retries during widespread outages; pair with rate limits/circuit breakers where appropriate |
| Exception scope | Errors genuinely capable of recovery | Never retry invalid queries, misconfigurations, auth failures, or business validation errors |

Example: `maxAttempts = 3`, initial backoff `100 ms`, multiplier `2` yields two wait intervals around `100 ms` and `200 ms` before jitter. **300 ms is only the wait time**, excluding CQL execution time, per-attempt timeouts, and application processing. When the Driver also retries or uses speculative execution, measure **actual executed requests** rather than counting only service-method invocations.

For synchronous APIs with tight deadlines, prefer failing cleanly rather than holding the request across multiple full timeouts. For queue workers, delayed redelivery and dead-letter queues after bounded failures work well, provided business logic tolerates redeliveries.

## 7. Three Retry Decision Scenarios

### Scenario A — Reading a Row by Partition Key

**Situation:** `findById` hits a read timeout due to a slow coordinator response.

**Approach:** Let the Driver apply its configured policy. If it still fails and the error belongs to the classified transient group, the service may retry the read with backoff and a deadline. Record attempt counts, latency, and consistency level; investigate replica health or query shape if failures persist. Reads create no new records, making them the clearest retry candidates.

### Scenario B — Incrementing a View Counter

**Situation:** a counter increment receives `WriteTimeoutException`.

**Approach:** Do not automatically replay the counter increment. The first attempt's outcome is unknown; retrying can double-count. If exact numbers are required, consider writing events with unique IDs to deduplicate at the aggregation tier, or redesign the data structure/pipeline. Guaranteeing "increment once" solely when the client observes `success` cannot be achieved by retrying.

### Scenario C — Creating an Order and Publishing an Event

**Situation:** the service creates the order in Cassandra successfully, but publishing the event times out; the caller retries the entire API.

**Approach:** Keep `requestId`/`orderId` stable, check order creation state, and isolate event publishing into a step carrying a unique identifier so consumers can deduplicate. If using an outbox pattern, design storage and state transitions within Cassandra's transaction boundaries, then deliver under controlled retries. Never re-run the entire chain blindly without knowing which steps completed.

## 8. How to Test and Observe Retry Behavior in a Project

A retry mechanism is trustworthy only when observable and tested. Track:

- **Driver and application retry counts**, segmented by query/operation name, error type, and final outcome; avoid embedding partition keys, query parameters, or personal data in metric labels.
- **Total latency and p95/p99** alongside generated CQL request counts. A high "API succeeded after retry" rate can mask a degrading cluster.
- **Backoff durations, ignored errors, and exhausted retries** to catch retry loops or misclassified exceptions.
- **Timeout/overload rates by node and consistency level**, using metrics/logs exposed by the Driver and cluster.

Scenarios to cover in integration tests or controlled fault tests:

| Case | Expected Outcome |
| --- | --- |
| Read fails transiently then succeeds | Attempts stay within cap; correct result returned |
| Invalid CQL or access denied | Zero retries |
| Continuous read timeouts | Stops at attempt/deadline cap, returns clear error |
| Idempotent write loses response after being applied | Retry does not create a second record or duplicate side effect |
| Counter increment times out | Does not auto-replay increment without deduplication design |
| Multiple concurrent requests hit overload | Backoff/jitter avoids load spikes; retry budget observable |
| Both Driver and service enable retries | Actual total requests are measured and bounded |

Do not try to force cluster errors in production. Use test environments, fault injection, or repository-layer simulation to verify classifiers and retry bounds; integration tests against real Cassandra validate actual exception types and timeout behavior.

## 9. Decision Flow When a Cassandra Operation Fails

```mermaid
flowchart TD
    A[Receive Cassandra error] --> B{Deterministic error: syntax, mapping, auth, input?}
    B -- Yes --> Z[Stop, fix root cause]
    B -- No --> C{Could a write have executed?}
    C -- Yes or uncertain --> D{Is operation business-idempotent?}
    D -- No --> E[Do not blind-retry; inspect state or reconcile]
    D -- Yes --> F{Transient error and budget/deadline remaining?}
    C -- No, read-only --> F
    F -- No --> G[Return error / route to appropriate queue]
    F -- Yes --> H[Backoff + jitter then retry smallest scope]
    H --> I{Succeeded?}
    I -- Yes --> K[Return result and record metric]
    I -- No --> A
```

When applying this in Spring Data Cassandra, use a short checklist:

1. Identify whether the operation sits in `Repository`, `CassandraTemplate`, or direct Driver; know the active Driver policy and consistency level.
2. Classify errors from the root exception, explicitly listing retryable errors.
3. Prove idempotency of the operation and all side effects before retrying writes.
4. Pick a single clear retry boundary in the service, adding attempt limits, backoff, jitter, and deadlines.
5. Measure **total** CQL executions when multiple retry layers exist.
6. Test the case where a write **succeeded yet the client received a timeout**.

## 10. Self-Check Questions

1. Why is `WriteTimeoutException` insufficient to conclude an `INSERT` completely failed?
2. Which two different scopes do `DefaultRetryPolicy` and retries inside `OrderLookupService` handle?
3. How does `maxAttempts(3)` in Spring Retry differ in counting from `Retry.backoff(2, ...)` in Reactor?
4. Why is marking `.setIdempotent(true)` on a counter increment dangerous?
5. If an `INSERT ... IF NOT EXISTS` returns `applied=false` after a retry, what must you check before returning success to the client?
6. When the cluster is overloaded, why are jittered backoff and retry budgets usually more important than increasing retry counts?

**Takeaway:** Proper retrying in Cassandra starts with knowing *which outcomes remain uncertain* and *which effects are safe to repeat*. The Driver handles request-level faults; the Spring service is responsible for safeguarding business correctness and resource budgets on every retry.
