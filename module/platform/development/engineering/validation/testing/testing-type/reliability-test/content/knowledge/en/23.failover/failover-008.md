# Flapping and Unstable Back-and-Forth Switching

In a system with failover, a node or region can repeatedly be marked unhealthy and then healthy again. The orchestrator shifts traffic or leadership to the standby target; shortly afterward, health checks succeed again and the system shifts back to the old node. When this pattern repeats, the system falls into **flapping**: failover states and decisions oscillate continuously within a short window.

Flapping can destabilize a service worse than the initial fault. Every switch can trigger connection churn, cache cold-starts, replication catch-up, queue redeliveries, retries, and routing changes. Continuously transferring write authority risks stale data or conflicts. A newly recovered node is not necessarily stable enough to accept traffic or resume leadership.

Reliability testing must verify that the system distinguishes transient errors from sustained incidents, enforces anti-oscillation mechanisms, and switches only when conditions are sufficiently certain. This lesson belongs to the **Failover** chapter of the **Reliability Testing** module, focusing on **Flapping and Unstable Back-and-Forth Switching**. Its goal is understanding causes of oscillation, measuring impact, designing hysteresis/cooldowns, and verifying failover/failback against SLI/SLO, data consistency, and RTO/RPO.

## 1. What Is Flapping?

Flapping is the phenomenon where a component or orchestration decision flips back and forth repeatedly within a short timeframe. In failover, common symptoms include:

- Health checks alternating healthy/unhealthy.
- Traffic shifting back and forth between primary and standby.
- Leadership re-electing repeatedly without new incidents.
- Nodes being evicted from and rejoined to a cluster continuously.
- Circuit breakers cycling open/half-open/closed.
- Routes or endpoints toggling back and forth across replicas.
- Autoscalers rapidly scaling out and scaling in around a threshold.

One controlled failover after a genuine incident is not flapping. Flapping happens when the system cannot hold a stable decision: reversing immediately after switching, or repeating the same cycle without durable recovery criteria.

### 1.1. Flapping vs. Deliberate Repeated Failover

Multiple switchovers may be needed in a test suite when each is an independent, explicitly controlled failure scenario. Flapping is an unplanned or unnecessary sequence of transitions caused by noisy signals, overly sensitive thresholds, or policies lacking dampening.

Distinguish:
- **Valid failover:** fault is severe enough, authority transfers safely, and the system holds the new state.
- **Valid failback:** old node has recovered, synced data, and stayed stable long enough before reclaiming its role.
- **False positive:** health check reports failure even while the service remains capable of serving.
- **Flapping:** signals or decisions oscillate continuously, causing routing/leadership instability.
- **Failover loop:** a transition directly creates or triggers the condition causing the next transition.

### 1.2. Example of a Flapping Cycle

A primary database experiences a brief latency uptick for a few seconds. Health checks have a very short timeout and mark the primary unhealthy. The standby is promoted and traffic shifts. The old primary quickly answers probes again, so automation immediately fails back. Once write traffic returns, the old primary has not caught up on replication or warmed connection pools; latency climbs and health checks fail again. The system promotes the standby once more.

This cycle can repeat even without a prolonged outage. Every primary switch adds replication work, reconnects, retries, and request disruptions. Consequently, recovery criteria must measure stability over a window rather than a single passing probe.

## 2. Why Is Flapping Dangerous?

Flapping multiplies transition overhead and erases the benefits of failover.

Common impacts:

- **Reduced availability:** requests drop whenever routes or leaders shift.
- **Increased latency:** clients reconnect, DNS/service discovery updates, and caches rewarm.
- **Connection churn:** pools rapidly close and open connections, straining databases, proxies, and TLS handshakes.
- **Retry amplification:** requests failing mid-transition get retried, raising arrival rates.
- **Replication lag:** every primary switch triggers catch-up or changes replication direction.
- **Queue backlogs:** consumers shift or restart, messages redeliver, and throughput drops.
- **Data risk:** write authority or leadership without proper fencing can create stale writers or conflicts.
- **Control-plane load:** health probes, elections, route updates, and orchestration events surge.
- **Alert fatigue:** repetitive alerts obscure real incidents for operators.
- **Prolonged RTO:** the service fails to sustain a stable recovered state.

A system may log "failover completed" multiple times while user journeys continue failing. Therefore, measure both transition count and serving quality across the entire oscillation window.

