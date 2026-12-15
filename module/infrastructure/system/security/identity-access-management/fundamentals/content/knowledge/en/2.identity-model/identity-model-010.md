# Identity attributes

## Lesson objectives

An identity and access management (IAM) system needs more information than a user ID. It needs to know whether the subject is a user or a workload, whether the account is still active, which organization the subject belongs to, and where that data came from. This information is represented by **identity attributes**.

Attributes can support profile display, contact, account provisioning, or permission decisions. A small data discrepancy such as assigning the wrong tenant, keeping an old department, or trusting a client-sent flag can become a serious access flaw.

After this lesson, you can:

- Classify attributes and distinguish them from identifiers, credentials, permissions, and session contexts.
- Design data types, cardinality, scope, and lifecycle of attributes.
- Determine the authoritative source and update permissions for each attribute.
- Use attributes in RBAC, ABAC, SSO, and account provisioning while preserving trust boundaries.
- Recognize risks during mapping, synchronization, caching, or allowing profile edits.

## 1. What is an identity attribute?

**An identity attribute is a piece of information describing an identity subject or a modeled aspect of that subject.** An attribute has a name, value, and semantics within a given schema.

For example:

```text
identityId = identity-42
kind = HUMAN
displayName = Nguyễn Lan
preferredLanguage = vi
email = lan@example.invalid
```

For a workload, attributes might be:

```text
identityId = workload-17
kind = WORKLOAD
applicationId = billing-service
environment = production
ownerTeamId = team-finance-platform
```

Field names and values in this article are illustrative conventions. Real systems must define their semantics, not merely copy field names.

### 1.1. A value only has meaning with semantics and scope

The string `active` standing alone cannot answer:

- Is the human still an active employee or is the account allowed to sign in?
- Which organization does the status apply to?
- Who has authority to confirm the status?
- From when is the data effective and is it still fresh?

Similarly, `department = finance` could refer to an HR department, a notification group, or report access scope. Using one field for multiple meanings makes policies hard to understand and prone to mis-authorization.

### 1.2. Attributes do not create truth on their own

Storing `employee = true` does not prove the user is an employee. You must know who provided the value, how it was checked, and whether it is accepted for the current purpose.

A practical principle is:

> For every critical attribute, describe what it means, whom it applies to, who may confirm it, who may modify it, and when the value is accepted.

## 2. Common attribute categories

| Category | Example | Purpose | Points to watch |
| --- | --- | --- | --- |
| Identifiers | Internal ID, identifier from external source | Referencing and linking subjects | Uniqueness scope and reuse rules |
| Display profile | Display name, avatar, language | User experience | May be self-declared by user; do not use in place of identity evidence |
| Contact | Email, phone number | Notifications or account workflows | Current value and verification result must match |
| Organizational relationships | Tenant, department, manager | Provisioning and access policies | Usually scoped and time-bounded |
| Lifecycle | Account status, membership status | Enabling, restricting, or revoking access capability | Do not collapse different states into a single flag |
| Authorization-related | Groups, role bindings, assigned scope | RBAC or policy conditions | Requires separate privilege management workflows |
| Trustworthiness | Verification source, verification time | Assessing suitability of data use | Must bind to exact claim and value |
| Workload | Application, environment, owning team | Identifying and scoping service accountability | Issuance source must be bound to the actual workload |

Categories can overlap. For example, email serves both as a contact channel and potentially as a login name. That does not mean every place using email may assume identical uniqueness or identical trust level.

### 2.1. Attributes, claims, and credentials

**Attribute** generally refers to data in the identity model. A **claim** is an assertion about a subject represented or transmitted in a context, such as in a message from an identity provider.

A received claim does not automatically become an authoritative attribute in the internal system. It still must be checked for source, semantics, data type, and scope before mapping.

Credentials have a different responsibility: they help prove the relationship to an identity during authentication. Passwords, private keys, recovery codes, or secret tokens should not be placed into shared attribute profiles or issued to applications that only need user information.

### 2.2. Roles and groups can be represented as data yet remain authorization objects

A system may return `groups` or `roles` arrays alongside a profile. Appearing in JSON does not make them profile fields that users can freely edit themselves.

Role bindings also have scope: an `admin` role in project A is not system-wide administrative privilege. Representing it as a string `role = admin` while dropping scope loses critical authorization semantics.

