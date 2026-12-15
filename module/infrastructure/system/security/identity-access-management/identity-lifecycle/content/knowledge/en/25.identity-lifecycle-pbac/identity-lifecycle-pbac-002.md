# What is a Policy in PBAC and the IAM Identity Lifecycle?

A **policy** is a structured set of rules specifying **under what conditions a subject is permitted or denied to perform an action on a resource**. In **Policy-Based Access Control (PBAC)**, policies are the central basis for authorization decisions: the system evaluates access requests against governed policies rather than scattering inconsistent permission checks across individual applications.

For example, a policy may state: “A Finance employee who has a valid employment relationship, is assigned invoice-approval rights, is not the invoice creator, and has authenticated at the appropriate assurance level may approve invoices within their assigned scope.” This differs from merely asking “is the user logged in?” or “are they in the Finance group?”.

In an **Identity and Access Management (IAM)** model following **Joiner–Mover–Leaver (JML)**, policies must ensure access is granted when justified, updated when responsibilities change, and revoked when relationships end. PBAC works alongside **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reconciliation** to prevent residual access.

## 1. What is a policy and how does it differ from related concepts?

| Concept | Meaning | Example |
| --- | --- | --- |
| **Policy** | Set of rules producing access decisions | Only the project manager may approve requests |
| **Rule** | A condition/decision statement inside a policy | If `subject.team == resource.team`, consider permitting read |
| **Role** | Set of permissions bound to responsibilities in RBAC | `invoice-approver` |
| **Permission** | Right to perform an action | `invoice.approve` |
| **Attribute** | Data describing subject, resource, or environment | `department`, `classification`, `deviceCompliant` |
| **Entitlement** | Permission assigned or effective in a target system | SaaS group, ERP role, ACL |
| **Decision** | Output of policy evaluation | Permit, Deny, or other engine-specific outcomes |
| **Enforcement** | The system actually blocking or allowing access | API rejecting an unqualified request |

**PBAC is a way of organizing and enforcing permissions via policies**, not necessarily a mathematical model wholly opposed to RBAC or ABAC. A PBAC policy can **use RBAC roles**, **ABAC attributes**, resource relationships, or contextual conditions. What matters is that **policies are explicit, centrally managed or uniformly governed, and evaluated and enforced in the right places**.

Not every product labeled “PBAC” shares a single syntax standard. You must verify the decision model, policy combining algorithms, and real-world integration capabilities.

## 2. What questions does a policy answer?

An access request needs at least four components:

- **Subject:** who is requesting, e.g., employee, partner, or workload.
- **Action:** which operation, e.g., `read`, `edit`, `approve`, `delete`, `export`.
- **Resource:** which target, e.g., invoice, ticket, document, or API.
- **Context:** which conditions apply, such as JML status, tenant, time, MFA assurance level, or device compliance.

The policy defines **allow or deny conditions** from this data. A well-designed policy also specifies **attribute sources**, trust levels, freshness, effective times, owners, and how to handle missing information.

Example:

```text
PERMIT approve_invoice IF
    subject.lifecycle_status == "active"
    AND "invoice-approver" IN subject.effective_roles
    AND subject.tenant_id == resource.tenant_id
    AND subject.identity_id != resource.created_by
    AND resource.amount <= subject.approval_limit
    AND context.authentication_assurance >= required_assurance
ELSE DENY
```

This is **pseudocode**, not the default syntax of every policy engine. Assurance ordering must be defined by contract; do not compare arbitrary `acr` strings. Identity, role, limit, and resource owner fields must come from **trusted sources**, not self-asserted client payloads.

## 3. Components in a PBAC architecture

| Component | Role | Deployment examples |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Intercept requests and apply decisions | Backend API, gateway, service endpoint |
| **PDP — Policy Decision Point** | Evaluate requests against policies and attributes | In-app policy engine or standalone service |
| **PIP — Policy Information Point** | Supply attributes for decisions | HRIS, role store, data catalog, risk/device service |
| **PAP — Policy Administration Point** | Manage, approve, version, and publish policies | Policy-as-code pipeline or admin console |

