# Protection Scope of Java Locks and OS File Locks

## 1. Why Distinguish Between In-JVM Locks and Interprocess Locks?

When multiple threads update the same file concurrently, the application needs to prevent overlapping read-modify-write operations from causing data loss. When multiple processes access a data store concurrently, the scope of protection must also extend beyond a single JVM.

Java provides several locking mechanisms, but they protect different scopes:

- **synchronized and monitors:** coordinate threads using the same monitor within a single JVM.
- **ReentrantLock and classes in java.util.concurrent.locks:** coordinate threads within a JVM through a shared lock object.
- **FileLock:** asks the operating system/provider to lock a region of a file to coordinate processes that follow the locking protocol.

A ReentrantLock does not by itself prevent another Java process or a native program from modifying the same file. Conversely, FileLock does not replace in-JVM locking either, because Java defines file locks on a JVM-wide basis, and overlapping lock region requests from the same JVM can throw OverlappingFileLockException instead of waiting for each other.

A safe design typically combines both layers:

1. An in-JVM lock to coordinate threads and repository instances within the same process.
2. FileLock on a stable lock file to coordinate other processes.
3. Executing the entire critical section under both locks, from reading the current state through writing and publishing the new state.

## 2. What synchronized Protects

synchronized locks a monitor associated with an object or a class. Only threads contending for the same monitor must wait for one another.

~~~java
final class CounterStore {
    private long nextSequence;

    public synchronized long nextSequence() {
        return ++nextSequence;
    }
}
~~~

In this example, threads calling nextSequence() on the same CounterStore instance are serialized. If two different instances are created, each instance has its own monitor and two threads can run concurrently.

Using synchronized on a static method locks the monitor of the corresponding Class object:

~~~java
final class GlobalCounter {
    private static long next;

    public static synchronized long nextSequence() {
        return ++next;
    }
}
~~~

The monitor of GlobalCounter.class only coordinates threads within the same JVM. Another process has its own GlobalCounter class and its own monitor, so it is not blocked by the monitor in the current process.

In addition to mutual exclusion, synchronized establishes a happens-before relationship between an unlock operation and a subsequent lock on the same monitor. This ensures that threads within the JVM observe memory changes according to the Java Memory Model.

However, happens-before does not mean the data has been written to the storage device. Memory locking and I/O synchronization are two different concerns.

## 3. ReentrantLock Protects Threads Within the JVM

