# Identity data: Identity data in IAM lifecycle management

> **Scope:** *Privacy and identity* chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. This lesson explains how identity data is modeled, collected, synchronized, used, and protected in **Identity and Access Management (IAM)**, especially across the **Joiner–Mover–Leaver (JML)** lifecycle. Related systems include the Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, service accounts, and auditing systems.

## 1. What is identity data?

**Identity data** is the set of information used to describe, identify, link, verify, and manage a subject in a system. A subject can be an employee, contractor/partner, customer, technical account, workload, or service. In IAM, identity data also records **which accounts a subject holds, which organization they belong to, what access rights they are granted, why they hold those rights, and how entitlement state changes over time**.

For example: an employee has a dedicated employee ID in the HRIS, an account in the IdP, accounts in Git hosting and the work management system, access groups tied to an engineering role, and an entitlement approval history. All of these belong to the identity data picture, even though each system holds only a portion.

Identity data is not synonymous with a single `user profile` record:

| Concept | Question answered | Example |
|---|---|---|
| **Identity** | Who is this subject within the management scope? | Internal `personId`, `subject` in the IdP |
| **Identity attributes** | What organizational and identifying traits does the subject have? | Department, employee number, manager |
| **Account** | Which applications does the subject have a presence in? | `scimUserId` in application A |
| **Authenticator / credential** | With what does the subject prove login authority? | Passkey, hardware key, hashed password |
| **Entitlement** | What can the subject do on which resource? | Read permission on source repository X |
| **Identity event** | What changed and when? | Department transfer, contract termination |
| **Audit evidence** | Who or what mechanism decided and enforced the access? | Access request, approval, revocation log |

Distinguish four verbs that are often conflated:

- **Identification:** assigning an identifier to a subject, such as `personId`.
- **Identity proofing / verification:** checking whether a subject is truly the person or entity they claim to be, at an appropriate assurance level.
- **Authentication:** verifying that the interacting entity controls a valid authenticator.
- **Authorization:** evaluating policy and deciding which actions are permitted.

An email address does not prove identity on its own. A successful SSO login also does not mean every resource is permitted for access.

## 2. Layers of identity data

To govern the lifecycle accurately, data should be separated by purpose and relationship rather than dumping every field into a single `users` table.

| Data layer | Typical fields | Who is typically the authoritative source? | Control point |
|---|---|---|---|
| Core human identity | `personId`, `employeeNumber`, employment status | HRIS or partner management system | Stable identifier; avoid duplicate people |
| Organizational attributes | Department, role/position, location, `managerId`, effective date | HRIS, organizational management system | Handle role transitions and late-arriving data |
| IdP profile | `idpSubject`, `issuer`, display name, login status | IdP | Do not equate email with subject ID |
| Application accounts | `applicationId`, `accountId`, `externalId`, `active` | Target application; provisioning system stores the mapping | Detect orphaned accounts and state drift |
| Groups, roles, and entitlements | `groupId`, `roleId`, `resourceId`, `permission` | IAM, resource owners, and policy engine | Least privilege, separation of duties |
| Authentication and recovery | MFA method, passkey enrollment status, last-changed timestamp | IdP / authentication service | Protect secrets; restrict sensitive recovery data |
| Events and approvals | `eventId`, `effectiveAt`, `approvedBy`, `reason` | HRIS / ITSM / IAM workflow | Prevent duplicate processing; trace decisions |
| Audit data | Who, action, resource, outcome, timestamp, correlation ID | Originating source and protected log store | Tamper resistance, restricted access, and retention |
| Non-human identities | `serviceIdentityId`, `ownerId`, `purpose`, `expiresAt` | Workload / secrets / IAM management platform | Assigned owner, scoped permissions, and lifecycle |

### 2.1. PII, sensitive data, and authentication secrets

Some identity data is **personal data** because it can identify or be linked to an individual; for example, full name, work email, employee number, and access history. Encrypted or pseudonymized (`pseudonymized`) data may still constitute personal data when re-linking is possible.

