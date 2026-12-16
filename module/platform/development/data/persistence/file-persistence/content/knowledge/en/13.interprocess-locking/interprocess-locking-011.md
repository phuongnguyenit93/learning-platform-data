# Verifying Locking Behavior on Windows, Linux, and Remote Filesystems

Interprocess locking helps multiple programs coordinate when accessing a file-based data store concurrently. Java provides FileChannel and FileLock to lock an entire file or a byte region. However, actual behavior depends on the operating system, filesystem, network protocol, mount configuration, and how other programs access the file.

A successful FileChannel.lock() call does not by itself prove that all other processes are blocked from writing data. On some systems, locks are **advisory**: only programs that actively adhere to the same protocol are coordinated. On other systems, locks may be enforced by the operating system for certain I/O operations. NFS and SMB also involve server-managed lock state, client-side caching, and recovery behavior after disconnects.

This lesson belongs to the DATA_PERSISTENCE_FILE_PERSISTENCE module: designing durable file storage in Java via Path, Files, record formats, and directory organization. Interprocess locking must work alongside atomic writes, integrity checks, recovery, backups, and testing. The goal is to determine precisely what is guaranteed on the deployment environment rather than inferring it merely from the API returning a FileLock.

After this lesson, learners can:

- Describe the contract of FileLock, exclusive locks, shared locks, and byte-range locks.
- Distinguish in-JVM locks from interprocess locks.
- Explain common differences among Windows, Linux, NFS, and SMB.
- Design a stable lock file so all writers use the same file object.
- Handle OverlappingFileLockException, timeouts, interruption, and I/O errors.
- Build multi-JVM tests to verify actual locking behavior.
- Evaluate limitations of locking on remote filesystems and select appropriate coordination mechanisms.

## 1. Why Verify on the Real Environment?

An application may run fine on a Windows development machine yet fail when deployed to Linux or a shared directory over NFS/SMB. Differences can directly affect correctness:

- A process that does not obey locks can still read or write a locked region on an advisory filesystem.
- Two threads in the same JVM can receive OverlappingFileLockException instead of waiting for each other.
- A lock file deleted and recreated can become two distinct file objects, causing two writers to lock two separate objects.
- A dropped network connection can cause client lock state to diverge from server-held state.
- A shared lock may be converted to an exclusive lock if the platform does not support shared locks.
- A rename or delete operation may be blocked on Windows yet succeed on Linux while the file is open.

Therefore, lock verification must answer two separate questions:

1. **What do the API and provider actually do?** For example, does tryLock() return null, throw an exception, or acquire the lock?
2. **Do processes accessing the data follow the protocol?** For example, do other writers use the same lock file, the same byte region, and the same operation ordering?

Checking only the first question is insufficient. An application can acquire a lock successfully while another tool still modifies the file directly without requesting a lock.

## 2. The FileLock Contract in Java

FileLock represents a lock on a region of a file managed by FileChannel. The lock region is specified by a starting position and a length:

    FileLock lock = channel.lock(position, size, shared);

The lock region is the byte interval starting at position with length size. Processes wanting to coordinate must lock intersecting regions under the same convention.

Commonly used methods:

| API | Behavior |
| --- | --- |
| channel.lock() | Waits to acquire an exclusive lock on the entire default region |
| channel.lock(position, size, shared) | Waits to acquire a lock on the specified region |
| channel.tryLock() | Attempts immediate acquisition; does not wait on conflict |
| channel.tryLock(position, size, shared) | Attempts non-blocking lock on the specified region |
| lock.isValid() | Checks whether the lock object is still valid per API state |
| lock.isShared() | Reports whether the actual lock is shared or exclusive |
| lock.release() | Releases the lock |

tryLock() typically returns null if another program holds a conflicting lock. If the lock region overlaps a lock already held within the same JVM, the call may throw OverlappingFileLockException. These two cases are distinct and must be handled separately.

