# Establishing Baselines and Cross-Checking Multiple Signals Before Concluding

When a program slows down, throws more errors, or consumes resources abnormally, a single chart is rarely sufficient to determine the root cause. Rising CPU can result from higher traffic, a CPU-heavy loop, aggressive retries, or a slow dependency causing concurrent work to pile up. Rising latency can originate from queues, schedulers, garbage collection, I/O, networks, or application logic itself. Jumping to conclusions from a single metric leads operations teams to fix the wrong component while missing the real cause.

A **baseline** describes the normal behavior of a runtime under defined conditions: corresponding workload, time window, environment, software version, and configuration. A baseline is not a single fixed number for all situations. A service can have different latency during peak hours versus overnight; a worker may use high CPU legitimately during batch processing yet look abnormal when handling interactive requests.

Effective runtime observability requires cross-checking multiple signals aligned in time and scope: metrics reveal quantitative trends, logs record events and context, traces show the path of a request or job, profiles pinpoint where resources are consumed, and deployment/configuration events identify changes preceding an incident. These signals complement one another yet do not automatically prove causality.

This lesson belongs to the **Runtime Observability** chapter of **RUNTIME_FUNDAMENTALS**: exploring the runtime of programs and software in general, not tied to a single programming language. The focus is on building sound baselines, comparing signals in shared context, and drawing conclusions backed by verifiable evidence.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain runtime baselines and distinguish them from alert thresholds.
2. Build baselines segmented by workload, time, version, configuration, and environment.
3. Distinguish metrics, logs, traces, profiles, and events.
4. Select appropriate signals to observe latency, throughput, errors, saturation, and runtime internals.
5. Read percentiles, histograms, rates, and work-unit-normalized data.
6. Correlate signals within the same time window, scope, and correlation context.
7. Distinguish correlation, temporal ordering, and causation.
8. Formulate hypotheses and seek both supporting and contradicting evidence.
9. Recognize sampling bias, cardinality, clock skew, and instrumentation limits.
10. Design dashboards, alerts, and investigation workflows that avoid premature conclusions.
11. Evaluate changes using before/after baselines and representative workloads.
12. Write conclusions stating confidence levels, limitations, and next verification steps.

## 1. What Is a Runtime Baseline?

A baseline is a quantitative and qualitative description of a component's typical behavior under stated conditions. It can include latency, throughput, error rates, resource consumption, queue depth, scheduler wait times, collection counts, I/O activity, and request characteristics.

A baseline answers: **Under similar conditions, how does the system normally behave?**

It does not by itself answer: **What caused the current incident?** Answering the second question requires combining the baseline with timelines, traces, logs, profiles, configuration changes, and hypothesis testing.

### 1.1. Baselines Depend on Context

A meaningful baseline must specify:
- Measured component: process, service, worker, host, container, or dependency.
- Workload: request/job types, input sizes, concurrency, and traffic mix.
- Environment: OS, architecture, runtime version, resource limits, and topology.
- Artifact, dependency, and configuration versions.
- Observation time window.
- Load state: cold start, warm-up, steady state, batch, or burst.
- Metric definitions, units, aggregation, and sampling policies.

Comparing two numbers from different contexts yields false conclusions. For instance, average latency for cache-hit requests should not be compared directly against requests querying a database.

### 1.2. A Baseline Is Not a Single Number

A baseline is usually a distribution or value range:
- Medians and percentiles.
- Normal variance ranges.
- Error rates by request type.
- Throughput by concurrency level.
- CPU or memory per unit of work.
- Behavior by hour/day or workload phase.
- Rare yet valid states such as startup or failover.

Using a single average can conceal tail latency or a small yet critical request cohort.

### 1.3. Baseline, Threshold, and Target

| Concept | Question Answered | Example |
| --- | --- | --- |
| Baseline | What is typical behavior under defined conditions? | p95 latency normally sits within a range under standard load. |
| Threshold | Which value triggers an alert or action? | Error rate exceeds a limit over a time window. |
| SLO/target | What service level must be met per commitments? | Percentage of successful requests within the measurement period. |
| Capacity limit | At what point does the system begin saturating? | Queues grow continuously when concurrency exceeds processing capacity. |

Baselines may shift with seasonality or accepted upgrades. Thresholds and SLOs must be governed by operational objectives rather than automatically relaxed simply because a new baseline deteriorated.

### 1.4. Good Baselines Specify Applicability Conditions

A baseline lacking workload and environment labels is easily misused. Document which traffic classes, versions, concurrency levels, and time windows a baseline covers. When conditions differ substantially, create separate cohorts or baselines rather than merging everything into one figure.

