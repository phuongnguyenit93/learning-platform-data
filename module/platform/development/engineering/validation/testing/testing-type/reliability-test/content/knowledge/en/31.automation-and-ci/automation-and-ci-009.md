# Classifying Product, Environment, and Tooling Failures

A failing reliability test does not automatically prove a product defect. Request timeouts can stem from slow service processing, packet loss in the test network, an under-driving load generator, or a collector dropping responses. Conversely, an infrastructure error from a test runner does not absolve the product: the system may have corrupted or lost data before the runner disconnected.

To make sound decisions, teams must classify whether a failure belongs to the **product**, the **environment**, or the **tooling**, while preserving evidence of what occurred. Misclassification causes CI to block valid releases, miss real reliability bugs, or waste hours debugging invalid test runs.

This lesson belongs to the **Automation and CI** chapter of the **reliability testing** module, focusing on **classifying product, environment, and tooling failures**. The objective is designing a clear taxonomy, defining ownership boundaries, gathering evidence, automating confidence-scored classification, and deciding which tests count as pass, fail, or inconclusive—tied to SLI/SLOs, fault injection, RTO/RPO, and data integrity.

## 1. Why Classify Root Causes?

In reliability testing, identical symptoms can originate from very different sources. For example, rising p99 latency may come from:
- The SUT processing requests slowly or holding connections too long.
- A shared database experiencing noisy neighbors or external throttling.
- A load generator hitting CPU saturation and emitting uneven traffic.
- A metrics collector scraping late or mis-bucketing windows.
- A fault injector accidentally applying higher packet loss than configured.

Labeling every failure a product defect sends teams fixing the wrong component and erodes trust in CI. Blaming the environment for everything hides real product bugs. Retrying a tooling failure until green while discarding the first run destroys critical evidence.

Classification drives four decisions:

1. **Run validity:** did the test actually apply the intended workload, fault, and conditions?
2. **Product evaluation:** did the SUT violate contracts or acceptance criteria under valid conditions?
3. **Next action:** fix code/config, repair the environment, fix the harness/tooling, or investigate further?
4. **CI disposition:** fail the build, flag infrastructure failure, run a controlled retry, or escalate to manual triage?

A single run can contain multiple events and causes. Classification should attach to individual failure events and test conclusions rather than slapping one coarse label over the entire pipeline.

## 2. Three Primary Failure Categories

### 2.1. Product Failure

A product failure occurs when the system under test (SUT) fails to meet its contract, invariants, or acceptance criteria under valid test conditions.

Examples:
- Service fails to enter degraded mode when a dependency fails as planned.
- Failover completes, yet critical requests exceed committed RTO.
- Acknowledged writes are lost after failover, breaching durability/RPO contracts.
- Retries produce duplicate transactions or corrupt state.
- Connection pools leak after timeouts and eventually exhaust resources.
- SLI error rates or tail latencies breach thresholds under valid workload.
- Health probes report recovered while the business journey stays broken.
- An old leader keeps writing after ownership transfers, violating fencing contracts.

Product failures are not always source-code bugs. Product configuration, retry policies, timeouts, resource limits, migrations, and deployment specs are part of product scope when owned and committed by the team.

### 2.2. Environment Failure

An environment failure occurs when conditions outside the SUT fail to meet test preconditions or diverge from the declared target environment.

Examples:
- A test node reboots outside the fault plan.
- Testbed networking drops due to an uninjected infrastructure outage.
- A shared database is throttled by external workloads.
- Test-environment DNS, certificates, secrets, or credentials are invalid or expired.
- Cloud quotas or test-environment disk capacity exhaust outside the profile.
- Clock skew exceeds bounds, invalidating timelines or lease tests.
- Mocked dependencies run the wrong version or endpoint.
- Test data is mutated by another job.
- Cluster lacks replicas declared in topology.

Environment boundaries must be defined upfront. A dependency can sit inside product scope for one test yet count as environment for another. For example, when testing the entire checkout platform (services + database), database failure is a product/system failure. When testing a service adapter against a shared test-fixture database maintained by another team, fixture unavailability may be an environment failure.

### 2.3. Tooling Failure

A tooling failure occurs when tools executing, orchestrating, measuring, or collecting the test fail to behave per contract.