It is necessary to distinguish:

1. **Business-required attributes:** such as employee number, department, and active employment status.
2. **High-sensitivity data:** identity proofing documents, biometric information, account recovery data, or detailed activity history.
3. **Secrets:** passwords, refresh tokens, API keys, private keys; do not treat these as profile attributes to be broadly synchronized.

If a verification workflow requires inspecting identity documents, the verification outcome can simply store `proofingStatus=verified`, the method, and the verification timestamp. Do not copy document images into every target system merely so they know the account has been verified.

## 3. Accurately recognizing one subject across multiple systems

One person may have multiple different identifiers. Good design maintains **a single stable core identity**, while managing mappings to each account in each system.

```mermaid
flowchart LR
    H[HRIS / HR source] --> I[Core identity\npersonId]
    I --> P[IdP profile\nissuer + subject]
    P --> S[SSO session]
    I --> M[Account mapping catalog]
    M --> A[SaaS account A\nSCIM id]
    M --> B[Internal account B\naccountId]
    A --> EA[Groups and entitlements]
    B --> EB[Roles and policy]
    I --> V[Lifecycle and approval history]
```

### 3.1. Choosing identifier keys

Do not use email, full name, or phone number as a long-term unique linking key: they can change, be recycled, or collide across the organization.

| Identifier | Typical stability scope | Usage |
|---|---|---|
| Organization-issued `personId` | Stable within the identity management domain | Core identity key; should not be reused |
| `employeeNumber` | Follows HRIS rules; may change upon rehire | Business identifier; confirm policy before using it for data joins |
| `iss` + `sub` in OpenID Connect | `sub` is unique only within the scope of `iss` | Identify users from OIDC tokens |
| `NameID` in SAML | Depends on format and federation configuration | Must verify stability and scope with the IdP |
| SCIM User `id` | Issued by the SCIM server within that service's scope | Identify the record inside the target application |
| SCIM User `externalId` | Assigned by the provisioning client | Link the target record back to the source subject |
| Email / `userName` | Can change or be reassigned | Login / contact attribute, not a core key |

When multiple tenants or multiple IdPs coexist, mappings must include the issuing domain and tenant. Two identical `sub` values issued by two different issuers **do not refer to the same person**.

Conceptual example of identity and account linking tables:

```text
Identity(personId, lifecycleState, employmentType)
IdpSubject(personId, issuer, subject, tenantId)
ApplicationAccount(personId, applicationId, tenantId, externalId, scimId, active)
EntitlementAssignment(personId, resourceId, entitlementId, source, validFrom, validTo)
IdentityEvent(eventId, personId, eventType, effectiveAt, observedAt, sourceVersion)
```

Key constraints:

- `personId` is immutable and never reused within the defined management domain.
- The application mapping key must include `applicationId` and `tenantId`; `scimId` has meaning only within the service that issued it.
- An entitlement must have an authorization source (`source`), an accountable person or policy, and an expiration when appropriate.
- Every change event must carry a deduplication key and an effective timestamp; do not assume delivery order always matches business order.
- A technical account should have an `ownerId` or owning group, but must **not** be merged into the owner's human identity.

### 3.2. Minimal identity record example

Below is illustrative data; production systems may split this across multiple tables or services. Email addresses use the dummy domain `example.invalid`.

```json
{
  "personId": "p-7f42",
  "source": {
    "system": "HRIS",
    "recordId": "hr-2048",
    "version": 18
  },
  "lifecycle": {
    "state": "active",
    "effectiveFrom": "2026-11-01T00:00:00Z"
  },
  "profile": {
    "workEmail": "linh@example.invalid",
    "departmentId": "engineering-platform",
    "managerId": "p-3a21"
  },
  "federation": [
    {
      "issuer": "https://idp.example.invalid/tenant-a",
      "subject": "subject-9182"
    }
  ],
  "accounts": [
    {
      "applicationId": "source-control",
      "tenantId": "company-a",
      "externalId": "p-7f42",
      "scimId": "app-user-5501",
      "active": true
    }
  ]
}
```