```mermaid
flowchart TD
    A[User or workload sends request] --> B[PEP verifies credentials]
    B --> C[Collect subject, action, resource, context]
    C --> D[PDP evaluates policy]
    PIP[PIP: role, JML, resource, environment] --> D
    PAP[PAP: approved policies] --> D
    D --> E{Decision}
    E -->|Permit| F[PEP controls and executes]
    E -->|Deny| G[Deny access]
    E -->|NotApplicable/Indeterminate| H[Handle safely per policy]
    F --> I[Audit and monitoring]
    G --> I
    H --> I
```

In small applications, these components can run inside one process. In large enterprises, the PDP or PIP may be independent services. **Separating logical responsibilities** matters more than the number of servers.

**The PDP makes decisions, but the PEP enforces them.** A policy stored in a central tool that APIs fail to call or fail to apply protects nothing.

## 4. Policy vs. Authentication and Federation

**Authentication (AuthN)** determines that a request comes from a verified subject at an appropriate level; **Authorization (AuthZ)** determines what the subject may do. An **IdP** can issue OIDC ID tokens or SAML assertions for SSO; the receiving application must check trust and establish a session.

A login session with successful MFA **does not automatically grant permissions**. PBAC policies must still verify:

1. Is the account/identity still eligible according to JML?
2. Does the subject hold valid roles/entitlements and approvals?
3. Does the resource belong to the assigned tenant, project, and scope?
4. Does the action require fresh MFA or other security conditions?
5. Are there any SoD, time, or exception constraints?

**An OIDC ID token is not an access token for calling APIs.** Resource servers must validate credentials issued for the right audience/scope and continue enforcing resource-level policies. SCIM provisioning is a mechanism for **creating/updating/disabling accounts and groups**, not a general PBAC protocol for checking individual requests.

## 5. Permit and Deny policies: more than just two outcomes

Many policy engines support outcomes richer than `true/false`. Following XACML concepts, for instance, a decision may be:

| Outcome | Meaning | Safe handling |
| --- | --- | --- |
| **Permit** | Policy permits under evaluated conditions | PEP must still enforce associated constraints |
| **Deny** | Policy forbids | PEP blocks the request |
| **NotApplicable** | No policy matches the request | Typically deny unless valid covering rules exist |
| **Indeterminate** | Cannot determine due to error/missing info | Never automatically convert to Permit |

Outcome names vary by product. **Fail closed** means disallowing sensitive operations when required conditions cannot be verified, unless a pre-designed, pre-approved fallback process exists.

For example, the PIP fails to return `lifecycle_status`. Do not assume the user is still active and allow access. Assess risk, handle errors, alert, and apply appropriate operational procedures.

## 6. Policy combining: when multiple rules conflict

A request may match multiple policies:

- Policy A allows `finance-reader` to read reports.
- Policy B forbids all access for Leaver accounts.
- Policy C allows data export only from compliant devices.
- Policy D temporarily restricts the system during an incident.

Simply picking the first matching policy can produce wrong results. You must define **decision-combining rules** such as deny-overrides, permit-overrides, first-applicable, or engine-specific mechanisms, and test edge cases.

| Scenario | Allowing policy | Denying policy | Target outcome |
| --- | --- | --- | --- |
| Active employee with read rights | Yes | No | Permit |
| Leaver still holding old role | Yes via residual role | Yes via lifecycle | Deny |
| User has role but wrong tenant | Yes via role | Yes via tenant | Deny |
| Approved JIT access that expired | Yes via old approval | Yes via expiry | Deny |
| PDP missing required attribute | Undetermined | Undetermined | Must not auto-Permit |

**There is no “universally right” combining algorithm for every business case**; the organization must pick a clear contract, especially for high-risk negative rules like Leaver, cross-tenant, or SoD.

## 7. Policies with RBAC, ABAC, and ReBAC

PBAC can express multiple styles of logic:

**Role-based — RBAC:** if the user has `ticket-reader`, permit reading tickets subject to other conditions. Roles help govern permissions by job duty.

**Attribute-based — ABAC:** permit only if `subject.tenant == resource.tenant`, data has an eligible classification, and the environment satisfies policy.

**Relationship-based — ReBAC:** permit only if the user is a member of the project owning the resource or was shared with by the owner through a governed relationship mechanism.

