# Assigning Canonical Attributes During Identity Enrollment

When an employee joins an organization, HR systems may send values such as employee ID, full name, department, job title, and start date. However, each target system may name fields differently, use different department codes, or interpret account statuses in its own way. If IAM copies raw data directly without validation and normalization, identities can be misbound, granted incorrect permissions, or fail to have access revoked when employment relationships change.

**Assigning canonical attributes** is the process of ingesting attributes from authoritative sources, verifying data meaning and quality, transforming them into a **unified identity model**, and then mapping them in a controlled manner to the IdP and consuming applications. This is a vital step in **Identity enrollment**: registering an identity trustworthy enough for subsequent account creation, authentication, SSO, authorization, and lifecycle governance steps to operate accurately.

This lesson belongs to module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** on identity lifecycle management under **Joiner–Mover–Leaver (JML)**. It focuses on assigning canonical attributes for employees, contractors, and related principals, while practically connecting **HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, learners can:

- Distinguish source attributes, IAM canonical attributes, target-system account attributes, and access permissions.
- Build an attribute mapping table specifying authoritative sources, data types, validation rules, and update semantics.
- Explain key considerations when synchronizing attributes via **SCIM**, issuing claims via **OIDC/SAML**, and using attributes in **RBAC/ABAC**.
- Handle missing, malformed, duplicate, conflicting, time-varying attributes, and rehire scenarios.
- Trace why an identity holds specific attributes or permissions and verify data in target systems.

## 1. What is a canonical attribute, and why assign it?

An **identity attribute** is a piece of information about a principal: identifier, relationship type, name, department, org unit, status, or manager. A **canonical attribute** is an attribute standardized by IAM in terms of **name, meaning, data type, valid value set, authoritative source, and update rules**.

For example, three sources may represent the same concept differently:

| Source system | Field | Value | Business meaning |
| --- | --- | --- | --- |
| HRIS A | `dept_code` | `FIN` | Finance Department. |
| HRIS B | `organizationUnit` | `Finance` | Finance Department. |
| Contractor system | `cost_center_unit` | `D020` | May be a cost center code; **not necessarily** equivalent to a department. |

IAM can normalize the first two values into `departmentId=FINANCE` after consulting a governed code table. Never automatically map `D020` to `FINANCE` without a formal mapping rule; **similarly named fields can express different concepts**.

Assigning canonical attributes helps:

1. **Identify the right person:** use stable principal IDs and source keys to link accounts.
2. **Grant consistent permissions:** compute roles/permissions from verified attributes instead of depending on per-system field names.
3. **Synchronize with control:** transfer data to the IdP and applications via SCIM/APIs with proper types and semantics.
4. **Drive lifecycle updates:** when transferring departments, suspending, or leaving the organization, systems receive semantically accurate updates.
5. **Maintain auditability:** trace current attributes back to source, version, effective time, and change decisions.

**Assigning canonical attributes is not granting access.** For instance, `departmentId=FINANCE` is only information about the principal; the `finance-report-read` permission is granted only if RBAC/ABAC policies and applicable approvals permit it.

## 2. Separating data layers in enrollment

A common design flaw is mixing information about the *person*, *engagement*, *accounts*, and *entitlements* into a single object without knowing which field belongs to which layer.

| Layer | Question | Example | Principle |
| --- | --- | --- | --- |
| **Person/Subject** | Who is this principal? | `subjectId=person-1042`. | Has a stable identifier, never reused for another person. |
| **Engagement** | What relationship does the principal have with the organization? | `engagementId=EMP-5812`, `workerType=EMPLOYEE`, `startDate`. | One person can have multiple periods or types of relationships. |
| **Identity profile** | Which attributes does IAM currently trust? | `departmentId`, `managerSubjectId`, `lifecycleState`. | Includes source, version, quality, and effective time. |
| **Account** | Where does the principal hold accounts? | `idpAccountId`, `scimUserId`, `userName`. | One principal can hold multiple accounts. |
| **Credential** | How is the account authenticated? | Passkey, password, certificate, token. | Protected and lifecycle-managed separately; never store secrets in attribute profiles. |
| **Entitlement** | What permissions does the account/principal hold? | Role, group, API scope, or data scope. | Determined by policy and subject to revocation. |

