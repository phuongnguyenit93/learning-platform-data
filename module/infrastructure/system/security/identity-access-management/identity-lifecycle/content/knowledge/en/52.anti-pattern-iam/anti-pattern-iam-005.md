# Lack of Access Reviews: An Anti-Pattern in IAM Identity Lifecycle Management

## 1. Concept and Scope

In **Identity and Access Management (IAM)**, an *access review* or *access certification* is the process by which an authorized person **re-evaluates existing access rights** and decides which permissions to keep, reduce, revoke, or route as exceptions. A review answers the question: **"Does this identity still need and have authorization to use this permission at the present time?"**

**Lack of access reviews** is the anti-pattern where an organization grants access once and lets permissions persist indefinitely without reasoned re-evaluation, accountable certifiers, or enforcement of revocation decisions. This is especially dangerous for administrative privileges, sensitive data access, contractor rights, service accounts, and systems with multiple grant paths.

For example: upon joining, an employee is added to the `finance-read` group. After two department transfers, they still belong to the group, still read accounting data, and nobody has ever confirmed the access remains necessary. Even if the account has MFA, signs in via SSO, and syncs via SCIM, **authentication controls cannot answer whether an entitlement is still appropriate**.

Access reviews fit within the overall **Joiner–Mover–Leaver (JML)** framework:

- **Joiner:** verify identity and grant role-based access with proper justification and approvers.
- **Mover:** review old and new permissions immediately when roles, projects, or responsibilities change.
- **Leaver:** revoke permissions, sessions, and credentials; verify linked accounts are handled.
- **Active workforce:** periodically reconcile actual permissions against current need without relying solely on HR events.

This lesson helps identify the anti-pattern, design evidence-backed reviews, connect IdP/SSO/SCIM with RBAC/ABAC, govern non-human accounts, avoid rubber-stamp certifications, and measure residual access reduction.

## 2. Why Review Access If It Was Approved When Granted?

**Initial approval** evaluates a request at one point in time; a **review** evaluates **existing access** in a new context. Many changes can occur after a grant date:

1. Users change roles, teams, units, locations, or projects.
2. Access policies, data classifications, or application risk levels change.
3. New roles are created, old groups expand in scope, and permissions are inherited unexpectedly.
4. Temporary permissions are not removed after a ticket closes.
5. Application owners or original approvers leave the organization.
6. Employees or contractors stop using a resource, while accounts stay active due to deprovisioning errors.
7. API keys, tokens, and workload identities persist after an app or integration is retired.

Reviews deliver value when they uncover **access drift**—the gap between needed access and actual existing access.

| Control | Primary question | Common blind spot |
|---|---|---|
| Identity proofing | Who is this person/workload? | Does not determine permission need |
| Authentication/MFA/SSO | Can the subject prove identity? | Does not evaluate whether entitlements fit |
| Grant approval | Should access be granted at request time? | Does not guarantee future need |
| Provisioning/SCIM | Did the target receive supported changes? | Local rights and out-of-band tokens may remain |
| **Access review** | Is current access justified, owned, and certified? | Without enforcement, reviews are mere paperwork |
| Usage auditing | Who did what, when, and where? | Activity logs do not prove unused access is safe |
| Deprovisioning | Did removed permissions stop working at targets? | Must reconcile sessions, tokens, and effective access |

Access reviews support **least privilege**, **Separation of Duties (SoD)**, and accountability. They do not replace real-time authorization policy checks or automated JML revocations.

## 3. Consequences of Skipping Access Reviews

### 3.1. Old Permissions Accumulate Across Mover Transitions

Someone moving from operations to development and then to analytics may retain roles from all three positions. This is *privilege creep*: permissions widen steadily even though job scope has not grown correspondingly. If an account is compromised, attackers also inherit those residual privileges.

### 3.2. Undetected Separation of Duties Conflicts

Suppose role A allows **creating payment orders** and role B allows **approving payment orders**. Each role may be valid alone, yet combining them on one person creates an SoD risk. If reviews inspect each group in isolation, certifiers can miss conflicts arising from inherited rights.

