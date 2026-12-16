# Distinguishing Internal Snapshots from Independent Backups

Snapshots and backups can both help recover data to an earlier point in time, but they address different risks. An **internal snapshot** typically creates a point-in-time view within the same storage system or the same data management platform. An **independent backup** creates an additional copy of data that can survive and be restored when the source system, device, administrative account, or control plane fails.

A snapshot can be created very quickly and is convenient for rolling back after a faulty operation. However, if the snapshot resides on the same device, same storage account, or same administrative permissions as the original data, a destructive failure can wipe out both. Conversely, an independent backup can recover after source storage corruption, but requires time for transfer, verification, and restore.

Therefore, the two concepts should not be used interchangeably. A file-based persistent storage system in Java must define recovery objectives, the independence level of each copy, snapshot consistency, backup integrity, and how restores are tested.

This lesson falls within the scope of **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing persistent file storage in Java via `Path`, `Files`, record formats, and directory organization. The content focuses on distinguishing internal snapshots from independent backups, identifying failure domains, creating consistent copies, protecting manifests and checksums, organizing retention, and restoring verified data.

## 1. What failures do snapshots and backups protect against?

Start with the question: what kinds of incidents does the system need to recover from?

| Incident | Can an internal snapshot help? | Can an independent backup help? |
|---|---|---|
| Accidental user overwrite or deletion | Yes, if a snapshot prior to the operation still exists | Yes, if a backup prior to the operation is within retention |
| Application writes incorrect data | Can roll back to a valid snapshot | Can restore a valid backup |
| File corruption on the source volume | Possibly not, if the snapshot shares the same volume/failure domain | Yes, if the backup is in a different failure domain and has been verified |
| Device failure or volume loss | Usually not if the snapshot resides on that device | Yes, if the backup is independent of the device |
| Ransomware deletes or encrypts data | Possibly not if the attacker also deletes snapshots | Yes, if the backup is immutable/offline and credentials are separated |
| Storage admin account compromise | Snapshots in the same control plane can be deleted | A backup with a separate control plane/account can survive |
| Site-wide outage or physical disaster | On-site snapshots may be lost with the site | An offsite backup can recover |
| Logic bug existing before snapshot/backup | Both may contain the faulty data | Requires historical copies prior to when the bug was introduced/detected |

Snapshots typically optimize for creation speed and rollback. Independent backups typically optimize for surviving broader failures and retaining history according to retention policy. Neither type protects against every failure on its own.

## 2. What is an internal snapshot?

A snapshot is a representation of data state at a point in time or at a generation. Its implementation depends on the filesystem, volume manager, storage array, or storage platform.

Common mechanisms include:

- Copy-on-write snapshot: retains old blocks when source data is modified.
- Redirect-on-write snapshot: writes new blocks to another region while the snapshot keeps the old mapping.
- Filesystem snapshot: captures filesystem state using the filesystem's mechanism.
- Volume snapshot: captures a volume or block device.
- Application snapshot: the application creates an immutable generation, manifest, and separate set of artifacts.

Internal snapshots can be very useful for:
- Rolling back after a deployment or migration.
- Recovering recently modified files.
- Creating a consistent point before compaction.
- Reading data at one generation while a writer creates a new generation.
- Supporting backups by providing a stable read source.

However, a snapshot is only a recovery point if the metadata, mappings, and blocks it depends on remain accessible.

### 2.1. A snapshot can depend on the original data

A copy-on-write snapshot usually does not copy all data immediately at creation time. It may store mappings and retain old blocks when source blocks change. This makes snapshots fast and space-efficient, but the snapshot may depend on the same pool, controller, metadata, or device.

If the pool is completely lost, both the original volume and the snapshot can be lost. If an administrative account has permission to delete volumes and snapshots, a compromised credential can delete both.

Therefore, you must read the platform documentation to know where snapshots live, which components they depend on, and who has permission to delete them.

## 3. What is an independent backup?

An independent backup is a copy designed to survive when the source system or the source's administrative domain fails. "Independence" must be evaluated across multiple dimensions, not merely by whether the file is located in another directory.

The label "snapshot" or "backup" by itself does not determine independence. A snapshot copied to a separate vault with independent identity and retention can still be an independent copy. Conversely, a file named "backup" that resides on the same volume and under the same administrative permissions as the primary still shares the same failure domain.

