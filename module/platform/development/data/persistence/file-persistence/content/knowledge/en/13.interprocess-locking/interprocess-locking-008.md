# Managing Lock Lifecycle on Channel Close or Process Exit

In file-based data persistence applications, interprocess locking helps multiple processes coordinate when accessing a shared data store. Java provides **FileLock** via **FileChannel** so a process can request a lock on a region of a file. The lock remains valid for a defined lifetime and is bound to the opened channel.

Lock lifecycle must be managed explicitly: open the channel, acquire the lock, execute the protected work region, complete or handle errors, release the lock, and close the channel. If the channel closes, locks held by that channel are released. When a process exits, the operating system releases the process's locks; the file used as the lock target may still remain on disk.

Crucially, **a released lock does not mean the data transaction completed**. If a process stops mid-write, the target file may still contain incomplete data. Locking only coordinates access rights; atomicity, durability, verification, and recovery still require separate mechanisms.

This lesson falls within **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file storage in Java via **Path**, **Files**, record formats, and directory organization. Lock lifecycle management is part of interprocess locking design to prevent overlapping writers, avoid holding locks excessively long, and enable subsequent processes to resume safely after a prior process closes its channel or terminates abnormally.

## 1. What Does FileLock Represent?

**FileLock** is an object representing a lock on a file region acquired through FileChannel. There are two main types:

- **Exclusive lock:** only one party is granted rights to lock that region per the operating system and provider mechanisms.
- **Shared lock:** allows multiple parties to hold read locks concurrently on that region if supported by the platform.

Key methods:

| API | Meaning |
|---|---|
| FileChannel.lock() | Waits to acquire an exclusive lock on the entire file |
| FileChannel.lock(position, size, shared) | Waits to acquire a lock on the specified byte region |
| FileChannel.tryLock() | Attempts immediate exclusive lock acquisition; does not wait if the region is locked |
| FileChannel.tryLock(position, size, shared) | Attempts non-blocking acquisition of a byte-region lock |
| FileLock.release() | Releases the lock |
| FileLock.isValid() | Checks whether the lock object is still valid |
| FileLock.close() | Releases the lock; FileLock supports AutoCloseable |

A lock can protect the entire file or only a byte region. For example, if a file contains multiple fixed-offset records, the application can lock the region of a single record. However, byte regions must be computed carefully to avoid unintended overlapping locks between two transactions.

A call to lock() can block for a long time if another process holds the lock. tryLock() fits when the application wants to control waiting itself, return a busy error, or retry after an interval.

## 2. Locks Are Bound to the Channel, Not a Persistent File Flag

A common misconception is that if a .lock file exists, the resource is currently locked. In reality, the FileLock mechanism is managed by the operating system. The file used as the lock target can remain on disk even when no process holds a lock.

For instance, an application creates account-1001.lock for the first time. Process A opens this file and acquires a FileLock. When A releases the lock or exits, account-1001.lock stays on disk. Process B can open that exact file and acquire the lock once A's lock has been released.

~~~text
File account-1001.lock remains on disk
             |
             +-- Process A holds FileLock
             |       |
             |       +-- A calls release() or closes channel
             |               |
             |               v
             |          Lock is released
             |
             +-- Process B acquires FileLock afterward
~~~

Do not delete the lock file after each use. On systems allowing deletion of an open file, Process A may still hold a lock on the old file object while Process B creates a new file with the same name and locks the new object. The two processes may then believe they are locking the same resource while actually locking two different file objects.

Therefore, with a sidecar locking protocol, create a stable lock file and keep its name throughout the data store's lifecycle. Do not truncate, rename, or delete the lock file during routine data cleanup.

## 3. Basic Lifecycle of a FileLock

An exclusive locking flow typically consists of:

1. Resolve the stable lock path for the resource.
2. Open FileChannel with appropriate permissions.
3. Call lock() or tryLock() to acquire FileLock.
4. Check the acquisition result.
5. Execute the entire critical work region requiring coordination.
6. Complete writes, force, and commit as required.
7. Release FileLock.
8. Close FileChannel.

