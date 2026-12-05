# Limiting Concurrency and Avoiding SDK Queue Saturation

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **incoming requests**, **executing tasks**, **application-queued requests**, **un-dispatched SDK requests**, **dispatched requests**, and **Couchbase Server-side queues**; never conflate queue layers.
2. Apply Little's Law and load measurements to establish **concurrency budgets**, deadlines, queue capacities, and limits per KV/SQL++/transaction type, per instance and cluster-wide.
3. Implement **admission control**/bulkheads with `Semaphore`, `ThreadPoolExecutor`, and `RejectedExecutionException` on blocking paths, reliably releasing permits on both success and error.
4. Bound in-flight SDK operations with `CompletableFuture` and Spring Data Couchbase / Couchbase Java SDK reactive APIs **without blocking the event loop**.
5. Control Reactor `flatMap(..., concurrency, prefetch)`, demand/backpressure, batch sizes, memory, timeouts, cancellation, and overload fallback responses.
6. Avoid "fixing" backlogs with unbounded retries, blind connection pool expansion, or longer timeouts; distinguish `AmbiguousTimeoutException` from `UnambiguousTimeoutException` for mutations.
7. Monitor latency, active permits, rejections, waiter times, retries, SDK threshold/orphan logs, and network/Query Service metrics, and prove stability with load and fault tests.
8. Choose sound policies across multi-tenant, multi-pod, read-after-write, cache stampede, SQL++ count, transaction, and post-fault recovery scenarios.

**Context:** The `SPRING_DATA_COUCHBASE` module builds a Couchbase access layer in Spring Data using document mapping, repositories, `CouchbaseTemplate`, and SQL++; and covers bucket/scope/collection design, indexes, TTL, CAS, transactions, performance, consistency, and reactive APIs. In the **Performance** chapter, this lesson aims to cap **concurrent resource-contending work** before it explodes into SDK/Query Service backlogs, rather than merely speeding up an isolated request.

> **Operational Principle:** Once capacity limits are reached, **failing fast or waiting boundedly** is usually far better than accepting unbounded requests only to have them time out en masse. Limits should be grounded in **measured capacity**, paired with deadlines, metrics, and recovery paths; no single default permit count works for every cluster.

## 1. Which Queues Does a Request Traverse?

Suppose an application exposes an endpoint reading product data from Couchbase KV:

```text
HTTP incoming request
  |
  +-- Web server accept/connection queue
  |
  +-- Security + argument validation
  |
  +-- Application admission / bulkhead   <--- Actively control here
  |
  +-- Spring Data repository / CouchbaseTemplate / SDK API
  |
  +-- SDK operation orchestration, retries, and pre-dispatch
  |
  +-- SDK KV endpoint / Query HTTP connection
  |
  +-- Network -> Couchbase Data / Query / Index Service
  |
  +-- Response, DTO mapping, permit release, and HTTP response
```

A single request can wait across **multiple consecutive queues**. The web server queue, application semaphore, executor queue, internal SDK pending requests, and Query Service server queue are **not one unified queue**. Each layer has its own bounds and metrics.

### 1.1. Diagram Without Application-Level Load Limits

```mermaid
flowchart TD
    A["Sudden traffic spike"] --> B["Spawns huge number of SDK operations"]
    B --> C["Endpoint/network/server falls behind"]
    C --> D["Wait times / retries / timeouts climb"]
    D --> E["p99 latency spikes"]
    E --> F["Clients retry and upstream sends more"]
    F --> A
    D --> G["Memory, connections, CPU surge"]
    G --> C
```

This feedback loop turns **timeouts into a symptom of overload**, not the root cause. Simply raising a timeout from 2 seconds to 20 seconds keeps even more requests trapped inside the system longer, worsening peak memory and queue depth.

### 1.2. Key Terms to Distinguish

| Term | Meaning | What Must Not Be Assumed |
| --- | --- | --- |
| Admission control | Deciding to accept or reject work before claiming expensive resources | Does not guarantee the server stays fast |
| In-flight | Operations executing or awaiting results within a measured scope | Does not always equal TCP connection count |
| Queue depth | Pending work items waiting in **one specific queue** | Cannot be inferred from CPU or thread count |
| Bulkhead | Isolating resource budgets per workload or dependency | Does not replace idempotency or transactions |
| Rate limit | Capping request acceptance rate over time | Does not directly bound concurrent in-flight count |
| Semaphore | Capping concurrency via permits | Does not provide durable queueing or QoS alone |
| Circuit breaker | Temporarily halting calls to a failing or overly slow dependency | Does not guarantee business fallback correctness |
| Backpressure | Consumer signaling demand so upstream does not emit unboundedly | Does not cap global workload across many subscriptions |
| SDK retry | Retrying requests for eligible retry reasons | Should not stack with unbounded app-level retries |
| Orphaned response | SDK receives a response after the caller stopped waiting (timeout/cancel) | Does not mean the server skipped executing the request |
| Cache stampede | Many concurrent misses loading the same key simultaneously | Cannot be solved simply by adding connections |

### 1.3. Separate Concurrency from Throughput

- **Concurrency:** how many requests are actively working or awaiting results at an instant.
- **Throughput:** how many requests complete per second.
- **Latency:** how long each request takes.

Increasing concurrency can boost throughput while headroom remains; past saturation, it drives up queueing and latency without meaningful throughput gains. Find the **saturation point through load testing**, never by guessing permit counts.

## 2. Budgeting Concurrency with Little's Law

In a relatively stable system, approximate:

\[
L \approx \lambda W
\]

Where:

- \(L\): average concurrent work inside the measured system boundary.
- \(\lambda\): average completed throughput (requests/second).
- \(W\): average time each request spends inside that boundary (seconds).

For example, an instance serving 400 KV reads/second with an average **SDK load segment** latency of 0.025 seconds:

\[
L \approx 400 \times 0.025 = 10
\]

Meaning roughly 10 KV operations are in flight on average. **Do not** conclude that setting `semaphore = 10` is optimal: p95/p99, retries, bursts, connection health, multi-tenancy, and source performance still require verification.

### 2.1. When Dependencies Slow Down, In-Flight Count Climbs

Holding QPS = 400 while KV latency rises from 25 ms to 250 ms:

\[
L \approx 400 \times 0.25 = 100
\]

If the application keeps accepting unbounded load, pending requests surge rapidly. A **bounded permit budget** converts the overload into short waits or controlled rejections before the SDK and server hit dangerous saturation.

### 2.2. Do Not Mix Averages and p99

Little's Law uses **steady-state averages over the same system boundary**. Never plug p99 into \(W\) and claim it predicts exact concurrency. Use p95/p99 and load tests as **SLO guardrails**, while tuning permit counts from measured throughput, latency, queueing, and failure behavior.

### 2.3. Per-Instance vs. Deployment-Wide Budgets

Example:

```text
App replicas                  = 8 pods
KV read limit per pod         = 32 concurrent operations
SQL++ expensive-query limit   = 4 concurrent operations/pod

Application upper bound (assuming isolated workload):
  KV:    8 x 32 = 256 concurrent
  SQL++: 8 x 4  = 32 concurrent
```

This is the **upper bound for paths gated by the limiter**, not the true total load on the Couchbase cluster. Other jobs, services, or ungated raw SDK calls can push actual cluster work much higher. Autoscaling from 8 to 40 pods multiplies the deployment-wide budget by 5x if each pod keeps the same permit count.

### 2.4. Budget by Operation Type

| Workload | Example | Why Separate? |
| --- | --- | --- |
| Lightweight KV read | `repository.findById`, `CouchbaseTemplate.findById` | Low latency, high QPS |
| KV write with durability/CAS | `save`, `replaceById` | Uses write resources; must avoid blind retries |
| SQL++ search/filter | `findByQuery` / raw `cluster.query` | Query Service, Index Service, and scan costs |
| SQL++ COUNT/aggregate | `COUNT(1)`, `GROUP BY` | Can involve heavy scans and CPU |
| Multi-document transaction | Update multiple documents + audit | Lifetimes, timeouts, and conflicts differ from KV reads |
| Cache miss load | Load aggregate on `@Cacheable` miss | Prone to stampedes; needs per-key single-flight |
| Batch import | Thousands of upserts | Can starve online traffic if sharing one budget |

Never let 200 `COUNT` queries exhaust the budget and stall a page needing one KV GET. Use **per-workload bulkheads**, plus timeouts and QPS aligned to each service's priority and work profile.

## 3. Spring Data and the Java SDK Have Distinct Invocation Models

The same `ProductRepository` or Couchbase SDK works in blocking or reactive styles, but each generates work differently:

