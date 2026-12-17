# Separating Git Data, Database, and Configuration to Protect in Bitbucket Data Center

A copy of the Bitbucket installation directory is not sufficient to restore a Data Center instance. Git data, pull request metadata, configuration, encryption keys, and supporting components reside in **different storage locations**. If you back up only the database, repositories may be missing; if you back up only the home directory, PR state, users, and permissions may not match; if encryption keys are lost, stored secrets may not be decryptable after a restore.

This lesson belongs to the **Data Center Operations** chapter of the **COLLABORATION_BITBUCKET** module. It helps administrators accurately classify Bitbucket Data Center assets, choose a consistent backup method, and establish a recovery sequence for a development collaboration system encompassing Git repositories, branches, pull requests, code reviews, permissions, integrations, and CI/CD.

> **Scope:** Self-managed Bitbucket **Data Center**. In a cluster, you must distinguish the per-node local `BITBUCKET_HOME` on each application node from the shared `shared` directory mounted in common. If Bitbucket Mesh is used, repository data resides on the Mesh nodes, and the home directory of **each Mesh node** must be protected. Paths and filenames below are examples; verify your exact version, topology, and Atlassian documentation before applying.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Git repository data**, **database metadata**, **shared/local home**, **Mesh data**, **configuration**, and **derived data**.
2. Identify which data resides in the filesystem, the database, and external systems.
3. Explain why Git repositories and the database must be backed up in a consistent state.
4. Build an inventory of configuration files to protect, especially `bitbucket.properties`, encryption keys, and secured configuration.
5. Distinguish source data that requires backup from rebuildable cache/search indexes.
6. Select **Zero Downtime Backup**, **DIY Backup**, or offline full-shutdown snapshots according to infrastructure capabilities.
7. Design backups for shared home, the database, and each Mesh node.
8. Protect encryption keys, certificates, private keys, connection details, and secrets in the backup repository.
9. Establish a restore sequence to avoid starting Bitbucket with a database and filesystem from two different points in time.
10. Understand the role and limitations of the **integrity checker** after recovery.
11. Establish manifests, RPO/RTO, retention, and periodic restore testing.
12. Distinguish between "having a backup" and "having proven the ability to restore the instance."

## 2. Bitbucket Data Center Data Map

Atlassian identifies three core data sources that must be backed up consistently:

- **Home directory on the filesystem:** contains repository data, log files, plugins, and related data/configuration.
- **Home directory of each Mesh node:** must be backed up if Bitbucket Mesh is used to store repositories.
- **Database:** contains pull requests, comments, users, groups, permissions, and other metadata.

Beyond these three sources, you must inventory configuration and encryption keys, external authentication systems, certificates, load balancers, DNS, proxies, secret managers, and integrations that the instance requires to operate.

### Classification Matrix

| Data Group | Typical Contents | Storage Location | Protection Method |
| --- | --- | --- | --- |
| **Git repository data** | Git objects, commits, refs, branches, tags, and repository metadata on the filesystem. | Shared home in traditional architectures; Mesh node homes if using Mesh. | Consistent filesystem snapshot/backup. |
| **Collaboration metadata** | PRs, comments, review activity, users, groups, permissions, and related state. | Bitbucket database. | Database snapshot, dump, or point-in-time recovery. |
| **Application configuration** | `bitbucket.properties`, shared home configuration, plugin data, and secured settings. | Shared home and certain installation/node-local paths. | Versioned file/config backup with restricted permissions. |
| **Encryption material** | Encryption keys, secured data, and secret configuration. | Directories/files within shared home. | Encrypted backup, strict access control, and key recovery copies. |
| **Mesh repository data** | Repository replicas and data serving Git operations. | Home directory of each Mesh node. | Consistent per-node backup following supported procedures. |
| **Search index** | Indexes serving project, repository, and code search. | Remote OpenSearch data directory. | Typically rebuildable from home and database; retain connection configuration. |
| **Installation/runtime config** | `server.xml`, SSH server keys, TLS certificates, JVM options, service definitions. | Installation directory, OS, secret store, or infrastructure platform. | Configuration management and separate backup. |
| **External dependencies** | Database server, LDAP/AD, SAML IdP, SMTP, proxy, load balancer, DNS, monitoring. | Systems external to Bitbucket. | Backup/DR according to each system's policy. |

**Key takeaway:** Git data and database metadata are tightly coupled. A PR marked merged in the database must match the commit/ref state in the repository. Two independently readable copies do not automatically combine into a consistent instance.

## 3. Understanding `BITBUCKET_HOME`, the Installation Directory, and Shared Home

Do not confuse the application installation directory with the data storage location.

| Component | Role | Should it be protected? |
| --- | --- | --- |
| **Installation directory** | Contains the Bitbucket application, libraries, and version-specific runtime configuration. | Can be reinstalled at the exact version; must save customizations and modified config. |
| **`BITBUCKET_HOME` on single-node** | Home directory containing instance data. | Yes; includes persistent data and critical configuration. |
| **Local home on each cluster node** | Private home of each application node; contains logs, caches, temporary files, and node-local data. | Inventory it; protect logs/config needed for operations, while cache/temp can usually be regenerated. |
| **`${BITBUCKET_HOME}/shared` in a cluster** | Shared home mounted by all application nodes via the same path. | Mandatory; this is one of the primary data sources of the instance. |
| **Mesh node home** | Repository data and Mesh logs for each Mesh node. | Mandatory if using Mesh; must account for all nodes. |

