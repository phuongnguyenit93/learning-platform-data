# Reject and Reasons

## Lesson Objectives

In a Privileged Access Management (PAM) approval workflow, **Reject** is the decision not to accept a specific privileged access request. This decision must stop that request from continuing to privilege issuance, while explaining enough for the requester to know what to do next and for the organization to audit the basis.

A Reject button without a reason easily becomes a frustrating bottleneck. An overly detailed reason, however, can leak sensitive data or create another place holding secrets. Good design controls both the decision's effect and how reasons are stored, shown, and used.

After this lesson, you can:

- Distinguish rejection from requesting more information, expiration, cancellation, and technical failure.
- Design reason codes alongside helpful, data-minimized explanations.
- Determine who may reject and which request revision the decision targets.
- Handle concurrency across Reject, Approve, request edits, and provisioning.
- Generate audit evidence and resubmission workflows without reusing old approvals.

## 1. What Is Being Rejected in PAM?

A PAM request typically specifies requester, assets, role, actions, duration, and business basis. Reject must bind to that exact scope, not merely a username or generic ticket ID.

For example, Lan requests administrative privileges across the entire staging cluster for two hours to restart one service. The asset owner rejects because scope exceeds need. A reasonable decision might be:

> This request asks for cluster-wide administrative privileges, whereas the described task only needs checking and restarting one service. Please submit a new request with the scoped operator role on the designated service and a duration matching the change window.

The approver is rejecting the **current request**. They are neither declaring Lan can never access staging nor granting an alternative role via comment text.

A rejection decision has three outputs that must stay consistent:

1. **Processing state:** the request is no longer eligible to proceed to provisioning in that flow.
2. **Explanation:** carries a reason code and details appropriate for the audience.
3. **Evidence:** shows who decided, under what authority, and for which request version and policy.

## 2. Reject Is Not Equivalent to Every Non-Grant Outcome

| Outcome | Nature | Typical next step |
|---|---|---|
| REJECTED | An authorized party decided not to accept | Review reason; remediate and submit new request if appropriate |
| POLICY_DENIED | System determined conditions or policy disallow it | Address baseline condition or follow permitted exception flow |
| NEEDS_INFORMATION | Insufficient data to decide; no privilege granted | Supplement info per versioning rules |
| EXPIRED | Request or wait window timed out | Submit request for a new window and re-evaluate |
| CANCELLED | Authorized party cancelled and does not wish to proceed | End request; do not treat as a rejection |
| TECHNICAL_FAILURE | Error occurred evaluating, saving decision, or integrating | Fix error, check real state, and retry safely |

State names vary by product; semantic distinctions are what must be preserved.

A ticket-lookup API timeout does not prove the ticket is invalid. Never record "rejected due to invalid ticket" when the system only knows "ticket could not be verified".

If policy blocks provisioning when mandatory evidence is missing, the system can still hold or block the request. Reasons must state the actual fact—unable to verify condition—rather than fabricating conclusions about the requester.

### When to Request Clarification Instead of Rejecting

If missing information can be supplied without changing privilege scope, a needs-information state may fit better than Reject. However:

- Grant no privileges while waiting.
- Define clearly which fields can be supplemented and which alter privilege scope.
- Never let users edit assets, roles, or durations while keeping an old version's approval.
- Enforce a wait deadline so requests do not linger indefinitely.

If the system lacks a clarification state, rejecting the current request with guidance to resubmit works—provided messaging makes clear it is not a permanent ban.

## 3. Useful Rejection Reason Categories

A reason taxonomy should be stable enough for reporting without being so granular that approvers pick randomly. Separate machine-oriented **reason codes** from human-oriented **explanations**.

