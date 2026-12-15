# What is PBAC? Policy-Based Access Control in the IAM Lifecycle

**PBAC** (*Policy-Based Access Control*) is a way of organizing **access allow or deny decisions** using **explicitly expressed, governed, and evaluated rules**. Instead of merely asking “which role does the user have?”, PBAC evaluates the specific request: **which subject** wants to perform **which action**, on **which resource**, under **which conditions**, according to the **policy in effect at that time**.

For example, an accounting employee with the `finance-approver` role still **must not self-approve** a payment they created themselves. In a PBAC model, both the “has approver role” rule and the “must not approve self-created transactions” rule can be evaluated so that the final decision is **Deny**. That same person, for another transaction belonging to the right unit and within the approval limit, can receive **Permit**.

This lesson belongs to the **PBAC** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The module studies the **Joiner–Mover–Leaver (JML) identity lifecycle**: verification, account creation, entitlement provisioning, review, and revocation upon role changes; while connecting IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access. **PBAC is the layer that connects that data and those rules into authorization decisions at the actual access point.**

> **Terminology note:** In this lesson, PBAC means *Policy-Based Access Control*. In other documentation, the same acronym is sometimes used for models emphasizing privacy or access purpose. During architecture discussions, confirm the definition rather than relying solely on the acronym.

After this lesson, you will be able to explain PBAC, distinguish it from RBAC/ABAC, describe PAP–PIP–PDP–PEP, design Permit/Deny policies based on trusted attributes, understand default deny and policy conflicts, and apply PBAC thinking to Joiner, Mover, Leaver, and machine identities.

## 1. Why are authentication or role assignment alone not enough?

A successful login indicates that the system has **authenticated** the subject according to a specific method and policy. It **does not mean** the subject is allowed to perform every function in the application.

Let's distinguish:

| Activity | Question answered | Typically involved components |
| --- | --- | --- |
| **Identity management** | Who is the subject? Is the relationship with the organization still valid? | HRIS, IAM, IdP, directory |
| **Authentication (AuthN)** | Did the subject prove their identity? | Password, MFA, passkey, IdP/SSO |
| **Authorization (AuthZ)** | Is the subject allowed to perform this action on this resource? | RBAC, ABAC, PBAC, application/API |
| **Provisioning** | Which accounts, groups, and entitlements need to be created/updated? | IAM, SCIM, API, connector |
| **Enforcement** | Is the action actually blocked or executed with the proper outcome? | API, gateway, service, database guard |
| **Audit/reconciliation** | Why is access present? Do target permissions match the expected state? | Logs, role catalog, IAM reconciliation |

**Scenario:** An employee has the `support-agent` role to look up customer profiles. They can read profiles belonging to their assigned team, but must not view account numbers of customers outside their team or perform bulk data exports. If the application only checks “does the user have the support-agent role?” without evaluating **the resource and scope**, it risks granting overly broad permissions.

PBAC makes it possible to express constraints such as “currently active”, “belongs to the right tenant”, “assigned to the customer”, “not locked by a security policy”, and “device meets requirements” within a **unified policy evaluation mechanism**. PBAC does not generate constraints on its own; humans and governance systems must define, implement, and test them.

## 2. Exact definitions: Policy, request, and decision

In PBAC, a **policy** is a set of rules specifying when access is permitted, denied, or requires additional conditions. A policy can be expressed using a policy engine's language, structured configuration, or version-controlled logic. A prose description of a regulation should not be treated as an enforced policy if the application lacks the corresponding evaluation and blocking mechanism.

A decision typically depends on four groups of data:

| Group | Meaning | Examples |
| --- | --- | --- |
| **Subject** | The principal making the request and its verified attributes | `identityId`, roles, employment status, groups, authentication level |
| **Action** | The specific operation | `document.read`, `invoice.approve`, `user.disable` |
| **Resource** | The object being accessed, along with its attributes | Invoice, owner, tenant, sensitivity classification |
| **Environment / context** | The current execution context | Timestamp, device signals, session state, risk level |

In addition, evaluation also depends on the **policy version**, approval rules, separation-of-duties constraints, and the authoritative source of each attribute.

Example of an evaluation request:

```json
{
  "subject": {
    "identityId": "iam-user-1042",
    "employmentStatus": "ACTIVE",
    "roles": ["finance-approver"],
    "organizationIds": ["org-17"],
    "authnLevel": "strong"
  },
  "action": "payment.approve",
  "resource": {
    "id": "payment-782",
    "organizationId": "org-17",
    "createdBy": "iam-user-2099",
    "amount": 25000000,
    "state": "PENDING"
  },
  "environment": {
    "managedDevice": true,
    "requestTime": "2026-12-01T03:00:00Z"
  }
}
```

**This is illustrative data, not a mandatory API contract.** In real deployments, critical fields must not be taken from JSON arbitrarily declared by the client. `createdBy` must come from the transaction management system; employment status from verified HRIS/IAM; device status from trusted signals; and evaluation time from a trusted clock.

A policy can be expressed as:

```text
PERMIT payment.approve when ALL conditions are true:
    subject.employmentStatus == ACTIVE
    AND subject has role finance-approver
    AND resource.organizationId is in subject.organizationIds
    AND resource.createdBy != subject.identityId
    AND resource.state == PENDING
    AND resource.amount <= subject.approvalLimit
    AND session meets authentication requirements
    AND no DENY policy applies

If required evidence is missing, do not automatically allow.
```

This is **product-neutral pseudocode**, not the official syntax of any specific engine. In a real system, data types, comparison operators, scope, sources, and behavior when fields are missing must be clearly defined.

## 3. What architecture does PBAC follow?

The PBAC architecture is commonly described using the **PAP–PIP–PDP–PEP** roles.

| Component | Full name | Responsibilities |
| --- | --- | --- |
| **PAP** | Policy Administration Point | Author, review, version, publish, and revoke policies |
| **PIP** | Policy Information Point | Provide trusted attributes from HRIS, IdP, directory, resources, and devices |
| **PDP** | Policy Decision Point | Evaluate the request against policies and data; return a decision |
| **PEP** | Policy Enforcement Point | Block or allow execution of the operation at the resource according to the decision |
| **Audit/observability** | Observability mechanism | Record requests, outcomes, policy version, and enforcement |

```mermaid
flowchart TD
    C[User / Workload] --> API[Application or API]
    API --> PEP[PEP - Enforcement Point]
    PEP --> PDP[PDP - Decision Point]
    PAP[PAP - Approved Policies] --> PDP
    HR[HRIS / JML source] --> PIP[PIP - Attributes]
    IDP[IdP / role / session] --> PIP
    RES[Resource / tenant data] --> PIP
    DEV[Device / risk signals] --> PIP
    PIP --> PDP
    PDP -->|Decision, obligations| PEP
    PEP --> CHOICE{Valid Permit?}
    CHOICE -- Yes --> ALLOW[Execute permitted action]
    CHOICE -- No --> DENY[Deny]
    ALLOW --> AUDIT[Audit / Metrics]
    DENY --> AUDIT
```

**The PDP decides, but the PEP is what actually blocks access.** If the policy engine returns Deny but the API does not check it—or only hides a button in the UI—a user can still call the endpoint directly.

The four roles above are **responsibility boundaries**, not necessarily four separate servers. A small application can evaluate policies in the same process. A large system can use a shared PDP or an engine library embedded in each service, with a policy distribution and version-tracking mechanism.

### 3.1. PAP: who is allowed to change the rules?

A policy can grant or revoke access broadly, so the act of **modifying policies** itself must be controlled. The PAP needs owners, reviews, approvals, versioning, testing environments, and change history. In particular, permission to modify a policy protecting `finance-admin` should not by default belong to everyone who can deploy an application.

### 3.2. PIP: which attributes are trusted?

The PIP can retrieve employment status from HRIS/IAM, roles from the IdP or entitlement governance system, resource metadata from APIs, and device posture from the device management system. **Data sources must be authoritative per attribute**; a self-asserted email or header should not be used as proof that someone is a full-time employee.

### 3.3. PDP: what do the results mean?

The PDP evaluates applicable rules, combines their results, and returns a decision. Some engines may return additional outputs such as reasons, obligations, and the policy version. The PDP must validate inputs and handle missing fields, source errors, version changes, and access protection for the policies themselves.

### 3.4. PEP: a decision only has value when enforced

