# Injecting Slow Downstream, Disconnect, and Timeout Faults

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation lifecycles, timeouts, and load limits; monitor JVM/container metrics; and handle bottlenecks or leaks. A service may perform smoothly when dependencies are healthy yet exhaust threads, connections, or memory when downstream services slow down, drop connections, or stop responding. Load testing must therefore proactively inject faults at dependencies to confirm timeouts, cancellation, retries, circuit breakers, backpressure, and cleanup work together.

Fault injection must answer concrete questions: when the database slows down, an HTTP dependency resets sockets, or a broker fails to reply before the deadline, does the service hold resources indefinitely? Do retries amplify load? Do critical requests retain capacity? And how does the system recover once the dependency returns to health?

## 1. Objectives of Downstream Fault Injection

Inject controlled faults to validate these properties:

- Requests finish within committed deadlines.
- Threads/workers are never held indefinitely by blocking calls.
- Connection leases, sockets, buffers, and semaphores follow proper release lifecycles.
- Retries are bounded with backoff and jitter; they do not multiply load while dependencies are failing.
- Circuit breakers or bulkheads isolate failures by destination.
- Queues and in-flight work do not grow without bound.
- Load shedding preserves capacity for critical workloads.
- Once faults are removed, clients/pools and the service recover without unexpected restarts.

Fault injection is not meant to prove the service always succeeds. When downstream cannot serve traffic, the right outcome may be failing fast, returning a semantically clear error, or durably deferring work per contract.

## 2. Distinguishing Downstream Fault Types

| Fault | Manifestation | What to verify |
|---|---|---|
| Increased latency | Connection succeeds but responses are slow | Deadline propagation, pool occupancy, tail latency |
| Connection refused | TCP connect immediately rejected | Connect error handling, retry budget, breaker |
| Connection reset | Socket reset by peer/proxy | I/O exception handling, lease cleanup, retry semantics |
| Packet blackhole | No response and no FIN/RST | Connect/read timeouts, cancellation, FD release |
| Half-open/partial close | One direction of data transfer interrupted | Read/write timeouts and protocol handling |
| DNS failure/slow resolution | Resolution fails or stalls | DNS timeout/cache behavior, overall deadline |
| TLS handshake delay/failure | Slow handshake or cert/protocol error | Handshake timeout, CPU, socket cleanup |
| Pool exhaustion | Cannot acquire connection/stream slot | Acquire timeout, pending queue cap, admission |
| Slow response body | Headers arrive, body stalls or streams slowly | Body/read deadline, stream cancellation |
| Partial response | Truncated body or malformed protocol frame | Decoder error handling, retry safety, partial result cleanup |
| Downstream overload | 429/503 or growing dependency-side queues | `Retry-After`, backoff, load shedding |

Do not collapse all scenarios into a single timeout test. Connect timeout, pool acquire timeout, TLS handshake timeout, response/read timeout, and end-to-end deadline can fail at different stages.

## 3. Placing Faults at the Right Boundary

Faults can be injected at multiple layers:

```text
Application
   |
   v
HTTP/JDBC/Broker client
   |
   v
Fault proxy / test stub / network namespace
   |
   v
Downstream test service
```

- **Stub/mock:** suitable for testing retry logic, status codes, and response delays in unit/component tests.
- **Fault proxy:** injects latency, bandwidth caps, resets, or timeouts between the client and test dependency.
- **Network emulation:** simulates packet loss, delay, reordering, or blackholes at the network layer; requires an isolated environment and appropriate privileges.
- **Dependency test instance:** simulates slow queries, lock contention, pool saturation, or broker lag inside the dependency itself.

The fault must sit on the actual traffic path used by the client. If the application bypasses the proxy via another address, the test will not actually inject the fault.

## 4. Choosing Tools by Test Layer

