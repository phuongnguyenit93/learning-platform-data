# Policy Enforcement Point (PEP) in PBAC and IAM Identity Lifecycle Management

## 1. What is a Policy Enforcement Point?

A **Policy Enforcement Point (PEP)** is the component that **intercepts and controls execution of an access request** at the boundary of a protected resource or operation. The PEP gathers the required information about subject, action, resource, and context; sends or compares it against policies; and **enforces the decision** by allowing, denying, requiring an additional step, or applying associated conditions per the designed architecture.

In **Policy-Based Access Control (PBAC)**, access does not necessarily come from a single static group or role. A policy may combine identity, roles, contractual relationships, resource sensitivity, execution environment, and time conditions. The PEP is what ensures those decisions **actually take effect on requests**, rather than living only in documentation or the UI.

For example: employee A has logged in via SSO and holds the `finance-reader` role. When A calls `GET /reports/584`, the API's PEP checks current identity, resource `reportId=584`, the report's legal entity, HR status, and policy requirements. The user receives the report only if a valid **Permit** decision exists for **that exact action and resource**. A valid login session does not automatically grant access to read reports of another legal entity.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, the PEP connects **Joiner–Mover–Leaver (JML)** identity management to **access-time enforcement**. Data from HRIS, Identity Provider (IdP), SSO, SCIM, RBAC/ABAC, IGA, and service registries can affect decisions; the PEP must handle these changes to limit **residual access** when someone changes roles, leaves the organization, or a workload is decommissioned.

After this lesson, readers can explain the PEP's role, distinguish the PEP from other policy components, identify proper enforcement placement, construct well-scoped requests/decisions, handle errors and stale data safely, and design PEP testing and auditing across JML.

> **Core message:** a policy protects resources only when every sensitive execution path passes through an **unbypassable enforcement point**, configured with trusted data and failing safely when authorization grounds are insufficient.

## 2. PBAC, RBAC, ABAC, and PEP: do not conflate them

The acronym **PBAC** is commonly used for **Policy-Based Access Control** in PDP/PEP architectures; in some other texts PBAC can also stand for *Permission-Based Access Control*. In this lesson, **PBAC consistently means Policy-Based Access Control**, matching the *Policy enforcement point* topic. Always confirm terminology across systems or vendors.

| Model/concept | Core question | Example | PEP's role |
| --- | --- | --- | --- |
| **RBAC** | Which roles are assigned to the subject and what permissions do they grant? | `finance-reader` has `report:read` | Enforces outcomes derived from roles and permissions |
| **ABAC** | Do subject/resource/action/context attributes satisfy conditions? | Read only reports belonging to the user's legal entity | Blocks requests if attributes/conditions fail |
| **PBAC** | How do policies combine data and rules to reach a decision? | Role + tenant + employment status + classification | Enforces the decision and mandatory requirements |
| **ReBAC** (*relationship-based*) | Does the subject hold an allowed relationship to the resource? | Project members can view project documents | Enforces decisions based on relevant relationships/graphs |
| **PEP** | Where is this request **enforced** or **blocked**? | API middleware returning `403` | The enforcement checkpoint, not a standalone authorization model |

RBAC, ABAC, and ReBAC can serve as **inputs or representations of policies** in PBAC. A PEP does not necessarily author all policies itself; it can call an independent policy decision engine and apply the result. Conversely, an application may evaluate and enforce policies in the same process, provided **logical boundaries and responsibilities remain clear**.

**Authentication is not authorization.** The IdP checks credentials and issues tokens/sessions; the PEP checks whether a resource access request is permitted under current policies. Someone authenticating with strong MFA must still be denied when lacking the corresponding entitlement.

## 3. PEP, PDP, PAP, PIP, and responsibility boundaries

A PBAC architecture typically separates these responsibilities:

| Component | Full name | Function | Mistakes to avoid |
| --- | --- | --- | --- |
| **PEP** | Policy Enforcement Point | Intercept requests, collect required inputs, enforce Permit/Deny and obligations | Receiving decision yet running business logic before checking |
| **PDP** | Policy Decision Point | Evaluate policies and return a decision for a specific request | Trusting client-asserted attributes without verifying source |
| **PAP** | Policy Administration Point | Author, approve, version, distribute, and govern policies | Editing production policies without review/rollback |
| **PIP** | Policy Information Point | Supply trusted attributes and context data | Using stale HR/group info without valid freshness limits |
| **Identity/SSO** | IdP, Authentication Service | Authenticate and produce sessions/identity claims | Equating login success with resource permissions |
| **IGA/Provisioning** | IAM/IGA, SCIM connector | Provision, update, revoke accounts/roles/groups by lifecycle | Assuming `active=false` instantly cancels every token across all APIs |

These roles are **architectural concepts**, not required to run on separate servers. In small systems, PEP and PDP can co-exist in the backend; in large systems, the PDP may be a shared service or an engine embedded in each app. **The key** is computing decisions in full context and ensuring execution paths cannot bypass the checkpoint.

### Relation to standard architectures

The terms PEP/PDP/PAP/PIP appear in many access control models such as XACML and zero-trust architectures. **Not every product uses the same request structure, outcomes, or state set**; when integrating, follow the exact contract of the engine/policy rather than assuming attribute names or decision values follow a universal JSON standard.

## 4. Request flow: from authentication to policy enforcement

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant I as IdP / Authentication
    participant E as PEP at API
    participant P as PDP / Policy engine
    participant D as PIP / Trusted sources
    participant R as Resource / Business service
    C->>I: Log in and authenticate if needed
    I-->>C: Appropriate session or token
    C->>E: Request operation on resource
    E->>E: Verify session/token, client, and route
    E->>D: Fetch identity status, tenant, resource, risk
    D-->>E: Attributes with source and freshness
    E->>P: subject + action + resource + context
    P-->>E: Permit/Deny/No applicable/Error and obligations
    alt Permit and all mandatory obligations satisfied
        E->>R: Forward request bound to resource/scope
        R-->>E: Business result
        E-->>C: Data filtered per policy
    else Insufficient evidence or denied
        E-->>C: Deny/step-up per policy
    end
    E->>E: Write audit log without secrets