Not all providers support file locking. If a filesystem does not support it, the call may throw UnsupportedOperationException or IOException depending on the API and provider. Shared locks require a channel with read permission; exclusive locks require write permission. Treat channel-open and lock-acquisition failures as part of the storage contract rather than treating lock file creation as proof that the provider supports locking.

isValid() indicates whether the FileLock object remains valid according to state observed by the JVM/provider. On remote filesystems, this value is not a fencing token and does not prove the server is rejecting all stale writers after a disconnect. If protection against stale clients continuing to write is required, an epoch/fencing check must be enforced at the write target.

### 2.1. Exclusive Locks and Shared Locks

An exclusive lock is for operations requiring write access. A shared lock is typically used when multiple readers access data concurrently:

    try (FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {
        if (!lock.isShared()) {
            // Provider converted the shared request to exclusive.
        }
        readSnapshot();
    }

If the OS or filesystem does not support shared locks, the request may be converted to an exclusive lock. Therefore, check isShared() if the application depends on multiple readers holding shared locks simultaneously.

A shared lock prevents other writers from acquiring an exclusive lock on the same region under the same protocol. However, it does not guarantee every external program is blocked from reading or writing on every filesystem.

### 2.2. Byte-Range Locking

Two disjoint locks can coexist:

    FileLock first = channel.lock(0, 128, false);
    FileLock second = anotherChannel.lock(128, 128, false);

This example shows two adjacent but non-overlapping byte regions. If both writers genuinely update independent records at agreed offsets, range locking can increase concurrency. If data has variable lengths or requires whole-file structural changes, range locking is more error-prone; whole-file locking is usually simpler and safer.

### 2.3. FileLock Does Not Replace In-JVM Locks

File locks are held on behalf of the JVM, not as a thread synchronization mechanism within a Java object. Two threads in the same JVM requesting overlapping lock regions may receive OverlappingFileLockException instead of one thread automatically waiting for the other.

Use ReentrantLock, synchronized, or an in-JVM synchronization mechanism to coordinate threads; then use FileLock to coordinate processes. Every code path must follow the same lock acquisition order.

## 3. Lock Files Must Bind to a Stable Object

Never use a frequently replaced data file as the lock file. When an application writes a temporary file and renames it over the target data file, the file object at the path can change. One process may remain holding a lock on the old object, while another process opens the new path and locks a new object.

Dedicate a stable lock file:

    data-store/
      LOCK
      CURRENT
      records/
        customer-001.json
        customer-002.json

LOCK can be empty; its existence does not mean a lock is currently held. Lock state is managed by the OS and provider via channels/handles.

### 3.1. Do Not Delete or Replace the Lock File While in Use

On Linux, one process can delete a filename in a directory while another process still has that file object open. A third process can then create a new file with the same name. Then:

- Process A locks the old inode.
- The LOCK path is deleted.
- Process B creates and opens a new LOCK.
- Process B locks the new inode.

Two processes can both believe they acquired an exclusive lock, because they locked two different objects.

On Windows, handle sharing rules generally make deleting or renaming an open file harder, but do not design around that difference. The portable rule is to create the lock file once, keep it intact, and never delete it during the data store's lifecycle.

### 3.2. All Processes Must Use the Same Path and Same Protocol

Writers must agree on:

- The same root directory and same lock file.
- The same byte region, such as from byte 0 across the chosen bound.
- The same exclusive or shared lock mode per purpose.
- The same lock acquisition order and timeout policy.
- No code paths writing data while bypassing the lock.

If a process uses a different path via a symbolic link, mount alias, or different share, verify whether they actually point to the same file object and same lock domain. Never assume two path strings with the same business meaning resolve to the same filesystem-level object.

## 4. Windows with Local Filesystems

On Windows, file region locks are normally enforced by the OS via byte-range locking mechanisms. For standard file I/O APIs that honor OS locks, read/write operations overlapping a locked region are typically blocked or fail. This behavior is commonly described as mandatory locking.

However, Java's contract still leaves part of the behavior dependent on the OS and provider. Never assume every access path is controlled identically, especially when memory mapping, handles opened with different sharing modes, native programs, or system tools are involved.

### 4.1. What to Check on Windows

- Two independent JVMs open the same lock file and lock the same byte region.
- Whether the second JVM's tryLock() returns null while the first JVM holds the lock.
- Whether the second JVM's lock() waits until release or receives an I/O error.
- What results readers/writers accessing the locked byte region observe via the APIs used by the application.
- Whether shared locks stay shared or are converted to exclusive.
- Whether deleting or renaming the lock file while a channel is open is rejected.
- Whether locks are released after the holder process exits normally and after abrupt termination.

### 4.2. Notes on Renames and Open Handles

Windows commonly enforces sharing rules when opening files. An open handle can prevent another handle from deleting or renaming the file, depending on sharing flags and the APIs used to open it. Consequently, replacing a data file currently opened by a reader can behave differently from Linux.

Never treat rename results on one Windows version as a guarantee for every filesystem or provider. Test on the exact Windows version, JDK, and filesystem to be deployed.

## 5. Linux with Local Filesystems

On Linux, record locks are commonly advisory: the kernel tracks locked regions, yet a program that does not request a lock can still read or write data if it does not check and obey the locking protocol.

This means FileLock works when all writers are cooperating components of the application. It is not a defensive barrier against an arbitrary program modifying data files directly.

### 5.1. Do Not Equate flock and fcntl

Linux has multiple file-locking families, including flock and fcntl record locks. On local filesystems, they often have separate rules and lock domains; never assume a Java lock automatically conflicts with a lock created by the shell `flock` command, a native library, or a program using a different API family.

If the system needs Java to coordinate with a native process, explicitly choose one common lock protocol and test both sides. Testing with only two JVMs does not prove interoperability with tools using a different locking API.

### 5.2. Closing File Descriptors and Lock Lifecycles

Some traditional POSIX record locks are tied to the process and have release rules linked to closing file descriptors. Newer mechanisms such as open-file-description locks have different rules. This detail matters especially when mixing Java with native code or multiple libraries opening the same file.

Never deduce lock lifecycle from a shell example using flock or fcntl. Identify which lock mechanism the JDK/provider uses on the deployment release and test the impact of opening/closing multiple channels on the same file.

### 5.3. Advisory Locks Do Not Block Uncooperative Writers

A useful test is:

1. Process A acquires an exclusive lock on LOCK.
2. Process B does not request a lock and writes directly to the data file.
3. Observe whether B's write is blocked.

On advisory filesystems, B can typically still write data if it does not follow the same protocol. This is not a FileLock bug; it is a limitation of the locking model. The application must control all writers and enforce appropriate directory/file permissions.

## 6. NFS: Network Locking and State Recovery

NFS is not simply a high-latency local disk. Client and server coordinate over a network protocol; locking behavior depends on NFS version, operating system, mount options, and lock management services.

NFSv3 typically coordinates locks via Network Lock Manager (NLM) and related components. NFSv4 integrates state and lock management into the protocol. Implementation and failure recovery vary across versions and operating systems.

### 6.1. Scenarios to Test

- Two clients on two different machines lock one file on the same export.
- One client loses network connectivity while holding a lock.
- The NFS server restarts while a client holds a lock.
- The client reconnects and attempts to resume operations after server recovery.
- A client hangs longer than the protocol's lease or recovery window.
- A client mounts the same export with different options or a different path.
- Another process writes data without following the lock protocol.

Never assume a server reboot immediately releases or restores all locks identically. Some protocols have grace/reclaim periods; clients may need to recover lock state. Applications should handle I/O errors and invalidated locks via recovery rather than continuing writes as if the lock certainly holds.

### 6.2. Caching and Data Visibility

NFS may cache metadata or contents on the client depending on version, configuration, and operations. Locking does not automatically make all reads/writes consistent. Check separately:

- When other clients see contents after a writer closes/forces the file.
- How metadata caching affects file recognition or file size.
- Whether rename operations become visible to concurrent clients as expected.
- How locks and contents recover after reconnect.

### 6.3. Do Not Treat FileLock as Distributed Consensus

A lock over NFS does not automatically supply a fencing token or prove an old client can no longer write after disconnecting. If the application requires strong guarantees during partitions or stale clients, it needs a coordination mechanism with epoch/fencing checked at the write target, or a centralized coordination/transaction service.

## 7. SMB and Windows File Sharing

SMB allows clients to access files on a server and coordinate locks over the protocol. Actual behavior depends on SMB version, server, client, share configuration, server-side filesystem, and how applications open files.

SMB also uses oplocks or leases to optimize caching and coordinate access. When a connection drops, the server restarts, or a client reconnects, lease/lock state may need recovery or be revoked. Such events can cause I/O operations to fail even though the client previously acquired the lock.

### 7.1. Testing SMB

- Two Windows machines access the same share and lock the same region.
- One Linux client and one Windows client concurrently access an SMB share.
- Test shared and exclusive locks.
- Disconnect the holder's network and reconnect.
- Restart the SMB server or file server service in a test environment.
- Change share settings or protocol version and repeat tests.
- Check rename/delete behavior while clients hold open files.

Never assume Java locks on an SMB share interoperate correctly with every program using native APIs or another lock mechanism. If non-Java clients exist, run interoperability tests with those exact applications.

## 8. Comparison of Typical Behaviors

The table below serves as a testing guide, not a uniform guarantee across all OS or filesystem versions:

| Environment | Typical Locking Behavior | Risks to Verify |
| --- | --- | --- |
| Windows, local NTFS | Byte-range locks are usually enforced by the OS for standard file I/O | Sharing mode, rename/delete with open handles, shared locks, alternate access APIs |
| Linux, local ext4/XFS | Record locks are typically advisory | Writers bypassing locks, flock/fcntl differences, descriptor lifecycles |
| NFS | Locks coordinated via client/server and depend on protocol/mount | Network drops, server restarts, reclaim/grace, caching and stale state |
| SMB | Server manages locks and lease/oplock state | Reconnect, server restarts, mixed-OS clients, caching and renames |
| Cloud-synced folders | Not necessarily a filesystem with full interprocess locking | Async sync, conflict copies, files overwritten from another client |

Never use this table to infer what a specific filesystem supports. Record the exact OS, JDK, provider, filesystem, protocol, and mount configuration in test reports.

## 9. Pattern Using FileLock with In-JVM Locks

The example below shows two lock layers: ReentrantLock coordinates threads within one JVM; FileLock coordinates other JVMs sharing the lock file.

Main imports for the two Java examples in this section:

    import java.io.IOException;
    import java.nio.channels.FileChannel;
    import java.nio.channels.FileLock;
    import java.nio.channels.OverlappingFileLockException;
    import java.nio.file.Path;
    import java.nio.file.StandardOpenOption;
    import java.time.Duration;
    import java.util.concurrent.TimeUnit;
    import java.util.concurrent.locks.LockSupport;
    import java.util.concurrent.locks.ReentrantLock;

    private final ReentrantLock localLock = new ReentrantLock();

    void updateStore(Path lockPath) throws IOException, InterruptedException {
        localLock.lockInterruptibly();
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock fileLock =
                channel.lock(0L, Long.MAX_VALUE, false)) {

            if (!fileLock.isValid()) {
                throw new IOException("File lock is no longer valid");
            }

            updateFiles();
        } finally {
            localLock.unlock();
        }
    }

