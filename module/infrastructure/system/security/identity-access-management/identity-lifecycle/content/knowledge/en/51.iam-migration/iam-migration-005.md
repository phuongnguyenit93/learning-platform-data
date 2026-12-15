# Attribute Mapping in IAM Migration

> **Chapter:** IAM migration  
> **Topic:** Attribute mapping  
> **Scope:** Identity lifecycle management in Identity and Access Management (IAM) under Joiner–Mover–Leaver (JML), including identity verification, account creation, access provisioning and revocation, IdP/SSO/SCIM integration, RBAC/ABAC, service accounts, and auditing.

## 1. Lesson objectives

After this lesson, you will be able to:

1. Explain why **attribute mapping** is a critical data contract and security control when migrating an identity source, directory, IdP, or application.
2. Distinguish identifying attributes, lifecycle attributes, organizational attributes, authentication attributes, authorization attributes, and technical attributes.
3. Design a **canonical identity model** and an authoritative source–target mapping table with data types, transformation rules, quality checks, and accountable owners.
4. Properly handle email changes, employee ID changes, null/missing attributes, multi-valued attributes, effective dates, out-of-order events, and multi-source conflicts.
5. Connect attribute mapping with **Joiner–Mover–Leaver**, SCIM, SAML/OIDC, RBAC/ABAC, direct grants, and non-human account management.
6. Design dry-runs, pilots, reconciliation, cutover, rollback, monitoring, and a test suite driven by actual access impact.

**Central question:** When replacing HRIS-A with HRIS-B, the department attribute changes from code `FIN-01` to `Finance`, user emails change domains, and the manager attribute shifts from a username string to an internal ID. How can a person remain the exact same identity, retain accurate current access, and avoid mass deactivation if a data batch fails?

## 2. What is attribute mapping?

**Attribute mapping** is the process of defining and executing the relationship between source data fields and target attributes, including semantics, data types, valid values, transformation rules, applicability conditions, authoritative sources, and error handling.

Simple example:

| Source HRIS-A | Canonical model | Target SCIM/IdP | What to verify |
|---|---|---|---|
| employee_no | canonicalPersonId or source link | externalId per contract | Is the employee ID truly stable and never reused? |
| legal_first_name | name.givenName | name.givenName | Preserve Unicode, diacritics, and legal names |
| legal_last_name | name.familyName | name.familyName | Name-splitting conventions by country |
| org_unit_code = FIN-01 | department = finance | enterprise.department | Do source and target codes share the same access semantics? |
| supervisor_ref | managerCanonicalId | enterprise.manager.value after resolution | Manager must point to the exact target account |
| employment_state | lifecycleStatus | active/disable action per policy | Do not equate every absence/leave status with a leaver |

This is an illustrative example; **`employee_no` does not automatically equal `canonicalPersonId`**. If the source changes employee IDs upon rehire or merger, maintain a linkage table connecting multiple source IDs to one verified canonical identity.

### 2.1. Mapping differs from copying or renaming fields

Renaming `departmentCode` to `department` only solves syntax. IAM mapping must also answer:

- **Semantics:** Does `FIN-01` mean the Finance department, a cost center, or Finance access rights?
- **Authority:** Who confirms the accurate value and when does it take effect?
- **Impact:** Which RBAC/ABAC permissions does changing `department` grant or revoke?
- **State:** Does an absent value mean not sent, deleted, or a source error?
- **Audit:** Which event, rule version, and approver produced the target value?
- **Recovery:** If reverting to the old source, how do you avoid reapplying expired data and permissions?

### 2.2. Controlled processing chain

~~~mermaid
flowchart LR
    S["Authoritative sources: HRIS, vendor, registry"] --> V["Read and verify source"]
    V --> N["Normalize types and semantics"]
    N --> I["Resolve canonical identity"]
    I --> M["Attribute mapping + versioning"]
    M --> P["IAM/IGA: JML and policy"]
    P --> T["IdP / Directory / SCIM / App"]
    T --> R["Read actual state to reconcile"]
    R --> A["Audit, drift, alerts"]
    A -. "Control feedback" .-> M
~~~

Input data serves as evidence of identity/lifecycle, while provisioning decisions must flow through IAM/IGA policies or governed authorization mechanisms. Attribute mapping should never arbitrarily grant permissions via simple column copying.

## 3. Classifying attributes before building the map

Good mapping starts by knowing the function and sensitivity of each field.

| Attribute group | Examples | Risk when wrong |
|---|---|---|
| **Durable identifiers** | canonicalPersonId, sourceSystem + sourceId | Mis-linking people, creating duplicates, losing history |
| **Name/contact** | displayName, legalName, preferredName, email, phone | Wrong display, misdirected notices, unsafe use of email as key |
| **Organizational** | department, costCenter, manager, location | ABAC/RBAC grants wrong groups, wrong data permissions |
| **Lifecycle** | startDate, endDate, employmentStatus, contractorExpiry | Premature grants, post-departure access, mass deprovisioning |
| **Affiliation/ownership** | employee, contractor, guest, vendor, sponsor | Wrong authoritative source, unmanaged expiration |
| **Authentication/federation** | directoryObjectId, OIDC issuer + sub, SAML NameID | SSO treats user as new; account fails to link |
| **Governed entitlements** | businessRole, entitlement, approvedException | Privilege creep, SoD violations |
| **Technical accounts** | appAccountId, SCIM id, externalId, group ID | Updating wrong resource or creating duplicates |
| **Non-human accounts** | workloadId, ownerPersonId, credentialExpiry | Ownerless accounts, residual machine access |
| **Audit/provenance** | eventId, sourceVersion, effectiveAt, mappingVersion | Untraceable changes, hard to replay/roll back |
| **Sensitive data** | certain HR fields, private personal info | Data leakage via claims/logs or excessive retention |

**Design rule:** every attribute used to identify a person, grant/revoke access, or make security decisions needs a clear semantic definition, owner, validation, and trustworthiness rating. You do not need to sync every HR attribute to every application.

## 4. Authoritative sources and per-attribute ownership

One system is not necessarily the source of truth for all attributes.

