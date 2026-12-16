# Preserving Corruption Evidence Before Repairing

When an application detects corrupted file data, the first instinct is often to run recovery, delete temp files, truncate logs, or restore a backup. Those actions can destroy evidence needed to diagnose the root cause and pick the right recovery strategy. Before repairing anything, preserve the discovered state untouched: data files, journal/WAL, log segments, snapshots, manifests, the `CURRENT` pointer, temp files, filesystem metadata, and environment details.

The goal of evidence preservation is to establish a trustworthy record of what existed at the time of the incident, prove the collected copy was not accidentally altered, and allow testing recovery on separate working copies. Original files or source storage images remain intact so you can re-examine them if a repair attempt fails or when explaining why a recovery decision was made.

This lesson belongs to **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file storage in Java with Path, Files, record formats, and directory organization. Evidence preservation must work alongside atomic writes, fsync, inter-process locking, integrity checks, crash recovery, backups, and testing. This topic focuses on the pre-recovery step: preserving original state and sufficient evidence for controlled recovery.

After this lesson, learners can:

- Explain why data must be preserved before running repair or replay.
- Distinguish original data, evidence copies, working copies, and recovered outputs.
- Freeze or isolate writers without accidentally deleting state needed for investigation.
- Collect the right related files such as WAL, journals, snapshots, manifests, locks, and temporary files.
- Choose between filesystem snapshots, volume snapshots, logical copies, and disk images.
- Record metadata and compute checksums to verify copies.
- Maintain an action log and chain of custody.
- Test repairs on working copies and explicitly record dropped bytes or records.
- Determine readiness criteria before putting recovered data back into production.

## 1. Why Preserve Evidence Before Recovery?

Recovery inherently alters data. Some mutations are irreversible:

- Replaying WAL can overwrite partially updated pages or files.
- Truncating a log can erase final records needed to determine which transactions committed.
- Deleting temp files can remove after-images or newly written yet unpublished data.
- Deleting lock files can destroy evidence of lock protocols and process state.
- Restoring a backup can overwrite newer data or erase salvageable state.
- Running filesystem repair tools can mutate metadata, journals, and directory entries.

If only the post-repair result remains, investigators struggle to determine:

- Whether data was corrupted beforehand or corrupted during recovery.
- Which record was the last durably written record.
- Which transactions had commit markers versus only prepare records.
- Whether a snapshot covered the exact applied position.
- Which files were altered by the application, the OS, or the repair tool.
- Whether a backup came from a single consistent state.

Preserving evidence does not mean delaying immediate actions that protect the service. You may need to stop writers or isolate the host immediately to prevent further damage. What matters is logging containment actions, capturing the necessary state, and never running repairs on the only copy.

## 2. Distinguishing Four Data Copies

A clear workflow assigns distinct names to each category:

| Category | Meaning | Rule |
| --- | --- | --- |
| Original/source | Data residing where the incident happened | Never run repair, truncate, or restore directly on it |
| Evidence copy/image | Snapshot collected to preserve incident state | Keep immutable, with hashes and manifest |
| Working copy | Copy used for analysis and recovery trials | Can be modified, but every action must be logged |
| Recovered output | Validated recovered result | Has its own manifest; never overwrites evidence |

Example layout:

    incident-2026-042/
      evidence/
        source-image-01/
        files/
        evidence-manifest.json
        acquisition-log.jsonl
      working/
        attempt-001/
        attempt-002/
      recovered/
        candidate-001/
      reports/

This is a logical structure separating roles. Evidence storage should enforce restricted access permissions and a separate retention policy. Never place working copies inside the immutable evidence directory.

## 3. First Define Incident Scope

Before copying, record the scope of potentially affected data:

- Store root and subdirectories.
- Current data files.
- WAL, journals, append-only logs, and older segments.
- Snapshots, manifests, checkpoints, and `CURRENT` pointer.
- Temp files, staging files, and unpublished generations.
- Lock files, PID/owner metadata, and process details.
- Local backups, backups on other volumes, and remote replicas.
- Mount configurations, filesystem types, permissions, and free space.
- Application logs, OS logs, and I/O error messages.