Dimensions of independence include:

- **Device:** located on a different device or storage system.
- **Failure domain:** not in the same rack, zone, site, or region that could be affected by the same incident.
- **Account:** uses a separate account or project.
- **Control plane:** backup administration does not depend entirely on the source's control plane.
- **Credentials:** backup write/delete permissions do not share credentials with the source application.
- **Network:** backup can be isolated or only open connections on a schedule.
- **Retention:** keeps historical copies long enough and is not immediately overwritten.
- **Restorability:** has tested tools, keys, manifests, and recovery procedures.

For example, copying files from `data/current` to `data/backup` on the same volume only creates another file copy. It may help recover when the original file is accidentally overwritten, but it does not protect against volume failure or device loss.

Similarly, a replica on a different volume but within the same storage account and under the same admin permissions may still belong to a shared risk domain. An independent backup must be evaluated based on actual failure domains and control boundaries.

## 4. Comparing internal snapshots and independent backups

| Criterion | Internal snapshot | Independent backup |
|---|---|---|
| Primary goal | Fast rollback, point-in-time view | Recovery after loss/corruption of the source system |
| Creation speed | Usually fast | May take time to copy/stream |
| Storage space | May store only changed blocks | Usually requires separate space for the copy |
| Source dependency | May depend on the same pool/volume/control plane | Designed to be decoupled from the source |
| Survives source device loss | Uncertain | Yes, if the backup is in a different failure domain |
| Survives source credential compromise | Uncertain | Better if identity and delete permissions are independent |
| Retention | Usually short, for rollback | Can be longer according to policy |
| Recovery | Usually in-place rollback | May require provisioning a system and restoring |
| Verification | Check snapshot and revert capability | Check manifest, artifacts, and restore drills |
| Cost | May be low initially, grows with changed blocks | Separate transfer, storage, and management costs |

Snapshots and backups complement each other. A system can use a snapshot to quickly obtain a consistent source, then copy data from the snapshot to an independent backup.

## 5. Understand failure domains before claiming a backup is independent

A failure domain is the scope of components that can be affected together by a single incident or administrative permission.

For example:

~~~text
Application host
   |
   +---- Primary volume
   |        |
   |        +---- Internal snapshot
   |
   +---- Backup agent
             |
             +---- Separate storage account
                       |
                       +---- Immutable backup vault
                                  |
                                  +---- Separate admin identity
~~~

Questions to ask:
- Do the primary and the snapshot share the same device or storage pool?
- Does the backup share the same cloud account or administrative domain?
- Who can delete both the primary and the backup?
- Are backup credentials stored on the application host?
- Can ransomware that compromises the service account access the backup?
- Does the backup site depend on the same power, network, or physical location?
- Can backup encryption keys be recovered when the primary site is lost?

A copy in a different directory with the same write permissions is not enough to stop an attacker who has permission to delete both directories. An offsite copy that uses the same compromised account is also not guaranteed to be independent.

## 6. Snapshots do not automatically guarantee application consistency

A block-level or filesystem-level snapshot can produce a crash-consistent state: similar to the data remaining after a machine loses power abruptly. That is not necessarily equivalent to application-consistent.

For example, consider a file store consisting of:
- `records.dat`: record data.
- `index.dat`: index pointing to offsets in records.
- `manifest`: current generation.
- `journal.log`: transaction log.

If a snapshot is taken mid-update:
- `records.dat` may already contain new records.
- `index.dat` may still point to the old generation.
- `manifest` may not be committed yet.
- `journal` may contain an incomplete transaction.

Each individual file may be readable, but the set of files does not represent a logically consistent state.

### 6.1. Crash-consistent vs. application-consistent

| Level | Meaning | What is needed |
|---|---|---|
| Crash-consistent | Blocks are captured at a point according to snapshot semantics; the application may need journal recovery | Filesystem/storage snapshot and crash recovery procedure |
| Application-consistent | The application has finalized transactions or quiesced so that artifacts together represent a valid generation | Application hook, lock, checkpoint, or backup API |
| Transaction-consistent | The snapshot contains only committed transactions according to the application's protocol | Commit sequence, journal, and manifest with clear semantics |