```

Attribute retrieval can be split: **the PEP sends subject/resource IDs to the PDP and the PDP queries the PIP**, or the PEP gathers part of the context. Both patterns make sense depending on trust boundaries. What matters is that **the PDP knows which fields are trusted and which sources are authoritative**, and the PEP never turns client-supplied fields into business truth.

**Order matters:** permission checks must occur **before any side-effecting action**. If the PEP calls an API to delete data and only then asks the PDP, returning `403` afterward cannot undo the executed operation.

### Three distinct layers of proof

1. **Authentication evidence:** is the token/session valid and bound to the right subject?
2. **Authorization decision:** is the subject allowed to perform the specific action on the specific resource in the current context?
3. **Enforcement evidence:** did the service apply the decision, prevent bypass, and leave an auditable trail?

Having step 1 or 2 without step 3 still lets unauthorized access slip through.

## 5. Inputs to an authorization request

A PEP should build or pass **structured context**, rather than just sending `role=admin` or `allowed=true`. Core information groups:

| Group | Illustrative attributes | Trusted source |
| --- | --- | --- |
| **Subject** | `identityId`, `accountId`, employee/guest/service type, JML status | Identity registry, IdP, HRIS/contract, service registry |
| **Authentication context** | Issuer, subject, auth time, assurance, client/workload identity | Verified token/session, IdP, and agreed policy |
| **Action** | `invoice:approve`, `report:read`, `user:disable` | Server-normalized route/action; never from arbitrary query params |
| **Resource** | ID, owner, tenant, legal entity, classification, state | Trusted data store/resource owner |
| **Environment** | Time, network, device, risk policy, request metadata | Measured/verified per policy |
| **Policy context** | Policy version, entitlement snapshot, step-up requirements | PAP/IGA/PDP and approved policy sources |
| **Request identity** | Request ID, correlation ID, trace ID | Gateway/server, guarded against spoofing |

Example **hypothetical** PEP/PDP input, not a mandatory standard schema:

```json
{
  "requestId": "req-8401",
  "subject": {
    "identityId": "id-1042",
    "type": "EMPLOYEE",
    "lifecycleStatus": "ACTIVE",
    "roles": ["finance-report-reader"],
    "legalEntity": "VN"
  },
  "action": "report:read",
  "resource": {
    "id": "report-584",
    "type": "financial-report",
    "legalEntity": "VN",
    "classification": "CONFIDENTIAL"
  },
  "context": {
    "authenticatedBy": "corporate-idp",
    "assurance": "PHISHING_RESISTANT",
    "requestTime": "2026-11-23T02:00:00Z"
  }
}
```

**Never blindly trust `lifecycleStatus: ACTIVE` sent in JSON by a client.** This field must be queried by the PEP/PDP from an authoritative source or a trusted assertion with clear expiration/policy. Likewise, `resource.legalEntity` must come from the report record itself, not from a client-editable `?legalEntity=VN` parameter.

### Stable identity keys are required

Emails, usernames, and DNs can change or be recycled. The PEP should correlate `(trustedIssuer, subject)` or an appropriate account binding to the **canonical identity ID**; in SaaS/SCIM, there is also the provider-assigned User ID. Objects with ambiguous mappings must be denied or routed to review, never resolved by picking “the first record”.

## 6. Decision: Permit, Deny, NotApplicable, and evaluation errors

A decision model commonly includes states like **Permit**, **Deny**, **NotApplicable**, and **Indeterminate/Error**, particularly in XACML-style policy ecosystems. Exact names, structures, and semantics **depend on the engine**. Some engines return only a boolean; the organization must define clearly how outcomes translate into enforcement.

| Decision | Meaning | What should the PEP do? |
| --- | --- | --- |
| **Permit** | Applicable policies permitted within evaluated scope | Execute only if context remains valid and mandatory obligations are handled |
| **Deny** | Policy forbids the action | Halt operation, return appropriate error, log audit |
| **NotApplicable** | No policy applies to the request | **Do not treat as Permit**; typically deny or use an approved fallback policy |
| **Indeterminate / Error** | Missing data, PDP/PIP error, or unresolved conflict | Never auto-allow; apply approved failure handling |
| **Step-up required** | Needs stronger authentication or additional conditions | Do not execute before conditions are met; trigger flow if supported |
| **Permit with obligations** | Permit paired with required duties, e.g., mask fields or mandatory audit | Enforce all obligations per contract or deny if unable to fulfill |

**Deny-by-default** means every access path lacking valid grounds for permission is blocked. This differs from “hiding a button in the UI”: clients can still call APIs directly, so enforcement must live at trusted server/resource checkpoints.

### Policy combining and conflicts

Multiple policies may coexist: a role allows `report:read`, while a data-protection policy forbids exporting confidential reports on unmanaged devices. The **PDP** needs explicit result-combining rules (e.g., deny-overrides or an explainable precedence model); the PEP applies only the final decision and defined obligations. **Never assume “one Permit beats every Deny”** or sum permissions while ignoring restrictive policies.

## 7. Where can a PEP be deployed?

There is no single right location for every resource. Place PEPs on **every sensitive entrypoint** and at layers holding enough information to check exact scope.

| PEP location | Advantages | Limitations and needed complements |
| --- | --- | --- |
| **API Gateway** | Blocks invalid routes/clients/tokens early; uniform policy across APIs | Often lacks specific record's owner, tenant, or classification |
| **Service mesh / sidecar / proxy** | Controls service identities, mTLS, service-to-service routes | Does not understand object-level permissions or business semantics |
| **Backend middleware** | Centralizes authentication and route/action checks | Missing route mappings or endpoints skipping middleware leave holes |
| **Application service/domain layer** | Knows real resources, ownership, transaction states | Needs consistent design so developers don't diverge |
| **Data-access layer / database policy** | Restricts rows, columns, or tenants close to data | Must verify identity context passed to DB and other access paths |
| **Job/worker/message consumer** | Blocks async operations outside HTTP flows | Must carry actor, trust, and policy version across queues |
| **Admin console/PAM** | Controls privileged tasks and step-up | Don't just hide buttons; lock backend APIs or privileged sessions |
| **Frontend UI** | Hides/disables inapplicable features, improves UX | **Not a trustworthy security PEP** since clients can be tampered with/bypassed |

**Defense in depth** may combine a gateway PEP rejecting unauthenticated requests, a mesh PEP constraining service identity, a backend/domain PEP checking objects, and a database enforcing tenant/row guards. Layers complement one another, yet **no layer should assume another performs a duty without an explicit contract**.

### Avoid “gateway-only authorization”

A gateway typically sees `GET /reports/{id}` without knowing which tenant owns report 584. If the gateway checks only `role=finance-reader`, the API may expose another tenant's data via **Broken Object-Level Authorization (BOLA/IDOR)**. Place PEPs close to resource logic or pass trusted resource metadata to the PDP.

## 8. Resource binding and preventing path bypasses

A PEP checkpoint must be **impossible to bypass** via alternative paths such as internal RPCs, admin endpoints, batch jobs, CSV exports, GraphQL resolvers, direct database queries, or legacy API versions.

Design questions:

1. Which requests can modify or read resources? Does that include sensitive `GET`s, uploads/downloads, bulk operations, and async tasks?
2. Is the same permission enforced across **every route and protocol**?
3. If the gateway is permitted to call the backend, can another client **call the backend directly** bypassing the gateway?
4. Do services trust a client-supplied `X-User-Id` header instead of taking identity from verified connections/tokens?
5. Does `/reports/export` enforce checks equivalent to `/reports/{id}`?
6. When a request supplies **multiple resource IDs**, does the PEP evaluate each object or a scoped set?

### Server-side resource identification

Never check only `request.tenantId == session.tenantId` if the client could manipulate either value. The PEP must **load the resource by real ID and determine tenant/owner from server-side data**, then check conditions and constrain queries to return only the authorized scope.

Safer logic example:

```text
report = reportRepository.findById(reportId)
if report == NOT_FOUND:
    return NOT_FOUND

