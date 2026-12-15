# Recertification Evidence in IAM Identity Lifecycle Management

## 1. What Is Recertification Evidence?

**Recertification evidence** (*access recertification evidence*) is an inspectable, traceable collection of records proving that **access rights were brought into review scope, routed to an authorized evaluator, received a valid decision, and were processed to the desired state**. In many systems, recertification is also called **access certification**, **periodic access review**, or **user access review**.

Sound evidence must answer: **which access**, for **which subject**, on **which resource**, **at what time**, certified by **whom and under what authority**, based on **which source data**, resulting in **KEEP, REVOKE, MODIFY, or an exception**, and **how actual permissions changed afterwards**.

Example: an employee recently transferred from Sales to Finance. The manager selects `REVOKE` for `customer:export` in the quarterly campaign. Recording `decision=REVOKE` is **decision evidence**; yet proving risk was resolved also requires evidence of **connector execution**, **SCIM Group or direct grant removal**, and **the application API no longer permitting data export** per policy. If the final piece is unverified, the conclusion must be **remediation incomplete**, even if the campaign collected all sign-offs.

In module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, recertification evidence ties directly to **Joiner–Mover–Leaver (JML)** identity management: verification, account creation, access provisioning, review on role change, and revocation on departure or relationship end. Systems can link **HRIS, IdP, SSO, SCIM, RBAC/ABAC, IAM/IGA, PAM, service accounts, and audit logs** toward reducing **residual access**.

After this lesson, readers will be able to design **end-to-end evidence chains**, separate decisions from execution, collect accurate and complete snapshots, verify reviewers and SoD, protect integrity and privacy, assemble audit-ready packages, and measure whether revocations **genuinely took effect**.

> **Principle:** the aim is not producing piles of screenshots; the aim is producing **trustworthy, properly scoped, sourced, timestamped evidence linked to decisions and sufficient to re-verify conclusions**.

## 2. Distinguishing Evidence, Logs, Reports, and Attestations

Many access review programs stumble by treating distinct concepts as interchangeable.

| Information Type | Example | Value | Limitation |
| --- | --- | --- | --- |
| **Source record** | HRIS confirms Mover or contract expiry | Proves lifecycle basis | Does not prove application updated rights |
| **Inventory/snapshot** | User/Group/role roster at `observedAt` | Proves access set at collection time | May miss direct grants or hold stale data |
| **Reviewer assignment** | Task routed to valid data owner | Proves who was asked to evaluate | Does not prove they decided |
| **Reviewer decision** | `REVOKE`, rationale, and reviewer signature/ID | Proves governance conclusion | Does not prove target revoked access |
| **Execution log** | Connector sent SCIM PATCH, received HTTP `204` | Proves action attempt and response | Does not prove all effective rights ceased |
| **Readback/observation** | Target GET Group/role shows membership absent | Proves one actual state source | May omit sessions/tokens or other grant paths |
| **Runtime authorization test** | API denies the revoked operation | Proves enforcement block at runtime | Scoped only to tested paths and instant |
| **Campaign summary** | 99% of review items decided | Useful for progress tracking | Easily hides 1% very high-risk items |
| **Screenshot** | Image of approval page or group members | Easy for humans to view | Hard to prove completeness, time, and source |
| **Audit evidence package** | Linked records + versions + integrity checks | Multi-layer traceability | Must protect data and verify sources |

**A single log is not complete evidence by itself.** It becomes part of evidence when paired with **context, originating system identity, policy, timestamps, integrity, and linkage to control objectives**.

For example, `request succeeded` is not enough to prove `finance-admin` was removed; we need to know which request, which actor/target, which version, and whether access could still arrive from another source.

## 3. Control Objectives That Must Be Proven

Before picking data fields, define the **control objective**. Do not gather arbitrary fields “just in case auditors ask” and try to justify them later.

| Objective | Audit Question | Core Evidence |
| --- | --- | --- |
| **Completeness** | Were all in-scope accounts/entitlements included in the review? | Scope, source inventory, direct-grant discovery, reconciliation results |
| **Accuracy** | Are identities, roles, scopes, and owner metadata right? | Identity correlation, versions/snapshots, target IDs |
| **Authorization** | Did the decision maker hold authority at decision time? | Reviewer assignment, authority source, SoD, and delegation |
| **Timeliness** | Did review and remediation meet deadlines/SLAs? | Effective dates, due dates, timestamps, exceptions |
| **Least privilege** | Is retained access aligned with duties and minimal level? | Role catalog, scope, business justification, risk assessment |
| **SoD compliance** | Are there policy-violating conflicts or self-reviews? | SoD findings, reviewer independence, exception approvals |
| **Execution** | Were REVOKE/MODIFY decisions carried out? | Operation IDs, connector responses, readback |
| **Effective access** | Is access at the app/PEP still active or blocked? | Runtime checks and effective access across grant paths |
| **Traceability** | Can we trace from source event to final outcome? | Stable IDs, correlation IDs, policy/source versions |
| **Integrity/privacy** | Was evidence protected from tampering, loss, or leaks? | Access controls, checksums/signatures, retention/audits |

A dataset may satisfy **completeness of IdP group rosters** while failing **completeness of application privileges** if SaaS roles are granted directly. State precisely **the exact scope each piece of evidence supports**.

**Timeliness** also has no single default number across all organizations. Standard read rights follow different cadences than cloud admin, finance, or Leaver accounts; deadlines/SLAs must derive from internal policy and actual compliance obligations.

## 4. End-to-End Evidence Chain: Source → Decision → Enforcement

Trustworthy access recertification consists of multiple data layers; each must carry **timestamps, sources, identity/resource IDs, and correlation IDs**.

```mermaid
flowchart TD
    S["HRIS / Contract / Service registry\nJML events and states"] --> I["Identity registry\nIdentity ↔ Target account"]
    I --> V["Inventory + snapshot\nRoles, groups, direct grants"]
    O["Role / App / Data owners"] --> V
    V --> R["Reviewer routing\nAuthority + SoD + delegation"]
    R --> D["Review decision\nKEEP / REVOKE / MODIFY / ESCALATE"]
    D --> P["Remediation plan + operation ledger"]
    P --> X["IdP / SCIM / PAM / SaaS / Cloud"]
    X --> B["Readback + effective access"]
    B --> A["Evidence package + audit"]
    S --> A
    V --> A
    R --> A
    D --> A
    P --> A
    A --> C{"Control objective met?"}
    C -->|Yes| Z["VERIFIED / CERTIFIED"]
    C -->|No| E["PARTIAL / EVIDENCE_GAP / ESCALATION"]
    E --> P
```

**Distinguish two meanings of “Certified”:** some tools use `CERTIFIED` to mean *the reviewer confirmed retention*, whereas governance programs may use `VERIFIED` for *confirmed revocation*. Organizations must define distinct enums and reports rather than hiding decision and remediation under one shared state.

### Three Links That Must Never Break

1. **Identity linkage:** canonical `identityId` → target `accountId` → actual `User/Group/role`.
2. **Authority linkage:** `reviewItemId` → assigned reviewer → authority source → decision/exception.
3. **Execution linkage:** `REVOKE/MODIFY` decision → job/connector → target resource → readback/runtime outcome.

Without these keys tying screenshots together, it is hard to prove a “removed” screenshot actually corresponds to the **exact account from the decision**.

