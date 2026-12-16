# Avoiding Accidental Deletion When Cleanup Runs Concurrently with Writes

In file-based storage systems, cleanup often runs in the background to remove temporary files, old generations, merged log segments, or unreferenced snapshots. Meanwhile, writers may create new files, publish new manifests, or update the current pointer; readers may still be using older generations. If a cleaner decides what to delete from a directory scan and executes deletions later, the state may have already changed before the delete runs.

A classic race: the cleaner sees `data-42.bin` is unreferenced by the current manifest and marks it for deletion. A writer then reuses the exact name `data-42.bin` for a new generation and publishes the manifest. The cleaner proceeds down its stale list and deletes the file the writer just published. The bug lies in the gap between checking and deleting, combined with filename reuse.

A safe design clearly establishes which files are referenced, which readers still use old files, when a generation is truly retired, and who is authorized to transition a file to deletion. Use immutable generation names, manifests with explicit commit points, reader pins/leases or epochs, shared metadata locks, and a crash-resumable quarantine-then-delete workflow.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file storage in Java via `Path`, `Files`, record formats, and directory organization. File lifecycles must coordinate with atomic writes, inter-process locking, integrity checks, backups, and recovery so cleanup never destroys data being published by writers or used by readers.

After this lesson, learners will be able to:

- Explain race conditions among writers, readers, and cleanup workers.
- Distinguish files being written, published files, retired files, and files eligible for deletion.
- Use immutable generation IDs to avoid filename reuse.
- Identify authoritative metadata sources and publish commit points.
- Protect readers using pins, leases, or epoch-based reclamation.
- Coordinate writers and cleaners via an inter-process lock protocol.
- Re-check deletion conditions right before moving files to quarantine.
- Avoid path traversal, symbolic-link races, and TOCTOU.
- Design idempotent cleanup recoverable after crashes.
- Test interleavings across writing, publishing, reading, and deleting.

## 1. A Typical Race Condition

Suppose the store contains:

    CURRENT
    manifests/manifest-104.json
    data/generation-104.bin
    data/generation-103.bin

The cleaner reads manifest 104, sees generation 103 is no longer current, and puts file 103 on the deletion list. Before the cleaner deletes it, a reader starts reading generation 103 under a pinned snapshot, or a backup job uses that file. If the cleaner deletes immediately, the reader/backup can fail.

An even more dangerous race:

1. Cleaner checks filename X and finds it unreferenced.
2. Writer creates a new file reusing name X.
3. Writer publishes a manifest pointing to X.
4. Cleaner calls `delete(X)` based on the stale check.

The result is deletion of a live active file. An earlier check no longer proves state at deletion time.

## 2. Actors Affecting the File Lifecycle

| Actor | Operations | Risk without a protocol |
| --- | --- | --- |
| Writer | Create temp file, write, force, publish manifest/pointer | Staging file deleted by cleaner |
| Reader | Open generation and read multiple related files | Old file deleted mid-read |
| Cleaner | Scan, select candidates, quarantine, delete | Mistakenly deletes active or reader-pinned files |
| Backup | Read snapshots/segments over an interval | Backup chain missing files |
| Recovery | Read journals, manifests, and temp files after crash | Recovery evidence cleaned prematurely |
| Compactor/merger | Create new generation then retire old segments | Old segments deleted before commit |

Any actor can modify or depend on the same file set. Cleanup must therefore obey the storage protocol rather than being a loop of `Files.list()` and `Files.delete()`.

## 3. State Model of a File

A file can pass through these states:

    WRITING
      |
      v
    PREPARED
      |
      v
    COMMITTED / REFERENCED
      |
      v
    RETIRED
      |
      v
    ELIGIBLE
      |
      v
    QUARANTINED
      |
      v
    DELETED

- `WRITING`: writer is creating the file; contents may be incomplete.
- `PREPARED`: written per format, not yet published.
- `COMMITTED/REFERENCED`: manifest or pointer has published the file.
- `RETIRED`: a new generation replaced this file, though readers/backups may still use it.
- `ELIGIBLE`: no references, reader pins, or retention dependencies remain.
- `QUARANTINED`: moved out of the active namespace and eligible to proceed with deletion.
- `DELETED`: file deleted and cleanup state recorded.

