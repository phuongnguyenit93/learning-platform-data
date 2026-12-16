# Distinguishing Connect, Read, and Resource-Wait Timeouts

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish between timeouts when establishing a connection, timeouts when waiting for response data, and timeouts when waiting to acquire an internal resource.
- Identify which layer along the request path a timeout occurred in: DNS, TCP/TLS, connection pool, queue, database, dependency, or client.
- Understand the semantics and limits of connect timeout, read/socket timeout, pool acquisition timeout, and end-to-end deadline.
- Design consistent time budgets across the caller, service, and dependency.
- Distinguish errors where the request was definitely not sent from unknown outcomes caused by a timeout after the provider may have processed it.
- Build fault injection and tests to verify each timeout type, resource release capability, and safe retry behavior.
- Collect metrics, logs, and traces sufficient to identify bottlenecks and evaluate SLIs/SLOs.

## 1. Why Timeout Types Must Be Distinguished

A request passes through multiple steps before completing. A client may need to resolve DNS, open a TCP connection, negotiate TLS, acquire a connection from a pool, send the request, wait for server processing, read the response, and potentially wait on another dependency or queue. Each step can be slow for a different reason.

If everything is reported under a generic error such as `timeout`, operations teams struggle to determine whether to troubleshoot DNS/network, connection pools, the server, the database, or a dependency. Misconfigured timeouts can also amplify small failures: requests hold threads and connections for too long, callers retry, in-flight requests increase, and the system becomes even more overloaded.

The three groups to distinguish in this lesson are:

- **Connect timeout:** failed to establish a connection to the endpoint within the allowed time limit. Depending on the client, DNS lookup and TLS handshake time may be measured separately or included as part of the connection process.
- **Read timeout:** a connection was established and the request may have been sent, but the client did not receive subsequent data within the allowed read time limit. Some APIs define this timeout as the silence interval between reads rather than the total time for the entire response.
- **Resource-wait timeout:** the request had to wait for an internal resource or processing slot—such as a connection from a pool, thread, semaphore permit, queue capacity, or worker lease—but could not acquire it within the time limit.

The three timeout types have different implications for retries and data. A connect failure before the request is sent usually indicates the provider has not received the operation. A read timeout often creates an unknown outcome because the provider may already have received or committed it. A resource-wait timeout may occur before the request is sent to the dependency, but it is necessary to verify where the timeout happened and whether any side effects occurred earlier.

## 2. Request Path and Potential Timeout Points

A simple request may traverse the following steps:

```text
Caller
  |
  v
DNS lookup
  |
  v
TCP connect
  |
  v
TLS handshake
  |
  v
Acquire connection / permit / worker
  |
  v
Send request
  |
  v
Provider processes and accesses dependency
  |
  v
Read response
  |
  v
Parse / persist result / return to caller
```

The actual order depends on the runtime and library. For example, a connection pool may be acquired before executing the request; some clients manage DNS, TLS, and connection reuse inside a single API. When investigating, it is necessary to determine exactly where each timer starts and ends.

| Stage | Common Timeout | Diagnostic Questions |
| --- | --- | --- |
| DNS | DNS resolution timeout | Is the resolver responding? Are there retries or stale caches? |
| TCP/TLS | Connect/handshake timeout | Is the endpoint reachable? Where are SYN, handshake, or certificate validation slowing down? |
| Connection pool | Pool acquisition timeout | Are there idle connections? Are connections held too long, or is the pool too small? |
| Queue/semaphore/thread pool | Resource/queue wait timeout | Which slot is the work waiting for? Does arrival rate exceed completion rate? |
| Request write | Write timeout | Can the socket send data? Is the peer reading? |
| Response read | Read/socket timeout | Has the request been received or committed by the provider? Is the response delayed or lost? |
| End-to-end | Overall deadline | Does total time from caller to business outcome exceed the budget? |

One failure can trigger a cascade of subsequent timeouts. For example, a slow database prevents connections from being returned to the pool; new requests time out while waiting for the pool even though their own database queries have not started. Looking only at the caller exception can lead to misdiagnosing it as a database connect timeout.

## 3. Connect Timeout: Failure to Establish a Connection

### 3.1 What Does Connect Timeout Measure?

Connect timeout limits how long the client waits to establish a connection to the endpoint. For TCP, this typically includes completing the handshake; for HTTPS, the TLS handshake may have its own timeout or be included together depending on the library. DNS resolution usually has a separate API and timeout, though some abstractions bundle it into the connection-opening process.

