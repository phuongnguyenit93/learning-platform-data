# Separating Fast Component Checks from Full-System Exercises

## Lesson Objectives

Reliability testing needs to happen across multiple scopes. A fast check on a single component can detect timeout, retry, circuit breaker, or bad data handling bugs within seconds. A full-system exercise can test failover, dependency chains, recovery capability, and impact on business journeys, but it typically costs more preparation time, resources, and coordination.

If every change had to wait for a large exercise, CI feedback would be slow and teams would struggle to pinpoint the failing component. If only small checks are run, teams can miss bugs that only surface when multiple services, networks, data, and orchestration mechanisms interact together. A tiered testing portfolio is needed, selecting scope based on risk and using results from lower tiers to decide when to escalate to larger exercises.

After this lesson, you will be able to:

- Distinguish between fast component checks, integration testing, and full-system exercises.
- Choose test scope based on change type, blast radius, and business risk.
- Design fast, deterministic reliability checks that can run frequently in CI.
- Identify assumptions that component checks cannot prove.
- Plan end-to-end exercises with appropriate environments, dependencies, data, and guardrails.
- Organize cadence, quality gates, escalation, and evidence across tiers.
- Optimize feedback time while preserving the ability to detect distributed and recovery failures.

## 1. Why Separate Test Scopes?

Reliability testing answers different kinds of questions. Some questions can be tested with a single process or a mocked dependency; others require multiple real services, real infrastructure, or an end-to-end business journey.

For example, to verify that a retry policy caps attempt counts and uses backoff, a team can run a unit/component test with a simulated dependency. To verify whether slow Inventory Service responses cause Order Service to hold its connection pool until checkout is blocked, at least an integration environment with the related components is needed. To verify that users can still complete transactions when a zone loses connectivity and traffic shifts to the remaining zone, an exercise at the system or failure-domain scope is needed.

Each scope has strengths and limitations:

- Small scope runs fast, repeats easily, isolates root causes, and controls conditions well.
- Integration scope verifies contracts and interactions between components.
- Full-system scope tests combined effects, routing, capacity, data, and real operational procedures.

One tier should never be treated as a complete substitute for another. A passing component test does not prove full-system failover succeeds; a passing large exercise does not guarantee every minor error-handling branch has been tested.

## 2. Tiers of a Reliability Testing Portfolio

A portfolio can be organized into four tiers. Tier names do not have to be identical across teams; what matters is that scope, speed, environment, and evidence are clearly defined.

| Tier | Scope | Characteristics | Typical Questions |
|---|---|---|---|
| T1 — Component | A single function, module, process, or isolated service | Fast, deterministic, easy to repeat and isolate | Do retries stop at the limit? Is the timeout applied? |
| T2 — Integration/contract | A group of services or direct dependencies | Tests protocols, contracts, and cross-service state | Does the service handle broker message redelivery properly? |
| T3 — System scenario | A business journey across multiple services in an integrated environment | Includes representative workload, telemetry, and data | Does checkout still complete when a dependency is slow? |
| T4 — Full-system exercise | Multiple failure domains, zones, clusters, or operational procedures | Broad coordination, larger blast radius, requires guardrails and owners | Do failover and data recovery meet RTO/RPO across the entire journey? |

### 2.1. Component Tier

This tier verifies the behavior of a single component under controlled fault conditions. Dependencies can be replaced with fakes, stubs, mock servers, or test containers depending on the objective.

Examples:

- When a dependency times out, the client enforces the deadline and does not retry indefinitely.
- When receiving the same idempotency key twice, the service does not create duplicate side effects.
- When the circuit breaker is open, requests fail fast according to policy.
- When a worker receives a malformed message, retry and dead-lettering occur the exact configured number of times.
- When a process restarts, durable state is not lost.

The component tier is generally suitable to run on every pull request or commit because execution time is short and environmental dependencies are minimal.

### 2.2. Integration and Contract Tier

This tier tests a subset of real or protocol-compatible components. Dependencies can run in containers, sandboxes, or dedicated test environments.

Examples:

- Order Service calls Inventory Service over HTTP/gRPC and handles timeouts properly.
- A producer emits events matching the schema understood by the current consumer.
- Database transactions and outbox records are persisted consistently.
- Consumers handle redelivery without creating duplicate side effects.
- Service discovery and authentication work between components.

This tier catches integration bugs that simple mocks hide, though it does not necessarily reflect production load, topology, or failure domains.

### 2.3. System Scenario Tier