### Conceptual Structure

```text
Bitbucket installation directory
├── bin/
├── conf/
│   └── server.xml              # if customized in this version/deployment
└── lib/

Application node 1
└── BITBUCKET_HOME/
    ├── caches/                 # usually regenerable
    ├── log/                    # logs per retention
    ├── tmp/                    # temporary
    └── shared/  ───────────────┐
                                │
Application node 2              │
└── BITBUCKET_HOME/             │
    ├── caches/                 │
    ├── log/                    │
    ├── tmp/                    │
    └── shared/  ───────────────┤
                                │
                         Shared filesystem
                         └── shared/
                             ├── bitbucket.properties
                             ├── keys/
                             ├── secured/
                             ├── secrets-config.yaml
                             ├── configuration / plugin data
                             └── repository data (if not using Mesh)
```

The diagram only illustrates common path groups. The exact contents of the home directory vary by version, plugins, and architecture. **In a cluster, only the `shared` directory is mounted in common; the remaining home directories are node-local.** Do not mount the entire `BITBUCKET_HOME` of one node onto other nodes.

### Why Separation Matters

- If you mistakenly back up the installation directory and omit the home directory, you keep the program without keeping the data.
- If you back up only the local home of one cluster node, you may miss the shared home and data on other nodes.
- If you copy all local caches/temp files, the backup may become larger without significantly increasing recoverability.
- If you omit shared config or encryption keys, the database and repositories may remain intact, yet Bitbucket will fail to operate properly on startup.

## 4. Git Repository Data: Protecting Code Content and History

Git repository data is essential for restoring source code management operations:

- Commit objects, trees, and blobs.
- Branch references and tags.
- Merge commits and development history.
- Repository-level Git data managed by Bitbucket.
- LFS objects or extended data if used by the architecture/version.
- Repository data stored in shared home or Mesh.

### Do Not Back Up Only the Working Tree

A ZIP archive of the default branch or a copy of a source code folder only captures the visible content at a single point in time. It can lose:

- Release/hotfix branches.
- Tags used for releases.
- Commit history and refs not on the default branch.
- Internal repository data that Bitbucket needs to operate.
- Metadata and configuration outside Git.

For Bitbucket Data Center, use an Atlassian-supported backup method for **home directory/repository storage**; do not substitute it with manually copying a working tree.

### Checking Repositories After Restore

When investigating corruption in a specific repository, Git can provide object database checks:

```bash
# Run inside a repository copy identified by an administrator.
git fsck --full

# Inspect repository refs.
git show-ref

# View recent commits.
git log --all --oneline -20
```

These commands are Git diagnostic tools; they **do not check database metadata**, do not replace backups, and do not automatically repair every form of repository corruption. Bitbucket's integrity checker also does not detect all internal Git object errors.

## 5. Database: Collaboration Metadata and Business State

The database holds data that cannot be reconstructed simply by fetching Git repositories:

- Pull requests and PR state.
- Comments, review activity, and participant information.
- Users, groups, and permissions managed by Bitbucket.
- Repository/project state and metadata.
- Links and business configuration stored in the database depending on the version.
- Data supporting integrations and applications according to Bitbucket's design.

### Why Must the Database Be Backed Up Together with the Filesystem?

Suppose someone merges a PR during a backup:

1. The Git repository records the merge commit and updates the target branch.
2. The database updates the PR to the Merged state and saves the merge activity.
3. If the filesystem snapshot is taken before the merge while the database snapshot is taken after the merge, the database may state the PR is merged while the repository snapshot does not yet contain that commit.
4. Upon restore, users may see PRs and Git refs out of sync.

The reverse can also occur: the repository already contains the commit, while the database snapshot still holds the old PR state.

### Distinguishing Data Inside and Outside the Database

| Data | Primary Source | Notes |
| --- | --- | --- |
| PR/comments/review metadata | Bitbucket database | Must be backed up at the same point in time as the home directory. |
| Repository commits/refs | Filesystem or Mesh | A database dump does not contain all Git objects. |
| Local users/groups | Bitbucket database depending on configuration | Must protect both sync configuration and permissions. |
| LDAP/AD users | External directory | The Bitbucket database does not replace backups of the directory server. |
| SAML identity provider | External IdP | Store IdP configuration, certificates, and recovery procedures separately. |
| Jira issue data | Jira database/service | Not in the Bitbucket database; back up according to Jira policy. |

### Database Backups Must Follow Vendor Procedures

Use supported tools and procedures for the deployed database, for example:

- PostgreSQL: logical dump or snapshot/PITR as required.
- SQL Server: full/differential/log backups per DBA policy.
- Oracle: RMAN or snapshots under a supported configuration.

Do not manually copy the data directory of a running database as a routine backup method. Do not run a standalone dump without coordinating the timestamp with the Bitbucket filesystem snapshot.

## 6. Application Configuration and Encryption Keys

Configuration determines how Bitbucket connects to the database, authenticates users, serves Git, and decrypts secrets. Some configuration files reside in shared home; some customizations reside in the installation directory or external systems.

### Files Atlassian Specifically Requires Protecting

