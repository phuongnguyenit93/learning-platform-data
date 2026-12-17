# Backup, Restore, and Access Control on Copies

## 1. The Problem: Having a Volume Does Not Mean Data Is Protected

Containers are typically designed to be short-lived, whereas business data must persist across multiple deployments. Docker **named volumes**, Kubernetes **PersistentVolumeClaims (PVCs)**, object storage, cloud-managed databases, and configuration files can all contain data that must be retained. An accidental deployment, volume deletion, ransomware attack, permission change, or storage failure can cause data loss even when the image has been vulnerability-scanned and digitally signed.

**Backup** creates one or more managed copies capable of restoring to a defined state. **Restore** is the operation of bringing data from a copy into a usable environment. **Access control on copies** ensures that actors permitted to read, create, modify, delete, export, and restore copies have only the exact permissions required. If any container administrator account can delete both the primary data and the backup copies, "having backups" is still insufficient against incidents.

The lesson **Backup, Restore, and Access Control on Copies** belongs to the **Secure Storage** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. It is one link in container security across build, distribution, and workload execution: images pinned by digest, scanned/SBOM'd, registries access-controlled; at runtime, secrets, Linux privilege limits, Pod/Kubernetes policies, volume controls, and runtime monitoring are also needed. Secure backups help recover data after incidents, yet **do not** replace those protective layers.

**Learning objectives:**

1. Distinguish backups, snapshots, replication, versioning, archives, and disaster recovery.
2. Identify assets requiring backup in Docker/Kubernetes, **RPO/RTO** targets, and data consistency.
3. Apply least privilege, separation of duties, encryption, immutable retention, and storing copies across separate regions/accounts.
4. Practice backing up and restoring a **Docker named volume** into a new volume, comparing contents and verifying permissions.
5. Practice the **Kubernetes CSI VolumeSnapshot → new PVC** workflow if supported by the cluster, understanding snapshot limitations.
6. Distinguish file-level backups from consistent backups for PostgreSQL or multi-component databases.
7. Design monitoring, restore drills, incident procedures, and production acceptance checklists.

**Safety scope:** Both labs use only dummy data and lab-named resources. Do not run delete/restore commands overwriting production volumes, databases, namespaces, or object buckets. Examples with placeholders must be replaced with appropriate names and permissions before use.

## 2. Concepts: Do Not Call Every Copy a "Backup"

| Mechanism | Meaning | Primary Purpose | Limitations |
| --- | --- | --- | --- |
| **Full backup** | Complete copy of data within defined scope | Restore from a single point | Consumes storage/time |
| **Incremental backup** | Records changes since a baseline or previous incremental | Reduces data transfer volume | Depends on copy chain; entire chain must be verified |
| **Differential backup** | Records changes since the original full backup | Restore can be simpler than an incremental chain | Grows in size over time |
| **Volume snapshot** | Point-in-time volume state capture managed by storage backend | Fast recovery, copy-on-write depending on backend | May reside on the same system/region; not automatically application-consistent |
| **Replication** | Synchronizes data to a replica or another region | Availability/failover | Accidental deletion or ransomware encryption can be replicated to the replica |
| **Object versioning** | Retains multiple versions of an object | Undo edits/deletes within policy limits | Does not create privilege-isolated backups and does not guarantee full app recovery |
| **Archive** | Long-term data retention for legal/compliance reconciliation | Long retention, cost-optimized | Retrieval times can be slow; does not replace operational backups |
| **Disaster recovery (DR)** | Restoring the entire service/system | Meet business targets after a disaster | Requires data, configs, identities, infrastructure, and procedures |

**A snapshot is not automatically an independent backup.** If a snapshot resides in the same storage account, cluster, or management plane as the source volume, a regional outage or an account with broad delete permissions can destroy both. A practical DR plan must specify whether copies are exported to a separate failure domain and privilege domain.

**A backup is only considered usable after a restore has been verified.** A backup job reporting "SUCCESS" only proves one execution step succeeded, not that the application can start and read valid data when an incident strikes.

### 2.1. RPO and RTO

- **RPO (Recovery Point Objective):** The maximum tolerable period of data loss an organization can accept, measured from the last recovery point to when an incident occurs.
- **RTO (Recovery Time Objective):** The maximum desired time for a service to become operational again after an incident starts/is detected under SLO/DR agreements.

Illustrative example: backing up PostgreSQL every 6 hours without WAL archiving can lose nearly **6 hours of data** in the worst case. If **15-minute RPO** is required, that schedule is insufficient; consider continuous archiving/PITR or a database backup mechanism capable of recovering close to the incident timestamp.

If a backup takes 1 hour, transferring to the DR region takes 30 minutes, and restore + app verification takes 2 hours, you must also factor in decryption key access, networking, resource provisioning, and dependencies when assessing RTO. Do not estimate RTO solely from the decompression speed of a single file.

### 2.2. Data Consistency

| Copy Type | Definition | Example |
| --- | --- | --- |
| **Crash-consistent** | Equivalent to a disk at the moment a machine stops abruptly | Snapshotting a volume while the app is still writing |
| **Filesystem-consistent** | Data/filesystem has been flushed/synced via an appropriate mechanism | Flush/freeze at snapshot time |
| **Application-consistent** | App/database guarantees a validly recoverable state | PostgreSQL `pg_dump` or proper base backup + WAL workflow |
| **Cross-volume consistent** | Multiple volumes captured at the exact same consistent point | Database data/WAL on separate volumes; needs group snapshots or app coordination |

A **tar** archive of an actively written volume can contain files from different points in time. A CSI VolumeSnapshot does not automatically invoke database APIs to flush transactions. If data spans multiple volumes, snapshotting each volume individually does not guarantee a consistent transaction boundary.

## 3. Mapping Data That Needs Protection

Before scheduling backups, create an inventory by workload, sensitivity, and owner.

~~~mermaid
flowchart LR
    A["Workload container / Pod"] --> B["Docker volume / PVC / CSI"]
    A --> C["External database / object storage"]
    A --> D["ConfigMap, Secret, deployment metadata"]
    B --> E["Snapshot and backup job"]
    C --> E
    D --> E
    E --> F["Protected backup repository<br/>encryption, ACLs, retention"]
    F --> G["Isolated recovery zone"]
    G --> H["Verify data, schema, app, and access"]
~~~

