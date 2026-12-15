# Remediating Orphan Accounts in IAM: Identification, Owner Verification, and Safe Revocation

## 1. What Is an Orphan Account and Why Must It Be Addressed?

An **orphan account** is an account existing in a system that **can no longer be linked to a valid subject, sponsor, or owner** according to authoritative sources at inspection time. The account may remain enabled and retain permissions, credentials, active sessions, or separate access paths. Not knowing who is accountable for an account constitutes an identity governance risk, even without observed anomalous activity.

Within the **IAM operations** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, the goal is operating the **Joiner–Mover–Leaver (JML)** identity lifecycle: verifying new personnel, creating accounts and granting accurate permissions, adjusting/revoking upon role shifts, blocking access at departure, and reducing **residual access**. Remediating orphan accounts connects **Identity Provider (IdP), SSO, SCIM, RBAC/ABAC, service accounts, PAM, auditing**, and systems not centrally integrated.

An account becomes orphaned when an employee leaves and an app misses the deprovisioning event, a contractor loses their sponsor, a manually created account lacks an owner record, a local account is unlinked from an IdP identity, a service key stays active after workload retirement, or identifier changes break mappings.

However, **lacking an HR record does not automatically mean an orphan account should be deleted immediately**. Service accounts, managed emergency accounts, B2B partners, external guests, and technical identities can be legitimate without a matching HR row. Operators must verify **account type, authoritative source, and true ownership** before making changes.

**Lesson objectives:** detect accurately, avoid false positives on valid accounts, prioritize blocking risky paths, restore ownership links where proper, disable/revoke unneeded accounts, and verify all target permissions.

**Expected outcomes:**

1. Distinguish orphan accounts, dormant accounts, disabled accounts, stale entitlements, and not-yet-provisioned accounts.
2. Aggregate IdP/SCIM/app inventories, HR/contractor data, and workload owners to spot drift.
3. Verify account mappings using persistent IDs instead of matching arbitrarily by email/name.
4. Apply triage, containment, owner verification, retain/relink/transfer/disable decisions, and post-verification workflows.
5. Handle Joiners, Movers, Leavers, guests, privileged accounts, service accounts, and SCIM failures.
6. Measure, audit, and prevent accounts from becoming orphaned again.

> **Note:** The steps below form a reference runbook, not direct account-deletion commands. Data retention rules, pre-deletion disablement periods, approvers, and priorities must follow organizational policy and system capabilities.

## 2. Distinguishing Easily Confused Account States

| State | Nature | Potentially Still Valid? | Initial Action |
|---|---|---|---|
| **Orphan account** | No valid subject/owner/sponsor identifiable or link to authoritative source broken | Yes, if inventory/mapping is incomplete | Verify identity, owner, source, and risk |
| **Dormant account** | Little or no activity over a period | Yes, e.g., backup or periodic tasks | Check business need, owner, and usage cycle |
| **Stale account** | Account no longer matches current lifecycle state or need | Usually needs remediation | Check JML and entitlement validity |
| **Disabled account** | Login blocked or inactive | May be retained for audit/retention | Check reason, tokens/local access, and retention |
| **Unmanaged local account** | Account not synced via IdP/SCIM | Yes, if approved and owned | Check permissions, owner, local credentials, management plan |
| **Duplicate identity/account** | One person has multiple records, or one account appears twice in inventory | Possibly due to distinct roles/tenants | Compare immutable IDs; never auto-merge |
| **Guest/B2B account** | External user account with separate sponsor, tenant, or policy | Yes | Verify sponsor, contract, expiry, and access review |
| **Workload/service identity** | Identity of a service, job, application, or machine | Yes | Locate technical/business owners, dependencies, and secrets |
| **Break-glass account** | Emergency account intentionally managed outside HR identities | Yes, if governed by dedicated policy | Route to PAM/Security; do not delete for lacking HR row |
| **Not-yet-provisioned** | Source has Joiner yet target has not created user | Not an orphan at target | Handle as provisioning failure rather than deleting |

**Orphan detection is a hypothesis requiring investigation**, not a conclusion authorizing automated deletion of every account missing an HRIS match. For example, an employee email change creates apparent drift if inventory keys on email; a just-in-time SSO account may appear only after first login.

### 2.1. Primary Risks of Orphan Accounts

- **Residual access:** departed staff, expired contractors, or unmanaged accounts retain data access.
- **Lack of accountability:** unclear who approves rights, rotates secrets, answers audits, or handles incidents.
- **Persistence footholds:** local credentials, API keys, tokens, or privileges survive outside central revocation loops.
- **SoD/least-privilege conflicts:** side accounts escape regular reviews and accumulate improper permissions.
- **Operational disruption if mishandled:** accidentally deleting active service, automation, integration, or emergency accounts.
- **Data misattribution:** app accounts linked to the wrong person when emails/usernames are reused.

## 3. Sources to Reconcile in IAM Architecture

~~~mermaid
flowchart LR
    HR[HRIS / Workforce] --> JML[JML Orchestrator]
    CONTRACT[Contractor / Sponsor] --> JML
    CATALOG[App, Workload & Owner Catalog] --> JML
    JML --> IDP[IdP / Directory]
    JML -->|SCIM / API| SAAS[SaaS / Internal Apps]
    IDP -->|OIDC / SAML SSO| SAAS
    SAAS --> LOCAL[Local accounts / grants / tokens]
    JML --> CLOUD[Cloud / Service principal / CI-CD]
    JML --> PAM[PAM / Break-glass]
    IDP --> AUDIT[Audit / SIEM]
    SAAS --> AUDIT
    CLOUD --> AUDIT
    PAM --> AUDIT
    AUDIT --> RECON[Orphan detection / Actual vs Desired]
    RECON --> JML
