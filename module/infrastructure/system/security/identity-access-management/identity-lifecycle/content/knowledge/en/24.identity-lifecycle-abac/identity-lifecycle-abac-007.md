# Attribute Sources in ABAC: Trusted Attribute Sources for Access Decisions

An employee has already transferred out of Finance yet can still open financial reports because the authorization system reads a stale **department** attribute from a login token. A partner's contract expired, yet the application still accepts **contractStatus=ACTIVE** from a cache. Another API trusts an **X-Department** header sent by the caller, letting users claim they belong to a privileged unit. All three scenarios prove: **an ABAC policy can be logically sound yet still produce wrong decisions if attribute sources are untrusted or stale**.

An **attribute source** is a system or component that supplies or confirms attribute values used by an **Attribute-Based Access Control (ABAC)** system to evaluate access requests. That source may be an HRIS, directory, IdP, entitlement management service, resource database, device management platform, or runtime request context. No single source is automatically authoritative for **every** attribute.

This lesson belongs to the **ABAC** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, exploring identity lifecycle management under **Joiner–Mover–Leaver (JML)**: from verification, account creation, and provisioning to reviews and revocation upon role changes. It connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of reducing residual access.

After this lesson, learners can:

- Distinguish **attribute**, **attribute source**, **source of authority**, **claim**, **derived attribute**, and **policy input**.
- Classify attribute sources across **subject, resource, action, environment** and identify the data owner for each category.
- Describe how the **Policy Information Point (PIP)** supplies data to the **Policy Decision Point (PDP)** and why the **Policy Enforcement Point (PEP)** must enforce decisions at the exact resource.
- Design rules checking **authenticity, provenance, effective time, freshness, integrity, tenant scope, and attribute conflicts**.
- Assess the impact of **Joiner, Mover, Leaver** events on attribute sources, sessions, tokens, roles, machine accounts, and actual permissions.
- Establish workflows to reconcile, monitor, investigate, and audit **ABAC decisions** when attributes are missing, wrong, or slow to synchronize.

## 1. What Is an Attribute in ABAC?

**ABAC** decides whether an access request is allowed by evaluating **attributes of the subject, resource, action, environment, and related relationships** against policies.

Example report-reading policy:

~~~text
PERMIT if:
    subject.lifecycleState == "ACTIVE"
    AND subject.departmentId == resource.ownerDepartmentId
    AND subject.approvedDataLevel >= resource.classificationLevel
    AND action == "read"
    AND environment.authStrength >= policy.requiredAuthStrength
~~~

Pseudocode expresses **logical conditions**, not a directly executable standard ABAC language. Classification levels and authentication levels must be ordered within the policy system; one cannot compare strings like `"SECRET" > "INTERNAL"` without a hierarchy model.

Even this simple policy draws from multiple data sources:

- Employment status **ACTIVE** comes from HRIS or an IAM-normalized status.
- **departmentId** comes from an authoritative organizational record.
- **ownerDepartmentId** and **classificationLevel** come from the resource-owning source.
- **approvedDataLevel** comes from approval or entitlement governance workflows.
- **action** is derived from the endpoint/operation the API is actually handling.
- **authStrength** relies on trusted authentication evidence and IdP/app policy, not a client-asserted label.

**Important point:** ABAC does not become secure merely by writing complex policies. **Every decision-affecting attribute needs clear provenance, meaning, and trustworthiness.**

## 2. How Does Source of Authority Differ from Attribute Source?

These related terms are not strictly synonymous.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Attribute source** | System or component providing attribute values for evaluation. | IdP sends `department` in a token; PIP reads a directory. |
| **Authoritative source** | System designated by the organization as having authority to establish the true value of an attribute in a specific context. | HRIS owns `employmentStatus`; data catalog owns document `classification`. |
| **System of record** | Place storing business records under data governance processes. | Contract management system records contract end date. |
| **Derived attribute** | Attribute computed from one or more source fields via versioned rules. | `eligibleForFinanceAccess` computed from HR status, department, and approval. |
| **Claim** | Statement issued by a system, often carried in a token/assertion. | `department=FINANCE` inside an ID token. |
| **Policy input** | Concrete value received by the PDP to evaluate a request. | Department returned by the PIP at decision time. |

A **validly signed claim** proves it was issued by the right issuer and was not tampered with in transit; it **does not guarantee the claim content is still fresh, fits the context, or that the issuer holds authority over that attribute**.

For instance, the IdP issues a token containing department from directory data synced yesterday. The token signature is valid, yet HRIS confirmed a Mover this morning. If the PDP trusts the stale claim as current truth, access may be retained past its window.

### 2.1. Authority Belongs Per Attribute, Not Only Per System

Avoid establishing a blanket ranking like “HRIS is always more trusted than IdP in all situations.” Instead:

- HRIS may own **department, worker type, start date, termination date**.
- IdP may own **authentication state, MFA, and login session evidence**.
- IAM/IGA may own **approvals, policy eligibility, and approved permissions**.
- Applications or data catalogs may own **resource classification, owner, and scope**.
- MDM/EDR may provide **device compliance**, if device and signal are verified.
- Trusted server time systems may provide **request time**, never client-sent clocks.

Each attribute needs a **source authority matrix**: primary source, valid backup source, verification method, allowable data age, and behavior when the source is unreadable.

## 3. Four Core Attribute Groups

### 3.1. Subject Attributes

Attributes relating to the human or workload requesting access.

| Attribute | Possible Authoritative Source | Use in Policy |
| --- | --- | --- |
| **subjectId** | IAM/IdP within a verified namespace. | Links to the right person/account. |
| **workerType** | HRIS/contract system. | Distinguishes Employee from Contractor. |
| **engagementState** | HRIS/contracts + IAM lifecycle rules. | Blocks Leavers, suspensions, or pre-start hires. |
| **departmentId** | HRIS or designated org structure. | Restricts data by department. |
| **managerSubjectId** | HRIS or authoritative HR system. | Approval routing, reporting relationships. |
| **approvedAccessLevel** | IGA/business owner. | Permitted data classification level. |
| **privilegedEligibility** | PAM/IGA and approval workflow. | Prerequisites for activating privileged rights. |
| **group/role memberships** | Designated group/entitlement governance system. | RBAC combined with ABAC. |

Subject attributes must bind to the **right subject and engagement**, not just an email address. A rehired employee may retain the same Person ID while **permissions and effective dates belong to the new engagement**.

