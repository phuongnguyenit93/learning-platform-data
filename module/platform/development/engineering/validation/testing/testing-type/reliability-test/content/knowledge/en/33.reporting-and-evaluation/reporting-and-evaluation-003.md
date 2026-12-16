# User, Data, and Resource Outcomes Across Each Phase

## Lesson Objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), a scenario may progress through multiple phases: pre-fault baseline, load generation, fault injection, degradation, fault removal, recovery, and post-recovery stabilization. Looking only at a single aggregate chart or overall success rate obscures what users actually experienced, whether data was lost or corrupted, and which resources approached their limits.

This lesson guides how to evaluate results phase by phase using three interconnected perspectives: user outcomes, data state, and resource utilization. The focus is on choosing appropriate metrics and denominators, segmenting the timeline, comparing against baseline, detecting cumulative effects, reconciling data, and proving the system has recovered. A phase is fully evaluated only when you know which requests users saw accepted, which data was truly committed or needs reconciliation, and which resources created bottlenecks.

After this lesson, you can:

- Divide a test run into phases with clear start and end milestones.
- Evaluate user experience via completion rates, latency, errors, and business states.
- Evaluate data via completeness, correctness, consistency, freshness, and side effects.
- Evaluate resources via CPU, memory, GC, threads, connections, queues, disk, and network.
- Select denominators and segment metrics to avoid masking failures during short phases.
- Compare baseline, fault, degradation, and recovery using identical metric definitions.
- Distinguish load generator failures, environment failures, and failures of the system under test.
- Reconcile unknown transactions, duplicate data, missing data, and unprocessed events.
- Assess recovery time, backlog drain, SLIs/SLOs, and RTO/RPO.
- Produce a report verifiable from metrics, logs, traces, and data evidence.

## 1. Three Perspectives to Evaluate in Every Phase

A reliability test does not merely ask whether the system returned HTTP 200. You must know what outcomes users received, what final state data reached, and how the system consumed resources.

### 1.1 User Outcomes

The user perspective answers:

- Were users able to start the journey?
- Did the journey complete within the committed deadline?
- Was the outcome business-correct?
- If functionality degraded, was the status communicated honestly?
- Were rejected requests distinguished from accepted requests?
- Did users have to retry or repeat actions multiple times?

Common metrics:

| Metric | Meaning |
|---|---|
| Request/operation rate | Number of requests or business operations submitted per unit of time |
| Business completion rate | Proportion of journeys completing accurately per business conditions |
| Availability | Proportion of eligible requests served per the SLI definition |
| Latency p50/p95/p99 | Response time at percentiles |
| Error rate | Failure rate by error type and journey |
| Timeout rate | Proportion of requests exceeding wait limits |
| Rejection rate | Proportion of requests rejected prior to acceptance |
| Degraded response rate | Proportion of responses returned in degraded mode |
| Unknown outcome rate | Proportion of operations whose final outcome cannot be determined |
| Retry burden | Number of retries a user or client had to perform per journey |

A request returning 2xx is not necessarily a business success. For example, an order creation API may return accepted because it enqueued the request, while the order is not yet confirmed. SLIs must explicitly define which states count as completed.

### 1.2 Data State

The data perspective answers:

- Do all confirmed transactions exist completely?
- Are any records missing, duplicated, or partially written?
- Do states across databases, brokers, caches, and external systems match?
- Is data in the right order and at the right version?
- Are results fresh within business bounds?
- Did any timed-out operations actually commit?
- Were accepted messages and jobs processed or reconciled?

Metrics and checks may include:

- counts of accepted, committed, rejected, expired, and unknown operations;
- record counts before/after the fault;
- unique business ID counts;
- duplicate counts and missing record counts;
- counts of rolled-back transactions or transactions requiring reconciliation;
- checksums, versions, sequences, and watermarks;
- pending, processed, retried, and dead-letter message counts;
- replication lag and recovery point;
- freshness of caches, indexes, or read models;
- counts of side effects executed in external systems.