Do not call a snapshot application-consistent without coordination with the application.

## 7. Creating consistent snapshots for a Java file store

A safe approach is to organize data into immutable generations:

~~~text
store/
  generations/
    g104/
      records.dat
      index.dat
      manifest
    g105-staging/
      records.dat.tmp
      index.dat.tmp
      manifest.tmp
  CURRENT
  journal.log
~~~

Procedure:
1. Finalize the high-water mark as the last committed sequence.
2. Ensure writers do not modify artifacts belonging to the generation being captured.
3. Force data and metadata according to the durability contract.
4. Finalize the manifest for the generation.
5. Publish the generation via a commit record or safely replaced pointer.
6. Snapshot/copy only committed artifacts referenced by the manifest.
7. Keep the old generation until the snapshot or backup completes.

If writers continue running, immutable generations can be used: the writer writes a new generation while the snapshot reader reads the old generation. This reduces writer pause time and provides a stable backup source.

### 7.1. Using locks or quiesce

Without immutable generations, a data-finalization protocol is needed:
- Pause writers.
- Acquire an exclusive lock or snapshot lock according to the protocol.
- Flush/force the required files.
- Write the checkpoint/manifest.
- Create the snapshot.
- Resume writers.

JVM locks only coordinate threads within a single process. If multiple processes write to the same store, `FileLock` or an inter-process coordination mechanism respected by all writers is required.

Do not copy a file while it is being written and assume the copy is a consistent snapshot.

## 8. The manifest is a backup's contract

A backup needs a manifest that describes exactly what the copy contains and how to verify/restore it.

Example:

~~~text
backupId: BKP-2026-12-09-0042
sourceGeneration: 105
schemaVersion: 3
formatVersion: 2
createdAt: 2026-12-09T02:00:00Z
consistency: APPLICATION_CONSISTENT
highWaterSequence: 880421
artifacts:
  - path: records.dat
    size: 104857600
    digestAlgorithm: SHA-256
    digest: 8a...
  - path: index.dat
    size: 8388608
    digestAlgorithm: SHA-256
    digest: 4c...
deletionLedgerWatermark: 241
encryptionKeyReference: backup-key-v7
state: COMMITTED
~~~

The manifest should contain:
- Backup ID and source generation.
- Schema/format version.
- Consistency level.
- High-water sequence or transaction ID.
- List of artifacts, sizes, and digests.
- Dependencies on full/incremental backups.
- Encryption metadata and key reference.
- Retention/immutability metadata.
- Deletion ledger watermark, if applicable.
- `PREPARED`/`COMMITTED` state.
- Tool or converter version required for restore.

Do not put secrets or plaintext keys in the manifest. The manifest must be verified and protected against unauthorized modification. If the manifest is altered, artifact digests can be replaced with new values to conceal corruption.

## 9. Full, incremental, and differential backups

Common strategies:

**Full backup:** copies the entire dataset needed for recovery at a point in time.

- Easy to understand and usually easier to restore.
- Consumes storage space and creation time.
- Can serve as the baseline for incremental backups.

**Incremental backup:** stores only changes since the most recent backup, which may be full or incremental.

- Saves time and space on each run.
- Restore requires the full baseline and the entire incremental chain in order.
- Losing one link can render the chain unrestorable.

**Differential backup:** stores changes since the most recent full backup.

- Restore typically requires the most recent full and the latest differential.
- Differentials can grow larger over time.
- Has fewer chain dependencies than pure incremental backups.

| Criterion | Full | Incremental | Differential |
|---|---|---|---|
| Data per run | All | Changes since previous milestone | Changes since full |
| Creation time | Higher | Usually low | Increases over time |
| Space per run | Large | Smaller | Grows over time |
| Restore | One full copy | Full + all required incrementals | Full + differential |
| Dependency risk | Low | Higher | Medium |
| Suitable for | Baseline, periodic milestones | Frequent backups | Balancing restore and storage |

An incremental backup is not independent if it lacks a baseline or part of the chain. Dependencies must be checked before expiring or deleting any generation.

## 10. A snapshot can be a backup source, not the final backup

Internal snapshots often help capture consistent data without halting the application for long. A workflow can be:

1. Finalize the application generation.
2. Create an internal snapshot.
3. Read artifacts from the snapshot.
4. Copy/stream to independent backup storage.
5. Verify sizes and digests at the destination.
6. Commit the backup manifest.
7. Verify that the backup can be read and restored.
8. Only then release the temporary snapshot according to retention.

The snapshot in step 2 stabilizes the read source. The backup in step 4 creates a copy in a different failure domain. Keeping only the snapshot from step 2 still risks losing data along with the source storage.

If the snapshot is copy-on-write and the source changes heavily during backup, snapshot space consumption can grow. Capacity must be monitored to avoid letting snapshots fill the pool and impact production.

## 11. Java: copying committed artifacts and verifying digests

The example below illustrates copying an immutable artifact from a snapshot to a backup staging directory, then comparing SHA-256 digests.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 is not available", ex);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream in = Files.newInputStream(path)) {
        int count;
        while ((count = in.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return digest.digest();
}

static void copyAndVerify(Path committedSource, Path backupStaging)
        throws IOException {

    if (!Files.isRegularFile(committedSource)) {
        throw new IOException("Backup source is not a regular file");
    }

    byte[] sourceDigest = sha256(committedSource);
    Files.copy(
        committedSource,
        backupStaging,
        StandardCopyOption.REPLACE_EXISTING
    );

    byte[] backupDigest = sha256(backupStaging);
    byte[] sourceAfterCopy = sha256(committedSource);

    if (!MessageDigest.isEqual(sourceDigest, sourceAfterCopy)
            || !MessageDigest.isEqual(sourceDigest, backupDigest)) {
        throw new IOException("Backup digest mismatch");
    }
}
~~~

This example is only suitable when `committedSource` is an immutable artifact or is protected from writers throughout copying and hashing. If the source changes between steps, `sourceDigest` and `backupDigest` may reflect different points in time. Use a stable snapshot or an immutable generation.

The code snippet also does not commit an entire backup. A production system needs to:
- Create a unique staging directory for the backup ID.
- Copy all artifacts listed in the manifest.
- Verify sizes, digests, and metadata.
- Write the final manifest.
- Force data according to the durability contract.
- Publish the backup generation via a commit marker or manifest state.
- Only then mark the backup as successful.

Forcing a file does not necessarily make directory entries or renames durable on all filesystems. If the system must survive power loss immediately after publication, determine how to sync directory metadata according to the deployment platform; Java NIO does not have a single portable directory sync mechanism that applies uniformly to every provider.

`Files.copy` does not create a consistent snapshot across multiple changing files. It only copies each file according to provider semantics.

## 12. Protecting backups from modification and deletion

An independent backup needs protection for both data and administrative permissions.

Measures include:
- A dedicated backup account that does not share credentials with the application.
- Backup write permissions scoped to the job or service identity.
- After commit, transition the backup to immutable mode if supported by the platform.
- Use retention lock/WORM according to policy.
- Separate backup creation permissions from backup deletion permissions.
- MFA and approval for purge operations.
- Alerts on bulk deletion operations or retention changes.
- Do not store backup credentials in plaintext configuration files on the source machine.
- Restrict network paths and mount backup storage only when needed.
- Verify restore permissions without granting delete permissions to the same principal unless necessary.

An immutable backup does not mean no one can delete it under any circumstances. Understand retention bypass permissions, high-level admin privileges, lock durations, and legal hold handling procedures.

## 13. Offline, offsite, and air-gapped backups

These terms have distinct meanings:

- **Offsite:** the backup is in a different physical location or failure domain.
- **Offline:** the backup is not continuously connected such that the source system can write to or delete it directly.
- **Air-gapped:** has a strict connectivity boundary with no routine network access path from the source environment.
- **Immutable:** the backup cannot be modified or deleted during the lock period under policy.

An offsite backup that remains mounted read-write from the application host can still be compromised and deleted by ransomware. An offline backup reduces direct-access risk, but requires appropriate update, inventory, and restore procedures.

Do not use these terms as synonyms. Document explicitly whether isolation is enforced via network, identity, hardware, or operational procedures.

### 13.1. The 3-2-1-1-0 rule

A common mnemonic for backup strategy is:

- **3 copies of data:** the production copy and at least two backup copies.
- **2 types of media or storage systems:** reduces dependence on a single technology.
- **1 offsite copy:** isolated from incidents at the primary site.
- **1 offline or immutable copy:** reduces the chance of an attacker using production permissions to delete backups.
- **0 undetected errors:** achieved through integrity checks and restore drills, not just checking job status.

This is a design guideline, not a formula that automatically guarantees safety. Tailor it to the system's RPO/RTO, cost, retention, and threat model.

## 14. Backup encryption and key management

Backups typically contain the entire dataset, so they must be encrypted both in transit and at rest.

Requirements:
- TLS or equivalent protective channel in transit.
- Encryption at rest using an organization-approved algorithm and configuration.
- Dedicated keys or an appropriate key hierarchy for backups.
- Key reference in the manifest, never raw key material.
- KMS access permissions separated from backup object read permissions if needed.
- Planned key rotation so older backups remain restorable.
- Key backup/escrow according to the disaster recovery policy.
- Auditing of decryption and export operations.

A backup cannot be restored if the decryption key is lost. Conversely, anyone holding both the backup object and the key can read the data even if the primary is locked. Both sides must be protected.

Crypto-erasure can render ciphertext undecryptable when the right key is destroyed, but it is only valid if all copies of the key, escrows, and recovery packages are controlled. Do not treat removing a key reference from the manifest as destroying the key.

## 15. Retention and backup lifecycle

Retention must be sufficient to:
- Detect late-appearing logic bugs.
- Recover after corruption has been replicated.
- Restore accidentally deleted data.
- Meet RPO/RTO and retention obligations.
- Maintain at least some independent backups beyond the duration of an incident.

A policy might specify:
- Internal snapshots retained for a few hours or days.
- Daily backups retained on a weekly cycle.
- Weekly/monthly backups retained longer.
- Certain immutable/offline copies retained per special requirements.

This is only an example structure. Actual retention periods must be based on business needs, cost, legal requirements, and corruption detection time.

Do not delete an old backup if it is a dependency of a still-needed incremental chain. Upon expiration, handle dependencies and shared blobs according to the manifest/reference graph.

## 16. RPO and RTO

Two objectives commonly used to design backups:

- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, usually expressed as the time between the recovery point and the incident.
- **RTO (Recovery Time Objective):** the target time to restore the service to a usable level.

Examples:
- RPO of 15 minutes: the system needs a backup/replication point recent enough to lose no more than roughly 15 minutes of data under the defined measurement method.
- RTO of 2 hours: the restore, verify, and service-opening procedure must complete within roughly 2 hours.

Snapshots every 5 minutes do not automatically guarantee a 5-minute RPO if they are inconsistent or in the same failure domain. Daily backups cannot meet a 15-minute RPO without appropriate log shipping or incremental backups.

RTO must include:
- Infrastructure provisioning.
- Retrieving backups and keys.
- Restoring the full/incremental chain.
- Replaying the journal.
- Rebuilding indexes.
- Verifying integrity.
- Applying the deletion ledger.
- Cutover and smoke testing.

## 17. Restore is more than copying files back

Restore is the process of reconstructing a usable state. Copying files back to the target directory is only one step.

Recommended procedure:

1. Select a backup generation matching the RPO and incident.
2. Verify the manifest, dependencies, and retention.
3. Prepare an isolated restore environment.
4. Retrieve decryption keys from a trusted source.
5. Restore the full baseline.
6. Apply incrementals/differentials in the exact order.
7. Check the size and digest of every artifact.
8. Read the manifest/schema and check version compatibility.
9. Replay the journal or transaction log up to the high-water mark.
10. Rebuild indexes and derived data if needed.
11. Apply any deletion ledger/tombstones newer than the backup.
12. Check counts, digests, references, and business invariants.
13. Run smoke tests with the expected reader/writer version.
14. Publish the generation only after all mandatory checks pass.

Do not restore directly over production before checking. Use staging to prevent faulty data or incompatible backups from becoming the live serving state.

## 18. Verifying backups before you need them

A successful backup job does not mean the backup is restorable. Multi-layer verification is needed:

- All artifacts in the manifest exist.
- Sizes match.
- Digests match.
- The manifest is in the `COMMITTED` state.
- The dependency chain is complete.
- Key references remain available.
- Schema and format versions have a compatible reader.
- The backup has not been unintentionally modified.
- A test restore can parse and open the data.
- Critical invariants still hold.

Lightweight verification can be performed after each backup, along with periodic restore drills on a copy. Do not merely read the manifest and treat that as proof.

### 18.1. Checksums and authenticity

SHA-256 helps detect unexpected modifications when the expected digest is protected. However, if an attacker can modify both the artifact and the manifest, they can compute a new digest and replace the manifest.

To protect the manifest:
- Store the manifest in a separate permission domain or immutable storage.
- Sign the manifest with a protected private key.
- Or use a MAC with a key not stored alongside the backup.
- Audit all manifest modification operations.
- Keep an original copy of the manifest in an independent location.

Checksums protect integrity by digest; signatures/MACs add proof of origin and tamper resistance while the key remains secure.

## 19. Snapshot rollback and backup restore are different

Snapshot rollback typically reverts a volume or generation to an earlier point on the same system. It can be fast, but it can:
- Overwrite valid data created after the snapshot.
- Restore logic bugs that already existed before the snapshot.
- Restore deleted files without restoring external metadata.
- Fail to address storage or control-plane corruption.
- Fail to meet requirements to fail over to another site.

Backup restore can recover to a different system or failure domain, but usually takes longer and requires full dependency verification.

Before rolling back:
- Identify the exact generation to revert to.
- Assess whether newer transactions will be lost.
- Have a copy of the current state for investigation.
- Verify that the bug that triggered the rollback has been eliminated.
- Determine how to replay valid transactions after the snapshot if needed.

Do not use rollback as an arbitrary undo operation without knowing the scope of data affected.

## 20. Java: verifying an artifact list against a manifest

A validator can iterate through declared artifacts, verifying file existence, size, and digest. The example below assumes the manifest has already been parsed and relative paths are validated.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.List;

final class Artifact {
    final String relativePath;
    final long expectedSize;
    final byte[] expectedDigest;

    Artifact(String relativePath, long expectedSize, byte[] expectedDigest) {
        this.relativePath = relativePath;
        this.expectedSize = expectedSize;
        this.expectedDigest = expectedDigest.clone();
    }
}

static void verifyArtifacts(
        Path backupRoot, List<Artifact> artifacts) throws IOException {

    Path root = backupRoot.toAbsolutePath().normalize();
    if (Files.isSymbolicLink(root)
            || !Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Backup root is not a trusted directory");
    }

    for (Artifact artifact : artifacts) {
        Path relative = Path.of(artifact.relativePath);
        if (relative.isAbsolute()) {
            throw new IOException("Manifest contains an absolute path");
        }
        for (Path component : relative) {
            if (component.toString().equals("..")) {
                throw new IOException("Manifest contains path traversal");
            }
        }

        Path file = root.resolve(relative).normalize();
        if (!file.startsWith(root)) {
            throw new IOException("Manifest path escapes backup root");
        }
        Path current = root;
        for (Path component : root.relativize(file)) {
            current = current.resolve(component);
            if (Files.isSymbolicLink(current)) {
                throw new IOException("Artifact path contains a symbolic link");
            }
        }
        if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Missing artifact: " + artifact.relativePath);
        }
        if (Files.size(file) != artifact.expectedSize) {
            throw new IOException("Size mismatch: " + artifact.relativePath);
        }

        byte[] actual = sha256(file);
        if (!MessageDigest.isEqual(actual, artifact.expectedDigest)) {
            throw new IOException("Digest mismatch: " + artifact.relativePath);
        }
    }
}
~~~