| Data | What Needs to Be Kept? | Security Notes |
| --- | --- | --- |
| **Docker named volume/bind mount** | Contents and metadata needed for recovery | Do not confuse test container volumes with production volumes |
| **Kubernetes PVC/PV** | Data, StorageClass/CSI/restore parameters | Snapshot CRDs do not replace off-backend copies |
| **Database** | Consistent data, schema, WAL/binlogs, backup config | Choose a database-aware method |
| **Object storage** | Objects, version/delete markers, bucket policy, lifecycle | IAM, object lock/versioning, encryption keys |
| **Kubernetes resource manifests** | Deployment/StatefulSet/Service, NetworkPolicy, PVC templates, required RBAC | Recreate via GitOps; do not treat cluster backups as a Git replacement |
| **Secrets and certificates** | Decryption keys, recovery tokens, permission governance docs | Backing up secrets requires special protection; never put in public repos |
| **Images and artifacts** | Image digests, manifests, signatures, SBOM/provenance, key registry metadata | Use registry/retention and ability to re-pull approved artifacts |
| **Etcd/control plane** | Cluster metadata per cluster governance procedures | Does not hold all PV data; can hold Secrets if not properly encrypted |
| **Backup catalog** | ID, version, timestamp, hash, storage location, key status, restore test status | The catalog is a critical asset; protect against unauthorized modification/deletion |

**Regenerable caches do not necessarily need backups.** Separate rebuildable information (container images, dependency caches) from unique data (databases, uploads, managed private keys) to prioritize RPO/RTO, cost, and retention.

### 3.1. Threat Scenarios

1. **Ransomware or compromised account:** Attacker encrypts volumes and deletes the backup repository if permissions are too broad.
2. **Insider/erroneous automation:** Cleanup job targets the wrong bucket or deletes snapshots with `Delete` policy.
3. **Data leakage:** Anyone with read access to backups can extract databases, Secrets, config file copies, and personal data.
4. **Tampering/supply chain:** A backup archive has its contents or metadata altered, leading to restoring untrusted data/malware.
5. **Key loss:** Encrypted backups still exist, yet the organization loses the KMS key or lacks decrypt rights in the DR region.
6. **Storage outage:** Snapshots and volumes sit on the same infrastructure experiencing an outage.
7. **Incomplete backup logic:** Backing up only the PVC while missing WALs, schemas, upload buckets, or manifests prevents proper application recovery.
8. **Exfiltration via restore:** Production data is decrypted in a test namespace with broad access, creating sensitive out-of-scope copies.

Defenses must cover **the copy creation path, storage location, and recovery path**, not just a single backup command.

## 4. Defense-in-Depth Design: 3-2-1-1-0 and Failure Domains

The **3-2-1** rule is commonly used as a starting point: keep **3 copies of data**, across **2 appropriate media/storage domains**, with **1 copy offsite**. The **3-2-1-1-0** variant adds **at least 1 offline/immutable/air-gapped copy** per organizational model, and a target of **0 errors detected through periodic verification**. This is a design guideline, not an absolute guarantee; actual backups still depend on RPO/RTO, data types, and regulations.

**Architectural example:**

~~~mermaid
flowchart LR
    P["Production: database/PVC"] --> S["Fast snapshot in primary storage"]
    P --> B["Backup job / database-aware export"]
    B --> R["Backup repository in separate account/permissions"]
    R --> O["Immutable / Object Lock / offsite copy"]
    R --> T["Restore drill in isolated environment"]
    O --> T
    K["KMS / key recovery governance"] --> R
    K --> O
    AUD["Monitoring + audit not controlled by backup job"] --> B
    AUD --> R
    AUD --> O
~~~

### 4.1. Choosing by Priority

| Goal | Viable Implementation | What to Verify |
| --- | --- | --- |
| Fast restore for operator mistakes | Periodic same-region snapshots | Is it the right point in time and app-consistent? |
| Survive storage backend loss | Independent backup in another region/account | Can it be downloaded and decrypted if primary is lost? |
| Resist ransomware/credential compromise | Immutable/WORM retention, separate delete permissions | Can a compromised job delete/alter old backups? |
| Recover to a point near the incident | Database base backup + WAL/PITR | Continuous WAL chain; verify timeline/LSN |
| Comply with retention and data deletion | Classified lifecycle, legal hold, retention limits | Does WORM conflict with data deletion requirements? |
| Prevent encryption key loss | Separate key governance, RBAC, and key recovery plan | Do decrypt permissions exist in DR at recovery time? |

**What to avoid:** Writing backups into the same volume being backed up, syncing only a single unversioned copy, storing plaintext decryption keys next to ciphertext under the same permissions, or giving the backup job permission to delete every object/snapshot.

### 4.2. Failure Domain Controls

- Different **node** does not necessarily mean different **availability zone**.
- Different **bucket** in the same account does not mean a separate IAM domain; one admin token can delete both.
- Different **region** does not prevent intentional deletion if sharing the same KMS permissions and root account.
- A snapshot marked **Retain** is not automatically replicated outside the storage backend.
- Object Lock/WORM requires selecting appropriate retention modes, lifecycles, legal holds, and governance roles; do not call a bucket "immutable" merely because versioning is enabled.

Practical rule: test with the backup job's role, and verify that role **cannot** modify or delete old copies within the protection window. Run this only on test data.

## 5. Least-Privilege Access Control for Backup and Restore

### 5.1. Separation of Roles

| Role | Should Be Permitted | Should Not Be Permitted |
| --- | --- | --- |
| **Application** | Read/write business data in its own volume | Read or delete backup repository; alter retention policy |
| **Backup writer** | Read assigned source, write new backups under prefix/job | Delete old backups, alter retention, read all projects |
| **Backup restore operator** | Read/decrypt selected copies, restore to approved target | Modify immutable policies, overwrite production arbitrarily |
| **Backup policy/retention admin** | Configure policies with review and audit | Read all raw data contents unnecessarily |
| **KMS/key admin** | Manage key lifecycle and policies | Automatically read databases/backups if unnecessary |
| **Auditor/monitoring** | View metadata, backup/restore results, audit logs | View secrets or download raw data copies |

Not every service supports complete role separation; in those cases, add approval workflows, separate accounts, immutable retention, or break-glass controls so no single identity controls every step.

### 5.2. Permissions Across Three Layers Must All Be Right

1. **Inside container/Pod:** UID/GID, rootless, capabilities, readOnly mounts, SELinux/AppArmor, and source read permissions.
2. **On storage/registry:** PVC/CSI/backend snapshot rights, filesystem ACLs, object storage IAM/RBAC, prefix/bucket policies.
3. **On encryption keys:** Who may encrypt, decrypt, rotate, or disable/delete KMS keys; which key encrypts backups and how keys recover in DR.

For example, setting **`volumeMount.readOnly: true`** stops the job from writing to the source volume via that mount, but **does not** automatically stop a ServiceAccount permitted to patch/delete PVCs/VolumeSnapshots via the Kubernetes API. Conversely, a role only allowed to create snapshots can still snapshot sensitive data if RBAC permits and the backend lacks tenant separation.