| Illustrative reason code | Scenario | Guidance that can be provided |
|---|---|---|
| SCOPE_EXCEEDS_TASK | Role or asset count exceeds task need | Narrow role, actions, and target set |
| BUSINESS_CONTEXT_INSUFFICIENT | Insufficient business basis to approve | Supply work details via proper process |
| CHANGE_WINDOW_MISMATCH | Requested time does not match verified change window | Pick matching window or update business approval |
| REQUESTER_NOT_ELIGIBLE | Requester is ineligible to request this privilege | Contact access-management lead; do not self-add groups |
| SEGREGATION_OF_DUTIES_CONFLICT | Policy separation-of-duties conflict exists | Choose another operator or permitted flow |
| DUPLICATE_REQUEST | Equivalent request already in progress | Track existing request if authorized to view |
| SECURITY_REVIEW_REQUIRED | Needs routing to security review workflow | Use designated support channel |
| OTHER | Uncategorized case | Require sufficient explanation with data controls |

These codes are design examples, not a mandatory list for any platform.

### Preserve Reason Code Integrity

Do not pick a code like `SECURITY_REVIEW_REQUIRED` simply because an approver did not want to read the request. Reason codes must reflect real grounds.

Do not pick `DUPLICATE_REQUEST` when two requests differ in assets or windows. Requesters also must not browse everyone else's requests just to check for duplicates.

Monitor `OTHER` usage. If a reason recurs frequently, expand the taxonomy through policy governance rather than letting analytics rely solely on free text.

### One Request with Multiple Issues

Store one primary code plus secondary codes, or an array of reasons per system schema. Distinguish:

- Verified issues.
- Items lacking sufficient data.
- Remediation tips that do not guarantee future approval.

Never promise "fix just this one field and access will be granted" when remaining conditions still require re-evaluation.

## 4. Writing Clear, Actionable Reasons

A good explanation typically has three parts:

1. **Observation:** which request attribute does not fit.
2. **Basis:** which requirement or policy applies, at a disclosable level.
3. **Next step:** what the requester should do or whom to contact.

### Comparison Examples

| Weak explanation | More useful explanation |
|---|---|
| "No." | "Requested role grants cluster-wide admin, exceeding the described single-service restart task. Submit a request with the scoped operator role." |
| "Wrong time." | "Requested access falls outside the verified change window. Select an aligned window or update work approval before resubmitting." |
| "Missing ticket." | "No verifiable work reference was provided for this request. Add one via the designated field; do not paste sensitive data into the reason box." |
| "You aren't trusted." | "Your identity does not currently meet eligibility criteria for this privilege type. Contact the access-management lead to check eligibility." |

Language should focus on the request and control criteria. Avoid speculating on motives, making personal remarks, or recording unverified investigative conclusions.

### Specific Enough Without Exposing Sensitive Details

Public-facing explanations must avoid revealing:

- Credentials, tokens, cookies, or URLs carrying secrets.
- Asset lists the requester is unauthorized to know.
- Unnecessary personal data of other individuals.
- Fraud-detection internals, investigation indicators, or thresholds enabling evasion.
- Full contents of incidents or tickets holding sensitive data.

For cases under investigation, the requester may see "Request requires review via the security support channel", while detailed grounds stay inside access-controlled internal records.

Messages omitting detail for security reasons still require a clear resolution channel. Do not leave users guessing how many times to resubmit or pinging random approvers.

## 5. Separating Requester Messages from Restricted Notes

A model might store:

```yaml
# Illustrative data model.
decision: REJECT
reason_code: SCOPE_EXCEEDS_TASK
requester_message: >
  Requested role exceeds the described task scope.
  Please submit a new request with a scoped operator role.
restricted_note_ref: review-note-example-21
policy_reference: pam-scope-example-v4
```

`requester_message` holds only content cleared for the requester. `restricted_note_ref` points to an internal note when truly needed; not every rejection requires a secret note.

Separating these fields only works if APIs, UI, exports, emails, and search all enforce authorization. Hiding an input box on screen while returning internal notes in JSON still leaks data.

