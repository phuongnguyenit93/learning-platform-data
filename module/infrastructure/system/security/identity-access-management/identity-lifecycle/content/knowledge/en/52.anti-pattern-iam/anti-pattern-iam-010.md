# No Authoritative Identity Source: An Anti-Pattern in IAM Identity Lifecycle Management

## 1. Why Does IAM Need an Authoritative Identity Source?

In **Identity and Access Management (IAM)**, before deciding to grant, retain, or revoke access, an organization must know **who** a subject is, **what relationship type** they hold, **what status** they are in, **what role** they perform, and **who is accountable for attesting to that data**. This information must come from authoritative, verified sources—never assuming any account appearing in an application represents a valid identity.

**"No authoritative identity source"** is the anti-pattern where an organization lacks a designated trustworthy source (*authoritative source*) for identity data or lacks unified rules to reconcile multiple sources. Consequently, IAM systems can:

- Create multiple accounts for one person or conflate two distinct people into one.
- Grant access to employees, contractors, or partners before proper verification.
- Miss when someone changed roles or ended a contract.
- Trust stale data in an IdP, spreadsheet, or app over fresh lifecycle events.
- Retain local accounts, groups, sessions, and tokens after the access basis ended.
- Evaluate **RBAC/ABAC** using unowned, inaccurate, or stale attributes.
- Fail to audit **why** an identity was created and **who** attested to its current state.

In the **Joiner–Mover–Leaver (JML)** identity lifecycle module, an authoritative identity source underpins identity proofing, **IdP** account creation, **SSO** login, **SCIM** sync, policy-driven access, reviews, and reducing residual access. Even ultra-fast automation is dangerous when **input data lacks authority**.

**Learning objectives:** identify authoritative identity sources by subject type, design data precedence rules, establish stable identity links, resolve conflicting data, build auditable JML workflows, and test to prove target-system states match authoritative sources.

## 2. An "Authoritative Source" Is Not Necessarily a Single Database

*Source of truth (SoT)* broadly refers to a baseline source for a data domain. In IAM, a more precise framing is the **authoritative source per attribute and event** (*authoritative source of identity data*). Never assume one system is always right for every field.

Examples:

| Data or decision | Common authoritative source | What not to infer |
|---|---|---|
| Employee employment status and end date | Authorized HRIS/HR | `ACTIVE` IdP account means still employed |
| Employee ID, contract type, org unit | HRIS per hiring workflow | Email is a permanent primary identifier |
| Contractors and engagement dates | Vendor/contractor management, procurement, internal sponsor | Contractors necessarily appear in employee HRIS |
| Partners/guests and access purpose | Contract records, projects, internal sponsor | Active partner IdP user means authorized in your system |
| Applications, resources, business owners | Approved application/resource registry | Whoever created an account is its long-term owner |
| Service/workload identities | Deployment platform, CMDB/registry, workload owner | Workloads have an "HR employee" like humans |
| Username, MFA, IdP login state | Operational IdP/directory | IdP is the sole authority for employment status |
| Approved roles/entitlements | IGA, RBAC/ABAC policies, resource owners | Target app groups are always the desired rights |
| Actual permissions, sessions/tokens in apps | Target applications/resources | Requested grant means execution succeeded |

Sometimes the IdP/directory is legitimately authoritative for an **operational attribute** such as login username or technical groups—valid when governed by clear ownership and sync rules. The anti-pattern arises from **not knowing which system holds authority per field**, or letting a downstream copy claim authority after drifting from upstream truth.

### 2.1. Authoritative Source, System of Record, and Downstream Copy

- **Authoritative source:** the authority confirming business truth within a defined scope—e.g., HR confirming an employee is a Leaver.
- **System of record:** a controlled repository for a business domain's records. It may be authoritative for certain attributes, though not automatically all.
- **Identity registry/identity graph:** the consolidation layer linking sources and resolving a person/workload across accounts; it **aggregates** rather than inventing employment facts.
- **IdP/directory:** handles authentication and account lifecycles; consumes status from HR to enforce disabling.
- **Downstream application:** receives users, groups, and entitlements; queried to verify effective permissions, never deciding whether an employee still works at the company.

A sound architecture can have **multiple authoritative sources** with clear boundaries. Rather than forcing every field into one "master database," ensure **every critical attribute has an owner, source, update mechanism, and conflict-resolution rule**.

## 3. Common Forms of "No Authoritative Identity Source"

| Manifestation | Example | Real-world risk |
|---|---|---|
| Manual per-app account creation | Admins create users from emailed or chat requests | Orphan accounts missing Leaver events |
| Ungoverned Excel spreadsheets as source | Multiple employee CSVs emailed around | Unclear which copy is current or who approved edits |
| IdP treated as source of all truth | User `enabled` treated as proof of active contract | Un-disabled Leavers keep access |
| Multiple HR feeds without precedence | Two feeds send conflicting departments | ABAC grants wrong access from stale department |
| Linking accounts by email | Name changes or recycled emails | Merged history, risk of inheriting another's rights |
| No source for contractors | Vendor users exist only inside SaaS apps | Access persists past project end |
| Creator treated as service-account owner | Engineer leaves, pipeline keeps running | Unowned credentials and permissions |
| Updates missing effective timestamps | HR edits record after contract end time | IAM does not know when to revoke |
| Unversioned source mappings | `department→role` rule changed without audit | Cannot explain why a user got a role |
| Never reconciling target systems | IAM marks disabled while local SaaS user stays active | Post-Leaver residual access despite "green" dashboards |

Every case may **appear to work fine** at Joiner: users log in and work. Flaws surface during **Mover, Leaver, contract changes, owner transitions, rehires, or incidents**.

## 4. Real-World Scenario: "HR Says Departed, System Still Lets Them Log In"

Suppose an organization runs a financial reporting app across three sources:

1. HRIS records employee **Ha** transferred from accounting to support on October 1.
2. IdP still holds `department=finance` because a sync job silently failed without alerting.
3. The SaaS app reads `finance-export` from an old directory and continues granting report-export rights.

On October 15, Ha leaves the company; HRIS sets status to `TERMINATED`, yet ops disables only her primary IdP account. The SaaS app keeps a **local account and standalone session**.

