# Running by Change, Schedule, or Scoped On-Demand Request

## Lesson Objectives

Reliability testing must be triggered at the right time and with the right scope. A change to a retry policy may require immediately running the relevant component and integration checks; a failover exercise needs to run on a coordinated schedule; an operations team may need to request a test of a specific dependency or business journey after handling an incident.

Three common trigger modes are change-driven, scheduled, and scoped on-demand. Each has its own purpose, urgency, test-suite selection method, and control requirements. Running everything after every change slows pipelines and wastes resources. Running only on a schedule lets new bugs linger too long before detection. Allowing arbitrary requests without defining scope risks hitting the wrong environment or causing unintended impact.

After this lesson, you will be able to:

- Distinguish change-driven, scheduled, and scoped on-demand triggers.
- Map code, config, dependency, and infrastructure changes to the appropriate test set.
- Design periodic schedules based on risk, operational windows, and resources.
- Define a test run request with clear scope, objective, owner, environment, and limits.
- Orchestrate runs with deduplication, concurrency limits, timeouts, cancellation, and controlled retries.
- Establish guardrails, approvals, and impact permissions commensurate with scope.
- Track results, store evidence, and link runs to changes, releases, and incidents.

## 1. Three Ways to Trigger Reliability Testing

### 1.1. Change-Driven Testing

Change-driven testing is triggered when a change could affect reliability properties. Trigger sources include pull requests, commits, merges, configuration changes, dependency upgrades, schema changes, infrastructure-as-code updates, or release candidates.

Examples:

- Changing Order Service retry policy: run component tests for timeout, retry, and idempotency; then run integration tests with the related dependencies.
- Changing a database driver: run component checks, integration tests with the corresponding database, and system scenarios for critical transactions.
- Changing routing or network policies: run config validation and system tests; a broader exercise may be needed if the change affects failure domains.

The goal is to catch regressions close to the time of change, when code/config context is fresh and investigation costs are low.

### 1.2. Scheduled Testing

Scheduled testing runs at predetermined times, independent of a specific commit. It suits checks requiring long duration, steady load, accumulated data, or multi-team coordination.

Examples:

- Weekly soak tests to catch memory leaks or gradually growing backlogs.
- Periodic restore tests to prove backups remain usable.
- Monthly failover exercises or exercises following topology changes.
- Running baseline workloads during off-peak hours to compare capacity over time.

Schedules must account for maintenance windows, traffic, quotas, costs, and recovery capability. An automated schedule does not mean every run is allowed to start regardless of an ongoing environmental incident.

### 1.3. Scoped On-Demand Testing

On-demand testing is launched by an authorized person or system when a specific question needs an answer. Requests may arise after an incident, ahead of a special release, during dependency investigations, or to verify remediation.

Examples:

- After fixing a circuit breaker, the owner requests re-running the dependency timeout scenario on staging.
- Before switching regions, the reliability lead requests a failover test of a payment journey in an isolated environment.
- After modifying broker config, the operations team requests an integration run with a specific test topic and consumer group.

A valid request must specify the objective, environment, components, test suite, data, duration, owner, impact limits, and required evidence. "Run all reliability tests" is an under-scoped request unless backed by justification and a resource plan.

## 2. Comparing the Three Triggers

| Criterion | Change-Driven | Scheduled | Scoped On-Demand |
|---|---|---|---|
| Trigger event | Code/config/dependency/infrastructure change | Specific time or cadence | Identified person/team submits request |
| Primary goal | Detect change-induced regressions | Detect drift/degradation over time and verify periodically | Answer a specific operational question |
| Execution timing | Near PR, merge, or release | Within predefined windows | When needed, after permission and readiness checks |
| Scope | Inferred from change impact and policy | Predefined in schedule | Declared in request and validated |
| Test set | Subset relevant to changed area | Periodic risk-based suite | Suite chosen for the requested goal |
| Key controls | Dependency mapping and CI gates | Schedule, concurrency, and maintenance windows | Authorization, scope validation, and approval |
| Example | Retry change → timeout/retry tests | Weekly soak test | Post-incident failover check |

