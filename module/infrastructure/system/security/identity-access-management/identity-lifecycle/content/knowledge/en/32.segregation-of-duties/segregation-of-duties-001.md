# Segregation of Duties (SoD) Rules in IAM

**Segregation of Duties (SoD)** is a control principle aimed at preventing a single principal from independently executing all steps of a workflow that **conflict or could allow misconduct to be concealed**. Within Identity and Access Management (IAM), an **SoD rule** defines roles, permissions, actions, or business relationships that **must not be combined** under specified conditions.

For example, an employee may **create a payment request** but must not **self-approve that same request**. An administrator may create accounts, yet granting high privileges to themselves requires independent approval. The rule does more than reduce fraud: it prevents operational errors, controls sensitive changes, and produces reliable audit evidence.

In the **Identity Lifecycle** module of IAM, SoD is tied to the **Joiner–Mover–Leaver (JML)** lifecycle. A Joiner must be checked for conflicts before roles are granted; a Mover must have prior permissions revoked; a Leaver must lose any residual access paths. SoD requires coordination across **IdP/SSO, SCIM, RBAC/ABAC, service accounts, access requests, approvals, access reviews, and audit**.

## 1. What do SoD rules control?

An SoD rule describes a **conflicting combination of permissions or actions**, its scope of applicability, and how it is handled. It typically answers:

1. **Who?** An identity, account, user with multiple accounts, partner, or workload.
2. **What can they do?** Specific permissions, roles, and business operations.
3. **On which resources?** Bank accounts, invoices, contracts, cloud resources, or tenants.
4. **When does the conflict occur?** When roles are assigned together, activated simultaneously in a session, or when two steps are performed on the same transaction.
5. **What is the consequence?** Block the grant, deny the transaction, require remediation, or require an approved exception.
6. **Who is accountable?** Process owner, data owner, Security/IAM, and exception approver.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Business duty** | Responsibility within a business process | Create a purchase requisition |
| **Permission** | Right to perform a single action | `purchase-order.approve` |
| **Role** | Set of permissions grouped by duty | `purchasing-approver` |
| **SoD conflict** | Disallowed combination of permissions/actions | Both creating and approving the same transaction |
| **SoD rule** | Policy expressing the conflict and scope | A creator must not be the approver of an order they created |
| **Violation** | State or action that breaches a rule | User performs self-approval |
| **Mitigation** | Compensating control when an exception is valid | Independent approval, enhanced monitoring |
| **Exception** | Time- and scope-bounded risk acceptance decision | Time-bound delegation for an incident recovery window |

**SoD does not mean "one person may not hold multiple roles."** A user can legitimately hold multiple non-conflicting roles. Rules must be designed **precisely around functions and resources**; arbitrarily forbidding every combination reduces productivity and creates incentives to use unmanaged accounts.

## 2. Why is Segregation of Duties needed?

When one person can propose, approve, execute, and conceal the same activity, the risk of fraud or undetected errors increases.

| Process | Risky Combination | Segregation Measure |
| --- | --- | --- |
| **Payments** | Create and self-approve a payment | Creator differs from approver on the same transaction |
| **Procurement** | Create a vendor and approve payments to them | Separate vendor administration from payment decisions |
| **IAM** | Self-request and self-approve an admin role | Independent approval, policy blocking self-approval |
| **Software deployment** | Author, self-approve, and self-deploy sensitive changes | Peer review and controlled deployment permissions |
| **Audit** | Modify records and delete audit trails | Separate operational permissions from log administration |
| **Backup/recovery** | Modify source data and delete all backup copies | Restrict deletion rights, segregate backup administration |

SoD reduces the **ability of a single principal to complete a risky chain of actions**. However, it does not eliminate collusion risk among multiple individuals; it must be complemented by audit, privilege limits, approvals, and monitoring.

## 3. Static SoD, Dynamic SoD, and Transaction-Level Controls

It is important to distinguish rule layers because they are enforced at different times.

