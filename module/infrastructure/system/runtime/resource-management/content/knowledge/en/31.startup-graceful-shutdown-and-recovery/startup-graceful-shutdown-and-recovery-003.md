# Warming Up Pools and Caches Within a Defined Budget

## 1. Why Is Warm-Up Needed?

When a JVM has just started, several resources and execution paths are not yet in a steady state. Connection pools may not have created connections, executors may not have spawned workers, HTTP clients may not have completed DNS/TLS or opened connections, the JIT compiler may not have compiled hot code paths, and caches may not hold hot data.

The first request may have to pay additional initialization costs. In systems with tight latency SLOs, this cost can make the first request significantly slower than subsequent ones. When autoscaling launches multiple replicas simultaneously, all new instances may concurrently connect to the database, load caches, or compile code, creating a startup load spike.

Warm-up is the process of proactively bringing critical resources and execution paths to a ready state before receiving full traffic. Effective warm-up must operate under a clear budget:

- Bound the number of concurrent warm-up operations.
- Bound CPU, memory, connections, and I/O consumed.
- Bound the number of cache keys or bytes loaded.
- Enforce deadlines, timeouts, and cancellation.
- Avoid creating a massive load spike on dependencies when multiple replicas start together.
- Only mark readiness when required conditions are met.

Warm-up does not aim to fill every cache or push every pool to its maximum. The goal is to reduce cold-start cost within allocated resource limits while preserving sufficient capacity for live serving traffic.

## 2. Distinguishing Initialization, Warm-Up, and Readiness

These three concepts are often conflated, yet they carry distinct meanings.

| Phase | Purpose | Example |
|---|---|---|
| Initialization | Create basic structures and configuration | Read config, create DataSource, executor, cache |
| Warm-up | Prepare a useful subset of resources/paths | Verify DB connection, load hot keys, start workers |
| Readiness | Decide whether the instance should accept traffic | Confirm required dependencies and minimum warm-up |

A pool may be initialized yet hold zero connections. A cache may be created yet empty. An executor may exist while no workers have been spawned. Thus, having constructed objects does not mean resources are warm.

Readiness does not necessarily have to wait for every warm-up task to finish. Classify them:

- **Critical warm-up**: must finish before the instance accepts traffic, such as security configuration, required schema/config, or connections to dependencies the service cannot function without.
- **Performance warm-up**: improves latency but can continue after the instance receives partial traffic, such as prepopulating an optional set of cache keys.
- **Optional warm-up**: runs only when budget remains; can be skipped when the system is under high load.

If readiness depends on an optional cache, instances may be kept out of service too long or rollouts may stall. Conversely, if a required dependency is unready while the instance accepts traffic, requests will fail en masse.

## 3. Defining a Warm-Up Budget Before Writing Code

### 3.1. Types of Budgets

Warm-up consumes the very resources the application needs to serve requests. Define budgets for each type:

| Resource | Budget to set | Suggested unit |
|---|---|---|
| CPU | Concurrent CPU-bound warm-up tasks | workers or CPU time |
| Database | Concurrent warm-up connections/queries | connections and queries/second |
| HTTP client | Connections/handshakes per host | concurrent calls |
| Executor | Warm-up workers and queue capacity | threads, tasks |
| Cache | Total size and entry count | bytes, entries |
| Buffer | Held buffers and total capacity | buffers, bytes |
| Network | Initialization data loading rate | bytes/second |
| Startup time | Maximum time per phase | deadline |

The budget must fit within the capacity that the service and its dependencies can sustain. If the database only has 20 safe connections available for the new service, 10 replicas cannot each warm 5 connections without accounting for the total.

### 3.2. Calculating Fleet-Wide Warm-Up Load

Suppose each replica creates $k$ connections over $T$ seconds and $N$ replicas start concurrently. The average connection creation rate is approximately:

\[
R_{\text{connect}} = \frac{N \times k}{T}
\]

If 8 replicas each create 4 connections over 20 seconds, the average rate is about 1.6 connections/second. This is only the average; if all instances execute immediately at the same moment, the instantaneous burst can be significantly higher.

Similarly, if each instance loads $K$ cache keys over $T$ seconds:

