# Selecting Test Duration from Resource Cycles and Observable Behaviors

The duration of a long-running test must be chosen according to the behaviors the system needs an opportunity to execute and repeat. A session lasting a few hours may suffice to expose rapid memory growth, but it will not reach session expirations, nightly cleanup jobs, or database checkpoint cycles. Conversely, running continuously for days without defining what needs to be observed can generate vast amounts of data while still missing critical risks.

In reliability testing, start from SLI/SLO targets and the list of resource cycles, periodic jobs, trigger thresholds, and dependencies to verify. Then determine how many times each behavior must occur, how long it takes to complete, and the post-event observation window. The final duration must be sufficient to evaluate steady state, cumulative degradation, and the ability to return to normal.

## 1. Duration Must Answer a Specific Test Question

Long-running tests (soak tests or endurance tests) maintain a workload profile and operating conditions long enough to surface failures that do not appear in short tests. Bugs often accumulate over time or only emerge when an operational cycle takes place, for example:

- Memory, connections, file descriptors, threads, or buffers growing gradually after each processing cycle.
- Cache entries reaching TTL, being evicted, or refreshing; stale data persisting longer than expected.
- Garbage collection, checkpoints, compaction, vacuuming, or data cleanup tasks causing periodic latency spikes.
- Tokens, sessions, leases, locks, or certificates expiring and requiring renewal.
- Queues accumulating, messages hitting visibility timeouts, being retried, or moving to dead-letter queues.
- Data replicas synchronizing slowly, background tasks running on schedule, or load-distributing schedulers shifting behavior over time.
- Autoscaling, rotation, backups, snapshots, or periodic maintenance altering available resources and service behavior.

A test is valuable when it answers concrete questions: does the system maintain SLIs across the selected cycles; do resources stabilize after each cycle; and after the load or fault ends, does the system recover to an acceptable state?

Therefore, duration should not be specified merely as a bare number like "run for 24 hours." Document which cycles are covered, how many times each cycle occurs, what needs to be observed before and after each event, and what criteria confirm test completion.

## 2. Listing Resource Cycles and Observable Behaviors

Before choosing a duration, catalog cycles from actual configurations, application code, operational schedules, and observed behavior. Do not guess cycles merely from component names. Categories to review include:

| Category | Cycle or trigger condition | Behavior to observe |
| --- | --- | --- |
| Memory and runtime | Garbage collection, memory allocation/reclamation, cache eviction, heap limits | Does post-GC memory return to baseline; do pause times and latency increase gradually |
| Connections and sessions | Connection idle timeout, pool recycling, session/token expiration, lease renewal | Are connections recreated properly; do sessions renew; do the first requests after expiration fail |
| Database and storage | Checkpoints, compaction, vacuum, log rotation, quota or disk growth | Query latency, I/O, locks, storage usage, and data consistency |
| Queues and background work | Poll intervals, visibility timeouts, retry delays, batch schedules, dead-lettering | Backlog, message age, retry counts, and ability to drain the queue |
| Distributed state and replication | Replication intervals, heartbeats, leader leases, batch syncing | Replication lag, role transitions, read-after-write consistency, and conflicts |
| Infrastructure | Autoscaling, health checks, node replacement, certificate rotation, backups/snapshots | Disruptions, reconnections, capacity changes, and ability to continue processing |
| Periodic tasks | Cron jobs, reporting, data cleanup, aggregation, or reconciliation | Do jobs run on schedule, execute idempotently on retry, and avoid impacting SLOs |

For each behavior, document:

1. The actual cycle or trigger condition, derived from configuration or observation.
2. Start time, completion duration, and possible variance.
3. Number of observations needed to distinguish an accidental run from repeatable behavior.
4. Metrics and evidence to collect before, during, and after the event.
5. Risk level if the cycle is not covered in testing.

Not every cycle runs on a fixed timer. Garbage collection may depend on memory pressure; autoscaling depends on thresholds and stabilization windows; retries may appear only when failures occur. For threshold-driven or probabilistic behaviors, design conditions that trigger them and verify the event actually occurred, rather than simply waiting a set number of hours.

## 3. Calculating Duration from Cycles and Observation Counts

Let:

- T_warmup be the time to start up, populate data, and bring the system to the target load state.
- F_i be the maximum wait time after warmup until the next occurrence of cycle i.
- P_i be the interval between two expected occurrences of cycle i.
- N_i be the number of completions of cycle i that need to be observed.
- D_i be the expected maximum time for one execution of cycle i to finish and its effects to stabilize.
- T_cooldown be the period of load reduction and recovery observation after load ends.

For periodic cycles, an initial estimate for total duration is:

T_total >= T_warmup + max_i(F_i + (N_i - 1) * P_i + D_i) + T_cooldown

This formula ensures the slowest cycle gets enough occurrences and completions when cycles are observed within the same workload profile. If separate workload profiles or configurations are required for different cycles, sum the durations of the separate phases rather than taking only the maximum. This is a planning estimate; actual schedules may have jitter, startup delays, maintenance windows, or dependency conditions. Therefore, verify using timestamps and completion events in the test results. If multiple cycles must be observed concurrently, choose the workload profile and schedule so they overlap within the test window.

For example: a cache has a 45-minute TTL, and the test team wants to observe three expirations, refreshes, and successful subsequent reads. If the first cycle only begins after the cache is populated during warmup, runtime after warmup must cover at least two subsequent TTL intervals plus the time to complete refresh and verification. If the TTL includes jitter or only a subset of keys expire at once, observe the actual number of expired keys and successful refreshes; simply waiting 90 minutes is not enough to prove the full behavior was tested.

Another example: a connection or session token has an 8-hour lifetime. If the goal is to verify renewal and continued requests after token expiration, the test must cross the expiration point, complete renewal, and then send requests using the new token. To verify repeated behavior, observe an additional cycle. A test ending at hour 7 has not tested this path even if load was stable.

For variable-length cycles, use a reasonable timeframe based on actual schedules or observed distributions, then add margin for jitter and completion time. If a job runs on a daily schedule, account for time zones, day rollovers, holidays, and skip conditions. Test duration must cross the exact calendar boundary the system will encounter in production.

## 4. Choosing Iteration Counts Based on Risk and Evidence

No single iteration count suits every cycle. One occurrence can confirm the basic execution path of a job, but is rarely enough to expose cumulative bugs or drift that only surfaces after multiple runs. The required count depends on:

- Severity if the behavior fails.
- Natural variance across runs.
- Potential for resource or data accumulation across cycles.
- Likelihood of differing state between the first run and subsequent runs.
- Test execution cost, observation time, and required confidence level.

Decisions can be grouped as follows:

| Objective | How to choose iteration count |
| --- | --- |
| Verify a rare functional branch | Ensure at least one controlled trigger and verify all completion steps |
| Test periodic behavior | Choose enough repetitions to observe consistency, including both the first and subsequent runs |
| Detect leaks or accumulation | Choose enough cycles for trends to rise noticeably above measurement noise; track slope over time |
| Test post-cycle recovery | Observe state before, during, and after each run, not merely that the job started |
| Test stochastic events | Estimate duration needed for a chance to observe the event, then verify via actual event count |

If a random event has an average occurrence rate r per hour and can be approximated as a stationary Poisson process, the probability of seeing at least one event within T hours is 1 - e^(-rT). To achieve a 95% probability of observing at least one event, the required estimate is T >= -ln(0.05)/r, approximately 3/r. This is solely a planning heuristic assuming constant rate and reasonable independence; it does not prove full understanding of behavior or failure frequency in production. If the event depends on load, timing, or system state, reproduce the trigger conditions instead of relying on this estimate.

For rare, high-impact failures, do not simply extend wait times hoping an incident occurs on its own. Use controlled fault injection to trigger the relevant code path, then run over an extended period to test cumulative impact and recovery capability.

## 5. Covering Startup, Steady State, and Recovery Phases

A test run should be divided into clear phases to avoid mixing startup effects with long-term behavior:

1. **Baseline:** record configuration, versions, data state, resource levels, and SLIs before generating load.
2. **Warmup:** start the application, warm caches, open connection pools, and bring the system to the target workload profile. Do not use this phase to draw steady-state conclusions unless criteria permit.
3. **Steady state:** sustain representative load and measure SLIs, resources, queues, dependency errors, and periodic cycles.
4. **Cycle observation:** mark each event such as GC, checkpoints, token renewal, batches, autoscaling, or retries; record start time, end time, and impact.
5. **Cooldown/recovery:** reduce load as planned, observe queues draining completely, connections and memory returning to reasonable levels, SLIs recovering, and no transactions remaining in indeterminate states.