| Attribute | Typical authoritative source | Migration rule |
|---|---|---|
| Employment status, start/end dates | HRIS for employees | Transfer authority only after verifying events and reconciliation |
| Contractor contract end date | Vendor/contractor management | Do not pull from employee HRIS if missing there |
| Canonical person ID | Identity registry/IAM | Immutable; stores old and new source links |
| Department, cost center, manager | HRIS or designated org source | Map codes and references before computing permissions |
| Primary email, username | Governed directory/email process | Never use email as sole linking proof |
| MFA enrollment, authenticators | IdP | Do not infer from HR fields or assume secrets can migrate |
| Core roles and approved permissions | IAM/IGA, entitlement owner | Derived from policy/approval; verify actual permissions |
| App-specific roles | App owner or IAM per contract | Designate single writer and approval source |
| Service accounts/owners | Workload/service identity registry | Independent owner outside HRIS; ensure handover |

You need an **attribute-level authority** matrix, not merely "system A is master, system B is slave." One system may be authoritative for `department` yet have zero authority to change MFA, admin roles, or credentials.

### 4.1. Phased single writer

Example migrating from HRIS-A to HRIS-B:

| Phase | Who writes canonical department? | Who writes app permissions? | What to protect |
|---|---|---|---|
| Pre-cutover | Verified HRIS-A flow | IAM/IGA or authorized connector | Audited baseline |
| Shadow/pilot | HRIS-A still decides | Current production writer | HRIS-B only compares/dry-runs |
| Cohort cutover | HRIS-B for approved cohorts | Still one coordinated writer | Prevent sync loops and split-brain |
| Post-cutover | Official HRIS-B | New writer / target architecture | Stop writes from old source |

If old and new sources both write a field without ownership rules, arrival-time last-write-wins can reverse access decisions or resurrect departed users' permissions.

## 5. Canonical identity and stable key mapping

### 5.1. Identifiers with different scopes

| Key | Scope | Points to note |
|---|---|---|
| **Canonical person ID** | One verified subject in the identity registry | Does not change with email, department, or HRIS |
| **Source ID** | Record in each HRIS/contractor system | Scoped by `(system, sourceId)`; can change when changing sources |
| **Directory object ID/GUID** | Object in directory/tenant | May change if account is recreated |
| **OIDC issuer + sub** | Subject per OIDC issuer | Proper key pair for RPs; `sub` may be pairwise per client |
| **SAML NameID and issuer/context** | Subject within a federation trust | Not durable by default if format/IdP changes |
| **SCIM id** | Resource managed by service provider | Not automatically identical to HRIS/IdP object ID |
| **SCIM externalId** | Linkage key supplied by provisioning client | Needs clear contract and target support verification |
| **Application account ID** | Account inside the application | Used for record ownership, local permissions, and auditing |
| **Email/UPN** | Contact/sign-in | Can change and be reused; not the sole matching key |

Maintain an **identity crosswalk** table between the canonical ID and secondary IDs, storing identity type, tenant scope, validity period, evidence, and approver. Never auto-merge two people solely by matching email/name.

Linkage model example:

~~~yaml
canonicalPersonId: person-1042
subjectType: employee
sourceLinks:
  - system: hris-a
    sourceId: E00042
  - system: hris-b
    sourceId: W09213
directoryLinks:
  - system: corporate-directory
    objectId: obj-7001
appAccounts:
  - system: crm
    appAccountId: crm-4411
mappingReview:
  evidence: verified-hr-person-crosswalk
  approvedBy: identity-steward
  version: 8
~~~

This is an **illustrative schema**, not a standard API. Its purpose is preserving identity continuity when source or app IDs change.

### 5.2. Hard matching scenarios

- Person changes name/email: same person; update contact attributes.
- Reused email: must not link to the predecessor's profile.
- Employee leaves and returns: re-verify identity and apply rejoiner policy; do not auto-restore old permissions.
- Contractor becomes employee: may be the same canonical subject, yet affiliation/authority changes.
- Two organizations merge: source IDs, employee numbers, and usernames can collide across namespaces.
- Multiple intentional accounts: standard user account, separate admin, guest, or multi-tenant.
- Ownerless legacy account: classify as orphan vs. workload identity before acting.

Cases where one source ID matches multiple canonical IDs, two source IDs are suspected of being the same person without sufficient evidence, or one app account is claimed by multiple people should enter **quarantine** for identity steward verification. Link and merge are not equivalent: merging can impact permission and data history and requires tighter control.

## 6. Designing an attribute mapping contract

Transformation rules should not live solely in ad-hoc code or unversioned spreadsheets. Every mapping needs sufficient specification for operations, testing, and auditing.

### 6.1. Structure of a mapping contract

| Contract property | Question it must answer |
|---|---|
| sourceSystem, sourcePath | Where does the data come from, which field? |
| targetPath, targetSchema | Which attribute and data format does it write to? |
| semanticDefinition | What business meaning does the field carry? |
| authority, writer | Which system decides and writes? |
| datatype, cardinality | String, enum, date, boolean, reference, list? |
| transformation, lookupVersion | Rename, parse, normalize, code map, join, split? |
| null/absent policy | Does a missing field differ from a delete command? |
| validation | Unique, format, referential, allowed values, date range? |
| effectiveTime, precedence | When does the value take effect; how are conflicts resolved? |
| sensitivity, targetScope | Which PII may flow to directory/IdP/tokens/apps? |
| failureAction | Reject, hold, quarantine, ticket, or retry? |
| owner, approver, version | Who is accountable and approves changes? |
| audit/reconciliation | How is correctness logged and verified? |

### 6.2. YAML contract example

~~~yaml
mappingId: employee-department-v3
version: 3
source:
  system: hris-b
  path: employment.orgUnitCode
  authoritativeFor: employee.department
target:
  canonicalPath: person.department
  type: string
transformation:
  kind: dictionaryLookup
  tableVersion: org-unit-map-2026-11
  examples:
    FIN-01: finance
    OPS-02: operations
validation:
  requiredForAccessPolicy: true
  unknownValueAction: quarantine
nullPolicy:
  absentField: preserveCurrentPendingVerification
  explicitClear: requireAuthorizedEvent
accessImpact:
  recalculate: [businessRole, applicationGroup]
governance:
  ownerRole: hr-data-steward
  approverRole: iam-policy-owner
  auditRequired: true
~~~

**Note:** This is an illustrative DSL to express the contract; field names and actions are not a built-in schema of any IdP/SCIM provider. Real implementations must write corresponding execution engines, test suites, and approval rules.

### 6.3. Versioning and contract changes

Version separately:

- **Schema version:** data structure/fields.
- **Mapping rule version:** transformation logic and precedence.
- **Lookup table version:** code tables for departments, locations, job titles.
- **Policy version:** permission decisions derived from attributes.
- **Identity crosswalk version:** subject/account linkages.