### 3.3. Special Privileges Become Standing Access

A production admin role granted for a few hours during an incident lacks an expiration, review, and JIT controls. Months later, it remains active with no owner confirmation. "Unused" access is not necessarily safe: stolen tokens, passwords, or sessions can still exploit it.

### 3.4. Unaccountable Accounts and Permissions

SSO groups, service accounts, SaaS systems, or entitlements may remain while their owners have departed. Without reviewing owner identities and application ties, grant/removal requests may be ignored or approved without proper authority.

### 3.5. Misleading Compliance Reports

A dashboard may report "100% access review completed" because everyone clicked certify. Yet if reviewers lacked context, clicked *approve all*, or "revoke" decisions were never enforced at targets, metrics fail to reflect true security posture.

## 4. End-to-End Example: Customer Data Read Access After Mover

Lan is a customer support representative. On Joiner, Lan receives two entitlements:

- `support-console-read`: view support ticket details.
- `customer-export`: export customer data for a short-term migration project.

Three months later, the project ends. Six months later, Lan transfers to internal training. The IdP updates her new groups, yet `customer-export` was granted directly inside the SaaS application and is not removed. IAM only runs inactive-account reports; Lan's account is still active, so no alert fires.

At review time, the owner needs to see:

| Field | Illustrative value |
|---|---|
| Employee | `user:lan.tran` |
| Current role | Internal training |
| Resource | Customer CRM |
| Effective entitlement | `customer-export` |
| Grant source | Direct assignment in application |
| Original basis | Migration project, now ended |
| Last used | Four months ago (if logs are complete) |
| Business owner | Customer data owner |
| Correct decision | Revoke data export entitlement |
| Completion evidence | Entitlement removed in CRM and confirmed no longer effective |

Key takeaway: **a review cannot be declared successful merely because the owner selected "Revoke."** The removal task must be sent to the application, errors handled, and post-removal state reconciled. If a connector cannot manage direct grants, an owned follow-up task is required.

## 5. What Should Be Reviewed, and From Which Perspectives?

Reviews must cover **effective access**, not just groups visible in the IdP.

| Layer to review | Assessment focus | Risk if skipped |
|---|---|---|
| User ↔ application | Who holds an account in the app; active status | Ghost accounts, local accounts outside JML |
| User ↔ group/role | Membership and justification for existence | Stale roles, Mover excess permissions |
| Role ↔ permission | What actions a role actually grants | Role scope quietly expanded past certified need |
| Group nesting/role inheritance | Permissions inherited across nested groups or resource hierarchy | Reviewers miss indirect access paths |
| Direct grants | Permissions assigned directly in cloud, DB, SaaS, repos | Not removed by IdP group changes |
| Privileged access | Admin, IAM policy, production, secrets, config changes | Huge blast radius if compromised |
| SoD combinations | Conflicting rights when combined | One subject can both create and approve |
| External identities | Contractors, partners, guests, sponsors, contract end dates | Access stays active past expiration |
| Non-human identities | Service principals, API keys, automation, workloads | Long-lived credentials, missing owners |
| Emergency/exception | Break-glass, waivers, special access | Exceptions turn into daily working paths |

One person can receive the same permission via **two paths**. Removing `group-A` membership does not remove access if they remain in `group-B` or hold a direct grant. Reviews and revocations must examine every path capable of producing the permission.

### Access Reviews Are Not Identical to Role Reviews

- **User access review:** from a user to all their permissions; useful on Mover/Leaver or department audits.
- **Resource review:** from an application, system, or dataset to everyone with access; suited to resource owners.
- **Role review:** from a role to the permissions it grants and its member list; prevents role bloat.
- **Privilege review:** focuses on sensitive rights with stricter cadence, evidence, and approval rules.
- **Workload review:** reconciles service identities against running workloads, owners, permission levels, and credentials.

These viewpoints complement one another. Running only a user–group list fails to catch direct grants or recently broadened role definitions.

