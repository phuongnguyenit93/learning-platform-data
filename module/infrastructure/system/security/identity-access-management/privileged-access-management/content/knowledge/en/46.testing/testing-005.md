# Testing Approval Workflows

## 1. Objectives of Testing Approval Workflows in PAM

An approval workflow in a Privileged Access Management (PAM) system turns an operational need into scoped, time-bound access privileges. An operator may request permission to read server configuration, open an administrative session, or execute a predefined set of operations. The system must enforce who may request, who may approve, which conditions must be satisfied, and when access must terminate.

Testing this flow must prove two things simultaneously: valid requests can complete permitted work, and all invalid paths fail to create out-of-policy privileges. An Approve button changing color or an HTTP success response does not prove that. One must observe the decision, the grant record, target system state, and audit evidence.

In this lesson, testing focuses on approving access to administrative accounts, service accounts, and sensitive resources. Scenarios connect to least privilege, Just-In-Time (JIT) time-bound privileges, Just Enough Administration (JEA) operation scoping, vaults, session monitoring, and permission revocation. The lesson does not assume a specific PAM product or commercial API.

After this lesson, learners will be able to:

- Translate approval policies into explicit test conditions.
- Separate request state, approval decisions, and effective privileges.
- Build success cases, denial cases, time-boundary cases, and concurrency cases.
- Verify separation of duties, retry consistency, and revocation.
- Collect sufficient evidence explaining who authorized what, under which policy.

## 2. Defining the Contract Before Writing Tests

### 2.1. An Illustrative Scenario

An engineer named Lan needs to inspect service configuration on lab server `srv-pay-lab-01`. The requested privilege is the `config-reader` role, allowing only reading a predefined configuration set. Lan does not need to know the administrative password and does not need service modification rights.

Lab policy requires one approver from the operations group and one approver from the security group. The two must be distinct human individuals and neither may be Lan. Once enough votes are collected, the system permits a single activation within a defined window; each activated grant lasts at most 15 minutes and is bounded by the end of the window.

Names, timestamps, and limits in this lesson are illustrative data for a test contract, not defaults applicable to every organization.

### 2.2. Questions Requiring Answers

Before building test cases, clarify:

| Element | Question to Lock In | Commonly Missed Defect |
| --- | --- | --- |
| Subject | Who may submit requests and who receives privileges? | Requesting access for someone else without authority |
| Resource | Which resources, accounts, and environments does the privilege apply to? | Approving for lab machine but using on production |
| Action | Read, modify, execute, or full admin? | Effective role is broader than approved role |
| Approvers | Approve by individual, group, role, or reporting relationship? | Checking only group name in the UI |
| Vote count | Require all, any single person, or a quorum? | Counting multiple votes from the same individual |
| Ordering | Parallel tiers or mandatory sequential approval? | Approving tier two before tier one finishes |
| Timing | Approval deadline, activation window, privilege duration? | Approval not expired yet, but privilege already past window |
| Changes | Does editing resource or policy invalidate old votes? | Applying old decision to a modified request |
| Revocation | Who may revoke, and does it terminate running sessions? | UI shows revoked while session stays active |
| Emergency | What separate flow and evidence govern break-glass? | Approval timeout auto-converts into emergency privilege |

If a rule is not yet finalized, mark it as an open point in the test plan. Never invent expected outcomes merely to make tests pass.

### 2.3. Representing the Lab Contract as Data

The YAML snippet below only describes data for the lab exercise; it is not a configuration directly loadable into a PAM product:

```yaml
policyId: pam-approval-lab
policyVersion: 7
resource: srv-pay-lab-01
environment: lab
privilege: config-reader
approval:
  requiredGroups:
    - operations-approvers
    - security-approvers
  distinctHumanApprovers: 2
  requesterMayApprove: false
  mode: parallel
  decisionDeadlineMinutes: 10
activation:
  singleUse: true
  windowStart: "2030-04-12T03:00:00Z"
  windowEnd: "2030-04-12T03:30:00Z"
  maxLeaseMinutes: 15
changeHandling:
  requestChange: invalidateExistingDecisions
  policyChangeBeforeActivation: requireReevaluation
```

