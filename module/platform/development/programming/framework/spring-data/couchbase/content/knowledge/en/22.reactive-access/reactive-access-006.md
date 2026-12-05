# Limiting Concurrent Operations to Protect the Cluster

In **SPRING_DATA_COUCHBASE**, reactive APIs help an application compose and coordinate many non-blocking I/O operations using `Mono` and `Flux`. However, **non-blocking threads do not mean the system can send unlimited requests to Couchbase**. If one request calls `flatMap(repository::findById)` over 20,000 IDs, or hundreds of concurrent HTTP requests trigger heavy SQL++ queries, the cluster still has to spend CPU, memory, network bandwidth, Query Service, Index Service, and key-value (KV) resources to serve them.

This lesson belongs to the **Reactive Access** chapter and focuses on **limiting concurrent operations to protect the cluster**. We will distinguish *in-flight concurrency* limits from *throughput/rate limits*, backpressure, and queues; use `flatMap(..., concurrency)`, `concatMap`, and a non-blocking **bulkhead**; tune retries, timeouts, tenant authorization, and load observability. From there, we connect Reactor-layer decisions to Couchbase operational reality: buckets/scopes/collections, document mapping, repositories, `ReactiveCouchbaseTemplate`, SQL++ queries, indexes, TTL, CAS, transactions, and data consistency.

> **Principle:** Reactive saves threads while waiting on I/O; it **does not increase Couchbase Server's capacity**. Protecting the cluster requires deliberate limits at **multiple scopes**, controlled retries, bounded queues, indexed queries, and observing results as real load changes.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why unbounded or mis-scoped `Flux.flatMap` calls can generate too many concurrent operations.
2. Distinguish **concurrency**, **rate/throughput**, **backpressure**, **buffers/queues**, **timeouts**, and **connection pools**.
3. Use `flatMap(mapper, maxConcurrency)` to cap active inner publishers within a processing stream.
4. Know when `concatMap` fits and why it is not the default choice for every read workload.
5. Identify limits **per Flux**, **per HTTP request**, **per application/pod**, **per tenant**, and **across the whole fleet**.
6. Design a bulkhead using **non-blocking permit acquisition** and intentional error responses when capacity is exhausted.
7. Combine concurrency limits, bounded queues, rate limits, deadlines, and retry budgets to prevent a *retry storm*.
8. Distinguish KV lookup limits from SQL++ query limits, and know how to use indexes and `EXPLAIN`.
9. Evaluate the impact of CAS conflicts, TTL, scan consistency, and transactions on concurrency choices.
10. Verify configurations with `StepVerifier`, p95/p99 metrics, in-flight counts, error rates, and representative load tests.

## 2. Why Can the Cluster Overload Even When the App Is Non-Blocking?

Suppose an endpoint receives a list of 2,000 document IDs and runs:

```java
Flux<Customer> customers = Flux.fromIterable(customerIds)
    .flatMap(repository::findById);
```

`findById` returns `Mono<Customer>`, so `flatMap` may subscribe to multiple inner publishers according to **Reactor's default mechanism and limit for your version**. That default is not a capacity policy for a specific cluster. Under many concurrent HTTP requests, operations sent to Couchbase can surge rapidly.

Consequences can include:

- **KV Service:** extra read/write operations, network and command-processing pressure, and timeouts.
- **Query Service:** many simultaneous SQL++ queries needing planning, data fetching, sorting, and aggregation.
- **Index Service:** many concurrent index scans, increasing resource pressure and latency.
- **Application:** more pending publishers, response buffers, object mapping, and retry queues.
- **Business logic:** concurrent updates to the same document causing CAS conflicts; poorly designed retries creating contention loops.
- **Users:** rising p95/p99 latency, long waits, and timeouts even while app CPU remains modest.

`Mono` and `Flux` solve **the I/O consumption model**, not whether the server has capacity to handle every operation the app emits.

### 2.1. Common Overload Feedback Loop

```mermaid
flowchart TD
    A[Many HTTP requests] --> B[Flux / flatMap per request]
    B --> C{Is there a global cap?}
    C -- No --> D[Many KV and SQL++ ops in-flight simultaneously]
    D --> E[Latency spikes and timeouts]
    E --> F[Simultaneous retries]
    F --> D
    C -- Yes --> G[Bulkhead + admission control]
    G --> H[Appropriate concurrency]
    H --> I[Couchbase processes with observable latency]
```

This diagram shows a **vicious feedback loop**: when the cluster slows down, more operations pile up in flight; if clients retry immediately without bounds, new load drives the cluster deeper into overload.

## 3. Five Easily Confused Concepts

| Concept | Question it answers | What it does **not** do automatically |
| --- | --- | --- |
| **Concurrency / in-flight** | How many operations are active/awaiting results at the same time? | Does not guarantee a fixed operations-per-second rate. |
| **Rate limit** | How many operations may enter within a time window? | Does not keep in-flight low if each operation becomes very slow. |
| **Backpressure** | How many elements does downstream request from upstream via `request(n)`? | Does not add SQL++ `LIMIT` or enforce cluster-wide caps. |
| **Queue / buffer** | How many operations wait when no slot is free? | Does not add cluster capacity; large queues increase latency/RAM. |
| **Timeout / deadline** | How long may an operation wait at most? | Does not guarantee cancelling an already-sent Couchbase command or rolling back a mutation. |

**Example:** If one operation takes 50 ms, 10 in-flight slots can handle many operations per second when nothing else bottlenecks. When latency rises to 1 second, those same 10 slots serve far fewer operations per second. Thus the same concurrency cap **does not yield a constant QPS**.

### 3.1. Concurrency Does Not Equal Thread Count

A `Mono` can await I/O without occupying a dedicated blocking thread. Hence `flatMap(..., 16)` means at most a certain number of inner publishers active per Reactor logic, **not** creating 16 threads or 16 connections.

Likewise, schedulers, connection pools, and internal Couchbase SDK parameters are not the same thing as Reactor concurrency. Moving an already non-blocking reactive call onto `boundedElastic()` does not reduce Query Service load.

### 3.2. Backpressure Is Not a Rate Limiter

`Flux.limitRate(n)` affects how elements are requested from upstream; `Flux.take(n)` caps items delivered downstream. Neither guarantees "at most n Couchbase operations per second across the application."

To cap operations over time, enforce a real rate-limiting policy at the appropriate layer; to cap simultaneously running operations, use an in-flight limiter/bulkhead.

## 4. Choosing the Right Scope for Limits

The same number `8` means very different things at different scopes.