Common causes:

- Unreachable endpoint or port.
- Firewall, network policy, routing, or security group blocking traffic.
- Slow DNS response or resolution failure.
- Server unable to accept connections quickly enough due to backlog or resource exhaustion.
- Packet loss, retransmission, or network congestion.
- Slow TLS handshake due to certificate chain, OCSP, key exchange, or authentication dependency.
- Connection pool having to create new connections while many requests start simultaneously.

Connect timeout usually happens before the client sends the application request over that connection. However, one must not assert that the provider definitely did not receive the operation if the client retried across multiple endpoints, proxies, or other connections not fully captured in logs.

### 3.2 Observable Signals

- Connect latency increases while server processing time does not.
- DNS lookup duration or failure rate increases.
- TCP SYN retransmissions, connection refused, or incomplete handshakes.
- High TLS handshake duration.
- Spike in new connection creation, drop in connection reuse.
- One network zone or instance group is affected while others remain normal.

### 3.3 Testing Connect Timeout

Suitable scenarios:

- Unreachable endpoint or non-listening port.
- Blocking routes/network within test scope.
- Slow DNS resolver or controlled resolution errors.
- Adding latency to the connection establishment process if tooling supports it.
- Failed or slow TLS handshake caused by test certificates.
- Slow server accept during a connection burst.

Measure the time from connect start to timeout, attempt count, number of sockets created, pool state, and recovery time after the network returns. Do not use an HTTP 500 response as a substitute for a connect failure, because the two occur at different layers.

## 4. Read Timeout: Connected, but Insufficient Data Received

### 4.1 What Does Read Timeout Measure?

Read timeout limits how long the client waits to read data from a connection. With socket APIs such as `SO_TIMEOUT`, the timeout typically applies to a single read operation: if no data arrives within that interval, the read operation times out. It does not necessarily limit the total time to download the entire response if data continues arriving in chunks.

For example, if the server sends one byte every 4 seconds and the client has a 5-second read timeout, each read can succeed even though the total response takes a very long time. If there is a requirement to bound the entire request within 10 seconds, a separate overall deadline is needed.

Read timeout can occur when:

- The provider processes slowly or hangs.
- The provider is waiting on a database or another dependency.
- The network delivering the response is congested or dropping packets.
- The provider has committed but the response has not been sent.
- A streaming response is interrupted mid-way.
- A proxy/load balancer has a different idle timeout than the client.

### 4.2 Read Timeout Creates an Unknown Outcome

This is the most critical difference compared to connect timeout. Once the client has sent the request and is waiting for a response, the provider may have:

- Not started processing yet.
- Started processing but not committed.
- Committed the side effect without sending the response.
- Sent the response, which was then lost in transit.

The caller only observes a timeout and cannot infer the business state on its own. For write operations such as creating an order, authorizing a payment, or issuing a command, blind retries can create duplicates.

A safe design requires a stable operation ID or idempotency key, a status lookup API, and reconciliation for unknown outcomes. For non-idempotent operations, the contract must be clearly defined before retrying.

### 4.3 Testing Read Timeout

Inject delays after the server receives the request, after processing starts, and after commit but before sending the response. These points test different states. Collect:

- Request/correlation ID and idempotency key.
- Timestamps for request receipt, commit, and response.
- Client read timeout and overall deadline.
- Provider state and transaction record.
- Retry count and actual side effects.
- Reconciliation time after timeout.

A simulator that merely delays the response without persisting state cannot simulate a post-commit timeout. Verify that the simulator implements the exact fault injection point and intended semantics.

## 5. Resource-Wait Timeout: Waiting for an Unavailable Resource

### 5.1 Connection Pool Acquisition Timeout

Services typically reuse connections to databases, caches, or HTTP dependencies via a pool. When all connections are in use, new requests must wait for an idle connection. If the wait time expires, the pool returns an acquisition timeout.

Common causes:

- Queries or requests holding connections for too long.
- Connection leaks due to failing to close/release on all error paths.
- Pool size too small relative to concurrency and service time.
- Slow database or lock waits preventing connections from being returned.
- Retry storms increasing the number of waiting requests.
- Pool containing stale connections or slow validation.
- Multiple endpoints/tenants sharing the same pool without a bulkhead.

