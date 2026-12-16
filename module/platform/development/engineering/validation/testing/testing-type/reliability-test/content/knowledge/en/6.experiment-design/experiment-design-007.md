# Determining Impact Measurement Start and Recovery Completion Endpoints

A reliability test must pinpoint exactly when impact begins and when the system truly recovers. The time a fault is injected, the time the system detects the fault, the time users experience impact, and the time the fault is removed are distinct milestones. Collapsing them into a single interval can miscalculate impact severity, underestimate outage duration, or declare recovery prematurely.

For example, an experiment slowing down a payment service starts at 10:00. Checkout may not suffer immediately because connection pools and fallback timeouts absorb initial calls. By 10:02, the first request breaches the SLI threshold; at 10:03, an alert fires; at 10:05, the team sheds load; at 10:07, the fault is removed. However, queues may hold backlog until 10:12, and certain transactions may require reconciliation until 10:15. Using only fault removal time as the endpoint omits the time needed for the system to return to normal business operation.

In reliability testing, distinguish the **test window**, **impact duration**, and **recovery duration**. This lesson guides setting timeline milestones, defining start/end criteria, measuring detection and recovery times, verifying post-incident data, and recording timelines clear enough to reproduce results.

## 1. Distinguishing Timeline Milestones

A scenario can have multiple independent milestones:

| Milestone | Suggested Notation | Meaning |
|---|---|---|
| Baseline collection start | T0 | Start recording background data before fault injection |
| Fault injection start | T_fault | Fault injection actually takes effect |
| First impact | T_impact | First event violating quality criteria at the measurement boundary |
| Detection | T_detect | Alerting system or operator recognizes the issue |
| Mitigation start | T_mitigate | Action to limit impact begins |
| Fault end | T_fault_end | Fault injection is removed or fault source ceases |
| Service restored | T_service | Core functionality returns to defined quality level |
| Backlog cleared | T_backlog | Accumulated work has drained within limits |
| Data verified | T_data | Reconciliation and data invariants meet criteria |
| Recovery complete | T_recovery | All experiment recovery conditions are met |
| Post-check window end | T_end | Data collection and post-test stability observation finish |

Not every scenario needs every milestone. Still, record at least fault injection, first impact, detection, fault removal, service restoration, and post-check end. For asynchronous or data-critical systems, include backlog and data verification milestones.

~~~mermaid
flowchart LR
    A[T0: Baseline] --> B[T_fault: Inject fault]
    B --> C[T_impact: First impact]
    C --> D[T_detect: Detection]
    D --> E[T_mitigate: Mitigation]
    E --> F[T_fault_end: Remove fault]
    F --> G[T_service: Service restored]
    G --> H[T_backlog: Backlog cleared]
    H --> I[T_data: Data reconciled]
    I --> J[T_recovery: Recovery complete]
    J --> K[T_end: Post-check]
~~~

Actual sequence may vary. For instance, the team might mitigate by failing over to a backup dependency before removing the fault on the primary source. Part of the backlog might drain before full traffic returns. Record milestones according to actual events rather than forcing every test into an assumed sequence.

## 2. Defining the Test Window

The test window is the interval during which data is collected to evaluate a hypothesis. It is typically longer than the fault injection window because pre-test baseline data and post-fault verification data are required.

A common structure:

1. **Baseline:** system runs under normal conditions to establish background SLIs, load, and resources.
2. **Fault injection:** defined fault is applied while recording intensity, scope, and duration.
3. **Impact:** observe effects at user boundaries and related components.
4. **Mitigation:** record mitigation actions and shifts in SLIs.
5. **Recovery:** remove fault, fail over, or restore functionality.
6. **Stabilization:** observe long enough to confirm no secondary degradation occurs.
7. **Post-check:** reconcile data, backlogs, dependency states, and test configuration.

For example, a 30-minute test might allocate 5 minutes for baseline, 5 minutes for fault injection, 5 minutes for mitigation and recovery, 10 minutes for backlog drain, and 5 minutes for post-checks. These durations are illustrative only; actual intervals must reflect system reaction times, backlog drain rates, and business requirements.

Never terminate the window immediately when fault injection stops. If the system uses queues, caches, replicas, or workers, impact can continue afterward. Likewise, do not extend the window arbitrarily until metrics look good; exit criteria must be established beforehand.

## 3. Determining Impact Measurement Start

The impact measurement start is the first milestone at which defined quality conditions are violated at the measurement boundary. It does not necessarily coincide with fault injection or alert firing.

### 3.1. Measuring at the User Boundary