Diagram:

~~~text
Open FileChannel
      |
      v
Request FileLock
      |
      v
Lock acquired?
  |          |
  | Yes      | No / error
  v          v
Execute      Wait, return busy, or handle error
work
  |
  v
Finish or handle error
  |
  v
FileLock.release()
  |
  v
FileChannel.close()
~~~

In practice, using **try-with-resources** ensures FileLock and FileChannel are closed even if the work throws an exception. Resources are closed in the reverse order of declaration, so FileLock closes first and FileChannel closes second.

## 4. Using try-with-resources to Prevent Lock Leaks

Example of locking an entire sidecar file exclusively:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateUnderLock(Path lockPath) throws IOException {
    Path absoluteLock = lockPath.toAbsolutePath().normalize();
    Files.createDirectories(absoluteLock.getParent());

    try (FileChannel lockChannel = FileChannel.open(
                absoluteLock,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {

        // Read state, validate, write temporary file, and commit here.
        // FileLock remains held throughout this entire region.
    }
}
~~~

The lock file is opened with CREATE and WRITE. Do not use TRUNCATE_EXISTING because the lock file contents do not need to be wiped on every lock acquisition. In many designs, the lock file does not even need to hold any bytes; what matters is that processes lock the exact same stable file object.

When exiting the try block:

1. lock.close() is called, which releases the lock.
2. lockChannel.close() is called.
3. If the block body throws an exception, the resources are still closed.
4. If closing also fails, the close exception is recorded as a suppressed exception per try-with-resources rules.

You can call lock.release() explicitly when you want to mark a release point before the channel closes. If using try-with-resources, calling release again is unnecessary unless control flow requires it; closing an already-released FileLock is a no-op.

Example of releasing the lock while keeping the channel open for subsequent unlocked work:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {
    FileLock lock = channel.lock();
    try {
        performProtectedWork();
    } finally {
        lock.release();
    }

    // Channel remains open, but the file region is no longer locked by this lock.
    performUnprotectedWork();
}
~~~

Work after release is no longer protected by FileLock. Place it outside the lock region only if it no longer depends on state requiring coordination with other processes.

## 5. Closing FileChannel Releases Associated Locks

A FileLock is bound to the FileChannel used to acquire it. Under Java's contract, closing a channel releases all locks held through that channel. Therefore, closing the channel is an important release path, even if code does not call FileLock.release() directly.

Example:

~~~java
FileChannel channel = FileChannel.open(
    lockPath,
    StandardOpenOption.CREATE,
    StandardOpenOption.WRITE
);

FileLock lock = channel.lock();

try {
    performCriticalWork();
} finally {
    channel.close();
}
~~~

In this example, closing the channel releases the associated lock. However, the clearer style remains try-with-resources or releasing the lock in finally before closing the channel. That makes resource ownership boundaries obvious to readers.

Do not close a shared channel while another thread is still executing a protected operation. If thread A closes a channel owned by thread B, B's operation can fail and the lock can be released prematurely. Let the owning component manage the channel's lifecycle and do not share close privileges arbitrarily.

If a channel holds multiple FileLocks on non-overlapping regions, closing the channel releases all locks associated with that channel. Hence, a channel shared across transactions requires very clear lifecycle management; closing it affects every transaction relying on those locks.

## 6. How Do release() and close() Differ?

| Operation | Effect |
|---|---|
| FileLock.release() | Releases a specific lock; the channel can remain open and be used for I/O |
| FileLock.close() | Invokes FileLock's close mechanism, equivalent to release |
| FileChannel.close() | Closes the channel, releasing resources and all locks held by the channel |
| Process exit | Operating system releases the process's locks when resources are reclaimed |

If you need to continue using the channel after releasing the lock, call release() on FileLock. If the channel is no longer needed, close both FileLock and the channel.

Do not use FileLock.isValid() as a substitute synchronization check. This method only reports whether the lock object is valid at the moment of inspection; status can change immediately afterward if the channel closes or the lock is released.

An invalidated FileLock object cannot prove the process still owns access rights. All critical operations must execute while the lock is genuinely held.

## 7. What Happens When a Process Exits Normally?

When a Java process exits and the operating system reclaims its handles/file descriptors, locks held by the process are released. This applies when the application terminates normally after closing resources, and it is also the OS-level reclamation mechanism once the process no longer exists.

Nevertheless, applications should actively close resources:

- try-with-resources guarantees lock release along normal control flow.
- Closing channels frees handles promptly and explicitly.
- Active closing avoids relying on garbage collection or shutdown timing.
- Shutdown hooks should not be the sole mechanism for releasing locks because they do not run in every type of exit.

Do not rely on finalize() or Cleaner to manage business locks. Automatic reclamation may run late and offers no timing guarantees. Locks should be released at transaction boundaries through explicit resource management.

## 8. What Happens When a Process Is Killed or Crashes?

If a process is killed, the JVM crashes, or the operating system terminates it, the OS reclaims the process's resources and releases locks held by that process. Other processes can then acquire the lock.

When a machine reboots after an outage, kernel-managed locks from before no longer exist. The sidecar file may remain on disk, yet its presence does not mean a lock is currently held.

Distinguish two states:

- **Operating system lock:** state actively managed by the kernel; released when the process terminates or the associated resource closes.
- **Lock file:** the stable file object used by processes to request the same lock; can persist long-term.

An application must not see a .lock file and conclude the prior process is still alive. Nor should it delete the lock file just because a PID written inside no longer exists. PIDs can be reused, marker data can be stale, and deleting the file can break the shared synchronization point.

### 8.1. Alive but Hung Process

If a process still exists but is deadlocked, paused at a breakpoint, or blocked indefinitely on a service, the OS still views the process as the resource owner. FileLock continues to be held until the channel closes or the process actually terminates. Another process timing out does not cause the lock to expire automatically.

Do not delete the sidecar or invent a new lock to bypass a hung process. Doing so can let two writers modify the same data simultaneously. If the system needs to revoke ownership when a process becomes unresponsive, it needs health monitoring and fencing tokens or an authoritative coordination service. FileLock by itself is not a time-bounded lease.

## 9. A Released Lock Does Not Mean Data Was Rolled Back

Suppose Process A acquires the lock, truncates the main file, writes part of the payload, and is killed. The kernel releases the lock when A exits. Process B can acquire the lock right away, yet the main file may still contain incomplete data.

~~~text
Process A
    |
    +-- Acquire lock
    |
    +-- Open main file and truncate old contents
    |
    +-- Write partial new data
    |
    +-- Crash
          |
          v
OS releases FileLock
          |
          v
Process B acquires lock
          |
          v
Main file may still be corrupted
~~~

FileLock only stops protocol-compliant processes from entering the protected region concurrently. It is not a transaction manager and does not undo I/O operations already performed.

To protect data:

1. Write new contents to a separate temporary file.
2. Write all bytes and check for errors.
3. Call force when durability guarantees require it.
4. Close the channel and verify the temporary file's contents.
5. Publish via atomic move if supported by the provider.
6. Hold the sidecar lock across the entire read-modify-write and commit sequence.
7. At startup, verify the primary file, generation, and staging files before proceeding.

Locking and safe write workflows solve distinct problems and must work together.

## 10. Why Lock a Stable Sidecar File?

When an application replaces a data file via rename, the file object at the destination path can change. Locking the data file directly risks no longer representing the same object that another process opens after the rename.

Example:

~~~text
Before rename:
account.dat  ---> file object A
Process A locks account.dat (A)

After replacement via rename:
account.dat  ---> file object B
Process A still holds lock on object A
Process B opens account.dat and can lock object B
~~~

Two processes can now hold locks on two different file objects despite using the same account.dat path string.

The common pattern is using a sidecar lock file with a stable name:

~~~text
records/
  account-1001.dat
  account-1001.lock
~~~

Every process wanting to read-modify-write account-1001 must acquire the lock on account-1001.lock before reading or replacing account-1001.dat. The data file can be replaced; the lock file must keep the same object and path.

Do not delete, rename, or recreate the sidecar lock file while the store is active. When cleaning directories, clean only data and staging files proven safe to remove; retain the stable lock file.

## 11. Using Sidecar Locks Across the Entire Transaction

The example below locks a record throughout preparing and publishing a temporary file. If new contents depend on existing data, read the record after acquiring the lock and then transform it:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void updateRecord(Path root, String id, String newContent)
        throws IOException {
    Path absoluteRoot = root.toAbsolutePath().normalize();
    Files.createDirectories(absoluteRoot);

    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid record ID");
    }

    Path lockPath = absoluteRoot.resolve("record-" + id + ".lock");
    Path target = absoluteRoot.resolve("record-" + id + ".dat");

    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {

        Path temp = Files.createTempFile(
            absoluteRoot, ".record-" + id + "-", ".tmp"
        );

        try {
            byte[] bytes = newContent.getBytes(StandardCharsets.UTF_8);

            try (FileChannel dataChannel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    dataChannel.write(buffer);
                }
                dataChannel.force(true);
            }

            // Can re-read, parse, and verify temp checksum here.
            Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (IOException | RuntimeException ex) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                ex.addSuppressed(cleanupFailure);
            }
            throw ex;
        }
    }
}
~~~

