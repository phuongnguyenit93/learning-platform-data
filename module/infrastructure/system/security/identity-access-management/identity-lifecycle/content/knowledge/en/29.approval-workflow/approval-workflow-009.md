# Request Rejection in IAM Approval Workflows

**Rejecting an access request** is a decision not to approve a proposal to grant or modify access, after an authorized actor or policy evaluates information about the beneficiary, resource, scope, purpose, and risk. In **Identity and Access Management (IAM)**, rejection is a valid outcome of an approval workflow, helping enforce **least privilege**, **Separation of Duties (SoD)**, and other constraints before permissions are provisioned to target systems.

For example, an employee requests the `production-admin` role to inspect application logs. The approver can **reject the overly broad admin role**, explain that the task only requires `log-reader`, and guide submitting an appropriate replacement request. A sound process does not merely show a "Reject" button—it **blocks provisioning, records evidence, sends controlled notifications, and prevents unauthorized reuse of the request**.

In the **Joiner–Mover–Leaver (JML)** identity lifecycle, rejecting requests must rely on current relationship state. Requests submitted before a Joiner's effective date, when a Mover no longer holds an old need, or after a Leaver event must be handled so they do not create **residual access**. Integrating **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reconciliation** makes rejection decisions effective in practice.

## 1. What Does Rejection Mean in an Access Request?

An access request typically involves the following parties and details:

- **Requester:** person submitting the request, who may differ from the beneficiary.
- **Beneficiary:** employee, partner, or workload intended to receive access.
- **Resource:** protected application, data, API, group, infrastructure, or secret.
- **Entitlement:** requested permission, role, group membership, or ACL.
- **Scope:** tenant, project, environment, specific resource, and effective dates.
- **Approver:** person authorized by policy to decide, such as manager, data owner, or application owner.
- **Policy:** rules governing eligibility, authority, SoD, least privilege, duration, and sensitive data.

**Reject** means this proposal **is not granted under the current decision**. It does not necessarily imply malicious intent by the submitter, nor does it automatically delete permissions that person already validly holds. If existing permissions must be withdrawn, a separate or explicitly linked **deprovision/revoke** workflow is required.

## 2. Distinguishing Reject, Deny, Cancel, and Expire

| Outcome/state | Triggered by | Meaning | Consequence |
| --- | --- | --- | --- |
| **Rejected** | Valid approver or approval policy | Disapproves specific grant/change request | Requested entitlement is not provisioned |
| **Authorization Deny** | PDP/PEP at access time | Execution request fails policy | API/resource rejects the current action |
| **Cancelled** | Requester or workflow within authority | Request withdrawn/cancelled before completion | Stops further provisioning |
| **Expired** | Handling/request deadline passed | Old decision no longer has basis | Needs a new request or re-review |
| **Failed provisioning** | Connector/target application | Approved, yet updating target permissions failed | Must not be mislabeled as Rejected |
| **Revoked** | Process revoking existing access | Previously granted entitlement removed/disabled | Target state must be verified |

**Approval Rejected differs from Authorization Deny.** A user may have a new role request rejected while continuing to use previously validly granted permissions. Conversely, an approved request does not guarantee the API allows actions if tenant mismatches or the account was disabled.

## 3. Common Reasons Leading to Rejection

| Reason category | Illustrative scenario | Next step |
| --- | --- | --- |
| **Ineligible per JML** | Beneficiary is already a Leaver or contract expired | Block new grants; audit old permissions |
| **No valid business need** | Access does not support assigned duties | State required business justification to add |
| **Overly broad permissions** | Requesting `admin` merely to read logs | Propose a less-privileged role |
| **Wrong resource or tenant** | Requesting data belonging to another customer | Pick a resource in the right scope |
| **SoD violation** | Simultaneously creating and approving payments | Adjust roles or separate duties |
| **Missing mandatory approval** | Data owner disagrees with confidential data access | Do not grant; route via suitable flow if any |
| **Exceeds duration/policy** | Requesting permanent privileges instead of JIT | Propose a time-bound window |
| **Untrusted data** | Unable to verify beneficiary/owner | Supply data from authoritative sources |
| **Retired resource** | Request targeting a decommissioned system | Update catalog and point to right source |
| **Unacceptable security risk** | Workload wants tenant-wide token scope | Separate identities and narrow scope |

