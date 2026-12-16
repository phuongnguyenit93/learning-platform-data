# Verifying Provider Support for Locking and Atomic Operations

## Lesson Objectives

Java NIO provides APIs such as `FileChannel.lock`, `FileChannel.tryLock`, `FileChannel.force`, and `Files.move` with `ATOMIC_MOVE`. However, an API's presence in the JDK does not mean the deployed filesystem provider, volume, or mount supports every semantic the repository requires.

A rename operation may be atomic when the target does not exist yet fail when replacing an existing target. `FileLock` may work between two processes on local disk yet have different semantics on NFS/SMB. `force(true)` may request flushing file data without proving directory entries survive power loss. These differences frequently depend on the filesystem, mount options, server version, provider, and service identity permissions.

In module `DATA_PERSISTENCE_FILE_PERSISTENCE`, the repository must know clearly where atomic publication can be used, where writers can be coordinated with OS locks, and what level of durability is guaranteed. This lesson establishes a procedure for testing capabilities on the actual deployment storage root, writing multi-process integration tests, recording test results, and deciding when to fail fast if the provider fails to meet the contract.

This lesson covers:

- Distinguishing the filesystem provider, `FileStore`, and actual volume.
- Atomic move when the target is absent versus when the target exists.
- Atomic visibility, durability, and crash consistency.
- `FileLock` within one JVM and across multiple processes.
- Limitations of advisory locks and network filesystems.
- Designing safe capability probes that never touch real data.
- Java NIO probes for atomic move and replacement.
- Java child processes for testing inter-process `FileLock`.
- Integration tests, crash tests, and deployment capability matrices.
- Fail-fast policies, fallbacks, and observability.

Java examples use Java 11 or later. Capabilities must be verified on the exact storage root and under the exact service identity.

## 1. Provider, FileStore, and Volume Are Three Distinct Layers

A Java application accesses filesystems through a `FileSystemProvider`. The provider implements operations such as open, move, delete, and attribute views. `FileStore` represents the storage pool a path belongs to. The underlying volume or mount may have its own semantics.

For example:

- The default provider on Windows commonly accesses NTFS, though it can also access ReFS, SMB shares, or other volumes.
- The default provider on Linux can access ext4, XFS, NFS, overlay filesystems, or CSI volumes.
- A single process can open two root paths belonging to two different `FileStore` instances.
- A container can see a mount path whose bytes are stored on a remote backend.

Therefore, test results from a developer machine do not represent every deployment. Capabilities are properties of the combined JDK, provider, path/`FileStore`, mount, OS, and runtime configuration.

## 2. Do Not Infer Capabilities from the OS Name

Avoid simplistic rules such as:

- Linux always supports atomic replace.
- Windows always rejects replace while a file is open.
- NFS always has or never has `FileLock`.
- NTFS always guarantees power-loss durability.
- A `FileStore` named local is definitely a local disk.

Those rules ignore versions, configurations, share protocols, mount options, and providers. Test directly on every environment to be supported, and maintain a capability matrix per deployment profile.

## 3. Capabilities Are Part of the Repository Contract

Before writing probes, specify which semantics the repository needs:

| Capability | Question to answer |
|---|---|
| Atomic move, absent target | Is renaming source to an absent target atomic? |
| Atomic replace, existing target | Does it atomically replace an existing target with source? |
| Atomic visibility | Do readers see only the complete old version or complete new version? |
| `FileLock` within JVM | Are threads coordinated by local locks? |
| `FileLock` across processes | Are other processes blocked while the lock is held? |
| Lock release after crash | Does the OS release the lock when a process dies? |
| File force | How is `force(true)` supported by the provider/backend? |
| Directory durability | Are renamed entries synced durably? |
| Open-handle replacement | Can a file be replaced while a reader holds an open handle? |
| Shared lock | Are shared locks genuinely supported? |

Do not collapse these questions into a single `supportsAtomic` boolean. A store might support atomic moves when the target is absent yet fail to support atomic replacement per the required contract.

## 4. Atomic Visibility Differs from Durability

Atomic visibility describes what is observed while the operation executes: readers see either the old name or the new name, never a partially copied file.

Durability describes what remains after a crash or power loss. A rename can be atomic to running processes while the directory entry has not yet been persisted across a power failure.

