# Per-Dependency Timeout Limits

An application request typically traverses multiple dependencies: databases, caches, authentication services, internal APIs, message brokers, or external providers. When a dependency slows down, requests can hold threads, connections, worker slots, and memory longer than expected. When many requests wait simultaneously, the system exhausts resources and a localized issue can cascade to other components. Properly configured timeouts bound how long an operation waits, protect resources, and let the system transition to retries, fallbacks, or errors within a timeframe acceptable to the caller.

A single application-wide timeout is usually insufficient. Each dependency has different latency characteristics, reliability, communication styles, and criticality. Waiting to acquire a connection from a pool is not the same as establishing a TCP connection; reading a small response differs from uploading a large object; a cache call typically needs a shorter budget than a database query. Limits must be set per dependency and operation while keeping overall processing within the end-to-end request deadline.

This lesson covers distinguishing timeouts from deadlines, allocating time budgets per dependency, propagating deadlines across services, controlling retries and cancellation, selecting timeouts from latency distributions, observing timeouts by phase, and building test scenarios. The goal is to prove that a slow dependency does not hold resources indefinitely, does not trigger retry storms, and does not push the system past its committed response times.

## 1. How Do Timeouts and Deadlines Differ?

A timeout caps wait time for a specific operation. A deadline is the latest point in time by which the entire operation is still allowed to complete. A request may have a 2-second overall deadline while sequentially calling cache, inventory, and payment with individual timeouts. The sum of timeouts must not exceed the remaining deadline.

| Concept | Scope | Example |
|---|---|---|
| Connect timeout | Establishing connection | Maximum 150 ms to connect to database |
| Pool acquire timeout | Waiting for connection/worker | Maximum 80 ms waiting for a pooled connection |
| Read timeout | Waiting for response data | Maximum 400 ms without receiving data |
| Request timeout | One dependency call | An HTTP call must finish within 500 ms |
| Attempt timeout | One attempt in a retry sequence | Each attempt capped at 300 ms |
| Overall deadline | Entire operation | Request must finish before 2 seconds |

A request timeout does not necessarily cancel server-side work. The caller may stop waiting while the dependency continues querying or writing data. Consequently, timeouts must pair with cancellation, idempotency, and operation status-lookup mechanisms.

### 1.1. A Timeout Is Not Proof That an Operation Failed

If the caller loses a response after the dependency has committed, server-side state may have succeeded even though the caller receives a timeout. Before retrying an operation with side effects, query the operation ID or use a stable idempotency key. Never create a new operation merely because a response arrived late.

### 1.2. Deadlines Are a Shared Budget

When one service calls another, the downstream service must receive only the remaining time. If every hop resets a fresh 2-second timeout, a 5-hop chain can stretch toward 10 seconds even though the caller only waits 2 seconds. Deadlines must propagate end to end rather than being reinitialized at each tier.

## 2. Starting from the End-to-End Response Limit

Before choosing dependency timeouts, determine the limit required by the caller or SLO. For example, an API has a 1.5-second latency budget at p99. This budget must account for:

- Receiving, authenticating, and validating the request.
- Internal processing and planning.
- Waiting on connection pools.
- Calling dependencies.
- Retries if permitted.
- Serializing and returning the response to the caller.
- Reserve margin for scheduling, network, and variance.

Do not allocate the entire deadline to the first dependency. If local processing and response serialization take 200 ms, the dependency budget must be correspondingly smaller than the total deadline.

### 2.1. Distinguishing Latency Budgets from Configured Timeouts

A latency budget is the time span the business flow can afford to spend. A configured timeout is a technical cap enforced on an operation. Timeouts should derive from budgets rather than being picked arbitrarily by habit.

### 2.2. Selecting Deadlines by Caller

A synchronous user-facing API may have a tight deadline. A background job may be allowed to run longer yet still needs timeouts per dependency and an overall job deadline. Do not reuse the same configuration across interactive requests, batch jobs, and background workers when their requirements differ.

## 3. Allocating Budgets for Sequential and Parallel Dependencies

