# Measuring the Impact of a Slow-Responding Dependency on a Java API

## Objectives and Context

This practice exercise belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module — reliability testing. The objective is to systematically measure the impact of a slow-responding dependency on a Java API, identify the degradation point, verify timeout and retry behavior, evaluate fault isolation capability, and verify that the system recovers after the dependency returns to normal.

An API can continue returning HTTP responses while a dependency is slow, yet response times, pending requests, active threads or virtual threads, connection pools, and queues can grow rapidly. When many requests wait on the same dependency simultaneously, latency can propagate to other endpoints, exhaust shared resources, and trigger cascading failures. Therefore, the test must measure both requests that traverse the dependency and execution paths that do not depend on it.

This lesson uses an illustrative Java API with an order lookup endpoint. The API calls an inventory dependency to retrieve stock status. When inventory responds slowly, the testing team observes the impact on the API, then evaluates timeout configurations, concurrency limits, circuit breakers, and fallbacks if permitted by business requirements.

After this practice exercise, learners can:

- Establish a baseline when the dependency operates normally.
- Generate reproducible load and inject latency onto the exact dependency call path.
- Measure latency, throughput, error rate, timeouts, queueing, and Java-side resources.
- Distinguish latency at the dependency from wait time in pools, schedulers, or gateways.
- Verify timeout budgets, retry amplification, bulkheads, and circuit breakers.
- Identify cascading impact on independent endpoints.
- Evaluate SLIs/SLOs, recovery conditions, and post-fault-removal evidence.

The thresholds in the examples are illustrative values used to explain design principles. During implementation, replace them with the SLOs, timeout budgets, resource limits, and contracts of the system under test.

## 1. System Model Under Measurement

Assume the Java API exposes two endpoints:

- `GET /orders/{id}`: retrieves order details and calls `inventory-service` to enrich stock status.
- `GET /health/summary`: returns internal data without calling `inventory-service`.

Processing flow of the order endpoint:

    Client
      |
      v
    API Gateway
      |
      v
    Order API (Java)
      |                 \
      |                  \--> Metrics / Logs / Traces
      v
    Inventory Client
      |
      v
    Inventory Service
      |
      v
    Inventory Database

The summary endpoint serves as a useful control: it passes through the same API process without calling inventory. If this endpoint also slows down when inventory is slowed, shared resources or scheduling mechanisms may have been affected.

Clearly document measurement boundaries:

1. The client measures end-to-end duration from sending the request to receiving the response.
2. The gateway measures upstream duration and connection wait time.
3. Order API measures total handler duration, inventory call duration, and internal processing time.
4. Inventory client measures connection acquisition time, response wait time, and timeout duration.
5. Inventory service measures internal processing time if instrumentation access is available.
6. The JVM and runtime provide metrics for threads, heap, garbage collection, CPU, and connection pools.

You cannot look solely at inventory latency and conclude that it represents the entire API impact. A request may incur additional time waiting on a connection pool, queueing in an executor, or retrying before receiving the final result.

## 2. Defining Hypotheses and Scope

Before running the test, write testable hypotheses. For example:

- When inventory adds 300 ms of latency, `p95` of `GET /orders/{id}` increases, while the summary endpoint remains within normal thresholds.
- When inventory latency exceeds the timeout budget, order requests fail within a bounded duration.
- When concurrency to inventory is bounded, slow load does not exhaust all request-processing resources of the API.
- When the circuit breaker opens, new requests stop waiting on the slow dependency.
- After the fault is removed, latency and error rate return to baseline within the defined recovery window.

Distinguish performance hypotheses from safety invariants:

| Category | Example to Verify |
|---|---|
| Performance | API p95/p99 latency does not exceed agreed thresholds |
| Capacity | Pending request count and concurrency do not grow unboundedly |
| Isolation | Endpoints not depending on inventory do not degrade significantly |
| Correctness | Fallbacks do not return incorrect or misleading stock data |
| Recovery | After fault removal, the circuit breaker closes per policy and backlogs drain |
| Reliability | The API does not crash, leak connections, or lose service availability |

