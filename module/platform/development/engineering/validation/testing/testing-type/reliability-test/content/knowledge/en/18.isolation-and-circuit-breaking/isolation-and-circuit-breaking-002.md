# Failure thresholds, observation windows, and tripping conditions

A circuit breaker protects a service from continuously calling a degraded dependency. When sufficient failure signals are detected within an observation interval, the breaker transitions to the open state (OPEN) and rejects or redirects new calls for a period of time. After the waiting period, the breaker allows a limited number of probe calls (HALF_OPEN) to verify that the dependency has recovered. If the probe calls meet the requirements, the breaker closes again (CLOSED); if they continue to fail, the breaker reopens.

Three critical decisions are: which errors are counted, how many calls need to be observed over what time range, and what evidence is sufficient to try closing the circuit again. Overly sensitive thresholds can trip the circuit on a brief error spike; overly loose thresholds cause the system to keep wasting resources on a broken dependency. Too short a window reacts easily to noise; too long a window delays detection. Allowing too many calls in HALF_OPEN can create a new load surge on an unstable dependency.

This lesson focuses on defining failure thresholds, designing observation windows, and testing conditions for opening, staying open, testing recovery, and closing the circuit. Configuration values must be derived from SLI/SLO, traffic characteristics, timeouts, dependency capacity, and the business consequences of each flow.

## 1. Role of the circuit breaker in reliability

A dependency call can fail in many ways: connection refused, timeout, error response, overly slow response, quota limit, or invalid result. If the service continues sending calls normally, it can hold threads and connections, grow queues, trigger continuous retries, and spread the failure to other components.

A circuit breaker observes call outcomes and controls whether new calls are allowed to proceed. It commonly coordinates with:

- **Timeout:** limits how long to wait for a call.
- **Retry:** retries certain recoverable errors within defined bounds.
- **Bulkhead:** limits resources allocated to a dependency or workload group.
- **Rate limiting:** limits the request rate.
- **Fallback:** provides substitute results or a controlled degraded response.
- **Health/Readiness signal:** provides health information to orchestrators or routing systems.

A circuit breaker does not fix dependency bugs and does not guarantee that a business transaction succeeds. It only helps limit the impact of calls that are at risk of failing or hanging for extended periods. Therefore, testing must evaluate both sides: whether the breaker protects the calling service, and whether rejection/fallback behavior preserves business requirements.

### Three basic states

~~~text
          failures meet threshold
       +------------------------+
       |                        v
   CLOSED ------------------> OPEN
      ^                         |
      |                         | wait duration elapsed
      |                         v
      +-------------------- HALF_OPEN
         probes succeed     probes fail
                                |
                                +------> OPEN
~~~

- **CLOSED:** calls are allowed to reach the dependency; the breaker records outcomes for evaluation.
- **OPEN:** new calls are fast-rejected (fail fast), or handled by a defined fallback. The breaker stops generating load on the dependency.
- **HALF_OPEN:** only a limited number of probe calls are allowed through. The outcomes of these calls determine whether to close or reopen.

State names and transition details may vary across libraries. Some implementations include additional states such as DISABLED, FORCED_OPEN, or METRICS_ONLY. When testing, read the exact semantics of the library and actual configuration; do not infer behavior solely from state names.

## 2. Defining what counts as a failure

A failure threshold is only useful when the denominator and outcome classification rules are clearly defined. Not every unsuccessful response should make the breaker trip.

| Call outcome | Can count as failure? | Reason to consider |
|---|---|---|
| Connection refused or reset | Usually yes | Dependency cannot accept or maintain connections |
| Dependency timeout | Usually yes | Call did not complete within the time budget |
| HTTP 5xx from dependency | Usually yes | Dependency reports a processing failure |
| HTTP 429 / quota exceeded | Depends on policy | May reflect overload or contractual rate limits |
| HTTP 4xx due to client input data | Usually no | Does not reflect dependency health |
| Authentication error due to misconfiguration | Depends on goal | May be a persistent dependency failure, though not an overload failure |
| Valid business rejection result | Usually no | Dependency is still operating according to contract |
| Successful response but too slow | Can count as slow call | Service still replies, but exceeds latency budget |
| Request cancelled due to client disconnect | Depends on cause | Must distinguish client cancellation from timeout or internal cancellation |

