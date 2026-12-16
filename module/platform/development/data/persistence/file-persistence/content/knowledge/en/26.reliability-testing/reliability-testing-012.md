# Distinguishing Process Crash Simulation from Real Power-Loss Validation

A file-writing test may pass when the process is killed yet still fail if the machine loses power while the device is writing. Both scenarios are often loosely referred to as "crash tests," yet they test entirely different failure layers.

When a process dies abruptly, the operating system usually stays alive. The kernel retains its page cache, filesystem journal, and I/O queues; data the application has not yet flushed to the device may still be flushed after the process exits. On power loss, the kernel, RAM, controllers, and volatile device caches can lose uncommitted state. A file that was written or even closed may not survive a reboot.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, atomic write guarantees, `FileChannel.force`, renames, manifests, WALs, checksums, and crash recovery must be validated under the right fault model. Simulating process crashes is practical and runs frequently in CI. Real power-loss validation requires a controlled hardware environment where test data can be destroyed safely and must be engineered separately.

This lesson helps distinguish failure layers, build crash-point tests, understand the limits of `force()` and atomic rename, design post-recovery oracles, and organize safe power-loss testing on real hardware.

## 1. Failure layers are not equivalent

A storage system spans multiple layers: application, runtime/JVM, kernel, filesystem, driver, controller, storage device, and power supply. Each failure class drops a different slice of state.

| Fault model | What stops or loses state? | What typically survives? |
|---|---|---|
| Application exception | One operation or thread fails | JVM, kernel, page cache, and device stay running |
| Process crash/kill | A process and its threads terminate | Kernel, filesystem, caches, and other processes stay running |
| JVM crash | Runtime/JVM stops abnormally | Kernel and already-submitted I/O may continue |
| OS kernel panic / forced reboot | Kernel stops; RAM lost on reboot | Data genuinely persisted to device may survive |
| VM hard reset / power-off | Guest OS and VM RAM lost; backend depends on hypervisor/storage | Host cache or storage backend may still persist |
| Physical power loss | CPU, RAM, controllers, and caches lose power | Only data protected/durably written by the device is expected to survive |
| Device failure or lost volume | Part or all of media becomes inaccessible | Independent replicas/backups may survive |

A test proves behavior only under the fault model it actually creates. `kill -9` on a process does not prove the filesystem survives power loss. Shutting down a VM cleanly does not prove data survives power cuts either, because the guest gets time to flush and the hypervisor may hold caches.

### Process crash

A process crash happens when:

- The JVM receives `SIGKILL` or is terminated by the OS.
- A container is killed.
- `Runtime.halt()` is invoked.
- Native code aborts the process.
- The host machine remains operational while the application process terminates.

The kernel is not killed alongside the process. Dirty pages in the page cache may still flush to the device. File descriptors held by the process are closed by the kernel, yet closing descriptors does not guarantee durability.

### OS crash and power loss

A kernel panic or hard reset discards OS RAM state. Power loss can also discard volatile caches inside drives, RAID controllers, USB bridges, or hypervisor hosts. Outcomes depend on the entire stack, not Java code alone.

Therefore, whenever stating "crash-tested," reports must specify the crash class, injection method, storage stack, cache configuration, and evaluation oracle.

## 2. Distinguishing write, close, force, and atomic rename

A frequent source of confusion is that several operations look like "finished writing" while providing vastly different guarantees.

### 2.1. write does not equal durable

`OutputStream.write`, `FileChannel.write`, or `Files.write` may place bytes only into application or kernel buffers. When the call returns, data has been accepted at some layer, not necessarily written to non-volatile media.

Calling `flush()` on a stream typically pushes wrapper buffers down to the underlying stream; it does not automatically issue a device `fsync`.

### 2.2. close is not a universal durability guarantee

Closing a stream/channel releases resources and may flush wrapper buffers. Never treat `close()` as proof that data survives power loss.

If the protocol requires durability, invoke an appropriate API such as `FileChannel.force(true)` or a platform-specific equivalent, then test on the target filesystem and hardware.

### 2.3. FileChannel.force

`FileChannel.force(false)` requests forcing file content updates to storage per the API contract. `force(true)` requests forcing both content and associated file metadata. Which metadata scope is guaranteed can depend on the provider and platform.

`FileChannel`'s contract states that storage-device durability guarantees apply to files on local storage devices; for files on non-local devices, Java offers no equivalent guarantee. On NFS, SMB, or cloud-mounted filesystems, inspect provider semantics and verify independently on the real backend.

Example:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

This snippet forces the file after writing. It does not prove that a new directory entry, rename, catalog, or related files are also durable. Multi-file transactions must specify force ordering for each file and directory metadata.

The example uses `TRUNCATE_EXISTING` for brevity; in real replace protocols, write to a fresh temp file opened with `CREATE_NEW`, force it, and publish it. Never open an active file with `TRUNCATE_EXISTING` before a valid replacement generation exists.

### 2.4. Atomic rename and durability are distinct properties

Atomic rename generally ensures observers see either the old name or the new name rather than a half-updated name, within filesystem/provider semantics. It does not guarantee file contents were flushed prior to rename, nor that the rename itself survives power loss.

A publish protocol typically requires:

1. Create a temp file on the same filesystem as the destination.
2. Write complete contents.
3. Force the temp file.
4. Rename temp to target using atomic move if supported.
5. Force the parent directory if the platform offers a suitable mechanism.
6. Only then acknowledge commit per protocol.

`StandardCopyOption.ATOMIC_MOVE` can throw `AtomicMoveNotSupportedException`; Java NIO cannot promise atomic moves across every filesystem/provider. Never silently equate a non-atomic move with an atomic one.

### 2.5. Directory metadata requires separate handling

Creating, renaming, or deleting a file modifies directory entries. Forcing a data file does not necessarily force the directory entry. On some POSIX systems, native code can open a directory and call `fsync` on the directory descriptor. Java NIO provides no portable API guaranteeing uniform directory `fsync` behavior across all OSes/providers; opening a directory via `FileChannel` may fail or carry different semantics.

If the protocol depends on directory durability, specify a platform-specific implementation (e.g., JNI/JNA or a controlled native helper) and test on the target filesystem. Never claim directory entries are durable merely because file data was forced.

## 3. Write ordering and possible crash points

To verify crash consistency, document the protocol first and identify every point where a process can die.

Example snapshot replacement:

~~~text
1. create temp
2. write temp bytes
3. force temp
4. rename temp -> snapshot.current
5. force parent directory
6. update catalog/manifest
7. force catalog
8. acknowledge commit
~~~

Each step leaves an observable state upon restart. Define which states are permitted and which constitute corruption.

| Crash point | State observable after restart | What to verify |
|---|---|---|
| Before `create temp` | Only old snapshot remains | Old data stays readable |
| After `create temp` | Empty or incomplete temp exists | Temp never treated as committed |
| Mid `write temp` | Temp contains data prefix | Recovery ignores or cleans temp |
| After `write`, before `force` | Kernel may still hold dirty pages | Never claim commit |
| After `force temp` | Temp contents requested durable | Temp can recover or be published |
| After `rename`, before `directory force` | New name may not survive power loss | Recovery accepts old/new per protocol |
| After `directory force` | Namespace change requested durable | New name must point to complete file |
| Mid `catalog` update | Catalog may be old or new | Reconcile generation ID |
| After `catalog force`, before response | Commit may succeed without caller response | Retries must be idempotent |

Crash-point tests need an oracle for every point. Without knowing which states are legally allowed, tests merely inspect files without proving consistency.

## 4. Define invariants before writing crash tests

An invariant is a condition that must hold once recovery finishes, regardless of where in the protocol the crash occurred.

Example for generation-ID + checksummed snapshots:

- The active snapshot always points to a generation with a valid manifest.
- Content checksums match the committed manifest.
- The catalog never points to a temp file or unverified generation.
- Recovery never pairs a new generation's manifest with an old generation's data.
- If a commit was not acknowledged per protocol, post-restart state must be either the valid old generation or the valid new generation, never a mixture.
- Every committed operation ID behaves idempotently on retry.
- Temp files are never exposed as active backups.
- Old generations are never deleted before the new generation and catalog reach the durability boundary.

For append-only logs:

- Every acknowledged committed record stays intact after recovery.
- Incomplete tails can be truncated or skipped per framing protocol.
- Records with bad lengths, sequences, or checksums are rejected.
- Sequences never duplicate or jump in violation of the protocol.
- Replaying the same log repeatedly yields the same logical state.

For quota ledgers:

- Used bytes/files never exceed quotas.
- Uncommitted reservations are released or reconciled after crash.
- No published file vanishes completely from the catalog.
- If a file published yet the ledger lagged behind, reconciliation detects and repairs state from manifests/operation IDs.

Express invariants as automated assertions. Never rely on vague checks such as "the file looks fine" or "the application booted."

## 5. Simulating controlled process crashes

Process-crash tests can be automated in CI because they only require terminating a child process. The goal is verifying that the application does not depend on shutdown hooks, `finally` blocks, or normal-close cleanup.

### 5.1. Placing failpoints at protocol boundaries

Create a fault-injection point in test builds or via an injected interface:

~~~java
@FunctionalInterface
interface CrashInjector {
    void after(String step);
}

final class NoCrash implements CrashInjector {
    @Override
    public void after(String step) {
        // No-op during normal execution.
    }
}

final class HaltAtStep implements CrashInjector {
    private final String target;

    HaltAtStep(String target) {
        this.target = target;
    }

    @Override
    public void after(String step) {
        if (target.equals(step)) {
            Runtime.getRuntime().halt(91);
        }
    }
}
~~~

Invoke failpoints after each critical step:

~~~java
writeTemporaryFile(temp, payload);
crashInjector.after("after-write");

forceFile(temp);
crashInjector.after("after-force");

atomicPublish(temp, destination);
crashInjector.after("after-rename");

forceParentDirectoryIfSupported(destination.getParent());
crashInjector.after("after-directory-force");

writeAndForceCatalog(manifest);
crashInjector.after("after-catalog-force");
~~~

Step names form part of the test contract. Place each failpoint after a completed step rather than inside write loops if testing post-write boundaries. To test partial writes, add failpoints after specific chunk counts and log exact byte counts.

`Runtime.halt` kills the JVM immediately and bypasses shutdown hooks. Still, the kernel stays running and may flush dirty data. This is process-crash simulation, not power-loss simulation.

### 5.2. Running the writer in a child process

The parent test launches a separate JVM with the chosen failpoint:

~~~java
import java.io.IOException;
import java.time.Duration;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

static int runCrashChild(
        String javaExecutable,
        String classPath,
        String failPoint,
        Path testRoot,
        Duration timeout) throws Exception {

    Process process = new ProcessBuilder(
        javaExecutable,
        "-Dcrash.point=" + failPoint,
        "-cp",
        classPath,
        "example.CrashWriterMain",
        testRoot.toString()
    ).redirectErrorStream(true)
     .redirectOutput(testRoot.resolve("child.log").toFile())
     .start();

    boolean exited = process.waitFor(
        timeout.toMillis(),
        TimeUnit.MILLISECONDS
    );

    if (!exited) {
        process.destroyForcibly();
        process.waitFor(5, TimeUnit.SECONDS);
        throw new IOException("Crash child failed to exit in time");
    }

    return process.exitValue();
}
~~~

In the child `main`, read `crash.point`, accept the test root argument, construct the `CrashInjector`, and execute the real protocol on the isolated test directory. The parent asserts exit code 91 for the requested failpoint; any other exit code indicates a harness bug or unexpected child failure.

Never run this test against user data directories. Each test must create a fresh temporary root, distinct generation IDs, and clean up once the oracle finishes collecting evidence.

### 5.3. Process-crash test matrix

Crash the child after every boundary:

- After creating temp.
- After the first chunk and mid-chunks.
- After full write, before `force`.
- After forcing the file.
- After atomic rename.
- After directory force if supported by the implementation.
- After writing manifest/catalog.
- After forcing catalog.
- After commit, before sending response.
- Inside recovery or cleanup to verify idempotency.

After each kill, the parent starts recovery in a brand-new process, reusing zero objects or caches from the prior JVM. Verify filesystem invariants once recovery finishes.

### 5.4. Keep shutdown-hook tests separate from crash tests

A normally exiting process runs shutdown hooks and cleans up temporary files. This is useful for verifying graceful shutdown, yet does not represent a process crash.

Maintain two separate test groups:

- Graceful shutdown: resource closing, flushes, shutdown hooks, and cleanup execute as designed.
- Abrupt process termination: `Runtime.halt` or process kill; never assume cleanup callbacks run.

Testing only graceful shutdown lets cleanup code hide a broken protocol.

## 6. Verifying crash consistency after restart

Once the child process terminates, recovery tests must run the exact code path the real application uses on startup. Never write a simpler test parser instead of the real recovery implementation.

### 6.1. Verification procedure

1. Record the old generation and checksum before starting the operation.
2. Launch the child with an operation ID and failpoint.
3. Wait for abrupt termination.
4. Confirm the child process has exited and no writers still hold files.
5. Launch a fresh recovery process.
6. Run journal replay, manifest scanning, and reconciliation per startup protocol.
7. Read the catalog and verify all pointers.
8. Recompute checksums from actual bytes on disk.
9. Compare state against the defined valid outcome set.
10. Verify retrying the same operation ID creates no copies or duplicate records.

Never check only the exit code. A process can exit with the right code while failing to create the actual fault condition, skipping the failpoint, or failing to invoke recovery.

### 6.2. Oracle for atomic replacement

Suppose the old snapshot is generation `A` and the new file is generation `B`. Post-recovery permitted states are:

- `A` intact and catalog still pointing to `A`.
- `B` complete with valid checksum and catalog pointing to `B`.

Forbidden states:

- Catalog pointing to `B` while data holds only a prefix.
- Manifest `B` paired with `A`'s contents.
- Both `A` and `B` lost when the operation had not committed.
- Current snapshot pointing to an unverified temp file.
- Generation `B` treated as `ACTIVE` despite a bad digest.

If the protocol confirmed commit prior to crash, the invariant can be stricter: recovery must observe `B`. If the crash preceded commit, the protocol may allow `A` or `B` depending on the defined durability boundary; state this clearly in the specification.

### 6.3. Retries and idempotency

A crucial case is when commit became durable yet the response never reached the caller. The caller retries believing the request failed. Use operation IDs to identify operations:

- If the operation ID already committed, return the committed outcome.
- If the operation was mid-flight, recovery resumes or rolls back per protocol.
- If the operation does not exist, execute it fresh.
- Never create two generations for the same logical operation when exactly-once effect semantics are required.

Exactly-once over networks is built from idempotency keys and durable operation records, not by assuming requests arrive only once.

## 7. Validating WALs and append-only logs

WALs and append-only logs have distinct crash points: header, payload, checksum, commit marker, and checkpoint.

A framed record might look like:

~~~text
[length][sequence][type][payload][checksum][commit marker]
~~~

Recovery must determine which records are complete. Relying solely on EOF is insufficient if the format allows arbitrary record lengths or payloads.

### 7.1. WAL fault points

- After writing header.
- Mid-payload.
- After payload, before checksum.
- After checksum, before commit marker.
- After commit marker, before `force`.
- After forcing WAL, before applying data pages.
- After applying data, before forcing data.
- After forcing data, before checkpoint.
- Between updating checkpoint and catalog.

If the write-ahead protocol mandates durable WAL before data pages, tests must confirm data is never deemed committed before the WAL record is forced. Recovery must replay committed records and discard incomplete tails per framing rules.

### 7.2. Incomplete record tails

Truncated tails can happen on process crashes or power loss. Recovery must:

1. Read record headers with bounds checks.
2. Verify lengths are non-negative and within limits.
3. Read full payload, checksum, and commit marker.
4. Verify sequence and checksum.
5. If the tail is incomplete, truncate back to the last valid record offset or quarantine the bad slice per policy.
6. Force the log after truncating if recovery needs durable repairs.

Never truncate mid-log records with bad checksums. Mid-log corruption points to storage damage or software bugs; halt and quarantine to avoid silently losing data.

### 7.3. Checkpoints and replay

Test crashes while writing a new checkpoint. On restart, recovery must use either the old committed checkpoint or the complete new checkpoint. Never mix a new checkpoint's sequence with log segments already cleaned up under an non-durable checkpoint.

If checkpoints and log segments span multiple files, enforce write ordering: force log first, force temp checkpoint, publish checkpoint, force directory/catalog, and clean up old logs only after verifying the checkpoint. Crash-point tests must cover every boundary.

## 8. Why process kills do not simulate power loss

Suppose the application performs:

~~~text
write(file)
return success
~~~

Right afterward, the process is killed. The kernel stays alive and may flush dirty pages to disk within seconds. When the test restarts the process, data is usually present. This test proves only that data does not depend on process memory once accepted by the kernel.

On power loss, kernel RAM vanishes along with power. If writes were not flushed to non-volatile storage, data may disappear or survive only partially. Hardware can even report completion while data sits in volatile write caches if firmware or storage layers fail to flush properly.

None of the following are equivalent to physical power cuts:

- Calling `System.exit` or `Runtime.halt`.
- Sending `SIGKILL` to the JVM.
- Killing a container while the host kernel stays up.
- Closing an SSH session or terminal.
- Normal OS shutdown.
- Guest-initiated VM reboot.
- Restarting the application on the same OS.

VM hard resets help test guest filesystem recovery and virtual-disk write ordering. Still, host hypervisors, host page caches, storage controllers, or remote storage backends can continue flushing after the guest halts. Thus, VM crash tests alone do not prove physical power-loss durability.

### Complementary test layers

| Test | Good at catching | Cannot prove |
|---|---|---|
| Exception/failpoint | Cleanup, rollback, partial-op logic | Complete loss of process state |
| Process kill | Independence from shutdown hooks; post-exit recovery | Loss of kernel page cache and device caches |
| Kernel panic / VM hard reset | Filesystem journals and recovery after guest OS memory loss | Physical host/device cache power loss |
| Physical power cut | Full-stack behavior on real power loss | Other drives, firmware, or filesystems |
| Device/controller fault injection | Specific flush, write, media, and ordering errors | Failure modes outside simulated scope |

## 9. Real power-loss validation on hardware

Power-loss validation belongs in an isolated lab environment. It can corrupt filesystems or wipe all data on test drives.

Never run power-cut tests on workstations, drives holding user data, production hosts, shared volumes, or hardware holding the sole copy of backups. Use disposable machines, drives, and datasets, keeping baseline images/seeds to re-image the lab between rounds.

### 9.1. Components of a test lab

A setup may include:

- Dedicated test machine matching production filesystem, kernel, JDK, and storage stack.
- Target SSD/HDD or controller models and firmware.
- Power controllable via programmable PDU or external relay.
- Independent coordinator host logging exact power-cut trigger timestamps.
- Out-of-band management channel for test logs; never store sole test logs on the drive about to lose power.
- Datasets tagged with generation IDs, sequence numbers, checksums, and expected commit records.
- Volume cloning/imaging tools for pre- and post-test snapshots.
- Procedures to reboot, capture filesystem state, and execute recovery oracles.

If the application runs on RAID, SAN, NVMe-oF, virtual disks, or cloud block storage, tests must mirror that exact failure domain and caching stack. A direct NVMe drive does not represent a RAID controller or remote storage.

### 9.2. Recording the storage stack configuration

Tie every test result to a reproducible configuration:

- Drive model, firmware, and serial/asset ID.
- Controller/HBA/RAID firmware and battery/flash-backed cache status.
- Kernel, filesystem, mount options, and driver versions.
- JDK/JVM version, application build, and file APIs used.
- Device write-cache state (enabled/disabled) and verifiable flush/FUA policies.
- Hypervisor, virtual disk mode, host cache policy, or storage backend.
- UPS, PSU, and device power-loss protection (PLP) details.
- Filesystem journal mode, barrier settings, and related options.

Changing firmware, controllers, mount options, JDKs, or storage backends invalidates older results as representative evidence. Track configurations in a compatibility matrix.

### 9.3. Designing test workloads

Generate workloads that explicitly identify committed operations:

~~~text
generationId
operationId
sequenceNumber
payloadLength
payload
checksum
commitMarker
~~~

Every operation gets a unique ID and checksum covering payload plus protected metadata. Write a commit record once the protocol finishes; return success to callers only after the commit record and force boundary succeed.

Externally from the test machine, log which operation IDs received success. After power returns:

- Every acknowledged operation must remain intact with valid checksums per durability contract.
- Unacknowledged operations may survive or vanish depending on protocol, yet must never create mixed states.
- Sequences and generations must never duplicate or violate ordering.
- Catalogs/manifests must point to complete generations.
- No valid commit marker may exist for a truncated payload.
- Recovery must finish before the oracle grades final state.

