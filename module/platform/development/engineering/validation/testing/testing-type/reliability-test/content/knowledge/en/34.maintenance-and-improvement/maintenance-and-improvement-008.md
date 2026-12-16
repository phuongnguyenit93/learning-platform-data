# Eliminating Duplicate Scenarios While Preserving Protective Evidence

Reliability test suites tend to grow steadily over time. Each incident, defect, or architectural change can add a new test. Over multiple improvement cycles, several tests may end up exercising the same code path or failure mode with nearly identical configurations. Running all of them on every pull request slows CI, drives up environment costs, and makes it harder for teams to see which tests genuinely guard distinct risks.

However, deleting a test just because its name looks similar or its outcome resembles another test can strip away a vital layer of protection. Two scenarios that both produce timeout errors may be testing completely different causes: one slows down a dependency, while the other exhausts a connection pool. They can share a symptom while proving distinct recovery behaviors.

The maintenance goal is to **eliminate redundant execution while preserving defect-detection capability and traceable evidence**. That requires comparing failure mechanisms, preconditions, faults, boundaries, assertions, recovery paths, and evidence—then consolidating under control, re-verifying coverage, and archiving decision history.

This lesson belongs to the **Maintenance and Improvement** chapter of the **reliability testing** module, focusing on **Eliminating Duplicate Scenarios While Preserving Protective Evidence**. It covers auditing suites, determining scenario equivalence, selecting representative tests, retaining oracles and evidence, validating post-cleanup coverage, and maintaining protection for SLIs/SLOs, data consistency, and RTO/RPO.

## 1. Why Duplicate Scenarios Appear

Test suites commonly accumulate organically from multiple sources:
- Regression tests added after each incident.
- Multiple teams writing tests against the same dependency or API.
- Tests copied and renamed to check slight variants.
- The same failure scenario automated across multiple layers.
- Old tests replaced without being removed from pipelines.
- CI matrices executing identical scenarios with parameters that add no new coverage.
- New composite tests covering assertions from older tests while legacy tests remain active.
- Manual tests automated without recording lineage to existing suites.

A large suite is not inherently bad. Similar tests may legitimately belong in different schedules, environments, or test layers. Problems arise when execution costs climb without proportional gains in protection, or when duplication muddies test interpretation.

### 1.1. Identical Names Do Not Prove Identical Behavior

Two similarly named tests may differ in:
- Dependency or failure domain.
- Fault injection point.
- Load level and concurrency.
- Fault timing within the workflow.
- Request or transaction types.
- Verified invariants.
- Recovery paths and pass conditions.
- Measured SLIs, RTO, or RPO.
- Protocol versions or topologies.

Conversely, two differently named tests may execute the exact same request sequence, fault profile, and assertions. Always compare actual behavior and mechanics rather than relying on names.

### 1.2. The Cost of Duplication

Duplicate scenarios can:
- Inflate CI runtimes and feedback delays.
- Increase cluster, database, traffic, and fault-injection environment costs.
- Trigger multiple alerts or failure reports for a single defect.
- Multiply flaky failures without adding coverage.
- Force teams to update identical assertions in multiple places.
- Obscure which test serves as the authoritative source of evidence.
- Create false confidence when dashboards count test volume instead of protected failure modes.

Never pursue test-count reduction for its own sake. Reduce only when backed by proof that protection stays intact or improves.

## 2. Distinguishing Duplication, Overlap, and Complementary Coverage

Keep three concepts distinct.

### 2.1. Exact Duplicate

Two tests are exact duplicates when they verify the same contract across the same boundary, preconditions, triggers, failure mechanism, oracles, and recovery expectations, and any differences introduce no meaningful condition.

For example, two tests that both:
1. Issue a read request for the same data type.
2. Inject the identical timeout on the same endpoint.
3. Verify the same error response.
4. Enforce the same latency threshold.
5. Run against the same fixture and profile.
6. Check no additional assertions.

If one test merely changes a name or test ID without altering protection, they can be merged or one retired.

### 2.2. Overlapping Coverage