Classification must be based on the semantics of each dependency. For example, HTTP 404 when looking up a non-existent resource may be a valid response; counting it as a health failure can trip the breaker even though the dependency is operating normally. Conversely, some systems return HTTP 200 with a technical error code inside the payload; inspecting only the status code will miss failures.

Build a failure classification table for each critical call:

- Which errors indicate the dependency is unavailable?
- Which errors stem from input or business rules?
- Which errors can be retried safely?
- Which errors must be returned immediately to the caller?
- Which errors indicate the dependency is too slow even though it eventually succeeds?
- Which errors need separate alerting without contributing to the breaker counter?

Do not lump all errors across the entire system into a single breaker if dependencies or business flows have different characteristics. A failure in an email-sending service should not automatically trip calls to the payment database.

## 3. Choosing trigger signals: failure count, failure rate, or slow calls

Common strategies include:

**Consecutive failures threshold.** The breaker opens after N consecutive failures. This is simple, easy to explain, and useful when traffic is steady or consecutive failures are meaningful. However, it can miss alternating failures and successes, or trip too quickly under low traffic.

**Failure rate threshold.** The breaker calculates the percentage of failed calls in a window. This fits fluctuating traffic better, but requires a minimum sample count to avoid drawing conclusions from a few requests.

**Slow-call rate threshold.** The breaker treats a call as slow if completion time exceeds a latency threshold. When the slow-call rate exceeds the threshold within the window, the breaker can open even if many requests still return success. This protects resources against a dependency that is degrading before timing out.

**Combined threshold.** An implementation may open when either the failure rate or slow-call rate exceeds a threshold, provided the minimum number of calls has been reached. Clearly verify whether the combination operator is OR or AND according to library semantics.

| Strategy | Hypothetical rule | Strengths | Risks |
|---|---|---|---|
| Consecutive | 5 consecutive failures | Simple, fast reaction | Sensitive to short error bursts; misses interleaved errors |
| Failure rate | At least 20 calls, >= 50% failures in window | Suitable for varying traffic | Depends on window choice and minimum samples |
| Slow calls | At least 20 calls, >= 60% over 800 ms | Detects latency degradation | Latency threshold must align with time budget |
| Combined | Sufficient samples and errors >= 40% or slow calls >= 70% | Covers errors and slow degradation | Requires testing the semantics of each condition |

Numbers in the table illustrate how rules are expressed, not general configuration recommendations.

## 4. Calculating failure rate and choosing minimum sample size

Given a window with N evaluated calls, of which F calls are classified as failures:

\[
\text{Failure rate} = \frac{F}{N} \times 100\%
\]

For example, in a window with 40 valid calls and 18 failed calls:

\[
\frac{18}{40}\times 100\% = 45\%
\]

If the failure threshold is 50%, this rate alone does not trigger the breaker yet. However, if the window continues sliding and new failures push the rate past 50%, the condition may be satisfied.

**Minimum number of calls** prevents the breaker from reacting to too small a sample. Suppose configuration requires at least 20 calls in the window. If there are only 3 calls and all 3 fail, the observed failure rate is 100%, yet the breaker should not necessarily open because there are not enough samples. Once the 20th call is recorded, the system has sufficient basis to evaluate the rate under the defined rule.

This is especially important for low-traffic services. If there is only one request per minute, a 10-second window may not accumulate enough samples to compute a rate. In that case, combining a consecutive-failure threshold, a longer window, or another health signal may be needed. The choice must match the cost of false tripping and the acceptable time to detect an incident.

Minimum sample count should not be set so high that the breaker cannot open when the dependency is down, nor so low that a random error triggers a state transition. Evaluate using real traffic data, especially during off-peak hours and under uneven traffic distributions.

### Denominator must be consistent

Define which calls are included in N. Some implementations exclude calls that were ignored, cancelled, or not sent because the breaker was OPEN. Some implementations record only results of calls that actually passed through. If a team computes failure rate from gateway logs while the library computes it from internal client calls, the two rates can differ.

Specify clearly:

- Does one attempt or one business request count as one call?
- Are retries counted per attempt or aggregated per transaction?
- Are calls cancelled before sending included in the denominator?
- Are calls rejected by the breaker in the OPEN state counted toward the failure rate?
- Are fallback results counted as breaker success or dependency success?
- Do probe calls in HALF_OPEN participate in the normal window?