## 5. Recertification Scope and Completeness Evidence

Before reviewing, explicitly state **what is covered**: applications, tenants, roles, groups, account types, privileged access, sensitive resources, geographies/legal entities, timeframes, and exceptions.

A **scope manifest** may contain:

- `campaignId`, `scopeVersion`, `policyVersion`, scope approver, and effective date.
- List of `targetSystemIds` and collected tenants/subscriptions/projects.
- Included `identityTypes`: employee, contractor, guest, privileged account, service/workload.
- Entitlement categories: RBAC roles, group memberships, direct grants, cloud IAM, PAM eligibility/activations, local accounts.
- **Justified exclusions** such as machine accounts outside that system's boundary, rather than vague “other” exclusions.
- Resource/data classifications and SoD constraints in scope.
- Snapshot cutoff, review SLA, and post-decision revocation SLA.
- Data-source owners, connector versions, and source health status.

### Completeness Is More Than Row Counts

Suppose IAM finds 4,000 group memberships, while the app holds 160 direct grants. If the campaign collects only groups, `4,000/4,000 = 100%` **does not prove entitlement completeness**. Compare against **effective privileges or all identified grant sources**, explicitly documenting unobservable systems if any exist.

| Data to Reconcile | Useful Evidence | Interpretation |
| --- | --- | --- |
| Identity registry vs. target accounts | Account discovery + stable identity mapping | Were orphan/duplicate accounts brought into scope? |
| IdP groups vs. SaaS role assignments | Group sync output + API inventory | Are there direct roles bypassing IdP? |
| HRIS Leavers vs. active accounts | Leaver roster at cutoff + IdP/SaaS states | Do departed staff still hold access? |
| PAM registry vs. cloud admin roles | PAM eligible/active + cloud IAM inventory | Were direct admins outside PAM detected? |
| Role catalog vs. effective entitlements | Role mapping version and observed target | Are retired roles still holding members/rights? |

A **reconciliation report** explaining material discrepancies is usually far more valuable than exporting massive CSVs without knowing which sources were missed.

## 6. Snapshot Evidence: Timely Capture and Source Proof

A **snapshot** is a logical capture of access state at a point in time or collection window. It is the starting point for review, not a guarantee that permissions stay frozen throughout the campaign.

A snapshot may need:

| Field | Purpose |
| --- | --- |
| `snapshotId`, `campaignId` | Binds data to the exact collection run |
| `sourceSystemId`, `tenantId` | Proves read scope |
| `collectionStartedAt`, `collectedAt` | Records actual extraction window |
| `sourceRevision` or cursor | Compares versions/deltas where supported |
| `connectorVersion`, `queryParameters` | Allows re-verifying extraction logic |
| `identityId`, `providerAccountId` | Correlates person and account |
| `entitlementId`, `scope`, `grantSource` | Identifies exact access and provenance |
| `totalDiscovered`, `totalIncluded`, `excludedCount` | Checks population completeness |
| `collectionStatus`, `limitations` | Flags failed or partial sources |
| `artifactHash`, `storageRef` | Verifies snapshot artifact integrity |

**Never assume multi-page snapshots are strictly consistent.** When paginated APIs read data changing mid-extraction, items can drop or duplicate. Use snapshot isolation/cursors if supported, or post-collection reconciliation; otherwise record time skew and limitations.

### Date-Drift Example

- `2026-11-01`: snapshot sees User A in `sales-exporters`.
- `2026-11-05`: HRIS emits Mover to Finance and IAM revokes access.
- `2026-11-23`: reviewer opens the item from the stale snapshot.

The reviewer can confirm **access is already revoked** via readback rather than clicking KEEP just because the snapshot showed it. If current need must be re-assessed, refresh business context and effective access.

## 7. Identity Evidence: Right Subject, Right Account

A review decision is useful only if it targets the right entity. **Email, `displayName`, username, or DN can change or be reused**, so never rely on them as sole identifying keys.

Strong **identity binding** connects:

```text
Canonical identityId: id-518
  ├─ HR person key: hr-person-8201
  ├─ IdP subject: (issuer=https://idp.example.test, sub=u-518)
  ├─ SaaS SCIM User.id: sp-user-518
  ├─ SaaS externalId: id-518-from-connector
  ├─ Privileged account ID: adm-518
  └─ CRM local account ID: crm-account-991
```

Values are **illustrative**. In SCIM, `externalId` is typically client-supplied for correlation, while SCIM resource `id` is service-provider-managed. **Do not assume every target shares the same identity ID** or global uniqueness.

### Cases Requiring Special Linkage Evidence

- User changes name, email, or username.
- One person holds a standard account and a privileged account.
- Contractor converts to employee or is rehired.
- Guest from an external IdP holds a local account at the host org.
- Service account changes owner or service name.
- Two accounts share an email in different tenants or employment eras.

If mapping is **unclear or conflicting**, do not pick the first account and report PASS. Route to `IDENTITY_CORRELATION_UNRESOLVED` and investigate before deciding/revoking.

## 8. Effective Access Evidence: Roles, Groups, and Direct Grants

**Effective access** is what can actually be used after accounting for roles, nested groups, direct grants, resource-based policies, ABAC conditions, deny rules, PAM sessions, and other paths.

A record `User A ∈ Group B` is insufficient to prove what A can do, or that removing Group B eliminates that capability.

Example:

```text
Observed assignment at campaign snapshot:
  User: id-518
  IdP group: finance-readers
  SaaS role: REPORT_VIEWER
  Nested group: legacy-finance -> EXPORTER
  Direct SaaS entitlement: payment-approve
  PAM eligibility: PROD_SUPPORT_ADMIN

Desired state after Mover:
  REPORT_VIEWER scoped to legalEntity=VN

Review findings:
  legacy-finance -> EXPORTER = excess
  payment-approve = SoD conflict
  PROD_SUPPORT_ADMIN = no longer job-related
```

### Proving Provenance

Each entitlement should carry **grant source**, such as `IGA_ROLE_MAPPING`, `IDP_GROUP_SYNC`, `DIRECT_ADMIN`, `PAM_ELIGIBILITY`, `CLOUD_POLICY`, or `LOCAL_ACCOUNT`.

When a reviewer selects `REVOKE`, the connector must know the **true grant source**. Removing a group misses a direct grant; removing a direct grant could accidentally strip access justified by another policy if mappings are poorly designed.

### Evidence from ABAC/PBAC

A `report-reader` role may permit only `VN` legal-entity data if ABAC checks `resource.legalEntity=VN`. Evidence must record **scope and policy version**, not just role name. For conditional authorization, a **policy evaluation trace or outcome check** on representative resources may be needed within permitted bounds.

**Do not expose raw sensitive policies verbatim** to every reviewer; provide enough explanation to decide while storing full details in a controlled evidence store.

## 9. Reviewer Assignment and Approval Authority Evidence

Clicking `KEEP` does not prove a valid decision if the person **lacked review authority**.

Reviewer assignment records should store:

- `assignmentId`, `reviewItemId`, `campaignId`, review stage.
- Initially assigned reviewer and actual deciding reviewer.
- Authority type: manager, role owner, data owner, app owner, sponsor, service owner, Security/SoD authority.
- `authoritySource`: HRIS, role catalog, app catalog, contract registry, or delegation registry.
- `authorityScope`: tenant, app, resource class, role, or legal entity.
- `assignmentPolicyVersion`, data source, and effective timestamp.
- Checks for **ACTIVE**, reporting relationship, independence, and conflicts.
- Delegation chain, delegation approver, expiry, and scope if applicable.
- Timestamps for assignment, reassignment, expiry, escalation, and task history.

### Authority at Two Points in Time

**At task assignment:** an authorized reviewer is picked from trusted data.

**At decision signing:** re-verify that the reviewer **still holds authority** in that scope. Mid-campaign, a reviewer might become Leaver or change teams; decisions submitted via old email links must not be accepted merely because the prior assignment was once valid.

**Never use a shared reviewer account** to close hundreds of items without attributing the actor. A reviewer group may receive the task, yet the **effective reviewer identity** must still be recorded when someone actually decides.

## 10. Decision Evidence: KEEP, REVOKE, MODIFY, ESCALATE

Decisions need exact **subject/object, outcome, rationale, and scope**, separate from execution state.

| Decision | Evidence Meaning | Next Step |
| --- | --- | --- |
| **KEEP/CERTIFY** | Authorized reviewer confirms existing access remains needed and appropriate | Record rationale, scope, term; create nothing new |
| **REVOKE** | Access no longer needed or allowed | Orchestrate revocation and target verification |
| **MODIFY** | Access needed yet current role/scope/TTL is too broad or wrong | Generate change plan per policy |
| **ESCALATE** | Insufficient authority or risk/conflict present | Route to authorized reviewer/control owner |
| **NEEDS_INFO** | Insufficient data to conclude | Supplement evidence, do not certify |
| **EXCEPTION** | Conditional risk/exception acceptance per policy | Owner, compensating controls, expiry, re-approval |
| **NO_DECISION/OVERDUE** | No valid decision yet | Remind/escalate; never default to KEEP |

### Decision Rationale Must Have Substance

A `KEEP` for general report reading might need only a reason code and matching business role. Yet a `KEEP` for `production-admin` or `payment-release` typically requires **job-linked justification, scope, term, owner, and supplemental controls**.

Good evidence states:

- Which **job duties** the reviewer confirms the user performs.
- Which entitlement/role satisfies them and **within what scope**.
- Whether SoD conflicts or independent approvals apply.
- Whether lesser access/JIT can replace standing access.
- Which policy governs the decision and when it must be reviewed next.

**Never let `KEEP` generate a grant when access does not currently exist.** Access recertification certifies existing access; new grants belong in access request/approval/provisioning workflows.

## 11. Multi-Stage Decision and Conflict-Resolution Evidence

For high-risk access, campaigns may require **manager confirming business need**, **data owner confirming scope**, and **Security/PAM owner confirming privilege/SoD**.

Example:

```text
Review item: id-518 -> payment:approve -> tenant-vn

Stage 1 (Manager): KEEP — duty still needed
Stage 2 (Finance control owner): MODIFY — VN legal entity only
Stage 3 (SoD reviewer): ESCALATE — conflicts with payment:create

Final item status:
  PENDING_CONFLICT_RESOLUTION
  Not "KEEP by latest reviewer"
```

If policy mandates all three stages, **missing one stage cannot count as quorum met**. Where policy allows quorums, evidence must document the exact rule, count, required reviewer types, independence, and **Deny/REVOKE** handling.

Never let “majority KEEP” override a mandatory data-owner decision or SoD block. Exceptions must pass through an **authorized policy tier**, recording rationale, term, and compensating controls.

### Validity When Reviewers Change

When a manager Movers or a role owner hands over stewardship, preserve earlier valid decision history and explicitly log reassignment/re-review. **Never rewrite audit history** to make the new owner appear to have signed old decisions. If an initial decision was invalid for lack of authority, mark it `INVALIDATED` with cause and run a fresh review.

## 12. SoD and Self-Review: Evidence of Independent Control

**Segregation of Duties (SoD)** prevents one subject from controlling too many sensitive steps or self-approving their own privileges.

SoD evidence should include:

| Component | What to Prove |
| --- | --- |
| Rule ID/version | Which rule is in effect? |
| Entitlement graph | Which rights conflict, including inherited/direct grants? |
| Actors | Do requester, beneficiary, approver, reviewer, and executor share an identity? |
| Evaluation timestamp | Checked both at task assignment and decision sign-off? |
| SoD outcome | PASS, CONFLICT, EXCEPTION, or UNVERIFIED? |
| Exception authority | Who may accept and within what scope? |
| Compensating controls | Dual control, transaction monitoring, independent review... |
| Expiration/remediation | Exception deadline and removal state of conflicting access |

**Do not compare account names alone.** Someone might hold `user-518` and `adm-518`; if the reviewer on the second account certifies privileges of the same identity, that can still be **self-review**.

### Static, Dynamic, and Transaction-Level SoD

- **Static SoD:** prohibits holding two conflicting roles concurrently.
- **Dynamic SoD:** allows holding roles yet forbids activating both in the same session/context.
- **Transaction-level SoD:** creator and approver must differ **on the exact transaction**.

Campaign role-assignment evidence **cannot substitute for** per-transaction control evidence where financial policy demands it. Distinguish controls proven by recertification from controls enforced by business apps.

## 13. Exceptions and Risk-Acceptance Decisions

A valid exception is **not a loophole to skip reviews**, but an explicit decision to temporarily keep out-of-policy access under approved conditions.

For example, an engineer needs 48 more hours of production access for post-Mover handover. Exception records need:

1. **Exception ID**, subject, resource, entitlement, and exact scope.
2. **Business rationale**, risk description, and narrower options evaluated.
3. **Authorized approver**, independent when policy requires.
4. **Start/end dates**, access bounds, or JIT session.
5. **Compensating controls**: strong MFA, session recording, dual control, alerts, post-use audit.
6. **Linked JML event** and associated review decision.
7. **Expiry/revoke plan**, owner, and execution state.
8. **Exception-closure evidence**: role/credential revoked, runtime access denied.

**Never turn `EXCEPTION` into permanent `KEEP`.** At expiry, remind, re-check conditions, or auto-revoke per policy and verify. An exception list lacking owners and expiries signals weak control.

## 14. Proving Remediation: From Decision to Target

This is the piece most frequently missing in access recertification evidence. **Decision `REVOKE`** is the starting point, not the finish line.

A remediation ledger should capture:

| Field | Contents |
| --- | --- |
| `remediationId`, `reviewItemId` | Correlates decision to action |
| `targetSystem`, `tenantId`, `providerId` | Targets exact destination resource |
| `action` | Remove Group, disable User, revoke direct role, terminate session... |
| `grantSource` | Granting source to avoid removing the wrong path |
| `policy/sourceVersion` | Prevents acting on stale snapshots |
| `operationId`, `attemptId` | Retry/idempotency and failure investigation |
| `requestedAt`, `completedAt` | Measures execution SLA |
| `transportResult` | HTTP code/error/timeout, not final state |
| `observedAt`, `observedState` | Readback from target or trusted source |
| `verificationMethod` | GET, effective-access query, API test, or PAM check |
| `finalOutcome` | VERIFIED/PARTIAL/UNKNOWN/BLOCKED |

### States That Must Not Be Mixed