Two tests may share partial coverage while each still tests a distinct risk.

Example:
- Test A injects latency into a dependency and checks the retry budget.
- Test B resets connections to the dependency and checks connection pool recreation.

Both traverse the dependency client and may surface timeouts, yet their failure mechanisms and resource recovery paths differ. They overlap on the service path without being duplicates.

A composite test can replace two legacy tests only if it genuinely executes every assertion and triggers both failure mechanisms. Merely putting two tests in one file or job does not prove preserved coverage.

### 2.3. Complementary Coverage

Two tests complement each other when they verify different facets of the same risk:
- One verifies failover detection; another verifies post-failover data consistency.
- One checks overload admission control; another checks post-spike queue draining.
- One checks request timeouts; another checks whether cancellation releases connections.
- One checks primary loss; another checks failback and stale-writer fencing.

Retain these tests, or replace them only with a redesigned scenario proven to cover every facet.

### 2.4. Initial Decision Table

| Relationship Between Tests | Indicators | Typical Action |
|---|---|---|
| Exact duplicate | Identical failure mechanism, boundary, assertions, and recovery | Merge or keep one representative test |
| Partial overlap | Distinct assertions or triggers exist | Keep both or merge with explicit traceability |
| Complementary | Guard distinct dimensions of risk | Keep both |
| Different execution layers | Same scenario serving smoke/regression/soak goals | May keep on separate schedules |
| Insufficient evidence | Missing metadata or artifacts | Do not delete; collect evidence first |
| Flaky/unstable | Outcomes fluctuate across runs | Investigate root cause; never treat as duplicate |

## 3. Defining a Scenario Signature

Systematic comparison requires standardized scenario metadata. A scenario signature can include:

1. **Risk/requirement:** risk or contract being protected.
2. **SUT boundary:** services, dependencies, resources, and failure domains.
3. **Preconditions:** topology, versions, data state, and baseline.
4. **Workload:** operation mix, rates, concurrency, duration, and seeds.
5. **Fault mechanism:** fault type, target, intensity, timing, and duration.
6. **Expected behavior:** degraded mode, timeouts, retries, failover, or rejection.
7. **Oracle/assertions:** responses, invariants, audit records, metrics, and traces.
8. **Recovery:** fault removal, resume, reconciliation, and stable window.
9. **Acceptance:** SLIs/SLOs, RTO/RPO, latency, and correctness thresholds.
10. **Evidence:** manifests, logs, traces, metrics, reports, and artifact references.

Two scenarios are equivalent only when critical fields match for the test objective. Non-semantic differences like fixture names or run IDs are fine; never ignore differences in fault timing, state transitions, or oracles.

### 3.1. Illustrative Scenario Signature

~~~yaml
scenario_id: REL-DEP-014
risk_id: DEPENDENCY-TIMEOUT-RECOVERY
sut_boundary:
  - checkout-service
dependency: inventory-api
preconditions:
  topology: 3-replicas
  data_state: seeded-test-inventory
workload:
  operation: reserve-stock
  concurrency: 40
  arrival_rate_rps: 100
fault:
  type: response-latency
  target: inventory-api
  delay_ms: 1800
  timing: after-request-admission
assertions:
  - retry_budget_not_exceeded
  - no_duplicate_reservation
  - request_deadline_respected
  - pool_returns_to_baseline
recovery:
  fault_removed: true
  stable_window_seconds: 120
acceptance:
  critical_slo: checkout-availability
  rto_seconds: 30
  rpo: zero-acknowledged-write-loss
~~~

A signature is a structured specification, not proof the test actually executed. Run manifests must store actual observed values and events confirming the scenario ran faithfully.

## 4. Comparing by Failure Mechanism, Not Just Symptoms

A symptom is what is observed; a mechanism is how the failure is produced. Multiple mechanisms can manifest identically.