This example illustrates the sidecar lock lifecycle. In production applications:

- Validate IDs before composing filenames.
- Read current state after acquiring the lock if new contents depend on old data.
- Verify temporary files before publishing.
- Replacement behavior when target exists with ATOMIC_MOVE depends on the provider and must be tested on the deployment filesystem.
- force(true) on the temporary file does not automatically sync directory metadata after rename on every platform.
- If move or cleanup fails, record status and recover by generation/transaction ID rather than blindly retrying.

The crucial point is that FileLock stays held until publication completes or throws an error. Exiting the try block closes FileLock before the lock FileChannel.

## 12. tryLock and Handling Busy Locks

tryLock() does not block indefinitely. If another process holds the lock region, it may return null. If another thread in the same JVM already holds an overlapping lock region, the call may throw **OverlappingFileLockException**.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryUpdate(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        FileLock acquired = channel.tryLock();
        if (acquired == null) {
            return false;
        }

        try (FileLock lock = acquired) {
            performUpdate();
            return true;
        }
    }
}
~~~

Returning false means the lock could not be acquired because the region is currently unavailable per provider results. It is not evidence of data corruption.

The application can:

- Return a transient error to the caller.
- Enqueue the request.
- Retry after a bounded backoff interval.
- Record metrics on wait time and contention rates.

