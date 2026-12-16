# Testing That Degraded Mode Exits Automatically Under the Right Conditions

Degraded mode allows a service to continue offering partial functionality when a dependency, resource, or infrastructure zone falls below normal operating levels. For instance, a service may temporarily serve cached data, disable recommendations, defer notifications, or switch to read-only when the write database is unready. However, a degraded mode is only safe when it has explicit entry criteria, operating bounds, recovery signals, and exit rules.

If a service stays in degraded mode after the root cause is resolved, users continue receiving stale data, disabled features, or unnecessary slowdowns. If the service exits too early, errors recur and cause oscillation between normal and degraded states. Therefore, testing must prove degraded mode **exits automatically once recovery conditions are confirmed**, while not exiting prematurely on a single successful probe or brief metric blip.

## 1. Objectives and Boundaries of Degraded Mode

Degraded mode is an intentional serving policy when a system cannot deliver full functionality. It specifies which features stay active, which are restricted, which substitute data may be used, and which conditions allow returning to normal operation.

Examples:

- Catalog service uses age-bounded cache when the primary data service is temporarily unreachable.
- Analytics page hides non-essential charts when the data warehouse is slow, while keeping core metrics visible.
- Order service keeps accepting requests while deferring notification emails into a durable queue.
- An API switches to read-only mode when the primary database is unready for writes.
- Recommendation service disables personalization models and returns a verified popular items list.

Degraded mode must be defined by business flow and user impact, not just a config flag. For example, `degraded=true` does not specify what users can still do, how stale data may be, or when the system may clear the mode.

Each mode should define:

- Triggering fault or condition.
- Functions retained, restricted, or disabled.
- Substitute data sources and freshness limits.
- Maximum duration allowed in degraded mode.
- Recovery signals and how dependency readiness is verified.
- Exit conditions, re-entry conditions, and retry limits.
- Behavior for in-flight requests, queues, and data generated during degradation.
- Metrics, logs, alerts, and accountable owners when duration limits are exceeded.

## 2. Distinguishing Self-Recovery from Manual Termination

A system may enter degraded mode automatically yet exit only when an operator edits configs or restarts processes. That is not self-terminating behavior. When operational requirements call for self-recovery, the application must monitor recovery conditions and transition back to normal mode per defined policy.

| Exit method | Characteristics | Risks to test |
|---|---|---|
| Automatic by probe | App probes dependency and exits when criteria pass | Overly light probes or single-pass triggers cause early exit |
| Automatic by stability threshold | Exits only after metrics stay within bounds across a window | Window too short causes flapping; too long prolongs degradation |
| Automatic by orchestration event | Receives signals that region/instances recovered | Delayed, duplicate, or out-of-order events |
| Controlled manual exit | Operator verifies and authorizes exit | Can be forgotten, delayed, or bottlenecked on one person |
| Hybrid | Auto-verifies, with override to hold or force transitions | Must define clearly who can hold or override states |

Even when manual sign-off holds final authority, the system can still self-evaluate and propose exit readiness. Reports must distinguish "recovery criteria met," "transition back to normal started," and "recovery completed."

## 3. State Model and Transitions

A testable model includes these states:

1. **NORMAL:** delivers full functionality within normal SLIs/SLOs.
2. **DEGRADED:** delivers restricted functionality per policy.
3. **RECOVERY_CHECK:** dependency shows signs of recovery; system runs probes or evaluates a stability window.
4. **RESTORING:** refreshes data, drains queues, warms caches, or re-enables paused features before reopening full traffic.
5. **NORMAL:** checks finish and service returns to normal operation.

If recovery checks fail during `RECOVERY_CHECK` or `RESTORING`, the system reverts to `DEGRADED` per policy. State transitions must be safe when multiple requests or multiple instances evaluate concurrently.

    NORMAL
      | error conditions exceed threshold
      v
    DEGRADED
      | dependency shows signs of recovery
      v
    RECOVERY_CHECK
      | probes/stability window pass
      v
    RESTORING
      | data and features ready
      v
    NORMAL

    RECOVERY_CHECK or RESTORING
      | probe fails, SLI degrades, or data unready
      +--------------------------------------> DEGRADED

Not every system needs a separate `RESTORING` state. However, if exiting degraded mode requires refreshing caches, draining backlogs, syncing data, or ramping load gradually, an explicit state representing that work prevents flipping all features back on too early.

## 4. Defining Recovery Conditions

Exit conditions must reflect actual ability to perform business work. Checking only whether a process is alive or an endpoint returns HTTP 200 is usually insufficient.

Depending on the dependency, signals may include:

- Database ready for the exact operation types needed, including reads/writes and primary/replica roles.
- Connection pools creating valid sessions and representative queries completing.
- Brokers allowing publish/consume on target topics with manageable backlogs.
- External APIs passing auth, TLS, and a verifiable operation.
- Caches populated or verified against required data revisions.
- Queue age, replication lag, error rates, and latencies back within thresholds.
- Representative end-to-end requests completing with accurate data and permissions.

Recovery conditions should be split into:

**Hard gates:** if any condition is missing, degraded mode must not exit. For example, write database unready, write permissions unfenced, or restored data unreconciled.

**Stability signals:** must hold over a window or minimum sample size. For example, error rate below threshold, p95 latency within SLO, and queue backlog steadily shrinking.

**Capacity gates:** the dependency does not merely respond—it has sufficient capacity for expected traffic. A database handling a few probes per second may not be ready for full traffic.

These conditions must be defined before running tests. Never relax thresholds after viewing results just to make exit look successful.

## 5. Recovery Probes Must Represent Features Being Re-Enabled

Overly light probes produce false positives. For instance, a successful TCP connect does not prove database queries work; an API health endpoint may reply without checking credentials or critical dependencies; a broker may report healthy nodes yet lack publish permissions on the needed topic.

Probes should match the target:

| Dependency/feature | Minimum probe potentially needed | Additional checks before exit |
|---|---|---|
| Write database | Connect with app credentials and run a rollbackable write or write to test data | Primary role, replication lag, pool health, and consistency |
| Read database | Representative query over the real client path | Replica lag, latest data, and read permissions |
| Message broker | Publish/consume test message on the target topic | Consumer groups, offsets, backlog, and permissions |
| External API | Authenticated request returning contract-compliant response | Latency, quotas, per-endpoint errors, and business status |
| Cache | Read entry with known version or warm-up test key | Source revision, stale entries, hit/miss, and primary load |
| Identity service | Authenticate test account and verify permissions | Fresh tokens/credentials, permission cache, and expiration |

Probes must not trigger unintended real business side effects. Use test data, rollbackable operations, or dedicated health endpoints built for this purpose. If a probe generates transactions, track IDs for reconciliation and cleanup.

## 6. Hysteresis: Preventing Rapid Back-and-Forth Switching

Right after a dependency recovers, metrics can hover near thresholds. If the system exits degraded mode on a single passing sample and re-enters on a single failing sample, state flaps. Users experience features flickering on and off, dependencies receive erratic load, and backlogs fail to stabilize.

Hysteresis uses distinct entry and exit conditions or requires sustained stability over time:

- Entry threshold for degraded mode can be sensitive to protect the system when errors rise.
- Exit threshold can be stricter, requiring lower error rates or better latencies.
- Exit conditions can require at least N consecutive passing probes or a passing rate over a sliding window.
- After a failed recovery attempt, back off longer before trying again.
- Jitter can stagger probe timing across instances.

Illustrative example: enter degraded when error rate exceeds 5% over a 1-minute window; begin recovery checks only when error rate stays under 1% continuously for 5 minutes and p95 sits below target. These numbers are hypothetical to illustrate hysteresis; actual values must fit SLOs, traffic, and dependency capabilities.

Hysteresis must not introduce arbitrary delays. If the exit window is too long, users remain stuck in degraded features even after the system stabilizes. Measure the trade-off between flapping risk and recovery time.

## 7. Recovering Data and Pending Work Before Exiting

Some degraded modes defer work or use substitute data. Before returning to normal, the system must reconcile the gap.

Examples:

- Accumulated notification queues must drain at a rate that does not overload providers.
- Caches that served stale data must refresh or invalidate to the latest revision.
- Accepted yet unconfirmed transactions need status lookups and reconciliation.
- Paused write features must inspect pending requests and exclusive write locks.
- Paused workers must resume from checkpoints without duplicate processing.
- Read replicas must catch up to primary before shifting read traffic.

Do not exit degraded mode solely because the dependency looks healthy if remaining backlog would corrupt data or overload systems. Define clear conditions for backlog, queue age, replication lag, and reconciliation before fully reopening features.

### Bounded Backlog Processing

When queues build up during degradation, unleashing all consumers can overload downstream. Ramp concurrency in steps, track message age and processing errors, bound retries, and route poison messages to dead-letter queues per policy. Complete `RESTORING` only once backlog and message age meet criteria, or once remaining work is safely handed off.

### Refreshing Caches and Temporary Data

If degraded mode served stale caches, determine which entries can keep serving, which must refresh, and which must be evicted. Use generations/versions to stop stale data from overwriting fresh writes after invalidation. If revision cannot be verified, never base critical transactions on that entry.

## 8. Restoring Traffic in Steps

A dependency may have just recovered yet lack capacity for full traffic. Jumping instantly from 0% to 100% can create a surge that breaks it again.

One implementation ramps traffic conditionally:

1. Run probes and a small batch of test requests.
2. Open a limited traffic percentage or subset of instances/tenants.
3. Monitor error rates, latency, pools, queues, and dependency load over a defined window.
4. If metrics pass, advance to the next traffic step.
5. If degradation signs appear, stop ramping and fall back to safe mode.
6. Mark `NORMAL` only once all recovery criteria and business flows pass.

Step sizes and durations must reflect real capacity. If using canaries or traffic shifting, ensure per-group observability to isolate errors in reopened traffic from still-degraded traffic.

## 9. State Scope Across Multiple Instances

In multi-instance systems, degraded state can be managed locally or coordinated service-wide. Each approach behaves differently:

- **Local:** each instance evaluates dependencies and transitions independently. One instance may exit before others. Ensure this neither pushes total load past capacity nor creates inconsistent business behavior.
- **Shared:** state is stored in a control plane or shared store. Test availability, state propagation lag, update permissions, and control-plane outage handling.
- **Hybrid:** instances protect themselves locally while receiving shared policies or epochs to coordinate reopening features.

Questions to test:

- Do all instances share the same policy version and thresholds?
- Do newly booted instances learn the current degraded state?
- Can duplicate or out-of-order recovery events trigger faulty transitions?
- If an instance loses connection to the control plane, does it stay safe or exit prematurely?
- Does fencing/epoch prevent stale instances from overwriting newer state?
- When only one region recovers, is traffic routed by region and capacity?

Never assume one instance's state represents the entire service. Reports must log state per instance or group along with convergence time.

## 10. Testing Self-Terminating Degraded Mode

A test must prove all three phases: entering degraded on time, operating safely during the fault, and exiting automatically after genuine recovery.

### Preparation

1. Select business flows and define normal behavior, degraded behavior, and permitted bounds.
2. Identify triggering dependencies and recovery signals.
3. Define hard gates, stability windows, capacity gates, and degraded re-entry rules.
4. Record config revision, app version, data, workload, and SLI/SLO thresholds.
5. Prepare safe probes, reconciliation data, and stop conditions.

### Execution

1. Run service in `NORMAL` and record baseline.
2. Inject controlled dependency faults or overload.
3. Verify service transitions to `DEGRADED` at threshold; remaining functions work accurately.
4. Restore dependency while keeping some conditions unmet in the test environment to verify it does not exit early.
5. Allow probes and recovery metrics to pass sequentially; verify transition to `RECOVERY_CHECK` occurs only after hard gates are ready.
6. Inject a failing probe or latency breach during the stability window; verify the system reverts to `DEGRADED` without reopening full traffic.
7. Allow continuous passing probes per policy; verify `RESTORING` refreshes data, drains backlogs, or executes required steps.
8. Verify traffic ramps per plan and end-to-end business flows operate accurately.
9. Confirm `NORMAL` state is recorded automatically once all criteria pass.
10. Observe an additional post-recovery window to catch flapping or recurring errors.

### Verifying Conditional Exit

Do not check only "did the final state end up `NORMAL`?" Prove:

- All hard gates passed before exit began.
- Stability window and minimum sample counts were met.
- No mandatory probes or SLIs were skipped.
- Backlogs, caches, and temporary data were processed per criteria.
- Traffic reopened within defined limits.
- Zero immediate errors or flapping occurred after switching to `NORMAL`.
- When recovery conditions dropped mid-way, the system reverted to a safe state.

## 11. Scenario Matrix to Test

| Scenario | How to induce | Expected outcome |
|---|---|---|
| Stable dependency recovery | Restore endpoint and sustain healthy SLIs | Degraded exits automatically after probes and stability window pass |
| Single successful probe | Let one probe pass, then fail the dependency again | Does not exit degraded from one sample |
| Healthy health endpoint while real ops fail | Health returns success, representative query/op fails | Hard gate unmet; stays degraded |
| Latency oscillating near threshold | Vary latency around exit threshold | Hysteresis prevents flapping |
| Healthy dependency with large backlog | Restore broker while keeping queue backlog high | Does not open full traffic or consumers yet |
| Stale cache remaining | Restore cache snapshot behind source revision | Refreshes/verifies before ending degraded mode |
| One instance misses recovery event | Drop recovery config/event on one instance | Does not declare whole service `NORMAL`; detects divergent instance |
| Control plane disconnected | Sever instance connection to shared state store | Instance retains safe policy as designed |
| Reconnect overload | Have many clients reconnect simultaneously | Traffic ramps within bounds; does not re-trigger faults |
| Recover then re-fail | Let SLIs pass, then inject fault right after entering `NORMAL` | Automatically re-enters `DEGRADED` at entry threshold |
| Unreconciled background tasks | Keep some messages/transactions unknown | Does not finish `RESTORING` until safely resolved |
| Degradation exceeds max duration | Hold fault past degraded-mode maximum duration | Alerts/escalates per policy rather than staying silent forever |