\[
R_{\text{cache}} = \frac{N \times K}{T}
\]

Account for retries, query fan-out, and other startup jobs as well. Spread load over time using jitter or controlled rollouts.

### 3.3. Reserving Headroom for Live Traffic

During a rolling deployment, new and old instances share the database, network, CPU, and cache backends. Warm-up on new instances must not consume capacity needed by existing serving traffic.

This can be expressed as:

\[
R_{\text{warmup}} \le
R_{\text{safe}} - R_{\text{serving}} - R_{\text{reserve}}
\]

All quantities must use the same units and measurement scope. If remaining capacity is negative or too small, defer non-essential warm-up.

### 3.4. Budgets Must Have Hard Limits

Do not merely set a worker count. A single task might load an oversized payload or retain many objects. Limit running/queued task counts, total bytes being loaded, borrowed connections, loaded key counts, per-entry sizes, total warm-up time, and retry counts.

If exact bytes cannot be measured before loading, use chunked streaming, a max item size, and reservations based on the maximum retainable amount.

## 4. Choosing Which Pools to Warm Up

### 4.1. Database Connection Pool

DB pool warm-up validates credentials, network, TLS, database availability, and the basic query path. However, borrowing one connection only proves one connection can be created; it does not prove the entire pool has enough connections or that the database can handle peak load.

Choose one of the following policies:

- **Minimal warm-up**: create/borrow one connection and run a lightweight validation query.
- **Target warm-up**: create the minimum number of connections required to serve initial traffic.
- **Full prefill**: create connections up to `minimumIdle` or a preset level; use only when the database has allocated capacity and fleet rollout is throttled.

Do not prefill to `maximumPoolSize` by default. Many pools create connections on demand and may initialize asynchronously. Use pool configuration and library-supported APIs rather than manually opening many connections and holding them indefinitely.

### 4.2. HTTP Client Connection Pool

Warming up outbound clients validates DNS, TCP, TLS, proxies, and connection acquisition. Scope it by host and dependency. Do not ping every endpoint or open hundreds of keep-alive connections solely for warming.

A health/warm-up request should use a lightweight, safe endpoint without side effects. If the dependency enforces rate limits, warm-up must respect that quota.

### 4.3. Executors and Thread Pools

An executor may be initialized up front while workers are spawned when the first tasks arrive. With `ThreadPoolExecutor`, `prestartAllCoreThreads()` can create core workers before receiving traffic.

Prestart only an appropriate number of core workers. Spawning too many threads at startup increases native thread stack usage, PID consumption, and scheduling overhead. Queues must still remain bounded; warm-up should not submit a flood of tasks merely to force worker creation.

### 4.4. Buffer Pools and Allocators

Some libraries allocate buffers on demand or retain returned buffers in a pool. You may warm up with a small number of representative buffers if explicitly supported by the library.

Do not retain test buffers after warm-up. Do not allocate the entire budget just to "ensure" the pool is warm. Buffers must be returned to the proper allocator following the exact ownership lifecycle.

### 4.5. Files, Classes, and JIT

Some applications need to read configuration files, load classes, or execute a critical code path for JIT compilation. Running a synthetic request can warm certain code paths, though results depend on inputs, code paths, and profiling.

Do not assume a single invocation optimizes compilation across the whole application. Avoid warm-up that executes real data-writing logic or triggers business side effects.

## 5. Selecting Cache Data to Preload

### 5.1. Prioritize the Hot Set

Do not load the entire database into the cache. Select high-value data based on actual access frequency, latency impact on cache miss, cost of loading from the source, entry size/total retained bytes, TTL/data freshness, and necessity for the first requests.

The hot set may consist of configuration, shared metadata, small catalogs, or frequently accessed keys. Do not select purely by access count if entries are huge or rarely used after startup.

### 5.2. Estimating Cache Footprint

A cache with 10,000 entries is not necessarily small. Entries can retain object graphs, keys/values, indexes, and cache implementation overhead.

Estimate:

\[
M_{\text{cache}} \approx
\sum_{i=1}^{n} (M_{\text{key},i} + M_{\text{value},i} + M_{\text{overhead},i})
\]

