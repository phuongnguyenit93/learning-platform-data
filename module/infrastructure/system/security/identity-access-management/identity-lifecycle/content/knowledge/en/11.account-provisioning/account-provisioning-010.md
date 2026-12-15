# Account Reconciliation in Account Provisioning

> **Chapter: Account provisioning.** **Account reconciliation** is the process of identifying, comparing, and resolving discrepancies between **account and access states required by policy** and **actual states in target systems**. It detects missing accounts, orphaned accounts, excess permissions, sync errors, and residual access across Joiner–Mover–Leaver. Reconciliation is a continuous control loop, not merely an API check right after provisioning.

## Learning Objectives

After this lesson, you can:

1. Distinguish **provisioning**, **reconciliation**, **access review**, and **authentication**, as well as the three states **desired**, **observed**, and **verified**.
2. Build an account inventory with stable identifiers and mappings from HR/authoritative sources through IAM and IdP to target applications.
3. Compare accounts, activation states, groups, roles, direct permissions, data scopes, and non-SSO access paths.
4. Design reconciliation along **Joiner–Mover–Leaver**, prioritizing revocation on Leaver and preventing stale permissions from being re-granted.
5. Resolve discrepancies safely via controlled retries, idempotency, risk classification, approvals, and outcome verification.
6. Apply IdP, SCIM, RBAC/ABAC, auditing, and operational metrics to reduce **residual access**.

## 1. What Is Account Reconciliation?

When an employee joins a company, an IAM workflow may create a User in the IdP, add them to groups, and dispatch SCIM commands to applications. When they transfer positions, the system must recalculate permissions. When they leave, the system must terminate access. Yet those commands can time out, be misconfigured, be manually overridden, or fail to cover pre-existing accounts.

**Provisioning** executes creating, modifying, disabling, or revoking accounts and permissions. **Reconciliation** inspects reality, finds drift from desired state, and decides next remediation steps.

Example:

- HR reports employee **Lan** transferred from support to accounting.
- IAM computes Lan **no longer** needs the `SupportAgent` role and **needs** `FinanceViewer`.
- The IdP updated groups accurately; CRM still retains `SupportAgent` due to a failed connector.
- Reconciliation detects the excess role in CRM and triggers revocation; afterward, it **reads back from CRM** to confirm the permission is truly gone.

Trusting a "workflow succeeded" message alone lets excess permissions linger for weeks. Reconciliation bridges the gap between **commands sent** and **actual outcomes**.

### Concepts That Must Be Separated

| Concept | Question Answered | Output |
| --- | --- | --- |
| **Provisioning** | What changes must the system execute? | Commands to create, update, disable Users/Groups/permissions. |
| **Reconciliation** | Does current target state match policy and requested changes? | Discrepancies, root causes, remediation actions, and readback evidence. |
| **Access certification / review** | Does the owner or manager confirm this person still needs the access? | Business decision, revocation, or approved exception. |
| **Authentication** | Does the signing-in person prove control of the authenticator? | Authentication outcome, session, token. |
| **Authorization** | Is the subject allowed to act on the resource under current conditions? | Allow/deny decision at application/API. |
| **Identity correlation** | To which IAM identity does a target-application account belong? | Justified linkage, or a case needing investigation. |

Account reconciliation **does not replace** access certification: technical checks can prove Lan holds `FinanceViewer`, yet whether that role remains needed for her job belongs to policies and authorized owners.

## 2. Desired State, Observed State, and Verified State

The core reconciliation model has three layers:

1. **Desired state:** accounts and permissions a user is **permitted and required to have**, derived from HR/contract sources, JML events, RBAC/ABAC policies, approvals, and active exceptions.
2. **Observed state:** accounts and permissions **currently reported by the target system**, collected via SCIM/APIs, directories, IAM connectors, controlled exports, or other authorized methods.
3. **Verified state:** observation results that are fresh and reliable enough to affirm necessary control conditions are met, after accounting for API scope, latency, indirect permissions, sessions, and non-observed access paths.

**A `200 OK` response from an update command is not a readback.** It typically only indicates the server accepted or processed the request per API contract; verification requires reading actual state and accurately understanding system semantics.

### Discrepancy Examples

