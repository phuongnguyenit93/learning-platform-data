# Post-Migration Reconciliation in IAM: Verifying Identities, Access, and Lifecycle After Cutover

In an **IAM migration** project (migrating an identity and access management system), migrating data and switching the sign-in endpoint to the new platform is only part of the job. After cutover, the organization must prove that **the exact right subject is linked to the right account, holds only valid permissions on the right resources, and that revoked permissions truly no longer work**. This activity is called **post-migration reconciliation**.

For example, an organization migrates from an old IdP to a new IdP, provisioning users into SaaS apps via SCIM. A report might claim "10,000/10,000 users imported successfully," yet that **does not prove** departed accounts are locked, admin roles were not widened, users are in the right tenant, or old API keys were handled. When migration alters groups, account IDs, attributes, or role mappings, effective permissions can **differ** even when record counts match.

This lesson situates **post-migration reconciliation** within **Identity Lifecycle Management** under **Joiner–Mover–Leaver (JML)**—connecting HR sources, **IdP**, **SSO**, **SCIM**, **RBAC/ABAC**, service accounts, auditing, and the goal of reducing **residual access**.

> **Key message:** A migration can be considered under control only when **desired state, actual state in the new system, and any remaining active access paths in the old system** are reconciled, discrepancies are explained, and issues are resolved by risk tier. "Import succeeded" is not synonymous with "access is accurate and secure."

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **migration**, **validation**, **reconciliation**, **access certification**, and **post-cutover monitoring** in IAM.
2. Identify authoritative data for reconciling identities, accounts, HR relationships, roles, entitlements, ACLs, sessions, and credentials.
3. Design a **`source → canonical identity → target account`** mapping that never confuses people, tenants, or service identities.
4. Verify **effective access** rather than merely comparing role names and total record counts.
5. Reconcile JML events occurring during migration, including late or out-of-order events.
6. Detect **orphan accounts, duplicate accounts, missing grants, excess grants, stale sessions, residual credentials**, and out-of-band access.
7. Classify discrepancies by risk tier, assign owners, and design remediation and readback verification criteria.
8. Organize reconciliation across multiple migration waves, handling rollbacks, bidirectional syncs, and eventual-consistency windows.
9. Build audit evidence, quality metrics, acceptance thresholds, and exit criteria for closing a migration wave.
10. Apply data examples, algorithms, and test scenarios to design an actionable process.

## 2. What is post-migration reconciliation really?

**Reconciliation** is the process of comparing **expected state** against **observed state** at each system, then analyzing and resolving discrepancies.

For IAM, the question is not just "were records copied?" but:

- Do users migrated to the new IdP have the right **source identity** and active relationship?
- What state are accounts that should be **ACTIVE, PENDING, SUSPENDED, DISABLED, or TERMINATED** actually in?
- Do roles, groups, entitlements, direct grants, ACLs, and inherited rights yield the **right effective permissions**?
- Do **RBAC/ABAC, tenant isolation, and SoD** policies retain their intended meaning or did they change?
- Were temporary/JIT grants or contract expiries unintentionally extended?
- Do apps using the new SSO still retain **local sessions, refresh tokens, PATs, API keys, or old accounts**?
- Were Joiner, Mover, and Leaver events near cutover processed in the right order across all systems?
- Does every discrepancy have **evidence, a risk tier, an accountable owner, a deadline, and remediation proof**?

Picture three datasets:

```text
DESIRED = IAM state that should exist per authoritative source
          + current policy + valid approvals

TARGET_OBSERVED = actual account, permission, and session state
                  in the new IdP, target apps, cloud, databases

LEGACY_RESIDUAL = access paths in old IdP / old apps /
                  old credentials that can still operate

Reconciliation result:
  TARGET_OBSERVED must match DESIRED
  LEGACY_RESIDUAL must be closed per approved plan
```

Do not use a **snapshot of the old system** as the sole source of truth. The old system may already hold excess permissions, orphan accounts, or stale data. Migration is an opportunity to clean up, yet any access change outside technical mapping requires **new approval/policy**.

## 3. Distinguishing steps that are often conflated

| Activity | Purpose | Primary evidence |
| --- | --- | --- |
| **Data migration** | Transfer identity records, groups, or configurations. | Imported record counts, mappings, and technical errors. |
| **Configuration validation** | Verify SSO/SCIM, certificates, attribute mappings, role mappings. | Configuration checks, integration tests. |
| **Identity reconciliation** | Confirm one subject ↔ right account, status, and relationships. | Canonical ID comparison, account mappings, status readback. |
| **Entitlement reconciliation** | Verify effective permissions and scopes against desired policy. | Target permissions/roles/ACLs, grant paths, discrepancies. |
| **Lifecycle reconciliation** | Ensure Joiners/Movers/Leavers during and after cutover are not missed. | Events/versions, target states, verification timestamps. |
| **Legacy-access cleanup** | Close still-usable permissions, sessions, and credentials from old system. | Revocation readback and access-path testing. |
| **Access certification** | Authoritative owners confirm business need for permissions requiring review. | Review decisions, justifications, actions, outcomes. |
| **Post-cutover monitoring** | Track errors, drift, residual access, and user experience over time. | KPIs, alerts, reports, and finding lifecycle. |

A freshly imported entitlement may be **structurally** valid yet **business-wise** invalid. For example, role `ERP_ADMIN` exists on both platforms, yet the new role adds full customer data export; comparing role names misses the privilege expansion.

## 4. Defining scope and boundaries of a reconciliation run

Reconciliation needs a clear catalog of **what belongs to the migration wave and what is out of scope**. Every item needs an owner, observed-state collection method, and risk tier.

| Category | Examples | Mandatory checks |
| --- | --- | --- |
| **Human identities** | Employees, contractors, partners | Mapping, status, effective dates, tenant, account. |
| **Non-human identities** | Service accounts, workloads, bots, CI/CD | Owner, consuming apps, credentials, roles, environment. |
| **IdP & SSO** | OIDC/SAML apps, groups, federation links | Issuer, subject, sign-in, claims, app assignments, sessions. |
| **SCIM / provisioning** | Create/lock Users, Groups, memberships | Attribute mapping, `active` status, target account IDs. |
| **RBAC/ABAC** | Role catalogs, policies, attributes | Effective permissions, scope, SoD, owners, policy versions. |
| **SaaS applications** | ERP, CRM, ticketing, HR portal | Local accounts, roles, ACLs, shares, sessions. |
| **Infrastructure** | Cloud IAM, SSH/VPN, databases | Role bindings, API keys, credentials, privileged accounts. |
| **Resources** | Tenants, projects, buckets, repositories | Ownership, resource policies, group inheritance. |
| **JML flows** | Events during and after cutover | Zero dropped Joiners/Movers/Leavers; exact effective times. |

