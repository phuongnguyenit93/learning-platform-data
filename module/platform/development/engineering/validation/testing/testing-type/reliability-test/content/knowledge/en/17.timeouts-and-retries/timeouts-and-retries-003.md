# Deadline Propagation and Remaining Time Budget

In a distributed system, a request typically traverses a gateway, multiple services, databases, caches, or message brokers before returning a result to the caller. Each step consumes time. If each service sets its own independent timeout without knowing the remaining time of the overall request, the processing chain can keep running after the caller has run out of patience, or a dependency can be granted more time than the remaining budget. Workers, connections, and queues remain occupied even though the result is no longer useful.

Deadline propagation solves this problem by passing the completion time limit from the caller down to dependent steps. Each component computes its remaining budget, applies its own limit, and stops work when insufficient time remains. The goal is to keep timeouts consistent across the call chain, reduce wasted work, prevent retries from amplifying load, and protect SLIs/SLOs when a dependency is slow or unresponsive.

This lesson covers deadlines, timeouts, and remaining budgets; how to propagate deadlines across HTTP/RPC and processing layers; how to allocate time for queues, dependencies, retries, and cleanup; and fault injection scenarios to verify behavior. This content belongs to the reliability testing module, focusing on dependency failures, overload, recovery capability, and RTO/RPO evidence.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish absolute deadlines, relative timeouts, and actual processing time.
- Calculate remaining time budgets and bound timeouts for each dependency.
- Propagate deadlines across gateways, service-to-service calls, databases, queues, and workers.
- Handle clock skew, monotonic clocks, cancellation, and expired requests.
- Allocate time for multiple sequential or parallel calls.
- Combine deadlines with retry budgets, backoff, circuit breakers, and graceful degradation.
- Design fault injection tests to prove requests finish on time without creating duplicate data effects.
- Measure SLIs/SLOs, timeout propagation, and recovery evidence when dependencies are slow or disconnected.

## 1. Deadlines, Timeouts, and Time Budgets

These three concepts are related but not identical.

A **Deadline** is the latest point in time at which an operation is still worth completing. For example, a caller sends a request at 10:00:00 and requires the result before 10:00:02; the request's deadline is 10:00:02.

A **Timeout** is the maximum duration an operation is allowed to wait. An HTTP call might have a 200 ms connect timeout and a 700 ms response timeout. A child operation's timeout must generally be less than or equal to the remaining time of the parent request.

**Remaining budget** is the time left before the deadline at the current instant. If a request has a deadline of 10:00:02 and the service receives it at 10:00:00.8, the remaining budget is approximately 1.2 seconds, after accounting for clock skew and overhead.

| Concept | Question Answered | Example |
|---|---|---|
| Deadline | When must it complete at the latest? | Before time T |
| Timeout | How long can a single operation wait at most? | Wait up to 200 ms to connect |
| Remaining budget | How much time is left right now? | 1.2 seconds remaining before deadline |
| Processing time | How long did it actually take? | Service processed for 80 ms |

Do not confuse a deadline with a fixed timeout that gets reset at every layer. If the gateway gives a request 2 seconds, service A starts a fresh 2-second timeout, and service B does the same, total time can far exceed 2 seconds. Deadline propagation maintains one shared limit across the call chain.

### 1.1. Multi-Layer Budget Example

Suppose the client allows the request to complete within 1.5 seconds. The request passes through a gateway, Order Service, and Inventory Service:

```text
Client deadline: 1500 ms
       |
       v
Gateway:       80 ms
       |
       v
Order Service: 170 ms
       |
       v
Inventory:     capped by remaining budget
```

After the gateway and Order Service processing, Inventory no longer has 1.5 seconds. It can only use the remaining budget after subtracting elapsed time, network overhead, and the time Order Service needs to finalize the response. If Inventory cannot respond within that window, the call should terminate early so Order Service can handle the timeout or fallback.

### 1.2. Request Deadlines vs. Business Deadlines

