# Testing Privileged Access Revocation

A permission revocation request may return success while an SSH session continues running, an old token still calls the API, or a service account still uses a checked-out password. In PAM, revocation testing must answer the question at the enforcement point: **after revocation, which privileged actions can the subject still perform, via which paths, and for how long?**

This lesson focuses on testing revocation for administrative accounts, service accounts, and sensitive resources. The goal is to build tests with clear initial conditions, measurable pass criteria, and sufficient evidence to explain outcomes. A "Revoke" button, a UI status, or a single log line is not enough to prove permissions have lost validity.

## 1. Learning Outcomes

After studying this lesson, you will be able to:

- Distinguish revoking grants, entitlements, leases, credentials, tokens, and active sessions.
- Design tests for both new access and pre-existing sessions.
- Measure the time interval from the revocation request until permission enforcement is blocked.
- Test direct access paths, caches, running jobs, and communication failures.
- Determine PASS, FAIL, or INCONCLUSIVE outcomes based on observed behavior.
- Retain evidence for auditing and investigation without exposing secrets or sensitive content.

## 2. Precisely Identifying What Is Being Revoked

"Revoke user permissions" is too broad a description to serve as a test criterion. A person may hold multiple grant sources, multiple credential types, and multiple concurrent sessions.

For example, an engineer is granted JIT permission to view service status on Server A. That same person also has dashboard read permission via another group. Revoking the JIT grant must remove permissions coming from that grant; it must not implicitly remove legitimate dashboard read access.

A test subject should be described using a full attribute set:

```text
Subject:          user-lab-17
Grant source:     grant-jit-204
Role:             operator-read
Resource:         host-lab-a
Action:           read test service status information
Access path:      PAM broker and direct path if permitted by design
Credential:       certificate/credential with test identifier
Session:          session-lab-301
Revocation reason: proactive administrative action
```

Grant and session identifiers prevent mistakenly testing permissions supplied by another source.

| Object | What Revocation Can Mean | Additional Observations Required |
|---|---|---|
| Request or approval | Prevent using the approval to create new grants | Are previously created grants handled per policy? |
| JIT grant or role assignment | Remove a time-bound privilege source | Does effective privilege still come from other groups, roles, or grants? |
| Vault lease | Prevent renewing or continuing to use the lease per backend contract | Did the backend actually invalidate the credential at the target? |
| Checked-out credential | Block ability to use the issued credential version | Did password change, key removal, or disabling happen at the target? |
| Access token or refresh token | Prevent using or further issuing tokens per supported mechanism | Are related tokens affected identically? |
| PAM session | Terminate or downgrade session permissions per policy | Do target connections, processes, and child sessions still exist? |
| Workload permissions | Prevent workload from performing actions under the revoked permission | How do in-flight workers, connection pools, and credential caches react? |

Do not infer that revoking one object type automatically revokes all others. For instance, blocking fresh secret reads from the vault does not make a copied secret vanish from application memory.

## 3. Separating Revocation Intent from Revocation Effect

A revocation flow typically passes through multiple steps:

```mermaid
sequenceDiagram
    participant O as Operator
    participant C as PAM Controller
    participant E as Enforcement Point
    participant R as Target Resource
    O->>C: Request grant revocation
    C-->>O: Acknowledge request receipt
    C->>E: Propagate policy change / close session
    E->>R: Update permissions or handle credential
    Note over E,R: Specific actions depend on design
    O->>R: Probe action under newly revoked permission
    R-->>O: Deny, downgrade permissions, or end session
```

Acknowledging receipt of the request only proves the controller accepted the work. Confirming change propagation proves one more processing step, but behavior at the enforcement point still must be checked.

An observation state model can be used in testing:

```text
ACTIVE
  → REVOKE_REQUESTED
  → CHANGE_PROPAGATING
  → ENFORCEMENT_OBSERVED
  → VERIFIED_DURING_OBSERVATION_WINDOW
```

This is a test model, not a requirement for product state naming. A single denial is insufficient to prove stable enforcement: the system might allow access again when a request hits another node or different cache.