The PEP can reside at an API gateway, backend service, business logic layer, or components closer to the resource. For **record-level** controls, a gateway that only sees the URL might not have enough metadata; the service that understands the resource must ensure no path bypasses the check.

## 4. Flow for evaluating and enforcing a request

```mermaid
sequenceDiagram
    participant U as User / Client
    participant API as API / PEP
    participant IDP as Token verifier / IdP
    participant PIP as Attribute sources
    participant PDP as Policy engine
    participant DB as Resource database
    U->>API: Request to read or modify resource
    API->>IDP: Verify appropriate token/session
    IDP-->>API: Trusted principal
    API->>DB: Read resource metadata
    DB-->>API: Owner, tenant, state
    API->>PDP: Subject + action + resource + context
    PDP->>PIP: Required HR/role/device attributes
    PIP-->>PDP: Attributes and freshness/version
    PDP-->>API: Decision + policyVersion + obligations
    alt Permit and all enforceable conditions met
        API->>DB: Execute permitted action
        DB-->>API: Result
        API-->>U: Return result
    else Deny or insufficient evidence
        API-->>U: Deny
    end
```

The sequence above is illustrative. In many systems, the API verifies JWTs itself or uses introspection without calling the IdP on every request; the PDP may run inside the application. What remains constant is **the trustworthiness of the principal, resource metadata, and decision enforcement**.

Pseudocode:

```text
handleApprovePayment(request):
    principal = authenticateAndValidateToken(request)
    if principal is invalid:
        return AUTHENTICATION_FAILED

    payment = loadTrustedPayment(request.paymentId)
    if payment does not exist:
        return NOT_FOUND

    context = {
        subject: trustedSubjectAttributes(principal),
        action: "payment.approve",
        resource: trustedPaymentMetadata(payment),
        environment: trustedEnvironment()
    }

    decision = evaluateApprovedPolicies(context)
    if decision.effect != PERMIT:
        auditDecision(decision, context)
        return FORBIDDEN

    if not enforceMandatoryObligations(decision):
        return FORBIDDEN

    atomically:
        recheckSecurityCriticalConditions(payment, principal)
        approveIfStillAllowed(payment, principal)

    auditDecisionAndEnforcement(decision, context)
    return APPROVED
```

**Pseudocode is not production code.** For sensitive operations, concurrent transactions and *time-of-check to time-of-use (TOCTOU)* bugs must be handled: an invoice's owner, state, or limit might change after the PDP decides but before the operation commits.

## 5. What types of decisions does PBAC return?

Some models like XACML distinguish four outcomes; specific engines may use different names or structures:

| Outcome | Conceptual meaning | Handling at the resource-protecting PEP |
| --- | --- | --- |
| **Permit** | An applicable policy allows the request | Execute only when conditions and mandatory obligations are satisfied |
| **Deny** | Policy grounds exist to refuse | Block the request |
| **NotApplicable** | No policy applies to the request | Deny by default unless another explicit allow mechanism exists |
| **Indeterminate** | Cannot conclude due to an error or missing required data | Do not turn into Permit; block or handle exceptions safely |

**Default deny** means that a request **without valid grounds for permission is not granted access**. Do not confuse “PDP timeout” with “PDP allowed”, or “no policy found” with “no restrictions”.

Examples:
- An employee has the role and right unit, with no blocking policy → may receive **Permit**.
- An employee lacks a required role or is suspended → **Deny**.
- A new action has no governing policy yet → **NotApplicable**; the PEP must handle it safely.
- An HRIS/PIP error makes Leaver status unknown → **Indeterminate** or engine error; do not default to `ACTIVE`.

### When multiple policies apply

A policy engine needs a **policy combining** rule, such as **deny-overrides**, **first-applicable**, or other algorithms per engine specification.

| Policy | Individual outcome | Explanation |
| --- | --- | --- |
| Has `finance-approver` role | Permit | Subject has approval duties |
| Invoice created by the same person | Deny | SoD conflict |
| Transaction belongs to assigned unit | Permit | Within scope |
| Account ACTIVE | Permit | Relationship has not ended |
| **Expected outcome** | **Deny** | SoD guardrail must take precedence |

Never assume that **any Permit beats every Deny**. Precedence rules must be designed and tested. Conversely, **deny-overrides** also has error/Indeterminate handling details that depend on the engine; verify exact semantics rather than relying solely on the algorithm name.