When the hypothesis concerns business completion capability, use signals reflecting user outcomes. Examples:

- First valid request times out.
- First transaction exceeds the published latency threshold.
- First order fails to reach a valid state.
- First user cannot complete a core operation.
- First event misses its committed processing deadline.

An internal health check turning red may occur before users are affected. Conversely, a health check endpoint may stay green even while real transactions are failing. Hence, health checks are diagnostic signals, not automatically the impact start point.

### 3.2. Measuring by SLI

For request-based SLIs, identify the first bad event per the SLI definition. If an SLI is computed only over 1-minute buckets, do not claim millisecond precision for the initial breach from minute-level aggregates. Save per-event timestamps or explicitly state measurement time resolution.

For ratio-based SLIs, a single error does not necessarily breach the SLO. Two separate milestones can be used:

- **Impact onset:** the first event showing users are affected.
- **SLO breach:** the point when the aggregated metric breaches the threshold under published rules.

These two milestones answer different questions. Impact onset shows when the incident started affecting users; SLO breach shows when service targets were exceeded within the measurement window.

### 3.3. Selecting Reproducible Signals

To determine T_impact, combine:

- Unique event or transaction IDs.
- Client or gateway timestamps alongside service processing timestamps.
- Final business outcomes.
- Distributed traces across dependencies.
- SLI metrics at the same boundary.

If multiple telemetry sources have varying ingestion latencies, use the event time of the business event according to agreed rules. Never take log arrival time at the collector as impact time if the pipeline can delay logs.

## 4. Distinguishing First Impact, Detection, and Mitigation Start

These three milestones are frequently confused:

- **T_impact:** users or business flows begin experiencing impact.
- **T_detect:** alerting systems or operators recognize the issue.
- **T_mitigate:** mitigation actions begin taking effect.

From these, compute:

\[
\text{Detection time} = T_{detect} - T_{impact}
\]

\[
\text{Time to start mitigation} = T_{mitigate} - T_{detect}
\]

For example, if the first transaction fails at 10:02, the alert arrives at 10:03, and the team starts shifting traffic at 10:05, detection time is 1 minute and time from detection to mitigation is 2 minutes.

Measuring only from alert time to recovery omits the time users were already affected prior to detection. Conversely, using fault injection time as T_impact when no requests were yet affected can overstate actual impact duration. You can separately report elapsed time from T_fault to T_impact to evaluate the lag before a fault manifests as user impact.

## 5. Determining Recovery Completion Endpoints

Recovery completion is not when the fault is removed, the process restarts, or the health check turns green. It is the point when all defined recovery conditions are satisfied.

Depending on test type, conditions may include:

- Core functions complete transactions per SLIs/SLOs.
- Error rates and latencies return to target bands.
- Dependencies stabilize and redundancy mechanisms work properly.
- Queue backlogs drain or fall below age and count limits.
- Caches and replicas converge within stale limits.
- Unknown-outcome transactions are verified.
- Zero unexplained duplicate side effects, missing records, or invariant violations remain.
- Resources such as thread pools, connection pools, CPU, and memory return to steady bands.
- Temporary fault injection rules and test limits are removed.

Separate three concepts:

| Milestone | Meaning | Used to Evaluate |
|---|---|---|
| Fault removed | Fault generation stops or fault source is resolved | End of fault action |
| Service restored | User-facing functions return to quality criteria | Service outage duration |
| Recovery complete | Functions, backlogs, data, and state all pass post-checks | Comprehensive recovery duration |

In workflows with asynchronous tasks, T_service may precede T_backlog. When data requires manual reconciliation, T_data may be the final milestone. Specify which milestone defines RTO or the test's recovery criterion.

## 6. Setting Recovery Criteria Before Execution

A criterion like "the system returns to normal operation" is too vague. Convert it into quantitative or verifiable conditions.

| Property | Example Recovery Criterion |
|---|---|
| Success ratio | At least 99.9% valid transactions across consecutive observation windows |
| Latency | p95 stays below chosen threshold over a stable interval |
| Queues | Oldest message age under deadline and backlog under limit |
| Caches | Data within stale limit and versions do not regress |
| Databases | Primary/replicas in valid states; acknowledged transactions persist |
| Integrity | Zero unexplained missing or duplicate records |
| Resources | Pools, CPU, and memory return to defined operating bands |
| Observability | Metrics, logs, and traces operate completely again |

For low-traffic SLIs, a short error-free interval does not prove recovery. Use a minimum stabilization duration, a minimum test transaction count, or controlled synthetic probes. Announce the chosen rule upfront.

### 6.1. Consecutive Stabilization Windows