Without defining these points, a "50% failure" threshold can mean different things across dashboards, libraries, and test reports.

## 5. Designing the observation window

The observation window defines the time span or number of calls used to evaluate dependency health. Common types include:

- **Count-based window:** evaluates the last N calls.
- **Time-based window:** evaluates calls within the last T seconds or minutes.
- **Sliding window:** shifts evaluation as new calls arrive or time passes.
- **Bucketed window:** divides the window into small buckets for efficient aggregation.
- **Consecutive-result window:** tracks a streak of consecutive outcomes rather than a ratio over the whole window.

### Count-based window

A count-based window has a stable sample size. When traffic rises, the window represents a shorter duration; when traffic drops, it represents a longer duration.

The advantage is easy control of sample count. The disadvantage is that detection time varies with traffic. If a service receives 1,000 RPS, 50 calls take only a tiny fraction of a second; at 1 RPS, the same 50 calls take nearly a minute.

### Time-based window

A time-based window bounds the age of considered data. It lets teams express clearly "failure rate over the last 30 seconds," though sample counts can be very small during low-traffic periods.

When using a time-based window, minimum calls or a supplementary rule for low traffic is needed. A window with two requests should not be treated as representative of dependency health unless the system requires extremely fast reaction and accepts false-positive risk.

### Sliding windows and buckets

A sliding window updates evaluation when new calls arrive or as time passes. The window can use a buffer storing individual call outcomes, or time buckets to reduce storage and computation overhead.

Buckets provide efficient aggregation but introduce finite resolution. If buckets are long, new errors can be diluted by older results within the same bucket. If buckets are short, update overhead and noise can increase. Understand how the library rounds timestamps, evicts expired buckets, and handles partially filled buckets.

### Choosing window length by goal

A short window detects quickly but is sensitive to brief error bursts. A long window stabilizes results but may retain the impact of old failures after the dependency has recovered. Choose the window by considering:

1. Expected minimum and maximum call rates.
2. Call timeout duration.
3. Typical time the dependency needs to recover after an incident.
4. Short-term failure level permitted by the SLO.
5. Acceptable time to protect the caller.
6. Acceptable levels of false open and delayed open.
7. Latency of metrics and observability pipelines.

Do not pick a window simply because it is a library default. Validate it against real traffic data.

## 6. Distinguishing failure thresholds from slow-call thresholds

A dependency can reply successfully yet be too slow. If each call holds threads, connections, or pool slots longer than normal, the calling service can still exhaust resources. Therefore, some breakers track **slow-call duration** and **slow-call rate** alongside failure rate.

Slow-call duration is the time considered too slow for a single call. Slow-call rate is the percentage of calls exceeding that duration within the window.

Hypothetical example:
- Slow-call threshold: 700 ms.
- Window contains 50 calls.
- 35 calls take longer than 700 ms.
- Slow-call rate = 70%.

If the slow-call rate threshold is 60% and the minimum-calls condition is met, the breaker can open even though most calls eventually return HTTP 200.

The latency threshold should tie to the caller's time budget. If an external API has a 1-second timeout, setting a slow-call threshold of 2 seconds is unhelpful for that synchronous flow because the caller times out before the breaker finishes evaluating. Conversely, too low a threshold can trip the circuit on normal dependency latency.

Measure latency at the exact call boundary protected by the breaker. If the breaker wraps an entire multi-step workflow, measured duration may include internal processing. If the breaker wraps only a single client call, latency must reflect that call's duration.

## 7. Defining tripping conditions

A tripping condition should be written as a testable rule. For example:

> In a 30-second sliding window, evaluate only when at least 25 calls have completed. Open the circuit if the failure rate is 50% or higher, or if the slow-call rate is 70% or higher.

The illustrative rule above must be tuned to the system's traffic and requirements. In actual configuration, define:

- Outcome types counted as failures.
- Slow-call threshold and how duration is measured.
- Window type and window size.
- Minimum number of calls.
- Failure rate threshold.
- Slow-call rate threshold if applicable.
- Combination condition across thresholds.
- Minimum OPEN duration before permitting probes.
- Behavior when there is no traffic or data in the window.