For example, changing `FIN-01 → finance` in mapping version 3 and changing the `finance` role in policy version 11 are **two distinct decisions**. Audits must be able to explain both.

## 7. Common attribute transformations

### 7.1. Renaming and type conversion

For example, a source `joinedAt` field arrives as a datetime string while the target requires a timestamp. Parse properly, check offsets/timezones, and avoid arbitrary string comparisons. For codes like `"00123"`, never cast to integer if leading zeros are part of the identifier. Boolean `true/false` is also not synonymous with strings `"true"`/`"false"` when target schemas enforce strict types.

### 7.2. Normalizing values while preserving meaning

Examples:

| Source value | Canonical | Impact |
|---|---|---|
| FIN-01 | finance | Compute department-based roles |
| finance_dept | finance | Same semantics if confirmed by owner |
| VN-HCM | VN-HCM | Standard location for ABAC if defined |
| ACTIVE, employed | active | Effective employment status |
| ENDED, terminated | terminated | Evidence-backed leaver event |
| ON_LEAVE | leave_of_absence | Do not auto-classify as leaver |
| UNKNOWN | unknown/hold | Do not default to active or terminated |

Lookup tables must be approved by business owners. Never map an unknown value to a powerful default role; if `department` is unknown while required by an ABAC condition, **temporarily block permission decisions dependent on that attribute and route for resolution**, while ensuring source errors do not trigger mass disables.

### 7.3. Splitting and joining fields

- `fullName → givenName/familyName` is not universally accurate across cultures; absent trustworthy structured source data, avoid guessing legal names.
- `fullAddress → address fields` can lose data if parsers misunderstand regional formats.
- `emailAliases → address list` requires identifying primary/verified/type.
- `managerUsername → managerCanonicalId` requires resolving an actual account, not merely copying a string.
- `department + costCenter → entitlement` may depend on multiple attributes and should be computed via a policy engine rather than string concatenation.

If a transformation is lossy, log a warning and retain needed source data per retention policy for reconciliation.

### 7.4. Multi-valued attributes

For example, a user may have multiple emails, phone numbers, business roles, or affiliations. Determine:

- Does list order matter?
- Are duplicates allowed, and is matching case-sensitive?
- Are there `primary` or `type` sub-fields?
- Does an update **replace the entire list** or **add/remove elements**?
- Can a user hold multiple valid roles where two are forbidden by SoD?
- How must old relationships be revoked when an element is removed?

Specifically, application groups can be **completely replaced** by a bad update command rather than removing only one member. Test vendor semantics and use specification-compliant PATCH operations.

### 7.5. References and organizational relationships

Manager, owner, and sponsor fields typically **reference another identity**. For example, the manager in HRIS-B is code `W0031`, whereas the application's SCIM extension requires the **target service provider's** user ID.

Resolution chain:

1. Verify `managerSourceId` in HRIS-B.
2. Resolve `managerSourceId → canonicalPersonId` from the identity registry.
3. Resolve `canonicalPersonId → app/SCIM target user ID`.
4. Verify the manager is valid, not self-referential, and creates no manager cycles.
5. Update the reference only once the target exists; otherwise hold and retry under control.

Never copy a manager email or HRIS ID straight into `manager.value` if the app expects a different resource ID.

### 7.6. Dates, times, and effective time

**Employment start date** is typically a business calendar date; **event creation timestamp** is typically an absolute instant. Never convert between date-only and instant without explicit timezone rules.

An event may carry:

- `recordedAt`: when the source recorded it.
- `emittedAt`: when it was emitted.
- `receivedAt`: when IAM received it.
- `effectiveAt`: when the business state takes effect.
- `version/sequence`: logical order defined by the authoritative source.

Permissions must reflect **effective time and current policy**, not merely when the event arrived. For example, a leaver effective at 17:00 local time must not be processed with a skewed UTC timestamp due to ignoring timezones.

## 8. Three data states: absent, null, and empty

This is one of the most common causes of mass deprovisioning or accidental attribute deletion.

| Input | Possible meaning | Safe handling |
|---|---|---|
| **Field absent** | Partial update, source omitted, batch error | Never interpret as delete; preserve state or require reconciliation per contract |
| **Explicit `null`** | May intend clear/reset, or unknown | Clear only when source and operation have authority |
| **Empty string** | Unentered value, reset, or bad data | Validate per field; do not treat all fields uniformly |
| **Empty list** | May intend removing all memberships, or incomplete export | Check event type and snapshot reliability |
| **`false`** | Valid boolean false | Never use truthy checks that treat `false` as missing |
| **`0`** | Valid numeric zero | Never coerce to `null` via default fallbacks |
| **Unknown/Not provided** | Lacks evidence | Never grant privileged roles; route for handling |

For example, HRIS-B sends a partial update containing only `department` and `manager`. If the mapper interprets every absent field as `null` and sets `active=false`, thousands of employees could be locked out.

A policy must distinguish **full snapshot**, **delta event**, **partial PATCH**, **approved clear command**, and **faulty input**. When a source experiences an outage, never treat a user's absence as a confirmed leaver event.

## 9. Attribute mapping with SCIM

### 9.1. SCIM schemas and resources

SCIM 2.0 defines common fields such as `userName`, `name`, `emails`, `active`, `externalId`, `groups`, and supported extensions depending on the service provider. Under the SCIM schema:

- **`id`** is the resource ID assigned by the service provider; SCIM clients should not treat it as a canonical HR ID.
- **`externalId`** is a client-managed linkage value; conventions must be agreed with the target.
- **`userName`** is a schema-required user identifier, but **is not email by default** and should not serve as the enterprise-wide canonical person ID.
- **`emails`** is a multi-valued collection that may carry `type` and `primary`; validate and check target capabilities.
- **`active`** describes account status at the SP; mapping to JML must be policy-driven.
- **`groups/memberships`** have specific semantics; verify whether the provider manages them via Group resources or user attributes.
- **Enterprise User extension** includes `department`, `costCenter`, and `manager` per target support; `manager.value` typically references a target User resource ID.

Never assume every service claiming "SCIM compatible" supports the full schema, PATCH filters, `active` deactivation, group memberships, or extensions identically.

