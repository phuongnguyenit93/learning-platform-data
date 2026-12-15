# Policy Decision in Authorization: Deciding Whether to Permit or Deny Access

A **policy decision** is the result of evaluating **a specific access request** against authorization policies. The system must answer: **which subject** is requesting **what action**, on **which resource**, in **what context**, and whether there is sufficient basis to **allow (Permit)** or **reject (Deny)**? This is the core step of **Authorization**: determining whether an already-authenticated request is actually permitted to execute.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, policy decisions connect authoritative identity data, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and the **Joiner–Mover–Leaver (JML)** lifecycle. A person's permissions can change from onboarding to department transfer to departure; therefore, a secure access decision must never rely solely on whether the person **previously logged in successfully** or **once held a role**.

After this lesson, you will be able to distinguish authentication from authorization; describe the **PDP, PEP, PIP, and PAP** components; design decision inputs using subject–action–resource–environment; understand Permit, Deny, NotApplicable, and Indeterminate outcomes; handle policy conflicts, stale data, and attribute source failures; test decisions across Joiner–Mover–Leaver; and build audit evidence.

## 1. Policy Decision Is Not Authentication

**Authentication** verifies the identity of the person or application making the request. **Authorization** decides which actions they are permitted to perform. The two are related, but neither replaces the other.

| Question | Related Mechanism | Example |
| --- | --- | --- |
| **Who is requesting?** | IdP/SSO, MFA, OIDC, and workload authentication | Account `iam-user-1042` logs in via IdP |
| **What does the subject want to do?** | API/application request: action, resource | `approve` transaction `payment-782` |
| **Is the subject permitted?** | Policy decision via RBAC/ABAC, SoD, JML state | Only approvers may approve transactions in their assigned org |
| **Where is the outcome enforced?** | Policy Enforcement Point, API, or resource service | API refuses to return results unless the decision is a valid Permit |
| **Is there evidence?** | Audit, trace, policy version, data used | Recording decision ID, policy version, and outcome |

For example, employee An logs in using a passkey or password + MFA. That proves the authentication session satisfies IdP policy, **not that An is allowed to approve every payment**. The finance application must further evaluate approval role, organizational scope, transaction limit, and **Separation of Duties (SoD)**.

A **validly signed OAuth token** is likewise not a blanket decision for all resources: the API must verify that the token is intended for it, that scopes/roles have the right meaning, and that policies on the **specific action and object** pass. An OIDC ID token primarily serves authentication at the Relying Party and must not be used as an API access token.

## 2. What Data Does a Policy Decision Need?

A commonly used conceptual model is **subject–action–resource–environment**:

| Input Group | Meaning | Illustrative Example |
| --- | --- | --- |
| **Subject** | Identity and trusted attributes of the subject | `identityId`, HR status, roles, unit, authentication level |
| **Action** | Specific operation being requested | `document.read`, `payment.approve`, `user.disable` |
| **Resource** | Target object and its attributes | Document ID, tenant, owner, sensitivity, resource state |
| **Environment** | Context used by policy | Timestamp, device posture, risk signals, network, access session |
| **Policy context** | Version, exceptions/approvals, and policy configuration | `policyVersion`, temporary grant expiry, SoD constraints |

When designing a policy decision, start from **a sufficiently specific request** rather than a vague question like "does this person have admin rights?". The same person might be allowed to read documents in department A while denied documents in B; allowed to edit a draft while forbidden from self-approving a document they created.

Example policy evaluation request:

```json
{
  "subject": {
    "identityId": "iam-user-1042",
    "employmentStatus": "ACTIVE",
    "roles": ["finance-approver"],
    "allowedOrgIds": ["org-17"],
    "authenticationLevel": "strong"
  },
  "action": "payment.approve",
  "resource": {
    "type": "payment",
    "id": "payment-782",
    "orgId": "org-17",
    "amount": 25000000,
    "createdBy": "iam-user-2099"
  },
  "environment": {
    "deviceManaged": true,
    "requestTime": "2026-12-01T02:10:00Z"
  }
}
```

The values above **only illustrate data structure**, not a specific product's API contract. In a real application, `employmentStatus`, `roles`, `deviceManaged`, and `createdBy` must be fetched or verified from **trusted sources**, never sent by an HTTP client and trusted unconditionally. `requestTime` must also come from the evaluating system's authoritative clock rather than a requester-supplied timestamp used to bypass expiration limits.

## 3. The PAP – PIP – PDP – PEP Architecture

An authorization architecture typically uses four roles:

- **Policy Administration Point (PAP):** where policies are authored, approved, versioned, and published.
- **Policy Information Point (PIP):** where attributes needed for decisions are supplied, such as HRIS, directory, IdP, resource database, device posture, and approvals.
- **Policy Decision Point (PDP):** the component that **evaluates policies** and returns a decision for a request.
- **Policy Enforcement Point (PEP):** the component that **enforces** the outcome by allowing or blocking the operation at the appropriate API, application, or gateway.

```mermaid
flowchart TD
    U[User / Workload] --> API[API or application]
    API --> PEP[PEP - Check before action]
    PEP --> PDP[PDP - Evaluate policy]
    PAP[PAP - Approved policies] --> PDP
    HR[HRIS / JML status] --> PIP[PIP - Trusted attributes]
    IDP[IdP / group / role] --> PIP
    RES[Resource metadata / tenant] --> PIP
    DEV[Device / risk / approval] --> PIP
    PIP --> PDP
    PDP -->|Decision + obligations| PEP
    PEP --> DEC{Valid Permit?}
    DEC -- Yes --> ALLOW[Execute action within permitted scope]
    DEC -- No --> DENY[Deny and record]
    ALLOW --> AUD[Audit / monitoring]
    DENY --> AUD
```

**The PDP makes the decision; the PEP must enforce it.** If the PDP returns Deny yet the API still updates data, the policy has no real effect. If the system only hides the "Approve" button in the UI while `POST /payments/{id}/approve` performs no permission check, users can still call the API directly.

These roles do not have to be deployed as four separate products. A small application can host the PDP in-process with the API and place the PEP in the service layer; a large enterprise might use a shared PDP service. **Separation of responsibilities** is what matters: policies have a governed source, attributes have trusted sources, decisions are verified, and operations are blocked in the right place.

### Centralized PDP vs. Embedded PDP

| Option | Strengths | Challenges to Solve |
| --- | --- | --- |
| **Centralized PDP** | Easy policy governance/auditing across many applications | Network latency, availability, caching, partitioning, and handling decision-service failures |
| **Embedded PDP in service** | Decisions close to resources, reduced round-trips | Policy distribution, version consistency, and decision observability across services |
| **Hybrid** | Central guardrails combined with local resource-specific policies | Clearly defining deny precedence, enforcement responsibility, and evaluation order |

**No single architecture fits all systems.** For record-level data permissions, a PEP inside the resource-aware service is usually necessary even when a gateway has already validated the access token.

## 4. Evaluation Outcomes: Permit, Deny, NotApplicable, Indeterminate

In some policy engine models, such as the conceptual XACML model, decisions can include:

| Outcome | Meaning | How PEP Should Handle Protected Resources |
| --- | --- | --- |
| **Permit** | Relevant policies allow the request, subject to applicable conditions/obligations | Execute only if the decision is valid and enforcement conditions are satisfied |
| **Deny** | Policies determine the request is not allowed | Reject |
| **NotApplicable** | No evaluated policy applies to the request | Deny by default unless another explicitly designed allow mechanism exists |
| **Indeterminate** | Cannot decide properly due to error, missing attribute, type mismatch, or inconclusive evaluation | Do not convert to Permit; deny or use an approved exception workflow |

**Not every product returns exactly these four values.** A simple policy engine might return only a boolean and an error; another might have multiple Indeterminate variants. The purpose of distinguishing them is to avoid **treating missing data or no matching rule as permitted**.

Examples:

- Subject lacks `finance-approver` → **Deny** if the rule requires that role.
- Valid subject requests an action not managed by this policy set → **NotApplicable**; the PEP needs an appropriate default policy.
- Unable to read `employmentStatus` from the required source → **Indeterminate**, do not assume `ACTIVE`.
- Subject has the role, belongs to the right org, transaction is within limit, and no SoD violation exists → may be **Permit** if no other blocking conditions apply.

### Principle of Deny by Default

For protected resources, designs should apply **default deny**: never grant access merely because a rule is missing, an attribute is absent, or the PDP failed. However, separate **security decisions** from **operational recovery procedures**. If the PDP is unavailable, an approved emergency (*break-glass*) path may be needed with strong authentication, scoped/time-limited access, and auditing; **never automatically let all requests through** just to reduce service errors.

## 5. RBAC, ABAC, and Additional Conditions

### 5.1. RBAC: From Roles to Permissions

**Role-Based Access Control (RBAC)** relies on roles such as `sales-agent`, `finance-approver`, or `support-reader`. A decision can start by checking whether the subject holds a role appropriate for the action.