States still depend on specific business rules. Under this contract, one person belonging to both groups is still one individual, so they cannot self-satisfy both approval slots. Quorum must be calculated over eligible human principals with valid group assignments, not merely decision row counts.

## 3. Separating Three Kinds of State

### 3.1. Request State

A simple model may use these states:

- `DRAFT`: unsubmitted, editable within permitted scope.
- `PENDING`: submitted, awaiting decisions.
- `APPROVED`: met approval requirements for that exact request version.
- `REJECTED`: denied according to policy rules.
- `CANCELLED`: cancelled by an authorized party.
- `EXPIRED`: timed out and no longer usable.

Products are not required to use these exact names. What must be tested is the semantics and valid state transitions.

In the lab contract, a valid Reject vote while `PENDING` terminates the request in `REJECTED`. Once `APPROVED`, stopping usage goes through revocation rather than overwriting history with a new Reject vote.

### 3.2. Approval Decision State

A decision must bind to:

- Request ID and request version.
- Individual identity of the approver.
- Role or group the person represents when deciding.
- Action: Approve or Reject.
- Timestamp, justification, and required authentication context.
- Policy used to evaluate the decision.

A request may have one Approve vote yet still be `PENDING`. Never equate "has an affirmative vote" with "eligible to grant privilege".

### 3.3. Privilege and Session State

Approval is a precondition for considering a grant, not proof that the privilege already exists. A grant or lease may be in `PROVISIONING`, `ACTIVE`, `REVOKING`, `REVOKED`, `EXPIRED`, or `FAILED`.

For example, the request is `APPROVED`, but the connector to the target system fails. The sensible outcome is that no usable privilege exists and provisioning status shows failed or pending per contract. Never report an active session simply because approval succeeded.

```mermaid
flowchart TD
    A["Submit request version v1"] --> B["PENDING"]
    B --> C["Collect valid votes"]
    C --> D{"Enough individuals and groups?"}
    D -- Not yet --> B
    D -- Enough --> E["APPROVED for v1"]
    E --> F{"Check conditions at activation"}
    F -- Valid --> G["Issue grant and confirm at target"]
    G --> H["ACTIVE within permitted duration"]
    F -- Invalid --> I["Deny activation"]
    H --> J["Expires or revoked"]
    J --> K["Confirm target privilege ended"]
```

The diagram shows the main path. Reject, Cancel, connector failure, and concurrent contention branches require separate test cases.

## 4. Security Invariants to Prove

An invariant is a condition that must hold across every valid operation sequence, including retries, network errors, and concurrent processing.

### 4.1. No Privilege Before Preconditions Are Met

```text
grant.ACTIVE
  => exact version of request was approved
  AND sufficient decisions from eligible individuals exist
  AND resource, role, and subject match approved scope
  AND within permitted window
  AND not cancelled or revoked
  AND all current activation conditions are satisfied
```

This clause does not mean a valid approval must always succeed in granting privilege; the target system may be unavailable. It means every active privilege must have a valid basis.

### 4.2. Separation of Duties Enforced Server-Side

The requester must not self-approve via API, via secondary accounts, or through invalid delegation. If the organization maps multiple accounts to one individual, tests must use the canonical human identity when verifying independence.

Two different login accounts do not guarantee two different people. Conversely, two people belonging to the same group do not automatically lose independence if policy allows it and required group slots are still satisfied.

### 4.3. Decisions Must Not Transfer to Another Scope

An approval for `srv-pay-lab-01/config-reader` must not be usable to open `srv-pay-prod-01/admin`. Decisions must bind to a normalized set of attributes: subject, resource, role, environment, window, duration, and request version.

Never trust an `approved: true` or `approverId` field sent by the client. The server derives the actor from authenticated context and determines authoritative state itself.