Some tests require load that varies on a schedule rather than staying fixed. For example, a system may receive high traffic during business hours, low traffic at night, and run batches after peak hours. In such cases, the long-running load profile must replicate high/low cycles and batch timing; holding flat load all day may fail to trigger authentic production behavior.

## 6. Measuring Resource Behavior Across Multiple Cycles

Do not record resource values only at the start and end. Collect time series detailed enough to show peaks, troughs, slopes, and post-cycle states.

### Memory and Garbage Collection

Track heap, off-heap memory, RSS, allocation rate, GC count, pause durations, and post-GC memory levels. Patterns to look for include steadily rising memory after each collection, lengthening pause times, or allocation rates exceeding processing capacity. Peak memory rising during high load is not sufficient to conclude a leak; compare equivalent points after GC and after load returns to baseline.

### Connections, Threads, and File Descriptors

Track open connections, waiting connections, creation rates, pool exhaustion, thread counts, file descriptors, and open/close errors. Check whether reconnect cycles, idle timeouts, and pool recycling generate error spikes or cause resource counts to rise without returning to stable levels.

### Caches and Temporary Data

Track key counts, hit/miss ratios, evictions, data age, refresh failure rates, and access latency after expiration. Verify whether stale data is removed, keys are regenerated properly, and load surges hit dependencies when many keys expire simultaneously.

### Queues and Background Tasks

Track queue depth, oldest message age, processing throughput, retry counts, dead-letter queues, and batch completion times. A queue may not grow in the first hour yet accumulate gradually if the arrival rate exceeds the processing rate by only a small margin. Monitor trends and verify whether queues return to baseline after incoming load decreases.

### Databases and Replicas

Track storage usage, log growth, checkpoints, compaction/vacuuming, lock wait times, replication lag, commit errors, and query latency. After each cycle, verify that confirmed transactions remain intact, read-after-write results match the chosen consistency model, and maintenance tasks do not push latency past SLOs.

For each time series, store raw values or sufficient resolution, event markers, and per-window statistics. Averages can mask short spikes; include p95/p99, maximums, threshold breach counts, and total time spent outside thresholds.

## 7. Linking Duration to SLIs/SLOs and Dependency Failures

Execution time must be long enough for SLIs to be evaluated within relevant windows. If an SLO is evaluated over a 30-day window, a short soak test does not prove the 30-day SLO is met; it provides evidence only under the conditions and duration executed. Do not extrapolate a few hours directly into long-term availability percentages without valid models and assumptions.

During the run, measure at least:

- Successful operation or request ratio per SLI definitions.
- Latency p50, p95, p99, and threshold breach counts.
- Timeouts, connection errors, retries, and errors per dependency.
- Resources, queues, replication lag, and cumulative metrics.
- Data integrity after batches, retries, reconnects, and maintenance cycles.

When testing a dependency, record signals on both the primary service and the dependency. For example, during a database checkpoint, monitor query latency, connection pools, lock waits, timeouts, and transaction completion rates. When testing a queue, track wait times, retries, and message age. Retries must have caps and backoff; otherwise, a minor dependency failure can trigger load amplification.

A small predefined fault can be injected during steady state to verify that timeouts, circuit breakers, or failover mechanisms still function after hours of execution. Document the exact fault injection time and when the system returns within thresholds. Do not mix multiple poorly understood faults into a single run, as it becomes difficult to isolate root causes.

## 8. Example: Deriving Duration from a Specific System

Suppose an order-processing service has cycles confirmed from configuration and observation:

| Behavior | Cycle or condition | Observation goal | Duration plan |
| --- | --- | --- | --- |
| Cache refresh | 30-minute TTL | Observe three expirations and refreshes, verify key regeneration | Cover at least three completed refreshes after cache population |
| Database checkpoint | Roughly every 60 minutes | Observe two checkpoints and query latency around each | Cover at least two checkpoint cycles plus post-cycle stabilization |
| Token renewal | Token expires after 6 hours | Verify renewal and subsequent requests using the new token | Run past expiration and complete renewal; if repeatability check needed, cover a second cycle |
| Reconciliation batch | Runs at 02:00 daily | Verify batch, data reconciliation, and impact on serving load | Run schedule must cross 02:00 in the configured time zone and wait for batch completion |
| Queue retry | 5-minute visibility timeout | Verify failed messages are redelivered without duplicate processing | Inject a controlled failure, wait at least one timeout/retry cycle, and verify final state |