```text
PERMIT payment.approve if:
    subject has role "finance-approver"

DENY if:
    subject lacks matching role
```

This rule is **not safe enough for production**: it does not check account status, organization bounds, separation of duties, approval limits, or context. In particular, an IdP group named `finance-approver` does not guarantee the application policy has correctly mapped it to an approval permission.

### 5.2. ABAC: Adding Attributes and Resources

**Attribute-Based Access Control (ABAC)** evaluates attributes of the subject, resource, action, and environment. Example:

```text
PERMIT payment.approve when all hold:
    subject.employmentStatus == ACTIVE
    AND subject.hasRole("finance-approver")
    AND resource.orgId in subject.allowedOrgIds
    AND resource.createdBy != subject.identityId
    AND resource.amount <= subject.approvalLimit
    AND subject.authenticationLevel satisfies policy
    AND environment.deviceTrusted == true
    AND no active deny/SoD applies
```

This is **policy pseudocode**, not standard syntax for OPA, XACML, Cedar, or any specific IdP. In real implementations, `approvalLimit`, `deviceTrusted`, and other conditions need deterministic semantics; when an attribute is absent or untrusted, the policy must behave explicitly rather than picking the "most convenient" value.

### 5.3. RBAC and ABAC Complement Each Other

RBAC helps manage permission bundles by job function. ABAC narrows scope using mutable attributes without creating thousands of roles:

- Role `sales-agent` enables using the view-customer function.
- Attribute `allowedRegions` restricts customers to assigned regions.
- Resource `tenantId` must match the permitted tenant.
- Policy on Leaver status blocks access regardless of stale cached roles.

**Do not replace authorization checks with UI checks.** The API must verify role and scope on the **actual object being accessed**, even if a client alters an ID in the URL to try reading someone else's resource.

## 6. Policy Combining: When Multiple Rules Apply Together

A system often has multiple concurrent policies: permissive business policies, restricting tenant policies, denying SoD policies, and privileged guardrails requiring strong MFA. A clear **combining method** must be defined.

| Common Combining Method | Conceptual Semantics | Caveat |
| --- | --- | --- |
| **Deny-overrides** | If a valid policy returns Deny, Deny takes precedence under defined combining conditions | Suitable for strict guardrails, but Indeterminate must be handled per engine rules |
| **Permit-overrides** | If a policy allows under the algorithm, Permit can take precedence | Dangerous where mandatory security denies must hold absolutely |
| **First-applicable** | Applies the result of the first matching policy in order | Changing order can alter permissions; requires review/testing |
| **Only-one-applicable** | Accepts only when a single policy applies per engine rules | Useful for detecting overlapping policies; multi-match cases must be handled |
| **All-of / layered checks** | All mandatory guardrails must pass before evaluating business permissions | Clear for identity state, tenant, SoD, and risk |

Naming and combining details depend on the engine. **Never default to "if at least one Permit exists, allow"**, as that can nullify Deny policies for Leavers, tenant isolation, or separation of duties.

### Policy Conflict Example

An employee holds the `finance-approver` role, so the business rule returns Permit. However, the transaction was created by that same employee, so the SoD policy returns Deny.

| Policy | Individual Outcome | Reason |
| --- | --- | --- |
| Role `finance-approver` | Permit | Holds approver role |
| Same creator and approver | Deny | Violates SoD |
| Active account | Permit | HR/IAM records active status |
| Matching tenant | Permit | Correct org/resource |
| **Overall Decision** | **Deny** | SoD policy is a mandatory guardrail |

To ensure this outcome, design appropriate **policy combining and precedence**; do not merely write independent rules and hope the engine infers intent.

### Obligations and Advice

Some engines can additionally return:

- **Obligation:** a mandatory action the PEP must perform to apply Permit/Deny properly, such as masking sensitive fields or writing special audit logs.
- **Advice:** informational guidance, such as a user-friendly reason to display or a suggestion to step up.

If a Permit requires an obligation that the PEP **cannot enforce**, access must not be granted as though the obligation were fulfilled. Clearly define which obligations are mandatory, verify PEP support, and specify failure handling.

## 7. Request Evaluation Flow at an API