Examples:
- Load generator fails to emit the requested arrival rate.
- Test runner crashes or loses workers mid-run.
- Fault injector fails to apply faults, hits the wrong target, or fails cleanup.
- Monitoring agents drop metrics or stamp bad timestamps.
- Test scripts send malformed payloads or omit response validation.
- Artifact collectors drop logs, traces, or reports.
- CI orchestrators cancel jobs due to misconfigured timeouts.
- Harnesses count attempt counts as logical operations in throughput metrics.

Tooling failures can invalidate tests, yet teams must still check whether the SUT caused side effects or independent failures before the tool broke. Never erase valid product evidence merely because a tool also failed.

### 2.4. Mixed and Inconclusive

A single run can combine multiple categories:
- Tooling drives load above configured limits, overloading the environment while the SUT also violates a contract.
- Environment networking jitters, the SUT mishandles partial requests, and collectors simultaneously drop traces.
- Fault injector applies properly, yet cleanup tooling fails to remove the fault so the environment stays degraded.
- The SUT leaks resources, causing the runner to time out and abort.

Use **mixed** when evidence proves multiple categories contributed. Use **inconclusive** when evidence is insufficient to determine root cause or test validity. Never force every case into one of the three buckets merely to avoid empty dashboard states.

## 3. Defining the SUT Boundary Before Running

Classification is trustworthy only when everyone knows which components belong to the product.

Document explicitly:
- SUT services, processes, containers, and nodes.
- Product-owned dependencies, external dependencies, and test doubles.
- Databases, queues, caches, networks, and identity providers.
- Control plane and data plane.
- Load generators, runners, chaos/fault injectors, and monitoring.
- CI orchestration, artifact storage, and test data provisioning.
- Component owners and associated SLAs/SLOs.

A simple diagram clarifies ownership:

~~~text
CI Orchestrator
   |
   +---- Test Runner / Harness -------- Tool scope
   |          |
   |          +---- Load Generator ---- Tool scope
   |          +---- Fault Controller - Tool scope
   |          +---- Metrics Collector - Tool scope
   |
   +---- Test Environment ------------- Environment scope
   |          |
   |          +---- Network / DNS
   |          +---- Test Cluster / Nodes
   |          +---- External Test Dependency
   |
   +---- System Under Test ------------ Product scope
              |
              +---- Service
              +---- Database / Queue (if in product contract)
              +---- Cache / Failover / Recovery path
~~~

The diagram must reflect the exact scope of the test. If the database sits inside the product boundary, a database outage cannot be blamed on the environment simply because another team operates it.

### 3.1. Recording Owners and Contracts

Every dependency should list:
- Owner/team.
- Version or build.
- Endpoint/identity.
- Health signals.
- Capacity/quotas.
- Expected behavior when unavailable.
- Whether it lies inside the SUT boundary.
- Independent evidence sources.

Boundaries must not be redrawn after a test fails simply to shift blame. If initial scope was wrong, document the correction and re-evaluate run validity.

## 4. Distinguishing Injected Faults from Environment Failures

Reliability tests inject faults deliberately. Therefore, network errors, process restarts, and dependency timeouts cannot automatically count as environment failures.

**Injected fault:** a condition declared in the test plan, applied to the exact target, for the exact duration and intensity, with verifying evidence. Example: dropping 20% of packets on one test link for 60 seconds.

**Unexpected environment failure:** an unscripted or out-of-bounds disruption. Example: the entire test cluster loses management connectivity due to a switch outage outside the fault domain.

**Product response to injected fault:** the SUT behavior under evaluation. Example: when a test dependency is blocked, the SUT must bound retries and keep error rates within degraded-mode limits.

**Tool-induced invalidity:** when the fault injector misses the configured profile, target, or duration. Example: tooling reports 20% packet loss yet actually disrupts the whole cluster or fails to inject at all.

Every fault needs a manifest and audit trail:
- Fault ID and Run ID.
- Target selector.
- Fault type and parameters.
- Requested start/end.
- Actual applied/removed timestamps.
- Agent/controller identity.
- Controller responses and errors.
- Independent telemetry proving fault state on the target.

Never rely solely on the injector's "command succeeded" log; require an independent signal proving the fault took effect.

## 5. Defining Failure Events and Test Outcomes

A single run can contain many failure events. For instance, dependency timeouts begin at minute two; the SUT trips a circuit breaker at minute three; the runner disconnects at minute four; collectors record recovery afterward yet miss several metrics.

Store two layers of data:

- **Failure event:** a concrete event such as timeout, process crash, invariant violation, injector error, or collector gap.
- **Test outcome:** overall run conclusion against acceptance criteria and evidence.

An outcome taxonomy can include:

| Outcome | Meaning | Common CI Disposition |
|---|---|---|
| PASS | Valid test, all acceptance criteria pass | Pass |
| PRODUCT_FAIL | Valid test, SUT violated criteria | Fail build or policy gate |
| ENVIRONMENT_FAIL | Environment preconditions unmet or out-of-scope outage | Infrastructure failure; fix environment and re-run |
| TOOL_FAIL | Harness/tooling failed to execute or measure accurately | Tooling failure; fix tool and re-run |
| MIXED | Multiple confirmed causes | Evidence-based review; never discard product findings automatically |
| INCONCLUSIVE | Insufficient evidence to conclude | Manual triage or controlled rerun |
| ABORTED | Stopped by stop condition or operator | Record reason; never treat as pass |

Outcomes must reflect acceptance criteria. A test aborted because the SUT violated an invariant remains a product finding even though the pipeline stopped early.

## 6. Collecting Evidence Before Classifying

Never classify from a single exception line or exit code. At minimum, collect:

### 6.1. Run Identity and Configuration

- Run ID, test case ID, and attempt ID.
- SUT commit/build/image digest.
- Config revision and feature-flag revision.
- Environment ID, region, cluster, and node labels.
- Workload profile, arrival rate, concurrency, and duration.
- Fault manifest and actual fault events.
- Test runner, load generator, injector, and collector versions.
- Start/end times and deadlines.

### 6.2. SUT Evidence

- Application logs, structured errors, and traces.
- Request/operation IDs, attempt IDs, and correlation IDs.
- Health/readiness/liveness transitions.
- Resource metrics: CPU, memory, threads, connections, queues.
- Dependency latency/errors and retry counts.
- Database transaction/commit records.
- Failover, leader election, replication lag, and fencing events.
- Business invariant checker and reconciliation outputs.

### 6.3. Environment Evidence

- Node/container/VM events.
- Network, DNS, storage, and certificate health.
- Cloud quotas, throttling, and provider events.
- Dependency health and versions.
- Clock synchronization and time offsets.
- Test data versions and mutation audits.
- Co-tenant/noisy-neighbor signals where present.

### 6.4. Tooling Evidence

- Runner logs and worker heartbeats.
- Load-generator achieved rate, dropped iterations, and local saturation.
- Fault-injector requested vs. actual states.
- Collector scrape errors, dropped samples, and clock health.
- Artifact upload/download statuses.
- CI job cancellation/timeout reasons.
- Harness assertions, test script version, and exit status.

A good evidence bundle links all sources via Run ID, operation ID, node ID, fault ID, and timestamps.

## 7. Timeline: Separating Cause from Effect

Event ordering frequently rules out hypotheses.

Examples:
- If load-generator CPU saturated before SUT latency rose, tooling may be the primary cause.
- If SUT connection pools exhausted before the runner lost heartbeats, a product failure likely preceded the tooling failure.
- If a test node rebooted before the fault injector ran, an environment failure may have invalidated the test.
- If the fault injector errored and the target never changed state, the test did not verify SUT handling of that fault.
- If collectors dropped metrics while application logs and client results stayed intact, only partial evidence is missing.

Build a unified timeline with:
- UTC wall-clock timestamps for cross-system alignment.
- Monotonic durations per process for elapsed intervals.
- Event sequence numbers or revisions.
- Run ID, fault ID, and correlation IDs.
- Requested vs. actual times for every action.

Clock skew can scramble timestamp order across hosts. Use sequences, trace parent-child links, commit positions, or ordered event logs to verify sequence.

### 7.1. Causality vs. Correlation

Two events occurring near each other do not prove the first caused the second. Require evidence:
- The first event preceded the second.
- A plausible causal path exists.
- Targets/identities match.
- Counterfactuals or reruns confirm when needed.
- No third environmental variable explains both.

Record confidence levels for conclusions: `confirmed`, `probable`, `possible`, or `unknown`.

## 8. Distinguishing Signals by Category

