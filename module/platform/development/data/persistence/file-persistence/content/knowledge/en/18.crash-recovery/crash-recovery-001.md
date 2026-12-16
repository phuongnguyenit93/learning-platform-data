# Identifying Possible States After Each Interruption Point

## 1. Why Map Post-Failure States?

A storage operation typically consists of multiple steps: preparing data, writing bytes, syncing contents, renaming files, updating the manifest, deleting old data, and acknowledging the caller. If the process stops between steps, the filesystem may be left in an intermediate state.

For example, when replacing a snapshot:

~~~text
old snapshot
    |
    v
write new snapshot to temp file
    |
    v
force temp file
    |
    v
atomic move to official name
    |
    v
update manifest
    |
    v
acknowledge completion
~~~

If a crash occurs at each arrow, the remaining set of files and their meanings differ. A file may have been completely written but not yet published. A filename may have changed, yet directory metadata has not been synced. An operation may already be durable, yet the caller has not received a response.

**Crash-state analysis** is the practice of enumerating the states that can exist after each interruption point, determining which states are valid, which are uncertain, and what recovery rules apply. The goal is for the application not to guess, not to acknowledge un-durable data, and not to delete the last recoverable copy of data.

## 2. Distinguishing Process Crash, OS Crash, and Power Loss

Not all failures have the same impact:

| Interruption Type | What Stops | What May Remain |
| --- | --- | --- |
| Application exception | One operation or thread fails | Process, page cache, and other channels continue running |
| Process crash/kill | Entire JVM terminates | OS kernel and page cache usually keep running |
| OS crash/kernel panic | Operating system stops abruptly | Only data already persisted durably has a chance to survive |
| Power loss/device reset | CPU, RAM, and volatile caches lose power | Data that reached durable storage per the device contract |
| Device/filesystem failure | Part of storage becomes inaccessible or corrupted | May require backups or independent replicas |

After a process crash, data already accepted by the kernel may still be flushed to disk afterward. This does not mean the application has a durability guarantee. After power loss, data residing only in RAM or volatile caches may vanish.

Therefore, a JVM kill test does not prove survivability across power loss. Separate testing is needed on the target filesystem, device, and cache configuration.

## 3. Five States to Distinguish

When analyzing an operation, record at least five states:

| State | Meaning |
| --- | --- |
| Prepared | Data has been computed and is ready to be written |
| Written | Write calls have consumed the buffer; bytes have been handed off to the OS/provider |
| Forced | force/sync has returned successfully per the API and platform contract |
| Published | Official name or pointer now refers to the new generation |
| Acknowledged | Caller has received a success response |

These states do not automatically imply one another. For instance, a snapshot may be Written and Forced yet not Published because the manifest still points to the old generation. A record may be Forced, yet the caller disconnects before receiving Acknowledged.

When a crash occurs, the highest provable state must be determined. Do not infer Published merely because a new file exists, and do not infer Durable merely because reading back before a reboot returns the data.

## 4. Scope of Write, Force, and Atomic Move

Common Java operations serve distinct roles:

- FileChannel.write() writes part or all of the bytes from a ByteBuffer; the caller must loop while the buffer still has remaining data.
- FileChannel.force(false) requests syncing file contents; metadata is not required to be synced as fully as with force(true).
- FileChannel.force(true) requests syncing both file contents and metadata according to provider capabilities.
- Files.move(..., ATOMIC_MOVE) requests an atomic rename/move if the provider supports it.
- Atomic move does not replace calling force on the file, nor does it automatically sync directory metadata.
- close() releases resources; it is not a replacement contract for force().

For append-only log files, file size determines EOF and the append position after recovery; hence many designs choose force(true) when confirming durable records. If using only force(false), you must prove that size metadata is guaranteed by another mechanism compliant with the contract.

Java SE does not provide a portable way to sync directories across all filesystems. If durability requirements cover filename entries after create, rename, or delete, a tested platform-specific mechanism is needed.

