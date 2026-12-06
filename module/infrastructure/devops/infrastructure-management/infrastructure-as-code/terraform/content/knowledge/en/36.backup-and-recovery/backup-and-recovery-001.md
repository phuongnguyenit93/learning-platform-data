# Identifying Data to Back Up Outside Terraform Configuration Code

Terraform code describes the desired infrastructure, but it does not contain all the data created and used by the system. A repository can recreate a VM, network, database instance, or bucket, but it cannot on its own restore transaction records, user files, uploaded objects, encryption keys, runtime secrets, or state history if that data has not been backed up separately.

When planning backups for a Terraform-managed system, you must distinguish configuration code, Terraform state, application data, storage data, secrets, artifacts, and operational metadata. Each group has a different backup mechanism, consistency requirement, retention period, and recovery procedure.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson helps identify the data that must be protected outside Terraform configuration code, build a backup inventory, select backup approaches based on RPO/RTO, and design measurable restore tests.

## Objectives

After this lesson, learners can:

- Explain why a Terraform repository is not a complete backup of the system.
- Distinguish source code, state, application data, secrets, and artifacts.
- Identify the data that needs to be backed up for VMs, databases, object storage, and file systems.
- Explain the role and limitations of remote state versioning.
- Distinguish state backups from cloud data backups.
- Choose appropriate snapshots, database-native backups, point-in-time recovery, and object versioning.
- Define RPO, RTO, retention, and consistency requirements.
- Protect backups with encryption, access control, immutability, and independent copies.
- Establish a restore order based on dependencies among identity, network, storage, and applications.
- Test recoverability and record restore evidence.

## 1. Why Is Terraform Code Not a Backup?

Terraform code describes the resources that should exist. When running plan/apply, the provider uses the configuration, state, and platform APIs to create or update resources. Code typically contains machine types, networks, database engines, storage capacity, policies, and configuration parameters.

Code does not contain the runtime data of those resources. For example:

- Configuration that creates a database does not contain the rows of data written to the database by the application.
- Configuration that creates object storage does not contain the objects uploaded by users.
- Configuration that creates a VM does not contain files written to disk after the machine boots.
- Configuration that creates an encryption key does not replace a secure copy of the key material or a key recovery procedure.
- Provider configuration does not contain every runtime credential needed to access a cloud account.

If a database is deleted, re-running Terraform can create a new database instance, but it will not automatically bring back the old data. If a bucket is recreated, lost objects will not automatically reappear.

Therefore, Terraform code should be viewed as one part of infrastructure reproducibility. Backups must include valuable data that needs to survive incidents, even when resources are recreated from scratch.

## 2. Data Categories to Consider

A backup inventory should classify at least the following categories:

| Category | Examples | Common protection mechanisms |
| --- | --- | --- |
| Configuration code | Terraform modules, HCL, policies, pipeline definitions | Git remote, repository mirror, branch protection |
| Dependency metadata | Provider lock file, module versions, image IDs, package manifests | Version control, artifact registry, release metadata |
| Terraform state | Resource addresses, IDs, attributes, and state metadata | Remote backend versioning, state snapshots, encrypted backups |
| Application data | Database records, uploaded files, objects, queue data | Database backup/PITR, object versioning, storage backup |
| Persistent storage | VM data disks, file systems, persistent volumes | Snapshots, replication, file-level backups |
| Secrets and keys | Passwords, API tokens, certificates, encryption keys | Secret manager, key backup/recovery process, controlled escrow |
| Artifacts | Machine images, application packages, container images | Artifact registry replication, immutable version retention |
| Operational metadata | DNS records, identity mappings, configuration inventory, runbooks | Versioned exports, documentation repository, CMDB backup |
| Audit and recovery evidence | Backup job results, restore tests, access logs | Log archive, immutable audit storage |

Not every file needs the same policy. Determine data value, owner, legal requirements, retention period, and impact of loss before choosing a backup mechanism.

## 3. Source Code and Dependency Metadata

Terraform code usually resides in Git. To recreate infrastructure after a repository incident, protect:

- The primary repository and commit history.
- Release branches/tags and release metadata.
- Required internal modules or source packages.
- The provider dependency lock file.
- Pipeline definitions and policy source.
- Image IDs, artifact versions, and related manifests.

