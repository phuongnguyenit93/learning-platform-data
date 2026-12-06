# Isolating Backup Failure Domains from Protected Systems

A backup is only valuable when an organization can still access and restore it after an incident hits the primary system. If production and backups share the same administrative account, identity domain, encryption key, or storage region that can be wiped by a single action, attack, or misconfiguration, both can lose usability together. In that situation, having many backup copies does not equal independent recoverability.

**Backup failure-domain isolation** means designing and operating backups so that causes capable of corrupting, deleting, encrypting, or blocking access to the protected system do not simultaneously destroy or disable the backup copies needed for recovery. Isolation can apply at the level of accounts, administrative permissions, identities, networks, geographic regions, storage platforms, encryption keys, control planes, and human processes.

Within the DevOps Reliability Operations module, the objective is to evaluate a service's resilience against ransomware, administrative errors, regional outages, data corruption, credential loss, and provider failures. Backups require a failure domain sufficiently independent for the service's criticality, RPO/RTO, and threat model. Operational Readiness Review (ORR) must assess both the ability to create backups and the ability to retain, access, and restore them when production or the primary control plane is no longer trustworthy.

## 1. Why Do Backups Need an Independent Failure Domain?

Backups are created from production systems, yet should not depend entirely on the same resources susceptible to failure. If production and backups share an administrative point or common fault trigger, they can fail simultaneously.

For example, an organization stores database snapshots inside the same cloud account as production. A stolen admin credential holds permissions to delete the database, snapshots, and backup buckets. Snapshots may run on schedule and pass job checks yet still fail to protect the organization against that attack.

Other scenarios include:

- A retention misconfiguration is applied simultaneously to production and the backup bucket.
- Ransomware leverages credentials with read and delete rights across both primary data and backup copies.
- A cloud account is locked or compromised, cutting off access to both the application and backups.
- A regional outage renders production, snapshots, and the backup catalog unusable together.
- The sole encryption key is deleted or loses access permissions, leaving backup bytes intact yet undecryptable.
- Shared DNS, identity provider, or network control planes fail, blocking both production admin actions and restoration.
- An operator accidentally acts on shared storage and deletes both primary and backup copies.

Failure-domain isolation reduces the probability that a single incident destroys both live data and the recovery path. It does not eliminate every risk. Identify remaining common failure causes, measure restore capability, and document limitations.

### Backup Job Success Does Not Prove Recoverability

A successful backup job status proves only that copy creation finished as reported by the tool. It does not prove:

- The backup was written to an independent failure domain.
- Production accounts cannot delete or modify backup contents.
- Retention and immutability are enforced.
- Encryption keys exist and are accessible in an emergency.
- Catalogs, metadata, and details needed to locate the right backup remain intact.
- Data can be retrieved outside the production environment.
- Restore finishes within RTO and data meets RPO.
- The application can start and operate after restore.

Therefore, backup evidence must include both independence verification and practical recovery tests.

## 2. Understanding Failure Domains and Shared Fate Between Production and Backups

A **failure domain** is a group of components that can be affected together by a single cause or event. **Shared fate** occurs when two seemingly separate systems still depend on a common component, privilege, or condition enabling both to fail together.

A backup is independent only when major production failure causes cannot easily impact the backup copy or restoration capability. Absolute separation of everything is not always required; isolation depth should match business impact and the scenarios to withstand.

### Failure-Domain Layers to Examine

| Layer | Potential Shared Fate | Ways to Reduce Common Dependencies |
|---|---|---|
| Account / subscription / project | Production identity has permission to delete backup buckets or snapshots in the same account | Separate administrative accounts, subscriptions, or projects |
| Identity / IAM | Same admin, role, or federation can edit both production and backups | Separate roles, restrict privileges, use independent backup identities |
| Credentials / secrets | Application or pipeline credentials have permission to delete backups | Use dedicated credentials with scoped write-only rights and no deletion rights |
| Storage | Backups reside on the same volume, cluster, or storage account and can be deleted together | Use independent storage targets, retention locks, and cross-platform copies when needed |
| Region / zone | Production and backups share a geography or outage domain | Copy to another region per DR requirements |
| Network / DNS | Restore depends on DNS, VPNs, gateways, or routes existing only in production | Maintain tested management paths and recovery connectivity |
| Control plane | A single control plane manages both production and backups | Separate admin rights, protect policies, and prepare independent access workflows |
| Encryption / KMS | A single key or key administrator can break decryption | Separate key domains, protect keys, and test restore permissions |
| Catalog / metadata | Losing the backup catalog makes it impossible to locate copies to restore | Back up catalogs, configurations, and metadata independently |
| People / process | Only one team or individual can approve and perform restores | Split duties, designate backup operators, break-glass access, and runbooks |
| Provider / supply chain | Same provider or backup tool suffers a broad outage | Consider off-platform independent copies or suitable export formats |