### 4.1. Grouping by criticality

Systems with sensitive data, privileged access, production environments, or high blast radius need stricter verification. For instance:

- **Tier 0 / critical:** IdP, PAM, entitlement management systems, secrets, production cloud, confidential data.
- **Tier 1 / high:** ERP, customer/HR data, financial systems.
- **Tier 2 / standard:** lower-sensitivity internal applications.
- **Declared out of scope:** systems not yet migrated, with documented rationale and compensating controls.

These tiers are an **illustrative model**, not a universal classification standard. What matters is matching acceptance thresholds and verification methods **to risk**, rather than applying one uniform percentage count.

## 5. Source of truth: do not turn old data into new policy

Reconciliation is trustworthy only when the **authoritative source** of each attribute is defined.

| Attribute | Design-preferred source | Notes |
| --- | --- | --- |
| Employment/contract relationship and effective dates | HRIS / partner management system | May carry future events and temporary suspensions. |
| Subject identifier | Canonical identity store / IAM | Never reuse IDs; protect linkages. |
| Account at new IdP | Target IdP | Use exact issuer/tenant/account ID. |
| Baseline job permissions | Approved role/entitlement catalog | Current baseline, do not copy excess legacy grants verbatim. |
| Exception permissions and expirations | IGA/PAM/approval system | Retain only unexpired, properly scoped exceptions. |
| Owner/resource/tenant | Business application / resource registry | Never trust client-asserted tenants. |
| Effective permissions | Target app/cloud/DB permission-read APIs | Account for inheritance, ACLs, denies, and local roles. |
| Active sessions/credentials | IdP, applications, token/secret systems | Offline-signed tokens have specific observation/revocation limits. |
| JML outcomes | Orchestrator + target readback | A sent command does not substitute for confirmation. |

**Example:** HRIS shows a contractor's agreement expired yesterday, yet the legacy IdP still reads `ACTIVE` due to a sync failure. Copying `ACTIVE` to the new IdP and calling it "accurate migration" preserves a security flaw. Desired state must come from **active relationships and current policies**, not flawed legacy values.

## 6. Identity linkage keys when changing IdPs

A major challenge is **account identifiers changing** while the organization must keep them tied to the same subject.

Example:

```text
HRIS personId: P-1842
Legacy IdP:
    issuer: https://legacy-idp.example.org
    subject: legacy-88421
    accountId: old-acct-210

New IdP:
    issuer: https://new-idp.example.org
    subject: new-194032
    accountId: new-acct-809

Target ERP:
    externalId: P-1842
    accountId: erp-u-5521
```

Reconciliation must rely on **verified mappings** from the authoritative source to each account, never solely on email, name, or standalone `sub` values.

### 6.1. Why is email a dangerous reconciliation key?

Emails change due to name changes, domain changes, department transfers, or reassignment. Two service accounts may also share a contact email. Matching purely by email can cause tools to:

- Merge two distinct people into one identity.
- Create duplicate accounts for one person.
- Assign a predecessor's permissions to a new hire reusing an old email.
- Miss accounts when users change aliases mid-cutover.

Prefer stable keys like `personId`/`canonicalSubjectId` or verified source IDs. For federation/OIDC, always evaluate **`issuer + subject`**, never treating `sub` as globally unique across IdPs.

### 6.2. Mapping tables must be managed as security data

Illustrative table:

| Canonical subject | Legacy IdP subject | New IdP subject | Target account | Status |
| --- | --- | --- | --- | --- |
| `P-1842` | `legacy-88421` | `new-194032` | `erp-u-5521` | MATCHED |
| `P-1843` | `legacy-99290` | Missing | `erp-u-5522` | MISSING_TARGET |
| `P-1844` | `legacy-30011` | Two new accounts | Undetermined | DUPLICATE_CANDIDATE |

`DUPLICATE_CANDIDATE` cases require evidence-based resolution—**never auto-pick the closest email**. You may need to inspect HR records, linkage status, and account creation audit trails.

### 6.3. Identifying identity-level discrepancies

- **Missing target:** an entitled subject lacks an account at the target.
- **Unexpected target:** a target account does not belong to any approved subject/account type.
- **Duplicate identity:** one subject links to multiple accounts without justification.
- **Wrong-person linkage:** an account is tied to the wrong subject; very high risk.
- **Wrong tenant:** right person's account sits in the wrong tenant/org.
- **Status mismatch:** relationship is `TERMINATED`, yet new account is `ACTIVE`.
- **Attribute drift:** wrong department, manager, sponsor, or policy attributes.

Not every "multiple accounts" case is an error: a person may intentionally have a separate admin account. Still, every account must have an explicit **purpose, owner, and linkage**, rather than being arbitrarily merged into one overly broad account.

## 7. Capturing baselines and defining migration windows

Post-cutover reconciliation needs to know **what point in time it compares against**. If source data changes continuously, pre-migration snapshots and post-cutover observed states can differ due to **valid** changes.

A plan might look like:

```text
T0: Capture baseline of legacy accounts / grants / app mappings.
T1: Record watermark of the JML event stream.
T2: Migrate data + SSO/SCIM configs to target.
T3: Execute planned auth / provisioning cutover.
T4: Apply JML deltas occurring within (T1, T3].
T5: Read actual state from new IdP and target apps.
T6: Reconcile desired vs observed + inspect legacy residual.
T7: Remediate, re-verify, decide wave closure/hypercare.
```

These timestamps are conceptual. For wave-based migrations, each wave may maintain its own baseline and watermark.

### 7.1. Watermarks do not mean halting JML processing

In practice, hires, department transfers, and departures keep happening during migration. The plan must state:

- Which source is **authoritative** in each phase?
- Which changes undergo a **controlled freeze**, and which must be processed immediately?
- Which event ID, source version, or offset marks the synced boundary?
- Which events replay after cutover?
- How are duplicate grants or stale events prevented?
- Who is authorized to handle emergency changes while the new provisioning path is stabilizing?

**Never freeze urgent Leaver requests** merely to simplify migration. Maintain a prioritized, tested revocation path across all systems still permitting access.

### 7.2. Legitimate changes vs. anomalous changes

If a Mover occurred after baseline and before readback, a role difference can be **valid**. Therefore, comparisons must reconstruct desired state **as of the evaluation time**, incorporating effective events, rather than demanding exact equality with the old snapshot.

## 8. Comparing identities, accounts, and statuses

Illustrative verification table:

| Check | Desired state | Target observed state | Conclusion |
| --- | --- | --- | --- |
| Active subject | 1 appropriate business account | 1 rightly mapped account | PASS |
| Pre-start hire | No production access yet | `ACTIVE` account with app roles | EXCESS_ACCESS |
| Expired contractor | Account/access disabled | `ACTIVE` account | CRITICAL |
| User switched tenants | New tenant per source | Still in old tenant | WRONG_SCOPE |
| User with separate admin account | Regular + admin account per policy | Both accounts rightly linked | PASS |
| Person with no valid relationship | Zero access paths | Local SaaS account exists | ORPHAN_CANDIDATE |
| User changed email | One canonical subject | Two accounts due to old/new aliases | DUPLICATE_CANDIDATE |

### 8.1. Statuses should not be reconciled with a single Boolean

A source may distinguish `PENDING, ACTIVE, SUSPENDED, TERMINATED`, while a target IdP supports only `enabled/disabled`. Maintain an **approved status mapping table**, for example:

| Source lifecycle | Desired target status | Usage restrictions |
| --- | --- | --- |
| PENDING, pre-start date | Account may be pre-provisioned without opening production access | Per onboarding policy. |
| ACTIVE | Enabled with corresponding baseline | Must still check entitlements/scope. |
| SUSPENDED | Access blocked per policy | Do not let old jobs reopen permissions. |
| TERMINATED | Disabled/deprovisioned per policy | Revoke sessions/credentials independently. |

Remember that **disabling an account in the IdP does not automatically invalidate all app access tokens and sessions**.

## 9. Reconciling roles, groups, and effective permissions

Role counts or group names are insufficient to conclude permission equivalence. Compare across layers:

1. **Role catalog:** does the new role represent the same business responsibilities?
2. **Permission set:** were actual actions expanded or narrowed?
3. **Scope:** tenant, project, namespace, data classification, resource owner.
4. **Inheritance:** nested groups, inherited roles, resource policies, direct ACLs.
5. **Conditions:** ABAC, SoD, limits, effective windows, MFA/context where applicable.
6. **Direct grants:** manually assigned permissions outside groups/SCIM.
7. **Deny semantics:** explicit deny rules and policy-combining behavior at the target platform.
8. **Sessions/tokens:** do old tokens carry stale claims or permissions?

### 9.1. Scenario: identical role names with different permissions

Legacy:

```yaml
role: SUPPORT_AGENT
permissions:
  - ticket:read-assigned
  - ticket:reply-assigned
scope:
  tenant: TENANT-A
```

Target:

```yaml
role: SUPPORT_AGENT
permissions:
  - ticket:read-all
  - ticket:reply-all
  - customer:export
scope:
  tenant: "*"
```

**Conclusion:** the role names match, yet effective permissions **expanded dramatically**. Counting users in `SUPPORT_AGENT` would falsely report PASS.

### 9.2. Comparing via normalized permissions

You can build a **canonical access representation** for permissions instead of comparing vendor-specific role strings:

```json
{
  "subjectId": "P-1842",
  "targetSystem": "ticketing",
  "action": "ticket:read",
  "resourceScope": {
    "tenantId": "TENANT-A",
    "projectIds": ["ALPHA"]
  },
  "constraints": {
    "onlyAssignedTickets": true
  },
  "validUntil": "2027-02-01T00:00:00Z",
  "grantSource": "BASELINE_ROLE"
}
```

This is a **conceptual** representation, not direct configuration for all platforms. To be valid, normalization must preserve differences in wildcards, conditions, denies, inheritance, and time validity.

### 9.3. Discrepancies must be clearly categorized

Use categories such as:

```text
MISSING_REQUIRED_ACCESS = desired permission absent at target
EXCESS_ACCESS          = target holds permissions beyond desired
SCOPE_EXPANSION        = same action, broader scope
SCOPE_REDUCTION        = same action, narrower scope
CONDITION_DRIFT        = lost or altered ABAC/SoD conditions
STALE_LEGACY_ACCESS    = old system still allows access post-cutover
UNKNOWN_EFFECTIVE      = insufficient data to conclude
```

**EXCESS_ACCESS, SCOPE_EXPANSION, and CONDITION_DRIFT** on sensitive resources can be worse than a missing role. Yet **MISSING_REQUIRED_ACCESS** on mission-critical systems can also cause severe disruption; prioritize by risk rather than a rigid fixed order.

## 10. Reconciling ABAC attributes and tenant boundaries

A migration may alter field names, value conventions, or attribute formats. Examples:

| Legacy attribute | Target attribute | Potential defect |
| --- | --- | --- |
| `department=FINANCE` | `orgUnit=Finance` | Case mismatch or organizational hierarchy error. |
| `tenant=ACME-A` | `tenantId=101` | Tenant mix-up if numeric IDs are reused across environments. |
| `employeeType=CONTRACTOR` | `workerCategory=EXTERNAL` | Partner permissions elevated to employee permissions. |
| `location=VN` | `region=APAC` | Access scope unintentionally widened. |
| `clearanceLevel=2` | `classification=INTERNAL` | Non-equivalent classification ordering. |
| `managerId` | `approverId` | Confusing reporting manager with data approval authority. |

Transformations need a **mapping spec**, owner, and test cases. Never assume equivalence simply because names look alike.

### 10.1. Testing policies on real resources

Suppose a user holds role `DOCUMENT_READER`. Tests must verify:

- Read assigned document in tenant A → **ALLOW** per policy.
- Read document in tenant B → **DENY**.
- Read document in unjoined project → **DENY**.
- Bulk export sensitive data without dedicated entitlement → **DENY**.
- After Mover changes projects → old permissions are revoked on time.

Test at the **API/backend and data layer**, not merely by checking hidden UI buttons or menus.

### 10.2. Access policies must be versioned

Test records should store `policyVersion`, resource/attribute states used, and decision timestamps. If a policy changed during migration, distinguish **approved changes** from **unplanned drift**.

## 11. Reconciling Joiners, Movers, and Leavers during and after cutover

A new IAM system may look fine at import time yet drop an HR event when sync streams switch. Therefore, reconcile by **lifecycle events**, not just snapshots.

### 11.1. Joiner

For each Joiner in the migration window:

1. Identify canonical subject from HR/partner source.
2. Check `effectiveStartAt` and relationship status.
3. Confirm account creation and proper mapping in the new IdP.
4. Verify baseline roles under current policy.
5. Confirm SCIM/APIs provisioned accounts and entitlements in needed apps.
6. Confirm production permissions were not activated before effective date.
7. Flag errors if target account is missing, duplicated, or in the wrong tenant.

### 11.2. Mover

For each Mover:

- Determine **before and after** permission sets from source and policy.
- Identify permissions to add/remove, especially privileges and local ACLs.
- Verify the latest event was processed by exact **`sourceVersion`**.
- Verify new permissions at target and old permissions removed at both target and legacy.
- Handover exceptions need scope, owner, approval, and `validUntil`.
- Evaluate **Separation of Duties (SoD)** for conflicting roles.

**Scenario:** A Mover occurs at 09:00; migration accidentally replays an old event at 09:05 and re-adds the revoked support group. Ensure event streams are **idempotent** and reliably ordered so stale state is never restored just because it arrived later.

### 11.3. Leaver

For each Leaver:

- Verify the lock timestamp per authoritative source.
- Verify old and new IdPs blocked access within required scope.
- Verify SCIM/API deprovisioning across all targets.
- Inspect sessions, refresh tokens, PATs, SSH keys, API keys, and local accounts.
- Confirm resource/ownership handovers were handled.
- Measure elapsed time **from effective time to actual access termination**.

Never report a Leaver complete if ERP is disabled while a Git token or VPN still works without a valid approved exception.

## 12. SCIM data post-migration: state sync or merely structure copy?

SCIM typically syncs Users/Groups and attributes between identity providers and service providers. During migration, connector configs may change:

- Were target account IDs preserved or regenerated?
- Are `externalId` or linkage keys set properly?
- Does `active=false` sync accurately on Leavers?
- Were group memberships duplicated or dropped?
- Does the app map groups to roles under old or new rules?
- Does SCIM manage all permissions or only a subset of roles?
- Do retries spawn a second account?
- Are commands applied synchronously or processed asynchronously by the app?

### 12.1. Target readback flow

```mermaid
sequenceDiagram
    participant J as JML/IGA
    participant C as SCIM Connector
    participant T as Target App
    participant R as Reconciliation
    J->>C: Desired account + groups
    C->>T: Provision / PATCH
    T-->>C: API response
    C-->>J: Provisioning outcome
    R->>T: Read user / memberships
    T-->>R: Observed account and groups
    R->>R: Compare desired vs observed
    R-->>J: PASS / DRIFT / UNKNOWN
```

An HTTP success response does not replace **effective permission verification**, especially in apps with local roles or separate sessions.

### 12.2. Detecting connectors still writing to legacy

A common cutover failure is the source system continuing to send provisioning to an old connector while another connector writes to the new target. This can cause **split-brain identity management**: accounts in the two IdPs diverge.

Determine:

1. Which connector is the **authoritative writer** in each phase.
2. Are there bidirectional writes or reverse syncs?
3. Can forwarded/synced events create loops?
4. Have unused old write paths been locked?
5. If parallel execution is still required, are conflict rules and an end date defined?

## 13. Reconciling SSO, sessions, and residual tokens

Moving to a new IdP is more than swapping a login screen. Applications may need updates to issuers, metadata, certificates, audiences, subject mappings, and session-issuing logic.

### 13.1. Scenarios to check

| Scenario | Expectation |
| --- | --- |
| Active user, right role | Signs in via new IdP and accesses only rightly scoped resources. |
| User without app role | Authentication may succeed, yet app access is explicitly denied. |
| Departed Leaver | Cannot create new sessions; old sessions handled per policy. |
| Token issued by old issuer | Accepted only if transition policy still allows within approved scope. |
| Token issued by new issuer | App validates issuer, audience, signature, expiry, and required claims. |
| Logout/account lock | Check both IdP sessions and local sessions in critical apps. |
| Account mapping changed | Never connects old user to another person's account. |
| Break-glass | Governed emergency path remains available if new IdP fails. |

### 13.2. Tokens issued before cutover

For example, an app accepts JWTs from the old issuer during a transition period. Post-cutover, **two token issuers** with differing assurance levels may exist. Decide deliberately:

- Is the old issuer still permitted, for which **audiences and duration**?
- Do any endpoints verify signatures without checking issuer/audience?
- How do you revoke trust in the old issuer without causing unnecessary outages?
- For offline-validated access tokens, how long is the remaining validity window until `exp` without live state checks?
- Which mechanisms handle refresh tokens and local sessions?

Never claim "old account locked" means **all old tokens and sessions were revoked instantaneously** if the target system lacks that capability.

## 14. Workload identities, service accounts, and non-human access paths

Migrations easily overlook non-human identities because they do not appear on employee rosters. Yet service accounts, bots, CI/CD pipelines, and API keys often hold broad production privileges.

Reconciliation must know:

| Field | Question |
| --- | --- |
| Workload ID | Which service/job uses it? Does it have per-environment identities? |
| Owner | Is the accountable team/person still active? |
| Credential | Are API keys, secrets, certificates, or federated identities still valid? |
| Scope | Permissions in cloud, databases, buckets, queues, and secret stores? |
| Environment | Are dev/staging/prod sharing credentials? |
| Trust | Did issuer/audience, workload federation, or mTLS identity change? |
| Lifetime | Do long-lived credentials need rotation, or do temporary/JIT rights need expiry? |
| Legacy | Can old secrets or service principals still access targets? |
| Evidence | Does the service run successfully without retaining excess admin rights? |

### 14.1. Example of a safe migration

Job `billing-reporter-prod` previously used a shared API key to read the database and write reports. Post-migration, it moves to workload identity federation with read access on the reporting table and write access to the designated bucket.

Reconciliation proves not just "the job succeeded," but that:

1. The new job runs under the **right workload identity, source, and environment**.
2. Permissions cover only approved resources and actions.
3. Actor/run/owner logs exist for auditing.
4. The legacy API key is revoked or within an approved transition window.
5. Test/staging jobs cannot impersonate the production identity.
6. When human owners leave the team, service account ownership transfers or follows lifecycle policy.

### 14.2. Do not break services when cleaning up credentials

Never revoke an unclear production secret without verification and trigger an outage. Investigate dependencies, owners, real usage paths, rotation plans, and rollback tests. For suspected compromised secrets or emergencies, prioritize containment per incident response procedures.

## 15. Reconciling privileged access, JIT, PAM, and break-glass

Admin privileges demand rigorous checks during and after migration:

- Did old IdP admins automatically become new IdP admins?
- Did group mappings accidentally create global admin rights?
- Do PAM accounts still tie to real human identities, approvals, and sessions?
- Are JIT rights scoped and auto-expiring?
- Do break-glass credentials work on the new system without becoming daily admin paths?
- Were legacy roles, local admins, SSH/sudo, and database superusers reviewed?
- Does anyone hold admin rights on **both platforms** beyond the transition window?

Example:

```text
Legacy: role CLOUD_OPS_READER -> view cluster status only
Target: role CLOUD_OPERATOR   -> view, deploy, delete workloads

Result: ROLE_MAPPING_NOT_EQUIVALENT
Do not self-declare these permissions equivalent.
```

For privileged access, run **negative authorization tests**: read-only users cannot deploy/delete, tenant A users cannot touch tenant B resources, and expired JIT cannot restart services.

## 16. Classifying and prioritizing discrepancies

A large migration can surface thousands of differences; they cannot be tackled randomly. Classify by **misuse exposure, impacted data, scale, confidence level, and mitigation effectiveness**.

| Discrepancy type | Example | Priority direction |
| --- | --- | --- |
| **Wrong identity / wrong tenant** | Account A linked to subject B; tenant A user reads tenant B. | Block immediately, emergency investigation. |
| **Privilege escalation** | Viewer role becomes admin or SoD constraints dropped. | Very high priority, isolate expanded access. |
| **Leaver residual access** | Departed employee still uses PAT/token/local app. | High priority, revoke and investigate. |
| **Missing critical access** | On-call cannot access production recovery capabilities. | High operational priority, controlled rescue path. |
| **Duplicate active accounts** | One person holds two accounts with diverging rights. | Verify mapping, block misassignment/bypass paths. |
| **Role/attribute mismatch** | Wrong department leads to wrong scope. | Triage by impacted resources. |
| **Missing low-risk entitlement** | User cannot view a non-critical app. | Handle per appropriate SLA. |
| **Unknown evidence** | Unable to read effective permissions from a SaaS app. | Do not mark PASS; assign owner and investigation deadline. |

### 16.1. Finding statuses should be explicit

Use states such as:

```text
OPEN -> TRIAGED -> REMEDIATION_IN_PROGRESS
                  -> AWAITING_TARGET_CONFIRMATION
                  -> RESOLVED_VERIFIED

OPEN -> ACCEPTED_EXCEPTION (approved, scoped, expiresAt)
OPEN -> FALSE_POSITIVE (evidence-backed)
OPEN -> NOT_OBSERVABLE (tracked gap, not PASS)
```

A finding reaches **RESOLVED_VERIFIED** only with solid evidence that the target reached desired state. Running a remediation script without target readback is merely **remediation attempted**, not verified closure.

### 16.2. Do not auto-remediate all discrepancies

A discrepancy may reflect a legitimate business change arriving late. Wiping permissions against an old snapshot can disrupt work or remove needed rights. For unjustified sensitive access, policy may require immediate temporary blocking; for lower-risk access, verify with owners before altering. Automation must incorporate **sources of truth, versions, idempotency, risk tiers, and readback**.

## 17. Actionable reconciliation algorithm

A sound workflow consists of:

1. **Collect:** pull snapshots from HRIS, old IdP, new IdP, connectors, apps, cloud, databases, and in-scope token systems.
2. **Validate:** check missing data, namespaces, timestamps, schemas, coverage, and mappings.
3. **Normalize:** translate into canonical subject/account/entitlement/resource representations preserving semantics.
4. **Compute desired state:** using authoritative sources, role catalogs, valid exceptions, and JML deltas.
5. **Compute observed state:** read effective access from targets; measure legacy residual separately.
6. **Diff:** classify missing, excess, wrong scope/status, orphan, duplicate, unknown.
7. **Prioritize:** by risk and business impact.
8. **Remediate:** tasks with owner, version, action, and rollback if needed.
9. **Readback:** confirm from target system and run key behavioral tests.
10. **Report:** archive evidence, KPIs, exceptions, and wave sign-off decision.

```mermaid
flowchart TD
    A[Collect authoritative + target + legacy] --> B[Validate and normalize]
    B --> C[Compute desired]
    B --> D[Compute observed + residual]
    C --> E[Compare]
    D --> E
    E --> F{Diff?}
    F -->|No| G[Evidence PASS]
    F -->|Yes| H[Classify risk and owner]
    H --> I[Remediate or approve exception]
    I --> J[Readback target and test]
    J --> E
    G --> K[Wave acceptance report]
```

### 17.1. Illustrative pseudocode

```text
reconcile(subjectId, asOf):
    source = authoritativeIdentityState(subjectId, asOf)
    desired = policyEngine.computeDesired(source, approvedGrants(asOf))

    mappedAccounts = verifiedAccountMappings(subjectId)
    observed = collectTargetEffectiveAccess(mappedAccounts, asOf)
    residual = collectLegacyActiveAccess(mappedAccounts, asOf)

    if not observed.hasRequiredCoverage():
        createFinding("UNKNOWN_EFFECTIVE", subjectId)
        return INCOMPLETE

    differences = semanticDiff(desired, observed)

    for diff in differences:
        finding = classify(diff, subjectId, resourceRisk(diff))
        registerFindingWithEvidence(finding)

    for path in residual.activePaths:
        registerFindingWithEvidence(
            type = "STALE_LEGACY_ACCESS",
            subjectId = subjectId,
            path = path
        )

    return summaryFor(subjectId)
```

This is conceptual **pseudocode**, not a complete production algorithm. Real implementations must solve timezones, snapshot consistency, secrets, pagination, API rate limits, retries, CAS/versioning, asynchronous outcomes, cross-system transactions, and least privilege for the reconciler itself.

### 17.2. "Semantic diff" beats "string diff"

Two policies may differ in syntax yet be **behaviorally equivalent**, or share a name yet **grant different real access**. Semantic diff must understand:

- wildcards and inheritance.
- allow/deny precedence.
- role vs. permission granularity.
- ABAC conditions and resource relationships.
- temporal validity.
- namespaces/tenants/projects.
- role-independent access paths.

Never flatten all permissions into scopeless permission string lists and call it complete reconciliation.

## 18. Dataset example and discrepancy detection

Suppose a migration wave covers five identities:

| Subject | Desired | Target observed | Legacy residual | Finding |
| --- | --- | --- | --- | --- |
| `P-1001` | ACTIVE, `ticket:read` tenant A | Accurate | None | PASS |
| `P-1002` | TERMINATED, no access | ACTIVE, `ticket:read` | Old session active | LEAVER_RESIDUAL |
| `P-1003` | ACTIVE, `invoice:read` tenant A | `invoice:read` tenant A+B | None | SCOPE_EXPANSION |
| `P-1004` | ACTIVE, `cloud:read` project X | Missing target account | Unknown | MISSING_TARGET |
| `service:reporter` | Read dataset X, write bucket Y | Cloud admin role | Old API key active | PRIVILEGE_ESCALATION + LEGACY_CREDENTIAL |