Do not collect only the single file the application calls "the database." A snapshot file may be useless without its manifest; a manifest may point to old segments; a transaction journal may explain why two files disagree.

Compile a list of expected files and mark each file's status: present, missing, unreadable, anomalous size, or indeterminate. Never create placeholder files inside the source directory to make the list look complete.

## 4. Isolating Writers and Freezing State

The goal of containment is preventing state from mutating further during collection. Choose the least disruptive approach possible:

1. If the application is still running stably, transition it to maintenance/read-only mode per designed procedures.
2. Stop clients from sending further write requests.
3. Wait for or record in-flight transactions and their commit states.
4. Stop writers gracefully if possible.
5. Verify no other process is writing to the store.
6. Take a filesystem/volume snapshot or capture a data image.

If there are signs of intrusion or a writer continues corrupting data, prioritize isolating the source of mutation. When forced termination is needed, record exact timestamp, signal sent, and process state if safely collectable.

Never delete a lock file to "unlock" before collecting. Lock files are often part of the evidence. OS locks may release when a process exits; marker files can still remain and hold useful metadata.

## 5. Collecting Volatile State When Needed

Some information exists only in memory or inside a running process:

- Which transactions are in prepare, commit, or rollback phases.
- Queues of records received yet not appended.
- Buffers not yet forced to disk.
- Applied position in RAM.
- Lock owners, thread stacks, or worker states.
- Open file descriptors/handles and read/write offsets.
- Most recent I/O errors and pending retries.

If this information helps determine commit state, collect it before stopping the process, within safety and permission boundaries. Memory dumps may contain sensitive data and can affect process stability; perform them only under authorized procedures, logging tools and timestamps.

If keeping the application running to collect volatile state increases the risk of further corruption, isolate the writer and capture storage first. Document explicitly which volatile information could not be collected and why. Never assume a forced log file reflects everything sitting in memory buffers.

## 6. Choosing Collection Method: Snapshot, Logical Copy, or Disk Image

Different collection methods preserve different kinds of evidence.

| Method | Preserves | Limitations |
| --- | --- | --- |
| Filesystem/volume snapshot | Point-in-time volume state per provider capabilities | May be only crash-consistent; check application consistency |
| Logical file copy | Contents of selected files | May drop metadata or capture files at different timestamps |
| Disk/volume image | Block structure and extensive filesystem metadata | Storage heavy, requires appropriate tools and privileges |
| Existing backup | State at backup time | Does not represent exact incident time; may lack post-backup logs |
| Remote/server-side snapshot | Authoritative state of remote share or volume | Requires server-side coordination and recording client config |

When investigating filesystem corruption, block-level disk images or snapshots retain far more information than logical copies. When aiming to recover an application from a consistent file set, filesystem/application-aware snapshots may be more suitable.

Choose the method based on the questions to answer, time constraints, and severity of damage. Never label a copy of a few files a "disk image" or "consistent snapshot" if it lacks those properties.

## 7. Live Copies Can Be Inconsistent

Suppose a store consists of:

    CURRENT
    snapshots/snapshot-0042.bin
    wal/segment-0012.log
    data/orders.bin

If you copy files one after another while a writer stays active, `CURRENT` may be captured pre-commit, the snapshot post-commit, and the WAL post-rotation. The resulting copy does not correspond to any single logical point in time.

A point-in-time volume snapshot typically produces a filesystem-consistent image, yet may still be application-inconsistent if buffers or transactions were not flushed. Distinguish:

- Crash-consistent: resembles the state that could exist after an abrupt crash.
- Application-consistent: the application was quiesced or coordinated so all data components reflect the same commit point.

If the application cannot be quiesced, explicitly mark the snapshot as crash-consistent only and rely on the journal/recovery protocol to classify incomplete state.

## 8. Windows, Linux, and Remote Storage

### 8.1. Windows

