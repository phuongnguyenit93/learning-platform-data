# Evaluating Ability to Return to Baseline After Load Reduction

## Objectives

A system may withstand a high-load burst yet fail to recover properly once load subsides. CPU may drop while queues still hold backlogs; latency of new requests may normalize while older tasks keep waiting; active connection counts may drop while pools retain broken connections; autoscalers may scale in too early or keep excess capacity idle too long. Reliability validation must therefore inspect both the response to rising load and the ability to return to a stable operating state once load decreases.

A baseline is a reference state measured under defined workload, configuration, and environmental conditions. When load drops, the goal is not forcing every metric back to a single exact number. Teams must verify that metrics return to expected bands corresponding to the new load level, no unintended residual effects linger, and the system can continue serving without carrying over backlogs, held resources, or latent degradation.

This lesson belongs to the **Long-Running Execution** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It explains how to construct comparable baselines, design load-reduction phases, measure stabilization times, recognize overshoot and hysteresis, inspect queue/resource cleanup, evaluate autoscaling, and define measurable pass/fail criteria. The objective is proving the system recovers cleanly after peak load or stress phases and is ready for the next operational cycle.

## 1. What Is a Baseline and Which State Should Be Compared?

A baseline is a reference set of values describing system behavior under defined conditions. It may include latency, throughput, error ratio, CPU, memory, connection pools, queue age, worker counts, replication lag, and business SLIs.

A baseline is not a single static figure valid across all load levels. CPU at 15% under 50 requests/second cannot be directly compared to CPU at 40% under 200 requests/second. When assessing return to baseline after load reduction, compare windows with equivalent conditions or normalize by workload.

### Distinguishing Three Reference Milestones

| Milestone | Meaning | Used for |
|---|---|---|
| Pre-load baseline | Steady state prior to load increase | Recording initial conditions |
| Peak/stress state | State during the high-load phase | Measuring saturation, queueing, and load impact |
| Post-reduction target | Expected state band after reducing load to target level | Evaluating recovery capability |

If post-reduction load is lower than pre-load baseline load, some metrics—such as throughput and CPU—will legitimately sit lower than baseline. If load returns to the exact initial profile, direct comparison is more straightforward. If load drops to zero, the target is a defined idle state rather than normal serving state.

### Baselines Require Context

Every baseline should include:
- Request rate, concurrency, and request mix.
- Payload sizes and operation cost distribution.
- Tenant counts, key cardinality, and skew.
- Build, configuration, topology, and resource limits.
- Cache state, connection pool state, and dataset state.
- Dependency health and background load.
- Measurement duration, warm-up, and stability windows.
- Metric query versions, histograms, and aggregation methods.

If any major factor changes, document the change explicitly before concluding whether the system returned to baseline.

## 2. Why Verify Behavior After Load Reduction?

High load can leave residual effects after the load source subsides. These residuals do not always show up on high-level aggregate dashboards.

Examples:
- New requests exhibit normal latency while queues still hold tasks from the peak.
- CPU drops while garbage collection still runs heavily due to allocation backlogs.
- Active connections drop while pending acquisitions remain elevated.
- Worker counts return to baseline settings while consumers have not reclaimed enough partitions.
- The autoscaler scales in before backlogs finish draining.
- Caches retain temporary data, keeping memory higher than expected.
- A circuit breaker just closed and retry bursts overload the dependency again.
- Disk usage remains high due to uncleaned temporary files or dumps.
- Some instances recovered while others remain degraded.

Post-load recovery evaluation catches issues in resource lifecycles, queue management, autoscaling, caching, retries, and dependency states that measurements during the peak phase miss.

## 3. Designing Test Phases

A test can be structured into the following phases:

~~~text
Prepare environment and record baseline
              |
              v
Warm up to steady state
              |
              v
Baseline load / baseline window
              |
              v
Ramp up or stress phase
              |
              v
Hold peak load long enough
              |
              v
Reduce load to target level
              |
              v
Observe settling, backlog, and resource release
              |
              v
Verify SLIs, dependencies, and data
              |
              v