This tier runs a business journey across the involved services with sufficient workload, data, and telemetry to evaluate end-to-end outcomes.

Examples:

- Create an order, reserve inventory, emit events, and confirm downstream state while the broker is slow.
- Run steady load while a dependency experiences elevated latency.
- Stop a replica and verify requests route to another replica.
- Restore a test database to a checkpoint and reconcile journey data.

### 2.4. Full-System Exercise Tier

Full-system exercises test interactions across multiple services, infrastructure layers, failure domains, and operational procedures. They may include cross-zone failover, loss of a shared dependency, backup restoration, backlog draining, traffic shifting, and cross-team coordination.

This tier usually requires scope approval, time coordination, an exercise lead, communication channels, stop conditions, and a recovery plan. It should be executed on a cadence matching risk, not necessarily on every commit.

## 3. What Fast Checks Can and Cannot Prove

### 3.1. What Fast Checks Can Prove

- Configured retry, timeout, backoff, jitter, and circuit breaker logic.
- Exception handling, cancellation, and error states of a component.
- Idempotency at a module or service boundary.
- Validation rules, fallbacks, and handling of malformed input data.
- Behavior when a dependency returns slow, erroneous, or schema-invalid responses.
- State persistence and process recovery mechanisms in isolation.
- Contracts between producer/consumer or client/server.

### 3.2. What Fast Checks Are Insufficient to Prove

- Real traffic routing across zones or regions.
- Capacity when losing a node or multiple replicas simultaneously.
- Network partitions, DNS propagation, or route changes on real topology.
- Coordination of autoscaling, load balancers, service meshes, and control planes.
- Consistency across multiple databases, brokers, caches, and object stores.
- End-to-end RTO/RPO of recovery procedures.
- Operational readiness of teams when coordinating failover or restore.
- Impact of background load, large tenants, and shared dependencies.

Component test results are meaningful only under their established assumptions. If a test replaces the database with a mock, it does not prove that transaction logs, locks, replication, or failover of the real database work properly.

## 4. Choosing Scope by Change Type and Risk

Not every change requires a full-system exercise. Identify which layer a change affects, which properties it could break, and what the maximum blast radius is.

### 4.1. Local Logic Changes

Examples: updating retry counts, timeout mappings, or response parsers.

Typically appropriate scope:

- Component tests covering success, timeout, error, and retry branches.
- Contract tests confirming response/error mapping compatibility.
- Additional system tests if the change affects latency, load, or cross-service side effects.

### 4.2. Dependency or Protocol Changes

Examples: swapping a broker client, upgrading a database driver, changing an API version, or modifying a message schema.

Typically required scope:

- Component tests for error-handling logic.
- Integration/contract tests with the corresponding dependency version.
- System scenarios verifying business flows and telemetry.
- Broader exercises if the dependency is on a shared critical path or alters failover mechanisms.

### 4.3. Infrastructure or Topology Changes

Examples: changing network policies, service mesh, load balancers, node pools, or region routing.

Component tests can check configuration or controller logic, but system/full-system exercises are needed to prove real traffic paths and failure domains. Verification must cover both the control path and rollback capability.

### 4.4. Backup, Restore, or Failover Changes

These changes carry data and RTO/RPO risks. Integration/system tests are needed to verify backup chains, log replay, replication, and reconciliation. Full-system exercises are appropriate when verifying that multiple dependencies and operational procedures recover together.

### 4.5. Scope Selection Matrix

| Change/Risk Type | Component | Integration | System | Full-system |
|---|---:|---:|---:|---:|
| Local retry/timeout fix | Required | When contract is affected | Risk-based | Rarely needed |
| Dependency client/driver change | Required | Required | Usually needed | If broad critical-path impact |
| Schema/message contract change | Required | Required | Needed for business flow | When multiple domains or critical consumers |
| Routing/network topology change | Supporting | Possible | Required | Based on blast radius |
| Failover/replication change | Supporting | Required | Required | Usually needed for high-risk changes |
| Backup/restore/PITR change | Supporting | Required | Required | Needed when RTO/RPO spans multiple systems |
| UI or non-reliability logic fix | Per change | When needed | Risk-based | Usually not needed |

The matrix is a starting point. Service owners and reliability owners must decide the final scope based on architecture, blast radius, and incident history.

## 5. Designing Fast Reliability Checks for CI

A good fast check has a small objective, clear conditions, bounded duration, and easily diagnosable output. It should run independently of unstable external environments when the goal is to test component logic.

### 5.1. Characteristics of a Fast Check