~~~

### 3.1. Authoritative Sources by Identity Type

| Identity Type | Common Valid Authoritative Source | Key Owner Fields |
|---|---|---|
| Employee | HRIS + JML state | Employee/person ID, manager, effective date |
| Contractor | Contract/sponsor system + JML | Contractor ID, sponsor, contract end |
| External/guest | B2B guest directory + sponsor/access owner | Guest ID, tenant, expiry, access rationale |
| Service account | Workload catalog/CMDB + owner + secret manager | Service ID, technical owner, business owner |
| Service principal/workload | Cloud/CI/CD/asset inventory + approved owner | Application ID, project, trust, service owner |
| Break-glass | PAM/Security exception registry | Privileged owner, rationale, periodic test mechanism |
| Shared/legacy account | Approved registry with owner and usage accountability | Account owner, system, expiration date, migration plan |

There is **no single** authoritative source covering all account types. HR data cannot define owners for every workload; an IdP record also does not guarantee an active employment relationship.

### 3.2. Actual State and Desired State

- **Actual state:** records across IdP, SaaS, VPN, cloud, local accounts; active/disabled status; memberships, roles, resource grants, sessions, API keys, and secrets.
- **Desired state:** the set of identities/accounts/rights **that should exist** given current lifecycle, owners, approvals, RBAC/ABAC, SoD, expiries, and policies.
- **Mapping:** trusted linkage between source subject ID and target IDs, e.g., HR person ID ↔ IdP object ID ↔ SCIM `externalId` ↔ application user ID.
- **Drift:** divergence between actual and desired—excess accounts, missing accounts, stale roles, out-of-policy active flags, or unmanaged local grants.

An unmapped account must enter **suspected orphan** state for source/mapping checks and classification. Only after verification should operators **relink, retain with owner, quarantine, disable, or delete per retention**.

## 4. Persistent Identifier Keys and Identity Mapping Traps

### 4.1. Never Use Email as Sole Proof

Emails, usernames, display names, and departments change. Emails also get recycled after departures. Linking an old account to a new hire solely by email can hand over wrong data and permissions.

**Priority order:**

1. Match **immutable subject ID** or authoritative-source ID.
2. Link managed IdP object IDs and SCIM `externalId`/target user IDs.
3. Inspect account creation timestamps, tenants, provisioning history, and approval evidence.
4. When data conflicts, escalate to authorized owners for confirmation—**never auto-merge/link**.

### 4.2. Common Mis-Mapping Scenarios

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Valid email fails to map HR | Email changed, unsynced alias, lost ID mapping | IdP history, source subject IDs, and JML events |
| Two SaaS accounts share one email | Different tenants, duplicate provisioning, rehire | Target IDs, owners, creation timestamps, app scopes |
| HR Terminated yet app active | SCIM deprovision failure, out-of-band local account | Connector logs, app actual state, and tokens/sessions |
| Account owner is departed | Service account owner never handed over | Workload catalog, dependencies, new sponsor |
| Cloud principal lacks email/HR row | Valid workload identity or shadow principal | App ID, cloud audits, service owner, policies/trusts |
| Guest lacks HR record | B2B access normally sits outside HRIS | Sponsor, contract, expiry, and access review |
| Account exists in app but missing in IdP | Local login, JIT, external federation, or bad mapping | App auth method, trust, and owner |

### 4.3. State Transitions Are Not Record Deletion

Departed personnel may require keeping **disabled accounts** to preserve audit history, data ownership, or retention duties. The goal is **eliminating all valid access paths for unauthorized subjects**, not necessarily immediately erasing personal/account data. Permanent deletion must follow retention, legal hold, privacy policies, and app dependencies.

## 5. Conditions for Detecting Orphan Accounts

### 5.1. Signals From Inventory/Reconciliation

1. Target account **active** yet unmappable to a valid subject/sponsor/owner.
2. HR subject or contractor **Terminated/Expired**, yet target account or local credentials remain active.
3. Workload/service principal holds rights while **lacking an owner**, catalog entry, or valid dependent resources.
4. Guest account past expiration date or sponsor no longer with the organization.
5. Account created manually outside provisioning flows without approvals/evidence.
6. Account holds credentials/tokens outside the catalog while retaining privileges or app access.
7. SaaS account stays active after IdP/SCIM deprovisioning, even if SSO login no longer works.
8. Duplicate identifiers or anomalous group memberships post-migration/rehire.
9. Multiple access review cycles unable to confirm owner/necessity.
10. Unowned tokens, SSH keys, or PATs persisting after the primary account is disabled.

### 5.2. Signals Insufficient on Their Own

**No recent sign-in** is insufficient to declare an orphan account. Emergency accounts, quarterly reporting accounts, or long-interval workloads are used infrequently. Likewise, **ongoing API activity** does not prove a valid owner; activity may originate from stale credentials or unauthorized actors.

### 5.3. Sample Detection Dataset

| Field | Purpose |
|---|---|
| `account_ref` and `target_system` | Pinpoints exact object at target |
| `account_type` | Human, guest, service, admin, shared/legacy |
| `subject_id` / `externalId` | Maps back to identity source |
| `owner_ref` / `sponsor_ref` | Valid owner or sponsor |
| `lifecycle_state` | Active, Pending, Suspended, Terminated, Expired |
| `created_at`, `last_activity_at` | Timeline and usage signals, never a substitute for ownership |
| `active`, `local_login_enabled` | Potentially usable authentication paths |
| `roles` / `privileged_access` | Account blast radius |
| `api_key_refs` / `token_refs` | Surviving non-SSO credentials |
| `source_version` / `last_reconcile_at` | Prevents applying stale events or outdated snapshots |
| `review_status`, `evidence_ref` | Tracks verification/exceptions and audits |