### Consecutive-failure thresholds

With consecutive failures, the breaker may open after a certain number of errors in a row. Verify whether an interleaved success resets the counter, whether uncounted errors affect the streak, and where state is stored.

Example sequence:

~~~text
SUCCESS -> FAILURE -> FAILURE -> SUCCESS -> FAILURE
~~~

If the rule requires 3 consecutive failures, the sequence above does not open the circuit because the success in the middle resets the streak. If the rule uses failure rate over a window, the outcome may differ. The two approaches are not interchangeable.

### Combined thresholds

If a breaker uses both failure rate and slow-call rate, specify whether the condition is OR or AND:

- OR: opens when either rate exceeds its threshold.
- AND: opens only when both rates exceed their thresholds simultaneously.
- Multi-stage conditions: may require minimum calls, then apply one or more thresholds.

OR typically reacts to more types of degradation; AND may miss situations with only fast failures or only slow calls. No single rule fits all systems. Testing must prove the configured logic, including cases where one threshold is met and the other is not.

## 8. The OPEN state and hold duration

When the breaker transitions to OPEN, new calls are usually fast-rejected to protect resources and avoid continuing to pressure the dependency. Specific behavior may include:

- Returning a circuit-open error to the caller.
- Executing a bounded fallback.
- Returning cached data if the data is sufficiently fresh.
- Enqueuing work if business rules permit asynchronous processing.
- Controlled rejection asking the caller to retry later.

Do not assume fallback is always safe. Fallback must obey business contracts: whether stale data is allowed, whether write operations can be queued, whether callers can retry, and whether the response could be misinterpreted as a completed transaction.

**Open duration** or **wait duration in OPEN** determines how long the breaker stays open before permitting recovery checks. Too short a duration can trigger repeated probe bursts while the dependency has not recovered; too long a duration delays restoration even after the dependency is healthy.

Some systems use exponential backoff or add jitter across reopen cycles to prevent many instances from probing at the exact same time. If jitter is used, document the configuration and verify within an appropriate time range rather than expecting every instance to transition on the same millisecond.

In the OPEN state, measure:
- Count of fast-rejected calls.
- Count of executed fallbacks and fallback success rate.
- Caller-side latency when the breaker rejects.
- Actual traffic still reaching the dependency.
- Time from circuit opening until probing starts.
- Number of times the breaker reopens within a longer window.

A breaker may open properly yet still fail to protect the system if callers continuously retry circuit-open errors or if fallbacks call the same dependency through another path.

## 9. Conditions for transitioning to HALF_OPEN

After the wait duration expires, the breaker can transition to HALF_OPEN to test whether the dependency has recovered. This is a sensitive phase: letting too many requests pass can overload an unstable dependency again.

Important parameters:

- **Permitted calls in HALF_OPEN:** number of allowed probe calls.
- **Probe timeout:** maximum time to wait for a probe result.
- **Success threshold:** number or percentage of successful probes required to close the circuit.
- **Failure threshold:** number of failed probes that can make the breaker reopen.
- **Maximum wait in HALF_OPEN:** maximum duration for the trial phase, avoiding getting stuck in state.
- **Concurrency limit:** number of concurrent probes.
- **Reset behavior:** how incomplete, cancelled, or timed-out results are handled.

Example policy:
1. After 20 seconds in OPEN, transition to HALF_OPEN.
2. Allow up to 3 probes through.
3. Close only when all 3 probes succeed and complete within the latency threshold.
4. If any probe fails or times out, return to OPEN for another waiting period.

This is only an illustrative example. Another implementation may allow 10 probes and use a success rate. Check the exact library used: some implementations transition based on completed probe count, consecutive failures, or outcome ratio in a separate window.

### Probes must represent real calls

Probes should test the exact dependency and operation that need protection. A successful TCP connect does not prove a database can run the required query. A lightweight health endpoint might not go through the same pool, shard, or processing path as business calls.

However, probes should not create real business side effects unnecessarily. Safe read operations, lightweight test queries, or rollbackable test transactions can be used. For external dependencies, use sandboxes or provider-supported health endpoints when appropriate.

### Handling concurrent probes