In the first run, limit scope to one dependency and one group of endpoints. Only after understanding baseline behavior should you expand to multiple dependencies, combined faults, or long-duration load.

## 3. Designing the Baseline

A baseline is a measurement taken under normal dependency operating conditions. Without a baseline, it is impossible to tell whether added latency comes from the fault or already exists in the system.

Record:

- Build SHA and image digest of Order API.
- Inventory Service version.
- Topology, replica count, CPU/memory limits, and network path.
- Configuration of connection pools, timeouts, retries, executors, and circuit breakers.
- Workload version, data seed, and client count.
- SLIs/SLOs applicable to the endpoints.
- Metrics, logs, and traces enabled during the run.

Execute in phases:

1. Warm-up to stabilize JIT, connection pools, and caches.
2. Ramp-up from low load to target load.
3. Steady state long enough to obtain an adequate sample size.
4. Ramp-down to observe resource release.

Do not mix warm-up data with steady-state data if the goal is comparing stable latency. Keep load, dataset, replica count, and configuration constant when running fault scenarios.

An illustrative baseline table:

| Metric | Example Baseline | Notes |
|---|---:|---|
| Throughput | 400 requests/second | Confirmed steady load |
| API p50 | 35 ms | 50th percentile |
| API p95 | 90 ms | 95th percentile |
| API p99 | 160 ms | 99th percentile |
| Inventory p95 | 45 ms | Dependency processing time |
| Error rate | 0.1% | By eligible request definition |
| Active connections | 40 | Steady value |
| Pending requests | Near 0 | No sustained backlog |

The numbers above only illustrate how to record a baseline, not universal targets for every API.

## 4. Instrumenting the Java API

Metrics are needed at both the API level and the dependency level. Use metrics with bounded label cardinality; do not put order ID, user ID, or request ID as time-series labels. Those IDs belong in traces or controlled logs.

### 4.1. Metrics to Collect

| Metric | Scope | Purpose |
|---|---|---|
| http_server_request_duration | API endpoint | Measure end-to-end latency at the server |
| http_server_requests_total | API endpoint/status | Measure throughput and error rate |
| dependency_client_duration | Inventory client | Measure dependency call duration |
| dependency_client_requests_total | Inventory client/result | Count success, timeout, and connection errors |
| dependency_inflight_requests | Inventory client | Measure requests currently waiting on dependency |
| connection_pool_pending | HTTP client pool | Detect connection wait |
| connection_pool_active | HTTP client pool | Track pool utilization |
| executor_active_threads | Executor | Detect thread pool saturation |
| executor_queue_depth | Executor | Track work queue depth |
| jvm_threads_live | JVM | Track threads |
| jvm_memory_used | JVM | Track heap and memory areas |
| process_cpu_usage | Process | Detect CPU saturation |
| jvm_gc_pause | JVM | Identify GC impact |
| circuit_breaker_state | Dependency client | Verify open/closed state |
| retry_attempts_total | Dependency client | Measure retry amplification |

Actual metric names depend on the instrumentation library. Consistency in units, outcome types, and timing boundaries is what matters.

### 4.2. Tracing and Correlation

Each request should have a trace spanning the gateway, Order API, and Inventory Service. At a minimum, it should show:

- Span for receiving the request at the API.
- Span for waiting on or acquiring a connection from the client pool, if supported by the library.
- Span for calling inventory.
- Retry spans, if any.
- Fallback or circuit-breaker short-circuit spans.
- Span for writing the response.

Traces help distinguish requests delayed by slow dependency processing from requests delayed by waiting on connections or multiple retries. Sampling must be sufficient to observe failed and slow requests; very low random sampling alone may miss the exact group of requests under investigation.