Store only **required IDs and metadata**; never place passwords, access tokens, refresh tokens, private keys, or sensitive HR details into inventories and tickets.

## 6. SOP-OA01 — Triage: Identification, Classification, and Source Verification

**Trigger:** orphan scan alert, access review, Leaver event, SCIM drift, security finding, or audit flagging an unowned account. **Owner:** IAM Operations, coordinating HR/sponsors, app owners, and Security per risk.

**Steps:**

1. **Create case:** attach `case_id`, `account_ref`, `target_system`, timestamp, detection type, reporting source, and interim owner.
2. **Confirm account exists:** read state directly at target rather than relying solely on stale exports.
3. **Classify account:** human, guest, contractor, local, shared, service, cloud principal, emergency, or unknown.
4. **Resolve subject/owner via persistent ID:** check HRIS, guest/sponsor registry, workload catalog, PAM register, and provisioning history matching the type.
5. **Check JML state:** Active, Pending, Mover, Suspended, Terminated, effective dates, and latest events.
6. **Inventory access paths:** SSO, local passwords, VPN, API keys, PATs, SSH, service principals, sessions, and tokens; also list roles/grants.
7. **Assess risk:** privileges, data write/delete rights, PII access, SoD, suspicious activity, or broad resource scope?
8. **Assign interim status:** `PENDING_OWNER_VERIFICATION` if uncertain; `CONFIRMED_ORPHAN` if evidence shows no valid subject/owner; `VALID_ACCOUNT` if owner/approval is found.
9. **Route to right confirmer:** HR/manager for employees, sponsor for guests, app owner for local accounts, platform/DevOps for workloads, PAM/SOC for admin/break-glass.
10. **Record outcome:** repair mapping, retain with owner, quarantine, or revoke; track evidence and remediation deadlines.

### 6.1. Questionnaire to Avoid False Positives

| Question | If Answer Is "Yes" |
|---|---|
| Linked to someone Active in HR/sponsor? | Investigate broken mapping and relink path |
| Service principal with production dependencies? | Locate technical/business owners before disabling |
| Guest/B2B with valid sponsor and active contract? | Check expiry/access review; do not delete arbitrarily |
| Approved break-glass account? | Route to PAM/Security, check emergency policy |
| Recent migration/rehire/rename? | Match IDs, avoid erroneous merges |
| Target keeps disabled account for audit/retention? | Check local grants/tokens without rushing deletion |
| Signs of compromise on unowned account? | Escalate to SOC, prioritize containment |

## 7. SOP-OA02 — Risk Assessment and Containment

### 7.1. Why Not Delete Immediately?

Even a genuinely orphan account may hold files, own jobs, or hold integration keys. Immediate deletion can break audit trails or live services. Conversely, indefinitely leaving active privileged accounts open is dangerous. The balanced path is **blocking invalid access capability according to risk**, preserving evidence, and continuing ownership/dependency checks.

### 7.2. Illustrative Priority Tiers

| Level | Example | Handling Direction |
|---|---|---|
| **P0** | Unowned account with high admin and signs of active abuse; Leaver still accessing critical data | Engage SOC/IAM/PAM; block access paths per response procedures |
| **P1** | Expired contractor account keeps local login/PAT; unowned broad-privilege service principal | Prioritize restricting rights/credentials, verify dependencies and owners |
| **P2** | Active SaaS account unmappable to HR, low privileges, no abuse observed | Check source, app owner, appropriate containment |
| **P3** | Already disabled account, zero usable credentials, needs only retention decision | Check evidence and retention/deletion schedule |

These are not standard SLAs. Evaluate **blast radius**, data sensitivity, credential state, Internet reachability, audit immutability, and disablement impact.

### 7.3. Containment Measures by System Capability

- **Block sign-in/disable account** at authoritative systems upon valid decision.
- **Revoke sessions/refresh tokens/API keys/PATs** or deny at resource servers/apps if non-SSO paths exist.
- **Temporarily strip privileges or deny sensitive actions** per policy without widening others' rights.
- **Time-bound quarantine:** account unusable while preserving metadata, audits, and resource ownership for investigation and retention.
- **Isolate workloads or restrict trusts** when abuse is possible, coordinating owners to limit service disruption.
- **Security monitoring:** watch for new token creation, group edits, unusual sign-ins, re-granted permissions, or data access post-block.

**Never infer from a single IdP disablement that every SaaS session or local account is invalidated.** Inspect each reachable path individually.

## 8. State Model for Handling Orphan Accounts

~~~mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> INVESTIGATING: Check identity / owner
    INVESTIGATING --> VALID_ACCOUNT: Valid owner + approval
    INVESTIGATING --> SUSPECTED_ORPHAN: Mapping or owner unclear
    INVESTIGATING --> CONFIRMED_ORPHAN: No valid owner / source
    SUSPECTED_ORPHAN --> VALID_ACCOUNT: Fix mapping / confirm sponsor
    SUSPECTED_ORPHAN --> CONFIRMED_ORPHAN: Investigation confirms
    CONFIRMED_ORPHAN --> QUARANTINED: Risk-based containment
    CONFIRMED_ORPHAN --> RETAIN_WITH_OWNER: Transfer valid owner
    QUARANTINED --> RETAIN_WITH_OWNER: Needs approved restoration
    QUARANTINED --> DISABLED_VERIFIED: Revoke access paths
    RETAIN_WITH_OWNER --> VERIFIED: Rights & owner policy-compliant
    VALID_ACCOUNT --> VERIFIED: Mapping / access accurate
    DISABLED_VERIFIED --> RETAINED_FOR_AUDIT: Hold per retention
    DISABLED_VERIFIED --> DELETION_APPROVED: Eligible to delete post-retention
    RETAINED_FOR_AUDIT --> [*]
    DELETION_APPROVED --> [*]
    VERIFIED --> [*]
