# Aligning Reliability Objectives, RTO, and RPO

## Objective

A system can meet its monthly availability SLO and still fail to recover a critical journey within the required deadline when a region loses connectivity. A database can recover in 10 minutes yet lack confirmed transactions after restore. Conversely, data may be fully preserved while the application takes hours to resume serving. Therefore, reliability evaluation must simultaneously compare SLI/SLO, Recovery Time Objective (RTO), and Recovery Point Objective (RPO) targets against actual test results.

An SLI describes what is measured; an SLO sets the target for an SLI over a time window; RTO bounds how long recovering a function after disruption may take; RPO bounds how much data may be lost. These objectives relate to each other but measure distinct dimensions. A test result is meaningful only when definitions, scope, time milestones, data sources, and pass/fail criteria are agreed upon before running.

This lesson belongs to the **Reporting and Evaluation** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It guides how to map reliability requirements into SLIs/SLOs and RTO/RPO targets, design business-journey measurements, define dependency and consistency boundaries, compute actual results, evaluate gaps, manage evidence, and produce bounded conclusions. The goal is to help teams prove their system meets committed targets with traceable data rather than relying on green infrastructure status.

## 1. Distinguishing SLI, SLO, RTO, and RPO

These four concepts must be documented separately in both requirements and reports.

| Concept | Question Answered | Example |
|---|---|---|
| SLI (Service Level Indicator) | What is being measured? | Valid request rate, p99 latency, journey completion rate |
| SLO (Service Level Objective) | What target must be met over which window? | 99.9% good requests over 30 days |
| RTO (Recovery Time Objective) | How quickly must function recover after an incident? | Payment journey operational again within 30 minutes |
| RPO (Recovery Point Objective) | How much data loss is acceptable? | Zero loss of confirmed transactions; or at most 5 minutes of data per contract |

An SLI is an observed quantity. An SLO is a target applied to an SLI. RTO and RPO are recovery objectives during a specific disruption scenario. A system can meet its normal SLO yet miss RTO during a disaster; it can also meet RTO yet miss RPO.

### Example of Non-Combinable Results

Suppose a system has:
- 30-day success ratio: 99.95%.
- Target RTO for the order-creation journey: 20 minutes.
- Target RPO for confirmed orders: at most 2 minutes.
- DR test result: journey operational again after 14 minutes.
- Actual RPO: 4 minutes of transactions at risk of loss per recovery evidence.

In this example, SLO and RTO may pass, but RPO fails. Do not conclude overall “reliability passed” based on two out of three outcomes.

## 2. Translating Business Requirements into Measurable Objectives

Reliability objectives should start from the business outcome users require, and only then select technical metrics.

For instance, a requirement that “users can place orders during a regional outage” must translate into:
- Which journey defines completed order placement?
- Which components are mandatory for the journey?
- Where is success confirmed?
- Which requests enter the denominator?
- From which start time to which end time is latency measured?
- Does RTO start at impact, fault, or detection?
- Does RPO apply to received orders, confirmed orders, or all events?
- Which asynchronous steps are allowed to finish later?
- Which conditions require halting the test?

### Traceability Chain Template

~~~text
Business requirement
       |
       v
Journey and valid terminal states
       |
       v
SLI + good/bad event definitions
       |
       v
SLO + window + error budget
       |
       +----------------------+
       |                      |
       v                      v
RTO target                RPO target
       |                      |
       v                      v
Start/end milestones      Recovery data point
       |                      |
       +----------+-----------+
                  |
                  v
Test scenario + evidence
                  |
                  v
Actual result / gap / decision
~~~

Every objective requires an owner, data source, calculation method, scope, definition version, and missing-data handling rule.

## 3. Selecting SLIs Suitable for Reliability Testing

SLIs should reflect service quality from the user or consumer perspective. Infrastructure metrics are helpful for diagnosis but do not replace SLIs.

### Common SLI Categories

| Category | Example SLI | Meaning |
|---|---|---|
| Availability | Proportion of successful logical requests | Can the service perform its function? |
| Latency | p50/p95/p99 per operation | How long must users wait? |
| Correctness | Proportion of results satisfying invariants | Are the outcomes accurate? |
| Durability | Proportion of acknowledged transactions surviving recovery | Is committed data preserved? |
| Freshness | Replica/read-model data lag | Is read data sufficiently up to date? |
| Completion | Proportion of workflows completing within deadline | Does asynchronous work finish? |
| Recovery | Time for journey to return to passing state | Does recovery meet targets? |

