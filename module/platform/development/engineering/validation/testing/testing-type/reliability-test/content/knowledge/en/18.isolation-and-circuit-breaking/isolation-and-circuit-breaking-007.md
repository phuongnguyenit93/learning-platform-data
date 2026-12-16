# Impact of multiple instances having different circuit-breaker states

In a service running multiple instances, each instance can track dependency errors and control its circuit breaker using local state. When a dependency slows down or fails, instance A may transition its breaker to Open while instance B remains Closed because it has not observed enough errors, and instance C has already moved to Half-Open and started sending probes. The load balancer keeps distributing requests across these instances, so the same kind of request may succeed on one node while failing fast on another.

State divergence is not necessarily an implementation bug. Local breakers reflect each instance's own observation history; each instance can receive different request volumes, request types, and error timings. However, without understanding the system-wide impact, teams can mistakenly conclude the dependency has recovered, trigger retry storms, or let some instances keep pushing load into a degraded backend.

Reliability testing must verify behavior when multiple instances have different breaker states: how requests are routed, where remaining load concentrates, whether half-open probes synchronize, whether states converge, and how consistent caller outcomes remain. This lesson presents local and shared breaker models, how to read distributed state, routing/retry design, probe control, SLI measurement, and multi-instance test scenarios.

## 1. Why can breaker states differ?

A circuit breaker typically tracks errors within a time window or a request count. When thresholds are exceeded, it stops sending requests to the dependency for a period. Afterward, the breaker can allow some probes through to determine whether the dependency has recovered.

If the breaker sits inside each process, every instance maintains its own history:

- Instance A receives many requests to the dependency and observes enough failures to Open.
- Instance B receives fewer requests and has not reached the threshold yet.
- Instance C just started and lacks enough samples.
- Instance D finished its Open duration and is now Half-Open.
- Instance E serves different routes or tenants and does not observe the same error rate.

Therefore, multiple states can coexist at the same moment. During deployment scale-outs, restarts, or load-balancing shifts, this divergence becomes even more pronounced.

### 1.1. Common causes

- Requests are unevenly distributed across instances.
- Instances see different request volumes or operation mixes.
- Breakers started at different times.
- Some new instances lack sufficient samples.
- Some instances have separate local caches or connection pools.
- Thresholds, timeouts, or breaker configs differ across versions.
- An instance pauses due to GC or network delays, causing observations to arrive late.
- The load balancer uses sticky sessions or hash routing.
- Breaker state resets upon process restart.
- Half-Open probes are issued at different times.

State differences must be evaluated in light of configuration and request history. Do not look only at an aggregated dashboard and assume every instance is simultaneously Open or Closed.

## 2. Three basic states and per-instance behavior

| State | Typical behavior | Operational meaning |
|---|---|---|
| Closed | Requests are sent to the dependency; breaker records outcomes | Call path is permitted |
| Open | Requests are fast-blocked or routed to fallback | Protects the dependency from continued load |
| Half-Open | Only limited probes or requests are sent | Evaluates whether the dependency can accept load again |

One instance can transition states independently of others. For example:

| Instance | State | Requests to dependency | Observable outcome |
|---|---|---|---|
| A | Open | Blocked at application | Fast failure or fallback |
| B | Closed | Still sent | Timeout or success depending on backend |
| C | Half-Open | Only bounded probes | Probe success/failure drives transition |
| D | Closed, few samples | Still sent | Insufficient data to open breaker |

If the backend is failing, instances B and D can continue adding load. If the backend just recovered, instance C's probe might succeed without proving the full workload can safely return.

## 3. Local breakers vs. shared breakers

There are two common state-organization models:

### 3.1. Per-instance local breaker

Each process maintains its own counters, error window, Open/Half-Open state, and timers.

Strengths:

- No dependency needed to coordinate breaker state.
- Fast decisions, low latency.
- An instance can trip the call path as soon as it observes errors without waiting for cluster-wide updates.
- One instance's errors do not necessarily force all instances to open.

Limitations:

- Instances may react out of sync.
- Some instances still send requests while others are already Open.
- Half-Open probes can originate from many instances simultaneously.
- Restarts lose local history without state persistence.
- Aggregated dashboards can obscure instances stuck in another state.

