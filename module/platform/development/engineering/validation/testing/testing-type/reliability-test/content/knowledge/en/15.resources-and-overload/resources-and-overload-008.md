# Load Shedding and Measuring Time to Return to Steady State

After an overload event, a system may start returning successful requests yet remain unrecovered. Queues still carry backlog, connection pools stay busy, caches remain cold, retries keep pounding dependencies, and autoscalers may still be provisioning instances. Opening full traffic as soon as a few requests succeed can bring new work faster than the backlog can drain. The system saturates again and triggers a second overload wave.

Controlled load shedding preserves remaining capacity while an incident unfolds. Recovery requires easing pressure, draining backlogs, warming necessary components, and stepping traffic up under observation. The first successful request is not when the system has returned to steady state. Steady state must be confirmed through measurable conditions over a sufficiently long window.

This lesson explains how to design load shedding and measure recovery time after overload. Topics include load shedding, admission control, retry control, backlog drain, warm-up, gradual ramp-up, hysteresis, steady-state criteria, RTO/SLOs, and test scenarios. The focus is restoring service capacity without triggering a second overload wave.

## 1. Overload, Load Shedding, and Recovery

Overload occurs when incoming work or processing cost exceeds the safe capacity of one or more components. Signs include rising latency, accumulating queues, exhausted connection pools, saturated CPU or memory, growing retries, and error rates exceeding targets.

Load shedding is the set of actions that cap or drop work to stop conditions from worsening. Recovery is the process of restoring the service's ability to handle expected workloads, clearing backlogged work, and confirming SLIs return to target ranges.

| Phase | Objective | Typical actions |
|---|---|---|
| Normal | Serve load within defined headroom | Monitor baselines and capacity |
| Overload | Prevent resource exhaustion and protect critical flows | Admission control, load shedding, concurrency limits |
| Post-shed stabilization | Stop backlog growth and ease pressure | Lower producer rates, control retries, enforce quotas |
| Backlog drain | Complete remaining valid work | Allocate capacity between legacy queue and new traffic |
| Warm-up | Restore caches, pools, and dependencies | Quota-limited cache warm-up, verify readiness |
| Ramp-up | Step up new traffic incrementally | Canary traffic, gated concurrency increases |
| Steady state | Prove the system is stable again | Measure SLIs, backlogs, and resources over consecutive windows |

Do not collapse these phases into a single "healthy" state. For example, a service may pass health checks while queue age keeps climbing or a retry storm persists. Each phase needs entry criteria, exit criteria, and a responsible owner or mechanism.

## 2. What Does Returning to Steady State Mean?

Steady state is a state in which the system handles representative workload without accumulating resource pressure or degrading quality. Metrics need not remain strictly constant; they may fluctuate within normal ranges matching traffic cycles.

Steady-state criteria should evaluate at least:

- Request success rate and error rate within SLO.
- p95/p99 latency within defined limits.
- Ingress and completion rates balanced for current load.
- Queue depth and oldest message age showing no upward trend.
- Retry rate back to baseline or acceptable bounds.
- Headroom available in CPU, memory, connection pools, disk, and worker concurrency.
- Healthy dependencies and replication lag within limits.
- No critical transactions or jobs stuck in overdue unknown/pending states.

A single metric is insufficient. Low CPU may simply mean the service is rejecting nearly all requests; a low error rate may occur because traffic is blocked from reaching the system. Interpret metrics alongside offered load, achieved load, and work outcomes.

### 2.1. Distinguishing Functional Recovery from Full Recovery

Multiple milestones can be defined:

- **Service restored:** core functional flows resume serving per selected SLIs.
- **Backlog recovered:** queued work is processed or brought back within normal bounds.
- **Resource recovered:** resources and pools return to stable operating ranges.
- **Full recovery:** SLIs/SLOs, backlogs, data, and dependencies all meet criteria across a post-check verification window.

RTO must state explicitly which milestone is reported. Never report a single recovery time without stating which functions recovered and whether backlogs or pending transactions remain.

## 3. Identifying Overload and Pinpointing Bottlenecks

Before shedding load, locate where pressure is concentrated. Throttling the wrong component can lower throughput without fixing the root cause.

