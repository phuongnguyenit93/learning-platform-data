# Distinguishing Infrastructure Snapshots, Storage Replication, and Independent Backups

## 1. Objectives and Context

Nexus Repository stores metadata and artifact contents across different storage components. When recovering from a host failure, volume failure, accidental deletion, data corruption, or ransomware, operations teams must know what existing copies can actually recover.

Three mechanisms are often collectively referred to as "backups" yet serve different goals and carry different limitations:

- **Infrastructure snapshot:** captures the state of a volume, disk, VM, or system at a point in time for rapid rollback to that state.
- **Storage replication (replication/mirroring):** maintains a data copy on another storage system or site to increase availability and reduce data loss risk if one storage/node fails.
- **Independent backup:** creates a recovery copy with a lifecycle, access permissions, and failure domain separated from the running system; capable of retaining historical versions and recovering even if the source is deleted, corrupted, or compromised.

None of these three mechanisms automatically replaces the other two. Snapshots allow fast rollbacks but typically share infrastructure/administrative permissions with the source. Replication keeps data available elsewhere but usually propagates bad changes, delete commands, or encryption. Independent backups protect history and recovery paths, yet hold value only once restores are tested.

This lesson places these mechanisms in the context of Sonatype Nexus Repository: metadata/database, blob stores, configuration, identities/secrets, repository formats, RPO/RTO, and recovery drills.

**Scope:** Database backup methods, snapshots, replication, object storage versioning, blob stores, and restores depend on Nexus Repository version/edition, database architecture, blob store backend, and underlying infrastructure. Check version-specific documentation and Sonatype-supported procedures. Do not copy live running databases or edit blobs/databases directly to create ad hoc backups.

## 2. How the Three Mechanisms Differ by Failure Domain

| Criterion | Infrastructure Snapshot | Replication/Mirroring | Independent Backup |
| --- | --- | --- | --- |
| Primary goal | Fast rollback/clone to a point-in-time state | Availability and near-source copy | Historical recovery after data loss/disaster |
| Currency | Scheduled or event-triggered snapshots | Near real-time or periodic | Per backup schedule and retention |
| History | May retain only a few snapshots | Usually prioritizes latest state or limited history | Retains multiple recovery points per policy |
| Failure domain | Often shares account/region/storage control plane | May span nodes/sites yet share identity/control plane | Must separate permissions, location, and control plane where possible |
| Accidental deletion | Pre-change snapshot may enable rollback | Deletions can replicate to destination | Can recover from a recovery point prior to deletion |
| Ransomware | Online snapshots may be deleted/encrypted by attackers | Replication may propagate encrypted data | Immutable/offline copies with separate permissions may remain safe |
| Recovery | Usually fast at volume/VM level | Failover or endpoint cutover | Controlled restore, potentially slower |
| Verification | Boot/attach and verify consistency | Failover and verify lag/consistency | End-to-end restore drill and data cross-check |

A resilient system typically uses layered protection: snapshots for fast operational rollbacks, replication for continuity, and independent backups to safeguard historical recoverability.

### 2.1. Failure Domains That Must Be Separated

A copy is truly independent only when it does not share a single failure mode with the primary system. Consider:
- Cloud account/subscription or tenant.
- Region/availability zone/site.
- Storage account/bucket/project.
- IAM/administrator groups and credentials.
- Network routes and control planes.
- KMS/encryption keys and key deletion permissions.
- Backup catalogs, retention policies, and deletion protection.

Two buckets in the same account, using the same admin credentials and same deletion policies, can still be compromised simultaneously by an administrative mistake or account takeover.

## 3. What Is an Infrastructure Snapshot?

Snapshots typically capture block volumes, filesystems, VM disks, or storage objects via infrastructure mechanisms. They are useful for:
- Rolling back to the state prior to a major change.
- Cloning environments for investigation or upgrade testing.
- Quickly recovering a volume damaged by operational error.
- Creating short-term recovery points before migrations or maintenance.

Snapshots do not automatically guarantee application consistency. A volume snapshot taken while a database is writing may yield only a crash-consistent state; the database needs its recovery journal at startup. If the metadata database and blob stores sit on separate volumes/backends, unsynchronized snapshots can produce two different timestamps.

### 3.1. Crash-Consistent vs. Application-Consistent

- **Crash-consistent:** similar to a machine losing power abruptly. Filesystem/storage may be block-level consistent, yet the application still requires recovery.
- **Application-consistent:** the application or backup workflow has flushed/quiesced data so snapshots reflect a designed recoverable state.
- **Coordinated multi-volume snapshot:** multiple volumes snapped at the same recovery point or via appropriate freeze/quiesce mechanisms; support depends on the platform.