This example uses `Path.of`, available since Java 11. The symbolic link check above is a defensive layer for providers that expose symlinks via the standard API; junctions/reparse points and mount points have platform-specific semantics. Protect the backup root against concurrent modification and verify the manifest before using its paths. If an attacker could alter directories during verification, isolate write permissions or use safe relative-handle provider APIs.

Do not allow an untrusted manifest to supply absolute paths or parent traversal components. Do not follow symlinks outside the backup root. When strong race-condition protection is required, use relative directory handles or appropriate provider mechanisms while protecting directory write permissions.

## 21. Restore drill testing

A restore drill is a measured recovery exercise with recorded results. It verifies people, processes, access permissions, keys, and tools together.

A drill should:
- Select a representative backup generation.
- Use an isolated environment.
- Retrieve credentials and keys using the disaster recovery procedure.
- Restore the full and incremental chain.
- Replay the journal/deletion ledger.
- Verify digests, counts, and business invariants.
- Start the application in verification mode.
- Measure actual RTO.
- Determine data loss compared to RPO.
- Record blockers and remediation actions.

Multiple types of drills can be performed:
- File-level restore of a single artifact.
- Record-level recovery if supported by the format.
- Full store restore.
- Site-level disaster recovery.
- Restore after a ransomware simulation.
- Restoring an old backup with a different schema version.
- Restoring with a tombstone/deletion ledger newer than the backup.

