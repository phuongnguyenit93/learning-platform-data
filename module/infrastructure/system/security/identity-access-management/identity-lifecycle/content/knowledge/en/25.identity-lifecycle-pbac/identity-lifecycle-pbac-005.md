# Policy Decision Point (PDP) in PBAC: Making Access Decisions from Policies and the IAM Identity Lifecycle

## 1. What is a PDP and why does it matter?

In this lesson, **PBAC** refers to **Policy-Based Access Control**: access control based on **systematically defined, governed, and enforced policies**. The **Policy Decision Point (PDP)** is the component that **evaluates an access request against policies and trusted contextual data**, then returns the resulting decision to the enforcement component.

For example, employee Lan sends a request to **READ** a report for Project Atlas. The PDP does not merely ask “did Lan log in successfully?”; it must evaluate conditions approved by the organization:

- Which subject is Lan, and which identity and employment relationship does she hold?
- Which organization, project, and data classification does the report belong to?
- What roles/entitlements or approvals does Lan hold for the READ action?
- Are those attributes and permissions **still effective at the request time**?
- Is there an overriding **deny** rule, a step-up MFA requirement, or a privilege restriction?

If all conditions hold, the PDP may return **Permit**. Otherwise, it returns **Deny**, **NotApplicable**, or **Indeterminate** depending on the decision model. The **Policy Enforcement Point (PEP)** is the component that actually allows or blocks the request at the API/resource server. The PDP **renders the policy decision**, while the PEP **enforces the decision**.

In the **Joiner–Mover–Leaver (JML)** identity lifecycle management module, the PDP is especially crucial because permissions must change when employees join, transfer roles, or end contracts; when applications synchronize via **SCIM**; when **IdP/SSO** alters authentication sessions; and when **RBAC/ABAC** governs resource access. A PDP relying on stale data can create **residual access** even after the IAM system has recorded a Leaver event.

### Learning objectives

After this lesson, learners can distinguish PDP/PEP/PIP/PAP; design decision requests and responses; understand Permit/Deny/NotApplicable/Indeterminate, obligations, and combining policies; handle stale data, dependency failures, and tenants; link decisions to HRIS, IdP, OAuth/OIDC, SCIM, RBAC/ABAC; and test, monitor, and reconcile effective permissions throughout JML.

## 2. How does PBAC differ from RBAC and ABAC in perspective?

The term **PBAC** may be used differently across documentation and products; here the focus is **Policy-Based Access Control**. It is a way of organizing authorization around a **policy set evaluated at request time**, using roles, attributes, relationships, ownership, time, and context as inputs. PBAC is not necessarily an independent technical standard or a complete replacement for RBAC/ABAC.

| Model/concept | Emphasis | Example inside the PDP |
| --- | --- | --- |
| **RBAC** — Role-Based Access Control | Permissions by role and role scope | Users with `ReportReader` in `org-a` may READ |
| **ABAC** — Attribute-Based Access Control | Conditions on subject/resource/action/environment attributes | Allow when user's project matches report's project |
| **ReBAC/relationship rules** | Relationships among people, groups, and resources | Author or directly shared users have read access |
| **PBAC** — Policy-Based Access Control | Controlled centralized/decentralized governance and evaluation of decision rules | Combine role, project, clearance, MFA, and emergency deny |
| **PDP** | Where decisions are computed according to rules | Returns Permit/Deny and related enforcement directives |

For example, the organization has a policy: “Permit **exporting** reports if the user belongs to the corresponding project, has been granted the EXPORT entitlement, the data falls within their clearance level, the authentication session is sufficiently fresh, and no suspension order applies.” The PDP can combine **RBAC + ABAC + step-up conditions**, rather than checking a single role.

**Never treat being logged in as having permission on data.** SSO/MFA answers authentication, whereas the PDP must evaluate authorization against resources and current policies.

## 3. Four components: PAP, PDP, PIP, and PEP

In policy-based access control architectures—especially reference models like **XACML**—four responsibilities are commonly separated:

| Component | Full name | Responsibilities | Risk if misimplemented |
| --- | --- | --- | --- |
| **PAP** | Policy Administration Point | Author, approve, version, and distribute policies | Overly broad policies, uncontrolled edits |
| **PDP** | Policy Decision Point | Evaluate requests against policies and attributes | Wrong decisions due to faulty rules or data |
| **PIP** | Policy Information Point | Supply trusted attributes, entitlements, and relationships | Stale HR/org/role data or wrong-person data |
| **PEP** | Policy Enforcement Point | Allow/block requests per decision and enforce obligations | API ignores Deny or skips object-level authorization |

A system can run all four roles inside **one service** or split them across services, libraries, and data stores. The PDP does not have to be a standalone microservice. What matters are **clear responsibility boundaries** and ensuring APIs cannot bypass decisions.

### Architecture diagram

~~~mermaid
flowchart TD
    H["HRIS / Sponsor<br/>Employment, end date, organization"] --> IAM["IAM/IGA<br/>Identity mapping, approval, entitlement"]
    PR["Project/Resource registry"] --> PIP["PIP<br/>Trusted attributes and relationships"]
    IAM --> PIP
    IDP["IdP/SSO<br/>Subject, authentication assurance"] --> PIP
    WC["Workload/Service catalog"] --> PIP
    PAP["PAP<br/>Versioned policies, approval"] --> PDP["PDP<br/>Policy evaluation"]
    PIP --> PDP
    U["User / Workload / OAuth client"] --> API["API / PEP"]
    API -->|"Subject, action, resource, context"| PDP
    PDP -->|"Permit / Deny / NotApplicable / Indeterminate"| API
    API -->|"Only when valid decision is enforced"| RES["Protected resource"]
    API --> AUD["Audit, monitoring, reconciliation"]
    PDP --> AUD
~~~

**The PDP may return Permit, yet the API must still deny** if the PEP cannot satisfy a mandatory obligation or if security state changes before execution. Conversely, **the PDP returning Deny while the API still serves data** is a critical enforcement flaw that cannot be fixed merely by editing policies.

## 4. What inputs does the PDP receive?

An evaluation request typically includes **subject, action, resource, and environment/context**, plus metadata ensuring the request comes from a trusted PEP.