| Signal | What it may indicate | Next check |
|---|---|---|
| Sustained high CPU | Compute saturation or wasteful retries | CPU/request, threads, GC, locks, retries |
| Rising memory or RSS | Growing queues, caches, objects, or buffers | Heap, cache keys, in-flight items, OOM |
| Rising connection pool waits | Dependency falling behind or undersized pool | DB latency, active/idle connections, lock waits |
| Rising queue depth and oldest age | Producers outpacing consumers or stuck messages | Ingress/completion, partition lag, retries |
| Rising p95/p99 | Subset of slow requests or resource waits | Routes, dependencies, pool waits, sample counts |
| Rising 429/503 | Admission control rejecting work | Offered load, retry behavior, error codes |
| Rising retry rate | Callers or services retrying aggressively | Retry budgets, backoff, underlying error |
| Rising disk/I/O | Logs, spools, or temp data accumulating | Log rate, retention, file counts, I/O wait |

Distinguish overload driven by new traffic from overload driven by retries. If 100 logical requests generate 500 attempts across layered retries, cutting base traffic slightly may not suffice. Measure logical operations and attempts separately.

## 4. Controlled Load Shedding

The first goal is bringing the system back into a region where completion rate keeps up with admitted work. Coordinated measures include:

1. Lowering arrival rate from producers or callers.
2. Capping concurrency at gateways and per dependency.
3. Failing fast on requests that cannot finish within deadlines.
4. Pausing or slowing best-effort and batch jobs.
5. Curbing retries and applying jittered backoff.
6. Reserving capacity for critical operations.
7. Bounding queues by item count, bytes, and age.

Never raise concurrency unconditionally to drain backlogs. If the database or dependency is the bottleneck, adding workers increases contention and lowers completion rate.

### 4.1. Priority-Based Load Shedding

Classify work before overload strikes:

| Group | Examples | Policy during overload |
|---|---|---|
| Critical | Transaction persistence or core state updates | Reserve capacity and enforce strict bounds |
| Important | Status lookups, supporting operations | Reduce concurrency or return retry guidance |
| Best effort | Recommendations, asynchronous analytics | Defer or reject controlledly |
| Batch/background | Exports, aggregations, reindexing | Pause, reschedule, or defer |

Never drop work already confirmed as accepted if the contract requires processing. For asynchronous jobs, persist durably before returning a job ID. Rejected work must return explicit error codes and caller guidance; deferred work must have queryable status.

### 4.2. Admission Control and Deadlines

If expected wait plus processing time exceeds the deadline, rejecting early is better than accepting only to time out. Admission control should factor in queue age, concurrency, pool waits, dependency latency, and priority.

When load drops, do not immediately lift admission caps. Keep limits active during drain and relax them only via measured gates.

## 5. Controlling Retries to Avoid Self-Inflicted Overload

After overload, many callers may hit timeouts or 503s almost simultaneously. If all retry after a fixed interval, the system gets hit with a fresh burst right as recovery starts.

Callers and services must:

- Classify retryable vs. non-retryable errors.
- Honor `Retry-After` when provided.
- Use bounded exponential backoff with jitter.
- Enforce retry budgets per operation or dependency.
- Keep idempotency keys consistent for the same logical operation.
- Never retry past the overall deadline.
- Avoid stacked retries across client, SDK, proxy, and service layers.

For operations with side effects, a timeout does not prove the transaction failed. Callers must use idempotency keys or look up operation IDs before initiating new operations.

### 5.1. Retry Storms After Dependency Recovery

A dependency may just recover and immediately receive thousands of queued retries. Use retry budgets, token buckets, concurrency caps, and gradual release to smooth retry inflow.

Do not release the entire retry queue at once. Prioritize operations still within deadline and carrying business value; expired attempts should be dropped or routed to dedicated handling per contract.

### 5.2. Hysteresis for Retries and Admission

Hysteresis uses separate thresholds or durations for entering shedding and returning to normal to stop rapid toggling. For example, loosen admission only after latency and queue age stay below recovery thresholds across multiple windows—not immediately when one metric sample dips.

## 6. Separating New Traffic from Existing Backlogs

Post-overload, the system faces two work streams:

- Fresh traffic arriving from callers.
- Legacy backlog waiting from earlier.