The `.terraform.lock.hcl` file records provider package selections and checksums so subsequent `init` runs use deterministic dependencies. This file should be kept under version control alongside the configuration. It does not contain Terraform state and does not replace copies of provider binaries or private module artifacts if the original registry becomes unavailable.

If using a private registry or internal module sources, ensure the registry has appropriate retention/replication. A repository that only stores references to module versions will not help recover if those artifacts have been deleted from the registry.

For images, packages, and container artifacts, pin versions or digests instead of relying on mutable tags. Backups must preserve the exact artifacts used in critical deployments.

## 4. Terraform State Is Data Requiring Separate Protection

Terraform state maps resource addresses in configuration to actual objects managed by providers. State contains the IDs and attributes Terraform needs to refresh, plan, and continue managing resources.

State can contain sensitive data. For example, providers may store passwords, connection strings, user data, or secret attributes depending on the resource and schema. Therefore:

- Protect state with encryption at rest and in transit.
- Restrict which users and workloads can read state.
- Use a backend that supports locking when multiple processes access it concurrently.
- Enable versioning or an appropriate state version storage mechanism.
- Monitor read, write, delete, and restore operations on state.
- Do not commit state to Git or send it via tickets/chat.

A remote backend with versioning helps restore a previous state version if the current state is overwritten incorrectly or corrupted. This capability protects Terraform metadata; it does not restore database records, objects, or files on the cloud.

## 5. State Backups Differ from Cloud Resource Backups

These two types of backups solve different failures:

| Backup | Protects | Does not automatically protect |
| --- | --- | --- |
| Terraform state backup | Resource address relationships, IDs, and Terraform metadata | Database contents, objects, files on disk |
| Database backup | Database data and structure according to DB mechanisms | Terraform resource mappings |
| Disk snapshot | Block data at the time of the snapshot | Terraform state and secrets outside the disk |
| Object versioning | Object versions stored in the bucket | Database transactions or Terraform state |
| Git repository backup | Configuration code history | Runtime data and revoked credentials |

If state is lost while cloud resources still exist, restore state or import existing resources through a controlled procedure. Do not immediately run apply with an empty state because Terraform may propose creating duplicates or replacing active resources.

If cloud data is lost while state remains intact, Terraform may still show the resource as existing based on the latest metadata; state cannot recreate lost data contents. Data must be restored using backups from the corresponding storage service.

## 6. Remote State Versioning and State Snapshots

Remote backends may support versioning, object history, snapshots, or mechanisms for storing previous state versions. Exact configuration depends on the backend:

- Object storage can enable versioning and lifecycle policies.
- HCP Terraform/Terraform Enterprise manages state versions within workspaces.
- Other backends may provide snapshots, history, or dedicated backup features.

When designing, verify:

- Can you list state versions and their creation timestamps?
- Who is allowed to restore an older version?
- Does restoring create a new version or overwrite directly?
- Is locking applied during the operation?
- Can versions be recovered if the backend object is accidentally deleted?
- Does retention keep enough versions as required?
- Are backups stored in the same account/region as the primary backend?

Do not assume every backend has the same versioning capabilities. Check the documentation and actual configuration of the backend in use.

## 7. Exporting State to Create a Protective Copy

The Terraform CLI has a command to read the current state:

```bash
terraform state pull
```

This command outputs state content to stdout. Output can be redirected to protected storage following organizational procedures, but the resulting file must be treated as sensitive data.

Before saving a manual copy:

- Confirm the correct workspace/backend.
- Confirm no competing state operations are running.
- Store in an encrypted, access-restricted, and audited location.
- Name it with the workspace, backend identity, and timestamp.
- Do not write state into repository directories or public artifacts.
- Verify the copy is readable without printing secrets to logs.

Manual state export does not replace automatic backend versioning. If manual procedures are used, ensure frequency, consistency, access permissions, and restore capability are tested.

## 8. State Recovery Requires Caution

Restoring state can cause Terraform to believe a resource address is bound to a specific remote object. If the wrong state version is chosen, a plan may propose creating, deleting, or replacing unwanted resources.