| API | Call Style | Risk If Unbounded |
| --- | --- | --- |
| `CouchbaseRepository.findById(id)` | Blocks caller thread | Servlet threads pile up waiting on SDK |
| `CouchbaseTemplate.findById(...)` | Blocking | Combines mapper + SDK; spikes build queues |
| `cluster.query(...)` | Blocking Query API | COUNT/aggregates can stall and occupy Query Service |
| `collection.async().get(id)` | `CompletableFuture<GetResult>` | Easily fires thousands of futures/SDK ops instantly |
| `collection.reactive().get(id)` | `Mono<GetResult>` | Many concurrent subscriptions fire huge op volumes |
| `Flux.flatMap(...)` | Multiple async subscriptions | Default concurrency can be far too high if unspecified |
| `ReactiveCouchbaseRepository` | Non-blocking return | Reactive does not eliminate the need for concurrency budgets |

**Principle:** The SDK has no knowledge of business priority, tenant fairness, total request deadlines, or whether a `COUNT` query is optional. The application must enforce bounds at the proper boundary **before creating or fanning out** expensive operations.

### 3.1. Reuse Managed `Cluster`/`Bucket`/`Collection` Handles

Spring Data Couchbase uses `CouchbaseClientFactory`/`CouchbaseOperations` to manage connections, scopes/collections, and mapping. Reuse a single `Cluster` and SDK environment across the application lifecycle—never call `Cluster.connect()` per HTTP request. Spawning unbounded `Cluster` instances duplicates connection pools, thread/event-loop resources, and internal queues.

Example obtaining an SDK handle from the Spring-managed factory:

```java
package com.example.catalog;

import com.couchbase.client.java.Cluster;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Component;

@Component
public class ManagedSdkHandles {

    private final Cluster cluster;

    public ManagedSdkHandles(CouchbaseOperations operations) {
        this.cluster = operations.getCouchbaseClientFactory()
                .getCluster();
    }

    public Cluster cluster() {
        return cluster;
    }
}
```

When using Spring Data repositories or templates, preserve Spring Data mapping, auditing, `@Version`/CAS, and lifecycle hooks. Drop down to raw SDK KV/query only when low-level capabilities are needed, keeping admission, timeouts, and metrics consistent.

## 4. Distinguishing Overload, Auth Errors, Data Errors, and Timeouts

### 4.1. Common Diagnostic Signals

| Signal | Possible Cause | What to Check |
| --- | --- | --- |
| KV GET p99 and in-flight rising | Overload, network, slow node, endpoint unavailable | SDK timeout context, node/network metrics |
| SQL++ p99 rising, Query CPU high | Count/scan/aggregate, poor index | `EXPLAIN`, Query Profile, concurrency |
| App thread pool queue growing | Too many blocking jobs | Executor capacity and queue wait |
| Long SDK pre-dispatch times | Endpoint/connection not ready to dispatch | SDK error context and threshold logging |
| `UnambiguousTimeoutException` | SDK knows operation caused no side effects | Inspect `context()`, retry reasons, network |
| `AmbiguousTimeoutException` | Mutation may already have taken effect | Verify outcome/idempotency before retrying |
| `DocumentNotFoundException` | KV document ID does not exist | Never report as SDK queue overload |
| `DocumentExistsException` / CAS mismatch | Business concurrency conflict | Policy-driven retry or 409; do not enlarge pools |
| Frequent orphaned responses | Caller timed out/cancelled before response arrived | Server/network latency, timeouts, overload |
| Cache misses rising with SQL++ load | Hot key expiry / stampede | Single-flight + bulkhead + TTL/invalidation |
| Server resource/temporary errors | Backend stressed or unavailable | Query/Data Service, node, cluster health |

**Never** write `catch (RuntimeException e) { return Optional.empty(); }` collapsing timeouts, auth errors, and not-found into "no data." Quota or bulkhead rejections should return 429/503 or enter controlled queueing per API contract—never a fake `404`.

### 4.2. Timeouts Are Symptoms, Not a Throughput Lever

The Couchbase Java SDK distinguishes **pre-dispatch**, **dispatch**, and **response** phases, and applies built-in retry logic for retryable reasons. A timeout can occur before a request is even dispatched or after dispatch when no response arrives within the deadline.

Extending timeouts from 2s → 20s keeps tasks lingering longer and swells backlogs. Measure why duration grew: index scans, high concurrency, retries, slow nodes, sockets/endpoints, decoding, or thread starvation.

### 4.3. Never Blindly Retry Ambiguous Mutations

Suppose an `insert`, `increment`, or multi-document transaction reached the server but the response timed out: an exception alone does not mean the mutation never ran. The SDK provides `AmbiguousTimeoutException` and `UnambiguousTimeoutException` to signal certainty. For non-idempotent side-effecting updates, use **idempotency keys**, verify source/transaction state, and enforce appropriate retry policies.

Stacking app-level retries on top of internal SDK retries amplifies load. Retry budgets must fit inside total deadlines and backend quotas.

### 4.4. Threshold and Orphan Logs Are Not Queue Depth

- **Threshold logging:** SDK logs operations slower than a threshold to highlight slow services, nodes, or ops.
- **Orphaned requests logging:** SDK logs responses arriving after the caller stopped waiting (timeout/cancel) to aid investigation.
- **SDK metrics:** latency/counts per service/node via `LoggingMeter`, Micrometer, or OpenTelemetry integration.
- **Application active permits/queue:** must be instrumented explicitly on your bulkhead/executor; never inferred from orphan logs.

A noisy orphan log does not measure pending operations in a queue **at a point in time**. Define exact metric sources before building dashboards.

## 5. Choose Admission, Queue, and Overload Policies Before Coding

A concurrency limiter is only effective when behavior for **rejected requests** is decided upfront.

### 5.1. Options When Capacity Is Exhausted

| Policy | Behavior | When Appropriate |
| --- | --- | --- |
| **Fail fast** | Skip creating SDK op; immediately return quota/busy error | Latency-sensitive online APIs, most reads |
| **Bounded wait** | Wait briefly for a permit; reject on expiry | Moderate traffic bursts with headroom in deadline |
| **Bounded queue** | Enqueue into fixed-capacity queue with dedicated consumers | Batch/export jobs or services tolerating wait |
| **Durable queue** | Persist command/event to broker/outbox for async processing | Work requiring guaranteed retries without dropping |
| **Degrade** | Return bounded cached/stale data or omit exact count | Only when SLA and security rules permit |

There is no valid option for **unbounded waits** or **unbounded in-memory queues** on endpoints facing uncontrolled traffic.

### 5.2. Give Every Request an End-to-End Deadline, Not Summed Stage Timeouts

Suppose the endpoint SLA is 400 ms:

```text
HTTP deadline                   400ms
  auth + validation              30ms
  admission wait budget          20ms
  SDK/query execution target    250ms
  mapping/serialization          50ms
  remaining safety margin        50ms
```

This is an illustrative budget, **not** a universal default. If waiting for a permit consumes 20 ms, less time remains for execution. Never place a 5-second query timeout inside a 400 ms HTTP deadline expecting the SDK queue to magically free itself the moment the caller disconnects.

### 5.3. Ensure Rejections Happen Before Touching the Backend

Proper rejection happens **before** calling `repository.findById`/`cluster.query`/`collection.async().get`. If code dispatches the operation first and only checks overload afterward, you change the HTTP response without **reducing SDK load**.

### 5.4. Tune Bounds Carefully—Neither Too Loose Nor Too Tight

- Permits too high: overload spills straight into SDK/Server.
- Permits too low: requests rejected while cluster headroom exists.
- Queue too long: stale requests wait, time out, and trigger client retries.
- Queue too small: fails to absorb benign micro-bursts.
- Timeout too long: backlogs linger longer.
- Timeout too short: triggers orphan/ambiguous errors and retries.

Choose values using load tests and real telemetry; **a permit number alone never guarantees throughput or SLO compliance**.

## 6. Protecting Blocking KV Reads with a Semaphore

A Java `Semaphore` acts as a JVM-local bulkhead. Each accepted request acquires a permit before calling the repository and releases it in `finally`, regardless of success, exception, interruption, or timeout.

### 6.1. Implementation with Bounded Wait Time

```java
package com.example.catalog.limits;

import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BlockingBulkhead {

    private final Semaphore permits;
    private final Duration maxWait;
    private final AtomicInteger active = new AtomicInteger();

    public BlockingBulkhead(int maxConcurrent, Duration maxWait) {
        if (maxConcurrent <= 0 || maxWait.isNegative()) {
            throw new IllegalArgumentException(
                    "Invalid concurrency/wait budget");
        }
        this.permits = new Semaphore(maxConcurrent);
        this.maxWait = maxWait;
    }

    public <T> T call(Callable<T> operation) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(
                    maxWait.toNanos(), TimeUnit.NANOSECONDS);

            if (!acquired) {
                throw new RejectedExecutionException(
                        "Couchbase bulkhead is full");
            }

            active.incrementAndGet();
            return operation.call();

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted while waiting for permit", interrupted);

        } catch (RuntimeException runtime) {
            throw runtime;

        } catch (Exception checked) {
            throw new IllegalStateException(
                    "Couchbase operation failed", checked);

        } finally {
            if (acquired) {
                active.decrementAndGet();
                permits.release();
            }
        }
    }

    public int active() {
        return active.get();
    }

    public int available() {
        return permits.availablePermits();
    }
}
```