| Object | Desired | Observed | Preliminary Conclusion |
| --- | --- | --- | --- |
| Lan's IdP User | ENABLED | ENABLED | Matches at the IdP account layer. |
| FinanceViewer role in ERP | Present, unit B scope | Absent | Missing valid permission; may disrupt work. |
| SupportAgent role in CRM | Absent | Still present | Excess permission post-Mover; prioritize by risk. |
| Personal API token in Git | Absent post-Leaver | Still active | Residual access; must revoke and verify separately. |
| SaaS X account | Absent (unapproved) | Account found with unclear owner | Needs identity verification; do not hastily delete by mistake. |

**Unknown** state must remain distinct from **absent**. If a target API errors or pagination fails mid-scan, we **do not know** whether the account exists; never conclude the account was deleted.

### Reconciling Across Dimensions and Scope

Do not compare only an active flag:

| Comparison Dimension | Example | Risk If Skipped |
| --- | --- | --- |
| **Account existence** | Git User present/absent. | Orphaned accounts or missing needed work accounts. |
| **Status** | Enabled, disabled, suspended. | Account can still sign in post-Leaver. |
| **Groups and roles** | Member of SupportAgent, GitMaintainer. | Excess or missing role-based permissions. |
| **Direct permissions** | Repository ACLs, database grants. | Permissions outside IdP groups go unrevoked. |
| **Scope** | Tenant, department, project, assigned data. | Cross-tenant data reads despite valid role. |
| **Duration and exceptions** | Expired JIT admin, 30-day project access. | Temporary rights become permanent. |
| **Sessions and credentials** | PATs, API keys, SSH keys, sessions. | User locked yet old tokens/credentials still work. |
| **Owner and source** | Human identity, service owner, source system. | Unclear accountability or mistaken revocation. |

Dimensions cannot always be read via the same API. If SCIM returns only accounts and Groups, inspecting local ACLs or PATs may require application admin APIs or separate inventory processes.

## 3. Dataset Needed to Reconcile the Right Person

The first prerequisite for a meaningful diff is knowing **which account belongs to which identity**. One person may hold accounts across IdP, email, CRM, Git, ERP, or cloud; one account may share a name with another person.

### Mapping Model

~~~mermaid
flowchart LR
    HR["Authoritative source<br/>HR / contracts / service registry"] --> IAM["IAM Identity<br/>identityId + lifecycle state"]
    IAM --> IDP["IdP User<br/>idpUserId"]
    IAM --> CRM["CRM Account<br/>crmAccountId"]
    IAM --> GIT["Git Account<br/>gitAccountId"]
    IAM --> SAAS["SaaS Account<br/>scim User id"]
    IAM --> D["Desired entitlements<br/>policy + approval"]
    IDP --> O["Observed inventory"]
    CRM --> O
    GIT --> O
    SAAS --> O
    D --> R["Reconciliation engine"]
    O --> R
    R --> A["Diff, remediate, verify<br/>and audit"]
~~~

Minimum data fields:

| Data Field | Meaning | Notes |
| --- | --- | --- |
| **identityId** | Durable identifier within IAM. | Not identical to username or email. |
| **sourceAuthority + sourcePersonId** | Key issued by authoritative source. | Must be namespaced; numeric IDs can collide across sources. |
| **targetSystem + tenant** | Target and management scope of account. | User IDs may be unique only within one tenant. |
| **localAccountId** | Account ID issued by target system. | Prefer for querying/writing over display-name lookups. |
| **externalId/correlationKey** | Provisioning linkage key if target supports. | Verify ownership, uniqueness, and mapping reliability. |
| **owner** | Person/group accountable for account or service. | Mandatory for exceptions/machine accounts. |
| **desiredEntitlements** | Approved groups, roles, scopes, time limits. | Must carry policy source and version. |
| **observedEntitlements** | Actual permissions returned by target. | Record scan timestamp, completeness, and API used. |
| **lastReconciledAt** | Most recent read and verification timestamp. | Overly stale snapshots must be flagged stale, not current. |

**Do not match accounts solely by email or displayName.** Emails can change/recycle; names can collide. If linkage keys conflict, route through an identity resolution case with evidence. Never assign an ownerless admin account to a random person merely to clear an alert.

### Example Internal Reconciliation Record

Illustrative JSON for an IAM system, **not a SCIM schema**:

~~~json
{
  "identityId": "ID-LAN-104",
  "sourceKey": "HRIS:EMP-104",
  "target": {
    "system": "CRM",
    "tenant": "tenant-b",
    "localAccountId": "crm-u-509"
  },
  "desired": {
    "accountState": "ENABLED",
    "roles": [],
    "effectiveAt": "2026-12-01T08:00:00+07:00",
    "policyVersion": "iam-roles-v7"
  },
  "observed": {
    "accountState": "ENABLED",
    "roles": ["SupportAgent"],
    "observedAt": "2026-12-01T08:05:00+07:00"
  },
  "diff": ["UNEXPECTED_ROLE"],
  "reconciliationState": "ACTION_REQUIRED"
}
~~~

In this case, this JSON alone cannot guarantee Lan lacks other tokens or local ACLs. The engine must know scan data is complete and capable of verifying relevant permission dimensions.

## 4. Data Sources and Result Reliability

**Desired state** must be computed from authoritative data, not copied from a broken current state. **Observed state** must be read from the target system or a controlled inventory source, not inferred from commands a connector previously sent.

| Source | Provides | Cannot Independently Prove |
| --- | --- | --- |
| **HRIS/HCM / contract system** | Work relationship, effective dates, department, manager/sponsor. | SaaS accounts locked and tokens revoked. |
| **IAM/IGA** | `identityId`, mappings, access decisions, requests, approvals, exceptions. | Target applied access merely because workflow logged `SUCCESS`. |
| **IdP/directory** | Users, groups, authentication state, and managed attributes. | Local ACLs inside every app and all sessions. |
| **SCIM service provider** | Users/Groups per schema and implementation capability. | All business roles, PATs, and sessions outside SCIM. |
| **Application admin API** | Roles, ACLs, licenses, project data, or tokens per app. | Access paths not enumerated by the API. |
| **PAM/cloud IAM** | Privileged sessions, roles, policies, and admin grant paths. | All enterprise accounts if not yet integrated. |
| **Audit/telemetry** | Permission usage activity and anomalous access signals. | That an unused right is unneeded. |

### Snapshots, Deltas, and Checkpoints

Two ways to gather state:

- **Full reconciliation:** reads all accounts/entitlements in management scope to find drift, missed accounts, and lingering errors. More expensive yet essential when data changes out of band or events drop.
- **Incremental reconciliation:** reads only changes after a checkpoint/event, enabling fast reaction and lower load. Must detect missed events, bad checkpoints, or lag.

Combine **event-driven checks** right after Joiner/Mover/Leaver with **risk-scheduled full scans**. Inventory completeness depends on pagination, API limits, tenants, filters, connector read permissions, and scan timing; incomplete scans must be marked **INCOMPLETE**, never replacing a prior full snapshot with an empty list.

### Eventual Consistency

After updating SCIM or a directory, application state may lag due to caches, queues, or **eventual consistency**. Not every discrepancy appearing for a few seconds is a permanent failure.

A reconciliation engine needs to:

1. Record command send time and target-published/measured lag windows.
2. Set state to **PENDING_VERIFICATION** during valid wait windows.
3. Retry readback within reasonable bounds; separate API errors from genuinely wrong data.
4. Route overdue discrepancies to owners, prioritizing excess access after Leaver.
5. Never extend wait windows indefinitely to mask residual access.

## 5. Reconciliation in Joiner–Mover–Leaver

Every lifecycle event must trigger a **recalculated desired state**, not just isolated group add/remove commands.

| Event | Desired Account State | Discrepancies to Watch | Response |
| --- | --- | --- | --- |
| **Joiner** | Valid identity; needed accounts created/activated on date; minimal baseline rights. | Missing account, early activation, mis-assigned person, or default admin rights. | Check source/proofing, fix provisioning, restrict activation. |
| **Mover** | Keep valid account yet recalculate roles, groups, tenants, and scope. | Old rights remain, new rights missing, SoD violation. | Remove old rights, grant approved new rights, verify full effective access. |
| **Leaver** | No out-of-policy access paths; accounts and credentials disabled/revoked. | Local account still active, unexpired tokens, nested groups, or unrevoked PATs. | Prioritize locking, revocation, compensating controls, and per-target readback. |
| **Rehire** | Justified identity re-linking; grant access for new job. | Reopening old account with admin/accumulated rights. | Identity resolution and proofing as needed; do not auto-restore old rights. |
| **Contract extension** | Continue access per new contract, duration, and approval. | Expired rights or unapproved extension. | Verify source event, update duration, and revocation schedule. |