| Symptom | Mechanism A | Mechanism B | Distinguishing Evidence |
|---|---|---|---|
| Request timeout | Slow dependency response | Connection pool exhaustion | Dependency latency, pool wait/usage |
| HTTP 503 | Circuit breaker open | Admission control rejection | Breaker state, rejection reason |
| Queue backlog | Reduced consumer throughput | Producer burst exceeding capacity | Arrival/completion rates, consumer health |
| Stale reads | Replica lag | Missing cache invalidation | Commit position, cache version |
| Slow failover | Delayed failure detection | Slow promotion/recovery | Detection and promotion timestamps |
| Duplicate worker processing | Message redelivery | Retry generating new operation ID | Message ID, logical operation ID, dedupe audit |
| High CPU with zero progress | Retry/livelock | Load generator amplifying retries | Attempt source, useful completion rate |

If two tests both assert HTTP 503 while injecting different mechanisms, you cannot discard one simply because the response matches. One guards circuit-breaker behavior; the other guards admission control.

### 4.1. Tie Assertions to Contracts

Do not compare status codes alone. Ask:
- Are requests rejected with the expected reason?
- Are data invariants preserved?
- Are retries bounded?
- Are resources released?
- Are queues bounded?
- Does recovery finish within RTO?
- Do acknowledged writes survive recovery?
- Does the service return to a stable window?

Tests sharing a symptom can enforce distinct assertions protecting separate contracts.

## 5. Building a Coverage Matrix Before Removing Tests

A coverage matrix links risks/requirements to scenarios, fault mechanisms, oracles, and evidence. It is key to proving test removal creates no blind spots.

Example:

| Risk ID | Failure Mechanism | Protecting Scenario | Primary Oracle | Evidence |
|---|---|---|---|---|
| DEP-01 | Dependency latency | REL-DEP-014 | Retry budget, deadline | Traces + retry metrics |
| DEP-02 | Connection reset | REL-DEP-019 | Pool recovery, no leak | Pool metrics + client results |
| DATA-03 | Duplicate retries | REL-DATA-006 | Idempotency invariant | Transaction audit |
| FO-02 | Primary loss | REL-FO-011 | Failover RTO | Election timeline |
| FO-03 | Stale writer post-failover | REL-FO-017 | Fencing invariant | Write audit + term |
| LOAD-04 | Queue overload | REL-LOAD-021 | Bounded queue and drain | Queue age + throughput |

One scenario can cover multiple risks; one risk may demand multiple scenarios. Never force artificial one-to-one mappings.

### 5.1. Coverage Dimensions

Beyond risk IDs, stratify coverage across:
- Normal, peak, and overload states.
- Dependency types and failure domains.
- Processes, nodes, zones, and regions.
- Cold starts, warm states, and post-failover states.
- Reads, writes, transactions, and background workflows.
- Before, during, and after commit.
- Detection, containment, recovery, and reconciliation.
- Tenants, workload classes, and priorities.
- Code/config/schema versions.

A test covering only one dimension cannot stand in for the whole risk if remaining dimensions matter.

## 6. Auditing the Current Suite

Before changing anything, collect metadata and execution history.

### 6.1. Inventory Scenarios

Each record should capture:
- Stable scenario ID.
- Name and owner.
- Risk/requirement ID.
- Repo/path and test entry point.
- CI job/stage.
- Tags and test layer.
- SUT boundary and dependencies.
- Fault profile.
- Assertions/oracles.
- Last successful run and last failure.
- Runtime distribution.
- Flaky rate or rerun count.
- Artifact retention location.
- Deprecation status, if any.

### 6.2. Collect Execution History

Do not inspect only the latest run. Review a representative history window:
- Run counts.
- Pass/fail/inconclusive breakdown.
- Failure signatures.
- Build/config versions.
- Runtime p50/p95.
- Retry counts.
- Environments and topologies.
- Defects/incidents historically caught by the test.
- Evidence completeness.

A test that rarely fails may guard a severe, infrequent failure mode. Low failure frequency is never sufficient grounds for deletion.

### 6.3. Identify Test Origins

Tests may live at:
- Unit/integration layers.
- Service contract suites.
- Component fault injection.
- End-to-end resilience suites.
- Soak/long-running suites.
- Scheduled disaster recovery drills.
- Manual operational exercises.