Illustrative state map:

```text
Person (HRIS):           person-0042
HR employmentStatus:     TERMINATED (effective 2026-10-15)
HR department:           customer-support (effective 2026-10-01)
IdP username:           ha.nguyen
IdP department:         finance   [STALE]
IdP account:            DISABLED
Legacy directory group: finance-export [STALE]
SaaS local account:     ACTIVE   [RESIDUAL]
SaaS entitlement:       export-financial-report [RESIDUAL]
SaaS session:           ACTIVE   [UNVERIFIED]
```

If the IdP's `department` were allowed to "write back" into HRIS, authoritative data would be corrupted further. Using stale directory attributes in RBAC/ABAC retains old-role access. And looking solely at IdP `DISABLED` hides the active local account.

**Proper handling:** designate HRIS authoritative for employment status and department, build JML event pipelines, detect stale IdP attributes, reconcile effective SaaS access, revoke accounts/sessions/tokens per platform capability, and retain evidence of every fix/revocation. Never conclude "Leaver complete" after disabling only one account.

## 5. Authoritative Sources by Identity Type

### 5.1. Workforce Employees

HRIS or authorized HR workflows typically govern **employment status, person ID, start/end dates, worker type, and reporting lines**. Still, HRIS systems experience typos or delayed entries; validate data, enforce integrity constraints, track effective timestamps, and control edit access.

Distinguish **identity proofing** (verifying who the person truly is at required assurance) from IdP account creation. Receiving a new HR row does not always prove background/identity verification finished; systems should track `PENDING_VERIFICATION` before auto-granting sensitive access.

### 5.2. Contractors, Vendors, and External Users

Contractors may sit outside employee HRIS. Another governed source—vendor management, contracts, project records, and an **internal sponsor**—must confirm the relationship and timeframe. Distinguish:

- The external person's identity authenticated by their partner IdP.
- That person's access **in your organization's apps**, decided by internal sponsors/resource owners and policies.
- End dates of the contract, project, or individual access.

If the partner IdP still marks a user `ACTIVE` after your contract ends, your receiving app must **block access per internal basis**. Federated SSO never replaces contract/sponsor sources.

### 5.3. Customers and Product External Identities

A product may use **customer registration, scoped KYC/identity proofing, subscription/billing, or contract records** for distinct states. Never assume a verified email alone proves membership in an enterprise customer account or org-admin authority.

For customer identities, build dedicated user–tenant–membership–role links honoring purpose limitation and privacy rules. **Authority sources for B2C/B2B customers differ from employee HR sources.**

### 5.4. Service Accounts and Workload Identities

Service accounts, service principals, bots, CI runners, and Kubernetes workloads lack personal employment relationships. Authority typically rests in **application/workload registries, governed deployment platforms, CMDBs, and platform IAM**, paired with active business and technical owners.

Link every workload to purpose, resources, permissions, runtime scope, credentials or trust federation, and app lifecycle. Just because an engineer **created** a service account does not make them its permanent authoritative source. On creator Mover/Leaver, hand over ownership and revoke personal rights rather than deleting needed production workloads.

## 6. Per-Attribute Data Authority Model

Before writing sync rules, define an **authority matrix**:

| Attribute/event | Preferred authoritative source | Verifying owner | Handling when missing or conflicting |
|---|---|---|---|
| `personId` | Identity registry/HR stable ID per linking rules | HR/IAM | Halt auto-linking on duplicates or ambiguity |
| `employmentStatus` | HRIS for employees | HR | Never overwrite from IdP `enabled` state |
| `effectiveEndAt` | Authorized HRIS/contract source | HR/procurement | Assign owner if mandatory end time is missing |
| `department`, `managerId` | Approved HRIS/org structure | HR/line manager | Use versioning and effective timestamps |
| `contractStatus` | Contract/vendor management | Procurement/sponsor | On expiration, trigger review/revocation per policy |
| `sponsorId` | Internal sponsor workflow | Resource/business owner | Deny sensitive guest rights without a valid sponsor |
| `loginName`, `mfaState` | Operational IdP/directory | IAM | Never treat login state as employment authority |
| `roleEligibility` | Policy/IGA with role owners | Role/resource owner | Independent approval beyond baseline |
| `actualEntitlements` | Target apps/cloud/databases | Technical custodian | Reconcile against desired state; open drift findings |
| `workloadStatus` | Deployment/workload registry | Workload owner | Handle retirements/migrations; never infer from HR |

**One field may have multiple contributing sources provided resolution rules are explicit.** Display email, for example, may originate in HR or be updated in IdP, whereas account-linking IDs must stay immutable across email changes.

### 6.1. Never Use "Last-Write-Wins" Everywhere

*Last-write-wins* fails for security-critical data when source authority is ignored. An update at 10:05 from a low-trust app must never overwrite a `TERMINATED` status confirmed by HR at 10:00.

Instead, resolve by **source authority rank + event version + effective time**. If two equally authoritative sources conflict, route to an owner conflict-resolution workflow rather than picking arbitrarily.

### 6.2. Never Default to Fail-Open When Sources Drop

If an HR feed stalls, previously verified accounts may continue authenticating under temporary policy, yet systems **must not auto-create accounts or elevate sensitive privileges from missing/stale data**. Define explicitly:

- Which data may be cached and for how long.
- Which actions freeze new grants when trusted sources are absent.
- Which existing entitlements still expire on separate Leaver/expiry timers.
- How break-glass operates if a source outage blocks incident recovery.

**Fail-safe** balances security and availability: do not shut down all production services just because an HR feed lags, yet never open all permissions when sources cannot be verified.

## 7. Stable Identifiers: Separating People, Accounts, and Emails

One person can hold several accounts: primary IdP user, secondary admin account, SaaS user, local legacy account, or project-based partner identity. **Email is an unreliable primary key** because emails change, act as aliases, get recycled, or collide across domains.

Design a **stable internal identity ID** with explicit per-system links:

```text
person:0042
  ├── workforce-record: hr-7042
  ├── idp-account: oidc-sub:8f3c... (issuer: corp-idp)
  ├── privileged-account: ha.nguyen-admin
  ├── saas-account: crm-user:889
  └── legacy-account: finance-142

workload:orders-export
  ├── application:orders
  ├── deployment:prod/orders-exporter
  ├── iam-principal:svc-orders-export
  └── owner:team:data-platform
```

Humans and workloads are separate entity classes. Account links must record **link provenance, timestamp, evidence, and status**—never a one-off email string match.

### 7.1. Rules Against Mis-Correlation

- Resolve via **stable person ID + authoritative issuer**, never name/email alone.
- In OIDC federation, typically require `(issuer, subject)` instead of `email`; in SAML, use properly IdP-scoped governed subject IDs and stable attributes.
- Never auto-link external accounts to internal privileged accounts on matching email or username.
- Flag ambiguous or duplicate records for **investigation** rather than auto-granting combined rights.
- Across employee ID changes, IdP swaps, or account merges/splits, keep mapping history and approvals, and check target permissions.
- For **rehires**, never restore old entitlements solely because the email matches.

### 7.2. Identity Resolution Is Not Authorization

Linking two accounts to one human helps uncover residual accounts, yet **does not authorize that person to use both**. Authorization still depends on roles, resource owners, SoD, environment tier, and lifecycle state.

## 8. Authoritative Identity Source Architecture for Joiner–Mover–Leaver

```mermaid
flowchart TD
    HR[HRIS: employees and JML events] --> INTAKE[Source adapters + data validation]
    VMS[VMS / contracts / sponsors] --> INTAKE
    CUST[Customer/partner membership sources] --> INTAKE
    WORK[Workload registry / deployment inventory] --> INTAKE
    INTAKE --> AUTHORITY[Attribute authority rules + provenance]
    AUTHORITY --> GRAPH[Identity registry / identity graph]
    GRAPH --> LIFE[Lifecycle engine: Joiner / Mover / Leaver]
    LIFE --> IGA[IGA: policy, owner, approval, SoD]
    IGA --> IDP[IdP / directory: accounts, groups, MFA, SSO]
    IGA --> PROV[SCIM / API / connectors]
    IDP --> APPS[SaaS / cloud / DB / legacy]
    PROV --> APPS
    APPS --> RECON[Actual access / reconciliation]
    RECON --> IGA
    AUTHORITY --> AUDIT[Audit: source, changes, versions, evidence]
    LIFE --> AUDIT
    IGA --> AUDIT
    RECON --> AUDIT
```

The architecture spans four layers:

1. **Business sources:** each source holds authority over its assigned identity types or attributes.
2. **Normalization, validation, and linking:** validate schemas, provenance, IDs, statuses, and timestamps; merge per rules and flag conflicts.
3. **Access decisions and enforcement:** JML/IGA compute desired accounts/entitlements; IdP/SSO authenticate, SCIM/connectors push updates, RBAC/ABAC enforce policies.
4. **Reconciliation and attestation:** read actual target state, catch unattributed access, certify/revoke, and retain evidence.

**SSO does not turn an IdP into HR truth; SCIM does not validate input quality; RBAC/ABAC cannot fix wrong attributes.** Components are only as trustworthy as their upstream sources, policies, and reconciliation loops.

## 9. Input Validation and Provenance Governance

*Provenance* records **where an attribute came from, when it updated, who/which system attested it, and which rule accepted it**. It is foundational for audits when sources disagree.

An attribute record should include:

| Field | Purpose |
|---|---|
| `identityId` / `attributeName` | Subject key and attribute name |
| `attributeValue` | Controlled value per data classification |
| `authoritySourceId` | Source authorized for this attribute |
| `sourceRecordId` | Record ID in the origin system |
| `sourceEventId` | Update event ID for deduplication |
| `sourceVersion` | Source-supplied version/sequence |
| `effectiveAt` | When the value takes business effect |
| `observedAt` / `processedAt` | When the adapter saw and processed the data |
| `verifiedBy` / `verificationLevel` | Verification evidence or trust process |
| `policyVersion` | Precedence and merge policy active at processing time |
| `status` | ACCEPTED, CONFLICT, REJECTED, PENDING... |

**Illustrative internal** YAML example, not a SCIM schema:

```yaml
identityAttribute:
  identityId: "person:0042"
  attributeName: "employmentStatus"
  attributeValue: "TERMINATED"
  authoritySourceId: "hris:main"
  sourceRecordId: "hr-7042"
  sourceEventId: "hr-event-1198"
  sourceVersion: 34
  effectiveAt: "2026-10-15T17:00:00+07:00"
  observedAt: "2026-10-15T09:59:50Z"
  processedAt: "2026-10-15T10:00:01Z"
  verificationLevel: "SOURCE_ATTESTED"
  policyVersion: "identity-authority-v5"
  status: "ACCEPTED"
```

Note the time-zone offset: `17:00+07:00` equals `10:00Z`. Here the event arrived slightly ahead of effective time and activates at that instant. Never substitute `processedAt` for `effectiveAt` when timing Leaver execution.

### 9.1. Ingest-Time Data Quality Checks

- Verify **source** signatures/API identities and event-publishing authorization; reject unauthenticated JML webhooks.
- Check non-null IDs, identity types, timestamps, valid statuses, and source-specific required fields.
- Restrict sensitive attribute edits: standard accounts must never self-modify `employmentStatus`, `managerId`, or `roleEligibility`.
- Detect duplicates, recycled IDs, out-of-domain values, and out-of-order events.
- Route bad records to an **owned quarantine** with SLAs and evidence; never silently drop or auto-fill elevating values.
- Protect PII; never dump whole HR profiles into logs or unnecessary downstream channels.

## 10. Separate Identity Lifecycle State from Account State

HR systems may track `PRE_HIRE`, `ACTIVE`, `LEAVE_OF_ABSENCE`, `TERMINATED`. IdPs use `ENABLED/DISABLED`; SaaS uses `active=true/false`; IAM workflows use `REQUESTED/PROVISIONED/VERIFIED`. **Never use these interchangeably.**

