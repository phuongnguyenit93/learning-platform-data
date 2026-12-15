# What Is Approval in an Approval Workflow and IAM Identity Lifecycle Management?

**Approval** is an authoritative decision on **whether a request to grant, change, retain, or revoke access is permitted under policy**. In Identity and Access Management (IAM), approval helps establish *who has the authority to allow a subject to receive an entitlement, on which resource, for what reason, and for how long*. The decision must be recorded traceably, bound to the exact request version, and verified prior to provisioning.

For example, an employee needs permission to approve invoices in an ERP system. Their manager can confirm the business need, the application owner evaluates the technical impact, and the data owner confirms the data scope. Only after the approval policy is satisfied can the workflow grant the appropriate role. **Approval does not mean access has already been granted**: updating the role in the ERP system and verifying effective access are subsequent steps.

In the **Joiner–Mover–Leaver (JML)** model, approval supports initial access provisioning, re-evaluating access upon role changes, managing time-bound exceptions, and verifying revocation. Approval connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reconciliation** to reduce residual access.

## 1. What Problem Does Approval Solve?

If any user could add themselves to an administrative group, accounts or roles would lose their control meaning. Approval establishes boundaries of responsibility among the **requester**, **beneficiary**, **decision maker**, and **enforcement system**.

| Problem | Role of approval | Limitation to remember |
| --- | --- | --- |
| Unjustified access requests | Validates business purpose | Does not replace resource checks and least privilege |
| Sensitive permissions granted arbitrarily | Forces the appropriate owner to decide | Does not replace SoD or MFA |
| Access exceeding its intended duration | Approves scope and expiration date | Requires actual revocation at the target |
| Difficulty determining accountability | Records the approver and rationale | Logs must maintain integrity and be protected |
| Role changes causing accumulated permissions | Reviews old and new access | Mover requires removing old access, not only granting new access |
| Former personnel retaining access | Tracks exceptions and verifies revocation | Leaver should not wait for unnecessary manual approval to execute emergency blocking |

**Approval is a governance control, not runtime authorization itself.** An API must still evaluate subject–action–resource–context on every critical action even when the request was previously approved.

## 2. Distinguishing Approval, Authentication, Authorization, and Provisioning

| Activity | Question | Example |
| --- | --- | --- |
| **Authentication (AuthN)** | Who is the user signing in? | IdP verifies passkey/MFA |
| **Approval** | Has an authorized person/mechanism agreed to grant this access? | Data owner approves read access to confidential data |
| **Authorization (AuthZ)** | Is the current request allowed to execute? | ERP allows or denies `invoice.approve` |
| **Provisioning** | How is the access configured on the target? | SCIM or connector updates group membership |
| **Reconciliation** | Does granted/actual access match the desired state? | Read back ERP role and compare against approval |
| **Audit** | Who decided, what was done, when, and what was the outcome? | Store request ID, decision, role, and evidence |

**A successful SSO sign-in does not replace approval** for sensitive permissions. **A successful approval also does not replace backend authorization**: someone approved for the `report-reader` role still cannot read reports belonging to another tenant.

## 3. Actors Involved in an Approval Workflow

| Role | Typical responsibility | Risk if missing |
| --- | --- | --- |
| **Requester** | Submits the request and explains the need | Incomplete request |
| **Beneficiary** | Person or workload actually receiving the access | Provisioned to the submitter's account by mistake |
| **Line manager** | Confirms the employee's assignment | Lack of business justification |
| **Application owner** | Governs roles and system impact | Technically inappropriate access granted |
| **Data/resource owner** | Approves access to data/resources | Over-scoped access |
| **Security/IAM** | Checks policy, SoD, risk, and process | Approvals violating controls |
| **Sponsor** | Sponsors partners/contractors under contract | B2B accounts lacking an accountable owner |
| **Provisioning service** | Executes the decision on the target system | Decision is never implemented |
| **Auditor** | Verifies evidence and control effectiveness | Difficult to detect erroneous grants |

One person may hold multiple functions in a small organization, but **self-approval** for sensitive permissions must be controlled. If the requester is also the approver in the org chart, the system must route to an authorized alternate rather than automatically passing it through.

## 4. Minimum Data Required for an Approval Request