If both compete unmanaged for capacity, new traffic can occupy all workers so backlog never drains; or backlog can occupy all workers and starve critical new requests.

Capacity can be allocated by quota or scheduler:

- A share reserved for critical new traffic.
- A share dedicated to time-bounded backlog.
- Headroom reserved for valid retries and recovery tasks.

Exact splits depend on SLOs and business needs. What matters is measuring completion separately per stream and preventing starvation.

### 6.1. Prioritizing by Age and Deadline

For queues, prioritize messages nearing deadlines or waiting longest while preventing fresh messages from perpetually cutting ahead. Jobs whose deadlines already passed can move to expired/dead-letter handling per policy instead of wasting capacity.

### 6.2. Limiting Prefetch

Excessive consumer prefetch holds work in memory and hinders fair distribution. Post-overload, lower prefetch or pull only when workers have slots to bound in-flight work. Track both broker backlog and delivered-but-unacknowledged messages.

## 7. Estimating Backlog Drain Time

Given initial backlog \(Q_0\), valid completion rate \(\mu\), and new work arrival rate \(\lambda\), when \(\mu > \lambda\), the net backlog drain rate is:

\[
\text{Drain rate} = \mu - \lambda
\]

Theoretical drain time:

\[
T_{\text{drain}} = \frac{Q_0}{\mu - \lambda}
\]

For example, a queue holds 24,000 messages, consumers complete 180 messages/second, and producers still send 100 messages/second. Net drain rate is 80 messages/second, giving a theoretical drain time of:

\[
\frac{24,000}{180-100}=300\text{ seconds}
\]

This is an estimate, not a guarantee. Actual drain can be slower due to retries, poison messages, partition skew, batch sizes, downstream throttling, or fluctuating capacity.

If \(\mu \leq \lambda\), backlog cannot shrink under current conditions. Cut arrival rate, safely increase capacity, or expire stale work per policy.

### 7.1. Calculating Drain by Class

If separate queues exist for critical and best-effort work, compute arrivals and completions individually. Total queue shrinkage does not guarantee the critical queue was processed. Measure oldest age, deadlines, and completion rates per priority.

### 7.2. Forecasting with Live Data

Compute drain rates across multiple windows and record sampling intervals. If completion rate rises while backlog is large then drops as the queue shrinks, linear extrapolation from one window can mislead. Update forecasts as fresh observations arrive.

## 8. Recovering Capacity Before Raising New Load

Several components need time to return to full readiness:

- Caches need to load hot working sets and refresh stale data.
- Connection pools need to open connections and pass health checks.
- JVMs need JIT warm-up and stabilized garbage collection.
- Autoscalers need instance provisioning, image pulls, and readiness.
- Replicas need to catch up on replication lag.
- Consumers need partition assignments and checkpoint restoration.
- Rate limiters, circuit breakers, and adaptive concurrency controls need controlled state transitions.

Do not send full traffic to new instances simply because their processes started. Readiness should reflect critical-path readiness. Warm-up must be bounded so cache priming or connection opening itself does not overload dependencies.

### 8.1. Controlled Warm-Up

Use small request slices or quota-limited warm-up jobs. Target representative keys or routes; avoid full dataset scans that create massive bursts. Monitor cache hit ratio, backend QPS, pool usage, and latency during warm-up.

### 8.2. Autoscaling Does Not Replace Admission Control

Scale-out takes time. While new instances boot, admission control must keep capping load. Once instances become ready, do not push traffic above verified aggregate capacity.

### 8.3. Pragmatic Capacity Assessment

Do not treat low CPU as proof of spare capacity. The bottleneck may be databases, networks, locks, disks, or dependencies. Measure achieved throughput and latency across stepped loads to establish safe capacity.

## 9. Step-by-Step Ramp-Up After Overload

Ramp-up gradually increases traffic or concurrency in small increments once recovery conditions hold. An illustrative workflow:

1. Hold protective admission limits while draining backlogs.
2. Confirm dependencies, pools, and instances are ready.
3. Admit a small slice of new traffic.
4. Observe latency, error rate, queue growth, and resources across a window.
5. If all gates pass, step up by one planned increment.
6. If bad signals appear, halt increases or roll back to the previous step.
7. Repeat until reaching target workload.