Distinguish levels:

1. API call succeeds.
2. Concurrent readers observe no partial files.
3. Process crash followed by restart still observes valid state.
4. OS crash or power loss followed by filesystem recovery still observes valid state.

Passing a lower-level test does not prove a higher-level guarantee. Document explicitly which guarantee was verified.

## 5. `ATOMIC_MOVE` Has Important Limitations

`Files.move(source, target, ATOMIC_MOVE)` requests an atomic move. If the provider does not support it, Java can throw `AtomicMoveNotSupportedException`.

When `ATOMIC_MOVE` is specified, other options are ignored. If the target already exists, whether it is replaced or fails is implementation-specific to the provider. Hence, passing both `ATOMIC_MOVE` and `REPLACE_EXISTING` is not enough to assert that every provider atomically replaces targets.

Use two separate probes: target absent and target already existing. If the repository must replace `CURRENT` or an existing manifest, the second probe is mandatory.

## 6. Temp Must Reside on the Same Filesystem as Target

Atomic renames are generally only possible within the same filesystem. Creating temp files in the system directory or a shared temp folder and moving to the data volume can turn the operation into a cross-device move.

Safe approach:

- Create a scratch directory inside the storage root being tested.
- Create temp files in the same directory as the target.
- Keep target and source on the same `FileStore`.
- Never fall back to copy/delete if the contract requires atomic visibility.
- Verify create, write, rename, and delete permissions on the parent directory.

In production, temp files for `CURRENT` or manifests should be created next to the target to minimize differences between probes and real operations.

## 7. `FileLock` Is Not a Thread Mutex

`FileLock` is designed to coordinate access across programs/processes. Locks are held on behalf of the entire JVM; they do not replace `ReentrantLock` or `synchronized` for coordinating threads inside the same JVM.

If two threads in the same JVM attempt to acquire overlapping lock regions, one thread can receive `OverlappingFileLockException` rather than waiting like a normal mutex.

Designs commonly require two layers:

1. A JVM lock or striped lock to coordinate threads.
2. `FileLock` on a stable lock file to coordinate processes.

Never lock a data file and then replace that same file via rename. Use a separate lock file with a stable identity.

## 8. `FileLock` Can Be Advisory

Advisory locks require participating processes to follow the same protocol. A process that ignores locking can still write to the file if permissions permit.

`FileLock` does not automatically generate fencing tokens and cannot stop a stale worker from writing to metadata after its lease expires unless the protocol verifies ownership at commit time.

For multi-host systems, check lock semantics on the real backend. If strong fencing is required, use a coordinator or storage protocol with conditional commits.

## 9. `FileLock` Lives with the Channel and Process

Locks are released when the lock/channel closes or the process exits per OS/provider semantics. A file named `.lck` remains on disk after the lock is released; the existence of the file does not indicate anyone holds the lock.

Never delete or recreate lock files while the system is running. If one process holds a lock on the old file object while another process creates a new file at the same path, the two processes can end up locking two different file objects.

## 10. Probes Must Never Touch Live Data

Never use `CURRENT`, manifests, or real objects as probes. A probe must:

- Run inside a designated test directory.
- Generate random names without overwriting existing files.
- Write only small dummy payloads.
- Use a dedicated scratch directory.
- Clean up the files it creates.
- Clearly log probe start/end and results.
- Never automatically alter config or downgrade durability levels.

If creating the scratch directory fails, report a permission/storage failure. Do not switch to user home or another temp volume to probe and then conclude the primary root supports the feature.

## 11. Recording the Runtime Environment

Before probing, record non-sensitive details:

- Java runtime version.
- OS name/version/architecture.
- `FileSystemProvider` class.
- `FileSystem` type/separator.
- `FileStore` name/type/read-only status.
- Storage root logical ID.
- Probe directory/`FileStore`.
- Service identity or UID/GID per policy.
- Container/volume profile.
- Check timestamp.

Never log access tokens, secrets, credentials, or full paths that might contain tenant/customer identifiers. Use logical root IDs in reports.

## 12. Java: Collecting Provider and FileStore Diagnostics

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.FileSystem;
import java.nio.file.Files;
import java.nio.file.Path;