### Joiner: Right-Sized Access, Right Time

Immediate post-provisioning reconciliation must check:

- Was the target account created for the **exact right person**?
- Is the user blocked from activation before effective date if policy forbids it?
- Are only job-needed baseline groups, roles, and rights present, with no default admin rights?
- Are mandatory apps ready, with failing targets clearly in pending/failure states?

**IdP having a User** does not mean every app has an account or the right permissions. Per-system reconciliation separates partial success from actual completion.

### Mover: Addressing Privilege Accumulation

For example, Lan transfers from support to accounting. Reconciliation must detect and remove `SupportAgent` in CRM, retain still-valid common rights, and check whether `FinanceViewer` in ERP has the right scope.

If IAM only sends "add FinanceViewer" and reads back only the new role, **residual access** from the old group is missed. Hence compute the **entire desired permission set** and also check permissions that ought to have been removed.

### Leaver: Prioritizing Zero Access

Leaver's goal is not merely flipping `active=false`. Each target requires evaluating login paths, sessions/tokens, groups, and admin accounts.

**Crucially:** if an old Joiner or Mover job is retried after Leaver, it must not reopen access. Every account-granting or enabling action must check **latest lifecycle state and version** prior to execution.

### Residual Access Is More Than Group Membership

A departed employee may be absent from IdP groups yet retain:

- Internal accounts unlinked to SSO.
- Already signed-in SaaS sessions.
- Unexpired self-contained access tokens.
- Personal PATs, API keys, SSH keys, or client certificates.
- Direct ACL permissions on repositories or databases.
- Another unmapped admin account.

These paths require separate inventory and revocation. SCIM does not automatically revoke all sessions/tokens; ID tokens or logout notices do not replace per-system verification.

## 6. End-to-End Reconciliation Process

~~~mermaid
flowchart TD
    T["JML event or scan schedule"] --> D["Compute desired state<br/>HR + policies + approvals"]
    D --> O["Read observed state<br/>IdP, SCIM, app API, PAM"]
    O --> C{"Observed data<br/>complete and trusted?"}
    C -->|No| U["INCOMPLETE / UNKNOWN<br/>retry, alert, do not delete blindly"]
    C -->|Yes| I["Correlate identity ↔ account<br/>verify namespace/tenant"]
    I --> E{"Mapping confident?"}
    E -->|No| M["MANUAL_REVIEW<br/>prevent modifying wrong person"]
    E -->|Yes| F["Diff account, role, scope,<br/>credential, and validity"]
    F --> K{"Discrepancy type?"}
    K -->|Matches| V["VERIFIED<br/>store evidence"]
    K -->|Missing valid access| P["Provision per policy<br/>approve when needed"]
    K -->|Excess / residual access| R["Revoke / disable<br/>prioritize by risk"]
    P --> Q["Readback and check result"]
    R --> Q
    Q --> Z{"Right state?"}
    Z -->|Yes| V
    Z -->|Not yet| X["PARTIAL_FAILURE<br/>retry / escalation / owner"]
~~~

### Step 1 — Define Scope and Ownership

Select sources, target systems, tenants, identity types, and checked permission dimensions. Separate **IAM-managed resources** from local permissions managed by application owners. If reconciliation calls for changing data outside managed scope, route to the proper owner and approval workflow instead of deleting arbitrarily.

### Step 2 — Compute Current Desired State

Pull HR/contract status, job roles, ABAC attributes, approved requests, SoD, and exception deadlines. An **effective Leaver** must block re-grant commands even if jobs sit in old queues. Exceptions belong in desired state only with an owner, justification, scope, and expiry.

### Step 3 — Collect Timestamped Observed State

Call APIs with sufficient read permissions, paginate through all results, and persist versions/checkpoints if supported. Record **observedAt**, scan completeness, and per-source errors. Do not treat stale cache data as a current snapshot.

### Step 4 — Normalize and Correlate Accounts

Normalize group/role names per governed mappings; identify accounts by **local ID, source key, and tenant**, avoiding email-based inference. Check conflicts and duplicate accounts. When uncertain, open a review case rather than attaching an account to the wrong person.

### Step 5 — Diff and Assess Impact

Compare account existence/status, memberships, roles, scopes, expirations, credentials, and login controls. Classify:

- **MATCH:** sufficient evidence that scoped dimensions match.
- **MISSING_ACCOUNT / MISSING_ENTITLEMENT:** missing valid account or permission.
- **UNEXPECTED_ACCOUNT / UNEXPECTED_ENTITLEMENT:** excess account or permission.
- **STATE_MISMATCH:** account should be disabled yet is enabled, or vice versa.
- **IDENTITY_CONFLICT:** ambiguous account link, duplicates, or signs of person mismatch.
- **OBSERVATION_INCOMPLETE:** insufficient data to conclude.

### Step 6 — Controlled Remediation

For low-risk drift within IAM-managed scope and clear policies, auto-remediation may apply. For data deletion, privileged accounts, identity conflicts, shared credentials, or cross-owner changes, require appropriate review.

**Revoking excess rights** and **granting missing rights** carry distinct risk levels. Never auto-grant privileges just because they appear "missing" if unapproved; nor leave dangerous rights indefinitely just because an API rejected revocation.

### Step 7 — Verify, Audit, and Track Drift

After changing, re-query the target system, compare against latest desired state, and verify the account or entitlement. If mismatched, set **PENDING_VERIFICATION** or **PARTIAL_FAILURE**, raise alerts, retry within bounds, and assign an owner. Logs must prove **what changed, why, by whom, when, and how it was verified**.

## 7. Implementing Reconciliation via SCIM and IdP

**SCIM 2.0 (System for Cross-domain Identity Management)** provides a User/Group model and API for account management. It is a useful observation source if the target app supports the needed queries.

### Reading Users by Identifier and Filter

Illustrative HTTP example; endpoints/filter capabilities depend on service provider:

~~~http
GET /scim/v2/Users?filter=externalId%20eq%20%22EMP-104%22 HTTP/1.1
Accept: application/scim+json
Authorization: Bearer [REDACTED]
~~~

A simple User response might contain:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "id": "scim-u-509",
  "externalId": "EMP-104",
  "userName": "lan@example.org",
  "active": true
}
~~~

Notes:

- **id** is the resource ID issued by the SCIM service provider; use as target key when updating that exact User.
- **externalId** is supplied by the provisioning client to link with the source. Verify reliability, uniqueness, and tenant scope—never assume all apps use it identically.
- **userName** may change per configuration; never use email/username as sole proof when linking accounts.
- **active** reflects account status per service provider implementation, not proving all access tokens, sessions, and business permissions are revoked.

For full User/Group scans, handle **ListResponse**, pagination (e.g., `startIndex`/`count`), totals, and provider-published limits. Never skip records beyond page one or conclude "account absent" when queries are denied or time out.

### Reconciling Group Memberships and Roles

SCIM supports Group resources, yet **apps may enforce permissions via roles or ACLs outside Groups**. Reconciliation must map sources:

| Permission Source | Where to Observe? | Drift Example |
| --- | --- | --- |
| IdP groups | IdP/directory | Lan left `SupportAgent` yet holds an indirect group. |
| SCIM Group | SCIM service provider | Lan remains a member of `CRM-Support`. |
| Application role | App admin API | `BillingAdmin` role assigned directly outside SCIM. |
| Cloud IAM policy | Cloud permissions API | Wildcard rights on old project unremoved. |
| Data-level permission | Resource API / policy engine | Lan can read another tenant's data despite valid role. |

Reconciling SCIM groups does not equal confirming **effective permissions** across all APIs. To prove access is revoked, understand the app's authorization model and verify at the right enforcement points.

### Updating Targets Only Once Exact User Is Verified

Example SCIM PatchOp to disable an account post-Leaver, applied only once **exact local User ID is resolved** and supported by the service provider:

~~~http
PATCH /scim/v2/Users/scim-u-509 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer [REDACTED]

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
~~~

Afterward, **GET/read back** the target account and inspect non-SCIM access channels. Never use the PATCH response as sole proof that the user lost all access.

## 8. Reconciliation Algorithm and Execution Safety

The pseudocode below illustrates a **reconcile loop** architecture, not production-ready code:

~~~text
reconcileAccount(identityId, targetId):
    identity = loadIdentity(identityId)
    latest = loadAuthoritativeLifecycle(identity.sourceKey)
    desired = calculateDesiredState(identity, latest, policies, approvals)

    snapshot = readTargetSnapshot(targetId, withPagination=true)
    if not snapshot.complete or snapshot.stale:
        recordUnknown(identityId, targetId, snapshot.reason)
        scheduleSafeRetry()
        return OBSERVATION_INCOMPLETE

    account = correlateByTrustedKeys(
        identityId,
        targetId,
        snapshot,
        tenantNamespace
    )
    if account.isAmbiguous:
        openIdentityResolutionCase(identityId, targetId)
        return MANUAL_REVIEW

    differences = diff(desired, account.observedState)
    decisions = classifyByRiskAndOwnership(differences)

    for each decision in decisions:
        if decision.requiresApproval:
            createApprovalCase(decision)
            continue
        if decision.actionIsGrant:
            assert noEffectiveLeaver(latest)
            assert policyAndApprovalStillValid(identity)
        applyIdempotently(decision, expectedVersion=latest.version)

    verified = readBackAndCheckCurrentDesiredState(identityId, targetId)
    recordAudit(identityId, targetId, differences, decisions, verified)

    if verified.allRequiredChecksPass:
        return VERIFIED
    return PARTIAL_FAILURE
~~~

### Why Re-Read Desired State Before Granting Access?

In asynchronous systems:

1. Joiner queues a task to grant `DeveloperReader`.
2. HR emits Mover to another department or an effective Leaver.
3. The old task retries after a timeout.

If the retry still grants using the old snapshot, invalid access could be restored. Thus jobs carry **source version/correlation ID**, grant actions check **current** state, and writes may use compare-and-set, concurrency locks, or fencing tokens depending on architecture. Effective Leaver must block out-of-policy re-grants.

### Idempotency and Partial Failure

A reconciliation pass may execute multiple operations across systems lacking atomic transactions. The process requires:

- **Idempotency:** repeated commands do not create new accounts or duplicate roles; use stable task keys and mappings.
- **Controlled checkpoints:** mark a batch processed only when data and results meet criteria; support resume.
- **Bounded backoff retries:** distinguish timeouts/rate limits from data/policy errors unsuited to auto-retry.
- **Readback:** when unsure whether PATCH/POST succeeded, query back before resending.
- **Per-target status:** persist per target, never swallowing errors merely because IdP updated.
- **Compensation:** if undoing changes, touch only resources/rights the system truly owns and knows exact prior state for.

Never automatically delete an account merely because it appears in `observed` but not `desired`: it could belong to someone else, be governed by another system, or be mis-mapped. Check owner, source, and modification authority.

## 9. Types of Drift and How to Handle Them

| Drift Type | Symptoms | Priority Handling |
| --- | --- | --- |
| **Orphan account** | Active account without valid identity/owner. | Investigate source, tenant, and user; contain risk, assign owner, or revoke per authority. |
| **Missing account** | Valid Joiner yet mandatory app lacks User. | Check events, mappings, and provisioning; create right account if eligible. |
| **Duplicate account** | Multiple Users in same target apparently for one identity. | Review using stable keys; never merge/delete solely by name/email. |
| **Excess privilege** | Direct roles/ACLs beyond desired; unapproved rights. | Prioritize revoking by risk; check SoD and owner. |
| **Missing entitlement** | Valid role absent at target. | Verify current need/approval before granting. |
| **Stale group** | Old group memberships post-Mover. | Recalculate full permissions and revoke at IdP/app. |
| **Leaver residual access** | Account disabled yet tokens, PATs, or sessions work. | Block/revoke paths per target features; log residual window and compensating controls. |
| **Unmanaged local admin** | Admin account unlinked to IAM identity. | Investigate owner, bring under governance, or handle per privilege policy. |
| **Service identity drift** | Workload retired yet credentials/roles remain. | Check registry, owner, trust policy; revoke when service ends. |
| **Observation gap** | API error, missing pagination, insufficient connector read rights. | Restore observation; do not conclude absent or verified. |
| **Unauthorized manual change** | Admin edits roles directly in SaaS out of band. | Check change source, risk, SoD; remediate and audit. |

### Direct vs. Inherited Permissions

A permission can originate from:

- Direct role assignment to User.
- Subgroups inside larger groups, or inherited roles.
- ACLs on individual resources.
- ABAC conditions based on department, tenant, ownership, or session state.
- Temporary privileged sessions via PAM.

Reading only directly assigned roles can underestimate effective permissions or miss indirect grants. Model how each product **computes effective permissions**, and document which layers were verified.

## 10. Reconciling Service Accounts and Workloads