### Mapping Dependencies for the Recovery Path

Map both the backup creation path and the restore path. These two paths can have different dependencies.

The backup creation path typically includes:

1. Production database or filesystem.
2. Backup agent or export API.
3. Scheduler and orchestration.
4. Credentials with read permissions.
5. Network path to the backup target.
6. Backup storage and retention policy.
7. Encryption keys and metadata catalog.
8. Monitoring, alerts, and job history.

The restore path may require:

1. Authorized personnel and emergency identities.
2. Independent management channels and networking.
3. Backup catalog or location manifest.
4. Decryption keys.
5. Restore tools and required images/packages.
6. Clean infrastructure to stand up the recovery environment.
7. Integrity verification procedures.
8. DNS, certificates, identities, and dependencies to bring the service back online.

If the restore path depends on the very production environment currently failing, recovery can be blocked. For instance, if the runbook requires signing into the production identity provider to retrieve backup credentials while that identity provider is compromised, recovery stalls. Designs must provide controlled, independent emergency access.

## 3. Defining Threat Scenarios and Required Isolation Depth

Not every service requires the same backup architecture. First identify the incidents to withstand, potential blast radius, and recovery time targets.

### Threat Model for Backups

Common scenario groups:

| Scenario | Assets at Risk | Questions to Evaluate |
|---|---|---|
| Accidental deletion | Databases, volumes, snapshots, buckets | Can backups be deleted inside the retention window? |
| Ransomware | Production and backups reachable from compromised credentials | Can attackers encrypt or delete backups? |
| Credential compromise | IAM roles, service accounts, access keys | What rights does a leaked credential hold over backup targets? |
| Insider threat | Data and retention policies | Can one person both create and delete copies or shorten retention? |
| Malicious / faulty automation | IaC, CI/CD, backup policies | Could an automated change wipe backups en masse? |
| Region outage | Production, snapshots, KMS, catalog | Do backups exist outside the region's failure domain? |
| Provider outage | Storage, management APIs, control plane | Is there an alternate path to access or export data? |
| Key loss | Encrypted backups | Can keys and decryption rights be recovered? |
| Data corruption | Databases, backup chains, replicated copies | Is there a clean recovery point prior to corruption onset? |
| Catalog loss | Backup indexes, manifests, metadata | Can the backup index be located or rebuilt? |
| Network isolation | Production network, VPN, private endpoints | Does restoration have an alternate connectivity path? |
| Process failure | On-call staff, approvers, runbooks | Are backup operators and emergency privileges available? |

The threat model should specify actors, privileges they could seize, impacted components, and recovery goals. For example, ransomware often uses application write rights and stolen admin credentials; a regional failure impacts all platform services in that region. Defenses must match the causes.

### Sizing Independence by Criticality

Services can be grouped into reference tiers:

- Services whose data can be rebuilt from other sources and can tolerate longer recovery times may keep backups on the same platform while still guarding against accidental deletion and credential errors.
- Business-critical services require copies in a separate account or project, locked retention, and tested restores.
- Services with severe data-loss impact or requiring recovery across region/provider outages may need cross-region, cross-account, immutable, or offline copies alongside an independent restore path.

This is a guiding framework, not a mandatory classification. Service owners and business owners must determine requirements based on BIA, RPO, RTO, retention obligations, and the threat model.

## 4. Separating Accounts, Subscriptions, and Administrative Rights

Account or project separation is a major way to limit blast radius. If production administrators hold full admin rights over the backup target, creating a separate account while sharing admin privileges yields no real independence.

### Account Separation Model

A reference model:

~~~mermaid
flowchart TD
    subgraph PROD["Production account / subscription"]
        APP["Application"]
        DB["Production database"]
        AGENT["Backup exporter / agent"]
    end

    subgraph BACKUP["Backup account / subscription"]
        VAULT["Backup vault"]
        LOCK["Retention / immutability policy"]
        CATALOG["Backup catalog"]
    end

    subgraph RECOVERY["Recovery account / clean environment"]
        RESTORE["Restore tooling"]
        TARGET["Isolated restore environment"]
        VERIFY["Integrity and application validation"]
    end

    DB --> AGENT
    AGENT -->|"Write-only / scoped backup path"| VAULT
    VAULT --> LOCK
    VAULT --> CATALOG
    RESTORE -->|"Authorized restore read"| VAULT
    RESTORE --> TARGET
    TARGET --> VERIFY
~~~

In this model:

- Production can push backup data through a narrowly scoped path.
- Production workloads lack permissions to delete backups, alter retention, or administer the vault.
- The backup account owns storage, retention, and auditing.
- The recovery account or clean environment holds tooling to restore when production is untrusted.
- Restore access is granted via emergency procedures and recorded in audit logs.

Account separation is insufficient if an organization administrator, identity federation, or automation role still holds permissions to delete every account. Analyze top-level privileges and admin access recovery procedures.

### Separating Write, Read, and Delete Permissions

Distinguish permissions across roles:

| Role | Appropriate Permissions | Permissions to Restrict |
|---|---|---|
| Backup writer | Write backups to designated target or prefix | No deletion, no retention edits, no account administration |
| Backup operator | Monitor jobs, verify results, manage schedules per policy | Cannot break immutability or delete retained copies |
| Restore operator | Read and restore authorized backup copies | Cannot alter retention or delete vaults |
| Backup security administrator | Manage backup policies and permissions | Dedicated account, MFA, approvals, and audits |
| Emergency approver | Approve privileged actions per workflow | No standing permissions broader than necessary |
| Production application identity | Read/write application data | No backup administration permissions |

Apply least privilege and separation of duties. People or service accounts that create backups should not inherently hold deletion rights. Production operators should not be able to shorten retention or break immutability locks using application credentials.

### Controlling Policy Changes

Retention, immutability, replication, and encryption policies are high-impact configurations. Require:

- Versioned policies with audit trails.
- Approval gates for changes that could weaken protection.
- Waiting periods or extra approvals for deletion actions.
- Alerts when retention is shortened, locks are modified, or replication is disabled.
- Protection of IaC state, pipelines, and policy deployment permissions.
- Testing confirming production roles cannot modify backup policies.

## 5. Separating Identities and Credentials

One of the most common causes of shared fate is sharing identities or credentials. If production credentials are compromised, attackers can use them to delete backups or alter policies.

### Dedicated Backup Credentials

Backup creation credentials should:

- Read only required source data.
- Write only to designated targets or namespaces.
- Hold no permissions to delete objects or vaults.
- Hold no permissions to alter retention, immutability, or encryption policies.
- Have appropriate lifetimes or rotation mechanisms.
- Be stored in a secret manager with minimal access.
- Be audited for usage and permission changes.

Never embed backup admin keys in images, source code, scripts, or production config files. Never share restore credentials broadly across teams.

### Independent Restore Identities

When the production identity provider is compromised or unavailable, restoration must still succeed. Organizations can prepare:

- Dedicated emergency identities scoped to backup/recovery.
- MFA and break-glass procedures.
- Two-person approval for high-impact actions.
- Emergency credentials stored and controlled per policy.
- Revocation and rotation mechanisms post-use.
- Login testing during exercises without relying on production identity paths.

Break-glass must not turn into a shared administrative account. Assign accountable owners, protect authentication factors, time-box granted privileges, and review audit logs after use.

### Separating KMS Permissions from Data Permissions

Encryption keys can become a common point of failure. If the same key administrator can delete keys used by both production and backups, backups can become undecryptable even while objects remain intact.

Determine:

- Which keys encrypt backups and which keys encrypt production.
- Who can use keys, administer keys, and delete keys.
- Whether backup keys are protected from production credentials.
- Whether keys have appropriate retention, recovery, or deletion protection policies.
- Whether compliant key copies or recovery procedures exist.
- Whether decryption permissions can be granted inside the recovery environment.
- How key rotation affects older backups.