This is an estimate. Measure retained heap using a profiler/heap dump or an appropriate weight estimator. Configure both `maximumWeight`/`maximumSize` and a max entry size if supported by the cache library.

Reserve a portion of the cache budget for data arriving after startup. If warm-up consumes the entire heap cache budget, live traffic may cause continuous evictions or increase heap pressure.

### 5.3. Do Not Arbitrarily Cache Sensitive Data

Cache warm-up must obey access permissions and data policies. Do not place secrets, tokens, personal data, or tenant data into a shared cache lacking proper key isolation and authorization.

If caching per tenant, keys must include an appropriate tenant boundary. Never use a global key for data valid only for a single tenant.

### 5.4. Freshness and Invalidation

Data loaded at startup may become stale before the instance is ready. Define the source of truth, TTL/version, how invalidation is handled during warm-up, how to avoid overwriting newer data with stale load results, and behavior when the data source is unavailable.

You can read the version before and after a batch; if the version changed, discard stale results and reload within limits. Do not retry indefinitely when the cache source is failing.

## 6. Designing Concurrency-Bounded Warm-Up

### 6.1. Use a Dedicated Executor

Warm-up should have its own executor with bounded worker count and bounded queue. Do not use the main request executor to load caches or establish connections if warm-up tasks may block on I/O for long periods.

Example small executor configuration:

    import java.util.concurrent.ArrayBlockingQueue;
    import java.util.concurrent.ThreadPoolExecutor;
    import java.util.concurrent.TimeUnit;

    ThreadPoolExecutor warmupExecutor = new ThreadPoolExecutor(
        2,
        2,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(8),
        new ThreadPoolExecutor.AbortPolicy()
    );

    warmupExecutor.prestartAllCoreThreads();

Two workers and a queue of 8 are merely an example. Choose values based on the process and dependency budgets. Very lightweight tasks can use fewer workers; I/O-bound work may use more, provided outstanding connections and bytes remain bounded.

Worker count only limits concurrent tasks; it does not create a hard CPU reservation. If warm-up includes CPU-bound steps, keep concurrency low and monitor CPU throttling/latency of live traffic. If the executor is only used during startup, call `shutdown` after required phases finish, await drain within a timeout, and cancel remaining optional work. If the executor continues to be used for periodic pre-warming, manage it as a long-lived component with its own queue and lifecycle.

### 6.2. Bound per Dependency

An executor limits total tasks, but does not ensure every dependency is protected. Two workers concurrently calling the same database might still exceed the warm-up quota. Use a dedicated semaphore or limiter per dependency/host.

Do not hold permits while waiting on an unrelated resource. Acquire right before the protected operation and release in `finally` or when the async operation truly completes.

### 6.3. Warm-Up Queues Must Be Short and Age-Bounded

Warm-up tasks are only useful if they complete before the startup deadline. Large queues lengthen startup and hold closures/payloads on the heap.

Only enqueue pre-selected hot keys. If the queue is full, drop or defer optional warm-up; do not grow the queue to hold the entire key list.

### 6.4. Limit Fan-Out

A single cache key may require multiple queries or remote calls. Set limits on total fan-out, concurrent queries, and total bytes. Avoid warming one key that simultaneously triggers hundreds of downstream requests.

Batch requests can reduce round trips, but batch size and response bytes must be bounded. Size batches according to dependency capacity, not the maximum number of keys that can be sent.

## 7. Safe Database Warm-Up Example

### 7.1. Minimal Validation Query

The following example borrows a connection, runs a lightweight query, and closes resources immediately:

    import java.sql.Connection;
    import java.sql.PreparedStatement;
    import java.sql.ResultSet;
    import javax.sql.DataSource;

    static void warmDatabase(DataSource dataSource) throws Exception {
        try (Connection connection = dataSource.getConnection()) {
            try (PreparedStatement statement =
                    connection.prepareStatement("SELECT 1")) {
                statement.setQueryTimeout(2);

                try (ResultSet result = statement.executeQuery()) {
                    if (!result.next()) {
                        throw new IllegalStateException(
                            "database validation returned no row"
                        );
                    }
                }
            }
        }
    }

