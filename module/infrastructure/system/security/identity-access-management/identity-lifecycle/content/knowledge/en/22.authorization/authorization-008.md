# Permit and Deny in IAM Identity Lifecycle Authorization

> **Chapter: Authorization.** When a subject requests to read, create, edit, or delete a resource, the system must decide **Permit** or **Deny** based on active policies. In **Identity and Access Management (IAM)**, this decision shifts as a person joins (**Joiner**), changes roles (**Mover**), or leaves the organization (**Leaver**). Data from HR, IdP/SSO, SCIM, RBAC/ABAC, and application state must be combined to limit excess privileges; **a successful login does not automatically grant permission to perform every action**.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning and scope of **Permit**, **Deny**, **NotApplicable**, and **Indeterminate**; distinguish explicit denial from lacking an allowing policy.
2. Apply **default deny / deny by default**, **least privilege**, and per-resource permission checks rather than UI-only checks.
3. Describe the roles of **PEP, PDP, PAP, and PIP** and how requests, attributes, policies, and decisions flow through an authorization system.
4. Design and evaluate Permit/Deny rules using **RBAC, ABAC**, tenant, action, resource, context, expiration, and privileged policies.
5. Understand conflict-resolution strategies such as **deny-overrides**, **permit-overrides**, and **first-applicable**, and why algorithms must be chosen intentionally.
6. Connect access decisions to **Joiner–Mover–Leaver**, IdP/SSO, SCIM, sessions/tokens, service accounts, and revoking residual access.
7. Build positive/negative tests, audits, reconciliation, and handling when attributes are missing or authorization services fail.

## 1. What Questions Do Permit and Deny Answer?

**Authentication** checks that the interacting subject provided valid proof of identity. **Authorization** checks whether that subject **is permitted to perform a specific action on a specific resource in the current context**.

Example: Lan logged in via SSO with MFA. Lan wants to view tenant B's revenue report. Authentication indicates it is Lan's account; however, permission to read the report still depends on role, tenant, employment status, approved scope, and session assurance level.

An authorization request typically carries four data groups:

| Component | Example | Questions to Verify |
| --- | --- | --- |
| **Subject** | Identity ID-LAN-104, account user-782. | Who is requesting? Is the identity trusted and active? |
| **Action** | report.read, invoice.approve, user.disable. | Which exact operation? |
| **Resource** | report-27 in tenant-b, invoice-91. | Which object, in which scope/ownership? |
| **Context** | Timestamp, MFA assurance, device posture, request tenant, contract. | Which conditions are currently active? |

**Permit** means the policy engine allows the evaluated action, subject to accompanying conditions and obligations if any. **Deny** means the action is not allowed in the evaluated context. These are **decision outcomes**; whether the request is actually blocked still depends on the **enforcement** component.

### Intuitive Examples

| Request | Related Rule | Outcome |
| --- | --- | --- |
| Lan reads a tenant-b report, has FinanceReader and ACTIVE status. | Has role, matching tenant, sufficient MFA. | **Permit**. |
| Lan reads a tenant-a report while belonging to tenant-b. | Mandatory tenant isolation. | **Deny**. |
| Minh tries to approve an invoice created by Minh. | Separation of Duties (SoD) prohibits self-approval. | **Deny**. |
| A TERMINATED user calls an API using an old access token. | Leaver status retains no business permissions. | **Deny** if enforcement checks current state. |
| A request asks to delete data when no policy permits it. | No access granted outside policy by default. | **Deny** at enforcement step. |

**Note:** In many policy languages, "no rule applies" and "a Deny rule applies" are **distinct evaluation states**, even though the application should deny both under a default-deny policy.

## 2. Explicit Deny, Default Deny, and Indeterminate States

A secure authorization system separates **policy decisions** from **enforcement-gate outcomes**.

### Common Policy Outcomes

| Evaluation Outcome | Meaning | Safe Behavior at Enforcement Point |
| --- | --- | --- |
| **Permit** | Applicable policy exists and allow conditions are met. | Permit only if execution conditions, obligations, and data remain valid. |
| **Deny** | Applicable policy requires denial. | Block action; record appropriate reason. |
| **NotApplicable** | No rule within the evaluated scope applies. | Usually converted to **disallow** by default deny. |
| **Indeterminate** | Cannot determine a valid result due to error, missing/untrusted data, or policy evaluation failure. | **Never treat as Permit**; return error or deny per risk policy and monitor. |

The terms **NotApplicable/Indeterminate** are familiar in policy models like XACML; not every authorization library exposes all four states. A simple system may return a boolean, yet **internally it should still distinguish** missing permission, explicit denial, and system errors for auditing, debugging, and operations.

### Explicit Deny vs. Implicit/Default Deny

- **Explicit deny:** a policy asserts a scenario is forbidden. Example: every User with `TERMINATED` status is denied business operations.
- **Implicit/default deny:** if no valid **Permit** condition matches, the system grants no access. Example: role `MarketingReader` has no declared `payroll.export` right, so the operation is denied.
- **Indeterminate:** policy needs `tenantId` yet the PIP cannot return a trusted value. That is **insufficient information**, not proof policy permits access.

Example:

~~~text
Policy A: PERMIT invoice.read if subject.role = FINANCE_VIEWER
Policy B: DENY invoice.read if subject.lifecycleState = TERMINATED

User: role = FINANCE_VIEWER, lifecycleState = TERMINATED

If the system uses "deny-overrides" combining:
    final decision = DENY
~~~

**Do not assert "explicit deny always wins" in every product.** Precedence and combining algorithms depend on system design; the example above holds only when policy combining is configured accordingly. Some authorization platforms define specific semantics (such as explicit deny priority), yet never copy that assumption blindly to another app.

## 3. Default Deny and Least Privilege Principles

**Default deny (deny by default)** means **granting no permission without a valid basis for allowance**. This prevents a new endpoint, new API, or unconfigured role from accidentally opening access to all users.

