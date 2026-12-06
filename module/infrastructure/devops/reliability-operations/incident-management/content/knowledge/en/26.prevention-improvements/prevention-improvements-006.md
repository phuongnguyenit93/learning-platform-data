# Adding Regression Tests for Incident-Causing Conditions

> **Chapter:** Prevention and Improvements  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** An incident occurs when a payment provider responds slowly. The client automatically retries three times, opening a new request each time; multiple workers retry on the exact same schedule. Traffic spikes, provider quota drains even faster, and several transactions are processed while their responses time out. Operations reduces retries and restores the service. After the incident, the team adds a test confirming the API returns success when the provider responds normally. A few weeks later, the incident recurs when the provider slows down: a retry storm and `UNKNOWN` transactions reappear.

The new test only checked the happy path. It did not reproduce the conditions that caused the incident: timeout after the provider had already processed the operation, concurrent retries, missing jitter, exceeded deadlines, or repeated requests failing to preserve idempotency. To prevent recurrence, those conditions must be turned into repeatable regression tests with clear oracles.

**Regression testing for incident-causing conditions** means adding or updating tests to prove that the behaviors, invariants, and guardrails associated with an incident continue to hold as code, configuration, dependencies, or environments change. The goal is not merely to prove a patch runs; the goal is to lock down the conditions that made the system fail and the interaction paths that could bring the bug back.

In `DEVOPS_INCIDENT_MANAGEMENT`, postmortems and incident records supply the evidence used to choose conditions to test. Engineers translate that evidence into tests at the appropriate layer, integrate them into the pipeline, monitor stability, and maintain the tests alongside the service. A test is valuable when it fails before the fix, passes after the fix, catches meaningful regressions, and does not depend randomly on uncontrolled timing or data.

**Learning outcomes:** After this lesson, learners can:

1. Distinguish regression tests for incident-causing conditions from happy-path-only tests.
2. Extract triggers, contributing conditions, failure modes, and recovery gaps from an incident.
3. Convert incident-causing conditions into invariants, assertions, and test oracles.
4. Select the right unit, component, contract, integration, end-to-end, or resilience test.
5. Design negative, boundary, concurrency, timeout, retry, failover, and data-integrity tests.
6. Create reproducible fixtures and fault injection.
7. Control clocks, randomness, scheduling, networking, and dependencies in tests.
8. Avoid flaky tests, false positives, and tests tightly coupled to implementation details.
9. Place tests at the right CI/CD stages and define release-blocking conditions.
10. Protect data, secrets, and production when running tests.
11. Manage ownership, test debt, coverage, and regression-detection effectiveness.
12. Turn postmortem actions into tests, guardrails, and acceptance evidence.

## 1. Regression Tests Must Lock Down Failure Conditions

A valuable regression test must clearly state which condition previously broke the system and which behavior must always hold.

### 1.1. Happy-Path Tests Are Not Enough

Example of an existing test:

- Send a payment request;
- Provider returns HTTP 200;
- API returns success;
- Test passes.

This test does not check:

- Provider processes the request, but the response is lost;
- Client times out and retries;
- Two workers submit the same logical operation;
- Provider returns 429 with `Retry-After`;
- Retries exceed the deadline;
- Provider status query is temporarily unavailable;
- Response callbacks arrive late or out of order.

If the incident stemmed from any of these conditions, a happy-path test will not prevent recurrence.

### 1.2. Tests Must Represent the Failure Mode

A regression test should specify:

- Trigger/condition: what condition occurred?
- Failure mode: how did the system react incorrectly?
- Expected invariant: what must always hold true?
- Test layer: which layer can observe that behavior?
- Oracle: which assertion determines pass/fail?
- Evidence: what output proves the test exercised the right condition?

### 1.3. Testing Is a Preventive Control

Tests do not replace monitoring, runbooks, capacity planning, or safe deployment. They add a preventive control layer so future changes cannot silently break verified behavior.

## 2. Start from the Incident Record and Postmortem

Do not write tests from a broad conclusion such as "the provider is unstable" or "the system needs better retries." Extract specific conditions from the timeline, evidence, and decision log.

### 2.1. Facts to Extract

- Timestamp and trigger conditions;
- Service, component, version, config, and environment;
- Redacted request/trace/event references;
- Sequence of steps and states;
- Metrics, logs, traces, and business outcomes;
- Dependency behavior;
- Retry/concurrency/timeout/capacity settings;
- Changes immediately preceding the incident;
- Conditions that made mitigation succeed;
- Missing checks or checks that failed to catch the defect.

### 2.2. Distinguishing Triggers from Contributing Conditions

Example:

| Layer | Example |
| --- | --- |
| Trigger | Provider response latency exceeds client timeout |
| Failure mode | Client treats timeout as a final failure |
| Amplifier | Concurrent retries increase request volume |
| Latent condition | Missing shared retry budget and jitter |
| Data risk | Provider may have processed the request before timeout |
| Detection gap | Alerts track only HTTP errors, not logical operation outcomes |
| Recovery gap | No clear status reconciliation path |