The three triggers can work together. An infrastructure change might trigger integration tests immediately while also scheduling a failover exercise sooner than usual. Nevertheless, each run still needs a traceable objective and scope.

## 3. Change-Driven: From Diff to Test Suite

The key to change-driven testing is mapping changes to risk and appropriate tests. Running too little risks missing impacts; running too much slows CI and creates noise.

### 3.1. Classifying Changes

A pipeline can classify changes into groups:

- **Application code:** logic, exception handling, concurrency, caching, or state management.
- **Reliability configuration:** timeouts, retries, circuit breakers, rate limits, pool sizes, and health checks.
- **API/message contract:** schemas, serialization, event types, producer/consumer behavior.
- **Data layer:** schema migrations, indexes, transaction isolation, backups, or replication.
- **Infrastructure:** networks, routing, DNS, load balancers, node pools, storage, and regions.
- **Observability:** metrics, alerts, trace propagation, and log formats.
- **Deployment/runtime:** container images, runtime versions, resource requests/limits, and rollout policies.

Each change category can map to one or more test tiers. Changes to a shared library can affect multiple services even if the diff touches only a single package.

### 3.2. Relying on a Dependency Graph

Do not select tests based solely on folder names or file paths. A change in a shared HTTP client can affect multiple services; a change in a reporting-only module may not require running the full checkout suite.

A dependency graph should capture:

- Direct and transitive module/package dependencies.
- Services using changed libraries or contracts.
- Related databases, brokers, and APIs.
- Test suites covering each component and business journey.
- Criticality or blast-radius tier of consumers.

When the graph is incomplete, fall back to a broader regression set per policy and document the selection limits. Never assume a change affects only one service simply because the file resides in that service's directory.

### 3.3. Test Suite Selection Rules

A simple matrix provides a starting point:

| Change | Minimum Checks | Potential Escalation |
|---|---|---|
| Retry/timeout/circuit breaker | Component tests | Integration and system scenarios if critical path changed |
| Shared client/library | Component + contract tests | Integration of critical consumers |
| Database schema | Migration/component checks | Integration, data validation, and system flows |
| Broker/message schema | Serialization/contract tests | Producer/consumer integration and backlog recovery |
| Network/routing/IaC | Config validation | System scenario or full-system exercise |
| Backup/restore/replication | Tool/config checks | Restore tests, data reconciliation, and RTO/RPO exercise |
| Metric/alert changes | Query/rule validation | Scenario tests verifying signal under fault conditions |

This is a baseline. Service owners must add cases tailored to their architecture and incident history.

### 3.4. PR Feedback vs. Post-Merge Checks

Not all tests need to block PRs. They can be divided into:

- **Required checks:** fast, stable, and directly protecting correctness/reliability; must pass before merge.
- **Post-merge checks:** require integrated environments or longer runs; run after merge but before release gates.
- **Release qualification:** verifies system scenarios, migrations, rollouts, and recovery before shipping.
- **Scheduled exercises:** long-running or broad-scope periodic checks.

If a critical test runs only post-merge, the pipeline must explicitly hold the release until it passes. Never let a "running" state be mistaken for "passed".

## 4. Scheduled Testing: Cadence, Windows, and Resources

Scheduled testing checks properties hard to detect in short commit runs: cumulative degradation, config drift, unrestorable backups, capacity shifts, and failover procedures over time.

### 4.1. Choosing Cadence by Objective

| Objective | Reference Cadence | Rationale |
|---|---|---|
| Component regression | Every PR/commit | Fast feedback on changes |
| Integration contract | Every main build or daily | Catch drift between services/dependencies |
| System reliability scenario | Every release candidate or weekly | Verify business journeys and SLI/SLO |
| Soak/load trend | Weekly or per load cycle | Detect leaks, queue growth, and saturation |
| Backup restore/PITR | Per data policy, frequent enough to prove restorability | Verify real backups and log chains |
| Full-system failover | Risk-based, operational schedule, or topology changes | Validate failure domains and coordination procedures |