context = trustedContext(
    authenticatedSubject = session.subject,
    action = "report:read",
    resource = report.id,
    resourceLegalEntity = report.legalEntity,
    resourceClassification = report.classification
)
decision = policyEngine.evaluate(context)

if decision.effect != PERMIT:
    return FORBIDDEN

response = renderReportWithinAuthorizedScope(report, decision)
if not applyRequiredResponseObligations(response, decision):
    return FORBIDDEN

return response
```

This is **pseudocode**; the goal is **returning no data until a valid Permit is received and mandatory obligations are fulfilled**. Responses must be sent only after filtering and data protection complete. For large reports, streaming or pagination must check scope at each step rather than checking page one and exposing everything.

## 9. Decision obligations and advice

Some policy systems also return **obligations** or **advice**. An obligation is work that **must be completed** when enforcing Permit or Deny per engine rules; advice is typically non-mandatory guidance. Refer to the exact PDP contract: not all engines support or name both identically.

| Illustrative obligation | Example | Enforcement requirement |
| --- | --- | --- |
| **Step-up authentication** | Require strong passkey/MFA for payment approval | Do not approve before an appropriate auth session exists |
| **Field masking** | Partially mask bank account numbers | Apply prior to serialization/returning response |
| **Row/tenant filtering** | Read only records belonging to allowed `partnerId` | Constrain in query/domain, not cosmetic UI filtering |
| **Mandatory audit** | Log administrative privilege grants | Handle audit-sink failures per policy |
| **Time-bound grant** | Allow config changes only during maintenance windows | Check current server time; never trust client clocks |
| **Approval / dual control** | Transactions above threshold require a second person | Hold transaction in pending state; do not mark complete |
| **Data loss prevention** | Block export of sensitively labeled data | Check data class and export channel |

If the PDP returns `Permit` with mandatory obligation `maskBankAccount`, yet the backend cannot mask it, **never return unmasked data**. Safe handling is denying or using a policy-approved alternative path.

### Scope and atomicity

An obligation may need to execute **before** or **alongside** side effects (e.g., approving a payment), whereas post-transaction logging may be a **post-obligation**. Define whether the system guarantees atomicity across policy checks, side effects, and auditing. Never assume a standalone PEP/PDP call creates an atomic distributed transaction.

## 10. Example structured PEP/PDP decision

Below is a **hypothetical JSON contract** between a policy engine and a reporting portal's PEP, **not a standard XACML/OPA specification**:

```json
{
  "decisionId": "dec-9504",
  "effect": "PERMIT",
  "subjectId": "id-1042",
  "action": "report:read",
  "resourceId": "report-584",
  "scope": {
    "legalEntity": "VN",
    "maxClassification": "CONFIDENTIAL"
  },
  "policyVersion": "policy-finance-v13",
  "evaluatedAt": "2026-11-23T02:00:00Z",
  "validUntil": "2026-11-23T02:00:30Z",
  "obligations": [
    {
      "type": "MASK_FIELD",
      "field": "bankAccountNumber"
    },
    {
      "type": "AUDIT_EVENT",
      "eventName": "CONFIDENTIAL_REPORT_READ"
    }
  ]
}
```

The PEP must verify that **the response came from a trusted PDP** via an appropriate channel/service identity and is **bound to the request**. If decisions are distributed or cached, bind `subjectId`, action, resource, scope, time, and policy version so a Permit for resource A is never reused for resource B.

`validUntil` is merely a field in **this example contract**, not automatically provided by every PDP. **Validity windows must not exceed approved cache/revocation bounds**, especially for accounts facing Leaver risk or holding elevated privileges.

## 11. Pseudocode: PEP handling a sensitive API

A solid PEP verifies **identity, resource, decision, obligations** and prevents business logic from running before the checkpoint.

```text
readFinancialReport(httpRequest):
    principal = authenticator.verifySessionOrAccessToken(httpRequest)
    if principal == UNAUTHENTICATED:
        return HTTP_401

    identity = identityRegistry.resolveTrustedPrincipal(principal)
    if identity == UNKNOWN_OR_AMBIGUOUS:
        return HTTP_403

    report = reportStore.findById(httpRequest.path.reportId)
    if report == NOT_FOUND:
        return HTTP_404

    policyInput = {
        "subjectId": identity.stableId,
        "identityStatus": trustedLifecycleState(identity),
        "roles": trustedEntitlements(identity),
        "action": "report:read",
        "resourceId": report.id,
        "resourceTenantId": report.tenantId,
        "resourceClassification": report.classification,
        "context": trustedServerContext(httpRequest)
    }

    decision = pdp.evaluate(policyInput)

    if decision == ERROR_OR_UNAVAILABLE:
        return safeFailureAccordingToApprovedPolicy()

    if decision.effect != PERMIT:
        audit.recordDeniedWithoutSecret(identity, report, decision)
        return HTTP_403

    if not decisionMatchesExactRequest(decision, policyInput):
        return HTTP_403

    if not enforceAllMandatoryPreObligations(decision, httpRequest):
        return HTTP_403_OR_STEP_UP_REQUIRED

    result = reportStore.readAuthorizedScope(report, decision.scope)
    response = enforceResponseObligations(result, decision.obligations)

    if response.hasUnfulfilledMandatoryObligation:
        return HTTP_403

    audit.recordDecisionAndExecution(identity, report, decision)
    return HTTP_200_WITH(response)
