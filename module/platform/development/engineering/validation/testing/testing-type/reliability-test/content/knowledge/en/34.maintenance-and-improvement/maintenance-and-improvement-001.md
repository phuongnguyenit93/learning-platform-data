# Turning Real Incidents into Hypotheses and Regression Scenarios

*Chapter: Maintenance and Improvement*

In the VALIDATION_TESTING_TYPE_RELIABILITY_TEST module, reliability testing does not stop at injecting faults and observing the system. Every real-world incident must be turned into verifiable understanding, a hypothesis about the failure mechanism, and one or more regression scenarios stable enough to detect a recurrence of the defect. When done properly, an incident becomes an input for improving design, alerting, operations, and recovery capability.

An incident report typically contains many types of information: user-visible symptoms, anomalous metrics, logs, traces, deployment changes, mitigation actions, affected data, and initial assumptions. This information does not automatically establish a root cause. For example, rising latency coinciding with high CPU does not prove CPU is the cause; a timeout does not prove a transaction did not commit; restarting a service and seeing it work again does not prove a restart is the right remediation.

The team's task is to build a traceable chain:

**Incident and evidence → failure model → falsifiable hypothesis → controlled reproduction → regression scenario → pass/fail criteria → post-fix monitoring.**

This lesson guides you through walking that chain, choosing the appropriate test level, creating a minimal reproducer, injecting faults into the right window, verifying data invariants, and keeping regression scenarios useful across system changes.

## 1. Why Convert an Incident into a Regression Test?

A resolved incident can recur when:
- An old code path is invoked again.
- A dependency becomes slow or loses connectivity.
- Increased load exposes a race condition.
- A configuration or credential changes.
- A process restarts while requests/messages are in flight.
- Failover switches to a replica with unsynchronized data.
- A retry or replay produces duplicate side effects.
- A bug fix inadvertently breaks behavior on another path.

If the team only writes an incident report and deploys a hotfix, it can still repeat the same defect in a future release. A regression test captures the conditions that trigger the defect and the behavior that must be protected. It helps verify that the fix remains valid as code, dependencies, configuration, or load change.

### 1.1. Incident Reports and Regression Tests Answer Different Questions

| Artifact | Primary Question | Expected Outcome |
|---|---|---|
| Incident timeline | What happened and when? | Sequence of events with sources and timestamps |
| Impact assessment | Who or what data was affected? | Scope and severity of impact |
| Root-cause analysis | What mechanism explains the evidence? | Confirmed cause or open hypotheses |
| Corrective action | What needs to change? | Code, config, operational, or architectural changes assigned to an owner |
| Regression scenario | How do we detect if the defect returns? | Reproduction conditions and automated assertions |
| Monitoring/alert | How do we detect it in operations? | SLIs, signals, thresholds, and responses |
| DR/recovery exercise | How do we prove recovery? | RTO/RPO evidence and data reconciliation |

A regression test does not replace monitoring or runbooks. It verifies before release that a known failure mode is handled properly within the test scope. Monitoring detects issues in production; runbooks support restoration; DR exercises validate the end-to-end recovery chain.

### 1.2. The Goal Is Not to Recreate Every Detail of the Incident

An incident may span several hours and involve multiple teams and hundreds of signals. A regression test should retain the conditions necessary to trigger the failure mechanism and the key assertions required to prove the fix.

For example, if a defect is caused by a client retrying unboundedly when a dependency returns 503, the test does not need to recreate all production traffic. It can use a stub dependency that returns 503 on a deterministic schedule, send a group of requests with distinct IDs, and verify the retry budget, circuit breaker, deadline, and number of side effects.

Keeping tests small helps them run fast and reliably. If a failure only manifests at the integration level, under high load, or during real failover, testing at that level is still needed; complement it with simpler tests for rules verifiable at lower layers.

## 2. Gathering Evidence Before Writing a Hypothesis

### 2.1. Build an Incident Evidence Set

Gather artifacts directly related to the failure:

- Incident ID, start/end times, and detection milestones.
- Service, build, commit, config version, and feature flags.
- Topology, dependencies, and failure domains.
- SLIs/SLOs before, during, and after the incident.
- Metrics over the relevant time windows.
- Logs, traces, error codes, and correlation IDs.
- Request IDs, transaction IDs, message IDs, offsets, or business keys.
- Fault injections or operator actions, if any.
- Deployments, migrations, credential rotations, and config changes.
- Backups, snapshots, replication positions, and restore results.
- Queue depth, oldest message age, and consumer lag.
- Data reconciliation results and the list of transactions with unknown state.
- Runbooks executed, who executed them, and step-by-step outcomes.