~~~mermaid
flowchart TD
    A[Shed load and cap intake] --> B[Stabilize dependencies]
    B --> C[Drain backlog per quota]
    C --> D[Warm up and verify capacity]
    D --> E[Admit slice of new traffic]
    E --> F{SLIs, queues, and resources stable?}
    F -->|Yes| G[Step up traffic gradually]
    G --> H{Target workload reached?}
    H -->|No| E
    H -->|Yes| I[Monitor steady state]
    F -->|No| J[Halt ramp-up or shed load]
    J --> C
~~~

No single ramp-up ratio fits every system. Choose step sizes and observation durations based on dependency responsiveness, backlog size, and SLOs. Larger steps reach target load faster at higher risk of creating spikes.

### 9.1. Canary Traffic

Canaries route a small request percentage or tenant cohort onto newly recovered capacity. Compare canary SLIs against stably serving baselines. If divergence crosses thresholds, halt expansion.

Canaries are meaningful only if traffic reflects real workloads and blast radius is bounded. Do not test only lightweight requests and conclude the whole system is ready for heavy ones.

### 9.2. Controlled Concurrency Escalation

Step up worker or connection counts gradually. Track throughput, queue age, lock waits, and downstream latency. If throughput stops growing while latency and resource usage rise, you passed effective capacity; dial concurrency back to the better level.

## 10. Defining Recovery Gates

A gate is a required condition before advancing to the next stage. Combine multiple signal groups:

| Group | Example gates |
|---|---|
| SLIs | Success rate, error rate, and p95/p99 within targets |
| Queues | No unexpected positive net growth; oldest age falling or within bounds |
| Retries | Retry rate and attempts/operation back in acceptable range |
| Dependencies | Latency, error rate, and pool waits stabilized |
| Resources | CPU, memory, disk, connections, and workers retain headroom |
| Data | Replication lag, pending transactions, and consistency meet requirements |
| Telemetry | Metrics/logs/traces complete and updating promptly |

Gates require sustained compliance. One clean window means little if the next degrades. Require multiple consecutive passing windows or a minimum stability period matched to traffic cycles.

### 10.1. Hysteresis

Set distinct thresholds for entering shedding and recovering. For instance, engage shedding when queue age crosses a warning threshold; relax admission only when queue age stays below a lower recovery threshold for a defined period. This gap stops oscillation between overloaded and normal modes.

### 10.2. Never Let One Metric Decide Alone

Queues can shrink because producers were blocked rather than consumers succeeding. Error rates can look low because gateways rejected everything. Always pair metrics with offered load, achieved load, and completions.

## 11. Measuring Time to Return to Steady State

Define milestones before running tests:

| Milestone | Meaning |
|---|---|
| `T_impact` | Overload impact starts per defined criteria |
| `T_detect` | System detects pressure or SLI degradation |
| `T_shed` | Load-shedding actions take effect |
| `T_pressure` | Backlog growth rate and resource pressure are contained |
| `T_dependency` | Dependencies and pools return to serviceable state |
| `T_drain` | Backlog returns to normal threshold or remaining actionable items finish |
| `T_warm` | Warm-up and readiness complete |
| `T_first_success` | First successful request after failure window |
| `T_ramp_complete` | Traffic reaches target workload level |
| `T_steady` | All gates remain stable across the defined window |

Intervals that can be computed:

\[
T_{\text{stabilize}} = T_{\text{pressure}} - T_{\text{shed}}
\]

\[
T_{\text{drain}} = T_{\text{drain}} - T_{\text{pressure}}
\]

\[
T_{\text{return-to-steady}} = T_{\text{steady}} - T_{\text{impact}}
\]

Reports must clearly distinguish milestone names from interval formulas. If backlogs remain while core functions already meet SLOs, report service restored and backlog recovery separately. Never label `T_first_success` as return to steady state.

### 11.1. Steady-State Confirmation Window

Pre-define:

- Which SLIs and resource metrics must pass.
- Number of consecutive windows or total observation duration.
- Workload and operation mix to sustain.
- Allowable thresholds for queue growth and retries.
- Handling for natural batches or periodic cycles.