## 5. General State Matrix

The following table describes common interruption points when creating a new generation:

| Interruption Point | Observable State | Default Recovery |
| --- | --- | --- |
| Before creating temp file | Only old generation exists | Continue using old generation |
| After create, before write | Empty temp file | Ignore or clean up orphan after acquiring lock |
| During write | Temp file may be missing bytes | Do not publish; verify then clean up |
| After write, before force | Bytes handed off to OS but durability unconfirmed | Do not treat as committed |
| After force, before publish | Temp file passes checks, old generation still official | Use old generation; temp is an orphan candidate |
| During atomic move | Old or new name depending on provider atomicity | Inspect name and content; do not guess |
| After move, before directory sync | New name visible while running; namespace durability is platform-dependent | After reboot, scan and verify |
| After publish, before ack | New generation may be committed while caller is unaware | Use commit ID/idempotency to handle retries |
| After ack | Caller received success | Recovery must preserve acknowledged state per durability contract |

This table is a reasoning model, not a promise that every filesystem behaves identically. Verify the semantics of the target provider.

## 6. Crash While Appending a Record to a Log

Suppose a record has a header, sequence, payload length, payload, checksum, and commit marker. The writer appends the record at EOF in order.

~~~text
old EOF
  |
  v
Header
  |
  v
Payload
  |
  v
Checksum
  |
  v
Commit marker
  |
  v
force(true)
  |
  v
ACK caller
~~~

States:

| Crash Point | Bytes That May Remain | Meaning |
| --- | --- | --- |
| Before write | No new record | Old EOF remains valid |
| In header | Partial header at the end | Incomplete tail |
| In payload | Header may be complete, payload incomplete | Incomplete tail per length |
| In checksum/marker | Payload may be complete, trailer missing | Record not yet valid |
| After marker, before force | Record may be readable but durability unconfirmed | Commit state uncertain after power loss |
| During force | Durability outcome not confirmed to caller | Recovery must scan |
| After force, before ACK | Record forced, but caller did not receive response | Retry may create duplicates if not idempotent |
| After ACK | Record acknowledged per commit contract | Must be recoverable after the failure classes covered by the contract |

Readers accept a record only when framing, length, checksum, and marker are all valid. Never use the marker alone to conclude that data is durable.

## 7. Recovering an Incomplete Log Tail

After acquiring an exclusive writer lock, the scanner reads the log sequentially and locates the ending offset of the last valid record.

There are three key outcomes:

- EOF right at a record boundary: the log may be complete.
- EOF inside the header/payload/trailer of the last record: the tail may be truncated.
- Record has sufficient length but invalid checksum, magic, version, or sequence: this is corruption or a format error requiring investigation.

Only an incomplete tail at the end of the file may be considered for automatic truncation according to a defined policy. Do not search for the next magic bytes inside the payload to skip a damaged region, because payload bytes can match any byte sequence.

Recovery pseudocode:

~~~java
ScanResult result = scanner.scan(logChannel);

if (result.isValid()) {
    // EOF lies exactly at a valid record boundary.
} else if (result.isIncompleteTail()) {
    // Only perform under an exclusive store lock, after the writer has stopped.
    logChannel.truncate(result.lastValidOffset());
    logChannel.force(true);
} else {
    throw new IOException("Log corruption at offset "
            + result.errorOffset());
}
~~~

Never truncate a log currently in use by a writer. An online reader may temporarily observe EOF mid-record while the writer has not finished writing; that is not proof of a crash.

## 8. Force Failure and Uncertain Commit State

If writeFully() completes but force() throws an IOException, the application must not send a durable ACK. Data may have been written partially, completely, or not at all to the device; the outcome is unconfirmed.

Safe procedure:

1. Mark the writer/store as needing recovery.
2. Stop new appends to avoid appending data after an uncertain tail.
3. Hold the exclusive lock.
4. Scan the log from a known boundary.
5. Verify the last record via length, checksum, marker, and sequence.
6. If it is an incomplete tail, truncate per policy and force again.
7. If the record is complete, determine commit status via durable sequence/checkpoint and idempotency.
8. Resume the writer only after the state has been established.

