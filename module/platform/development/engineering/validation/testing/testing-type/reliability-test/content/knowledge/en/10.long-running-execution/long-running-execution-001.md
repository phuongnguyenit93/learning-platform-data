# Soak Testing and Endurance Testing in Stability Evaluation

## Lesson Objectives

In reliability testing (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), a system may handle a short load burst well but degrade after many hours or days of operation. Memory growing gradually, unreleased connections, accumulating queues, logs filling up disk space, or periodic tasks contending for resources can all surface only when the system runs long enough.

Soak testing and endurance testing are used to evaluate the ability to maintain service quality over an extended duration. The testing team keeps the load and behavior close to real-world operations, monitors trends in resources, performance, errors, and data integrity, and verifies whether the system continues to meet SLI/SLO targets. This lesson explains how to define objectives, select duration, design workload profiles, prepare data, monitor execution progress, and analyze results to detect cumulative degradation.

After this lesson, you will be able to:

- Distinguish the objectives of soak testing, endurance testing, and related load testing types.
- Build a long-running workload profile representative of user behavior and operational cycles.
- Select test duration based on failure hypotheses, accumulation rates, and periodic events.
- Monitor resources, latency, error rates, queues, and data throughout the run.
- Identify resource leaks, performance degradation, work accumulation, and time-dependent failures.
- Evaluate results against SLIs/SLOs, recovery capability, and reproducible evidence.

## 1. Why Is Long-Running Execution Testing Needed?

Short load tests usually show how a system reacts when traffic increases over a limited timeframe. However, many reliability issues require time to accumulate. A request may retain only a tiny amount of memory; a connection may leak only along a rare error path; a worker may process slightly slower than the incoming work rate. Individually, each symptom may seem negligible, but after many hours, they can exhaust resources or prevent queues from catching up.

Common failures when a system runs for a long time include:

- **Memory or object leaks:** memory usage increases with the number of transactions and does not return to a stable level after work completes or garbage collection runs.
- **Connection and handle leaks:** database connections, sockets, file handles, or threads are not released after a request finishes.
- **Performance degradation:** caches continuously evict and replace data, indexes or stored data grow in size, and queries or cleanup operations take increasingly longer.
- **Queue accumulation:** the average processing rate is lower than the ingestion rate, causing the oldest message age to increase across cycles.
- **Data and log growth:** disk usage, database tables, indexes, or logs grow until they reach thresholds that impact operations.
- **Periodic failures:** scheduled backups, synchronization jobs, report aggregations, log rotation, or token/certificate renewals cause periodic load spikes.
- **Long-lived state failures:** session expiration, counter overflow, overly long-lived locks, or retry and circuit breaker states that are not reset properly.
- **Post-recovery degradation:** after a dependency comes back online, the system drains the backlog too aggressively, creating a new load surge and causing the incident to recur.

Soak/endurance tests help uncover these issues by observing trends over a sufficiently long period, rather than checking only a single point in time.

## 2. Soak Testing and Endurance Testing

In practice, these two terms are often used nearly interchangeably, and there is no absolute standardized boundary across all organizations. What matters is that the team agrees on the objective, workload profile, and duration before running.

The following practical distinction can be used:

- **Soak testing:** maintaining a load representative of expected usage over an extended period to observe whether the system remains stable under continuous operation. The focus is on behavior under steady or cyclic load.
- **Endurance testing:** emphasizing sustainability over a longer timeframe, including the accumulation of resources, data, state, and periodic tasks. The focus is on detecting degradation that only surfaces after long operational periods.

Some teams call this entire activity endurance testing; others use soak testing for extended runs at normal load and endurance testing for longer durations or runs spanning multiple operational cycles. When planning, state the exact purpose explicitly rather than relying on the name.