CPU, memory, disk, and replica count are usually diagnostic indicators. They explain why an SLI degrades, but are not necessarily direct SLIs. For example, low CPU does not prove high availability if consumers are blocked and queues go unprocessed.

### Defining Good Events and Bad Events

For a success ratio:

\[
SLI_{\mathrm{success}} =
\frac{\text{Number of validly completed logical operations}}
{\text{Total eligible logical operations}}
\]

Clarify:
- Are logical operations or network attempts counted?
- Is a retry counted as a new request?
- How is an operation classified if it timed out yet committed?
- Are requests rejected before accepting responsibility included in the denominator?
- Does an operation with duplicate side effects count as success?
- Is an operation with an undetermined outcome a bad event?

If each retry counts as an independent operation, the success ratio becomes distorted. For asynchronous workflows, track final state by logical operation ID.

## 4. Complete SLO Definitions

An SLO is more than a percentage. It requires:
- SLI and formula.
- Good/bad event definitions.
- Eligibility rules.
- Measurement window.
- Aggregation method.
- Justified exclusions.
- Data source and query version.
- Owner.
- Target and breach policy.

Example SLO:

~~~text
Name: Checkout journey success
SLI: verified checkout journeys / eligible checkout journeys
Target: >= 99.9%
Window: rolling 30 days
Latency companion: p99 <= 2.0 s
Source: synthetic + production journey telemetry
Exclusions: test traffic under declared namespace
Owner: Checkout service team
~~~

The example above illustrates structure. Actual targets must reflect business requirements and system capability.

### Do Not Conflate SLO with RTO

SLOs typically evaluate quality over a long window, whereas RTO evaluates recovery duration during an incident. You can measure an SLI continuously during a DR test, but report separately:
- SLI during the pre-fault phase.
- SLI during the degraded phase.
- Time when the SLI returns to target.
- Duration the passing state holds.
- RTO per the chosen definition.

A service may experience brief downtime yet generate a large volume of bad events within the measurement window; or it may meet RTO while long-term SLOs still suffer from recurring incidents.

## 5. Error Budgets and Degradation Bounds in Experiments

If an SLO is 99.9% success over a window, the allowable bad-event share defines the error budget. Error budgets help interpret fault impact and decide whether to proceed with changes.

However, an error budget is not a license to lose data or violate invariants. Safety limits, durability, and correctness can be independent hard constraints.

### Key Distinctions

- **SLO allowance:** acceptable bad-event level within the SLO window.
- **Experiment stop condition:** halt threshold protecting the environment or users.
- **RTO deadline:** time limit to restore functionality.
- **RPO limit:** maximum acceptable data loss.
- **Data correctness invariant:** non-negotiable condition, potentially requiring zero tolerance.

An experiment might be allowed to raise latency in a staging window, yet forbidden from creating duplicate payments or losing acknowledged transactions. State explicitly which bounds are objectives and which are hard stops.

## 6. Setting RTO Around Business Journeys

RTO must be defined for a function or journey with an explicit terminal outcome. A container starting, a database opening its port, or DNS updating does not by itself prove business recovery.

### Determining the Start Point

RTO can be measured from:
- When the fault actually starts.
- When the first journey is impacted.
- When monitoring detects the issue.
- When an incident is declared.

Pick one official definition per contract and record the other timestamps for analysis. Do not change the start milestone after seeing results.

### Determining the End Point

A journey is considered recovered when all mandatory conditions hold, for example:
- New synthetic operations complete end-to-end.
- Outcomes are persisted durably.
- Mandatory dependencies return valid results.
- Read-after-write or authoritative queries confirm state.
- Relevant SLIs stay within target.
- Passing state holds long enough across a settling window.

Then:

\[
RTO_{\mathrm{actual}} = T_{\mathrm{business\ recovery}} - T_{\mathrm{impact}}
\]

If the contract measures from disaster declaration, substitute the corresponding milestone and state it explicitly. Do not compare two results using different definitions.

### Technical Recovery vs. Business Recovery

Report separately:
- Infrastructure recovery.
- Component/service recovery.
- Traffic restoration.
- Business journey recovery.
- Full workflow completion.
- Reconciliation completion.

Some asynchronous steps may complete after synchronous journey RTO if the contract permits. In that case, set a separate deadline for async workflows and avoid declaring the entire business process complete prematurely.

## 7. Measuring RPO Using Real Data and Transactions