Do not retry by blindly appending the same record at EOF before scanning. If the previous write actually completed, a blind retry can create duplicates.

## 9. Crash While Creating a Snapshot via a Temp File

A new snapshot should be written under a separate generation name rather than overwriting the current snapshot in place.

~~~text
snapshot-0007.dat     <- active generation
.snapshot-0008.tmp    <- generation being created
~~~

| Crash Point | Possible State | Recovery |
| --- | --- | --- |
| Before create temp | Only generation 7 | Use generation 7 |
| After create temp | Empty temp | Ignore temp |
| During serialize/write | Temp missing bytes | Do not load as a valid snapshot |
| After write, before force | Temp may have all bytes but is not durable | Do not publish |
| After force, before rename | Temp is forced; generation 7 remains official | Use 7, inspect 8 as orphan |
| After rename to generation name | Generation 8 has official name | Do not treat as active if manifest does not point to it |
| After manifest publish | Generation 8 is selected if manifest is valid | Verify snapshot then replay log after sequence S |

The snapshot must contain `lastAppliedSequence`. If snapshot generation 8 holds state up through sequence S, recovery replays only records after S.

## 10. Crash While Updating the Manifest

The manifest/pointer determines which generation is considered active. It must be written with its own procedure:

1. Create a temporary manifest.
2. Write all fields and the checksum.
3. Force the temporary manifest.
4. Atomic move to publish the manifest.
5. Sync the directory if durability requires it and the platform supports it.
6. Only then acknowledge publication.

States upon crash:

| Crash Point | Active Manifest | Action |
| --- | --- | --- |
| Before writing temp | Old manifest | Use old manifest |
| During writing temp | Temp may be missing bytes | Discard temp, keep old manifest |
| After forcing temp, before move | Temp complete, old manifest active | Use old manifest |
| During atomic move | Old or new name per provider | Read back, verify checksum and target |
| After move, before directory sync | New manifest visible, but namespace durability uncertain | Check after reboot |
| After directory sync | New manifest has been requested to sync | Load pointed generation |
| After publish, before ACK | Manifest may be committed | Caller retries require idempotency |

Do not select a snapshot by latest timestamp when the manifest is the source of commit truth. A new generation file not yet referenced by the manifest is merely an orphan, not automatically the active snapshot.

## 11. Crash Between Snapshot and Manifest

Snapshot and manifest are two separate file objects, so a commit ordering is required:

~~~text
Write new snapshot generation
          |
          v
force snapshot
          |
          v
publish snapshot name
          |
          v
sync directory (if needed)
          |
          v
Write temp manifest pointing to new generation
          |
          v
force manifest
          |
          v
publish manifest
          |
          v
sync directory (if needed)
          |
          v
ACK snapshot commit
~~~

Two common cases:

- Crash after snapshot is published but before manifest: the old manifest still determines the active generation; the new snapshot is an orphan that can be verified or cleaned up later.
- Crash after the new manifest is published: recovery reads the manifest, verifies the referenced snapshot, and replays the log after the snapshot sequence.

Never update the manifest before the snapshot has been written, forced, and verified. If the manifest points to a snapshot missing bytes, recovery may lose its recovery path.

## 12. Crash During Segment Rollover

Rollover typically involves writing a footer, forcing, renaming the old segment, creating a new segment, and writing a header.

~~~text
segment-0042.open
    |
    v
Write footer/seal
    |
    v
force(true)
    |
    v
rename to segment-0042.log
    |
    v
sync directory if needed
    |
    v
CREATE_NEW segment-0043.open
    |
    v
Write header + force(true)
    |
    v
sync directory if needed
    |
    v
continue appending
~~~