### 3.2. Resource Attributes

| Attribute | Typically Suitable Source | Risk If Source Is Wrong |
| --- | --- | --- |
| **resourceId** | Application database or registry. | Inspecting the wrong target resource. |
| **ownerDepartmentId** | Data-ownership management system. | Wrong-department user gains access. |
| **classificationLevel** | Data catalog, DLP, or authorized data owner. | Sensitive data labeled too low. |
| **tenantId / projectId** | Resource-owning application. | Cross-tenant/project data leakage. |
| **retentionState** | Data governance/records management. | Accessing restricted records under legal hold or expiry. |
| **resourceStatus** | Business service. | Allowing operations on locked/archived resources. |

Unauthorized users must never be allowed to **modify classification themselves** and then leverage that value to bypass policy. Resource metadata must be protected by write permissions and commensurate approvals.

### 3.3. Action Attributes

Examples: **read**, **write**, **approve**, **export**, **delete**, or **assign-role**. Trusted sources are the **API gateway or application executing the action**, after mapping endpoint and business semantics to a canonical action.

An API receiving `{"action":"read"}` sent by a client **must not trust it unconditionally** if the request actually invokes a data-deletion endpoint. The application must determine the action being performed and ask the PEP to enforce policy for the **real action + resource**.

### 3.4. Environment Attributes

| Attribute | Architecture-Dependent Trusted Source | Notes |
| --- | --- | --- |
| **requestTime** | Server/gateway with managed clock. | Timezone conversions, clock skew, holidays. |
| **networkZone** | Authenticated gateway/proxy, network configuration. | IPs do not reliably represent an individual or physical location. |
| **deviceCompliant** | MDM/EDR or device-posture attestation platform. | Signals expire and can go stale. |
| **authenticationContext** | IdP/OP with well-defined claims and signature checks. | Do not assume all `acr`/`amr` carry equal assurance. |
| **riskScore** | Risk engine with owner, inputs, and evaluation cadence. | Can shift rapidly; needs thresholds and missing-signal rules. |
| **sessionAge** | Authoritative session manager/token validation. | Pre-Mover/Leaver sessions may no longer qualify. |

**Environment is not arbitrary data callers can self-declare.** Client-supplied `X-Device-Trusted: true` headers, client timezones, or network names are untrusted inputs without verification mechanisms.

## 4. PEP – PDP – PIP Architecture in ABAC

An ABAC structure typically includes:

- **Policy Enforcement Point (PEP):** intercepts actions, sends access context to the decision point, and enforces outcomes.
- **Policy Decision Point (PDP):** evaluates requests against policies and returns decisions.
- **Policy Information Point (PIP):** retrieves/supplies required attributes from external sources to the PDP or decision service.
- **Policy Administration Point (PAP):** manages policies, versioning, approvals, and deployments.

This is a responsibility model, not a requirement for four separate servers. An application may embed PEP/PDP while the PIP queries a centralized data service.

~~~mermaid
flowchart TD
    HR["HRIS / contracts<br/>JML + worker state"] --> IGA["IAM / IGA<br/>Canonical subject + approval"]
    DIR["Directory / IdP<br/>groups, accounts, auth context"] --> PIP["PIP<br/>Attribute retrieval + validation"]
    IGA --> PIP
    DATA["Resource registry / data catalog<br/>classification, owner, tenant"] --> PIP
    MDM["MDM / Risk / trusted gateway<br/>device + request context"] --> PIP
    REQ["User or workload"] --> PEP["PEP at API / application"]
    PEP --> PDP["PDP<br/>Evaluate policy"]
    PIP --> PDP
    PAP["PAP<br/>policy + version + approval"] --> PDP
    PDP -->|"Permit / Deny / Indeterminate<br/>per engine model"| PEP
    PEP --> APP["Resource / business operation"]
    PDP --> AUD["Audit + Decision trace"]
    PEP --> AUD
    PIP --> AUD
~~~

### 4.1. Decisions Must Rest on Complete Context

A PEP should not pass only `userId` and `resourceId` and infer other fields from untrusted inputs. Bind:

1. Authenticated **Subject**, right issuer/tenant and account.
2. **Action** the endpoint is genuinely performing.
3. **Resource** queried by exact ID/owner, avoiding ambiguous aliases.
4. **Environment** measured by trusted components.
5. **Policy version**, decision timestamp, and attribute values used.

The PIP should supply **values plus provenance and freshness metadata**, or the PDP must have equivalent trust verification. Different ABAC systems represent metadata differently; there is no single mandatory JSON structure across all PDPs.

## 5. Source Authority Matrix: Designing Per-Attribute Ownership

Before writing hundreds of rules, build a matrix specifying **where each attribute comes from, how long it may remain stale, and how failures are handled**.

| Attribute | Authoritative Owner | Retrieval Mechanism | Required Checks | When Data Is Unavailable |
| --- | --- | --- | --- | --- |
| **employmentStatus** | HRIS/contract source, normalized by IAM. | Event stream, API, or synced store. | Source version, engagement ID, effectiveAt. | Do not grant rights needing ACTIVE relationship. |
| **departmentId** | Designated HRIS/org master. | IGA/Directory PIP. | Canonical code, source, Mover effective date. | Do not infer from email or arbitrary group. |
| **approvedRole/scope** | IGA and authorized owner. | Entitlement registry/API. | Approval ID, expiresAt, SoD. | Deny rights requiring unverified approval. |
| **resourceClassification** | Data owner/catalog. | Resource registry or app DB. | Resource ID, tag version, label-edit rights. | Never default resource to PUBLIC. |
| **resourceTenantId** | Data application/service. | Internal DB/resource service. | Tenant isolation and unspoofed ID. | Do not cross tenant boundaries. |
| **deviceCompliance** | Device-bound MDM/EDR. | Signed/verified device posture. | Device ID, freshness, issuer. | Block tasks requiring compliant devices. |
| **authStrength** | IdP with agreed claim meanings. | Session assertion/validated token. | Issuer, audience, expiration, `acr`/`amr` mapping. | Require step-up or deny sensitive tasks. |
| **requestTime** | PEP/PDP trusted clock. | Managed runtime clock. | Timezone, clock sync, window policy. | Deny or handle per app safety rules. |

**Fail closed** is a common principle for sensitive requests when vital data is untrusted; still, distinguish **DENY** (policy forbids) from **INDETERMINATE/ERROR** (unable to evaluate). For systems with physical safety or special availability needs, fallback paths must be explicitly designed and approved—never turning `missing=true` into **PERMIT**.