### 9.2. Illustrative SCIM payload example

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "userName": "person-1042@corp.example",
  "externalId": "person-1042",
  "active": true,
  "name": {
    "givenName": "Lan",
    "familyName": "Nguyen"
  },
  "emails": [
    {
      "value": "lan.nguyen@corp.example",
      "type": "work",
      "primary": true
    }
  ],
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "department": "finance",
    "costCenter": "C101",
    "manager": {
      "value": "target-scim-user-421"
    }
  }
}
~~~

This example uses fictitious IDs and domains. Choosing `externalId = canonicalPersonId`, a specific `userName` format, and `manager.value` is valid only when the target app's schema/capabilities and governance permit it.

### 9.3. PATCH, Replace, and Delete

When mapping to SCIM, distinguish:

- **Create** new user vs. **link** existing user.
- **Update** single attributes without creating duplicates.
- **Add/remove** one item in a multi-valued attribute.
- **Replace** the full value when specification and target support it.
- **Deactivate** user via `active` or equivalent API, verifying actual sessions/permissions.
- **Delete** if permitted by retention and recoverability; do not physically delete on leaver by default.

Test idempotency, retries, rate limits, partial failures, eventual consistency, and uniqueness constraints. An HTTP `2xx` response is not proof that all app permissions were revoked; also check app-local roles, tokens, and sessions.

## 10. Attribute mapping with IdP, OIDC, and SAML

### 10.1. Attributes used for sign-in and authentication

The IdP receives data from directories/identity sources per product rules and emits claims to applications upon authentication. Attributes inside tokens/assertions **do not necessarily** mirror all source fields.

In OIDC, **`issuer + sub`** is the subject identifier pair per issuer; `email`, `name`, and `preferred_username` are claims for display/contact or app-defined cases. Never auto-link accounts solely because emails match. `sub` may be pairwise and therefore not always identical across clients.

In SAML, clarify **issuer, NameID format/value, audience, attribute statements, and SP mapping**. Transient NameIDs are not durable identifiers; `emailAddress` format does not automatically turn email into safe matching proof.

### 10.2. Claim minimization

An IdP policy may include department, groups, or roles in tokens for SP enforcement, yet only necessary attributes should be transmitted. Never stuff sensitive HR statuses or unnecessary personal data into JWTs/SAML assertions, which apps may read and log.

Examples:

| Claim/attribute | Appropriate source | Purpose | Risk |
|---|---|---|---|
| Persistent sub / NameID | IdP + governed subject mapping | Account linking | Changing issuer or NameID creates a new account |
| department | Canonical attribute from HRIS | ABAC or display | Wrong code grants wrong access |
| group/role | IAM/IGA/entitlement engine | Authorization | Old roles fail to be revoked |
| email | Directory/email process | Notifications, display | Reused or colliding email |
| employmentType | Authoritative HR/contractor source | Affiliation-based policy | Failing to distinguish contractors from employees |
| manager | HRIS + identity registry | Workflows/approvals | Wrong person reference routes approvals wrongly |

**Do not** turn sign-in data into an automatic source for all permissions. Applications may need server-side policy checks considering resource context, SoD, and approved exceptions.

## 11. Mapping attributes to RBAC and ABAC

### 11.1. Distinguishing attributes from permissions

- **Attribute:** `department = finance; employmentType = employee; location = VN-HCM`.
- **Policy:** Finance department employees are eligible for financial report viewer access when other conditions pass.
- **Entitlement:** specific permission granted inside the target application.
- **Actual access:** which resources the application genuinely lets the user read/edit/export.

Mapping `department` from `FIN-01` to `finance` does not prove permissions are right. Policies must be re-evaluated; roles/entitlements must be provisioned and reconciled inside the application.

### 11.2. Illustrative policy

~~~text
IF person.lifecycleStatus == active
AND person.employmentType == employee
AND person.department == finance
AND request.resource.classification <= allowedClassification
AND separationOfDutiesCheck(person, requestedRole) == PASS
THEN roleCandidate = finance_reader
ELSE roleCandidate = none
~~~

This is pseudocode, not syntax for a specific policy engine. Organizations must define data permissions and conditions according to business needs.

If `department` is unknown due to a mapping error, do not assign `finance_reader` or `admin` by default. You may retain the verified account with approved baseline access, **hold grants dependent on the missing attribute**, and route to a review queue. When a valid verified leaver event arrives, priority revocation must not be unduly delayed by a minor missing attribute.

### 11.3. Mapping old and new roles

Roles sharing a name yet differing in scope must be resolved by semantics:

| Source attribute / role | Proposed target | Additional requirements |
|---|---|---|
| department = FIN-01 | department = finance | Code table approved by HR/owner |
| role = MANAGER | role = team_manager | Define team scope; do not open entire tenant |
| location = HCM | location = VN-HCM | Normalize location codes |
| jobLevel = 5 | privilegedActionEligible = false/true per policy | Never grant admin directly from job level number |
| isContractor = true | employmentType = contractor | Requires expiry and organizational owner |
| managerId = HR-92 | managerCanonicalId = person-0092 | Resolve via crosswalk prior to approval |

Direct grants and local roles outside source attributes must be inventoried separately. Use **desired/actual reconciliation** to revoke old permissions and enforce Separation of Duties (SoD).

## 12. Attribute mapping across the Joiner–Mover–Leaver lifecycle

### 12.1. Joiner: staging vs. activation

A person may have an HR record before their start date. Mapping must keep distinct:

- Verified canonical identity;
- Authoritative source and effective start date;
- Account staging status vs. sign-in permission status;
- Least-privilege default roles per policy and approval;
- MFA enrollment and linked application accounts.

Never infer `active` merely because a record appeared. For future-dated joiners, accounts may be staged, yet permissions/login must follow policy at the effective time.

### 12.2. Mover: when attributes change, old permissions must shrink

For example, an employee transfers from `FIN-01` to `OPS-02`. The event updates `department`, and potentially `manager`, `costCenter`, approvers, and RBAC/ABAC. Crucially, **revoke unjustified old Finance permissions**, including direct grants outside IdP groups.

If a handover period requires keeping access, the exception needs an approver, owner, scope, and expiration date. Never map both old and new department values into a static list that persists indefinitely.

### 12.3. Leaver: source data must be trustworthy

A valid termination event may carry `employmentStatus = terminated` and an HR-confirmed `effectiveAt`. IAM must then:

1. Disable applicable sign-in paths (IdP, directory, local apps if any).
2. Deactivate or revoke accounts/entitlements in relevant applications.
3. Handle refresh tokens, API keys, sessions, and direct grants per system capability.
4. Revoke privileged access and hand over ownership of data/service accounts.
5. Reconcile actual state and measure revocation latency against SLA.

**Never** infer a leaver solely from a user's absence in an export or a missing `status` field. For incomplete snapshots, pause bulk deprovisioning and verify with the source.

### 12.4. Rejoiners, contractors, and leave of absence

- **Rejoiner:** re-verify the same subject, check source links, and grant permissions solely from current state without restoring old roles.
- **Contractor:** use the authoritative contract source; enforce expiry even when absent from the employee HRIS.
- **Leave of absence:** keep distinct from `terminated`; restriction/restoration rules follow organizational policy.
- **External/guest:** define sponsor, owner, and expiry; never merge partner identities into employees by email.
- **Non-human identity:** owners and workload state may reside in a service registry rather than originating from the HRIS.

## 13. Event ordering, conflicts, and bidirectional sync

### 13.1. Do not use contextless last-write-wins

Events can arrive delayed, duplicated, or out of order. Example:

- 10:00 HR emits mover, `effectiveAt` 09:00.
- 10:05 HR emits leaver, `effectiveAt` 10:05.
- 10:07 an old retry of the mover arrives at IAM.

Using `receivedAt`-based last-write-wins could flip the departed person back to `active` or re-grant access.

Rely on **source event version/sequence, effective time, current state, retroactive-correction rules, and idempotency** per contract. An unversioned event must be cross-checked against a trusted source snapshot rather than applied blindly.

### 13.2. Handling multi-source inputs

If two sources supply the same field:

- Define authority by identity type: employees belong to HRIS, contractors to partner management.
- Define authority by attribute: email from email/directory systems, MFA from IdP.
- Define ownership by phase: HRIS-A before cutover, HRIS-B after cutover for approved cohorts.
- Establish conflict and exception procedures; never let the new source overwrite every field blindly.

**Example:** HRIS-B sends a new manager, yet the app retains the old manager due to a direct edit. If `manager` is HRIS-authoritative, IAM must reconcile and fix the drifting writer/connector; if the app is separately delegated for role approvals, document that distinction in the contract.

### 13.3. Syncing to multiple targets

One canonical `department` attribute may trigger updates to a directory, IdP claims, and three applications. That does not mean all targets must complete inside one distributed transaction. Design must specify:

- A single desired state per identity.
- Event ID/version per operation.
- Retry/backoff, dead-letter queue, or ticketing for failures.
- Idempotency to avoid duplicate accounts/roles.
- Drift detection when targets fail to converge.
- Per-target SLAs and escalation for wrong privileged access.
- Writer pause procedures on anomalous changes.

## 14. Validation and data quality

### 14.1. Pre-dispatch checks before emitting to targets

| Check category | Example |
|---|---|
| **Schema/type** | Valid timestamp, proper boolean type, properly typed list elements |
| **Completeness** | Required fields for identity/account/policy are present |
| **Uniqueness** | `(system, sourceId)` pair points to one canonical ID |
| **Referential integrity** | Manager, sponsor, owner, cost center reference valid entities |
| **Allowed values** | `department` exists in approved code catalog |
| **Temporal consistency** | `endDate` is not anomalously before `startDate`; `effectiveAt` has timezone context |
| **Policy coherence** | Contractors have expiry/sponsor; admin roles require approval |
| **Cross-field** | `terminated` paired with active app account requires revocation action |
| **Delta sanity** | No sudden drop of most users due to incomplete batch |
| **Privacy** | Transmit only needed attributes; keep sensitive data out of claims/logs |

### 14.2. Error classification

- **Reject:** blatantly invalid schema, bad data types, untrusted signature/source.
- **Quarantine:** ambiguous identity mapping, unknown lookup code, unresolvable manager.
- **Hold + approval:** anomalous bulk disable/grant commands, sensitive changes, or wide-impact mappings.
- **Retry:** API errors, rate limits, network issues, eventual consistency.
- **Ticket/owner review:** residual local permissions, source values needing correction, business exceptions.

Never retry an unrecognized semantic value indefinitely; nor turn risky data errors into broad permissions just to "keep things running."

### 14.3. Controlled mapping pipeline pseudocode

~~~text
processIdentityChange(event):
    assertTrustedSource(event)

    if event.id in processedEvents:
        return NO_OP

    person = resolveCanonicalPerson(event.sourceSystem, event.sourceId)
    if person is ambiguous:
        quarantine(event, "IDENTITY_MATCH_UNCERTAIN")
        return REVIEW_REQUIRED

    if isOlderThanAcceptedState(event, person):
        return STALE_EVENT

    changes = interpretFieldsWithTriState(
        event.fields,
        absentMeaning="UNSPECIFIED",
        nullMeaning="CONTRACT_DEFINED",
        emptyMeaning="VALIDATE_PER_ATTRIBUTE"
    )

    normalized = applyVersionedAttributeMappings(changes)
    validateTypesAndReferences(normalized)

    if containsUnknownSecurityCriticalValue(normalized):
        quarantineAffectedPolicyDecision(person, normalized)

    desiredState = calculateCurrentJmlAndAccessPolicies(
        person, normalized, approvedExceptions
    )

    if unexpectedBulkChanges(desiredState):
        pauseWriterAndRequestApproval(event)
        return HOLD

    publishIdempotentTargetOperations(person, desiredState)
    reconcileActualAgainstDesired(person)
    audit(event.id, person, mappingVersion, policyVersion, results)
~~~

Pseudocode is not a production implementation. Real systems need concurrency control, transaction/queue handling, replay, partial-failure compensation, and scoped service identities for the mapping runner.

## 15. Mapping rollout strategies during migration

| Strategy | Description | Pros | Risks |
|---|---|---|---|
| **Shadow mapping** | Runs new source to compute results without writing production | Measures divergence before cutover | Staging data may lag; requires access controls |
| **Phased by cohort** | Switches owner/writer by department or identity type | Limits blast radius | Cross-cohort references, managers, shared groups |
| **Phased by attribute** | Migrates one attribute group first, others later | Reduces change scope | Easy to split authority; needs explicit matrix |
| **Dual read, single write** | Compares both sources; only one writes targets | Easy reconciliation, fewer loops | Snapshot timing skew |
| **Big-bang cutover** | Switches all mappings in one window | Short rollout | System-wide impact on errors |
| **Parallel run** | Two pipelines coexist to measure results | Observation window | Must lock writers strictly, avoid bidirectional sync |

