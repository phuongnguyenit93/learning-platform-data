# Attempt Limits, Exponential Backoff, and Request Budgets

In a **Spring Data Cassandra** application, an Apache Cassandra read or write operation may encounter transient errors due to busy nodes, flaky connections, timeouts, topology changes, or insufficient replicas to satisfy the required consistency level. Retrying can sometimes help an operation succeed, yet unbounded retries can escalate a minor hiccup into a widespread overload.

This lesson belongs to the **Error Handling** topic: designing controlled retries for `CassandraRepository`, `CassandraTemplate`, and CQL queries; separating retryable errors from stop conditions; and applying **attempt limits**, **exponential backoff with jitter**, **request time budgets**, and **retry traffic budgets**. These policies must pair with query-driven table design, partition keys, consistency, and paging, because retries cannot fix an inherently expensive query.

## 1. Why Are Uncontrolled Retries Harmful?

Suppose an application handles 1,000 requests/second, each reading one Cassandra row. If a transient error causes every request to immediately attempt up to three times, Cassandra may suddenly face nearly **3,000 reads/second** while its capacity is already degraded. When the client, API gateway, service, and Cassandra driver each retry independently, attempt counts multiply.

For instance, a gateway allows up to 3 service calls and the service allows up to 3 Cassandra calls. A single user request can generate up to **9 calls down to Cassandra** (excluding internal driver retries or speculative execution). Clients retrying in lockstep after a fixed delay also create synchronized traffic spikes.

Good retry design must simultaneously answer five questions:

1. **Should we retry?** Is the error likely transient and is the operation safe to re-execute?
2. **How many times?** What is the maximum number of *attempts* for a single call, including the initial try?
3. **How long should we wait?** Is there exponential backoff with jitter to avoid synchronized load spikes?
4. **Is there time left?** Does the request enforce an overall deadline so we stop retrying when results would arrive too late?
5. **Can the system afford retries?** Does every retry respect a shared traffic budget to avoid amplifying load?

## 2. Classifying Errors Before Deciding to Retry

Never configure `retry every Exception`. Evaluate **error type**, **consistency level**, **query semantics**, and **remaining time**.

| Scenario | Handling Direction | Reason |
| --- | --- | --- |
| Transient connection errors, node changes, driver cannot find a suitable node | Bounded retry possible if deadline remains and operation is safe | Selecting another connection/node may succeed; if the whole cluster is overloaded, extra retries can worsen it |
| `ReadTimeoutException` / transient read failure | Consider retrying idempotent `SELECT` with backoff | Re-reading normally causes no side effects; still avoid piling load onto hot partitions |
| `WriteTimeoutException` or lost response after write | **Indeterminate outcome**; retry only when proven idempotent or reconciliation exists | Replicas may have already written successfully without the client receiving an ACK |
| `UnavailableException`, insufficient replicas for requested consistency | Usually requires backoff and caps; if persistent, fail fast and remediate incident | Continuous retries will not conjure missing replicas |
| Cassandra overloaded, queues full, or service receives `429/503` | Slow down, limit concurrency, honor `Retry-After` if provided by protocol | Retry traffic can worsen the overload |
| Invalid CQL syntax, missing table/column, wrong bind type, permission denied | Do not retry | Errors will not clear without changing configuration, query, or permissions |
| Business validation errors, invalid payloads | Do not retry | Identical inputs will keep being rejected |
| LWT returns `[applied] = false` | Read and handle current state; do not treat as a network error | An unmet condition is a valid business outcome |

Errors like `ReadTimeoutException`, `WriteTimeoutException`, `UnavailableException`, and `DriverTimeoutException` are representative modern Java Driver categories; exact class names and automatic retry eligibility depend on driver version and configuration. A client-side timeout does not guarantee Cassandra never received or completed the operation.

**Do not automatically downgrade consistency from `QUORUM` to `ONE` on retry.** Doing so alters the API's consistency guarantees, especially for read-after-write flows or workflows needing verified data. Supporting weaker consistency must be an explicit, documented design decision.

