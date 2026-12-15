# Approval workflow

## 1. The role of approvals in the access lifecycle

**Approval workflow** is the process determining who must authorize a permission-change request, under which conditions, for how long, and with what evidence. In provisioning and deprovisioning, workflows commonly handle account creation, role additions, privileged access, extensions, or access-scope changes.

For example, an employee needs to read revenue reports for a 30-day project. Successful sign-in does not prove they need that access. The workflow lets accountable managers confirm business need, data owners check scope, and the system grant the exact approved permission with a specific expiration date.

Distinguish four activities:

| Activity | Question answered | Outcome |
|---|---|---|
| Authentication | Who is the acting human or workload? | Authenticated identity |
| Approval | Is this permission-change need accepted? | Decision bound to a specific request |
| Provisioning or deprovisioning | Was the change applied in the target system? | Execution result and reconciliation evidence |
| Access-time authorization | May the subject perform this action right now? | Allow or deny access |

An approved request does not create access by itself. Conversely, seeing a permission in a target system does not prove it was legitimately granted. Systems must link need, decision, execution, and actual permissions.

## 2. Components of a workflow

An IAM approval workflow typically involves these roles:

- **Requester:** person or system submitting the request. Requesters may request for themselves or on behalf of others if permitted.
- **Subject:** identity receiving or losing access; may be an employee, partner, or workload.
- **Approver:** person holding authority to decide for the scope under review.
- **Policy engine:** component applying policies to determine validity, risk level, and approval routing.
- **Workflow engine:** manages states, deadlines, decisions, and step transitions.
- **Provisioning connector:** executes changes in directories, applications, or target platforms.
- **Auditor or reviewer:** inspects evidence during audits, investigations, or access reviews.

Typical flow:

```mermaid
flowchart TD
    A[Submit request] --> B[Check identity, scope, and policy]
    B --> C{Request valid?}
    C -->|No| D[Reject or request clarification]
    C -->|Yes| E[Determine approvers and deadlines]
    E --> F[Collect decisions on request version]
    F --> G{Approval criteria met?}
    G -->|No| H[Reject, expire, or continue waiting]
    G -->|Yes| I[Re-validate before execution]
    I --> J{Still valid?}
    J -->|No| K[Invalidate decision or re-review]
    J -->|Yes| L[Execute provisioning]
    L --> M[Reconcile actual access and record evidence]
```

Workflows must clearly establish who is accountable at each step. Emailing a group without decision rules, deadlines, and terminal states does not constitute a governable approval process.

## 3. Requests must be clearly scoped and versioned

Approvers need to know precisely what they are agreeing to. A request to "grant finance system access" is too broad; a request to "grant revenue-report read role for project A for 30 days" can be evaluated and verified.

Core details include target identity, resources, actions or entitlements, business justification, validity period, and owner. For workloads, add the accountable business or technical owner.

Illustrative request payload, not a mandatory product schema:

```yaml
requestId: req-8402
requestVersion: 1
requesterId: employee-104
subjectId: employee-104
targetSystem: reporting-production
entitlementId: revenue-report-reader
scope:
  projectId: project-a
validFrom: "2026-12-01T00:00:00Z"
validUntil: "2026-12-31T00:00:00Z"
businessReason: "Reconcile project A revenue during December cycle"
```

Governance fields such as status, authorized approvers, risk tier, and policy-check results must be determined or verified by the system. Never trust client-supplied values directly for those fields. Derive requester identity from authentication context, not an arbitrary `requesterId` in the request body.

Each decision must bind to `requestId` and `requestVersion`, or to a digest of the content requiring approval. Digests detect content tampering; they do not replace authenticating approvers or checking authority.

If after approval, the requester changes read to write, adds resources, or extends duration, the old decision no longer covers the new scope. The system creates a new version and re-evaluates affected steps. Only edits that do not alter decision substance—such as adding contact notes—may retain prior approvals if policy explicitly allows it.

## 4. Choosing approval routes based on risk

Not every permission needs the same number of approvers. Adding too many steps to every request causes delays and rubber-stamping. Routing must be commensurate with permission impact and existing controls.