| Test type | Primary objective | Load/duration characteristics |
|---|---|---|
| Load test | Evaluate performance at a defined load level | Load ramps up to target level, usually long enough to measure stability |
| Stress test | Find limits and how the system degrades beyond capacity | Load increases beyond expected levels or resources are reduced |
| Spike test | Evaluate response to sudden traffic changes | Very rapid load increases or decreases |
| Soak test | Find degradation while sustaining representative load | Steady or cyclic load over an extended duration |
| Endurance test | Evaluate sustainable operation over time | Runs long enough to expose accumulation, cycles, and lifecycle issues |

A soak test does not necessarily need to run at peak maximum load. Load that is too high can turn the test into a stress test and obscure cumulative bugs that happen under normal operating conditions. Conversely, load that is too low may fail to trigger the execution paths, resource contention, or background tasks that need to be observed.

## 3. Defining Objectives and Hypotheses Before Running

Start with concrete questions that the test needs to answer. For example:

- Does heap memory stabilize after multiple load and garbage collection cycles?
- Does the number of database connections grow with the number of processed transactions?
- Can workers clear the backlog after peak hours?
- Do p95/p99 latencies drift upward even when incoming traffic remains constant?
- Do periodic aggregation or backup jobs cause primary user journey SLOs to be breached?
- After continuous execution, can the system stop taking load, drain remaining work, and return to a normal baseline state?

A good hypothesis specifies the component, condition, signal, and expected outcome. For example:

> When sustaining a representative order placement load for 12 hours, memory after each garbage collection cycle must return to a stable range; the number of open connections must not grow with the total number of processed orders; journey completion rate and p95 latency must remain within the agreed targets.

This is an example of how to write a hypothesis, not a universal threshold for every system. Load levels, duration, and acceptance bounds must be based on product behavior, environment capacity, and business requirements.

Objectives should be divided into three layers:

1. **Service quality:** do completion rate, latency, error rate, and data freshness meet SLIs/SLOs?
2. **Resource health:** are memory, CPU, connections, threads, file handles, I/O, and storage capacity trending toward limits?
3. **Correctness:** are transactions, messages, states, and reconciliation data complete, deduplicated, and consistent?

If you only check resources, the team may miss business logic errors. If you only measure end-to-end SLIs, the team may know the system is slow without identifying which resource is degrading. All three layers must be correlated.

## 4. Choosing a Duration Long Enough to Expose Issues

There is no single fixed duration suitable for all soak tests. Running for one hour may suffice to catch fast connection release bugs, but not to observe daily jobs, log rotation, or data synchronization cycles. Running for multiple days may also be unhelpful if the load is unrepresentative or the test data does not exercise critical code paths.

Select the duration based on:

- **Expected accumulation rate:** if a leak occurs in small amounts per transaction, enough transactions are needed for the trend to rise above measurement noise.
- **Operational cycles:** including hourly, daily, or weekly jobs that can impact resources and latency.
- **Time to reach steady state:** the system needs a startup phase, cache warm-up, or worker ramp-up before measuring the steady-load portion.
- **Detection latency:** a failure may only appear after tokens expire, caches expire, idle connections are closed, or data reaches a partitioning trigger threshold.
- **Reproducibility:** the environment, data, and execution schedule must allow observing the required number of cycles.
- **Cost and risk:** balance time, resources, and test scope against the value of the hypothesis.

A simple rule of thumb: the test duration should be longer than the largest cycle or accumulation period the team wants to verify, while allowing sufficient time for pre-load stabilization and post-load recovery observation. This is a planning guideline, not a substitute for understanding the system.

Examples:

| Issue to detect | Duration/conditions to account for |
|---|---|
| Unreleased connections | Sufficiently large number of requests and connection open/close cycles |
| Slow memory growth | Multiple load and garbage collection cycles; observe trend after each cycle |
| Log rotation | At least one log rotation cycle in the test environment |
| Data aggregation tasks | Run across actual scheduled milestones and check resource contention |
| Token or session expiration | Include expiration time and refresh behavior |
| Backlog accumulation | Sustain long enough to compare ingestion rate and processing rate |
| Backup or maintenance tasks | Include the scheduled run and the time for the system to return to normal state |