RPO bounds the recovery point. Verifying it requires knowing which data was sent, acknowledged, committed, and present after recovery.

### Transaction Manifest

Each test transaction should record:
- Logical transaction ID.
- Journey ID.
- Send timestamp.
- Timestamp when the caller received success.
- Commit/durable acknowledgment timestamp if available.
- Sequence or log position.
- Event IDs and dependency references.
- Pre-incident state.
- Post-restore/failover state.

The manifest must be stored independently from the datastore under test to avoid losing verification records alongside the system.

### Recovery Point Formula

With comparable timelines:

\[
RPO_{\mathrm{actual}} = T_{\mathrm{incident}} - T_{\mathrm{latest\ recoverable\ point}}
\]

This formula is an approximate time measure. For transactional data, supplement with ID and sequence reconciliation:
- Did any acknowledged writes vanish?
- What was the last recoverable transaction?
- Are there missing sequence gaps?
- Are there duplicate or partial transactions?
- Are datastores within the same journey consistent?

If clock skew is significant, use log sequences, commit indexes, transaction IDs, or watermarks instead of raw timestamps.

### Zero RPO

Zero RPO is meaningful only within a defined durability scope. Specify:
- Which failure types are covered.
- Which replication/quorum level must acknowledge before returning success.
- Whether external dependencies are in scope.
- Whether backup/restore and failover share the same semantics.
- How transactions with lost responses are classified.

Do not claim zero RPO merely because replication lag reads zero at a point in time.

## 8. Identifying Dependencies and the Critical Path

End-to-end RTO depends on multiple components. A journey may traverse an API gateway, identity service, business service, database, broker, consumers, and external providers.

### Dependency Map

For each journey, document:
- Components required to start.
- Components required to complete.
- Dependencies that can degrade or be bypassed.
- Authoritative data sources.
- Replication/backup mode.
- Failover mechanism.
- Startup/catch-up duration.
- Owner and runbook.
- Component-level RTO/RPO targets.

Do not mechanically sum the RTO of each dependency. Some recovery steps run in parallel; others lie on the critical path. Measure the actual timeline and identify what blocks business recovery.

### External Dependencies Outside Your Control

If a journey relies on a payment provider, identity provider, or SaaS service, distinguish:
- Recovery controlled by the owning system team.
- Recovery controlled by the external provider.
- Acceptable degraded mode.
- Compensating or retry actions once the provider recovers.

Reports must explicitly state test limitations and avoid attributing provider behavior to internal systems without evidence.

## 9. Cross-Datastore Consistency Reconciliation

A journey may update multiple systems. The order database might recover while a payment provider holds a different transaction state; an event broker might retain unprocessed messages; read models might lag.

### Example Invariants

- Orders confirmed paid must have a corresponding payment reference.
- One logical order does not generate multiple payment effects outside policy.
- Reservations do not exceed available inventory.
- Acknowledged events produce durable business effects per semantics.
- Total debits and credits must balance.
- Aggregate versions must not regress.
- Terminal workflow state must be completed, rejected, or compensated—never hung indefinitely.

### Reconciliation Workflow

1. Collect the manifest of logical transactions.
2. Query order and payment states.
3. Query reservation/inventory states.
4. Check event IDs, offsets, and consumer state.
5. Classify as committed, pending, rejected, compensated, duplicate, or unresolved.
6. Compare versions/sequences and invariants.
7. Log mismatches and assign owners.
8. Confirm consistency recovery only when all mandatory mismatches are resolved or reach a contract-accepted state.

Matching row counts do not prove consistency. ID-level reconciliation and business invariants are required.

## 10. Comparing Targets Against Actual Results

Each metric needs a target, actual, gap, verdict, and evidence.

| Metric | Target | Actual | Gap | Verdict |
|---|---:|---:|---:|---|
| Journey success SLI | 99.9% | 99.94% | +0.04 pp | Pass |
| p99 latency | <= 2.0 s | 1.8 s | 0.2 s below threshold | Pass |
| RTO | <= 20 min | 17 min | 3 min margin | Pass |
| RPO | <= 2 min | 4 min | Exceeded by 2 min | Fail |
| Data invariants | 0 violations | 0 | 0 | Pass |
| Backlog drain | <= 15 min | 22 min | Exceeded by 7 min | Fail if mandatory objective |

Values are illustrative. If a target was not measured, record **Not measured** or **Insufficient evidence** rather than marking Pass.

