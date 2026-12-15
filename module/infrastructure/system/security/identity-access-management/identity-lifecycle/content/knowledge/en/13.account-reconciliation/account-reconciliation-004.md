# Detecting Excess Accounts in Account Reconciliation

## 1. Concept and Objective

In **Identity and Access Management (IAM)**, **account reconciliation** is the process of comparing accounts and permissions existing in target systems against the identity state, employment relationship, and permissions that **should exist** per policy. **Detecting excess accounts** means identifying accounts that lack a valid basis to continue existing or retaining access within the managed scope.

For example, employee A has left the company and was locked in the Identity Provider (IdP), yet a legacy accounting application still has an active local account for A. If that account is no longer sponsored by a valid relationship and can still sign in, it is a high-risk excess account candidate. However, not every account absent from HRIS is excessive: service accounts and emergency accounts can be valid if they have a sponsoring source, an owner, and proper controls.

This lesson belongs to the **Account reconciliation** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The workflow connects the **Joiner–Mover–Leaver (JML)** model, identity proofing and enrollment, provisioning/deprovisioning, **IdP/SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of reducing **residual access**.

### Objects to Distinguish

| Concept | Signal | Preliminary conclusion |
|---|---|---|
| **Expected account** | Has valid identity/owner, purpose, permissions, and relationship | Not excessive |
| **Orphan account** | Cannot find a reliable owner, identity, or sponsoring relationship | High suspicion, must verify |
| **Unauthorized account** | Created outside approvals or policy | Requires investigation/revocation by risk |
| **Residual account** | Remains after an event requiring deprovisioning | Potential residual access |
| **Duplicate account** | Multiple accounts for the same purpose outside design | One or more accounts may be excessive |
| **Dormant/stale account** | No observed activity for a long period | A signal, **does not prove excess on its own** |
| **Disabled/retained account** | Locked, record kept for retention or audit | May be valid if no access paths remain |
| **Service/device/break-glass account** | Technical principal or valid exception | Requires separate desired source, not just HRIS |
| **Excess entitlement** | Valid account holding extra groups/roles/permissions | Excess access, not necessarily an excess account |

**Key takeaway:** "not in HRIS," "90 days without login," and "duplicate name accounts" are all **insufficient grounds for automated deletion**. You must determine scope, object type, risk, and actual access capability.

## 2. The Desired State vs. Observed State Problem

**Desired state** consists of the accounts and permissions that **should exist** per authoritative sources, JML relationships, RBAC/ABAC, approvals, exceptions, and expiration dates. **Observed state** consists of the accounts, permissions, and statuses **read from target systems** such as SaaS, directories, cloud, or local servers.

Let:

- \(D\) be the set of accounts that should exist at the target system.
- \(O\) be the set of accounts observed at the target system.
- \(O \setminus D\) be the excess account candidates.
- \(D \setminus O\) be the accounts that should exist but are not yet provisioned.
- \(O \cap D\) be the accounts in both sets, **still needing permission and status reconciliation**.

Comparison is reliable only when records are mapped via **stable identifiers**. Using email or display name as the sole key can produce wrong results when accounts are renamed or addresses are reused.

### Simple Example

| System | Account | Justified in desired state? | Actual state | Initial conclusion |
|---|---|---|---|---|
| ERP | `erp-a104` | Yes | Active, right groups | Valid |
| ERP | `erp-b278` | No | Active | Excess account candidate |
| CRM | `crm-c611` | Yes | Disabled though should be active | Missing provisioning, not excess |
| CRM | `crm-d002` | No | Disabled, kept under retention | Check valid retention |
| Cloud | `svc-data-sync` | Not in HRIS | Active, has service owner | Potentially valid machine identity |
| Directory | `admin-emergency-01` | Not in HRIS | Active under break-glass mechanism | Needs separate control, do not auto-delete |

A completely valid account can still hold **direct grants or inherited roles exceeding the desired state**. Hence, **account reconciliation** must be separated from **entitlement reconciliation**.

## 3. Data Sources for Reconciliation

To conclude an account is excessive, you need **reliable desired-state sources** and **target observed-state sources**. In multi-system environments, no single source is sufficient alone.