```

This is **conceptual pseudocode**, not a real library. A real system must handle exceptions, already-started response streams, mandatory pre-/in-transaction audits, transaction and TOCTOU control, resource-enumeration defenses, and HTTP error mapping per API contract.

### Two non-negotiable technical requirements

- **Fail safely when lacking Permit:** `null`, `undefined`, timeout, NotApplicable, or a scope-mismatched decision must never count as permission.
- **Cover every call path:** middleware, domain services, background jobs, and returned payloads need proper checkpoints. Never put authorization solely in a controller while leaving a method directly callable by jobs.

## 12. PIP and attribute data quality

A policy decision can be completely wrong if **input data is inaccurate or stale**. The PIP represents trusted information sources, not “any API that returns JSON”.

Examples of authoritative sources:

| Attribute | Source to consider | Risk if sourced improperly |
| --- | --- | --- |
| `employmentStatus` | Normalized HRIS/identity registry | Leaver user still treated as ACTIVE |
| `contractExpiresAt` | Contract registry / receiving sponsor | Expired guest retains access |
| `roleAssignments` | IGA role catalog, directory/IdP per ownership model | Out-of-band grants or unremoved roles missed |
| `resourceTenantId` | Trusted resource store/backend | Cross-tenant data leak when client picks tenant |
| `classification` | Data catalog / resource owner | Sensitive document treated as public data |
| `deviceTrust` | Device management / IdP per contract | Trusting client-sent header saying device is “managed” |
| `serviceOwner` | Service registry / workload governance | Unowned workload retains admin rights |

### Freshness, provenance, and missing data handling

Designs should specify:

1. Which fields are **mandatory** for a decision and which may be absent.
2. Source, updated time, effective time, namespace, and trust level of each field.
3. TTL/cache policy matched to risk tier; Leaver and privileged actions need tight staleness bounds.
4. Handling when the PIP times out, HRIS is unreachable, or two sources conflict.
5. How to prove an attribute cannot be overwritten by an unauthorized client/connector.

Never put a rule like “if `contractActive` is missing, treat as true” in B2B policies. For mandatory conditions, **lacking trusted data must lead to no grant**, unless a separately designed and approved exception policy applies.

## 13. Authentication boundary: IdP/SSO, tokens, and the PEP

IdPs typically authenticate via passkeys, password/MFA, or workload methods. OIDC/SAML can deliver authentication results to apps. **A PEP cannot skip token verification and trust a client-supplied `sub`**, nor treat `email` as a global identity key.

A sound flow:

1. **Verify token or session** for issuer, signature, audience, expiration, and relevant protocol rules.
2. **Resolve identity** using a stable key, e.g., `(issuer, sub)` and account binding to `identityId`.
3. **Check lifecycle status** and policies required by sensitivity level.
4. **Build server-side action/resource context**.
5. **Call the PDP or evaluate trusted policies**, enforcing decisions and obligations.
6. **Record audits** with reference fields that do not expose bearer tokens.

**OIDC ID tokens are not access tokens to call arbitrary APIs.** Resource servers must check exact token type, audience/scope, and security contract. A validly signed JWT issued for a different API must be rejected by the PEP.

### Reauthentication and step-up

For sensitive operations like granting admin rights, changing payment details, or exporting confidential data, policies may require fresh authentication at a higher assurance level. The PEP should **defer or block the operation** and redirect to a trusted step-up flow; after re-authenticating, the PEP **re-evaluates policy**, since attributes, rights, or resources may have changed in the meantime.

## 14. PEP in Joiner: permitting only at the right moment

When a new person joins, HRIS/contract registry confirms the relationship; identity proofing/enrollment binds the real subject to the canonical identity; IAM/IGA computes birthright and approved entitlements.

The PEP must ensure:

- **Identity/account is activated** per effective date, not merely existing as an IdP or SCIM entry.
- The subject holds **assigned roles/entitlements**, never equating a new account with system-wide access.
- MFA, device, session, or ABAC requirements match risk.
- If provisioning arrives early, the PEP blocks resource use before the start date per policy.
- If permissions are `PENDING_APPROVAL`, they are never treated as Permit.
- B2B guests have a sponsor, partner organization, and access window within resource ownership.

For example, SCIM creates User `active=true` in a SaaS app before 08:00 on the employee's start date. If policy requires effect starting at 08:00, the PEP needs a trusted `effectiveAt` signal or account activation must be orchestrated carefully. **Successful SCIM account creation does not replace effective-time enforcement.**

## 15. PEP in Mover: preventing continued use of old rights

**Mover** covers changes in department, title, project, manager, legal entity, or data scope. IAM/IGA calculates `toGrant`, `toRevoke`, `toKeep` from new sources; the PEP must enforce access policies based on **current effective permission state**.

Example:

```text
Before Mover:
  roles: SALES_AGENT
  directGrant: customer-export

After Mover:
  roles: FINANCE_REPORT_READER
  revoke: SALES_AGENT, customer-export
  keep: EMPLOYEE_BASIC

Risks:
  JWT still carries claim SALES_AGENT
  SaaS direct grant not yet revoked
  cached PDP decision still Permits customer-export