| Data group | Illustrative fields | Verification requirements |
| --- | --- | --- |
| **Subject** | `identityId`, `identityType`, `employmentRelation`, `clientId` | Stable ID, right source/issuer, trusted mapping |
| **Action** | READ, EXPORT, APPROVE, DELETE | Mapped from actual API operation; never trust client-chosen names |
| **Resource** | `resourceId`, `ownerOrganization`, `projectId`, `classification` | Attributes loaded from trusted backend/resource source |
| **Environment** | `requestTime`, `sessionAssurance`, device posture | Server timestamp and signals from trusted sources |
| **Authorization context** | `grantedScopes`, `activeRoles`, `directACL`, approvals | Distinguish approved rights from currently effective rights |
| **Policy metadata** | `policySetId`, `policyVersion`, `evaluationMode` | Identify which ruleset is evaluated |
| **Correlation metadata** | `requestId`, `tenantContext`, `targetService` | Reconciliation and auditing; prevent tenant mixing |

Example **illustrative JSON request**, not an official schema of XACML or any specific product:

~~~json
{
  "evaluationRequestId": "authz-eval-2026-091",
  "subject": {
    "identityId": "iam-user-482",
    "identityType": "EMPLOYEE",
    "employmentRelationId": "emp-org-a-01"
  },
  "action": "READ",
  "resource": {
    "id": "report-42",
    "type": "FinancialReport",
    "organizationId": "org-a",
    "projectId": "atlas",
    "classification": "CONFIDENTIAL"
  },
  "context": {
    "requestedAt": "2026-11-23T09:30:00+07:00",
    "relyingParty": "reports-api",
    "accessTokenAudience": "https://reports.example.invalid",
    "correlationId": "req-774"
  }
}
~~~

Values for subject, organization, and token audience **must be retrieved/verified by the PEP from trusted sources**, never blindly trusting an arbitrary JSON object sent by a browser.

### Do not turn client inputs into proof of access

If an HTTP request contains **X-Role: Admin** or **X-Tenant-Id: org-b**, those are simply caller-modifiable values. The PEP must verify identity and tenant permissions before assembling a **decision request** for the PDP. A PDP cannot rescue a system whose input-normalization layer allows subject spoofing.

## 5. What results does the PDP return? Four common states

In an **XACML-style** decision model, typical outcomes include:

| Decision | Meaning | Action the PEP usually needs to take |
| --- | --- | --- |
| **Permit** | Applicable policy allows the request | Allow only when all execution conditions and obligations pass |
| **Deny** | Policy concludes access is not allowed | Block the request |
| **NotApplicable** | No policy/rule applies to decide | Usually **deny** per deny-by-default at enforcement scope |
| **Indeterminate** | Cannot determine Permit/Deny/NotApplicable due to error or missing data | **Deny**; distinguish error for operational handling |

**NotApplicable differs from Deny:** NotApplicable states no rule applied, whereas Deny is an explicit policy refusal. Under deny-by-default, the PEP or root policy layer **maps both to not granting access**, while preserving distinct reason codes in audit logs.

**Indeterminate differs from Deny:** if the PIP times out or lacks enough data, the PDP may return Indeterminate. The API must never convert this into Permit; it may return an appropriate operational error such as **503** or a contract-defined response rather than pretending a complete evaluation returned 403.

### Illustrative response and obligations

~~~json
{
  "requestId": "authz-eval-2026-091",
  "decision": "PERMIT",
  "policyId": "financial-report-read",
  "policyVersion": "v12",
  "attributeSnapshotVersion": "attrs-210",
  "reasonCode": "ALL_REQUIRED_CONDITIONS_MET",
  "obligations": [
    {
      "id": "record-access-audit",
      "required": true
    }
  ],
  "evaluationCompletedAt": "2026-11-23T09:30:00+07:00"
}
~~~

This is an **illustrative model**. Systems must clearly define **which obligations are mandatory**, how the PEP responds when they cannot be fulfilled, and logging policy. Never include token secrets, passwords, or full HR records in the response.

## 6. Obligations and advice: decisions may carry execution conditions

The PDP can return **obligations** (duties that must be executed) or **advice** (guidance without the same mandatory force, depending on the model). In XACML-style usage, an obligation attached to a decision must be fulfilled by the PEP for the decision to take effect properly. If a mandatory obligation cannot be fulfilled, the PEP **must not silently treat Permit as successful**.

| Additional output | Example | Appropriate handling |
| --- | --- | --- |
| Obligation: audit | Must record an audit trail of data export | PEP ensures audit requirement is satisfied before completion per design |
| Obligation: data masking | Return only fields with sensitive data masked | Never return raw data if masking cannot be applied |
| Obligation: response filtering | Strip out-of-scope columns | Ensure export/download paths also comply |
| Advice: user message | Suggest requesting resource approval | Does not replace a security decision |
| Step-up required | Needs stronger auth before operation | Usually modeled as a separate challenge/flow, then **re-evaluated** |

Not every engine shares the same obligations concept. Read the actual contract and clearly define which PEP, PDP, or application owns each responsibility. If a rule requires **step-up**, do not simply return Permit with a string “MFA” and let the request proceed; verify the actual assurance level before continuing.

## 7. A complete evaluation cycle

~~~mermaid
sequenceDiagram
    actor User as User
    participant RP as Application / PEP
    participant IdP as IdP / Verifier
    participant PIP as PIP / Trusted sources
    participant PDP as PDP / Policy engine
    participant DB as Protected resource
    User->>RP: Request READ report-42
    RP->>IdP: Verify session/token when needed
    IdP-->>RP: Subject and authentication evidence
    RP->>DB: Read real report metadata with system privilege
    DB-->>RP: organizationId, projectId, classification
    RP->>PDP: Normalized decision request
    PDP->>PIP: Fetch roles, employment, project, and policy inputs
    PIP-->>PDP: Attributes + version + freshness
    PDP->>PDP: Evaluate policy / combining algorithm
    PDP-->>RP: Decision + obligations + metadata
    alt Permit and obligations enforceable
        RP->>DB: Read resource under control
        DB-->>RP: Permitted data
        RP-->>User: Appropriate response
    else Deny / NotApplicable / Indeterminate
        RP-->>User: Deny or error per contract
    end
~~~

The diagram is illustrative; many applications validate tokens right at a gateway, run an embedded PDP inside the service, or cache PIP data. Every deployment must ensure **the PEP cannot be bypassed**, **policy decisions use accurate context**, and **object permissions are checked on the actual access path**.

## 8. Attribute collection: PIP duties and PDP caution

A sound PDP can still allow improper access if input attributes belong to the **wrong person, wrong source, or are stale**. Common sources include:

| Attribute group | Authoritative source | Replica/observed source |
| --- | --- | --- |
| Employment status, start/end date | HRIS or designated sponsor source | IAM, IdP, applications |
| Department, `jobCode` | HRIS | Directory, token, SCIM User |
| Project assignment | Project management / resource owner source | IdP groups, SaaS ACLs |
| Approved roles/entitlements | IGA and resource owner per approval | IdP groups, app roles |
| Authentication assurance | IdP/verifier per contract | OIDC/SAML assertion, session |
| Resource owner/tenant | Resource database/catalog | API request metadata |
| Workload owner/environment | Service catalog/cloud IAM | Credential and token metadata |
| Emergency restrictions | SOC/IAM governance per authority | Revocation/deny store |

**Authoritative sources are defined per attribute.** Do not assume the IdP decides employment status just because it has a `department` claim; do not treat the most recently updated SaaS record as the canonical truth for every field.

The PDP or PIP must distinguish **true values**, **UNKNOWN**, **MISSING**, **UNVERIFIED**, and **STALE**. If the PIP lacks permission to read `employmentStatus`, never default it to ACTIVE for the sake of availability.

## 9. Identity correlation: matching the right subject before deciding

Decisions fail severely if person A's data is attached to account B. In JML, distinguish **person**, **employment/worker relation**, **IAM identity**, **IdP subject**, and **application account**.

Principles:

1. Prefer **stable IDs** and verified links scoped by namespace/tenant.
2. With OIDC, distinguish identities by **issuer + subject**; never rely on **sub** alone across multiple issuers.
3. With SCIM, an **SP-assigned id** differs from an **externalId managed by the provisioning client**; store accurate per-target mappings.
4. Emails, full names, usernames, and phone numbers can change or be recycled and **are insufficient to merge identities automatically**.
5. When multiple candidates or conflicting mappings appear, **do not grant access on an ambiguous match**; open an exception with an accountable owner.

For example, a rehired employee may retain the same `personId` while receiving a new `employmentId`. The PDP must evaluate **currently active relationships and newly approved rights**, rather than automatically restoring roles from a prior contract.

## 10. Combining policies and precedence

One request can match several policies. For example, one rule allows **ReportReader** to read Atlas reports, while another **Denies** all suspended accounts. The PDP needs a published, tested **policy combining** algorithm.

| Combining method | Concept | Cases requiring caution |
| --- | --- | --- |
| **Deny-overrides** | When an applicable Deny exists, prioritize refusal per engine semantics | Useful for high-priority suspension/revocation rules |
| **Permit-overrides** | When an applicable Permit exists, it can take precedence | Evaluate carefully; can inadvertently bypass restrictions |
| **First-applicable** | Take the result of the first matching rule in order | Order-dependent; error-prone when adding rules |
| **Only-one-applicable** | Require at most one policy to apply in the context | Helps surface unintended overlapping policies |
| **Custom combining rules** | Per specific business semantics | Must be documented, versioned, and regression-tested |

These names reflect common combining styles in policy/XACML ecosystems; **handling of Indeterminate and NotApplicable can be subtler than a one-line summary**. Never hand-roll “Deny-overrides = loop through rules, stop on Deny” while ignoring formal semantics when using a standard engine.

### Conflicting policy example

~~~text
Policy A:
    Permit READ report Atlas
    IF role == ReportReader AND projectMembership == Atlas

Policy B:
    Deny ALL
    IF subject.employmentStatus == TERMINATED

Policy C:
    Deny EXPORT
    IF resource.classification == RESTRICTED

Expected:
    A Leaver user cannot gain access merely by still holding the ReportReader role
~~~

When an **emergency block** is active, ensure no other Permit can silently neutralize the Deny designed to take precedence. Beyond the combining algorithm, verify **policy targets**, version ordering, and effective timestamps.

## 11. Deny-by-default, fail-closed, and error states

Two principles often go together yet mean different things:

- **Deny-by-default:** if no valid allowing rule/authorization applies, the request receives no access.
- **Fail-closed:** when a required security condition cannot be verified, the system never turns the error into a Permit.

Example:

~~~text
result = pdp.evaluate(normalizedRequest)

if result.decision == PERMIT:
    if allMandatoryObligationsSatisfied(result):
        return ALLOW
    return CONTROLLED_ERROR_NO_ACCESS

if result.decision == DENY:
    return FORBIDDEN

if result.decision == NOT_APPLICABLE:
    return DEFAULT_DENY

if result.decision == INDETERMINATE:
    alertOnPolicyEvaluationFailure()
    return CONTROLLED_ERROR_NO_ACCESS
~~~

For HTTP requests, **401** typically indicates missing/invalid authentication; **403** typically indicates insufficient authorization; **404** is sometimes used to avoid disclosing resource existence; and PDP/PIP dependency errors may map to **503**. The **no-data-returned** guarantee must hold even when HTTP status codes vary by contract.

**Never use “on PDP timeout, ALLOW all”** as a fallback. If offline operation is needed, use trusted policy/entitlement caches with approved operation scopes and TTLs; sensitive actions may still require denial when freshness is insufficient.

## 12. Sample policy: roles, attributes, objects, and actions

Suppose only Analysts may read reports for projects they are currently assigned to. Conditions:

~~~text
policy: read-project-report-v3

Permit IF
    subject.identityType == EMPLOYEE
    AND exists relation IN subject.employmentRelations WHERE
        relation.status == ACTIVE
        AND relation.organizationId == resource.organizationId
        AND resource.projectId IN relation.approvedProjects
        AND relation.effectiveFrom <= evaluationTime
        AND (relation.effectiveUntil is not set
             OR evaluationTime < relation.effectiveUntil)
    AND subject.hasEntitlement("REPORT_READ", resource.projectId)
    AND action == READ
    AND resource.classification <= subject.approvedClearance
    AND NOT subject.hasEmergencyDeny

Otherwise:
    Deny or NotApplicable according to policy design;
    the system never grants access without a valid Permit
~~~

This is **policy pseudocode**, not directly executable syntax in XACML, OPA/Rego, or Spring Security. The condition **classification <= approvedClearance** is valid only if the system establishes an explicit hierarchy of levels. An unset **effectiveUntil** is valid only when the **authoritative source confirms an open-ended relationship**; if data is missing due to a sync failure, do not assume it is open-ended.

### Decision matrix