Not all work shares the same time limit. A search request may need to return results in a few hundred milliseconds; a report-generation workflow may run for several minutes; an asynchronous order-processing pipeline may have a much longer business completion deadline.

Distinguish between:

- **Request deadline:** the point when the caller stops waiting for a synchronous response.
- **Operation deadline:** the time limit of a larger business operation, which may span multiple requests or jobs.
- **Queue/message expiry:** the point when a message should no longer be processed because it is stale.
- **Business due time:** the time by which the business operation must complete per user or external system commitment.

When a synchronous request is only responsible for enqueuing work, the request deadline can be short while the operation deadline is longer. In that case, store the business deadline in job metadata; do not keep workers or HTTP connections open for the entire asynchronous execution.

## 2. Calculating Remaining Time Budget

At each layer, calculate remaining time from the propagated deadline and the current time. A child call's timeout should be the smaller of the remaining budget and the configured local cap, after subtracting a reserve for post-call processing.

A conceptual formula:

\[
R = D - N - M
\]

Where:

- \(D\) is the deadline expressed in the same time domain as the current calculation.
- \(N\) is the current time.
- \(M\) is the margin reserved for clock skew, network, and cleanup if not already accounted for elsewhere.
- \(R\) is the usable remaining budget.

Dependency timeout can be calculated as:

\[
T_{dep} = \min(T_{local\_max}, R - T_{post})
\]

Where \(T_{local\_max}\) is the dependency's own cap and \(T_{post}\) is the reserve time for the parent service to process the result, write required logs, and return the response. If \(R - T_{post} \leq 0\), do not start a new call.

These formulas are mental models; implementations must follow the semantics of the framework and protocol in use. In particular, avoid subtracting the same margin multiple times across layers, which unnecessarily drains the budget.

### 2.1. Using a Monotonic Clock Within a Process

When measuring elapsed time within the same process, use a monotonic clock. A wall clock can jump due to NTP synchronization, system time changes, or manual adjustments. Using a wall clock to measure durations can produce negative or suddenly inflated calculations when the clock shifts.

A common implementation pattern:

1. Upon receiving a request, read the deadline from protocol metadata.
2. Convert the remaining window into a duration.
3. Create a local monotonic deadline via `monotonic_now + remaining_duration`.
4. Before each child call, recalculate `local_deadline - monotonic_now`.
5. Do not add lost time back or initialize a full fresh timeout.

Pseudocode example:

```text
on_request(incoming_deadline):
    remaining = incoming_deadline - wall_clock_now()
    if remaining <= safety_margin:
        reject_as_expired()

    local_deadline = monotonic_now() + remaining

call_dependency(local_deadline):
    remaining = local_deadline - monotonic_now()
    usable = min(dependency_timeout_cap, remaining - response_margin)
    if usable <= 0:
        return deadline_exceeded

    return dependency.call(timeout=usable)
```

If a protocol transmits an absolute deadline across machines, the machines must synchronize clocks within acceptable bounds. Some protocols or libraries convert deadlines into relative timeouts to reduce cross-machine clock dependence. Either way, understand whether the framework accounts for network transit time and whether proxies adjust deadlines automatically.

### 2.2. Clock Skew and Clock Drift

If services A and B have skewed clocks, B may calculate a remaining budget that is too large or negative. With absolute deadlines, clock skew must be factored into margins or mitigated using relative timeout propagation with clear semantics.

Tests should induce or simulate clock skew in a safe environment and verify:

- Requests are not processed past their limit just because one node's clock is slow.
- An expired deadline does not turn into a positive budget when passing through a proxy.
- Log timestamps remain usable for investigation despite wall-clock offset.
- Duration measurements use a monotonic clock.

Do not add an arbitrarily large buffer to "compensate" for clock skew. Margins must be grounded in clock sync bounds, network characteristics, and business requirements.

## 3. Propagating Deadlines Across Layers

A deadline only works if propagated across all participating components. Each layer must read, validate, deduct elapsed budget, and forward the deadline to the next layer.