Example API:

~~~text
GET    /invoices/{invoiceId}           -> invoice.read
POST   /invoices                       -> invoice.create
POST   /invoices/{invoiceId}/approve   -> invoice.approve
DELETE /invoices/{invoiceId}           -> invoice.delete
~~~

Lan receiving Permit for **invoice.read** does not automatically Permit **invoice.approve**, even though both operate on the same resource or share a UI page.

### Least Privilege in Permit Conditions

A Permit decision should narrow access at minimum to:

1. **Exact subject:** valid identity and confident account mapping.
2. **Exact action:** only the operation needed for the job.
3. **Exact resource and tenant:** no reading/editing out-of-scope resources.
4. **Exact conditions:** ACTIVE status, timing, authentication assurance, device requirements, or risk level.
5. **Exact validity period:** once project rights, contracts, or JIT privileges expire, Permit conditions no longer hold.
6. **Valid approval source:** roles or exceptions must be approved by an appropriate owner.

Avoid designing "if logged in, allow by default except a few blocked APIs." That easily leaves new endpoints and non-UI API paths unprotected.

### Fail Closed Without Conflating All Errors

If the PDP cannot evaluate a sensitive action, **never convert the error into Permit**. The application response might be **403 Forbidden**, **503 Service Unavailable**, or an appropriate contextual error: returning 403 for definite lack of permission differs from returning 503 when the permission-checking service is temporarily down.

In terms of **execution behavior**, neither allows the sensitive operation. In terms of **operations**, preserve error distinction so operators do not mistake an outage for a lack of legitimate user rights or silently bypass controls.

## 4. The PEP, PDP, PAP, and PIP Architecture

In a common authorization architecture:

| Component | Full Name | Responsibility |
| --- | --- | --- |
| **PEP** | Policy Enforcement Point | Blocks or allows requests per decision; placed at API gateway, service, or resource boundary. |
| **PDP** | Policy Decision Point | Evaluates policies against subject, action, resource, and context; returns decisions. |
| **PAP** | Policy Administration Point | Manages policies, versions, approvals, and change deployment. |
| **PIP** | Policy Information Point | Supplies attributes/context to the PDP, such as JML status, groups, resource owner, tenant. |

~~~mermaid
sequenceDiagram
    actor User as User / API Client
    participant PEP as API PEP
    participant PDP as Policy Decision Point
    participant PIP as Policy Information Point
    participant PAP as Policy Administration Point
    participant DB as Resource Store
    PAP-->>PDP: Approved/versioned policies
    User->>PEP: Execute action on resource
    PEP->>PDP: subject, action, resource, context
    PDP->>PIP: Request attributes to check
    PIP-->>PDP: JML, role, tenant, ownership, assurance
    PDP-->>PEP: Permit / Deny / NotApplicable / Indeterminate
    alt Permit and extra conditions satisfied
        PEP->>DB: Execute scoped operation
        DB-->>PEP: Result
        PEP-->>User: Success response
    else Deny, not applicable, or unable to evaluate
        PEP-->>User: Do not execute operation
    end
~~~

This diagram is a **conceptual architecture** and does not mandate four separate microservices. The PDP may live inside the application; the PIP may be a trusted IAM cache/source. What matters is that **permissions are checked and enforced right where actions happen**, regardless of whether menu items are shown.

### Example of Failing to Enforce Decisions

The frontend hides the "Delete invoice" button when the User lacks permission. Yet the DELETE API accepts direct requests and runs them because the backend never queries the PDP or checks permissions on the resource.

This is a **missing PEP or incomplete PEP coverage** flaw. Hiding UI buttons helps UX, **not server-side authorization**.

## 5. RBAC, ABAC, and Conditions Producing Permit

### RBAC: Role-Based Permissions

**Role-Based Access Control (RBAC)** associates roles with permission sets. Users receive roles based on job duties, groups, or approvals.

Example:

| Role | report.read | invoice.create | invoice.approve | identity.disable |
| --- | :---: | :---: | :---: | :---: |
| **FinanceViewer** | Permit | Default deny | Default deny | Default deny |
| **FinanceCreator** | Permit | Permit | Default deny | Default deny |
| **FinanceApprover** | Permit | Default deny | Permit when eligible | Default deny |
| **IdentityOperator** | Per specific process | Per specific process | Per specific process | Permit within approved scope |

This table is a design illustration, not any product's built-in table. In practice, one User can hold multiple roles, inherited roles, or directly assigned app roles; evaluate **effective roles**, not merely one primary HR role field.

### ABAC: Attribute- and Context-Based Permissions

**Attribute-Based Access Control (ABAC)** evaluates attributes of subject, resource, action, and environment.

Example report-reading policy:

~~~text
PERMIT report.read WHEN
    subject.lifecycleState == ACTIVE
    AND subject.department == FINANCE
    AND "FinanceViewer" in subject.effectiveRoles
    AND subject.tenantId == report.tenantId
    AND report.classification <= subject.approvedClassification
    AND session.assurance >= report.minimumAssurance

ELSE NO_PERMIT
~~~

Here **NO_PERMIT** is **converted by the PEP into denial under default deny**. If the system has explicit Deny rules as well, the combining algorithm must evaluate them.

### Relationship- and Ownership-Dependent Permissions

Some applications check relationships between subject and resource—for example, staff editing only assigned tickets or managers approving only direct reports. This can be modeled using ABAC, explicit relationships (ReBAC), or app rules.

Example:

~~~text
PERMIT ticket.update WHEN
    subject.lifecycleState == ACTIVE
    AND ticket.tenantId == subject.tenantId
    AND ticket.assigneeIdentityId == subject.identityId
    AND subject.hasPermission("ticket.update")
~~~

If `ticket.assigneeIdentityId` changes while the request runs, the system should consider **rechecking at execution or transaction time** to avoid checking permissions against one state and writing against another (**TOCTOU — time-of-check to time-of-use**).