Do not rely solely on application logs to assert that data committed. Logs may be written before or after a transaction, lost during an outage, or fail to reflect external system outcomes. Reconcile against authoritative data sources.

### 1.3 System Resources

The resource perspective answers:

- Does the system still have headroom or is it near saturation?
- How long are slow requests holding threads, connections, or locks?
- Are queues growing continuously?
- Does memory rise over time or fail to drop after the fault?
- Are storage and network creating bottlenecks?
- Are resources released after timeouts, cancellations, and restarts?
- After recovery, does the backlog drain without triggering a secondary overload?

Metric groups:

| Resource Group | Metrics to Inspect |
|---|---|
| CPU | utilization, run queue, throttling |
| Memory | heap, RSS, memory limit, allocation rate |
| Garbage collection | pause duration, frequency, allocation pressure |
| Thread | active, blocked, waiting, rejected tasks |
| Connection | pool active/idle/pending, acquisition timeout |
| Queue | depth, oldest age, wait time, drain rate |
| Database | active transactions, lock waits, connections, query/commit latency |
| Storage | capacity, inodes, IOPS, throughput, fsync/write latency |
| Network | throughput, packet loss, retransmissions, connection resets |
| Broker | consumer lag, partition backlog, disk usage, publish/consume rate |

High utilization does not automatically mean system failure. Cross-reference against limits, latency, throughput, and continued serving capacity. Conversely, low average utilization can hide saturation in a specific pool or partition.

## 2. Dividing the Timeline into Comparable Phases

Each run needs explicit time boundaries. Do not split phases by gut feel or by inspecting charts and picking convenient segments.

### 2.1 Reference Phases

| Phase | Purpose | What to Verify |
|---|---|---|
| Setup | Prepare environment and data | Correct version, config, dataset, fault target, and telemetry |
| Warm-up | Warm runtime, connection pools, and caches | Initialization effects subside prior to measurement |
| Baseline | Measure fault-free state | Workload is stable and baseline metrics are captured |
| Load ramp | Ramp load per profile | Offered load and achieved load match plan |
| Fault activation | Start the fault | Fault is actually applied with a marker |
| Fault hold | Sustain fault alongside workload | User, data, and resource impacts |
| Degradation/containment | Evaluate protective mechanisms | Admission control, retries, breakers, fallbacks, and load shedding |
| Fault removal | Remove the fault | Fault injector confirms error condition is cleared |
| Recovery | System recovers under load | Queue drain, latency, data reconciliation, and resource release |
| Steady after recovery | Measure post-recovery steady state | SLIs/SLOs and resources return to acceptable bounds |
| Cleanup | Conclude the experiment | No lingering faults, load, or unprocessed test data |

Not every scenario requires every phase. However, baseline, fault window, and recovery observation generally must be separated if the goal is evaluating recovery.

### 2.2 Markers for Each Phase

Use timestamps or event markers to record:

- test run ID;
- stage name;
- stage start/end;
- fault ID and target;
- fault intensity or fraction of affected requests;
- workload profile;
- application version and configuration;
- routing or concurrency changes;
- human or automation confirming stage transitions.

Synchronize clocks across load generators, fault injectors, applications, databases, and the observability platform. If clocks drift apart, timelines may erroneously show errors appearing before faults or recovery starting before fault removal.

Record markers centrally in the observability system or test orchestrator. If per-host logs must be used, record timezones and clock offsets to normalize during analysis.

### 2.3 Identifying Steady Intervals

Not every moment of a phase represents steady state. When transitioning from baseline to fault, a brief interval reflects the transition. Right after fault removal, queues and retries still persist.

You can classify intervals as:

- **Transition interval:** state-transition window, kept separate for analysis.
- **Steady interval:** sufficiently stable window for comparing metrics.
- **Recovery interval:** window while backlogs and resources return to normal.
- **Terminal interval:** final phase used to confirm pass or fail state.