In this example, localLock is simply an illustrative lock. Applications with multiple stores or multiple lock files must manage JVM locks at the proper resource scope, avoiding a single global lock that causes unnecessary contention.

Opening the channel with CREATE, READ, and WRITE creates the lock file if absent and satisfies access requirements when requesting an exclusive lock. Do not delete the lock file in finally; only release FileLock and close the channel.

If lock() is interrupted while waiting, NIO may close the channel and throw FileLockInterruptionException. try-with-resources closes opened resources; callers must propagate or handle the interrupt signal per convention. Never catch and ignore this error.

## 10. Timeouts When Waiting for FileLock

FileChannel.lock() has no timeout parameter. tryLock() does not wait and returns null if another program holds a conflicting lock. To bound wait time, an application can retry tryLock() with short backoff and a deadline using System.nanoTime().

    static FileLock acquireWithTimeout(
            FileChannel channel,
            Duration timeout)
            throws IOException, InterruptedException {

        long budget = timeout.toNanos();
        long started = System.nanoTime();

        while (true) {
            if (Thread.interrupted()) {
                throw new InterruptedException("Canceled while waiting for file lock");
            }

            try {
                FileLock lock = channel.tryLock(
                    0L,
                    Long.MAX_VALUE,
                    false
                );
                if (lock != null) {
                    return lock;
                }
            } catch (OverlappingFileLockException e) {
                throw new IOException(
                    "Current JVM already holds an overlapping lock region",
                    e
                );
            }

            long remaining = budget - (System.nanoTime() - started);
            if (remaining <= 0) {
                return null;
            }

            LockSupport.parkNanos(
                Math.min(remaining, TimeUnit.MILLISECONDS.toNanos(25))
            );
        }
    }