Never collapse `RETIRED` into `ELIGIBLE`. A file no longer pointed to by `CURRENT` may still be needed by old readers, incremental backups, recovery, or legal holds.

## 4. Use Immutable Generation Names, Never Reuse Names

Whenever a writer creates new data, allocate a unique generation ID:

    data/gen-000104-7f31.bin
    data/gen-000105-a902.bin

Never overwrite a published generation and never reuse the name of a deleted file. Writers write to separate staging names, finish contents, force and validate, and then publish metadata pointing to the new generation.

Immutable names solve a major piece of the race: once the cleaner picks generation 104, a writer cannot silently turn that exact path into generation 105. Candidates retain a stable identity throughout their lifecycle.

Generation IDs should be unique within the store, not based on low-resolution timestamps. Combine a monotonically increasing sequence with a random suffix. Sequences must be allocated under a lock or CAS mechanism so concurrent writers do not mint identical values.

## 5. The Manifest Is the Source of Truth for Referenced Files

Do not infer active files solely from names, modification times, or alphabetical order. Use manifests or authoritative metadata to list generations, segments, and dependencies.

Manifests should record:

- Store ID and manifest generation/version.
- Immutable file ID and relative path.
- Size, checksum, and format version.
- State: prepared, committed, or retired.
- Parent/child generations or dependencies.
- Applied LSN/checkpoint if log-related.
- Publish timestamp and retention metadata.

Cleaners must determine candidates from committed manifests. A file absent from manifests might be an actively written temp file or an orphan needing investigation; never assume it is deletable by default.

## 6. Writer Commit Points Must Be Explicit

A typical publish workflow:

1. Allocate a new generation ID.
2. Write data to a staging file with a unique name.
3. Force the file per durability contract.
4. Re-read or validate checksums/record framing.
5. Write the new manifest to a temp file.
6. Force the manifest.
7. Atomically replace `CURRENT` or commit pointer per protocol.
8. Treat the new generation as active only after the commit point.

Before publish, the new file is `PREPARED`, and the cleaner must not delete it while the writer holds a valid lease/lock. After the commit point, the old generation becomes `RETIRED` but is not necessarily eligible for deletion.

If the filesystem does not support atomic replace as required, the writer must use an alternative designed pointer/journal protocol. Never substitute a regular move and assume the commit point remains atomic.

## 7. Writers and Cleaners Must Share Metadata Locks

To avoid acting on stale metadata, writers and cleaners must coordinate via a shared lock protocol. For example:

- Writers acquire an exclusive metadata lock when allocating IDs, updating manifests, and publishing pointers.
- Readers acquire a brief lock to read `CURRENT` and register a pin on the generation.
- Cleaners acquire the lock to read authoritative state, verify pins/leases, and move candidates into quarantine.

Locks must enforce consistent semantics across all processes. `ReentrantLock` coordinates threads only within one JVM; it offers no protection against other processes. Use `FileChannel.lock()` or another inter-process mechanism, verifying filesystem semantics and ensuring all participants follow the same protocol.

Do not hold metadata locks across long copy/serialization operations when immutable state can be captured quickly and processed outside the lock. However, releasing the lock is safe only when the writer writes a new snapshot or immutable generation.

## 8. FileLock Does Not Replace a Protocol

`FileLock` helps coordinate processes on a lock file, yet:

- Locks are generally advisory on many systems.
- Processes ignoring the protocol can still modify files.
- `OverlappingFileLockException` can occur when the same JVM requests overlapping lock regions.
- Semantics on NFS/SMB or other providers may differ from local filesystems.
- Locking a data file directly may fail or misbehave when files are renamed/replaced.

Use a stable lock file inside a metadata directory, never deleting/recreating the lock file while other processes might hold handles to the old inode/file object. Deleting a lock file to "release the lock" can cause two different lock objects to coexist under the same name.