## 3. Placing attributes on the right entity and scope

Not every piece of information related to a person belongs directly on a global user record.

| Model entity | Suitable attributes | Example |
| --- | --- | --- |
| Internal subject | ID, subject kind, appropriate common profile | `identityId`, `kind`, `displayName` |
| Account | Status and configuration of a specific account | `accountState`, registered login methods |
| Membership | Information applying within an organization or tenant | `tenantId`, `departmentCode`, membership status |
| External identity link | Issuer and identifier at that source | `issuer`, `subject` |
| Workload | Application identity, environment, ownership | `applicationId`, `environment`, `ownerTeamId` |
| Session or authentication event | Information for an access event | Authentication time, method, current assurance level |
| Business resource | Attributes of the accessed object | Tenant owning an invoice, sensitivity of a report |

Resource attributes and session context can participate in permission decisions, yet should not be conflated with stable subject attributes.

### 3.1. One person belonging to multiple tenants

Lan can be a finance member in tenant A and an operations collaborator in tenant B:

```text
identity-42
├── membership-17
│   ├── tenantId: tenant-a
│   ├── departmentCode: FIN
│   └── memberState: ACTIVE
└── membership-29
    ├── tenantId: tenant-b
    ├── departmentCode: OPS
    └── memberState: ACTIVE
```

Assigning a global `departmentCode = FIN` field could cause the application to mistakenly use tenant A's data when processing requests in tenant B.

For scoped attributes, lookups must specify at least the subject, membership, and tenant under consideration. A client-requested `tenantId` does not prove the caller has valid standing in that tenant.

### 3.2. Stable identifiers differ from mutable attributes

Email, username, and employee ID can all change or be reassigned depending on the system. They should not be assumed to be immutable keys linking all data and permission history.

A properly managed internal ID can preserve referential integrity when email changes. For identifiers from external sources, store source scope too; the same ID string across two sources is not necessarily the same subject.

If a provider changes identifiers or there is an account migration workflow, a controlled mapping is required. Do not use matching display names or emails to automatically conclude two records belong to the same person.

## 4. Designing attribute schemas

A useful schema describes more than name-value pairs.

| Component | Question to answer |
| --- | --- |
| Name and semantics | What does the attribute describe, and does it mean the same across all applications? |
| Data type | String, boolean, timestamp, enum, reference, or structured object? |
| Cardinality | Single-valued, multi-valued, or an ordered set of values? |
| Scope | Whole subject, per account, organization, tenant, or session? |
| Requiredness | When must a value be present, and when may it be absent? |
| Uniqueness | Globally unique or only within a namespace? |
| Normalization rules | How to normalize without wrongly altering meaning? |
| Update permissions | Which source or subject is allowed to modify it? |
| Validity period | From when and until when is the value effective? |
| Sensitivity | Who may read, issue, or log it? |

### 4.1. Data types must be kept consistent

`false`, `"false"`, `0`, `null`, and an absent field are not equivalent values in every system.

For example, evaluating a non-empty string as a boolean can cause `"false"` to be treated as true. Mappers must validate data types and reject or explicitly handle invalid values.

Codes like `departmentCode = "001"` usually must remain strings; converting to the number `1` can alter the code. For status, an enum such as `ACTIVE`, `SUSPENDED`, `ENDED` describes states more clearly than a generic `enabled` flag if business logic genuinely has multiple states.

### 4.2. Missing, empty, and undetermined values

Suppose an `isEmployee` claim does not appear. Perhaps the source did not emit the claim, data has not synced yet, or the subject is outside that HR model. Never conclude a missing claim means a valid employee.

Distinguish:

- **Missing field**: not supplied in the current context.
- **Empty value**: supplied with no content per schema.
- **Explicit negative value**: an authoritative source confirmed the condition is false.
- **Undetermined**: cannot be evaluated due to corrupt data, conflict, or unavailable source.

In partial updates, an omitted field may mean "keep unchanged"; `null` may mean "delete" if specified by contract. Never guess these two behaviors from an object-mapping utility.

### 4.3. Normalization does not mean lowercasing everything

Comparison rules must fit the data type and source contract. Arbitrary whitespace trimming or case folding can alter identifiers.

For emails, do not assume a single lowercasing rule applies to all parts and use the result to merge accounts. For organization codes, know whether the source is case-sensitive. For human names, do not force all data into a single given-name/family-name assumption.

