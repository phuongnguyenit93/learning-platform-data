# What Is ABAC? Attribute-Based Access Control in IAM Identity Lifecycle

> **Chapter: ABAC.** **Attribute-Based Access Control (ABAC)** is an access control model in which the decision to permit or deny an action is computed from **attributes of the subject, resource, action, and context**, according to policies governed by the organization. ABAC is especially useful in **Identity and Access Management (IAM) lifecycle management**: a person can change department, role, project, tenant, or employment status under the **Joiner–Mover–Leaver** model; access permissions must change according to that data, independent of whether the account can still sign in.

## Learning Objectives

After completing this lesson, you will be able to:

1. Accurately state what ABAC is, explaining **subject, resource, action, environment/context attributes**, and **policy**.
2. Distinguish **authentication**, **authorization**, **identity proofing**, **provisioning**, and ABAC's place within IAM.
3. Compare ABAC with **RBAC**, understanding why the two models are typically combined rather than necessarily replacing each other.
4. Interpret an ABAC evaluation flow using **PEP, PDP, PIP, PAP**, with Permit/Deny outcomes and handling of insufficiently trusted data.
5. Construct illustrative rules for access based on **tenant, department, resource owner, sensitivity level, time bounds, and login assurance level**.
6. Connect data sources **HR–IAM–IdP–SSO–SCIM**, **Joiner–Mover–Leaver** states, and the risk of using stale attributes.
7. Identify how ABAC applies to service accounts, privileged access, testing, auditing, and reducing **residual access**.

## 1. Opening Problem: Valid Login Does Not Guarantee Authorization

Suppose an enterprise document management system has:

- **Lan** is a Finance employee permitted to view internal reports of **tenant B**.
- **Minh** is a Customer Support employee belonging to the same tenant B.
- **Chi** is a Finance employee, but belongs to **tenant A**.
- **Report R-105** belongs to tenant B, is classified as **CONFIDENTIAL**, and may only be read by people with an appropriate job scope.

Lan, Minh, and Chi can all sign in successfully via **SSO**. However, a secure system can make these decisions:

| Request | Expected Result | Why? |
| --- | --- | --- |
| Lan reads R-105, has Finance permission, right tenant, and sufficient authentication level. | **Permit** | Meets conditions under the policy. |
| Minh reads R-105, does not have Finance permission. | **Deny** | Wrong job function. |
| Chi reads R-105, belongs to tenant A. | **Deny** | Must not cross tenant boundaries. |
| Lan exports the entire report but only has read permission. | **Deny** | The export action differs from the read action. |
| Lan has left the company but still has a session cookie. | **Deny** | Lifecycle status is no longer eligible for access. |
| Service cannot read the tenant of R-105. | **Do not grant access until a valid basis exists** | Must not guess that the resource belongs to the same tenant. |

If the system only asks “Is the user logged in?”, it will not distinguish the scenarios above. **ABAC answers a more detailed question:** “Is this subject allowed to perform this action on this resource, given the current attributes and conditions?”

## 2. Definition of ABAC and Mental Formula

ABAC is a way of expressing and evaluating authorization policies using **attributes**. An attribute is meaningful information about an entity or context; for example:

- A user has **department=FINANCE** and **lifecycleStatus=ACTIVE**.
- A document has **tenantId=tenant-b** and **classification=CONFIDENTIAL**.
- The requested action is **document.read** or **document.export**.
- The current session has appropriate **authenticationAssurance** and the access time falls within project bounds.

A conceptual model:

~~~text
decision = evaluate(
    policy,
    subjectAttributes,
    actionAttributes,
    resourceAttributes,
    environmentAttributes
)

if decision == PERMIT and all required enforcement conditions hold:
    perform only the authorized operation
else:
    do not perform the protected operation
~~~

This is a **mental formula**, not a mandatory API or algorithm of a particular ABAC standard.

### Four Commonly Used Attribute Groups

| Group | Question | Examples |
| --- | --- | --- |
| **Subject attributes** | Who is requesting and what state are they in? | identityId, department, tenantId, employmentStatus, approvedProjects, businessRole. |
| **Resource/object attributes** | What characteristics does the requested object have? | document.tenantId, ownerId, projectId, classification, retentionState. |
| **Action attributes** | What operation is being requested? | read, edit, export, approve, delete, assignRole. |
| **Environment/context attributes** | Under what circumstances does the request occur? | requestedAt, session authentication level, production/staging environment, incident state. |

**Policy** is the rule that combines attributes to make a decision. ABAC does not mean merely attaching a few labels to a User is enough: the system must know **which attribute sources are trustworthy**, how to compare values, effective times, and where to enforce the result.

### Simple Policy Example

~~~text
PERMIT document.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.department == FINANCE
    AND subject.tenantId == document.tenantId
    AND "finance.read" in subject.approvedPermissions
    AND document.classification <= subject.clearanceLevel
    AND session.assurance meets document policy

OTHERWISE: DO NOT PERMIT
~~~

Classification level comparison notation only makes sense when the organization defines a **clear hierarchy**, such as PUBLIC = 0, INTERNAL = 1, CONFIDENTIAL = 2, RESTRICTED = 3. Alphabetical string ordering must not be used as sensitivity ordering.

**ABAC does not necessarily mean “every policy is dynamic down to the second.”** Attributes can come from a database, cache, or token, and permissions are only accurate within the freshness boundary guaranteed by the architecture.

## 3. Distinguishing ABAC from Authentication and Provisioning

In IAM, components collaborate with one another but are not synonymous:

| Activity | Core Question | Example |
| --- | --- | --- |
| **Identity proofing** | Is the claimed identity verified and bound to the right person? | Verifying a new employee before issuing an authenticator. |
| **Authentication** | Does the person/device prove control over the authenticator? | Signing in with a passkey or password and MFA. |
| **Authorization (ABAC/RBAC)** | Which actions may the subject perform on which resources? | Lan may read tenant B reports but may not export them. |
| **Provisioning** | Have the target account, Group, and entitlements been created/updated/revoked? | SCIM adds a User to the FinanceReader Group. |
| **Access review** | Are existing permissions still valid for business purposes? | A manager confirms that a project permission is still needed. |
| **Reconciliation** | Do actual permissions/states at targets match the desired state? | Checking whether an old Group still remains after a Mover. |