| Source | Data provided | Limitations |
|---|---|---|
| **HRIS** | Person ID, employment relation, Joiner/Mover/Leaver, effective dates | Does not cover all contractors or bots |
| **Contract/vendor management** | Contractors, partners, sponsors, expiration dates | May update slowly or involve multiple relationships |
| **IAM/IGA** | Identity ID, account mapping, policies, approvals, exceptions | Policies and sync data may be incomplete |
| **IdP/AD/LDAP** | Users, computer accounts, login status, groups | Does not see all local accounts, sessions, or independent API keys |
| **SaaS SCIM/API** | User/Group, status, and some entitlements | SCIM does not standardize all permissions or session revocation |
| **Cloud IAM/PAM** | Principals, roles, access keys, privileged accounts | Indirect permissions via policies/federation |
| **CMDB/service registry** | Workload/device/service owners, asset lifecycle | Owner may have left or metadata may be outdated |
| **Logs/telemetry** | Authentication and activity evidence | Absence of logs does not prove inability to access |
| **Exception registry** | Special permissions, break-glass, retention, approval expiry | Expired exceptions must be re-reviewed |

### Source Quality Checks

1. **Scope:** which systems, tenants, regions, OUs, account types, and environments are reconciled?
2. **Completeness:** did APIs return full pagination without filtering or rate-limit truncation?
3. **Freshness:** are desired and observed snapshot timestamps close enough? Is there eventual consistency?
4. **Authority:** which source is authoritative for employees, contractors, devices, workloads, and emergency accounts?
5. **Coverage:** does the connector see local accounts, groups, direct grants, tokens, and non-SSO access paths?
6. **Mapping:** which identifiers are used to correlate; is there history of name changes, email changes, rehires, and migrations?
7. **Evidence:** are collection time, connector version, errors, and data gaps stored?

**Snapshots missing pagination or querying the wrong tenant can generate massive false positives.** Bulk revocation must not proceed until data coverage is verified.

## 4. Classifying Excess Accounts and Related Signals

### 4.1. Orphan Accounts

Accounts that cannot be linked to a valid identity, workload, owner, or active sponsoring relationship. For example, a local admin left on a server from an old project without a ticket or owner. Risk is usually high, though you must check whether it is a valid emergency account not yet added to inventory.

### 4.2. Leaver Accounts Retaining Access

A person whose working relationship ended still has an active local account, cloud principal, token, or application session. This is especially dangerous if the account holds administrative rights, VPN, or sensitive data access. Verify whether another valid relationship exists and check actual blocking mechanisms rather than inferring from an IdP disabled flag.

### 4.3. Duplicate and Shadow Accounts

Due to non-idempotent retries, manual account creation, email changes, or system migrations, one person may end up with multiple unintended accounts. Verify **target IDs and account-owned resources** before merging or locking. A separate admin account may be legitimately maintained under privilege separation.

### 4.4. Dormant Accounts

No sign-ins observed during the monitoring window is a review signal. However, break-glass accounts, quarterly batch jobs, certificate-using workloads, or systems lacking logs can make this indicator misleading. Combine purpose, owner, credentials, lifecycle, and evaluation window.

### 4.5. Out-of-Band Accounts

A user created directly in SaaS or cloud without going through IGA and without a ticket. Check authorization and current need. If valid, bring it under governance; if invalid, revoke and verify.

### 4.6. Disabled Yet Retained Records

A disabled user may need to be kept for data retention, auditing, or legal holds. **Object existence does not mean the account still has access**. Verify sign-in status, sessions/tokens, and independent auth paths; also check the retention expiration date.

## 5. Identity Mapping: Linking Accounts to the Right Subject

An IAM system may manage these keys:

- **`personId`/`subjectId`:** persistent identifier from an authoritative source.
- **`relationshipId`:** specific employee/contractor relationship.
- **`identityId`:** identity record inside IAM/IGA.
- **`targetAccountId`:** persistent account ID at the target system.
- **`externalId`** or linking key managed by provisioning.
- **`workloadId`/`assetId`:** identifier for non-human services or devices.