| Subject | Resource / action | Expected | Why |
| --- | --- | --- | --- |
| ACTIVE Analyst, Atlas project | READ Atlas report in right org | Permit | Meets entitlements and conditions |
| ACTIVE Analyst, Atlas only | READ Nova report | Deny | Wrong assignment |
| Leaver Analyst in `org-a` | READ `org-a` report | Deny | Relevant employment ended |
| ACTIVE Analyst `org-b`, ended `org-a` contract | READ `org-a` report | Deny | Cannot use `org-b` role for `org-a` |
| Right project Analyst, missing entitlement | READ Atlas report | Deny | Missing permission approval |
| Analyst with READ permission | DELETE Atlas report | Deny | Wrong action |
| Unverified identity | READ Atlas report | No Permit | Insufficient grounds for subject identity |

**Testing Deny is just as important as testing Permit.** Testing only with admin accounts or only via the UI easily misses object-level authorization flaws.

## 13. A Policy Decision Point is not an IdP

An **Identity Provider (IdP)** verifies identities, authentication methods, and issues **SSO/OIDC/SAML** results. A **PDP** evaluates **authorization** over resources and actions per policy.

| Task | IdP/Authorization Server | PDP/PEP |
| --- | --- | --- |
| User logs in via passkey/MFA | Typically responsible | Consumes assurance evidence if policy requires |
| Issue ID token/assertion | Per OIDC/SAML | Not automatically treated as API permissions |
| Issue OAuth access token/scopes | Authorization Server per grant/policy | API validates token and scope prior to/alongside decision |
| Check `org-a` report permission | May supply roles/claims | PDP decides per resource, PEP enforces |
| Mover loses Atlas permission | May update groups/claims | PDP must evaluate fresh effective rights and API blocks |
| Leaver still holds app session | Can lock login and revoke managed sessions | PEP/resource server must deny remaining active paths |

Each application may use a central PDP or a local PDP. Key takeaway: **SSO success is not a Permit**. A strongly authenticated session must still be denied when lacking necessary roles/entitlements or when a Deny policy takes precedence.

## 14. OAuth scopes, tokens, and PDP decisions

In OAuth 2.0, **scope** describes the boundaries of capabilities granted to a client/token; **audience** identifies the target API. Both differ from fine-grained user entitlements.

For instance, a token with **reports:read** is only one necessary condition to invoke the Reports API. The PDP must still verify that the user still belongs to Project Atlas, the report belongs to the right organization, the account has valid status, the data fits within clearance, and no other deny rule applies.

Steps typically required at a resource server:

1. Validate the token for **issuer, audience, signature/introspection, expiration, and revocation status**.
2. Establish the trusted **subject + client** and distinguish user-delegated grants from client credentials.
3. Verify required endpoint **scopes**.
4. Load resource metadata from a trusted source rather than taking ownership from the client body.
5. Submit a decision request containing identity, action, resource, tenant, and policy context.
6. Enforce the outcome/obligations; log audits and return no data when unauthorized.

**ID tokens must not replace access tokens for APIs.** OIDC scopes **openid, profile, email** do not automatically unlock business rights. Self-contained JWTs can carry stale role claims until expiry; when rapid revocation is required, the architecture must support re-checking rights or blocking tokens.

## 15. Multiple organizations, tenants, and employment relationships

One person may concurrently hold **two valid employment relationships**. For example, Lan works for `org-a` under contract A while also holding an approved consulting contract at `org-b`. If A ends, the PDP must deny rights derived from A while still allowing valid rights under B.

Example relationship representation:

~~~json
{
  "identityId": "iam-482",
  "employmentRelations": [
    {
      "employmentId": "emp-a",
      "organizationId": "org-a",
      "status": "TERMINATED",
      "approvedProjects": []
    },
    {
      "employmentId": "emp-b",
      "organizationId": "org-b",
      "status": "ACTIVE",
      "approvedProjects": ["nova"]
    }
  ]
}
~~~

**Never merge all of a person's roles into a shared set applied across every tenant.** The same **ReportReader** role might be valid only in `org-b`, while the requested report belongs to `org-a`. The PDP must bind each role/entitlement to its **relationship, resource scope, and organization**.

A user picking a tenant via URL or header proves nothing about membership. The PEP/PDP must verify that tenant against trusted sources and the resource's real attributes. This is essential to prevent **cross-tenant authorization bypass**.

## 16. Data freshness: events, caches, and decision lifecycles

PDPs often need low latency, so **attribute or entitlement caching** may be used. However, caches can cause residual access after Mover/Leaver.

Timestamps to distinguish:

| Timestamp | Meaning |
| --- | --- |
| **effectiveAt** | When the HR/permission change takes business effect |
| **recordedAt** | When HR/IGA recorded the event |
| **receivedAt** | When IAM/PIP/PDP received the update |
| **policyPublishedAt** | When the policy version took effect |
| **evaluatedAt** | When the PDP issued the decision |
| **enforcedAt** | When the PEP allowed/blocked the request |
| **verifiedAt** | When monitoring verified actual state at the target |

**Latest `updatedAt` does not equal most authoritative source.** Use source authority, version/sequence numbers, `effectiveAt`, and policy rules to prevent delayed events from overwriting newer state.

Techniques to reduce stale access:

- **Event-driven invalidation** when HR/IGA transitions state or issues emergency revocations.
- **Attribute/entitlement versions** and security epochs to reject overly stale snapshots.
- **Risk-tiered TTLs:** admin privileges and sensitive data may require near-real-time checks.
- **Periodic reconciliation snapshots** alongside incremental event processing.
- **Read-through PIP** for specific critical decisions when freshness and availability allow.
- **Short-lived access tokens** and pre-expiry token-blocking mechanisms when needed.

No single TTL fits every organization. A 15-minute cache may be fine for low-sensitivity data yet violate the revocation SLA of production admin tools.

## 17. Caching PDP decisions: when can a Permit be reused?

Beyond attribute caching, some systems **cache entire decision results** to cut evaluation cost. This is risky because a previously valid Permit can become wrong when the subject, resource, or policy changes.

A safe cache key must factor in **identity/issuer/tenant, action, resource ID, policy and attribute versions, timestamp/freshness, and contextual attributes**. If a decision relies on classification, device posture, or time, a cache omitting those fields may replay an invalid Permit.