### 3.2. Shared breaker or admission control

A shared state or coordinator can provide consistent decisions across multiple instances. This may be a control plane, shared store, or request-managing gateway.

Strengths:

- Can cap total requests or probes cluster-wide.
- Instances receive consistent decisions within synchronized state bounds.
- Can coordinate traffic ramp-up proportionally across the system.

Limitations:

- Shared state becomes a new dependency.
- State updates can lag or lose connectivity.
- Requires handling race conditions and probe ownership.
- Control-plane failures can leave breaker state indeterminate.
- Coordination latency and overhead increase.

No single option fits every system. Local breakers can pair with global rate limits or quotas to cap total load. What matters is clearly defining which decisions are instance-level and which are cluster-wide.

## 4. Why heterogeneous state affects callers

Suppose an API has 6 instances. Two instances are Open, three are Closed, and one is Half-Open. The load balancer distributes requests round-robin.

Callers may observe:

- First request hits an Open instance and gets fast failure.
- Next request hits a Closed instance and waits for timeout.
- Third request hits a Half-Open instance and may succeed.
- Retries hit yet other instances with different states.

Thus, the same logical operation can receive different outcomes across attempts. If callers retry without idempotency or without respecting retry budgets, an operation with side effects can execute multiple times.

### 4.1. Overall error rate can obscure issues

If Open instances return 503 fast while Closed instances time out slowly, aggregate metrics may lump two distinct failure modes together. Separate:

- Circuit-open rejections.
- Dependency timeouts.
- Dependency 5xx/connection errors.
- Half-open probe failures.
- Fallback successes or fallback failures.
- Caller cancellations and retries.

Separating error sources reveals whether the breaker is protecting the system or whether breaker policy is causing unnecessary errors.

### 4.2. Latency is also uneven

Open tends to fail fast, Closed may wait for timeouts, and Half-Open may be concurrency-limited. p50 can look better when many requests reject fast, even as success rate and caller experience worsen. Always read latency alongside success rate and offered load.

## 5. Remaining load can concentrate on Closed instances

When some instances are Open, the load balancer often keeps routing traffic to instances still accepting requests. If Closed instances shrink to a small subset of the fleet, load per remaining instance can jump sharply.

For example, 10 instances initially share 1,000 requests/second evenly. If 7 instances Open yet the load balancer pushes all traffic to the 3 Closed instances, each remaining instance can receive roughly 333 requests/second instead of 100. If the dependency remains degraded, those three instances can quickly Open or suffer resource exhaustion.

### 5.1. Circuit breakers do not automatically redistribute capacity

A breaker blocks dependency calls on a specific path. It does not automatically inform the load balancer which instances retain capacity, cap requests arriving at Closed instances, or allocate per-dependency quotas.

Combinations may be required:

- Per-instance concurrency limits.
- Global rate limits or token buckets.
- Load shedding at the gateway.
- Per-dependency bulkheads.
- Capacity- or readiness-aware load balancing.
- Retry budgets and backoff.

### 5.2. Avoiding concentrating load on a few instances

Monitor request rate, in-flight requests, and dependency call rate per instance. If a subset of instances absorbs most of the traffic, inspect routing, sticky sessions, health states, and capacity. Do not rely solely on running replica counts.

## 6. Half-Open and probe herd risk

When the Open duration ends, many instances can transition to Half-Open nearly simultaneously. If each instance sends probes without a cluster-wide limit, a newly recovered backend can receive a burst of probes or real requests.

Risk mitigation techniques:

- Randomize the Half-Open transition time within a bounded jitter window.
- Limit probe concurrency per instance.
- Use a global probe budget if total capping is needed.
- Probe only lightweight, representative, safe operations.
- Ramp request ratios gradually after probes succeed.
- Enforce a stabilization window before expanding load.

Probes must represent the dependency well enough to validate functionality without causing unintended side effects. For write paths, use dedicated test data and idempotency keys.

### 6.1. One successful probe is not enough

