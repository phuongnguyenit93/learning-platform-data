# Subject Attributes in ABAC: Subject Properties and IAM Identity Lifecycle Management

## 1. What Is a Subject Attribute?

In **Attribute-Based Access Control (ABAC)**, the decision to allow or deny an action is made from trusted attributes of the **subject**, **resource**, **action**, and **environment/context**, together with active policies. A **subject attribute** describes the subject requesting access, such as identity type, employment relationship status, organization, department, clearance, project assignment, or authentication assurance level.

For example, a company specifies that only employees with a **valid active employment relationship**, belonging to the Finance department, and approved for project Atlas may view Atlas financial reports. When someone sends a request, the system asks not only “are they logged in?” but also checks **employmentStatus**, **departmentId**, **approvedProjects**, and corresponding resource conditions.

A subject can be:

- **A human user:** employee, contractor, intern, partner, or person with multiple employment relationships.
- **A workload/service identity:** application, CI/CD job, bot, or service calling APIs without human interaction.
- **A client acting on behalf of a user:** carries both the client's identity and the delegated user's identity; the two permission scopes must not be mixed.

A subject attribute **is not access permission by itself**. The value **departmentId = Finance** only describes an attribute; policy must define how that attribute relates to actions on resources. Being in Finance **does not automatically** grant permission to view all financial reports without approval, role, scope, or other conditions.

In the **Joiner–Mover–Leaver (JML)** lifecycle module, subject attributes change based on **HRIS**, sponsor sources, projects, and IAM/IGA. If changes are not propagated to enforcement systems, **residual access** or **false denials** for authorized people can occur.

## 2. How Do Subject Attributes Differ from the Other ABAC Components?

| Attribute Group | Question | Examples |
| --- | --- | --- |
| **Subject attributes** | Who or which workload is requesting? What characteristics do they have? | employmentStatus, departmentId, organizationMemberships, clearanceLevel |
| **Resource attributes** | What properties does the resource have? | ownerOrganization, projectId, sensitivity, retentionClass |
| **Action attributes** | What kind of action is being requested? | READ, EXPORT, APPROVE, DELETE |
| **Environment attributes** | What is the request context? | timestamp, verified device state, inferred location |

Example:

~~~text
Subject:
  identityId = iam-482
  employmentStatus = ACTIVE
  departmentId = FINANCE
  approvedProjects = [ATLAS]
  clearanceLevel = INTERNAL

Resource:
  resourceId = report-42
  projectId = ATLAS
  classification = INTERNAL

Action:
  READ

Environment:
  currentTime = 2026-11-23T09:30:00+07:00

Decision:
  ALLOW only when policy and all relevant conditions pass
~~~

If the subject stays the same but the resource changes to **projectId = NOVA**, the outcome can become **DENY**. If the subject changes departments or their contract ends, the outcome can also change even though resource and action remain unchanged. This is the core of ABAC: **permissions depend on current values and relationships among attributes**, not solely a static list of roles.

## 3. Common Subject Attributes in IAM

| Attribute | Purpose | Common Authoritative Source | Risk If Incorrect |
| --- | --- | --- | --- |
| **identityId / subjectId** | Identifies subject stably | IAM, IdP per issuer/namespace | Access under wrong identity |
| **identityType** | Distinguishes employee, contractor, partner, workload | HRIS, sponsorship system, service catalog | Applying human policy to bots or vice versa |
| **employmentStatus** | Indicates whether employment relationship is active | HRIS or sponsorship source | Leaver still treated as ACTIVE |
| **employmentStart / end** | Defines effective dates | HRIS/contract | Early provisioning or late revocation |
| **departmentId / jobCode** | Classifies job position | HRIS | Assigning wrong role by department |
| **organizationMemberships** | Lists approved organizations | Authoritative membership source | Crossing tenant boundaries |
| **approvedProjects** | Assigned project scope | Project system/resource owner | Mover retains old project access |
| **clearanceLevel** | Permitted data handling level | Security approval workflow | Sensitive data exposure |
| **employmentCategory** | Employee, vendor, temporary… | HRIS/contractor management | Contractor receives regular employee rights |
| **manager / sponsor** | Owner approving, reviewing, and accountable | HRIS/sponsorship source | Account lacks valid sponsor |
| **privilegedEligibility** | Eligible to receive privileged rights | PAM/IGA/approval | Unauthorized privilege escalation |
| **assuranceLevel** | Assesses authentication level achieved when required by policy | IdP/verifier and assurance contract | Bypassing MFA/step-up |
| **workloadId / ownerTeam** | Identifies service and owning team | Service catalog/cloud IAM | Orphaned service account |
| **environment / workloadPurpose** | Binds bot to dev/staging/prod and function | Workload governance system | Dev workload accesses production |

Not every attribute should be carried in every token. An API that only needs to check project entitlements does not need a user's date of birth, phone number, or entire HR profile.

## 4. Subject Attributes vs. Roles and Entitlements

**Role-Based Access Control (RBAC)** typically makes decisions from roles, whereas **ABAC** uses flexible attributes and conditions. The two models can be combined and are not mutually exclusive.

| Concept | Example | Nature |
| --- | --- | --- |
| Subject attribute | departmentId = ENG | Information about the subject |
| Role | ReportReader | Group of permissions by responsibility |
| Entitlement | READ Atlas project reports | Specific permission at resource/system |
| Resource attribute | report.projectId = ATLAS | Resource attribute |
| ABAC policy | Allow READ only when subject belongs to report's project | Decision rule |

