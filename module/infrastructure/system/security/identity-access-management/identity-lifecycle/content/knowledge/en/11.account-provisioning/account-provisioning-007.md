# Approval-Based Provisioning in IAM Identity Management

**Approval-based provisioning** is the process of granting or modifying accounts, groups, and access permissions after a request has been validated and endorsed by an authorized approver. In an **Identity and Access Management (IAM)** system, approvals ensure that granted permissions have business justification, align with role and risk levels, and maintain traceability across requester, decision-maker, and execution outcome.

This process appears throughout the **Joiner–Mover–Leaver (JML)** lifecycle. New hires may receive certain baseline permissions automatically per policy, whereas privileged access or sensitive data typically requires approval. When an employee changes positions, new permissions are evaluated alongside revoking old ones. When an employee leaves the organization, timely revocation must follow termination policies and must not be delayed waiting on access-grant approvals.

## 1. Provisioning and Approval Solve Different Problems

**Approval** is the decision on whether to permit a change. **Provisioning** is the execution of that change on the target system. Both steps must be linked by the same request and the exact same approved permission scope.

| Stage | Question | Typical Output |
| --- | --- | --- |
| Request intake | Who needs which permission, for what purpose, for how long? | Request with identifier, subject, resource, and justification |
| Policy evaluation | Does the access fit role, contract, effective date, and SoD? | Auto-allow, require approval, or deny |
| Approval | Who has authority to endorse the exact scope? | Decision, approver, timestamp, and conditions |
| Provisioning | How are account, role, or group changes applied? | Update commands to IdP, SCIM, APIs, or manual tasks |
| Reconciliation | Does actual access match the approved decision? | Evidence from target system, success/error status |
| Review/revocation | Is the access still needed or expired? | Verified renewal, modification, or revocation |

An **APPROVED** request not yet executed is not yet granted access. Conversely, a target system reporting added permissions does not prove those permissions were granted with proper authority.

## 2. When Is Approval Required?

Not every permission needs to be routed through a manager. Certain baseline rights (*birthright access*) can be auto-granted if the user satisfies clear policies, such as an HR portal account for active employees. Additional approval is appropriate when risk-increasing factors exist:

- Access to sensitive data, financial data, personal information, or large-scale customer data.
- Production administrative privileges, security configuration changes, or operations affecting many users.
- Permissions exceeding baseline **RBAC** roles or attribute scopes permitted under **ABAC**.
- Temporary access for emergency support, special projects, or work handover.
- Permissions carrying **Segregation of Duties (SoD)** conflict risks, e.g., both creating and approving payments.
- Contractor, partner, or service accounts needing access to high-sensitivity systems.

The purpose of approval is to bring **someone knowledgeable about the resource and risk** into the decision. Do not turn the process into a rubber-stamp click lacking specific permission details or the ability to reject.

## 3. Who Can Approve?

| Participating Role | Responsibility | Limitations |
| --- | --- | --- |
| **Requester** | States need, resource, scope, and duration | Cannot self-approve own access if prohibited by policy |
| **Line manager** | Confirms the request supports the employee's duties | Does not implicitly hold authority over all sensitive data |
| **Application owner** | Confirms access fits application capabilities and risk | Only approves within authorized application scope |
| **Data owner** | Decides who may use a dataset, purpose, and scope | Does not replace authentication or technical controls |
| **Security/SoD reviewer** | Evaluates privilege risks, duty conflicts, and exceptions | May require compensating controls or deny |
| **Service owner** | Accountable for workload or service account access | Must have a real owner and handover process |

Approval rules should bind to **functional roles or active resource owners**, avoiding hardcoded personal emails. When a manager leaves or is absent, a time-bound delegation mechanism with auditing and conflict-of-interest checks is required.

Multi-stage approvals may be needed for sensitive permissions. For example, direct manager confirms business need, data owner confirms data scope, and security reviewer evaluates elevated privileges. However, step counts must be proportionate to risk so basic access is not bottlenecked.

## 4. Access Request Model

A well-formed request must allow approvers to understand **which exact permissions will actually be granted**. Illustrative data example:

```json
{
  "requestId": "AR-2026-1042",
  "subjectId": "EMP-2048",
  "requesterId": "EMP-2048",
  "applicationId": "customer-crm",
  "entitlement": "ticket-exporter",
  "scope": { "region": "north" },
  "businessJustification": "Export monthly support quality report",
  "validFrom": "2026-12-01T00:00:00Z",
  "validUntil": "2026-12-08T00:00:00Z",
  "approvalPolicy": "sensitive-data-export",
  "status": "PENDING_APPROVAL"
}
```

