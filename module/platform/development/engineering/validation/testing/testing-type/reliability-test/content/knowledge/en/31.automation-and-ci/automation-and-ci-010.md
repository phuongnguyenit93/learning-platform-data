# Promoting Verified Scenarios into the Reliability Regression Suite

An incident that has been reproduced and fixed delivers lasting value only when the team can re-verify it reliably over time. If a scenario stays buried in investigation notes or runs manually whenever time allows, later changes can reintroduce the exact same defect. A reliability regression suite turns understood failure modes into automated checks with explicit input data, trigger conditions, oracles, evaluation thresholds, and clear evidence.

Promoting a scenario into regression is not merely copying fault-injection commands. Teams must pinpoint the exact invariant once violated, the triggering conditions, the reproducible environment scope, the expected post-fix behavior, and proof that the system still recovers properly. A test counts as useful regression coverage only when it catches the known bug, distinguishes regressions from environment failures, and stays within its blast radius.

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, focusing on SLI/SLO, long-running testing, fault injection, failover, and post-incident recovery. In the Automation and CI chapter, it explains how to turn verified scenarios into CI-repeatable tests; tier test levels; manage fixtures, seeds, configurations, and data; define pass/fail criteria; preserve evidence; manage flaky tests; and maintain the regression suite as architectures or reliability objectives evolve.

## 1. How Does a Verified Scenario Differ from a Regression Test?

During investigation, teams often build a manual scenario or ad-hoc script to prove root cause. That script may depend on operator steps, visual timing, anonymized production data, or a special environment state. It works for debugging yet rarely suits repeated CI execution.

A regression test converts investigation knowledge into an executable test contract:

- **Trigger:** what condition activates the failure mode?
- **Precondition:** what state must the system, data, and dependencies start in?
- **Schedule:** in what order do actions or faults occur?
- **Oracle:** what condition proves outcomes are right or wrong?
- **Recovery check:** what state must the system return to post-fault?
- **Evidence:** which logs, metrics, traces, markers, and results are preserved?
- **Cleanup:** how is the environment restored safely even on failure or cancellation?

For example, while investigating a cache stampede, a team finds concurrent requests rebuilding one hot key overloaded the database. The regression test must coordinate controlled concurrent cache misses, count rebuilds and origin queries, and verify responses follow freshness policies. Asserting merely "endpoint returns HTTP 200" fails to detect a stampede if the system still serves answers while firing hundreds of duplicate queries.

| Investigation Scenario | Regression Test to Add |
|---|---|
| Stale node keeps writing after lease expires | Resume stale node after issuing new lease; assert fencing rejects old write token |
| Replica lag loses ACKed transactions | Write marked transactions, fail over, and reconcile markers post-recovery |
| Concurrent cache misses spike origin load | Coordinate concurrent requests on one key; count logical rebuilds, waiters, and origin queries |
| Clock jump mis-expires tokens | Control clock provider; verify expiration boundaries and skew tolerance |
| Worker crashes before ACK causing duplicates | Pause worker post-side-effect, kill pre-ACK, redeliver, assert idempotency |
| Dependency timeout sparks retry storm | Inject latency/errors; assert retry budget, backoff, circuit breaker, and dependency capacity |

## 2. Promote to Regression Only Once the Failure Mode Is Clear

Never automate a scenario whose root cause, trigger conditions, or expected behavior remain vague. Ambiguous tests turn flaky or assert incidental details of the current implementation.

Before promoting a scenario, gather minimum investigation evidence:

1. The failure mode reproduced at least once in a controllable environment.
2. The team understands the conditions triggering the bug, not merely the last command that failed.
3. A concrete invariant or SLI/SLO was violated.
4. A fix or mitigation exists with explicit expected behavior.
5. Independent oracles verify results beyond logs printed by the newly patched code.
6. Fixtures and cleanup reset safely.
7. Execution scope fits CI, test environments, and fault-injection permissions.

If you do not yet know which race, clock skew, data state, or network path triggers the failure, keep it in the investigation/characterization phase. Never force a nondeterministic test into regression just to inflate test counts.