This example is for understanding relationships; the entire record should not be exported to every application by default. Each target should receive only the attributes needed to perform an approved function.

## 4. Authoritative data sources and synchronization flows

Identity data often comes from multiple providers, yet **each critical attribute must have a clearly defined authoritative source**. HRIS may own employment status; the IdP owns login status; the target application owns the account ID it issues; and the resource owner is responsible for approving privileged access.

```mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as Identity lifecycle service
    participant IdP as IdP
    participant App as Application via SCIM
    participant Audit as Audit store
    HR->>IAM: Event: joiner/mover/leaver + version
    IAM->>IAM: Validate source, data, effective time, idempotency
    IAM->>IdP: Create/update/disable identity
    IdP-->>IAM: Result + subject mapping
    IAM->>App: Provision/update/deactivate account
    App-->>IAM: Result + SCIM id
    IAM->>Audit: Decision, changes, errors, correlation ID
    IAM->>App: Periodic reconciliation
    App-->>IAM: Actual state and entitlements
```

Distinguish three flow types:

- **Federation (SSO):** enables login via an IdP, typically using OIDC or SAML. Federation alone does not guarantee that accounts, entitlements, and HR data in an application have been created or revoked.
- **Provisioning (e.g., SCIM):** creates, updates, and deactivates accounts and can synchronize group memberships to applications.
- **Reconciliation:** compares desired state in IAM against actual state in applications, detecting orphaned accounts, entitlement drift, or failed API operations.

A change in the HRIS is not necessarily propagated instantaneously. Therefore, it is necessary to track `effectiveAt`, `observedAt`, source version, retry queues, dead-letter queues, and per-application sync status.

## 5. Identity data in Joiner–Mover–Leaver

The identity lifecycle is not merely creating or deleting a record: it is the process of keeping **account state and access rights accurately aligned with the current relationship between the subject and the organization**.

| Stage | Input data | Identity and access processing | Required evidence |
|---|---|---|---|
| **Joiner**: onboarding | Employee ID, start date, org unit, manager, contract type, verification result | Create core identity; link IdP; enroll MFA; create target accounts; apply birthright roles | Who triggered it, policy applied, target provisioning successes/failures |
| **Mover**: role change | New department/position/manager, effective date, exception requests | Recompute groups/roles/attributes; revoke old privileges no longer valid; grant new access after approval if needed | Before/after access diff, policy and approvals, time-bound exceptions |
| **Leaver**: departure | Termination date/time, authorized processing reason category, urgency level | Disable login; revoke sessions/tokens; disable/deprovision accounts; revoke keys, external access | Event receipt time, execution time per target, unresolved errors |

### 5.1. Joiner: identification and initial provisioning

A typical joiner workflow:

1. The HR source emits `personId` and a valid status along with a start date.
2. IAM checks for duplicate data, prior identity links, and proofing requirements.
3. The IdP creates a subject or links an existing subject; the user enrolls an appropriate MFA factor.
4. IAM computes *birthright access* by role and unit, enforcing *separation of duties* (SoD) policies.
5. Provisioning creates accounts in applications and stores the IDs returned by those applications.
6. The audit system records decisions, outcomes, failed tasks, and follow-up schedules.

**Rehire** is a case requiring an explicit policy: a returning individual may come back with a different employee number or in a new org unit. Do not rely solely on email to restore all old entitlements; verify core identity, new requirements, and valid access state.

### 5.2. Mover: preventing privilege accumulation

When a person transfers from Support to Finance, merely **adding** the new role causes *privilege accumulation*. The proper process computes the expected entitlement set from the new context:

```text
expectedAccess = birthrightAccess(newRole, newDepartment, location)
               + approvedExceptions(validAt = now)
actualAccess   = discoveredAccessFromTargetSystems()
grant          = expectedAccess - actualAccess
revoke         = actualAccess - expectedAccess
```