Separating keys does not mean storing raw keys beside backups. Follow key management workflows, access controls, and security requirements. Key recovery must be rehearsed because backups cannot restore if keys or required metadata are lost.

## 6. Geographic, Storage, and Platform Separation

Physical or logical separation at the storage layer guards against certain infrastructure and provider outages. However, understand the exact guarantees provided by the vendor.

### Cross-Zone and Cross-Region

- **Cross-zone** protects against localized zone outages, yet does not necessarily survive regional or region-wide control plane failures.
- **Cross-region** reduces regional shared fate, yet may still share the same account, identity, KMS, or organization.
- **Cross-account and cross-region** combines two isolation layers, lowering the risk that one admin privilege or regional outage affects both.
- **Cross-provider** reduces single-vendor dependency, yet increases cost, complexity, transfer time, and restore testing effort.

Never treat a cross-region copy as automatically immutable or permission-independent. If the production account can delete replicas in another region, backups can still be destroyed using the same credential.

### Independent Storage and Offline Copies

Options include:

- Dedicated backup vaults or storage accounts.
- Object storage with retention locks or write-once-read-many.
- Copies replicated to another account.
- Offline or air-gapped copies per procedure.
- Periodic exports to formats readable by independent tooling.
- Copies on another platform or provider when risk demands.

Offline or air-gapped copies protect against credentials and malware reaching production networks, yet introduce operational overhead: mounting workflows, media checks, physical custody, encryption, inventorying, and read testing. Never create offline copies and forget to test readability.

### Understanding Snapshot and Replication Limits

Snapshots and replication are useful for availability or rapid recovery, yet do not automatically replace independent backups:

- Snapshots can be deleted with the same admin rights as the source volume.
- Replication can copy accidental deletions or encrypted data.
- Replicas may contain corrupted data before detection occurs.
- Snapshots tied to the same storage service or account can suffer the same provider outage.
- Replication lag may prevent copies from meeting RPO.

Distinguish high availability, replication, point-in-time recovery, and backup. They address different failure modes and must be combined according to requirements.

## 7. Immutability, Retention, and Ransomware Protection

**Immutability** prevents backup contents from being altered or deleted during a protected period. This mechanism is typically implemented via retention locks, object locks, or write-once-read-many policies.

Immutability reduces the risk of ransomware or compromised credentials deleting backups, yet works only if policies and admin permissions are properly protected.

### Retention Locks

Specify:

- Minimum and maximum retention durations.
- Governance versus compliance lock mode per platform capability.
- Who can modify or bypass locks.
- When objects are allowed to expire.
- How legal holds requiring longer retention are handled.
- Storage costs and lifecycle transitions.
- Policy verification procedures after changes.

A policy stating “backup is immutable” without configuration evidence and delete-permission tests is insufficient.

### Ransomware Protection

A ransomware-resilient design should ensure:

- Production credentials cannot delete or overwrite backups.
- Backups have retention locks and dedicated accounts.
- Copies exist in another failure domain.
- Backup catalogs and logs are protected.
- Capability exists to identify infected backups or backups containing encrypted data.
- Recovery points exist prior to intrusion onset.
- A clean restore environment exists that does not reintroduce malware or compromised configurations.
- Security verification procedures apply before reconnecting production.

Ransomware can persist in a system for some time before detection. Retaining only the latest backup means recent copies may already hold encrypted or tampered data. Retention must hold enough history to select a clean recovery point according to the threat model and data policy.

### Do Not Equate Immutability with Correctness

Immutability protects a backup from alteration after writing. It does not prove the backed-up data was valid when created. If the database was already corrupted or attackers altered data before the backup ran, an immutable copy still preserves corrupted data.

Combine backups with integrity checks, malware scanning where appropriate, point-in-time recovery, anomaly detection, multiple recovery points, and clean-point selection procedures.

## 8. Protecting Catalogs, Metadata, and Recovery Configuration

To restore, the organization must know where backups live, which workload they belong to, when they were created, which key they use, and in what order to recover. Lost catalogs or manifests can leave data intact yet unlocatable or undecryptable.

Information to protect includes:

- Backup IDs, timestamps, and data sources.
- Database/schema versions or application versions.
- Backup type: full, incremental, differential, log/WAL, or snapshot.
- Dependencies among segments in a backup chain.
- Encryption key identifiers and metadata needed for decryption.
- Checksums, manifests, and integrity status.
- Retention, region, account, and storage location.
- Restore order and dependency order.
- Required application, network, identity, and infrastructure configuration.
- Restore test results and matching runbooks.

### Backing Up the Catalog and Backup Configuration

The catalog needs an independent copy, versioning, and rebuild capability from manifests if supported by the platform. Backup policy configs, IaC, scripts, and runbooks must also reside outside sole dependence on the protected production repository or account.

If the backup catalog holds sensitive details, encrypt it and control access. Never place raw credentials or secrets inside the catalog.

### Restores Should Not Depend on the Production Control Plane

Some backup tools require the provider's control plane to list vaults, trigger restore jobs, or grant permissions. If the control plane suffers an outage, restoration may be blocked even though objects remain intact.

Evaluate:

- Are alternate APIs or access paths supported by the vendor?
- Can backups be exported to another format?
- Are standalone restore tools stored in the recovery account?
- Are images, packages, plugins, and licenses for restore tools available?
- Can minimal networking and identity be stood up without the production control plane?
- Are vendor support paths and emergency ticketing privileges clear?

Not all managed backup services permit restoration completely independent of the provider's control plane. Where dependencies remain, log them as risks and establish suitable fallbacks rather than assuming total isolation.

## 9. Designing an Independent Restore Path and Clean Environment

Restore capability must be designed alongside backups. A copy in a separate account without authorized operators, decryption tools, or target infrastructure still cannot recover the service.

### Recovery Environment

The recovery environment should be provisionable when production is untrusted. Prepare:

- Recovery account or subscription.
- Isolated network segment with controlled routing and DNS.
- Emergency identities and MFA.
- Tested restore tooling, images, and packages.
- Approved access to backup vaults and encryption keys.
- Independently stored IaC or platform configurations.
- Scanners and malware/integrity verification workflows.
- Application testing mechanisms prior to reopening production connectivity.
- Incident communication channels and runbooks accessible outside production.

Clean environments must stay isolated from potentially compromised resources. Never restore directly onto a host or network controlled by ransomware without sanitization and verification procedures.

### Restore Dependency Graph

~~~mermaid
flowchart TD
    A["Incident confirmed"] --> B["Activate recovery authority"]
    B --> C["Access recovery identity and network"]
    C --> D["Read backup catalog / manifest"]
    D --> E["Obtain key decryption access"]
    E --> F["Select clean recovery point"]
    F --> G["Restore into isolated environment"]
    G --> H["Verify checksums and integrity"]
    H --> I["Test schema and application"]
    I --> J["Reconcile data and approve"]
    J --> K["Reopen connectivity in stages"]
~~~

If a step depends on failing production systems, find an alternative or explicitly document the RTO impact. For example, if management DNS exists only inside production, the recovery environment needs a controlled DNS resolver or address-based access method.

### Selecting the Recovery Point

The latest backup is not always the best copy. Examine:

- When data corruption or intrusion started.
- Whether RPO and transaction logs suffice to recover to the required point.
- Backup integrity check results.
- Malware scanning or anomaly check results where appropriate.
- Compatibility across backups, schemas, and application versions.
- Key and catalog recoverability.
- Risk of data loss generated after the recovery point.

Selecting the recovery point requires business owner and incident authority sign-off per policy. If corruption onset is unknown, you may need to restore multiple points to inspect or coordinate investigation before opening the service.

## 10. Evaluating RPO, RTO, and Backup Independence

**RPO (Recovery Point Objective)** is the maximum data loss the business can accept, typically expressed as the time interval between the latest recoverable data point and the incident. **RTO (Recovery Time Objective)** is the target time to restore a service or function to a defined operational level.

A failure-domain-isolated backup taken once daily may miss a 15-minute RPO. A cross-region copy may meet RPO yet restore too slowly and miss RTO. Evaluate both.

### Factors Affecting RPO

- Full/incremental backup frequency.
- Transaction logs, WAL, or continuous data protection.
- Replication lag and data transfer time.
- Snapshot schedules and backup windows.
- Job failure detection time.
- Gaps between recovery points.
- Copy accessibility when the production account or region fails.

### Factors Affecting RTO