| Signal | Product | Environment | Tooling |
|---|---|---|---|
| SUT violates invariant in valid test | Strong | Weak if preconditions passed | Weak |
| Test node reboots outside fault plan | Not direct | Strong | Weak |
| Low generator achieved rate due to local CPU | Insufficient to conclude | Weak | Strong |
| Fault injector fails to affect target | Does not prove product response | Possible | Strong |
| SUT crashes under valid workload | Strong | Must rule out host failure | Must rule out harness |
| Collector drops samples while client logs complete | Insufficient to conclude | Not necessarily | Strong |
| Test fixture DB hits quota outside profile | Depends on boundary | Strong if outside SUT | Weak |
| SUT retries infinitely after injected 503 | Strong | No | No |
| Runner times out after SUT wrote duplicate | Product finding still holds | Possibly auxiliary | Secondary tool issue |
| Clock skew invalidates lease test | Affects SUT if clock is in contract | Strong if out-of-scope | Possible if agent clock |

This table is a heuristic. Final classification must rely on run scope, contracts, and evidence.

## 9. Step-by-Step Classification Process

### Step 1: Verify Test Validity

Check:
- Preconditions met before starting.
- Correct build/config and topology.
- Load generator hit profile within allowed tolerance.
- Fault applied to right target, intensity, and duration.
- Test data and credentials valid.
- Monitoring and evidence sources sufficiently operational.
- No out-of-scope events altered conditions.

If invalid, never use the run to prove a pass. Still retain any independent, evidence-backed product findings.

### Step 2: Identify Breached Acceptance Criteria

Examples:
- Error rate exceeded SLO.
- p99 exceeded latency budget.
- Failover duration exceeded RTO.
- Data loss exceeded RPO.
- Invariant violated.
- Queue failed to drain in recovery window.
- Retry amplification exceeded budget.
- A workload class starved.

Bind each violation to specific events, metrics, and operation IDs.

### Step 3: Identify Which Component Triggered First

Cross-reference SUT, environment, and tooling timelines. Separate symptoms from triggers:
- Request timeout is a symptom.
- Dependency latency, thread starvation, or injector action may be the trigger.
- Canceled CI job is an orchestration outcome, not necessarily root cause.

### Step 4: Check Ownership Boundaries

Classify the triggering component under SUT, environment, or tooling per declared scope. If an out-of-scope dependency failed, check whether it met preconditions.

### Step 5: Check Concurrent Causes

Do not stop at the first cause if product defect evidence remains. For instance, testbed network jitter may break the SUT; if the SUT contract promises resilience against that jitter level, it remains a product failure.

### Step 6: Assign Category and Confidence

Each finding carries:
- Primary category.
- Contributing categories if any.
- Confidence.
- Evidence references.
- Acceptance criterion.
- Impact and severity.
- Next action/owner.

When evidence is lacking, choose `inconclusive` rather than guessing.

### Step 7: Apply CI Disposition

Enforce agreed policy: product failures block releases; environment/tooling failures set infra/tool statuses and trigger controlled reruns; mixed retains product findings; inconclusive never auto-converts to pass.

## 10. Product Failures in Reliability Testing

Typical product failure patterns:

### 10.1. Dependency Failures

Fault injector blocks the intended dependency per manifest. The SUT:
- Retries unboundedly.
- Fails to trip circuit breakers per policy.
- Holds threads/connections indefinitely.
- Fails to return degraded responses.
- Creates duplicate operations on retry.
- Fails to recover after the dependency returns.

When preconditions and injection are valid, these are product findings.

### 10.2. Failover and Recovery

Primary node isolated as planned, healthy standby eligible. Product failures include:
- Failover exceeding RTO.
- Split-brain or stale writers.
- Acknowledged writes lost beyond RPO.
- Read/write paths failing to converge.
- Premature failback rolling data versions backward.
- Service reporting healthy while business journeys remain broken.

### 10.3. Long-Running Execution

Workload runs exact duration and profile, yet:
- Memory climbs steadily to OOM.
- Latency/error rates degrade over time.
- Resource leaks exhaust pools.
- Retry/queue backlogs fail to drain.
- Process restarts fail to restore checkpoints.
- Data duplicates upon replay.

These are product failures unless environment or tooling skewed conditions.

### 10.4. Concurrency and Consistency

Under valid contention:
- Lost updates.
- Duplicate side effects.
- Transaction invariant violations.
- Stale reads violating consistency contracts.
- Starvation exceeding wait budgets.
- Unreleased locks/leases.
- Queue consumers losing acknowledged messages.

Never blame the environment merely because errors surface in a database or queue; inspect system boundaries and contracts.

## 11. Environment Failures in Reliability Testing

### 11.1. Topology Drift from Manifest