| Crash Point | Traces That May Remain | Recovery |
| --- | --- | --- |
| In footer | `.open` has partial footer | Scan records and tail; do not treat as sealed |
| After forcing footer, before rename | `.open` has valid footer | Verify then complete rename |
| After rename, before directory sync | `.log` may be present | Scan name, footer, and sequence on startup |
| After rename, before creating new segment | `.log` exists, no `.open` yet | Create next ID after recovery |
| In new header | New `.open` missing header | Do not append; quarantine or recreate per rules |
| After forcing header, before directory sync | Header forced, name may not be durable | Rescan directory |
| After opening new segment | Old `.log` and new `.open` exist | Verify sequence then continue |

Do not delete or replace the lock file during rollover. The lock must reside on a separate, stable file; never lock directly on a segment that will be renamed.

## 13. Crash During Merge/Compaction

Merge reads inputs and writes new output. Inputs must be retained until the output is verified and publication completes.

~~~text
input A + input B
       |
       v
write .output.tmp
       |
       v
force output
       |
       v
verify checksum/sequence
       |
       v
publish output generation
       |
       v
update manifest
       |
       v
wait for readers to release inputs
       |
       v
delete inputs per retention
~~~

| Crash Point | State | Recovery |
| --- | --- | --- |
| Before merge | Inputs only | Use inputs |
| During output write | Partial output temp | Keep inputs; discard or quarantine temp |
| After write, before force | Output not confirmed durable | Do not publish |
| After force, before verify | Output may be durable but not yet accepted | Re-verify |
| After verify, before manifest | Output orphan; old manifest still valid | Use inputs; may continue publish after check |
| After manifest publish, before deleting inputs | Both inputs and output exist | Use output; inputs are leftover data to keep for readers/backups |
| During deleting inputs | Some inputs deleted | Inspect manifest and remaining inputs; do not roll back by guessing |
| After deleting inputs | Output is primary source | Verify output and metadata |

If the new manifest is committed while old inputs are not yet deleted, this is typically a safe state though it consumes extra space. Conversely, deleting inputs before the manifest/output is committed can cause data loss.

## 14. Crash During Retention and Old Data Deletion

Deleting files is also a state change requiring clear ordering. When the manifest is the source of truth, the procedure is typically:

1. Verify that the new snapshot/checkpoint is committed.
2. Create a new manifest that no longer references expired segments.
3. Force and publish the new manifest.
4. Sync the directory if durability requires it.
5. Wait for readers/backups to release old files.
6. Delete old segments.
7. Sync the directory after delete if needed.

If a crash occurs after step 3 but before step 6, remaining old files are orphans that can be cleaned up later. If files are deleted before step 3, the old manifest may point to missing files.

Do not delete segments based solely on age. You must verify that the snapshot/checkpoint is sufficient for replay and that readers/backups no longer depend on those segments.

## 15. Crash During Backup and Restore

Backup typically involves reading source data, copying to the target, verifying, and publishing the backup set.

| Crash Point | State | Recovery |
| --- | --- | --- |
| Before copy | No new backup | Keep old backup |
| During copy | Backup file missing bytes | Mark incomplete, do not publish |
| After copy, before verify | Files may have all bytes but are unverified | Run checksum/manifest verification |
| After verify, before backup manifest | File set not yet published | Keep as orphan or clean up |
| After backup manifest | Backup generation published | Usable after restore verification |
| During restore | Target directory may contain partial data | Restore into a staging directory, do not mix with live store |
| After restore, before switch | Staging complete but not active | Old live store continues serving |
| After switch, before final verification | New target selected but readiness unconfirmed | Run validation before accepting writes |

A backup is considered good only when it can be restored and replayed. A successful file copy does not prove the backup set is consistent if source files were copied at different logical points in time.

## 16. Crash When Updating Multiple Related Files

A transaction may produce multiple files: state, index, metadata, and manifest. If published individually, a crash can leave mixed generations.

For example:

~~~text
state.dat       generation 12
index.dat       generation 11
manifest        generation 12
~~~