| Scope | Example | What to watch out for |
| --- | --- | --- |
| **One Flux / batch** | `flatMap(repo::findById, 8)` | Each batch/request has up to ~8 inners per operator; multiple batches add up. |
| **One HTTP request** | Up to 8 fan-out lookups/request | 200 requests can trigger up to 1,600 lookups without a shared cap. |
| **One app instance/pod** | Bulkhead of 32 KV subscriptions | Multiple pods multiply total load capacity. |
| **One tenant** | Tenant A gets a dedicated budget | Large tenants do not starve small tenants' slots. |
| **One workload/API class** | 32 KV reads, 8 heavy SQL++ queries | Prevents heavy queries from exhausting lightweight operation budgets. |
| **Multi-instance/system-wide** | Distributed rate/admission control | An in-process semaphore alone cannot cap the whole application fleet. |

**Never document in runbooks that `flatMap(..., 8)` limits the entire application to eight Couchbase operations.** It only caps concurrent child publishers within that single operator instance.

### 4.1. Example of Load Multiplication Across Requests

An endpoint allows up to 12 concurrent reads per request:

```java
Flux<Customer> results = Flux.fromIterable(ids)
    .flatMap(repository::findById, 12);
```

If 100 requests run simultaneously, the theoretical budget reaches roughly **1,200 active inner lookups** before counting other tasks. This number merely illustrates multiplying a local cap, not measured throughput or a guarantee the server handles that many at once.

Therefore, combine **local per-batch limits** with **shared per-instance limits** and fleet-wide load policies as the application scales.

## 5. Spring Data Couchbase Context for This Lesson

Suppose the CRM stores customers in bucket `app`, scope `crm`, and collection `customers`:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "display_name": "Lan Anh",
  "status": "ACTIVE",
  "loyalty_points": 120
}
```

Document ID `customer::tenant-a::C001` is stored in key-value metadata. Entity:

```java
package example.crm;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_code")
    private String customerCode;

    @Field("display_name")
    private String displayName;

    @Field
    private String status;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Version
    private Long version;

    protected Customer() { }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Integer getLoyaltyPoints() { return loyaltyPoints; }

    public void setLoyaltyPoints(Integer value) {
        this.loyaltyPoints = value;
    }

    // Business constructors and other accessors omitted.
}
```

`@Field` maps Java properties to JSON names, e.g., `loyaltyPoints` → `loyalty_points`. `@Version` participates in optimistic locking/CAS depending on the API and Spring Data Couchbase release. Do not assume this version is a regular JSON field.

Repository:

```java
package example.crm;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface CustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

### 5.1. KV and SQL++ Are Two Distinct Load Classes

`findById(id)` typically performs a **key-value lookup** by document ID. `findByTenantIdAndStatus` is typically translated by Spring Data Couchbase into **SQL++** over JSON fields via the Query Service and secondary indexes.

```text
findById(id)                       -> KV Service
findByTenantIdAndStatus(...)       -> SQL++ / Query Service / Index Service
```

This matters when budgeting concurrency: **a large SQL++ scan can cost orders of magnitude more than a KV get by ID**. Never share one blind cap or treat every operation as equal cost without real measurements.

## 6. First Limit: `Flux.flatMap(..., concurrency)`

Example fetching customers by ID:

```java
import reactor.core.publisher.Flux;

public Flux<Customer> loadCustomers(
        java.util.List<String> customerIds) {

    return Flux.fromIterable(customerIds)
        .flatMap(repository::findById, 8);
}
```

`8` is the **maximum number of inner publishers processed concurrently within this Flux**. It helps avoid subscribing to every operation in a long batch all at once.

Keep in mind:

- It does not cap the whole application; each request can spin up another Flux.
- It does not control the number of TCP connections or Couchbase nodes used.
- If inner publishers have retries, multiple attempts can occur per retry policy.
- If downstream cancels, commands already sent to Couchbase may still finish.
- With `flatMap`, emission order can differ from input order because I/O completes asynchronously.

### 6.1. Match Concurrency to Task Cost

```java
Flux<Customer> byId = Flux.fromIterable(ids)
    .flatMap(repository::findById, 8);
```

This can be a reasonable starting point for KV lookups. Yet if each inner is a heavy SQL++ query:

```java
Flux<Customer> heavy = Flux.fromIterable(statusFilters)
    .flatMap(filter ->
        repository.findByTenantIdAndStatus(
            authenticatedTenant,
            filter
        ),
        3
    );
```

even concurrency `3` can be expensive if each query is unselective and scans/sorts millions of documents. In that case, designing an index or **consolidating into a single set-based SQL++ query** matters far more than tweaking the concurrency number.

### 6.2. Do Not Rely Only on Library Defaults

`flatMap(mapper)` uses Reactor's default concurrency/prefetch settings; defaults can vary by version and do not reflect your cluster's safe capacity. Whenever a fan-out path can grow large, **declare an explicit limit** and re-measure when workloads change.

## 7. `concatMap` and `flatMapSequential`: Purpose-Driven Limits

`concatMap` executes inner publishers one at a time:

```java
Flux<Customer> serial = Flux.fromIterable(customerIds)
    .concatMap(repository::findById);
```

This preserves operation execution order within **one subscription**. It is especially useful for dependent event sequences on a document, though not ideal for large batches of independent reads.

`flatMapSequential` can subscribe to multiple inners at once while emitting output in input order:

```java
Flux<Customer> ordered = Flux.fromIterable(customerIds)
    .flatMapSequential(repository::findById, 8);
```

It **does not serialize writes**. Two mutations may execute concurrently and merely emit results in order; never use it as a substitute for `concatMap` when one write must finish before the next starts.

| Requirement | Choice |
| --- | --- |
| Independent KV lookups, order irrelevant | `flatMap(..., maxConcurrency)` |
| Events must run one after another in one pipeline | `concatMap` |
| Independent KV lookups, ordered output | `flatMapSequential(..., maxConcurrency)` |
| Entire app/pod must share a single cap | Bulkhead/admission control outside `flatMap` |
| Fleet-wide cap across many pods | Distributed coordination or operational quotas at the right layer |

### 7.1. Order Is Not Atomicity

If save commands are chained with `concatMap`, an earlier operation can commit before a later operation fails. `concatMap` provides neither rollback, transactions, nor serialization across separate application instances.

For updates to the same document, combine CAS/`@Version` with conflict handling. For multi-document all-or-nothing guarantees, use the Couchbase transaction API appropriate to your SDK/Spring Data release.

