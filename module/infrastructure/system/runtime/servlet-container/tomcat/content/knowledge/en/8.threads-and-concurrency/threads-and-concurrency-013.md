# Concurrency Throttling and Protecting Downstream Dependencies

Tomcat can accept many connections and process many requests simultaneously, yet actual serving capacity is still constrained by databases, HTTP services, message brokers, file systems, and other shared resources. If every concurrent request is allowed to invoke dependent systems unchecked, a slow downstream service can exhaust Tomcat's threads, connection pools, and memory. A localized glitch in one service can then cascade into a system-wide outage.

Concurrency throttling limits how much work is allowed to enter a resource at the same time. Combined with timeouts, bounded queues, rate limiting, backpressure, circuit breakers, and load shedding, applications can keep the system controllable under load spikes or dependency degradation.

This lesson focuses on designing protective layers around applications running on Tomcat, calculating concurrency budgets for databases and external services, implementing bulkheads in Java Servlets, and measuring metrics to tune limits under real load.

## 1. Why Must Concurrency Be Throttled?

Suppose a Tomcat application can execute 200 requests concurrently. Each request calls a database and an HTTP service. If the database can only handle 60 concurrent queries stably and the HTTP service only tolerates 40 simultaneous calls, letting all 200 requests directly hit both dependencies builds queues at the layers below.

When a dependency slows down:

1. Requests hold worker threads longer.
2. Busy thread count rises and waiting requests grow.
3. Connection pools stay occupied longer.
4. Queues inside the application, proxy, or database lengthen.
5. Response times climb, clients time out, and clients send retries.
6. Retries generate extra requests, overloading the dependency even further.
7. Tomcat can run out of request threads or memory, impacting even endpoints that do not use the failing dependency.

This is *cascading failure*. Increasing `maxThreads` or accepting more requests does not lift the limits of a database or external service. Without protective mechanisms, the system merely shifts queues from one layer to another.

### 1.1. Distinguishing Quantities

| Quantity | Question to Answer | Example |
|---|---|---|
| Open connections | How many TCP connections exist? | Browser keep-alives or connections between proxy and Tomcat |
| In-flight requests | How many HTTP requests are incomplete? | 80 requests currently running in the application |
| Busy worker threads | How many threads are executing synchronous work? | 50 busy Tomcat workers |
| Running dependency calls | How many operations occupy downstream resources? | 25 active database queries |
| Queues | How many work items are waiting to be processed? | 100 tasks waiting in executor |
| Request rate | How many requests arrive per unit of time? | 300 requests/second |
| Throughput | How many requests complete per unit of time? | 250 requests/second |

These quantities are related yet distinct. A single request may invoke multiple dependencies sequentially or in parallel; a worker thread may yield during async processing; a single HTTP/2 connection may carry multiple streams. Therefore, Connector connection limits cannot substitute for limits on running database or HTTP client operations.

### 1.2. Goals of Throttling

A good design should achieve:

- Keep concurrent operations within what dependencies can serve.
- Avoid piling up unbounded queues on Tomcat's heap.
- Intentionally reject or defer new work when saturated.
- Preserve resources for health checks, administration, and critical functions.
- Bound durations of requests and downstream calls.
- Recover cleanly when dependencies return to normal.
- Emit metrics explaining why requests waited, failed, or timed out.

## 2. Protective Layers in a Tomcat Application

No single parameter solves every concurrency problem. Place limits at each layer matching the resource that layer manages.

~~~mermaid
flowchart TD
    A["Client / API Gateway"] --> B["Rate limit and admission control"]
    B --> C["Tomcat Connector"]
    C --> D["Tomcat worker / Executor"]
    D --> E["Servlet Filter and application service"]
    E --> F["Bulkhead: limit concurrent operations"]
    F --> G["Bounded queue / timeout / circuit breaker"]
    G --> H["HTTP client or JDBC pool"]
    H --> I["Database / downstream service"]
    I --> J["Metrics, logs, and tracing"]
    J -. "Adjust thresholds" .-> B
    J -. "Adjust thresholds" .-> F
    J -. "Adjust thresholds" .-> G