Do not retry continuously in a hot loop. That burns CPU, increases filesystem load, and makes it harder for other processes to acquire the lock.

OverlappingFileLockException should be treated as a sign of improper in-JVM coordination or the same JVM attempting overlapping locks. Do not treat this exception the same as null; it typically requires fixing the internal locking protocol.

## 13. FileLock and Multiple Threads Within the Same JVM

FileLock is held on behalf of the entire JVM, not an individual thread. The JVM maintains information on active locks. When another thread in the same JVM requests an overlapping lock region, the call may throw OverlappingFileLockException instead of waiting like an ordinary thread lock.

This means FileLock does not replace **ReentrantLock**, **synchronized**, or **ReentrantReadWriteLock**. If an application has multiple threads and multiple processes, two layers of coordination are usually required:

1. An in-JVM lock to coordinate threads and avoid overlapping FileLock requests.
2. FileLock on a stable sidecar to coordinate with other processes.

Lock acquisition order must be consistent. For example, all paths acquire the in-JVM lock first, then acquire FileLock. If one path acquires FileLock first and waits for the JVM lock while another does the opposite, deadlock can occur.

With multiple readers in the same JVM, you cannot assume each reader can independently take an overlapping shared FileLock. You need a process-level lock manager that counts readers and holds a single shared OS lock, or more simply, serialize FileLock acquisitions within the JVM. Designs allowing concurrent local readers while guarding against writers in other processes must be carefully implemented and tested.