### 5.3. Do Not Fix Permission Errors with `chmod 777`

Suppose a backup app must read a volume under a different UID from the main app. The right fix is intentional source permissioning (UID/GID, `fsGroup`/ACLs, CSI access modes) or using snapshot/database APIs. **`chmod -R 777`** opens read/write permissions to far more processes, defeating secure backup goals.

In Kubernetes, **`fsGroup`** can help volume access depending on the CSI driver and `FSGroupPolicy`; it does not guarantee every backend automatically alters ownership as expected. Verify actual permissions in a test Pod and use proper `SecurityContext` rather than running a privileged Pod.

### 5.4. Separate Runtime and Backup Identities

Do not grant an application ServiceAccount permission to create **VolumeSnapshots** or read all Secrets just because the app needs backups. Backup controllers/jobs should have dedicated identities scoped only to managed namespaces/labels. With cloud workload identity, attach bucket/KMS policies to the backup job's identity rather than granting broad admin rights to the node instance role.

## 6. Encryption, Integrity, and Metadata Protection

### 6.1. Encryption in Transit and at Rest

- **In transit:** Use HTTPS/TLS or secured channels when sending archives, snapshot exports, and object copies. Verify hostnames and CAs.
- **At rest:** Use storage backend/KMS encryption and/or client-side encryption as required.
- **Client-side encryption:** Protects copies from actors who only have storage read rights, though it increases reliance on key/decryption management procedures.
- **Envelope encryption/KMS:** Key usage permissions must be restricted; key retention policies and backup retention durations must align.
- **Restore tests:** Verify backup read permissions, **decrypt** permissions, key retrieval, and recovery capability in another region/account.

**Never** store an encrypted backup file alongside its plaintext passphrase in the same directory, CI log, or repository. Especially avoid passing passphrases in CLI arguments exposed via process listings/logs. Use a secret manager, file descriptors, or approved tool methods.

### 6.2. Checksums and Content Verification

Checksums like **SHA-256** detect unexpected changes when a canonical digest is protected. However, if an attacker can modify **both the archive and the checksum file**, the comparison still reports "PASS". For critical data, store manifests/hashes separately under distinct permissions, use digital signatures/attestations, or use repository integrity controls.

A minimal backup manifest should record:

| Field | Purpose |
| --- | --- |
| **backupId / createdAt** | Distinguish runs and timestamps |
| **source workload / volume / database** | Trace exact origin |
| **application version / image digest** | Restore matching application version |
| **schema version / database engine version** | Check compatibility |
| **backup type / consistency mode** | Know whether crash-consistent or application-consistent |
| **checksum / size / object version** | Cross-check when reading and downloading |
| **encryption key ID / algorithm** | Decryption plan and KMS permissions |
| **retention / immutable-until** | Retention deadline and deletion restrictions |
| **restore drill ID / result** | Proof the copy has been successfully restored |

**PII review:** Filenames, database names, bucket prefixes, and customer names in a backup manifest can also be sensitive; grant metadata viewing permissions on a need-to-know basis.

## 7. Lab A — Docker Named Volume: Backup and Restore into a New Volume

This lab uses **BusyBox** and non-secret marker strings, with no real database. It demonstrates capturing a copy from a named volume and restoring it into another volume **without overwriting** source data.

**Prerequisites:** Docker Engine/CLI on Linux or Docker Desktop supporting bind mounts to the current working directory, Bash, permission to create volumes, and pull `busybox:1.36`. Work inside a dedicated lab directory on the user's filesystem. Do not use directories containing production data or secret files.

### 7.1. Prepare Named Resources

~~~bash
# Run in a new lab directory owned by yourself.
mkdir -p "$PWD/backup-lab-008"
docker volume create lab008-source
docker volume create lab008-restore

# Write only test data into the source volume.
docker run --rm \
  --mount type=volume,source=lab008-source,target=/data \
  --network none \
  busybox:1.36 sh -ec '
    printf "SECURE_STORAGE_LAB_008\n" > /data/marker.txt
    printf "version=1\n" > /data/app.conf
    sync
  '

# Inspect source before backup.
docker run --rm \
  --mount type=volume,source=lab008-source,target=/data,readonly \
  --network none busybox:1.36 \
  sh -ec 'cat /data/marker.txt; cat /data/app.conf'
~~~

**Expected result:** Two files contain dummy values. No real credentials are placed in the volume. **`readonly`** applies to the reading/backup container's source mount; it does not mean other containers using the volume cannot continue writing.

### 7.2. Create an Archive from the Read-Only Source Volume

~~~bash
docker run --rm \
  --network none \
  --mount type=volume,source=lab008-source,target=/data,readonly \
  --mount "type=bind,source=$PWD/backup-lab-008,target=/out" \
  busybox:1.36 \
  sh -ec 'tar -C /data -czf /out/volume.tar.gz .'

# On host, verify the archive was created and is non-empty.
test -s "$PWD/backup-lab-008/volume.tar.gz"
sha256sum "$PWD/backup-lab-008/volume.tar.gz"
~~~

The archive resides on the lab host and is not yet a production-safe backup: it lacks offsite copies, encryption, read access controls, retention, or application consistency.

**Note:** `tar` reads filesystem state as it goes and does not stop other containers writing to the source. If the source is an active database, this method can produce an inconsistent copy. Use directly only when data is quiesced or with appropriate snapshot/database-aware mechanisms.

### 7.3. Inspect the Archive Before Restore

~~~bash
# List contents instead of extracting an unverified archive.
docker run --rm \
  --network none \
  --mount "type=bind,source=$PWD/backup-lab-008,target=/in,readonly" \
  busybox:1.36 \
  tar -tzf /in/volume.tar.gz
~~~

Output should list **`./marker.txt`** and **`./app.conf`**. For backups received from untrusted sources, check for **absolute paths, `../` traversal, symlinks, hardlinks, file permissions, and device nodes** before extraction. Never extract an unverified archive as root onto a host filesystem or production namespace. In this lab, the archive was created in the previous step and contains only two simple files.

### 7.4. Restore into a New Volume

~~~bash
# lab008-restore is a new, empty volume used only for the lab.
docker run --rm \
  --network none \
  --mount type=volume,source=lab008-restore,target=/restore \
  --mount "type=bind,source=$PWD/backup-lab-008,target=/in,readonly" \
  busybox:1.36 \
  sh -ec 'tar -C /restore -xzf /in/volume.tar.gz'

# Verify with a READ-ONLY container on the restored volume.
docker run --rm \
  --network none \
  --mount type=volume,source=lab008-restore,target=/restored,readonly \
  busybox:1.36 \
  sh -ec '
    test "$(cat /restored/marker.txt)" = "SECURE_STORAGE_LAB_008"
    test "$(cat /restored/app.conf)" = "version=1"
    echo "PASS: restored content"
  '