**Do not auto-map accounts solely because usernames or emails match.** Emails can be reused, renamed, or point to shared mailboxes; display names can collide between two people.

### Linking Rules

1. Prioritize `targetAccountId` reliably linked to `identityId`.
2. For accounts missing mappings, verify source, owner, provisioning history, internal ID, and activity evidence before linking.
3. Do not auto-merge two accounts without knowing each account's data, permissions, and sessions.
4. Distinguish a person having **multiple valid accounts** from unintended duplicate accounts.
5. For rehires, link identity history without restoring permissions from the previous relationship.
6. For service accounts, use the workload registry and technical owner; do not force binding to an HR `personId` like an employee account.

### Email Reuse Example

Employee A leaves, and `support@example.org` is later reassigned to B. If A's old CRM account also used that address and reconciliation links solely by email, the system may treat A's old account as B's valid account. The result is missed residual access. Use target IDs, source identities, relationships, and provisioning history instead.

## 6. Excess Account Detection Workflow

~~~mermaid
flowchart TD
    H[HRIS / contracts] --> D[Desired identities + accounts]
    R[RBAC / ABAC / approvals / exceptions] --> D
    W[Service / device / break-glass registry] --> D
    I[IdP / Directory] --> O[Observed accounts + rights]
    A[SaaS / SCIM / local accounts] --> O
    C[Cloud IAM / PAM] --> O
    D --> M[Normalize and correlate IDs]
    O --> M
    M --> X[Compare desired - observed]
    X --> Q{Discrepancy?}
    Q -->|No| P[Record result and coverage]
    Q -->|Yes| F[Finding + risk + evidence]
    F --> T[Investigate and decide]
    T --> Z[Revoke / transfer owner / fix mapping / exception]
    Z --> V[Readback at target]
    V --> Q
~~~

### Step 1 — Define Scope

Select tenants, applications, principal types, data to inspect, and exceptions. Specify which accounts, statuses, entitlements, credentials, and sessions are observable.

### Step 2 — Compute Desired State

Use authoritative sources along with RBAC/ABAC policies, contracts, approvals, JML lifecycle, and special account registries to determine for each account **whether it must exist, whether it may be active, and which permissions it is granted**.

### Step 3 — Collect Observed State

Scan accounts across IdP, directories, apps, cloud, PAM, and local paths. Store target ID, account type, status, groups/permissions, snapshot time, and coverage info; do not read solely from the IAM database.

### Step 4 — Normalize and Reconcile

Normalize IDs, statuses, account types, and timestamps. If a mapping cannot be proven, create an **`UNMATCHED/NEEDS_REVIEW`** finding rather than guessing an owner or auto-deleting.

### Step 5 — Generate Findings

Clearly separate unexpected active, unexpected disabled, potential duplicate, unknown owner, stale credential, excess entitlement, and disabled accounts under retention. Record the confidence level of the comparison.

### Step 6 — Assess Impact

Verify whether the account has a valid purpose, falls under an exception, is tied to a production workload, holds sensitive access, and can be abused. Choose remediation according to risk.

### Step 7 — Remediate and Verify

Lock/revoke or bring under governance per approved decision, then **read back the state at the target system**. If all access paths cannot yet be closed, keep the workflow open with an owner, deadline, and compensating controls.

## 7. SQL Example: Finding Accounts Not in the Desired List

Assume these tables exist:

- **`expected_accounts(identity_id, system_id, target_account_id, should_be_active)`**: policy output of accounts that should exist.
- **`observed_accounts(system_id, target_account_id, is_active, observed_at)`**: accounts read from target systems.
- **`retained_accounts(system_id, target_account_id, retention_until)`**: records with access stopped yet validly kept.

The illustrative SQL below only **returns candidates**; it performs no deletion:

~~~sql
SELECT
    o.system_id,
    o.target_account_id,
    o.is_active,
    o.observed_at
FROM observed_accounts AS o
LEFT JOIN expected_accounts AS e
       ON e.system_id = o.system_id
      AND e.target_account_id = o.target_account_id