## 2. Complementary Observation Signals

Observability typically combines several signal types. Each answers a distinct set of questions.

### 2.1. Metrics

Metrics are measurements with timestamps, names, units, and label sets. They suit tracking trends and comparing over time:
- Request rates and job completion rates.
- Latency histograms and percentiles.
- Error counts/rates.
- CPU, memory, disk, and network.
- Queue depth, worker utilization, and thread counts.
- GC pauses, allocation rates, and heap occupancy.
- Connection pool usage, timeouts, and retry counts.

Metrics are usually aggregated over time windows. They are far more economical than storing every raw event, yet lose per-request detail.

### 2.2. Logs

Logs are contextual event records:
- A request rejected due to validation.
- A dependency timeout.
- A new configuration activated.
- A worker restarted.
- A retry or fallback executed.
- An error at a boundary between two components.

Logs help clarify what happened and to which entity. Logs need timestamps, severity, component identity, and correlation or request/job IDs where appropriate. Unstructured or time-unsynchronized logs are difficult to correlate.

### 2.3. Traces

Traces depict the path of a request/job across multiple operations or services. Spans can record start/end timestamps, parent-child relationships, dependencies, statuses, and attributes.

Traces pinpoint which step consumed time, yet sampled traces may omit individual requests. A slow trace also does not automatically prove the longest span is the root cause; that span might be waiting on a resource congested elsewhere.

### 2.4. Profiles

Profiles reveal where CPU time, allocations, or other resources are consumed:
- Hot functions or code regions.
- Frequent call stacks.
- Allocation sites.
- Lock contention.
- Blocked time or scheduler waits if supported by the profiler.
- Heap object distributions.

Profiles explain why CPU or allocations are high, yet must be captured under the right workload and window. CPU profiles do not directly explain network latency or external wait times.

### 2.5. Events

Events record discrete changes or milestones:
- Deployments, restarts, and rollouts.
- Config generation changes.
- Feature flags toggled.
- Dependency failovers.
- Autoscaling or resource limit adjustments.
- JIT compilation, GC mode changes, or worker pool resizes.
- Certificate rotations or credential refreshes.

Events anchor signals onto a timeline. A deployment coinciding with an incident is an investigative lead, not proof that the deployment caused the incident.

### 2.6. Signal Matrix

| Signal | Strongest At Answering | Common Limitations |
| --- | --- | --- |
| Metrics | What rose/fell, when, and in what scope? | Aggregation loses per-request detail. |
| Logs | Which specific events occurred? | Can be missing, duplicated, sampled, or carry inconsistent context. |
| Traces | Which steps consumed a request's time? | Sampling and propagation gaps can drop spans. |
| Profiles | Where is CPU/allocation/lock time spent? | Reflects only the resource type and workload profiled. |
| Events | What changes occurred near that timestamp? | Temporal coincidence does not prove causation. |

## 3. Selecting Runtime Signals to Observe

Not every metric helps with every question. Start from symptoms and the component's execution model.

### 3.1. Golden Signals: Latency, Traffic, Errors, and Saturation

Four signal groups commonly valuable for services:
- **Latency:** time to complete an operation or request.
- **Traffic:** requests, jobs, or bytes processed per unit of time.
- **Errors:** rate or count of failed, timed-out, or rejected operations.
- **Saturation:** how close resources or queues are to their limits.

A system's latency can rise without traffic rising; inspect saturation and dependencies. If traffic rises alongside error rates and queue depth, the system may be exceeding processing capacity.

### 3.2. CPU and Scheduler

Observable signals:
- CPU utilization by process/container/host.
- CPU time per request/job.
- Run queue or runnable thread counts.
- Scheduler wait and context switches if available.
- Thread/worker utilization.
- Blocked or waiting durations.
- CPU throttling due to quotas.

Low CPU utilization does not mean a process is idle. It may be waiting on network, disk, locks, timers, or other workers. High CPU is not necessarily the root cause either; it may be a consequence of retries or higher workload.

### 3.3. Memory and Garbage Collection

Depending on the runtime, monitor:
- Resident memory and virtual memory.
- Heap occupancy and committed/reserved sizes.
- Allocation rate.
- Live object estimates.
- Collection counts and pause durations.
- Promotion or fragmentation.
- Native memory, mapped memory, and handle counts.
- Out-of-memory events.

A post-collection heap graph may grow due to a larger live set; high allocation rates can stem from higher request volume. Normalize per request/job and examine pauses, throughput, and memory pressure together.

### 3.4. Threads, Locks, and Queues

