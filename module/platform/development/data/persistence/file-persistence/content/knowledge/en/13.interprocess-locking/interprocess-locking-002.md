# Using FileLock with FileChannel

When multiple processes access the same file-based data store concurrently, in-memory locks within a single JVM are not sufficient for coordination. Each process has its own heap, monitors, and lock objects. Java NIO provides **FileLock** through **FileChannel** so processes can coordinate access to a file or a byte region of a file, provided the filesystem and operating system support the corresponding locking mechanism.

FileLock is useful when multiple processes need to serialize read-modify-write operations, allocate sequences, append records, or update manifests. However, locking does not by itself make data durable, does not create multi-file transactions, and does not replace thread locks within the same JVM. The application must define the locked resource, byte range, channel lifecycle, and the protocol that all writers follow.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, FileLock is commonly combined with a stable lock file, temporary file writes, checksum verification, FileChannel.force, and version publication via move or commit markers. This lesson focuses on using FileLock within its proper scope and the limitations to account for when deploying on real filesystems.

## 1. Why Is Interprocess Locking Needed?

Suppose two Java processes concurrently update a state file:

~~~text
Process A: read value 10
Process B: read value 10
Process A: compute value 11
Process B: compute value 11
Process A: write 11
Process B: write 11
~~~

Each process may complete its I/O successfully, yet the final result is 11 instead of 12. This is a lost update. Locks such as synchronized or ReentrantLock in Process A have no effect on Process B because the two processes do not share the same JVM monitor or lock object.

Situations that commonly require interprocess coordination:

- Multiple application instances writing concurrently to a shared data directory.
- A background process updating a manifest while the main process appends records.
- Maintenance tools or scheduled jobs accessing the store alongside the running application.
- Multiple independent workers needing to allocate sequences or create uniquely named segments.
- Processes concurrently performing retention, archiving, or index rebuilding.

FileLock provides a mechanism for processes to cooperate on access rights. All participating processes must use the same lock file, the same lock-region convention, and the same lock acquisition order.

## 2. FileLock and FileChannel

FileLock is a lock on a region of a file. Java creates the lock via FileChannel:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runExclusive(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        if (!lock.isValid()) {
            throw new IOException("FileLock is no longer valid");
        }

        // Critical section: operate on the locked resource.
    }
}
~~~

The example opens the lock file with CREATE, READ, and WRITE. If the file does not exist, it is created; then the channel requests an exclusive lock over the entire file. Upon exiting try-with-resources, FileLock is released and the channel is closed.

You do not need to write data to the lock file for the lock to take effect. Lock state is managed by the operating system or filesystem; the presence of the lock file on disk does not mean a process currently holds the lock.

The lock file requires an existing parent directory and appropriate access permissions. In real systems, choose an absolute path derived from a configured storage root rather than letting the lock file location depend on the working directory.

## 3. Exclusive and Shared Locks

FileLock has two modes:

- **Exclusive lock:** only one party can hold the lock on the corresponding byte region. This is the typical choice for writers.
- **Shared lock:** multiple parties can hold shared locks simultaneously on the same region; typically used by readers when writers acquire exclusive locks.

The zero-argument lock method on FileChannel:

~~~java
FileLock lock = channel.lock();
~~~

is equivalent to requesting an exclusive lock on the entire file. You can explicitly specify the byte region and mode:

~~~java
FileLock shared = channel.lock(0L, Long.MAX_VALUE, true);
FileLock exclusive = channel.lock(0L, Long.MAX_VALUE, false);
~~~

Parameters include:

| Parameter | Meaning |
|---|---|
| position | Starting byte offset of the lock region, from the beginning of the file |
| size | Length of the lock region in bytes |
| shared | true requests a shared lock; false requests an exclusive lock |

A shared lock request may be converted by the provider or operating system into an exclusive lock if the platform does not support shared locks. Use isShared() to check the actual lock type granted. Therefore, never assume a shared request always permits multiple readers to run in parallel.

To use a shared lock, the channel must be opened for reading. In practice, opening with READ and WRITE often gives broader compatibility with locking operations, though required permissions still depend on the operating system and filesystem.

## 4. Whole-File Locking or Byte-Range Locking?

Whole-file locking is suitable when all write operations need to be serialized on a single logical resource:

~~~java
try (FileLock lock = channel.lock()) {
    // One writer at a time for the entire lock file.
}
~~~

Byte-range locking can be useful when a file contains independent record regions:

~~~java
long recordOffset = 4096L;
long recordSize = 128L;

try (FileLock lock = channel.lock(recordOffset, recordSize, false)) {
    // Coordinate access to the corresponding byte region.
}
~~~