## 9. Readers Must Pin Generations Before Opening Files

Readers may still use an old generation after writers publish a newer generation. Cleaners must know about them.

A safe pin workflow:

1. Reader acquires metadata lock.
2. Reads committed `CURRENT`/manifest.
3. Registers a pin or lease for the chosen generation.
4. Releases metadata lock.
5. Opens and reads files belonging to that generation.
6. Closes handles/mappings and releases the pin in `finally`.

Cleaners use the same metadata lock when checking pins and transitioning candidates. This eliminates any window between a reader choosing a generation and the cleaner concluding the generation has no remaining users.

If a reader opens files first and registers a pin afterward, the cleaner could delete files in between. Pin-before-open is a mandatory part of the protocol.

## 10. Pinning Readers with Reference Counts

Reference counts track how many readers use a generation:

    generation 104:
      activeReaders: 3

When a reader starts, increment the count; when it ends, decrement it. Cleaners consider a generation only when count reaches 0.

Reference counting is simple but requires crash handling:

- A process dying before decrementing leaves a permanently positive count.
- Incrementing and crashing before opening files leaks pins.
- Multiple processes updating counts require atomicity and locking.
- Corrupted counters can cause premature deletion if decremented wrongly.

Never use an in-RAM counter inside one JVM to make deletion decisions for data shared across multiple processes. If using durable reference counts, add owner IDs, leases/heartbeats, and crash reconciliation.

## 11. Leases and Heartbeats for Long-Lived Readers

Leases record that a reader holds permission to use a generation for an interval, renewable periodically.

A lease may include:

- Store/generation ID.
- Reader/process ID and instance nonce.
- Start timestamp.
- Expiration deadline.
- Heartbeat sequence.
- Host/boot identity if needed to detect process restarts.

Cleaners consider a lease expired only after passing both the deadline and the policy grace period. Readers must renew before expiry; if renewal fails, readers must stop accessing the generation or transition to a safe state.

Wall-clock leases face clock skew or clock adjustments. Add generous grace periods, use suitable time sources, and never compare monotonic timestamps across different processes/machines without a shared clock domain.

## 12. Epoch-Based Reclamation

An epoch is a monotonically increasing sequence tied to generation publications. Readers register the epoch when starting a read. When an old generation retires at epoch E, the cleaner may reclaim it only when no active reader exists at an epoch that could still reference that data.

Example:

| Reader | Pinned epoch |
| --- | ---: |
| Reader A | 104 |
| Reader B | 105 |
| Reader C | 108 |

Generation 103 retired at epoch 106. Readers A and B might still need old generations depending on snapshot rules; Reader C started after epoch 106 and sees only newer generations. Cleaners must apply the defined epoch policy to compute the min active epoch rather than comparing numbers arbitrarily.

Epoch-based reclamation works well when readers reliably register and release epochs. Across processes, epoch metadata must be durably shared or leased. Reader crashes must be handled as potentially stale pins.

## 13. Do Not Rely Solely on File Modification Time

Heuristics like "delete all `.tmp` files older than 10 minutes" invite races:

- Writers may take longer than 10 minutes writing large files.
- Processes may pause due to GC or I/O stalls.
- Timestamp resolution and semantics vary.
- File copies/restores may preserve or shift timestamps.
- System clocks can drift.

File age should only select candidates for inspection. Before deleting, still verify no writer lease/lock exists, no manifest references it, no reader pins remain, and the grace period has passed.

## 14. Separating Staging, Active, and Trash Namespaces

Organize directories clearly:

    store/
      staging/
      generations/
      manifests/
      trash/
      locks/
      CURRENT

- `staging`: files being created or prepared.
- `generations`: published data or data pinned by readers.
- `manifests`: commit and dependency metadata.
- `trash`: revalidated candidates moved out of the active namespace.
- `locks`: stable lock files and lease metadata.