~~~

Only **DELETION_APPROVED** constitutes procedural eligibility for deletion; actual deletion still depends on legal holds, data retention, ownership, and target system checks. Never use "suspected orphan" as sole grounds for an automated DELETE command.

### 8.1. Access Permitted per State

| State | Potentially Reachable? | Closure Criteria |
|---|---|---|
| `DETECTED` | Unclear | Do not close; verify |
| `SUSPECTED_ORPHAN` | Possibly | Assigned owner/deadline and risk controls |
| `VALID_ACCOUNT` | Per policy | Mapping and ownership proven |
| `CONFIRMED_ORPHAN` | Possibly | Requires retain/contain/revoke decision |
| `QUARANTINED` | Restricted per target capability | Risky access paths proven blocked |
| `RETAIN_WITH_OWNER` | Per new approval | Owner, lifecycle, expiry, least privilege verified |
| `DISABLED_VERIFIED` | No prohibited paths remain | Readback and actual access verification |
| `RETAINED_FOR_AUDIT` | No | Retention, data ownership, and audits intact |

## 9. SOP-OA03 — Verifying Subject and Repairing Account Links

**When to use:** an unmapped account appears likely valid due to renames, migrations, unsynced integrations, or incomplete owner records.

**Sequence:**

1. Gather **target account ID**, IdP object ID, SCIM `externalId` if present, account creation origin, and related provisioning/SSO events.
2. Cross-check HR/person ID, contractor ID, guest ID, workload app ID, or privileged registry per account type.
3. Inspect email/name change history, tenants, departments, rehires, or migrations; never merge two accounts solely over matching emails.
4. Check **valid approvals and ownership**: who needs the account, which resources, purpose, and duration.
5. If mapping is broken, fix **at the relationship-owning source** (IAM identity mapping, HR/guest/workload registry, or connector config) via change/approval.
6. Avoid "linking" into an unverified new subject if the old account holds private data or tokens; escalate suspected account reuse to owners/Security.
7. Rerun **idempotent** provisioning/reconciliation, verify the target account and effective access.
8. Record evidence of relinking, new owner, permission policies, event version, and application confirmation.

### 9.1. Example: Email Change Makes Account Look Orphaned

An employee changes their surname; the new email syncs to the IdP while SaaS inventory holds the old email. A scan matching on email flags the SaaS account as orphaned.

**Proper handling:** trace subject ID → IdP object ID → SCIM `externalId` → SaaS user ID. Once confirmed as the same person, fix the mapping and email attribute from the authoritative source, then verify roles and sessions. Never disable or spin up a second account merely because two email strings differ.

### 9.2. Example: Reused Email Address

An email once belonged to departed Employee A and is later reissued to Employee B. The SaaS still holds A's old record. Auto-linking by email could hand A's data/permissions to B.

**Proper handling:** check immutable IDs, creation timestamps, lifecycle history, and data ownership. Account A must follow Leaver/retention rules; B is provisioned or linked to an approved separate account. Never auto-merge contents or grants.

## 10. SOP-OA04 — Disabling and Revoking Invalid Accounts

**Trigger:** owner/source confirms account is unneeded, user departed, sponsor expired, or Security orders blocking.

**Steps:**

1. Verify **authoritative decision**, subject/target IDs, JML version, and effective time.
2. Inventory the account across IdP, directory, SSO-relying apps, SaaS SCIM, VPN, PAM, cloud, local logins, and related API/SSH keys.
3. Block login at appropriate sources and at targets holding local auth; for urgent Leavers, prioritize controllable paths even if connectors are failing.
4. Revoke sessions/refresh tokens/PATs/API keys/SSH keys or special rights **where relevant and supported**; never assume IdP disablement revokes all tokens.
5. Strip invalid entitlements: RBAC roles, ABAC policy bindings, group/direct grants, delegated access, PAM/JIT elevations.
6. Preserve data/ownership for audits, legal needs, and handovers per policy; transfer resource ownership to approved stewards rather than logging into orphan accounts.
7. Reconcile IdP–SCIM–app–cloud states and confirm zero unauthorized paths remain, including local accounts.
8. If a target fails, mark `EXCEPTION_OPEN`, assign owner and deadline, apply interim containment; never report "fully deprovisioned."
9. Following retention and legal/privacy reviews, permanently delete only with dedicated authorization, impact testing, and exact resource verification.

### 10.1. Disable vs Delete

| Action | Impact | When to Consider |
|---|---|---|
| **Disable/block sign-in** | Blocks new logins per target semantics | First risk-reduction step |
| **Revoke sessions/tokens/keys** | Blocks issued or independent paths | When invalidation beyond fresh logins is needed |
| **Remove grants/roles** | Cuts permissions at source/application | Mover, Leaver, excessive access |
| **Transfer ownership** | Reassigns custodian for data/workloads | System, file, job, application handovers |
| **Retain disabled account** | Preserves history/audit without access | Retention, legal, or dependency requirements |
| **Delete account/data** | May break references, ownership, or audits | Only post-approval and compliance checks |

## 11. Handling Orphan Accounts Across Joiner–Mover–Leaver

### 11.1. Joiner: Out-of-Band or Duplicate Creation