| Type | What Is Restricted | When Checked | Example |
| --- | --- | --- | --- |
| **Static Separation of Duties (SSD)** | A subject must not simultaneously **be assigned** conflicting roles | During role grant/removal and recertification | Must not concurrently hold `vendor-maintainer` and `vendor-payment-approver` within the restricted scope |
| **Dynamic Separation of Duties (DSD)** | Conflicting roles must not be **activated** simultaneously within a defined context | During session creation, role selection, or privilege activation | Do not enable two conflicting operational roles in the same session |
| **Transaction-level SoD** | Conflicting steps must not be performed on the same object/transaction | When the API processes each action | An invoice creator must not approve that invoice |
| **Workflow/approval SoD** | Requester, approver, provisioner, or reviewer roles must not overlap in violation of policy | During access requests, approvals, and operations | Do not self-approve an admin access grant for oneself |

### Static SoD (SSD)

SSD is a **preventive-at-source** control against disallowed assignment combinations. For example, a policy prohibits a single person from concurrently holding permissions to manage vendor bank account details and permissions to approve payments to that vendor.

When a new role is requested, IAM must compute the **post-grant effective permissions** (including groups, role inheritance, and direct assignments) and then evaluate the conflict matrix. Comparing only the new role name against roles in a single system can miss cross-application conflicts.

### Dynamic SoD (DSD)

DSD may allow a person to be **eligible for multiple roles**, while disallowing simultaneous activation in a session per policy. For example, an on-call operator may be eligible both to execute incident remediation actions and to review outcomes, yet policy may restrict activating both at once.

**DSD alone does not prevent self-approval across two consecutive sessions.** If business policy prohibits one person from creating and approving the same transaction, **object-level** checks are required rather than relying solely on role activation state.

### Transaction-level SoD

An API can deny `approve` if `resource.created_by == subject.identity_id`, even when the user holds the `approver` role. This works alongside session controls and SSD rather than replacing them.

## 4. Constructing a Clear SoD Rule

A rule can be described using the following fields:

| Field | Meaning | Illustrative Example |
| --- | --- | --- |
| `ruleId` | Stable identifier | `sod-payment-creator-approver` |
| `description` | Business rationale | Prevent self-approval of payments |
| `conflictingDuties` | Two or more conflicting duties | Create payment, approve payment |
| `scope` | Tenant, company, account, or transaction | Same tenant and same payment |
| `constraintType` | SSD, DSD, or transaction-level | Transaction-level |
| `riskLevel` | Risk upon violation | High |
| `ruleOwner` | Accountable process owner | Finance control owner |
| `effectiveFrom/Until` | Policy validity window | Per change management process |
| `exceptionPolicy` | Exception conditions and compensating controls | Time-bound independent approval |
| `version` | Version for audit | `2026.11` |

These fields are an **illustrative model**, not a standard SCIM schema or mandatory policy format.

A rule must clearly explain **why two duties conflict**. Writing only "Role A cannot go with Role B" without an owner, scope, or impact makes exception handling or role changes arbitrary.

## 5. SoD Evaluation Model in IAM

```mermaid
flowchart TD
    A[HRIS / contracts / workload inventory] --> I[IAM/IGA and identity correlation]
    B[Roles, groups, ACLs, target entitlements] --> I
    I --> R[Compute effective permissions]
    R --> P[SoD policy: SSD, DSD, and business rules]
    P --> D{Conflict?}
    D -->|No| G[Proceed with approval/provisioning per policy]
    D -->|Yes| X[Block or require exception handling]
    G --> T[Application/API enforces permissions]
    X --> E[Owner assesses risk, adjusts permissions]
    T --> L[Reconciliation, audit, and review]
    E --> L
    L --> I
```

The flow requires **observed permission sources at targets**. A permission may come from nested group membership, inherited roles, secondary accounts, direct ACLs, or local roles granted outside IAM.

**Approval and provisioning are only part of SoD.** An `Approve` decision does not make a prohibited conflict valid if policy forbids it, and an API must not rely solely on the fact that IAM previously approved a request.