A role can also be represented as a **subject attribute** in a policy engine, but data source roles must remain clear: roles must originate from an **authorization grant decision**, never inferred from a user-submitted string.

### Combining RBAC and ABAC Example

~~~text
ALLOW READ(report) WHEN
    subject.hasRole("ReportReader", report.organizationId)
    AND subject.employmentStatus == ACTIVE
    AND report.projectId IN subject.approvedProjects
    AND subject.clearanceLevel >= report.requiredClearance
    AND noExplicitDenyApplies

OTHERWISE DENY
~~~

Comparing clearance only makes sense when the organization defines a clear **security hierarchy**. Do not use alphabetical character string comparison to infer levels.

**Having the role while missing ABAC conditions must result in denial.** Conversely, an employee with the right department and project who has not been approved for the required role does not automatically receive permission either.

## 5. Which Source Is Authoritative for Each Subject Attribute?

A common mistake is treating the **IdP as the system of record for every attribute** simply because the IdP issues SSO tokens. The IdP is often an **aggregator and distributor** of attributes, not the origin of business decisions for every field.

| Subject Attribute | Decision Source | Where Copies May Be Stored |
| --- | --- | --- |
| Employment status/start/end | HRIS or authorized sponsorship system | IAM, IdP, applications |
| Department, job code | HRIS | Directory, IdP, SCIM User |
| Project assignment | Authoritative project management source | IGA, IdP groups, applications |
| Security clearance | Security approval department/process owner | IAM/IGA, policy store |
| Approved role | IAM/IGA and resource owner per workflow | IdP group, SaaS role |
| Authenticator/assurance | IdP or trusted verifier | Token assertion and session per contract |
| Workload owner/purpose | Service catalog, operations platform | Cloud IAM, secret manager |
| Resource ownership | Data system or resource owner | Policy Information Point |

**Authority is per-field**, not a general ranking of systems. If HRIS and SaaS disagree on employmentStatus, do not assume the most recently updated record is right. Prioritize the **authorized source, effective events, and version**; SaaS reflects what account state or permissions **currently exist** there.

## 6. Identity Correlation: Ensuring Attributes Belong to the Right Person

Even accurate HR data is dangerous if IAM binds it to the **wrong account**. Distinguish:

- **Person:** the human individual recognized by the organization.
- **Worker/employment:** a specific work relationship, possibly spanning multiple contracts and periods.
- **IAM identity:** consolidated digital identity.
- **IdP subject:** subject identifier within the IdP's namespace/issuer.
- **Application account:** local or provisioned account.

An employee may change email or username, while identityId and verified links should remain stable under governance. **Never use email, display name, or phone number alone as the join key for data.**

For instance, an IdP issues the claim **sub = 482**. The number 482 is not globally unique across providers; evaluate **issuer + subject**. A SaaS account has its own id and may receive a client-managed SCIM **externalId**. IAM must maintain mappings among IDs by source and tenant.

### Three Correlation States

| State | Handling |
| --- | --- |
| **CONFIRMED_MATCH** | Has stable identifier or verified link; attribute matching allowed |
| **AMBIGUOUS_MATCH** | Multiple candidates or conflicting evidence; do not grant access based on result |
| **NO_VERIFIED_MATCH** | No trusted link yet; must investigate and create/update mapping safely |

**Do not auto-merge accounts just because emails match**; such a mistake can transfer one person's clearance, roles, or memberships to another.

## 7. Data Types and Semantics of Subject Attributes

Attributes can be strings, numbers, booleans, sets, objects, timestamps, or statuses. Policies must understand **normalized types and semantics**.

| Attribute | Suitable Type | Example | Pitfalls to Avoid |
| --- | --- | --- | --- |
| employmentStatus | Enum | ACTIVE, TERMINATED | Arbitrary comparisons with active/Active/1 strings |
| accountEnabled | Boolean | true/false | Confusing disabled account with no employment relationship |
| organizationMemberships | Namespaced set | [org-a, org-b] | Losing tenant context |
| approvedProjects | Set of stable IDs | [atlas, nova] | Matching by display name |
| clearanceLevel | Ordered enum | INTERNAL, CONFIDENTIAL | Lexicographical comparison instead of policy order |
| effectiveFrom/Until | Instant + timezone/semantics | ISO 8601 | Confusing date-only with UTC timestamp |
| departmentId | Canonical string/code | DEP-FIN-01 | Using displayName instead of ID |
| workloadPurpose | Enum or catalog ID | report-exporter | Unverified client-asserted value |
| assuranceLevel | Value per IdP profile | high-assurance | Inferring from MFA name without a contract |

**Empty values** carry multiple meanings: unknown, unreadable, not applicable, or genuinely having no relationship. Distinguish them via schema/source status. For example, **approvedProjects = []** may mean the subject has zero approved projects, whereas **approvedProjects = UNKNOWN** means insufficient data to conclude.

Do not coerce UNKNOWN into an empty set and silently mark it verified. When mandatory information is missing, access decisions should be treated as **not permitted** per policy, with an error state so operations can fix the data source.

## 8. Effective Time: Attributes Are Not Just Current Values

Subject attributes can change at an **effective date** different from when they are recorded. Distinguish:

| Timestamp | Meaning |
| --- | --- |
| **effectiveAt** | When the change takes business effect |
| **recordedAt/updatedAt** | When the source records the data |
| **receivedAt** | When IAM or connector receives the event |
| **evaluatedAt** | When the PDP evaluates the decision |
| **propagatedAt** | When copies at IdP/applications are updated |
| **verifiedAt** | When permissions at target are read back and verified |

For instance, on 23/11 HRIS records Lan's transfer from Project Atlas to Nova **effective 01/12**. If IAM revokes Atlas access immediately on 23/11, it can cause **false denial** before the work assignment changes. If by 01/12 the API still relies on Atlas permissions, that can become **residual access**.

For calendar-date **endDate** fields, there must be clear rules for the **last valid day** and timezone. Do not convert **2026-11-30** into a UTC instant if HR has not defined it. A pattern:

~~~text
employmentEndDate = 2026-11-30
semantics = "last effective day"
timezone = "Asia/Ho_Chi_Minh"
accessCutoff = 2026-12-01T00:00:00+07:00
~~~

This is a **policy example**, not fixed semantics across all HRIS products. When authorized emergency conditions apply, the access block time may be earlier than the regular schedule.

## 9. Multi-Valued Attributes and People with Multiple Employment Relationships

One person can simultaneously work for two units or hold separate contracts with multiple organizations. In that case, subject attributes **should not be just a single department or organization field** if actual permissions depend on each relationship.

Example:

~~~json
{
  "identityId": "iam-482",
  "employmentRelations": [
    {
      "employmentId": "emp-org-a-01",
      "organizationId": "org-a",
      "status": "ACTIVE",
      "approvedProjects": ["atlas"]
    },
    {
      "employmentId": "emp-org-b-07",
      "organizationId": "org-b",
      "status": "ACTIVE",
      "approvedProjects": ["nova"]
    }
  ]
}
~~~

When the **org-a** relationship ends, IAM must revoke entitlements and access **originating from org-a**, while retaining valid permissions for **org-b**. Using only a person-level **employmentStatus = ACTIVE** attribute and allowing every tenant can leave org-a permissions behind as residual access.

Policies should check an **active relationship matching the exact organization and resource requested**. Do not take the union of all roles across organizations and apply them across the board.

## 10. Architecture for Collecting and Using Subject Attributes

In an access control architecture, one typically finds:

- **Policy Information Point (PIP):** supplies attributes from HR, IAM, IdP, project registries, or entitlement stores.
- **Policy Decision Point (PDP):** uses attributes and policies to make decisions.
- **Policy Enforcement Point (PEP):** blocks or allows requests at API/gateway/service.
- **Policy Administration Point (PAP):** manages and approves policies.

~~~mermaid
flowchart TD
    H["HRIS / Sponsor<br/>employment, department, dates"] --> I["IAM/IGA<br/>identity mapping, approvals"]
    J["Project / Organization registry"] --> PIP["PIP<br/>trusted attributes"]
    I --> PIP
    IDP["IdP / SSO<br/>subject, authenticator, session"] --> PIP
    W["Workload catalog<br/>serviceId, owner, environment"] --> PIP
    User["User / Workload / OAuth client"] --> API["API / PEP"]
    API --> PDP["PDP<br/>evaluate subject + resource + action + context"]
    PIP --> PDP
    PAP["PAP<br/>versioned policies"] --> PDP
    PDP -->|"ALLOW / DENY / INDETERMINATE"| API
    API --> RES["Resource / data"]
    API --> AUD["Audit & reconciliation"]
    PDP --> AUD
~~~

PIP/PDP/PEP components may reside in one service or separate services. The critical requirement is that **real call paths cannot bypass the PEP**; data from the PIP must have adequate provenance and freshness for the PDP to decide.

## 11. How Do Subject Attributes Appear in IdP, SSO, and Tokens?

The **IdP** often synchronizes attributes from HRIS/IAM and issues identity information in an **OIDC ID token**, **UserInfo**, or **SAML assertion**. An **OAuth access token** may carry some attributes or only a reference identifier for the API to look up.

Illustrative claim payload example, **not a signed JWT token**:

~~~json
{
  "iss": "https://login.example.invalid",
  "sub": "idp-subject-482",
  "aud": "https://reports.example.invalid",
  "scope": "reports:read",
  "org_memberships": ["org-a"],
  "subject_type": "employee",
  "department_id": "dep-fin-01",
  "exp": 1796086800
}
~~~

**The claims org_memberships, subject_type, and department_id are custom claims**, not mandatory OAuth/OIDC fields. There must be a contract covering issuer, field names, value types, authoritative source, audience, and lifetime; never blindly trust claims sent by the client in an HTTP body/header.

### ID Tokens Do Not Replace Access Tokens

An **ID token** proves an authentication event to the client/RP per the OIDC protocol; it is not designed to replace an access token when calling APIs. Resource servers must validate the **access token** for issuer, audience, signature/introspection, expiration, scope, and policy. Having the **reports:read** scope also does not automatically confer permission to read every report.

**Claim presence alone does not prove freshness.** An issued JWT can continue carrying an old employmentStatus, role, or department until expiration. If policy requires earlier revocation, combine **policy recheck, token introspection, denylists, security epochs, or evaluated TTLs**.

## 12. Subject Attributes in SCIM Provisioning

**SCIM 2.0** is commonly used to create, update, and deactivate Users/Groups between IAM/IdP and applications. Some subject attributes map to the **core User schema**, such as userName, active, name, emails; enterprise attributes use the **Enterprise User extension**, such as department, employeeNumber, costCenter, or manager.