## 6. Explicit Deny to Guard Mandatory Boundaries

An organization can define Deny rules independent of roles. These rules guard limits that Permit policies must never bypass.

| Deny Rule | Scenario | Reason |
| --- | --- | --- |
| **Lifecycle deny** | TERMINATED or SUSPENDED user cannot run operations in suspended scope. | Prevent residual access after Leaver/suspension. |
| **Tenant isolation** | Tenant-a subject accesses tenant-b resource without valid relationship. | Prevent cross-tenant access. |
| **SoD** | Invoice creator tries to self-approve that invoice. | Reduce fraud and conflicting duties. |
| **Expired grant** | Membership or project privilege expired. | Prevent temporary access from becoming permanent. |
| **Assurance requirement** | Session lacks MFA/phishing-resistant assurance for privileged action. | Avoid running sensitive actions in weak sessions. |
| **Policy restriction** | Delete action on data under retention hold. | Protect data and compliance mandates. |
| **Resource-state restriction** | Invoice already closed or resource transaction-locked. | Prevent operations outside valid business states. |

Define these rules with **clear source scope and precedence**. Do not add an overly broad Deny policy hoping a specific Permit rule will automatically "reopen" it if the combiner uses deny-overrides.

### SoD Example: Invoice Approval

~~~text
PERMIT invoice.approve WHEN
    subject.role == FinanceApprover
    AND subject.tenantId == invoice.tenantId
    AND invoice.amount <= subject.approvalLimit
    AND session.assurance >= REQUIRED_LEVEL

DENY invoice.approve WHEN
    invoice.createdByIdentityId == subject.identityId

DENY invoice.approve WHEN
    invoice.status != PENDING_APPROVAL
~~~

Using **deny-overrides** on this rule set ensures someone with `FinanceApprover` still cannot approve an invoice they created. If a system uses a different strategy, prove the combining logic still enforces SoD.

## 7. Combining Multiple Policies: Deny-Overrides and Other Strategies

In large systems, one request can match multiple policies simultaneously: Finance team role, tenant policy, project policy, privilege policy, and Leaver policy. If one rule yields Permit while another yields Deny, the system needs a **combining algorithm**.

### Common Strategies

| Strategy | Core Meaning | Risks to Control |
| --- | --- | --- |
| **Deny-overrides** | When a Deny rule applies, it takes precedence over Permit per engine semantics. | Overly broad Denies can block valid Users; errors/Indeterminate need exact handling. |
| **Permit-overrides** | A Permit can take precedence over Deny within algorithm bounds. | Can bypass restrictive rules if misused on mandatory security policies. |
| **First-applicable** | The first matching rule in defined order decides the result. | Reordering rules changes permissions unexpectedly. |
| **Only-one-applicable** | Accepts only when exactly one rule applies per model rules. | Multiple matching rules create conflicts needing resolution. |
| **Layered precedence** | Separate mandatory hard guards from downstream granting policies. | Requires governing order, scope, and non-bypass tests. |

**Standards note:** XACML defines detailed semantics for **Indeterminate** and policy combining, not merely `if deny then false` in every case. The table above conveys intuition, not the full XACML evaluation specification.

### Conflict Example

~~~text
Subject: Lan
Context:
  lifecycle = TERMINATED
  role = FinanceApprover
  tenant = tenant-b

Policy 1 (RBAC): Permit invoice.approve when holding FinanceApprover
Policy 2 (JML): Deny all finance operations after Leaver

Expected per organizational policy:
  Deny must win

Design requirement:
  Apply hard lifecycle guard or matching combining algorithm
~~~

Without explicit precedence, an app might accidentally Permit by checking RBAC first and skipping Leaver. **Lifecycle state is a substantive access condition**, not merely a label shown in the IAM admin UI.

### Never Let Stale Cached Permits Override Fresh Denies

A PDP Permit at 08:00 does not prove the action at 10:00 should Permit. If HR fires Leaver or Mover at 09:00, policies and attributes at 10:00 may have changed. Set **decision cache validity bounds**, event-driven invalidation, and fresh checks for sensitive resources.

## 8. Designing an Authorization Decision End-to-End

To decide accurately, systems must normalize inputs and know authoritative sources.

### Seven-Step Flow

1. **Resolve subject:** verify authentication context, issuer/sub/tenant, or workload identity; link to trusted IAM identity.
2. **Normalize action:** translate endpoint/HTTP method into a business action like `invoice.approve`; avoid collapsing all POSTs into one permission.
3. **Resolve real resource:** fetch the object from a server-side source and verify owner/tenant/classification; never trust unverified client-claimed tenant.
4. **Fetch current attributes:** lifecycle state from authorized IAM/HR sources, roles/approvals, ABAC, time-bound grants, authentication assurance.
5. **Evaluate and combine policies:** assess matching rules, handle Permit/Deny/NotApplicable/Indeterminate per approved algorithm.
6. **Enforce at PEP:** act only if Permit passes conditions; fulfill obligations, limit output/data, and maintain transactional consistency.
7. **Audit and reconcile:** log decision, policy version, reasons, data sources, execution status, and drift signals needing action.

~~~mermaid
flowchart TD
    A["Request: subject, action, resource"] --> B["Authenticate / resolve trusted subject"]
    B --> C{"Identity and tenant<br/>trusted?"}
    C -->|No| D["DENY / REVIEW"]
    C -->|Yes| E["Load resource and attributes:<br/>lifecycle, roles, policy"]
    E --> F{"Attributes complete<br/>and fresh?"}
    F -->|No| G["INDETERMINATE<br/>no access granted"]
    F -->|Yes| H["PDP: evaluate + combine policies"]
    H --> I{"Outcome?"}
    I -->|Permit| J["PEP: verify obligations<br/>and transaction scope"]
    I -->|Deny| K["DENY"]
    I -->|NotApplicable| L["DEFAULT DENY"]
    I -->|Indeterminate| G
    J --> M{"Execution requirements met?"}
    M -->|Yes| N["Execute exact action/resource<br/>and audit"]
    M -->|No| K