Key details:

1. `tryAcquire(wait, unit)` waits **boundedly** on a blocking thread—never use it on a WebFlux event loop.
2. `try/finally` upholds the invariant: the permit is released once `operation.call()` exits, even on exceptions.
3. If acquisition failed (`acquired == false`), `release()` is skipped so permits never exceed the configured maximum.
4. `active()` gauges calls currently holding a permit, not internal SDK queue depth.
5. `Semaphore` defaults to non-fair; if strict tenant fairness is required, a bare semaphore is not enough.
6. Cap `maxWait.toNanos()` reasonably to prevent huge durations or overflow; production values are typically single-digit to tens of milliseconds.
7. Never make nested `call` invocations against **the same bulkhead** from inside an operation already holding a permit without separate budget: at `max=1`, that deadlocks or times out immediately.
8. Do not hold permits across unrelated CPU/HTTP work after the SDK read finishes, as that needlessly tightens backend concurrency.

### 6.2. Separate Budget Beans for KV and COUNT

```java
package com.example.catalog.limits;

import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CouchbaseLimitConfiguration {

    @Bean("kvReadBulkhead")
    BlockingBulkhead kvReadBulkhead() {
        return new BlockingBulkhead(
                32, Duration.ofMillis(20));
    }

    @Bean("sqlppCountBulkhead")
    BlockingBulkhead sqlppCountBulkhead() {
        return new BlockingBulkhead(
                4, Duration.ZERO);
    }
}
```

Numbers 32, 4, and 20 ms are **illustrative teaching values**. Never copy them straight to production without measuring QPS, cluster size, page/query complexity, p95/p99, retries, and replica counts.

### 6.3. Spring Data Couchbase Entity and Repository

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class ProductDocument {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String title;

    @Version
    private Long version;

    public ProductDocument() {}

    public String getId() { return id; }
    public void setId(String value) { id = value; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public String getTitle() { return title; }
    public void setTitle(String value) { title = value; }

    public Long getVersion() { return version; }
}
```

```java
package com.example.catalog;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {
}
```

```java
package com.example.catalog;

public interface CatalogAuthorization {
    void requireRead(String authenticatedTenantId);
}
```

### 6.4. Service Enforcing Admission Before Repository Calls

```java
package com.example.catalog;

import java.util.NoSuchElementException;

import com.example.catalog.limits.BlockingBulkhead;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ProductReadService {

    private final ProductRepository repository;
    private final BlockingBulkhead kv;
    private final CatalogAuthorization auth;

    public ProductReadService(
            ProductRepository repository,
            @Qualifier("kvReadBulkhead") BlockingBulkhead kv,
            CatalogAuthorization auth) {
        this.repository = repository;
        this.kv = kv;
        this.auth = auth;
    }

    public ProductDocument read(
            String authenticatedTenantId, String sku) {

        // Authenticate/authorize before admission and caching.
        auth.requireRead(authenticatedTenantId);

        String id = "product::" + authenticatedTenantId
                + "::" + sku;

        return kv.call(() -> {
            ProductDocument doc = repository.findById(id)
                    .orElseThrow(NoSuchElementException::new);

            if (!authenticatedTenantId.equals(doc.getTenantId())) {
                throw new SecurityException("Tenant mismatch");
            }
            return doc;
        });
    }
}
```

**Demo limitations:** Since the key uses `::`, tenant and SKU must be validated/canonicalized to prevent delimiter collisions; in production use a dedicated ID formatter. `CatalogAuthorization` needs a real implementation backed by the security context. Avoid exposing raw entities with internal CAS/metadata fields on public endpoints—map to a narrow DTO instead.

### 6.5. How Should Rejections Map to HTTP Statuses?

A controller may map bulkhead `RejectedExecutionException` to **503 Service Unavailable** with an appropriate `Retry-After` when temporarily saturated. Under a caller-quota policy, **429 Too Many Requests** fits per-caller/tenant limits. No single status fits every case; contracts should clearly separate:

- 429: caller exceeded published rate/concurrency quota.
- 503: dependency/service temporarily unable to accept more work.
- 400: invalid page, size, or filter parameters.
- 404: document genuinely does not exist.
- 409: CAS or business-state conflict.
- Other 5xx/timeouts: ambiguous backend state or failure.

Client retries must use backoff with jitter and deadlines—**never** retry immediately in lockstep upon receiving 503.

## 7. Bounded Executor Queues for Background and Batch Work

A semaphore limits concurrent operations without dictating **which thread executes tasks**. For background jobs needing a thread pool, pair a **bounded queue** with an explicit rejection policy:

```java
package com.example.catalog.limits;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ExportExecutorConfiguration {

    @Bean(destroyMethod = "shutdown")
    ExecutorService exportExecutor() {
        return new ThreadPoolExecutor(
                8, 8,
                0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(64),
                new ThreadPoolExecutor.AbortPolicy());
    }
}
```

With 8 worker threads and a 64-job queue:

- When full, `AbortPolicy` throws `RejectedExecutionException` for new tasks so unaccepted work **does not silently accumulate in memory**.
- Worker threads may call blocking SDK APIs only when outside Netty/Reactor event loops.
- `submit` only queues work into the executor; it does **not** mean the KV/query operation has completed.
- One job might fan out 1,000 SDK requests → an 8-thread executor is **not enough** to bound 1,000 async operations if each job spawns futures. Place a limiter **right before SDK calls**.
- Shutdown/restart requires drain/cancel policies and job idempotency; `ThreadPoolExecutor` is not a durable queue.

### 7.1. Avoid Chaining Two Deep Queues in Series

```text
HTTP threads waiting
  -> executor queue 10,000
     -> semaphore wait 10s
        -> SDK pending requests
           -> Query Service queue
```

Every layer holds memory and eats into time budgets. A cleaner structure:

1. Admission at the API/request boundary.
2. Small executor queue (only where genuinely needed).
3. Permit at the operation boundary right before the SDK creates the request.
4. No nested unbounded blocking waits.
5. Monitor timings from **request arrival → permit acquisition → SDK completion**.
6. End-to-end deadlines and bounded retries.

### 7.2. When Should You Avoid Routing Calls Through an Extra Executor?

In Spring MVC, blocking repository calls already run on the servlet request thread; offloading to an executor only to immediately call `future.get()` adds another queue and extra context switching. Wrapping the call with a semaphore is often sufficient. In WebFlux, never run blocking repositories on the event loop: prefer **reactive repositories/SDK**, or offload blocking calls to a bounded scheduler verified by architecture tests.

## 8. `CompletableFuture`: Acquire Permits Before Calling Async SDK Methods

Async APIs return `CompletableFuture` almost instantaneously, so a loop spawning 20,000 futures can fire 20,000 operations without blocking any caller thread. Acquire permits **before calling** `collection.async().get`.

### 8.1. An `AsyncKvGate` Bounding In-Flight Operations

```java
package com.example.catalog.limits;

import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public final class AsyncKvGate {

    private final Semaphore permits;

    public AsyncKvGate(int maxConcurrent) {
        if (maxConcurrent <= 0) {
            throw new IllegalArgumentException("maxConcurrent <= 0");
        }
        this.permits = new Semaphore(maxConcurrent);
    }

    public <T> CompletableFuture<T> call(
            Supplier<CompletableFuture<T>> sendSdkRequest) {

        if (!permits.tryAcquire()) {
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException(
                            "Async KV capacity is full"));
        }

        final CompletableFuture<T> actual;
        try {
            // Supplier runs ONLY AFTER the permit is acquired.
            actual = Objects.requireNonNull(
                    sendSdkRequest.get(),
                    "SDK future must not be null");
        } catch (RuntimeException failure) {
            permits.release();
            return CompletableFuture.failedFuture(failure);
        } catch (Error error) {
            permits.release();
            throw error;
        }

        // Release permit when the actual SDK future completes.
        return actual.whenComplete(
                (value, failure) -> permits.release());
    }

    public int available() {
        return permits.availablePermits();
    }
}
```

Usage:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

AsyncKvGate gate = new AsyncKvGate(32);
Collection collection = /* Spring-managed SDK handle */;

CompletableFuture<GetResult> result = gate.call(
        () -> collection.async().get("product::tenant-42::P1001"));
```

**Call-site snippet:** requires `CompletableFuture` import, configured SDK handle, shared gate bean, and pre-call authorization. Never instantiate `new AsyncKvGate(32)` per request in production; doing so gives each request 32 private permits and eliminates instance-wide bounding.

### 8.2. Why Release on the Actual Future?

If you release the permit immediately once `collection.async().get(id)` **returns the future**, thousands of operations remain in flight awaiting responses while the limiter thinks capacity is idle. Release must sit inside the completion callback of **the future representing the SDK request**.

Watch out for cancellation:

- Cancelling the returned future **may not immediately cancel dispatched I/O**; do not release permits just because an HTTP caller disconnected if the operation is still running.
- Above, the callback attaches to `actual`; if a caller cancels a **derived future**, the permit stays held until `actual` finishes—preventing over-admission while I/O is still active.
- If the underlying SDK future completes early on cancel while remote work continues, orphan signals may arrive later; verify exact semantics for your SDK version.
- Never run blocking or CPU-heavy work inside Netty completion callbacks; hand heavy work off to a bounded executor.

### 8.3. Bulk Batches Need Per-Operation Admission

Do not allocate a `List<CompletableFuture<?>>` of 100,000 IDs and call `allOf`; even a 32-permit gate would instantly produce nearly 100,000 failed futures if all are submitted at once. Use a **bounded producer**:

```text
Take up to 32 IDs
  -> launch up to 32 async operations through gate
  -> await batch completion (without blocking event loop)
  -> feed next batch of 32 IDs
  -> repeat until input exhausted
```

Or use Reactor `flatMap(concurrency)` as shown next. A bounded producer queue plus a per-request fan-out budget keeps heap free of hundreds of thousands of futures.

## 9. Reactive: Use Backpressure and Per-Subscription Concurrency Bounds

A `Mono` representing work typically **does not send an SDK request until subscribed**. When `Flux.flatMap` subscribes to many `Mono`s concurrently, many operations hit the wire at once. Set explicit bounds.

### 9.1. Bulk KV Reads with `flatMap` Concurrency

```java
package com.example.catalog.limits;

import java.util.List;

import com.couchbase.client.java.ReactiveCollection;
import com.couchbase.client.java.kv.GetResult;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveBatchReader {

    private final ReactiveCollection collection;

    public ReactiveBatchReader(ReactiveCollection collection) {
        this.collection = collection;
    }

    public Mono<List<GetResult>> getBatch(List<String> ids) {
        if (ids.size() > 500) {
            return Mono.error(new IllegalArgumentException(
                    "Batch exceeds 500 IDs limit"));
        }

        return Flux.fromIterable(ids)
                .flatMap(
                    collection::get,
                    16, // max 16 active inner subscriptions in this pipeline
                    1)  // prefetch hint for inner publishers
                .collectList();
    }
}
```

Explanation:

- `flatMap(mapper, concurrency, prefetch)` caps **concurrency within that single pipeline**; many concurrent callers invoking `getBatch` can still sum to thousands of active operations.
- `flatMap` can **reorder results** relative to input; if ordering matters, use bounded `flatMapSequential`, attach indexes, or reassemble by ID.
- `prefetch=1` does not mean "one KV request app-wide." It controls inner-publisher demand, while `concurrency=16` bounds active inner subscriptions.
- `collectList` needs the 500-ID cap; otherwise, unbounded results accumulate in heap.
- Returning `Mono.error` when over the limit rejects before subscribing upstream—never silently truncate to 500 and drop caller items without notice.
- Operations inside one `Flux` do **not form a transactional snapshot**.
- If one `get(id)` throws `DocumentNotFoundException`, the pipeline errors; handle per-item not-found only where policy allows, and never turn timeouts or permission errors into empty results.

### 9.2. Global Reactive Gate Without Blocking the Event Loop

To cap concurrency **across the entire JVM**, share a singleton gate bean across all HTTP requests:

```java
package com.example.catalog.limits;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

import reactor.core.publisher.Mono;

public final class ReactiveSdkGate {

    private final Semaphore permits;

    public ReactiveSdkGate(int maxConcurrent) {
        if (maxConcurrent <= 0) {
            throw new IllegalArgumentException("maxConcurrent <= 0");
        }
        this.permits = new Semaphore(maxConcurrent);
    }

    public <T> Mono<T> guard(Supplier<Mono<T>> source) {
        return Mono.defer(() -> {
            if (!permits.tryAcquire()) {
                return Mono.error(new RejectedExecutionException(
                        "Reactive SDK capacity is full"));
            }

            // Mono.defer invokes source only after acquiring permit.
            // doFinally releases on complete/error/cancel.
            return Mono.defer(source)
                    .doFinally(signal -> permits.release());
        });
    }

    public int available() {
        return permits.availablePermits();
    }
}
```

Usage inside `flatMap`:

```java
Flux.fromIterable(ids)
    .flatMap(
        id -> sharedReactiveGate.guard(
            () -> collection.get(id)),
        16, 1);
```

**Note:** `sharedReactiveGate` must be a shared singleton/bean. Each subscription uses non-blocking `tryAcquire()`, emitting an error when full. If business rules require waiting, design a bounded async queue/scheduler with timeouts—never call blocking `tryAcquire(5, SECONDS)` on a Netty event loop.

### 9.3. Cancellation and Backpressure Do Not Replace Server Quotas

`doFinally` releases permits on downstream cancellation. Yet an already-dispatched request may still be processed by the server or produce an orphan response depending on SDK and protocol behavior. Under heavy load, track **SDK pending/late responses** separately and set appropriate SDK timeouts; never assume `permits.availablePermits()` guarantees zero server-side I/O remains active.

Add request-boundary caps when a single request can trigger multiple reactive flows. Many `Flux` pipelines each capped at `concurrency=16` still total 1,600 operations if 100 requests subscribe simultaneously. A JVM-wide gate caps pipeline operations per instance, yet does not replace cluster-wide budgeting across multiple pods.

### 9.4. Never Mix Blocking Work into a Reactive Pipeline

Do not do this:

```java
// WRONG on event loop: blocks reactive thread.
return Mono.just(repository.findById(id).orElseThrow());
```

If WebFlux must invoke a blocking API, offload to `Schedulers.boundedElastic()` (still protected by a global bulkhead and bounded admission), or better yet use `ReactiveCouchbaseRepository`/`ReactiveCouchbaseOperations`. `boundedElastic` has thread caps, not a Couchbase Query Service budget—never delegate capacity governance solely to a scheduler.

## 10. SQL++/COUNT Needs a Separate Budget from KV

The SQL++ Query Service has a different load profile from KV gets: filters, sorts, aggregates, index lookups, and HTTP query execution can be heavy. A cluster serving thousands of KV reads/sec may struggle under a few dozen concurrent large `COUNT` queries.

### 10.1. `LIMIT`/Size Alone Does Not Protect `COUNT`

```sql
SELECT p.sku, p.title
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.published = TRUE
ORDER BY p.createdAt DESC, p.sku ASC
LIMIT 20;
```

A `LIMIT 20` data query can be lightweight when an index supports its filter and sort; meanwhile:

```sql
SELECT COUNT(1) AS total
FROM `appdata`.`catalog`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.published = TRUE;
```

may still traverse vast numbers of index entries. Prefer `Slice`/cursor pagination when UI only needs Load More, run `COUNT` only when genuinely required, and enforce a **separate concurrency limit** for `COUNT`.

### 10.2. `ProductCountService` with Its Own Bulkhead

```java
package com.example.catalog;

import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.example.catalog.limits.BlockingBulkhead;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

@Service
public class ProductCountService {

    private static final String COUNT_SQL = """
        SELECT COUNT(1) AS total
        FROM `appdata`.`catalog`.`products` AS p
        WHERE p.tenantId = $tenantId
          AND p.published = TRUE
        """;

    private final Cluster cluster;
    private final BlockingBulkhead countGate;
    private final CatalogAuthorization auth;

    public ProductCountService(
            CouchbaseOperations operations,
            @Qualifier("sqlppCountBulkhead") BlockingBulkhead countGate,
            CatalogAuthorization auth) {
        cluster = operations.getCouchbaseClientFactory()
                .getCluster();
        this.countGate = countGate;
        this.auth = auth;
    }

    public long countPublished(String authenticatedTenantId) {
        auth.requireRead(authenticatedTenantId);

        return countGate.call(() -> {
            var result = cluster.query(
                COUNT_SQL,
                queryOptions()
                    .parameters(JsonObject.create()
                        .put("tenantId", authenticatedTenantId))
                    .readonly(true)
                    .timeout(Duration.ofMillis(800)));

            var rows = result.rowsAsObject();
            if (rows.size() != 1) {
                throw new IllegalStateException(
                    "COUNT must return exactly one row");
            }
            return rows.get(0).getLong("total");
        });
    }
}
```

Notes:

- `800ms` is illustrative; choose based on endpoint deadlines, SLOs, and real data.
- Filter tenant from the security context using named parameters and RBAC—never concatenate raw SQL.
- The query still needs a proper secondary index and `EXPLAIN`; a limiter cannot fix a bad query plan.
- `getLong` relies on numeric JSON mapping compatible with your SDK version.
- When `countGate` is full, no SQL++ request is created; callers receive rejection per API policy.
- Never make nested calls back into the same `countGate` while holding a permit; that risks self-deadlock.
- If an optional count fails, return `countStatus=unavailable` only when allowed by contract—never fabricate `total=0`.

### 10.3. Pair Concurrency Control with Query Design