| Tool/approach | Best suited for | Notes |
|---|---|---|
| In-test mock/stub | Controlled status codes, exceptions, delays | Does not fully simulate TCP/TLS/pool behavior |
| WireMock or HTTP test server | HTTP latency, slow response bodies, status/errors | Tests timeouts in the real client |
| Toxiproxy or equivalent fault proxy | TCP latency, bandwidth, resets, timeouts | Proxy itself becomes a component to monitor |
| Test database/proxy | Query delays, connection drops, pool behavior | Use test data and schemas |
| Broker test cluster | Consumer pauses, broker unavailability, ack delays | Verifies redelivery and offset semantics |
| Network namespace / `tc netem` | Packet delay/loss/reordering | Requires network privileges; use only on test namespaces/hosts |

Pick the simplest tool that still produces the exact failure mode. A mock throwing `SocketTimeoutException` can test exception-handling branches, but does not prove real sockets/connection pools are released properly during a peer blackhole.

## 5. Safety During Fault Injection

Fault injection can disrupt an entire environment if a proxy or network rule targets the wrong scope. Before each run:

1. Use staging, ephemeral environments, or an approved canary.
2. Restrict targets using the test dependency's hostname/port.
3. Confirm nothing points to production databases, brokers, or live APIs.
4. Document how to disable faults and roll back network rules.
5. Set automatic expiration timers on faults if the tool supports it.
6. Bound concurrency, duration, request rate, and test data.
7. Set stop conditions based on error rate, resource headroom, and SLOs.
8. Assign a test owner to watch dashboards throughout the run.

Never apply `tc netem`, firewall drops, or proxy toxics to shared hosts/interfaces without network namespace isolation. Never use production data with real side effects; prefer dedicated accounts, schemas, and topics.

## 6. Establishing a Baseline Before Injecting Faults

Run a healthy workload first to capture a baseline:

- Request arrival rate and successful throughput.
- p50/p95/p99 latency per endpoint.
- Process/container CPU and throttling.
- Heap used/post-GC occupancy, allocation rate, RSS/direct memory.
- Platform/virtual threads, executor active/queued/rejected.
- Connection pool active/idle/pending/acquire wait.
- Socket/FD counts and connection creation rate.
- Retry attempts, breaker state, and timeout counts.
- Downstream latency/error rates.

The baseline must use the same payloads, concurrency, pool sizes, replica count, and workload mix as the fault run. If the baseline is unstable, fault test results become hard to interpret.

## 7. Designing Workload and Test Matrix

Each test case should record:

- Target dependency and protocol.
- Fault type, direction, and intensity.
- Percentage of affected requests.
- Duration and ramp-up/ramp-down.
- Request rate/concurrency and payload size.
- Configured timeouts/deadlines.
- Expected client outcome.
- Expected resource bounds.
- Recovery behavior after removing the fault.

Example matrix:

| Scenario | Fault injection | Expected behavior |
|---|---|---|
| S1 – Slow response | Add fixed 200 ms latency | Requests succeed if deadline suffices; pool wait stays bounded |
| S2 – Tail latency | 5% of requests delayed 3–5 s | p99 rises within bounds; expired deadlines cancel and release |
| S3 – Connect refused | Reject TCP connect | Fails fast; retries are bounded |
| S4 – Reset after accept | Reset socket after accept | Client handles I/O error; leases returned/evicted cleanly |
| S5 – Blackhole | Drop traffic without response | Timeouts trigger per budget; workers/FDs not held indefinitely |
| S6 – Slow body | Return headers then stream body slowly | Read/body deadlines enforced |
| S7 – Pool saturation | Dependency holds connections long | Acquire timeout triggers; pending queue stays bounded |
| S8 – Recovery | Remove fault after an interval | Breaker closes cleanly; latency and pool return to baseline |

Do not enable all faults simultaneously on the first pass. Vary one parameter per run to see which mechanism produces which outcome.

## 8. Injecting Fixed Downstream Latency

Fixed latency validates timeout budgets and pool hold times. For example, if a dependency normally responds in 30 ms, the fault proxy adds 250 ms.

Check:

- Is client timeout greater than the new latency plus network/processing budget?
- How much longer are connection leases held?
- Does required concurrency increase proportionally with service time?
- Do queue age and pool pending grow even when arrival rate is unchanged?
- Do p95/p99 stay within SLO, or are requests rejected cleanly when unserviceable?