Useful signals:
- Active thread/worker counts.
- Queue depth and oldest item age.
- Queue enqueue/dequeue rates.
- Lock wait/hold times.
- Contention counts.
- Worker idle/busy ratios.
- Rejected tasks and backpressure.
- Deadlock or thread starvation events.

Steadily rising queue depth alongside flat completion rates usually indicates processing throughput lags admission rate. Still, check whether queues are bounded and whether any producers/consumers paused.

### 3.5. I/O and Networking

Monitor:
- Disk read/write latency and throughput.
- IOPS, queue depth, and errors.
- File descriptor/handle usage.
- Network throughput, retransmissions, and connection resets.
- DNS resolution latency.
- TLS handshake duration.
- Connection pool waits.
- Dependency request latency and timeouts.
- Socket queues or buffer pressure if available.

A service with low CPU yet high latency may be blocked on I/O or dependencies. Trace spans and network metrics distinguish waits at client pools, networks, or servers.

### 3.6. Runtime-Specific Signals

Depending on the runtime, observe:
- Interpreter/JIT execution counts and compile times.
- Code cache usage and deoptimizations.
- Event loop lag.
- Timer lateness and callback delays.
- Async task counts and pending operations.
- GC pauses and allocations.
- Module loads/unloads.
- Native handle/resource counts.
- Exception/error rates.
- Runtime startup and warm-up durations.

Not every runtime shares the same internal metrics. Collect only signals meaningful to the architecture in operation.

## 4. Building Baselines Methodically

Baselines must be built from representative data and stable metric definitions.

### 4.1. Choosing Cohorts

Group workloads with similar semantics:
- Request or operation type.
- Input size.
- Tenant/region if permitted by policy.
- Sync/async or interactive/batch.
- Cache hit/miss.
- Component or endpoint.
- Concurrency level.
- Runtime and artifact versions.

Avoid creating unique labels per user/request unless strictly required; excessive cardinality inflates metric costs and risks data exposure.

### 4.2. Collecting Under Normal Conditions

Select intervals covering:
- Typical traffic cycles.
- Startup/warm-up and steady state if both matter.
- Peak and off-peak windows.
- Major request categories.
- Routine operational events like scaling or rotations.

Do not use incident periods as normal baselines unless clearly categorized.

### 4.3. Using Appropriate Statistics

For latency, track medians and tail percentiles such as p90, p95, or p99 depending on targets. For counts/rates, define windows and counter-reset handling. For memory, distinguish current gauges, peaks, and rates of change.

Averages are helpful yet never replace distributions. A small group of very slow requests can be hidden by a large volume of fast ones.

### 4.4. Histograms and Percentiles

Histograms retain bucketed distributions, which can be aggregated across instances when bucket boundaries match. Percentiles derived from histograms are estimates. Never average per-instance p95s and call the result fleet-wide p95.

To compute aggregate percentiles, use compatible histograms/counts or raw samples with valid statistical methods.

### 4.5. Normalizing per Unit of Work

An aggregate metric can rise merely because workload grew. Track:
- CPU time per successful request.
- Allocated bytes per job.
- Disk bytes per processed record.
- Retries per operation.
- Error rate by request type.
- Queue wait per task.

Normalization separates "doing more work" from "each unit of work getting more expensive."

### 4.6. Time-Based Baselines

Workloads often cycle by hour of day, day of week, or seasonality. Comparing peak hours directly to off-peak hours without adjustment creates false anomalies.

Build baselines by time-of-day/day-of-week or compare against equivalent prior periods. Document calculation methods and avoid treating normal seasonal swings as anomalies.

### 4.7. Binding Baselines to Versions and Environments

When runtimes, artifacts, configs, or dependencies change, old baselines may become stale. Record metadata for:
- Build/artifact digests.
- Runtime versions and flags.
- OS/architecture.
- Resource quotas.
- Config generations.
- Dependency versions.
- Deployment topology.

After an accepted change, establish a new baseline while retaining history to spot regressions.

## 5. Comparing Current Behavior Against Baselines

Valid comparisons require matching definitions, scopes, and roughly equivalent conditions.

### 5.1. Checking Equivalence

Before comparing, ask:
- Are request/job types identical?
- Are units and aggregations identical?
- Are instance counts identical or normalized?
- Are resource quotas and concurrency comparable?
- Are artifacts/runtimes/configs unchanged?
- Did sampling or instrumentation change?
- Do time windows share similar traffic characteristics?

If any answer is no, adjust cohorts or explicitly note the differences.

### 5.2. Multi-Dimensional Comparisons

