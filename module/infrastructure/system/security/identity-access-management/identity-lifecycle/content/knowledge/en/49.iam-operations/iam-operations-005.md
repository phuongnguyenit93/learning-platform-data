# Handling Excessive Privileges in IAM: Detection, Revocation, and Effective Access Verification

## 1. Context, Objectives, and Scope

**Excessive privileges** (*excess access*) are permissions an identity holds that are **no longer needed, unapproved, or beyond current job scope and policies**. A person may sign in under a valid identity yet still read data, perform actions, or administer systems beyond their duties. This is an **authorization** and **access governance** issue, not necessarily an authentication failure.

Within the **IAM operations** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, handling excessive privileges is an ongoing operational task in managing the **identity lifecycle** under the **Joiner–Mover–Leaver (JML)** model. Excess privileges can exist at account creation, accumulate across role transfers, or persist after departure. This lesson connects excessive-access handling with **Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, service accounts, privileged access, auditing, and residual access reduction**.

A solid runbook does not end when an administrator clicks "Remove role." It ends when it can prove that:

1. The subject's current permissions have been reconciled against the **permissions they actually ought to hold** at the time of inspection.
2. Out-of-policy or no-longer-needed permissions have been revoked or restricted through authoritative measures.
3. Alternative paths—such as nested groups, direct grants, local accounts, sessions/tokens, API keys, and temporary privileges—have been checked.
4. Necessary permissions continue operating within scope without uncontrolled loss of legitimate access.
5. Tickets, decisions, operations, verification results, and open exceptions carry auditable evidence.

**Learning outcomes:** readers learn how to build workflows for detecting excessive access, assessing risk, coordinating with resource owners, revoking safely in order, recovering from mistaken revocations, and measuring residual-access reduction.

> **Policy note:** Examples of priority tiers, review schedules, approval workflows, and remediation deadlines are illustrative. Live systems must apply internal policies, data classifications, legal mandates, and platform technical capabilities; no single universal threshold or revocation command fits every IAM deployment.

## 2. Defining Permissions, Excessive Privileges, and Effective Access

### 2.1. Easily Confused Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Identity** | Subject with a stable identifier representing a human or workload | Employee `person-1042`, workload `svc-billing` |
| **Account** | Record in an IdP or application, which may not map 1:1 with identity | IdP user, local SaaS account |
| **Entitlement** | Access right or capability to perform an action | `finance-read`, `repo-write`, admin |
| **Role (RBAC)** | Group of permissions tied to a duty/unit | `support-agent` allowing scoped ticket read/update |
| **Attribute/Policy (ABAC)** | Conditions determining permissions by attributes and context | View only invoices belonging to approved unit |
| **Direct grant** | Permission assigned directly to an identity/account | Owner assigns `invoice-approve` outside groups |
| **Inherited privilege** | Permission derived from groups, nested roles, or parent policies | User in Group A; A belongs to Group B holding admin |
| **Effective access** | **Actual** access capabilities after combining grants, policies, denies, context, and tokens/sessions | User still views data via stale session |
| **Desired state** | Correct permission set that ought to exist per source, role, approvals, time, and policy | Finance reader in current unit |
| **Residual access** | Leftover access after role changes or end of need | Leaver keeps API key or SaaS role |
| **Orphan account** | Account lacking a reconciled valid owner/sponsor | App account of expired contractor |

**Excessive privileges** represent drift between **actual/effective access** and approved **desired access**. Differences do not always appear in IdP group lists: apps may assign direct roles, tokens carry distinct scopes, or granular data policies apply.

### 2.2. Common Forms of Excessive Privileges

| Form | Scenario | Why Hard to Detect |
|---|---|---|
| **Overly broad role** | Employee needs read-only yet gets edit/delete rights | Default role catalog fails to split duties properly |
| **Stale Mover role** | Moves to Finance yet retains Support admin | Workflow only provisions new roles, omits revocations |
| **Direct grant outside IdP** | App owner grants user individually via UI | Absent from standard IdP groups/roles |
| **Nested groups** | General group member accidentally inherits elevated privileges | Reviews inspect only top-level groups |
| **Expired temporary grant** | Incident support access lingers after ticket closes | Missing TTL or revocation job failed to run |
| **Conflicting SoD grants** | One person can both create and approve payments | Each role makes sense alone yet combination creates risk |
| **Active Leaver account** | SSO blocked yet SaaS local login/API token remains | Multiple auth paths bypass IdP |
| **Over-privileged service account** | Report-reading job holds tenant-admin rights | Workload grant widened early to clear setup errors |
| **Dormant entitlement** | Sensitive permission lingers unused for long periods | Missing telemetry or incomplete usage logs |
| **Unrevoked break-glass/JIT** | Emergency privileges persist post-incident | Lacks expiry/post-review or enforcement |

**Important:** unused permissions over a time window **do not automatically prove** they are excessive. Some permissions are used only for quarterly closes, incident handling, or periodic tasks. Business owners must evaluate need, frequency, approval records, and alternatives before revoking.

## 3. Where Do Excessive Privileges Originate in IAM Architecture?