~~~

### 2.1. Gateway and Rate Limiting

A gateway or reverse proxy can limit requests by IP, API key, user, tenant, or route. This is the right layer to block excessive traffic before requests consume Tomcat resources.

Rate limiting answers: *how many requests is a caller allowed to send in a time window?* It does not directly bound currently executing operations. A client may send requests at a low rate while each request runs very slowly, causing concurrent operations to still climb.

### 2.2. Tomcat Connector and Worker Pool

The Connector limits accepted connections, and the thread pool limits synchronous requests runnable on workers. Limits like `maxConnections`, `maxThreads`, and `acceptCount` play distinct roles:

- `maxConnections` limits connections processed/maintained by the Connector per implementation.
- `maxThreads` limits worker threads when the Connector uses the corresponding pool.
- `acceptCount` governs the socket-level connection backlog when processing capacity is reached.

These limits protect the HTTP ingress layer. They cannot replace dedicated bulkheads for databases or external services. If one endpoint calls a slow dependency, a shared worker pool can still be exhausted and affect other endpoints.

### 2.3. Application Bulkheads

A bulkhead isolates resources across groups of work. In Java applications, you can use:

- `Semaphore` to cap concurrent invocations.
- Dedicated Executors with fixed workers and bounded queues.
- Separate connection pools per dependency.
- Per-API or per-tenant concurrency limits.
- Separate pools for background jobs versus interactive requests.

Bulkheads prevent a slow dependency from consuming the application's entire processing capacity. Each group of work needs its own limits, timeouts, and rejection policy.

### 2.4. Dependency Pools

JDBC connection pools, HTTP connection pools, and message broker client pools also enforce limits. This is the barrier closest to downstream resources.

For example, if a database pool grants at most 30 connections, the application should not let hundreds of concurrent queries queue up waiting for connections indefinitely. Cap concurrency at the service layer, set connection acquisition timeouts, and monitor active, idle, and wait times.

## 3. Calculating Dependency Concurrency Budgets

Limits must derive from downstream capacity and actual instance counts, not from the maximum threads Tomcat can create.

### 3.1. Start from Downstream Limits

Suppose a database allows 120 connections for applications. Reserve a portion for admin tasks, migrations, batches, and other apps. If reserving 20 connections as headroom, the total pool permitted across the Tomcat service should not exceed 100.

If there are 4 Tomcat instances, each instance's maximum pool can be allocated up to 25 connections, assuming similar load and roles across instances. If one instance also runs batch jobs, subtract that budget from its request quota.

Illustrative example:

| Component | Count / Limit |
|---|---:|
| Database connection budget for the service | 100 |
| Tomcat instance count | 4 |
| Maximum pool per instance | 25 |
| Concurrent query semaphore per instance | 20 |
| Headroom per instance | 5 |

A semaphore of 20 creates an extra buffer ahead of a pool of 25. Requests exceeding the limit can receive an early overload error or wait briefly within a tight bound. Never let hundreds of requests wait indefinitely just to obtain 20 permits.

This is an example calculation. Account for connections used by frameworks, background jobs, health endpoints, and other threads. If a pool is shared across multiple applications or services, budget against the total at the database level.

### 3.2. Estimating Concurrency from Throughput and Processing Time

Little's Law provides the basic relationship:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of operations currently in the system.
- \(\lambda\): average throughput, in operations/second.
- \(W\): average time an operation spends in the system, in seconds.

For example, if a dependency receives 40 operations/second and each operation takes an average of 0.25 seconds, average concurrency is approximately:

\[
L = 40 \times 0.25 = 10
\]

This figure is an average, not a safe upper bound. Account for bursts, latency variance, tail latency, and headroom. If processing time jumps from 0.25 to 2 seconds during dependency degradation, the same 40 operations/second yields an average concurrency of 80 operations.

This is why timeouts and bulkheads must work together: when a dependency slows down, concurrency limits prevent running operations from growing unchecked.