For example, employee Hà transfers to a new department: Hà's `subjectId` usually **stays the same**, while `departmentId`, `jobCode`, and application permissions change at the effective time. If Hà leaves and is later rehired, the *Person* profile may be linked after verification, whereas the **new engagement** requires a new start date and fresh access approvals.

### 2.1. Identifying keys must not be confused with display attributes

- **`subjectId`**: IAM's stable internal key representing the exact principal within the managed domain.
- **`sourcePersonId` / `engagementId`**: IDs issued by the authoritative source, used to trace back to HR records and work periods.
- **`accountId`**: ID of an account object in an IdP or application.
- **`userName` / email**: login or contact attributes; can change, collide, or be reused.

In OpenID Connect (**OIDC**), relying parties typically identify users by the **issuer + `sub`** pair; `sub` alone should not be treated as a universal key across all identity providers. In SCIM, a resource's `id` is assigned by the **service provider**; `externalId` is a reference ID managed by the **provisioning client** within the integration scope, not a mandatory globally unique ID across all systems.

## 3. Designing the canonical attribute set

No single fixed field list fits every enterprise. Below is an **illustrative model** for IAM managing Employees/Contractors; organizations must align on meanings, requiredness, and controls before implementation.

| Canonical attribute | Suggested type/values | Authoritative source | Purpose |
| --- | --- | --- | --- |
| `subjectId` | Immutable ID, unique in IAM domain | Identity enrollment service | Links all accounts and events to the right principal. |
| `subjectType` | `PERSON`, `WORKLOAD` | Verification process / service owner | Distinguishes humans from machine identities. |
| `sourceSystem` | System ID | Approved integration config | Traces attribute origin. |
| `sourcePersonId` | String within source namespace | HRIS or authoritative person source | Correlates personal records. |
| `engagementId` | Unique string within source | HRIS / contract system | Distinguishes work periods. |
| `workerType` | `EMPLOYEE`, `CONTRACTOR`, etc. | HRIS / contract / sponsor | Selects appropriate lifecycle policies. |
| `lifecycleState` | `PENDING`, `ACTIVE`, `SUSPENDED`, `TERMINATED` | IAM derived from source events and policy | Coordinates opening/locking access. |
| `legalName` | Name object per source | Verified HR source | Identifies the person under valid procedures. |
| `displayName` | Unicode string | Approved profile workflow | Display only; never an identifying key. |
| `workEmail` | Corporate email with verification status | Directory/HR per governance split | Notifications or sign-in when allowed. |
| `departmentId` | Department code from unified lookup table | Authorized organizational source | Defines structure and access rules. |
| `jobCode` | Canonical job code | HRIS | Derives business roles. |
| `managerSubjectId` | Valid `subjectId` reference | HRIS + identity resolution service | Determines approval routing and reporting lines. |
| `startDate`, `endDate` | ISO 8601 date-only | HRIS / contract | Defines relationship validity window. |
| `effectiveAt` | Timestamp with timezone | Event source / IAM rules | Applies changes at the exact time. |
| `attributeVersion` | Version number or tag | IAM identity store | Prevents stale events from overwriting newer data. |

Names such as `subjectId`, `workerType`, and `lifecycleState` in the table above are **illustrative internal canonical attributes**, not native fields of SCIM, OIDC, or SAML.

### 3.1. Who owns each attribute?

Establish a **per-attribute authority matrix**, rather than declaring "HRIS is the sole source for every field":

| Attribute group | Preferred source | Who can update? | What to verify |
| --- | --- | --- | --- |
| Employment relationship, start/end dates | HRIS or contract system | HR / authorized workflow | Record status, effective dates, and version. |
| Unit/department, manager | Org-structure system or HRIS per policy | Org-data owning team | Department code exists; manager is valid. |
| Email and login name | Directory/IdP or authorized source | Account management service | Uniqueness within app scope; rename rules. |
| Identity proofing outcome | Identity proofing workflow | Authorized staff/verification unit | Evidence, assurance level, verification timestamp. |
| Account status in an application | The application/connector itself | Authorized provisioning system | Readback state, handle sync errors. |
| Exception access approvals | App owner / appropriate manager | Authorized approvers | Scope, justification, expiration, and SoD conflicts. |

When sources conflict, **do not blindly pick the "last-arriving" value**. Define the owning source, precedence, effective date, and conflict resolution workflow for each field.

## 4. Workflow for assigning canonical attributes