### 3.1. Clients and API Gateways

Clients should set deadlines based on user experience and API contracts. Gateways should:

- Enforce service-defined maximum limits so clients cannot send overly long deadlines to tie up resources.
- Preserve the original deadline or equivalent duration in the request context.
- Account for time spent at the gateway before calling upstream.
- Terminate requests when the deadline expires and cancel downstream work where possible.
- Return consistent error codes, such as deadline exceeded or gateway timeout per contract.

Do not blindly trust client-provided deadline values if clients can set arbitrarily long limits. Gateways can apply `effective_deadline = min(client_deadline, gateway_max_deadline)`.

### 3.2. Service-to-Service Over RPC

In gRPC, deadlines can be attached to the call context and propagated automatically by the framework if the application reuses that context. In HTTP, a timeout header or internal metadata can be used according to system conventions. There is no single universal header understood identically by all proxies and frameworks; define a clear contract and test across the entire gateway/service mesh.

Key rules:

- Forward the original context/deadline instead of creating an unbounded new context.
- Do not override a shorter deadline with a longer local timeout.
- Every child call uses the current remaining budget.
- When the parent request is cancelled or expires, cancel child calls and release resources.
- Do not forward untrusted deadline metadata arriving from outside the security boundary.

### 3.3. Databases and Caches

Database drivers typically have separate timeouts for connect, query, lock wait, and transaction. These timeouts must fit within the request budget. If 300 ms of deadline remains, a query should not continue running for 5 seconds just because the default query timeout is 5 seconds.

Verify separately:

- Time to acquire a connection from the pool.
- Time to establish a new connection.
- Lock wait and query execution time.
- Commit/rollback time.
- Query cancellation when the caller expires and connection release behavior.

Caches can also be slow due to network issues, internal queues, or failovers. Do not assume caches are always fast and leave timeouts unbounded just because operations typically have low latency.

### 3.4. Queues and Asynchronous Workers

An HTTP request deadline should not simply vanish when work is placed into a queue. If the job has a business time limit, store the deadline or `expires_at` in the message envelope. Workers check remaining time before starting and before expensive steps.

An expired message may be:

- Discarded if the result is no longer valuable and policy permits.
- Routed to a dead-letter queue or manual handling queue for investigation.
- Processed in a reduced mode if the business domain has a safe fallback.

Do not use the deadline of the request that enqueued the message as the processing limit if the operation has a separate, longer SLA. Separate the request acceptance deadline from the business operation deadline and document the semantics explicitly in the message schema.

### 3.5. Background Jobs and Multi-Step Workflows

Long workflows may consist of multiple steps running over minutes or hours. A single deadline is not necessarily appropriate for the entire workflow. Use a workflow-level business deadline alongside per-step budgets, checkpoints, and retry policies. Each step must verify the workflow is still valid before executing side effects.

If a workflow expires, the system must determine whether to stop, compensate, roll back, or continue in an exception mode. Do not automatically skip steps upon expiration if skipping violates data invariants.

## 4. Allocating Budgets for Sequential and Parallel Calls

### 4.1. Sequential Calls

For sequential calls, step times accumulate. If a request has a 1.2-second budget, step A uses 300 ms, step B uses 400 ms, and 100 ms is needed to complete the response, step C has at most 400 ms left.

```text
Total budget: 1200 ms
|--- A: 300 ms ---|--- B: 400 ms ---|--- C: <= 400 ms ---|-- response: 100 ms --|
```

Do not pre-assign every step a timeout equal to the total deadline. Recalculate after each step. If an earlier step consumes more than expected, subsequent steps automatically receive a smaller budget.

### 4.2. Parallel Calls

For parallel calls, the request usually waits for the slowest branch or a quorum condition. Each branch can share the same overall deadline, while avoiding letting a slow branch hold resources after the overall outcome is already decided.