## 6. Who Should Review and Approve?

Reviewers must possess **both context and authority over the decision**. A direct manager is not necessarily the right reviewer for every resource:

| Decision type | Typical reviewer | Context to provide |
|---|---|---|
| Job-based baseline access | Manager and/or role administrator per policy | Current role, department, role basis |
| Sensitive data read or export | Data owner/resource owner | Usage purpose, classification, effective permissions |
| Administrative privileges | Resource owner plus independent security check when needed | Justification, resource, duration, SoD, activity |
| Contractor/partner access | Internal sponsor and application owner | Contract, project, end date, scope |
| Service identity | Workload business owner and technical owner | Job dependencies, API rights, secret type, usage |
| Policy exceptions | Authorized risk acceptor | Justification, residual risk, deadline, compensating controls |

If a reviewer has departed, lacks decision authority, or is self-certifying their own sensitive privilege, **re-route the review through a controlled workflow**. Shared accounts or unowned group mailboxes weaken accountability.

An illustrative RACI model:

- **Business/resource owner** is accountable for decision substance: who still needs what access.
- **Manager** confirms the employee's role, employment status, and job need.
- **IAM/IGA team** builds campaigns, supplies data, coordinates, and reconciles tasks.
- **Technical custodian** executes removals or fixes connectors in target systems.
- **Security/risk** participates on privileged access, SoD conflicts, and policy exceptions.

Any specific decision must have one clear accountable party, plus delegation and escalation mechanisms when no authorized person is active.

## 7. Scheduled Reviews vs. Event-Driven Reviews

Periodic reviews alone—such as quarterly campaigns—allow residual access to persist from a role change until the next cycle. Design must combine both mechanisms:

### 7.1. Event-Driven Reviews

- **Joiner:** evaluate non-baseline permissions when requested.
- **Mover:** immediately compare old-role and new-role entitlements, check SoD, and remove unjustified access.
- **Leaver:** revoke on termination events and verify accounts, tokens, and sessions; **never wait for a review cycle**.
- **Project/contract end:** revoke or re-evaluate project-tied permissions.
- **Owner change:** hand over accountability and reassign open review tasks.
- **Policy, data classification, or role definition changes:** re-review subjects receiving affected permissions.
- **Incident or credential leak detection:** trigger appropriate assessment and revocation actions.

### 7.2. Periodic Certification

Scheduled programs uncover out-of-band direct grants, broadened roles, sync failures, and incomplete JML data. Review intervals must be chosen based on **risk level, data sensitivity, identity type, and applicable requirements**.

*Reference-only* internal policy examples:

| Entitlement group | Example cadence | Selection rationale |
|---|---|---|
| Production admin, IAM admin, sensitive data export | Monthly or quarterly | High impact if abused |
| Contractor or project-based access | Tied to contract end and short intervals | Rapidly changing need |
| Standard business roles | Quarterly or semi-annually | Reconcile against actual roles and needs |
| Sensitive workload identities | Based on risk, architecture, and owner changes | Integration dependencies, long-lived rights/secrets |
| Break-glass, exceptions | After each use and on a controlled cycle | Must stay ready yet prevent misuse |

These cadences **are not a default legal standard**. Organizations must calibrate them to requirements and system characteristics; even monthly reviews never substitute for immediate revocation when an employee departs.

## 8. Access Review Architecture in the IAM Ecosystem

```mermaid
flowchart TD
    HR[HR / identity and role source] --> JML[Joiner / Mover / Leaver events]
    JML --> IDP[IdP: accounts, groups, MFA, SSO]
    IDP --> SYNC[SCIM / provisioning connectors]
    SYNC --> APPS[SaaS apps / resources]
    JML --> IGA[IGA / access governance]
    IDP --> INVENTORY[Account / role / group inventory]
    APPS --> INVENTORY
    CLOUD[Cloud IAM / DB / PAM / vault] --> INVENTORY
    INVENTORY --> GRAPH[Effective access + SoD + owner mapping]
    GRAPH --> IGA
    OWNER[Manager / business owner / technical owner] --> IGA
    IGA --> DECIDE[Keep / reduce / revoke / exception]
    DECIDE --> ACTION[Provisioner / revoke workflow]
    ACTION --> APPS
    ACTION --> IDP
    ACTION --> CLOUD
    APPS --> VERIFY[Reconcile actual permissions]
    CLOUD --> VERIFY
    VERIFY --> AUDIT[Evidence / reporting / alerting]
    AUDIT --> IGA
```