Dependencies may be invoked sequentially or in parallel. Budget allocation must reflect the execution graph.

### 3.1. Sequential Dependencies

If A must finish before B, total duration roughly equals the sum of step durations plus local processing:

\[
T_{total} \approx T_A + T_B + T_{local}
\]

For example: reading a customer profile takes up to 200 ms, calling the limit service takes up to 350 ms, and internal processing needs 100 ms. The deadline must cover the total budget plus reserve margin.

### 3.2. Parallel Dependencies

If A and B run in parallel and both are mandatory, wait time roughly equals the slowest dependency:

\[
T_{parallel} \approx \max(T_A, T_B) + T_{join}
\]

If only one result is needed, completion rules such as quorum or first-success can be used, provided cancellation of remaining calls is clearly defined.

### 3.3. Fan-Out Increases Tail Latency Risk

When a request invokes many dependencies in parallel, the probability that at least one dependency is slow rises with branch count. Even a dependency with a strong p99 can slow down end-to-end requests under wide fan-out. Measure latency per branch and overall request—do not extrapolate end-to-end latency from a single dependency alone.

### 3.4. Reserving Margin for Joins and Internal Processing

Never set a dependency timeout equal to the overall deadline. The caller needs time to process results, cancel remaining branches, log, and return a response. Intentionally retain a dedicated reserve.

## 4. Setting Per-Dependency Timeouts

Timeout configuration should be defined per dependency and operation:

| Dependency/Operation | Timeout to Consider | Rationale |
|---|---|---|
| Cache get | Short | Typically a fast read path with fallback or miss handling |
| Database query | By query class | Simple lookups and large reports have different profiles |
| Database pool acquire | Short and bounded | Avoid queuing requests when pool is exhausted |
| Identity/token endpoint | By latency and quota | Prevent startup or requests from hanging indefinitely |
| Internal HTTP read | Per target service SLO | Can propagate caller deadlines |
| Payment write | Per provider contract | Requires unknown-outcome handling and idempotency |
| Object storage upload | By size and throughput | One fixed timeout may not fit all object sizes |
| Broker publish | Per confirmation semantics | Timeout does not prove message was not received |

You do not necessarily need a unique timeout per hostname. One dependency may expose multiple operations with varying costs and criticality. Avoid overly granular settings that become unmanageable; group into operation classes where semantics align.

## 5. Distinguishing Timeouts by Connection Phase

A network call passes through multiple phases:

1. DNS resolution.
2. Waiting for a connection from the pool.
3. TCP connect.
4. TLS handshake and authentication.
5. Sending the request.
6. Waiting for response headers or first byte.
7. Reading the response body.
8. Deserializing and processing the result.

A read timeout may bound only idle intervals between reads, not total body transfer duration. Some clients expose a whole-call timeout; others expose only connect/read timeouts. Understand the exact semantics of the library in use.

### 5.1. DNS Timeout

DNS resolvers may retry or serve cached entries. If DNS is slow, connection time is consumed before TCP connect even starts. Verify DNS timeouts, cache TTLs, and resolver retries so requests do not exceed deadlines.

### 5.2. Pool Acquire Timeout

When a connection pool is exhausted, requests can block before sending a single byte to the dependency. Setting only connect/read timeouts without bounding pool wait still allows requests to hang. Track pool wait separately.

### 5.3. Connect and TLS Timeouts

Connect timeouts bound socket establishment. TLS handshakes may require separate limits depending on the client. When a dependency cannot accept connections, short timeouts release requests faster, yet must avoid being too tight for valid network paths.

### 5.4. Response Header and Body Timeouts

A dependency may return headers quickly and stream the body very slowly. Bound both time-to-first-byte and overall body read time where appropriate. For long streams or uploads, use idle timeouts alongside overall operation deadlines per operation semantics.

## 6. Choosing Timeout Values from Latency Data

Do not pick timeouts merely as round numbers or averages. Use the dependency's latency distribution under representative load:

- p50 for typical behavior.
- p90/p95 to understand common tail behavior.
- p99 or higher for tail latency.
- Max/timeout counts to identify long stalls.
- Distributions segmented by operation, payload, zone, and time of day.

