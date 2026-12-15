# Application Migration in Identity Lifecycle Management (IAM)

> **Chapter:** IAM migration  
> **Topic:** Application migration  
> **Scope:** Identity lifecycle management under Joiner–Mover–Leaver (JML), connecting identity sources, IdPs, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **application migration** from changing an identity source, directory, or identity provider (IdP).
2. Inventory accounts, entitlements, groups, local roles, owner-bound data, and all access paths used by the old application.
3. Design safe old–new account mappings based on **canonical identity** rather than relying solely on email or username.
4. Translate permissions by business semantics, preserving RBAC/ABAC, separation of duties (SoD), and record-level permissions.
5. Maintain proper **Joiner–Mover–Leaver** flows, SCIM/API provisioning, and session/token revocation throughout the transition.
6. Design evidence-backed pilots, coexistence, cutover, rollback, reconciliation, and acceptance.
7. Handle service accounts, workload identities, guests, local permissions, and residual access.

**Central scenario:** An enterprise replaces CRM-Legacy with CRM-Cloud. Both use the same IdP for SSO sign-in, yet user numbering, role models, and data access permissions differ. Some employees hold direct grants bypassing IdP groups, bots use API keys, and departed employees' records still require historical retention. How do you migrate the application without mis-provisioning permissions, losing ownership, or leaving access open for leavers?

## 2. What is application migration in IAM?

**Application migration** means moving an application, tenant, version, or workload to a target environment or solution. In IAM, the scope goes beyond copying user records or changing URLs. You must ensure users are recognized as the exact right subjects, holding the right accounts and valid permissions throughout the entire lifecycle.

| Component | Responsibility | Issue when changing applications |
|---|---|---|
| **Identity source** | HRIS/contractor source confirming status, roles, effective dates | Must not drop joiner, mover, or leaver events |
| **Directory** | Stores accounts, groups, and attributes for IAM | Will groups/attributes continue to be interpreted properly? |
| **IdP** | Authentication, SSO, MFA, issuing tokens/assertions | Which key does the new app use to link users? |
| **IAM/IGA** | Orchestrates lifecycle, RBAC/ABAC, approvals, and access reviews | What are the desired entitlements in the new app? |
| **Old application** | Accounts, roles, direct grants, data, sessions, API credentials | Which permissions/resources still have dependencies? |
| **New application** | New account IDs, entitlement schemas, data, APIs, and policies | Do actual permissions post-migration match policy? |
| **Provisioning connector** | Syncs accounts/groups via SCIM or APIs | Linkage keys, single writer, retries, deactivation |

There are many migration forms: custom-built app to SaaS, switching ERP/CRM vendors, upgrading an app with a new permission model, consolidating tenants after a merger, or migrating modules incrementally from legacy to new systems.

### 2.1. Relationship diagram

~~~mermaid
flowchart LR
    HR["HRIS / contractor source"] --> IAM["IAM / IGA: JML and policy"]
    IAM --> IDP["Directory / IdP: SSO, MFA"]
    IDP --> OLD["Old application"]
    IDP --> NEW["New application"]
    IAM --> SCIM["SCIM / API provisioning"]
    SCIM --> OLD
    SCIM --> NEW
    OLD -. "Account, role, data mapping" .-> MAP["Identity & entitlement crosswalk"]
    MAP -. "Reconcile" .-> NEW
    OLD --> AUDIT["Audit & reconciliation"]
    NEW --> AUDIT
    AUDIT --> IAM
~~~

**Authentication** answers "who is signing in?" **Authorization** answers "what operations may that person perform on which resources?" **Provisioning** creates/updates/disables accounts and entitlements; **data ownership** determines which person/group owns records. All four areas must be verified independently.

Application migration **is not** IdP migration. Keeping the same IdP can still introduce new app user IDs, new record ownership, or target permissions with different semantics.

## 3. Invariants to preserve throughout

The implementation team should lock in non-negotiable conditions:

| Invariant | Verification evidence |
|---|---|
| Same subject must link to the right old/new accounts | Canonical person ID and approved mapping |
| Do not auto-merge two distinct people by mistake | No merging solely on matching email/name; ambiguous cases quarantined |
| Right person owns and reads/edits the right data | Test record owner, team scope, API, and UI |
| Every permission has a continuing business justification | Desired vs. actual entitlements; exceptions have owner/expiry |
| Movers lose old permissions when no longer valid | Check groups, direct grants, delegated roles, and SoD |
| Leavers cannot access old or new apps past SLA | Test SSO, local auth, tokens, sessions, and APIs |
| Service accounts do not become orphaned | Have owner, purpose, secret lifecycle, and access reviews |
| No loss of audit trail | Event ID, mapping version, actor, approver, before/after |
| Sync errors do not cause mass disable/grant | Guardrails, hold mode, dry-run, rehearsed rollback |