~~~mermaid
flowchart LR
    HR[HRIS / Contractor Source] --> JML[IAM JML Orchestrator]
    JML --> POLICY[RBAC / ABAC / SoD / Approval]
    POLICY --> IDP[IdP and Directory]
    POLICY --> SCIM[SCIM / API provisioning]
    IDP -->|OIDC / SAML SSO| APPS[Business Applications]
    SCIM --> APPS
    APPS --> LOCAL[Local roles / direct grants]
    IDP --> PAM[PAM and Privileged Access]
    JML --> WORKLOAD[Workload / Service identities]
    IDP --> AUDIT[Audit / SIEM]
    APPS --> AUDIT
    PAM --> AUDIT
    WORKLOAD --> AUDIT
    AUDIT --> RECON[Desired and Actual Reconciliation]
    RECON --> JML
~~~

This flow spans multiple control planes:

- **HR/sponsor source** confirms the subject, employment status, effective times, and business unit.
- **IAM policy** determines entitlements via RBAC, ABAC, owner approvals, expiries, and separation of duties.
- **IdP/Directory** manages accounts, groups, and centralized auth. **SSO** proves only login flow; it does not ensure app-side roles are accurate.
- **SCIM/API** syncs users, groups, or status to apps; vendors vary in limits and behavior. A successful API request does not prove effective access changed.
- **Target applications** may hold local roles, resource policies, nested groups, tokens/sessions, or independent API keys.
- **PAM, cloud IAM, and workload identities** have separate grants/trusts/credentials not necessarily covered by HR–IdP–SCIM.
- **Audit/Reconciliation** compares what should exist against actual target states and assigns accountability for discrepancies.

A **successful MFA or SSO login** cannot confirm accurate permissions. A **200 response from a group-removal SCIM PATCH** also falls short if an application session still carries stale role claims.

## 4. Assessment Principles: Least Privilege, SoD, and Permission Lifecycle

### 4.1. Least Privilege and Scope Boundaries

**Least privilege** requires granting the exact level of access needed to perform duties, on the exact resources, for the exact timeframe. Beyond asking "do they need into the app?", ask:

1. Which **actions** does the subject need: view, create, update, delete, approve, administer?
2. On which **objects**: entire tenant, single project, department, or specific dataset?
3. Under which **conditions**: compliant device, network, location, environment, time, data sensitivity?
4. For what **duration**: permanent per role, temporary per project, or only during JIT elevation?
5. **Who approves** the need and who holds review accountability?

If a "read-only" role actually permits bulk exporting sensitive data, the role name misrepresents risk. Inspect effective access and policy targets inside the application.

### 4.2. Separation of Duties (SoD)

**SoD** stops a single subject from holding rights that combine to bypass business controls—such as creating a vendor and self-approving payment. Flaws are not always an overly broad single role; they can be the **combination** of two individually valid roles.

Examples:

| Permission A | Permission B | Combination Risk | Control |
|---|---|---|---|
| Create expense request | Approve expense request | Self-creation and self-approval | SoD rule, split approvers |
| Manage accounts | Edit audit logs | Concealing unauthorized changes | Separate duties, immutable logging |
| Deploy production | Self-approve changes | Skipping change review | Independent approval |
| Create app account | Assign admin roles | Self-elevation or granting to others | PAM/dual control |

SoD exceptions require risk-owner approval, compensating controls, scope bounds, and expiration dates; never permit indefinite exceptions via a ticket comment.

### 4.3. Every Grant Should Have a Lifecycle

An entitlement needs a known **grant source**, **policy/approval basis**, **owner**, **grant timestamp**, **review schedule**, **expiration conditions**, and **revocation mechanism**. Without these, rights readily become excessive when personnel shift roles or apps change owners.

## 5. Operational Contract and Input Data

### 5.1. Events Triggering Excessive-Privilege Handling

| Trigger | Example | Reference Source |
|---|---|---|
| **MOVER** | Department transfer, promotion/demotion, project switch | HR/sponsor and new permission approvals |
| **LEAVER** | Employee departure, contractor end | Lifecycle source and effective time |
| **ACCESS_REVIEW** | Owner marks "Remove" or flags unverified access | Review decision and snapshot |
| **SoD violation** | Subject holds two conflicting roles | SoD policies and entitlement graph |
| **SECURITY_FINDING** | Account detected with anomalous admin rights | SOC/SIEM/PAM |
| **POLICY_CHANGE** | Prior default privileges tightened | Policy version and migration plan |
| **PRIVILEGE_EXPIRATION** | JIT, break-glass, or project access expires | TTL/grant record |
| **RECONCILIATION_DRIFT** | App actual state diverges from desired state | Target snapshot and orchestrator |

### 5.2. Minimum Information

Every ticket must clearly state: `ticket_id`, immutable `subject_id`, identity type, JML state at inspection time, application/resource, entitlement and grant path, event type, timezone-aware `effective_at`, source/version, business impact, owner, approvals, and pre/post evidence.

Do not rely solely on email or display name as keys since emails change or get recycled. Identifiers like IdP object ID, SCIM `externalId`, and target account ID must link unambiguously; if mapping is unclear, halt changes and verify.

### 5.3. Reference RACI

| Role | Responsibility |
|---|---|
| **HR / Authoritative source** | Confirm HR/contractor status, roles, and effective times |
| **Manager / sponsor** | Confirm business need and which permissions can be dropped |
| **Application / data owner** | Decide valid scope, approve exceptions or revocation plans |
| **IAM Operations** | Compute deltas, execute revocations, reconcile, maintain technical evidence |
| **Security / SOC / PAM** | Classify risk, handle privileged rights and suspected intrusions |
| **Audit / Compliance** | Independently verify outcomes, approval origins, and remaining exceptions |

