# Risk-based approval

## Lesson Objectives

In the Approval workflow chapter of the Privileged Access Management (PAM) module, **risk-based approval** is the selection of an approval flow based on the risk of a specific privileged access request. The system must not merely ask "who clicked Approve?" but also determine "what privilege is this person requesting, on which assets, under what conditions, and what level of control is required?".

After this lesson, you can:

- Distinguish request eligibility, risk evaluation, approval, and privilege enforcement.
- Build risk tiering with mandatory rules instead of relying solely on a numeric score.
- Bind approval decisions to exact assets, roles, durations, and request versions.
- Handle context changes, missing signals, and expirations without turning error paths into grant paths.
- Design audit evidence and test cases for PAM approval flows.

## 1. Why Not Use the Same Workflow for Every Request?

These three requests all involve operational privileges, yet the consequences of misuse differ:

1. View sanitized logs on a lab host for 10 minutes.
2. Restart a staging service during a maintenance window.
3. Modify authentication configuration on a shared production cluster used by multiple applications.

If every request requires two approvers, queues can overload and approvers easily resort to rubber-stamping. If every request is auto-approved simply because the requester belongs to the operations group, a compromised identity could obtain high-impact privileges.

Risk-based approval allocates human scrutiny according to risk level while preserving mandatory baseline conditions. Low-risk privileges can be auto-granted under an approved policy; sensitive privileges require appropriate approvers or multiple independent parties; some requests must be denied even if someone is willing to approve them.

The goal is not to minimize Approve clicks at any cost. The goal is to grant the exact privilege needed, for the right duration, with controls sufficient for the organization to accept residual risk.

### Running Example

Lan belongs to the application operations team and needs to restart the `billing-stg` service in staging to apply a scheduled change. The request proposes:

- Asset: one registered staging service.
- Role: `service-restart-operator`, capable only of checking status and restarting the designated service.
- Duration: 15 minutes within a maintenance window.
- Work basis: a valid change ID.
- Identity: Lan's individual account, authenticated as required.

Another request from Lan asking for a production cluster-wide administrative role for 8 hours must be evaluated separately. Having the same requester and the same change ID does not make those two scopes equivalent.

## 2. Four Decisions That Must Not Be Merged into One

| Decision | Question to answer | Typical outcome |
|---|---|---|
| Request eligibility | Is the user permitted to request this type of privilege? | Eligible or denied |
| Risk evaluation | What risk level do scope and context create? | Risk tier, reasons, and required controls |
| Approval | Have authorized parties accepted the exact request? | Auto per policy, pending review, approved, or rejected |
| Provisioning and enforcement | Can the privilege be activated right now, and does the target enforce the exact scope? | Time-bound grant, restricted session, or provisioning failure |

**Approval does not replace authentication.** MFA increases confidence in identity, but does not prove the work is necessary or the requested privilege is appropriate.

**Approval does not create least privilege by itself.** If PAM approves a read-only role while the target account holds write permissions, the approval workflow cannot fix that mismatch. Target IAM, accounts, credentials, and session brokering must enforce the exact scope.

**A risk score does not replace mandatory conditions.** A self-approved request violating policy cannot become valid simply because the device is well-managed.

## 3. What Factors Drive Request Risk?

Evaluation must examine both potential impact and the trustworthiness of current context.

### 3.1. Asset and Blast Radius

Useful attributes commonly include:

- Lab, staging, or production environment.
- Sensitivity of data that can be read or exported.
- Business criticality of the service.
- Number of assets, tenants, or users affected.
- Ability to modify IAM, security configurations, auditing, or encryption keys.
- Ease of verifying and rolling back changes.

A read permission can be high risk if it allows broad extraction of sensitive data. Never assume "read-only" is always low risk.

A request targeting a dynamic asset group also requires care. If production assets can be added to the group after approval, the approver never truly approved the final target set. You can freeze the asset list for a request version or use a governed group-membership policy combined with checks at provisioning time.

### 3.2. Requested Privilege and Duration

Distinguish narrow operational permissions from general administrative rights. Being able to run a predefined action, following the Just Enough Administration (JEA) model, is usually easier to scope than arbitrary command execution.