Having the same scenario across multiple layers can be valid because each layer proves something distinct. Unit tests verify logic fast; fault-injection tests verify integrated runtime behavior; DR exercises verify operational procedures and recovery evidence.

## 7. Identifying Exact Duplicates Eligible for Consolidation

A practical workflow:

1. Standardize metadata and scenario signatures.
2. Group tests by risk ID, SUT boundary, and failure mechanism.
3. Compare preconditions, workloads, fault timings, and targets.
4. Compare each assertion and oracle.
5. Compare recovery expectations and evidence outputs.
6. Inspect execution history and incident lineage.
7. Classify pairs as exact duplicate, overlap, complementary, or unknown.
8. Propose representative scenarios and mappings from old to new test IDs.
9. Run representative tests under identical conditions as the legacy tests.
10. Retire legacy tests only after coverage and evidence pass verification.

Never delete tests merely because two files share similar code or call the same helper. Shared helpers can mask differences in inputs, timing, or assertions.

### 7.1. Required Evidence Before Removal

At minimum:
- Legacy scenarios and chosen representative scenario.
- Diff of preconditions, faults, and assertions.
- Before/after coverage matrix.
- Justification why any differences preserve protection.
- Fresh runs proving the representative scenario works.
- Mapping from legacy IDs to new IDs.
- Owner review and deprecation sign-off.
- Rollback plan if a coverage gap emerges.

If any key piece of evidence is missing, keep the test until evaluation is complete.

## 8. Merging Tests Without Losing Assertions

When two tests truly duplicate setup, a single representative scenario can carry multiple assertions—provided each assertion remains an identifiable unit with its own ID or description.

For example, two legacy tests both inject dependency latency:
- Test A verifies deadlines and retry budgets.
- Test B verifies pool release and queue draining.

If fault setup is identical and a single run cleanly observes both behaviors, one scenario can verify all four assertions. If assertions demand different timings or initial states, separate them into explicit phases or keep them as separate scenarios.

### 8.1. Multi-Phase Single Runs

One test case may contain multiple phases if:
- Each phase has explicit preconditions.
- State resets or checkpoints properly between phases.
- Fault application and removal are verified.
- Assertions bind explicitly to their corresponding phase.
- An early-phase failure never skips later phases while reporting overall pass.
- Evidence distinguishes phase-by-phase outcomes.

If an early phase fails and halts execution, never report all assertions as executed. Reports must list which phases ran, which skipped, and why.

### 8.2. When to Keep Tests Separate

Keep tests separate when:
- Fault mechanisms differ.
- Failure timings differ.
- Recovery paths differ.
- One test requires distinct environment or fault permissions.
- Runtimes and execution schedules differ vastly.
- One scenario risks polluting state for the next.
- Isolation sharpens root-cause diagnosis.
- Independent failures require distinct CI gates or owners.

Suite optimization must never make diagnosing failures harder.

## 9. Selecting Representative Tests by Risk

When picking one test to retain from duplicates, optimize for protection and evidence quality—not raw speed alone.

Criteria:
- Covers the critical failure mechanism and boundary.
- Comprehensive, independent assertions.
- Reproducible with low flakiness.
- Fault injector verifies apply and remove events.
- Oracles reliably catch target defects.
- History of catching defects or guarding past incidents.
- Runtime fits the target CI stage.
- Clear owner and maintenance path.
- Failure artifacts support thorough investigation.

A fast test checking only HTTP responses may hold less value than a longer test verifying transaction audits and recovery proof. Keep the fast test as smoke and schedule the deeper test appropriately.

### 9.1. Tiered Execution Schedules

| Tier | Objective | Possible Cadence |
|---|---|---|
| Fast smoke | Catch basic regressions, setup issues, and contract breaks | Every pull request |
| Component resilience | Verify dependency faults and recovery at narrow boundaries | Every merge or nightly |
| End-to-end reliability | Validate journeys, data consistency, and failover | Nightly or pre-release |
| Soak/long-running | Catch leaks, drift, and time-dependent degradation | Scheduled |
| Disaster recovery | Prove backup/restore, RTO/RPO, and operational readiness | Scheduled or release milestones |