If an important cycle cannot be covered, document that limitation explicitly in the results. Do not conclude that the system is long-term stable from a short run that omits periodic events.

## 5. Designing a Long-Running Workload Profile

A workload profile describes how users and the system generate work throughout a test run. A good profile must represent journey distribution, request rates, think times, data, and background tasks.

### 5.1 Selecting Journeys and Transaction Ratios

Do not simply repeat a single fast endpoint over and over. Choose meaningful journeys with ratios close to production operations:

- data reads and lookups;
- transaction creation or updates;
- payment processing or external dependencies in a simulated environment;
- queue-based background tasks;
- reporting or aggregation queries;
- write operations that require reconciliation.

Specify the percentage of each type. For example, 70% lookups, 20% updates, and 10% transaction creation is only a hypothetical profile; use approved behavioral metrics or product models to select realistic ratios.

### 5.2 Selecting a Load Model

There are two common approaches:

- **Arrival-rate load:** generates a fixed number of new journeys per second/minute. This keeps incoming work steady so processing capacity can be observed.
- **Concurrency-based load:** maintains a fixed number of active sessions or users. This simulates a group of users holding sessions and interacting continuously.

Document the model used explicitly, because the same number of concurrent users can generate vastly different traffic depending on think time and behavior. Under a concurrency model, rising latency can reduce the request generation rate, which can mask a saturated system.

### 5.3 Combining Steady and Cyclic Load

Real systems rarely receive completely flat traffic. A long-running profile may include:

1. **Warm-up:** gradually increase load to initialize caches, connection pools, and workers.
2. **Steady state:** maintain representative load to measure baseline trends.
3. **Peak window:** simulate peak hours at defined levels.
4. **Quiet window:** reduce load to observe resource release and backlog draining.
5. **Scheduled workload:** run background tasks such as reporting, synchronization, or cleanup on schedule.
6. **Recovery observation:** stop or reduce load to verify whether the system returns to a stable state.

Not every test requires all phases. Select the phases that serve the hypothesis and document when each occurs.

### 5.4 Plan Configuration Template

The YAML snippet below is a plan description template, not a directly executable configuration for a specific tool. Values must be replaced with parameters agreed upon for the test environment.

```yaml
test:
  name: order-service-endurance
  objective: detect_resource_growth_and_latency_drift
  duration: "<duration covering target operational cycles>"
  environment: "<dedicated test environment>"
  workload:
    model: arrival_rate
    warmup: "<ramp-up period>"
    steady_rate: "<representative request rate>"
    peak_windows:
      - schedule: "<approved peak window>"
        rate: "<peak request rate>"
    journey_mix:
      read: "<percentage>"
      update: "<percentage>"
      create: "<percentage>"
  observations:
    interval: "<sampling interval>"
    metrics:
      - journey_completion_rate
      - end_to_end_latency_p95
      - error_rate
      - memory_after_gc
      - active_connections
      - queue_oldest_message_age
  stop_conditions:
    - "<journey SLO safety limit>"
    - "<resource safety limit>"
    - "<data_integrity violation>"
  evidence:
    - metrics_export
    - structured_logs
    - representative_traces
    - reconciliation_report
```

This template highlights the details that need alignment: objective, duration, workload, signals, stop conditions, and evidence. Store the configuration version alongside the run ID so different runs can be compared.

## 6. Preparing the Environment and Data

A long-running test can alter system state significantly. Before starting, verify that the environment and data are ready.

**Environment:**

- resource configurations, instance counts, connection limits, and software versions match the objective;
- clock synchronization across load generators, services, databases, and observability systems;
- verify disk capacity and storage locations for logs, metrics, traces, and test results;
- ensure load generators have enough capacity so they do not become a bottleneck;
- verify that background jobs, backup schedules, and external integrations are simulated or permitted in the test environment;
- define procedures to stop load, halt jobs, and restore the environment.