```

To reduce privilege accumulation:

1. Compute desired entitlements and check **Segregation of Duties (SoD)** conflicts.
2. Revoke old roles/groups via IdP, LDAP, SCIM, or appropriate connectors.
3. Update PDP policy/attribute inputs; invalidate identity/entitlement caches as needed.
4. Enforce authorization **at resource runtime**, never trusting stale claims indefinitely.
5. Consider terminating or refreshing sessions/tokens holding old privileges, especially for sensitive rights.
6. Read back actual/effective access and verify execution paths no longer permit old operations.

**Someone may still log in via SSO successfully after Mover**, as they remain an employee. What is mandatory is that the PEP stops allowing revoked actions/resources. Logging out can help refresh claims yet **does not replace removing entitlements and evaluating runtime permissions**.

## 16. PEP in Leaver, expired guests, and rehire

Once HRIS or a contract source confirms **Leaver**, the organization must block new logins and shorten the window during which granted rights can still be used. The PEP is the layer that **blocks resource access even when some accounts or tokens have not finished cleanup**.

| Access path | Remaining issue post-Leaver | Coordinated measures |
| --- | --- | --- |
| IdP login | Account still active during sync | Disable/block authN from authoritative source |
| SCIM apps | Users/Groups update slowly | SCIM deprovision + local account checks + reconciliation |
| SSO sessions | RP holds independent cookie | Session invalidation or account-state check at PEP |
| JWT access tokens | Self-contained token has future `exp` | Reasonable TTL, revocation/introspection, or state check at PEP |
| API keys/PATs | Credentials independent of browser SSO | Inventory and separate revocation |
| B2B guests | Home IdP still authenticates the user | Receiving org's PEP checks guest contract/sponsor |
| Data platform/PAM | Direct privileges or privileged sessions remain | System-specific role/session revocation and enforcement check |

**A PEP can only block access paths it actually protects.** An API bypassing the PEP or direct database access does not become safe when the gateway denies. Cover all entrypoints and test practically.

### Rehire is not resurrecting old roles

When an employee returns, verify identity linking, the new relationship, and **lifecycle generation**; recompute permitted access from scratch. Old Permit caches or old Mover/Joiner events **must not reactivate** previously revoked Leaver permissions. PEPs should use decisions bound to current permission state and the right policy version.

### Leaver and fail-safe behavior

If the lifecycle state source loses connectivity right after a Leaver signal, the organization needs explicit rules: for example, **blocking privileged actions, disallowing overly stale data, and prioritizing known revocations**. Never design “PIP error ⇒ treat all users as ACTIVE”.

## 17. PEP for service accounts and workload identities

**Non-human identities (NHI)** such as service accounts, containers, CI/CD pipelines, or batch jobs typically use mTLS, client credentials, managed identities, or workload federation. They lack human browser SSO sessions, yet **still require PEP permission checks per workload and resource**.

For example, a pipeline obtains a short-lived token in cloud B based on CI platform A's OIDC identity. Cloud B's PEP/policy engine must verify:

- **Issuer, audience, subject**, and signature/evidence match trust policy.
- Scope binds to **repo, branch, environment, namespace, or service account** via trusted claims.
- Workload has a valid owner and purpose in the service registry.
- Target resource permits this action, environment, and time window.
- Trust policy does not grant production access to every pipeline in a broad organization.

```mermaid
sequenceDiagram
    participant W as CI/CD job
    participant F as Federation issuer
    participant E as Cloud PEP / API
    participant P as Policy Decision
    participant R as Production resource
    W->>F: Request job-scoped workload token
    F-->>W: Token with issuer, audience, subject
    W->>E: Request deploy with valid credential
    E->>E: Verify credential and trust binding
    E->>P: workload identity + action deploy + environment
    P-->>E: Permit / Deny per policy
    alt Permit
        E->>R: Deploy within granted scope
    else Deny
        E-->>W: Deny
    end