A pool acquisition timeout does not mean the database is unreachable. The database may be completely healthy while all connections are held by other requests.

Example HikariCP configuration in Java:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 24
      connection-timeout: 1500
      validation-timeout: 1000
      max-lifetime: 1800000
```

`connection-timeout` in HikariCP is the time spent waiting to acquire a connection from the pool, not the TCP connect timeout to the database. If a connection cannot be acquired within the limit, the caller receives an error from the pool. Increasing `maximum-pool-size` must be based on database capacity and workload; increasing the pool indefinitely can overload the database further.

### 5.2 Thread Pool, Semaphore, and Executor Wait

A request may wait for a worker thread or permit before starting execution. If the executor queue is full or the semaphore has no remaining permits, the system can reject immediately or wait up to a limit.

Check:

- Active threads and queue depth.
- Queue wait time and task service time.
- Rejection count and saturation duration.
- Threads blocked by I/O or locks.
- Whether tasks are cancelled when the deadline expires.
- Whether permits are released in `finally`/resource scopes when exceptions occur.

Increasing thread counts is not always the right answer. If tasks mainly wait on a database or dependency, adding threads can increase downstream concurrency and worsen the bottleneck.

### 5.3 Queue Wait and Worker Lease

A job may be accepted into a durable queue yet have to wait for a consumer. This is queueing delay, distinct from processing time. A worker may wait for a lease or lock before processing; a timeout here is not a connect/read timeout.

Measure separately:

- Enqueue/publish time.
- Dequeue/claim/lease acquisition time.
- Processing start/end.
- Ack/commit time.
- Message age and oldest pending age.

If queue wait exceeds the business deadline, accepting more jobs may no longer be valuable. Admission control or an expiry policy may be more appropriate than letting the backlog grow unboundedly.

## 6. Distinguishing Step Timeouts from Overall Deadline

Per-step timeouts bound a single operation. The overall deadline bounds the remaining time for the entire request or business operation.

Example of a 2,000 ms budget:

| Stage | Example Budget |
| --- | ---: |
| DNS/connect/TLS | 250 ms |
| Connection pool wait | 100 ms |
| Send request and wait for response | 1,000 ms |
| Parse and persist result | 300 ms |
| Buffer/return path | 350 ms |
| **Total** | **2,000 ms** |

This is only an allocation example. Steps may overlap or be combined by libraries; measure actual behavior and define concrete boundaries.

If each dependency call has a 2-second timeout and the service calls 4 dependencies sequentially, the request could stretch to nearly 8 seconds even if the caller only has a 3-second deadline remaining. When the overall deadline expires, downstream calls must be cancelled or no longer waited upon if the API supports it. Otherwise, work continues consuming resources even after the caller has given up.

### 6.1 Propagating Deadlines to Dependencies

When a service receives 1,200 ms of remaining deadline, it should not grant 1,200 ms to each dependency. It must subtract elapsed time and reserve budget for remaining processing/response steps.

Pseudo-code:

```java
Duration remaining = deadline.remaining();
Duration reserve = Duration.ofMillis(150);
Duration dependencyBudget = remaining.minus(reserve);

if (dependencyBudget.isNegative() || dependencyBudget.isZero()) {
    throw new DeadlineExceededException();
}