A decision is meaningful only when bound to an unambiguous request object:

- Unique **Request ID**, linked to the request origination source.
- Stable **Requester/beneficiary identity ID** and target account.
- **Resource ID**, target system, tenant, environment, and data classification.
- Actual **entitlement/role/action/scope** to be granted.
- **Business justification** and JML event type.
- **Effective timestamp**, expiration date, and urgency level.
- **Policy version**, owner, SoD rules, and additional requirements.
- **Approver identity**, outcome, timestamp, rationale, or conditions.
- **Correlation ID** across approval, provisioning command, readback, and audit.

Illustrative data example:

```json
{
  "requestId": "AR-2048",
  "requesterId": "EMP-410",
  "beneficiaryId": "EMP-410",
  "resourceId": "erp-prod-invoices-north",
  "roleId": "invoice-approver",
  "scope": {"tenantId": "tenant-a", "region": "north"},
  "validFrom": "2026-11-24T00:00:00Z",
  "validUntil": "2026-12-24T00:00:00Z",
  "reason": "Approving invoices for the assigned region",
  "policyVersion": "access-approval-v3"
}
```

This is **not a standard SCIM schema**. Identity, tenant, resource, owner, and policy fields must be verified server-side. Do not allow the requester to alter `approverId` or `scope` values in the HTTP request to choose their own approver or expand access.

## 5. Lifecycle of an Approval Request

```mermaid
flowchart TD
    A[User or workflow submits access request] --> B[Validate data and identity]
    B --> C[Evaluate eligibility, least privilege, SoD]
    C --> D{Valid?}
    D -->|No| X[Reject / request revision]
    D -->|Yes| E[Route approver from trusted source]
    E --> F{Decision}
    F -->|Reject| X
    F -->|Need more information| B
    F -->|Approve| G[Revalidate eligibility and policy]
    G --> H{Still eligible?}
    H -->|No| X
    H -->|Yes| I[Provision within approved scope]
    I --> J[Read back entitlement at target]
    J --> K{Matches desired state?}
    K -->|No| L[Remediation or escalation]
    K -->|Yes| M[Complete and record audit]
```

States may include `Draft`, `Submitted`, `Pending Approval`, `Approved`, `Rejected`, `Cancelled`, `Expired`, `Provisioning`, `Fulfilled`, or `Failed`. State names depend on the product. **Approved and Fulfilled should not be merged** because a decision may exist while the connector fails or the permission has not yet taken effect in the application.

## 6. Single-Level, Multi-Level, and Parallel Approvals

| Model | Example | What must be decided |
| --- | --- | --- |
| **Single-level** | Manager approves low-risk internal access | Does the manager have sufficient authority and data? |
| **Sequential** | Manager approves, then data owner approves | Is agreement from all levels required? |
| **Parallel** | Security and application owner review concurrently | How are outcomes aggregated? |
| **Risk-based** | Basic access auto-granted; production access reviewed separately | Are the tiering criteria trustworthy? |
| **Threshold-based** | Sensitive transactions require a higher approval level | Who defines thresholds and scope? |
| **Delegated / substitute** | Owner absent, authorized deputy handles review | How are delegation duration and SoD controlled? |

If two independent approvers are required to agree, **one approval is not enough**. If one rejects, the workflow must have clear handling rules; do not automatically reroute to someone more likely to approve to bypass policy.

**The approval chain should be derived from the resource owner, data owner, policy, and organization**, not solely from an email address typed by the requester.

## 7. Policy and the Principle of Least Privilege in Approval

Approval must answer not only **whether to grant**, but also **how much to grant**. For example, a user requests `crm-admin` to view reports; the approver should not simply agree because the business reason is valid. The process should propose restricted read access.

```text
ALLOW_APPROVAL IF
    beneficiary.lifecycle_status == "active"
    AND request.resource_id IN approver.authorized_resources
    AND request.entitlement IN resource.allowed_entitlements
    AND request.scope IS within beneficiary.business_scope
    AND request.valid_until <= policy.maximum_expiry
    AND NOT violates_separation_of_duties(request)
ELSE REJECT_OR_ESCALATE
```

This is **approval policy pseudocode**, not the syntax of a specific policy engine. Inherited roles, nested groups, and existing permissions must be checked before granting new access; otherwise, a seemingly harmless request can create a **conflicting permission set**.