Timeouts set too low trigger false timeouts: the dependency could finish validly, yet the caller gives up early. Timeouts set too high retain resources longer and delay detecting dependency failures.

### 6.1. Combining SLOs and Tail Latency

If end-to-end SLOs require p99 under one second, you cannot assign a one-second timeout to each dependency and expect requests to meet the SLO. Split the budget smaller and account for fan-out, local processing, and retries.

### 6.2. Using Baselines Across Multiple Load Levels

Latency at low load can differ sharply from latency near dependency saturation. Measure under normal load, high valid load, and recovery phases. Timeouts must protect the system under target conditions without masking saturation.

### 6.3. Avoiding Raising Timeouts to Mask Capacity Issues

If p99 climbs because connection pools or databases are saturated, raising timeouts may only cause more requests to wait and elevate held concurrency. Investigate queueing and resource saturation root causes before relaxing limits.

## 7. Propagating Deadlines Across Multiple Services

When service A calls B and B calls C, the overall deadline should travel in the request context. Each hop calculates remaining time:

\[
T_{remaining} = T_{deadline} - T_{now}
\]

The downstream service caps its timeout at no more than the remaining time after subtracting necessary local processing. If remaining budget is depleted, do not initiate new calls.

### 7.1. Propagating Absolute Deadlines vs. Remaining Duration

Protocols can propagate either absolute deadlines or remaining timeouts. Absolute deadlines work well when clocks are tightly synchronized; remaining duration avoids certain wall-clock skew issues yet requires subtracting elapsed time at each hop. Use standard framework/protocol mechanisms rather than inventing ad-hoc headers.

### 7.2. Clock Skew

Do not rely on unsynchronized wall clocks to calculate cross-machine deadlines without accounting for skew. Within a single process, use monotonic clocks to measure durations. When sending deadlines across the network, understand how the framework serializes timestamps/durations.

### 7.3. Never Reset Deadlines at Each Hop

If each service applies its own default timeout afresh, the call chain can exceed the caller's deadline. Preserve the original deadline in context even when a service defines its own defaults for direct incoming calls.

## 8. Budget Allocation Example for a Multi-Dependency API

Suppose an order creation API has a 1.2-second total deadline. It must check inventory, authorize payment, and persist the order. An illustrative budget:

| Stage | Maximum Budget |
|---|---:|
| Validation and local processing | 100 ms |
| Inventory check | 250 ms |
| Payment authorization | 400 ms |
| Persist order | 200 ms |
| Response, scheduling, and reserve | 250 ms |
| Total | 1,200 ms |

If inventory and payment run in parallel, allocation differs, yet it must account for the slowest dependency and join overhead. If payment times out, the API must determine whether the outcome is unknown or unsent; never persist the order as though payment definitively failed.

These numbers merely illustrate budgeting mechanics. Real values must derive from SLOs, latency distributions, provider contracts, and step criticality.

## 9. Timeouts for Databases and Connection Pools

Database clients commonly expose several independent limits:

- Pool acquire timeout.
- Connect timeout.
- Login/authentication timeout.
- Statement/query timeout.
- Transaction timeout.
- Socket/read timeout.
- Overall request deadline.

A query timeout does not automatically cancel a server-side statement or transaction immediately. Inspect driver and database semantics to verify whether cancellation is sent and whether the server halts work.

### 9.1. Pool Wait and Pool Exhaustion

When a pool saturates, requests queue for connections. Set pool acquire timeouts shorter than the remaining query budget. If no connection is obtained, return a classified error rather than waiting until the overall deadline expires.

### 9.2. Statement Timeout

Statement timeouts shield databases from runaway queries. Choose limits by query class and workload. A batch report needs different bounds than an interactive API. Apply per-operation-class timeouts and concurrency caps on heavy queries.

### 9.3. Transaction Timeout

Long transactions hold locks and connections. If the caller times out while the transaction keeps running, lock contention persists. Tests must confirm transactions roll back or cancel per policy and do not leave locks lingering.