If each service instance has its own breaker, multiple instances can enter HALF_OPEN together and send probes concurrently. With hundreds of instances, total probe volume can be much larger than the limit on a single breaker.

Consider:
- Number of instances with independent breakers.
- Number of probes per instance.
- Whether jitter or centralized coordination is present.
- Whether probes share the connection pool with normal traffic.
- Whether the dependency has low request limits or quotas.

A limit of "2 probes per breaker" does not mean total probe load is only 2 requests across the entire system.

## 10. Closing and reopening conditions

The breaker should close only with sufficient evidence of dependency recovery. A single successful probe could just be a lucky result while the dependency is still oscillating.

Requirements may include:
- A consecutive number of successful probes.
- A success ratio meeting the threshold within the probe batch.
- Probe latency falling below the slow-call threshold.
- No timeouts or technical errors.
- A HALF_OPEN interval without errors.
- Independent dependency indicators also in an acceptable state, if required by policy.

When probes fail, the breaker usually returns to OPEN and restarts the waiting period. Some systems increase the wait duration after repeated failures. Define how counters are reset upon closing, upon reopening, and upon instance restart.

Avoid two mistakes:
- **Premature close:** closing too early, sending normal traffic back to an unrecovered dependency and causing the breaker to immediately reopen.
- **Stuck open:** staying OPEN despite dependency recovery because probes do not run, probe the wrong path, or closing criteria are too strict.

In testing, track the number of state transitions and time spent in each state. A repeated CLOSED -> OPEN -> HALF_OPEN -> OPEN loop may indicate unsuitable thresholds, windows, or recovery policies.

## 11. Combining circuit breaker with timeout, retry, and bulkhead

A circuit breaker should sit within a clearly ordered protection chain. A typical call flow looks like:

~~~text
Caller
  |
  v
Rate limit / admission control
  |
  v
Bulkhead (concurrency limit)
  |
  v
Circuit breaker
  |
  v
Timeout
  |
  v
Dependency
~~~

Actual ordering depends on library and goals. Some stacks wrap timeout outside the breaker; some place retry inside or outside the breaker. Wrapping order determines whether the breaker counts a business request or each attempt, and which timeout gets recorded.

### Retries can trigger thresholds faster

Suppose a request is retried up to 3 times. If the breaker counts each attempt, one business request can contribute 3 failures to the window. If the breaker wraps the entire retry policy and observes only the final outcome, it may record one failure for the same request. Both approaches can be valid, but thresholds must be calibrated to the unit the breaker actually counts.

Retrying when the breaker is OPEN is usually unhelpful. Callers can receive circuit-open rapidly and keep retrying, creating load on the calling service itself. Use backoff, jitter, retry budgets, and Retry-After guidance if supported by the contract.

### Timeout and slow-call threshold

Timeouts must fit the end-to-end latency budget. If the timeout exceeds the caller's deadline, the caller may have already given up while the call still holds resources. If the timeout is too short, the breaker may count errors caused by an inappropriate timeout configuration.

The slow-call threshold should generally be lower than or clearly related to the timeout. For example, if the timeout is 1,000 ms, the slow threshold can be set lower to detect degradation before widespread timeouts occur. Specific numbers should be based on latency baselines and SLOs.

### Bulkhead protects local resources

An OPEN breaker stops new calls to the dependency, but while the breaker is still CLOSED, many slow calls can still exhaust threads or connections. A bulkhead limits concurrent calls so a failure in one dependency does not consume all of the caller's resources.

Combined breaker and bulkhead tests need to verify:
- Where calls are blocked when the bulkhead is full.
- Whether bulkhead rejections are counted toward the breaker.
- Whether waiting queues are bounded.
- Whether bulkhead slots are properly released when the breaker is OPEN.
- That one failing dependency does not exhaust pools dedicated to other functions.

## 12. Testing thresholds and windows with controlled outcome sequences

To verify configuration, generate deliberate outcome sequences and pre-compute expected states. Do not just check "did the breaker open" after shutting down a dependency; check boundaries just below, right at, and just above the threshold.

Suppose an illustrative configuration:
- Sliding window: last 20 calls.
- Minimum calls: 10.
- Failure rate threshold: 50%.
- Slow-call threshold: 500 ms.
- Slow-call rate threshold: 60%.