Regression tests may need to cover multiple layers. Testing only the initial trigger can miss the amplifier or the data risk.

### 2.3. Keep Facts Separate from Hypotheses

If the postmortem has not confirmed a contributing factor, record it as a hypothesis and design checks to verify it. Do not turn speculation into fixed test requirements.

## 3. Turning an Incident into Testable Invariants

An invariant is a condition that must always hold regardless of request ordering, dependency state, or how the system is deployed.

### 3.1. Example Invariants

- One logical payment operation must not create multiple charges solely due to client retries.
- A request must not retry past its configured deadline or retry budget.
- A 429 with `Retry-After` must be handled per policy and must not trigger a retry storm.
- An `UNKNOWN` operation must not be automatically resubmitted as a new operation.
- Queue messages must not be lost or processed multiple times outside defined semantics.
- Failover must not create two active writers simultaneously.
- A service must not report healthy when critical telemetry is stale.
- A revoked credential must not continue to be accepted.

### 3.2. From Invariant to Assertion

| Invariant | Testable Assertion |
| --- | --- |
| Idempotency | Same idempotency key and logical operation create only one business effect |
| Retry budget | Total attempts do not exceed the per-operation/deadline limit |
| Retry-After | Next request is not sent before the allowed time |
| UNKNOWN safety | No new retry is issued prior to status reconciliation |
| Queue delivery | Message is acked after durable side effect; redelivery creates no duplicate effect |
| Single writer | At any point in time, only one writer is permitted to commit |
| Recovery telemetry | Missing-data state is marked `UNKNOWN`, not healthy |
| Access revocation | Revoked token/credential cannot perform protected actions |

### 3.3. Assertions Must Measure Outcomes

Avoid asserting only that an internal function was called a certain number of times when the invariant actually concerns a business effect. Internal details can also be checked when needed, but the primary oracle should reflect the protected behavior.

## 4. Write the Test Oracle Before Selecting Tools

A test oracle is the criterion that determines whether an outcome is right or wrong. If the oracle is vague, the test can pass while the system remains broken.

### 4.1. What an Oracle Needs

- Input and initial state;
- Injected fault/condition;
- Expected observable behavior;
- Invariants that must not be violated;
- Test timeout/deadline;
- Cleanup/rollback;
- Required evidence.

### 4.2. Example Oracle for Timeout After Provider Processing

**Setup:** The provider simulator records the operation as processed, but drops the response on the way back to the client.

**Action:** The client waits until timeout and starts the recovery/status lookup flow.

**Expected:**

- The client does not generate a new idempotency key;
- Status is verified using the same logical operation/reference;
- No additional business effect is created;
- The operation stays `UNKNOWN`/`PENDING` until a final state is obtained;
- The final result is persisted and reconcilable.

**Fail if:** A second charge occurs, the operation is marked failed without evidence, or a new retry is sent before reconciliation.

### 4.3. Do Not Use Arbitrary Sleeps as Oracles

Use fake clocks, controlled schedulers, or explicit synchronization. Tests relying on long sleeps are slow and flaky, yet still fail to prove exact ordering or timing.

## 5. Choosing the Right Test Layer

Place tests at the lowest layer capable of reproducing the condition and observing the invariant; add higher layers when failures depend on interactions across components.

| Test Layer | Suitable for Checking | Example |
| --- | --- | --- |
| Unit | Algorithms, boundaries, state transitions | Retry delay, backoff, idempotency state machine |
| Component | Single service with simulated dependencies | Timeout, circuit breaker, queue consumer |
| Contract | Request/response/event agreement between two parties | `Retry-After`, schema, status mapping |
| Integration | Multiple real or near-real components | DB transaction + outbox + consumer |
| End-to-end | User journey across the system | Payment authorize through ledger/callback |
| Resilience/chaos | Fault behavior and recovery | Latency injection, packet loss, node failure |
| Operational validation | Alerts, dashboards, runbooks, and recovery gates | Stale telemetry, failover alert, rollback |

### 5.1. Unit Tests

Use when the fault lies in isolatable logic: computing retry delays, classifying retriable errors, state transitions, or quota accounting.

### 5.2. Component/Contract Tests

Use when the service must honor dependency behavior: timeouts, 429, `Retry-After`, duplicate responses, schema changes, or callback ordering.

### 5.3. Integration Tests

Use when invariants depend on transactions, queues, caches, databases, locks, outboxes, or multiple workers.

### 5.4. End-to-End Tests

Select a few representative journeys to confirm user outcomes and business state. Do not turn the entire test suite into E2E tests, as they are slow, hard to isolate, and prone to flakiness.

### 5.5. Resilience Tests

Use controlled fault injection to verify timeouts, partial failures, failovers, resource exhaustion, and recovery behavior. Define blast radius and stop conditions before running.

## 6. Scoping Tests from the Failure Chain

An incident can cross multiple boundaries. Tests must cover the exact boundaries where invariants can break.