## 12. Measuring Recovery Timing and Quality

Record milestones:

- `t_degraded`: when the service enters degraded mode.
- `t_dependency_ready`: when the dependency meets readiness for needed functions.
- `t_recovery_check`: when recovery verification starts.
- `t_stability_met`: when the stability window and minimum samples pass.
- `t_restoring`: when data/feature restoration starts.
- `t_normal`: when the service transitions back to `NORMAL`.
- `t_service_slo`: when end-to-end SLIs/SLOs return within thresholds.

Intervals to measure:

- Dependency recovery time = `t_dependency_ready` - `t_degraded`.
- Stability confirmation wait = `t_stability_met` - `t_dependency_ready`.
- Restore duration = `t_normal` - `t_restoring`.
- Time spent in degraded mode = `t_normal` - `t_degraded`.
- Time to SLO recovery = `t_service_slo` - `t_degraded`.

Never assume `t_normal` always equals `t_service_slo`. A service may transition too early and still take extra time for backlogs or latency to normalize. If so, exit criteria do not accurately reflect serving health. Define upfront whether `NORMAL` requires SLIs to pass immediately or includes a post-transition verification step.

For durations and windows, synchronize clocks across components; measure intra-process durations with monotonic clocks. Document timestamp sources, clock skew, and telemetry gaps.

## 13. Observability and Evidence

A report must demonstrate why degraded mode started, why it was allowed to exit, and that features truly recovered:

- Current state, transition history, and policy/config version.
- Reason for entering `DEGRADED` and which features were restricted.
- Probe results, hard gates, stability window, sample counts, and exit thresholds.
- Error rates, p95/p99 latency, throughput, and per-flow SLIs.
- Dependency status, connection pools, circuit breakers, and capacity.
- Queue backlog, queue age, retries, dead-letters, and replication lag.
- Cache generation/version, refreshed or evicted entry counts.
- Unknown-outcome transaction counts and reconciliation results.
- Traffic ramp percentages, step timestamps, and canary outcomes.
- Time of `NORMAL` transition and time end-to-end SLIs returned within thresholds.

Metrics can include `degraded_mode_state`, `degraded_mode_transitions_total`, `recovery_probe_success_total`, `recovery_check_duration`, `degraded_duration`, `restore_backlog`, and `traffic_ramp_percent`. Labels should use bounded sets like `service`, `mode`, `dependency`, and `result`; never use request IDs or user IDs as metric labels.

Logs and traces should correlate via Run ID/Experiment ID, instance, config revision, and timestamp. Do not store only final state; capture full transition history to catch early exits, flapping, or non-converging instances.

## 14. Common Mistakes

- Exiting degraded mode right after one successful health check.
- Using probes unrepresentative of the operations users need.
- Confusing a healthy dependency with one holding sufficient capacity.
- Lacking a stability window or hysteresis, causing state flapping.
- Opening 100% traffic immediately when a dependency recovers.
- Ignoring backlogs, stale caches, unknown transactions, or unprocessed messages.
- Allowing one instance to exit degraded while other instances remain unready.
- Letting stale or duplicate recovery events overwrite current state.
- Setting no maximum duration in degraded mode or failing to alert when exceeded.
- Measuring only `t_dependency_ready` without measuring when service SLOs recover.
- Treating a state transition to `NORMAL` as proof features work normally.

## 15. Checklist for Verifying Self-Terminating Degraded Mode

- [ ] Degraded entry criteria and restricted feature scope clearly defined.
- [ ] Hard gates, stability signals, and capacity gates defined upfront.
- [ ] Probes represent the exact operations and permissions the app needs.
- [ ] A single passing probe does not trigger early exit when policy requires stability.
- [ ] Hysteresis and stability windows prevent flapping.
- [ ] Caches, backlogs, transactions, and temporary data handled before full reopening.
- [ ] Traffic restored in steps with stop and rollback conditions.
- [ ] Multi-instance convergence verified or divergent instances detected.
- [ ] When dependencies fail again during recovery, the system reverts to degraded safely.
- [ ] Degraded mode has a maximum duration and alerts/escalates if exceeded.
- [ ] Times for dependency ready, recovery check, `NORMAL`, and SLO recovered measured separately.
- [ ] Evidence covers policy version, state transitions, probes, SLIs, and data reconciliation.

Degraded mode should only self-terminate once dependencies are ready for actual operations, metrics stay stable long enough, capacity handles expected load, and backlogged data or tasks have been safely processed. Testing the full transition from `DEGRADED` through `RECOVERY_CHECK` and `RESTORING` back to `NORMAL` proves the system neither lingers in degradation needlessly nor reopens prematurely before recovery is durable.