| Scope | Question answered by state | Example |
|---|---|---|
| **Business identity lifecycle** | Is the employment/partner relationship active? | `ACTIVE`, `TERMINATED` |
| **Identity verification** | Has the identity passed required proofing? | `PENDING`, `VERIFIED` |
| **IdP account lifecycle** | Can the principal sign in via this IdP? | `ENABLED`, `DISABLED` |
| **Target account lifecycle** | Is the app-local user active? | `ACTIVE`, `INACTIVE` |
| **Entitlement lifecycle** | Which roles/permissions may be used? | `GRANTED`, `REVOKED` |
| **Workflow state** | Are sync/revoke tasks verified? | `QUEUED`, `VERIFIED_REVOKED` |

**A `TERMINATED` person can still have an `ENABLED` account due to bugs**, and **an `ACTIVE` person can be temporarily `DISABLED` for security policy**. Catching discrepancies is precisely why source states and target technical states must remain distinct.

### 10.1. Leave of Absence, Suspension, and Rehires

Extended leave, temporary suspension, contract edits, and full termination require different controls. Base rules on **event codes, effective timestamps, and approved policies**, avoiding mapping every non-`ACTIVE` state to `TERMINATED`. On rehires, evaluate access freshly for the current role rather than restoring years-old production rights.

## 11. Joiner: From Authoritative Event to Valid Account

A safe Joiner flow:

1. **Source event:** HR or contract source confirms identity creation/onboarding with an effective timestamp.
2. **Verification:** check record ID, relationship type, required proofing evidence, and no identity collision.
3. **Identity correlation:** generate an internal identity ID or link to an existing record via trusted rules.
4. **Access policy:** compute role-based baselines and ABAC conditions; route exceptions for approval.
5. **Provisioning:** create IdP/directory account, configure auth, assign groups, provision app users via SCIM/APIs.
6. **Readback:** confirm actual target accounts/entitlements match and map to the right human.
7. **Audit:** store source event, decision, policy version, operation/correlation ID, target outcomes, and owners.

**Never auto-grant admin rights solely because a new employee row arrived.** HR confirms employment; it does not replace resource owners on production privilege decisions.

## 12. Mover: Preventing Role Creep from Stale Attributes

Mover is not merely updating `department` on a badge. It is an event that can shift the valid permission set:

```text
HR source (verified):
  before: department=finance, role=payment-analyst
  after:  department=customer-success, role=trainer

Desired entitlements:
  remove: finance-report-export, payment-analyst
  add:    training-portal-read, knowledge-base-editor
  keep:   employee-baseline

Actual entitlements:
  finance-report-export [STILL ACTIVE]
  training-portal-read  [ACTIVE]

Finding: RESIDUAL_ACCESS_AFTER_MOVER
```

A proper workflow must:

- Record **before/after** attributes, versions, and effective timestamps from the right source.
- Evaluate roles and permissions against current policy and check SoD conflicts.
- Dispatch removals for old permissions alongside grants for new ones—never merely adding groups.
- Reconcile direct grants, local accounts, nested groups, and target claim mappings.
- Resolve HR–IdP–SaaS mismatches using the authority matrix rather than arbitrarily picking whichever value looks "newest."

If a stale Mover arrives after an effective Leaver due to queue lag, the processor must prevent **re-granting permissions** to the departed person. Enforce event ordering, versioning, and terminal state rules per source.

## 13. Leaver: Authoritative Source Is Necessary; Target Revocation Proves Completion

When employment or contracts end, authoritative sources must supply **subject ID** and **effective timestamp**. IAM must handle scheduled departures, immediate terminations, date changes, and cancellations per policy—never assuming every Leaver runs only in an end-of-day batch.

```mermaid
sequenceDiagram
    participant H as HR / contract source
    participant G as Identity registry / IAM
    participant I as IdP / SSO
    participant P as SCIM / connectors
    participant A as Target apps / APIs
    participant O as Owner / Audit
    H->>G: LEAVER personId, effectiveAt, sourceEventId
    G->>G: Check source, version, identity links
    G->>G: Enumerate primary/secondary users, rights, credentials
    G->>I: Disable identity, handle IdP sessions
    G->>P: Deactivate accounts and revoke entitlements
    P->>A: Remove permissions / disable local users
    A-->>P: API result or task ID
    P-->>G: Applied / pending / error
    G->>A: Reconcile effective rights and sessions/tokens
    A-->>G: Actual state
    G->>O: Report verified / owned exceptions
```

A thorough Leaver path includes:

1. Trusting a **verified workforce/contract source** at the exact effective timestamp.
2. Finding all accounts linked to the person via stable identity IDs, not email alone.
3. Disabling the primary IdP principal, blocking new SSO logins, and handling sessions per platform capability.
4. Removing users/groups/roles in apps via SCIM/APIs or owned manual tasks.
5. Revoking local accounts, secondary admins, PAT/API keys, SSH keys, certificates, standalone app sessions, and related vault/PAM rights.
6. Handing over ownership of roles, apps, service accounts, or external sponsorships held by the departing person.
7. Reading back **actual state**, recording evidence, and opening owned deadlined exceptions for anything unverified.

**Never confuse deleting an HR row or disabling an IdP user with actual revocation.** Conversely, inactive workforce records are often kept for auditability and historical traceability per policy; deleting records is not required to block access.

### 13.1. When HR Feeds Lag or Miss a Leaver Event

Even authoritative sources suffer operational failures. Monitor feed lag, run periodic effective-state reconciliations, alert on silent feeds, and provide authorized emergency termination channels. Never use "the webhook hasn't arrived yet" as an excuse to leave high-risk accounts open when official departure confirmation already exists through another authorized process.

### 13.2. Blocking Re-Provisioning from Out-of-Order Events

Once an effective Leaver is processed, late Joiner/Mover messages must never flip state back to ACTIVE. Valid rehires require a **fresh authoritative event** and fresh permission decisions—never resurrecting old sensitive roles or credentials merely upon reactivation.

## 14. IdP, SSO, SCIM, and Authorization Policies: Exact Layer Roles

**IdP** serves as the authentication hub, managing MFA, accounts, and SSO groups/attributes. Yet IdP account state may be an **operational copy** of HR or contract truth. Never let `user.enabled=true` override `employmentStatus=TERMINATED` from an authoritative source.

