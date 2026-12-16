# Distinguishing Process Failures, OS Failures, and Power Loss

A Java application writing data to files can encounter several types of failures. The JVM process can be terminated while the operating system keeps running; the kernel can crash or reboot; the entire machine can lose power while data still sits in device caches. These failures have different impact scopes, so a single test or a single write mechanism cannot prove the application survives all of them.

When only the process fails, data already transferred out of Java buffers into the OS page cache typically remains intact, and the kernel can continue writing it down to the device. When the OS crashes, the page cache in RAM disappears along with the kernel; unsynchronized data may be lost. On power loss, beyond the page cache, data can also be lost in volatile controller or drive caches. If the device does not honor flush commands or lacks power-loss protection, even a returned synchronization call must be evaluated against hardware limits.

Durable storage design requires defining the **failure model** explicitly: which failure classes the system must survive, which data may be lost, which data must be recovered, and when the application is allowed to report write success. In Java, `flush()`, `FileChannel.force()`, `FileDescriptor.sync()`, temporary file writes, atomic moves, journals, and backups each solve different pieces of the puzzle. This lesson places them inside the proper failure model so design and testing rest on solid ground.

## 1. What Is a Failure Model?

A failure model describes which components can fail, the blast radius, and what state persists afterward. For file persistence, three levels must typically be distinguished:

1. **Process failure:** the JVM or application process stops, while the operating system and hardware continue running.
2. **OS failure:** kernel crash, panic, hard hang, or machine reboot causing kernel memory to be lost.
3. **Power loss:** electrical power is cut; CPU, RAM, controllers, and devices stop abruptly without the OS completing a clean shutdown.

These three levels do not necessarily form a strict chain. A process can fail independently; an OS crash usually terminates processes; power loss shuts down the whole machine. What matters is which data layers survive each failure type.

| Failure Model | Components Usually Still Active | Data at Risk of Loss |
|---|---|---|
| Process failure | Kernel, page cache, drivers, hardware | Process-private buffers; data not yet transferred out of JVM |
| OS failure | Devices may remain powered and hold durably written data | Kernel RAM, page cache, unwritten metadata, mid-flight file system operations |
| Power loss | Only data in non-volatile or protected storage media | Application/kernel RAM, volatile controller/drive caches, metadata, and partial writes |

This is a general model. Virtual machines, containers, network file systems, RAID controllers, and battery-backed devices can shift failure boundaries. Document the exact deployment environment when stating guarantee levels.

## 2. Data Storage Layers in the Write Path

A `write` call does not necessarily write straight to non-volatile media. The path typically includes these layers:

```text
Java application
  |  byte[], BufferedOutputStream, BufferedWriter, ByteBuffer
  v
System call / FileChannel / file descriptor
  v
Kernel page cache (dirty pages)
  v
File system and block layer
  v
Controller / RAID cache / device cache
  v
Non-volatile storage medium
```

Each layer can acknowledge an operation before the next layer has durably persisted the data. `BufferedOutputStream.write()` may merely copy bytes into a Java buffer. `flush()` pushes bytes from that buffer to the underlying stream. A write system call typically completes once the kernel accepts data into the page cache. Kernel writeback may happen later. Devices may also cache write commands before committing to physical media.

Therefore, distinguish these milestones:

- **Data created:** objects or bytes exist in application memory.
- **Application buffer flushed:** bytes have been transferred to the underlying I/O layer.
- **Accepted by kernel:** data may sit in the page cache and has not yet been written to the device.
- **Sync requested:** the application called `force` or `sync` and the call returned normally per API contract.
- **Protected across power loss:** the device and entire storage path honor cache flush commitments or provide power-loss protection.

A Java application has strong control over the early milestones and can request the sync milestone. The final milestone depends on the operating system, file system, drivers, controller, and storage hardware.

## 3. Process Failure: JVM Stops While Kernel Keeps Running

Process failures destroy only state owned by that process. Examples include:

- JVM killed by an administrator or orchestrator.
- Container stopped while the host OS keeps running.
- Process calling `Runtime.getRuntime().halt(...)` in a test scenario.
- JVM crash from native or runtime bugs.
- Process terminated by the OOM killer.
- Application exiting abruptly due to an unhandled bug.

When the process halts, Java buffers in the heap or process native memory vanish. Streams and channels may never close; `finally` blocks, shutdown hooks, and try-with-resources are not guaranteed to execute in every abrupt termination.

