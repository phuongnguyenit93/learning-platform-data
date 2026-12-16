# Multi-Tier Call Chains and Cascading Failures

A user request typically traverses multiple services before completing. An API gateway may call an order service; the order service calls inventory, pricing, and payment; those services in turn call databases, caches, or external providers. When one link becomes slow or fails, the impact can propagate backward up the call chain and sideways to unrelated features sharing the same resources.

Retries and timeouts help a call survive transient errors, yet when configured independently across multiple tiers, they can amplify load right when the system is weakest. A single initial request can generate dozens or hundreds of attempts at deep dependencies. Long timeouts hold threads and connections; synchronized retries create bursts; callers keep retrying while servers are still processing earlier requests. As a result, a localized fault turns into a cascading failure—queues grow, resources exhaust, and healthy services begin failing too.

This lesson focuses on multi-tier call chains, how errors propagate through dependency graphs, and mechanisms to control load amplification. The goal is to build test scenarios capable of identifying which requests generate load at each hop, where retries originate, how much deadline remains, which resources are held, and whether the system contains the blast radius.

## 1. Multi-Tier Call Chains and Failure Scope

A multi-tier (multi-hop) call chain is the path a request takes across multiple components to complete a journey. A simple example:

~~~text
Client
  |
  v
API Gateway
  |
  v
Order Service
  |-------------------|
  v                   v
Inventory Service   Pricing Service
  |                   |
  v                   v
Inventory DB         Pricing DB
  |
  v
Payment Service
  |
  v
Payment Provider
~~~

In real systems, a service may call multiple dependencies sequentially or in parallel. A dependency may also be shared across multiple business flows. Consequently, a failure in one service impacts not only direct callers, but every dependent branch.

Key terms to distinguish:

- **Caller:** component initiating the call.
- **Callee:** component receiving the call.
- **Hop:** a single call edge between two components.
- **Call chain:** the sequence of hops for a request.
- **Fan-out:** one request issuing multiple child calls.
- **Fan-in:** one component receiving calls from multiple callers.
- **Critical path:** the dependency path determining end-to-end journey completion time.
- **Shared dependency:** a dependency shared across multiple journeys.

A request can have wide fan-out even with shallow depth—for instance, an order service calling 8 pricing or policy services in parallel. Conversely, a chain with few branches but many sequential hops can suffer high latency as hop durations accumulate.

## 2. Why a Failure at One Hop Propagates

Suppose service B becomes slow. Service A calls B and holds a request thread waiting for a response. As waiting requests pile up, A exhausts its thread pool or connection pool. A starts returning timeouts to the gateway. The gateway may retry requests, increasing the call rate to A. If A also retries B, load on B increases further. Unrelated requests sharing A's pools slow down or fail as well.

A propagation chain typically unfolds as follows:

1. A dependency slows down or begins returning errors.
2. Callers hold threads, connections, buffers, or slots for extended periods.
3. In-flight requests and queue depths rise.
4. Timeouts appear at callers or clients.
5. Retries issue new attempts while earlier attempts may still be running.
6. The added load slows the dependency down further.
7. Other callers sharing the dependency or resources also degrade.
8. Health checks, retries, and background tasks may add even more load.
9. Multiple tiers cross thresholds together and the outage widens.

This forms a positive feedback loop: failures increase load, load increases failures, and failures trigger more retries. An outer-layer timeout does not prove inner work has stopped. If the server keeps processing after the client times out, retries can execute concurrently with earlier requests and cause duplicate effects.

## 3. Reading Dependency Graphs and Determining Blast Radius

Before testing, map the call graph of critical journeys. Each node represents a service or dependency; each edge records call direction, protocol, timeout, retry policy, and shared resources.

Example inventory table:

| Caller | Callee | Call Type | Timeout | Retry | Notable Resource |
|---|---|---|---|---|---|
| Gateway | Order API | Synchronous HTTP | 2 seconds | 1 time at client | Gateway worker |
| Order | Inventory | Synchronous HTTP | 500 ms | 1 time | Connection pool |
| Order | Pricing | Synchronous HTTP | 400 ms | None | Pricing quota |
| Order | Payment | Synchronous HTTP | 1 second | Per idempotency | Payment sandbox |
| Payment | Provider | External HTTP | 700 ms | Bounded | Provider quota |
| Order | Notification | Asynchronous message | Per broker | Broker redelivery | Queue and consumer |