Takeaway: comparing **5 source records against 5 target records** would pass on headcount, yet four serious discrepancies exist. **Record count** is a structural check, not a security indicator.

### 18.1. A useful finding record

```json
{
  "findingId": "IAM-MIG-008-104",
  "waveId": "WAVE-03",
  "subjectId": "P-1003",
  "targetSystem": "ERP",
  "findingType": "SCOPE_EXPANSION",
  "desired": {
    "action": "invoice:read",
    "tenants": ["TENANT-A"]
  },
  "observed": {
    "action": "invoice:read",
    "tenants": ["TENANT-A", "TENANT-B"]
  },
  "severity": "HIGH",
  "evidenceRef": "ev-92a",
  "ownerTeam": "finance-iam",
  "status": "OPEN",
  "detectedAt": "2026-12-03T03:00:00Z"
}
```

This record must link to the **desired source**, observed evidence, policy/mapping version, and remediation history. Do not copy sensitive personal dossiers into tickets.

## 19. SQL examples to detect state-drifted accounts

Suppose data has been normalized into reconciliation tables. Fields are a **hypothetical schema**:

- `desired_identity(subject_id, expected_status, expected_tenant)`.
- `target_account(target_system, subject_id, target_account_id, observed_status, observed_tenant)`.
- `approved_account_exception(subject_id, target_system, expires_at)`.

Find missing accounts or wrong status/tenant:

```sql
-- Illustrative SQL. Data types and syntax may require adjustment per DBMS.
SELECT
    d.subject_id,
    t.target_account_id,
    d.expected_status,
    t.observed_status,
    d.expected_tenant,
    t.observed_tenant,
    CASE
        WHEN t.target_account_id IS NULL THEN 'MISSING_TARGET'
        WHEN d.expected_status <> t.observed_status THEN 'STATUS_MISMATCH'
        WHEN d.expected_tenant <> t.observed_tenant THEN 'TENANT_MISMATCH'
        ELSE 'MATCHED'
    END AS finding_type
FROM desired_identity AS d
LEFT JOIN target_account AS t
  ON t.subject_id = d.subject_id
 AND t.target_system = 'ERP'
WHERE t.target_account_id IS NULL
   OR d.expected_status <> t.observed_status
   OR d.expected_tenant <> t.observed_tenant;
```

**Limitation:** the example assumes one target account per subject in ERP. If one person holds multiple valid accounts or the target lacks `subject_id` directly, join via a **verified mapping table** with system/tenant uniqueness rules. This SQL also does not inspect roles, groups, ACLs, tokens, or actual entitlement state.

### 19.1. Finding target accounts without a matching subject

```sql
SELECT
    t.target_system,
    t.target_account_id,
    t.subject_id,
    t.observed_status
FROM target_account AS t
LEFT JOIN desired_identity AS d
  ON d.subject_id = t.subject_id
WHERE d.subject_id IS NULL;
```

These results are **orphan candidates** to classify, not automatically confirmed bugs. A valid service account or emergency account might be absent from the employee table; it must still have a **separate identity source and owner** in the desired state dataset.

### 19.2. Identifying excess and missing grants

If two canonical grants tables share the same structure, compare via anti-join or DBMS-compatible set operators:

```text
EXCESS = observed_effective_grants - desired_effective_grants
MISSING = desired_effective_grants - observed_effective_grants

A normalized grant must include at minimum:
  subject, targetSystem, action, resourceScope, conditions, validity
```

Comparison requires approved semantic equivalence rules; never use simple string subtraction when wildcards, denies, or inheritance alter meaning.

## 20. Scheduling reconciliation: one-off or continuous?

A single check right after cutover is insufficient because:

- Provisioning may run asynchronously or slowly.
- JML events arrive late or retry repeatedly.
- Users still hold sessions/tokens from the old system.
- Role/attribute mappings get tuned during hypercare.
- Some apps have independent caches or sync schedules.
- Local access may be granted manually during cutover firefighting.

A reference cadence, to be tuned by risk:

| Phase | Goal | Evidence type |
| --- | --- | --- |
| Immediately post-cutover | Block blatant identity mismatches and dangerous permissions. | High-risk diffs, SSO/ABAC/SoD smoke tests. |
| Early hypercare | Resolve provisioning lag, mappings, and missing/excess access. | Reconciliation runs, error queues, owner actions. |
| Extended hypercare | Catch late events, legacy tokens, and manual grants. | Residual access scans, event replay evidence. |
| Steady-state operations | Prevent IAM state from drifting back. | Periodic access reviews, event-driven reconciliation. |

Avoid enforcing one **fixed cadence across all systems**. Privileged systems and Leavers may require near-real-time checks/revocation; lower-risk apps can follow a lighter SLA schedule.

## 21. Rollback, parallel execution, and preventing restoration of old access

If critical migration defects occur, an organization may trigger **rollback** or fail back temporarily to the old IdP. This is when previously revoked access easily resurfaces.

### 21.1. Rollback does not mean reverting all state to an old snapshot

Suppose after the legacy snapshot, an employee became a Leaver. Rolling back by restoring the prior snapshot verbatim could flip the departed person's account back to `ACTIVE`.

Critical rules:

1. Keep **HR sources and recent JML events** as authoritative data.
2. During rollback, re-apply or preserve newer access-blocking events.
3. Verify two writers are not concurrently granting conflicting access.
4. Revoke sessions/credentials no longer valid under policy.
5. Log the rollback event, timestamp, approver, and blast radius.
6. Re-reconcile access after rollback; never treat technical rollback success as control completion.

### 21.2. Parallel operation creates duplicate access paths

During a parallel run, if both IdPs issue roles/claims accepted by apps, users may hold **two entry paths**. Determine:

- Which issuers' tokens are applications trusting?
- Are groups/roles provisioned in both systems?
- When removing access in the new system, can legacy re-grant it?
- On what date does the parallel acceptance window end?
- Is there evidence that old trusts/connectors are off and old credentials disabled?

A safe rollback plan focuses on **maintaining policy-compliant access blocks**, not merely restoring availability.

## 22. Post-migration acceptance criteria

Criteria must be defined **before declaring a wave complete**. Example checklist:

- [ ] 100% of in-scope privileged identities have verifiable mappings and valid owners.
- [ ] Zero unresolved wrong-person mappings or cross-tenant exposures.
- [ ] Zero unresolved critical Leaver residual access per policy.
- [ ] All dangerous **EXCESS** permissions blocked or covered by approved, scoped, time-bound exceptions.
- [ ] All mandatory apps have entitlement readback or documented alternative verification.
- [ ] JML events within the cutover window reconciled, zero dropped, and zero old permissions restored.
- [ ] Role/ABAC/SoD mappings pass critical negative authorization tests.
- [ ] Service accounts and workloads have owners, scopes, credentials, and legacy cleanup plans.
- [ ] Emergency/break-glass mechanisms tested and monitored.
- [ ] Open findings have owners, risk tiers, deadlines, and risk acceptance approvals where needed.
- [ ] Dashboards/reports record scope, snapshot time, source version, evidence refs, and limitations.
- [ ] Hypercare plans, drift monitoring, rollback, and operational responsibilities handed over.

**Note:** concrete figures or thresholds such as "100% critical identities" are **illustrative target criteria**, not mandatory defaults for every enterprise. Actual acceptance levels must be approved based on risk, compliance obligations, and migration scope.

### 22.1. Never conflate "PASS", "EXCEPTION", and "UNKNOWN"

- **PASS:** evidence proves the target state was achieved.
- **ACCEPTED_EXCEPTION:** discrepancy temporarily approved by an authorized person, with scope, expiry, and compensating controls.
- **UNKNOWN:** lacking data or verification capability; **never PASS**.
- **FAIL:** discrepancy exceeds allowable thresholds or violates mandatory conditions.

If an app lacks an API to query effective permissions, use manual verification or policy-approved access evidence. Reports must transparently state **coverage and limits**, never auto-filling PASS.

## 23. Audit evidence and post-migration traceability

Each reconciliation run should carry an **identifier, timestamp, scope, and data versions**.

Illustrative metadata record:

```yaml
reconciliationRunId: REC-W03-20261203-01
waveId: WAVE-03
asOf: "2026-12-03T03:00:00Z"
sourceWatermark: HRIS-EVENT-88420
policyVersion: identity-policy-2026-12
mappingVersion: migration-map-v7
systems:
  - new-idp
  - erp
  - ticketing
  - cloud-iam
legacySystems:
  - legacy-idp
status: COMPLETED_WITH_FINDINGS
```

Evidence must connect:

- **Input:** desired source, observed snapshots, account mappings, watermark.
- **Transformation:** mapping, policy/normalizer versions, and exclusion rules.
- **Finding:** subject/entitlement/resource, discrepancy type, severity, evidence ref.
- **Decision:** remediation, owner, exception approval, or risk acceptance.
- **Execution:** API/tasks executed, outcomes, and retries.
- **Verification:** readback and actual behavioral tests, timestamp.
- **Closure:** who closed the finding, justification, final state, and related events.

Never put passwords, access tokens, secrets, private keys, or copies of sensitive data inside evidence stores. Enforce role-based viewing, retention periods, integrity protection, and access/export logging on critical evidence.

## 24. Reconciliation quality metrics

| Metric | Interpretation | Blind spots if misread |
| --- | --- | --- |
| **Identity match coverage** | In-scope subjects with verified target mappings / total to migrate. | Masks duplicates and wrong-person if counting rows only. |
| **Account status match rate** | Accounts matching policy status / accounts checked. | Misses app-local status or standalone sessions. |
| **Effective access match rate** | Verified matching permission/scope/condition sets / total checked. | Identical role names with diverging permissions. |
| **Critical excess privilege count** | Unresolved high-risk excess privilege discrepancies. | Admin rights via inherited groups. |
| **Leaver residual access count** | Access paths still active past revocation cutoff. | Tokens, PATs, local accounts outside SCIM. |
| **JML event replay/coverage** | Cutover-window events processed & confirmed / total source events. | Late or out-of-order events. |
| **SCIM provisioning confirmation rate** | Targets with readback matching desired / provisioning tasks needing confirmation. | API `200` while target state differs. |
| **Reconciliation observability coverage** | Systems with sufficient data to evaluate / total in-scope systems. | Reporting Unknown as PASS. |
| **Mean/percentile time-to-remediate** | Detection to verified fix completion by risk tier. | Script finished without readback. |
| **Legacy decommission readiness** | Old access paths closed & verified / total needing closure. | Old IdP still a trusted issuer. |
| **Service identity ownership coverage** | Workloads/service accounts with verified owner / total non-human identities. | Orphan keys and privileged pipelines. |
| **Access review exception age** | Duration unresolved permissions remain open. | Exceptions lingering indefinitely. |

Always report **denominators, wave, cutoff timestamp, identity type, system tier**, and UNKNOWN states. An enterprise-wide average can mask a severe defect on a Tier 0 system.

## 25. Runbook for resolving a post-migration finding

**Finding:** employee `P-1003` can view tenant B invoices, whereas policy permits only tenant A.

**Step 1 – Scope and risk:** locate target account, tenant B resources, actual permissions, and exploitability. If active cross-tenant exposure exists, apply emergency mitigation per procedure.

**Step 2 – Verify identity:** cross-check canonical subject, issuer, and account mapping; do not mis-merge accounts.

**Step 3 – Compute desired state:** from current HRIS role, entitlement catalog, active exceptions, and tenant isolation policy.

**Step 4 – Trace grant path:** IdP groups, SCIM mappings, direct roles, ACLs, resource policies, old tokens. Find where tenant B scope originated.

**Step 5 – Identify root cause:** suppose group `finance-apac` was mis-mapped to `ALL_TENANTS_READER` in the new ERP.

**Step 6 – Remediate at source:** fix role mapping with owner, narrow scope; address active grants/sessions per policy. Never manually remove from one account only to let the connector re-grant it.

**Step 7 – Readback:** retrieve actual roles and permissions in ERP; test invoice access on tenant A (**ALLOW**) and tenant B (**DENY**).

**Step 8 – Expand sweep:** find all other subjects using the flawed mapping; never close a finding on one person while leaving systemic exposure intact.

**Step 9 – Record evidence:** save before/after mapping version, approver, remediation action, block timestamp, and test results.

**Step 10 – Close and monitor:** transition finding to `RESOLVED_VERIFIED`; set up alerts or regression tests to catch recurring bad mappings.

## 26. Practical scenarios

### Scenario A – Record counts match yet wrong people

Legacy IdP had 5,000 accounts; new IdP also has 5,000 accounts. One employee changed email mid-migration and got two target accounts, while one contractor got none.

**Question:** Why did headcount reconciliation falsely report PASS? How do you catch it?

**Hint:** Counts do not prove 1-to-1 identity parity. Use canonical IDs, HRIS sources, `issuer + subject`, and check duplicates/missing/orphans plus per-tenant mappings.

### Scenario B – Same role name yet broader scope

Old `REPORT_VIEWER` role read only Project Alpha reports; new same-named role reads all projects in the tenant. A role-name checker reports PASS.

**Question:** Which comparison is missing?