ReentrantLock provides finer control over wait timeouts, lock acquisition attempts, fairness, and wait conditions:

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class InMemoryState {
    private final ReentrantLock lock = new ReentrantLock();
    private long generation;

    long advance() {
        lock.lock();
        try {
            return ++generation;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Always place unlock() in a finally block so the lock is released even if the critical section body throws an exception.

Some commonly used methods:

| Method | Behavior |
| --- | --- |
| lock() | Waits until the lock is acquired |
| lockInterruptibly() | Allows waiting to be canceled when the thread is interrupted |
| tryLock() | Attempts immediate acquisition, returning false if unavailable |
| tryLock(timeout, unit) | Waits up to the specified duration |
| unlock() | Releases one hold on the lock |
| isHeldByCurrentThread() | Checks whether the current thread holds the lock |

ReentrantLock is a reentrant lock: a thread holding the lock can acquire the same lock again. Each successful acquisition must have a corresponding unlock.

For file data, ReentrantLock is sufficient only if all access operations occur within the same JVM and use the same lock object. When multiple processes are involved, an interprocess locking mechanism must be added.

## 4. Scope of FileLock

FileLock belongs to the java.nio.channels package. It represents a lock on a byte region of a file, requested through FileChannel.

~~~java
FileLock lock = channel.lock();
~~~

Calling lock() requests an exclusive lock over the entire file and may block if another process holds a conflicting lock. A specific byte region can be specified:

~~~java
FileLock lock = channel.lock(position, size, shared);
~~~

Where:

- position is the non-negative starting byte offset.
- size is the number of bytes in the locked region.
- shared is true to request a shared lock; false to request an exclusive lock.

The locked region does not have to lie within existing data. Some systems allow locking a region beyond EOF. This is useful when defining a dedicated lock region, but processes must agree on the exact offset and size.

FileLock can be released via release() or when the owning channel is closed. FileLock implements AutoCloseable, so it can be managed with try-with-resources.

## 5. FileLock Is Not an In-JVM Thread Lock

This is the most error-prone aspect of using FileLock:

- A file lock is held on behalf of the entire JVM.
- File locks are not designed to replace locking between threads within the same JVM.
- If the JVM already holds an overlapping lock on the same file, another overlapping lock request from the same JVM may throw OverlappingFileLockException.
- Two threads in the same JVM must not rely on calling channel.lock() sequentially to wait for each other automatically.

Unsafe example when two threads run concurrently:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    updateStore();
}
~~~

If two threads request overlapping lock regions in the same JVM, the second thread may receive OverlappingFileLockException. It will not necessarily wait for the first thread to release the lock as many expect.

The correct approach is to acquire the in-JVM lock first, then acquire the FileLock:

~~~text
Thread A ----+
             +--> In-JVM ReentrantLock
Thread B ----+             |
                           v
                    FileChannel.lock()
                           |
                           v
                    file critical section
                           |
                           v
                    release FileLock
                           |
                           v
                    release ReentrantLock
~~~

The in-JVM lock serializes threads. FileLock coordinates with other processes. The lock acquisition order must be identical across all code paths to avoid deadlock.

## 6. File Locks May Be Advisory or Platform-Dependent

FileLock asks the provider and operating system to apply a lock. How other programs are affected depends on the platform:

- On many Unix systems, file locks are typically advisory: another process can still read/write if it does not check or obey the lock.
- On some platforms, the operating system may enforce access restrictions on certain I/O operations.
- Network filesystems, containers, and custom providers may behave differently from local filesystems.

Therefore, do not assume FileLock automatically prevents every program from modifying the file. It is a cooperative protocol. Every participating writer and reader must lock the same file, the same region, and in the same order.

If an external program ignores the advisory lock and writes directly to the file, a Java application cannot rely on FileLock to prevent that modification. System access permissions, directory permissions, and participating writers must be controlled.

## 7. Use a Stable Lock File

For a data store that can be updated by writing a temporary file and then performing an atomic move to replace the main file, do not lock the data file directly and then replace that same path.

FileLock is bound to the file object that the channel opened. When the data file is renamed/replaced, the path may point to a new file object while the lock remains bound to the old object. Another process opening the new path may not contend for the same lock.

Use a separate, stable lock file:

~~~text
data/
  store.lock       <- interprocess lock, never replaced or deleted
  state.dat        <- data that can be atomically replaced
  .state-abc.tmp   <- temporary file during update
~~~

All processes must lock the same store.lock. The state.dat data can be written to a temporary file and published while the lock remains on store.lock without changing the underlying file object.

Important rules:

- Create the lock file once and keep it stable.
- Do not delete the lock file after releasing the lock.
- Do not replace the lock file via atomic move.
- Do not create multiple different lock names for the same data store.
- All processes must use the same lock path and the same lock-region convention.

The existence of store.lock does not mean the file is currently locked. The actual lock is managed by the operating system; the lock file can exist persistently even when no process holds the lock.

## 8. Combining ReentrantLock and FileLock

The following example uses a shared ReentrantLock within the JVM, then acquires an exclusive lock on the lock file. The callback runs inside the critical section:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class StoreLock {
    @FunctionalInterface
    interface IOAction {
        void run() throws IOException;
    }

    // All instances in the JVM must share this lock for the same data store.
    private static final ReentrantLock JVM_LOCK = new ReentrantLock();

    static void withExclusiveLock(Path lockPath, IOAction action)
            throws IOException, InterruptedException {

        Path absoluteLock = lockPath.toAbsolutePath().normalize();
        Path parent = absoluteLock.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        JVM_LOCK.lockInterruptibly();
        try (FileChannel channel = FileChannel.open(
                    absoluteLock,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
             FileLock fileLock = channel.lock()) {

            if (!fileLock.isValid()) {
                throw new IOException("File lock is no longer valid");
            }

            action.run();
        } finally {
            JVM_LOCK.unlock();
        }
    }
}
~~~

Invocation:

~~~java
StoreLock.withExclusiveLock(lockPath, () -> {
    Snapshot current = readSnapshot(dataPath);
    Snapshot updated = applyChange(current, command);
    publishSnapshotAtomically(dataPath, updated);
});
~~~

The methods readSnapshot(), applyChange(), and publishSnapshotAtomically() represent the repository logic. The key requirement is that the entire read-modify-write-publish sequence lies inside the callback without releasing the lock mid-way.

If only the write portion is locked while the old state is read outside the lock region, two processes can still read the same version and then overwrite each other in turn. This is a lost update.

The example above uses a single static lock for illustration and simplicity. An application with multiple data stores can use a ConcurrentHashMap<Path, ReentrantLock> registry to maintain a separate lock per lock file. The registry must normalize paths consistently, be shared by all repository instances in the JVM, and have a lifecycle management policy so memory does not grow unboundedly.

toAbsolutePath().normalize() only normalizes path components and does not unify all aliases caused by symbolic links or hard links. Processes must agree on the lock path; it is best to configure a single canonical path and not access the same store via multiple aliases.

## 9. Using tryLock When Unbounded Waiting Is Undesirable

lock() waits until the lock can be acquired. If the application needs to fail fast or enforce a timeout, tryLock() can be used:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryAcquire(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException e) {
            throw new IOException("Current JVM already holds an overlapping lock", e);
        }
        if (lock == null) {
            return false; // Another process holds a conflicting lock region.
        }

        try (FileLock held = lock) {
            performShortOperation();
            return true;
        }
    }
}
~~~

In this example, performShortOperation() represents illustrative work; lockPath must reside in an existing directory. Opening with CREATE ensures the lock file is created if absent, though the application must still keep this file stable afterward.

This example illustrates only the FileLock portion; in a real application, a shared ReentrantLock within the JVM is still required before calling tryLock().

There are two distinct outcomes:

- tryLock() returns null: the lock could not be acquired because another program holds a conflicting lock.
- tryLock() throws OverlappingFileLockException: the current JVM already holds an overlapping lock; check in-JVM coordination.

If a timeout is needed, tryLock() can be retried in a loop with a bounded wait time, backoff, and interruption checks. Do not loop continuously without pausing, as that causes busy-waiting and consumes CPU.

## 10. Shared Locks and Exclusive Locks

FileLock supports requesting shared and exclusive locks:

| Lock Type | Purpose | Interaction |
| --- | --- | --- |
| Shared lock | Allows multiple readers to hold the lock concurrently if the provider supports it | Conflicts with exclusive locks on overlapping regions |
| Exclusive lock | Grants one writer exclusive rights to update the locked region | Conflicts with overlapping shared and exclusive locks |

Example of a reader acquiring a shared lock on the lock file:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (FileChannel channel = FileChannel.open(
        lockPath, StandardOpenOption.READ);
     FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {

    if (!lock.isValid()) {
        throw new IOException("Shared lock is no longer valid");
    }

    readConsistentSnapshot(dataPath);
}
~~~

The lock file must be created before a reader opens it with READ. A writer opens the same lock file with WRITE and acquires an exclusive lock. If the provider does not support shared locks, a shared request may be converted into an exclusive lock; lock.isShared() can be checked to determine the actual lock type granted.

Do not attempt to upgrade a shared lock to an exclusive lock directly by acquiring an additional overlapping lock. Typically, you must release the shared lock, acquire the exclusive lock, and then re-read and verify the state because the data may have changed in the interim.

Shared locks are useful only when all writers follow the exclusive-lock protocol on the same lock file. An unlocked reader can still observe inconsistent state if a writer modifies the file in place.

## 11. Whole-File Locking or Byte-Range Locking?

Whole-file locking is simpler:

~~~java
FileLock lock = channel.lock();
~~~

Range locking allows multiple processes to work on non-overlapping byte regions:

~~~java
FileLock lock = channel.lock(recordOffset, recordLength, false);
~~~

For example, a format with a header at the start and multiple fixed-offset records can use separate locks per record. However, range locking makes the protocol more complex:

- All processes must compute the exact same offset and length.
- Overlapping lock regions can cause blocking or errors.
- Changing record sizes can invalidate old offsets.
- Updating shared indexes or metadata still requires a separate lock.
- An acquisition order for multiple range locks must be defined to avoid deadlock.

If modifying a record also updates a header, index, or overall checksum, locking only the record region may not suffice. Lock the entire structure or use an explicit lock ordering.

FileLock does not automatically lock by record name, business key, or Java object. It locks only the requested byte region.

## 12. Lock Lifecycle and Resource Release

A lock must be held for the entire critical section and reliably released upon exit.

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    updateStore();
}
~~~

Resource closing order in try-with-resources is the reverse of declaration order: FileLock is closed first, followed by FileChannel. Closing the channel also releases locks held through that channel.

On some operating systems, closing any channel open on the same file can release all file locks held by the JVM on that underlying file, including locks acquired through another channel. Therefore, designate a clear owner for the lock channel, do not open or close auxiliary channels to the same lock file while the lock is active, and close the channel only after all lock regions have been released.

Important precautions:

- Do not return FileLock outside and close the channel before the critical section finishes.
- Do not hold locks while performing network calls or long operations unrelated to the file.
- Do not swallow release/close errors if they affect the operation's contract.
- When a thread is interrupted or a channel is closed abnormally, lock acquisition may fail with an appropriate IOException.
- After a lock is released or its channel is closed, do not continue using that FileLock as if it still provides protection.

FileLock.isValid() indicates whether the lock object is still valid according to the API. It does not replace IOException handling and does not prove that all external programs respect the lock.

## 13. Locks Are Released When a Process Crashes

FileLock is managed by the operating system/provider. When a process terminates or the OS closes the corresponding file handles, locks are typically released according to platform mechanisms. This differs from a flag-style lock file where the application writes a PID and deletes the file on exit.

Do not use the existence of a store.lock file as a sign that a process is running. If a process crashes, the file remains on disk even though the OS lock has been released.

Diagnostic information such as PID, hostname, or start time may be written to the lock file, but that information is not proof of ownership. PIDs can be reused, machines can reboot, and diagnostic data can be stale.

If owner detection is needed, treat that metadata as observational information. The decision on whether a process may enter the critical section must be based on successfully acquiring FileLock.

## 14. Do Not Delete or Replace the Lock File

A common mistake is deleting the lock file after releasing the lock to keep the directory tidy:

~~~text
Process A: lock store.lock
Process A: unlock store.lock
Process A: delete store.lock
Process B: open old store.lock or waiting
Process C: create new store.lock
~~~

After the path is recreated, two processes may be operating on two different file objects. A lock on the old object does not necessarily conflict with a lock on the new object. This can break the entire interprocess protocol.

Therefore, the lock file should be a stable part of the data store structure. It can be kept empty or hold diagnostic metadata, but it must not be replaced or deleted while processes may be using the store.

If the data store needs to be moved, there must be a procedure to stop all processes, ensure no lock holders remain, move both the data and the lock file, and then configure all processes to use the same new location.

## 15. Avoiding Lost Updates by Locking the Entire Cycle

Suppose two processes concurrently increment a counter stored in a file:

~~~text
Initial value: 10

Process A reads 10
Process B reads 10
Process A writes 11
Process B writes 11

Result: 11
Expected correct result: 12
~~~

Both processes wrote a valid value, but A's update was lost. This is a lost update.

The lock must cover the entire cycle:

~~~text
Acquire JVM lock
    |
    v
Acquire FileLock
    |
    v
Read current value
    |
    v
Compute new value
    |
    v
Write and force / publish
    |
    v
Release FileLock
    |
    v
Release JVM lock
~~~

If only the write operation is locked, two processes can still read the same old value before acquiring the lock. Once each acquires the lock, it writes a result based on a stale snapshot.

An easy rule to remember: all operations that depend on one another must reside in the same critical section. For read-modify-write, the critical section begins before the read and ends after the new state has been written/published according to the protocol.

## 16. FileLock Does Not Replace Atomicity and Durability

Locking only coordinates who may execute operations inside the critical section. It does not by itself make writes atomic or durable.

| Mechanism | Solves |
| --- | --- |
| ReentrantLock | Coordinates threads within the same JVM |
| FileLock | Coordinates protocol-compliant processes on a file region |
| Temp file + atomic move | Publishes snapshot in a single step if supported by the provider |
| FileChannel.force(true) | Requests synchronization of file content and metadata |
| Checksum | Detects certain forms of corruption or partial writes |
| Journal/commit marker | Helps determine update state and recovery |

A safe update workflow might look like:

1. Acquire the JVM lock.
2. Acquire FileLock on the stable lock file.
3. Read and verify the current snapshot.
4. Build the new snapshot.
5. Write the temporary file and force it.
6. Atomic move to publish.
7. Synchronize directory metadata if supported by the platform and required by the durability contract.
8. Release FileLock.
9. Release the JVM lock.

If force or move fails, do not report success. During recovery, inspect the snapshot and checksum to identify a valid version.

## 17. Behavior on Network Filesystems and Deployment Environments

Do not assume FileLock behaves identically across all storage locations:

- Local filesystems usually have locking behavior directly supported by the operating system.
- Network filesystems depend on the server, protocol, client, and mount options.
- Some container volumes may use underlying storage layers with different semantics.
- Synchronized or cloud-backed filesystems may have latency and custom lock implementations.

Testing must be conducted on the actual production filesystem and platform. If multiple machines write to a store on a network share, verify whether locks actually coordinate across machines. Without reliable guarantees, use a single service/leader as the writer or a storage system with appropriate transactional mechanisms.

FileLock is also not a general-purpose distributed locking mechanism. It does not provide leases with fencing tokens, does not resolve split-brain, and does not automatically detect a hung process that still holds resources in the way the application expects.

## 18. Common Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Using synchronized only | Other processes are not coordinated | Combine with FileLock on a shared lock file |
| Using FileLock only for threads | OverlappingFileLockException within the same JVM | Use a shared ReentrantLock before FileLock |
| Each repository instance has its own ReentrantLock | Instances in the same JVM still run concurrently | Use a lock registry keyed by store/path |
| Locking a file directly that will be atomically replaced | Lock may remain bound to the old file object | Use a separate, stable lock file |
| Deleting the lock file after release | Another process may lock a different file object | Keep the lock file long-lived |
| Locking only the write operation | Lost update when two processes read the old value | Lock the entire read-modify-write cycle |
| Calling tryLock without handling null | Proceeds without holding the lock | Stop or retry with timeout/backoff |
| Ignoring OverlappingFileLockException | Masks in-JVM coordination bugs | Treat as a design bug or same-JVM contention |
| Assuming all processes obey the lock | External writers can modify the file | Enforce access permissions and protocol |
| Holding locks while waiting on the network | Increases contention and risk of blocking | Keep critical sections short |
| Using range locks with inconsistent offsets | Writers may fail to lock the same region | Define a shared layout and byte unit |
| Relying on lock file existence to detect active process | False detection after crash | Rely on actual FileLock state |

## 19. Testing In-JVM and Interprocess Locks

Two separate scopes must be tested:

| Test Case | What to Verify |
| --- | --- |
| Two threads using the same ReentrantLock | Critical sections do not overlap |
| Two repository instances in the same JVM | Lock registry shares the exact same object |
| Two threads calling FileChannel.lock() on overlapping regions | Do not assume the second thread waits automatically; handle OverlappingFileLockException |
| Two processes locking the same lock file | Only one process holds the exclusive lock at a time |
| One process holds the lock while another calls tryLock | Receives null or documented provider behavior |
| Process killed while holding the lock | OS releases the lock when handles are closed |
| Lock file replaced while running | Test demonstrates why replacement must be forbidden |
| Two processes incrementing a counter concurrently | No lost updates |
| Reader uses shared lock and writer uses exclusive lock | Reader/writer follow the same lock protocol |
| Network filesystem | Locking semantics verified on the deployment environment |
| Writer crashes during publish | Old/new snapshot verified according to atomic publish protocol |

A multi-process test should launch two independent JVMs pointing to the same temporary directory. Each process loops many times performing a counter increment under the same lock file. After both finish, read the result and compare it with the expected total number of increments.

Do not check only the final result. Log lock acquisition/release timestamps, PIDs, and sequence numbers to detect overlapping critical sections. Do not use a static variable in tests as proof of interprocess locking because two JVMs have separate memory spaces.

## 20. Pre-Production Checklist

| Question | Required Outcome |
| --- | --- |
| Are there multiple threads in the same JVM? | Shared ReentrantLock/synchronized in place |
| Do multiple processes access it concurrently? | FileLock on the same lock file in place |
| Do all processes use the same lock path? | Path configured and normalized consistently |
| Is the lock file stable? | Not deleted, renamed, or replaced |
| Is the lock region consistent? | Offset and size clearly defined |
| Is OverlappingFileLockException handled? | Error recognized, not ignored |
| Is there a timeout or waiting policy? | Caller knows when to wait or reject |
| Does the critical section cover read-modify-write? | No lost updates |
| Are locks released on error? | Full try-with-resources and finally blocks |
| Are multiple filesystems/providers involved? | Tested on the real environment |
| Are atomic move or force used? | Designed separately outside the locking mechanism |
| Are there external processes not obeying the lock? | Access permissions and writers controlled |

In-JVM locks and FileLock address two different coordination scopes. When combining a shared thread lock, a stable lock file, a consistent lock acquisition protocol, and a critical section spanning the entire read-modify-write cycle, an application can prevent cooperating processes from overwriting each other's state. Atomicity, durability, and recoverability still need to be designed using the corresponding storage mechanisms.