~~~mermaid
flowchart LR
    A["Client request"] --> B["API / adapter"]
    B --> C["Retry and timeout policy"]
    C --> D["Network / dependency"]
    D --> E["Provider side effect"]
    E --> F["Response / callback"]
    F --> G["Ledger / business state"]
    G --> H["User-visible outcome"]
    I["Regression tests"] -.-> B
    I -.-> C
    I -.-> E
    I -.-> F
    I -.-> G
    I -.-> H
~~~

### 6.1. One Test May Not Be Enough

A unit test verifying retry delay can pass while an integration test still reveals two workers retrying the same operation concurrently. Choose tests along the failure chain rather than solely by which module owns the code.

### 6.2. Avoid Redundant Tests That Do Not Increase Confidence

Many identical tests at the same layer slow down the suite without expanding failure-mode coverage. State clearly which invariant each test protects and why that layer is necessary.

## 7. Negative, Boundary, and Equivalence Cases

Incidents frequently occur at boundary conditions or when the system receives unexpected inputs.

### 7.1. Boundary Cases

- Timeout right before/after the deadline;
- Retry budget equal to 0, 1, and at the limit;
- Quota just within and just over the limit;
- Queue at full capacity;
- Token expiring mid-request;
- Replication lag near the recovery threshold;
- Payload at maximum size;
- Clock skew near the accepted threshold.

### 7.2. Negative Cases

- Missing idempotency key;
- Invalid idempotency key;
- Provider returns a schema-invalid response;
- Callback has an invalid signature;
- Duplicate event;
- Request routed to the wrong region/account;
- Permission revoked mid-workflow;
- Dependency returns a non-retriable error.

### 7.3. Equivalence Classes

Partition inputs into behaviorally equivalent groups: retriable/non-retriable, transient/permanent, authenticated/unauthenticated, fresh/stale, unique/duplicate. Choose representatives for each class instead of testing only one convenient input.

## 8. Testing Timeouts, Retries, and Retry Storms

Timeouts and retries interact closely, so tests must examine client, service, and dependency together.

### 8.1. Conditions to Verify

- Connect timeout, read timeout, and overall deadline;
- Retryable status/error classification;
- Maximum attempts;
- Exponential backoff and jitter;
- `Retry-After`;
- Per-operation and shared retry budgets;
- Cancellation when the caller's deadline expires;
- No retries on non-idempotent actions without protection mechanisms;
- Circuit breaker open/half-open/closed transitions.

### 8.2. Testing Retry Budgets

Have the dependency time out continuously. Verify total attempts are capped, no retries occur after the deadline, and request volume does not multiply across retry layers.

### 8.3. Testing Jitter

Initialize multiple clients with controlled seeds. Verify retry timestamps are spread across the policy interval rather than firing simultaneously at one instant.

### 8.4. Testing Retry-After

Simulate 429 with `Retry-After` as a delta or HTTP date. Verify the client does not send earlier than permitted while still respecting the overall deadline.

### 8.5. Testing Multi-Layer Retry Amplification

If the gateway, adapter, and SDK all retry, total attempts can multiply. Test at the component/integration layer to verify only one layer owns retries or the total budget is explicitly coordinated.

## 9. Testing Idempotency and UNKNOWN Operations

A timeout does not prove the provider never executed the side effect. Tests must simulate cases where the provider committed but the response never reached the caller.

### 9.1. Cases to Include

- Same key, same payload, repeated submission;
- Same key, different payload;
- Expired key;
- Two concurrent requests with the same key;
- Provider commits then response times out;
- Status query returns `UNKNOWN`;
- Callback arrives before status response;
- Duplicate or out-of-order callbacks;
- Reconciliation completes after the retry window.

### 9.2. Invariants

- One logical operation creates only one business effect;
- Same key with different payload must be rejected or handled per contract;
- `UNKNOWN` is not converted to `FAILED` solely due to timeout;
- Retries do not create a new operation;
- Duplicate callbacks do not create duplicate side effects;
- Reconciliation records the final state with an audit trail.

### 9.3. Testing Concurrency

Run multiple requests with the same idempotency key in parallel and synchronize them using a barrier. Verify only one execution produces the side effect; other requests receive the same result or an in-progress status per contract.

## 10. Testing Callbacks, Event Ordering, and Queues

Incidents can arise when events arrive late, duplicated, out of order, or when a consumer crashes between side effect and acknowledgement.

### 10.1. Test Cases

- Duplicate delivery;
- Out-of-order callback;
- Delayed callback;
- Invalid signature;
- Consumer crash before commit;
- Consumer crash after commit but before ack;
- Poison message;
- DLQ redrive;
- Expired message;
- Partition rebalance;
- Visibility timeout or lease expiry.

### 10.2. Invariants

- Consumers process idempotently;
- Ack occurs only after the side effect is durable;
- Stale events do not overwrite newer state;
- Messages are not lost during retry/redelivery;
- DLQs have an owner and replay policy;
- Ordering guarantees are preserved on the right key/partition.

### 10.3. Testing Queue Drain

