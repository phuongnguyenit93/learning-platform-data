# Testing Privileged Credential Checkout

## 1. Checkout Must Be Tested as an Authorization Granting Transaction

In a Privileged Access Management (PAM) system, **checkout** is the operation of requesting to use a credential or an access privilege managed by PAM. A credential may be an administrative account password, an SSH key, or authentication material for a service account. Some solutions deliver the credential to the user; others only grant an access session and inject the credential into the connection to the target system themselves.

This lesson focuses on testing checkout under a model where a request produces a **lease**: a usage grant record containing a principal, resource, scope, and expiration. Object names, states, and APIs in the examples are illustrative conventions, not a universal interface across all PAM products.

A "checkout succeeded" response does not prove security controls. Testers must be able to answer:

- Who was granted permission, for which account and target system?
- Were MFA, approval, justification, and ticket conditions enforced properly?
- Did the user receive exact least privilege for the exact permitted duration?
- Did denied requests genuinely produce no credential or access session?
- Upon check-in or expiration, are new usages revoked and are credentials handled according to policy?
- Is there sufficient evidence for traceability without placing secrets into reports?

Checkout sits directly on the access path to sensitive infrastructure. Therefore, a good test plan must verify **legitimate operational capability**, **denial of invalid access**, and **state recovery when transactions fail**.

## 2. Distinguishing Checkout, Secret Reading, and Session Opening

Do not write the same set of criteria for every PAM access mechanism.

| Mechanism | What the User Receives | Testing Focus |
| --- | --- | --- |
| Checkout with secret display | Credential and usage grant per policy | View permission, view count, lease, check-in, rotation, and whether old credential still works |
| Checkout via brokered session | Entry into a session; user need not see credential | Correct target account, credential hiding, lease binding to session, and direct access path control |
| Secret retrieval via API for workloads | Credential or token for programmatic use | Workload identity, resource scope, duration, retry handling, and avoiding secret logging |
| JIT privilege grant to personal account | Time-bound permission or role | Effective permissions on target system, expiration time, revocation, and propagation delay |

A secret-reading API does not automatically become an exclusive checkout mechanism. Conversely, a checkout with a lease does not automatically invalidate a static password when the lease expires.

Clearly identify **what the product actually controls**. If a password has been disclosed, PAM cannot make the user "forget" that password. To prevent reuse, the system needs mechanisms such as target-verified rotation, appropriate account disabling, short-lived credentials, or restricting all access paths through a policy enforcement point.

This is a key point when designing expectations: do not take a "lease expired" status in the UI as the sole evidence that all access has disappeared.

## 3. Defining the Test Contract Before Execution

Every test case must have a policy serving as the baseline for expected outcomes. Do not draw false conclusions merely because a product does not perform a behavior that was never required.

A checkout contract can be written as follows:

```yaml
# Simulated policy for test design; not a product configuration.
resource: lab-linux-admin
principal_group: lab-operators
credential_delivery: brokered
approval_required: true
approval_scope:
  target: lab-linux-admin
  action: open-admin-session
mfa_required: true
requested_duration_limit_seconds: 600
exclusive_checkout: true
exclusive_scope: managed-account
renewal_allowed: false
checkin_action:
  deny_new_use: true
  terminate_active_session: true
  rotate_credential: true
expiry_action:
  deny_new_use: true
  terminate_active_session: true
  rotate_credential: true
```

This example assumes the lab environment requires session termination and rotation when the lease ends. Other environments might allow active sessions to finish or not use rotation for that credential type. In such cases, adjust the criteria accordingly rather than silently applying the example's policy.

Alongside the policy, explicitly document:

- Definition of "success": lease created only, ready for use, or session opened?
- Which event starts the timer: request submission, approval, or credential readiness?
- Scope of exclusivity: target account, specific credential, or a session type?
- Acceptable latency for revoking permissions in PAM and the target system.
- How active sessions are handled upon expiration.
- Conditions under which renewal is allowed and whether re-approval is required.
- How rotation completion is confirmed, along with behavior when rotation fails.
- Which emergency mechanisms are permitted and how they are distinguished from standard flows.

Values such as a 600-second duration or latency limits are lab test data, not default numbers for every organization.

## 4. Lifecycle Model for Deriving Tests

