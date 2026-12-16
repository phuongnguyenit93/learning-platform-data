# Adjusting Scenarios When Workload or Service Objectives Change

## Learning Objectives

After this lesson, learners can:

- Recognize when workload profiles, architecture, or SLIs/SLOs have shifted enough to require revisiting reliability test scenarios.
- Update load models for actual arrival rates, concurrency, payload mix, tenants, seasonality, and retry behavior.
- Translate revised service objectives into measurement criteria, pass/fail thresholds, and test guardrails.
- Adjust fault injection scope, duration, target counts, and recovery criteria to match revised risk levels.
- Preserve comparability between old and new results through baselines, versioning, and change tracking.
- Prioritize scenarios by critical journeys, error budgets, failure modes, and high-impact changes.
- Verify that updated scenarios reflect actual operating conditions and still measure reliability against SLIs/SLOs.

## 1. Why Reliability Test Scenarios Must Be Updated

A test scenario is designed around assumptions about workload, topology, dependencies, data, and service objectives at the time it was built. Those assumptions change as a product grows its user base, adds large tenants, launches new features, migrates regions, swaps databases, shifts traffic mix, or revises SLOs.

Continuing to run an old scenario without reviewing its assumptions can yield unrepresentative results. For example, a load test that previously ran fine at 300 requests/second may no longer apply when traffic grows to 1,000 requests/second and write share doubles. A failover test that once met a 5-minute RTO may fall short if the service now commits to a 2-minute RTO. Conversely, keeping old thresholds overly tight after an SLO is adjusted can trigger noisy alerts and misdirect testing effort.

Adjusting a scenario is not just bumping RPS or changing a timeout number. You must re-evaluate the relationship among:

- **Workload:** what kinds of work the system receives, from whom, and at what cadence and distribution.
- **Service objective:** the required availability, latency, correctness, RTO/RPO, or freshness targets.
- **Architecture:** how services, dependencies, capacity, failure domains, and data flows have changed.
- **Failure model:** which failures are plausible, their severity, and how the system must react.
- **Evidence:** which metrics, traces, ledgers, and measurements prove the outcome.

A scenario retains value only when these elements are updated together. If workload rises and you only increase load without updating capacity, timeouts, and guardrails, the test may measure a situation decoupled from operational objectives. If an SLO changes without updating measurement windows or denominators, results may become incomparable.

## 2. Signals Indicating Scenarios Need Review

Not every minor change requires redesigning the entire test suite. Use explicit triggers to decide the update scope.

| Change | Why It Matters | Scenarios to Review |
| --- | --- | --- |
| Significant increase in request rate or concurrency | CPU, connection, queue, and dependency demands change. | Load, stress, overload, and capacity tests. |
| Shift in read/write ratio or API types | Database/cache access patterns and transactions differ from before. | Workload mix, database saturation, and consistency tests. |
| Addition of large tenants or hot keys | Traffic skews unevenly; one cohort can monopolize resources. | Multi-tenant isolation, noisy-neighbor, and fairness tests. |
| Added service/dependency | Request paths and failure propagation change. | Dependency timeout, circuit breaker, retry, and failover tests. |
| Architectural or regional changes | Failure domains, network paths, replicas, and recovery flows change. | Zone/region failover, RTO/RPO, and DR exercises. |
| SLO/SLI updates | Evaluation thresholds and error budgets change. | Pass/fail thresholds, alert validation, and soak tests. |
| RTO/RPO updates | Recovery criteria and data proof become stricter or shift. | Backup/restore, failover, replay, and reconciliation. |
| New feature or critical business flow | New critical journeys and side effects emerge. | End-to-end reliability and business correctness tests. |
| Runtime, database, or cache upgrades | Scheduling, connections, GC, replication, or persistence may change. | Baseline, long-running, resource, and compatibility tests. |
| Recent incident or near miss | Current failure models miss the newly observed mechanism. | Regression scenarios derived from RCA. |
| Changes in batch schedules, campaigns, or seasonality | Traffic peaks and resource contention differ from before. | Peak/burst, background workload, and capacity tests. |