Create a backlog with multiple message types: valid, expired, duplicate, and poison. Verify drain rate is bounded, does not exceed downstream capacity, respects expiry, and does not generate additional errors.

## 11. Testing Concurrency, Race Conditions, and Locking

Race conditions are often hard to reproduce with sequential tests.

### 11.1. Use Explicit Synchronization

Use barriers, latches, controlled schedulers, or test hooks to force two executions into the contended region simultaneously. Avoid relying on sleeps hoping a race will happen.

### 11.2. Scenarios

- Two workers claiming the same job;
- Two requests updating inventory concurrently;
- Lock lease expiring while a worker is still processing;
- Leader failover while a transaction is committing;
- Duplicate events reaching two consumers;
- Cache invalidation running concurrently with reads/writes.

### 11.3. Invariants

- Business invariants are never violated (e.g., inventory never goes negative);
- One lease never permits two valid owners to commit simultaneously;
- Conflicting transactions are retried in a controlled way;
- State transitions never regress to an older version;
- Lock timeouts do not cause unprotected duplicate execution.

## 12. Testing Failover, Recovery, and Split Brain

Failover is not just shifting traffic successfully. It must protect consistency, ownership, and failback capability.

### 12.1. Scenarios

- Primary loses connectivity;
- Secondary has replication lag;
- Failover occurs while requests are in-flight;
- Two nodes both believe they are leader;
- DNS/connection caches retain the old endpoint;
- Clients reconnect simultaneously;
- Failback when the old primary returns.

### 12.2. Invariants

- Single-writer or fencing tokens are enforced;
- No acknowledged writes are lost per the durability contract;
- Clients discover the current endpoint/leader;
- In-flight operations have a defined state or reconciliation path;
- Failback does not overwrite newer data;
- Recovery does not cause a connection/retry storm.

### 12.3. Testing Fencing

Simulate an old leader continuing to operate after its lease expires. Verify writes from the old leader are rejected by a fencing token or equivalent mechanism.

## 13. Testing Capacity, Rate Limits, and Load Shedding

Incidents can occur when traffic rises, quotas drop, or a slow dependency holds resources longer.

### 13.1. Tests to Include

- Traffic burst;
- Sustained load;
- Hot tenant/partition;
- Low downstream quota;
- Connection pool exhaustion;
- Thread/worker saturation;
- Queue growth;
- Load shedding;
- Admission control;
- Recovery ramp after dependency recovery.

### 13.2. Invariants

- Resource usage is bounded;
- One tenant cannot exhaust all capacity when an isolation policy exists;
- Load shedding prioritizes the right classes/operations;
- Backpressure propagates in a controlled manner;
- Recovery ramp does not exceed downstream headroom;
- Latency and queue age have guardrails.

### 13.3. Do Not Measure Peak Throughput Alone

Measure tail latency, error rate, queue age, fairness, resource saturation, and business completion. High throughput that creates duplicates or drops messages is not a good outcome.

## 14. Testing Data Integrity and Schema Evolution

Incidents can corrupt data even when APIs return success.

### 14.1. Conditions to Check

- Transaction commit/rollback;
- Dual-write and outbox consistency;
- Duplicate records;
- Partial writes;
- Schema backward/forward compatibility;
- Interrupted/resumed migrations;
- Replay/reconciliation;
- Read replica lag;
- Event ordering;
- Precision/rounding/timezones.

### 14.2. Invariants

- Ledger balances follow business rules;
- Every logical operation has a valid final state;
- Outbox events are not lost when transactions commit;
- Consumer replay creates no duplicate business effects;
- Old/new schemas remain compatible during rollout windows;
- Migrations can resume or roll back as planned.

### 14.3. Testing Interrupted Migrations

Stop the migration at safe checkpoints, restart it, and verify the migration is idempotent, no data is lost, and application versions remain compatible.

## 15. Testing Security and Access Regressions

Incident fixes can accidentally open permissions or weaken controls to restore service quickly.

### 15.1. Test Cases

- Revoked credentials;
- Expired tokens;
- Wrong tenant/account;
- Invalid signatures;
- Replayed requests;
- Privilege escalation;
- Secret rotation overlap;
- Emergency access expiry;
- Missing audit events.

### 15.2. Invariants

- Least privilege is preserved;
- Revoked credentials are rejected;
- Tenant isolation is intact;
- Emergency access has expiry and audit trails;
- Redaction does not leak secrets/PII;
- Recovery bypasses do not become permanent bypasses.

## 16. Testing Monitoring and Alerting for Incident Conditions

If an incident went undetected due to missing metrics or alerts, regression tests must also cover the observability pipeline.

### 16.1. Testing Alert Logic

- Metric thresholds and durations;
- Minimum sample/denominator;
- Cohort/region segmentation;
- Missing/stale telemetry;
- Alert deduplication/grouping;
- Recovery/clear conditions;
- Notification routing and escalation.

### 16.2. Testing Stale Telemetry

Stop updating metrics in the test environment. Verify dashboards/alerts represent `UNKNOWN` or telemetry unavailable rather than flipping to zero errors/healthy.