Conclude, clean up, and report
~~~

Each phase requires timestamps, a workload profile, and transition conditions. Never apply one fixed duration across every system. Peak hold time must be long enough to trigger the states under test; post-reduction observation must last long enough for queues to drain, caches/GC to settle, and autoscalers to complete their designed behaviors.

### Recording Phase Markers

Use a Run ID or Experiment ID to mark:
- Baseline start/end.
- Peak start/end.
- Load reduction start/end.
- Queue drain start/end.
- Recovery candidate time.
- Stable recovery time.
- Cleanup completion.

Markers place metrics on a unified timeline and avoid confusing when load reduction was commanded with when the system actually received lower load.

## 4. Defining Target Workload After Load Reduction

Before running, specify the post-reduction target load. You cannot evaluate "return to baseline" without knowing what traffic level the system should return to.

The target workload should specify:
- Arrival rate or requests per second.
- Target concurrency.
- Request mix and proportion of expensive operations.
- Payload sizes and accessed data.
- Expected success, timeout, retry, and cancellation rates.
- Worker/consumer counts and background job schedules.
- Background traffic from other systems.
- Shared dependency loads.

If the workload generator throttles traffic while another producer remains active, actual load may not return to target. Measure arrival rate at ingress or inside the service rather than trusting generator configs alone.

### Maintaining Comparability

Ideally, keep identical request mixes and datasets between the pre-load baseline and post-reduction window. When impossible, you can:
- Normalize latency/resources by throughput or operation class.
- Compare each route or workload class separately.
- Use a control run with the identical profile.
- Explicitly note factors that could not be held constant.

Never compare p99 across two windows with different request mixes without stratification. A small shift in heavy requests can swing percentiles significantly even when the service has no regression.

## 5. Selecting Metrics to Evaluate Return to Baseline

No single metric represents recovery. Track user outcomes, load, resources, and background states.

| Category | Suggested metrics | Question to answer |
|---|---|---|
| Traffic | Arrival rate, throughput, concurrency | Has actual load dropped to the target level? |
| Latency | p50, p95, p99, timeout duration | Have requests returned to expected latency bands? |
| Reliability | Success ratio, error ratio, retry rate | Has serving quality recovered? |
| Compute | CPU, memory, RSS, GC pauses, thread count | Have resources been released and stabilized? |
| Connections | Active/idle/pending, hold times | Are connections returned and does the pool have capacity? |
| Queues | Depth, oldest age, enqueue/dequeue rates | Is backlogged work being processed? |
| Dependencies | Latency, errors, saturation, replication lag | Have downstream components recovered and caught up? |
| Autoscaling | Desired/running/ready replicas | Has capacity returned to the target topology? |
| Storage | Disk, inodes, temp files, object counts | Have temporary resources been cleaned up? |
| Business | Journey success, unresolved transactions | Have business side effects completed and reconciled? |

### Measuring Metrics at Multiple Levels

- Service-wide to evaluate overall SLIs.
- Per-instance to spot individual nodes that failed to recover.
- Per-route/operation so aggregate metrics do not mask failures.
- Per-tenant or class when fairness matters.
- Per-dependency to locate lingering bottlenecks.

Looking only at cluster-wide averages can let healthy nodes mask a single instance suffering from a memory leak or private queue backlog.

## 6. Defining Baseline Bands Instead of Single Absolute Points

Operational metrics always carry noise. CPU, latency, and queues fluctuate with timing, schedulers, caches, and background traffic. Therefore, define reference bands across multiple steady windows rather than one snapshot.

A straightforward approach computes medians and percentiles over baseline windows. For nearly steady metrics, use medians with percentile bands; for seasonal or trending metrics, analyze against matching time windows.

Examples:
- p95 latency reference band of 180–240 ms.
- Active database connections typically 12–20.
- Queue oldest age typically below 2 seconds.
- CPU fluctuating within 25–38% at target workload.

These ranges are purely illustrative. Real thresholds must come from system data and SLOs. Never apply a universal percentage margin across every metric.

