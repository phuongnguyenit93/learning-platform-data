# Circuit Breakers, Bulkheads, and Isolating Cascading Failures

In a system composed of multiple services, a slow or down component can affect components that are otherwise healthy. For instance, an API service receives user requests and calls a payment service, a profile service, and a database. If the payment service responds very slowly, the API's threads can be tied up waiting. New requests continue arriving, queues grow, and memory and connection pools steadily drain. Eventually, the API may stop serving even requests that do not involve payments at all.

**Circuit breakers** and **bulkheads** are two design patterns that limit the blast radius of incidents. A circuit breaker stops calling a dependency showing signs of failure to avoid repeating requests bound or likely to fail. A bulkhead partitions resources into isolated compartments so one workload group cannot exhaust all threads, connections, queues, or memory needed by another. Combined with timeouts, controlled retries, and fallbacks, they help systems degrade within bounds instead of collapsing in a chain reaction.

This lesson belongs to the **Fault Tolerance** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects processes, threads, synchronization, networking, and distributed systems to explain how faults propagate across dependencies, how to bound resources, and how to design behavior when a component is unavailable.

After this lesson, you will be able to:

- Explain failure propagation, cascading failure, and overload feedback loops.
- Distinguish circuit breakers, bulkheads, timeouts, retries, and fallbacks.
- Describe the three states—Closed, Open, and Half-Open—of a circuit breaker.
- Choose appropriate statistical windows, failure thresholds, minimum call counts, and open durations.
- Design bulkheads using thread pools, semaphores, connection pools, and bounded queues.
- Combine timeouts, deadlines, retry budgets, exponential backoff, and jitter.
- Determine which operations are safe to retry and when idempotency is required.
- Select fallbacks or graceful degradation aligned with data and business semantics.
- Read metrics, logs, and traces to detect propagating failures.
- Analyze a dependency chain and propose isolation boundaries.

## 1. Why can errors propagate?

In a simple system, a failing component may only disable a single feature. In a distributed system, one request typically traverses multiple services and shared resources. When a dependency slows down or fails, components calling it may hold onto resources longer than normal.

### 1.1. Dependencies and failure scope

Suppose a request follows this chain:

```mermaid
flowchart LR
    U["Client"] --> A["API service"]
    A --> P["Profile service"]
    A --> O["Order service"]
    O --> Pay["Payment service"]
    O --> DB["Order database"]
```

API depends on Profile and Order. Order depends on Payment and the database. If Payment is slow, Order waits longer; API also waits on Order; eventually threads and connections across multiple layers are tied up.

A dependency can be:

- A remote service over HTTP, RPC, or a message broker.
- A database, cache, object storage, or filesystem.
- A thread pool, connection pool, or internal queue.
- An authentication service, DNS, logging, or configuration system.
- Shared hardware devices or resources.

Crashes are not the only danger. A dependency responding very slowly, returning invalid data, or failing partially can also force callers to tie up resources and stretch request durations.

### 1.2. Cascading failure

A **cascading failure** is a situation where an initial incident causes multiple other components to degrade or stop functioning in a chain reaction.

A common sequence:

1. A database or auxiliary service begins running slowly.
2. Caller requests hold threads and connections longer.
3. Waiting request counts rise; queues and memory grow.
4. Thread pools or connection pools are exhausted.
5. Requests unrelated to the failing dependency are also blocked.
6. Timeouts and retries generate extra requests into the overloaded system.
7. Multiple services degrade together, making recovery harder.

### 1.3. Overload feedback loop

A system can enter a positive feedback loop:

```mermaid
flowchart TD
    A["Dependency slow or failing"] --> B["Requests hold resources longer"]
    B --> C["Pools exhaust and queues grow"]
    C --> D["Latency and timeouts rise"]
    D --> E["Retries add extra load"]
    E --> A
```

As latency rises, the time each request occupies a thread also rises. If arrival rate stays constant, concurrency increases according to Little's Law: `L = λ × W`, where L is the average number of items in the system, λ is arrival rate, and W is average time spent in the system. When W grows while λ stays fixed, L increases and more resources are required.

## 2. Protective mechanisms and their roles

Circuit breakers and bulkheads solve two different parts of the problem. Timeouts, retries, and fallbacks complement them to control wait durations and failure behavior.