Do not measure only average latency. A slow dependency extends connection lease duration; by Little's Law, active concurrency can climb near `arrival rate × service time` even at fixed arrival rate.

## 9. Injecting Tail Latency and Latency Distributions

Real downstream services rarely slow down uniformly. A small subset of requests can stretch for seconds due to GC, locks, disk I/O, or queueing.

Tests should include a distribution such as:

- 90% of responses within 40 ms.
- 9% of responses within 300 ms.
- 1% of responses at 3 s or past deadline.

This is an illustrative profile, not a universal target. Choose distributions based on dependency SLOs and historical failures.

Watch p50/p95/p99, timeout rate, request concurrency, connection hold duration, and queue age. A healthy average can conceal a p99 that triggers cascading timeouts.

## 10. Injecting Connection Refused

Connection refused typically occurs when a port is not listening or a proxy actively rejects connections. This is a fast failure, unlike a blackhole.

Check:

- Does the client classify connect exceptions properly?
- Are retries bounded by operation/deadline?
- Does the circuit breaker open on sustained failures?
- Does the client repeatedly open new connections, causing a SYN/handshake storm?
- Does the pool evict bad connections and recover when the destination resumes?

Do not retry connection refused in a tight loop without delay. Backoff and jitter prevent synchronized reconnect waves across replicas.

## 11. Injecting Connection Reset

Resets can occur before sending the request, mid-body transmission, after server processing before the response arrives, or mid-response body.

Test each timing because semantics differ:

- Reset before the server receives the request: retrying may be safe depending on the operation.
- Reset after the server received the request while the client lacks the outcome: side effects may have already occurred.
- Reset mid-response body: response is incomplete; must never be treated as success.

For write operations, retrying after a reset requires an idempotency key or deduplication contract. Never assume a network exception guarantees the downstream did not execute side effects.

## 12. Injecting Packet Blackholes

Blackholes drop packets without sending RST or FIN. The client does not receive an immediate error; detection depends on connect/read timeouts, TCP retransmissions, and client implementation.

This is a critical test for catching calls that hang past deadlines. Check:

- Connect timeout for SYN/handshake.
- Read/response timeout when responses never arrive.
- Overall deadline for the entire operation.
- Whether cancellation actually closes/aborts the underlying socket exchange.
- Whether threads, connection leases, and in-flight counters drop after timeout.

Blackholes differ from resets: resets usually fail fast; blackholes test timeouts and resource retention.

## 13. Injecting Slow Response Bodies

A server can send response headers quickly and then stream body chunks slowly or stall mid-stream. A response timeout covering only until headers arrive may fail to bound body reading time.

Test:

- Header delays.
- Inter-chunk delays.
- Body stalls after a few bytes.
- Body truncation before Content-Length.
- Streams lasting longer than the overall deadline.

Verify the client closes the response body/stream on timeout and returns the connection to the pool or evicts the bad socket per contract. Never allow an unconsumed/unclosed response body to hold a connection lease after the caller abandons the request.

## 14. Distinguishing Timeouts by Stage

| Timeout | Bounded stage | Example failure |
|---|---|---|
| DNS timeout | Hostname resolution | Slow/unresponsive DNS server |
| Connect timeout | TCP connection setup | SYN blackhole or connect refused |
| TLS handshake timeout | TLS negotiation | Slow peer or stalled handshake |
| Pool acquire timeout | Waiting for connection/stream slot | Pool exhausted |
| Write timeout | Sending request/body | Peer not reading or network congestion |
| Read/response timeout | Waiting for response or next byte | Slow downstream processing/body stall |
| Overall deadline | Entire operation across all stages | Total elapsed time exceeds caller budget |

Client libraries may name timeouts differently or combine stages. Read the exact contract for your library version and test it with fault injection; do not infer semantics solely from property names.

## 15. End-to-End Deadlines and Timeout Budgets

Per-hop timeouts must not sum to exceed the caller's deadline. An operation consumes time across queueing, pool acquisition, DNS, connect, TLS, write, server processing, read, and cleanup.

\[
T_{remaining} = D_{absolute} - now_{monotonic}
\]