**IdP/SSO** provides identity and authentication. **SCIM** synchronizes supported users and groups/attributes. **RBAC** models permissions by role; **ABAC** sets conditions on trusted attributes and context. **IGA** or an equivalent engine governs certifications, reviewers, exceptions, and revocation requests. **PAM/PIM** helps control privileges and activation windows. No single component alone guarantees that all permissions across all targets are reviewed and revoked.

Crucially, **review data sources must reflect actual target-system state**. Snapshotting only IdP groups misses local accounts, tokens, and direct out-of-group permissions.

## 9. Minimum Data for Reviewer Decisions

A certification line item should tie together:

| Data group | Illustrative fields | Meaning |
|---|---|---|
| Subject | `subjectId`, `subjectType`, `employmentStatus` | Stable identifier, human vs. workload, lifecycle state |
| Resource | `resourceId`, `dataClassification` | System and sensitivity tier |
| Access | `entitlementId`, `effectivePermissions` | Actual permitted operations |
| Grant source | `grantPath`, `sourceSystem`, `grantedAt` | Role, nested group, or direct grant |
| Basis | `businessJustification`, `ticketId`, `validUntil` | Original reason and duration |
| Context | `currentRole`, `project`, `lastUsedAt` | Current need and usage signal |
| Accountability | `ownerId`, `reviewerId`, `policyVersion` | Who decides under which rules |
| Review | `decision`, `decidedAt`, `reason` | Decision evidence |
| Execution | `remediationStatus`, `verifiedAt` | Whether decision was applied at target |

If reliable `lastUsedAt` data is unavailable, the UI must explicitly display **"no data"**; never imply the user has never used the permission. If access comes through multiple groups, reviewers need both effective permissions and grant paths so they remove the right source.

Decisions to **keep access** require sound justification, especially for high-risk rights. **Revoke** decisions require sync outcomes; **exceptions** require review deadlines, risk acceptors, and compensating controls.

## 10. Operational Access Review Workflow

### Step 1 — Define Scope and Policy

Identify applications, data, entitlement types, environments, risk tiers, and review cadence. List sources of truth: HR, IdP, SaaS apps, cloud IAM, databases, PAM, secrets managers, and contract systems.

### Step 2 — Collect Snapshot and Reconcile

Gather subjects, accounts, roles, groups, direct grants, ownership, and grant paths. Record a **snapshot timestamp** to handle permissions changing mid-review. Accounts unlinked to a person/workload must be flagged for investigation.

### Step 3 — Resolve Authorized Reviewers

For each resource/entitlement, identify the active owner, manager, or appropriate sponsor. Check self-approval conflicts for sensitive privileges. When a reviewer is missing, apply escalation and policy actions; never auto-approve everything.

### Step 4 — Provide Decision Context

Show human-readable permission names alongside actual actions; present the user's current role, grant source, original ticket, last-used time (if available), and conflicting SoD rights. Reviewers must be able to keep, reduce, revoke, or request investigation.

### Step 5 — Record Decisions and Rationale

Store reviewer ID, approval role, timestamp, policy version, decision, and reason. Privileged rights, external accounts, and exceptions should require explicit justification. Avoid treating a context-free "Approve all" click as quality certification.

### Step 6 — Execute Remediation

Convert revoke/modify decisions into concrete jobs for connectors or operators. Tasks must be idempotent with retries, deadlines, and owners for target errors. For direct grants, fix the right grant source; removing an IdP group may not strip access.