For example, a test requires three replicas yet only two nodes are Ready upfront; or requires two availability zones while both replicas land in the same zone. Failover results fail to reflect committed topology.

Block the test before fault injection if topology falls short.

### 11.2. Capacity or Quota Outside Profile

If test environments have lower CPU/memory/network limits than declared, load profiles may become invalid. If the SUT itself mandates those resource limits as part of its deployment contract, classify by ownership rather than defaulting to environment.

### 11.3. Unhealthy Test Dependencies

If mocks/stubs or external test dependencies fail pre-test preconditions, SUT handling of failure scenarios cannot be evaluated. Check dependency health and versions upfront.

### 11.4. Clocks, DNS, Identity, and Secrets

These create product-like symptoms:
- Clock skew expiring tokens or timing out leases.
- DNS resolving stale endpoints.
- Expired certificates.
- Out-of-sync secret rotation.
- Unavailable test identity providers.

Record background service health and verify preconditions independently.

## 12. Tooling Failures in Reliability Automation

### 12.1. Load Generators

Check:
- Achieved vs. target arrival rate.
- Dropped/late iterations.
- Generator CPU, memory, and network.
- Actually active generator workers.
- Clock/timer resolution.
- Generator connection pools.
- Local generator queues and retries.

If a generator delivers only 60% of target load, the test has not proven the SUT handles target load. Do not silently raise SUT concurrency to compensate for a bottlenecked generator without documenting it.

### 12.2. Fault Injectors

Check:
- Target selector matches intended nodes/services.
- Fault applied rather than merely command queued.
- Actual intensity and duration.
- Cleanup/rollback completed.
- Any out-of-target impact.
- Audit events correlate to Run ID.

If the injector cannot prove the fault took effect, classify the scenario outcome as `inconclusive` or `tooling failure`.

### 12.3. Metrics and Trace Collectors

Check:
- Scrape/export errors.
- Dropped spans/samples.
- Buffer overflows.
- Label cardinality and sampling.
- Clock offsets.
- Missing time windows.
- Dashboard queries/versions.

Missing telemetry does not automatically prove the SUT failed. Yet if acceptance criteria depend on that metric with no alternate source, the test lacks evidence to pass.

### 12.4. Test Runners and CI Orchestrators

Check:
- Worker heartbeats.
- Job cancellation reasons.
- Runner resource limits.
- Test timeouts and global timeouts.
- Artifact uploads.
- Exit code mappings.
- CI retry policies.
- Cleanup hooks and environment teardown.

A runner crash after the SUT produced side effects does not absolve the team from reconciling those side effects.

## 13. Automated Classification: Rules First, ML Second

Partial automation works best with explainable rules. Never let a classifier infer root cause solely from exception text.

Example rules:
- If topology preflight fails before test start → environment failure.
- If injector apply failed and independent target checks show no fault → tooling failure/test invalid.
- If achieved load is low due to generator saturation → tooling failure/test invalid.
- If SUT invariant checker flags a violation in a valid run → product failure.
- If collector missed metrics while client results and audit logs remain complete → continue evaluating with remaining evidence; flag tooling telemetry gap.
- If multiple groups hold causal evidence → mixed.
- If evidence is insufficient or timelines conflict → inconclusive.

Rules should carry:
- Specific input evidence.
- Version and owner.
- Reason codes.
- Confidence.
- False-positive handling.
- Audited manual overrides.

Machine learning can offer historical suggestions, yet critical gate decisions require explainable rules and evidence. Never let a model score suppress a confirmed invariant violation.

## 14. CI Disposition and Retry Policies

### 14.1. Product Failure

- Mark run as product fail.
- Preserve artifacts and evidence.
- Assign owner per SUT component.
- Block gates per severity/policy.
- Never auto-retry to flip results to pass.
- Rerun only to reproduce or verify fixes while preserving the original result.

### 14.2. Environment Failure

- Mark infrastructure/environment failure.
- Log affected component and violated precondition.
- Restore environment.
- Rerun only after health checks confirm readiness.
- Never count invalid runs as passes.
- Keep evidence if environment failure may have impacted the SUT.

### 14.3. Tooling Failure

- Mark tooling failure.
- Record tool/version/worker and failed action.
- Fix or restore tooling.
- Reconcile side effects and cleanup before reruns.
- Cap retries with clear limits and reason codes.

### 14.4. Mixed and Inconclusive

