# Protecting Backups with Separate Accounts and Permissions

Backups are only valuable if an enterprise can **still read and restore them after the production environment is compromised**. In an Alibaba Cloud deployment, an attacker gaining administrative privileges in the application account could delete ECS data, modify OSS buckets, drop databases, or attempt to disable backup mechanisms. If that same identity also holds permissions to delete backup vaults and KMS keys, the entire recovery plan can fail.

This lesson belongs to the **Backup and Recovery** chapter of the `CLOUD_PROVIDERS_ALIBABA` module. In the context of running Spring Boot applications on ECS/ACK, storing objects in OSS, transactional data in ApsaraDB RDS, and governing access via RAM, we design **separate account boundaries, permissions, and encryption keys** for backups. The solution must ensure secure infrastructure, incident recoverability, cost control, and verified privilege separation through testing.

On Alibaba Cloud, commonly involved concepts include:

- **Cloud Backup** (formerly Hybrid Backup Recovery, so many RAM actions and roles still carry the `hbr` prefix): backs up supported data sources into backup vaults, defines schedules/policies, and performs restores.
- **Resource Directory:** organizes and manages multiple Alibaba Cloud accounts, establishing isolation boundaries at the **account level**.
- **RAM:** manages identities, roles, policies, and authorization under the **least privilege** principle.
- **STS:** issues temporary credentials for role assumption instead of static AccessKey Secrets embedded in source code.
- **KMS:** manages encryption keys and key usage permissions when vaults use customer-managed keys.
- **ActionTrail, CloudMonitor, and Cloud Backup alerts:** observe management activity, backup jobs, permission anomalies, and recoverability.

> **Core principle:** the account operating an application should not hold permissions to destroy the backups needed to recover that application; someone permitted to view backup metadata should not automatically be allowed to delete backups; someone creating backups should not automatically be allowed to manage or delete encryption keys.

## Learning Objectives

After this lesson, learners will be able to:

1. Analyze why backups residing in the same account, under the same permissions, and using the same keys can be deleted or disabled during a production compromise.
2. Distinguish **centrally managed cross-account backup** from **backup vault replication across accounts/regions** and their respective restore limitations.
3. Design RAM roles and permissions for **backup operators, restore operators, auditors, security admins, KMS custodians, and break-glass access**.
4. Configure Cloud Backup with **Resource Directory or RAM role assumption**, restrict trust policies, and validate authorization.
5. Select vault encryption, immutable backup, retention, replication, and restore drill policies suited to RPO/RTO.
6. Verify that production identities cannot delete backups, backup jobs succeed, and a controlled restore succeeds.
7. Identify operational risks: KMS key loss, broken cross-account trust, delayed backup jobs, replication errors, storage costs, and lingering access privileges.

## 1. Context: Backups Need Protection Too

A hypothetical retail architecture includes:

- `production-account` hosting VPC, ECS/ACK, OSS, and business data; application service accounts have workload execution permissions.
- `backup-account` designated to orchestrate Cloud Backup and hold backup data in vaults; only the backup/DR team holds conditional access.
- `security/audit-account` or independent audit roles permitted to inspect status, alerts, and event logs without deleting data.
- Dedicated identity/CloudSSO/RAM roles for **emergency restore** when production control is lost.

### 1.1. Scenarios to Withstand

| Incident | With Single Account / Broad Permissions | Goal of Separation Strategy |
|---|---|---|
| Application AccessKey leaked | Attacker can manipulate resources and backups if the principal is over-privileged. | Application AccessKey has zero `hbr:*`, vault deletion, or backup KMS permissions. |
| Production account compromised | Can delete source data, snapshots, backup schedules, service-linked roles, or DR configs. | Backups managed in another account with independent permissions/trust and rehearsed restore workflows. |
| Ransomware modifies/deletes data | Backups on the same admin plane may also be deleted before detection. | Back up to a separate vault and apply immutable backups where supported. |
| KMS key disabled/deleted | Vaults encrypted with that key become unreadable or unwritable. | KMS keys have a separate custodian, lifecycle governance, and DR accessibility. |
| Operational human error | An operator selects the wrong account/region and deletes backup data. | Separate create/backup, restore, and delete permissions; require approvals and alerts on risky actions. |
| Region/AZ outage | Backups in the same region alone may miss DR targets. | Replicate to another region where supported by data source and vault type, with measured RPO. |
| Lost monitoring or failing backup jobs | Nobody notices backups have become stale. | Alert on job failures/missing new backups and run periodic restore drills. |

**A separate account** improves security boundaries, yet does not grant absolute immunity. If an attacker compromises Resource Directory admin identities, the backup account, KMS custodians, or overly broad assume-role permissions, backups remain exposed. Therefore you need **separation of duties**, tight trust policies, MFA/SSO, immutability, and continuous verification.

### 1.2. RPO, RTO, and Recoverability

- **RPO (Recovery Point Objective):** tolerable data loss measured in time. For example, a 4-hour RPO means worst-case recovery can restore from a point at most 4 hours before the incident.
- **RTO (Recovery Time Objective):** maximum desired duration for critical services to resume operation after an incident.
- **Retention:** how long backups are kept; must be long enough to catch silent data tampering or late-detected security incidents.
- **Backup success ≠ restore success:** a job reporting success does not prove the backup contains complete app data, compatible DB schema, decryptable content, and restores within RTO.

Illustrative targets for an e-commerce system:

| Asset | Target RPO | Target RTO | Testing Approach |
|---|---|---|---|
| ECS/ACK configs and stateless apps | 24 hours or per release | 2 hours | Redeploy from clean IaC/images; verify secrets/certs and endpoints. |
| RDS transactional data | 15 minutes if PITR or suitable log backups supported | 2 hours | Restore to test timestamp, reconcile data, verify app reads/writes. |
| OSS invoices/documents | 4 hours | 6 hours | Restore sample objects with checksums; test destination IAM permissions. |
| Audit logs and change evidence | Per compliance policy | 8 hours | Inspect ActionTrail/SLS history in an independent repository. |

These values are **exercise targets**, not Alibaba Cloud service commitments. Actual RPO depends on backup schedules, job health, replication lag, and per-source restore capabilities; RTO depends on bandwidth, data size, target infrastructure, and application verification time.

## 2. Account Separation Architecture

~~~mermaid
flowchart LR
  subgraph P["Production account — source data"]
    APP[ECS / ACK apps]
    DB[(RDS / OSS / NAS)]
    ROLE[Authorized RAM role<br/>Cloud Backup source access]
    APP --> DB
    ROLE --> DB
  end

  subgraph B["Backup management account"]
    HBR[Cloud Backup policy / jobs]
    VAULT[(Backup vault / recovery points)]
    K[Key management / KMS rights]
    HBR --> VAULT
    K -. key access .-> VAULT
  end

  subgraph A["Security / audit"]
    AUD[Audit role<br/>read-only]
    LOG[ActionTrail / Alert]
    AUD --> LOG
  end

  HBR -->|Cross-account authorization<br/>Resource Directory or RAM role| ROLE
  VAULT -. Jobs & configs .-> LOG
  P -. Change activities .-> LOG
~~~

On the backup side sits the **Cloud Backup management account** using official cross-account mechanisms. When an organization uses Resource Directory, this account can be the **directory management account or a delegated administrator assigned to Cloud Backup**. Organizationally, consider using a dedicated delegated admin to minimize who holds privileges in the top-level management account; verify service-supported roles and published maximum delegated admin limits.

**Critical isolation boundaries:**

- The production account holds no credentials/roles able to log directly into and delete the backup account's vaults.
- Staff operating source workloads **must not** simultaneously hold permissions to manage backups, delete recovery points, and administer customer-managed KMS keys.
- Backup accounts or roles may only assume into production via **scoped trust policies** and backup/restore-specific RAM permissions—never use `AdministratorAccess`.
- Enforce strong MFA and temporary CloudSSO/RAM role credentials for human operators, logging all privileged actions.
- Store audit logs away from where a production attacker could alter/delete them; protect log retention and delete permissions too.
- Ensure a recovery path exists if the production account is locked or inaccessible: practice signing in with approved identities and verify real roles, KMS keys, and network configs.

### 2.1. Two Commonly Confused Mechanisms: Cross-Account Backup vs. Replication

| Trait | **Cross-account backup** | **Cross-account backup vault replication** |
|---|---|---|
| Purpose | A Cloud Backup management account orchestrates backups for one or more source accounts. | Copies data already in a **source backup vault** to a **replication target vault** in another account. |
| Starting point | Management account adds source accounts via Resource Directory / RAM role assumption. | Destination account shares a replication target vault via Resource Directory / Resource Sharing per supported mechanisms. |
| Backup ownership | Backup jobs and backup data are managed by the management account. | Participating accounts hold their respective vaults per replication configuration. |
| Use case | Centralized backup governance, isolating data away from workload accounts. | Maintaining standby copies in another account and potentially another region. |
| Risks to verify | Source cross-account role deleted, delegated admin revoked, differing per-source restore support. | Replication failures, unsynced copies, stopping replication and copy lifecycle, cost. |
| Testing | Run job from management account, inspect vault, and restore source resource. | Inspect copies at destination and test restores per supported source/region. |

Per Cloud Backup documentation updated **2026-09-22**, with cross-account backup:
- **ECS instance backup:** backup points are managed in the management account, yet **snapshots reside in the source account**; **only restoring back to the source account is supported**—cross-account restore of a whole ECS instance is unsupported.
- **Other supported sources** such as ECS files, NAS, OSS, Tablestore, database backups, and SAP HANA can restore to managed accounts per service/source scope; inspect console behavior and specific limits before designing DR.
- The management account can apply backup policies across multiple accounts; source accounts cannot view or delete backup vaults residing in the management account by default.

**Design consequence:** if your threat model assumes the *source account becomes completely unusable*, never cite "cross-account ECS instance backup enabled" as proof you can restore a whole ECS instance into a brand-new account. Prepare an IaC path to rebuild infrastructure in a clean account and restore **data types supporting cross-account restore**, or use a separately verified DR mechanism.

### 2.2. Backups Differ from Replicas

Standard replication can propagate attacker-initiated deletions or overwrites if no independent recovery points exist. A replication target vault holding **recovery points** under lifecycle rules behaves differently from live object/DB sync. Even so, it remains subject to replication lag, retention rules, and administrative permissions.

Cloud Backup distinguishes:
- **Cross-region replication:** asynchronously syncs Standard-tier data from a source vault to a replication target vault in another region.
- **Cross-account replication:** destination vault resides in another account, in the same or a different region where supported.
- **Archive tier:** in many replication setups, data archived at the source **is not replicated to the destination**, and when source data leaves the Standard tier, corresponding target data may be deleted per lifecycle rules.

Design **account risk, region risk, and retention** together; never assume copies in another account/region live longer than the source without inspecting policy behavior.

## 3. Separation of Duties with RAM and STS

Someone holding production username/passwords should not simultaneously hold a "master key" to all backups. Define **roles and tasks** first, then grant exact actions.

### 3.1. Responsibility and Permission Matrix