### Step 7 — Verify at Target and Close the Loop

Re-read application state, effective permissions, and related tokens/sessions within the review scope. Treat remediation as complete only when evidence shows actual permissions changed. Reconcile post-snapshot changes so old review results do not re-grant access.

```mermaid
sequenceDiagram
    participant G as IAM / IGA
    participant S as HR, IdP, app, cloud sources
    participant O as Owner / reviewer
    participant T as Target system
    G->>S: Collect state and snapshot timestamp
    S-->>G: Principals, entitlements, effective access
    G->>G: Check owner, JML, SoD, risk
    G->>O: Assign review items with context
    O-->>G: Keep / reduce / revoke / exception + reason
    G->>T: Execute required changes
    T-->>G: Operation response
    G->>T: Reconcile effective permissions
    T-->>G: Actual state
    G->>G: Record evidence, exceptions, and outcomes
```

## 11. Sample Review Data and Execution States

**Illustrative internal governance** YAML example, not a standard schema of SCIM or any IGA product:

```yaml
accessReview:
  campaignId: "REV-2026-Q4-CRM"
  resourceId: "saas:customer-crm"
  snapshotAt: "2026-10-01T00:00:00Z"
  policyVersion: "policy:access-review-v3"
  reviewDueAt: "2026-10-15T23:59:59Z"
  item:
    itemId: "REV-CRM-0048"
    subjectId: "user:lan.tran"
    subjectType: "HUMAN"
    employmentStatus: "ACTIVE"
    currentRole: "training-specialist"
    entitlementId: "customer-export"
    sourceSystem: "crm-local"
    grantPath: "DIRECT"
    lastUsedAt: "2026-06-04T08:00:00Z"
    businessOwnerId: "user:crm-owner"
    reviewerId: "user:crm-owner"
    decision: "REVOKE"
    reason: "Data migration project has ended"
    decidedAt: "2026-10-05T10:00:00Z"
    remediation:
      state: "VERIFIED_REVOKED"
      target: "saas:customer-crm"
      verifiedAt: "2026-10-05T10:03:00Z"
      evidenceId: "EVID-2816"
```

A state model should separate **review decision** from **remediation outcome**:

| State | Explanation |
|---|---|
| `NOT_ASSIGNED` | Reviewer not yet resolved |
| `PENDING_REVIEW` | Assigned to reviewer, awaiting decision |
| `KEEP_APPROVED` | Authorized owner confirmed access remains needed |
| `REVOKE_REQUESTED` | Revocation decided, not yet confirmed at target |
| `REMEDIATION_IN_PROGRESS` | Connector/operator currently modifying permissions |
| `VERIFIED_REVOKED` | Confirmed permissions no longer active per criteria |
| `EXCEPTION_OPEN` | Target error, missing owner, missing basis, or further approval required |
| `OVERDUE` | Past decision deadline or remediation deadline |

Never flip every `REVOKE_REQUESTED` to "COMPLETED" merely because an API accepted the command. In some apps, old sessions and tokens keep working after role removal; verification depth must fit the risk.

## 12. Mistakes That Turn Reviews Into Rubber-Stamping

### 12.1. Reviewers Clicking "Approve All"

If one person must review thousands of unexplained rows, the easiest path is confirming all. That signals a need to fix **data quality, scope partitioning, review duration, and reviewer training**—not merely telling reviewers to click more carefully.

Group entitlements by risk and purpose, display current roles, translate permissions into business language, and require specific reasons for high privileges. Data-driven recommendations can help, yet **recommendations must never default to final decisions**.

### 12.2. Reviewing Only Active Users

If campaigns filter out departed employees before reconciliation, still-active local accounts can be hidden. Leavers must be deprovisioned on events, while reviews must also catch **orphan accounts** lacking valid identity sources.

### 12.3. Reviewing Only IdP Groups

Target systems may hold direct grants, nested roles, database permissions, API tokens, and local users. Ignoring these leaves reviews looking "clean" while actual access remains overly broad.

### 12.4. Looking Only at Last-Used Timestamps