| Relative Path | Contents | Consequence if Lost |
| --- | --- | --- |
| `${BITBUCKET_HOME}/shared/keys` | Encryption keys. | Bitbucket may be unable to decrypt encrypted secrets. |
| `${BITBUCKET_HOME}/shared/secured` | Additional secured configuration data. | Loss of secure configuration data needed for operation. |
| `${BITBUCKET_HOME}/shared/secrets-config.yaml` | Configuration related to encrypted secrets. | Unable to fully restore how Bitbucket handles encrypted secrets. |
| `${BITBUCKET_HOME}/shared/bitbucket.properties` | Bitbucket configuration properties, including certain connection and runtime details. | The instance may start with incorrect configuration or fail to connect properly to dependencies. |

**Do not skip `shared/keys`, `shared/secured`, or `shared/secrets-config.yaml` just because you backed up the database.** Atlassian warns that losing these files can render Bitbucket non-operational because it cannot access encrypted secrets.

### Configurations Outside Shared Home to Inventory

- `server.xml` and application container customizations, if any.
- `config/ssh-server-keys.pem` or SSH server key files depending on version/deployment.
- TLS certificates, private keys, and truststores.
- JVM options, heap settings, service units, and startup environment.
- Reverse proxy, load balancer, DNS, firewall, and SSH/HTTP endpoints.
- SMTP, LDAP/AD, SAML/SSO, OAuth, and application link configurations.
- Database endpoint, driver, and connection settings.
- Marketplace apps/plugins and compatible versions.
- Backup, monitoring, log forwarding, and alert routing configurations.

Paths can change across versions and installation methods. Maintain an inventory with version, owner, and configuration source; do not guess paths based on a sample server.

## 7. Protecting Secrets While Remaining Recoverable

Configuration backups often contain sensitive information. You must protect both the **encrypted content** and the **ability to decrypt**.

### Principles

1. Keep encryption keys and secured configuration in accordance with approved backup procedures.
2. Encrypt backups in transit and at rest.
3. Restrict backup read permissions to designated administrative groups.
4. Store key recovery material in a secure location with access controls and dual-control procedures if required by policy.
5. Do not write passwords, tokens, private keys, or secret values into manifests, backup logs, or tickets.
6. Record references to the secret manager, owner, rotation date, and credential re-issuance procedure.
7. Verify file permissions and ownership after restore.
8. Test secret decryption in a recovery environment before returning the system to production.

### Backup Manifest Without Secret Values

```yaml
# Organization-designed inventory template, not a Bitbucket configuration file.
configuration:
  bitbucket_properties:
    backed_up: true
    path: shared/bitbucket.properties
  encryption_keys:
    backed_up: true
    path: shared/keys
    storage_class: restricted-encrypted
  secured_configuration:
    backed_up: true
    path: shared/secured
  secrets_config:
    backed_up: true
    path: shared/secrets-config.yaml
external_secrets:
  provider: approved-secret-manager
  recovery_reference: vault://platform/bitbucket/restore
  secret_values_in_manifest: false
```

Do not use `vault://...` as a real address; it is only an illustrative format. The manifest should indicate **where secrets are managed**, not contain the secrets themselves.

## 8. Local Home and Shared Home: What to Back Up, What to Regenerate?

In a cluster, each application node has its own local home and jointly accesses the shared home.

| Component | Examples | Handling |
| --- | --- | --- |
| Shared repository data | Git repositories when not using Mesh | Back up consistently alongside the database. |
| Shared configuration | `bitbucket.properties`, secured settings, encryption keys | Back up completely and encrypt. |
| Shared plugin data | Installed plugin data | Back up; record version/plugin inventory. |
| Local logs | Per-node application logs | Separate retention/audit; retain per investigation requirements. |
| Local cache | SCM cache, application cache | Usually regenerable; not treated as source data. |
| Temporary files | `tmp`, transient work files | Usually does not require recovery; verify before excluding. |
| Node-specific config | JVM options, service settings, local certificates | Back up or manage via configuration management. |

**Do not apply a generic exclude list across all versions.** A directory named `cache` might be regenerable, yet a plugin may store persistent data in a custom location. Check plugin documentation and the home directory layout of the running version before excluding anything.

## 9. If Using Bitbucket Mesh

When Bitbucket Mesh manages repositories, repository data is stored on Mesh nodes. Atlassian requires backing up the **home directory of each Mesh node**, which contains repository data and Mesh logs.

### Mesh Inventory

| Asset | Must Record |
| --- | --- |
| Mesh node identity | Node name/ID, address, version, and status. |
| Mesh home | Repository data and Mesh logs. |
| Node configuration | Service, storage, and network configuration. |
| Replication state | Metadata needed to check replica health using supported tools. |
| Credentials/certificates | Secret references and certificates required for communication. |
| Bitbucket-side configuration | Mesh connection/configuration inside the instance. |

### Backup Requirements

- Identify all Mesh nodes storing repositories.
- Back up the home directory of each node following supported procedures.
- Synchronize the Mesh backup point in time with shared home and the database.
- Verify capacity, checksum/integrity, and repository replica state.
- Practice Mesh node recovery drills and test clone/fetch/push.
- Do not back up only one Mesh node and assume all repositories are protected.

Atlassian DIY Backup describes that when Mesh is used to store repositories, backup scripts must run on **each Mesh node** during the data backup phase.

## 10. Search Indexes and Regenerable Data

Bitbucket Data Center can use remote OpenSearch for search. Search indexes reside in OpenSearch's data directory.

According to Atlassian documentation, these indexes **do not have to be included in backups** because they can be rebuilt from data in the home directory and database.