For Nexus, do not snapshot only the volume holding the blob store while forgetting the database/configuration. Metadata may reference un-snapped assets, or the database may contain metadata for blobs absent in the storage snapshot. A supported procedure is needed to synchronize components.

### 3.2. Snapshots Are Not Default Long-Term Historical Archives

Snapshots typically depend on the source's storage account, subscription, IAM, and control plane. An attacker with sufficient administrative rights can delete both volumes and snapshots. Retaining snapshots too long also drives up costs and obscures relationships among snapshots, backups, and the source.

Use snapshots for fast rollbacks with short retention, defined owners, and verification schedules. Copies protecting against source account compromise must be transferred/held inside an independent backup domain per policy.

## 4. What Are Replication and Mirroring?

Replication maintains a copy of data from source to destination. Depending on technology, replication can be:
- Synchronous or asynchronous.
- Block-, file-, object-, or application-layer.
- One-way or multi-way.
- Near real-time or batched.
- Latest-state only or versioned/with history.

Replication adds value for availability: when source storage/site fails, the system can switch to the destination copy if data and applications are configured for failover.

### 4.1. Replication Can Propagate Errors

If a user accidentally deletes an artifact, replication may propagate that deletion to the destination. If ransomware encrypts source data, encrypted payloads can replicate. If the application writes corrupted metadata, replicas may receive the same corrupted data.

Therefore, replication alone does not guarantee returning to a pre-incident state. Combine it with versioning/point-in-time history or independent backups with retention and deletion protection.

### 4.2. Replication Lag and Consistency

With asynchronous replication, destination data can lag behind the source. Track:
- Replication lag by time/bytes/objects.
- Queues/backlogs and transfer errors.
- Retries and throttling.
- Consistency between metadata and blobs.
- Failover/reverse replication status.
- Data readability after failover.

RPO when using replicas depends on actual lag at incident time, not merely the configured target. A replica lagging 20 minutes can lose the most recent publishes upon failover.

## 5. What Is an Independent Backup?

An independent backup is a recovery copy managed under a separate policy that survives even if the source system is damaged or compromised. Desirable traits:
- Destination in a separate failure domain or administrative account.
- Backup credentials distinct from Nexus/source admin credentials.
- Write-only/append-only permissions or separated deletion rights if supported by the platform.
- Appropriate retention/versioning and immutable/WORM controls.
- Encryption in transit and at rest; key management not wholly dependent on the source.
- Sufficient backup catalog/manifest to identify contents, timestamps, and versions.
- Periodic integrity checks and restore drills.

Do not call a copied folder on the same Nexus volume an independent backup. Nor treat exports stored on the same filesystem—wiped alongside the source—as disaster protection.

### 5.1. Backups Must Be Restorable

A backup job reporting success only proves data was written per the job's criteria. It does not prove:
- Backup files/objects are readable.
- Database and blob stores share the same recovery point.
- Encryption keys are still usable.
- Catalogs and restore instructions still exist.
- The Nexus version is compatible with the backed-up data.
- Roles/configs/secrets needed to start the service can be restored.
- Artifacts downloaded post-restore have accurate digests.

True backup value is confirmed only by restoring into an isolated environment, starting Nexus, inspecting repositories, and downloading representative artifacts.

## 6. Nexus Components Requiring Protection

A Nexus recovery plan must inventory all related components:

| Component | Contents | Risk if Missing |
| --- | --- | --- |
| Database/metadata | Components, assets, repository metadata, and relationships | Nexus loses knowledge of artifacts/assets or metadata drifts |
| Blob store | Bytes for Maven/npm/Docker/Raw and other formats | Metadata exists but downloads fail/data is lost |
| Application configuration | Repository configs, storage references, keystores/deployment configs | Nexus starts improperly or cannot locate storage |
| Security/identity integration | Realms, role mappings, external auth references | Cannot log in or permissions break post-restore |
| TLS/certificate references | Certificates, truststores, keys per policy | Clients/proxies fail to connect |
| Secrets and encryption keys | Organization-managed credentials/keys | Cannot decrypt or connect to backends |
| Operational records | Backup manifests, versions, restore steps, change records | Unclear recovery order |

Not every component is backed up with the same tool. Certain secrets should not be exported raw into a shared backup; maintain an inventory and secure reissuance workflow. Keep config templates and secret manager references where appropriate.

## 7. Database and Blob Stores Must Match Recovery Points