On Windows, Volume Shadow Copy can snapshot a volume to collect open files. Distinguish snapshots with participating application writers from crash-consistent snapshots. Record volume, timestamp, provider, writer status, and snapshot tool.

With logical copies, note that NTFS may carry ACLs, alternate data streams, hard links, reparse points, and other metadata beyond the default file data stream. Standard copy utilities may fail to preserve all those attributes.

### 8.2. Linux

On Linux, snapshots can be taken at the filesystem or volume manager layer depending on configuration. A snapshot does not automatically mean the application flushed transactions. Record filesystem type, mount options, source device, read-only status, and snapshot tool.

If the filesystem uses a journal, that journal is also evidence. Never run `fsck` repair on the source before capturing an image or suitable copy. Even read-only checks should record exact commands and tool versions because behavior differs across filesystems.

### 8.3. NFS and SMB

With NFS/SMB, a client-side logical copy can be distorted by caching, reconnects, and lease/lock states. Whenever possible, take snapshots on the server or storage backend; also capture client logs, server logs, mount/share settings, and disconnect timestamps.

Never infer authoritative state solely from one client's view. Document which side data was collected from and connection state at collection time.

## 9. Preserving Structure and Metadata

When collecting, consider preserving:

- File contents and sizes.
- Filenames, relative paths, and directory structure.
- Creation time, modification time, and access time if provided by the provider.
- Owner, group, permissions, and ACLs.
- File attributes, extended attributes, and alternate data streams.
- Symbolic links, hard links, reparse points, and file IDs when needed for investigation.
- Sparse allocation and filesystem-specific attributes.
- Mount source, filesystem type, and mount options.

Logical copies can alter creation time, access time, or file ID on the destination. `COPY_ATTRIBUTES` asks the provider to copy supported attributes; it does not guarantee a full forensic copy across all platforms.

Record source metadata separately from copy metadata. Never use copy metadata to argue when an original file was created if the copy operation created a new directory entry.

## 10. Collecting Files Relevant to Crash Recovery

In a file storage system, the evidence set should include all related components:

| Component | Reason to Preserve |
| --- | --- |
| Data files | Current contents, possibly partially written |
| WAL/journal | Operation order, commit markers, before/after images |
| Log segments | Historical records and LSN ranges |
| Snapshots | Recovery starting point and applied position |
| Manifests | Relationships between generations and files |
| `CURRENT`/pointers | Published generation |
| Temp/staging files | Prepared data that may be uncommitted |
| Lock files | Proof of locking protocol and owner metadata |
| Backup metadata | Timestamps, chains, full/incremental, and checkpoints |
| Application/system logs | I/O errors, crashes, restarts, and operator actions |

Never delete `.tmp`, `.old`, `.bak`, or files unreferenced by `CURRENT` before verifying them. They may be the only proof of an interrupted publish.

## 11. Building an Evidence Manifest

An evidence manifest records every collected artifact and metadata to verify it. Example:

    incidentId: incident-2026-042
    collectedAtUtc: 2026-12-09T04:30:00Z
    source:
      host: app-node-03
      storeId: orders-store
      filesystem: NTFS
    artifacts:
      - path: wal/segment-0012.log
        size: 1048576
        sha256: ...
        sourceModifiedTime: ...
        collectedAs: evidence/files/wal/segment-0012.log
      - path: CURRENT
        size: 18
        sha256: ...
        collectedAs: evidence/files/CURRENT

Real manifests may use JSON, YAML, or a custom record format. Explicitly define encoding, timezone, field order, and serialization for easy verification.

Useful fields:

- Incident ID and collection ID.
- Data source, host, volume, filesystem, and store ID.
- Collection start/end timestamps in UTC.
- Person or service account performing collection.
- Tool name, version, options, and exit code.
- Relative path, size, timestamps, and file attributes.
- Strong hash algorithm, e.g., SHA-256.
- Destination path of copy/image.
- Reason if a file is missing or unreadable.
- Relationships across artifacts, such as snapshot generation and log segments.