All processes must compute the exact same offset and size according to the same format. If records have variable length, offsets may shift after appends or compaction; in that case, an index and a consistent index update protocol are required.

Byte-range locking has no awareness of application record boundaries. It only locks a span of bytes. If an update operation needs to modify a header, payload, and index across multiple regions, locking only a payload region may be insufficient. When there is no clear independent partitioning model, locking the whole resource is generally easier to control.

## 5. lock() and tryLock()

FileChannel provides two ways to acquire a lock:

- **lock():** waits until the lock is acquired or the operation fails.
- **tryLock():** attempts immediate acquisition; returns null if the lock region is currently held by another program.

Example using tryLock:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryRun(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException exception) {
            throw new IOException(
                    "Current JVM already holds an overlapping lock on the file", exception);
        }

        if (lock == null) {
            return false;
        }

        try {
            // Execute critical section.
            return true;
        } finally {
            lock.release();
        }
    }
}
~~~

When the lock is held by another process, tryLock typically returns null. If the lock region overlaps a lock currently held or requested by another thread in the same JVM, Java may throw OverlappingFileLockException. This is why an application still needs an internal JVM lock alongside FileLock.

If a timeout is needed, tryLock can be retried until a deadline with bounded backoff. Interruption must be checked and tight busy loops avoided because they consume CPU. Never treat an arbitrary wait timeout as proof that the lock-holding process has died.

## 6. FileLock Does Not Replace In-JVM Thread Locks

FileLock is managed at the JVM and operating system scope; it is not a general-purpose thread synchronization tool. Java documentation warns that file locks are not suitable for controlling access among multiple threads within the same JVM.

When two threads in the same JVM request overlapping lock regions, one thread may receive OverlappingFileLockException instead of waiting the way ReentrantLock does. Hence, the standard pattern has two layers:

1. Use synchronized or a shared ReentrantLock to serialize threads within the JVM.
2. Once the internal lock is held, use FileLock to coordinate with other processes.

All components within the same JVM must use the same internal lock object for the same lock file. If each repository creates its own ReentrantLock, they can still contend on FileLock and throw OverlappingFileLockException.

Example:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.concurrent.locks.Lock;

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}

final class InterprocessGuard {
    private final Path lockFile;
    private final Lock jvmLock;

    InterprocessGuard(Path lockFile, Lock sharedJvmLock) {
        if (lockFile == null || !lockFile.isAbsolute()) {
            throw new IllegalArgumentException("lockFile must be absolute");
        }
        this.lockFile = lockFile.normalize();
        this.jvmLock = Objects.requireNonNull(sharedJvmLock);
    }

    void withExclusiveLock(IOAction action) throws IOException {
        Objects.requireNonNull(action);
        Path parent = lockFile.getParent();
        if (parent == null) {
            throw new IOException("Lock file has no parent directory");
        }
        Files.createDirectories(parent);

        jvmLock.lock();
        try (FileChannel channel = FileChannel.open(
                lockFile,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock fileLock = channel.lock()) {

            if (!fileLock.isValid()) {
                throw new IOException("Failed to acquire a valid FileLock");
            }
            action.run();
        } finally {
            jvmLock.unlock();
        }
    }
}
~~~

Every InterprocessGuard protecting the same lock file in the JVM must receive the same sharedJvmLock. The example uses an injected Lock to express the sharing requirement; an application can manage locks per resource in a registry. The registry needs a lifecycle policy so it does not retain a lock object forever for every path ever seen.

## 7. Use a Separate, Stable Lock File

A dangerous design flaw is locking the data file directly and then replacing it via atomic move:

~~~text
Process A opens state.dat and locks the current file object
Process B writes state.tmp and moves it to replace state.dat
Process C opens the new state.dat and acquires a lock on the new file object
~~~

Process A's lock is bound to the file object it opened. When the name state.dat is replaced with another object, Process C may be locking the new object while Process A still holds a lock on the old object. Two processes think they are locking the same path, yet in reality they may lock two different objects.

The standard solution is a separate, stable lock file that is never replaced:

~~~text
store/
  state.dat
  state.lock
~~~

Writers always lock state.lock, then read or replace state.dat. The lock file is not renamed, truncated, or deleted during normal operation. Replacing state.dat does not alter the object used for lock coordination.

Do not delete the lock file right after releasing the lock. If Process A still holds a handle to the old file object while Process B deletes the name and Process C recreates the same name, the processes may lock two different objects. The lock file can live long-term with a size of 0; its existence does not represent locked state.

## 8. The Lock Must Span the Entire Logical Operation

For read-modify-write operations, locking only the final write call is insufficient. The lock must cover:

1. Reading the committed version.
2. Verifying the checksum and version, if present.
3. Computing the new state.
4. Creating a temporary file or new record.
5. Writing all data and verifying it.
6. Forcing contents if required by the durability policy.
7. Publishing via move, manifest, or commit marker.
8. Synchronizing the directory entry if supported by the platform and required by policy.

If the lock is released after reading but before publishing, another writer can alter the underlying data. The first writer may then overwrite the newer update.

FileLock only coordinates processes that adhere to the protocol. If another program writes directly to the file without acquiring the lock, FileLock does not necessarily stop that program.

## 9. Example: Locking Before Replacing a Data File

The example below shows the coordination structure: shared JVM lock, acquiring FileLock on a stable lock file, writing a temporary file, and publishing. The publish function is separated so the store's atomic move, file force, and directory sync policies can be applied:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.concurrent.locks.ReentrantLock;

@FunctionalInterface
interface StatePublisher {
    void publish(Path target, byte[] bytes) throws IOException;
}

final class StateRepository {
    private final Path lockPath;
    private final Path dataPath;
    private final ReentrantLock jvmLock;
    private final StatePublisher publisher;