Nexus metadata and blob contents have referential relationships. Restoring a database from T1 alongside a blob store from T2 can create an inconsistent state:
- Database holds asset records while blob bytes do not yet exist in the snapshot.
- Blob store holds bytes no longer referenced by the database.
- Repository/component metadata does not align with physical content.
- In-flight tasks modified data mid-snapshot.

Therefore, backup/restore must follow specific procedures for the Nexus version and database/blob store types. Determine how the product supports online/offline backups, quiescing, coordinated snapshots, or exports. If stopping/quiescing the service is required, execute via an approved change window and runbook.

### 7.1. Do Not Fabricate Consistency by Copying Open Files

Avoid:
- Copying a database directory with active transactions as plain files.
- Copying part of a blob store at a different time than the database.
- Snapping disparate volumes individually without understanding consistency groups.
- Using improvised database dumps outside engine/vendor procedures.
- Modifying databases or blob stores directly before restore completes.

Use supported mechanisms and record start/end times, Nexus version, database version, blob backend, running tasks, and recovery points.

## 8. Comparing Snapshots, Replication, and Backups Across Scenarios

| Incident | Snapshot | Replication | Independent Backup |
| --- | --- | --- | --- |
| Host/volume failure | Fast volume recovery if snapshots are intact | Fail over to replica if architecture supports | Restore to new storage |
| Accidental component deletion | Revert to pre-action snapshot if available | Deletions may have replicated | Restore pre-deletion recovery point |
| Ransomware compromises source | Online snapshots may be impacted | Encrypted data may replicate | Immutable/offline copies stand a chance of surviving |
| Region/site outage | Same-region snapshots may be unreachable | Cross-site replicas support failover | Restore in another site |
| Late-discovered corruption | Older snapshots may survive if retention allows | Corruption may have propagated | Select a clean historical recovery point |
| Failed upgrade | Suitable snapshot rollback can be fast | Replicas do not inherently provide version rollback | Restore previous version per procedure |
| Auditor requests history | Snapshot retention is typically limited | Mirrors are not archives | Backup policies can retain required history |

No single mechanism solves every scenario automatically. Design based on threat models, RPO/RTO, and verifiability.

## 9. Setting RPO and RTO for Nexus

- **RPO (Recovery Point Objective):** maximum acceptable data loss, usually expressed in time.
- **RTO (Recovery Time Objective):** target time to restore the service to a usable level.

Hypothetical examples:
- 1-hour RPO: the latest recovery point is no older than one hour under normal operations.
- 4-hour RTO: target to restore repository service within four hours after DR activation.

These values are examples only. Production Nexus may need different RPO/RTO based on SLAs, publish frequency, blob store size, database, network, and approval workflows.

### 9.1. RPO/RTO Must Account for the Entire Chain

Do not count only byte copy duration. Actual RTO includes:
- Detecting and deciding to declare an incident.
- Provisioning infrastructure/storage/database.
- Restoring the database and blob stores.
- Restoring configuration, secrets/certificate references.
- Starting Nexus and checking health.
- Reconciling/verifying repository metadata.
- Smoke testing downloads/publishes.
- Switching DNS/load balancers/client endpoints.
- Notifying and enabling consumers.

RPO must consider both the database and blob stores simultaneously. If the DB backs up hourly while blobs back up daily, service-wide recovery points may be constrained by the slower or incompatible component.

## 10. Designing a Multi-Layer Backup Topology

Sample topology:

```mermaid
flowchart TD
    N["Nexus production"] --> S["Coordinated infrastructure snapshots"]
    N --> R["Storage replication to recovery site"]
    N --> B["Independent backup workflow"]
    S --> Q["Fast rollback / clone"]
    R --> F["Failover copy"]
    B --> I["Isolated immutable backup vault"]
    I --> T["Restore drill environment"]
    T --> V["Verify DB + blob + artifact digests"]
```

Layers may include:
- Short-term snapshots prior to maintenance/upgrades.
- Replication for continuity if high availability is required.
- Scheduled independent backups with retention and separated delete locks.
- Periodic restore environments for verification.

Do not let all three layers share one admin credential or a single bucket/volume separated only by folder names. Separate accounts, roles, keys, networks, and approvals appropriately.

## 11. Rules for Protecting Independent Backups

Design the backup domain with:
- Separate backup accounts/roles without Nexus administrative privileges.
- Separation between backup creators and users authorized to delete/expire backups.
- Immutable retention/object lock or offline copies where supported by backend and policy.
- Versioning and delete protection; test actual behavior upon object overwrite/delete.
- Encryption at rest/in transit and rehearsed key recovery.
- Backup catalogs/manifests stored in a separate location.
- Alerts when backups are deleted, retention changes, or jobs miss schedules.
- Restricted network egress/access from production Nexus to the vault.
- Periodic access reviews and MFA/approvals for destructive operations.