LEFT JOIN retained_accounts AS r
       ON r.system_id = o.system_id
      AND r.target_account_id = o.target_account_id
      AND r.retention_until >= CURRENT_TIMESTAMP
WHERE e.target_account_id IS NULL
  AND r.target_account_id IS NULL;
~~~

The result is accounts **not in the modeled desired list or retention list**. It is **not an automated deletion list**: inspect missing mappings, service registries, valid exceptions, incomplete target data, and propagation delays.

### Checking Accounts Still Active Despite Desired Inactive

~~~sql
SELECT
    e.identity_id,
    o.system_id,
    o.target_account_id,
    o.observed_at
FROM expected_accounts AS e
JOIN observed_accounts AS o
  ON e.system_id = o.system_id
 AND e.target_account_id = o.target_account_id
WHERE e.should_be_active = FALSE
  AND o.is_active = TRUE;
~~~

The second query finds **unexpected active states** even when the account has a valid mapping. This is especially useful when a Leaver account must retain its record without being allowed to sign in.

**Warning:** Both examples show common SQL logic only. Real implementations need scope, principal type, exception policy, snapshot versioning, and handling for null/duplicate data. Never use them to execute bulk disable/delete commands without controlled workflows.

## 8. Excess Account vs. Excess Entitlement

An active employee has a valid CRM account yet still holds the Export Admin role from a previous department. That account is **not excessive**; the Admin role is an **excess entitlement**.

| Scenario | Classification | Handling |
|---|---|---|
| Valid account, extra Admin group | Excess entitlement | Remove group/permission, keep account |
| Leaver with active local account | Residual account/access | Block, revoke, verify |
| Account disabled per retention | Retained record | Verify no access remains and check retention expiry |
| Unmapped SaaS account with approval and owner | Unmanaged/unlinked | Add valid mapping or review |
| Bot with owner and running workload | Expected non-human identity | Maintain controls and periodic review |
| Two unintended user accounts for one person | Potential duplicate | Analyze target IDs, data, and credentials before merging |

Entitlement reconciliation must include **direct permissions, group-inherited permissions, nested groups, cloud roles, temporary permissions, PAM, API keys, SSH keys, and application sessions** where supported. Simply removing an account from an IdP group does not automatically revoke all independent app sessions or credentials.

## 9. Excess Account Detection Across Joiner–Mover–Leaver

### 9.1. Joiner: Avoid Creating Duplicates

If user creation succeeds at the target but the response is lost, a non-idempotent POST retry can create a second account. On Joiner, verify **existing accounts** by target ID, mapping, and relationship before creating a new one. For rehires, do not automatically re-enable all old permissions.

### 9.2. Mover: Remove Old Permissions and Obsolete Accounts

When a user moves from Sales to Finance, CRM Export permissions may become invalid even though the CRM account is still needed for the new job. Compute the **before/after permission diff** and remove excess rights. If an account is exclusively for Sales systems and has no remaining purpose, route that account into a dedicated offboarding workflow.

### 9.3. Leaver: Prioritize Accounts Retaining Access Past Effective Time

A Leaver event from an authoritative source sets the access cutoff time. Reconcile:

- IdP user is disabled, yet a SaaS local account remains enabled.
- Account is disabled, yet tokens, PATs, API keys, SSH keys, or separate credentials still work.
- Permissions via VPN, cloud, PAM, databases, or local systems remain.
- Target account was removed from IAM inventory without being locked at the target system.
- The same person holds **another valid relationship**, so only permissions tied to the terminated relationship should be revoked.

**Cutting off SSO does not equal revoking all access paths.** Direct verification or approved compensating evidence is required.

### 9.4. Rejoiner

A rejoiner may keep their identity ID for historical continuity, yet a new relationship must be created or confirmed, policy proofing/enrollment performed, and current permissions granted. Old accounts or retained records must not automatically convert into active new access.

## 10. Non-Human Accounts and Valid Exceptions

### Service Accounts and Workload Identities

Bots, CI/CD identities, and connectors do not appear in HRIS. Their desired state relies on the **service/application registry, workload ID, technical owner, purpose, least privilege, credentials, and environment**. When an owner leaves, transfer ownership, review secrets/roles, and evaluate credential rotation; **do not delete a production bot solely because a personal owner became a Leaver**.