### Using Multiple Baseline Windows

Capture multiple steady windows at different times to understand normal variance. If baselines shift by hour of day, day of week, or batch schedule, choose matching comparison windows.

Document:
- Window counts and durations.
- Medians, percentiles, and dispersion.
- Load levels and topology per window.
- Which metrics exhibit trends or seasonality.
- Evaluation thresholds and selection rationale.

## 7. Measuring Time to Baseline and Stabilization Time

The moment workload drops is not when recovery finishes. Systems need time to release resources, drain backlogs, and stabilize metrics.

Define:

- **Load reduction time:** when actual incoming load begins decreasing.
- **Recovery start:** when metrics begin moving toward target bands.
- **Baseline re-entry time:** when key metrics re-enter reference bands.
- **Stable recovery time:** when mandatory metrics remain continuously inside target bands long enough.
- **Backlog clearance time:** when peak-phase backlogs finish draining or fall within acceptable bounds.

### Recovery Time Formula

If \(t_r\) is when load reduction begins and \(t_s\) is when the system meets stability criteria:

\[
T_{\mathrm{recovery}} = t_s - t_r
\]

Define \(t_s\) precisely. For example, all mandatory SLIs and resource metrics stay within target bands continuously for 10 minutes, with no overdue backlogs and no ongoing retry bursts.

Never pick a single metric like CPU as the sole recovery criterion if users still face timeouts or tasks remain incomplete.

### Settling Window

A settling window is the duration the system must sustain passing state before being recognized as stable. Window length depends on processing cycles, metric granularity, and dependency lag. Too short a window accepts transient threshold crossings; too long a window inflates measured recovery time unnecessarily.

## 8. Analyzing Overshoot, Undershoot, and Oscillation

After load drops, metrics may swing past target levels before settling.

- **Overshoot:** metrics push too far in an adverse direction, e.g., queue depth keeps climbing despite falling arrival rates.
- **Undershoot:** the system drops capacity or throughput below required levels, e.g., the autoscaler scales in too aggressively.
- **Oscillation:** metrics swing back and forth around thresholds, e.g., an autoscaler repeatedly scaling out and in.
- **Flapping:** readiness states, circuit breakers, or replicas flip continuously between two states.

### Example

After peak load, arrival rate drops back to 100 requests/second. The autoscaler begins scaling in before queues finish draining. Worker counts drop, completion rate falls below enqueue rate, and oldest message age keeps rising. CPU drops while task completion times deteriorate. Looking solely at CPU could mislead teams into declaring recovery while backlogs still accumulate.

### Examine Both Magnitude and Duration

Recovery evaluations should record:
- Maximum deviation from the baseline band.
- Total duration metrics remain outside the band.
- Number of threshold breaches.
- Number of state flips.
- Extent of SLI impact.
- Speed of return to reference bands.

A brief spike may be acceptable if it causes no SLO breach; a minor yet prolonged deviation can be more severe.

## 9. Checking Backlogs and Queues After Load Reduction

Queues are among the most common sources of misleading recovery assessments. When producers slow down, queue depth may fall slowly or keep rising if consumers remain degraded.

Monitor:
- Queue depth.
- Oldest message age.
- Enqueue rate and completion rate.
- In-flight messages.
- Retries and redeliveries.
- Dead-letter queues.
- Consumer lag and partition assignments.
- Task deadlines and expired task counts.

### Drain Conditions

When completion rate exceeds enqueue rate, backlogs can shrink. However, queue depth reaching zero is not always required when the system serves continuous background traffic.

Criteria may specify:
- Peak-phase backlog has been processed.
- Oldest age returned within SLO thresholds.
- Completion rate stabilized.
- No un-acked messages or unclassified dead-letter items remain.
- Expired tasks are handled per policy.
- No duplicate side effects occurred.

### Do Not Drain by Scaling Workers Unbounded

Increasing concurrency too aggressively can convert a backlog into an overload on downstream databases or APIs. Drain incrementally, monitor dependency latency and saturation, and enforce concurrency caps. For partitioned queues, check for skew; a single stalled partition may not stand out in aggregate depth.