## 3. Common Causes

### 3.1. Health Check Thresholds Set Too Close to Normal Levels

If latency hovers near the timeout threshold, minor jitter flips health checks continuously. For example, a probe times out at 200 ms while a dependency's normal p99 sits near 190 ms; slight jitter triggers false failures.

Check:
- Are thresholds grounded in actual latency distributions?
- Do timeouts account for network jitter and scheduler delays?
- Does a single failed probe flip state?
- Are multiple consecutive failures required?
- Does recovery use a separate threshold or only a single success?

### 3.2. Network Jitter and Intermittent Packet Loss

Networks may suffer elevated latency, packet loss, retransmissions, or asymmetric path failures without going completely down. Heartbeats may arrive late while data-plane traffic works, or probes may take a different network path than live traffic.

Distinguish:
- A node that is genuinely dead.
- A running node isolated from a subset of members.
- A unidirectional network fault.
- Control-plane probes delayed while the data plane serves normally.
- Partial network recovery creating alternating healthy/weak intervals.

A single health check cannot accurately diagnose all these cases. Leader/failover decisions must rely on quorum, write authority, and appropriate fencing.

### 3.3. Overload Causing Health Checks to Fail

When CPU, thread pools, or connection pools approach saturation, health endpoints slow down even though processes are alive. Health check timeouts trigger failover; traffic dumps onto remaining replicas, overloading them and failing their health checks too. This forms a positive feedback loop.

Do not rely on the same overloaded resource to decide a system is dead without considering other signals. Separate liveness, readiness, dependency health, and business health by purpose.

### 3.4. Health Checks Over-Coupled to Dependencies

If service liveness depends on a database or external API, a dependency outage can restart or de-route every replica simultaneously. When the dependency recovers intermittently, instances toggle state repeatedly.

Readiness can inspect essential dependencies to govern traffic intake; liveness should generally focus on process forward progress. Identify which dependencies are mandatory for the tested journey and whether degraded mode applies.

### 3.5. Premature Failback

A node newly reporting healthy may not yet have:
- Caught up on replication.
- Finished log recovery.
- Warmed caches.
- Restored connection pools.
- Reached required capacity.
- Received current membership/terms.
- Obtained valid write authority.

If automation fails back immediately after one successful probe, the node takes over before ready, sparking a recurring failover/failback cycle.

### 3.6. Inconsistent Timeout and Retry Policies

Components may use differing heartbeat intervals, election timeouts, health thresholds, client timeouts, and circuit-breaker thresholds. If timers are not coordinated under a shared budget, one layer fails over while another layer is still retrying or waiting.

Map out all policy timelines, define relationships between them, and test behavior when timer callbacks delay or clocks drift.

## 4. Positive Feedback Creating a Failover Loop

A failover loop can develop through this sequence:

1. A dependency or node slows down.
2. Health checks fail and the node is evicted.
3. Traffic shifts to remaining nodes.
4. Remaining nodes take higher load and latency climbs.
5. Health checks on remaining nodes also fail.
6. The system keeps shifting traffic or electing new leaders.
7. Reconnects, retries, and recovery work add further load.
8. The system struggles to stabilize even after the initial fault subsides.

This is a positive feedback loop: protective actions triggered by degradation make the degradation worse.

### 4.1. Separating Root Cause from Consequence

When investigating, do not stop at which node went unhealthy first. Cross-check:
- Did the initial fault strike a dependency, network, or process?
- Which health probe failed and what does it check?
- How did traffic shift after each decision?
- How did resource usage jump on remaining nodes?
- Did retries and reconnects start before or after failover?
- Were healthy nodes evicted due to a shared dependency?
- Did failback happen before state/capacity stabilized?

A timeline keyed by Run ID and correlation ID separates root failures from cascading impacts.

## 5. Hysteresis: Using Different Thresholds to Enter and Exit Fault States

**Hysteresis** uses different conditions for transitions in each direction to prevent oscillation around one threshold.

For example, a node is marked unhealthy if its health score drops below 60 across several consecutive windows; it returns to healthy only when score exceeds 80 across multiple windows. The gap creates a buffer zone, reducing continuous switching when metrics hover between 60 and 80.

For latency, you can:
- Mark degraded if p95 exceeds a high threshold over multiple windows.
- Recover only when p95 stays below a lower recovery threshold over a stability period.
- Hold degraded state for a minimum duration to avoid toggling back and forth.

