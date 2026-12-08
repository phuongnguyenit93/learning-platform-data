# Verifying Safe File Writes When a Process Stops Mid-Way

A service may need to update a configuration file, save session state, write a checkpoint, or replace an index. If the process is terminated right while writing, the file can end up empty, contain only part of the content, or hold new data while metadata is not yet durably saved. After restarting, the application might read an invalid state even though the previous write returned success.

This problem lies at the intersection of multiple system components:

- The application generates content and invokes system calls such as `write`, `fsync`, and `rename`.
- The process may be terminated between two instructions or mid-write.
- The kernel manages the page cache, buffers, and ordering of requests sent to devices.
- The filesystem manages data, metadata, and directory entries.
- The storage device has its own cache and durability limitations.
- Other processes may concurrently read or update the same file.

A sound solution must distinguish **atomicity** from **durability**. Atomic replacement ensures readers observe either the complete old version or the complete new version. Durability requires that data and filename changes have been flushed through the necessary cache layers before the application declares success. These two properties are related, not interchangeable.

## 1. Real-World Scenario and Objectives

Suppose a `config-agent` service needs to replace `service.json` upon receiving a new configuration. The current version is valid, and the new version has also passed syntax validation. The process begins writing the new file but stops mid-way.

If the program opens the target file directly in truncate mode and writes the new content, several things can go wrong:

- The old file is truncated to length 0 before the new content is written.
- Only part of the new data is written before the process stops.
- Another reader process opens the file mid-write and sees incomplete content.
- `write()` returns after copying data into kernel cache, before the data is durably stored on the device.
- File data has been flushed, yet the directory entry pointing to the new name is not guaranteed durable after a power loss.

The goal of this lab is to ensure:

1. Readers observe only a completed version.
2. The old version remains intact if creating the new version fails before publication.
3. When the update function reports success, both data and filename changes have been synchronized according to the chosen durability contract.
4. After a crash, the application can identify and handle leftover temporary files.
5. Two concurrent writers do not silently overwrite each other's updates.

No single command satisfies all of these goals automatically.

## 2. Distinguishing Failure Modes

Before designing, identify which kinds of stops the system must tolerate.

### Process termination

For example: an application crash, `SIGKILL`, stopped by a supervisor, or calling `TerminateProcess`. The kernel and filesystem remain running. Data already in the page cache may still continue being written to the device after the process exits.

This means testing by killing the process does not fully simulate power loss. A file may survive `SIGKILL` yet still lose data when the kernel or machine shuts off abruptly.

### Kernel crash or sudden system reboot

The kernel loses the opportunity to complete pending write requests. Content residing only in volatile memory can be lost. The filesystem must recover metadata and internal transaction state using its journaling or copy-on-write mechanisms.

### Power loss or storage device failure

Devices may have write caches, controller caches, or custom firmware. If a device reports completion before data is genuinely persistent, some data can still be lost when power is cut. Guarantees depend on the device, driver, flush/FUA protocol, filesystem, and configuration.

### Failure scope table

| Failure | Kernel still running? | Can page cache data continue being written? | Requires separate testing? |
|---|---|---|---|
| Process crash | Yes | Yes | Yes, via failpoints or killing process. |
| Process `SIGKILL` | Yes | Yes | Yes, to verify cleanup and recovery. |
| Kernel panic | No | No process continues writing | Requires crash/reboot test environment. |
| Power loss | No | No | Requires suitable hardware or fault-injection environment. |
| Device reports write error | Maybe | Uncertain | Requires simulating `ENOSPC`, `EIO`, or I/O errors. |

A test using only `kill -9` verifies part of the behavior during process termination. It is not enough to claim power-loss safety.

## 3. Properties to Verify

### Atomicity – observability atomicity

With an atomically replaced file, a reader opening the file receives either the old version's contents or the new version's contents. The reader does not see a state where half the file belongs to the old version and half to the new version.

Atomicity here concerns publishing a filename via a rename/replace operation on the same filesystem. It does not by itself make written data durable.

A reader that already opened a file descriptor to the old version before replacement may keep reading the old inode. Subsequent opens of the filename after replacement will see the new version. Thus, atomic replacement does not alter the contents of an already open file descriptor.

### Durability

Durability requires data to survive failures covered by the system's contract. To strengthen guarantees on POSIX/Linux, applications typically:

1. Write all content to a temporary file.
2. Call `fsync()` on the temporary file.
3. Close the file.
4. Rename the temporary file to the target name via an atomic rename operation.
5. Call `fsync()` on the parent directory to synchronize the directory entry change.

Exact guarantees still depend on the filesystem and hardware. `fsync()` is a synchronization request to the storage stack; it cannot fix a device that lies about flushes or hardware that violates the contract.

### Consistency – content validity

A file can be written completely yet still contain invalid content—for example, syntactically valid JSON missing a required field, a generation rolling backward to an older number, or a mismatched checksum.

Before publishing, the application should verify schema, version, size, checksum, and necessary business invariants.

### Isolation – isolating writers

Atomic rename protects readers from seeing a half-written file, but it does not automatically solve concurrent updates from two writers:

1. Writer A reads generation 10.
2. Writer B also reads generation 10.
3. A produces generation 11 and replaces the file.
4. B produces another version from generation 10 and replaces the file.

The final result may be B's version; A's update is lost. This is a lost update. Application-level locking, version checks, or compare-and-swap protocols are needed.

### Recoverability

After a failure, the application needs to know:

- Which target file is the published version?
- Which temporary files remain?
- Which content is valid and which checksums match?
- Can the operation resume, or must it roll back to the previous version?

A temporary file should not automatically be treated as the new version merely because it exists.

## 4. Why Direct Writes to the Target File Are Unsafe

Simple example:

~~~python
with open("service.json", "w", encoding="utf-8") as f:
    f.write(new_config)
~~~

Mode `w` typically truncates the file immediately upon opening. If the process stops after truncation or mid-write, the target file can be left empty or partially written.

Even when `write()` returns, it usually only indicates data was accepted into runtime or kernel buffers, not that it is durable on the device. With buffered I/O, `flush()` pushes runtime buffers to the kernel, yet still does not replace `fsync()` for requesting synchronization to storage.

### A single write can write fewer bytes than requested

The `write(fd, buffer, length)` system call can return fewer bytes than `length`. The application must continue writing the remainder. It can also be interrupted by a signal or fail due to disk full, device error, or an invalid descriptor.

Never assume a single `write()` always writes the entire buffer.

### close does not replace fsync

Closing a file descriptor releases the resource. Delayed write errors can surface when closing a file, so check return errors. However, calling `close()` alone does not provide a durability guarantee equivalent to `fsync()`.

### flush does not replace fsync

In Python, `file.flush()` pushes data from the file object's buffer to the OS. `os.fsync(file.fileno())` asks the OS to synchronize the file descriptor's data and metadata down to storage according to the platform contract. The two operations act at different layers.

## 5. Safe Write Pattern: Temporary File, fsync, and Atomic Replace

A common workflow on POSIX/Linux:

1. Create a unique temporary filename in the same directory as the target file.
2. Write all data to the temporary file, handling partial writes and errors.
3. Synchronize the temporary file with `fsync()`.
4. Close the file descriptor and check for errors.
5. Use `rename()` or `os.replace()` to swap in the target name.
6. Synchronize the parent directory with `fsync()` to persist the directory entry update.
7. Report success only after the required steps complete.

~~~mermaid
flowchart TD
    A["Create temp file in same directory"] --> B["Write all data"]
    B --> C["fsync(temp file)"]
    C --> D["Close temp file"]
    D --> E["Atomic replace target name"]
    E --> F["fsync(parent directory)"]
    F --> G["Report success"]
    B -->|Error| H["Keep original target; clean up temp"]
    C -->|Error| H
    D -->|Error| H
    E -->|Error| H
~~~

### Why must the temp file be on the same filesystem?

On POSIX, renaming within the same filesystem updates the directory entry atomically. If the temporary file resides on a different filesystem, rename can fail with `EXDEV` or fall back to copy-and-delete, which is no longer atomic.

Placing the temporary file in the same directory as the target file is a simple way to ensure they share the same filesystem and helps ensure the right directory holding the target name is synchronized.

### Why fsync the file before renaming?

If a file is renamed before new data is synchronized, the target name may point to an inode whose contents are not yet durable. On power loss, the directory entry may exist while the new data is missing or invalid depending on filesystem and device behavior.

Synchronizing the file prior to publication ensures new data is persisted before the target name switches to the new version.

### Why fsync the directory after renaming?

Renaming modifies directory metadata: the target name is created or pointed to a new inode, while the temporary name is removed. `fsync()` on the file synchronizes the file descriptor's content and metadata, but does not necessarily make directory entry changes durable. Synchronizing the parent directory requests persisting the filename update.

