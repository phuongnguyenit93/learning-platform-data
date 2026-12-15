# Defining the Policy Model in IAM Program Design

An **Identity and Access Management (IAM)** program cannot govern the identity lifecycle merely by creating accounts and syncing groups. The system must also consistently answer: **who may access which resource, perform what action, under what conditions, for how long, and who is accountable for that decision?** The set of decision rules, input data, precedence order, and enforcement mechanisms is called the **policy model**.

For example, if an employee holds the `FINANCE_ANALYST` role but is locked due to a security incident, are they allowed to download reports? When they transfer to Engineering, which permissions must be revoked immediately? If the system does not receive a contractor's contract status, how will policy handle it? These are decisions that need verifiable answers within the policy model design.

This lesson belongs to the **IAM Program Design** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. Applicable scope includes **Joiner–Mover–Leaver (JML)**, identity verification, account/entitlement provisioning and revocation, IdP, SSO, SCIM, RBAC/ABAC, service identities, auditing, and preventing residual access. No special supplementary notes apply to this lesson.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the policy model from the role model, identity source, account scope, authentication, and provisioning mechanisms.
2. Identify the minimum inputs for an access decision: subject, action, resource, context, and lifecycle state.
3. Design policies with explicit **allow conditions, deny conditions, conflict rules, missing-data defaults**, and enforcement points.
4. Connect JML grant/revoke policies with runtime authorization decisions.
5. Combine RBAC, ABAC, Separation of Duties (SoD) controls, time-bound privileges, and emergency exceptions.
6. Build data contracts, test matrices, audit logs, and policy version governance mechanisms.

## 2. What Is a Policy Model and How Does It Differ from Other IAM Components?

A **policy** is a rule specifying the conditions and outcome of a decision. A **policy model** describes how one or more policies are represented, evaluated, combined, enforced, and governed across the entire system.

| Component | Question Answered | Example |
|---|---|---|
| **Identity source** | Who or which system has authority to confirm information? | HRIS confirms employee status; contract system confirms contractor expiration date. |
| **Account scope** | Which accounts and systems fall under governance scope? | IdP accounts, SaaS, cloud admin, local accounts, and service accounts. |
| **Role model** | Which jobs or responsibilities correspond to which entitlements? | Role `FINANCE_ANALYST` includes permission to read approved financial reports. |
| **Policy model** | Which conditions permit/forbid role assignment, permission grants, and action execution? | Allow reading reports only within the assigned tenant while the identity is valid. |
| **IdP / SSO** | Who can authenticate, establish login sessions, and transmit claims? | MFA, OIDC/SAML, federated authentication. |
| **Provisioning / SCIM / API** | How are account states and entitlements applied to target systems? | Create users, assign groups, disable accounts, or remove permissions. |
| **Applications / APIs / resources** | Where are access decisions enforced? | The API rejects reads of data outside the caller's tenant. |

A valid role **does not automatically equate** to currently permitted access. Policy may require valid employment status, no security hold, matching tenant, time limits, or additional approvals.

### Distinguishing Two Decision Times

A policy model should clearly describe **two layers** that commonly work together:

- **Lifecycle and provisioning policy (provisioning/governance policy):** decides whether to create an account, assign a role, revoke entitlements, or require review/approval when receiving JML events.
- **Runtime authorization policy:** decides whether to permit a specific action on a specific resource at the moment a request is processed.

For example, IAM provisions the `REPORT_VIEWER` role for an employee in an application. When the employee calls the API to read a report, the application must still verify that the report belongs to the right tenant and the user is not restricted by active policies. The provisioning layer and runtime layer must be **policy-consistent**, though they do not necessarily run on the same engine.

## 3. Components of a Policy Decision

A common authorization model uses the tuple **subject – action – resource – environment**, enriched with relationship info, lifecycle state, and verification provenance.

| Component | Meaning | Illustrative Data |
|---|---|---|
| **Subject** | Identity or workload requesting access | `identityId`, `identityType`, roles, tenant, contract status. |
| **Action** | Requested operation | `report:read`, `expense:approve`, `user:disable`, `secret:rotate`. |
| **Resource** | Target resource or object being accessed | `reportId`, `tenantId`, `projectId`, sensitivity, owner. |
| **Environment** | Execution context | Time, prod environment, MFA status, session trust level, risk. |
| **Relationship** | Relationship between subject and resource | Project member, manager, resource owner, transaction creator. |
| **Lifecycle state** | Existence and access eligibility of the identity | `ACTIVE`, effective date, contract end, `securityHold`. |
| **Policy metadata** | Rationale and auditability of the decision | Policy ID, version, owner, validity, approval, reason, correlation ID. |