### Device Accounts

Workstations, servers, and IoT devices may have objects in the IdP, Active Directory, MDM, PKI, and asset inventory. When a device is lost, reissued, or decommissioned, reconcile device accounts, certificates, enrollments, and network/VPN rights. Changing an owner does not prove old credentials were revoked.

### Shared Accounts

Some legacy apps use shared accounts. If the organization permits this exception, the account must have an owner, access control method, usage history, credential plan, and review expiry. An account cannot be deemed valid simply because many people use it; nor should it be deleted before assessing operational impact.

### Break-Glass Accounts

Emergency accounts may go unused for months. They require an owner, credential protection, tight monitoring, policy testing, and audited usage procedures. **Inactivity does not mean it is excessive**, though lacking records or controls is a finding that must be addressed.

## 11. Risk Classification and Finding Confidence

| Finding | Scenario | Suggested priority |
|---|---|---|
| Leaver active account with admin rights or API key | Exploitable residual access path | Urgent/high |
| Ownerless cloud account granted broad rights | Lacks clear authorization | High |
| Multiple unintended active accounts in sensitive apps | Risk of missing one during revocation | High |
| Dormant user account still enabled, clear owner | Must verify business need and policy | Risk-based |
| Disabled account under time-bound retention with no access path | Valid historical record | Low if compliant with policy |
| Service account with valid registry/owner | Not in HRIS | Not an excess finding solely for missing HR record |

Risk level depends on **actual permissions, resource scope, data sensitivity, exposure, active credentials, anomalous signs, and blocking impact**.

### Confidence Is a Separate Dimension

- **High:** target ID reliably mapped, HRIS/sponsor confirms relationship ended, account still active.
- **Medium:** missing mapping or owner, unclear if account is valid for another system.
- **Low:** target source incomplete, pagination error, stale snapshot timestamp, or weak ID mapping.

For high-risk findings with low confidence, **temporary access restriction under proper authority** and rapid investigation may be warranted rather than immediate full deletion.

## 12. From Finding to Safe Action

~~~mermaid
stateDiagram-v2
    [*] --> Detected: Discrepancy detected
    Detected --> Triaging: Verify source, owner, ID, permissions
    Triaging --> FalsePositive: Wrong mapping or snapshot
    Triaging --> ApprovedException: Valid remaining exception
    Triaging --> Remediation: No basis to keep account/access
    Remediation --> Restricted: Restrict access if high risk
    Remediation --> Verifying: Revoke/transfer owner/fix link
    Restricted --> Verifying: Handling complete
    Verifying --> Closed: Readback and evidence pass
    Verifying --> Remediation: Discrepancy remains
    FalsePositive --> Closed: Fix source/mapping and store evidence
    ApprovedException --> Closed: Owner and review date set
    Closed --> [*]
~~~

Depending on triage results:

1. **Valid account missing mapping:** verify and link into IAM, assign owner, and place under review.
2. **Valid account with excess access:** revoke only invalid entitlements; avoid deleting a needed account.
3. **Active Leaver account:** disable, revoke sessions/tokens/credentials, and verify.
4. **Duplicate accounts:** identify primary record, data, history, and credentials, then lock/merge per plan.
5. **Disabled record needing retention:** maintain per retention while proving it cannot be used for access.
6. **Ownerless service account:** transfer owner, review permissions/secrets, retire if workload is gone.
7. **Unknown privileged account:** security investigation, restrict access under authority, preserve evidence.
8. **Valid exception:** document business justification, owner, scope, expiration date, and compensating controls.

**Do not delete an account before evaluating data ownership, audit history, and operational impact.** For high-risk access, typically restrict access first, then handle handover and retention.

## 13. Event-Driven and Periodic Reconciliation

**Event-driven reconciliation** is triggered when Joiner/Mover/Leaver takes effect or when a connector returns provisioning/deprovisioning results. It enables rapid detection of unmet states after each change.

**Periodic reconciliation** runs scheduled scans to catch manually created accounts, missed jobs, drifted sync data, leftover secrets, or privilege accumulation over time.