**Accountability rule:** permission holders never self-approve retaining their own privileges. IAM executes permissions based on valid decisions; for high-risk scenarios, apply containment per authorized workflow rules.

## 6. SOP-EP01 — Detecting and Inventorying Excessive Privileges

**Trigger:** any event in Section 5.1. **Owner:** IAM Operations with resource owners. **Output:** list of suspected excessive entitlements with evidence paths, sensitivity, and handling state.

1. **Confirm subject:** verify subject ID, corresponding IdP/app accounts, HR/sponsor source, and current JML status.
2. **Collect actual state:** gather account enabled/disabled status, direct groups, nested groups, roles, policies, local grants, cloud grants, API keys, service principals, resource permissions, and temporary rights.
3. **Read desired state:** pull versioned RBAC/ABAC policies, approved access requests, SoD rules, data boundaries, and expiration dates.
4. **Compute drift:** flag rights present in actual yet absent in desired, overly broad roles, expired permissions, SoD conflicts, orphan accounts, and non-disabled Leaver states.
5. **Trace grant paths:** direct grant, group membership, inherited role, app-local, JIT/PAM, or token scope. One right can have **multiple grant paths**, so removing one group might not revoke access.
6. **Gather usage telemetry appropriately:** recent activity, elevations, last access, accessed resources, work cycles. Never infer excess purely from absent usage logs.
7. **Assign risk and owner:** based on data sensitivity, delete/modify powers, resource scope, privilege level, Leaver status, SoD, and removal impact.
8. **Create investigation plan:** each candidate gets an ID, source, evidence, review state, owner, and deadline; never mistakenly alter approved rights when source data conflicts.

### 6.1. Desired–Actual Comparison Table

| Component | Desired State | Actual State | Initial Conclusion |
|---|---|---|---|
| Finance staff | `finance-reader` in unit A | `finance-reader` in unit A | Compliant |
| Finance staff | No Support rights | Still holds `support-editor` | Suspected Mover residual access |
| Approval right | Approved Finance approvers only | Direct `invoice-approve-all` grant | Excess privilege / SoD risk |
| Departed user | Unable to log in | IdP disabled, SaaS local user active | Incomplete deprovisioning |
| Reporting service account | Read-only on one bucket | Write + admin across entire project | Exceeds workload scope |

This is only the **candidate review list**. Final revocation decisions must consider owners, approvals, cyclical usage, exceptions, and production impact.

## 7. Evaluating Effective Access Instead of Checking Groups Alone

### 7.1. Why Is Actual State Complex?

A subject can receive rights along multiple paths:

~~~mermaid
flowchart TB
    USER[Identity / Account] --> DG[Direct Grant]
    USER --> G1[Group A]
    G1 --> G2[Nested Group B]
    G2 --> ROLE[RBAC Role]
    USER --> APP[App-local Role]
    USER --> TEMP[PAM / JIT Grant]
    ROLE --> RESOURCE[Resource]
    DG --> RESOURCE
    APP --> RESOURCE
    TEMP --> RESOURCE
    POLICY[ABAC / Deny / Context] --> RESOURCE
    TOKEN[Session / Token Claims] --> RESOURCE
~~~

**Effective access** is the real outcome after applying each platform's policies. One cannot assume a universal formula like "union of all allows" if systems enforce explicit denies, priorities, policy boundaries, contextual conditions, or resource constraints.

### 7.2. How to Verify Remaining Access

1. Pinpoint the **resource and action** to revoke, e.g., `customer.export` on Support data.
2. Trace all grant paths reaching that action: groups, roles, policies, direct permissions, project/org-inherited rights, and trust/assume-roles if applicable.
3. Evaluate real authorization decisions using policy simulators/audits or authorized tests. Never access another person's real data to "test permissions" out of scope.
4. Inspect **session/token/cache mechanisms**: a role removed in IAM may linger inside previously issued access tokens or app sessions.
5. If multiple grant paths exist, remove **all invalid paths**; never stop simply because a group vanished from the IdP.
6. Retain before/after snapshots, policy versions, and verification methods for auditor review.

### 7.3. Token Validity Differs From Directory Status

OIDC/OAuth 2.0 tokens, SAML assertions, session cookies, personal access tokens, refresh tokens, and API keys carry distinct lifetimes and revocation mechanisms. Removing an RBAC role in the IdP rarely invalidates issued tokens instantly. For sensitive access or Leavers, invoke session/token revocation at supporting systems, update resource-server policies, or wait out controlled expiration per risk and design.

**Never** confuse an expired token with a revoked credential; nor confuse a user's inability to re-SSO with every independent API token being disabled.

## 8. SOP-EP02 — Verifying Excess and Classifying Risk

**Objective:** confirm whether access is genuinely excessive, determine impact, and decide between emergency revocation or planned cleanup.

### 8.1. Verification Questions

- **Permission source:** granted by IAM workflow, app-direct, inherited, or emergency session?
- **Original rationale:** baseline role, new/old duties, project, on-call shift, incident investigation, or service dependency?
- **Current approval:** which owner still attests to need? Are there clear expiries/exceptions?
- **Effectiveness:** does it actually grant access, or do deny/ABAC rules block it in current context?
- **Risk level:** sensitive data, admin rights, delete/edit, SoD conflict, departed user, orphan account?
- **Revocation impact:** do jobs, services, period-end runs, or on-call procedures rely on this right?
- **Revocation method:** remove group, app role, local grant, token, policy, service credential, or change owner?