Design hysteresis around specific metrics and targets. Never pick high/low thresholds arbitrarily; base them on baselines, SLOs, load levels, and signal lag.

### 5.1. Hysteresis Does Not Replace Quorum or Fencing

Hysteresis stabilizes health decisions, yet does not guarantee a single writer or leader. For write-authority failover, quorum/consensus, terms/epochs, leases, and target-side fencing remain essential.

A node must never keep writing merely because its local health check reports healthy. Write authority must be validated by the protocol designed for it.

## 6. Consecutive Failures, Success Thresholds, and Evaluation Windows

Instead of flipping state on one probe, require multiple consecutive failures or a failure ratio within a window.

Examples:
- 3 consecutive failed probes to transition to unhealthy.
- 5 consecutive successful probes to transition back to healthy.
- Within 30 seconds, at least 80% of probes must succeed to count as recovered.

These reduce the impact of single-sample blips. However:
- Consecutive probes are not independent if they traverse the same network path.
- Overly long windows delay fault detection and raise RTO.
- Overly short windows remain sensitive to jitter.
- Overly frequent probes add load to dependencies.

Document the window, probe frequency, timeout, failure/success counts, and effect on detection delay.

### 6.1. Failure Ratio Within a Window

You can track failed probes over a window:

\[
FailureRatio = \frac{\text{Failed probes}}{\text{Total probes}}
\]

A node transitions to degraded when failure ratio exceeds an upper threshold over a window, and returns to healthy only when ratio drops below a lower threshold. Using two distinct thresholds establishes hysteresis.

Do not use probe ratios when probe counts are tiny or sampling is irregular without adjustments. Record denominators, observation windows, and probes dropped by collectors.

## 7. Cooldown, Hold-Down, and Dampening

**Cooldown** is a period after a transition during which the system restricts repeating similar actions. A **hold-down timer** keeps the current state for a minimum duration before allowing another transition unless defined emergency criteria fire. **Dampening** lowers sensitivity to brief or repeated flaps.

These mechanisms help:
- Prevent immediate failback after one passing probe.
- Give new nodes time to stabilize and warm caches.
- Let replication catch up.
- Reduce route updates or leader elections.
- Limit control-plane churn.

However, overly long cooldowns can trap traffic on a genuinely failed node and slow recovery. Provide safe, evidence-backed override conditions for severe incidents.

### 7.1. Cooldown Differs from Recovery Time

Cooldown is an orchestration policy; recovery time is how long the service actually takes to recover. Do not report cooldown duration as service recovery. While a node sits in cooldown, measure SLIs to see whether live traffic is being served properly.

### 7.2. Transition Rate Caps

You can cap failovers/failbacks within a time window. Upon hitting the cap:
- Hold the chosen safe state temporarily.
- Emit a flapping alert.
- Suppress automatic failback.
- Require health and data consistency checks.
- Allow further switches only when explicit criteria pass.

Caps must stop loops without locking the system onto an unsafe node. If the current node loses quorum or gets fenced, policy must defer to write-authority protection.

## 8. Separating Failover and Failback Conditions

Failover and failback serve different goals and should not share identical conditions.

**Failover** must react fast enough when a node or fault domain stops responding. Criteria can rely on multiple probes, quorum, lost write authority, or severe health degradation.

**Failback** demands greater caution:
- Old node recovered processes and dependencies.
- Replication caught up or state reconciled.
- Node holds current term/epoch and no stale authority.
- Capacity and caches are ready.
- Health stayed stable over a longer window.
- Traffic shifting can proceed incrementally.
- Rollback is ready if metrics degrade again.

One sound pattern automates failover per policy while triggering failback only after stability windows and full state/capacity checks; critical systems may require controlled operational approval.

### 8.1. Canary Failback

Instead of shifting 100% of traffic back to the old node at once, route a small fraction first. Watch latency, error rate, replication, and business invariants. If criteria pass across the window, step up percentages; if metrics degrade, halt and keep the current stable topology.

Canary failback requires routing and data rules that safely allow both groups to serve. With a primary-only writer, never route writes to two primaries just to run a canary.

## 9. Multi-Dimensional Health Checks and Stability Signals