Do not exclude transition intervals from the report. They can contain short, high-impact failures such as timeout bursts, rejected requests, or duplicate consumer processing. Separate them only to avoid diluting steady-state averages.

## 3. Designing Phase-by-Phase Result Tables

A good report keeps identical metric definitions across phases. If baseline calculates success by request while the fault phase calculates success by business transaction, the two rates cannot be compared directly.

### 3.1 Three-Perspective Matrix

| Phase | User | Data | Resource |
|---|---|---|---|
| Baseline | Baseline completion, latency, errors, and rejections | Baseline records/transactions, checksums, watermarks | Baseline CPU, memory, pools, queues, storage |
| Load ramp | Completion by load level, latency as load rises | Commit, duplicate, and pending rates | Resource growth, queuing, saturation |
| Fault hold | Timeouts, degraded responses, affected journeys | Commit/rollback/unknown, partial data, event backlog | Pool exhaustion, queue age, CPU, I/O |
| Containment | Shed/rejected requests, fallbacks, still-working features | Accepted/rejected, undetermined data, side effects | Circuit breakers, admission, concurrency, and headroom |
| Recovery | Completion recovery, latency, user wait time | Reconciliation, replay, missing/duplicates, consistency | Backlog drain, resource release, replica lag |
| Steady after recovery | SLIs/SLOs restored, accurate journey completion | Invariants, checksums, and final state | Resources return to baseline or new steady level |

This table should be broken down by journey and dependency. Do not lump all APIs together if the fault affects only one function.

### 3.2 Quantitative Report Example

| Stage | Offered ops | Completed accurately | Rejected | Timeout | Unknown | p95 latency | Queue oldest age |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 30,000 | 29,970 | 10 | 5 | 0 | 180 ms | 0.4 s |
| Fault hold | 30,000 | 23,400 | 4,500 | 1,700 | 300 | 1,800 ms | 42 s |
| Recovery | 30,000 | 28,900 | 500 | 120 | 40 | 420 ms | 8 s |
| Steady after recovery | 30,000 | 29,960 | 20 | 5 | 0 | 190 ms | 0.6 s |

The figures above illustrate presentation format only. In an actual report, specify duration, units, data sources, and the definition of “completed accurately.” Do not sum overlapping groups; for example, timeouts may overlap with errors and unknowns.

### 3.3 Segmenting by Journey

If an API supports multiple journeys, report separately for:

- login;
- data lookup;
- transaction create/update;
- payment;
- asynchronous processing;
- reporting or secondary features.

An aggregate SLI can look healthy because most requests are read-only while a critical write journey fails completely. Report both aggregates and critical business groups.

## 4. Evaluating User Outcomes in Each Phase

Users care about accurate and timely completion. HTTP status codes are only one signal.

### 4.1 Classifying Outcomes

For each operation, determine its final state:

- **Completed:** business logic finished with supporting evidence.
- **Accepted/pending:** request stored durably but not yet completed.
- **Rejected:** not accepted; caller knows to handle or notify.
- **Failed:** operation processed but failed per contract.
- **Degraded:** bounded result or explicitly disclosed fallback returned.
- **Unknown:** final side effect or commit state not yet determined.
- **Expired/cancelled:** expired or cancelled per rules.

Do not fold accepted/pending into completed. Do not treat degraded as success if substitute data fails to satisfy business conditions.

### 4.2 Keeping Denominators Consistent

For example, success rate may be calculated over requests sent, requests received by the system, accepted operations, or completed business transactions. Each denominator answers a different question.

Explicitly record:

- planned arrivals;
- requests actually sent by the load generator;
- requests received by the server;
- accepted requests;
- accurately completed operations;
- rejected requests;
- unknown outcomes.

If success is computed solely over server-received requests, requests dropped before ingress or skipped by the load generator vanish from the denominator. The report must disclose what remained unobserved.

### 4.3 Latency and Deadlines

Measure latency for each phase and journey:

- time from scheduled arrival to actual send;
- client-to-server time;
- server processing time;
- queue wait time;
- downstream dependency time;
- end-to-end time to final outcome.

For asynchronous work, when the API returns accepted is not business completion time. Measure from acceptance until job completion.

Report p50/p95/p99 and timeouts. Means can hide tail latency. If a request times out, do not drop it from experience analysis simply because it lacked a successful response.

### 4.4 Impact of Fallbacks and Degradation Notices

During faults, the system may return fallbacks or enter degraded mode. Verify:

- whether users know data is temporary, incomplete, or stale;
- whether the journey can proceed;
- whether critical functions are properly gated;
- whether responses inadvertently confirm a transaction as succeeded;
- whether users can look up status afterward;
- whether subsequent user actions could trigger duplicate side effects.

For instance, recommendations can temporarily be unavailable without blocking checkout. Conversely, an unverified payment must never be displayed as succeeded.

## 5. Evaluating Data in Each Phase

Data must be reconciled across the test lifecycle. Checking only once at the end can miss when data became corrupted or overwritten.

### 5.1 Establishing a Data Baseline

Before the fault, record:

- business ID sets or test ID ranges;
- record counts by status;
- checksums or hashes per dataset;
- versions/sequences/watermarks;
- pending and processed message counts;
- outbox/inbox states;
- replication position;
- business invariants;
- external transaction references if applicable.

Use identifiable test data and avoid mixing with out-of-scope data. Store the baseline somewhere unaffected by the fault target.

### 5.2 Tracking Commits, Rollbacks, and Unknowns

During the fault window, classify operations by evidence:

| Data State | How to Verify |
|---|---|
| Commit confirmed | Transaction ID or record with confirmed final state |
| Rolled back | No business change and transaction confirmed rolled back |
| Accepted but pending | Durable record/outbox/job exists, no final outcome yet |
| Unknown | Caller lost response or side effect undetermined |
| Partial | Partial data/side effect occurred without completing the full journey |
| Duplicate | Multiple records or side effects sharing one operation key |
| Missing | Operation confirmed yet corresponding data not found |

Do not infer a rollback just because the client received a timeout. For writes, timeouts can happen after the database or provider already committed.

### 5.3 Checking Completeness

Reconcile accepted operations against terminal states:

\[
N_{\text{accepted}} =
N_{\text{completed}} +
N_{\text{failed-final}} +
N_{\text{cancelled}} +
N_{\text{pending}} +
N_{\text{unknown}}
\]

This equation applies only when categories are mutually exclusive and cover the exact same operation scope. If other states exist, add them explicitly. The goal is to account for every accepted operation so none vanish from the report.

For relational data, verify:

- record counts;
- primary/foreign keys;
- unique constraints;
- sum of quantities or monetary amounts;
- parent/child relationships;
- cross-table states;
- outbox and business records;
- orphan records.

### 5.4 Checking Consistency and Freshness

When multiple replicas, caches, or read models exist, check versions and watermarks. Data may be eventually consistent rather than immediately consistent after a fault. Know the acceptable sync bound and which states are permitted to be served meanwhile.

Check:

- sequences do not regress if monotonicity is required;
- caches do not overwrite newer versions with stale data;
- search indexes have caught up to the watermark;
- event replay does not skip partitions;
- object versions and checksums match metadata;
- replica lag returns within bounds.

If the business permits stale reads, the report must state maximum staleness and which journeys are affected.

### 5.5 Reconciling External Side Effects

For payments, emails, shipping, or partner APIs, internal data is insufficient to verify outcomes. Use external transaction IDs, idempotency keys, webhooks, or partner reports to determine side effects.

Separate charged, uncharged, and undetermined states. Do not blindly resend unknown operations just to reduce the unknown count. Reconciliation requires auditing, idempotency, and source evidence.

## 6. Evaluating Resources in Each Phase

Resource metrics must be read alongside user and data outcomes. For example, 95% CPU may reflect healthy load if throughput meets expectations and latency stays within SLO; 40% CPU can still indicate an outage if a connection pool is exhausted or a queue is stuck.