```mermaid
sequenceDiagram
    participant C as Client / User
    participant PEP as API - PEP
    participant IDP as IdP / Token verifier
    participant PDP as PDP / Policy Engine
    participant PIP as PIP / Attribute Sources
    participant DB as Resource Store
    C->>PEP: Request action on resource ID
    PEP->>IDP: Verify access token for issuer/audience/expiry
    IDP-->>PEP: Trusted subject and auth context
    PEP->>DB: Read metadata of actual resource
    DB-->>PEP: Owner, tenant, status, sensitivity
    PEP->>PDP: subject + action + resource + context
    PDP->>PIP: Needed HR, role, approval, risk attributes
    PIP-->>PDP: Sourced and timestamped attributes
    PDP-->>PEP: Decision + policy version + obligations
    alt Valid Permit and executable obligations
        PEP->>DB: Execute permitted action
        DB-->>PEP: Result
        PEP-->>C: Return scoped result
    else Deny or unable to allow safely
        PEP-->>C: Deny request
    end
```

In production, the IdP does not necessarily have to be called online on every request: an API may verify JWTs locally or introspect tokens depending on infrastructure capabilities. The key point is that **the PEP does not take roles, tenant, or `createdBy` from unverified client-supplied data**.

### Pseudocode for a PEP Integrated with a PDP

```text
handleApprovePayment(httpRequest):
    principal = authenticateAndValidateAccessToken(httpRequest)
    if principal is invalid:
        return AUTHENTICATION_FAILURE

    payment = loadPaymentById(httpRequest.path.paymentId)
    if payment does not exist:
        return RESOURCE_NOT_FOUND

    decisionRequest = {
        subject: trustedIdentityAndSession(principal),
        action: "payment.approve",
        resource: trustedPaymentMetadata(payment),
        environment: trustedRequestContext()
    }

    decision = policyEngine.evaluate(decisionRequest)
    if decision.effect != PERMIT:
        auditDecisionWithoutSecrets(decision, decisionRequest)
        return ACCESS_DENIED

    if not enforceRequiredObligations(decision.obligations):
        return ACCESS_DENIED

    atomically:
        recheckSecurityCriticalResourceState(payment)
        applyApprovalIfStillPermitted(payment, principal)

    auditDecisionWithoutSecrets(decision, decisionRequest)
    return APPROVAL_SUCCESS
```

This pseudocode **illustrates responsibilities**, not production code. A real payment system must guard against **concurrent state changes**: the transaction might be reassigned to another org, have its creator changed, have its limit raised, or already be approved right after PDP evaluation. Checking and updating critical conditions should be bound to appropriate transaction/locking/versioning mechanisms to prevent **time-of-check to time-of-use (TOCTOU)** bugs.

### Resource Server Permissions Are Not Just UI Button Checks

For example, `GET /documents/42` must verify whether **document 42** falls within the subject's scope. If it only checks that the user has scope `documents.read` and returns any requested document ID, the system can suffer from **Broken Object Level Authorization (BOLA/IDOR)**.

To mitigate risk, the PEP/API must enforce policies against the **exact resource ID, tenant, owner, and action**, not merely the route or feature name.

## 8. Attribute Sources, Trustworthiness, and Freshness Limits

A policy decision is only as trustworthy as its **input data**. For example, the rule `subject.employmentStatus == ACTIVE` is meaningless if the caller can set `ACTIVE` in the JSON request.

| Attribute | Potential Authoritative Source | Risk When Misused |
| --- | --- | --- |
| Employment relationship, start/end dates | HRIS or approved contractor management system | Leaver treated as active, or Joiner granted too early |
| `identityId` / account link | IAM/IdP reconciled with stable identifier | Wrong person matched, especially on email or username change |
| Role, entitlement, SoD | IAM governance and approved policies | Unreviewed direct grants or lingering old roles |
| Tenant, owner, resource status | Resource-managing database/service | Client swaps tenant in request to read others' data |
| Managed/compliant device | Endpoint management system or trusted signal source | Trusting self-asserted `deviceCompliant: true` header |
| Authentication level | Verified IdP/session context | Checking only if user enrolled MFA, not current session assurance |
| Time, exception expiration | Authoritative system clock and approval store | Infinite temporary access via client-supplied timestamp |

### Do Not Just Read Data — Know Whether It Is Fresh

HR confirms an employee transfer at 09:00. The IdP group updates at 09:01, yet an access token issued at 08:55 still holds the old role. If the API trusts that token until 10:00, the person can continue acting with invalidated permissions.

A policy must weigh **action sensitivity and attribute freshness**:

- Low-sensitivity data reads may accept short caching per policy.
- Administrative or transaction-approval permissions may require fresher status/entitlement checks, session step-up, or short token lifetimes.
- For urgent Leavers, the PEP/API needs a mechanism to block access appropriately rather than waiting for an old access token to expire naturally.

