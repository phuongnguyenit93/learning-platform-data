# Setting Regression Criteria for Latency and Resource Growth Trends

A load test run is only meaningful when its results lead to a clear decision: does the new version uphold committed service quality and resource budgets? Looking only at throughput or CPU at a single instant risks missing rising tail latency, accumulating live heap, connection pools nearing limits, or threads leaking after each processing cycle.

Regression criteria must capture both absolute quality levels and relative changes against a baseline. Absolute bounds protect SLOs and operational limits; baseline comparisons catch meaningful shifts even before the system breaches production limits. For resources, evaluate both utilization under steady load and growth trends over time or across cycles. A temporary metric rise during warm-up may be acceptable; a metric that keeps climbing after load stabilizes demands investigation.

After this lesson, learners can:

- Choose regression metrics and thresholds suited to each workload type.
- Combine absolute bounds, relative deltas, and time-based growth trends.
- Evaluate latency percentiles, throughput, errors, and resources in the same test run.
- Distinguish real regressions from measurement noise, warm-up, caches, and environmental drift.
- Construct pass, warn, fail, and invalid rules for CI integration.
- Archive sufficient evidence to reproduce and trace a regression.

## 1. What Do Regression Criteria Protect?

A solid criteria set answers four questions:

1. **Are users experiencing slower responses?** Track latency distributions, especially p95/p99 and critical operations.
2. **Is the system handling enough load?** Track offered load, accepted/completed throughput, error rate, timeouts, and backlogs.
3. **Is the system consuming too many resources?** Track CPU, heap, native/off-heap memory, threads, sockets, file descriptors, connection pools, and queues.
4. **Do resources keep growing?** Measure after warm-up, during steady state, after drain, and across cycles to detect leaks or unbounded caches.

Never collapse these questions into a single composite score. A test can meet throughput while p99 degrades; latency may look fine for the first few minutes while heap or queues climb steadily; CPU may look low because requests are rejected before reaching the application. Each dimension needs its own pass condition, alongside checks on how they relate.

| Group | Common metrics | Conditions to protect |
|---|---|---|
| Latency | p50, p90, p95, p99, max; per-operation latency | Response times stay within SLOs and do not jump abnormally over baseline |
| Throughput | Offered, accepted, completed requests/s; messages/s | Application handles target load without silently throttling or dropping work |
| Reliability | Error rate, timeout rate, retry rate, rejected requests | No error increase when load and concurrency remain unchanged |
| CPU | CPU cores, CPU time/request, throttling | Sufficient headroom and no sharp rise in CPU per unit of work |
| Memory | Post-GC live heap, RSS, direct/native memory, allocation rate | Within budget and plateaus after warm-up |
| Concurrency | Live threads, virtual threads if applicable, queue depth, active/pending pools | No unbounded growth or approach toward bottleneck thresholds |
| I/O | File descriptors, sockets, connections, pool wait | No leaks and enough headroom for bursts/failures |

## 2. Distinguishing SLOs, Budgets, and Regression Thresholds

Three threshold types serve distinct purposes:

- **SLOs/absolute limits:** maximum quality degradation or resource consumption the system may exhibit. For instance, p95 must not exceed 300 ms under the defined workload, or RSS must not exceed 2 GiB in a bounded container.
- **Regression thresholds:** maximum acceptable delta relative to a verified baseline. For instance, p95 must not increase by more than 8% under equivalent workload and environment.
- **Capacity headroom:** safety margin below technical or operational limits. For instance, connection pools must not sit at 100% in steady state because room is needed for bursts and internal tasks.

A candidate version passes only when it satisfies mandatory conditions across all three groups. If an old baseline already violated SLOs, never treat that baseline as a valid standard simply because the new build is no worse. Independent absolute goals must always stand alongside relative comparisons.

Nor should regression thresholds be picked by inspecting a single run and choosing numbers loose enough to pass. Derive thresholds from SLOs, budgets, observed measurement noise, and changes that matter to users or operations. Document thresholds in versioned configuration with an owner, rationale, review date, and workload scope.