static void reportFilesystem(Path storageRoot) throws IOException {
    FileSystem fs = storageRoot.getFileSystem();
    FileStore store = Files.getFileStore(storageRoot);

    System.out.println("java.version=" +
        System.getProperty("java.version"));
    System.out.println("os.name=" +
        System.getProperty("os.name"));
    System.out.println("provider=" +
        fs.provider().getClass().getName());
    System.out.println("separator=" + fs.getSeparator());
    System.out.println("fileStore.name=" + store.name());
    System.out.println("fileStore.type=" + store.type());
    System.out.println("fileStore.readOnly=" + store.isReadOnly());
    System.out.println("fileStore.usableSpace=" + store.getUsableSpace());
}
~~~

`FileStore` type and name are diagnostics, not capability certifications. Two paths can report the same type yet reside on different mounts or servers.

## 13. Placing Source and Target in the Same Directory

Create the scratch directory directly inside the storage root. Place source, target, and temp in this same directory so moves do not inadvertently cross filesystems:

~~~java
Path scratch = Files.createTempDirectory(
    storageRoot, ".capability-probe-"
);
Path source = scratch.resolve("source.tmp");
Path target = scratch.resolve("target.tmp");
~~~

`FileStore` name/type are useful diagnostics, not portable identifiers for comparing two mounts. When probing atomic rename, placing both paths in the same directory is a clearer way to ensure the same namespace. If the real application moves files between two directories, probe that exact directory pair.

## 14. Probing Atomic Move When Target Is Absent

First test renaming source to a non-existent target:

1. Create a scratch directory inside the storage root.
2. Create a source file with payload `NEW`.
3. Move source to target with `ATOMIC_MOVE`.
4. Read target and compare exact bytes.
5. Verify source no longer exists.
6. Record the result separately for this capability.

If `AtomicMoveNotSupportedException` is thrown, the provider does not meet the atomic move requirement under probe conditions. If `AccessDeniedException` or a disk error occurs, that is an environment/permission/resource error; do not misclassify it as "provider unsupported".

## 15. Probing Atomic Replace When Target Already Exists

The second probe must pre-create target containing `OLD` and source containing `NEW`, then request atomic move with the replace option.

Outcomes:

- Succeeds and target contains `NEW`: the provider passed this replacement probe.
- `FileAlreadyExistsException`: the provider did not replace the target as requested by the probe.
- `AtomicMoveNotSupportedException`: atomic move is unsupported.
- `AccessDeniedException`: inspect permissions, open handles, or policies.
- Other `IOException`: log an unclassified failure; never auto-downgrade.

A single successful probe verifies only the specific case on the current provider/volume. Test additionally with the target held open by a reader if the application depends on that behavior.

## 16. Java: Atomic Move and Replace Probe

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;

final class AtomicMoveProbe {
    static final byte[] OLD_BYTES = { 1, 2, 3 };
    static final byte[] NEW_BYTES = { 7, 8, 9, 10 };

    static final class Result {
        final boolean atomicMove;
        final boolean atomicReplace;
        final String replaceDetail;

        Result(boolean atomicMove, boolean atomicReplace, String detail) {
            this.atomicMove = atomicMove;
            this.atomicReplace = atomicReplace;
            this.replaceDetail = detail;
        }
    }