```text
Reviewer decision: REVOKE
Provisioning action: SCIM PATCH sent
HTTP result: 204 No Content
Group readback: membership absent
Application direct grant: still active
Runtime authorization: export allowed

Conclusion:
  Review decision recorded = YES
  SCIM Group removal = VERIFIED
  Effective access fully revoked = NO
  Remediation state = PARTIAL
```

**Do not treat HTTP 2xx as absolute proof.** Providers may sync asynchronously; a `204` response may not reflect permissions across the whole application. Track **desired vs. observed** and all remaining grant paths.

## 15. Readback and Runtime Authorization Evidence

**Readback** queries post-change state at the target system, typically via APIs or official inventories. **Runtime verification** checks actual allow/deny behavior when safe, authorized testing is possible.

| Scope | Example Check | Evidence Produced |
| --- | --- | --- |
| SCIM User | `GET /Users/{id}`, check `active` | User status per provider |
| SCIM Group | `GET /Groups/{id}`, check `members` | Target membership at timestamp |
| SaaS direct role | Entitlement/role assignment API | Direct grant present or absent |
| IdP/Directory | Account disabled, groups, related sessions | Partial identity/account state |
| Cloud IAM | Resource policy/role bindings | Control-plane entitlements |
| PAM/PIM | Eligible/active roles, privileged sessions | Whether privilege can still activate |
| Resource API | Actor attempts revoked action in allowed test | Permit/Deny at enforcement point |
| DB/data layer | Row/column/tenant scope enforced on query | Data path properly constrained |

A `GET` hitting a replica may **lag updates**; understand consistency models and reconciliation windows. If data is incomplete by deadline, log `UNVERIFIED` or `PARTIAL` with an owner—never fabricate `verifiedAt`.

### Runtime Tests Must Have Boundaries

Never use production user accounts or real customer data to try destructive actions merely to gather evidence. Use **authorized test identities**, safe read-only operations, mock/staging, or administrative effective-access queries. Record **method and scope**; denying one endpoint does not prove every endpoint is locked.

## 16. IdP, SSO, SCIM, and Sessions: Non-Interchangeable Evidence

**IdP/SSO** handles authentication, **SCIM** manages User/Group lifecycle, and the **target application** governs entitlements/runtime authorization. They relate yet are not synonymous.

```mermaid
sequenceDiagram
    autonumber
    participant H as HRIS/Contract
    participant G as IAM/IGA Review
    participant I as IdP/SSO
    participant C as SCIM Connector
    participant A as SaaS / API
    H->>G: JML event, version, and effectiveAt
    G->>G: Snapshot, reviewer, and decision
    G->>I: Update account/group if in scope
    G->>C: Revoke/modify User/Group
    C->>A: SCIM PATCH/PUT/DELETE if supported
    A-->>C: HTTP response
    C-->>G: Execution evidence
    G->>A: Readback entitlement and check runtime
    A-->>G: Observed state/effective access
    G->>G: Close evidence or open PARTIAL
```

### What Can SCIM Prove?

If supported by the service provider, SCIM confirms **User `active`**, group membership, resource IDs, and SCIM-managed attributes. However, **there is no universal SCIM API proving every local admin role, direct grant, OAuth token, or SSO session is gone**.

Example removing a User from a Group via SCIM PATCH (illustrative; verify provider supports PATCH/valuePath):

```http
PATCH /scim/v2/Groups/sp-group-sales HTTP/1.1
Authorization: Bearer <CONNECTOR_TOKEN_REDACTED>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "remove", "path": "members[value eq \"sp-user-518\"]"}
  ]
}
```

The evidence package should retain **request ID, target IDs, sanitized payload/reference, response, and readback**. If a direct grant remains, SCIM membership removal may PASS while **recertification remediation** stays FAIL/PARTIAL.

### Residual Sessions and Tokens

A JWT access token can remain valid until `exp` if the resource server checks only its signature without re-evaluating state. Thus Leaver or high-privilege revocation may need **session termination, refresh-token revocation, token introspection/short TTL, or runtime permission checks**, depending on platform capabilities. Evidence must specify **which paths were addressed**, never promising “one logout clears every token.”

## 17. JML: Evidence Needed for Joiner, Mover, Leaver

Recertification is a **periodic or event-driven** control; it does not replace the JML lifecycle. Each stage imposes distinct evidence requirements.

| Stage | Business Basis | Access Evidence to Inspect | What Must Not Be Missed |
| --- | --- | --- | --- |
| **Joiner** | HRIS/sponsor confirms start | Birthright and approved access matching effective date | Premature account/role creation outside policy |
| **Mover** | Job, unit, project, entity change | `toKeep`, `toGrant`, `toRevoke`, SoD, and readback | Old residual rights, direct grants, stale tokens |
| **Leaver** | Departure/contract end, `effectiveAt` | Disabled accounts, revoked groups/roles/credentials, runtime deny | Closing review without blocking access |
| **Rehire** | New relationship confirmed | Identity linkage, lifecycle generation, new role policy | Re-granting full historical access |
| **Guest expiry** | Contract/sponsor ended | Local guest, resource access, host-org privileges | Home IdP still able to authenticate |
| **Service offboarding** | Workload retired or owner changed | Trusts, cloud roles, tokens/secrets, dependencies | Orphaned service account still holding admin |

### Mover: Proving Privilege Creep Was Avoided

For Movers, evidence can show **before/after** under the same identity ID:

```text
Before:
  SALES_ANALYST
  CRM_EXPORT (direct)
  EMPLOYEE_BASIC

Desired after HRIS Mover:
  FINANCE_REPORT_READER
  EMPLOYEE_BASIC

Observed after remediation:
  FINANCE_REPORT_READER = present
  EMPLOYEE_BASIC = present
  SALES_ANALYST = absent
  CRM_EXPORT = absent

Reviewer decision:
  Revoke Sales grants, Keep EMPLOYEE_BASIC, Grant Finance via separate approval

Evidence:
  HRIS version, policy version, request IDs, target readbacks,
  runtime verification and source/observation timestamps
```

A report saying only “Finance role added” does not prove **old Sales roles were removed**. Mover requires evidence for both granting and revoking sides.

### Leaver: Do Not Wait for Campaign Completion

When HRIS confirms Leaver, **never wait for a manager to click REVOKE in a campaign** to deprovision the account. Execute per JML and SLA; the campaign should record the event, access state, and revocation evidence while **invalidating old KEEP decisions** that no longer apply.

## 18. Service Accounts, Workload Identities, and Guests: Specific Evidence

**Non-human identities** have owners and lifecycles distinct from human employees. You cannot rely on the `managerId` of whoever created the service account as full evidence that a workload still needs access.

### Evidence for Services/Workloads

- `serviceId`, workload identity ID, environment, namespace, issuer, and current owner.
- Service registry confirming the workload is **still in use vs. retired**.
- Roles/permissions/API scopes required for actual functionality.
- Federation trust policy: issuer, audience, subject, repo, branch, environment where relevant.
- Credential/certificate/secret lifecycle and rotation/revocation dates.
- **Service owner** decision on business need and **platform/data owner** decision on scope.
- SoD/privileged risk and whether managed identities/JIT tokens can be used.
- Evidence of removing roles/trusts/credentials upon workload offboarding, not just a closed ticket.