| Role | Permitted | Prohibited |
|---|---|---|
| **App runtime** (production) | Access only the ECS/OSS/RDS required by business logic. | Manage Cloud Backup vaults, alter retention, delete backups, disable KMS keys. |
| **Backup job/service role** | Read source data per official authorization; run backup plans. | Arbitrarily delete vaults or alter IAM policies out of scope. |
| **Backup operator** | View status, run approved backups/schedule adjustments. | Disable immutable protection, delete vaults or bulk recovery points. |
| **Restore operator** | Browse catalogs, test restores to isolated targets, verify checksums. | Modify backup policies, delete history, or alter key lifecycles. |
| **Backup policy owner** | Author/approve schedules, retention, replication, data regions. | Unilaterally delete backup data or manage root keys. |
| **Security auditor** | Read configs, events, job/restore results, and logs. | Modify configs, delete backups, or alter evidence records. |
| **KMS custodian** | Manage key lifecycles and permissions per process, monitor key health. | Read all business plaintext data or trigger destructive restores. |
| **Break-glass DR** | Granted time-bound elevated permissions after verification and approval. | Retain permanent rights or use for routine daily operations. |

This enforces **separation of duties**: at minimum, deletion/retention-shortening rights and KMS key admin rights must be separated from app maintainers. In small teams, one on-call engineer may wear multiple hats via distinct roles, MFA, approval workflows, and audit trails.

### 3.2. System Policies and Authorization Caveats

RAM provides managed system policies for Cloud Backup:

- `AliyunHBRReadOnlyAccess`: view Cloud Backup resources without create/modify/delete rights; fits status monitoring roles.
- `AliyunHBRFullAccess`: broad Cloud Backup privileges including management and deletion; reserve for controlled need with strict governance, never grant by default to apps or routine operators.
- `AliyunHBRRolePolicy`: cross-account backup docs instruct attaching this to the source-account RAM role for role assumption; **never substitute `AdministratorAccess`** for convenience.

Cloud Backup declares RAM actions under the `hbr:` prefix. Some APIs support authorization only at the **operation** level without resource-level ARNs. When writing custom policies, cross-reference each API's **Action, Resource, Condition, and Dependent action** table: for actions supporting only `Resource: "*"`, you cannot claim access is restricted to a single vault solely via a narrow ARN.

**Illustrative design-level permission YAML** (not an executable RAM policy format):

~~~yaml
principal_design:
  backup_reader:
    account: backup-management
    approved_policy: AliyunHBRReadOnlyAccess
    session: temporary_STS
    can_delete_backup_vault: false
  backup_operator:
    account: backup-management
    allowed_operations:
      - view_backup_jobs
      - run_approved_backup_jobs
      - inspect_recovery_points
    prohibited_operations:
      - delete_backup_vault
      - remove_immutable_backup
      - change_kms_key_state
    policy_type: custom_RAM_policy_verified_against_API_reference
  restore_operator:
    account: backup-management
    session: JIT_with_MFA_and_approval
    approved_restore_target: isolated_lab_or_preapproved_account
    can_modify_retention: false
~~~

In practice, flags like `can_delete_backup_vault: false` express **design intent** and **are not enforced by YAML**. An IAM administrator must author RAM JSON policies with service-supported actions, resources, and conditions, and verify effective permissions against actual principals.

### 3.3. Trust Policies and Assume-Role

When a source-account RAM role allows the Cloud Backup management account to assume it:

1. Identify the organization-approved **management account ID**; never accept account IDs from untrusted inputs.
2. Create a dedicated backup RAM role in the source account whose trust policy specifies the official service-linked role principal in the management account.
3. Attach source permissions per Cloud Backup guidance, restricting scopes and data types to what is strictly necessary.
4. When using **RAM role assumption** per Alibaba Cloud docs, the management account creates service-linked role `AliyunServiceRoleForHbrCrossAccountBackup`, which then assumes the source role per trust policy.
5. Run **Check Permissions** in the Cloud Backup console; resolve errors by checking trust, dependent permissions, and region—never slap on `AdministratorAccess` to bypass errors.
6. Audit `sts:AssumeRole` events and trust/policy edits; alert on unauthorized principals or out-of-window changes.

If using Resource Directory, Cloud Backup provides a separate mechanism utilizing `AliyunServiceRoleForHbrRd` in the source account. **Do not mix the roles/service-linked roles** of the two mechanisms in operational runbooks without understanding their permission model.

> **Limit to remember:** cross-account backup permissions must remain intact throughout the job lifecycle. Deleting the source RAM role, service-linked role, or revoking delegated admin causes new jobs to fail. Alibaba Cloud docs state **existing backup data is retained**, yet this does not guarantee successful restores if permissions or keys are later missing.

## 4. Implementing Cross-Account Backup in Cloud Backup

Two official configuration paths exist; pick **one suited to your organization**. Before starting, prepare lists of data sources, account IDs, regions, RPO/RTO, backup windows, retention, budgets, and approvers.

### 4.1. Option A: Resource Directory and Delegated Administrator

Use when production and backup belong to the same Resource Directory.

1. Confirm Resource Directory is active, all source accounts are members, and governance aligns with internal standards.
2. Designate the **management account** or a supported **delegated administrator for Cloud Backup**; check role limits and published delegated admin caps.
3. From the management account's Cloud Backup console, navigate to **Backup → Cross-Account Backup** and select the **region containing the data sources**.
4. Add source accounts via **Resource Directory**; verify the account list and service-linked roles created by Cloud Backup's official workflow.
5. Apply backup policies from the management account to eligible ECS files, NAS, OSS, Tablestore, databases, or ECS instances; run a test job and inspect recovery points in the management account.
6. Run **negative** permission tests in the source account: app operators cannot view or delete vaults in the management account.
7. Configure alerts for job failures, missing new recovery points, authorization changes, and vault status.