~~~mermaid
flowchart TD
    A["Authoritative source<br/>HRIS / contract / workload owner"] --> B["Validate source, signature / sender rights,<br/>schema and version"]
    B --> C["Resolve exact subject<br/>and engagement"]
    C --> D{"Duplicate or<br/>conflict?"}
    D -->|Yes| E["Hold for manual review<br/>with recorded evidence"]
    D -->|No| F["Normalize data types,<br/>code values, effective dates"]
    F --> G["Validate constraints<br/>and attribute ownership"]
    G --> H["Persist canonical profile<br/>with provenance/version"]
    H --> I["Compute lifecycle + access<br/>per policy"]
    I --> J["Map to IdP,<br/>SCIM/API and SSO claims"]
    J --> K["Read back and reconcile<br/>target system state"]
    K --> L["Write audit trail"]
~~~

### Step 1. Ingest authenticated data

Accept data only from registered sources or channels. Verify sender identity, event-publishing permissions, format, field types, event ID, and record version. A CSV file emailed by a user does not automatically become a trusted source for authorization attributes.

### Step 2. Resolve the right identity and relationship

Look up using stable IDs and source namespaces. Check for same-name records, rehires, and Contractor-to-Employee conversions. If multiple candidates appear without conclusive linking evidence, route to manual review; **never automatically pick an account by matching email**.

### Step 3. Normalize data and map codes

Convert source values into defined value sets. For example, `FIN` and `FINANCE_DIV` map to `FINANCE` only if the current version of the mapping table confirms they share the same meaning. For unmapped values, place the record in an actionable exception state rather than inventing ad-hoc codes.

### Step 4. Validate quality and referential dependencies

Verify required fields, existence of department codes, valid dates, valid manager subjects, proper email syntax, and alignment between `workerType` and source. Fields driving authorization or access states require stricter validation than display-only fields.

### Step 5. Persist canonical profile and provenance

Store normalized values alongside source, source timestamp, effective time, version, and verification results. It must be possible to trace **where a value came from and why it was accepted**.

### Step 6. Compute state, provision accounts, and grant access

Feed the canonical profile into JML policies, RBAC/ABAC rules, and required approvals. Send only the attributes an application genuinely needs. Writing a value to the IdP does not mean every application has received it or automatically revoked stale permissions.

### Step 7. Verify in target systems

Inspect the outcome of account creation/updates via SCIM/APIs, read back critical fields where necessary, and confirm accounts and permissions align. If commands fail, record the status and open a remediation task instead of marking enrollment complete.

## 5. Data normalization rules that must be explicitly defined

### 5.1. Identifiers and business codes

Identifiers like `EMP-0012` should be stored as **strings**, avoiding numeric casting that strips leading zeros. Source IDs must be interpreted within the issuing system's namespace: `HRIS-A:0012` and `HRIS-B:0012` do not inherently refer to the same person.

For coded fields (`workerType`, `departmentId`, `countryCode`, `jobCode`), maintain **versioned** code tables with owners and change processes. Never equate cost-center codes with departments unless formally governed.

### 5.2. Names and Unicode

Personal names may include Vietnamese diacritics, multiple components, special characters, or structures that do not fit a simple "first name/last name" model. Normalize Unicode using a single evaluated rule; **do not strip diacritics, reorder names, or force all-uppercase** in ways that destroy original values. `legalName`, `preferredName`, and `displayName` can be stored separately when justified and sourced reliably.

### 5.3. Email and phone numbers

Emails can change, be recycled, or remain unverified. Validate syntax and uniqueness according to the target service's rules; **do not blindly lowercase the local part before `@`** and treat two addresses as identical unless the provider guarantees those comparison semantics. If using email to deliver activation codes, verify control of the communication channel appropriately.

Phone numbers may be normalized to a standard format such as E.164 if needed, but should not be treated as persistent IDs or sufficient evidence to link two identity records.

### 5.4. Dates, timestamps, and time zones

**`startDate=2026-12-01`** is a calendar date; **`effectiveAt=2026-12-01T08:00:00+07:00`** is a timezone-aware timestamp. The system must know the policy converting an HR calendar date into an activation timestamp. Never default a calendar date to **00:00 UTC**, especially for employees across multiple countries.

When a source emits future-dated changes, store the effective date and schedule execution; when due, the job must **re-check the latest versioned state** before granting or revoking access.

### 5.5. Null, missing, and delete do not share the same meaning

An update message can express distinct scenarios:

| Situation | Correct interpretation | Recommended handling |
| --- | --- | --- |
| `managerId` field omitted in a department-transfer event. | The event does not update manager information. | Retain the prior value if API semantics are partial updates. |
| `managerId=null` in a full snapshot record. | Could mean unknown value or deletion request, depending on data contract. | Follow source convention; do not silently clear or keep if ambiguous. |
| `managerId=""`. | Empty string, potentially invalid. | Validate format and apply data-hygiene policy. |
| `departmentId` holds a code absent from the code table. | Organizational unit cannot be verified yet. | Quarantine changes dependent on this code and alert the data owner. |
| Field explicitly marked for deletion via PATCH or defined directive. | Intentional removal request. | Check modification authority and impact on access policies before applying. |

Note carefully: in SCIM, **PUT** and **PATCH** carry different update semantics; never apply a blanket "missing field = delete" rule across all sources and protocols.

## 6. Example mapping from HRIS to canonical profile

Suppose HRIS sends:

~~~json
{
  "eventId": "hr-evt-9201",
  "sourceSystem": "hris-primary",
  "recordVersion": 8,
  "employee": {
    "personKey": "P000842",
    "employmentKey": "EMP-5812",
    "fullName": "Nguyễn Thị Mai",
    "deptCode": "FIN",
    "positionCode": "ACC2",
    "directManagerKey": "P000517",
    "companyEmail": "mai.nguyen@example.test",
    "startDate": "2026-12-01",
    "employmentState": "ONBOARDING"
  }
}
~~~

Values here are **fictional data** illustrating the workflow:

| HRIS source field | IAM canonical attribute | Rule |
| --- | --- | --- |
| `personKey` | `sourcePersonId` | Pair with `sourceSystem`; look up or create `subjectId` after verification. |
| `employmentKey` | `engagementId` | Preserve string type and source namespace. |
| `fullName` | `displayName` | Preserve Unicode; split given/family name only with reliable data or rules. |
| `deptCode=FIN` | `departmentId=FINANCE` | Look up in approved mapping table. |
| `positionCode=ACC2` | `jobCode=ACCOUNTANT_LEVEL_2` | Look up in versioned code table. |
| `directManagerKey` | `managerSubjectId` | Resolve source ID to the manager's canonical subject. |
| `companyEmail` | `workEmail` | Validate email/app policy; never use as principal key. |
| `startDate` | `startDate` | Keep calendar-date format; apply timezone policy when computing activation. |
| `employmentState=ONBOARDING` | `lifecycleState=PENDING` | Use state mapping table and enrollment conditions; never default to active account. |

Once verification and mapping succeed, IAM can store a profile such as:

~~~json
{
  "subjectId": "person-1042",
  "subjectType": "PERSON",
  "sourceSystem": "hris-primary",
  "sourcePersonId": "P000842",
  "engagementId": "EMP-5812",
  "workerType": "EMPLOYEE",
  "lifecycleState": "PENDING",
  "displayName": "Nguyễn Thị Mai",
  "workEmail": "mai.nguyen@example.test",
  "departmentId": "FINANCE",
  "jobCode": "ACCOUNTANT_LEVEL_2",
  "managerSubjectId": "person-778",
  "startDate": "2026-12-01",
  "attributeVersion": 8,
  "mappingVersion": "hr-to-iam-v3",
  "sourceEventId": "hr-evt-9201"
}
~~~

This is an **illustrative internal canonical schema**. `subjectId=person-1042` and `managerSubjectId=person-778` are recorded only after evidence links the source IDs to the right principals. Never fabricate this outcome by guessing names.

## 7. Mapping canonical attributes to SCIM

**SCIM (System for Cross-domain Identity Management)** supports managing user and group resources between provisioning systems and target applications. SCIM defines standard schemas for **User** and **Group**, plus extensions. IAM canonical data must be mapped according to the schema actually supported by the **service provider**.

### 7.1. SCIM fields to understand accurately