**Leaver of an employee owning a service account is not automatically Leaver of the workload.** Normally transfer ownership and review permissions/credentials. Conversely, a retired workload retaining admin access is an **orphaned privileged identity** risk.

### Evidence for Guests/B2B

Guests may authenticate via a partner's home IdP. The **resource-owning organization** needs evidence from the **internal sponsor/contract owner**, active contract, target accounts/entitlements, and revocation upon expiry. A KEEP decision from a partner's home IdP does not override the host data owner's authority.

## 19. Privileged Access, PAM, and Break-Glass: Supplemental Evidence

For privileged access, confirming a role name or group membership alone is usually insufficient.

| Evidence Type | Contents |
| --- | --- |
| **Privileged role catalog** | Permissions, scope, owner, risk tier, role version, blast radius |
| **Eligibility** | Who is eligible to request/activate the role, from when to when |
| **Activation** | Who activated, what request, approval/step-up/MFA, TTL |
| **Standing assignment** | Continuous high privilege and why required |
| **Session** | PAM session ID, start/end timestamps, scope, audit |
| **Direct grants** | Cloud/SaaS roles outside PAM/IdP, provenance |
| **SoD review** | Do role-grant or audit/security-policy changes conflict? |
| **Termination** | Removal of eligible/active assignments, termination of sessions/tokens if needed |
| **Break-glass** | Owner, credential custody, readiness tests, emergency usage, and post-audit |

**Unused break-glass over months does not automatically warrant deletion.** It serves emergency recovery; evidence must show ownership, credential custody, scope, usage alerting, readiness tests, and post-use review. Reviewing based solely on **last login** leads to bad decisions.

### JIT vs. Standing Privilege

An engineer may be eligible for `PROD_DEPLOY_OPERATOR` for a month yet activate it for 30 minutes per ticket. Evidence should record **eligible assignment** and **active sessions** separately. Seeing only “role eligible” in a campaign does not mean the person holds **active admin access** continuously; conversely, if an active session outlives eligibility revocation, remediate the residual session.

## 20. Designing an Evidence Bundle

An **evidence bundle** is a structured set of records and references sufficient to re-verify an item without trusting a single UI screen.

Hypothetical **business JSON example**, not a SCIM/IGA standard or vendor requirement:

```json
{
  "evidenceBundleId": "evb-2026q4-8041",
  "campaignId": "access-recert-2026q4",
  "reviewItemId": "item-8041",
  "controlObjective": "RECERTIFY_AND_VERIFY_EXCESS_ACCESS",
  "subject": {
    "identityId": "id-518",
    "identityType": "EMPLOYEE",
    "lifecycleState": "MOVER",
    "sourceEventId": "hr-mover-104",
    "sourceVersion": 42
  },
  "target": {
    "systemId": "finance-saas",
    "tenantId": "tenant-vn",
    "accountId": "sp-user-518",
    "entitlementId": "PAYMENT_APPROVER",
    "grantSource": "DIRECT"
  },
  "snapshot": {
    "snapshotId": "snapshot-77",
    "observedAt": "2026-11-23T01:00:00Z",
    "storageRef": "evidence://snapshots/snapshot-77",
    "collectionStatus": "COMPLETE"
  },
  "reviewer": {
    "assignmentId": "assignment-8041",
    "identityId": "id-control-owner-44",
    "authoritySource": "finance-controls-catalog",
    "authorityPolicyVersion": "review-routing-v8",
    "independenceCheck": "PASS"
  },
  "decision": {
    "value": "REVOKE",
    "reasonCode": "SOD_CONFLICT",
    "decidedAt": "2026-11-23T02:15:00Z",
    "policyVersion": "access-governance-v12"
  },
  "remediation": {
    "operationId": "revoke-891",
    "targetProviderId": "sp-user-518",
    "executionState": "SUCCEEDED",
    "readbackState": "ABSENT",
    "readbackAt": "2026-11-23T02:17:30Z",
    "runtimeCheck": "DENIED",
    "runtimeCheckedAt": "2026-11-23T02:18:00Z",
    "verificationState": "VERIFIED"
  },
  "integrity": {
    "canonicalization": "documented-v1",
    "hashAlgorithm": "SHA-256",
    "artifactDigest": "REFERENCE_DIGEST_COMPUTED_AT_EXPORT"
  },
  "evidenceStatus": "COMPLETE"
}
```

`evidence://` URIs are **illustrative references**, not reachable URLs. `artifactDigest` here is a **placeholder**; real systems must **compute digests from canonicalized bytes** and never record placeholders as valid evidence.

### Why Not Embed All Raw Data?

Bundles should hold **verifiable metadata and references** to permission-controlled detail records. Never embed tokens, customer records, full HR directories, or sensitive payloads in every record. When an auditor opens an artifact, check read authorization and log access.

## 21. Event Timelines and Causal Chains

When a reviewer asks “I asked to remove access yet still see it in the app,” the **timeline** must reveal actual event ordering, not just final ticket status.

Example:

```text
2026-11-23T01:00:00Z  SNAPSHOT_CAPTURED (id-518 / PAYMENT_APPROVER)
2026-11-23T01:05:00Z  REVIEW_ASSIGNED (data/control owner)
2026-11-23T02:15:00Z  DECISION_REVOKE (policy v12)
2026-11-23T02:15:05Z  REMEDIATION_QUEUED (revoke-891)
2026-11-23T02:16:00Z  TARGET_DELETE_ROLE_REQUEST_SENT
2026-11-23T02:16:01Z  TARGET_RESPONSE_TIMEOUT (outcome UNKNOWN)
2026-11-23T02:17:30Z  TARGET_READBACK (direct grant ABSENT)
2026-11-23T02:18:00Z  API_RUNTIME_TEST (payment approve DENIED)
2026-11-23T02:18:05Z  REMEDIATION_VERIFIED
```

**A timeout does not prove the request failed.** The target may have removed the role before the response dropped. Readback and current state reveal true outcomes; blind retries can error or disturb other entitlements.

### Time and Ordering

System clocks may drift; synchronize time operationally and log timestamp sources. Business ordering of HRIS events should also rely on **source version, event sequence, or lifecycle generation** rather than comparing wall-clock times alone.

With message queues delivering **at-least-once**, evidence should store event IDs, versions, idempotency keys, and consumer states so replayed grant/revoke messages are not double-counted.

## 22. Automated Evidence Collection and Provenance

Evidence should be generated **close to where events occur**, with stable identifiers and protection rules upfront, rather than taking manual screenshots at quarter-end.

A viable pipeline:

1. **Inventory collector** reads Users/Groups/roles/direct grants via authorized APIs, saving snapshot IDs and sources.
2. **Identity correlation** binds provider IDs to the identity registry, flagging ambiguities.
3. **Policy/owner snapshot** captures role catalog versions, manager/sponsor/data owners, and SoD policies.
4. **Reviewer engine** creates assignments with policy, authority, source/effective times, and delegation trails.
5. **Decision service** stores decisions with authenticated actor, rationale, and concurrency version.
6. **Remediation orchestrator** records the operation ledger, execution outcomes, and retry/partial states.
7. **Target observer** (independent or properly privilege-separated) reads back entitlements/runtime where feasible.
8. **Evidence assembler** joins by IDs, checks completeness and integrity, and assigns status.
9. **Secure archive** stores bundles and artifacts under retention, read permissions, and access logs.
10. **Continuous reconciliation** detects privileges reappearing after being marked verified.