**Directory model risk:** if the Resource Directory management account or delegated admin loses status, or a source member leaves the directory, new jobs can fail. Account governance changes require strict review so app deployment teams cannot alter delegated admins.

### 4.2. Option B: RAM Role Assumption

Use when Resource Directory is not used or per-account/per-source authorization is required.

1. Sign in to the **backup management** account and initialize **Cross-Account Backup → RAM Role Assumption** per official docs; this prepares `AliyunServiceRoleForHbrCrossAccountBackup` if absent.
2. In the **source account**, create a backup-specific RAM role, e.g., `hbrcrossrole`. Its trusted principal must be the management account's backup service-linked role (never allow any arbitrary account `root` to assume it).
3. Attach permissions required by Cloud Backup; docs prescribe `AliyunHBRRolePolicy`, alongside scoping data access and downstream permissions per least privilege.
4. Under **RAM → Roles → hbrcrossrole → Trust Policy**, configure trust matching the official template. Example JSON structure:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "RAM": [
          "acs:ram::<MANAGEMENT_ACCOUNT_ID>:role/AliyunServiceRoleForHbrCrossAccountBackup"
        ]
      }
    }
  ]
}
~~~

`<MANAGEMENT_ACCOUNT_ID>` is a placeholder and must be replaced with a **verified** account ID without angle brackets or arbitrary IDs. This is a **trust policy**, not a **permission policy** granting backup actions. Cross-check exact structure and principal names against current Alibaba Cloud docs and the policy evaluator before production deployment.

5. Return to the management account, add the source account ID and role name in Cloud Backup, and click **Check Permissions** to validate authorization.
6. Switch to the source account's data sources via the account selector, create a backup policy, select a managed vault, run a test backup, and verify the recovery point.
7. Using a **non-backup** production RAM identity, test vault read/delete operations; unauthorized actions must be denied. Never use an `AdministratorAccess` identity to "prove" a least-privilege policy.

**Common errors:**

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Cannot see ECS/OSS/NAS sources | Wrong region selected, source not added, missing source read rights | Match source region and cross-account config |
| `Check Permissions` fails | Wrong principal/trust, missing service-linked role, source role lacks permissions | Inspect trust policy, role name, policies, dependent permissions |
| Jobs previously worked then stopped | Source role/service-linked role deleted or edited, account left directory | Inspect ActionTrail/change history and effective permissions |
| Backup point visible, restore fails | Source-type restore restrictions, missing target rights, inaccessible KMS key | Verify permissions, key health, backup type, supported target |
| ECS backup point exists, need restore to another account | **Whole ECS instance restore does not support cross-account** in this mode | Build clean-account rebuild path and restore data via supported tools |

### 4.3. Verifying Account Isolation with Negative Tests

The strongest verification is **proving prohibited actions fail**. In a lab environment, test three identities:

- `production-app-role`: only app-required ECS/OSS rights.
- `backup-readonly-role`: view jobs/vaults in management account.
- `restore-approved-role`: approved restore rights into a test environment.

Retain an evidence log:

~~~text
Test ID       Principal                 Operation                  Expected
DENY-001      production-app-role       Delete backup vault        AccessDenied
DENY-002      production-app-role       Disable backup KMS key     AccessDenied
DENY-003      backup-readonly-role      Delete recovery point      AccessDenied
ALLOW-001     backup-readonly-role      List backup jobs           Success
ALLOW-002     restore-approved-role     Restore to isolated lab    Success
DENY-004      restore-approved-role     Change retention policy    AccessDenied
~~~

Never execute real destructive delete commands solely to observe `AccessDenied`. Use policy simulators/effective permission checks where available, or test against **disposable test vaults/backups** containing zero production data. Log request IDs, timestamps, and identities; never record AccessKey Secrets.

## 5. Additional Protection Layers: Immutability, Retention, Replication, and KMS

Account separation stops only one class of attack paths. If an attacker compromises the backup account or is mistakenly granted `FullAccess`, they can attempt to purge recovery points. Cloud Backup provides **Immutable Backup** based on **WORM (write once, read many)** within specific support boundaries.

### 5.1. Immutable Backup and Immutable Archive

Per Cloud Backup documentation updated **2026-06-21**:

- Once **Immutable Backup** or **Immutable Archive** is enabled, protected data cannot be altered or deleted during retention, **even by authorized operators**; upon retention expiration, data can be deleted per lifecycle.
- **Cannot be disabled** once turned on. Test in a lab and agree on retention duration before enabling in production.
- For supported **general backup vaults** and **database backup vaults**, enabling at the vault or general backup policy applies to **both existing and new recovery points**.
- For **ECS Instance Backup Policy**, the feature protects **only new recovery points created afterward**; older points are not retroactively locked.
- Not all vault types support it: for instance, **NAS Backup (Free for 30 days)**, **OSS Backup (Free for 30 days)**, and **Tablestore Backup (Free for 30 days)** vaults are listed as unsupported for immutable backup.
- **Immutable Archive** applies to archive vaults with **non-permanent** retention and follows its own configuration rules.
- Where eligible cross-region replication is used, documentation notes replicated recovery points can also inherit locks per backup type rules.

**Basic configuration steps:** go to **Cloud Backup → Storage Vaults → select general/database vault → More → Modify Backup Vault → Immutable Backup**; or enable under **Data Security** in a supported backup policy. Verify `Locked` status and retention. For ECS instance backup policies, create a new backup point and verify its actual lock state.