~~~

**Expected result:** Prints **`PASS: restored content`**. The restore targets a different volume without overwriting the source. This is the basis of an **isolated restore drill**: validating a copy before deciding to cut over the application.

### 7.5. Test Permissions and Integrity

~~~bash
# Container reading backup cannot write to source volume.
docker run --rm \
  --network none \
  --mount type=volume,source=lab008-source,target=/data,readonly \
  busybox:1.36 \
  sh -c 'echo should-fail > /data/modified.txt'

# Container reading archive cannot modify files in readonly bind mount.
docker run --rm \
  --network none \
  --mount "type=bind,source=$PWD/backup-lab-008,target=/in,readonly" \
  busybox:1.36 \
  sh -c 'touch /in/should-not-exist'
~~~

Both commands are **expected to FAIL** due to read-only filesystems. If they succeed, inspect mount options and runtime. When automating checks, wrap them in **`if ...; then FAIL; else PASS; fi`**; never treat a job as successful just because a test command lacks exit-code checking.

Inspect mount types and modes:

~~~bash
docker volume inspect lab008-source
docker volume inspect lab008-restore

# The previous read-only source container has exited;
# run a temporary read-only container if Mounts inspection is needed.
docker run --rm \
  --mount type=volume,source=lab008-source,target=/data,readonly \
  --network none busybox:1.36 \
  sh -c 'cat /proc/self/mountinfo'
~~~

**Observations to record:** source volume differs from restore volume; file values match; backup container had only read access to source and write access only to the output directory. **Host SHA-256** serves as bit-level evidence for the archive if stored independently. For production backups, also verify owner/mode/ACLs, data structure, application startup capability, and decrypt permissions.

### 7.6. Clean Up Exact Lab Resources

~~~bash
# Only when certain both volumes belong to the lab and are no longer needed.
docker volume rm lab008-source lab008-restore

# The volume.tar.gz file remains in backup-lab-008 on the host.
# Delete that file/directory yourself only after confirming the exact lab path
# and retaining any required evidence.
~~~

Do not use **`docker volume prune`** or delete parent directories to clean up a lab. If a volume is still used by a container, Docker will refuse removal; inspect the referencing container instead of forcibly clearing data you do not own.

## 8. Consistent Database Backups: Do Not Just `tar` an Actively Written Directory

### 8.1. Why Do Databases Need a Dedicated Approach?

Databases like PostgreSQL/MySQL maintain buffers, WAL/redo logs, transactions, and multiple interrelated files. Copying actively changing files with **`tar`** while the database writes can capture files at unsynchronized points. Block-level snapshots generally reflect a crash-like point-in-time state; a database can crash-recover if logs are complete, yet you should not assume a snapshot automatically satisfies application requirements.

For PostgreSQL, common options include:

| Method | Used For | Boundaries |
| --- | --- | --- |
| **`pg_dump -Fc`** | Logical backup of one database at a transaction-consistent snapshot | Excludes cluster-wide globals/roles; restore takes time and resources |
| **`pg_dumpall --globals-only`** | Roles, tablespaces, or cluster metadata as appropriate | Requires proper privileges; output file can be sensitive |
| **Base backup + WAL archive** | Physical backup, point-in-time recovery | Requires continuous WAL config, timelines, retention, keys, and engine version match |
| **Quiesced storage snapshot** | Fast volume-level recovery | Requires cross-volume consistency and proper database procedures |
| **Managed database backup/PITR** | Cloud-managed DB service | Provider-dependent; evaluate region, IAM, retention, restore drills |

### 8.2. Logical PostgreSQL Backup Example in a Container

**Conditional example:** Assume a test PostgreSQL container named **`pg-lab-008`** already exists with database **`appdb`** and Unix user **`postgres`** permitted to run `pg_dump`. Do not run against production without approved procedures, permissions, and backup capacity. This container was not created by the previous lab; this is a syntax example for an existing test Postgres environment.

~~~bash
# On the test host: write a custom-archive pg_dump.
# Note that raw backup files can contain sensitive data.
docker exec -u postgres pg-lab-008 \
  pg_dump -U postgres -d appdb -Fc \
  > "$PWD/appdb-008.dump"

# Verify only that the file exists and is non-empty.
test -s "$PWD/appdb-008.dump"

# On a host with a version-compatible pg_restore CLI:
pg_restore --list "$PWD/appdb-008.dump"
~~~

**Security notes:**

- The raw **`appdb-008.dump`** file must be protected or encrypted immediately; never push to Git or public CI artifacts.
- The example relies on local trust/peer authentication in the test container; for real DBs, supply least-privilege credentials via a secret manager, use TLS to the database, and never print passwords.
- **`pg_dump`** needs read permissions on relevant objects; use an approved role. `pg_dump`'s snapshot mechanism gives tables a transaction-consistent state within the dump scope, yet excludes off-database changes such as uploaded files in object storage.
- **`pg_dump -Fc`** does not automatically provide PITR, does not replace WAL archiving, and does not back up all roles/global objects if needed.
- To restore properly, check version compatibility of **`pg_restore`/PostgreSQL**, extensions, users/roles, permissions, schemas, encoding, locale, and dependencies.

### 8.3. Restoring the Database into an Isolated Environment

With a test environment where database **`appdb_restore_008`** and properly scoped roles are prepared, an example restore command:

~~~bash
# Example: dedicated target database, NOT the production database.
# Run only after target roles/extensions and database are validly prepared.
pg_restore \
  --dbname="postgresql://RESTORE_USER@RESTORE_HOST:5432/appdb_restore_008" \
  --no-owner \
  --no-privileges \
  "$PWD/appdb-008.dump"
~~~

**Do not** place passwords into the URI in terminals/logs. Use a secret manager, restricted-permission credential files, or an organization-approved authentication mechanism. Restrict network access from the restore host to the test DB. A restore can execute SQL objects/extensions present in the dump; restore archives only from trusted sources and verify before opening external access.

**Acceptance criteria:** Test database starts, schemas and row counts/business checkpoints match, permissions/roles are reviewed, the application passes smoke tests, restore duration is measured, and no external services are unintentionally called.

### 8.4. When Multiple Services Must Be Coordinated

Suppose an application stores metadata in PostgreSQL while uploaded files reside in object storage. A DB backup at 10:00 and a bucket backup at 10:15 can create mismatched references (DB points to missing files, or bucket holds new files lacking DB records). Managed recovery points, object versioning, event logs, or application-level quiescing are required per architecture.

**Application-consistent copies** may require: pausing writes, draining queues, flushing transactions, capturing multiple sources at the same point, resuming traffic, and recording a **recovery marker** in the catalog. Pausing an app must balance SLOs; large systems may use specialized hot-backup mechanisms instead of long downtime.