"Copied 100% of users" only speaks to record count—it proves none of the invariants above.

## 4. Assessing before migrating the application

### 4.1. User and permission inventory

For each application/tenant, record:

- Business owner, technical owner, integrated systems, and SLA.
- Sign-in protocols: OIDC, SAML, LDAP, local password, OAuth, API keys, mTLS, VPN.
- User/account keys: app user ID, IdP subject/NameID, SCIM id, externalId, username, email.
- Grant mechanisms: IdP group claims, SCIM groups, app roles, direct grants, manual workflows, JIT.
- Roles/permissions, nested groups, administrators, delegated access, and exceptions.
- Resource-level access: projects, tickets, customer accounts, documents, row-level and field-level ACLs.
- Active/inactive/blocked users, guests, contractors, rejoiners, and multi-persona accounts.
- Service accounts, bots, workflows, OAuth consents, job schedulers, webhooks, API tokens, personal access tokens.
- Deactivation, session invalidation, audit export, API pagination, rate limits, and backup/restore mechanisms.

Example:

| Subject | Access | Resources / permissions | What to verify |
|---|---|---|---|
| Sales rep | SSO, groups | Customers in team | Is the new team scope equivalent? |
| Sales manager | SSO + MFA | Approve discounts, view team data | SoD, approval tier, and record scope |
| Contractor | Guest SSO | Time-bound projects | Contractor expiry does not rely on employee HRIS |
| Admin | SSO + step-up MFA | Tenant config, exports | Do not blindly copy broad privileges |
| Integration bot | OAuth client/token | Read and update records | Least privilege, secret rotation, owner |
| Local account | Standalone password | App functions | Must not be missed when processing leavers |

### 4.2. Measuring pre-cutover baseline

Capture the state of accounts, entitlements, record ownership, sensitive data, active sessions/tokens, orphans/duplicates, and JML latency. Distinguish **pre-existing wrong permissions** from new migration drift. For large applications, capture baselines by cohort, department, tenant, and sensitivity tier.

Specifically hunt for **hard-coded paths** in integrations: API URLs, tenant IDs, app user IDs, group IDs, role names, callback URLs, signing certificates, client IDs, scopes, webhook secrets, and scheduled jobs. Migrating data while missing these can break business processes or leave old credentials active.

### 4.3. Do not assume one person has only one account

A subject may intentionally hold a standard user account, a separate privileged account, or multiple affiliations/tenants. Conversely, a service account is a non-human identity with an accountable owner. When reconciling duplicates, distinguish **multiple intentional purpose-built accounts** from **unintended duplicates**.

## 5. Mapping identities and application accounts

### 5.1. Distinct keys

| Identifier | Scope | Notes |
|---|---|---|
| **Canonical person ID** | Identity registry/IAM | Stable, email-independent, never reused |
| **Old app user ID** | Source application | May be the owner key for data and history |
| **New app user ID** | Target application | May be newly generated; must link to canonical ID |
| **SCIM `id`** | Resource at the service provider | Not equal to canonical ID by default |
| **SCIM `externalId`** | Key supplied by provisioning client | Requires clear convention and vendor behavior |
| **OIDC issuer + sub** | Principal within issuer scope | May change if IdP/client changes |
| **SAML NameID** | Subject in federation context | Must verify format, issuer, and stability |
| **Email / UPN** | Contact or sign-in name | Can change or be reused |

Never auto-merge accounts based solely on email. Even if old CRM and new CRM share an email, you must verify the owner, account type, tenant context, and related data.

### 5.2. Crosswalk table example

~~~yaml
canonicalPersonId: person-00518
personType: employee
lifecycleStatus: active
applicationLinks:
  - system: crm-legacy
    tenant: corp-a
    appUserId: old-user-918
  - system: crm-cloud
    tenant: corp-a
    appUserId: new-user-271
identityEvidence:
  source: verified-hr-record
  approvedByRole: identity-steward
  mappingVersion: 5
dataOwnership:
  oldOwnerId: old-user-918
  newOwnerId: new-user-271
~~~

This data **only illustrates the model**; it is not a standard schema or real IDs. The mapping table should record actor, approver, evidence source, timestamp, tenant scope, mapping version, and edit reason. A uniqueness constraint on `(application, tenant, appUserId)` prevents one account from pointing to two people simultaneously.

Safe matching workflow:

1. Identify the subject from an authoritative source and canonical ID.
2. Match source and target accounts via a trusted mapping table.
3. Cross-check tenant context, account type, data owners, entitlement history, and independent evidence.
4. For one-to-many, many-to-one, or unverified cases: **quarantine**, do not auto-merge.
5. Link/merge only within product capabilities and with approval; keep before/after audits.
6. Retain mappings long enough for reconciliation, investigation, and rollback per retention policy.

**Link** adds relationships among verified accounts of the same subject. **Merge** combines two profiles previously treated as independent; merging can mix data and permissions and requires dedicated risk review.

### 5.3. Special cases

- Email or name changes: keep the canonical identity.
- Contractor converts to employee: re-verify status and recalculate permissions; do not carry over contractor access automatically.
- Departed person whose records must be preserved: transfer ownership per policy; do not re-enable the account just to read history.
- One person across two tenants: mappings must include tenant context.
- Shared queue/group granted ownership: identify group owner and accountable person.
- Separate privileged account: never merge an admin account into a regular account to "simplify" migration.

## 6. Translating entitlements by semantics, not by name

This is a frequent cause of **losing needed access or over-provisioning**. Roles with identical names in two apps can permit vastly different actions.

### 6.1. Entitlement catalog

For every permission in the source app, document:

- Permission code and business purpose.
- Resource type, action, scope: tenant, team, project, record, field.
- Granting source: role, group, direct grant, delegated admin, policy.
- Grant conditions: department, employmentType, jobFunction, manager, contract type.
- Owner, approver, risk tier, expiration, and access review.
- SoD constraints or step-up/MFA requirements for sensitive actions.
- Mapping to role/permission in the new app.
- Test cases for both **allowed** and **denied** behavior.

### 6.2. Example matrix

| Permission in CRM-Legacy | Verified old meaning | Design in CRM-Cloud | Risk |
|---|---|---|---|
| `SALES_READ` | Read team's customers | Reader + team scope | Tenant-wide reader role is too broad |
| `SALES_EDIT` | Edit assigned records | Editor + owner/team policy | Editing other teams' records |
| `EXPORT_ALL` | Export sensitive org-wide data | Separate permission requiring fresh approval | Automatically bundling into admin |
| `APPROVE_DISCOUNT` | Approve within threshold | Policy role + threshold limit | SoD conflict with proposal creator |
| `APP_ADMIN` | Administer multiple functions | Split into least-privilege admin roles | Privilege creep from consolidated new role |

Mappings may be 1→many, many→1, or have no equivalent. Application owners and security must approve **permissions by behavior**, not by matching role names.

### 6.3. RBAC, ABAC, and SoD

**RBAC** binds permissions to roles. **ABAC** evaluates subject, resource, and context attributes. For instance, org code `FIN` in the old app becomes `FINANCE` in the new app; a policy lacking normalization can grant wrong permissions.

Test these scenarios:

- A Sales user views only their own team.
- An employee transferring Sales → Finance loses old Sales permissions.
- A user cannot both create and self-approve a transaction if SoD forbids it.
- A user has the right group claim yet holds a policy-violating direct grant in the new app.
- Temporary admin roles for migration expire and are auto-revoked.
- API/export permissions match UI permissions.

**Desired entitlements** come from current policies and approved exceptions. **Actual entitlements** are what the new app enforces: groups, direct roles, local ACLs, delegated access, and tokens. Reconcile both sides; reading group lists alone is insufficient.

## 7. Migrating data ownership and record-level permissions

Copying data accurately without migrating **authorization context** can expose records to unauthorized users or lock out rightful owners.

### 7.1. IAM-related data layers

- Record owner, creator, assignee, team, organization/tenant.
- Viewer/editor groups, record-level ACLs, field-level access.
- Delegated owners, shared queues, approval chains.
- Data belonging to departed personnel or locked accounts.
- Audit history referencing source-system subject IDs.
- Guest/partner shares and conditional public links.

### 7.2. How to migrate ownership

1. Map old record IDs and owner IDs ↔ new IDs.
2. Verify whether the owner is a user, group, or service identity; never assume owners are always humans.
3. Recompute access scopes from current policy rather than copying old ACLs verbatim.
4. For inactive owners, apply approved handover and retention workflows.
5. Test both positive and negative authorization on safe sample data.
6. Check APIs, reports, and data exports; they may bypass UI filters.
7. Preserve historical actor trails; never misattribute past actions to a new user.

**Example:** The "Manager" role in the old app only viewed records in their managed team. The "Manager" role in the new app views the entire tenant by default. Copying by name causes privilege escalation. Configure equivalent scopes or custom policies, then test against another team's records.

## 8. Authentication, SSO, and account linking

The target app may share the same IdP yet still use a different internal identifier. Determine whether the app links users by **OIDC issuer + sub**, SAML **issuer/NameID**, SCIM `externalId`, or a proprietary ID.