Do not equate "immutable" with **impossible to lose data for any reason**. It cannot fix data corrupted before capture, replace backup data validation, guarantee KMS key availability, or eliminate restore duration.

### 5.2. Retention and Backup Schedules Aligned to RPO

Derive schedules and retention from business targets. Example:

~~~yaml
backup_protection_design: # Design template — NOT a Cloud Backup API config
  source: "shop-production-account/oss-invoices"
  management_account: "shop-backup-account"
  source_region: "<selected-region>"
  schedule: "every_4_hours"           # Illustrative RPO target
  retain_daily_points_for_days: 30
  retain_monthly_points_for_months: 12
  immutable_backup_required: true
  restore_drill_frequency: "monthly"
  account_isolation_test_frequency: "quarterly"
  alerts:
    - "backup_job_failed"
    - "no_successful_backup_in_8_hours"
    - "vault_permission_or_retention_changed"
    - "kms_key_disabled"
    - "replication_lag_above_target"
~~~

This is a **policy specification** for design, not valid Cloud Backup configuration fields. Setting `every_4_hours` does not guarantee RPO ≤ 4 hours: if jobs run late, fail to finish, or replication lags, **actual recovery point age** can exceed it. Always measure `latest_recoverable_point_at` rather than trusting schedule definitions.

Some retention tiers auto-archive. Before selecting them, check **restorability, retrieval latency, cost, and impact on replication**. For ECS instance backup policies, current documentation states retention cannot be set to **permanent**; avoid assuming infinite retention across all source types.

### 5.3. KMS: Separating Key Custodians from Backup Operators

Cloud Backup allows choosing default **service-managed encryption** or a **customer-managed KMS key** when creating supported vaults.

If using KMS:

1. Select the proper key and region, scoping `kms:Decrypt` and required API permissions strictly per key policy.
2. Assign a **KMS custodian** to govern key lifecycles; backup operators **must not have permission to disable or schedule deletion** of keys.
3. Grant backup/restore services exact key permissions needed; check **both RAM policies and KMS key policies**, especially cross-account.
4. Configure alerts for key state, policy edits, scheduled deletions, and recovery-point decryption failures.
5. Test restoring in an isolated environment with approved identities **before** adopting customer-managed keys for critical environments.

Cloud Backup vault management docs state clearly: once a vault is encrypted with a KMS key, **the key cannot be swapped easily**; if the key is disabled or deleted, **backup/restore operations can fail**. Thus a backup packed with data becomes unusable if its key is lost.

For **cross-account KMS access**, KMS docs require **both the key owner's key policy and the external principal's RAM policy** to allow the required permissions. Avoid broad `kms:*` grants or letting production principals delete keys belonging to the backup account.

### 5.4. Replication to Another Account/Region

When RPO/RTO, compliance, or threat models require copies outside the management account:

1. Identify the **source backup vault** and **replication target vault**.
2. Confirm data source, region, and vault type support replication.
3. Provision the destination vault in the designed account or region. For **cross-account backup vault replication**, documentation requires **Resource Directory and Resource Sharing** to share the replication target vault.
4. Ensure encryption matches the source vault; if using KMS, verify keys and restore permissions in the target region/account.
5. Enable policy replication; monitor sync status and lag, especially when seeding a target vault with large historical data.
6. Rehearse restores **directly from the destination vault** using authorized identities and accounts; measure actual RPO/RTO.
7. Before stopping replication, understand lifecycle behavior and destination copy ownership. **Stop Vault Replication** may permanently sever the old replication relationship; never treat it as a harmless toggle.

**Note:** a replication target vault **is not where new backups are taken**. In most setups it only receives and restores replicated data. Never treat "replication configured" as proof all backup points copied; inspect points and test restores.

## 6. Monitoring Access, Events, and Recoverability

Even well-configured backup policies can fail silently for days without **alerting**. For critical systems, monitor at least three pillars: **backup freshness**, **backup protection permission changes**, and **restore readiness**.

### 6.1. Minimum Alerts

| Signal | Detection Method | Response |
|---|---|---|
| Backup job `Failed` / `Partial Completion` | Cloud Backup jobs; CloudMonitor Event Center for supported sources | Inspect policy, source, client, role, network, quotas; rerun per source docs |
| Backup client disconnected | Cloud Backup alerts / agent logs | Check instance/agent/credentials and networking; never delete client to silence alert |
| No new recovery point | Compare newest **successfully restorable** point age against RPO | Escalate when `recovery_point_age` breaches threshold; investigate schedules/long jobs |
| Policy or cross-account role modified | ActionTrail and RAM/Cloud Backup change history | Verify change ticket/owner; revert unauthorized edits to baseline |
| Vault deleted/retention shortened/permissions altered | Control-plane audit and config anomaly alerts | Assess backup deletion risk; escalate to security response if unapproved |
| KMS key disabled / scheduled deletion | KMS/ActionTrail and lifecycle monitoring | Protect recoverability by addressing key state via authorized custodian |
| Replication lag / target vault out of sync | Vault status, point count, and newest replicated point timestamp | Verify network/service state, replication config, and target quotas/permissions |
| Restore drill misses RTO/validation | Periodic test reports | Never close ticket as "backup success"; remediate and retest |

Per Cloud Backup documentation (2026), **CloudMonitor Event Center emits system events only for select sources**—**NAS files, OSS objects, Tablestore tables, and ECS files**—across `Completion`, `Partial completion`, `Failure`, `Cancellation`, and `Expiration`. Do not assume specialized database backups or ECS whole-instance backups emit identical CloudMonitor events. For uncovered sources, poll job/recovery-point statuses via supported APIs or configure separate alerts.