Illustrative payload example:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "externalId": "hris-worker-482",
  "userName": "lan@example.invalid",
  "active": true,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "E-482",
    "department": "Finance"
  }
}
~~~

Target applications may **not support every attribute** or may have custom mappings. SCIM returning success indicates only that it accepted/applied the operation per contract, **not that tokens/sessions and current ABAC decisions have automatically changed**.

Items to verify:

1. Do attributes originate from an authoritative source or just a copy?
2. Are the application's **SCIM id** and the provisioning client's **externalId** bound to the right identity?
3. Do attributes match the schema, mutability, uniqueness, and data types supported by the SP?
4. Is there a need to update a policy store or invalidate PDP caches beyond SCIM?
5. After Mover/Leaver, are **accounts, groups, roles, and effective permissions** read back?

## 13. Subject Attributes and Least Privilege Policy

**Least privilege** requires permitting only the minimum necessary actions. Subject attributes should not become an overly broad label like **trustedEmployee = true** that unlocks every resource.

A sound policy must examine a **specific set of conditions**:

| Condition | Illustrative Example |
| --- | --- |
| Subject has an active relationship | employment status = ACTIVE for the relevant relationship |
| Correct organization | membership belongs to the resource's organization |
| Correct project | subject.approvedProjects contains resource.projectId |
| Action approval | READ/EXPORT/APPROVE entitlement not expired |
| Sufficient data level | clearance meets resource classification |
| Appropriate authentication | step-up or phishing-resistant MFA if required by policy |
| No overriding deny | No approved suspension flag or risk restriction |

**Belonging to Finance is not enough to view every Finance report**; resource ownership and authorization must still be checked. **High clearance is not enough to delete data**; the DELETE action normally carries separate role/approval requirements.

Where multiple grant paths exist—such as groups, direct shares, and inherited roles—compute **effective access** rather than inspecting only a single user attribute.

## 14. Illustrative Policy Using Subject Attributes

Suppose a reporting API allows active employees assigned to a project to read reports of the same project:

~~~text
policy: read-project-report

subject.identityType == EMPLOYEE
AND exists relation IN subject.employmentRelations WHERE
    relation.status == ACTIVE
    AND relation.organizationId == resource.organizationId
    AND resource.projectId IN relation.approvedProjects
    AND relation.effectiveFrom <= now
    AND (relation.effectiveUntil == null OR now < relation.effectiveUntil)
AND action == READ
AND subject.hasEntitlement("REPORT_READ", resource.projectId)
AND resource.status != RESTRICTED
AND noHigherPriorityDeny

=> ALLOW
~~~

In this policy, **employmentRelations** is an illustrative organizational data model. A null effectiveUntil should be interpreted as **no known expiration** only if the authoritative source and policy define it explicitly; where data is incomplete, never grant indefinite access by default.

### Example Matrix

| Subject | Resource | Action | Expected | Reason |
| --- | --- | --- | --- | --- |
| Employee ACTIVE, Atlas approved | Atlas Report, same organization | READ | ALLOW | All conditions met |
| Employee ACTIVE, only Atlas approved | Nova Report | READ | DENY | Wrong assignment |
| Employee TERMINATED in org-a | org-a Report | READ | DENY | Relationship expired |
| Employee ACTIVE org-b, Leaver org-a | org-a Report | READ | DENY | Cannot use org-b relationship for org-a |
| Contractor ACTIVE, excluded by employee policy | Atlas Report | READ | DENY unless dedicated policy | Identity type not satisfied |
| Employee has project, lacks entitlement | Atlas Report | READ | DENY | Missing operation approval |
| Employee has READ permission | Atlas Report | DELETE | DENY | Action not granted |

Policy tests must include **DENY** cases to prevent cross-tenant and post-Leaver access.

## 15. Attribute Freshness and Caching

When the PDP receives subject attributes from a cache or JWT, **freshness** rules are essential. For example, HRIS just terminated a contract while the cache still lists ACTIVE; the API may continue granting access despite the business data changing.

Common solutions:

- **Short TTL** for attributes with high impact on permissions.
- **Event-driven invalidation** when receiving Joiner/Mover/Leaver or emergency revocation events.
- **Version/epoch** of identity or entitlement to compare against current state.
- **Request-time PIP lookup** for sensitive attributes when systems and SLAs allow.
- **Periodic snapshots and reconciliation** to detect lost events.
- **Controlled policy cache** with time limits and risk classification.

No single TTL suits all systems. A 30-minute TTL may be acceptable for low-sensitivity display data, yet far too long for blocking privileges after an urgent Leaver.

### Execution Timing Example

~~~text
businessAccessCutoffAt  = 2026-12-01T00:00:00+07:00
hrEventReceivedAt      = 2026-12-01T00:00:02+07:00
pdpAttributeUpdatedAt  = 2026-12-01T00:00:06+07:00
accessDeniedVerifiedAt = 2026-12-01T00:00:09+07:00
~~~

This is hypothetical data: verified latency from the cutoff is **9 seconds** at the tested API. It does not prove every other SaaS app and API updates at the exact same moment.

## 16. Unknown Data and Fail-Closed Behavior

An authorization request can encounter these situations:

| Situation | Interpretation | Safe Handling |
| --- | --- | --- |
| employmentStatus = TERMINATED | Information confirms relationship ended | DENY permissions derived from that relationship |
| employmentStatus = UNKNOWN | No evidence of status yet | Do not infer ACTIVE; handle per policy |
| PIP timeout | Cannot read attributes | Do not grant access without verification |
| Conflicting organizationId | Sources or mappings disagree | Investigate, do not pick a convenient value |
| Verified empty project list | No approved projects | DENY operations requiring a project |
| Client-supplied attribute | Untrusted source | Ignore or use only as request parameter, never as permission basis |
| Policy not found | No allowing rule | DENY under deny-by-default |

**Deny-by-default** means no allowing rule results in no permission. **Fail-closed** means security verification failures do not turn into ALLOW. However, system errors may need to return **503** or an operational message rather than faking a valid 403 result. Separate **decision = DENY** from **evaluation = INDETERMINATE/ERROR** in audits.

For workflows requiring availability, conditional exceptions or pre-approved trusted caches can be designed. Never allow a “PDP failure means ALLOW all” path on sensitive APIs.

## 17. Protecting Subject Attributes from Spoofing

Subject attributes drive security decisions and therefore require **provenance and integrity**.

Dangerous scenarios:

1. Client sends **X-Department: Finance** header and the API trusts it as ground truth.
2. Browser sends **role = admin** in a JSON request.
3. API decodes a JWT without verifying signature, issuer, or audience.
4. An application trusts claims from an unapproved issuer.
5. Accounts are linked to the wrong worker due to email reuse.
6. An overly privileged SCIM connector writes department or manager without approval.
7. A policy cache receives an old event and overwrites newer attributes.

Countermeasures:

- **Trust boundary:** specify which fields are client-supplied and which come from an authoritative PIP/IdP.
- **Cryptographic verification:** validate signature, issuer, audience, and expiration on JWTs/assertions.
- **Authenticated connectors:** use TLS, least privilege, and managed connector credentials.
- **Schema validation:** enforce types, namespaces, valid values, length, and canonicalization.
- **Strong identity correlation:** use stable IDs, never assert matches based solely on email/name.
- **Version/sequence handling:** prevent overwrites by out-of-order events.
- **Audit ownership:** every attribute change records actor, basis, and approval method.

Attributes such as **resourceId** or **tenantId** from URLs are *request context* rather than proof of authorization; cross-check against owners and memberships from trusted sources.

## 18. Subject Attributes and Personal Data

Using human attributes in ABAC does not mean distributing entire HR files to every application.

**Data minimization principles:**

- Supply only attributes required to evaluate published policies.
- Prefer **verified IDs/permission groups/conditions** over unnecessary detailed HR data.
- Do not use date of birth, home address, biometrics, or sensitive details as default conditions merely because HRIS holds them.
- Limit recipients, audience, lifetime, and claim synchronization scope.
- Restrict read access to audit reports because roles/departments/project assignments can be sensitive information.
- Define retention, lifecycle deletion, and compliance with applicable legal requirements.
- Never log raw tokens, session cookies, passwords, TOTP seeds, private keys, or recovery codes.

For example, instead of sending a **full home address** to an API that only needs to know the subject's organization, IAM should supply a **verified organizationId** or let the PDP query the required data. **Data minimization** both lowers leakage risk and simplifies claim and cache management.

## 19. Subject Attributes in the Joiner Lifecycle

For **Joiner**, foundational attributes arrive from authoritative sources before account creation or permission grants:

1. HRIS or sponsor confirms **person, worker/employment ID**, relationship type, start date, organization, and manager.
2. IAM verifies identity correlation and creates or links the digital identity.
3. Normalize **identityType, employmentStatus, department, jobCode, organization membership** per schema and authority matrix.
4. IGA or resource owner approves needed entitlements; do not infer admin rights from department alone.
5. IdP/SCIM distributes appropriate attributes to authorized applications.
6. PDP/PEP verifies **attribute values, effective time, and resource permissions**.
7. Reconcile gates: account exists, authentication ready, entitlement active, required allow/deny tests pass.

### Common Joiner Mismatches

| Mismatch | Consequence | Control |
| --- | --- | --- |
| Account created pre-start with ACTIVE attributes immediately | Premature out-of-window access | Effective-time policy and activation limits |
| Department taken from HR draft | Incorrect role | Verify source version and approval |
| Wrong person/account mapping | Leaks another person's permissions | Stable identity correlation |
| App has not received project assignment | False denial | Reconciliation and provisioning handling |
| Overly broad default role | Unauthorized allow | Least privilege and negative tests |

Do not close a Joiner merely because a User was created via SCIM. **Identity verified**, **technical account ready**, **MFA/SSO ready**, and **access verified** may be distinct gates.

## 20. Subject Attributes in the Mover Lifecycle

**Mover** changes role, department, project, or organization. This is when stale subject attributes easily create **privilege accumulation**.

Suppose Lan leaves Project Atlas and moves to Nova starting 01/12:

| Attribute | Before Mover | After Mover |
| --- | --- | --- |
| employmentStatus | ACTIVE | ACTIVE |
| departmentId | ENG | ENG |
| approvedProjects | [ATLAS] | [NOVA] |
| role | AtlasReader | Approved NovaReader |
| Atlas resource | Allowed to READ | Must DENY |
| Nova resource | Not yet READ | May ALLOW once granted |

Required workflow:

1. Read the **latest** source event along with effectiveAt and sourceVersion.
2. Recompute **expected attributes** and entitlements for the new role.
3. Propagate changes to IdP, PIP, and applications; if using SCIM, update User/Group per contract.
4. Revoke old direct ACLs, roles, groups, or project permissions—do not merely add new groups.
5. Evaluate **JWT claims and caches** holding the old project; handle tokens/sessions per revocation requirements.
6. Test **READ Atlas = DENY**, **READ Nova = ALLOW** when conditions hold, and read back at targets.

If a valid handover period exists, Atlas permissions may be retained under an **approved, time-bound exception with an accountable owner**; never let handover permissions become an indefinite state.

## 21. Subject Attributes in the Leaver Lifecycle

**Leaver** requires terminating access tied to an expired employment relationship. Determining attributes typically include **employmentStatus**, end date, organization membership, assignments, and approval state.

However, **updating employmentStatus = TERMINATED in HRIS does not automatically invalidate every token/session**. Layers to verify:

| Layer | What Must Be Controlled | Limitation |
| --- | --- | --- |
| HRIS/sponsor | Confirms relationship end date | Does not manage every app session |
| IAM/IGA | Recomputes target attributes/entitlements | Target permissions may update with lag |
| IdP/SSO | Disables account or blocks new authentication | Standalone app sessions may persist |
| SCIM | Deactivates/updates User/Group | Not a protocol for revoking all tokens |
| PDP/PIP | Stops using old ACTIVE status | Caches/propagation must be controlled |
| Resource server | Denies permissions on APIs | Offline JWTs may carry old claims |
| Local application | Revokes direct ACLs, PATs, sessions | Does not necessarily depend on IdP |
| Workload/service | Transfers owner, reviews secrets | Not every bot should be deleted when its owner leaves |

**Verification of completion** must be based on effective permissions at targets, time access was blocked, and per-system state evidence. If an API cannot yet be verified, keep that item in **PARTIAL/UNVERIFIED** rather than treating the entire Leaver as successful.

## 22. Workload Identity: Subject Attributes Are Not Just for Humans

For **service accounts** or **workload identities**, many HR attributes do not apply. Instead, subject attributes can include:

| Workload Attribute | Meaning |
| --- | --- |
| serviceId / workloadId | Stable service identifier |
| ownerTeam | Accountable team |
| environment | dev, staging, production |
| applicationId | Application owning the workload |
| deploymentIdentity | Workload identity in the runtime platform |
| allowedResources | Approved list/scope of resources |
| permittedActions | READ, WRITE, or specific API operations |
| credentialType / assurance | Credential type or machine authentication mechanism |
| lifecycleStatus | ACTIVE, SUSPENDED, DECOMMISSIONED |
| expiryAt | Lifetime of grant, assignment, or credential |

Example policy for a report-exporting bot:

~~~text
ALLOW EXPORT(report) IF
    subject.identityType == WORKLOAD
    AND subject.serviceId == "report-exporter"
    AND subject.environment == PRODUCTION
    AND subject.lifecycleStatus == ACTIVE
    AND subject.ownerTeam IS VERIFIED
    AND resource.organizationId IN subject.allowedOrganizations
    AND action IN subject.permittedActions
    AND token.audience == expectedResourceServer
    AND noExplicitDeny
~~~

Workloads should not depend on an employee tapping an **MFA push** on every API call. Use appropriate mechanisms such as **workload identity federation, managed identities, private keys/certificates, or short-lived tokens**, combined with minimal scopes/roles.

When a workload owner goes through **Mover/Leaver**, **transfer ownership**, review permissions, and examine personal secrets that person may have known. Do not automatically shut down a production bot with valid duties, yet do not leave **ownerless** machine accounts running indefinitely either.

## 23. Authorization at the API: Never Trust Client-Supplied Subject Attributes

Example request to the Reports API:

~~~http
GET /organizations/org-b/reports/42 HTTP/1.1
Host: reports.example.invalid
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
X-Department: Finance
~~~

The API **must not use X-Department** as proof that the caller belongs to Finance. This header can be set by the client. Similarly, **org-b** in the URL is only the requested resource, not proof of org-b membership.

Verification sequence:

1. Validate token/session **issuer, audience, signature/introspection, expiration, and revocation conditions**.
2. Determine stable **subject identity** from a trusted source.
3. Check **token scope** if the API uses OAuth.
4. Query/read subject attributes from an approved source, enforcing version/freshness.
5. Read **resource attributes** from backend, including true owner/tenant/project.
6. PDP evaluates policy over subject, resource, action, and context.
7. PEP enforces **DENY** or **ALLOW** faithfully; do not merely hide UI buttons.
8. Log the decision without storing credentials.

An API returning 403 on missing permissions can be a **correct denial**, not a bug to resolve by granting admin rights. If the token is valid but the subject lacks entitlements, do not allow access merely because SSO/MFA succeeded.

## 24. Pseudocode Example Implementing Policy and Freshness Checks

~~~text
authorize(request, verifiedSession):
    identity = requireTrustedSubject(verifiedSession)
    token = validateAccessTokenIfApplicable(
        verifiedSession,
        expectedIssuer,
        expectedAudience
    )

    resource = loadResourceFromTrustedStore(request.resourceId)
    action = mapRequestToAction(request)

    snapshot = subjectAttributeProvider.lookup(
        identity.id,
        resource.organizationId,
        currentPolicyVersion
    )

    if snapshot.unverified or snapshot.isStale or snapshot.isIncomplete:
        audit("ATTRIBUTE_UNAVAILABLE_OR_STALE")
        return DENY_OR_CONTROLLED_ERROR

    if not snapshot.hasCurrentAuthorizedRelation(resource.organizationId):
        return DENY

    decision = policyEngine.evaluate(
        subject = snapshot.attributes,
        resource = resource.attributes,
        action = action,
        environment = trustedContext(request)
    )

    if decision != ALLOW:
        auditDecision(decision)
        return DENY_OR_CONTROLLED_ERROR

    return ALLOW