This function is a simple polling pattern. It must be called after acquiring the in-JVM lock to avoid OverlappingFileLockException caused by another thread in the same process holding that region. Callers must handle null as a timeout and never call release() when no lock was acquired.

Polling does not guarantee fairness across processes; another writer can repeatedly acquire the lock first. On network filesystems, a single tryLock() or related I/O call can still be delayed by the provider. The loop timeout does not necessarily bound the duration of a blocked system call.

## 11. Whole-File Locking or Byte-Range Locking?

Locking the entire lock file usually fits small data stores or operations updating multiple files:

    FileLock lock = channel.lock(0L, Long.MAX_VALUE, false);

Advantages:

- Simple protocol, low risk of two writers locking mismatched regions.
- Easy to test with multi-process tools.
- Fits read-modify-write workflows, manifests, or generation replacements.

The drawback is that all writers must wait for one another even when updating independent records.

Byte-range locking fits when the format uses fixed records and well-defined offsets. For instance, if each record is 128 bytes, record n can use:

    long position = Math.multiplyExact(n, 128L);
    FileLock lock = channel.lock(position, 128L, false);

Use Math.multiplyExact or overflow checks when computing offsets. If records have variable length, are compacted, or move, offset-based byte-range locks may stop protecting the right record.

All processes must compute the exact same offset and size. If one process locks the whole file while another locks a small range, the outcome depends on region intersection and provider semantics; choose a unified protocol.