Do not record secrets, authorization headers, or personal data in span attributes. Use random request IDs or controlled correlation IDs.

### 4.3. Example of Measuring Dependency Call Duration

Measuring dependency call duration in a centralized client layer ensures all endpoints record metrics consistently. Java pseudocode:

    long started = System.nanoTime();
    String outcome = "success";
    try {
        return inventoryClient.fetch(orderId);
    } catch (TimeoutException ex) {
        outcome = "timeout";
        throw ex;
    } catch (Exception ex) {
        outcome = "error";
        throw ex;
    } finally {
        long elapsedNanos = System.nanoTime() - started;
        dependencyTimer.record(elapsedNanos, outcome);
    }

This illustrates measuring elapsed time using a monotonic clock. In production applications, use Micrometer or HTTP client instrumentation to avoid building inconsistent custom metrics. Never use wall-clock time to measure duration because the system clock can be adjusted.

## 5. Creating a Reproducible Workload

The workload must reflect realistic usage characteristics:

- Ratio of requests calling inventory to requests not calling inventory.
- Concurrent clients or arrival rate.
- Order ID distribution, cache hit/miss ratio, and payload sizes.
- Warm-up, ramp-up, steady-state, and ramp-down durations.
- Test client timeout.
- Whether the load-generating client performs retries.
- Data seed and workload version.

A sample workload:

| Phase | Duration | Arrival Rate | Objective |
|---|---:|---:|---|
| Warm-up | 3 minutes | 50 req/s | Stabilize JVM and pools |
| Ramp-up | 5 minutes | 50 → 400 req/s | Controlled load increase |
| Baseline | 10 minutes | 400 req/s | Record baseline |
| Fault | 8 minutes | 400 req/s | Measure latency impact |
| Recovery | 10 minutes | 400 req/s | Measure recovery after fault removal |
| Ramp-down | 2 minutes | Gradual decrease | Observe resource release |

In the first run, use steady load to isolate latency impact. Only afterward test bursts, spikes, or soak runs. Increasing load simultaneously with increasing latency makes it difficult to attribute the cause of degradation.

Include a control endpoint that does not call inventory. Measure this endpoint at the same time and in the same process to detect cascading effects caused by shared threads, CPU, heap, pools, or gateway.

## 6. Injecting Latency into the Exact Dependency

Latency can be introduced at multiple layers:

- A fault proxy between Order API and Inventory Service.
- Network emulation in the test environment.
- A stub service with configurable response delay.
- A test double at the client layer when only handler logic needs verification.

For end-to-end reliability measurement, a fault proxy or test network environment usually represents real communication-path latency better. An in-process stub is useful for unit/integration tests, but does not fully capture network, connection pool, and protocol impacts.

A fault scenario should declare:

| Property | Example Value |
|---|---|
| Target | Link Order API → Inventory Service |
| Fault | Fixed latency |
| Delay | 300 ms |
| Jitter | 50 ms |
| Packet loss | 0% in latency-only scenarios |
| Trigger | After baseline reaches steady state |
| Duration | 8 minutes |
| Recovery | Remove latency and verify metrics return |
| Safety limit | Stop if error rate or resources exceed thresholds |

Run each latency level separately—for example, 100 ms, 300 ms, 700 ms, and 1,500 ms—chosen appropriately for the service's timeout budget. Do not start with multiple fault types simultaneously.

If the fault proxy can apply latency in the outbound or inbound direction, explicitly record the direction of impact. If not, record that limitation in the results. Ensure faults apply only to the test environment and have automatic healing when the run finishes or is aborted.

## 7. Scenario Matrix