### 3.3. Summing Budgets Across Multiple Instances

If each instance sets a semaphore of 25 and there are 6 instances, total concurrency can reach 150. If the database only supports 100 connections, per-instance settings already exceed the system-wide budget.

Three common approaches:

1. Divide a fixed quota by instance count and update on scaling.
2. Use distributed limits or quotas at the gateway/service to manage total concurrency.
3. Let a global database pool or database proxy act as the final gate while keeping local limits lower to curb contention.

Under autoscaling, replica counts can climb rapidly. If pools and semaphores per pod stay static, total connections and operations can exceed downstream capacity. Budget for maximum replica counts, not just normal replica counts.

## 4. Bulkheads Using `Semaphore` in Java

`Semaphore` caps the number of threads or operations allowed through a processing region. Each operation must acquire a permit before calling the dependency and release it in `finally`.

### 4.1. Synchronous Service Example

The following example limits concurrent database calls within one instance to 20:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class DatabaseBulkhead {
    private final Semaphore permits = new Semaphore(20, true);

    public Order loadOrder(String orderId) throws Exception {
        boolean acquired = permits.tryAcquire(100, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new DependencyOverloadedException(
                "Database concurrency limit reached"
            );
        }

        try {
            return queryDatabase(orderId);
        } finally {
            permits.release();
        }
    }

    private Order queryDatabase(String orderId) throws Exception {
        // Acquire connection, run query with timeout, and close connection.
        return null;
    }
}
~~~

Key points:

- `tryAcquire(timeout, unit)` caps how long a thread waits for a permit.
- If a permit cannot be acquired, fail fast with a deliberate overload error.
- `finally` guarantees the permit is released even if the query throws an exception.
- Hold the permit only while actually occupying the dependency resource.
- Queries still need their own timeouts; a semaphore cannot abort a hung query.

The `Semaphore(20, true)` constructor enables fairness, prioritizing longer-waiting threads roughly FIFO. Fairness reduces starvation yet adds overhead and does not necessarily increase throughput. Choose based on measurements.

### 4.2. Using Inside a Servlet or Application Service

Servlets should call a service that already manages the bulkhead. Never create a new semaphore per request, because each request would get its own independent limit and provide no shared protection.

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    try {
        Order order = orderService.loadOrder(
            request.getParameter("id")
        );

        response.setStatus(HttpServletResponse.SC_OK);
        writeOrder(response, order);

    } catch (DependencyOverloadedException ex) {
        response.setHeader("Retry-After", "1");
        response.sendError(
            HttpServletResponse.SC_SERVICE_UNAVAILABLE,
            "Service is temporarily busy"
        );
    } catch (Exception ex) {
        response.sendError(
            HttpServletResponse.SC_INTERNAL_SERVER_ERROR
        );
    }
}
~~~

Applications should map overload errors per their API contract. `503 Service Unavailable` usually fits when a service temporarily lacks capacity; `429 Too Many Requests` usually applies when clients exceed quotas or rate limits. Never return stack traces or internal details in responses.

### 4.3. Semaphores and Async Requests

The `finally` example above is only valid for synchronous operations, where the dependency call completes before the method returns.

If a servlet uses `AsyncContext` and offloads work to an executor, `doGet()` may return before the operation completes. In that case, you must not release the permit inside `doGet()`'s `finally`, because the dependency call is still running.

The permit must be held until the task actually finishes or is canceled, and then released exactly once. This can be structured inside async services with `CompletionStage.whenComplete`, or managed via callback state ensuring idempotent release. When clients time out or disconnect, request task cancellation if supported by libraries; never release a permit while the downstream call is still occupying resources.

## 5. Bulkheads Using Executors with Bounded Queues

A group of operations can be isolated onto a dedicated executor. The executor must bound both workers and waiting tasks.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class PricingExecutor {
    private final ThreadPoolExecutor executor =
        new ThreadPoolExecutor(
            8,
            8,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy()
        );

    public void submit(Runnable task) {
        executor.execute(task);
    }

    public void stop() {
        executor.shutdown();
    }
}
~~~

