# Attempt Limits, Exponential Backoff, and End-to-End Budgets

## 1. When a "Harmless" Retry Stretches a Request to Tens of Seconds

An order-lookup API backed by Spring Data Couchbase hits a brief network blip. A developer adds retries:

```java
// DO NOT DO THIS: infinite retries with no overall deadline.
while (true) {
    try {
        return repository.findById(orderId).orElseThrow();
    } catch (RuntimeException anyError) {
        Thread.sleep(100);
    }
}
```

What can go wrong?

- Each KV lookup carries **its own timeout**; five 2-second waits are no longer a 2-second HTTP request.
- The Couchbase Java SDK may **already have retried internally**, then the Service retries, and then the gateway/HTTP client retries the entire request.
- When the cluster is overloaded, hundreds of requests retrying immediately in sync trigger a **retry storm**, prolonging the outage.
- `catch (RuntimeException)` swallows permission denials, missing documents, `@Version` conflicts, and invalid SQL++ syntax; none of these vanish by sleeping longer.
- For order-creation or payment commands, the server may **already have committed** while the client timed out. Retrying with a new ID executes the business effect twice.
- A SQL++ query hitting a lagging secondary index will not magically outrun scan consistency through rapid retries.

In the **Error Handling** chapter of the **SPRING_DATA_COUCHBASE** module, we learn to design **attempt limits, exponential backoff, and overall budgets** (*retry limit, exponential backoff, end-to-end budget*). The running context is the document access layer using Spring Data repositories, `CouchbaseTemplate`, Java SDK KV/SQL++, CAS, transactions, TTL, and reactive APIs.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish `attempt` from `retry`, and **per-operation** timeouts from **end-to-end request** deadlines.
2. Select bounded attempt counts, exponential backoff with jitter, and delay caps.
3. Calculate overall budgets covering processing, queuing, timeouts, retry delays, and downstream calls.
4. Understand Java SDK `BestEffortRetryStrategy`, `RetryReason`, `ErrorContext`, timeout ambiguity, and where additional app retries fit.
5. Separate transient failures from non-retryable errors—especially `DocumentExists`, `DocumentNotFound`, CAS mismatches, and ambiguous transaction commits.
6. Implement retries in blocking Spring MVC/Java and Reactor `retryWhen` without duplicating side effects.
7. Measure retry amplification and deadline exhaustion, and test with fault injection, circuit breakers, and load.

> **Scope:** Java 17+, Spring Data Couchbase with a compatible Spring Boot BOM, Couchbase Java SDK 3.x, and current Reactor. Example timeouts are illustrative, **not optimal defaults for every cluster**. Depending on SDK and Spring Data versions, exceptions may be translated or wrapped; verify exact dependencies and runtime behavior. Code blocks illustrate individual components rather than a single paste-ready project file.

## 2. Three Retry Loops That Can Stack Together

```mermaid
flowchart LR
    CLIENT["Mobile/HTTP client\nretries entire HTTP call"]
    GATE["Gateway\ntimeout/retry"]
    SERVICE["Order Service\napplication retry"]
    SDK["Couchbase SDK\nautomatic retry"]
    DB["Couchbase\nKV / SQL++"]
    CLIENT --> GATE --> SERVICE --> SDK --> DB
```

| Tier | What drives retry decisions? | What does it know about business logic? | Risk |
| --- | --- | --- | --- |
| **SDK** | Request phase, `RetryReason`, operation idempotence, timeout | Does not know "create order once" | May already have consumed nearly the whole timeout before returning error |
| **Service/application** | Domain command, translated errors, idempotency, deadline | Knows action and state machine | Resetting deadline per attempt or retrying ambiguous mutations |
| **Gateway/client** | HTTP status, network timeout, `Retry-After`, user action | Usually unaware of DB commit state | Resending entire workflow and duplicating side effects |

If each layer allows up to 3 attempts, backend calls in the worst case **multiply** rather than adding as `3+3+3`. Actual counts also depend on internal SDK retries and cancellation. Sound design assigns **retry ownership** and propagates deadlines top-down instead of letting every layer start fresh timers.

### 2.1. Consistent terminology

| Term | Exact meaning |
| --- | --- |
| `attempt` | One execution of the operation/publisher by the app; the first call counts too |
| `retry` | An attempt **after** the initial failure |
| `maxAttempts = 3` | At most **3 attempts = 1 initial + 2 retries** |
| `maxRetries = 2` | At most **2 repetitions**, usually 3 attempts total |
| Per-attempt timeout | Maximum time one SDK call may wait |
| Total request budget | Limit for the entire path, including all attempts, delays, and processing |
| Deadline | Cutoff timestamp when execution must stop, preferring monotonic duration |
| Backoff | Wait interval between two attempts |
| Jitter | Randomization preventing synchronized retries across clients |
| Idempotency | Resending the same command never multiplies **business effects** |
| Retryability | Conditions under which retrying an error/operation is safe and likely to help |

**Reactor warning:** `Retry.backoff(2,...)` permits **two retries**, not two total attempts. In `for (attempt=1;attempt<=maxAttempts;...)`, `maxAttempts` counts total attempts. Mixing the two conventions unintentionally inflates traffic.

### 2.2. Safe retries depend on more than just the exception

Every retry decision must pass four checks:

1. **Can the error clear quickly?** A transient network glitch differs from a validation error.
2. **Is re-sending safe?** GET/read-only queries differ sharply from `counter += 1` or charging a card.
3. **Do attempts and time remain?** If 20 ms remain while planned backoff is 100 ms, stop.
4. **Can infrastructure recover with another try?** If a circuit breaker is open or the cluster is shedding load, retrying worsens the outage.

```mermaid
flowchart TD
    START["Attempt failed"]
    TRANSIENT{"Error on retryable allowlist?"}
    SAFE{"Operation safe to retry / deduplicated?"}
    LIMIT{"Attempts + total budget left?"}
    HEALTH{"Circuit/bulkhead allows?"}
    WAIT["Backoff + jitter, clamped to budget"]
    RETRY["Next attempt"]
    STOP["Do not retry: classify outcome / fail"]
    START --> TRANSIENT
    TRANSIENT -->|No| STOP
    TRANSIENT -->|Yes| SAFE
    SAFE -->|No/unknown| STOP
    SAFE -->|Yes| LIMIT
    LIMIT -->|No| STOP
    LIMIT -->|Yes| HEALTH
    HEALTH -->|No| STOP
    HEALTH -->|Yes| WAIT --> RETRY
```

## 3. Attempt Limits: Absorb Transients Without Masking Bugs

A starter policy for an ID-based read API:

```text
operation: GET Order by document key (read-only)
maxAttempts: 3 (1 original + 2 retries)
retryable: classified transient faults, never retry NOT_FOUND
baseBackoff: 40 ms
maxBackoff: 200 ms
jitter: full jitter
totalBudget: 900 ms
perAttemptSdkTimeout: min(remainingBudget, 350 ms)
```

These numbers **illustrate how parameters work together**, not universal recommendations. An SDK call may wait/retry up to ~350 ms; if the service receives an error and remaining budget cannot support a second round, **stop**. Tune numbers using measured p95/p99 latencies, SLOs, replicas/indexes, network hops, and durability.

### 3.1. Why never "retry every error three times"?

| Error group | Retry same operation? | Handling |
| --- | --- | --- |
| Invalid input validation, missing fields | **No** | Return `400/422` per API contract |
| Missing tenant/role permission | **No** | Return `403/404` per policy |
| `DocumentNotFoundException` on GET | **Not by default** | `404` or fallback when business polls for eventual appearance |
| `DocumentExistsException` on insert | **No auto-retry** | Inspect key/fingerprint to distinguish duplicates/replays |
| CAS/optimistic-lock conflict | **Conditionally** | Reload, verify invariants and fresh CAS; never repeat stale `save(entity)` |
| SQL++ syntax error / missing index | **No default retry** | Fix query/index; delays only hide bugs |
| `UnambiguousTimeoutException` | Possible if **op safe + budget remains** | Inspect conditions, SDK context, and policy |
| `AmbiguousTimeoutException` on mutation | **Never retry blindly** | Reconcile via stable document/command ID, CAS/receipt |
| `TransactionCommitAmbiguousException` | **Do not assume failure** | Check outcome by key/receipt; return `PENDING` if needed |
| Rate limiting / throttling / overload | Conditionally, cautiously | Honor `Retry-After`, backoff/jitter, retry budgets |
| Transient network / open circuit | Depends on request phase and SDK retries | Shed load and monitor; avoid catch-alls |

Never define a global `retryFor={Exception.class}` across all repository methods. `GET`, `INSERT`, `UPDATE with CAS`, `SQL++ SELECT`, `SQL++ UPDATE`, and distributed transactions carry **different retry semantics**.

### 3.2. Small attempt limits still need deadlines

```text
Attempt 1: 2.5 s (SDK KV timeout)
Backoff 1: 0.2 s
Attempt 2: 2.5 s
Backoff 2: 0.4 s
Attempt 3: 2.5 s
-----------------
Total:     8.1 s
```

An API targeting a 1-second response breaches its budget even with finite `maxAttempts=3`. **An attempt cap is not a time cap.**

## 4. Exponential Backoff and Jitter

For retry index `k` (starting at 0 for the first retry), exponential backoff without jitter is:

\[
D_k = \min(D_{max}, D_{base} \times 2^k)
\]

For example, with `D_base=100ms` and `D_max=800ms`:

| Retry # | k | Max backoff before jitter |
| --- | ---: | ---: |
| 1 | 0 | 100 ms |
| 2 | 1 | 200 ms |
| 3 | 2 | 400 ms |
| 4 | 3 | 800 ms |
| 5 | 4 | 800 ms (capped) |

**Never grow unboundedly**: computing `base * 2^attempt` in integers without a cap overflows into negative or huge delays. Cap `maxBackoff` and `maxAttempts` before multiplying.