A test suite may include:

| Test case | Sequence or condition | Expected result |
|---|---|---|
| Insufficient samples | 5/5 failures | Not evaluated yet because fewer than 10 calls |
| Just below threshold | 4/10 failures | CLOSED if no other condition applies |
| At threshold | 5/10 failures | Opens or not depending on boundary operator (>= or >); must verify |
| Above threshold | 6/10 failures | OPEN if minimum-calls condition is met |
| Interleaved successes | Interleaved failures and successes with rate below threshold | Does not open under failure-rate policy |
| Slow calls | 7/10 calls over 500 ms | OPEN if slow-call rate threshold is 60% |
| Excluded errors | Multiple business 4xx responses | Does not increment failure count if classified as valid outcomes |
| Sliding window | Old failures leave the window one by one | Rate is recalculated using only valid active samples |

Boundary operators must be verified. A "50%" configuration might be implemented to trip when the rate is greater than 50% or greater than/equal to 50%. This difference can cause boundary tests to fail even while dashboards display the same rounded value.

When testing a sliding window, send outcomes in controlled order and timing to determine the exact moment a sample exits the window. For bucketed windows, check bucket boundaries and update delays. Do not rely solely on fixed sleeps if the library provides a mock clock or controllable scheduler in unit/integration tests.

## 13. Testing the HALF_OPEN state

HALF_OPEN test cases need to cover success, failure, timeout, and concurrency:

1. Once OPEN expires, the breaker allows the exact configured number of probes.
2. Normal calls exceeding available permits are rejected or wait according to defined semantics.
3. When probes meet success criteria, the breaker transitions to CLOSED.
4. Probe failures return the breaker to OPEN.
5. Probe timeouts are classified properly and do not hold the state indefinitely.
6. Cancelled probes are handled according to a deterministic policy.
7. HALF_OPEN does not grant more than the permit limit when multiple threads request concurrently.
8. If there is no traffic, does recovery checking run actively or wait for real calls?
9. When multiple instances transition to HALF_OPEN, do total probes stay within dependency limits?
10. When the application restarts in HALF_OPEN, is state restored or reset by design?

Test the case of a late probe result arriving after the breaker has already changed state. For example, a probe starts in HALF_OPEN but completes after an internal timeout has already returned the breaker to OPEN. The library must handle late results according to clear rules and not close the breaker based on a result that no longer belongs to the current probe generation.

Some implementations use generation numbers or tokens to distinguish probes from this HALF_OPEN cycle versus the next. Regardless of the mechanism the library uses, tests should prove stale outcomes do not overwrite newer state.

## 14. Evaluating false open and delayed open

Two important deviations:

- **False open:** the breaker opens when the dependency is still healthy enough, usually due to overly sensitive thresholds, too short a window, or misclassified business errors.
- **Delayed open:** the breaker opens too late when the dependency has already degraded, usually due to too long a window, too high a minimum-calls setting, or failure metrics not reflecting slow calls.

To evaluate, use representative traffic data and generate different failure sequences:
- Short error burst followed by recovery.
- Sparse errors interleaved with successes.
- Gradually increasing errors over time.
- Slow dependency without timing out yet.
- Low traffic with a high failure rate.
- High traffic with the same failure rate but a large absolute failure count.
- One failing partition or endpoint while the rest remain healthy.

Compare when the dependency begins degrading, when the breaker opens, and how many resources were consumed during that interval. Also measure how long it takes the breaker to close after the dependency recovers. The goal is finding a balance between fast protection and avoiding false trips.

Do not optimize for only a single metric. Reducing false opens by raising minimum calls can worsen delayed opens during off-peak hours. Increasing opening speed by lowering thresholds can make the breaker oscillate on brief error spikes. Evaluate across multiple traffic profiles.

## 15. Multiple instances and distributed breaker state

Many systems create a separate breaker per process or per client instance. Each breaker then has its own window, counters, and OPEN duration. As a result, some instances may be OPEN while others remain CLOSED.

Determine:
- Is the breaker shared per process, connection pool, dependency endpoint, tenant, or cluster-wide?
- Is state synchronized across instances?
- When autoscaling creates new instances, does the breaker start CLOSED or inherit current state?
- Does an instance restart clear windows and counters?
- Can an OPEN instance continue calling the dependency through another client or route?
- Are HALF_OPEN probes distributed or centralized?