For complex IAM, typically choose **inventory → mapping contract → shadow/dry-run → pilot → cohort rollout → reconciliation → retire old source/connectors**. Phasing by attribute is safe only once authority and dependencies are crystal clear, because department, manager, and roles are tightly coupled.

## 16. End-to-end process from design to cutover

### Phase 1 — Discovery and normalization

1. Identify identity types, authoritative sources, directories/IdPs, and consuming applications.
2. Catalog source/target attributes: name, type, semantics, uniqueness, sensitivity, owner.
3. Define canonical identity keys and old/new source ID linkage tables.
4. Collect org lookup tables, manager hierarchies, role mappings, and attribute-driven policies.
5. Capture baselines for account counts, attribute values, actual permissions, and JML latency.
6. Identify attributes that should not migrate because they are obsolete or exceed privacy scope.

### Phase 2 — Building mapping contracts

1. Write transformation/validation rules and null semantics per field.
2. Designate writers, source authority, and policy versions per phase/cohort.
3. Define handling for unknown values, unresolved references, and conflicts.
4. Build test cases covering expected permission changes and denied access.
5. Obtain contract sign-off from data stewards, IAM/IGA owners, security, and relevant app owners.

### Phase 3 — Shadow, dry-run, and pilot

Run the same identity set through old and new mappers to compare:

- Canonical and target values before/after.
- Mapping coverage, unknown values, manager references.
- RBAC/ABAC decisions and projected grants/revocations.
- Impact on Joiners, Movers, Leavers, Rejoiners, Contractors.
- Cases with missing, null, empty, late, or duplicate inputs.
- Impact when a target API/SCIM endpoint is unavailable.

The pilot must include standard users, admins, contractors, guests, users who changed email, department movers, service account owners, and accounts with direct grants. Expand only once critical defects are fixed and exceptions approved by owners.

### Phase 4 — Cutover

1. Lock mapping/policy/lookup versions and a controlled baseline snapshot.
2. Confirm go/no-go, SLAs, on-call staff, backups, and rollback plan.
3. Switch authority/writers by cohort; record event and version checkpoints to capture deltas.
4. Run verified backfill, then apply new change events in logical order.
5. Reconcile users, managers, groups, roles, and active status at targets.
6. Verify SSO, JML, SCIM, privileged access, and critical service accounts.
7. Monitor drift, queues, errors, and batch sizes; pause via guardrails if needed.

### Phase 5 — Stabilization and retirement

Once cohorts pass acceptance, retain crosswalks/audits per retention policy, close write access from the old source, and rotate/revoke old connector credentials. Continue access reviews and verify residual permissions in applications. Do not delete mappings/historical IDs right after cutover if still needed for investigation or rollback.

## 17. Reconciliation: desired state and actual state

**Desired state** is the identity data and user permissions that **ought to exist** per authoritative sources, approved mappings, IAM/IGA policies, and valid exceptions.

**Actual state** is the **real** data and permissions in directories, IdPs, SCIM providers, applications, ACLs, PAM, and other access paths.

| Detected discrepancy | Possible cause | Remediation |
|---|---|---|
| HRIS-B has person, IdP lacks account | ID mapping error, provisioning failed | Retry by linkage key; avoid duplicates |
| Directory has 2 users for 1 person unexpectedly | Email matching/bad JIT/SCIM retry | Pause creates; verify crosswalk/link |
| Wrong canonical department | Lookup bug, new source code | Fix versioned mapping and assess impact |
| Manager points to wrong user | Resolved via email or wrong target ID | Quarantine, fix reference, audit |
| Finance role remains after mover | Direct grant, old source, out-of-order event | Revoke and verify actual permissions |
| Leaver user still signs into app | SCIM disable insufficient, residual session/token | Revoke per target, measure SLA |
| Many users marked terminated | Incomplete batch, bad null semantics | Guardrail hold, verify source |
| Role flaps back and forth | Two writers, sync loop | Pause connector, fix authority and version |
| Service account lacks owner | HR source does not manage non-human | Update service registry, review/revoke |
| Claim contains unnecessary HR data | Mapping lacked privacy review | Minimize claims, restrict logs and retention |

Findings must translate into tickets and audits with owners, due dates, and priority. Never rely solely on API success responses while ignoring actual application permissions.

## 18. Mapping quality and IAM impact KPIs

Track by source, cohort, identity type, and entitlement group:

- **Verified mapping coverage:** in-scope identities with verified old/new ID links.
- **Attribute completeness:** percentage of records with all required policy fields; separate optional fields.
- **Unknown enum rate:** percentage of values failing to map to the canonical catalog.
- **Invalid reference rate:** percentage of unresolvable manager/owner/group references.
- **Duplicate/orphan rate:** unintended duplicate accounts or accounts lacking valid subject/owner.
- **Attribute drift:** target attributes differing from canonical desired state.
- **Entitlement drift:** actual permissions differing from IAM/IGA-approved permissions.
- **Provisioning success/latency:** user/group operations reaching expected state and completion time.
- **Leaver revocation latency:** time from effective timestamp until all in-scope access paths are revoked.
- **Source and reconciliation lag:** delay receiving events and resolving discrepancies.
- **Quarantine backlog/aging:** count of ambiguous mappings and verification wait times.
- **Bulk-change guardrail triggers:** anomalous events held for inspection.

Simulated metric example: a shadow run finds 17/1,000 unmapped department codes, 6 ambiguous manager references, and 3 duplicate users. Do not grant those 17 users a broad default role; classify permission impact and resolve before production cohort rollout. These figures are **examples**, not benchmark thresholds.

## 19. Case study: replacing HRIS while standardizing directory and SCIM

Suppose an enterprise has **1,000 employees and 80 contractors**. HRIS-A uses `employeeNumber`, `orgUnitCode`, and `managerLogin`. HRIS-B uses `workerId`, `departmentKey`, and `managerWorkerId`. The IdP pulls from the directory, while CRM and ERP receive accounts/groups via SCIM/API.

### 19.1. Mapping design