This tiering is illustrative. Actual cadences depend on criticality, cost, and feedback speed. Never remove a critical guardrail from release gates solely because it runs slowly without putting alternative protection in place.

## 10. Preserving Protective Evidence When Deprecating Tests

When a test leaves the active schedule, its historical evidence retains audit and traceability value. Never purge historical artifacts alongside test code.

An evidence record should retain:
- Legacy scenario ID.
- Replacement scenario ID.
- Protected risk/requirement IDs.
- Test and harness versions.
- Build/config/environment metadata.
- Workload and fault manifests.
- Actual fault application/removal events.
- Executed assertions and outcomes.
- Metrics, traces, logs, and invariant reports.
- RTO/RPO measurements where applicable.
- Run IDs and timestamps.
- Artifact checksums/digests.
- Retention policy and access permissions.
- Deprecation rationale and reviewer.

### 10.1. Evidence Lineage

Each replacement scenario should link back to retired tests and protected risks. Example:

~~~text
Risk DEP-01
   |
   +-- REL-DEP-014 (deprecated)
   |       |
   |       +-- Evidence run 2026-10-12
   |       +-- Incident regression INC-204
   |
   +-- REL-DEP-031 (replacement)
           |
           +-- Preserves assertions A-01, A-02
           +-- Adds assertion A-07
           +-- Evidence run 2026-12-10
~~~

Lineage answers:
- Why was the old test retired?
- Which risks does the new test protect?
- Which assertions were preserved?
- Where is historical evidence stored?
- Which past regressions did the legacy test catch?
- When the replacement changes, which protections need re-evaluation?

Never substitute historical evidence for current validation once builds, topologies, configs, or contracts have shifted significantly.

### 10.2. Keeping Artifacts Immutable

Store artifacts indexed by Run ID with integrity digests. If reports are redacted or transformed, retain originals per retention policy or log transformations and provenance. Do not store dashboard screenshots alone; preserve machine-queryable data wherever policy allows.

## 11. Proving the Representative Test Preserves Protection

Post-consolidation, verify the replacement still catches the defects legacy tests guarded.

Methods:
- Execute the replacement and verify every assertion runs.
- Replay equivalent fault profiles in an isolated environment.
- Re-run against historical regression fixtures where reproducible.
- Use mutation testing or fault seeding to prove oracles detect target failures.
- Audit coverage matrices and traceability links.
- Compare output schemas and evidence bundles.
- Verify phase failures are never swallowed.
- Obtain sign-off from risk and test owners.

### 11.1. Mutation / Fault Seeding

Deliberately inject small defects into fixtures or mocks to verify assertions fire. Examples:
- Remove retry caps to test retry-budget assertions.
- Skip connection release to test pool-recovery assertions.
- Disable fencing checks in fixtures to test stale-writer oracles.
- Omit restoring a key post-failover to test reconciliation.
- Drop an event ack to test message-durability assertions.

Mutations belong strictly in isolated fixtures or test environments—never inject experimental faults into production. If the replacement misses a mutation that legacy tests caught, there is insufficient basis to delete legacy tests.

### 11.2. Compare Protection, Not Just Pass/Fail

Two passing tests are not necessarily equivalent. Compare:
- Triggered failure modes.
- Actually executed assertions.
- Oracle data completeness.
- Verified fault injection effectiveness.
- Exercised recovery paths.
- Traceable evidence.
- Detection of representative defects.

A replacement passing because the fault injector failed to apply is an invalid test, not a successful consolidation.

## 12. Handling Flaky Tests During Suite Cleanup

Flaky tests are often mistaken for duplicates because they add CI noise. Yet flakiness and duplication are separate problems.

Flakiness stems from:
- SUT race conditions.
- Timing assumptions inside tests.
- Environmental noise.
- Load generator saturation.
- Nondeterministic fault-injector timing.
- Shared test data.
- Incomplete cleanup.
- Assertions relying on unguaranteed ordering.