    static Result run(Path storageRoot) throws IOException {
        Path scratch = Files.createTempDirectory(
            storageRoot, ".atomic-probe-"
        );

        try {
            Path source = scratch.resolve("source.tmp");
            Path absentTarget = scratch.resolve("absent-target");
            Path replaceSource = scratch.resolve("replace-source.tmp");
            Path existingTarget = scratch.resolve("existing-target");

            Files.write(
                source,
                NEW_BYTES,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
            );
            Files.move(
                source,
                absentTarget,
                StandardCopyOption.ATOMIC_MOVE
            );

            boolean moveOk = Arrays.equals(
                Files.readAllBytes(absentTarget), NEW_BYTES
            );

            Files.write(
                replaceSource,
                NEW_BYTES,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
            );
            Files.write(
                existingTarget,
                OLD_BYTES,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
            );

            boolean replaceOk = false;
            String detail = "REPLACE_NOT_TESTED";

            try {
                Files.move(
                    replaceSource,
                    existingTarget,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING
                );
                replaceOk = Arrays.equals(
                    Files.readAllBytes(existingTarget), NEW_BYTES
                );
                detail = replaceOk ? "REPLACED" : "CONTENT_MISMATCH";
            } catch (FileAlreadyExistsException e) {
                detail = "TARGET_EXISTS_NOT_REPLACED";
            } catch (AtomicMoveNotSupportedException e) {
                detail = "ATOMIC_MOVE_UNSUPPORTED";
            }

            if (!moveOk) {
                throw new IOException("Atomic move probe content mismatch");
            }

            return new Result(moveOk, replaceOk, detail);
        } finally {
            cleanupBestEffort(scratch.resolve("source.tmp"));
            cleanupBestEffort(scratch.resolve("absent-target"));
            cleanupBestEffort(scratch.resolve("replace-source.tmp"));
            cleanupBestEffort(scratch.resolve("existing-target"));
            cleanupBestEffort(scratch);
        }
    }

    private static void cleanupBestEffort(Path path) {
        try {
            Files.deleteIfExists(path);
        } catch (IOException failure) {
            System.getLogger("AtomicMoveProbe").log(
                System.Logger.Level.WARNING,
                "Probe cleanup failed: " + path.getFileName(),
                failure
            );
        }
    }
}
~~~

This is a minimal probe for an empty directory. Production tests should write detailed reports, categorize every `IOException`, and ensure cleanup failures are reported separately. If replace fails due to `AccessDeniedException`, it must never be automatically recorded as unsupported.

## 17. Probing When the Target Is Open

Some applications need to replace a file while readers still hold old handles. This is a distinct capability from atomic replacement of a closed target.

Test:

1. Create target containing `OLD`.
2. Open a reader `FileChannel` and keep it open.
3. Create source containing `NEW`.
4. Execute atomic replace.
5. If replace succeeds, continue reading from the old reader and verify snapshot semantics.
6. Have a new reader open the path and read `NEW`.
7. If replace fails, classify the exception by OS/provider.

Under certain Windows sharing modes, open handles can block rename/delete. On POSIX, readers holding open files typically continue referencing the old inode after rename. Do not generalize this result across all providers.

## 18. Atomic Visibility Test Under Reader Load

To verify readers never observe partial content:

- Create target containing full payload `A`.
- One writer repeatedly temp-writes and atomically replaces between `A` and `B`.
- Multiple readers continuously read the target.
- Every read must equal exact `A` or `B`.
- Any mixed bytes, empty file, or checksum mismatch is a failure.

Use `CountDownLatch`/`Phaser` to synchronize start/stop. Never use `sleep` for synchronization. Test on real volumes with payloads large enough to increase the chance of catching failures if the implementation is non-atomic.

## 19. Atomic Move Does Not Prove Crash Durability

An atomic move probe observes only behavior while processes are running. It does not prove:

- Data has reached stable media.
- Directory entries were forced.
- Controller caches have battery protection.
- The server flushed write caches.
- The filesystem journal will recover cleanly after power loss.
- A network server durably committed the rename.

To claim durability, you need force protocols, directory syncing, or backend-specific contracts, followed by appropriate crash/power-loss tests. Never use a small rename probe to make broad durability guarantees.

## 20. `FileChannel.force`

`force(true)` requests forcing file content and metadata per Java/provider semantics. `force(false)` may request forcing only content. Call it on a writable channel and check for `IOException`.

Limitations:

- Does not force changes made by another process through another channel.
- Does not automatically force parent directory entries after rename.
- Remote filesystems can have semantics different from local storage.
- A successful call does not prove hardware respected every cache layer.
- Final durability depends on OS, filesystem, mount, and hardware.

Set an explicit durability policy: best effort, process-crash safe, OS-crash tested, or power-loss validated.

## 21. Directory Sync Is a Separate Capability

Some systems permit opening a directory with `FileChannel` and calling `force`; other providers/OSes do not support or guarantee it. Java NIO provides no portable directory-sync contract across all providers.

If the repository requires renames to survive power loss, provide a platform/provider-specific implementation, check errors, and run crash tests. Never ignore `UnsupportedOperationException` and still claim durability.