For example, an API calls three replicas to read data and only needs two valid responses. Once quorum is reached, cancel the remaining calls if no longer needed. If all branches are mandatory, the overall deadline must account for the slowest possible branch and result aggregation time.

### 4.3. Fan-Out and Load Budgets

Fan-out increases the number of child calls. One request can spawn 20 parallel calls; if each branch retries twice, dependency load can multiply several times over. A short deadline does not automatically prevent excessive fan-out.

Combine deadlines with:

- Concurrency and branch limits.
- Bulkheads so one dependency cannot exhaust all threads/connections.
- An overall retry budget per request or service.
- Quorums or partial results if the business allows.
- Cancellation for branches no longer needed.

## 5. Combining Deadlines with Timeouts, Retries, and Backoff

### 5.1. Per-Phase Timeouts

A network call may include a connect timeout, TLS handshake timeout, write timeout, read/response timeout, and total call deadline. Total duration must stay within the remaining budget. Do not only configure a read timeout while ignoring connection pool wait or handshake time.

For example, if 500 ms remain:

- Allocate at most 100 ms for pool acquisition/connection.
- Allocate at most 300 ms for request/response.
- Reserve 100 ms for result processing and returning the response.

These numbers only illustrate allocation; actual systems must rely on baselines, latency distributions, and SLOs. If the connect phase consumes the full 100 ms, the response phase only gets what remains rather than restarting a fresh 300 ms budget on top.

### 5.2. Retries Must Fit Within the Overall Deadline

Retries are only useful if enough time remains for a new attempt to have a chance of completing. Before retrying, check:

1. Is the error likely transient and permitted for retry?
2. Is the operation idempotent or does it have an idempotency key?
3. Is the remaining budget enough for backoff, an attempt, and completion time?
4. Is there retry budget remaining for the request/service?
5. Is the dependency overloaded or is the circuit breaker open?

If insufficient time remains, return a timeout result or transition work to an asynchronous process with its own business deadline. Do not retry simply because maximum attempts have not been reached.

### 5.3. Backoff and Jitter

Increasing backoff reduces retry pressure during prolonged dependency failures. Jitter spreads out retry timestamps so many clients do not retry at the exact same instant. However, backoff wait time also consumes the deadline.

Before scheduling a retry, verify:

\[
R_{now} > T_{backoff} + T_{attempt} + T_{response\_margin}
\]

If this condition is not met, do not start a retry. `T_attempt` should be bounded by the remaining budget and the local cap.

### 5.4. Multi-Layer Retries

If the client, gateway, service, and SDK all retry independently, call counts can multiply. For example, three layers each trying up to three times can generate far more than three requests to the provider for a single initial operation.

Choose one layer to own the retry policy for each error type, or define a shared total retry budget propagated through the context. Other layers must respect the deadline and not initiate retries outside the budget. Measure actual call counts at the provider, not just retries logged at the caller.

### 5.5. Circuit Breakers and Load Shedding

Deadlines stop requests from waiting indefinitely; circuit breakers stop calling failing dependencies; load shedding rejects work early when it can no longer finish within budget. The three mechanisms complement one another.

When a dependency has a high slow-call rate, a breaker can open before every request times out. When remaining budget is too low, a service can fail fast rather than starting a call guaranteed not to finish in time. This preserves connection pools and threads for requests that still have a chance to succeed.

## 6. Cancellation and Work After Deadline Expiration

Deadline expiration at the caller does not mean all downstream work stops automatically. Systems need end-to-end cancellation mechanisms and ways to handle side effects already in progress.

### 6.1. Propagating Cancellation

When a parent request is cancelled or its deadline expires:

- Cancel pending RPC/HTTP calls if the client library supports it.
- Cancel queries or statements if the driver supports it and cancellation is safe.
- Stop CPU-bound processing at checkable checkpoints.
- Do not accept new work for expired requests.
- Release connections, threads, semaphores, and temporary resources.
- Record the cancellation reason to distinguish client disconnects, deadline exceeded, and dependency errors.