**Successful SSO is only an input to authorization.** An ID token or SAML assertion can supply an authenticated identity; that does not automatically allow the user to read every document. ABAC still must examine the action, resource, tenant, lifecycle state, and other conditions.

Conversely, a **SCIM Group** that has been updated successfully does not prove that tokens/sessions or local permissions at the application have expired. Actual state must be verified at the point of access.

## 4. ABAC vs. RBAC

**Role-Based Access Control (RBAC)** assigns permissions by role, such as FinanceViewer, SupportAgent, IdentityOperator. **ABAC** describes access conditions using attributes; a role can still serve as **an attribute** within an ABAC policy.

### Same Problem Example

Pure RBAC:

~~~text
PERMIT report.read if user has role FinanceViewer
~~~

ABAC combining role and conditions:

~~~text
PERMIT report.read if
    user has role FinanceViewer
    AND user.lifecycleStatus == ACTIVE
    AND user.tenantId == report.tenantId
    AND report.projectId in user.approvedProjectIds
    AND report.classification <= user.clearanceLevel
~~~

In practice, **RBAC can also be implemented with additional conditions**; the comparison table below describes design tendencies, not an absolute boundary between products.

| Criterion | RBAC | ABAC |
| --- | --- | --- |
| Primary basis | Assigned roles. | Attributes of subject, resource, action, context. |
| Per-tenant/project permissions | May require creating separate roles or adding conditions. | Expressed directly via relationships between attributes. |
| Changes with HR status | Usually updates role/membership. | Can include lifecycleStatus and effectiveAt in rules. |
| Explainability | Easy to state “which role the User has.” | Must explain rules, attribute values, and data sources. |
| Governance complexity | **Role explosion** can occur with many scope combinations. | **Policy/attribute complexity** can occur if sources, schemas, and rules are ungoverned. |
| Need for current data | Roles/memberships must be accurate. | Attributes and relationships must be accurate, sufficiently fresh, and trusted. |
| Suitable scenarios | Baseline functional permissions, systems with few variables. | Permissions based on resource, tenant, data, and changing context. |

### Why Do the Two Models Often Complement Each Other?

An enterprise can grant the **FinanceViewer role** via IGA and use ABAC to constrain it:

- FinanceViewer only reads documents in the **right tenant**.
- Only reads reports for **approved projects**.
- Only accesses data **matching security clearance**.
- Only performs sensitive operations when **MFA/assurance** meets policy.
- Loses access when **Leaver** takes effect, even if the role still exists in an application.

Therefore, the question “Should we choose RBAC or ABAC?” does not always have a single exclusive answer. For identity lifecycle, designs commonly use **roles as a stable grouping of conditions and attributes to control dynamic scope/exceptions**.

## 5. ABAC Evaluation Architecture: PEP, PDP, PAP, and PIP

A common architectural model divides responsibilities as follows:

| Component | Role | In an Application System |
| --- | --- | --- |
| **Policy Enforcement Point (PEP)** | Blocks/allows action execution based on the decision. | API middleware, API gateway, service, or data query. |
| **Policy Decision Point (PDP)** | Evaluates ABAC rules and returns a decision. | Policy service or in-application policy execution library. |
| **Policy Administration Point (PAP)** | Creates, approves, edits, versions, and deploys policies. | Policy governance workflow via version control/IGA/security review. |
| **Policy Information Point (PIP)** | Supplies attributes to the PDP. | IAM identity store, HR projection, resource database, IdP claims, entitlement store. |

~~~mermaid
sequenceDiagram
    actor U as User
    participant PEP as API / PEP
    participant PDP as ABAC / PDP
    participant PIP as PIP / attribute source
    participant DB as Resource DB
    U->>PEP: GET /documents/R-105
    PEP->>DB: Fetch document and trusted tenant/classification
    DB-->>PEP: Resource metadata
    PEP->>PDP: subject + action + resource + context
    PDP->>PIP: Read lifecycle, role, project, assurance
    PIP-->>PDP: Attributes, version, observation time
    PDP-->>PEP: Permit / Deny / unable to decide
    alt Valid Permit
        PEP->>DB: Read data within allowed scope
        DB-->>PEP: Appropriate data
        PEP-->>U: Controlled response
    else Deny or insufficient basis for Permit
        PEP-->>U: Do not disclose resource
    end
~~~

An implementation **does not require four separate microservices**. The PDP can be a local library and the PIP can be a controlled cache. However, logic must remain clearly separated:

- **Who decides?** PDP.
- **Who is responsible for preventing unauthorized operations?** PEP.
- **Who manages and approves policies?** PAP.
- **What data is considered truth and where is it fetched from?** PIP/authoritative sources.

**Hiding a UI button does not replace a PEP.** If the API still allows calling `DELETE /documents/R-105` directly, frontend ABAC cannot protect the resource.

## 6. How Is an ABAC Policy Written?

Conceptually, a policy can consist of:

1. **Target:** the group of requests to which the policy applies, such as the `document.read` action on a Document resource.
2. **Condition:** attribute comparisons and relationships, such as `subject.tenantId == resource.tenantId`.
3. **Effect:** intended outcome, such as Permit or Deny.
4. **Obligations/advice (if supported):** additional requirements during enforcement, such as mandatory logging or field filtering.
5. **Priority/combining:** how to combine with other policies when multiple results occur.

### Illustrative Policy Example in YAML

This is a **custom lesson format**, not the schema of SCIM, OAuth, XACML, Cedar, or Rego:

~~~yaml
policyId: finance-report-read-v1
target:
  resourceType: REPORT
  action: READ
effect: PERMIT
allOf:
  - subject.lifecycleStatus == ACTIVE
  - subject.tenantId == resource.tenantId
  - FINANCE_READER in subject.approvedRoles
  - resource.projectId in subject.approvedProjectIds
  - subject.clearanceRank >= resource.classificationRank
  - context.authenticationAssurance >= resource.requiredAssurance
obligations:
  - AUDIT_ACCESS_TO_CONFIDENTIAL_REPORT
~~~