## 22. Probing `FileLock` in One JVM Is Insufficient

Two channels within the same JVM may not test OS locks as intended because the JVM tracks overlapping locks internally. `OverlappingFileLockException` does not prove the provider lacks process locking.

Inter-process tests require two independent JVMs/processes:

1. Process A opens the lock file and acquires an exclusive lock.
2. Process B opens the same path and calls `tryLock`.
3. B must fail to acquire the lock while A holds it.
4. A releases/exits.
5. B retries and succeeds in acquiring the lock.
6. Repeat after A terminates abnormally.

Tests must run on the exact mount/volume used in production.

## 23. `FileLock` Probes Must Verify Permissions and Identity

Before concluding locking is unsupported, ensure processes A and B:

- View the same file on the same storage.
- Have permission to open the file.
- Use the same path/volume.
- Open with modes appropriate for acquiring an exclusive lock.
- Do not run inside the same JVM.
- Do not inadvertently test two distinct files due to container mount namespaces.

If process B cannot open the file due to permissions, the result is an access failure, not lock contention.

## 24. Child Process Helper

A helper process can call `tryLock` and print its status:

~~~java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class LockProbeChild {
    public static void main(String[] args) throws Exception {
        Path lockPath = Path.of(args[0]);

        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

            try (FileLock lock = channel.tryLock()) {
                if (lock == null) {
                    System.out.println("BLOCKED");
                } else {
                    System.out.println("ACQUIRED");
                }
            }
        } catch (UnsupportedOperationException unsupported) {
            System.out.println("UNSUPPORTED");
        }
    }
}
~~~

The helper must run in a separate JVM. If B prints `ACQUIRED` while A still holds the exclusive lock, the provider/backend fails the mutual exclusion expected by the repository, or the two processes are not accessing the same file object.

## 25. Java: Testing Locks Across Two Processes

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.TimeUnit;