However, data successfully handed off to the kernel generally stays in the OS page cache. The kernel can proceed with writeback after the process disappears. Consequently, if a `write` call returned, the process dying immediately afterward does not necessarily lose the just-written data. This differs sharply from data being durable across an OS crash or power loss.

### Example: Buffer Still Inside the JVM

```java
try (BufferedOutputStream out = new BufferedOutputStream(
        Files.newOutputStream(path))) {
    out.write(payload);
    // If the process is killed here, bytes may still be in the Java buffer.
}
```

If the process terminates before `flush()` or `close()`, data sitting in `BufferedOutputStream` can be lost because that buffer belongs to the process. Adding `flush()` moves bytes down to the underlying stream; that reduces loss risk under process failure, without proving durability against OS failure or power loss.

### What Survives a Process Failure?

| State When Process Dies | Typical Outcome |
|---|---|
| Bytes only in Java objects or buffers | Lost with the process |
| Bytes flushed to file descriptor and write system call succeeded | Kernel usually retains and writes back the data |
| `force`/`sync` returned successfully | Data sync requested per platform contract; still consider device and storage type |
| Temporary file written, not yet moved | Temp file may remain; target name still points to old version |
| Move completed | Target name usually points to new version; durability of directory change is a separate concern |

## 4. OS Failure: Kernel and Page Cache Are Lost

An OS failure can be a kernel panic, bugcheck, watchdog reset, hard reset, or severe crash rendering the OS unable to continue. When the kernel halts, RAM holding the page cache, dirty pages, and unwritten metadata is lost.

A successful `write()` call may mean only that the kernel accepted the data. If no synchronization mechanism was called and the OS crashes before writeback finishes, that data can vanish after reboot. The file system may need to replay its journal or run recovery to bring file system structures back to a consistent state.

File system journaling primarily protects file system metadata structures according to the specific journaling mode. It does not automatically make a multi-file business transaction atomic. For instance, the file system might recover valid directories and inodes while an application JSON snapshot still holds only half its content.

### Role of `force` and `sync`

When `FileChannel.force(true)` or `FileDescriptor.sync()` returns normally on a local file, the application has requested syncing updates covered by the API contract. This reduces the risk of losing data in an OS crash occurring after the sync, assuming a compliant file system and device.

If the application called only `flush()`, data may have left the JVM yet still sit in the page cache. An OS crash can wipe out unsynchronized changes. Hence, `flush()` and `force()` solve problems at two distinct layers.

## 5. Power Loss: Broader Scope Than OS Failure

Power loss can strike while the CPU is executing, the kernel is flushing page cache, the file system is updating metadata, or the device is flushing its own cache. Volatile RAM loses contents immediately when power drops. Volatile caches inside controllers or drives can also lose unprotected data.

Common risks include:

- Dirty pages in the page cache not yet written back.
- File system metadata with incomplete journals or checkpoints.
- Partially written blocks or sectors (*torn writes*) depending on device and file system limits.
- Controller/drive write caches losing contents on power cut.
- Data and metadata hitting storage in an order unexpected by the application.
- File content written while filename or directory entry was not durably stored.

A device with power-loss protection (PLP) can use capacitors or backup power to finish pending writes. However, verify which components PLP covers: NAND, DRAM cache, controller, RAID cache, or the entire storage path. Never assume a device has PLP based solely on product labels or SSD form factor.

### `force` Is Not Magic

`force` and `sync` request system synchronization. They cannot protect data against firmware that lies about flush completion, failing drives, faulty controllers, or power cuts on devices that fail to honor flush commands. Final guarantees are the sum of the API, operating system, file system, drivers, controller, and storage hardware.

For critical data, verify whether devices have power-loss protection, how write caches are configured, and whether RAID controllers have battery-backed/write-through caches. If storage is networked, understand at which point the server acknowledges a sync call.

## 6. Comparison Table of the Three Failure Models

| Aspect | Process Failure | OS Failure | Power Loss |
|---|---|---|---|
| JVM heap and Java buffers | Lost | Lost | Lost |
| Kernel page cache | Usually intact | Lost | Lost |
| Unflushed dirty pages | Kernel may write out | Lost | Lost |
| Volatile device cache | Device stays powered, usually finishes | Usually stays powered depending on crash/reset | May be lost |
| `finally`/shutdown hooks | Not guaranteed on abrupt kill | Do not run on kernel crash | Do not run |
| File system recovery | Usually unneeded as kernel keeps running | May need journal replay/check | May need journal replay/check |
| Successful `force`/`sync` | Data sync requested | Protected per local storage contract | Still depends on device honoring flush and PLP |
| Suitable test type | Process kill or child JVM crash | VM reset/kernel crash test | Power-cut test in controlled environment |