On some filesystems or platforms, directory `fsync()` behavior can vary. Applications should verify actual storage contracts and handle errors rather than silently ignoring them.

## 6. Python Example on POSIX

The example below demonstrates a single-file replacement function. It creates a temporary file in the same directory, handles partial writes, syncs the file before replacing, and syncs the directory after replacing.

~~~python
import os
import tempfile


def write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        try:
            written = os.write(fd, view)
        except InterruptedError:
            continue
        if written <= 0:
            raise OSError("write returned no progress")
        view = view[written:]


def atomic_replace(path: str, data: bytes, mode: int = 0o600) -> None:
    path = os.path.abspath(path)
    parent = os.path.dirname(path)
    name = os.path.basename(path)

    fd, temp_path = tempfile.mkstemp(
        prefix=f".{name}.",
        suffix=".tmp",
        dir=parent,
    )

    try:
        os.fchmod(fd, mode)
        write_all(fd, data)
        os.fsync(fd)

        fd_to_close = fd
        fd = -1
        os.close(fd_to_close)

        os.replace(temp_path, path)
        temp_path = None

        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        dir_fd = os.open(parent, flags)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    finally:
        if fd >= 0:
            os.close(fd)
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
~~~

This example is intentionally scoped to POSIX/Linux environments and application-controlled directories. In production implementations, also add:

- Policies to preserve mode, owner, ACLs, extended attributes, and security labels from the old file if needed.
- Error handling on `close()`; delayed write errors can appear at close time.
- If `os.replace()` succeeds yet directory `fsync()` fails, the new version may already be visible while durability of the filename is unconfirmed. The application should look up generation/transaction IDs before retrying; do not assume rollback happened and do not blindly retry side-effectful operations.
- Path validation, symlink handling, directory permissions, and protection against directory tampering by untrusted processes.
- Locking rules when multiple writers exist.
- Payload size limits and content validation before publication.

`os.replace()` guarantees filename replacement according to OS semantics when the rename occurs within the same filesystem. It does not automatically sync contents to the device and does not create multi-file transactions.

## 7. Analyzing Stop Points

We can divide the workflow into checkpoints and predict the state after a failure occurs.

| Stop point | Observable state after process stops | Recovery action |
|---|---|---|
| Before creating temp | Old target file intact | Proceed normally. |
| After creating temp, before writing | Old target file; empty temp may remain | Identify and clean up orphan temp. |
| Mid-write to temp | Old target file; temp may have partial content | Do not publish temp; inspect then clean up. |
| After writing, before `fsync(temp)` | Old target file; temp may only reside in cache | Do not treat temp as durable. |
| After `fsync(temp)`, before rename | Old target file; temp content synced, though temp name not necessarily durable if directory not fsynced | Do not publish temp; clean up or resume only with trustworthy transaction metadata. |
| After rename, before `fsync(parent)` | New target name visible; after power loss directory entry durability unconfirmed | Re-check state after reboot; do not assume strictly old or new. |
| After `fsync(parent)` succeeds | New file and target name synced per platform contract | Safe to report success within hardware/filesystem limits. |

### Process death vs. power loss

If a process receives `SIGKILL` after `write()` but before `fsync()`, the kernel may still write out data from the page cache. The new file might appear complete even though the application never called `fsync()`. This does not prove the workflow is power-loss safe.

Conversely, if the process calls `fsync()` successfully yet the storage device fails to honor flush semantics, data can still be lost on power loss. Treat `fsync()` as a contract across application, kernel, filesystem, driver, and hardware.

## 8. Recovery and Handling Leftover Temporary Files

After a crash, the directory may contain files like:

~~~text
service.json
.service.json.4m8x2.tmp
.service.json.91ab3.tmp
~~~

Do not automatically pick the newest temporary file by timestamp and swap it into the target. Timestamps may not reflect commit order, clocks can shift, and temporary files may be incomplete.

A safe recovery strategy:

1. Read the current target file.
2. Validate schema, version, and checksum.
3. Read transaction metadata or manifest if used by the application.
4. Identify which transaction each temp file belongs to and which commit point that transaction passed.
5. Only resume or publish a temp file if the persistence protocol proves it valid and sufficiently durable.
6. Without such proof, keep the valid target file and clean up orphan temp files per policy.

### Naming temp files with identifiers

Temporary filenames can include a transaction ID or generation:

~~~text
.service.json.txn-8f32.tmp
.service.json.txn-8f33.tmp
~~~