Machine accounts generally lack direct HR events, yet still carry lifecycle and residual-access risks. A job may be retired or change owners while tokens still run, service principals hold production access, or trust relationships still accept old workloads.

Workload reconciliation should inspect:

| Component | Desired State | Observed Checks |
| --- | --- | --- |
| **Workload registry** | Service approved, has technical/business owner. | Does actual service principal have an owner and purpose? |
| **Deployment/environment** | Workload runs only in approved environments. | Namespaces, cloud projects, clusters, and trust bindings. |
| **Permissions** | Only required APIs/resources/actions. | Roles, policies, wildcards, or inherited rights. |
| **Credentials** | Prefer short-lived tokens/certs and policy-compliant secret management. | Long-lived secrets, ownerless or unrotated credentials. |
| **Decommission** | No identities/credentials when service retires. | Accounts, keys, and trust relationships remaining or still used. |

If the employee owning a service leaves, **do not mechanically delete a service account serving a valid system**. Identify a new owner, strip known personal credentials, rotate secrets, and reconcile machine rights. Only when the workload is decommissioned should the machine identity be revoked per procedure.

## 11. Auditing and Reconciliation Quality Metrics

### Required Audit Evidence

A reconciliation run should answer:

1. **Which identity, account, and tenant** were reviewed? What is the linkage basis?
2. From which source, version, roles/approvals, and effective time was **desired state** computed?
3. From which API, at what time, and how completely was **observed state** read?
4. **Which diffs** were found? Risk level, accountable handler, and remediation rationale?
5. **Who/what** executed commands, what were API outcomes, any retries or exceptions?
6. What did **readback** prove, and where is evidence missing across account, role, token, or session layers?
7. Do **remaining errors** have owners, deadlines, compensating controls, and appropriate alerts?

Internal log example, not a standard schema:

~~~json
{
  "runId": "recon-20261201-001",
  "identityId": "ID-LAN-104",
  "sourceKey": "HRIS:EMP-104",
  "sourceVersion": 51,
  "target": "CRM",
  "tenant": "tenant-b",
  "localAccountId": "crm-u-509",
  "observation": {
    "capturedAt": "2026-12-01T08:05:00+07:00",
    "complete": true
  },
  "differences": [
    {"type": "UNEXPECTED_ROLE", "value": "SupportAgent"}
  ],
  "action": "REMOVE_ROLE",
  "result": "VERIFIED",
  "verifiedAt": "2026-12-01T08:06:10+07:00",
  "correlationId": "move-104-v51"
}
~~~

Protect read access, integrity, and retention of logs. Never store passwords, secrets, private keys, intact access tokens, or personal data unnecessary for auditing. Permission-reading APIs can be highly sensitive and must be access-controlled like write APIs.

### Operational Metrics

| Metric | Use | Notes |
| --- | --- | --- |
| **Reconciliation coverage** | Share of scoped accounts/targets with trusted inventory. | Do not equate "API connected" with scanning all accounts and rights. |
| **Drift rate** | Accounts/entitlements differing from desired state per period. | Segment by excess, missing, and app type. |
| **Residual access after Leaver** | Access paths remaining past termination cutoff. | Prioritize privileged rights, sensitive data, and non-SSO channels. |
| **Time to detect / remediate** | Latency to detect and resolve drift. | Measure against event effective time, not just batch run time. |
| **Orphan/duplicate account count** | Quality of identity mapping and ownership. | Verify before fixing to avoid wrong lockouts. |
| **Partial failure rate** | Share of drift-remediation syncs incomplete. | Record outcomes per system and cause. |
| **Unverified / incomplete scan rate** | Share of results lacking data to conclude. | Monitor retries, connector rights, and pagination errors. |
| **Exception overdue** | Overdue unresolved exceptions and drift. | Ensure clear accountability and deadlines. |
| **Unauthorized change recurrence** | Frequency of out-of-band edited rights reappearing. | Fix root cause instead of endlessly overwriting. |

Set scan cadences and priorities based on risk. Privileged accounts or sensitive data access generally need more frequent observation and faster remediation than low-sensitivity accounts. Never apply a single SLA threshold across all systems.

## 12. Practical Scenarios

### Scenario A — Mover Retaining Old Permissions

**Context:** Lan transfers from support to accounting. IdP dropped `SupportAgent`; CRM retains directly assigned `SupportAgent` role.