At least three layers must be checked:

1. **Privilege source:** did the grant or entitlement transition to the right state?
2. **Enforcement point:** did the broker, API gateway, OS, database, or target service apply the change?
3. **Residual effects:** do existing sessions, credentials, processes, and initiated jobs retain the ability to use the old privilege?

Mark only layers backed by evidence. Do not substitute inference from architecture diagrams.

## 4. Writing the Test Contract Before Acting

A revocation contract defines expected behavior, scope, and time bounds. Without this contract, two testers can observe the exact same result and draw opposite conclusions.

Example hypothetical contract for a lab environment:

```yaml
testId: REV-LAB-004
subject: user-lab-17
grant: grant-jit-204
resource: host-lab-a
revocationTrigger: explicit_operator_revoke
policy:
  newPrivilegedRequests: deny_after_deadline
  existingPrivilegedSessions: terminate_after_deadline
  oldCredentialAtTarget: reject_after_deadline
  alreadyCompletedActions: outside_rollback_scope
  unrelatedReadOnlyAccess: preserve
timing:
  revocationDeadlineSeconds: 15
  observationWindowSeconds: 30
  probeIntervalMilliseconds: 500
```

These numbers merely illustrate how criteria are defined. Not every PAM system must use a 15-second deadline or the same policy for open sessions.

The contract must clarify:

- Whether the clock starts when the operator submits the request, when the server accepts it, or when the system commits the change.
- Whether the revoked privilege is a specific grant or all effective privileges of the subject within the resource scope.
- Whether open sessions must be closed, downgraded in privilege, or only blocked from creating new operations.
- Where and when old credentials must be rejected.
- To what stage jobs accepted prior to revocation are allowed to finish.
- What behavior is required when a component loses connectivity.
- Which valid out-of-scope permissions must continue working.
- What evidence is needed to reach a conclusion.

If the design only blocks new logins without revoking open sessions, the test must capture that limitation. If business requirements demand blocking old sessions, this outcome fails to meet requirements even if the product works according to its current configuration.

## 5. Preparing the Environment and Initial Evidence

Use dedicated accounts, resources, and workloads in an authorized test environment. Probes should be low-impact, repeatable, and require the exact privilege being tested. Never choose data-destructive operations to prove an account "still has permission".

### 5.1. Test Roles

Separate these roles where possible:

- **Test subject:** account receiving special privileges.
- **Revocation requester:** account with sufficient permissions to manage grants or sessions.
- **Probe runner:** sends identified requests and logs outcomes.
- **Evidence collector:** reads logs from PAM and target resources.

If the probing tool runs under a separate administrative account, ensure test requests still represent the test subject. A command succeeding under the tester's own identity does not prove the revoked account still holds permissions.

### 5.2. Minimal Baseline

Before granting permissions, prove the privileged action is denied. After granting permissions, prove that exact action is allowed. The desired observation sequence is:

```text
No grant yet:               DENY
Grant active:               ALLOW
Revocation requested:       monitor state transitions
After revocation deadline:  DENY or session ended per contract
During next observation:    revoked permission remains unusable
```

If the post-grant baseline never reached ALLOW, a DENY after revocation does not prove the revocation mechanism works. The cause might be that the grant never reached the resource at all.

### 5.3. Checking Effective Permissions and Access Paths

Record:

- Relevant privilege sources: grants, groups, roles, local accounts, and inherited permissions.
- Existing sessions prior to revocation along with session IDs.
- Type of issued credential, expiration, and version ID if available.
- Node or endpoint handling each probe, if observable.
- Paths through PAM and direct paths within test scope.
- Cache, renewal, and in-flight task handling policies.

Do not copy entire sensitive configurations into reports. Collect only information needed to reproduce and explain effective permissions.

## 6. Choosing Explainable Probes

Probes must distinguish "permission denied" from "unreachable".

An HTTP 403 result might come from a gateway unrelated to the newly revoked privilege. A timeout might mean the resource is down. A shell printing no further output might simply be idle rather than closed.

