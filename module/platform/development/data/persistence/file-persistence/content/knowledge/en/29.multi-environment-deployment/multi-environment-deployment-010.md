# Establishing a Procedure for Migrating Data Directories Between Machines

Migrating a file store's data directory from a source machine to a target machine is a high-risk operational change. A complete file copy taken while a writer is active can capture a manifest from one instant, a WAL from another, and indexes lagging behind records. The target machine may boot successfully yet read missing transactions, overwrite generations, or permit two writers to run concurrently.

The migration procedure must guarantee an identifiable point of consistency, transfer all required data and metadata, verify bytes and structure on the target machine, and only then transfer write ownership. Compatibility across runtimes, formats, filesystems, permissions, paths, locks, and dependencies must be evaluated. The source must remain intact and fenced after cutover to enable controlled rollback.

This lesson belongs to module `DATA_PERSISTENCE_FILE_PERSISTENCE`: designing persistent file-based storage in Java via `Path`, `Files`, record formats, and directory organization. Migration must preserve guarantees for atomic writes, `force`/`fsync`, inter-process locks, integrity validation, crash recovery, backups, and testing in the target environment.

After this lesson, learners can:

- Inventory all store files and dependencies.
- Evaluate compatibility between source and target machines.
- Choose an appropriate offline or online migration procedure.
- Produce consistent snapshots and identify recovery points.
- Copy data by manifest, checksum, and relative path.
- Preserve permissions, ACLs, symbolic links, and required attributes.
- Verify formats, sequences, WALs, manifests, and invariants on the target machine.
- Cut over with fencing so only one writer is active.
- Define rollback plans before and after the target accepts writes.
- Rehearse, monitor, and complete migrations with full auditing.

## 1. Why Can't You Simply Copy the Directory While the Application Runs?

A file store can consist of many interdependent components:

- Data files or immutable generations.
- `CURRENT`/pointers and manifests.
- WAL or journal segments.
- Checkpoints and snapshots.
- Rebuildable or mandatory indexes.
- Checksums, version metadata, and encryption metadata.
- Backup catalogs or recovery metadata.

Copying files one by one while the application mutates them can leave the target copy representing no valid committed state. For example, the manifest may point to a new generation whose data files were not completely copied yet.

A successful file copy proves only that byte transfer completed. It does not prove the file set is transactionally consistent.

## 2. Defining Migration Scope

Before scheduling, document:

- Store ID and current root directory.
- Source and target machines/VMs/containers.
- OS, JDK, filesystem, and mount types on both sides.
- Current size, growth rate, and file count.
- Processes with read/write permissions.
- Which files are authoritative data and which are rebuildable.
- Most recent backup and restore rehearsal results.
- Downtime, RPO, and RTO targets.
- Owners responsible for source, target, network, and application.

Do not infer scope from directory names. Identify the store root from active deployment configuration and verify via the internal store ID/manifest.

## 3. Choosing Offline vs. Online Migration

| Approach | How it works | Suitable when |
| --- | --- | --- |
| Offline | Stop all writers, create a consistent snapshot, copy, and verify | A downtime window is available |
| Online | Copy background snapshot, stream WAL/change log, fence writer, then apply tail | Downtime must be minimized and log protocol supports it |

Offline migration is usually easier to verify because the source stays stationary during the copy. Online migration is safe only if the system has consistent snapshotting, continuous logging, reconcilable sequences, and an explicit fence point.

Never turn a live running copy into an ad-hoc online migration. Without a reliable WAL/change stream, choose offline.

## 4. Checking Compatibility Between Source and Target Machines

Build a compatibility matrix before migrating:

| Item | Source | Target | Condition |
| --- | --- | --- | --- |
| Application version | Running | Planned | Target can read current format |
| JDK/runtime | Version and vendor | Version and vendor | Compatible APIs/codecs/crypto |
| Format version | Major/minor | Reader supported | No unknown required features |
| OS/architecture | Source platform | Target platform | No native layout dependency |
| Filesystem | Type/mount | Type/mount | Supports mandatory capabilities |
| Path semantics | Case/Unicode/length | Case/Unicode/length | No collisions or truncation |
| Permissions | Owner/ACL/mode | Owner/ACL/mode | Target service account has right permissions |
| Encryption | Key ID/provider | Key ID/provider | Keys and decryption access present |
| Locking | `FileLock`/lease | `FileLock`/lease | Protocol supported |

Do not treat identical OSes as sufficient compatibility. Two volumes on the same machine can have different filesystems and mount options.