Numbers are illustrative only. Actual configurations must be read from application code, client libraries, service meshes, and gateways; do not infer timeouts/retries solely from architecture diagrams.

For each dependency, determine:
- Is it on the critical path?
- Does a failure there break the entire journey or only a secondary feature?
- Is there a fallback or degraded mode?
- Is it shared across multiple callers?
- Where are retries executed: caller, proxy, mesh, or callee?
- Does a timeout cancel server-side work or merely stop the client from waiting?
- Is the effect of a repeated attempt idempotent?
- When the dependency recovers, will backlog and retry traffic hit simultaneously?

Blast radius is the scope of services, requests, tenants, or users affected when a component fails. The graph helps select fault injection points and identify which journeys to monitor during testing.

## 4. Fan-Out Multiplies Call Volume

A service may call multiple dependencies to assemble one response. If a request concurrently calls N dependencies, child calls per request scale with fan-out. If each dependency calls further components, total call volume at deeper tiers can far exceed incoming request counts.

For example, a search request calls 4 ranking services, each calling 2 data sources. One incoming request can produce:
- 4 calls at the first tier.
- 8 calls at the next tier.
- 12 dependency calls in total, before counting retries.

If one branch fails and the caller retries the entire workflow, already-succeeded branches may also be called again. This is one reason to retry at the smallest possible scope and persist step results whenever feasible.

Not all fan-out is bad. Parallel calls can reduce total latency when branches are independent. However, you must bound concurrency, timeouts, and optional branches. If an optional branch slows down the whole response, fall back or drop that branch per business contract.

## 5. Multi-Tier Retries Create Load Amplification

Retries help recover from brief errors when operations are safe to repeat. Problems emerge when multiple tiers retry without knowing other tiers are retrying too.

Suppose a request traverses three sequential tiers: A calls B, B calls C. Each tier allows up to 3 attempts, including the initial call. If every attempt at A triggers an execution of B, and each execution of B can call C three times, a single incoming request can generate up to:

\[
3 \times 3 \times 3 = 27
\]

calls to C if all attempts fail and every tier exhausts its attempts. If "3 retries" is configured as 1 initial call plus 3 retries, attempts per tier become 4, and the theoretical bound at C reaches:

\[
4^3 = 64
\]

This is a simplified model showing amplification; real counts depend on failure modes, stop conditions, timeouts, fan-out, and whether tiers retry the same operation.

Always clarify whether configurations specify attempts or retries. "3 attempts" differs from "3 retries." A small phrasing discrepancy can multiply request volume drastically across tiers.

### Attempt Counting Example

Suppose:
- Gateway retries Order up to 2 attempts.
- Order retries Inventory up to 3 attempts per Order execution.
- Inventory client retries Database up to 2 attempts per Inventory execution.

One original request can generate up to 2 calls to Order, 6 calls to Inventory, and 12 calls to Database. If any tier fans out to multiple dependencies, totals rise further.

Do not measure requests only at the gateway. Count attempts at each hop and correlate them via the same trace or request ID to expose amplification factors.

## 6. Timeouts Do Not Automatically Cancel Downstream Work

A timeout normally means the caller stops waiting after a duration. It does not automatically guarantee the callee stops processing. An HTTP client may close its socket while the server keeps running code, holding database transactions, or issuing downstream calls.

Cases to distinguish:

- **Connect timeout:** failed to establish a connection within the allowed time.
- **Read/response timeout:** sent the request but received no response in time.
- **Request deadline:** overall time limit the caller allows for the entire journey to complete.
- **Server-side processing timeout:** server's own execution time limit.
- **Idle timeout:** connection inactivity threshold.
- **Queue wait timeout:** work waiting too long in a queue.

If timeouts are enforced only at the client without cancellation propagation, backend work continues running. When the client retries, two requests execute the same business operation concurrently, increasing load and risking duplicate data.