## 14. Shared Locks and Exclusive Locks

A FileLock can be shared or exclusive:

- Shared locks are typically used for reading.
- Exclusive locks are typically used for writing.
- The OS/provider may not support shared locks and convert the request to an exclusive lock.
- A channel used for a shared lock must have appropriate read permission; an exclusive lock requires appropriate write permission.

Example requesting a whole-file shared lock:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.READ);
     FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {

    readConsistentSnapshot();
}
~~~

If the lock file does not exist yet, opening with READ fails; create the stable lock file during initialization or use a channel with appropriate permissions to create it beforehand. Never open or replace the lock file in a way that changes the underlying file object between uses.

Shared locks do not always achieve true concurrency across processes. Behavior depends on the filesystem, provider, and OS support. If the application requires multiple concurrent readers while excluding writers, test on the exact deployment platform.

Whether lock semantics are advisory or mandatory depends on the OS and filesystem. On advisory systems, non-compliant processes can still write to the file. Do not assume locks enforce access across all programs; every application component must follow the same locking convention.

## 15. Interruption While Waiting on FileLock

FileChannel.lock() can block when the file region is already locked. If the thread is interrupted while waiting, Java may close the channel and throw **FileLockInterruptionException**. The thread's interrupt flag is preserved per the API contract.

This differs from ReentrantLock.lockInterruptibly(): with FileChannel, interrupting a waiting thread can close the channel itself. Therefore, do not use a single shared channel for independent requests if interrupting one request would close a channel needed by other requests.

If waiting operations must be cancelable:

- Each transaction should own its own lock channel or have equivalent ownership management.
- Handle FileLockInterruptionException and channel-close exceptions.
- Do not continue using a closed channel.
- Restore the interrupt flag if a layer catches InterruptedException without propagating it.
- Do not confuse canceling a lock acquisition request with rolling back a write transaction that has already begun.

If a thread is interrupted after acquiring the lock and while performing I/O, interruption does not automatically roll back data. The application must inspect transaction status and complete or recover according to policy.

## 16. Closing the Channel from Another Thread

A channel can be closed by another thread. When that happens, pending I/O operations on the channel may fail; FileLocks bound to the channel are also released upon channel close.

Never use closing a channel as a routine way to "steal" a lock from another thread. If thread A holds the lock and is updating data, thread B closing the channel can strip A of its lock mid-critical section. Other processes can acquire the lock while A continues executing remaining logic if A has not yet detected the error.

A sound design establishes a single clear owner:

- The thread executing the transaction owns the lock channel.
- Only the owning thread or a lifecycle manager is permitted to close the channel.
- Cancellation requests are communicated via flags or coordination mechanisms.
- Transactions check cancellation at safe boundaries.
- Before releasing the lock, commit or recovery status must be determined.

If another thread must close a channel to cancel a blocked operation, treat it as a controlled failure path, not a standard lock release procedure.

## 17. FileLock Is Not a Stale-Lock Marker

Some systems implement locks by creating an empty file or writing a PID into a file and treating file existence as locked state. This differs from FileLock.

| Mechanism | On Process Exit | State After Crash |
|---|---|---|
| OS-managed FileLock | Kernel reclaims locks when process/handles terminate | Lock is no longer held; sidecar file may remain |
| Marker file with PID | File contents remain | May leave stale marker requiring stale detection |
| File creation with CREATE_NEW | File still exists after process death | Subsequent process must decide whether marker is stale |