Do not base failover decisions on a single endpoint or metric. Depending on architecture, combine:
- Process liveness.
- Traffic readiness.
- Dependency health.
- Inter-member network reachability.
- Quorum and membership.
- Replication freshness.
- Term/lease/fencing status.
- Business synthetic transactions.
- Capacity and saturation.
- Windowed error rates/latency.

Signals need distinct semantics. A follower may be ready for reads while ineligible for leader promotion. A process-healthy node may lack quorum to commit writes.

### 9.1. Avoiding Shared Failures in Probes

If all replicas probe the same dependency, a dependency outage turns every replica unhealthy together. If probes share thread pools with business requests, overload slows probes and creates false failures.

You can:
- Keep probes lightweight and bounded.
- Decouple liveness from dependency checks.
- Cap probe concurrency and timeouts.
- Separate local faults from shared dependency outages.
- Check quorum from the membership protocol's perspective.
- Use synthetic transactions separately for journey verification rather than as sole liveness.

## 10. Circuit Breaker Flapping and Coordination with Failover

Circuit breakers can rapidly cycle open, half-open, and closed if a dependency recovers sporadically or thresholds are too sensitive.

Risks:
- Half-open lets too many probes through simultaneously.
- Breaker closes on one success and reopens on the very next failure.
- Many instances transition together, generating synchronized retries.
- Failover routers and circuit breakers make conflicting decisions.
- Fallbacks mask a dependency that remains broken.

Coordination practices:
- Enforce minimum open duration and cap half-open probes.
- Require sufficient samples or windowed stability for success.
- Inform failover policies which dependencies breakers protect.
- Allow retries only within budget and on idempotent ops.
- Separate breaker transitions from node failover transitions in metrics.

Circuit breakers protect callers from dependencies; failover shifts workloads or serving authority. They complement each other without replacing one another.

## 11. Leader Election and Flapping

In leader-based systems, overly tight heartbeat timeouts cause followers to repeatedly suspect the leader. If election timeouts sit near latency jitter, elections loop even when the leader is alive.

Factors to inspect:
- Heartbeat intervals and election timeouts.
- Scheduler pauses, GC pauses, and CPU starvation.
- Network jitter and packet loss.
- Quorum availability.
- Abnormal term/epoch escalation.
- Continuous fencing token issuance.
- Candidate log/state eligibility for promotion.
- Rejection of stale leader writes once a new term takes effect.

Randomized election timeouts lower collision risk among candidates, yet do not fix bad timeouts or flaky networks. Inspect election rate, term changes, and write continuity.

## 12. Measuring Flapping and Its Impact on SLI/SLO

A report stating only "node healthy" or "failover success" is insufficient. Measure transition counts, state durations, and serving quality.

Useful metrics:

**State transitions**
- Count of healthy → unhealthy transitions.
- Count of unhealthy → healthy transitions.
- Count of leader changes.
- Count of failovers/failbacks.
- Count of route/endpoint changes.
- Count of circuit breaker transitions.

**Stability**
- Time spent in each state.
- Interval between consecutive transitions.
- Transitions within rolling windows.
- Count of failover/failback cycles.
- Longest continuous stable streak.
- Percentage of time degraded.

**Impact**
- Request success rate.
- p95/p99 latency.
- Timeout and retry rates.
- Connection creation/close rates.
- Queue depth and oldest message age.
- Replication lag.
- Duplicate/missing transactions.
- Error budget consumption.

A simple flapping metric per entity can be defined as:

\[
FlapRate = \frac{\text{State transitions}}{\text{Observation duration}}
\]

Units may be transitions/hour. Pair this metric with state definitions and observation windows; no universal threshold fits every system. One valid incident transition must not be conflated with multiple futile oscillations.

### 12.1. Measuring Stabilization Time

A stable window can be defined as a continuous interval where:
- Health/readiness meets criteria.
- Zero new failovers/failbacks occur.
- SLIs remain within thresholds.
- Replication lag and queue age stay within bounds.
- Zero data invariants are violated.

Recovery time completes only when business journeys sustain criteria across the defined stable window, not at the first passing probe.

## 13. Timelines and Investigation Evidence

Record these timestamps as applicable to the architecture:

- fault_applied_at
- first_probe_failure_at
- unhealthy_declared_at
- failover_requested_at
- traffic_switch_started_at
- new_target_ready_at
- first_success_after_switch_at
- old_target_recovered_at
- failback_eligible_at
- failback_started_at
- failback_completed_at
- stable_window_started_at
- service_restored_at