### 6.1 CPU and Throttling

Monitor utilization, run queues, throttling, and per-process/container CPU. Distinguish:

- CPU busy doing useful workload processing;
- CPU elevated due to retries or loops;
- CPU low because threads are waiting on I/O;
- CPU constrained by quotas or cgroups;
- a single saturated node masked by a low cluster average.

Compare CPU against throughput and latency. If CPU rises without increasing completed throughput, the system may have hit saturation or unproductive retry work.

### 6.2 Memory and Garbage Collection

Track heap, RSS, memory limits, allocation rates, GC frequency, and pauses. In soak or fault tests, watch for:

- steady heap growth over time;
- queues retaining unreleased objects;
- memory failing to drop after backlog drain;
- lengthening GC pauses;
- OOM kills or container restarts;
- growing direct buffers or native memory.

Record memory before, during, and after the fault. A system might survive fault hold without OOM yet keep leaking memory and fail after the fault ends.

### 6.3 Threads, Connections, and Locks

Track active/blocked/waiting threads, pool utilization, pending acquisitions, timeouts, and lock waits. When a dependency slows down, callers may hold threads and connections longer than usual.

Assess:

- whether pools hit max capacity;
- connection acquisition wait times;
- threads blocked on I/O or locks;
- whether timeouts release permits/connections;
- whether transactions still hold locks after client timeouts;
- whether pools return to normal levels after recovery.

### 6.4 Queues and Backlogs

Monitor depth, oldest age, arrival rate, completion rate, retry rate, and estimated drain time. A queue may grow during a fault while remaining within capacity. Determine whether the system can drain the backlog while continuing to accept new traffic.

If post-fault service rate does not exceed arrival rate, the backlog will not shrink. The report must state drain capacity and recovery time.

### 6.5 Storage and Network

Monitor disk capacity, inodes, IOPS, throughput, fsync latency, queue depth, packet loss, retransmissions, and network saturation. Faults can inflate logs/WALs, retries can add network traffic, or cache rebuilds can trigger post-recovery I/O bursts.

Inspect resources on both the target and dependencies. Looking solely at the application can miss storage or network bottlenecks.

## 7. Comparing Baseline, Fault, and Recovery

Comparisons are meaningful only under identical definitions, units, and comparable workloads.

### 7.1 Baseline as Reference Point

Baseline should record:

- workload profile and achieved rate;
- latency percentiles;
- errors and business completion;
- data invariants;
- resource utilization;
- queue depth/age;
- dependency states;
- versions and configuration.

If the baseline is unstable, fault results are hard to interpret. You may need to rerun or mark the test invalid.

### 7.2 Measuring Degradation

Common comparisons:

- how many times higher latency became relative to baseline;
- how many percentage points completion rate dropped;
- how much timeouts/rejections increased;
- how much queue oldest age grew;
- what percentage of limits pools or memory reached;
- how much unknown/partial/duplicate counts rose.

Do not report relative percentages alone. If baseline error rate is near zero, relative increase looks huge despite tiny absolute counts; report both rates and raw counts.

### 7.3 Measuring Recovery

After the fault, inspect:

- when error rate returns within threshold;
- when p95/p99 meets target;
- when business completion recovers;
- when queue age and backlog return within limits;
- when resource pools are released;
- when data is reconciled;
- when replicas and read models catch up.

The system may recover technically before recovering at the business level. For example, APIs return normal responses while a reconciliation backlog remains. Reports must separate these two timestamps.

### 7.4 Avoid Using Averages to Mask Short Failure Windows

A 60-minute run with 2 minutes of severe failure can still show good average latency. Report by phase and by short time windows fine-grained enough to expose the fault. Use histograms or time series at appropriate resolution rather than a single final summary.

## 8. Distinguishing System Failures from Test Tooling Failures

Load generators, fault injectors, and telemetry can all fail. Without checking them, reports can draw false conclusions.