## 8. Auto-Approval: When Is It Acceptable?

Not every access request requires a human to click a button. **Policy-based auto-approval** may be appropriate for **birthright access** or low-risk permissions when conditions are clearly governed.

For example, a new employee in the Support department may automatically receive read access to the knowledge base under policy. However, automated cases still require:

1. An authoritative HR/JML attribute source.
2. Eligibility conditions, effective date, and corresponding role.
3. Defined resource and scope.
4. Policy version, owner, and change history.
5. No SoD violations or permissions exceeding thresholds.
6. Exception handling paths and revocation mechanisms.
7. Auditing that records the auto-approval rationale and provisioning outcome.

**Auto-approval is not the absence of control**; the decision is made by pre-approved rules. If data is missing or conflicting, the system must not infer that the user is eligible for sensitive access.

## 9. Approval in Joiner

In the **Joiner** stage, identity proofing, HR records, and effective dates determine the initial account and permission set. Separate:

- **Birthright role:** can be auto-granted by policy when eligible.
- **Role-specific entitlements:** require manager/resource owner approval.
- **Production access or sensitive data export:** requires a risk-based enhanced process.
- **Pre-start-date accounts:** may be provisioned but not activated before the permitted timestamp.

For example, employee Lan is assigned the default `support-reader` role, while `customer-export` is only granted once the data owner approves the justification and duration. The workflow must verify that **the beneficiary is actually eligible at the time of grant**, not merely at the time of request submission.

## 10. Approval in Mover

When an employee changes positions, an access request for new permissions must be accompanied by an assessment of **whether old permissions remain justified**.

| Mover event | Approval to review | Mandatory accompanying action |
| --- | --- | --- |
| Finance to Analytics | Analytics access per duties | Remove Finance access no longer valid |
| Project A to B | Project B resource scope | Revoke Project A scope and old ACLs |
| Standard user to admin | Eligibility, JIT/PAM approval | Enforce time bounds and privilege limits |
| Two-week handover | Time-bound old project exception | Auto-expire, read back, and post-review |

**A new approval does not legitimize all previously assigned permissions.** IAM must compute the post-Mover desired state, compare it against actual target permissions, and remediate residual access.

When approving handover access, **owner, purpose, resource ID, scope, expiration date**, and revocation accountability are required. Do not allow exceptions to extend indefinitely.

## 11. Approval in Leaver: Do Not Create a Revocation Bottleneck

Leaver typically requires **blocking access upon an authoritative event**, and should not require waiting for a routine approver before disabling an account when risk is established.

Distinguish between:

- **Relationship termination decision:** from HR, contract, or authorized source.
- **Access revocation decision:** handled by IAM policy when conditions no longer hold.
- **Access retention exception:** only with separate justification, authorized approver, and strict controls.
- **Completion evidence:** from IdP, SaaS, sessions, tokens, roles, and target APIs.

After Leaver, **disabling the IdP account does not automatically revoke every application session**, and SCIM `active=false` does not guarantee all API keys or locally assigned roles are revoked. The process must terminate sessions/tokens where supported and verify via **negative authorization tests**.

If an approval request is still pending for a departed employee, it must be cancelled or re-evaluated; **new access must not be provisioned based on a stale approval**.

## 12. How Do IdP, SSO, SCIM, and Approval Work Together?

```mermaid
flowchart LR
    HR[HRIS / relationship source] --> IGA[IAM/IGA computes eligibility and desired state]
    R[Access request] --> IGA
    IGA --> W[Approval workflow]
    W --> P[Provisioner / SCIM / connector]
    P --> APP[Account, group, role in application]
    IDP[IdP / SSO / MFA] --> APP
    APP --> AZ[Authorization via RBAC/ABAC]
    AZ --> REC[Audit and reconciliation]
    REC --> IGA
```

**IdP/SSO** authenticates users, **SCIM/connectors** update users/groups/entitlements as supported, and **authorization** decides each operation on a resource. **Approval** creates the governance basis for granting access, but does not replace any of those three layers.

For example, approval for `invoice-reader` was recorded, but the connector failed. A user who signs in via SSO successfully may still lack the role in the ERP. Failures must be handled and permissions read back; **do not conclude completion solely from the Approved status**.