### 8.2. Priority Classification Examples

| Reference Level | Scenario | Action |
|---|---|---|
| **P0** | Leaver retains access to sensitive resources or suspected compromised account holds admin | Block entry paths per response procedure, IAM/SOC coordinate, independent verification |
| **P1** | Mover keeps old admin violating SoD; former contractor's personal token still works | Prioritize revocation and inspect other access paths |
| **P2** | Write rights mis-granted without signs of abuse or high immediate risk | App owner decides and revokes with testing |
| **P3** | Low-sensitivity read-only excess found in review, needing verification of periodic tasks | Assign owner/deadline and revoke via review workflow |

These tiers are not rigid rules. **Risk level** and **remediation priority** depend on scale, exploitability, access conditions, detection time, and system impact.

### 8.3. Verifying Whether an Exception Is Valid

An exception should stand only with a **specific purpose, minimum scope, risk acceptor, expiration date, compensating controls, and review schedule**. Tickets citing "convenience" or stale undated approvals do not legitimize residual admin rights.

## 9. SOP-EP03 — Planning Revocation and Approvals

### 9.1. Planning by Grant Path

1. Select entitlements/resources to remove, target systems, exact IDs, and remediation reason.
2. List **all grant paths** leading to excess: direct roles, nested groups, inherited policies, local roles, JIT grants, tokens, and credentials.
3. Assess business, job, and multi-user dependencies before altering **shared groups or roles**. Modifying one group can impact hundreds of people.
4. Sequence revocations: sensitive permissions, direct rights, inherited rights, sessions/tokens, and verification. For Leaver/compromise, prioritize blocking access first.
5. Select approvers per policy: manager, data owner, app owner, PAM/SOC for privileges, HR when employment state is disputed.
6. Prepare verification: GET actual state, policy evaluation, sign-in/audit logs, or authorized negative access tests.
7. Draft a recovery plan for mistaken revocations: restore **exact valid grants** after approval rather than blindly reverting entire old role snapshots.

### 9.2. Distinguishing Urgent Actions From Scheduled Changes

For **active unauthorized access risks**, SOC/IAM may execute authorized containment: disable accounts, revoke credentials/sessions, strip target direct admin rights. For **excess access without signs of abuse**, schedule owner-backed changes with impact notices and business verification.

Never let approvals drag indefinitely while a Leaver retains access. If an app owner is unresponsive, apply defined escalation and risk-mitigating controls while explicitly tracking unhandled targets.

## 10. SOP-EP04 — Controlled Permission Revocation

**Trigger:** confirmed excessive access or valid containment order. **Owner:** IAM Operations, app owners, or PAM per scope. **Closure criteria:** target state and effective access verified.

### 10.1. Standard Sequence

1. **Snapshot state:** record relevant grants, roles, groups, resources, account states, sessions/tokens, and policy versions; omit raw secrets.
2. **Re-check execution timing:** confirm subject, latest JML state, ticket, and active approvals. Avoid letting stale Movers overwrite newer Leavers.
3. **Revoke with exact scope:** strip direct grants, memberships, roles, entitlements, or policy bindings **for the specific resource**, avoiding unplanned edits to shared rights.
4. **Sync IdP/SCIM/API:** execute through source of truth and connectors; if acting manually in the app due to connector failure, log an exception and ensure reconciliation will not re-grant.
5. **Handle sessions/tokens:** for high-risk access or when policy demands immediate effect, revoke sessions/refresh tokens/API keys or alter resource-server decisions per target capability.
6. **Inspect remaining grant paths:** nested groups, inherited roles, local privileges, PAM elevations, service principals, and API keys; especially for Leavers and privileged rights.
7. **Reconcile actual–desired:** re-read the target and verify the user **can no longer execute revoked actions**, while legitimate permissions still work.
8. **Retain evidence:** request/event IDs, operator, API responses, timestamps, verification results, owners, and unhandled exceptions.
9. **Post-change monitoring:** watch for stale retry jobs re-granting roles, sync drift, unexpected business errors, and lingering sessions.

### 10.2. Distinct Outcome Levels

| Milestone | Meaning | Sufficient to Close? |
|---|---|---|
| `REQUESTED` | Owner requested removal | No |
| `APPROVED` | Revocation decision approved | No |
| `APPLIED` | Connector/API reported grant removed | Not necessarily |
| `VERIFIED_STATE` | Target resource lacks bad grant and sync aligns | Check effective access where appropriate |
| `VERIFIED_EFFECTIVE` | Revoked actions denied, valid rights preserved | May close target per policy |
| `EXCEPTION_OPEN` | Remaining grant path, token, or unverified target | Never report fully revoked |

Never treat `200 OK` or `204 No Content` from SCIM as proof prior sessions terminated immediately; session invalidation depends on app mechanics.

### 10.3. SCIM Group-Removal Illustration

~~~http
PATCH /scim/v2/Groups/group-84 HTTP/1.1
Authorization: Bearer [REDACTED]
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"target-user-42\"]"
    }
  ]
}
~~~