1. Inspect `EXPLAIN`/Query Profile for frequent query shapes.
2. Index by tenant, filter, and sort; avoid full-scope scans.
3. Keep projections narrow instead of loading full entities for lists.
4. Cap page size and `maxOffset`, using keyset pagination for deep pages.
5. Evaluate `REQUEST_PLUS` only when freshness requires it, and measure index wait cost.
6. Run `COUNT` on-demand or asynchronously rather than counting on every page request.
7. Enforce timeouts/request budgets and measure data vs. count p95/p99 separately.

### 10.4. Two Queries in One HTTP Request

When an endpoint executes a data query and a `COUNT` sequentially, both must share one end-to-end deadline rather than summing arbitrary per-query timeouts. Decide upfront whether a failed `COUNT` allows returning data with `total=null`. If an exact total is mandatory, fail cleanly; never hold a KV/data permit while waiting on a slow `COUNT`.

## 11. Timeouts, Retries, and Circuit Breakers Share One Budget

### 11.1. Deadline Layers

| Deadline | What It Controls | What It Cannot Replace |
| --- | --- | --- |
| HTTP request deadline | Total time the caller waits | Does not guarantee dispatched I/O was cancelled |
| Admission wait | Waiting for an app permit | Does not replace SDK operation timeout |
| SDK KV timeout | Duration of one KV operation | Does not cure overload or broken nodes |
| SDK Query timeout | Duration of a Query operation | Does not cap cumulative multi-query time |
| Reactor `timeout` | Publisher completion deadline | Can still leave late/orphan SDK responses |
| Retry budget | Max attempts, backoff, total duration | Must never extend unboundedly |
| Transaction timeout | Total work inside transaction | Does not replace CAS or durability semantics |

Multi-layer timeouts must compose cleanly: subtract admission wait time from the overall deadline before issuing the SDK operation.

### 11.2. Retries Can Multiply Load

If an app handles 1,000 req/s, 20% hit transient errors, and every caller immediately retries 3 times, backend attempts surge abruptly. The SDK already retries eligible transient reasons. Any added app-level retries must:

- Retry only explicitly **classified** safe errors/actions.
- Enforce max attempts and an overall deadline.
- Apply exponential backoff + jitter—never synchronized immediate retries.
- Pass through the limiter **on every attempt**, never bypassing gates to "rescue" a request.
- Release permits during backoff waits if permits represent active in-flight SDK operations.
- Never retry ambiguous mutations without idempotency or outcome verification.

### 11.3. Reactive Retries Outside the Gate

Example for an idempotent KV read (not to be copied verbatim for writes):

```java
import java.time.Duration;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import reactor.util.retry.Retry;

var mono = sharedReactiveGate.guard(
        () -> collection.get(id))
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(50))
            .maxBackoff(Duration.ofMillis(250))
            .jitter(0.5)
            .filter(error ->
                error instanceof UnambiguousTimeoutException))
    .timeout(Duration.ofSeconds(1));
```

This is a call-site snippet assuming a validated ID and reactive collection. Most read paths **do not need app-level retries** because the SDK already retries appropriately. Placing `retryWhen` outside the gate ensures each attempt re-acquires a permit; `.timeout(...)` bounds the overall flow, though late SDK responses can still occur on cancel. Measure real benefit and tail latency before enabling.

### 11.4. Isolate Circuit Breakers by Workload

A circuit breaker tripping because the Query Service is degraded need not halt healthy KV reads served by the Data Service. Scope breakers per workload or endpoint with SLA-compliant fallbacks. When open, reject or degrade **before the SDK** and record dedicated metrics—never disguise open circuits as 404 or cache misses.

## 12. Batch Imports, Transactions, and Cache Miss Storms

### 12.1. Batching with a Fan-Out Budget

Instead of launching one million `CompletableFuture`s with `allOf`, process in bounded batches:

```text
Bounded queue / 100 records per batch
  -> max 16 active SDK operations
  -> ack/checkpoint processed outcomes
  -> next batch
```

Numbers are illustrative. The Couchbase Java SDK recommends reactive APIs for business-appropriate batching; size batches based on document bytes, write durability, QPS, and memory. A job executor might bound its queue to 64 tasks while **each task launches 1,000 async operations**—enforce limits right at the SDK call.

### 12.2. Transaction Permits Must Span the Commit

If a transaction updates `ProductDocument` plus an audit/outbox record, gating only individual KV calls and releasing permits before commit undercounts active transactions. Bound the **entire transaction lifetime**:

```java
// Architectural snippet; transactionTemplate must be Spring-managed
// and configured with the appropriate Couchbase transaction manager.
return transactionBulkhead.call(() ->
    transactionTemplate.execute(status -> {
        // Repository/Template operations participating in
        // the same transaction context.
        // Update product + insert audit/outbox.
        return result;
    }));
```

The permit stays held across `execute`, covering commit or rollback via the transaction manager. Any raw SDK mutation executed **outside** the Spring transaction context will not roll back automatically. Never acquire nested bulkheads in conflicting orders across transactions, or deadlocks can result.

### 12.3. Writes Require Dedicated Conflict and Idempotency Handling

- `insert` hitting `DocumentExists`: business conflict, not queue overload.
- `save`/`replace` with `@Version` hitting CAS mismatch: optimistic locking, not connection exhaustion.
- `increment` or side-effecting mutations: never blind-retry on ambiguous outcomes.
- Partial bulk-write failures: need checkpoints, replays, or compensation.
- High durability levels lengthen write latency: load-test and budget writes separately.
- Never let a single tenant's bulk import starve online KV reads.

### 12.4. Cache Stampedes Need Two Layers of Defense

Concurrent cache misses on the same hot key can send a burst of identical SQL++ aggregate queries. **Single-flight** coalesces concurrent callers for the same key onto one loader (within scope), while a **bulkhead** caps total concurrent backend loads across all distinct keys. TTL jitter and prewarming soften bursts, yet admission control remains vital when unexpected evictions hit. If cache and source share the same Couchbase cluster, failing open on cache GET without gating backend SQL++ can overwhelm the cluster.

## 13. Do Not Raise SDK Connections or Timeouts Before Diagnosing

The Java SDK exposes settings for I/O, endpoints, timeouts, and HTTP/KV connections, yet tuning knobs **cannot fix** poor query plans or unbounded fan-out.

### 13.1. Investigation Order

1. Count how many SDK operations each HTTP request triggers: repository N+1s, cache misses, `COUNT`, retries, and batches.
2. Cap page sizes and fan-out, drop unnecessary `COUNT`s, and inspect indexes/`EXPLAIN`.
3. Measure SDK pre-dispatch/dispatch times, retry reasons, orphan responses, and server CPU/queues.
4. Add workload-scoped admission control with bounded queues at the application boundary.
5. Measure throughput, p95/p99, rejections, heap/GC, and node/network metrics under representative load.
6. Only then tune SDK KV endpoints, Query HTTP connections, or timeouts against your locked Javadoc/version.
7. Re-test under load after each change to verify you did not merely push the bottleneck onto the server.

### 13.2. Adding Sockets Can Worsen Overload

If heavy `COUNT` aggregations are saturating Query Service CPU, adding HTTP connections lets more `COUNT` requests hit the server simultaneously without making any single query cheaper. On a lossy network, adding endpoints can amplify retries and orphans instead of fixing connectivity.

When every pod runs its own `Cluster` environment, total connections and operations **multiply by replica count**. Raising connections per pod combined with aggressive autoscaling can flood the cluster with far more sockets and in-flight requests than planned.

### 13.3. Reporter Queues Are Not Request Queues

`OrphanReporterConfig.queueLength` and threshold-logging sample queues buffer **diagnostic events**, not hard limits on business SDK requests. Never invent undocumented settings like `maxSdkQueue=100` expecting admission control.

Measure active operations issued by your own adapter through your limiter, and inspect SDK metrics/error contexts to distinguish pre-dispatch, dispatch, and server time. Active permits are not an exact mirror of internal SDK queue depth.

### 13.4. Reuse the Spring-Managed Cluster

Never call `Cluster.connect()` per HTTP request or call `disconnect()` on the Spring-managed `Cluster` after a method. Multiple `Cluster` instances multiply I/O threads, resources, and connection pools. Prefer Spring-managed repositories, `CouchbaseTemplate`, and `CouchbaseClientFactory`.

## 14. Multi-Pod Scale, Tenant Fairness, and Priority Lanes

### 14.1. A Local Semaphore Does Not Cap the Cluster Globally

```text
8 pods × 32 KV permits  = up to ~256 KV ops through limiter
24 pods × 32 KV permits = up to ~768 KV ops through limiter
```

This bounds only **paths passing through the limiter**, excluding other apps, external writers, and background jobs. HPA scaling up pods during latency spikes expands total allowed operations right when Couchbase is already strained.

### 14.2. Deployment-Wide Strategies