Display names are not identity keys either. Two people can share a name, and one person can change how their name is displayed.

### 4.4. Multi-valued attributes need clear structure

One person can have multiple emails or multiple memberships. Simple string arrays may be insufficient when each value has its own type, verification status, and timestamps.

For example:

```json
{
  "contacts": [
    {
      "contactId": "contact-8",
      "type": "email",
      "value": "lan@example.invalid",
      "purpose": "work-notification",
      "verificationRef": "verification-107"
    }
  ]
}
```

Determine which value is used for sign-in, which for notifications, and which qualifies for recovery. Do not assume the first email in an array is the authoritative channel for every purpose.

## 5. Identifying authoritative sources per attribute

An **authoritative source** is a source accepted by the system to determine an attribute within a specific scope. There does not have to be a single source for the entire profile.

| Attribute | Source that may be granted authority | Rule to maintain |
| --- | --- | --- |
| Preferred language | User | Affects only experience settings per contract |
| Employee status | Organization's HR system | Bound to the right membership and effective time |
| Project membership | Membership management service | Controls who can add, modify, or revoke |
| Verified email | Verification service or corresponding trusted source | Result must bind to exact address |
| Privileged role binding | Permission governance workflow | Not overwritten by normal profile updates |
| Workload environment | Trusted identity issuance or deployment platform | Bound to an already identified workload |

These are illustrative choices. Each system must concretely specify which source is authoritative for which attribute.

### 5.1. Distinguish origin from transport channel

An identity directory may receive employee status from the HR system and emit it to applications. The directory is the delivery source for the application, yet the origin and governance workflow still matter.

If self-declared user data is synchronized through a source trusted for transport, it does not automatically become verified data. Similarly, a properly verified token does not make every claim a suitable basis for authorization.

### 5.2. Conflicts must have resolution rules

Suppose the HR source reports department `FIN`, while the self-entered user profile says `OPS`. The system needs to know whether the two fields have the same meaning and which source is permitted to decide.

Do not apply a "last record wins" rule to all attributes. A newer profile update must not overwrite authoritative HR status or an approved role binding.

If manual overrides are allowed, an override needs an approver, scope, reason, and appropriate expiration. It should not become indistinguishable from original source data.

## 6. Illustrative data model

The example below separates general profile, contacts, and memberships. This is an illustrative application structure, not a mandatory standard schema:

```json
{
  "schemaVersion": 1,
  "identityId": "identity-42",
  "kind": "HUMAN",
  "profile": {
    "displayName": "Nguyễn Lan",
    "preferredLanguage": "vi"
  },
  "contacts": [
    {
      "contactId": "contact-8",
      "type": "email",
      "value": "lan@example.invalid",
      "verificationRef": "verification-107"
    }
  ],
  "memberships": [
    {
      "membershipId": "membership-17",
      "tenantId": "tenant-a",
      "departmentCode": "FIN",
      "memberState": "ACTIVE",
      "effectiveFrom": "2026-11-01T00:00:00Z"
    }
  ]
}
```

For attributes critical to permissions, additional metadata on source and version can be managed:

```json
{
  "subjectId": "identity-42",
  "scope": {
    "tenantId": "tenant-a",
    "membershipId": "membership-17"
  },
  "attributeName": "departmentCode",
  "value": "FIN",
  "sourceId": "hr-organization-a",
  "sourceRecordId": "employee-206",
  "sourceVersion": 17,
  "ingestedAt": "2026-11-01T00:05:00Z",
  "effectiveFrom": "2026-11-01T00:00:00Z",
  "effectiveTo": null
}
```

Not every attribute must live in a generic key–value table. Relational tables, typed objects, or other data stores can be used. What must be preserved is reliably determining semantics, source, and scope.

### 6.1. Three types of timestamps should not be conflated

- **Effective time**: from when until when the value is true for business logic.
- **Ingestion time**: when the system received or updated the data.
- **Verification time**: when a process verified the assertion, if applicable.

For example, Lan's department transfer takes effect at the start of the day, while the event arrives at the application five minutes later. A later ingestion time does not automatically change the business effective date.

The expiration of a token carrying an attribute is yet another concept. An unexpired token does not prove the department or membership inside has not changed at the source.

## 7. Collecting, mapping, and synchronizing attributes