Success logs must reside on an independent coordinator machine or out-of-band channel. Writing success logs solely to the volume being powered down risks losing the test evidence itself.

### 9.4. Cutting power at multiple points

Test at least:

1. Mid-write-chunk.
2. After `write` returns, before `force`.
3. While `force` is running.
4. Immediately after `force` returns.
5. After forcing file, before rename.
6. During rename/publish.
7. After rename, before directory durability step.
8. After directory force, before catalog commit.
9. While forcing catalog/WAL.
10. After durable commit, before returning caller response.

Do not cut power only once at one fixed offset. Repeat many times with jittered delays around boundaries, varied payload sizes, and varied cache states. When targeting cuts specifically during `force`, trigger the relay via an independent out-of-band signal; application log timestamps alone do not prove power dropped during the syscall window.

### 9.5. Post-power-restoration procedure

1. Capture boot logs and filesystem recovery messages.
2. Never run automatic cleanup or repair before preserving initial evidence.
3. Clone/image the volume to preserve its raw post-crash state whenever possible.
4. Mount per approved lab procedures; log journal replays or filesystem errors.
5. Run application recovery against an appropriate copy.
6. Verify manifests, records, sequences, checksums, and commit markers.
7. Reconcile against the external success ledger.
8. Record missing files, corrupted files, metadata drift, recovery time, and hardware errors.
9. Restore the baseline image before the next test round.

If the filesystem needs repair, capture an image beforehand. Repair utilities modify metadata and destroy root-cause evidence.

## 10. Understanding caches, flushes, and power-loss protection

Power-loss tests frequently expose gaps between "write returned" and "data is durable." Understand every cache layer involved:

~~~text
Java buffer
    |
    v
Kernel page cache
    |
    v
Filesystem journal / block layer
    |
    v
Controller cache
    |
    v
Device volatile write cache
    |
    v
Non-volatile media
~~~

A `force`/`fsync` request must propagate through every relevant layer, and the hardware must honor the flush contract. If any layer lies about flush completion or contains firmware bugs, the application cannot fix it by calling `force` more often.

### 10.1. Write caches and power-loss protection

Devices often use volatile write caches for speed. Losing power before flushing caches to NAND/platters loses data. Some enterprise SSDs include power-loss protection (PLP) capacitors to finish in-flight writes using reserve energy; not every drive has this capability.

RAID controllers also cache writes. Battery-backed or flash-backed caches can protect writes across power loss, yet require monitoring battery health, firmware, write-back mode, and degraded warnings. Never infer PLP from a model name or marketing materials.

### 10.2. Flush, barriers, and FUA

Filesystem/block layers can use flushes or Force Unit Access (FUA) to enforce ordering/durability. Actual behavior depends on drivers, controllers, and devices. Disabling write caches or toggling barriers can shift performance drastically; adjust settings only after understanding semantics and testing.

Never infer durability from throughput benchmarks. A fast drive may simply be acknowledging writes from a volatile cache. Verify configuration and execute appropriate power-cut tests.

### 10.3. Calling force repeatedly does not create transactions

Forcing after every chunk adds overhead without turning multi-file updates into an atomic transaction. You still need write ordering and a commit protocol:

- Force WAL/intent records before mutating data when using write-ahead logging.
- Force data files before publishing pointers/catalogs.
- Force directory metadata via platform mechanisms when required by protocol.
- Delete old generations only after new generations and catalogs pass durability boundaries.
- Recovery must separate committed from uncommitted operations.

## 11. OS crashes, VM hard resets, and fault injection

Physical power cuts are not the only option beyond process kills. Kernel panics, VM hard resets, and fault-injection tools exercise intermediate layers.

### 11.1. Kernel panics and hard resets

A kernel panic or forced reset discards guest OS RAM, testing filesystem journal recovery and guest write ordering. Keep in mind:

- Normal reboot/shutdown commands may flush buffers before stopping.
- VM hard resets usually skip guest shutdown, yet the host remains running.
- Hypervisors can retain caches or finish virtual-disk writes after the guest resets.
- VM snapshot/revert restores disk state via hypervisor mechanics unlike physical drives.
- Network storage backends still retain server-side caches.

State clearly whether a test used a hard reset, VM power-off, or snapshot revert. Never lump them under one vague "power failure" label.

### 11.2. Fault injection at the I/O layer

Tools or filesystem test harnesses can simulate:

- Read/write I/O errors.
- Short writes or errors.
- Failed flushes.
- I/O timeouts or severe latency spikes.
- Corrupted blocks or misreads.
- Device disappearing while files remain open.
- Filesystem returning `ENOSPC` or quota exceeded.

These tests validate error handling, retries, rollbacks, and quarantine logic. However, returned I/O errors do not model a device falsely acknowledging a flush and later losing volatile cache on power cut. Distinguish "I/O returned an error" from "I/O claimed success yet volatile cache was lost."

### 11.3. Testing multiple configurations

Clean results on `ext4` do not prove equivalent durability for the same protocol on `NTFS`, `APFS`, `XFS`, `ZFS`, `NFS`, or cloud block storage. Maintain a compatibility matrix across OSes, filesystems, mount options, providers, and hardware targets.