## 8. Per-Request Limits Are Not Enough: Need a Shared Bulkhead

A **bulkhead** bounds how much work can run concurrently in a resource pool. If an app serves 300 HTTP requests, each using `flatMap(..., 8)`, total I/O can still overwhelm the cluster. Placing a bulkhead at the shared call layer enforces a common budget across requests.

Two common policies:

1. **Fail fast:** if no slot is free, reject immediately without blocking the event loop or growing a queue.
2. **Bounded waiting:** allow up to a capped queue size/wait duration; reject once the queue or deadline expires.

**Never** call blocking `Semaphore.acquire()` inside a reactive callback on an event-loop thread. If waiting for slots is mandatory, build a bounded **asynchronous admission** mechanism supporting cancellation; never spawn thousands of `Mono.delay` polling loops indefinitely.

## 9. Non-Blocking Bulkhead Example Using `tryAcquire`

A Java pattern within one application instance illustrating a **fail-fast cap**:

```java
package example.crm;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;
import reactor.core.publisher.Mono;

public final class ReactiveInFlightBulkhead {

    private final Semaphore permits;

    public ReactiveInFlightBulkhead(int maxInFlight) {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException(
                "maxInFlight must be positive"
            );
        }
        this.permits = new Semaphore(maxInFlight);
    }

    public <T> Mono<T> protect(Supplier<Mono<T>> action) {
        return Mono.defer(() -> {
            if (!permits.tryAcquire()) {
                return Mono.error(new RejectedExecutionException(
                    "Couchbase operation budget exhausted"
                ));
            }

            return Mono.defer(action)
                .doFinally(signal -> permits.release());
        });
    }
}
```

Design notes:

- `tryAcquire()` is **non-blocking**; when slots are exhausted it returns false immediately.
- Wrapping permit acquisition in `Mono.defer` ensures work only happens on subscription.
- `Mono.defer(action)` keeps publisher construction inside the signal chain so synchronous exceptions in the supplier convert to Reactor error signals.
- `doFinally` releases the permit on completion, error, or cancellation.
- If a publisher is subscribed again, it must re-acquire a permit rather than reusing a "pre-acquired slot."
- This is an **in-JVM subscription cap**, not a distributed system-wide quota.

### 9.1. Applying It in a Service

Assuming the bulkhead is configured as a **singleton bean** injected into every service sharing that budget:

```java
import reactor.core.publisher.Mono;

public Mono<Customer> getById(String customerId) {
    return bulkhead.protect(
        () -> repository.findById(customerId)
    );
}
```

Instantiating `new ReactiveInFlightBulkhead(32)` **per request** gives every request its own 32 permits and achieves no shared cap at all. Share the bulkhead at the right scope.

### 9.2. Combining Per-Batch and Per-Instance Caps

```java
public Flux<Customer> loadBounded(
        java.util.List<String> ids) {

    return Flux.fromIterable(ids)
        .flatMap(
            id -> bulkhead.protect(
                () -> repository.findById(id)
            ),
            8
        );
}
```

Two layers work together here:

- `8` limits concurrent inner publishers started by **this batch**.
- The bulkhead limits total publishers accepted by **the entire instance**, provided all relevant paths go through that bulkhead.

If permits run out, an inner emits `RejectedExecutionException`; standard `flatMap` propagates the error and may cancel sibling inners. Your API must decide whether to fail the whole request, return per-ID outcomes, or reject upfront before starting the batch to avoid unwanted partial results.

### 9.3. Limitations of the Semaphore Example

Distinguish two kinds of in-flight work:

- **In-flight publishers:** accepted by the bulkhead and not yet completed/cancelled from the app's perspective.
- **Operations still running on Couchbase:** the SDK/Server may continue executing after a subscriber cancels or times out.

`doFinally(CANCEL)` frees the app-side permit, **not proof that server work stopped immediately**. Thus this bulkhead is an **application-side subscription guardrail**, not an exact gauge of active server tasks under cancellation.

You also need crash handling, multi-pod scaling, tenant authorization, KV vs. SQL++ separation, metrics, and HTTP error policies. This is a compact technical pattern, **not a complete production load-shedding system**.

## 10. How Long Does a Long `Flux` Query Hold a Slot?

Section 9's bulkhead used `Mono<T>`, fitting KV lookups/writes or single-value queries. Multi-row SQL++ queries return `Flux<Customer>`.

To cap active **query subscriptions**, extend the pattern:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.function.Supplier;
import reactor.core.publisher.Flux;

public <T> Flux<T> protectFlux(Supplier<Flux<T>> action) {
    return Flux.defer(() -> {
        if (!permits.tryAcquire()) {
            return Flux.error(new RejectedExecutionException(
                "Couchbase query budget exhausted"
            ));
        }

        return Flux.defer(action)
            .doFinally(signal -> permits.release());
    });
}
```

This is an **additional method inside the same `ReactiveInFlightBulkhead` class from section 9** (reusing the `permits` field), not a standalone class. One permit is held for the entire `Flux` lifetime until completion, error, or cancellation.

Implications:

- If downstream consumes slowly, a query subscription can hold a slot for a long time.
- If a `Flux` is long and unbounded in row count, just a few queries can tie up substantial resources.
- Client timeouts/cancellations release the permit without guaranteeing the Query Service stops immediately.
- Pair this with **query-side `LIMIT`/`ORDER BY`**, indexes, deadlines, and bounded response sizes.

Example usage:

```java
Flux<Customer> active = queryBulkhead.protectFlux(() ->
    repository.findByTenantIdAndStatus(
        authenticatedTenant, "ACTIVE"
    )
);
```

A query returning 50,000 rows is not "lightweight" just because it holds only one permit; with mixed workloads, separate budgets or use cost-weighted admission.

## 11. Do Not Blindly Lump KV and Heavy SQL++ into One Budget

KV lookups by document ID and SQL++ queries with `WHERE`/`ORDER BY`/aggregates hit different resource paths. A starting taxonomy to **begin measuring**:

| Workload class | Example | Limit approach |
| --- | --- | --- |
| Short KV lookups | `findById(id)` | Higher slot count, still capped. |
| KV mutations | `save(customer)`, `deleteById(id)` | Separate cap; account for CAS conflicts and retries. |
| Selective SQL++ queries | `findByTenantIdAndStatus` with good index | Moderate cap; track latency/row counts. |
| Heavy SQL++ | Reports with large aggregates/sorts | Lower cap, dedicated deadlines and priority. |
| Batch/background | Data sync/bulk deletes | Separate budget and schedule from interactive APIs. |

These tiers are **categories to measure**, not built-in Couchbase defaults. Proper budgets depend on cluster size, nodes per service, indexes, document types, Query Service concurrency, SLAs, and traffic patterns.

### 11.1. Why Reduce SQL++ Fan-Out?

Anti-pattern:

```java
Flux<Customer> all = Flux.fromIterable(statuses)
    .flatMap(status ->
        repository.findByTenantIdAndStatus(tenantId, status),
        10
    );