Use UTC timestamps to correlate cross-system logs and monotonic durations inside processes/agents for intervals. Record Run ID, node/zone ID, versions, health policy version, and correlation IDs.

Timelines must show which probe, threshold, state, and action triggered each switch. Do not rely solely on wall-clock timestamps if host clocks can skew; cross-check sequences, traces, election terms, and routing events.

## 14. Designing Flapping Test Scenarios

Good tests induce controlled oscillation around health thresholds and verify whether the system dampens noise and keeps topology stable.

### 14.1. Preparation Steps

1. Identify the target: node, service, dependency, leader, or route.
2. Record health checks, timeouts, thresholds, consecutive failure counts, and recovery policies.
3. Record baseline SLIs, capacity, replication lag, and traffic distribution.
4. Identify the isolated failure domain and fault controller.
5. Prepare stop conditions and fault removal steps.
6. Attach Run IDs and enable required events/audits.

### 14.2. Inducing Oscillation

Simulate:
- Latency hovering around probe timeouts.
- Brief packet-loss bursts.
- Dependencies alternating errors and successes.
- CPU or thread pools near saturation.
- Intermittent heartbeat delays.
- Node pause and resume cycles.
- Replication lag rising and falling around promotion/failback thresholds.

A full outage is unnecessary. The goal is testing reaction to unstable signals while keeping faults inside authorized scope.

### 14.3. Observing Decisions

Record:
- Consecutive failed probe counts.
- When nodes transition to degraded/unhealthy.
- Failover/failback counts.
- Cooldown and hold-down durations.
- Quorum, terms/epochs, and fencing.
- Route changes and connection churn.
- In-switchover SLIs.
- Replication/cache/queue states.

### 14.4. Removing Faults and Verifying Recovery

After stopping the fault:
- Confirm the node stays healthy continuously across the stable window.
- Verify data and replication prior to failback.
- Verify current write authority.
- Observe canary or staged traffic shifts if configured.
- Ensure no fresh transition loop begins.
- Reconcile requests, transactions, messages, and queues.
- Measure RTO, stabilization time, and consumed error budget.

## 15. Fault Injection Scenario Matrix

| Scenario | How to induce conditions | Behavior to verify |
|---|---|---|
| Threshold-border latency | Add variable delay near probe timeout | Hysteresis prevents toggling on individual spikes |
| Bursty packet loss | Simulate intermittent packet drops | Timeouts do not spark election/failover storms |
| Flaky health endpoint | Return alternating probe success/failure | Consecutive thresholds and recovery windows work |
| Shared dependency outage | Slow a shared dependency across all replicas | No mass restarts/failovers from flawed liveness |
| CPU/worker saturation | Ramp load in controlled steps | Probes and business SLIs are differentiated |
| Leader heartbeat delay | Delay heartbeats while preserving data path per scenario | Elections and quorum stay safe |
| Oscillating replication lag | Vary replication throughput | No premature failback before state catches up |
| Node pause/resume | Pause then resume one node | Stale node does not reclaim old authority |
| Circuit breaker flapping | Inject errors alternating with successes | Half-open probes and open duration stay bounded |
| Route update delay | Slow down routing propagation | No split traffic or route oscillation |
| Autoscaling threshold oscillation | Drive load around scaling threshold | Scaling policy enforces stabilization window |
| Canary failback | Route partial traffic to old node | Gradual ramp-up; halts if SLIs degrade |

Run single failure modes before combining them. Every test requires target, duration, baseline, stop conditions, and fault removal steps.

## 16. Example: Health Check Oscillating Around Threshold

Suppose a readiness probe has a 300 ms timeout while a dependency responds in 250–350 ms under jitter. Current policy marks the node unhealthy after one failed probe and healthy immediately after one success.

Likely outcome:
- One 320 ms probe evicts the node.
- Traffic shifts to other replicas.
- The next probe takes 270 ms, re-adding the old node.
- Requests redistribute back.
- A 340 ms spike evicts it again.

Improvements:
- Require multiple consecutive failures or windowed failure ratios.
- Use a separate recovery threshold lower than the degradation threshold.
- Require a stable window before failback.
- Cap transitions within a rolling window.
- Evaluate dependency latency and business SLIs instead of one raw probe.
- Keep readiness and liveness separate.