## 3. Standardizing Comparisons Before Setting Thresholds

Latency and resource usage shift with environment, data, and load. Comparisons that leave these uncontrolled easily produce false positives or hide regressions.

Before comparing a baseline against a candidate, fix or record:

- Application version, JDK/runtime, frameworks, monitoring agents, and GC flags.
- CPU/memory limits, replica count, machine type, container quotas, and file descriptor limits.
- Database/broker versions, network topology, TLS, connection pools, and dependency settings.
- Dataset, payload sizes, cache state, hot keys, read/write ratio, and request mix.
- Offered load, concurrency, ramp-up, warm-up duration, and steady-state duration.
- Load generator, placement, worker count, and whether the generator hit CPU/network saturation.
- Instrumentation, profilers, log levels, and active background jobs.

Baseline and candidate should run on the same environment class with equivalent request mixes and datasets. If the environment changes, establish a new baseline or mark results as non-comparable. Never use results from an overloaded generator to claim the application improved latency.

### 3.1. Separating Warm-Up, Steady State, and Recovery

Define explicit phases within the scenario:

```mermaid
flowchart LR
    A[Warm-up] --> B[Steady load]
    B --> C[Drain]
    C --> D[Recovery / settle]
    D --> E[Evaluate thresholds]
```

Warm-up handles class loading, JIT compilation, cache population, and expected connection creation. Exclude warm-up from steady-state latency calculations, though record if warm-up breaches startup budgets. Steady state is the period of stable load and request mix used to compute percentiles and resource usage. Drain stops emitting new requests and lets in-flight work finish. Recovery/settle confirms queues, pools, threads, and memory return to stable bounds.

If the system has critical behavior during ramp-up or ramp-down, set dedicated criteria for those phases. Never mix warm-up, spike, and steady-state samples into a single histogram and compare against a baseline sampled differently.

### 3.2. Verifying Generated Load and Processed Load

With open workload models, record offered arrival rate and rejected or unsent requests. With closed models, record virtual users, think time, and actual concurrency. Always monitor completed throughput and error rate to verify how much work the system completed.

If latency drops while completed throughput also drops, the system may simply be rejecting requests or failing to receive full load. If the candidate's offered rate is lower than baseline, the comparison is invalid. If the generator hits CPU limits, scale up generator capacity or reduce scenario load before judging the application.

## 4. Setting Regression Criteria for Latency

Latency is a distribution, not a single average. A handful of very slow requests can heavily move p99 while barely changing the mean. Pick percentiles matching user experience and operation criticality.

### 4.1. Monitoring Multiple Percentiles

- **p50:** describes typical request experience; useful for spotting widespread shifts.
- **p90/p95:** reflects slower requests and commonly anchors operational gates for interactive APIs.
- **p99:** catches tail latency; critical for systems with fan-out, tight deadlines, or heavy workloads.
- **Max:** helpful for spotting outliers and timeouts, though sensitive to single events and unsuitable as a sole gate.

Measure latencies separately by route, operation, message type, or critical dependency. A fast endpoint can mask regressions in payments, writes, or reporting queries. Never compare only overall percentiles when request mixes can vary between runs.

Histograms must keep fine enough buckets near SLO boundaries. If the system exports only averages or overly wide buckets, p99 becomes unreliable. When aggregating across instances, merge histograms properly rather than averaging per-instance p99s into a fleet p99.

### 4.2. Combining Absolute and Relative Thresholds

For latency percentile `L`, you can define:

\[
L_{candidate} \leq L_{SLO}
\]

and:

\[
\frac{L_{candidate}-L_{baseline}}{L_{baseline}} \leq r_{max}
\]

Where `r_max` is the maximum acceptable relative increase. When baseline is very small or near zero, percentages exaggerate tiny shifts; add an absolute delta threshold `ΔL_max`:

\[
L_{candidate}-L_{baseline} \leq \Delta L_{max}
\]

Illustrative example: p95 of a critical operation must stay under 250 ms and not rise more than 10% over baseline; p99 must stay under 600 ms and not rise more than 15%. These only illustrate how to combine thresholds, not universal defaults. Real thresholds must derive from SLOs, production data, and dependency capabilities.

### 4.3. Ensuring Sufficient Samples for Percentiles

Tail percentiles require adequate observation counts. With only a few hundred requests, p99 can essentially represent a single sample. Increase sample counts, extend steady state, or repeat runs as needed. Save sample counts alongside percentiles and mark runs invalid if data is insufficient for the chosen confidence level.

For load generators, avoid coordinated omission: a client sending the next request only after the previous finishes may fail to record wait times while the system stalls. Choose tools and workload models that measure accurately, documenting offered schedules and latency definitions. Never compare histograms from two different measurement methods without normalizing.

### 4.4. Latency Must Be Paired with Throughput and Errors

Pair latency gates with:

- Completed throughput meeting at least the target over the same window.
- Error/timeout/rejection rates staying within budget.
- Offered rate and actual concurrency matching baseline.
- Queue depth and pool wait not growing continuously during steady state.
- No retry storms inflating internal load while masked by eventual successful responses.

For example, a 12% p95 increase may be a regression even while still under SLO; a 5% p95 drop while timeouts jump from 0.1% to 3% is a clear fail. Read all conditions together.

## 5. Setting Criteria for Resource Growth Trends

Point-in-time utilization and growth rate answer different questions. Utilization tells you current headroom; growth rate tells you whether the system is accumulating resources or creeping toward limits.

Measure at least three checkpoints: post-warm-up, during steady state, and post-drain/settle. For soak or repeated lifecycle tests, take snapshots periodically or after each cycle. Keep workloads equivalent for comparison.

### 5.1. Heap, RSS, and Off-Heap

Never rely solely on committed heap or RSS to diagnose leaks. Committed heap may be retained by the JVM for reuse; RSS also includes metaspace, code cache, direct memory, native allocations, thread stacks, and memory-mapped regions.

Separate criteria for:

- **Post-GC live/retained heap:** track live object trends and retained size; steady upward trends across cycles call for heap histograms or heap dumps.
- **Heap allocation rate:** measure allocated bytes per second or per request to catch shifts in allocation overhead.
- **GC:** track pause p95/p99, GC counts, GC CPU time, and promotion/old-generation trends. Rising GC time often drives rising latency.
- **RSS/container memory:** set hard budgets relative to memory limits and required headroom; track peak and steady state.
- **Direct/native memory:** track `BufferPoolMXBean`, NMT, or library metrics; set bounds and check plateaus after drain.
- **Metaspace/class loaders:** track trends across reloads or repeated application context creation.

An example policy might require steady-state RSS below 70% of memory limit, post-settle live heap within a tolerance of baseline, and direct buffers not growing across cycles. Exact ratios and tolerances must fit the container, GC, workload, and real headroom needs.

### 5.2. CPU and Cost per Unit of Work

High CPU utilization can be acceptable in load tests if latency and throughput remain within budget, provided enough headroom remains for bursts, GC, retries, and background tasks. Watch CPU throttling in containers; throttled CPU quotas can spike tail latency even when average utilization looks modest.

Beyond total CPU cores or CPU time, compute normalized cost:

\[
CPU/request = \frac{CPU\ time\ in\ measurement\ window}{completed\ requests}
\]

Similarly, track allocated bytes/request, transferred bytes/request, or connection acquisitions/request. Normalized metrics separate a system using more CPU because it served more requests from a system burning more CPU per identical request mix.

### 5.3. Threads, Queues, and Connection Pools

Track live platform threads, virtual threads if supported, pending tasks, queue depth, active/idle/pending connections, and pool acquisition wait. Set thresholds based on pool/executor caps and needed headroom.