```

If there are 30 statuses and each query runs a separate scan, the cluster wastes repeated work. When appropriate, **a single set-based query** using `status IN $statuses` reduces overhead and uses indexes more efficiently.

```sql
-- Illustrative SQL++ intent; not the literal Spring Data projection.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` IN $statuses
LIMIT $maxResults;
```

Verify the actual query, list parameter binding, metadata mapping, and index plan. A combined query is not automatically faster in every scenario, yet eliminating unnecessary fan-out should be evaluated before raising concurrency.

## 12. Budgets per Instance, Pod Count, and Fleet

Suppose **6 application instances** each enforce a **32-subscription** query bulkhead. Total concurrent publishers permitted by **those local bulkheads** can reach:

```text
6 instances × 32 slots/instance = 192 active subscriptions
```

This number is **not** the exact Query Service operation count, nor proof the Couchbase cluster can sustain 192 heavy queries. When autoscaling from 6 to 12 instances, potential concurrent load doubles if per-instance caps stay unchanged.

### 12.1. Match Mechanisms to Scope

- **Single instance:** shared semaphore/bulkhead library in the DI container.
- **Multiple instances:** gateway/service-mesh limits, distributed quotas, job queues, or appropriate workload scheduling.
- **Per tenant:** per-tenant quotas/token buckets/concurrency partitions so one customer cannot monopolize shared capacity.
- **Batch:** worker pools with bounded consumers/partitions and checkpointed progress.

Never try to enforce a fleet-wide limit by tweaking `flatMap` in one controller and assuming every other job obeys it.

### 12.2. Be Careful with Per-Tenant Semaphores

Creating a separate `Semaphore` for **every tenant ID** and keeping it forever in a `Map` causes unbounded memory growth as tenants grow. Per-tenant quota structures need TTL/eviction or lifecycle-managed libraries, authenticated tenant IDs (never raw client strings), and an overarching **instance-wide** cap.

## 13. Estimating Budgets from Throughput and Latency

A useful initial mental model is the approximate relationship:

\[
\text{In-flight} \approx \text{throughput (ops/s)} \times \text{latency (s)}
\]

This applies **Little's Law** in steady state under clear assumptions. It helps sanity-check whether a target is realistic, **not as a magic formula that yields optimal concurrency automatically**.

Hypothetical example:

- Target workload: **1,200 KV lookups/sec**.
- Average latency per lookup: **0.08 seconds**.
- Estimated average in-flight operations: roughly **96**.

If six app instances share traffic evenly, a starting point for load testing is roughly **16 in-flight lookups/instance**. However:

1. Latency distributions have long tails; p95/p99 can be far higher than the mean.
2. Traffic is uneven across instances and across tenants.
3. One heavy SQL++ query does not equal one KV lookup.
4. Mapping overhead, retries, and timeouts alter real load.
5. Near capacity limits, latency can spike nonlinearly.

**Use such numbers to design load tests, not as proven production settings.**

### 13.1. Tuning Criteria

Raise caps only while the cluster still has headroom and higher concurrency genuinely improves **SLA-compliant throughput**. If raising caps drives p99 and timeouts up faster than throughput, lower caps or optimize queries/indexes first.

Measure across multiple load regimes: steady state, near capacity, and intentional overload in a test environment.

## 14. Rate Limits and Concurrency Limits Must Work Together

A concurrency cap limits how much work is **currently active**. Yet if operations finish very fast, the app can still send huge requests/sec; conversely, if operations turn very slow, a rate limit alone still allows in-flight work to pile up.

A comprehensive protection stack therefore often layers:

```text
Request
  -> authentication + tenant quota
  -> rate limit / admission policy
  -> bounded queue or fail-fast
  -> per-request fan-out cap
  -> per-instance bulkhead
  -> SDK / Couchbase cluster
```

Not every application needs every layer. Pick based on workload profile, instance count, and overload risk.

### 14.1. `delayElements` Is Not an App-Wide Limiter

`Flux.delayElements(Duration.ofMillis(...))` only spaces out emissions inside **one pipeline**. Across hundreds of concurrent requests, each request delays itself independently with no fleet- or instance-wide QPS bound.

Likewise, `limitRate(n)` only shapes upstream demand within a stream; it is not a token bucket coordinating across HTTP requests.

### 14.2. When to Reject Early?

When slots are full and waiting brings no benefit, failing fast prevents queue bloat. At the HTTP layer, you can map rejections to:

- **429 Too Many Requests** when a user/tenant exceeds policy quotas.
- **503 Service Unavailable** or a defined overload code when the service temporarily lacks capacity.
- Appropriate retry guidance if policy permits, avoiding synchronized client retries.

`RejectedExecutionException` in the bulkhead example is just a Java signal. **Spring WebFlux does not automatically map it** to your desired HTTP status; configure error mapping at the API layer.

## 15. Queues Must Have Bounds and Deadlines

An unbounded queue usually shifts the failure from the cluster into application RAM:

```text
Incoming requests > processing capacity
    -> queue grows
    -> wait time grows
    -> requests timeout before being processed
    -> memory grows
    -> retries generate even more arrivals
```

Define explicit limits:

| Parameter | Example question |
| --- | --- |
| `maxInFlight` | How many operations may start simultaneously? |
| `maxQueueSize` | How many tasks may wait? |
| `maxWait` | How long to wait for a slot before rejecting? |
| `requestDeadline` | How much total time remains for the HTTP request/job? |
| `retryBudget` | How many total retry attempts are allowed in this window? |
| `priority`/`tenantQuota` | How do interactive requests and batch jobs share resources? |

For reactive apps, prefer asynchronous queues with **bounded size**, cancellation support, and metrics. Never put `Semaphore.acquire()` on the event loop, and never use `Thread.sleep` to wait for permits.

### 15.1. Backpressure Must Reach the Source

If the source is a message broker, configure message prefetch and consumer/worker counts so slowdowns throttle broker consumption. If the source is incoming HTTP traffic, `Flux` backpressure **does not slow down** external clients; apply admission/rate limits at the ingress layer.