| SCIM field | Meaning and notes |
| --- | --- |
| `id` | Resource ID assigned by the service provider; typically returned in the account creation response. |
| `externalId` | Client-supplied reference ID for correlating resources; whether global or scoped depends on integration scope. |
| `userName` | Required username in SCIM User, unique within the scope enforced by the service provider. |
| `name` | Name object supporting `formatted`, `givenName`, `familyName`; do not split names arbitrarily if source data is unreliable. |
| `displayName` | Display name; mutable, not an identity matching key. |
| `emails` | Multi-valued attribute; each item can hold `value`, `type`, `primary`. |
| `active` | Active status of the **user account at the service provider**; not directly synonymous with contract status. |
| `groups` | Associated groups; how groups and memberships sync depends on application support. |
| Enterprise User extension | May include `employeeNumber`, `department`, `manager`, `costCenter`, etc. depending on provider support. |

Example **SCIM User creation request**, after verification and policy permit staging the account:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "externalId": "person-1042",
  "userName": "mai.nguyen@example.test",
  "displayName": "Nguyễn Thị Mai",
  "emails": [
    {
      "value": "mai.nguyen@example.test",
      "type": "work",
      "primary": true
    }
  ],
  "active": false,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "employeeNumber": "EMP-5812",
    "department": "FINANCE",
    "manager": {
      "value": "manager-scim-user-id"
    }
  }
}
~~~

In the example, `active=false` indicates that **the application account is awaiting activation per policy**; it does not mean HRIS has terminated employment. `manager.value` must map to the **SCIM resource ID of the manager at the target application**, never blindly passing internal `managerSubjectId` if the provider does not recognize it. Creating/linking the manager's account first may be required.

In real deployments:

- Inspect the provider's `/Schemas` and capabilities published via `/ServiceProviderConfig` where supported; never assume every extension/attribute is accepted.
- Maintain **`subjectId` ↔ `externalId` ↔ target `id`** mappings to avoid duplicates.
- Do not assume `active=true` means "all permissions granted": RBAC, group memberships, and app entitlements may be managed separately.
- For multi-field updates, record per-system errors and read back critical attributes/permissions; a success response does not itself prove sessions/tokens were revoked.
- When deleting or modifying attributes via PATCH, obey provider semantics and apply explicit missing-vs-delete rules.

## 8. Assigning attributes into IdP, SSO, and tokens

The IdP stores accounts and can issue **claims** to applications via **OIDC** or identity assertion attributes via **SAML**. Not every attribute in the canonical profile needs to appear in tokens or assertions.

Example mapping design:

| IAM attribute | IdP/directory | OIDC/SAML or target application |
| --- | --- | --- |
| `subjectId` | Internal link ID | Map to a stable app identifier; in OIDC use the exact `iss` + `sub` pair issued by the IdP. |
| `displayName` | Display name | `name` claim if the client is authorized and needs it. |
| `workEmail` | Corporate email | `email` and `email_verified` claims when the IdP has an appropriate verification basis. |
| `departmentId` | Custom or directory attribute | Issue only to apps requiring it for authorization/display; claim name depends on integration contract. |
| `jobCode` | Attribute or role mapping | Can be used internally to compute groups/roles; not necessarily placed in tokens. |
| `lifecycleState` | Access policy data | Prefer enforcing status at the IdP/application; prevent clients from treating an old claim as the latest state. |

**SSO solves federated sign-in, not canonical attribute governance.** If the IdP has updated `departmentId` while an application still relies on a previously issued session or claim, permissions may temporarily reflect stale data.

Mitigate risk through appropriate token lifetimes, server-side validity checks where needed, and policies requiring re-authentication or session invalidation on sensitive changes. Never put proofing documents, sensitive HR records, or data unrelated to the application's function into every token.

## 9. How attribute assignment relates to RBAC and ABAC

### 9.1. RBAC: attributes drive roles

**Role-Based Access Control (RBAC)** assigns permissions via organizationally defined roles. For example:

~~~text
workerType == EMPLOYEE
departmentId == FINANCE
jobCode == ACCOUNTANT_LEVEL_2
        |
        v
Mapping policy: finance-accountant-standard
        |
        v
IAM role: finance-basic
        |
        v
Approved permissions: read expense reports and perform reconciliation
~~~

`departmentId=FINANCE` does not generate permissions on its own unless policy permits it. Policies may also require Segregation of Duties (SoD), explicit approvals, or an effective date after the start date.

### 9.2. ABAC: attributes participate directly in decisions

**Attribute-Based Access Control (ABAC)** can simultaneously evaluate attributes of the subject, resource, action, and context:

~~~text
ALLOW if
    subject.workerType == "EMPLOYEE"
    AND subject.lifecycleState == "ACTIVE"
    AND subject.departmentId == resource.ownerDepartmentId
    AND action == "read"
    AND resource.classification <= subject.approvedClearance