### Obligations and advice

A policy may permit access **with mandatory obligations**: for example, masking sensitive data fields, requiring additional checks, or writing special audit logs. If the PEP cannot fulfill a mandatory obligation, it must not return raw data as if the policy were satisfied. **Advice** is advisory only and must not be confused with mandatory security conditions.

## 6. How does PBAC differ from RBAC and ABAC?

**RBAC**, **ABAC**, and **PBAC** are not necessarily three mutually exclusive technologies. They emphasize different aspects:

| Model | Focus | Example | Limitation when used alone |
| --- | --- | --- | --- |
| **RBAC** | Assign permissions via roles | `finance-approver` is allowed to request `payment.approve` | Broad roles do not automatically scope every record or transaction |
| **ABAC** | Conditions on subject, action, resource, environment | Only approve payments in the same unit, below a limit | Requires trusted attribute sources and more complex policies |
| **PBAC** | Govern and evaluate access decision **policies** | Combine role, limit, SoD, HR status into Permit/Deny | Ineffective if policies are wrong, data is wrong, or PEP does not enforce |

**RBAC can be a component of PBAC.** A policy like “only admin roles may create users” is a role-based policy. **ABAC can also be a component of PBAC.** A policy like “only view customers in assigned regions” uses attributes.

A practical way to think about them:

- **RBAC** helps manage **routine functions** by job duty.
- **ABAC** describes **limits that vary by object/context**.
- **PBAC** provides a governed way to **express, distribute, evaluate, and enforce** those rules.

What matters most is **enforcing least privilege**, not picking a single model label. PBAC also does not eliminate excessive privileges if the policy itself produces an incorrect Permit.

### Combined example

A Sales employee has the `sales-agent` role (RBAC), is allowed to read customers whose `region` is in `allowedRegions` (ABAC), but is denied if employment has terminated or if the resource exceeds the login session's sensitivity level (PBAC combining the rules).

## 7. Access policy vs. provisioning policy

Distinguish the **entitlement provisioning process** from **access usage decisions**:

| Activity | Inputs | Outcome |
| --- | --- | --- |
| **Provisioning** | HR events, approvals, role catalog | Create accounts, groups, entitlements in IdP/applications |
| **PBAC decision** | Subject, action, resource, context, policy | Permit/Deny or equivalent status |
| **Enforcement** | Decision and specific request | API executes or blocks the operation |
| **Reconciliation** | Desired vs. observed vs. effective access | Detect and remediate missing/excess permissions and residual paths |

An account may already have been granted the `report-reader` role via SCIM, yet PBAC still denies a report outside the user's tenant. Conversely, the PDP might consider the subject eligible to read, while **the target application has not provisioned the account yet**; that is a provisioning/enforceability issue, not a successfully granted access path.

**Policy decisions do not replace SCIM. SCIM does not replace the PDP. SSO does not replace authorization.** Each component has its own boundary of responsibility.

## 8. PBAC in Joiner: establishing access at the right time

A **Joiner** is a new entrant. HRIS or an authorized source emits an event with a **stable identity ID**, relationship type, unit, role, and effective timestamp.

A combined IAM–PBAC flow:

1. Verify the source, identity, and Joiner record; do not link solely by full name/email.
2. Provision the user in the IdP and applications when policy allows, potentially pre-staging before the start date.
3. Assign baseline roles/entitlements per role catalog and approvals.
4. Enroll authentication methods appropriate for the resources to be accessed.
5. PBAC checks **effective status**, role, resource scope, and context **each time a protected action is performed**.
6. Reconcile permissions across the IdP, applications, and APIs.

Examples:

| Joiner state | Request | Expected PBAC outcome |
| --- | --- | --- |
| Account pre-staged, start date in the future | Read internal customer | Deny |
| Started, no approved CRM access yet | Read customer | Deny |
| ACTIVE, appropriate role, right region | Read assigned customer | May Permit |
| ACTIVE, has role but customer in another region | Read customer in different region | Deny |

**Having an account is not sufficient for access.** PBAC helps prevent situations where an account is created early before business permissions reach their effective time.

## 9. PBAC in Mover: a new role must remove old permissions