**SSO** centralizes login; it neither checks employment contracts independently nor guarantees killing local app sessions or tokens after IdP edits.

**SCIM** is a provisioning/deprovisioning protocol exchanging users, groups, and attributes across supporting targets. In SCIM 2.0, `active` can deactivate users, yet each app's exact semantics must be tested. **SCIM does not prove upstream workforce data is true**, nor does HTTP 200 guarantee all rights/sessions died.

**RBAC** uses roles; **ABAC** evaluates attributes like department, project, contract type, device posture, or data classification. Both depend on upstream data quality:

| Source issue | Impact on RBAC/ABAC | Control |
|---|---|---|
| Mover's department is stale | Keeps old roles or satisfies old ABAC rules | Event updates, versioning, data TTLs, actual reconciliation |
| Wrong manager | Approvals route to unauthorized people | Authority matrix, owner checks, escalation |
| Missing contract end date | Vendor access never expires | Sponsors, contract sources, expirations, reviews |
| Correlated wrong person ID | One person gets another's permissions | Stable IDs + verified links + investigation flow |
| Role mappings edited inside app | Desired roles diverge from actual rights | Reconciliation, audits, drift control |
| Source attributes missing/untrusted | Policies risk failing open | Default deny on privileges and controlled exception paths |

Permissions can arrive simultaneously from IdP groups, nested groups, SaaS direct grants, and cloud policies. Always evaluate **effective permissions**, not solely expected HR/IdP lists.

## 15. Service Accounts, Workload Identities, and Boundaries With Human Identities

Never use an employee ID as the **authoritative existence basis** for a workload merely because that person created the service account. A production application needs its identity even after its creator departs.

Minimum workload record:

```yaml
workloadIdentity:
  workloadId: "workload:orders-export"
  lifecycleStatus: "ACTIVE"
  applicationId: "app:orders"
  environment: "production"
  businessOwnerId: "team:order-operations"
  technicalOwnerId: "team:data-platform"
  iamPrincipalId: "principal:svc-orders-export"
  purpose: "Sync orders for reporting"
  allowedResources:
    - "orders-reporting-read"
  credentialMode: "WORKLOAD_FEDERATION"
  lastReviewedAt: "2026-10-01T00:00:00Z"
  reviewDueAt: "2027-01-01T00:00:00Z"
```

This schema is illustrative, not a cloud or SCIM mandate. Authority can come from a deployment registry/CMDB backed by owner approvals. When a workload retires, revoke unnecessary roles, trust policies, credentials, and principals; when migrating environments, review old/new access.

### 15.1. Never Use Personal Tokens for Workloads

Pipelines relying on employee-created PATs become **ownerless after Mover/Leaver**. Prefer managed identities/workload identity federation and short-lived credentials where supported. For static secrets, enforce secrets managers, rotation, least privilege, and owned inventories.

### 15.2. Trust Authority Is Not Just a Repository Name

Workload federation trusts must specify issuer, audience, subject, permitted environments/repositories, and target roles. Never accept self-asserted `repoName` fields in application payloads to grant production roles; verify the issuer and enforce actual trust constraints.

## 16. Handling Asynchronous Sources, Feed Errors, and Conflicts

HR, contract, and app feeds can deliver out-of-order, duplicate, or delayed events. Ingestion needs:

- **Event IDs and deduplication:** identical `sourceEventId`s can arrive twice; handle idempotently to avoid duplicate accounts/grants.
- **Per-object versioning/sequencing:** stop stale events from overwriting newer states for the same person.
- **Effective time:** business effective timestamps differ from ingestion times; schedule Joiner/Leaver accurately.
- **Authority precedence:** lower-authority sources must never overwrite employment status or sensitive authorization inputs.
- **Validation and quarantine:** records missing IDs, conflicting, or uncorrelatable require investigation.
- **Replay and recovery:** support replaying events or rebuilding state from trusted sources without re-granting revoked access.
- **Audit trail:** record source versions, mapping decisions, actors, operation IDs, target outcomes, and exceptions.

### 16.1. Pseudocode for Synchronizing an Attribute

```text
function applyIdentityAttribute(event):
    verifyTrustedProducer(event.sourceId, event.signatureOrAuth)
    validateSchemaAndIdentityType(event)

    authority = authorityPolicy.forAttribute(
        event.identityType, event.attributeName
    )
    if not authority.allows(event.sourceId):
        audit("REJECTED_UNAUTHORIZED_SOURCE", event.metadata)
        return REJECTED

    identity = resolveStableIdentity(event.sourceRecordId)
    if identity.isAmbiguous():
        quarantineForHumanReview(event, reason="AMBIGUOUS_IDENTITY_LINK")
        return BLOCKED

    current = identity.getAttributeVersion(event.attributeName)
    if isDuplicateOrOlder(event, current):
        audit("IGNORED_DUPLICATE_OR_STALE", event.metadata)
        return UNCHANGED

    if conflictsWithAnotherAuthoritativeEvent(event, current):
        quarantineForOwnerResolution(event, current.metadata)
        return CONFLICT

    persistVersionAndProvenance(event)
    scheduleLifecycleRecalculation(identity.id, event.effectiveAt)
    return ACCEPTED
```

This is **conceptual pseudocode**, not a specific library or API. "Older" depends on source semantics: some sources emit concurrent event types where raw timestamps cannot mechanically determine precedence.

### 16.2. Never Equate "Event Received" With "Access Updated"

```text
SOURCE_EVENT_RECEIVED
  -> SOURCE_VALIDATED
  -> IDENTITY_LINK_RESOLVED
  -> LIFECYCLE_DECISION_COMPUTED
  -> PROVISIONING_REQUESTED
  -> TARGET_ACKNOWLEDGED
  -> TARGET_STATE_VERIFIED
```

An HR webhook `200 OK` proves only event ingestion. Identity linking, authorization calculation, connector execution, and target verification still follow. For revocations, unverified targets need **owned exceptions, retries, SLAs, and alerts**.

### 16.3. When Events Are Canceled or Retroactively Edited

Departures may be canceled or rescheduled, and HR may backdate edits. Reconcile current state, valid versions, effective permissions, and full change evidence. Canceling a Leaver **must never automatically restore** all previously revoked privileges; re-grants must comply with current policy.