- Incident detection and declaration time.
- Time to grant recovery permissions and access the vault.
- Time to locate the catalog and select a recovery point.
- Time to retrieve keys, download, and decrypt data.
- Network throughput and data volume to restore.
- Time to provision infrastructure, databases, and applications.
- Integrity, schema, application, and reconciliation checks.
- Approval and traffic cutover time.

An RTO calculation must include human and validation steps, not solely tool restore execution time.

### RPO/RTO Verification Table

| Question | Evidence |
|---|---|
| How far is the latest recovery point from the incident time? | Backup timestamps, log positions, restore tests |
| Does a copy exist outside production's failure domain? | Account/region/storage architecture |
| Are backups accessible when production identity fails? | Recovery identity exercises |
| Are keys and catalogs available? | Key recovery tests, catalog restores |
| How long does restoration take at realistic data size? | Timed restore reports |
| Does the application operate after restoration? | Functional validation |
| Is the data accurate and complete? | Checksums, invariants, reconciliation |
| Were RPO/RTO targets met in the tested scenario? | Report comparing actuals against objectives |

## 11. Verifying Failure Domains Through Testing

Architecture diagrams or policy documents do not prove backups are isolated. Test actual permissions and dependency paths.

### Testing Permissions and Deletion Resistance

- Use the production application identity to test scoped backup writes to the target.
- Confirm that identity cannot delete objects, vaults, or alter retention.
- Confirm production roles cannot disable immutability or delete encryption keys.
- Test policy changes in a safe environment to verify approvals and audits.
- Confirm the backup account denies deletion attempts from production credentials.
- Inspect privileges of top-level organization administrators and automation roles.

Tests must run in test environments or on approved test objects. Never attempt deleting live production backups to test policies.

### Testing Independent Restoration

- Disconnect or simulate unavailability of the production identity provider.
- Use the recovery identity following break-glass procedures.
- Access the backup vault from the recovery environment.
- Restore the catalog or use an independent manifest.
- Retrieve keys and decrypt backups using approved procedures.
- Restore to a clean environment without using production storage or hosts.
- Verify checksums, schemas, data, and application behavior.
- Time every step and total RTO.
- Record any steps still dependent on external control planes or personnel.

### Failure-Domain Test Scenarios

| Scenario | What to Verify |
|---|---|
| Production account locked | Backup account and recovery access still operate |
| Production credentials leaked | Compromised credentials cannot delete or alter backups |
| Production region unavailable | Off-region copies can be accessed and restored |
| Backup job writes bad data | Integrity checks detect invalid copies |
| Ransomware in production | Immutable/offline copies remain unaltered with a clean recovery point |
| KMS or key admin unavailable | Controlled, independent key recovery procedure works |
| Backup catalog lost | Catalog can be rebuilt or fallback manifest used |
| Production network isolated | Recovery network can still reach backups |
| Backup provider control plane down | Limitations and fallback options are documented |
| Recovery operator unavailable | Backup operators and alternate approvers are ready |
| Restore from incrementals | Full/incremental/log chain is complete and ordered |
| Recovery environment compromised | Clean environment can be provisioned and verified before restore |

### Evidence to Retain

A test report should record:

- Scenario, scope, and assumptions.
- Backup ID, recovery point, and data source.
- Accounts, regions, storage, and identities used.
- Tested permissions and allow/deny outcomes.
- Required keys, catalogs, and restore tools.
- Time spent on access, download, decryption, restore, and validation.
- Target versus actual RPO/RTO.
- Errors, limitations, manual steps, and remaining dependencies.
- Executor, approver, and runbook links.
- Remediation actions, owners, and due dates.

## 12. Integrating Backup Isolation into Operational Processes

Backup isolation is not a one-time setup. Accounts, IAM, keys, storage policies, regions, vendors, and business requirements all evolve.

### Ownership

Clearly assign:

- Service owner confirms data needing protection, criticality, and RPO/RTO.
- Backup platform owner manages vaults, retention, immutability, and jobs.
- Security owner evaluates threat models, IAM, encryption, and ransomware controls.
- Recovery owner maintains the recovery environment, tooling, and runbooks.
- Operations/SRE monitors jobs, alerts, lag, capacity, and test results.
- Business owner confirms post-recovery data and functionality meet needs.

One team may hold multiple roles, yet ultimate accountability and privileged action approvers must be clear.