These intervals are suggestions only. Final cadence should be based on criticality, RTO/RPO, incident history, cost, and internal requirements.

### 4.2. Choosing Execution Windows

Before scheduling, check:

- Production or shared staging traffic during that window.
- Batch jobs, backups, data refreshes, and periodic jobs that may contend for resources.
- Maintenance windows and planned infrastructure changes.
- Personnel availability to observe and intervene if a test crosses thresholds.
- Quota limits, cloud costs, and artifact storage capacity.
- Ability to clean up and recover before the next workload begins.

Full-system exercises must not start automatically merely because the clock struck the scheduled hour if an active incident is underway or readiness gates are unmet.

### 4.3. Schedules Must Include Skip or Defer Conditions

A scheduled run should support states such as `SKIPPED`, `DEFERRED`, or `BLOCKED` when:

- An active incident affects the environment or dependencies.
- Another run already holds the same target or failure domain.
- The baseline is unhealthy.
- Capacity or quota is insufficient.
- Required owners/on-call staff are unavailable for supervised exercises.
- Backups, datasets, or test environments are not ready.

Controlled deferral is better than starting fault injection under unobservable or unrecoverable conditions.

### 4.4. Avoiding Thundering Herd Schedules

Multiple suites starting at the top of the hour can create load spikes on shared staging, brokers, databases, or runner fleets. Use jitter, staggered schedules, concurrency limits, and resource reservations to reduce contention.

Specifically, never let a soak test, a restore test, and a system load test hit a shared dependency simultaneously if their results must be analyzed independently.

## 5. Scoped On-Demand Requests

On-demand runs need a clear request contract so submitters, executors, and consumers of results agree on the same objective.

### 5.1. Minimum Required Fields

| Field | Required Information |
|---|---|
| `request_id` | Unique identifier for the request |
| `requested_by` | Person or team accountable for the request |
| `owner` | Person/team receiving results and handling follow-ups |
| `purpose` | The reliability question to be answered |
| `environment` | Specific environment and account/cluster |
| `target_scope` | Permitted services, components, tenants, regions, or resources |
| `test_suite` | Specific scenario/test ID to run |
| `workload` | Expected load, data, and duration |
| `fault_profile` | Fault type, intensity, duration, and target if applicable |
| `time_window` | Execution window and timezone |
| `guardrails` | Stop thresholds, quotas, and blast-radius limits |
| `approval` | Required approvals per policy |
| `evidence` | Metrics, logs, traces, data checks, and reports to preserve |

A request does not need fields unrelated to the test (such as fault or workload details when unused), but applicable fields must be specified. Do not auto-fill sensitive values or guess scope when a request omits information.

### 5.2. Verifiable Objectives

A request to "check system stability" is too vague. A good objective states conditions and expected outcomes.

Example:

"In staging, delay the Inventory test endpoint by up to 800 ms for 5 minutes; verify Order API keeps browse-flow goodput within baseline thresholds, retries obey policy, no duplicate orders are created, and backlogs return to normal after fault removal."

This objective specifies environment, dependency, fault type, intensity, duration, and evaluation criteria. Running at a larger scope requires declaring separate targets and obtaining matching approvals.

### 5.3. Permission and Approval Checks

The orchestration system must verify the requester is authorized to run the test suite and affect the targets. Permission to run component tests does not imply permission to stop services, alter routing, or restore databases.

Fault injection, failover, restores, or multi-service scopes require policy-based approvals and a designated person authorized to call a stop. Requests may be rejected if targets fall outside the allowlist or lack an owner.

### 5.4. Never Turn Requests into Unbounded Authority

A scoped request must cap resources, tenants, intensity, duration, and target counts. If a selector matches more resources than expected, the run must halt before applying changes. If environment or resource identity cannot be verified, do not proceed.