The two approaches complement each other:

- Event-driven is fast but can miss **undelivered events** or out-of-band changes outside IAM.
- Periodic sees the full picture but has **detection latency** depending on the cycle.
- Sensitive accounts may require stronger controls, higher frequency, and supplemental anomaly monitoring.
- Snapshots and targets may be **eventually consistent**; use a bounded consistency window before re-verifying.
- Never use propagation delay as an excuse to leave Leaver access active indefinitely.

### Warning About Stale Events

An old Mover job may arrive after a newer Leaver and attempt to **reactivate** a revoked account. The system must use proper versioning or fencing, compare against current source state, and block stale operations from reopening access. Reconciliation is a detective layer; preventing drift at provisioning time is even better.

## 14. Technical Errors That Skew Excess Account Detection

| Design flaw | Consequence | Mitigation |
|---|---|---|
| Missing pagination/API read rights | Misses or falsely flags accounts | Verify coverage and connector permissions |
| Using email/username as sole key | Mis-links identities or misses Leavers | Use target IDs and verified identity mappings |
| Looking only at IdP users | Misses local accounts, cloud principals, and tokens | Scan actual target systems and access paths |
| No registry for machine accounts | Accidentally deletes bots or misses ownerless workloads | Separate desired state for non-human identities |
| Unaligned snapshot timestamps | Creates false discrepancies during provisioning | Record timestamps, versions, verification windows |
| Not distinguishing disabled/retained | Deletes records needed for retention or misstates risk | Check active state, sessions, and retention |
| Ignoring direct permissions | Valid account holds invalid admin grants | Reconcile both accounts and entitlements |
| Trusting HTTP 200/ticket DONE | Target may not actually have changed | Readback/verification |
| Auto-retrying account creation after timeout | Duplicate accounts | Target state lookup, idempotency |
| Non-expiring exceptions | Old accounts stay permanently legitimized | Owner, justification, review date, and policy |
| Replaying old events | Reopens revoked access | Versioning/fencing and checking source lifecycle |
| Checking only last-login | Confuses service accounts or missing logs with excess accounts | Use multiple signals and classify principals |

**Never claim "0 excess accounts" when applications could not be scanned.** Explicitly document out-of-scope systems, unobservable fields, and alternative verification methods.

## 15. Auditing and Operational Metrics

### What Data Should a Finding Store?

- Finding ID, reconciliation run ID, target system, target account ID, and account type.
- Identity/relationship ID or workload/asset ID if present; **mapping confidence**.
- Desired and observed states, snapshot time, coverage, and policy version.
- JML source or owner registry, business decision, and related exceptions.
- Risk/severity, status, assignee, remediation deadline.
- Revocation commands, target system status, readback, closure evidence, and compensating controls.

An illustrative record, **not a standard SCIM schema**:

~~~json
{
  "findingId": "recon-20261123-0084",
  "systemId": "finance-reporting",
  "targetAccountId": "acct-b278",
  "accountType": "HUMAN_USER",
  "findingType": "UNEXPECTED_ACTIVE_ACCOUNT",
  "observed": {
    "active": true,
    "observedAt": "2026-11-23T09:00:00+07:00"
  },
  "desired": {
    "shouldExist": false,
    "reason": "NO_CURRENT_AUTHORIZED_RELATIONSHIP"
  },
  "mappingConfidence": "HIGH",
  "risk": "HIGH",
  "ownerTeam": "IAM_OPERATIONS",
  "state": "OPEN",
  "policyVersion": "reconciliation-policy-v3"
}
~~~

Do not store passwords, raw tokens, private keys, or unnecessary sensitive HR data in findings/SIEM.

### Metrics to Track

| Metric | Meaning |
|---|---|
| **Unexpected active accounts** | Accounts lacking valid basis yet remaining active |
| **Orphan accounts** | Accounts without a reliable identified owner/identity |
| **Duplicate accounts** | Duplicate accounts outside allowed models |
| **Residual access after Leaver** | Access paths still valid past cutoff time |
| **Excess entitlements** | Permissions exceeding desired state on valid accounts |
| **Time to verified remediation** | Latency from detection to successful reconciliation |
| **Exception aging** | Open exceptions or those overdue for review |
| **Reconciliation coverage** | Percentage of observable systems, principals, accounts, and permissions |
| **False-positive rate** | Quality of identity mappings/snapshots/rules |
| **Unowned non-human identities** | Devices, bots, and service accounts lacking a confirmed owner |