After tuning, rerun the same jitter profile and compare transition counts, detection delay, availability, p99, and recovery time. Hysteresis must not push detection delay past targets when a node genuinely dies.

## 17. Example: Premature Failback Before Replication Catches Up

Suppose node A is primary, and node B is promoted after A disconnects. A's process restarts and its health endpoint returns success while its replication log still lags significantly behind B.

If automation fails back immediately:
- Write traffic returns to A.
- A lacks transactions committed on B.
- Clients see stale state or rejected writes.
- Replication restarts in reverse.
- Latency and health checks degrade, triggering yet another failover.

Failback criteria must include:
- Node A receives current term/epoch.
- A syncs up to the required log position.
- Fencing guarantees only the current writer is accepted.
- Capacity and dependency readiness pass.
- Health stays stable over a sufficient window.
- Traffic shifts smoothly with rollback readiness.

A passing health endpoint is just one recovery signal, never sufficient by itself.

## 18. Example Anti-Flapping Policy

An illustrative policy using separate thresholds and windows for degraded, failover, and failback:

~~~yaml
health_policy:
  probe:
    interval_ms: 1000
    timeout_ms: 400
    consecutive_failures_to_degrade: 3
    success_ratio_window_seconds: 30
    minimum_success_ratio_to_recover: 0.95

  failover:
    require_unhealthy_duration_seconds: 5
    require_quorum: true
    enforce_fencing: true
    minimum_hold_down_seconds: 20
    max_transitions_per_10m: 3

  failback:
    automatic: false
    minimum_stable_seconds: 120
    replication_lag_max_ms: 50
    require_current_term: true
    require_capacity_check: true
    traffic_shift: staged

  alerts:
    flap_rate_threshold_per_hour: 4
    repeated_leader_change: true
    unstable_readiness: true

  stop_conditions:
    - multiple_writers_detected
    - data_invariant_violation
    - critical_slo_breached
    - fault_outside_test_scope
~~~

Values are illustrative only. Thresholds, windows, hold-downs, and transition limits must come from latency distributions, detection targets, RTO, topology, and SLOs. Automatic failback is disabled here to illustrate a policy choice for systems needing controlled failback; this is not a universal rule.

### 18.1. Hysteresis and Hold-Down Pseudocode

~~~text
if state == HEALTHY:
    if failure_ratio >= unhealthy_threshold
       for required_failure_window:
        mark DEGRADED
        start hold_down timer

if state == DEGRADED:
    if critical_failure_confirmed and quorum_allows:
        fence old writer if required
        perform failover
        mark FAILOVER_ACTIVE

if state == FAILOVER_ACTIVE:
    if old_target_is_healthy
       and replication_is_current
       and stable_window_completed
       and hold_down_elapsed:
        mark FAILBACK_ELIGIBLE
        perform staged failback according to policy

if transitions_in_window > transition_limit:
    raise FLAPPING_ALERT
    suppress automatic failback
    keep only a protocol-safe serving authority
~~~

Pseudocode illustrates the concept, not a consensus algorithm. Quorum, term, and fencing conditions must be enforced by the protocol or authoritative component. Hold-down must never allow an unauthorized writer to keep writing.

## 19. Pass Criteria and Stop Conditions

### Pass Criteria

- Health signals do not toggle continuously from a single spike within tested jitter bounds.
- Failover triggers within target time once genuine failure is confirmed.
- Failback happens only after the old node syncs, has sufficient capacity, and stabilizes.
- Transition counts remain within policy limits over the observation window.
- Never are two writers accepted for the same resource.
- Routes and clients do not bounce back and forth outside policy.
- Retries, connection churn, and queue backlogs do not cause a second overload loop.
- Critical SLI/SLO are sustained or degraded mode executes cleanly.
- Data and transactions suffer zero loss, duplication, or invariant breaches.
- The service holds the stable window and meets defined RTO/RPO.

### Stop Conditions

- Multiple writers or split-brain detected.
- Data invariant violated.
- Error rate or p99 exceeds safety threshold.
- Transitions exceed transition limit.
- All replicas lose readiness or quorum.
- Fault spreads outside test scope.
- Fault cannot be removed or telemetry is lost for safe evaluation.

Do not wait until the entire cluster fails before stopping. Establish stop conditions prior to inducing oscillation.

## 20. Analyzing Results and Choosing Improvements

When flapping appears, classify by root cause:

- **Threshold too sensitive:** raise failure confirmation, tune timeouts, or add baseline-driven hysteresis.
- **Unrepresentative probe path:** separate health signals and add synthetic business checks.
- **Shared dependency failure:** decouple secondary dependencies from liveness; define degraded mode.
- **Overload feedback loop:** cap concurrency, retries, queues, and shift traffic incrementally.
- **Premature failback:** enforce replication/capacity checks and stable windows.
- **Network instability:** tune failure detectors to jitter, quorum, and topology rather than just stretching timeouts.
- **Control-plane race:** serialize state transitions or use versions/terms to discard stale actions.
- **Autoscaling oscillation:** add stabilization windows, scaling rate caps, and min/max capacity bounds.
- **Clock/timer mismatch:** use monotonic in-process durations, synchronize timestamps, and verify timer semantics.

After tuning, rerun the same scenario and compare:
- Flap rate and transition counts.
- Detection delay and failover duration.
- Stable recovery time.
- Availability, error rates, and tail latency.
- Retry amplification and connection churn.
- Replication lag and data invariants.
- RTO/RPO and error budget.

Do not optimize purely to lower flap counts if doing so makes detection sluggish or traps traffic on broken nodes. Aim to balance accurate detection, safe switchover, and steady serving.

## 21. Common Mistakes

- **Failing back right after one passing probe:** node may lack sync or sufficient capacity.
- **Sharing one threshold for failover and failback:** invites oscillation around the boundary.
- **Overly long cooldown:** traps the service in degraded state when genuine failover is needed.
- **Overly short cooldown:** denies new nodes adequate stabilization time.
- **Counting only health probes:** ignores business SLIs and write authority.
- **Coupling liveness to every dependency:** shared outages restart all replicas together.
- **Ignoring network jitter:** heartbeat timeouts trigger false elections.
- **Shifting 100% traffic at once:** newly recovered nodes get overwhelmed immediately.
- **Uncapped half-open probes:** circuit breakers trigger recovery bursts.
- **Ignoring route propagation:** clients hit old and new endpoints simultaneously.
- **Not measuring connection churn and retries:** flapping generates self-inflicted load.
- **Skipping replication checks before failback:** risks returning to a stale node.
- **Reducing transition counts artificially:** masks failures by making detection excessively slow.
- **Omitting policy versions:** makes explaining why transitions occurred difficult.

## 22. Checklist for Flapping and Stable Failover Testing

- [ ] State machine and healthy/degraded/unhealthy/failover/failback states are defined.
- [ ] Probe intervals, timeouts, failure thresholds, and recovery thresholds are recorded.
- [ ] Hysteresis, consecutive failures/successes, and observation windows are defined.
- [ ] Cooldown/hold-down/dampening exist alongside safe override rules.
- [ ] Failover and failback use criteria tailored to their distinct goals.
- [ ] Readiness, liveness, dependency health, and business health are separated.
- [ ] Quorum, terms/epochs, and fencing protect write authority.
- [ ] Replication freshness and capacity are verified prior to failback.
- [ ] Transition caps and flap-rate alerts are configured.
- [ ] Network jitter, packet loss, probe flapping, and flaky dependencies are tested.
- [ ] Overload, heartbeat delays, replication lag, and route propagation delays are tested.
- [ ] Failover/failback counts, stable windows, SLI/SLO, and error budgets are measured.
- [ ] Retries, connection churn, queues, and replication overhead are monitored.
- [ ] Zero duplicates, missing transactions, or multiple writers occur.
- [ ] RTO/RPO and stable recovery timestamps are verified.
- [ ] Stop conditions, Run IDs, and fault removal are prepared upfront.

## 23. Key Takeaways

Flapping happens when health signals or failover/failback decisions oscillate back and forth continuously. Causes typically lie in overly tight thresholds, network jitter, overload, shared dependencies, uncoordinated policy timers, or failing back before nodes are truly ready. Every flip adds routing, connection, retry, replication, and queue work, amplifying the original incident.

Use hysteresis, multi-check confirmation, observation windows, cooldowns/hold-downs, and separate failback criteria. Combine health checks with quorum, replication freshness, capacity, and fencing; measure flap rates alongside SLI/SLO and stable recovery windows. Declare failover stable only when oscillation ceases, a single valid write authority exists, data is consistent, and business journeys sustain recovery objectives.