In this example:

- At most 8 tasks run concurrently.
- At most 32 tasks wait in the queue.
- When both workers and queue are full, `AbortPolicy` rejects tasks with `RejectedExecutionException`.
- The application must catch rejections and turn them into appropriate responses or fallbacks.

Bounded queues keep heap usage from growing infinitely. The longer the queue, the longer requests can wait; a task sitting long in the queue may already be past its deadline before it even runs. If deadlines exist, attach deadlines to tasks and skip expired tasks before calling dependencies.

Do not use `Executors.newFixedThreadPool()` blindly for unbounded load: this factory uses an unbounded queue. A traffic surge can pile up huge task counts and inflate heap until the application destabilizes.

### 5.1. Choosing a Rejection Policy

| Policy | Behavior | When to Consider |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Want explicit rejection mapped to 429/503 |
| `CallerRunsPolicy` | Thread calling `execute()` runs the task itself | Only when wanting synchronous backpressure and accepting holding request threads |
| `DiscardPolicy` | Silently drops new task | Only for droppable work with clear metrics |
| `DiscardOldestPolicy` | Drops oldest queued task and retries submit | Only for replaceable tasks; understand which tasks are lost |

For Tomcat requests, `CallerRunsPolicy` can make request worker threads execute slow downstream work. This creates backpressure yet can exhaust the worker pool. If choosing this policy, enforce timeouts and overall thread limits. For APIs needing clean overload responses, `AbortPolicy` is usually easier to control.

## 6. Backpressure and Bounded Queues

Backpressure signals upstream load generators that the system cannot accept more work at the current rate. It can be enforced by:

- Rejecting new requests with HTTP 429 or 503.
- Bounding queues and returning errors when full.
- Slowing consumers or task submission rates.
- Pausing message consumption from brokers when workers are busy.
- Adjusting request rates sent from gateways.
- Asking clients to wait and retry per policy.

### 6.1. Why Are Unbounded Queues Dangerous?

Suppose a dependency processes only 100 tasks/second while the app receives 150 tasks/second. The queue grows by 50 tasks every second. After 10 minutes, waiting tasks can reach 30,000 if there is no bound or eviction.

Queues do not make dependencies faster. They merely delay when users experience overload, while retaining objects, payloads, and contexts in heap. As queues grow, the system can suffer GC pressure or `OutOfMemoryError`.

### 6.2. Sizing Queues by Deadlines

Queue size should be based on:

- Actual throughput the dependency can sustain.
- Number of processing workers.
- Maximum wait time acceptable to users.
- Size of objects/tasks in the queue.
- Remaining request deadline.
- Whether tasks can be dropped, coalesced, or retried.

If a request has a 2-second deadline while the queue is expected to delay tasks by 10 seconds, admitting that task into the queue makes no sense. Failing fast protects both the application and the dependency.

### 6.3. Load Shedding

Load shedding actively drops or rejects part of incoming load to keep the rest operational. Examples:

- Rejecting non-essential requests when CPU or dependency pools cross thresholds.
- Degrading response quality with cached or recent data.
- Temporarily disabling heavy reports or secondary search features.
- Prioritizing essential transactions over analytics tasks.
- Pausing new batch ingestion while backlog is high.

Policies should be transparent to clients with per-route/per-tenant metrics. Never silently drop transactions requiring exactly-once guarantees.

## 7. Rate Limiting and Concurrency Limiting

These two mechanisms address two different types of overload.

| Mechanism | Limits | Example |
|---|---|---|
| Rate limiting | Requests within a time window | Max 100 requests/second per API key |
| Concurrency limiting | Operations running simultaneously | Max 20 active queries |
| Queue limiting | Waiting operations | Max 32 queued tasks |
| Connection pool | Borrowed physical connections | Max 25 JDBC connections |
| Thread pool | Tasks executing concurrently on workers | Max 8 workers for pricing |

Rate limits can be implemented via token bucket or leaky bucket. Token buckets allow bounded bursts: tokens replenish at a configured rate and each request consumes a token. When tokens run out, requests are rejected or delayed per policy.