Mixed must retain all confirmed findings. Inconclusive must state what evidence is missing and how to recapture it. Neither should auto-convert to pass.

### 14.5. Flaky Tests

Flaky tests produce varying results across equivalent runs without product changes or explained environmental shifts. Flakiness is a behavioral property of a test/run, not an independent root-cause category.

Flakiness may stem from:
- Product race conditions.
- Environment noise.
- Non-deterministic test data.
- Load-generator timing.
- Collector sampling.
- Brittle assertions.

Never quarantine a test without owner, expiration, reason, and impacted gate scope. If flakiness comes from an SUT race condition, it remains a product failure.

## 15. Example 1: Dependency Timeout and Load Generator Saturation

A scenario specifies 2,000 requests/second for 10 minutes with dependency latency injected.

During the run:
- Generator achieves only 900 requests/second.
- Generator CPU hits saturation.
- SUT latency stays below baseline peak.
- Fault injector confirms delay hit the intended target.
- No invariant violations occur.

You cannot conclude the SUT passed 2,000 requests/second because workload fell short. Primary classification for test validity is tooling failure via generator saturation. Keep the 900 requests/second data as secondary observation, never as proof for the 2,000 target.

If the SUT also committed an independent confirmed duplicate bug at 900 requests/second, preserve that product finding even though the run is invalid for the capacity criterion.

## 16. Example 2: Failover Test and Wrong Topology

Test requires primary in zone A and standby in zone B. Preflight discovers both replicas actually sit in zone A because scheduler placement constraints were not applied.

Killing node A risks a full service outage and fails to measure cross-zone failover.

Classify as environment failure pre-test. Actions:
1. Do not inject fault.
2. Save topology evidence.
3. Fix placement or environment provisioning.
4. Re-run preflight.
5. Start only when replicas genuinely occupy distinct failure domains.

If placement constraints are product-managed deployment configuration inside acceptance criteria, classify under the agreed product boundary rather than reflexively blaming the environment.

## 17. Example 3: Runner Disconnects After SUT Commits

A test sends a logical payment operation. The SUT commits authorization, yet the runner disconnects before receiving the response. The runner times out and CI cancels the job.

Never assume the operation failed or aborted merely from the runner timeout. Instead:
1. Query provider/database audit logs by logical operation ID and idempotency key.
2. Verify whether authorization committed.
3. Reconcile transactions and side effects.
4. Classify runner disconnect as tooling failure.
5. If the SUT already committed and a retry created a second authorization, file a separate product failure.
6. Reconcile test data before rerunning.

This illustrates how a tooling failure can simultaneously expose a product defect.

## 18. Evidence Bundle and Report Schema

Reports must capture traceable conclusions, not bare categories.

~~~yaml
run_id: REL-CLASSIFY-009-R01
test_case: dependency-failover-under-load
sut:
  build: app-build-2026.12.10
  config_revision: 42
  boundary:
    - checkout-service
    - order-database
environment:
  environment_id: reliability-staging-a
  topology_preflight: PASS
  dependency_preflight: PASS
tools:
  runner_version: 4.8.1
  load_generator_version: 2.6.0
  fault_injector_version: 1.9.2
  collector_version: 3.4.0
workload:
  target_rps: 2000
  achieved_rps: 1987
  dropped_iterations: 0
fault:
  fault_id: F-009
  target: inventory-dependency
  requested_profile: latency-1500ms-for-120s
  apply_verified: true
  remove_verified: true
findings:
  - finding_id: FIND-001
    event: retry-amplification-exceeded
    category: PRODUCT
    confidence: CONFIRMED
    acceptance_criterion: retry-budget
    evidence:
      - application-trace
      - retry-counter
      - dependency-access-log
    impact: critical-journey-degraded
    owner: checkout-service
outcome:
  classification: PRODUCT_FAIL
  test_validity: VALID
  ci_disposition: FAIL
  next_action: investigate-retry-budget
  evidence_complete: true
~~~

This is an illustrative schema. Keep secrets, tokens, and real user data out of reports. Evidence references should point to artifacts governed by access controls and retention policies.

### 18.1. Mandatory Fields per Finding

- Finding ID.
- Run ID and test case.
- Category: product/environment/tool/mixed/unknown.
- Trigger, symptom, and impact.
- Affected acceptance criterion.
- Timeline and evidence references.
- Confidence.
- Owner/next action.
- Whether test validity is affected.
- Whether side effects require reconciliation.