An admin may create a local account for a Joiner to start urgently, after which SCIM creates a second user once JML completes. The initial local account goes unmanaged and becomes a suspected orphan.

**Joiner Runbook:**

1. Confirm identity proofing, HR/sponsor, effective date, and valid access requests.
2. Reconcile IdP, SCIM, and app user IDs; spot local/JIT/SSO duplicates.
3. Identify which account holds valid data/ownership and what linking/migration the app supports.
4. Set desired state via RBAC/ABAC; do not retain admin "to avoid provisioning errors."
5. Isolate surplus accounts, transfer data ownership per approval, revoke credentials, and verify the primary account works.
6. Fix onboarding flows to prevent duplicates on retries or manual steps.

### 11.2. Mover: Old Accounts and Rights Don't Vanish Automatically

Role-changers may keep standalone accounts in old departmental apps, direct permissions outside the IdP, old roles in nested groups, or PATs from finished projects.

**Mover Runbook:**

1. Fetch **pre- and post-change** roles/attributes, Mover event version, and effective date.
2. Compute **KEEP / GRANT / REVOKE / REVIEW** deltas, honoring SoD and approvals.
3. Locate local accounts or app records unmapped to the new role; confirm owners and dependencies.
4. Revoke unneeded rights and accounts, including tokens/sessions/personal credentials per policy.
5. Ensure new roles apply accurately and retained accounts have owners; prevent unmanaged duplicate accounts.
6. Verify new permissions work and old permissions are denied at targets.

### 11.3. Leaver: Prioritize Blocking Residual Access

For departed staff or expired contractors, SaaS/local/cloud accounts may miss SCIM deactivation. This poses critical risk even when the IdP is disabled.

**Leaver Runbook:**

1. Confirm Leaver details from authoritative source, subject ID, and effective date/time.
2. Disable IdP/SSO/VPN/PAM per procedure while revoking local/target app accounts.
3. Revoke active sessions, PATs, API tokens, SSH keys, cloud roles, and delegated access.
4. Reconcile all targets—not only SCIM-enabled ones. Inspect unmapped accounts via identity history.
5. Transfer ownership of data, repos, automation, and workloads to approved owners; never keep Leavers active for handover.
6. If connectors break, run audited manual disablement; block stale jobs from reactivating Terminated accounts.
7. Close once Leaver effective access verifies per policy and exceptions are explicitly managed.

### 11.4. Suspended and Rehired Personnel

A **Suspended** account may need to stay temporarily disabled; never delete before authoritative resolution. A **rehired** person does not automatically regain old accounts/roles/tokens. Verify the new employment relationship, authoritative source, and approvals, then provision current desired state; prevent accidental mis-linking from recycled emails.

## 12. SOP-OA05 — Orphan Service Accounts and Workloads

Service accounts, app registrations, managed identities, cloud service principals, and CI/CD credentials lack a matching "HR user." Here, orphaned typically means **lacking a valid technical/business owner, retired workload, or unmanaged surviving credentials/permissions**.

### 12.1. Questions to Answer Before Disabling

- Which workload/service uses the account, in which environment, with what SLA and owner?
- Does it run scheduled jobs, pipelines, webhooks, agents, backups, monitoring, or critical integrations?
- Are secrets, certificates, managed identities, trust relationships, or tokens shared across instances?
- Does it hold excessive cloud IAM, repository, database, queue, vault, or network permissions?
- Do former org members still hold admin rights over the service principal or secret?
- What breaks if disabled, and is there a safe owner/secret transition path?

### 12.2. Workflow for Finding Owners and Remediating

1. Inspect asset/workload catalogs, CI/CD configs, cloud resource labels/tags, audit trails, deployment owners, and diagnostic records.
2. Never rely on **last login** alone; jobs may run monthly or quarterly.
3. Send confirmation requests to technical, business, and application owners; if the prior custodian left, locate successors via org structures/processes.
4. If the workload remains needed, **assign a new owner**, document purpose, least privilege, review date, and rotation/secret storage method.
5. If retired, confirm zero remaining dependencies; revoke trusts/grants, revoke keys/secrets, and disable via change/approval.
6. For privileged accounts lacking clear owners, apply risk-based containment with SOC/PAM rather than leaving unmanaged credentials running indefinitely.
7. Watch batch jobs, auth errors, and access paths post-change; close only when out-of-policy permissions are gone or a valid owner is confirmed.

### 12.3. Example: Service Principal Created by Departed Employee

A service principal holds write permissions on a production bucket, created by departed Employee A. A workload still syncs data daily, yet the secret lacks a technical owner.

**Approach:** identify the consuming app/deployment, find succeeding technical/business owners, review scope, transfer ownership via proper governance, and rotate/vault the secret if needed. Revoke all personal access paths of A. **Do not** delete a live service principal solely because the old owner is a Leaver; equally, do not leave current permissions unaccountable.

### 12.4. Managed Identities Do Not Eliminate Risk Automatically

Managed identities or workload federation cut reliance on static secrets yet still require owners, trusts, RBAC scopes, and lifecycles. An identity without its own secret **can still** become orphaned if its workload is deleted while policy grants linger.

## 13. Guests, B2B, Partners, and Shared Accounts

### 13.1. Guest Accounts

Guests/B2B are external users outside HRIS invited into a tenant; they require sponsors, purposes, expiries, and resource scopes. Guests lacking sponsors or past contract end require review:

1. Identify source/tenant, guest ID, inviter/sponsor, contract, and accessible data.
2. Check expiration dates, ABAC conditions, roles, and login history.
3. If the sponsor remains valid, renew via policy approval; never leave indefinite.
4. If unneeded, revoke invites/sessions/permissions and disable/delete per IdP/app policy.
5. Reconcile apps holding local guest accounts and independent API tokens.