- **Deterministic:** identical inputs and conditions produce consistent results.
- **Isolated:** does not affect shared systems or real data.
- **Bounded:** has its own timeout and resource limits.
- **Repeatable:** can be re-run to confirm failures.
- **Diagnostic:** clearly pinpoints the assertion, component, and failure condition.
- **Fast feedback:** completes within a duration suitable for the pipeline.
- **Owned:** has a responsible team to fix failures.

### 5.2. Component Check Examples

| Property | Test Setup | Assertion |
|---|---|---|
| Timeout | Simulated dependency returns no response | Caller stops waiting at the deadline |
| Retry | Dependency returns transient errors several times | Attempt count does not exceed limit; backoff is applied |
| Circuit breaker | Error rate exceeds threshold in test | Breaker opens and subsequent requests fail fast |
| Idempotency | Send the same key multiple times | Only one side effect is created |
| Cancellation | Cancel before commit point | Worker stops at a safe point |
| Message redelivery | Redeliver the same message ID | Consumer does not process business logic twice |
| Resource cleanup | End test while operation is running | Workers, connections, and temporary resources are released |
| Recovery state | Restart process after checkpoint | Durable state is reloaded accurately |

### 5.3. Using Fakes, Stubs, Mocks, and Test Containers Appropriately

- **Fake:** a lightweight implementation with behavior close to the dependency for testing logic.
- **Stub:** returns predetermined responses to exercise a specific conditional branch.
- **Mock:** verifies specific calls or interactions.
- **Test container/sandbox:** runs a real or compatible dependency to verify protocol, transaction, and product semantics.

Overly detailed mocks can cause tests to assert only the current implementation rather than the real contract. For databases, brokers, or network clients, use test containers or compatible environments when real semantics must be verified.

### 5.4. Avoiding Flaky Tests

Avoid relying on fixed sleeps, uncontrolled wall-clock time, or unstable external services. Use synchronization primitives, bounded polling with deadlines, fake clocks where appropriate, and test data with unique IDs.

If a test fails intermittently, preserve logs and execution conditions for triage. Do not automatically retry the entire suite indefinitely, as that can mask real bugs and lengthen pipelines.

## 6. Designing Controlled Integration Tests

Integration tests should verify boundaries that component tests cannot accurately represent.

### 6.1. Choosing Necessary Real Dependencies

You do not need to spin up the entire architecture for every integration test. Pick the exact dependencies relevant to the hypothesis:

- Real database when testing transactions, constraints, isolation, or migrations.
- Real broker when testing acks, offsets, redelivery, and ordering.
- Real or contract-compatible HTTP/gRPC service when testing serialization, timeouts, and authentication.
- Network proxy when testing connection resets, latency, or routing at a specific boundary.

### 6.2. Keeping Environments and Data Isolated

Each run should have its own namespace, schema, topic, tenant, or dataset whenever possible. Use a Run ID to associate resources and cleanup. If shared dependencies must be used, enforce quota limits and avoid tests that can affect other teams' data or traffic.

### 6.3. Verifying Contracts and Versions

Integration tests must record versions of services, schemas, brokers/clients, and configs. Passing against an older dependency version does not prove compatibility with the new version being deployed.

For producers/consumers, verify both directions of compatibility required during rollout, not just one direction on the current version.

## 7. Designing Full-System Exercises

A full-system exercise tests a reliability hypothesis across multiple components and operational procedures. It needs a concrete goal, bounded scope, coordinator, and measurable evidence.

### 7.1. Starting from a Hypothesis

Example:

"When Inventory Service loses connectivity for 3 minutes, Order Service will cap retries, keep goodput of non-inventory features within the defined threshold, create no duplicate orders, and drain the backlog after the dependency recovers."

The hypothesis should state:

- Triggering fault or event.
- Systems and dependencies in scope.
- Expected behavior of each service.
- SLI/SLO, goodput, and correctness criteria.
- Stop conditions and recovery method.
- Evidence to collect.

### 7.2. Defining Blast Radius and Permissions

Specify the environment, cluster, region/zone, tenant, workload, resources permitted for fault injection, and excluded resources. Use allowlists and dry-runs to confirm targets before applying faults.

For full-system exercises, identify both shared dependencies and control paths. The kill switch must operate independently of the faulted component.

### 7.3. Readiness Gate

Before starting, verify:

- Correct environment and correct versions.
- Stable baseline with no active incident affecting results.
- Sufficient capacity for workload, fault, and recovery.
- Load generator is calibrated.
- Datasets and checkpoints can be reconciled.
- Metrics, logs, traces, and alerts are operational.
- Stop conditions, owners, communication channels, and rollback are ready.
- Related teams know the exercise timing and scope.

If a critical condition is unmet, postpone the exercise or narrow the scope. Never inject faults just to check whether the environment is ready.

### 7.4. Phased Execution

A large exercise can start with a small fault, verify behavior, and then increase intensity or scope. Each step has clear continuation criteria.

Example:

1. Run baseline and save results.
2. Inject small latency into a test dependency.
3. Verify timeouts, retries, and circuit breakers.
4. Increase fault level or shift to a replica/zone as planned.
5. Observe goodput, latency, error rate, and backlog.
6. Remove the fault, monitor recovery, and reconcile data.
7. Proceed to the next scope only when guardrails and evidence pass.

### 7.5. Coordination and Communication

For broad exercises, designate:

- Exercise lead: responsible for go/no-go and stop decisions.
- Fault operator: applies and removes faults.
- Service owners: observe components and confirm behavior.
- Observer/scribe: records timeline, decisions, and evidence.
- Recovery owner: executes recovery and reconciliation.

Record a unified timeline in UTC. Every scope change, pause, rollback, and stop must have a timestamp and decision-maker.

## 8. Tiered Automation in CI/CD

Pipelines should run checks of appropriate scope at the right moment. Do not put a multi-hour exercise on every pull request if it slows feedback without proportionate defect-detection value.

### 8.1. Example Multi-Tier Pipeline

```mermaid
flowchart TD
    PR[Pull request / commit] --> C[Component reliability checks]
    C -->|Pass| I[Integration and contract checks]
    C -->|Fail| F1[Block change and report]
    I -->|Pass| S[System scenario tests]
    I -->|Fail| F2[Block change and report]
    S -->|Pass| D[Deploy to staged environment]
    S -->|Fail| F3[Hold release]
    D --> R[Observe SLI/SLO guardrails]
    R -->|Pass| P[Progressive rollout]
    R -->|Fail| RB[Stop / rollback / investigate]
    P --> G[Scheduled full-system exercise]
```

This diagram is one organizational pattern. Some projects run integration checks in parallel with component tests, or run system scenarios only on the main branch. Choose the structure based on pipeline duration and dependency coupling.

### 8.2. Tiered Quality Gates

| Gate | Example Criteria | Action on Failure |
|---|---|---|
| Component | No regressions in timeout/retry/idempotency checks | Block merge or request fix |
| Integration | Contract, transaction, and dependency semantics pass | Block build/release candidate |
| System | Goodput, latency, error rate, and correctness within thresholds | Hold release in test environment |
| Staged rollout | Guardrails by version/cohort hold over observation window | Pause or rollback per runbook |
| Full-system exercise | Failover, recovery, and RTO/RPO meet plan | Keep exercise open; create remediation items |

Gates must use real results and agreed thresholds. Do not turn every warning into a blocker without separating signal from noise; equally, never ignore correctness bugs just because latency looks good.

### 8.3. Failure Triage and Reruns

When a test fails, record test ID, commit, version, environment, Run ID, logs, and fault conditions. Classify the failure:

- Product defect: incorrect component or system behavior.
- Environment failure: test dependency or environment unavailable.
- Test harness failure: bug in runner, generator, or assertions.
- Flaky result: unstable result requiring root-cause investigation.

Rerun only with a clear reason and preserve the initial failure result. Never automatically turn a passing rerun into a final pass if the initial failure remains unexplained.

## 9. Cadence: Frequent Checks and Periodic Exercises

Frequency must balance feedback speed, cost, and risk level. A reference pattern:

| Frequency | Typical Scope | Objective |
|---|---|---|
| Every commit/PR | Component checks | Fast regression detection |
| Every main build or merge | Integration/contract | Verify service/dependency boundaries |
| Every release candidate | System scenarios | Verify business flows and SLI/SLO |
| Weekly/monthly schedule or major change | Full-system exercise | Validate failover, recovery, and operational procedures |
| Post-incident or major architecture change | Targeted exercise | Verify remediation and new hypotheses |

This cadence is a reference, not a mandatory schedule. High-risk, rapidly changing, or compliance-bound services may need more frequent exercises. A stable service with a small blast radius may use a lighter schedule with appropriate evidence.

### 9.1. Events That Increase Exercise Need