## 16. Retry Storms: Having a Limit Can Still Cause Self-Inflicted Overload

A read pipeline:

```java
Mono<Customer> read = repository.findById(id)
    .retry(3);
```

generates extra attempts on failure. If thousands of requests retry immediately while the cluster is slow, total load can multiply severalfold.

### 16.1. Bounded Retries with Backoff

Illustrative structure:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Customer> readWithRetry = repository.findById(id)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientReadFailure)
    );
```

`isTransientReadFailure` is an **application-implemented** helper classifying errors based on your SDK/repository version; this snippet is not a complete production policy. Design backoff, jitter, deadlines, and total attempts around SLOs, avoiding retries on permission, validation, or syntax/index errors that cannot recover via identical retries.

### 16.2. Put Retries Inside or Outside the Bulkhead?

Two placements have distinct semantics:

**A. Hold one permit across the entire retry/backoff sequence:**

```java
Mono<Customer> guardedWithRetry =
    bulkhead.protect(() ->
        repository.findById(id)
            .retryWhen(readRetrySpec)
    );
```

Pro: one request holds one slot throughout, preventing retries from multiplying admitted load. Con: the slot stays occupied **even during backoff**, reducing throughput and causing more rejections.

**B. Acquire a permit per attempt:**

```java
Mono<Customer> retryOutside =
    bulkhead.protect(() -> repository.findById(id))
        .retryWhen(readRetrySpec);
```

Pro: permits are released between attempts instead of sitting idle during backoff. Con: retries re-enter admission and can be rejected; if the retry policy treats rejections as transient errors, you must prevent an overload retry loop.

**No single operator order fits every system.** Base the choice on deadlines, fairness, quotas, retry budgets, and metrics; `readRetrySpec` is application-configured, not a global default.

### 16.3. Mutations Must Be Idempotent

For `save`, point increments, audit writes, or deletes, a timeout can occur after the command **already committed in Couchbase** while the response was lost. Blind retries risk duplicate side effects.

Specifically:
- Setting a field to a fixed value has different repeatability than incrementing `+100`.
- Insert-only requires deterministic keys or idempotency tokens.
- CAS conflicts need re-read/conflict policies, not endlessly resending stale objects.
- Transactions have their own API retry rules; never wrap external generic retries around them blindly.

## 17. Limiting Write Concurrency: Avoiding CAS Conflicts

Suppose a batch updates **the same customer** across multiple events:

```java
Flux<Customer> updates = Flux.fromIterable(commands)
    .flatMap(command ->
        repository.findById(command.customerId())
            .flatMap(customer -> {
                customer.setLoyaltyPoints(command.newPoints());
                return repository.save(customer);
            }),
        8
    );
```

`commands` and `command.newPoints()` represent illustrative data/records. If multiple commands target the same ID, eight mutations can read stale versions and race to save; CAS conflicts and lost updates will spike. Never run causally dependent updates on the same key with high concurrency.

### 17.1. Serialize Within One Pipeline

```java
Flux<Customer> serial = Flux.fromIterable(commands)
    .concatMap(command ->
        repository.findById(command.customerId())
            .flatMap(customer -> {
                customer.setLoyaltyPoints(command.newPoints());
                return repository.save(customer);
            })
    );
```

`concatMap` waits for each mutation to finish before starting the next in **this subscription**. However, other instances can still modify the same ID. For system-wide ordering, partition events by key, use CAS/transactions, or apply external coordination.

### 17.2. A Bulkhead Does Not Replace CAS

A bulkhead caps aggregate load; it **does not** stop two requests on different instances from editing the same document. Conversely, CAS protects single-document consistency under conditional writes, **not** the cluster against excessive fan-out. The two mechanisms complement each other.

## 18. Query Service and Secondary Indexes: Optimize Before Raising Slots

A reactive query:

```java
Flux<Customer> active = repository.findByTenantIdAndStatus(
    authenticatedTenant,
    "ACTIVE"
);
```

can produce SQL++ along the lines of:

```sql
-- Illustrates intent; framework may add metadata/discriminators.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ACTIVE";
```

If the query scans the whole collection, lowering concurrency limits immediate damage without fixing the root cause. Index the actual query.

### 18.1. Illustrative Index

```sql
CREATE INDEX ix_customer_tenant_status
ON `app`.`crm`.`customers`(
    `tenant_id`,
    `status`
);
```

This index is an example only. Spring Data Couchbase may add a type discriminator or different projection; base index strategy on real SQL++ and data. Inspect with:

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = "tenant-a"
  AND c.`status` = "ACTIVE";
```

Inspect index scans, fetches, filters, sorts, estimated rows, and actual rows under representative load. Never assume an index is used simply because it exists.

### 18.2. Limit Rows on the Server

```java
Flux<Customer> ten = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .take(10);
```

`take(10)` **does not inject `LIMIT 10` into SQL++**. If the UI wants "the 10 newest customers," put `ORDER BY`, `LIMIT`, and an appropriate index on the Query Service side; verify `TopN`/`Pageable` support in your Spring Data Couchbase version.

### 18.3. Isolate Heavy Query Budgets

An aggregate report can scan large datasets and hold resources much longer than KV lookups. Mixing everything into one bulkhead allows a few reports to starve ID-lookup endpoints. Consider **separate bulkheads**, off-peak batch queues, and appropriate circuit breakers/admission policies.

## 19. Read-After-Write and Scan Consistency Also Consume Budget

Example:

```java
Flux<Customer> afterSave = repository.save(customer)
    .flatMapMany(saved ->
        repository.findByTenantIdAndStatus(
            saved.getTenantId(),
            "ACTIVE"
        )
    );
```

`flatMapMany` sequences the query after save emits; it **does not force secondary indexes to catch up**. SQL++ queries may not see the fresh mutation under default scan consistency.

When read-your-own-write via queries is mandatory, evaluate scan consistency equivalent to `REQUEST_PLUS` if supported by your SDK/Spring Data version, or mutation-state waiting. Stronger consistency makes queries **wait longer**, increasing how long bulkhead slots stay held; account for this in budgets and benchmarks.

Do not weaken consistency arbitrarily just to boost throughput if strict correctness is required. Conversely, do not enable strong consistency globally without classifying workloads.

## 20. TTL, Cancellation, and Permit Hold Times

### 20.1. TTL Causes Results to Change Between Reads

An expired document may no longer exist when a queued request finally runs. If queues wait too long, an operation valid at ingress may be invalid by execution time. Therefore:

- Enforce deadlines and max wait times.
- Re-verify state at mutation time.
- Distinguish missing/expired documents from timeouts.
- Avoid caching `Mono` results too long when underlying data changes.