    StateRepository(
            Path lockPath,
            Path dataPath,
            ReentrantLock sharedLock,
            StatePublisher publisher) {
        if (!lockPath.isAbsolute() || !dataPath.isAbsolute()) {
            throw new IllegalArgumentException("Paths must be absolute");
        }
        this.lockPath = lockPath.normalize();
        this.dataPath = dataPath.normalize();
        this.jvmLock = Objects.requireNonNull(sharedLock);
        this.publisher = Objects.requireNonNull(publisher);
    }

    void update(byte[] newState) throws IOException {
        jvmLock.lock();
        try {
            Path parent = lockPath.getParent();
            if (parent == null) {
                throw new IOException("Lock path has no parent directory");
            }
            Files.createDirectories(parent);

            try (FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE);
                 FileLock lock = channel.lock()) {

                if (!lock.isValid()) {
                    throw new IOException("FileLock is invalid");
                }

                // Read current state, validate, and compute the new state
                // inside the lock region if this is a read-modify-write operation.
                publisher.publish(dataPath, newState);
            }
        } finally {
            jvmLock.unlock();
        }
    }

}
~~~

StatePublisher is the integration point with the store's publisher. The injected implementation must execute the temp -> write -> verify -> force -> publish protocol according to the durability policy and target filesystem. Separating the publisher keeps the locking example focused on process coordination without pretending that FileLock itself performs durable writes.

The example also assumes StateRepository instances sharing the same resource are passed the same ReentrantLock. If each instance receives its own lock, the FileLock layer can throw OverlappingFileLockException when two threads in the same JVM contend for the lock.

## 10. Shared Locks for Readers

If a reader needs to read a file while writers perform in-place updates, a shared lock can be used for readers and an exclusive lock for writers, provided the filesystem supports those semantics:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readUnderSharedLock(Path lockPath, Path dataPath) throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
            lockPath,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock(0L, Long.MAX_VALUE, true)) {

        if (!lock.isValid()) {
            throw new IOException("Shared lock is invalid");
        }
        return java.nio.file.Files.readAllBytes(dataPath);
    }
}
~~~

In practice, the lock file must be created beforehand or opened with CREATE, and every writer must acquire an exclusive lock on the same byte range. The example illustrates a shared lock; if the provider converts the shared request to exclusive, readers will be serialized. lock.isShared() can be inspected to observe the actual lock mode.

If writers use immutable generations and atomic publication, readers may not need long-held locks: they read the published manifest/generation and then open an immutable file. However, there must be a mechanism to retain old generations while readers are using them; if a garbage collector deletes them too early, readers can fail. When multiple files must be read consistently together, readers still require a snapshot or an appropriate locking protocol.

## 11. FileLock and Byte-Range Locking

A file lock can protect a byte region rather than the entire file. For example, processes might use bytes 0-63 for a header and separate regions for records:

~~~java
try (FileLock lock = channel.lock(1024L, 256L, false)) {
    // Byte region [1024, 1280) is locked per provider rules.
}
~~~

Agree on the offset and size convention across all processes. The lock region is typically interpreted as the interval starting at position with length size; do not interpret it as a record number if records have variable sizes.

Byte-range locking can increase concurrency when regions are truly independent. However, it adds protocol complexity:

- Updating a record may also require updating a header or index.
- Two records may share a metadata block.
- Compaction may relocate all offsets.
- The file may be atomically replaced, changing the object to which the lock is bound.

If you cannot prove two update regions are independent, locking the whole lock file is safer and easier to verify.