"Unused for 90 days" is a signal, **not sufficient proof to delete**. A rarely used break-glass right may exist by design; conversely, a frequently abused right does not become legitimate through heavy use. Evaluate purpose, owner, and risk level.

### 12.5. Ignoring Remediation Execution

A campaign ends when 100% of reviewers submit decisions, yet some removals sit stuck in connectors. Reviews must include **remediation tracking**, retries, exception owners, and target verification.

### 12.6. Unqualified or Self-Approving Reviewers

Owners who became Movers/Leavers, unowned group mailboxes, or users retaining their own admin rights without independent oversight. Resolve a valid accountable reviewer before certifying retention.

### 12.7. Never Reviewing Role Definitions

A user may genuinely need a role, while that role itself has had dangerous permissions added to it. Without reviewing **role–permission mappings**, user–role campaigns miss excess privileges hidden inside roles.

## 13. Special Cases

### 13.1. Service Accounts and Workload Identities

Non-human identities usually lack direct HR employee ties. Reviews must verify which workloads remain active, whether business and technical owners are valid, actual API/cloud rights, credentials or certificates, secret types, rotation schedules, and production dependencies.

Never assume a service account can be deleted just because it lacks recent interactive logins; it may run monthly or only during data recovery. Identify dependencies and transition safely before revoking. Prefer identity federation/managed identities and short-lived credentials where supported, yet **short-lived tokens do not replace reviewing underlying entitlements**.

### 13.2. Contractors and External Users

Review internal sponsors, contract end dates, and local SaaS permissions too. When a sponsor departs or changes teams, reassign accountability. Expiring access must be revoked on events rather than waiting for the next review cycle.

### 13.3. Break-Glass and Policy Exceptions

Emergency accounts may need to exist despite rare usage. Reviews focus on owner, credential protection, authorized users, alerting, post-use audits, and recovery readiness during IdP/SSO outages. Exceptions need justification, a risk acceptor, review deadline, and mitigation plan; do not blindly delete necessary recovery paths.

### 13.4. JIT and Eligible Privileges

With PAM/PIM, someone may hold no currently active admin role yet remain **eligible** to activate it. Reviews must inspect **eligible entitlements**, not just active JIT sessions. If the eligible pool is too broad, each short-lived activation still carries substantial risk.

### 13.5. Legacy Applications Without APIs

Manual tasks can be accepted temporarily with an owner, operator, deadline, evidence, and reconciliation. Never mark items auto-remediated when local accounts/roles remain unchanged. Maintain an integration or replacement plan when technical limits cause recurring residual access.

## 14. Detecting Access Needing Review Using SQL

Assume illustrative tables `people`, `effective_grants`, `resources`, `review_items`, and `review_campaigns`. The following queries use PostgreSQL-like syntax and are **not a standard schema**.

### 14.1. Sensitive Entitlements Never Certified

```sql
SELECT g.subject_id, g.resource_id, g.entitlement_id,
       g.granted_at, g.last_certified_at
FROM effective_grants g
WHERE g.grant_status = 'ACTIVE'
  AND g.risk_level = 'HIGH'
  AND g.last_certified_at IS NULL;
```

The result is a list to inspect, not automatic proof of wrongdoing: a newly granted right may not yet have reached its first review due date. Combine with `granted_at`, policy, and review schedules.

### 14.2. Overdue Review Entitlements

```sql
SELECT subject_id, resource_id, entitlement_id,
       reviewer_id, review_due_at
FROM effective_grants
WHERE grant_status = 'ACTIVE'
  AND review_due_at < CURRENT_TIMESTAMP;
```

Distinguish items reviewed whose status failed to sync from items genuinely lacking a decision. `review_due_at` is the certification date, not necessarily an auto-expiration date; policy must define overdue handling.

### 14.3. Leavers With Active Entitlements