| Attribute | HRIS-A | HRIS-B | Canonical | Control |
|---|---|---|---|---|
| Source ID | E123 | W7788 | sourceLinks → person-0441 | HR-verified mapping |
| Email | lan@old.example | lan@new.example | preferredEmail | Never use as primary ID |
| Department | FIN-01 | FINANCE | finance | Versioned lookup |
| Manager | managerLogin = minh | managerWorkerId = W305 | managerCanonicalId = person-0305 | Resolve reference |
| Status | WORKING | ACTIVE | active | Distinguish from leave of absence |
| End date | yyyy-MM-dd | ISO date | employmentEndDate | Define timezone/effective time |
| App roles | old groups | attribute-driven policy | desired entitlements | Do not copy unapproved direct grants |

### 19.2. Shadow run and defect discovery

During the shadow run, the team uncovers:

- Several old `employeeNumber` values collide with IDs from a newly acquired company. Must key by `(sourceSystem, sourceId)`.
- Several new `departmentKey` values are missing from the approved catalog; HR owners must confirm semantics before computing ABAC.
- `managerWorkerId` for several joiners points to managers not yet created in the new directory; must resolve via ordered queue.
- An HRIS-B batch omits `employmentStatus` in a partial update; the old mapper interprets "missing field" as inactive and plans a mass disable.

The team adds tri-state semantics and guardrails, routing unclear mappings to quarantine. They also test canonical `department` values end-to-end through IdP claims/SCIM groups and **actual permissions** in CRM/ERP.

### 19.3. Three JML cases

**Joiner:** A new employee has `startDate` next week. IAM creates the canonical identity and stages the account, activating permissions only at the verified effective date.

**Mover:** An employee transfers from Finance to Procurement. The department lookup changes, IAM recalculates RBAC/ABAC; old Finance access, direct grants, and SoD are reconciled without indefinite accumulation.

**Leaver:** A contractor reaches contract end as confirmed by vendor management. HRIS-B does not contain this contractor, yet IAM still blocks the IdP/applications and related tokens within SLA; ownership of a bot managed by the contractor is handed over separately.

### 19.4. Cutover and acceptance

The team transitions cohort by cohort, accepting only when canonical IDs, mapped fields, managers, groups, actual permissions, JML, and audits meet criteria. A late mover event arriving after a leaver does not reopen old roles because the pipeline checks version/state. Once stabilized, old connector credentials are revoked per plan.

**Lesson learned:** Attribute mapping success is not measured by "100% of columns copied," but by verifiable **identity continuity**, **right access decisions**, and **lifecycle correctness**.

## 20. Mandatory test suite

| ID | Input / scenario | Expected outcome |
|---|---|---|
| T01 | HRIS-A/B use different source IDs for same person | Links to right canonical ID; no new user created |
| T02 | Two people share email/name | Does not auto-merge; quarantined |
| T03 | User email changes | Preserves identity and app account; updates contact attribute |
| T04 | Department code FIN-01 → FINANCE | Normalizes to `finance`; policy computes accurately |
| T05 | Department code missing from lookup | Does not assume/grant role; alerts/routes to owner |
| T06 | Unresolved manager ID | Does not mis-map; retries/quarantines reference |
| T07 | Manager points to self or forms cycle | Validation blocks/routes to review |
| T08 | Partial update omits `employmentStatus` | Does not auto-disable user |
| T09 | Explicit `null` on critical field | Clears only per contract and authoritative source |
| T10 | Valid boolean `false` or numeric `0` | Not ignored as missing field |
| T11 | Multi-valued `emails` with `primary` | Selects/syncs right type without bad duplication |
| T12 | SCIM `externalId` and `id` differ | Updates right SP resource without creating duplicates |
| T13 | OIDC issuer/sub changes while email stays | Pre-links right app user; does not link solely by email |
| T14 | Non-durable SAML NameID | Not used as canonical ID unless guaranteed |
| T15 | Joiner has future effective date | Activates/grants permissions per policy |
| T16 | Mover changes department and manager | Grants new roles, revokes old roles, checks SoD |
| T17 | Valid leaver | Revokes IdP/app/sessions/tokens within SLA |
| T18 | Empty HRIS batch due to error | No mass disable; held for verification |
| T19 | Duplicate and out-of-order events | Idempotent; does not resurrect leavers |
| T20 | Lookup/version changes between runs | Audit shows version and differing outcome |
| T21 | Partial SCIM group update | Does not wipe entire membership by mistake |
| T22 | App holds direct grants outside SCIM | Reconciliation detects and resolves |
| T23 | Contractor expires | Driven by authoritative vendor source; not missed |
| T24 | Service account owner departs | Handover/rotation handled; no orphan |
| T25 | ABAC permission with missing department | Does not grant broad access; valid handling path |
| T26 | User belongs to multiple tenants/personas | Mapping preserves tenant and account purpose |
| T27 | Rollback after recent mover/leaver | Does not restore validly revoked access |
| T28 | Vietnamese Unicode and leading-zero codes | No stripped diacritics or corrupted IDs |
| T29 | Effective date near timezone boundary | Grants/revokes at exact business boundary |
| T30 | SCIM/API timeout, retry, or partial error | Controlled retry, actual-state reconciliation, and audit |

Each case should record expected result, actual result, source, mapping/policy version, cohort, test user/role, timestamp, correlation ID, tester, and exception ticket. Permission tests must include both **allowed** and **denied** checks in target applications.

## 21. Cutover, rollback, and data safety

### 21.1. Go/no-go

Switch write authority only when:

- Mapping contracts, lookup tables, and identity crosswalks have approved versions.
- Security-impacting ambiguous cases are resolved or safely isolated.
- Shadow/dry-run shows unknown/drift rates within owner-accepted thresholds.
- Tests pass for JML, SCIM, IdP/SSO, ABAC/RBAC, privileged access, and service accounts.
- Snapshots, delta replay, audits, alerts, on-call, and rehearsed rollback are in place.
- Evidence confirms the new source is trustworthy, data is complete, and single writers are clear.

### 21.2. When to stop?

Any of the following may trigger pause/rollback per approved thresholds: wrong-person mapping, wrong privileged roles, mass account disabling, spike in invalid references, incomplete source batch, excessive drift, leaver retaining access, or SSO/provisioning failures on critical applications.

### 21.3. Rollback is not just reverting the lookup table

1. Pause writers and preserve event logs, snapshots, and mapping/lookup/policy versions.
2. Identify joiners/movers/leavers, role changes, and exceptions occurring post-cutover.
3. Restore authority per plan; establish clear authoritative sources/writers.
4. Replay deltas by event ID and current state, avoiding duplicates.
5. **Never** take an old permission snapshot to re-enable leavers or restore validly revoked privileges.
6. Reconcile targets: directory, IdP, SCIM, app-local roles, tokens, sessions, and service accounts.
7. Document incident and root cause; improve contracts/tests before re-attempting cutover.