Never delete a FileLock sidecar merely because it exists. Conversely, with a custom marker-file protocol, delete only after a sufficiently reliable lease, fencing token, or owner-verification mechanism. A PID alone is insufficient because it can be reused and does not confirm whether the process still owns the transaction.

If you are using FileLock, rely on the OS lock acquisition result to determine whether the region is busy—not on the contents or modification time of the sidecar file.

## 18. Locking on Network Filesystems

On network filesystems such as NFS or SMB, FileLock behavior depends on the protocol, client, server, and configuration. Disconnection can leave a client unsure whether lock or commit operations completed on the server.

Consider:

- Are locks propagated and enforced consistently across all clients?
- How does the server recover lock state after a restart?
- How are clients that disconnect while holding a lock handled?
- Do protocol lease durations or reclaim mechanisms affect ownership?
- Do atomic rename and force have the same semantics as on local filesystems?
- Could an operation returning an error have already completed server-side?

Do not assume from local NTFS or ext4 results that identical code behaves the same on every share. If multiple machines write concurrently, test on the actual protocol and include transaction IDs/generations to detect ambiguous outcomes.

## 19. Multiple Locks and Release Ordering

A transaction may need to lock multiple resources—for example, two records and a manifest. If processes acquire locks in different orders, interprocess deadlock can occur.

~~~text
Process A                         Process B
---------                         ---------
Holds lock A                      Holds lock B
Waits for lock B                  Waits for lock A
        \                         /
         \------ DEADLOCK -------/
~~~

Define a global order—for instance:

1. Lock the store or manifest.
2. Lock records in normalized, sorted ID order.
3. Perform updates.
4. Release record locks in reverse order.
5. Release the manifest lock last.

All processes must follow the same order. If both JVM locks and FileLocks are used, the order between the two lock layers must also be consistent.

Use nested try-with-resources or a single resource-management construct so locks are released in reverse order on error. Never ignore IOException from release or close; log primary and suppressed exceptions for diagnosis.

## 20. Failures Inside the Lock Region and Recovery

If an operation inside the lock region throws IOException, try-with-resources releases FileLock and closes the channel upon exiting the block. That protects resource lifecycles, yet the application must still determine data state.

An error workflow should distinguish:

- Failure before starting writes: existing data may still be intact.
- Failure while writing temporary file: main file may remain intact; staging needs cleanup or isolation.
- Failure during force: durability state is unknown; do not confirm commit.
- Failure during move: inspect both main and staging files because outcomes can be ambiguous, especially on remote filesystems.
- Failure during cleanup: temp file may remain; log and handle on startup.
- Abrupt process termination: OS reclaims the lock, yet data may be incomplete.

Do not hold the lock indefinitely simply because cleanup failed. Release the lock once the transaction transitions to a defined error/recovery state. If locking is needed for recovery, the next process acquires the same sidecar lock and runs recovery under the lock.

## 21. Restarting and Handling Leftover Staging Files

After a previous process crashes, a new process can acquire the lock because the OS reclaimed the old lock. Before resuming writes, it must inspect store state.

A recovery sequence might look like:

1. Acquire the corresponding sidecar lock.
2. Read the primary file and verify header, version, length, and checksum.
3. Check the manifest or commit generation if present.
4. Locate staging files matching the application's naming convention.
5. Verify staging files; never auto-publish merely because a timestamp is newer.
6. If the primary file is valid and staging is uncommitted, keep the primary file and quarantine staging.
7. If the primary file is corrupted, locate the latest committed backup or generation.
8. Log the recovery decision and release the lock.

Do not delete all .tmp files in the directory immediately on startup. Another process might be active, or a temp file might belong to a different transaction. Clean up only staging files whose ownership and status the application has confirmed.

## 22. Combining JVM Locks with FileLock

A file store may be accessed by multiple threads per JVM and multiple JVMs on the same machine. Two coordination layers are required:

~~~text
Thread A ----\
Thread B -----+--> In-JVM lock --> Sidecar FileLock --> File transaction
Thread C ----/                             |
                                           v
                              Other JVMs sharing sidecar lock