Safe procedure:

1. Stop pipelines that can write to the affected state.
2. Identify the exact backend, workspace, and state identity.
3. Save a read-only copy of the current state for investigation.
4. Inspect state history and identify the last known good version.
5. Verify remote resources still exist and there are no unrecorded out-of-band changes.
6. Perform the restore using an approved backend mechanism.
7. Run plan to check discrepancies; do not apply before reviewing.
8. If resource mappings are still missing or incorrect, evaluate import/state repair under a separate procedure.

The `terraform state push` command can write state to the backend and carries high risk if used with the wrong file or wrong workspace. Only use it when you understand serial/lineage, have verified the correct backend, and have a recovery plan; prefer the backend's version restore mechanism if appropriate. Do not edit state JSON manually as a routine fix.

## 9. Database Data

Databases typically hold high-value data and require a backup policy independent of Terraform.

Components to consider:

- Database records and transaction logs.
- Schemas, stored procedures, extensions, and migration history.
- User/role/permission metadata.
- Encryption keys or key references.
- Replication topology and recovery configuration.
- Backup catalog and restore metadata.

Common options:

- Scheduled full backups.
- Incremental or differential backups.
- Transaction log/WAL/binlog backups.
- Point-in-time recovery (PITR).
- Read replicas or cross-region replicas combined with backups.

Replicas do not replace backups. Accidental deletions or corrupted data can be replicated to replicas. Backups with retention and the ability to recover to a point before the incident are what handle those cases.

## 10. Application-Consistent and Crash-Consistent Backups

Block-storage snapshots may reflect only a point-in-time state of a disk. If an application is actively writing data, a crash-consistent snapshot can resemble a sudden power loss on the machine.

An application-consistent backup coordinates with the application/database to flush data, complete, or pause writes in a supported way before creating the copy.

Examples:

- Database-native backups using the database engine's backup mechanism.
- PITR based on full backups combined with transaction logs.
- File system backups that may require freezing/quiescing the file system.
- Multi-volume databases that may require synchronized snapshots or cross-volume consistency procedures.

Do not assume a single-disk snapshot is a consistent database backup by default. Confirm consistency requirements with the application owner and test restores.

## 11. Persistent Disks and File Systems

A VM can contain multiple types of data:

- Boot volumes containing the OS and machine configuration.
- Data volumes containing application files or databases.
- Shared file systems containing shared data.
- Persistent volumes attached to containers or clusters.
- Temporary disks/caches that can be recreated and do not need backup.

Classify each volume by data loss tolerance:

| Data type | Policy commonly considered |
| --- | --- |
| OS boot disk from immutable image | Can be recreated from image; back up as needed for forensics/config |
| Database data disk | Consistent snapshot or database-native backup/PITR |
| User uploads | File-level backup, object storage versioning, or replication |
| Shared file system | Periodic snapshots and cross-region copies |
| Cache/temp disk | Usually recreatable, no backup needed once verified |

Do not rely solely on volume names like "data" or "cache". Ask the application owner what data actually resides on the volume and the consequences of losing it.

## 12. Object Storage and Unstructured Data

Buckets or object storage often hold user files, logs, exports, artifacts, or data copies.

Protection mechanisms may include:

- Object versioning to retain older versions when objects are overwritten or deleted.
- Replication to another bucket/account/region.
- Object lock or retention mode to prevent deletion for a specified period.
- Lifecycle policies to transition storage classes or expire versions on schedule.
- Inventory and checksums to detect missing/corrupted objects.

Versioning within the same bucket helps recover from certain deletions/overwrites, but it does not protect against every scenario such as full account deletion, loss of access, misconfigured lifecycle rules, or regional outages. Independent copies are needed if recovery requirements demand them.

When enabling object lock/immutability, verify retention mode, legal hold, and deletion permissions. Misconfiguration can make data impossible to delete for a long time or generate unexpected storage costs.

## 13. Persistent Volumes in Container Environments

In container platforms, images and manifests can usually be recreated from registries/Git, but data inside persistent volumes requires separate backups.

Identify:

- Persistent volume claims and volume classes.
- Underlying storage backend.
- Snapshot capability and snapshot classes.
- Namespaces/workloads depending on the volume.
- Database or file system consistency hooks.
- Mapping from volume snapshots to the restore procedure.