| Change type | Example routing | What must be confirmed |
|---|---|---|
| Baseline job-role permissions | Automated under approved policy | Identity, unit, and eligibility conditions remain valid |
| On-request internal data read | Manager or resource owner | Business need and scope |
| Sensitive data permissions | Data owner plus control reviewer per policy | Data scope, purpose, duration, and protection obligations |
| Production admin access | System owner and independent approver per policy | Privilege level, usage window, and monitoring capability |
| Permissions creating separation-of-duties conflict | Block or route to dedicated exception flow | Conflict, accountable party, and compensating controls |

These are design examples, not rigid rules for every organization. Managers usually know job duties yet may lack expertise to assess permissions in specialized systems. Application owners know entitlement semantics yet may need managers to confirm employee assignments.

### Sequential, parallel, and composite conditions

**Sequential** approvals suit cases where later decisions depend on earlier ones. **Parallel** approvals cut wait times when parties review independently. Either way, workflows must define completion conditions: all mandatory parties agree, one authorized representative per group, or a minimum number of independent approvals.

For example, if policy requires both manager and data owner to agree, manager approval alone is insufficient. If one person holds both roles, check whether policy requires two independent individuals or merely confirming both responsibilities. Never count one person as two when the control requires independent oversight.

### Self-approval and separation of duties

A requester should not self-approve permissions merely by belonging to an approver group. Checks must inspect actual identities and relationships among requester, subject, and approver; switching accounts or submitting on behalf of oneself must not bypass controls.

For high-risk access, policy may require the approver to differ from both subject and manual executor. If no eligible approver is found, route to a designated escalation path or fail closed—never auto-approve.

## 5. Separating decision state from execution state

A common design flaw is using a single `APPROVED` state to tell users "you now have access." Approval may finish while connectors have not run, targets are down, or only partial access was applied.

Track two dimensions separately:

| Dimension | Illustrative states | Meaning |
|---|---|---|
| Decision | `REQUESTED`, `UNDER_REVIEW` | Not yet eligible for execution |
| Decision | `APPROVED` | Specific content accepted; execution conditions still require checking |
| Decision | `REJECTED`, `CANCELLED`, `EXPIRED` | Must not be used to grant new access |
| Decision | `INVALIDATED` | Prior decision invalidated by relevant changes |
| Execution | `NOT_STARTED`, `QUEUED`, `APPLYING` | Effective access not yet confirmed |
| Execution | `APPLIED`, `VERIFIED` | Change sent or applied; `VERIFIED` carries reconciliation evidence per defined criteria |
| Execution | `FAILED`, `PARTIALLY_APPLIED` | Change has not fully reached desired state |

State names may vary by system. What matters is never inferring execution outcomes from business decisions.

Every state transition must verify current state, request version, actor permissions, and time conditions. A decision arriving after cancellation must never resurrect the request. Commands submitted from stale UI views must be rejected or require reloading fresh data.

## 6. Ensuring decisions remain valid at execution time

Hours can pass between approval and provisioning. Meanwhile, the subject might leave, transfer departments, develop a duty conflict, or cancel the request. Approvers might also lose authority or resources be reclassified.

Before provisioning, re-check at minimum:

1. Executing request and version still match what was approved.
2. Request is not cancelled, expired, or invalidated.
3. Subject remains eligible to receive access and meets application conditions.
4. Mandatory approvals remain complete and valid under policy.
5. Permissions, resources, and duration do not exceed approved scope.
6. Mandatory checks like separation of duties still pass.

When policies or authorities change, organizations must determine whether prior decisions stay valid or require re-review. Record the policy version used and fresh checks rather than treating historical approvals as valid indefinitely.

The pseudocode below expresses conditions only, not a full concurrency-safe implementation:

```text
function prepareProvisioning(requestId, expectedVersion):
    request = loadRequest(requestId)
    require request.version == expectedVersion
    require request.decision == APPROVED
    require now < request.approvalExpiresAt
    require now < request.validUntil
    require subjectIsEligible(request.subjectId)
    require mandatoryApprovalsAreValid(request)
    require currentPolicyAllowsExecution(request)

    recordProvisioningIntent(request.id, request.version,
                             request.entitlementId, request.scope)
```