Do not inspect only service-wide totals. Drill down by:
- Instance/pod/host.
- Endpoint/operation.
- Region/zone.
- Request size class.
- Dependency.
- Runtime version.
- Config generation.
- Worker pool or queue.
- Error category.

A misbehaving instance can be masked by fleet-wide averages.

### 5.3. Comparing Rates vs. Total Counts

If traffic doubles, total error count can double even while the error rate stays flat. Conversely, a small error count can yield a huge error rate when traffic is tiny.

Always inspect count, rate, and denominator together. When the denominator is zero or tiny, ratios may lack statistical significance.

### 5.4. Comparing Distributions and Tails

Stable median latency with rising p99 suggests only a subset of requests is affected. Inspect histograms, sample traces, input sizes, and dependency paths for that tail cohort.

Neither conclude the entire service is slow from a single outlier, nor ignore the tail if SLOs target p99 or timeouts.

### 5.5. Baseline Drift

If a baseline shifts gradually, investigate:
- Did the workload evolve?
- Were there deployments or config changes?
- Did resource quotas change?
- Did dependencies grow slower?
- Did instrumentation or metric definitions change?
- Is there an accumulating regression or a new capacity limit?

Never auto-update baselines to absorb every degradation, as doing so normalizes regressions.

## 6. Cross-Checking Metrics, Logs, Traces, and Profiles

Cross-checking multiple signals means aligning them by time, component identity, and operation context, and testing whether they tell a consistent story.

### 6.1. Metrics Point to Where and When to Look

For example, metrics show p95 latency on endpoint A jumping from 200 ms to 900 ms while endpoint B stays flat. This scopes the issue, not the cause.

Next, examine traces for endpoint A, matching error logs, and resource metrics of called dependencies.

### 6.2. Traces Break Down Latency

A request trace might show:
- 40 ms in ingress/queue.
- 30 ms in internal processing.
- 700 ms waiting on the database.
- 80 ms in serialization/response.

This narrows focus to the database path, yet still requires inspecting connection pool waits, database metrics, query plans, or networking to see why the database span took so long.

### 6.3. Logs Confirm Events

Logs at the same time may show:
- Connection pool timeouts starting.
- Retry counts rising.
- A new config generation activating.
- Dependency endpoints failing over to another node.

These events build the timeline. Verify logs share the same request IDs, instances, and clock basis.

### 6.4. Profiles Explain CPU Paths

If CPU climbs, profiles can show time concentrated in:
- Compression/serialization.
- Regexes or parsers.
- Hashing/encryption.
- Retry loops.
- Lock contention.
- Allocation-heavy code.

If traces show requests waiting on the database while CPU profiles stay flat, that evidence argues against a CPU-bound hypothesis for those requests.

### 6.5. Event Timelines Anchor Changes

Place deployments, config updates, autoscaling, dependency failovers, and certificate rotations onto the same timeline as metrics. Check whether symptoms started before or after the change, whether un-updated instances exist, and whether untouched cohorts exhibit the same symptoms.

### 6.6. Signal Cross-Checking Diagram

```mermaid
flowchart TD
    A["Symptom: latency/error/resource"] --> B["Metrics: scope and timing"]
    B --> C["Traces: time-consuming steps"]
    B --> D["Logs: events and context"]
    B --> E["Profiles: CPU/allocation/locks"]
    B --> F["Events: deploy/config/dependency"]
    C --> G["Shared timeline + hypotheses"]
    D --> G
    E --> G
    F --> G
    G --> H["Check supporting and contradicting evidence"]
    H --> I["Conclusion with confidence level"]
```

## 7. Correlation Does Not Equal Causation

Two signals shifting together may both be driven by a third factor. For instance, rising traffic can raise both CPU and latency simultaneously; that alone does not prove CPU is the sole cause of latency.

### 7.1. Common Misinterpretation Patterns

- CPU rises alongside latency, so CPU is blamed as root cause.
- A deployment preceded the incident, so the deployment is blamed.
- GC pauses rose alongside request timeouts, so GC is blamed.
- Many error logs appeared, so logging itself is assumed to be the main error.
- A dependency span is long, so that dependency is blamed without checking pool waits or networks.
- A restart restored service, so a memory leak is declared proven.

Every observation is a clue. Seek a mechanism capable of explaining both the symptom and the accompanying signals.

### 7.2. Checking Temporal Ordering

A hypothesized cause must precede or coincide with producing its effect. If latency started rising before CPU rose, high CPU may be a downstream effect of retries or queue backlogs.

Timestamps must be synchronized or adjusted for known clock skew. In distributed systems, timestamps across two hosts can drift.

### 7.3. Seeking Contradicting Evidence