**Avoid rejecting with vague reasons like "don't like it"** when policy and task-based explanations are possible. However, notifications to requesters must also avoid exposing secrets about internal configuration or sensitive fraud-detection criteria.

## 4. Secure Request Rejection Flow

```mermaid
flowchart TD
    A[Access request submitted] --> B[Validate identity, resource, scope]
    B --> C[Evaluate JML, least privilege, SoD]
    C --> D[Route to valid approver]
    D --> E{Decision}
    E -->|Approve| F[Revalidate before provisioning]
    E -->|Reject| G[Record decision and reason]
    E -->|Need info| H[Request additional info]
    H --> B
    G --> I[Mark Rejected and lock request version]
    I --> J[Cancel unexecuted provisioning steps]
    J --> K[Notify requester and beneficiary per policy]
    K --> L[Audit and reconcile if side effects occurred]
    F --> M[Provision and readback]
```

A valid process must guarantee **no automatic path from Rejected to Provisioned**. If a workflow permits editing or reopening a request, it must be a **conditional state transition** creating a new decision record and revalidating all approval requirements.

## 5. Who Has Authority to Reject?

Not everyone who can view a request has authority to reject on behalf of the organization.

**Approvers** must hold authority over the exact resource or entitlement type. For example:

- **Manager** confirms business need; may reject if outside job duties.
- **Data owner** rejects sensitive data access beyond accepted purposes.
- **Application owner** confirms role existence and technical feasibility of scope.
- **Security/IAM** rejects on policy, SoD, or eligibility violations.
- **Partner sponsor** rejects when contract terms no longer fit.

The system must check **decision authority on the backend**, not merely hide the Reject button in the UI. Someone without authority must not call an API directly to set `status=Rejected` on someone else's request.

If an approver changed roles or became a Leaver, approval authority must be recalculated from authoritative sources. Prevent stale accounts from continuing to decide via leftover cookies/sessions.

## 6. State Model and Transitions

An example state machine:

| Initial state | Event | Target state | Condition |
| --- | --- | --- | --- |
| `Submitted` | Initial data complete | `PendingApproval` | Valid request version |
| `PendingApproval` | Approver rejects | `Rejected` | Authorized approver |
| `PendingApproval` | Needs additions | `NeedsInformation` | No provisioning while waiting |
| `PendingApproval` | Approvals complete | `Approved` | Satisfies multi-level policy |
| `PendingApproval` | Requester cancels | `Cancelled` | Per cancellation rules |
| `PendingApproval` | Deadline passed | `Expired` | No valid decision |
| `Rejected` | New request submitted | `Submitted` of new request | Opens independent review cycle |

State names are illustrative. Many systems support parallel or multi-level workflows, so clarify whether **one person Rejecting immediately terminates the whole request**. That must follow policy: for instance, when all approvers must agree, one rejection can end the request, whereas another process may provide an independent appeal or escalation path.

## 7. Rejection Reasons Must Be Structured and Traceable

A good response includes a **reason code**, brief explanation, and remediation guidance where available.

```json
{
  "requestId": "AR-2048",
  "requestVersion": 3,
  "decision": "REJECTED",
  "reasonCode": "EXCESSIVE_PRIVILEGE",
  "comment": "Task only requires log-reading access in project A.",
  "recommendedEntitlement": "project-a-log-reader",
  "decidedAt": "2026-11-23T03:15:00Z"
}
```

This is **illustrative data**, not a standard IAM/SCIM schema. `approverId`, `decidedAt`, and decision authority must be confirmed or recorded by the backend. Never trust client-sent values as valid evidence.

Separate:

- **Standardized reason code:** easy to aggregate, alert on, and build guidance around.
- **Explanatory text:** clearly tells the user how to revise the request.
- **Internal notes:** restricted to approvers, security teams, or auditors as authorized.
- **Policy evidence:** evaluated rule version or constraint.
- **Action trail:** decision maker, timestamp, and notification outcome.