### 4.1. Why add jitter?

When a node or cluster blips:

```text
1000 requests fail together
retry after 100 ms -> 1000 requests hit together
retry after 200 ms -> 1000 requests hit together
retry after 400 ms -> 1000 requests hit together
```

Without jitter, all clients march in lockstep, creating a **thundering herd**. With *full jitter*:

\[
W_k \sim U(0, D_k)
\]

Each request draws a random delay from 0 up to the retry's ceiling. Alternatives include *equal jitter* and *decorrelated jitter*, each with distinct distributions. Pick one tested variant rather than mixing unmonitored strategies.

### 4.2. Backoff is part of the budget

Suppose 120 ms remain before the deadline and jitter draws 150 ms. **Never sleep 150 ms** and only then discover the deadline passed. Stop before retrying, or clamp the delay and attempt again only if enough useful execution time remains.

A straightforward algorithm:

```text
remaining = deadline - now
if remaining <= minimumUsefulAttemptTime: stop
delay = min(jitteredBackoff, remaining - minimumUsefulAttemptTime)
if delay < 0: stop
wait(delay)
then recheck remaining and call SDK with timeout <= remaining
```

When many workers fail simultaneously due to backend overload, `minBackoff` should not always be 0; *full jitter* can draw values near zero, so weigh load protection and set a sensible floor per service.

## 5. Overall Budgets: One Deadline for the Whole Workflow

A single request may traverse auth, Couchbase KV, SQL++, and another HTTP call. Total cost:

\[
T_{total} =
T_{queue} + T_{auth} + \sum_{i=1}^{N}T_{attempt,i}
+ \sum_{j=1}^{N-1}T_{backoff,j}
+ T_{other} + T_{response}
\]

Requirement:

\[
T_{total} \leq B_{request}
\]

Here `B_request` is the **end-to-end** budget derived from caller SLOs/contracts—not the sum of default SDK operation timeouts.

### 5.1. Three boundaries to coordinate

| Boundary | Example | Relationship |
| --- | --- | --- |
| HTTP/gateway deadline | 1500 ms | Outermost limit; leave headroom to send error responses |
| Application request budget | 1200 ms | Tighter than HTTP limit to cover serialization/response |
| Per-operation SDK timeout | max 450 ms, **clamped to remaining time** | Never exceeds remaining budget |
| Transaction expiry | per transaction config/use case | Must coordinate with application budget |
| Retry delays | cumulative within 1200 ms | No separate unbounded budget |

Create one deadline at the **entrypoint** (or accept a validated upstream deadline) and pass **remaining time** down through layers. Never construct a fresh 1200 ms budget inside each Service/Repository call—doing so lets three sequential downstream calls stretch to 3600 ms.

### 5.2. Use a monotonic clock for intervals

`Instant.now()` works well for logging and business expirations; short duration budgets should use **monotonic elapsed time**, such as `System.nanoTime()`, since wall clocks can jump due to NTP or OS adjustments.

```java
import java.time.Duration;

public final class RequestBudget {
    private final long startNanos = System.nanoTime();
    private final long totalNanos;

    public RequestBudget(Duration total) {
        if (total.isZero() || total.isNegative()
                || total.compareTo(Duration.ofDays(1)) > 0) {
            throw new IllegalArgumentException("Invalid budget");
        }
        totalNanos = total.toNanos();
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - startNanos;
        long left = Math.max(0L, totalNanos - elapsed);
        return Duration.ofNanos(left);
    }

    public boolean expired() {
        return remaining().isZero();
    }

    public Duration forAttempt(Duration attemptLimit) {
        Duration left = remaining();
        if (left.isZero()) {
            throw new RetryBudgetExceededException();
        }
        return left.compareTo(attemptLimit) < 0
                ? left : attemptLimit;
    }
}
```

`RetryBudgetExceededException` is an application-defined exception. Bounding budgets under one day avoids edge-case overflows on `System.nanoTime()` subtraction; in production, abstract behind a `Ticker`/monotonic clock so unit tests do not depend on wall time.

**Subtle detail:** create `RequestBudget` **once at the request entrypoint**, and pass that instance or remaining deadline to downstream calls. Re-instantiating it inside `retryWhen` or a retry callback resets the clock repeatedly.

### 5.3. Concrete numbers: budgeting a GET Order call

```text
Total request budget: 1000 ms
Authorization/validation: 100 ms
Remaining: 900 ms

KV GET attempt #1: 300 ms (timeout)
Random backoff #1: 40 ms
Remaining: 560 ms
KV GET attempt #2: 350 ms (timeout)
Remaining: 210 ms
Random backoff #2: 80 ms
Remaining: 130 ms
KV GET attempt #3: 100 ms (success)
Response serialization: 30 ms
Total: 1000 ms
```

This illustrates budget accounting across components, not universal timeout values. If serialization needs at least 30 ms, **never spend all 1000 ms** on data access. Each attempt uses `min(perAttemptCap, remaining - reserve)` when the SDK supports per-operation timeouts.

### 5.4. One deadline, multiple parallel downstream branches

If a service runs `Mono.zip(profileCall, orderCall)`, total time is not the sum of parallel latencies, yet **both branches still share the same deadline**. If one branch fails and renders the workflow moot, cancel siblings if allowed by contract; for dispatched mutations, **cancellation never implies server rollback**. Rely on cancellation only for read-only calls or idempotent/reconciled mutations.

## 6. The Java SDK Already Retries: Do Not Stack Unnecessary Loops

Couchbase Java SDK 3.x has built-in retries. Normally the SDK uses `BestEffortRetryStrategy` to retry **eligible requests and reasons** until success or timeout. The SDK tracks `RetryReason` and request lifecycle state rather than blindly resending every exception.

```mermaid
sequenceDiagram
    participant APP as Order Service
    participant SDK as Java SDK
    participant DB as Couchbase
    APP->>SDK: collection.get(key, timeout=400ms)
    SDK->>DB: Dispatch attempt 1
    DB--xSDK: Network/transient failure
    Note over SDK: SDK evaluates RetryReason and idempotence
    SDK->>DB: Internal retry if safe and within timeout
    DB-->>SDK: Result or timeout
    SDK-->>APP: Single operation outcome
    Note over APP: Consider app retry only if policy allows
```

### 6.1. `RetryStrategy` is not "retry everything"

The SDK distinguishes stages:

1. **Pre-dispatch:** could not send yet; certain failures can retry with zero side effects.
2. **Dispatched:** request went on the wire; if the response is lost, the server may have applied the mutation.
3. **Response arrived:** server returned an error or success; SDK decides using error codes and retry reasons.

Idempotence matters most **post-dispatch with unknown outcome**. The SDK lacks domain context to know whether a `POST /orders` shares a command ID or an `upsert` would clobber another writer. Never **override the default `RetryStrategy` to unconditionally retry non-idempotent operations**.

### 6.2. Configuring SDK timeouts by role

Java SDK example:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.ClusterOptions;
import java.time.Duration;

Cluster cluster = Cluster.connect(
        connectionString,
        ClusterOptions.clusterOptions(username, password)
            .environment(env -> env
                .timeoutConfig(timeout -> timeout
                    .kvTimeout(Duration.ofMillis(500))
                    .queryTimeout(Duration.ofSeconds(3))
                )
            )
);
```

These are **illustrative settings**. In the Java SDK, default `kvTimeout` is typically **2.5 seconds** and default `queryTimeout` is **75 seconds** per current client-settings docs; profiles, system properties, or app configs may override them. Enhanced-durability KV uses `kvDurableTimeout`, and other services have dedicated timeouts. **Never tweak global defaults randomly** just because a `TimeoutException` appeared in logs; investigate networking, load, indexes, topology, and SLOs.

Per-operation timeout for GET:

```java
import static com.couchbase.client.java.kv.GetOptions.getOptions;

Duration attemptTimeout =
        requestBudget.forAttempt(Duration.ofMillis(350));
var result = collection.get(
        documentId, getOptions().timeout(attemptTimeout));
```

Per-operation timeout for SQL++ SELECT:

```java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

Duration queryAttemptTimeout =
        requestBudget.forAttempt(Duration.ofMillis(600));
var result = cluster.query(
        "SELECT META(o).id AS id, o.status " +
        "FROM `shop`.`sales`.`orders` AS o " +
        "WHERE o.tenant_id = $tenantId AND META(o).id = $id",
        queryOptions()
            .parameters(com.couchbase.client.java.json.JsonObject.create()
                    .put("tenantId", trustedTenantId)
                    .put("id", documentId))
            .readonly(true)
            .timeout(queryAttemptTimeout));
```

`requestBudget`, `collection`, `cluster`, and `documentId` are adapter dependencies; `trustedTenantId` comes from authorization, never unchecked request input. `readonly(true)` tells the SDK the query is read-only so it can apply idempotent retry handling per SDK version; **never set `readonly(true)` on `UPDATE`/`DELETE`**. Verify SQL++ parameters, consistency, indexes, and actual exception classes.

### 6.3. Separating ambiguous and unambiguous timeouts

The SDK defines two key classes:

```java
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
```

| Type | What SDK can conclude | What the app should do |
| --- | --- | --- |
| `UnambiguousTimeoutException` | SDK has grounds to know the operation **caused no side effects** | Safe to retry the operation if budget/attempts remain |
| `AmbiguousTimeoutException` | May have caused side effects without confirmation | **Never retry mutations blindly**; reload/reconcile by key/command |
| `RequestCanceledException` | SDK canceled per dispatch policy | Inspect reason and request phase; never assume transient |
| `DocumentExistsException` | Insert-only hit an existing key | Check owner/fingerprint; not a network transient |
| `DocumentNotFoundException` | Key missing per operation | Do not treat as a retryable infrastructure fault by default |

**Even an unambiguous timeout is no blank check to retry everything.** It describes only that **specific operation**; earlier steps in an API request may already have caused side effects. If step 1 wrote the Order and step 2 hit an unambiguous query timeout, retrying the **entire** create workflow with a new UUID is still wrong.

### 6.4. `ErrorContext` is for diagnostics, not replacing policies

The SDK attaches `ErrorContext` to many `CouchbaseException`s; fields like `requestType`, `retryReasons`, `retried`, `timeoutMs`, `lastDispatchedTo`, `service`, and timings reveal whether timeouts came from queues, endpoints, Query/Index Service, or networks.

```java
import com.couchbase.client.core.error.CouchbaseException;