Longer duration increases the exposure window, yet short duration does not eliminate the consequences of dangerous actions. Deleting a critical resource can take only seconds.

Persistence potential must also be evaluated. A grant lasting only 10 minutes that allows creating a new admin account or issuing a long-lived token can leave behind access long after the grant expires.

### 3.3. Identity, Device, and Session

Authentication assurance, managed device posture, account standing, and verified anomaly signals can be used. Signals must come from systems trusted by the platform, not self-reported browser fields.

Distinguish between:

- User stating a business reason: data requiring workflow verification.
- Device management service attesting posture: a technical signal with a validity period.
- User checking "device is secure": not equivalent to attestation from a management service.

Anomalous behavior may warrant investigation or heightened controls; it does not by itself prove malicious intent. Conversely, a good work history is no reason to ignore an alert that an account is suspended.

### 3.4. Business Basis

A change or incident ID is only valuable when the system can verify relevant attributes: existence, appropriate state, target assets, accountable owner, and time window.

A string that looks like a ticket ID does not prove business approval exists. Urgency claimed by the requester likewise does not automatically lower control requirements.

### 3.5. Quality of Evaluation Data

Each signal should have a source, observation timestamp, staleness limit, and retrieval status. "No alerts" differs from "alerting service unresponsive".

| Signal | Misuse | Evidence-based handling |
|---|---|---|
| Device posture | Data unavailable treated as compliant | Mark unknown; apply missing-data rule |
| Maintenance window | Trust timestamp sent by browser | Check against business source and server clock |
| Asset sensitivity | Unclassified asset treated as low | Apply conservative tier or require classification first |
| Strong authentication | An `mfa=true` flag in the request | Verify authentication context from valid identity source |
| Approver authority | Person was a manager last month | Verify authority at decision time and enforcement time |

## 4. Start with Mandatory Conditions, Then Tier Risk

An explainable design often separates into three layers.

### Layer 1 — Exclusion or Mandatory Conditions

Examples in an illustrative policy:

- Inactive identity: deny.
- Requester not eligible to request the role: deny.
- Device fails mandatory production requirements: deny or require remediation first.
- Missing mandatory asset classification: hold request for enrichment, do not grant.
- Prohibited separation-of-duties conflict: deny; do not let a low risk score offset it.

Do not create a "conditionally approved" status that grants access before those conditions are actually proven.

### Layer 2 — Floor-Setting Rules

Certain capabilities enforce a minimum risk tier regardless of total score:

- Production IAM changes cannot be classified as low.
- Disabling or altering auditing requires dedicated policy controls.
- Broad sensitive data export rights cannot be downgraded to low simply due to short duration.
- Multi-asset requests must consider aggregate scope and the most sensitive asset, rather than averaging down dangerous items.

A floor tier does not imply automatic approval at that tier. It only defines the minimum strength of the control flow.

### Layer 3 — Risk-Based Control Routing

The table below is a design example, not a universal standard:

| Tier | Example passing baseline checks | Illustrative approval flow | Accompanying limits |
|---|---|---|---|
| Low | View filtered logs on one lab asset | Auto-grant under approved policy | Narrow role, short duration, audited |
| Medium | Restart one staging service in change window | One service owner or valid delegate | Locked assets and actions, JIT time bound |
| High | Sensitive configuration change in production | Two independent people from designated authority groups | Appropriate auth, narrow rights, session tracking and revocation |
| Unacceptable | Violates prohibited conditions or cannot verify mandatory checks | Deny or hold pending remediation by cause | No active grant |

"Automatic" means a machine enforces a policy approved by the organization, with version control and traceability. It does not mean accountability for policy approval ceases to exist.

## 5. How to Use Scoring Without Creating False Precision?

Scoring can assist tiering, though not every organization needs a single formula. Explicit rules based on capability and scope are sometimes easier to operate than hard-to-explain models.

An illustrative formula:

```text
score = asset_score
      + requested_privilege_score
      + scope_and_duration_score
      + verified_anomaly_score

final_tier = stricter_of(
          tier_from_score,
          floor_tier_from_mandatory_rules)
```