Triggers can originate from product roadmaps, production telemetry, SLO reviews, capacity forecasts, incident reviews, vendor updates, or infrastructure changes. Build scenario reviews into release and architectural change workflows rather than waiting until tests start failing.

## 3. Maintaining a Verifiable Workload Baseline

### 3.1 A Workload Profile Is More Than an RPS Number

A workload profile must describe how the system is actually used. At minimum, include:

- Arrival rates over time, covering steady state, peak, burst, and trough.
- Concurrency, session counts, and think time.
- Request proportions by endpoint or business operation.
- Proportions of reads, writes, updates, queries, and background jobs.
- Payload sizes, small/large records, and key distributions.
- Tenant/user cohorts, large tenants, and skew levels.
- Cache hit/miss rates, hot/cold data, and cache warm-up.
- Dependency call counts, fan-out, and wait times.
- Retries, timeouts, cancellations, and rejected requests.
- Batch schedules, scheduled jobs, backups, index rebuilds, and maintenance.

Stating only "500 RPS" can yield vastly different tests: one composed entirely of cached reads, another heavy on write transactions calling three dependencies. Nominal load looks identical while CPU, database I/O, lock contention, and network load differ substantially.

### 3.2 Using Telemetry to Update Distributions

When operational data is available, sample across representative windows rather than relying solely on daily averages. Examine peak hours, campaigns, month-end closings, batch windows, and large tenants. Protect personal data by aggregating or anonymizing; tests need access distributions and patterns, not copies of sensitive records.

Compare:

- p50/p95/p99 of arrival rates and payload sizes.
- Operation shares by endpoint/transaction.
- Concurrent requests and session durations.
- Traffic by region, tenant, and client type.
- Retry frequencies and request timeout rates.
- Dependency fan-out and latency distributions.
- Queue depth/age and background processing rates.

Do not adopt a brief anomaly as a new baseline before confirming whether it represents normal behavior or an incident. Document data sources, time ranges, and representativeness.

### 3.3 Open Workloads vs. Closed Workloads

In an **open workload**, the generator issues requests on an arrival schedule independent of response time. This fits when real traffic keeps arriving even while the service slows down, such as event-ingestion APIs or upstream callers sending at a fixed rate.

In a **closed workload**, user/session count stays fixed and each user typically waits for a response before issuing the next operation. When the service slows down, request generation rate drops automatically. This fits user journeys with think time, but can mask overload if used to simulate traffic sources that do not wait for responses.

When real workloads shift, re-evaluate the generator model. If traffic moves from user-driven flows to event-driven ingestion, simply increasing virtual users will not reproduce true arrival behavior.

## 4. Updating Workloads for Product Changes

### 4.1 Shifts in Operation Proportions

A new feature can raise write, search, or fan-out ratios. For instance, previously 90% of requests read cache and 10% wrote to the database; after adding audit/history tracking, each operation may trigger two extra writes and one event. Total RPS stays constant while database and broker operations jump significantly.

In such cases:

1. Update the operation mix and transaction graph.
2. Measure dependency calls per business operation.
3. Update payloads, indexes, and test data.
4. Add assertions for events, outboxes, and side effects.
5. Re-evaluate connection pools, queues, and database capacity.

### 4.2 Shifts in Tenants and Data Distributions

Adding large tenants can skew workloads heavily. One tenant generating most requests or hammering a hot key set can overheat partitions, cache shards, or database indexes.

Scenarios should cover:

- Normal and skewed tenant distributions.
- One tenant bursting while other tenants maintain background load.
- Per-tenant rate limits and quotas.
- Fairness: a single tenant cannot exhaust all workers/connections.
- Data isolation: faults or overload in one tenant do not leak or corrupt another tenant's data.

### 4.3 Seasonal or Peak Changes

If the system experiences campaigns, billing days, closing periods, or seasonal events, baselines must capture both short spikes and sustained high load. A 30-minute steady-state test cannot represent a 5-minute burst or 8 hours of sustained peak traffic.

Design separate profiles:

- Normal: typical day-to-day load.
- Peak: expected peak with a representative mix.
- Burst: rapid spike over a short interval.
- Sustained peak: holding high load long enough to expose leaks, queue growth, and resource exhaustion.
- Recovery: dropping load and observing backlog drain, cache warm-up, and SLI restoration.

## 5. Translating Service Objectives into Test Criteria

### 5.1 SLIs, SLOs, and Error Budgets

An SLI is the actual measurement of service quality; an SLO is the target over a measurement window. When an SLO changes, tests must update metric definitions, endpoint/operation scopes, windows, and thresholds.

Example:

| SLI | Definition to Lock Down | Test Assertion Form |
| --- | --- | --- |
| Availability | Which eligible requests count as successes? | Success ratio over the window and per endpoint. |
| Latency | Measured from where to where; p95 or p99; which requests? | Percentiles stay below threshold under defined load. |
| Correctness | Which business outcomes and side effects must hold? | Zero missing/duplicate/state mismatches in ledger. |
| Freshness | How stale may data be at most? | Stale age or replication lag within bounds. |
| Recovery | What are start/end milestones and business criteria? | Observed RTO does not exceed target. |
| Data loss | How are recovery points and confirmed transactions reconciled? | RPO and transaction gaps stay within bounds. |

Do not alter thresholds without checking the measurement contract. If the definition of success changes, prior and new results may no longer be directly comparable.

### 5.2 Stricter SLOs Mean More Than Lowering Latency Thresholds

When a latency SLO tightens, examine the entire request path: queue wait, CPU, dependencies, network, serialization, and client overhead. Changing only the p99 assertion from 500 ms to 200 ms without updating workload or observability just causes tests to fail without revealing the mechanism.

When an availability SLO rises, examine error budgets and rare failure rates. A short test cannot prove long-term availability; pair soak tests, fault injection, historical telemetry, and appropriate statistical models.

When correctness SLOs are added, introduce independent ledgers, idempotency keys, reconciliation, and business assertions. HTTP 2xx does not substitute for correctness checks.

### 5.3 Error Budgets and Scenario Prioritization

An error budget expresses tolerable failures within an SLO window. When budget burns rapidly, prioritize testing failure modes capable of causing outages or wide impact. When budget headroom is ample, prioritize capacity, long-running soak, or long-term resilience improvements.

Never use error budgets as an excuse to skip correctness or data safety. Data corruption or lost transactions may not show up fully in availability SLIs.

## 6. Adjusting Scenarios When RTO/RPO Changes

If RTO shrinks, re-measure every phase: detection, decision, provisioning, restore, replay, validation, and cutover. Shortening a single timeout does not prove faster recovery if reconciliation or approvals still dominate total duration.

If RPO tightens, inspect backup frequency, log shipping, replication mode, durability acknowledgments, and consistency points. Tests must reconcile transaction ledgers and watermarks rather than merely checking that backup jobs finished.

When objectives change, update:

- Measurement start and end milestones.
- Recovery points and watermark sources.
- Allowable gap in confirmed transactions.
- Scope of data stores: databases, object storage, brokers, workflows, and side effects.
- Replay/reconciliation and business validation durations.
- Go/no-go criteria, fencing, and cutover conditions.

RTO/RPO may differ by service tier or data class. Do not assign one blanket target across the whole system when criticality varies.

## 7. Updating the Fault Model When Architecture Changes

An architectural change can introduce new failure modes or eliminate old ones. Migrating a database to a managed service can alter failover semantics; adding a second region requires testing replication and split-brain; switching queue providers alters visibility timeouts and acknowledgment behavior.

Update the dependency graph and failure model by asking:

- What new components were added or removed?
- Did failure domains change?
- Which dependencies are shared across regions or tenants?
- Did retries, timeouts, connection pools, or circuit breakers change?
- Were asynchronous events, outboxes, caches, or transient state introduced?
- Did recovery paths, backup chains, or key management change?
- Which old assumptions no longer hold?

From those answers, update the fault injection matrix. Do not keep running legacy faults out of habit if the architecture changed, and do not drop regression scenarios uncovered by past incidents.

## 8. Change-to-Scenario Mapping Matrix