There is no need to copy all logs or payloads into the report. Store queries/references, time ranges, filters, sampling rates, and artifact storage locations under proper access controls. Mask tokens, passwords, private keys, and unnecessary personal data.

### 2.2. Distinguish Observations, Inferences, and Assumptions

Each statement in the analysis should be tagged by certainty:

- **Observed:** directly demonstrated by logs, metrics, traces, databases, or events.
- **Inferred:** reasonably deduced from multiple pieces of evidence but not directly observed.
- **Assumed:** an assumption requiring verification.
- **Unknown:** insufficient data to draw a conclusion.

Example:

| Statement | Classification | Evidence or Action Needed |
|---|---|---|
| Error rate increased for 4 minutes | Observed | Time-series metric and denominator |
| Dependency timeout slowed down requests | Inferred | Traces show time spent waiting on dependency |
| Retries generated 3x load | Assumed | Need to cross-check attempt counts and ingress |
| Transaction committed before client timed out | Unknown | Look up transaction ID and commit log |

Do not promote an assumption to root cause simply because it fits the initial narrative. If evidence conflicts, retain multiple hypotheses and design tests to distinguish between them.

### 2.3. Normalize the Timeline

Use a shared timeline to connect events:

| Milestone | Component | Event | Source |
|---|---|---|---|
| T0 | Client/API | Request or workload starts | Access log/trace |
| T1 | Dependency | Latency or errors begin rising | Dependency metric/log |
| T2 | Service | Retry/timeout/circuit breaker changes | Application metric |
| T3 | Data store | Commit, rollback, or replication lag | Transaction log/DB metric |
| T4 | Operator | Mitigation/failover/restart | Audit/event |
| T5 | Service | Business probe succeeds again | Synthetic probe |
| T6 | Data pipeline | Backlog and replica lag return within threshold | Broker/replication metric |

Record timezone, precision, and clock skew. For durations within a single process, use a monotonic clock; for cross-host correlation, use UTC and note clock skew if known.

### 2.4. Identify Business Impact

Do not report only HTTP error counts. Identify:
- Which requests failed or timed out.
- Which transactions were confirmed to the user.
- Which transactions committed even though the response was lost.
- Which messages were unacknowledged, redelivered, or dead-lettered.
- Which records are missing, duplicated, or inconsistent.
- Which tenants, users, or business flows were affected.
- Which SLIs/SLOs were violated and during what interval.
- Target and actual RTO/RPO if recovery took place.

Impact helps select regression assertions. If an incident caused duplicate payments, the test must check business effects and provider references; checking HTTP status alone is insufficient.

## 3. From Symptoms to a Failure Model

### 3.1. Describe Failure by Conditions and Mechanisms

A useful failure model states clearly:
- The failing component or boundary.
- Triggering conditions.
- Fault type and scope.
- System state immediately prior to failure.
- Failure propagation mechanism.
- Observable symptoms.
- Consequences for SLIs, data, or recoverability.
- Expected protective mechanisms.

Example:

> When the service calls inventory with a deadline shorter than actual processing time, the client retries the request while the initial call is still running. Because the stock-reservation operation lacks a stable idempotency key, two attempts can create two reservations. The user sees only a single timeout, but inventory is reserved twice.

This description pinpoints the trigger, concurrency, missing protection, and business consequence. It is far better than saying "inventory sometimes fails."

### 3.2. Classify Failure Modes

Failure modes can be grouped into the following categories:

| Category | Examples | Mechanisms to Investigate |
|---|---|---|
| Dependency failure | Timeout, 5xx, throttling | Timeout, retry, circuit breaker, fallback |
| Resource exhaustion | CPU, memory, connection pool, disk | Admission control, limits, backpressure |
| Process/runtime | Crash, hang, restart loop | Supervisor, readiness, checkpoint |
| Network | Packet loss, partition, DNS/TLS | Reconnect, quorum, routing, deadline |
| Concurrency | Race, lock contention, duplicate work | Atomicity, unique constraint, lease/fencing |
| Data consistency | Missing/duplicate write, stale replica | Transaction boundary, replication, reconciliation |
| Time/configuration | Token/certificate expiry, clock skew | Refresh, rotation, versioning |
| Deployment/schema | Incompatible version or migration | Compatibility, rollout, rollback |
| Recovery | Corrupt backup, wrong restore order | Recovery dependency, RTO/RPO |
| Long-running | Leak, drift, steadily growing backlog | Soak, trend, cleanup, and capacity |

A failure mode can span multiple categories. For example, an expired certificate causes new connections to fail; the pool gradually drains; retries increase; queue backlog grows. Tests should isolate mechanisms layer by layer before combining them into an end-to-end scenario.