Comparisons must be clearly defined by an engine with respect to **data types**, **missing-value handling**, **trusted sources**, and **meaning of ≥ for assurance levels**. For example, authentication levels are sometimes **attributes that cannot be ordered on a single numeric scale**, so in practice a predicate such as `meetsRequiredAuthenticationProfile(session, resource)` may be needed rather than numeric ordering.

### Explicit Deny Rules

~~~text
DENY document.* WHEN
    subject.lifecycleStatus == TERMINATED

DENY document.export WHEN
    resource.exportRestricted == true
    AND subject.hasExplicitExportApproval == false

DENY invoice.approve WHEN
    subject.identityId == invoice.createdByIdentityId
~~~

The last example illustrates **Segregation of Duties (SoD)**: the person who created an invoice may not approve it themselves. ABAC can express relationships between people and resources without creating a separate role for every invoice.

## 7. Permit, Deny, NotApplicable, and Indeterminate

An ABAC engine can have multiple result types; depending on the platform, it may use a simple boolean or richer states.

| Result | Interpretation | Safe Action at PEP |
| --- | --- | --- |
| **Permit** | An active policy allows the request with satisfied conditions. | Execute only if obligations and enforcement conditions still hold. |
| **Deny** | A policy denies the request. | Do not perform the action. |
| **NotApplicable** | No rule applies within the scope being evaluated. | Apply **default deny**, do not allow automatically. |
| **Indeterminate** | Cannot evaluate properly due to missing/untrusted attributes or policy error. | Do not grant access without basis; log error and handle per risk policy. |

**NotApplicable/Indeterminate** are familiar terms in policy models such as XACML. Not every engine returns these exact values, but architecturally one must distinguish **validly denied**, **not authorized**, and **unable to evaluate**.

### Default Deny

**Default deny (deny by default)** means an operation must not execute when there is no **valid Permit**. As a result, a new API, new resource, or new tenant is not open to everyone by default.

~~~text
function enforce(decision):
    if decision == PERMIT and mandatoryObligationsSatisfied:
        executeProtectedOperation()
    else:
        blockProtectedOperation()
~~~

**Fail closed** does not require always returning the same HTTP status code. If the User is unauthenticated, it may return 401; if authenticated but lacking permission, 403; if the PDP temporarily loses connectivity, a service error. **The invariant is that the protected operation must not execute without sufficient basis for permission.**

### What If Multiple Policies Apply?

An RBAC policy may return Permit because the user has FinanceReader, while a lifecycle policy returns Deny because the User is a Leaver. The system must choose an appropriate **combining strategy**, such as deny-overrides or mandatory hard guards evaluated before functional permissions.

Not every platform defaults to explicit Deny beating Permit. **Policy combining semantics must be defined, tested, and governed**, especially for SoD, tenant isolation, and Leaver.

## 8. Attribute Sources Determine ABAC Quality

Even a very strict rule can grant incorrect permissions if the data it receives is stale or belongs to the wrong identity.

### Authoritative Sources by Attribute

| Attribute | Typically Suitable Source | What to Verify |
| --- | --- | --- |
| **employmentStatus, startAt, endAt** | HRIS/HCM or contract source. | JML events, effective time, and version. |
| **department, jobCode, manager** | HR and authoritative org source. | Code mapping, Mover date, actual manager. |
| **identityId and account mapping** | IAM identity registry. | Uniqueness, right User/tenant. |
| **businessRole, approvedGrant** | IGA/policy/authorized approver. | Approval, SoD, time limits. |
| **subject.tenantId** | IAM and verified subscription relationship. | Do not take from client-asserted query parameters. |
| **resource.owner/tenant/classification** | System owning the resource. | Attributes read server-side and sufficiently fresh. |
| **authenticationAssurance** | Trusted IdP/session validation. | Right issuer, session, method, and freshness. |
| **device posture** | Device/endpoint management system if applicable. | Trustworthiness and data age, do not trust self-asserted headers. |
| **workload environment/owner** | Service registry, workload platform. | Deployment source, project, owner, trust. |

**No single system is always the canonical source for every attribute.** HR may own department, while the document application owns document classification and the IdP owns the session's authentication context.

### Field Ownership and Trustworthiness

For example, a request has the payload:

~~~json
{
  "subject": {
    "department": "FINANCE",
    "role": "Admin",
    "tenantId": "tenant-b"
  },
  "resourceId": "R-105"
}
~~~

If the caller fills in role or department themselves and the application trusts it immediately, an attacker can **self-assert attributes to obtain Permit**. The PEP/PDP must authenticate the subject, obtain roles from a trusted source, and obtain the resource's tenant/classification from the protected datastore.

### Stable Identifiers and Namespaces

One person can simultaneously have:

- `HRIS:EMP-2041` in HR.
- `ID-2041` in IAM.
- `idp-user-77` at the IdP.
- `scim-user-381` in a SaaS application.

These IDs are **not automatically equal**. To use an HR attribute to decide permissions for a SaaS User, there must be a verified identity/account mapping combining issuer and tenant. Email or displayName can change, collide, or be reused; do not use them as sole evidence for linking.

## 9. Value Normalization and Missing Data Handling

ABAC frequently must combine attributes from multiple sources. Without normalization, the same meaning can be treated as different; with incorrect normalization, non-equivalent attributes can be treated as identical.

| Data Type | Example Difference | How to Handle |
| --- | --- | --- |
| Department code | FINANCE, FIN, 031 | Use a versioned mapping table with an owner. |
| Time representation | 08:00 +07:00 and 01:00 UTC | Compare at the same instant; consider business effective time. |
| Project list | [A, B] and [B, A] | Compare as sets if semantics do not depend on order. |
| Tenant | tenant-a and tenant-b | Must not be collapsed into the same tenant. |
| Classification level | INTERNAL, CONFIDENTIAL | Use an explicit hierarchy, not alphabetical ordering. |
| Lifecycle status | TERMINATED, active=false | Apply per-application mapping; verify actual meaning. |
| Manager identifier | HR:EMP-9 and SCIM:U-66 | Resolve to the same identity before comparing. |
| Missing field | Department not returned | Do not treat as an empty string or default department. |