### Who Generates Evidence?

**A system self-reporting “I succeeded” is insufficient for every control.** High-risk access may require observation from **trusted targets or an independent checker**. Yet do not demand “absolute independence” where infrastructure cannot support it; transparently state **evidence source, confidence level, and limitations**.

### Notifications Are Not Core Evidence

“Review complete” emails help operations, yet can fire early or show cached data. Keep **source decision records and observed state** rather than treating emails or inbox screenshots as primary evidence.

## 23. Integrity Verification and Traceability

Electronic evidence can be altered post-export or swapped with different artifacts. Design **integrity controls**.

| Mechanism | What It Can Prove | What It Cannot Prove Alone |
| --- | --- | --- |
| **SHA-256 digest** | Bytes match a trusted digest without alteration | Whether source data was truthful |
| **Digital signature** | A key holder signed exact data, given verified key/trust chain | Whether reviewer held authority under bad policy |
| **Append-only/immutable storage** | Prevents modifying or deleting artifacts post-write | Whether artifacts are complete and scoped right |
| **Protected audit logs** | Who accessed/changed what and when in the system | Does not replace checking actual permissions |
| **Time sync/timestamp source** | Reduces ambiguity in event order | Does not make cross-system events atomic |
| **Stable IDs and correlation** | Links records across items/targets/effectivity | Does not eliminate bad identity mappings |
| **Versioned policies** | Re-evaluates rules active at review time | Does not prove target enforced changes |

### Avoid “Hashed Means True Evidence”

Hashing verifies only **byte integrity** against a protected digest. If a collector missed direct grants from the start, an incomplete file still carries a valid hash. Thus **integrity ≠ completeness ≠ correctness**; control all three separately.

### Canonicalization and Signatures

When signing JSON, define a **canonical byte representation** or sign fixed raw artifacts; altering field order, line endings, or encoding changes hashes even for identical semantic data. When storing/exporting, record algorithm, key ID/certificate reference, canonicalization version, and verification result—**never include private keys in bundles**.

## 24. Privacy, Security, and Evidence Retention

Recertification evidence can expose **employee identities, privileged access maps, job data, partner contracts, admin groups, and pathways to sensitive information**. Govern evidence as a security asset.

**Principles:**

- **Data minimization:** collect only attributes serving the control objective; do not copy entire HR profiles or personal files.
- **Least privilege:** reviewers see assigned items; auditors see granted scope; evidence admins do not automatically gain read access to business resources.
- **Separation of duties:** access granters must not have arbitrary rights to delete/alter logs proving what they granted.
- **Redaction:** never store raw passwords, bearer/access tokens, cookies, private keys, secrets, or reset links.
- **Encryption:** protect in transit and at rest per environment requirements, with independent key management where appropriate.
- **Retention:** retain per policy, legal obligations, and data classification rather than inventing one universal year count.
- **Legal hold:** prevent deletion of artifacts under valid hold orders.
- **Access logging:** track who viewed/exported/downloaded evidence bundles, when, and in what scope.
- **Deletion/archival:** at retention end, dispose per policy and legal requirements rather than hasty deletion to save disk.

### Usable Evidence Without Exposing PII

Instead of storing ID document scans or detailed employment history, store `identityProofingRef`, verification status, issuing authority, and relevant timestamps. For app access, store `identityId`, `targetAccountId`, and entitlement IDs; open detailed personal data only under elevated authorization when genuinely needed.

**Never turn evidence exports into a “shadow identity database”** lacking its own lifecycle, access control, and retention.

## 25. Internal Audits and Audit Package Exports

When auditors ask “prove admin access was reviewed and revocation decisions completed,” the response package must be **consistent and verifiable**, not loose screenshots.

A package may include:

1. **Control description:** review objective, policy, systems/subjects, and risk tiers.
2. **Population/scope evidence:** in-scope inventory and source completeness report.
3. **Campaign settings:** review period, snapshot cutoff, reviewer routing, deadlines, campaign state.
4. **Sampled review items:** beneficiary, entitlement, source, reviewer authority, decision, rationale.
5. **SoD/exception log:** conflicts, approvers, compensating controls, expiries.
6. **Remediation evidence:** operation IDs, target readbacks, runtime checks, final states.
7. **Open findings:** PARTIAL/BLOCKED/UNKNOWN items, owners, deadlines, risk treatment.
8. **Integrity/access evidence:** storage, hashes/signatures where used, access audits, retention.
9. **Change management:** role/policy/catalog versions, mid-campaign reviewer/owner updates.
10. **Limitations statement:** apps lacking reconciliation APIs, eventual consistency, disallowed tests.

### Sampling Does Not Replace Full Population Reconciliation

Auditors may sample **risk-based** or via statistical methods. Yet **completeness** gaps are population-level bugs: if a collector skipped all direct grants in an app, sampling from the incomplete list **never spots the missing group**. Check **population definition, extraction controls, and reconciliation against independent sources** where feasible.

### Accurate Conclusions

A report may state: “95% of in-scope items have reviewer decisions, 92% of REVOKE decisions are verified, 8% remain in remediation,” rather than writing “Campaign complete” while hiding residual access.

## 26. Pseudocode to Evaluate Evidence Bundle Quality

Systems can automatically validate evidence completeness and linkage before item closure.

```text
validateRecertificationEvidence(bundle, approvedControl):
    require bundle.campaignId and bundle.reviewItemId
    require bundle.scopeMatches(approvedControl.scope)
    require bundle.snapshot.sourceAndObservedTimeKnown()
    require bundle.identityMapping.isUnambiguous()

    if bundle.snapshot.isIncompleteOrUntrusted():
        return EVIDENCE_GAP("INVENTORY_INCOMPLETE")

    reviewer = identityRegistry.load(bundle.reviewer.identityId)
    if not reviewerAuthority.wasValidAtDecisionTime(bundle):
        return INVALID_DECISION("REVIEWER_NO_AUTHORITY")

    if bundle.reviewer.independenceCheck != PASS:
        return NEEDS_CONTROL_REVIEW("SELF_REVIEW_OR_SOD")

    if not bundle.decision.isFinalAndHasRequiredJustification():
        return PENDING_DECISION

    if bundle.decision.value == KEEP:
        if not currentLifecycleAndPolicyAllowThisAccess(bundle):
            return STALE_DECISION_OR_REMEDIATION_NEEDED
        if not roleScopeAndExceptionsAreValid(bundle):
            return EXCEPTION_OR_POLICY_GAP
        return CERTIFIED_DECISION_WITH_SCOPE

    if bundle.decision.value in [REVOKE, MODIFY]:
        if not bundle.remediation.hasCorrelatedOperationIds():
            return EXECUTION_EVIDENCE_GAP
        if bundle.remediation.hasUnresolvedTimeoutOrPartialTargets():
            return PARTIAL
        if not targetReadbackMatchesCurrentDesiredState(bundle):
            return REMEDIATION_NOT_VERIFIED
        if approvedControl.requiresRuntimeCheck():
            if not runtimeVerificationMatchesPolicy(bundle):
                return REMEDIATION_NOT_VERIFIED
        return REMEDIATION_VERIFIED

    return ESCALATION_OR_MORE_INFORMATION
```