### 3.3. Build a Causal Chain

Use a verifiable causal chain:

**Trigger → internal state → dependency behavior → symptom → impact.**

Example:

1. Dependency begins returning 429.
2. Client ignores `Retry-After` and retries synchronously.
3. Attempt count spikes rapidly.
4. Connection pool and queues fill up.
5. p99 latency climbs and new requests time out.
6. Availability/latency SLO is violated.

Each arrow requires evidence or an experiment. If there is no attempt-count data, do not claim retries are the sole cause.

## 4. Writing Testable and Falsifiable Hypotheses

### 4.1. Hypothesis Structure

An engineering hypothesis should follow this structure:

> When [condition/trigger] occurs within [scope and state], [component] will exhibit [observable behavior] because of [expected mechanism], resulting in [consequence]. If [mitigation] is applied, the system must achieve [measurable outcome] within [bounds].

Example:

> When the payment provider commits a transaction but the response is lost, the payment service must query or retry using the same idempotency key. Across all runs, one payment intent must be linked to at most one valid charge, and the final state must be determined within 30 seconds.

A hypothesis must state what would prove it false. If there is no observable result that can falsify it, it is merely a generic wish.

### 4.2. Separate Root-Cause and Fix Hypotheses

There are two distinct questions:

- **Root-cause hypothesis:** what condition caused the incident to occur?
- **Fix hypothesis:** what change prevents the failure or bounds the impact?

Example:
- Root-cause hypothesis: two workers processed the same message concurrently because the ack was lost.
- Fix hypothesis: an inbox record with a unique message ID committed in the same transaction as the business effect will prevent redelivery from creating a second side effect.

A test can prove a fix works without proving the sole historical cause. Reports must distinguish these two conclusions.

### 4.3. State Competing Hypotheses

A single symptom can have multiple causes:

- Latency increases due to high service CPU.
- Latency increases due to connection pool wait.
- Latency increases due to network retransmissions.
- Latency increases due to a slow dependency.
- Latency increases because the load generator is not firing on schedule.

Design tests to distinguish among them by varying one variable or adding instrumentation. For example, if server-side latency is stable while client-side latency rises, investigate the load generator, DNS, TLS, or network path before concluding the service itself is processing slowly.

### 4.4. Examples of Strong vs. Weak Hypotheses

| Weak Hypothesis | Why It Is Weak | Verifiable Rewrite |
|---|---|---|
| Service must be more stable | Defines neither condition nor measurement | When the dependency returns 503 for 60 seconds, read-flow error rate does not exceed threshold X and the circuit breaker opens within Y seconds |
| No data must be lost | Does not specify which data or milestone | Every write acknowledged before failover must exist on the new primary or be classified within the published RPO |
| Retry must work | Does not state when to retry or limits | On 429 errors with `Retry-After`, the client retries at most N times, preserves the same operation key, and does not exceed the deadline |
| Restarts must be fast | Lacks start/end milestones | After a process crash, the business probe succeeds within X seconds with no duplicate message effects |
| Alerting must be better | Does not name signals | An alert fires within Y minutes when oldest message age exceeds threshold and includes a runbook reference |

## 5. Defining Invariants and Success Criteria

An invariant is a condition that must always hold whether the system is operating normally, degraded, or recovering. Regression tests should protect invariants rather than matching exact log strings.

### 5.1. Business Invariants

Examples:

- A payment intent does not have multiple successful charges outside business rules.
- An order submission creates only one order aggregate.
- Balances do not go negative unless business rules permit it.
- Line-item totals match order totals according to rounding rules.
- Each message ID produces at most one business effect.
- A committed transaction does not disappear after failover beyond RPO.
- Event sequences are not skipped when a consumer resumes.
- A confirmed operation is not silently rolled back.

### 5.2. Operational Invariants

- Retries are bounded and stay within the total deadline.
- Circuit breakers do not flap open/closed outside policy.
- Queues/backlogs do not grow unboundedly.
- Readiness does not succeed when a hard dependency is unavailable.
- Only a single replica/leader has write authority per architecture.
- Revoked credentials are no longer used.
- After recovery, replication lag and backlog return within thresholds.
- Alerts provide actionable signals for operators.

### 5.3. SLI/SLO Criteria

If an incident affects availability, latency, or correctness, specify:
- Which SLI is measured.
- Denominator and request scope.
- Time window and aggregation.
- SLO threshold or degraded target.
- Baseline and treatment results.
- Error budget impact if the organization uses one.