This is a **SCIM 2.0 reference example**, not advice to run verbatim in production. In practice, verify `group_id`, `target_user_id`, vendor-supported filter/patch paths, connector permissions, and impact on other members. Afterward, read back the user's groups, roles, and effective access inside the app; if the app uses inherited roles or retains stale sessions, membership removal alone may not suffice.

## 11. Handling Excessive Privileges Across Joiner–Mover–Leaver Phases

### 11.1. Joiner — Preventing Overprovisioning From Day One

Excessive privileges arise right at identity creation if baseline roles are too broad, templates are outdated, or workflows assign admin by default to avoid onboarding errors.

**Runbook:**

1. Verify Joiner, sponsor, start date, unit, and job code from authoritative sources.
2. Compute baseline RBAC/ABAC and verify SoD; rights outside baseline need separate approvals.
3. Ensure SCIM/IdP/apps do not assign overly broad defaults; prevent Just-in-Time provisioning from spawning accounts with excess rights.
4. Compare actual vs desired per app and spot direct grants missing from requests.
5. If excessive, revoke before handing over sensitive access; re-verify role suitability.

**Example:** a QA tester gets a SaaS account defaulted to `tenant-admin`, while their job needs only `project-read`. The bug lies in the app's template/role mapping; fix the provisioning rule at the source, strip admin from the new account, and scan earlier Joiners created from the same template.

### 11.2. Mover — Highest Risk of Privilege Accumulation

Movers change departments, seniority, projects, locations, or duties. Many systems automatically **add new permissions** without removing old ones or leave transition overlaps unbounded.

**Runbook:**

1. Snapshot pre-change entitlements: direct, inherited, app-local, PAM, API tokens, and temporary grants.
2. Identify **old → new** roles/attributes, effective date, new approvals, and SoD conditions.
3. Partition into `KEEP`, `REVOKE`, `GRANT`, `REVIEW`; avoid copying all old rights into the new role.
4. Revoke invalid old grants, prioritizing high-risk rights or conflicts with the new role.
5. Grant approved new permissions; if dual-role overlap is required, attach an owner, end date, and monitoring.
6. Address claims/tokens/sessions if old roles remain effective in apps.
7. Reconcile both **added** and **removed** rights, checking post-change SoD.

**Example:** an employee transfers from Support to Finance. The workflow successfully adds `finance-reader` yet leaves `support-editor` and customer-export access intact. This is an **incomplete Mover**, even if the user can access the Finance app.

### 11.3. Leaver — Every Remaining Permission Warrants Investigation

When HR/sponsors confirm departures or contractor expiries, the goal is blocking access at the effective time—not merely removing groups. A Leaver account may still hold:

- Active SSO or SaaS sessions.
- Local accounts independent of the IdP.
- API keys, SSH keys, personal access tokens, refresh tokens, or OAuth consents.
- Cloud roles, PAM elevations, repository permissions, ownership, and delegations.
- Permissions in apps lacking SCIM/auto-deprovisioning.

**Leaver Runbook:** verify exact person/time → block IdP/SSO/VPN/PAM → revoke independent sessions and credentials → remove app grants → reconcile every target → store evidence and track exceptions. For urgent Leavers, use direct app-blocking paths if connectors fail; never wait for SCIM recovery before blocking other entry points. Data needed for legal/policy retention must be handed over to appropriate stewards—never keep a Leaver account active solely to retrieve files.

### 11.4. Reactivation and Rehires

When staff return, never auto-restore historical permissions simply because an account existed previously. Verify the new employment relationship, owner, role, effective date, and current approvals. Old rights may be expired, violate SoD, or misalign with new duties.

## 12. RBAC, ABAC, and Fixing Designs That Breed Excess Access

### 12.1. RBAC: Fix the Role Instead of Repeated Manual Removals

If multiple people repeatedly exhibit the same excess privilege, the cause is usually **role design**: overly broad roles, bad group nesting, catalog lacking read/write splits, or unretired legacy roles.

**Role-splitting examples:**

| Initial Role | Issue | Better Design |
|---|---|---|
| `finance-staff` reads, edits, approves all invoices | Overly broad and SoD conflict | `finance-reader`, `invoice-editor`, `invoice-approver` with independent approvals |
| `support-all` exports all customer data | Unbounded scope | Team-scoped `support-case-reader` plus separate data-export rules |
| `dev-admin` used for routine builds | Includes unneeded production access | Environment-split build/deploy roles and JIT admin |

Modifying role catalogs must follow **change management**: inventory current holders, assess impact, canary test, version policies, notify owners, and verify post-rollout. Never silently alter shared roles if doing so can disrupt legitimate user access.

### 12.2. ABAC: Constrain Exact Objects and Context

ABAC narrows access by department, project, data classification, location, device posture, and time. However, stale or bad attributes also cause over-granting. For example, a policy allowing `department = any` or a mis-synced group attribute can open wider access than the role implies.

Check:

1. Which source supplies attributes, and are they verified and properly versioned?
2. Do `allow` conditions restrict actions/resources as needed?
3. Do `deny` rules, policy boundaries, and precedence behave per platform semantics?
4. Do sessions/tokens with stale claims continue granting access?
5. Do tests for both **permitted** and **denied** cases cover sensitive resources?

Never treat ABAC as a blanket guarantee that "all rights are bounded"; test specific policies where authorization executes.

### 12.3. Distinguish Policy Fixes From Single-Account Fixes