callDependency(dependencyBudget);
```

Deadlines must be propagated via appropriate protocols or contexts. Do not transmit monotonic timestamps from one machine to another, because a monotonic clock is only meaningful within its corresponding process/host clock domain. For distributed deadlines, use agreed-upon protocol semantics and account for clock skew; the receiver should apply a relative timeout derived from the verified remaining time.

### 6.2 Step Timeouts Must Be Smaller Than Overall Deadline

If the connect timeout is longer than the overall deadline, the client may still be connecting after the caller has timed out. If the read timeout is longer than the remaining deadline, the request may occupy the connection pool unnecessarily. Timeouts must be constrained by remaining time, and cancellation must be propagated to cancellable operations.

## 7. Timeouts, Cancellation, and Resource Release

A timeout does not automatically guarantee underlying work stops. A client can stop waiting for a response while the server continues processing the request. Cancelling a future may only mark the result as no longer needed, without necessarily stopping I/O or rolling back transactions.

Check:

- When the caller times out, are downstream requests cancelled?
- Does the server receive cancellation/deadline propagation?
- Are threads/connections/permits released?
- Are database queries cancelled, or do they keep running?
- Do workers continue side effects after the job deadline expires?
- Does cleanup run on interrupt or cancellation?
- Is work committed prior to cancellation properly recorded?

For local resources, use `try-with-resources`, `finally`, or lifecycle management abstractions. For distributed leases, TTL, owner tokens, and fencing are needed; a cancelled process cannot guarantee cleanup always runs.

Semaphore example:

```java
if (!semaphore.tryAcquire(200, TimeUnit.MILLISECONDS)) {
    throw new CapacityWaitTimeoutException();
}
try {
    return executeWork();
} finally {
    semaphore.release();
}
```

In this example, the permit is only released if acquired successfully. If work executes asynchronously, permit ownership must follow the actual task lifecycle; do not release immediately when a method returns an in-flight future.

## 8. Choosing Timeouts Based on Contracts and Latency Distributions

Do not choose a timeout merely by picking a large number to reduce errors. Too short a timeout causes false timeouts; too long a timeout holds resources, increases queues, and slows recovery.

When choosing timeouts, examine:

- Caller SLIs/SLOs and deadlines.
- p50/p95/p99 latency in representative workloads.
- Variance across regions, tenants, payloads, and dependencies.
- Cold start, TLS handshake, connection creation, and cache warm-up.
- Failover/retry/reconciliation time.
- Impact of timeout on resource occupancy.
- Safety of retries and ability to look up operation outcomes.

Timeouts need headroom aligned with targets, but should not rely solely on production p99 if tail behavior or sample size is insufficient. For legitimately long operations, async jobs and status polling can be used instead of holding HTTP connections open for a long time.

### 8.1 Distinguishing Timeouts from SLA/SLO

Client timeout is the wait limit for an operation; SLO is the service quality target over a measurement window. If a client times out at 2 seconds, that does not mean the service has a 2-second latency SLO. The service may have a p99 target of 500 ms, while the 2-second timeout is merely a final safeguard threshold.

Timeout rates should be categorized by stage and dependency. Merging connect, pool wait, and read timeouts into a single metric loses causal signal.

## 9. Retries Must Depend on Timeout Type and Business State

Retries can improve resilience during transient errors, but can amplify overload or create duplicates if request outcomes are unknown.

### 9.1 Initial Classification Rules

| Situation | Could Provider Have Received the Request? | Handling Direction |
| --- | --- | --- |
| DNS/connect failure before sending request | Usually not | Can perform bounded retries if endpoint/operation is suitable. |
| Pool acquisition timeout before acquiring connection | Dependency not called on that attempt | Investigate pool saturation; immediate retry may worsen the queue. |
| Thread/semaphore wait timeout before execution | Usually no task side effect yet | Reject/defer or retry per admission policy; do not create a retry storm. |
| Read timeout after sending request | May have received/committed | Look up operation status or use idempotency before retrying. |
| Timeout waiting for queue/worker | Job may already be enqueued/claimed | Look up job ID and lease/checkpoint before resubmitting. |
| Overall deadline after multiple dependency calls | Some steps may already be complete | Reconcile step by step; do not blindly retry the whole workflow. |

These are classification guidelines, not absolute guarantees. Proxies, retry middleware, or client libraries may automatically resend requests; actual attempts must be observed.

### 9.2 Backoff, Jitter, and Retry Budgets

When retries are permitted:

- Limit the number of attempts.
- Use exponential backoff with jitter.
- Respect `Retry-After`/quota semantics where applicable.
- Maintain an overall deadline for the entire operation.
- Distinguish retryable from non-retryable errors.
- Limit retry budgets per service/dependency.
- Do not retry simultaneously at every layer if each layer has its own retries.

If 3 layers each retry 3 times, one logical operation can generate up to 27 physical calls in the worst case. Record attempt count and correlation ID to detect retry amplification.

### 9.3 Idempotency and Unknown Outcomes

For write operations, keep the idempotency key stable across retries. When a read timeout occurs after the request may have committed, look up status by operation ID/idempotency key before sending a new command. If the provider does not support lookup, a reconciliation or compensation process per contract is required.

Do not change the idempotency key on each retry; doing so makes the provider treat each attempt as a new operation.

## 10. Designing Dedicated Tests for Each Timeout Type

### 10.1 Fault Injection Matrix

| Timeout Type | Condition Setup | Expected Evidence |
| --- | --- | --- |
| DNS timeout | Test resolver responds slowly/unresponsively | DNS duration, resolver error, connect not started. |
| TCP connect timeout | Block route or use unreachable endpoint | Connect duration, socket/network evidence, no request ID at provider. |
| TLS handshake timeout | Fault proxy or test server delays handshake | TLS duration, certificate/handshake logs. |
| Pool acquisition timeout | Hold all connections for a controlled duration | Active/pending/idle pool, acquisition wait, query count. |
| Semaphore/thread wait timeout | Exhaust all permits/workers and send new requests | Queue wait, active count, rejections, and task start state. |
| Queue wait timeout | Pause consumers or limit workers | Enqueue time, dequeue time, oldest age, job ID. |
| Read timeout before commit | Server receives request but delays processing/response before commit | Provider state uncommitted, client timeout, retry outcome. |
| Read timeout after commit | Server commits then delays or resets response | Commit record exists, caller timeout, idempotent lookup returns old result. |
| Overall deadline | Extend multiple steps to exceed total budget | Deadline propagation, cancellation, resource release, and operation state. |

### 10.2 Execution Sequence

1. Select a request/operation with a correlation ID and transaction ID.
2. Record baseline latency per stage, pool state, and resource occupancy.
3. Activate a single fault profile with clear target, duration, and bounds.
4. Record start time, timeout time, and exact exception/status.
5. Check whether the provider received/committed the request.
6. Verify the caller retries according to policy and preserves the idempotency key.
7. Check that connections, threads, permits, queues, and leases are released.
8. Remove the fault, observe recovery, and verify no retry storm occurs.
9. Reconcile the business ledger to detect missing, duplicate, or unknown outcomes.
10. Repeat with different timeout points rather than merging them into one scenario.

### 10.3 Tests Must Also Verify Success After Recovery

A test that only verifies the expected exception during a timeout is insufficient. After the dependency or resource returns, verify:

- New requests can connect and complete.
- The pool no longer retains broken connections or leaked permits.
- Queues/workers resume processing valid work.
- Retry backlogs do not cause a burst exceeding capacity.
- Previous operations are clearly classified, neither lost nor duplicated.
- Latency and error rate return to thresholds within the stability window.

## 11. Code Examples: Distinguishing Timeouts Across Layers

### 11.1 Java HTTP Client

Example configuration of `java.net.http.HttpClient`:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(300))
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofMillis(1200))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
```