### 13.2. Shared or Generic Accounts

Shared accounts hinder individual accountability. If unavoidable for legacy systems, require a clear owner, business rationale, vault/PAM, usage controls, MFA if supported, review schedule, and migration plan to individual identities. An unowned/unmonitored shared account is an orphan candidate; never legitimize it simply because "several people still use it."

### 13.3. Break-Glass

Emergency accounts may intentionally lack human HR ties, yet must have a **Security/PAM owner**, secret protection, activation controls, logs, periodic tests, and post-reviews. Never delete valid emergency accounts merely because an orphan scanner finds no HR row. If a break-glass account lacks valid ownership/trust/monitoring, escalated review is mandatory.

## 14. SCIM, SSO, and Sync Failures Creating Orphans

### 14.1. SCIM Does Not Cover Every Account

SCIM syncs users/groups and `active` state on supported targets. Yet applications may retain local accounts, direct roles, sessions, API keys, or non-SCIM objects. Thus:

- IdP disabled does not prove app local accounts are disabled.
- SCIM `active=false` does not automatically revoke active API tokens or sessions.
- An app account "lacking SCIM `externalId`" is not automatically bad: check JIT provisioning, migrations, and guest identities.
- Successful SCIM sync does not replace actual readback and effective access checks.

### 14.2. Connector Error Investigation Matrix

| Signal | Likely Cause | Action |
|---|---|---|
| `401/403` | Expired connector token or missing scope | Owner fixes credentials/least privilege, controlled retry |
| `404` | Wrong target ID, resource moved or deleted | Match immutable ID / actual state |
| `409` | Conflict / duplicate unique field | Investigate identity mapping; never merge by email |
| `412` | Version/ETag mismatch if supported | Re-read version and diff |
| `429` | Rate limit | Honor `Retry-After` and jittered backoff |
| `5xx / timeout` | Transient error or unclear whether applied | Mark `UNKNOWN`, read back before retrying |
| `2xx yet still active` | Async processing, cache, mapping, or local login | Wait/re-read and verify app state |
| Account re-enabled after disable | Stale event, wrong desired policy, retry job | Block stale events via source version and reconcile |

Error codes above are common HTTP hints, **not guarantees of identical vendor behavior**. Inspect target response bodies and capabilities.

### 14.3. Sessions/Tokens of Orphan Accounts

Signing in via **OIDC/SAML SSO** can spawn separate app sessions; when the IdP stops issuing tokens, old sessions sometimes survive. Self-contained access tokens may work at resource servers until expiry unless revoke/deny controls exist. For high-risk suspected/confirmed orphans, inspect and revoke at the right systems while checking PATs/API keys and local rights.

## 15. SOP-OA06 — Preventing Reactivation and Handling Race Conditions

A dangerous failure occurs when, after IAM disables an orphan account, a connector or old job reruns and **recreates/re-enables the account**.

### 15.1. Typical Causes

- Late Joiner/Mover events arriving after a Leaver event.
- Retrying a create/`active=true` command after timeout without reading actual state.
- Provisioning desired state still computing old permissions.
- Admin manually removes in app while IdP/SCIM retains the group/role.
- Unsynced guest/sponsor expiries or workload catalog not marked decommissioned.
- Accounts cloned from overly broad default templates.

### 15.2. Protective Principles

1. Use **event IDs, immutable subject IDs, source versions, and target IDs** to prevent misidentification/duplication.
2. Before any **grant/enable**, read the latest lifecycle and approvals.
3. For Leavers, block stale events from re-enabling; enforce version guards and prioritize access-blocking commands per policy.
4. Apply **idempotency** and readbacks upon API timeouts; never create a new account before confirming the old one's absence.
5. Fix desired state at the **source of truth** then reconcile; if disabled manually, log an exception so connectors do not re-grant unexpectedly.
6. Monitor reactivations, new grants, local account creation, and orphan recurrence post-remediation.

### 15.3. Pseudocode for Safe Detection and Handling

~~~text
handle_suspected_orphan(account_ref, target):
    actual = read_target_account_and_access(account_ref, target)
    evidence = collect_account_mapping_and_provisioning_events(actual)
    category = classify_account_type(actual, evidence)

    owner = resolve_authoritative_owner(category, actual, evidence)
    lifecycle = resolve_latest_lifecycle(category, owner, actual)

    if mapping_is_ambiguous(actual, owner, lifecycle):
        open_review_case("UNVERIFIED_MAPPING")
        apply_risk_based_containment_if_authorized()
        return

    if category == "BREAK_GLASS":
        route_to_pam_security_review()
        return

    if category == "SERVICE" and workload_dependency_is_unknown():
        discover_workload_and_owners()
        apply_risk_controls_without_blind_delete()
        return

    desired = evaluate_current_policy_and_approvals(lifecycle, owner, target)
    risk = classify_risk(actual, desired, account_type=category)

    if desired.requires_account:
        update_owner_and_identity_mapping_if_approved()
        reconcile_entitlements_to_desired_state()
        verify_target_access_and_owner()
        return

    confirm_revocation_authority(lifecycle, risk)
    disable_account_at_authoritative_source()
    revoke_related_sessions_and_credentials_when_required()
    remove_invalid_direct_and_inherited_grants()
    verify_no_unauthorized_effective_access()
    preserve_resources_and_audit_under_retention_policy()
    record_evidence_and_open_exceptions_for_unverified_targets()
~~~

This is educational **pseudocode**, not direct admin commands. Production requires concurrency controls per `subject_id + target`, operation ACLs, approvals, bounded retries, dead-letter queues, auditing, and distinct policies for human, service, guest, and break-glass accounts.