### Null, Absent, Empty, and Unknown

- **Absent:** the field is not in the response; may be due to projection, schema, or read permissions.
- **Null:** the source represents an unset value or cleared state per contract.
- **Empty:** an empty string/set, meaningful only when the read operation has complete information.
- **Unknown:** the value cannot be determined yet due to an error or unsynchronized source.
- **Stale:** the value looks valid but is no longer fresh enough for the decision.

For mandatory attributes like `resource.tenantId`, **unknown** should not be turned into `tenant-b` just to keep the UI working. If there is no basis to compare tenants, the safe decision is **do not allow**, while reporting the data error for recovery.

### Data Timing Matters as Much as Data Content

At minimum, one should know:

~~~text
sourceVersion     : Update version from authoritative source
sourceEffectiveAt : Time when the change takes effect
observedAt        : Time when PIP/IdP/app read the value
policyVersion     : Policy version evaluated
evaluatedAt       : Time when PDP makes the decision
~~~

For example, HR emits a Mover at 09:00, but the User's token still carries department=SUPPORT from 08:00. A valid token signature only proves the content **was issued by a trusted source at that time**, not that department is still accurate at 10:00.

## 10. ABAC in Joiner–Mover–Leaver

ABAC helps express lifecycle conditions directly in access decisions. However, whether permissions update quickly enough still depends on attribute synchronization, policies, and application state.

~~~mermaid
flowchart LR
    HR["HR / contract<br/>Joiner–Mover–Leaver"] --> IAM["IAM identity lifecycle<br/>status + role + effectiveAt"]
    IAM --> IDP["IdP/SSO<br/>authentication context"]
    IAM --> SCIM["SCIM provisioning<br/>User/Group"]
    IAM --> PIP["PIP: trusted attributes"]
    IDP --> PIP
    SCIM --> APP["Application / resource"]
    PIP --> PDP["PDP: ABAC policy"]
    APP --> PEP["PEP: check action/resource"]
    PEP <--> PDP
    PEP --> API["Execute or deny"]
~~~

### Joiner: Account Existence Is Not Enough for Permit

A User may be created in the IdP and SaaS before their start date to prepare equipment and onboarding. However, **pre-provisioning should not automatically open business permissions**.

Example:

~~~text
PERMIT onboarding.registerAuthenticator WHEN
    subject.lifecycleStatus == PENDING_ACTIVATION
    AND onboardingWindowIsApproved
    AND requiredIdentityBindingIsVerified

PERMIT business.report.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND now >= subject.startAt
    AND otherResourceAndRoleConditionsHold
~~~

The two policies must have separate action/resource scopes so onboarding permissions do not turn into permissions to view enterprise data. Real workflows may require proofing, MFA, and approvals before the account becomes ACTIVE.

### Mover: Attribute Updates Must Change Permissions

Lan transfers from Support to Finance. Before the transfer, Lan could view support tickets. Afterward, that permission must be reduced or removed, and new Finance permissions are granted only with proper approval.

| State | Attributes | Request | Expected Decision |
| --- | --- | --- | --- |
| Before Mover | department=SUPPORT, ACTIVE | ticket.read in assigned project. | Permit when conditions hold. |
| After Mover | department=FINANCE, ACTIVE | ticket.read based on old Support permission. | Deny if old permission has expired. |
| After Mover | department=FINANCE, ACTIVE | report.read matching tenant. | Permit if new role/approval is effective. |
| After Mover | department=FINANCE, ACTIVE | payroll.export without approval. | Deny. |

**Do not only add new permissions.** The system must revoke old permissions, refresh attributes, and verify whether sessions/tokens/caches still retain pre-Mover results. If a User has accurate role attributes but an application cache still uses the old group, that is **residual access**.

### Leaver: Block Access Even When Credentials Remain Valid

Leaver must prevent the subject from continuing to perform operations that are no longer allowed, even if the application still holds a session or access token issued before departure.

A conceptual hard guard:

~~~text
DENY businessResources.* WHEN
    subject.lifecycleStatus == TERMINATED
    AND currentTime >= leaverEffectiveAt
~~~

For **lifecycleStatus=TERMINATED**, policy can simply deny all business access. If a few flows must remain under regulation (such as retrieving personal records after departure), they need **dedicated approved policies and channels**, not a vague application-wide exception.

**Warning:** Simply adding a Deny rule at the PDP does not automatically invalidate every already-issued JWT access token. APIs must actually enforce current rules or have appropriate token revocation/bounding mechanisms. Local sessions/credentials must also be controlled independently.

### Rehire, Suspension, and Contractors

- **Rehire:** do not automatically re-grant all roles/permissions based on the old account; verify the right identity, proofing, current contract, and current projects.
- **Suspension:** policy defines the scope of temporary Deny and restoration conditions; do not automatically treat it identically to permanent Leaver.
- **Contractor:** use endAt, sponsor, project, contract type, and approval; do not allow permissions to linger simply because a contract-end event was missed.
- **Privileged accounts:** JIT/PAM limits and session assurance must be checked alongside ACTIVE status.

## 11. How Does ABAC Combine with IdP, SSO, and SCIM?

### IdP/SSO Provides Identity and Authentication Context

In OIDC, an application can receive an **ID token** to authenticate identity per the protocol. With SAML, the application receives a verified assertion. Some claims may include department or Group, but one should not assume:

- Claims in the token are **current** values after Mover/Leaver.
- Every attribute the application needs is issued by the IdP.
- The presence of `mfa=true` means the method satisfies all phishing-resistant requirements.
- An ID token can be used like an access token to call any API.

**Authentication context** is only one input attribute group. Resources and permission decisions remain the responsibility of the application/API.

### SCIM Changes Accounts/Groups, ABAC Evaluates Actual Permissions

SCIM provides User/Group provisioning. For example, after a Mover, a connector removes Lan from the SupportAdmin Group in a SaaS app. ABAC can inspect current Group/role attributes, however:

- The SaaS app may have **direct roles** outside SCIM.
- Sessions may hold claims from before the change.
- Resource Servers may use **caches** or stored Permit decisions.
- SCIM `active=false` may not immediately revoke all access tokens/PATs.