Remediation:
1. Record failure signatures and seeds.
2. Classify product vs. environment vs. tooling causes.
3. Determine reproducibility.
4. Fix the root cause or mark time-bound inconclusive.
5. Maintain risk coverage during investigation.
6. Deprecate only when a verified replacement guarantees equivalent protection.

Never delete a test catching rare races merely because it fails sporadically. Flaky failures can be evidence of genuine reliability bugs.

## 13. Protecting SLIs/SLOs, RTO, and RPO After Suite Reduction

Assess every removal against risks and operational objectives.

### 13.1. SLIs/SLOs

Retain verification of:
- Request success/error rates.
- Tail latency.
- Retry and timeout budgets.
- Queue age and throughput.
- Resource saturation/leaks.
- Business invariants.
- Stable recovery windows.

If two tests measure the same SLI under different failure modes, both may remain necessary. Sharing a metric does not imply sharing a risk.

### 13.2. RTO

A test may track detection time, promotion time, first successful request, and stable recovery. When consolidating, keep those milestones distinct; a single "total duration" metric hides which stage slowed down.

### 13.3. RPO

Preserve evidence of:
- Pre-fault acknowledged write IDs.
- Commit positions or durable log positions.
- Surviving data post-recovery.
- Missing/duplicate transactions.
- Reconciliation outputs.
- Verified recovery-point timestamps.

Never replace an RPO test with one checking only health endpoints or basic request success.

### 13.4. Data Consistency

Retain oracles for:
- Lost updates.
- Duplicate side effects.
- Stale reads per consistency contracts.
- Split-brain/stale writers.
- Message loss or redelivery.
- Post-rollback and post-replay invariants.

If a slated-for-removal scenario is the sole check for an invariant, migrate its assertions to the replacement before deprecating.

## 14. Controlled Deprecation Workflow

Execute cleanup via structured steps:

1. **Inventory:** collect test catalogs and execution histories.
2. **Normalize:** standardize scenario signatures and risk tags.
3. **Compare:** classify exact duplicates, overlaps, complements, and unknowns.
4. **Map:** produce before/after coverage matrices.
5. **Select:** pick representative scenarios by risk and evidence quality.
6. **Merge:** consolidate assertions/fault phases without sacrificing isolation or diagnosability.
7. **Validate:** execute replacements and verify faults/oracles.
8. **Review:** obtain owner sign-off on risk coverage and CI placement.
9. **Deprecate:** unschedule legacy tests while retaining source/artifact lineage per policy.
10. **Observe:** monitor subsequent runs for coverage gaps.
11. **Rollback:** restore legacy tests if replacements regress or miss gaps.

Assign owners and records to every step. Never bulk-delete tests using scripts matching only file names or text similarity.

### 14.1. Deprecate First, Delete Later

Mark legacy tests deprecated and pull them from CI gates for a defined observation period while retaining source and history. Once replacements stabilize and reviews finish, source removal can follow repository policy. Historical artifacts and mappings must remain under retention policy.

This reduces risk whenever confidence across multiple builds or environments is still accumulating.

## 15. Example: Merging Two Dependency Timeout Tests

Suppose a suite contains two tests:

- `REL-DEP-014`: injects response latency into the inventory API; checks retry budgets and request deadlines.
- `REL-DEP-022`: injects response latency into the inventory API; checks connection release and queue recovery.

Both use identical topologies, workloads, and fault durations. On inspection, the fault mechanism is identical while assertions differ.

A replacement scenario can:
1. Keep the same fault manifest.
2. Record retry attempts and deadline outcomes.
3. Monitor connection pool wait/active/idle metrics.
4. Monitor queue depth and oldest age.
5. Remove the fault and verify pool/queues return to a stable window.
6. Run invariant checks ensuring zero duplicate reservations.
7. Emit evidence tagged by individual assertion ID.