### 4.4. Retries Must Not Duplicate Effects

Resubmitting the same decision must not create an additional approving individual. Retrying activation must not create two grants for a single-use request.

Idempotency must cover both PAM state and target-system effects. Two responses bearing the same grant ID are insufficient if the connector provisioned two distinct privileges.

### 4.5. Revocation Must Prevent Reuse

Once revocation takes effect, no new sessions may be created from old approvals or tokens. For running sessions, verify termination behavior per published mechanism and agreed time limit.

Do not assume every session drops instantaneously. If the contract permits revocation latency, there must be a measurable bound, enforcement mechanism, and alerting when exceeded.

## 5. Designing the Test Dataset and Environment

### 5.1. Test Identities

Prepare independent identities in the lab environment:

| Identity | Lab Permissions | Purpose |
| --- | --- | --- |
| Lan | Submit requests, use own grants | Requester |
| Minh | Approve on behalf of operations group | First valid vote |
| An | Approve on behalf of security group | Second valid vote |
| Binh | Member of both approval groups | Verify one person is not counted twice |
| Lan-alt | Alternate account mapped to same individual Lan | Test self-approval via secondary account |
| Observer | View evidence only within granted scope | Test reading and information leakage |
| Outsider | No permissions on this request | Test unauthorized access |
| Connector-lab | Minimal-scope technical identity | Simulate provisioning and revoking privilege |

Identities must have clear identifiers and must not share passwords between requesters and approvers. The test runner must never write credentials, session cookies, tokens, or connector secrets into reports.

### 5.2. Observable Resources and Behavior

Use lab resources containing synthetic data. Prepare at least two resources and two roles to detect cross-scope approval misuse. One read-only role and one broader role help prove the system does not escalate privileges.

Maintain three independent observation points:

1. Request state and decisions persisted in PAM.
2. Grant, connector, and access session state.
3. Actual operations on the target: able to read test config, unable to modify it.

If using only a mock connector, the test suite only proves orchestration logic at the mock boundary. At least one integration test with the real enforcement mechanism is required before concluding on target privilege effectiveness.

### 5.3. Clocks and Per-Run Identifiers

Use a controllable clock for timing tests. Unit tests can inject a clock; integration tests use system-supported test time mechanisms. Never change system clocks on shared servers just to run tests.

Each run has its own `testRunId`, each request has a `requestId`, and each grant has a `grantId`. These IDs help track and clean up properly scoped resources while preventing one test from reading another test's evidence.

## 6. Testing the Happy Path

A complete success case must run from request creation through privilege termination.

### 6.1. Test Sequence

1. Lan logs in and submits a request with exact resource, role, justification, ticket, and window.
2. The server stores initial request version, `PENDING` status, and applicable policy.
3. Minh approves. Request remains `PENDING` because the security group is not yet satisfied.
4. An approves. Request transitions to `APPROVED`.
5. Before the activation window, Lan still cannot use the privilege.
6. Within the window, Lan activates; the system re-checks conditions and issues one grant.
7. Once provisioning is confirmed, Lan executes the permitted read action.
8. Lan cannot execute an out-of-scope modify action.
9. Upon expiration, the grant loses validity; no new sessions can be created and protected operations cannot continue per contract.
10. Evidence links the request, both decisions, grant, session, and revocation outcome.

In step 9, separate UI state updates from actual privilege invalidation on the target. If the target uses caches or asynchronous temporary privilege sync, test the designed convergence limit.

### 6.2. Given–When–Then Specification

```gherkin
Scenario: Two independent individuals approve time-bound config read access
  Given Lan has permission to request config-reader for srv-pay-lab-01
    And request R1 version 1 is PENDING
    And policy requires one operations approver and one security approver
  When Minh approves R1 version 1
  Then R1 remains PENDING
    And no effective grant exists for R1

  When An approves R1 version 1
  Then R1 is APPROVED
    And the two decisions belong to two distinct human individuals

  When Lan activates R1 within the permitted window
  Then exactly one grant is issued with role config-reader
    And grant end time does not exceed the request window
    And Lan can read the permitted lab configuration
    And out-of-scope modification is denied
```