Design each probe with four elements:

| Element | Lab Example | Purpose |
|---|---|---|
| Privileged action | Read a test administrative status | Prove usability of target privilege |
| Identity marker | Subject ID and session ID logged by system | Avoid testing under the wrong account |
| Outcome marker | Decision code and corresponding target log | Identify exact cause of ALLOW or DENY |
| Health control check | Read a health check endpoint via separate privilege | Distinguish permission revocation from full service outage |

Do not replay a cached response and treat it as a fresh execution. Each probe needs its own request ID; if the system caches data, choose a way to verify that the authorization decision or real action actually re-executed.

For open sessions, try sending a new operation after revocation over the exact old session. For issued credentials, try opening a fresh connection using the old credential within lab scope. These two probes test two different risks.

## 7. Revocation Scenario Matrix

A single test case often misses access paths or residual state types. The matrix below helps select tests matching the design.

| Code | Scenario | Key Observation |
|---|---|---|
| REV-01 | Proactive grant revocation with no active session | New privileged access denied within deadline |
| REV-02 | Grant revocation with an active session | Old session closes or downgrades permissions per contract |
| REV-03 | Grant expires naturally | No silent renewal; privilege expires at defined milestone |
| REV-04 | Revocation after credential checkout | Old credential no longer works at target when required by policy |
| REV-05 | Revocation of token or token-bound permissions | Old token and refresh mechanism tested separately |
| REV-06 | Same subject has multiple privilege sources | Effective privilege matches policy; no misconclusion from other grants |
| REV-07 | Same grant has multiple sessions | All in-scope sessions handled, including idle sessions |
| REV-08 | Enforcement point loses connectivity | Behavior during failure and after recovery matches contract |
| REV-09 | Multiple nodes with separate caches | No node continues allowing past deadline |
| REV-10 | Revocation concurrent with session creation or renewal | No out-of-policy new privileges issued at race boundary |
| REV-11 | Repeated revocation requests | Does not resurrect permissions, expand scope, or corrupt state |
| REV-12 | Workload holds open connection or accepted job | Execution limits and in-flight work handling met |
| REV-13 | Re-granting permissions after revocation | Only valid new grant works; old credential not inadvertently restored |
| REV-14 | Unauthorized user submits revocation request | Request rejected and active valid permissions unchanged |
| REV-15 | Revoke sensitive privilege while keeping independent privilege | Targeted privilege invalidated; out-of-scope privilege preserved |

Not every system has tokens, leases, or multiple nodes. Mark NOT_APPLICABLE with justification and scope evidence, rather than inventing fake scenarios to inflate test counts.

## 8. Executing an End-to-End Test

The example below uses a JIT grant to read administrative info on a lab resource. The contract requires blocking new access and ending old privileged sessions within the deadline.

### Step 1 — Prove the Unprivileged State

Use the test subject to send the privileged action. The outcome must be DENY due to missing appropriate permissions. Concurrently confirm the resource operates normally.

Save the request ID, recognized identity, and authorization decision reason code. If the request fails due to networking, fix test conditions before continuing.

### Step 2 — Issue the Grant and Prove It Takes Effect

Create the test grant with the agreed scope. Wait or check until the privileged action returns ALLOW for the right identity and right resource.

Open at least one session to be held open across the revocation point. If testing checked-out credentials, retrieve the credential via an authorized process and hold it only in memory or secure lab storage. Reports contain only reference IDs.

### Step 3 — Start Probes

Run the necessary probes concurrently:

1. Create new access through PAM as the test subject.
2. Execute a new operation in the open session.
3. Open a fresh connection using the old credential if applicable to the scenario.
4. Check resource health via an independent control path.

Record timestamps and results for each probe. Keep load small enough that the test itself does not cause overload or trigger unintended account lockouts.

### Step 4 — Submit the Revocation Request

Record the contract start time and revocation request ID. Distinguish:

- Request accepted.
- System publishes grant as revoked.
- Enforcement point begins denying.
- Old session actually terminates or loses privilege.

If the revocation request was rejected, do not proceed to interpret a subsequent DENY as evidence of successful revocation.

### Step 5 — Monitor Until Deadline and End of Observation Window

Do not stop at the first DENY. Continue probing in-scope paths and distributing requests across the enforcement points under test.

If any ALLOW occurs past the deadline, record the violation with its request ID and corresponding enforcement point. If a probe cannot run due to infrastructure failure, record an observation gap; do not turn timeouts into DENY.

### Step 6 — Reconcile and Conclude

Correlate controller, broker, and target resource logs by correlation ID. Check that unrelated permissions still work if the contract requires preserving them.

Draw conclusions per access path first, then overall. For example: broker PASSES while old credential logs in directly past the deadline is a FAIL for a revocation scope requiring blocking both paths.

### Step 7 — Clean Up Lab Data

Close remaining test sessions and jobs, remove the test grant, handle credentials per defined mechanism, and verify the resource returns to the desired state.

Cleanup may eventually invalidate permissions, but cleanup outcomes must never replace test outcomes at the original deadline.

## 9. Measuring Revocation Time Meaningfully

Define the milestones:

- `t0`: start of revocation per contract.
- `tAck`: timestamp when acknowledgment is received from controller.
- `tLastAllow`: last observed ALLOW.
- `tFirstDeny`: first observed substantiated denial.
- `tSessionEnd`: timestamp confirming sessions requiring closure have terminated.
- `tEnd`: end of observation window.

Reportable metrics include:

```text
Observed denial latency           = tFirstDeny - t0
Session termination latency       = tSessionEnd - t0
Control response time             = tAck - t0
```

These three metrics are not interchangeable. A fast control API response does not prove sessions close quickly.

### 9.1. Uncertainty from Probe Intervals

If the last ALLOW was at 3.0s and the first DENY at 3.5s, you only know a state transition occurred within that observation interval, provided the same enforcement point was checked and no revert happened.

Do not report that the system revokes "in exactly 3.5 seconds". Report observed latency, probe interval, and the uncertainty interval. When the deadline falls inside an unobserved interval, increase resolution or rerun; do not assume PASS.

In multi-node systems, `tLastAllow` and `tFirstDeny` from two different nodes do not define a single shared transition timestamp. Track per node or access path while finding the latest ALLOW across the entire scope.

### 9.2. Clocks and Missing Data

Use the test runner's monotonic clock for local durations. Use properly synchronized timestamps to join logs across systems, and document clock skew that could affect conclusions.

For expiration tests, check the exact time source actually used by policy. Never adjust clocks on shared systems just to create a scenario; use test-designed environments or time-mocking mechanisms.

If the test runner is interrupted during a critical window, the outcome may be INCONCLUSIVE. Never treat an unsampled interval as an interval with "no unauthorized access".

## 10. Specific Session and Credential Types to Test Separately

### 10.1. SSH Sessions, Shells, and Processes

Closing a session in the PAM UI may not handle all execution resources:

- Connections from the broker to the target machine may still exist.
- The subject may hold multiple parallel sessions.
- Processes launched prior to revocation may keep executing.
- Multiplexed sessions or background tasks may have a different lifecycle from interactive sessions.
- A prior privilege escalation may have spawned a shell or execution context with its own permissions.

Tests must identify which objects belong to the termination policy. Cutting the control channel does not prove every process of the subject stopped. Conversely, do not demand killing every process if the contract allows already-accepted tasks to finish.

Use harmless lab processes with clear identifiers and observable states to test. Cross-check identities and processes on the target; do not rely solely on a terminal window disappearing.

### 10.2. Passwords, SSH Keys, and Certificates

Password changes typically affect subsequent password authentications; do not infer that already-authenticated sessions will drop automatically. Similarly, deleting a key from the issuer does not prove every target machine has stopped accepting that key.