**Timing caveat:** default email backup alerts may arrive **around an hour after** a job failure or client disconnect in some workflows; if your RPO is minutes, implement active observability rather than relying solely on default emails. Verify real notification contacts and on-call escalation paths.

### 6.2. Auditing Actions That Can Undermine Recoverability

Watch closely for:

- Adding/removing sources in **Cross-Account Backup**, changing management/delegated admins, or removing a source account from Resource Directory.
- Editing `hbrcrossrole` trust policies or permissions, or deleting `AliyunServiceRoleForHbrRd` / `AliyunServiceRoleForHbrCrossAccountBackup`.
- Granting `AliyunHBRFullAccess` to unauthorized users, altering custom policies, or changing restore operator roles.
- Modifying, disabling, or scheduling deletion of vault KMS keys, or adding unknown principals to KMS key policies.
- Shortening retention, stopping replication, deleting vaults, disabling backup policies, or changing target accounts/regions.
- Altering/deleting audit logs, muting alerts, or breaking on-call schedules so alerts go unacknowledged.

Use **ActionTrail** to capture supported management API calls alongside Cloud Backup job history and existing log/alert pipelines. Route critical audit trails to isolated storage with dedicated permissions/retention; **ActionTrail does not replace restore drills** and does not prove the data plane was untouched.

### 6.3. Measuring RPO/RTO from Actual Data

At time \(t\), define:

\[
\text{Backup Age} = t - \text{timestamp of newest restorable recovery point}
\]

When using replication, also track:

\[
\text{Replica Age} = t - \text{timestamp of newest recovery point arrived at target}
\]

These two values can diverge sharply under replication lag; **actual RPO** when recovering from the destination vault depends on `Replica Age` and data integrity at that point.

For example, at 14:00 the source holds a backup point at 13:45 while the replication target only holds 11:00. If the source account is completely lost at 14:00 and recovery is only possible at the target, **recovery point age is roughly 3 hours**, not 15 minutes. This is a simulated example excluding transaction logs/PITR.

Measure RTO from disaster recovery activation until **business transactions are verified operational**, covering break-glass auth, infra provisioning, key access, data restore, DNS/ALB/routing, app startup, and consistency checks. Never count API `RestoreJobCompleted` as total RTO if the service cannot yet accept live requests.

## 7. Runbook: When Production Is Compromised or Backups Are Threatened

**Trigger:** production AccessKey or admin role leaked, unexpected deletion of recovery points, altered cross-account trust, KMS key modifications, ransomware, or anomalous backup job failures. **Owners:** Incident Commander, Cloud Security, IAM, Backup/DR, and data owners.

### 7.1. Initial Response Steps

1. **Verify alerts and triage:** record account ID, region, principal, timestamps, affected resources, and event IDs from secure logs. Never paste leaked Secrets into tickets.
2. **Halt further credential misuse:** Security/IAM revokes compromised keys/sessions per runbook. Never use the suspected compromised identity to inspect vaults.
3. **Lock down the backup account:** audit IAM principals holding delete, retention-edit, or KMS rights. Confirm production accounts hold **zero** cross-account access to delete backup vaults. Tighten/revoke anomalous trust policies after **assessing impact on active backup/restore jobs**.
4. **Verify recovery points:** inspect vaults, latest timestamps, immutability status, replica targets, KMS key health, and decryptability. Never rely solely on a green `Healthy` dashboard badge.
5. **Preserve evidence:** export event IDs, change history, policy diffs, IAM trusts, and job states to a separate audit location. Never delete backups or logs suspected as evidence.
6. **Choose a clean recovery point:** locate a point preceding attacker tampering; if malware or pre-backup encryption is suspected, pick a recovery point predating estimated intrusion time.
7. **Restore in an isolated environment:** use approved restore operators and new targets/isolated VPCs as supported; scan for malware, verify data and apps before admitting traffic.
8. **Harden identities and resume operations:** rotate credentials and hunt for persistence (rogue RAM users/roles/keys, KMS grants, SG/OSS policies); re-verify backup jobs, replication, and alerts.
9. **Close incident:** only once sources are clean, recovery points remain usable, restores pass targets, IAM reviews complete, and postmortem owners are assigned.

### 7.2. Situations Requiring Immediate Stop and Escalation

- **KMS key lost/disabled:** do not try deleting and recreating a key under the same alias; vault ciphertext is bound to the old key material and cannot be decrypted by a brand-new key. Escalate to custodians per KMS key lifecycle and recovery options.
- **Need cross-account restore of a whole ECS instance:** unsupported by the current cross-account backup flow. Escalate DR architecture to rebuild ECS in the target account and restore data via supported mechanisms.
- **Only post-encryption backup points exist:** investigate when ransomware began; never restore an infected host directly onto production networks.
- **Overly broad restore rights requested:** never grant org-wide `AdministratorAccess` "for speed"; use approved time-bound break-glass access, audit it, and revoke afterward.
- **Source account loses admin access or Resource Directory altered:** use trusted CloudSSO/management channels and Alibaba Cloud support procedures rather than assuming old roles still assume cleanly.
- **RPO/RTO unachievable:** report actual impact and approved compensating actions—never falsely claim DR succeeded merely because a backup job finished.

### 7.3. Sample Incident Record

~~~yaml
incident: "INC-BACKUP-LAB-01"
severity: "SEV2"               # Sample level; evaluate by actual impact
detected_at_utc: "2026-11-29T06:00:00Z"
source_account: "<source-account-reference>"
backup_account: "<backup-account-reference>"
region: "<approved-region>"
evidence:
  - "ActionTrail event IDs"
  - "Backup job/recovery point IDs"
  - "KMS key state and policy version"
  - "Cross-account authorization status"