Here, `connectTimeout` limits connection establishment per JDK client semantics; `HttpRequest.timeout` sets the time limit for the request per the API. This is not an independent setting for each socket read. For streaming or other HTTP libraries, read the specific semantics of the API.

### 11.2 Socket Read Timeout

```java
Socket socket = new Socket();
socket.connect(new InetSocketAddress(host, port), 300);
socket.setSoTimeout(800);

try (InputStream input = socket.getInputStream()) {
    int firstByte = input.read();
    // A read can throw SocketTimeoutException if no data arrives in time.
}
```

In this example, `connect(..., 300)` limits connection time; `setSoTimeout(800)` limits the wait time for a read operation. A response stream continuously sending data can take longer than 800 ms in total without timing out, provided each read receives data within the allowed window.

### 11.3 Pool Acquisition Timeout

With HikariCP, `connectionTimeout` is the time spent waiting to acquire a connection from the pool. When the pool runs out of connections, requests can time out before sending queries to the database. To investigate, inspect active/idle/pending connections, connection usage duration, and query latency, not just database connectivity.

## 12. Required Metrics, Logs, and Traces

### 12.1 Metrics by Stage

| Group | Metrics | Purpose |
| --- | --- | --- |
| DNS | Lookup duration, failure rate, cache hit | Separate name resolution failures from TCP. |
| Connect/TLS | Connect duration, handshake duration, connection failure | Identify endpoint/network/TLS bottlenecks. |
| Pool | Acquisition wait, pending, active, idle, timeout count | Detect pool exhaustion and connection leaks. |
| Executor | Queue wait, active thread, queue depth, rejected task | Identify insufficient workers or blocked threads. |
| Queue/worker | Message age, claim wait, lease wait, processing duration | Distinguish waiting for work from processing work. |
| Read | Time to first byte, inter-read gap, response duration, reset | Identify provider/network response behavior. |
| Retry | Attempt per logical operation, backoff, retry budget used | Detect retry amplification. |
| Business | Confirmed, pending, unknown, duplicate, missing | Verify business outcomes. |
| SLI/SLO | End-to-end latency, availability, correctness, freshness | Evaluate user experience and reliability. |