A good hypothesis makes testable predictions. For example, a "CPU-bound" hypothesis predicts:
- CPU time per request increases.
- Profiles concentrate in specific code paths.
- Reducing workload or optimizing that path lowers latency.
- Dependency waits do not dominate total time.

If profiles show most requests blocked on I/O with low CPU, the CPU-bound hypothesis weakens.

### 7.4. Counterfactuals and Controlled Interventions

Hypotheses can be tested via:
- Comparing instances that received a deployment against those that did not.
- Disabling a feature in staging or canary.
- Capping retries in a test cohort.
- Adjusting pool sizes under controlled conditions.
- Replaying identical workloads on old and new versions.
- Using fault injection in test environments.

Interventions require clear scope, rollback plans, and evaluation metrics. Avoid changing multiple variables at once, as it obscures which factor made the difference.

## 8. Structured Investigation Workflow

A consistent workflow prevents teams from jumping straight to fixes.

### 8.1. Step 1: Define Symptoms and Scope

Document:
- Which users or operations are impacted?
- When did it start?
- How long has it lasted?
- What percentage is impacted?
- Are all instances/regions affected?
- Is it one input class or all workloads?
- Did errors, timeouts, latency, or throughput change?

Separate observed symptoms from assumed explanations.

### 8.2. Step 2: Select an Equivalent Baseline

Pick a baseline matching workload, version, config, resource limits, and time pattern. If no exact match exists, state where the comparison is weak and use the closest explainable cohort.

### 8.3. Step 3: Build a Timeline

Combine:
- Metric anomaly onset.
- Log events.
- Trace timestamps.
- Deployment/config changes.
- Dependency incidents.
- Scaling/resource events.
- Runtime events such as GC, JIT, or worker restarts.

Account for clock skew and telemetry ingest delays.

### 8.4. Step 4: Form Multiple Hypotheses

For example, rising latency could stem from:
- Queue wait.
- CPU saturation.
- Lock contention.
- GC pauses.
- Connection pool exhaustion.
- Dependency/network latency.
- Changed input sizes.
- Retry amplification.
- Runtime configuration changes.

Do not stop at the first hypothesis suggested by a dashboard.

### 8.5. Step 5: Predict Expected Signals if Each Hypothesis Holds

For each hypothesis, specify:
- Which metrics must change?
- Which trace spans must lengthen?
- Which logs/events should appear?
- Which profiles or resource signals would support it?
- Which cohorts should be affected vs. unaffected?
- What evidence would disprove the hypothesis?

### 8.6. Step 6: Gather Evidence Within the Same Scope

Align request types, instances, time windows, and generations wherever possible. Avoid comparing a single request's trace against fleet-wide metrics without accounting for scope differences.

### 8.7. Step 7: Run Controlled Tests

When intervention is needed, alter one variable at a time in canary/staging or a bounded group. Predefine success metrics, guardrails, and rollback conditions.

### 8.8. Step 8: Conclude and Document Limitations

Conclusions should state:
- Confirmed symptoms.
- Baseline and comparison interval.
- Key evidence from each signal type.
- Hypotheses supported or eliminated.
- Confidence level.
- Remaining unknowns.
- Actions attempted and results.
- Next verification steps.

## 9. Investigation Example: Latency Rises While CPU Stays Flat

Suppose an API's p95 latency climbs from 250 ms to 1.2 seconds. CPU utilization stays near prior levels, throughput drops slightly, and error rates begin creeping up.

### 9.1. Hypotheses

1. CPU-bound: internal code consumes more CPU.
2. Dependency-bound: requests wait on databases or external services.
3. Pool saturation: requests wait for connections before sending queries.
4. Queue/scheduler delay: work waits for workers to run.
5. Retry amplification: retries increase duration and load.

### 9.2. Cross-Checking Signals

| Signal | Illustrative Observation | Meaning |
| --- | --- | --- |
| Latency metrics | p95 jumped sharply; median rose slightly. | Likely a subset of requests impacted. |
| CPU per request | Nearly unchanged. | Does not support CPU-bound. |
| Queue wait | Rose at the worker pool. | Wait occurs prior to processing. |
| Traces | Long spans waiting on the connection pool. | Narrows down to pool/dependency path. |
| Logs | Connection acquisition timeouts appear. | Confirms pool pressure. |
| Database metrics | Query durations remain fairly steady. | Pool wait likely accounts for most latency. |
| Events | A new config lowered pool size before the incident. | Lead requiring verification. |

### 9.3. Conditional Conclusion

Signals converge on connection pool wait following a configuration change. This supports the hypothesis that pool capacity fell below current concurrency. Confirm by comparing old/new generations or performing a controlled rollback, while also checking for connection leaks and workload shifts.