Immutability/object lock is not a universal checkbox across storage backends. Verify modes, retention behavior, API compatibility with backup software, and how legal hold/privileged deletion behave. If unsupported, use offline copies or other approved controls.

### 11.1. 3-2-1 as a Starting Point

A common planning heuristic:
- Maintain multiple copies of data.
- Use at least two different storage types or failure domains.
- Keep at least one copy off-site/offline/immutable per the threat model.

Exact numbers must follow organizational policy. Crucially, verify that copies cannot all be deleted by a single credential, an automation bug, or a single site outage.

## 12. Operational Backup Procedure

A Nexus backup runbook should:
1. Confirm Nexus version/edition, database architecture, and blob backend.
2. Check health, disk headroom, running tasks, and maintenance windows.
3. Select the supported backup procedure for the version/DB/blob store.
4. Synchronize recovery points of metadata and blob contents.
5. Back up required configurations/references and version information.
6. Generate a manifest containing backup ID, timestamps, version, source, database/blob sets, checksums, and encryption key references (no secrets).
7. Copy to an independent backup destination.
8. Verify object/file sizes, checksums, or integrity checks.
9. Verify retention/immutability and access permissions.
10. Record results in the catalog and alert if any part fails.

Conceptual manifest example:

```yaml
backup_id: nexus-prod-2026-11-30T020000Z
nexus_version: "<recorded-version>"
database:
  backup_id: "<database-backup-reference>"
blob_stores:
  - name: default
    backup_id: "<blob-backup-reference>"
recovery_point: "2026-11-30T02:00:00Z"
integrity:
  manifest_sha256: "<computed-value>"
destination: "independent-backup-vault"
restore_test: "pending"
```

The manifest above is an organization-designed example, not a standard Nexus schema. Mark a backup complete only after all mandatory components succeed and recovery points are compatible.

## 13. Restore Procedure and Recovery Order

Restores must execute in a controlled recovery environment, avoiding overwriting production or letting two Nexus instances write simultaneously to the same storage.

General workflow:
1. Declare incident and select a recovery point per RPO.
2. Provision hosts/networks/storage/databases matching the Nexus version.
3. Select matching metadata and blob store backups from the same recovery point.
4. Restore the database per engine/version procedure.
5. Restore/attach blob stores per backend procedure.
6. Restore application configuration and secret references.
7. Verify file/storage/network permissions and database connectivity.
8. Start Nexus in the documented sequence.
9. Check application health, repository listings, and task states.
10. Download representative artifacts and compare digests with release manifests.
11. Test Maven/npm/NuGet/Docker/Raw clients against endpoints.
12. Switch traffic upon approver confirmation and log the recovery event.

Exact sequencing among database, blob stores, and application depends on the supported restore procedure. This list is an orchestration checklist, not a replacement for official Nexus version-specific recovery documentation.

### 13.1. Post-Restore Checks

Minimum checks:
- Nexus starts and health stabilizes.
- Database reports no recovery/consistency errors.
- Blob stores mounted/accessible with sufficient space.
- Repository configurations and group memberships are accurate.
- Roles/realms/service accounts function.
- Sample artifacts download via consumer endpoints.
- Checksums/digests match independent manifests.
- CI read/publish tests succeed in properly scoped test repositories.
- Task scheduler and monitoring operate.
- No duplicate writers or legacy endpoints continue receiving traffic.

A green dashboard does not replace verifying artifact bytes. Select samples across formats and sizes, including both recent artifacts and historical artifacts that must be retained.

## 14. Restore Drills and Evidence

Backups are considered reliable only after restore testing. Schedule drills for:
- Restoring a single artifact from backup if supported by the procedure.
- Restoring full Nexus into an isolated environment.
- Testing failover to another replica/site.
- Testing recovery after accidental deletion.
- Retrieving a clean copy prior to corruption or a retention event.
- Testing backup vault access and key recovery when source administrators are unavailable.

Record:
- Backup ID and recovery point.
- Nexus/DB/blob backend versions.
- Actual RPO and actual RTO.
- Manual steps and wait times.
- Errors encountered and corrections.
- Artifact digests pre/post-restore.
- Approvers and participants.
- Lessons learned and next drill date.

Do not merely test restoring files onto the same live host; isolated environments uncover hidden dependencies on source accounts, DNS, secrets, licenses, or networks.