## 6. Run Orchestration: Deduplication, Concurrency, and Cancellation

When multiple triggers arrive closely together, the same test suite may be requested repeatedly. An orchestrator must handle duplication and resource contention.

### 6.1. Trigger Deduplication

For example, a commit generates multiple webhooks due to retries; a scheduler re-sends an event without receiving an ACK; a user clicks re-run while the previous run is still initializing. Without deduplication, multiple runs could hit the same target concurrently.

An idempotency key can be built from relevant attributes:

```text
dedup_key = hash(
  trigger_type,
  source_revision_or_schedule_slot,
  test_suite_id,
  environment,
  target_scope
)
```

This is a conceptual example. Real keys must distinguish intentionally different runs while recognizing duplicate webhook/schedule deliveries.

If a duplicate trigger matches an active run, attach the trigger to the existing run or mark it `DUPLICATE_SUPPRESSED`, per policy. Do not spawn a second run simply because the first request has not yet responded.

### 6.2. Concurrency Limits and Resource Locks

Limit concurrent runs by:

- Test suite or service.
- Environment, cluster, region, or namespace.
- Shared database, broker, tenant, or resource.
- Runner capacity and quotas.
- Potentially affected fault domains.

For fault-injection tests, use locks or leases per target/failure domain to prevent two runs from injecting faults into the same resource simultaneously. Leases must have TTLs and release mechanisms if a runner dies.

### 6.3. Timeouts and Cancellation

Every run needs an overall timeout and phase timeouts. When a user cancels or a guardrail fires:

1. Stop creating new faults or expanding targets.
2. Send cancellation to the runner and cancellable steps.
3. Remove active faults per runbook.
4. Wait for in-flight operations to reach a safe point or determine final state.
5. Clean up temporary resources and release locks.
6. Reconcile data, queues, and environment state.
7. Record final status as `CANCELLED`, `ABORTED`, or equivalent, along with the reason.

Closing a UI or losing client connection does not prove a run stopped. The orchestrator must track runner and fault-controller states directly.

### 6.4. Orchestrator Retries

Retrying an orchestration action differs from retrying a test case. When a runner disconnects, the orchestrator must check the run ID and current state before creating a new attempt. Apply/cleanup operations must be idempotent or detect already-applied states.

Never blindly retry a fault-injection command with side effects. If an apply result is unknown, query target state and event logs before re-issuing.

## 7. Guardrails and Readiness Gates

Triggers only determine when to run; readiness gates decide whether the environment meets conditions to run.

### 7.1. Common Guardrails

- Environment, account, cluster, and targets match the request.
- Test suite and artifact/version are pinned.
- Owner, approvals, and impact permissions are valid.
- Targets are within the allowlist; no denylist violations.
- Target count, traffic share, fault intensity, and duration are within limits.
- Baseline and telemetry are operational.
- Stop conditions, kill switch, and recovery plan exist.
- No other run holds the same resource lock.

### 7.2. Tiered Guardrails

Component checks may only require timeouts, resource limits, and isolated data. Integration/system tests additionally need dependency health, namespaces, and quotas. Full-system exercises require an exercise lead, approvals, a communication plan, blast-radius boundaries, stop conditions, and a recovery owner.

Do not apply the same minimal guardrail set to all scopes. Controls must scale with potential impact.

### 7.3. Stopping When Conditions Drift

Readiness holds only at the moment of inspection. While waiting on a schedule or queue, the environment can change. Immediately before execution, re-verify targets, incident state, capacity, locks, and approval expiration.

During execution, stop if SLIs breach thresholds, blast radius expands, telemetry drops out, targets change, or recovery paths become unavailable. Record the reason and cleanup status.

## 8. Run States and Orchestration Lifecycle

