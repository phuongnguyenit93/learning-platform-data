# Identifying Retryable Errors, Setting Time Limits, and Avoiding Duplicate Side Effects

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, in the **Cross-Cutting Concerns** chapter. The module focuses on organizing software in a layered architecture, where presentation accepts requests, application coordinates use cases, business/domain protects rules, and data access/infrastructure communicates with storage systems or external services. The focus here is handling transient failures in a controlled way: identifying which errors may be retried, setting time limits, and ensuring retries do not produce duplicate business effects.

Networks can be flaky, dependent services can be overloaded, and databases can temporarily refuse connections. Retrying helps overcome some transient errors, yet every attempt also consumes time and resources. In particular, a timeout does not prove an operation did not occur: the server may have committed data while the response was lost on the way back. Therefore, retries are only safe when backed by a suitable error policy, time limits, and duplicate-protection mechanism.

## 1. Why Not Every Error Can Be Retried?

A request can fail for many different reasons:

| Error Category | Examples | Typically Appropriate Handling |
|---|---|---|
| Input or business rule errors | Missing field, negative quantity, invalid order | Return error; fix data or conditions before resending |
| Authentication/authorization errors | Expired token, caller lacks permission | Refresh credentials or address permissions; do not retry blindly |
| Transient infrastructure errors | Connection reset, database temporarily overloaded | May retry with bounds if the operation is safe |
| Overload or rate limiting | HTTP 429, service temporarily not accepting more load | Respect wait time, reduce rate, and retry if deadline remains |
| Configuration or programming errors | Wrong URL, missing config, null error, invalid query | Fix root cause; retrying usually just repeats the failure |
| Ambiguous outcome | Client timeout after sending a write request | Check status or retry using an idempotency mechanism |

An error should only be retried when there is reason to believe the cause may disappear after waiting. For example, a connection reset or HTTP 503 may be temporary. Conversely, HTTP 400 caused by invalid data will not turn into success after a few seconds.

Do not rely solely on a generic exception type. The same `IOException` can represent a temporarily dropped connection or a permanent configuration mistake. Retry policies must be based on the specific error type, stage of operation, system state, and safety of repetition.

## 2. Classifying Retryable Errors

Before adding retries, clearly define which cases are eligible for retry and which must stop.

### 2.1. Errors That Are Usually Retryable

Depending on the service and context, the following cases may be transient errors:

- Network connection reset or temporarily unable to establish.
- Certain timeout errors when calling a dependent service.
- HTTP 429 when rate-limited, if waiting per guidance is possible.
- HTTP 502, 503, or 504 in some gateway/service setups.
- Database deadlock or serialization failure, if the entire transaction can safely re-run.
- A transient error explicitly documented by a dependent service as safe to retry.

This is a suggestive list, not a rule applicable to every system. For example, HTTP 503 may indicate a prolonged outage; continuous retries only add load. HTTP 500 may stem from a permanent bug requiring investigation rather than automatic retries.

### 2.2. Errors That Usually Should Not Be Retried

The following errors typically need to stop and return an appropriate result:

- Invalid input data or validation violations.
- Insufficient access permissions.
- Resource does not exist, unless a defined eventual consistency flow exists.
- Business rules reject the operation, such as an order already cancelled or insufficient stock.
- Programming errors, configuration errors, or incompatible schemas.
- A non-idempotent operation whose previous outcome is unknown and which lacks duplicate protection.

Do not retry every exception simply because it is wrapped in a generic exception type. Distinguish recoverable technical errors from business errors and configuration fixes.

### 2.3. HTTP Methods Alone Are Not Enough

Under HTTP semantics, GET, HEAD, PUT, and DELETE are defined as idempotent methods; repeating the same request leaves no additional unintended state changes after the first call. However, implementations must still honor those semantics. A GET endpoint with unintended side effects or a PUT endpoint that accumulates data instead of replacing state may be unsafe to retry.

POST usually creates a resource or performs an action, so it is not safe to resend by default. If the client does not know whether the server processed it, resending POST can create two orders or two payments. POST can be made safer via an idempotency key and a mechanism that stores processed results.

## 3. Setting Timeouts and Deadlines

Retrying without a timeout can cause a request to wait indefinitely. A timeout limits the wait time of a single operation; a deadline limits the total time the entire use case is allowed to consume.

### 3.1. Types of Timeouts

When making HTTP calls or accessing a database, distinguish these intervals:

- **Connection timeout:** maximum time to establish a connection.
- **Read/response timeout:** time waiting for response data or the next read.
- **Call/request timeout:** overall time limit for a single call, if supported by the client.
- **Pool acquisition timeout:** maximum time waiting to borrow a connection from a pool.
- **Transaction/query timeout:** time limit on a transaction or query according to supported configuration.