Suppose in an exercise, a staging asset scores 10, a scoped restart right scores 10, an appropriate duration scores 0, and no anomalies score 0. Total is 20. These values only illustrate combination logic; they carry no probabilistic meaning and do not prove a request is safe to any percentage.

A scoring model must answer:

- Why were these weights and thresholds chosen?
- Do signals overlap and get double-counted?
- How is missing data handled?
- Which attributes can never be offset?
- Can requesters split requests or tweak durations to stay below thresholds?
- Can decisions be explained using concrete reasons?

Do not use unbounded negative points so a trusted device erases the risk of system-wide administrative access. If risk-reducing factors exist, cap their effect and enforce floor tiers.

Also avoid turning a score into a black box that approvers must blindly trust. The approval screen should surface decisive factors such as "production", "IAM modification rights", or "outside change window", along with the verified underlying data.

## 6. Approval Must Bind to a Specific Request Version

An Approve decision requires an explicit target object. Key attributes may include:

```yaml
# Illustrative data model, not product configuration.
request_id: req-example-204
request_version: 3
requester_id: user-lan
asset_ids:
  - billing-stg
target_role: service-restart-operator
allowed_actions:
  - service.status
  - service.restart
requested_window:
  start: "2026-01-01T08:00:00Z"
  end: "2026-01-01T08:15:00Z"
maximum_grant_minutes: 15
business_reference: change-example-104
risk_assessment_ref: risk-example-83
policy_version: pam-approval-example-v5
```

The approver approves version 3 of this exact scope. That decision must never be used to grant access to:

- A production asset instead of staging.
- An admin role instead of the restart role.
- A different requester.
- A longer duration or a different window.
- An asset group expanded after approval.

An immutable request snapshot or a fingerprint computed from a canonical representation can bind the decision to content. A hash only helps link and detect tampering when properly protected; by itself it does not prove an authorized person approved it. Decision records, data integrity, and authorization checks are still required.

### When the Request Changes

Meaningful scope changes must create a new version and re-apply approval rules. Do not keep a request-level `approved=true` flag while letting the requester edit underlying fields.

Wording typo fixes do not necessarily require repeating the whole flow, but the system must clearly define which fields are descriptive and which affect privileges. Do not rely on the user calling their own edit "minor".

Batch requests spanning multiple assets also require clear atomicity rules. If partial provisioning is allowed, record explicitly which items were approved and which were executed; do not turn approval for one asset into approval for the entire batch.

## 7. Selecting Approvers by Authority and Independence

A direct manager can confirm business need, while an asset owner understands system impact. These two roles are not always interchangeable.

A workflow must specify:

- Who may approve specific assets and privilege types.
- Whether multiple distinct authorities are needed.
- Which identities may not both request and approve.
- Whether delegation is allowed, within what scope and until when.
- Whether the decision requires one person, two separate people, or ordered parties.

### Two Clicks Do Not Equal Two Independent People

If a request requires two independent people, one person belonging to two permission groups must not count as two approvers. Evaluation must rely on canonical subject identity, not merely two email addresses or two display roles.

Service accounts and aliases must also be governed so they cannot circumvent this rule. Independence rules may also inspect relationships to the requester and executor per organizational policy.

### Bounded Delegation

A delegate may approve only within the assigned timeframe and scope. If the delegate is the requester or creates a separation-of-duties conflict, the system must handle the conflict per policy.

When no eligible approver is available, the request can route to an equivalent authorized backup via a defined process. Never automatically downgrade two approvers to one just because the queue is backed up.

### What Approvers Need to See

The approval view should present concise yet sufficient evidence: requester, assets, environment, actual privileges, duration, verified work ID, tiering rationale, and alerts. Differences compared to prior versions must be easy to spot.

Approving via notifications is only valid when the approver is properly authenticated and the decision is verified on the server. Do not treat an email link as a bearer token granting access authority; links can be forwarded or used after conditions have changed.

## 8. Lifecycle from Request to Effective Privilege