**Mover** occurs when an employee changes department, project, level, manager, or work status. If an organization only **adds new roles** without revoking old permissions, it easily suffers from *privilege creep*.

Example: An moves from Sales to Audit:

| Data | Before Mover | After Mover |
| --- | --- | --- |
| Sales role | Yes | Must end if no longer justified |
| Audit role | No | Yes if approved |
| CRM read access | Within Sales region | Only if another valid relationship remains |
| Audit report read access | No | Per assigned scope |
| Account status | ACTIVE | Remains ACTIVE; no need to delete identity |

PBAC can **Deny modifying customers** as soon as authoritative policy/permissions change, while provisioning continues syncing target groups and entitlements.

A common pitfall is **stale tokens or caches**: an access token issued before Mover may still contain the Sales role. If the API only reads old claims without a current-state check mechanism, improper access can continue. For sensitive permissions, a strategy of **short TTL, invalidation, introspection, session review, or target state checking** is needed depending on architecture and revocation requirements.

### Separation of Duties (SoD)

When An moves from a payment-creation role to an approval role, PBAC must evaluate both the **new role** and the transaction's **creator history**. Even if the creator role has been revoked, An still must not self-approve transactions they previously created if SoD policy forbids it.

## 10. PBAC in Leaver: denying access after a relationship ends

**Leaver** is the situation where a user leaves the organization or a specific access relationship expires. The IAM system must block login capability and revoke entitlements based on an authoritative event; PBAC adds an **access-time permission check**.

1. Receive the Leaver event, verify identity and `effectiveAt`.
2. Disable the account or block login at the IdP/directory.
3. Revoke roles, groups, app permissions, and target accounts via SCIM/API or equivalent workflow.
4. Evaluate sessions, refresh tokens, access tokens, and local login paths.
5. PBAC on sensitive APIs must check subject status and deny if the required relationship has ended.
6. Reconcile actual state and raise alerts for unverified targets.

**A Leaver status change in HR does not automatically reach every PEP instantaneously.** If an API uses cached attributes or unexpired tokens, a policy that is correct on paper may still not be applied. The design must provide **practical revocation mechanisms and timeframes**, especially for administrative permissions or sensitive data.

### One person with multiple relationships

An employee might simultaneously be a project partner or own a service identity. When one relationship terminates, **permissions originating from that relationship** must be revoked, while other permissions are reviewed per policy. Do not assume every technical identity of systems operated by the departing person must be deleted, nor allow another active relationship to keep privileges from the ended contract alive.

### Rehire

When someone returns to work, the subject must be verified through a trusted source and permissions recalculated for the new position. PBAC must use **current state and policies**, not automatically restore old roles, exceptions, or sessions merely because username/email matches.

## 11. Where do IdP, OAuth/OIDC, SSO, and SCIM fit?

In a common architecture:

```mermaid
flowchart LR
    HR[HRIS / lifecycle events] --> IAM[IAM / identity governance]
    IAM --> IDP[IdP / SSO]
    IAM --> SCIM[SCIM / Provisioning]
    SCIM --> APP[Target application]
    U[User] --> IDP
    IDP -->|AuthN and token| APP
    APP --> PEP[PEP / API]
    PEP --> PDP[PBAC / PDP]
    IAM -->|Role / status| PIP[Trusted PIP]
    APP -->|Resource metadata| PIP
    PIP --> PDP
    PDP --> PEP
```

- **IdP/SSO:** proves identity and login context; does not decide every record-level permission.
- **OAuth access token:** supports API calls per granted permissions; the API must still check issuer, audience, expiration, scope/role, and resource.
- **OIDC ID token:** conveys authentication results to the Relying Party; **should not be used as an API access token**.
- **SCIM:** manages users/groups and attributes across systems; does not automatically enforce PBAC policies at every API.
- **PBAC/PDP/PEP:** decides and enforces access for specific action–resource pairs based on trusted data.

A token with scope `orders.read` does not by default permit reading orders from every branch. **Resource and tenant scope must still be checked at the PEP/API.**

## 12. PBAC for workloads and service accounts

Not every subject is human. **Service principals, workload identities, and OAuth client credentials** can also call APIs under an application identity.

For example, `report-sync-prod` uses the Client Credentials Grant to write automated reports. PBAC should evaluate:

| Attribute | Suggested policy |
| --- | --- |
| Workload identity | Trusted client/service principal identifier |
| API and action | Only `report.write`, not `admin.all` |
| Environment | Production only when the production workload is approved |
| Tenant and resource | Only `org-17` data or granted scope |
| Credential status | Token/credential still valid and not revoked |
| Owner | Responsible team and review cycle exist |
| Decommission | Stop granting access and revoke credentials when workload is retired |

**Do not use a high-privilege application-only token to bypass the end user's permissions.** If an employee asks a backend to perform an operation, the backend must check the employee's permission for that business action, even if the backend itself holds broader API privileges. This flaw is commonly described as **confused deputy**.

When an employee who owns a system leaves, **transfer ownership and rotate secrets they may have known**, while ensuring necessary workloads continue operating safely. Do not consider deleting that person's user account sufficient to revoke machine credentials.

## 13. Which policy takes precedence and how does it change?

PBAC is only safe if policies have their own **governance lifecycle**:

1. **Proposal:** describe business purpose, owner, resource types, and risks.
2. **Design:** write conditions, effective period, data sources, exceptions, guardrails, and behavior when attributes are missing.
3. **Review/approval:** verify least privilege, SoD, privacy, and risk of broad grants.
4. **Testing:** Permit cases, Deny cases, missing data, conflicts, cross-tenant, and JML.
5. **Versioning:** record history, effective timestamps, change actor, and approval source.
6. **Deployment:** distribute policies to embedded/central PDPs and verify the active version.
7. **Monitoring:** measure unusual Deny rates, engine errors, latency, and permission drift.
8. **Review/retirement:** remove policies that are no longer justified; maintain safe rollback or compensating controls.

### Changing a policy is also a privileged action

If a user can modify a rule from “view only own reports” to “view entire tenant”, they can escalate privileges without being granted another role in the application. Therefore, **PAP admin permissions, policy publishing, and PDP key/credential management** must all follow privileged access controls and auditing.

### Emergency exceptions (break-glass)

When a system needs emergency access, an **approved exception path** can be created, bounded by identity, action, resource, duration, and authentication level, with monitoring. Do not **turn off all Deny policies** simply because PDP/PIP encountered an error; that is dangerous fail-open behavior.

## 14. Common PBAC design risks

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Trusting self-asserted client attributes | Attackers spoof tenant, role, device status | Data from PIP/verified sources |
| Checking roles only in the UI | APIs can be called directly | Backend/API PEP on all sensitive paths |
| No object-level checks | Access to wrong record or tenant | Policies bound to actual resource |
| Default Permit when no rule matches | New APIs may be left open | Default deny |
| Allow through on PDP timeout | Service outage becomes a vulnerability | Fail closed or controlled emergency mode |
| Any Permit beats every Deny | SoD and Leaver guardrails bypassed | Clear combining rules, conflict tests |
| Token/attribute cache too long | Residual Mover/Leaver access | TTL, invalidation, risk-based evaluation |
| Policies changed without review | Unintended broad grants | PAP, versioning, approval, automated tests |
| Logging only PDP, not PEP | Cannot prove requests were blocked | Audit both decision and enforcement |
| Logging tokens/PII in decision logs | Leakage of credentials or personal data | Redaction, log access control, retention |
| Unprotected policy editor | Users alter rules to escalate privileges | Least privilege and audit for PAP |
| One PEP bypassed in the system | Unchecked access path exists | Endpoint testing and enforcement architecture review |

### What must a policy decision cache be keyed on?

Do not cache Permit by `userId` alone. A person may be allowed to read document A but not B. Cache keys, if used, must account for **subject, action, resource, tenant, policy version, and relevant attributes/context**. For fast-changing states (Leaver, privileged access, device risk), **Permit sometimes should not be cached for long**.

For example, a Permit decision at 09:00 may no longer be valid at 09:01 when access is revoked. TTL is no safety guarantee if emergency blocking must take effect immediately. Applications must have mechanisms matching the revocation SLA of each resource class.

## 15. Evaluating outcomes: desired, observed, and effective access

Using PBAC does not eliminate the need for **reconciliation**:

- **Desired state:** access and conditions that should be permitted per HR, policy, roles, approvals, and effective time.
- **Observed state:** actual user, group, role, session/token, or configuration state in each target system.
- **Effective access:** actions a subject can **actually perform** after policies are applied by PEPs.

Suppose HR emitted a Leaver event. IAM sets `account.disabled=true`, yet FinanceApp still has a local session and an API without a PEP. Desired state is **no access**, but effective access may still exist. Residual access paths must be detected and remediated, rather than relying solely on “sync successful” messages.

A PBAC system can have accurate policies yet have an **unupdated PIP**, a **stale PDP cache**, or a **bypassed PEP**. End-to-end verification is therefore required, especially after Mover/Leaver events.

## 16. Comprehensive scenario: Finance employee changes role then leaves

Suppose employee **An** has stable identity ID `iam-user-1042`, logs in via IdP/SSO, and uses FinanceApp. The system manages permissions via RBAC and adds PBAC policies for limits, SoD, tenant, and JML status.

| Time | Event | Policy data | Expected access outcome |
| --- | --- | --- | --- |
| **Pre-Joiner** | Account staged, start date in the future | `effectiveAt` not reached | Business Deny |
| **Joiner ACTIVE** | An has finance approver role | Valid role, tenant, limit, auth context | Permit for valid transactions |
| **SoD violation** | An tries to approve self-created transaction | `createdBy == identityId` | Deny |
| **Mover** | An moves to Audit | Approval role ends, report-reader role starts | Deny `payment.approve`, Permit scoped report read |
| **Leaver** | Employment ends at 17:00 | New status and `effectiveAt` | Deny actions based on ended relationship |
| **Rehire** | An returns in another role | HR verifies new relationship, new roles | Recompute from scratch; do not restore old approval rights |

### Failure A: stale claims in token

The IdP removed the approval role upon Mover, yet FinanceApp holds a previously issued token. If the API trusts stale claims blindly, it may still return Permit. This must combine **freshness, TTL, session/token controls**, and current-state checks per policy.

### Failure B: SoD checked only at role assignment

An previously created a transaction and then moved into an approval role. Even though An no longer holds the Maker role, An could try to self-approve the old transaction. **Resource-level SoD** must continue checking `createdBy`.

### Failure C: policy is right, but an endpoint skips the PDP

`POST /payments/782/approve` checks PBAC, but another batch endpoint updates the same status without a PEP. An attacker or unauthorized user can exploit the batch path. **Coverage review** across all execution paths—not just standard UI flows—is necessary.

### Failure D: Leaver sent only to SCIM

The connector returns success, yet the SaaS app still has an active logged-in session and the API has not revoked tokens. **Reconciliation must verify effective access**, including sessions and local accounts outside the IdP.

## 17. Auditing policy decisions

PBAC logs should answer **who requested**, **what action/resource**, **which policy version**, **what decision**, and **how the PEP enforced it**.

Example **illustrative audit schema**:

```yaml
decisionId: pbac-dec-2048
identityId: iam-user-1042
actorType: human
action: payment.approve
resourceRef: payment-782
tenantRef: org-17
policyVersion: finance-authz-v12
decision: DENY
reasonCodes:
  - SOD_SELF_APPROVAL
evaluatedAt: "2026-12-01T03:00:00Z"
enforcement: BLOCKED
pepService: finance-api
correlationId: request-c72a
```

Do not dump **passwords, ID/access/refresh tokens, client secrets, session cookies, full HR records, or sensitive transaction payloads** into logs. Reason codes and resource references can be used for investigations; log read permissions and retention periods must be restricted.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Permit/Deny ratio by action | Spot abnormal shifts |
| NotApplicable/Indeterminate | Detect missing policies or PIP failures |
| PDP p95/p99 and timeout rate | Track performance and availability |
| PEP coverage | Proportion of APIs/execution paths with controls attached |
| Mover/Leaver revocation latency | Measure residual access |
| Policy version drift | PDPs/apps running inconsistent rules |
| Blocked SoD violations | Effectiveness of business guardrails |
| Overdue exceptions | Temporary access at risk of becoming permanent |

Do not conclude safety solely from a **high Deny rate**. A system that fails to call the PDP may have very few Denies yet be dangerous; a buggy policy denying all Joiners is also not a success.

## 18. PBAC testing and implementation checklist