The system must define the **authoritative source** for each attribute. Department may come from HRIS; workload owner from the service catalog; emergency lock status from security; data classification from the data catalog. Never blindly trust tenant/role values sent by the client if the server can verify or derive them from trusted sources.

### An Illustrative Decision Request

~~~json
{
  "subject": {
    "identityId": "idn-1042",
    "identityType": "EMPLOYEE",
    "lifecycleStatus": "ACTIVE",
    "securityHold": false,
    "effectiveRoles": ["FINANCE_ANALYST"],
    "assignedTenants": ["VN"]
  },
  "action": "report:read",
  "resource": {
    "resourceId": "report-853",
    "tenantId": "VN",
    "classification": "INTERNAL"
  },
  "environment": {
    "mfaSatisfied": true,
    "sessionRisk": "LOW"
  },
  "requestId": "req-c3f8"
}
~~~

This is illustrative data at the decision point, **not a set of claims to stuff verbatim into a token**. Trustworthiness and freshness of information are critical: sensitive lifecycle attributes may need to be looked up from verified sources or maintained via caches with clearly bounded lifetimes.

## 4. Policy Layers Needed in an IAM Program

Do not lump every rule into a single allow expression. Categorizing policies by purpose clarifies owners and enforcement points:

| Policy Class | Decision Question | Common Enforcement Points |
|---|---|---|
| **Identity eligibility** | Is the identity valid and within its effective window? | Ingestion layer, IGA, IdP, lifecycle governance system. |
| **Account lifecycle** | When to create, lock, disable, delete, or review accounts? | JML workflows, provisioning connectors, target systems. |
| **Access assignment** | Who is eligible for a role/entitlement? Whose approval is needed? | IGA, access requests, role catalog. |
| **Authentication / session** | What MFA, strong auth, session lifetime, or device posture is required? | IdP, SSO, session control services. |
| **Runtime authorization** | What actions may the subject perform on the current resource? | Backend/API, services, policy enforcement points. |
| **Privileged access** | When is elevation allowed, for how long, and is PAM/JIT required? | PAM, cloud IAM, admin tools, and sensitive APIs. |
| **Separation of Duties** | Which roles or operations must not be combined? | Role assignment, approvals, business workflows. |
| **Access review / recertification** | Who must recertify ongoing access need and when? | IGA, application owners, business managers. |
| **Exception / emergency** | Who may authorize exceptions; what compensating controls are needed? | Exception approval workflow, break-glass, SOC. |
| **Audit / retention** | What decisions and evidence must be logged, for how long, and who may view them? | IAM audit pipeline, SIEM, records management system. |

Each layer may be implemented using different tools. What matters is specifying **which rules apply to which subjects** and leaving no gaps between "approved," "provisioned," and "enforced."

## 5. Decision Architecture: PAP, PDP, PIP, PEP

For runtime authorization, policy architecture typically separates four responsibilities:

- **Policy Administration Point (PAP):** manages policy authoring, versioning, testing, approval, and publishing.
- **Policy Decision Point (PDP):** evaluates a request along with required facts to return a decision, such as `Permit` or `Deny`.
- **Policy Information Point (PIP):** supplies attributes or facts needed for evaluation, such as department, tenant, contract status, or resource classification.
- **Policy Enforcement Point (PEP):** blocks or allows the actual action based on the decision, typically placed at the API, application, gateway, or data layer.

~~~mermaid
flowchart LR
    HR["HRIS / VMS / service catalog<br/>Lifecycle sources"] --> ID["Registry / IGA<br/>Identity and JML"]
    ID --> PROV["Provisioning / SCIM / API<br/>Accounts + entitlements"]
    PROV --> APP["Applications / resources"]
    DEV["PAP<br/>Author - approve - publish policy"] --> PDP["PDP<br/>Evaluate access"]
    SRC["PIP<br/>Trusted attributes"] --> PDP
    ID --> SRC
    APP --> PEP["PEP<br/>Block / allow at access point"]
    PEP -->|Decision request| PDP
    PDP -->|Permit / Deny + reason| PEP
    PEP --> AUDIT["Audit / monitoring"]
    PDP --> AUDIT
    PROV --> AUDIT
~~~

A single product may bundle PAP/PDP/PIP/PEP, yet the responsibilities must still be defined. **The PEP must sit where it can actually prevent the action**: merely hiding an "Approve" button in the UI is insufficient if the user can still call the API directly.

For high-risk operations, the PEP must verify that the PDP decision corresponds to the exact **subject, action, resource, and request context**. Never apply a result to a different resource or reuse a stale decision beyond a safe time window.

## 6. Defining Precedence Rules and Evaluation Outcomes

When multiple policies apply simultaneously, the system needs an explicit **combining algorithm**. Never let file order or service completion order determine access randomly.

### 6.1. A Common Design Pattern