~~~

### Internal Request JSON

Illustrative example (**not a standard schema for OAuth/OIDC, XACML, or Open Policy Agent**):

~~~json
{
  "subject": {
    "identityId": "ID-LAN-104",
    "issuer": "https://id.example.org",
    "tenantId": "tenant-b",
    "lifecycleState": "ACTIVE",
    "roles": ["FinanceApprover"]
  },
  "action": "invoice.approve",
  "resource": {
    "invoiceId": "INV-91",
    "tenantId": "tenant-b",
    "createdByIdentityId": "ID-MINH-202",
    "status": "PENDING_APPROVAL",
    "amount": 5000000
  },
  "context": {
    "authenticationAssurance": "APPROVED_STRONG_METHOD",
    "requestedAt": "2026-12-01T09:20:00+07:00"
  }
}
~~~

Example decision response:

~~~json
{
  "decision": "Permit",
  "policyVersion": "finance-access-v9",
  "obligations": [
    "WRITE_APPROVAL_AUDIT"
  ],
  "decisionId": "dec-778",
  "evaluatedAt": "2026-12-01T09:20:01+07:00"
}
~~~

An **obligation** is an additional condition/action the enforcement component must fulfill per policy design, such as mandatory audit logging or restricting returned fields. If a mandatory obligation cannot be fulfilled, **never ignore it and proceed with Permit**.

## 9. Pseudocode for Permit/Deny and Default Deny

An API logic example separating evaluation decision from execution:

~~~text
handleRequest(request):
    authn = validateTrustedAuthentication(request)
    if not authn.valid:
        return UNAUTHENTICATED

    subject = resolveIdentity(authn.issuer, authn.subject, authn.tenant)
    resource = loadResourceFromTrustedStore(request.resourceId)
    if subject.unresolved or resource.unresolved:
        audit("identity_or_resource_unresolved")
        return DENY

    attributes = loadAuthoritativeAttributes(
        subject,
        resource,
        sourceVersionAndFreshnessRequiredByRisk
    )
    if attributes.incomplete or attributes.staleBeyondPolicy:
        audit("authorization_indeterminate")
        return NO_ACCESS_UNTIL_RESOLVED

    if attributes.lifecycleStatus disallows request.action:
        return DENY
    if not tenantRelationshipAllowed(subject, resource):
        return DENY

    decision = evaluateApprovedPolicies(
        subject,
        request.action,
        resource,
        attributes,
        combiningAlgorithm = DENY_OVERRIDES
    )

    if decision != PERMIT:
        audit("authorization_denied", decision.reasonCode)
        return DENY

    if not obligationsSatisfied(decision.obligations):
        return DENY

    return executeAtomicallyWithScopeChecks(
        subject,
        request.action,
        resource
    )
~~~

This is **educational pseudocode**, omitting full XACML semantics, policy source verification, distributed cache management, retries, concurrent resource handling, and API contracts. Its core value lies in **default deny**, lifecycle checks, distrusting client data, and enforcing permissions close to resources.

### Things Not to Confuse

- Returning **401** asks for valid authentication; **403** means the subject was identified yet disallowed. Not every case should expose full permission rationale.
- An HTTP **200** from a token/introspection endpoint or a SCIM **PATCH 200/204** does not prove a business request should Permit.
- A client may carry a role in a token whose role attribute is **stale** after Mover.
- Never use freely submitted `subject.role` in client JSON as an authorization input.
- Distinguish **read-only**, **write**, **approve**, **delete**, **export**, and **administrative operations** even inside the same app.

## 10. Permit and Deny Across Joiner–Mover–Leaver

The identity lifecycle determines **when a subject remains eligible to exercise permissions**. Every JML event must update desired state and influence authorization decisions.

### Joiner: Ineligible Means No Business Permit

Before the start date, IAM may create the IdP User and app accounts via SCIM (**pre-provisioning**). However, account existence does not mean enterprise data may be read.

Example:

~~~text
DENY business-api.* WHEN
    subject.lifecycleState == PENDING_ACTIVATION

PERMIT onboarding.enrollAuthenticator WHEN
    subject.lifecycleState == PENDING_ACTIVATION
    AND onboardingIdentityBindingVerified
    AND currentTime within approvedOnboardingWindow
~~~

When using such policies, define **combining behavior** so onboarding Permits are not blocked by an overly broad Deny while business permissions stay closed outside onboarding scope. You can separate the onboarding **policy domain/endpoint** from business apps, or use hard guards with tightly scoped exceptions.

Once Joiner reaches effective date, proofing, MFA, and baseline rights are established, APIs must still check exact role, tenant, and resource rather than permitting all ACTIVE users.

### Mover: Old Permissions Must Be Denied, New Ones Approved

**Scenario:** Lan transfers from Support to Finance at 09:00.

| Time | Valid Role per IAM | Request | Expected |
| --- | --- | --- | --- |
| 08:50 before Mover | SupportAgent | ticket.update within support scope | Permit if eligible. |
| 09:10 after Mover | FinanceViewer | ticket.update via old SupportAgent role | **Deny**, even if session keeps old claims. |
| 09:10 after Mover | FinanceViewer | report.read tenant-b | Permit if role and policy active. |
| 09:10 after Mover | Not yet approved FinanceApprover | invoice.approve | **Deny**. |

A frequent risk is **privilege accumulation**: provisioning adds new roles without removing old ones, or SCIM removes groups while app tokens/caches keep pre-Mover rights.

Update permission sources, invalidate caches/sessions, or recheck rights per request based on risk. If the new action requires step-up, an old session does not automatically satisfy it merely because the role was granted.

### Leaver: Deny Even When Credentials Persist