| Asset | Role | Backup Decision |
| --- | --- | --- |
| Repository data | Source of truth for Git | Mandatory. |
| Database | Source of truth for collaboration metadata | Mandatory. |
| Mesh homes | Source of truth for Git data when using Mesh | Mandatory if using Mesh. |
| OpenSearch indexes | Derived data for search | Rebuildable; back up separately if special RTO requires it. |
| Cache | Performance acceleration | Usually regenerable. |
| Logs | Investigation and auditing | Retain per separate retention/security policy. |

Do not back up the index, but ensure you have:

- OpenSearch connection configuration.
- Credentials/certificates for Bitbucket to connect.
- Search cluster version and configuration.
- Capacity and an index rebuild plan.
- Monitoring to know when indexing is complete and search results are full.

**Being rebuildable does not mean instant recovery.** While indexes are being rebuilt, users may see incomplete search results or slow responses. Atlassian also describes snapshotting search at a lower frequency to shorten rebuild times for large systems. Include rebuild time in RTO if search is a critical function.

When the search server is offline or indexes are outdated, **core Bitbucket can still continue operating**; the affected functionality is search. Results may remain incomplete until the index rebuild finishes.

## 11. External Systems That Also Need Protection

Bitbucket is not a standalone application. Several critical configurations and source data reside outside `BITBUCKET_HOME` and the database.

| System | Example Dependencies | Protection Plan |
| --- | --- | --- |
| Database service | PostgreSQL, SQL Server, Oracle | Backup/PITR, credentials, and endpoint config. |
| Identity provider | LDAP/AD, SAML IdP | Directory/IdP backup per owner; save connection metadata and certificates. |
| Network edge | Load balancer, reverse proxy, DNS, firewall | Configuration-as-code and configuration backups. |
| Certificates | TLS, SSH host keys, truststores | Controlled private key backup; expiry tracking. |
| Secret manager | Credentials, API tokens, signing secrets | Separate replication/backup and recovery procedure. |
| Email | SMTP server, relay | Save configuration, credential references, and DNS. |
| Jira/Confluence | Issue/project links, application links | Back up per the product owning the data. |
| CI/CD | Bamboo, Jenkins, runners, build agents | Back up config, credential references, jobs, and plugin versions. |
| Monitoring/logging | Metrics, alerts, log collectors | Back up dashboards, alert rules, and routing config. |

Some Marketplace apps write data to separate locations outside Bitbucket's core sources. Inventory each plugin, ask the vendor where persistent data is stored and how to back it up/restore it separately; do not assume shared home and database snapshots cover all plugin-created data.

If Bitbucket is restored while LDAP/IdP, DNS, or the database endpoint is not yet operational, users still may not be able to log in or use the system. Therefore, the recovery plan must include a **dependency map** and an owner for each system.

## 12. Why Must the Filesystem and Database Be Consistent?

Bitbucket continuously writes to both the database and the filesystem. An action like merging a PR can update both sources within the same workflow.

### Example of Out-of-Sync Snapshots

```text
10:00:00  Database backup starts
10:00:30  Developer merges PR #42
10:01:00  Database snapshot completes
10:02:00  Filesystem snapshot completes

Database backup:
  PR #42 = MERGED

Filesystem backup:
  Merge commit of PR #42 has not yet been written to the target ref
```

Upon restore, metadata and repositories may be mismatched. The integrity checker can detect certain types of mismatches between the database and home directory, but **it cannot recreate information that does not exist in the backup**.

### Principles

- Take database and filesystem snapshots at the exact same point in time, or as close together as possible.
- If the database supports point-in-time recovery (PITR), restore the database to the exact timestamp of the filesystem snapshot.
- If using DIY Backup, execute the lock/drain/latch steps to ensure Bitbucket stops modifying data during the final snapshot window.
- If using Mesh, include the home of every Mesh node in the same consistency plan.
- Record the snapshot ID/time for each source in the manifest.

Do not run a continuous `rsync` against actively written repositories and call it a consistent backup. Atlassian warns that copying the filesystem while repositories are changing can cause corruption; replication requires snapshot/replication technology that guarantees atomicity and data integrity.

## 13. Choosing a Backup Strategy

Atlassian describes two primary strategies for Bitbucket Data Center: **Zero Downtime Backup** and **DIY Backup**.

| Criterion | Zero Downtime Backup | DIY Backup |
| --- | --- | --- |
| Downtime during backup | No application lock needed if technical prerequisites are met. | Locks Bitbucket briefly to take a consistent snapshot. |
| Filesystem | Requires atomic block-level snapshots. | Uses snapshots or suitable filesystem/database tools. |
| Database | Snapshot/PITR at the same point in time as the home snapshot. | Dump/snapshot after the application has drained/latched. |
| Automation level | Requires vendor-specific snapshot and restore orchestration scripts. | Requires customizing scripts for database, filesystem, and topology. |
| Best suited for | Systems with supported snapshots/PITR requiring frequent backups. | Systems that can tolerate short maintenance locks. |

### 13.1. Zero Downtime Backup

Key prerequisites:

1. Shared home resides on a volume capable of **atomic block-level snapshots**, such as EBS, LVM, NetApp, XFS, or ZFS per platform documentation and support.
2. The database can take snapshots or perform PITR to the exact same point in time as the filesystem snapshot.
3. Orchestration and recovery procedures have been tested.
4. If using Mesh, each Mesh home must also be handled under a consistent snapshot strategy.