### 20.2. Cancel Does Not Mean Server Work Stopped

When a client disconnects, Reactor can trigger cancel; `doFinally(CANCEL)` frees the permit in our illustrative bulkhead. Yet the mutation or SQL++ query may already be executing on the server. Thus "held permits" reflects app-side state, not guaranteed server-side task counts in all cancellation cases.

Monitor simultaneously:

- Subscription duration and SDK operation duration.
- Cancelled/timed-out request counts.
- Couchbase server metrics/query status where available.
- Rate of ambiguous mutation outcomes after cancellation.
- Impact of retries on actual in-flight load and resources.

### 20.3. Never Use Timeouts to Guarantee Rollback

`timeout(Duration)` bounds how long Reactor waits for signals. It does not replace transactions, CAS, idempotency, or verified server cancellation. For critical writes, inspect final state before retrying.

## 21. Authorization and Resource Fairness Across Tenants

Concurrency limits are part of **service protection**, not a substitute for data authorization.

An API accepting an ID list and running:

```java
Flux<Customer> results = Flux.fromIterable(requestedIds)
    .flatMap(repository::findById, 8);
```

remains unsafe if client-chosen IDs can belong to another tenant. Obtain the tenant from an authenticated context and verify each result, or query with strict tenant filters.

When designing per-tenant quotas:

- Identify the tenant from **authenticated identity**, never just a query parameter.
- Maintain an overall cap so combined tenants cannot exceed instance capacity.
- Reserve budget for high-priority endpoints/tenants per policy if needed.
- Prevent one tenant's deep queue from degrading latency for others.
- Track rejections and latency per tenant safely without logging sensitive data.

A quota never implies read or write permission; both layers must exist independently.

## 22. Observability: Which Metrics Should You Collect?

Never pick caps based solely on a toy benchmark or app CPU core count. A practical observability table:

| Group | Metrics to collect | Goal |
| --- | --- | --- |
| **Application admission** | accepted/rejected, active permits, queue wait time | Know when caps trigger early rejections. |
| **Reactive pipeline** | subscriptions, cancellations, retry attempts, active inner publishers | Separate new demand from retries. |
| **Latency** | p50/p95/p99 for KV, SQL++, and end-to-end | Prevent runaway tail latency. |
| **Errors** | timeouts, 429/503, CAS conflicts, index/query failures | Separate overload from business errors. |
| **Database load** | Query Service latency/CPU/queues, Index Service scans, KV op metrics | Verify whether the cluster still has headroom. |
| **Cardinality** | rows per query, bytes returned, batch size | Catch oversized queries and batches. |
| **Tenant/workload** | quota hits, rejection rates, throughput per class | Verify fairness and prioritization. |
| **Mutation safety** | unknown outcomes after timeout, duplicate/retry conflicts | Protect data integrity under overload. |

Exact metric names depend on Spring Boot/Micrometer, Couchbase SDK, Server, and your telemetry stack. This table lists **questions to measure**, not a claim that the SDK exposes every metric out of the box.

### 22.1. What Should Logs Record?

Log correlation IDs, workload class (KV/SQL++), admission outcomes, timeouts, batch ID counts, durations, and classified error codes. Never log emails, tokens, customer JSON, sensitive SQL++ bind values, or stack traces containing internal data in shared logs.

## 23. Step-by-Step Capacity Testing Playbook

Verify on a representative Couchbase environment; never blast production clusters just to experiment with concurrency numbers.

1. **Prepare stable fixtures:** enough documents of realistic size, in the right scope/collection with indexes.
2. **Measure baseline:** single request/operation, separating KV and SQL++ latencies.
3. **Start with conservative caps:** e.g., 4 inners per batch and a shared instance bulkhead.
4. **Ramp load gradually:** increase concurrent HTTP requests/batches one variable at a time.
5. **Spot saturation onset:** watch p99, timeouts, queues, rejections, and CPU/query/index metrics.
6. **Test deliberate overload:** verify the API sheds load cleanly instead of growing unbounded queues.
7. **Test retry storms:** simulate bounded transient errors and confirm retries do not breach caps or deadlines.
8. **Test cancellations:** drop HTTP connections and observe server-side operation outcomes.
9. **Test mutation conflicts:** send concurrent updates to the same document and observe CAS conflicts as concurrency rises.
10. **Test read-after-write:** measure consistency options and slot hold times.
11. **Test scale-out:** add instances and verify aggregate load and system-wide quotas.
12. **Document evidence-backed config:** record versions, workload, p95/p99, rejections, and operating limits.

**A config with great p99 on 100 tiny documents proves nothing for SQL++ reports scanning millions of documents.** Tests must mirror real data distributions, indexes, and inputs.

## 24. Reactor Tests Proving Subscription Limits

Using `reactor-test`, you can assert **how many inner publishers are subscribed before any complete**, without depending on real network timing.

### 24.1. Testing with Pending Sources

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

class FlatMapConcurrencyTest {

    @Test
    void neverStartsMoreThanTwoPendingInnersInitially() {
        AtomicInteger subscribed = new AtomicInteger();

        List<Sinks.One<Integer>> gates = IntStream.range(0, 6)
            .mapToObj(i -> Sinks.<Integer>one())
            .toList();

        Flux<Integer> flow = Flux.range(0, 6)
            .flatMap(i ->
                Mono.defer(() -> {
                    subscribed.incrementAndGet();
                    return gates.get(i).asMono();
                }),
                2
            );

        StepVerifier.create(flow)
            .then(() -> assertThat(subscribed.get())
                .isEqualTo(2))
            .then(() -> gates.get(0).tryEmitValue(0))
            .expectNext(0)
            .then(() -> assertThat(subscribed.get())
                .isEqualTo(3))
            .thenCancel()
            .verify();
    }
}
```

Meaning:

- Six `Sinks.One` instances simulate six pending operations.
- With concurrency 2, before any inner finishes, only the first two inners are subscribed.
- Once inner 0 completes, the operator subscribes to the next inner.
- The test cancels intentionally; this is a **Reactor unit test**, not proof of server-side KV/SQL++ cancellation.

If running on a Java version without `Stream.toList()`, use `collect(Collectors.toList())`. Include `reactor-test`/JUnit/AssertJ dependencies in the real project.

### 24.2. Testing Bulkhead Rejection When Slots Are Exhausted

To verify fail-fast rejection, keep a first subscription **pending** while triggering a second subscription. Chaining `first.flatMap(...second...)` starts the second **after the first completes**, which would not test slot contention.

```java
import java.util.concurrent.RejectedExecutionException;
import org.junit.jupiter.api.Test;
import reactor.core.Disposable;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