## 12. Do Not Use a PID File Instead of an OS Lock

A common practice is writing a PID into a LOCK file and treating the file's existence as holding a lock. This approach is not safe enough:

- A process can die before deleting the file.
- PIDs can be reused by the operating system.
- Two processes can both check that the file does not exist and both create it.
- Other machines cannot tell which host a PID belongs to without recording the host.
- Clock skew and network caching can make stale-marker checks unreliable.

Owner information may be written for diagnostics, but coordination must rely on actual locks or a distributed protocol with explicit leases/epochs. Never delete a lock file simply because the PID recorded inside is no longer running.

## 13. Crashes, Channel Close, and Lock Validity

On local filesystems, OS-managed locks are typically released when a process exits or the associated channel closes. In Java, closing a channel releases locks held by that channel; calling release() also releases the specific lock.

This does not mean all errors can be ignored:

- If a channel closes unexpectedly, FileLock.isValid() may return false.
- An I/O operation may throw ClosedChannelException or a related exception.
- On network filesystems, client/server may need time to recover lock state after a disconnect.
- If a process dies mid-write, lock release does not automatically recover a partially written file.

Locking only coordinates access; it does not replace journals, temporary file writes, checksums, or backups. After a crash, the application must inspect data state and recover according to the designed protocol.

## 14. Integrating Locks with Atomic Writes

A safe record-update sequence can follow this order:

1. Acquire the JVM lock for the resource.
2. Open the stable lock file and acquire FileLock.
3. Re-read current version/hash under the lock.
4. Write new data to a temporary file.
5. Force and verify the temporary file.
6. Create a backup or journal entry if required by policy.
7. Publish via a tested atomic replacement mechanism.
8. Verify the target and record commit.
9. Release FileLock, close the channel, and release the JVM lock.

Never release the interprocess lock before commit status is clear. If a writer releases the lock while the journal remains in an undetermined state, another process can begin a new transaction on data requiring recovery.

### 14.1. Do Not Replace the Lock File While Publishing Data

The lock file should be separate from the data file. Using the data file itself as the lock file and replacing it via rename can leave another process locking a different file object after publish. Lock a stable file and replace the data file separately.

### 14.2. Do Not Hold Locks During Long Remote Backups

If copying a snapshot to a remote backup target is needed, consider creating an immutable generation under the lock, publishing the generation, and then transferring the immutable snapshot outside the lock. Subsequent readers/writers can work on newer generations while the backup still reads the exact old snapshot.

Without immutable snapshots, releasing the lock before backup completes can produce a backup mixing multiple states. Base the decision on data semantics and RPO/RTO requirements.

## 15. Testing with Multiple Independent Processes

Testing with two threads in the same JVM does not prove interprocess locking works. At least two independent JVMs opening the same lock file must be run.

A simple probe program can have two modes:

    public final class LockProbe {
        public static void main(String[] args) throws Exception {
            Path lockPath = Path.of(args[0]);
            String mode = args[1];

            try (FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE)) {

                if ("hold".equals(mode)) {
                    try (FileLock lock =
                            channel.lock(0L, Long.MAX_VALUE, false)) {
                        System.out.println("LOCKED");
                        System.out.flush();
                        Thread.sleep(Long.parseLong(args[2]));
                    }
                } else if ("try".equals(mode)) {
                    try (FileLock lock =
                            channel.tryLock(0L, Long.MAX_VALUE, false)) {
                        System.out.println(
                            lock == null ? "BUSY" : "ACQUIRED"
                        );
                    }
                }
            }
        }
    }

Test procedure:

1. Create a dedicated test directory and a single lock file.
2. Launch Process A in hold mode; wait for stdout to report LOCKED.
3. Launch Process B in try mode; verify the expected output is BUSY.
4. Wait for Process A to exit and verify Process B can acquire the lock.
5. Repeat with Process A terminated abruptly.
6. Run additional shared/shared and shared/exclusive tests if the application uses shared locks.

Use markers or pipes to synchronize start timing. Avoid relying solely on Thread.sleep() in the test driver to guess that process A acquired the lock; sleep can make tests flaky on slow machines.

## 16. Platform Test Matrix

Run the same test suite across target environments:

| Test Group | Windows local | Linux local | NFS | SMB |
| --- | --- | --- | --- | --- |
| Two JVMs locking same region | Yes | Yes | Yes, across two clients | Yes, across two clients |
| Exclusive vs. exclusive | Yes | Yes | Yes | Yes |
| Shared vs. shared | Yes | Yes | Yes | Yes |
| Shared vs. exclusive | Yes | Yes | Yes | Yes |
| Overlapping / disjoint byte regions | Yes | Yes | Yes | Yes |
| Kill lock-holding process | Yes | Yes | Yes | Yes |
| Network loss or server restart | Not applicable locally | Not applicable locally | Yes | Yes |
| Delete/rename open lock file | Yes | Yes | Yes | Yes |
| Writer not requesting lock | Yes | Yes | Yes | Yes |
| Mixed-OS clients | Depends on share | Depends on share | Possible | Recommended |

For each test, record:

- Operating system and version.
- JDK vendor, Java version, and provider.
- Filesystem or protocol type (NTFS, ext4, XFS, NFSv3/v4, SMB2/3...).
- Relevant mount options and share configurations.
- Actual path of the lock file.
- Lock mode, offset, and byte-range size.
- API results, exceptions, wait durations, and isValid() state.
- Read/write behavior of lock-compliant and non-compliant processes.
- Data state after process death or connection recovery.