### 16.3. Testing Alerts End-to-End

Emit a test signal through the pipeline to verify the alert fires, routes to the right owner, includes necessary context, and has a valid runbook link. Do not send test pages to production on-call without approval.

## 17. Fixtures, Test Data, and Reproducible Environments

Regression tests must reproduce conditions without depending on real production data.

### 17.1. Required Fixture Elements

- Explicit initial state;
- Versioned inputs;
- Simulated dependency behavior;
- Clock/timezone;
- Random seed if randomness is used;
- Concurrency schedule;
- Expected output;
- Cleanup;
- Evidence references.

### 17.2. Test Data

- Use synthetic or sanitized data;
- Never commit PII, payment data, or secrets to repositories;
- Generate data via reproducible factories;
- Clean up fixtures after tests;
- Separate test tenants/accounts from production;
- Control artifact retention and access permissions.

### 17.3. Contract Simulators

The provider simulator should support all needed test states: success, timeout-before-commit, commit-then-drop-response, 429, 5xx, delayed callback, duplicate callback, malformed response, and status `UNKNOWN`. Simulators must reflect real contracts, not just mock one convenient response.

## 18. Controlling Time, Randomness, and Scheduling

Many regression tests flake because of timing dependencies.

### 18.1. Fake Clocks

Inject clock abstractions to test expiry, deadlines, token TTLs, `Retry-After`, and backoff. Tests can advance time deterministically instead of waiting in real time.

### 18.2. Seeded Randomness

Use fixed seeds to reproduce jitter or randomized tests. Additional seeds can run in nightly/property tests to increase defect discovery.

### 18.3. Controlled Scheduling

Use barriers/latches to reproduce races and event orderings. Record the schedule when a test fails so it can be replayed.

### 18.4. Avoid Unnecessary Wall-Clock Dependencies

When checking timestamps, use a mocked clock and explicit timezone. Avoid assuming CI runner wall-clock speed or test execution order.

## 19. Safe Fault Injection

Fault injection verifies how the system behaves when dependencies break, but it requires containment.

### 19.1. Fault Types

- Latency/delay;
- Timeout;
- Connection reset;
- Packet loss;
- DNS failure;
- HTTP 429/5xx;
- Partial response;
- Duplicate/out-of-order events;
- Process crash;
- Disk/CPU/memory pressure;
- Clock skew.

### 19.2. Guardrails

- Run only in approved environments and scopes;
- Use dedicated test accounts/tenants;
- Bound blast radius and duration;
- Have a kill switch;
- Have stop conditions;
- Have human supervision;
- Never use real production customer data;
- Never create real payment/booking side effects;
- Have a cleanup and recovery plan.

### 19.3. Production Game Days

Execute only under approved game-day/chaos procedures with communication, rollback, and abort criteria. Do not turn a regression test into unplanned production fault injection.

## 20. Flaky Tests and False Confidence

An unstable test erodes trust in CI and trains teams to rerun until it passes.

### 20.1. Common Causes

- Fixed sleeps;
- Shared mutable test data;
- Order-dependent tests;
- Unsynchronized races;
- Unstable external dependencies;
- Clock/timezone differences;
- Resource contention on CI;
- Incomplete cleanup;
- Unseeded randomness.

### 20.2. How to Handle Them

1. Collect failure artifacts;
2. Determine whether the test is nondeterministic or uncovered a product bug;
3. Reproduce with a fixed seed/schedule/input;
4. Fix the root cause rather than merely increasing timeouts;
5. Isolate external dependencies or use contract simulators;
6. Quarantine only with an owner and deadline;
7. Never disable critical tests indefinitely.

### 20.3. Distinguishing Flakiness from Intermittent Product Bugs

If a test fails under a rare but valid interleaving, it may be a product bug. Never label a test flaky before investigating. Save schedules, logs, and state snapshots for analysis.

## 21. Placing Regression Tests in CI/CD

Not every test runs on every commit. Select layers and cadences based on cost, reliability, and risk.

| Stage | Appropriate Tests | Decision |
| --- | --- | --- |
| Pre-commit/local | Unit, fast component | Fast feedback |
| Pull request | Unit, component, contract, focused integration | Block merge if critical invariants fail |
| Build pipeline | Integration, migration, API compatibility | Block non-compliant artifacts |
| Pre-deploy | Smoke, deployment config, readiness | Block rollout if preconditions fail |
| Canary/staged rollout | SLI, synthetic, data integrity, guardrails | Pause/roll back per policy |
| Post-deploy | Critical journeys, alert routing, recovery checks | Verify production release |
| Nightly/periodic | Resilience, concurrency, broad E2E, property tests | Open action on regression |

### 21.1. Critical Regression Tests Should Run Early

Tests protecting idempotency, data integrity, or authorization should run at appropriate PR/build stages so defects do not advance into rollout.

### 21.2. Canaries Do Not Replace Tests

Canaries observe production behavior at small scope. They do not replace unit/contract/integration tests, especially for rare conditions like duplicate callbacks or split brain.

### 21.3. Release Gates Need Owners