## 9. Kubernetes: Understanding PVC, `VolumeSnapshot`, and Backup Controllers

### 9.1. Three Different Data Levels

- **PVC/PV:** Abstraction for storage capacity mounted by a Pod; a PV can outlive a Pod depending on reclaim policy.
- **`VolumeSnapshot`:** Kubernetes API resource requesting a snapshot of a PVC via a CSI driver, usually in the PVC's namespace. **`VolumeSnapshotContent`** is the cluster-scoped resource corresponding to the actual snapshot on the storage backend.
- **Backup controller** (e.g., Kubernetes backup tools like Velero or enterprise solutions): Coordinates Kubernetes resource metadata backups, snapshots, file-level backups, off-cluster transfers, retention, and restores. Capabilities vary by version/configuration.

**`VolumeSnapshot`** uses the **`snapshot.storage.k8s.io/v1`** API when the CSI snapshot API is installed; these CRDs **do not** exist automatically on every cluster. The CSI driver, snapshot-controller, csi-snapshotter, and a matching **`VolumeSnapshotClass`** must all be operational. **Not seeing a `VolumeSnapshotClass`** is not a reason to self-install CRDs/controllers onto a production cluster during a lab.

### 9.2. Status and Deletion Mechanics

Once created, a `VolumeSnapshot` gains **`readyToUse`** status when the backend finishes processing. Referencing an unready snapshot can leave a restored PVC waiting. The **`DeletionPolicy`** on `VolumeSnapshotClass`/`VolumeSnapshotContent` decides whether deleting the control resource also deletes the backend snapshot (**`Delete`**) or keeps it (**`Retain`**).

**`Retain` does not mean immutable** and does not move the snapshot to another region. If a lab namespace is deleted while `VolumeSnapshotContent` or backend snapshots are retained, capacity/costs can still accrue and require manual cleanup with proper authorization.

### 9.3. RBAC and Metadata Security

An account permitted to **create `VolumeSnapshot`** on a PVC containing secrets can generate sensitive copies. An account permitted to **create a PVC from a snapshot** and mount that PVC can extract data unless storage/tenant controls restrict it. Review:

1. Create/get/list/delete permissions on **`volumesnapshots`** in the **`snapshot.storage.k8s.io`** API group.
2. Permissions to read/create/modify PVCs, create Pods to mount PVCs, read Secrets, and use StorageClasses.
3. Cloud CSI snapshot backend permissions and CSI controller IAM.
4. Decryption rights for storage encryption keys and cross-namespace/cross-cluster restore capabilities.
5. Admission policies ensuring projects/tenants cannot arbitrarily copy data into lower-trust zones.

**Do not grant a backup job `cluster-admin` just because it needs to back up one namespace.** If a tool requires cluster-scoped permissions, review exact resources and required verbs per documentation, scope the identity, and bound execution time.

## 10. Lab B — Kubernetes CSI `VolumeSnapshot` and PVC Recovery

Run this lab **only if the test cluster already supports CSI snapshots**. If not, run the preflight checks and record **`BLOCKED_BY_CLUSTER_PREREQUISITE`**—do not try to install controllers or grant `cluster-admin` to force the lab to run.

### 10.1. Preflight (Read-Only)

~~~bash
kubectl api-resources | grep -i volumesnapshot

kubectl get volumesnapshotclass

kubectl get storageclass

kubectl get csidriver
~~~

Identify a **`StorageClass`** with a snapshot-capable driver and a **`VolumeSnapshotClass`** pointing to the same CSI driver. Check **`deletionPolicy`** before creating a snapshot. If you lack cluster-wide list permissions, request approved configuration details from an administrator; do not escalate privileges.

**Lab assumption:** An admin-provided `StorageClass` and `VolumeSnapshotClass` support dynamic provisioning, snapshots, and restores. In the manifests, replace **`REPLACE_WITH_SNAPSHOT_STORAGECLASS`** and **`REPLACE_WITH_SNAPSHOTCLASS`** with real names. The source PVC must be **`Bound`** before creating the `VolumeSnapshot`.

### 10.2. Create a Lab-Only Namespace and PVC

~~~bash
kubectl create namespace backup-lab-008
~~~

Save the following YAML as **`pvc-source-008.yaml`** in your practice directory:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: source-pvc-008
  namespace: backup-lab-008
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: REPLACE_WITH_SNAPSHOT_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: writer-008
  namespace: backup-lab-008
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: source-pvc-008
~~~

~~~bash
kubectl apply -f pvc-source-008.yaml
kubectl -n backup-lab-008 get pvc
kubectl -n backup-lab-008 wait --for=condition=Ready \
  pod/writer-008 --timeout=120s

# Create only dummy data and sync before snapshotting.
kubectl -n backup-lab-008 exec writer-008 -- \
  sh -ec 'printf "RESTORE_MARKER_008\n" > /data/marker.txt; sync; cat /data/marker.txt'
~~~

**If the Pod cannot write to the PVC:** Check **`fsGroup`**, filesystem permissions, and `CSIDriver FSGroupPolicy`. Do not run privileged or **`chmod -R 777`** on volumes of unclear provenance. Stop the lab if the backend does not support the designed test permissions.

### 10.3. Create a Snapshot at an Intentional Point in Time

Ensure the writer is not making new changes during the snapshot. With a simple flushed marker file, the example below illustrates the checkpoint. For real databases, use quiesce hooks/database-aware backups; `sync` does not provide application consistency for every workload.

Save **`snapshot-008.yaml`**:

~~~yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: source-snapshot-008
  namespace: backup-lab-008
spec:
  volumeSnapshotClassName: REPLACE_WITH_SNAPSHOTCLASS
  source:
    persistentVolumeClaimName: source-pvc-008
~~~

~~~bash
kubectl apply -f snapshot-008.yaml

# Verify actual status; do not assume the snapshot is immediately ready.
kubectl -n backup-lab-008 get volumesnapshot source-snapshot-008 -o yaml

kubectl -n backup-lab-008 describe volumesnapshot source-snapshot-008
~~~

Proceed only when **`status.readyToUse: true`** with no errors. This indicates the backend reported the snapshot ready, not that the snapshot is stored in an independent zone or protected against deletion.

### 10.4. Create a Difference After the Snapshot Checkpoint

~~~bash
# Write a file after the snapshot is ready, only on the source volume.
kubectl -n backup-lab-008 exec writer-008 -- \
  sh -ec 'printf "after-snapshot\n" > /data/after.txt; sync'
~~~

This sets up an important test: a volume restored from the earlier snapshot should contain **`marker.txt`** but **not** **`after.txt`**.