Concurrency limits fit when processing times fluctuate widely. A dependency may handle 50 requests/second when healthy, yet tolerate only 10 concurrent operations when latency spikes. Concurrency limiting keeps resource-holding operations at a safe level.

Many systems need both: rate limits guard against client bursts, while concurrency limits protect dependencies when processing times increase.

## 8. Timeouts, Retries, and Circuit Breakers

### 8.1. Timeouts Must Fit a Total Budget

Every dependency call needs a timeout. However, per-layer timeouts must fit inside the request's overall deadline.

Example request with a 2-second deadline:

| Stage | Illustrative Budget |
|---|---:|
| Authentication and input handling | 100 ms |
| Waiting for permit / connection pool | 100 ms |
| Calling service A | 700 ms |
| Calling database | 700 ms |
| Serialization and returning response | 200 ms |
| Buffer / headroom | 200 ms |
| Total | 2,000 ms |

This is a budgeting example, not universal values. If every dependency has a 5-second timeout, a single request can far exceed its 2-second SLA.

Set timeouts for all of:

- Acquiring permits.
- Acquiring from connection pools.
- Socket connect.
- Reading responses.
- Database queries.
- Waiting on Futures or queues.
- End-to-end requests at the gateway or application layer.

### 8.2. Retries Can Make Incidents Worse

Retries help with transient errors, yet unbounded retries can trigger retry storms. When a dependency slows down, many requests time out and retry in unison, surging traffic right when the dependency is weakest.

Retry principles:

1. Retry only errors likely to be transient.
2. Cap retry attempts.
3. Use exponential backoff and jitter to avoid synchronization.
4. Respect `Retry-After` if sent by the server.
5. Only retry safe operations or operations with idempotency keys.
6. Fit retries within the request's overall deadline.
7. Do not retry when a circuit breaker is open or the dependency is known to be overloaded.

For order creation or payments, retries must be idempotent to prevent duplicate transactions.

### 8.3. Circuit Breakers

A circuit breaker tracks dependency errors and latency. When error rate or timeouts cross thresholds, the breaker trips to `OPEN` and rejects new calls for a cooling period. It then transitions to `HALF_OPEN` to let a small number of probes test the dependency; if they succeed, the breaker closes again.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Errors or timeouts exceed threshold
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probes succeed
    HALF_OPEN --> OPEN: Probes fail
~~~

Circuit breakers do not replace bulkheads:

- Bulkheads limit how many operations run concurrently.
- Circuit breakers stop calling dependencies showing failure signs.
- Timeouts limit how long an individual operation takes.
- Retries decide whether to re-attempt failures.

When a breaker is `OPEN`, the application should return a fallback or explicit overload error. Never mask errors as fake success data unless business rules allow it.

## 9. Isolating Dependencies with Separate Pools

If an application calls multiple downstream systems, consider separating resources per dependency or business group.

Example:

| Dependency | Isolation Mechanism | Behavior When Full |
|---|---|---|
| Transactional database | JDBC pool + query semaphore | Fail fast or return 503 |
| Pricing service | Dedicated HTTP connection pool + bulkhead | Serve valid cache or return fallback |
| Search service | Dedicated executor, small queue | Reject new search requests |
| Message broker | Bounded producer buffer | Apply backpressure or persist outbox |
| Heavy reports | Dedicated worker pool, per-user quota | Schedule or reject when backlog full |

Never share a single executor across all dependencies. If the search service slows down and consumes all workers, it could block payments or health endpoints too.

### 9.1. Separate Pools Do Not Mean Infinite Total Resources

Every new pool consumes threads, connections, queues, and memory. Creating large pools for every dependency can push total threads and connections past server limits.

Build a resource budget sheet:

- Total worker threads per instance.
- Total database connections across all replicas.
- Total HTTP connections to each downstream service.
- Total maximum queue capacity.
- Estimated memory for running and queued tasks.
- Workers reserved for health checks, shutdown, and admin tasks.