Define which tests are blocking, who has override authority, what evidence must be saved, and how to handle test infrastructure failures. Overrides require rationale, expiry, and audit.

## 22. Prioritizing Tests by Risk

Every permutation cannot be tested. Prioritize by impact and recurrence likelihood.

### 22.1. Prioritization Criteria

- Incident severity/customer impact;
- Data loss/duplication/security risk;
- Condition frequency;
- Blast radius;
- Test detectability;
- Test cost and stability;
- Rate of change in the component;
- Whether other workarounds/guardrails exist.

### 22.2. Illustrative Priority Matrix

| Level | Condition | Test Expectation |
| --- | --- | --- |
| Critical | Data corruption, duplicate charges, privilege escalation, split brain | Blocking regression test at the appropriate layer |
| High | Retry storms, failover failures, queue loss, tenant isolation | Blocking or release-gated test |
| Medium | Degraded performance, stale dashboards, delayed callbacks | CI/periodic test and alert validation |
| Low | Formatting, non-critical display issues | Test aligned with component/UI impact |

Actual priority levels must follow the organization's risk policy.

## 23. From Postmortem to Regression Test

~~~mermaid
flowchart TD
    A["Incident / postmortem evidence"] --> B["Identify failure condition and invariant"]
    B --> C["Choose observable test oracle"]
    C --> D["Select test layer and fixture"]
    D --> E["Reproduce failure before fix"]
    E --> F["Implement fix and regression test"]
    F --> G["Run focused and full relevant suites"]
    G --> H{"Test stable and detects regression?"}
    H -->|"No"| D
    H -->|"Yes"| I["Add CI gate, owner and documentation"]
    I --> J["Monitor production and review test effectiveness"]
~~~

### 23.1. Step 1 — Write Down the Incident-Causing Condition

Describe the trigger, initial state, sequence, dependency behavior, and failure outcome. Use shareable evidence; redact sensitive data.

### 23.2. Step 2 — Write the Invariant

Translate "must not happen again" into something testable, such as "the same logical operation creates at most one charge."

### 23.3. Step 3 — Choose the Layer and Oracle

Select the lowest layer that faithfully reproduces the failure mode. If the invariant spans multiple services, add representative integration or E2E tests.

### 23.4. Step 4 — Prove the Test Catches the Bug

Run the test against the old code/config or fault setup to confirm it fails for the right reason. After the fix, the test passes. A test that passes both before and after does not prove regression protection.

### 23.5. Step 5 — Integrate and Maintain

Place the test in the appropriate pipeline, assign an owner, store evidence, link the incident/postmortem, and define when it should be reviewed.

## 24. Regression Test Specification Template

~~~text
REGRESSION TEST ID:
<stable-id>

INCIDENT / POSTMORTEM:
<incident reference>

SERVICE / COMPONENT / VERSION:
<scope>

FAILURE CONDITION:
<trigger, initial state, sequence, dependency behavior>

FAILURE MODE:
<observable incorrect behavior>

INVARIANT:
<behavior that must always hold>

TEST LAYER:
<unit / component / contract / integration / E2E / resilience>

FIXTURE:
<data, dependency simulator, clock, seed, schedule>

ACTION:
<steps to reproduce>

ORACLE / ASSERTIONS:
<expected outcome, limits, side effects that must not occur>

NEGATIVE / BOUNDARY CASES:
<cases>

EVIDENCE:
<logs/metrics/state snapshots, sanitized>

CI STAGE:
<where it runs and blocking policy>

OWNER:
<role/team>

LAST VERIFIED:
<date/build/environment>

REVIEW TRIGGER:
<architecture/config/contract change>
~~~

## 25. BDD Example for Timeout After Provider Commit

~~~gherkin
Feature: Preserve one business effect when a provider response is lost

  Scenario: Provider commits but client times out
    Given a logical payment operation with idempotency key K
    And the provider records the operation successfully
    And the provider response is dropped before reaching the client
    When the client deadline expires
    And the recovery flow checks the operation using the same reference
    Then no new logical payment operation is created
    And no second charge is recorded
    And the operation remains pending or unknown until its final state is verified
    And the final provider state is reconciled to the internal ledger
~~~

BDD describes behavior; test runners and simulators must implement the real contract faithfully.

## 26. YAML Example for a Regression Test Catalog

~~~yaml
regression_test:
  id: REG-PAY-UNKNOWN-001
  title: Provider commit followed by response timeout
  incident_reference: "<sanitized-incident-id>"
  service: payment-adapter
  component: authorization
  risk: critical
  failure_condition:
    trigger: provider-response-timeout
    provider_side_effect: committed
    client_observation: timeout
    retry_behavior: recovery-status-query
  invariant:
    - one-business-effect-per-logical-operation
    - same-idempotency-key-on-retry
    - unknown-state-is-not-final-failure
  test:
    layer: integration
    fixture: provider-simulator-commit-then-drop
    clock: fake
    concurrency: controlled
    assertions:
      - no-second-charge
      - no-new-logical-operation
      - final-state-reconciled
  pipeline:
    stage: pull-request
    blocking: true
  ownership:
    team: payments
    reviewer: service-owner
  evidence:
    artifacts:
      - sanitized-state-transition-log
      - ledger-assertion