~~~

This is illustrative pseudocode, not standard syntax of a specific IAM product. `approvedClearance` must come from an authoritative source and workflow, **never inferred from `jobCode` or email**.

ABAC is particularly sensitive to **attribute freshness and trustworthiness**. An employee who transfers departments while the IdP or application still holds the old `departmentId` may still be granted access to old resources. Therefore, when attributes change, recompute roles, synchronize, revoke obsolete permissions, and verify target state; sensitive access requires controlling update propagation latency.

### 9.3. Avoid granting permissions from unverified self-asserted data

Users must not be allowed to self-edit `workerType`, `departmentId`, `isPrivileged`, `managerSubjectId`, or privileged groups and then have those values govern access. Accounts may allow users to edit `preferredName` or personal contact numbers, whereas permission-driving fields require **dedicated owners and controlled update paths**.

## 10. Maintaining canonical attributes across Joiner–Mover–Leaver

Enrollment is the starting point, but attributes are not static: they evolve with job duties and relationship status. A profile normalized accurately at creation can become hazardous if subsequent updates are unmanaged.

| Phase | Key attributes | Required actions | Risk if omitted |
| --- | --- | --- | --- |
| **Joiner** | `subjectId`, `engagementId`, `workerType`, `startDate`, `departmentId`, `jobCode`. | Verify, normalize, create staged account, grant access on start date. | Misbound person, premature access, or wrong department. |
| **Mover** | `departmentId`, `jobCode`, `managerSubjectId`, effective time. | Update profile, recompute RBAC/ABAC, grant new and revoke old access. | Privilege creep, missing appropriate approver. |
| **Leaver** | `endDate`, relationship state, account state. | Mark relationship ended, lock IdP and apps, revoke access/sessions/tokens where supported. | Orphaned accounts, residual access. |
| **Rehire** | Person ID, new engagement ID, new start date, new role. | Verify right person, link valid history, evaluate permissions from new engagement. | Automatically restoring prior contract's permissions. |
| **Worker type conversion** | `workerType`, old and new engagement IDs, transition time. | Revoke access tied to old engagement, compute access for new engagement. | Two independent profiles/accounts accumulating permissions. |

### 10.1. Start date, End date, and status are three distinct concepts

`startDate` and `endDate` are typically **business dates** from the HRIS; `lifecycleState` is the IAM state derived from sources and policies; SCIM `active` is the **account status inside the target application**. Do not map them 1:1 while bypassing timing rules, verification, or exceptions.

For example, a contractor has an `endDate` at month-end, yet the contract owner confirms immediate termination today. IAM must process the valid termination event per policy rather than looking solely at the old End date. Conversely, an Employee on extended leave may remain employed while having access temporarily suspended.

### 10.2. Service accounts and workload identities

Service accounts are **non-human principals** and should not be forced into an Employee schema with fake HR fields. Suitable canonical attributes may include:

| Workload attribute | Meaning |
| --- | --- |
| `workloadId` | Stable ID of the workload, service principal, or application. |
| `workloadType` | Task/service category, such as batch job or CI/CD. |
| `ownerSubjectId` / `ownerTeamId` | Principal or team accountable for operations. |
| `environment` | Environment such as development, staging, production. |
| `serviceLifecycleState` | Service lifecycle state, independent of HRIS. |
| `credentialRotationPolicy` | Secret/certificate lifecycle rules per credential management system. |

When an Employee acting as owner leaves or transfers, update the service account's **owner** and review permissions and credentials. Do not automatically revoke all machine accounts if doing so disrupts services without a handover plan; equally, never leave ownerless accounts operating indefinitely.

## 11. Handling duplicates, conflicts, and out-of-order events

Suppose HRIS emits sequentially:

1. Version 11: `departmentId=FINANCE`, effective Dec 1.
2. Version 12: `departmentId=OPERATIONS`, effective Dec 5.
3. Due to a queue glitch, **version 11 arrives after version 12**.

If IAM always overwrites based on **receipt time**, the system will revert the employee to Finance and potentially restore invalid permissions.

A safe workflow should possess these properties:

- **Idempotency:** duplicate processing of the same event does not create extra principals or accounts.
- **Version ordering:** compare authoritative versions/events to prevent stale data from overwriting newer state.
- **Effective dating:** track when data takes effect, including future-scheduled changes.
- **Conflict handling:** when two sources report conflicting values, prefer the attribute-owning source or route to manual review.
- **Reconciliation:** periodically compare IAM profiles and application state against authoritative sources, with owners assigned to resolve drift.
- **Safe failure:** when authorization-critical attributes are untrusted, hold dependent access grants rather than guessing.

Example pseudocode handling an attribute change:

~~~text
onAuthoritativeAttributeEvent(event):
    verifySourceAndEventSchema(event)
    if alreadyProcessed(event.eventId):
        return

    subject = resolveByStableSourceKey(event.sourceSystem, event.personKey)
    if subject is ambiguous:
        createManualReviewCase(event)
        return

    if event.recordVersion < subject.latestTrustedSourceVersion:
        recordIgnoredStaleEvent(event)
        return

    normalized = mapAndValidate(event.attributes, approvedMappingVersion)
    if normalized.hasCriticalErrors:
        quarantineEventAndAlertOwner(event, normalized.errors)
        return

    applyAttributesWithProvenance(subject, normalized, event)
    expectedAccountsAndRights = evaluateLifecycleAndAccessPolicies(subject)
    provisionOrRevokeApprovedChanges(expectedAccountsAndRights)
    verifyTargetSystemState(subject)
    writeAuditResult(event, subject)
~~~

This pseudocode depicts **intended logic**, not a complete implementation. Real systems must handle asynchrony, partial-update events, per-attribute versioning, future-dated actions, and partial failures across multiple target systems.

## 12. Traceability, security, and attribute data governance

To audit an IAM decision, an organization must answer: **"Which attribute value was used, where did it come from, who changed it, when did it take effect, and which permissions did it lead to?"**

### 12.1. Evidence to record

| Evidence | Example | Investigative value |
| --- | --- | --- |
| Source and record ID | `hris-primary:EMP-5812` | Traces back to the authoritative record/relationship. |
| Event ID and version | `hr-evt-9201`, `recordVersion=8` | Identifies newer vs. older changes and prevents duplicate processing. |
| Before/after values | `FINANCE -> OPERATIONS` | Explains why permissions had to change. |
| Mapping version | `hr-to-iam-v3` | Explains how source codes translated to canonical codes at that time. |
| Source and effective timestamps | `occurredAt`, `effectiveAt` | Evaluates timely permission changes. |
| Policy decision | Policy ID, version, outcome, approval | Explains why roles/entitlements were granted or revoked. |
| Target system outcomes | SCIM/API request, response, and readback state | Proves accounts/permissions actually changed. |
| Exceptions and handler | Case ID, owner, due date | Tracks discrepancies through closure. |

Events should be linked via **`traceId`/correlation ID** where feasible, from HRIS through IAM, IdP, and applications. If an application does not support correlation IDs, maintain a mapping of request ID, target account ID, timestamp, and response code.

### 12.2. Data minimization and privacy protection

Not every HRIS attribute belongs in the IdP, SSO tokens, or SCIM. Disseminate only fields needed for specific purposes in accordance with organizational data protection rules:

- Sensitive HR data, proofing documents, health data, or personal financial information should not be replicated to all applications.
- Passwords, tokens, OTPs, secret keys, and session cookies **are not profile attributes to be written into audit logs**.
- Data must be protected by role-based read/write controls, with sensitive access logging, retention limits, and lawful request handling.
- Values driving RBAC/ABAC must be protected against user self-modification for privilege escalation.
- When exporting data for reporting, pseudonyms may be used provided controlled correlation remains possible during investigations.

Tamper-evident log stores protect **historical integrity**, but do not guarantee source values were accurate. Combine source verification, logic validation, and reconciliation of current state.

## 13. Practical exercise: converting from Contractor to Employee

**Context:** An works as a contractor from September through November 30. Starting Dec 1, An becomes an Employee in the Finance department. Two sources emit differing data:

| Field | Contractor system | HRIS |
| --- | --- | --- |
| Person/record ID | `CTR-P-411` | `P-842` |
| Worker type | `CONTRACTOR` | `EMPLOYEE` |
| Department | `costCenter=D020` | `deptCode=FIN` |
| End/Start date | `endDate=2026-11-30` | `startDate=2026-12-01` |
| Email | `an@example.test` | `an@example.test` |
| Current access | Read external project data | Needs access to process Finance reports |