Backing up a PersistentVolume does not automatically guarantee application consistency. For containerized databases, coordinate database-native backups or quiesce before snapshotting.

When restoring, you may need to create a new volume from the snapshot, create a new PVC, update workloads, or migrate data. Do not delete the old volume until the data has been verified and approved by the owner.

## 14. Secrets, Certificates, and Encryption Keys

Terraform variables and state may contain secrets, but secret backups should be managed through dedicated systems.

Data to inventory:

- Database credentials and application passwords.
- API tokens and service account credentials.
- TLS certificates and private keys.
- SSH host/user keys if still required by policy.
- KMS key references, key policies, and recovery metadata.
- Secret manager versions and replication settings.
- Identity federation/OIDC trust configurations.

Do not store plaintext secrets in Git or unencrypted backup archives. Prefer a secret manager with versioning, auditing, access control, and appropriate replication.

For encryption keys, encrypted data backups are useless without the key or decryption permissions. A recovery plan must include key accessibility, key policies, identities, and break-glass procedures. Do not export or copy key material if the key management service forbids it; follow supported backup/recovery mechanisms.

## 15. Machine Images and Application Artifacts

A system may depend on specific images or artifacts:

- Golden machine images.
- Container images.
- Internal packages.
- Helm charts or deployment bundles.
- Binary releases and application packages.
- SBOMs, signatures, and provenance.

Registries may purge old artifacts based on retention policies. Ensure running versions or versions still needed for rollback are retained in a resilient registry.

Associated metadata should also be saved:

- Immutable digest or image ID.
- Build pipeline/run ID.
- Source commit.
- Version and release timestamp.
- Signature/provenance.
- Security scan results.

Mutable tags such as `latest` are insufficient to identify the exact artifact needed for recovery.

## 16. Metadata and Operational Documentation

Some data is not application payload but is required to recover the system:

- Critical DNS zones and records.
- IP allocations, CIDRs, and network mappings.
- IAM role/policy mappings.
- Workspace/backend identities.
- Secret references and owners.
- Database endpoints and replication topology.
- Backup policies, retention, and encryption configurations.
- Runbooks, contacts, and escalation paths.

Part of this metadata is managed in Terraform code, while part lives in the cloud control plane or a CMDB. Identify what can be recreated from Git and what needs separate export/backup.

Runbooks must contain enough detail for on-call responders to know the recovery order, where to obtain backups, who approves, and how to verify success. Documentation should not contain credentials or secrets directly.

## 17. RPO and RTO Drive Backup Strategy

Two metrics must be defined before choosing backup frequency and methods:

- **RPO (Recovery Point Objective):** the maximum amount of data loss acceptable, usually expressed in time.
- **RTO (Recovery Time Objective):** the target duration to restore a service to its required operational level.

Examples:

| Workload | Illustrative RPO | Illustrative RTO | Potentially suitable approach |
| --- | --- | --- | --- |
| Transactional database | 5 minutes | 1 hour | PITR, transaction log backups, restore rehearsals |
| Internal file share | 24 hours | 8 hours | Daily snapshots and independent copy |
| Artifact registry | 24 hours | 4 hours | Replication and immutable version retention |
| Terraform state | Per significant state change | 1 hour | Backend versioning, locking, and restore runbook |
| Recreatable cache | May not be required | 2 hours | Recreate from source data/config |

These numbers are illustrative only. Business owners must define acceptable levels based on outage impact, cost, and compliance requirements.

Backup frequency must satisfy RPO. Restore procedures, data volume, network bandwidth, and dependencies must be measured to confirm RTO is achievable.

## 18. Retention and Backup Schedules

Retention defines how long copies are kept. A policy may combine:

- Frequent short-term backups to recover from recent operational errors.
- Daily/weekly backups to handle prolonged incidents.
- Monthly or release-milestone backups to meet audit requirements.
- Long-term retention per legal or contractual mandates.

Illustrative schedule example:

| Type | Frequency | Illustrative retention |
| --- | --- | --- |
| Database log/PITR | Continuous or engine-dependent | 7–35 days |
| Database full backup | Daily | 30 days |
| File system snapshot | Daily | 30–90 days |
| State version | Per backend write | Per backend policy |
| Release artifact | Per release | Retain supported versions |

Retention must account for cost, number of copies, legal holds, and investigative needs. Lifecycle policies must be reviewed so they do not delete the only backup still needed to meet requirements.

## 19. Immutability and Independent Copies

Backups can be deleted or encrypted by the same identity that caused an incident in the primary system. Therefore, critical backups should have an independent protection boundary.

Measures:

- Immutable/WORM retention.
- Backup account or project separated from production.
- Cross-region or cross-account copies.
- Delete permissions separated from backup creation permissions.
- MFA or approval for deletion/retention override operations.
- Audit logs that cannot be modified by backup workloads.

The 3-2-1 model is a reference principle: keep multiple copies, use more than one storage medium/tier, and keep at least one copy in a separate location. In the cloud, adapt this to actual architecture and failure isolation; two buckets in the same account are not necessarily two independent failure domains.

## 20. Backup Encryption and Access Control

Backups often contain sensitive data such as database records, state, certificates, or user files. Protect them both in transit and at rest.

Checklist:

- Encrypt in transit using TLS or service-supported mechanisms.
- Encrypt at rest with appropriate keys.
- Manage key policies and decrypt permissions separately.
- Restrict who can list, read, restore, copy, and delete backups.
- Separate backup operational permissions from backup deletion permissions.
- Monitor access logs and restore events.
- Do not place backup files in public logs or artifacts.
- Verify copies can still be decrypted in the recovery environment.

An encrypted backup whose key has been deleted or lost decryption access may be unrecoverable. Testing must verify both the data and encryption key accessibility.

## 21. Backup Consistency and Snapshot Ordering

When multiple components depend on each other, backups taken at different times may not form a consistent dataset.

For an example application consisting of:

- A database storing transactions.
- Object storage holding attachments.
- A queue storing unprocessed jobs.
- A VM containing application configuration.

If the database is backed up at T1 while object storage only has a copy from T0, the restored system may contain records pointing to nonexistent objects or unreferenced objects.

To reduce risk:

- Define the application's consistency boundary.
- Use application-level checkpoints or quiesce where available.
- Record timestamps/versions of related backups.
- Use transaction IDs or manifests for reconciliation.
- Test restoring the group of components together rather than only restoring individual services in isolation.

Not every workload requires system-wide synchronized snapshots. However, if data has referential relationships, clearly define how consistency is ensured.

## 22. Backup Inventory and Ownership

Each dataset requiring backup should have an inventory record:

| Field | Content |
| --- | --- |
| Data set | Name of the database, bucket, volume, state, or artifact |
| Owner | Team responsible for the data |
| Source | Account/project, region, workspace, or backend |
| Classification | Public, internal, confidential, or restricted |
| Backup method | Snapshot, PITR, versioning, export, or replication |
| Frequency | Backup creation frequency |
| RPO/RTO | Recovery objectives |
| Retention | Retention duration |
| Encryption | Key/identity required for decryption |
| Restore procedure | Runbook and dependency order |
| Last restore test | Timestamp and result of the latest test |

Do not rely on a single blanket backup schedule for every resource. Transactional databases, caches, and Terraform state have different characteristics and require dedicated owners.

## 23. Distinguishing Backup, Replication, and High Availability

These concepts are frequently confused:

- **Backup:** a copy usable for recovering to a previous point in time or version.
- **Replication:** copying data to another system, usually to increase availability or reduce latency.
- **High availability:** an architecture that minimizes downtime when a component fails.

Replication can replicate accidental deletions or corrupted data. High availability can keep serving traffic but does not protect against logical destruction. Backups with retention and point-in-time recovery allow returning to a pre-incident state.

A critical system typically needs all three: HA to maintain service, replication to reduce failover time, and backups to recover historical data.

## 24. Terraform Can Manage Backup Resources, Not Replace Backup Services

Terraform can create:

- Backup vaults or backup plans.
- Snapshot schedules.
- Database backup retention configurations.
- Object versioning and lifecycle policies.
- Cross-region replication.
- IAM roles for backup services.
- KMS key policies and notifications.