### Verdict Classification

- **PASS:** target met with sufficient evidence.
- **FAIL:** actual exceeds threshold or an invariant is violated.
- **PARTIAL:** part of the journey or some dependencies passed while others failed.
- **NOT MEASURED:** no measurement was captured.
- **INSUFFICIENT EVIDENCE:** numbers exist but lack provenance or traceability.
- **NOT APPLICABLE:** objective does not apply to the scenario, with justification.

Do not use a single overall green status to mask a failed critical objective.

## 11. Standardizing Comparison Windows and Conditions

Comparisons hold only when two measurements share identical definitions and equivalent conditions.

Record:
- Workload profile and request mix.
- Dataset size and key distribution.
- Build/image digest.
- Config version and effective config.
- Topology, region, and replica counts.
- Dependency versions/health.
- Warm-up and steady-state durations.
- Metric scrape interval and aggregation.
- Sampling policy.
- Timezone, clock source, and clock offset.
- SLI query/version.

If baseline and fault runs differ in request mix, do not compare aggregate percentiles without stratifying by route or operation. If histogram buckets changed, note it and recompute from raw data if possible.

### Comparing Multiple Runs

A single run can be skewed by noise or transient environment state. For critical scenarios, execute multiple controlled runs:
- Keep targets and acceptance criteria fixed.
- Record each run individually.
- Report min/median/max or appropriate quantiles.
- Flag outliers and investigation reasons.
- Do not cherry-pick the best run.
- Do not pool runs with differing configurations as a homogeneous set.

RTO/RPO in critical scenarios often require examining the worst observed result, not just the mean.

## 12. Evaluating SLOs During and After Faults

A DR test can generate a burst of bad events. Calculate impact using the same SLI/SLO definitions and separate test traffic from other traffic if policy allows.

### Measurement Windows

- Pre-fault baseline.
- Fault/impact window.
- Failover/recovery window.
- Settling window.
- Post-recovery steady state.

Report:
- Success ratio and latency in each window.
- Count of impacted logical operations.
- Error budget consumed.
- Timestamp when SLI returned to target.
- Count of post-recovery threshold breaches.
- SLIs broken down by dependency/region/route as needed.

If an SLO is a 30-day rolling target, a brief test cannot by itself prove 30-day SLO compliance. It provides evidence of behavior for the tested scenario and window. Evaluating long-term SLOs requires data over the full defined window.

### Do Not Exclude Test Traffic Arbitrarily

If test traffic is excluded from production SLIs, it needs explicit namespaces or labels, versioned rules, and consistent application. If the goal is evaluating real experience in a controlled experiment, test traffic can be tracked in a dedicated metric. Do not alter exclusions after viewing results.

## 13. Measuring Component and Journey Recovery Times

To locate bottlenecks, record distinct milestones:
- Fault start.
- User impact start.
- Detection.
- Incident declaration.
- DR decision.
- Fencing/leader change.
- Replica promotion or restore start/end.
- Routing update.
- First valid request.
- First completed journey.
- Stable journey recovery.
- Data catch-up.
- Reconciliation completion.
- Backlog drain.
- Failback completion.

Milestones may overlap in parallel. Do not sum every duration into RTO if they run concurrently. Use the timeline to trace the critical path to business recovery.

### Settling Window

A single successful request can be transient. Define a settling window before the run—for example, journey success and latency meeting target continuously over a specified interval, with zero invariant violations or degraded dependencies.

The settling window must fit traffic frequency, batch cycles, and replication lag. If traffic is low, synthetic probes must run frequently enough to establish evidence.

## 14. Measuring Backlog and Post-Recovery Goodput

An API may accept requests again while queues still hold large backlogs. If async steps are mandatory parts of the journey, business recovery is not yet complete.

Monitor:
- Queue depth and oldest message age.
- Enqueue rate and verified completion rate.
- Consumer lag and partition skew.
- Retries and dead-letter queues.
- In-flight operations.
- Goodput by logical transaction ID.
- Backlog drain time.

If initial backlog is \(Q_0\), incoming work rate is \(\lambda\), and verified completion rate is \(\mu\), when \(\mu > \lambda\):

\[
T_{\mathrm{drain}} \approx \frac{Q_0}{\mu-\lambda}
\]

This is an approximation assuming relatively steady rates. Use verified goodput rather than attempt throughput; retries can inflate attempt counts without increasing completed logical operations.