~~~

These fields are design examples; follow the actual repository's schema and naming conventions.

## 27. Case Study A — Retry Storm Caused by Timeouts and Missing Jitter

### 27.1. Incident Condition

Provider latency exceeded the read timeout. Many clients retried on the exact same fixed backoff; gateway and adapter retried together, causing attempts to spike sharply.

### 27.2. Regression Tests

- Unit: exponential backoff and jitter stay within policy bounds;
- Unit: non-retriable statuses are never retried;
- Component: expired deadlines cancel requests;
- Contract: `429`/`Retry-After` is respected;
- Integration: retry budgets are shared across layers;
- Load/resilience: traffic bursts do not cause unbounded attempt growth.

### 27.3. Oracle

- Attempts stay within budget;
- No retry starts after the deadline;
- Request times are dispersed;
- Circuit breakers and load shedding maintain guardrails;
- Logical completion is not confused with attempt success.

## 28. Case Study B — Duplicate Payment Caused by UNKNOWN

### 28.1. Incident Condition

The provider charged the customer, but the response timed out. The client generated a new idempotency key when the user retried; the system recorded two charges for the same logical purchase.

### 28.2. Regression Tests

- Provider commits then drops response;
- Two concurrent requests with the same key;
- Retry with the same key but different payload;
- Callback arrives before status query;
- Status query temporarily returns `UNKNOWN`;
- Reconciliation after the waiting period.

### 28.3. Oracle

One logical purchase has only one charge; `UNKNOWN` persists until the final state is verified; retries never create a new operation.

## 29. Case Study C — Queue Consumer Acks Before Commit

### 29.1. Incident Condition

The consumer acked the message before the transaction committed. A process crash caused the message to disappear from the queue without saving the business side effect.

### 29.2. Regression Tests

- Crash before commit;
- Crash after commit before ack;
- Redelivery;
- Duplicate events;
- DLQ redrive.

### 29.3. Oracle

Messages are acked only after durable side effects; redelivery creates no duplicate effects; poison messages have a route and owner.

## 30. Case Study D — Failover Creates Two Writers

### 30.1. Incident Condition

A network partition left the old primary accepting writes while the secondary was promoted. Both nodes accepted commits concurrently.

### 30.2. Regression Tests

- Old leader continues writing after lease expiry;
- Stale fencing token is rejected;
- Client reconnects during failover;
- Failback when the old primary returns;
- Replication lag exceeds gate.

### 30.3. Oracle

Only one valid writer can commit; acknowledged writes are protected per the durability contract; failback never overwrites newer data.

## 31. Case Study E — Alert Reports Healthy While Telemetry Is Stale

### 31.1. Incident Condition

The metric pipeline stopped updating, yet the dashboard retained the last value. Alert evaluation treated the absence of new errors as healthy.

### 31.2. Regression Tests

- Stop ingesting metrics;
- Send old timestamps;
- Drop one partition/cohort;
- Clock skew;
- Recovery after the pipeline returns.

### 31.3. Oracle

Telemetry past the freshness threshold is marked stale/`UNKNOWN`; the dashboard does not report healthy; alerts route to the observability owner.

## 32. Case Study F — Credential Rotation Disrupts a Dependency

### 32.1. Incident Condition

The old credential was revoked before all workloads received the new credential. A subset of instances repeatedly hit 401 and retried, driving up load.

### 32.2. Regression Tests

- Rotation overlap;
- New credential not yet propagated;
- Old credential already revoked;
- Cache refresh;
- Partial fleet restart;
- Rollback/expiry behavior.

### 32.3. Oracle

No workload continues using a revoked credential after the grace period; auth errors are not retried infinitely; rotation is verifiable and auditable.

## 33. Test Ownership and Test Debt

Regression tests are an asset that requires ongoing management.

### 33.1. Every Test Needs an Owner

Record the team/individual responsible for maintaining fixtures, updating contracts, investigating flaky failures, and reviewing when the service changes.

### 33.2. Review on Changes

- Architecture/dependency changes;
- API/schema/SDK versions;
- Retry/timeout/quota configurations;
- Data models/migrations;
- Security/access policies;
- SLO/alert/recovery gates;
- Test frameworks/simulators.

### 33.3. Test Debt

Track disabled/quarantined tests, flaky tests, overly slow tests, stale fixtures, contract drift, and tests that no longer protect invariants. Every quarantine requires an owner, rationale, expiry/review date, and risk acceptance.

## 34. Measuring Regression Testing Effectiveness

Do not merely count tests.

### 34.1. Useful Metrics

- Incident-causing conditions mapped to tests;
- Critical invariants covered at the right layer;
- Regression escape rate;
- Defect detection stage;
- Flaky rate and rerun rate;
- Mean time to diagnose test failures;
- Test suite duration;
- Quarantined/disabled test age;
- Test maintenance lead time;
- Post-incident actions completed and retested.