A Leaver may be disabled in the IdP, yet still hold app sessions, unexpired JWT access tokens, refresh tokens, PATs, or API keys in other apps.

**Authorization goal:** every Leaver-scoped access path must return Deny at enforcement points per policy and revocation window.

1. HR/contract source emits Leaver with authoritative `effectiveAt` and `sourceVersion`.
2. IAM/IdP blocks new sign-ins and revokes sessions/refresh tokens where capable.
3. SCIM/connectors disable accounts and strip managed Groups and roles.
4. PEP/PDP or Resource Server must check **sufficiently fresh lifecycle state** at use time; avoid blindly trusting JWTs carrying stale roles.
5. Each app must handle local accounts, PATs, tokens, and independent caches if present.
6. IAM reconciles actual access, recording anything unverified or not immediately revocable.
7. Retried old Joiner/Mover jobs must never re-grant rights after Leaver.

**A PDP Deny matters only if the PEP actually queries and enforces it.** If a Resource Server verifies JWTs strictly offline without receiving Leaver state, unexpired tokens can continue working. This is an architectural problem that cannot be solved merely by adding a Deny rule in central IAM.

### Rehire and Contractor Expiry

- **Rehire:** never turn revoked roles/grants back into Permit just because an old account reopens; perform identity resolution, appropriate proofing, and grant rights for the current job.
- **Contractor expiry:** policies need expiration bounds, sponsors, and trusted renewal sources; lacking a renewal event is no reason to keep access indefinitely.
- **Temporary suspension:** Deny scope may differ from permanent Leaver; define explicit policies rather than auto-deleting data or restoring unapproved rights.

## 11. IdP/SSO, SCIM, and Authorization Do Not Replace Each Other

### IdP and SSO Answer "Authenticated," Not "Permitted Everything"

An **OIDC ID token** gives the RP evidence of authentication; a **SAML Assertion** helps an SP establish a session. An **OAuth access token** conveys scope or delegated rights to a Resource Server.

Applications must still verify:

- Proper **issuer, subject, audience, tenant**, and protocol validity of the token/assertion.
- Correct token **type**, scope, and receiving resource server.
- Account, lifecycle, role, and permission states evaluated from sufficiently fresh sources.
- Whether the accessed resource belongs to an approved tenant/scope.
- Whether the session satisfies authentication assurance/re-authentication for sensitive actions.

A validly signed JWT **does not prove roles/departments inside the token remain current** after Mover. Signatures protect provenance and integrity at issuance time, not real-time mutability of attributes.

### SCIM Provisions Accounts and Groups; It Does Not Decide Resource Policies

SCIM relays Users/Groups; for instance on Mover, a connector removes User from `SupportAdmin`. Yet the app might still hold direct roles or an app-local session with old rights.

Therefore design:

~~~mermaid
flowchart LR
    HR["HR / contract events"] --> IAM["IAM desired access<br/>Joiner–Mover–Leaver"]
    IAM --> IDP["IdP / SSO authentication"]
    IAM --> SCIM["SCIM User & Group provisioning"]
    IDP --> APP["Application / API PEP"]
    SCIM --> APP
    IAM --> PIP["Authoritative lifecycle & roles"]
    PIP --> PDP["Policy Decision Point"]
    APP --> PDP
    PDP --> APP
    APP --> AUD["Observed effective access<br/>audit + reconciliation"]
~~~

These relationships are conceptual. Real systems may use local policies, a central PDP, caches, or gateways. What never changes is that **Permit/Deny decisions must apply directly where permissions are used**.

## 12. Tenant- and Resource-Scoped Access Decisions

A common flaw is **IDOR/BOLA** (accessing an object by direct ID without checking permissions on that object). A user allowed to call `GET /reports/{id}` swaps the ID to read someone else's report.

### Object-Level Checking

Wrong:

~~~text
if authenticated:
    return reportRepository.findById(request.id)
~~~

Conceptually right:

~~~text
subject = validateAndResolveAuthenticatedIdentity(request)
report  = reportRepository.findById(request.id)

decision = authorize(
    subject,
    action = "report.read",
    resource = report,
    context = currentRequestContext
)

if decision != PERMIT:
    return ACCESS_DENIED

return filterResultToPermittedFields(report, subject)
~~~

Derive tenant/resource ownership from server-trusted data rather than trusting a client-sent `tenantId` query parameter. For multi-resource lists, enforce query filters and **row/data-group** authorization where policy requires.

### Field-Level Authorization

Permitting `customer.read` does not necessarily allow viewing national IDs, salaries, private emails, or credential metadata. Applications can enforce **field-level** access using output projections or controlled masking. An object-level Permit **does not automatically unlock every data field**.

### Batch APIs and Background Jobs

Data export endpoints, batch updates, scheduled jobs, or message consumers also require PEPs:

- A request updating 100 resources must ensure **all resources are permitted** or follow an explicit partial-success policy.
- Background jobs must not enjoy unlimited privileges merely because they run internally.
- Service-to-service APIs must distinguish machine identity from delegated human identity and bound permissions.
- Bypasses in message queues or internal services can render UI/API gateway policies ineffective.

## 13. Denying When Data Is Missing or the PDP Is Unavailable

Policy evaluation needs data on subject, resource, session, and time. PIP sources may suffer network failures, stale caches, missing entitlements, or incomplete syncs.

### Three Cases to Distinguish

| Case | Example | Recommended Behavior |
| --- | --- | --- |
| **No valid Permit** | User lacks invoice.approve role. | Deny per default deny. |
| **Explicit Deny applies** | Leaver user, SoD-violating request. | Deny and audit appropriate reason. |
| **Cannot evaluate** | Unable to read lifecycle/tenant state, PDP timeout. | Never auto-Permit; return error/deny by risk level, alert, and recover observability. |

### Caching Decisions and Attributes

Caching lowers latency, yet a stale Permit is dangerous when roles, owners, tenants, or lifecycle states change.

If caching:

1. Include **subject, action, resource, tenant, and relevant context factors** in the cache key.
2. Set risk-based TTLs rather than one universal duration.
3. Implement invalidation on Mover, Leaver, grant revocation, or resource changes.
4. Keep cache policy versions and `sourceVersion` aligned to prevent stale reuse.
5. Never fall back indefinitely to expired Permit caches when the PDP loses connectivity.
6. For privileged/sensitive resources, consider fresher status checks or point-of-use revocation.

**Fail closed** does not mean breaking emergency recovery workflows. An approved break-glass path can exist, provided it is a **dedicated policy**, tightly scoped by subject and time, heavily audited, and never lets arbitrary clients turn PDP errors into Permits.

## 14. Privileged Accounts and Machine Identities

### Privileged Access: Permits Must Bind Time and Conditions

Example of an operations engineer needing to run a maintenance command:

~~~text
PERMIT production.restart WHEN
    subject.lifecycleState == ACTIVE
    AND privilegedGrant.isApproved
    AND privilegedGrant.isWithinJitWindow
    AND session.authAssurance meets privilegedPolicy
    AND resource.environment == PRODUCTION
    AND subject.tenantId == resource.tenantId

DENY production.restart WHEN
    privilegedGrant.expired
    OR subject.lifecycleState in [SUSPENDED, TERMINATED]
~~~

This is an illustrative policy; when combining multiple rules, ensure mandatory Deny conditions cannot be bypassed. **PAM/JIT** can grant temporary rights, manage sessions, and capture audits. Yet a directory role alone is insufficient for Permit if approvals, step-up, or PAM sessions are required.

### Service Accounts, Workload Identities, and Permit/Deny

Machines are not HR employees in the usual sense. A workload may authenticate via mTLS, workload federation, or OAuth client credentials. Authorization must examine:

| Attribute | Example | Control |
| --- | --- | --- |
| **Workload subject** | service/payment-worker | Right issuer, identity, trust relationship. |
| **Service owner** | Payment Platform team | Accountable owner and authorized governance source. |
| **Environment** | staging / production | Never allow staging tokens against production. |
| **Audience/scope** | billing-api, invoice.create | Limit APIs and actions. |
| **Resource** | queue-payment, tenant-b | Exact resource and tenant. |
| **Workload lifecycle** | ACTIVE / DECOMMISSIONED | Deny once service is no longer valid. |
| **Credential lifetime** | Short-lived certs or tokens | Revoke/rotate properly, independent of human cookies. |

When an employee owning a workload leaves, **never blindly delete a service account serving valid systems**; transfer ownership, reduce privileges, and revoke/rotate credentials known by the departing person. When a workload is decommissioned, the machine-identity authority must cause subsequent requests to return Deny.

## 15. Policy Governance, Exceptions, and Permission Changes

Governing Permit/Deny is more than coding an `if` statement. A faulty policy can cause widespread access loss or grant excessive privileges.

### Policy Governance Process

1. **Define assets and actions:** clearly describe resource types, actions, and sensitive data.
2. **Assign policy owners:** IAM, Security, and resource owners by responsibility.
3. **Establish sources of truth:** HR lifecycle, roles/approvals, tenant, assurance, ownership.
4. **Specify Permit/Deny conditions and combining semantics**, including mandatory hard guards.
5. **Test changes:** unit tests, contract tests, regression, JML simulations, and dry-run/shadow mode where suitable.
6. **Approve and deploy with versioning:** rollbacks must be controlled rather than restoring overly permissive policies.
7. **Monitor impact:** Permit/Deny counts, anomalies, PDP errors, drift, user tickets, and audit events.

### Exceptions Must Be Controlled

Suppose an employee needs special report access for two days. Never edit the global policy to "Permit export for all FinanceViewers." Create a scoped entitlement/exception:

- Specify **exact subject, action, resource/tenant, basis, and scope**.
- Require owner/approval and SoD checks.
- Set explicit **`startAt`/`endAt`**; auto-expire.
- Preserve Deny rules for Leavers, tenant isolation, and other hard guards unless separately approved.
- Audit and periodically reconcile unrevoked exceptions.

Permission-granting exceptions must stay smaller than or equal to approved scope. Never use a blanket `isException=true` flag to bypass all constraints.

## 16. Testing Permit and Deny

Authorization testing must cover **permitted**, **forbidden**, **no matching rule**, **error/missing attribute**, **mid-request state change**, and **non-UI access paths**.

### Core Test Matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| AUTHZ-01 | ACTIVE user with valid role, matching tenant, sufficient MFA. | **Permit** for specific action/resource. |
| AUTHZ-02 | ACTIVE user lacking approved role. | **Default deny**. |
| AUTHZ-03 | User holds role yet requests another tenant invalidly. | **Deny** via tenant isolation. |
| AUTHZ-04 | User has FinanceApprover yet approves own invoice. | **Deny** via SoD. |
| AUTHZ-05 | No rule applies. | **NotApplicable → disallow** at PEP. |
| AUTHZ-06 | PIP cannot fetch Leaver status. | **Indeterminate/no access** per policy; never auto-Permit. |
| AUTHZ-07 | PDP times out during data deletion. | Do not execute; report error and audit properly. |
| AUTHZ-08 | Joiner prior to start date already has IdP/SCIM User. | Do not Permit business APIs. |
| AUTHZ-09 | Mover stripped SupportAdmin while token/session keeps old role. | Must not execute SupportAdmin actions after policy takes effect. |
| AUTHZ-10 | Leaver holds unexpired JWT access token. | Block within revocation policy limits; measure residual access. |
| AUTHZ-11 | Rehire reopens old account. | Do not auto-Permit old entitlements/grants. |
| AUTHZ-12 | User modifies resource ID to read another person's resource. | Deny without object-level permission. |
| AUTHZ-13 | User allowed to read object yet forbidden from sensitive fields. | Return permitted fields only. |
| AUTHZ-14 | User has new role yet lacks privileged approval. | Deny privileged operation. |
| AUTHZ-15 | Both Permit and Deny apply. | Outcome per approved combining semantics. |
| AUTHZ-16 | IdP group removed while app-local role stays active. | Detect residual access; test effective permission at app. |
| AUTHZ-17 | Old-version Joiner job retries after Leaver. | Never re-grant Permit/entitlements against latest state. |
| AUTHZ-18 | Access token for resource A used against resource B. | Reject wrong-audience/scope token. |
| AUTHZ-19 | Staging service principal calls production API. | Deny by environment, issuer/trust, and scope. |
| AUTHZ-20 | Approved break-glass expires. | Permit only within scope/time; Deny after expiry with full audit. |

