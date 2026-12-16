# Observing GC Cycles, Periodic Tasks, and State Transitions

A service may run stably for the first 20 minutes yet degrade after several hours or fail only when a scheduled job runs. Memory may grow gradually, garbage collection (GC) cycles may become more frequent, batch jobs may contend for resources right at peak traffic, or a token refresh may cause many connections to re-authenticate simultaneously. These issues rarely surface in short tests because they depend on time, schedules, and state transitions.

Long-running tests must observe the relationships among load, application state, runtime behavior, and background jobs. The goal is to determine whether the service sustains SLIs/SLOs across multiple cycles, spot cumulative degradation trends, and verify that state transitions remain safe. Well-supported conclusions require recording event timestamps, pre- and post-event measurements, and associated business outcomes.

## 1. Why Observe Over Time?

During a short run, systems are typically in a relatively stable state: caches are warm, connection pools hold sufficient connections, tokens have not expired, and hourly or daily jobs have not yet fired. Over time, these factors shift:

- Memory is allocated and freed across multiple cycles; heap or live memory sets may grow gradually.
- GC may trigger more often, extend pause durations, or consume more CPU.
- Batches, rotation, compaction, refreshes, or cleanup may create periodic background load.
- Leases, tokens, connections, cache entries, and certificates may expire or require renewal.
- Autoscaling, rolling deployments, leader elections, and failovers change instance counts or node roles.
- Retries, backlogs, and catch-up jobs can amplify a brief glitch into prolonged degradation.

These factors interact. For instance, a batch reading large datasets increases allocation; GC triggers during rising request rates; high latency causes client retries; retries add load and delay batch completion further. Looking solely at an end-of-test aggregate metric can obscure this causal chain.

A long-running execution test must therefore answer three questions: how the system changes over time; what happens at periodic milestones or state transitions; and whether the system returns to stable serving after each milestone.

## 2. Observing Garbage Collection Cycles

### 2.1. What GC Solves and How It Affects Services

Garbage collection is the runtime's automatic memory management mechanism. GC identifies and reclaims objects that are no longer reachable under runtime rules. This reduces manual memory deallocation effort, though collection still consumes resources and can affect processing time.

Depending on the runtime and algorithm, GC may introduce application pauses, run concurrently with business threads, or combine both. Some runtimes use multiple generations or regions; long-lived objects may be promoted to regions with different collection costs than short-lived objects. Never assume all runtimes share identical metric names, cycle meanings, or pause characteristics.

Signals to observe include:

- **Allocation rate:** memory allocation speed. Sudden surges can stem from large payloads, temporary objects, serialization, queries, or batches.
- **Heap or managed memory:** memory currently managed by the runtime and its trend over time.
- **Live set after GC:** memory still retained after collection. If this climbs steadily under similar load and data, investigate live references, unbounded caches, or leaks.
- **GC frequency and duration:** collection counts, CPU time consumed, and pause durations if exposed by the runtime.
- **Promotion or tenured space:** objects surviving multiple cycles or moving into regions with higher collection overhead.
- **GC CPU and throughput:** resources spent on GC versus application work completed over the same window.
- **Out-of-memory and memory pressure:** allocation failures, paging, swap, container memory pressure, or restarts triggered by memory limits.

Not every heap increase is a leak. Caches may be warming up, input datasets may expand, or the runtime may keep committed memory for reuse. Examine trends across multiple cycles, post-GC live sets, resource bounds, and service behavior. If the heap grows then stabilizes, it may reflect normal warm-up; if the live set keeps rising without bounds or business justification, investigate further.

### 2.2. Tracking Before, During, and After Each Cycle

Do not record only one heap value at the end of a test. Across each observation window, correlate:

1. Load levels and active request types.
2. Allocation rate, heap, live set, and process/container memory usage.
3. GC start/end events, collection type or generation if exposed, duration, and CPU usage.
4. p95/p99 latency, throughput, error rate, timeouts, and queued requests.
5. Retry counts, queue depth, and dependency status.
6. Concurrent background jobs or configuration changes.