Never store passwords, tokens, recovery codes, or unnecessary personal data inside rejection comments.

## 8. Rejecting for Least Privilege

A request may have a legitimate purpose yet **excessive permission level**. This requires separating business need from the proposed entitlement.

Example: an engineer needs to inspect logs to investigate an incident, yet requests the `production-admin` role.

Good handling:

1. Reject `production-admin` because scope exceeds task needs.
2. Explain which log-reading permission set fulfills the need.
3. Offer a `log-reader` option scoped by namespace/project.
4. If remediation edits are needed, use **Just Enough Administration (JEA)** or **Just-in-Time (JIT)** with time bounds/approvals.
5. When submitting the new request, recheck role, scope, account, and policy version.

**Never silently downgrade an entitlement from admin to reader and grant it using the admin approval** unless system policy explicitly supports partial/scoped counter-offers. New requests or scope-modified decisions must be recorded explicitly.

## 9. Rejecting for Separation of Duties

**Separation of Duties (SoD)** prevents permission sets creating functional conflicts, such as the same person both initiating and self-approving payment orders.

| Control type | Example causing Reject |
| --- | --- |
| **Static SoD** | Someone holding `payment-creator` requests adding `payment-approver`, forbidden simultaneously |
| **Dynamic SoD** | Request to activate two conflicting roles in the same session |
| **Transaction-level SoD** | Invoice creator requests permission to approve that exact invoice |
| **Approval SoD** | Requester of sensitive access attempts to self-approve the request |

SoD may evaluate **direct roles, inherited roles, nested groups, app-level permissions, and resource relationships**. Checking only an IdP `role` field can miss permissions granted directly inside an ERP.

If policy allows emergency exceptions, require an independent approver, time limit, scope, and post-review. Never arbitrarily use an `urgent=true` flag to bypass SoD.

## 10. Rejection and the Joiner Lifecycle

In Joiner, baseline rights may auto-provision by policy while sensitive rights need separate review. A request may be rejected if:

- HR records are unverified or identity correlation is uncertain.
- Relationship effective date has not arrived and request demands premature access against policy.
- Permission does not align with the new position's duties.
- Selected resource/tenant or role is overly broad.
- Request lacks a sponsor or owner for sensitive permissions.

**Rejecting a special permission need not block all onboarding**. IAM can continue granting valid birthright access while keeping sensitive rights ungranted.

For example, a new hire needs knowledge-base access yet also asks for `security-admin`. Approval can reject admin while still permitting normal access via independent processes.

## 11. Rejection and the Mover Lifecycle

In Mover, the user changes departments or projects. Permissions tied to the former position may lose validity even if previously approved.

| Situation | Decision | Related work |
| --- | --- | --- |
| Former Finance employee now in Analytics re-requests invoice approval | Reject if duties no longer apply | Remove residual Finance role in ERP |
| Person from Project A asks to keep all Project A data | Reject or require time-bound handover exception | Revoke old ACLs |
| Employee taking new duties requests scoped read access | May approve after policy check | Provision exact new resource |
| Request exceeds scope after title change | Reject broad permission | Propose right scope and time limit |

**Rejecting a new request does not automatically revoke old permissions.** If the Mover already holds `invoice-approver` directly in ERP, rejecting a duplicate request does not make that ERP role vanish. Run separate **deprovisioning and readback**.

## 12. Rejection and the Leaver Lifecycle

Once a user becomes a Leaver or a partner contract expires, pending access requests must be **cancelled or rejected per policy**. An approval recorded before the departure date must not be used to provision access after losing eligibility.

Processes must:

1. Ingest relationship state from trusted HR/contract sources.
2. Re-evaluate eligibility prior to every provisioning execution.
3. Block new requests for ineligible beneficiaries.
4. Close old pending requests with appropriate statuses and reason codes.
5. Synchronize disabling/deprovisioning accounts, roles, groups, and ACLs at targets.
6. Handle active sessions, refresh/access tokens, or API keys still capable of access.
7. Execute negative authorization tests and store evidence.

**Rejecting an access request is not the entire Leaver process.** A user might request nothing new while retaining active credentials. Revoke **actual access paths**, not just update tickets.