## 6. Transaction-Level Rule Example

Consider the business operation of approving a payment:

```text
PERMIT approve_payment IF
    subject.lifecycle_status == "active"
    AND "payment-approver" IN subject.effective_roles
    AND subject.tenant_id == payment.tenant_id
    AND subject.identity_id != payment.created_by_identity_id
    AND payment.amount <= subject.approval_limit
    AND payment.status == "PENDING_APPROVAL"
ELSE DENY
```

This is **pseudocode**. The `created_by_identity_id` attribute must be recorded by the business system, never accepted from arbitrary client input to determine the creator. Limits, roles, tenant, and lifecycle status must also come from trusted sources.

Note: Someone without the `payment-approver` permission must be denied first even if they are not the creator. Someone holding a valid role is still denied if they created the transaction themselves. **RBAC and object-level SoD checks must both be correct.**

## 7. SoD Conflict Matrix

A **conflict matrix** is a tool to define and check sets of duties/roles that must not be combined:

| Permission A | Permission B | Conflict Condition | Control Direction |
| --- | --- | --- | --- |
| Create payment | Approve payment | Same transaction, per policy | Transaction SoD; optionally add SSD |
| Manage vendor | Approve vendor payout | Same entity or vendor | SSD or resource-scoped evaluation |
| Create user | Approve admin access | Request initiated by self | Approval SoD |
| Modify security policy | Disable/delete audit logs | Within the same protection boundary | SSD, privilege limits, and independent logs |
| Author production change | Self-approve release | For the same change request | Workflow SoD |
| Administer backups | Delete all backups and logs | Same recovery system | Segregate roles, require independent approval |

Not every pair above must be banned unconditionally in every organization. The process owner must define **risk level, resource boundaries, specific conditions, and viable compensating controls** before codifying them into policy.

**Do not design a conflict matrix solely by role name.** When a new permission is added to an existing role, prior conflicts can change while the role name stays the same.

## 8. SoD and Least Privilege

**Least privilege** requires each principal to hold only the permissions needed. **SoD** requires that certain combinations of permissions not be concentrated in the same principal or on the same transaction, even when each permission has its own business justification.

For example, a team lead may be responsible both for creating purchase requests and overseeing budgets. Each duty may be legitimate, yet **self-approving their own request** can still be prohibited.

To reduce violations:

1. Create roles with sufficiently narrow functional scope.
2. Avoid composite roles containing conflicting permissions.
3. Use ABAC scoped by tenant, project, and object.
4. Use JIT/JEA/PAM with time-bound privileges where appropriate.
5. Separate requester, approver, provisioner, and reviewer responsibilities.
6. Check conflicts against **effective permissions**, not only direct assignments.

**JIT does not automatically solve SoD.** A conflicting privilege active for 30 minutes can still be enough to create and self-approve a transaction; actions must be constrained at the business layer.

## 9. SoD Checks in Access Request and Approval Workflows

When a user requests a new entitlement, the system should:

1. Verify the **requester** and **beneficiary** (who may be different people).
2. Verify the resource/tenant and actual permissions conferred by the entitlement.
3. Compute the beneficiary's current effective permissions, including inherited roles.
4. Compute hypothetical permissions **if the request is granted**.
5. Evaluate SoD against the active rule version.
6. If a conflict exists, **Reject**, suggest an alternative role, or route to an authorized exception path.
7. If no conflict exists, continue through remaining approval steps; do not automatically conclude eligibility.
8. Before provisioning, **re-evaluate** because permissions, JML state, and data may have changed.
9. After provisioning, perform readback and audit.

A person may submit a request for themselves, but **must not self-approve sensitive access for themselves** if SoD policy forbids it. Approvers must be resolved from trusted owners/policy, not from a client-supplied `approverId`.

## 10. Joiner: Preventing Conflicts Before Initial Granting

For a **Joiner**, IAM computes **birthright** access from the HRIS or authoritative relationship source. If a business role bundles conflicting permissions, automated provisioning can introduce risk on day one.