Local breakers are simpler and avoid depending on a central state store, but total probes and remaining traffic can be harder to predict. Distributed breakers coordinate better but add latency, a dependency, and a new failure source. There is no single right choice for every architecture; tests must reflect the actual deployment.

A useful experiment is failing the dependency while multiple instances receive traffic, then comparing:
- When each breaker transitions to OPEN.
- How many requests continue reaching the dependency after the first instance has opened.
- Total probes when instances enter HALF_OPEN.
- Whether instances converge back to CLOSED after recovery.
- Behavior when a new instance is spawned while the dependency is failing.

## 16. Observability and evidence to collect

A dashboard showing only OPEN/CLOSED states is not enough to explain why a breaker changed state. Collect correlatable metrics, events, and logs.

| Category | Signals to collect |
|---|---|
| State | Current state, transition counts across CLOSED/OPEN/HALF_OPEN |
| Calls | Attempt count, success count, failure count, ignored count |
| Window | Sample count, failure rate, slow-call rate, window size |
| Timing | Call latency histogram, open duration, time to half-open, recovery time |
| HALF_OPEN | Permits, probes started/completed/failed/timed out |
| Caller impact | Rejected calls, fallback count, caller latency, queue depth |
| Dependency | Availability, latency, error codes, saturation, and quota |
| Scope | Instance ID, dependency name, route, tenant, or partition |

Emit events when the breaker changes state, including:
- Timestamp and old/new states.
- Reason for state transition.
- Sample count and rates at evaluation time.
- Configured thresholds and window type.
- Protected instance or dependency.
- Run ID or correlation ID if under test.

Do not use individual high-cardinality correlation IDs as metric labels. Use metrics with bounded labels such as dependency, route group, and instance; keep detailed correlation IDs in logs or traces.

When investigating, correlate breaker metrics with dependency metrics and caller outcomes. If the breaker opens right as dependency timeouts rise, that is consistent evidence. If the breaker opens while the dependency is healthy and errors are mostly business 4xx responses, review the error classification.

## 17. Vendor-neutral configuration example and how to read it

The YAML snippet below is only an illustrative configuration model, not the schema of any specific library:

~~~yaml
circuit_breaker:
  dependency: payment-provider
  failure_classification:
    count_timeouts: true
    count_connection_errors: true
    count_server_errors: true
    count_business_4xx: false
  sliding_window:
    type: COUNT_BASED
    size: 40
    minimum_calls: 20
  opening_conditions:
    failure_rate_percent: 50
    slow_call_duration_ms: 700
    slow_call_rate_percent: 60
    combine_with: OR
  open_state:
    wait_duration_seconds: 15
  half_open:
    permitted_calls: 3
    maximum_wait_seconds: 5
    require_all_probes_successful: true
  safety:
    call_timeout_ms: 1000
    one_probe_per_permit: true
~~~

Verify the following meanings when mapping to a real library configuration:

- Does size mean number of calls or number of buckets?
- Is minimum calls applied before both failure rate and slow-call rate, or only one condition?
- Does the tripping rate use greater-than or greater-than-or-equal?
- Is a call timeout counted simultaneously as both a failure and a slow call?
- Are ignored calls included in the denominator?
- Does wait duration start when OPEN is set or after in-flight calls finish?
- Is permitted calls the total number of probes or concurrent probes?
- Is requiring all probes to succeed actually supported by the library, or must it be modeled with a custom policy?

A configuration should be accepted only after the semantics of every field have been verified by tests or library documentation.

## 18. End-to-end test scenario

Suppose an order service calls `payment-provider` through a client with a circuit breaker. SLOs require payment flow latency and availability to stay within bounds. The dependency may experience timeouts or return 5xx under overload.

### Preparation

1. Record breaker, timeout, retry, bulkhead, and fallback configurations.
2. Identify counted errors, window, minimum calls, failure threshold, and slow-call threshold.
3. Measure the baseline of `payment-provider` and caller at representative load.
4. Generate test data with idempotency keys so transactions can be reconciled.
5. Enable metrics and events for breaker states, probes, and dependency outcomes.

### Fault injection and observing tripping