The sum of individual pool limits must still fit within the overall JVM, host, and dependency budgets.

## 10. Integrating Dependency Protection in Servlet Applications

### 10.1. Filters for Route-Based Limits

A Filter can enforce admission control across a group of endpoints. However, Filters are only a request-entry gate; actual limits for databases or services should still sit close to dependency call sites so every invocation path is covered.

Example Filter capping concurrent requests to reporting APIs:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

@WebFilter(urlPatterns = "/reports/*")
public class ReportAdmissionFilter implements Filter {
    private final Semaphore permits = new Semaphore(8, true);

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        boolean acquired;
        try {
            acquired = permits.tryAcquire(50, TimeUnit.MILLISECONDS);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            ((HttpServletResponse) response).sendError(
                HttpServletResponse.SC_SERVICE_UNAVAILABLE
            );
            return;
        }

        if (!acquired) {
            HttpServletResponse http = (HttpServletResponse) response;
            http.setHeader("Retry-After", "1");
            http.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }

        try {
            chain.doFilter(request, response);
        } finally {
            permits.release();
        }
    }
}
~~~

This example caps synchronous requests within one instance and one Filter instance. It is not a cluster-wide quota; with 4 replicas, total concurrent requests could reach 32.

The Filter above must also be adapted if endpoints use Servlet async. When `startAsync()` is called, `chain.doFilter()` may return before the request finishes; releasing the permit inside `finally` would happen too early. For async, register an `AsyncListener` and release the permit on complete/error/timeout while ensuring it releases exactly once. Without async lifecycle handling, apply this Filter only to synchronous routes.

### 10.2. Per-Tenant or Per-API-Key Limits

Application-wide limits allow one noisy tenant to consume all capacity. For multi-tenant APIs, apply per-tenant quotas:

- Requests/second limit per API key.
- Active concurrent operations limit per tenant.
- Queue and payload size limits.
- Priority or reserved capacity for critical tenants/workflows.
- Metrics and logs labeled by tenant while avoiding high-cardinality personal identifiers.

Do not create unbounded `Semaphore` maps per tenant without eviction; large tenant counts can grow the quota map forever. Use a lifecycle/eviction-managed registry alongside a global limit at the dependency level.

## 11. Protecting Databases and Connection Pools

### 11.1. Never Let Requests Wait Forever for Connections

When the pool is exhausted, new requests normally wait in an acquisition queue. If connection acquisition timeout is too long, Tomcat threads stay tied up before even running a query.

Configure and monitor:

- Maximum pool size.
- Connection acquisition timeout.
- Idle/minimum connections.
- Query timeout.
- Connection leak detection if supported by the pool.
- Active, idle, and pending borrower counts.
- Connection acquisition wait time and query duration.

Service concurrency limits should be less than or equal to the service's connection budget, leaving headroom for auxiliary operations.

### 11.2. Connections Must Be Returned

Always close `Connection`, `Statement`, and `ResultSet` with try-with-resources. In pools, `close()` normally returns the connection to the pool rather than closing the underlying socket immediately.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "select status from orders where id = ?"
         )) {

    statement.setQueryTimeout(2);
    statement.setString(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return resultSet.getString("status");
        }
    }
}
~~~

`setQueryTimeout` is supported to varying degrees by JDBC drivers. Verify behavior with your specific driver/database and also configure network/socket timeouts where needed.

### 11.3. Do Not Enlarge Pools Just to Clear Queues

Enlarging pool size can reduce connection wait times when the database still has spare capacity. Yet if the database is already saturated on CPU, I/O, or locks, adding connections worsens contention and degrades latency.

Before enlarging a pool, check:

- Database CPU and I/O.
- Query latency and lock waits.
- System-wide sessions/connections.
- Active connections relative to throughput.
- Query and transaction durations.
- Number of Tomcat instances connecting to the database.

## 12. Observability and Alerting

You cannot throttle accurately by looking only at CPU or total thread counts. Measure each layer to distinguish arriving load, running load, queues, and dependencies.