### Illustrative Given–When–Then

~~~gherkin
Feature: Authorization decisions follow IAM lifecycle

  Scenario: Permit valid read inside the assigned tenant
    Given an active FinanceViewer with tenant-b membership
    And a report owned by tenant-b
    When the user requests report.read
    Then the policy decision is Permit
    And the PEP exposes only permitted report fields

  Scenario: Deny access to another tenant
    Given an active FinanceViewer belongs to tenant-b
    And a report belongs to tenant-a
    When the user requests report.read
    Then the policy decision is Deny
    And the report is not returned

  Scenario: Leaver cannot keep a stale permission
    Given the user previously had SupportAdmin
    And an authoritative Leaver event has become effective
    When the user calls a privileged API using an old session
    Then the operation is denied according to revocation policy
    And access is checked at the resource enforcement point

  Scenario: Missing lifecycle data cannot become Permit
    Given the lifecycle provider is unavailable
    When the client requests a protected destructive action
    Then no protected action is performed
    And the failure is audited as indeterminate
~~~

### Negative Tests Must Verify Real Side Effects

A 403 response does not prove safety if data was mutated before returning the response. For writes, tests must:

- Read back the resource to prove **no unauthorized side effects occurred**.
- Verify audits record the denied attempt without logging secrets.
- Cover direct APIs, batch jobs, async consumers, and admin endpoints.
- Vary subject, action, resource ID, tenant, policy version, and effective timestamps.
- Inject missing attributes, stale caches, out-of-order JML events, and check-to-write races.

## 17. Auditing, Observability, and Reconciling Decisions

An IAM system must prove **why an operation received Permit or Deny**, and even more importantly, **whether the decision was enforced accurately**.

### Minimum Decision Record

| Field | Purpose |
| --- | --- |
| decisionId/correlationId | Links request, PDP, PEP, and actual operation. |
| identityId, issuer/sub, tenant | Establishes exact subject and trust boundaries. |
| action, resource type/ID | Identifies which right was evaluated on which resource. |
| decision and reason code | Distinguishes Permit, Deny, NotApplicable, Indeterminate. |
| policy ID/version, combining algorithm | Proves which rule set and precedence applied. |
| attribute source/version/observedAt | Assesses data freshness and trustworthiness. |
| JML event, sourceVersion/effectiveAt | Explains permissions at Joiner/Mover/Leaver points. |
| authentication context/assurance | Proves MFA/step-up conditions per policy. |
| enforcement result/verifiedAt | Verifies the action was blocked or executed cleanly. |
| exception/approval reference | Traces temporary or special privileges. |

Internal event example (**not a standard XACML/OIDC/SCIM schema**):

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "decisionId": "authz-dec-901",
  "identityId": "ID-LAN-104",
  "tenantId": "tenant-b",
  "action": "invoice.approve",
  "resourceRef": "INV-91",
  "decision": "Deny",
  "reasonCode": "SEPARATION_OF_DUTIES",
  "policyVersion": "finance-access-v9",
  "combiningAlgorithm": "deny-overrides",
  "lifecycleSourceVersion": 52,
  "evaluatedAt": "2026-12-01T09:20:01+07:00",
  "enforced": true,
  "correlationId": "req-77182"
}
~~~

Never log passwords, intact access/refresh tokens, cookies, private keys, financial details, or unnecessary personal data. Logs require restricted read access, integrity protection, retention policies, and pseudonymization where appropriate.

### Metrics to Monitor

| Metric | Question It Answers |
| --- | --- |
| **Permit/Deny rate by action/resource** | Are there unusual shifts or unintended policy expansion? |
| **Indeterminate / PIP failure rate** | How many requests cannot be evaluated due to missing data? |
| **Default deny hits** | Are new endpoints/roles missing policies or being probed? |
| **Explicit deny conflicts** | How many Permits are blocked by hard guards/SoD, needing rule or behavior tuning? |
| **Policy decision latency** | Does PDP latency meet application needs? |
| **Stale decision/cache incidents** | Are stale-data Permits occurring after Mover/Leaver? |
| **Residual access after Leaver** | Do any actions still succeed past revocation cutoff? |
| **Cross-tenant denial violations** | Are cross-tenant requests executing contrary to policy? |
| **Unapproved privilege grants** | Are any Permits missing mandatory approvals or step-up? |
| **Policy coverage** | How many endpoints, queue consumers, and APIs enforce PEPs? |

**A high Deny rate is neither inherently good nor bad**: it may show blocked attacks, or broken rules blocking legitimate users. Pair metrics with evidence, business impact, and threat models.

### Reconciliation and Assessing Effective Permissions

A policy can return Deny accurately while the app still returns Permit because:

1. An endpoint lacks PEP integration.
2. The app uses local roles not synced from IAM.
3. Caches retain stale post-Mover decisions.
4. Old JWT access tokens continue being accepted offline by APIs.
5. Background jobs use overly broad service credentials without checking authorization.

Therefore, reconciliation must compare **desired access** with **observed effective access**, not merely confirm Users/Groups in the IdP or SCIM. Run authorized environment tests directly on resources alongside logs and inventories to verify scoped blocking.

