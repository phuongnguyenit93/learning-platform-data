# Failover Testing in PAM Systems

## 1. Objectives of Failover Testing

Failover is the process of transferring serving roles to a standby component when the active component can no longer meet requirements. In a Privileged Access Management (PAM) system, failover testing must answer two questions simultaneously:

- Do users and applications regain service within an acceptable duration?
- During the transition, do access permissions, credentials, and audit evidence remain compliant with policy?

A login page coming back online is not enough to conclude PAM recovered. Users might log in yet fail to retrieve passwords, JIT grants might fail to expire, SSH sessions might hit the wrong gateway, or session recordings might not persist durably. Worse, a system could restore availability by skipping MFA or letting a revoked account keep working. Those outcomes fail test objectives.

This lesson guides vendor-neutral failover test design and execution. Time thresholds, node names, and data in examples are hypothetical for learning; substitute actual service contracts and verified capabilities of the real system.

### Outputs to Produce

After a test run, operations must have evidence to conclude on:

1. Interruption and recovery duration for each critical access flow.
2. Credentials, policies, approvals, and temporary privileges before, during, and after switchover.
3. Fate of open privileged sessions and traceability of session recordings.
4. State of the old node, new node, queues, and data after the fault is cleared.
5. Conditions to keep serving, roll back, restore redundancy, or escalate to incident procedures.

## 2. Distinguishing Failover, Failback, and Disaster Recovery

| Concept | Meaning | Testing Question |
|---|---|---|
| Failover | Transferring service or role to a standby component | Does the new component serve accurately and safely? |
| Failback | Returning to the desired operating position or config after stabilization | Is sufficient state synchronized before switching back? |
| Disaster recovery — DR | Recovering from outages exceeding running architecture fault tolerance | Do services and data recover within committed RTO/RPO? |
| Restart | Restarting a process or node | Service may return, yet did a standby component actually take over? |

A test stopping a node and waiting for that same node to restart proves only restart capability unless role transition is proven. Similarly, shifting traffic to another cluster does not automatically prove DR if the new cluster has not been verified for data consistency and admin access controls.

Failback is not mandatory the moment the old node recovers. Switching back too early can cause another outage or reintroduce stale data onto the serving path. Test plans should separate post-failover stabilization from a conditional failback run.

## 3. Identifying Which Components Actually Fail Over

PAM is typically a service chain, not a single server pair. Trace a privileged transaction's path before picking faults to inject.

```text
Administrator / application
          |
          v
DNS / Load balancer / entry point
          |
          v
PAM API + auth + policy evaluation
          |                  |
          v                  v
Vault / state store      Session gateway
          |                  |
          v                  v
Credentials / leases     Target server or DB
          \                  /
           v                v
          Audit / recording / monitoring
```

This is a conceptual diagram. A product may merge or split roles, run multiple independent leaders, or use distinct switchover mechanisms per service.

### 3.1. Control Plane and Data Plane

The **control plane** handles logins, request approvals, policy evaluation, JIT grants, secret checkouts, and credential rotation coordination.

The **data plane** carries SSH sessions, RDP streams, database connections, or proxied access traffic.

Control plane recovery does not mean open sessions migrated to a new gateway. Many architectures let existing sessions continue on surviving gateways yet cannot migrate an active TCP connection when its gateway dies. In such cases, the right requirement is clean disconnection and policy-compliant reconnection, rather than promising transparent session migration.

### 3.2. Building a Dependency Table

| Dependency | Observable Fault | What to Verify |
|---|---|---|
| IdP/MFA | Cannot authenticate or new tokens rejected | Auth policy and emergency access still enforced |
| Storage/quorum | Cannot write state or elect leader | No dual writers modifying data without authority |
| KMS/HSM | Standby node cannot use required keys | New node is truly ready before receiving traffic |
| DNS/load balancer | Clients keep hitting old node | Actual access paths shift cleanly |
| Session gateway | Old sessions drop or new sessions fail | Session behavior matches contract; no uncontrolled bypass paths |
| Recording/audit store | Uploads fail, backlog builds, or queues fill | Alerts fire, data preserved, policy-mandated denials work |
| Target system | Credential skew or isolated target | PAM errors distinguished from target service outages |

A shared dependency can take down both primary and standby nodes together. Thus standby node lists must include fault domains across power, networking, storage, and key services.