The budget for a downstream call should be what remains after prior stages plus a reserve for response handling and cleanup. When remaining deadline is insufficient, fail fast rather than starting a new call.

Never reset the full timeout on each retry or each hop. Propagate relative timeouts or absolute deadlines per protocol contract; each process uses its local monotonic clock to track elapsed time.

## 16. Timeouts Must Release Resources

A timeout is useful only if it triggers real cancellation and cleanup:

- Cancel the future/call via the client API.
- Close or evict the connection if protocol state is no longer reusable.
- Release semaphores/connection leases only when the operation actually finishes.
- Close response bodies and streams.
- Cancel timers and callbacks that are no longer needed.
- Delete/roll back temporary buffers or files according to ownership.
- Decrement in-flight counters and record timeout metrics.

A caller timing out does not prove the worker or I/O has stopped. If the worker still uses the connection, releasing the permit early breaks concurrency caps. Measure cancellation completion time and resource release latency.

## 17. Retries Under Downstream Failure

Retries add load when dependencies are weak. Tests must verify:

- Retries trigger only for retryable exceptions/status codes.
- Attempt count is capped.
- Backoff increases progressively with jitter.
- Retry budgets exist per operation/tenant/destination.
- Remaining deadline is sufficient before starting a new attempt.
- Connection leases or workers are not held idle during backoff.
- Idempotency protects operations with side effects.
- `Retry-After` is respected when required by contract.

Never retry local pool-acquire timeouts indefinitely: that may reflect internal saturation. Never treat business 4xx errors or validation failures as transient errors.

## 18. Testing Retry Amplification

Suppose each request allows up to 3 attempts. If a replica receives 500 requests/s and every request exhausts all 3 attempts, downstream can receive up to 1,500 attempts/s from a single replica in the worst case. Across multiple replicas, amplification is even larger.

In tests:

1. Inject 503/reset errors at a chosen rate.
2. Measure logical request rate and downstream attempt rate separately.
3. Inspect the distribution of attempt counts per request, not just the mean.
4. Check whether backoff/jitter avoids synchronized retries.
5. Verify deadlines prevent the final retry from starting without budget.
6. Verify retry budgets cut amplification before overloading the dependency.

Metrics should include `logical_requests`, `downstream_attempts`, `retries`, `retry_exhausted`, and `retry_delay` with bounded label cardinality.

## 19. Circuit Breakers in Fault Tests

Circuit breakers typically have three states:

- **Closed:** allows calls and observes failures.
- **Open:** fails fast or returns fallback without calling the dependency.
- **Half-open:** allows a limited number of probes to test recovery.

Test:

1. Dependency healthy, breaker closed.
2. Inject sustained latency/errors sufficient to trip the breaker.
3. Confirm new calls fail fast without occupying the connection pool.
4. Hold the fault during the open period.
5. Remove the fault, wait out the open duration, and verify half-open sends only bounded probes.
6. When probes succeed, the breaker closes and traffic ramps back up.
7. If probes fail, the breaker returns to open per policy.

Never use a circuit breaker as a substitute for timeouts. Hanging calls still require timeouts/cancellation; breakers typically evaluate completed call outcomes.

## 20. Bulkheads and Per-Destination Isolation

Inject faults into one dependency to confirm other workloads stay functional:

- Destination A slows down; destination B retains normal latency and throughput.
- JDBC pool exhausts; health/control-plane endpoints and non-DB APIs still respond.
- Bulk exports slow down; interactive requests retain their share of workers/connections.
- One tenant triggers a retry storm; other tenants' quotas remain protected.

Measure executor active/queued counts, per-destination permits, connection pools, rejections, and latency by route. If every request shares a single executor/connection pool, a circuit breaker alone may not provide adequate isolation.

## 21. Connection Pool Exhaustion

Hold connections in the downstream test server longer than normal or shrink max pool size in the test environment to force saturation.

Check:

- Active/idle/pending connections.
- Acquire latency and timeout counts.
- Max lifetime/idle timeout and validation behavior.
- Connection leak detection if supported by the pool.
- Whether request timeouts cancel underlying queries/calls.
- Whether the pool stays within max connections during reconnect storms.