Do not conclude an SLO is met from a single successful probe. A single request does not represent availability across an entire window. Conversely, do not conclude a test failed solely from a missing metric if instrumentation has not been verified; classify as inconclusive when reliable measurement is impossible.

### 5.4. RTO/RPO Criteria

When an incident involves recovery, define:
- The start milestone for measuring RTO.
- The service-restored milestone: business probes and SLIs pass.
- The fully-recovered milestone: backlog, replicas, and reconciliation complete.
- The disruption milestone used to compute RPO.
- Snapshot/log positions and the acknowledged write inventory.
- Lost, duplicate, pending, or unknown transactions.

RTO should not end when the process starts running. RPO cannot be inferred solely from backup timestamps; it requires cross-checking transaction/log positions and acknowledged writes.

## 6. Choosing the Right Regression Test Level

Not every incident requires a massive chaos test. Choose the lowest layer capable of verifying the mechanism, and add higher layers when the failure depends on runtime, load, topology, or timing.

| Level | When Appropriate | Example Assertions |
|---|---|---|
| Unit | Retry logic, state machines, expiry, validation | Attempt bounds, valid state transitions |
| Component | Pools, circuit breakers, workers, caches | No retry storms, no expired resource retention |
| Contract | Error semantics or dependency responses | 429/503/invalid tokens classified properly |
| Integration | Transactions, databases, brokers, outbox/inbox | Atomic commit and deduplication |
| System/E2E | Cross-service business flows | No duplicates, SLIs met |
| Load/stress | Failures emerging under high load | Throughput, latency, and saturation |
| Soak | Leaks, drift, backlog, or expiry over time | Stable resources and queues |
| Fault injection/chaos | Process, network, dependency, failover | System detects and recovers properly |
| DR/restore | Backups, recovery dependencies, and data | RTO/RPO, integrity, and service restored |

A regression suite can consist of multiple small tests rather than a single test simulating the entire incident. Keep fast unit/integration tests on every pull request; run fault injection, soak, and DR tests in appropriate pipelines or schedules.

## 7. Reproducing the Incident with a Minimal Reproducer

### 7.1. Reduce the Problem

Create a minimal reproducer by stripping away non-essential factors while preserving the triggering condition:
- One representative request or message.
- One stub dependency or isolated environment.
- One primary fault type.
- One deterministic schedule.
- A small dataset with explicit IDs.
- Direct assertions on business state.

If a defect only occurs when multiple instances run concurrently, you cannot reduce down to one instance and keep the race condition. Reduce the worker count to the smallest number that still reproduces the race.

### 7.2. Make Triggers Deterministic

Avoid relying on fixed sleeps or random timing whenever barriers, events, or checkpoints can be used. For example:
- Use a latch to pause a worker right before commit.
- Use a test hook to drop a response after commit.
- Use a test proxy to inject latency or reset a specific request ID.
- Use a fake clock for token expiry in unit/component tests.
- Use a broker test fixture to control acks/offsets.
- Use a deterministic seed for randomized workloads.

Sleeps may be useful in some integration tests, but they flake easily when CI is slow. Prefer waiting on observable conditions with finite timeouts.

### 7.3. Preserve Key Semantics

The reproducer must preserve:
- The same type of transaction boundary.
- The same retry policy and deadline.
- The ordering/concurrency under test.
- The same message delivery semantics.
- The same connection or protocol type where relevant.
- The same data invariants.

Mocks can hide failure modes. For example, a mock database that returns an immediate timeout does not test the case where a transaction commits but the response is lost. When the hypothesis involves commit ambiguity, use integration tests or a fault proxy placed after the commit.

### 7.4. Repeat Multiple Times

Run the reproducer repeatedly with a fixed seed or fixed conditions. If the defect occurs intermittently, record:
- Seed.
- Concurrency.
- Timing/barrier sequence.
- Runtime/build/config.
- Fault ID.
- Worker/instance ID.
- Trace and transaction references.

A test that fails to reproduce the incident does not prove the incident cannot happen. Missing conditions, missing observability, or the wrong test layer may be the cause.

## 8. Turning a Reproducer into a Regression Scenario

A regression scenario should contain at least:

1. **Name and ID:** linked to the incident or failure mode.
2. **Objective:** what needs to be protected.
3. **Preconditions:** build, config, data, topology, and dependencies.
4. **Workload:** requests/messages, rate, concurrency, and duration.
5. **Fault:** injection point, type, intensity, trigger, and duration.
6. **Expected behavior:** permitted and prohibited behaviors.
7. **Assertions:** data, metrics, events, and final state.
8. **Timeout/stop conditions:** test limits and abort triggers.
9. **Cleanup:** restoring fixtures, connections, queues, and config.
10. **Evidence:** logs, traces, metrics, transaction inventory, and run ID.