Do not blindly raise pool size immediately without checking database connection limits and downstream impact.

## 10. Investigation Example: Both CPU and Allocations Rise

A batch-processing worker sees CPU time and allocation rate climb after a release. Throughput drops even though incoming job volume stays nearly constant.

### 10.1. Cross-Checking

- Metrics show CPU/job and allocated bytes/job rose.
- Traces show longer durations in the parse/transform step.
- Profiles show allocations concentrated in intermediate objects and buffer copies.
- Logs show no dependency timeouts.
- Event timelines show the new release changed data normalization logic.

Together, these signals form the hypothesis that the new code path creates extra objects/copies. Verify with identical-input benchmarks, before/after profiles, and a canary against the previous build.

### 10.2. What to Avoid

Do not blame GC merely because collection counts rose. GC may simply be responding to increased allocations. To test whether GC itself is the bottleneck, inspect pauses, concurrent CPU, promotions, live sets, and actual stop-the-world time.

## 11. Signal Quality and Measurement Limits

Telemetry is itself software and can be inaccurate, incomplete, or incur overhead.

### 11.1. Metric Definitions

Every metric must specify:
- Name and meaning.
- Unit.
- Counter/gauge/histogram.
- Reset behavior.
- Aggregation window.
- Label dimensions.
- Source and instrumentation version.

Changing a metric's unit or formula under the same name invalidates baselines.

### 11.2. Cardinality

Labels such as request ID, user ID, or raw URL can create huge numbers of time series. This inflates storage/query cost and risks leaking sensitive data.

Use bounded label value sets; put unique identifiers into traces/logs when needed and enforce retention/access controls.

### 11.3. Sampling Bias

Trace or log sampling can miss rare error groups. Purely random request sampling may not retain enough slow or failing requests.

Use tail-based sampling, error/latency-aware sampling, or temporarily raise sampling during incidents when supported and affordable. Document sampling policies when interpreting data.

### 11.4. Clock Skew and Ingest Delay

Event timestamps may come from multiple hosts or collectors. Clock drift and delayed telemetry ingestion can distort apparent event order.

Synchronize clocks per platform mechanisms, record source and observed/ingest timestamps when needed, and rely on parent-child spans for causality independent of absolute timestamp ordering.

### 11.5. Missing Data

Absence of metrics/logs/traces does not prove an event did not occur. Gaps can arise from:
- Agent/collector failures.
- Sampling.
- Buffer overflows.
- Network partitions.
- Process crashes before flushing.
- Incorrect labels or queries.
- Uninstrumented code paths.

Treat telemetry gaps as evidence limitations.

### 11.6. Instrumentation Overhead

Metrics, tracing, and profiling consume CPU, memory, network, and storage. Heavy instrumentation can alter the measured workload.

Measure overhead, choose appropriate sampling, and avoid running heavy profilers fleet-wide unnecessarily.

### 11.7. Sensitive Data

Never place passwords, tokens, private data, or sensitive payloads into metric labels, span attributes, or log messages. Use controlled identifiers, redaction, and access policies.

## 12. Dashboards, Alerts, and Operational Baselines

Dashboards should help readers grasp state, scope, and trends rather than merely stacking unrelated charts.

### 12.1. Dashboard Layout

A runtime dashboard can organize into:
- User-facing outcomes: latency, throughput, errors, SLOs.
- Capacity/saturation: CPU, memory, queues, connection pools.
- Runtime internals: GC, scheduler, threads, event loops, JIT.
- Dependencies: latency, errors, pool waits, network.
- Changes: deployments, config generations, scaling, failovers.
- Breakdowns: endpoints, regions, instances, workload classes.

Charts should share synchronized time ranges or permit clear alignment.

### 12.2. Symptom- and Context-Driven Alerts

Good alerts tie to impact:
- Error budget burn.
- Tail latency breaching SLO for a sustained duration.
- Queue backlogs growing with item age exceeding limits.
- Dependency timeouts impacting requests.
- Process restarts or crash loops.
- Memory pressure risking OOM.

A single metric crossing a threshold once may be normal variance. Alerts should incorporate duration, scope, rates, or multi-signal conditions where appropriate.

### 12.3. Baselines Do Not Replace SLOs

Baselines tell what usually happens; SLOs tell what service level is required. If the current baseline already misses SLOs, do not use that baseline to lower targets.

### 12.4. Alert Fatigue

Excessive unactionable alerts degrade incident response. Prioritize alerts with clear impact, ownership, and runbooks; keep exploratory signals on dashboards rather than paging on every anomaly.