| Scenario | Risk when caching Permit | Recommendation |
| --- | --- | --- |
| Mover switches projects | Old decision still allows reading prior project | Invalidate by employment/assignment version |
| Leaver disabled | Cache keeps returning Permit | Priority revocation, epochs, or direct lookups |
| Resource changes owner | Permit based on old owner | Bind resource version or re-evaluate |
| Device trust drops | Earlier session trusted | Policy-aligned TTL/context |
| Emergency policy change | Node still runs earlier version | Distribute policy and verify adoption |

**Never cache a Permit indefinitely.** When versions are missing or the freshness of a critical dependency is unknown, deny access for sensitive decisions per fail-closed policy.

## 18. JML — PDP in the Joiner lifecycle

**Joiner** starts with verifying the newcomer, HR/sponsor source, start date, and access needs. For the PDP to decide accurately:

1. **HRIS/sponsor source** confirms person, `employmentId`, organization, start date, and manager.
2. **IAM** links person → identity → IdP account → application accounts via trusted IDs.
3. **IGA/owners** approve roles/entitlements; the PDP never auto-grants admin solely from department.
4. **SCIM/API provisioning** creates target users/groups, yet does not confer access without policy.
5. **IdP/SSO/MFA** ensures the subject holds required authenticators.
6. **PIP** distributes attributes, versions, and `effectiveAt` needed by policies.
7. **PDP/PEP** tests both **allowed** and **must-be-denied** actions.
8. **Reconciliation** confirms accounts, roles, and effective state in applications.

Example: an account is created before the start date to set up hardware, while **start date has not arrived**. The PDP must evaluate time conditions and withhold business access early unless policy permits it. Limited onboarding access can exist with explicit approval.

**A `SCIM 201 Created` response does not equal Permit**; access still requires roles, attributes, MFA, and effective windows.

## 19. JML — PDP in the Mover lifecycle

**Mover** changes roles, projects, or organizations. This is prime ground for **privilege accumulation** if systems add new rights without revoking old ones.

Example:

| Permission | Before Mover | Desired after Mover | What the PDP must observe |
| --- | --- | --- | --- |
| READ Atlas | Permit | Deny | Atlas project assignment ended |
| READ Nova | Deny | Permit once approved | Valid Nova assignment and entitlement |
| EXPORT Atlas | Deny/Permit per old role | Deny | Do not use old grant beyond authority |
| ADMIN Nova | Deny | Deny unless separately approved | Do not inherit admin roles from job titles |

A Mover workflow should:

1. Identify **change source and `effectiveAt`**, comparing versions.
2. Recompute **expected access** across all still-valid employments/assignments.
3. Update IdP/SCIM/IGA, PIP caches, and entitlement versions.
4. Revoke direct ACLs, old roles/groups, or unjustified grants.
5. Handle JWTs/tokens, sessions, and policy caches holding old role claims per SLA.
6. Test **Atlas = Deny, Nova = Permit** once qualified, rather than trusting a single connector status.

If **temporary handover permissions** are needed, exception policies require an owner, scope, approval basis, and expiration. The PDP should never preserve Permit indefinitely simply because a “temporary” record lacks an end date.

## 20. JML — PDP in the Leaver lifecycle

**Leaver** ends an employment relationship. If PAM/IGA/HRIS changed status while the PDP still evaluates an `ACTIVE` attribute or stale rights, applications may keep granting access.

Layers to coordinate:

| Layer | Action | Limitation |
| --- | --- | --- |
| HRIS/sponsor source | Confirm status, end date, and cutoff time | Does not manage every account and token |
| IAM/IGA | Compute desired access, emit revocation events | Actual permissions may update late |
| IdP/SSO | Lock new logins, revoke IdP-managed sessions | RPs/SPs hold independent sessions |
| SCIM | Deactivate user, adjust groups/assignments in supported apps | Does not revoke all local credentials/tokens |
| PIP/PDP | Use fresh employment/entitlements, clear old Permit caches | Needs propagation/verification |
| PEP/resource server | Deny requests under fresh rights | Offline JWTs stay valid unless rechecked |
| Local application | Revoke PATs, API keys, ACLs, sessions | Non-SSO login paths may remain |

**Flipping `employmentStatus` to TERMINATED does not automatically invalidate every issued token.** Depending on the system, you may need token introspection, denylists, security epochs, refresh-token/grant revocation, policy rechecks, or acceptable TTLs. For sensitive resources, PEP/PDP must block access within published SLAs.

If someone still holds a valid contract in `org-b`, do not disable all their permissions merely because the `org-a` contract ended. The PDP must **bind decisions to the resource's relationship and organization**.

## 21. Workload identity and the PDP for machine-to-machine access

PDPs are not only for SSO human users. A **service account, CI/CD job, or workload** can call APIs using OAuth client credentials, certificates, or workload identity federation.

Essential workload attributes:

- Stable `serviceId`/`workloadId` and trusted issuer/namespace;
- Active `ownerTeam` or sponsor;
- `environment` such as development, staging, or production;
- `applicationId` and workload purpose;
- `allowedResources`, `permittedActions`, scopes, and audience;
- `credential status`, expiration, and policy/grant version;
- `lifecycleStatus`: active, suspended, decommissioned.

Example policy:

~~~text
Permit EXPORT(report) IF
    subject.identityType == WORKLOAD
    AND subject.serviceId == "report-exporter"
    AND subject.environment == PRODUCTION
    AND subject.ownerTeam is VERIFIED
    AND subject.lifecycleStatus == ACTIVE
    AND resource.organizationId IN subject.allowedOrganizations
    AND action IN subject.permittedActions
    AND token.audience == expectedResourceServer
    AND noExplicitDeny
~~~

Do not force bots to tap an employee's **MFA push** on every API call. Workloads need machine credentials, short minimal scopes, accountable owners, and dedicated revocation flows. When an owner leaves, **transfer ownership and review personal secrets and entitlements**, rather than deleting production services with valid duties.

## 22. PDP and consistency between policies and data

In distributed systems, PDP nodes may run **different policy versions**, while PIPs may sync with lag. This poses a risk right after an urgent revocation.

Mechanisms to consider:

| Issue | Symptom | Design solution |
| --- | --- | --- |
| Node A runs policy v12, node B runs v11 | Identical requests produce different outcomes | Policy version pinning, rollout and adoption monitoring |
| PIP receives delayed HR event | Employment overwritten back to ACTIVE after Leaver | Source sequence/version, idempotent updates |
| Emergency revocation lag | Old Permit persists at API | Priority deny, invalidation, security epoch |
| Untested rule changes | Widespread false denies | Policy-as-code, review, unit/integration tests |
| PDP caches by identity without resource | Permit for Atlas reused for Nova | Complete cache keys or no decision caching |
| Request has both direct grants and inherited roles | Another allow path missed | Compute effective access and consistent combining rules |