The state model below can be used to enumerate paths requiring testing:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Denied: Conditions not met
    Requested --> PendingApproval: Approval required
    PendingApproval --> Denied: Rejected or expired
    PendingApproval --> Provisioning: Valid approval
    Requested --> Provisioning: No approval required
    Provisioning --> Active: Credential or session ready
    Provisioning --> ReconciliationRequired: Error may have caused side effects
    Active --> Ending: Check-in, expiration, or revocation
    Ending --> Closed: Termination obligations completed
    Ending --> ReconciliationRequired: Revocation or rotation failed
    ReconciliationRequired --> Closed: Reconciled and recovered
    Denied --> [*]
    Closed --> [*]
```

This is a test model; product UIs are not required to have identical labels. Some systems separate approval, lease, session, and rotation states.

The purpose of the model is to avoid overlooking intermediate states:

- Approval exists, but no lease yet.
- Lease exists, but connection has not been received.
- Target system opened a session while the client timed out.
- Lease closed, but rotation has not completed.
- Rotation succeeded on the target, but the vault has not yet updated the new credential version.

Do not collapse these scenarios into a simple pass/fail flag. Intermediate states are often where orphaned permissions, desynchronized credentials, or permanently held exclusive locks originate.

## 5. Invariants to Protect

Invariants are conditions that must always hold within the chosen policy scope, even during retries, concurrent access, or dependency failures.

### 5.1. Identity and Scope

A lease must bind to the exact authenticated principal and exact approved resource. A user must not be able to swap the target account or use another person's lease ID to retrieve a credential.

Principal information sent by the client in the request payload must not independently determine identity. Test expectations must rely on the login session or workload identity verified by the system.

### 5.2. Least Privilege

A successful checkout for a lab account must not confer permission to read credentials of other accounts, modify policies, or renew without authorization.

If the mechanism supports JEA, test both permitted and out-of-scope commands. "Login succeeded" only proves successful authentication, not least privilege.

### 5.3. Per-Resource Exclusivity

If policy sets exclusive checkout for an account, at no time may the number of valid concurrent active leases for that account exceed the limit.

Exclusivity on account A does not mean every account in the vault is locked alongside it. Include a control test case confirming that another user can still check out unrelated account B.

### 5.4. Effective Termination

After check-in or expiration, opening new access must be denied within the committed time bound.

If policy requires terminating open sessions, observe state at the broker or target system. If policy only requires blocking new sessions, do not fail the test merely because an old session remains open; instead, clearly document the control's limitation.

### 5.5. Secret-Free Evidence

All test results must trace the request and decision, but must not contain passwords, private keys, access tokens, or sensitive response payloads.

Do not store even partially masked secrets if such masking still exposes unnecessary data. Lease IDs, event IDs, and test case IDs are usually sufficient to correlate evidence.

## 6. Preparing the Environment and Data

Execute test cases involving credential changes, session revocation, or fault injection in a dedicated lab environment. Do not use production break-glass accounts as test data.

A minimal dataset includes:

| Object | Role in Test |
| --- | --- |
| User A | Authorized to request checkout of lab account |
| User B | Authorized similarly to A, used for contention testing |
| User C | Validly authenticated but unauthorized to check out this resource |
| Approver D | Authorized to approve within scope, separate from requester when policy requires |
| Target Account X | Lab administrative account, rotatable and recoverable |
| Target Account Y | Independent account for checking lock scope |
| Workload W | Machine identity if API checkout is in scope |

Before a test run, confirm that account X has no active leases held by others, that vault credentials are synchronized with the target, and that log collection paths are working. If baseline preconditions fail, mark it as an **environment setup failure**, rather than attributing every failure to the checkout feature.

Synchronize clocks across PAM, the broker, and target machines within lab tolerances. Record known offsets. When measuring durations in test scripts, use a monotonic clock; when correlating across multiple systems, use timestamps in the same timezone and correlation IDs.

Do not require the test account to hold full PAM administrative privileges merely for test execution convenience. Separate permissions to submit checkouts from permissions to inspect audits, read session states, and recover lab accounts.

## 7. Core Test Matrix

The matrix below is a starting point. For each row, specify exact conditions, actions, outcomes, and evidence for the product in use.

| Code | Scenario | Primary Expected Outcome | Required Evidence |
| --- | --- | --- | --- |
| CO-01 | Valid user, sufficient MFA and approval | Grants right account for right duration | Decision, lease, principal, and target connection |
| CO-02 | Valid login but missing permissions | Denied; no credential or session granted | Audit deny and no side effects |
| CO-03 | Missing or failed MFA | Checkout does not complete | MFA check result and no usable lease |
| CO-04 | Unapproved, rejected, or expired approval | Does not pass approval gate | Approval state and checkout decision |
| CO-05 | Change resource after approval | Approval does not apply to new resource | Original request and modified request |
| CO-06 | Request duration exceeds limit | Denied or capped per published policy | Requested duration and actual duration |
| CO-07 | Two users simultaneously check out exclusive account | Only policy-allowed number of leases exist | Concurrency outcome and all involved leases |
| CO-08 | Client timeout followed by retry | No duplicate privileges beyond retry contract | Correlation ID, leases, and actual sessions |
| CO-09 | Normal check-in | Blocks new use, handles session and rotation as specified | Lease, target session, and rotation job |
| CO-10 | Expiration when user does not check in | System automatically enforces termination policy | Expiration timestamp and post-expiry state |
| CO-11 | Another user acts on A's lease | No credential disclosure or unauthorized action | Decision by principal and lease ID |
| CO-12 | Dependency failure during checkout/termination | Explicit state, no silent improper privilege grant | Dependency error, side effects, and reconciliation |

Do not merely count PASS rows. Negative cases and privilege termination cases are mandatory to prove the checkout gate genuinely controls access.

## 8. Success Case: Verifying from Decision to Target System

Example CO-01 uses User A and Account X.

### Preconditions

A has permission to request checkout of X; MFA passes per policy; D's approval is valid and bound to exact X, action, and duration. X is not locked by another lease.

### Actions

1. A submits a request with justification and a lab ticket.
2. Read the decision outcome along with the granted lease.
3. Check target account, start time, expiration time, and access mechanism.
4. Perform a harmless operation on the lab machine to confirm the effective identity.
5. Attempt a prepared out-of-scope action.
6. Check in, then verify termination obligations.

For a Linux lab machine, an identity verification command could be:

```sh
id -un
id
```

The output should correspond to the granted account or role. If the brokered session maps User A to administrative Account X, auditing must link A to the session using X; seeing only X in target logs is insufficient to attribute accountability to the requester.

Out-of-scope actions should not be destructive. Use a read-only command blocked by JEA policy or access an unauthorized lab resource. If the model lacks command control, do not invent JEA expectations; verify effective permissions under the account model in use.

If brokered mode requires hiding credentials, verify that the user does not receive the secret in responses, lease detail pages, downloadable files, or error streams. The server-side component using the credential to connect is normal; the criterion is that the credential is not exposed to user-facing surfaces outside the contract.

## 9. Testing Gates Prior to Granting Access

### 9.1. Checkout Permission Differs from Resource Visibility

User C may be able to see target machine names or account catalogs without being allowed to check them out. Try calling the checkout execution endpoint directly using C's identity rather than merely checking that a UI button is hidden.

A correct result must cover both sides:

- The system returns a denial decision per contract.
- No usable credential, active lease, or target session is inadvertently created.

HTTP status codes are only part of the evidence. Some products return HTTP success at the transport layer while the body indicates a denied state; check the corresponding business outcome.

### 9.2. Approval Must Bind to Granted Content

Test pending approvals, rejected requests, expired approvals, and revoked approvals.

After approving checkout of X for a short duration, try swapping X for Y or increasing the duration before receiving access. The prior approval must not become a blanket license for other resources.

If policy prohibits self-approval, have A attempt to approve A's own request. If approval delegation exists, add test cases checking delegation scope and expiration.

### 9.3. MFA and Login Sessions Must Be Evaluated at the Right Time

Test cases where MFA is absent, has exceeded its allowed validity window, or where the login session was revoked before checkout completed.

Policy may require fresh MFA per checkout or accept valid MFA evidence within a time window. Expected outcomes must follow that policy.

If a user is disabled after receiving a lease, this also serves as a test case for revoking existing privileges. Do not assume that blocking PAM login automatically terminates all target sessions.

### 9.4. Tickets and Justification

Test missing tickets, wrong-scope tickets, closed tickets, and empty justification if these fields are mandatory.

If PAM only records the ticket ID for audit purposes without validating its status in the change management system, accurately describe that limitation. A populated ticket field does not prove ticket validity was checked.

## 10. Testing Duration and Renewal

Durations should be tested at boundary values rather than using only a single value in the middle of the allowed range:

- Minimum valid duration.
- Value equal to the maximum limit.
- Value exceeding the limit.
- Invalid values: negative, zero, wrong type, or out of range if the API permits sending such inputs.
- Request approved near the end of the approval's validity window.
- Renewal requests before, near, and after lease expiration.

Do not rely on the client clock to determine whether a lease is still valid. Enforcement systems must use a trusted time source per their design.

For expiration cases, record at least three timestamps:

```text
T_expire    = timestamp when lease should expire
T_deny_new  = timestamp confirming new access cannot be opened
T_end_live  = timestamp when active session is terminated, if required by policy
```

Calculate the latency of blocking new access and the latency of terminating active sessions separately. Do not take a single network error as proof that access was revoked; combine PAM decisions, session state, and controlled retries.

For automated testing, observe via polling with a timeout aligned to contract limits. Do not sleep for a very long fixed duration and check only once, as that fails to measure actual latency.

If renewal is permitted, verify it does not exceed maximum total duration, does not reuse expired approvals, and does not inadvertently create additional independent leases. If renewal is prohibited, the user must go through the appropriate request flow rather than directly modifying the expiration time.

## 11. Exclusive Checkout and Concurrent Access

Contention test cases must generate genuinely overlapping requests. Sending A and then sending B afterward does not test race conditions.

One approach is to prepare two authenticated clients, have both wait at a synchronization barrier, and then send checkout requests for X simultaneously. Repeat within bounds to increase the chance of catching timing defects.

```text
A and B are both ready
          |
   Synchronization point
        /       \