Cancellation is a cooperative signal. CPU-bound tasks or libraries without cancellation support may continue running; bound resources and check cancellation periodically.

### 6.2. Side Effects and Unknown Outcomes

If the caller times out while the provider is writing data, the operation may have committed even though the response did not arrive. Do not assume cancellation rolled back the transaction on the remote system.

For write operations:

- Use a stable idempotency key or operation ID.
- Query status by correlation ID before resending.
- Reconcile committed, in-progress, and unknown-outcome transactions.
- Use appropriate transaction boundaries and outboxes when emitting post-commit events.
- Do not mark a business failure if the actual outcome remains undetermined.

For example, a stock reservation request hits its deadline after Inventory Service created the reservation, but the response was lost. Retrying without idempotency can create two reservations. The consumer must query or resend with the same idempotency key to retrieve the prior result.

### 6.3. Cleanup Needs a Budget Too

After a child operation times out, the service may need to cancel queries, close streams, return connections to the pool, or record error state. Reserve a finite cleanup window. Cleanup should not run indefinitely or exceed the business deadline without a defined reason.

If audit logging or reconciliation must continue after the request, offload it to separate durable background work rather than keeping the request open. Distinguish mandatory pre-response work from post-processing work that can run asynchronously.

## 7. Deadlines in Message Queues and Asynchronous Systems

Queues add wait time before a worker begins processing. If only execution timeout is considered, a message can be processed long after it has gone stale.

### 7.1. Recording Deadlines in the Message Envelope

A message can contain:

```json
{
  "messageId": "msg-123",
  "operationId": "op-456",
  "createdAt": "2026-12-10T10:00:00Z",
  "expiresAt": "2026-12-10T10:05:00Z",
  "traceId": "trace-789",
  "payload": {}
}
```

This example illustrates metadata; do not include sensitive data in messages solely for deadline handling. `expiresAt` is the operation's deadline, not necessarily the deadline of the request that created the message.

### 7.2. Checking on Dequeue

Workers should check expiration before starting and before each expensive step. If a message is expired, apply the business policy: discard, dead-letter, compensate, or route to manual handling. Record the reason and message age.

Queue visibility timeout, consumer processing timeout, and business deadline are different limits. Visibility timeout controls when a message can be redelivered; it does not replace a business deadline. If a worker processes longer than the visibility timeout, the message may be redelivered to another worker and cause concurrent processing.

### 7.3. Retries and Dead-Lettering

When a worker fails, retries must respect `expiresAt`. Do not continue retrying an expired message if the action is no longer valuable. If compensation is required after the deadline, transition to a compensation workflow with a new deadline and separate state.

Dead-letter queues should store message ID, operation ID, attempt count, last error, expiration timestamp, and source. Avoid logging secrets or sensitive payloads in dead-letter logs unless necessary.

## 8. Testing Deadline Propagation

Tests must prove that time limits are preserved across the call chain, never reset, and that resources are released upon expiration. Cover happy paths, slow paths, error paths, and unknown outcomes.

### 8.1. Scenario Matrix

| Scenario | Controlled Fault Injection | What to Verify |
|---|---|---|
| Slow dependency | Add increasing delay at test provider | Child timeout is bounded by remaining budget |
| Sequential layers | Slow down each step in the call chain | Total time does not exceed parent deadline beyond defined tolerance |
| Parallel fan-out | One fast branch, one slow or hanging branch | Unneeded branches are cancelled; quorum handles correctly |
| Gateway consumes budget | Add delay before forwarding | Downstream receives reduced budget, not a fresh full timeout |
| Expired deadline | Send request with a past deadline | Service fails fast and does not call dependency |
| Clock skew | Simulate clock offset across test nodes | Requests do not gain artificial extra time; durations use monotonic clock |
| Retry/backoff | Provider returns transient errors and delay | Retries only occur when sufficient budget and retry budget remain |
| Multi-layer retries | Enable retries in caller and test SDK | Actual call count does not exceed overall policy |
| Client disconnect | Close connection while downstream is processing | Cancellation propagates; resources are released |
| Slow query | Induce controlled query/lock wait | Query is cancelled or stops at timeout; connection is not held indefinitely |
| Expired message | Let message sit in queue past `expiresAt` | Worker does not execute expired side effects |
| Queue visibility timeout | Make worker run longer than visibility timeout | Does not cause concurrent processing or duplicate effects |
| Committed side effect | Provider commits then drops response | Caller times out while reconciliation/idempotency determines outcome |
| Slow cleanup | Hold temporary resources after cancellation | Cleanup is bounded, measurable, and causes no resource leaks |