This table reflects general tendencies, not universal guarantees for every file system or device. When writing product requirements, state concrete assumptions instead of simply claiming "crash-safe."

## 7. Crash Consistency Differs from Application Consistency

**Crash consistency** concerns the state of data after an operation is interrupted at any point. After recovery, file structures and journals must be in a state the program can parse or detect errors in.

**Application consistency** concerns business correctness: related changes must all apply or all be discarded at transaction boundaries. A file system can be crash-consistent while business data remains inconsistent.

For example, suppose an application updates two files:

1. Write account A's balance.
2. Write account B's balance.
3. Write transfer history.

If the machine crashes after step 1, each individual file may still be structurally valid while the transfer transaction was only half-applied. Calling `force(true)` after each file does not create an atomic transaction across three files. Application-layer journals, transaction markers, copy-on-write snapshots, or recovery protocols are required.

## 8. Atomicity, Durability, and Ordering

Three properties are frequently confused:

- **Atomicity:** readers do not observe intermediate states of a publication operation; the change appears to happen completely or not at all per the operation's contract.
- **Durability:** after the system confirms commit, data remains intact across the promised failure model.
- **Ordering:** dependent writes reach storage in the sequence required for recovery.

For example, an atomic rename switches a filename from the old version to the new version in one step per provider support. Yet if temporary file content was not forced prior to renaming, the target name may end up pointing to non-durable content. Conversely, forcing the temporary file before moving syncs the file data, yet does not guarantee the new directory entry survives power loss.

A snapshot replacement workflow typically requires this order:

1. Create a temporary file in the same directory as the target.
2. Write all data and flush any application buffers.
3. Call `force(true)` on the temporary file.
4. Check schema, version, and checksum.
5. Publish with `ATOMIC_MOVE` if supported by the provider.
6. Sync directory metadata via a platform mechanism if durability requirements cover renames.

Java NIO provides no portable way to `fsync` directories across all operating systems. Document this limitation in the design and test on the target platform.

## 9. Guarantee Scope of Java APIs

| API | Primary Protection | Does Not Guarantee by Itself |
|---|---|---|
| `BufferedOutputStream.flush()` | Bytes leave application buffers | Data durable on storage device |
| `FileOutputStream.close()` | Completes/releases stream | Business commit or absolute power-loss durability |
| `FileDescriptor.sync()` | Requests syncing data and attributes tied to descriptor | Multi-file transactions, portable directory `fsync`, failing hardware |
| `FileChannel.force(false)` | Requests syncing file content | Unneeded metadata, parent directory, transactions |
| `FileChannel.force(true)` | Requests syncing file content and metadata | Directory metadata, multi-file atomicity, buggy firmware |
| `Files.move(..., ATOMIC_MOVE)` | Requests atomic move per provider | Durability of unforced data or directory entries |
| Backup | Copy for recovery when primary fails/is lost | Consistency if backed up during concurrent writes without a snapshot protocol |

APIs must be used in the right sequence. If buffered, flush before `force`/`sync`. If atomic replacement is needed, force the temporary copy before moving. If multi-record transactions must recover, use commit markers and a replay protocol.

## 10. Example: Writing a Recoverable Snapshot