### 2.1. Writing a Failure Statement

A brief failure statement shows reviewers what the test guards:

```text
When the primary loses connectivity after a transaction is ACKed but before
replicas finish applying it, failover can lose acknowledged transactions.

Invariant: every transaction ACKed before the fault marker must exist
exactly once on the system after recovery.

Regression assertion: all transaction markers in the pre-fault ACK set
are found post-failover; zero duplicate operations occur; actual RPO
does not exceed the configured objective.
```

Failure statements do not replace test code. They preserve the link between root cause, invariants, and assertions as implementations evolve.

### 2.2. Separating Root Cause from Symptoms

One defect can emit multiple symptoms. Slow replica apply may cause stale reads, timeouts, or RPO breaches. Target the primary invariant first, then add secondary assertions for valuable symptoms.

Avoid creating redundant tests differing only in error messages while guarding the exact same invariant. Equally, avoid stuffing unrelated failure mechanisms into one giant, hard-to-diagnose test.

## 3. Turning Investigation into a Test Specification

Before writing automation, document the scenario in a consistent format so tests carry identical meaning locally, in CI, and in long-running suites.

| Element | Details to Specify |
|---|---|
| Test ID/name | Stable identifier for the failure mode |
| Failure statement | Which verified bug is guarded? |
| Scope | Which services, dependencies, regions, tenants, or capabilities? |
| Preconditions | Versions, topology, data, and baseline health |
| Fixture | Seeds, operation IDs, markers, test accounts, or namespaces |
| Trigger/fault | Crash, latency, partition, overload, clock shift, or race schedule |
| Schedule | Timing, ordering, and duration of every step |
| Oracle | Invariants, responses, data checks, metrics, or thresholds |
| Recovery | Recovery criteria and stability window |
| Cleanup | Fault removal, process shutdown, fixture deletion, lock release |
| Evidence | Artifacts, logs, traces, metrics, timeline, and test results |
| Owner/review | Accountable team and review cadence |

### 3.1. Defining Preconditions and Baselines

Tests are meaningful only from known starting states. For example, database failover tests require knowing primary/replica roles, replication position, quorum, lag, traffic baseline, and pre-fault transaction states.

Verify preconditions through observable APIs or telemetry. If replicas already lagged before the test started, post-fault RPO cannot be attributed cleanly to the scenario.

### 3.2. Choosing Independent Oracles

Oracles determine pass vs. fail. Prefer checks across boundaries independent of the logic under test:

- Re-read data from durable storage or public APIs.
- Reconcile transaction markers against manifests stored outside the faulted node.
- Inspect fencing tokens at write-accepting storage.
- Measure request success from client probes.
- Query metrics from telemetry backends rather than reading only test-printed logs.
- Verify which routing/backends actually received traffic.

Asserting only an internal flag where patched code declares itself "healthy" risks sharing bugs with the implementation. Combine layered oracles to prevent false passes.

## 4. Designing Reproducible Fixtures and Data

Fixtures establish consistent initial states per run. Datasets should stay small enough to reset fast while still representing the failure mode.

### 4.1. Dedicated Run IDs and Namespaces

Each run generates a unique `run_id`. Tag every test-created resource with owner/run ID:

- Test namespaces, database schemas, or tenants.
- Queues/topics and consumer groups.
- Cache key prefixes.
- File/object storage prefixes.
- Test credentials and tokens.
- Fault rules, network policies, and processes/containers.
- Transaction markers and operation IDs.

Cleanup must delete only resources belonging to that run ID. Never use generic names like `test-data` when pipelines run concurrently.

### 4.2. Deterministic Seeds and Data

If tests use randomized workloads or schedules, store seeds alongside results. On failure, seeds reproduce identical inputs and random choices.

Seeds alone do not suffice if dependencies remain nondeterministic. Control or log clocks, message ordering, external responses, dataset versions, and key scheduler decisions.

### 4.3. Manifests and Markers

For data-reconciliation tests, persist manifests outside components that could be lost. Example transaction manifest:

```yaml
run_id: reliability-regression-20261210-001
scenario: acknowledged-write-survives-failover
operations:
  - operation_id: op-001
    idempotency_key: idem-001
    expected_state: committed
    acknowledged_before_fault: true
  - operation_id: op-002
    idempotency_key: idem-002
    expected_state: committed
    acknowledged_before_fault: true
```

Persist the manifest durably before injecting faults. Post-recovery, read back system state and reconcile every operation. Never keep the sole source of truth inside a container or volume wiped during failover.

### 4.4. Idempotent Fixture Setup and Cleanup

Setup may re-run on CI retries or runner restarts. Resource creation must check owner/run IDs and existing state. Cleanup must be safe across repeated invocations, deadline-bounded, and report uncleaned resources.

If cleanup fails, never mark the run fully successful simply because primary assertions passed. Report `test_result` and `cleanup_result` separately and send leftover resources to reconciliation.

## 5. Automating Fault Injection with Guardrails

Fault injection can degrade availability or mutate data. Regression automation must strictly limit targets and active windows.

A fault profile should declare:

- Fault type: process stop, network latency/loss, dependency error, CPU/memory pressure, clock shift, or storage failure.
- Target selector: run ID, instance ID, namespace, tenant, or specific endpoint.
- Intensity and duration.
- Activation point and release condition.
- Auto-expiration TTL if controller disconnects.
- Kill switch and emergency abort criteria.
- Evidence confirming fault application and removal.

### 5.1. Narrow Fault Scope

CI tests should hit private resources. If faults cannot be isolated, move the scenario to a dedicated environment or controlled tier. Never let a regression test alter shared routing, firewalls, or database roles beyond approved scope.

### 5.2. Checking the Fault Controller Before and After

Before injection, confirm right targets and healthy baselines. After removal, verify both control-plane state and real behavior returned to baseline. A "remove fault" success response is insufficient; probe traffic, health, and policy state.

### 5.3. Cleanup Ordering

A typical order:

1. Stop workload generation and new requests.
2. Remove faults or trigger auto-expiration.
3. Stop child workers/processes and block stale writers.
4. Reconcile pending or unresolved operations.
5. Collect logs, metrics, traces, and markers.
6. Delete run-scoped data/resources.
7. Revoke credentials and release locks/leases.
8. Verify environment returns to baseline.

Exact ordering depends on the fault. If faults risk cascading impact, restore safety first before gathering remaining evidence. If diagnostic data vanishes upon fault removal, capture minimal artifacts before teardown.

## 6. Defining Assertions for Reliability Regressions

Regression tests should assert across multiple layers. Pick the layers matching the failure mode.

### 6.1. Functional Assertions

Verify business correctness: operations succeed once, state never regresses, responses match schemas, and side effects honor contracts.

### 6.2. Availability and Error Assertions

Measure valid requests completed within deadlines, timeouts, connection errors, 5xx responses, and rejections. Denominators must include requests failed at DNS/network layers when protecting full user journeys.

### 6.3. Latency Assertions

Measure p50/p95/p99 or end-to-end completion times against deadlines. Never rely solely on averages, which hide severe tail spikes during failovers or overloads.

### 6.4. Data Integrity Assertions

Reconcile markers, versions, sequences, checksums, duplicates, and invariants. Under eventual consistency, specify convergence windows; do not assert immediate read-after-write unless contracted.

### 6.5. Recovery Assertions

Record when the first user journey recovers, when all required capabilities meet SLIs, and steady-state windows. Check queue drains, replica lag, cache warm-up, or capacity when included in recovery criteria.

### 6.6. Resource/Cleanup Assertions

Verify zero leftover fault rules, processes, containers, locks, credentials, or temporary queues outside policy. Passing tests that leak resources break future runs or pollute environments.

## 7. Incorporating SLI/SLO, RTO, and RPO into Regression Criteria

Not every regression test recalculates monthly SLOs, yet each should guard relevant reliability signals.