## 13. Designing an Evidence-Based Conclusion Process

Technical conclusions should be independently verifiable by others.

### 13.1. Hypothesis Ledger

Track each hypothesis structurally:

```text
Hypothesis:
Expected signals if true:
Observed supporting evidence:
Observed contradicting evidence:
Scope and time window:
Test or intervention:
Result:
Confidence:
Remaining unknowns:
```

This format separates facts, inferences, and unknowns.

### 13.2. Confidence Levels

Descriptive tiers can be used:
- **Confirmed:** backed by controlled tests or strong direct evidence with reproducible results.
- **Strongly supported:** corroborated by multiple independent signals with no major contradicting evidence.
- **Plausible:** explains part of the symptoms yet lacks sufficient evidence.
- **Unlikely:** contradicted by significant evidence.
- **Unknown:** telemetry or conditions are insufficient to evaluate.

These are communication conventions, not formal statistical probabilities. State the reasoning behind each confidence rating.

### 13.3. Separating Facts, Inferences, and Actions

- Fact: p95 rose during window X on endpoint Y.
- Inference: connection pool wait appears to account for most of the tail latency.
- Action: test rolling back pool config on one canary and compare.
- Result: p95 dropped and pool wait returned to baseline under steady workload.

Separating these prevents readers from mistaking inferences for verified facts.

### 13.4. Conclusions Can Evolve

As new telemetry arrives, hypotheses may need revision. Good conclusions record timestamps and available evidence without claiming beyond the data. After an incident, update instrumentation or baselines if signal gaps were found.

## 14. Testing Baselines and Multi-Signal Investigations

Observation workflows should also be tested before incidents hit.

### 14.1. Testing Metrics

- Accurate units and semantics.
- Counter resets handled cleanly.
- Histogram buckets aligned with latency ranges.
- Correct denominators for rates.
- Bounded label cardinality.
- Metrics do not vanish silently across component restarts.

### 14.2. Testing Trace and Log Correlation

- Trace context propagates across async boundaries.
- Accurate parent/child spans.
- Consistent request/job IDs.
- Unified timezone or timestamp standards.
- Error paths still emit required events.
- Sampling policies do not drop entire critical error classes.

### 14.3. Testing Baselines

- Baselines reflect clearly defined workloads.
- Version/config/environment metadata is attached.
- Cold starts and steady states are separated.
- Peak/off-peak comparisons match properly.
- Metric definition changes trigger new baseline versions.
- Regressions are not silently absorbed as normal ranges.

### 14.4. Testing Incident Scenarios

In staging or test environments, simulate controlled scenarios:
- CPU saturation.
- Queue backlogs.
- Dependency latency/timeouts.
- Connection pool exhaustion.
- Allocation spikes or GC pressure.
- Worker starvation.
- Error bursts.
- Config/deployment changes.

Verify dashboards and traces distinguish scenarios cleanly, alerts reflect real impact, and runbooks do not lead teams to conclude from a single isolated signal.

### 14.5. Testing Overhead and Failure Modes

- Collector stops running.
- Exporter loses connectivity.
- Trace sampling scales up/down.
- Log buffers fill up.
- Metrics backend slows down.
- Profilers toggle on/off.
- Processes crash before flushing.

Applications should continue operating per policy when observability backends fail, unless telemetry is strictly mandated for a specific safety requirement.

## 15. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "A baseline is a fixed number." | Baselines depend on workload, time window, version, config, and environment. |
| "Exceeding baseline means an incident." | Baselines describe typical behavior; evaluate impact, thresholds, and SLOs. |
| "High CPU proves CPU is the root cause." | CPU can be a cause or an effect of traffic, retries, or backlogs. |
| "Stable average latency means no problems." | Tail percentiles can spike sharply while medians/averages barely move. |
| "Two rising charts prove causation." | Both may be driven by a third factor. |
| "Traces show every request." | Trace sampling and propagation gaps can drop spans/requests. |
| "No logs means no errors." | Collectors, sampling, crashes, or instrumentation gaps can drop events. |
| "CPU profiles explain all latency." | CPU profiles do not fully capture network, disk, or blocked waits. |
| "Averaging per-instance p95s gives fleet p95." | Percentiles do not add or average linearly; use histograms or proper aggregates. |
| "More metrics is always better." | Cardinality, storage, query cost, and privacy can become serious issues. |
| "A restart fixing things proves a memory leak." | Restarts reset many states; evidence of growth and lifetime is needed. |
| "Deployment preceded the incident so deployment caused it." | Compare cohorts, timelines, and controlled tests to verify hypotheses. |
| "Without code changes, regressions cannot happen." | Workloads, dependencies, configs, resource quotas, and external state also change. |
| "Updating the baseline to silence alerts is enough." | New baselines can mask regressions; keep SLOs and historical baselines. |