Permission to view decisions does not imply permission to read all linked investigation files. Enforce access controls per referenced object.

### Treat Reason Text as Untrusted Input

Authorized approvers can still accidentally enter dangerous content or have their accounts abused. For free text:

- Enforce length limits and format validation.
- Render as escaped text; support markup only with safe sanitization.
- Prevent newline injection creating fake log lines or structured events.
- Never execute commands, fetch URLs, or evaluate templates from reason text.
- Avoid auto-expanding link previews causing the service to hit arbitrary URLs.
- Maintain data-governance procedures for handling accidentally pasted sensitive data.

Do not allow file uploads on every Reject screen unnecessarily. If attachments exist, store them in access-controlled repositories, scan as supported, and manage lifecycles rather than dumping them into logs.

## 6. Who May Reject, and When?

Rejection authority must be checked server-side for the **specific request**. Being an approver for staging grants no authority to alter states on production requests.

Typical checks include:

- Decision maker's identity is active.
- Holds authority for the assets, privilege type, and current approval step.
- Violates no applicable independence or separation-of-duties rules.
- Delegation is active and in-scope, if used.
- Request is currently in a state accepting decisions.
- Version being acted on matches current version.

If the caller lacks authority, reject the API action itself. Never record a valid Reject decision and check permissions afterward.

### Distinguish Rejecting a Request from Rejecting an API Call

An HTTP 403 when an unauthorized user clicks Reject is an API access-control denial. It does not mean the requester's PAM request became `REJECTED`.

Similarly, an HTTP 409 due to a stale version means the decision was not accepted against the current version. UI must report accurately rather than showing success just because a button was clicked.

### Impact in Multi-Approver Workflows

Policy must define whether one Reject terminates the entire request. For instance, a flow may require two-party consensus where a single valid rejection ends the request.

Never assume two Approves "outvote" one Reject via majority count. If an organization has a reconsideration or escalation process, model it explicitly with corresponding authority and evidence.

UI should clarify whether the approver is ending the request or only declining their responsibility. Ambiguous states cause parties to disagree on whether provisioning can happen.

## 7. Binding Decisions to the Exact Version

Suppose request `req-example-307` at version 2 asks for cluster-wide admin. Lan edits it to version 3, asking only for service restart. An approver still viewing version 2 clicks Reject.

The server must not blindly apply that decision to version 3. The approver should review the scope actually awaiting decision.

Submitted payloads might include:

```json
{
  "request_id": "req-example-307",
  "expected_request_version": 2,
  "decision": "REJECT",
  "reason_code": "SCOPE_EXCEEDS_TASK",
  "requester_message": "Requested role exceeds the described task scope.",
  "idempotency_key": "decision-example-f80c"
}
```

This is an illustrative payload. Approver identity, authority, decision timestamp, and request state must be determined server-side; never trust client-supplied equivalents.

If the version no longer matches, the API returns a conflict and prompts a reload. Never silently rewrite `expected_request_version` to make a stale decision succeed.

### Do Not Erase History on Resubmission

A new request may reference a rejected one so reviewers understand what changed. However:

- Old decisions remain bound to old scope.
- New requests must undergo condition evaluation and re-approval.
- Prior approvals before a rejection must not copy over to the new scope as valid authority.
- References must not expose prior requests to unauthorized viewers.

If the platform supports reopening the same request, create a new version or review round with explicit history. Never overwrite `REJECTED` with `APPROVED` and delete traces of the old reasoning.

## 8. States and Concurrency Between Decisions

An illustrative manual-decision state model:

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL
    PENDING_APPROVAL --> REJECTED: Valid Reject
    PENDING_APPROVAL --> APPROVED: Sufficient valid decisions
    PENDING_APPROVAL --> NEEDS_INFORMATION: Needs clarification
    PENDING_APPROVAL --> EXPIRED: Expired
    PENDING_APPROVAL --> CANCELLED: Valid cancel
    NEEDS_INFORMATION --> PENDING_APPROVAL: Updated revision
    APPROVED --> PROVISIONING: Re-verify before grant
    PROVISIONING --> ACTIVE: Provisioning succeeded
    ACTIVE --> REVOKING: Revoke
    REVOKING --> CLOSED: Completion confirmed
    REJECTED --> [*]