### 8.2. Example Scenario: Order API Calling Three Dependencies

Suppose the order API has an overall 1.2-second deadline. It checks the customer, reserves inventory, and creates a payment request. Each call consumes a different amount of time.

1. Record p50/p95/p99 baselines for the API and each dependency; record current timeouts, connection pools, and retry rates.
2. Send requests with a 1.2-second deadline through the gateway; verify the gateway forwards the deadline or remaining budget per contract.
3. Slow down Customer Service by 250 ms and Inventory Service by 350 ms; verify Payment Service only receives the remaining budget after subtracting elapsed time and response margin.
4. Slow down Payment Service beyond the remaining budget; verify the request finishes on time, cancellation propagates, and workers are not held indefinitely.
5. Have Inventory Service commit the reservation and then drop the response; verify the same operation ID is used when querying or retrying and no duplicate reservation is created.
6. Run a variant with SDK retries enabled; measure actual calls at the provider and verify total retries stay within budget.
7. Reconcile order, reservation, and payment after the timeout; verify pending/failed states are only published when backed by corresponding evidence.
8. Remove the fault; verify pools, queues, breakers, and latencies return to baseline; record recovery time and results.

Acceptance criteria: total request time stays within the defined deadline (accounting for measurement error), no new calls start when budget is insufficient, cancellation releases resources, retries do not amplify load, and business data reconciles accurately.

### 8.3. Checking the Budget Formula with an Example

Suppose a request has 420 ms remaining. The service must reserve 70 ms to process the result and return the response. The dependency has a local cap of 500 ms. The maximum timeout grantable to the dependency is:

\[
T_{dep} = \min(500, 420 - 70) = 350\text{ ms}
\]

If expected backoff time is 100 ms and a single attempt requires at least 300 ms, retrying is inappropriate because the 400 ms total exceeds the usable budget after reserving the margin. The service should stop retrying, return a status per contract, or move work to an asynchronous workflow if the business allows.

## 9. SLIs/SLOs for Deadlines and Timeouts

Measuring request success rate alone is insufficient. You must know whether requests complete within deadlines, how many requests are still processed downstream after the caller has timed out, and whether resources are released.

Useful SLIs:

- Percentage of requests completing before the deadline by operation.
- Deadline exceeded rate at gateway, service, and dependency.
- Remaining budget distribution when requests reach each layer.
- Count of downstream calls started when budget was insufficient or exhausted.
- Percentage of cancellations acknowledged and time from cancellation to resource release.
- Average/maximum retries per operation and percentage of retries attempted after insufficient budget remained.
- Count of queries, RPCs, or jobs continuing after the caller has expired.
- Queue age, expired message count, and valid message processing time.
- Duplicate side-effect rate or transactions requiring reconciliation after timeout.

SLOs should be defined per capability. For example, 99% of lookup requests must complete within an 800 ms deadline; 99.9% of write operations must yield a deterministic result or a pending status returned within the API deadline; all unknown-outcome write operations must be queryable by operation ID. Specific numbers must come from product requirements and baselines, not from illustrative defaults.

Do not attach high-cardinality deadlines or trace IDs as metric labels. Use histograms categorized by service, operation, dependency, region, or version. Traces can carry deadlines and remaining budgets for per-request investigation.

## 10. RTO, RPO, and Recovery Evidence