## 6. Persistent Identities and Binding Attributes to the Right Subject

Attributes from the **right source bound to the wrong user** can still cause data exposure. IAM must manage stable identifiers across systems:

| Identifier | Source or Scope | What to Remember |
| --- | --- | --- |
| **personId** | HRIS/IAM managing humans. | May link multiple engagements over time. |
| **engagementId** | HRIS/contracts. | Specifies the currently active work relationship. |
| **subjectId** | IAM canonical identity. | Used as policy join key within IAM scope. |
| **directoryObjectId** | Specific directory. | DN, UPN/email are not immutable IDs. |
| **`iss` + `sub`** | OIDC issuer and subject. | Never use `sub` alone across multiple issuers. |
| **SCIM `id`** | User ID issued by service provider. | Do not blindly reuse HR employeeNumber as target ID. |
| **Resource ID + tenant** | Resource-owning system. | Prevents mis-mapping across customers/projects. |

### 6.1. Example of Mis-Binding a Person Using Email

Employee A leaves. Sometime later, the old email address is reassigned to person B. If the PIP keys `approvedDataLevel` by email, B can receive **A's permission attributes** despite being a completely different person.

Prevention:

1. Use stable subject/engagement keys namespaced by source.
2. When email/UPN changes, update contact attributes without **auto-creating or merging identities**.
3. On rehire, verify the same Person while evaluating permissions on the new engagement.
4. On ambiguous mapping, route to verification; never use loose joins to issue PERMIT.

## 7. Direct Attributes vs. Derived Attributes

Attribute sources may provide **raw** values, or the system may compute **derived attributes**:

~~~text
HRIS: status=ACTIVE, departmentId=FINANCE
IGA: financeAccessApproval=APPROVED, expiresAt=...
Device management: compliant=true, observedAt=...

Derived attribute:
    financeReadEligible =
        engagementState == ACTIVE
        AND departmentId == FINANCE
        AND financeAccessApproval is valid
~~~

If `financeReadEligible=true` is persisted as a reusable field, record:

- **Input sources** and their IDs/versions.
- **Policy/derivation version** that computed the value.
- Computation timestamp, **start and end of validity**.
- Refresh rules whenever any input changes.
- Who may alter rules or override results.

A derived attribute computed yesterday may be invalid after a Mover or Leaver. **Never turn derived results into “permanent truth” without invalidation mechanisms.**

### 7.1. Avoiding Authority Loops

For instance, a `finance-readers` group is created by IAM from HRIS `department=FINANCE`; later a PIP uses membership in that group to infer **department=FINANCE**. If HRIS changes the department while group sync lags, the circular inference retains the old value.

Separate:

- **Department** defined by HRIS/org master.
- **Entitlement** approved and enforced by IAM/owner.
- **Group membership** as a downstream deployment state that can lag.

Do not treat target state as the authoritative source for origin values without explicit ownership rules.

## 8. Freshness, Validity, and Effective Time

In ABAC, **a value valid at time t₁ can be wrong at t₂**. Distinguish multiple timestamps:

| Timestamp Field | Meaning |
| --- | --- |
| **sourceEventTime** | When the source recorded the event. |
| **effectiveAt** | When the change takes business effect. |
| **observedAt / fetchedAt** | When the PIP received or retrieved the data. |
| **updatedAt** | When the record was last modified at source/copy. |
| **expiresAt / validUntil** | Until when the attribute/approval remains valid. |
| **evaluatedAt** | When the PDP made the decision. |
| **tokenIssuedAt / tokenExpiresAt** | Token timestamps if carried in claims. |
| **verifiedAt** | When actual target state was reconciled. |

**Freshness** differs from **validity**. An early-received event may not take effect until next week. Conversely, a late-arriving Leaver event with an earlier `effectiveAt` may require immediate revocation plus investigation of the residual access window.

### 8.1. Mover Effective at 08:00 Example

~~~text
30/11 16:00  HRIS announces Mover to Finance.
01/12 08:00  Mover takes effect.
01/12 08:01  PIP cache still returns departmentId=SALES.
01/12 08:03  New IdP token already has departmentId=FINANCE.
01/12 08:05  Application A still caches Sales role in yesterday's session.
01/12 08:10  Reconciliation detects Sales permissions not yet revoked.
~~~

At 08:01, the PIP cache can cause **false denials of new permissions** or **false allowances of old permissions**. At 08:05, even with a correct new IdP token, Application A's session still uses prior state. Those are **three distinct consistency layers**: HRIS authority, attribute cache, and application session.

### 8.2. TTL Is Not a Universal Formula

Attribute TTL (time to live) should depend on:

- Risk level of permissions using that attribute.
- Change frequency and required revocation window.
- Invalidation/event-push mechanisms.
- Source availability and latency.
- Whether PDP/PEP can recheck before sensitive actions.

For example, `employmentStatus` used to block Leavers requires far fresher data than a UI display name. **Do not apply the same TTL to every attribute just to simplify implementation.**

## 9. Attributes in IdP, OIDC/SAML Claims, and SSO Sessions

The IdP often acts as a **source of signed claims**, yet its limitations must be understood.

### 9.1. OIDC Claims

An RP may receive an ID token from the OP carrying claims such as `sub`, `iss`, `aud`, `auth_time`, `acr`, `amr`, and configured business claims.

Controls:

1. Validate **signature, issuer, audience, expiration, and protocol bindings** per OIDC flow.
2. Use **`iss` + `sub`** to link accounts within issuer context; do not assume email is a stable key.
3. Interpret business claims per **issuer contract**; do not blindly trust identically named claims.
4. Distinguish **ID tokens intended for RPs** from **access tokens intended for APIs**; resource servers should not accept ID tokens as API authorization bearers.
5. Assess **claim freshness**: a validly signed token can still carry stale permissions until expiration or re-evaluation.

### 9.2. SAML Attributes

A SAML assertion may contain attributes like department or groups. The SP must validate **IdP issuer, signature, audience, recipient, subject confirmation, and timestamps** per profile before using attributes.

**Accepting a valid SAML assertion does not mean every attribute inside it may dictate authorization.** Maintain mappings from issuer/NameID, allowlists of accepted attributes, and application permission rules.

### 9.3. Claim Snapshot vs. Online PIP Lookup