## 3. Prerequisite: The Operation Must Be Safe to Resend

Before choosing retry counts, classify each query by **idempotency**.

| Operation Type | Safe to Retry? | Conditions to Remember |
| --- | --- | --- |
| `SELECT` by full primary key | Usually yes | Reads may return different data under concurrent writes or differing consistency; this is a valid state change, not a retry bug |
| `INSERT`/`UPDATE` setting identical values on the **same primary key** | Possible, once business effects are verified | Avoid generating new IDs per attempt; watch timestamps, TTLs, and external side effects |
| `DELETE` on the same resource | Usually yes in logical state | Account for tombstones, timestamps, and non-Cassandra business effects |
| `UPDATE counter`, accumulative mutations | Not by default | Retries can increment the counter multiple times |
| Appending to a `list` or non-idempotent write semantics | Not by default | Each replay can insert extra elements |
| `INSERT ... IF NOT EXISTS` | Can arbitrate contention | If a timeout then retry returns `[applied] = false`, the first attempt may have succeeded; read current state |
| Order creation/payment/notification dispatch | Only with deduplication keys and reconciliation | One successful Cassandra write does not mean the whole distributed workflow ran once |

In DataStax Java Driver, `setIdempotent(true)` informs the driver that the application deems the statement safe to re-execute. **The driver does not prove this on the application's behalf**; mislabeling can cause duplicate writes or corrupted data. Writes targeting the same partition key while calling `now()`, altering timestamps, refreshing TTLs, or regenerating IDs on each attempt still require separate analysis.

An essential rule: **the deduplication key must remain identical across all retries of the same logical request**. If each attempt generates a new `order_id`, retry limits will not prevent duplicate orders. For asynchronous processing, events/messages also need stable IDs so redelivery does not trigger duplicate side effects at consumers.

## 4. Attempt Limits: Counting Attempts vs. Retries

Adopt clear conventions when configuring:

- **`maxAttempts = 3`** means at most three executions: the initial attempt plus up to two retries.
- **`maxRetries = 2`** likewise means up to three total attempts if no other layer retries independently.
- Never let each layer apply uncoordinated policies. Choose one layer to own retries and calculate total actual attempts hitting Cassandra.

Limits can vary by workload:

| Workload Type | Illustrative Starting Policy | Purpose |
| --- | --- | --- |
| Synchronous read API requiring low latency | 1 initial + up to 1–2 retries | Recovers from brief blips while respecting latency |
| Write API without idempotency guarantees | No automatic retry | Prevents duplicate side effects |
| Write API with deduplication keys and reconciliation | Bounded retries within deadline | Reduces transient failures without sacrificing correctness |
| Background job able to resume later | Few immediate retries, then schedule onto retry queue | Avoids tying up threads indefinitely; tracks failed items |

These are **illustrative starting points for measurement**, not recommended defaults of Spring Data Cassandra. Appropriate limits depend on latency distribution, load, consistency, and operation correctness.

## 5. Exponential Backoff and Jitter

Immediate retries frequently fail because the underlying fault condition has not cleared. A standard waiting strategy is **exponential backoff**: wait intervals grow after each failure, capped so delays never become excessive.

With `n = 1` representing the **first retry**:

\[
d_{\mathrm{cap}}(n)=\min\left(d_{\max},d_0\,2^{n-1}\right)
\]

Where `d_0` is the base delay and `d_{\max}` is the delay cap. If all clients sleep for the exact `d_{\mathrm{cap}}(n)`, they can wake up simultaneously. Therefore, apply **full jitter**:

\[
d_{\mathrm{sleep}}(n)\sim U(0,d_{\mathrm{cap}}(n))
\]

For example, with `d_0 = 100 ms` and `d_{\max} = 800 ms`:

| Retry `n` | Wait Cap | Possible Jitter Range |
| ---: | ---: | ---: |
| 1 | 100 ms | 0–100 ms |
| 2 | 200 ms | 0–200 ms |
| 3 | 400 ms | 0–400 ms |
| 4 | 800 ms | 0–800 ms |
| 5 | 800 ms | 0–800 ms |

These values represent **randomized ranges**, not mandatory fixed delays. In load-sensitive workloads, you can enforce a sensible minimum floor to avoid near-instantaneous retries.

`Retry-After` is a signal in some HTTP protocols and intermediaries, **not a CQL header**. If an upstream service/gateway returns it, retry only after the requested delay **and only if the deadline still allows it**. If the required wait exceeds remaining time, fail the request instead of scheduling another retry.

## 6. Two Kinds of Budgets: Time and Retry Traffic

### 6.1. Per-Request Time Budget (*Request Deadline*)

Suppose an API has a **1,500 ms** response budget from the moment a request arrives. Authentication, entity mapping, connection selection, CQL execution, backoff waits, and response serialization all consume that same budget:

```text
Client deadline:        1,500 ms
  API / business logic:   200 ms
  Cassandra budget:     1,100 ms
  Response reserve:       200 ms

Within the 1,100 ms reserved for Cassandra:
  attempt #1 + backoff + attempt #2 + backoff + attempt #3
  All must finish before the remaining budget hits 0.
```

**Per-attempt timeout** bounds a single call; **deadline** bounds the entire end-to-end request. Configuring three attempts with 1-second per-attempt timeouts plus two waits can easily exceed a 1.5-second API deadline unless the overall deadline is enforced.

Rules for every attempt:

1. Compute `remaining = deadline - now` using a **monotonic** clock (such as `System.nanoTime()` in Java).
2. If `remaining <= 0`, stop immediately and return a deadline/timeout error.
3. Set `attemptTimeout = min(configuredPerAttemptTimeout, remaining)`.
4. Sleep for backoff only if that wait **plus** minimum execution time for the next attempt still fits inside the deadline.
5. Propagate remaining deadlines to downstream services where supported by protocol; cancel unneeded work if the API supports cancellation.

Do not simply sum individual layer timeouts and call that a total deadline. In chained service calls, downstream services must inherit the **remaining time budget**, never resetting the clock on arrival.

### 6.2. Retry Traffic Budget (*Retry Budget*)

Even if each request retries only twice, thousands of simultaneous failing requests can still trigger a retry storm. Maintain a **shared retry budget** for a service or dependency path, typically implemented via a token bucket or retry-rate cap.

Design example: a service handles roughly 1,000 initial attempts per minute and allocates a budget of roughly **100 extra retry attempts/minute** (10% of baseline traffic), with a small bounded burst. Every attempt from the second onward must consume a token. When tokens run dry, stop retrying and fail fast so Cassandra has breathing room to recover. These numbers are illustrative; real systems must calibrate against load and SLOs.

Do not confuse these three mechanisms:

| Mechanism | What Does It Prevent? |
| --- | --- |
| `maxAttempts` | One request repeating too many times |
| Overall deadline | One request holding resources too long |
| Retry budget / token bucket | Total retry volume amplifying system-wide traffic |

Additionally, a **concurrency limit** caps in-flight queries; it complements a retry budget rather than replacing it. When Cassandra is congested, reducing concurrent requests or bounding queues is often far more effective than raising retry counts.

## 7. Placing Retry Policies at the Right Layer

A typical call path spans multiple layers:

```mermaid
flowchart LR
    C[HTTP client] --> G[Gateway]
    G --> S[Spring Service]
    S --> D[Spring Data Cassandra / Java Driver]
    D --> DB[(Cassandra cluster)]
```

Multiple mechanisms can multiply query executions:

- HTTP client/gateway retrying the whole HTTP request;
- service-tier resilience libraries like Spring Retry or Resilience4j;
- **DataStax Java Driver** retry policies;
- driver **speculative execution**, sending extra queries on slow responses.