try {
    return collection.get(documentId);
} catch (CouchbaseException error) {
    // SDK may provide error.context() for diagnostics.
    // Log only sanitized requestId, operation, retry count/timings.
    // Avoid logging full document IDs/emails/SQL++ parameters.
    throw error;
}
```

`error.context()` may be null on some exceptions. **Never parse exception strings** to drive retries off unstable `retryReasons`; rely on versioned APIs and exception types while keeping context in observability. Specific `RetryReason` values are volatile per SDK docs.

### 6.5. Customizing `RetryStrategy` is an advanced infrastructure decision

The SDK allows custom `RetryStrategy` per environment or per request:

```java
import static com.couchbase.client.java.kv.GetOptions.getOptions;

var result = collection.get(
        documentId, getOptions().retryStrategy(customStrategy));
```

SDK docs recommend keeping defaults for most cases; if customizing, extend `BestEffortRetryStrategy` on specific `RetryReason`s rather than reimplementing everything, and **never block** inside `shouldRetry` (hot path). Custom strategies must never retry dispatched non-idempotent mutations simply to chase availability.

Layering application retries over `BestEffortRetryStrategy` means **each application attempt can enclose multiple SDK dispatches**. When tracking `retry_attempts`, separate **SDK internal retries**, **Service attempts**, and HTTP retries so one number isn't misread as total load.

## 7. Decision Map for KV, SQL++, and Spring Data

### 7.1. GET/lookup and `readonly` SELECT

- `collection.get`, `exists`, `lookupIn`: read operations, generally retryable on genuine transient failures **within deadlines**.
- `repository.findById`: uses KV per mapping; missing documents return empty, **not backoff errors**.
- SQL++ `SELECT`: set `readonly(true)` for genuinely read-only queries. A 75s default query timeout does not mean an app with a short caller budget should wait 75s per attempt.
- When SQL++ misses a newly written Order due to index lag, choose an appropriate scan consistency (`REQUEST_PLUS` or mutation-state) **instead of looping 100 SELECTs**.
- `REQUEST_PLUS` trades latency for index catch-up within your request budget. Return `202/PENDING` or read KV by key when freshly created state is needed.

### 7.2. `INSERT`: create-only and retries of the same command

```text
Order create with command K:
  stable document key = order::<tenant>::<K>
  first insert -> succeeds (maybe response lost)
  retry with SAME key -> DocumentExistsException
```

`DocumentExistsException` does not mean "retry after 100ms"; it may be **proof an earlier attempt created the resource**, or another command collided on the key. Read the receipt/entity by trusted key, verify tenant/actor/payload fingerprint, and either replay the result or return conflict.

When the SDK throws `AmbiguousTimeoutException` on an insert, **never generate a new ID** and blindly re-insert. Reconcile using the stable key and deduplication retention window; if proof is lacking, return `UNKNOWN/PENDING`.

### 7.3. `UPDATE` with CAS/`@Version`

```java
// Single read-update-write cycle.
OrderDocument current = repository.findById(orderKey)
        .orElseThrow(OrderNotFoundException::new);

domainPolicy.assertCanEdit(current, authorizedScope);
current.setShippingNote(newNote);
repository.save(current); // @Version protects CAS.
```

In Spring Data Couchbase, optimistic locking uses CAS metadata via `@Version`; write conflicts can throw `OptimisticLockingFailureException`.

A **proper retry** **reloads** the latest document, re-checks permissions and the state machine, and recomputes the change:

```text
CAS conflict:
  load fresh entity
  -> check tenant + authorization
  -> check lifecycle/current state
  -> recompute intended mutation
  -> save with new CAS
```

A **wrong retry** calls `repository.save(oldEntity)` repeatedly with the stale CAS, or drops CAS to upsert over another user's edits. When clients supply `If-Match`, contracts often return `412` rather than auto-retrying stale updates; never classify CAS conflicts as universally transient.

### 7.4. Sub-document `counter += 1` and non-idempotent ops

An atomic counter increment on a document can still execute **twice** if the client retries the command after a timeout. `mutateIn`/counter atomicity prevents races within one execution, **not** "once per command across retries".

When increments carry business meaning, pair:

- A stable `commandId` and receipt/inbox for deduplication.
- The increment and applied marker **inside one transaction** or single-document CAS where scale allows.
- Outcome reconciliation on ambiguous timeouts; never retry `+1` solely from HTTP 5xx.

The same applies to array appends, emails, and payment charges.

### 7.5. SQL++ mutations and transactions

SQL++ `UPDATE`/`DELETE` are not reads. A single query can modify multiple documents; repeating the statement after a timeout can double-apply `counter += 1` or delete newer records.

- Use explicit **predicate preconditions**, business command IDs, and mutation tokens/versions as needed.
- For atomic multi-document changes, use Couchbase transactions where appropriate, separating **internal SDK transaction retries** from app retries.
- Never set `readonly(true)` on mutating queries.
- Never allow a 75s query timeout **per retry** when overall request budget is a few seconds.
- Check indexes, Query Service health, and plans on slow scans/sorts: retries never fix bad index designs.

### 7.6. TTL/expiry and retries

Re-running `upsert`/replace with the same body changes CAS and can reset expiry unless preserving TTL; timeout retries can accidentally **extend session lifetimes**.

If a `PROCESSING` receipt has a TTL while a worker sleeps in backoff, expiring that TTL allows a retry to treat the same key as **a brand-new command** unless retention policies guard against it. Receipt TTLs must exceed promised retry/delivery horizons. Use `preserveExpiry` and CAS per server version and lifecycle policy, not guesswork from exceptions.

Never "retry GET until TTL appears"; expiry is storage lifecycle metadata, and expired records simply cease to exist.

## 8. Blocking Java Pattern: Bounded Attempts + Monotonic Budget + Full Jitter

In synchronous services (Spring MVC, batch workers), the app occasionally has context to retry after the SDK gives up. Write **one small loop with specific exception filtering and no deadline resets**.

### 8.1. KV read adapter with max three attempts

```java
package com.example.shop.orders.persistence;

import com.couchbase.client.core.error.UnambiguousTimeoutException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import static com.couchbase.client.java.kv.GetOptions.getOptions;

public final class BoundedOrderKvReader {
    private static final int MAX_ATTEMPTS = 3;
    private static final Duration MAX_ATTEMPT_TIMEOUT =
            Duration.ofMillis(250);
    private static final Duration RESERVED_FOR_RESPONSE =
            Duration.ofMillis(30);

    private final Collection orders;

    public BoundedOrderKvReader(Collection orders) {
        this.orders = orders;
    }

    public GetResult get(String trustedDocumentId, RequestBudget budget) {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            Duration left = budget.remaining();
            if (left.compareTo(RESERVED_FOR_RESPONSE) <= 0) {
                throw new RetryBudgetExceededException();
            }

            Duration forSdk = min(
                    MAX_ATTEMPT_TIMEOUT,
                    left.minus(RESERVED_FOR_RESPONSE));

            try {
                return orders.get(
                        trustedDocumentId,
                        getOptions().timeout(forSdk));
            } catch (UnambiguousTimeoutException transientReadTimeout) {
                if (attempt == MAX_ATTEMPTS) {
                    throw transientReadTimeout;
                }

                // attempt=1: cap 40 ms; attempt=2: cap 80 ms.
                long capMillis = Math.min(
                        200L, 40L * (1L << (attempt - 1)));
                long jitterMillis = ThreadLocalRandom.current()
                        .nextLong(capMillis + 1);

                long budgetAfterReserveMillis =
                        budget.remaining().minus(RESERVED_FOR_RESPONSE)
                                .toMillis();
                if (budgetAfterReserveMillis <= jitterMillis) {
                    throw new RetryBudgetExceededException(
                            transientReadTimeout);
                }

                try {
                    Thread.sleep(jitterMillis);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new RetryInterruptedException(interrupted);
                }
            }
        }
        throw new IllegalStateException("Unreachable branch");
    }

    private static Duration min(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }
}
```

`RequestBudget` was defined in section 5; `RetryBudgetExceededException` and `RetryInterruptedException` are **project-defined application exceptions**. This example deliberately retries only `UnambiguousTimeoutException` on **KV GET** so it never catches mutations; never catch generic `CouchbaseException`. Without genuine app-level recovery logic, **letting the SDK handle retries and failing cleanly** is often simpler and safer than adding this outer loop.

**Limitations of this sample:**

- Backoff uses full jitter capped at 200 ms; bit shifts stay safe because `MAX_ATTEMPTS=3`. In general policies, cap before shifting/multiplying.
- `Thread.sleep` suits **blocking** paths or managed worker pools only; never call it on Reactor/event-loop threads.
- After sleeping, the next iteration re-checks `remaining` before calling the SDK.
- `left.minus(RESERVED_FOR_RESPONSE)` runs only after confirming `left > reserve`.
- When failing for budget exhaustion, preserve the **most recent cause** for diagnostics without leaking Couchbase contexts or raw IDs to HTTP clients.
- Because the SDK may already have retried inside 250 ms, this loop can still multiply dispatches up to three calls. Inspect `ErrorContext` and drop the service loop if it does not improve availability.

### 8.2. Service reads must pass the same budget down to adapters

```java
public OrderResponse getOrder(
        AuthenticatedActor actor,
        String requestedTenant,
        String publicOrderId,
        RequestBudget requestBudget) {

    AuthorizedTenantScope scope = membership.authorize(
            actor, requestedTenant, "ORDER_READ");
    String key = OrderKeys.documentId(
            scope.tenantId(), publicOrderId);

    var kvResult = boundedReader.get(key, requestBudget);
    var body = kvResult.contentAsObject();

    if (!scope.tenantId().equals(body.getString("tenant_id"))) {
        throw new OrderNotFoundException();
    }
    resourcePolicy.assertCanRead(scope, body);
    return responseMapper.map(body);
}
```

This assumes `AuthenticatedActor`, `AuthorizedTenantScope`, `membership`, `OrderKeys`, and `resourcePolicy` are defined in your project. Never let retries escalate permissions: base authorization on verified identity and re-check as required. KV reads must still verify `tenant_id` **inside the document**, not merely derive keys by tenant.

### 8.3. Do not slow callers down with useless retries

If the SDK already exhausted the budget because no endpoint was available, **failing fast** beats sleeping and retrying. Background batch/backfill jobs lacking interactive latency constraints can use longer budgets, paired with concurrency caps, queues, checkpoints, and cancellation. **Never share one retry policy between a 1-second HTTP GET and a 2-hour import.**

## 9. Reactive `retryWhen`: Limits, Backoff, Jitter, and Total Timeout

In WebFlux, Reactor provides `Retry.backoff`, `maxBackoff`, `jitter`, `filter`, `doBeforeRetry`, and `onRetryExhaustedThrow`. These operators compose publishers without blocking threads to sleep.

### 9.1. GET example with two retries and a request budget

```java
package com.example.shop.orders.persistence;