1. **Mandatory blocking conditions:** invalid identity, expired window, security hold, or unmet required authentication → deny.
2. **Negative / conflict conditions:** SoD violations, restricted resources, or explicit deny rules → deny.
3. **Allow conditions:** valid entitlement/role, within scope, and ABAC conditions satisfied → may permit.
4. **Default:** no valid permit basis found → deny (*default deny*).

Many systems represent internal evaluation results as `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`. When implementing, define how these combine per operation type. For sensitive actions, **never equate "indeterminate" with "permit."**

| Scenario | Expected Outcome | Explanation |
|---|---|---|
| Has read role, tenant matches, valid identity | `Permit` | All allow conditions are verified. |
| Has allow role, but `securityHold=true` | `Deny` | Security restriction takes precedence per approved policy. |
| No role or entitlement for the action | `Deny` | No allow basis; default deny applies. |
| Has approval rights, but transaction created by self | `Deny` | Violates transaction-level SoD. |
| Cannot verify contractor status on sensitive resource | Deny or pause per defined policy | Missing critical data must not silently permit. |
| Request falls outside a sub-policy's scope | `NotApplicable` for that policy | Combiner continues evaluating other policies per configured rules. |
| Attribute service returns an error | `Indeterminate` at evaluation layer | Requires error handling rules, audit logging, and remediation path. |

**Precedence order is not an immutable law for every business case.** If an organization allows break-glass in certain incidents, that must be a separate approved decision path with compensating controls, scope, expiration, and audit. Avoid writing a rule like "emergency=true → Permit everything" that bypasses all controls.

### 6.2. Boundary Between "Unverifiable" and "No Longer Valid"

An effective, valid termination event must trigger revocation. However, an **HRIS connection error** does not prove that all employees have terminated. When a source system is unavailable, the policy model should distinguish:

- Last known valid state, its freshness, and when trust in that information expires.
- Operation type (reading low-sensitivity info vs. changing production admin rights).
- Online check capability, degraded operating mode, and risk response mechanisms.

For instance, the system can temporarily block **new permission grants** when HR evidence is missing, while maintaining a separate availability procedure for risk-assessed tasks. For sensitive access, expiration of trust in critical data should generally result in denial or pending verification.

## 7. Choosing Policy Representations: RBAC, ABAC, and Relationships

### 7.1. RBAC for Stable Job Groups

**RBAC (Role-Based Access Control)** decides permissions based on assigned roles. For example, `SUPPORT_AGENT` allows viewing support request records. This model fits when many people share similar duties, making role-based approval and review straightforward.

A role is a **policy input**; holding a role may not be sufficient if the request must also satisfy lifecycle state, tenant scope, or transaction conditions.

### 7.2. ABAC for Context-Dependent Conditions

**ABAC (Attribute-Based Access Control)** uses attributes of the subject, action, resource, and environment. For instance, `SUPPORT_AGENT` may read a ticket only when `ticket.tenantId` matches the assigned tenant and the ticket is not restricted under data policy.

ABAC avoids creating excessive roles differing only by tenant, project, limit, or data classification. In return, ABAC requires trustworthy attribute sources, missing-data handling, and thorough testing.

### 7.3. Ownership and Resource-Level Sharing Relationships

For collaborative applications, relationships like "project owner," "team member," or "shared by resource owner" may be needed. This is sometimes modeled as **Relationship-Based Access Control (ReBAC)**. It complements RBAC/ABAC when access decisions depend on a relationship graph across users, groups, and resources.

For example, someone may view a document because they are a member of Project A, even without a `DOCUMENT_GLOBAL_READER` role. Relationships must have clear sources and lifecycles; shared access must not persist indefinitely after a user leaves the project.

### 7.4. Hybrid Model

In practice, you can combine them:

~~~text
Role       : EXPENSE_APPROVER
Resource   : expense-123 (tenant VN, amount 12_000_000)
Attributes : approvalTenantId=VN, approvalLimit=20_000_000
Relation   : requesterIdentityId != approverIdentityId
Context    : lifecycle ACTIVE, securityHold=false

Decision   : Permit if all mandatory conditions are satisfied
~~~

Roles determine the **action category**; attributes and relationships determine the **resource and conditions**. A hybrid model works well when an organization wants both an easily governable role catalog and fine-grained enforcement inside applications.

## 8. Policy Model Example: Expense Approval Application

Suppose an enterprise runs the multi-tenant ExpenseHub application. Business requirements:

- Employees can create expense claims for their assigned tenant.
- Approvers with `EXPENSE_APPROVER` and a sufficient limit can approve claims.
- Claim creators cannot self-approve their own claims.
- Payment executors cannot simultaneously approve the same transaction.
- Access is blocked if the identity expires or is under a security hold.
- Every approval action must log both the decision and execution.