### 10.5. Restore Snapshot into a New PVC

Save **`pvc-restore-008.yaml`**:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: restored-pvc-008
  namespace: backup-lab-008
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: REPLACE_WITH_SNAPSHOT_STORAGECLASS
  dataSource:
    name: source-snapshot-008
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: reader-008
  namespace: backup-lab-008
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: restore
          mountPath: /restored
          readOnly: true
  volumes:
    - name: restore
      persistentVolumeClaim:
        claimName: restored-pvc-008
~~~

~~~bash
kubectl apply -f pvc-restore-008.yaml
kubectl -n backup-lab-008 get pvc restored-pvc-008

kubectl -n backup-lab-008 wait --for=condition=Ready \
  pod/reader-008 --timeout=120s

# Positive test: marker exists at snapshot checkpoint.
kubectl -n backup-lab-008 exec reader-008 -- \
  sh -ec 'test "$(cat /restored/marker.txt)" = "RESTORE_MARKER_008"; echo "PASS: marker restored"'

# Negative test: file created after snapshot is absent in restored volume.
kubectl -n backup-lab-008 exec reader-008 -- \
  sh -ec 'test ! -e /restored/after.txt; echo "PASS: point-in-time snapshot"'

# Negative test: read-only volumeMount cannot create files.
kubectl -n backup-lab-008 exec reader-008 -- \
  sh -c 'touch /restored/forbidden.txt'
~~~

**Expected result:** The first two checks **PASS**, and the last command **FAILS** (read-only filesystem/permission). If the snapshot/PVC is not ready, do not treat it as a security failure; check CSI events, `StorageClass`, quotas, and permissions. If **`after.txt`** appears, verify the snapshot timestamp, execution timing, and source data; never allow an off-checkpoint backup into production.

**Lab limitations:** Consistency of a small flushed file does not represent a high-transaction database. Backend snapshots can incur ongoing storage costs and remain dependent on the primary infrastructure.

### 10.6. Check Permissions and Clean Up

~~~bash
kubectl -n backup-lab-008 get \
  pod,pvc,volumesnapshot

kubectl -n backup-lab-008 describe volumesnapshot source-snapshot-008

# Only after confirming this namespace belongs solely to the lab:
kubectl delete namespace backup-lab-008
~~~

**Important warning:** Before deleting the namespace, check **`VolumeSnapshotClass.deletionPolicy`**, **`PersistentVolume reclaimPolicy`**, and backend resource states. If a snapshot uses **`Retain`**, deleting the namespaced resource may not delete the stored backend snapshot; a storage administrator must handle it per policy and preserve required evidence. Never manually delete cluster-scoped **`VolumeSnapshotContent`** or snapshots you do not own.

## 11. Kubernetes Backups Beyond Snapshots: Metadata, Secrets, and Cluster Scope

### 11.1. Restoring an Application Requires More Than a PVC

An application deployed as a StatefulSet may require:

- Matching Namespace, Service, StatefulSet/Deployment, PVC templates, and StorageClass.
- Version-matched ConfigMaps and Secrets; image digests and registry pull configs.
- ServiceAccount, RBAC, NetworkPolicy, and Pod Security/admission policies.
- Supporting services: object buckets, queues, external databases, PKI, and DNS.
- Compatible versions of the CSI driver, Kubernetes API, database schema, and application image.

Do not equate **"PVC restored"** with **"application recovered"**. When running in a DR cluster, verify access controls, network policies, secret rotation, and external endpoints before opening traffic.

### 11.2. Velero or Backup Operators

Kubernetes backup products can store Kubernetes resource metadata alongside volume data using CSI snapshots, filesystem backups, or data movers. Capabilities vary by version, driver, and configuration. For instance, in modern Velero, CSI snapshot integration is built into Velero rather than always requiring a separate CSI plugin; however, that **does not** guarantee every snapshot has been transferred to independent object storage.

Evaluate before deployment:

1. Are volume backups merely snapshotted at the backend, or actually copied to a backup repository in another failure domain?
2. Does backup metadata include Secrets, and are encryption and RBAC properly configured?
3. Have restores been tested on a new cluster with a different Kubernetes version or CSI driver?
4. What cluster-scoped permissions does the backup job hold, and can it delete old copies?
5. Are retention, backup locations, object locks, and KMS suitable for DR?
6. If source snapshots are deleted or the primary backend is lost, is recovery still possible?

### 11.3. Etcd Backup Differs from PVC Backup

For self-managed clusters, an **etcd** snapshot protects control-plane state, yet **does not contain the data bytes inside PVCs** residing on storage backends. Etcd can contain Secrets or sensitive resource details, so etcd snapshots require encryption and tightly restricted access. On managed Kubernetes, control-plane backup methods are provider-specific; follow official procedures.

This lab does not instruct running **`etcdctl snapshot restore`** on a production control plane; that operation can impact the entire cluster and requires a dedicated DR runbook.

## 12. Controlled Backup Automation and Observable Evidence

### 12.1. Designing a Backup Pipeline

~~~mermaid
flowchart TD
    S["Scheduler / event"] --> PRE["Preflight: source, quota, key, retention"]
    PRE --> CONS["Quiesce / database-aware consistency"]
    CONS --> COPY["Backup/snapshot → repository"]
    COPY --> ENC["Encrypt, hash, catalog"]
    ENC --> VERIFY["Read-back verify and completion check"]
    VERIFY --> RET["Immutable retention / offsite copy"]
    RET --> TEST["Periodic isolated restore test"]
    TEST --> AUD["Audit, alerts, RPO/RTO reporting"]
~~~

Each step must fail safe, record status, and enforce permissions:

- If a backup job fails mid-run, do not mark **`SUCCESS`** just because a destination file exists; use a commit/manifest "complete" marker after verification.
- Never write passwords/keys/Secret contents into CI logs or Kubernetes Events.
- Limit concurrency so two backup jobs cannot overwrite the same object name; use immutable backup IDs.
- Use timeouts, backoff retries, and distinguish transient errors from permission/key failures.
- For active data, use pre/post hooks for proper app consistency; never leave the app paused indefinitely if a job fails.
- Send results to a monitoring system with separate permissions, not relying on the same storage as the backups.

### 12.2. Sample Schedule and Metrics to Track