If warmup takes 20 minutes, the longest required cycle is the 6-hour token renewal, and the test requires one renewal, the run cannot end before the token expires and post-renewal requests finish. If observing two token cycles is required, the duration must span roughly two 6-hour cycles, plus warmup, processing time, and cooldown. Daily batches may force the test to cross the next scheduled window if two executions must be verified.

This example does not establish a universal duration for every service. If tokens are actually reissued based on activity, batches skip when empty, or checkpoints depend on storage volume, adjust the plan to match the actual triggers and verify events occurred.

## 9. Defining Stop, Extension, and Rerun Criteria

Before starting, define exit conditions so the team does not arbitrarily stop upon seeing a single successful stretch. A test may conclude when:

- All mandatory cycles have occurred the required number of times and completed.
- SLIs remained within required thresholds across all defined evaluation windows.
- No uncontrolled growth trends exist in resources, backlogs, or replication lag.
- Transactions, messages, and post-cycle data have been reconciled.
- The cooldown phase shows the system returning to an acceptable serving state.
- Evidence is sufficient to reproduce runs or explain deviations.

Extend the test when critical cycles have not yet occurred, telemetry arrives late, load has not reached target state, or resource trends remain unclear. Rerun when configurations or environments change significantly, the run is interrupted, instrumentation loses data, or results cannot be reproduced. Document reasons for extending or rerunning so readers understand the actual duration.

Establish safety stop conditions before running: error thresholds, storage exhaustion, impact on shared environments, loss of load control, or severe data discrepancies. If thresholds are breached, stop load generation per procedure, preserve logs and diagnostic data, and mark the test as failed or inconclusive; never treat an early abort as successful completion.

## 10. Recording Evidence So Others Can Evaluate the Duration

Each run should store:

- Application version, runtime configuration, timeout settings, job schedules, and dependency parameters.
- Workload profile, test data, request rates, and load changes over time.
- Start/end timestamps for warmup, steady state, each cycle, fault injection, and cooldown.
- Timestamped resource metrics and SLIs/SLOs; logs and traces correlated via operation or transaction IDs.
- Expected versus actually completed cycle counts, including failed or skipped runs.
- Data reconciliation results, queue states, and indeterminate transactions.
- Deviations between plan and execution, reasons for duration adjustments, and stop conditions.

Include a cycle summary table to verify coverage:

| Cycle | Expected count | Completed count | Post-cycle evidence present? | Conclusion |
| --- | ---: | ---: | --- | --- |
| Cache refresh | 3 | Record actual count | Yes/No | Pass/Insufficient |
| Checkpoint | 2 | Record actual count | Yes/No | Pass/Insufficient |
| Token renewal | 1 or 2 | Record actual count | Yes/No | Pass/Insufficient |
| Periodic batch | Per selected schedule | Record actual count | Yes/No | Pass/Insufficient |

Do not mark a cycle as covered merely because elapsed runtime passed the expected mark. There must be events or metrics confirming the cycle actually started and completed.

## 11. Pre-Run Duration Selection Checklist

- [ ] Test objectives and relevant SLIs/SLOs are defined.
- [ ] Resource cycles, periodic tasks, and trigger conditions are cataloged from actual configuration.
- [ ] Each cycle has a required observation count, completion duration, and post-event monitoring window.
- [ ] Duration includes warmup, the slowest cycles, and cooldown.
- [ ] Workload profile reflects high/low cycles and batch timings where applicable.
- [ ] Metrics, logs, traces, and IDs needed to verify each event are specified.
- [ ] Safety stop conditions and extension or rerun rules are in place.
- [ ] Final results will reconcile resources, dependencies, queues, and data consistency.

A long-running test duration is well-founded when derived from the cycles and behaviors to be proved. By cataloging cycles, selecting repetition counts by risk, covering startup through recovery, and verifying each event with data, the testing team can explain why a run lasted as long as it did and clarify the boundaries of its conclusions.