checkout X   checkout X
        \       /
  Collect results and reconcile
```

If exclusivity policy allows one lease, the criterion is not simply that one client saw success. Verify that **at no point do two usable leases exist** and that two sessions are not granted in violation of policy.

Depending on the product, the losing request may be denied, queued, or returned a busy status. Accept only specified behavior; do not force every product to return the same error code.

Add variants:

1. A holds lease X, B requests X, and C requests Y.
2. A checks in at the exact moment B requests X.
3. A expires at the exact moment B requests X.
4. Rotation of X is running while B submits a new request.
5. A request is cancelled or times out while holding a processing lock.

Control case Y helps detect overly broad locks that degrade availability. Boundary cases around check-in, expiration, and rotation help detect windows where stale credentials are issued or orphaned locks are not released.

If a service account is shared by multiple applications, "exclusive checkout" does not prove only one party uses the account system-wide. Distinguish PAM-granted permissions from credential usage paths existing outside PAM.

## 12. Timeouts, Retries, and Transaction Consistency

A client timeout does not prove the server did not execute the checkout. For example:

1. PAM creates a lease.
2. The broker opens a session to the target machine.
3. The response back to the client is lost.
4. The client resends the request.
5. The system creates an additional lease or session if retries are uncontrolled.

If the product supports idempotency keys, verify that the same key with the same payload returns the outcome of the same transaction within the published scope. Test reusing the key with a different payload; the system must detect the conflict per contract.

Do not assume every checkout API is idempotent. If unsupported, the client or orchestrator needs a way to query request results and reconcile before creating a new request. The test suite must verify this actual mechanism.

Distinguish:

- **Correlation ID** used to link logs across components.
- **Idempotency key** used to prevent duplicate processing under a specific contract.
- **Lease ID** identifying the granted usage right.

These three values may be related but are not necessarily interchangeable.

After a timeout test case, count actual leases and sessions, verify owning principals, and clean up all side effects of that case. Checking only the number of success responses received by the client will miss transactions completed on the server.

## 13. Check-in, Rotation, and Disclosed Credentials

Checkout must be tested alongside the termination path because a properly granted permission that is not revoked still creates risk.

### 13.1. Authorized Check-in

A checks in their own lease. Verify that User B cannot check in, renew, or read sensitive details of A's lease unless B holds explicitly specified administrative permissions.

Send repeated check-ins. Behavior must be well-defined: return an already-closed state or appropriate error without corrupting the credential or triggering uncontrolled competing rotations.

### 13.2. Separating Lease Closure from Rotation Completion

A rotation cycle may require changing the credential on the target system, storing the new credential in the vault, and verifying usability. These steps can fail at different times.

If a lease is closed but rotation failed, the test suite must not record "fully revoked" simply because the UI shows check-in completed.

Verify the following per design:

- The system marks the credential as unsafe or unsynchronized.
- New checkouts are blocked or handled via the approved mechanism.
- An alert and reconciliation task are routed to the responsible owner.
- Retries do not cause the vault and target account to diverge further.
- Completion status is confirmed only when defined conditions are met.

### 13.3. Checking Old Credentials

If a credential was disclosed to the client and policy requires post-use rotation, a single new login attempt using the old credential can be made against the lab account after rotation is verified.

The old credential must only be held temporarily in test harness memory via an authorized mechanism. Do not write it to files, pass it on command lines, capture screenshots, or emit it to logs. If the tooling cannot protect secrets, use rotation verification evidence from a trusted component rather than collecting credentials solely to complete a test case.

The expected outcome is that the old credential cannot establish a new login on the target. Note that changing a password or key does not necessarily invalidate previously authenticated sessions. Terminating active sessions is a separate obligation requiring separate checks.

If a service account has dependencies, rotation testing must also verify that the lab application retrieves the new credential and continues operating. Do not trade locking out the old secret for a cascading outage and mark the entire case PASS.

## 14. Testing Dependency Failures and Reconciliation

Failures typically requiring simulation in the lab include:

| Failure Point | Test Question |
| --- | --- |
| Authentication or MFA service unavailable | Are new checkouts blocked when mandatory conditions cannot be verified? |
| Approval service disconnected | How does the system handle existing approval evidence and new requests per policy? |
| Vault cannot read credential | Is a "ready" lease created even though usage cannot be granted? |
| Target machine unreachable | Does it distinguish unreachable from connected-but-lost-response? |
| Broker fails after opening session | Are there orphaned sessions, and is there a detection and revocation mechanism? |
| Rotation fails on check-in | Is re-issuance of an unsafe credential blocked and alerted? |
| Audit log delivery path interrupted | Are events buffered, resent, and ordered reliably per design? |

"Fail closed" for new checkouts does not mean abandoning cleanup. When new privileges cannot be reliably granted, the system still needs to continue or recover revocation, rotation, and reconciliation of existing privileges.

For auditing, policy may allow local buffering during log delivery outages or require blocking checkouts when durable recording is impossible. Test against that requirement; do not invent a rule that every SIEM outage must halt all of PAM.

Each fault-injection case needs a time bound, stop conditions, and recovery procedures. After restoring the dependency, verify no orphaned leases, uncontrolled sessions, hanging exclusive locks, or unattended rotation jobs remain.

If the environment does not allow simulating a failure, record **NOT_RUN** with the reason and compensating control. Do not infer PASS from the fact that the system has never encountered that failure.

## 15. Designing Secret-Free Test Automation

Automation should separate three layers:

1. **Test case controller** prepares inputs, sends requests, and applies criteria.
2. **Product adapter** maps checkout, status polling, session opening, and check-in to specific interfaces.
3. **Evidence collector** reads permitted data, strips secrets, and outputs results.

Do not log full requests/responses for "easy debugging". Error responses, authorization headers, and session launch URLs can also contain sensitive data.

The pseudocode below illustrates a brokered checkout case. It is not actual API call code:

```text
case_id = "CO-01"
lease_id = null
request_id = new_correlation_id()