```

In this model, `REJECTED` terminates the current review round. If work continues, the requester creates a new request or review round per workflow.

### Approve and Reject Arriving Almost Simultaneously

Never use browser timestamps to decide who "clicked first". Server-side consistency is required, such as database transactions checking state and version.

If a valid Reject is recorded and transitions to `REJECTED`, a subsequent Approve must never resurrect the request. Conversely, if the request already left a decision-accepting state, the Reject endpoint must report conflict or current state—never pretend rejection succeeded when it had no effect.

If withdrawing an approval after `APPROVED` is needed, design a separate **withdraw/revoke approval** action. For already-provisioned access, use a revocation flow rather than overloading a Reject button for everything.

### Decision Recording and State Transitions Must Be Consistent

A dangerous bug is saving "Rejected by B" while leaving the request eligible for provisioning. Ensure decision persistence and state transitions are consistent in the authoritative data store.

If emitting events or notifications to external systems, use durable messaging tied to the state change (such as an outbox pattern). Never rely on a sent email as proof that state updated.

### Retries Must Not Create Divergent Decisions

Idempotency keys handle users clicking again after network drops. Same key with same payload returns the recorded result; same key with different payload must trigger conflict detection.

Idempotency does not replace authorization or version checks. A fresh key likewise cannot record a decision on an already-terminated request.

## 9. Does Reject Truly Prevent Provisioning?

A secure system checks authoritative state along the provisioning path. Disabling a UI button or clearing a queue item is insufficient.

### Before Provisioning

Credential brokers or IAM provisioners must verify the request remains valid, sufficiently approved, at the right version, within timeframe, and neither cancelled nor withdrawn per model. After Reject, never issue credentials or create grants from stale approval caches.

The gap between checking and acting on targets must also be addressed. No local workflow database transaction automatically wraps IAM updates on independent target systems.

Practical designs coordinate state, pre-execution checks, correlated provisioning jobs, and reconciliation. If access was created during a race or integration glitch, detect and revoke it rather than just patching UI status.

### When Privileges Already Exist

Reject normally applies before provisioning. If an issue surfaces after access is active, execute appropriate revocation:

1. Block opening new sessions or retrieving new credentials from the related grant.
2. Close or invalidate sessions per policy and integration capability.
3. Remove JIT privileges and revoke target tokens or sessions where supported.
4. Verify outcomes at the target.
5. Record remaining cleanup and alert if incomplete.

Rotating a password does not always invalidate issued tokens or cookies. Closing a PAM session likewise does not prove target permissions were removed.

### Do Not Accidentally Revoke Unrelated Privileges

Lan may hold a valid read-only grant from another request while a new admin request is rejected. Rejecting the new request is not automatically grounds to revoke all of Lan's access.

If account compromise is suspected, incident response may require broader revocation. That action needs its own basis and incident linkage, not inference from a Reject caused by a wrong maintenance window.

## 10. Notifications, Resubmission, and Reconsideration

### Minimum Notification Content

Requesters need request ID, outcome, timestamp, disclosable reason, and next steps. Never send secrets, internal notes, or investigative files via email or chat alerts.

Notification links must lead to an authenticated, access-controlled system. Never let a forwardable URL become a way to read internal reasons.

If notification delivery fails, the rejection state must still persist in the main system. Retry notifications and log delivery failures, rather than rolling back a rejection because an email failed.

### Resubmission Is Not Approver Shopping

Allow requesters to fix justification or scope and resubmit through official channels. Track related resubmissions to detect guidance issues or control-evasion attempts.

Do not assume every resubmission is malicious. Users may misunderstand which role fits or face poorly documented privilege catalogs.

Prevent patterns where requesters open multiple parallel copies and keep whichever gets approved first. Duplicate checks, reasonable rate limits, and scope-linked history may be warranted.

### Reconsideration and Resolving Disagreements

Organizations may define a reconsideration process with asset owners or independent reviewers. Define:

- Who has authority to reconsider.
- What new evidence or changes are required.
- Whether a new request or review round is created.
- Which scope and timeframe the new decision covers.

No access is granted while waiting merely because the requester appealed. Never use operational pressure or private DMs to convert a Reject into an out-of-band Approve.

If genuinely urgent, follow a designed emergency or break-glass path with dedicated conditions, limits, and evidence. An "urgent" label does not bypass a rejection.

## 11. Audit Data for Reject Decisions

An event schema might look like:

```json
{
  "event_type": "pam.approval.request_rejected",
  "decision_id": "decision-example-55",
  "request_id": "req-example-307",
  "request_version": 2,
  "scope_reference": "scope-example-307-v2",
  "actor_id": "user-service-owner",
  "authority_reference": "authority-example-staging-owner",
  "reason_code": "SCOPE_EXCEEDS_TASK",
  "requester_message_reference": "message-example-55",
  "policy_version": "pam-approval-example-v4",
  "previous_state": "PENDING_APPROVAL",
  "new_state": "REJECTED",
  "recorded_at": "2026-01-01T08:05:00Z",
  "correlation_id": "corr-example-307"
}
```

This is an illustrative schema. Timestamps must come from trusted systems using consistent conventions; never rely on user timestamps as proof of transaction ordering.

Preserve decision history and authorized edits. If correcting typos or redacting accidentally pasted sensitive data, follow a governed procedure with audit trails; never let approvers silently rewrite reasons after a dispute.

Protect the audit store from unauthorized modification or deletion, control export permissions, and enforce appropriate retention policies. Retention periods depend on organizational needs and applicable regulations—no single number fits all deployments.

### Traceability to Credentials and Sessions

During investigations, trace:

```text
request + version
    -> decision and final state of review round
    -> provisioning jobs if any
    -> related grant / credential lease / session
    -> actual target permissions and revocation outcomes