## 13. Rejection Across IdP, SSO, SCIM, and Authorization

| Component | When request is Rejected | Limitation |
| --- | --- | --- |
| **IAM/IGA** | Records decision; creates no new desired entitlement | Must handle concurrent workflow executions |
| **IdP/SSO** | Adds no new groups/claims from rejected request | Account can still sign in for other valid permissions |
| **SCIM/connector** | Must not provision the rejected entitlement | Connector may have received command prior to Reject |
| **RBAC/ABAC/PBAC** | Permits only actions retaining valid basis | Runtime policy is independent of approval tickets |
| **Application** | Does not grant direct role from rejected request | Legacy permissions may remain |
| **Audit/reconciliation** | Logs decision and detects drift | Must read target state when race possible |

If a connector already dispatched a command before Reject arrived, require **reconciliation, compensation, and conflict handling** rather than assuming all components run in one atomic transaction.

## 14. Race Condition: Reject Mid-Provisioning

A severe bug occurs when two execution paths race:

- Workflow A receives `Approved` and begins provisioning.
- Workflow B receives `Rejected` or `Cancelled` from another actor.
- Connector A still grants access after the request closes.

Design practices:

1. **Conditional state transitions:** permit changes only from valid states with version checks.
2. **Immutable decision records:** bind decisions to exact request version, resource, and scope.
3. **Pre-provisioning revalidation:** verify current state, full approvals, beneficiary, and timeframe.
4. **Idempotency:** prevent retries from adding stray roles or accounts.
5. **Cancellation fencing:** if a command is already in flight, record it and inspect the final target state.
6. **Compensating actions:** if access was granted unintentionally, trigger appropriate deprovisioning.
7. **Readback:** confirm actual entitlements after all flows settle.

Do not simply write `status=Rejected` in the request database without managing the provisioning queue. **Logs and readbacks show whether access was actually mis-granted**.

## 15. Can a Rejected Request Be Reopened?

An **appeal, resubmit, or re-review** process may exist, yet never silently flip a `Rejected` request to `Approved` and reuse old evidence.

A safe mechanism requires:

- Stating **clear appeal rationale or new evidence**.
- Creating a new request or new version with immutable history.
- Routing to the current right owner without letting requesters pick lenient reviewers.
- Rechecking JML state, resources, and entitlements.
- Re-evaluating SoD, least privilege, and current duration.
- Refusing grants while mandatory approvals remain missing.
- Linking the new request to the rejected one so audits preserve the full chain.

For example, a user previously rejected for `production-admin` later requests `log-reader` for one specific project. That request has **a different scope** and may be evaluated under policy, not treated as a reason to "reverse" the earlier decision.

## 16. Clear Yet Secure Rejection Notifications

Notifications to requesters should explain **which access was rejected**, the reason at an appropriate level, and next steps.

Example phrasing:

> Your request for production administrative access to Project A was not approved because the requested permission scope exceeds the log-reading need described. You may submit a request for log-reading access scoped to Project A and specify the required usage timeframe.

Notifications must not contain credentials, tokens, confidential details of risk-detection policies, or sensitive HR data. For suspected abuse, return a generic reason code to the requester while restricting detailed analysis to security systems.

**Rejection should not create dead-end loops**: when a request is valid in intent but lacks sufficient details, `NeedsInformation` may be better suited than `Rejected`, depending on workflow rules.

## 17. Rejecting Access for Partners and Workloads

### B2B Partners

A partner may sign in via a federated IdP successfully yet have no automatic right to every contract or tenant. IAM should reject requests that:

- Lack an active sponsor or valid contract.
- Select resources in another tenant/partner boundary.
- Request broader data scope than the contract permits.
- Specify a duration exceeding the partnership period.
- Duplicate or conflict with existing entitlements.

When a partner contract ends, **revoke existing access and sessions**, not just reject new requests.

### Service Accounts / Workload Identities

A workload seeking `cloud-admin` merely to read reporting data is over-privileged. Approvers can reject and recommend a narrower scope.

For workloads, verify **service ID, owner, environment, API audience, truly needed permissions, credential lifecycle, and dependencies**. Never assign machine-to-machine permissions to an engineer's personal account. When a human owner becomes a Leaver, review secret-management permissions and transfer workload ownership.