A lightweight request may succeed while the dependency still cannot handle real load. Half-Open should inspect a bounded sample or combine latency, error, and saturation signals. Even after transitioning to Closed, continue monitoring because rising load can bring errors back.

### 6.2. Probe failures and Open duration

If a probe fails, the breaker typically returns to Open or extends the wait duration. Increasing backoff can prevent overly frequent probing. However, excessively long wait durations keep the service rejecting traffic after recovery. Measure the trade-off and choose appropriate bounds.

## 7. State convergence and conditions to reopen traffic

Synchronizing every breaker state to a single instantaneous value is not strictly necessary. Define how long the system tolerates divergent states and what evidence permits expanding traffic.

A workflow might be:

1. Dependency health and latency pass a gate.
2. A subset of instances enters Half-Open with a small probe budget.
3. Monitor probe success and saturation.
4. Permit a fraction of instances to transition to Closed.
5. Step up traffic with observation windows.
6. If errors/latency climb, halt or revert to protective state.
7. Confirm recovery only when SLIs and dependency metrics stabilize.

Convergence here means convergence to safe system-wide behavior, not necessarily identical timer and counter values everywhere. New instances with few samples may still have different states yet must obey global admission limits.

## 8. Routing, sticky sessions, and breaker states

Routing decides which breaker state a caller encounters:

- Round-robin can alternate between Open and Closed.
- Least-connections can concentrate requests onto a small subset.
- Sticky sessions pin callers to one instance, so errors can persist for the session.
- Consistent hashing can pin a tenant or key to a single instance.
- Locality routing can cause one zone to observe different errors from another zone.

Testing must simulate the actual routing strategy deployed.

### 8.1. Sticky routing

Sticky sessions can repeatedly send a caller to an Open instance while other instances are Closed. That prolongs errors for a group of users. Verify rerouting mechanisms when an instance cannot serve, without losing session or transaction state.

### 8.2. Readiness-based routing

Readiness typically reflects whether an instance can accept traffic overall, yet an Open breaker for one dependency does not necessarily mean the whole instance is unable to serve. If a service offers multiple capabilities, decide whether overall readiness should turn false or only one capability routes to fallback.

Do not remove the entire instance from the load balancer due to an optional dependency if degraded mode meets the contract. Conversely, do not leave an instance marked ready for a critical capability when an Open breaker makes every request for that capability fail.

## 9. Breaker scope by dependency and operation

An instance may call multiple dependencies and operations. Using one shared breaker for everything can let errors in one dependency block unrelated call paths.

Consider scoping by:

- Dependency endpoint or cluster.
- Operation type: read, write, query, or publish.
- Tenant or traffic class when isolation is required.
- Region/zone if failure domains are separated.
- Dedicated credentials or connection pools.

Overly broad breakers create collateral failures; overly granular breakers suffer sparse samples and oscillation. Document breaker keys and how configurations are versioned.

### 9.1. Do not mix caller errors with dependency errors

Invalid requests or throttled callers are not necessarily signs of dependency failure. Caller-cancellation timeouts also need proper classification. If every error increments breaker counters, a misbehaving client can trip the breaker even when the backend is healthy.

### 9.2. Error classification

Explicitly define which error types count toward the breaker:

| Outcome | Typical handling to consider |
|---|---|
| Connection refused | Usually reflects dependency/network failure |
| Dependency processing timeout | Can count as failure; distinguish caller deadlines |
| HTTP 5xx from dependency | Usually a failure per policy |
| HTTP 429 | May require dedicated backoff/rate-limit handling |
| HTTP 4xx due to input | Should not automatically count as dependency failure |
| Caller cancellation | Not counted as dependency failure by default |
| Circuit-open rejection | Not a new request to the dependency |
| Fallback success | Does not mean the dependency succeeded |

Classification must match the semantics of each dependency. For instance, a 404 may be a valid result on a search API yet indicate misconfiguration on a mandatory endpoint.

## 10. Retries across multiple instances

Caller retries can hit different instances with different breaker states. This produces scenarios such as:

- First attempt gets an Open rejection, next attempt hits Closed and times out.
- First attempt times out on Closed, next attempt routes to Half-Open.
- Multiple retry layers generate extra attempts together.
- Sticky sessions send all retries back to the same Open instance.
- Retries increase load on remaining Closed instances.