Segment results by risk and scope; a low finding count is not necessarily good if scanning misses or skips sensitive applications.

## 16. Practical Scenarios: Four Different Outcomes

Suppose IAM manages CRM, cloud, technical accounts, and an HRIS source.

**Scenario A — Leaver Still Has CRM Account:** Minh left on 15/11. The IdP was disabled, yet on 23/11 CRM still has an active local account belonging to Minh's verified target ID. IAM confirms no other valid relationship exists, generates a **residual active account** finding, prioritizes disabling CRM, revokes sessions/tokens as feasible, reconciles, and closes. If no API exists, open an owned ticket with mitigating controls.

**Scenario B — Mover Has Excess Access, Not an Excess Account:** Lan moves from Sales to Finance. Lan still needs CRM, not the `SALES_EXPORT_ADMIN` group. Reconciliation must conclude **excess entitlement**: remove the group and verify, without deleting Lan's account.

**Scenario C — Bot Not in HRIS Yet Valid:** Account `svc-crm-sync` corresponds to no employee and rarely logs in interactively. The service registry shows the bot runs batch jobs, is owned by the Integration team, and its credentials are managed. It must not be treated as excessive simply because HRIS lacks a record. If the former owner left, update the owner and rotate secrets as needed.

**Scenario D — Local Admin of Unknown Origin:** An old server still has `backup-admin-old` with high privileges, no ticket/owner/exception, and not in the break-glass registry. This finding requires rapid inspection and potential privilege restriction per security workflow. Before permanent deletion, verify impact on backups/recovery, preserve evidence, rotate dependent credentials, and read back.

Four scenarios lead to **four different actions**: block the Leaver account, remove excess entitlement, keep the valid bot, and investigate the local account. Thus, excess account detection is a **context-aware reconciliation** problem, not a query for "accounts missing from HRIS."

## 17. Practical Checklist

1. **Authority:** are authoritative sources defined for employees, contractors, devices, workloads, and break-glass accounts?
2. **Coverage:** are IdP, directories, SaaS, cloud, local accounts, PAM, VPN, and independent credentials covered?
3. **Identity mapping:** are stable IDs and evidence-backed links used instead of solely email/name?
4. **Snapshots:** do sources have complete pagination, tenant scope, read permissions, timestamps, and freshness?
5. **Desired state:** are JML relationships, RBAC/ABAC, approvals, contracts, and exceptions applied?
6. **Classification:** are orphan, unauthorized, duplicate, dormant, residual, retained, and excess entitlement separated?
7. **Non-human:** are service/device accounts, owners, and credential lifecycles included in desired state?
8. **Prioritization:** are active Leavers, ownerless admin accounts, and non-SSO access tokens handled by risk?
9. **Actions:** are business impact, handovers, approvals, and retention checked before deletion?
10. **Anti-stale jobs:** could an old Joiner/Mover job reopen a Leaver account?
11. **Readback:** is target state verified rather than trusting responses or "command sent" reports?
12. **Audit:** does each finding have evidence, owner, SLA, decision, exceptions, and verification results?
13. **Cadence:** do both event-driven and full-scan periodic reconciliation exist?
14. **Honesty about limits:** are unqueryable accounts and permissions logged as coverage gaps?

### Takeaways

**An excess account is an account without a valid basis to continue existing or being used within the managed scope; not every account absent from HRIS or showing low activity needs deletion.** Accurate detection requires **desired state vs. observed state**, reliable identity mapping, separation of accounts and entitlements, attention to non-human principal exceptions, and risk-based action selection. In the **Joiner–Mover–Leaver** lifecycle, a discrepancy is truly closed only when unauthorized access has been **revoked and verified at the target system**, rather than masked by IdP status or successful provisioning responses.