## 18. Metrics and Auditing of Reject Decisions

Audit data should include: request ID/version, requester, beneficiary, resource ID, entitlement/scope, approver ID, policy version, reason code, timestamp, before–after states, correlation ID, whether any provisioning command fired, and readback outcome if relevant.

Useful metrics:

| Metric | Purpose |
| --- | --- |
| **Rejection rate by reason** | Identifies over-privileged requests or confusing catalogs |
| **Repeat rejected requests** | Detects unguided needs or probing attempts |
| **Provisioned-after-reject incidents** | Detects dangerous race conditions |
| **Unauthorized decision attempts** | Tracks unauthorized users trying to Reject/Approve |
| **Pending-to-rejected lead time** | Measures decision turnaround |
| **Appeal outcome rate** | Evaluates reason clarity and review process |
| **Mover residual entitlement count** | Measures stale old permissions post-role change |
| **Leaver time to deny** | Measures real speed of access cutoff |
| **Policy-driven rejection accuracy** | Cross-checks automated decisions against source data |
| **Approval routing errors** | Identifies wrong owners/approvers |

A high rejection rate **does not automatically prove strong security**; it may stem from a confusing catalog, coarse-grained roles, or buggy policies. Analyze causes alongside accurate grant rates and task completion.

## 19. Reject Workflow Test Matrix

| Scenario | Expected result |
| --- | --- |
| Valid approver clicks Reject | Request moves to Rejected; no provisioning |
| Unauthorized user calls Reject API | Denied by backend |
| One level Rejects in an all-must-agree flow | Not granted per defined combining rule |
| Request needs extra data | Transitions to NeedInfo instead of auto-granting |
| Beneficiary Leaver prior to provisioning | Not granted from old approval |
| Mover re-requests obsolete access | Reject and inspect residual old permissions |
| Request Cancelled, then connector retries | Creates no new entitlement |
| Approved and Rejected arrive concurrently | Consistent state transition; no unintended grant |
| New request submitted after Rejected | Re-evaluated under current version and policy |
| Partner picks wrong tenant | Reject without leaking other tenant data |
| Workload requests admin when read suffices | Reject or propose minimal scope |
| Connector accidentally grants despite Rejected | Detected via readback, compensated, and audited |

Do not test the UI alone. Simulate **direct API calls, duplicate/out-of-order events, connector retries, missing owner data, and JML changes** to ensure the Rejected state prevents granting across every execution path.

## 20. Self-Check Questions

**Scenario A:** A request for `crm-admin` to view reports is rejected. Should the user lose all prior CRM permissions? **Not automatically.** Reject applies only to the specific request; revoking old permissions requires separate grounds.

**Scenario B:** A request was Rejected, yet a queued provisioning job still grants the role. What control is missing? **State fencing/revalidation and reconciliation.**

**Scenario C:** A user is rejected for Finance access after Moving to Analytics, yet ERP still retains an earlier Finance role. Is the process complete? **No.** Residual entitlements in ERP must be revoked.

**Scenario D:** Someone without approval authority calls the API with `decision=REJECTED`. Can the request be trusted? **No.** Enforce authority and session checks on the backend.

**Scenario E:** Beneficiary became a Leaver, yet the access request was submitted before departure. Can it provision because the request used to be valid? **No.** Current state must be rechecked.

**Scenario F:** A user receives Reject reason "access forbidden" even though only a project ID was missing. What is better handling? **Request additional information** if the workflow supports it and no substantive denial occurred.

## Takeaways

**Request rejection in an approval workflow** is a decision **disapproving a proposed entitlement**, grounded in authority, valid data, **least privilege, SoD, and Joiner–Mover–Leaver status**. A Reject decision must **bind to exact request version, rationale, decision maker, and scope**, while halting pending provisioning, resolving race conditions, notifying appropriately, and recording audits. **Reject does not automatically erase existing access**; coordinate **IdP/SSO, SCIM/connectors, RBAC/ABAC, service identities, and reconciliation** where needed to verify permissions are neither wrongly granted nor left behind.