| Failure Mode | Primary Assertions | SLI/SLO or Objective |
|---|---|---|
| Dependency timeout | Requests succeed or fail fast per policy; bounded retries | Request success, latency, dependency error rate |
| Cache stampede | Logical rebuilds and origin concurrency stay in budget | p95/p99, cache freshness, database saturation |
| Database failover | ACKed transactions preserved; capabilities recover in budget | RTO, RPO, data integrity, user journey success |
| Lease/fencing | Stale owners rejected; zero split-brain writes | Write correctness, leader transition time |
| Clock skew/expiration | Tokens/leases expire within tolerance; unskewed durations | Expiration correctness, timeout latency |
| Queue backlog | Consumers recover and backlogs drain within bounds | Queue age, processing success, recovery time |
| Resource exhaustion | Backpressure keeps core capabilities alive | Error rate, saturation, capacity SLO |

### 7.1. Justifying Pass/Fail Thresholds

Thresholds must derive from approved SLOs, capacity envelopes, RTO/RPO, or baselines. Avoid adjusting thresholds after inspecting test output just to turn a regression green.

For noisy metrics, combine:

- Hard bounds on correctness, data loss, and duplicates.
- Deadlines per operation or user journey.
- Percentile thresholds for latency.
- Concurrency/query-rate caps on dependencies.
- Sustained post-recovery stability windows.
- Published measurement tolerances.

### 7.2. Do Not Judge Long-Term SLOs from One Short Run

A 30-second CI test verifies a specific failure mode yet cannot prove monthly SLOs or multi-day soak behavior. Report scope accurately: regression tests verify defined conditions and thresholds; soak and production telemetry evaluate long-horizon endurance and real traffic distributions.

## 8. Tiering the Regression Suite

Running every fault test on every pull request slows pipelines and introduces instability. Tiering by duration, cost, and blast radius places each check at the right pipeline stage.

| Tier | Contents | When Run | Characteristics |
|---|---|---|---|
| Tier 0 — deterministic unit | Clocks, retry policies, state machines, parsers, pure logic | Every relevant change | Fast, needs no distributed infrastructure |
| Tier 1 — component/integration | Caches, queues, DB transactions, locks/fencing with test dependencies | Pull request or merge gate | Narrow scope, private fixtures |
| Tier 2 — service reliability | Fault injection, dependency degradation, failover, recovery | Main branch, nightly, or pre-release | Needs controlled environments |
| Tier 3 — endurance/soak | Long load, leaks, queue growth, drift, gradual degradation | Scheduled or major milestones | Long duration, stores time series |
| Tier 4 — environment/region exercise | Zone/region loss, restores, wide network partitions | Dedicated scheduled environments | High blast radius, requires operational coordination |

Tiering does not rank bug severity. A critical data-loss defect can have both a deterministic Tier 1 check and an end-to-end Tier 2 failover test. One invariant can be guarded across multiple tiers at different scopes.

### 8.1. Merge Gates and Schedules

Merge gates prioritize fast, stable tests with strong oracles. Nightly runs exercise varied seeds, multi-instance setups, diverse fault profiles, and longer loads. Dedicated environment tiers run regional failovers or restores on separate schedules.

When Tier 2/3 tests fail, preserve artifacts, classify causes, and decide release blocks per policy. Never ignore long-running tests simply because they sit outside PR checks.

### 8.2. Change-Based Selection

Test selection by modified components/dependencies helps speed feedback, provided cross-service invariants keep baseline coverage. Editing a shared networking library impacts many services; running only package-local tests misses downstream impact.

## 9. Designing Observable CI Pipelines

A reliability regression pipeline needs explicit stages, each producing its own artifacts and status.

```mermaid
flowchart TD
    A[Checkout and determine test selection] --> B[Validate config and fixtures]
    B --> C[Provision isolated environment]
    C --> D[Baseline health and SLIs]
    D --> E[Run deterministic regression]
    E --> F[Inject fault per profile]
    F --> G[Assert correctness and user SLIs]
    G --> H[Verify recovery and data reconciliation]
    H --> I[Collect evidence]
    I --> J[Clean up and verify no residue]
    J --> K[Publish test results/artifacts]
```