Exact names and semantics depend on the client library, driver, and framework. Read the configuration documentation for the tool in use rather than assuming all properties share the same meaning.

Timeouts should reflect the use case's goals and the dependent service's capability. Setting timeouts too high holds threads, connections, and request contexts for too long. Setting them too low increases false failures when the system can still respond under normal conditions.

### 3.2. Overall Deadline for the Entire Call Chain

Suppose an API must respond within at most 2 seconds. If each call to the inventory service has a 2-second timeout and the application retries three times, a single request can stretch far beyond the API's limit. Therefore, a shared time budget (deadline budget) is needed.

Example flow:

```text
Client deadline: 2.0 s
       |
       v
Application: 1.8 s remaining
       |
       +--> Inventory call: max 500 ms
       |       retry if budget remains
       |
       +--> Pricing call: max 400 ms
       |
       +--> Database save: max 500 ms
       |
       v
Return result before deadline
```

These numbers are illustrative. In a real design, reserve time for internal processing, serialization, and sending the response. A dependency's timeout must be smaller than or aligned with the remaining budget so the application still has an opportunity to handle errors and return a result.

If one service calls another service, propagate the deadline or remaining time via context/headers according to internal contracts. Do not let each layer start a fresh full timeout on its own; doing so can push total duration far past caller expectations.

Use a monotonic clock such as `System.nanoTime()` to measure elapsed duration within a Java process, since wall clocks can be adjusted. Do not use calendar timestamps to compute timeout durations.

## 4. Designing Bounded Retries

A retry policy must specify at least:

- Which errors are retried.
- Maximum number of attempts, clarifying whether that includes the initial attempt or only retries.
- Wait interval between attempts.
- Overall deadline or maximum time allocated to retries.
- Early-stop condition when insufficient time remains.
- Behavior when the caller cancels or the thread is interrupted.
- Whether the operation is safe to repeat.

### 4.1. Exponential Backoff

Retrying repeatedly with a short fixed delay can cause many clients to flood an already overloaded service. Exponential backoff increases the wait interval after each failure:

\[
d_n = min(d_{max}, d_0 \times 2^{n-1})
\]

Where `d_0` is the initial delay, `d_max` is the maximum cap, and `n` is the retry attempt number.

For example, with an initial delay of 100 ms and a cap of 1,000 ms, base wait intervals can be 100, 200, 400, 800, 1,000 ms. The number of attempts and wait intervals must fit within the use case's deadline.

### 4.2. Jitter to Avoid Synchronized Retries

If thousands of clients fail at the same moment and all retry after exactly 1 second, they can trigger another simultaneous load spike. Jitter adds randomness to the wait interval to spread out retry timings.

A simple approach is picking a random wait between 0 and the computed backoff value. Some libraries use full jitter, equal jitter, or decorrelated jitter. Choose a consistent strategy and set an upper bound so the deadline is not exceeded.

### 4.3. Attempt Count and Total Time

Do not set the retry count excessively high merely to "increase the chance of success." Every attempt consumes connections, threads, CPU, and dependency capacity. If the failure is overload, dense retries can worsen the situation.

An illustrative policy:

| Parameter | Example Value |
|---|---:|
| Maximum total calls, including initial | 3 |
| Initial backoff | 100 ms |
| Maximum backoff | 500 ms |
| Jitter | Yes |
| Dependency deadline | 1.2 seconds |
| Retryable errors | Selected connection errors and identified 503/504 |
| Immediate stop errors | Validation, authorization, business errors |

Do not copy these values verbatim for every system. Base them on actual latency, SLOs, caller timeouts, and the dependency's load capacity.

### 4.4. Respecting Retry-After

When a server returns HTTP 429 or 503, the response may contain a `Retry-After` header indicating a timestamp or duration to wait before resending. The client should honor this guidance within its deadline and policy. Do not retry sooner just because internal backoff is shorter.

If `Retry-After` exceeds the current request's deadline, stop and return an appropriate result rather than holding the request waiting too long. For background work that can run longer, reschedule it instead of blocking a thread.

## 5. Timeout Does Not Prove the Operation Did Not Occur

This is the most critical point when retrying write operations.

Suppose a client sends a request to create an order. The server receives the request, inserts the order, and commits to the database. However, the response is lost on the network. The client times out. From the client's perspective, the outcome is unknown; from the server's perspective, the order has been created.

If the client resends the same request and the server creates a new order, one user action produces two orders.

Three situations can occur:

1. Request never reached the server: the operation was not performed.
2. Request arrived yet the server failed before commit: the operation may not have completed.
3. Server committed yet the response was lost: the operation completed even though the client did not receive the result.