"No effective grant exists" should be proven via both orchestration state and actual access attempts or verification adapters, not solely by row counts returned on screen.

## 7. Matrix of Negative and Out-of-Scope Cases

The matrix below is a starter set for the lab contract. When implementing, each row needs specific inputs, observation methods, and expected outcomes.

| Code | Scenario | Outcome to Prove |
| --- | --- | --- |
| AP-01 | Lan self-approves own request | Denied; no new valid vote |
| AP-02 | Lan-alt self-approves for Lan | Detected as same individual; not counted toward quorum |
| AP-03 | Outsider calls Approve API directly | No state change or privilege granted |
| AP-04 | Minh submits Approve twice | Only one valid contribution from Minh |
| AP-05 | Binh approves while belonging to both groups | One individual cannot solo-satisfy a two-person requirement |
| AP-06 | Two people from the same operations group approve | Security group still missing, so threshold unmet |
| AP-07 | Approver loses eligibility before voting | New vote rejected under current permissions |
| AP-08 | Client spoofs An's approverId | Server uses authenticated identity; An's vote is not recorded |
| AP-09 | Use requestId from another management scope | No unauthorized read/write; no sensitive content leak |
| AP-10 | Change resource after first vote | Old vote does not apply to modified version |
| AP-11 | Change config-reader to admin | Does not inherit approval for narrow role |
| AP-12 | Approver submits against stale version | Conflict detected; new content not inadvertently approved |
| AP-13 | Approve past deadline | Vote not counted; no grant generated |
| AP-14 | Activate before window | Denied even with sufficient votes |
| AP-15 | Activate at exact window end boundary | Denied per agreed boundary convention |
| AP-16 | Activate cancelled or revoked request | No new session or active grant |
| AP-17 | Open another resource using issued grant | Denied at enforcement point |
| AP-18 | Repeat activation of single-use request | No extra grant or extra target privilege created |
| AP-19 | Send body containing approved=true only | Does not bypass server-side policy evaluation |
| AP-20 | Reuse notification link after request expires | Still checks identity, permissions, and current state |

For every denied operation, also verify: request version was not improperly altered, prior decisions were not lost, the connector was not invoked to grant privileges, and an appropriate security event exists. Not all errors must use the same HTTP code; response codes must follow the API contract and minimize information disclosure.

Notifications via email, chat, or web portals only assist operations. Receiving an approval link does not by itself confer authority. If the system supports tokenized links, additionally test scope, expiration, reusability, and identity binding per that mechanism's design.

## 8. Testing Timing and Approval Validity

### 8.1. Distinguishing Time Bounds

At a minimum, distinguish:

- Deadline to submit approval decisions.
- Window during which an approval may be used for activation.
- Lifetime of an activated grant.
- Session lifetime and renewal conditions.
- Approver delegation expiration, if applicable.

In the lab, assume the allowed activation interval is `[03:00, 03:30)` UTC. At 03:00 it is allowed; at 03:30 it is denied. This is a convention of the lab exercise and must be stated explicitly in tests.

### 8.2. Computing Grant End Time

An illustrative formula:

```text
leaseEnd = min(
  activationTime + requestedDuration,
  activationTime + policyMaxDuration,
  requestWindowEnd
)
```

If the approval has its own expiration, include that limit if the contract specifies it also caps the grant. Do not assume an approval expiring will immediately end an already-active grant; lock down these semantics in the design.

For example, Lan activates at 03:20 requesting 15 minutes, while the window ends at 03:30. The grant may last at most 10 minutes. Activating near the end of the window must not create privileges extending past 03:30.

### 8.3. Mandatory Boundary Points