A clear state model prevents confusing an accepted request with a completed test.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> QUEUED
    QUEUED --> DEFERRED
    QUEUED --> RUNNING
    DEFERRED --> QUEUED
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> ABORTED
    RUNNING --> ABORTED
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    ABORTED --> [*]
```

Reference meanings:

- `REQUESTED`: trigger/request received.
- `VALIDATING`: verifying permissions, scope, targets, and readiness.
- `QUEUED`: valid and waiting for resources/window.
- `DEFERRED`: intentionally postponed, awaiting conditions or new slot.
- `RUNNING`: test is executing.
- `SUCCEEDED`: completed and all required assertions passed.
- `FAILED`: test finished but an assertion failed or execution errored.
- `REJECTED`: invalid or unauthorized request.
- `CANCEL_REQUESTED`: cancel signal received, shutdown not yet confirmed.
- `CANCELLED`: stopped on request and cleanup passed.
- `ABORTED`: halted by guardrails, incident, or orchestration failure; read reason.

Do not mark `SUCCEEDED` merely because the runner exited with code 0 without verifying artifacts and assertions. Do not mark `CANCELLED` while faults remain active or background operations are unresolved.

## 9. Results, Notifications, and Evidence

Results must answer who requested the run, why it ran, which tests executed, what scope was affected, what conditions were verified, and what remains unproven.

### 9.1. Metadata to Store

- Trigger type and trigger event ID.
- Request ID, run ID, and deduplication key.
- Requested by, owner, approver, and exercise lead if applicable.
- Commit/revision, artifact digest, config version, and dependency versions.
- Environment, cluster, tenant, resource scope, and test suite.
- Start/end time, queue wait, execution duration, and cancellation/cleanup time.
- Guardrails, fault profile, target list, and dry-run result.
- Final status, assertion results, and fail/skip/defer reasons.
- Links or references to metrics, logs, traces, artifacts, and data reconciliation.

### 9.2. Operational Metrics of the Test System

Beyond application reliability metrics, track the orchestration system itself:

- Run counts by trigger type and status.
- Queue depth and queue wait time.
- Run duration by suite/tier.
- Pass/fail/skip/defer/reject rates.
- Suppressed duplicate triggers.
- Runner utilization and concurrency saturation.
- Cleanup success rate and runs leaving residual resources.
- Time from change event to test result.
- Percentage of scheduled runs completing within expected windows.

These metrics expose overloaded pipelines, unrealistic schedules, or chronically deferred runs.

### 9.3. Result Notifications

Notifications should include run ID, status, objective, scope, key outcomes, and evidence links. On failure, specify the failed assertion or stage, owner, and next action. On skip/defer, state the reason and conditions to re-run.

Never send a notification saying only "test failed" if recipients cannot identify which test, revision, or environment was affected.

## 10. Example: Three Triggers for One Reliability Scenario

Suppose scenario `ORDER-DEPENDENCY-RESILIENCE` tests Order Service when the Inventory dependency is slow.

### 10.1. Change-Driven

A PR updates a timeout in Order Service. Dependency mapping identifies this scenario as relevant, so CI runs component checks and integration tests. The system scenario runs only if the change touches a critical path or policy requires it.

The run is linked to the commit SHA, pull request, and test suite version. If it fails, the merge gate remains failed.

### 10.2. Scheduled

Weekly, the scenario runs on staging with a representative workload to detect drift in dependency latency, connection pools, or configuration. The scheduler picks a low-traffic window, checks no active run holds the target, and defers if staging has an incident.

Results are compared against previous weeks' baselines, recording goodput, p95/p99 latency, retry amplification, and backlog recovery.

### 10.3. Scoped On-Demand

Following an incident caused by slow Inventory, the service owner requests re-running the scenario with a specific profile in a test namespace. The request states the objective, owner, target, fault duration, stop threshold, and required evidence. The orchestrator checks permissions, scope, resource locks, and readiness before queuing.

All three runs share the scenario definition but differ in trigger, revision, workload, timing, and objective. Never collapse their results into a single pass; keep each run's conditions distinct.

## 11. Example Trigger Policy Configuration

```yaml
reliability_automation:
  suite: ORDER-DEPENDENCY-RESILIENCE
  change_triggers:
    - paths:
        - services/order/**
        - libraries/http-client/**
        - contracts/inventory/**
      run:
        - component-timeout-retry
        - inventory-contract
      required_before_merge: true
    - paths:
        - infrastructure/network/**
        - deployment/routing/**
      run:
        - routing-integration
        - checkout-system-scenario
      required_before_release: true
  schedule:
    cadence: weekly
    window: "02:00-04:00 UTC"
    timezone: UTC
    defer_if:
      - active_incident
      - target_locked
      - baseline_unhealthy
  on_demand:
    allowed_requesters:
      - order-platform-team
      - reliability-operations
    required_fields:
      - purpose
      - environment
      - target_scope
      - test_suite
      - owner
    require_approval_for:
      - full_system
      - failover
      - restore
  orchestration:
    max_concurrent_per_environment: 2
    deduplicate: true
    run_timeout: 45m
    require_cleanup: true
```

This is an illustrative structure. Real syntax depends on the CI/orchestrator. Path filters must be checked against the dependency graph; schedules need explicit timezones; permissions and approvals must come from an authoritative identity system. Do not use this sample YAML as a production policy without tuning and verification.

## 12. Common Mistakes

- **Running the entire suite on every change:** slows CI and wastes resources unnecessarily.
- **Running only on a schedule:** change-introduced regressions linger until the next scheduled cycle.
- **Schedules ignoring incidents or maintenance:** fault tests can pile onto real incidents.
- **Under-scoped on-demand requests:** unclear targets, owners, or stop conditions.
- **Substituting path filters for a dependency graph:** misses consumers of shared libraries.
- **Not deduplicating webhooks:** one change spawns duplicate runs.
- **No concurrency limits:** multiple runs overload or fault shared dependencies simultaneously.
- **Retrying apply commands when outcome is unclear:** may apply faults multiple times.
- **Canceling in the UI while the runner keeps going:** resources or faults persist after users think the run stopped.
- **Not re-checking readiness before execution:** environment changed while the run sat in queue.
- **Not storing trigger/revision/scope:** results cannot be tied back to changes or requests.
- **Equating skipped with passed:** unexecuted tests provide zero passing evidence.
- **Closing a run when cleanup failed:** leaves stray resources and corrupts environment state.

## 13. Completion Checklist

- [ ] All three triggers are defined: change-driven, scheduled, and scoped on-demand.
- [ ] Change mapping considers code, config, dependencies, contracts, data, and infrastructure.
- [ ] Test selection uses a dependency graph and risk policy, not file names alone.
- [ ] Required checks, post-merge checks, and release qualification have clear gates.
- [ ] Scheduled cadence has an objective, timezone, window, and defer conditions.
- [ ] Schedules account for incidents, maintenance, capacity, quotas, and target locks.
- [ ] On-demand requests include purpose, owner, environment, target, suite, and guardrails.
- [ ] Authorization and approval match the blast-radius tier.
- [ ] Deduplication prevents repeated webhooks/schedules/requests from spawning duplicate runs.
- [ ] Concurrency limits and resource locks protect shared dependencies.
- [ ] Runs have verified timeouts, cancellation, and cleanup.
- [ ] Readiness is re-checked right before execution and during the run.
- [ ] Run states distinguish success, fail, reject, defer, cancel, and abort.
- [ ] Evidence links trigger, revision, run ID, scope, metrics, logs, and traces.
- [ ] Test system telemetry tracks queues, durations, pass/fail, cleanup, and runner capacity.
- [ ] Skipped or deferred results are never reported as passes.

Change-driven runs catch regressions close to code/config edits; scheduled runs validate trends and periodic recovery capability; scoped on-demand runs answer targeted operational questions. When all three share scenario definitions while maintaining distinct triggers, permissions, scopes, orchestration, and evidence, reliability testing can run frequently with controlled cost, blast radius, and traceability.