## 16. Self-Check Exercises

### Exercise 1. Choosing the Right Baseline

A service handles both cache-read requests and database-query requests. Latencies between the two groups differ markedly.

- Should they be merged into one baseline?
- Which dimensions should be separated?
- Which statistics are needed beyond averages?

**Hint:** Segment by operation/workload class and cache hit/miss; inspect medians, tail percentiles, and histograms while preserving traffic denominators.

### Exercise 2. Latency Up, CPU Flat

p95 latency rises while CPU per request stays flat. Traces show longer dependency wait spans.

- Which hypothesis is supported?
- Which metrics/logs should be checked next?
- Why can we not yet conclude the dependency server is the root cause?

**Hint:** Dependency-bound or pool/network wait. Inspect pool waits, connection counts, networking, dependency server metrics, and trace spans; waiting may happen before requests even reach the server.

### Exercise 3. CPU and GC Both Rise

CPU utilization and collection counts both climb after a release.

- Which hypotheses could explain this?
- What should profiles look for?
- Which data distinguishes higher allocations from GC itself being the bottleneck?

**Hint:** Allocation-heavy code, higher workload, or GC pressure. Check allocated bytes/job, allocation sites, pause times, live sets, and CPU spent inside the collector.

### Exercise 4. Deployment and Incident

A deployment precedes a spike in error rates. Some new instances fail while old instances do not.

- What kind of evidence is this?
- Which cohorts should be compared?
- Which test can increase confidence?

**Hint:** Cohort correlation is stronger than mere temporal coincidence. Compare artifacts/configs/dependencies and workloads; canary rollbacks or controlled traffic shifts can test it.

### Exercise 5. Aggregating Percentiles

Each instance reports p95 latency. A dashboard averages those p95 values to show fleet p95.

- What is wrong with this aggregation?
- What kind of data should be collected instead?
- What matters when traffic varies across instances?

**Hint:** Percentiles are non-linear; averaging percentiles is not the population percentile. Use histogram buckets/counts or raw samples; weighted distributions must account for request volumes.

### Exercise 6. Missing Telemetry

During an incident, the trace backend lacks traces for failing requests while error counters climb.

- What reasons could explain the gap?
- Should missing traces be treated as proof requests bypassed that path?
- Which instrumentation checks are needed?

**Hint:** Sampling, exporter outages, propagation failures, buffer drops, or crashes. No; inspect trace context, sampling policies, collector health, and error-path instrumentation.

### Exercise 7. Correlation or Causation

Traffic, CPU, and latency all rise during peak hours. CPU profiles show unchanged processing code, while queue wait grows.

- Which factor may be the proximate cause?
- What might rising CPU be a consequence of?
- What test confirms a capacity limit?

**Hint:** Queue backlogs caused by arrival rate exceeding service rate drive latency up. CPU may rise simply from processing more total work; run controlled load tests comparing throughput, queues, and latency as capacity scales.

### Exercise 8. Writing a Conclusion

A slow trace, a timeout log, and a recent deployment appear around the same incident window.

- Which facts are confirmed?
- Which inferences still need testing?
- How should conclusions record confidence and unknowns?

**Hint:** Separate observed events from hypothesized causes; correlate across identical requests/instances/time windows, check dependencies and deployment cohorts, and document contradicting evidence and telemetry limits.

## Key Takeaways

- Baselines describe typical behavior under specific conditions, not a universal figure across all workloads.
- Baselines differ from thresholds, SLOs, and capacity limits; never use degraded baselines to lower service targets.
- Metrics, logs, traces, profiles, and events answer different questions and must be cross-checked together.
- Latency, traffic, errors, and saturation are helpful starting points; runtimes also emit CPU, memory, GC, scheduler, queue, I/O, and network signals.
- Use appropriate histograms and percentiles to inspect the tail; never average percentiles to compute fleet-wide percentiles.
- Normalize per request/job and compare within matching scopes, workloads, versions, configs, and time windows.
- Correlation does not prove causation; use timelines, hypotheses, predictions, contradicting evidence, and controlled tests.
- Sampling, cardinality, clock skew, missing telemetry, and instrumentation overhead are limits that must be documented explicitly.
- Conclusions should separate facts, inferences, actions, results, confidence, and unknowns.
- Baselines and observability must be tested, versioned, and updated intentionally so regressions are not masked.
- These principles apply to **program and software runtimes in general**, without being tied to a single programming language.