| Strategy | Advantage | Limitation |
| --- | --- | --- |
| Per-pod permits sized to replicas | Simple | HPA makes global total fluctuate |
| Gateway per-tenant rate limit | Sheds load before app | Doesn't directly cap SDK concurrency |
| Per-tenant fair queue/budget | Prevents noisy neighbors | Needs tenant identity and scheduling |
| Isolated batch worker pool/queue | Protects online traffic | Operational overhead / durable job infra |
| Distributed quota/coordinator | Closer to cluster-wide cap | Latency, availability, lease complexity |
| HPA paired with server admission/quotas | Controlled app scaling | Couchbase capacity doesn't auto-scale with HPA |
| Per-workload circuit breaker | Cuts calls to failing backend | Not every path has a clean fallback |

Always obtain tenant identity from a **trusted security context**. Never use raw tenant IDs, SKUs, or user IDs as metric tags, and never log sensitive query payloads.

### 14.3. Separate Lanes for Different Workloads

- Online KV reads: dedicated budget to keep latency low.
- KV writes/durability/CAS: distinct throughput and timeout profile from reads.
- SQL++ filters/searches: bounded queries, page sizes, and tuned indexes.
- `COUNT`/analytics/exports: lower-priority lane; offload asynchronously where possible.
- Multi-document transactions: budgeted across transaction lifetime.
- Batch imports/ETL: isolated queue with capacity caps, checkpoints, and retries.

Never acquire two permits in inconsistent orders: workflow A holding a KV permit while waiting on `COUNT` and workflow B holding `COUNT` while waiting on KV can deadlock. Establish a strict acquisition order or release the first permit before starting an unrelated backend phase.

## 15. Observing Bulkheads Alongside SDK and Server Metrics

### 15.1. Metrics to Correlate Side by Side

| Signal | Meaning |
| --- | --- |
| `catalog_bulkhead_active{workload}` | Operations currently holding a permit |
| `catalog_bulkhead_available{workload}` | Permits currently free |
| `catalog_bulkhead_rejected_total{workload,reason}` | Rejections **before** reaching the SDK |
| `catalog_bulkhead_wait_seconds{workload}` | Time spent waiting for admission |
| `catalog_sdk_operation_seconds{workload}` | Latency inside the limiter |
| `catalog_http_response_total{status}` | 2xx/429/503 mix and user impact |
| `catalog_source_inflight{workload}` | Active backend calls via adapter |
| `catalog_retry_total{workload,reason}` | App retries, distinct from SDK retries |
| `catalog_batch_queue_depth` | Executor queue depth (not SDK queue) |
| SDK KV/Query timings | Latency per service and node |
| SDK timeout context / orphan / threshold logs | Pre-dispatch, retries, late responses |
| Couchbase Query Service CPU/queue/index scans | Backend saturation and query plans |
| JVM heap/GC/threads | Thread, future, and queue pressure |
| Cache miss + backend load spikes | Cache stampedes |

The `catalog_*` names are **custom instrumentation suggestions**, not built-in defaults. Never use raw SQL text, tenant IDs, document IDs, or exception messages as metric labels.

### 15.2. Registering a Gauge for the Application Limiter

```java
package com.example.catalog.limits;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BulkheadMetricsConfiguration {

    @Bean
    MeterBinder kvPermitMetrics(
            @Qualifier("kvReadBulkhead") BlockingBulkhead gate) {

        return registry -> Gauge.builder(
                "catalog.bulkhead.active",
                gate,
                BlockingBulkhead::active)
            .tag("workload", "kv_read")
            .register(registry);
    }
}
```

This gauge tracks active calls **inside `BlockingBulkhead`**, not internal operations pending inside the Java SDK. To count rejections, increment a Counter explicitly on acquire failure or in a contract wrapper—never count every `RuntimeException` as a rejection.

### 15.3. Combining Observability from the SDK

Per Couchbase Java SDK documentation:

- `LoggingMeter` emits operation durations by service/node when enabled, and integrates with Micrometer/OpenTelemetry.
- `ThresholdLoggingTracer` records requests exceeding latency thresholds to pinpoint encode, dispatch, or server delays.
- `OrphanReporter` logs responses arriving after callers stopped waiting, aiding timeout/cancel investigations.
- `TimeoutException.context()` exposes operation type, retry reasons, timings, and endpoints.

An orphan log is **not** instantaneous queue depth; a timeout can stem from slow Query Service execution or network issues rather than a full SDK pending queue. Scrub raw document IDs or queries from error contexts if they contain sensitive data.

### 15.4. Minimum Dashboard

1. QPS, API p50/p95/p99, and **429/503 rates**.
2. Active/available permits, rejection ratios, and wait times per workload.
3. SDK KV/Query timings, timeouts/retryReasons, orphan and threshold counts.
4. Couchbase Data/Query/Index Service CPU, queues, and scanned/fetched rows.
5. Executor queues, threads, JVM heap/GC, and async in-flight counts.
6. Cache miss/backend load spikes, `COUNT` QPS, and transaction lifetimes.
7. Replica count and estimated deployment-wide permit budget.

Never report only the p95 of **accepted requests**: if 70% of requests are rejected, the remaining 30% may look fast while availability and SLOs have collapsed.

## 16. Testing Blocking Bulkheads: Rejections and Permit Release on Failure

Prove that **no new SDK request is initiated** when the gate is full, and no permits leak when the loader throws.

### 16.1. JUnit Test Coordinated with `CountDownLatch`

```java
package com.example.catalog.limits;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class BlockingBulkheadTest {

    @Test
    void rejectsThirdRequestWhileTwoAreActive()
            throws Exception {

        var gate = new BlockingBulkhead(2, Duration.ZERO);
        var pool = Executors.newFixedThreadPool(2);
        var entered = new CountDownLatch(2);
        var release = new CountDownLatch(1);

        try {
            var first = pool.submit(() ->
                gate.call(() -> {
                    entered.countDown();
                    release.await();
                    return 11;
                }));

            var second = pool.submit(() ->
                gate.call(() -> {
                    entered.countDown();
                    release.await();
                    return 22;
                }));

            assertTrue(entered.await(5, TimeUnit.SECONDS));
            assertThat(gate.active()).isEqualTo(2);
            assertThat(gate.available()).isEqualTo(0);

            // Third operation never invokes the source Callable.
            assertThatThrownBy(() -> gate.call(() -> 33))
                    .isInstanceOf(RejectedExecutionException.class);

            release.countDown();

            assertThat(first.get(5, TimeUnit.SECONDS))
                    .isEqualTo(11);
            assertThat(second.get(5, TimeUnit.SECONDS))
                    .isEqualTo(22);

            assertThat(gate.active()).isZero();
            assertThat(gate.available()).isEqualTo(2);

        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }

    @Test
    void releasesPermitAfterFailure() {
        var gate = new BlockingBulkhead(1, Duration.ZERO);

        assertThatThrownBy(() -> gate.call(() -> {
            throw new IllegalStateException("simulated source error");
        })).isInstanceOf(IllegalStateException.class);

        assertThat(gate.active()).isZero();
        assertThat(gate.available()).isEqualTo(1);
    }
}
```

This test uses fake operations (no Couchbase server needed) while thoroughly verifying gate logic and thread coordination. `CountDownLatch` avoids flaky `Thread.sleep()` timings. Always release latches inside `finally` so failed tests never leave worker threads hanging.

### 16.2. Testing Interruption and Caller Timeouts

Add tests for:

- Thread waiting in `tryAcquire(wait)` gets interrupted → interrupt flag restored, unacquired permit not released.
- `Callable` throws `RuntimeException` or checked `Exception` → permits released.
- Backend read hits SDK timeout and throws → permits released.
- Many requests arrive when permits are full with bounded wait → no thread waits indefinitely.
- With `maxConcurrent=1`, verify why nested gate acquisition deadlocks and must be avoided.
- Verify repository is never invoked when `RejectedExecutionException` is thrown.

**Never** treat fake-operation gate tests as proof Couchbase Server handles multi-pod production loads; run the integration and load tests in Section 18.

## 17. Testing Async/Reactive: Completion, Cancellation, and Queue Admission

### 17.1. `AsyncKvGate` with an Uncompleted Actual Future

```java
package com.example.catalog.limits;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RejectedExecutionException;

import org.junit.jupiter.api.Test;

class AsyncKvGateTest {

    @Test
    void holdsPermitUntilActualFutureCompletes() {
        var gate = new AsyncKvGate(1);

        var pending = new CompletableFuture<String>();
        var first = gate.call(() -> pending);

        assertThat(gate.available()).isZero();

        // Second request's supplier is never invoked.
        var next = gate.call(() -> {
            throw new AssertionError("SDK call must not start");
        });

        assertThatThrownBy(next::join)
                .isInstanceOf(CompletionException.class)
                .hasCauseInstanceOf(RejectedExecutionException.class);

        pending.complete("value");

        assertThat(first.join()).isEqualTo("value");
        assertThat(gate.available()).isEqualTo(1);
    }

    @Test
    void releasesOnExceptionalCompletion() {
        var gate = new AsyncKvGate(1);
        var actual = new CompletableFuture<String>();

        var result = gate.call(() -> actual);
        actual.completeExceptionally(
                new IllegalStateException("simulated SDK failure"));

        assertThatThrownBy(result::join)
                .isInstanceOf(CompletionException.class);
        assertThat(gate.available()).isEqualTo(1);
    }
}
```