last_good_recovery_point_utc: "<verified-timestamp>"
immutable_status: "<verified>"
restore_drill_target: "isolated-lab"
restore_verified: false
current_owner: "backup-oncall"
next_review_utc: "<agreed-time>"
~~~

Sample report uses placeholders; never include real IDs, AccessKey Secrets, passwords, or customer PII.

## 8. Recovery Drills to Prove Account Boundaries Hold

Backup security **is never proven by an access diagram alone**. Rehearse operator rights, recovery point existence, and recovery capability while the production identity is disabled.

### 8.1. Safe Lab Scenario

Use **two test Alibaba Cloud accounts**, or two member accounts inside a Resource Directory with owner approval. Create **synthetic** data only on ECS files/OSS/NAS supported by Cloud Backup in the chosen region. Never use production accounts or real personal data in this exercise.

**Account A — source/lab app:** holds a test bucket or directory and principal `lab-app-role` lacking Cloud Backup permissions.

**Account B — backup management:** holds the vault, backup policy, and roles `lab-backup-operator`, `lab-backup-readonly`, and `lab-restore-operator`. Maintain a separate KMS admin role if using customer-managed keys.

Procedure:

1. **Prepare:** record accounts/regions, data sources, budget, owners, RPO/RTO, and exit criteria; confirm backup type supports cross-account.
2. **Authorize:** add Account A into Account B's Cloud Backup via Resource Directory or official RAM role assumption. For RAM roles, run `Check Permissions`.
3. **Create vault/policy:** configure schedule, retention, encryption; test backups **before** enabling irreversible immutability. If testing WORM, use a dedicated short-retention lab vault.
4. **Seed test data:** upload 2–3 canary files, record SHA-256 checksums on a test host, with zero real PII.
5. **Run backup:** confirm job completion and verify the recovery point sits inside the management account.
6. **Negative permission tests:** using Account A's `lab-app-role`, confirm deleting Vault B fails; using `lab-backup-readonly`, test policy edit/delete checks and confirm denial.
7. **Simulate loss of production identity:** disable the lab app principal **without touching the backup service role**; from Account B, verify backups remain visible and use `lab-restore-operator` to restore to a supported target.
8. **Verify content:** compare checksums, metadata, permissions, sample data, and test app access; measure duration from restore start to verification completion.
9. **Non-destructive fault simulations:** use mocks or policy evaluators to test missing KMS rights, broken trust roles, and failure alerts; **never disable/delete real KMS keys to test**.
10. **Clean up lab:** follow approved governance; do not attempt deleting vaults under active WORM/retention locks. Record spend and retention expiry dates.

### 8.2. Required Result Matrix

| Test | Identity | Expected Outcome | Evidence |
|---|---|---|---|
| Create backup from Source A | Cloud Backup management B via authorized role | Job succeeds | Job ID, data source, recovery point ID |
| Read recovery point catalog | Backup readonly B | Allowed | Audit event, redacted console screenshot |
| Delete Vault B from App Role A | Production-like app role A | Denied | Policy check or lab `AccessDenied` |
| Change retention via readonly | Backup readonly B | Denied | Effective permission result |
| Restore file from Backup B | Restore operator B | Succeeds to supported target | Restore job ID, checksum, RTO |
| Disable source app identity | Incident test A | Backup B remains accessible | Recovery point list/restore |
| Simulated missing KMS rights | Restore operator B | Decryption denied, alerted/escalated | Error code/mock evidence |
| Simulated replica lag | Backup owner B | Alerts when breaching RPO | Dashboard/metric event |
| Immutability check | Role with delete rights on WORM lab vault | Cannot delete before retention | Policy and `Locked` status |

**ECS note:** if using whole-instance backup, rehearse restores in the **source account** per Cloud Backup limits; if cross-account restore into a clean account is required, pick data backup modes supporting cross-account restore and rebuild host infra via IaC.

### 8.3. Pass Criteria

- Backups are genuinely managed in a separate account and app identities cannot destroy them.
- RAM trusts and permissions are explicitly scoped across **source/management accounts**, never using `AdministratorAccess` for convenience.
- IAM audits prove exactly who can back up, view, restore, edit policies, delete, and manage keys.
- Real recovery points exist, data restores and passes checksum/app checks, and actual RPO/RTO are measured.
- Immutability/retention fit data sources with proven coverage—never assuming all snapshots are immutable.
- Role loss, KMS errors, job failures, and replication lags trigger alerts or are handled in drill scenarios.
- Lab resources are cleanly reclaimed without exceeding budget.

## 9. Costs, Billing Attribution, and Lifecycle

Separating accounts clarifies ownership and permissions, yet **is not free**. Per Cloud Backup docs:

- Cross-account backup management itself adds no standalone feature fee, though **backup/restore/storage** and underlying services still incur charges.
- The management account typically pays Cloud Backup charges; for **ECS instance backup**, snapshots reside in the source account and snapshot fees bill to the source account.
- **Cross-region replication** adds destination storage and inter-region traffic; archiving, API requests, and internet restores may also incur fees depending on source type.
- Long immutable retention can **prevent deleting backups early to cut costs**, even after data becomes obsolete.
- Customer-managed KMS keys, logs, monitoring, and test restores must all be factored into DR budgets.

Track spend by tags/owners/cost centers, protected volume, recovery point count, retention, replication traffic, restore drill spend, and **post-project retention tail costs**. Avoid sharing one backup vault across accounts/tenants with conflicting sensitivity, permissions, or lifecycles.

## 10. Pitfalls to Avoid