### 8.1. Policy Matrix

| Action | Subject / Role | Resource | Mandatory Conditions | Outcome When Unmet |
|---|---|---|---|---|
| Create claim | `EXPENSE_REQUESTER` | New claim | Allowed tenant, valid identity | Deny creation. |
| View claim | `EXPENSE_REQUESTER` | Own claim | Subject matches creator, matching tenant | Deny view. |
| View claim | `EXPENSE_AUDITOR` | Claims in audit scope | Valid audit assignment, read-only | Deny or restrict to scope. |
| Approve | `EXPENSE_APPROVER` | Claim pending approval | Matching tenant, within limit, not creator, no SoD conflict | Deny approval. |
| Execute payment | `PAYMENT_EXECUTOR` | Approved claim | Valid payment scope and not transaction approver if prohibited by policy | Deny payment. |
| Configure permissions | `EXPENSE_SECURITY_ADMIN` | Application policy | Privileged approval, strong auth, appropriate duration | Deny change. |

### 8.2. Structured Policy Sample

~~~yaml
# Illustrative schema for design discussion; does not run directly on an IAM product.
policySet:
  id: expense-authorization
  version: 4
  ownerTeam: FinanceSecurity
  lifecycleStatus: APPROVED
  effectiveFrom: "2026-10-01T00:00:00Z"
  combiningRule: DENY_OVERRIDES
  defaultDecision: DENY
  mandatoryConditions:
    - subject.lifecycleStatus == ACTIVE
    - subject.securityHold == false
    - subject.isAuthenticated == true
  rules:
    - id: approve-expense
      effect: PERMIT
      actions: [expense:approve]
      requiredRole: EXPENSE_APPROVER
      conditions:
        - subject.approvalTenantId == resource.tenantId
        - resource.amount <= subject.approvalLimit
        - resource.requesterIdentityId != subject.identityId
        - resource.status == PENDING_APPROVAL
        - transaction.sodCheckPassed == true
      auditLevel: HIGH
    - id: deny-security-hold
      effect: DENY
      when: subject.securityHold == true
      auditLevel: HIGH
~~~

**Semantics warning:** expression strings only illustrate the concept. Production implementations require a policy language and compiler/engine with strict data typing and operator definitions. Missing/null fields, monetary/currency comparisons, clocks, logical expressions, and precedence must all be defined. Never rely on parsing such strings with `eval`.

### 8.3. Pseudocode for a Runtime Decision

~~~text
authorize(subject, action, resource, context):
    facts = loadTrustedAttributes(subject, resource, context)

    if facts.missingCriticalData or facts.isStaleFor(action):
        return Deny("cannot-verify-required-facts")
    if not facts.isAuthenticated or facts.securityHold:
        return Deny("security-gate")
    if not facts.lifecycleEligibleAt(context.now):
        return Deny("lifecycle-ineligible")

    matches = findApplicablePolicies(action, resource, context)
    if violatesMandatoryRestriction(matches, facts):
        return Deny("mandatory-restriction")

    permits = evaluatePermitRules(matches, facts)
    if not permits:
        return Deny("no-applicable-permit")

    if not satisfiesTransactionSoD(subject, action, resource):
        return Deny("sod-violation")

    return Permit("policy-conditions-satisfied")
~~~

This simplified pseudocode explains the decision flow and omits full combining rules, source verification, caching, post-decision obligations, and error handling. For data-mutating operations, conditions such as claim status and approver must be **checked atomically with the write operation** whenever concurrency races (*time-of-check to time-of-use*) are possible, preventing the claim from changing between authorization and update.

### 8.4. Evaluation Result and Enforcement Obligations

A decision response may contain:

~~~json
{
  "requestId": "req-c3f8",
  "decision": "PERMIT",
  "policySetId": "expense-authorization",
  "policyVersion": 4,
  "reasonCode": "policy-conditions-satisfied",
  "obligations": [
    "record-expense-approval-audit",
    "verify-current-transaction-state"
  ]
}
~~~

`obligations` are actions or conditions that the PEP **must execute** before or when permitting access per design; if a mandatory obligation cannot be fulfilled, execution must not silently proceed as if no condition existed. Response data returned to the client should be minimal to avoid leaking sensitive internal conditions or unnecessary personal information.

## 9. Policy Model Tied to Joiner–Mover–Leaver

### Joiner — Eligible, Yet Not Automatically Granted Everything

When HRIS or the contract management system confirms someone starts a relationship with the organization, IAM checks:

1. Is the identity verified with a stable source key?
2. Has the start time taken effect, and are there any security blocks or incomplete mandatory checks?
3. Which accounts in scope are created or activated?
4. Which baseline roles are granted by policy, and which require separate approval?
5. Have provisioning actions executed at the IdP/applications, and have results been read back?