This is not a mandatory standard SCIM or IAM schema. Timestamp fields require explicit timezones; the system must determine effective dates per business policy. Requests should use stable identifiers for subjects, applications, and entitlements, not just display labels that can be renamed.

Approval content must cover **action**, **resource**, **scope**, **duration**, **justification**, **recipient subject**, and **risk**. When any key detail changes after approval, re-evaluation is required; never use a narrow-scope approval to grant broader access.

## 5. Approval and Provisioning Workflow

```mermaid
flowchart TD
    A[Receive access request] --> B[Verify identity and lifecycle state]
    B --> C[Evaluate RBAC/ABAC, SoD, scope, and expiry]
    C --> D{Policy decision}
    D -->|Deny| R[REJECTED: record reason]
    D -->|Auto-allow| F[AUTHORIZED]
    D -->|Needs approval| E[Route to policy-defined approver]
    E --> G{Decision}
    G -->|Deny| R
    G -->|Approve| F
    F --> H[Re-check conditions before execution]
    H --> I[Provision via IdP, SCIM, or connector]
    I --> J[Read back entitlements at target system]
    J --> K{Matches approved rights?}
    K -->|No| L[FAILED/PARTIAL: remediate, reconcile]
    K -->|Yes| M[FULFILLED: record evidence, schedule expiry]
```

### Step 1 — Verify Request and Recipient Status

Verify the recipient is a valid identity, employment relationship is effective at grant time, and the resource falls within requestable scope. In Joiner, permissions may be pre-staged yet activated only on the start date. In Mover, requests must consider current roles post-transfer; do not continue granting an old department's access merely because a ticket was opened before the transfer date.

### Step 2 — Check Policies and SoD Conflicts

IAM computes current and proposed permission sets. **RBAC** identifies whether a role encompasses the requested entitlement; **ABAC** limits access by attributes like `department`, `project`, `region`, or resource classification. If an SoD conflict arises, the workflow must reject or route to a governed exception process rather than bypassing checks.

### Step 3 — Identify and Obtain Approver Decision

Routing rules may depend on entitlement, sensitivity, current manager, and data owner. Decisions must record **approver ID, timestamp, policy version, permission scope, conditions, and outcome**. Upon timeout, the system needs status tracking and notification/escalation per policy; never treat silence as consent.

### Step 4 — Re-Verify Immediately Before Execution

Approval may be granted well before provisioning executes. During the wait, the subject might change roles, finish a contract, or become disabled. Therefore, immediately before execution confirm the approval remains valid, entitlement and scope were unaltered, SoD conditions still hold, and no Leaver event or policy change invalidated the request.

### Step 5 — Controlled Provisioning

The system may add groups at the **Identity Provider (IdP)**, use **SCIM** to sync users/groups, or invoke custom connectors/APIs to grant application entitlements. **SSO** serves federated sign-in and does not replace provisioning. SCIM does not implicitly support every fine-grained application permission.

Execution commands need **idempotency** or duplicate detection so retries do not create duplicate accounts, rights, or side effects. On API errors or timeouts, verify target state before re-sending requests that might already have been applied.

### Step 6 — Reconcile and Close Request

After granting, read back the account, roles, groups, and permissions at the application; compare against the approved scope. If only part succeeded, mark **PARTIAL/FAILED**, specifying the failing target system and accountable handler. Record **FULFILLED** only when completion criteria are satisfied.

Temporary permissions must tie to expiration schedules and revocation mechanisms. Upon expiration, revocation must also be reconciled at the target app, including local rights not synced through the IdP.

## 6. Example: Approving CRM Data Export Access

Suppose employee Lan works in the North support team. Lan needs report export access for seven days:

1. Lan requests entitlement `ticket-exporter` for `region=north`, specifying purpose and expiration date.
2. IAM checks Lan is `active`, her current role permits requesting supplemental access, and the permission creates no unaccepted SoD conflict.
3. Her manager confirms business need; the data owner approves the data scope if policy dictates.
4. The workflow stores an immutable snapshot of the exact approved permissions and scope.
5. The connector grants the entitlement in CRM scoped to North; IAM reconciles and verifies the user cannot export data from other regions.
6. After seven days, the system revokes the permission and verifies the result; if Lan transfers teams or leaves earlier, handle via the corresponding Mover/Leaver event.