Queue growth during ramp-up can be normal, yet queues must stabilize once arrival rate and service rate balance. If queues keep growing in steady state, the system cannot sustain the load. If queues fail to drain after load stops, inspect consumers, workers, and cancellation paths.

Pools must not be judged solely by total connections. Measure active leases, idle connections, pending acquisitions, timeouts, and wait times. A pool pinned at 100% active for extended periods can drive tail latency even while connection counts stay within config. Many idle connections remaining after load stops may reflect a valid shared pool; verify ownership before failing.

### 5.4. File Descriptors, Sockets, and Network

Set file descriptor budgets from process/container limits and concurrent needs of listeners, clients, logs, files, and background libraries. Track open descriptors, sockets by state, connection churn, retransmissions, and network throughput.

Some `TIME_WAIT` sockets after closing are normal TCP behavior. Leak criteria should focus on descriptors still held by the process, lingering `CLOSE_WAIT` sockets, listeners/connections from stopped instances, and open socket trends failing to drop after settle. Leave headroom for dependency retries or temporary connection spikes.

### 5.5. Defining Time-Based and Cycle-Based Growth Criteria

Let `R(t)` be a resource metric at time `t` post-warm-up. Over a steady-state segment or soak test, estimate trend:

\[
growth\ rate = \frac{R(t_2)-R(t_1)}{t_2-t_1}
\]

For repeated lifecycle tests, if `R(i)` is the metric after cycle `i`:

\[
growth\ per\ cycle = \frac{R(n)-R(k)}{n-k}
\]

Compute slopes only after warm-up and once load conditions stabilize. Use multiple data points rather than just two snapshots to dampen single spikes. Depending on noise, use simple linear regression, median slope, or robust regression. Inspect raw curves as well to catch step jumps, GC cycles, or cache warm-up.

Tie growth criteria to metric semantics:

| Metric | How to set trend criteria |
|---|---|
| Post-GC live heap | No continuous growth across identical cycles; retained objects from stopped instances must be explained |
| RSS/native memory | Post-warm-up slope stays within tolerance and peak retains headroom below container limit |
| Direct buffers | Count/bytes plateau or stay within configured pool bounds |
| Instance-owned threads | Zero instance threads remain after shutdown; allowed background threads stay flat |
| Instance-owned FDs | Resources closed; process FD count returns to baseline band within tolerance |
| Queue depth | No sustained positive slope in steady state; returns to target level after drain |
| Active/pending connections | Zero active leases remain after shutdown; pending acquisitions do not accumulate |
| CPU/request and allocations/request | Do not exceed regression budget under equivalent workload and throughput |

If a metric climbs and then plateaus, identify the cache/pool cap and confirm the plateau fits inside budget. A near-linear upward trend over time or cycles strongly indicates a leak or unconsumed backlog. Never treat every positive slope as a bug if the metric is legitimately cumulative with explicit bounds.

## 6. Building a Pass/Warn/Fail Criteria Table

A criteria table should specify metric, scope, measurement conditions, absolute bounds, regression bounds, enforcement actions, and owners. The table below only illustrates structure:

| Metric | Measurement condition | Pass | Warn | Fail |
|---|---|---|---|---|
| p95 latency | Steady state, per primary operation | Within SLO and regression budget | Near threshold or close to regression budget | Exceeds SLO or regression threshold |
| p99 latency | Steady state, sufficient samples | Below tail-latency SLO | High variance, rerun needed | Exceeds SLO or approved budget |
| Error/timeout rate | Same offered load | Within error budget | Rising but within budget | Exceeds error budget or critical errors appear |
| Completed throughput | Same request mix | Meets target | Near minimum bound | Below target or drops past tolerance |
| CPU/request | Same workload and throughput | Within budget | Approaches regression threshold | Exceeds budget or CPU throttling breaks SLO |
| Live heap/RSS | Post-warm-up and settle | Below budget, stable trend | Growing near tolerance | Exceeds hard limit or unstable growth |
| Threads/FDs/pool leases | Post-shutdown | Instance-owned resources closed | Measurement variance needing check | Resources remain open past deadline or breach limits |
| Queue depth | Steady state and post-drain | No accumulation; drains to target | Brief spike with slow recovery | Grows continuously or fails to drain |