Set subtraction is a conceptual model; actual implementation must distinguish direct grants, group-inherited access, and shared-account permissions. An entitlement outside the expected list may belong to an approved exception or pending revocation; do not delete it automatically without identifying the owner and grant source.

When a handover period exists, exceptions must specify an approver, concrete scope, and `expiresAt`. Avoid letting temporary permissions turn into permanent access due to the lack of a revoking owner.

### 5.3. Leaver: revoking all access paths

Disabling the IdP account is an essential step, but insufficient on its own: active login sessions, application API tokens, SSH keys, or local accounts may continue working.

Execution order must account for urgency and system dependencies:

- Block new authentication at the IdP and revoke sessions / refresh tokens according to IdP and application capabilities; apply real session controls instead of assuming already-issued access tokens immediately lose validity.
- Disable or remove access in target systems via SCIM, APIs, or documented manual runbooks.
- Revoke keys, VPN access, source repository access, secrets, and related administrative sessions; inspect direct access paths that bypass SSO.
- Transfer ownership of data, jobs, and service accounts before deleting the owner's account if required by business operations.
- Reconcile outcomes, open incidents for unconfirmed targets, and retain evidence per retention policy.

**Deactivation** and **deletion** carry different meanings. Retaining records temporarily may be necessary for audit, legal, or recovery purposes; retention periods and legal bases must be determined by policy rather than assuming all data should be kept forever.

## 6. SCIM and account-level identity data

System for Cross-domain Identity Management (**SCIM 2.0**) standardizes resources such as User and Group along with account management operations. SCIM synchronizes state and attributes; it does not replace SSO authentication mechanisms.

Illustrative SCIM User creation example:

```http
POST /scim/v2/Users HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <provisioning-token>

{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "externalId": "p-7f42",
  "userName": "linh@example.invalid",
  "name": {
    "givenName": "Linh",
    "familyName": "Tran"
  },
  "active": true
}
```

The SCIM application assigns an `id` to the new resource. IAM should store the `externalId` ↔ `id` mapping together with `applicationId`/tenant, and handle cases where a request times out even though the account was already created to avoid duplicates.

Example of deactivating an account via SCIM PATCH:

```http
PATCH /scim/v2/Users/app-user-5501 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <provisioning-token>

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
```

A SCIM implementation may not fully support every operation, extension schema, or group sync. When designing a connector, establish capabilities, error codes, rate limits, retry logic, and how to verify actual state. Do not treat a success response from a single endpoint as proof that all applications and sessions have been revoked.

## 7. Identity data for RBAC and ABAC

To make access decisions, the policy engine needs identity data that is **accurate, fresh, and clearly sourced**.

- **RBAC (Role-Based Access Control):** maps users to roles and roles to permissions. For example, the `finance-reader` role has permission to view reports.
- **ABAC (Attribute-Based Access Control):** evaluates attributes of the subject, resource, action, and context. For example, only individuals in Finance using a compliant device can access reports belonging to that exact unit during an allowed time window.
- **Group-based provisioning:** groups in an IdP or SCIM commonly support provisioning accounts and roles in applications; a group is not always equivalent to a role in the policy engine.

Illustrative policy example:

```text
allow(subject, action, resource, environment) when:
    subject.lifecycleState == "active"
    AND subject.departmentId == resource.ownerDepartmentId
    AND action == "read"
    AND resource.classification <= subject.clearance
    AND environment.deviceCompliant == true
```

Values such as `clearance`, resource classification, and device compliance must come from trustworthy sources and be updated promptly. If a mover's department attribute arrives late, access decisions may rely on stale state. Sensitive operations must define caching mechanisms, attribute freshness windows, fail-closed denial when critical data is missing, and decision auditing.

Apply the **least privilege** principle by granting only permissions needed for the task, with time bounds for privileged rights; use **SoD** to prevent conflicting permission combinations, such as one individual both creating and approving a payment when policy forbids it.