For example, an HR record is created on 01/06 with a start date of 15/06. Policy may allow preparing accounts early while activating sign-in or sensitive entitlements only at the approved effective time. Distinguish **record entry date** from **permission effective date**.

### Mover — Recalculating Permissions from New State

When department, project, job role, manager, or tenant scope changes, IAM recalculates **desired permission state** from active policies:

~~~text
desiredEntitlements = evaluateAssignmentPolicies(newIdentityFacts)
actualEntitlements  = observeEntitlementsAtTargets(identity)

toGrant  = desiredEntitlements - actualEntitlements
toRevoke = actualEntitlements - desiredEntitlements

checkSoDAndApproval(toGrant, actualEntitlements, toRevoke)
executeRiskAwareRevokeAndGrantPlan()
reconcileTargetsUntilConfirmedOrEscalated()
~~~

This comparison is conceptual: when an entitlement is granted by multiple valid roles simultaneously, do not remove it while another valid grant source remains. You must consider **grant provenance, scope, expiration, and direct grants**.

For example, an employee moves from expense approval to payment execution. If SoD forbids holding both permissions simultaneously, the Mover workflow must revoke and verify removal of approval rights before granting payment execution rights, or apply an equally safe atomic/temporary-lock mechanism. Simply adding the new role and waiting for the next sync to delete the old role can create a control gap.

### Leaver — Defining Termination Conditions for All Access

When an authoritative source emits a termination/contract-end event with an effective time, policy must decide:

- Block sign-in and active sessions across available channels.
- Revoke assignments and entitlements across **every account in scope**, including local accounts and directly granted permissions.
- Revoke or rotate personally bound credentials such as tokens, API keys, and SSH keys as needed.
- Retain audit records or data per legal retention periods, separate from disabled access permissions.
- Track connector failures and continue reconciling until target permissions are confirmed revoked.

**"SCIM disable command sent" does not equal "Leaver complete."** Evidence from the target application or a verified manual process is required. An account may lose SSO login while retaining old tokens, direct permissions, or local login paths.

### Non-Human Identities Have Their Own Lifecycles

Service accounts and workload identities must not depend entirely on the `employeeId` of the engineer who created them. The policy model must bind them to `serviceId`/`workloadId`, environment, purpose, service owner, and a review schedule.

When an employee owner leaves, policy may trigger **ownership transfer, permission review, and credential rotation**; revoking the entire account depends on whether the workload has stopped running and on risk assessment. When the service is decommissioned, events from the workload management system serve as the direct basis for revoking machine identities.

## 10. Attribute Quality and IdP/SSO Latency

Policies are only as reliable as the accuracy and freshness of the data used to evaluate them.

| Attribute | Common Source / Owner | Risk if Wrong or Stale |
|---|---|---|
| `employmentStatus`, effective dates | HRIS | Departed staff retain access or new hires are wrongly blocked. |
| `contractEndAt` | Contract system / VMS | Expired contractors keep permissions. |
| `departmentId`, `managerId` | HRIS or authoritative org data | Wrong roles assigned, wrong approvers routed. |
| `securityHold` | SOC / IdP per security process | Emergency locks bypassed. |
| `assignedTenantIds` | Assignment system / business owner | Cross-tenant data leakage. |
| `resource.classification` | Data owner / data catalog | Access permitted above sensitivity limits. |
| `workloadId`, `serviceOwnerId` | Service catalog / cloud inventory | No identifiable accountable subject. |
| `mfaSatisfied` or auth level | IdP / session infrastructure | Sensitive access permitted without sufficient authentication. |

**Token issuance by the IdP does not mean claims remain fresh until session end.** If permissions change mid-session, role or group claims inside an already-issued token may not reflect the new decision. For sensitive resources, choose one or more appropriate mechanisms such as short-lived tokens, backend policy evaluation, online state checks, supported session/token revocation, and emergency invalidation signals.

Do not rely entirely on client-modifiable claims. The PEP must validate tokens and trusted attributes; the actual resource being accessed must be verified server-side, especially tenant IDs or owner IDs appearing in URLs.

### Missing Data and Disconnection Policies

For every critical attribute, document:

1. Authoritative source and retrieval interface.
2. Format, required fields, and version/effective timestamp.
3. Freshness window for trust and refresh conditions.
4. Action when fields are absent, mismatched, or the source is unavailable.
5. Alert recipients, recovery procedures, and events to audit.

Continuing to use cached data is a **risk decision** that must be codified in policy, not applied blindly to all actions. For high-privilege grants or sensitive data operations, re-verification is generally required once core attributes become stale.

## 11. SoD, Least Privilege, JIT, and Time-Bound Access