A simple pattern requires metrics to meet conditions across multiple consecutive windows. For example, p95 and success ratio must meet thresholds across 5 consecutive 1-minute windows with zero new data errors. This interval is illustrative only; systems with long load cycles or batch jobs need longer observation windows.

Hysteresis prevents oscillating between recovered and degraded states when metrics hover near thresholds. You can enforce stricter recovery entry thresholds or require a stabilization period before marking state healthy.

### 6.2. Data Conditions

For asynchronous data, verify both terminal state and convergence time. A projection may update slowly yet remain within eventual consistency bounds. If it exceeds that deadline, recovery is incomplete even if the API is responding.

For unknown-outcome transactions, query by transaction ID or idempotency key. Never conclude recovery just because a client received one fresh response; reconcile transactions initiated during the fault window.

## 7. Measuring Recovery Duration and Linking to RTO/RPO

RTO and RPO are recovery targets established for services or data:

- **RTO (Recovery Time Objective):** maximum allowed duration to restore functionality within defined scope.
- **RPO (Recovery Point Objective):** maximum acceptable data loss window upon recovery.

One recovery duration measure can be calculated as:

\[
\text{Recovery duration} = T_{service} - T_{impact}
\]

or, if the target requires full comprehensive recovery:

\[
\text{Full recovery duration} = T_{recovery} - T_{impact}
\]

The two formulas mean different things. Reports must clarify whether RTO ends when core functionality resumes or when all backlogs and reconciliations finish. Never change the endpoint after viewing results.

To measure RPO, record acknowledged transactions or events prior to the incident, then determine the latest consistent data point surviving after recovery. Do not rely solely on the most recent backup timestamp; verify transaction IDs, sequences, or commit timestamps.

Example: a system sets RTO at 30 minutes and RPO at 5 minutes. If impact starts at 10:02 and functionality restores at 10:20, service recovery duration is 18 minutes. If full recovery finishes only at 10:35 due to backlog and reconciliation, full recovery duration is 33 minutes. The outcome meets the 30-minute RTO if RTO covers only core functionality; it fails if commitments cover full business recovery through T_recovery. RTO scope must be defined before testing.

## 8. Determining Milestones Across Different Architectures

### 8.1. Synchronous APIs

For synchronous APIs, impact typically begins when the first valid request times out, returns an out-of-contract error, or exceeds latency thresholds. Service is restored when test requests satisfy defined criteria across a stabilization window.

Measure both client and server sides. Clients may time out while servers keep processing; servers may commit while responses drop. Use correlation IDs to link both sides and inspect transaction states before concluding.

### 8.2. Queue and Worker Systems

For queues, impact may start when the oldest message age breaches processing SLAs or a critical message misses its deadline. Producers still accepting messages does not prove business operations are completing.

Service restored may mark when consumers resume processing new messages; recovery complete may require draining old backlog, triaging dead-letter queues, and reconciling data. Record separately when consumers resume and when queues reach target age/backlog levels.

### 8.3. Caches and Read Replicas

Impact may start when returned data exceeds stale limits or operations requiring fresh data receive stale values. The cache server merely coming back online is insufficient. Check invalidation, versions, replica lag, and data convergence times.

Service is restored when read paths obey freshness contracts. If temporary staleness is permitted within a bound, record start and end timestamps of any out-of-bounds intervals.

### 8.4. Database Failover

Impact may begin at the first affected read/write request or when core transactions cannot complete. Record milestones for primary failure detection, election start, new primary readiness, resumed write acknowledgments, and data reconciliation.

Do not end RTO when a new node assumes primary role if the application cannot yet write safely or replicas fail requirements. Check for split-brain, ambiguous commits, and data compliance with RPO.

## 9. Time Synchronization and Measurement Resolution

A timeline is credible only when timestamps across sources are comparable. Before testing:

- Synchronize server clocks using the organization's standard time mechanism.
- Store timestamps in UTC; render local timezones in reports only if needed.
- Distinguish event time, ingestion time, and processing time.
- Record clock skew or estimated offset across sources.
- Use monotonic clocks for measuring durations within the same process where suitable.
- Avoid relying solely on timestamps supplied by untrusted clients.

Metric resolution must be fine enough for the durations being measured. If a fault lasts 20 seconds while a dashboard aggregates every 5 minutes, impact onset and recovery onset cannot be pinned from that dashboard. Store events or histograms at adequate resolution and state measurement error margins.

If two milestones come from two hosts with clock skew, durations computed by subtracting timestamps can be wrong. For cross-system timing, prefer time-synchronized traces or milestones recorded by a single trustworthy orchestrator.