### 9.4. Do Not Mask Deadlocks with Long Timeouts

Deadlocks must be detected and handled according to database semantics. Overly long timeouts retain transactions and locks too long; overly short timeouts cancel valid queries. Track deadlocks separately instead of lumping all errors into timeouts.

## 10. Timeouts for HTTP/gRPC and Internal APIs

For HTTP clients, distinguish connect, response/read, call timeouts, and overall deadlines. For gRPC, propagate deadlines via RPC context so downstream servers know remaining time.

Points to verify:

- Does the client timeout cover DNS, connect, and TLS?
- Is the response timeout an idle timeout or an overall body timeout?
- Does the deadline propagate to downstream servers?
- Does the server stop work when the client cancels?
- Do proxies/service meshes enforce separate timeouts?
- Do retries in SDKs, proxies, and application code overlap?
- Do streaming calls have idle timeouts and maximum durations?

If a service mesh enforces an 800 ms timeout while the application client waits 1.5 seconds, callers will see proxy errors before the application times out. Document timeout ownership at each layer and ensure configurations do not conflict.

## 11. Timeouts for Write Operations and Unknown Outcomes

For reads, timeouts can typically return errors and retry per policy. For writes, the caller may not know whether the server committed.

For example, a payment provider commits an authorization while the response is dropped. The caller times out. Sending a fresh authorization with a new ID can create two authorizations.

Safe design:

- Use a stable operation ID/idempotency key.
- Query operation status after a timeout when supported by the API.
- Distinguish not-sent, rejected, committed, and unknown.
- Never retry side effects with a new identity.
- Provide reconciliation for prolonged unknown states.
- Persist provider references and correlation IDs.

A timeout describes the state of waiting for a response, not the final business outcome.

## 12. Retries Must Fit Within the Overall Deadline

Retries raise success probability during transient errors yet add load and elapsed time. Each attempt needs its own timeout, while the entire retry sequence must respect the overall deadline.

A simple rule:

~~~text
remaining = deadline - now
if remaining <= reserve:
    stop

attempt_timeout = min(configured_attempt_timeout, remaining - reserve)
call_dependency(attempt_timeout)
~~~

This pseudocode is illustrative; implementations must use monotonic clocks and the runtime's cancellation context.

### 12.1. Exponential Backoff and Jitter

Retry wait intervals can grow exponentially with jitter so callers do not retry simultaneously. Total attempt and delay time must fit inside the deadline. Stop retrying once budget runs out.

### 12.2. Retry Budget

Limit retry counts or retry ratios relative to original requests. If every tier independently retries 3 times across 4 tiers, one logical request generates excessive attempts. Assign clear retry ownership and measure attempt amplification.

### 12.3. Retry Only Appropriate Errors

Timeouts, connection resets, or 503s can be transient, though operation semantics still govern safety. Validation errors, permission denials, or business failures generally should not be retried. HTTP 429 may require honoring `Retry-After`.

### 12.4. Do Not Retry Once the Deadline Has Expired

A new attempt has no chance of finishing if remaining budget falls below minimum required time. Stop early and return an error with clear cause rather than launching a call guaranteed to abort.

## 13. Cancellation and Server-Side Work

When callers time out, clients should cancel requests if supported by the protocol. Servers and downstream dependency clients should propagate cancellation to child tasks.

Verify:

- Do threads or tasks receive cancellation signals?
- Are database queries cancelled?
- Are downstream HTTP calls aborted?
- Are stream/body readers closed?
- Are connections returned to the pool in a valid state?
- Do background tasks keep running after the caller gives up?
- If side effects cannot be cancelled, can operation outcomes be queried?

Cancellation is a cooperative signal; not every library or server stops instantaneously. Test actual runtime behavior and monitor lingering work after timeouts.

### 13.1. Orphan Work

Orphan work is computation continuing to consume resources after the caller has stopped waiting. Large volumes of orphan requests can overload dependencies. Measure active tasks lingering after client timeouts and how long they take to finish.

### 13.2. Do Not Cancel Durable Accepted Work