A timeout only states that the caller did not receive a result on time. It does not reliably tell which situation occurred. Hence, an idempotency mechanism or state lookup is required before repeating a write operation.

## 6. Idempotency: Repeating Requests Without Repeating Effects

An idempotent operation can be executed multiple times with the same request identifier while producing the same business outcome as executing it once.

For example, the client sends a header:

```http
POST /orders
Idempotency-Key: 4c8e2a1b-...
Content-Type: application/json
```

The server uses this key to identify the logical execution. If a request with the same key has already completed, the server returns the stored result instead of creating a new order.

### 6.1. Storing Keys and Results Atomically

A table storing idempotency records can contain:

| Field | Meaning |
|---|---|
| `scope` | Key scope, such as tenant or user |
| `idempotency_key` | Client-generated key for one logical action |
| `request_hash` | Payload fingerprint to detect key reuse with mismatched content |
| `status` | In-progress or completed status |
| `response_data` | Result to return when the request is resent |
| `created_at`, `expires_at` | Creation timestamp and retention policy |

A unique constraint is needed across scope and key. If two requests with the same key arrive concurrently, the database must ensure only one request claims processing ownership. Recording the idempotency record, creating the order, and storing the result should be structured inside an appropriate transaction so there is neither a completed record missing business data nor an order without an execution identifier.

Illustrative pseudocode:

```text
handleCreateOrder(key, request):
    hash = fingerprint(request)

    begin transaction
        record = insert idempotency(scope, key, hash)
                 or load existing record

        if record.request_hash != hash:
            reject key reused with different request

        if record is COMPLETED:
            return stored response

        create order
        store response and mark record COMPLETED
    commit

    return response
```

This is a conceptual flow. During implementation, handle concurrent unique-insert conflicts, `IN_PROGRESS` states, transaction rollbacks, and reading records being created by another transaction. Do not rely on a "check key then insert" pattern without atomic constraints, as two requests can both check and see the key absent.

If the same key arrives with a different payload, the server should reject it rather than silently returning the old request's result. A new key must be generated for a new logical action; the client must preserve the same key when retrying the same action.

### 6.2. Key Scope and Retention Period

Idempotency keys must be bound to an appropriate scope. Two different users might generate the same key string; therefore, keys are usually combined with tenant, account, or client identity.

Key retention must exceed the window during which a client or system can retry. Deleting keys too early lets a resent old request apply its effect again. Keeping them forever can cause unbounded table growth. Choose retention based on business type, retry window, and reconciliation needs.

For financial operations or high-impact actions, stronger retention and lookup durability are needed than for ordinary search operations.

### 6.3. Idempotency in Clients and External Providers

When calling a payment gateway or external service, if the provider supports an idempotency key, pass the same key across all retries of the same payment. If the provider does not support one, you need a reconciliation or status query mechanism before resending; you cannot assume a timeout means the payment did not happen.

Idempotency on your own API does not automatically guarantee downstream services are idempotent as well. Every boundary with side effects needs an appropriate duplicate-protection contract.

## 7. Combining Retries with Transactions

Retries and transactions must be coordinated in the right order. One mistake is placing a retry loop inside a long transaction, causing connections and locks to be held while waiting.

For database serialization errors or deadlocks, it is normally necessary to roll back the failed transaction and retry the entire unit of work in a new transaction. Do not continue using a persistence context or transaction already marked rollback-only.

Conceptual model:

```text
Retry boundary
   |
   +--> Begin transaction attempt 1
   |       Read -> validate -> write
   |       Failure -> rollback
   |
   +--> Backoff outside transaction
   |
   +--> Begin transaction attempt 2
           Read -> validate -> write
           Success -> commit
```

In Spring, retry can be placed on an outer orchestrating bean and the transaction on a single-attempt bean, ensuring each call to the transactional method passes through the proxy. Alternatively, use integrated retry/transaction mechanisms and verify interceptor ordering. What matters is that each retry starts a fresh transaction if the previous one rolled back.

Not every database error should be retried. Only retry identified transient/contention errors such as deadlocks or serialization failures, cap attempts, and ensure the entire use case can safely re-run. If the operation already triggered external side effects before the database error occurred, retrying the whole operation can repeat those side effects. Move side effects to an outbox or an appropriate post-commit mechanism.

## 8. Placing Retries in the Right Layer

Retry is a cross-cutting technical policy, yet it should sit close to where the error and repeatability of the operation are best understood.

| Location | When Appropriate | What to Avoid |
|---|---|---|
| HTTP client adapter | Calling a dependency and knowing which network/HTTP errors are retryable | Retrying every request without checking method and idempotency |
| Persistence adapter | Retrying certain recoverable database errors per policy | Retrying queries/saves arbitrarily inside a broken transaction |
| Application service | Coordinating retries for an entire use case when re-running a transaction is needed | Repeating side effects or holding a transaction during backoff |
| Message consumer | Retrying message processing when broker and consumer have a redelivery policy | Processing duplicates without deduplication/idempotency |
| Controller | Usually only turns errors into responses and status codes | Placing retry loops that prolong requests and mask failures |