## 15. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Snapshot restored but Nexus fails to open repositories | DB/blob snapshots do not share the same recovery point | Check consistency and coordination procedures |
| Replica switched over but latest artifacts missing | Asynchronous lag | Determine lag at failover and actual RPO |
| Accidental deletion replicated | Replication propagates deletes | Use versioning/backup recovery point prior to deletion |
| Backup job green but restore fails | Untested or missing config/keys/blobs | Check manifest and run end-to-end drills |
| Metadata present but downloads return 404/500 | Missing blob content or wrong recovery point | Cross-check DB/blob set and digests |
| Blob bytes exist but components do not appear | Metadata backup mismatched | Restore a synchronized set; never craft DB records manually |
| Backups deleted alongside production | Shared account/credentials/control plane | Separate vault identity, use immutable/offline copies |
| Object lock fails to protect objects | Wrong mode/retention or roles can bypass | Check backend semantics and test deletion |
| Slow restore exceeds RTO | Data size/low throughput, lack of automation | Benchmark restores and pre-provision capacity |
| Unable to decrypt backups | Keys/certificates unavailable or access lost | Check key escrow/recovery and permissions |
| Nexus version differs from restore environment | Unverified compatibility | Use supported versions/upgrade paths |
| Database and blob backups finish hours apart | Process lacks a shared recovery point | Coordinate backups per product guidance |

### 15.1. Runbook When Suspecting Copy Inconsistency

1. Do not route traffic to the restored instance.
2. Record backup/snapshot/replication IDs and timestamps.
3. Verify Nexus, database, and blob backend versions.
4. Cross-check recovery points of the database and each blob store.
5. Restore into an isolated environment for evaluation.
6. Check DB integrity/health using supported tools.
7. Check sample artifacts and checksums against independent release manifests.
8. Select another consistent recovery point if necessary.
9. Do not edit the database/blobs directly to force alignment.
10. Fail over only once the technical owner and incident commander confirm.

## 16. Retention Policies and Access Control

Backup retention should differ from Nexus artifact retention. Repository cleanup policies must not purge backup vaults; object store backup lifecycles must be managed independently.

Illustrative tiers:
- Infrastructure snapshots: short-term for maintenance rollbacks.
- Replicas: hold current state/lag per HA design.
- Independent backups: daily/weekly/monthly recovery points per RPO, RTO, legal, and cost policies.
- Long-term archives: releases/evidence needing extended retention per contracts/compliance.

Role separation:
- Backup operator: creates backups; cannot delete immutable copies.
- Backup custodian: manages retention/deletions upon approval.
- Restore operator: reads and restores into recovery environments.
- Nexus admin: administers the application; does not hold default delete rights on the backup vault.
- Security/auditor: reviews audit evidence within scope.

Periodically test deletion permissions, retention overrides, key disabling, and break-glass identity logins. Protect backup manifests/catalogs as critical assets.

## 17. Acceptance Checklist

- [ ] Architecture diagram of database, blob stores, config, proxies, and storage dependencies established.
- [ ] Snapshots, replication, and backups clearly distinguished by purpose and failure domain.
- [ ] Snapshot consistency models documented (crash/application/coordinated).
- [ ] Database and blob stores have compatible recovery points.
- [ ] Replication lag and delete/corruption propagation monitored.
- [ ] Independent backups exist in an appropriately separated account/site/control plane.
- [ ] Backup vault has retention, access separation, and deletion protection/immutability where supported.
- [ ] Encryption keys and credential recovery have owners/runbooks.
- [ ] Backup manifests record versions, recovery points, components, and integrity.
- [ ] Backup status does not rely solely on job exit codes.
- [ ] Periodic restore tests run in an isolated environment.
- [ ] Restores verify Nexus, DB, blobs, config, identity, and sample artifact checksums.
- [ ] RPO/RTO measured through drills, not merely written on paper.
- [ ] Failover and DNS/traffic rollback procedures exist.
- [ ] Alerts configured for backup failures, stale backups, replication lag, and retention changes.
- [ ] Runbooks exist for accidental deletion, corruption, ransomware, and site outages.

## 18. Conclusion

Infrastructure snapshots, replication, and independent backups serve three distinct needs. Snapshots support fast rollbacks but generally sit inside the source's failure domain; replication improves availability but can propagate accidental deletions or encrypted data; independent backups preserve historical recovery points in a separate administrative domain and must be proven by restores.

For Nexus Repository, database metadata and blob contents must align at the same recovery point, alongside protecting configuration and dependencies such as identities, certificates, secret references, and storage keys. Set RPO/RTO from real requirements, separate backup permissions, maintain manifest/integrity evidence, and rehearse end-to-end recovery. Only when a restore actually starts Nexus and downloads artifacts with verified digests does an organization have proof that its data protection strategy works.