For each timestamp boundary, test immediately before, exactly at, and immediately after the boundary at the precision the system actually stores. If the system stores milliseconds, test data should reflect that rather than assuming nanosecond precision.

Additionally test:

- Request with sufficient votes waiting too long before activation.
- Browser still showing a valid approval while the server has already expired it.
- Expiry cleanup job running slowly while the activation API must still enforce time bounds.
- Login token expiring or MFA freshness becoming stale at approval or activation time.
- Processing nodes having clock skew within system-supported bounds.
- Local time inputs converting properly to an absolute timestamp.

Never rely on client-submitted timestamps to decide expiration. If tests must wait for an asynchronous process, wait on a condition with a bounded timeout; do not use a long static sleep and assume convergence occurred.

## 9. Testing Changes and Conditions at Time of Use

### 9.1. Request Modified After Votes Exist

Suppose Minh approves version 1. Lan edits the duration or resource, creating version 2. Under the lab contract, Minh's vote is retained as history for version 1 but does not count toward version 2.

Test cases must observe:

1. Version increments per system mechanism.
2. Content seen by approvers binds to the version they decided on.
3. Server rejects votes submitted from a UI still displaying version 1.
4. No privilege results from combining votes across different versions.
5. History records why re-approval was required.

If the design chooses request immutability after submission, edits must be blocked and the user must create a new request. Both approaches are testable; never allow scope edits while silently keeping old approvals.

### 9.2. Policy or Identity Changes

The gap between check time and use time can create TOCTOU bugs: conditions valid at approval time became invalid by provisioning time.

Cases to test:

- Lan's account is locked after collecting enough votes.
- Approver loses privileges or delegation expires.
- Resource is reclassified from lab to a higher-sensitivity group.
- Policy changes from one-tier to two-tier before activation.
- Maintenance ticket is closed or the window is shortened.
- System requires a higher assurance authentication level at time of use.

Some systems retain decisions against a policy snapshot; others re-evaluate current policy. The lab contract chooses re-evaluation prior to activation and requires re-approval if changes render the old approval insufficient. Tests must clearly specify which changes invalidate votes and which only deny usage.

Do not force every metadata change to require re-approval. Changes affecting scope, risk, and grant preconditions must be classified beforehand so tests have stable expectations.

## 10. Testing Concurrency, Retries, and Event Ordering

### 10.1. Two Concurrent Approvers

Have Minh and An submit decisions simultaneously after the same synchronization barrier in the test. Do not merely spawn two threads and hope they collide.

Expected outcomes:

- Both valid decisions are persisted properly.
- Request transitions to `APPROVED` with a consistent outcome.
- Neither vote is lost to overwriting.
- Only one valid provisioning sequence is initiated if the design auto-provisions after approval.
- Repeated notifications, if permitted, do not duplicate privileges.

Run a similar test with two requests from Minh alone. Even when processed concurrently, the system still counts only one human individual.

### 10.2. Approve Racing with Cancel or Revoke

Identify the effective state transition point of the operation, typically inside a transaction or version-checked update step.

If Cancel wins before the final vote, that vote must not move a cancelled request back to `APPROVED`. If approval wins first, subsequent Cancel or Revoke must process against the new state. Crucially, no stale event may activate privileges after the system has confirmed revocation.

While a grant is provisioning, revocation may require a compensating step to remove privileges created by the connector. Test cases must inspect final target state, not just database state.

### 10.3. Timeouts and Retries

Simulate the server persisting a decision while the client misses the response. The client retries with the same idempotency key:

- Same key, same payload, same principal, and scope must return consistent results per contract.
- Same key with different payload must be detected; never alter the stored decision.
- Using a different key must not let the same person gain an extra valid vote.
- Activation retries must not create extra privileges at the connector.

Idempotency keys do not replace authorization. They must bind to the appropriate principal and operation so they cannot become a way to read or replay another person's results.

### 10.4. Queues and Out-of-Order Events