### Minimum test matrix

| Scenario | Expected outcome |
| --- | --- |
| Active user with valid role, tenant, and resource | Permit within exact scope |
| User has role but wrong tenant | Deny |
| User has role but attempts self-approval | Deny due to SoD |
| Joiner before `effectiveAt` | Deny |
| Mover lost old role but token still holds old claim | Prevent use of revoked permission per policy |
| Leaver disabled at IdP but still holds SaaS session | Flag incomplete and block/reconcile access path |
| PIP fails to return required attribute | Do not fail open |
| No policy applies | Default deny per design |
| PDP returns Permit but PEP cannot fulfill obligation | Do not execute unsafe action |
| Same request routed through another endpoint | Same guardrails enforced |
| Application-only workload token | Only actions/scopes granted to the workload |
| New policy changes many decisions | Test/shadow evaluation and approval before rollout |

### Design checklist

1. Are **subject, action, resource, and environment** precisely defined for every sensitive request?
2. Are **authentication, provisioning, and authorization** clearly separated?
3. Do **PAP, PIP, PDP, and PEP** have clear owners and responsibilities?
4. Do policies use **trusted** attributes rather than self-asserted caller data?
5. Are **default deny** and handling for errors, NotApplicable, and Indeterminate in place?
6. Are SoD, tenant isolation, and JML status enforced before ordinary Permits?
7. Do PEPs protect every endpoint, including batch APIs and direct access paths?
8. Are **policy versioning, approvals, reviews, and rollbacks** governed, and policy editors protected?
9. Do claims/tokens and caches have freshness limits matching Mover/Leaver requirements?
10. Do IdP, SSO, SCIM, RBAC/ABAC, and applications have clear reconciliation mechanisms?
11. For workloads, are machine principals, owners, scopes, and decommissioning handled separately?
12. Are both **decisions and enforcement** logged without exposing secrets or personal data?
13. Are both policies and **effective access** tested across JML state transitions?

## 19. Self-check questions

**Question 1.** How does PBAC differ from checking a static role?

**Answer:** PBAC evaluates **policies for a specific request**, potentially combining roles (RBAC), resource/context attributes (ABAC), JML status, and SoD. A role is only one piece of evidence among many.

**Question 2.** The IdP has already verified MFA successfully. Can policy decisions be skipped when calling the API?

**Answer:** No. MFA proves authentication context; it does not grant permissions across all resources. The API must still evaluate authorization.

**Question 3.** The PDP returns Deny, yet the API still updates the invoice. Where is the fault?

**Answer:** The PEP or an execution path **failed to block** the action. A policy is only effective when the enforcement point obeys the decision.

**Question 4.** If the PIP cannot read employment status, can we treat the user as ACTIVE to avoid disruption?

**Answer:** No. Missing required data is an error/Indeterminate; it must be handled safely and never turned into a Permit, except via a separately designed and controlled exception path.

**Question 5.** Mover removed the role in the IdP, so why might access still remain in the application?

**Answer:** Possible causes include stale tokens, sessions, caches, directly assigned permissions, or incomplete synchronization. Effective access must be reconciled and verified.

**Question 6.** A policy grants Permit but requires masking the bank account number; the PEP fails to mask it. Should the data be returned?

**Answer:** Not if masking is a **mandatory obligation**. It must be denied or handled via an approved security fallback, never by skipping the obligation.

**Question 7.** Does deleting a departing user's role mean access tokens and workload credentials have been revoked?

**Answer:** No. Role assignments, sessions/tokens, and machine identity credentials have distinct lifecycles that must be handled and verified separately.

## Conclusion

**PBAC — Policy-Based Access Control — is an approach to making access decisions based on explicit policies, trusted data sources, and resource-side enforcement.** It does not wholly replace RBAC or ABAC; instead, it can **combine roles, attributes, identity status, resource conditions, and guardrails** to produce context-aware decisions. The **PAP–PIP–PDP–PEP** architecture separates policy governance, data, decisions, and enforcement points; **default deny, error handling, SoD, auditing, and reconciliation** help curb improper grants. Across **Joiner–Mover–Leaver**, PBAC helps block access before the effective start date, strip old permissions upon role changes, and reduce **residual access** after departure — provided policies stay current and PEPs genuinely enforce them.