## 10. Checking Resource Release After Peak Load

High load causes pools and runtimes to expand resource usage. Once load subsides, some resources remain retained for reuse while others must be released.

### Memory and Garbage Collection

Monitor:
- Post-GC heap used.
- Retained objects and object counts by class.
- RSS/native memory.
- Allocation rate and promotion rate.
- GC frequency and pause duration.
- Cache size and evictions.
- Buffer pool in-use/idle counts.

Do not require RSS or committed heap to return to exact pre-test values. Runtimes may hold allocated regions for reuse. Verify that retained memory does not grow across cycles, caches stay within limits, and memory headroom suffices for target workloads.

### Connections and Threads

- Active connections drop back to expected bands.
- Pending acquisitions stop rising persistently.
- Connection hold times return to normal.
- Idle pools remain within configured limits.
- Thread counts reach a plateau.
- No stuck threads or tasks remain.
- Executors and workers do not grow uncontrollably.

Pools keeping idle connections can be proper behavior. Signals needing investigation include unowned active connections, abnormal connection ages, pending waiters, or threads retaining resources after tasks end.

### Files, Sockets, and Temporary Resources

Inspect file descriptors, sockets, temporary files, dumps, volumes, and buffers. Test resources should be deleted only per inventory and after preserving required diagnostic evidence. Never wipe shared files or volumes just to force metrics back to baseline.

## 11. Checking Autoscaling and Capacity After Load Reduction

Autoscalers typically use CPU, request rate, queues, or custom metrics to drive scaling decisions. After load drops, controllers may scale in according to cooldown or stabilization windows.

Verify:
- Do desired replica counts converge toward target levels?
- Do Running and Ready replicas converge?
- Does scale-in wait until backlogs or in-flight tasks clear?
- Are minimum replicas or reserved capacity maintained?
- Does scale-in kill workers mid-task?
- Is there continuous scale-out/scale-in oscillation?
- Do node drains and pod terminations complete cleanly?

### Safe Scale-In

Scale-in should respect draining:
1. Stop dispatching new tasks to workers slated for removal.
2. Wait for running tasks to finish or hand off safely.
3. Confirm message ACKs or task statuses.
4. Remove the instance from routing endpoints.
5. Terminate the process after a graceful timeout.
6. Update capacity and monitor SLIs.

If an autoscaler relies solely on CPU, it may scale in while queue backlogs remain high yet CPU is low because consumers are blocked. Choose scaling metrics reflecting remaining work.

## 12. Distinguishing Resource Recovery from Service Recovery

A system's CPU and memory may return to reference bands while business service has not yet recovered.

Examples:
- CPU is normal yet payment transactions remain in unresolved states.
- Queue depth drops yet tasks already missed deadlines.
- Connection pools stabilize yet circuit breakers stay open.
- Readiness passes yet replicas have not synchronized data.
- Throughput normalizes yet duplicate rates rise.
- Error ratio drops because traffic is rejected upfront rather than processed properly.

Therefore, verify all of:
- Technical metrics.
- Request/operation SLIs.
- Background task completion.
- Data consistency and reconciliation.
- Dependency health.
- User journey success.
- Alert and telemetry freshness.

Never declare recovery from a single resource dashboard.

## 13. Designing a Post-Load Recovery Evaluation Scenario

A scenario must specify pre-load, peak load, post-reduction load, stability conditions, and stop conditions.

### Sample Scenario

**ID:** LONG-RUN-RECOVERY-01

**Objective:** verify the service returns to normal operating bands after reducing load from peak back to baseline workload.

**Preconditions:**
- Baseline measured under defined workload and topology.
- Dashboards available for latency, success ratio, resources, pools, and queues.
- Markers configured for load and reduction phases.
- Workload generator supports scheduled rate changes.
- Stop conditions and cleanup procedures defined.