**Speculative execution is not a post-error retry**: it can send extra queries **in parallel** before the first attempt finishes. Actual requests hitting Cassandra can thus exceed the attempt count tracked by the service. Pay particular attention to LWTs and writes; never enable speculative execution casually for operations whose idempotency is unproven.

Designate one layer as the **owner of business-level retry policy**. If the driver is allowed to retry well-defined safe cases, account for them in your load budget; monitor driver metrics and avoid stacking two or three uncoordinated outer retry loops. At the service tier, overall deadlines and retry budgets should encompass total time spent inside the driver.

### Configuration Parameters to Know

In Java Driver 4.x, request timeouts are configured with `basic.request.timeout`; individual statements can also override timeout. Illustrative HOCON snippet for driver configuration:

```hocon
datastax-java-driver {
  basic.request.timeout = 700 milliseconds
}
```

This sets the **timeout for a single statement execution via the driver**, not the full HTTP request deadline. Actual settings may be mapped by Spring Boot into specific properties depending on version; check your project's Spring Boot / Spring Data Cassandra / driver versions before choosing configuration keys.

The driver also uses a retry policy governing CQL error handling; understand which policy is active rather than assuming the driver automatically retries every timeout. `CassandraTemplate` and `CassandraRepository` queries pass through the driver layer, so internal driver retry/timeout mechanisms apply to them.

## 8. Java Example: Reading CQL with Attempt Limits, Deadline, Backoff, and Retry Budget

This example illustrates reading **a single row by primary key**. `SELECT` queries are far better candidates for retries than writes with side effects. The code uses `CqlSession` to control per-attempt timeouts; when implementing with `CassandraRepository` or `CassandraTemplate`, the same policy can wrap data access calls at the service boundary.

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DriverException;
import com.datastax.oss.driver.api.core.DriverTimeoutException;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.servererrors.ReadTimeoutException;
import com.datastax.oss.driver.api.core.servererrors.UnavailableException;

public final class BudgetedCustomerReader {
    private static final int MAX_ATTEMPTS = 3; // Includes initial attempt.
    private static final long DEADLINE_MS = 1_100;
    private static final long PER_ATTEMPT_MS = 400;
    private static final long BASE_BACKOFF_MS = 100;
    private static final long MAX_BACKOFF_MS = 400;

    private final CqlSession session;
    private final RetryBudget retryBudget;

    // Use a shared service-level token bucket in production.
    public interface RetryBudget {
        boolean tryAcquireRetryToken();
    }

    public BudgetedCustomerReader(CqlSession session, RetryBudget retryBudget) {
        this.session = session;
        this.retryBudget = retryBudget;
    }

    public Row readById(UUID tenantId, UUID customerId) {
        long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(DEADLINE_MS);

        var query = SimpleStatement.builder("""
                SELECT tenant_id, customer_id, name
                FROM customers_by_tenant
                WHERE tenant_id = ? AND customer_id = ?
                """)
            .addPositionalValues(tenantId, customerId)
            .setIdempotent(true) // SELECT creates no side effects.
            .build();

        DriverException lastFailure = null;
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                break;
            }

            Duration attemptTimeout = Duration.ofNanos(
                Math.min(remaining,
                    TimeUnit.MILLISECONDS.toNanos(PER_ATTEMPT_MS)));