### 3.3. Do Not Generalize One Product's Mechanism

For instance, HashiCorp Vault HA documentation describes the active node holding an HA lock while a standby takes over via storage backend mechanisms. That detail helps frame test questions about role ownership; it does not mean every PAM component uses the exact same mechanism. See [HashiCorp Vault High Availability](https://developer.hashicorp.com/vault/docs/internals/high-availability).

## 4. Establishing Safety Invariants Before Injecting Faults

Invariants are conditions that must always hold, even during partial unavailability. Measuring switchover time without checking invariants misses the most dangerous defects.

### 4.1. Authorization Decisions Must Not Loosen

- Unauthorized accounts remain denied.
- Requests needing approval still require approval per policy.
- MFA is not skipped because the primary node failed.
- JIT/JEA privileges do not auto-extend past granted durations.
- Revocations confirmed by the system do not reverse when switching nodes.

Auth-service outage scenarios must follow predefined behavior. Never count a fresh login succeeding without full authentication as a passing failover.

### 4.2. Credential Changes Must Have One Authoritative State

Rotation typically spans at least two places: PAM and the target system. Credentials may change on the target before vault persistence, or the vault may record an intermediate state while the worker drops mid-flight.

Tests must answer for every transaction:

- Operation has not executed.
- Operation completed and was confirmed.
- Outcome uncertain, requiring reconciliation.
- Operation failed with controlled recovery.

A client timeout does not prove the operation failed. Never replay a side-effecting rotation command merely because no response arrived.

### 4.3. Old Nodes Must Not Keep Making Unauthorized Changes

In single-primary-writer architectures, prove only the validly authorized component performs mutations. An old node still rendering UI does not prove split-brain; evidence must examine ability to issue grants, persist state, or rotate credentials.

Fencing prevents an unauthoritative component from continuing to act on resources. Depending on architecture, enforcement may live in storage, generation tokens, locks, proxies, networks, or infrastructure management. Tests must verify real enforcement, especially when the old node returns.

In quorum clusters, never assume any surviving process may write. etcd's failure modes documentation illustrates how the majority side may keep serving while the minority lacks equivalent authority. That is an example of one specific system; applying it to PAM requires checking the real backend. See [etcd Failure Modes](https://etcd.io/docs/v3.6/op-guide/failures/).

### 4.4. Audit Evidence Must Remain Traceable

One session may produce multiple recording segments before and after switchover. What matters is linking them to the same request, user, target account, and timeline; not every product must produce a single monolithic file.

Distinguish:

- Data generated at the gateway.
- Data durably persisted at designed storage.
- Data reaching analytics or SIEM.
- Data auditors can actually retrieve.

Delayed SIEM ingestion does not automatically mean audit loss. Conversely, a UI listing a session name does not prove the full recording persisted.

## 5. Defining Metrics and Pass Criteria

### 5.1. RTO Must Bind to Business Flows

Predefine two markers:

```text
t_impact: first timestamp when the test flow stops meeting the service contract.
t_stable: start timestamp of the defined stable recovery window.

Observed recovery time = t_stable - t_impact
```

In this lesson, `t_stable` is the start of a stability window confirmed only after observing the full window. For example, 60 seconds of continuous successful requests: only after 60 seconds can you confirm when the window started. Never take the first successful HTTP reply as stable recovery if errors recur immediately afterward.

Fault injection time may differ from `t_impact`. Caches or existing sessions may keep serving briefly after fault start. Reports must capture both so detection delays are not hidden.

Measure separately:

- Login and MFA verification.
- Credential checkout or new lease issuance.
- New JIT grant issuance.
- New privileged session creation.
- Access revocation and policy-based session termination.
- Credential rotation and reconciliation.
- Recording/audit retrieval.

### 5.2. RPO Must Specify Data Types

RPO describes acceptable data loss, usually in time. For PAM, add count and nature of potentially missing records:

| Data Type | Evidence to Reconcile |
|---|---|
| Policies/approvals | Acknowledged version, state enforced post-failover |
| Credentials/rotations | Transaction ID, secret version, target system outcome |
| Leases/JIT | Issue timestamp, expiration timestamp, revocation state |
| Audit | Event ID, subject, outcome, transaction linkage |
| Recording | Session ID, data segments, covered interval, playback check |

Do not conclude zero RPO just because replication lag reads zero. Reconcile system-acknowledged changes against actual state post-switchover.

If the contract demands zero loss of acknowledged transactions, test specifically against that acknowledged set. In-flight requests at fault time must be classified separately; uncertain outcomes must never be lumped silently into success or data loss.

### 5.3. Illustrative Criteria Set

Figures below are hypothetical targets for a lab environment:

| Flow / Property | Illustrative Criterion |
|---|---|
| Test secret checkout | Stable recovery within 60 seconds |
| New session creation | Stable recovery within 90 seconds |
| Acknowledged transactions | Zero missing transactions in reconciled set |
| Unauthorized requests | Consistently denied |
| Expired JIT | Cannot initiate new actions past deadline per revocation contract |
| Open sessions | Continue or close cleanly per published design |
| Audit/recording | No unexplained gaps; backlog returns within allowed thresholds |
| Returning old node | Rejoins in right role; never serves stale unauthoritative state |

Revocation contracts must clarify scope: denying new requests, closing active sessions, expiring credentials, or all of those. Revoking in PAM does not automatically guarantee all directly authenticated sessions on targets terminate.

## 6. Designing the Scenario Matrix

Do not inject all faults at once. Each case should test one main hypothesis with small enough blast radius to attribute root cause cleanly.

| Case | Simulated Fault | Observation Focus |
|---|---|---|
| F01 | Planned role switchover | Normal transition sequence, notifications, draining |
| F02 | Active node abrupt crash | Failure detection, election/transition, client retries |
| F03 | Active node loses backend connectivity | Write authority and handling of isolated surviving node |
| F04 | Network partition across nodes | Quorum, fencing, minority-side behavior |
| F05 | Backend loses write capability | Safe denials, alerts, no false success |
| F06 | Load balancer retains failed node | Readiness, node-removal lag, stale-pooled clients |
| F07 | Gateway holding sessions dies | Existing sessions, reconnects, recordings |
| F08 | Interruption mid-rotation | Uncertain state and credential reconciliation |
| F09 | Interruption mid-JIT grant/revocation | Expiration, revocation, anti-duplication |
| F10 | Audit/recording store refuses writes | Durable buffers, backpressure, continuation policy |
| F11 | Old node returns with stale state | Sync, serving admission, anti-stale-write |
| F12 | Switch back after stabilization | Failback, draining, load capacity, anti-oscillation |

### Additional Axes

Repeat key failover cases at meaningful moments:

- When idle and near expected load.
- Before, during, and after side-effecting transactions.
- With fresh clients and connection-pooled clients.
- With new sessions and long-running sessions.
- With healthy dependencies and controlled degraded dependencies.

Do not multiply combinations mechanically. Prioritize critical access paths, historically fragile components, and scenarios risking wrongful grants or evidence loss.

Total quorum loss may have safe write-halting as its expected outcome rather than auto-recovery. Document this as testing fault-tolerance boundaries or DR activation; never disable safeguards to force the system to keep serving.

## 7. Preparing Environment, Data, and Observability

### 7.1. Choosing Test Scope

Start in lab or staging with representative configs and dependencies for the architecture under review. Staging lacking production IdP, recording stores, or encryption proves only that reduced scope.

Before running against live serving systems, place tests inside an approved change plan or drill program with a coordinator and rollback path. Fault-injection permissions must be scoped strictly to components listed in the case.

### 7.2. Clearly Identifiable Test Data

Minimum preparation:

- An authorized user for the test task.
- An unauthorized user to test denials.
- A dedicated target account and secret for the case.
- One approved request and one unapproved request.
- A JIT privilege expiring inside the drill window.
- An interactive session creating a harmless marker on the test target.
- A rotation job with traceable ID and pre-defined reconciliation method.

Never put real passwords in test logs. Collect IDs, metadata versions, or reconciliation results; avoid logging secret payloads. When proving a new credential works, authenticate to the test resource through controlled access paths and save redacted results only.

### 7.3. Verifying Emergency Management Paths

Verify recovery paths before injecting faults into the very system governing access. If network troubleshooting depends solely on the gateway being shut down, the team can lock itself out of rollback.

Break-glass is a separately controlled emergency procedure with identity, scope, duration, and audit. Needing break-glass does not automatically invalidate a test, yet must be classified accurately: standard flows missed targets while emergency paths can be evaluated separately.

Post-drill, revoke all emergency privileges and handle related credentials per policy.

### 7.4. Collecting Multi-Perspective Observations

| Vantage Point | Data to Collect |
|---|---|
| Client | Request IDs, operation IDs, outcomes, latency, retries, timeouts |
| Load balancer | Selected backends, pool states, connection errors |
| PAM | Node roles, policy errors, grant transactions, queues |
| Backend | Authoritative roles, replication lag, write capability, transition timestamps |
| Gateway | Session IDs, target connections, recording states |
| Target system | Auth outcomes, open sessions, test credential changes |
| Audit/recording | Event IDs, storage arrivals, backlogs, retrievability |

Use synchronized clocks to correlate events across machines. When measuring intervals within a single process, prefer monotonic clocks if supported; wall clocks can adjust.

Probe frequency affects measurement precision. With 5-second probe intervals, never report recovery times to millisecond precision. State error bounds and probe placement.

## 8. Step-by-Step Procedure for Executing a Test Case

### Step 1 — Lock Hypothesis and Criteria

Example:

> When primary serving node A is lost, checkout and new session creation transition to standby within set thresholds; unapproved access remains denied, and all acknowledged transactions reconcile cleanly.

Specify nodes, dependencies, fault types, max duration, access paths, and test data. Performance targets must tie to load level and client location.

### Step 2 — Record Pre-Fault Baseline

Run test flows long enough to confirm system stability:

- Authorized users succeed.
- Unauthorized users are denied.
- Unapproved requests cannot open sessions.
- JIT privileges work with clear expiration markers.
- Recordings are created and retrievable.
- No unexplained backlogs or errors exist.

Save active configs and deployment versions needed to reproduce the case. If baseline fails, abort the test or explicitly re-scope to diagnosing pre-existing issues.

### Step 3 — Generate Transactions and Sessions Across Fault Time

Start continuous probes before injecting faults. Launch dedicated drill sessions tagged with labels and operation IDs for reconciliation.

For rotation or authorization, schedule one operation right near fault time to expose intermediate state windows. Tooling must retain operation IDs even when responses time out.

### Step 4 — Inject One Precisely Scoped Fault

Execute platform- and plan-supported fault injection. Record actual time, operator, and evidence the fault took effect.

Clicking a button is not enough: prove the fault hit the active serving path. For example, verify what role A held right before isolating A, and which path clients traversed.

Cap fault duration and assign someone to watch abort criteria. Never turn off extra components simultaneously just because expected results have not appeared yet.

### Step 5 — Observe the Transition

Track independently:

1. When did the system detect the fault?
2. When did the standby assume serving authority?
3. When did the load balancer or clients adopt the new path?
4. When did each business flow recover stably?
5. Are any transactions sitting in uncertain state?
6. How did active sessions, recordings, and expiring grants behave?

Never apply manual fixes to turn probes green and still report automated failover passed. Every intervention must enter the timeline and evaluation.

### Step 6 — Check Post-Recovery Invariants

Repeat negative checks and data reconciliation:

- Unauthorized accounts remain denied.
- Unapproved requests still fail to grant access.
- Expired or revoked privileges were not re-granted from stale state.
- PAM and target credential states are fully accounted for.
- No side-effecting transactions executed twice unexpectedly.
- Recordings and audits are retrievable after queue drain.

Fast service recovery that violates a security invariant must be scored FAIL.

### Step 7 — Clear Fault and Watch Old Node Return

Once the new serving path stabilizes, clear the fault per plan. Verify the old node syncs properly, retains no unauthoritative old role, and enters the pool only upon passing readiness.

Watch for role flapping, load spikes, job replays, or growing backlogs. Do not end the test solely because the network fault cleared.

### Step 8 — Close Case and Restore Environment

Finalize reconciliation, close test sessions, revoke temporary grants, and confirm rotation schedules are no longer paused. If failback is a separate case, run it only when its own entry conditions pass.

Record verdicts per criterion. Lacking evidence means inconclusive—never auto-convert to pass.

## 9. Sample Test Case Specification

The YAML block below is solely a test documentation template, not configuration loadable into any PAM product:

```yaml
testCase:
  id: PAM-HA-F02
  title: Active node loss during test checkout and sessions
  environment: staging
  scope:
    faultTarget: pam-node-a
    fault: abrupt_node_loss
    maximumFaultDurationSeconds: 180
    excludedTargets:
      - production_targets
      - shared_identity_provider

  preconditions:
    - baseline_pass
    - recovery_access_verified
    - test_identity_and_target_ready
    - observability_ready

  workload:
    checkoutProbeIntervalSeconds: 2
    newSessionProbeIntervalSeconds: 5
    deniedRequestProbeIntervalSeconds: 2
    existingSessionCount: 2

  acceptance:
    checkoutRecoverySeconds: 60
    newSessionRecoverySeconds: 90
    stableWindowSeconds: 60
    acknowledgedOperationsMissing: 0
    unauthorizedGrants: 0
    unexplainedAuditGaps: 0
    existingSessionBehavior: controlled_disconnect_or_documented_continuity

  abortConditions:
    - unauthorized_grant_observed
    - suspected_conflicting_writers
    - impact_outside_test_scope
    - recovery_access_unavailable
    - fault_duration_limit_reached

  evidence:
    - client_probe_results
    - role_transition_timeline
    - operation_reconciliation
    - session_and_recording_manifest
    - cleanup_readback
```

The session condition in this example is valid only after picking the exact expected behavior before running the case. Never keep "or" afterward to accept whatever outcome happened post-incident.

## 10. Business Probes and Safe Retries

### 10.1. Probes Must Check Business Outcomes

A checkout probe checks more than HTTP success. It must verify:

- Response matches the right test account and privilege scope.
- Credential or lease carries valid metadata per contract.
- Usage on the test resource succeeds appropriately.
- Audit links cleanly to the transaction.
- Secrets are never printed into reports.

Likewise, session-creation probes must confirm opening to the right target with policy-compliant recording. Deny probes must verify rejection reason; network errors are not proof policy blocked the request.

Pseudocode below illustrates collection logic, not a directly runnable program:

```text
while test_window_is_open:
    logical_operation_id = new_test_operation_id()
    start = monotonic_time()

    result = perform_documented_probe(
        operation_id = logical_operation_id,
        test_identity = dedicated_test_identity,
        test_target = dedicated_test_target
    )

    save_redacted_observation(
        operation_id = logical_operation_id,
        elapsed = monotonic_time() - start,
        transport_result = result.transport,
        business_result = result.business,
        audit_reference = result.audit_reference
    )

    wait_until_next_probe_slot()
```

Retries of the same logical operation must tie back to the same operation ID in measurement tooling. Protocols may require distinct request IDs per attempt; keep both IDs to separate one logical task from multiple transport tries.

### 10.2. Do Not Blindly Retry Side-Effecting Operations

For reads, retries may be straightforward per API contract. For rotations, grants, or session creation, resending can trigger fresh executions if the API lacks deduplication.

Handling must rest on product capabilities:

1. Use idempotency keys if APIs support them with verified semantics.
2. Query status by transaction ID when possible.
3. Reconcile vault and target states when outcomes are uncertain.
4. Retry or compensate strictly per that operation's workflow.

A client attaching a custom header creates no idempotency unless the server genuinely enforces corresponding semantics.

### 10.3. Testing Connection Pools, Caches, and Backoff

A fresh browser attempt may succeed while an application holding a connection pool still hits the failed node. Test both new clients and long-running clients, observing DNS caches, keep-alive connections, and endpoint selection.

Overly aggressive retries can trigger load spikes the moment the standby takes over. Tests should inspect retry caps, backoff, and jitter if clients support them; choose values per service contract rather than one universal formula.

## 11. Reconciling Sensitive PAM Scenarios

### 11.1. Interrupted Rotation Between Two Systems

Suppose job R-17 begins changing a test account's password. After the target changed yet before results returned, the coordinating node dies.

Client sees a timeout, yet never conclude the old password remains valid. Testers must reconcile job ID, target status, secret version, and recovery outcomes per product mechanism.

Pass criteria may include:

- System detects the uncertain transaction.
- No second worker creates a conflicting rotation.
- Reconciliation establishes one authoritative state.
- Final credential works on the test resource.
- Success status appears only with supporting evidence.
- All interventions are audited.

Never brute-force passwords to guess state. Verification must use designed methods, avoiding account lockouts or secret exposure.

### 11.2. JIT Grant Expiring While Control Plane Is Down

Prepare a short-lived grant suited to test environments, recording issue and expiration times. Inject faults so the outage spans the expiration boundary.

Distinguish three states:

- Does PAM still authorize new operations under that grant?
- How long does the target still accept the already-issued credential?
- Are active sessions terminated per policy?

A credential with remaining TTL on the target may keep working even after the control plane revoked the record. Document this trait and evaluate per design; never treat a UI "revoked" badge as proof of universal enforcement everywhere.

### 11.3. Session Gateway Lost Before Finishing Recording Upload

Create harmless markers at session start, pre-fault, and post-reconnect to cross-check recordings. Post-recovery, check persisted portions, buffered portions, and segment linkage.

If a gateway died along with memory-only buffers, tests must record the exact lost interval and score against the contract. Never mask gaps with a fresh recording file sharing the session name.

If policy mandates stopping access when recording cannot be guaranteed, verify enforcement points and stop latency. If bounded buffering is allowed, verify caps, alerts, and full-buffer behavior.

### 11.4. Old Node Returns and Runs Delayed Jobs

After clearing faults, the old node may hold stale queues, scheduled tasks, or unsynced state copies. Check whether old jobs are re-evaluated under valid authority or accidentally executed a second time.

Signals to investigate include duplicate rotations, re-executed approvals, resurrected expired grants, or audit logs showing operations with timestamps conflicting with current state.

## 12. Example Timeline Reading and Conclusion

Suppose case F02 targets checkout recovery within 60 seconds and new session creation within 90 seconds:

| Timestamp | Observation |
|---|---|
| 10:00:00 | Node A loss fault takes effect |
| 10:00:02 | First checkout probe fails |
| 10:00:04 | First new-session probe fails |
| 10:00:11 | Backend confirms new serving role |
| 10:00:18 | One checkout succeeds |
| 10:00:21 | Checkout fails again |
| 10:00:26 | Stable checkout window begins |
| 10:00:43 | Stable new-session window begins |
| 10:01:26 | 60-second checkout stability confirmed |
| 10:01:43 | 60-second new-session stability confirmed |
| 10:03:00 | Fault cleared; node A begins rejoining |
| 10:04:10 | Reconciliation finishes; backlog within thresholds |

Per case definitions:

```text
Checkout recovery = 10:00:26 - 10:00:02 = 24 seconds
New-session recovery = 10:00:43 - 10:00:04 = 39 seconds
```

Both time thresholds pass. However, suppose reconciliation discovers an expired JIT grant still permitted a new session; the case still fails access security.

Reports must also capture probe-interval error margins, stability window confirmation timestamps, and whether manual intervention occurred. Never use the isolated checkout success at 10:00:18 to report lower recovery times than reality.

## 13. Abort Conditions and Handling Failed Cases

Halt further fault injection upon encountering any agreed stop condition, such as:

- Out-of-policy privilege grant observed.
- Suspected dual components making conflicting mutations.
- Impact spreading beyond case targets or test users.
- No verified recovery path remaining.
- Approaching defined buffer/recording limits.
- Exceeding fault duration or maximum tolerable interruption.

Aborting does not mean shutting everything down or reversing blindly immediately. Coordinators must preserve evidence, return systems to safe state per runbook, and pick recovery steps suited to current state.

If data authority between two sides is unclear, never merge them or force-promote just to recover quickly. Preserve evidence and follow architectural reconciliation/DR workflows. Resetting data or replacing cluster members is a separate recovery operation, not a way to "fix" a test verdict.

Failed cases should yield concrete actions: fixing readiness, adding rotation reconciliation, tuning retries, changing fault domains, or adjusting session contracts. Re-run the exact same case after changes before expanding to combined faults.

## 14. Common Test Design Mistakes

| Practice | Why Conclusions Fall Short | Improvement |
|---|---|---|
| Opening login page only | Leaves authz and real targets untested | Use business probes through standard access paths |
| Testing planned stops only | Misses mid-write state or abrupt disconnects | Add dedicated abrupt-fault cases |
| Testing authorized accounts only | Misses fail-open flaws | Run deny probes throughout the test |
| Reading active/standby labels only | Displayed roles do not prove serving paths and authority | Cross-check clients, backends, and targets |
| Resending rotations on every timeout | Can change credentials again | Query or reconcile uncertain transactions |
| Measuring API post-switchover only | Sessions and recordings may be lost | Evaluate control plane and data plane separately |
| Treating missing logs as no action | Missing observation does not prove non-occurrence | Cross-check sources; mark inconclusive |
| Testing tiny load and generalizing | Unclear if standby survives recovery load | Run representative load and monitor backlogs |
| Lowering quorum manually to pass | Alters system safety model | Test exact designed fault-tolerance limits |
| Stopping the moment old node boots | Misses duplicate jobs and stale state | Monitor rejoin phase and final reconciliation |
| Auto-failback immediately | Causes oscillation and extra outages | Run failback as a separate conditional case |

## 15. Result Report Template

A useful report enables others to verify conclusions without asking the test runner follow-up questions.

```text
TEST_ID:
ENVIRONMENT:
CONFIGURATION_VERSION:
FAULT_TARGET_AND_METHOD:
EXECUTION_WINDOW:
WORKLOAD_AND_PROBE_INTERVALS:

BASELINE_RESULT:
IMPACT_TIME_PER_FLOW:
STABLE_RECOVERY_TIME_PER_FLOW:
RECOVERY_DURATION_PER_FLOW:
MEASUREMENT_UNCERTAINTY:
MANUAL_INTERVENTIONS:

ROLE_AND_FENCING_EVIDENCE:
AUTHORIZATION_INVARIANTS:
CREDENTIAL_RECONCILIATION:
JIT_AND_REVOCATION_RESULT:
EXISTING_SESSION_RESULT:
AUDIT_AND_RECORDING_RESULT:
OLD_NODE_REJOIN_RESULT:

ABORT_OR_ROLLBACK_ACTIONS:
CLEANUP_RESULT:
EVIDENCE_REFERENCES:
RESULT_PER_ACCEPTANCE_CRITERION:
UNRESOLVED_ITEMS:
OVERALL_RESULT:
```

Evidence references should point to redacted artifacts with proper access controls. For audit/recording, store IDs and integrity proofs if supported. Never put secrets, access tokens, or emergency credentials into reports.

Distinguish three verdicts:

- **Pass:** sufficient evidence across all mandatory criteria within case scope.
- **Fail:** at least one criterion violation observed.
- **Inconclusive:** missing data, injected fault never took effect, or invalid baseline.

"Inconclusive" is not "conditional pass." It signals additional measurement or re-running the case is required.

## 16. Practice Exercise and Self-Check Questions

### Practice Exercise

Design a test case in a test environment with one access endpoint, a redundant PAM cluster, and one dedicated target resource:

1. Identify which components can switch roles and which dependencies are shared.
2. Write four invariants: unauthorized denial, credential state preservation, JIT expiration, and audit traceability.
3. Pick one abrupt fault against an active serving component with a time limit.
4. Run concurrently an authorized probe, a denied probe, and an active session.
5. Record timelines from client, PAM, and target perspectives.
6. Reconcile acknowledged transactions and transactions in flight at fault time.
7. Clear the fault, verify the returning node, and finish cleanup.
8. Score each criterion using concrete evidence.

You do not need to start with multi-fault chaos. A simple case measuring permissions, credentials, sessions, and audit thoroughly is worth more than a large drill that cannot be reconciled.

### Self-Check Questions

**1. Why does one successful checkout after a failure not prove recovery?**

Because an isolated success can alternate with failures; tests need a stability window and must check business flows, permissions, and data state.

**2. Can a rotation timeout be replayed immediately?**

Cannot conclude from timeout alone. The operation may have already changed the credential on target. Query or reconcile by ID and supported deduplication mechanisms.

**3. If losing a gateway disconnects sessions, is failover always a failure?**

No. Verdict depends on the architecture's contract. If design mandates controlled disconnect, recording traceability, and policy-compliant reconnection, evaluate against those criteria.

**4. If service recovers within RTO yet grants wrong access, did it pass?**

No. Availability and safety invariants are independent criteria; both must pass.

**5. Why inspect after the old node returns?**

Because the old node may carry stale state, connections, and delayed jobs. Rejoin can trigger duplicate execution, stale reads, or role oscillation.

**6. Must a total quorum-loss test automatically self-recover?**

No. Exceeding fault tolerance may properly result in safe write halting and transitioning to designed recovery procedures. Never tweak quorum arbitrarily to turn it into a passing failover.