## 16. Detecting Abuse of Orphan Accounts

Unowned accounts retaining active credentials can serve as attacker footholds. If you observe **unusual logins, new PAT/key creation, privilege escalation, data exports, MFA edits, or logins from unfamiliar origins**, treat this as Security triage—not routine account hygiene.

### 16.1. Investigative Signals

| Category | Evidence to Inspect |
|---|---|
| Authentication | Sign-in success/failure, IP/client/device, MFA, local/SSO method |
| Entitlements | Group, role, policy, delegated admin, PAM elevation edits |
| Credentials | Newly created API keys/PATs/SSH keys, secret reads, certificate issuance |
| Data access | Sensitive data reads, bulk exports, downloads, repository clones |
| Persistence | New automation, local accounts, OAuth app consents, service principals |
| Correlation | Timing relative to HR Leaver, IdP disablement, SCIM failure, unusual events |

### 16.2. Workflow When Compromise Indicators Appear

1. Escalate to SOC/Incident Commander; preserve logs under evidence-protection procedures.
2. Execute containment across IdP, apps, VPN, PAM, cloud, and tokens/keys as directed.
3. Audit credentials or grants spawned from the account; disabling an account does not erase permissions granted to other principals.
4. Scope impacted data and users; engage Legal/Privacy as needed.
5. Reconcile targets to desired state, strip unauthorized persistence, and transfer legitimate data ownership.
6. Close only when invalid permissions and paths are verified resolved or exceptions carry clear owners/mitigations.

Never treat **no recent sign-in** as proof of no abuse; API calls, tokens, or incomplete logs can skew conclusions.

## 17. Post-Review, Retention, and Deletion Decisions

### 17.1. Account Loses Access While Data Must Be Retained

A disabled account may still own files, reports, workflows, repos, encryption keys, or audit trails. Separate **account usability** from **data ownership**:

- Transfer data/resources to authorized human or service owners via handover procedures.
- Ensure residual delegations/shares cannot be used outside policy.
- Retain necessary audits and metadata under retention/holds.
- Delete objects/accounts only if policy allows and referential integrity remains intact.

### 17.2. Never Bulk Delete From a Single Query

A suspected orphan list may contain mapping errors, valid guests, break-glass accounts, or long-interval workloads. A **bulk delete** from that query can break production access, data, or incident recovery.

For large-scale cleanup campaigns:

1. Define clear criteria and authoritative sources; validate false positives with meaningful samples.
2. Segment high-risk accounts, active vs disabled accounts, and workload dependencies.
3. Send owner reviews via proper channels with deadlines and non-response escalation.
4. Prefer reversible disablement/quarantine under retention over immediate deletion.
5. Run canaries before broad rollout, monitoring business/system errors.
6. Maintain authorized rollback for mistakes without restoring out-of-policy rights.
7. Verify every target and effective access; never close solely on API success.

## 18. Audit Records, KPIs, and Monitoring

### 18.1. Minimum Evidence

~~~yaml
case_id: IAM-ORPHAN-EXAMPLE-071
detected_at: "2026-11-23T10:15:00+07:00"
target_system: legacy-reporting-app
account_ref: target-user-841
account_type: HUMAN_LOCAL
detection_reason: NO_AUTHORITATIVE_OWNER_MAPPING
inventory_snapshot_ref: inventory-20261123
source_checks:
  hris_ref: lifecycle-check-071
  idp_ref: idp-lookup-071
  scim_ref: scim-job-071
identity_verification:
  subject_id: person-1042
  lifecycle_state: TERMINATED
  lifecycle_version: 18
risk_classification: STALE_LEAVER_ACCESS
decision:
  action: DISABLE_AND_REVOKE
  approval_ref: iam-approval-071
remediation:
  operator_ref: iam-operator-09
  applied_at: "2026-11-23T10:35:00+07:00"
  account_status: DISABLED
  revoked_grant_refs:
    - reporting-editor
  revoked_credential_refs:
    - pat-id-88
verification:
  sign_in_new: DENIED
  api_token_access: DENIED
  effective_privileges: REVOKED
  evidence_ref: access-check-071
data_retention:
  transferred_owner_ref: reporting-data-owner
  deletion_status: NOT_REQUESTED
exceptions: []
case_status: CLOSED
~~~

This is **mock** data. Live audits must link detection → mapping/owner verification → risk/approval decision → containment/revocation → readback and effective access verification → retention/exceptions. Never store passwords, tokens, private keys, recovery codes, or unnecessary personal data in records.

### 18.2. Suggested Metrics

| Metric | Interpretation |
|---|---|
| **Suspected orphan count** | Unmapped/unowned accounts; track false-positive rate |
| **Confirmed orphan count** | Accounts verified to lack valid subject/owner |
| **Active orphan exposure** | Confirmed orphans retaining usable login paths or credentials |
| **Privileged orphan count** | Accounts lacking valid owners while holding privileges |
| **Time to ownership resolution** | From detection to confirmed owner/relink/disable decision |
| **Time to verified revocation** | Time until invalid permissions and credentials verify revoked |
| **Orphan recurrence rate** | Accounts reappearing post-remediation due to bad provisioning/policy/mapping |
| **Leaver residual access** | Leaver accounts still reachable at targets |
| **Unowned service identity count** | Workloads/service principals lacking owners and review schedules |
| **Expired guest account count** | Guests past expiry retaining access |
| **Exceptions overdue** | Unverified account/permission exceptions past deadline |
| **Review-to-action completion** | Share of owner decisions executed and verified |