To reduce residual access, coordinate **provisioning + policy enforcement + session/token controls + reconciliation**. Do not treat a successful SCIM command as proof that every API request will be Denied.

### A Principle for Distributed Systems

~~~text
HR/IGA determines:  what permissions should this person have, starting when?
IdP/SSO verifies:   who is authenticating, and at what assurance level?
SCIM provisions:    have accounts/Groups in the application been updated?
ABAC PDP decides:   is the subject allowed to perform the action on the current resource?
PEP enforces:       is the operation properly blocked or allowed?
Reconciliation:     do actual permissions match the desired state and policy?
~~~

## 12. End-to-End Example: Multi-Tenant Financial Documents

Design a system with resource types:

~~~text
Document:
    id
    tenantId
    projectId
    classificationRank
    ownerIdentityId
    exportRestricted

Subject:
    identityId
    lifecycleStatus
    tenantId
    approvedProjectIds
    effectivePermissions
    clearanceRank

Context:
    authenticationProfile
    sessionAge
    requestTime
~~~

### Document Read Policy

~~~text
PERMIT document.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND "document.read" in subject.effectivePermissions
    AND subject.tenantId == document.tenantId
    AND document.projectId in subject.approvedProjectIds
    AND subject.clearanceRank >= document.classificationRank
    AND authenticationProfileMeetsPolicy(context, document)
~~~

### Data Export Policy

~~~text
PERMIT document.export WHEN
    all document read conditions hold
    AND "document.export" in subject.effectivePermissions
    AND document.exportRestricted == false
    AND exportApprovalIsActive(subject, document, requestTime)
~~~

### Independent Blocking Policies

~~~text
DENY document.* WHEN
    subject.lifecycleStatus in [SUSPENDED, TERMINATED]

DENY document.* WHEN
    resource.tenantId cannot be verified
    OR subject.tenantId cannot be verified
~~~

The last example expresses the idea **do not grant access when data is insufficient**, without necessarily implementing it as a Deny rule instead of an error/Indeterminate result. Real designs must use the exact semantics of the policy engine.

### Test Decision Table

| Subject | Document | Action | Key Condition | Result |
| --- | --- | --- | --- | --- |
| Lan, ACTIVE, tenant-b, FINANCE | R-105, tenant-b, approved project | read | Sufficient role, clearance, and assurance | Permit. |
| Lan, ACTIVE, tenant-b | R-106, tenant-a | read | Wrong tenant | Deny. |
| Minh, ACTIVE, tenant-b, SUPPORT | R-105, Finance project | read | Lacks matching permission or project | Deny. |
| Lan, ACTIVE | R-105, exportRestricted=true | export | Export rule forbids | Deny. |
| Lan, TERMINATED | R-105 | read | Lifecycle guard | Deny. |
| Lan, ACTIVE | R-105 unable to read tenantId | read | Unverified resource attribute | Do not grant access, record error. |

**Core lesson:** the same User and the same resource, but a **different action**, **different attributes**, or **different time**, can lead to a different decision.

## 13. Pseudocode for Enforcing ABAC at an API

An example for a backend application, **not production code**:

~~~text
handleDocumentRequest(request):
    authn = validateAuthentication(request)
    if not authn.valid:
        return UNAUTHENTICATED

    subject = resolveIamIdentity(
        issuer = authn.issuer,
        subjectId = authn.subject,
        tenant = authn.tenant
    )
    if subject is unresolved:
        return DENY_AND_REVIEW

    document = readDocumentMetadataFromTrustedStore(request.documentId)
    if document is absent:
        return NOT_FOUND

    action = mapEndpointToBusinessAction(request.method, request.path)
    attributes = loadTrustedPolicyAttributes(
        subject,
        document,
        authn,
        requiredFreshness = riskPolicy(document, action)
    )

    if attributes.incomplete or attributes.staleBeyondPolicy:
        audit("ABAC_UNDECIDABLE", subject, action, document)
        return BLOCK_WITH_APPROPRIATE_ERROR

    decision = evaluateApprovedPolicies(
        subject = attributes.subject,
        resource = attributes.document,
        action = action,
        context = attributes.context
    )

    if decision != PERMIT:
        audit("ABAC_DENY", subject, action, document)
        return ACCESS_DENIED

    if not enforceMandatoryObligations(decision):
        return ACCESS_DENIED

    return performOperationWithResourceAndTenantChecks(
        subject,
        document,
        action
    )
~~~

### Why Verify Resources Server-Side?

A client could call:

~~~http
GET /api/documents/R-105?tenantId=tenant-b HTTP/1.1
Authorization: Bearer [REDACTED]
~~~

If the application trusts `tenantId` from the query string without checking the actual data of R-105, a user can swap the document ID and self-assert a tenant to access cross-tenant data.

**Correct approach:** fetch `document.tenantId` from the resource-owning system, then compare it against the subject's trusted tenant attribute and policy-allowed relationships. This is a layer of defense against **IDOR/BOLA** (direct resource access lacking object-level authorization checks).

### Avoiding TOCTOU Bugs

**Time-of-check to time-of-use (TOCTOU)** is the gap between checking permission and executing the change. If the document's owner or tenant changes between those two points, the old decision may no longer be valid.

For sensitive operations, consider transactions, conditional updates, or re-checking conditions before writing. Do not simply obtain Permit once and keep it valid regardless of changes to resource state.

## 14. Caches, Sessions, Tokens, and Permission Update Latency

ABAC needs data, but querying every central source on every request can introduce latency. Systems often use **caches**, **token claims**, or **attribute replicas**. This is an architectural choice with trade-offs.

### Types of Data That Can Become Stale

| Data | Why Can It Be Old? | Risk |
| --- | --- | --- |
| Department in ID/access token | Token issued before Mover. | Permissions under the old department continue to be used. |
| Group in SaaS | SCIM connector has not synced yet. | A Leaver still remains in a permission-granting Group. |
| PDP decision cache | Permit computed before project/role changed. | Resource still grants access based on old decision. |
| Device posture | Device is no longer compliant but PIP has not updated. | Allows operations based on stale assessment. |
| Resource classification | Document was just upgraded from INTERNAL to RESTRICTED. | Users lacking clearance can still view the document. |
| App-local session | RP has not received logout or does not check current permissions. | Token/session remains valid after Leaver. |