## 12. Is FileLock Mandatory?

Locking behavior depends on the operating system and filesystem. On many POSIX systems, file locks are advisory: another program can still read or write if it does not check and obey the lock. Some systems have different semantics. Therefore, do not treat FileLock as a barrier protecting against every file access.

Every component with write access to the store must follow the same protocol:

- The main application.
- Workers or schedulers.
- Migration and repair tools.
- Administrative scripts.
- Co-running application versions during a rolling deployment.

If a tool outside the application writes directly to the file without acquiring the lock, FileLock may not stop that behavior. When protection against uncooperative actors is required, restrict filesystem permissions, isolate directories, allow only a single service to own the data, or use a more suitable storage engine.

## 13. FileLock Does Not Replace Durability

FileLock only coordinates access during the time the lock is held. It does not guarantee bytes have been written to the device.

| Mechanism | Responsibility |
|---|---|
| ReentrantLock / synchronized | Coordinates threads within the same JVM |
| FileLock | Coordinates protocol-compliant processes on a file/range |
| FileChannel.force(true) | Requests synchronization of file content and metadata |
| ATOMIC_MOVE | Requests an atomic move operation if supported by the provider |
| Platform-specific directory sync | Requests synchronization of namespace changes when needed |
| Checksum | Algorithmically detects altered or corrupted data |
| Journal/commit marker | Helps determine transaction state and recovery |

A writer may acquire the lock, write the file, and then crash before calling force. When the process terminates, the lock is normally released by the OS, yet the data may not satisfy the durability policy. The next process acquiring the lock cannot assume prior data is valid; it must still run recovery and verify the generation/checksum.

## 14. Lock Lifecycle and Error Handling

FileLock must be released when the critical section ends. The safe approach is using try-with-resources for both FileChannel and FileLock. When the channel closes, locks held via that channel are also released.

FileLock is not reentrant. If a thread holds a region and calls down into another method that tries to acquire an overlapping region on the same file, the second request may throw OverlappingFileLockException. Pass the locked context to inner methods or split the API so FileLock is not acquired nestedly.

Cases to handle:

- **IOException when opening the channel:** may be due to permissions, path, filesystem, or device issues.
- **OverlappingFileLockException:** the current JVM already holds an overlapping lock; inspect the internal lock layer and other code paths.
- **tryLock returns null:** another program holds the lock; decide whether to wait, retry, or report busy.
- **InterruptedException/ClosedByInterruptException:** waiting for a lock can be interrupted; ensure resources and application state are cleaned up properly.
- **Channel closed:** FileLock is no longer valid.
- **Process crash:** the OS normally releases kernel locks when the process/handles terminate, but the lock file remains.

Do not use the existence of the lock file, a stale PID inside it, or a timestamp to conclude a lock is still held. Lock status must be queried through the FileLock mechanism; file contents can only serve as diagnostic metadata and may be stale.

## 15. Multi-Lock Ordering and Deadlock Avoidance

If an operation needs to lock multiple resources, every process must acquire the locks in the same order. For example:

~~~text
Process A: lock tenant-A -> lock manifest
Process B: lock manifest -> lock tenant-A
~~~

The two processes may wait on each other indefinitely. Define a global ordering, such as sorting lock keys by resource ID before acquiring locks.

Within the same JVM, acquire the internal lock first and then acquire FileLock. Every code path must preserve the same order; avoid having one path acquire FileLock before ReentrantLock. If multiple FileLocks are needed, acquire them in a fixed order and release them in reverse order.

Hold locks for as long as needed to protect the logical operation, but avoid performing unrelated work, invoking arbitrary callbacks, or waiting on long network calls while holding a lock. A slow writer can block all other processes.

## 16. Lock Files on Network Filesystems and Deployment Environments

Not all filesystems share the same locking semantics. Network filesystems, NFS, SMB, container volumes, overlay filesystems, and some virtual storage devices can differ in:

- How locks are granted and maintained.
- Behavior when a client disconnects or the server restarts.
- How long it takes to detect a dead process.
- Metadata caching and namespace consistency.
- Behavior during remount or failover.

Do not assume FileLock behaves the same across local NTFS, ext4, APFS, and every NFS/SMB volume. Test on the exact OS version, filesystem, mount options, Java runtime, and container environment used in deployment.

If multiple machines write over a network filesystem, evaluate whether FileLock meets coordination and fencing requirements. In distributed setups, a lock can expire or lose connectivity while an old client continues writing; a lock file alone is insufficient to prevent stale writers. A fencing token/generation or an appropriate coordination service is needed if there is a risk of multiple nodes operating concurrently.