## 5. Checking Format and Application Versions

Before migration:

1. Read format major/minor versions from manifests/headers.
2. Identify the application version currently writing.
3. Identify the target version that will read and write.
4. Check the codec compatibility matrix.
5. Verify whether a format migration is mandatory.
6. Run validators using the exact runtime planned for the target or staging.

Do not upgrade formats during a byte-preserving copy. If a format change is needed, treat it as a separate migration step: read source, write a new generation, validate output, and keep source for rollback.

## 6. Checking Filesystem Capabilities

Capabilities that can affect migration:

- Atomic move/replace.
- File locking.
- Forcing file data and metadata.
- POSIX attributes or Windows ACLs.
- Symbolic links and hard links.
- Case sensitivity.
- Unicode filename behavior.
- File size and path length limits.
- Sparse files, quotas, and inode capacity.

Test on the actual target volume. `Files.move` with `ATOMIC_MOVE` may be unsupported; `FileLock` on network filesystems can differ from local semantics; `force` does not guarantee directory entry durability across all providers.

If a mandatory capability is unsupported by the target, halt migration or adopt another tested deployment design.

## 7. Inventorying the Data Directory

Build a reconcilable inventory:

| Field | Meaning |
| --- | --- |
| Relative path | Path relative to the store root |
| Entry type | Regular file, directory, symlink |
| Size | Logical byte size |
| Digest | SHA-256 or policy digest |
| Format/version | If the file is formatted |
| Generation/sequence | Relationship to commit state |
| Attributes | Permissions/ACLs and attributes to preserve |
| Classification | Required, rebuildable, temporary, retired |

The inventory must be captured from a consistent snapshot or after writers have stopped. Generating an inventory while the store is still changing can leave the inventory out of sync with copied bytes.

## 8. Classifying Files Before Copying

Not every file in a directory plays the same role:

- Required: manifests, active generations, WAL ranges needed for recovery.
- Rebuildable: caches or indexes reconstructible from authoritative sources.
- Temporary: uncommitted staging files.
- Retired: old generations that may still have reader/backup dependencies.
- Operational: lock files, pid files, heartbeats, or local runtime markers.

Do not blindly skip every file ending in `.tmp`, nor blindly copy every pid/lock file to the target machine. Rules must come from the store protocol. Operational files usually need regeneration via the target's startup procedure, whereas committed data must be preserved.

If any file's purpose is unknown, mark it `UNKNOWN` and investigate before excluding it from migration.

## 9. Estimating Capacity and Transfer Planning

Estimate:

- Total logical size and physical usage.
- Staging capacity.
- Pre-migration backup capacity.
- WAL volume generated during an online copy window.
- Temporary space for verification/decryption/decompression.
- Reserve for compaction or recovery.

The target must have enough space for data, metadata, and expected growth. `FileStore.getUsableSpace()` is only a point-in-time snapshot; quotas and inodes can limit capacity before free bytes run out.

Do not begin copying if target capacity barely equals source size. Leave headroom for staging, checksumming, restoration, and normal post-cutover operation.

## 10. Preparing the Target Machine Before Transfer

Prepare:

- Create mounts/volumes and a separate staging directory.
- Create service accounts or confirm the application execution account.
- Apply ACLs/modes/ownership per policy.
- Install compatible JDK and application versions.
- Configure encryption key access.
- Configure monitoring, log paths, and backup destinations.
- Test filesystem capabilities.
- Verify network, DNS, and system time.

Do not allow the target service to auto-open the store in write mode while data is being copied. The target must stay disabled or read-only until cutover is approved.

## 11. Pre-Migration Backups

Before changing storage locations:

1. Verify the latest backup includes manifests and checksums.
2. Verify the backup contains all required snapshot/WAL dependencies.
3. Perform a restore rehearsal in an isolated environment.
4. Record recovery point, actual RPO, and restore duration.
5. Keep backups on storage independent of both source and target.

Copying the source directory onto the same volume is not an independent backup against volume failure. Backups must occupy a separate failure domain per operational requirements.

## 12. Preparing the Maintenance Window and Downtime Notices

Runbooks should record:

- Freeze start time.
- Expected service stop duration.
- Copy and verification duration.
- Cutover decision-maker.
- Abort criteria.
- Time when the source becomes read-only.
- User/consumer notification plan.

Estimate durations via rehearsals on similar data sizes. Never commit to downtime windows based solely on theoretical network bandwidth.

## 13. Offline Procedure: Freezing Writers

Before snapshotting:

1. Switch the application to read-only or maintenance mode.
2. Stop accepting write/mutation requests.
3. Stop schedulers, batch jobs, compaction, and cleanup.
4. Stop all auxiliary workers/processes with write privileges.
5. Verify no active writers remain.
6. Flush application buffers and force files per the durability contract.
7. Complete checkpoints if required by the protocol.
8. Record the final commit sequence.

Checking only the main process is insufficient. Check cron jobs, sidecars, admin tools, and any other hosts that can access the same store.

## 14. Creating a Consistent Snapshot

The snapshot must represent a consistent logical state:

- `CURRENT` and manifests.
- Generations referenced by manifests.
- Corresponding checkpoints.
- Required WAL segments after the checkpoint.
- Required indexes or metadata.
- Encryption metadata and dependencies.

If the store uses immutable generations and commit pointers, you can pin the committed generation and snapshot the related file set. If using filesystem snapshots, ensure writers are stopped or snapshot barriers are supported.

Record snapshot ID, store ID, generation, sequence, and timestamp. Never use timestamps as the sole basis for selecting a recovery point.

## 15. Force and Close All Handles Before Copying

Before stopping the source:

- Force files/channels per protocol.
- Ensure manifests/pointers are committed.
- Close channels, streams, and locks.
- Wait for background flushes to finish.
- Confirm writer processes have exited.

`FileChannel.force(true)` requests flushing file content and metadata per Java/provider contracts, though directory entries and power-loss semantics remain platform-dependent. If the durability contract requires directory syncs or storage-level snapshots, verify those capabilities separately.

Never copy while channels are actively writing or `MappedByteBuffer` instances have not been handled per the application lifecycle.

## 16. Copying to Staging on the Target Machine

Never copy directly into the active directory. Use a fresh staging path:

    target-root/
      .migration-staging-<migration-id>/
      active/

Copy according to the inventory and relative paths. Create directories first, then copy files in dependency order if required by protocol. Every target file must be newly created or written into empty staging to avoid mixing remnants from prior attempts.

Do not follow symlinks outside policy. For symbolic links, verify targets and recreate links if supported on the target; never silently materialize symlinks into regular file copies.

## 17. Byte-Preserving Copies

When the goal is relocating the store intact, copy raw bytes:

- Do not parse and re-serialize.
- Do not alter newlines or encodings.
- Do not rename files automatically.
- Do not normalize filenames across OSes without an explicit migration mapping.
- Do not modify headers/versions during the copy.

If format conversion is needed, perform it after making a safe copy using a dedicated format migration workflow. Separating byte copies from semantic conversions keeps source/destination checksums directly comparable.

## 18. Java: Copying Files in Chunks and Forcing Destination