Decision rules must be explicit:

- **PASS:** all mandatory conditions within budget, data valid, and workload target achieved.
- **WARN:** no hard limits breached yet approaching budgets, high variance, or signals needing watch. WARN must not auto-convert to PASS if the metric is a mandatory gate.
- **FAIL:** breaches SLO, regression threshold, hard resource limit, or cleanup invariants.
- **INVALID:** target load missed, generator saturated, insufficient samples, dependency/environment differed from baseline, or instrumentation failed, rendering comparisons untrustworthy.

Never treat INVALID as PASS. When a test is invalid, fix measurement conditions and rerun; never approve a release using invalid results.

## 7. Quantifying Changes and Handling Noise

Given baseline value `B` and candidate value `C`, relative change is typically:

\[
change\ percent = \frac{C-B}{B} \times 100\%
\]

For lower-is-better metrics like latency or CPU/request, positive deltas indicate regressions. For higher-is-better metrics like throughput, invert signs and thresholds. For error rates or resource growth, compare both absolute levels and deltas.

When baseline is near zero, percentages become unstable; use absolute deltas. When metrics are skewed or contain outliers, do not compare only means. Use histograms, medians across runs, percentiles, and appropriate confidence intervals. Across independent runs, bootstrap confidence intervals for percentile differences if samples and sampling methods match.

### 7.1. Estimating the Noise Floor

Run the baseline multiple times in the same environment to measure normal run-to-run variation. If p95 fluctuates by 5% across identical runs, a 2% regression threshold will trigger constant false positives. Reduce environmental noise, increase repetitions, or choose a threshold reflecting practical significance.

Common noise sources:

- CPU contention from sibling processes, noisy neighbors, and throttling.
- GC, JIT, class loading, page cache, and filesystem caches.
- Database checkpoints, compaction, replication, or background maintenance.
- Network jitter, DNS, TLS handshakes, and load balancer routing.
- Test runners shifting worker counts or hitting resource limits.
- Logging/profiling/agents altering allocations or CPU.

If both baseline and candidate fluctuate wildly, do not simply widen tolerances until everything passes. Stabilize the environment and test execution first.

### 7.2. Avoiding Multi-Metric False Positives

A test can track dozens of metrics. Running independent pass/fail gates on every single metric inflates the odds of at least one false alarm. Split metrics into mandatory release gates and diagnostic metrics; predefine which metrics block releases. You can allow confirmation reruns when a noisy metric shows a borderline breach, but never delay acting on hard invariants like leaked file descriptors or breached memory limits.

When many operations exist, predefine the critical operations list and aggregation method. Never cherry-pick operations after seeing results just to make a candidate pass. If a critical operation has low natural volume, create a dedicated workload to gather enough samples.

## 8. Example Regression Policy Configuration

A policy should keep thresholds beside metrics while explicitly stating workload, measurement phase, baseline, invalid conditions, and actions. The JSON below only illustrates structure; values must be replaced with SLOs and budgets approved by owning teams.

```json
{
  "policy": "runtime-load-regression-v1",
  "workload": {
    "profile": "steady-api-mix",
    "phase": "steady-state",
    "offered_rate_rps": 800,
    "minimum_completed_rate_rps": 780,
    "minimum_samples_per_operation": 20000
  },
  "latency": {
    "checkout": {
      "p95_max_ms": 250,
      "p95_regression_max_percent": 10,
      "p99_max_ms": 600,
      "p99_regression_max_percent": 15
    }
  },
  "reliability": {
    "error_rate_max_percent": 0.2,
    "timeout_rate_max_percent": 0.05
  },
  "resources": {
    "container_rss_max_bytes": 1610612736,
    "cpu_per_request_regression_max_percent": 8,
    "post_stop_owned_threads": 0,
    "post_stop_owned_descriptors": 0,
    "steady_state_queue_growth_max_per_minute": 0
  },
  "validity": {
    "require_same_runtime_and_limits": true,
    "require_generator_headroom": true,
    "require_baseline_id": true
  }
}
```