| Mechanism | Question it answers | Goal |
| --- | --- | --- |
| Timeout / deadline | How long to wait at most? | Bound how long resources are held |
| Retry | Should this be attempted again? | Overcome transient errors |
| Circuit breaker | Should calls to this dependency continue right now? | Stop sending requests to a failing dependency |
| Bulkhead | How many resources can a workload group consume at most? | Prevent one group from exhausting all resources |
| Fallback | When the primary operation fails, what can be returned? | Maintain controlled degraded functionality |
| Rate limit / load shedding | Should more work be accepted? | Keep the system within capacity limits |

No single mechanism replaces the others. A circuit breaker does not free an already-blocked thread if a call lacks a timeout; a bulkhead does not heal the dependency; retries cannot fix permanent errors.

## 3. What is a circuit breaker?

A **circuit breaker** is a design pattern that monitors call outcomes to a dependency and temporarily blocks new calls when the error rate or count exceeds a threshold. Its name comes from electrical circuit breakers: when abnormal conditions are detected, the circuit trips to prevent further damage; after a period, the system tests recovery in a controlled manner.

### 3.1. Goals

- Avoid repeatedly calling a dependency that is failing or overly slow.
- Reduce threads and connections tied up in calls unlikely to succeed.
- Shield the dependency from heavy retries or new incoming traffic.
- Let the caller fail fast or invoke a fallback.
- Give the dependency breathing room to recover.

Circuit breakers are usually wrapped around calls to a specific dependency rather than wrapping the entire application indiscriminately.

### 3.2. A circuit breaker is not a retry

Retries re-execute an operation after an error considered transient. A circuit breaker decides whether a new call is allowed to start based on state and outcome history.

Unbounded retries can worsen overload. When a circuit breaker opens, new calls are typically rejected immediately without hitting the dependency. Both mechanisms must coordinate so retries do not defeat the protection.

### 3.3. A circuit breaker does not fix the dependency

When a breaker is open, the downstream service may still be broken. The breaker merely isolates the caller from continuing to call it for a window; it does not restart, repair data, or restore the dependency.

## 4. Three states of a circuit breaker

The common model has three states: **Closed**, **Open**, and **Half-Open**.

### 4.1. Closed — allow calls

In the Closed state, requests flow through to the dependency. The breaker records outcomes such as success, failure, or timeout over a statistical window.

If the failure rate, consecutive failure count, or slow-call rate exceeds configured thresholds, the breaker transitions to Open.

### 4.2. Open — trip and short-circuit calls

In the Open state, the breaker rejects new calls immediately or routes to a fallback. The dependency receives no further requests from this caller while the breaker stays open.

After a configured wait period (*open duration* or *wait duration in open state*), the breaker transitions to Half-Open.

### 4.3. Half-Open — probe recovery

Half-Open allows a small number of probe requests through to check whether the dependency has recovered.

- If enough probes succeed per policy, the breaker closes.
- If probes fail or exceed latency thresholds, the breaker re-opens.
- Requests beyond the allowed probe limit may be rejected or fall back while probing is underway.

Half-Open prevents hundreds of requests from flooding the dependency simultaneously the moment the Open timer expires.

### 4.4. State diagram

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure / slow-call rate exceeds threshold
    Open --> HalfOpen: Wait duration expires
    HalfOpen --> Closed: Probes succeed
    HalfOpen --> Open: Probes fail