Verify end-to-end cancellation:
1. Caller exceeds its deadline.
2. Caller sends a cancellation signal if supported by protocol and framework.
3. Callee receives cancellation and stops safely cancellable work.
4. Database queries or downstream calls are cancelled as appropriate.
5. Transactions roll back or finalize per defined semantics.
6. Resources are released.
7. If work cannot be cancelled post-commit, the caller can query outcomes via an idempotency key.

Not every operation can be cancelled mid-flight. A committed transaction cannot be treated as unexecuted merely because the response was lost.

## 7. Deadline Propagation and Time Budgets

Rather than configuring independent timeouts per hop, establish an overall journey deadline and allocate time budgets across steps. Each tier must know remaining time so it does not keep processing after the caller has timed out.

Example journey with a 2-second deadline:

| Step | Illustrative Budget |
|---|---:|
| Gateway and authentication | 150 ms |
| Order internal processing | 200 ms |
| Inventory | 350 ms |
| Pricing | 250 ms |
| Payment | 700 ms |
| Reserve for serialization/return | 200 ms |
| Total | 1,850 ms |

The remainder provides margin for variance. This is an allocation example, not a universal configuration. Parallel branches do not necessarily add latencies linearly as in the table, yet the overall deadline still bounds end-to-end completion.

A key rule: a downstream timeout must not exceed the caller's remaining deadline. If the gateway has 300 ms left yet Order calls Payment with a 1-second timeout, Order may keep processing after the gateway already returned a timeout. This creates orphan requests and unnecessary load.

When propagating deadlines over HTTP, gRPC, or message metadata:
- Use a clear format and appropriate clock synchronization.
- Subtract elapsed time at each hop.
- Cap maximum server-side timeouts so callers cannot supply infinite deadlines.
- Stop retrying when insufficient budget remains.
- Record remaining deadline in traces or logs.
- Define behavior when deadline headers are missing or invalid.

In asynchronous systems, the request-acceptance deadline and job-completion deadline may differ. Record job processing deadlines separately from API response deadlines.

## 8. Exponential Backoff, Jitter, and Synchronized Retries

Immediate retries can trigger bursts right when a dependency starts failing. If thousands of callers time out and retry after exactly 1 second, they return together and create a retry storm.

Exponential backoff increases wait intervals after each attempt. For example:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Where \(d_0\) is the initial delay, \(d_{\max}\) is the cap, and \(n\) is the number of retries already performed. Jitter introduces randomness so clients do not synchronize retry schedules.

Jitter strategies:
- Full jitter: pick a random delay between 0 and the backoff cap.
- Equal jitter: keep half fixed and randomize the remaining half.
- Decorrelated jitter: base the new delay on the previous delay within bounds.

Verify retry library semantics. Some libraries apply backoff before the first attempt, while others apply it only after errors. Record attempt counts, actual delays, and total retry duration.

Backoff does not replace a retry budget. If the request deadline is shorter than total backoff time, stop retrying. Nor can jitter salvage a policy permitting infinite attempts or uncoordinated multi-tier retries.

## 9. Selecting Which Errors Are Retryable

Not every error should be retried. Error classification must reflect operation semantics and the dependency contract.

| Outcome Type | Is Retry Appropriate? | Conditions |
|---|---|---|
| Connection reset before sending request | Possibly | No business side effect has occurred |
| Transient DNS/network error | Possibly | Deadline and retry budget remain |
| HTTP 429 | Possibly | Respect Retry-After/quota policy |
| HTTP 502/503/504 | Possibly | Idempotent operation or has key |
| HTTP 400/401/403 from request/credentials | Usually no | Fix input or permissions first |
| Business HTTP 404 | Usually no | Unless resource may appear per semantics |
| Timeout after sending write command | Undetermined | Must query status or use idempotency |
| Validation error | No | Retrying identical input yields same failure |
| Circuit open | Usually do not retry immediately | Use fallback or wait per policy |
| Bulkhead full / admission rejected | Only with appropriate backoff | Avoid retry loops overloading the caller |

Retrying a non-idempotent operation can produce duplicate effects. For example, sending a payment charge command that times out does not reveal whether the provider processed it. Before retrying, look up status via transaction ID or send the same idempotency key if the provider guarantees those semantics.

## 10. Retry Budgets and Limiting Total Attempts