- **Wrong on one account only:** investigate direct grants, exceptions, or mapping.
- **Wrong across an entire role/group:** fix catalog/policy and assess blast radius.
- **Wrong due to source data:** HR/sponsor or attribute owner must fix authoritative records.
- **App mismatches IdP:** check SCIM/APIs and local rights, then reconcile.
- **Permissions return after removal:** locate provisioning/retry jobs, templates, or policies still evaluating `desired = allow`.

## 13. SCIM/API Synchronization and Revocation Failures

SCIM generally syncs users/groups; however, it does not guarantee every app entitlement is modeled via SCIM. A SaaS may hold separate internal roles outside SCIM groups or sync only periodically.

| Signal | Likely Cause | Action |
|---|---|---|
| API 401/403 | Expired connector credential or missing scope | Fix in vault/config via owner; do not widen rights carelessly |
| API 404 | Wrong user/group mapping, changed resource ID | Match immutable ID and actual state |
| API 409 | Conflict or duplicate identifier | Do not auto-merge by email; verify with owner |
| API 412 | Resource/version changed | Re-read ETag/version and recompute diff if supported |
| API 429 | Rate limit | Honor `Retry-After`, jittered backoff, prioritize risky revokes |
| API 5xx/timeout | Transient error or unclear result | Readback before retry; idempotent operations |
| API 2xx yet rights remain | Async job, cache, direct grant, or non-SCIM role | Reconcile actual and effective access, clear remaining grants |
| Rights re-granted | Source policy/stale connector still sees `desired = allow` | Fix source or workflow and version guard |

**Never assume a group-removal PATCH equals instant permission revocation.** Check the app's SCIM scope, role mappings, and sessions/tokens. For manual-only apps, assign tasks to app owners with SLAs/owners/evidence and track to completion.

### 13.1. Event Ordering and Idempotency

In JML flows, events arrive late, duplicated, or out of order. If an old Mover job retries after HR emits Leaver, the system could re-grant old groups to a departed person. Tag each operation with `event_id`, `subject_id`, `source_version`, `target_id`; before applying changes, check the latest lifecycle state. Ensure stale grant jobs **cannot** overwrite Terminated states and revocation jobs do not queue behind invalid grant jobs.

## 14. Privileged Accounts, JIT/PAM, and Break-Glass

Privileged access carries broad blast radius and frequently drives excessive access. Examples:

- Permanent tenant/global admin assigned to someone needing only to fix one app.
- Cloud IAM policy permitting `*` actions on `*` resources when a job only reads one bucket.
- Engineer production access lingering after incident support ends.
- Break-glass rights remaining active after incident closure.
- Shared admin accounts preventing individual accountability.

### 14.1. Handling Workflow

1. Identify effective access and elevation paths: standing roles, nested groups, assume-roles, PAM/JIT, trusts, and tokens.
2. Evaluate needed actions/objects, frequency, approvals, and emergency criteria.
3. Prefer **time-bound access**, approval upon use, and activity monitoring; shrink standing privileges where supported.
4. Revoke excess admin rights, check live sessions and issued credentials; rotate secrets if risk assessment warrants.
5. Verify SoD, cross-approvals, and traceability via PAM/cloud logs.
6. For break-glass, perform post-event reviews, end temporary grants, rotate credentials per policy, and confirm zero remaining bypasses.

**Never disable essential break-glass accounts without evaluating organizational emergency availability models.** Instead, verify accurate account counts, owners, secret protections, activation rules, monitoring, and least-privilege design per approved architecture.

## 15. Service Accounts, Workload Identities, and Non-Human Accounts

Service accounts lack human HR lifecycles, yet still need a **workload lifecycle**: create, assign owner, scope permissions, rotate credentials, handle app/owner changes, and decommission. Many service accounts hold excess rights because operators granted admin to clear initial integration errors.

### 15.1. SOP for Excessive Privileges on Service Identities

1. Check **technical and business owners**, service dependencies, environments, data, and operational needs.
2. Inventory API scopes, IAM policies, trust relationships, resource grants, secrets/tokens, role delegations, and permitted environments.
3. Determine actual workload actions from trustworthy logs, design docs, and owners; never delete solely due to "no observed usage."
4. Propose narrowing policies by **action, resource, environment, and time**; separate shared dev/test/prod setups.
5. Test in staging/canary environments where feasible; schedule safe production change plans.
6. Revoke excess grants and stale credentials via vault/cloud IAM through proper owners; monitor job errors, denied permissions, and unexpected issues.
7. If the workload is retired, confirm zero remaining dependencies, then disable identities, roles/trusts, secrets, and keys; retain evidence.

### 15.2. Prefer Short-Lived Credentials

Managed identities, workload federation, or short-lived credentials reduce static key reliance. However, workload identities **can still be over-privileged**: always review policies, resource scopes, trusts, and owners. Switching from static secrets to managed identities does not replace least-privilege controls.

### 15.3. When the Workload Creator Departs

Never automatically delete a running production service account, yet never leave a departed employee holding ownership or personal keys. Transfer ownership per approval, inspect dependencies, rotate credentials as appropriate, revoke personal permissions, and clean up invalid legacy grants.

## 16. Mistaken Revocations, Exceptions, and Recovery Measures

### 16.1. Why Is a Recovery Plan Needed?

Revoking a permission can break batch jobs, month-end reports, system integrations, or on-call tasks. That is no reason to keep broad rights forever, yet it mandates dependency investigation and impact verification prior to changes (outside urgent containment).