| Metric / Field | Why Needed | Sample Alert Condition |
| --- | --- | --- |
| **`lastSuccessfulBackupAt`** | Know the latest data checkpoint | No recent enough copy to meet RPO |
| **`backupDuration / bytes`** | Forecast duration and capacity | Abnormal increase, job incomplete |
| **`backupIntegrityCheck`** | Archive checksum/verification passes | Hash mismatch or invalid manifest |
| **`backupStorageCapacity`** | Avoid filling the repository | Usage exceeds approved threshold |
| **`replication/offsite lag`** | Protect DR in another failure domain | Latest copy not replicated on schedule |
| **`immutableRetentionStatus`** | Prevent deleting/altering old copies | WORM policy modified |
| **`KMS decrypt success/failure`** | Decryption readiness at recovery time | Key disabled/permissions lost |
| **`lastRestoreDrill / restoreDuration`** | Verify restore capability and RTO | Drill overdue or restore exceeds RTO |
| **`unauthorizedDeleteAttempts`** | Detect attacks or misconfigurations | Multiple delete calls from unexpected roles |

**Monitor backup system failures as well.** A pipeline can go silent if the scheduler loses permission to create Jobs or a backup node fails to start; alert on **time since last success**, not only error logs from executed jobs.

### 12.3. Kubernetes CronJob: Principles Without Broad Privileges

If using a Kubernetes CronJob for backups, ensure:

- **`concurrencyPolicy: Forbid`** or a proper locking mechanism when overlapping runs are disallowed.
- **`backoffLimit`**, **`activeDeadlineSeconds`**, history limits, and intentional cleanup.
- Dedicated ServiceAccount and minimal Role/RoleBinding; do not mount the API token if the job only reads files and uploads using another workload identity.
- Never grant `hostPath`, `privileged`, or the Docker socket just to read volumes.
- Encrypt outputs and write to a repository with append-only/immutable permissions.
- If the backup job must read an RWO PVC currently used by another Pod, check node attach/mount constraints; never assume RWO allows concurrent access from Pods on another node.
- Base backup success on app quiesce and catalog verification, not solely on Pod Job `Completed` status.

Example configuration **fragment** for a Job/CronJob requiring review, not a complete backup YAML:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: safe-backup-schedule-example
spec:
  schedule: "0 */6 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 3600
      template:
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          containers:
            - name: backup
              image: registry.example.com/backup-agent@sha256:REPLACE_WITH_VERIFIED_DIGEST
              command: ["/backup-entrypoint"]
~~~

**Do not apply verbatim**: image/entrypoint, workload identity, storage volumes, backup repo permissions, KMS, consistency hooks, and metrics are omitted. These vary by organization; **`timeZone`** requires Kubernetes version support. The 6-hour example schedule does **not** fit every RPO.

## 13. Secure Restore Procedures That Do Not Widen Exposure

A proper production restore must treat copies as **sensitive data** and as **potentially tampered inputs**.

### 13.1. Restore Runbook

1. **Trigger and approval:** Identify incident, owner, target timestamp/checkpoint, acceptable data loss, change record.
2. **Select copy:** Check backup ID, source, timestamp, consistency mode, immutable status, object version, and required incremental/WAL chain.
3. **Verify integrity:** Verify hash/signature/catalog against a trust root separate from the backup repository; inspect archive origin and artifacts.
4. **Grant time-bound permissions:** Create a restore identity with read-only access to only the selected copy and decrypt permission; do not open list/download across the entire backup store unless needed.
5. **Prepare an isolated target:** New namespace/volume/database, restricted network egress, preventing restored data from automatically sending emails/webhooks/payments.
6. **Decrypt and restore:** Use engine/version-compatible tools; never overwrite production during validation; protect temporary files.
7. **Verify application:** Data/schema/checksums, endpoints, business integrity, secrets/roles, and logs; measure against RPO/RTO.
8. **Controlled traffic cutover:** Quarantine the faulty source if risk persists; record cutover/rollback decisions.
9. **Clean up temporary data:** Revoke permissions, delete test copies per retention, protect audit logs, and preserve incident evidence.
10. **Postmortem:** Measure actual RPO/RTO, backup gaps, and architecture/policy updates.

### 13.2. Archive Safety

Archives from untrusted sources can contain path traversal, symlinks pointing outside the destination directory, setuid file modes, or device nodes. A restore account with host root privileges can cause harm if extracting blindly.

- Restore only into a fresh filesystem/volume, never onto a host root path.
- Inspect archive listings, paths, symlinks, ownership, and manifests.
- Use tools with defensive extraction flags and restrict process privileges.
- Do not auto-execute scripts/binaries from a restored copy before inspection.
- For databases, do not assume a SQL dump is "harmless"; it can contain procedural code, extensions, or privilege-altering statements.
- Use an isolated recovery zone; do not mount host sockets or `cluster-admin` tokens.

### 13.3. Restoring Permissions and Secrets

Restoring a database can bring back old accounts, API tokens, password hashes, connection configs, or role permissions inappropriate for the new environment. A safe strategy:

1. Decrypt only where the restore operator is authorized.
2. Do not attach production Secrets into test environments automatically.
3. Rotate credentials suspected of exposure; restrict egress and service accounts.
4. Check volume/file ACLs; avoid `chmod 777` just to "make the app run".
5. Pass a policy gate before opening external networking.
6. Log who read/restored the copy and the access expiry window.

## 14. Incident Scenarios: Deleted Backups, Ransomware, or Lost Keys

### 14.1. When Both Primary Data and Backups Are Deleted Under the Same Account

**Scenario:** An overly privileged CI role accidentally or maliciously deletes the primary volume and the backup bucket.

**Response:**

1. Isolate the offending credential/role, lock delete permissions, and preserve audit logs.
2. Identify object versions, snapshot states, immutable/offsite copies, and a safe recovery point.
3. Recover from a copy outside the shared privilege/risk domain; do not assume versioning suffices if the attacker could delete versions.
4. Verify the backup and restore into an isolated environment to test the app.
5. Rotate credentials, restrict the backup writer role to append-only, enforce WORM policies, and alert on deletions.
6. Re-drill the scenario on test data to prove application/CI roles cannot delete old copies.

### 14.2. When Backup Data Is Suspected of Ransomware Encryption

Do not automatically pick the latest backup. Identify when malware first appeared and find the preceding clean checkpoint via logs, file inspections, checksums, image digests, and runtime activity. Recover in an isolated environment, scan, and run business tests. Restoring into a system that still has the vulnerability can lead to re-infection.

### 14.3. When the KMS Key Is No Longer Usable

The backup bytes may be intact yet undecryptable. Investigate whether the key was disabled/deleted, IAM policy changes, region outages, key aliases/rotations, external key stores, and recovery plans. Never try to break encryption; coordinate with key owners, secret management, and backup operators per procedure. That is why restore drills must test **decrypt permissions and key availability**, not merely object listing.

### 14.4. When a Snapshot Is Deleted or Unavailable

Inspect **`VolumeSnapshotContent`**, `DeletionPolicy`, the actual backend snapshot ID, and the owning account/region. If the underlying snapshot was deleted, an old `VolumeSnapshot` YAML cannot regenerate data. Fall back to a backup from another source/failure domain or DR plan. Watch retention costs on `Retain` snapshots and maintain audited orphan-snapshot cleanup procedures.