~~~

The key point is that the **snapshot must bind to the exact subject, organization, and version**. If a worker uses an old HR event to overwrite newer data, the snapshot may look schema-valid while granting wrong permissions. Therefore, mechanisms are needed to handle duplicate events, late arrivals, and asynchronous processing.

Not every system must call HRIS directly on every request. A governed PIP/cache updated via events can be used, with latency/TTL evaluated according to resource sensitivity.

## 25. Account Reconciliation for Subject Attributes

A reconciliation run should compare **expected subject attributes** from authoritative sources against **observed attributes/permissions** in the IdP, policy store, and applications, then verify effective access.

| Comparison Item | Expected | Observed | Action on Mismatch |
| --- | --- | --- | --- |
| employmentStatus | ACTIVE/TERMINATED per HR | IdP/PIP copy | Update with version; inspect existing permissions |
| departmentId | Department code from HR | Claim/SCIM app | Fix mapping, check policy |
| organization memberships | Set of currently valid relations | User/group/tenant memberships | Revoke or grant per exact relation |
| approvedProjects | Latest assignment | Project membership and token claims | Remove old permissions, add new permissions |
| clearanceLevel | Approval from authorized unit | Policy store | Block permissions when evidence missing |
| assuranceLevel | IdP authentication result | Assertion/session trusted by RP | Step-up or deny |
| workload owner | Service catalog | IAM/cloud/secret manager | Transfer owner or open exception |
| effective access | Current policy decision | Real ALLOW/DENY at API | Fix PDP/PEP/cache bug |

If a connector cannot read an attribute due to missing permissions or timeout, the value should be **UNKNOWN**, never assumed to match. For accounts not linked to an identity, investigate before automatically granting or revoking on someone sharing the same email.

### What Counts as Evidence of Completion?

- Authoritative source and ID have been verified.
- Attribute values, version, and effective time match.
- Targets received and stored the desired data.
- PDP/PEP are using sufficiently fresh data.
- **Effective access** tested for essential ALLOW/DENY cases.
- Remaining open exceptions have an owner, risk level, and deadline.

## 26. Testing Subject Attributes

A good test suite needs both allow and deny paths. Examples:

| Case | Condition | Expected |
| --- | --- | --- |
| T01 | ACTIVE employee, right organization, project, and entitlement | ALLOW READ approved resource |
| T02 | ACTIVE employee, project mismatch | DENY |
| T03 | TERMINATED employee | DENY permissions of ended relationship |
| T04 | Employee active in org-b, Leaver in org-a | DENY org-a, retain org-b if eligible |
| T05 | Unverified department source | Do not ALLOW on untrusted attribute |
| T06 | Client self-sends role/admin header | No privilege escalation |
| T07 | JWT holds old department after Mover | Do not exceed freshness requirements |
| T08 | PIP timeout | Do not ALLOW automatically |
| T09 | Subject has matching role but wrong tenant | DENY |
| T10 | Dev workload calls prod resource | DENY |
| T11 | Prod workload has scope but lacks owner | Per policy: block/limit, open remediation |
| T12 | Rehire has old identity but new employment | Do not auto-restore old roles/grants |
| T13 | Date-only end date crosses timezone boundary | Properly transition from last valid day to cutoff |
| T14 | SCIM group updated but direct ACL remains | Detect residual access via effective access |

**Policy unit tests** verify logic only on mocked data. **Integration tests at the API/PEP** are also needed, because a valid policy can still be bypassed if an endpoint forgets to call the PDP or misuses caches.

## 27. Auditing and Operational Metrics

An ABAC decision should leave a trace of **subject → source attributes → policy version → resource/action → decision → enforcement**, while protecting personal data.

Example JSON audit metadata:

~~~json
{
  "eventId": "abac-decision-2026-081",
  "correlationId": "api-request-1042",
  "identityRef": "iam-482",
  "identityType": "EMPLOYEE",
  "sourceVersion": "hris-120",
  "subjectAttributesVersion": "attrs-241",
  "subjectAttributeFreshness": "VALID",
  "targetOrganization": "org-a",
  "resourceRef": "org-a/report-42",
  "action": "READ",
  "policyId": "report-read-v7",
  "decision": "DENY",
  "reasonCode": "PROJECT_MEMBERSHIP_MISSING",
  "enforcement": "BLOCKED",
  "occurredAt": "2026-11-23T09:30:00+07:00"
}
~~~

**Do not log raw access tokens or full HR profiles.** Log stable references, attribute versions, safe-level denial reasons, and proof that the PEP enforced the decision. Avoid disclosing other people's project lists or roles via public error messages.

| Metric | Operational Value |
| --- | --- |
| Attribute freshness lag | Delay from source change until PDP uses new value |
| Unverified subject mapping | Number of accounts lacking solid identity correlation |
| Missing/unknown critical attributes | Number of requests lacking enough data to decide |
| Mover stale assignments | Old project/department permissions still present |
| Leaver residual access | API permissions still ALLOW past cutoff |
| Policy enforcement coverage | Percentage of endpoints/operations enforcing authorization |
| Cross-tenant denial tests | Evidence of organization/tenant isolation |
| Time to verified remediation | Time from mismatch to target verification |
| Ownerless workload identities | Workloads lacking an accountable subject |