**Example:** an accountant's `reporting-admin` role bundles reading month-end reports with user administration. Removing the entire role on close day could halt business operations. A better path is splitting `report-reader` from admin, approving the narrower role, testing access, and then revoking `reporting-admin`.

### 16.2. SOP When Revocation Impacts Valid Access

1. Collect error IDs, timestamps, denied resources and actions; determine whether the failure genuinely stemmed from revocation or another fault.
2. Check tickets and latest desired state; consult the business owner on actual requirements.
3. If needed permissions were wrongly stripped, restore **exact minimum approved permissions**, time-bound if appropriate.
4. If the old role was too broad, create a narrower role or scoped ABAC policy instead of restoring full admin.
5. Retest authorized business flows and disallowed actions; log change details and approvers.
6. Document dependencies in the role catalog and change process to prevent repeats.

**Never auto-rollback all changes** when an app errors; specifically never re-grant old permissions to Leavers, security-held accounts, or Movers with SoD conflicts.

### 16.3. Incomplete Revocation Exceptions

When an app has SCIM errors, lacks API support, or awaits owner confirmation, record `EXCEPTION_OPEN` with: remaining permissions, risk level, owner, deadline, mitigations, evidence, re-check method, and escalation. Reports must separate **command sent**, **executed**, and **verified**.

## 17. Pseudocode for Detecting and Resolving Excessive Access

Pseudocode below offers a conceptual framework for a reconciliation engine. It is **not executable code** against an IdP or application.

~~~text
reconcile_excess_access(subject_id, target_id):
    lifecycle = read_authoritative_lifecycle(subject_id)
    mapping = resolve_identity_mapping(subject_id, target_id)
    if mapping.ambiguous:
        open_exception("IDENTITY_MAPPING_UNCERTAIN")
        return

    source_version = lifecycle.version
    desired = evaluate_policy(
        lifecycle, approvals, role_catalog, attributes, sod_rules
    )
    actual = read_target_access(
        target_id, mapping, include_direct_and_inherited=True
    )
    effective = evaluate_effective_access(
        target_id, mapping, actual, known_sessions_and_tokens
    )

    candidates = find_excess_and_conflicting_grants(
        actual, effective, desired
    )
    for grant in candidates:
        risk = classify_risk(grant, lifecycle, data_classification)
        decision = request_authorized_review(grant, risk)

        if decision == "APPROVED_EXCEPTION":
            enforce_expiry_scope_and_compensating_controls(grant)
            continue

        if decision == "REVOKE":
            if lifecycle.version != read_latest_lifecycle(subject_id).version:
                restart_reconciliation_from_latest_state()
                return

            apply_scoped_revocation_idempotently(grant)
            revoke_related_sessions_when_required(grant, risk)
            verify_actual_and_effective_access(target_id, desired)
            record_audit_with_evidence(grant, risk)
        else:
            keep_open_with_owner_deadline(grant)
~~~

**Technical requirements for implementation:**

- **Idempotency:** rerunning a ticket neither alters wrong objects nor re-grants permissions.
- **Version guard:** stale Mover/Joiner events do not overwrite newer Leaver states.
- **Source of truth:** HR/sponsor confirms lifecycle; IAM policy and app owner confirm entitlements; target confirms actual.
- **Bounded retries:** API timeouts may have executed, so read back state before retrying; respect rate limits.
- **Target-level evidence:** every app/resource requires separate verification outcomes.
- **Privacy:** store only log references—omit passwords, session cookies, access tokens, or sensitive HR details from tickets.
- **Independent approval:** automation can propose candidates, yet sensitive cases and exceptions follow authorization policies.

## 18. Audit, Metrics, and Ticket Closure Criteria

### 18.1. Metrics to Track

| Metric | Meaning |
|---|---|
| **Excess entitlement count** | Out-of-desired grants, split by read/write/admin and subject |
| **Age of excess privilege** | Duration excessive permissions persist after becoming invalid |
| **Residual access after Mover/Leaver** | Cases retaining effective access post-lifecycle transition |
| **Time to verified revocation** | Time from detection/effective time until target verification confirms revocation |
| **Direct grant outside catalog** | Direct grants bypassing standard roles/approvals |
| **SoD conflicts** | Role combinations violating separation of duties |
| **Privileged standing access** | Permanent admin grants vs JIT/time-bound |
| **Orphan/service identity without owner** | Accounts lacking authoritative sponsors/owners |
| **Exception overdue** | Expired exceptions where permissions still exist |
| **Regrant recurrence** | Permissions removed yet re-granted by stale mappings/retries |
| **Access review verified closure** | Review decisions executed and **verified**, not merely marked Remove |

Metrics must separate **awaiting owner decision**, **approved for revocation**, **operation applied**, and **verified**. A high "review completion" rate means nothing if applications still hold the grants.

### 18.2. Sample Audit Record

~~~yaml
ticket_id: IAM-EXCESS-EXAMPLE-045
subject_id: person-1042
lifecycle_event: MOVER
source_system: HRIS
source_version: 18
effective_at: "2026-11-24T09:00:00+07:00"
target_system: support-app
resource_ref: support-project-a
entitlement: support-editor
grant_paths:
  - group:support-base
  - app-direct-role:support-editor