```

### 4.5. Timeline example

Suppose a breaker tracks the most recent 20 calls:

1. While all 20 calls succeed, the state stays Closed.
2. If 12 calls fail and the error rate exceeds the 50% threshold, the breaker opens.
3. For the next 10 seconds, new calls fail fast.
4. After 10 seconds, the breaker enters Half-Open and permits 2 probes.
5. If both probes succeed, the breaker closes; if a probe fails, the breaker re-opens per policy.

This is an illustrative example. Thresholds, windows, and probe counts must be chosen according to actual traffic, latency, and dependency characteristics.

## 5. Configuring circuit breaker thresholds

An overly sensitive breaker may trip on a few random blips; an overly sluggish breaker lets many requests tie up resources while the dependency is already degraded.

### 5.1. Failure rate threshold

**Failure rate** is the proportion of recorded calls classified as failures within the observation window:

$$
FailureRate = \frac{FailedCalls}{RecordedCalls} \times 100\%
$$

For example, 8 failures out of 20 recorded calls gives a 40% failure rate. With a 50% threshold, the breaker does not open on this metric alone.

### 5.2. Minimum number of calls

Rates should not be computed on tiny sample sizes. One failure in one call yields 100%, yet could just be a single transient glitch.

**Minimum number of calls** specifies the minimum sample size required before the breaker evaluates failure rate. At low traffic volumes, the window may need a longer duration or alternate signals.

### 5.3. Sliding window

Breakers commonly use one of two window types:

- **Count-based window:** records the outcomes of the last N calls.
- **Time-based window:** records outcomes over a recent time interval.

Count-based suits fixed-sample evaluation; time-based keeps the window meaningful over time when traffic fluctuates. Both must avoid tripping on too few samples.

### 5.4. Slow call rate

A dependency can still return success responses yet respond far too slowly. Counting only exceptions misses the fact that it is holding threads and connections too long.

**Slow call rate** tracks the fraction of calls exceeding a duration threshold. For example, if over 60% of calls take more than 800 ms within a sufficiently large window, the breaker can open even if most calls eventually succeed.

### 5.5. Open duration and probe limit

Too short an Open duration causes the breaker to flap open/closed before the dependency stabilizes. Too long an Open duration causes callers to reject requests even after the dependency has recovered.

Half-Open must bound concurrent probes or total probes. Small probe counts limit test traffic, though they take slightly longer to confirm recovery.

### 5.6. Classifying outcomes

Not every error reflects an unhealthy dependency:

- HTTP 5xx, connection resets, and timeouts are typical candidates to count as failures.
- HTTP 4xx caused by invalid input are business/client errors and should not trip the breaker.
- Local validation errors or caller programming bugs do not necessarily reflect dependency health.
- Cancellations caused by the upstream client disconnecting may need to be excluded from breaker statistics.

Classification rules depend on protocol and libraries. Counting every exception as a failure lets caller-side errors falsely trip the breaker.

## 6. What is a bulkhead?

A **bulkhead** is a design pattern that partitions resources into independent compartments so an outage or heavy load in one compartment does not exhaust resources in others. The name comes from ship hull bulkheads: one flooded compartment does not necessarily sink the entire ship.

### 6.1. Goals

- Bound concurrent requests to each dependency.
- Prevent one group of requests from tying up all threads or connections.
- Separate workloads by tenant, request type, or priority.
- Preserve reserved capacity for critical features.
- Limit blast radius when a component slows down or fails.

### 6.2. Example without a bulkhead

An API shares a single 100-thread pool across three dependencies:

| Dependency | Pending calls |
| --- | ---: |
| Profile | 10 |
| Payment | 80 |
| Search | 10 |

If those 80 payment calls hang, they can consume nearly the entire pool. New profile or search requests have no threads left to run, even though those dependencies are completely healthy.

### 6.3. Example with a bulkhead

Assign separate pools or semaphores:

| Dependency | Concurrency limit |
| --- | ---: |
| Profile | 30 |
| Payment | 20 |
| Search | 20 |
| Reserve / coordination | 30 |

If payments slow down, at most 20 calls in that compartment tie up resources. Other compartments retain capacity. These numbers are illustrative; actual sizing must reflect CPU cores, resource hold times, and downstream limits.

## 7. Ways to implement bulkheads

Bulkheads can be applied at multiple layers, from in-process semaphores to container or cluster boundaries.

### 7.1. Thread-pool bulkhead

Each dependency or workload group uses a dedicated thread pool with its own worker count and queue.

Advantages:

- A slow dependency cannot exhaust workers belonging to other dependencies.
- Timeouts, queues, and priorities can be configured independently.
- Busy workers and queue depth are easy to observe per compartment.

Costs:

- Increases thread counts and stack memory.
- Context-switching and scheduling overhead can rise.
- Too small a pool limits throughput; too large a pool causes oversubscription.

Never spawn an unbounded thread pool per request or per customer. Pools require bounded worker counts and bounded queues.

### 7.2. Semaphore bulkhead

A semaphore limits concurrent calls without necessarily creating separate thread pools. Before calling the dependency, a request must acquire a permit; upon completion or failure, the permit is released.

```text
if acquirePermit():
    try:
        callDependency()
    finally:
        releasePermit()