However, having Terraform manage backup configuration does not prove backup jobs ran successfully or that copies can be restored.

You must monitor:

- Backup job status.
- Backup age and RPO compliance.
- Snapshot/object retention.
- Replication lag.
- Restore point availability.
- Restore test results.
- Key access and restore permissions.

Terraform manages the desired configuration of backup services; monitoring and recovery tests confirm the data is actually protected.

## 25. Restoring in Dependency Order

When recovering a complete system, foundational components must be restored before applications can use the data.

A reference order:

1. Restore administrative access, identity, and encryption keys.
2. Restore networking, DNS, routing, and private endpoints.
3. Restore required storage backends or volumes.
4. Restore databases and object/file data.
5. Restore compute, container platforms, or machine images.
6. Restore secret references and application configurations.
7. Run required migrations or reconciliation.
8. Verify the application, data, and dependent integrations.
9. Shift traffic and monitor post-recovery.

The exact order depends on architecture. For example, a database may need networking and KMS keys first; a workload may need identity before reading secrets; DNS should only switch traffic after the new endpoint is ready.

## 26. Recovering Terraform State When Resources Still Exist

A common scenario is deleted state or a backend outage while cloud resources are still running.

Procedure:

1. Stop apply pipelines for the affected workspace.
2. Identify the exact backend and workspace.
3. Locate the last known good state version in backend history/backups.
4. Verify resource IDs and that remote resources still exist.
5. Restore state following the backend procedure.
6. Run plan to check whether Terraform recognizes the resources accurately.
7. If mappings are missing, evaluate `import` blocks or import commands per resource.
8. Review the plan carefully before applying any changes.

Do not create a new state and apply the entire configuration while old resources still exist. Doing so can lead to duplicate resources, naming conflicts, or unintended modifications.

## 27. Recovering Cloud Data When State Remains Intact

If state is intact but database or disk data is lost:

1. Stop writers or place the workload into maintenance mode if needed.
2. Select a recovery point meeting RPO and consistency requirements.
3. Restore into a new resource or designated recovery area if possible.
4. Verify encryption keys, networking, and identity.
5. Verify schemas, record counts, checksums, and referential data.
6. Update endpoints or resource mappings per the cutover plan.
7. Run application-level validation.
8. Shift traffic after owner confirmation.

Terraform state may need updating if the restore creates a new resource with a different ID. Let Terraform manage the mapping after data is verified; do not treat old state as proof that data has been restored.

## 28. Restore Testing

A successful backup job does not prove data can be recovered. A mature backup process requires periodic restore tests.

Restore tests should verify:

- The right recovery point can be located.
- The identity has permission to read backups and decrypt keys.
- Restored data can be opened and read.
- Databases pass integrity/application checks.
- Objects/files have matching checksums or metadata.
- Terraform state can be restored into the right workspace/backend.
- Dependencies are stood up in the right order.
- Recovery time meets the target RTO.
- Data loss falls within the allowed RPO.

Prefer restoring into an isolated environment or recovery account. Do not test restores by overwriting production solely for testing.

## 29. Measurement and Evidence

Each backup/restore should have auditable evidence:

- Backup job/run ID.
- Source resource and recovery point timestamp.
- Backup size/checksum or database metadata.
- Encryption key reference.
- Retention expiration.
- Destination account/region.
- Restore job ID and result.
- Start/end timestamps.
- Actual RPO/RTO.
- Operator and verifier.

Do not log secret contents or sensitive data in audit records. Store IDs and metadata sufficient to trace back to the backup in an access-controlled system.

## 30. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Terraform code exists but database is empty | Code only creates the database resource, not the records | Restore database from backup/PITR. |
| State restored but files on volume are missing | State and persistent data are separate backup types | Restore volume/file backup separately. |
| Backup objects deleted with bucket | No independent copy or retention/immutability | Use versioning, object lock, and cross-account copies. |
| Database snapshot is inconsistent | Snapshot taken while application was writing | Use database-native backup or quiesce/checkpoint. |
| Unable to decrypt backup | Encryption key or decrypt permissions lost | Restore key access via tested recovery process. |
| Restore creates a new resource ID | Restored into a new resource or different region | Update mapping/import in a controlled way and review plan. |
| Replica also contains deleted data | Deletion was replicated | Recover from backup with point-in-time retention. |
| RTO not met | Large data volume, insufficient network bandwidth, or unready dependencies | Measure restore rehearsals, prepare capacity and dependency order. |
| Backup job green but file cannot be opened | Only checked job status, didn't test restore/integrity | Add checksums, application validation, and restore tests. |
| State versioning disabled or retention expired | Backend policy doesn't meet requirements | Enable versioning/backups and check lifecycle rules. |