| Retrieval Method | Advantage | Limitation |
| --- | --- | --- |
| **Claims in token/assertion** | Verifiable issuer, reduces external lookups, convenient for SSO. | Snapshot at issuance time; can go stale after Mover/Leaver. |
| **Online PIP source query** | Uses fresher state, suitable for sensitive rights. | Latency, network failures, source load, availability. |
| **PIP cache with invalidation** | Cuts latency, supports high throughput. | Requires managing event ordering, TTL, cache keys, revocation signals. |
| **Materialized entitlement/attribute store** | Centralizes normalized data, aids audit and reconciliation. | Requires provenance, versioning, and reliable sync pipelines. |

No single architecture fits all cases. For sensitive access and rapid lifecycle changes, combine **data-age bounds, current-state rechecks, and appropriate revocation mechanisms**.

## 10. Directories and SCIM: Data Source or Synced Copy?

Directories, IdPs, and SaaS apps may all contain `department`, `manager`, `active`, or group memberships. Yet **sharing a field name does not guarantee identical semantics**.

Examples:

- HRIS `employmentStatus=TERMINATED`: employment relationship state.
- IAM `lifecycleState=LEAVER`: normalized workflow state.
- SCIM User `active=false`: service-provider account state per app mechanism.
- IdP account disabled: blocks authentication per IdP mechanism.
- App session `valid=true`: session still accepted by the app.

Do not infer from `SCIM active=true` that the employee still holds a valid contract. Nor can `SCIM active=false` be taken to mean all app tokens/sessions/API keys were revoked.

### 10.1. ID and Schema Differences

| Field | Source/Meaning |
| --- | --- |
| **Directory object ID** | Account identifier within a directory. |
| **SCIM `id`** | User ID assigned by the SCIM service provider. |
| **SCIM `externalId`** | Correlation ID provided by the SCIM client. |
| **SCIM `userName`** | Username at provider; may change per policy. |
| **OIDC `sub`** | Subject per issuer, not automatically the SCIM ID. |

The PIP must look up records via a **verified mapping table**, not just matching email, displayName, or manager name.

### 10.2. Attribute Provenance Across Sync Steps

~~~text
HRIS (source of authority for department)
       ↓  event + version + effectiveAt
IAM/IGA (normalizes and binds subject/engagement)
       ↓
Directory/IdP (copy for authentication and claims)
       ↓
SCIM User / application (target copy)
       ↓
PDP / PEP (controlled effective permission data)
~~~

At each step, know **when the value was updated, from which source, and whether it remains valid**. A copy in an application **does not become the authoritative source** for HR attributes simply because it is easiest for the PEP to read.

## 11. Resource Attributes and Risk of Resource-Label Tampering

ABAC policies often rely on **classification**, **owner**, **tenant**, **project**, or record state. Consequently, permission to edit resource metadata carries an impact equivalent to indirect administrative privilege.

### 11.1. Report Classification Example

~~~json
{
  "resourceId": "report-7301",
  "tenantId": "tenant-a",
  "ownerDepartmentId": "FINANCE",
  "classification": "CONFIDENTIAL",
  "dataOwnerSubjectId": "person-2088",
  "state": "ACTIVE",
  "metadataVersion": 12
}
~~~

If an employee can edit `classification` from `CONFIDENTIAL` down to `PUBLIC` without authorization checks, they can **downgrade the protection** of the document and make the PDP accept requests that should be denied.

### 11.2. Required Controls

- Only authorized **data owners/governance workflows** may change classification.
- Record **editor, version, reason, and approval** when changing sensitive labels.
- Use trusted resource/tenant IDs, avoiding cross-tenant resource references.
- Separate **system-computed** attributes from **user-entered** attributes.
- If classification is missing or pending, **do not default to PUBLIC**.
- For copied or exported data, verify classifications applied to copies per policy.

## 12. Environment Attributes: Trust Boundaries of Device, Network, and Time

Environment changes faster than most HRIS attributes. Context sources must be measured or attested at an **authoritative point**.

### 12.1. IP and Proxies

Applications may receive `X-Forwarded-For` or similar headers via reverse proxies. **Never trust these headers directly from the public Internet.** Accept them only from trusted proxies/gateways configured to strip/overwrite client-supplied headers.

An IP can also be a shared NAT/VPN gateway, not proof of an individual user's identity. IP-based policies should serve as supplementary signals, not authentication replacements.

### 12.2. Device Posture

`deviceCompliant=true` is trustworthy only if:

1. Device ID is bound to the physical device and account/session via an approved mechanism.
2. Signal source is an authenticated MDM/EDR or posture service.
3. Evaluation timestamp, TTL, compliance policy, and data integrity are verified.
4. A client-sent boolean is never accepted as proof.
5. Rules exist for lost devices, unenrolled devices, or compliance changes.

### 12.3. Time and Timezones

A policy restricting access to “business hours” must specify:

- Business timezone (for example **Asia/Ho_Chi_Minh**, if that is the unit's policy).
- Server/PDP time source with verified clock synchronization.
- Rules for holidays, weekends, and shifts.
- Conversion from **date-only** in HRIS to effective instants.
- Handling schedules across timezones and daylight saving transitions where applicable.

A user's device clock should never be the authoritative source for time-restricted access policies.

## 13. Rules for Handling Missing, Null, Stale, and Conflicting Data

Common situations:

| Condition | Example | Principled Handling |
| --- | --- | --- |
| **Missing** | PIP receives no department due to connector error. | Do not assume a default department; decide per missing-data policy. |
| **Null** | HRIS confirms no manager currently assigned. | Distinguish intentional null from a field omitted in a PATCH. |
| **Empty string** | `departmentId=""` after faulty data cleanup. | Do not treat as valid if schema disallows. |
| **Stale** | Group/role read from pre-Mover cache. | Check data age, invalidation, and fresh retrieval. |
| **Conflicting** | HRIS says FINANCE while directory says SALES. | Consult source authority matrix, log drift, never pick whichever yields PERMIT. |
| **Unverifiable** | Claim lacks valid issuer/signature or provenance. | Exclude from sensitive authorization policies. |
| **Out of scope** | Attribute fetched from tenant B for tenant A resource. | Reject/exclude from evaluation, investigate mapping. |
| **Future-dated** | Mover to Finance effective next week. | Do not use new value prior to effectiveAt. |
| **Expired approval** | Data access expired yesterday. | Do not treat approval as valid merely because record exists. |

### 13.1. Why Not Simply Pick the “Latest Timestamp”?

A record updated at 10:00 might describe an **event effective at 12:00**, while an older record updated at 09:59 remains the active value at 10:30. Conversely, a delayed Leaver event arriving at 10:00 may carry **effectiveAt=09:00**.

Picking attributes solely by **most recent arrival time** is error-prone. Systems must understand **authoritative source, version, effectiveAt, and evaluation time**.

### 13.2. Deny, NotApplicable, and Indeterminate

A PDP can represent outcomes such as:

- **Permit**: policy permits when conditions pass.
- **Deny**: policy explicitly denies.
- **NotApplicable**: no policy applies under the engine model.
- **Indeterminate**: cannot evaluate reliably due to error or missing data.

Outcome names depend on technology and policy-combining mechanisms. **The PEP should not convert NotApplicable/Indeterminate into Permit** without explicitly designed and approved safety rules. Distinguishing these outcomes aids root-cause visibility rather than logging every failure as an opaque “access denied.”

## 14. Protecting the PIP and Attribute Supply Chain

The PIP can become an attack target because it supplies decision-making data. If an attacker alters sources or spoofs responses, the PDP can grant false access even with bug-free policy logic.

### 14.1. Typical Risks

| Risk | Example | Countermeasure |
| --- | --- | --- |
| **Attribute spoofing** | Client sends `department=FINANCE`. | PEP/PIP reads only from authenticated authoritative sources. |
| **Unauthorized attribute write** | User edits own `approvedDataLevel`. | Write ACL/RBAC, approvals, and audit. |
| **Source impersonation** | Service spoofs HRIS/PIP endpoint. | TLS, mutual auth/service identity where applicable, issuer checks. |
| **Cross-tenant attribute leak** | PIP returns attributes of another tenant's user. | Tenant-scoped queries, namespaced IDs, negative tests. |
| **Cache poisoning** | Bad record cached long-term and served to many PDPs. | Integrity, cache keys, invalidation, TTL, provenance. |
| **Replay/stale data** | Reusing pre-Leaver assertion with permissions. | Token expiry, session invalidation, reading current lifecycle state. |
| **Overbroad connector credential** | PIP has read/write across entire directory. | Least privilege, secret manager, and workload identity. |
| **Sensitive attribute exposure** | Returning unnecessary HR/performance data to apps. | Data minimization, projection, and safe logging. |

### 14.2. PIP Should Have Minimal Needed Privileges

A PIP reading `departmentId` and `engagementState` does not need permissions to **change roles, reset passwords, or edit HRIS**. For source APIs, use dedicated service principals, minimal scopes, short-lived/rotated credentials, and anomalous-query monitoring.

PIPs also need query bounds to avoid filter injection, missing pagination, overload, or reading across tenants. External customer-managed data sources require approved trust contracts and schemas.

## 15. Normalizing Attribute Schemas and Semantics

Different systems can express the same idea using varying values:

~~~text
HRIS: workerType = "FTE"
IGA:  workerType = "EMPLOYEE"
IdP:  employmentType = "fulltime"
App:  localUserClass = "staff"
~~~

**Never compare raw strings across different systems without an approved mapping.** Standardize enums, data types, identifiers, and semantics.

### 15.1. Attribute Contract

An attribute contract might state:

~~~yaml
# Illustrative internal governance schema, not a mandatory ABAC standard.
attributeId: subject.engagementState
dataType: STRING
allowedValues: [PENDING, ACTIVE, SUSPENDED, TERMINATED]
authoritativeOwner: workforce-lifecycle-governance
sourceSystem: hris-primary
canonicalizationVersion: 3
identityKey: subjectId-plus-engagementId
effectiveTimeSemantics: event-effective-at
freshnessPolicy: security-critical
onMissingOrUnverifiable: INDETERMINATE
consumers:
  - finance-data-policy
  - workforce-application-policy
classification: INTERNAL
~~~

Note that `freshnessPolicy: security-critical` is a design requirement label, **not a specific TTL**. Implementation plans must define maximum age, invalidation, and outage handling based on risk.

### 15.2. Accurate Data Types

- Boolean `true` does not equal string `"true"`.
- Date-only `2026-12-01` differs from timestamp `2026-12-01T00:00:00Z`.
- `departmentId` must be a canonical code, not inferred from display names.
- One person can belong to **multiple projects/units**, so multi-valued attributes need explicit membership checks.
- Classification levels **PUBLIC/INTERNAL/CONFIDENTIAL** need an organization-defined order, not alphabetical sorting.
- **UNKNOWN** can be a distinct data state, not automatically equivalent to NONE or DENY unless defined by policy.

## 16. Attribute Sources in Joiner

### 16.1. Account Creation Does Not Mean Attributes Are Effective

A new hire may be pre-provisioned in the directory before their **start date**. HRIS lists `startDate=2026-12-01`, while the directory already holds `department=FINANCE` on 25/11.

If policy checks only `department=FINANCE`, the user gets early access. A sound Joiner policy normally requires **both relationship state and effective timestamp**:

~~~text
PERMIT Finance read if:
    subject.engagementState == ACTIVE
    AND trustedNow >= subject.activationAt
    AND subject.departmentId == FINANCE
    AND subject.financeAccessApproved == true
    AND accountState == ENABLED
    AND resource is within approved scope
~~~

`activationAt` should not be inferred from `recordCreatedAt`. If the start date is postponed, the workflow must receive the change and update data/roles/sessions per policy rather than granting access from a stale snapshot.

### 16.2. Source Chain in Joiner

1. HRIS/contract verifies Person, Engagement, Start date, worker type.
2. IAM links subject ID, avoiding duplicates or email collisions.
3. Directory/IdP receives normalized attributes and account in pending/valid state.
4. IGA evaluates baseline role/permission policies and extra approvals if needed.
5. PIP supplies attributes **effective at request time**.
6. PEP/PDP verifies user, resource, action, and environment conditions.
7. Applications are provisioned via SCIM/API where appropriate; actual permissions are verified post-activation.

**Do not declare Joiner complete merely because HRIS has a record or the PIP returns the right department.** Verify account status and permissions at target applications.

## 17. Attribute Sources in Mover

**Mover** is where ABAC shines because attributes like department, manager, project, assignment owner, and risk level can change even while IdP credentials stay intact.

### 17.1. Sales → Finance Example

| Attribute | Before 08:00 | After 08:00 | Authoritative Source |
| --- | --- | --- | --- |
| **engagementState** | ACTIVE | ACTIVE | HRIS/IAM. |
| **departmentId** | SALES | FINANCE | HRIS/org master. |
| **managerSubjectId** | manager-S | manager-F | HRIS. |
| **approvedScope** | sales-reports | finance-reports if approved | IGA/data owner. |
| **directoryGroup** | sales-reader | finance-reader after sync | Target Directory/SCIM. |
| **applicationSessionRole** | Sales snapshot | May not change immediately | App/session manager. |

Do not automatically allow FINANCE just because department changed if reading Finance still requires a **separate approval**. At the same time, do not keep SALES permissions until the next review cycle after the Mover took effect if policy mandates immediate revocation.

### 17.2. Common Failure Points

- HRIS updated, yet PIP cache retains old department.
- IdP issues old tokens because the session persists.
- SCIM Group update adds the new group yet fails to remove the old group.
- App holds direct local roles outside the directory.
- A temporary approval from an old project has not expired/been revoked.
- New manager does not yet exist in target provider, breaking update workflows.

**Remediation:** compute **expected attributes/entitlements** per authoritative sources and effective time, compare against **actuals in applications**, then revoke old permissions and update new ones per policy. **Successful MFA/SSO login does not prove Mover was fully applied.**

## 18. Attribute Sources in Leaver

In Leaver, crucial data includes **relationship state and termination timestamp**. Authoritative sources may be HRIS for Employees or contract/sponsor systems for Contractors per defined rules.

### 18.1. Processing Flow

1. Receive Leaver event containing `subjectId`, `engagementId`, `effectiveAt`, and source version.
2. Update canonical lifecycle state and mark attributes/approvals no longer valid.
3. Emit invalidation signals to relevant PIP caches/entitlement stores.
4. Disable IdP/account sign-in per policy; revoke tokens/sessions where capable.
5. Sync SCIM/APIs to disable app accounts and revoke Groups/roles/entitlements.
6. Handle standalone credentials (PAT/API keys), delegated access, and lingering privileges.
7. Reconcile critical APIs/resources; log exceptions whenever actual permissions cannot be verified.

### 18.2. Why Does `ACTIVE` Inside a Token Remain a Risk?

Suppose HRIS records `TERMINATED` at 17:00, yet an ID token issued at 16:50 carries `employeeActive=true` valid until 17:50. If the resource server trusts that claim without rechecking lifecycle state or using revocation controls, **the token can remain accepted throughout its lifetime**.

Architecture-appropriate countermeasures:

- Shorten token and cache TTLs for sensitive rights.
- Check **current lifecycle/entitlements** at API/PEP when needed.
- Revoke IdP/app sessions, refresh tokens, and grants per provider capabilities.
- Use denylists/token versions or policy invalidation where supported.
- Revoke local roles, SCIM accounts, and non-SSO credentials.

**Clearing ACTIVE in a directory does not automatically kill issued sessions.** Verify final enforcement paths and document any possible residual access window.

### 18.3. Rehire

If someone is rehired, the `Person` record may link to the same individual, yet **Engagement, approvals, and permission conditions must be re-evaluated**. Never auto-reuse `approvedRole=true` attributes, role groups, or tokens from a prior engagement.

## 19. Service Account and Workload Attribute Sources

ABAC applies not only to Employees. Workloads calling APIs also have **subject attributes**:

| Workload Attribute | Suitable Source | Purpose |
| --- | --- | --- |
| **principalId / serviceAccountId** | Cloud IAM / workload identity issuer. | Identifies exact machine identity. |
| **workloadId** | Trusted orchestrator/registry. | Binds principal to real job/service. |
| **ownerTeamId** | Service catalog and governance. | Lifecycle/permission-approval governance. |
| **environment** | Verified orchestrator or cloud metadata. | Separates production/staging. |
| **deploymentVersion** | CI/CD attestation or deployment system. | Constrains permitted workload versions. |
| **credentialValidity** | Issuer/token service. | Avoids expired or revoked keys/tokens. |
| **approvedApiScope** | IAM/API owner. | Grants exact needed read/write scope. |

Never trust `environment=production` self-sent by a workload without identity attestation. For example, a test job must not call production APIs simply by changing a label in an HTTP payload.

### 19.1. When a Workload Owner Leaves the Organization

When the engineer who created a service principal leaves:

- The service principal may need to stay operational if the workload is valid.
- **Owner team** and approvers must be transferred.
- Permission attributes and issued secrets must be reviewed; shared credentials may need rotation.
- Never keep a departed user's PAT as a permanent pipeline credential.
- When the workload retires, decommission principals, roles, credentials, and trust bindings.

Owner Leaver **does not automatically mean deleting all workloads**, yet machine permissions cannot be left orphaned.

## 20. ABAC Decision Process with Provenance

A system can represent an **attribute envelope** carrying both values and metadata:

~~~json
{
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "attributes": {
    "departmentId": {
      "value": "FINANCE",
      "sourceSystem": "hris-primary",
      "sourceRecordVersion": 24,
      "effectiveAt": "2026-12-01T08:00:00+07:00",
      "observedAt": "2026-12-01T01:00:30Z",
      "validated": true
    },
    "approvedDataLevel": {
      "value": "CONFIDENTIAL",
      "sourceSystem": "iga-access-governance",
      "approvalRef": "APR-501",
      "expiresAt": "2027-01-01T00:00:00+07:00",
      "validated": true
    }
  },
  "policyContext": {
    "policyId": "finance-read-access",
    "policyVersion": 7,
    "evaluatedAt": "2026-12-01T01:03:00Z"
  }
}
~~~

This is **illustrative internal JSON**, not an OIDC, SCIM, or XACML schema. `validated=true` on its own holds no security value; it must result from a trusted source-verification component, not a field callers can set themselves.

### 20.1. Retrieval and Evaluation Pseudocode

~~~text
authorizeRequest(request):
    subject = verifyAuthenticatedSubject(request)
    resource = resolveTrustedResourceAndTenant(request)
    action = deriveActionFromEnforcedEndpoint(request)

    if subject is invalid or resource is ambiguous:
        return DENY

    requirements = resolveRequiredAttributes(action, resource)
    attributes = {}
    for requirement in requirements:
        source = lookupApprovedSource(requirement.attributeId)
        result = fetchWithLeastPrivilege(source, subject, resource)
        if not verifyProvenanceIdentityTenantAndSchema(result):
            return INDETERMINATE
        if not isEffectiveAndFreshEnough(result, request.time):
            return INDETERMINATE
        attributes[requirement.attributeId] = result.value

    decision = evaluateVersionedPolicy(
        subject, resource, action, trustedEnvironment(request),
        attributes
    )

    recordDecisionTraceWithoutSecretsOrUnneededPII(decision)
    return decision
~~~

**Pseudocode is not a complete implementation.** The PEP needs safe **INDETERMINATE** handling, policy obligations/advice if supported, concurrency checks between evaluation and execution, final-operation checks, timeouts, and circuit breakers. For multi-step actions, permissions may need rechecking at commit time if data/relationships changed.

### 20.2. Decision Caching

Caching **PERMIT** decisions is riskier than caching plain display data because it can perpetuate access after Mover/Leaver.

Cache keys must consider **subject/engagement, resource, action, tenant, policy version, and relevant context**. Invalidation mechanisms are required when lifecycle, scope, resource classification, or permissions change. For sensitive rights, fresh evaluation or current-state checks at the PEP may be mandatory.

## 21. Handling Attribute Source Failures Without False Grants

| Incident | Consequence | Recommended Handling |
| --- | --- | --- |
| **HRIS outage** | Cannot verify latest lifecycle state. | Apply approved freshness rules, restrict sensitive rights when uncertain; open incident. |
| **Slow directory connector** | Stale group/department at IdP. | Compare against authority, measure lag and invalidate; do not treat old groups as valid by default. |
| **Stale IdP token** | Un-updated role/department snapshot. | Check token lifetime and current API policy when needed. |
| **Resource catalog missing classification** | Risk of treating sensitive data as PUBLIC. | Do not grant above threshold when unlabeled; demand classification. |
| **Device posture unreachable** | Cannot prove device compliance. | Enforce policy for unavailable mandatory signal; never trust client flags. |
| **Tenant mapping error** | Fetching another user's/customer's attributes. | Block access and investigate mapping; avoid blind retries causing leaks. |
| **Delayed Leaver event** | ACTIVE attribute lingers past end time. | Prioritize revocation, investigate residual window, reconcile. |
| **Failed cache invalidation** | Old rights persist despite accurate source data. | Trim TTL/denylist appropriately, alert and verify at PEP. |
| **SCIM update succeeds yet app role unchanged** | App ABAC sees different permissions than expected. | Read back local entitlements, role mappings, and sessions. |

Do not lump all errors into “User lacks permission.” Classifying **missing data**, **wrong source**, **policy denial**, and **provider timeout** targets remediation at the right layer and prevents unnecessary role or password changes.

## 22. Tracing and Auditing Attribute Sources

Every major ABAC decision must explain:

1. **Who/what** requested access, and how the subject was authenticated?
2. What were the **resource** and **action**, in which tenant/dataset?
3. Which **Policy ID/version** applied?
4. **Which attributes were used**, which source owned them, and which data version?
5. When were attributes **fetched, verified, and effective**?
6. Was the outcome **Permit/Deny/Indeterminate** (or engine equivalent), and why?
7. Which operation did the **PEP actually permit/deny**?
8. Were any **JML, approval, exception, or incident** events involved?

### 22.1. Minimum Evidence

| Field | Reason to Store |
| --- | --- |
| **eventId / traceId** | Correlates PEP, PDP, PIP, and app logs. |
| **subjectId / engagementId** | Proves right person and active relationship. |
| **resourceId / tenantId / action** | Locates controlled object and operation. |
| **policyId / policyVersion** | Reconstructs decision logic. |
| **attributeId / sourceId / sourceVersion** | Identifies source and dataset version used. |
| **observedAt / effectiveAt / evaluatedAt** | Assesses freshness/validity and response latency. |
| **trust/freshnessValidationOutcome** | Separates verified values from untrusted ones. |
| **decision / enforcementOutcome** | Distinguishes PDP decision from PEP action. |
| **exceptionId / owner / dueAt** | Tracks unclosed findings. |

Data-minimized log example:

~~~json
{
  "eventType": "ABAC_ACCESS_DECISION",
  "traceId": "access-20261201-0481",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "resourceId": "report-7301",
  "tenantId": "tenant-a",
  "action": "read",
  "policyId": "finance-read-access",
  "policyVersion": 7,
  "attributeSources": [
    {"attributeId": "subject.departmentId", "sourceId": "hris-primary", "sourceVersion": "24"},
    {"attributeId": "resource.classification", "sourceId": "data-catalog", "sourceVersion": "12"}
  ],
  "attributeValidation": "PASSED",
  "decision": "PERMIT",
  "enforcementOutcome": "ALLOWED",
  "evaluatedAt": "2026-12-01T01:03:00Z"
}
~~~

This is an **illustrative audit schema**, not a standard PDP format. For sensitive HR data, store **source/version/references** instead of full attribute values. Audits require access restrictions, integrity protection, retention schedules, and purpose-bound retrieval.

### 22.2. Do Not Store Credentials in Traces

Never log **passwords, OTPs, raw SAML assertions, ID/access/refresh tokens, session cookies, API keys, client secrets, or private keys** to investigate ABAC. Values reusable for access must be stripped from logs; retain only safe metadata.

**“PDP returned PERMIT”** differs from **“API permitted the operation.”** Incident investigations need both decision traces and enforcement logs, since a PEP might skip policies or an app might expose alternate paths.

## 23. Case Study: Department Change Yet Access Persists Due to Stale Attribute

**Context:** An organization uses HRIS as the source for `departmentId`, IGA for permission approvals, and ABAC in its reporting application. Employee Minh moves from **SALES** to **FINANCE**, effective 08:00 on 01/12. The system uses a PIP cache to cut latency.

| Hypothetical Time | Event | Observation / Impact |
| --- | --- | --- |
| **30/11 16:00** | HRIS emits Mover, effective 01/12 08:00. | Future-dated event; do not change rights prematurely. |
| **01/12 08:00** | IAM confirms departmentId=FINANCE effective. | Old SALES permission attribute is no longer valid to use. |
| **01/12 08:01** | App's PIP still returns `departmentId=SALES`. | Stale cache can yield wrong Sales data PERMIT. |
| **01/12 08:02** | A read request for Sales data is accepted by PEP. | Residual access signal needing investigation. |
| **01/12 08:03** | Audit compares PIP source version with HRIS, detects drift. | Pinpoints fault source and risk window. |
| **01/12 08:04** | IAM sends invalidation; app restricts old access per policy. | Shrinks out-of-scope access during sync. |
| **01/12 08:06** | PIP returns departmentId=FINANCE with right version. | Attribute fixed, yet does not prove all sessions updated. |
| **01/12 08:08** | App inspects old sessions and effective permissions. | Finds/revokes lingering local role or Sales claim cache. |
| **01/12 08:10** | Authorized permission tests confirm Finance allowed and Sales denied. | Evidence to close drift within tested scope. |

### 23.1. Lessons Learned

1. **ABAC policy syntax was fine**, yet the PIP pulled attributes from a stale cache.
2. **HRIS updating accurately** does not automatically guarantee APIs use the right data.
3. Fresh IdP or SCIM updates do not automatically revoke earlier **application sessions**.
4. Measure **attribute freshness and effective access**, not solely connector HTTP successes.
5. Invalidation must address **source versions, caches, tokens/sessions, and related local entitlements**.
6. Finance access needing separate approval must still be approved even though Minh changed departments.

### 23.2. What If the Event Were Leaver Instead of Mover?

If HRIS confirmed Minh **TERMINATED**, risk is higher because authentication paths and app rights must all terminate per policy. Prioritize disabling IdP, revoking sessions/credentials, deprovisioning accounts, blocking PERMITs relying on stale `ACTIVE`, and testing whether APIs still accept old tokens.

## 24. Metrics for Evaluating Attribute Source Quality

| Metric | Suggested Measurement | Risk Detected |
| --- | --- | --- |
| **Percentage of attributes with authoritative owner** | Policy attributes with clear source/owner/contract ÷ total attributes in scope. | Ownerless attributes. |
| **Verified identity mapping rate** | Subject-attribute mappings matching right person/engagement/tenant ÷ total mappings. | Mis-linked people or tenants. |
| **JML propagation latency** | From effectiveAt until PIP/PEP verified using new state. | Residual access during Mover/Leaver. |
| **Attribute freshness compliance rate** | Values in decision traces within policy age limit ÷ attribute uses. | Stale caches/tokens. |
| **Cross-source conflict count** | Cases where authoritative source and copies disagree. | Wrong mapping, connector drift. |
| **Indeterminate decision rate** | Decisions unable to evaluate due to missing source/attribute ÷ total decisions. | Reliance on low-availability sources. |
| **Decisions audited with full provenance** | Decisions having policy version, attribute source/version, timestamps, and enforcement outcome ÷ total auditable decisions. | Difficulty explaining or investigating. |
| **Verified false PERMITs from stale attributes** | Cases accepting requests with expired/unauthorized data. | Controls bypassed via stale data sources. |
| **Percentage of APIs enforcing PEP** | Sensitive resources genuinely enforcing suitable policy ÷ resources requiring checks. | Access paths bypassing PDP. |
| **Leaver accounts still accepted by APIs** | Post-termination access verified within scope. | Slow revocation, residual tokens/sessions. |
| **Percentage of data classifications with owner** | Resources having governed classification labels ÷ total resources needing classification. | Downgraded protection via faulty metadata. |
| **Overdue attribute exceptions** | Missing/stale/conflicting cases unresolved past deadline. | Security debt from poor data quality. |

Avoid setting a single fixed TTL or percentage threshold across all sources. Each metric must specify **scope, policy, observation source, coverage level, and systems lacking evidence**.

## 25. Attribute Source Design and Operations Checklist

1. Have **attribute source**, **authoritative source**, **claim**, **derived attribute**, and **policy input** been distinguished?
2. Does every attribute used for PERMIT have an **owner, namespace, schema, provenance, effectiveAt, and freshness bound**?
3. Are **subject, resource, action, and environment attributes** cleanly classified?
4. Does the system accurately bind **subjectId, engagementId, issuer + sub, SCIM id, resourceId, and tenantId**?
5. Is **email/displayName** prevented from acting as the sole join key for permission attributes?
6. Do PIP/PDP/PEP have **trust boundaries**, service-to-service authentication, and least-privilege query rights?
7. Are client-sent attributes (department, tenant, role, device compliance, network zone) **verified or discarded when unauthoritative**?
8. Is there a **source authority matrix** covering HRIS, IdP, IGA, directory, resource catalog, MDM, and applications?
9. Is there a mechanism distinguishing **missing, null, stale, expired, conflicting, future-dated** instead of defaulting to PERMIT?
10. Are OIDC/SAML tokens checked for **issuer, audience, signature, expiration**, and contract-based claim meaning?
11. Is it understood that claims/tokens/sessions are **snapshots** that may not reflect the latest JML?
12. Is resource classification/ownership protected from unauthorized edits that downgrade protection?
13. For actions, does the API/PEP derive the **real action** from the endpoint instead of trusting caller-supplied fields?
14. For environment, are **device posture, network/proxy, and trusted time** sources verified?
15. Does **Joiner** enforce Start date/activationAt and approvals before ABAC grants access?
16. Does **Mover** update attributes at the right time, invalidate stale caches/claims, and **revoke old permissions**?
17. Does **Leaver** block permissions relying on stale `ACTIVE`, handle sessions/tokens, SCIM/apps, and non-IdP API credentials?
18. Do workload/service principals have dedicated owners, trust, scopes, environments, and credential lifecycles?
19. Do PIP/PDP distinguish **Deny/NotApplicable/Indeterminate** and fail safe per policy rather than allowing when sources error?
20. Is there reconciliation across **authoritative source → PIP attributes → PDP decision → PEP enforcement → application access**?
21. Are **source versions, cache TTL/invalidation, event ordering, retries, and rehired accounts** controlled?
22. Can logs reconstruct **policy version, attribute provenance, effectiveAt, decision/enforcement** without raw tokens, passwords, or unnecessary PII?
23. Are metrics tracked for **attribute drift, freshness, missing/conflict, false PERMITs, and post-JML residual access**?

**Key Takeaways:** **Attribute sources in ABAC determine the trustworthiness of policy inputs.** A correct rule is unsafe if attributes arrive from the **wrong source, wrong person, wrong tenant, wrong timestamp, or a stale copy**. IAM designs must define **authoritative sources per attribute**, protect retrieval paths across **PIP–PDP–PEP**, verify provenance/freshness/effectiveAt, handle missing/conflicting values under safe policies, and reconcile at execution systems. Tying these controls to **Joiner–Mover–Leaver**, IdP/SSO/SCIM, and service accounts enables timely permission changes, detects faulty decisions, and reduces residual access explainably under audit.