### 34.2. Mutation Testing

Deliberately introduce small logic faults (such as removing an idempotency check or retry cap) in a test environment to verify whether the tests catch them. Mutation testing assesses whether tests are sensitive to the target defects.

### 34.3. Coverage Alone Is Insufficient Evidence

High line/branch coverage does not prove the failure condition was reproduced. Prioritize condition coverage, invariant coverage, and sensitivity to relevant mutations.

## 35. Data Safety and Permissions in the Regression Suite

- Do not use production secrets in CI;
- Do not commit raw incident logs containing PII/payment data;
- Sanitize fixtures and test artifacts;
- Use dedicated test accounts/tenants;
- Restrict permissions on test service accounts;
- Do not call real providers that could create charges/bookings;
- Keep mocks/simulators contract-checked and up to date;
- Store artifacts per retention policy;
- Never allow tests to send traffic or pages to real customers or production on-call.

If production verification is necessary, use designed, approved synthetic transactions with bounded side effects and cleanup/reconciliation mechanisms.

## 36. Exercise: Turning a Postmortem into Regression Tests

### 36.1. Objectives

Learners can:

1. Read an incident timeline and identify failure conditions;
2. Separate trigger, amplifier, latent condition, and detection gap;
3. Write invariants;
4. Select test oracles and layers;
5. Create reproducible fixtures;
6. Prove the test fails before the fix and passes after the fix;
7. Place the test in a CI gate;
8. Assign an owner and review trigger.

### 36.2. 45-Minute Tabletop Scenario

| Time | Inject | Expectation |
| --- | --- | --- |
| 00:00 | Provider times out after processing the request | Identify `UNKNOWN`/idempotency risk |
| 00:05 | Client and adapter both retry | Identify retry amplification |
| 00:10 | Duplicate and delayed callbacks | Write event/idempotency invariants |
| 00:15 | Existing test checks only HTTP 200 | Point out the coverage gap |
| 00:20 | CI test is flaky due to sleep | Propose fake clock/synchronization |
| 00:25 | Regression test passes both before and after fix | Inspect oracle and failure reproduction |
| 00:30 | Fault injection proposed for production | Establish containment/approval/abort criteria |
| 00:35 | Critical test quarantined for a long time | Assign owner/expiry/risk acceptance |
| 00:40 | Upcoming release | Select gates and required evidence |

### 36.3. PASS Criteria

- Tests trace directly to incident evidence;
- Invariants are testable;
- Oracles observe real outcomes;
- Layers match the failure chain;
- Fixtures are deterministic;
- Tests fail before the fix and pass after the fix;
- CI placement and blocking policy are clear;
- Owner, evidence, and review triggers are complete.

## 37. Acceptance Checklist for Incident-Condition Regression Tests

- [ ] Incident/postmortem reference and specific failure condition are present.
- [ ] Trigger, failure mode, amplifiers, latent conditions, and detection gaps are distinguished.
- [ ] The test protects an invariant or observable behavior.
- [ ] The oracle clearly specifies expected outcomes and fail conditions.
- [ ] The test reproduces the pre-fix condition.
- [ ] The test fails before the fix and passes after the fix for the right reasons.
- [ ] The test layer fits the failure chain and maintenance cost.
- [ ] Negative, boundary, and concurrency cases are included where relevant.
- [ ] Timeouts, retries, deadlines, budgets, jitter, and `Retry-After` are tested.
- [ ] Idempotency, `UNKNOWN`, and partial side effects are tested.
- [ ] Callback duplicates/ordering and queue ack/redelivery/DLQ are tested.
- [ ] Failover, fencing, split brain, and failback are tested where relevant.
- [ ] Capacity, quotas, load shedding, and recovery ramps have guardrails.
- [ ] Data integrity, migrations, replay, and reconciliation are tested.
- [ ] Security, access revocation, and tenant isolation are protected.
- [ ] Monitoring freshness, missing data, and alert routing are tested.
- [ ] Fixtures, clocks, randomness, and scheduling are reproducible.
- [ ] Fault injection has scope, approval, kill switch, and stop conditions.
- [ ] Tests do not use unauthorized secrets, PII, or production side effects.
- [ ] Flaky tests have owners, evidence, and remediation deadlines.
- [ ] CI stages, blocking policies, and override audits are explicit.
- [ ] Owners, review triggers, and last-verified evidence exist.
- [ ] Metrics measure regression-detection capability, not just test count or line coverage.
- [ ] Postmortem actions have corresponding tests/guardrails and are retested.

**Takeaway:** Adding regression tests means turning the exact condition that broke the system into a testable invariant. Start from incident evidence, map the failure chain, write the oracle, pick the right layer, and reproduce the fault before the fix. Cover timeouts, retries, `UNKNOWN`, concurrency, queues, failover, data, security, and observability where applicable. Make tests deterministic, assign owners, place them in the right CI stage, and maintain them as the service evolves. A test only provides preventive value when it genuinely catches the defective behavior exposed by the incident.