**No single TTL fits every resource.** Systems should define staleness limits by risk and perform reconciliation after high-impact JML events.

## 9. Policy Decisions Across Joiner–Mover–Leaver

### 9.1. Joiner — Having an Identity Does Not Mean Having Access

HR creates a new hire record, IAM provisions the user in the IdP, and creates application accounts via SCIM. Before the start date, the user may have completed MFA enrollment, yet **data access permissions** must still obey `effectiveAt` and policy.

Example:

| Joiner State | Subject and Policy Context | Decision for `crm.customer.read` |
| --- | --- | --- |
| Account prepared, start date in the future | Effective time not reached | Deny |
| Start date reached, no approved sales role yet | Missing permission basis | Deny |
| Active, has `sales-agent`, within region scope | Valid attributes, role, and resource | May Permit |
| Active, but CRM lacks account due to SCIM error | PDP might return Permit per policy, PEP/app still cannot execute | Do not report access succeeded; remediate provisioning |

**Provisioning and policy decisions differ:** provisioning creates/updates accounts or entitlements; a decision evaluates a specific request at access time. A sound system needs **both** plus end-to-end verification.

### 9.2. Mover — Remove Old Permissions, Do Not Just Add New Roles

When an employee moves from `sales-agent` to `audit-reader`, IAM recomputes entitlements and applies group changes via IdP/SCIM/API. However, if the PDP still receives the old sales role from a cache or access token, incorrect permissions may remain in effect.

Remediation steps:

1. Verify the Mover event, new role, and `effectiveAt` from an authoritative source.
2. Update policies/assignments to the new role, addressing excess rights, direct grants, and temporary exceptions.
3. Check SoD conflicts: new and old rights must not simultaneously enable policy-violating actions.
4. Adjust groups/entitlements in the IdP and applications, and set appropriate cache/session bounds.
5. Reconcile **effective permissions**, not just central group state.

**Example:** someone who previously created transactions moves to an approval role. The new-role rule may Permit, yet if that person **attempts to approve a transaction they created**, the SoD policy must still Deny. Removing the creator role today does not erase the `createdBy` history of older transactions.

### 9.3. Leaver — Disabled State Must Override Previously Granted Permissions

When a person leaves, the expectation is **no continued access to resources tied to the ended employment relationship**. Policy decisions must evaluate current status and active restrictions regardless of past role assignments.

Additional controls:

- **Block new authentication** at the IdP/directory per `effectiveAt` or valid emergency directive.
- **Deprovision** users, groups, roles, and direct permissions in SaaS or internal systems via SCIM/API and app-owner processes.
- **Revoke/bound sessions and tokens** where capable; do not treat SSO logout or IdP disabled status as proof that all old bearer tokens are invalidated.
- **Deny at enforcement points** for resources requiring current Leaver-status checks, within technological capabilities.
- **Reconcile and audit** residual access paths, with risk-based alerting.

A policy engine may return Deny when `employmentStatus=TERMINATED`, yet **if the application skips calling the PDP or fails to refresh info in an old session**, the user can still execute operations. Thus **a well-defined policy is not enough; the PEP must enforce it properly**.

### 9.4. Multiple Valid Relationships and Rehire

One person may hold a contractor, partner, or special account alongside regular employment. Ending one relationship must revoke permissions derived from that relationship, while handling remaining valid independent permissions requires policy and careful verification. Do not use a simplistic `employmentStatus` to assume all accounts are disabled in every case; conversely, never allow an active status to "keep alive" permissions whose basis has ended.

Upon **rehire**, the system re-verifies identity and the new relationship, computes roles from current policy, enrolls required authenticators, and **never automatically restores old privileges, sessions, or exceptions** simply because the username matches.

## 10. Decisions for Workloads, Service Accounts, and OAuth Clients

**Not every subject is human.** A service principal, workload identity, or OAuth client can call APIs without an interactive user session.

For example, a `report-sync` service uses **OAuth Client Credentials** to call a reporting API. In this case:

- The subject is the **workload identity/client principal**, not an employee.
- The API must validate the access token's issuer, audience, and granted application permissions.
- The PDP must constrain actions, environments, and resources (e.g., writing reports only for `org-17`).
- Ownership and permission scope must be governed; when the application retires, grants/credentials must be revoked.
- When a workload's administrator leaves, transfer ownership and evaluate any secrets/credentials they knew, rather than treating the service account itself as a human Leaver.