For requests with future start times, schedule or apply appropriate effective-date enforcement so access never opens early.

### Races between granting and revoking access

Checking state before calling a connector still leaves a gap: right after checking, a termination event may occur while the grant command is in flight to the target system.

Workflows must coordinate state versions, transition locks, and external sync mechanisms. One pattern persists execution intent and events in one local transaction, then delivers via outbox to connectors. However, an outbox only improves reliable event delivery; it does not merge IAM's database and target systems into one atomic transaction.

Upon deprovisioning, invalidate old grant requests, block pending commands, and handle already-dispatched commands. If targets support versioning or conditional updates, reject stale commands there. Otherwise, apply compensating revocation, reconcile, and alert until closure is verified. Internal locks alone cannot stop an old command already executing in a remote system.

## 7. Retryable execution without unintended duplicate grants

Connectors may time out after targets already applied changes. Uncontrolled retries issuing fresh create commands can duplicate accounts, fire multiple invitations, or grant unintended entitlements.

Operations should carry stable identifiers for the same execution intent—such as combining request ID, version, target system, and specific mutation. Where targets support idempotency keys, pass the same key on retries. Otherwise, connectors must read and reconcile target state by stable identifier before deciding to create, update, or leave unchanged.

Never reuse one key across two different payloads. When versions or scopes change, distinguish it as a new intent and re-evaluate validity.

For multi-system requests, success in system A and failure in system B must report as partial completion. Policy must state whether to retain granted parts or compensate. Before compensating revocation, inspect grant origins and current state to avoid wiping valid access from other requests.

Users should receive "ready to use" notices only after meeting real verification criteria. With async sync, notify "approved, provisioning in progress" alongside status and support contacts.

## 8. Deadlines, rejections, delegations, and clarification requests

Distinguish **approval wait timeouts** from **access validity durations**. A request may expire if unreviewed after two days, whereas granted access lasts 30 days. Approvals can also expire independently: stale approvals require re-confirmation before execution.

Key operational rules:

- **Timeout:** send reminders, escalate per defined routes, or close the request. Silence must never count as consent.
- **Rejection:** store rejecter and reason; requesters may submit a new request or revise into a new version per policy.
- **Request for more info:** hold in pending-info state; do not treat as approval.
- **Delegation:** permit only within valid scope and delegation timeframes; re-check self-approval and independence rules.
- **Cancellation:** halt unstarted steps; if access was already applied, execute separate revocation and verify outcomes.
- **Renewal:** re-evaluate need, subject status, and risk; never copy old approvals endlessly by default.

Reminder emails may link to review pages, yet knowing a URL confers no approval authority. When approvers act, servers must still authenticate sessions, authorize server-side, and enforce anti-CSRF protections. Sensitive decisions may require step-up authentication per policy.

Review screens should display specific entitlements, resources, durations, relevant existing access, and notable risks. Avoid bulk-approve buttons that obscure critical differences between requests.

## 9. Deprovisioning and emergency access

### Revocations must not stall in provisioning approval queues

Do not apply the same approval queues mechanically to every revocation. When authoritative HR confirms an exit, or qualified incident signals fire per policy, disable and revoke promptly under defined workflows. Waiting for managers to click approve per app extends exposure windows.

This does not mean anyone can issue arbitrary disable commands. Event sources, requesters, and deprovisioning triggers remain controlled. For routine potentially disruptive revocations, organizations may require coordination and approval; separate those from confirmed exits and emergency response.

Disabling accounts and deleting accounts also differ. Deletion may wait for data handover or retention rules. Never delay immediate access blocking waiting for data-deletion approvals.

Closing an IdP account may leave local app sessions, tokens, API keys, and direct grants intact. Deprovisioning evidence must reflect actual processed scope, limitations, and remaining items—not merely "revocation request approved."

### Emergency access

Emergencies may require dedicated break-glass workflows with pre-defined triggers, narrow scope, short durations, identity logging, alerts, and post-use review. Depending on policy, certain approvals may streamline or shift to post-event audit; accountabilities must still be recorded.

Break-glass must never become everyday privilege usage. Verify access expired or was revoked post-incident rather than just closing tickets.