If the approver endorsed only North data yet the connector granted nationwide export rights, the request is **not successfully fulfilled**. Over-scoped rights must be revoked, mapping errors fixed, and audit events recorded.

## 7. Approvals Across Joiner, Mover, and Leaver

| Phase | Example | Relevant Approval Approach |
| --- | --- | --- |
| **Joiner** | New employee needs basic system rights and one sensitive accounting permission | Baseline rights may follow policy; sensitive rights need an approver |
| **Mover** | User changes departments, needing new rights and losing old ones | Approve new grants/exceptions; reconcile removal of old rights |
| **Leaver** | Employee ends relationship, needing account lock and access revocation | Authoritative source event triggers revocation per policy; never block on grant-approval queues |
| **Workload change** | Service changes environment or owner | New owner and app/data owners evaluate technical permissions |

**Emergency exceptions:** permissions needed for incident response can use a special workflow (*break-glass* or *emergency access*) with short duration, monitoring, and post-event review. Do not turn this exception into a permanent grant channel or bypass accountability trails.

## 8. Separating Approval, Execution, and Auditing

In high-risk systems, approvers should not directly edit permission data and self-confirm completion. Separation of duties catches cases where a decision was valid yet provisioning exceeded scope.

A useful audit log needs:

- Request ID and correlation ID across the workflow.
- Subject, requester, approver, resource, entitlement, scope, duration, and justification.
- Policy version, SoD outcome, decision, and decision timestamp.
- Target account, execution commands, responses, reconciliation results, and completion time.
- Subsequent renewals, revocations, errors, and exception handling.

Do not log raw passwords, client secrets, API keys, or raw access tokens. Identity data and sensitive info may only be stored/accessed per purpose, security policy, and retention rules.

## 9. Operational Risks and Controls

| Risk | Consequence | Control |
| --- | --- | --- |
| Approver lacks proper authority | Sensitive rights endorsed by wrong person | Route by active owners and current policies |
| Self-approving own request | Conflict of interest | SoD, block self-approval, or independent oversight |
| Modifying entitlement post-approval | Narrow approval yields broad grant | Immutable snapshots; re-verify before execution |
| Stale request applied post-Mover/Leaver | No-longer-appropriate access granted | Check live status at provisioning time |
| Connector returns success yet role is wrong | Excess or missing access | Readback/reconciliation from target application |
| Retry causes duplicate grants | Inconsistent permissions or accounts | Idempotency keys and reconciliation |
| Temporary permissions unrevoked | Residual access past need | Expirations, revocation events, and verification |
| Unhandled workflow backlog | Request pileup or bypass workarounds | SLAs, escalations, state tracking, and audits |

Metrics to track include approval wait time, rejection counts, on-scope grant rate, partial-failure provisioning rate, SoD exception counts, overdue temporary permissions, and duration from effective revocation date until permissions actually stop working.

## 10. Self-Check Scenarios

**Scenario A:** A manager approved a request on Monday, yet on Wednesday the employee resigns. Should provisioning proceed? **No.** Re-check Leaver status before provisioning and cancel/skip requests that are no longer valid.

**Scenario B:** Data owner approves read access to one project, yet the connector grants workspace-wide access. Can the status be `FULFILLED`? **No.** Over-scoped rights must be revoked, mappings fixed, and state reconciled.

**Scenario C:** A new employee needs basic portal access, meeting auto-grant policy. Must a manager manually approve every minor permission? **No.** Birthright access can be auto-provisioned under governed, auditable policies.

**Scenario D:** Two approvers endorse access, yet the target system returns an error. Can access provisioning be reported successful? **No.** Approval is only the decision; execution and actual target state must be verified.

**Scenario E:** A service needs API read access for three months. Should an engineer's personal account be used to request it? **No.** Register a dedicated service/workload identity, assign an owner and scope, approve per policy, and govern its expiration.

## Key Takeaways

**Approval-based provisioning** creates a verifiable chain from **business need → policy → authoritative decision → execution on target system → reconciliation → review/revocation**. In IAM, **RBAC/ABAC** governs permission scope, **IdP/SSO** supports authentication, **SCIM/connectors** sync accounts/groups, and **audits** supply evidence. Combined with **Joiner–Mover–Leaver**, workflows must prevent granting access to invalid identities, detect out-of-scope grants, and revoke residual access on time.