**Data:**

- use test data with size and distribution close to production operations;
- prepare sufficient data diversity to avoid looping over a tiny dataset that makes caches behave unrealistically;
- define rules for refreshing, cleaning up, or retaining data after each run;
- use idempotency keys and dedicated transaction IDs to identify retries and avoid unintended transactions;
- prepare mechanisms to reconcile records, messages, and background processing outcomes;
- mask or synthesize sensitive data according to environment policy.

Determine beforehand whether data will grow unbounded throughout the test or be cleaned up periodically. If the test specifically evaluates data growth, monitor disk usage and the impact on indexes, queries, partitioning, and backups. If data is cleaned periodically, record the schedule and resource cost of the cleanup task.

## 7. Monitoring Throughout the Run

Do not take dashboard snapshots only at the start and end. Collect time-series data to see when degradation begins and how signals relate to one another.

### 7.1 Journey-Level Metrics

Track at least:

- successful journey completion rate;
- p50, p95, and p99 end-to-end latency;
- error rate, timeout rate, and transactions in an indeterminate state;
- delay from event emission until background processing finishes;
- counts of missing, duplicate, or unreconciled transactions.

SLIs/SLOs must be clearly defined. For example, "success" might require an order to be persisted and queryable, rather than merely returning an HTTP 2xx status. For asynchronous tasks, define the completion deadline acceptable to the user or business.

### 7.2 Resource and Component Metrics

| Component/Resource | Metrics to monitor | Signs of long-term degradation |
|---|---|---|
| Runtime/memory | Heap, RSS, memory after GC, pause time | Post-GC baseline rises continuously; pauses grow longer |
| CPU | CPU usage, throttling, run queue | CPU increases while throughput stays flat or drops |
| Connections | Active/idle connections, connection churn, pool wait | Open connections grow or pool wait times lengthen |
| Threads/tasks | Thread count, wait queue, worker utilization | Threads increase, workers stay continuously busy, tasks queue up |
| File/socket handles | Open handle count, file/socket open errors | Handle count grows over time or approaches limits |
| Database | Query latency, lock wait, connections, disk I/O, replica lag | Queries slow down, locks increase, replicas fall behind |
| Queues | Depth, oldest message age, publish/consume rate, redelivery | Backlog grows across multiple cycles |
| Storage/logs | Disk usage, log growth, index size, write latency | Usage approaches limits, write latency increases |
| Observability system | Metric ingestion, log volume, dropped spans | Telemetry is dropped or the observability pipeline itself overloads |

Metrics should be labeled by instance or workload at an appropriate granularity for comparison. When using aggregated metrics, retain the ability to drill down per instance: a single leaking node can be masked by cluster-wide averages.

### 7.3 Tracking Periodic Events

Record the execution timestamps of:

- backups, snapshots, and integrity checks;
- compaction, vacuum, index maintenance, or data cleanup tasks;
- log rotation and retention policies;
- token refreshes, session expirations, or certificate rotations;
- autoscaling, restarts, deployments, or configuration changes;
- batch jobs, reports, syncs, and reconciliation tasks.

Correlate event timestamps with latency, error rate, and resource usage. If performance drops exactly when a backup runs, determine whether this behavior is acceptable, requires rescheduling, or needs resource isolation.

## 8. Analyzing Signs of Cumulative Degradation

The key to soak/endurance testing is trends. A high value at a single point in time is insufficient to prove a leak; a flat chart is also insufficient to prove stability if the load or work volume dropped.

### 8.1 Memory Leaks

Observe memory usage over time, especially the level after the runtime performs garbage collection if applicable. If the post-GC baseline rises across multiple cycles under equivalent load and input data, investigate retained object references, unbounded caches, or unreleased buffers.