## 13. SoD and Self-Approval

**Separation of Duties (SoD)** prevents one person from being able to both execute and approve conflicting duties. In an approval workflow, SoD applies to both **the decision makers** and **the granted permission set**.

Key controls:

- Requesters must not self-approve their own sensitive permissions when policy forbids it.
- Personnel responsible for provisioning must not forge valid approvals on behalf of owners.
- Roles `payment-creator` and `payment-approver` are checked for conflict.
- Approvals granting administrative access must record rationale and accountable owner.
- Delegation/substitute approvers must be approved, time-bound, and conflict-checked.
- Emergency processes have separate controls; do not use `"urgent=true"` to bypass all approvals.

**MFA or strong authentication does not itself confer approval authority.** It verifies the session and reduces impersonation risk, but an approval decision still requires the right owner and policy.

## 14. Approval for Partners and Service Accounts

### B2B Partners

For **partner identities**, a sponsor can confirm the contract and project; the data owner decides permissions over data; the application owner reviews roles and target systems.

Requests must be bound to **partner ID, tenant, resource ID, contract expiry, and beneficiary identity**. A partner IdP authenticating a person does not mean the provider automatically grants access. When a contract expires, access must be revoked per policy even if historical approvals still exist.

### Service Accounts / Workloads

A **service account** requires a technical/business owner, purpose, API scope, environment, and separate lifecycle. A production access request for a workload must specify the **workload ID**, not use an employee identity as the subject receiving machine-to-machine permissions.

When a human owner undergoes Mover/Leaver, accountability must be transferred, personal access to secrets/CI-CD revoked, and credentials reviewed. **Do not automatically delete a running workload without understanding dependencies**, but also do not allow technical permissions to exist without an owner or approval.

## 15. SLA, Reminders, Escalation, and Delegation

Approvals can be delayed because an approver is absent. The workflow must clearly define:

| Mechanism | Purpose | What to avoid |
| --- | --- | --- |
| **SLA** | Target decision timeframe by risk level | Treating overdue as automatic Permit |
| **Reminder** | Reminds accountable actors | Spam or leaking sensitive resource details |
| **Escalation** | Routes to a validly authorized higher level | Escalating to someone without decision authority |
| **Delegation** | Authorized deputy approves on behalf | Unbounded delegation or self-approval |
| **Expiration** | Cancels stale requests | Granting access after JML context has changed |
| **Cancellation** | Requester/owner cancels unneeded request | Allowing provisioning to proceed after cancellation |

**A timeout must not default to Approved.** For sensitive entitlements, the default should be denial or policy-driven escalation. If emergency response is needed, use **separately governed break-glass/JIT** with post-review—do not turn emergency access into a loophole in normal approval flows.

## 16. Approved Request Whose Data Subsequently Changes

A critical risk is **time-of-check/time-of-use (TOCTOU)**. An approver reviewed request A, but before provisioning, the role, resource, beneficiary, or expiration date is modified.

To prevent this:

1. Bind the approval decision to an **immutable snapshot or version** of the request.
2. If material content changes, require **re-approval**.
3. Before provisioning, re-evaluate `lifecycle_status`, resource existence, tenant, SoD, and duration.
4. Use correlation IDs/idempotency keys to avoid duplicate grants during workflow retries.
5. Do not allow an old approval to be reused multiple times to provision other accounts.
6. Check `Cancelled`, `Rejected`, or `Expired` states before calling the connector.

For example, an employee was approved for `report-reader` on project A, but the request is edited to `report-admin` on project B. **The old approval must not be reused** because the decision was based on a different scope.

## 17. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Control |
| --- | --- | --- |
| Letting the requester manually enter the approver | Self-approval or misrouting | Resolve owner from trusted catalog |
| Using one person to approve all permission types | Lack of expertise and accountability | Risk-based multi-level approval |
| Not distinguishing requester and beneficiary | Granting access to the wrong account | Independent identity correlation |
| Treating Approved as provisioned | Missing or mismatched permissions | Target state readback |
| Auto-approval for admins too | Privilege escalation | Policy and privileged approval |
| Not checking SoD | One person holds conflicting permissions | Static/dynamic/transaction SoD |
| Temporary access without expiration | Privilege accumulation | Expiry and auto-revoke |
| Leaver still having pending requests | Re-granting access after departure | Revalidate lifecycle before provisioning |
| Uncontrolled provisioning retries | Duplicate grants, wrong scope | Idempotency, versioning, and reconciliation |
| Not protecting audit logs | Hard to investigate or trails deleted | Logs with integrity and restricted access |