**Question:** If reconciling only IdP groups, what conclusion would be wrong?

**Hint:** One could conclude old rights were revoked while CRM still allows the direct role. Read CRM roles/ACLs, compare with desired state, revoke via authoritative channel, and read back.

### Scenario B — Leaver with Valid Tokens

**Context:** Both IdP and SCIM report Minh's account disabled, yet a Git PAT is still used past termination time.

**Question:** Can Leaver be marked fully `VERIFIED`?

**Hint:** Not yet. SCIM and IdP do not prove all tokens/sessions were revoked. Inventory PATs, use dedicated revocation mechanisms, check ongoing usage, and record expiry or compensating controls.

### Scenario C — Scan Returns Empty List

**Context:** A SaaS scan returns an empty first page due to restricted API permissions; the batch logs "no residual accounts".

**Question:** Where is the reasoning flaw?

**Hint:** Incomplete or permission-denied scan responses are not proof of absent accounts. Detect incomplete results, API/pagination/tenant errors, and never mark such results verified.

### Scenario D — Unknown Account Sharing Email

**Context:** SaaS reports an account using the same email as a departed employee, yet lacks an `identityId` mapping and may belong to another tenant.

**Question:** Should the account be disabled immediately?

**Hint:** Do not infer solely from email. Verify tenant, local account ID, creation source, and owner; apply risk/authority-appropriate controls to actual Leaver access paths to avoid wrongful lockouts.

### Scenario E — Fixed Permission Reappears Automatically

**Context:** Reconciliation deletes an out-of-policy admin role, yet another sync adds it back hourly.

**Question:** Why does repeated auto-deletion fail to solve the issue?

**Hint:** At least two conflicting permission sources or an out-of-band grant mechanism exists. Define **field ownership** and source of authority, fix the re-granting cause, and check approvals, SoD, and audits.

### Scenario F — Ownerless Service Account

**Context:** A service owner leaves; a backup job account keeps running with broad database rights.

**Question:** What should reconciliation do to stay safe without breaking backups?

**Hint:** Verify the workload is still needed, transfer to a valid owner, scope down permissions to function, rotate credentials, and inspect the job. If the service is retired, revoke trust/account after verifying dependencies.

## 13. Self-Check Questions

**1. An API returns success when sending a group-removal request. Does this prove access is gone?**

Not necessarily. Read back groups/roles at the target, considering inherited rights and independent access paths.

**2. Why can desired state not simply be copied from observed state?**

Observed may hold wrong rights, excess rights, or ownerless accounts. Desired must derive from source events, policies, approvals, and valid exceptions.

**3. When a scan API fails, how should observed state be interpreted?**

**UNKNOWN/INCOMPLETE**, not no accounts or no permissions.

**4. On Mover, should reconciliation check only new roles or old roles too?**

Compare the **entire desired permission set** to identify both missing rights and accumulated no-longer-valid rights.

**5. Can email serve as the sole key matching HR Users to SaaS accounts?**

No. Emails can change, collide, or be recycled; stable source keys, local IDs, namespace/tenant, and reliable resolution steps are needed.

**6. Leaver has taken effect, yet an old Joiner job retries. What must happen?**

Block re-granting based on current authoritative state and version, revoke any wrongly created access paths, and verify via readback.

**7. Why must service accounts also be reconciled?**

Machine identities can retain overly broad rights or linger after workloads stop, despite lacking HR events. Owners, authoritative sources, permission scopes, and dedicated revocation workflows are required.

## Key Takeaways

- **Account reconciliation** compares **desired state** against **observed state**, resolves drift, and asserts success only for portions **verified with proper evidence**.
- Link identities to accounts using **stable identifiers, local account IDs, and namespaces/tenants**, never inferring solely from names/emails.
- **Joiner** verifies right accounts and baseline rights; **Mover** removes old rights and updates new ones; **Leaver** verifies no out-of-policy access paths remain.
- **IdP/SSO/SCIM** support authentication and provisioning yet do not independently reveal all roles, ACLs, tokens, sessions, or credentials across every application.
- **Idempotency, authoritative data sources, latest JML state, completeness checks, bounded retries, and readbacks** prevent wrong grants, missed accounts, and re-opening revoked access.
- **Least privilege, RBAC/ABAC, clear ownership, auditing, and risk measurement** turn reconciliation into a continuous mechanism for reducing residual access.