There is no automatic atomic transaction spanning **HRIS, IGA, IdP, multiple PDPs, and every SaaS app**. Engineer **controlled eventual consistency**, set deadlines by risk tier, and use reconciliation to verify final state.

## 23. Threat model: how PDP/PEP gets bypassed

| Flaw/risk type | Example | Control |
| --- | --- | --- |
| **PEP bypass** | Download endpoint skips PDP | Enforcement on every API path, integration tests |
| **IDOR/BOLA** | Changing `reportId` reads others' data | Object-level checks on real resource metadata |
| **Cross-tenant bypass** | Read scope used against another tenant | Tenant membership and resource ownership checks |
| **Spoofed subject attributes** | Client sends `role = Admin` | Rely solely on verified sources/claims |
| **Confused deputy** | Broadly privileged service reads resources beyond caller's authority | Check actor, delegated subject, and per-resource rights |
| **Policy injection/unsafe expressions** | User input concatenated into policy and evaluated | Schema validation, immutable/versioned policies, never eval raw input |
| **Stale Permit cache** | Atlas access persists after Mover | Cache invalidation and versioning |
| **Overly broad default policy** | Unmatched rules yield Permit | Deny-by-default and negative tests |
| **Incorrect combining algorithm** | Another Permit overrides emergency deny | Test deny priority and conflicts |
| **Incomplete obligations** | Export permitted without masking | PEP withholds data if mandatory obligation fails |
| **Policy outage fail-open** | PDP times out so API ALLOWs | Fail-closed and appropriate error status |
| **Uncontrolled admin override** | Emergency privileges lack owner/expiry | Approval, monitoring, SoD, and expiration |

**Confused deputy** deserves special scrutiny in service-to-service calls. If an intermediary API calls another API using its own service privileges, the PDP must ensure the service cannot leverage that broad privilege to expose data **the original caller is unauthorized for** when user-context authorization is required.

## 24. Pseudocode for building a safe PDP

The pseudocode below is an educational framework, not a direct API for OPA, XACML, or Spring Security.

~~~text
evaluateAccess(decisionRequest):
    requireAuthenticatedTrustedPEP(decisionRequest.caller)
    request = normalizeAndValidateRequest(decisionRequest)

    subject = resolveVerifiedSubject(
        request.subjectReference,
        request.issuerAndTenant
    )
    resource = loadTrustedResourceMetadata(request.resourceId)
    policyBundle = loadApprovedPolicyVersion(request.policyContext)

    if subject.isAmbiguous or resource.isUnknown:
        return Indeterminate(reason="UNVERIFIED_IDENTITY_OR_RESOURCE")

    attributeSnapshot = pip.loadFor(
        subject,
        resource.organizationId,
        request.action,
        request.evaluationTime
    )

    if attributeSnapshot.isIncompleteOrStale:
        return Indeterminate(reason="ATTRIBUTE_UNAVAILABLE")

    if policyBundle.isMissingOrUntrusted:
        return Indeterminate(reason="POLICY_UNAVAILABLE")

    if hasPriorityDeny(subject, resource, attributeSnapshot):
        return Deny(reason="PRIORITY_RESTRICTION")

    evaluations = evaluateApplicableRules(
        policyBundle,
        subject,
        resource,
        request.action,
        attributeSnapshot,
        request.trustedContext
    )

    decision = combineAccordingToApprovedAlgorithm(evaluations)
    return decision.with(
        policyVersion=policyBundle.version,
        attributeVersion=attributeSnapshot.version,
        auditCorrelationId=request.correlationId
    )
~~~

**Indeterminate** in this example must be handled by the PEP as **no access**. If no policy applies, the engine may return **NotApplicable**; root policies and PEPs decide aggregation.

Real systems also require timeouts, bounded retries, circuit breakers, safe caching, version tracking, schema validation, separation between reads and state-changing operations, and audit protection.

## 25. Integrating a PDP into API/Java with clear responsibilities

In Java applications, permission checks can live in the **service layer**, pairing **Spring Security** for authentication/scopes with a policy client for fine-grained access decisions.

~~~java
@Service
public class ReportService {
    private final ReportRepository reports;
    private final PolicyDecisionClient policyClient;

    public ReportService(ReportRepository reports,
                         PolicyDecisionClient policyClient) {
        this.reports = reports;
        this.policyClient = policyClient;
    }

    @PreAuthorize("hasAuthority('SCOPE_reports:read')")
    public ReportDto readReport(UUID reportId, Authentication auth) {
        Report report = reports.findById(reportId)
                .orElseThrow(ReportNotFoundException::new);

        PolicyResult result = policyClient.evaluate(
                PolicyRequest.forRead(auth, report));

        // Permit is valid only once verified and obligations are fulfilled.
        if (!result.isVerifiedPermit()) {
            throw new AccessDeniedException("Access denied");
        }
        return ReportDto.from(report);
    }
}
~~~

**This snippet is an illustrative example and does not compile standalone**: `PolicyDecisionClient`/`PolicyResult` are conceptual types; the application must define how verified identity and resource metadata are obtained and how obligations are checked. In production, **result.isVerifiedPermit()** must verify source, policy version, mandatory obligations, and decision integrity if the PDP is remote.

Notes:

- Configure OAuth2 Resource Server, scope mapping, and **method security** properly if using **@PreAuthorize**.
- Never trust **organizationId** supplied by the client; read it from the backend-loaded report and verified identity.
- If the PDP errors, **never catch the exception and still return data**.
- Proxy-based method security has self-invocation cases that skip interception; do not rely solely on one annotation while ignoring other boundaries.
- Export, download, batch endpoints, GraphQL resolvers, and background tasks must also check permissions.
- For updates, handle **TOCTOU**: resource state can change between check and write; consider transactions, version checks, or conditional writes matching the data model.

## 26. Policy-as-code and PAP governance

A PDP is only as trustworthy as the governance over its input policies. The **Policy Administration Point** needs:

1. Designated **owners, reviewers, and approvers** for policy groups.
2. Policies stored as **versioned artifacts** documenting purpose, resources, actions, and tenant boundaries.
3. **Automated tests** covering Permit, Deny, NotApplicable, Indeterminate, and exceptions.
4. Review of **high-risk changes** such as adding broad Permits, reordering precedence, or removing denies.
5. Approved rollout processes: staging, canary/shadow evaluation where appropriate, and controlled rollbacks.
6. Verification that **all PDP nodes received the required policy version** before declaring rollout complete.
7. Tracking **break-glass** and temporary policies with owners, expiries, scope limits, and audits.
8. Emergency response mechanisms to restrict access if data leaks or residual access are detected.

**Shadow mode** evaluates new policies without letting them alter enforcement so old and new decisions can be compared. Never use a shadow “Permit” as real permissions before the release is approved.

Policies can live in repositories with CI/CD, yet **merely using Git does not equal control**. Approvals, tests, and deployment permissions must still be enforced.

## 27. Testing the PDP: decisions, freshness, and PEP enforcement

A solid test suite verifies both **PDP logic** and **API enforcement**.

| Case | Condition | Expected outcome |
| --- | --- | --- |
| T01 | ACTIVE Employee, right project, entitlement, and resource | Permit |
| T02 | ACTIVE Employee, wrong project | Deny or matching policy outcome; PEP blocks |
| T03 | Leaver Employee in target org | No Permit |
| T04 | Same person ACTIVE in `org-b` but Leaver in `org-a`, requesting `org-a` | No Permit |
| T05 | Missing critical attribute due to PIP timeout | Indeterminate; PEP returns no data |
| T06 | No matching policy | NotApplicable; PEP deny-by-default |
| T07 | Permit but masking obligation fails | PEP returns no raw data |
| T08 | Reader role attempting DELETE action | No Permit |
| T09 | Validly signed token with wrong audience | Blocked prior to/outside PDP |
| T10 | Token with read scope lacking ownership | Denied by policy/resource check |
| T11 | Cached Permit from before Mover | Invalidated or not used past freshness bound |
| T12 | New policy adds emergency deny, old node hasn't received it | Blocked per rollout and consistency controls |
| T13 | Client self-asserts admin role | No privilege escalation |
| T14 | Dev workload calls prod API | Deny |
| T15 | Account not reliably linked to identity | No Permit |
| T16 | Download API bypasses gateway | Integration test catches missing PEP |

A **PDP unit test** only proves engine behavior on simulated inputs. **Integration tests** on APIs/resource servers are required to prove Deny actually blocks data, including secondary APIs or mobile endpoints.

### Property-based or invariant tests

Invariants worth verifying:

- **Adding a high-priority Deny must not open new permissions** under the chosen combining contract.
- **Changing tenant in the request must not manufacture membership.**
- **Raising resource sensitivity must not increase access** unless policy permits it.
- **Leavers must not gain access via stale Permit caches** beyond approved SLA bounds.
- **PDP/PEP errors must not return resources** outside approved fallback paths.

## 28. Decision auditing and enforcement trails

To troubleshoot an authorization failure, you must know **what the PDP decided** and **what the PEP did**. Logging only HTTP 200/403 without policy version makes tracing discrepancies difficult.

Illustrative audit metadata example:

~~~json
{
  "eventId": "pbac-decision-2026-092",
  "correlationId": "req-774",
  "subjectRef": "iam-user-482",
  "subjectKind": "EMPLOYEE",
  "resourceRef": "org-a/report-42",
  "action": "READ",
  "policyId": "financial-report-read",
  "policyVersion": "v12",
  "attributeSnapshotVersion": "attrs-210",
  "pdpDecision": "DENY",
  "decisionReason": "PROJECT_MEMBERSHIP_MISSING",
  "pepEnforcement": "BLOCKED",
  "decisionLatencyMs": 12,
  "eventTime": "2026-11-23T09:30:00+07:00"
}
~~~

This is not a mandatory log standard. **Never log bearer tokens, refresh tokens, passwords, private keys, OTP seeds, or full HR files.** Store reference IDs, policy/attribute versions, non-sensitive reason codes, tenant/resource scopes, and enforcement outcomes.

For Permit decisions, **audits should distinguish logically permitted access from data actually returned**. For PEP errors, detect cases where **the PDP returned Deny yet the resource was still accessed**; this is a far graver signal than a routine 403.

## 29. Operational metrics and SLOs for PDPs

| Metric | Meaning | Breakdown dimensions |
| --- | --- | --- |
| **Decision latency p95/p99** | Policy evaluation latency | App type, region, risk tier |
| **Permit/Deny/NotApplicable/Indeterminate ratio** | Outcome distribution to spot anomalies | Never infer safety from low Deny counts |
| **PIP timeout / attribute stale rate** | Input data quality and freshness | HR, IGA, project, workload |
| **Policy version adoption** | Whether PDP nodes received needed policies | By cluster/tenant |
| **Unexpected deny rate** | Eligible users blocked | Joiner/Mover and targets |
| **Unauthorized allow findings** | Improper grants found via audits/tests | By sensitivity and root source |
| **Leaver residual access** | Access remaining active post-revocation | By API, token, local app |
| **Time to verified revocation** | Event to actual PEP refusal | By SLA/risk class |
| **Obligation execution failure** | Permit unable to fulfill mandatory security duties | Audit, masking, step-up |
| **Policy evaluation coverage** | Endpoints/actions actually checked | Including downloads, batches, admin |

No single latency or TTL threshold fits every system. A sensitive service's PDP may trade latency for higher freshness; however, speeding things up by **skipping authorization** is never a valid optimization.

SLOs should distinguish **PDP technical availability**, **decision accuracy**, and **time for revocations to take effect**. A PDP responding quickly using stale entitlements can still cause an incident.

## 30. Handling PDP failures and permission drift

An operational workflow can follow these steps:

~~~mermaid
flowchart TD
    A["Detect false deny / unauthorized allow / evaluation error"] --> B["Isolate subject, tenant, action, resource"]
    B --> C{"Which PDP decision?"}
    C -->|"Deny or NotApplicable"| D["Check policy, attributes, scope, and approvals"]
    C -->|"Indeterminate"| E["Check PIP/PDP error; do not grant access"]
    C -->|"Permit but improper access"| F["Check policy, PEP, and effective access"]
    D --> G["Identify authoritative source and version"]
    E --> G
    F --> G
    G --> H["Assess risk; block improper path per workflow"]
    H --> I["Fix policy/attributes/mapping/enforcement"]
    I --> J["Positive + negative tests; API readback"]
    J --> K{"Verified?"}
    K -->|"No"| L["Keep incident open, owner, deadline"]
    L --> J
    K -->|"Yes"| M["Audit, close case, strengthen controls"]