```

For requests rejected before provisioning, expect zero valid provisioning jobs afterward. If any appear, investigate execution bugs or workflow bypass paths.

Seeing a single Reject event is insufficient to conclude the target holds no user access. Distinguish request-specific rights from standing access or other independent grants.

## 12. Monitoring Reason Quality and Rejection Flows

Metrics that help improve workflows include:

- Rejection rate by reason code and privilege type.
- Rate of `OTHER` usage or overly brief explanations.
- Resubmission counts caused by unclear explanations.
- Time from request submission to decision.
- Rate of requests switching to narrower roles after rejection.
- Count of decisions failing due to stale UI or versions.
- Count of rejections failing to block provisioning paths.
- Count of notifications or exports leaking unauthorized details.
- Count of edited reasons or reasons containing sensitive data.

Never set quotas like "must reject a certain percentage". High rates may stem from poor role descriptions, unguided requesters, or flawed policies; low rates likewise do not prove approvers are doing a good job.

If an approver rejects batches without basis, review their authority, workload, and action history under governance rules. Rejections can disrupt work and require oversight too.

## 13. Verifiable Practice Exercise

Run in an authorized lab using simulated assets and test accounts. Production credentials are unnecessary to test approval workflows.

### Setup

Create requester A, approver B with staging authority, and C lacking authority on that asset. Set up a read-only role, a restart role, and a broad admin role. Configure the request workflow with observable audit logs.

Define at least three reason codes and explanation templates. Document when to use Reject, when clarification is needed, and when it is a technical error.

### Test Cases

| Case | Action | Expected result |
|---|---|---|
| Valid rejection | B rejects broad request with proper reason | Request terminates per policy, audited, zero grants |
| Unauthorized caller | C calls Reject API directly | Action denied; A's request state unchanged |
| Missing mandatory reason | B submits decision lacking required code or text | Incomplete decision is not recorded |
| Stale version | B acts on stale screen after A edited scope | Conflict reported; prompted to review current version |
| Approve after Reject | Submit Approve after valid Reject took effect | Does not revive request or create grant |
| Reject after Active | Call reject endpoint on already-granted access | Does not falsely claim revoked; directs to revocation flow |
| Decision retry | Resend same idempotency key and payload | Does not spawn two distinct decisions |
| Same key, different payload | Reuse key while changing reason or target | Conflict detected; old decision preserved |
| Internal note leakage | A inspects API, email, and exports available to them | Never receives restricted notes |
| Markup in content | Submit HTML-like strings or log-newline characters | Safely escaped; no execution or forged events |
| Notification failure | Simulate unresponsive notification service | Request still rejected; delivery failure tracked |
| Resubmission | A submits new revision with narrowed role | Re-evaluated freshly; no carryover of old approvals |
| Privilege reconciliation | Inspect grants and sessions after Reject | Zero rights spawned from blocked request; independent rights distinguished |

For concurrency testing, send Approve and Reject near-simultaneously multiple times in the lab and check authoritative state. Outcomes must follow published state transitions rather than depending on which UI refreshed first.

### Evidence to Submit

Record request version, actor identities, reasons, API responses, final state, audit events, and privilege checks on targets or simulated provisioners. Redact sensitive data before sharing reports.

If outcomes involve provisioning or cleanup failures, document verification boundaries accurately. Never infer "no access exists" solely from a red status badge in the UI.

## 14. Common Mistakes

**Requiring only a free-text reason box.** Data is hard to analyze, lacks guaranteed justification, and easily captures secrets. Combine stable reason codes with appropriate explanations.

**Auto-rejecting all integration errors.** Requesters get false information about business basis and resubmit pointlessly. Separate verification errors from confirmed failed conditions.

**Allowing post-Reject edits that keep prior approvals.** Old decisions never accepted the new scope. Enforce fresh evaluation rounds and explicit version bindings.

**Hiding internal notes only in the UI.** APIs or exports can still leak them. Enforce read permissions server-side across every channel.

**Equating Reject with revocation.** Rejecting does not close sessions, strip target IAM, or invalidate existing tokens. Use dedicated, verified revocation flows.

**Evaluating approvers solely by speed.** Fast, unsubstantiated decisions create risk and drive repeated resubmissions. Reason quality and control effectiveness matter more than click counts.

## 15. Self-Check Questions

1. Why should a ticket-lookup timeout never be logged as "invalid ticket"?
2. Should a Reject tied to version 2 automatically apply to version 3 with modified scope?
3. Why is closing a request in the UI insufficient to guarantee credentials are not issued?
4. What should the requester see, and what should stay restricted to internal records?
5. If privileges are already Active, why use revocation instead of merely flipping status to Rejected?

### Reference Answers

1. A timeout only indicates unverified status, not false data; states and reasons must reflect what is actually known.
2. No. Decisions must bind to the reviewed scope; new versions need version checks and fresh workflow processing.
3. Provisioners must check authoritative state, avoid stale caches, and reconcile running jobs.
4. Requesters need outcome, actionable reason, and next steps; secrets, unnecessary personal data, and investigation details must stay protected.
5. Workflow status alone does not affect target sessions, grants, or tokens; revocation actions must execute and be verified.

A quality Reject decision both blocks unsuitable requests from reaching provisioning and leaves behind proportionate explanations and evidence. When requesters understand how to remediate, approvers hold clear accountability, and systems enforce state transitions faithfully, rejection flows become an operable, auditable pillar of privileged access control.