The manifest itself must be protected as part of the evidence. If the manifest can be modified alongside the copy, hashes inside the manifest do not by themselves prove the manifest was untouched. Sign the manifest or store the manifest's hash in an independent, access-controlled, audited log system.

## 12. Hashing Source and Copy

Hashing verifies file contents at the moment of computation. Standard procedure:

1. Compute hash of source artifact or captured image.
2. Copy to evidence location.
3. Compute hash of the copy.
4. Compare both values.
5. Record algorithm, size, timestamp, and tool.

If the source is mutating during hashing, results may not represent a consistent version. Prefer hashing a snapshot image or frozen source. If forced to hash a live file, document the risk and never treat the result as proof of a point-in-time snapshot.

SHA-256 is appropriate for detecting content alteration in this workflow. A hash does not prove who created the file, when it was created, or business validity. Those require metadata, logs, and chain of custody.

## 13. Java Example: Computing SHA-256 for an Evidence Copy

The example below reads only an already-collected copy. Do not run hashing helpers on a mutating source without assessing the impact on metadata/access times.

    static String sha256(Path path) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }

        try (InputStream input = Files.newInputStream(path)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }

`HexFormat` was introduced in Java 17. On Java 8 or 11, convert digest bytes to hex with a corresponding helper. This function streams the file so the entire file need not fit in RAM.

To hash an entire directory, traverse in normalized path order and generate per-file manifest entries. Never simply concatenate file contents without encoding boundaries/paths; two distinct sets of files can produce the same concatenated byte stream if boundaries are omitted.

## 14. Chain of Custody: Who Did What to the Evidence?

Chain of custody is the control and handoff history of artifacts from collection through investigation closure. It establishes who accessed, copied, moved, or analyzed evidence.

Each event should record:

- Incident ID and artifact ID.
- Person or service account acting.
- UTC timestamp and clock source.
- Action: `acquire`, `verify`, `copy`, `mount`, `inspect`, `transfer`, `seal`.
- Tool, version, and significant options.
- Before/after hashes if contents could change.
- Source and destination locations.
- Outcome, errors, and exception reasons.
- Recipient and acknowledgment.

Operation logs should be append-only or stored in an independent audit system. To fix an erroneous log entry, append a correction record; never silently overwrite history.

## 15. Evidence Permissions and Storage

Evidence may contain customer data, credentials, or personal data. Evidence preservation must pair with access control:

- Grant read access only to the necessary investigation team.
- Encrypt at rest and in transit.
- Keep encryption keys separate from evidence copies.
- Log all accesses and exports.
- Never transmit sensitive files over unapproved channels.
- Enforce retention limits and documented destruction after retention expires.
- Keep at least one copy isolated from the failing system.

If evidence sits on the same failing volume, a filesystem or device failure can destroy both source and copy. Storage must have an appropriate independent failure domain.

## 16. Creating Working Copies and Analysis Rules

Once the evidence copy is verified:

1. Keep one evidence copy read-only or immutable.
2. Create a separate working copy from evidence.
3. Record initial hashes of the working copy.
4. Run inspection tools on the working copy.
5. Log all modifications and outputs.
6. To test another strategy, create a fresh attempt from evidence rather than continuing on an already-mutated copy.

Example:

    evidence/files/
    working/attempt-001/
    working/attempt-002/
    recovered/candidate-001/

Never reuse one working copy across unrelated recovery strategies. If the first attempt truncates the log improperly, a later attempt may silently lose required data.

## 17. Inspecting Structure Before Repairing

On the working copy, inspect from least invasive to mutating:

1. File sizes, names, and metadata.
2. Magic bytes, format versions, and headers.
3. Length fields and record boundaries.
4. Per-record or per-block checksums.
5. Sequence/LSN contiguity.
6. Commit markers, transaction IDs, and prepare/commit states.
7. Snapshot applied position and log tail.
8. Manifests, generations, and `CURRENT` pointer.
9. Cross-file referential integrity.
10. Business invariants after interpreting data.

Classify issues:

- Corrupt tail: incomplete final record.
- Mid-file corruption: damaged record with valid data following it.
- Missing segment: missing slice of history.
- Metadata mismatch: pointer or manifest points to wrong generation.
- Checkpoint mismatch: snapshot position disagrees with payload.
- Filesystem-level error: directory, allocation, or metadata error.

Do not apply the same repair to every category. Truncating a tail may suit an uncommitted partial final record under the format, whereas it is unsafe for mid-log corruption.

## 18. Distinguishing Corruption Detection from Corruption Repair

An inspection tool may have two modes:

- Read-only/verify: reads and reports errors without modifying.
- Repair/rebuild: mutates data or metadata to produce a usable state.

Command names containing "check" or "verify" do not guarantee read-only execution. Check documentation for the exact tool version and verify flags. When uncertain, run on a working copy.

Never run filesystem repair on the original volume before capturing a suitable image. A repair tool can rewrite directory entries, allocation bitmaps, or journals, erasing prior state. Repair output may help operations, yet cannot replace original evidence.

## 19. Evaluating WAL, Journal, and Snapshot on Copies

When analyzing a store, cross-check components:

| Artifact | Question |
| --- | --- |
| WAL tail | Does the final record have complete header, payload, and checksum? |
| Commit marker | Which transactions have durable commit proof? |
| Applied position | Up to which LSN has the snapshot applied? |
| Snapshot checksum | Are payload and metadata intact? |
| `CURRENT` | Which generation does the pointer reference? |
| Manifest | Do listed files exist with matching checksums? |
| Temp files | Are there unpublished generations or after-images? |
| Backup chain | Are full and incremental backups properly ordered/linked? |

Never rely solely on timestamps to decide which file is newer. Clocks can drift, metadata can be copied or altered, and a file written later may be uncommitted.

Use transaction ID, LSN, generation, checksum, and commit protocol as logical evidence. Timestamps are supporting context, not absolute commit order.

## 20. Recording Recovery Decisions

Before running an operation that mutates a working copy, write a recovery plan:

- Objective: salvage, replay, rollback, rebuild, or restore.
- Input artifact IDs and hashes.
- Selected snapshot/generation.
- Planned log range to replay.
- Any skipped records or segments and why.
- Operation sequence.
- Tool name and version.
- Success criteria.
- How to roll back the attempt if it fails.

Example:

    attemptId: attempt-002
    sourceEvidence: evidence-01
    baseSnapshot: snapshot-0042
    appliedThroughLsn: 8120
    replayFromLsn: 8121
    expectedLogTail: 8175
    operation: replay-validated-wal
    output: recovered/candidate-002

If LSN 8134 is found corrupted, do not arbitrarily set `replayFromLsn = 8135` and proceed. Determine whether that record can be reconstructed from another source, whether dependent transactions exist, and whether skipping it leaves business state valid.

## 21. Comparing Recovered Output Against Original Evidence

After recovery, create an output manifest:

- Hash all output files.
- Record new generation and checkpoint.
- Record replayed log range.
- Record discarded or salvaged records.
- Record checked invariants and outcomes.
- Record unrecoverable data.

Compare:

- Before/after record counts.
- First/last LSNs and sequence ranges.
- Total committed/aborted transactions.
- Normalized checksums or digests.
- Balance totals, item counts, or business invariants.
- Cross-file referential relationships.

Output can pass checksums yet still be logically wrong. Conversely, some metadata or timestamps changing due to recovery may be expected. Reports must separate byte-level differences from semantic differences.

## 22. When May Recovered Data Return to Production?

Never publish recovered output merely because a recovery tool exited with code 0.

Minimum criteria should include:

1. Output has a manifest and hashes.
2. Format version and schema are valid.
3. All files of the transaction unit are present.
4. Checksums and record framing are valid.
5. Log range and checkpoints are consistent.
6. Critical business invariants have been verified.
7. Lost or salvaged records have been reported.
8. Pre-cutover backup or rollback path exists.
9. Old writers are fenced from writing to the old or new store outside protocol.
10. Monitoring and stop plan exist if post-cutover anomalies appear.