**Execution:**
1. Start the service and complete warm-up.
2. Run baseline workload across a steady window.
3. Ramp load through predefined steps to peak target.
4. Hold peak long enough to stress resources and queues.
5. Reduce arrival rate to baseline target while keeping request mix equivalent.
6. Monitor latency, error ratio, in-flight counts, pools, queues, memory, and autoscaling.
7. Wait for backlog drain and resource release within deadlines.
8. Mark stable recovery once mandatory conditions stay inside target bands continuously long enough.
9. Run a short target-load cycle to confirm capacity readiness.
10. Reconcile tasks/transactions, remove faults, and clean up.

**Pass criteria:**
- Actual traffic hits target after reduction.
- Success ratio and latency return to SLOs.
- Resource metrics reach corresponding reference or desired bands.
- Queue age and backlogs fall within acceptable limits.
- No unowned active resources or cyclic leaks appear.
- Autoscaler converges and preserves sufficient Ready capacity.
- No retry storms, duplicate transactions, or unresolved tasks occur.
- Stable state holds through the entire settling window.

## 14. Setting Measurable Pass/Fail Criteria

Criteria should combine absolute bounds, baseline bands, and time.

| Category | Sample criteria | Evidence |
|---|---|---|
| Workload | Arrival rate and request mix hit targets | Generator and ingress metrics |
| Latency | p95/p99 fall within bands or SLOs | Histograms/query versions |
| Reliability | Success and timeout ratios meet targets | SLI dashboards |
| Queues | Oldest age and backlog stay within limits | Queue/consumer metrics |
| Memory | Post-GC heap stabilizes; retained memory does not grow per cycle | Heap metrics/profiles |
| Connections | Active/pending/hold times return to desired bands | Pool metrics |
| Compute | CPU, threads, and replicas stabilize | Runtime/orchestrator metrics |
| Dependencies | Errors, latency, and replication lag meet thresholds | Dependency telemetry |
| Autoscaling | Ready capacity converges without flapping | Desired/running/ready history |
| Correctness | No duplicate or unresolved transactions | Reconciliation/invariant checks |
| Recovery time | Stable recovery achieved within deadline | Timeline and phase markers |

### Two Threshold Tiers

- **Hard limit:** limits that must never be breached, such as memory or queue age risking safety.
- **Recovery target:** target bands to re-enter post-reduction, such as p99 and active connections.

A metric may briefly exceed baseline yet stay inside hard limits. Reports must distinguish SLO breaches, hard-limit breaches, and slow recovery.

### Never Choose Thresholds After Seeing Results

Set targets and settling windows prior to running to avoid tuning criteria to turn a failed run into a pass. If criteria must change, document rationale, version it, and rerun or analyze separately.

## 15. Stop Conditions and Handling Failed Recovery

Stop or throttle load when:
- CPU, memory, disk, connections, or queues hit safety limits.
- Error ratio or latency breaches stop conditions.
- Dependencies exhibit prolonged overload.
- Restart storms or autoscaling flapping occur.
- Data or transactions enter indeterminate states.
- Telemetry drops enough to prevent evaluation.
- Workload generator fails to reduce load on schedule.
- Cleanup or kill switches fail to function.

If recovery fails:
1. Preserve timelines and essential metrics.
2. Identify which metrics failed to return to target bands.
3. Verify whether actual load genuinely decreased.
4. Distinguish backlogs, resource leaks, dependency bottlenecks, and autoscaling delays.
5. Inspect incomplete tasks/transactions.
6. Document the unrecovered state and impact scope explicitly.
7. Execute cleanup or restarts strictly per the defined runbook.
8. Never declare recovery just because a subset of metrics dropped.

## 16. Analysis Example: CPU Dropped Yet Queues Have Not Recovered

An order-processing service receives 300 tasks/second during peak. After 20 minutes, producers drop to 60 tasks/second, matching baseline. CPU falls from 85% to 35%, yet oldest message age keeps climbing.

Metrics show:
- Enqueue rate: 60 tasks/second.
- Completion rate: 45 tasks/second.
- Queue depth continues climbing.
- One partition shows high consumer lag.
- Database latency remains above baseline.
- Autoscaler reduced worker counts due to low CPU.