import com.couchbase.client.core.error.UnambiguousTimeoutException;
import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.java.kv.GetResult;
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;
import static com.couchbase.client.java.kv.GetOptions.getOptions;

public final class ReactiveBoundedOrderReader {
    private final ReactiveCollection orders;

    public ReactiveBoundedOrderReader(ReactiveCollection orders) {
        this.orders = orders;
    }

    public Mono<GetResult> get(
            String trustedDocumentId, RequestBudget budget) {
        return Mono.defer(() -> {
            Duration totalLeft = budget.remaining();
            if (totalLeft.compareTo(Duration.ofMillis(30)) <= 0) {
                return Mono.error(new RetryBudgetExceededException());
            }

            Mono<GetResult> eachAttempt = Mono.defer(() -> {
                Duration left = budget.remaining();
                if (left.compareTo(Duration.ofMillis(30)) <= 0) {
                    return Mono.error(new RetryBudgetExceededException());
                }

                Duration maximum = Duration.ofMillis(250);
                Duration forSdk = left.minusMillis(30);
                if (forSdk.compareTo(maximum) > 0) {
                    forSdk = maximum;
                }

                return orders.get(
                        trustedDocumentId, getOptions().timeout(forSdk));
            });

            return eachAttempt
                .retryWhen(Retry.backoff(
                        2, Duration.ofMillis(40))
                    .maxBackoff(Duration.ofMillis(200))
                    .jitter(0.5)
                    .filter(error ->
                        error instanceof UnambiguousTimeoutException)
                    .onRetryExhaustedThrow((spec, signal) ->
                        signal.failure()))
                // Outermost operator covers all attempts + backoffs.
                .timeout(totalLeft);
        });
    }
}
```

`ReactiveCollection` comes from `collection.reactive()`; `getOptions().timeout` bounds each SDK call. **`Retry.backoff(2,...)` means two retries, at most three subscriptions total.** Because `timeout(totalLeft)` sits **after `retryWhen`**, it bounds the entire pipeline including delays; placing `timeout` only inside `eachAttempt` leaves total duration unbounded.

**Key points:**

- `RequestBudget` is created at the entrypoint and passed down; `get` shares that budget across all retries.
- After every backoff, `Mono.defer` reads the **updated remaining budget** before calling the SDK.
- When `timeout` fires, Reactor emits `java.util.concurrent.TimeoutException`; that is the **outer publisher** timing out, not necessarily an SDK `AmbiguousTimeoutException`.
- For read-only GETs, cancelling on timeout causes no side effects. **Never copy this pipeline onto non-idempotent mutations**; subscriber cancellation does not prove the server aborted.
- `.jitter(0.5)` follows Reactor's `RetryBackoffSpec` factor definition, **which differs from Section 4's full jitter `U(0,D)`**. Test jitter settings and measure load.
- `onRetryExhaustedThrow` surfaces the final error instead of a retry-exhausted wrapper; that helps error mapping while **dropping the retry-exhausted marker**. Record separate metrics/outcomes to distinguish exhausted retries from first-attempt failures.
- `maxBackoff`/random delays still burn budget; if very little time remains, `Mono.timeout` may cancel before the next retry fires.

### 9.2. Misordering operators resets the budget

```java
// Wrong if intending to cap all three attempts together:
source.timeout(Duration.ofMillis(300))
      .retryWhen(Retry.backoff(2, Duration.ofMillis(50)));
```

Every re-subscription gets a **fresh 300 ms timeout**, so attempts plus backoffs can far exceed 300 ms. To cap both per-attempt and total duration:

```java
source.timeout(Duration.ofMillis(300)) // per attempt
      .retryWhen(retryPolicy)            // attempts and delays
      .timeout(Duration.ofMillis(800));  // entire pipeline
```

When using this pattern, `retryPolicy.filter` must accurately inspect the **per-attempt timeout** exception (potentially `java.util.concurrent.TimeoutException`) and operation safety—never open retries for ambiguous mutations simply because Java's timeout is a different class.

### 9.3. Never retry after an `onErrorResume` that swallows errors into empty

```java
// Wrong: hides exceptions and convinces callers the document is missing.
return reactiveCollection.get(documentId)
        .onErrorResume(error -> Mono.empty())
        .retryWhen(Retry.max(2));
```

Once an error becomes completion, `retryWhen` sees no failure. Turning timeouts into "not found" corrupts semantics and produces false missing data. Use `onErrorResume(DocumentNotFoundException.class, ...)` only for explicit business fallbacks, keeping transient/unknown errors on their proper path.

### 9.4. Treat `RetryBackoffSpec` as an immutable template

Reactor's `RetryBackoffSpec` uses **copy-on-write**, allowing a shared baseline template customized with per-operation `filter`/tags. However, **never reuse mutable request payloads or query parameter maps** across subscriptions:

```text
Reusable: RetryBackoffSpec template, immutable SQL++ string
Per request: AuthorizedTenantScope, commandId, RequestBudget
Per subscription: mutable Query/params, current remaining deadline
```

Especially avoid `ThreadLocal<tenantId>` in WebFlux; Reactor Context carries metadata, while authorization must still verify principals/memberships explicitly.

## 10. Spring Data, Spring Retry, and `@Retryable`

A service-level retry annotation looks convenient, yet easily hides bugs:

```java
// Do NOT copy this into production by default.
@Retryable(maxAttempts = 5, retryFor = Exception.class)
public OrderDocument createOrder(...) {
    // Fails to separate validation, CAS, ambiguous commits, or
    // duplicate documents.
}
```

Spring Retry's `@Retryable` (when Spring Retry and AOP are configured) defines `maxAttempts` as **total attempts**, unlike Reactor's `Retry.backoff(maxRetries,...)`. Interception also depends on proxies and self-invocation; never skip tests assuming annotations work automatically.

### 10.1. Place retries at the "meaningful operation" level, not on every repository

A read path can retry inside a budgeted adapter. A `ChangeOrderAddress` command hitting a CAS conflict must retry the **entire read-check-change-save cycle**, not `repository.save(staleEntity)` in isolation. A multi-step `CreateOrder` needs stable keys, idempotency receipts, transactions/outboxes, and reconciliation—**never retry an entire Controller method** on timeout.

**Rule:** if retrying requires reloading state, re-checking authorization, verifying idempotency, or recomputing a domain command, place it in the **application service** or a **domain-aware operation** instead of annotating raw repository methods.

### 10.2. Verify exception translation

Spring Data repositories may translate SDK exceptions into Spring `DataAccessException` or domain-specific exceptions depending on call path and version. If a filter matches only SDK `UnambiguousTimeoutException` while `repository.save` wraps it in another class, the retry policy silently fails to match.

Never solve this with `catch (DataAccessException) retry` for everything: that hierarchy includes non-retryable errors. Build an **adapter classifier** separated by source:

```text
SDK KV adapter       -> inspect SDK exception + ErrorContext
Spring Data adapter  -> inspect supported translation/cause
SQL++ query adapter  -> inspect query error type/status
Transaction adapter  -> inspect transaction outcome
Domain service       -> decide retryability & reconciliation
```

Write unit tests for the classifier and integration tests against your exact dependency versions, especially around `OptimisticLockingFailureException`, timeouts, `DocumentExists`, and query syntax/index errors.

### 10.3. `@Transactional` does not authorize arbitrary workflow retries

When the SDK transaction layer can retry its **internal lambda**, an outer retry annotation re-running the whole workflow can multiply external side effects if callbacks mint fresh UUIDs or send emails. With Spring transaction managers, verify transaction propagation/context and version-specific exception translation. Never assume `@Transactional` enforces HTTP deadlines or attempt caps unless explicitly configured and tested.

## 11. Transactions: Time Limits Still Must Preserve Commit Outcomes

Couchbase distributed transactions perform **internal retries for eligible transient failures, conflicts, and callbacks**, and carry their own expiry. During commit, a network timeout can leave the application **uncertain** whether the transaction reached its commit point.

### 11.1. Classifying transaction outcomes

| SDK transaction result | Primary meaning | Application action |
| --- | --- | --- |
| Completed successfully | Commit confirmed per contract | Return success/receipt |
| `TransactionFailedException` | Transaction did not reach commit point per SDK contract | Inspect cause and business failure; retry safely only if budget remains |
| `TransactionExpiredException` | SDK timed out before reaching commit point per contract | Investigate pressure/timeouts; keep bounded within total deadline |
| `TransactionCommitAmbiguousException` | **May have committed** without confirmation | **Reconcile using stable keys**; never assume rollback |

Consult [Transaction Error Handling](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions-error-handling.html) for your exact version: `TransactionFailedException`/expired and commit-ambiguous carry distinct semantics. Never write `catch (RuntimeException)` to "retry the transaction 3 times" blindly.

### 11.2. Order + Receipt + Outbox example

```text
HTTP POST /orders (Idempotency-Key K)
  -> authorize tenant+actor
  -> fingerprint canonical request
  -> derive stable orderId, receiptId, outboxEventId
  -> SDK transaction:
       INSERT Order(orderId)
       INSERT Receipt(K, SUCCEEDED, original result)
       INSERT Outbox(eventId, OrderCreated)
  -> respond 201; if response lost, retry same K