Zero Downtime Backup does not mean you can arbitrarily copy a running directory. The key point is that filesystem and database snapshots are aligned in time and consistency.

### 13.2. DIY Backup

Atlassian's sample workflow may:

1. Prepare in advance with an incremental/differential copy while Bitbucket is still running.
2. Lock the instance into maintenance mode.
3. Drain and latch database/filesystem connections.
4. Create the final backup of the database and filesystem.
5. If using Mesh, run backups on each Mesh node.
6. Notify backup completion and unlock Bitbucket.
7. Archive backups and store them in a secure location.

Atlassian provides sample scripts, which must be adapted for your specific database, storage, and operating system. Do not treat examples as drop-in scripts for every environment; verify credentials, permissions, paths, logging, and unlock mechanisms before running.

### 13.3. Full-Instance Offline Snapshots

If no suitable snapshot/lock strategy exists, an organization can schedule a maintenance window, stop all application nodes, and snapshot home/database following supported procedures. In a cluster, do not stop only one node and copy shared data while other nodes continue writing.

## 14. Backup Schedule, Retention, and RPO/RTO

Atlassian recommends in the Data recovery and backups documentation:

- Back up **at least daily**.
- Retain backups for **at least one month**.
- Store backups in an **offsite location**.
- Regularly restore into staging to verify the backup strategy.

This is a baseline; critical systems may require shorter intervals.

### Sample Schedule Matrix

| Asset | Illustrative Frequency | Retention | Verification |
| --- | --- | --- | --- |
| Shared home / Git data | Daily or per RPO | Per policy, at least approved baseline | Snapshot status, Git integrity. |
| Database | Same point in time as filesystem snapshot; optionally add logs/PITR | Per RPO/RTO and audit | Restore DB and compare state. |
| Mesh node homes | Same schedule as home/database | Per Git storage policy | Check each node and repository replicas. |
| Encryption keys/config | On change and alongside periodic backups | Per key recovery policy | Test decryption in a test environment. |
| External config | On change + periodic snapshot | Per version/control policy | Rebuild configuration from source of truth. |
| Search config | On change | Per environment | Reconnect and rebuild index. |
| Logs | Per retention/audit | Per compliance | Verify log collector and access permissions. |

### RPO and RTO

- **RPO (Recovery Point Objective):** the maximum amount of acceptable data loss. For example, a 15-minute RPO requires backup/replication and database recovery to meet that threshold.
- **RTO (Recovery Time Objective):** the maximum time to bring Bitbucket back into operation. For example, a 4-hour RTO must include the database, filesystem, Mesh, secrets, DNS, login, and testing.
- **RCO (Recovery Cost Objective):** the cost the organization accepts for a DR solution if used in a business continuity plan.

Set RPO/RTO separately for Git, database, Mesh, configuration, and external identity. If the database is backed up every 5 minutes but the filesystem only daily, the overall instance still does not achieve a 5-minute RPO.

## 15. Designing Dependency-Aware Backup Workflows

### Before Backup

- Record Bitbucket version/build and topology.
- Confirm the status of application nodes, database, shared home, Mesh, and search.
- Check backup target capacity and snapshot quotas.
- Determine the backup timestamp and maintenance window, if any.
- Confirm permissions of the backup service account.
- Verify key material and secret references are within backup scope.
- Record the backup ID and UTC timestamp.
- Notify CI/release owners if Bitbucket needs to be locked.

### During Backup

- Execute the approved Zero Downtime or DIY workflow properly.
- Record snapshot IDs of the database and filesystem.
- Confirm the database and filesystem were snapshotted at a consistent point in time.
- If using Mesh, verify each Mesh node completes backup.
- Log errors, retries, and any incomplete components.
- Do not unlock or mark complete until backup status is confirmed.

### After Backup

- Verify the archive/snapshot exists and has a reasonable size.
- Record checksums/manifest and push a copy offsite.
- Encrypt data and verify ACLs.
- Check job logs, snapshot IDs, and retention policy.
- Raise an alert if any mandatory source is missing.
- Schedule a copy for periodic restore testing.

## 16. Recovery Sequence During an Incident

Restoring Bitbucket must restore the **exact version and exact data state**. Do not start the application before home/database/configuration are ready.

### Reference Sequence

```mermaid
flowchart TD
    A["Declare incident / select restore point"] --> B["Stop Bitbucket on all application nodes"]
    B --> C["Stop remote search if required by runbook"]
    C --> D["Restore shared home / Git data"]
    D --> E["Restore database at the same point in time"]
    E --> F{"Is Mesh used?"}
    F -->|"Yes"| G["Restore home of each Mesh node"]
    F -->|"No"| H["Continue"]
    G --> H
    H --> I["Restore config, encryption keys, and certificates"]
    I --> J["Verify ownership, permissions, and dependencies"]
    J --> K["Start Bitbucket per runbook"]
    K --> L["Run integrity check if needed"]
    L --> M["Rebuild search index if needed"]
    M --> N["Smoke test Git, PR, permissions, integrations"]
    N --> O["Reopen traffic and monitor"]
```

### Detailed Steps