            try {
                return session.execute(query.setTimeout(attemptTimeout)).one();
                // null means row not found; not an error to retry.
            } catch (DriverException ex) {
                lastFailure = ex;
                if (attempt == MAX_ATTEMPTS
                        || !isRetryableReadError(ex)
                        || !retryBudget.tryAcquireRetryToken()) {
                    throw ex;
                }

                // attempt = 1 -> cap 100 ms; attempt = 2 -> 200 ms.
                long cap = Math.min(MAX_BACKOFF_MS,
                    BASE_BACKOFF_MS * (1L << (attempt - 1)));
                long delay = ThreadLocalRandom.current().nextLong(cap + 1);
                long remainingMs = TimeUnit.NANOSECONDS.toMillis(
                    Math.max(0, deadline - System.nanoTime()));

                // Do not sleep if budget for the next attempt is exhausted.
                if (delay >= remainingMs) {
                    throw ex;
                }
                try {
                    Thread.sleep(delay);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                        "Interrupted while waiting to retry", interrupted);
                }
            }
        }
        throw new IllegalStateException(
            "Cassandra read deadline exceeded", lastFailure);
    }

    private static boolean isRetryableReadError(DriverException ex) {
        return ex instanceof DriverTimeoutException
            || ex instanceof ReadTimeoutException
            || ex instanceof UnavailableException;
    }
}
```

**Reading the example:**

- Uses monotonic time to track the deadline; `setTimeout` is capped by remaining deadline time.
- Retries only selected transient error classes for **read queries**; all other errors are thrown immediately.
- Every retry must acquire a token from `RetryBudget`; production implementations should configure a shared token bucket with observability metrics.
- Wait durations are sampled with full jitter; once the time budget expires, execution stops.
- `Row == null` means "not found"; never retry simply because data is absent.
- This example is synchronous using `Thread.sleep`; in WebFlux/reactive pipelines, use asynchronous backoff so the event loop is never blocked.

**Limits of this example:** the classifier only illustrates three common error types. Applications must also inspect causes inside `AllNodesFailedException`, distinguish sustained overload, and capture error context before deciding to retry. The code does not count internal driver retries/speculative executions; configure and monitor those separately. For very high-latency reads, `session.execute` overhead and timeouts can consume nearly the entire deadline, so benchmark to pick sensible bounds.

## 9. For Cassandra Writes, Retries Also Require Reconciliation

For `INSERT`, `UPDATE`, or `DELETE`, timeouts can happen **after some replicas already applied the write**. Retries become safer when:

1. Resources have **stable primary keys**, never generating fresh IDs per attempt.
2. The operation sets a target state/value, or includes a completion check.
3. For the same logical request, **idempotency key** and payload remain identical.
4. When using `IF NOT EXISTS` / compare-and-set, the app distinguishes unmet conditions from execution failures and reads back state when outcomes are unclear.
5. Side effects outside Cassandra (payments, emails, messages) are protected independently.

Example order-creation API:

```mermaid
flowchart TD
    A[Receive order request + idempotency key] --> B{Result already exists for key?}
    B -->|Completed| C[Return existing result]
    B -->|Key used with different payload| X[Return conflict]
    B -->|Not yet processed| D[Claim via LWT IF NOT EXISTS]
    D -->|Claimed| E[Write order with stable order_id]
    D -->|Not claimed| F[Read current state]
    E --> G{Write verified?}
    G -->|Yes| H[Mark completed and save result]
    G -->|Unclear / timeout| I[Reconcile by order_id, safe retry when eligible]
    I --> G
    F --> B