**This is pseudocode**, not an IGA library or API. `wasValidAtDecisionTime` must consult **effective-dated authority history**, not just the current owner; a reviewer may have been valid at signing yet transferred teams later.

### Separating Two Conclusions

- **Decision attestation valid:** reviewer genuinely held authority, decision is justified, and policy aligns.
- **Remediation verified:** change executed at target and effective access meets desired state within verification scope.

A valid `KEEP` may **not require running a revoke**, yet still needs scope and SoD checks on current access. A valid `REVOKE` decision lacking target evidence **must never be marked VERIFIED**.

## 27. Common Evidence Quality Errors

| Error | Why Insufficient? | Improvement |
| --- | --- | --- |
| **Screenshot “100% Complete”** | Hides population and target outcomes | Export detailed report + population reconciliation |
| **Only an Approve email** | Does not prove reviewer authority at signing time | Assignment/authority snapshot and authenticated identity |
| **Using username/email as key** | Mutable, reusable, collides across tenants | Stable identity/provider ID binding |
| **Exporting only IdP groups** | Misses direct grants, SaaS local roles | Multi-source inventory and effective access |
| **Snapshots lacking timestamps** | Unknown which day's rights were captured | `observedAt`, source version, and collection window |
| **Reviewer self-certifies admin role** | Conflict of interest/SoD | Identity correlation checks and independent reviewer |
| **KEEP missing rationale** | Does not prove business need | Reason codes and scope/owner/expiry per risk tier |
| **Non-expiring exceptions** | Out-of-policy access can persist forever | Expiry, owner, compensating controls |
| **HTTP 200/204 alone** | App access may still persist | Readback, runtime access, and direct-grant checks |
| **Timeout treated as failure** | Side effects may already have applied | UNKNOWN, safe retry, and readback |
| **Change logs lacking operation IDs** | Cannot link decision to target | Correlation IDs and execution ledger |
| **Hashing without scope checks** | Incomplete files still pass hash checks | Independent completeness and accuracy checks |
| **In-place editing of old reports** | Destroys history and audit trails | Versioned/append-only storage, invalidation reasons |
| **Raw data exposing tokens/PII** | Creates secret leakage vector | Redaction, references, and access controls |
| **Leaver waiting for manager KEEP/REVOKE** | Delays access blocking | Event-driven JML deprovisioning and audits |
| **Closing campaign while PARTIAL** | Excess access stays active | Separate review completion and remediation verified |

### An Evidence Gap Is a Valuable Finding

When a legacy app cannot be read back or lacks a permission-check API, **explicitly stating unverifiable** is accurate and helps prioritize engineering fixes. Never mark `VERIFIED` merely on “ops verbally confirmed”; you may record a manual attestation with accountable owner and caveats, clearly classifying **confidence level and residual risk**.

## 28. Test Matrix for Evidence Reliability

These cases are designed for sandboxes/synthetic data or non-destructive testing. Never disable production accounts just to “collect evidence.”

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| EV-01 | Snapshot carries source, timestamp, scope | Complete metadata matching campaign |
| EV-02 | Collector omits one tenant | Completeness check catches gap |
| EV-03 | Multi-page snapshot duplicates records | Reconciliation catches/prevents double counting |
| EV-04 | Target holds direct grant outside IdP | Detected or flagged as evidence gap |
| EV-05 | Two accounts share email in different tenants | Binding does not mislink identity |
| EV-06 | Reviewer became Leaver before signing | Decision rejected/invalidated |
| EV-07 | Reviewer is beneficiary via secondary admin account | SoD/self-review detected |
| EV-08 | Delegation expired prior to decision | Decision treated as invalid |
| EV-09 | Manager changes mid-campaign | Reassignment logged or authority checked per policy |
| EV-10 | Multi-stage quorum missing mandatory owner | Not marked certified |
| EV-11 | Manager KEEP, data owner REVOKE | Conflict/escalation follows rules |
| EV-12 | Admin access KEEP without rationale | Valid attestation blocked |
| EV-13 | Exception expires | Alert and remediation per policy |
| EV-14 | REVOKE returns HTTP 204 yet membership remains | Not verified |
| EV-15 | Group removed yet direct grant remains | Effective access review reports PARTIAL |
| EV-16 | SCIM PATCH times out after applying | Readback detects success, avoids faulty retry |
| EV-17 | Runtime still returns Permit post-revoke | Remediation not verified |
| EV-18 | Old JWT retains access until TTL | Limitation documented and handled per policy |
| EV-19 | Leaver event newer than KEEP decision | No re-provisioning |
| EV-20 | Rehire same email, new generation | Old decisions not reused to grant |
| EV-21 | Guest contract expired while home IdP active | Host resource organization still revokes |
| EV-22 | Service account owner Leaver | Reassign ownership, review workload separately |
| EV-23 | PAM eligible removed yet session active | Residual privileged access detected |
| EV-24 | Rarely used break-glass | Review owner/controls, do not auto-delete |
| EV-25 | One byte altered in evidence archive | Integrity check flags tampering |
| EV-26 | Digest computed on incomplete population file | Completeness check still FAILS |
| EV-27 | Unauthorized user attempts opening another tenant's evidence | API denies without leaking data |
| EV-28 | Log contains raw bearer token | DLP/redaction test catches it |
| EV-29 | Same event replayed twice | Ledger/idempotency avoids doubling results |
| EV-30 | REVOKE item has one failing target | Campaign report notes PARTIAL, owner/SLA |
| EV-31 | Evidence exporter fails mid-run | Does not publish “complete package” |
| EV-32 | Audit sampled from incomplete population | Population control flags limitation |

**Separate test verdicts:** `PASS`, `FAIL`, `SKIPPED_UNSUPPORTED`, `BLOCKED_ENVIRONMENT`, or equivalents. A test skipped because a vendor lacks runtime query support **must never be turned into PASS**. Document limits and supplemental test plans.

## 29. Recertification Evidence Quality Metrics

Metrics should reflect **verifiability and risk-reduction impact**, not just approval click counts.

| KPI | Definition Requiring Alignment |
| --- | --- |
| **Population coverage** | Percentage of in-scope targets/accounts/entitlements with valid observation data |
| **Identity correlation completeness** | Share of accounts accurately bound to identities/owners |
| **Reviewer authority verified rate** | Share of decisions with proven reviewer authority |
| **Decision completion rate** | Share of review items with valid decisions |
| **Decision with justification rate** | Share of sensitive KEEP items with rationale and scope |
| **SoD exception overdue** | Overdue exceptions, stratified by risk |
| **Remediation verified rate** | Share of REVOKE/MODIFY decisions with valid target evidence |
| **Residual privileged access** | Admin privileges/sessions remaining post-revoke decision |
| **Leaver active access** | Leaver subjects retaining invalid access paths |
| **Evidence integrity verification rate** | Share of artifacts passing hash/signature and source checks |
| **Evidence gap backlog** | Items missing sources, mappings, decisions, or readbacks |
| **Evidence freshness** | Elapsed time from observation to decision/verification |
| **Reconciliation drift rate** | Share of observed rights differing from desired state |
| **Auditor sample reproducibility** | Samples reproducible using identical IDs, sources, and versions |
| **Time to produce audit package** | Speed of controlled package export without exposing PII |

### Interpreting Metrics