**Hint:** Compare effective permissions, resource scopes, and ABAC; test requests outside Project Alpha to verify DENY. Role-name checks never replace semantic diffs.

### Scenario C – Leaver occurs mid-cutover

An employee leaves at 18:00; HRIS records the Leaver event, yet the queue delays until 18:10. A snapshot imported to the new IdP at 18:05 still shows `ACTIVE`.

**Question:** What must be done to prevent a residual access window?

**Hint:** Desired state by effective timestamp and authoritative source; replay JML deltas, check source versions, emergency lock, reconcile both legacy/target, measure from 18:00 until confirmed block.

### Scenario D – SCIM synced yet app retains permissions

After a Mover removes a group, SCIM returns success; the SaaS app still holds a manually granted `EXPORT_ADMIN` role inside the app.

**Question:** Which state must be reconciled?

**Hint:** Read effective access inside the app, detect direct roles/ACLs, bring out-of-band grants into inventory and remediation. Provisioning APIs do not govern all grant paths.

### Scenario E – Rollback restores a departed account

After an SSO outage post-cutover, engineers restore a pre-migration legacy snapshot. A newly `TERMINATED` account is re-enabled.

**Question:** Preventive measure?

**Hint:** Keep fresh HRIS/JML authoritative, reapply access-blocking events during rollback, inspect accounts/sessions/tokens on both IdPs, never restore old snapshots blindly.

### Scenario F – Ownerless service account

A CI pipeline still uses an old API key with cloud admin rights post-migration. The production job works, yet nobody knows when the key was created.

**Question:** Is migration complete and safe?

**Hint:** Not yet verifiable as safe. Locate the workload/owner, inspect scope and environment, transition credentials cleanly, and revoke old keys with verification without causing unplanned outages.

### Scenario G – Unable to pull permissions from target SaaS

A SaaS app lacks an API to read effective permissions; reconciliation reports PASS because provisioning threw zero errors.

**Question:** How should this be reported?

**Hint:** Mark `UNKNOWN`/`NOT_OBSERVABLE` with owner, risk tier, resolution deadline, and alternative verification such as controlled access checks or app-exported reports. Never equate missing evidence with safety.

## 27. Post-migration reconciliation anti-patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Counting successful imports and closing migration | Misses wrong-person, duplicates, wrong permissions. | Reconcile canonical identities and effective access. |
| Copying legacy permissions as desired state | Preserves excess access and departed accounts. | Use current HRIS, policies, and approved entitlements. |
| Matching users by email | Wrong person when aliases change or emails are reused. | Stable IDs and verified mappings. |
| Comparing role names, ignoring permissions/scope | New roles expose unintended access. | Semantic diff + negative authorization tests. |
| Ignoring local permissions/ACLs | Movers/Leavers keep backdoor paths. | Inventory all effective grants. |
| Treating SCIM HTTP success as right access | Permissions unapplied or sessions alive. | Target readback and behavioral tests where needed. |
| Freezing all JML changes | Critical Leavers/Movers get delayed. | Watermarks, delta replay, emergency paths. |
| Running two uncoordinated writers | Split-brain, access re-granted via old system. | Clear authoritative writer rules and cutover. |
| Rollback only restores old snapshot | Resurrects departed users' access. | Reapply lifecycle deltas, reconcile post-rollback. |
| Auto-deleting all permissions differing from snapshot | Cuts valid new access, causes outages. | Compute desired from current state and approvals. |
| Forgetting service accounts/PATs | Old credentials linger in production. | Owners, inventory, migration, and revocation evidence. |
| Reporting UNKNOWN as PASS | Misrepresents control posture. | Separate complete data, exceptions, and unobservable gaps. |
| Running reconciliation once at cutover | Misses late events, caches, old tokens. | Hypercare and continuous drift monitoring. |
| Closing findings when script exits OK | Unknown whether target applied it. | Readback + access-path testing. |

## 28. Summary checklist for implementation teams

Before submitting a migration wave for sign-off:

- [ ] Complete catalog of in-scope human, external, and non-human identities.
- [ ] Authoritative sources, canonical keys, and mappings to target IdP/applications.
- [ ] Snapshot timestamps, watermarks, JML deltas, and cutover markers defined.
- [ ] Checks executed for missing, duplicate, wrong-person, wrong-tenant, and orphan accounts.
- [ ] `PENDING/ACTIVE/SUSPENDED/TERMINATED` statuses verified against current policy.
- [ ] Role catalogs and effective permissions compared, including scopes, inheritance, ACLs, ABAC, and SoD.
- [ ] Live SSO, issuer/audience, old-token access, and local sessions tested.
- [ ] SCIM/connectors read back; zero old writers re-granting access accidentally.
- [ ] All Joiners/Movers/Leavers in the cutover window reconciled with evidence.
- [ ] JIT/PAM, break-glass, and standing privileges verified.
- [ ] Service accounts/workloads have owners, scopes, credentials, and legacy cleanup paths.
- [ ] Any remaining active trusts/credentials in the old system documented and handled.
- [ ] Discrepancies classified, owners assigned, time-bound remediation/exceptions in place.
- [ ] All critical/high findings per approval criteria have clear decisions and risk mitigations.
- [ ] `RESOLVED` findings have readback and appropriate positive/negative tests.
- [ ] Reconciliation rates and evidence coverage explicitly state denominators, UNKNOWNs, and out-of-scope items.
- [ ] Rollback plan preserves revoked JML access.
- [ ] Hypercare plan and post-handover reconciliation schedule established.
- [ ] Audit trails, run metadata, policy/mapping versions, and evidence protected.
- [ ] Unverified gaps disclosed honestly prior to wave-closure decisions.

## 29. Key takeaways

**Post-migration reconciliation** proves **IAM state after cutover matches currently effective relationships and permissions**, rather than merely confirming imported record counts. You must check **identity mappings, account statuses, effective permissions, resource scopes, JML events, SSO/SCIM, sessions/tokens, local permissions, and legacy credentials**.

For **Joiners**, prove new hires get the right permissions without early activation. For **Movers**, prove new permissions were granted and old permissions removed. For **Leavers**, prove access paths—including tokens/PATs and local accounts—were handled by the effective time. For **service accounts**, ensure owners, scopes, and old-credential revocation evidence.

Safe decisions rest on **sources of truth, semantic comparisons, readback evidence, discrepancy classification, live testing, and auditing**, not on green checkmarks from a migration tool.

The most important question when closing a wave is: **"If a principal can or cannot perform an action today, can we explain it under current policy and prove at the target system that it is the exact intended outcome—with zero unlawful access paths remaining from the old system?"**