A job durably persisted to a queue may need to run even if the HTTP caller disconnects. Distinguish cancellable request computation from contractually accepted durable operations. Returning a response timeout must not delete an already-committed job.

## 14. Hedged Requests and Tail Latency

Hedged requests dispatch an additional call if the first attempt is too slow, usually targeting a different replica. This can trim tail latency for idempotent reads yet increases load and can weaken struggling dependencies.

Consider hedging only when:

- Independent replicas or endpoints exist.
- Read operations are safe and produce no side effects.
- Delay thresholds are derived from latency distributions.
- Redundant attempts are cancelled once a valid response arrives.
- Quotas and metrics bound hedge volume.
- The dependency retains capacity headroom.

Never treat hedging as unbounded retries. For writes, use hedging only when protocols and idempotency provide explicit protection.

## 15. Coordinating Timeouts, Circuit Breakers, and Bulkheads

Three mechanisms protect different failure aspects:

- Timeouts bound how long a call waits.
- Circuit breakers halt calls when a dependency fails repeatedly.
- Bulkheads cap resources/in-flight calls a dependency can occupy.

Long timeouts alone still allow many concurrent requests to wait until expiration. Circuit breakers alone leave already in-flight calls hanging. Bulkheads alone allow requests to block indefinitely for slots unless paired with pool acquire timeouts.

A complete configuration typically requires:

- Overall deadline.
- Pool/concurrency acquire timeout.
- Per-attempt timeout.
- Retry budget and backoff.
- Circuit breaker thresholds/open duration.
- Bulkhead concurrency limits.
- Cancellation propagation.

Coordinate limits to avoid protection gaps or retry loops.

## 16. Timeouts for Caches, Object Storage, and Brokers

### 16.1. Cache

Caches typically serve fast read paths. Keep timeouts short so a slow cache backend does not stall every request. When a cache times out, fall back to the source only if the source has spare capacity and the operation permits it.

### 16.2. Object Storage

Upload/download durations depend on size, bandwidth, and multipart retries. Distinguish per-part timeouts, idle timeouts, and overall operation deadlines. When an upload times out, inspect multipart state before restarting to avoid orphan parts or incomplete objects.

### 16.3. Message Broker

A publish timeout does not prove a message was not received. Use stable message IDs, producer confirmation semantics, and idempotent consumers. Consumer processing timeouts must be kept distinct from broker visibility timeouts or ack deadlines.

### 16.4. Identity Provider

Slow token endpoints or JWKS refreshes can stall many concurrent requests. Cache valid key material per TTL, enforce single-flight refreshes, and bound concurrency to prevent refresh storms. Never continue using expired credentials just to bypass a timeout.

## 17. Observing Timeouts by Dependency and Phase

A single aggregate timeout metric is insufficient for root-cause analysis. Track:

- Timeout count/rate by dependency and operation.
- Latency histograms and percentiles.
- Pool acquire wait times and pool exhaustion.
- DNS/connect/TLS/read/body durations.
- Overall deadline-exceeded counts.
- Remaining budget at each hop.
- Retry attempts, delays, and retry amplification.
- Cancellation requested/acknowledged counts.
- Orphan task counts and durations.
- Circuit breaker states and rejections.
- Bulkhead queues/rejections.
- Downstream saturation and server-side completion.

### 17.1. Distinguishing Caller Timeouts from Server Timeouts

Callers can time out before servers finish. Attach trace/correlation IDs to compare client duration, server duration, and downstream duration. If servers continue running long after client timeouts, evaluate cancellation and resource leaks.

### 17.2. Recording Remaining Budget

Logs or traces can record remaining budget at the start of every downstream call. This reveals whether services invoke dependencies with nearly no time left. Never log sensitive data in traces.

### 17.3. Metrics by Instance and Version

Timeout behavior can vary by configuration across versions or zones. Attach service version, dependency name, and operation class; avoid high-cardinality labels like request IDs.

## 18. Selecting Timeouts and Thresholds via Versioned Policies

Timeouts should be managed as owned configuration:

- Dependency and operation class.
- Connect/pool/read/call timeouts.
- Overall deadline.
- Retry attempts and backoff.
- Cancellation behavior.
- Version and change timestamp.
- Supporting SLO or latency distribution basis.

Avoid scattering arbitrary timeouts across multiple files or client wrappers. A single clear source of configuration prevents service A from using 300 ms while service B calls the same dependency with 5 seconds for no reason.

### 18.1. Safe Changes

When lowering timeouts, monitor false timeouts and error rates. When raising timeouts, monitor in-flight requests, pool occupancy, and resource saturation. Roll out changes incrementally to small cohorts if impact is significant.

### 18.2. Per-Operation Timeouts

A small key lookup and a bulk export have different profiles. Use named operation classes rather than one global timeout. Ensure callers cannot arbitrarily request long timeouts violating policy.

## 19. Timeout Test Scenarios

| Scenario | How to Reproduce | What to Verify |
|---|---|---|
| Dependency responds just under threshold | Delay slightly below timeout | Request completes normally |
| Dependency slightly exceeds threshold | Delay above timeout | Caller times out cleanly within bounds |
| Connect stall | Block handshake or accept | Connect timeout releases the call |
| Pool exhaustion | Hold connections until pool depletes | Acquire timeout triggers properly |
| Slow response body | Send headers fast, body slow | Read/overall body timeout matches semantics |
| DNS delay | Slow resolver in sandbox | DNS budget does not breach deadline |
| TLS handshake delay | Delay handshake | TLS timeout and error classification accurate |
| Tight caller deadline | Propagate near-expired deadline downstream | Service does not reset timeout |
| Retry budget exhausted | Have dependency return transient errors | No further attempts sent past deadline |
| Cancellation | Caller disconnects or cancels context | Child work halts or is tracked |
| Commit then lost response | Dependency commits then response times out | Operation ID/idempotency blocks duplicate effects |
| Multiple slow dependencies | Fault multiple fan-out branches | Total request stays within deadline |
| Timeout and recovery | Dependency slows then recovers | Retries/probes avoid secondary burst |
| Version config drift | Subset of instances uses different timeout | Drift detected and measured by version |

## 20. Running a Reproducible Test

A timeout test should:

1. Create an experiment ID and identify the dependency sandbox.
2. Record overall deadline, per-phase timeouts, and retry policy.
3. Run a baseline workload to measure normal latency.
4. Inject delay or stall at a specific phase.
5. Send requests carrying correlation IDs and operation IDs.
6. Measure caller wait duration, lingering server runtime, and dependency completion.
7. Check cancellation, connection release, and orphan work.
8. Verify data/side effects if the operation writes state.
9. Clear the fault and confirm dependency recovery.
10. Re-run light workload to confirm return to steady state.

Use fault proxies, test hooks, or dependency stubs to produce deterministic delays. Sleeps in tests can introduce controlled intervals, though synchronization barriers and timestamps are required to prevent races.

### 20.1. Testing Timeout Boundaries

Run delays below, near, and above the timeout. Account for scheduling jitter and network variance. Criteria need not demand millisecond precision, yet timeouts must fall within defined tolerances without significantly exceeding overall deadlines.

### 20.2. Testing Multi-Hop Chains

Build a chain where service A calls B which calls C. Slow C down and verify deadlines propagate to C, B cancels or finishes on time, and A responds within budget. Measure server-side work continuing after caller timeouts.

## 21. Example: API Calling Inventory and Payment

An order creation API has a 1.5-second deadline. Inventory check and payment authorization are mandatory dependencies. Payment exhibits greater latency variance than inventory.

A sound design requires:

- Allocating budgets for validation, inventory, payment, persistence, and response.
- Configuring separate pool/connect/read timeouts per dependency.
- Propagating remaining deadlines to both services.
- Never retrying payment with a new operation ID.
- When payment outcome is unknown, querying status or routing to reconciliation.
- Cancelling remaining calls when operations cannot proceed and cancellation is safe.
- Returning success only after durable state is secured.