Identifiers help logs and recovery correlate files with update operations. They do not themselves prove content is committed. Metadata or a manifest must record transaction state.

### Safe temp cleanup

If multiple writers may be active, a recovery process must not blindly delete every `.tmp` file. A temp file currently being written by an active writer could be deleted mid-write. Temp cleanup requires locks, leases, minimum age thresholds, or durable transaction state.

## 9. Checksums, Generations, and Manifests

Atomic replace prevents half-written content from being published, while checksums help detect wrong or corrupted data.

A record might contain:

~~~json
{
  "format_version": 1,
  "generation": 42,
  "payload": {
    "endpoint": "https://service.example",
    "timeout_ms": 1500
  },
  "sha256": "checksum-of-canonical-payload"
}
~~~

This is an illustrative structure. When computing a checksum, define the exact byte sequence being hashed—such as canonical JSON or the serialized payload. If two serializations of identical logical data produce different key orders, a checksum over the full text can differ despite identical logical data.

### What do checksums protect?

- Detect unexpected content modification or corruption.
- Detect truncated files if the checksum covers the entire payload.
- Support verifying copies after data transfer.

Checksums do not recover data on their own. On checksum mismatch, the application needs backups, logs, or another data source to restore from.

Checksums do not authenticate the data's author. If tamper resistance against intentional modification is needed, use HMAC or digital signatures with securely managed keys; unkeyed hashes only detect changes when the reference value itself is also protected.

### Generations prevent version rollback

Monotonically increasing generations help identify newer versions. When recovery sees generations 41 and 42, it can apply application rules to determine ordering. Still, two writers concurrently issuing generation 42 require locks or a unique sequence allocator.

### Updating multiple files via a manifest

If a configuration spans multiple files, atomically renaming each file individually does not create a transaction across the group. A reader may see one new file and one old file.

One design pattern uses immutable generation directories:

1. Create directory `generation-42/`.
2. Sync the parent directory so the generation directory name is durable.
3. Write all component files.
4. `fsync()` each file.
5. Sync directories containing new entries bottom-up to the generation directory.
6. Create a manifest describing the generation and checksum of each file.
7. Sync the manifest.
8. Re-sync the generation directory to persist the new manifest name.
9. Atomically replace a `CURRENT` pointer or manifest pointer to publish the new generation.
10. Sync the parent directory holding the pointer.

Readers read the pointer once, then read only files within the specified generation. Old generations are retained until no readers need them or retention policy allows deletion.

This pattern turns a single pointer swap into the publication point. It still requires careful design for directory creation, cleanup, multiple writers, and specific filesystems. When updating multiple records with complex constraints, a database or WAL is usually a better fit.

## 10. Multiple Writers and Lost Updates

Atomic replacement protects the observational integrity of a single file swap, but it does not guarantee concurrent updates are merged.

### Exclusive locking

One approach uses advisory locks or application-managed locks:

1. Writer acquires the lock.
2. Reads the current generation.
3. Builds new content from the current version.
4. Writes temp, fsyncs, replaces, and fsyncs directory.
5. Releases the lock.

Advisory locks only work if all writers cooperate. Locking on network filesystems or across machines can have different semantics from local locks; verify in the deployment environment.

### Optimistic concurrency

A writer can read generation N and require the update to succeed only if the generation is still N. If another writer already published N+1, the current writer must re-read, merge, or retry.

However, checking generation and then renaming is not automatically an atomic compare-and-swap. Two writers can both read N and both pass the check before either replaces the file. Locks, proper CAS primitives, or a coordinator/transaction store are needed to guarantee only one writer wins.

### Last writer wins

Some systems accept that whichever writer finishes last overwrites earlier versions. This is an intentional consistency policy, not a guarantee against lost updates. Document it explicitly in the data contract and log superseded generations.

## 11. When Is a Write-Ahead Log or Database Needed?

Atomic replace fits a single snapshot or simple configuration file. It is insufficient for operations that update multiple constrained records or require concurrent transactions.

Write-ahead logging (WAL) uses the principle: record recovery information in a durable log before updating main data structures.

A general lifecycle:

1. Create a record describing the change in the WAL.
2. Include checksum, sequence number, and needed commit information.
3. Sync the WAL according to durability policy.
4. Apply changes to data pages or main files.
5. Checkpoint to bound how much log needs to be replayed.
6. Only truncate/rotate logs after corresponding data is secured.