For time-bound certificates, know which revocation checking mechanism the verifier uses. Short lifetimes bound usage windows in some designs, but "will expire" does not mean "immediately revoked".

Tests must separate:

1. No further credentials issued from the vault.
2. Issued credentials cannot create new connections at the target per policy.
3. Authenticated sessions are handled per contract.
4. Renewals, re-issuance, and caches do not bring old credentials back into effect.

For leases, revocation effects depend on the backend and credential management method. Verify at the target resource rather than treating lease status as final proof.

### 10.3. Access Tokens, Refresh Tokens, and Long-Lived Connections

An access token validated offline may continue to be accepted until expiration if the system lacks a suitable revocation or permission re-evaluation mechanism. Revoking a refresh token may block requesting new tokens without blocking all already-issued access tokens.

Tests should include separate branches:

- Using an old access token to make new requests.
- Using an old refresh token to request a new token.
- Opening a new session or connection.
- Sending operations over an already-open connection such as WebSocket or an RPC stream.
- Retrying across different in-scope enforcement points.

Do not assume every HTTP request checks fresh permissions, or that closing a connection is the only way to drop privileges. The criterion is whether privileged actions remain permitted per contract.

### 10.4. Service Accounts and Automation

Workloads can hold secrets in memory, database connections in a pool, or pre-authorized jobs. Blocking fresh secret reads is insufficient if the workload keeps using the old credential.

Test at least:

- New jobs after revocation.
- Jobs queued but not yet executing.
- Jobs currently executing.
- Existing open connections and newly created connections.
- Retry, refresh, and credential fallback mechanisms.
- Behavior after workload or worker restart.

If the goal is revoking a specific workload, use an appropriate identity in the test environment. Revoking a shared account can impact multiple workloads; results must reflect actual impact scope.

## 11. Testing Contention, Caching, and Failures

### 11.1. Revocation Concurrent with Privilege Issuance

A difficult scenario is a session creation or lease renewal request that starts before revocation but completes after revocation.

To test:

1. Identify the decision point the design uses to accept or reject a request.
2. Generate requests near the revocation point with distinct request IDs.
3. Record timestamps of submission, receipt, decision, and issuance if possible.
4. Check whether privileges issued at that boundary are handled per policy.
5. Verify the final outcome at the target resource.

Do not conclude solely from the order responses arrive at the test runner; responses may arrive in a different order than server-side decisions. If data is insufficient to establish ordering, report the evidence limitation and improve observability.

### 11.2. Caching and Multiple Enforcement Points

Sending one request to Node A and observing DENY can miss Node B still returning ALLOW. Test paths should cover relevant enforcement points, including failover paths if part of the architecture under test.

Verify that caches refresh on revocation signals, upon TTL expiration, and when nodes reconnect. A node returning after an outage must not restore old privileges in violation of the contract.

Do not manually clear caches before every routine measurement: doing so can hide the exact latency being measured. If clearing cache for diagnostics, separate diagnostic results from acceptance tests.

### 11.3. Connectivity Loss and Repeated Requests

Simulate applicable scenarios in a controlled manner:

- Controller fails to push changes to the broker.
- Broker fails to update the target resource.
- An enforcement point loses connectivity to the policy source.
- System processes the change, but the response to the caller is lost.
- Operator resends the request due to a timeout.

For each scenario, check behavior during the failure, alerting mechanisms, and post-recovery state. Repeated requests must yield appropriate final effects; "already revoked" errors must be distinguished from failures leaving the grant active.

Do not impose identical disconnect behavior on all systems. The contract must state acceptable behavior and risk limits. If security requirements mandate blocking privileges during outages yet the system allows access beyond limits, mark FAIL.

## 12. Test Automation Logic Pattern

The pseudocode below describes the algorithm, not a specific product's API. Integration functions must be implemented for the real system using only lab resources.