`SELECT 1` is a common example, though its syntax and cost should be verified against the actual database. Use the validation query or connection test API supported by the pool. Closing the connection returns it to the pool; do not hold warm-up connections as dedicated connections.

A single call warms/validates only one borrow path. If you need to verify the pool has $N$ ready connections, you can borrow $N$ connections concurrently, hold them only for a brief validation window, close them all, and verify the connection count via pool metrics. Borrowing and closing sequentially may allow the pool to reuse the same connection, failing to prove $N$ connections were created. For pools creating connections asynchronously, use library-supported APIs/configuration and check live metrics; do not infer targets merely from the number of submitted tasks.

### 7.2. Timeouts and Cancellation

Configure connection acquisition timeout in the pool settings, query timeout (for example `Statement.setQueryTimeout` in seconds if supported by the driver), and an overall deadline for warm-up. When the startup deadline expires:

- Cancel unstarted tasks.
- Issue query cancellation if supported by the driver.
- Close connections/statements/result sets on all exit paths.
- Record a warm-up timeout status.
- Let readiness apply the defined policy.

`Future.cancel(true)` only sends an interrupt; a JDBC driver may not stop the query immediately. Use driver query timeout/cancellation and ensure the connection is closed or evicted from the pool if its state is no longer safe.

### 7.3. Do Not Use Business Queries as Health Checks

Warm-up should use lightweight read operations—never create orders, dispatch payments, write fake audit logs, or trigger workflows. If write permission verification is required, use a dedicated check mechanism designed safely with cleanup.

## 8. Byte-Budgeted Cache Warm-Up Example

### 8.1. Selecting Keys and Bounding Count

Suppose cache warm-up allows at most 500 keys selected from recent access data. Each entry is estimated at an average weight of 16 KiB, giving a raw footprint of roughly 8 MiB excluding overhead. A warm-up budget of 12 MiB can be set, reserving the rest for real-traffic cache entries.

Do not rely on averages if abnormally large entries exist. Set a max item size and skip entries exceeding the limit.

### 8.2. Loading in Chunks with Per-Entry Reservations

Pseudo-code example:

    for (Key key : hotKeys) {
        if (deadline.expired()) {
            break;
        }

        Reservation reservation = byteBudget.tryReserve(MAX_ENTRY_BYTES);
        if (reservation == null) {
            stopOptionalWarmup();
            break;
        }

        boolean transferredToCache = false;
        try {
            Value value = source.loadOneBounded(key, MAX_ENTRY_BYTES);
            long weight = estimateWeight(key, value);

            if (weight > MAX_ENTRY_BYTES) {
                continue;
            }

            reservation.commit(weight);
            cache.put(key, value, reservation);
            transferredToCache = true;
        } finally {
            if (!transferredToCache) {
                reservation.close();
            }
        }
    }

This is pseudo-code: `deadline`, `byteBudget`, `Reservation`, `estimateWeight`, `loadOneBounded`, and cache APIs must be implemented using the actual library. `loadOneBounded` must enforce max bytes while reading, before materializing the entry. The reservation is acquired prior to loading, committed to the actual weight, and transferred to cache ownership; a removal listener must close the reservation when the entry is evicted or replaced. If loading or `put` fails, `finally` closes the reservation to return the budget. The `Reservation` API must support idempotent closing and partial commits. For large data, stream and reserve per chunk instead of materializing the full payload.

### 8.3. Avoiding Contention Between Warm-Up and Live Traffic

Cache warm-up can run at low priority with dedicated concurrency and byte budgets. If cache misses from live traffic need priority, pause warm-up when hit ratio drops, latency rises, or heap headroom falls below threshold.

Do not let warm-up overwrite fresher entries loaded by live requests. Use versions, compare-and-set, or appropriate freshness rules.

### 8.4. Preventing Stampedes When Multiple Instances Load Keys Together

If every replica loads the same hot set concurrently, the backend may receive $N$ copies of the same query. Mitigation approaches include:

- Partitioning key ranges or sharding warm-up across instances.
- Adding jitter before starting.
- Enforcing global warm-up rate limits at the backend/gateway.
- Having only one instance/leader populate a shared cache if the architecture allows.
- Using a shared cache backend and checking whether a key already exists before loading.
- Using request coalescing so multiple callers wait on a single load.