One successful restore on a small backup does not prove the system can restore production volumes within RTO.

## 22. Common mistakes when using snapshots instead of backups

- Snapshot resides on the same volume and is lost when the volume fails.
- Snapshot and primary share the same admin credentials.
- Ransomware has permission to delete snapshots.
- Snapshot is taken mid-way through a multi-file transaction.
- Copying open files without a snapshot or lock.
- Snapshot retains old blocks until the pool fills up.
- Snapshot retention is shorter than the bug detection time.
- Snapshot revert is never tested.
- Keeping only the latest snapshot, so logic bugs get replicated into it.
- Having no offsite or immutable backup copy.

## 23. Common mistakes in backup and restore

- Backup job exits with code 0 but artifacts are missing.
- Manifest is not saved or lacks digests.
- Digests and manifest reside in the same place where both can be altered.
- An incremental chain is missing a link.
- Backup is encrypted, but the key cannot be recovered.
- Backup credentials are stored on the source host.
- Online backup is continuously writable from production.
- Restore does not replay the journal or deletion ledger.
- Restore ignores schema/format versions.
- Index is rebuilt without reconciling against source data.
- Provisioning and verification time are omitted from RTO.
- Never testing an actual backup restore.
- Expiring a backup while shared blobs still have references.
- Restoring directly over production before checking.