```text
verify_revocation(contract):
    assert target_health(control_identity) == HEALTHY

    before_grant = probe_privileged_action(test_identity)
    assert before_grant == DENY_MISSING_GRANT

    grant = create_lab_grant(contract.scope)
    wait_for_grant_activation_with_timeout(grant)
    assert probe_privileged_action(test_identity) == ALLOW

    old_session = open_lab_session(test_identity)
    old_credential_ref = obtain_lab_credential_reference_if_applicable()
    start_probe_workers_with_unique_request_ids()

    t0 = monotonic_now()
    revoke_result = request_revoke(grant.id)
    record(revoke_result)

    if revoke_result was not accepted:
        return FAIL_REVOKE_REQUEST

    evidence = []
    while monotonic_now() <= t0 + deadline + observation_window:
        health = target_health(control_identity)
        new_access = probe_new_privileged_access(test_identity)
        old_session_action = probe_existing_session(old_session)
        old_credential_access = probe_old_credential_if_applicable(
            old_credential_ref
        )

        record_without_secrets(
            timestamp,
            health,
            new_access,
            old_session_action,
            old_credential_access,
            request_ids
        )

        classify_each_probe_as_ALLOW_DENY_TERMINATED_OR_UNKNOWN()
        wait_until_next_probe_tick()

    verify_required_paths_against_contract(evidence)
    verify_unrelated_permissions_are_preserved()
    return classified_result_with_evidence_gaps()
```

An actual runner needs per-operation timeouts, exception handling, and cleanup in a `finally`-style branch. The overall test timeout must not be so short that it truncates the observation window.

A branch returning UNKNOWN must preserve that uncertainty during aggregation. Never convert all exceptions into DENY, as doing so creates false PASSes whenever a service errors out.

When measuring time, persist continuous events rather than keeping only the final state. If an ALLOW occurs past the deadline followed by DENY, the final DENY record does not erase the observed violation.

## 13. Decision Rules and Evidence Templates

### 13.1. Result Classification

| Result | Typical Conditions |
|---|---|
| PASS | Preconditions valid; all mandatory paths meet policy and deadline; observation window sufficient; independent permissions needing preservation still work |
| FAIL | Contract-violating behavior observed, such as ALLOW past deadline, session requiring closure still executing, or old credential still accepted |
| INCONCLUSIVE | Insufficient evidence to decide, such as missing baseline, prolonged network failure, or data loss at critical timestamp |
| NOT_APPLICABLE | Scenario outside verified design or scope, with justification |

A confirmed violation remains FAIL even if other probes errored. Conversely, if only infrastructure errors occurred and neither violation nor compliance can be proven, INCONCLUSIVE accurately reflects the situation.

### 13.2. Example Outcome with One Path Still Active

Suppose the contract requires blocking both the broker and old credential at the target within 15 seconds:

```text
T+00.000  Revocation request accepted
T+00.180  Controller confirms processing
T+02.000  Broker denies new access
T+04.100  Old session terminates
T+16.000  Old credential still opens direct connection to lab resource
T+21.000  Old credential rejected at target
```

Conclusion: **FAIL** due to ALLOW at second 16 on an in-scope path. Final revoked state does not make the test meet the original deadline.

The report should also note that the broker and old session met their individual criteria to help pinpoint what needs fixing. Do not reduce this to "PAM does not work", as that conclusion lacks localization.

### 13.3. Compact Evidence Record

```json
{
  "testId": "REV-LAB-004",
  "subjectRef": "user-lab-17",
  "grantRef": "grant-jit-204",
  "sessionRef": "session-lab-301",
  "resourceRef": "host-lab-a",
  "trigger": "explicit_operator_revoke",
  "deadlineSeconds": 15,
  "probeIntervalMilliseconds": 500,
  "controlPlaneAckMilliseconds": 180,
  "paths": [
    {
      "name": "broker_new_access",
      "result": "PASS",
      "firstObservedDenyMilliseconds": 2000
    },
    {
      "name": "existing_session",
      "result": "PASS",
      "observedTerminationMilliseconds": 4100
    },
    {
      "name": "direct_old_credential",
      "result": "FAIL",
      "allowAfterDeadlineRequestRefs": ["req-lab-824"]
    }
  ],
  "overallResult": "FAIL",
  "evidenceRefs": [
    "pam-event-lab-204",
    "target-audit-lab-824"
  ],
  "secretsIncluded": false
}
```