A retry budget bounds additional load introduced by retries. It can be set as a retry-to-total-request ratio, a maximum retry rate over an interval, or a dedicated budget per dependency.

For instance, a policy may allow retry traffic up to 10% of original requests in a window. Once exhausted, new requests are not retried even on retryable errors; the system returns a controlled error or fallback.

Budget types:
- **Per-request attempt limit:** caps attempts for a single request.
- **Per-client retry budget:** caps retries for a process or client pool.
- **Per-dependency budget:** caps aggregate retries toward a dependency.
- **Global retry budget:** caps retries across an entire cluster or service.
- **Time budget:** retries only if enough deadline remains.
- **Concurrency budget:** caps in-flight retries.

If each instance keeps an independent retry budget, autoscaling can scale total retry capacity alongside instance count. Understand enforcement scope: a 10% limit per pod does not mean 10% across the service if pod count surges rapidly.

Track retry ratio, retry success ratio, attempts per original request, and retry budget exhaustion. If retry success is low while retry volume is high, the policy may be burning capacity without aiding recovery.

## 11. Designating a Single Retry Owner Tier

Unbounded multi-tier retries are a frequent source of amplification. For each operation, designate which tier owns the retry policy while other tiers propagate errors or coordinate under a shared budget.

Example:
- External clients may retry idempotent read requests under a small policy.
- The gateway avoids retrying entire workflows once Order has started processing.
- Order may retry a specific Inventory call using remaining deadline.
- The payment client uses an idempotency key and status lookup before retrying.
- Service meshes should not automatically retry arbitrary POST requests without understanding business semantics.

There does not have to be strictly one retry point across the entire architecture, yet independent unbounded policies must be avoided. When multiple tiers must retry, allocate a shared attempt budget and propagate deadline/correlation metadata end to end.

A useful test technique is intentionally enabling retries at multiple tiers in a test environment, counting actual attempts, and disabling layers one by one to isolate amplification sources. Results should reveal which tier generates attempts, which can stop early, and how total load changes.

## 12. Combining Retries with Circuit Breakers and Bulkheads

Retries overcome short-lived errors; circuit breakers stop continuous calls to degraded dependencies; bulkheads isolate resources dedicated to each dependency. These mechanisms complement each other and must be coordinated.

An illustrative protection pipeline:

~~~text
Incoming request
      |
      v
Deadline / admission control
      |
      v
Bulkhead: limit in-flight calls
      |
      v
Circuit breaker: check state
      |
      v
Retry policy: attempts + backoff + budget
      |
      v
Per-attempt timeout
      |
      v
Dependency
~~~

Actual ordering depends on the framework and desired semantics. For example, if a breaker wraps retries, it may observe only the final outcome of the entire attempt sequence. If retries wrap a breaker, each attempt passes through the breaker individually. Verify exactly how your library tallies failures and latency.

Conditions to verify:
- An OPEN circuit prevents retries from continuing to call the dependency.
- Retries do not hold bulkhead permits during backoff unless required by design.
- Each attempt carries a timeout and remaining deadline check.
- In-flight requests never exceed concurrency limits.
- Circuit-open errors do not trigger retry loops in upstream callers.
- When the dependency recovers, probes and normal traffic do not cause bursts.

## 13. Bulkheads and Per-Dependency Concurrency Limits

A slow dependency can exhaust all threads or connections if every flow shares one pool. Bulkheads partition resources into bounded compartments so failure in one dependency cannot consume the entire capacity of the service.

Partitioning can be based on:
- Dependency endpoint.
- Business operation type.
- Tenant or priority group.
- Thread pool or executor.
- Connection pool.
- Semaphore bounding in-flight requests.
- Bounded dedicated queues.

For example, Order service may cap concurrent calls at 40 for Inventory, 20 for Pricing, and 10 for Payment. Limits must reflect actual capacity and target latency—not arbitrary numbers assumed to be safe.

When a bulkhead fills, fail fast, return a fallback, or queue boundedly per contract. Never create unbounded queues. Overlong queues merely convert overload into latency and retain resources longer.

## 14. Queues and Asynchronous Retries

For asynchronous workloads, brokers may redeliver messages after timeouts or consumer failures. This is also a form of retry and can amplify load if many messages redeliver simultaneously while a dependency is slow.