### 12.2 Logs and Traces

Each timeout should log:

- Timeout type/stage and dependency name.
- Configured timeout, elapsed duration, and remaining deadline.
- Correlation ID, operation ID, and attempt number.
- Relevant connection/pool/queue state.
- Service version, instance/region, and fault profile if under test.
- Provider outcome if queryable.

Traces should have separate spans for DNS/connect, pool acquisition, dependency request, response read, and persistence if instrumentation supports it. Do not log credentials, tokens, or sensitive payloads.

## 13. Practical Example: Payment Request Timeout

An order service calls a payment provider. In one run, the API client reports a read timeout after 1.2 seconds.

From this exception alone, it is not yet known whether the payment was authorized. Investigation procedure:

1. Find the operation ID and idempotency key of the authorization attempt.
2. Check traces to see whether the connection was established and the request was sent.
3. Look up provider state by idempotency key/reference.
4. If the provider already authorized it, persist the result and do not send a new authorize command.
5. If the provider confirms the request was never received, retry within budget and deadline.
6. If the provider returns an unknown status, continue reconciliation or wait for a webhook per contract.
7. Reconcile the payment ledger with order state and webhook delivery.

If the same request only experienced a pool acquisition timeout before obtaining a connection, the payment provider was not called on that attempt. However, if middleware had retried previously, the operation ID must still be checked before concluding there was no side effect.

## 14. Common Timeout Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using one timeout for all stages | Hard to diagnose and may wait too long at the wrong layer | Set stage-specific timeouts and one overall deadline. |
| Confusing pool wait with database connect | Fixing network while the pool is exhausted | Monitor acquisition wait and pool state. |
| Treating read timeout as unreceived request | Retries can create duplicate side effects | Look up operation outcome and use idempotency. |
| Read timeout is inactivity-only, treated as total timeout | Slow stream drags beyond business deadline | Set a separate overall deadline. |
| Downstream timeout longer than caller deadline | Work keeps holding resources after caller gives up | Propagate remaining deadline and cancellation. |
| Increasing pool size to stop acquisition timeouts | Database becomes more overloaded | Measure query/connection hold time and DB capacity. |
| Increasing timeouts to reduce alerts | Requests hold threads/connections long and recovery slows | Tune based on SLO, latency distribution, and resource cost. |
| Retrying every timeout | Retry storm or duplicates | Classify stages, retry budget, backoff, and idempotency. |
| Not measuring timeouts by stage | True bottleneck remains unknown | Separate spans/metrics for DNS, connect, pool, queue, and read. |
| Testing only while fault is active | Misses leaks and residual state after recovery | Verify resource release and stability window. |

## 15. Acceptance Checklist

- [ ] Connect, read, pool/resource wait, and overall deadline are clearly distinguished.
- [ ] DNS and TLS are measured separately or documented under which stage they fall.
- [ ] Each timeout has clear start/end points and semantics per client library.
- [ ] Per-step timeouts do not exceed remaining overall deadline.
- [ ] Pool, thread, semaphore, and queue waits have separate metrics.
- [ ] Read timeout is treated as an unknown outcome when the provider may have processed it.
- [ ] Retries have classification, attempt limits, backoff, jitter, and deadlines.
- [ ] Idempotency key/operation ID is preserved across retries and is queryable.
- [ ] Cancellation/timeout releases resources or has cleanup/lease mechanisms.
- [ ] Fault injection creates accurate failure points before/after connect, receive, and commit.
- [ ] Tests verify both behavior during fault and after dependency recovery.
- [ ] Business ledger has no missing/duplicate records outside contract.
- [ ] SLIs/SLOs are measured end-to-end and by stage appropriately.
- [ ] Reports clearly document limitations of client libraries, environments, and fault simulators.

## Conclusion

Connect timeout indicates the client could not establish a connection; read timeout indicates the client connected but did not receive data within the read limit; resource-wait timeout indicates the request could not acquire a connection, thread, permit, or worker in time. They occur at different stages and carry different implications for retries, side effects, and recovery. Measure each stage, constrain them with an overall deadline, verify cancellation and resource release, and treat read timeouts after sending a request as potentially unknown outcomes. Reliability tests only pass when they prove timeout root causes, safe retry behavior, zero lost or duplicated business data, and system return to a steady state after the fault is removed.