Never store policies as bare numbers missing units, phase, and operation. `p95_max_ms` needs to specify which operation; RSS needs to specify process vs. container; queue growth needs to specify which steady-state interval; owned threads need clear ownership rules. Production policies must also state how baselines are selected, tolerances, confirmation rerun counts, and artifact storage locations.

## 9. Candidate Evaluation Workflow

A CI pipeline can implement this sequence:

1. Validate configuration and environment conditions; verify compatible baseline exists.
2. Start candidate, wait for readiness, and run warm-up.
3. Execute fixed workload, recording offered/accepted/completed rates, latency histograms, errors, and resource metrics.
4. Drain workload, wait for resources to settle, and capture final snapshots.
5. Check data validity: adequate samples, generator headroom, no unexpected dependency incidents.
6. Evaluate absolute SLOs, regression thresholds, and resource budgets.
7. Assign PASS/WARN/FAIL/INVALID and archive reports with artifacts.
8. If a noisy metric has a borderline breach, rerun according to predefined confirmation policy; never rerun arbitrarily until a pass appears.

Example report comparing baseline and candidate:

| Metric | Baseline | Candidate | Change | Illustrative result |
|---|---:|---:|---:|---|
| Checkout p95 | 180 ms | 198 ms | +10% | WARN if budget allows max 10%; inspect boundary rule |
| Checkout p99 | 420 ms | 510 ms | +21.4% | FAIL if regression budget is 15% |
| Error rate | 0.08% | 0.07% | -0.01 pct pts | PASS per example |
| Completed throughput | 800 req/s | 798 req/s | -0.25% | PASS if minimum 780 req/s met |
| CPU/request | 1.8 ms | 1.95 ms | +8.3% | FAIL if max budget is 8% |
| Steady-state RSS | 1.1 GiB | 1.25 GiB | +13.6% | Check both hard budget and allowed increase |
| Post-stop owned threads | 0 | 1 | +1 | FAIL per cleanup invariant |

Figures are hypothetical examples illustrating decision-making. If a threshold is `<= 10%`, an exact 10% result follows the declared operator; explicitly specify `<` vs. `<=` in policies to prevent ambiguity across CI tooling.

## 10. Correlating Changes When Latency and Resources Shift Together

When p95 climbs alongside CPU/request, a new code path may burn more CPU, lock contention may have risen, or GC may be interrupting processing. When p99 climbs alongside pool wait and pending acquires, the pool may be too small or connections held too long. When latency climbs alongside queue depth, arrival rate may exceed service rate. When RSS rises while live heap stays flat, inspect direct/native memory, metaspace, thread stacks, and memory mappings.

| Combined symptoms | Investigation path |
|---|---|
| p95/p99 rises, CPU/request rises | CPU profiles, allocation hot paths, lock contention, throttling |
| p99 rises, pool wait/pending rises | Connection leaks, pool sizing, downstream latency, transaction duration |
| Latency rises, positive queue slope | Arrival/service rates, consumer concurrency, backpressure, downstream bottleneck |
| RSS rises, live heap flat | Direct buffers, native allocations, metaspace, thread stacks, mmap |
| Live heap and old-gen climb across cycles | Retained objects, cache eviction, listeners, `ThreadLocal`, queues |
| Threads grow across repeated context reloads | Executors, schedulers, thread context class loaders, shutdown hooks |
| Errors/timeouts rise while CPU is low | Dependency/network failures, circuit breakers, rejections, or under-driving generator |
| Throughput drops while latency looks better | Offered load, rejections, timeouts omitted from histograms, coordinated omission |