Also test a supplier throwing **before returning a future**; the gate must release the permit. When downstream cancels a returned future, inspect the actual SDK future and orphan logs in integration tests: API cancellation does not instantly halt remote work.

### 17.2. `ReactiveSdkGate` and `StepVerifier`

Add the appropriate test dependency, e.g., `reactor-test` via Spring Boot dependency management:

```groovy
dependencies {
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

```java
package com.example.catalog.limits;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.RejectedExecutionException;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveSdkGateTest {

    @Test
    void doesNotSubscribeSourceWhenFull() {
        var gate = new ReactiveSdkGate(1);

        var active = gate.guard(
            () -> Mono.<String>never()).subscribe();

        try {
            assertThat(gate.available()).isZero();

            StepVerifier.create(
                gate.guard(() -> Mono.just("later")))
                .expectError(RejectedExecutionException.class)
                .verify();

        } finally {
            active.dispose();
        }

        // doFinally releases when this pipeline cancels.
        assertThat(gate.available()).isEqualTo(1);
    }

    @Test
    void permitIsReturnedOnSuccessAndError() {
        var gate = new ReactiveSdkGate(1);

        StepVerifier.create(
                gate.guard(() -> Mono.just("ok")))
            .expectNext("ok")
            .verifyComplete();

        assertThat(gate.available()).isEqualTo(1);

        StepVerifier.create(
                gate.guard(() ->
                    Mono.<String>error(
                        new IllegalStateException("failed"))))
            .expectError(IllegalStateException.class)
            .verify();

        assertThat(gate.available()).isEqualTo(1);
    }
}
```

**Important:** This tests the reactive gate, not whether an SDK request was aborted on the server upon subscriber cancellation. `doFinally(CANCEL)` frees pipeline quota; late SDK responses may still arrive. Verify cancellation, timeouts, and pending requests for your SDK version via integration tests and observability.

### 17.3. `concurrency=16` Is Not a Global Bound

If 100 subscribers run `Flux.flatMap(..., 16, 1)` concurrently, pipelines can launch roughly 1,600 inner subscriptions. Test 100 independent pipelines sharing **one `sharedReactiveGate`** to prove total active backend subscriptions never exceed the configured gate limit before SDK calls start.

Measure **currently active backend calls**, not just Netty thread count, because reactive APIs multiplex many requests across a few threads.

## 18. Integration, Load, and Fault Tests on Representative Couchbase

Run against a test Couchbase cluster with realistic data volumes, buckets/scopes/collections/secondary indexes, and resources matching production. Never run stress or fault injection against production without an approved operational plan.

### 18.1. Suggested Load Matrix

| Scenario | Setup | Verification |
| --- | --- | --- |
| KV baseline | 1 replica, 10–200 QPS, ungated | Throughput, latency, SDK timeouts |
| Gated KV | max 8/16/32/64, identical traffic | Saturation throughput and rejection ratio |
| Count aggregate | 100+ concurrent COUNTs on large tenant | Query Service p99/CPU, count lane |
| Multi-tenant | One tenant sends 10x load of others | Fairness/quotas, zero starvation |
| 8 pods | 32 permits per pod | Total SDK ops and cluster capacity |
| HPA scale-out | Scale from 8 to 24 pods | Total permit budget and node latency |
| Many unique keys | Uncached, wide fan-out | Bulkhead vs. single-flight |
| Hot cache key expiry | 1 key misses concurrently | Stampede control and backend in-flight |
| Batch import | 1 million docs in chunks | Queue depth, write p99, online impact |
| Cache unavailable | Cache GET fails open | Backend QPS stays within budget |
| Slow Query node | Fault simulation | Threshold/orphan logs, retries, 503s |
| Network delay/loss | Added app-to-cluster latency | Timeouts, retries, memory/futures |
| Query plan regression | Drop/alter test index | Limiter prevents overload, doesn't fix query |
| Multi-doc Spring transaction | Audit/outbox transaction | Permit held through commit/rollback |
| Ambiguous write timeout | Inject dropped response | Verify idempotency, zero blind retries |
| Reactive cancel | Caller cancels post-dispatch | Gate release and late responses |
| Shutdown/redeploy | Stop pod with in-flight ops | Stop admission, drain, timeout, restart |

### 18.2. Sizing Initial Limits via Load Testing

1. Start from a low-QPS baseline with SDK and Query Service metrics enabled.
2. Measure per-operation mean/p95/p99 separately for KV, SQL++ search, `COUNT`, and writes.
3. Estimate mean concurrency via QPS × mean latency to establish a safe starting bound.
4. Start with small max permits and step upward in tests, recording throughput, p99, rejection ratio, GC, and node CPU/queues.
5. Once raising permits stops lifting throughput while p99/timeouts climb, you have reached or passed saturation.
6. Pick a value satisfying the latency SLO with **headroom margin**, never peak ideal-condition throughput.
7. Inject bursts, timeouts/retries, and outages; verify graceful load shedding instead of queue accumulation.
8. Repeat across production-like pod counts and adjust total budgets.
9. Measure cross-workload impact (online KV reads vs. `COUNT`/batch).
10. Document results alongside SDK/Spring/Server versions, index DDLs, data size, network, and hardware for future upgrades.

### 18.3. Failure Criteria Treated as Release Blockers

- Unbounded executor queue growth or unbounded heap usage from pending futures.
- Full gate still allowing SDK operations from the protected code path.
- Permit leaks on error/cancellation, degrading availability over time.
- Heavy load from one tenant completely starving other tenants outside quota policy.
- Retry storms multiplying SDK QPS several-fold over incoming QPS and cratering p99.
- Ambiguous-timeout writes retried blindly, causing duplicate side effects.
- Clients receiving 404/empty results when a bulkhead rejected or the SDK timed out.
- Reactive pipelines blocking the event loop via `.block()` or blocking semaphore waits.
- HPA pushing total deployment operations past cluster capacity budgets.
- "Fixes" that merely lengthen timeouts—masking errors briefly while heap and queues grow unchecked.

### 18.4. Before/After Comparison

| Hypothetical Metric | Before Admission Control | After Bounded Admission |
| --- | ---: | ---: |
| Successful HTTP throughput | 700/s | 680/s |
| SDK Query p99 | 4.0s | 350ms |
| Java heap pending futures | Climbing continuously | Stable |
| Executor queue depth | Unbounded | Capped at capacity |
| 503 / rejections | 0 (followed by 30% timeouts) | 5% during burst |
| Backend timeouts | 30% during burst | 1% during burst |
| Backlog recovery post-burst | Several minutes | A few seconds |

**Numbers are purely illustrative**, not real benchmarks. The primary win is **system health and fast recovery**; effective admission control sheds excess load to protect quality of service for accepted requests. Monitor user SLOs and priority policies so rejections are never overused.

## 19. Operations: Playbook When SDK Timeouts or Queues Spike

### 19.1. Investigation Path

1. Confirm whether **incoming QPS**, page size, `COUNT` volume, or traffic mix shifted.
2. Isolate whether errors cluster in KV, Query, transactions, or across the whole SDK.
3. Inspect active/available permits, rejection counts, and admission wait times.
4. Inspect application executor queues, heap/GC, and pending future counts.
5. Analyze SDK `TimeoutException` context: pre-dispatch, retries, endpoints, latencies; check threshold and orphan logs.
6. Check Couchbase Data/Query/Index Service CPU, query plans, index scans/fetches, and networking.
7. Hunt for N+1 calls, huge fan-outs, `COUNT` on every page, cache stampedes, or overlapping batch imports.
8. If the backend nears saturation, throttle admission and batch concurrency cleanly, cap retries, and shield online traffic.
9. If a node or network link is degraded, prioritize cluster/network remediation over globally raising timeouts.
10. If autoscaling inflated total permits, adjust per-pod quotas or autoscaling ceilings.
11. Once errors clear, ramp capacity back up gradually while watching p99, errors, heap, and rejections.
12. Add reproducible regression/fault tests to prevent recurrence.

### 19.2. Never Confuse Timeouts with Not-Found

An SDK `DocumentNotFoundException` on KV get differs fundamentally from an SDK `TimeoutException`, a limiter `RejectedExecutionException`, an auth `SecurityException`, and an optimistic-locking conflict. Each has distinct semantics and HTTP/API mappings; returning `Optional.empty()`/404 for every failure masks overload.

### 19.3. Rolling Out and Rolling Back Limiters

- Enable metrics before changing policies to capture a baseline.
- Externalize max-permit values via feature flags/config rather than hardcoding magic numbers.
- Step limits up or down incrementally while monitoring backend p99 and rejection ratios.
- Invalid configs must **fail safely**, never creating a semaphore with near-infinite permits.
- Keep a policy rollback runbook ready if rejections spike while the server still has headroom.
- Verify graceful shutdown/drain periods for in-flight accepted work on pod termination.
- Never tweak a live semaphore via ad-hoc extra `.release()` calls that break permit invariants; if dynamic resizing is needed, use a tested purpose-built limiter.

## 20. Checklist and Practice Exercises

### 20.1. Production Checklist

- [ ] Distinguished concurrency, throughput, latency, and queue depth metrics.
- [ ] Mapped the full request path: HTTP → app gate → SDK → Couchbase service.
- [ ] Separate budgets for KV reads/writes, SQL++/COUNT, transactions, and background jobs.
- [ ] Permits acquired (or requests cleanly rejected) before creating SDK operations.
- [ ] Zero unbounded queues, futures, or async operation lists.
- [ ] Blocking gates use bounded waits; reactive gates never block the event loop.
- [ ] Permits released in `finally`/`whenComplete`/`doFinally` matching exact operation lifecycle.
- [ ] Async future callbacks do not release permits right at submission time.
- [ ] Reactor `flatMap` concurrency treated as per-subscription only; global gate added where needed.
- [ ] Batches enforce chunk sizes and max in-flight caps without holding all rows/futures in heap.
- [ ] `COUNT`, page sizes, and deep offsets bounded at the API boundary.
- [ ] Timeouts fit request deadlines; retries use max attempts, backoff, and jitter.
- [ ] Ambiguous-timeout writes never retried without idempotency or outcome checks.
- [ ] No conflicting bulkhead nesting orders that could deadlock.
- [ ] Transaction-level permits span full commit/rollback lifecycles.
- [ ] Tenant quotas and fairness tied to authenticated identities without leaking data.
- [ ] HPA and replica counts factored into total concurrent SDK operations.
- [ ] Connections and timeouts never raised without first measuring bottlenecks.
- [ ] SDK threshold/orphan logs, error contexts, and server metrics actively monitored.
- [ ] Dashboards track active, rejected, errors, p95/p99, and user SLOs—not just success p99.
- [ ] Tested success, failure, interruption, cancellation, timeouts, outages, full queues, and multi-pod scale.
- [ ] Runbooks ready for load shedding, recovery, and limiter config rollback.

### 20.2. Practice Exercises

Practice only on a test Couchbase cluster with configured buckets/scopes/collections; never stress-test or inject network faults in production.

1. Map every queue along the path from HTTP request to KV/Query Service; annotate which component owns each queue.
2. At 400 req/s and 25 ms mean SDK latency, apply Little's Law to estimate average in-flight count.
3. Raise latency to 250 ms, recalculate, and explain the backlog risk.
4. Build `BlockingBulkhead(max=2)` over a fake source using latches so three callers contend for permits; verify the third rejects.
5. Make the fake source throw; verify `active=0` and permits are restored.
6. Interrupt a thread waiting for a permit; verify no permit leaks.
7. Place the gate ahead of `repository.findById`; prove the repository is never invoked upon rejection.
8. Configure separate gates for KV reads and SQL++ `COUNT`; verify exhausting `COUNT` permits does not block KV reads.
9. Create `ThreadPoolExecutor(8 threads, 64 queue)`; submit past capacity and verify `AbortPolicy`.
10. Test an unbounded queue in a constrained sandbox; observe memory/latency growth and document why it is unsafe for production.
11. Write `AsyncKvGate` with a pending `CompletableFuture`; test completion, failure, cancellation, and release behavior.
12. Create a 10,000-ID producer; replace one-shot futures with bounded batches or `flatMap` concurrency.
13. Use Reactor `flatMap(..., 16, 1)` and measure active SDK backend operations.
14. Start 100 concurrent reactive subscriptions; prove a per-`Flux` limit is not global.
15. Add a singleton `ReactiveSdkGate` and `StepVerifier` tests for errors and cancellation.
16. Test `Mono.timeout` with a slow SDK get and observe late responses/orphan logs on the test cluster.
17. Run aggregate `COUNT` with and without a matching index; measure Query Service CPU/p99.
18. Lower concurrent `COUNT` permits from 32 to 4; compare throughput, p99, rejection ratio, and KV impact.
19. Implement jittered retries strictly for safe KV reads; measure attempts before/after and total deadline compliance.
20. Simulate `AmbiguousTimeoutException` on a write and design idempotency verification before retrying.
21. Run a batch import sharing a cluster with online reads; isolate queues/permits to verify QoS.
22. Run a Product + Audit transaction with a transaction-level permit, measuring across commit/rollback.
23. Trigger hot-cache-key expiry combining single-flight + backend bulkhead; measure backend QPS.
24. Run 8 pods at 32 permits/pod, then scale to 24 pods; record total budget and cluster p99.
25. Design per-tenant fairness so a hot tenant cannot monopolize all permits.
26. Register Micrometer gauges/counters for active/rejected/wait metrics and correlate with SDK metrics.
27. Use SDK threshold/orphan logs and `ErrorContext` to separate slow server queries from pre-dispatch delays.
28. Build a three-layer admission/SDK/server dashboard including rejections and error budgets.
29. Write a runbook for rising `COUNT` timeouts following a query/index rollout.
30. Compare raising KV connections, raising timeouts, lowering concurrency, and fixing indexes using load-test evidence.

### 20.3. Self-Check Questions

1. How does an HTTP worker queue differ from SDK pre-dispatch pending requests?
2. Under what conditions does Little's Law relate throughput, latency, and concurrency?
3. Why can raising timeouts swell queues and memory consumption?
4. How does a semaphore differ from a rate limiter, circuit breaker, and single-flight?
5. Why must permits be acquired **before the SDK operation**?
6. In blocking code, what invariant does `finally` protect?
7. Why is `tryAcquire(5s)` wrong on a Reactor event loop?
8. Does a `ThreadPoolExecutor` with `queue=64` prevent a job from spawning 10,000 async operations?
9. Why does `AsyncKvGate` release on actual future completion rather than immediately after submission?
10. Does caller cancellation guarantee the server stopped processing the request?
11. Does `flatMap(concurrency=16)` across 100 subscribers cap the whole app at 16?
12. Why does `Flux.collectList` require an upper bound on data size?
13. Which backend resources does a `COUNT` query consume differently from a KV get?
14. When should you use `Slice` instead of exact `COUNT` to cut load?
15. Why must timeouts or 503s never be converted into `Optional.empty()`?
16. What policy is required before retrying a mutation after an ambiguous timeout?
17. Why can combining SDK retries and app retries trigger a retry storm?
18. When must a permit span the entire transaction commit?
19. Why can HPA worsen Couchbase overload even as app replicas scale up?
20. Can internal SDK queue depth be inferred directly from active permits?
21. What do orphaned responses and threshold logs indicate?
22. Why should KV, SQL++ `COUNT`, transactions, and batch work use separate lanes?
23. When Query Service CPU is already saturated, will adding HTTP connections help?
24. Which metrics must you report to prove admission control meets SLOs?

## Official References

- [Spring Data Couchbase — Reference Documentation](https://docs.spring.io/spring-data/couchbase/reference/).
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — Reactive Couchbase Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/reactiverepository.html).
- [Couchbase Java SDK — Async and Reactive APIs / Batching](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-async-apis.html).
- [Couchbase Java SDK — Client Settings (timeouts, connections)](https://docs.couchbase.com/java-sdk/current/ref/client-settings.html).
- [Couchbase Java SDK — Handling Errors, Retry Strategies and Timeout Context](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html).
- [Couchbase Java SDK — Metrics Reporting](https://docs.couchbase.com/java-sdk/current/howtos/observability-metrics.html).
- [Couchbase Java SDK — Request Tracing / Threshold Logging](https://docs.couchbase.com/java-sdk/current/howtos/observability-tracing.html).
- [Couchbase Java SDK — Orphaned Requests Logging](https://docs.couchbase.com/java-sdk/current/howtos/observability-orphan-logger.html).
- [Couchbase Java SDK — Query API](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).
- [Couchbase SQL++ — Query Optimization and Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-intro/index.html).
- [Reactor Reference — Backpressure and Operators](https://projectreactor.io/docs/core/release/reference/).
- [Micrometer — Instrumentation / Metrics Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html).

> **Version and scope limitations:** Snippets illustrate Spring Data Couchbase, Java SDK, Reactor, Java concurrency, and Micrometer architecture. Default APIs/timeouts, retry strategies, cancellation semantics, Query Service performance, and transaction participation must be verified against locked dependency and cluster versions. A sound gate does not guarantee an optimal query plan or strong data consistency. This lesson was authored at **Knowledge STEP 4**; Gradle runs, benchmarks, integration tests, and **Content QA STEP 6** have not yet been executed and belong to the subsequent testing and evaluation phase.