Set separately:
- RTO for the synchronous journey portion.
- Deadline for async completion.
- Backlog drain objective.
- Reconciliation deadline.

Do not declare a workflow complete while mandatory steps remain queued or unresolved.

## 15. Designing Test Scenarios to Align Objectives

A scenario must connect targets to faults and evidence.

| Scenario | Fault | Primary Objective |
|---|---|---|
| Instance loss | Stop a node | SLI, routing, failover time |
| Zone loss | Isolate a zone | RTO, quorum, replica availability |
| Region loss | Isolate a region | End-to-end RTO/RPO |
| Database primary failure | Prevent primary from serving | RPO, promotion, transaction durability |
| Broker outage | Stop broker/consumer | Event durability and backlog |
| Dependency timeout | Slow or unresponsive dependency | SLI, retries, circuit breaker |
| Corrupt/restore test data | Restore test snapshot | RPO, consistency, and integrity |
| Network partition | Block communication between failure domains | Split brain, stale writes, convergence |
| External provider outage | Provider sandbox unavailable | Unknown transactions and reconciliation |
| Failback | Switch back to initial topology | Consistency and write ownership |

### Sample Test Case

**ID:** REL-OBJECTIVES-ALIGNMENT-01

**Objective:** align SLI/SLO, RTO, and RPO of the order-creation journey during primary region loss.

**Preconditions:**
- Journey and terminal states are defined.
- SLI/SLO and RTO/RPO targets are approved.
- Synthetic tenant and transaction manifest exist.
- Authoritative data sources are available for reconciliation.
- Failover, replication, queues, and dependencies are observable.
- Stop conditions and kill switch are ready.

**Execution:**
1. Run baseline with the defined workload.
2. Record transaction IDs, sequences, and confirmed outcomes.
3. Inject fault and record T_fault/T_impact.
4. Monitor SLIs, error budget, and dependency states.
5. Execute failover/fencing per runbook.
6. Run synthetic journeys continuously until business recovery is reached.
7. Reconcile the transaction manifest against post-recovery data.
8. Check invariants across orders, payments, inventory, and events.
9. Measure queue drain, async completion, and reconciliation.
10. Compute actual SLI, RTO, and RPO per locked definitions.
11. Compare target/actual/gap and assign verdicts.
12. Archive evidence, limitations, and follow-up actions.

**Acceptance criteria:**
- Journey SLI meets target within the applicable scope/window.
- Business RTO does not exceed target.
- RPO stays within limit with zero loss of acknowledged writes outside contract.
- Data invariants hold.
- Mandatory dependencies and async workflows meet deadlines.
- Evidence is sufficient to recompute results.
- All limitations or unmeasured parts are disclosed.

## 16. Evidence Structure for Each Objective

An evidence record should link:
- Objective ID.
- SLI/SLO/RTO/RPO definition version.
- Experiment ID and Run ID.
- Scenario/Fault ID.
- Journey ID.
- Service/dependency.
- Build/config/topology.
- Measurement window.
- Query or calculation version.
- Artifact locator.
- Data quality.
- Owner and timestamp.

### Sample Evidence Index

~~~yaml
run_id: REL-OBJECTIVES-ALIGNMENT-01
objectives:
  - objective_id: CHECKOUT-SLO-01
    type: SLO
    target: "success_ratio >= 99.9%"
    actual: "99.94%"
    verdict: PASS
    evidence:
      - synthetic-journey-results
      - sli-query-export
  - objective_id: CHECKOUT-RTO-01
    type: RTO
    target: "<= 20 minutes"
    actual: "17 minutes"
    verdict: PASS
    evidence:
      - incident-timeline
      - business-recovery-probe
  - objective_id: CHECKOUT-RPO-01
    type: RPO
    target: "<= 2 minutes"
    actual: "4 minutes"
    verdict: FAIL
    evidence:
      - transaction-manifest
      - recovered-ledger-export
      - reconciliation-report
~~~

Values are illustrative examples. Actual reports must use real targets, actuals, and run artifacts.

### Evidence Quality

Assess each source:
- Complete: data meets all requirements.
- Partial: partially missing, with missing scope known.
- Unavailable: source unusable.
- Unknown: completeness unverified.

Do not mark PASS if queries did not cover the full window, traces had unclear sampling, or the transaction manifest was not independent. Missing evidence is a finding to report, not a reason to assume the target passed.

## 17. Writing Conclusions and Gap Analyses