| Scenario | Fault Configuration | Question to Answer |
|---|---|---|
| Baseline | No fault | Are the API and dependency stable before the test? |
| Mild latency | Add 100 ms | How much does API p95 increase? |
| Moderate latency | Add 300 ms | How do concurrency and pools change? |
| Near-timeout latency | Delay close to timeout budget | How do request timeouts, retries, and error rate behave? |
| Over-timeout latency | Delay higher than timeout | Does the API terminate requests on time? |
| Latency with jitter | Delay varies by distribution | Do p99 and tail latency spike sharply? |
| Sustained slow dependency | Hold delay for several minutes | Do threads, pools, heap, and queues accumulate? |
| Recovery | Remove fault while load continues | How long until metrics return to baseline? |
| Control endpoint | Same load without calling inventory | Does degradation spill over to independent paths? |
| Burst combined with latency | Increase load while dependency is slow | Does the system shed load and protect resources? |

Each scenario should be repeated enough times to assess variance. Keep build, topology, dataset, and configuration constant when comparing a single variable. Record run ID, config digest, and fault timeline.

## 8. Timeout Budget Analysis

Timeouts must be designed from the end-to-end request deadline. If an API has an 800 ms deadline, a single dependency call cannot be allowed to wait 1,500 ms before returning a response.

Illustrative budget example:

| Component | Budget |
|---|---:|
| Gateway and ingress network | 50 ms |
| Order API internal processing | 100 ms |
| Inventory call | 500 ms |
| Total reserve buffer | 150 ms |
| End-to-end deadline | 800 ms |

This is an illustrative budget. In practice, account for network, serialization, queueing, retries, and parallel or sequential processing steps. Dependency timeouts must be smaller than the request's remaining deadline, and nested timeouts must propagate deadlines or remaining budgets so each layer does not start an independent timer.

Questions to verify during testing:

- Does the timeout start when acquiring a connection or when sending the request?
- Is there pool wait time before sending?
- Does the timeout cover the response body or only the headers?
- Does the client apply separate timeouts for connect, read, and whole request?
- When the caller's deadline expires, is work in the dependency canceled?
- Do retries continue after the caller's deadline has expired?

A client-side timeout does not necessarily stop server-side processing. The request may keep running and holding resources in the dependency. Traces and metrics on both sides help detect abandoned requests that continue executing.

## 9. Retries and Load Amplification

Retries can help overcome transient errors, but when a dependency is already slow, retries multiply request volume and can prolong an incident.

Suppose each request is retried up to two times after the initial attempt. When the dependency is slow, one logical request can generate up to three physical requests. If both the client and API gateway retry, call volume can multiply further.

For example, with two layers each allowing up to three attempts, one operation can produce up to nine calls to the dependency if policies are nested without a shared limit.

Measure:

- Logical requests vs. physical dependency attempts.
- Retry rate and average attempts per request.
- Number of retries after timeout.
- Whether retries use exponential backoff and jitter.
- Whether there is a total deadline enforced across attempts.
- Whether non-retryable errors or non-idempotent operations are retried.

Do not retry a write operation without an idempotency key or mechanism guaranteeing no duplicate side effects. For latency failures, immediate retries typically increase pressure on an overloaded dependency. A sound policy requires bounded attempts, backoff, jitter, and a total deadline.

## 10. Bulkheads and Concurrency Limits

A bulkhead isolates resources dedicated to a dependency so it cannot consume the API's entire processing capacity. Concurrent requests to inventory can be bounded using a semaphore, a dedicated thread pool, or a dedicated connection pool depending on architecture.

When the dependency is slow:

- In-flight requests to inventory rise up to the limit.
- Excess requests can be rejected quickly or routed through a fallback.
- Endpoints independent of inventory retain resources to process traffic.
- Queues must be bounded; unbounded queues only delay resource exhaustion.

During testing, vary one bulkhead parameter at a time and measure trade-offs among throughput, rejection rate, latency, and resource usage. A limit set too low can throttle normal throughput; a limit set too high may fail to protect the system when the dependency stalls.

If using a dedicated thread pool, measure active threads, queue depth, rejected tasks, and wait time. If using virtual threads, you still need concurrency and connection limits to the dependency; virtual threads do not make the dependency faster and do not eliminate socket, pool, or downstream capacity limits.