## 19. Linking Classification to SLI/SLO, RTO, and RPO

Root-cause classification does not replace impact evaluation. Report:
- Affected SLIs.
- Breached SLOs/thresholds.
- Degradation duration.
- Error budget consumed.
- Failover detection and recovery duration.
- Actual RTO vs. objective.
- Actual RPO from acknowledged writes and recovery points.
- Duplicate, missing, or stale business state.
- Any test validity gaps undermining metric trustworthiness.

An environment failure can invalidate a test while still triggering SUT-impacting events. For instance, an unplanned network partition may exceed the SUT's committed fault tolerance. Preserve both environment classification and product impact when contracts apply.

Report RTO/RPO only when timestamps and recovery data have reliable evidence. If collectors missed start times or commit audits are incomplete, explicitly state uncertainty ranges.

## 20. Confidence and Evidence Strength

A useful confidence scale:

- **CONFIRMED:** multiple independent sources agree, with clear timelines and ownership.
- **PROBABLE:** strong evidence, missing one corroborating source.
- **POSSIBLE:** plausible hypothesis alongside competing explanations.
- **UNKNOWN:** insufficient or contradictory evidence.

Confidence is not severity. A product failure can be `confirmed` yet low impact; a major incident can have severe impact while root cause stays `unknown`.

Never inflate confidence simply because identical logs were copied to multiple dashboards. Independent sources mean distinct collection mechanisms, not multiple views of one dataset.

## 21. Common Mistakes

- **Blaming the product for every failure:** ignores test validity and tool/environment faults.
- **Blaming the environment for every timeout:** masks SUT resource leaks or slow processing.
- **Treating exit code as root cause:** exit code is only one signal.
- **Treating injected faults as environment failures:** planned faults are the test conditions evaluating product response.
- **Not verifying the injector:** command success does not prove fault activation.
- **Skipping achieved-load checks:** tests may never have generated requested load.
- **Retrying until CI turns green:** destroys failure evidence and masks flaky/product bugs.
- **Indefinite quarantines:** normalizes unresolved defects.
- **Undefined SUT boundaries:** teams bounce blame back and forth.
- **Collapsing mixed causes into one category:** hides independent findings.
- **Turning inconclusive into pass:** lack of evidence never equals passing.
- **Ignoring side effects after runner crashes:** leaves stray test transactions or dirty data behind.
- **Omitting timelines:** impossible to tell triggers from effects.
- **Relying on a single metric:** one counter can be wrong or missing samples.

## 22. Checklist Before Closing a Reliability Test Failure

- [ ] SUT boundary, dependency ownership, and tooling scope are explicit.
- [ ] Preconditions and topology are verified pre-test.
- [ ] Build, config, feature flags, and test data revisions are recorded.
- [ ] Achieved workload falls within target tolerances.
- [ ] Fault target, intensity, start/end, and cleanup are independently verified.
- [ ] SUT, environment, and tooling evidence link via Run ID and timeline.
- [ ] Affected acceptance criteria and invariants are identified.
- [ ] Triggers are separated from symptoms and downstream consequences.
- [ ] Independent product findings are preserved even when tooling/environment also erred.
- [ ] Categories and confidence levels are backed by evidence.
- [ ] Test validity and CI disposition are recorded separately.
- [ ] Retries/quarantines have bounds, owners, and expirations.
- [ ] Side effects, transactions, and test data are reconciled before rerun.
- [ ] SLI/SLO, RTO/RPO, and impact are reported where evidence suffices.
- [ ] Mixed/inconclusive outcomes are never auto-converted to pass.
- [ ] Artifacts and evidence are stored per retention/access policies.

## 23. Key Takeaways

Classifying reliability failures starts from SUT boundaries and test validity. Product failures mean the SUT broke contracts under valid conditions; environment failures mean out-of-scope conditions missed preconditions; tooling failures mean harnesses, runners, injectors, or collectors failed to execute or measure accurately. Mixed and inconclusive classifications must be preserved when evidence shows multiple causes or lacks proof.

Link every finding to timelines, acceptance criteria, operation IDs, and independent evidence. Verify workload hit target, faults applied properly, and data/side effects reconciled. CI should pass only when tests are valid and criteria hold; retries or infrastructure statuses must never erase confirmed product findings. Final conclusions should report impact on SLI/SLO, RTO/RPO, and clear next actions with explicit owners.