## 31. Checklist for Identifying Data to Back Up

Before promoting a workload to production, confirm:

- Repository and dependency metadata have independent copies.
- Terraform state has backend protection, versioning, and access control.
- Databases have backup/PITR matching RPO.
- Persistent disks and file systems are classified by data value.
- Object storage has appropriate versioning/replication/retention.
- Secrets, certificates, and encryption keys have a recovery process.
- Images and application artifacts have immutable versions.
- DNS, identity, and operational metadata can be recreated or recovered.
- Backups are encrypted with least-privilege access.
- Independent copies exist outside the production account/region where needed.
- Retention meets business and compliance requirements.
- Restore runbook and dependency order exist.
- Restore tests are performed regularly and measure RPO/RTO.
- Data owners and recovery approvers are identified.

## 32. Practical Exercise

Assume an application consists of:

- Terraform managing a VPC, VM, database instance, object bucket, and IAM.
- A database storing orders.
- An object bucket storing PDF invoices.
- A VM with a separate disk containing log files needing 30-day retention.
- A secret manager storing database passwords and API credentials.
- Terraform state stored in a remote backend.

Design a backup inventory:

| Data set | Backup method | Target RPO | Target RTO | Owner |
| --- | --- | --- | --- | --- |
| Terraform state | Backend versioning and protected copy | Per state write | 1 hour | Platform |
| Database orders | Full backup + PITR | 5 minutes | 1 hour | Database team |
| Invoice objects | Versioning + cross-account replication | 1 hour | 4 hours | Application team |
| VM logs | Snapshot/file backup per retention | 24 hours | 8 hours | Operations |
| Secrets | Secret manager versioning/replication | Per rotation | 1 hour | Security |
| Terraform repository | Git remote mirror and release tags | Per commit | 2 hours | Platform |

Tasks:

1. Identify which data can be recreated from code and which cannot.
2. Add retention and encryption for each dataset.
3. Identify which copies must reside in an independent account or region.
4. Draw the dependency order to recover the application.
5. Describe how to restore state if the backend is overwritten incorrectly while cloud resources still exist.
6. Describe how to restore the database and invoice objects to a compatible recovery point.
7. Design checksum, record count, and application validation checks.
8. Schedule a restore rehearsal and define the evidence to record.
9. Explain what happens if backups remain intact but the KMS key is inaccessible.
10. Update the inventory with owners, runbooks, and the latest restore test.

The numbers in the table are hypothetical for the exercise. In real deployments, business owners must confirm RPO/RTO and retention based on data criticality.

## Self-Check

- Why is a Terraform repository not a backup of a database or object storage?
- What kinds of information does Terraform state contain, and why must it be protected?
- How does remote state versioning differ from cloud data backups?
- When is database-native backup or PITR required instead of just disk snapshots?
- How do application-consistent backups differ from crash-consistent backups?
- Why do replicas not replace backups?
- How should secrets and encryption keys be included in a recovery plan?
- How do RPO and RTO affect backup frequency and restore procedures?
- Why are immutable or account/region-independent copies necessary?
- How should the recovery order of identity, network, storage, and applications be determined?
- How do you recover state when cloud resources still exist?
- What must restore tests measure and verify?

## References

- Terraform state: https://developer.hashicorp.com/terraform/language/state
- Terraform state commands: https://developer.hashicorp.com/terraform/cli/commands/state
- AWS Backup documentation: https://docs.aws.amazon.com/aws-backup/
- AWS database backup and restore: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_CommonTasks.BackupRestore.html
- AWS S3 Versioning: https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html
- NIST contingency planning guide: https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final