static void verifyCrossProcessLock(Path storageRoot)
        throws Exception {

    Path scratch = Files.createTempDirectory(
        storageRoot, ".lock-probe-"
    );
    Path lockFile = scratch.resolve("probe.lck");

    String javaName = System.getProperty("os.name")
        .toLowerCase(java.util.Locale.ROOT)
        .contains("win") ? "java.exe" : "java";

    Path javaExecutable = Path.of(
        System.getProperty("java.home"), "bin", javaName
    );

    try {
        Files.createFile(lockFile);

        try (FileChannel parentChannel = FileChannel.open(
                lockFile,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock parentLock = parentChannel.lock()) {

            Process child = new ProcessBuilder(
                javaExecutable.toString(),
                "-cp",
                System.getProperty("java.class.path"),
                "LockProbeChild",
                lockFile.toString()
            ).redirectErrorStream(true).start();

            boolean exited = child.waitFor(10, TimeUnit.SECONDS);
            if (!exited) {
                child.destroyForcibly();
                child.waitFor(5, TimeUnit.SECONDS);
                throw new IOException("Lock child process timeout");
            }

            String output = new String(
                child.getInputStream().readAllBytes(),
                java.nio.charset.StandardCharsets.UTF_8
            ).trim();

            if (child.exitValue() != 0 || !output.equals("BLOCKED")) {
                throw new IOException(
                    "Cross-process lock probe failed: " + output
                );
            }
        }
    } finally {
        cleanupProbePathBestEffort(lockFile);
        cleanupProbePathBestEffort(scratch);
    }
}
~~~

Test cleanup helpers only log a warning if probe artifacts cannot be deleted; cleanup failures must not mask assertion errors or lock probe results:

~~~java
static void cleanupProbePathBestEffort(Path path) {
    try {
        Files.deleteIfExists(path);
    } catch (IOException failure) {
        System.getLogger("LockProbe").log(
            System.Logger.Level.WARNING,
            "Probe cleanup failed: " + path.getFileName(),
            failure
        );
    }
}
~~~

This is a test skeleton. The build system must ensure `LockProbeChild` is on the child JVM's classpath; inside test runners, the classpath may need explicit construction. Check output, exit code, timeout, and cleanup as well. Never use this result to claim locks defeat uncooperative processes or network partitions.

## 26. Verifying Lock Release After Process Crash

Additional test:

1. Child process A acquires the lock and signals `READY`.
2. Parent confirms A holds the lock.
3. Parent terminates A in a harness-controlled manner.
4. Process B calls `tryLock`.
5. B can acquire the lock once the OS/provider releases A's lock.
6. Record release time and any errors.

Never delete the lock file to "release the lock". The lock file is simply a stable object for processes to lock against; the OS lock is the ownership state.

## 27. Shared Locks Are Not Guaranteed by Default

`FileChannel.tryLock(position, size, true)` requests a shared lock. A provider may support only exclusive locks and return a `FileLock` with `isShared` false.

If the application needs multiple concurrent readers holding shared locks, test:

- Two processes holding shared locks simultaneously.
- Exclusive writer blocked while a shared lock exists.
- Shared reader blocked while an exclusive writer exists.
- Downgrade/upgrade if required by the protocol.
- Release on process crash.

If the provider grants only exclusive locks, the design must accept lower concurrency or use another reader-pinning mechanism.

## 28. Testing Locks Is Not Testing Fencing

`FileLock` prevents cooperating processes from locking overlapping regions. It does not automatically supply monotonically increasing fencing tokens.

In distributed environments, a worker may lose connectivity, its lease may expire, another process may proceed, and the old worker may wake up. Unless the backend enforces ownership at commit time, the stale worker can still publish.

Use fencing tokens or a coordinator when stale writers must be blocked. Verify tokens at the point of updating `CURRENT`/manifests, not just when starting a task.

## 29. Network Filesystems and Shared Storage

NFS, SMB, cloud file shares, CSI volumes, and distributed filesystems can differ from local filesystems regarding:

- Lock managers and protocol versions.
- Leases/oplocks.
- Cache coherence.
- Rename visibility.
- Attribute caching.
- Server failover.
- Network partitions.
- Stale file handles.
- Acknowledgement and durability.

Never draw conclusions from a single client machine. Run probes from the exact container/host, mount options, credentials, and server/backend version. If a volume can remount to a different backend, rerun preflight after deployment or failover.

## 30. Categorizing Probe Failures

| Error/result | Interpretation |
|---|---|
| `AtomicMoveNotSupportedException` | Provider does not support requested atomic move |
| `FileAlreadyExistsException` when target exists | Target replacement is unsupported as probed |
| `AccessDeniedException` | Permissions/ACLs/share mode require investigation |
| `NoSuchFileException` | Missing path/mount or race within probe |
| `FileSystemException` | Inspect reason and provider context |
| `UnsupportedOperationException` | API/attribute/operation unsupported |
| `OverlappingFileLockException` | Overlapping lock within the same JVM |
| Child `ACQUIRED` while parent holds | Cross-process mutual exclusion failed |
| Child `BLOCKED` | Lock probe succeeded under tested conditions |
| Timeout | Possible lock hang or child process error |

Never catch every `IOException` and return `capability=false`. Permission denied, disk full, and network outages are distinct operational failures.

## 31. Capability Registry

Store results per logical storage root and deployment identity:

~~~text
rootId=primary-store
provider=...
fileStoreType=...
atomicMoveAbsent=PASS
atomicReplaceExisting=PASS
openHandleReplace=NOT_TESTED
fileLockCrossProcess=PASS
sharedLock=UNSUPPORTED
fileForce=PASS
directoryForce=NOT_TESTED
checkedAt=...
runtimeProfile=...
~~~

Each capability should have status `PASS`, `FAIL`, `UNSUPPORTED`, `NOT_TESTED`, or `ERROR`. Record test version, JDK version, mount profile, and timestamp as well.

Do not cache indefinitely by OS name alone. When the storage root changes, mounts change, JDK upgrades, or volumes fail over, old capabilities may no longer hold.

## 32. Startup Preflight vs. Runtime Probes

Startup preflight can verify the root, `FileStore`, permissions, and run lightweight probes inside a scratch directory. It does not need to run destructive stress tests on every process start.

Separate two groups:

- Safe preflight: diagnostics, scratch create/read/write/delete, atomic move/replace probes, lock smoke tests if permitted.
- Deployment integration suite: multi-process, concurrent visibility, crash/restart, open-handle behavior, and power-loss tests.

If probes must run continuously, use a dedicated probe root or deployment gate before admitting traffic to the service. Never probe against active objects.

## 33. Fail-Fast Policy

If the repository requires atomic replacement to protect `CURRENT` and the provider does not support it, fail startup or refuse to open the repository in write mode. Never silently switch to copy/delete.

If multi-process writers require an exclusive `FileLock` and the cross-process probe fails, allow single-process mode only if deployment verifies and enforces that constraint. Otherwise, fail deployment.

If directory durability is unverified, do not claim power-loss durability. Choose a lower guarantee only when the product contract and operators explicitly approve it.

## 34. Conditional Fallbacks

Some systems can adopt alternative protocols:

- Immutable generation files + manifest pointer.
- Single-writer service/coordinator.
- Database or transactional metadata store.
- Queue serializing all writers.
- Read-only mode when lock capabilities are lost.

Fallbacks must have clear, tested semantics. Never fall back to copy/delete while the API still promises atomic replacement. Never automatically switch to a different local directory, as that can create two store identities.

## 35. Deployment Capability Matrix

Example tracking table:

| Deployment profile | Atomic move | Replace target | Cross-process lock | Directory durability |
|---|---|---|---|---|
| Windows local NTFS | Probe | Probe | Probe | Platform test |
| Linux local ext4/XFS | Probe | Probe | Probe | Platform test |
| Kubernetes PVC | Probe per CSI | Probe per CSI | Probe per CSI | Backend contract |
| NFS mount | Probe per mount | Probe per mount | Probe per protocol | Server validation |
| SMB share | Probe per share | Probe per share | Probe per share | Server validation |

Never mark `PASS` based on assumptions. Update only when actual tests on the corresponding profile pass.

## 36. Testing Replacement of Open Targets

If the application has long-lived reader channels:

- Reader A opens target and reads `OLD`.
- Writer atomically replaces target with `NEW`.
- Reader A continues reading the remainder.
- Reader B opens target after replacement and reads `NEW`.
- Inspect exceptions, bytes, and handle behavior.

Results can differ between Windows and POSIX. If the provider rejects replacement due to sharing modes, design reader lifecycles, close/reopen flows, or immutable generation pointers.

## 37. Stress Testing Atomic Visibility

Stress tests should run many replacement rounds using recognizable payload patterns, checksums, and revisions. Readers validate each snapshot.

Pass criteria:

- Zero length observed only if contract allows (never outside contract).
- No payload mixing two revisions.
- Checksums always valid.
- Revisions advance in commit order.
- Target never temporarily missing.
- Readers never pick up temp files.
- No ignored filesystem errors.

Run with concurrency and file sizes close to production. Stress tests do not replace crash tests.

## 38. Crash Testing at Commit Boundaries

Inject process termination at points:

- After writing temp but before `force`.
- After forcing file but before move.
- After moving versioned file but before pointer update.
- After forcing pointer temp.
- Immediately after atomic replace of pointer.
- After commit but before response.

After restart, verify the pointer, target version, checksums, and operation state. Do not merely verify that the process restarts; verify data and commit outcomes.

## 39. Testing Permissions and Service Identity

Probes must run under the exact production identity:

- Windows service account/virtual account.
- Linux UID/GID and supplementary groups.
- Container `securityContext`.
- Kubernetes service identity and mounted PVC.
- SMB/NFS credentials or identity mappings.

A test running as administrator/root can pass while the actual service lacks permissions. Verify create, write, force, rename, lock, and delete inside the scratch directory.

## 40. Re-Testing When Volumes Change

Capabilities can change after:

- Remounts.
- Node rescheduling.
- CSI failover.
- NAS failover.
- Server upgrades.
- JDK/provider upgrades.
- Changed mount options.
- Moving from local disk to a shared volume.

Tie capability results to deployment revision and storage root identity. After changes, rerun the integration suite before enabling multi-writer traffic.

## 41. Observability and Alerting

Track:

- Probe pass/fail by capability.
- Atomic move duration and exception categories.
- `FileLock` acquisition wait/timeouts.
- Cross-process lock conflicts.
- Directory force results.
- Storage root/`FileStore` identity.
- Mount/profile version.
- Last successful verification time.
- `RecoveryRequired` and orphan counts.

Alert when a mandatory capability changes from `PASS` to `ERROR`/`UNSUPPORTED`, mount identity changes, or the latest probe becomes stale per policy.

Never log full sensitive paths, credentials, or file payloads.

## 42. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Inferring capabilities from OS | Wrong on other mounts/providers | Probe per root/`FileStore` |
| Testing atomic move only when target absent | Unknown whether replace works | Test existing target separately |
| Assuming `REPLACE_EXISTING` always applies | Move may fail or differ in semantics | Respect `ATOMIC_MOVE` provider behavior |
| Testing `FileLock` with two threads | Hits JVM overlap, fails to prove process lock | Use a child JVM |
| Treating lock file existence as locked | Confuses file artifact with OS lock | Test locking via `FileChannel` |
| Treating `FileLock` as a thread mutex | `OverlappingFileLockException` | JVM lock + `FileLock` |
| Treating locks as fencing | Stale workers can commit | Enforce fencing at commit |
| Probing on live `CURRENT` | Corrupts production data | Dedicated scratch directory |
| Equating file force with directory sync | Lost renames after power loss | Directory durability tests |
| Catching all `IOException` as unsupported | Masks permission/disk/network failures | Categorize errors |
| Running probes as admin | Service identity can still fail | Probe under exact identity |
| Using stale results after remount | Stale capability assumptions | Bind to deployment/storage identity |
| Falling back to copy/delete | Readers see partial files | Fail or use another protocol |

## 43. Implementation Workflow

1. Identify storage root and deployment profile.
2. Collect provider, `FileStore`, JDK, OS, and identity.
3. Define mandatory repository capabilities.
4. Create a scratch directory on the actual volume.
5. Probe atomic move when target is absent.
6. Probe atomic replacement when target exists.
7. Probe open-handle replacement if needed.
8. Test atomic visibility with concurrent readers/writers.
9. Test `FileLock` across two JVMs/processes.
10. Test lock release after process crash.
11. Verify `force` and directory durability per platform.
12. Run crash/restart tests at commit boundaries.
13. Record capability matrix and timestamp.
14. Fail fast if mandatory capabilities fail.
15. Re-run after JDK, mount, volume, or backend changes.

## Design Checklist

- Are capabilities bound to the exact storage root/`FileStore`?
- Are provider, JDK, OS, mount, and service identity recorded?
- Are atomic move (target absent) and atomic replace (target existing) tested separately?
- Do probes use a scratch directory on the same filesystem as targets?
- Is atomic visibility tested with concurrent readers?
- Is open-handle replacement verified if needed?
- Is `FileLock` tested with two independent processes?
- Do tests distinguish unsupported locks from permission failures?
- Does JVM thread coordination have its own lock?
- Do lock files have stable identities and avoid deletion?
- Are shared locks tested separately if the repository requires them?
- Are advisory lock and fencing limitations documented?
- Are `force(file)` and `sync(directory)` distinguished?
- Do crash tests cover before and after commit points?
- Do capability results carry `PASS`/`FAIL`/`UNSUPPORTED`/`ERROR` statuses?
- Does startup fail fast when mandatory capabilities fail?
- Is copy/delete fallback disallowed when atomicity is contracted?
- Are probes executed under the actual service identity?
- Are capabilities re-verified after remount/upgrade/failover?
- Do logs avoid exposing secrets or sensitive paths?

## Conclusion

You cannot conclude a filesystem supports locking and atomic operations simply because Java provides `FileLock` or `ATOMIC_MOVE`. You must verify every semantic the repository relies on against the exact storage root: moving when the target is absent, replacing an existing target, reader visibility, inter-process `FileLock`, `force`, and directory durability.

Probes must use a scratch directory on the same volume, execute under the actual service identity, and never touch live data. `FileLock` tests require two independent processes; atomic replace tests require an existing target. Results must distinguish unsupported features from permission, disk, network, and timeout failures.

Finally, store a capability matrix tied to JDK, provider, `FileStore`, mount, and deployment revision. Re-run tests whenever volumes or runtimes change. If mandatory capabilities fail, fail fast or switch to a designed and tested alternative protocol; never silently downgrade repository guarantees.