The following example writes serialized bytes to a temporary file, syncs file content and metadata, and then requests an atomic move. It illustrates the sequence; existing-target replacement behavior and directory entry durability must still be verified on the deployment provider.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishSnapshot(Path target, byte[] encoded)
        throws IOException {
    Path absolute = target.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, ".snapshot-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(encoded);
            while (buffer.hasRemaining()) {
                int count = channel.write(buffer);
                if (count == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        validateSnapshot(temp);
        Files.move(temp, absolute, StandardCopyOption.ATOMIC_MOVE);
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
```

`validateSnapshot` represents re-reading and validating the format. The sample omits `REPLACE_EXISTING`; with `ATOMIC_MOVE`, existing-target handling depends on the provider. When replacing an existing target name, verify exact behavior and never silently fall back to copy/delete if atomicity is mandatory. In production, cleanup in `finally` must ensure temp-deletion failures do not mask the primary exception; additionally, implement orphan-file cleanup because `finally` will not run during OS crashes or power loss.

This workflow lowers the chance of publishing a partially written snapshot. For stronger power-loss resilience, also evaluate syncing directory entries after the move and verifying device flush compliance.

## 11. Journals and Commit Markers

For continuously updated data, an append-only journal enables recovery on top of older snapshots. A journal record typically comprises:

```text
+----------+----------+----------+----------------+----------+
| length   | sequence | type     | payload        | checksum |
+----------+----------+----------+----------------+----------+
```

A transaction may span multiple records plus a commit marker. When writing:

1. Write the transaction's data records.
2. Write a commit marker linked to the transaction ID or final sequence.
3. Call `force`/`sync` per durability policy.
4. Confirm the transaction only after synchronization succeeds.

During recovery, apply only transactions having complete records, valid checksums, and a valid commit marker. A truncated trailing end of the journal may be skipped or truncated back to a valid boundary per policy. Checksum errors in the middle of the journal must be treated seriously; skipping over them and applying subsequent records can produce corrupt state.

If `force` fails, commit status may be uncertain: part or all of the bytes may have reached the device without the caller receiving confirmation. Use transaction IDs and idempotent operations so the next startup can inspect state and decide whether to replay.

## 12. Multi-File Consistency

Updating multiple files does not become transactional merely because each file is forced individually. For example, primary data updates while the index does not; or a manifest points to a new generation whose snapshot was never forced.

Common design approaches:

- **Write-ahead log:** persist intent/changes to a durable journal before updating primary structures.
- **Copy-on-write:** write a new data version, validate it, and flip a single pointer/manifest to publish.
- **Generation-based manifests:** write immutable generation snapshots, then update the active manifest.
- **Rebuildable indexes:** treat the journal as canonical truth and the index as derived data that can be reconstructed.

Every design must specify `force` ordering and commit points. Never assume Java call ordering equals durable on-disk ordering without appropriate synchronization barriers.

## 13. Backups and Failure Domains

Backups solve failures broader than single-write crash consistency: drive failure, accidental deletion, ransomware, prolonged software bugs, or total machine loss. However, backups must also be created consistently.

A copy taken while a writer mutates multiple files can capture mismatched versions. Use file system snapshots, writer locks, manifest generations, or brief write pauses to capture a consistent point. Backups should include checksums, sequence/version metadata, and periodic restore drills.

Separate failure domains:

- A copy in a different directory on the same drive gives zero protection if the drive fails.
- A copy on a different partition on the same physical device can still be lost simultaneously.
- A copy on another machine sharing the same power feed or storage backend still shares a failure domain.
- Offline or immutable copies reduce the risk of modification/deletion alongside primary data.

A backup that has never been restore-tested is insufficient proof that the system can recover. Measure both actual RPO and actual RTO.

## 14. Testing Process Failure

Process failures can be tested without crashing the operating system. Create a temporary directory and a dedicated child writer process; terminate the child process at defined points:

- After writing to Java buffers, before `flush`.
- After `flush`, before `force`/`sync`.
- After `force`/`sync`, before returning the result to the caller.
- After writing the temporary file, before `move`.
- After `move`, before updating caller-layer state.

After the child process halts, another test process reopens the files and verifies state. `Process.destroyForcibly()` can kill child processes on supported platforms; never rely on shutdown hooks for cleanup in such tests.

The goal is verifying that data still inside Java buffers is lost when the process dies before flushing, whereas data accepted by the kernel can usually still be written back. When testing post-`force` behavior, verify content and startup recovery protocols, but never mistake a process-kill test for an OS crash test.

## 15. Testing OS Failure

OS failure must wipe out kernel state, so killing a process is insufficient. Use test VMs or specialized test beds to simulate kernel crashes/resets after each point:

- After `write`, before `force`.
- After `force`, before commit marker or `move`.
- After commit marker and `force`.
- After atomic move, before directory metadata sync if the platform uses that step.

Once the VM reboots, inspect file system recovery, snapshots, journals, and indexes. Outcomes must match the failure model: unforced data may be lost; data forced on local storage is expected to survive per platform contract; uncommitted transactions must never be half-applied.

Never treat a clean reboot as an OS crash test. Normal shutdown gives the OS time to flush caches and finalize metadata, so it does not represent a kernel panic or hard reset.

## 16. Testing Power Loss

Power-loss testing carries risk of damaging equipment or test environments. Run it only in isolated systems with synthetic data and recovery plans. Methods may include:

- Test rigs with programmable power-cut controllers designed for power-fail testing.
- Test machines with controlled power switching and repeatable workflows.
- Testing backed by vendor tools and documentation for the file system/storage stack.
- Fault injection at the block device or virtual storage layer, if supported and if the simulation model is well understood.

Tests must cut power at multiple points during the write sequence, then boot back up and inspect the file system, data, checksums, sequences, and transaction markers. One random power cut is not enough; repeat across many runs because write timing and cache contents vary.

Never label `Process.destroyForcibly()`, `Runtime.halt()`, or stopping a container as a power-loss test. Those actions only stop a process or workload while the host kernel and storage hardware remain powered.

## 17. Test Matrix and Acceptance Criteria

| Test | How Failure Is Induced | Acceptance Criteria |
|---|---|---|
| Process kill before `flush` | Kill child JVM after buffered `write` | No commit reported; old version or valid recovery state remains |
| Process kill after `flush` | Kill child JVM after `flush`, before `force` | Do not assume OS-crash durability; restart on same OS may see kernel-accepted bytes |
| Process kill after `force` | Kill child JVM right after `force` succeeds | Content reads back accurately on same OS and local storage per contract |
| OS crash before `force` | Reset VM/kernel with unforced dirty data | Tolerate loss of uncommitted data; recovery applies no partial data |
| OS crash after `force` | Reset VM/kernel after `force` succeeds | Committed data remains under local file system/provider assumptions |
| Power loss after `force` | Cut power to test device after `force` | Verify device honors flush/PLP; committed data meets published commitment |
| Crash between two files | Halt after forcing first file, before second | Recovery applies or discards entire transaction per protocol |
| Backup restore | Restore backup into isolated environment | Snapshot, journal, index, and sequences consistent; service reads cleanly |

Criteria must be defined prior to running tests. For example, if the product allows losing at most one second of data, tests must measure actual lost data windows against RPO; never mark a run as passed merely because the application starts up again.

## 18. Recording State and Reporting Success

A repository API must not return success right after `write()` if its contract promises durable data. Define the contract clearly:

- `written`: bytes handed down to the underlying I/O layer.
- `flushed`: application buffers pushed out.
- `durable`: synchronization call returned normally within the published failure model.
- `committed`: entire transaction reached the commit boundary and is recoverable per protocol.

These states do not necessarily have to appear as enums in the public API, yet they must be unambiguous in the design. If `force` throws an error, transaction state may be *uncertain*: data may have been partially or fully written without caller confirmation. In that case, use the transaction ID to look up state after recovery rather than blindly retrying non-idempotent operations.

Operational logs should record transaction IDs, sequences, `force` timestamps, `move` results, and I/O errors. Avoid logging sensitive payloads. These records clarify whether a failure struck before or after the commit boundary.

## 19. Assumptions to Document in the Design

A persistence design document should explicitly specify:

- Whether the system must survive process failures, OS failures, or power loss.
- Storage type: local disk, SSD/NVMe, RAID, VM disk, or network file system.
- Synchronization APIs used and invocation timing.
- Whether devices have volatile write caches or PLP, and who manages cache settings.
- Atomicity level of rename/move on the target provider.
- How directory metadata is synchronized if required.
- RPO/RTO and maximum allowable data loss.
- Procedures for journal replay, snapshot recovery, and backup restore.
- How crashes are tested in each failure domain.

If power-loss durability cannot be guaranteed on current storage, explicitly state that the system commits only to a lower tier. An accurate, testable guarantee is far more valuable than a blanket "zero data loss" claim devoid of engineering assumptions.

## 20. Final Checklist

Before shipping a persistence mechanism, verify:

- Are process failure, OS failure, and power loss distinguished in requirements?
- Is it clear at every step whether data sits in Java buffers, page cache, or the device?
- Are application buffers flushed before `force`/`sync`?
- Are commits acknowledged only after synchronization and commit protocols complete?
- Are snapshots written to temporary files and published using atomicity truly supported by the provider?
- Have directory metadata and cross-platform `fsync` limits been assessed?
- Do journals include sequences, framing, checksums, and commit markers?
- Can multi-file transactions recover all-or-nothing?
- Do storage hardware and network file systems satisfy the promised failure model?
- Are process kills, OS crashes, and power loss tested separately?
- Have backups been restore-tested and RPO/RTO measured?
- Are synchronization errors and uncertain commit states handled safely?

Process failures destroy process memory while typically letting the kernel continue processing accepted data. OS failures wipe out the page cache and unsynchronized kernel state. Power loss can additionally discard volatile caches inside controllers or storage drives. By properly separating these three failure models, a Java application can select matching levels of flushing, `force`/`sync`, journaling, atomic replacement, backups, and testing—resulting in concrete, bounded, and verifiable durability commitments.