For example, require error rate and p95 within SLO across three consecutive windows, non-growing queue age, and remaining CPU headroom. Window counts and lengths must fit system dynamics rather than arbitrary rules of thumb.

## 12. Relating to RTO, SLOs, and Error Budgets

RTO targets recovery of a defined functional scope. If a service succeeds on some requests without yet hitting SLIs, draining backlogs, or reconciling critical pending transactions, state precisely which recovery scope was achieved.

Reports should separate:

- Time until core functions restore.
- Time until SLIs stabilize at target workload.
- Time to drain backlogs.
- Time to reconcile pending transactions/jobs.
- Time to restore capacity and redundancy.

Error budgets show how much failure allowance an event consumed. An overload may end yet leave high burn rates; account for degraded duration and rejected-request ratios per SLI definitions.

Never alter SLI definitions after testing to make numbers look better. If adding backlog or recovery SLIs, version the criteria and disclose it clearly in the report.

## 13. Observability During Recovery

Observe load sources, queued work, processing capacity, and user outcomes together.

### 13.1. Load and Admission

- Offered request rate and achieved request rate.
- Accepted, rejected, deferred, and shed counts.
- Breakdown by operation, tenant, and priority.
- Retry attempts and retry budget consumed.
- Current concurrency and enforced limits.

### 13.2. Queues and Work

- Queue depth and queue bytes.
- Oldest message age.
- Ingress, completion, and net drain rates.
- In-flight/prefetched counts.
- Retries, dead-letters, and expired jobs.
- Backlog per partition or priority.

### 13.3. SLIs and Resources

- Success/error/timeout rates.
- p50/p95/p99 latency.
- CPU, memory, GC, disk, I/O, and network.
- Connection pool active, idle, and wait times.
- Dependency latency/errors and replication lag.
- Cache hit ratio, warm-up progress, and evictions.

### 13.4. Timelines and Traces

Record timestamps for overload onset, load shedding taking effect, backlog halting growth, dependency stabilization, ramp-up start, and steady-state confirmation. Use experiment IDs and correlation IDs to link metrics, logs, traces, queue messages, and transactions.

Telemetry pipelines themselves can overload. Monitor dropped metrics/logs, collector lag, and data gaps. Never declare a system stable if critical metrics stopped updating.

## 14. Designing Recovery Tests After Overload

A scenario should define hypothesis, load profile, overload point, shedding actions, drain policy, ramp-up, and steady-state criteria.

| Scenario | How to apply pressure | What to verify during recovery |
|---|---|---|
| Burst traffic | Spike arrival rate then drop | Smooth admission, queue drain, and spike-free ramp-up |
| Sustained overload | Hold arrival rate above completion | Bounded backlog, shedding protects critical paths |
| Slow dependency | Raise latency or errors at DB/provider | Controlled retries, pools recover before ramp-up |
| Consumer pause | Pause workers then resume | Safe prefetch, concurrency, and backlog drain |
| Retry storm | Have callers retry together after timeouts | Backoff/jitter/budget spreads attempts |
| Cold start | Boot new instances while backlog exists | Quota-bounded warm-up, readiness, and capacity gates |
| Batch alongside new traffic | Re-enable batches during API recovery | Batches do not starve API capacity |
| Delayed autoscaling | Slow instance provisioning | Admission protects during scale-out |
| Oscillating recovery | Alternate dependency health | Hysteresis stops toggling between ramp-up and shedding |

### 14.1. Representative Workloads

Specify arrival rate, operation mix, payload sizes, tenant mix, concurrency, and deadlines. Keep partial new traffic flowing throughout drain to mirror reality. Stopping producers entirely produces drain numbers unrepresentative of production.

### 14.2. Safe Stop Thresholds

Before running, set watermarks for memory, disk, queue age, error rate, and dependencies. If breached, halt load generation and initiate load shedding. Never let tests run until the environment becomes uncontrollable.

### 14.3. Iterating on Ramp-Up Steps

Test different step sizes and observation windows. Identify which increments achieve strong throughput without destabilizing queue growth, latency, or retries. Document both successful ramp-ups and steps requiring rollbacks.

## 15. Example: Recovering an Order API After Database Overload