Aligning metrics and events on a single timeline helps uncover correlations. For example, if p99 spikes right during a long GC pause, that is a hypothesis worth checking; still rule out slow databases, CPU contention, or concurrent batch jobs before attributing root cause.

### 2.3. Distinguishing Types of Anomalies

| Symptom | Possibilities to investigate | Additional evidence |
|---|---|---|
| Heap rises initially then stabilizes | Cache or runtime warming up | Post-GC live set and cache usage across multiple cycles |
| Post-GC live set climbs steadily | Retained references, unbounded cache, or accumulating data | Heap profiles, object counts by type, cache sizes, and retaining paths |
| GC runs increasingly frequently | Rising allocation rate or low free heap headroom | Allocations by business flow, GC CPU, and heap settings |
| Long pauses spike p99 | Stop-the-world pauses or memory pressure | GC events, timestamped latency, runtime logs, and client measurements |
| High CPU yet falling throughput | GC or background jobs consuming CPU, lock contention | CPU profiles, GC CPU, thread states, and queue depth |
| Container memory grows while heap stays flat | Native memory, buffers, thread stacks, or page cache | RSS, native allocations, thread counts, file descriptors, and memory limits |
| OOM after several hours | Memory growth, container limits, or load spikes | Pre-incident measurements, GC logs, memory pressure, and restart reasons |

Symptoms are leads for investigation, not automatic conclusions. For instance, long pauses may come from GC, but also from safepoints, runtime coordination, or the operating system. Cross-reference runtime logs/events with independent client-side request measurements.

### 2.4. Example of Reading GC Trends

Suppose during an 8-hour run, heap usage fluctuates between 2.5 and 4 GiB. After each collection cycle, the live set starts near 1.4 GiB and gradually rises to 1.8 GiB. Meanwhile, allocation rates jump during batch hours and p99 latency shows brief spikes.

Reaching 4 GiB heap alone is insufficient to conclude a leak. Check whether the live set continues growing after batches end, whether caches are bounded, which object types are retained, and whether p99 aligns with GC pauses or database queries. If the live set rises across multiple cycles under identical workloads, capture profiles or heap snapshots at comparable milestones to find retaining references.

When capturing profiles or heap dumps, record the tool used and its overhead, as these operations can add load or pause the runtime. Collect deep diagnostics only when needed, following established data-protection and storage policies.

## 3. Observing Periodic Tasks

### 3.1. Background Jobs Often Missed in Short Tests

A service may run multiple schedules simultaneously:

| Task category | Examples | Risks to test |
|---|---|---|
| Minute/hourly tasks | State sync, cache refresh, lease checks | Overlapping runs, schedule drift, sudden load surges |
| Daily tasks | Reporting, reconciliation, data aggregation, cleanup | Resource contention with traffic, large dataset processing |
| Long-cycle tasks | Certificate rotation, backups, compaction | Expiration, connection drops, or I/O spikes |
| Event-driven with retries | Webhook delivery, failed message processing, payment retries | Retry storms, duplicate processing, or growing backlogs |
| Maintenance tasks | Log rotation, vacuuming, index rebuilds, temp file cleanup | I/O spikes, locks, disk exhaustion |
| Coordination tasks | Lease renewal, leader election, autoscaling | Multiple nodes claiming work or no node claiming work |

When designing a test run, list tasks by frequency and trigger condition. Record both configured schedules and actual execution schedules. A task configured to run hourly that consistently starts late or runs past its interval can accumulate backlogs without throwing explicit errors.

### 3.2. Distinguishing Fixed-Rate, Fixed-Delay, and Cron Schedules

Scheduling mechanisms behave differently:

- **Fixed-rate:** attempts to start at evenly spaced intervals. If one execution overruns its period, the runtime or scheduler may skip runs, execute catch-up runs, or permit overlap depending on implementation.
- **Fixed-delay:** the next run begins a fixed delay after the previous run finishes. If a task slows down, the actual cadence slows down too.
- **Cron/calendar schedule:** runs by calendar clock time, affected by time zones, daylight saving shifts in some regions, holidays, or monthly schedules.

Define the expected policy when a task outlasts its interval: skip, coalesce, catch up, or run concurrently. There is no single right choice for every system; behavior must align with business requirements and be tested.

Questions to answer:

- Can two executions overlap?
- If the process restarts mid-run, does the task re-run?
- If a node loses leadership, does the new node resume from the right checkpoint?
- How are missed schedules during downtime handled?
- Is the task idempotent or protected by a distributed lock against duplicate execution?
- If dependencies slow down, are timeouts and retries bounded?
- Are execution times computed in UTC or a business time zone?

### 3.3. Measuring Timing and Outcomes of Each Run

Each execution should carry an identifier and reconcilable milestones:

| Evidence field | Meaning |
|---|---|
| Job name and job/run ID | Identifies the task type and specific execution |
| Scheduled time | Expected run time per schedule |
| Actual start/end | Actual timestamps when execution started and finished |
| Duration | Processing duration |
| Trigger/reason | Execution trigger: schedule, retry, catch-up, or manual action |
| Instance/leader | Process or node running the job |
| Input range/checkpoint | Data window processed |
| Result and counts | Success/failure, records read/written/skipped |
| Retry/overlap | Retry count and whether overlap occurred |
| Resource usage | CPU, memory, I/O, network, and queue impact during execution |

From these milestones, compute:

- **Schedule lag:** actual start minus scheduled time.
- **Duration:** actual end minus actual start.
- **Completion lag:** actual end minus scheduled time.
- **Missed run:** scheduled occurrence with no corresponding execution within allowed bounds.
- **Overlap:** two runs of the same job type with overlapping execution windows.

Monitor distributions and trends of these values. A job that still succeeds while schedule lag steadily rises can signal under-provisioned workers, slow dependencies, or retries occupying slots.

### 3.4. Verifying Correctness, Not Just Job Completion

A job reporting `SUCCESS` does not guarantee data correctness. Reconcile:

- Expected data scope versus actually processed scope.
- Missing, duplicate, out-of-order, or reprocessed records.
- Whether checkpoints update only after data is durably persisted.
- Whether retries after timeouts cause duplicate side effects.
- Whether tasks properly handle late-arriving data or data mutated mid-run.
- Whether partial failures are reported separately and can resume or recover cleanly.

For instance, an invoicing job may complete with a success code yet send some records twice after a worker restart. Use job IDs and business keys to reconcile against target systems rather than trusting a "job completed" log line.

## 4. Observing System State Transitions

### 4.1. State Changes Across Multiple Layers

During a long run, state can change at process, instance, cluster, or dependency levels.

| Layer | Examples of state transitions | What to verify |
|---|---|---|
| Process/runtime | Startup, warm-up, GC pressure, restarts | Time to readiness, post-restart resources, and dropped requests |
| Application | Cold/warm cache, open/closed circuit breaker, retry modes | Transitions at proper thresholds and recovery under valid conditions |
| Connections | Pool exhaustion, reconnects, token refresh | Avoids connection storms, re-auth floods, or synchronized retries |
| Orchestration | Autoscaling, rolling deployments, leader election | Traffic, leases, and background work distribute correctly |
| Infrastructure | Node drains, zonal failovers, network route changes | Disruption extent, in-flight data handling, and recovery time |
| Configuration | Feature flags, secret/certificate rotation, limit updates | Changes apply consistently and can roll back cleanly |

Do not simply note "restarted" or "scaled." Document prior state, trigger event, post state, transition duration, and stability criteria.

### 4.2. Building a State Timeline

A good timeline overlays orchestration events with service metrics on a shared time axis. Each event should include:

- Previous and new state names.
- Transition start and end timestamps.
- Cause or trigger.
- Affected instances, zones, or dependencies.
- Correlation ID, deployment ID, or change ID if applicable.
- Expected versus actual outcomes.
- SLIs before, during, and after transition.

For example, when a circuit breaker flips from `CLOSED` to `OPEN`, record the error rate or dependency latency that triggered it, counts of fallback or rejected requests, duration in `OPEN`, and conditions for moving to `HALF-OPEN`/`CLOSED`. Viewing only a "breaker open" metric does not reveal how many users were affected.

### 4.3. Transitions Prone to Rare Bugs

Scenarios worth including in long-running tests:

- **Token or certificate expiration:** multiple instances refresh or reconnect simultaneously; check jitter, caching, and disruption duration.
- **Cache refresh:** stale and fresh data coexist; check consistency, stampedes, and recovery when refresh fails.
- **Connection pools:** stale, expired connections, or database failover; check reconnects, connection creation caps, and retries.
- **Autoscaling:** new instances receive traffic before warm-up completes; check readiness, cache warm-up, and load distribution.
- **Rolling deployments:** old and new versions run concurrently; check schema, message, and config compatibility.
- **Leader election/lease renewal:** a node loses connectivity yet continues processing; check fencing, ownership, and prevention of split-brain execution.
- **Circuit breakers:** dependency recovers yet the breaker stays open, or recovery probes overload it.
- **Clock drift or schedules:** nodes run jobs at skewed times; check clock sources, time zones, and late-event handling.

For each scenario, predefine valid states, maximum transition duration, acceptable failed requests, data to reconcile, and test stop criteria.

## 5. Designing a Long-Running Test

### Step 1: List Cycles to Cover

Tabulate timed or condition-triggered events:

| Event | Cycle or condition | Evidence to collect |
|---|---|---|
| GC | Driven by allocation and memory pressure | Heap, live set, GC count/pauses, latency |
| Cache refresh | Driven by TTL or schedule | Refresh timestamps, cache hit/miss, stale/fresh data |
| Reconciliation batch | Hourly/daily | Job duration, schedule lag, record counts, and reconciliation |
| Token refresh | Prior to expiration | Refresh latency, auth errors, reconnects, and retries |
| Log rotation | Driven by size or schedule | Disk usage, file descriptors, log write errors |
| Autoscaling | Driven by load thresholds | Replica counts, readiness, warm-up, and request distribution |
| Backup/compaction | Driven by schedule or data thresholds | I/O, locks, completion time, and restore capability |

Select a duration covering critical cycles multiple times whenever possible. If daily jobs exist, a 2-hour run cannot prove their behavior. If an event depends on a 12-hour token lifetime, cover the refresh milestone or use a verified time-simulation mechanism while explicitly noting differences from real time.

### Step 2: Define Background and Variable Loads

Construct workloads representing normal operations, peak loads, quiet periods, and batch windows. Specify read/write splits, payload sizes, concurrency, ramp-up/down rates, and hold durations. Running flat load only can miss failures occurring when transitioning from idle to bursts or when batches contend with live traffic.

### Step 3: Lock SLIs/SLOs and State Criteria

Select service metrics such as success rate, p95/p99 latency, throughput, queue depth, and data correctness. Add runtime metrics such as live set, allocation rate, GC pauses, and resource pressure; job metrics such as schedule lag, duration, missed runs, and overlaps; and orchestration metrics such as instance counts, readiness, restarts, leader state, and breaker states.

Define thresholds before execution. For example: p99 stays within limits during load windows, jobs finish before the next scheduled run, no unintended overlaps occur, post-GC live set does not climb past bounds, and post-batch data reconciles completely.

### Step 4: Tie Events to Measurements

Synchronize clocks across applications, workers, collectors, and load generators. Use uniform timestamps, ideally storing both UTC and business time zones when schedules are local. Attach job IDs, instance IDs, deployment IDs, and correlation IDs to trace events across sources.

Ensure event time and ingest time are distinguished. Late-arriving telemetry does not mean the event happened late. Note any observability gaps explicitly to avoid falsely concluding no incidents occurred.