1. Identify the approved restore point and verify the manifest for both database/filesystem.
2. Prevent users and CI from continuing to write to the failing instance.
3. Stop all Bitbucket application nodes per version instructions.
4. Stop the search service if required by the restore procedure.
5. Prepare the restore target per tool instructions; do not overwrite a home/database containing data that must be kept.
6. Restore the shared home/filesystem snapshot.
7. Restore the database snapshot or PITR to the **same point in time**.
8. If using Mesh, restore the home directory of each Mesh node per procedure.
9. Restore `bitbucket.properties`, encryption keys, secured configuration, certificates, and external configurations.
10. Verify owner/group, file permissions, mount points, database connection, and version compatibility.
11. Start Bitbucket following the official sequence.
12. Run the integrity checker if there is a possibility the database and home are inconsistent.
13. Rebuild the search index if needed.
14. Test Git operations, PRs, comments, permissions, SSH/HTTP, webhooks, and CI integrations.
15. Reopen production traffic only after smoke tests and owner sign-off pass.

**Do not restore directly over a home directory/database containing data that needs to be preserved.** Create a restore target properly, verify before overwriting, and obtain data owner approval.

## 17. Integrity Checker: What It Can and Cannot Do

Bitbucket Data Center has an integrity checker to detect and resolve certain discrepancies between the **database** and the **home directory**, such as a PR marked Merged whose merge commit is absent on the target ref in the snapshot.

According to Atlassian documentation, it can be enabled via a property in shared `bitbucket.properties`:

```properties
# Example for restore per Atlassian instructions only.
disaster.recovery=true
```

After the restore and integrity check finish, turn it back off:

```properties
disaster.recovery=false
```

Follow the instructions for your exact version and runbook; do not toggle arbitrarily on a live production instance receiving changes.

### What the Checker Can Help With

- Detecting certain mismatches between PR state in the database and repository state in the home directory.
- Adjusting certain PR merge/reopen cases to restore consistency.
- Assisting recovery of repository/PR metadata after out-of-sync snapshots.

### What the Checker Cannot Do

- Recover information that does not exist in the database or home snapshot.
- Recreate commits/PRs/comments created after the restore point.
- Replace database and filesystem backups.
- Detect all internal Git object errors or automatically repair every form of repository corruption.
- Replace `git fsck` when internal repository corruption is suspected.

If repository corruption is not caused by a mismatch between database and home, inspect the specific Git repository, save logs, and follow repository recovery guidance or contact Atlassian Support.

## 18. Security and Access Governance for Backups

Bitbucket backups can contain all source code, PR history, user information, and secret encryption material. Backups must be treated as **assets with sensitivity equal to or higher than the production system**.

### Mandatory Controls

- Encrypt in transit and at rest.
- Separate permissions among backup operators, restore operators, and archive readers.
- Restrict filesystem/database service account permissions according to least privilege.
- Use MFA and auditing for backup storage.
- Store copies offsite or in an account/project isolated from production.
- Apply immutable retention if supported by the platform.
- Do not place encryption keys and backup data in the same uncontrolled access zone.
- Do not write tokens/passwords/private keys into logs or manifests.
- Monitor backup access, downloads, restores, and deletions.
- Rotate credentials per policy, while maintaining a recovery process for older secrets needed for restores.

### Risks of Improper Protection

| Mistake | Consequence |
| --- | --- |
| Public backup bucket or overly broad ACL | Leakage of source code and internal data. |
| Encrypted backup with lost encryption keys | Unable to decrypt secured secrets. |
| Keys stored alongside archives with identical permissions | A single account compromise exposes both data and keys. |
| Shared admin restore account | Difficult to audit and increases blast radius. |
| Manifest contains tokens/passwords | Credential exposure via logs or reports. |
| No immutable/offsite copy | An attacker or accidental action can delete both production and backups. |

## 19. Manifest Describing Exactly What Was Protected

Each backup should have a manifest helping on-call engineers know which snapshots belong to the same restore point.

### Example JSON Manifest

```json
{
  "backup_id": "bbdc-prod-20261215T010000Z",
  "bitbucket": {
    "version": "11.0.x",
    "topology": "cluster",
    "application_nodes": 3,
    "mesh_enabled": true
  },
  "restore_point": {
    "timestamp_utc": "2026-12-15T01:00:00Z",
    "database_snapshot_id": "db-snapshot-reference",
    "shared_home_snapshot_id": "shared-home-snapshot-reference",
    "mesh_nodes": [
      "mesh-01-snapshot-reference",
      "mesh-02-snapshot-reference",
      "mesh-03-snapshot-reference"
    ]
  },
  "configuration": {
    "bitbucket_properties": "backed-up",
    "encryption_keys": "backed-up-restricted",
    "secured_configuration": "backed-up-restricted",
    "secrets_config": "backed-up-restricted",
    "external_config_bundle": "config-revision-abc123"
  },
  "validation": {
    "snapshot_consistency": "verified",
    "integrity_check": "not_run",
    "restore_test": "scheduled"
  }
}
```

This is an illustrative schema designed by an organization, not a standard Bitbucket format. Do not record fake IDs or `verified` without evidence. If a component fails to back up, explicitly record `missing`, `not_applicable`, or `failed` instead of marking the entire instance `complete`.

### Required Fields

- Backup ID and UTC restore point.
- Bitbucket version/build, topology, and node inventory.
- Database snapshot ID/time.
- Shared home snapshot ID/time.
- List of Mesh node snapshot IDs if used.
- Configuration revision and key recovery reference.
- Checksum, encryption, storage location, and retention expiry.
- Backup job status, errors, and retries.
- Restore test date, outcome, and actual RPO/RTO.

## 20. Scenario: Git Exists, but PR Metadata Mismatches After Restore