For multi-platform applications, document clearly:
- Guarantees provided by Java APIs.
- Guarantees dependent on filesystem/provider.
- Native steps required for directory durability.
- Environments tested for process crashes.
- Environments tested for OS crashes or physical power loss.

## 12. Fault-model test matrix

Each test case should log fault class, injection point, initial state, oracle, expected result, and environment configuration.

| Fault model | Injection mechanism | Verification scope | Suitable cadence |
|---|---|---|---|
| Exception injection | Throw exception after each step | Cleanup, rollback, error paths | Every build |
| Process halt | `Runtime.halt` at failpoint | Recovery after process exit without shutdown hooks | Every build/CI |
| External process kill | Parent terminates child | Process supervision and restarts | CI or nightly |
| Kernel panic / VM reset | Ungraceful guest reset | Filesystem journals and guest recovery | Nightly/lab |
| I/O fault injection | Simulate write/flush errors, timeouts | Error propagation, retries, quarantine | Nightly/lab |
| Physical power cut | Relay/PDU cuts hardware power | Full storage-stack durability | Lab per release / hardware change |
| Device failure | Remove/disable drive or volume per lab protocol | Off-device replicas, backups, recovery | Periodic lab |

Do not run the full physical power-cut matrix on every commit. Process-crash tests run fast and frequently; power-loss tests demand lab time, hardware, and re-imaging workflows. Re-run them whenever major changes affect filesystems, kernels, drivers, controllers, firmware, mount options, or durability protocols.

### Coverage by operation

| Operation | Exception | Process kill | OS/power loss |
|---|---:|---:|---:|
| Write new file | Yes | Yes | Yes |
| Replace via temp + rename | Yes | Yes | Yes |
| Force file | Yes | Yes | Yes |
| Force directory | Yes | Yes | Yes |
| Append WAL and commit marker | Yes | Yes | Yes |
| Checkpoint and clean old logs | Yes | Yes | Yes |
| Update manifest/catalog | Yes | Yes | Yes |
| Quota reservation and publish | Yes | Yes | Yes |
| Publish backup generation | Yes | Yes | Yes |
| Multi-step generation deletion | Yes | Yes | Yes |

A single operation can require multiple failpoints. For instance, file replacement needs testing after write, force, rename, directory force, and catalog update.

## 13. Building oracles and reporting results

An oracle defines whether post-recovery data is valid. Keep it as independent from the write code path as possible.

### 13.1. Verifiable test data

Test fixtures can embed:

- Magic/version.
- Operation ID and generation ID.
- Monotonically increasing sequence number.
- Payload length.
- Recognizable payload patterns.
- Checksum or digest.
- Commit marker and commit sequence.

Never verify only file existence. Read back complete payloads, checking lengths, checksums, generation IDs, sequences, and manifests. When formats checksum per chunk, verify each chunk to localize damage.

### 13.2. Result classification

Classify every operation post-crash:

| Outcome | Meaning |
|---|---|
| Committed and valid | Operation was acknowledged and data remains intact |
| Not committed and absent | Operation never committed and left no active data |
| Not committed but recoverable temp | Temp remains, yet recovery knows it is uncommitted |
| Committed but missing/corrupt | Durability contract violation |
| Mixed generation | Manifest/catalog/data belong to differing generations |
| Unknown | Oracle lacks enough data to decide; test must fail or be investigated |

Never automatically assume every operation missing a response failed. Commits can become durable right before process/network death. Idempotency records and operation IDs resolve true outcomes.

### 13.3. Storing evidence off the test device

Reports per run should preserve:

- Test run ID and random seed.
- Fault model and failpoint.
- Operation IDs that received success.
- Timestamps of write/force/rename calls and power-cut trigger.
- Device, firmware, filesystem, kernel, JDK, and mount options.
- Boot/recovery logs.
- Oracle results and any checksum mismatches.
- Recovery duration and repair actions taken.
- Evidence volume image/snapshot when failures occur.

Store evidence on the coordinator host or independent storage. Keeping logs and expected outcomes on the device undergoing power cuts risks losing both data and evidence.

### 13.4. Pass/fail criteria

A test PASSES only if:

- All acknowledged committed operations satisfy the durability contract.
- All uncommitted operations resolve to allowed states.
- Zero mixed generations or acknowledged records with bad checksums appear.
- Recovery completes within target time bounds.
- Retries create zero duplicate effects.
- Zero temp files are exposed as active data.
- All unexpected errors are recorded rather than ignored.

Zero observed failures in one run does not prove zero failure probability. Document trial counts, hardware models, power-cut positions, and test boundaries so readers understand the scope of conclusions.

## 14. Example CI structure for process-crash tests

A test can loop over the same protocol across distinct failpoints. Use a separate temporary root per iteration so results never depend on previous runs.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;

static void verifyEveryCrashPoint(
        String javaExecutable,
        String classPath,
        Path testRoot,
        List<String> failPoints) throws Exception {

    for (String failPoint : failPoints) {
        Path runRoot = Files.createTempDirectory(
            testRoot,
            "crash-" + failPoint + "-"
        );

        boolean passed = false;
        try {
            seedOldGeneration(runRoot);

            int exitCode = runCrashChild(
                javaExecutable,
                classPath,
                failPoint,
                runRoot,
                Duration.ofSeconds(30)
            );

            if (exitCode != 91) {
                throw new AssertionError(
                    "Child did not stop at failpoint "
                    + failPoint + "; exitCode=" + exitCode
                );
            }

            runRecoveryInFreshProcess(javaExecutable, classPath, runRoot);
            assertStoreInvariants(runRoot);
            assertRetryIsIdempotent(runRoot);
            passed = true;
        } finally {
            // Retain failed runs for investigation; clean up only passing runs.
            if (passed) {
                deleteTestTree(runRoot);
            }
        }
    }
}