### Step 5: Introduce Controlled State Transitions

Once a baseline exists, proactively trigger transitions suited to the test environment: instance restarts, rolling deployments, credential refreshes, leader handoffs, slowed dependencies, or jobs outlasting their interval. Change only one factor per run if isolating causality. Document stop conditions and rollback steps to safe states.

You do not need to trigger every failure in a single run. Isolated scenarios clarify root causes; a subsequent combined run can test interactions across cycles once baselines are established.

### Step 6: Verify Restabilization

After heavy GC, batches, failovers, or deployments, verify whether latency, throughput, queues, and resources return to normal bands. A system may resume serving requests while backlogs fail to drain, retries remain elevated, or live sets continue growing. In such cases, serving state is not truly stable.

Reconcile data before and after events. For in-flight transactions, classify confirmed, unconfirmed, and in-progress items at the moment of transition. Verify idempotency, checkpoints, and safe resumption after restarts.

### Step 7: Conclude and Analyze Trends

Do not take only a final snapshot. Compare early, middle, and late windows; review trends in live set, schedule lag, job duration, queue depth, latency, and error rates. Mark triggered events and inspect whether impacts repeat cyclically or escalate over time.

## 6. Example: Order-Processing Service Running Continuously for 24 Hours

Suppose an order-processing service must run continuously across a full daily cycle. The scenario uses variable online traffic, hourly reconciliation batches, pre-expiration token refreshes, periodic cache refreshes, and one controlled rolling deployment.

Test questions:

1. Does the post-GC live set stabilize after warm-up or keep climbing over 24 hours?
2. Do GC pauses push p99 above SLO during peak hours?
3. Does the reconciliation batch complete before the next scheduled run without overlapping?
4. When tokens refresh, do auth errors and new connection counts spike?
5. Do new instances receive traffic only after passing readiness and warm-up requirements?
6. After deployment, do in-flight transactions and batch checkpoints resume safely?

A milestone table can be organized as follows:

| Milestone | Activity | Key checks |
|---|---|---|
| 0–30 min | Warm-up and baseline load | Baseline, cache, heap, and throughput |
| 30 min–4 hr | Variable load and multiple GC cycles | Live set, GC pauses, p99, and queues |
| Hourly | Reconciliation batch | Schedule lag, duration, overlap, and record counts |
| Pre-expiration | Credential refresh | Auth errors, reconnects, retries, and refresh latency |
| Mid-run | Rolling deployment | Readiness, traffic shift, in-flight requests, and checkpoints |
| End of 24 hr | Reconciliation and trend analysis | Data, backlog, live set, and end-of-period SLIs |

Suppose the first batch finishes in 8 minutes, yet by the end of the run takes 17 minutes while still scheduled every 15 minutes. This signals risk of overlap or growing backlog. Inspect per-run data volumes, query times, resource contention, and scheduler policies. A job reporting success does not prove schedule compliance if the next run starts before the previous finishes.

Suppose p99 spikes during peaks coinciding with GC pauses and batches. Compare runs with and without batches, examining GC events, CPU, and I/O. If two factors overlap, isolate scenarios to quantify individual effects, then run a combined test to verify interactions. Never blame GC solely because two charts rise together.

Finally, reconcile created, updated, and completed order counts against authoritative data sources. If deployments or restarts re-trigger a batch, verify no orders or payment tasks are processed twice.

## 7. Root-Cause Analysis from Event Chains

When spotting anomalies, assemble a chronological timeline:

1. SLIs begin deviating from baseline.
2. Runtime or background job metrics shift.
3. State transition events occur.
4. Queues, retries, or dependencies react.
5. The service recovers or continues degrading.
6. Business data is reconciled.

Example: p99 spikes at 02:00. The timeline shows a batch started at 01:58, allocation rate rose at 01:59, GC pauses occurred at 02:00, queue depth rose at 02:01, and the batch finished at 02:12. This provides an evidentiary chain to test the hypothesis that the batch increases allocations and contends for CPU. Compare against runs without the batch or with different batch sizes to establish causality.