desired_state_ref: desired-access-045
actual_before_ref: actual-access-before-045
owner_decision_ref: app-owner-approval-045
risk_category: STALE_MOVER_PRIVILEGE
remediation:
  actions:
    - remove-group-membership
    - revoke-app-direct-role
    - revoke-app-session-if-required
  operator_ref: iam-operator-09
  executed_at: "2026-11-24T09:05:00+07:00"
verification:
  actual_after_ref: actual-access-after-045
  access_to_revoked_resource: DENIED
  authorized_finance_access: VERIFIED
  evidence_ref: access-check-045
exceptions: []
status: VERIFIED
~~~

This is **mock** data; real systems must retain evidence linking tickets/approvals/policy versions, subjects, actions, API results, readbacks, and effective access verification results. Never store tokens, passwords, secrets, or unnecessary PII. Auditing and retention must comply with privacy policies.

### 18.3. Incident Closure Criteria

- Exact subject, latest lifecycle, and all relevant accounts/targets reconciled.
- Excessive access confirmed by resource owner; valid SoD and approvals checked.
- All invalid grant paths removed or blocked per policy.
- Sessions/tokens, cloud policies, PAM, local roles, and service identities inspected where relevant.
- Actual state and effective access verified; legitimate rights continue working within scope.
- Evidence includes owner, timestamp, request ID; open exceptions carry deadlines and controls.
- No stale jobs/policies re-grant revoked rights over an appropriate monitoring window.

## 19. Practice Scenarios

### Scenario A — Mover Still Holds Edit Rights in Former Unit

An employee moved from Support to Finance. The IdP added `finance-reader` yet kept `support-editor`; the Support app also has a direct grant. The user logs in via SSO normally and can edit Support tickets.

**Approach:** compute desired state from the latest Mover event, identify both group and direct grants, revoke via owner, handle sessions as needed, and verify ticket edits are denied while Finance read rights work. Fix the Mover workflow bug that only added new roles.

### Scenario B — Leaver Disabled in IdP yet API Key Works

A contractor finishes their contract. IdP is disabled, yet a personal API key still downloads SaaS data.

**Approach:** treat as residual deprovisioning, prioritize revoking the SaaS API key, check local logins/sessions, roles, and ownership; record evidence of denied requests post-revocation. Never mark Leaver complete solely from IdP status.

### Scenario C — Accounting Employee Holds Two Conflicting Rights

An employee holds `invoice-create` and `invoice-approve` on the same data scope. Each grant had individual approval, yet the combination violates SoD.

**Approach:** confirm rules and scope, consult the business owner, split duties or revoke one grant, and enforce independent approvals. If org policy allows temporary exceptions, require a risk owner, expiry date, and auditable compensating controls.

### Scenario D — Workload Admin Rights Across Entire Cloud Project

A report-reading job's service account holds `project-admin` across the whole production environment.

**Approach:** trace dependencies, actual actions, and owners; design a resource-scoped read-only role, test in staging/canary, revoke admin, and verify jobs still run properly. Scan other service accounts spawned from the same template. Never treat inactivity alone as grounds to delete an account.

### Scenario E — SCIM Reports Group Removal Succeeded yet User Keeps Access

The connector returns 204 after a group-removal PATCH. The app still allows data exports via a direct role and stale session.

**Approach:** separate APPLIED from VERIFIED. Inspect app-local roles, inherited roles, and tokens/sessions; strip all invalid grant paths, revoke sessions where supported, and verify data export is denied.

### Scenario F — JIT Admin Lingers Post-Incident

An engineer used PAM/JIT to resolve a production incident. The incident closed, yet the policy grant lacked a TTL and the account remains elevated.

**Approach:** terminate the elevation, inspect privileged sessions, audit action logs, and complete break-glass/JIT post-review. Fix expiry configurations and incident-closure checklists to guarantee time-bound grants.

### Scenario G — Revoked Permission Reappears Automatically

The owner removes an old role in the app, yet minutes later the IAM connector re-adds it because the RBAC catalog still computes that role as desired.

**Approach:** do not loop manual removals endlessly. Investigate source/role mappings, event versions, overrides, and active policies; fix desired state with the owner, reconcile, and monitor to prove re-grants stop.

## 20. Final Checklist and Key Takeaways

| Stage | Acceptance Question |
|---|---|
| **Identify** | Subject, owner, JML state, and grant source verified? |
| **Inventory** | Direct, inherited, local, token, PAM, and workload grants checked? |
| **Desired state** | Valid RBAC/ABAC policies, SoD, approvals, and expiries evaluated? |
| **Risk** | Data sensitivity, privileges, SoD, and production impact classified? |
| **Decision** | Authorized owner confirmed revoke/retain/exception? |
| **Plan** | Revocation order, dependencies, and verify/mis-revoke recovery ready? |
| **Apply** | Executed at right target/source without overwriting newer lifecycles? |
| **Verify** | Both actual **and** effective access inspected? |
| **Closure** | Audit, evidence, re-grant monitoring, and exception owners complete? |

**Excessive privileges are thoroughly resolved when real effective access aligns with job duties, lifecycle state, and authoritative decisions.** Operators must examine every grant path rather than stopping at IdP groups; revoke old rights on Mover, block leftover access on Leaver, govern service/privileged identities, and verify each application post-change. Consistent reconciliation and evidence closure transform least privilege into an operational, measurable, and auditable IAM operations workflow.