Example:
- A Finance employee is granted `invoice-preparer` to create vouchers.
- The `invoice-approver` permission requires independent review.
- If the person is simultaneously eligible for both roles, the SoD engine enforces a policy **forbidding concurrent assignment** or **forbidding self-approval** depending on design.
- The workflow must record the decision, owner, and scope.

**Do not grant permissions prematurely simply because an account was provisioned before the start date.** Identity status, eligibility, and effective date must be evaluated at the time the access actually takes effect.

## 11. Mover: Detecting Role Accumulation and New Conflicts

**Mover** transitions frequently cause SoD violations when a user is granted a new role without removing the old role.

| Before Mover | New Role | Potential Conflict | Mitigation |
| --- | --- | --- | --- |
| `payment-creator` | `payment-approver` | Two steps of the payment cycle | Remove old role, enforce transaction SoD |
| `developer` | `production-release-approver` | Self-approve changes authored by self | Enforce change ownership controls |
| `support-operator` | `security-auditor` | Operate and self-audit trails | Revoke operational rights no longer needed |
| Project A access | Project A audit access | Both update and approve source data | Review role/scope per project |

A safe Mover workflow **recomputes desired entitlements** rather than only adding new permissions. If a handover overlap window is needed, the exception requires an owner, justification, expiry, and compensating controls.

**Removing a group in the IdP does not guarantee removing local roles in the target application.** Reconciliation and verification of actual permissions in the ERP, CRM, Git platform, or target API are required.

## 12. Leaver: Revoking Access Without Waiting for an SoD Review Cycle

When an employee or partner becomes a **Leaver**, business permissions lacking an ongoing basis must be revoked as of the termination effective time. SoD is never a reason to retain unauthorized access or delay deprovisioning.

Actions required:

- Disable the identity/account in the IdP or directory to block new sign-ins.
- Revoke roles/groups/ACLs via SCIM, connectors, or target APIs.
- Remove approval authority, delegations, and related control duties.
- Check secondary accounts, privileged accounts, and standalone credentials.
- Handle sessions and refresh/access tokens according to application capabilities.
- Read back entitlement state and verify prohibited actions are blocked.
- Record revocation outcomes, owners, and discrepancies requiring remediation.

**Disabling SSO does not automatically terminate all application sessions; SCIM `active=false` does not automatically revoke all tokens or local permissions.** Completion may be declared only after relevant access paths have been handled and verified per policy.

## 13. Detecting Cross-System Conflicts

A single business duty may span multiple applications: managing vendors in a CRM, creating payments in an ERP, and approving wire transfers in a banking portal. Checking SoD **within each application in isolation** can miss conflicting combinations.

```mermaid
flowchart LR
    I[Stable Identity] --> C[CRM: vendor-maintainer]
    I --> E[ERP: payment-preparer]
    I --> B[Bank portal: payment-approver]
    C --> S[End-to-end process SoD analytics]
    E --> S
    B --> S
    S --> D{Conflict within same business scope?}
    D -->|Yes| R[Risk owner assesses / remediates]
    D -->|No| K[Continue monitoring]
```

Accurate detection requires:

- Correlating accounts across applications to a single **identity ID**.
- Mapping technical entitlements to unified **business duties**.
- Resolving matching legal entity, tenant, project, account, or transaction.
- Computing direct permissions and permissions via group/role hierarchies.
- Distinguishing **capability to act** from **actual executed actions**.
- Recording source, rule version, and data freshness.

A matrix containing only role names without context typically causes excessive false positives or misses real violations.

## 14. Dynamic SoD and Runtime Enforcement

Being permitted to activate an approver role for a shift does not mean being permitted to approve every transaction. The **business API** must enforce checks against trusted source data.

For example, an `approveInvoice(invoiceId)` operation should verify:

- Subject is authenticated, active, and holds `invoice.approve`.
- Invoice belongs to the assigned tenant and data scope.
- Subject is not the transaction creator if policy forbids it.
- Approval limit and invoice status remain valid.
- No conflicting prior approval decision exists.
- Transaction integrity controls and audit logging are active.