Some changes cannot be fully reversed, such as deleting accounts, merging data, revoking credentials, or changing ownership. Rehearse real recovery and limit destructive actions in early waves.

## 22. Privacy, security, and auditing

- Sync only attributes needed for each target's purpose and access scope.
- Never include passwords, access tokens, private keys, or unnecessary sensitive HR data in mapping logs, JWT/SAML claims, or tickets.
- Protect PII-containing crosswalks and lookups with least privilege, encryption, and retention limits.
- Run connectors under least-privilege service identities; separate read-only shadow runs from production writers.
- Gate code table and policy changes with risk-appropriate approvals/testing.
- Enforce access reviews and post-migration credential/exception revocation.
- Separate human identity data from workload identities; every non-human account needs an owner, purpose, expiry, and review.

Auditing an access-impacting attribute change should include:

| Field | Function |
|---|---|
| eventId/correlationId | Links HR/contractor source to IAM, IdP, SCIM, app |
| canonicalPersonId, sourceId | Identifies subject and source record |
| attribute before/after | Shows which field changed |
| sourceSystem, sourceVersion | Verifies source and event ordering |
| mapping/lookup/policy version | Explains why the value or access changed |
| actor, approver, ticket | Records accountability and exceptions |
| effectiveAt, processedAt, target | Distinguishes business effective time from processing time |
| outcome, retry, reconciliationResult | Proves state achieved or errors remaining |

Before/after fields should be masked or access-restricted if they contain PII; auditing does not mean retaining raw data indefinitely.

## 23. Common anti-patterns

**Using email as primary key:** emails change or get reused. Use canonical IDs and verified source links.

**Copying fields by name without understanding semantics:** `department` may be a department code, cost center, or display label. Define a semantic contract and owner.

**Ignoring null/absent/empty:** partial updates wipe attributes or mass-deactivate users. Design tri-state semantics and test bad batches.

**Mapping unknown values to powerful default roles:** an unknown department gets broad access. Quarantine permission decisions dependent on that value.

**Failing to resolve references:** an HRIS `managerId` is written straight into the wrong target user ID field. Resolve via canonical identity and verify at target.

**Treating every user missing from export as a leaver:** source errors cause mass deprovisioning. Require authoritative termination statuses and bulk guardrails.

**Allowing multiple uncoordinated writers:** department/role values flap and permissions get re-granted. Enforce controlled single writers per attribute/cohort.

**Checking data while ignoring permissions:** mapped `department` looks right yet residual direct grants linger. Compare desired/actual access and test app behavior.

**Rolling back via old snapshots:** resurrects departed or transferred users' permissions. Replay current JML state.

**Copying sensitive HR attributes into tokens:** leaks unnecessary data. Enforce data minimization and privacy reviews.

## 24. Self-check questions

1. How does attribute mapping differ from field renaming?
2. Why must `canonicalPersonId` remain independent of `employeeNumber`, `email`, and OIDC `sub`?
3. In a partial update, does an absent `active` field mean `false` or unmentioned?
4. When `FIN-01` in the old source and `FINANCE` in the new source both mean Finance, who verifies the canonical value?
5. Why can `managerWorkerId` not be copied automatically into the SCIM `manager.value` field?
6. If a new `department` is unrecognized, how should IAM handle permission decisions dependent on that attribute?
7. When a mover changes org units, why is updating the new group claim insufficient?
8. Why are SCIM `id`, SCIM `externalId`, and `appAccountId` not identical by default?
9. Should an empty batch caused by an error be treated as a termination command for all employees?
10. How do you ensure a late event never restores a leaver's permissions?
11. Why should a service account not depend completely on the user HRIS?
12. Which KPIs together prove both accurate mapping **and** accurate access?
13. During a post-cutover rollback, what do mapping/lookup versions help investigate?
14. Why must denied access be tested alongside successful sign-in?

**Answer hints:** Connect to identity continuity, source authority, null semantics, reference resolution, JML effective time, single writer, desired/actual entitlements, auditing, and recovery.

## 25. Glossary and foundational references

| Term | Meaning |
|---|---|
| **Attribute mapping** | Relationship and transformation logic between source/target schemas |
| **Canonical identity** | Standardized identity model with a stable key |
| **Source of authority** | System authorized to confirm valid values |
| **Crosswalk** | Linkage table of IDs/values across systems |
| **Lookup table** | Controlled, versioned code-translation table |
| **Schema/semantic contract** | Data-type and business-meaning contract |
| **JML** | Joiner–Mover–Leaver: onboarding, role changes, and offboarding |
| **IdP / SSO** | Identity Provider / Single Sign-On |
| **SCIM** | User/group management protocol across systems |
| **RBAC / ABAC** | Role-Based / Attribute-Based Access Control |
| **SoD** | Separation of Duties: separating conflicting duties |
| **Effective time** | Timestamp when a change takes business effect |
| **Tri-state handling** | Distinguishing omitted, `null`, and present values |
| **Idempotency** | Replaying events causes no unintended duplicate effects |
| **Reconciliation / drift** | Comparing desired state against actual divergence |
| **Quarantine** | Isolating untrusted data for review/handling |
| **Cutover / rollback** | Official production switchover / controlled recovery |

Reference documents for implementation:

- **RFC 7643 — SCIM Core Schema:** user/group attributes, `externalId`, multi-valued attributes, and enterprise extension.
- **RFC 7644 — SCIM Protocol:** create/update/PATCH, search, and resource handling.
- **OpenID Connect Core 1.0:** subject identification, issuer/sub, and claims.
- **OASIS SAML 2.0 Core/Bindings:** NameID, assertions, and federation attributes.
- **NIST SP 800-53:** access management principles, least privilege, auditing, and access control.
- **Official documentation of HRIS, IdP, directory, and each application:** schemas, null/PATCH semantics, groups, manager references, rate limits, account linking, token/session revocation, and recovery capabilities; do not assume identical vendor behavior.

**Final evaluation standard:** Attribute mapping is successful when the same subject remains consistently recognized, canonical attributes carry accurate semantics and provenance, RBAC/ABAC/JML policies produce valid permissions, obsolete permissions are revoked, and all changes have evidence for auditing, reconciliation, and recovery.