### 8.1 Load Generator

Verify:

- offered rate and achieved rate;
- dropped/skipped arrivals;
- CPU, memory, GC, and network;
- scheduler lag;
- open sockets and connections;
- client-side timeouts;
- response processing overhead.

If the generator failed to produce target load, you cannot conclude the target sustained the intended load.

### 8.2 Fault Injector

Verify:

- fault was applied to the right target;
- start/end timestamps;
- intensity or fraction of affected requests;
- no out-of-scope impact;
- cleanup completed;
- dependency state after fault removal.

If the fault never took effect or cleared early, the run cannot prove the intended fault tolerance.

### 8.3 Telemetry and Clocks

Verify:

- no dropped metric scrapes;
- logs contain sufficient timestamps and correlation IDs;
- trace sampling did not drop all failed requests;
- dashboards share the same timezone;
- clock offsets across generator, target, and dependencies;
- labels did not suffer cardinality explosion;
- metrics were not over-aggregated coarsely.

Missing telemetry right inside the fault window can render results inconclusive. Do not backfill missing data intervals with zero.

## 9. Evaluating Against SLIs/SLOs and Error Budgets

SLIs must describe outcomes meaningful to users or the business. Not every metric is an SLI. CPU and queue depth are usually diagnostic signals; properly defined business completion or latency can serve directly as SLIs.

### 9.1 Building Journey SLIs

Examples:

| Journey | Candidate SLI | Calculation Details to Clarify |
|---|---|---|
| Login | Valid login rate within target time | Exclude invalid-credential requests per definition |
| Account lookup | Rate of returning accurate, complete data | Do not count out-of-bound stale responses as success |
| Order creation | Rate of orders created exactly once and confirmed | Reconcile operation IDs and transactions |
| Payment | Rate of transactions with verified terminal outcomes | Unknown does not count as success |
| Event processing | Rate of events processed within deadline | Measure from accepted to business completion |
| Background reports | Rate of jobs completed within time window | Separate expired, failed, and pending |

### 9.2 Stage-Specific SLOs

SLOs are typically defined over an operational window, though in fault tests you can set stage-specific criteria to evaluate response. For example:

- baseline: latency and completion meet normal targets;
- fault hold: critical functions stay above minimum levels, secondary functions degrade explicitly;
- containment: queues and resources stay within limits;
- recovery: backlog drains and SLIs return within RTO;
- after recovery: no remaining corrupted data or unexplained unknown operations.

These are test scenario criteria and must be distinguished from published production SLOs.

### 9.3 Error Budget

If a fault test is used to assess error budget impact, specify the measurement window and eligible requests. A short test may lack sufficient sample size to infer long-term SLO compliance, yet still prove a specific failure mode or recovery objective.

Do not extrapolate a single short run into monthly availability conclusions. State scope and statistical limits clearly.

## 10. Evaluating RTO and RPO from Phase Outcomes

RTO and RPO must tie to data and journeys, not merely process startup times.

### 10.1 RTO

Measure milestones:

- fault onset;
- detection and alerting;
- containment activation;
- dependency or component recovery;
- service readiness;
- business journey succeeding again;
- SLIs stabilizing within threshold;
- backlog and reconciliation completion.

RTO can be measured from disruption start until the service satisfies the agreed recovery criteria. If the criterion is a business journey, do not stop the clock at a health check.

### 10.2 RPO

Determine:

- last confirmed transaction prior to the incident;
- chosen recovery point;
- last surviving transaction after recovery;
- event offsets/watermarks;
- object versions/checksums;
- unknown operations or operations requiring replay;
- lost data or data requiring regeneration.

If there was zero data loss, provide reconciliation evidence rather than merely writing `RPO = 0`. If RPO differs between the database and broker, report each source.

### 10.3 Stage-by-Stage RTO/RPO Table