```mermaid
flowchart TD
    A[Versioned request] --> B[Check baseline conditions and data]
    B -->|Ineligible| C[Deny or hold for remediation]
    B -->|Valid| D[Evaluate risk and lock scope]
    D --> E{Policy-driven flow}
    E -->|Auto-approved per policy| F[Approved]
    E -->|Human approval needed| G[Await sufficient valid decisions]
    G -->|Rejected or expired| H[Do not grant]
    G -->|Sufficient independent authority| F
    F --> I[Re-verify before grant]
    I -->|Material change| J[Re-evaluate and require re-approval as needed]
    J --> D
    I -->|Still valid| K[Issue bounded JIT grant]
    K --> L[Monitor and revoke]
```

### States Must Reflect Reality

`APPROVED` does not mean `ACTIVE`. A request may be approved before its scheduled window, while the credential broker is unavailable, or when target IAM fails to assign the exact role.

A simple model might use states like:

```text
SUBMITTED -> PENDING_APPROVAL -> APPROVED -> PROVISIONING -> ACTIVE
                 |                 |              |
              REJECTED          EXPIRED       PROVISION_FAILED

ACTIVE -> REVOKING -> CLOSED
                  -> CLEANUP_PENDING
```

This is an illustrative model. What matters is recording events, state transition preconditions, and actual outcomes. `CLEANUP_PENDING` indicates incomplete revocation; it must not be displayed as if privileges are already clean.

For auto-granted requests, a policy decision record is still needed before provisioning. Do not skip audit history simply because there was no manual approver.

### Concurrency and Retries

Two approvers may submit decisions almost simultaneously, the requester may edit the request while an approver has the screen open, and the broker may receive duplicate commands due to retries.

Version control and conditional updates are needed so decisions for an old version cannot apply to a new version. Counting valid approvers must deduplicate identities and enforce independence rules.

Provisioning commands need duplicate-grant prevention and outcome reconciliation. When a target request times out, never assume nothing was provisioned and blindly create another grant. Verify target state or use an appropriate idempotency mechanism.

## 9. Re-Verification at Execution Time

Time elapses between evaluation, approval, and provisioning. During that interval, the account may be suspended, the asset may move to production, the device may lose trusted status, or the approver may lose authority.

Before issuing a grant, the system must confirm at minimum:

1. Exact request version and approved scope.
2. Requester remains eligible and authentication still meets policy.
3. Approval decisions have not expired, been withdrawn, or lost validity.
4. Approvers and the decision set still satisfy required authority rules.
5. Access window remains valid.
6. Current risk and policy do not require stronger controls.
7. Exact target privilege can be provisioned and evidenced.

If a signal changes while staying within conditions already permitted by policy, the system may proceed per clear rules. If increased risk changes the required approval flow, it must hold for re-evaluation or re-approval before provisioning. Do not silently expand the prior approver's authority.

### Illustrative Pseudocode

```text
function activate(request_id, expected_version):
    request = load_authoritative_request(request_id)

    require request.version == expected_version
    require request.status == APPROVED

    context = collect_server_verified_context()
    require mandatory_conditions_pass(request, context)

    assessment = evaluate_current_policy(request, context)
    require approval_set_satisfies(
        request.approval_binding,
        assessment.required_controls,
        current_approver_authority
    )

    expiry = earliest_of(
        request.approved_window_end,
        approval_execution_deadline,
        now + policy_max_grant_duration,
        now + approved_max_grant_duration
    )
    require now_is_inside_approved_window
    require expiry > now

    return provision_once_and_record(
        request.version,
        request.approved_scope,
        expiry,
        assessment.reference
    )
```

This is conceptual logic; a real implementation also requires transaction handling, error handling, and revocation. The function accepts an ID to load authoritative state rather than trusting a browser-modified object claiming `APPROVED`.

### While the Privilege Is Active

The organization must define which changes require terminating sessions or revoking grants, such as account suspension or compromise indicators. Responsiveness depends on signal latency, session integration, and target revocation mechanisms.

Do not promise "continuous" enforcement if the system only checks at session start. State evaluation checkpoints and response latency clearly; do not let re-evaluation automatically extend an approved deadline.

## 10. Distinguishing Types of Time Limits