else:
    rejectFastOrFallback()
```

Semaphores suit runtimes that already manage threads or async tasks. Ensure permits are always released along every path, including exceptions and cancellations. Leaking permits gradually shrinks capacity until no calls are permitted.

### 7.3. Connection-pool bulkhead

Each dependency or workload can have its own connection pool with a maximum size. When one database or service slows down, it cannot consume all connections reserved for other dependencies.

Connection pools must bound:

- Total connections.
- Wait time to acquire a connection.
- Connection hold duration.
- Idle timeouts and validation policies.

Increasing pool size does not always increase throughput. If a database only handles 50 concurrent queries efficiently, opening 500 connections can worsen queuing and contention.

### 7.4. Bounded queues and load shedding

Queues must have bounded capacity. When full, the system can reject early, return a retryable error, or degrade functionality.

Unbounded queues turn overload into huge latency and consume memory until the process hits OOM. Bounded queues create an explicit control point.

Load shedding drops excess work before it consumes substantial resources. Prioritize critical requests and avoid arbitrarily dropping operations that have already triggered side effects.

### 7.5. Process, container, and node isolation

At larger scale, workloads can be split into separate processes, containers, VMs, or nodes. These boundaries provide different resource limits and fault domains:

- Processes separate address spaces and contain certain memory faults.
- Containers/cgroups enforce CPU, memory, PID, and I/O limits.
- VMs establish separate guest kernels.
- Dedicated nodes or clusters isolate hardware failures or local overload.

These boundaries carry operational, networking, and data-sync costs. Containers do not automatically provide absolute fault isolation because they may still share kernels, host networks, storage, or control planes.

## 8. Timeouts, deadlines, and cancellation

Circuit breakers must be paired with timeouts. If a call can wait forever, the breaker can stop new requests while already-running requests still tie up threads, connections, and memory.

### 8.1. Timeout

A **timeout** is the maximum wait time for a specific operation. When it expires, the caller stops waiting and treats the outcome as a timeout/failure.

Timeouts should be configured for:

- Acquiring a connection from a pool.
- Establishing TCP/TLS connections.
- Sending requests and receiving responses.
- Database reads/writes.
- Waiting on locks or semaphores.
- Waiting on queues or messages.

Timeouts across layers must align. If an application timeout is 2 seconds while the database query timeout is 10 seconds, the caller may give up while the query keeps consuming backend resources.

### 8.2. Deadline

A **deadline** is an absolute point in time by which the request must finish. A request with a 1-second total budget might allocate:

- 100 ms for authentication.
- 500 ms for dependency queries.
- 200 ms for processing and serialization.
- 200 ms buffer for networking and scheduling.

Downstream services should receive the remaining deadline rather than each layer starting an independent full-length timeout. If every layer sets an independent 1-second timeout, a 4-layer chain can stretch to nearly 4 seconds.

### 8.3. Cancellation

When a client times out or cancels a request, the caller should propagate cancellation to downstream operations if the protocol and runtime support it. Otherwise, work can keep running and wasting resources even though the result is no longer needed.

Cancellation must handle side effects safely. Canceling a write call does not prove the server did not commit data; callers must check status or use idempotency keys.

## 9. Controlled retries

Retries can recover from transient errors such as brief packet loss, leader elections, or a connection reset. Yet retries also add load and can amplify incidents.

### 9.1. Retry only with good reason

Before retrying, verify:

- Is the error likely transient or permanent?
- Is the operation idempotent?
- Does the request still have deadline remaining?
- Is the dependency already overloaded or is the breaker Open?
- Are multiple layers retrying simultaneously?

Do not retry validation errors, permission denied, or malformed inputs unless the input changes.

### 9.2. Exponential backoff

Exponential backoff increases wait duration after each retry. In the formula, `n` starts at 0 on the first retry:

$$
delay_n = min(maxDelay, baseDelay \times 2^n)
$$

Example with base delay 100 ms and max delay 1,600 ms:

| Retry attempt | Delay before jitter |
| ---: | ---: |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |

Bound max delay and attempt counts so requests do not wait forever.

### 9.3. Jitter

If thousands of clients retry simultaneously on an identical schedule, they can create a synchronized load spike (*thundering herd*). Jitter adds random variation to wait times to spread requests out.

For instance, full jitter picks a random delay between 0 and the current backoff cap. Other jitter strategies may use narrower intervals as needed.

### 9.4. Retry budget

A **retry budget** limits the ratio or count of retries relative to original requests over a time window. When the budget runs out, the system rejects new retries to avoid worsening overload.

You can cap retries per request as well as aggregate service retry rate. Avoid retrying at every layer: if three layers each retry 3 times, one original request can spawn many downstream calls.

### 9.5. Idempotency

An **idempotent** operation can be repeated without altering the final business outcome beyond the first successful execution.

GET requests are typically designed to have no side effects; POST requests creating payments or orders may not be idempotent if every call creates a new transaction.

For writes, use persistent idempotency keys or request IDs so the server recognizes resends of the same intent. Retry only when you know how to handle responses lost after the server executed the side effect.

## 10. Fallbacks and graceful degradation

When a circuit breaker is Open or a bulkhead rejects a call, the application must decide on alternate behavior. A **fallback** is a substitute outcome or execution path; **graceful degradation** preserves core functionality while temporarily reducing or dropping secondary features.

### 10.1. Types of fallbacks

- Return the latest cached data with a clear timestamp.
- Use safe default values for non-essential features.
- Return partial information and mark missing sections.
- Enqueue work for asynchronous processing if business rules permit.
- Return a retryable error with a status code or suggested wait time.
- Temporarily disable secondary features such as recommendations, analytics, or personalization.

### 10.2. Fallbacks must be semantically valid

Not all stale data is safe:

- Stale product prices can cause incorrect transactions.
- Stale payment statuses can lead to duplicate recording.
- Stale profile cache may be acceptable if update timestamp is clearly shown.
- Default values for access permissions must never elevate user privileges.

Fallbacks must be evaluated for consistency, data freshness, security, and business impact.

### 10.3. Fail fast

When a breaker is Open or a bulkhead is out of permits, failing fast gives callers an immediate response rather than queuing behind a broken dependency. Returned errors should be clear, such as service unavailable or dependency overloaded, so clients can react appropriately.

Never return fake success if a critical operation never executed. When using fallbacks, responses should distinguish fallback data from authoritative data whenever that matters to users.

## 11. Combining circuit breakers and bulkheads

These two patterns reinforce each other:

- Bulkheads bound how many calls are active or queued.
- Timeouts bound how long a call holds resources.
- Circuit breakers stop initiating additional calls when a dependency shows failure patterns.
- Budgeted retries only retry transient errors when time remains.
- Fallbacks or fail-fast dictate the response when the dependency cannot be called.

### 11.1. Processing order

A conceptual flow:

```mermaid
flowchart TD
    A["Request arrives"] --> B["Check deadline and policy"]
    B --> C{"Circuit breaker allows?"}
    C -- "No" --> F["Fallback or fail fast"]
    C -- "Yes" --> D{"Acquire bulkhead permit?"}
    D -- "No" --> F
    D -- "Yes" --> E["Call dependency with remaining timeout"]
    E --> G{"Outcome"}
    G -- "Success" --> H["Return result"]
    G -- "Transient error and budget left" --> I["Backoff + jitter then retry"]
    I --> C
    G -- "Other error" --> F