~~~

**False denies** can disrupt work, yet should never be fixed by granting blanket **Admin**. **Unauthorized allows** are security risks requiring priority impact assessment, blocking the improper path, reviewing historical access, and regression testing.

During investigations, never conclude “no leakage” if logs lack data or fail to track individual accesses. Reports must state observability limits.

## 31. Hands-on scenario: Mover and a PDP using stale data

**Context:** Employee Minh holds the Analyst role on Project Atlas. On 2026-12-01 at 09:00 +07:00, the project system confirms Minh transfers to Nova. IAM/IGA computes target access:

- **READ Atlas = Deny**.
- **READ Nova = Permit** once entitlement is granted.
- **DELETE reports = Deny** on both if only holding a read role.

Yet at 09:05, the Reports API still serves Atlas data. Investigation reveals the PDP node is evaluating an `approvedProjects = [Atlas]` snapshot from before 09:00.

### Identifying root causes

1. Verify whether the source event carried the right **effectiveAt** and version.
2. Verify whether IAM/IGA revoked Atlas roles/entitlements and granted Nova properly.
3. Check the PIP cache and which **attributeSnapshotVersion** the PDP node is using.
4. Check whether the JWT/session holds stale project claims, and whether the PEP reads those claims or calls the PIP.
5. Check whether **direct ACLs** or local app roles grant Atlas outside the PDP.
6. Check PDP responses and actual enforcement, avoiding confusion where the PDP says Deny yet the API still permits.

### Proper remediation

- Temporarily restrict Atlas access via authorized protective controls.
- Invalidate or refresh PIP/PDP caches by **source version**, without manually altering issued claims.
- Revoke necessary entitlements/ACLs and sessions/tokens to meet SLA.
- Verify results across **all nodes/routes** of the Reports API.
- Test **READ Atlas = Deny; READ Nova = Permit; DELETE = Deny**.
- Record when Atlas access was truly blocked and any unresolved exceptions.

### Self-check questions

**Question 1:** Is a PDP returning Permit enough to guarantee the user actually received effective access?

**Answer:** Not yet. The PEP must enforce the Permit along with obligations and necessary conditions; source data and policies must be accurate and fresh.

**Question 2:** Does a PDP returning NotApplicable mean Permit because no forbidding rule matched?

**Answer:** No. Under deny-by-default, without a valid Permit, access is not granted.

**Question 3:** Can an SSO session with strong MFA access Atlas after Mover?

**Answer:** Not if Atlas permissions have ended. Authentication assurance does not substitute for resource authorization.

**Question 4:** Does updating a group in the IdP automatically update every cache and old JWT?

**Answer:** No. Mechanisms to update attributes, caches, policies, and tokens aligned with revocation goals are required.

**Question 5:** If a bot's owner leaves the company, should the production bot be deleted immediately?

**Answer:** No. Transfer ownership, review personal credentials and entitlements; decommission only when the workload no longer has a valid purpose.

## 32. PDP deployment checklist in PBAC

| Question | Required evidence |
| --- | --- |
| Are PBAC terminology and policy model defined? | Scope of Policy-Based Access Control, engine, and decision contract |
| Do PAP/PDP/PIP/PEP have clear responsibilities? | Owners, data flows, enforcement paths |
| Do inputs cover subject/action/resource/context completely? | Stable identity, trusted tenant, backend resource metadata |
| Are subjects and accounts correlated accurately? | Source ID, issuer/sub, SCIM mapping; never rely on email alone |
| Are policies approved and versioned? | Policy owner, reviews, tests, rollout/rollback |
| Are Permit/Deny/NotApplicable/Indeterminate distinguished? | Response contract and default non-grant |
| Is a clear combining algorithm in place with deny-priority tests? | Conflict handling, exceptions, emergency revokes |
| Are obligations/advice semantics explicit? | PEP knows when to reject unenforceable Permits |
| Are deny-by-default and fail-closed enforced? | PDP/PIP failures do not return resources |
| Are object- and function-level authorization checked? | API/mobile/export/download all pass through PEP |
| Are token issuer/audience/scope validated? | IdP/OIDC, resource server, and claim mapping accurate |
| Are attribute sources and freshness explicit? | HRIS/IGA/project/workload authority matrix |
| Are cache keys/TTLs and invalidation accurate? | Policy version, attribute version, tenant, resource/action |
| Are multiple employments/tenants supported? | Never bleed roles from relationship A into B |
| Is Joiner accepted based on effective access? | Provisioning, MFA, Permit/Deny tests, readback |
| Does Mover revoke old rights and update the PDP? | Recompute rights, caches/tokens, and direct ACLs |
| Does Leaver block sessions/tokens and target permissions? | IdP, SCIM, RP, PEP, workload/PAT, residual access |
| Do workloads have dedicated identities/owners/rights? | Service catalog, environment, credential lifecycle |
| Are PDP decisions and PEP enforcement audited? | Correlation ID, policy version, reason, target, readback |
| Are dependency failures and rollouts tested? | Timeouts, stale data, mixed policy versions, rollback |

## 33. Summary

The **Policy Decision Point (PDP)** is the **access policy evaluation** hub in a **Policy-Based Access Control (PBAC)** approach. The PDP accepts requests from PEPs, uses trusted attributes and relationships supplied by PIPs alongside PAP-governed policies, and returns **Permit, Deny, NotApplicable, or Indeterminate** per contract. **The PDP does not replace the PEP**: only when enforcement points obey decisions and obligations does the system truly control access.

In **Joiner–Mover–Leaver**, **HRIS/sponsor sources** confirm employment relationships; **IAM/IGA** manages identities/entitlements; **IdP/SSO/MFA** provides authentication evidence; **SCIM** supports user/group provisioning; **RBAC/ABAC** contributes policy conditions; and **resource servers** enforce access on resources. **Workload/service accounts** have their own subjects, owners, and credentials. A trustworthy PDP requires **deny-by-default, fail-closed behavior, distinguishing errors from denials, policy/attribute versioning, controlled caching, negative tests, auditing, and target-system reconciliation** to prevent misprovisioning, curb **residual access**, and ensure every access decision is explainable and verifiable.