Analysis:
- Lower CPU does not prove service recovery.
- Completion rate is below enqueue rate, so the backlog cannot drain.
- One partition is skewed or consumers are misallocated.
- CPU-driven scale-in cut capacity while work remained backlogged.
- Database latency may be throttling completion rate.

Verification actions:
1. Inspect partition assignments and consumer health.
2. Inspect database pool waits and query latency.
3. Verify autoscaler metrics and scale-in stabilization settings.
4. Restore workers to safe capacity if permitted by runbook.
5. Monitor that completion rate exceeds enqueue rate while draining.
6. Reconcile processed tasks, retries, and dead-letter queues.
7. Mark stable recovery only once queue age and SLIs return within thresholds.

This example shows recovery must be evaluated across load, capacity, backlogs, and business outcomes together.

## 17. Common Mistakes

**Comparing against a single snapshot.** Metrics are noisy and baselines shift over time. Use multiple steady windows and reference bands.

**Treating load drop as completed recovery.** Queues, retries, connections, and resources may hold residual load. Measure until stable recovery.

**Using CPU as the sole criterion.** Low CPU can reflect blocked workers or premature scale-in. Measure throughput, queue age, and SLIs.

**Forcing every metric back to its exact prior value.** Caches, pools, and background traffic may legitimately differ. Use desired ranges and equivalent conditions.

**Failing to preserve request mix.** Latency can shift due to workload changes. Stratify by route or operation class.

**Omitting a settling window.** Metrics may briefly touch thresholds and then degrade again. Require sustained passing state.

**Scaling in before draining.** Shrinking capacity prolongs backlogs. Couple autoscaling with queue and in-flight signals.

**Scaling workers unbounded to drain queues.** Can overload dependencies. Drain incrementally with concurrency caps.

**Ignoring legitimately retained resources.** RSS or pool sizes not dropping to zero do not automatically indicate leaks. Inspect in-use resources, retained objects, and configured bounds.

**Ignoring indeterminate transactions.** Request timeouts do not prove operations failed to commit. Reconcile before retrying or cleaning up.

**Changing thresholds after viewing results.** Compromises objective evaluation. Define acceptance criteria before the run.

**Not saving timelines.** Makes it impossible to calculate recovery times or identify bottlenecks slowing recovery. Tag every phase with markers.

## 18. Checklist for Evaluating Return to Baseline After Load Reduction

- [ ] Baselines measured in steady windows with full workload context.
- [ ] Post-reduction targets clearly defined.
- [ ] Request rate, concurrency, and request mix verified at ingress.
- [ ] Build, config, topology, and dependency conditions recorded.
- [ ] Markers placed for baseline, peak, reduction, drain, and recovery.
- [ ] Metrics monitored at service, instance, route, and dependency levels.
- [ ] Latency, success ratio, retries, and timeouts return to SLOs.
- [ ] Queue depth, oldest age, consumer lag, and dead-letter queues verified.
- [ ] Post-GC heap, RSS/native memory, and caches evaluated accurately.
- [ ] Active/idle/pending connections and thread counts fall within desired bands.
- [ ] File descriptors, sockets, and temporary resources checked.
- [ ] Autoscaler converges without premature scale-in or flapping.
- [ ] Dependencies and replication lag have recovered.
- [ ] Indeterminate tasks and transactions reconciled.
- [ ] Recovery time and settling windows calculated per pre-run definitions.
- [ ] Overshoot, undershoot, and oscillations recorded.
- [ ] Stop conditions and cleanup procedures executable.
- [ ] Conclusions distinguish baseline re-entry from stable recovery.
- [ ] Evidence tied to Experiment ID, Run ID, and config/build version.

Evaluating the ability to return to baseline after load reduction proves a system can conclude a high-load period without leaving behind backlogs, held resources, or latent degradation. When baselines are anchored to equivalent conditions, recovery is measured across multiple metric layers, and steady state is sustained long enough, teams can verify with traceable evidence that the service is ready for the next load cycle.