**100% decision completion** does not mean **100% remediation verified**. If 200 items received REVOKE yet only 180 are verified, 20 remain uncertain—report **90% verified** in that scope alongside the risk of the 20 remaining items. Never collapse routine and high-risk admin rights into a single number that hides context.

## 30. End-to-End Scenario: Recertification for an Employee Moving to Finance

Suppose a company uses HRIS, IAM/IGA, IdP SSO, CRM, Finance SaaS, and PAM. Employee **Mai** (`identityId=id-518`) used to work in Sales and just transferred to Finance. CRM still holds direct grant `customer-export` and an unneeded cloud production role.

### Phase A — Define Scope and Capture Sources

Campaign `access-recert-2026q4` covers CRM, Finance, cloud admins, and accounts of in-period Mover employees. The Nov 23 snapshot discovers:

```text
identityId: id-518
lifecycle: MOVER
CRM direct grant: customer-export
IdP Group: finance-report-readers
Cloud standing role: PROD_SUPPORT_ADMIN
HR sourceVersion: 42
```

Collectors log the scope manifest, timestamps, provider IDs, and API statuses. Even if the cloud grant is outside the IGA role catalog, it must enter **direct-grant inventory** or be flagged as an evidence gap rather than omitted as “not granted by us.”

### Phase B — Authorized Reviewers

Mai's new manager confirms Mai needs to read Finance reports. The CRM data owner evaluates `customer-export` as unjustified. The PAM/platform owner confirms `PROD_SUPPORT_ADMIN` must be revoked. The engine records reviewer assignments, policy versions, ACTIVE statuses, and SoD checks per item rather than letting one manager approve all three.

### Phase C — Decisions

- `finance-report-readers`: KEEP scoped to VN legal entity with explicit rationale.
- `customer-export`: REVOKE because Sales duties ended.
- `PROD_SUPPORT_ADMIN`: REVOKE due to Mover out of operations.

If the manager selects KEEP on an admin right while the data owner/Security selects REVOKE, workflow resolves the conflict per policy rather than letting the last click win.

### Phase D — Execution and Readback

IAM removes direct grant `customer-export` via CRM API and removes the cloud role via the corresponding connector/PAM. CRM returns success, whereas the cloud API times out after accepting the revoke. Rather than issuing a grant/rollback, the system reads current state:

- CRM: `customer-export` absent from direct grants.
- Cloud: standing role removed, yet an active privileged session remains open.
- Finance: `report-reader` role present with accurate permitted scope.

Cloud remediation stays **PARTIAL** until the session is closed or expires per SLA/policy; **never mark complete merely because the cloud role mapping looks clean**.

### Phase E — Complete Evidence

Each item's evidence bundle contains:

1. HRIS Mover event and source version.
2. Identity/account mapping and entitlement snapshot.
3. Reviewer assignment, authority, SoD, decision, rationale.
4. Connector operation IDs, responses, and readbacks.
5. Appropriate runtime verification or documented verification limits.
6. Final result, owner of PARTIAL items, deadline, and escalation.
7. Integrity metadata and artifact storage location per retention.

Once the privileged session terminates and is verified, the cloud item transitions to `REMEDIATION_VERIFIED`; the `PARTIAL` history stays preserved.

### Phase F — Subsequent Leaver

If Mai leaves in the next period, HRIS Leaver must trigger independent deprovisioning; **never use the Finance KEEP decision from the earlier campaign to reopen access**. Audits append the Leaver event, target states, sessions/tokens, and verification timestamps. If Mai is rehired later, all privileges recompute under the new lifecycle generation and role policy.

**Lesson:** recertification evidence has value when proving **a causal chain from authoritative source to permitted or blocked actions**, including unresolved risks and gaps—not merely a stack of approval tickets.

## 31. Checklist for Building Auditable Recertification Evidence

1. **Control objective:** are the privileges to review, purpose, and closure criteria clearly defined?
2. **Scope:** does the campaign manifest list apps/tenants/accounts/roles/direct grants/privileged access and justified exclusions?
3. **Population completeness:** was inventory reconciled against other sources to spot missing accounts/entitlements?
4. **Snapshot:** are source, timestamp, collection window, version, pagination/consistency limits, and artifact reference logged?
5. **Identity mapping:** does `identityId` accurately bind to `provider account ID` without relying on email alone?
6. **Effective access:** are groups, nested roles, direct grants, cloud/PAM permissions, and ABAC scopes accounted for?
7. **Source of truth:** do HRIS/contract/service registries, role catalogs, and app/data owners hold clear authority?
8. **Reviewer assignment:** are assignee, authority source, scope/risk tier, delegation, expiry, and reassignment history clear?
9. **Independent review:** are self-reviews, SoD, and transaction-level conflicts detected where required?
10. **Decision:** do KEEP/REVOKE/MODIFY/ESCALATE include actor, reason, scope, policy version, and effective time?
11. **Multi-reviewer:** are mandatory quorums/stages, disagreements, and exceptions evidenced?
12. **Exception:** are owner, rationale, compensating controls, expiry, and expiry-closure evidence present?
13. **Execution:** do REVOKE/MODIFY actions have operation IDs, target IDs, retry outcomes, and distributed status?
14. **SCIM/IdP:** are group/account updates distinguished from app privileges and residual sessions/tokens?
15. **Target readback:** is observed data captured from targets while accounting for eventual consistency/replica lag?
16. **Runtime:** are allow/deny behaviors verified within permitted scope, or limits documented if impossible?
17. **Joiner:** do default and approved rights follow effective dates without duplicate accounts?
18. **Mover:** are before/after rights compared, old access removed, and SoD/handover exceptions managed?
19. **Leaver:** does deprovisioning run from authoritative sources without waiting for campaigns, with access-blocking proof?
20. **Rehire/guest:** are lifecycle generation, contracts/sponsors, and host-org owners tracked?
21. **Service account:** are service owners, workload lifecycles, credentials/trusts, and machine access reviewed separately?
22. **Privileged/PAM:** are eligible/active/standing roles, sessions, break-glass, and audits/expiries proven?
23. **Integrity:** do artifacts have sources, versions, hashes/signatures, or tamper-resistant storage per risk?
24. **Privacy:** are minimization, redaction, view/export access controls, retention, and legal holds enforced?
25. **Traceability:** can an auditor trace JML event → review item → reviewer → decision → connector → observed state?
26. **Status semantics:** are `DECIDED`, `REMEDIATION_PARTIAL`, `VERIFIED`, and `EVIDENCE_GAP` clearly separated?
27. **Failure handling:** do timeouts/unknowns/duplicate events retry safely without creating bad grants?
28. **Open findings:** do all unverified items have owners, due dates, risk tiers, and escalations?
29. **Metrics:** are decision completion, remediation verified, completeness, and residual access reported separately?
30. **Audit readiness:** can sample packages with population/scope, limitations, and integrity proof export without leaking secrets?

**Recertification evidence is not merely an “approved” checkmark, but a record proving access was evaluated with authority and outcomes were verified.** Linking identity sources, access snapshots, reviewers, decisions, SoD, remediation, readbacks, and application behavior via trustworthy IDs and versions proves retained access has sound basis and **unneeded access was genuinely revoked**. Integrating Joiner–Mover–Leaver, IdP/SSO, SCIM, RBAC/ABAC, PAM, service identities, and auditing shifts the goal from “finishing campaigns” to **measurably and verifiably reducing residual access**.