```sql
SELECT p.person_id, p.terminated_at,
       g.resource_id, g.entitlement_id, g.grant_path
FROM people p
JOIN effective_grants g ON g.subject_id = p.identity_id
WHERE p.employment_status = 'TERMINATED'
  AND p.terminated_at <= CURRENT_TIMESTAMP
  AND g.grant_status = 'ACTIVE';
```

This signals **immediate Leaver revocation**, not queuing for a periodic review. External/contractor sources must be joined separately if outside HR tables.

### 14.4. Unfinished Revocation Decisions

```sql
SELECT i.campaign_id, i.item_id, i.subject_id,
       i.entitlement_id, i.decided_at, i.remediation_status
FROM review_items i
WHERE i.decision = 'REVOKE'
  AND i.remediation_status <> 'VERIFIED_REVOKED';
```

This query tracks the **gap between decision and outcome**. A system showing 100% review decisions can still hold many unrevoked rows like these.

### 14.5. Entitlements Certified by Inactive Reviewers

```sql
SELECT i.item_id, i.reviewer_id, i.decision, i.decided_at
FROM review_items i
LEFT JOIN people p ON p.identity_id = i.reviewer_id
WHERE i.decision IS NOT NULL
  AND (p.identity_id IS NULL OR p.employment_status <> 'ACTIVE');
```

Do not automatically mark historical decisions invalid just because the reviewer has since departed: they may have held valid authority **at decision time**. Check historical status, position, and authority as of `decided_at`; this query is a starting point for uncovering data or handover issues.

## 15. Auditing and Certification Evidence

For auditors or security teams to reconstruct a decision, link:

```text
Snapshot of actual permissions and grant sources
    -> subject, permission, resource, risk tier
    -> current HR/role and business purpose
    -> valid owner/reviewer and applicable policy
    -> timestamped decision with rationale
    -> removal/reduction task if needed
    -> permission state in target system
    -> exceptions and closed-loop verification
```

Never store passwords, verbatim tokens, or unnecessary sensitive data in review reports. Logs and snapshots must have integrity protection, access controls, and retention aligned with organizational policy. When reviews run concurrently with entitlement changes, record snapshot versions or timestamps and compare state before applying stale decisions to prevent **reviewing outdated data**.

When reviewers keep access, evidence should show the business basis. For revocations, evidence needs `requestId`/`correlationId`, target responses, and effective-permission verification timestamps. For exceptions, store owner, authorized risk acceptor, deadline, and why immediate remediation is impossible.

## 16. Rollout Plan for Organizations Lacking Access Reviews

### Phase 1 — Inventory and Prioritize

Catalog applications, users, groups/roles, entitlements, workloads, and external account sources. Prioritize IAM admin, production, customer data, finance, and permissions able to export or alter sensitive data.

### Phase 2 — Standardize Owners and Data

Identify business/resource owners, reviewers, technical custodians, and backups. Map stable HR/IdP identities to target accounts. Resolve nested groups and direct grants for a reliable picture of effective access.

### Phase 3 — Pilot a Small-Scope Campaign

Pick one critical application with reasonably clean data. Present reviewers with plain permission and action descriptions, justification, subject, owner, and last usage if available. Track confusing items, SoD issues, missing owners, and revocation rates.

### Phase 4 — Automate Remediation and Reconciliation

Connect review decisions to provisioning/SCIM/APIs where supported; generate evidence-backed manual tasks for remaining targets. Measure time from decision to actual removal. Do not expand campaigns broadly while pilot remediation backlogs remain unresolved.

### Phase 5 — Integrate With JML and Access Conditions

Make Mover reviews and owner handovers event-driven, and auto-revoke on Leaver and contract ends. Set risk-based review cycles, evaluate SoD, and govern privileged eligibility/PAM. For ABAC, ensure timely attributes and proper target policy enforcement.

### Phase 6 — Quality Assurance and Anti-Rubber-Stamping

Periodically sample high-risk "KEEP" decisions to verify justification, verify "REVOKE" items actually lost access, assess entitlements omitted from campaigns, and check invalid reviewers. Fix role designs and inventory quality when errors repeat.