Conclusions should separate:
1. What was observed.
2. Corresponding target.
3. Actual value and calculation method.
4. Supporting evidence.
5. Verdict.
6. Limitations.
7. Residual risk.
8. Actions, owner, and deadline.

### Example Conclusion

- Checkout success SLI during the fault window dropped to 98.7%, below the 99.9% target.
- Business journey recovery completed after 17 minutes, meeting the 20-minute RTO.
- Actual RPO was 4 minutes, exceeding the 2-minute target.
- Reconciliation found zero duplicate payments, but identified three caller-confirmed transactions missing from the recovered ledger.
- Database failover completed quickly; the main delay lay in replication catch-up and payment state synchronization.
- Conclusion: RTO passed, RPO failed; overall reliability objectives cannot be declared met.
- Action: adjust durability acknowledgment, add transaction reconciliation, and rerun the scenario after changes.

Conclusions must rest on evidence. Do not infer a single root cause if multiple changes occurred simultaneously or data lacks isolation.

## 18. Common Pitfalls

**Combining SLI/SLO with RTO/RPO.** They measure different objectives. Report each separately.

**Using health checks as business recovery.** Endpoints may be healthy while journeys fail. Run end-to-end synthetic checks.

**Measuring RTO until containers are Running.** Pick the end milestone based on verified business functionality.

**Using replication lag as RPO.** Reconcile actual transactions after recovery.

**Relying only on row counts.** One missing record and one duplicate can cancel out. Use ID-level reconciliation and invariants.

**Ignoring dependencies.** An internal service may recover while external providers or consumers are unready. Build a dependency map.

**Failing to define the SLI denominator.** Retries, rejected requests, and unresolved operations distort ratios. Document eligibility rules.

**Measuring a 30-day SLO with a short test.** One run proves behavior only in that scenario and window. Use full-window data for long-term SLO conclusions.

**Using mean RTO to mask bad runs.** Report individual runs and appropriate distributions; state the worst observed result.

**Computing RTO by summing all durations.** Many steps run concurrently. Use the timeline and critical path.

**Claiming zero RPO from lag metrics alone.** Verify acknowledged transactions and recovery points.

**Ignoring async backlogs.** APIs may operate while workflows remain incomplete. Set separate deadlines for completion and reconciliation.

**Assigning PASS when evidence is missing.** Use Not measured or Insufficient evidence.

**Changing targets after viewing results.** Lock objectives and acceptance criteria before the run.

## 19. Checklist for Aligning Reliability Objectives, RTO, and RPO

### Defining Objectives

- [ ] Journeys and terminal business outcomes are defined.
- [ ] SLIs include formulas, good/bad events, and eligibility rules.
- [ ] SLOs define targets, measurement windows, exclusions, and owners.
- [ ] RTO has clear start and end milestones.
- [ ] RPO has clear data semantics, transaction identity, and recovery point.
- [ ] Hard safety constraints and stop conditions are separated from error budgets.
- [ ] Dependency map and critical path are documented.

### Designing and Executing Tests

- [ ] Workload, dataset, build, configuration, and topology are recorded.
- [ ] An independent transaction manifest is prepared.
- [ ] Synthetic journeys run before, during, and after the fault.
- [ ] Fault scenarios, kill switch, and owner are identified.
- [ ] Detection, failover, traffic restoration, and business recovery timestamps are recorded.
- [ ] Replication, backups, queues, and async workflows are observed.
- [ ] Failback and reconciliation are tested when in scope.

### Reconciling Results

- [ ] Actual SLIs are computed using the proper window and query version.
- [ ] Long-term SLO verdicts are not inferred from a single short run.
- [ ] Actual RTO uses the defined milestones.
- [ ] Actual RPO is verified via transaction IDs/sequences.
- [ ] Acknowledged writes, duplicates, missing records, and unresolved items are classified.
- [ ] Cross-dependency invariants are checked.
- [ ] Backlog drain and async completion are reported separately.
- [ ] Target, actual, gap, and verdict are presented for each objective.
- [ ] Evidence quality and limitations are explicitly stated.
- [ ] Remediation actions have owners and deadlines.

Aligning reliability objectives, RTO, and RPO is valuable only when each objective is defined independently, measured by journey and authoritative data, and compared against actual results within the same scope. When SLIs/SLOs reflect service quality, RTO reflects business recovery time, RPO reflects the recoverable data point, and cross-dependency invariants are reconciled, teams can clearly conclude which objectives passed, which missed, and what evidence remains missing.