```

Java SDK pattern:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;
import com.couchbase.client.java.transactions.error.TransactionFailedException;

public void createOrderAtomically(
        Cluster cluster,
        Collection orders,
        Collection receipts,
        Collection outbox,
        String orderId,
        String receiptId,
        String eventId,
        JsonObject preparedOrder,
        JsonObject preparedReceipt,
        JsonObject preparedEvent) {

    // IDs and bodies must remain stable across transaction attempts.
    // Tenant, actor, and fingerprint were already authorized/validated.
    try {
        cluster.transactions().run(ctx -> {
            ctx.insert(orders, orderId, preparedOrder);
            ctx.insert(receipts, receiptId, preparedReceipt);
            ctx.insert(outbox, eventId, preparedEvent);
        });
    } catch (TransactionCommitAmbiguousException unknown) {
        // NEVER assume rollback or resend with a new orderId.
        throw new OutcomeUnknownException(receiptId, unknown);
    } catch (TransactionFailedException failed) {
        // Inspect cause: duplicate key, business error, infra, ...
        // Never blindly retry the whole workflow.
        throw new CreateAttemptFailedException(failed);
    }
}
```

`OutcomeUnknownException` and `CreateAttemptFailedException` are application-defined exceptions. This snippet shows the transaction boundary only; a real handler must reconcile receipt/Order/outbox by deterministic keys on duplicate/ambiguous/timeout outcomes and verify fingerprints and authorization before replaying. Avoid mutating shared `JsonObject` instances across callback attempts—build immutable snapshots or clone inside the callback if needed.

### 11.3. Transaction callbacks can re-run

```java
cluster.transactions().run(ctx -> {
    // WRONG: fresh ID on every transaction retry.
    // var orderId = UUID.randomUUID().toString();

    // WRONG: payments/emails are outside Couchbase transactions.
    // paymentGateway.charge(...);
    // mailer.send(...);

    // RIGHT: DB writes via ctx using pre-computed stable IDs/payloads.
    ctx.insert(orders, stableOrderId, preparedOrder);
});
```

Never call a raw `collection.upsert` **outside `ctx`** inside the callback expecting it to roll back if the transaction aborts. When external side effects exist, write an **outbox** record inside the transaction; workers publish post-commit and consumers deduplicate by event ID. Exhausted app retries must never **delete** receipts or swap keys for a "clean retry".

### 11.4. Budget exhaustion during commit ambiguity

```mermaid
flowchart TD
    TRY["Commit transaction with key K"]
    RESULT{"Outcome?"}
    OK["SUCCEEDED: respond/replay"]
    FAILED["FAILED clearly: classify cause"]
    UNKNOWN["COMMIT AMBIGUOUS"]
    REMAIN{"Reconciliation time budget left?"}
    RECON["GET receipt/order by stable key"]
    PENDING["Insufficient proof: PENDING/UNKNOWN"]
    TRY --> RESULT
    RESULT -->|Success| OK
    RESULT -->|Failed| FAILED
    RESULT -->|Ambiguous| UNKNOWN
    UNKNOWN --> REMAIN
    REMAIN -->|Yes| RECON
    REMAIN -->|No| PENDING
    RECON -->|Receipt SUCCEEDED, fingerprint matches| OK
    RECON -->|Insufficient proof| PENDING
```

Once the deadline expires, the service can return an **unconfirmed status** (such as `202 Accepted` with an operation status URL or a reconciliation-oriented error) per API contract. **Never promise "rolled back"** after an ambiguous commit. Track and resolve unknown outcomes via a background worker/operation ledger with its own retention, backoff, and reconciliation budget. Expiring an HTTP budget only cuts caller waiting—it does not undo server mutations.

### 11.5. Transaction expiry differs from HTTP budget

If a transaction has a 15-second expiry while the HTTP deadline has 700 ms left, the endpoint cannot reliably deliver a confirmed outcome in time. Conversely, setting a 100 ms transaction expiry on a multi-document high-durability flow will fail most attempts.

Choose one approach:

- Tune synchronous transaction expiry/timeouts to **fit comfortably** inside the API deadline.
- Return `202` and process asynchronously with operation IDs/receipts when writes may outlast HTTP SLAs.
- Slim down transactions (fewer documents, zero external calls, faster lookups) while upholding invariants.

Not every timeout needs the same numeric value, yet **one cohesive end-to-end budget model** must exist alongside ambiguous-outcome handling.

## 12. Retry Budgets Under Load and Preventing Retry Storms

A per-request limit of `maxAttempts=3` **is not enough** at 20,000 concurrent requests. When the database slows down, retries pour extra load onto an unrecovered backend.

### 12.1. Request amplification

At 1,000 requests/second where each allows up to three **application attempts** (excluding internal SDK retries):

```text
Healthy:      ~1,000 logical requests/s
Full retry:   ~3,000 application operations/s
Internal SDK: may add retries inside each operation
```

If **three layers**—HTTP client, Service A, and Service B—each allow three attempts, one logical request in the worst case triggers `3 × 3 × 3 = 27` leaf calls **before even counting SDK retries**. That is why retries must never be designed independently at every tier.

### 12.2. Retry token budgets

One effective pattern allocates **retry tokens** per load pool (per service instance/pool, sometimes per tenant/tier):

```text
Every fresh request:
  Initial attempt passes admission control if capacity allows.

When wanting to retry:
  Verify error + idempotency + remaining time.
  If retry tokens remain and circuit is closed -> consume a token.
  Otherwise -> fail or enqueue per contract.

When backend is healthy:
  Refill tokens at a bounded rate.
```

A retry token bucket **does not replace** `maxAttempts`/deadlines or initial-request rate limiting. Its goal is capping aggregate retry amplification under stress. Isolate pools if low-priority tenants could otherwise starve high-SLA tenants' retry tokens.

### 12.3. Circuit breakers, concurrency caps, and backpressure

| Mechanism | Effect | Relationship to retries |
| --- | --- | --- |
| **Circuit breaker** | Stops calling backend during sustained errors | No retries while circuit is open; bounded probes only |
| **Bulkhead / concurrency cap** | Caps in-flight operations to a backend | Never spawn unbounded threads or `Mono` subscriptions |
| **Rate limiting / admission control** | Rejects excess incoming load | Retries must not bypass quotas |
| **Retry budget / token bucket** | Caps total supplemental retry volume | Works alongside error, idempotence, and deadline checks |
| **Timeout / deadline** | Cuts requests no longer useful | Covers queues + backoffs + operations |
| **Load shedding** | Fails fast instead of mass timeouts | Can return `429`/`503` + `Retry-After` appropriately |

In Spring WebFlux, `flatMap` accepts a concurrency limit; never launch an unbounded `flatMap` over millions of documents with per-item retries. In batch jobs, use queues, bounded concurrency, checkpoints, and recovery; in interactive HTTP GETs, keep paths lean.

### 12.4. Upstream `Retry-After`

When an upstream returns `429 Too Many Requests` or `503 Service Unavailable` with `Retry-After`, a client can defer for that interval provided the request is safe to retry and **within the deadline**.

`Retry-After` may specify **delta seconds** or an HTTP-date. If upstream asks to wait 30 seconds when only 200 ms remain on the caller's budget, **never sleep 30 seconds** inside the HTTP thread. Return a clean error or enqueue per contract so the caller retries later. Never treat `Retry-After` as permission to bypass local rate limits or circuit breakers.

### 12.5. Jitter and multi-tenant fairness

If one large tenant floods millions of failing commands, a global token budget starves smaller tenants. Depending on SLAs, partition retry budgets by:

- Verified tenant tier, region, or priority.
- Operation class (interactive read vs. bulk import).
- Physical backend pools/keyspaces where isolated.
- Worker groups and concurrency caps.

**Never use raw tenant IDs as unbounded metric labels**; aggregate by tier, hashed buckets, or sampling in telemetry while storing tenant correlation safely per log policies.

## 13. HTTP Contract: Which Errors Should Clients Retry?

| Status | When appropriate | Client guidance |
| --- | --- | --- |
| `400/422` | Invalid input validation | Fix request; do not retry unchanged |
| `401/403` | Authentication/authorization | Re-authenticate or update permissions; no immediate retry |
| `404` | Document absent / non-disclosure | No default retry unless eventual-consistency contract applies |
| `409` | Business conflict / duplicate key / CAS policy | Reload and resolve; do not blindly resend verbatim |
| `412` | `If-Match` precondition failed | Refresh version; never strip precondition |
| `429` | Rate limited | May retry after `Retry-After` if within SLA |
| `503` | Service temporarily unavailable/overloaded | Conditional retry with backoff and idempotency |
| `504` | Gateway/proxy missed upstream response in time | Mutation outcome **may be unknown**; reconcile |
| `202` + status URL | Operation accepted, final result pending | Bounded polling or async notification |
| `500` | Internal bug/unknown error | Never blindly retry all 500s; classify carefully |