| Stage | Data Milestone | Service Milestone | Question |
|---|---|---|---|
| Baseline | Watermark and last transaction | Stable SLIs | What is the starting point? |
| Fault | Last confirmed commit/offset | Disruption begins | Which data was affected? |
| Recovery | Recovery point and replay | Service ready | How far has data been recovered? |
| Business restored | Reconciliation complete | Journey meets SLO | Can serving resume accurately? |

## 11. Result Analysis Workflow

A consistent sequence helps reviewers reconstruct events and avoid concluding from a single chart.

1. Verify test run ID, versions, configuration, and dataset.
2. Check that the load generator met target offered/achieved load.
3. Check that the fault injector generated the right fault and markers.
4. Partition the timeline into phases and transition intervals.
5. Calculate user outcomes using consistent definitions and denominators.
6. Reconcile transactions, messages, events, and external side effects.
7. Check resource utilization and saturation per phase.
8. Compare fault against baseline and recovery against baseline.
9. Identify containment and business restoration timestamps.
10. Measure RTO/RPO and verify reconciliation.
11. Classify outcome as PASS, FAIL, INVALID, or INCONCLUSIVE.
12. Document limitations, evidence, and follow-up actions.

### 11.1 Outcome Classification

- **PASS:** valid workload and fault; user, data, and resource criteria met; recovery evidenced.
- **FAIL:** valid test but one or more criteria violated.
- **INVALID:** load generator fell short, fault did not apply, or test environment drifted, rendering results unusable.
- **INCONCLUSIVE:** signs of impact exist, but data or reconciliation is insufficient to conclude.

A run can meet user latency goals while failing data integrity. For instance, an API responds quickly yet creates duplicate orders. The overall outcome must not be marked PASS simply because latency looked good.

## 12. Comprehensive Example: Dependency Timeout During an Order Journey

Suppose a system receives order requests, checks inventory, and calls a payment provider. The test sustains steady workload, then makes the payment provider time out for an interval.

### 12.1 Baseline

Record:

- count of order operations sent and accepted;
- completed order count;
- verified payment rate;
- journey p95/p99;
- UNKNOWN transaction count;
- database connections, threads, and queues;
- payment dependency latency;
- broker/outbox backlog.

Verify baseline data and business invariants prior to the fault.

### 12.2 Fault Hold

While workload continues:

- measure timeouts and retries per operation;
- classify orders into completed, rejected, pending, and unknown;
- verify the API does not report payment success when unverified;
- inspect idempotency keys and external transaction references;
- monitor connection pools, threads, queues, and circuit breakers;
- verify journeys independent of payment continue serving.

Do not group requests rejected before acceptance with transactions already accepted but lacking a result.

### 12.3 Recovery

After fault removal:

- verify the provider actually recovered;
- sustain workload during the recovery window;
- reconcile UNKNOWN payment operations;
- resume retries within budget and rate limits;
- monitor outbox, queues, and reconciliation backlog;
- verify orders are not created or charged twice;
- measure when p95, completion rate, and queue age return to target.

### 12.4 Three-Perspective Summary

| Phase | User | Data | Resource |
|---|---|---|---|
| Baseline | Orders complete accurately, baseline latency | Order/payment records match | Pools and queues stable |
| Fault hold | Pending/unknown payments communicated accurately | Undetermined external transactions recorded | Retries, pools, and queues within limits |
| Recovery | Order status updated after reconciliation | No lost/duplicate payments or orders | Backlog drains, pools released |
| After recovery | Journey meets SLO | Invariants and reconciliation complete | Resources return to steady level |

Acceptance criteria must encompass final outcomes, not merely responses during the fault window.

## 13. Report Structure Template

The following structure can be used to report a run:

### 13.1 Run Metadata

- Test run ID:
- Objective and hypothesis:
- Application/config version:
- Dataset and workload:
- Offered/achieved load:
- Fault target, intensity, and duration:
- Environment:
- Start/end timestamps:

### 13.2 Phase Table