## 11. Circuit Breakers and Fallbacks

A circuit breaker stops sending requests to a dependency that is repeatedly failing or too slow according to a defined policy. Typical states include:

- `CLOSED`: requests are allowed through and outcomes are recorded.
- `OPEN`: new requests are short-circuited during the wait period.
- `HALF_OPEN`: a limited number of probe requests are allowed to determine whether the dependency has recovered.

In the test, verify:

1. Error or slow-call thresholds are calculated accurately.
2. The breaker transitions to `OPEN` as configured.
3. Requests during `OPEN` do not continue waiting on inventory.
4. After the wait duration, `HALF_OPEN` allows only the limited number of probes.
5. Once the dependency is healthy, the breaker returns to `CLOSED`.
6. If probes fail, the breaker returns to `OPEN` per policy.
7. Independent endpoints continue serving normally.

A fallback is valid only when business requirements define it clearly. For example, the API may return order details without fresh stock status, accompanied by an "inventory unavailable" state. Do not turn a dependency failure into a fake success response that misleads the client into thinking stock was verified.

Fallbacks must be measured separately: fallback rate, data staleness, cache source, and operations rejected due to missing required data. If a fallback reads from cache, verify stale data behavior and maximum allowed age policies.

## 12. Example Java Client Structure

The example below illustrates how to organize a dependency adapter. Real APIs may use Spring `RestClient`, `WebClient`, Java `HttpClient`, or another library. Configure timeouts and pools at the HTTP client, then apply concurrency limits/circuit breakers at the appropriate layer.

    public final class InventoryGateway {
        private final InventoryHttpClient client;
        private final Semaphore permits;
        private final Duration timeout;

        public InventoryGateway(
                InventoryHttpClient client,
                int maxConcurrentCalls,
                Duration timeout) {
            this.client = client;
            this.permits = new Semaphore(maxConcurrentCalls);
            this.timeout = timeout;
        }

        public InventoryResult lookup(String sku) {
            boolean acquired = permits.tryAcquire();
            if (!acquired) {
                throw new DependencyCapacityException("inventory bulkhead full");
            }

            try {
                return client.lookup(sku, timeout);
            } finally {
                permits.release();
            }
        }
    }

This is simplified pseudocode. In a real application, ensure the timeout is actually enforced at the transport layer and the permit is held until the request completes or is canceled. If the client returns an asynchronous future or publisher, do not release the permit immediately after initiating the request; release it on completion, error, or cancellation.

Also distinguish the HTTP client timeout from the semaphore acquisition timeout. Waiting indefinitely for a permit can still hang requests before calling the dependency. You may use `tryAcquire` with a short timeout or reject immediately depending on policy.

## 13. Evaluating Impact and Reading Results

For each run, compare baseline, fault, and recovery across identical measurement windows.

| Metric | Baseline | During Fault | After Recovery |
|---|---:|---:|---:|
| API p50/p95/p99 | Measure | Measure | Measure |
| Inventory p50/p95/p99 | Measure | Measure | Measure |
| API throughput | Measure | Measure | Measure |
| API error rate | Measure | Measure | Measure |
| Dependency timeout rate | Measure | Measure | Measure |
| Retry attempts/request | Measure | Measure | Measure |
| In-flight dependency calls | Measure | Measure | Measure |
| Pool pending/active | Measure | Measure | Measure |
| Executor queue/rejections | Measure | Measure | Measure |
| CPU/heap/GC | Measure | Measure | Measure |
| Circuit breaker state | Measure | Measure | Measure |
| Control endpoint p95 | Measure | Measure | Measure |

Analysis questions:

- Did API p95 increase roughly by the latency added to the dependency, or much more due to queueing?
- Did p99 grow faster than p95, indicating tail latency or retries?
- Did throughput drop while in-flight requests increased?
- Did pool pending increase even when dependency service time was not yet excessive?
- Was the control endpoint affected by a shared thread pool, CPU, or connection pool?
- Did error rate rise due to timeouts, bulkhead rejections, circuit breaker short-circuits, or internal errors?
- After fault removal, did queues and in-flight requests return to baseline?
- Did any requests keep running after the caller had timed out?

If API latency grows much more than dependency latency, investigate pre-send wait times, queueing, retries, serialization, and the gateway. If the control endpoint also slows down, that indicates the slow dependency is consuming shared resources or putting pressure on the runtime.

## 14. SLIs/SLOs for the Practice Exercise

Select SLIs based on behavior that users or dependent systems actually perceive:

- Endpoint availability per eligible request definition.
- p95/p99 latency per time window.
- Dependency timeout rate.
- Rate of requests rejected by bulkheads or short-circuited by circuit breakers.
- Fallback rate and rate of responses containing stale data.
- Recovery time after fault removal.

Illustrative target examples:

- Order endpoint p95 does not exceed 500 ms in the 300 ms latency scenario if permitted by the service contract.
- Summary endpoint p95 does not increase beyond the defined variance threshold.
- Requests terminate within the configured deadline.
- No unbounded queue growth occurs.
- After fault removal, mandatory SLIs return to baseline within 2 minutes.

Do not copy illustrative thresholds into production. SLOs must derive from business needs and actual latency budgets. Evaluate each assertion independently; an endpoint can maintain availability while violating its latency SLO.

## 15. Verifying Recovery and RTO

The moment a fault is removed is not the moment the system has recovered. Define recovery completion explicitly, such as:

- Inventory p95 returns to the baseline band.
- API p95/p99 and error rate return within SLO.
- Circuit breaker transitions back to `CLOSED` per policy.
- In-flight requests and queue depth return to steady levels.
- Connection pool has no abnormal pending waiters.
- Control endpoint continues meeting SLO.
- No ongoing retry storms or abandoned requests remain.

Measure these milestones:

1. `T_fault_start`: fault is applied.
2. `T_degradation`: first SLI crosses threshold.
3. `T_fault_end`: fault is removed.
4. `T_dependency_recovered`: dependency returns to normal state.
5. `T_api_recovered`: API meets recovery criteria.
6. `T_stable`: metrics remain within the stable band across the confirmation window.

Recovery duration may be measured from `T_fault_end` to `T_stable` if that is the agreed operational definition. If RTO is measured from incident start, use the corresponding start milestone. Do not change definitions after viewing results.

## 16. Long-Duration Runs and Advanced Variants

After completing single-latency scenarios, expand testing:

- Hold latency over an extended duration to detect connection leaks or backlog accumulation.
- Inject jitter to simulate variable network conditions.
- Increase load while the dependency is slow.
- Restart an API replica while the dependency is slow.
- Have the dependency recover partially rather than switching abruptly from slow to normal.
- Test multiple endpoints sharing the dependency.
- Test one endpoint with fallback and one endpoint requiring dependency data.
- Repeat across multiple fault/recovery cycles to verify circuit breaker and pool resets.

Every long-duration run must monitor CPU, heap, GC, threads, sockets, pools, queues, and pending requests. Whenever an invariant is violated or resources exceed safe limits, stop the fault, save state, and preserve evidence for investigation.

Do not increase fault scenario complexity before obtaining a reliable baseline. When adding a new variable, hold other parameters fixed so results remain explainable.

## 17. Common Pitfalls