Never automatically map every `TimeoutException` to `404` or `409`; timeouts convey uncertain outcomes. Nor does HTTP `504` prove an operation rolled back. For `POST` order creation or payments, clients must keep the **same `Idempotency-Key`** across retries and have a status lookup endpoint.

### 13.1. A `ProblemDetail` with correlation ID, leaking no Couchbase internals

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;

public ProblemDetail budgetExceeded(String correlationId) {
    ProblemDetail problem = ProblemDetail.forStatus(
            HttpStatus.SERVICE_UNAVAILABLE);
    problem.setTitle("Temporarily unable to complete request");
    problem.setDetail("Please retry according to the API policy.");
    problem.setProperty("code", "OPERATION_BUDGET_EXCEEDED");
    problem.setProperty("correlationId", correlationId);
    return problem;
}
```

This method fits as an error mapper in `@RestControllerAdvice` or a helper component; `correlationId` must come from a trusted request-tracing layer, validated for length/characters, never echoing raw client tokens. **`503`** fits incomplete infrastructure-bound operations; for ambiguous commits, return **`PENDING/UNKNOWN`** semantics with an operation ID so clients do not create duplicate commands. Never put stack traces, bucket credentials, full document IDs, or raw SQL++ statements in error bodies.

### 13.2. Deadline propagation over HTTP

If callers send a deadline header, gateways must validate and normalize it before trusting huge or negative values. Common formula:

```text
effectiveBudget =
  min(serverMaxBudget, callerTrustedDeadline - now, operationSloBudget)
```

Clients must never send `X-Timeout: 24h` and pin a service thread for 24 hours. For long-running work, return an operation ID and execute on queued workers with separate quotas/leases. Never pass wall-clock timestamps across machines assuming monotonic accuracy; calculate remaining durations carefully across network hops.

## 14. Observability: See "Where Retries Happen" and "Why Budgets Exhaust"

An API with high apparent success rates yet 10× higher p99 latency may be masked by heavy SDK retries. Looking only at HTTP status hides impending overload.

### 14.1. Minimum metrics per operation class

| Metric/log field | Explanation | Usage |
| --- | --- | --- |
| `operation.attempts` | Total app attempts including initial call | Alert on abnormal spikes |
| `operation.retries` | Actual app retries | Separate from internal SDK retries |
| `sdk.retry_count` | Internal retries from SDK context/telemetry if available | Expose retry amplification |
| `retry.allowed`/`retry.denied` | Classifier decision | Distinguish non-retryable, exhausted, open circuit |
| `retry.backoff_ms` | Chosen delay | Spot missing jitter or excessive waits |
| `budget.remaining_ms` | Remaining time at attempt start | Detect late retries |
| `budget.exhausted` | Requests exceeding deadline | SLO and capacity alerts |
| `operation.timeout_type` | `sdk_ambiguous`, `sdk_unambiguous`, `reactor_total` | Keep timeout types separate |
| `transaction.commit_ambiguous` | Uncertain commit outcomes | Route to reconciliation queue/alerts |
| `reconciliation.pending_age` | Age of `UNKNOWN` operations | Recovery SLA tracking |
| `circuit.open` | Backend currently refusing retries | Tune load shedding |
| `retry.tokens_available` | Remaining retry token budget | Prevent load explosions |
| `kv/query.latency_p95/p99` | Latency per access type | Pinpoint backend bottlenecks |
| `api.latency_p95/p99` | End-to-end request latency | Verify real SLO compliance |
| `sdk.timeout_vs_response_budget` | Gap between SDK timeout and caller remaining time | Catch mismatched timeout configs |

Never attach raw `documentId`, emails, SQL++ parameters, idempotency keys, or arbitrary `tenantId`s to **metric labels** due to cardinality and privacy risks. Group by `operationType`, `errorClass`, `tenantTier`/region (where appropriate), and `result=success/failed/unknown`. Distributed traces can carry sanitized correlation IDs, anonymized tenant refs, and per-attempt spans.

### 14.2. Multi-layer tracing

```text
trace HTTP request K          total budget 1000ms
  span auth                   60ms
  span order.read             600ms
    attempt 1                 250ms
      Couchbase SDK retries   2 internal, endpoint not available
    backoff                   50ms
    attempt 2                 300ms
  span map+serialize          20ms
  unused budget              320ms
```

High `sdk.retry_count` with `application attempts = 1` does not mean service retries are healthy—the SDK may be masking cluster instability. Conversely, rising app attempts with zero SDK retries points to another error/translation boundary.

For Couchbase `ErrorContext`, log **redacted** structured fields—request type, service, timeouts, retry reasons/timings—never printing raw `error.context().toString()` into public logs when it may contain document IDs or query statements.

### 14.3. Outcome-driven SLOs

Measure beyond `success`:

```text
SUCCESS: client received confirmed outcome
FAILED:  classified failure with no successful result
UNKNOWN: mutation may have committed, awaiting reconciliation
EXHAUSTED: attempts/budget spent, e.g. read-only failure
```

Never count `UNKNOWN` as confirmed `FAILED`. Track unknown rates, reconciliation duration, and operations still pending past SLA separately. Especially for payments/orders, "client timed out" never entitles assuming no order was created.

## 15. Testing Attempt Limits, Backoff, and Overall Budgets

Testing only against a healthy cluster exercises only the happy path. Retries require **fake clocks, scripted failures, controlled concurrency, and fault injection**, paired with Couchbase integration tests verifying real exception mapping and timing.

### 15.1. Test matrix

| Scenario | Scripted input | Expected outcome |
| --- | --- | --- |
| Immediate success | Attempt #1 succeeds | 1 attempt, 0 backoff |
| Transient then success | 2 unambiguous failures, #3 succeeds | 3 attempts, 2 delays, within budget |
| Persistent transient | All attempts fail | Never exceeds `maxAttempts`; returns final/exhausted error |
| Early budget exhaustion | Attempt #1 consumes nearly all time | Does **not** fire attempt #2 |
| Backoff exceeds budget | 20 ms left, 100 ms jitter | Stops or clamps per `minUsefulAttemptTime` |
| Validation error | Fails on attempt #1 | 1 attempt, zero retries |
| `DocumentNotFound` | GET missing key | 1 attempt (unless resource-polling contract) |
| `DocumentExists` | Duplicate insert on stable key | Reconciles; never retries with a new ID |
| CAS conflict | Doc modified between load/save | Reload+authorize+recompute or return 409/412 |
| Ambiguous SDK mutation | Post-dispatch timeout | Never replays mutation; transitions to `UNKNOWN` |
| Ambiguous transaction commit | Commit may have occurred | Checks receipt/key; never creates second Order |
| Client HTTP timeout | Server may commit before disconnect | Client retries with same `Idempotency-Key` |
| Open circuit breaker | Backend isolated | No sleeping or looping retries |
| Large 429/503 `Retry-After` | Delay exceeds total budget | Never sleeps past deadline |
| 1,000 concurrent callers | Synchronized failure | Jitter spreads traffic; token budget caps retries |
| Downstream A and B | Shared request deadline | B never resets full budget |
| Reactive cancel | `Mono.timeout(total)` expires | Subscription canceled; mutations must reconcile |
| Queue worker restart | Same command ID and checkpoint | No duplicate events or charges |
| Multi-tenant | Retries within authorized scope | Never reuses another tenant's result/receipt |

Never assert only `error instanceof TimeoutException`. Assert **actual call counts**, persisted documents, mutation counts, outcome types, deadline compliance, and idempotency.

### 15.2. Unit testing Reactor with virtual time

Test `Retry.backoff` without real waits using `StepVerifier.withVirtualTime`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

final class TransientReadFailure extends RuntimeException {}

@Test
void twoRetriesThenSuccessWithoutRealSleep() {
    AtomicInteger attempts = new AtomicInteger();

    Mono<String> source = Mono.defer(() -> {
        int n = attempts.incrementAndGet();
        if (n < 3) {
            return Mono.error(new TransientReadFailure());
        }
        return Mono.just("ok");
    });

    StepVerifier.withVirtualTime(() ->
            source.retryWhen(
                    Retry.backoff(2, Duration.ofMillis(100))
                        .jitter(0)
                        .filter(e -> e instanceof TransientReadFailure)))
        .thenAwait(Duration.ofMillis(300))
        .expectNext("ok")
        .verifyComplete();

    assertThat(attempts.get()).isEqualTo(3);
}
```

This fragment belongs inside a JUnit test class; `TransientReadFailure` is an internal test exception, not an SDK class. `jitter(0)` keeps tests deterministic; production needs non-zero jitter per policy. **Two retries incur 100 ms and 200 ms backoffs** (300 ms virtual time total) with zero `Thread.sleep`.

### 15.3. Testing zero retries on non-retryable errors

```java
@Test
void neverRetriesNonRetryableFailure() {
    AtomicInteger attempts = new AtomicInteger();
    Mono<String> source = Mono.defer(() -> {
        attempts.incrementAndGet();
        return Mono.error(new IllegalArgumentException("bad input"));
    });

    StepVerifier.create(
            source.retryWhen(
                Retry.backoff(2, Duration.ofMillis(50))
                    .filter(e -> e instanceof TransientReadFailure)))
        .expectError(IllegalArgumentException.class)
        .verify();

    assertThat(attempts.get()).isEqualTo(1);
}
```

This proves the classifier does not retry validation errors. For SDK exceptions, use stub/fake adapters emitting target exception types or fault-injection integration tests; avoid hacking reflection onto SDK exception constructors.

### 15.4. Testing total budgets with a fake monotonic clock