### Operational Alerting

Monitor:

- Backup job failures or missing new recovery points.
- Replication lag or stalled copy jobs.
- Changes to retention, object locks, or immutability.
- Denied or executed delete/overwrite operations.
- Anomalous IAM privileges or new credentials granted deletion rights.
- Expiring, disabled, or scheduled-for-deletion keys.
- Out-of-sync catalogs/manifests.
- Storage capacity or quotas nearing limits.
- Failed restore tests or exceeded RTO.
- Backups failing integrity checks.
- Untested recovery accounts or break-glass access.

Alerts must reach appropriate owners. If backup failures notify only inside a broken production monitoring system, teams may miss them. Maintain an independent monitoring channel or notification path outside the primary failure domain.

### Runbooks

Backup/restore runbooks must cover:

- Triggers for backup incidents or recovery activation.
- How to locate the latest and clean backup copies.
- How to access the backup account and recovery identity.
- How to retrieve catalogs, keys, and restore tools.
- Order for restoring data and dependencies.
- How to verify integrity and application behavior.
- How to reconcile data and confirm RPO.
- Who holds authority to approve reopening traffic.
- Communication channels if the control plane or provider fails.
- How to revoke break-glass access and audit post-incident.

Runbooks must be stored where they remain accessible when the production documentation system or primary identity provider is down.

## 13. Comprehensive Example: Protecting Backups for a Payment Service

A payment service runs on cloud with a managed database, object storage, KMS, and a backup vault. Initially, the production database and backup vault sit in the same account; the pipeline role holds both write and delete backup permissions. The key encrypting production also encrypts backups. Operations discovers high shared fate in this design.

### Risk Analysis

| Component | Initial Design | Risk | Mitigation Direction |
|---|---|---|---|
| Account | Production and backups in the same account | Account credentials can delete both | Move vault to dedicated backup account |
| IAM | Pipeline holds write and delete rights | Compromised credentials can wipe backups | Restrict writer role to write-only |
| Retention | Editable via production roles | Attackers shorten retention | Retention locks and separate approvals |
| Region | Backups in the same region | Regional outage hits both | Copy to another region per RPO |
| KMS | Shared key and admins | Key deletion breaks decryption | Separate key domains and protect key lifecycle |
| Catalog | Stored only in production | Losing production loses restore instructions | Independent backup catalog/manifest copy |
| Recovery | Restore using production identity | Unable to restore when identity compromised | Dedicated recovery identity and network |
| Monitoring | Alerts sent to production dashboard | Missed alerts when production is down | Independent alerting channel |

### Improved Architecture

- Production database sends backups using a narrowly scoped writer identity.
- Backup account owns the vault, retention, and audit logs.
- Backup copies transfer to another region per recovery targets.
- Object locks or immutable retention block deletion for the approved duration.
- Backup keys use a dedicated key management workflow.
- Catalogs and runbooks have copies outside production.
- Recovery account provides independent identities, networking, and restore tooling.
- Restore tests run periodically in an isolated environment.

### Verification in ORR

ORR requires evidence that production credentials cannot delete backups; retention locks are active; the recovery identity can access the vault; keys and catalogs are retrievable; off-region copies restore; and the payment application works after validation. The team must also specify how pending transactions at recovery time are handled and reconciled with providers before reopening new transaction processing.

Do not mark Ready simply because the backup account was created. Prove the independent restore path works and ensure residual limitations are accepted by owners.

## 14. Sample Backup Isolation Profile

The template below illustrates information managed in a service profile or operational docs. It is not a standard schema for any specific platform.

~~~yaml
backup_protection:
  service: payment-service
  owner: payments-service-owner
  criticality: high

  protected_assets:
    - payment-database
    - transaction-ledger
    - backup-catalog
    - service-configuration

  objectives:
    rpo_minutes: 15
    rto_minutes: 120

  failure_domain:
    production_account: prod-account
    backup_account: isolated-backup-account
    recovery_account: clean-recovery-account
    backup_region: secondary-region
    storage_type: immutable-object-vault

  access:
    production_backup_role: write-only-scoped
    restore_role: recovery-only
    delete_permission: separate-approval
    break_glass: enabled
    mfa_required: true

  protection:
    immutable_retention_days: 35
    cross_region_copy: enabled
    encryption_key_domain: backup-key-domain
    catalog_copy: independent
    integrity_validation: enabled

  recovery:
    environment: isolated-recovery-network
    runbook: "link-to-approved-runbook"
    last_restore_test: "YYYY-MM-DD"
    measured_rpo_minutes: 10
    measured_rto_minutes: 95

  review:
    owner: payments-service-owner
    next_review: "YYYY-MM-DD"