1. Start a steady workload.
2. Inject a controlled rate of timeouts/5xx at `payment-provider`.
3. Confirm the load generator and gateway maintain the planned load.
4. Monitor breaker sample count, failure rate, and slow-call rate.
5. Record when the tripping condition is satisfied.
6. Verify new calls are fast-rejected or routed through fallback according to policy.
7. Confirm traffic to `payment-provider` drops and the caller does not exhaust threads/connections.

### Recovery and closing the circuit

1. Clear the fault at `payment-provider` and verify dependency recovery from an independent source.
2. Wait for the breaker's open duration to elapse.
3. Observe transition to HALF_OPEN and the number of granted probes.
4. Verify probes target the right endpoint and do not create unintended business transactions.
5. Allow probes to succeed according to defined criteria; confirm the breaker closes.
6. Continue the workload and check that the breaker does not immediately reopen.
7. Reconcile transactions, retries, fallbacks, and final order states.

### Pass criteria

- The breaker opens only when minimum calls are met and threshold conditions are actually satisfied.
- Business errors are not miscounted as dependency health failures.
- When OPEN, new calls do not continue overloading the dependency.
- The caller maintains fallback or rejection behavior according to contract.
- HALF_OPEN allows only the configured number of probes.
- The breaker closes only after probes meet recovery criteria.
- No duplicate transactions or lost business state occur.
- Caller SLI/SLO returns within bounds after recovery.
- Metrics and events explain every state transition.

## 19. Common configuration mistakes

| Issue | Consequence | How to detect |
|---|---|---|
| Minimum calls too low | A few random errors open the circuit | Test low-volume and short error bursts |
| Minimum calls too high | Circuit fails to open during off-peak hours | Simulate low traffic with failing dependency |
| Window too short | Breaker oscillates on bursts | Send short error bursts interleaved with successes |
| Window too long | Slow detection, retains impact of old failures | Measure time from first error to OPEN |
| Misclassifying 4xx | False open from business errors | Send valid 4xx responses |
| Ignoring slow calls | Threads/connections held despite no timeouts | Inject high latency while still returning success |
| Too many probes in HALF_OPEN | Dependency overloaded upon recovery | Test multiple instances transitioning to HALF_OPEN concurrently |
| Too few probes in HALF_OPEN | Slow recovery or concluding from weak sample | Check recovery throughput and probe count |
| Fixed open duration too short | Repeated retries while dependency is unstable | Keep dependency down longer and measure OPEN cycles |
| Missing jitter | Multiple instances probe simultaneously | Observe probe bursts across the cluster |
| Multi-layer nested retries | Amplifies call counts and skews failure rate | Count attempts at client, gateway, and dependency |
| Unbounded fallback | Errors shift to fallback path and cause new overload | Monitor fallback dependency and queue |
| Breaker state not observed | Hard to explain why circuit opened/closed | Correlate state transition events with metrics |

## 20. Test completion checklist

- [ ] Accurately defined which errors are counted and which are ignored.
- [ ] Identified the counting unit: attempt or business request.
- [ ] Documented window type, window size, and minimum calls.
- [ ] Tested thresholds just below, right at, and just above the boundary.
- [ ] Verified boundary operators according to the implementation.
- [ ] Tested both failure rate and slow-call rate.
- [ ] Tested behavior under low traffic, high traffic, and bursts.
- [ ] Verified OPEN blocks new calls and does not cause a retry storm.
- [ ] Checked that fallback, timeout, retry, and bulkhead coordinate properly.
- [ ] Verified probe count and concurrency in HALF_OPEN.
- [ ] Tested probe success, failure, timeout, and late results.
- [ ] Verified the breaker closes and does not oscillate continuously.
- [ ] Tested behavior across multiple instances and on instance restarts.
- [ ] Collected state transitions, sample counts, error rates, and latencies.
- [ ] Reconciled transactions and confirmed SLI/SLO after recovery.

Failure thresholds, observation windows, and tripping conditions form a unified policy. Thresholds define acceptable degradation, windows define the data evaluated, and HALF_OPEN provides evidence that the dependency is healthy enough to receive traffic again. When parameters are tested against representative traffic, edge cases, and multiple instances, the circuit breaker can protect callers while restoring service in a controlled manner.