**"With a separate backup account, immutability is unnecessary."** If the backup account or its principals are compromised, an attacker can still attempt deleting backups. Account separation, least privilege, and immutability address different threats.

**"Attaching `AliyunHBRFullAccess` is safe because it's scoped to Cloud Backup."** `FullAccess` includes destructive operations inside Cloud Backup; separate job/restore operators from deletion rights.

**"Cross-account ECS snapshots let us restore the whole ECS into a new account."** Cloud Backup docs state **whole ECS instance cross-account restore is not supported** in this mode; rebuild ECS in the new account and restore data separately.

**"An encrypted KMS vault means we can always restore."** If the key is disabled/deleted or DR principals lack policy access, backups become unusable.

**"One successful backup job is enough."** Does not prove backups hold complete recent data or that the app runs; run restore drills verifying checksums, schemas, and business workflows.

**"Replication alone suffices—no need to check recovery points."** Asynchronous replication lags and interacts with lifecycle/archiving; destination points may lag far behind source.

**"Deleting the source role erases old backups immediately."** Removing the cross-account role breaks future jobs and can disrupt restores, though existing backup data may remain in the management account. Separately evaluate **readability, decryptability, and restorability** rather than generalizing.

**"Using a single directory super-admin makes DR faster."** Over-broad org privileges expand blast radius. Use CloudSSO/delegated admins or dedicated identities where suitable, keeping break-glass time-bound and audited.

## 11. Practical Implementation Checklist

- [ ] Inventory ECS/ACK/OSS/RDS/NAS sources, regions, and data owners.
- [ ] Define clear RPO, RTO, retention, data obligations, and budgets.
- [ ] Choose cross-account backup vs. cross-account replication per objective without confusing them.
- [ ] Application accounts have **zero** permissions to delete vaults, alter retention, or manage backup KMS keys.
- [ ] Cloud Backup management account or delegated administrator verified in Resource Directory.
- [ ] RAM role assumption or Resource Directory authorization functioning with tightly scoped trust policies.
- [ ] Least-privilege RAM/STS roles separate backup operators, restore operators, auditors, and KMS custodians.
- [ ] Effective permissions tested, confirming destructive actions by unauthorized identities are denied.
- [ ] Backup policies enforce schedules, retention, backup locks/immutability, and encryption appropriate to vault/source.
- [ ] KMS keys and key usage rights active, with lifecycle reviews and disable/delete alerts.
- [ ] Replication targets verified to hold fresh recovery points within RPO and pass restore tests.
- [ ] Alerts active for backup failures, missing points, role/trust/policy/key changes, and replication lag.
- [ ] Restore drills pass end-to-end checksum and app verification in isolation, with measured RTO.
- [ ] Runbook exists for production compromise or threats against vaults/keys.
- [ ] Costs tracked across backups, snapshots, replication traffic, archives, and locked retention.

## 12. Official References

Data source support, regional availability, permissions, and lifecycle rules evolve over time. Before deploying to production, verify against current Alibaba Cloud documentation, console UI, and tenant configuration:

1. [Alibaba Cloud Cloud Backup — Cross-account backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-data-sources-across-alibaba-cloud-accounts) (2026-09-22): Resource Directory, RAM role assumption, service-linked roles, whole ECS instance restore limits, and dual-account responsibilities.
2. [Alibaba Cloud Cloud Backup — Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup) (2026-06-21): WORM, retention, scope across general/database vaults vs. ECS instance policies, and immutable archive distinctions.
3. [Alibaba Cloud Cloud Backup — Manage storage vaults](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-storage-vaults) (2026-10-09): vault creation, encryption/KMS, replication target vaults, stop-replication limits, and vault permissions.
4. [Alibaba Cloud Cloud Backup — Policy Center](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-backup-policies) (2026-10-09): schedules, retention, backup locks, encryption, tags, and replication.
5. [Alibaba Cloud Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup) (2026-08-28): asynchronous replication, supported data sources, archive limits, and costs.
6. [Alibaba Cloud Cloud Backup — RAM authorization](https://www.alibabacloud.com/help/en/cloud-backup/developer-reference/api-hbr-2017-09-08-ram) (2026-09-11): `hbr` action/resource/condition table and dependent actions.
7. [Alibaba Cloud Cloud Backup — Permission error for RAM user](https://www.alibabacloud.com/help/en/cloud-backup/support/what-can-i-do-if-the-insufficient-permissions-error-occurs-when-i-use-a-ram-user-to-back-up-data-from-an-ecs-instance) (2026-08-03): `AliyunHBRReadOnlyAccess`, `AliyunHBRFullAccess`, and custom policies.
8. [Alibaba Cloud Cloud Backup — Monitoring and alerting](https://www.alibabacloud.com/help/en/cloud-backup/security-and-compliance/monitoring-and-logging) (2026-06-02): Event Center scope and backup alerts.
9. [Alibaba Cloud Cloud Backup — Backup alerts](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/configure-a-backup-alert) (2026-05-01): notification contacts and alert delivery latency.
10. [Alibaba Cloud Resource Management — Resource Directory, Resource Group and tags](https://www.alibabacloud.com/help/en/resource-management/product-overview/differences-and-relationships-among-the-resource-directory-resource-group-and-tag-services) (2026-07-17): account-level isolation vs. resource groups.
11. [Alibaba Cloud Resource Management — Members logon methods](https://www.alibabacloud.com/help/en/resource-management/resource-directory/support/how-do-members-log-on-to-the-alibaba-cloud-console) (2026-09-23): RAM roles, users, and CloudSSO.
12. [Alibaba Cloud KMS — Key policy overview](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/overview-of-key-policies) (2026): intra-account and cross-account key permissions.