| Group | Metrics | What to Detect |
|---|---|---|
| Ingress | Request rate, 429/503, request size | Bursts, clients exceeding quotas |
| Tomcat Connector | Connections, current threads, busy threads, errors | Connector or workers nearing saturation |
| Application bulkhead | Permits available/in use, rejected count, wait time | Dependency concurrency hitting threshold |
| Executor | Active workers, queue size, rejected tasks | Full queues and prolonged task waits |
| JDBC pool | Active/idle/pending, acquisition latency, timeouts | Exhausted database pool |
| HTTP client | Active connections, pending acquires, connect/read timeouts | Slow downstream or connection pool |
| Circuit breaker | State, failure rate, slow-call rate, open duration | Degrading dependency |
| Requests | p50/p95/p99 latency, error rate, deadline exceeded | User impact |
| JVM | Heap, GC pauses, thread count, CPU | Queues/tasks retaining excessive memory or threads |

### 12.1. Essential Metrics per Bulkhead

Each bulkhead should expose at minimum:

- Total permits.
- Permits currently in use.
- Rejection count.
- Permit wait count.
- Permit wait duration.
- Operation duration.
- Downstream timeouts and errors.

Seeing 503 spikes without knowing which bulkhead rejected makes troubleshooting difficult. Tag metrics with dependency or route names; avoid using order IDs, user IDs, or free-form strings as labels due to high cardinality.

### 12.2. Trend and Saturation Alerts

Examples of signals worth alerting on:

- Bulkhead utilization near 100% continuously over a period.
- Abnormal spike in rejection rate.
- Queue size approaching limit.
- Growing pending connection pool borrowers and acquisition latency exceeding thresholds.
- Circuit breaker repeatedly toggling `OPEN`/`HALF_OPEN`.
- p95/p99 latency rising alongside error rate.
- Tomcat busy threads rising while throughput stays flat or drops.

A brief threshold touch may be a normal burst. Factor in duration, trends, and user impact before triggering alerts.

## 13. Design and Tuning Workflow

A practical workflow:

1. List dependencies per endpoint and identify which dependency has the tightest limit.
2. Measure throughput, latency, errors, and dependency capacity under normal conditions.
3. Calculate total concurrency budget and allocate per Tomcat instance.
4. Set timeouts for requests, pool acquisition, and downstream operations.
5. Add semaphores or dedicated executors for operation groups needing isolation.
6. Use bounded queues and choose explicit rejection policies.
7. Add gateway rate limits and circuit breakers where appropriate.
8. Define fallbacks or load shedding for non-essential features.
9. Instrument metrics for permits, queues, pools, timeouts, and rejections.
10. Load test, stepping load up and watching tail latency alongside saturation.
11. Test slow, failing, disconnected, and recovering dependencies.
12. Tune limits and verify in staging before rolling out to production.

### 13.1. Load Tests Must Include Slow-Dependency Scenarios

Testing only when the database is healthy is not enough. Test these scenarios:

- Increase database latency while holding request rate steady.
- Constrain the connection pool to a low limit.
- Make an HTTP service return 500, 503, or time out.
- Briefly disconnect a downstream service.
- Generate burst requests from a single tenant.
- Scale Tomcat replicas up to maximum count.
- Verify critical requests while one dependency is unavailable.

The expected outcome is not necessarily 100% request success. A well-protected system may reject some requests while preserving health endpoints, critical functions, and recoverability.

### 13.2. Acceptance Criteria

Define clear criteria before load testing:

- Threads and heap do not grow without bound.
- Queues stay within configured capacity.
- Dependency operations do not exceed bulkhead limits.
- Database connections stay within the total budget.
- Rejected requests return consistent status codes and messages.
- Latency of critical endpoints is not dragged down by failing dependencies.
- Circuit breakers close again once dependencies recover.
- No tasks or connections are leaked after the test.

## 14. Real-World Scenarios and Remediation