```text
PERMIT read_document IF
    subject.lifecycle_status == "active"
    AND (
        "document-auditor" IN subject.roles
        OR subject.identity_id IN resource.authorized_project_members
    )
    AND subject.tenant_id == resource.tenant_id
    AND resource.classification IN subject.allowed_classifications
ELSE DENY
```

Do not assume the `document-auditor` role alone bypasses **tenant isolation**, since the remaining conditions must still hold. Policies must also be tested against requests altering `resourceId` in URLs to prevent **Broken Object Level Authorization (BOLA/IDOR)**.

## 8. Policy lifecycle: policies have a lifecycle too

Identities are not the only things with a lifecycle. Policies themselves need:

1. **Draft:** describe goal, owner, resource scope, and business requirements.
2. **Review:** evaluate least privilege, SoD constraints, data impact, and exceptions.
3. **Approve:** authorized approval; separate author and approver where appropriate.
4. **Test:** run unit tests, negative tests, resource simulations, and impact analysis.
5. **Publish/Deploy:** roll out controlled policy versions.
6. **Observe:** log decisions, errors, latency, and anomalies.
7. **Revise:** adjust due to regulatory, business, role, or data changes.
8. **Retire:** deactivate obsolete policies and remove unused exceptions.

**Policy-as-code** is one way to implement this: storing versioned policies with automated checks, peer review, and pipeline deployment. Not every organization has to use the same policy language; tool choice depends on infrastructure and governance needs.

## 9. Source of truth and attribute trustworthiness

A sound policy can still produce wrong decisions if inputs are inaccurate. **Authoritative sources** must be designated:

| Attribute | Potential authoritative source | Risk |
| --- | --- | --- |
| `lifecycle_status` | HRIS/relationship system via IAM | Leaver still treated as active |
| `department` / `manager` | HRIS or organizational authority | Mover retains old permissions |
| `effective_roles` | IAM/IGA and target entitlements | Role computed but not applied |
| `resource.owner` | Business application/data owner | BOLA or improper sharing |
| `tenant_id` | Tenant system and identity correlation | Cross-tenant access |
| `device_compliance` | Trusted MDM/attestation | Client self-asserts device compliant |
| `session_assurance` | IdP/session service per contract | Stale MFA treated as fresh |
| `contract_expiry` | Contract/sponsor system | Partner keeps access post-contract |

Information must be **bound to the right subject/resource**, sufficiently fresh, versioned or TTL-bounded, and protected against client tampering. If a policy relies on unavailable data, a safe error-handling strategy must be in place.

## 10. Applying policy in Joiner

**Joiner** establishes a relationship eligible for initial accounts and permissions:

- HR or the workforce source confirms identity and effective date.
- IAM computes the **desired state** based on position, department, and specific conditions.
- Policy determines which roles can be granted automatically and which require approval.
- SCIM/connectors provision accounts, groups, or entitlements in applications.
- IdP/SSO/MFA enforces authentication when permissions take effect.
- PEP/PDP evaluates runtime conditions, including the start date.
- Reconciliation reads back actual permissions in applications to detect under- or over-provisioning.

For example, Minh joins the Support team. Policy allows `support-reader` starting on day one, while prohibiting `customer-export-admin` without approval. Having the account created a week early **does not permit** bypassing the effective start date.

**Provisioning policy and runtime policy must be consistent**, though they are not the same operation: IAM may provision target roles while APIs must still govern access based on current roles and resource conditions.

## 11. Applying policy in Mover

**Mover** is when permissions must be recomputed for the new assignment rather than simply accumulating roles.

| Before Mover | After Mover per policy | What must be revoked |
| --- | --- | --- |
| Finance and `invoice-approver` | Analytics and `report-reader` | Invoice approval permissions |
| Project A | Project B | Project A ACLs/roles and scope |
| Regular operator | Operator with approved JIT admin | Avoid creating permanent admin rights |
| Internal data access | New restricted data access | Outdated ABAC conditions |

When Hà moves from Finance to Analytics, a new policy may grant the `analytics-reader` role. However, if the ERP still holds the old role from direct assignment, the ERP's PEP must deny the operation under the new policy where enforceable. IAM must simultaneously **deprovision the old role in the ERP** and verify via readback.

**Never update only IdP claims or AD groups and assume access has completely changed.** Permissions may be stored directly inside applications, ACLs, caches, or older tokens.