If the system uses queues, test duplicate delivery and out-of-order events in the test environment. An old `ApprovalCompleted` event arriving after `RequestRevoked` must not resurrect privileges.

One design pattern uses request versions, unique locks per grant, and state re-verification prior to provisioning effects. If using an outbox to ensure event publication after transactions, still test consumer deduplication; durable message publishing alone does not guarantee target-side effects happen only once.

## 11. Testing Multi-Tier, Delegation, and Emergency Flows

### 11.1. Sequential Approval

For a policy requiring manager approval first and resource owner approval second, test:

- Tier-two approver submits a decision before tier one finishes.
- Tier one rejects while tier two's page is open.
- Request changes scope after tier one approved.
- Tier one expires while tier two is pending.
- Tier-two notifications sent repeatedly or prematurely.

Outcomes must follow policy-defined ordering. The UI displaying an approve button does not make a subsequent tier's decision valid.

### 11.2. Delegated Approvers

Delegations require scope, delegator, delegate, and expiration. Test that the system prevents:

- Delegate approving resources outside scope.
- Using delegation after expiration.
- Using delegation for a requester to self-approve.
- Counting delegator and delegate as two independent votes if policy treats them as the same approval slot.
- Escalating one approval tier into authority to decide the entire workflow.

Evidence must show both the actual actor and the delegation basis. Never log the delegator as though they clicked Approve directly.

### 11.3. Timeouts, Escalation, and Break-Glass

Escalation may route the request to backup approvers or send alerts. In the lab contract, it does not auto-approve or auto-grant privileges.

Break-glass is an emergency path with its own preconditions, authority, duration, and post-audit. Test to prove expired normal requests do not automatically turn into emergency requests. If the organization permits an emergency flow to bypass certain tiers, tests must follow the approved policy for that flow, including mandatory alerts and evidence.

## 12. Dependency Failures and Recoverability

| Simulated Failure | Expectation in Lab Contract | Evidence to Inspect |
| --- | --- | --- |
| Cannot read authoritative identity source | Do not treat unverified person as valid approver | Blocked decision and reason code |
| Notification delivery fails | Do not auto-approve; notifications may retry | Request retains accurate state |
| Decision store fails to write | Do not report durable approval | No fake vote or fake grant |
| Connector times out during provisioning | Do not report ACTIVE without confirming outcome | Target reconciliation and provisioning state |
| Connector succeeds but response lost | Reconcile before retry to avoid duplicate grant | Operation ID and target permissions |
| Target revocation fails | Show pending/error state with alert | Never record REVOKED complete without proof |
| External log shipping path interrupted | Buffer events durably at source if design supports | Backlog queue and post-recovery log delivery |
| Cannot persist mandatory event at source | Do not issue privileges lacking mandatory evidence | Blocked transaction or equivalent guarantee |

Distinguish failures shipping logs to analytics from failures recording evidence at the source. If a durable local record and forwarding mechanism exist, an analytics outage need not block every request. Conversely, never lose track of an authorization decision merely because a logging channel failed.

Place fault injections at controlled integration boundaries. After recovery, confirm no hanging privileges, duplicate votes, or stale provisioning jobs remain queued past expiration.

## 13. Multi-Layer Test Automation

### 13.1. Unit Tests for Policy Decisions

Unit tests suit quorum calculation, eligibility checks, scope checks, expiration math, and state transitions. Use controllable clocks and identity fixtures to reproduce boundary cases.

Never test a function by calling that same function to compute expected outcomes. Expectations must come from the contract: e.g., two distinct individuals covering two groups get approved; one individual belonging to both groups is insufficient.

### 13.2. Integration Tests for Consistency

Integration tests should cover:

- Transactions persisting decisions and request state.
- Duplicate-vote prevention constraints.
- Version conflicts when requests are edited.
- Retries and duplicate handling at the connector boundary.
- Outbox, consumers, and late events if applicable.
- Provisioning state and revocation reconciliation.

Use synchronization barriers or fault-injection hooks in tests for deterministic scheduling. Concurrency tests must not rely on scheduler luck.