### Risk Mitigation Measures

1. Define **required freshness per resource/action type**.
2. Attach **TTL, policy version, source version, observedAt** to cached data.
3. Implement **invalidation** or update events upon Mover/Leaver/revocation.
4. For privileged actions, consider checking status/policy close to execution time.
5. Do not reuse an old Permit indefinitely just because the PDP or HR projection is failing.
6. Check **issued sessions/tokens**, rather than assuming SCIM/IdP updates suffice.
7. Measure **residual access** via testing and target readback.

**Setting a low TTL does not guarantee immediate revocation.** A JWT validated completely offline by a Resource Server can still be accepted until expiration unless the API has additional mechanisms to check Leaver status.

### Behavior When PDP/PIP Loses Connectivity

The system should return an error or deny the operation when **Permit conditions cannot be proven**, especially for sensitive operations. If a break-glass mechanism exists for production incidents, it must be a **pre-approved policy**, with scope/expiration, strong authentication, and independent auditing—not a “PDP timeout means Permit all” rule.

## 15. ABAC for Privileged Accounts and Workload Identities

### Privileged Access

For production administrative permissions, a rule may additionally require:

~~~text
PERMIT production.restart WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.hasApprovedPrivilegedGrant
    AND now is within approved JIT window
    AND resource.environment == PRODUCTION
    AND subject.tenantId == resource.tenantId
    AND session meets privileged MFA/step-up policy
~~~

This is an illustrative condition example, not configuration for a specific PAM product. **PAM/JIT** can manage short-lived grants, record sessions, and restrict operations. ABAC helps combine an admin role with environment, time, scope, and assurance level; **having an admin role does not automatically make every production request Permitted**.

### Workload/Service Accounts Do Not Directly Use Human HR Attributes

A service account can use OAuth client credentials, mTLS, certificates, or workload federation. ABAC decisions can use:

| Attribute Group | Example | Reason |
| --- | --- | --- |
| Machine subject | serviceId=payment-worker | Accurately identifies the workload. |
| Trust source | issuer=trusted-cluster-issuer | Only trusts identities from managed environments. |
| Deployment environment | production / staging | Prevents staging from calling production resources against policy. |
| Owner | team=PaymentPlatform | Accountable for governance and revocation. |
| Scope/audience | billing-api:invoice.create | Restricts services and operations. |
| Resource | queue-payment, tenant-b | Correct resource, tenant, and project. |
| Lifecycle | workloadStatus=ACTIVE | Denies when the workload is decommissioned. |

Example:

~~~text
PERMIT queue.publish WHEN
    workload.status == ACTIVE
    AND workload.environment == PRODUCTION
    AND token.audience == "payment-queue"
    AND workload.approvedQueueIds contains queue.id
    AND workload.tenantId == queue.tenantId
~~~

**An employee leaving does not mean every service account they once managed must be deleted immediately.** A new owner must be identified, personal credentials revoked, secrets rotated, and scope reviewed; if the workload itself is retired, terminate trust and machine permissions according to its own lifecycle.

## 16. Designing Safe and Operable ABAC

ABAC has strong expressive power, yet can easily become hard to govern if policies and attributes are not managed.

### Design Checklist

| Question | Required Answer |
| --- | --- |
| **Who owns the policy?** | IAM/Security and resource owner with clear accountability. |
| **Where do attributes come from?** | Source of authority per field; source, freshness, namespace. |
| **Who may modify attributes?** | Field ownership and restricted write permissions. |
| **What does each action mean?** | Business-level action dictionary, not relying arbitrarily on HTTP verbs. |
| **Where are resources fetched from?** | Server-side resource store, matching tenant and owner. |
| **Is there a default rule?** | Without a valid Permit, Deny at the PEP. |
| **How are conflicts handled?** | Tested combining semantics, hard guards, and SoD. |
| **What if data is missing?** | Do not grant access automatically; error handling and alerts. |
| **What if attributes change?** | Update events, cache/version invalidation, reconciliation. |
| **Who verifies after deployment?** | Contract tests, policy tests, audit, access review, runtime monitoring. |
| **How are exceptions handled?** | Approval, reason, scope, time-to-live, owner, and review. |

### Avoiding Overly Broad Policies

A rule like:

~~~text
PERMIT * WHEN subject.department == IT
~~~

can accidentally grant far more access than needed, especially when new actions are added. Replace it with specific sets of actions/resources, tenant/project scoping, assurance levels, and time bounds. **Least privilege** is not just granting the right role, but limiting permissions to the right data and the right timeframe.

### Policies Must Be Versioned and Tested

Manage rules similarly to software changes:

1. Author the policy, stating intent and threat model.
2. Identify the owner, data sources, and applicability scope.
3. Maintain positive/negative test suites and edge cases.
4. Review impacts on JML, tenant isolation, SoD, and privilege.
5. Deploy by version and observe outcomes.
6. Have controlled rollback; **do not restore an overly permissive policy while ignoring newly introduced risk changes**.
7. Maintain periodic access certification and reconciliation to compare policies against actual permissions.

## 17. Testing ABAC: Proving Both Permit and Deny

ABAC testing should not stop at `evaluatePolicy() == Permit`. It must prove that **the API actually allows or blocks the action at the resource level**.

### Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| ABAC-01 | ACTIVE, right role, tenant, project, classification. | Permit right action. |
| ABAC-02 | Same User, different action without permission. | Deny. |
| ABAC-03 | Same role, resource in different tenant. | Deny, no data leakage. |
| ABAC-04 | Document sensitivity raised above clearance. | Deny after change takes effect. |
| ABAC-05 | User not in approvedProjectIds. | Deny. |
| ABAC-06 | Session does not meet required assurance level. | Deny or require step-up per policy. |
| ABAC-07 | Joiner before start date, though IdP User already created. | Do not Permit business access. |
| ABAC-08 | Mover changes department and loses old permissions. | Action under old role blocked after policy deadline. |
| ABAC-09 | Leaver has old session/token. | Must not use old path for unauthorized access. |
| ABAC-10 | PIP cannot read lifecycleStatus. | Do not Permit automatically; record error state. |
| ABAC-11 | Resource lacks tenantId in trusted source. | Do not allow cross-tenant access by guessing. |
| ABAC-12 | Client self-asserts role=Admin in request. | Do not trust claims from unverified payload. |
| ABAC-13 | Resource owner changes right before write operation. | No TOCTOU bypass. |
| ABAC-14 | Both Permit policy and hard Deny apply. | Result matches approved combining semantics. |
| ABAC-15 | Batch operation accesses multiple distinct objects. | Per-resource authorization / accurate filtering logic. |
| ABAC-16 | Privileged JIT grant has expired. | Deny admin action. |
| ABAC-17 | Staging workload uses token to call production. | Deny based on trust/environment. |
| ABAC-18 | Service account decommissioned while old credentials remain. | Do not Permit operations after decommission. |
| ABAC-19 | Cached Permit from before Leaver still exists. | Must not exceed required revocation boundary. |
| ABAC-20 | PEP returns 403, yet database was modified. | Test must **FAIL** due to unauthorized side effect. |

### Illustrative Given–When–Then

~~~gherkin
Feature: ABAC respects identity lifecycle and resource attributes

  Scenario: A finance reader accesses an approved report
    Given an ACTIVE finance user belongs to tenant-b
    And report R-105 belongs to tenant-b and an approved project
    And the authentication session meets the report policy
    When the user requests document.read for R-105
    Then the PDP decides Permit
    And the PEP returns only authorized fields

  Scenario: A user cannot read across tenants
    Given an ACTIVE finance user belongs to tenant-b
    And report R-200 belongs to tenant-a
    When the user requests document.read for R-200
    Then no protected content is returned
    And the denial is audited

  Scenario: A former employee cannot reuse stale authorization
    Given a user had a valid application session before leaving
    And an authoritative Leaver event has become effective
    When the user requests a protected resource
    Then access is denied within the documented revocation boundary
    And the test checks the actual resource result
~~~

### Types of Tests to Combine

- **Policy unit tests:** test each expression and result when attributes are missing.
- **Contract tests:** verify subject/action/resource/context mapping between PEP, PDP, and PIP.
- **Integration tests:** use real test attribute sources and resources in staging.
- **End-to-end tests:** verify direct access from API or browser, including JML and SSO.
- **Security regression:** IDOR/BOLA, tenant spoofing, stale roles, SoD, wrong token audience, and local bypass.
- **Resilience tests:** PDP timeout, stale PIP, out-of-order JML messages, and distributed failures.

**Deny outcomes must be verified by the absence of unauthorized actions**, not solely by status code. For delete/update, tests should read back the datastore; for export, tests must verify no sensitive data was returned.

## 18. Auditing and Explaining an ABAC Decision

A well-operated ABAC system must be able to explain:

1. Which request was evaluated, by which subject, for which action and resource?
2. Which policy and version were in effect?
3. Which attributes drove the decision, from which source, and were they fresh enough?
4. Was the outcome Permit, Deny, or indeterminate?
5. Did the PEP enforce the result and obligations properly?
6. Were Mover, Leaver, group revocation, or token caches involved?
7. Who is accountable when excessive permissions or source errors are found?

### Audit Event Example

This is illustrative internal JSON, **not a standard format of a policy engine**:

~~~json
{
  "eventType": "ABAC_AUTHORIZATION_DECISION",
  "decisionId": "decision-801",
  "identityId": "ID-LAN-2041",
  "action": "document.read",
  "resourceRef": "R-105",
  "tenantId": "tenant-b",
  "policyId": "finance-report-read-v1",
  "policyVersion": 7,
  "lifecycleStatus": "ACTIVE",
  "sourceVersion": 42,
  "decision": "Permit",
  "enforcement": "APPLIED",
  "evaluatedAt": "2026-12-01T09:10:00+07:00",
  "correlationId": "req-8812"
}
~~~

Logs must leave **enough trace to reconstruct decisions without storing secrets** such as passwords, access/refresh tokens, private keys, or cookies. HR attributes and document classifications can be sensitive: store only necessary data, and control log read permissions and retention periods.

### Operational Metrics

| Metric | Meaning |
| --- | --- |
| **Permit/Deny ratio by action/resource** | Detects abnormal policy changes. |
| **Indeterminate/PIP failure rate** | Shows how many requests cannot be safely evaluated. |
| **Policy coverage** | Percentage of APIs, batch jobs, and resource paths actually passing through a PEP. |
| **Stale attribute incidents** | Outdated role/tenant/status leading to wrong decisions. |
| **Residual access after Mover/Leaver** | Old permissions still usable past revocation time. |
| **Cross-tenant authorization violations** | Out-of-scope cross-tenant access. |
| **Privileged action assurance compliance** | Whether sensitive actions use proper step-up/MFA/PAM. |
| **Policy evaluation latency** | Latency of PDP and attribute sources. |
| **Unauthorized side-effect count** | PEP failures executing operations despite requests needing Deny. |
| **Exception overdue count** | Temporary permissions still active past allowed date. |

A high Deny rate does not automatically prove security: it may indicate the system blocks properly, or that a bad policy blocks authorized users. Classify by cause, risk level, business impact, and verify actual behavior.

## 19. Common Mistakes When Starting with ABAC

1. **Trusting client-supplied attributes** such as role, department, or tenantId without verifying the source.
2. **Equating successful login with Permit.** SSO/MFA is proof of authentication, not resource authorization.
3. **Placing all checks in the UI**, while API endpoints remain executable via direct requests.
4. **Checking only roles without checking resource/tenant.** Leads to IDOR/BOLA and cross-data access.
5. **Using stale tokens/claims** after Mover/Leaver without update/revocation mechanisms.
6. **Turning unknown attributes into permissive default values.** For example, treating a resource without a tenant as belonging to the same tenant.
7. **Writing overly broad privilege rules** based on `department=IT` or a single Admin role.
8. **Lacking field ownership.** HR, IdP, and apps all write the same attribute and overwrite each other.
9. **Ignoring specific actions.** Allowing read while inadvertently allowing export, approve, or delete.
10. **Neglecting policy versioning and combining governance.** A new Permit rule accidentally bypasses a hard Deny.
11. **Failing to verify enforcement effects.** PDP returns Deny yet the API already modified the database.
12. **Marking Leaver complete solely because SCIM returned success.** Sessions, tokens, PATs, or local permissions remain active.