### 8.1. Preconditions

Preconditions must be verifiable before fault injection. Examples:
- Database primary has the right role.
- Replica lag is below threshold.
- Queue is empty or contains a known message count.
- Credentials have sufficient remaining validity.
- Build and config versions match.
- Load generator passes calibration.
- Data fixtures have unique business keys.
- Monitoring and fault injector are operational.

If preconditions fail, the test should fail fast or mark inconclusive; do not proceed to inject faults and draw invalid conclusions.

### 8.2. Expected Behavior

Describe both intermediate and final states:
- When the dependency fails, the client times out within its deadline.
- Circuit breaker opens according to threshold.
- New requests are rejected or degraded per policy.
- When the dependency recovers, the circuit breaker moves to half-open and then closes.
- Already-committed requests do not create a second effect.
- Backlog drains back within threshold within the time limit.
- SLIs return to target.
- Alerts clear or transition to the appropriate state.

### 8.3. Assert on Data, Not Just Logs

A log saying "retry succeeded" does not prove data correctness. Assertions should query business state or check via API:
- Unique order/payment/reservation counts.
- Idempotency records.
- Transaction commit state.
- Inbox/outbox events.
- Consumer offsets.
- Replica positions.
- Checksums/invariants.
- Acknowledged write inventory.

Logs and traces explain the mechanism; final data verifies the business effect.

## 9. Example 1: Retry Storm After Dependency Timeout

### 9.1. Incident

A service calls inventory. During a spike in dependency latency, the client times out after 500 ms and retries immediately three times. Many concurrent requests produce a sharp surge in calls. The connection pool fills up, new requests wait, and p99 rises. Checkout availability drops.

### 9.2. Evidence to Inspect

- Client timeouts and attempt counts per request.
- Inventory latency/error rate.
- Active/waiting connections in the connection pool.
- Retry delay and total deadline.
- Request arrival rate vs. completion rate.
- Circuit breaker state.
- Business operation IDs and reservation counts.

### 9.3. Hypothesis

When inventory latency exceeds the client deadline, immediate retries without jitter synchronously amplify attempt counts. Generated calls exceed dependency capacity and exhaust the pool, propagating latency to requests that did not initially fail.

### 9.4. Regression Scenario

- Use an inventory stub or test service capable of holding responses longer than the deadline.
- Send a workload with deterministic concurrency.
- Have a fixed proportion of requests return timeout/503 over a fixed window.
- Verify bounded retries, backoff/jitter, and total deadline.
- Verify circuit breaker state transitions per policy.
- Verify call counts do not exceed the retry budget.
- Verify requests do not create duplicate reservations.
- Restore the dependency and verify that the circuit breaker and SLIs return to normal.

### 9.5. Assertions

| Assertion | Result to Prove |
|---|---|
| Retry attempts | Do not exceed limit |
| Total deadline | Does not exceed policy |
| Dependency call amplification | Within budget |
| Pool wait | Does not grow unboundedly |
| Circuit breaker | Transitions state properly |
| Reservations | At most one effect per operation |
| Recovery | SLIs return to target after dependency recovers |

## 10. Example 2: Message Redelivery Causing Duplicate Side Effects

### 10.1. Incident

A consumer writes an order to the database and crashes before acknowledging the message. The broker redelivers the message. A new consumer processes it a second time and creates another shipment request.

### 10.2. Hypothesis

If the consumer commits the business effect and an inbox record in the same transaction, message redelivery with the same message ID will not create a second shipment. If the inbox record is not committed atomically, duplicates can occur.

### 10.3. Regression Scenario

- Produce a message with a fixed ID and business order ID.
- Pause the consumer at a barrier after the business write but before the ack.
- Confirm the transaction committed and the ack has not been recorded.
- Restart the consumer so the broker redelivers.
- Verify the inbox detects the already-processed message.
- Cross-check shipments, orders, and events.
- Check final offsets and backlog.

### 10.4. Assertions

- One message ID has one processed record.
- One order has only one shipment effect per business rules.
- Redelivery is recorded without creating a new effect.
- The consumer continues processing subsequent messages.
- No messages are lost or unexpectedly dead-lettered.

## 11. Example 3: Failover Losing an Acknowledged Write

### 11.1. Incident

The primary database fails over. Several pre-incident requests returned success, yet their records do not exist on the new primary. Replica lag or the recovery point failed to meet RPO.

### 11.2. Hypothesis