Correlation alone does not prove causation. Align timestamps and traces/spans, then vary a single factor or run a controlled experiment to confirm root cause.

## 11. Common Mistakes When Setting Regression Gates

- **Comparing only average latency:** misses tail latency and slow operation classes. Use per-operation percentiles with adequately sampled histograms.
- **Using only relative thresholds:** an already-degraded baseline passes. Always keep absolute SLOs and hard budgets.
- **Using only absolute thresholds:** meaningful regressions slip past while far from SLOs. Add regression thresholds against baseline.
- **Failing to fix request mix:** shifting read/write ratios or payloads invalidates comparisons. Record and verify workload profiles.
- **Taking memory snapshots right after startup:** JIT/cache/warm-up creates legitimate growth. Measure post-warm-up and track steady-state trends.
- **Using RSS as the sole proxy for heap:** misses native memory or misinterprets JVM-retained memory. Separate heap, direct/native, metaspace, and RSS.
- **Failing to check the generator:** saturated generators drop offered load and make latency look artificially better. Add generator validity gates.
- **Rerunning arbitrarily until passing:** introduces selection bias and hides flaky regressions. Predefine confirmation run counts and aggregation rules.
- **Creating ownerless thresholds:** policies rot as workloads or SLOs evolve. Every threshold needs an owner and review schedule.
- **Ignoring post-test cleanup:** test runners holding connections or threads corrupt snapshots. Measure application owners and harness owners separately.

## 12. Maintaining Baselines and Managing Threshold Changes

A baseline is a versioned artifact, not a number typed manually into a ticket. Save commit ID, build, runtime, configuration, workload, environment, timestamp, metric histograms, and resource snapshots. Update baselines only for clear reasons, such as changed SLOs, hardware, dependencies, or workload profiles.

When updating thresholds:

- Record metric, unit, operation, phase, and threshold type (absolute, relative, slope, or invariant).
- Document rationale, supporting measurements, and impact on SLOs/capacity.
- Obtain sign-off from the service owner and budget owner.
- Preserve policy history so teams can explain why an earlier build passed while a newer build failed.
- Schedule reviews whenever traffic, architecture, runtime, or infrastructure limits change.

Never auto-update the baseline on every build, as tiny continuous regressions will gradually become the new normal. If an adaptive baseline is needed for noisy environments, cap update rates, require multiple valid samples, and maintain independent absolute guardrails.

## 13. Pre-CI-Gate Enablement Checklist

- [ ] Every metric has units, operation/resource owner, phase, and measurement source.
- [ ] Both absolute SLOs/hard limits and regression thresholds against baseline exist.
- [ ] Workload, dataset, request mix, offered rate, and concurrency are reproducible.
- [ ] Warm-up, steady state, drain, and recovery are cleanly separated.
- [ ] Percentiles have sufficient samples; histograms and calculations avoid coordinated omission.
- [ ] Throughput and error rate are evaluated alongside latency.
- [ ] CPU, live heap, RSS, direct/native, threads, FDs/sockets, pools, and queues have proper budgets.
- [ ] Time-based or cycle-based slope criteria exist for accumulation-prone metrics.
- [ ] Generators and dependencies are checked to flag INVALID runs when measurements are unreliable.
- [ ] PASS/WARN/FAIL/INVALID rules and confirmation run counts are defined upfront.
- [ ] Baselines have versions, owners, rationales, and review schedules.
- [ ] Reports archive histograms, snapshots, configuration, and diagnostic artifacts for reproducibility.

Effective regression criteria are sensitive enough to catch meaningful shifts, stable enough not to block builds over noise, and clear enough that recipients know the immediate next step. Combining latency distributions, throughput, error rates, resource utilization, and growth slopes enables teams to catch both user-experience degradation and cumulative resource pressure before they breach production limits.