ABAC does not fix these errors automatically. It requires a trusted data architecture, properly governed policies, and enforcement points covering every access path.

## 20. Practice Scenarios

### Scenario A — Right Role Name, Wrong Tenant

**Context:** Lan has the FinanceViewer role in tenant B. Lan modifies the report ID in the URL to a report in tenant A. The API checks only the FinanceViewer role.

**Question:** What condition must ABAC add?

**Hint:** Fetch the report's actual tenantId from server-side data and compare it against the tenant scope granted to Lan; do not check only the role or trust a browser-sent tenantId. If the tenant relationship is invalid, Deny.

### Scenario B — Mover, Token Still Has Old Department

**Context:** HR transfers Lan from Support to Finance, and the IdP has updated the profile. However, the access token in the app still contains department=Support and has not expired.

**Question:** Why can ABAC still issue an incorrect Permit?

**Hint:** The PDP/PEP is using stale attributes from the token. Define freshness bounds, update caches/claims, check current lifecycle/authorization, and measure residual access at the API.

### Scenario C — Leaver, Application Still Has Session

**Context:** HR confirms Minh has left. SCIM User is active=false, but a session in the application is still usable.

**Question:** Is a Deny rule in IAM alone sufficient?

**Hint:** Not if the app does not enforce the rule. A PEP must check status, handle sessions/tokens and local access, read back from targets, and test actual access within the revocation boundary.

### Scenario D — Missing Document Classification

**Context:** Policy allows reading documents only with an appropriate classification, yet the API reading document metadata times out.

**Question:** Can classification default to PUBLIC?

**Hint:** Not without a trusted, approved rule proving that. Keep an insufficient-data state, do not grant access, and raise an alert to restore the PIP.

### Scenario E — User Has Role but Lacks Approval

**Context:** An IT staff member was assigned the CloudAdmin role by an old script. Production access, however, requires JIT and phishing-resistant MFA.

**Question:** What can ABAC prevent?

**Hint:** Add conditions on current privileged approval, JIT window, environment/resource, authentication assurance, and JML state. Do not Permit based solely on role.

### Scenario F — Workload Owner Leaves

**Context:** The owner of the `payment-worker` service leaves the company, yet the workload still serves customers and holds a production token.

**Question:** Should all workload requests be Denied immediately just because the HR manager left?

**Hint:** Do not infer mechanically. Check the service registry, assign a new owner, verify workload trust and lifecycle; rotate credentials known to the departing person, narrow scope, and revoke only when the service is genuinely no longer approved.

### Scenario G — API Returns 403, Update Still Occurred

**Context:** An unauthorized user editing a profile receives HTTP 403, yet database data changed.

**Question:** Where is the control broken?

**Hint:** The PEP enforced the decision too late, or the transaction did not block the side effect. Authorization tests must read back the data, fix the check order, and ensure authorization at write time.

## 21. Self-Check Questions

**1. What does ABAC stand for?**

Attribute-Based Access Control — access control based on attributes and policies.

**2. What are the four attribute groups typically present in an ABAC decision?**

**Subject, resource/object, action, and environment/context** attributes.

**3. Does ABAC completely replace RBAC?**

Not necessarily. Role can be an attribute in ABAC; RBAC and ABAC often complement each other to control function and scope.

**4. If a user signs in successfully with MFA, are they automatically allowed to read another tenant's data?**

No. Authentication and authorization are distinct; ABAC must check tenant/resource/action and policy conditions.

**5. Why cannot `department` be taken directly from the client's JSON request to Permit?**

Because the client can spoof attributes. The PDP must receive data from authoritative sources or verified trusted claims.

**6. If the PDP returns Permit but the API fails to enforce a mandatory obligation, should it proceed?**

Do not silently drop mandatory obligations. The PEP must ensure enforcement conditions hold before permitting the operation.

**7. When `resource.tenantId` cannot be read, what is the safe outcome?**

Do not automatically Permit. Record an insufficient-data error, block the operation, and restore the attribute source.

**8. After a Mover, why can a validly signed access token still cause residual access?**

Because claims may hold the old role/department. A signature does not prove attributes remain current; freshness policies and session/cache/token controls are needed.

**9. Does a successful SCIM Group update prove application permissions have been revoked immediately?**

No. The application may have direct permissions, old sessions, or tokens; verify at the enforcement point.

**10. What is the difference between a PDP and a PEP?**

The **PDP evaluates and makes decisions**; the **PEP enforces decisions** so operations execute only when a valid Permit exists.

**11. Which attributes should ABAC for service accounts rely on?**

Workload identity, issuer/trust, service owner, environment, audience/scope, resource, and service lifecycle state; do not blindly apply human HR attributes.

**12. Why test export or delete actions even when read tests Permit?**

Because each action has a different scope and risk level; read permission does not automatically include exporting or deleting data.

## Key Takeaways

- **ABAC is an attribute-based authorization model** evaluating subject, action, resource, and context with active policies.
- **Permit/Deny is not the result of login alone.** Authentication, provisioning, and authorization are distinct layers; the **PEP** must enforce the **PDP**'s decision at the resource.
- **RBAC and ABAC complement each other:** roles express functions, while attributes constrain tenant, project, classification, owner, state, and time.
- **Attributes must have authoritative sources, trusted identity mapping, and appropriate freshness.** Missing or unverified data must never turn into Permit.
- **Joiners** gain access only after meeting conditions; **Movers** must lose old permissions and receive new ones per approval; **Leavers** must be blocked even if tokens or sessions remain.
- **IdP/SSO, SCIM, RBAC/ABAC, PAM, service accounts, and reconciliation** all participate with distinct responsibilities; updating Users/Groups does not replace checking effective access.
- **Least privilege, default deny, positive/negative testing, auditing, policy versioning, and actual access checks** are the foundation for ABAC reducing residual access across the entire identity lifecycle.