## 17. Testing FileLock

Tests should launch at least two independent JVMs/processes to verify interprocess locking. Two threads in the same JVM do not prove cross-process coordination.

Cases to test:

1. Process A acquires an exclusive lock; Process B calls tryLock and receives a busy status.
2. Process A holds the lock; Process B calls lock and proceeds only after A releases.
3. Two threads in the same JVM use the same shared ReentrantLock and do not trigger OverlappingFileLockException.
4. Two threads bypass the local lock to verify the application detects OverlappingFileLockException.
5. Shared locks and exclusive locks on the target provider.
6. Two non-overlapping byte regions and two overlapping regions.
7. A lock-holding process is terminated; another process can acquire the lock after the OS releases handles.
8. The lock file is not deleted or replaced while processes are using it.
9. The data file is atomically replaced while the stable lock file retains its coordination role.
10. Multiple writers concurrently update a sequence or manifest; no lost updates occur.
11. Network filesystem or container volume if within deployment scope.
12. A writer crashes after acquiring the lock, both before and after force and publish; the next process runs recovery properly.

Tests should use separate processes with timeouts and explicit synchronization mechanisms. Do not use Thread.sleep as proof of ordering; use marker files, pipes, sockets, or latches in the test orchestration layer to determine when each process acquired/released the lock.

## 18. Common Pitfalls

| Mistake | Consequence | Solution |
|---|---|---|
| Using synchronized to coordinate two JVMs | Monitors are not shared across processes | Use FileLock or an IPC mechanism |
| Using FileLock instead of ReentrantLock between threads | May encounter OverlappingFileLockException | Use a shared JVM lock before FileLock |
| Locking the data file and atomically replacing that same file | Another process may lock a new file object under the same name | Use a separate, stable lock file |
| Deleting the lock file after release | Processes may lock different file objects | Keep the lock file stable; do not unlink/replace |
| Locking only the final write statement | Lost updates still occur due to reading an old snapshot | Lock the entire read-modify-write and publish cycle |
| Thinking an existing lock file means it is locked | Lock files normally exist even when no lock is held | Query status through FileLock |
| Thinking FileLock prevents every program from writing | Many systems use advisory locks | Require all writers to cooperate and enforce permissions |
| Using shared locks without checking actual mode | Provider may convert to exclusive | Check isShared and test on the target platform |
| Treating lock acquisition as durable data | Lock does not force bytes or directory entries | Use a separate durability protocol |
| Skipping tests on the deployment filesystem | Semantics may differ from the local filesystem | Run integration tests on the exact volume/runtime |

## 19. Implementation Checklist

- [ ] Choose a separate, stable lock file with an absolute path.
- [ ] Do not replace or delete the lock file during normal operation.
- [ ] Open FileChannel with appropriate read/write permissions and use try-with-resources.
- [ ] Use exclusive locks for writers; use shared locks only when semantics are supported and verified.
- [ ] Choose whole-file or byte-range locking according to the data model.
- [ ] Use the same ReentrantLock within the JVM across all components protecting the same lock file.
- [ ] Acquire the JVM lock before FileLock in a consistent order.
- [ ] Hold the lock throughout the entire read-modify-write and publish cycle.
- [ ] Handle null from tryLock and OverlappingFileLockException.
- [ ] Do not treat the existence of the lock file as lock state.
- [ ] Distinguish locking from force, atomic move, checksums, and recovery.
- [ ] Require all writers to adhere to the locking protocol.
- [ ] Test with multiple processes on the actual filesystem.
- [ ] Provide timeouts, logging, and a handling policy when a lock is held too long.

## 20. Self-Check

1. Why can a ReentrantLock in one JVM not coordinate two Java processes?
2. How does FileChannel.lock() differ from tryLock()?
3. When does tryLock return null and when can it throw OverlappingFileLockException?
4. Is a shared lock always granted as shared on every filesystem?
5. Why is ReentrantLock needed alongside FileLock when multiple threads in one JVM access concurrently?
6. Why should you lock a stable lock file instead of locking a data file that will be atomically replaced?
7. Does FileLock by itself make data durable across crashes?
8. Why must every writer obey the same protocol if locks are advisory?
9. When is a byte-range lock more suitable than a whole-file lock?
10. What needs to be tested on a network filesystem or container volume?

FileLock with FileChannel is a key coordination mechanism when multiple processes share a file-based data store. Using a separate, stable lock file, combining it with an in-JVM thread lock, covering the entire logical operation, and testing on the deployment filesystem helps reduce interprocess race conditions. However, locking only coordinates access; the application still needs write, force, publish, checksum, and recovery protocols to protect data across failures.