**What not to do:** merge the two profiles merely because emails match; assume `D020` equals `FIN`; retain Contractor permissions when activating Employee; or delete Contractor history and erase past grant records.

**Correct workflow:**

1. Verify whether the two records represent **the same real individual** via a trusted workflow; then link the sources to an appropriate `subjectId`.
2. Maintain **two separate engagements** with distinct effective dates. Record the authoritative source for each relationship.
3. Use the approved mapping to convert `deptCode=FIN` to `departmentId=FINANCE`; do not guess the meaning of `D020`.
4. Recompute Employee permissions according to the new role and approvals; simultaneously schedule revocation of obsolete Contractor permissions.
5. Synchronize accounts and permissions to the IdP/applications via SCIM/APIs; if reusing an account, correlate the principal and review existing credentials, sessions, and old permissions.
6. Read back actual permissions and record source, mapping, decision, command, and target outcome trails for every target system.

**Checkpoint:** On Dec 2, An can still view a contractor-only folder. Investigate whether that access stems from an old Contractor group, a directly assigned entitlement, or an unexpired session/token. Changing `workerType` to `EMPLOYEE` in the IdP **does not itself prove old permissions were revoked**.

## 14. Measuring canonical attribute assignment quality

| Metric | Suggested measurement | Issues detected |
| --- | --- | --- |
| **Rate of enrollments with valid essential attributes** | Profiles passing ID, relationship type, status, and required code checks / total profiles. | Missing/invalid data prior to account creation. |
| **Mapping success rate** | Source codes successfully mapped via approved code tables / total values requiring mapping. | Unknown codes, outdated mappings. |
| **Count of duplicate or ambiguous identity profiles** | Cases not yet resolvable to a single `subjectId` with certainty. | Risk of misbinding accounts. |
| **Critical attribute update latency** | Time from source effective milestone until verified in target systems. | Permissions evaluated on stale attributes. |
| **Mover sync and old-access revocation rate** | Movers whose target state matches new policy / total Movers requiring processing. | Privilege accumulation. |
| **Rate of accounts drifting from IAM profile** | Accounts whose values/policies diverge from canonical profile / total reconciled accounts. | SCIM/API failures, out-of-band updates. |
| **Overdue mapping exception backlog** | Missing source codes, conflicts, or mismatches unresolved past SLA by owners. | Data governance gaps. |
| **Rate of changes with complete audit chains** | Attribute changes with source → mapping → decision → target evidence / total auditable changes. | Difficulty investigating misprovisioning. |

Define denominators, system scope, and thresholds according to organizational risk. A connector returning success is only **one technical piece of evidence**, not always a substitute for reconciling actual permissions.

## 15. Checklist for applying to an IAM system

1. Are **Person/Subject**, **Engagement**, **Account**, and **Entitlement** clearly separated?
2. Do essential attributes have defined **names, meanings, data types, code sets, authoritative sources, and owners**?
3. Is there a stable, non-reused ID for linking identities; are same-name collisions, email changes, and rehires handled?
4. Does every mapping from source to canonical profile and from profile to target systems have **versioning, validation rules, and unknown-value handling**?
5. Are Unicode, date/time/timezone semantics, multi-valued attributes, and missing-vs-delete rules preserved accurately?
6. Are `workerType`, `departmentId`, `managerSubjectId`, and `lifecycleState` verified before driving RBAC/ABAC?
7. Are SCIM attributes (`id`, `externalId`, `userName`, `active`) understood within provider scope and not confused with internal fields?
8. Are OIDC/SAML claims **scoped to application needs**, avoiding HR data exposure or carrying stale states for too long?
9. Do Joiner–Mover–Leaver workflows update attributes, grant/revoke permissions, and **verify target-system state**?
10. Do service accounts have their own schema and owner, avoiding accidental Employee attribute assignment?
11. Does the system guard against duplicate/late events, resolve conflicts, and track data exceptions?
12. Can you trace from source values and mapping versions through authorization decisions to active permissions in applications?

**Key takeaway:** Assigning canonical attributes in Identity enrollment turns source data into an **identity profile with clear definitions, provenance, verification, and effective timing**, and then uses that profile to synchronize the IdP/applications and enforce IAM policies. **Right attributes, right principal, right source, and right time** ensure Joiners receive appropriate access, Movers do not accumulate stale access, Leavers undergo complete revocation, and the entire workflow remains auditable.