**Do not rely on the client to supply `createdBy`.** The server must read transaction data and the stable identity. Enforcing checks only in the UI lets an attacker call the API directly to bypass the workflow.

## 15. SoD Exceptions and Compensating Controls

Not every organization has enough staff to segregate every duty. In emergencies or small organizations, policy may permit **time-bound approved exceptions** paired with compensating controls.

| Control | Purpose | Limitation |
| --- | --- | --- |
| Independent approval | Authorized owner accepts the risk | Does not legitimize strictly prohibited actions |
| JIT duration | Reduces time privileges are held | Does not prevent self-approval of a transaction |
| Scope restriction | Limits target resources/transactions | Requires server-side enforcement |
| Session monitoring | Provides evidence of actions taken | Does not replace prevention |
| Post-action reconciliation | Second person reviews transactions | Detects only after the action occurred |
| Dual control | Two parties jointly approve an action | Requires verifying genuine independence |
| High-priority alerting | Detects anomalous usage | Requires an operational response team |

Every exception must record **rule ID, subject, entitlement, resource, justification, owner, approver, expiration date, and post-review outcome**.

**Do not turn exceptions into permanent roles**, do not auto-allow simply because an approver is absent, and do not rely on an unverified `emergency=true` flag to bypass policy.

## 16. Break-Glass Privilege and SoD

**Break-glass** is an emergency mechanism to restore control when normal administrative paths fail. It may require broader privileges than everyday JIT, but must be purpose-built:

1. Define incident criteria and authorized activators.
2. Protect backup credentials or recovery access mechanisms independently.
3. Record the incident ID and monitor every use.
4. Scope actions to recovery where feasible.
5. Require approval/dual control or independent post-review per policy.
6. End the session, revoke related permissions/secrets, and verify state.
7. Review root cause and update rules.

**Break-glass does not mean SoD is permanently waived.** If prevention is infeasible during an emergency, the organization must apply proportionate compensating controls and prove access has been returned to a safe state.

## 17. SoD for Partner and Service/Workload Identities

### Partner Identity

A user authenticated through a partner IdP still requires authorization based on **partner ID, contract, tenant, sponsor, and actual roles**. If a partner is permitted to create requests in the enterprise system but must not self-approve them, SoD must operate at the target application, not solely at the partner IdP.

When a contract ends, associated access must be revoked even if the partner IdP continues authenticating the user. Do not use shared B2B group permissions to bypass per-tenant segregation of duties.

### Service Accounts and Workloads

An automation workflow may create a request and submit it to another system. If the same workload credential both **creates**, **approves**, and **executes payment**, business SoD can be defeated even when no human user holds both roles.

Controls include:

- Each workload has an explicit identity and owner.
- Separate request-creating services from approving/releasing services according to risk.
- Do not share `admin` tokens across pipelines, environments, or systems.
- Restrict credential scope, audience, environment, and lifetime.
- Audit who can modify pipelines or secrets to prevent indirect SoD bypass.
- When a technical owner undergoes Mover/Leaver, transfer ownership and revoke personal access to credentials.

**SoD applies not only to humans**; it applies to the ability to execute a risky sequence of duties, including through automation.

## 18. IdP, SSO, SCIM, and SoD Enforcement

| Component | Contribution | Limitation |
| --- | --- | --- |
| **HRIS / contract source** | Relationship status and business role | Does not know all application permissions |
| **IdP / AD** | Accounts, groups, and some claims | May lack local application roles |
| **SSO/OIDC/SAML** | Federated authentication and trusted claims | Does not prevent transaction conflicts |
| **SCIM / connector** | Provision/deprovision users and groups where supported | Not a general SoD policy engine |
| **RBAC / ABAC / PBAC** | Models roles, attributes, and policies | Must be enforced at the API |
| **IAM/IGA** | Pre-grant SoD analysis, periodic reviews | Needs observed state and accurate mappings |
| **Application PEP** | Blocks conflicting actions at the resource | Must use trusted transaction data |
| **Audit / reconciliation** | Detects drift and provides evidence | Does not replace deny decisions |