`RequestBudget` in section 5 uses `System.nanoTime`, so **Reactor's virtual clock cannot directly drive its deadline checks**. To unit-test pure budget logic:

1. Refactor `RequestBudget` to accept a `LongSupplier nanoTicker` or `Ticker` interface.
2. Inject a fake ticker advancing nanoseconds deterministically in tests.
3. Inject a fake `Sleeper`/backoff scheduler for blocking Java paths.
4. Script attempt 1 consuming 600 ms and backoff consuming 250 ms against an 800 ms budget.
5. Assert **attempt 2 never runs** and the budget does not reset.

```text
Given totalBudget = 800ms
When attempt1 consumes 600ms
 And backoff would be 250ms
Then no attempt2 is scheduled
 And outcome = BUDGET_EXHAUSTED
```

Testing `Retry.backoff` via `VirtualTimeScheduler` and testing `System.nanoTime` via a fake ticker are **two separate test layers**. Never assume virtual time controls the OS monotonic clock.

### 15.5. Couchbase integration tests: SDK timeouts and error translation

Initialize an isolated test cluster/environment (Testcontainers or dedicated test cluster) with isolated fixtures:

- Existing-key `GET`: measure latency and app attempt counts; optionally inject latency via a fault proxy/Toxiproxy.
- Very short `getOptions().timeout(...)`: inspect actual exception types without rigidly asserting every fast local run must time out.
- `repository.save` across two entities sharing CAS: verify `OptimisticLockingFailureException`.
- Duplicate `insert`: verify duplicate path without inserting a second record.
- Readonly SQL++ `SELECT`: verify `readonly(true)`, parameters, and query timeouts.
- Multi-document transaction: inject pre-commit errors and controlled boundary ambiguity; assert Order+Receipt+Outbox state rather than exceptions alone.
- KV reads vs. SQL++ index lag: test consistency/invariants instead of adding blind `retry` loops.

Local container environments rarely match production topology, network jitter, or durability latency; supplement with controlled staging chaos tests without injecting heavy faults into clusters holding user data.

### 15.6. Testing crashes and ambiguous outcomes

```text
T0: transaction creates Order(K), Receipt(K), Outbox(eventId)
T1: commit may have occurred
T2: proxy cuts response
T3: HTTP caller observes timeout / UNKNOWN
T4: caller retries with same key K

Assertions:
  Order count for K = 1
  Receipt K carries matching fingerprint/actor/tenant
  Outbox eventId = 1 record
  Payment never charged twice
  Retry returns replay or PENDING, never a new orderId
```

If simulating `TransactionCommitAmbiguousException` at an adapter, verify the Service enters reconciliation instead of invoking `createOrderAtomically` again with a new ID. Never assert "not immediately visible" means definite rollback—visibility/cleanup can lag.

### 15.7. Load testing retry amplification and fairness

In an authorized staging load run:

1. Ramp request concurrency under controlled conditions.
2. Inject controlled endpoint drops/transient timeouts via a fault proxy.
3. Toggle application retries to compare p95/p99, throughput, CPU, SDK retries, and 503 rates.
4. Verify circuit breakers, bulkheads, and retry token buckets engage under burst errors.
5. Confirm heavy load from tenant A does not exhaust tenant B's retry quota where SLAs require isolation.
6. Keep a kill-switch/feature flag ready to roll back new policies cleanly.

Success means **higher availability without breaking SLAs or side-effect correctness**—never merely "higher retry counts".

## 16. Troubleshooting: Identify the Timeout Type Before Raising Wait Times

| Symptom | Likely cause | Investigation / fix |
| --- | --- | --- |
| HTTP GET takes 10s despite `kvTimeout=2.5s` | App/gateway retries spawn multiple SDK calls | Trace hops, count loops, enforce total deadline |
| High retry rate while success looks fine | SDK masking cluster/network instability | Read SDK retry reasons, endpoint health, p95/p99 |
| Raising timeouts fails to reduce errors | Overload, index scans, query plans, pool saturation | Inspect `ErrorContext`, `EXPLAIN`, infra metrics |
| All requests retry together at 100/200/400 ms | Backoff without jitter | Add jitter, watch load spikes and retry quotas |
| Reactor times out yet document still exists | Subscriber canceled post-dispatch | Reconcile via stable key/receipt; cancel != rollback |
| Repeated `DocumentExists` after create retry | Client keeps resending already-written key | Compare command fingerprint; return replay/conflict |
| Duplicate orders after timeout | Client/Service mints fresh UUID per retry | Reuse command ID/`Idempotency-Key`, insert-only/transactions |
| CAS conflict retried endlessly | Retrying `save` on stale entity | Reload, revalidate domain, bounded retry or conflict |
| `TransactionCommitAmbiguous` returns 500 and recreates order | Missing reconciliation state | Add receipt/outbox, `UNKNOWN/PENDING`, stable IDs |
| Server returns 429 yet caller keeps hammering | Ignoring `Retry-After`, no retry rate limit | Respect delay within budget, enforce quotas/circuits |
| `SELECT` times out while KV GET is fast | Slow index scan/sort/consistency | `EXPLAIN`, indexes, `readonly`, query timeouts |
| Query misses fresh data and retries nonstop | Index lag with `NOT_BOUNDED` | Read KV or pick suitable scan consistency |
| Batch worker retries all night | Infinite retries, missing checkpoints/circuits | Per-item caps, job budget, dead-letter/quarantine |
| API fails quickly under light cluster load | Per-attempt timeout shorter than normal latency | Measure baseline SLO/perf and tune sensibly |
| API finishes slowly after gateway disconnects | App neither receives nor propagates deadline | Propagate remaining time, keep response reserve |
| `@Retryable` never triggers | Self-invocation, missing AOP, or exception mismatch | Check proxy/AOP setup and integration tests |
| WebFlux event loop stalls | `Thread.sleep` or `.block()` in reactive pipelines | Use non-blocking retries/backoff and reactive SDK |
| `onErrorResume` returns empty and callers see 404 | Catch-all masks timeouts/unknown outcomes | Fall back only on specific error types per contract |
| Timeouts spike after enabling durability | `kvDurableTimeout` / replica / majority latency | Review durability policy, topology, budgets, SDK config |
| Tenant A retries slow down tenant B | Unisolated shared retry tokens/concurrency | Enforce tier quotas, observability, load shedding |
| `@Version` or TTL shifts across retries | Upsert/replace omitting CAS/expiry policy | Re-evaluate mutations; test metadata and domain state |

### 16.1. Runbook when retries spike p99

1. Identify the **operation class**: KV GET, SQL++ SELECT, insert, CAS update, or transaction.
2. Measure **HTTP attempts → application attempts → SDK internal retries**.
3. Compare each tier's real deadline/timeout against p95/p99 and **queue/backoff** durations.
4. Read sanitized `ErrorContext`/traces for retry reasons and endpoints; never guess from exception names alone.
5. Separate safe retries (reads/idempotent ops) from ambiguous mutations; pause unsafe retries immediately.
6. Under overload, lower concurrency, trip circuits / shed load, and enforce retry tokens—never raise timeouts globally.
7. Check query plans/indexes for SQL++ spikes; check durability/replicas/capacity for durable KV spikes.
8. For `UNKNOWN` mutations, run reconciliation and monitor pending age—**never re-run with a new ID**.
9. Tune policies in staging, verify SLOs, and confirm zero duplicate side effects.
10. Roll out gradually, watching metrics and rolling back if retry amplification climbs.

### 16.2. Non-transient bugs disguised as timeouts

A query hitting the wrong index and timing out after >75s every run, or a transaction constantly colliding on a hot key: **retries and backoff cannot fix root causes**. Fix data models/indexes, narrow query scope, switch key lookups to KV, refine transaction boundaries, or reduce hot-key contention.

Likewise, `DocumentNotFound` caused by an expired TTL cannot be "cured" by quick retries: the record ended its storage lifecycle. Check expiry and business policy instead of raising retry counts.

## 17. Pre-Production Checklist for Retry Policies

### 17.1. Operation contract

1. Classified **read-only**, idempotent set-writes, non-idempotent deltas, multi-document transactions, and external side effects?
2. Command retries carry **stable IDs, fingerprints, and receipts** whenever side effects cannot repeat?
3. Separated `AmbiguousTimeout`, `UnambiguousTimeout`, `TransactionCommitAmbiguous`, and duplicate/CAS conflicts?
4. Defined `UNKNOWN/PENDING` state and reconciliation workflows for uncertain outcomes?
5. Enforced tenant/actor/resource authorization before replaying receipts or retrying updates?
6. Excluded non-retryable faults (validation, authorization, schema, syntax, missing index) from retry allowlists?

### 17.2. Retry policy

1. `maxAttempts` counts total attempts, while `maxRetries` counts extra repetitions?
2. Bounded **attempt count, backoff cap, and total deadline**?
3. Configured and load-tested jitter under concurrent failures?
4. Backoff computed within remaining budget so sleeps never overrun deadlines?
5. CAS conflict retries **reload state + re-authorize + recompute**?
6. Reserved `reserve` time for response serialization, essential logging, and cleanup?
7. Verified which calls the SDK already retries internally so outer loops are added only when justified?
8. Verified Reactor operator order (`source.timeout(perAttempt).retryWhen(...).timeout(total)`)?
9. Added token budgets, circuit breakers, or bulkheads beyond bare `maxAttempts`?
10. Honored `Retry-After` without overriding local deadlines?

### 17.3. Couchbase configuration

1. Documented `kvTimeout`, `kvDurableTimeout`, `queryTimeout`, and transaction expiry per environment/profile?
2. Clamped per-operation SDK timeouts to remaining request budget where needed?
3. Restricted `readonly(true)` strictly to read-only SQL++ queries?
4. Matched SQL++ indexes/scan consistency to read-your-writes and latency budgets?
5. Integration-tested `@Version`/CAS, expiry/TTL, and transactions on target versions?
6. Verified custom `RetryStrategy` (if any) never blocks `shouldRetry` and never unsafely retries non-idempotent writes?
7. Verified classifier accuracy when Spring Data translates SDK exceptions?