Distinguish between:

- **Growth during warm-up:** may be caches or pools warming up.
- **Periodic oscillation:** may be normal allocation and deallocation.
- **Gradually rising baseline:** may indicate a leak or unbounded data/cache growth.
- **Sudden spikes:** may be caused by batch jobs, abnormal load, or configuration changes.

Do not conclude a leak solely from rising RSS; the runtime may retain allocated memory regions for reuse. Combine heap/GC metrics, allocation profiles, or snapshots where permitted, and correlate with transaction counts.

### 8.2 Connections, Threads, and Handles

Compare open resource counts against request rates, worker counts, and processed transactions. If open connections rise over time while load stays steady, inspect error paths that fail to close connections, timeouts that do not release resources, misconfigured pools, or background tasks holding connections too long.

Monitor both counts and wait times. A pool may not be exhausted yet, but increasing connection acquisition wait times signal shrinking headroom.

### 8.3 Queues and Throughput

Compare publish/arrival rates with consume/completion rates. If the incoming rate stays higher than the processing rate over an extended period, backlog will grow. If throughput drops over time despite constant worker counts and load, inspect resources, locks, retries, dependency latency, and data distribution.

Oldest message age often reveals business impact better than raw queue depth. A queue with many fresh messages processed quickly can be less severe than a small queue with old messages stuck inside.

### 8.4 Latency and Error Rates

Plot p95/p99 per time window alongside request rate, error rate, and saturation. If latency drifts upward under constant load, compare traces from early and late windows to identify which spans changed. If only p99 increases, a small subset of requests may be affected by locks, retries, or background tasks.

### 8.5 Storage Capacity and Data

Track the growth rate of tables, indexes, logs, temporary files, and backups. Check query performance as data grows, backup durations, restore times, and remaining disk space. Ensure test data does not create an unrealistic growth pattern distinct from production.

## 9. Ensuring Data Correctness Over Long Runs

A long run creates many opportunities for retries, concurrent processing, and late-arriving events. Therefore, verify end-to-end integrity, not just total request counts.

For each transaction type, determine:

- number of valid requests sent;
- number of transactions confirmed at the source system;
- number of transactions completed in background steps;
- number of messages processed, pending, retried, or routed to dead-letter queues;
- number of duplicate, missing, or indeterminate transactions;
- reconciliation rules and acceptable deadlines for asynchronous processing.

For example, with orders: every test transaction ID must map to at most one valid order per business rules; payment status must match order status; inventory and emitted events must reconcile. If a notification is delayed, the order must still exist and the event must be compensated according to policy.

Run data checks at periodic checkpoints and at the end of the run. A final check alone can miss transient discrepancies that later disappeared or were overwritten; periodic checks help pinpoint when an issue began.

## 10. Procedure for Executing a Soak/Endurance Test

An applicable procedure includes:

1. **Finalize objectives:** state the hypothesis, journeys, components, SLIs/SLOs, and cumulative issues to detect.
2. **Select duration:** cover enough operational cycles or accumulation time required by the hypothesis.
3. **Prepare environment:** verify configuration, resources, clocks, load generators, monitoring, data, and stop procedures.
4. **Measure baseline:** capture signals under normal load before starting the long run.
5. **Warm up the system:** ramp load as planned, mark the warm-up phase, and exclude it from steady-state analysis.
6. **Sustain the workload profile:** maintain planned rates and journey mixes; record all deviations or operational events.
7. **Monitor periodically:** inspect dashboards, alerts, logs, sample traces, resources, and reconciliation results on a defined schedule.
8. **Handle anomalies:** record timestamps, collect evidence, and decide whether to continue or stop based on agreed criteria; never silently change load or configuration.
9. **Terminate and drain:** stop load generation, allow the system to clear remaining work within limits, and measure the post-load state.
10. **Reconcile and analyze:** compare baseline, warm-up, steady state, peak windows, and recovery phases; evaluate SLOs, resource trends, and data correctness.
11. **Report:** document results, limitations, events observed, evidenced root-cause hypotheses, residual risks, and follow-up actions.