Do not rely on a "key missing" check followed by a load without atomic coordination; multiple instances can still observe the miss simultaneously.

## 9. Coordinating Warm-Up During Scaling and Rollouts

### 9.1. Startup Jitter

If all replicas run warm-up immediately at process start, deployments or node recoveries can trigger connection storms and cache stampedes.

Add a bounded random delay before optional warm-up. Jitter does not replace rate limiting; it only staggers start times. Global quotas and concurrency caps remain necessary.

### 9.2. Rolling Deployments

In rolling deployments, configure `maxSurge`/`maxUnavailable` and startup budgets to cap how many new instances warm up concurrently. Account for total warm-up connections and requests across both old and new replicas.

Do not allow old instances to scale down before new instances reach critical readiness if doing so strips away serving capacity.

### 9.3. Autoscaling

Scale-out often occurs right when traffic spikes. Warm-up shares the same database/cache backends that live traffic needs. Throttle down warm-up when the service nears saturation and prioritize capacity for live requests.

New replicas can warm only a subset of the hot set and load more once load subsides. Do not assume every new replica must load the exact same full dataset.

### 9.4. Leader Election and Singleton Warm-Up

Some tasks only need to run once cluster-wide, such as building a shared index or populating a shared cache. Use a leader/lease or job orchestration so every replica does not execute the same task.

Leases require timeouts and fencing/versioning to prevent two leaders from writing simultaneously during failover. For per-process local caches, each replica still needs to load its own data, subject to a global quota.

## 10. Readiness and Startup Lifecycle

### 10.1. Readiness Reflects Only Traffic-Serving Capability

Readiness probes should check the conditions needed for an instance to handle traffic routed to it. Do not include all optional warm-up in readiness.

States can be divided into:

- STARTING: basic configuration and resources are incomplete.
- WARMING: bounded resource loading is in progress.
- READY: critical dependencies and minimum warm-up are satisfied.
- DEGRADED: still able to serve, though optional warm-up failed or cache is incomplete.
- FAILED: required conditions were not met within the startup deadline.

State names are examples; map them to the application's lifecycle framework and health endpoints.

### 10.2. Liveness Should Not Depend on Backend Warm-Up

Liveness answers whether the process is alive and able to make progress. If liveness depends on the database or cache backend, a dependency outage can cause the orchestrator to restart all instances continuously, generating extra load and worsening the incident.

Use startup/readiness probes to control traffic; keep liveness focused on process health. Restart only when evidence indicates the process cannot self-recover under policy.

### 10.3. Startup Probes and Timeouts

When warm-up takes time, configure startup probes/initial delays and failure thresholds matching the measured startup budget. Do not set timeouts too short, causing instances to restart before finishing; nor set them too long, allowing failed instances to occupy rollout slots indefinitely.

The startup deadline should be shorter than the orchestration/deployment limit, leaving reserve time for cleanup and shutdown.

### 10.4. Partial Serving When Optional Warm-Up Is Incomplete

If an optional cache has not finished warming, the instance may accept traffic using a safe cache-miss path. Ensure cache misses cannot trigger a stampede: bound concurrent loads, coalesce requests, and set timeouts and fallbacks.

If a pool has not reached its target size yet has enough minimum connections to serve, readiness may permit traffic in a controlled manner. Target pool size is not a mandatory requirement if the service already possesses valid capacity.

## 11. Failure Policy and Retries

### 11.1. Distinguishing Required vs. Optional Failures

If credentials cannot be created or a required dependency is unreachable, the instance must not report READY. If an optional cache fails to load, it can proceed with a cold cache and record a degraded state.

Policy must align with the service contract. Neither fail startup on every warm-up issue nor ignore required dependency failures.

### 11.2. Bounded Retries

Warm-up retries require max attempts, exponential backoff with jitter, an overall deadline, a dedicated retry budget, concurrency caps during retries, and classification of retryable vs. non-retryable errors.

Do not continuously retry when credentials are invalid, schemas are incompatible, or configuration data is corrupt. Those errors must fail fast and report clearly.

### 11.3. Circuit Breakers and Dependency Overload