Retry policy should:

- Enforce an overall deadline.
- Use exponential backoff and jitter.
- Set a retry budget per operation or dependency.
- Avoid retrying circuit-open rejections aggressively.
- Respect `Retry-After` or retry hints when present.
- Preserve idempotency keys for operations with side effects.
- Avoid stacked retries across client, SDK, proxy, and service.

### 10.1. Circuit-open response

Responses when a breaker is Open should carry clear semantics for callers: transient error, fallback, retry-after, or appropriate domain error code. Prevent callers from treating fast failures as permanent errors or retrying instantaneously.

### 10.2. Retries must not change operation identity

When callers resend the same operation across multiple instances, the idempotency key or operation ID must stay unchanged. If every attempt generates a new ID, one logical request can turn into multiple side effects.

## 11. Local breaker state after process restarts

Local breakers lose counters and timers on process restart unless state is persisted or shared. A new instance can start Closed while the rest of the fleet is Open.

This can create a fresh burst back onto a still-failing dependency. Options include:

- Booting breakers in a protective state briefly.
- Using global rate limits or admission control during startup.
- Warming up with bounded probes before taking full traffic.
- Restoring state from a shared control plane if semantics match.
- Accepting local resets while capping concurrency and monitoring closely.

Do not persist breaker state blindly for long periods. Stale state can force a new instance Open even after the dependency has recovered. If persisted, include timestamps, versions, expirations, and rules to reconcile against current health.

## 12. Heterogeneous breaker configuration across versions

During rolling deployments, old and new instances may run different thresholds, windows, timeouts, or half-open policies. State divergence then stems not only from request history but also from configuration differences.

Check:

- Configuration version per instance.
- Thresholds and sliding windows.
- Minimum request volume.
- Open duration and backoff.
- Half-open permitted calls.
- Timeouts and error classification.
- Fallback policy.
- Metric names and labels.

A rollout can cause part of the fleet to trip earlier or later. Reports should tag metrics with version to separate code/config effects from traffic effects.

### 12.1. Changing thresholds while a breaker is active

When thresholds change, is current state preserved or reset? Are counters recalculated under the new window? Verify library or implementation semantics and test during rolling updates.

## 13. Circuit breaker and bulkhead

The breaker decides whether calls to a dependency are allowed. The bulkhead limits how many resources a dependency or operation can occupy. Both mechanisms complement each other:

- Breakers reduce calls when dependencies show failure signals.
- Bulkheads stop slow calls from consuming all threads, connections, or workers.
- Concurrency limits protect instances and dependencies from excessive in-flight requests.
- Queue limits and admission control prevent unbounded backlog growth.

If a breaker is Open yet earlier requests remain hung, bulkheads and timeouts still need to operate. A breaker does not automatically cancel every in-flight call.

## 14. Fallback and degraded mode when breakers open

When a breaker opens, the service can:

- Return a transient error.
- Serve stale cache within approved bounds.
- Return partial data.
- Enqueue operations durably.
- Fail over to a backup dependency.
- Defer best-effort features.

Fallbacks must preserve business invariants. Do not serve stale cache for sensitive operations if old data could trigger invalid side effects. Do not return success for write operations without durable acknowledgement.

### 14.1. Measure fallback separately

Track fallback attempted, fallback success, and fallback failure separately from dependency success. If fallback succeeds, user-facing SLIs may hold even while the dependency remains down. Report both.

### 14.2. Fallback can also overload

If all instances fall back together, caches or secondary dependencies can experience higher load. Test fallback capacity and cap concurrency rather than assuming fallback is always cheap.

## 15. Observing breaker state at instance and cluster levels

Metrics should show how state is distributed:

- Instance counts in Closed/Open/Half-Open.
- Time each instance spends in each state.
- Request count and failure count per breaker key.
- Open transitions and half-open probe results.
- Circuit-open rejection rate.
- Dependency request rate from Closed/Half-Open instances.
- In-flight calls and timeouts.
- Fallback rate and outcomes.
- Config version and instance version.