## 10. Designing Timelines and Event Logs

Each test should maintain an event log tagged with a unique experiment identifier. Example schema:

| Field | Content |
|---|---|
| experiment_id | Unique identifier of the test run |
| event_name | baseline_started, fault_applied, first_impact, alert_fired, mitigation_started, fault_removed, service_restored, backlog_cleared, data_verified, recovery_complete |
| event_time | Timestamp when the event occurred in UTC |
| observed_at | Timestamp when the measurement system recorded it |
| source | Component or tool generating the milestone |
| correlation_id | Related request, transaction, or trace ID |
| scope | Service, zone, tenant, or request cohort |
| evidence_ref | Link to metrics, logs, traces, or reconciliation reports |
| notes | Explanations or known time offsets |

Example timeline:

| Timestamp | Event | Evidence |
|---|---|---|
| 09:55:00 | Baseline started | SLIs and resources stable |
| 10:00:00 | Fault applied | Test tool log |
| 10:01:12 | First transaction breached threshold | Transaction ID and trace |
| 10:02:00 | Alert triggered | Alert event |
| 10:04:30 | Load shedding started | Operations and traffic logs |
| 10:06:00 | Fault removed | Test tool log |
| 10:08:00 | End-to-end SLIs met threshold | Metrics and test transactions |
| 10:11:00 | Backlog below limit | Queue metrics |
| 10:13:00 | Data reconciliation complete | Transaction report |
| 10:15:00 | Recovery complete | Post-check checklist |

These timestamps only illustrate recording format. In real tests, every milestone must come from actual evidence sources. Never enter estimated times as though they were measured timestamps.

## 11. Analyzing the Impact Interval

Once the timeline is built, measure the impact interval at the selected boundary:

\[
\text{Impact duration} = T_{service} - T_{impact}
\]

If measuring how long users were affected before mitigation began:

\[
\text{Unmitigated impact} = T_{mitigate} - T_{impact}
\]

If measuring full system recovery time:

\[
\text{Full recovery duration} = T_{recovery} - T_{impact}
\]

Beyond duration, quantify impact severity:

- Count of eligible requests or transactions affected.
- Bad-event ratio in each phase.
- Number of affected users, tenants, or regions.
- Degree of latency and throughput degradation.
- Number of transactions with undetermined states.
- Backlogged messages, maximum message age, and dead-letter counts.
- Missing, duplicate, or invalid-state record counts.

For ratio-based SLIs, divide total good events by total eligible events within each phase. Avoid unweighted averages of per-minute ratios when traffic volume varies sharply.

Report both overall figures and key slices. An overall ratio can stay high even when a small tenant or zone is severely degraded. Slicing by dependency, zone, version, or transaction type pinpoints impact scope.

## 12. Avoiding Premature Recovery Conclusions

The following signs are insufficient to declare recovery:

- Fault injection has stopped.
- Health check returned green once.
- Process or node has started.
- A single test request succeeded.
- Queue depth dropped while older messages remain stuck.
- Database has a new primary while transactions remain unreconciled.
- Cache serves data while versions remain stale.
- Dashboards stopped showing errors because telemetry dropped.

To avoid premature conclusions, verify multiple layers:

1. **Functionality:** core transactions execute strictly per contract.
2. **Quality:** SLIs pass across a stabilization window.
3. **Backlog:** backlogs and retries clear within limits.
4. **Data:** records, events, and side effects reconcile.
5. **Resources:** system is no longer saturated or growing abnormally.
6. **Observability:** telemetry operates and provides enough data to conclude.
7. **Configuration:** no temporary fault rules or test limits remain active.

If any layer has not passed, explicitly record status as service restored but recovery incomplete, or insufficient evidence. This prevents equating the ability to accept new requests with completion of all prior work.

## 13. Complete Example: Payment Gateway Fault and Checkout Recovery

Suppose checkout calls a synchronous payment gateway. The test delays provider responses past timeout while the provider may still have processed the transactions.

**Hypothesis:** checkout must detect timeouts, create zero duplicate charges, hold ambiguous transactions in a verification-pending state, and return to target completion rates after provider recovery and transaction reconciliation.

**Milestones to Record:**

| Milestone | Event to Confirm |
|---|---|
| T0 | Checkout and payment provider baseline stable |
| T_fault | Latency injected onto test endpoint |
| T_impact | First transaction breaches threshold or enters unknown state |
| T_detect | Alert fires or operator recognizes issue |
| T_mitigate | Checkout switches to pending-verification or sheds traffic |
| T_fault_end | Test latency removed |
| T_service | New transactions complete within SLI |
| T_backlog | Pending lookup and retry transactions drain |
| T_data | Reconciliation confirms zero duplicate charges or lost orders |
| T_recovery | Functions, backlog, and data all meet criteria |