## 17. Reconciliation: Confirming Authoritative Sources Match Effective Access

Even with clean feeds, **drift** happens due to out-of-band admin edits, connector failures, session caches, or differing application semantics.

Reconciliation workflow:

1. Read **business identity state** from active authoritative sources.
2. Compute **desired identity/account state** and entitlements from policies, owners, roles, and timestamps.
3. Read **actual state** across IdP, SaaS, cloud, databases, local accounts, and credentials.
4. Correlate via stable identity IDs to detect **missing accounts, orphan accounts, unexpected grants, stale attributes, and failed deprovisioning**.
5. Prioritize by resource, privilege, sensitivity, and JML events.
6. Remediate via governed workflows with owners and evidence.
7. Re-read targets to confirm fixes; never close findings merely on command dispatch.

Examples:

| Authoritative source | Desired state | Actual state | Finding |
|---|---|---|---|
| HR: employee is Leaver | No remaining access | SaaS account active | `ORPHAN_ACCESS` |
| HR: transferred to support | No finance export | Finance role active | `ROLE_CREEP` |
| Contract: expired | Guest entitlements removed | Direct grant persists | `RESIDUAL_EXTERNAL_ACCESS` |
| Workload registry: job retired | Service principal revoked | Cloud role active | `STALE_WORKLOAD_IDENTITY` |
| HR: active employee baseline | Account per policy | Missing app account | `MISSING_EXPECTED_ACCOUNT` |

**Never blindly auto-reconcile in one direction.** Extra rights at a target may warrant revocation, yet if a bulk HR feed error occurs, a reckless "reconcile delete everything" script can cause massive outages. Policies must validate source integrity, blast radius, risk, and rollback plans before broad changes.

## 18. SQL Queries to Detect Missing Authoritative Identity Sources

Assume illustrative tables `identities`, `identity_sources`, `identity_links`, `account_inventory`, `actual_entitlements`, `source_events`, and `identity_attributes`. Queries use **PostgreSQL-like** syntax for learning purposes, not a product schema.

### 18.1. Active Human Identities Lacking an Authoritative Source

```sql
SELECT i.identity_id, i.identity_type,
       i.lifecycle_status, i.authority_source_id
FROM identities i
LEFT JOIN identity_sources s
  ON s.source_id = i.authority_source_id
WHERE i.identity_type IN ('EMPLOYEE', 'CONTRACTOR', 'PARTNER')
  AND i.lifecycle_status = 'ACTIVE'
  AND (
    i.authority_source_id IS NULL
    OR s.source_id IS NULL
    OR s.status <> 'ACTIVE'
  );
```

Results do not prove unauthorized access—inventory or migration data may be incomplete. Yet before granting more sensitive permissions, establish the **relationship source and verifying owner**.

### 18.2. One Account Linked to Multiple Identities

```sql
SELECT target_system, target_account_id,
       COUNT(DISTINCT identity_id) AS linked_identities
FROM identity_links
WHERE link_status = 'ACTIVE'
GROUP BY target_system, target_account_id
HAVING COUNT(DISTINCT identity_id) > 1;
```

Never auto-merge or delete accounts from this result. It may indicate a shared account, correlation bug, or special delegation model; inspect link evidence and anti-sharing rules.

### 18.3. HR Shows Leaver While Target Account Remains Active

```sql
SELECT i.identity_id, a.target_system,
       a.target_account_id, a.account_status
FROM identities i
JOIN identity_links l ON l.identity_id = i.identity_id
JOIN account_inventory a
  ON a.target_system = l.target_system
 AND a.target_account_id = l.target_account_id
WHERE i.identity_type = 'EMPLOYEE'
  AND i.lifecycle_status = 'TERMINATED'
  AND i.effective_end_at <= CURRENT_TIMESTAMP
  AND a.account_status = 'ACTIVE';
```

Verify `account_inventory` freshness, source lag, and out-of-inventory sessions/tokens. Once confirmed, execute Leaver remediation immediately rather than waiting for periodic reviews.

### 18.4. Attributes Violating Authority Precedence Policy

```sql
SELECT ia.identity_id, ia.attribute_name,
       ia.source_id, p.authoritative_source_id
FROM identity_attributes ia
JOIN attribute_authority_policies p
  ON p.identity_type = ia.identity_type
 AND p.attribute_name = ia.attribute_name
WHERE ia.is_current = TRUE
  AND ia.source_id <> p.authoritative_source_id;
```

This illustrates a **single preferred source** per attribute. Real designs may allow multiple valid sources and approved overrides; policies must model those conditions rather than simple inequality checks.

### 18.5. Active Workforce With Stale Source Verification

```sql
SELECT i.identity_id, i.authority_source_id,
       i.last_source_verified_at
FROM identities i
WHERE i.lifecycle_status = 'ACTIVE'
  AND (
    i.last_source_verified_at IS NULL
    OR i.last_source_verified_at
        < CURRENT_TIMESTAMP - INTERVAL '2 days'
  );
```

Two days is an **illustrative alert threshold**, which must match risk, feed cadence, and source capability. An employee whose profile did not change for two days is not invalid; this column tracks **last successful source verification**, not last HR profile edit.

### 18.6. Effective Permissions Without Valid Identity Links

```sql
SELECT a.target_system, a.target_account_id,
       e.entitlement_id, e.risk_level
FROM actual_entitlements e
JOIN account_inventory a
  ON a.target_system = e.target_system
 AND a.target_account_id = e.target_account_id
LEFT JOIN identity_links l
  ON l.target_system = a.target_system
 AND l.target_account_id = a.target_account_id
 AND l.link_status = 'ACTIVE'
WHERE e.grant_status = 'ACTIVE'
  AND l.identity_id IS NULL;
```

This list may surface **local admins, un-onboarded workload identities, or orphan accounts**. Never bulk-delete; prioritize high privileges and sensitive data access, find owners, and revoke or register appropriately.

## 19. Auditing and Privacy: Explaining Why Every Identity Exists

Authoritative sources do more than supply inputs—they enable **basis traceability**:

```text
HR / Contract / Workload source
  -> sourceEventId + person/workload ID + effectiveAt
  -> attribute authority decision + identity correlation
  -> lifecycle event (Joiner / Mover / Leaver)
  -> access policy version + approval/owner
  -> IdP / SCIM / connector operation
  -> target response + actual state readback
  -> verified result or exception
```

Each step needs correlation IDs, timestamps, outcomes, and executing actors/workloads. Workflows can use `correlationId`, `operationId`, and `attemptId` to distinguish one authorization decision from multiple technical retries.

Because identity sources carry personal data, enforce **data minimization and purpose limitation**. Audits should capture enough metadata to prove provenance and outcomes without copying full HR files, identity documents, tokens, passwords, or needless sensitive attributes. Protect logs via access controls, integrity protections, retention rules, and appropriate audit access.

If an IdP or connector fails to emit complete events, a SIEM merely aggregates incomplete logs and **cannot infer approvers or authoritative sources by guessing**. Improve the upstream source systems and data contracts directly.

## 20. Remediation Roadmap for Lacking an Authoritative Identity Source

### Phase 1 — Inventory Sources and Risk Scope

Catalog everywhere accounts are created, permissions granted, and workforce statuses stored: HRIS, directories, IdP, SaaS apps, contracts, procurement, customer systems, cloud, databases, and workload registries. Flag accounts holding admin rights, sensitive data access, or missing person/workload links.

Do not start by forcing every app user into a new CSV. **Classify trustworthy sources per entity type** before merging, and avoid overwriting origin data.

### Phase 2 — Establish the Authority Matrix and Owners

For each identity/attribute type, define the authoritative source, exception approvers, trust tier, and effective timestamps. Include legacy systems in verification scope—never crown an old directory as authoritative merely because it holds the most accounts.

Enforce **source-scoped write controls**: HR attests employment, resource owners approve entitlements, technical teams operate accounts/connectors. Prevent downstream apps from overwriting higher-authority upstream states.

### Phase 3 — Cleanse and Correlate Identities

Adopt stable identity IDs and map accounts per system. Resolve duplicates, unowned accounts, recycled usernames/emails, and unlinked secondary identities. Route ambiguous cases to evidence-backed manual verification; **never force-merge two people** just to hit high mapping percentages.

### Phase 4 — Define Data Contracts and Lifecycle Pipelines

Standardize Joiner/Mover/Leaver event schemas, effective timestamps, source IDs, versions, API authentication, and retry rules. Implement quarantine/error states, freshness SLAs, and alerts on stalled feeds. Ensure emergency terminations can run via authorized alternate channels.

### Phase 5 — Separate Identity State, Desired Access, and Actual Access

Never log `SUCCESS` for an entire Leaver after only disabling the IdP. Integrate SCIM/APIs/connectors with apps, reconciling entitlements, local accounts, and tokens/sessions as supported. Track owned exceptions with deadlines and target readback proof.

### Phase 6 — Roll Out Incrementally by Risk

Start with sensitive data apps, admin roles, and primary workforce feeds. Measure mapping accuracy and operational impact before scaling. Build controlled rollbacks for bulk feed errors, ensuring **rollbacks never quietly restore legitimately revoked permissions**.

### Phase 7 — Operate and Govern Source Changes

Periodically review the authority matrix, owners, mappings, and trusts—especially after M&A, HRIS migrations, IdP changes, large contractor onboarding, or SaaS migrations. Test every authoritative-source change, monitor drift, and plan historical data handling.

## 21. Flawed Shortcuts That Worsen the Problem

| "Quick" fix | Why it fails | What to do instead |
|---|---|---|
| "The IdP has all users, so use IdP as HR" | Auth status ≠ employment relationship | Define authority per attribute |
| "Use email as the unique ID" | Emails change, get reused, and alias | Stable identity IDs with verified links |
| "Whichever record is newer wins" | Fresh timestamps do not confer authority | Source precedence, versions, conflict workflow |
| "HR feed broke, so give everyone baseline access" | Missing data never proves eligibility | Block sensitive grants; owned exceptions |
| "Account created = Joiner complete" | Roles may be wrong; target unverified | Reconcile accounts and entitlements post-provisioning |
| "SSO locked, Leaver done" | Local apps, sessions, API tokens stay active | Deprovision all paths and verify |
| "Service accounts need their creator's HR record" | Workloads have independent lifecycles | Workload registry with business/technical owners |
| "Delete every unmapped account" | Risks killing production jobs or forensic accounts | Classify risk, dependencies, owners, and revoke safely |
| "Dump all HR fields into audit logs" | Increases PII exposure risk | Store provenance and minimal necessary metadata |
| "Migrating to a new HRIS is enough" | Identity links and target residual access do not auto-fix | Migrate mappings, JML, reconciliation, verification |

## 22. End-to-End Testing for Authoritative Identity Sources

Select a **test** identity set covering employees, contractors, external users, secondary admins, and workloads. Tests must verify both **correct grants** and **expected denials**:

| Test case | Result to prove |
|---|---|
| Valid employee Joiner from HRIS | Unique identity ID, source event, right baseline access, target readback |
| Joiner record missing proofing evidence | No auto-granted sensitive access; awaits owned verification |
| Two people sharing a name/email alias | Never mis-merged or cross-inheriting permissions |
| Duplicate HR event | No duplicate accounts/roles; deduplication audited |
| Mover changes department | Old rights removed, new rights right, SoD checked |
| Delayed Mover arrives after Leaver | Does not re-grant access against policy |
| Leaver at exact `effectiveAt` | IdP, SaaS, local accounts, and credentials handled and reconciled |
| HR feed disconnected | Alert fires; new sensitive grants do not fail open |
| IdP department differs from HRIS | Authority rules prevent stale copy overwriting HR |
| SaaS role created outside IGA | Drift detected and assigned an owned finding |
| Contractor contract ends while partner IdP stays active | Receiving-org access revoked per contract source |
| Sponsor hits Leaver | Guest access handed over or handled per policy |
| Service account owner departs | Valid workload keeps running; personal access/secrets reviewed, owner handed over |
| Rehire with old email, previously admin | Privileges not auto-restored; fresh decision required |
| HRIS migration changes IDs | Identity mappings migrated with evidence, no cross-person errors |
| SCIM returns HTTP 200 while local role stays | Task not marked verified; exception and remediation opened |
| Unlinked account | Inventory flags orphan, prioritized by risk |
| Audit log contains tokens or sensitive HR records | Test detects and requires redaction |