### 9.1. Setup Stage

Setup verifies config, dependency versions, permissions, quotas, and namespaces. When preconditions fail, return `BLOCKED/ENVIRONMENT_ERROR` rather than marking `FAILED` as if proving a product regression.

### 9.2. Baseline Stage

Run probes and capture pre-fault baseline. Log service versions, topology, replica lag, queue depth, cache state, and key SLIs. If baseline exceeds thresholds, abort before fault injection to avoid uninterpretable results.

### 9.3. Fault and Assertion Stage

Inject faults with run IDs, TTLs, and kill switches. Record actual activation timestamps, not merely when CI sent the command. Run workloads, collect outcomes, and evaluate oracles.

### 9.4. Recovery Stage

Remove faults, verify the control plane, probe user journeys, and reconcile data. Measure recovery times against defined markers. Observe through the stability window before marking recovery passed.

### 9.5. Cleanup Stage

Cleanup executes in a context with its own deadline independent of test execution. If runners die, manifests and janitors reclaim leftovers. Cleanup status must be stored separately and factor into final status per policy.

## 10. Result Statuses and Failure Classification

Reliability suites must separate product regressions from test-infrastructure failures. If every error turns into `FAILED`, dashboards obscure whether the fix regressed or a runner dropped offline.

Suggested statuses:

| Status | Meaning | Handling |
|---|---|---|
| `PASSED` | Preconditions passed, test completed, all assertions passed | Save evidence and cleanup status |
| `REGRESSION_FAILED` | Invariant/SLI/SLO breached under valid conditions | Block per policy, file failure report |
| `ENVIRONMENT_BLOCKED` | Preconditions unmet or test dependencies unavailable | Do not count as product pass/fail |
| `TEST_HARNESS_FAILED` | Controller, fixture, or oracle error | Fix harness and re-run |
| `TIMED_OUT` | Test or operation exceeded deadline | Capture traces, separate product vs. harness timeout |
| `CANCELLED` | User/pipeline requested stop | Stop workload and clean up |
| `CLEANUP_FAILED` | Test finished, yet resources remain uncleaned | Mandatory reconciliation |
| `INCONCLUSIVE` | Insufficient evidence to conclude | Keep unresolved and investigate |

If both product assertions and cleanup fail, preserve both statuses. Never overwrite a regression failure with a cleanup error or vice versa.

### 10.1. CI Retries Must Not Mask Bugs

Auto-retrying entire tests until green hides intermittent regressions. When retrying to triage flakes, retain all attempts, seeds, and causes; keep original failures visible. A test passing only on retry must never be reported as a clean pass.

Keep retries bounded under explicit policy: harness failures may retry conditionally; regression failures never disappear from records; cleanup must finish before starting fresh attempts.

## 11. Managing Flaky Tests

Flaky tests yield varying results under identical code and inputs without identified product changes. In reliability testing, distinguish genuine test flakiness from probabilistic failures the test deliberately hunts.

### 11.1. Root-Cause Classification

- Schedules synchronized with sleeps instead of events/barriers.
- Fixtures or namespaces shared across concurrent pipelines.
- Uncontrolled clocks, random seeds, or external dependencies.
- Timeouts set too tight for CI runner variance.
- Incomplete cleanup leaking into subsequent runs.
- Oracles reading eventual-consistency stores prematurely.
- Fault controllers applying late or failing target checks.
- Order-dependent tests relying on prior test state.

### 11.2. Remediation Process

1. Preserve logs, traces, seeds, environment manifests, and all retry outputs.
2. Pinpoint whether failure hit setup, trigger, product assertion, recovery, or cleanup.
3. Reproduce using the exact seed/schedule in isolation.
4. Replace sleeps with synchronization points or predicates where appropriate.
5. Scope fixtures per run ID and ensure idempotent cleanup.
6. Raise timeouts only when baseline evidence shows insufficient budget; never mask deadlocks by stretching timeouts.
7. Add telemetry separating harness behavior from product behavior.
8. Quarantine only with an owner, reason, deadline, and fallback tier.