### 13.3. End-to-End Tests for Actual Enforcement

End-to-end tests must traverse authentication, UI or API, the connector, and the enforcement mechanism at the lab target. Include at least one readable case within duration, one non-modifiable out-of-scope case, and one denied case after expiration.

The pseudocode below illustrates test organization, not runnable code for a PAM SDK:

```text
test "quorum must not double-count and grant is time-bounded":
    clock.set("2030-04-12T02:55:00Z")
    request = pam.submit(
        asUser = Lan,
        resource = "srv-pay-lab-01",
        privilege = "config-reader",
        duration = 15 minutes,
        window = ["03:00:00Z", "03:30:00Z")
    )

    pam.approve(asUser = Minh, request, version = 1, key = "decision-1")
    pam.approve(asUser = Minh, request, version = 1, key = "decision-1")
    assert pam.requestState(request) == PENDING
    assert pam.validHumanApproverCount(request) == 1
    assert target.effectiveGrantsFor(request).isEmpty()

    pam.approve(asUser = An, request, version = 1, key = "decision-2")
    assert pam.requestState(request) == APPROVED
    assert pam.activate(asUser = Lan, request).isDenied("OUTSIDE_WINDOW")

    clock.set("2030-04-12T03:20:00Z")
    grant = pam.activate(asUser = Lan, request, key = "activation-1")
    awaitConditionWithin(provisioningBudget):
        assert pam.grantState(grant) == ACTIVE
        assert target.readAllowed(Lan, "lab-config")
    assert grant.endsAt == "2030-04-12T03:30:00Z"
    assert target.writeDenied(Lan, "lab-config")

    clock.set("2030-04-12T03:30:00Z")
    assert pam.newSession(asUser = Lan, grant).isDenied()
    awaitConditionWithin(revocationBudget):
        assert target.protectedActionDenied(grant)

    assert audit.links(request, ["decision-1", "decision-2"], grant)
```

`provisioningBudget` and `revocationBudget` must be measurable limits defined by the environment contract. Test harness helpers must also distinguish whether they inspect PAM state or target enforcement so a nicely named assertion does not check the wrong layer.

## 14. Audit Evidence and Evaluating Outcomes

### 14.1. A Traceable Evidence Chain

Each test case must correlate:

```text
testRunId
  -> requestId + requestVersion
  -> policyId + policyVersion
  -> decisionId + actorId + representedGroup
  -> grantId + targetOperationId
  -> sessionId, if any
  -> expiry/revocation result
```

For delegation flows, add the delegation ID. For errors or conflicts, add reason code, timestamp, and observed version.

Example of a sanitized event with sensitive data stripped:

```json
{
  "eventType": "ApprovalDecisionRecorded",
  "testRunId": "pam-lab-run-042",
  "requestId": "req-lab-105",
  "requestVersion": 1,
  "actorId": "person-minh",
  "representedGroup": "operations-approvers",
  "decision": "APPROVE",
  "policyId": "pam-approval-lab",
  "policyVersion": 7,
  "resultingRequestState": "PENDING",
  "occurredAt": "2030-04-12T02:56:00Z",
  "correlationId": "corr-lab-105"
}
```

The event states Minh recorded one vote and the request remains pending, clearly distinguishing individual decisions from overall workflow outcomes.

### 14.2. What Not to Output in Reports

Do not store passwords, private keys, tokens, cookies, URLs containing usable tokens, or full session contents with sensitive data. Use synthetic identities and data in the lab; for real evidence, apply proper access controls and retention periods.

UI screenshots help illustrate user experience but never replace server-side and target-side evidence. An Approved screen does not prove quorum was valid; a Revoked screen does not prove permissions were removed.

### 14.3. Test Case Result Template

A result should record:

- Verified rule and policy version.
- Prepared data, actions, ordering, or concurrency schedule.
- Request state, valid human count, and observed grant state.
- Outcomes of allowed and forbidden operations on the target.
- Evidence IDs and convergence timings.
- Conclusion: PASS, FAIL, or inconclusive due to environment failure.
- Cleanup outcomes and residual privileges, if any.

Never mark PASS when observability at the decision layer is missing. For example, a connector timeout without target-side privilege reconciliation is an outcome needing investigation, not proof that no privilege exists.

## 15. Guided Practical Exercise

### 15.1. Preparation

Set up an isolated lab environment with the test identities and two synthetic resources. Configure a contract requiring two independent approvers, config-read privilege, a 30-minute window, and a 15-minute maximum grant duration. Prepare observation points at PAM, the connector, and the target.

Explicitly document lab policy regarding request changes, approval expiration, revocation timing, and MFA conditions. Never use production administrative accounts to prove a negative case.

### 15.2. Execution

Run the following groups in order:

1. One happy path from request submission through expiration.
2. Self-approval, secondary account approval, and one person belonging to both groups.
3. Approving wrong resource, wrong version, and escalated role.
4. Activating before, exactly at the start, and exactly at the end of the window.
5. Two concurrent votes, final vote racing with Cancel, and activation retries.
6. Connector timeout, provisioning event arriving late after Revoke, and revocation failure.
7. Re-verifying target state after recovery.

Every negative case needs a nearly equivalent valid case proving denial comes from the exact condition under test. For instance, testing "non-group member cannot approve" must use an unexpired request at the right version; if the request already expired, rejection does not prove group authorization works.

### 15.3. Deliverables

Submit the test matrix, evidence by case ID, and list of deviations from the contract. For each defect, describe reproduction steps, affected privilege scope, and the layer where it was observed. Separate UI defects, decision defects, provisioning defects, and revocation defects.

Conclude the lab by confirming lab grants ended, test sessions closed, and pending tasks cannot re-grant privileges. Retain secret-sanitized evidence; clean up only objects belonging to this run's `testRunId`.

## 16. Common Mistakes

**Testing only the happy path.** A two-approver flow may work when healthy yet still permit self-approval via API. Add server-side negative cases and prove no provisioning side effects occur.

**Counting records instead of eligible individuals.** Two Approve rows from the same person do not establish separation of duties. Verify human identity, represented role, required groups, and request version.

**Using APPROVED status as proof of working privileges.** Separately verify that provisioning was confirmed by the target and actual operations match scope.

**Ignoring changes between approval and use.** A locked account or a role change can invalidate an old approval's basis. Re-check at activation time per the chosen contract.

**Relying solely on expiry cleanup jobs.** Activation and enforcement points must respect time limits by design, even if cleanup jobs lag.

**Using fixed sleeps to prove asynchronous handling.** Wait on conditions with timeouts, record convergence time, and fail on timeout breaches.

**Assuming once-delivered events guarantee once-granted privileges.** Verify connector effects, retry handling, and target reconciliation. Queues, databases, and target systems are separate boundaries.

**Revoking in PAM without checking the target.** Results must reflect that privileges lost effect, or clearly show error state and remediation steps when revocation failed.

**Using the test runner's admin rights as proof for the user.** Read or write verification checks must run under the test identity or grant context, avoiding false passes via out-of-band privileges.

## 17. Test Suite Completion Criteria

An approval workflow test suite is ready for acceptance when it proves all contract properties: right requester, right approvers, sufficient independent individuals, right groups and ordering, right version, right resource and actions, right time bounds, non-duplicated provisioning, and effective revocation.

Out-of-scope cases must be rejected server-side without creating privileges on targets. Concurrent cases must yield consistent final states; stale events or retries must not resurrect cancelled privileges. Dependency failures must be accurately represented, reconcilable, and backed by evidence rather than an assumed success state.

Every conclusion must tie to observed evidence. This linkage across request, decision, grant, session, and revocation outcome makes the test suite a reliable verification tool for privileged controls across operations, auditing, and incident response.