static void seedOldGeneration(Path root) throws Exception {
    // Create valid generation A and point catalog to A.
}

static void runRecoveryInFreshProcess(
        String javaExecutable,
        String classPath,
        Path root) throws Exception {
    // Launch recovery main in a new JVM with explicit root.
}

static void assertStoreInvariants(Path root) throws Exception {
    // Verify manifest, catalog, generation, checksums, and operation state.
}

static void assertRetryIsIdempotent(Path root) throws Exception {
    // Retry same operation ID; verify no duplicate generation/record is created.
}

static void deleteTestTree(Path root) throws Exception {
    // Use a cleanup visitor that does not follow symbolic links.
}
~~~

This skeleton outlines test structure; seed, recovery, assertion, and cleanup helpers must call real application implementations. Never build a mock recovery solely to make tests pass.

In `runCrashChild`, pass `runRoot` in child arguments so the writer targets the exact test directory. Redirect stdout/stderr to a log file in `testRoot` or drain pipes concurrently. Never let children write large logs into unread pipes, as full pipe buffers can block the child before reaching the failpoint.

### 14.1. Exercising all failpoints

Example list:

~~~java
List<String> failPoints = List.of(
    "after-create-temp",
    "after-first-chunk",
    "after-write",
    "after-force",
    "after-rename",
    "after-directory-force",
    "after-catalog-force",
    "after-commit-before-response"
);
~~~

Failpoint names must match hooks wired into the writer. If a failpoint is never reached, the child may exit cleanly with code 0; tests must treat that as a test-configuration failure rather than a pass.

### 14.2. External process kill

To test process supervisors or container runtimes, have the parent wait for the child to emit a marker via pipe/socket and then terminate the child externally. Markers prove only that execution reached a line of code; they do not prove data became durable. Log "reached failpoint" and "received success response" markers separately when comparing outcomes.

`Process.destroyForcibly` on Windows and `SIGKILL` on Unix carry process-termination semantics; neither halts the kernel. Never use such tests to claim power-loss durability.

## 15. Designing a physical power-cut campaign

Power-loss testing should be a structured campaign rather than ad-hoc power pulling.

### 15.1. Pre-run preparation

- Confirm the test device and all data on it are disposable.
- Use a dedicated test machine with zero mounts or shares touching production.
- Capture a baseline image and checksums.
- Verify the relay/PDU can be controlled independently and has an emergency stop.
- Verify power is truly cut at the device under test; a UPS or battery backup can keep drives powered.
- Verify power-on recovery and filesystem restoration procedures beforehand.
- Document operator, test window, hardware, firmware, and runbook.
- Never start without a lab recovery procedure and defined blast radius.

### 15.2. Selecting power-cut windows

Combine two approaches:

- **Deterministic cuts:** the application signals over an out-of-band channel upon hitting a chosen failpoint; the controller drops power right after the signal.
- **Randomized cuts:** the controller picks random delays across a workload window to hit intervals lacking hooks.

Deterministic cuts ease bug reproduction; randomized cuts uncover unanticipated interleavings. Record delays, trigger moments, and actual power-loss moments. Never infer ordering solely from timestamps on the machine losing power, because clocks and logs can be lost or skewed.

### 15.3. Iterations and varying parameters

Systematically vary one factor at a time:

- Small, medium, and large payloads.
- Single files, multiple files, and multiple generations.
- Write cache enabled vs. disabled per supported configuration.
- PLP vs. non-PLP drives when comparing behavior.
- Supported filesystems and mount options.
- Crashes during write, force, rename, and catalog updates.
- Single writer vs. concurrent writers per concurrency protocol.

Avoid changing multiple variables simultaneously when isolating root causes. Once a bug surfaces, lock down the seed and environment to reproduce before fixing.

### 15.4. Post-test analysis

On mismatch:

1. Preserve the raw image of the failing volume.
2. Preserve the external success ledger and relay logs.
3. Identify the last operation acknowledged with success.
4. Identify the failpoint and force/rename/catalog states.
5. Classify data loss, torn writes, metadata loss, ordering violations, and filesystem corruption.
6. Inspect kernel/controller/device logs.
7. Reproduce on identical firmware and configuration.
8. Test protocol fixes or storage-stack adjustments.
9. Re-run the entire relevant campaign, not just the single failing seed.

Never erase evidence by reformatting immediately after a failure. Image/clone first, then restore the baseline.

## 16. Common design flaws in durability testing