**Evidence to Collect:**

- Transaction IDs and idempotency keys for every transaction.
- Timestamps for request send, provider receipt, provider processing, and response arrival at checkout.
- Client-side timeouts and retry counts.
- Payment status at provider and order status in database.
- Checkout SLIs across baseline, impact, mitigation, and recovery.
- Time to drain backlog and pending transaction count.
- Final reconciliation report.

If checkout begins completing new transactions at 10:08 while older pending transactions finish reconciling only at 10:15, record T_service = 10:08 and T_recovery = 10:15 if recovery criteria require full reconciliation. Reports must present both milestones so readers see service resumed before old work finished clearing.

## 14. Start and End Criteria Template

Before every test, fill in these fields:

| Field | Question to Lock Down |
|---|---|
| Measurement boundary | Which users, APIs, transactions, queues, or data are evaluated? |
| Baseline duration | How long must we observe for a trustworthy baseline? |
| Fault start | Which source confirms the fault took effect? |
| Impact start | Which first event or condition defines user impact onset? |
| Detection | Which alert or operator action logs detection? |
| Mitigation | Which action counts as starting mitigation? |
| Fault end | Which source confirms the fault was removed? |
| Service restored | Which SLIs/SLOs and stabilization windows must pass? |
| Backlog complete | Which limits must queue age, depth, and retries satisfy? |
| Data verified | Which invariants, transactions, and reconciliations must pass? |
| Recovery complete | Which condition marks comprehensive recovery completion? |
| Post-check | How long to observe afterward and which configurations to verify? |
| Clock accuracy | What are the timestamp source, UTC rule, and clock offset? |
| RTO/RPO | How are start/end milestones and data verification defined? |

Never leave impact start or recovery end criteria blank when they are core test objectives. If a milestone cannot be measured yet, note the missing data source and conclusion limits.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using T_fault as T_impact | Includes periods with zero user impact | Measure first bad event at the chosen boundary |
| Using T_fault_end as T_recovery | Ignores backlogs and unreconciled data | Set comprehensive recovery criteria |
| Using alert time as impact start | Omits detection lag | Record impact and detection separately |
| Checking only health checks | Can miss business logic errors | Verify end-to-end transactions |
| Using a single successful request | Conclusion rests on too small a sample | Use stabilization windows and minimum event counts |
| Unsynchronized clocks | Wrong durations and event order | Standardize timestamps and record offsets |
| Collapsing all phases into one SLI | Hides per-phase impact and recovery | Report baseline, impact, mitigation, and recovery separately |
| Skipping data verification | API works while transactions drop or duplicate | Reconcile transactions, events, and invariants |
| Omitting metric resolution | Cannot pinpoint milestone timing accurately | Store event timestamps and state measurement limits |
| Changing end criteria post-test | Destroys objectivity | Pre-define and version criteria |

## 16. Pre-Publication Test Results Checklist

- [ ] Test window covers baseline, fault, impact, recovery, and post-checks.
- [ ] T_fault, T_impact, T_detect, T_mitigate, and T_fault_end are distinguished.
- [ ] Impact start relies on signals at the published measurement boundary.
- [ ] T_service and T_recovery have separate definitions when backlogs or reconciliation persist.
- [ ] Recovery criteria are quantitative and set before testing.
- [ ] Stabilization window or minimum transaction count prevents premature conclusions.
- [ ] Timestamps use UTC or explicit timezone rules; clock offsets are accounted for.
- [ ] Metric resolution suffices to identify target milestones.
- [ ] SLIs are analyzed separately for baseline, impact, mitigation, and recovery.
- [ ] Backlogs, caches, replicas, pending transactions, and dead-letter queues are checked.
- [ ] Post-incident data is reconciled by ID, version, or sequence.
- [ ] RTO/RPO use proper milestones and are verified with actual data.
- [ ] Timeline lists evidence sources, correlation IDs, and known offsets.
- [ ] Fault injection rules and temporary limits are removed after testing.

Properly defining impact measurement start and recovery completion endpoints ensures test results reflect real user experience and business state. Injecting a fault does not automatically mean impact has begun; removing a fault does not automatically mean recovery is complete. A trustworthy timeline separates impact, detection, mitigation, service restoration, backlog clearance, and data verification, then applies pre-defined milestones to evaluate recovery time, RTO/RPO, and data integrity.