- Changes to topology, regions, networks, or failover policies.
- Changes to database engines, backups, replication, or restore procedures.
- Changes to brokers, message semantics, or consumer ownership.
- Changes to retries, timeouts, circuit breakers, or rate limits on critical paths.
- Production incidents revealing an incorrect reliability assumption.
- Major shifts in traffic mix or capacity models.

### 9.2. Do Not Substitute Cadence for Risk Assessment

A monthly exercise does not guarantee a newly deployed critical change was tested. Conversely, running full-system exercises too frequently can increase operational risk and cause team fatigue. Combine periodic schedules with triggers driven by changes and incidents.

## 10. Escalating from Small Failures to Large Exercises

Results at lower tiers can indicate when scope needs to expand.

### 10.1. Escalation Conditions

Escalate from component to integration/system when:

- The failure depends on real protocols, connection pools, or runtimes.
- Interactions between two or more services need verification.
- Component tests use fakes that do not represent dependency semantics.
- Schema, message contract, or transaction boundary changes occur.
- Latency, throughput, goodput, or backlog must be measured under load.

Escalate to full-system when:

- Changes affect multiple failure domains or regions.
- Failover, recovery, backup/restore, or RTO/RPO need validation.
- Shared dependencies could propagate failures.
- Multi-team operational coordination must be verified.
- Past incidents show small checks did not cover the root cause.

### 10.2. When Not to Escalate

Do not escalate merely because a component test failed due to a bad assertion or broken runner environment. Verify the test harness first and reproduce the bug at the smallest scope. This cuts investigation time and avoids injecting unnecessary faults into large environments.

### 10.3. Linking Across Tiers

Every tier should reference the same hypothesis, operation semantics, and related identifiers. Store:

- Test case ID and scenario ID.
- Commit/build/version.
- Dependency and config versions.
- Environment and Run ID.
- Fault type, target, and intensity.
- SLI/SLO and assertions.
- Artifacts, logs, metrics, traces, and reconciliation results.

When a component check catches unbounded retries, a corresponding system exercise can verify whether retry amplification grows backlogs and impacts other services.

## 11. Example: Testing a Slow Dependency from Component to Full System

Suppose Order Service calls Inventory Service before confirming an order. The team wants to verify that a slow dependency does not exhaust connection pools and that independent features remain available.

### 11.1. Component Tier

Simulate Inventory Service responding slower than the deadline. Verify:

- Order Service stops waiting on time.
- Retries stay within limits.
- Circuit breaker opens per policy.
- Requests do not hold resources indefinitely.
- Timed-out operations do not create duplicate orders or side effects.

Results show local logic handles simulated conditions properly.

### 11.2. Integration Tier

Run real test instances of Order Service and Inventory Service over a network path similar to deployment. Inject controlled latency at a proxy or test endpoint. Verify real timeouts, connection reuse, serialization, trace propagation, and log correlation.

### 11.3. System Scenario Tier

Run a workload combining order creation, order history viewing, and product lookup. Slow down Inventory Service for a defined window. Monitor:

- Goodput of order creation and inventory-independent features.
- p95/p99 latency and timeout rate.
- Connection pools, workers, queues, and retry amplification.
- Order data, reservations, and downstream events.
- Recovery time after fault removal.

### 11.4. Full-System Exercise Tier

If Inventory Service is shared across regions or has a complex failover policy, run an approved-scope exercise to verify cross-region failover, routing, capacity, and operational procedures. Abort if blast radius exceeds the allowlist or out-of-scope features degrade.

### 11.5. Interpreting Results

If component tests pass but integration tests fail, focus on protocols, timeout semantics, or connection behavior. If integration passes but system tests fail, inspect workload, capacity, retry interactions, and dependency chains. If system tests pass but full-system exercises fail, review topology, control planes, failure domains, data replication, and operational coordination.

## 12. Tiered Evidence and Reporting

Do not use the same report format across all tiers without distinguishing scope. Every result must state clearly what was proven and which assumptions were not tested.

### 12.1. Component Check Record

- Test ID, component/version, and commit.
- Inputs, dependency fakes/stubs, and fault conditions.
- Timeouts, retry counts, and expected states.
- Assertions, results, and duration.
- Local logs or traces if needed.

### 12.2. Integration/System Record

- Scenario ID, Run ID, environment, and dependency versions.
- Dataset, workload, and baseline.
- Fault events, targets, and timeline.
- Goodput, latency, error rate, saturation, and queues.
- Transaction, consistency, and operation reconciliation results.
- Logs, metrics, traces, and artifact manifest.

### 12.3. Full-System Exercise Record