Never scan every file under root and delete by suffix. Each namespace has its own lifecycle and rules. `staging` checks owners/leases; `generations` check manifests and pins; `trash` can be deleted after verifying quarantine records.

## 15. Two Stages: Mark Then Sweep

Safe cleanup typically separates into:

**Mark:** identify candidates based on manifests, generations, retention, and reader pins. Record candidates with file ID, generation, size, and checksum if needed.

**Sweep:** immediately before deleting, acquire lock, re-read authoritative metadata, verify the candidate remains retired with no new dependencies/pins, and move the file into quarantine.

Never execute a stale mark candidate list while skipping revalidation. Metadata can change between phases. If a candidate is no longer eligible, skip it and wait for a later cycle.

## 16. Revalidate Immediately Before Quarantining

Before moving a file:

1. Acquire the exclusive metadata lock.
2. Read the latest manifest/pointer.
3. Verify the generation is no longer referenced.
4. Verify no valid reader pins/leases remain.
5. Verify no backup/recovery dependencies or retention holds apply.
6. Verify path and file identity still match the marked candidate.
7. Persist cleanup intent/tombstone.
8. Move the file to a unique quarantine name on the same filesystem if atomic move is supported.
9. Persist quarantine state per protocol.
10. Release the lock; delete quarantine contents in a separate stage.

If any step cannot be verified, do not delete. Skipping one extra file is safer than accidentally deleting an active file.

## 17. Quarantine Before Deletion

Quarantine separates the "no longer used" decision from physical deletion. Files move to a unique name in `trash` without `REPLACE_EXISTING`, accompanied by a record describing:

- Original file ID/path.
- Quarantine ID/path.
- Generation and manifest version at decision time.
- Timestamp and cleanup worker.
- Retirement reason.
- Checksum/size if verification is needed.

Move only when source and trash share a filesystem and the provider supports the required atomic move. If unsupported, stop or use a dedicated copy/verify/commit protocol; never silently assume a non-atomic move is atomic.

After quarantine, new readers no longer pick the file via active manifests. Existing readers with pins must already be protected prior to quarantine. Physical deletion can run outside the lock once the quarantine record is committed and no actor is permitted to open that file.

Renames/moves mutate directory entries. If the durability contract requires quarantine state to survive power loss, synchronize file metadata and parent directories per filesystem semantics. Java offers no guaranteed portable API to fsync directories on all providers; verify the concrete implementation and never claim stronger durability than the platform provides.

## 18. Path Validation and Symbolic Links

Because cleanup is destructive, path validation must be strict:

- Accept only manifest-generated relative paths.
- Resolve under the configured storage root.
- Reject path traversal like `../`.
- Never follow symbolic links during tree traversal unless explicitly allowed by policy.
- Check attributes with `LinkOption.NOFOLLOW_LINKS`.
- Never delete root, parents, or empty paths caused by normalization mistakes.
- Reject unexpected file types.

`Path.normalize()` normalizes only path string components; it does not prove the actual target sits inside the root when symlinks exist. Checking `startsWith(root)` on normalized paths also does not prevent TOCTOU if an attacker can swap symlinks or directories between check and delete.

## 19. TOCTOU and File Identity

TOCTOU is a race between checking a path and using that path. For example, a cleaner checks that file X is a regular file, and an attacker swaps X for a symlink before delete or before opening a child directory.

Mitigations:

- Prohibit untrusted users from writing or swapping directories inside storage root.
- Use immutable unique filenames.
- Hold metadata locks during revalidation and quarantine.
- Use `NOFOLLOW_LINKS` when reading attributes.
- Check `fileKey` if supported by the provider, without treating `fileKey` as an absolute portable identity.
- Use `SecureDirectoryStream` when supported to perform operations relative to an opened directory handle.
- Restrict privileges of the cleanup process.

`SecureDirectoryStream` is not supported on every provider. If safe primitives are unavailable and directories can be concurrently modified by attackers, isolate write permissions or disable automated cleanup in that region.

## 20. Java: Traversing Candidates Without Following Symbolic Links