```

Do not wrap an entire "create order + charge payment + send email" method in a blind retry loop. LWT arbitrates conditional updates on Cassandra data, but does not supply atomic cross-system transactions.

## 10. Special Cases: Paging, Heavy Queries, and Background Jobs

**Paging:** When reading multiple pages via `CassandraRepository` or CQL paging state, each page can trigger another query round-trip. Deadlines and retry budgets must span the entire multi-page fetch, not just the first page. If fetching a later page times out, retry only that page read safely with its valid paging state; avoid restarting the entire scan from scratch and causing duplicate downstream processing. Limit page count and row counts per request to avoid holding connections too long.

**Hot partitions:** Retrying queries lacking a proper partition key, using `ALLOW FILTERING`, or reading oversized partitions usually makes things worse. The real fix is aligning the data model with queries, bounding page size, and reducing concurrency; backoff only cushions short-term impact.

**Background jobs / consumers:** If the current attempt's deadline expires, requeue the message for delayed reprocessing rather than blocking threads for minutes. Track attempt counts and event IDs across executions, routing to a dead-letter queue or error inspection area past a threshold. Distinguish in-process retries during one message delivery from broker *redelivery*; both must respect idempotency.

**Protecting the cluster:** When failures spike, circuit breakers and concurrency limits can fail fast on new requests instead of hammering an overloaded Cassandra cluster with retries. During recovery, ramp traffic back up gradually so bursts do not hit simultaneously.

## 11. Observability, Alerting, and Testing

Retry policies cannot be chosen by intuition alone. Monitor at minimum:

| Metric | Meaning |
| --- | --- |
| Attempts and retries per request | Detects excessive retries and stacked retries |
| Retries by exception type, CQL operation, and consistency | Identifies which failures trigger retries; avoid labels containing sensitive data or user keys |
| Deadline-exceeded requests, retries blocked by exhausted tokens | Distinguishes brief connectivity glitches from sustained overload |
| API and CQL p50/p95/p99 latency | Checks whether retries delay successful requests |
| `Unavailable`, read/write timeouts, overload, connection failures | Tracks cluster and driver health |
| Queue depth, concurrency, in-flight requests, token bucket level | Spots budding retry storms |
| Business duplicate rate, LWT `[applied] = false`, and reconciliation tasks | Verifies correctness after timeouts/indeterminate writes |

Test scenarios to include:

1. **Transient error followed by recovery:** one read fails, the next succeeds; attempts stay within cap.
2. **Sustained failure:** all attempts fail; service stops cleanly at deadline and retry budget without hanging indefinitely.
3. **Non-retryable error:** invalid query or bad input; executes exactly one attempt.
4. **Concurrency:** hundreds of concurrent requests fail together; total retries are capped by the token bucket without exceeding target load spikes.
5. **Deadline expires right before backoff:** skips the next retry.
6. **Write succeeds but response is lost:** reconciliation detects existing resource without duplicating business effects.
7. **Multiple layers configured to retry:** measures actual queries hitting Cassandra, including driver retries and speculative execution.
8. **Paged read fails mid-stream:** preserves progress per contract without reprocessing earlier pages.
9. **Request cancellation or thread interruption:** stops waiting cleanly without leaking connections or resources.

Test in environments matching production replica counts, consistency levels, and data models: latency, partial failures, and recovery characteristics change substantially with topology.

## 12. Checklist for Spring Data Cassandra

- [ ] Classify each query (read, idempotent write, non-idempotent write, LWT, counter) before enabling retries.
- [ ] Explicitly define `maxAttempts` including the initial try; avoid multi-layer attempt multiplication.
- [ ] Use exponential backoff with jitter and a wait cap; avoid synchronized immediate retries.
- [ ] Enforce end-to-end deadlines from API to CQL; cap per-attempt timeouts to remaining time.
- [ ] Share a retry budget and concurrency limits when Cassandra degrades.
- [ ] Inspect driver retry policies and speculative execution; set `setIdempotent(true)` only when certain.
- [ ] Preserve logical/primary keys across retries; reconcile when write timeouts yield indeterminate outcomes.
- [ ] Never alter consistency levels to hide failures; prioritize fixing partition keys, paging, and heavy queries.
- [ ] Emit metrics for attempt counts, retry causes, exceeded deadlines, exhausted retry budgets, and reconciliation outcomes.
- [ ] Test transient failures, sustained outages, concurrent failure bursts, post-write timeouts, and cancellations.

**Conclusion:** A dependable retry strategy for Spring Data Cassandra combines **retry eligibility**, **bounded attempts**, **exponential backoff with jitter**, **end-to-end deadlines**, and **system retry budgets**. For Cassandra writes, it also requires idempotency and reconciliation when responses are lost. The goal of retrying is recovering from brief failures within controlled limits while protecting the cluster and data correctness during prolonged incidents.