### 8.1. Preventing JIT from creating duplicate accounts

Some apps perform **just-in-time (JIT) provisioning** on first sign-in. If a SCIM connector already created the new account but JIT fails to recognize the link, the system may spawn a second account with diverging data/permissions.

Before broad login rollout:

- Confirm vendor support for pre-linking, external IDs, and updating existing users.
- Test users with changed emails, multiple roles, and email collisions.
- Disable auto-creation when mapping evidence is insufficient.
- Define the authoritative writer and SCIM/JIT conflict rules.
- Verify no hidden app users or old roles remain after linking.

### 8.2. Do not miss non-SSO access paths

Successful SSO does not prove all old credentials are invalidated. Inspect:

- Local usernames/passwords or emergency sign-in privileges.
- Mobile/desktop sessions and refresh tokens.
- Personal access tokens, API keys, SSH keys.
- OAuth delegated consents to third-party apps.
- Bots, service principals, and certificates.
- Guest accounts, cross-tenant accounts, and webhook integrations.

Self-contained tokens may stay valid until expiration if the resource server lacks immediate revocation. Design SLAs, session lifetimes, and mitigations around product capabilities.

## 9. Provisioning via SCIM/API

### 9.1. Distinguishing ID types

- **SCIM id:** issued by the service provider to manipulate SP resources.
- **SCIM externalId:** client-supplied value for linking with the identity management system.
- **Application user ID:** internal app key; may match SCIM id in some products, never assume it.
- **Canonical person ID:** stable person key; use as `externalId` only if supported by vendor and design.

Before switching connectors, inventory existing accounts in the new app and confirm a **link/update** method rather than recreating by email.

### 9.2. Behavior matrix to test

| Operation | Expected outcome |
|---|---|
| Create | Creates right account for verified subject with least-privilege initial roles |
| Update attribute | Updates email, manager, department without breaking linkage |
| Add/remove group | Access increases/decreases per policy; no residual direct grants |
| Deactivate | Blocks access at effective time; checks app and sessions |
| Rejoiner | Re-verifies before restoring account; recalculates permissions |
| Retry/duplicate event | Idempotent; no duplicate users or grants |
| Out-of-order event | Old event does not resurrect departed account |
| API failure/timeout | Controlled retry/backoff, errors logged and reconciled |
| Bulk change | Guardrails active; no mass deletion on incomplete source |
| Reconciliation | Reads actual state from target app, not just HTTP responses |

SCIM or vendor APIs may vary on soft-delete, deactivation, PATCH, group semantics, and rate limits. Test on the actual product and version.

### 9.3. Single writer during parallel operation

Establish a **source of truth** matrix per attribute/role/cohort. IAM/IGA may update both old and new apps, but never allow two connectors to read/write each other in a loop.

Failure example: IAM updates the Finance group in the new app, and a reverse sync pulls the old group from the old app and overwrites it; permissions oscillate between two states. The fix is a single authoritative writer, event versioning, and periodic reconciliation.

### 9.4. Lifecycle processing pseudocode

~~~text
onLifecycleEvent(event):
    verifyAuthoritativeSource(event)
    if alreadyProcessed(event.id):
        return NO_OP

    person = resolveCanonicalIdentityWithEvidence(event)
    if person is ambiguous:
        quarantine(event)
        return NEED_REVIEW

    if event.version < latestAcceptedVersion(person):
        return STALE_EVENT

    oldAccount = lookupVerifiedOldAppAccount(person)
    newAccount = lookupVerifiedNewAppAccount(person)

    desired = evaluateCurrentJmlAndEntitlementPolicy(
        person, event.effectiveTime, approvedExceptions
    )

    if unusualBulkGrantOrDisable(desired):
        holdAndRequestApproval(event)
        return HOLD

    applyIdempotentlyViaAuthorizedWriter(newAccount, desired)
    reconcileAppEntitlementsAndSessions(newAccount, desired)
    audit(event.id, person.id, oldAccount, newAccount, desired)
~~~

This is **pseudocode**, not production code. Real systems must handle concurrency, transactions/queues, retries, race conditions, versioning, and per-target verification.

## 10. Preserving Joiner–Mover–Leaver

Importing a user snapshot does not carry lifecycle logic with it. During migration, the HRIS/contract source continues emitting new events; IAM/IGA must compute **access state at the current point in time**.