Never delete a test simply because it catches rare bugs. When failures are probabilistic yet central to reliability goals, design seeded randomized runs with exploration budgets and trace capture rather than assuming every run behaves identically.

### 11.3. Time-Bounded Quarantine

Quarantined tests must stay visible. Record owner, issue/reference, reason, start date, review deadline, and alternate tier. Dashboards must highlight quarantined tests so teams never mistake partial coverage for full coverage.

## 12. Managing Test Runtime, Versions, and Drift

Regression tests go stale as APIs, topologies, protocols, or SLOs change. Every test must record environment versions and assumptions.

Track:

- Service/build version and commit under test.
- Image digests or dependency versions.
- Topology, replica counts, quorum, and regions/zones.
- Fault-controller versions and profiles.
- Dataset/schema versions and fixture revisions.
- Clock sources/time providers and timezones where relevant.
- SLO/RTO/RPO threshold versions.
- Test harness/schedule versions.

Threshold edits require reviewing rationale and impact on service objectives. Never quietly update baselines to recent degraded numbers. Threshold adjustments require formal approval as changes to the reliability contract.

### 12.1. Test Contracts and Ownership

Every test needs an owner accountable when it fails or goes stale. Test contracts can record:

- Guarded failure mode.
- Invariants and oracles.
- Tier, runtime budget, and environment requirements.
- Dependencies and fault-injection permissions.
- Expected artifacts.
- Owner and work-tracking contact.
- Review schedule or architectural/SLO triggers.

## 13. Example: Promoting Database Failover to Nightly CI

Suppose a past incident occurred when a primary database died after clients received ACKs yet before replicas applied them. Post-failover, acknowledged transactions vanished on the new primary. The team fixed replication/acknowledgment policy and needs regression protection.

### 13.1. Failure Contract

- **Invariant:** transactions ACKed prior to the fault marker exist exactly once post-failover.
- **RPO:** within the configured target for the test workload.
- **RTO:** order creation and reading capabilities recover within approved deadline.
- **Correctness:** zero duplicate operations or conflicting order/payment states.
- **Recovery:** queues drain and replicas/cluster achieve stable window.

### 13.2. Fixture

1. Provision dedicated namespace/database for the run ID.
2. Persist operation ID and idempotency key manifest to durable storage.
3. Start workload emitting sequence markers.
4. Verify baseline replication lag and health.
5. Record primary/replica roles, log positions, and cluster terms.

### 13.3. Fault and Assertions

1. Controller verifies target primary and injects the fault.
2. Clients keep sending requests per workload profile.
3. Record request/attempt outcomes and ACK markers.
4. Cluster executes failover.
5. Probe user journeys until recovery or deadline.
6. Read manifest and reconcile every ACKed transaction.
7. Check for missing records, duplicates, version regressions, and queue backlogs.
8. Compute actual RTO/RPO from verified timestamps and recovery points.

### 13.4. CI Tier and Evidence

This suits Tier 2/nightly because it requires a database cluster and fault injection. Artifacts include:

- Run manifest and environment versions.
- Fault timeline and cluster election/promotion events.
- Request/operation outcomes.
- Transaction marker reconciliation.
- RTO/RPO calculations and SLI charts.
- Cleanup report and post-test cluster state.

If a runner disconnect times out the test, status must distinguish harness failure from database regression. The janitor continues cleaning up namespaces and cluster fixtures per manifest.

## 14. Example: Promoting Cache Stampede to Merge Gates

Suppose an expiring hot key once triggered hundreds of duplicate database queries. A fix added request coalescing and concurrency caps.

A Tier 1 regression test can:

1. Create a private key and confirm cache miss.
2. Launch concurrent requests hitting a barrier right after cache lookup.
3. Slow the origin to keep the rebuild window wide enough.
4. Release requests and record leader/waiter counts.
5. Count logical rebuilds and origin queries.
6. Assert all responses share correct version and freshness policy.
7. Assert dependency concurrency stays within budget.

Assertions should not demand "origin queries equal 1" if the design permits one refresh per instance or valid retries. Explicitly define coordination scope: per-process vs. cluster-wide. Thresholds must match approved design.