If a configuration adjustment must be made mid-run, record the exact timestamp, old/new values, reason, and operator. Results before and after the change must be analyzed as separate phases; otherwise, the team may mistake mid-run intervention for natural system behavior.

## 11. Stop Conditions and Evaluation Criteria

A long-running test requires stop conditions to protect the environment, data, and dependent services. Define limits, authorized personnel to stop the test, and procedures to return the system to a safe state beforehand.

Example categories of stop conditions:

- Journey SLIs breach safety limits or error rates reach a defined threshold.
- CPU, memory, disk usage, connection pools, or queue age hit protective thresholds.
- Missing, duplicate, or invalid-state transactions exceed policy limits.
- External dependencies or shared environments are impacted beyond scope.
- Load generators, observability systems, or test data become unreliable.
- Unplanned environment changes render results uninterpretable.

Pass criteria should be agreed upon in advance. Example criteria may include:

| Category | Evaluation question |
|---|---|
| SLIs/SLOs | Did completion rates, latencies, and errors stay within targets across all measurement windows? |
| Resource trends | Did baseline levels of memory, connections, threads, handles, and storage remain stable? |
| Processing capacity | Did throughput match incoming load and did backlogs clear within deadlines? |
| Data | Were transactions and messages complete, deduplicated, and reconcilable? |
| Periodic events | Did backups, batches, rotations, or maintenance cause degradation beyond limits? |
| Post-load | Did the system drain remaining work and return to a stable state within an acceptable time? |
| Evidence | Are there sufficient metrics, logs, traces, timelines, and reconciliation reports to verify conclusions? |

Do not apply a single generic resource threshold across all products. Define thresholds based on capacity, headroom, service targets, and approved operational limits.

## 12. Example: Long-Running Test for an Order Service

Suppose an order service must maintain order intake capacity during business hours while processing background tasks. The team hypothesizes that after several hours of representative load, connection counts and queue age will not grow continuously, and the order completion rate will remain within SLO.

**Design:**

- Select a dedicated test environment configured close to the target environment.
- Create a mixed profile comprising order lookups, order creation, status updates, and background message processing.
- Ramp load gradually, hold steady state, simulate a peak window, and then reduce load to observe draining.
- Run through selected periodic tasks, such as report aggregation and test data cleanup.
- Attach unique transaction IDs to reconcile orders, simulated payments, inventory, and messages.

**Observations:**

| Signal | What to look for |
|---|---|
| Order creation success rate | Does it decline over time or after a periodic task? |
| API and journey p95/p99 | Does it rise under constant load; which spans take extra time? |
| Memory after GC | Does it return to the baseline zone after each cycle? |
| Connection pool | Do active connections, wait times, and connection churn grow steadily? |
| Queue oldest age | Does it stay within limits and drop after peak hours? |
| Retries and dead-letter | Do failed messages or repeated retries accumulate? |
| Reconciliation data | Does each transaction ID have a consistent, non-duplicated outcome? |

**Analysis of a hypothetical symptom:** after several hours, queue depth increases slightly, but oldest message age rises continuously while the API still responds quickly. This indicates the API accepts work faster than workers can finish it. Opening traces and worker metrics reveals that processing time per message is increasing alongside database lock wait time. The test fails even though API latency still looks good, because business processing is slowing down and risks missing processing deadlines.

After stopping load generation, the team monitors draining. If the backlog does not shrink or continues growing, investigate insufficient processing capacity or stuck tasks. At completion, the team reconciles order counts, simulated payment statuses, inventory, and messages to verify there are no missing or duplicate transactions.

Numerical values in this example are illustrative. Actual conclusions must rely on SLOs, representative loads, and limits agreed upon by the system owners.

## 13. Result Analysis and Reporting