A processing flow typically carries the following responsibilities:

```mermaid
flowchart LR
    A[Configured data source] --> B[Verify source and scope]
    B --> C[Map and validate schema]
    C --> D[Check version and authority]
    D --> E[Persist changes consistently]
    E --> F[Emit change events]
    F --> G[Update permissions and dependent systems]
    F --> H[Update caches or sessions per policy]
    E --> I[Record audit trail]
```

### 7.1. Mapping must also verify semantics

One source uses `department`, another uses `costCenter`. Two fields may be related yet are not automatically synonymous. If access policy requires department, do not substitute cost center merely because the data looks similar.

For status, mappings must be explicitly specified. For example, `terminated`, `leave`, and `disabled` can describe distinct states of employment, membership, or accounts. Collapsing them all into `active = false` can lose information needed for operations.

### 7.2. Handling duplicate and out-of-order events

Synchronization can redeliver events or deliver an older event after a newer one. Applying events strictly in arrival order can let stale state overwrite newer state and restore revoked permissions.

There must be rules to identify events and compare versions or ordering within the scope guaranteed by the source. Never arbitrarily compare version numbers from two independent sources as if they sat on the same timeline.

Idempotency also matters: reprocessing an event must not create duplicate memberships or grant unintended repeated permissions.

### 7.3. Absence in a sync payload does not always mean deletion

A partial update may omit unchanged attributes. A full import may use absence to indicate the object no longer exists within the source's scope.

Those two contracts must be distinguished. Do not mass-disable accounts because a source temporarily returned partial data, or keep permissions forever because relationship-end events are never processed.

Revocation actions based on a full import must verify that the import completed, matched the right scope, and was accepted under the sync contract.

## 8. Attributes in authorization decisions

ABAC uses attributes of subject, resource, and context to evaluate policies. RBAC can also depend on attributes when assigning roles or limiting role scope.

Illustrative rule for internal reports:

```text
Allow report:read when all are satisfied:
  account is permitted to operate
  subject holds ACTIVE membership in the report's tenant
  holds report-reader role binding in the corresponding scope
  membership's departmentCode matches report's departmentCode
  data used for decision comes from accepted sources
  data still satisfies freshness requirements
```

This is an example policy, not a universal rule that same-department always allows viewing every report.

### 8.1. Do not take authorization attributes from untrusted requests

A client may send:

```json
{
  "tenantId": "tenant-a",
  "departmentCode": "FIN",
  "memberState": "ACTIVE"
}
```

The payload describes only requested or declared data. It does not prove those conditions hold for the caller.

The backend must obtain subject attributes from the authenticated context and accepted sources. Report attributes must come from a trusted resource source. A user-selected tenant must be matched against actual membership and scope.

### 8.2. Illustrative pseudocode

The following describes logical responsibilities, not complete source code:

```text
function readReport(request):
    subject = resolveAuthenticatedSubject(request.credentials)
    report = loadTrustedReportMetadata(request.reportId)
    membership = resolveTrustedMembership(subject.id, report.tenantId)

    require accountStateAllowsAccess(subject)
    require membership exists
    require membership.memberState == ACTIVE
    require membership is currently effective
    require membership.departmentCode is known
    require report.departmentCode is known
    require attributeSourcesAreAccepted(membership, report)
    require attributesMeetFreshnessPolicy(membership, report)
    require hasScopedRole(subject, "report-reader", report)
    require membership.departmentCode == report.departmentCode

    return permittedReportFields(report)
```

Never let two missing values accidentally satisfy an "equals" condition. If policy requires knowing department, failing to determine department provides no basis to allow reading.

In implementation, checks must occur before disclosing data. Reading internal metadata to evaluate permissions does not mean the full report may be returned to the client.

### 8.3. Attribute changes can indirectly change permissions

Changing `departmentCode` can change the set of viewable reports. Changing `managerId` can change approval permissions. Changing a workload's `ownerTeamId` can affect secret-issuance workflows.

Therefore, a field that looks like profile data can carry security impact. Permission to edit a field must be evaluated against the policies depending on it, not merely where it appears in the UI.

## 9. Attributes from SSO and identity providers

SSO lets an application receive identity and claims from another source, yet the application still must determine which claims are accepted and for what purpose.

Steps to clarify include:

1. Verify the message per protocol and trust configuration before using its content.
2. Identify the exact provider and subject at that provider.
3. Map claims per the application's schema, including type, scope, and cardinality.
4. Allow the source to update only attributes for which it has authority.
5. Determine whether data is used directly in the session or synchronized into internal state.

For example, `groups = ["admin"]` from one provider must not automatically become system-wide admin privileges. Groups must be mapped by approved source and scope. Two sources using the same group name can describe completely different groups.

If a token carries a login-time snapshot of groups, removing the user from a group at the source does not automatically fix existing tokens. The application must have policies on lifetime, refresh, or status checks meeting revocation requirements.

## 10. Attributes of workloads and machine identities

Workloads have different lifecycles and attribute sources from human users. Attributes commonly examined include application, environment, infrastructure account, owning unit, and deployment scope.

A self-declared request:

```json
{
  "applicationId": "billing-service",
  "environment": "production"
}
```

does not prove it came from the production service. Values used for permissions must be bound to an authenticated workload identity and an appropriate attribute source.

Specifically:

- Separate the same application name between staging and production environments.
- Do not treat developer-editable deployment labels as a default privilege grant source.
- Define who may change a workload's owning unit or scope.
- Handle deployment versions, credential rotation, and workload termination without retaining unneeded permissions.

Do not force workloads to have emails or employee IDs merely to fit a human schema. Attributes must reflect the actual subject type and operational responsibilities.

## 11. Controlling read and write permissions on attributes

Every attribute should have policy for at least two questions: who may read it and who may modify it. Those two permission sets need not be identical.

| Acting subject | May be permitted | Should not be automatically inferred |
| --- | --- | --- |
| User | Edit language or display name per policy | Permitted to edit tenant, authoritative department, or roles |
| HR system | Update HR data within assigned organization | Permitted to grant all application admin roles |
| Support staff | Perform controlled support operations | Permitted to arbitrarily alter verification results or account ownership |
| Tenant admin | Manage attributes and members within tenant scope | Permitted to modify attributes of another tenant |
| Sync connector | Write configured fields | Permitted to overwrite all fields merely because the connection authenticated |

### 11.1. Avoid mass-assigning fields from payloads

A profile-edit endpoint intended only to allow:

```json
{
  "displayName": "Nguyễn Lan",
  "preferredLanguage": "vi"
}
```

If the server binds the entire body onto the identity entity and saves it, callers can submit extra fields such as `accountState`, `roles`, or `emailVerified`.

Use explicit update contracts, validate allowlisted fields, and check permissions for fields with special impact. Checking object-level "edit profile" permission alone does not ensure the caller may edit every internal attribute.

Changes such as role assignment, recovery-channel changes, or tenant transfers usually need dedicated operations and workflows. Do not hide them inside a generic profile-update endpoint.

### 11.2. Display values still require proper data handling

Display names or descriptions can contain untrusted content. The application must handle data safely in context when rendering, searching, or logging. Having a value stored in the identity store does not make it safe to insert raw into HTML or commands.

Length and data-type limits also prevent malformed data from breaking synchronization, tokens, or responses of dependent services.

## 12. Attribute lifecycle, caches, and granted permissions

Attributes used for permissions are time-varying data. You must define the impact of each change on dependent state.

| Event | Places to review |
| --- | --- |
| Department change | Derived roles, ABAC conditions, authorization decision caches |
| Membership termination | Application accounts, sessions, tenant-scoped permissions |
| Email change | Verification status, sign-in, notifications, and recovery per policy |
| Manager change | Approval relationships and relationship-based permissions |
| Workload environment change | Secret policies, data, and infrastructure resources |
| Revocation of an attribute source | Claims and decisions relying on that source |

If roles are granted from attributes, both granting and revoking must be managed. Adding roles upon joining a department without removing derived roles upon leaving leads to privilege accumulation.

### 12.1. Caches must preserve scope and freshness

Caching solely by `identityId` can accidentally apply tenant A's attributes to tenant B. Authorization decision caches may also depend on attribute version, resource, action, and policy version.

There is no single universal cache key for every architecture. The requirement is that results are never reused outside the scope or freshness guaranteed by the original decision.

Expiration or invalidation when attributes change, as well as acceptable latency for losing access, must be specified. Updating a data store does not automatically synchronize all caches and sessions immediately.

### 12.2. Keep history while distinguishing it from current state