| Request | Subject Type | Decision Should Be Based On |
| --- | --- | --- |
| An reads a work report | User via OIDC/SSO | An's roles, JML state, resource scope, and auth context |
| Job `report-sync` writes summary report | Workload via client credentials | App-only grant, owner, environment, API resource, and policy |
| An asks a backend to perform a privileged operation | User calling a backend that holds an app-only token | Backend must check An's permissions, not borrow broad app privileges to bypass user limits |

The last scenario can create a **confused deputy** vulnerability: a backend API holds powerful permissions via client credentials without validating the end user's request. Policy decisions must protect both **user intent/authorization** and **technical workload permissions** per the designed architecture.

## 11. Policy Decision Caching, Consistency, and PDP Failures

Policy decisions can take time to read attributes and evaluate, so many systems use **caching**. Caching is safe only when you know how long a decision remains valid and **which data** it is bound to.

### Cache Targets and Cache Keys

A decision must not be cached solely by `userId`, because the same person has multiple actions and resources. The cache key must reflect the policy and may include:

```text
(subjectId, tenantId, action, resourceId,
 resourceVersion, authnContext, policyVersion,
 relevantAttributeVersions, applicableEnvironment)
```

This is a conceptual example, **not a mandatory formula**. If a policy depends on time, device posture, or volatile risk, long-TTL caching may be unsafe even when the fields above remain unchanged. A Permit decision at 09:00 may no longer be valid at 09:01 when an employee becomes a Leaver or a privileged role is revoked.

### Policy and State Updates

When changing roles, groups, SoD rules, or tenant policies:

1. Publish policies with controlled **versioning** and testing.
2. Distribute them to relevant PDPs or enforcement points.
3. Invalidate/refresh decision caches and attribute sources as designed.
4. Verify sensitive access paths no longer use stale decisions.
5. Record the actual policy version that processed a request to investigate discrepancies.

**Caching improves performance at the cost of revocation latency.** For urgent Leavers or administrative permissions, TTLs and invalidation capabilities must align with access-blocking requirements and compensating controls.

### When the PDP or PIP Is Unavailable

| Scenario | Risk | Safe Behavior to Design |
| --- | --- | --- |
| PDP timeout | Unknown whether Permit or Deny | Do not auto-allow; deny or apply a controlled emergency mechanism |
| HRIS/PIP returns stale data | Leaver/Mover not yet reflected | Freshness constraints and risk-based lag handling rules |
| Old Permit cache persists | Revoked permission still usable | Invalidate, shorten TTL, check active state at the API when needed |
| Policy missing a rule | Unexpected NotApplicable | Default deny, alert, and fix catalog/policy |
| Policy cannot read tenant metadata | Could access wrong tenant if condition skipped | Indeterminate/Deny; never pick a convenient default tenant |
| PEP fails to enforce obligation | Releases unmasked data or skips required audit | Do not return data as if the obligation were fulfilled |

For availability-critical systems, define **which resources have a degraded operating mode** and corresponding control limits. Never turn "needs uptime" into a default **fail open for all actions**.

## 12. Auditing Policy Decisions and Protecting Data

A decision may be right at the time yet hard to explain later without knowing the policy version, attributes, and enforcement point used. Audit logs should help answer: **who requested, with what action/resource, which policy applied, what was decided, and what the PEP did**.

Example audit record **containing no tokens or real sensitive data**:

```yaml
decisionId: authz-dec-2026-00128
identityId: iam-user-1042
actorType: human
action: payment.approve
resourceType: payment
resourceRef: payment-782
tenantRef: org-17
policyVersion: finance-policy-v12
decision: DENY
reasonCodes:
  - SOD_SELF_APPROVAL
evaluatedAt: "2026-12-01T02:10:00Z"
enforcement: BLOCKED
pepService: finance-api
correlationId: request-a4c7
```

This is an **illustrative schema**. In real environments, avoid logging **access tokens, ID tokens, refresh tokens, passwords, workload credentials**, full HR records, or sensitive financial amounts unnecessarily. If attributes must be retained to replay decisions, consider references/versions, data classification, encryption, access restrictions, and retention limits.

### Decision Trace Is Not a Raw Data Dump

A **reason code** such as `TENANT_MISMATCH`, `ROLE_NOT_PRESENT`, or `SOD_CONFLICT` aids investigation without exposing full policies and personal data to end users. Public responses can simply say "Insufficient permissions"; details belong in access-controlled operational logs.

During investigations, correlate PDP audits with **PEP enforcement logs**. A `decision=DENY` record does not prove the request was blocked if the PEP had a bug or an access path bypassed checks.

### Useful Metrics