| Mistake | Why it is wrong | Remedy |
|---|---|---|
| Calling process kill a power-loss test | Kernel and device caches keep running | Specify fault model; use physical cuts for power-loss claims |
| Using clean shutdown to simulate crashes | OS gets time to flush and unmount | Use abrupt termination matching the target layer |
| Assuming `close`/`flush` equals durable | Buffers may reach only the kernel | Define `force` boundaries and test on hardware |
| Assuming atomic rename is power-safe | Namespace atomicity does not enforce directory durability | Force data, rename, and directory metadata per protocol |
| Testing only post-commit | Misses partial writes and dangerous windows | Place failpoints after every step |
| No invariant/oracle | Tests check only file existence | Validate generations, checksums, sequences, and catalogs |
| Reading back inside the same process | Old caches/objects mask bugs | Restart fresh process; reboot guest/host for OS crashes |
| Storing success logs on the powered-down volume | Evidence itself can vanish | Store ledgers off the test machine |
| Testing only once | Misses timing/interleaving coverage | Repeat many times with controlled seeds and delays |
| Testing on a VM and claiming physical durability | Host/backend caches may stay alive | Scope conclusions or test on physical drives |
| Running power cuts on production | Risks destroying live data | Use disposable lab hardware only |
| Running `fsck`/repair before cloning | Alters raw evidence | Image the volume before repairing |
| Deleting old generation right after rename | New catalog/dir entry may not be durable yet | Keep old generations past commit boundaries |
| Not testing retries after lost responses | Risk of duplicate operations | Use operation IDs and idempotency assertions |

## 17. Checklist for a reliability test report

An actionable report must include:

**Scope**
- Durability goals and invariants.
- Fault model: exception, process kill, kernel panic, VM reset, or physical power cut.
- Layers covered and layers explicitly uncovered.

**Environment**
- OS/kernel, filesystem, mount options.
- JDK/JVM and application build.
- Device, firmware, controller, cache, PLP.
- Hypervisor or remote storage backend if any.
- Test root and baseline restoration method.

**Execution**
- Failpoints, random seeds, and delays.
- Operation IDs, generation IDs, and sequence ranges.
- Write/force/rename/catalog steps.
- How commit success was determined.
- Iteration counts and varied parameters.

**Results**
- Recovery result and invariant pass/fail status.
- Checksum, sequence, manifest, and catalog consistency.
- Any acknowledged operations lost or corrupted.
- Temp/orphan files and reconciliation status.
- Filesystem/device errors and recovery times.
- Images, kernel logs, relay logs, and external success ledgers.

**Conclusions**
- Guarantees verified under which exact fault models.
- Configurations tested.
- Unverified limitations.
- Regression tests to retain.
- Required software or storage-stack changes.

Never claim "power-loss safe" from a process-crash suite alone. State narrow conclusions, such as "passed process-kill matrix on Linux/`ext4` under configuration X" or "passed power-cut campaign on device Y / firmware Z across N iterations."

## 18. Principles to remember

- Always state the exact fault model; process crashes, OS crashes, and physical power loss differ.
- Process kills terminate only the process; kernel page caches and device caches can keep flushing.
- `Runtime.halt` skips shutdown hooks without halting the kernel.
- `write`, `flush`, `close`, and `force` have distinct semantics.
- `FileChannel.force(true)` requests forcing file data and metadata per API contract; it does not atomically commit multiple files.
- Atomic rename and durability are distinct properties.
- Directory entries may need separate durability steps; Java NIO offers no portable directory `fsync`.
- Define invariants and oracles before writing crash-point tests.
- Place failpoints after create, chunk write, force, rename, catalog, and commit.
- Recovery tests must run in a fresh process executing the real startup recovery code.
- Retries after commit-before-response must be idempotent.
- WAL recovery must separate committed records from incomplete tails.
- VM hard resets test guest recovery, though host caches may remain alive.
- I/O fault injection does not model volatile caches losing power.
- Physical power cuts require disposable labs, independent relays/PDUs, and external success ledgers.
- Test the real target hardware, controllers, firmware, filesystems, mount options, and cache policies.
- Never run power-cut tests on production or sole-copy data volumes.
- Clone/image evidence before running repairs.
- Repeat runs and log seeds, failpoints, delays, hardware, and results.
- Make durability claims strictly within the configurations and fault models actually verified.

## Self-check exercises

1. Why does `SIGKILL` on a process fail to simulate power loss?
2. How does a live kernel page cache affect outcomes after a process crash?
3. How do `write`, `flush`, `close`, and `FileChannel.force` differ?
4. Does `force(true)` guarantee that a new directory entry after rename is durable?
5. Why does atomic rename not automatically imply power safety?
6. Which failpoints belong in a temp-write-and-rename protocol?
7. Which invariant proves the catalog never points to an incomplete generation?
8. Why must recovery run inside a fresh JVM?
9. How do you handle an operation that committed before the caller received a response?
10. How does an incomplete WAL tail differ from a mid-log checksum error?
11. What can a VM hard reset verify, and what does it fail to prove?
12. How does I/O fault injection differ from a physical power cut?
13. Why must the external success ledger live off the device under test?
14. Which SSD/controller/filesystem attributes must be recorded?
15. Why must volumes be cloned before running filesystem repair?
16. When is testing directory durability with a native helper necessary?
17. How do you distinguish committed, uncommitted, and mixed-generation outcomes?
18. Which hardware or software changes mandate re-running a power-loss campaign?

Reliability testing has value only when its conclusions match the exact failure class injected. Process-crash tests verify recovery after a process disappears; OS-crash tests extend coverage to kernel and filesystem behavior; power-cut tests validate the entire data path down to hardware when power drops. Combining explicit invariants, controlled failpoints, independent oracles, and safe hardware labs accurately establishes the true durability limits of a file store.