Request deadlines are typically measured in milliseconds or seconds; RTO/RPO describe service- and data-level incident recovery. These two kinds of limits are related but do not replace each other.

**RTO** is the maximum acceptable time to restore a service to a defined operating level. During prolonged dependency timeouts or provider disconnects, measure time to detect, open breakers, switch to backup dependencies, drain backlogs, and verify stable service operation.

**RPO** is the maximum acceptable data loss. For timed-out operations, the caller may not know whether the provider committed. Reconcile operation IDs, transaction logs, outboxes/inboxes, and authoritative data to determine the final state. A timed-out request must not simply be counted as failed if the side effect already committed.

Recovery evidence to retain:

- Original deadline, per-layer timeouts, and remaining budgets at key points.
- Trace ID, operation ID, idempotency key, and appropriate timestamps/monotonic durations.
- Timeout, cancellation, retry, and breaker logs, plus actual call counts at the provider.
- Status of queries, transactions, messages, and unknown-outcome side effects.
- Reconciliation results before and after dependency recovery.
- Timestamps when the provider recovered, queues drained, breakers closed, and SLIs stabilized.
- Actual RTO/RPO compared to targets and any approved exceptions.

A test passes when requests obey deadlines, downstream stops unuseful work, resources are released, data reaches a deterministic outcome or traceable pending state, and the service returns to defined operating levels within RTO/RPO.

## 11. Common Design Mistakes

- **Resetting a full timeout at every layer:** total duration exceeds the initial deadline.
- **Propagating only timeout without context:** intermediate proxies or services do not know how much budget has already been spent.
- **Using wall clock to measure duration:** clock adjustments corrupt remaining budget calculations.
- **Ignoring queue/pool/handshake time:** timeouts apply only to query execution or response reading.
- **Retrying without enough remaining time:** requests generate extra load yet cannot finish before the deadline.
- **Multi-layer retries without a shared budget:** call counts grow exponentially.
- **Not propagating cancellation:** the caller has timed out while downstream still holds threads, connections, and CPU.
- **Treating timeout as rollback:** side effects may have committed even if the response was lost.
- **Using request deadlines for long workflows:** asynchronous work expires prematurely or holds resources too long.
- **Failing to distinguish deadlines from visibility timeouts:** messages can be redelivered while old workers are still running.
- **Not measuring remaining budget:** only the final request timeout is visible, making it hard to identify which layer consumed the time.

## 12. Comprehensive Practical Workflow

Before implementing deadline propagation:

1. Map the call chain, queues, and dependencies; define request deadlines and business deadlines.
2. Measure baseline latencies per layer, queue wait, pool wait, handshake, and processing time.
3. Define timeout caps, response margins, retry budgets, and conditions for not starting new calls.
4. Choose protocol-appropriate deadline propagation mechanisms; verify semantics across gateways, proxies, and service meshes.
5. Define cancellation, idempotency, reconciliation, and expired message handling.

During testing:

1. Inject latency, timeouts, queue delays, and dependency errors layer by layer.
2. Verify remaining budget decreases properly, is not reset, and propagates downstream.
3. Test retry/backoff, breakers, load shedding, and cancellation.
4. Test committed side effects with lost responses; reconcile using operation IDs.
5. Measure request duration, deadline exceeded counts, retained resources, and actual call counts.

After testing:

1. Remove faults and verify connections, pools, queues, and breakers recover.
2. Reconcile data, messages, and unknown-outcome operations.
3. Compare actual SLIs/SLOs and RTO/RPO against targets.
4. Archive traces, configs, experiment IDs, results, and measurement limitations.
5. Update runbooks and alerts for low remaining budgets or downstream continuing execution past deadlines.

Deadline propagation is reliable when all layers respect a shared time bound, each dependency receives only the remaining budget, retries are useful and bounded, cancellation releases resources, and unknown side effects are verified against data. It is an essential mechanism for keeping systems responsive when dependencies are slow, overloaded, or disconnected.