| Metric | Meaning |
| --- | --- |
| Permit/Deny ratio by action and app | Track behavior changes and detect abnormal spikes in denials |
| Indeterminate/NotApplicable rate | Detect missing policies, schema errors, or missing attributes |
| PDP p95/p99 latency | Decision impact on API performance |
| PDP/PIP unavailability rate | Measure operational reliability and effectiveness of degraded modes |
| Time for Mover/Leaver permissions to expire at PEP | Measure actual revocation latency |
| Policy conflicts / SoD violations prevented | Evaluate business risk controls |
| Number of apps or APIs lacking a PEP | Evaluate enforcement coverage; avoid paper-only policies |
| Decisions using expired policy/attribute caches | Detect stale-data risks |
| Break-glass exceptions and overdue exceptions | Ensure emergency rights do not become permanent |

Do not judge security solely by a **high Deny rate**. A system that wrongly blocks every Joiner has many Denies yet operates poorly; conversely, few Denies when policies are never invoked creates a false sense of security. Evaluate **PEP coverage, policy correctness, data quality, and revocation effectiveness**.

## 13. End-to-End Scenario: A Decision Changing Across JML

Suppose employee `iam-user-1042` named An works in finance. The resource is transaction `payment-782` in `org-17`. The controlled function is `payment.approve`.

| Stage | Authoritative Data | Request | Expected Decision |
| --- | --- | --- | --- |
| **Joiner before start date** | Account created, `effectiveAt` in future | Approve transaction | Deny because not yet eligible |
| **Joiner after start date** | `ACTIVE`, has approver role, right org, suitable MFA | Approve transaction created by someone else, within limit | Permit if all guardrails pass |
| **During employment** | Still holds approver role | Approve transaction An created | Deny due to SoD |
| **Mover to audit** | `finance-approver` role ended; `audit-reader` active | Approve old transaction | Deny, even if old token/group has not refreshed |
| **Leaver at 17:00** | Employment relationship expired | Read or approve work resources after 17:00 | Deny per Leaver rules and related deprovisioning |
| **Rehire in new role** | HR verifies new relationship and audit role | Approve transaction | Deny because old approval role is not auto-restored |

Two critical points:

**First**, a policy engine may decide correctly on **updated attributes**, yet the application can still fail if it uses stale cached permissions or skips calling the PEP at the approval endpoint.

**Second**, a request receiving Permit at 16:59 does not mean it is allowed to complete at 17:01 after Leaver takes effect. For long-running or high-risk operations, consider **rechecking critical conditions right before commit** and designing transactions appropriately.

### Missing HR Data Scenario

If `employmentStatus` cannot be read due to an HR connector failure, the PDP **must not infer `ACTIVE`** for convenience. The system must classify the result as Indeterminate or Deny per engine semantics, apply default deny at the PEP without a valid decision, and raise an alert to fix the source. Approved emergency requests may have a controlled path, but must be strictly bounded rather than becoming indefinite exceptions.

## 14. Testing Policy Decisions Before Deployment

Tests must verify both **PDP logic and PEP enforcement capability**, not merely a boolean helper function:

| Test Case | Data or Change | Required Outcome |
| --- | --- | --- |
| Valid role, matching tenant and resource | Eligible subject, permitted action | Permit and PEP enforces exact scope |
| Wrong tenant | Resource belongs to unassigned org | Deny, even if general role is valid |
| Missing role | Subject lacks required entitlement | Deny |
| SoD conflict | Same person creates and approves transaction | Deny overrides normal Permit per designed combining |
| Account before effective date | Joiner in pre-provisioned state | Deny for unactivated resources |
| Mover loses old role | Token or cache still holds old claims | Must not continue Permitting against current state |
| Urgent Leaver | HR/security confirms termination | Block access within SLA and verify at PEP |
| Missing required attribute | PIP timeout or incomplete response | Indeterminate/Deny by design; PEP does not fail open |
| No applicable rule | New action not in policy catalog | NotApplicable leads to default deny or approved mechanism |
| Unenforceable obligation | PDP Permits, but PEP cannot mask required data | Do not return unprotected data |
| Direct API access | Client bypasses UI button | PEP still checks and denies per permissions |
| Resource transferred after check | Tenant/owner/state changes mid-transaction | Recheck/transaction prevents TOCTOU |
| App-only workload token | Client only has reporting permissions | Cannot use token to approve a human's transaction |
| Policy version mismatch | PDP A and PDP B run different versions | Detect drift, deploy consistently, and verify |

### Testing Policy Changes in Production