Define:
- Delivery semantics: at-most-once or at-least-once.
- Visibility timeout or acknowledgment deadline.
- Consumer concurrency and prefetch.
- Retry delay and maximum redeliveries.
- Dead-letter policy.
- Idempotency keys or deduplication.
- Backpressure when downstream dependencies slow down.
- Handling of messages received but not yet committed.

If a consumer processes a message longer than the visibility timeout, the broker may redeliver the message while the first consumer is still running. Two consumers executing the same business operation can produce duplicates. Configure appropriate timeouts, lease/visibility intervals, and idempotent handlers.

When the dependency recovers, do not spike consumer concurrency suddenly if a large backlog exists. Ramp up controllably while tracking oldest message age, retry count, and downstream saturation.

## 15. Cancellation, Idempotency, and Uncertain Outcomes

One of the riskiest scenarios is a timeout occurring after the callee performed side effects but before the caller received the response. The caller observes a timeout and does not know whether the operation succeeded.

Example:
1. Client sends a payment request.
2. Payment service calls the provider.
3. Provider commits the transaction.
4. Response is dropped on the return path.
5. Client times out and retries.
6. Without idempotency or status lookup, the provider may process a second charge.

A safe design requires:
- A stable idempotency key across every retry of the same business operation.
- Queryable transaction IDs.
- Persisting request state before sending downstream where needed.
- Distinguishing FAILED from UNKNOWN.
- A reconciliation mechanism for undetermined transactions.
- Never minting a new key when retrying the same operation.
- Defining key retention periods and behavior upon key expiration.

Cancellation also demands care. If cancelled before side effects begin, abort immediately. Once committed, cancellation cannot undo effects. APIs must let callers query outcomes by ID rather than assuming timeouts equal failure.

## 16. Designing Multi-Tier Call-Chain Test Scenarios

A scenario should start from a business journey and dependency graph, then specify fault injection points, load, timeouts, and observability criteria.

Steps:

1. Select a journey with multiple hops or fan-out.
2. Draw the call graph with callers/callees and shared dependencies.
3. Document timeouts, retries, deadlines, concurrency limits, and idempotency at every hop.
4. Run a baseline under representative load.
5. Inject a fault at one dependency: latency, timeout, 5xx, or connection reset.
6. Sustain load long enough to observe retries, in-flight counts, and queues.
7. Collect traces and count attempts at each hop.
8. Verify circuit breakers, retry budgets, and bulkheads.
9. Clear the fault and observe recovery and backlog behavior.
10. Reconcile business state and classify the outcome.

Vary only one variable in initial runs to establish causality. Later you can combine faults—such as a slow dependency alongside peak load—provided each has a dedicated hypothesis and baseline.

## 17. Fault Scenarios to Cover

| Scenario | Fault | What to Observe |
|---|---|---|
| Slow dependency | Increased latency while still succeeding | Slow calls, remaining deadline, held threads/connections |
| Pre-processing timeout | Connection cannot be established | Bounded retries, no orphan requests |
| Post-commit timeout | Drop response after side effect | Idempotency, UNKNOWN state, and reconciliation |
| Brief 5xx | Controlled burst of errors | Backoff, jitter, and retry budget |
| 429/quota | Dependency rate-limits calls | Retry-After and admission control |
| Connection reset | Drop connection mid-stream | Distinguish pre-send vs. post-send failures |
| Fan-out single-branch fault | One branch in parallel group slows | Whether optional branch is dropped or falls back |
| Shared dependency fault | Dependency used by multiple services degrades | Blast radius and bulkhead isolation |
| Broker redelivery | Consumer exceeds ack/visibility deadline | Duplicate handling and queue backlog |
| Dependency recovery | Clear fault after failure window | Retry bursts, probes, and ramp-up |

For each scenario, define stop conditions upfront—for example, abort if queues exceed safe thresholds, retry ratios spike excessively, undetermined transactions exceed limits, or telemetry loses the ability to distinguish attempts.

## 18. Example: Order Workflow Calling Inventory, Pricing, and Payment