Do not configure independent retries at multiple layers without coordination. For example, 3 HTTP client retries, 3 application retries, and 3 gateway retries can produce up to 27 downstream calls for a single initial request. This is retry amplification.

Choose one primary owner for the retry policy, or budget total attempts across the chain. Other layers should propagate errors clearly and respect the shared deadline.

## 9. Bulkheads, Circuit Breakers, and Load Limits

Retries are not the only tool for handling unstable dependencies.

- **Circuit breaker** temporarily halts calls to a dependency when the error rate exceeds a threshold, then allows a few probe requests to test recovery.
- **Bulkhead** limits concurrent calls or isolates resource pools so a slow dependency cannot exhaust the application's threads/connections.
- **Rate limiting** caps the rate of outbound or inbound requests.
- **Load shedding** rejects work early when the system is already overloaded to protect the rest.

These mechanisms can combine with retries, provided ordering and budgets are designed clearly. For instance, when a circuit breaker is open, do not keep retrying the same dependency; fail fast or queue according to policy. Bulkheads bound queued requests; timeouts release resources; retries should only run while budget remains and the error is recoverable.

Do not use circuit breakers to hide business errors or use retries to substitute for scaling a chronically overloaded dependency.

## 10. Observing and Testing Retries

Retries can hide transient errors from users, yet without observability the system may silently burn substantial resources. Record:

- Retry count by dependency and error type.
- First-attempt success rate and post-retry success rate.
- Backoff wait time and total latency.
- Count of requests hitting deadline or cancelled.
- Count of idempotency keys detected as duplicate, in-progress, or reused with a different payload.
- Circuit breaker, bulkhead, and connection pool states.
- Final errors after exhausting attempts.

Logs should include a correlation ID, operation ID, or idempotency key formatted per security policy. Do not log tokens, payment info, or sensitive payloads merely to debug retries. Metrics need bounded-cardinality labels; never use a per-request unique key as a metric label.

Test scenarios should cover:

1. Transient error on the first attempt, success on a subsequent attempt.
2. Non-retryable error stops immediately.
3. Exhausting attempts or deadline returns a clear error.
4. Thread interruption stops waiting and preserves interrupt status.
5. Timeout after server commit yet lost response; retry with the same idempotency key creates only one effect.
6. Two concurrent requests using the same key do not create two resources.
7. Same key with a different payload is rejected.
8. Failed transaction followed by retry uses a new transaction.
9. Backoff and jitter stay within configured bounds.
10. Retries do not exceed the combined policy across gateway, application, and HTTP client.

For timing tests, inject a clock/sleeper or use time-simulation mechanisms if supported by the library so tests do not wait in real time. Integration tests are still necessary to verify unique constraints and transactions against an appropriate database.

## 11. Checklist Before Enabling Retries

Before applying retries to an operation, answer:

1. Which specific errors are recoverable? Which must stop immediately?
2. Does a single call have a timeout? Does the overall use case have a deadline?
3. Are attempt count, backoff, jitter, and max duration bounded?
4. Could the server have executed the operation even if the caller timed out?
5. Is the operation idempotent? If not, is there an idempotency key, deduplication, or status lookup mechanism?
6. Will retries duplicate emails, payments, messages, or external side effects?
7. Does retry live in one clearly owned layer, or is it multiplied across multiple layers?
8. For database errors, does each attempt start a fresh transaction?
9. Are Retry-After, cancellation, and caller deadlines respected?
10. Do metrics, logs, and tests show whether retries improve resilience or merely increase load?

If you do not yet know whether the server executed a write operation, never resend a non-idempotent request solely on the basis of a timeout.

## 12. Key Takeaways

- Retry only classified transient errors; input, authorization, and business rule errors should generally stop.
- Timeouts cap wait duration yet do not prove an operation was not executed.
- Use timeouts per dependency and an overall deadline for the use case; carry the time budget across layers.
- Exponential backoff, jitter, max attempt caps, and Retry-After prevent retry storms and overload.
- POST or write operations require an idempotency key, deduplication, or status lookup when the prior outcome is unknown.
- Store idempotency keys and results atomically; same key with different payload must be detected.
- Retrying transaction errors requires rolling back the prior attempt and re-running the entire unit of work in a new transaction.
- Place retries in the layer that understands the error and repeatability; avoid retry amplification across gateway, application, and client.
- Combine retries with timeouts, circuit breakers, bulkheads, and proper observability; test both transient failures and duplicate side effects.