Before deprecating the old tests:
- Run the replacement using identical seeds and profiles.
- Verify both assertion groups execute.
- Seed a mutation blowing past retry budgets to verify detection.
- Seed a connection-leak fixture to verify pool-leak assertions.
- Compare artifacts and mappings.
- Retain `REL-DEP-014`/`022` history alongside evidence lineage.

If the tests differed in timing or one tested connection resets instead of latency, they are not exact duplicates; keep them separate or isolate each fault mechanism into its own phase.

## 16. Example: Never Merge Two Failover Tests Merely Because Both Measure RTO

Test A crashes the primary process and measures failover detection/promotion. Test B severs network connectivity across failure domains and checks quorum, fencing, and data consistency.

Both may measure RTO and request availability, yet:
- Process crashes do not recreate network partition dynamics.
- Network partitions risk stale writers or split-brain.
- Quorum and fencing assertions exist only in Test B.
- Recovery paths and evidence differ.

Never drop one simply because dashboards report the same RTO metric. Standardize reporting schemas and dashboards if desired, while preserving both scenarios for their distinct failure mechanisms.

## 17. Sample Coverage Mapping and Deprecation Record

~~~yaml
change_id: REL-SUITE-CLEANUP-008
decision: merge-exact-overlap
review_status: approved-pending-observation

retired_scenarios:
  - scenario_id: REL-DEP-014
    reason: same-fault-and-boundary
    evidence_archive: artifacts/REL-DEP-014/
  - scenario_id: REL-DEP-022
    reason: assertions-preserved-in-replacement
    evidence_archive: artifacts/REL-DEP-022/

replacement:
  scenario_id: REL-DEP-031
  risk_ids:
    - DEP-01
    - DEP-02
  preserved_assertions:
    - retry_budget_not_exceeded
    - request_deadline_respected
    - pool_returns_to_baseline
    - queue_drains_within_budget
    - no_duplicate_reservation
  added_assertions:
    - recovery_stable_window
  fault_manifest: manifests/REL-DEP-031.yml

validation:
  replacement_run_ids:
    - RUN-2026-12-10-001
    - RUN-2026-12-10-002
  fault_application_verified: true
  mutation_checks_passed: true
  evidence_bundle_complete: true

lineage:
  old_to_new:
    REL-DEP-014: REL-DEP-031
    REL-DEP-022: REL-DEP-031

retention:
  preserve_historical_artifacts: true
  preserve_run_manifests: true
  retain_source_during_observation: true

rollback:
  restore_retired_scenarios_if:
    - replacement_assertion_regresses
    - uncovered_failure_mode_detected
    - evidence_collection_becomes_incomplete
~~~

Records must reflect reality. Mark approved only after reviews complete; never mark validation passed until fault and mutation checks are verified.

## 18. Sample Post-Cleanup CI Gate

~~~yaml
reliability_suite:
  pull_request:
    - scenario_id: REL-DEP-031
      required: true
      timeout_minutes: 8
      evidence:
        - request_results
        - retry_metrics
        - pool_metrics
        - invariant_report

  nightly:
    - scenario_id: REL-FO-011
      required: true
      evidence:
        - failover_timeline
        - replication_position
        - rto_report
        - rpo_reconciliation
    - scenario_id: REL-LOAD-021
      required: true
      evidence:
        - queue_age
        - throughput
        - resource_metrics

  scheduled_soak:
    - scenario_id: REL-SOAK-004
      required: true
      evidence:
        - resource_trends
        - error_rate
        - latency_distribution
        - recovery_window

  deprecation_policy:
    require_coverage_mapping: true
    require_owner_review: true
    require_replacement_validation: true
    preserve_historical_artifacts: true
    allow_unmapped_retirement: false
~~~

CI gates must keep risk-critical scenarios on appropriate schedules. Moving a test from pull requests to nightly shifts feedback timing rather than removing coverage, provided release policy specifies which suites must pass prior to release.

## 19. Acceptance Criteria and Stop Conditions

### Acceptance Criteria