Suppose an order creation request traverses:
- Gateway calls Order.
- Order calls Inventory to reserve stock.
- Order calls Pricing to calculate prices.
- Order calls Payment to authorize funds.
- Payment calls an external provider.

Inventory and Pricing are called in parallel; Payment starts only after both succeed.

Test scenario:
1. Assign unique order IDs and idempotency keys.
2. Run steady workload and record baseline.
3. Inject 800 ms latency into the Payment Provider.
4. Verify Payment timeouts/deadlines match configuration.
5. Count attempts at Gateway, Order, Payment, and Provider.
6. Monitor whether Inventory reservations duplicate due to whole-workflow retries.
7. Verify circuit breakers or retry budgets prevent uncontrolled load growth.
8. Clear the fault and observe provider recovery.
9. Query payment status before retrying undetermined transactions.
10. Reconcile order, inventory, and payment ledgers.

Pass criteria:
- Total attempts stay within defined limits.
- Retries do not duplicate reservations or payments.
- Deadlines propagate and are respected across hops.
- One slow dependency does not exhaust resources for other features.
- Expired requests do not continue generating uncontrolled orphan work.
- Transactions reach clear final states or reconcilable UNKNOWN states.
- Post-recovery queues and retries do not burst past capacity.

## 19. Measuring Load Amplification Factors

To quantify retry amplification, measure original requests alongside attempts at each dependency.

Key metrics:
- Original request count.
- Attempt count per dependency and hop.
- Retry count and retry ratio.
- Attempts per original request.
- Retry success ratio.
- Timeout count per layer.
- In-flight requests and queue depth.
- Remaining deadline when issuing downstream calls.
- Cancelled requests and lingering downstream work.
- Circuit breaker open counts and bulkhead rejections.
- Dependency saturation and latency histograms.

The amplification factor at a hop can be calculated as:

\[
A_h = \frac{\text{Attempts at hop }h}{\text{Related original requests}}
\]

For instance, if 1,000 original requests generate 2,400 attempts to the Payment Provider, the amplification factor at that hop is 2.4. Compute this over identical time windows and request scopes without mixing unrelated background traffic.

You can also compute total attempt amplification by dividing summed attempts across hops by original requests, provided you document the denominator and scope explicitly. Never compare these figures across systems if attempt-counting conventions differ.

## 20. Traces and Logs to Connect Hops

Distributed tracing links requests across services. Each hop should start a child span and propagate trace context downstream. When retrying, distinguish individual attempts with separate spans or an `attempt` attribute.

Useful fields:
- `trace_id` and `span_id`.
- `parent_span_id`.
- `service.name` and `dependency.name`.
- operation or route.
- attempt number and retry reason.
- timeout/deadline and remaining deadline.
- status/error type.
- retry delay and budget state.
- safe idempotency key hash or transaction reference.
- cancellation reason.
- `run ID`/`scenario ID` in test environments.

Never record secrets, tokens, or sensitive personal data in traces. For idempotency keys, log hashes or correlation references instead of raw values.

Trace sampling must be sufficient to capture rare errors and heavily retried requests. Sampling only successful requests misses the exact chains causing cascading failures. Use tail-based sampling or temporarily raise sampling rates within bounded test windows if supported.

## 21. Defining Stop Thresholds and PASS/FAIL/INCONCLUSIVE Criteria

Reliability tests must abort safely if load or impact exceeds scope. Predefine:
- Maximum in-flight requests.
- Maximum retry ratio.
- Maximum queue depth and oldest message age.
- Maximum dependency latency or error rate.
- Resource saturation thresholds.
- Maximum count of UNKNOWN transactions.
- Overall deadline and fault duration.
- Kill switch conditions and cleanup procedures.

Outcome classification:
- **PASS:** fault is contained; attempt amplification, latency, queues, and resources stay within bounds; business invariants hold; recovery succeeds.
- **FAIL:** retries/timeouts amplify past budgets, faults spill into other journeys, data duplicates/corrupts, or SLOs fail.
- **INCONCLUSIVE:** generator failed to reach target load, fault was unconfirmed, traces lacked hop linkage, or interference came from other experiments.
- **ABORTED:** test halted by safety guardrails; record cause and cleanup status.

Do not treat a service returning 503 as an automatic PASS. Failing early can protect the system, yet you must verify which requests were rejected, which journeys remained operational, and whether users received appropriate statuses.