## 8. Service accounts and workload identities

Not every identity belongs to a human logging in interactively. CI/CD pipelines, batch jobs, microservices, and bots may require dedicated identities to call APIs.

A service identity should minimally record:

| Attribute | Purpose |
|---|---|
| `serviceIdentityId`, `systemId` | Identify the workload and environment |
| `ownerId` / `ownerTeamId` | Accountable unit when an individual owner changes roles |
| `purpose`, `resourceScope` | Explain why it exists and what it is permitted to access |
| `authenticationMethod` | Workload identity federation, certificate, managed identity, or secret |
| `createdAt`, `expiresAt`, `lastUsedAt` | Lifecycle management, detecting unused accounts |
| `rotationPolicy`, `reviewedAt` | Enforce rotation and periodic reviews |

Prefer manageable workload authentication that issues short-lived credentials when the platform supports it. If long-lived keys are required, store them in a secret manager, restrict read access, and enforce rotation and revocation procedures. Never use an employee's personal account as the operational identity of a service.

During an owner's leaver workflow, inspect service account **ownership** to reassign accountability and review permissions. Do not automatically delete a service identity serving a production system merely because its owner left the company; revocation decisions must consider business dependencies and replacement plans.

## 9. Privacy by design for identity data

Because IAM can connect many systems, identity data carries a risk of over-centralization. Privacy controls must be embedded from schema and API design all the way through data deletion.

### 9.1. Purposeful collection and sharing

- **Data minimization:** collect, sync, and retain only attributes serving a defined purpose. An app provisioning accounts may need `userName`, `externalId`, and groups; it does not necessarily need date of birth or national ID documents.
- **Purpose limitation:** do not reuse login logs or HR data for behavioral analytics outside the disclosed and authorized scope.
- **Field-level access:** support staff can inspect provisioning status without viewing sensitive proofing data or secrets.
- **Segregation:** proofing data, credentials, audit records, and organizational profiles may require separate access controls and retention cycles.
- **Tenant isolation:** every query and mapping must be tenant-scoped; never allow one tenant to use another tenant's ID to read or modify an identity.

### 9.2. Protection in storage and transit

Use secure transport, appropriate encryption at rest for sensitive data, restricted service account privileges, key management, log store access controls, and anomalous query monitoring. For passwords, store the output of a salted, properly configured password hashing algorithm; **never store or log plaintext passwords**. Tokens and secrets must be masked in logs and error messages.

An internal code without a name can still be personal data if the organization holds a reverse lookup table; replacing `personId` with a pseudonym does not by itself turn a record into anonymous data.

### 9.3. Retention, deletion, and data subject requests

Retention policies must be defined separately for operational profiles, account mappings, approval evidence, verification data, and audit trails. When the purpose ends, perform deletion or anonymization as required; when retention obligations remain, restrict access and prevent reuse. There must be a way to track data that has propagated to caches, backups, analytics systems, and third-party recipients.

Requests to access, rectify, or erase personal data must be evaluated against applicable laws, contracts, audit obligations, and organizational policies per jurisdiction. Do not automatically equate an erasure request with immediately deleting all security logs that are subject to mandatory retention.

## 10. Auditability: answering who, which access, why, and since when

Lifecycle auditing differs from a single log line stating "API returned 200." It must connect **input event → policy decision → approval → dispatched command → confirmation state → reconciliation**.

Illustrative audit event structure:

```json
{
  "eventId": "evt-000831",
  "correlationId": "flow-0052",
  "occurredAt": "2026-11-23T03:15:00Z",
  "actor": {
    "type": "system",
    "id": "iam-lifecycle-worker"
  },
  "subject": {
    "personId": "p-7f42"
  },
  "action": "entitlement.revoked",
  "target": {
    "applicationId": "source-control",
    "entitlementId": "repo-admin"
  },
  "reasonCode": "role_changed",
  "sourceEventId": "hr-event-991",
  "policyVersion": "2026-11",
  "outcome": "success"
}
```