| Time limit | What it bounds | Common mistake |
|---|---|---|
| Decision wait deadline | How long a request may sit in queue | Waiting long enough auto-converts to approved |
| Approval execution validity | Until when the decision may be used to initiate provisioning | Reusing old decisions for arbitrary future access |
| Approved window | Time span during which work is permitted | Starting near window end and adding full duration |
| JIT grant TTL | Maximum lifetime of an issued grant | Letting the grant outlive the approved window |
| Session limit | How long a user session lasts | Closing the session while leaving target privileges or tokens active |

For example, a request is permitted from 10:00 to 10:15, maximum 15 minutes. If started at 10:12, the grant must not automatically live until 10:27. Under this model, the hard stop remains 10:15.

Extensions are also privilege and time changes. Justified extension policies must be enforced; do not treat refresh or reconnect operations as a new approval.

## 11. Decision Examples and Variants

### Case A — Properly Scoped Need

Lan requests restarting `billing-stg` for 15 minutes. Asset is classified, role is narrow, change ID matches, and device meets requirements. Policy classifies as medium and requires one service owner approval.

The service owner approves the exact version. Upon activation, PAM re-verifies window and conditions, grants the scoped role, and revokes after expiration. Target audit confirms the restart action; PAM stores correlation across user, request, and grant.

### Case B — Switching to Production After Approval

Lan edits the asset to `billing-prod`. The system creates a new version, invalidates using the old decision for the new scope, and recalculates approval requirements.

Do not assume a staging approver has production authority. Do not provision privileges while awaiting the new required decisions.

### Case C — Risk Increases Before Execution

The request did not change, but the identity service reports the account is suspended. This is a baseline condition failure, not just adding a few points and routing to another approver.

PAM refuses to provision. If an active grant already exists, revocation must trigger per policy and verify the outcome at the target.

### Case D — Missing Approver During an Incident

A production incident needs urgent action, but an approver is unavailable. Normal workflow does not drop the required approver count. It can route to a valid backup or use an approved break-glass procedure if criteria are met.

Break-glass is a separate flow with defined privileges, durations, alerts, and post-event review—not "high risk downgraded to low by clicking urgent".

### Case E — Broad Data Read

A read-only request allows exporting all customer records. Data security risk can be high even without configuration edits. Evaluate dataset, purpose, export scope, and target permissions rather than trusting a read-only role label.

## 12. Audit Evidence Must Be Sufficient to Reconstruct Decisions

A useful decision record should link:

- Requester and request version.
- Approved asset scope, role, and time bounds.
- Policy version and risk assessment.
- Tiering rationale and key signal sources with observation timestamps.
- Approver identity, authority, and decision timestamp.
- Edits, expirations, withdrawals, or re-evaluations.
- Grants, sessions, target identities, and revocation outcomes.
- Provisioning errors or remaining cleanup tasks.

```json
{
  "event_type": "pam.approval.decision_recorded",
  "request_id": "req-example-204",
  "request_version": 3,
  "assessment_ref": "risk-example-83",
  "policy_version": "pam-approval-example-v5",
  "risk_tier": "medium",
  "reason_codes": [
    "STAGING_ASSET",
    "SCOPED_RESTART_ROLE",
    "VALID_CHANGE_WINDOW"
  ],
  "approver_id": "user-owner-17",
  "authority_ref": "authority-example-service-owner",
  "decision": "approve",
  "scope_binding_ref": "scope-example-204-v3"
}
```

This is illustrative data. Do not log passwords, tokens, or sensitive ticket contents merely for completeness. Store references to access-controlled evidence sources instead of duplicating personal data and device details everywhere.

Protect integrity and access permissions of the audit store. Someone authorized to modify approval policies should not implicitly be able to delete evidence of their own changes.

Reports must distinguish "approved", "granted", "used", and "revoked". An Approve decision without a grant does not prove the user ever accessed anything. A session-end event likewise does not prove target permissions were successfully removed.

## 13. Policy Operations and Error Handling

### When Risk Sources Do Not Respond