Each individual file may be valid, yet the overall set is inconsistent.

A safer organization:

- Write all components into a new immutable directory/generation.
- Record the generation ID and sequence in each component's metadata.
- Force and verify every file.
- Publish a single manifest/pointer last.
- Readers load only components of the generation specified by the manifest.

If a crash occurs before pointer commit, the new generation is an orphan. If a crash occurs after pointer commit, recovery verifies all components of that generation. Never update the pointer if any component file is incomplete.

## 17. Locks and State After Process Crash

`FileLock` coordinates processes that follow the same protocol. When a process dies and its file handles are closed by the OS, locks are normally released according to platform semantics. However, the lock file on disk may still remain.

Therefore:

- The existence of `store.lock` does not prove a process currently holds the lock.
- A PID written inside the lock file is diagnostic metadata only, not proof of ownership.
- Recovery must acquire an exclusive `FileLock` before modifying logs, truncating tails, or updating the manifest.
- Never delete the lock file to signify unlocking.
- All writers must use the same lock path and lock acquisition order.

Within the same JVM, use a shared `ReentrantLock` before `FileLock` to avoid `OverlappingFileLockException` across threads. Only after acquiring the lock is recovery permitted to modify on-disk state.

## 18. Lost ACK and Duplicate Records on Retry

A common scenario:

~~~text
Client sends command
      |
      v
Server appends record
      |
      v
force() succeeds
      |
      v
Process crashes before sending ACK
      |
      v
Client times out and resends command
~~~

The first record is already durable, but the client does not know. If the server treats the retry as a new command, the data may be applied twice.

An idempotency key or request ID stored in the record is required. On retry, the server looks up the committed ID and returns the previous result rather than appending a new business operation.

This scenario cannot be solved merely by sending the ACK right after write. ACK must follow the durability policy, and retries must be idempotent.

## 19. General Recovery Algorithm

A restart procedure may consist of:

1. Open the store lock and acquire an exclusive lock.
2. Read the manifest/checkpoint with a valid checksum and version.
3. List snapshots/segments by ID or generation, not by timestamp alone.
4. Verify the snapshot referenced by the manifest.
5. Scan logs/segments from the snapshot boundary to the committed tail.
6. Distinguish valid EOF, incomplete tail, and corruption.
7. Verify sequences are contiguous, with no duplicates or regressions.
8. Classify temp files, orphans, unpublished new generations, and undeleted old data.
9. Truncate an incomplete tail only if policy permits and while holding the exclusive lock.
10. Do not automatically skip bad checksums or manifests pointing to missing data.
11. Rebuild indexes/manifests if they are defined as rebuildable caches.
12. Write and force recovery metadata if required.
13. Verify post-recovery state.
14. Open the writer and allow traffic once the store is consistent.

Recovery should be re-runnable. If the process crashes again mid-recovery, the next startup must recognize completed steps and continue without data loss.

## 20. Classifying Recovery Outcomes

Return explicit statuses instead of just true/false:

| Outcome | Meaning | Action |
| --- | --- | --- |
| CLEAN | No incomplete state detected | Allow opening writer |
| RECOVERED_TAIL | Handled incomplete tail per policy | Record metric and continue |
| ORPHANS_FOUND | Unpublished temp/generation present | Retain or clean up after verification |
| FALLBACK_USED | Had to fall back to an older snapshot/manifest generation | Alert and inspect retention |
| CORRUPTION | Invalid checksum/sequence/format | Halt writes, preserve evidence, restore from backup |
| INSUFFICIENT_SPACE | Not enough space for recovery/replacement | Do not delete sources; free or expand storage |
| LOCK_UNAVAILABLE | Exclusive recovery ownership not acquired | Wait or report store in use |

Never turn CORRUPTION into CLEAN by skipping invalid records. If a valid state cannot be established, keep the store non-writable and require controlled remediation.

## 21. Fault Injection at Each Interruption Point