In production audit logs, avoid embedding emails, identity documents, tokens, or full request/response bodies unnecessarily. Protect logs from unauthorized modification, restrict readers, set appropriate retention cycles, and synchronize clocks for accurate investigation.

When a leaver event fails in an application, evidence must clearly show which system still retains access, what the error was, how many retries occurred, who received the alert, and how the issue was closed. Having only an action log stating "request sent" is insufficient to confirm access was revoked.

## 11. Consistency and quality of identity data

Data errors often cause IAM misbehavior even when processing code has no syntax bugs.

| Scenario | Consequence | Mitigation |
|---|---|---|
| One person gets two `personId` values due to email change or rehire | Two sets of permissions, hard to revoke completely | Verified identity-linking workflow, stable keys |
| An email is reassigned to a new hire | Incorrectly links to old accounts | Never use email as person key; verify account ownership |
| A mover event arrives after a leaver event | May re-grant access to a departed employee | State machine, versioning, effective time, and regression guards |
| App provisioning succeeds but response times out | Retry creates duplicate accounts | Idempotency, lookup by scoped external ID |
| IdP disabled while app sessions remain valid | Residual access | Per-target session/token revocation, check independent login paths |
| Entitlements granted directly in SaaS outside IAM | Drift between expected and actual access | Discovery/reconciliation and access reviews |
| Account has no owner or is unused for a long time | Orphaned privileges | Mandatory owner, periodic reviews, and expiration workflow |
| Employee leaves while job still uses personal API key | Pipeline breaks or API key stays active post-departure | Migrate to service identity and rotate secrets |
| Logs contain access tokens or proofing data | Data leakage | Redaction, log access control, and schema checks |

### 11.1. Event processing rules

Event-driven provisioning requires state constraints and duplicate handling. Pseudocode example:

```python
def process_identity_event(event, identity):
    validate_source(event)
    if already_processed(event.event_id):
        return "duplicate_ignored"
    if event.source_version <= identity.last_source_version:
        return "stale_ignored"

    proposed = transition(identity.lifecycle_state, event)
    validate_transition(identity.lifecycle_state, proposed)

    save_desired_state_and_outbox_atomically(
        identity_id=identity.person_id,
        state=proposed,
        source_version=event.source_version,
        event_id=event.event_id,
    )
    return "accepted"
```

This is logic illustration, not production code. In multi-source environments, comparing a single global version number is insufficient; attribute ownership and event merge rules must be defined. Dispatching commands to applications should use an outbox/retry mechanism and reconciliation, because updating the IAM database and calling external APIs do not sit inside a single atomic transaction.

### 11.2. Operational indicators to monitor

Measurable indicators include:

- **Provisioning latency:** delay from event effective time until each target confirms.
- **Deprovisioning completeness:** ratio of systems and accounts confirmed revoked versus the list of targets requiring revocation.
- **Orphaned-account count:** number of application accounts that cannot be mapped to a valid identity or service owner.
- **Excess entitlement count:** number of actual entitlements outside the approved entitlement set.
- **Identity matching exceptions:** number of duplicate or unlinked identity cases requiring manual resolution.
- **Overdue access reviews:** number of entitlements not confirmed by owners on schedule.

Thresholds and remediation SLAs depend on application risk level; a single universal number should not be applied across all systems.

## 12. End-to-end scenario: one identity across three transitions

Suppose **Linh** joins Engineering on Nov 01, transfers to Security on Nov 15, and ends employment on Nov 30. Illustrative data:

| Event | Core identity | Expected attributes / access | Post-sync verification |
|---|---|---|---|
| Nov 01 — Joiner | `personId=p-7f42` created and kept stable | `department=engineering`; group `eng-read`; MFA enrolled | IdP subject exists, app accounts linked, and baseline groups accurate |
| Nov 15 — Mover | Still `p-7f42` | `department=security`; add `security-read`; remove `eng-read` when no longer needed | Old rights removed at target apps; new rights have approval and effective date |
| Nov 30 — Leaver | ID retained for controlled reconciliation | `lifecycleState=inactive`; no remaining interactive or personal API access | IdP, sessions, SaaS, VPN, and tokens revoked; evidence stored and errors handled |