| Scenario | Signs | Action |
|---|---|---|
| Slow database | JDBC active near max, pending borrowers rising | Reduce query concurrency, set query/acquire timeouts, inspect query plans and locks |
| Pricing service overloaded | HTTP pool pending rising, high p99 latency | Dedicated bulkhead, circuit breaker, cache/fallback if business rules allow |
| Single tenant bursting | Request rate per API key spikes sharply | Per-tenant rate limit and dedicated concurrency limit |
| Report queue full | Rising rejections, long task wait times | Throttle task acceptance, cap backlog, switch to scheduled runs, or return 429/503 |
| Retry storm | Request rate surges after timeouts, downstream degrades further | Cap retries, backoff+jitter, idempotency, and circuit breakers |
| Tomcat out of workers | Busy threads near max, many threads waiting downstream | Identify which dependency holds threads, apply bulkheads/timeouts, do not just raise `maxThreads` |
| One feature bottlenecks whole app | Search/reports consume shared threads or pools | Separate executors, pools, or quotas by workload |
| Autoscaling overloads database | Connection count grows with replicas | Budget total pool across max replicas, cap scaling, or use centralized quotas |

## 15. Lab: Protecting a Slow Dependency

The goal is to implement concurrency limiting for a simulated service and observe the system when the dependency slows down.

### Step 1: Create a Simulated Dependency

Create a service method that waits 500 ms before returning a result. Call the service from a Servlet endpoint and measure latency, throughput, and concurrent requests.

### Step 2: Test Without Limits

Send escalating load and record:

- Running requests.
- Tomcat busy threads.
- Wait time and response latency.
- Heap and queues if any.
- Active dependency calls.

Observe when the worker pool begins saturating.

### Step 3: Add a Bulkhead

Wrap dependency calls with a `Semaphore` of 10 permits and a 50 ms permit acquisition timeout. When a permit cannot be acquired, return 503 with `Retry-After`.

Re-run the same load and compare active operations, rejection rate, latency, and held workers.

### Step 4: Add Timeouts and a Circuit Breaker

Make the simulated dependency occasionally take 3 seconds or return errors. Set operation timeouts, limit retries, and test a circuit breaker.

Observe:

- Breaker transitions to `OPEN` when errors/latency cross thresholds.
- New requests are rejected fast or served fallbacks.
- Dependency is probed in `HALF_OPEN`.
- Breaker closes again when the dependency recovers.

### Step 5: Test Multiple Instances

Run multiple Tomcat instances or replicas with the same local limits. Calculate total concurrency and compare against the dependency budget.

For example, 4 instances × 10 permits can generate up to 40 concurrent operations. If the dependency only tolerates 25, reduce permits per instance or add centralized quotas.

### Step 6: Record Results

| Metric | Without Bulkhead | With Bulkhead |
|---|---:|---:|
| Max concurrent operations | Record value | Record value |
| Tomcat busy threads | Record value | Record value |
| Rejection rate | Record value | Record value |
| p95/p99 latency | Record value | Record value |
| Pending connections | Record value | Record value |
| Heap/queue | Record value | Record value |

Do not deploy overload-generating tests or mock dependencies into production.

## 16. Principles to Remember

- `maxThreads` protects the worker pool; it does not automatically protect databases or downstream services.
- Rate limits cap request arrival rates; bulkheads cap concurrently running operations.
- Every queue needs bounded capacity and an explicit rejection policy.
- Timeouts must include permit wait, pool wait, and dependency call duration.
- A `Semaphore` only protects the code region it wraps; every path calling a dependency must share the same mechanism.
- Async tasks must release permits only when the operation actually finishes or is canceled.
- Retries need limits, backoff, jitter, and idempotency when business rules demand it.
- Circuit breakers, bulkheads, timeouts, and load shedding solve distinct problems yet must work together.
- Total limits across all replicas must stay within the dependency's budget.
- Measure saturation, queues, rejections, and tail latency before changing configuration.

After this lesson, learners should be able to calculate concurrency budgets for databases and external services, implement bulkheads with `Semaphore` or bounded-queue executors, apply backpressure and load shedding, combine timeouts/retries/circuit breakers, and prove with metrics that a slow dependency does not take down Tomcat's overall serving capacity.