A mapping matrix prevents missing required updates:

| Change | Workload Model | SLI/SLO | Fault/Recovery | Data/Evidence |
| --- | --- | --- | --- | --- |
| Traffic doubles | Raise arrival rate, concurrency, and peak window | Maintain or update latency/error thresholds | Overload, CPU/queue saturation | Throughput, queue age, resource pressure |
| Write share grows | Increase transaction and event mix | Correctness, commit latency | DB locks, connection exhaustion, failover | Ledger, LSN, outbox, duplicate checks |
| Large tenant added | Skewed tenant distribution | Per-tenant latency/availability | Noisy neighbor, quota exhaustion | Tenant isolation, fairness metrics |
| Dependency added | Increase fan-out and dependency latency distribution | End-to-end latency/availability | Timeouts, 5xx, partial outages | Traces, retry ratios, circuit breakers |
| Stricter latency SLO | Keep representative workload, add tail cases | Update percentiles and windows | Slow dependencies, queueing, CPU saturation | Span timings, queue waits, percentiles |
| Reduced RTO | Add recovery criteria per new deadline | Recovery SLI | Failover/restore/replay/cutover | Timelines, recovery watermarks, ledgers |
| Reduced RPO | Maintain representative transaction rates around faults | Data loss objective | Replication interruption, log gaps | Confirmed transaction reconciliation |
| Region migration | Traffic by region and new network paths | Regional availability/latency | Zone/region failures, split-brain | Fencing, replication lag, cross-region consistency |
| Background jobs added | Combine online and batch workloads | Online SLOs and job completion objectives | CPU/DB contention, worker restarts | Checkpoints, queues, job ledgers |

Every cell does not require an isolated test. One scenario may cover multiple objectives, provided root-cause isolation remains intact when a test fails.

## 9. Controlled Scenario Adjustment Workflow

### Step 1: Record the Change and Rationale

Create a change record documenting the source: product launch, telemetry trend, SLO review, architecture change, incident action, or capacity forecast. Record the effective date and owner.

### Step 2: Compare Old Assumptions Against New Conditions

List workload, topology, dependencies, data, SLIs/SLOs, RTO/RPO, and failure models before and after. Flag each assumption as still valid, changed, no longer applicable, or unknown.

### Step 3: Identify Affected Test Objectives

Not every scenario needs updates. Identify which scenarios validate modified objectives and their exposure. Leave unrelated scenarios untouched to avoid unnecessary churn.

### Step 4: Update Workloads and Data

Adjust arrival schedules, concurrency, operation mixes, tenant distributions, payloads, cache states, and background jobs. Document data sources and representativeness.

### Step 5: Update Assertions and Guardrails

Redefine SLIs, SLO thresholds, windows, denominators, percentiles, correctness invariants, RTO/RPO, and stop conditions. Confirm that metrics are actually collected during runs.

### Step 6: Update Faults and Recovery Paths

Add or remove faults according to the revised dependency graph. Verify blast radius, fencing, replay, reconciliation, and recovery criteria.

### Step 7: Run a Baseline and Validate the Generator

Run at low load to verify the generator, test data, instrumentation, and target system. Ensure the generator is not a bottleneck and test configuration introduces no skew.

### Step 8: Execute Scenarios Under Guardrails

Step up load or faults incrementally; record actual observed conditions, not just planned configs. Stop when objectives are met or safety thresholds are hit.

### Step 9: Compare Before/After and Document Limitations

Retain prior baseline results. Attribute changes to workload/SLO shifts versus architecture/code changes. If the measurement contract changed, mark results non-comparable directly and provide conversion context where justified.

### Step 10: Approve and Schedule Re-Runs

Service/SLO owners sign off on objectives; test owners sign off on scenarios and evidence. Bind scenarios to pipelines or recurring schedules commensurate with risk.

## 10. Versioning to Preserve Comparability

Each scenario update should receive a distinct version or revision. A minimal record includes:

| Field | Content |
| --- | --- |
| Scenario ID | Stable identifier for the scenario. |
| Scenario version | Version of workload, fault, and assertions. |
| Service release | Image/build/config revision under test. |
| Workload profile version | Data source, mix, and arrival distribution. |
| SLI/SLO revision | Metric definitions, thresholds, and measurement windows. |
| Environment/topology | Region, nodes, replicas, dependencies, and resource limits. |
| Test data revision | Dataset, seed, volume, and initial state. |
| Fault profile | Type, intensity, duration, and targets. |
| Tool/generator version | Tool version and load-generation configuration. |
| Result/evidence reference | Traceable reports, traces, metrics, and ledgers. |

Never overwrite old results with a new scenario. Retain history so you know which change drove differing outcomes. If an SLO tightens from p99 500 ms to 250 ms, reports should display both old and new thresholds or evaluate the same workload against both assertions to separate objective changes from system changes.

## 11. Example: Rising Workload and Tightened Latency SLO

Suppose an order management API initially has this workload:

- 300 RPS steady state.
- 80% reads, 20% writes.
- Single region, three replicas.
- p99 SLO under 700 ms over a 30-minute window.
- Target RTO of 15 minutes for database failover.

After launching an order status tracking feature:

- Forecast traffic jumps to 900 RPS peak.
- Read share increases to 90%, with each read calling an additional event/status dependency.
- 2,000 RPS bursts occur for 2 minutes after notifications.
- p99 SLO tightens to 350 ms.
- The system deploys across two regions and target RTO drops to 8 minutes.

You cannot simply bump the load generator from 300 to 900 RPS. The updated scenario must:

1. Update the request mix and fan-out to the status dependency.
2. Add steady, peak, and burst profiles.
3. Verify cache hit/miss rates and dependency tail latency.
4. Update the 350 ms p99 assertion for the exact endpoints and SLO window.
5. Add slow/unavailable dependency faults and verify circuit breakers.
6. Add zone/region failover, replication lag, and fencing tests.
7. Measure RTO from disruption to business recovery against the 8-minute target.
8. Reconcile transaction ledgers and watermarks to verify RPO.
9. Verify post-burst behavior: queue drain, p99, and error rates return to targets.
10. Version the scenario and workload profile to compare against the prior baseline.

Results may show p99 exceeds 350 ms during bursts while holding during steady state. Reports must state which profiles passed and which failed; never collapse them into one pass/fail flag that hides peak behavior.

## 12. Adjusting Pass/Fail Thresholds Without Creating False Confidence

When SLOs change, test thresholds may need updates. Never loosen thresholds just to make tests pass, nor tighten them without understanding measurement noise.

Check:

- Do thresholds match official SLOs and exact service boundaries?
- Are percentiles, aggregation windows, and exclusion rules consistent?
- Are the load generator and instrumentation accurate enough?
- Is request/exposure volume sufficient to evaluate the target?
- Are confidence intervals or natural variance accounted for?
- Is a critical endpoint or tenant cohort masked by averages?
- Do stop conditions protect environments and data?

For very high availability SLOs, a short test cannot prove long-term compliance. Use tests to verify mechanisms and measure failure rates under specific conditions, then combine with production telemetry and statistical models. Never conclude "zero errors in testing" means zero failure probability.

## 13. Adjusting Execution Duration and Cadence

New workloads and failure modes may require revising test durations:

- **Smoke/baseline:** short; validates instrumentation, functional correctness, and configs.
- **Load/capacity:** long enough per step for latency, queue, and resource metrics to stabilize.
- **Soak/long-running:** long enough to span GC cycles, cache expirations, credential rotations, scheduled jobs, or suspected leaks.
- **Fault injection:** long enough to observe detection, containment, recovery, and backlog drain.
- **DR/restore:** covers provisioning, restore, replay, reconciliation, and business validation.
- **Regression:** re-run when relevant releases, dependencies, workloads, or SLOs change.

Execution cadence depends on risk and cost. Smoke scenarios can run on every pull request; large load profiles can run per release or schedule; DR exercises can run quarterly or per governance mandates. Base schedules on impact and drift-detection needs rather than applying one cadence to all tests.

## 14. Evaluating Results When Workloads or SLOs Shift

When comparing results, distinguish three causes:

1. **Workload changed:** same system, different demand/mix.
2. **System changed:** different code, topology, resources, dependencies, or config.
3. **Objective/measurement changed:** different thresholds, SLI definitions, or windows.

If all three change in one run, attribution becomes difficult. Whenever possible, hold two variables constant to isolate effects. For instance:

- Run the same release and prior workload against the new SLO to gauge readiness for the new objective.
- Run the new workload on both the old and new releases to isolate code impact.
- Keep the measurement contract fixed when assessing capacity changes.

If isolation is impossible, document concurrent changes and inference limits clearly using a before/after table:

| Dimension | Prior Baseline | New Scenario | Reason for Change |
| --- | --- | --- | --- |
| Arrival rate | 300 RPS | 900 RPS peak | Updated traffic forecast. |
| Operation mix | 80/20 read/write | 90/10 read/write + dependency fan-out | New feature. |
| Latency objective | p99 700 ms | p99 350 ms | Tightened SLO. |
| Topology | 1 region | 2 regions | DR architecture update. |
| RTO | 15 minutes | 8 minutes | New business continuity objective. |
| Evidence | API metrics | API + dependency traces + ledger + watermark | Added correctness and recovery proof. |

## 15. Common Pitfalls When Updating Scenarios

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Increasing only forecast RPS | Misses payloads, operation mix, tenant skew, and fan-out. | Update full workload profiles from telemetry/forecasts. |
| Using closed workloads for open-arrival sources | Generator throttles itself as service slows, hiding overload. | Match load-generation model to source behavior. |
| Changing SLOs without updating measurement contracts | Incomparable results or wrong thresholds. | Update SLI definitions, windows, denominators, and thresholds together. |
| Loosening thresholds to force passes | Creates false confidence and masks regressions. | Tie thresholds to approved SLOs and log rationale. |
| Tightening thresholds without assessing noise | Flaky tests and false alarms. | Evaluate exposure, measurement error, and natural variance. |
| Failing to update failure models after architectural changes | Misses new dependencies or failure domains. | Update dependency graphs and fault matrices. |
| Merging all profiles into one result | Peaks or critical tenants get buried in averages. | Report steady, peak, burst, and cohorts separately. |
| Overwriting old scenarios/results | Loses traceability into why outcomes changed. | Version workloads, objectives, and test artifacts. |
| Failing to update recovery criteria | Process online is mistaken for business recovery. | Redefine RTO/RPO and business validation. |
| Failing to verify the generator | Measures generator limits instead of the target system. | Track generator resources and actual arrival rates. |

## 16. Pre-Approval Checklist for Revised Scenarios

- [ ] Update rationale and change source are documented.
- [ ] Workload profile reflects arrival rates, concurrency, operation mix, payloads, and tenant distributions.
- [ ] Open/closed workload model matches traffic sources.
- [ ] Dependency graph, topology, and failure domains are updated.
- [ ] SLIs/SLOs specify clear definitions, denominators, percentiles, and windows.
- [ ] RTO/RPO specify appropriate milestones and data proof where relevant.
- [ ] Fault profiles, targets, intensities, durations, and guardrails are defined.
- [ ] Test data and ledgers suffice to verify correctness.
- [ ] Prior baselines are retained and new scenarios carry distinct versions.
- [ ] Generators and instrumentation are validated with a baseline run.
- [ ] Pass/fail thresholds align with approved objectives rather than arbitrary adjustments.
- [ ] Steady, peak, burst, and tenant cohort results are reported appropriately.
- [ ] Limitations, assumptions, and concurrent changes are explicitly stated.
- [ ] Owner, re-run schedule, and next review triggers are defined.

## Conclusion

Reliability test scenarios must keep pace with workloads, architectures, and service objectives. When any of these shifts, re-examine assumptions, update workload profiles and measurement contracts, adjust fault/recovery criteria, and version scenarios to retain comparability. Trustworthy results specify the tested steady/peak/burst conditions, measured SLIs/SLOs or RTO/RPO, supporting data evidence, and applicability limits—ensuring the test suite reflects current operational risks and informs evidence-based improvements.