## 15. Example: Promoting a Reproduced Race Condition to Regression

Suppose two requests concurrently read inventory stock = 1 and both created reservations. The team fixed it using atomic conditional updates.

The regression test places a barrier after `read` forcing both actors onto the same snapshot. Once released, the database permits only one conditional update to succeed. Oracles verify:

- Exactly one reservation succeeds.
- Stock never turns negative.
- The losing actor receives the contracted conflict/insufficient-stock response.
- Zero duplicate events or side effects occur.
- Retrying with the same idempotency key creates no second reservation.

Placing this in Tier 1 gives fast feedback on every reservation-related change. An additional Tier 2 stress test can hunt other interleavings without replacing the deterministic schedule that caught this exact bug.

## 16. Regression Reporting and Evidence Bundles

Test results must let readers verify which version ran, which conditions occurred, which assertions passed, how recovery behaved, and whether environments cleaned up properly.

Suggested evidence bundle:

| Artifact | Contents |
|---|---|
| `test-manifest` | Run ID, scenario ID, seed, versions, topology, and config |
| `precondition` | Baseline health, SLIs, replica/queue/cache states |
| `fault-timeline` | Fault requests/applies/removals, targets, and timestamps |
| `schedule-trace` | Actors, synchronization points, interleavings, and scheduler decisions |
| `request-results` | Attempt IDs, operation IDs, latencies, and outcomes |
| `data-reconciliation` | Markers, missing/duplicates, versions/checksums, and unresolved items |
| `recovery-metrics` | Actual RTO/RPO, stable window, queue drain, and SLIs |
| `cleanup-report` | Created, cleaned, pending resources, and janitor actions |
| `test-summary` | Statuses, assertions, failure classification, and owner |

Keep secrets, real tokens, personal data, and sensitive payloads out of artifacts. Use synthetic data, masking/redaction, and policy-bound retention. Logs/traces need correlation IDs linking layers without logging sensitive values.

### 16.1. Explaining Failures in Test Results

On failure, report:

- First violated assertion.
- Expected vs. observed values.
- Timestamps and involved actors/operations.
- Whether preconditions/environment held.
- Whether faults hit intended targets.
- Whether later assertions cascaded or failed independently.
- Whether cleanup finished.

Avoid dumping only a giant stack trace or "expected true but was false". Results must supply enough context to separate regressions, environment issues, and harness bugs.

## 17. Controlling Cost and Stability of the Regression Suite

Reliability regressions can demand multiple nodes, runtime budgets, and fault controllers. Managing budgets keeps suites running sustainably instead of getting disabled for slowness.

Track:

- p50/p95 runtime per test and tier.
- Compute/storage cost and temporary resource counts.
- Environment-blocked and harness-failure rates.
- Flake rates and retry counts.
- Cleanup success rates and orphan resource age.
- Artifact collection duration.
- Test selection rate per change type.

Optimize with compact fixtures, controlled environment reuse, parallel execution in private namespaces, selective artifact capture, and appropriate tiering. Never share mutable state across tests merely to save time if it introduces new races or order dependencies.

### 17.1. Safe Parallel Execution

Each test needs private namespaces, key prefixes, queues, accounts, and fault targets. Shared resources like database clusters or fault controllers need concurrency budgets and proper locks/leases. Two tests mutating the same topology must serialize or run in separate environments.

Parallel execution must never alter test semantics. Tag run IDs and resource owners so cleanup never deletes another test's resources.

### 17.2. Never Optimize by Dropping Critical Assertions

You can trim runtime by shrinking datasets or reducing actor counts provided the invariant still triggers. Never drop data-loss reconciliation, fencing checks, cleanup, or recovery checks just for speed. If an assertion is costly, move it to a higher tier and document merge-gate coverage explicitly.

## 18. Maintaining and Expanding the Regression Suite

A regression suite is a living asset. As architectures, dependencies, or SLOs evolve, review tests so they continue guarding the right failure modes.

Review triggers:

- Changes to topology, quorum, replication, or failover policies.
- Changes to timeouts, retries, circuit breakers, cache TTLs, or lease durations.
- Changes to API/consistency contracts.
- Changes to RTO/RPO or SLI/SLOs.
- Updates to fault controllers, runtimes, or test harnesses.
- New incidents exposing uncovered failure modes.
- Chronically flaky, quarantined, or skipped-tier tests.

When a new incident occurs, follow this workflow:

1. Reproduce and identify root cause.
2. Identify violated invariants/SLIs.
3. Author a minimal schedule or fault profile.
4. Verify the fix with independent oracles.
5. Place the test in the right tier.
6. Assign owner and evidence links.
7. Monitor flake rate, runtime, and cleanup.

Avoid turning every incident into a redundant duplicate test. Extend an existing test with a new scenario when it guards the same invariant and preserves clean diagnostics.

## 19. Process for Promoting a Verified Scenario into CI

1. **Write a failure statement:** state trigger, impact, and violated invariant.
2. **Preserve investigation evidence:** capture timelines, traces, data, and triggering conditions.
3. **Define the test contract:** preconditions, fixtures, schedule, fault, oracles, recovery, and cleanup.
4. **Choose a tier:** evaluate runtime, dependencies, blast radius, and cadence.
5. **Create isolated fixtures:** run IDs, seeds, manifests, and resource ownership.
6. **Automate triggers:** fault profiles with scopes, TTLs, kill switches, and verification.
7. **Write assertions:** correctness, availability, latency, data integrity, RTO/RPO, and cleanup per scope.
8. **Integrate evidence:** logs, metrics, traces, markers, and environment manifests.
9. **Run baseline and fault:** verify the test catches the unpatched bug where reproducible, and passes post-fix.
10. **Assess flakiness:** run repeated seeded trials, classify failures, and eliminate nondeterminism.
11. **Add to pipelines:** merge gate, nightly, soak, or environment exercise per tier.
12. **Assign owner and maintain:** monitor runtime, flakes, cleanup, SLO drift, and review triggers.

Overall flow:

```mermaid
flowchart TD
    A[Verified incident or failure] --> B[Failure statement and invariant]
    B --> C[Specify preconditions, fixtures, fault and oracles]
    C --> D[Choose CI tier and guardrails]
    D --> E[Automate trigger and recovery]
    E --> F[Run test against known buggy build]
    F --> G[Re-run against fixed build]
    G --> H{Assertions and cleanup pass?}
    H -->|No| I[Classify product/harness/environment]
    I --> C
    H -->|Yes| J[Add to pipeline and save evidence]
    J --> K[Monitor flakes, runtime and SLO drift]
```

## 20. Completion Criteria and Reporting

A scenario should be marked promoted into regression only when it has:

- Clear failure statement and invariant.
- Reproduction evidence and sufficient causal understanding to build triggers.
- Test contract covering preconditions, fixtures, fault/schedule, oracles, recovery, and cleanup.
- Tier, runtime budget, environment requirements, and fault-injection permissions.
- Run IDs, seeds, manifests, and resource ownership.
- Correctness, SLI/SLO, and RTO/RPO assertions fitting the failure mode.
- Proof the test catches the target defect under controlled conditions, where reproducible.
- Passing results on the fix with saved evidence bundles.
- Verified cleanup; leftover resources handled via reconciliation.
- Flake rate, retry policy, owner, and review cadence.
- Untested scope and conclusion limits explicitly documented.

Never assume a regression suite guards a failure mode merely because tests run green. Prove tests trigger intended conditions, oracles catch violations when defects exist, and fixes preserve invariants within scope. A Tier 1 test does not prove cross-region failover; a short run does not prove multi-day soak stability; one successful request does not prove full data recovery.

Promoting verified scenarios into the reliability regression suite turns incident lessons into continuous verification. With explicit failure statements, fixtures, schedules, faults, oracles, SLI/SLO, recovery, and cleanup, pipelines detect regressions early, retain investigative evidence, and sustain confidence that systems meet reliability targets across code, configuration, and dependency changes.