The primary returned success before writes reached the required durability boundary, or replication policy allowed failover to a replica missing acknowledged transactions. If true, the transaction inventory will show acknowledged writes absent after failover.

### 11.3. Regression Scenario

- Generate a set of transactions with unique IDs.
- Record requests/acks and commit positions.
- Inject a fault rendering the primary unavailable.
- Execute failover according to the runbook.
- Query each transaction on the new primary.
- Cross-check log positions, replica state, and business invariants.
- Record RTO/RPO and pending states.

### 11.4. Assertions

- All acknowledged writes covered by the durability contract exist.
- Transactions with indeterminate state are looked up, not arbitrarily marked lost.
- No split-brain or two primaries accepting writes simultaneously.
- RPO does not exceed the target.
- Service-restored and fully-recovered have distinct timestamps.

## 12. Example 4: Expired Credential Halting Consumers

### 12.1. Incident

A consumer's mTLS certificate expires. Existing connections continue working until closed; reconnects fail. Consumers leave the group, backlog grows, and background jobs do not complete.

### 12.2. Hypothesis

Consumers do not reload new certificates from the secret store before connections need to be re-established. Therefore, any reconnect after expiry causes all new connections to fail.

### 12.3. Regression Scenario

- Use a test CA/certificate with a short TTL.
- Run consumers and record the active certificate version.
- Issue a new certificate and distribute it to a subset of instances.
- Proactively close one connection to force a reconnect.
- Verify the instance uses the new certificate and rejoins the group.
- Monitor offsets, backlog, and message redelivery.
- Revoke the old certificate per policy.
- Reconcile business effects.

### 12.4. Assertions

- All consumers switch to the new certificate version before the deadline.
- New TLS handshakes succeed.
- No stale instances remain after revocation time.
- Offsets/checkpoints are valid.
- Backlog drains according to expected capacity.
- No lost or duplicate business effects.

## 13. Designing Deterministic Tests and Avoiding Flakiness

### 13.1. Causes of Flaky Tests

- Relying on fixed sleeps.
- Using shared environments with uncontrolled traffic.
- Failing to reset databases/queues between runs.
- Relying on unsynchronized thread ordering.
- Using real wall clocks for expiry tests.
- Using unrecorded random seeds.
- Timeouts too short relative to CI variance.
- Assertions relying on out-of-order logs.
- Failing to wait for eventual consistency up to a reasonable deadline.
- The load generator or telemetry becoming a bottleneck.

### 13.2. Stabilization Practices

- Use isolated fixtures and idempotent cleanup.
- Place barriers at the exact race point under test.
- Use fake clocks or test issuers for time-based logic.
- Record random seeds and workload configurations.
- Wait on state via polling with a deadline instead of arbitrary sleeps.
- Use unique correlation IDs and transaction IDs.
- Check eventual consistency against bounded deadlines.
- Separate fast logic tests from long chaos/soak tests.
- Calibrate the load generator before evaluating the SUT.
- Bound test environment concurrency and quotas.

### 13.3. Do Not Retry Failing Tests Indefinitely

Automatically rerunning a flaky test until it passes can mask real defects. When a test fails:
- Save artifacts and seeds.
- Classify as product failure, test harness failure, or environment failure.
- Rerun only with a documented reason.
- Track flake rate and test-fix owner.
- Do not mark pass if the initial run had an unexplained failure.

## 14. Structuring Fault Injection by Failure Window

An incident usually occurs at a specific point in the lifecycle. Select the appropriate fault window:

| Window | Example Fault | Assertion |
|---|---|---|
| Before request ingress | Drop request | Retry executes operation exactly once |
| After ingress, before business commit | Process crash | Transaction rolls back or resumes per contract |
| After commit, before response | Drop response | Retry returns prior result, no duplicate |
| After business commit, before message ack | Consumer crash | Redelivery produces no repeated effect |
| After outbox publish, before publisher checkpoint | Lost ack | Event may resend, consumer deduplicates |
| During leader transition | Network partition | No split-brain, write policy holds |
| When credential nears expiry | Refresh timeout | Refresh backs off, service degrades safely |
| During restore/replay | Process or dependency fault | Checkpointing and replay neither lose nor duplicate data |

Fault injection must specify:
- Exact target selector.
- Run ID and fault ID.
- Deterministic trigger.
- Magnitude/duration.
- Maximum blast radius.
- Stop conditions.
- Disable/rollback mechanism.
- Evidence at the injection point.

Do not run multiple concurrent faults before understanding their individual impacts. When testing combined faults, state the interaction hypothesis and preserve the ability to isolate root causes.

## 15. Converting Incident Outcomes into a Multi-Layered Test Suite

One incident can produce multiple regression tests:

- Unit tests for state transitions or retry classification.
- Component tests for circuit breakers, refresh coordinators, or connection pools.
- Integration tests for transactions, inbox/outbox, and database constraints.
- Contract tests for 429, 503, invalid tokens, or schema mismatches.
- E2E tests for business outcomes.
- Load tests for amplification and saturation.
- Soak tests for leaks, drift, or backlog.
- Fault injection tests for crashes, network partitions, and failovers.
- DR exercises for restores, RTO/RPO, and data reconciliation.

Place tests at the lowest layer that reliably proves the logic. Use higher layers to verify integration or runtime behavior that lower layers cannot simulate.

### 15.1. Partitioning Tests by Execution Cadence

| Layer | Suggested Cadence | Objective |
|---|---|---|
| Unit/component | Every commit/PR | Fast and deterministic logic |
| Integration/contract | Every PR or main build | Database/broker/API boundaries |
| E2E/smoke | Every release candidate | Critical business flows |
| Load/stress | Per pipeline or schedule | Capacity and saturation |
| Soak | Scheduled, before major releases | Drift and resource leaks |
| Fault injection | Scheduled or release gate | Resilience per failure model |
| DR/restore | Scheduled and after major changes | Real recovery capability |

Cadence must reflect runtime, environment cost, and risk level. Do not put a multi-minute chaos test on every PR if it cannot run reliably at that layer.

### 15.2. Traceability Between Incidents and Tests

Every regression test should reference:
- Incident ID.
- Failure mode ID.
- Hypothesis ID.
- Fix/change reference.
- Test scenario ID.
- Owner.
- Date added and last verified timestamp.

When closing an incident, do not just close the ticket. Know which tests guard the fixed behavior and which pipelines execute them.

## 16. Evaluating Outcomes: Pass, Fail, or Inconclusive

### 16.1. PASS

Pass only when:
- Preconditions hold.
- Fault was applied properly with evidence.
- Workload met specified conditions.
- Both data and operational assertions pass.
- No out-of-scope failures were masked.
- Cleanup completed.
- Artifacts are sufficient to reproduce.

### 16.2. FAIL

Fail when:
- Incident behavior recurs.
- A business invariant is violated.
- SLIs/SLOs exceed thresholds.
- Retries, failover, or recovery exceed bounds.
- Duplicate or missing effects occur.
- The system fails to detect or recover per contract.

### 16.3. INCONCLUSIVE

Inconclusive when:
- Fault injector fails to prove impact.
- Generator failed to produce sufficient offered load.
- Missing telemetry or clock skew renders the timeline unreliable.
- Preconditions were not met.
- Test environment dependencies were unstable.
- Transaction outcomes could not be determined.
- Data artifacts are insufficient for reconciliation.

Do not turn an inconclusive result into a pass merely because no errors were reported. Do not turn an environment failure into a product failure without evidence; record the reason separately and fix the harness/environment.

## 17. Managing the Regression Test Lifecycle

### 17.1. When to Add Tests

Add a regression test when:
- An incident has a clear failure mode and expected behavior.
- A reproducer or sufficient evidence exists to build a scenario.
- A fix modifies behavior that needs protection.
- A near-miss exposes missing conditions in existing tests.
- An architectural change introduces a new failure mode.

If the root cause is not yet clear, observational tests or invariant-protection tests can be added, provided it is clearly noted whether they cover a symptom or a root-cause hypothesis.

### 17.2. When to Modify or Retire Tests

Modify when:
- Business contracts change.
- Failure modes change due to new architecture.
- Test fixtures are no longer representative.
- Instrumentation changes while assertions remain necessary.
- Tests are too flaky or too slow.

Retire only when:
- The failure mode is no longer possible under the verified architecture.
- Another test covers equivalent assertions better.
- Risk has been shifted to another protective mechanism with evidence.
- Owner and rationale are documented.

Do not delete a test simply because it caught a hard-to-fix regression or turned a pipeline red. Test modifications must preserve traceability to the original incident.

### 17.3. Avoiding Duplicate and Overly Broad Tests

Multiple tests may check the same invariant at different layers. That is valuable if each layer proves something distinct. Avoid creating many near-identical E2E tests sharing the same fragile environment.

An overly broad test can fail for many reasons, consuming excessive investigation time. Separate assertions by mechanism so failures point to specific failure modes.

## 18. Incident-to-Regression Record Template

The template below links incident, hypothesis, test, and evidence. Fill in only verified data; never include secrets or sensitive payloads in artifacts.