Never convert unknown into low. For mandatory data, hold or deny provisioning per defined policy. If cached data is allowed in certain cases, set clear staleness limits, authoritative sources, and applicability scopes.

Adding another human approver does not necessarily compensate for every missing signal. For example, an approver cannot verify an account is not suspended when the account-status source is unreachable and policy requires checking it.

### When Policies Change

Version policies, test representative scenarios, and define handling for pending or already-approved requests. Do not assume old approvals remain sufficient when a new rule requires two independent parties.

Observation-mode evaluation can be run before enforcing a change to observe impact on tiering and queues. Observation results do not grant privileges and do not substitute for formally activating the policy.

### Monitoring Approval Flow Quality

Useful metrics include:

- Wait time by risk tier and asset group.
- Rate of requests requiring scope reduction prior to approval.
- Rates of auto-approval, rejection, expiration, and re-approval.
- Frequency of scope modifications after decision.
- Latency from request revocation to target privilege revocation.
- Incidents of separation-of-duties conflicts, missing data, or mis-scoped grants.
- Signs of bulk rapid approvals or a single party receiving every request.

Do not optimize solely for auto-approval rate or approval speed. A fast flow that grants privileges on the wrong asset fails PAM objectives.

## 14. Practice Exercise and Verification Criteria

Use a lab environment, test accounts, and synthetic data. Create requester A, asset owner B, and independent approver C. Build three scopes: lab read, staging restart, and simulated production IAM change.

### Policy Design

Explicitly write baseline conditions, floor rules, routing criteria, approver authorities, and time-limit types. Specify the source of each signal and how missing or stale signals are handled.

A complex scoring engine is not required. A set of explainable and testable rules is sufficient for the exercise.

### Mandatory Test Cases

| Case | Test | Expected result |
|---|---|---|
| Valid low privilege | A requests reading an eligible lab asset | Policy decision recorded and accurately scoped grant issued |
| Self-approval | A also holds approver role and approves own request | Not counted as valid decision when prohibited by policy |
| Two roles, same person | B sits in two approver groups for a two-person request | Counts as only one independent identity |
| Edit after approval | Change staging to production in a new version | Old decision cannot provision the new scope |
| Stale approval screen | B approves old version after A edited request | Rejected because version is no longer current |
| Missing signal | Device posture service does not respond | Unknown handled per rule; never auto-becomes low |
| Expired before grant | Wait past approval execution validity | Do not provision using expired decision |
| Activate near window end | Start at 10:12 in a window ending 10:15 | Grant does not exceed 10:15 |
| Risk increases | Change account status or sensitivity before grant | Re-check holds or denies with reason |
| Provisioning retry | Resend same command after timeout | No extra out-of-scope grants created; reconciled |
| Revocation failure | Target fails to respond to removal command | Record pending-cleanup state, alert, and retry per runbook |
| Direct API call | Bypass UI to call activation endpoint | Server still enforces full version, authorization, and approval checks |

For each case, record input conditions, policy version, expected result, actual result, and evidence reference. Verify privileges on the target itself, not just status colors in the PAM UI.

## 15. Self-Check Questions

1. Why is strong MFA insufficient to auto-approve production administrative privileges?
2. Why should you not average risk scores across a batch of assets to choose an approval flow?
3. Which field changes must invalidate reuse of a prior approval decision?
4. Is a decision approved at 09:00 sufficient to provision access at 14:00?
5. When a signal source fails, does adding a human approver always solve the problem?

### Reference Answers

1. MFA supports authentication; privilege level, purpose, scope, and separation of duties still require verification.
2. A highly sensitive asset could be masked by multiple low-risk assets; floor rules and aggregate scope must be evaluated.
3. Requester, assets, role, actions, time bounds, and decision-relevant conditions must be version-bound.
4. Must check approval execution validity, work window, current status, and sufficient authority under policy.
5. No. Some data are mandatory technical preconditions; an approver cannot substitute with an unverified confirmation.

Risk-based approval is valuable when decisions are explainable, apply only to approved scope, and remain valid at provisioning time. Completing the approval flow is only part of PAM; JIT/JEA rights, credentials, sessions, and target revocation must preserve those approved boundaries.