## 24. Snapshot and backup design checklist

**Internal snapshot**
- Identify which device, pool, and control plane the snapshot resides on.
- Know which blocks/mappings the snapshot depends on.
- Establish application consistency or explicitly note crash-consistent only.
- Tie snapshots to a generation/high-water mark.
- Have retention and capacity monitoring.
- Test rollback and determine how newer data will be affected.

**Independent backup**
- Have a separate failure domain from the primary.
- Separate identities, credentials, and delete permissions.
- Maintain offsite, offline, or immutable copies matching the threat model.
- Record generation, artifacts, sizes, digests, versions, and dependencies in the manifest.
- Have encryption and a key recovery procedure.
- Manage retention and backup chains.
- Conduct restore drills with actual RPO/RTO measurements.
- Restore to staging and verify before publishing.

## 25. Principles to uphold in source code

- Internal snapshots and independent backups are two distinct layers of protection.
- A snapshot on the same volume or control plane is insufficient against total source loss.
- Independent backups must separate failure domains, identities, and delete permissions.
- Snapshots must have an explicit consistency level and generation.
- Do not copy changing files and call the result a consistent snapshot.
- Use a manifest to list artifacts, schema, sequence, sizes, and digests.
- Full/incremental/differential backups must have a dependency graph and restore order.
- Protect the manifest with separate permissions, immutable storage, or a signature/MAC.
- Keep backup credentials and encryption keys outside the compromise boundary of the source host.
- Do not treat a successful backup job as proof of a successful restore.
- Restore into staging, verify integrity and business invariants before publishing.
- Replay the journal and deletion ledger according to the exact watermark.
- Measure RPO/RTO via restore drills, not just backup schedules.
- Monitor snapshot capacity and backup retention.
- Test device failure, credential compromise, missing incrementals, and unavailable keys.

Internal snapshots enable fast rollbacks and provide a stable point-in-time view, but may share a failure domain with the original data. Independent backups add survivability when the source volume, site, account, or control plane suffers an incident. A reliable strategy typically uses a snapshot to capture consistent data, transfers artifacts to an independent backup, verifies the manifest/digests, and periodically practices restores. Only when a copy has been verified and can be restored within RPO/RTO targets does the system have real evidence of recoverability.