Do not optimize metrics by **bulk-deleting accounts**: the goal is accurate ownership, accurate lifecycle, minimal effective access, and risk control. Report suspected, confirmed, disabled, verified, retained-for-audit, and false positives separately.

### 18.3. Ticket Closure Criteria

| Question | Required Evidence |
|---|---|
| Account and target definitively identified? | Persistent ID, mapping, source records |
| Classified as human/guest/service/break-glass? | Corresponding owner/sponsor/registry |
| Current lifecycle/approvals accurate? | HR/sponsor/owner, event version, effective date |
| Any residual permissions/credentials? | Roles/grants, tokens/sessions, app-local access inventory |
| Valid decision executed? | Approval, actor, change/ticket, API responses |
| Actual state verified? | Target readback and accurate effective access |
| Resource ownership and retention handled? | New owner or approved retention plan |
| Any connector errors, retries, or re-enablement? | Reconciliation, monitoring, and exceptions |
| Exceptions have owners, deadlines, and controls? | Evidence and escalation path |

## 19. Guided Practice Scenarios

### Scenario A — Leaver's SaaS Account Remains Active

HR confirms departure, IdP is disabled, yet SaaS missed SCIM `active=false` because the connector returned 403. SaaS has local login and an active PAT.

**Approach:** verify subject ID and Leaver event; prioritize disabling the local account, revoking PAT/sessions, and removing target rights via owner; then fix SCIM connector scope/credentials and reconcile. Never close a Leaver solely because the IdP is blocked.

### Scenario B — Account Flagged as Orphan Due to Email Change

An employee remains Active and changed email. SaaS holds the old email yet `externalId` matches the valid subject.

**Approach:** compare persistent IDs, update mapping/attributes from the authoritative source, check rights. Log the false positive and fix the orphan detector to avoid keying solely on email. Never disable or spawn a new account.

### Scenario C — Unmanaged Service Principal

A production app uses a data-reading service principal whose former technical owner departed. Last activity occurs steadily every morning.

**Approach:** trace workload/CMDB/CI/CD dependencies, confirm a succeeding owner, transfer accountability, and review least privilege/secret rotation. Never delete a production service principal merely because "owner in HR left"; monitor until ownership is proven.

### Scenario D — Expired Guest Account With New Sponsor

A guest's old contract expired, yet a business owner wants to keep collaborating with the same person on a new project.

**Approach:** never retain old rights by default. Confirm new sponsor, purpose, expiry, and approval; revoke invalid grants, issue new RBAC/ABAC scope, and verify the account accesses only approved resources.

### Scenario E — Break-Glass Account Lacks HR Row

Orphan scanner flags an admin account lacking a person ID and recommends deletion.

**Approach:** check PAM/Security emergency account register, owner, key controls, monitoring, and test schedule. If valid, classify `BREAK_GLASS` and exclude from human-identity rules while keeping periodic checks. If truly lacking valid owner/trust, escalate for risk-based Security review.

### Scenario F — Mover Retains Account in Former Department App

Employee moved to Finance; HR and IdP groups updated, yet the Support app still holds a local account with data-export rights.

**Approach:** based on the latest Mover, check direct grants/PATs/sessions, revoke local Support access, preserve approved Finance access, and update app/provisioning policies to also revoke local accounts next time.

### Scenario G — Account Re-Created After Disablement

IAM disables an orphan SaaS account; minutes later a SCIM job recreates it because source desired state was not corrected.

**Approach:** locate job/event, version, source mapping, and policy; block unintended re-grants, fix the source of truth, run idempotent reconciliation, and monitor. Never loop disablement without fixing the cause.

### Scenario H — New Employee Email Collides With Former Leaver

Employee B receives an email once belonging to A. An email-based app proposes linking B to A's old account, which still holds reports and owner rights.

**Approach:** check immutable IDs and account history; do not merge. Handle A's data/ownership per retention/Leaver; create or link a separate account for B with approved new roles; verify zero mis-transferred permissions.

### Scenario I — Dormant Account for Quarterly Job

An integration runs reports every three months, showing zero logins for 80 days while keeping a valid owner and dependencies.

**Approach:** this is **dormant**, not necessarily orphaned. Verify schedule, owner, least privilege, secret expiry, and review date; manage as a valid workload. Never disable purely for inactivity shorter than the job cycle.

## 20. Quick Operations Checklist and Conclusion

**10-step checklist for IAM Operations:**

1. Identify accounts/targets by **persistent ID**, not email alone.
2. Classify as **human, contractor, guest, service, shared, or break-glass**.
3. Check **authoritative sources** and current JML version.
4. Verify owner/sponsor, purpose, approval, and expiry.
5. Inventory **all access paths**: SSO, local, PAT/API, tokens/sessions, PAM, SSH, cloud.
6. Classify risk and **contain** promptly if sensitive rights or abuse indicators exist.
7. Pick the right decision: **relink, transfer owner, retain, quarantine, disable, revoke, or delete per retention**.
8. Apply changes at source and target, preventing stale event/connector re-grants.
9. Read back accounts/grants, verify **effective access**, and keep valid data/owners intact.
10. Retain audits, monitoring, owners, and deadlines for all exceptions.

**Concluding principle:** Lacking a verified owner is a signal requiring action; **lacking an HR row or recent login does not automatically authorize deleting an account**. Genuine orphan account remediation means proving a valid account has an owner and proper rights, or disabling all unauthorized access paths while preserving data/audits per policy. Executed consistently alongside **Joiner–Mover–Leaver, IdP, SSO, SCIM, RBAC/ABAC, and service identity governance**, organizations cut residual access without disrupting valid workloads or contingency accounts.