- Every scenario has a stable ID, owner, risk mapping, and comparable metadata.
- Exact duplication is proven across failure mechanism, boundary, preconditions, assertions, and recovery.
- Overlapping and complementary coverage is preserved or mapped during merges.
- Replacements execute every committed assertion.
- Fault application and removal are independently verified.
- Oracles detect seeded mutations or representative defects.
- Historical runs and incident lineage are preserved.
- Artifacts carry Run IDs, digests, and retention metadata.
- SLI/SLO, consistency, and RTO/RPO protections retain dedicated tests.
- Post-change CI schedules continue satisfying release risk policies.
- Owner reviews, deprecation records, and rollback paths exist.
- Observation runs reveal zero coverage gaps.

### Stop Conditions

- Equivalence between two scenarios cannot be proven.
- Any assertion or failure mechanism lacks protection in the replacement.
- Fault injectors or oracles malfunction.
- Historical evidence or incident lineage is lost.
- Replacements flake or fail to reproduce under valid environments.
- Critical SLIs/SLOs, RTO/RPO, or invariants go untested.
- A risk lacks an accountable owner.
- No rollback path exists to restore legacy tests if gaps surface.

When evidence is incomplete, keep the scenario and gather more data. The cost of running one extra test is almost always easier to manage than shipping a change missing vital protection.

## 20. Metrics for Suite Quality Post-Cleanup

Track:
- Total runtime per CI stage.
- Scenario p50/p95 runtimes.
- Valid vs. inconclusive test rates.
- Flake rates and rerun rates.
- Count of protected risk IDs.
- Count of failure mechanisms with valid tests.
- Successfully executed assertion ratio.
- Evidence completeness.
- Defect detection and regression escapes.
- Environment/fault-injection cost.
- Time from failure to triage.
- Deprecated scenarios currently in observation windows.

Never treat test count as the sole quality metric. A leaner suite is better only when coverage and evidence hold steady; a smaller suite missing rare failure modes is a regression.

### 20.1. Measuring Risk-Based Coverage

Track the share of risks backed by at least one valid scenario:

\[
RiskCoverage =
\frac{\text{Risk IDs with valid scenarios}}
{\text{Total Risk IDs in scope}}
\]

Pair this metric with criticality and coverage depth. A risk covered by one basic smoke test is not equivalent to one tested with fault injection, invariant oracles, and recovery verification.

## 21. Checklist for Removing Duplicate Scenarios While Preserving Evidence

- [ ] Inventoried scenario IDs, owners, risk IDs, and execution history.
- [ ] Standardized boundaries, preconditions, workloads, faults, and assertions.
- [ ] Separated exact duplicates, overlaps, complements, and unknowns.
- [ ] Compared failure mechanisms rather than symptoms or test names alone.
- [ ] Built before-and-after coverage matrices.
- [ ] Mapped every legacy assertion to a replacement or retained test.
- [ ] Executed replacements with valid, verified fault profiles.
- [ ] Proved oracles catch target defects via mutation/fault seeding.
- [ ] Maintained SLI/SLO, data consistency, RTO/RPO, and recovery evidence protections.
- [ ] Retained historical artifacts, run manifests, and incident lineage.
- [ ] Documented rationale, reviewers, owners, and rollback paths in deprecation records.
- [ ] Kept critical guardrails at appropriate CI stages.
- [ ] Investigated flaky tests separately without auto-deleting them.
- [ ] Tagged artifacts with Run IDs, digests, and retention policies.
- [ ] Enforced a post-change observation window monitoring for regression escapes.

## 22. Key Takeaways

Two scenarios are genuinely redundant only when they protect the same risk via the same failure mechanism, boundary, preconditions, oracles, and recovery expectations. Matching names, symptoms, metrics, or pass outcomes do not prove equivalence. Overlapping and complementary coverage generally must stay intact.

Before retiring any test, build scenario signatures and coverage matrices, select replacements by risk, migrate all assertions, verify faults and oracles, and archive evidence lineage from legacy tests to replacements. Keep historical artifacts, RTO/RPO, SLIs/SLOs, and data invariants traceable. Deprecate only once protection is proven intact and a rollback path stands ready if coverage gaps emerge.