class ReactiveBulkheadTest {

    @Test
    void rejectsSecondSubscriberAndReleasesAfterCancel() {
        ReactiveInFlightBulkhead bulkhead =
            new ReactiveInFlightBulkhead(1);

        Sinks.One<String> pending = Sinks.one();

        // First subscription holds the permit until it emits a terminal signal.
        Disposable first = bulkhead.protect(pending::asMono)
            .subscribe(value -> { }, error -> { });

        try {
            StepVerifier.create(
                    bulkhead.protect(() -> Mono.just("second"))
                )
                .expectError(RejectedExecutionException.class)
                .verify();
        } finally {
            // Cancel first subscription and release permit via doFinally.
            first.dispose();
        }

        StepVerifier.create(
                bulkhead.protect(() -> Mono.just("accepted"))
            )
            .expectNext("accepted")
            .verifyComplete();
    }
}
```

This test confirms the **in-JVM subscription cap**: the second request is rejected while the slot is held; after cancellation, a new request is accepted. It **does not** prove an in-flight Couchbase server call stopped on cancel, so integration/load tests must still measure actual server load.

### 24.3. Tests Must Cover Cancellation and Recovery

Add assertions confirming that after completion, error, or cancellation, permits are freed and new requests succeed. For real operations, integration tests must also check whether server work continues after client cancellation so app permit counters are not mistaken for server load.

## 25. Integration Tests Against Couchbase

A test against real Couchbase requires a dedicated test cluster and collection, deterministic fixture/document IDs, indexes, and appropriate consistency:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

// Example skeleton: repository/service, fixtures, and test context provided by project.
@Test
void readsOnlyKnownIdsWithinTenant() {
    List<String> ids = List.of(
        "customer::tenant-a::C001",
        "customer::tenant-b::C002",
        "customer::tenant-a::C003"
    );

    StepVerifier.create(
            service.loadAuthorizedCustomers("tenant-a", ids)
                .map(Customer::getId)
                .collectList()
        )
        .assertNext(result ->
            assertThat(result).containsExactlyInAnyOrder(
                "customer::tenant-a::C001",
                "customer::tenant-a::C003"
            )
        )
        .verifyComplete();
}
```

`service.loadAuthorizedCustomers` is an illustrative business method to implement with **tenant authorization**, caps, and input validation; this is not a standalone Java file. Never run against production.

### 25.1. Minimal Test Matrix

| Test case | What to verify |
| --- | --- |
| 100-ID fan-out | Active inner subscriptions never exceed the configured local cap. |
| 20 concurrent HTTP requests | Instance bulkhead accepts/rejects according to policy. |
| Scaling 2→6 instances | Aggregate load does not overwhelm cluster thanks only to local caps. |
| Heavy SQL++ | Indexed, query-side `LIMIT`, deadlines, and dedicated bulkhead. |
| KV lookup | Exact ID and tenant isolation without leaking other customers. |
| Batch save with one failure | Per-ID success/failure outcomes recorded; no false rollback claims. |
| CAS conflict | Two reads at same version; second save handled per conflict policy. |
| Timeout/cancel | Never assume server stopped or mutations rolled back. |
| Query after save | Scan consistency meets read-your-own-write requirements. |
| Document TTL | Distinguish expiration from overload/rejection. |
| Retry storm | Retry budget, backoff, and total load bounds enforced. |
| Tenant quota | High-load tenant does not starve other tenants of all slots. |

## 26. Incident Runbook When the Cluster Shows Overload Signs

When latency and timeouts spike, diagnose root causes before increasing connections or concurrency:

1. **Inspect load sources:** requests/sec, batch sizes, subscription counts, retry attempts, and background jobs.
2. **Identify expensive operations:** KV, SQL++, FTS, or contending mutations; classify clearly.
3. **Measure saturation:** Query Service, Index Service, KV, network, memory, p95/p99, and queues.
4. **Verify queries/indexes:** capture actual SQL++, `EXPLAIN`, sorts, predicates, `LIMIT`, discriminators.
5. **Reduce fan-out:** consolidate into set-based queries where sensible, cap batch sizes, and harden endpoints.
6. **Apply bulkheads/admission control:** cap by workload class and instance; reject early when saturated.
7. **Stop retry storms:** cap attempts, add backoff/jitter, respect deadlines; ensure mutation idempotency.
8. **Control background jobs:** schedule off-peak or isolate quotas from interactive traffic.
9. **Monitor after changes:** if throughput fails to improve while latency climbs, revisit caps/indexes.
10. **Scale cluster or app only with evidence:** adding app replicas does not automatically relieve Couchbase and can even increase total request load.

These steps may involve operations teams; in this lesson, the focus is understanding **why lowering concurrency at the right layer** usually beats uncontrolled parallelism.

## 27. Common Mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| `flatMap(repo::findById)` on unbounded input | Can trigger massive fan-out or rely on unsuitable defaults. | Set explicit concurrency and bound inputs. |
| "`flatMap(..., 8)` protects the whole cluster." | Cap applies only to one operator/Flux. | Add per-instance bulkheads and system-wide policies. |
| Creating a new bulkhead per request | Each request gets its own permits with no shared budget. | Share a singleton/scoped dependency properly. |
| Calling `Semaphore.acquire()` in WebFlux | Blocks the event loop. | Fail-fast `tryAcquire` or async bounded admission. |
| Unbounded queues | Accumulate RAM, timeouts, and retries. | Bounded queue + `maxWait` + rejection. |
| Rate limit only | Slow operations still pile up in flight. | Pair with a concurrency cap. |
| Concurrency limit only | Fast operations can still generate excessive QPS. | Pair with rate limits where needed. |
| Treating `limitRate` as a QPS limiter | Only regulates upstream demand in one pipeline. | Use dedicated rate limiting at the right scope. |
| `flatMapSequential` to serialize writes | Inners can still run in parallel. | `concatMap` + CAS if sequential execution is needed. |
| Raising concurrency on unindexed queries | Overloads Query Service even faster. | Run `EXPLAIN` and optimize SQL++ first. |
| Using `take(10)` instead of `LIMIT 10` | Server can still scan many documents. | Apply query-side limits/ordering. |
| Unclassified retries | Causes retry storms and duplicate mutations. | Error taxonomy, budgets, and idempotency. |
| Trusting cancel to stop mutations | Server may already have committed. | Check outcomes, idempotency, and CAS. |
| Mixing KV and SQL++ reports in one pool | Heavy queries starve lightweight lookups. | Per-workload budgets and prioritization. |
| Assuming fixed pod counts | Autoscaling multiplies total load capacity. | Track aggregate fleet capacity and adjust caps. |
| Skipping tenant checks on ID fan-out | Risks cross-tenant data leaks. | Authenticate and authorize every result. |
| Benchmarking directly in production | Causes real outages. | Use representative test environments and monitored rollouts. |