Analyzing approval failures requires checking **whether the decision had proper authority**, **what content was approved**, and **actual permissions at the target**—not merely counting closed tickets.

## 18. End-to-End Workflow Testing

| Scenario | Expected outcome |
| --- | --- |
| Basic role, eligible Joiner | Policy-based auto-approval, accurate effective date |
| Sensitive role, missing data-owner approval | Not provisioned |
| Submitter alters `approverId` | Backend ignores/rejects untrusted data |
| Requester self-approves admin access | Blocked by SoD |
| One of two approvers rejects | Not granted when policy requires both to agree |
| Approval expires before provisioning | Not provisioned from stale decision |
| Beneficiary became Leaver | Not granted even if prior approval was valid |
| Connector returns error after Approved | Status must not be marked Fulfilled |
| Provisioning returns success but target role is wrong | Readback detects and remediates |
| Partner contract expires while pending | Cancel or re-evaluate request |
| Workload lacks an owner | Sensitive access not auto-granted |
| JIT access expires | Related runtime access and sessions are controlled |

Both **positive flows** and **negative flows** should be tested, including direct backend requests, concurrent approvals, duplicate events, connector disconnections, and policy version changes.

## 19. Auditing and Operational Metrics

An audit-worthy approval record must answer: **who requested, who received access, access on which resource, who approved, on what basis, for how long, under which policy version, and whether access was actually granted/revoked?**

Metrics to track:

- **Approval lead time:** time from Submitted to Approved/Rejected.
- **Approval SLA breach:** number of requests delayed past policy deadlines.
- **Self-approval violation:** conflict events between requester and approver.
- **Approved-not-provisioned count:** decisions approved but access not yet applied at target.
- **Provisioned-without-approval count:** entitlements lacking valid approval or auto-policy basis.
- **Expired-access count:** overdue permissions not yet revoked.
- **Mover residual entitlement:** old-role permissions remaining active after Mover.
- **Leaver time to deny:** latency until actual access is no longer possible.
- **Access review exception:** active access with no valid owner/approval found.

Audits must protect integrity, read access controls, and appropriate retention periods. **Do not log plaintext passwords, access tokens, refresh tokens, cookies, API keys, or secrets in tickets or logs.** For sensitive resources, store only metadata necessary for investigation.

## 20. Self-Check Questions

**Scenario A:** Manager approves granting `invoice-reader`, connector has not updated ERP yet. Can it be reported as complete? **No.** Approved is a decision; Fulfilled requires provisioning and readback.

**Scenario B:** Requester enters themselves as the approver and the backend accepts it. What is wrong? **Violates authority principles and self-approval risk**; approvers must be resolved from policy and trusted owners.

**Scenario C:** A request was approved, but the beneficiary leaves the company before provisioning. Should it proceed? **No.** JML status must be rechecked right before provisioning.

**Scenario D:** Sensitive access requires two approvers; only one agrees. Can it be provisioned? **No**, if policy requires both to approve.

**Scenario E:** A Mover employee is granted a new role but retains the old role. Does the new approval prove Mover is complete? **No.** Old permissions must be deprovisioned and reconciled at the target.

**Scenario F:** A service account has no owner, yet the job is still running. Should admin access be auto-approved? **No.** An owner, task, scope, and appropriate technical approval process must be established.

## Takeaways

**Approval in IAM** is an **authoritative decision on an access request**—it does not mean the user is authenticated, access has been provisioned, or runtime authorization allows it. A sound approval must be bound to the **right beneficiary, resource, entitlement, scope, justification, approver, policy version, and time limit**, while controlling SoD, self-approval, request modifications, and exceptions. In **Joiner–Mover–Leaver**, **IdP/SSO, SCIM/connectors, RBAC/ABAC, service identities, auditing, and reconciliation** must work together so access is granted on valid grounds, updated accurately when duties change, and **actually revoked when no longer valid**.