| Phase | Flow to preserve | Specific risks |
|---|---|---|
| **Joiner** | Verify, link/create account, grant access on effective date | JIT/SCIM duplicates; premature provisioning |
| **Mover** | Grant new role, revoke old role, check SoD | Only adding new permissions; old direct roles linger |
| **Leaver** | Stop SSO/local auth, revoke app roles, tokens, sessions | Old app stays active; tokens/API keys unrevoked |
| **Rejoiner** | Re-verify and recalculate permissions | Unjustified restoration of old permissions |
| **Contractor expiry** | Follow authoritative contract source | Employee HRIS lacks contractors |
| **Leave of absence** | Handle temporary status per policy | Mistaken for permanent termination |

### 10.1. Joiner

Accounts may be staged ahead of the start date, but permission activation must follow policy. If a new hire already has an account from a test phase, **link** it rather than recreating it.

### 10.2. Mover

An employee transfers from Sales to Finance on cutover day. The old snapshot still holds CRM Sales access, whereas current policy grants only Finance. IAM must replay events or recompute desired entitlements before enabling the new app, handling direct grants and time-bound handover access.

### 10.3. Leaver

When a user leaves, block both active applications, including local logins, API keys, OAuth grants, and sessions. Never treat "absent from HRIS batch" as sole proof of a leaver: faulty batches can omit records and trigger mass deprovisioning.

### 10.4. Service accounts and workload identities

Service accounts, bots, and OAuth workloads typically lack HRIS records. Use a dedicated registry tracking owner, purpose, least privilege, target APIs, secrets/credentials, expiry, and review cycles.

When an individual owner leaves, transfer service account ownership and rotate credentials per runbook; never auto-delete production jobs without assessing dependencies. Nor let service accounts become ownerless.

## 11. Migration strategies

| Strategy | Mechanism | Best fit | Risks |
|---|---|---|---|
| **Big-bang** | Switch everything in one window | Few users and dependencies, tested rollback | Broad impact if mappings/roles are wrong |
| **Phased by cohort** | Migrate user groups incrementally | Large orgs, multiple business units | Records/roles shared across cohorts |
| **Phased by capability** | Migrate one module/feature at a time | Systems with clean business boundaries | Two apps hold diverging data/permissions |
| **Parallel run** | Run old and new simultaneously | Want real-world comparison and testing | Dual writes, drift, leavers must be blocked on both |
| **Read-only legacy** | Old app kept read-only under control | Historical lookup needed | "Read-only" can still leak data |
| **Incremental replacement** | Gradually replace legacy APIs/workflows | Complex multi-integration systems | Unclear source of truth, exposed legacy paths |

Choose based on account linking support, data scope, SLAs, integration complexity, operational risk, and rollback capability. **Shadow/dry-run** helps compare expected mappings and entitlements before writers touch production.

## 12. Step-by-step implementation

### Phase A — Discover & design

1. Inventory accounts, roles, groups, data owners, local access, tokens, integrations, and owners.
2. Capture baselines for users/accounts/entitlements and JML latency; classify existing drift.
3. Define canonical IDs, old/new account/record owner mappings, and authoritative sources.
4. Design the entitlement catalog, RBAC/ABAC, SoD, and record/API permission tests.
5. Lock single writers, rollout strategy, no-go criteria, SLAs, and rollback runbook.

### Phase B — Build & mapping

1. Configure new app, SSO/MFA, APIs, SCIM, and least-privilege connector rights.
2. Create/link verified accounts; quarantine ambiguous cases.
3. Map roles/permissions by behavior and scope with approvals.
4. Migrate sample data with owners/ACLs; test denied permissions too.
5. Set up queues, event deduplication, idempotency, monitoring, and reconciliation.
6. Prepare service identities, secrets, API scopes, and old credential revocation plans.

### Phase C — Pilot

Select a cohort covering regular users, multi-role users, managers, admins, future-dated joiners, movers, leavers, contractors, guests, service accounts, users with direct grants, and special record owners. Test logins, business operations, account linking, APIs, exports, and data permissions.

Add failure cases: empty source batches, SCIM errors, API rate limits, duplicate/out-of-order events, broader new permissions, ambiguous mappings, residual sessions/tokens, and rollback with intervening events.

### Phase D — Cutover

1. Confirm go/no-go, backups/snapshots, mapping version, on-call assignments, and incident channels.
2. Pause/switch writers by cohort; record event backlog checkpoints and delta data.
3. Migrate accounts, record ownership, roles, and routing in controlled order.
4. Replay JML deltas by version/effective time; never resurrect leaver accounts.
5. Verify SSO/MFA, actual entitlements, record permissions, APIs, and service jobs.
6. Monitor drift, errors, queue lag, and user outcomes; pause if guardrails trip.

### Phase E — Stabilize & retire

Reconcile all desired vs. actual state, review privileged roles/direct grants, and confirm no unapproved legacy app access paths remain. Revoke old credentials, connectors, OAuth clients, certificates, local accounts, and admin rights per plan. Retain audit/crosswalk records per retention policy and obtain app owner sign-off.