If a crash occurs after the WAL is durable yet before data pages are written, recovery can replay the log. If a crash happens before the commit record is durable, the transaction can be rolled back per database rules.

Databases additionally provide locking/MVCC, isolation, recovery, and multi-record management. Building a custom WAL requires handling torn records, checksums, write ordering, checkpoints, log rotation, and many crash edge cases; do not treat it as an exercise of a few `write()` calls.

## 12. Platform Behavior

### POSIX/Linux

Common primitives:

- `write()` writes bytes to a file descriptor and may write fewer than requested.
- `fdatasync()` requests synchronizing data and metadata needed to retrieve the data.
- `fsync()` requests synchronizing data and metadata of the file descriptor.
- `rename()` changes filenames in the namespace; same-filesystem rename has atomic semantics for name visibility.
- Directory `fsync()` helps synchronize directory entry changes on supporting filesystems.

Not all filesystems, network filesystems, or devices provide identical guarantees. Check documentation and test on the actual filesystem.

### Windows

On Windows, relevant APIs may include `FlushFileBuffers`, `ReplaceFile`, and `MoveFileEx` with appropriate flags. Replacement semantics, file handle sharing, permissions, and directory metadata durability differ from POSIX. Do not port POSIX `os.replace()` / directory `fsync()` examples directly to Windows assuming identical guarantees.

Cross-platform applications should encapsulate atomic replace and durable flush behind a dedicated abstraction layer, tested and documented for each supported OS/filesystem.

## 13. Testing with Fault Injection

Safety cannot be proven by a single successful write. Deliberately stop the process at each checkpoint and inspect state after restarting.

### Failpoints to include

- After creating temp.
- After partial payload write.
- After full write, before `fsync(temp)`.
- After `fsync(temp)`.
- After closing temp.
- Immediately after rename.
- After `fsync(parent directory)`.

Failpoints can be inserted in test builds:

~~~python
def failpoint(name: str, stop_at: str | None) -> None:
    if name == stop_at:
        raise RuntimeError(f"injected failure at {name}")
~~~

In subprocess tests, `os._exit()` or killing the process can simulate process termination without running cleanup handlers. Use this only in test environments; never ship such mechanisms in production paths.

### Test matrix

| Scenario | How to inject fault | Expectation |
|---|---|---|
| Stop before creating temp | Failpoint at start of function | Old file intact. |
| Stop mid-write | Stop after partial payload | Old target file; incomplete temp unpublished. |
| Out of space | Filesystem quota or mock `ENOSPC` | Function reports error; old target remains valid. |
| Temp sync failure | Mock `fsync()` returning `EIO` | Do not replace target file. |
| Stop after temp fsync | Kill before rename | Old file remains; temp may exist but unpublished. |
| Stop after rename | Kill before directory fsync | New file visible while kernel stays up; do not claim power-loss durability. |
| Stop after directory fsync | Kill process | New version passed sync steps per platform contract. |
| Two concurrent writers | Run two writers in parallel | Outcome obeys locking/version policy; no silent lost update. |
| Reader reads during replace | Loop open/read concurrently | Every open observes complete old or complete new version. |

### Post-run verification criteria

1. Target file must parse and pass schema validation.
2. Generation must be an accepted version per protocol.
3. Checksum must match.
4. Target file must never contain a prefix of the new version combined with a suffix of the old version.
5. Orphan temp files must be identified without deleting active writers' temps.
6. Logs must clearly identify which stage the operation stopped at.

Killing the process tests the process-crash path. Testing kernel crashes or power loss requires specialized environments such as VM snapshots/fault injection, test hardware, or power-cut harnesses. Never interpret process-kill results as proof of power-loss safety.

## 14. Operational Observability and Error Handling

Applications should log with transaction IDs or generations, including:

- Logical filename and normalized path.
- Old and new generation.
- Payload size and checksum.
- Timestamps of temp creation, write completion, fsync, replace, and directory fsync.
- Outcome and errno of each system call.
- Process ID or worker ID performing the operation.
- Recovery outcome and count of orphan temps detected.

Useful metrics:

- Atomic replace success/failure counts.
- Write and fsync duration.
- Counts of `ENOSPC`, `EIO`, `EINTR`, and permission errors.
- Count of lingering temp files and age of oldest temp.
- Checksum/schema validation failure counts.
- Detected generation conflicts or lost updates.
- Recovery duration after restart.

Do not log sensitive payloads or secrets. Checksums can aid verification but do not replace access controls.