| Stage | Time | User | Data | Resource | Gate |
|---|---|---|---|---|---|
| Baseline | | | | | |
| Fault activation | | | | | |
| Fault hold | | | | | |
| Containment | | | | | |
| Recovery | | | | | |
| After recovery | | | | | |

Each cell should include values, units, metric sources, and evidence links or IDs. If data is absent, record “not measured” or “not applicable,” never `0`.

### 13.3 Conclusion and Actions

- Overall result: PASS / FAIL / INVALID / INCONCLUSIVE.
- SLIs/SLOs met and missed:
- Affected users/journeys:
- Data requiring reconciliation:
- Resources hitting limits:
- Actual RTO/RPO:
- Verified root cause:
- Evidence limitations:
- Remediation actions and owners:
- Conditions required for rerun:

## 14. Common Pitfalls

- **Reporting only one overall success rate:** short failures inside the fault window get hidden. Segment by phase and journey.
- **Using HTTP 2xx as business success:** requests may only be accepted or return fallbacks. Define business outcomes.
- **Omitting denominators:** mixing populations of sent, received, and accepted requests. Record each population.
- **Treating timeout as rollback:** transactions may have committed. Reconcile by operation ID.
- **Checking data only at the end:** hides which phase introduced corruption. Record per-phase checkpoints and watermarks.
- **Monitoring only CPU/memory:** pools, queues, locks, or storage can saturate earlier. Observe all relevant resources.
- **Using average latency:** hides tail latency and timeouts. Report percentiles and counts.
- **Ignoring queue age:** queue depth may be low while one partition is stuck. Track oldest age and lag by group.
- **Failing to separate degraded from completed:** fallbacks may not satisfy business requirements. Report degraded outcomes separately.
- **Conflating recovery with steady-state:** backlogs still exist even after new requests succeed. Measure until data and resources stabilize.
- **Ignoring generator/fault injector health:** insufficient load or unapplied faults invalidate conclusions. Verify tooling before judging the target.
- **Filling missing telemetry with 0:** creates false conclusions about errors or resources. Mark data gaps explicitly.
- **Concluding RPO = 0 without reconciliation:** lacks proof of the last recovered transaction. Use watermarks and business IDs.
- **Marking PASS when one perspective fails:** good latency does not excuse bad data. Criteria must span user, data, and resource dimensions.

## 15. Completion Checklist

Before finalizing phase-by-phase test results, confirm:

- [ ] Test run ID, versions, config, dataset, and workload are recorded.
- [ ] Phases have markers and synchronized timestamps.
- [ ] Baseline is stable with sufficient comparison data.
- [ ] Fault start/end are independently verified.
- [ ] Offered load, achieved load, and dropped arrivals are distinguished.
- [ ] User outcomes are classified into completed, accepted, rejected, failed, degraded, and unknown.
- [ ] Latency p50/p95/p99, timeouts, and business completion are measured per journey.
- [ ] Numerators and denominators for each SLI are explicitly stated.
- [ ] Transactions, messages, events, and side effects are reconciled.
- [ ] Checks cover missing, duplicate, partial, stale, and unknown data.
- [ ] CPU, memory, GC, threads, connections, queues, storage, and network are observed.
- [ ] Queue depth, oldest age, and drain time are measured during recovery.
- [ ] Load generators and fault injectors did not skew results.
- [ ] Recovery is confirmed at service, data, and business levels.
- [ ] RTO/RPO are calculated from evidenced milestones.
- [ ] Report classifies PASS/FAIL/INVALID/INCONCLUSIVE and discloses limitations.
- [ ] Remediation actions include owners and rerun conditions.

## Conclusion

Evaluating results phase by phase requires combining three perspectives: whether users completed journeys on time, whether data remained complete and consistent, and whether resources stayed within operational bounds. Segmenting baseline, fault, containment, and recovery with clear markers enables consistent comparisons and reveals short-lived or cumulative impacts. By combining SLIs/SLOs, data reconciliation, resource telemetry, and RTO/RPO milestones, a report can prove how the system degraded and recovered rather than merely presenting an aggregate success rate.