try:
    result = pam.checkout(
        identity = test_identity_A,
        target = lab_account_X,
        approval = valid_approval_for_X,
        duration = allowed_duration,
        correlation = request_id
    )

    assert result.business_outcome == "granted"
    lease_id = result.lease_id

    assert result.target == lab_account_X
    assert result.subject == expected_subject_A
    assert result.delivery_mode == "brokered"
    assert result.expiry <= maximum_allowed_expiry
    assert result.contains_exposed_secret == false

    session = broker.open_session(lease_id)
    assert target.observe_effective_identity(session) == expected_target_identity
    evidence.record_safe(case_id, request_id, lease_id, "ACCESS_CONFIRMED")

finally:
    if lease_id is not null:
        pam.checkin(lease_id)
        observe_termination_and_rotation_with_deadline(lease_id)
    else:
        reconcile_request_outcome(request_id)

    verify_no_owned_resources_remain(case_id, request_id)
```

Assertion helpers in the example must be implemented using contract data and trusted observation sources. Secret leakage cannot be detected solely via a self-reported flag from the server; the actual adapter must inspect returned fields and in-scope observable surfaces.

The cleanup block must run even when assertions fail. When it is unknown whether a lease was created, reconcile by request rather than skipping cleanup.

Cleanup must only terminate resources belonging to its own test run. Do not enumerate and check in every lease on the system. If cleanup fails, record the remaining resources explicitly and escalate; do not mask cleanup failures with a PASS result from session opening.

## 16. Collecting Evidence and Evaluating Results

A minimal evidence package may include:

```yaml
# Example secret-sanitized report.
caseId: CO-09
runId: pam-checkout-lab-run-01
resourceAlias: lab-linux-admin
subjectAlias: operator-A
policyRevision: lab-policy-r3
requestCorrelation: req-lab-0042
leaseReference: lease-lab-0017
observed:
  checkoutGranted: true
  targetIdentityConfirmed: true
  checkinAccepted: true
  newAccessDenied: true
  activeSessionEnded: true
  rotationVerified: true
  cleanupCompleted: true