`Files.walkFileTree()` does not follow symbolic links unless `FOLLOW_LINKS` is passed. A `FileVisitor` can classify files:

    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) throws IOException {

            if (attrs.isSymbolicLink()) {
                recordSkippedLink(file);
                return FileVisitResult.CONTINUE;
            }

            if (attrs.isRegularFile()) {
                inspectCandidate(file, attrs);
            }
            return FileVisitResult.CONTINUE;
        }
    });

This is only inventory/marking. Never delete directly inside `visitFile` based on one pass. Cleaners must feed candidates through revalidation under metadata locks against the latest manifest.

If the visitor sees a file changed between reading attributes and handling it, re-check file identity before quarantining. Never trust stale `BasicFileAttributes` as proof a path hasn't changed.

## 21. Java: Verifying Paths Under the Storage Root

A basic lexical check:

    static Path resolveUnderRoot(Path root, String relative)
            throws IOException {
        Path normalizedRoot = root.toAbsolutePath().normalize();
        if (relative == null || relative.trim().isEmpty()) {
            throw new IOException("Empty cleanup path");
        }
        Path supplied = Paths.get(relative);
        if (supplied.isAbsolute()) {
            throw new IOException("Only relative paths are accepted");
        }
        Path candidate = normalizedRoot.resolve(supplied).normalize();

        if (candidate.equals(normalizedRoot)
                || !candidate.startsWith(normalizedRoot)) {
            throw new IOException("Invalid cleanup path");
        }
        return candidate;
    }

This function prevents only lexical path traversal. It does not prevent symbolic-link races or prove the filesystem target remains under the root. Production cleanup requires permission-protected roots, no-follow checks, and safe directory-relative operations where supported.

In real code, validate relative path format and file IDs before resolving; never accept absolute paths from untrusted data.

## 22. Java: Deleting Files and Handling Failures

For a quarantined and revalidated candidate file:

    static boolean deleteQuarantinedFile(Path path) throws IOException {
        try {
            return Files.deleteIfExists(path);
        } catch (AccessDeniedException e) {
            recordDeleteDeferred(path, "access-denied");
            return false;
        } catch (DirectoryNotEmptyException e) {
            recordDeleteDeferred(path, "directory-not-empty");
            return false;
        }
    }

Deletion can fail due to open files, permissions, antivirus/indexers, read-only filesystems, or I/O errors. Never retry infinitely in a tight loop. Record failures, apply backoff, and try later.

For directories, traverse and delete bottom-up after verifying the entire subtree sits inside quarantine. Never run recursive deletion on unverified paths or paths that might contain out-of-store data.

## 23. Open Files and OS Differences

On some Unix systems, unlinking an open file removes the directory entry while processes holding file descriptors continue reading/writing the underlying file object. On Windows, deleting/renaming open files depends on sharing modes and is often denied.

Do not design cleanup around those differences. Readers may still need file paths to open additional files in the same generation. Always use pins/leases and wait for readers to complete per protocol before quarantining.

With memory-mapped files, closing `FileChannel` does not necessarily unmap `MappedByteBuffer` immediately. Live mappings keep resources held and can block deletes/renames on some platforms. Readers must hold pins until mappings are no longer used; legacy `MappedByteBuffer` lacks portable deterministic unmapping.

## 24. Temporary Files Are Not Automatically Orphans

Files ending in `.tmp`, `.part`, or `.staging` might still be actively written. Never delete merely because names look temporary or old.

To identify staging orphans:

- Each writer uses a unique staging ID.
- Record owner/process instance and operation ID in metadata where needed.
- Writers hold locks/leases throughout preparation.
- Cleaners verify leases have expired and no valid locks remain.
- Verify files are not referenced by manifests/pointers.
- Quarantine before deleting.

If a process crashes, staging files may be recovery evidence. Policies must define which files can resume, which must be discarded, and when they may be deleted after recovery completes.

## 25. Backups and Recovery Are Cleanup Dependencies

Non-current generations can still be the source of:

- Latest full backup.
- Unmerged incremental backups.
- WAL replay needed for recovery.
- Snapshots currently being verified or restored.
- Lagging replication streams.

Backup manifests should explicitly record dependencies on generations/segments. Cleaners delete only when dependencies expire or are replaced by verified newer backups/checkpoints.

Never delete log segments just because a new snapshot published if that snapshot hasn't been forced/validated or doesn't cover the applied position. Recovery protocols must confirm checkpoints and log ranges before retiring segments.

## 26. Cleanup Must Be Idempotent and Crash-Resilient

A cleanup worker can crash after:

- Writing cleanup intent before moving.
- Moving the file to trash before recording state.
- Recording quarantine state before deleting.
- Deleting the file before updating completion metadata.

Design so subsequent runs can determine state:

| Observed state | Action on retry |
| --- | --- |
| Intent exists, source remains | Revalidate then move or cancel intent |
| Source gone, quarantine remains | Continue deleting quarantine |
| Both source and quarantine gone | Mark complete after verification |
| Source re-published | Do not delete; log conflict and investigate |
| Unclear metadata or checksum mismatch | Stop, preserve file for investigation |

Idempotence means re-running causes no new destructive side effects once an operation completed. Never treat `NoSuchFileException` as absolute success without verifying candidate ID and metadata state.

## 27. Tombstones and Cleanup Journals

A tombstone or cleanup journal records retirement/deletion intent:

    cleanupId: cleanup-8c21
    generationId: gen-104
    sourcePath: generations/gen-104.bin
    quarantinePath: trash/cleanup-8c21.bin
    manifestVersion: 108
    state: QUARANTINED

Records need sequences/versions and checksums or integrity protections. Write intent before moving; after moving, record the new state per durability protocol. On restart, recovery reads the journal and reconciles source/quarantine to resume safely.

Do not delete tombstones immediately once physical files disappear. Retain tombstones long enough to prevent old files from being recreated or backups/restores from inadvertently resurrecting retired generations.

## 28. Retention and Grace Periods

A grace period is the delay between retiring a generation and eligibility for cleanup. It lets finishing readers/backups complete and reduces timing sensitivity.

Grace periods must account for:

- Longest supported read duration.
- Duration backups or snapshots may hold dependencies.
- Lease TTL and heartbeat interval.
- Replication lag duration.
- Allowed recovery/rollback window.
- Clock skew margins if leases use wall clocks.

Grace periods are an additional guard, not a substitute for pins/leases or dependency checks. If readers can run unbounded, waiting a fixed interval is never safe by itself.

## 29. Rate Limiting and Cleanup Prioritization

Cleanup running too fast can compete for I/O with primary workloads. Cleanup running too slow can fill disks and block writers from committing new generations.

Monitor:

- Candidate bytes and pending file counts.
- Bytes deleted per second.
- Quarantined file count.
- Trash/staging space usage.
- Free space reserve.
- Age of cleanup backlog.
- Foreground p95/p99 latency.
- Delete retries and failures.

Cap worker counts, bytes/sec, and files per batch. When free space runs low, raise cleanup priority only after verifying candidates; never bypass safety checks for emergency space reclamation.

## 30. Testing Interleavings Among Writers, Readers, and Cleaners

Build tests using barriers to force specific execution orders:

1. Cleaner marks candidate; writer publishes new generation; cleaner revalidates.
2. Reader pins old generation; writer publishes new generation; cleaner runs.
3. Reader prepares to pin while cleaner acquires metadata lock.
4. Writer writes staging; cleaner scans temp files.
5. Cleaner moves file to quarantine; process crashes before recording journal state.
6. Cleaner deletes file; process crashes before marking `DONE`.
7. Backup pins segment; merge retires segment; cleanup attempts deletion.
8. Symlink or directory entry changes between inventory and revalidation.

Every test must prove:

- No file referenced by active manifests is deleted.
- Pinned readers can complete.
- Staging files of writers with valid leases are preserved.
- Re-published candidates or candidates with new dependencies are not deleted.
- Crash retries never delete wrong files.
- Files outside the storage root remain untouched.