Simple example for stable regular files:

    static void copyFile(Path source, Path target) throws IOException {
        try (FileChannel in = FileChannel.open(
                    source, StandardOpenOption.READ);
             FileChannel out = FileChannel.open(
                    target,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {

            ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
            while (true) {
                buffer.clear();
                int read = in.read(buffer);
                if (read < 0) {
                    break;
                }
                if (read == 0) {
                    throw new IOException("Source channel made no progress");
                }
                buffer.flip();
                while (buffer.hasRemaining()) {
                    int written = out.write(buffer);
                    if (written == 0) {
                        throw new IOException("Target channel made no progress");
                    }
                }
            }
            out.force(true);
        }
    }

This is a condensed example for blocking `FileChannel` and a frozen source. Production code should enforce file size limits, compute digests while copying, handle retries/zero-progress per policy, preserve required attributes, and verify file sizes/digests afterward. Never use this snippet to copy symlinks or actively changing files.

## 19. Java: Streaming SHA-256 Calculation

Read files in chunks to avoid holding entire contents in RAM:

    static byte[] sha256(Path path) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }

        try (InputStream in = Files.newInputStream(path)) {
            byte[] buffer = new byte[1024 * 1024];
            int count;
            while ((count = in.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        return digest.digest();
    }

Compute digests on source and destination from a stable snapshot and compare. SHA-256 verifies two byte streams match with negligible collision probability; it does not authenticate origin if an attacker could alter both files and manifests.

## 20. Migration Manifests

Generate a manifest for each migration:

| Field | Meaning |
| --- | --- |
| Migration ID | Identifier of the migration run |
| Store ID | Logical store |
| Source/target identity | Machine, volume, or mount |
| Snapshot ID | Consistent snapshot point |
| Generation/sequence | Commit point |
| Relative path | File inside store root |
| Entry type | File/directory/symlink |
| Size | Logical size |
| Digest | SHA-256 or policy digest |
| Attributes | Permissions/ACLs to preserve |
| Format version | File version |
| Result | Copied/verified/failed |

Manifests must be built from the snapshot inventory and stored in an independent, trusted location for comparison. If manifests cross untrusted networks, sign or authenticate them per threat model.

## 21. Verifying Source and Destination

After copying, check:

- File and directory counts.
- Relative path of every entry.
- Entry types.
- File sizes.
- Per-file digests.
- Generation, sequence, and manifest.
- Symlink targets per policy.
- Critical attributes.

Never compare only total directory size. Two completely different file sets can share the same total byte count.

For large files, hash in chunks or with bounded parallelism. Ensure the source does not change during hashing; if the source stays active, hashes do not represent a consistent snapshot.

## 22. Path Mapping Across Two Operating Systems

Manifest paths should be relative paths in a defined format, never absolute paths from the source machine.

When resolving on the target machine:

    Path root = targetRoot.toAbsolutePath().normalize();
    Path resolved = root.resolve(relativePath).normalize();
    if (!resolved.startsWith(root)) {
        throw new IOException("Path escapes store root");
    }

This is a basic lexical check. If manifests are untrusted or the storage root can change concurrently, address symlinks/TOCTOU and use safe directory-relative operations when supported by the provider.

Never concatenate paths manually with `/` or `\`. Use `Path.resolve()` and validate providers.

## 23. Case Sensitivity and Unicode Filenames

A source machine might permit both `Data.bin` and `data.bin`, whereas the target is case-insensitive. Unicode normalization can likewise cause two visually identical names to collide.

Before copying:

- Check collisions under target semantics.
- Check reserved names and illegal characters.
- Check component lengths and total path lengths.
- Define Unicode normalization policy.
- Build an explicit mapping if renames are required.

Never silently rename files during a byte-preserving copy. If mapping is necessary, persist a mapping manifest and update all referencing metadata in a separate format migration step.

## 24. Permissions, Ownership, and ACLs

Permissions on the source may not transfer verbatim to the target:

- POSIX numeric UID/GID may differ.
- Windows SIDs/ACLs may not exist on the new machine.
- Directory inheritance may yield different effective permissions.
- Mount options may override mode bits.
- The target service account may differ from the source account.

Define target permissions by role rather than blindly copying numeric UIDs/GIDs. For example: service account has read/write on data, operators have metadata read, backup agents have read access, and other users have no access.

Apply ACLs/modes in staging, then test operations under the actual target service account. Never loosen permissions broadly just to "make the app work".

## 25. Symbolic Links, Hard Links, and Sparse Files

Filesystems can differ in:

- Symlink support and link creation privileges.
- Hard link support.
- Sparse file allocation.
- File attribute views.
- Windows reparse points.

Inventories must distinguish links from regular files using `NOFOLLOW_LINKS`. Never follow symlinks pointing outside the root. Hard links can split into two independent copies; if link identity/counts matter, design a dedicated migration strategy.

Sparse files have large logical sizes with small physical allocations. Ordinary copying can inflate destination blocks to full logical size. Estimate capacity by physical allocation and verify post-copy if workloads rely on sparse storage.

## 26. Locks and Runtime Metadata

OS file locks are not records to be copied. When source processes stop and channels close, OS locks are typically released per provider semantics. Lock files or lease metadata may remain on disk.

Procedure:

- Fence all source writers.
- Record owner/epoch and lease state.
- Do not delete lock files arbitrarily.
- Never copy old pid files to the target and treat processes as alive.
- Initialize the lock protocol on the target with a new epoch/fencing token.
- Confirm only one writer can commit.

If the system uses distributed leases, transfer ownership via the control plane and enforce fencing at commit boundaries; copying directories does not transfer lease ownership.

## 27. Encryption Keys and Secrets

Files may be encrypted with keys bound to hosts, user profiles, TPMs, keystores, or secret managers. Copying ciphertext to the target does not guarantee the target can decrypt it.

Before cutover:

- Identify key IDs and algorithms.
- Verify keys exist in the target trust domain.
- Verify service account permissions to read keys.
- Test decryption/verification in staging.
- Keep secrets outside the data directory if required by design.
- Never log keys or sensitive plaintext into manifests/logs.

Do not rotate keys simultaneously with migration unless planned separately. If rotation is required, document decrypt/re-encrypt steps and maintain rollback capability.

## 28. Online Migration: Snapshot Plus Log Tail

Online migration requires a protocol with identifiable start and end points:

1. Create a consistent snapshot at sequence `S`.
2. Copy the snapshot to target staging.
3. While copying, the source continues writing and recording WAL/change logs.
4. Track logs from `S+1` up to the current sequence.
5. Prepare the target and verify the snapshot.
6. Pause write requests and fence the source writer.
7. Record the final sequence `F`.
8. Transfer and replay logs `S+1..F` completely.
9. Verify target applied sequence equals `F`.
10. Switch routing and open the target writer with a new epoch.

If any WAL segment is missing or sequences are discontinuous, do not cut over. Fall back to another snapshot or switch to offline migration.

## 29. No Arbitrary Dual-Writes

Letting source and target both accept writes can cause:

- Records appearing on only one side.
- Divergent sequences.
- Conflicting IDs issued independently on both sides.
- Transactions committing on one side while timing out on the other.
- Retries creating duplicates.

Dual-writing is valid only with an explicit replication protocol, conflict resolution, idempotency, and consistency model. For standard migrations, maintain a single authoritative writer at all times.

## 30. Cutover and Fencing

Cutover transfers write ownership:

1. Close the writer gate on the source.
2. Verify no writers remain on the source.
3. Complete log tail catch-up to the final sequence.
4. Verify target manifest, checksums, and invariants.
5. Issue a new fencing token/epoch to the target.
6. Update configuration/routing so clients use the target.
7. Start the target in read-only mode first.
8. Run read and dependency smoke tests.
9. Open a canary writer.
10. Monitor commits, `force`, WAL, and read-backs.
11. Gradually ramp write traffic as canary passes.

Never reopen the source for writes once the target has accepted writes without reversing and syncing new changes.

## 31. Java: Verifying Target Before Starting

A preflight check can verify:

    static void verifyTarget(Path root) throws IOException {
        Path normalized = root.toAbsolutePath().normalize();
        if (!Files.isDirectory(
                normalized, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Invalid target root");
        }

        FileStore store = Files.getFileStore(normalized);
        if (store.getUsableSpace() < REQUIRED_FREE_BYTES) {
            throw new IOException("Target has insufficient space");
        }

        if (!Files.isReadable(normalized)
                || !Files.isWritable(normalized)) {
            throw new IOException("Service account lacks permissions");
        }
    }

This is only preflight. `isWritable` does not guarantee subsequent writes succeed; run create/write/force/delete probes on a staging file under the exact service account and still handle runtime `IOException`.

## 32. Validating Format and Invariants on the Target

After copying:

- Read headers/versions using the exact application codec.
- Validate all record framing and checksums.
- Reconcile record counts and sequences.
- Verify `CURRENT`/manifest points to the right generation.
- Verify checkpoints and WAL chains.
- Verify indexes and references.
- Verify schemas and business invariants.
- Test-read critical records.

Do not treat process startup or directory listing success as sufficient validation. Run validators on target staging before cutover.

## 33. Rollback Before Target Accepts Writes

If the target has received zero commits:

1. Close the target writer gate.
2. Preserve target staging for investigation.
3. Switch routing back to the source.
4. Verify the source remains at the final sequence with no new writers.
5. Reopen the source under a valid epoch.
6. Record rollback reason and evidence.

Because the source did not change after the snapshot/final fence, rollback is straightforward. Still verify source locks, mounts, and permissions before reopening.

## 34. Rollback After Target Accepts Writes

Once the target commits new data, the source is stale. Never simply switch routing back to the source, as post-cutover commits would be lost.

Options:

- Roll forward with a fix on the target.
- Replicate/replay logs from target back to source.
- Snapshot the new target state and restore onto another machine.
- Accept bounded data loss per a business-approved RPO decision.

Any post-write rollback requires reconciliation and an approved recovery point. Never run both sides concurrently and merge files manually.

## 35. Keeping Source Read-Only After Cutover

Keep the source fenced/read-only during the observation window:

- Do not run cleanup or compaction on the source.
- Prevent clients from falling back to the source automatically.
- Retain manifests, inventories, and digests of the migration snapshot.
- Monitor whether any stale process attempts writes against the source.
- Retire the source only after fresh target backups and restore tests pass.

The source serves as rollback evidence, not an active replica without a replication protocol.

## 36. Rehearsing Migration

Before the real cutover, rehearse with data close to production size and shape:

- Measure inventory, copy, digest, and validation timings.
- Check path collisions and permissions.
- Test source/target filesystem capabilities.
- Inject network drops mid-copy.
- Inject disk-full conditions in target staging.
- Kill processes at cutover boundaries.
- Test WAL tail gaps and replay retries.
- Test rollback before and after target writes.

Record actual times, sizes, and errors. Rehearsals must cover restore/cutover, not just raw copy throughput.

## 37. Failure Handling During Transfer

| Incident | Action |
| --- | --- |
| Network disconnect | Keep uncommitted staging, resume per manifest/chunk if supported |
| Target disk full | Stop copying, do not publish; resolve capacity and retry |
| Digest mismatch | Flag bad file, recopy from stable snapshot |
| Source changed | Abort that inventory/copy; take a fresh snapshot |
| Permission denied | Fix ACLs per policy; never broaden permissions |
| Path collision | Stop and resolve explicit mapping |
| Missing WAL segment | Do not cut over; retrieve logs or take a fresh snapshot |
| Target validation failure | Keep source authoritative and investigate target |

Never transition migration state to `COMPLETE` when only a subset of files has been copied.

## 38. Migration State Machine and Idempotency

Track states explicitly:

    PLANNED
      -> PREFLIGHT_PASSED
      -> SOURCE_FROZEN
      -> SNAPSHOT_READY
      -> COPYING
      -> COPIED
      -> VERIFIED
      -> CUTOVER_READY
      -> TARGET_ACTIVE
      -> COMPLETED

Each transition records migration ID, actor, timestamp, snapshot ID, and evidence. Retries must reuse the same migration ID and verify already-copied files rather than overwriting active data of unknown provenance.

Never roll states backward by deleting manifests. Start a new attempt or transition to `FAILED`/`ABORTED` per protocol.

## 39. Post-Migration Monitoring

During the observation window, monitor:

- Read/write success rates and latencies.
- `force`/close errors.
- Lock waits and fencing rejections.
- WAL growth and archive lag.
- Free space, inodes, and quotas.
- Checksum/integrity alerts.
- Record counts, sequences, and business reconciliation.
- Backup age and restore readiness.
- CPU, memory, and I/O throughput.
- Error rates by client/host.

Compare against the pre-migration baseline. A target may function yet run slower due to different filesystems, caching, or networking; observe under real load before retiring the source.

## 40. Offline Migration Runbook

1. Generate a migration ID and approve the maintenance window.
2. Verify compatibility matrix and target capacity.
3. Verify backups and restore rehearsal.
4. Prepare target staging, accounts, keys, and monitoring.
5. Transition source to maintenance/read-only.
6. Stop all writers and background jobs.
7. `force`/close handles and record final sequence.
8. Create a consistent snapshot and inventory.
9. Copy by relative path into target staging.
10. Compute/compare digests, sizes, entry types, and attributes.
11. Validate format, manifests, WAL, and business invariants.
12. Issue a new epoch and execute cutover.
13. Start target read-only and run smoke tests.
14. Open canary writes, monitor, and ramp traffic.
15. Keep source fenced and complete auditing.

If any mandatory validation fails, halt in staging and keep the source authoritative.

## 41. Completion Checklist

- [ ] Store ID and source/target identities verified.
- [ ] Application/JDK/format compatibility confirmed.
- [ ] Filesystem capabilities and path semantics checked.
- [ ] Target has sufficient capacity, quota, and inodes.
- [ ] Independent backup and restore rehearsal passed.
- [ ] All source writers stopped/fenced.
- [ ] Snapshot has explicit generation and sequence.
- [ ] Inventory covers files, directories, links, and attributes.
- [ ] Byte-preserving copy completed into staging.
- [ ] Source/target digests and sizes match.
- [ ] Manifest and WAL/checkpoint chains valid.
- [ ] Target ACLs/ownership/service account verified.
- [ ] Encryption keys and dependencies ready.
- [ ] Target validators and business invariants pass.
- [ ] New fencing token and writer gate operational.
- [ ] Canary write/read-back/force passed.
- [ ] Pre- and post-write rollback plans defined.
- [ ] Source kept read-only during observation window.
- [ ] Monitoring, backups, and incident records updated.

Migrating a data directory between machines is a state migration, not merely a file copy. Establish a consistent snapshot, verify environment compatibility, transfer bytes by inventory, verify digests and invariants in staging, and transfer write ownership via fencing and canary rollout. Keep the source read-only until the target stabilizes; if the target has accepted commits, any rollback must synchronize or reconcile new changes rather than blindly reverting to the stale source.