No single SLA suits all organizations. Metrics must be segmented by **resource sensitivity, subject type, and privilege level**, avoiding averages that mask a few dangerous access paths.

## 28. Practice Scenario: Project Change, Attributes Not Yet Updated

**Context:** Employee Minh is an Analyst on Project Atlas. On **01/12/2026 09:00 +07:00**, the authoritative project system transfers Minh to Nova. IAM received the event, yet a JWT access token issued at **08:50** still carries the old claim **approvedProjects = [Atlas]** until expiration at **09:20**. The Reports API validates JWTs offline and reads only that claim.

**Problem:** After 09:00, the API can still let Minh read Atlas reports even though the business decision revoked access. This is **residual access caused by a stale subject attribute in a token**, if policy requires revocation immediately or within a shorter SLA.

### Analysis

1. Identify Minh accurately via **issuer + subject** and identity correlation; do not infer from email.
2. Check the Mover event from the project source against **effectiveAt** and sourceVersion.
3. Verify IGA computed expected access: **Atlas DENY, Nova ALLOW when entitlements suffice**.
4. Inspect PIP/caches and JWT claims; changing IdP groups alone may not invalidate old tokens.
5. Check whether the resource server has **policy recheck, introspection, denylist, epoch, or TTL** aligned with risk.
6. Reconcile direct ACLs, local roles, and other SaaS permission paths.
7. Test at the API: **READ Atlas = DENY**; **READ Nova = ALLOW** once proper role/scope exists; **DELETE both = DENY** if role is read-only.

### Self-Check Questions

**Question 1:** Does having the Analyst role automatically allow viewing all reports?

**Answer:** No. Subject attributes and policies must consider project/organization, specific permissions, and resource attributes.

**Question 2:** Is HRIS the system of record for every attribute in ABAC?

**Answer:** No. HRIS is authoritative for designated workforce data; project registries, IGA, IdP, and service catalogs can be authoritative for other fields.

**Question 3:** Does changing department in the IdP automatically alter claims in an old JWT?

**Answer:** No. An already-issued JWT can keep old claims until expiration unless the resource server uses appropriate re-evaluation or revocation controls.

**Question 4:** Should a person who leaves org-a while holding a valid contract in org-b be locked out everywhere?

**Answer:** Not necessarily. Entitlements must be recalculated per relationship rather than using a single person-level status to bypass organization boundaries.

**Question 5:** Can an API receiving a department header from a browser use it immediately to grant access?

**Answer:** No. That is client-supplied data; security attributes must come from verified sources.

## 29. Subject Attribute Design Checklist in ABAC

| Question | Verification Requirement |
| --- | --- |
| Is the subject a user, partner, or workload? | Right identityType, namespace, and correlation source |
| Is there stable identity mapping? | person/employment/identity/account not joined by email alone |
| Does each attribute have an authoritative source? | Authority matrix, owner, and schema contract |
| Are data types/semantics clear? | Enum, boolean, set, instant, null/unknown distinguished |
| Are effective date and timezone defined? | effectiveAt, cutoff, source version |
| Are multiple employments/tenants supported? | Do not mix roles/clearance across relationships |
| Is personal data minimized? | Do not distribute HR profiles beyond need |
| Are claims/tokens verified? | iss, aud, signature/introspection, exp, and contract |
| Are subject attribute age limits enforced? | TTL, invalidation, PIP freshness, epoch |
| Are client-supplied attributes untrusted? | Backend/PDP uses trusted sources |
| Is deny-by-default/fail-closed policy present? | No ALLOW when missing or PIP errors |
| Are RBAC/ABAC combined properly? | Role, entitlement, subject/resource/action/context |
| Does Joiner grant right data and permissions? | Identity proofing, HR effective date, readback |
| Does Mover revoke old assignments? | Old tokens/caches and ACLs re-evaluated |
| Does Leaver block effective permissions? | IdP, SCIM, API, PAT, session, token, and audit |
| Do workloads have separate owners and policies? | serviceId, environment, action, scope, expiry |
| Are there positive/negative policy tests? | Cross-tenant, stale claim, unknown, and fail-closed |
| Is there decision and enforcement evidence? | Source/version, policy, PEP outcome, exception owner |

## 30. Summary

**Subject attributes** are characteristics describing the **subject requesting access** in an **ABAC** model. These values can reflect employment relationships, organization, department, assignments, clearance, approved roles, authentication levels, or workload identities. **Attributes are not permissions on their own**: the PDP must combine them with resource attributes, actions, context, and policies, while the PEP must enforce decisions along real access paths.

Across the **Joiner–Mover–Leaver** lifecycle, **HRIS/sponsorship sources** determine many workforce attributes; **IAM/IGA** correlates identities and governs entitlements; **IdP/SSO** distributes authentication info; **SCIM** assists User/Group synchronization; **RBAC/ABAC** combine roles and conditions; **resource servers** enforce effective access; and **service/workload identities** have separate attributes and lifecycles. To reduce **residual access**, organizations must ensure subject attributes reflect the **right subject, right source, right version, right effective time, sufficient freshness, and API-level enforcement**, while handling missing data, reconciling targets, and preserving audit trails.