The report should answer what was tested, how the system behaved, what evidence supports the conclusions, and what limitations remain.

A useful report structure:

| Section | Content |
|---|---|
| Objective | Hypothesis, journeys, and risks to detect |
| Environment | Version, configuration, resources, data, and dependencies |
| Workload profile | Load model, journey ratios, duration, warm-up, and cycles |
| Baseline | Initial SLIs/SLOs, resources, backlog, and data state |
| Execution log | Load timeline, periodic events, alerts, failures, and interventions |
| Results | Trends in latency, error rate, throughput, resources, and queues |
| Correctness | Reconciliation of transactions, messages, states, and data |
| Post-load | Drain behavior, recovery time, and remaining work |
| Conclusion | Pass/fail against criteria, evidenced causes, limitations, and next steps |

Attach time-series charts sharing a common time axis for request rate, SLIs, latency, error rate, saturation, queue age, and periodic events. Explicitly mark any telemetry gaps, configuration changes, or restarts so readers do not misinterpret trends.

If an anomaly is detected without an identified root cause, record it as a hypothesis for investigation. Do not label an issue a "memory leak" merely because memory increased; state the observed signals, checks performed, and missing evidence.

## 14. Common Mistakes

- **Running too short:** failing to cover periodic cycles or failure accumulation times. Choose duration based on hypotheses and operational cycles.
- **Using unrepresentative load:** repeating only a single API or a small dataset. Simulate realistic journey mixes, think times, and data distributions.
- **Confusing soak tests with stress tests:** continuously exceeding capacity may only prove load limits. Keep target load aligned with endurance testing goals.
- **Watching only CPU and RAM:** overlooking connection pools, threads, file handles, queue age, disk usage, and data correctness. Monitor both resources and business outcomes.
- **Having no baseline:** not knowing when the system started degrading. Measure before load and mark the warm-up phase.
- **Comparing only start and end points:** losing track of when errors and periodic tasks occurred. Store time-series metrics and an event timeline.
- **Skipping data validation:** successful requests do not guarantee completed transactions. Reconcile records, messages, and business states periodically.
- **Ignoring the post-load phase:** backlogs or resources may not recover on their own. Monitor draining and time to return to steady state.
- **Unrecorded configuration changes:** making results unexplainable or irreproducible. Log every intervention and split analysis into separate phases.
- **Overgeneralizing conclusions:** a single run does not cover every cycle and production condition. Clearly state limitations, loads, duration, and events actually tested.

## 15. Completion Checklist

Before concluding a soak/endurance test, confirm that:

- [ ] Objectives and hypotheses clearly state the cumulative issues to detect.
- [ ] Usage of soak/endurance terminology and test scope is agreed upon.
- [ ] Duration covers the cycles or accumulation periods required by the hypothesis.
- [ ] Workload profile reflects journeys, transaction mixes, think times, and background tasks.
- [ ] Environment, load generators, data, clocks, and observability systems are verified.
- [ ] Baseline, warm-up, and phase timestamps are recorded.
- [ ] Journey-level and component-level metrics are collected throughout.
- [ ] Trends in memory, connections, threads, handles, queues, latency, errors, and storage are analyzed.
- [ ] Periodic tasks and operational events are logged and correlated.
- [ ] Data and messages are reconciled during and after the run.
- [ ] Stop conditions, drain procedures, and post-load recovery criteria are defined.
- [ ] Conclusions are tied to SLIs/SLOs, evidence, limitations, and follow-up actions.

## Conclusion

Soak testing and endurance testing evaluate whether a system can sustain service quality under continuous operation. A valuable test requires representative load, sufficient duration to cover key cycles, a clear baseline, and visibility into both resource trends and business outcomes. By combining SLIs/SLOs, component metrics, data checks, and post-load observation, teams can detect cumulative degradation, establish operational limits, and produce evidence-backed conclusions on long-term stability.