Never lump results from multiple OS versions into a single generic label like "Linux pass." Record exact environment details so the same test suite can be re-run after upgrading the JDK, kernel, server, or mount options.

## 17. Observing Environment Configuration

Alongside test outcomes, save platform details to explain differences:

On all platforms, record:

- System.getProperty("os.name")
- System.getProperty("os.version")
- System.getProperty("java.version")
- FileStore.name(), FileStore.type(), and supported attributes if exposed by the provider.

On Linux, also record the mount source, filesystem type, and mount options for the test path. Tools like findmnt or mount help determine actual settings; never infer the filesystem solely from directory names.

On Windows, record the volume/filesystem, whether the path is local or a UNC share, SMB version, and relevant share/server settings. A mapped drive letter can point to an SMB share; never classify it as local merely because it has a drive letter.

For NFS/SMB, record server-side details as well if possible. Client-side tests alone do not fully describe a remote system's configuration.

## 18. Interpreting Results

Several outcomes must be interpreted accurately:

| Result | Interpretation |
| --- | --- |
| tryLock() returns null | Conflicting lock held by another program per provider mechanics |
| tryLock() throws OverlappingFileLockException | Current JVM already holds an overlapping lock region |
| lock() blocks and resumes after holder releases | Both processes are coordinating through the same lock domain |
| Writer not requesting lock still writes | Behavior matches advisory locking or an unenforced access path |
| Shared lock returns isShared() == false | Shared request was converted to exclusive |
| Lock becomes invalid or I/O fails after reconnect | Recovery required; do not keep relying on old lock state |
| Deleting lock file lets another process acquire a new lock | Lock file protocol is unstable; keep the original file object intact |

A passing test only proves behavior under the exact configuration and access paths tested. It does not prove every program, every mount, or every server version obeys the same semantics.

## 19. Limitations FileLock Does Not Solve

FileLock does not provide:

- An atomic transaction spanning multiple files.
- Data rollback when a process dies mid-write.
- Fencing tokens to stop stale clients from writing after losing lock ownership.
- Cache consistency across all network filesystems.
- Automatic coordination with programs not using the same lock type.
- In-JVM locking in place of ReentrantLock or synchronized.
- General timeouts for all I/O operations.

If the application runs across multiple machines and requires a single writer even during network partitions, evaluate a coordination service or a transactional data store. If still using a filesystem, design fencing/epochs checked at write time, immutable generations, and proper recovery workflows.

## 20. Key Principles to Remember

- FileLock locks a byte region of a file object; all processes must use the same lock file and protocol.
- Use in-JVM locks to coordinate threads; use FileLock to coordinate processes.
- OverlappingFileLockException is an in-JVM conflict, distinct from null returned by tryLock() when another program holds the lock.
- Shared locks can be converted to exclusive; check isShared() if reader concurrency is required.
- Keep the lock file stable; never delete, rename, or replace it while in use.
- On Linux, record locks are usually advisory; uncooperative writers can bypass locks.
- On Windows, region locks are typically enforced by the OS for standard file I/O, yet actual APIs and providers must still be tested.
- NFS and SMB depend on protocol, server, mount, caching, leases, and disconnect recovery.
- Never assume flock, fcntl, Java locks, and native application locks always interoperate.
- Process exit usually releases local locks, yet never auto-recovers partially written data.
- Combine locking with temp files, atomic publishing, journals, checksums, and backups.
- Run multi-JVM tests on the actual deployment filesystem; record full environment configurations.
- When strong distributed guarantees are required, evaluate fencing tokens or a dedicated coordination service.

Verifying locking behavior on the actual platform ensures the application understands the limits of its coordination mechanism. When the locking protocol is applied consistently, the lock file stays stable, and process-loss/network-loss scenarios are tested, file storage systems can handle concurrency more safely and recover predictably when the environment behaves unexpectedly.