```

**Leaver of the engineer who created a service account does not mean the workload stopped.** IAM must transfer ownership and inspect permissions and credentials. When a workload genuinely retires, revoke trust, tokens/secrets, roles, and reconcile; the PEP must reject requests past revocation time.

Never cite “the service runs inside the internal network” as an excuse to omit PEPs. Service-to-service calls also need authentication and authorization, especially for data access and administrative operations.

## 18. Decision caching and residual access risk

To lower PDP call latency, a PEP may **cache decisions**. However, a Permit computed yesterday must not be reused today after an employee becomes a Leaver or a resource changes owner.

### Cache keys must be sufficiently scoped

At minimum, consider **subject, client/issuer, action, resource, scope, policy version, entitlement version, and relevant context**. Never cache broadly by `userId` or route `GET /reports/{id}` alone if the decision depends on tenant, classification, device, or time.

### Safe caching strategy

1. Bound TTL by risk and freshness requirements of critical attributes.
2. Distinguish **Permit** vs. **Deny** caches; never assume identical lifetimes.
3. Invalidate when `lifecycleStatus`, roles/entitlements, contracts, policies, or resource classifications change.
4. Include policy version/entitlement version and never reuse decisions after a version change.
5. For sensitive privileges, minimize or eliminate Permit caching if revocation within required windows cannot be guaranteed.
6. If freshness cannot be verified per policy, never use stale decisions to allow access.
7. Measure actual **revocation latency** from source event to PEP denial.

**No single TTL** fits every system. A 30-second cache may be reasonable for certain reads yet far too long for privileged operations requiring near-instant revocation. TTL selection must tie to business needs and risk levels, not performance alone.

### An easy-to-make bug

A PEP caches `Permit(report:read)` keyed by `identityId` without `resourceId`. A user views report A, then opens report B in another tenant; A's Permit gets reused for B. **That is a decision-binding bug**, not an “unoptimized cache”.

## 19. TOCTOU and long-running operations

**Time-of-Check to Time-of-Use (TOCTOU)** occurs when state changes **after the check** yet **before or during permission usage**. A PEP might receive Permit while a report belongs to tenant A, yet before data is written or sent, the resource changes owner or security label.

Common scenarios:

- A money transfer approved at 10:00 executes at 10:30 after the account was locked.
- A multi-hour data export job runs while the user undergoes Mover/Leaver.
- A queue message containing `isAuthorized=true` is processed after policy changes.
- A bulk request checks only the first object yet operates on the entire batch.
- A user swaps resource IDs post-policy-check via a race condition or unbound alias/path.

### Design mitigations

- Move permission checks **close to side-effect execution**, especially for sensitive operations.
- Bind decisions to **resource ID, action, scope, and state version**.
- For async workflows, pass actor identity safely and **re-evaluate at the consumer** if access depends on execution time.
- Use transactions, optimistic concurrency, row-level policies, or conditional writes when supported; never assume a PDP call shares a transaction with the database.
- For long streams, pagination, or bulk jobs, check each scope or checkpoint per policy.
- If access is revoked mid-job, provide **cancel/pause/output-limiting** controls where possible and clear policies for irreversible tasks.

**Never store a bare boolean `authorized=true` in a message queue for indefinite use.** If issuing a task-specific authorization capability/token, bind audience, action, resource, scope, expiry, and revocation mechanisms by design.

## 20. PEP when PDP or PIP is unavailable: availability vs. safety

A practical challenge is that decision services or attribute sources may suffer network faults, timeouts, lag, or downtime.

**Fail closed** in authorization means disallowing an operation when necessary authentication/policy grounds are unavailable. Yet implementation must respect **service tiers and pre-approved recovery paths**, not blindly crashing all infrastructure.

| Situation | Safe response needed | Operational notes |
| --- | --- | --- |
| PDP timeout | Never fabricate Permit; return controlled error | Short timeouts, circuit breakers, latency monitoring |
| PIP missing contract status | Never default guest to active | Alert owner and contract source |
| Policy version not finished loading | Use approved valid policy set **if policy permits**; otherwise deny | Never run stale versions past revocation bounds |
| Audit sink failed | Handle according to obligation criticality | For mandatory audits on sensitive transactions, never “skip for convenience” |
| Public read access | Can have dedicated policy for public data | Never mistake PDP error for public access |
| Privileged/PAM access | Never grant broad bypass on PDP outage | Controlled fallback, emergency accounts per policy |
| Identity status conflict | Unclear ACTIVE vs. LEAVER | Withhold sensitive permissions until resolved |
| Multi-region sync lag | Policy/entitlement version skew | Monitor freshness, limit caching and rollout |

### Avoid two bad extremes

**Error 1 — Fail open:** `if (pdpError) allow()`. This is a vulnerability because attackers can deliberately trigger PDP errors to bypass controls.

**Error 2 — Unplanned fallback policies:** an organization may need public services or incident recovery during PDP outages; build **specific, minimal, standalone, audited exception policies**, rather than shutting off authorization altogether.

### Performance engineering

Since PEPs sit on the request path, latency must be controlled: timeouts, well-contracted bulk authorization, co-located PDPs, bounded data caches, circuit breakers, tracing, and load testing. Optimizations must never alter **permission semantics**. A fast PDP call lacking resource context is not a safe optimization.

## 21. Policy lifecycle and PEP/PDP change governance

Identities aren't the only things with lifecycles; **policies and enforcement configs** also require governance.

A policy change workflow should cover:

1. **Authoring:** policy owner defines goal, subject/action/resource, exceptions, and impact.
2. **Review:** Security and app/data owners check least privilege, SoD, tenant isolation, and bypass paths.
3. **Versioning:** track versions, reviewers, approvals, and ability to revert to verified states.
4. **Testing:** unit policy tests, PEP integration tests, and negative scenarios; not merely “rules parse cleanly”.
5. **Staging/shadow mode:** compare new policy decisions against current ones without enforcing, if security design permits without data leaks.
6. **Canary rollout:** release narrowly by scope/tenant, monitoring unusual Denies and improper Permits.
7. **Activation:** ensure PEPs and PDPs adopt the right policy version without fail-open reload windows.
8. **Monitoring:** alert on decision errors, latency, and drift across PEPs.
9. **Retirement:** retire old policies after transition, prune obsolete exceptions, and retain audits per policy.

### Policy testing must not break current access rights

**Shadow mode** helps spot overly strict new policies, yet must never trigger side effects or expose data simply because a shadow policy returned Permit. Shadow decisions are **comparative telemetry only**, never replacing active production decisions.

**Rollback** is not automatically safe: if an older policy permitted access revoked due to Leaver or an incident, reverting could reopen access. Apply rollback criteria combining **policy version and current JML status sources**.

## 22. Threat model: PEP flaws leading to privilege escalation

| Attack or flaw | Bad outcome | Mitigations |
| --- | --- | --- |
| **PEP bypass** | Calling backend/worker/DB via unchecked path | Block at every entrypoint, network segmentation, service identity checks |
| **Trusting self-asserted client headers** | Spoofing `X-User-Role: admin` | Derive identity from verified token/session/mTLS; strip untrusted headers |
| **BOLA/IDOR** | Changing `resourceId` to read others' resources | Fetch real resource and enforce object-level checks |
| **Tenant confusion** | Using another tenant's claims/resources | Bind issuer, subject, tenant, resource owner |
| **Over-broad Permit** | Coarse route permission exposes all data | Check action/resource/scope/classification |
| **Missing policy = allow** | No rule exists yet execution proceeds | Deny-by-default and explicit NotApplicable state |
| **Ignoring obligations** | Returning unmasked data or unaudited transactions | Enforce mandatory obligations or deny |
| **Stale cache** | Mover/Leaver continues using old rights | TTL, invalidation, entitlement versioning, readback |
| **PDP error turned into Permit** | DoSing PDP to bypass controls | Fail closed and controlled recovery paths |
| **Confused deputy** | Over-privileged service acts for unprivileged actor | Propagate trusted actor/resource context and check each hop |
| **Out-of-band role edits** | High-privilege claims/groups unapproved | Policy source, provenance, reconciliation |
| **GraphQL/bulk gaps** | Checking outer request only, skipping each item | Resolver/domain PEPs, per-element scope limits |
| **Policy injection** | Client controls policy expressions or trusted attributes | PAP access control, input validation, never evaluate arbitrary code |
| **Unprotected PDP link** | Spoofing Permit decisions or tampering context | Service-to-service mTLS/authN, integrity, request binding |
| **Audit logs containing tokens** | Token theft via observability | Redaction, safe references, log access controls |

**A PEP does not stop every class of attack.** If an API allows `report:read` yet has a SQL injection flaw in the query, data-layer and app-layer defenses are needed. Conversely, strong SQL injection prevention does not replace PEP authorization.

## 23. Testing PEPs: policy unit, integration, and end-to-end

Test **accurate decisions**, **accurate enforcement**, and **accurate JML reactions**. A PDP unit test returning Deny does not prove the backend blocks requests if a route forgot the middleware.

### Minimum test case matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| P-01 | ACTIVE subject, valid role, same-tenant resource | Permit for exact action and scope |
| P-02 | Missing valid session/token | Reject authentication, do not query data |
| P-03 | Validly signed token with wrong audience | Reject |
| P-04 | Valid token, missing entitlement | Deny, perform no side effects |
| P-05 | Subject alters `resourceId` to another tenant | Deny or conceal resource per policy |
| P-06 | Subject or resource cannot be resolved accurately | Do not auto-Permit |
| P-07 | PDP returns NotApplicable/Indeterminate | Fail safely per contract |
| P-08 | PDP timeout / network outage | Never fail open; audit and alert |
| P-09 | Permit with masking obligation yet masking fails | Return no raw data |
| P-10 | Step-up required when approving payment | Do not approve prior to valid reauthentication |
| P-11 | User undergoes Mover, JWT still has old role claim | Old privilege blocked within SLA window |
| P-12 | Leaver while RP session remains active | No invalid access paths remain |
| P-13 | Guest contract expired, home IdP still allows login | Receiving organization's PEP denies |
| P-14 | Service workload wrong branch/environment | Not deployed to production |
| P-15 | Cached Permit for resource A used on resource B | Never reuse decision |
| P-16 | Queue job runs after actor revoked | Re-evaluate/deny per policy |
| P-17 | Bulk export of multiple resources, one disallowed | Do not disclose out-of-scope items |
| P-18 | Calling backend directly bypassing gateway | Blocked by network/service/domain controls |
| P-19 | PEP receives forged decision from untrusted source | Reject, do not execute |
| P-20 | Policy rollout/rollback with recent Leaver | Old policy must not re-grant permissions |
| P-21 | Direct SaaS grant remains after IdP group removed | E2E detects residual permission |
| P-22 | Mandatory audit sink unavailable | Do not skip mandatory obligation per policy |
| P-23 | Duplicate request retried after timeout | No unauthorized side effects / missing idempotency |
| P-24 | Client sends forged `lifecycleStatus=ACTIVE` | PEP ignores self-asserted status |

### Distinguish three types of PASS

- **PDP decision test PASS:** engine returns the right decision for test inputs.
- **PEP integration test PASS:** application genuinely blocks or executes actions with proper outcomes and obligations.
- **JML end-to-end PASS:** after HRIS/IGA/SCIM/IdP changes, runtime access is right across **all relevant targets**, with no residual access exceeding SLA.

**Never mark `SKIPPED` as `PASS`** when the environment cannot test session revocation, tenant isolation, or service-to-service bypass. Record gaps and accountable owners explicitly.

## 24. Auditing and observability at Policy Enforcement Points

An access decision event must answer: **who requested what, where, under which policy, what outcome was applied, and why**.

Log fields worth considering:

- `requestId`, timestamp, `identityId` or service ID, issuer/client reference.
- Action, protected resource type/ID, tenant/scope, and classification where appropriate.
- PEP instance/service, PDP/policy version, decision ID, Permit/Deny/Error result.
- Reason codes/policy references (without leaking secrets or sensitive policy internals to clients).
- Required obligations and fulfillment status; step-up events if applicable.
- Related JML/SCIM/IGA events and freshness/versions of key attributes.
- Enforcement result: blocked, executed, partial, async pending, or failed.
- Correlation with resource-owner business audits and necessary exceptions/approvals.

**Never log raw access tokens, ID tokens, cookies, client secrets, passwords, private keys, or full sensitive PII** purely for debugging. Logs may record references, correlation IDs, and protected hashes/IDs per policy; restrict log read access.

### Operational metrics

| Metric | Analytical value |
| --- | --- |
| **Authorization deny rate** | Spot overly strict new rules, attacks, or misprovisioned rights |
| **PDP decision latency** | Measure evaluation time and performance impact |
| **PEP enforcement coverage** | Proportion of entrypoints/routes/jobs with verified enforcement |
| **Indeterminate/timeout rate** | PIP/PDP health and fallback requirements |
| **Stale decision rejection** | Requests rejected due to outdated policy/entitlement version |
| **JML revocation latency** | Time from Leaver/Mover event until old requests are denied at PEP |
| **Cross-tenant deny events** | Detect cross-tenant access attempts |
| **Obligation fulfillment rate** | Masking, auditing, step-up actually completed |
| **Privilege exception age** | Whether exception rights have owners and expirations |
| **Reconciliation drift** | Target rights diverging from desired state and runtime impact |

**Rising Denies are not necessarily bad.** A new policy may have just closed a vulnerability. Conversely, high Permit rates do not prove safety; analyze by resource/action/risk tier and verify actual outcomes.

## 25. Real-world scenario: Finance Mover, stale tokens, and the PEP

An enterprise runs HRIS, IAM/IGA, IdP SSO, CRM, and a Finance API. Employee **Lan** has `identityId=id-518`, starting in Sales with permission to export customer reports. Following a Mover event, Lan transfers to Finance.

### Phase A — Before Mover

HRIS records `department=Sales`. IGA assigns `SALES_AGENT`; CRM has group `sales-export`. IdP issues valid access tokens/sessions. The CRM PEP evaluates `customer:export` via PDP results and Lan's roles/scopes, permitting only when policy conditions hold.

### Phase B — Mover and new rights

HRIS emits event `sourceVersion=42` with a new effective date. IGA removes `SALES_AGENT`, grants `FINANCE_REPORT_READER`, and triggers SCIM to update SaaS groups. However, an old JWT still carries the Sales role, and CRM's Permit cache TTL hasn't expired.

**Weak PEP design:** CRM checks only JWT signature and token `roles`, permitting exports to continue even though IGA revoked the privilege.

**Controlled PEP design:** CRM checks current valid entitlement/lifecycle versions from trusted sources or uses proper cache invalidation/revocation, then denies `customer:export`. Meanwhile, the system cleans up direct grants unmanaged by SCIM and handles old sessions/tokens. Immediacy depends on SLA and technology—never claim SCIM success instantly invalidates every JWT.

### Phase C — Finance access

Lan calls `GET /reports/584`, belonging to legal entity VN with CONFIDENTIAL classification. The PEP verifies identity, loads server-side report metadata, and sends `report:read` to the PDP. The PDP returns Permit with obligations to mask bank account numbers and audit. The PEP returns only the masked payload within resource scope.

If Lan swaps the ID to a report from another legal entity, the PDP returns Deny or lacks Permit per policy, and the PEP withholds all data — even with a valid token and `FINANCE_REPORT_READER`.

### Phase D — Leaver

Later, Lan leaves the company. HRIS emits Leaver; IAM disables the IdP account, revokes SaaS groups/accounts via SCIM, and addresses sessions/credentials. The Finance API PEP must still check appropriate policy state, because self-contained access tokens can remain valid per `exp` post-logout. Endpoints unprotected by PEPs are uncovered by bypass testing and scheduled for remediation.

**Desired outcome:** policies do not merely look “right on paper” — they **block old operations, open only new authorized reports, and genuinely refuse access post-Leaver**. Both SCIM readback and API probes must appear in audits.

## 26. Common mistakes when designing PEPs

**Mistake 1 — “PDP returning Permit is enough.”** If the application forgets to block requests or skips obligations, the policy has no force.

**Mistake 2 — “SSO login success means permission.”** Authentication verifies credentials/sessions; authorization depends on action/resource/policy.

**Mistake 3 — “The gateway checked the role, so the backend doesn't have to.”** Gateways often lack owner/tenant/classification data; enforce object-level checks at the right checkpoint.

**Mistake 4 — “Accept every JWT with a valid signature.”** Verify audience, issuer, time bounds, token purpose, and permission state per policy.

**Mistake 5 — “If policy can't be fetched, let requests pass temporarily.”** A fail-open path can be deliberately triggered by attackers causing PDP faults.

**Mistake 6 — “Obligations are just suggestions.”** When defined as mandatory by contract, skipping masking/auditing/step-up violates policy.

**Mistake 7 — “Caching Permit by user is sufficient.”** Decisions also depend on action, resource, tenant, time, policy, and entitlement versions.

**Mistake 8 — “Just read `tenantId` from the request.”** Clients can alter request fields; the PEP must rely on resources and authoritative sources.

**Mistake 9 — “SCIM `active=false` cancels every API token.”** Deprovisioning and token lifecycles are distinct; test actual access paths.

**Mistake 10 — “Checking once before queuing a job lasts forever.”** Deferred execution may hit updated policy/JML state; recheck or use tightly scoped/expiring capabilities.

**Mistake 11 — “PEPs only apply to human employees.”** Service accounts, guests, apps, and workloads also require controlled authorization.

**Mistake 12 — “Audit logs should capture full tokens for debugging.”** Writing real credentials to logs creates a new leakage channel.

**Mistake 13 — “Policy rollback is always safe.”** Older policies might permit recently revoked permissions; rollbacks must preserve current JML requirements and risk controls.

**Mistake 14 — “Hiding action buttons is enforcement.”** UIs can be modified/bypassed; APIs or data layers must block for real.

## 27. Policy Enforcement Point implementation checklist

1. **Scope:** are all HTTP APIs, RPCs, jobs, message consumers, databases, and admin paths touching resources inventoried?
2. **Placement:** do PEPs sit at unbypassable boundaries, with clear contracts across gateway, mesh, domain, and data layers?
3. **Identity:** are principals from tokens/sessions/mTLS verified for issuer, audience, expiry, and account binding?
4. **Inputs:** are subject/action/resource/context structured, with critical fields from authoritative sources carrying provenance?
5. **RBAC/ABAC:** are roles, direct grants, scopes, tenants, resource owners, classifications, and SoD computed accurately per policy?
6. **Decision:** does the PEP allow only valid Permits and handle Deny/NotApplicable/Indeterminate/Error explicitly?
7. **Obligations:** are mandatory masking, row filtering, step-up, and audit/approval enforced at the right time?
8. **Resource-level:** are real resource IDs and every bulk/stream element verified to prevent BOLA/IDOR and cross-tenant leaks?
9. **Anti-bypass:** can backends not be called directly around checkpoints; do service-to-service and async jobs have equivalent policies?
10. **Failures and fallback:** do PDP/PIP timeouts fail safely without failing open, with approved emergency workflows?
11. **Caching:** are cache keys complete in context, TTLs appropriate, invalidated on JML/policy/resource changes, and revocation latency measured?
12. **TOCTOU:** are permissions re-evaluated for long-running tasks or when data/identity shifts between check and use?
13. **Joiner:** are pre-start or unapproved accounts blocked from early access even when accounts exist?
14. **Mover:** are old rights removed, decisions/caches updated, and stale-claim sessions/tokens handled within SLA?
15. **Leaver:** are new IdP logins locked, SCIM deprovisioned, standalone tokens/sessions/credentials handled, and PEPs blocking residual access?
16. **Guest/B2B:** can the resource organization block by contract/sponsor even if the home IdP still authenticates?
17. **Workloads:** are trusted issuer/subject/audience, environment, service owner, and scope verified for every M2M action?
18. **Policy governance:** does PAP have owners, versions, approvals, staging/shadow, canary, safe rollout, and safe rollback?
19. **Testing:** do PDP unit, PEP integration, and JML E2E suites test denies, bypasses, failover, stale caches, and SoD?
20. **Observability:** are both decisions **and actual enforcement**, risk metrics, retries/partials, and reconciliation logged without exposing secrets?

**The Policy Enforcement Point is where policies become verifiable access controls.** A strong PBAC system does not stop at a PDP computing Permit or Deny: PEPs must cover every access path, rely on trusted data, bind decisions to subject/action/resource/context, enforce obligations, and respond safely to failures, caches, or race conditions. Connected to IdP/SSO, SCIM, RBAC/ABAC, IGA, service accounts, and **Joiner–Mover–Leaver** events, PEPs help organizations achieve **the right person, right permissions, right resources, right time — and block access once no longer valid**.