Before rolling out broad rule or role-mapping changes, you can:

1. Use a **policy test suite** covering Permit, Deny, NotApplicable, Indeterminate, and SoD cases.
2. Run **simulation/shadow evaluation** on protected data to see if the new policy unexpectedly alters many decisions; never let shadow results grant actual access.
3. Have changes approved by an authoritative owner and committed to version control.
4. Roll out gradually where appropriate, monitoring errors, caches, and tenant/role risks.
5. Verify enforcement outcomes at APIs, not just PDP decision counts.
6. Maintain an approved rollback/mitigation plan for faulty policies while preserving mandatory guardrails.

Do not **disable global Deny rules just because one new application breaks**. Identify the faulty rule, missing data source, or improper PEP integration and fix it at the appropriate boundary.

## 15. Policy Decision Design Checklist in IAM

1. Are **subject, action, resource, environment**, and tenant scope clearly defined for each request?
2. Are authentication/SSO, OAuth token validation, and actual API authorization distinguished?
3. Is there a **PAP** governing policies, a **PIP** supplying trusted attributes, a **PDP** evaluating, and a **PEP** enforcing?
4. Without a valid Permit, does the system apply **default deny** and clearly handle NotApplicable/Indeterminate?
5. Do SoD, tenant isolation, account status, and privileged guardrails override ordinary Permits when required?
6. Do HR, role, owner, device, and authentication-level attributes have authoritative sources, timestamps, and versions?
7. Does the API check the **specific resource**, preventing IDOR/BOLA and avoiding reliance on UI checks?
8. Do decision caches/token claims have TTL/invalidation aligned with Mover/Leaver risk?
9. Are PDP/PIP failures, graceful degradation, retries, time-limited break-glass exceptions, and auditing handled?
10. For service accounts and OAuth clients, are application-only permissions distinguished from delegated user permissions?
11. Are **decision ID, policy version, reason codes, and enforcement results** logged without leaking tokens or personal data?
12. Are both policy logic, PEP enforcement outcomes, and effective-access reconciliation tested after JML?

## 16. Self-Check Questions

**Q1.** A user signs in via SSO and passes MFA. Why might the API still return Deny?

**A:** Authentication proves who the user is; authorization must still evaluate action, resource, role, ABAC, JML state, and guardrails. Valid MFA does not mean access to every resource is valid.

**Q2.** The PDP returns Deny, yet the API still executes the command. Which component failed its responsibility?

**A:** The **PEP**, or an execution path bypassed the PEP. The PDP only issues decisions; if the enforcement point fails to block the operation, the policy does not protect the resource.

**Q3.** If the policy engine cannot read employment status, can it default to Permit so the system stays uninterrupted?

**A:** No. This is missing data or Indeterminate; protected resources must fail closed/default deny or use a controlled emergency exception rather than turning an error into access.

**Q4.** A person has the approver role but is approving a transaction they created. Is the valid role enough to Permit?

**A:** No. The SoD policy may require Deny; combining must be designed so this guardrail is not overridden by the role-based Permit rule.

**Q5.** Why is caching a Permit decision for too long dangerous during Mover or Leaver?

**A:** Roles and identity status may have become invalid while the cache keeps applying the stale decision. TTLs, invalidation, and fresh attribute checks are required based on risk.

**Q6.** Does a Client Credentials Grant issued to a workload prove an employee is allowed to approve payments?

**A:** No. An application-only token represents the workload's permissions. The backend must not use the app's elevated permissions to bypass authorization for the initiating user.

**Q7.** The policy engine returns Permit with an obligation to mask the salary field; the PEP does not support data masking. Should the raw data be returned?

**A:** No. If the obligation is mandatory and the PEP cannot enforce it, **data must not be returned as if all Permit conditions were met**.

## Conclusion

**Policy decision is the heart of Authorization**: evaluating permission for a specific request based on identity, action, resource, context, and authoritative policy. The **PAP–PIP–PDP–PEP** architecture separates rule governance, attribute supply, decision making, and enforcement. A secure model must distinguish Permit, Deny, NotApplicable, and Indeterminate; design explicit policy combining, guardrails, default deny, and obligation handling; and protect against forged inputs, stale caches, and API bypasses. When policies connect to IdP/SSO, SCIM, RBAC/ABAC, workload identity, and **Joiner–Mover–Leaver**, new rights are granted on time, old rights are blocked on role changes, and residual access is detected after termination. **A correct decision has security value only when the PEP enforces it properly and the outcome is verifiable and auditable.**