Good crash recovery tests should intentionally stop the process at defined boundaries:

- After creating the temp file.
- After writing the header.
- After a partial payload.
- After the checksum/commit marker.
- After writeFully but before force.
- After force but before rename.
- After atomic move but before directory sync.
- After manifest publish but before ACK.
- After new manifest but before deleting inputs.
- During tail truncation.
- During backup restore.

Tests can add hooks so the process writes a marker to a control channel and waits for the test harness to kill the process. Test markers are only for scenario synchronization; they are not committed store data.

After each kill:

1. Start recovery on the same data directory.
2. Verify records/snapshots ACKed before the crash still exist.
3. Verify un-ACKed records are handled per the commit policy.
4. Verify no duplicate or missing sequences outside protocol rules.
5. Verify recovery can be re-run if killed again.

Killing a process does not simulate power loss. Power-loss tests require VM/device resets or fault-injection environments at the storage layer.

## 22. Invariants to Verify After Recovery

A data store should be opened for a writer only when key invariants hold:

- The manifest points to an existing generation with a valid checksum.
- The snapshot has a valid `lastAppliedSequence`.
- The log starts replaying cleanly from the next sequence.
- Every accepted record has valid framing and checksum.
- No two segments share the same ID or violate active-segment rules.
- Sealed segments have valid footers.
- No manifest points to inputs already deleted by retention.
- Index and state belong to the same generation, or the index is rebuildable.
- Durable sequence does not exceed verified sequence.
- ACKed requests are not lost under the failure classes the system commits to survive.

If an invariant fails, recovery must report the specific error state rather than guessing a fix.

## 23. Observability and Diagnostics

Metrics and logs should reveal where recovery stopped:

| Metric/Log | Purpose |
| --- | --- |
| recovery_started_total | Number of recovery runs |
| recovery_duration_ms | Recovery duration |
| recovery_last_valid_offset | Last valid log offset |
| recovery_last_valid_sequence | Last verified sequence |
| recovery_truncated_bytes | Tail bytes truncated per policy |
| recovery_orphan_files | Number of temp/orphan files detected |
| recovery_fallback_generation | Older generation fallen back to |
| recovery_corruption_offset | Corruption location |
| recovery_lock_wait_ms | Lock wait time |
| recovery_failure_total | Number of failed recovery runs |

Diagnostic logs should record operation ID, segment/generation ID, sequence, and offset. Avoid logging sensitive payloads or full business data in operational logs.

## 24. Crash Recovery Design Checklist

| Question | Required Deliverable |
| --- | --- |
| Are all write/force/move/delete points listed? | Crash-state matrix exists |
| Are process crash and power loss distinguished? | Separate tests and guarantees |
| Do records have framing and checksum? | Scan identifies complete records |
| How does incomplete tail differ from corruption? | Truncate only per explicit policy |
| After which milestone is ACK sent? | Matches durability contract |
| Do retries have an idempotency key? | No duplicates after ACK loss |
| Does snapshot carry sequence? | Replay starts at exact boundary |
| In what order is manifest published? | Never points to unready generation |
| Is atomic move supported? | Target provider has been tested |
| Is directory metadata handled? | Platform mechanism in place when needed |
| Until when are old inputs kept? | Never deleted before publish or reader release |
| Does recovery hold an exclusive lock? | No modifying data while writer is active |
| How are orphans classified? | Never chosen by timestamp alone |
| Is recovery idempotent? | Re-runnable after a crash |
| Has fault injection run at every point? | Recovery evidence exists |
| Has power loss been tested? | On target environment and device |

Reliable crash recovery begins with knowing precisely which step each operation had reached when interrupted. Distinguish bytes written, bytes forced, generations published, and operations ACKed; then use framing, checksums, sequences, manifests, and exclusive locks to verify state before modifying anything. When recovery classifies incomplete tails, orphans, fallbacks, and corruption, the system can resume from valid data without accidentally publishing or deleting essential state.