## 31. Fault Injection and Post-Restart Verification

Inject crashes after every durability boundary:

- After forcing cleanup intent.
- After moving to quarantine.
- After directory metadata sync if required by platform protocol.
- After updating journal state.
- After physical deletion.
- Before/after marking `DONE`.

After restarting, re-run recovery/cleanup and verify:

- `CURRENT` and manifests still point to valid generations.
- No referenced files are lost.
- Quarantined candidates finish processing.
- Tombstones are not dropped prematurely.
- No new files are deleted due to reused paths.
- Disk usage and cleanup backlogs update accurately.

Run against deployment filesystems. Atomic move, locking, open-file deletion, and directory entry durability differ across local filesystems, Windows, Linux, NFS, and SMB.

## 32. Operational Metrics and Logging

Structured logs should include:

- Cleanup ID and worker/process instance.
- Candidate generation/file ID.
- Manifest versions used at mark and revalidation.
- Reader pin/lease count or min active epoch.
- Reason candidate was eligible or retained.
- Normalized source and quarantine paths.
- File size/`fileKey` if supported by provider.
- Timestamps for intent, quarantine, delete, and retries.
- Exception category and retry count.

Useful metrics:

- `cleanup_candidates_total`
- `cleanup_quarantined_total`
- `cleanup_deleted_bytes_total`
- `cleanup_deferred_total` by reason
- `cleanup_retry_total`
- `cleanup_duration_seconds`
- `cleanup_lock_wait_seconds`
- `reader_pin_age_seconds`
- `retired_generation_bytes`
- `trash_bytes`

Never log file contents or sensitive data. Use generation IDs and checksums for correlation instead of dumping payloads.

## 33. Lock Ordering and Avoiding Deadlocks

When systems use metadata locks, reader lease locks, and per-generation locks, every actor must follow the same lock acquisition order. For example:

    metadata lock
        -> generation lease metadata
            -> per-generation operation lock

Never let a writer acquire a generation lock and wait for the metadata lock while the cleaner holds the metadata lock and waits for the generation lock. That wait cycle causes deadlocks.

Practical rules:

- Publish a system-wide lock order enforced across writers, readers, backups, mergers, and cleaners.
- When multiple locks of the same kind are needed, acquire in stable generation ID order.
- Hold metadata locks briefly for checks, pins, commits, or quarantines.
- Never perform checksums, large copies, or recursive deletes while holding the metadata lock.
- If waiting on I/O or retries, release locks and restart from revalidation.
- Set timeouts and record lock wait times; timeouts never justify skipping safety checks.

If operations must drop locks between stages, use state machines and intent journals so the next pass re-verifies conditions. Never hold locks indefinitely just to avoid implementing a recovery protocol.

## 34. Checklist Before Deleting a File

- [ ] Candidate has an immutable file ID/generation.
- [ ] Candidate is no longer in any committed authoritative manifest.
- [ ] Writer no longer holds a valid staging lease or lock.
- [ ] No reader pins/leases/epochs could still need the file.
- [ ] Backup, replication, and recovery have no remaining dependencies.
- [ ] Retention and legal/operational holds have expired.
- [ ] Metadata is re-read right before quarantining.
- [ ] Path sits under the storage root and satisfies symlink policies.
- [ ] File identity still matches the marked candidate.
- [ ] Moving to quarantine meets atomicity requirements.
- [ ] Cleanup journal/tombstone allows retries after crashes.
- [ ] Deletion is rate-limited, retried with backoff, and logged.
- [ ] Post-cleanup manifests/current and invariants remain valid.

Avoiding accidental deletion during concurrent cleanup and writes requires an explicit lifecycle protocol. Writers publish immutable generations only after commit points; readers pin generations before opening; cleaners mark candidates then revalidate under metadata locks, verify all dependencies, and quarantine before deleting. With cleanup journals, idempotent retries, and interleaving/fault-injection testing, systems can reclaim old files while protecting active data and recovery artifacts.