~~~

In-JVM locks help:

- Coordinate readers/writers across threads.
- Prevent OverlappingFileLockException caused by threads in the same JVM requesting overlapping lock regions.
- Define clear transaction ordering and scope within the process.

FileLock helps:

- Coordinate with other protocol-compliant processes.
- Protect the data region while the process holds the lock.
- Be reclaimed by the OS when the process or channel closes.

All access paths must acquire locks in the same order. An operation that acquires only the JVM lock without FileLock can still conflict with other processes. An operation that acquires only FileLock without local thread coordination can encounter OverlappingFileLockException or fail to achieve intended read/write semantics.

## 23. Testing Lock Lifecycles

Tests must confirm that locks are released on every path and other processes can proceed once the owning channel or process terminates.

| Scenario | How to Test | What to Verify |
|---|---|---|
| Closing FileLock | Acquire lock then close FileLock | Another process can acquire the lock afterward |
| Closing channel | Acquire lock then close channel without explicit release | Locks bound to channel are released |
| Exception in critical section | Throw IOException inside try block | Both FileLock and channel are closed |
| Normal exit | Process A acquires lock then exits | Process B can acquire the lock |
| Killing process | Terminate A abruptly while holding lock | OS reclaims lock; B can proceed after kernel cleans up |
| JVM crash | Trigger controlled crash in test process | Lock is reclaimed and data goes through recovery |
| Interrupt while waiting | Interrupt thread waiting on lock | Handles FileLockInterruptionException and closed channel |
| tryLock busy | A holds lock, B calls tryLock | B receives null and does not enter protected region |
| Same-JVM overlap | Two channels in one JVM request overlapping regions | Handles OverlappingFileLockException |
| Deleting sidecar | Attempt deleting/recreating lock file while locked | Confirms why protocol forbids replacing sidecar |
| Renaming data file | Hold sidecar lock then replace data file | Processes continue coordinating via same sidecar |
| Two processes updating concurrently | Run A and B on same record | No lost updates when both obey protocol |
| Crash between write and commit | Kill after writing staging but before move | Old primary remains valid; staging is detected |
| Network filesystem | Disconnect around lock acquire/release | Error states and retries handled per protocol |

Use two independent Java processes for interprocess testing. Two threads in the same JVM are insufficient to prove FileLock works across processes.

Never run kill, crash, or power-loss tests on production data. Use isolated temporary directories and reproducible test data.

## 24. Principles to Uphold in Source Code

- Open FileChannel and acquire FileLock within the same resource ownership scope.
- Use try-with-resources to close FileLock before closing the channel.
- Closing a channel releases locks held by that channel; never close shared channels arbitrarily.
- Hold locks across the entire coordinated read-modify-write and commit.
- Use a stable sidecar lock file when data files can be replaced via rename.
- Never delete, rename, or recreate the sidecar lock file while the store is active.
- Never confuse lock file existence with operating system lock state.
- Distinguish null from tryLock from OverlappingFileLockException within the same JVM.
- Combine with a JVM lock when multiple threads request FileLock.
- Use a consistent lock acquisition order when a transaction needs multiple resources.
- Handle interrupts and channel closure while waiting for locks.
- Never treat OS lock release after a crash as data rollback.
- Verify the primary file, staging, generation, and checksum after failures.
- Test on the exact target filesystem, especially for NFS/SMB or shared environments.
- Never ignore release, close, or suppressed exceptions.
- Maintain independent backups and drillable recovery procedures.

FileLock has a lifecycle tied to channels and OS-managed resources. Closing FileLock or the channel releases the lock; when a process exits, the OS also reclaims its locks. The sidecar file can remain on disk so subsequent processes share a common locking point. Proper design keeps the sidecar stable, manages resources via try-with-resources, and combines locking with safe writes and recovery procedures, because lock release alone never makes partial data valid.