- Measuring only dependency duration without measuring end-to-end API duration.
- Measuring only p50 while ignoring p95/p99 and tail latency.
- Using different loads between baseline and fault runs.
- Omitting a control endpoint to detect cascading impact.
- Injecting latency into the wrong communication path.
- Failing to document whether delay is one-way or two-way.
- Setting timeouts longer than the request deadline.
- Unbounded retries or multi-layer retries without a shared budget.
- Allowing unbounded queues when the dependency is slow.
- Using a circuit breaker without testing its states and half-open transitions.
- Returning fallbacks as if dependency data had been verified.
- Releasing bulkhead permits before asynchronous requests actually complete.
- Measuring only breaker state without measuring short-circuited requests and error rates.
- Ending the test immediately upon fault removal without waiting for metrics to stabilize.
- Failing to save config digest, fault timeline, and build SHA.
- Drawing conclusions about tail latency percentiles from a single run.
- Failing to clean up faults when the runner is canceled or errors out.

## 18. Execution Checklist

**Before running**

- [ ] Identify API, dependency, and control endpoint.
- [ ] Record build, topology, client configuration, and SLOs.
- [ ] Select workload, dataset, seed, and iteration count.
- [ ] Define metrics, traces, logs, and correlation IDs.
- [ ] Define fault target, latency, jitter, duration, and heal behavior.
- [ ] Define timeout budget, retry, bulkhead, and circuit breaker policies.
- [ ] Set safety limits and a kill switch.

**During the run**

- [ ] Warm up and confirm a stable baseline.
- [ ] Keep load identical when applying the fault.
- [ ] Confirm the fault affects the intended dependency.
- [ ] Record latency, throughput, errors, pools, queues, and JVM metrics.
- [ ] Monitor the control endpoint.
- [ ] Verify timeouts, retries, and fallbacks.
- [ ] Record timestamps of fault, degradation, and recovery.

**After the run**

- [ ] Remove the fault and verify cleanup.
- [ ] Wait for SLIs to stabilize across the confirmation window.
- [ ] Compare baseline, fault, and recovery.
- [ ] Check for requests still executing after timeout.
- [ ] Verify queues, pools, threads, and breaker return to normal.
- [ ] Compute recovery duration per the RTO definition.
- [ ] Save logs, metrics, traces, run ID, and config digest.

## 19. Result Report Template

| Field | Content |
|---|---|
| Test ID / Run ID | Run identifier |
| Service build | Commit SHA and image digest |
| Dependency | Name, version, and topology |
| Endpoint | Faulted endpoint and control endpoint |
| Workload | Arrival rate, mix, seed, warm-up, and duration |
| Baseline | Latency, throughput, error rate, and resources |
| Fault | Target, delay, jitter, duration, trigger, and heal |
| Client policy | Timeout, retry, pool, bulkhead, and breaker |
| Fault result | API/dependency p50, p95, p99, errors, and in-flight |
| Resource impact | CPU, heap, GC, threads, queues, and connection pool |
| Isolation | Degree of impact on the control endpoint |
| Recovery | T_fault_end, T_dependency_recovered, T_api_recovered, T_stable |
| SLO/RTO | Assertions, thresholds, results, and calculation method |
| Evidence | Dashboards, traces, logs, fault controller output |
| Conclusion | PASS/FAIL/INVALID per assertion |
| Follow-up | Configuration changes or follow-up experiments needed |

A run must be marked `INVALID` if it cannot be proven that the fault applied to the right target, if the baseline workload was unstable, if telemetry was severely missing, or if cleanup could not be verified. `FAIL` means the test was valid but the system failed one or more assertions.

## Conclusion

Measuring the impact of a slow-responding dependency requires observing the entire request path and shared resources within the Java API. A baseline, reproducible workload, controlled fault injection, and instrumentation across the API, HTTP client, dependency, and JVM help determine where latency originates and how it propagates.

Timeout budgets, bounded retries, bulkheads, circuit breakers, and fallbacks can mitigate impact, but they must be verified with data. A test is complete only when the fault has been removed, SLIs have returned to target, queues and pools have stabilized, the control endpoint remained protected, and recovery time has been measured against an explicit definition. The report must preserve the run ID, build/config version, fault timeline, metrics, traces, and cleanup evidence so results can be reproduced and compared in subsequent test runs.