## 28. Practice Exercises

### Exercise A — One Request or Whole App?

A controller returns `Flux.fromIterable(ids).flatMap(repository::findById, 8)`. There are 100 concurrent requests. Can you conclude the app sends at most 8 KV lookups simultaneously?

**Answer:** No. Each Flux has a local cap of 8; aggregate operations scale with concurrent requests. You need an instance-wide bulkhead/shared budget and fleet-level policies across multiple instances.

### Exercise B — Concurrency Limits vs. Rate Limits

A limiter allows 20 in-flight operations, yet each operation takes 5 ms so the app can fire thousands of requests/sec. Why is a cap of 20 insufficient to protect a QPS-constrained backend?

**Answer:** A concurrency cap bounds *simultaneously active* work, not *operations started per second*. Add a rate limit if request rate is the bottleneck.

### Exercise C — Heavy SQL++

An endpoint runs ten `findByTenantIdAndStatus` calls in parallel, each taking several seconds due to missing indexes. Should you raise concurrency from 10 to 100 to boost throughput?

**Answer:** Not by default. First capture the SQL++, run `EXPLAIN`, optimize indexes/filters, consider consolidating into a set-based query, cap returned rows, and isolate SQL++ bulkheads.

### Exercise D — Mutations on the Same ID

20 commands update the same customer using `flatMap(repo::save, 20)`. What can happen?

**Answer:** Commands can overlap, read stale CAS, trigger conflicts, or apply out of order. `concatMap` serializes within one pipeline; you still need CAS/cross-worker coordination and clear business contracts.

### Exercise E — Retry Storm

The cluster experiences timeouts and every publisher runs `.retry(3)` immediately. Why is a local concurrency cap insufficient?

**Answer:** Retries multiply arrival pressure, prolong slot hold times, trigger more rejections, and increase cluster load. You need error classification, backoff/jitter, retry budgets, deadlines, idempotency, and admission control.

### Exercise F — Queues

A bulkhead has 10 permits yet allows 50,000 jobs to queue with no deadline. What is the harm?

**Answer:** The queue consumes RAM, inflates latency, holds already-expired requests, and dumps delayed load onto the cluster. Use bounded queues/`maxWait` or fail fast.

### Exercise G — Request Cancellation

A save publisher is cancelled and `doFinally` releases the semaphore permit. Can you conclude Couchbase stopped the save?

**Answer:** No. Subscriber cancellation does not guarantee server rollback/cancellation; check final state and design idempotency for retries.

### Exercise H — Multi-Pod Scaling

Six pods each run a 32-subscription query bulkhead. Autoscaling scales to 12 pods while keeping 32 per pod. What happens?

**Answer:** Combined local admission capacity doubles from up to 192 to 384 subscriptions. The Couchbase cluster does not scale automatically alongside app pods; adjust caps and monitor aggregate load.

### Exercise I — Why Is `take(10)` Not Complete Query Service Protection?

**Answer:** `take` caps downstream items without injecting SQL++ `LIMIT`/`ORDER BY` or ensuring the planner scans only 10 documents. Add server-side limits and suitable indexes.

### Exercise J — Tenant Fairness

Tenant A sends thousands of requests while Tenant B sends a few critical ones. Is a single instance-wide bulkhead enough to ensure Tenant B always gets slots?

**Answer:** No. A shared bulkhead caps total load without enforcing fairness or priority. Consider per-tenant quotas or budget partitioning alongside a global cap.

### Pre-Production Concurrency Checklist

| Question | Required evidence |
| --- | --- |
| Are KV/query/mutation/batch classes separated? | Separate budgets when costs differ. |
| Are per-Flux/per-request caps explicit? | `flatMap(..., concurrency)` and input bounds. |
| Is there an instance-wide shared cap? | Properly scoped singleton/library bulkhead. |
| Are multiple pods/instances accounted for? | Aggregate budget and distributed/admission policy. |
| Are per-tenant quotas or priorities set? | Protect smaller tenants from noisy neighbors. |
| Are rate limits applied where needed? | Not confused with `limitRate`/`delayElements`. |
| Do queues bound size and `maxWait`? | Prevent RAM growth and stale queued work. |
| Is saturation response defined? | Reject/429/503 policy and client retry guidance. |
| Are retry budgets and backoff/jitter configured? | Prevent retry storms. |
| Do mutations have idempotency/CAS/transactions? | Prevent duplicate writes on timeout. |
| Is cancel behavior understood? | Metrics/outcomes and state-verification policies. |
| Do SQL++ queries have indexes, sorts, and limits? | `EXPLAIN` and real query plans. |
| Does scan consistency affect slot hold time? | Measure read-after-write and request deadlines. |
| Are TTL and data lifecycle impacts tested? | Expiration tested inside queues/batches. |
| Are p95/p99 latency and rejections measured? | Before/after SLO comparisons. |
| Is concurrency tested with `StepVerifier`? | Unit tests for caps and cancellations. |
| Is load tested on a representative cluster? | Controlled load tests, never random production tests. |
| Are config versions and rollback plans recorded? | Dependencies/SDK/Server/traffic and measured results. |

## 29. Summary

**Limiting concurrency to protect the cluster** means controlling active operations in flight rather than just making reactive code look tidy. `Flux.flatMap(mapper, maxConcurrency)` caps fan-out within a single pipeline, `concatMap` suits workloads requiring sequential execution, and shared bulkheads enforce budgets **per instance**. Across many requests, tenants, and app instances, you must also evaluate rate limits, bounded queues, admission control, and aggregate capacity.

In Spring Data Couchbase, **not all operations cost the same**: `findById` is typically KV, derived/`@Query` field searches typically use SQL++ and secondary indexes, and mutations face CAS conflicts. Optimize queries and indexes, push `LIMIT` to the server, account for scan consistency and TTL, bound retries, and ensure idempotency before raising concurrency. Ultimately, choose limits based on **real load tests and metrics**: SLA-compliant throughput, p95/p99 latency, timeouts, rejections, cluster headroom, and behavior under overload.