If the database/cache backend is overloaded, warm-up should pause or defer. A circuit breaker can block new calls while a dependency is degraded. Once the dependency recovers, resume at a low ramp-up rate.

Do not let warm-up retries compete for connections with live traffic. When the backend shows signs of saturation, throttle warm-up first.

## 12. Warm-Up Metrics and Alerts

Monitor warm-up separately from normal traffic:

| Metric | Meaning |
|---|---|
| warmup_started_total | Number of warm-up starts |
| warmup_completed_total | Number of completions |
| warmup_failed_total | Number of failures |
| warmup_duration_seconds | Duration per phase and overall |
| warmup_active_tasks | Currently running tasks |
| warmup_queue_depth | Queued tasks |
| warmup_bytes_loaded_total | Total cache/buffer bytes loaded |
| warmup_entries_loaded_total | Number of cache entries loaded |
| warmup_skipped_total | Tasks/keys skipped due to budget/deadline |
| warmup_retry_total | Retry count |
| warmup_dependency_wait_seconds | Time spent waiting on pool/dependency |
| warmup_connections_in_use | Connections borrowed by warm-up |
| warmup_budget_remaining_bytes | Remaining byte budget |
| warmup_state | Lifecycle state |

Use bounded-cardinality labels such as `phase`, `dependency`, `result`, and `instance`. Never use cache keys, user IDs, or request IDs as metric labels.

Alerts can trigger on startup duration exceeding budget, critical warm-up failures, warm-up connection usage exceeding quota, cache bytes exceeding budget, or multiple instances warming concurrently and elevating backend latency.

## 13. Implementation and Testing Workflow

### 13.1. Before Enabling Warm-Up

1. Identify resources needing warm-up and measurable benefits.
2. Measure cold-start latency and first-request behavior.
3. Set budgets for CPU, connections, concurrency, bytes, key counts, and deadlines.
4. Calculate fleet-wide load during scaling/rollouts.
5. Classify critical, performance, and optional warm-up.
6. Define readiness and failure policies.
7. Enable dedicated metrics and per-phase state logging.

### 13.2. Cold-Start Testing

Start a fresh instance in a representative environment and measure pool creation time, first-connection/target-connection creation, DNS/TLS/HTTP client acquisition, loaded cache keys/bytes, heap/RSS/direct memory before/after warm-up, CPU/throttling, startup-to-ready duration, and first-request latency versus subsequent requests.

Compare warm-up enabled vs. disabled under identical workloads to confirm real benefits. If warm-up lengthens startup without improving request latency or throughput, revisit the scope.

### 13.3. Restart-Wave and Scale-Out Testing

Launch multiple new replicas simultaneously. Verify global connection counts do not exceed quotas, backend QPS does not burst beyond budget, jitter/rollout policies spread load, cache backends do not suffer stampedes, old instances preserve serving capacity, and warm-up pauses when dependencies near saturation.

### 13.4. Failure and Cancellation Testing

Simulate database unavailability, cache timeouts, DNS/TLS failures, full queues, startup deadline expiration, and pod termination mid-warm-up.

Verify connections, statements, buffers, byte reservations, and executor tasks are cleaned up. Optional warm-up must be skippable; critical warm-up must keep the instance unready or fail according to policy. Do not let retries continue running after the instance has shut down.

### 13.5. Freshness and Cache Invalidation Testing

Mutate source data during warm-up. Verify stale data does not overwrite newer versions and cache invalidation still works. Test tenant isolation, TTLs, and max entry sizes.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Warming the entire cache | Long startups, heap pressure, heavy backend load | Select a hot set by value and byte budget |
| Prefilling connections to maximum | Database connection storm | Warm a small minimum/target, calculate fleet total |
| All replicas warm up simultaneously | Thundering herd | Jitter, rollout caps, and global limiters |
| Using the request executor for warm-up | Startup tasks occupy traffic-serving workers | Dedicated executor, bounded queue |
| Omitting a deadline | Startup or warm-up hangs indefinitely | Overall deadline and per-dependency timeouts |
| Unbounded retries | Amplifies backend outages | Retry budget, backoff, and circuit breakers |
| Readiness waiting on optional caches | Rollouts stall | Separate critical from optional |
| Liveness depending on the DB | Restart storms during DB outages | Decouple liveness from dependency readiness |
| Holding connections after validation | Pool capacity wasted | Close resources right after warm-up |
| Loading unbounded entry sizes | A single key exhausts the byte budget | Max item size and weighted caches |
| Cache warm-up overwriting newer data | Serving stale data | Version/freshness checks and atomic updates |
| Counting entries without counting bytes | Heap exceeds expectations | Weight/byte budgets and retained-size measurements |
| Borrowing once to declare a pool warm | Misinterprets pool state | Measure actual target connections |
| Not testing rollout/scale-out | Failures appear only when multiple replicas start | Test restart waves and fleet-wide budgets |