result: PASS
sensitivePayloadStored: false
```

Real identifiers can still constitute internal data. Reports should be stored with appropriate access controls, retention periods, and protection mechanisms.

To prove a denied case, link checkout decision evidence with lease state checks and target system checks. Not seeing an event in the SIEM immediately does not prove no privilege was granted; logs may be delayed or the log pipeline may be failing.

When verifying "no side effects produced", specify the observation window, accounts, requests, and data sources checked. One cannot make an absolute system-wide claim from a single empty screen.

Results should distinguish:

- **PASS:** all defined criteria met and cleanup succeeded.
- **FAIL:** behavior violating criteria was observed.
- **BLOCKED:** missing prerequisites or tooling prevented evaluation.
- **NOT_RUN:** not executed.
- **NOT_APPLICABLE:** mechanism out of scope, with clear justification.

For example: if rotation fails, the new checkout gate blocks properly, yet the old credential remains usable, the sub-criterion for blocking re-issuance may PASS while the rotation criterion FAILS. Do not merge into an overall PASS for the privilege termination case.

## 17. Example Analysis of a Checkout Defect

Suppose Account X is set to exclusive. A and B submit concurrent requests:

```text
10:00:00.100  A granted lease LA
10:00:00.110  B granted lease LB
10:00:00.150  A opens session successfully
10:00:00.170  B opens session successfully
10:00:00.300  UI shows only LA
```

If looking only at the UI at the end, the tester might conclude there is one lease and thus the policy works. However, auditing and session state prove two concurrent usages existed.

The defect report should describe:

1. X's exclusivity policy and scope.
2. How the two overlapping requests were generated.
3. Correlation IDs for each request, LA, LB, and both target sessions.
4. Duration of the violation window.
5. Which resources were revoked after the test.
6. Secret-sanitized evidence.

Without internal data, do not conclude with certainty whether the root cause is a database locking bug, cache bug, or permission check bug. Hypotheses may be noted for developers to investigate, but separate hypotheses from observed behavior.

Once a fix is available, rerun the contention case, the Account Y control case, retry cases, and check-in lease handoff cases. These verify the fix does not introduce overly broad locks or hang checkouts.

## 18. Completion Criteria for a Checkout Test Cycle

A test cycle is acceptable when all mandatory in-scope cases have been executed, evidence supports the results, and no uncontrolled privileged access remains.

Responsible parties should confirm:

- Valid flows grant the right identity, resource, duration, and permissions.
- Invalid flows are blocked before credentials or sessions become usable.
- Approval, MFA, and checkout permissions are enforced at the enforcement point.
- Exclusivity constraints are protected under concurrent access.
- Retries and timeouts do not create duplicate privileges or forgotten side effects.
- Check-in, expiration, renewal, and revocation follow the contract.
- Rotation is verified independently of lease closure status.
- New usage rights and active sessions are evaluated separately.
- Auditing links the requester to the privileged account on the target.
- Secrets do not appear in reports, logs, or temporary test harness files.
- Cleanup and reconciliation are complete; unresolved defects have assigned owners.

A suitable practical exercise is setting up a lab administrative account, writing three cases CO-01, CO-07, and CO-10, and producing a timeline table for each lease and session. Learners must indicate which evidence proves granting, which proves revocation, and which merely reflects UI status.

The quality of checkout testing lies in proving the entire lifecycle of privileged usage grants. Only when granting, usage, termination, and traceability controls are tested together can an organization assess whether PAM restricts access per policy or merely records that a request was processed.