~~~yaml
incident:
  incident_id: "<incident-id>"
  service: "<service-name>"
  detected_at_utc: "<timestamp>"
  resolved_at_utc: "<timestamp>"
  impact_summary: "<user-visible-and-data-impact>"
  build: "<commit-or-version>"
  config_version: "<reference>"

evidence:
  timeline: "<artifact-reference>"
  metrics: ["<metric-query-reference>"]
  logs_traces: ["<redacted-artifact-reference>"]
  request_ids: ["<request-id>"]
  transaction_ids: ["<transaction-id>"]
  message_ids_offsets: ["<message-reference>"]
  data_reconciliation: "<report-reference>"
  unknowns: ["<unverified-fact>"]

failure_model:
  component: "<service-or-dependency>"
  boundary: "<call-process-container-network-data>"
  trigger: "<observable-condition>"
  mechanism: "<failure-propagation>"
  symptom: "<observed-symptom>"
  impact: "<business-or-slo-impact>"

hypothesis:
  id: "<hypothesis-id>"
  statement: "<condition-mechanism-prediction>"
  falsification_condition: "<what-would-disprove-it>"
  alternatives: ["<competing-hypothesis>"]
  confidence: "low | medium | high"
  evidence_needed: ["<missing-evidence>"]

regression:
  scenario_id: "<test-id>"
  level: "unit | component | integration | e2e | load | soak | fault-injection | dr"
  preconditions: ["<verified-precondition>"]
  workload: "<rate-concurrency-duration-and-data>"
  fault:
    target: "<target-selector>"
    type: "<fault-type>"
    trigger: "<deterministic-trigger>"
    duration: "<bounded-duration>"
  expected_behavior: ["<observable-behavior>"]
  invariants: ["<business-or-operational-invariant>"]
  assertions: ["<query-metric-or-probe>"]
  stop_conditions: ["<threshold>"]
  cleanup: "<reset-and-recovery-procedure>"

assessment:
  result: "pass | fail | inconclusive"
  rto_observed: "<duration-or-not-applicable>"
  rpo_observed: "<duration-or-not-applicable>"
  evidence_bundle: "<run-artifact-reference>"
  owner: "<team-or-role>"
  last_verified_at: "<timestamp>"
  limitations: ["<known-gap>"]
~~~

## 19. Incident-to-Regression Checklist

- [ ] Incident ID, impact, and timeline are saved.
- [ ] Evidence includes sources, timestamps, queries, and correlation IDs.
- [ ] Observed, inferred, assumed, and unknown items are distinguished.
- [ ] Failure mode identifies component, boundary, trigger, and propagation.
- [ ] Root-cause hypothesis and fix hypothesis are separated.
- [ ] Hypothesis is falsifiable and lists alternative hypotheses.
- [ ] Business and operational invariants are defined.
- [ ] SLIs/SLOs and RTO/RPO have clear definitions and measurement milestones.
- [ ] Test level matches the failure mode.
- [ ] Minimal reproducer preserves the failure-inducing semantics.
- [ ] Fault injection specifies target, trigger, duration, and stop conditions.
- [ ] Preconditions and workload are verified before execution.
- [ ] Assertions verify business state, not just logs or status codes.
- [ ] Test is deterministic, records its seed, and cleans up properly.
- [ ] PASS/FAIL/INCONCLUSIVE is classified based on evidence.
- [ ] Incident ID and hypothesis ID are linked to the test.
- [ ] Test is placed in the appropriate pipeline/schedule.
- [ ] Owner, verification timestamp, and coverage limitations are recorded.
- [ ] Regression suite tests are not deleted merely because they are inconvenient when catching defects.

## 20. Completion Criteria

An incident has been turned into a high-quality regression when:

1. Evidence and impact are preserved well enough for others to understand the incident.
2. The failure model describes conditions and mechanisms rather than just repeating symptoms.
3. The hypothesis clearly states the trigger, prediction, and falsification conditions.
4. Tests reproduce the failure mode or protect the relevant invariants.
5. Faults are injected at the right boundary with confirming evidence.
6. Assertions verify user behavior, data, and appropriate SLIs/SLOs.
7. RTO/RPO are measured if the incident involves recovery.
8. Tests run reliably, clean up properly, and are reproducible.
9. Tests are linked to the incident, fix, and pipeline with an assigned owner.
10. Coverage limitations and open assumptions are explicitly documented.

A regression test does not need to recreate an entire production incident to be valuable. It needs to reproduce the critical conditions or check the threatened invariants while providing enough evidence to catch regressions. When teams separate observations from inferences, write falsifiable hypotheses, pick appropriate test layers, and maintain traceability from incidents to tests, every real-world incident steadily strengthens the system's reliability posture.