## 15. Illustrative Budget Configuration Example

A service runs 6 replicas using a database pool and local cache. Operations measured cold-start behavior and configured per-replica budgets:

| Item | Per-replica budget |
|---|---:|
| Warm-up workers | 2 |
| Warm-up queue | 8 tasks |
| Concurrent DB warm-up connections | 2 |
| Concurrent HTTP warm-up calls | 2 |
| Cache warm-up keys | 500 |
| Cache warm-up bytes | 12 MiB |
| Max entry | 64 KiB |
| Warm-up duration budget | 30 seconds |
| Retries | Up to 2 attempts with backoff/jitter |

With 6 replicas, up to 12 DB warm-up connections may be used concurrently if all run simultaneously. If the database only allocates 6 connections for startup activity, reduce per-replica concurrency, limit concurrently warming replicas, or increase ramp-up duration.

Cache warm-up loads only the 500 selected keys. If the 12 MiB budget or startup deadline is exhausted, remaining optional keys are skipped. The instance can transition to READY if critical checks pass and the cache-miss path is safe.

These numbers are illustrative. Tune them from actual cold-start measurements, backend capacity, memory headroom, and rollout policies.

## 16. Pre-Production Warm-Up Checklist

- [ ] Evidence confirms cold-start impacts latency or readiness.
- [ ] Critical, performance, and optional warm-up are classified.
- [ ] Budgets exist for CPU, workers, queues, connections, bytes, keys, and deadlines.
- [ ] Fleet-wide warm-up load is calculated across replica counts and restart waves.
- [ ] Jitter or rollout caps prevent simultaneous startup spikes.
- [ ] Pools warm only up to an approved minimum/target level.
- [ ] Caches load only the hot set within byte budgets and max item sizes.
- [ ] Dedicated bounded warm-up executor and queue are configured.
- [ ] Each dependency has its own concurrency/rate limits.
- [ ] All operations have appropriate timeouts and cancellation.
- [ ] Connections, statements, buffers, and reservations are cleaned up.
- [ ] Readiness gates only on critical conditions.
- [ ] Liveness does not depend directly on backend outages.
- [ ] Retries have max attempts, backoff, jitter, and deadlines.
- [ ] Separate metrics exist for warm-up state, duration, bytes, and failures.
- [ ] Cold start, scale-out, restart waves, and dependency failures are tested.
- [ ] Cache freshness, invalidation, and tenant isolation are verified.
- [ ] Warm-up is confirmed to genuinely improve first requests or startup behavior.

## 17. Conclusion

Pool and cache warm-up reduce cold-start costs by preparing a portion of connections, workers, buffers, and hot data ahead of time. Benefits are only realized when every activity stays within resource budgets and avoids overloading dependencies while new instances start.

When designing:

1. Measure cold-start costs to identify which components need warming.
2. Choose the minimum useful pool/cache level instead of filling every pool by default.
3. Bound concurrency, queues, bytes, key counts, and deadlines.
4. Calculate total load across the fleet, rollouts, and restart waves.
5. Use dedicated executors, timeouts, cancellation, and explicit cleanup.
6. Gate readiness only on required conditions; let optional warm-up proceed in a controlled manner.
7. Monitor dedicated metrics and test scale-out, dependency failures, and cache freshness.

A well-warmed instance reaches necessary readiness at predictable cost, preserves headroom for live traffic, and can stop or skip optional warm-up when the system must protect capacity.