Pool pending queues must be bounded. Enlarging max pool size is not the default fix: the database may tolerate fewer connections than clients want to open.

## 22. Slow Database Queries, Locks, and Transaction Timeouts

Faults can be injected inside a test DB instance:

- Controlled query delays.
- Row/table locks forcing queries to wait.
- Long-running transactions.
- Connection termination mid-query.
- DB restart/failover.

Verify statement/query timeouts, transaction deadlines, connection lease duration, rollback behavior, and pool return/eviction. After a client times out, the database query may keep executing unless the driver/server cancels it; measure server-side active queries to confirm.

Never run broad locking queries or destructive load tests on production databases.

## 23. HTTP Dependencies Returning 429/503

HTTP 429 typically signals quota/rate limits; 503 typically signals temporary lack of capacity. Fault tests should verify:

- The client classifies status codes per API contract.
- `Retry-After` is parsed and honored when present.
- Backoff/jitter and retry budgets operate properly.
- Requests do not retry once deadlines expire.
- Circuit breakers and load shedding coordinate without forming retry loops.
- Response bodies are consumed/closed so connections are not held.

Do not retry all 5xx codes identically when the contract distinguishes permanent from transient failures. Non-idempotent operations must fail clearly rather than retrying automatically.

## 24. DNS Failures and Endpoint Rotation

Inject DNS NXDOMAIN, SERVFAIL, delays, or IP rotation in tests to verify:

- DNS resolution timeout and retry policy.
- Negative caching and TTL behavior.
- Whether connection pools retain stale connections to old endpoints.
- Whether the client refreshes endpoints after failover.
- Whether DNS retries trigger thread/socket storms.

DNS resolution can execute outside the request path or use caches; check the actual behavior of your resolver/JDK/client. Never assume changing a DNS record immediately swaps sockets already held in a pool.

## 25. TLS Handshake and Certificate Failures

TLS tests can cover slow handshakes, peer disconnects mid-handshake, expired/untrusted certificates, and protocol/cipher mismatches.

Check:

- TLS handshake timeout fits inside the overall deadline.
- Sockets close when handshakes fail.
- Certificate/configuration errors are not retried indefinitely like transient network errors.
- CPU and thread usage stay bounded during slow handshakes.
- Truststore/certificate rotation follows a clean lifecycle.

Never downgrade verification or disable TLS validation just to make tests pass. Use dedicated test certificates/CAs for test environments.

## 26. Slow or Disconnected Brokers

For message brokers, inject broker unavailability, publish ack delays, consumer fetch stalls, or connection resets.

Check:

- Producer send timeouts and delivery confirmation.
- Consumer poll/fetch timeouts and heartbeat behavior.
- In-flight message caps and prefetch limits.
- Ack/offset commits happen only after durable processing.
- Rebalances/reconnects do not mishandle duplicates.
- Retries/DLQs and backoff are bounded.
- Queue lag and disk retention do not grow without bound.

Broker clients often use dedicated background threads and connections. Measure thread/FD/pool metrics both during faults and after recovery.

## 27. Fan-Out and a Single Slow Dependency

A request calling multiple downstream services may complete under an all-required, quorum, or partial-result policy. When one branch slows down:

- Branch deadlines must not exceed the request deadline.
- Unneeded branches are canceled once response criteria are met.
- Results/buffers from slow branches are not retained indefinitely.
- Slow branches do not retry after the caller's deadline expires.
- Optional enrichments can be dropped to preserve the core response.

Test scenarios with one slow branch, multiple slow branches, one reset branch, and one erroring branch. Confirm cancellation genuinely reaches the transport layer and in-flight counts drop.

## 28. Queue Buildup When Downstream Slows

By Little's Law:

\[
L = \lambda W
\]

Where `L` is average operations in the system, `lambda` is arrival rate, and `W` is average time in the system. If downstream latency jumps 10x while arrival rate stays fixed, in-flight work can rise nearly 10x until hitting caps.

Tests must verify:

- Queue capacity and queued bytes have hard bounds.
- Admission rejects/defers when pool/worker capacity is exhausted.
- Oldest queue age is monitored.
- Backpressure propagates toward producers/ingress.
- Stale work past deadline is dropped/canceled.
- Best-effort traffic is shed before critical workloads per policy.

Do not let unbounded queues mask saturation by trading latency for memory growth.

## 29. Monitoring Resources Throughout Fault Runs

Collect along a shared timeline:

| Resource | Metrics | Expectation to validate |
|---|---|---|
| CPU | Process cores, cgroup usage/throttling | No unbounded growth from retries/reconnects |
| Heap | Used, post-GC live set, allocation rate | No leaks across failed requests |
| Direct/native memory | Buffer capacity, RSS, NMT if available | Buffers released after timeouts |
| Threads | Active/platform/carrier threads, executor queues | No unbounded thread creation per retry |
| FDs/sockets | Open FDs, socket states, connection creation | Reset/timed-out connections cleaned up |
| Connection pool | Active/idle/pending/acquire wait | Active leases drop after completion/cancel |
| Queue | Depth, bytes, oldest age | Bounded and drains once fault clears |
| Retries/breaker | Attempts, retry budget, state | Bounded amplification |
| User impact | Throughput, p95/p99, errors, deadline exceeded | Failures bounded per contract |

Organize dashboards by destination and workload class. Avoid request IDs, raw user IDs, or dynamic URLs as labels that cause cardinality explosions.

## 30. Assertions for Every Fault Scenario

Every test should assert at four levels:

1. **Functional:** callers receive success, partial results, or errors matching contract.
2. **Timing:** operations finish within defined deadlines/tolerances.
3. **Resource:** active leases, threads, FDs, buffers, and queues return to baseline or an explained plateau.
4. **Recovery:** after fault removal, successful throughput and latency recover within expected time.

Do not assert only status codes. A test returning HTTP 504 while leaving connection leases and workers dangling forever is a failing test.

## 31. Example Test Harness Simulating Latency and Disconnects

JUnit pseudocode illustrating assertions; `FaultProxy` is an adapter to a proxy/test server capable of adding latency and resetting sockets:

```java
@Test
void slowDownstreamRespectsDeadlineAndReleasesLease() {
    faultProxy.setLatency(Duration.ofSeconds(2));
    Duration callerBudget = Duration.ofMillis(300);

    long started = System.nanoTime();
    assertThrows(DownstreamTimeoutException.class,
        () -> service.callDependency(callerBudget));
    Duration elapsed = Duration.ofNanos(System.nanoTime() - started);

    assertTrue(elapsed.compareTo(Duration.ofMillis(500)) < 0);
    await().atMost(Duration.ofSeconds(2)).untilAsserted(() -> {
        assertEquals(0, metrics.activeDownstreamLeases());
        assertEquals(0, metrics.inFlightCalls());
    });
}

@Test
void resetConnectionDoesNotLeakPoolLease() {
    faultProxy.resetAfterAccept();

    assertThrows(IOException.class, () -> service.callDependency());
    await().atMost(Duration.ofSeconds(2)).untilAsserted(() ->
        assertEquals(0, metrics.activeDownstreamLeases()));
}
```

This is pseudocode: exception names, proxy APIs, Awaitility, and metric accessors depend on your test stack. Tests should await asynchronous cleanup with a timeout rather than using fixed sleeps. In the reset scenario, the exception type and retry eligibility depend on when the reset occurs and operation idempotency.

## 32. Example Load Matrix Combined with Faults

Run the same baseline workload across concurrency levels:

| Concurrency | Healthy downstream | 10% latency spike | 100% blackhole |
|---:|---|---|---|
| 10 | Measure throughput/latency | Verify single-request timeout | Verify fail fast/deadlines |
| 50 | Verify pool/worker sizing | Verify tail latency and queues | Verify caps and rejections |
| 100 | Find saturation threshold | Verify backpressure/load shedding | Verify resources do not exhaust |
| 200 | Run only if capacity plan allows | Measure degradation/recovery | Run only in hard-capped test environments |

Concurrency figures are examples; substitute levels appropriate for your service. Never step up load if the prior step hit hard limits or stop conditions.