## 12. Applying policy in Leaver

When a user or partner ends their relationship, policy must provide a strong basis to **block all no-longer-valid actions**:

```text
DENY access IF
    subject.lifecycle_status != "active"
    OR subject.contract_expired == true
    OR subject.account_disabled == true
```

The pseudocode simplifies the logic; real systems must account for special cases, authoritative sources, and technical account policies. **Never let a Permit policy from a stale role override a Leaver Deny** due to an improper combining algorithm.

Steps to coordinate:

1. Disable the account at the IdP/directory and block new logins.
2. Deprovision users/groups/roles via SCIM/connectors or APIs.
3. Revoke sessions/refresh tokens and manage unexpired access tokens according to platform capabilities.
4. Remove direct ACLs and application permissions; inspect independent login paths.
5. Read back account state and run negative authorization checks.
6. Record audit logs, alert on discrepancies, and close the workflow only with proper evidence.

**Disabling at the IdP does not automatically revoke every RP session**, and SCIM is not a session-termination protocol. API policies must therefore evaluate how to prevent residual access while old tokens/sessions remain unexpired.

## 13. Policies for partners and service accounts

### Partner identity

Someone from a partner company may authenticate via the partner's IdP yet **has no default permissions** in the provider's systems. Policies should verify **partner ID, sponsor, tenant, contract, project, and expiration**. When the contract ends, the provider must proactively revoke B2B access even if the partner's IdP continues authenticating that user.

Example:

```text
PERMIT read_partner_order IF
    subject.partner_id == resource.partner_id
    AND resource.contract_id IN subject.active_contracts
    AND subject.lifecycle_status == "active"
    AND "partner-order-reader" IN subject.roles
ELSE DENY
```

### Service/workload identity

Workloads have technical identities and should not run long-term using an engineer's personal tokens. Policies can restrict **service ID, staging/production environment, namespace, audience, API scope, and owner**.

When an engineer managing a workload leaves, policy must revoke personal permissions and transfer workload ownership. **Do not blindly delete a running service account** without checking dependencies, credentials, and operational commitments.

## 14. Privileged, SoD, and JIT policies

**Separation of Duties (SoD)** is a constraint preventing one person from both creating and approving a sensitive transaction. Policies can be built at role level or transaction level:

- **Static SoD:** do not assign conflicting roles simultaneously.
- **Dynamic SoD:** do not activate conflicting roles concurrently in the same context per policy.
- **Transaction-level SoD:** prohibit a subject from approving an object they created themselves.

**Just-in-Time (JIT) access** enables privileged rights for a finite window. Policies must verify eligibility, approval, scope, step-up MFA if needed, expiry, and audit.

For example, an engineer is approved for `production-operator` for 30 minutes to handle an incident. Once expired, the role must no longer take effect at the API, and related sessions/tokens must be handled by design. **Merely disabling an admin button in the UI is insufficient.**

## 15. Least privilege and preventing privilege escalation

Key principles:

1. **Least privilege:** allow only what is strictly necessary.
2. **Deny by default:** if no valid allow rule applies, deny.
3. **Fail closed:** policy/attribute errors never elevate permissions.
4. **Separation of duties:** segregate conflicting functions.
5. **Complete mediation:** verify every significant action at the backend/resource.
6. **Tenant isolation:** policies must restrict access to the proper tenant/resource.
7. **Time-bounded exception:** exceptions require an owner, expiration, and audit.
8. **Policy versioning:** significant changes carry history and review.

For instance, a `GET /invoices/{id}` endpoint checks that the user has the `invoice-reader` role and then returns any invoice by ID. This check is **insufficient** because it does not bind permissions per object. Policy must evaluate tenant, owner, or data scope; otherwise, **BOLA/IDOR** may occur.

Never grant higher privileges simply because a client sends `role=admin` or `deviceCompliant=true` in JSON or headers. Attributes must be verified from trusted sources.

## 16. Performance, caching, and decision freshness

PBAC may require querying multiple PIPs and complex policies. Deployments must balance latency and freshness:

| Mechanism | Benefit | Risk |
| --- | --- | --- |
| Decision caching | Reduces PDP calls | Reusing stale Permits after Mover/Leaver |
| Attribute caching | Reduces PIP load | Fails to reflect new roles/statuses |
| Precomputed entitlements | Simplifies runtime requests | Synchronization lag and excess access |
| Token claims | Convenient transport | Self-contained JWTs can be stale until expiry |
| Event-driven invalidation | Fast updates on JML events | Events can be dropped, delayed, or duplicated |

Caches must use **TTLs, versions, subject/action/resource scoping**, and appropriate refresh/revocation mechanisms. For Leaver or privileged access, policy may require checking current status at access time rather than trusting stale claims outright.

A Permit decision for `read` must never be reused for `delete`; a decision in tenant A must never be reused for tenant B. **Cache keys** must include all attributes affecting the decision.

## 17. Policy testing and safe rollout

Before releasing a new policy, test both expected outcomes and attack scenarios:

| Scenario | Desired outcome |
| --- | --- |
| Active user with role and right tenant | Permit if other conditions pass |
| Active user but wrong tenant | Deny |
| User missing role | Deny |
| Leaver still holding old role | Deny |
| Mover who lost Finance rights | Cannot approve invoices |
| Expired JIT role | Deny privileged operation |
| Missing mandatory PIP data | Must not auto-Permit |
| Invalid credential/token | Deny before policy evaluation |
| Staging service account calling production | Deny based on environment and scope |
| Request targeting someone else's object | Deny if lacking authorization grounds |
| Two conflicting policies | Apply exact combining algorithm |

**Shadow evaluation** or parallel evaluation can compare decisions before activation, but shadow outputs must never grant real production permissions. Rollouts should use versioning, canaries, monitoring of abnormal Deny/Permit rates, and controlled rollback plans.

Policy rollbacks must also preserve core security constraints: never roll back to a policy that lets Leavers or cross-tenant calls pass just to reduce user errors.

## 18. Policy auditing and governance

Events to record include:

- Who created/modified/approved the policy and why.
- Policy version and application scope.
- Data source conditions and freshness levels.
- Subject/action/resource evaluated within privacy boundaries.
- Decision, correlation ID, timestamp, and PDP/PIP errors.
- Exceptions, effective expiry, and accountable owner.
- Provisioning/deprovisioning actions and reconciliation results.

**Do not log access tokens, refresh tokens, passwords, cookies, private keys, or unnecessary personal data.** Audit logs are only valuable when integrity-protected, access-restricted, and retained appropriately.

Useful operational metrics include the percentage of APIs with PEPs, unowned policies, overdue exceptions, PDP latency, Indeterminate rate, SoD violations, residual permissions after Mover, and **Leaver time to deny** — the time from a termination event until resources actually deny access.

## 19. Self-check scenarios

**Scenario A:** A user logs in with strong MFA but lacks an invoice-approval role. Should policy allow approval? **No.** MFA does not grant entitlements on its own.

**Scenario B:** One policy permits Finance to read reports; another denies all Leavers. A departing user still has the Finance role. Appropriate outcome? **Deny.** Proper combining is needed so lifecycle constraints win.

**Scenario C:** An API does not know a resource's tenant yet still returns Permit if the user has a read role. Is this safe? **No.** Missing mandatory conditions must be handled safely.

**Scenario D:** Policy was updated centrally, but the API does not call the PDP and continues using old conditions. Is PBAC enforced? **Not yet.** A PEP must apply the real policy.

**Scenario E:** An employee completed a Mover transition; the old ERP role remains even though the IdP group was removed. Can we conclude access is revoked? **No.** Reconciliation and deprovisioning in the ERP are required.

**Scenario F:** A workload only needs to read reports yet holds `production-admin` rights. Remediation? **Reduce to least privilege**, inspect environment, owner, scope, and credential lifecycle.

## Key takeaways

**A policy in PBAC** is a set of rules defining **who may do what, on which resource, under what conditions**; a policy only works when **evaluated and enforced** by real systems. Safe design requires **PAP/PDP/PIP/PEP, trusted attribute sources, explicit combining, least privilege, deny by default, testing, versioning, and auditing**. In **IAM Joiner–Mover–Leaver**, coordinate **IdP/SSO, SCIM/connectors, RBAC/ABAC, and service identity governance** so policies reflect legitimate permissions and help **revoke residual access** when roles or relationships change.