Key takeaway: **one stable identity spans the lifecycle while accounts, attributes, and entitlements change per event**. The entitlement set must reflect the new state across every target system, including systems with independent authentication mechanisms.

## 13. Guide to designing an identity data store

When implementing or evaluating an identity lifecycle management system, you can follow these steps:

1. **Inventory subjects and accounts:** employees, contractors, partners, machines, and services; mark creation source and owner.
2. **Define core identity and mapping keys:** separate person ID, IdP subject, SCIM ID, and account ID; specify tenant boundaries and duplicate/rehire handling.
3. **Assign an authoritative source per attribute:** clarify who may modify department, termination date, roles, and access exceptions.
4. **Design lifecycle states and events:** include effective date, source version, approver, idempotency, and alerts on anomalous data.
5. **Segregate profile, authentication, and audit data:** each group has its own access level, encryption, and retention period.
6. **Map data to authorization policies:** birthright roles, ABAC attributes, SoD, time-bound exceptions, and entitlement owners.
7. **Integrate IdP/SSO and provisioning:** clearly identify which apps are federation-only, which support SCIM, and which require custom handling.
8. **Build reconciliation and access reviews:** periodically inspect actual state, direct grants, orphaned accounts, and residual access.
9. **Prepare safe recovery / rollback scenarios:** especially for movers, leavers, and misidentified individuals, avoiding unintended restoration of old access.
10. **Verify privacy:** check which fields truly require sharing, who can view them, how long data is retained, and whether logs leak secrets/PII.

## 14. Common misconceptions

**"Each person only has one account."** In practice, one person may hold multiple accounts, including privileged administrative accounts. Core identity must link those accounts without erasing the boundaries and accountability of each account.

**"Email is the user ID."** Email is convenient for contact and login but can change or be recycled. SSO should process subjects scoped by issuer; IAM needs a stable core ID.

**"Having SSO means lifecycle is synchronized."** SSO solves federated authentication; provisioning, deprovisioning, and reconciliation are separate processes.

**"Blocking the IdP guarantees all access is gone."** Live sessions, local accounts, API tokens, and SSH keys require revocation mechanisms appropriate to each system.

**"RBAC/ABAC is just role checking."** Policy outcomes depend on the trustworthiness of identity attributes and context. Stale or erroneous attributes can lead to mistaken access grants.

**"A service account belongs to whoever created it."** The creator is only one stakeholder; a service identity must have an independent operational owner and handover process.

**"Hiding names in logs makes them anonymous."** Pseudonymous IDs or event traces can still be linked back to identify an individual. Privacy controls still apply while data remains identifiable.

## 15. Takeaways

Identity data is the **data foundation for decisions to grant, modify, and revoke access**. A sound IAM design separates core identity, application accounts, authenticators, attributes, entitlements, and audit evidence; maintains authoritative data sources and stable linking keys; propagates JML events accurately; reconciles against actual state; and protects personal data according to purpose, retention period, and sensitivity.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, the intersection between **privacy** and **identity lifecycle** comes down to a dual question: *what must we know about a subject to grant the right access?* and *how must we limit the collection, use, sharing, and retention of that information?* Addressing both simultaneously reduces residual access without building an excessive repository of personal data.

### Standards for further reading

- IETF [RFC 7643 — SCIM Core Schema](https://www.rfc-editor.org/rfc/rfc7643): defines User, Group, and standard attributes.
- IETF [RFC 7644 — SCIM Protocol](https://www.rfc-editor.org/rfc/rfc7644): create, read, update, delete, and PATCH operations on SCIM resources.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `iss`/`sub` identifiers and federated authentication via IdP.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): reference framework for identity proofing, authentication, and federation.