## 33. Fault Duration and Recovery Phase

Tests do not end when faults are injected. Recovery must be measured:

1. Warm-up and stable baseline.
2. Ramp to target workload.
3. Enable fault for a defined duration.
4. Hold load during fault to observe steady degradation.
5. Remove fault.
6. Continue load to observe reconnects, pool refill, breaker half-open/closed transitions, and queue drain.
7. Reduce load and verify resources return to baseline.

Connection pools can trigger a reconnect burst upon recovery. Cap connection creation rates and apply jitter so a newly recovered dependency is not immediately overloaded again.

## 34. Recovery Criteria

Define before running:

- Error/timeout rates return to baseline or SLO.
- Successful throughput recovers.
- p95/p99 stabilize within the observation window.
- Breakers transition back to closed per policy.
- Connection pool pending drops and active/idle stabilize.
- Queue depth/oldest age drop back to normal levels.
- Retry attempts are no longer abnormally elevated above logical requests.
- Heap/RSS/direct memory and FD/thread counts stop climbing.

Do not mark recovery complete merely because the proxy cleared the fault. The service may still hold stale connections, open breakers, retry backlogs, or accumulated queues.

## 35. Soak Tests and Repeated Fault Cycles

Run repeated fault cycles to uncover cumulative resource leaks:

- Multiple slow-response cycles.
- Multiple reset/reconnect cycles.
- Repeated timeout-then-recovery cycles.
- Repeated broker disconnects/rebalances.
- Pool saturation followed by drain.

Between cycles, compare baselines for FDs, threads, post-GC heap, direct buffers, connection counts, and queues. If each cycle ends at a higher resource level unexplained by legitimate workload retention, investigate leaks or pool recreation.

## 36. Fault Tests for Idempotency and Side Effects

Network failures can happen after the downstream commits a side effect yet before the caller receives the response. Test:

1. Downstream executes a write/commit.
2. Fault proxy drops/resets the response before the client receives it.
3. Client times out or retries.
4. Confirm idempotency keys/deduplication prevent duplicate side effects.
5. Verify the caller observes a deterministic final state.

Never retry write operations based solely on exceptions. When outcomes are ambiguous, use operation IDs/status lookups or idempotent API contracts.

## 37. Fault Tests and Distributed Tracing

Traces should distinguish durations for:

- Pre-call queue wait.
- Pool acquire wait.
- DNS/connect/TLS.
- Request write.
- Downstream processing.
- Response first byte/body read.
- Retry backoff and attempts.
- Cancellation/cleanup.

Downstream call spans should carry normalized destination/service names, attempt numbers, and error categories—never payloads or secrets. If using tail sampling, ensure the trace collector does not become a bottleneck under overload tests.

## 38. Checking Timeouts Across Different Clients

Do not assume HTTP, JDBC, and brokers share identical semantics:

| Client | Timeouts to inspect | Cleanup to verify |
|---|---|---|
| HTTP | Connect, TLS, response/read, call deadline | Cancel exchange, close body, release/evict connection |
| JDBC | Pool acquire, login/connect, statement/query, transaction | Cancel statement if supported, rollback, return/evict connection |
| Redis/cache | Connect, command/socket read, pool acquire | Cancel command, release connection, reconnect policy |
| Broker producer | Send/ack/delivery timeout | Pending future cleanup, retry/DLQ policy |
| Broker consumer | Poll/fetch, processing deadline, heartbeat/session | Pause intake, ack/commit ordering, redelivery |

Read your driver/client version docs and test empirically. JDBC `Statement.setQueryTimeout()` does not necessarily bound DNS/connect/login or pool acquisition; separate timeouts must cover those stages.

## 39. Testing Timeouts During Process Shutdown

Slow downstream faults can coincide with deployments/termination. Test:

- SIGTERM while downstream calls are hanging.
- Admission closes and new requests are rejected.
- Existing calls continue within the drain budget.
- Client cancellation fires when the deadline expires.
- Executor workers exit or report unfinished tasks.
- Shared pools close only after callers finish using them.