## 15. Lab Exercise: Replacing a Configuration File

### Setup

Create `service.json` with generation 1 and valid content. Write a program calling `atomic_replace()` to replace it with generation 2.

Example content:

~~~json
{
  "generation": 1,
  "endpoint": "https://old.example",
  "timeout_ms": 1000
}
~~~

New version:

~~~json
{
  "generation": 2,
  "endpoint": "https://new.example",
  "timeout_ms": 1500
}
~~~

### Procedure

1. Run the program normally and verify the target file has generation 2.
2. Add a failpoint after creating temp and stop the process; verify the target file remains generation 1.
3. Add a failpoint mid-way through writing temp; verify the target file remains generation 1 and incomplete temp is not published.
4. Add a failpoint after `fsync(temp)` before replace; verify the target file remains generation 1.
5. Add a failpoint after replace; verify new readers see generation 2 while the kernel remains running.
6. Run repeated readers concurrently while a writer replaces the file; verify every read parses generation 1 or 2.
7. Run two writers with the same input generation; observe a lost update without locking, then add locking or an atomic version check.
8. Record results, simulated failure modes, and limits of conclusions.

### Analysis questions

- Why is the target file not truncated when the writer writes only to a temp file?
- If the process dies after `fsync(temp)` but before rename, which version is published?
- Why is `fsync(temp)` insufficient to guarantee durability of the new target name?
- If `os.replace()` succeeds yet `fsync(parent)` fails, what status should the application report?
- Why cannot checksums replace a WAL or backups?
- Why does atomic replace not solve lost updates between two writers?
- Which experiment is required to evaluate power-loss safety?

## 16. Design Checklist

Before using atomic file replacement in production, verify:

- [ ] New content is validated before publication.
- [ ] Temporary file has a unique name and resides on the same filesystem as the target.
- [ ] Write loop handles partial writes and interruptions.
- [ ] Write, `fsync`, `close`, and rename errors are all handled.
- [ ] Temporary file is synchronized before replacement.
- [ ] Directory entry is synchronized after replacement if supported and required for durability.
- [ ] Required permissions, owner, ACLs, and metadata are preserved properly.
- [ ] Recovery identifies orphan temps without deleting active writers' temps.
- [ ] Concurrent writers use proper locking or true version/CAS protocols.
- [ ] Multi-file updates use a manifest/generation scheme or suitable transaction store.
- [ ] Testing distinguishes process crashes from kernel crashes and power loss.
- [ ] Filesystem, network storage, and storage device contracts have been verified.

## 17. Self-Check

1. Distinguish atomicity and durability in file updates.
2. Why can `open(path, "w")` lose the old version before new content is complete?
3. Under what circumstances can `write()` return fewer bytes than requested?
4. How does `flush()` differ from `fsync()`?
5. Why must the temp file be written on the same filesystem as the target file?
6. What does `rename()`/`os.replace()` guarantee to readers?
7. Why must the file be `fsync()`ed before renaming?
8. Why must the parent directory be synchronized after renaming?
9. If a process receives `SIGKILL`, can data in the page cache still continue being written?
10. Why does killing a process not fully simulate power loss?
11. After a crash at each checkpoint, what states can the target file and temp file be in?
12. What issues do checksums detect and what can they not solve?
13. Why does atomically replacing one file not create a transaction for multiple files?
14. How can two writers reading the same generation cause a lost update?
15. When should a WAL or database be used instead of atomic file replacement?
16. Which conditions need checking when deploying on Windows or network filesystems?

If you can explain the order of writing temp, fsyncing the file, atomic replace, and fsyncing the directory; predict the state at each crash point; and design recovery along with fault-injection tests, you have mastered how to build a verifiable file update operation.

## Conclusion

Safe file writing when a process can stop mid-way requires multiple layers of guarantees. Writing directly to the target file risks losing old content or exposing partial data. The pattern of temp file, full write, fsync, atomic replace, and directory fsync decouples data preparation from publishing the new version. Atomic replace protects observability; fsync and the filesystem/hardware contract determine durability.

Recovery must detect orphan temp files, verify checksums and generations, and avoid deleting active writers' data. Multiple writers require locks or version/CAS protocols; updating multiple files or records generally requires manifests, a WAL, or a database. Testing must stop the process at each checkpoint and clearly distinguish process crashes from kernel crashes and power loss. Only when assumptions, limits, and test results are documented can a system make appropriate file-write safety claims.