## 18. Practice Scenarios

### Scenario A — User Logs In Successfully Yet Lacks Permission

**Context:** Minh logs into the CRM using MFA. Minh has `CRMReader` yet calls the delete-customer API.

**Question:** What is the outcome and which control decides?

**Hint:** Authentication may succeed, yet authorization must Deny `customer.delete` per default deny/role policy. The API PEP prevents all side effects; hiding the Delete button in the UI is insufficient.

### Scenario B — Mover Retains Role in Token

**Context:** Lan transfers from Support to Finance; IAM/SCIM removed `SupportAdmin`. An old JWT access token still carries that role, and the API verifies signatures offline.

**Question:** Why does central policy say Deny while the API might still allow the operation?

**Hint:** The API does not observe current JML/permission state and keeps trusting stale claims. Address token TTL, policy lookups, cache invalidation/revocation, and effective resource authorization.

### Scenario C — Permit vs. Deny Conflict

**Context:** Lan holds `FinanceApprover` so the RBAC policy Permits `invoice.approve`, yet Lan created the invoice, so SoD returns Deny.

**Question:** What is the right outcome?

**Hint:** If policy forbids self-approval, the outcome must be Deny. Combining rules / hard guards must ensure mandatory Deny wins within this scope; test conflicts directly.

### Scenario D — Missing Resource Tenant

**Context:** The PDP receives a report-read request, yet the PIP cannot fetch the report's `tenantId` due to a database timeout.

**Question:** Should it Permit because the User holds `FinanceViewer`?

**Hint:** No. Tenant isolation is unproven; classify as Indeterminate, skip returning data, retry/alert, and return an appropriate error.

### Scenario E — Leaver and an Endpoint Missing a PEP

**Context:** HR emits Leaver, IdP locks logins, and central PDP has a Deny rule. However, a legacy data-export endpoint skips calling the PDP and checks only an API key.

**Question:** Has access been revoked?

**Hint:** Not completely. Rules only take effect at enforcing PEPs; protect the export endpoint, revoke the API key, check sessions/tokens, and audit post-Leaver access.

### Scenario F — Emergency Work and Break-Glass

**Context:** The PDP loses connectivity while operations must resolve a production outage. An engineer suggests "Permit all admin requests during PDP timeouts."

**Question:** Is that acceptable?

**Hint:** No. Establish a pre-approved break-glass workflow with narrow scope and duration, strong auth, independent auditing, and dedicated enforcement rather than turning every PDP error into admin rights.

### Scenario G — Object Changes Owner Mid-Write

**Context:** A user receives Permit to update an assigned ticket, yet before the transaction writes, the ticket is reassigned to someone else.

**Question:** Where is the risk?

**Hint:** TOCTOU between permission check and execution. Use transactions/conditional updates or recheck ownership at write time according to the data model and risk level.

## 19. Self-Check Questions

**1. Does Permit prove the User was properly authenticated and remains ACTIVE?**

Not automatically. Permit is trustworthy only when policy inputs are verified, valid, and complete; authentication and lifecycle are conditions or data sources that must be explicitly checked.

**2. How does NotApplicable differ from Deny?**

NotApplicable means no policy applies; Deny is the result of a prohibiting rule. At a default-deny enforcement point, both withhold access, yet logs and root causes differ.

**3. When the PDP cannot fetch `tenantId`, can it Permit because the role matches?**

No. When a required attribute cannot be verified, deny/report error per policy rather than granting access.

**4. Does a role with `invoice.read` automatically get `invoice.approve`?**

No. Different actions require dedicated permissions and conditions, including SoD or step-up.

**5. Does explicit deny always beat Permit in every policy system?**

No. It depends on policy combining and platform semantics; if Deny must win, explicitly design and test it.

**6. Why is hiding a Delete button in the frontend insufficient protection?**

Because clients can call APIs directly; a PEP at the server/resource boundary must check and enforce permissions.

**7. When SCIM removes a User's Group after Mover, do old tokens automatically lose that role?**

Not by default. Tokens/sessions can hold stale claims; sufficiently fresh authorization checks are needed inside the application.

**8. After Leaver, a central Deny rule exists, yet an API validates JWTs offline without checking state. Is it safe?**

No. Address execution paths, tokens/sessions, revocation boundaries, and verify actual access.

**9. Why do service accounts need separate Permit/Deny policies?**

Because workloads have distinct subjects, owners, trust, scopes, environments, and lifecycles; never mechanically apply human HR roles or browser sessions.

**10. A Permit decision carries a mandatory audit-logging obligation, yet the logging system is down. Can the operation proceed?**

Never drop mandatory obligations silently. The system must obey enforcement policy—either blocking the action or using a pre-designed, pre-approved fallback.

## Key Takeaways

- **Permit** allows a **subject** to perform an **action** on a **resource** given **context** and policy; **Deny** blocks the request. Successful authentication does not automatically mean Permit.
- **Explicit deny**, **default deny**, **NotApplicable**, and **Indeterminate** differ in meaning; lacking a valid basis to allow, **the PEP must not open access**.
- **PDP** decides, **PEP** enforces, **PAP** governs policies, and **PIP** supplies trusted attributes. Centralized decisions mean little if APIs do not enforce them.
- **RBAC/ABAC, tenant isolation, SoD, expiration, and authentication assurance** must be evaluated on the exact resource; combining semantics must be chosen and tested deliberately.
- **Joiners** receive access only on the right date and scope; **Movers** lose old permissions and need approval for new ones; **Leavers** must be denied even via lingering tokens, sessions, or local accounts.
- **IdP/SSO, SCIM, sessions, tokens, and policy caches** belong to separate layers; actual permissions cannot be inferred solely from login success or a provisioning API returning success.
- **Least privilege, default deny, controlled fail-closed behavior, readbacks, negative testing, auditing, and reconciliation** ensure authorization adapts accurately across the identity lifecycle and reduces residual access.