### Separation of Duties

**Separation of Duties (SoD)** prevents an individual from executing conflicting steps independently:

- **Static SoD:** prohibit holding two conflicting roles simultaneously—for example, expense approver and payment executor if barred by organizational policy.
- **Dynamic SoD:** checked per specific transaction—for example, the claim creator cannot approve that claim even with a valid approver role.
- **Approval separation:** a requester for special privileges cannot self-approve their own request.

SoD must examine **effective permissions** across all paths: inherited roles, dynamic groups, direct grants, and exceptions. Comparing role names alone can miss conflicting entitlements.

### Least Privilege and Scoped Roles

The **least privilege** principle requires granting only the permissions needed, on the required resources, for the required duration. For example, a role reading VN tenant reports should not allow reading other tenants or administering the reporting system.

Where privileged access is used, policy should explicitly define:

- Eligibility requirements and independent approvers.
- MFA or stronger authentication levels where required.
- Permitted resource scope, actions, and time window.
- **Privileged Access Management (PAM)**, **Just-in-Time (JIT)** elevation, or **Just-Enough-Access** where supported by platforms.
- Logging and verifying permission revocation when the window ends.

An expired admin session must result in **termination of effective privileges** at the enforcement system. Recording an expiration date in a catalog while leaving cloud permissions active indefinitely is an incomplete design.

## 12. Exception and Break-Glass Policies

Operations can give rise to exceptions—for example, a legacy app lacking MFA support, or an IdP outage requiring a **break-glass account** for service recovery. The policy model must specify:

| Condition | Governance Requirement |
|---|---|
| Exception reason | Documented business need, incident, or technical constraint. |
| Subject and scope | Permitted accounts/people, systems, resources, privileges, and time bounds. |
| Approval authority | Owner and risk-accepting authority; no arbitrary self-approval. |
| Compensating controls | PAM, credential protection, session monitoring, network limits, or extra reviews. |
| Duration and termination | Expiration date, renewal criteria, and revocation confirmation upon end. |
| Auditing | Who activated it, when, what actions occurred, outcomes, and post-incident review. |

**Break-glass** is not a permanent all-access pass. Emergency accounts may need to exist independently of a failing authentication system, yet they must be strictly protected and monitored, operating only under approved scenarios. Recovery drills, custodian reviews, and post-use credential rotation must follow policy.

When an exception expires, permission revocation must be confirmed at the target. **Do not auto-renew** simply because the owner did not respond.

## 13. Lifecycle Governance of Policies Themselves

Policies must also undergo a controlled lifecycle, because a single change can expand or narrow access for thousands of identities simultaneously.

~~~mermaid
flowchart LR
    D["Draft<br/>Purpose, owner, conditions"] --> R["Review<br/>Security + business"]
    R --> T["Test<br/>Positive / negative / SoD"]
    T --> A["Approve<br/>With evidence"]
    A --> P["Publish<br/>Version + rollout"]
    P --> M["Monitor<br/>Decisions + drift"]
    M --> C["Change / retire<br/>Impact assessment"]
    C --> D
~~~

Each critical policy requires a record including:

| Governance Attribute | Purpose |
|---|---|
| `policyId`, `version` | Trace the exact version that decided a specific access event. |
| `purpose` and `owner` | Who is accountable for content and protection goals. |
| `target`, `scope` | Subjects, apps, tenants, environments, and actions/resources covered. |
| `effect`, `combiningRule` | Evaluation logic, Permit/Deny combination, and default behavior. |
| `sourceContracts` | Attribute sources, trust, freshness, and error handling. |
| `approvals`, `SoD` | Approval prerequisites and conflict checks. |
| `effectiveFrom`, `effectiveUntil` | Start and end timestamps of validity. |
| `tests`, `rolloutPlan`, `rollbackPlan` | Verification evidence, deployment, and recovery steps. |
| `reviewAt`, `lifecycleStatus` | Recertification cadence; draft, active, deprecated, retired. |

### Policy Changes Must Undergo Impact Analysis

For example, adding `report:export` to the `FINANCE_ANALYST` role does not affect only new requesters: **everyone currently holding the role** may gain export privileges. Before publishing, determine:

1. Which people, workloads, and resources will gain new access or be blocked?
2. Does it violate SoD, tenant boundaries, or data policies?
3. Which applications and connectors must update actual entitlements?
4. Are re-approvals, notifications, or usage guidelines required?
5. If rollout fails, is rolling back the policy sufficient or must provisioned entitlements at targets also be revoked?

In large systems, **dry-run/simulation** can compare new policy decisions against the running version, roll out to small cohorts, and monitor unexpected spikes in permits or denies. Test results are meaningful only when sample requests represent the real environment, including negative cases.