**An OIDC ID token is not an API access token.** Even a valid access token or session is insufficient to permit an operation if the SoD rule at the resource requires denial.

## 19. SoD in Access Reviews and Recertification

Review campaigns must detect not only "is this access still needed?" but also "**does the current permission set conflict?**"

Example:

| Identity | Permission A | Permission B | Assessment |
| --- | --- | --- | --- |
| Lan | `payment-creator` | `payment-approver` | Check SSD and transaction SoD |
| Minh | `developer` | `release-approver` | Check same-change policy |
| Hoa | `audit-reader` | `audit-log-deleter` | Log deletion permission may conflict |
| Workload R | `invoice.create` | `invoice.approve` | Requires automation segregation |
| Partner X | `contract.request` | `contract.approve` | Check partner/tenant scope |

Reviewers must see the **grant path**, account source, and active exceptions. If Remove is selected for a conflicting permission, the system must **deprovision, read back, and verify** at the target.

**100% of review items approved does not mean 100% of SoD violations are remediated.** Decisions must be separated from verified remediation.

## 20. Reconciliation and SoD Violation Remediation

```text
observed = effective_entitlements(identity, all_target_accounts)
conflicts = evaluate_sod_rules(observed, resource_scope, JML_state)

for each conflict:
    classify_risk_and_owner()
    choose_remove_change_or_time_bounded_exception()
    execute_controlled_remediation()
    verify_effective_access()
```

This is conceptual pseudocode, not runnable code. In practice, SoD on **executed transactions** is also needed alongside entitlement snapshots.

Standard workflow:

1. Collect observed permissions from IdP/AD and target applications.
2. Correlate accounts accurately to identities, including secondary privileged accounts.
3. Resolve role hierarchies, nested groups, direct grants, and policy-derived rights.
4. Apply the conflict matrix by scope and rule version.
5. Prioritize violations that allow modifying/deleting data or hiding logs.
6. Assign an owner; evaluate replacing roles, narrowing scope, or revoking access.
7. Execute deprovisioning and handle necessary sessions/tokens.
8. Perform readback and negative authorization tests on high-risk systems.
9. Record evidence, exceptions, SLA, and recheck in the next cycle.

**Connector success does not prove access has ceased to be effective**, especially if local role assignments, self-contained tokens, or cached claims remain.

## 21. Common SoD Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Comparing only role names | Misses inherited rights or new permissions | Compute effective permissions |
| Overly broad bans ignoring scope | High false positives and business bottlenecks | Scope by tenant/transaction/unit |
| Checking only SSD | Self-approval across sessions or transactions | Combine DSD and transaction controls |
| Checking only pre-grant | Conflicts emerge after Mover or role changes | Event-driven and periodic re-evaluation |
| Allowing self-approval of exceptions | Loss of independent control | Separate approver per policy |
| Not linking secondary accounts | Users hold conflicting rights across accounts | Identity correlation |
| Ignoring workflow automation | Workloads execute both steps | Service identities and duty-based policies |
| Not handling sessions/tokens after revoke | Violations remain executable | Revoke/TTL and current-state authorization |
| Not storing rule versions | Hard to explain historical decisions | Policy versioning and audit |
| Reporting only conflict counts | Unknown whether conflicts were resolved | Verified remediation and SLAs |

A rule producing too many false positives drives users to workarounds. Rules must be tuned to real business processes, **without weakening controls merely to improve metrics**.

## 22. Testing SoD Rules

A test suite should include:

| Scenario | Expected Outcome |
| --- | --- |
| User holds creator role, requests SSD-prohibited approver role | Reject or route per rule |
| User holds two valid roles not allowed concurrently | DSD blocks conflicting activation |
| User creates and self-approves same transaction across two sessions | Transaction SoD denies |
| User belongs to nested group granting approver rights | Conflict detection catches indirect access |
| Sensitive permission added to an existing role | Re-evaluate current holders of the role |
| Mover retains old permissions | Detect and revoke residual rights |
| Leaver has an existing session | API stops accepting policy-violating actions |
| Partner in tenant A requests tenant B transaction | Deny before or alongside SoD check |
| Workload creates and approves same transaction | Block per business policy |
| Approver self-approves admin access for themselves | Workflow denies per approval SoD |
| Expired exception | Do not continue granting/activating access |
| Connector removes role but old token remains accepted | Negative test catches session/token gap |

Testing must cover **direct APIs, JML changes between approval and provisioning, concurrent events, policy caches, and missing data**—not just UI tests that hide an approve button.

## 23. Audit and SoD Governance Metrics

An audit record should include **rule ID/version, identity ID, account, entitlement/role, resource scope, conflict, timestamp, decision, owner, approval/exception, remediation command, and readback result**. For transactions, a correlation ID linking creator, approver, and resource is required.

Never log plaintext passwords, OTPs, access/refresh tokens, API keys, cookies, or secrets in audit logs. Restrict permissions and protect log integrity so business-privileged users cannot erase their own trails.

Useful metrics:

- **Active SoD conflicts:** number of active conflicting permission combinations.
- **High-risk conflicts:** number of unresolved high-impact conflicts.
- **Prevented toxic combinations:** number of access requests blocked by rules.
- **Exception count/age:** number and age of exceptions.
- **Expired exceptions:** expired exceptions still in effect.
- **Remediation latency:** time from detection to actual access revocation.
- **Verified resolution rate:** percentage of conflicts verified no longer present.
- **Mover-induced conflict rate:** rate of conflicts introduced by role changes.
- **Transaction-level SoD denials:** number of self-approval actions denied.
- **Orphan/uncorrelated accounts:** accounts not linked to identities for analysis.
- **Cross-application coverage:** proportion of systems participating in business processes that are covered.

Success must not be judged solely by a drop in reported conflicts. Low counts can reflect **missing observational data**, not genuinely safe access.

## 24. Self-Check Scenarios

**Scenario A:** A user holds `payment-creator` and `payment-approver`, but the company only prohibits self-approving one's own transactions. Is it mandatory to reject the second assignment? **Not necessarily** if policy chooses transaction SoD over SSD; however, organizational requirements must be checked and enforced at the API.

**Scenario B:** A company has DSD forbidding simultaneous activation of creator and approver in the same session. A user opens two sessions to self-approve. Is DSD sufficient? **No.** Transaction-level checks comparing creator and approver are required.

**Scenario C:** A Mover employee transitions to an approver position while still holding the old creator role. Can only the new role be approved? **No.** Conflicts must be evaluated and ungrounded rights revoked.

**Scenario D:** Group `Finance-Managers` is nested into `Payment-Approvers`. A user has a conflict via the nested group. Can it be ignored because the role is not directly assigned? **No.** Effective permissions must be evaluated.

**Scenario E:** A service account can create and approve payment requests. Is this an SoD violation? **Potentially yes**, because SoD applies to a workload's ability to execute a conflicting action chain, depending on business policy.

**Scenario F:** A reviewer selects Remove for a conflicting permission, yet the ERP still accepts an old token. Can the violation be closed? **Not yet.** Effective permissions must be verified and sessions/tokens handled per design.

## Takeaways

**Segregation of Duties (SoD) rules** prevent **a single principal from executing conflicting duties**, spanning **Static SoD**, **Dynamic SoD**, **transaction-level SoD**, and **approval-workflow SoD**. Sound design requires **business duties, role/permission mappings, resource scopes, trusted data sources, a conflict matrix, owners, time-bound exceptions, and API enforcement**. Across the **Joiner–Mover–Leaver** lifecycle, check before granting, re-evaluate upon duty changes, revoke when basis ends, and **verify effective access at target systems**. Combine **IdP/SSO, SCIM, RBAC/ABAC, service identity governance, access reviews, audit, and reconciliation** so SoD becomes an active control against risky access and actions rather than a paper matrix.