## 22. Vendor-Neutral Policy Configuration Example

The YAML below illustrates decisions to manage, not a specific library's schema:

~~~yaml
dependency_call:
  name: payment-provider
  deadline_propagation: true
  total_request_deadline_ms: 1800
  per_attempt_timeout_ms: 500

  retry:
    max_attempts: 2
    retryable:
      - connection_reset_before_send
      - http_503
      - http_429_with_retry_after
    backoff:
      strategy: exponential
      initial_delay_ms: 80
      max_delay_ms: 250
      jitter: full
    retry_budget:
      max_ratio_percent: 10
      scope: dependency

  concurrency:
    max_in_flight: 20
    queue_limit: 0

  circuit_breaker:
    enabled: true
    failure_rate_percent: 50
    minimum_calls: 20
    open_wait_ms: 5000

  idempotency:
    required_for_writes: true
    key_scope: business_transaction
~~~

When mapping to real configuration, verify:
- Whether `max_attempts` includes the initial attempt.
- Whether timeouts apply per attempt or to the full sequence.
- Whether backoff counts against the deadline.
- Whether 429 honors `Retry-After`.
- Whether retry budgets are shared across instances.
- Whether circuit breakers count individual attempts or final outcomes.
- Whether cancellation propagates to servers and downstream dependencies.
- Whether `queue_limit: 0` rejects immediately or falls back to a default.

## 23. Common Design Pitfalls

| Pitfall | Consequence | How to Detect |
|---|---|---|
| Retrying at every tier without a shared budget | Exponential attempt amplification | Traces and per-hop attempt counts |
| Client-only timeouts | Server work continues after caller gives up | Track orphan requests and downstream work |
| Independent per-hop timeouts | End-to-end duration exceeds user deadline | Measure remaining deadline across chain |
| Retrying non-idempotent writes | Duplicate transactions or side effects | Reconcile transaction IDs and ledgers |
| Immediate retries without jitter | Synchronized retry storms | Retry delay histograms and request rates |
| Retrying when circuit is OPEN | Fast error loops at caller | Count circuit-open responses and retries |
| Unbounded queues | Backlog and latency accumulate | Queue depth and oldest message age |
| No concurrency limits | One slow dependency exhausts resources | In-flight counts, pool saturation, and bulkheads |
| Retrying already-succeeded branches | Unnecessary load and side effects | Spans per fan-out branch |
| Not propagating cancellation | Expired requests keep processing | Correlate cancellations with downstream completions |

## 24. Test Completion Checklist

- [ ] Mapped the call graph and identified critical path, fan-out, and fan-in.
- [ ] Documented timeout, retry, and concurrency policies at each hop.
- [ ] Distinguished attempts from retries and defined maximum attempts.
- [ ] Calculated amplification risk when multiple tiers retry.
- [ ] Verified deadlines propagate and decrement across tiers.
- [ ] Checked whether timeouts cancel or stop server-side work where appropriate.
- [ ] Classified retryable vs. non-retryable errors.
- [ ] Used idempotency for writes and reconciled undetermined outcomes.
- [ ] Bounded retry budgets, backoff, jitter, and total duration.
- [ ] Verified coordination among circuit breakers, bulkheads, and admission control.
- [ ] Tested fan-out and avoided retrying already-completed branches.
- [ ] Tested queue redelivery, visibility timeouts, and consumer idempotency.
- [ ] Collected per-hop attempt counts, retry ratios, remaining deadlines, and traces.
- [ ] Configured safety guardrails, stop thresholds, and cleanup.
- [ ] Reconciled data, SLIs/SLOs, and final post-recovery state.
- [ ] Conclusions clearly distinguish PASS, FAIL, INCONCLUSIVE, and ABORTED.

Multi-tier call chains mean a localized fault can escalate into a journey-wide outage. Retries help overcome brief glitches yet multiply calls; timeouts protect callers yet do not automatically halt backend work; fan-out multiplies branch load and shared dependencies widen blast radius. When deadlines, retry budgets, idempotency, bulkheads, and circuit breakers coordinate across hops, the system contains amplification and isolates failures within designed boundaries.