If p99 spikes during a rolling deployment, inspect readiness, traffic shifting to new instances, cache warm-up, connections, and schema versions. If p99 rises after token refresh, check concurrent refreshes, auth errors, reconnects, and retries. Timelines narrow down hypotheses; controlled comparative tests confirm them.

## 8. Common Mistakes

- **Running shorter than one cycle:** ending the test before batches, rotations, or token refreshes occur misses schedule-driven bugs.
- **Looking only at average CPU and memory:** brief spikes in GC pauses or p99 latency get smoothed out in averages.
- **Checking only end-of-run heap:** misses post-GC live set behavior and growth trends.
- **Disabling background tasks to keep runs clean:** inadvertently removes real-world behaviors that need verification.
- **Not logging actual execution times:** misses schedule lag, missed runs, or overlaps.
- **Skipping post-job data checks:** jobs can report success while dropping or duplicating records.
- **Failing to correlate events and metrics:** missing timestamps, IDs, or skewed clocks obscure which event came first.
- **Restarting to clear symptoms:** memory or backlogs return to normal while underlying cumulative bugs remain.
- **Concluding causality from correlation:** GC, batches, and latency rising together does not prove which caused which.
- **Ignoring the recovery phase:** requests may succeed again before queues, retries, or data have converged.

## 9. Checklist for Long-Running Execution Reports

| Category | Items to verify |
|---|---|
| Scope | Version, configuration, environment, load, duration, and covered cycles |
| GC/runtime | Allocation rate, heap, post-GC live set, pauses, GC CPU, OOMs, and memory pressure |
| Periodic tasks | Expected/actual schedules, start/end, duration, schedule lag, missed runs, overlaps, and retries |
| Job correctness | Input ranges, checkpoints, records read/written, partial errors, duplicates/gaps, and reconciliation |
| State | Restarts, deployments, autoscaling, leader, tokens, connection pools, breakers, and caches |
| Service SLIs | Success rate, p95/p99, throughput, queue depth, and windowed SLOs |
| Timeline | Synchronized timestamps, event time, ingest time, job IDs, instance IDs, and change IDs |
| Recovery | Time back to serving criteria, drained backlogs, stabilized retries, and converged data |
| Limitations | Uncovered cycles, missing telemetry, skipped tasks, or production environment differences |

## 10. Conclusion Template

**Run scope:** [version, environment, load, duration, and cycles traversed].

**GC/runtime:** [allocation rate, heap, post-GC live set, frequency and pauses, resource trends].

**Periodic tasks:** [jobs, expected/actual schedules, schedule lag, duration, missed runs, overlaps, and reconciliation results].

**State transitions:** [events, pre/post states, transition times, SLIs during transition, and outcomes].

**Service outcomes:** [SLIs/SLOs, errors, throughput, backlog, and data correctness].

**Supported conclusions:** [behaviors verified across which cycles and conditions].

**Limitations and next steps:** [unrun cycles, missing evidence, hypotheses to test, or controlled follow-up runs].

Conclusions must specify the exact number of cycles observed. "Zero errors in 24 hours" means little if a critical job runs weekly or tokens live longer than a day. When waiting for full cycles is impossible, document the scope clearly and add a verified time-simulation scenario.

## 11. Key Takeaways

Long-term reliability depends on trends and events unfolding over time. Observing GC catches memory pressure, pauses, and live set growth; observing periodic tasks reveals schedule lag, overlaps, retries, and data drift; observing state transitions validates warm-up, refreshes, restarts, deployments, autoscaling, and failovers.

A meaningful long-running test covers relevant cycles, aligns events with metrics, checks data after every state transition, and confirms the service truly restabilizes. Reports should present multi-cycle trends, remaining limitations, and concrete evidence supporting conclusions on SLIs/SLOs and service recovery.