~~~

Values in the sample are illustrative only. RPO, RTO, retention, regions, accounts, access permissions, and storage types must be determined from actual requirements, vendor contracts, and security policies. Do not use sample account or key names as deployment values.

## 15. Bringing Results into Operational Readiness Review

ORR should evaluate backup isolation as an architectural property and operational capability, not merely a scheduled job.

Questions to answer:

- Do production and backups share accounts, identities, credentials, or deletion rights?
- Can production workloads alter retention, immutability, or encryption policies?
- Do backups reside outside the regional/provider failure domains the service must withstand?
- Can backup keys and catalogs be accessed if the production control plane fails?
- Are immutable/offline copies aligned with the threat model?
- Do clean recovery identities, networks, and environments exist?
- Are runbooks accessible outside production?
- Do restore tests measure actual RPO/RTO and verify application/data correctness?
- Are backup monitoring and alerts independent from the primary failure domain?
- Do remaining shared-fate risks have owners and approvers?

Three statuses can be used:

| Status | Conditions Related to Backup Isolation |
|---|---|
| **Ready** | Critical failure domains are appropriately separated; permissions, keys, catalogs, and restore paths are verified |
| **Ready with actions** | Shared dependencies remain within accepted limits, with compensating controls, owners, deadlines, and approvals |
| **Not ready** | Production can delete or disable all backups; copies are unreachable when production fails; or restoration is unproven |

A service may not need cross-provider copies if its threat model and recovery requirements do not demand them. However, the rationale for the chosen isolation level must be documented. Lacking cross-provider backups is not automatically a blocker; having zero backups independent of production credentials can be a severe risk.

## 16. Common Mistakes

**Treating same-account snapshots as independent backups.** Snapshots can be deleted by the same admin credentials. Separate permissions and evaluate account-level failures.

**Separating storage without separating IAM.** Separate buckets where production admins still hold delete rights retain shared fate. Check effective permissions at every layer.

**Sharing keys between production and backups without a recovery plan.** Key deletion or lost permissions can disable both. Manage key lifecycles and test restores.

**Assuming cross-region suffices against ransomware.** Attackers can delete replicas in another region if admin rights are shared. Enforce account isolation and immutability.

**Treating replication as backup.** Replication can copy corrupted or deleted data. Maintain historical recovery points and integrity validation.

**Having immutable copies without checking data cleanliness.** Immutable copies can contain corruption or malware already present before backup. Keep multiple recovery points and clean-point selection procedures.

**Not backing up catalogs and metadata.** Objects exist yet order, keys, or dependencies for restore are unknown. Maintain independent catalog copies.

**Restoration depending on production identity and network.** When production is compromised or down, the recovery path is also blocked. Rehearse recovery identities and networks.

**Ignoring restore cost and duration.** Remote copies may face egress costs, quotas, or low throughput that break RTO. Test at realistic data scale.

**Not testing deletion and retention permissions.** Policies on paper do not prove live credentials cannot destroy backups. Run allow/deny and audit tests.

**Testing only backup creation.** Succeeded jobs do not prove data can be decrypted, restored, and run by the application. Run end-to-end restore tests.

**Failing to update designs after changes.** New accounts, regions, providers, keys, or pipelines can introduce new shared fate. Review after changes and incidents.

## Conclusion

Isolating backup failure domains from protected systems ensures production cannot easily destroy or disable the backup copies needed for recovery. Consider accounts, identities, credentials, storage, regions, networks, control planes, encryption keys, catalogs, people, and processes simultaneously.

A solid design separates write rights from delete rights, protects retention and keys, stores copies in appropriate failure domains, and prepares clean recovery identities, networks, and environments. The value of the design is proven only when the organization can access, decrypt, restore, and verify data under scenarios where production or the primary control plane is no longer trustworthy. Such evidence enables ORR to accurately evaluate RPO/RTO, residual shared fate, and safe service handover.