## 15. Operational Checklist for Protecting Copies

### Design and Inventory

- [ ] List data sources, PVCs/volumes/databases/object stores, owners, and sensitivity levels.
- [ ] Define RPO/RTO, retention, legal hold, and maximum tolerable service downtime.
- [ ] Distinguish snapshots, replication, and offsite backups; maintain at least one copy independent of the primary failure domain.
- [ ] For databases, select a consistent process and appropriate WAL/binlog/transaction logs.
- [ ] Inventory Kubernetes resources, schemas, Secrets, configs, and image digests needed alongside data recovery.

### Permissions and Encryption

- [ ] Applications cannot read/delete the backup repository.
- [ ] Backup writer can only read required sources and write new copies; delete/retention rights are separated.
- [ ] Restore operator can only read/decrypt approved copies using a time-bound identity.
- [ ] KMS keys have an owner, policies, backup/recovery plans, and DR environment tests.
- [ ] Backups are transmitted over TLS and encrypted at rest appropriately; no secrets or passphrases in logs.
- [ ] Metadata/catalogs are also protected and stored separately from common attack paths.
- [ ] Appropriate immutable retention/offsite backups exist, with controlled object-lock admin permissions.

### Correctness and Recovery

- [ ] Backups record ID, timestamp, version, checksum, consistency mode, and completion status.
- [ ] Archive listing and integrity checks PASS before restoring.
- [ ] Restores target a new volume/database/namespace without overwriting the source.
- [ ] Data, permissions, schemas, application smoke tests, and logs are cross-checked.
- [ ] Restore drills are scheduled and actual RPO/RTO measured.
- [ ] When using CSI snapshots, driver, `VolumeSnapshotClass`, `readyToUse`, `DeletionPolicy`, and snapshot storage domain are known.
- [ ] Plans exist for rollback, cleaning up test copies, and revoking recovery permissions after drills.

### Operations and Incident Handling

- [ ] Backup schedules alert when no new copy arrives within RPO.
- [ ] Capacity, offsite copy status, KMS, integrity, and restore drills are monitored.
- [ ] Create/read/delete/export backup actions and retention/key policy changes are audited.
- [ ] Runbooks exist for ransomware, backup store loss, cluster outage, and lost decryption key access.
- [ ] Least-privilege negative tests are run with identities **disallowed from deleting** old copies.
- [ ] High-privilege retention/restore exceptions have an owner, expiry, and approval.

## 16. Synthesis Exercise and Acceptance Criteria

**Scenario:** An e-commerce service on Kubernetes runs PostgreSQL for transactions, object storage for invoices, and a PVC for temporary files. Currently the team only snapshots the PVC daily and stores one copy in the same storage account. CI has permission to delete all snapshots; the application ServiceAccount can read many Secrets. Business requires **30-minute RPO and 2-hour RTO**.

**Design a solution:**

1. Build a table of data to retain, distinguishing what can be rebuilt from images/Git vs. unique data.
2. Propose consistent PostgreSQL backups and WAL/PITR meeting the 30-minute RPO; explain measurement and testing.
3. Design object storage versioning/backups consistent with DB metadata; highlight mismatch risks.
4. Use snapshots for fast recovery and offsite/immutable backups against storage account loss.
5. Separate at least four roles: app, backup writer, retention admin, restore operator; specify required and forbidden IAM/KMS permissions.
6. Design a restore procedure into a staging namespace/cluster, verifying the app and proving the 2-hour RTO.
7. Write negative tests for "CI cannot delete immutable backups", "app cannot download backups", and "restored app does not send production requests".
8. Propose dashboards and alerts for last successful backup, offsite lag, restore drills, and key access.

### Acceptance Table

| Criterion | Required Evidence |
| --- | --- |
| Matches RPO/RTO | Schedule/architecture and restore drill metrics |
| Consistency | DB + object/PVC checkpoint and verification method |
| Independent backup | Location, privilege domain, and retention of offsite/immutable copy |
| Least privilege | IAM/RBAC/KMS matrix and negative test results |
| Data security | Encryption, audits, no secrets leaked in CI/logs |
| Restorable | Copy restored in a new environment, smoke test PASS |
| Tamper and deletion resistance | Checksums/signatures/manifests and deletion-blocking policies |
| Response readiness | Incident runbooks, key recovery, and rollback |

### Self-Check Questions

1. Why is a snapshot in the same storage backend not automatically a disaster-safe backup?
2. Does real-time replication stop accidental deletions from propagating to another region?
3. Why is running a **`tar`** job on an active PostgreSQL volume not a default consistent backup method?
4. Why does **`status.readyToUse: true`** on a Kubernetes `VolumeSnapshot` not prove the copy is stored offsite?
5. Should a backup writer role be allowed to **delete object versions** or **modify retention**? Why?
6. Why is storing a checksum in the same bucket with the archive under the same modify permissions insufficient against tampering?
7. What happens if a backup remains intact yet the KMS key is deleted or decrypt access is revoked?
8. In the Docker lab, why is restoring to **`lab008-restore`** better than extracting straight into the source volume?
9. Why is a single **`pg_dump -Fc`** file insufficient for per-minute PITR requirements?
10. When restoring into a test cluster, why must network egress be restricted and production Secrets/roles handled carefully?

## 17. Technical Sources and Key Takeaways

**Official references:**

- Docker — Volumes: https://docs.docker.com/engine/storage/volumes/
- Kubernetes — Volume Snapshots: https://kubernetes.io/docs/concepts/storage/volume-snapshots/
- Kubernetes — Persistent Volumes (restore PVC from snapshot): https://kubernetes.io/docs/concepts/storage/persistent-volumes/
- Kubernetes CSI — Snapshot & Restore: https://kubernetes-csi.github.io/docs/snapshot-restore-feature.html
- Velero — CSI snapshot support (check matching version): https://velero.io/docs/
- PostgreSQL — Backup and Restore: https://www.postgresql.org/docs/current/backup.html

**Key takeaways:**

- **Snapshots for fast recovery do not replace independent access-controlled backups.** If the shared storage account is lost or an admin role is compromised, snapshots can be impacted too.
- **RPO and RTO must be measured through restore drills**, not inferred from cron schedules or job-success messages.
- **Backup data is just as sensitive as original data**; apply least privilege, encryption, key management, immutable retention, and auditing.
- **Databases require consistency**, both internally and across external files/objects.
- **Restore only from verified copies into an isolated environment first**, checking integrity, permissions, schemas, application behavior, and rollback readiness.
- **A usable backup is one that can be decrypted and restored**, even when production and the original storage zone are unavailable.