### 21.1. Fault Scenario

Make inventory respond after its timeout while payment commits with a delayed response. Verify the API does not wait past its deadline, payment is not executed twice on retry, and the order does not transition to paid if outcomes remain unverified.

### 21.2. Evidence

Record end-to-end duration, remaining budget at each hop, timeout phase, retry count, payment operation ID, server completion time, cancellation result, and reconciliation status.

## 22. Pass Criteria

A test can specify the following criteria:

- Every dependency/operation has an explicit timeout and owner.
- Total timeouts do not exceed end-to-end deadlines after local processing and reserves.
- Pool acquire, connect, TLS, read, and overall call semantics are properly distinguished.
- Deadlines propagate across hops without being reset.
- Retries stay within remaining deadlines and global budgets.
- Timeouts/cancellations leave no uncontrolled orphan work.
- Write operations enforce idempotency and unknown-outcome handling.
- Slow dependencies do not exhaust threads, connections, or worker pools.
- Circuit breakers and bulkheads properly complement timeouts.
- Timeout rates, phase latencies, and downstream completions are observed.
- When dependencies recover, retries avoid causing a fresh burst.
- End-to-end SLIs and business invariants hold under defined scenarios.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Single global timeout | Mismatched to individual dependencies/operations | Set timeouts per dependency and phase |
| Resetting deadlines at every hop | Total latency breaches caller budget | Propagate deadlines end to end |
| Configuring only read timeout | Pool waits or connects can hang | Configure timeouts for each phase |
| Long timeouts to avoid errors | Requests tie up resources too long | Base timeouts on SLOs and latency distributions |
| Overly short timeouts | False timeouts and needless retries | Measure tail latency under representative load |
| Unbounded retries | Retry storms and overload | Enforce deadlines, backoff, jitter, budgets |
| Retrying writes with new IDs | Duplicate side effects | Use stable idempotency keys |
| Treating timeout as failure | Duplicate transactions or faulty reconciliation | Query operation status |
| Skipping cancellation propagation | Orphan work keeps consuming resources | Propagate cancellation and measure results |
| Measuring only aggregate timeouts | Cannot isolate slow phase | Collect metrics by DNS/pool/connect/read |
| Ignoring fan-out | One slow branch breaks total deadline | Budget according to dependency graph |
| Ignoring proxies/service meshes | Layer timeouts conflict | Map timeouts across the entire call path |

## 24. Pre-Conclusion Checklist

- [ ] Caller end-to-end deadlines and SLOs are defined.
- [ ] Sequential/parallel dependency graph is mapped.
- [ ] Timeouts are configured per dependency and operation.
- [ ] Pool acquire, DNS, connect, TLS, read/body, and overall timeouts are properly understood.
- [ ] Budgets reserve margin for internal processing and responses.
- [ ] Deadlines propagate across services without resetting at hops.
- [ ] Clocks and remaining-duration calculations are defined.
- [ ] Retries are bounded with backoff, jitter, and retry budgets.
- [ ] Side effects carry operation IDs/idempotency and unknown-outcome handling.
- [ ] Cancellation propagates to dependencies and orphan work is measured.
- [ ] Circuit breakers, bulkheads, and timeouts share coordinated policies.
- [ ] Dependency latencies and timeouts are measured across load levels.
- [ ] Test scenarios include delays below, near, and above thresholds.
- [ ] Tests cover pool exhaustion, connection stalls, slow bodies, and multi-hop chains.
- [ ] Evidence correlates callers, services, dependencies, and operations.
- [ ] After clearing faults, dependencies and SLIs return to steady state.

Per-dependency timeout limits let requests fail cleanly when a component slows down while protecting resources so the rest of the system continues serving. Timeouts must be carved from end-to-end deadlines, reflect individual connection phases, and propagate across services. Retries must stay within remaining budgets; cancellation must halt unneeded work; writes must handle unknown outcomes through idempotency and reconciliation. When tests measure both caller wait times and lingering server-side execution, teams can prove timeouts genuinely contain blast radius rather than merely converting slow failures into early error responses.