### 15.1. Aggregation must not hide distribution

An aggregate gauge showing 50% Open instances does not reveal whether the remaining 50% are taking all traffic. Dashboards or queries must support grouping by instance, zone, version, and dependency, while also tracking newly booted instances without enough samples yet.

### 15.2. Cardinality

Do not attach request IDs or unbounded keys as metric labels. Instance ID, dependency, and breaker name usually suffice for metrics; keep operation details in controlled traces/logs.

### 15.3. Time synchronization

Understanding state transitions requires synchronized timestamps and event IDs. Log when breakers move Open/Half-Open/Closed along with reason and sample window.

## 16. Designing multi-instance test scenarios

A test should fix instance count, routing policy, workload, dependency fault, and breaker config.

| Scenario | How to set up | What to verify |
|---|---|---|
| One instance Open | Fail only traffic passing through instance A | Routing and load on other instances |
| Divergent states | A Open, B Closed, C Half-Open | Caller outcomes and dependency load |
| Uneven traffic | Sticky sessions or hash routing | Which instances get requests and whether any stay isolated too long |
| New instance restart | Reset local breaker state | Startup does not create a return burst |
| Concurrent Half-Open | Let multiple breakers finish Open duration together | Probe budget does not trigger a herd |
| Rolling config update | Different thresholds across versions | State and error rate by config version |
| Intermittent dependency recovery | Interleaved success/failure | Breakers do not flap continuously |
| Cross-instance retries | Callers retry under load balancing | Retry budget and idempotency hold |
| Fallback surge | Open breakers on most instances | Fallback dependency does not overload |
| Single-zone degradation | Inject fault in one zone | Blast radius and cross-zone routing |
| Shared breaker control-plane outage | Make shared state unavailable | Fail-safe behavior is deterministic |
| Missing telemetry on one instance | Stop metrics or events | Dashboard does not misreport cluster state |

### 16.1. Keep workloads representative

Use operation mixes and arrival rates close to real workloads. If tests hit only a single instance, load-balancer behavior and distributed breaker state cannot be evaluated.

### 16.2. Pin and record routing

Record routing algorithms, sticky-session behavior, zone affinity, and health states. If routing changes between runs, comparing breaker state outcomes may no longer be valid.

### 16.3. Creating reproducible state divergence

Use a fault proxy or test hook to fail requests for only one subset of instances. Wait for instance A to reach Open, keep B Closed by bounding its request count or starting B later, and advance C to Half-Open. Record state transitions before sending the evaluation workload.

## 17. Example: 6 instances calling the same payment dependency

An API has six instances. The payment dependency begins timing out. After one window, A and B are Open, C and D remain Closed, E is Half-Open, and F just restarted so its breaker lacks sufficient samples.

### 17.1. What can happen

- Callers routed to A/B receive fast failures.
- Callers hitting C/D keep waiting on the dependency and may time out.
- E sends bounded probes.
- F sends its initial requests after restarting.
- Caller retries can concentrate onto C/D/F.
- E's probes succeeding does not mean C/D/F have capacity for full load.

### 17.2. How to protect

1. Cap total concurrency calling the payment dependency.
2. Enforce retry budgets and jitter on callers.
3. Preserve idempotency keys across attempts.
4. Limit Half-Open probes cluster-wide.
5. Monitor per-instance state and total dependency QPS.
6. Ramp traffic up in steps when the dependency recovers.
7. Keep fallback bounded and never confirm payment success without a durable result.

### 17.3. Pass criteria

- Divergent breaker states are observed and explainable.
- Load does not concentrate past limits onto Closed instances.
- Half-Open probes remain within budget.
- Retries do not create duplicate payments.
- Fallbacks preserve business invariants.
- Once the dependency stabilizes, the service converges to serving within SLO.

## 18. Measuring SLI impact and recoverability

Evaluate at minimum:

- Success rate by operation and by instance.
- Circuit-open rejection rate.
- Dependency timeout/error rate.
- p95/p99 latency and fast-failure latency.
- Offered load, accepted load, and achieved throughput.
- In-flight requests and concurrency per instance.
- Half-open probe success/failure.
- Fallback success/failure.
- Retry attempts per logical operation.
- Time from dependency recovery to service steady state.
- Queue backlogs and pending transactions.