## 10. End-to-end example: production report read access

Lan needs `revenue-report-reader` for project A for 30 days. Example organizational policy requires manager confirmation of business need and independent data-owner consent.

1. Lan signs in and submits a self-request. System checks Lan is active, the entitlement exists, scope is valid, and duration sits within limits.
2. System creates version 1, resolves both approvers from authoritative sources, and records the approval route. Lan cannot directly edit the approver list.
3. Manager and data owner view the exact same version. Manager approves, yet the request stays pending until both mandatory decisions arrive.
4. Data owner approves. Decision transitions to `APPROVED`; execution remains `NOT_STARTED` or `QUEUED`.
5. Before granting, system re-checks HR status, version, duration, and policy rules. If Lan already left, the stale request cannot continue granting.
6. Connector applies the change using a stable operation ID, then reconciles subject, entitlement, and scope at the target. With sufficient evidence, execution transitions to `VERIFIED`.
7. System tracks expiration. If the app lacks time-bound grants, scheduled revocation and reconciliation are required; recording an end date in IAM alone will not make app permissions vanish.
8. Upon expiration, access is revoked and verified. If continuation is needed, Lan submits a renewal request to re-evaluate need.

If at step 3 Lan changes the request to `revenue-report-editor`, the system must create a new version. Approval for read access must never grant edit access. If a connector fails at step 6, surface the execution failure and handle retries or reconciliation—never ask approvers to re-approve just to mask technical errors.

## 11. Audit evidence and operational monitoring

Adequate records must answer: who requested, who received access, who decided, on what exact content, which policy applied, and how actual permissions changed.

Events should correlate via request ID and operation ID, capturing:

- Requester and subject identities; entitlement, resources, scope, and duration.
- Request version, creation timestamp, and decision-impacting edits.
- Approval route, approver identities, verified authority or delegation, decisions, and reasons.
- Policy version, mandatory check outcomes, and approved exceptions.
- Execution attempts, retries, redacted responses, and reconciliation evidence.
- Cancellations, expirations, renewals, revocations, and incomplete items.

Store logs in access-controlled stores with appropriate integrity protections; never let requesters alter decision history. Clock sync helps correlate events, though ordering and versions remain necessary for delayed messages.

Never log passwords, tokens, or secrets in request justifications, notifications, or logs. Business reasons and HR details can also be sensitive, so minimize stored data, restrict readers, and apply retention limits.

Useful metrics include per-step wait times, overdue requests, escalation rates, approval-to-access latency, provisioning failures, expired unrevoked access, and break-glass usage frequency. Never optimize solely for fast approval rates; fast workflows granting wrong scope still fail.

## 12. Design flaws to recognize

| Flaw | Consequence | Control |
|---|---|---|
| Treating `APPROVED` as access active | False notifications and missed connector failures | Separate decision, execution, and reconciliation evidence |
| Allowing post-approval edits without bumping version | Grants broader access than approved | Bind decisions to scope and version |
| Checking approver authority only in UI | APIs can bypass controls | Enforce server-side checks at decision time |
| Self-approving via alternate account or role | Breaks independence | Correlate identities and relationships per policy |
| Auto-approving on timeout | Turns non-response into grants | Remind, escalate, or expire requests |
| Uncontrolled retries | Duplicates or unintended mutations | Stable operation IDs and state reconciliation |
| Failing to block old grants post-deprovisioning | Access can reappear | Invalidate old requests, version control, compensating revocation |
| Recording duration without enforcing revocation | Permissions outlive approval | Enforceable expiration or verified revocation schedules |

## 13. Self-check questions

1. Why might an approved request still not yield usable permissions?
2. What must happen when a requester expands scope after receiving one approval vote?
3. If one person is both manager and data owner, when does a single approval fail policy?
4. How should delayed grant messages arriving after a termination event be handled?
5. Why does a connector timeout not prove the target operation failed?
6. What evidence shows an expired permission was actually revoked?

A governable approval workflow connects business need to authoritative decisions, immutable scopes, and verified execution outcomes. Its value lies in proving the right person received the right access for the right duration, while handling edits, errors, and revocations across the entire identity lifecycle.