Suppose an API receives 150 requests/second. The database can stably process only 120 transactions/second under current configuration. A reporting batch raises database latency, causing API timeouts and caller retries. Total attempts climb to 260/second, while queues and connection pools accumulate.

### 15.1. Load Shedding

1. Limit concurrency calling the database.
2. Defer reporting batches and best-effort jobs.
3. Return `503` with retry guidance for requests that cannot be safely admitted.
4. Callers apply backoff, jitter, and consistent idempotency keys.
5. Preserve capacity for critical order creation and lookups.

Track offered load, achieved load, database pool wait, retry rate, and queue age. Advance to drain only when backlog stops growing unexpectedly and database latency falls.

### 15.2. Backlog Drain

Suppose 18,000 valid transactions sit in backlog. The database handles 130 transactions/second while fresh traffic takes 80 transactions/second. Remaining capacity for backlog is around 50 transactions/second, giving a theoretical drain time of 360 seconds.

If retries surge again or batches resume too soon, completion capacity for backlog drops and drain stretches out. Dedicated quotas allow legacy work and new traffic to progress concurrently.

### 15.3. Ramp-Up

Once pool wait, latency, and error rate stabilize, step up new traffic gradually. Hold each step long enough to inspect p95/p99, queue age, retries, and database headroom. If a gate fails, halt expansion and revert to the prior step.

### 15.4. Confirming Steady State

Declare full recovery only when:

- The API meets SLOs at target workload.
- Database latency and pool wait stabilize.
- Backlog returns to normal bounds with oldest age inside SLA.
- Retry rate returns to baseline.
- Batches reopen strictly under quotas.
- No overdue pending/unknown transactions remain.
- Capacity retains headroom for expected bursts.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Opening full traffic on first successful request | Triggers a second overload wave | Ramp up via gates and stability windows |
| Lifting admission limits right as dependency recovers | Backlog and new traffic fight for capacity | Keep quotas active during drain |
| Flushing all retries simultaneously | Retry storm | Use backoff, jitter, retry budgets, and gradual release |
| Watching only queue depth | Misses whether backlog drains or old items are stuck | Track oldest age and net drain rate |
| Adding workers without checking downstream | Overloads databases or dependencies further | Measure end-to-end capacity |
| Restarting batches as soon as the API recovers | Batches consume all headroom | Re-enable batches under separate quotas |
| Measuring only first success | Misses unstabilized SLIs and backlogs | Measure `T_steady` and partial milestones |
| Warming up with huge bursts | Overloads caches/dependencies during recovery | Use bounded warm-up |
| Omitting hysteresis | System oscillates between shedding and ramp-up | Use separate entry/exit thresholds |
| Not reconciling pending jobs | Work gets forgotten after service looks healthy | Reconcile before concluding |

## 17. Pre-Conclusion Checklist

- [ ] Identified bottlenecks and overload root causes.
- [ ] Offered load, achieved load, and retry attempts measured separately.
- [ ] Load shedding protects critical flows and enforces policies for best-effort work.
- [ ] Queues/buffers are bounded and backlogs are prioritized by priority/deadline.
- [ ] Retries enforce backoff, jitter, budgets, and idempotency.
- [ ] Admission control stays active during the drain phase.
- [ ] Completion rate exceeds newly admitted work rate when draining is required.
- [ ] Warm-up and autoscaling enforce quotas, readiness, and capacity gates.
- [ ] Ramp-up runs step by step with explicit halt/rollback criteria.
- [ ] Hysteresis prevents rapid state oscillation.
- [ ] SLIs, queue age, retries, and resource headroom stay stable across defined windows.
- [ ] Backlogs, pending transactions, and data are reconciled.
- [ ] RTO and intermediate recovery milestones are reported separately.
- [ ] Telemetry remains complete across the entire timeline.
- [ ] Workload evidence, dashboard queries, and test results are stored under experiment ID.

Load shedding is only the first step of recovery. Systems must contain retries and backlogs, restore dependencies, drain work under quotas, then step up new traffic incrementally. Time to return to steady state must be measured until SLIs, queues, retries, and resources hold inside target ranges across a defined window. This prevents reopening load prematurely, avoids secondary overload waves, and provides clear proof of post-incident resilience.