## 14. Testing the Policy Model with Decision Tables

Policies need **expected-outcome tests** before entering production. Each test must specify input facts, expected decision, and, where applicable, required provisioning actions.

Example for the expense approval system:

| Test Case | Key Facts | Expected Outcome |
|---|---|---|
| 1. Valid approval | Correct role, matching tenant, sufficient limit, different creator, active identity | `Permit` and record audit. |
| 2. Tenant mismatch | Holds role, but resource belongs to another tenant | `Deny`, without leaking content. |
| 3. Insufficient limit | `expense.amount > approvalLimit` | `Deny`. |
| 4. Self-approval | `requesterIdentityId == identityId` | `Deny` per SoD. |
| 5. Locked user | `securityHold=true` | `Deny` even though role still exists. |
| 6. Expired contractor | `now >= contractEndAt` | Ineligible for access; trigger JML revocation. |
| 7. Missing core data | Cannot verify tenant or lifecycle state | Deny / hold for verification per safe policy. |
| 8. Stale role claim | Token still has role, but assignment was revoked | Disallow on sensitive systems when current decision source reports revoked. |
| 9. Overlapping roles | Two roles grant same entitlement; only one is removed | Retain permission if another valid grant source remains; check SoD simultaneously. |
| 10. Direct out-of-band permission | App still has permission, though role catalog has no basis | Reconciliation detects drift and triggers revocation/exception. |
| 11. Expired elevation session | JIT expiry passed | Block admin access and verify target role has expired. |
| 12. Attribute connection loss | PIP fails during approval | Do not auto-permit; return error/deny per policy with alert. |

### Test Enforcement Points Too

Do not run unit tests only on policy expressions. Verify end-to-end:

- Does the backend/API genuinely block a `Deny` request, even when submitting URLs or resource IDs directly?
- Does the application use the verified tenant and actual resource rather than arbitrary attributes from the request?
- Is role revocation via SCIM/API verified against actual target state?
- Do tests catch directly assigned permissions or nested groups?
- Does the application log and track failures to execute mandatory PEP obligations?
- Do sensitive operations handle race conditions between a Permit decision and transaction updates?

A policy returning `Deny` accurately while the API still executes the mutation is an **access enforcement failure**, not a secure IAM system.

## 15. Policy Auditing and Monitoring

To investigate incidents or review permissions, the system must answer **who requested what, on which resource, when, under which policy decision, and what actually happened**.

An audit event should contain at least:

- Request/correlation ID; request, decision, and execution timestamps.
- Stable identity or workload ID; identity type, associated accounts/tenants.
- Action and resource ID; sensitivity classification if needed.
- Policy ID, version, decision, and reason code; provenance/version of core attributes.
- PEP or provisioning outcome: succeeded, denied, pending, failed, or unreconciled.
- Approvals, exceptions, and accountable owners if the decision involves privilege elevation.

Logs must not contain passwords, bearer tokens, secrets, or full personal data when unnecessary. Store only minimal attributes needed to explain decisions, protect logs from unauthorized tampering, and define retention periods per organizational requirements.

### Metrics to Detect Policy Model Issues

| Metric | What to Observe |
|---|---|
| **Authorization decision drift** | Rate of differing decisions between new and active policy versions on the same request set. |
| **Deny/Permit anomaly** | Anomalies in allow/deny rates by app, role, tenant, or resource. |
| **Policy coverage** | Sensitive actions/resources lacking a PEP and owned policy. |
| **Attribute freshness/error rate** | Frequency of stale, missing, errored, or mismatched source attributes. |
| **SoD violation rate** | Role/permission or transaction conflicts blocked or handled as exceptions. |
| **Provisioning reconciliation drift** | Discrepancy between desired entitlements and actual permissions. |
| **Leaver revocation latency** | Time from effective termination milestone until target permissions are confirmed revoked. |
| **Exception aging** | Overdue or ownerless exceptions, especially privileged ones. |
| **Policy review compliance** | Sensitive policies reviewed on schedule with approval evidence. |

Metrics must be analyzed by risk level. A high deny rate could signal an attack, or it could reflect misconfigured policies or attribute data; cross-check logs and context before jumping to conclusions.

## 16. Process for Defining a Policy Model in an IAM Project

An implementation team can follow this roadmap:

1. **Agree on control objectives:** list actions to protect, sensitive data, risks, SoD requirements, and audit obligations.
2. **Define boundaries:** identity types, account scope, systems/tenants, and resources included in Phase 1.
3. **Confirm data sources:** owners, trustworthiness, freshness, and effective times for HR, contractor, workload, tenant, resource, and security-hold attributes.
4. **Design policy families:** eligibility, assignment, runtime authorization, privileged, exception, review, and audit. Specify which policies run during JML vs. at APIs.
5. **Finalize decision semantics:** Permit/Deny, defaults, combining rules, missing/error handling, SoD precedence, and mandatory constraints.
6. **Choose enforcement points:** PAP/PDP/PIP/PEP, IdP/SSO, SCIM/API provisioning, PAM, and internal application checks.
7. **Test and simulate:** decision tables, negative tests, JML events, missing data, direct grants, multi-tenant cases, connector errors, and expired access.
8. **Publish with versioning:** owner approval, controlled rollout, diff monitoring, and rollback/entitlement-revocation plans.
9. **Operate continuously:** measure revocation latency, drift, SoD, exceptions, PEP health, policy reviews, and change controls.

**Minimum outputs:** policy inventory/catalog; attribute authority table; subject/action/resource/context matrix; combining/default rules; policy-to-enforcement-point mapping; decision test suite; owner/approval records; audit and unavailability response plans.

## 17. Common Pitfalls

- **Assuming having roles equals having a complete policy.** Roles alone do not address lifecycle state, tenants, timing, SoD, and security restrictions.
- **Defaulting to allow when no rule matches.** A sensitive action can be permitted simply because a developer forgot to add a policy.
- **Arbitrarily deciding which rule runs first.** When rules conflict, behavior can change depending on deployment order or statement order.
- **Using client-submitted attributes for authorization.** Users can alter tenant IDs or roles in payloads if the server does not verify them.
- **Checking authorization only in the UI.** APIs or direct access paths can still execute actions.
- **Ignoring claim and cache freshness.** Revoked roles remain valid inside old tokens/sessions.
- **Checking SoD only during role assignment.** Misses conflicts arising on specific transactions or from direct grants.
- **Omitting owners and versions on policies.** Impossible to tell who approved a rule or which version decided an event.
- **Conflating provisioning workflows with runtime checks.** Successful group assignment does not mean every resource is properly protected.
- **Marking Leaver successful upon sending requests.** Local permissions, tokens, privileges, and secondary accounts may persist.
- **Letting service accounts inherit the creator's permissions.** When the creator changes jobs, workload lifecycles become ambiguous.
- **Exceptions without expirations or audits.** Temporary access turns into long-term residual permissions.

## 18. Practical Exercise: Building a Policy Model for a Multi-Tenant Organization

An enterprise has employees, contractors, service accounts, and an expense management application. Finance employees can view reports; department heads can approve expenses within limits; contractors can access only assigned projects until contract end. The system has two tenants, VN and SG. A production admin role may only be elevated temporarily during an approved incident.

Design a policy model and answer:

1. For actions `report:read`, `expense:approve`, and `cloud:admin`, which subject, resource, environment, and source attributes are mandatory?
2. Write **three Permit policies** and **two Deny policies** with concrete scope, expiration, and conditions. When multiple policies apply, which outcome takes precedence?
3. Apply ABAC to prevent reading SG tenant data when a user only has a VN tenant assignment.
4. Define both **static SoD** (conflicting roles) and **dynamic SoD** (self-approving claims) in the expense workflow.
5. Outline the Joiner workflow for a contractor starting in seven days, Mover for an employee transferring from Finance to Engineering, and emergency Leaver for an administrator.
6. Design handling when the PIP fails to return contract status or when an IdP token carries stale role claims.
7. Specify PAP, PDP, PIP, PEP, target applications, provisioning points, and required audit data.
8. Propose at least eight tests, covering valid cases, wrong tenant, missing facts, SoD, expiration, and target revocation errors.

**Suggested output:** a policy table containing `policyId`, `subject`, `action`, `resourceScope`, `conditions`, `effect`, `owner`, `effectiveUntil`, and `enforcementPoint`; plus a decision table and a flow diagram of JML → provisioning → runtime authorization → reconciliation.

### Acceptance Criteria

A policy model clear enough for engineering implementation must demonstrate:

- Definitions and trusted sources for decision attributes.
- Permit, Deny, default conditions, and conflict/missing-data handling.
- Proper combination of role permissions with resource, tenant, time, and SoD limits.
- Enforcement points capable of blocking actual actions, including direct API access.
- JML events, effective timestamps, and target-readback revocation workflows.
- Appropriate dedicated policies, owners, and audits for privileges, service accounts, and break-glass.
- Versioning, testing, approval, and rollback plans for all policy changes.
- Logs and metrics capable of explaining decisions, detecting drift, and measuring residual access.

**The policy model creates a shared decision language for IAM:** identity sources supply facts, the role model describes responsibilities, account scope defines management boundaries, and policies decide when an action is permitted and what the system must enforce and verify. When these components align, the organization can govern access across Joiner–Mover–Leaver in an explainable and auditable way.
