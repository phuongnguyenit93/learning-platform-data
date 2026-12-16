# Handling Renaming and Replacement of a File Used as a Lock Target

When multiple processes concurrently update a file-based data store, FileLock can be used to coordinate access rights. An easily overlooked design flaw occurs when the very file being locked is renamed, replaced, or deleted while the lock is active. The path may end up pointing to a new file object, while the lock holder's channel still references the old object. Two processes may then believe they hold the same lock when in reality they are locking two different objects.

For example, process A opens data.bin, acquires a lock, and then replaces data.bin with a temporary file via atomic rename. On POSIX-like systems, A's channel may remain attached to the old inode while the name data.bin now points to a new inode. Process B opens data.bin after replacement and acquires a lock on the new inode. A's lock no longer protects the object B is opening.

For file persistence in Java, an easier design to coordinate is using a **separate, stable lock file** distinct from the data file. All processes lock the same lock file path; data can be written to a temp file and replaced while the lock file remains intact. This lesson explains lock semantics during renames, how to organize lock files, how to coordinate threads and processes, and tests to run on the deployment filesystem.

## 1. A Path Is Not the File Object Itself

A Path is a name used to locate an object in a filesystem. When an application opens a file, FileChannel holds a handle to the object opened by the provider at that moment. Renaming or replacing the pathname can cause subsequent lookups to resolve to a different object, while the open handle continues referencing the earlier object.

Distinguish three concepts:

| Concept | Meaning |
|---|---|
| Path name | A name like data/store.bin resolved inside a directory |
| Open file handle/channel | Handle a process holds to an opened object |
| File object/identity | The actual filesystem object managed by the provider and OS |

A lock acquired via FileChannel is bound to a region of the object opened by that channel according to provider/OS semantics. Do not think of FileLock as an abstract lock permanently tied to a path string.

This is especially important with:

~~~text
Files.move(temp, target, ATOMIC_MOVE)
~~~

That call alters the name mapping in the directory. If target is also the file a process uses for locking, processes opening target after replacement may lock a different object.

## 2. What Happens When Replacing a Locked File?

Suppose records.bin serves as both the data file and the lock target:

~~~text
Initially:
  records.bin  ---> File object A

Process A:
  open(records.bin) -> channel A
  lock(channel A)   -> locks object A

Process A:
  move(temp, records.bin, ATOMIC_MOVE)

After replacement:
  channel A         ---> File object A (old object)
  records.bin       ---> File object B (new object)

Process B:
  open(records.bin) -> channel B -> File object B
  lock(channel B)   -> locks object B
~~~

On POSIX-like systems, renaming over an open file is normally permitted. The old handle keeps referencing the old object, while the pathname points to the new object. A's lock therefore does not transfer to object B.

On Windows, renaming or deleting an open file depends on how handles were opened, sharing flags, the provider, and OS APIs. The operation may be rejected or behave differently from POSIX. Never rely on a specific Windows or POSIX behavior as a portable Java guarantee.

Design conclusion: never use a data file that can be renamed/replaced as a long-term lock target. Separate lock identity from data identity.

## 3. Why Must the Lock File Be Stable?

A stable lock file acts as a shared coordination point:

~~~text
                         .locks/
                           |
                     customer-42.lck
                           |
             +-------------+-------------+
             |                           |
        Process A                    Process B
        open + lock                  open + lock
             |                           |
             +------ same file object ---+

                         data/
                           |
                    customer-42.bin
                           |
                can be replaced via
                temp + rename
~~~

Key rules:

- The lock file has a stable path derived from a logical resource ID.
- All processes use the same lock directory and the same naming rule.
- Never rename, replace, truncate, or delete the lock file during operation.
- Never create a new temporary lock file for each update.
- Open a channel to the lock file, acquire the lock, and hold the channel/lock throughout the entire protected operation.
- Data files are replaced separately, never the lock file.

The lock file can be empty; its contents do not need to store business data. Creating the lock file initially can use CREATE, but never reopen it with TRUNCATE_EXISTING. Once created, keep that exact object across updates.

## 4. Organizing Lock and Data Directories

A usable directory structure:

~~~text
storage/
├── .locks/
│   ├── customer-42.lck
│   ├── customer-43.lck
│   └── settings.lck
├── data/
│   ├── customer-42.bin
│   ├── customer-43.bin
│   └── settings.json
└── temp/
~~~

Lock files can reside in .locks/ or a separately protected directory. Ensure this directory sits on a filesystem with suitable locking semantics and is accessed by all processes within the same namespace.

Lock paths should be derived from a canonicalized resource ID, such as customer-42, rather than from a current data filename that might change. If data is moved or renamed, the resource ID stays the same, preserving lock identity.

If two processes use two different aliases for the same directory (for example, one path via a symbolic link and one real path), they may fail to coordinate as expected. Root and lock path configuration must be consistent. Never let each process pick its own equivalent lock path by string heuristics.

## 5. Opening and Locking the Lock File with FileChannel

The following example acquires an exclusive lock on a stable lock file:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateUnderProcessLock(
        Path lockPath, IOAction update) throws IOException {
    Path absoluteLock = lockPath.toAbsolutePath().normalize();
    Path parent = absoluteLock.getParent();
    if (parent == null) {
        throw new IOException("Lock file has no parent directory");
    }
    Files.createDirectories(parent);

    try (FileChannel channel = FileChannel.open(
                 absoluteLock,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        update.run();
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
~~~

channel.lock() requests an exclusive lock on the entire file per the FileChannel API. The lock stays held until FileLock is released or the channel closes. In this example, update.run() must operate on the data file and never rename or delete absoluteLock.

Do not write arbitrary data into the lock file while using it as a coordination point. Also never open the channel with TRUNCATE_EXISTING, because modifying or recreating the lock object can break coordination across processes.

## 6. Combining In-JVM Locks and Interprocess Locks

FileLock does not replace a mutex for threads within the same JVM. If two threads open the lock file and call channel.lock() on overlapping regions, the JVM may throw OverlappingFileLockException instead of letting the second thread wait like an ordinary mutex.

Therefore, a store typically needs two layers:

1. ReentrantLock or synchronized to serialize threads within the same JVM.
2. FileLock on a stable lock file to coordinate across processes.

Skeleton example:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class ProcessSafeStore {
    private final Path lockPath;
    private final Path dataPath;
    private final ReentrantLock localLock;

    ProcessSafeStore(
            Path lockPath, Path dataPath, ReentrantLock sharedLocalLock) {
        this.lockPath = lockPath.toAbsolutePath().normalize();
        this.dataPath = dataPath.toAbsolutePath().normalize();
        this.localLock = sharedLocalLock;
    }

    void update(byte[] newContent) throws IOException {
        localLock.lock();
        try {
            Files.createDirectories(lockPath.getParent());
            try (FileChannel channel = FileChannel.open(
                         lockPath,
                         StandardOpenOption.CREATE,
                         StandardOpenOption.WRITE);
                 FileLock processLock = channel.lock()) {
                updateDataFileAtomically(dataPath, newContent);
            }
        } finally {
            localLock.unlock();
        }
    }
}
~~~

sharedLocalLock must be the exact same lock object for every instance accessing the same resource within the JVM. updateDataFileAtomically is the application's method: it reads current data, checks the version, writes a temporary file, and replaces the data file. Replacement touches only dataPath; lockPath always remains unchanged.

If the store manages multiple resources, use a lock registry or lock striping within the JVM, provided the same resource always maps to the same local lock. Interprocess locking continues to rely on the lock file corresponding to that resource.

## 7. Safe Update Sequence When Data Files Require Renaming

When the data file is replaced, keep the separate lock file intact throughout the sequence:

~~~text
Thread/Process A
      |
      v
Acquire local ReentrantLock
      |
      v
Open .locks/resource.lck
      |
      v
Acquire exclusive FileLock
      |
      v
Read current data and check generation
      |
      v
Write data/resource.pending
      |
      v
Force temp file per policy
      |
      v
Move temp -> data/resource.bin
      |
      v
Verify/record commit
      |
      v
Release FileLock, close channel
      |
      v
Release local ReentrantLock
~~~

Other processes for the same resource must acquire the exact same .locks/resource.lck, so they wait while the data file is replaced. After A releases the lock, process B opens the data path and reads the new version.

Readers also need to participate in the protocol if they coordinate with writers across multiple operations or read multiple related files. If a reader simply opens an atomically replaced data file and reads from that same channel, it normally reads an already-opened version; however, do not rely on that for transactions spanning multiple files or multiple opens.

## 8. What Happens If the Lock File Itself Is Renamed?

Suppose A holds a lock on .locks/resource.lck, and then a cleanup job renames this file to resource.old and creates a new resource.lck:

~~~text
Before:
  A.channel ---> lock object L1
  resource.lck ---> L1

Cleanup rename + create:
  A.channel ---> L1 (still open)
  resource.old ---> L1
  resource.lck ---> L2 (new object)

Process B:
  open(resource.lck) ---> L2
  lock(L2)            ---> succeeds
~~~

A locks L1, and B locks L2. Both can enter the update region simultaneously even though each believes it acquired an exclusive lock on resource.lck.

Deleting the lock file after releasing the lock is equally dangerous if another process already opened a channel or is waiting to acquire a lock on the old object. When the file is deleted and recreated, processes opening the new name may lock a new object while the old process still holds a handle to the previous object.

Therefore:

- Never rename a lock file to clean or rotate it.
- Never delete a lock file while the application is running.
- Never use deleteOnExit() on a shared lock file.
- Never replace a lock file via atomic replace.
- Never treat lock file contents as lock state; lock state is managed by the OS/provider.

A stable lock file can persist long-term even when no process holds a lock. Its existence does not mean the resource is currently locked.

## 9. Lock Files and Data Files Have Different Lifecycles

| Property | Lock File | Data File |
|---|---|---|
| Role | Process coordination point | Stores business contents |
| Identity | Stable by resource ID | Can be replaced by generation |
| Rename/replace | Never performed in operation | Performed per protocol |
| Deletion | Avoid deleting while system is active | Per retention/cleanup policy |
| Contents | Can be empty | Has schema, version, checksum |
| FileChannel | Kept open for lock duration | Opened per read/write |

Never use one file for both roles if that file is updated by writing a temp file and renaming. Separating them keeps lock identity stable across all data generations.

## 10. Shared Locks for Readers

If readers must coordinate with writers using FileLock, a shared lock can be requested:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {
    return readConsistentSnapshot(dataPath);
}
~~~

A shared lock allows multiple readers to hold the lock concurrently on some providers, while writers require an exclusive lock. However, the provider or OS may not support shared locks and convert the request to an exclusive lock. Check lock.isShared() to learn the actual lock type granted.

If using shared locks, all writers must request exclusive locks on the same lock file and same lock region. If a reader needs to read multiple files such as data, index, and manifest, hold the shared lock throughout the entire read so a writer cannot publish a new generation mid-read.

Never open a shared lock on a data file and let a writer replace that same data file. Shared locks suffer the exact same identity issue when a pathname is replaced.

## 11. Lock Regions and Cross-Process Consistency Rules

FileChannel.lock() locks the entire file. If region locking is needed, all processes must agree on offset and length:

~~~java
FileLock lock = channel.lock(
        recordOffset,
        recordLength,
        false);
~~~

Region locking is suitable only when records are independent and no operation requires whole-file consistency. Compute offsets without integer overflow, ensure regions do not overlap unintentionally, and define handling for compaction or data file replacement.

If the data file can be replaced, region locks on the data file also risk binding to the old object. Lock regions on a stable lock file instead, or use one lock file per resource/partition.

All processes must agree on:

- Lock file path and root canonicalization.
- Lock region (whole file or offset/length).
- Shared vs. exclusive.
- Acquisition order for multiple locks.
- Lock hold duration and release rules.
- Handling of process crashes, timeouts, and conflicts.

A single writer bypassing the lock protocol suffices for FileLock to fail to protect the store against that writer on filesystems using advisory locking.

## 12. Do Not Delete the Lock File to Check Whether a Lock Is Alive

Some programs try detecting stale locks by deleting the old lock file and creating a new file. This is unsafe: the old process may still hold a channel and lock on the old object, while the new process locks the newly created object.

There is no need to delete the lock file to release a lock. When a process closes its channel or exits, the operating system typically releases the lock according to platform mechanisms. The lock file remains on disk, and subsequent opens can acquire the lock on the same object.

If owner or diagnostic details must be stored, use a separate metadata file or write versioned content in the lock file under a protected protocol. Never treat content such as PID=1234 as sole proof that a lock is still held; PIDs can be reused, the process may reside on another host, or the information may be stale.

## 13. Handling Timeouts, tryLock, and OverlappingFileLockException

channel.lock() normally blocks until the lock can be granted or an error occurs. tryLock() returns null if the lock cannot be acquired immediately; within the same JVM, an overlapping lock can throw OverlappingFileLockException.

Example:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryUpdate(
        Path lockPath, IOAction action) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {
        final FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException e) {
            return false;
        }

        if (lock == null) {
            return false;
        }
        try (FileLock heldLock = lock) {
            action.run();
            return true;
        }
    }
}
~~~

This example attempts a single non-blocking acquisition, not a timeout retry loop. Within the same JVM, you should still acquire a local ReentrantLock before calling tryLock() so threads do not collide with OverlappingFileLockException. If deadline-based waiting is needed, use a loop with a bounded wait duration and appropriate sleep intervals; do not busy-spin.

If the operation is interrupted or the channel closes, let resources release via try-with-resources. Never retain a FileLock after its channel closes or store a lock object for reuse across another channel open.

## 14. FileLock Is a Coordination Mechanism, Not an Absolute Portable Mutex

FileLock is provided by the filesystem provider and operating system. On many systems, locks are advisory: other processes must voluntarily acquire the same lock to coordinate. A program writing directly to the data file without acquiring the lock can bypass this mechanism.

Points to note:

- Shared/exclusive behavior differs by provider and platform.
- Network filesystems may have semantics, latency, and failures differing from local filesystems.
- Some filesystems or providers do not support locking or support it only partially.
- FileLock does not replace thread synchronization within the same JVM.
- FileLock does not protect against processes using a different lock file; path aliases are safe only when verified to resolve to the same lock object.
- FileLock does not turn multiple files into a single transaction.
- Locks do not by themselves guarantee durability of written data.

Test on the exact filesystem type, mounts, and deployment environment. Never extrapolate results from a developer machine to NFS, SMB, container volumes, or other storage providers.

## 15. Locking Multiple Resources and Avoiding Deadlock

If an operation updates multiple data files, multiple lock files may need to be acquired. All processes must acquire them in the same stable order, such as sorting resource IDs lexicographically:

~~~text
customer-10.lck
customer-20.lck
settings.lck
~~~

If A acquires lock X then waits for Y while B acquires Y then waits for X, both can deadlock. Acquiring locks in a global order and releasing in reverse order prevents wait cycles.

With lock striping in the JVM, deduplicate stripes and sort by index before acquiring multiple locks. At the process level, lock files must have stable names corresponding to resource IDs. If a multi-file operation needs atomic commit, locks only prevent cooperating writers from interleaving; a journal or manifest generation is still necessary to recover when a process crashes between replacements.

## 16. Workflow for Replacing a Data File Under a Stable Lock File

A complete workflow:

1. Canonicalize the resource ID and resolve the stable lock path.
2. Acquire the local in-JVM lock.
3. Open the lock file with CREATE and WRITE, without truncating.
4. Acquire an exclusive FileLock on the lock file.
5. Read the current data file and verify version/checksum.
6. Build new content from the read version.
7. Create a temp file in the same directory as the data file.
8. Write full contents and force per policy.
9. Replace the data file via atomic move if supported by the provider.
10. Verify commit state or transition to reconciliation if the outcome is ambiguous.
11. Close FileLock and channel.
12. Release the local lock.

The stable lock file is not renamed or cleaned up after step 9. Other processes continue using the same lock identity for subsequent data generations.

## 17. Testing Rename and Lock Behavior

Run multi-process tests, not merely multi-threaded tests in the same JVM:

| Scenario | How to Test | Expected Outcome |
|---|---|---|
| A holds stable lock, B acquires same lock | B calls lock/tryLock | B blocks or fails to acquire the lock |
| A replaces data file while holding stable lock | B waits on stable lock then reads data | B updates only after A releases the lock |
| A locks data file then replaces that data file | B opens new pathname and tries locking | Observe OS/provider differences; test illustrates unsafe design |
| Lock file is renamed/recreated while A holds lock | B opens new lock path | Can create two lock identities; operation must be forbidden in production |
| A terminates abnormally while holding lock | B attempts to acquire stable lock | Lock released per platform behavior; lock file remains |
| Two threads in same JVM call FileChannel.lock | Both target same resource | Local lock serializes; no unexpected overlap occurs |
| Two alias paths point to one storage area | Two processes use different aliases | Verify they genuinely lock the same object and namespace |
| Network filesystem or container volume | Re-run test suite on that environment | Document exact results and limitations |

For tests that replace the lock file, run them only in isolated test directories. The goal is to demonstrate why that operation is forbidden, never to include it in production procedures.

## 18. Diagnosing When a Process Fails to Acquire a Lock

When lock() waits too long or tryLock() returns null, record:

- Resource ID and canonicalized lock path.
- Host/process ID and wait start timestamp.
- Lock mode and byte offset/length region.
- Elapsed wait time and timeout.
- FileStore/provider and filesystem type if available.
- Channel state and OS/provider error details.
- Pending operation ID if present.

Never log sensitive data file contents in lock logs. Never delete the lock file or create a new file just to resolve a timeout. To identify the process holding a lock, use administrative tools appropriate for the OS and filesystem; Java FileLock does not offer a portable API to list every lock-holding process.

Timeouts can indicate a slow writer, a hung process, a slow network filesystem, or an inconsistent lock protocol. Investigate the root cause before intervening on files.

## 19. Common Mistakes

- **Locking the data file directly then atomically replacing that same file:** the lock-holding handle can stay bound to the old object while the pathname points to the new object.
- **Renaming the lock file to rotate it:** creates multiple lock identities for the same resource.
- **Deleting the lock file when no lock-holding process is seen:** another process may still have an open channel or be waiting.
- **Creating a temp-named lock file every time:** processes no longer contend at a single coordination point.
- **Using only FileLock for multiple threads in the same JVM:** risks OverlappingFileLockException; a local mutex is needed.
- **Using only ReentrantLock across multiple JVMs:** each process has its own lock registry.
- **Opening the lock file with TRUNCATE_EXISTING:** alters the lock object and can break the protocol.
- **Using a PID in the lock file to conclude a lock is stale:** PIDs can be reused or belong to a different host.
- **Assuming FileLock is always mandatory:** processes bypassing advisory locks can still write.
- **Failing to unify canonical lock paths:** processes may lock different paths/objects.

## 20. Design and Operations Checklist

Before putting a data store into production, confirm:

- [ ] Lock files are separate from replaceable data files.
- [ ] Lock paths are stable by resource ID.
- [ ] All processes use the same root, lock path, and lock region.
- [ ] Lock files are never renamed, replaced, truncated, or deleted during operation.
- [ ] Channels and FileLocks are held throughout the entire protected operation.
- [ ] Threads within the same JVM are coordinated via a local lock.
- [ ] Readers participate in the lock protocol if multi-step consistent snapshots are needed.
- [ ] Data temp files are created on the same filesystem as the data target when atomic move is needed.
- [ ] Ambiguous move outcomes are handled via reconciliation.
- [ ] Network filesystems/providers are tested separately.
- [ ] Process crashes release locks per verified behavior.
- [ ] Logs capture resource ID, process ID, wait duration, and operation ID.

## Conclusion

Renaming or replacing a file currently used as a lock target can cause the pathname to point to a new object while the old channel still holds a lock on the previous object. Therefore, never use replaceable data files as lock identities. Create a separate, stable lock file keyed by resource ID so all processes open and lock the exact same object; keep it intact throughout the operational lifecycle. Combining an in-JVM ReentrantLock with interprocess FileLock, replacing data files separately under the stable lock, and testing on the target filesystem prevents two processes from both believing they hold an exclusive lock.