History showing Lan once belonged to finance does not prove Lan still belongs there today. Current permission queries must examine values currently effective under policy, rather than picking any historical record matching the condition.

Conversely, auditing a past decision may require knowing the attribute and policy versions used at that moment. Trails must help distinguish data at decision time from data currently visible on the profile.

## 13. Protecting attribute data

Not every application needs the entire identity profile. A notification service may need email and language; a reporting service may need tenant and permission scope; they do not necessarily need other detailed personal information.

Design principles include:

- Collect and issue only attributes needed for a defined purpose.
- Restrict read permissions by application, caller, and tenant scope.
- Never place secrets or sensitive evidence into tokens or shared profiles.
- Define retention periods, historical retention needs, and handling of no-longer-needed data.
- Audit critical changes while avoiding exposing full sensitive values.

When auditing, you can log attribute name, affected subject, update source, version, and event correlation ID. Old or new values should be logged only when genuinely needed and under appropriate protection.

Hashing an email does not make data anonymous in all situations. Guessability or correlation across datasets must still be evaluated when designing logs and analytics.

## 14. End-to-end example: Lan transfers departments

Lan belongs to the finance department in tenant A and holds a report-reading role derived from that relationship. When she transfers to operations, the workflow must handle more than changing a string on a profile screen.

1. The HR source emits the change for the exact subject and membership in tenant A.
2. The system checks source, data type, scope, version, and effective time.
3. The department attribute is updated; old history is preserved per audit needs.
4. Permissions derived from the finance department are evaluated for revocation; new permissions are granted only per appropriate policy.
5. Caches, sessions, or application systems receive the change per defined mechanisms and latency.
6. The audit trail indicates who or which source made the change and related processing outcomes.

If Lan is simultaneously a collaborator in tenant B, this change does not automatically alter her relationship in tenant B. If a system receives a late-arriving old event, it must not restore the old department merely because that event arrived later.

The example demonstrates the link between data modeling, trust sources, account provisioning, and the principle of least privilege.

## 15. Self-check understanding

### Scenario 1: Users are allowed to self-edit department

An application uses `departmentCode` to decide report-reading permissions, yet the profile endpoint lets users self-edit this field. Where is the issue?

**Analysis:** An attribute impacting permissions is taken from a source controlled by the permission recipient. Authoritative sources and appropriate update permissions must be defined; if users are allowed to declare a department, self-declared fields must be separated from data used for policies.

### Scenario 2: Two tenants share a role field

Lan has `role = admin` in tenant A. The application uses that field when Lan selects tenant B. Why is this insufficient?

**Analysis:** The role lost its scope. Roles must be bound to membership or granted scope; administrative standing in A does not automatically extend to B.

### Scenario 3: Token is still valid while employee has left

A token is still valid and contains `memberState = ACTIVE`, whereas the HR source already terminated the relationship. Can you rely on token expiration to conclude the status is still accurate?

**Analysis:** No. Token lifetime and attribute freshness are two distinct concerns. The system needs revocation, refresh, or status-check policies meeting the operation's requirements.

### Scenario 4: Old event arrives after new event

Event version 18 ending membership is processed first, then version 17 reporting active status arrives later. What should be done?

**Analysis:** When the source guarantees semantics and version ordering within that scope, the system must prevent the older version from overwriting newer state. Using arrival order as authority can restore revoked permissions.

### Scenario 5: Two attributes are both missing

Policy allows viewing a report if user department equals report department. Both fields are `null`. Should access be allowed?

**Analysis:** Eligibility cannot be inferred from two unknown values. Policy must require mandatory attributes to be defined, valid, and from accepted sources before comparing.

### Scenario 6: Workload self-declares as production

A service sends `environment = production` in a request to request production secrets. Is that attribute sufficient?

**Analysis:** No. The value must be bound to an authenticated workload identity and a trusted issuance source. A payload self-set by the caller does not prove deployment environment.

## Conclusion

Identity attributes enable IAM to describe subjects and operate access policies. An attribute's value depends on semantics, data type, scope, authoritative source, and effective time.

When profiles, memberships, permission data, and session contexts are properly separated, a system can use attributes consistently across sign-in, SSO, account provisioning, RBAC, and ABAC. Attributes affecting permissions must be protected and lifecycle-managed with rigor commensurate with their impact.