### 17.4. Observability and operations

1. Metrics distinguish HTTP, application, and SDK retries?
2. Metrics track `budget_exhausted`, `commit_ambiguous`, `reconciliation_pending_age`, `retry_tokens`, and p95/p99?
3. Logs/traces redact document IDs, PII, SQL++ parameters, and credentials?
4. Fault-injection tests cover post-dispatch timeouts, commit ambiguity, CAS conflicts, and dropped responses?
5. Load tests exercise concurrent clients, circuit breakers, and retry token buckets?
6. Kill-switch/feature flag ready to throttle retries during cascading outages?
7. Clear SLOs defining when to abort retries, return errors, or transition to async status?

## 18. Practice Exercises

### Exercise 1 — Attempts vs. retries

How many retries does `maxAttempts=4` allow? How many total attempts does Reactor `Retry.backoff(4,...)` permit? If an SDK call performs 3 internal dispatches, can you conclude only 4 total dispatches reached the server?

**Suggested answer:** `maxAttempts=4` allows at most 3 retries; `Retry.backoff(4,...)` allows up to 5 subscriptions/attempts; because the SDK can perform internal retries per attempt, true dispatch counts cannot be inferred solely from Service-layer caps.

### Exercise 2 — Budget arithmetic

An HTTP request has a 1200 ms deadline. Auth takes 150 ms, each KV attempt caps at 300 ms, planned backoffs are 100 and 200 ms, and response reserve is 50 ms. How many full-cap attempts fit? If attempt 3 is allowed to use remaining time, what is its max timeout?

**Hint:** two attempts plus two backoffs spend `150+300+100+300+200=1050ms`; `150ms` remains, minus 50 ms reserve leaves **100 ms** for attempt 3. Never keep a 300 ms cap when only 100 ms of useful budget remains.

### Exercise 3 — Exponential backoff and jitter

With `base=75ms` and `maxBackoff=600ms`, compute `D_k` for `k=0..5`. Explain how full jitter replaces fixed delays and why it does not guarantee every retry waits at least `D_k/2`.

**Answer:** pre-jitter caps are 75, 150, 300, 600, 600, 600 ms. Full jitter draws uniformly from `[0, D_k]`; individual requests can draw near 0, so evaluate floors and concurrency under load.

### Exercise 4 — GET vs. INSERT

`collection.get` hits an unambiguous timeout while `collection.insert` hits an ambiguous timeout, both with 200 ms budget remaining. Which may be considered for direct retry, and which must reconcile via a stable key?

### Exercise 5 — CAS conflict

Two writers read Order CAS V1. Writer A soft-deletes it, producing V2. Writer B updates a note on entity V1 and receives `OptimisticLockingFailureException`. Design the safe next step. Should B call `save(oldEntity)` three more times or drop CAS?

**Answer:** no. B must reload the Order, check permissions and state, and normally return conflict because it is `DELETED`; retrying makes sense only when domain state still permits the edit.

### Exercise 6 — Readonly SQL++ query

An API runs SQL++ `SELECT` with `queryTimeout=75s`, yet its HTTP budget is only 900 ms. Propose per-operation timeout, `readonly(true)`, index/scan consistency, and `maxAttempts`. Why is retrying an unindexed query 3 times pointless?

### Exercise 7 — HTTP client and Services retrying together

The client allows 3 attempts, Service A allows 3, and Service B allows 3. Compute the worst-case leaf call amplification **if every layer retries exhaustively without a shared cap**, and propose where retry/deadline ownership should live.

**Answer:** up to 27 downstream calls before counting internal SDK retries. Restrict retries to one or minimal context-aware tiers, propagate deadlines, and enforce retry token budgets against load amplification.

### Exercise 8 — Ambiguous commit

A transaction writing Order, Receipt, and Outbox throws `TransactionCommitAmbiguousException`. The caller proposes catching it and re-running the whole use case with a fresh UUID. Explain why that fails and design `PENDING`/reconciliation state.

**Hint:** the transaction may already have committed. Keep the same command ID/order ID/receipt ID, read to verify within a deadline, and if proof is lacking, return pending while background workers reconcile.

### Exercise 9 — Reactive timeout operator ordering

Compare:

```java
source.timeout(Duration.ofMillis(300))
      .retryWhen(Retry.backoff(2, Duration.ofMillis(50)));
```

with:

```java
source.timeout(Duration.ofMillis(300))
      .retryWhen(Retry.backoff(2, Duration.ofMillis(50)))
      .timeout(Duration.ofMillis(900));
```

Which operator caps total end-to-end time? If `source` is a non-idempotent mutation, how must the classifier and idempotency change?

### Exercise 10 — Virtual time vs. monotonic budgets

Write `StepVerifier.withVirtualTime` for two retries of 100/200 ms. Why does this **not** directly test `RequestBudget.remaining()` backed by `System.nanoTime`? Propose a fake ticker.

### Exercise 11 — `Retry-After` larger than deadline

Upstream returns `503 Retry-After: 30` (30 seconds) with 150 ms left on the request. Should you `Thread.sleep(30000)`, retry immediately, or return a controlled error / enqueue? What drives the choice?

**Suggested answer:** never sleep past the deadline, and never ignore `Retry-After` to retry immediately. Interactive APIs normally return an appropriate error; asynchronous workflows can safely enqueue with a stable ID.

### Exercise 12 — Order creation with TTL receipts

Clients retain an `Idempotency-Key` for 24 hours, while receipts use a 15-minute TTL. Four hours later a client retries a committed `POST`; what happens? Design retention or stable order keys to prevent duplicates.

### Exercise 13 — Blocking Java and interruption

A retry loop calls `Thread.sleep(backoff)` in a worker pool. When interrupted, what must it do? Why is `catch (InterruptedException) { /* ignore */ }` dangerous?

**Suggested answer:** restore the interrupt flag via `Thread.currentThread().interrupt()` and abort the operation; never keep retrying after the worker was signaled to stop/cancel.

### Exercise 14 — Capping load via retry tokens

One large tenant drives 80% of traffic and fails constantly. A shared global retry quota causes small tenants to see 503s. Design admission rates, tiered retry budgets, and circuits/bulkheads to preserve fairness without overloading the backend.

### Exercise 15 — Error counts vs. query index lag

A `POST` creates an Order via KV successfully, and an immediate `NOT_BOUNDED` SQL++ `COUNT` query misses it. The client treats creation as failed and re-POSTs with a new UUID. Analyze the bug: is it a timeout/retry issue, an index consistency issue, or an idempotency issue?

**Answer:** it combines a wrong conclusion drawn from index lag with missing stable command IDs. Confirm creates via KV/receipts, use appropriate scan consistency, and never retry with a new UUID.

### Exercise 16 — End-to-end fault injection

Design a test with a fault proxy cutting responses right after a Couchbase transaction commit. Assert:

- Only one Order/Receipt/Outbox exists for the command ID.
- Client retries reuse the exact `Idempotency-Key`.
- Payments/emails never run twice.
- Outcome is never misreported as `FAILED` while uncertain.
- Attempt counts and elapsed time obey policy, apart from background reconciliation running under its own budget.

## 19. Summary

**A sound retry policy is not "keep trying until it succeeds", but "retry only when it is safe, helpful, and within budget".** With Spring Data Couchbase:

- Let the SDK execute permitted internal retries per `RetryReason` and request lifecycle; never blindly wrap every operation in outer Service loops.
- Separate **maxAttempts** from **maxRetries**, bounding per-attempt timeouts, capped backoff/jitter, and **end-to-end deadlines**.
- For KV/`readonly` SQL++ reads, retries absorb transient blips while still requiring scan consistency, index, and budget discipline.
- For `insert`, CAS, counters, transactions, and external side effects, enforce **idempotency, ambiguity handling, and reconciliation** instead of retrying blindly on timeouts.
- In Reactor, `retryWhen` re-subscribes; put `timeout(total)` **outside retries**, avoid blocking sleeps, and share one budget across subscriptions.
- Under heavy load, pair retries with circuit breakers, concurrency caps, admission control, `Retry-After`, and retry-token budgets.
- Observe SDK retries, Service attempts, remaining budgets, p95/p99, and `UNKNOWN` counts, and verify with virtual time, fault injection, and staging load tests.

Choosing **not to retry** when budgets expire or mutation commit status is uncertain **is part of a correct design**, not a failure of resiliency.

## 20. References

- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): lifecycle, idempotent/non-idempotent requests, `RetryStrategy`/`RetryReason`, ambiguous/unambiguous timeouts.
- [Couchbase Java SDK — Client Settings](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html): `kvTimeout`, `queryTimeout`, per-operation timeouts, and SDK environment settings.
- [Couchbase Java SDK — Error Codes](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): exception categories, timeouts, and retries.
- [Couchbase Java SDK — Transaction Error Handling](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions-error-handling.html): failed/expired/commit-ambiguous outcomes and transaction retries.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction callbacks, consistency, retries, and avoiding non-`ctx` side effects.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): CAS/`@Version` and optimistic locking.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): KV/SQL++ via Template and abstractions.
- [Project Reactor — RetryBackoffSpec API](https://projectreactor.io/docs/core/release/api/reactor/util/retry/RetryBackoffSpec.html): `Retry.backoff`, jitter, `maxBackoff`, filter, and retry exhaustion.
- [Project Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html): virtual time and testing non-blocking retries.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): action/resource authorization during service retries.
- [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#field.retry-after): HTTP retry directive.
- [RFC 9110 — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#name-idempotent-methods): HTTP retries for GET, PUT, DELETE, and method semantics limits.