This validates how timeouts, cancellation, and graceful shutdown coordinate; individual timeouts may work while the overall lifecycle fails if shutdown closes pools prematurely.

## 40. Stop Conditions and Rollback

Abort the test immediately if any of these occur:

- Production endpoints or out-of-scope dependencies are impacted.
- CPU, memory, FDs, PIDs, or disk hit hard limits.
- Error rate/latency crosses agreed stop thresholds.
- Queues or retry attempts grow uncontrollably.
- Fault proxy/test dependency fails to recover on its own.
- No operator is watching or test traffic cannot be identified.

Roll back in order:

1. Stop generating new test requests.
2. Remove fault rules/proxy toxics.
3. Wait for in-flight requests to time out/cancel within budget.
4. Confirm proxy and dependencies accept healthy traffic again.
5. Check connection pools for stale/broken connections and reconnects.
6. Confirm queues/retry backlogs drain within bounds.
7. Collect final metrics and clean up test resources.

## 41. Reporting Test Results

Each run should save:

- Build/version/config and replica topology.
- Workload profile, concurrency, request rate, and payload distribution.
- Fault location/type/intensity/duration.
- Timeout/deadline/retry/breaker configuration.
- Baseline, fault, and recovery metrics.
- Throughput, p50/p95/p99, errors, and deadlines exceeded.
- Peak CPU/heap/RSS/direct memory/threads/FDs/connections/queues.
- Retry amplification and circuit breaker transitions.
- Resource cleanup time and recovery time.
- Assertion pass/fail outcomes, deviations, and follow-up owners.

Never write just "test passed." State clearly at which layer faults were injected, what share of requests experienced them, and which metrics prove resources were released.

## 42. Review Checklist

When reviewing fault-injection load tests, verify:

1. Were faults injected along the real network/client/dependency path?
2. Is the target an isolated test environment with a rollback plan?
3. Are baseline and workload mix stable?
4. Were both fixed latency and tail latency tested?
5. Were refused, reset, blackhole, slow body, and partial response tested separately?
6. Were connect, pool acquire, TLS, read, and overall deadlines tested individually?
7. Do timeouts genuinely cancel I/O and release resources?
8. Are retry budgets/backoff/jitter/idempotency verified?
9. Do circuit breakers/bulkheads/load shedding work properly?
10. Do queues, threads, FDs, buffers, and connections have hard bounds?
11. Do per-destination metrics show resource usage and hold times?
12. Does recovery after fault removal show controlled reconnect ramp-up and queue drain?
13. Do soak/repeated cycles detect cumulative resource leaks?
14. Were stop conditions and rollback defined upfront?
15. Do artifacts/reports include full baseline, fault, and recovery evidence?

## 43. Key Takeaways

- Inject downstream faults to verify timeouts, cancellation, retries, breakers, backpressure, and resource cleanup under load.
- Distinguish latency, refused, reset, blackhole, slow body, partial response, and pool exhaustion.
- Faults must sit on the real traffic path; mock exceptions cannot fully replace network faults.
- Connect, TLS, pool acquire, write, read, and overall deadlines are distinct budgets.
- A timeout is complete only when I/O/tasks are canceled and resources are returned to their owners.
- Retries require deadlines, attempt caps, backoff, jitter, budgets, and idempotency for side effects.
- Circuit breakers do not replace timeouts; bulkheads protect unrelated destinations from slow dependencies.
- Downstream latency lengthens connection/worker hold times and grows queues per Little's Law.
- Measure active/pending pools, threads, FDs, direct buffers, queue age, retries, and user-facing p99 on a shared timeline.
- Test recovery after removing faults; pool reconnects or retry backlogs can cause a secondary overload.
- Run soak/repeated cycles to catch cumulative leaks.
- Inject faults only in isolated environments with explicit stop conditions and rollback procedures.

Injecting slow downstream, disconnect, and timeout faults proves that a service protects its resources under unreliable dependencies. By testing both failure and recovery, measuring resource hold times, and proving cancellation/cleanup, teams can confirm that CPU, memory, threads, sockets, connection pools, and queues remain bounded even when downstream services degrade.