Do not judge a breaker solely by its blocked request ratio. A breaker may block many requests while protecting the dependency effectively, or open prematurely and hurt availability despite a healthy backend. Read dependency health, caller SLIs, and resource pressure together.

## 19. Pass criteria

A multi-instance test can set criteria such as:

- Per-instance state is observed and tagged with config version.
- Causes of state divergence are explained by traffic, timing, or configuration.
- Requests hitting Open instances follow a clear contract.
- Load on Closed/Half-Open instances stays within concurrency budgets.
- Half-Open probes are bounded locally and cluster-wide if needed.
- New instances do not breach quotas upon local state reset.
- Retries enforce deadlines, backoff, jitter, budgets, and idempotency.
- Routing does not overload remaining Closed instances beyond capacity.
- Fallbacks preserve business invariants and have verified capacity.
- Breakers do not flap continuously during intermittent dependency recovery.
- SLIs, dependency metrics, and recovery durations meet targets.
- Telemetry suffices to reconstruct state transitions and traffic distribution.

Breaker states do not have to be identical across every instance at all times. The essential criterion is that system-wide behavior remains bounded, predictable, and protective of dependencies while sustaining committed capabilities.

## 20. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming one Open instance means the whole cluster is Open | Misses instances still sending load | Track state per instance |
| Viewing only aggregated state | Misses load piling onto Closed nodes | Measure requests/in-flight per instance |
| Letting all instances enter Half-Open together | Probe herd | Jitter and global probe budgets |
| Retrying circuit-open rejections immediately | Unnecessary request spikes | Retry hints, backoff, and budgets |
| Resetting breaker state on restart without admission limits | Dependency receives fresh bursts | Startup protection and warm-up probes |
| Sharing one breaker across multiple dependencies | One backend error blocks unrelated paths | Split breakers by dependency/operation |
| Counting all 4xx as dependency failures | Breaker opens on bad inputs | Error classification |
| Treating fallback success as dependency recovery | Masks an unhealthy backend | Measure fallback and dependency separately |
| Letting load balancer check only process liveness | Routes to unserviceable instances | Capability-aware readiness |
| Ignoring config drift across versions | State divergence is hard to explain | Tag config versions and test rollouts |
| Not preserving idempotency across retries | Duplicate side effects | Durable operation identity |
| Closing breakers after one successful probe | Load jumps too quickly | Gradual ramp-up and steady-state gates |

## 21. Pre-conclusion checklist

- [ ] Breaker scope and state ownership are defined.
- [ ] Local state and shared control state are distinguished.
- [ ] State transitions are observed per instance and config version.
- [ ] Routing policy, sticky sessions, and zone affinity are documented.
- [ ] Dependency request rate and in-flight load per instance are measured.
- [ ] Half-Open probes are bounded, jittered, and outcomes verified.
- [ ] New/restarted instances are tested with reset breaker state.
- [ ] Error classification separates dependency failures, caller errors, and circuit rejections.
- [ ] Retries have deadlines, backoff, jitter, budgets, and idempotency.
- [ ] Fallbacks have verified capacity and preserve invariants.
- [ ] Dependency recovery does not create a probe/retry herd.
- [ ] Breaker state divergence does not break critical capabilities outside policy.
- [ ] SLIs and dependency health are evaluated together.
- [ ] Scenarios cover one Open instance, divergent states, restarts, rollouts, and zone failures.
- [ ] Evidence suffices to reconstruct states, routing, requests, and recovery timelines.

In a multi-instance fleet, differing breaker states are a natural consequence of local observation histories, routing, and startup timing. What must be verified is that divergence does not push uncontrolled load onto Closed instances, trigger Half-Open probe herds, or let retries and fallbacks violate business invariants. Observing per-instance state, capping total concurrency, coordinating traffic restoration, and measuring SLIs alongside dependency health enable accurate system-wide evaluation. Only when traffic, breaker states, and recovery timelines are linked by evidence can teams conclude that circuit breaking protects dependencies while sustaining service within contract.