## 13. Reconciliation, guardrails, and failure modes

| Discrepancy | Cause | Action |
|---|---|---|
| Person exists, target app lacks account | Provisioning failed or not yet effective | Retry/ticket per SLA; do not blindly create duplicates |
| Two app accounts point to one person unexpectedly | Both JIT and SCIM created accounts | Pause, verify link/merge |
| One app account points to two people | Critical mapping error | Quarantine account and investigate |
| User has overly broad role | 1:1 role mapping by name | Fix scope, revoke excess access, and review |
| Data owner mismatch | Wrong record owner mapping | Reconcile crosswalk, test ACLs |
| Departed user can still sign in | Local auth/token/session or old app | Revoke each path, verify actual access |
| Groups flap continuously | Two competing writers | Pause one writer, fix authority |
| Source batch drops abnormally | Export error, missing events | Hold, verify before bulk disable |
| Service bot fails | Token/endpoint/scope changed | Fix with owner, verify least privilege |

**Bulk-change guardrail:** If a batch proposes disabling a large percentage of active users or granting many sensitive permissions, the system must flag the anomaly, halt wide-impact mutations, and verify with the authoritative source. Actual thresholds depend on organizational baselines; do not treat illustrative thresholds as universal standards.

## 14. Security, privacy, and auditing

Connectors should use dedicated service identities with least privilege; separate **read-only dry-run** credentials from production writers. Store secrets in a vault and rotate upon moving to the new app; restrict access to data exports, mapping tables, and logs.

Every decision to create/link/disable accounts, transfer record ownership, or grant/revoke roles must log:

| Audit field | Meaning |
|---|---|
| `eventId` / `correlationId` | Links HR source, IAM, old app, and new app |
| Canonical person ID | Actual subject of the change |
| Old/new app user ID and tenant | Account linkage evidence |
| Old/new entitlements, record scope | Affected permissions and resources |
| Policy/mapping version | Rules that produced the decision |
| Actor, approver, exception, ticket | Accountable person/system |
| Timestamp, target, outcome/retry | Investigating timing, errors, and status |

Never log passwords, private keys, raw tokens, or unnecessary sensitive HR data. Apply encryption, access controls, and retention aligned with applicable policies/laws.

Post-transition, **access reviews** must inspect privileged roles, direct grants, guests, service accounts, shared accounts, and migration exceptions. Any permission lacking an owner or business justification needs a revocation plan.

## 15. Rollback is not just switching the URL back to the old app

Some changes are hard to reverse, such as merging accounts, deleting data, rotating credentials, transferring record ownership, or updating data in both apps. Rehearse rollback before cutover.

### 15.1. When to pause/roll back?

Scenarios such as wrong-person mapping, users viewing out-of-scope data, widespread login outage, leavers retaining access, erroneous privilege grants, or sync triggering mass deactivation require defined thresholds and decision owners.

### 15.2. Rollback runbook

1. **Pause faulty writer**; preserve snapshots, mapping versions, event backlogs, logs, and audit trails.
2. Identify every joiner/mover/leaver, role change, and data update occurring after cutover.
3. Lock which system holds authoritative data and which IAM computes current permissions.
4. Restore routing/trust only for valid accounts; never reopen leavers from old snapshots.
5. Replay deltas idempotently, honoring versions, and verify actual permissions on both systems.
6. Verify SSO/MFA, local auth, API tokens, record ownership, and service jobs.
7. Document incident, root cause, remediation, and decision on continuing rollout.

**Note:** an old backup may show departed personnel as active. Restoring from backup must be paired with recalculating desired state from **current JML**, never blindly copying old permissions.

## 16. Case study: migrating CRM-Legacy to CRM-Cloud

Suppose a company has **900 employees, 60 contractors, 4 business teams, and 18 integrations**. CRM-Legacy uses SSO and custom APIs, while CRM-Cloud uses the same IdP but has new app user IDs, different RBAC, and SCIM provisioning.

### Step 1 — Current-state assessment

The team discovers 23 people with directly granted `EXPORT_ALL` permissions, 7 bots using personal API tokens, several records owned by departed employees, and a cloud "Manager" role granting broader visibility than legacy.

### Step 2 — Identity and permission mapping

The identity registry preserves canonical person IDs. The old/new app user ID table is verified by the identity source and application owner. Profiles with duplicate emails or unclear ownership are quarantined. The entitlement owner decides `EXPORT_ALL` must be re-approved; the Manager role is scoped to teams. Leaver records are handed over per policy without reactivating the user.

### Step 3 — Pilot

The pilot uncovers two bugs:

- An employee transferred Sales → Finance after the snapshot but before the new app was enabled. Syncing the snapshot left the user with Sales permissions.
- A user signing in via SSO for the first time triggered JIT to create a new account while SCIM already held an account for that person.

The team fixes these by recalculating desired state from current JML, replaying deltas by version, pre-linking accounts, and restricting auto-creation. They then re-test both grants/revocations and denials on another team's records.

### Step 4 — Cutover

Migrate cohort by cohort; the old app remains read-only under control for an approved window. All local/API access paths in the old app continue to be monitored and revoked on leavers. Bots receive least-privilege scopes and rotated credentials; old permissions are removed only after evidence confirms new jobs work.

### Step 5 — Acceptance

The application owner signs off once account mappings are accurate, data owners are right, actual permissions match policy, JML works, residual direct grants/tokens have owners, and audits provide full traceability.

**Takeaway:** A successful application migration preserves **identity continuity**, **data access correctness**, and **lifecycle correctness**; swapping UIs/URLs is not enough.

## 17. Acceptance test suite

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | User changes email without changing subject | Old/new accounts link to right canonical ID |
| T02 | Two people share a name/email | Does not auto-merge; quarantined |
| T03 | New app uses different user IDs | Data and permissions link to right user |
| T04 | JIT and SCIM both create users | No duplicates; clear single writer |
| T05 | Joiner has future effective date | Account/permissions activate at exact time |
| T06 | Mover changes org unit | Old role/direct grants revoked, new access granted, SoD checked |
| T07 | Leaver mid-cutover | Blocked in old/new apps, local logins, sessions/tokens within SLA |
| T08 | Rejoiner | Does not auto-restore old permissions |
| T09 | Contractor expiry | Access expires per contractor source |
| T10 | New role shares name but has broader scope | Does not over-provision |
| T11 | Record-level and field-level security | Right user views/edits; wrong user blocked via UI/API |
| T12 | Records of a departed owner | Ownership handed over without reopening old account |
| T13 | Repeated SCIM retries | No duplicate users/roles created |
| T14 | Out-of-order JML events | Does not resurrect leavers or revoked roles |
| T15 | API timeout/rate limit | Retry/backoff and audited reconciliation |
| T16 | Incomplete HRIS batch | Guardrail prevents mass disable |
| T17 | Direct grants/PAM privileges | Residual permissions detected and resolved |
| T18 | Old API tokens/personal tokens | Revoked/rotated per roadmap |
| T19 | Service account whose owner departs | Replacement owner assigned, no orphan |
| T20 | Parallel run | No data or permission conflicts from dual writers |
| T21 | Rollback after new mover/leaver | Does not re-grant validly revoked access |
| T22 | Guests and multi-tenant users | Correct identity context, correct scope |

For each case, log expected/actual results, cohort/tenant, test user, log ID, timestamp, tester, owner, and exceptions. At minimum, include **denied permission tests**, because a "login OK" test cannot catch data exposure.

## 18. KPIs and go/no-go criteria

Track metrics by cohort, application, and entitlement group:

- **Verified mapping coverage:** percentage of accounts with evidence-backed mappings.
- **Duplicate/orphan rate:** percentage of unintended extra accounts or accounts lacking subject/owner.
- **Entitlement drift:** divergence between actual and approved permissions.
- **Record ownership accuracy:** percentage of records with correct owner/ACL at target.
- **Provisioning success & latency:** rate and latency of create/update/disable.
- **Leaver revocation latency:** time from effective leaver until all in-scope access paths are revoked.
- **SSO/API failure rate:** sign-in/integration failures by user group.
- **Token/credential retirement coverage:** percentage of legacy access paths resolved.
- **Outstanding migration exceptions:** unresolved ambiguous cases, permission errors, and missing owners.

**Go/no-go** must rely on baseline-informed thresholds agreed by business and security owners, not merely copied record counts.

### 18.1. Brief RACI

| Role | Responsibility |
|---|---|
| HR / contractor source | Employment status and effective time |
| IAM/IGA and identity steward | Canonical IDs, linking, JML, entitlement desired state |
| Application/business owner | Role mapping, data ownership, functional acceptance |
| Security/PAM | Privileged access, SoD, secrets/tokens, risk acceptance |
| Migration lead / operations | Cutover, rollback, incidents, KPIs |
| Data/privacy owner | Data access, retention, sharing, applicable regulations |

## 19. Pre- and post-go-live checklist

### Pre-cutover