## 17. Acceptance Criteria and KPIs

| Criterion | Required evidence |
|---|---|
| All critical permissions have a review cycle or trigger | Risk-tier policy, campaign schedules, and JML events |
| Review data reflects effective permissions | Group snapshots, nested groups, direct grants, app rights |
| Reviewers are valid, authorized owners | Active owner records, approval rules, SoD handling |
| Movers undergo old-access reviews | Role-change events, keep/remove lists, target verification |
| Leavers are revoked promptly | Account/session/token/credential reconciliation without waiting for campaigns |
| Workloads and external identities have clear accountability | Business/technical owners, sponsors, expirations, current rights |
| Revoke decisions complete at target | Remediation status, verification timestamp, request/correlation ID |
| Exceptions do not persist indefinitely | Risk owner, justification, review deadline, compensating controls |

KPIs must separate **review activity** from **security outcomes**:

- **Coverage:** percentage of high-risk resources and entitlements included in review programs versus total inventory.
- **Reviewer validity:** percentage of items assigned to active, authorized reviewers.
- **On-time decision:** percentage of review decisions completed before deadlines.
- **Verified remediation:** percentage of revoke/reduce requests verified at targets, not merely dispatched.
- **Revocation latency:** time from revocation decision or JML event until access actually stops working.
- **Residual access:** grants past valid basis, Leaver accounts still holding rights, overdue reviews, overdue exceptions.
- **Decision quality:** rate of justified retention certifications and decisions requiring correction after sampling.

An increase in discovered excess rights after a new review cycle may stem from **expanded coverage**, not necessarily degraded controls. Always interpret metrics alongside system scope, telemetry completeness, and remediation complexity.

## 18. Self-Check Scenarios

**Scenario A.** An employee has MFA and SSO and joined the `production-read` group two years ago. They transferred teams, yet no review occurred. Can the access be considered safe because SSO works well?

**No.** SSO/MFA handle authentication, not whether permissions remain needed. Review against the new role and verify target removal if the basis ended.

**Scenario B.** An owner certifies revoking CRM data export rights. IGA shows "Campaign 100% complete," yet the local role still works. What failed?

**Remediation is incomplete.** Remove the local permission and verify effective access in the CRM; having 100% of decisions does not mean risk is resolved.

**Scenario C.** Service account `svc-monthly-report` has no interactive login logs for 120 days, yet runs quarterly reports. Should it be deleted immediately?

**Not automatically.** Verify the workload, owner, schedule, actual permissions, and credentials. Interactive logins do not reflect full service-identity activity.

**Scenario D.** A reviewer chooses to keep admin rights for themselves. How should this be handled?

**Enforce anti-self-approval and SoD policies.** Route to an independent authorized reviewer, and verify JIT/least-privilege need, duration, and evidence.

**Scenario E.** When an employee departs, their account still appears in permission reports and the next periodic review opens in 60 days. Should the team wait?

**No.** Leaver is an event-driven revocation trigger; disable the identity and close access paths per offboarding procedures at the effective time, then reconcile.

**Scenario F.** A permission is granted via two nested groups; the reviewer asks to revoke it and the system removes only one group. Is that enough?

**Not if effective access persists.** Identify all grant paths and verify permissions at the resource after remediation.

**Scenario G.** A normal role recently gained permission to export all data. Everyone in the role had been certified previously. What is required?

**Re-evaluate the role–permission mapping** and the impacted members. Prior certifications do not automatically cover newly added role privileges.

## Conclusion

**Lack of access reviews is an anti-pattern because past grants can outlive the business need, role, or risk posture that justified them.** An effective IAM program combines **periodic reviews, JML event-driven reviews, authorized owners, effective-access data, and target-verified remediation**. IdP, SSO, SCIM, RBAC/ABAC, PAM/PIM, auditing, and service-account governance provide the technical foundation, yet only context-informed decisions backed by real revocation actually reduce residual access. The value of access reviews is measured by **unneeded permissions genuinely removed**, alongside certification completeness and timeliness.