If data is unrecoverable, obtain a business decision on acceptable data loss. Never mask missing data by synthesizing default values undocumented.

## 23. Cutover and Retaining Originals

Once recovered output is approved:

- Keep original evidence immutable per retention.
- Back up pre-cutover state.
- Place recovered output into a new generation.
- Perform final manifest and checksum validation.
- Publish via a designed commit point.
- Open writers only after verifying pointers and lock protocols.
- Monitor read/write errors, checksums, and invariants closely initially.

Never delete sources or working attempts immediately after cutover. They may be needed to investigate late-discovered discrepancies or prove which artifacts produced the output.

## 24. Testing Evidence Preservation Workflows

Testing must verify both integrity and reproducibility:

| Scenario | Expected Outcome |
| --- | --- |
| Live copy while writer active | Flagged inconsistent or snapshot/quiesce used |
| Copy from frozen snapshot | Source snapshot hash matches evidence copy hash |
| Missing WAL segment | Manifest explicitly records missing; recovery does not pretend complete |
| Unpublished temp file | Evidence retains it; production readers do not treat as committed |
| Copy hash mismatch | Working copy rejected |
| Working attempt mutated | Original evidence hashes remain unchanged |
| Repair tool crashes | Original evidence untouched; start fresh attempt |
| Two analysts working | Each attempt and action has distinct owner/audit |
| Restored output | Manifest and invariants checked before cutover |
| Unauthorized evidence access | Audit/access controls detect or block |

### 24.1. Fault Injection Before and After Each Boundary

Construct a test dataset containing:

- Snapshot with known applied position.
- WAL with committed and uncommitted records.
- Manifest referencing multiple files.
- `CURRENT` pointing to an older generation.
- A complete yet unpublished temp file.
- A truncated file or file with bad checksum.

Simulate a crash, then run the acquisition workflow. Verify evidence retains exact artifacts and recovery executes only on working copies. Repeat with errors during copying, device errors, and permission errors.

## 25. Actions That Easily Destroy Evidence

Before obtaining a verified evidence copy, avoid these actions on the source:

- Deleting temp files, backup files, or old log segments.
- Truncating WAL or logs.
- Running repair/rebuild/compact in place.
- Restoring backups over the live store.
- Renaming or moving files to "clean up the directory."
- Deleting lock files or PID markers.
- Running filesystem repair tools.
- Changing permissions, owners, or ACLs without recording prior values.
- Syncing the directory via cloud sync or automated tools that may overwrite or conflict-resolve.
- Restarting writers without knowing what startup recovery will modify automatically.

If a containment action must alter the source, log the exact command, actor, timestamp, and reason. Preserving evidence is a controlled discipline, not an impossible demand that sources remain untouched under every emergency.

## 26. Evidence Preservation Checklist

- [ ] Create incident ID and record discovery timestamp in UTC.
- [ ] Record host, store ID, volume, filesystem, and mount options.
- [ ] Identify active writers and readers.
- [ ] Block new writes and log containment steps.
- [ ] Collect volatile state if needed and safe.
- [ ] Capture snapshot or image prior to repair.
- [ ] Collect data, WAL, journal, snapshots, manifests, `CURRENT`, temp, and lock files.
- [ ] Record metadata, permissions, timestamps, and directory layout.
- [ ] Generate evidence manifest and SHA-256 hashes for artifacts.
- [ ] Verify hashes after copying.
- [ ] Keep evidence immutable, separated from working copies.
- [ ] Maintain chain of custody and access audit.
- [ ] Create fresh recovery attempts from evidence.
- [ ] Run repairs/replays exclusively on working copies.
- [ ] Document skipped records/segments and reasons.
- [ ] Verify output via checksums, sequences, and business invariants.
- [ ] Retain sources and evidence per retention post-cutover.

Preserving corruption evidence ensures recovery is explainable, verifiable, and repeatable without destroying initial state. When writers are isolated cleanly, all related artifacts are collected, copies are hash-verified, and all repairs occur on separate working copies, teams have a solid foundation to restore data while retaining a complete audit trail of the failure.