- Hypothesis, scope, approvers, and exercise lead.
- Dependency/failure-domain map and allowlist.
- Readiness gates, stop conditions, and rollback plan.
- Timeline of decisions and actions per team.
- Availability, SLI/SLO, goodput, RTO/RPO.
- Data recovery and end-to-end verification results.
- Deviations, incidents encountered, remediation owners, and deadlines.

### 12.4. Documenting Evidence Limits

A component test with mocks can prove retry logic, but not network latency or database semantics. Documenting simulation conditions and untested areas prevents readers from over-extrapolating from a passing result.

## 13. Tiered Test Portfolio Template

```yaml
reliability_test_portfolio:
  service: order-service
  checks:
    - id: RETRY-UNIT-001
      tier: component
      trigger: every_pull_request
      fault: dependency_timeout
      assertions:
        - deadline_respected
        - retry_limit_respected
        - no_duplicate_side_effect
      max_duration: 30s
    - id: ORDER-INV-CONTRACT-002
      tier: integration
      trigger: main_branch_and_release_candidate
      fault: inventory_slow_response
      assertions:
        - contract_compatible
        - trace_context_propagated
        - timeout_observed
      max_duration: 5m
    - id: CHECKOUT-SYSTEM-003
      tier: system
      trigger: release_candidate
      fault: inventory_latency_injection
      assertions:
        - goodput_within_target
        - unrelated_flow_remains_available
        - data_reconciled
      max_duration: 30m
    - id: REGION-RECOVERY-004
      tier: full_system
      trigger: scheduled_or_topology_change
      fault: controlled_region_failover
      assertions:
        - failover_completed
        - rto_within_target
        - rpo_within_target
        - end_to_end_consistency
      requires_exercise_lead: true
      requires_approval: true
```

IDs, triggers, and durations are illustrative only. In practice, select cadence, thresholds, and scope based on risk assessment, environment capability, and operational requirements. Do not use this configuration to inject faults automatically in production.

## 14. Common Mistakes

- **Running only component tests:** misses network, routing, capacity, and inter-service interactions.
- **Running only large exercises:** slow feedback, hard to isolate, and wastes resources on minor logic bugs.
- **Using mocks to assert real dependency behavior:** mocks do not fully reproduce protocols, transactions, or failure semantics.
- **Calling every integration test a system test:** blurs scope and evidence level.
- **Not defining a hypothesis:** exercises generate noise without answering a specific question.
- **Fixing cadence to a rigid calendar:** misses major changes or runs overly frequent exercises unnecessarily.
- **Not recording versions/configs:** results cannot be compared across runs.
- **Not linking test IDs and Run IDs:** hard to trace from CI failures to broader exercises.
- **Retrying flaky tests indefinitely:** masks regressions and erodes CI trust.
- **Skipping capacity and blast-radius checks:** exercises can cause unintended impact.
- **Omitting test limitations:** readers mistakenly assume a small check proved the entire system.
- **Closing an exercise once the fault is removed:** overlooks backlogs, data, and post-recovery functionality.

## 15. Completion Checklist

- [ ] Checks are categorized into component, integration, system, and full-system tiers.
- [ ] Each check has a clear hypothesis, scope, owner, and pass criteria.
- [ ] Component checks are fast, deterministic, isolated, and bounded by timeouts.
- [ ] Fakes/mocks are used only for fitting goals; real dependencies are tested when real semantics are required.
- [ ] Integration tests verify protocols, contracts, transactions, and version compatibility.
- [ ] System scenarios include workload, data, telemetry, and end-to-end reconciliation.
- [ ] Full-system exercises have approval, an exercise lead, allowlists, guardrails, and a kill switch.
- [ ] CI/CD runs the right tiers at the right triggers with appropriate quality gates.
- [ ] Both periodic cadence and change/incident-based triggers exist.
- [ ] Escalation criteria exist for moving from small checks to large exercises.
- [ ] Tier results are linked via test ID, scenario ID, commit, and Run ID.
- [ ] Reports clearly state evidence limits and untested areas.
- [ ] Post-exercise checks verify recovery, data, backlogs, and SLI/SLO.
- [ ] Remediations have owners, priorities, and tracking deadlines.

Fast component checks catch regressions early and pinpoint proximate causes; full-system exercises prove how components, dependencies, and operational procedures work together during an incident. A tiered reliability testing portfolio with risk-based quality gates and cadence gives teams fast CI feedback while still validating failover, recovery, and end-to-end behavior at the required scope.