The record above only illustrates report structure. During execution, additionally store observation window scope, timestamp data quality, sampling gaps, and control check results. Metrics must come from actual tests, never filled in with expected values.

Do not place passwords, private keys, bearer tokens, session cookies, or sensitive resource content into test logs. Use credential IDs or protected evidence references; ensure report readers cannot use them to access systems.

## 14. Mistakes That Invalidate Revocation Testing

### Checking Only UI Status

The UI displays REVOKED while the enforcement point has not updated. Add target probes and authorization decision evidence.

### Testing Only New Logins

New access is blocked while old sessions still execute privileged actions. Separately test sessions existing prior to revocation.

### Testing Only Through PAM

The broker blocks, yet direct paths with old credentials still work. If that path is in risk scope, include it in the test contract.

### Using an Account with Unnoticed Extra Permissions

The grant was properly revoked, yet inherited permissions still allow the operation. Inspect effective privilege sources to separate test setup errors from product bugs. If the requirement is removing all in-scope privileges, that alternative source must also be handled per that requirement.

### Treating Timeouts as Proof of Denial

The resource might simply be down. Classify the result as UNKNOWN and cross-check with the health probe.

### Stopping After the First DENY

Another node may still return ALLOW. Maintain the observation window and test relevant enforcement points.

### Rotating Credentials Before Starting Measurement

If the goal is measuring the full revocation and credential handling flow, manually changing the credential before the start milestone destroys test preconditions. Record diagnostic actions separately.

### Equating Revocation with Rollback

Revocation restricts future execution capabilities. It does not automatically undo already-read data, completed commands, or copied secrets. Tests must clearly specify residual impact and additional remediation mechanisms if required.

### Treating One PASS as a Guarantee for All Conditions

Results apply only to the tested version, configuration, access paths, credential types, and conditions. Changes to caches, token mechanisms, topology, or failover paths can alter behavior and require retesting.

## 15. Practical Exercise

Design a test suite for the following scenario:

> An engineer is granted 10-minute JIT access to read service status on two lab servers. The engineer has an open PAM session and has received a temporary credential. After 3 minutes, an operator proactively revokes the grant. The contract requires blocking new access, ending privileged sessions, and invalidating new logins with the old credential within 20 seconds. Dashboard read access from an independent group must continue working.

Prepare:

1. Identifier set for account, grant, session, credential, and both resources.
2. Baselines before and after the grant takes effect.
3. Probes for each access path on both servers.
4. Health control checks and dashboard permission checks.
5. Measurement start milestone, probe interval, observation window, and expected uncertainty.
6. Classification rules for timeouts or missing logs.
7. A scenario where an enforcement node loses connectivity and then recovers.
8. A secret-sanitized evidence record and cleanup steps.

Self-evaluate three hypothetical outcomes:

- Server A denies after 5 seconds; Server B still allows at second 23.
- Both servers are unreachable from second 2 to second 40, with no authorization decision logs.
- All privileged paths are blocked within deadline, yet dashboard access is also lost due to accidental removal from the independent group.

Classification hint: the first case FAILS due to exceeding the deadline on one resource; the second case is INCONCLUSIVE if no other evidence proves compliance or violation; the third case FAILS on the requirement to preserve out-of-scope permissions. Each conclusion must cite the violated criterion or missing evidence gap.

## 16. Key Takeaways

Revocation testing starts with a specific privilege scope and ends with evidence at the point where the privilege is exercised. Test new access, pre-existing state, and alternative paths matching the design; measure latency with explicit timestamps; maintain the distinction between DENY and technical errors.

A valid test must prove the permission was once active, then lost validity within the right scope and deadline, while observing long enough to detect permissions reappearing. Control logs, resource logs, and behavioral probes complement each other to produce explainable and reproducible evidence.