```

Exact order depends on library conventions and sync/async models. For example, permits may be acquired before checking the breaker in some designs; what matters is never holding a permit while sleeping for backoff and always releasing permits after each attempt completes.

### 11.2. Do not hold resources during retry delays

If a thread or semaphore permit is held throughout backoff sleep, retries can exhaust the bulkhead even when zero calls are actively hitting the dependency.

Designs should normally:

1. Execute one attempt within the remaining timeout.
2. Release the connection/permit after the attempt.
3. Wait through backoff without holding downstream resources.
4. Re-check deadline, retry budget, and breaker before the next attempt.

### 11.3. Partitioning by dependency and priority

You do not necessarily need a separate pool for every endpoint. Workloads can be grouped by dependency or shared resource type. However, features of differing criticality should have explicit budgets so background jobs cannot starve interactive user requests.

## 12. Example: an order service depending on payments

Suppose Order Service handles 500 requests/s. Each request must call Payment Service; Payment normally replies in 80 ms, but an incident pushes p99 to 5 seconds and many calls time out.

### 12.1. Without protection

- 500 requests/s keep arriving at Order.
- Payment calls tie up workers for ~5 seconds.
- By Little's Law, pending calls can approach ~2,500 if arrival rate and wait time persist as assumed.
- Thread pools and connection pools fill up.
- Requests checking order status or operations not needing payment also suffer if they share the pool.
- Retries push extra load onto Payment while it is already degraded.

The figure 2,500 is an illustrative estimate: `L = λ × W = 500 × 5`. Actual behavior also depends on concurrency limits, queues, timeouts, error rates, and request mix.

### 12.2. Design with a bulkhead

Order Service allocates at most 40 concurrent calls and a short queue for Payment. Requests beyond that limit are rejected early or shifted to an asynchronous payment flow if business logic permits.

Order-status read requests use a separate pool or semaphore, so those 40 Payment calls cannot exhaust their workers.

### 12.3. Adding a circuit breaker

The breaker monitors Payment's failure rate and slow-call rate. Once thresholds are crossed with enough samples, it opens for a period. Order Service stops calling Payment, returning an "in processing" status or a retryable error per API contract.

After the Open window, a few probes pass through. If Payment has recovered, the breaker closes. If still failing, it re-opens and continues protecting the caller.

### 12.4. Safe payment flow

Payments have side effects and cannot be retried blindly. Order Service needs a stable idempotency key or transaction ID for the same payment intent. If a timeout occurs after Payment captured funds but the response was lost, the caller must query status by ID or resend with the same idempotency key, avoiding creating a second transaction.

## 13. Observability and operations

Circuit breakers and bulkheads are only useful when their states are observable. Monitor both caller and dependency.

### 13.1. Circuit breaker metrics

- Current state: Closed, Open, or Half-Open.
- State transition counts.
- Failure rate and slow-call rate.
- Permitted, rejected, and probe call counts.
- Errors by type: timeout, connection error, HTTP status, cancellation.
- Time spent in Open state.

### 13.2. Bulkhead metrics

- Active and idle workers.
- In-use and available permits.
- Queue depth, queue wait time, and queue-full counts.
- Requests rejected by the bulkhead.
- Connection pool active/idle/pending counts.
- Thread counts, memory, and context switches where relevant.

### 13.3. Dependency and request metrics

- Request rate, success/error rate, and latency percentiles.
- Timeouts, retry attempts, and retry budget exhaustion.
- Deadline exceeded and cancellation counts.
- Downstream saturation, CPU, memory, I/O, and queues.
- Fallback counts and degraded response ratio.

### 13.4. Logs and distributed traces

Logs should capture dependency, operation, timeout, breaker state, attempt number, and fallback reason without logging secrets or sensitive data.

Distributed traces reveal how long a request waited at each dependency, where retries occurred, and which service contributed most latency. Propagate trace context across RPC/messaging while avoiding excessive spans that drive up overhead.

### 13.5. Behavioral alerting

Do not alert merely because a breaker opened; a breaker may trip briefly during normal deployments. Combine signals:

- Dependency error rate and latency.
- Requests rejected by the breaker.
- Sustained bulkhead saturation.
- Unusual spikes in retry rate.
- End-to-end feature error rate and SLOs.

## 14. Testing fault isolation

Do not test only the happy path. Simulate slow, failing, and recovering dependencies to confirm the system responds properly.

### 14.1. Test scenarios

- Dependency consistently returns 5xx.
- Dependency stops responding or responds past timeout.
- Connections reset between request and response.
- Dependency succeeds slower than the slow-call threshold.
- Bulkhead queue fills up.
- One tenant group sends heavier load than normal.
- Dependency recovers after an Open period.
- Response is lost after side effects already committed.

### 14.2. Verification criteria

- Requests do not hold threads/connections indefinitely.
- Breaker transitions to Open accurately when sample minimums and thresholds are met.
- Half-Open permits only the configured number of probes.
- Bulkheads protect pools for unrelated workloads.
- Retries are bounded and apply backoff/jitter.
- Permits/connections are released across success, failure, and cancellation paths.
- Fallbacks do not violate business correctness.
- When the dependency recovers, the system returns to normal without a massive burst.

### 14.3. Fault injection and chaos testing

Fault injection can introduce latency, drop requests, reset connections, or force dependency errors in test environments. Chaos testing extends validation by injecting controlled faults within a defined scope and duration.

Start in test environments or a small observable blast radius. Set abort criteria and monitor SLOs to avoid causing unintended damage.

## 15. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Circuit breakers fix the dependency." | They pause calls for a window and test recovery; they do not fix services or data. |
| "Open breaker means all requests fail." | Callers can use fallbacks or alternate paths; only calls through that breaker are blocked. |
| "Bulkhead and circuit breaker are the same." | Bulkheads cap resource allocation; breakers block calls based on error signals. |
| "Timeouts alone prevent cascading failure." | Timeouts cap wait duration, yet many concurrent calls can still pile up; bulkheads and load shedding are also needed. |
| "More retries always mean higher reliability." | Unbounded retries amplify load and can create duplicate side effects. |
| "Every HTTP 4xx should open the breaker." | Client/input errors rarely reflect dependency health; classify errors carefully. |
| "Half-Open lets all requests through." | It allows only a limited number of probes to test recovery. |
| "Larger thread pools always raise throughput." | Oversized pools cause oversubscription, queuing, and downstream contention. |
| "Long queues prevent losing requests." | Unbounded queues spike latency and memory until the system crashes. |
| "Fallbacks can always serve stale cache." | Stale data can be wrong or unsafe for payments, permissions, and sensitive workflows. |
| "Client timeout means the server never ran." | The server may have finished the side effect while the response was lost; use idempotency or status queries. |
| "Containers guarantee total fault isolation." | Containers usually share a kernel and may share network, storage, or control planes. |

## 16. Self-check questions

**Question 1.** What is a cascading failure?

**Answer:** An incident in one component spreading across dependent components, causing multiple parts of the system to degrade or fail together.

**Question 2.** What are the three main states of a circuit breaker?

**Answer:** Closed permits calls and records outcomes; Open blocks new calls; Half-Open allows a limited number of probes to test recovery.

**Question 3.** Why does a circuit breaker need a minimum number of calls?

**Answer:** To avoid tripping the breaker based on failure rates from too small a sample size.

**Question 4.** How does a bulkhead protect a system?

**Answer:** By partitioning thread, connection, permit, or queue limits per dependency/workload so one area cannot exhaust resources needed by others.

**Question 5.** Distinguish timeout and deadline.

**Answer:** A timeout caps the duration of a single operation; a deadline is the final absolute time by which the entire request must finish and can propagate across layers.

**Question 6.** Why do retries need exponential backoff and jitter?

**Answer:** Backoff reduces retry frequency over time; jitter disperses retry timestamps so many clients do not create synchronized bursts.

**Question 7.** When is an idempotency key needed?

**Answer:** When retrying operations with side effects, especially if the caller might lose the response after the server executed the operation.

**Question 8.** Why should semaphore permits not be held during backoff waits?

**Answer:** Because permits stay occupied even while no downstream call is executing, needlessly starving the bulkhead's capacity.

**Question 9.** Name one risk of falling back to stale cached data.

**Answer:** Stale data can drive wrong decisions, such as showing outdated payment statuses or inaccurate prices.

**Question 10.** Which metrics confirm that a bulkhead is protecting properly?

**Answer:** Active workers/permits, queue depth and wait time, rejected request counts, connection pool usage, and latencies/SLOs of unrelated workloads.

## Key takeaways

A fault in one dependency can tie up threads and connections, grow queues, trigger timeouts, and fuel retries; that feedback loop drives cascading failure. Circuit breakers monitor call outcomes and transition between Closed, Open, and Half-Open to stop calling degraded dependencies and probe recovery safely. Bulkheads partition resources using thread pools, semaphores, connection pools, bounded queues, or process/container boundaries.

Timeouts and deadlines bound how long resources are held; retries require conditional filtering, exponential backoff, jitter, retry budgets, and idempotency; fallbacks must preserve business semantics. Combine mechanisms per dependency, observe breaker state, bulkhead utilization, latency, error rate, and retry rate. Test failure, slowness, recovery, and lost post-side-effect responses. The goal is containing blast radius so healthy features keep serving.