**Hypothetical scenario:** After a storage incident, the team restores Git repositories from the 01:00 snapshot, while the database is restored from the 01:10 snapshot. A PR was merged between those two snapshots.

| Component | Restore Point | Status |
| --- | --- | --- |
| Git repository | 01:00 | Does not contain the merge commit of PR #42 yet. |
| Database | 01:10 | PR #42 is recorded as Merged. |
| Shared configuration | 01:00 | Contains complete `bitbucket.properties` and encryption keys. |
| Mesh homes | 01:00 | Synchronized with the Git snapshot. |

### Symptoms

- PR #42 displays as Merged.
- The target branch lacks the corresponding merge commit.
- Users are unsure whether to merge the PR again.
- CI status or review activity may not match Git history.

### How to Handle

1. Stop new writes if there is still risk of further state divergence.
2. Record snapshot IDs and timestamps of the database, shared home, and Mesh.
3. Cross-check PR #42, source/target refs, and commit SHA.
4. Check the integrity checker per the running version's instructions.
5. If the checker reports a mismatch, save logs and let the supported procedure handle it.
6. If missing data falls outside the restore point, determine whether a closer backup or transaction logs/PITR exist.
7. Do not manually create a new merge commit just to make the PR look consistent before verifying repository state.
8. After resolution, verify Git refs, PR status, comments, permissions, and build integrations.

**Lesson learned:** Both the database and filesystem can restore successfully from a technical standpoint while belonging to different points in time. Backup consistency matters more than merely seeing two backup files exist.

## 21. Common Mistakes and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Git repositories exist, but PRs/comments are missing. | Backed up only the filesystem without the database, or DB snapshot is too old. | Check DB snapshot ID/time and restore point. |
| PR shows Merged, but target branch lacks the commit. | Database and home snapshots are inconsistent. | Check snapshot timestamps, integrity checker, and Git refs. |
| Bitbucket cannot decrypt secured secrets after restore. | Missing encryption keys or secured config. | Check `shared/keys`, `shared/secured`, `secrets-config.yaml`. |
| Cluster node starts but cannot read shared data. | Shared home not mounted or mounted with wrong path/permissions. | Check mounts on each node and UID/GID. |
| Mesh repositories missing after DR. | Did not back up/restore homes of all Mesh nodes. | Cross-check Mesh node inventory and snapshot IDs. |
| Search returns no results after restore. | Index not rebuilt yet or OpenSearch config is wrong. | Check remote search connectivity and indexing logs. |
| Restore test accidentally writes to production database. | Environments and endpoints not isolated. | Halt operations, trigger incident response, and verify DB target before retrying. |
| Git repository corruption while integrity checker reports clean. | Checker does not inspect every internal Git object error. | Run `git fsck --full` on the affected repository. |
| Backup succeeds, but restore fails. | Did not test permissions, keys, version, DB compatibility, or ownership. | Perform restore drills and document all dependencies. |
| Database and filesystem snapshots drift by several minutes. | Backup lacks orchestration or PITR. | Adjust workflow to capture near the same point in time. |
| Search rebuild takes too long. | Large index, insufficient capacity, or low indexing throughput. | Measure rebuild duration, disk/CPU, and update RTO. |
| Cannot identify which backup to use for restore. | Missing manifests and snapshot IDs. | Add manifests, checksums, and UTC restore points. |

## 22. Hands-on Exercise

**Sandbox context:** Organization `acme-dev` operates a Bitbucket Data Center cluster consisting of three application nodes, an external PostgreSQL database, shared NFS, three Mesh nodes, and remote OpenSearch. This exercise uses simulated data only; do not run restores on production.

### Part A — Asset Classification

Classify the following components into **filesystem/shared home**, **database**, **Mesh home**, **configuration/external**, or **rebuildable**:

1. Git commits and branches.
2. PR comments and approval activity.
3. User/group permissions.
4. `shared/keys`.
5. `shared/secured`.
6. `shared/secrets-config.yaml`.
7. `bitbucket.properties`.
8. Mesh repository data.
9. OpenSearch indexes.
10. Local application cache.
11. TLS private key.
12. Database transaction logs.
13. SMTP configuration.
14. External LDAP directory.
15. Git repository integrity data.

### Part B — Consistency Check

Suppose:

- Shared home snapshot: `2026-12-15T01:00:00Z`.
- Database snapshot: `2026-12-15T01:07:00Z`.
- Mesh node 1: `01:00:00Z`.
- Mesh node 2: `01:00:00Z`.
- Mesh node 3: `01:00:00Z`.

Answer:

1. Is this restore point proven consistent?
2. What could happen if a PR was merged during the 7-minute offset?
3. To what timestamp can the database perform PITR to match the filesystem snapshot?
4. Why should you not simply pick the newest database snapshot?
5. Which fields must the backup record to detect this issue?

### Part C — Choosing a Backup Strategy

An organization has a filesystem supporting atomic block-level snapshots and a database supporting PITR. They need hourly backups and want no maintenance downtime.

1. Is Zero Downtime Backup suitable?
2. What snapshot conditions must be met?
3. If one Mesh node does not support snapshots, how must that part be handled?
4. If atomic snapshots cannot be created, what alternative should be considered?
5. Why is running `rsync` against live repositories insufficient to guarantee consistency?

### Part D — Creating a Restore Plan

An incident causes loss of shared storage. Backups exist for the database and three Mesh nodes. Write the sequence to:

- Prevent application nodes from continuing to write.
- Restore shared home and configuration.
- Restore the database to the same point in time.
- Restore Mesh node homes.
- Recover encryption keys/secured config.
- Start up and run integrity checks if needed.
- Rebuild the search index.
- Test Git, PRs, permissions, secrets, webhooks, and CI integrations.

Specify who is responsible for database, storage, security keys, and application.

### Part E — Self-Check Questions

1. Does the database store Git commit objects?
2. How does shared home differ from local home?
3. When using Mesh, how many nodes' homes must be backed up?
4. What types of metadata reside in the database?
5. Which three paths does Atlassian require protecting to decrypt secrets?
6. Why must database and filesystem snapshots be from the same point in time?
7. What type of filesystem snapshot does Zero Downtime Backup require?
8. Why does DIY Backup lock/drain Bitbucket?
9. Is it mandatory to back up OpenSearch indexes?
10. Can the integrity checker repair Git object corruption?
11. If the database is restored to a newer point than the filesystem, what risk can occur?
12. Why is a backup having a checksum still not enough?
13. Why must TLS/SSH/configs outside the database and home be backed up?
14. During a restore test, why must endpoints and the database be isolated from production?
15. What are the conditions for marking a backup complete?

**Hints:** (1) no; (2) shared is mounted across cluster nodes, local is per-node; (3) all Mesh nodes storing repositories; (4) PR/comments/users/groups/permissions; (5) `shared/keys`, `shared/secured`, `shared/secrets-config.yaml`; (6) to keep PR/Git state consistent; (7) atomic block-level; (8) stop changes and drain/latch connections; (9) usually rebuildable; (10) no; (11) PR status may not match refs; (12) checksums only verify bytes are unchanged, not completeness or consistency; (13) they are external dependencies; (14) avoid accidental writes or impacting production data; (15) all required sources have manifests, consistency, integrity, and scoped restore tests.

## 23. Checklist Before Confirming Data Is Protected

- [ ] Identified single-node vs. cluster topology and `BITBUCKET_HOME` location.
- [ ] Distinguished installation directory, local home, and shared home.
- [ ] Git repository data backed up from the correct storage location.
- [ ] Database backed up using a supported tool.
- [ ] Database snapshot and filesystem snapshot have a consistent restore point.
- [ ] If using Mesh, home directories of every Mesh node backed up.
- [ ] `shared/keys` backed up with a key recovery procedure.
- [ ] `shared/secured` and `shared/secrets-config.yaml` protected.
- [ ] `shared/bitbucket.properties` and related configuration saved.
- [ ] `server.xml`, SSH/TLS keys, JVM/service config inventoried by version.
- [ ] LDAP/AD, SAML, SMTP, database, proxy, load balancer, and DNS have dedicated owners/backups.
- [ ] Search indexes properly classified as rebuildable data; OpenSearch configuration saved.
- [ ] Backups encrypted, stored offsite, and protected with appropriate ACLs.
- [ ] Manifest includes snapshot IDs, timestamps, version, checksums, and component status.
- [ ] Backup frequency, retention, and RPO/RTO approved.
- [ ] Restore drill conducted in staging/sandbox.
- [ ] Verified Git repository integrity and PR/database consistency.
- [ ] Integrity checker used for its intended purpose, not as a replacement for `git fsck`.
- [ ] Post-restore verification performed for secrets, Git operations, PRs, permissions, and integrations.
- [ ] Never mark complete if any mandatory source is missing or unverified.

## 24. Atlassian Reference Documentation

1. [Data recovery and backups — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html): core data sources, encryption keys/configuration, backup frequency, retention, and backup strategies.
2. [Bitbucket zero downtime backup — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-zero-downtime-backup-829920023.html): atomic block-level filesystem snapshots, database snapshot/PITR, and restore.
3. [Bitbucket DIY Backup](https://confluence.atlassian.com/bitbucketserver/bitbucket-diy-backup-776640056.html): lock/drain/latch, home/database backup, Mesh node backup, and sample scripts.
4. [Install Bitbucket Data Center — 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html): local home, shared home, external database, NFS, and cluster configuration.
5. [Running integrity checks in Bitbucket Data Center — 11.0](https://confluence.atlassian.com/bitbucketserver/running-integrity-checks-in-bitbucket-data-center-834210568.html): `disaster.recovery`, DB/home mismatches, and integrity checker limits.
6. [Disaster recovery guide — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html): replication, standby system, RPO/RTO, and site recovery.
7. [Configuration properties — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/configuration-properties-776640155.html): `bitbucket.properties` configuration and system properties.
8. [Set the home directory — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/set-the-home-directory-776640890.html): role of `BITBUCKET_HOME`, home contents, and directory protection.
9. [Supported platforms — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html): supported OS, Java, database, and component versions.

## Summary

To protect Bitbucket Data Center, clearly separate **Git repository data on the filesystem, metadata in the database, each Mesh node's home, and configuration/encryption keys**. Backups must preserve the relationship among data sources at the same restore point. In particular, protect `shared/keys`, `shared/secured`, and `shared/secrets-config.yaml`; do not treat OpenSearch indexes as primary source data; and do not use the integrity checker in place of Git integrity checks. A reliable strategy requires **consistent snapshots, encryption, offsite retention, manifests, RPO/RTO, and restore drills**. Only when repositories, PR metadata, secrets, and required dependencies can be restored can the entire instance be confirmed protected.