Track **target-verified** completion rather than counting dispatched requests. Where targets cannot check sessions/tokens, document limits, residual risk, and compensating controls—never fabricate `VERIFIED_REVOKED`.

## 23. Acceptance Criteria and Useful Metrics

| Acceptance criterion | Evidence |
|---|---|
| Each identity class has an authoritative source and owner | Approved authority matrix with explicit scope |
| Stable IDs independent of email | Identity graph/link registry and correlation rules |
| Critical data tracks provenance and versions | Source/event IDs, `effectiveAt`, policy/version |
| Joiner freezes privileges on ambiguous sources | Verification rules, quarantine, and audits |
| Mover removes old rights, not just adds new ones | Desired/actual entitlements, SoD results |
| Leaver executes per source and effective time | HR/contract events, deprovisioning, target verification |
| External identities have valid sponsors | Contract/project records, expirations, reviews |
| Workload identities have dedicated sources and owners | Workload registry, scopes, credentials/trusts, lifecycles |
| Bad source data or feed outages alert | Freshness, backlog, conflict, and escalation dashboards |
| Target systems undergo reconciliation | Drift findings, owners, remediation, readbacks |
| Audits protect privacy and integrity | Access controls, retention, redaction, tamper logs |

Metrics should distinguish **source quality**, **lifecycle execution**, and **effective permissions**:

- **Authoritative source coverage:** % of identities by type with defined sources and owners.
- **Identity correlation confidence:** % of accounts reliably linked to right person/workload IDs; counts of orphans or ambiguous records.
- **Source freshness:** latency from authoritative event to IAM ingestion and application, by data class.
- **Conflict/quarantine rate:** records with conflicting sources, missing fields, or manual review backlogs.
- **Mover residual access:** old-role rights still active past role change.
- **Leaver effective revocation latency:** elapsed time from revocation point until target permissions cease.
- **Unmapped active privileged accounts:** active privileged accounts lacking trusted identity/owner links.
- **External identities without valid sponsors:** guests/contractors holding entitlements without valid basis.
- **Workload ownership coverage:** % of service principals with clear business/technical owners and lifecycles.
- **Reconciliation closure rate:** % of findings fixed and target-verified, not just closed tickets.

When scanning additional apps, orphan counts may rise due to **broader discovery coverage**, not necessarily worsening source quality. Report metrics alongside denominators, target scope, snapshot freshness, and risk tiers.

## 24. Self-Assessment Scenarios

**Scenario A.** HRIS lists an employee as `TERMINATED`, while the IdP remains `ENABLED`. Which system is authoritative for employment status?

**Answer:** The authorized HR source. The IdP holds a stale operational state needing remediation/reconciliation; never use `ENABLED` to override HR events.

**Scenario B.** A company uses an HRIS for employees and a vendor management system for contractors. Is this wrong because "there should be only one source of truth"?

**No.** Multiple authoritative sources can coexist by identity class or attribute. What matters is clear boundaries, precedence rules, linking IDs, and conflict resolution.

**Scenario C.** Two accounts share an email; one holds admin rights from an old project. IAM plans to auto-merge them for simplicity. What is the risk?

**Answer:** Assigning admin rights to the wrong person or reviving expired privileges. Require stable identity linkage and evidence before merging.

**Scenario D.** A contractor stays active in their partner IdP, yet their contract to access your CRM expired. Should access remain until the partner disables them?

**No.** Access in the receiving organization rests on contracts/sponsors and internal resource policies. Revoke CRM access at contract end even if the partner IdP still authenticates them elsewhere.

**Scenario E.** After Mover, HR updates the new department yet an old SaaS role remains. Is the bug in HR or IAM?

**Cannot conclude from one symptom.** Inspect the source event, mapping, connector, direct grants, and actual state. The key is detecting drift and enforcing revocation rather than blaming one layer without evidence.

**Scenario F.** A production service principal was created by a departed engineer, yet the pipeline runs validly. Should an HR record be made for it or should it be deleted immediately?

**No.** Workloads have separate sources and owners. Hand over ownership, review rights and credentials, and revoke the former employee's access without breaking valid production pipelines.

**Scenario G.** The HR feed goes down for three days. An application wants to approve all new admin requests because "nothing proves they're invalid." Is that valid?

**No.** Missing data is never grounds for granting privileges. Apply risk-based fail-safe rules, require trusted sources/approvals or monitored exceptions, and restore and monitor the feed.

**Scenario H.** SCIM sets `active=false` for a user, yet the app still accepts a personal API token. Can Leaver be considered done?

**No.** Inspect tokens/sessions and actual target permissions. SCIM user status does not inherently revoke standalone credentials.

**Scenario I.** A `TERMINATED` event arrives before a delayed `DEPARTMENT_CHANGED` event due to queue lag. How should the system respond?

**Answer:** Use versioning/effective timestamps and lifecycle rules so stale events never re-grant access. Valid rehires require a fresh authoritative event and fresh access decisions.

**Scenario J.** A company migrates to a new HRIS. Can it keep matching accounts by email and retire the old system immediately?

**Not recommended.** Perform a verified migration, map old–new IDs, reconcile people/accounts/roles, test JML events through cutover, and keep evidence; email is a supporting signal, never the sole stable primary key.

## Conclusion

**"No authoritative identity source" is a foundational IAM anti-pattern because verification, provisioning, authorization, and revocation all depend on subject and relationship facts whose authority the organization has never established.** The solution is not merely building one "master" database or enabling SSO, but defining **authoritative sources by identity type and attribute**, validating events, maintaining stable IDs, recording provenance, governing conflicts, and wiring that data into **Joiner–Mover–Leaver, IdP, SCIM, RBAC/ABAC, service accounts, and audits**. Only by also reconciling desired vs. actual state in target applications can IAM prove mis-granted or obsolete permissions were truly revoked—curbing orphan accounts and residual access.