- [ ] Inventoried accounts, roles, groups, tokens, APIs, sessions, service accounts, and owners.
- [ ] Verified `canonical ID ↔ old/new app user ID` mappings.
- [ ] Role/ABAC/SoD/record scopes have owner approval and test suite.
- [ ] Tested JML, SSO/MFA, SCIM/API, JIT, local auth, guests, and service accounts.
- [ ] Rules for source of truth, single writer, retries, and bulk-change guardrails in place.
- [ ] Snapshots, audits, backup/restore, delta replay, and rollback rehearsals ready.
- [ ] Support channels, go/no-go thresholds, approvers, and incident on-call ready.

### Post-cutover

- [ ] Desired and actual entitlements reconciled.
- [ ] Data/record ownership and denied permissions verified.
- [ ] Leavers, movers, contractors, and rejoiners meeting SLAs.
- [ ] Duplicates, orphans, direct grants, admin roles, and exceptions have owners/deadlines.
- [ ] Old API tokens, local credentials, OAuth clients, and connectors closed per plan.
- [ ] Mappings/audits retained per policy; owner signed off acceptance.

## 20. Common mistakes

**Using email as the linking key:** can create duplicates or mis-link subjects. Use canonical person IDs and verified account crosswalks.

**Copying roles by name:** identical names do not mean identical scope. Map by executed permissions on resources with approval.

**Testing only sign-in:** misses direct grants, record-level policies, API tokens, and local logins. Test both **allowed** and **denied** permissions.

**Granting new roles without revoking old ones:** movers accumulate access, violating least privilege/SoD. Recompute current desired state and reconcile old permissions.

**Letting two writers loop:** permissions and attributes oscillate endlessly. Designate clear owners and sync direction.

**Treating missing batch users as leavers:** faulty batches can trigger mass deprovisioning. Verify authoritative sources and guardrails.

**Forgetting service accounts:** jobs break or old credentials persist. Use dedicated registries, owners, and secret lifecycles.

**Rolling back via old permission snapshots:** can resurrect leavers and revoked permissions. Replay latest JML by version.

**Retiring the old app too early:** loses history, data, audits, and dependencies. Retire per approved exit criteria and retention.

## 21. Self-check questions

1. Why does replacing an application while keeping the same IdP still require account linking?
2. How do SCIM `id`, `externalId`, canonical person ID, and app user ID differ?
3. If the Manager role in the new app grants tenant-wide visibility, what must be done when the old role viewed only one team?
4. When an employee changes departments during the cutover window, which permissions are authoritative?
5. If JIT and SCIM both create accounts, what error occurs and how do you fix it?
6. Why can a leaver disabled in the IdP still use an old API key?
7. How should record owners of departed employees be handled?
8. In what ways must service accounts be managed independently from the user HRIS?
9. Why is negative authorization testing just as important as login success testing?
10. During rollback, how do you avoid restoring permissions revoked after the snapshot?
11. What should an abnormally empty source batch trigger?
12. Why should migration not be evaluated solely by the number of imported records?

**Hints:** Review canonical identity, single writer, desired/actual entitlements, data-level permissions, event versions, reconciliation, tokens/sessions, and audit evidence.

## 22. Glossary and foundational references

| Term | Meaning |
|---|---|
| **Application account linking** | Linking an application account to the right canonical subject |
| **Canonical person ID** | Stable identity key independent of applications |
| **Entitlement / direct grant** | Specific permission / directly assigned permission |
| **RBAC / ABAC / SoD** | Role-based / attribute-based access control / separation of duties |
| **IdP / SSO / MFA** | Identity provider / single sign-on / multi-factor authentication |
| **SCIM / JIT** | Standardized user/group provisioning / creating users on first sign-in |
| **JML** | Joiner–Mover–Leaver |
| **Desired / actual state** | Expected permission state / actual state |
| **Reconciliation** | Comparing permissions and account status |
| **Coexistence / cutover / rollback** | Parallel operation / official switchover / recovery |
| **Orphan account / stale access** | Ownerless account / unjustified lingering permissions |
| **Idempotency** | Repeating an operation causes no unintended duplicate side effects |

References for implementation:

- **RFC 7643** — SCIM Core Schema.
- **RFC 7644** — SCIM Protocol.
- **OpenID Connect Core 1.0** — user identification based on issuer/subject.
- **OASIS SAML 2.0 Core and Bindings** — trusts, assertions, and subject binding.
- **NIST SP 800-53 (Access Control)** — access control principles, least privilege, and auditing.
- **Official source/target application documentation** regarding account linking, JIT/SCIM, APIs, role/data ownership, session/token revocation, backup, and rollback; exact behavior varies by product.

**Final criterion:** After application migration, the exact same subject must be accurately recognized, retain proper data ownership, hold only permissions valid under current JML state, and be fully revoked upon role changes or departure. All decisions must have sufficient evidence for reconciliation, auditing, and recovery.
