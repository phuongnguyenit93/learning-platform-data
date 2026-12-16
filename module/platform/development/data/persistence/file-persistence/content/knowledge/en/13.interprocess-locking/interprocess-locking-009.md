# Lock File Design and Limitations of Existence-Based Locks

A simple way to coordinate multiple processes is to create a lock file before accessing data. The first process that succeeds in creating the file is treated as the owner; other processes seeing the file already exists refrain from proceeding. Java NIO provides `Files.createFile` and the `CREATE_NEW` option to perform check-and-create atomically per the provider's contract.

However, **the existence of a file only indicates a lock marker on the filesystem**. It does not prove the owning process is still alive, that the lock has not expired, or that data was committed. If a process dies without deleting the file, the lock remains forever. If another process arbitrarily deletes the old lock while the owner is still running, two processes can both believe they own the resource.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable storage using Java `Path`, `Files`, record formats, directory organization, atomic writes, interprocess locking, integrity checks, and crash recovery. The examples use Java 11 or later. The content distinguishes existence-based locking from OS-level locking via `FileLock`, while presenting how to use metadata, leases, and fencing tokens to manage lock file limitations.

## Objectives

After this lesson, you can:

- Use `Files.createFile` or `CREATE_NEW` to claim creation of a lock marker.
- Understand why a separate two-step check-then-create causes a race condition.
- Design stable lock filenames and owner-identifying metadata.
- Distinguish lock markers, owner metadata, leases, and actual locks.
- Identify stale locks after a process crash and avoid deleting active locks.
- Understand the limitations of PIDs, timestamps, heartbeats, and leases on shared filesystems.
- Use `FileLock` on a stable lock file to automatically release locks when the channel/process terminates.
- Combine markers with `FileLock`, fencing tokens, and recovery in a clear protocol.
- Test multi-process behavior, crashes, retries, and abandoned lock scenarios.

## 1. How Do Existence-Based Lock Files Work?

Suppose an application needs exclusive access to update the data store `data/store.bin`. A simple convention uses `locks/store.lock` as a marker indicating the resource is busy:

```text
locks/
  store.lock       <- exists: an owner currently holds the lock

data/
  store.bin        <- protected data
```

Basic workflow:

1. Create `store.lock` using a creation operation that succeeds only if the name does not yet exist.
2. If creation succeeds, the process becomes the owner under the protocol.
3. If `FileAlreadyExistsException` is thrown, another process holds the lock marker; the caller waits, retries, or reports busy.
4. The owner performs the protected operation.
5. The owner deletes the lock file upon completion.

Crucially, step 1 must be an atomic operation. Do not use `Files.exists(path)` followed by `Files.createFile(path)`, because two processes can both see that the file does not exist before either creates it.

## 2. Creating a Lock File Atomically

`Files.createFile(path)` creates a new file and fails if the path already exists. Under the NIO.2 contract, checking the name and creating the file are performed atomically against filesystem operations that could affect that file. The process that wins the first creation wins ownership.

```java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;

boolean tryCreateLock(Path lockPath) throws IOException {
    try {
        Files.createFile(lockPath);
        return true;
    } catch (FileAlreadyExistsException busy) {
        return false;
    }
}
```

Create the parent directory before calling the method:

```java
Path lockPath = dataRoot.resolve("locks/store.lock");
Files.createDirectories(lockPath.getParent());

if (!tryCreateLock(lockPath)) {
    throw new IllegalStateException("Store is currently locked");
}
```

This snippet illustrates only claiming the lock marker. It does not yet write metadata, execute business operations, or release the lock file. In real applications, every process must use the exact same path and the same protocol.

### Why Not Use `exists()` Then `createFile()`?

The following pattern is unsafe:

```java
if (!Files.exists(lockPath)) {
    Files.createFile(lockPath);
}
```

Two processes can both call `exists()` and both receive `false`. One process then creates the file, and the other receives an error. The final failure can be caught, yet the prior check did nothing to decide ownership. Use `createFile()` directly and catch `FileAlreadyExistsException` so check-and-create happens in a single step.

Similarly, `Files.newByteChannel(path, CREATE_NEW, WRITE)` can be used to create and open the file atomically in one operation. `CREATE_NEW` requires failing if the file already exists.

## 3. Choosing Lock File Names and Locations

The lock file needs a stable name identifying the same resource across all processes. Never generate a random name per call, or processes will lock different names and fail to coordinate.

Examples:

```text
locks/
  store.lock
  tenant-7f3a.lock
  customer-550e8400-e29b-41d4-a716-446655440000.lock
```

Naming rules should have these properties:

- Derived from a stable logical ID such as a UUID or internal ID.
- Never built from display names, emails, or arbitrary request-supplied strings.
- Consistent casing and encoding conventions.
- Stored in a directory with restricted write permissions.
- Never moved or replaced while processes are coordinating.
- Distinct from data filenames or temporary filenames.

If an ID can contain special characters, encode or hash it using a stable algorithm to produce the name. Never use `Object.hashCode()` as a persistent lock name because it is not a durable storage identity contract.

For a data store with multiple related files, one store-level lock file is usually simpler than locking individual data files. This is especially helpful when writers replace data files via atomic move: the separate lock file remains a stable object throughout the replacement.

## 4. Writing Owner-Identifying Metadata

An empty lock file indicates only that the lock name was created. To aid operations, a process can write metadata into the file after winning creation:

```text
protocolVersion=1
ownerToken=7a0b3c1e-...
pid=18420
processStartedAt=2026-12-09T03:00:00Z
hostId=node-a
acquiredAt=2026-12-09T03:12:45Z
resource=store
```

Metadata is helpful to:

- Identify which process created the marker.
- Correlate application logs with an existing lock.
- Detect old lock files that may warrant investigation.
- Help operational tools display lock age and resource.

Metadata is **not conclusive proof that the owner still holds the lock**. PIDs can be reused, hostnames can change, machines may have rebooted, clocks can drift, and the file may have been only partially written before a crash.

Example writing metadata after creating the marker:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.UUID;

String writeOwnerMetadata(Path lockPath, String resourceId)
        throws IOException {
    String token = UUID.randomUUID().toString();
    String metadata = "protocolVersion=1\n"
            + "ownerToken=" + token + "\n"
            + "pid=" + ProcessHandle.current().pid() + "\n"
            + "acquiredAt=" + Instant.now() + "\n"
            + "resource=" + resourceId + "\n";

    Files.writeString(lockPath, metadata, StandardCharsets.UTF_8,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING);
    return token;
}
```

This method is called only by the process that successfully created the lock file. In the window between `createFile` succeeding and metadata finishing writing, other processes can observe an empty file or incomplete metadata. Contenders must treat the file's existence as busy; never treat missing metadata as automatic permission to steal the lock.

Never place secrets, access tokens, or sensitive data into metadata. Lock files can be readable by users or processes with directory read access.

## 5. Executing and Releasing an Existence-Based Lock

The example below illustrates the basic lifecycle: create the marker, write metadata, run the operation, and delete the marker in `finally`.

```java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;

boolean runWithExistenceLock(Path lockPath, String resourceId)
        throws IOException {
    Files.createDirectories(lockPath.toAbsolutePath().getParent());

    try {
        Files.createFile(lockPath);
    } catch (FileAlreadyExistsException busy) {
        return false;
    }

    Throwable primary = null;
    try {
        String token = UUID.randomUUID().toString();
        String metadata = "ownerToken=" + token + "\n"
                + "pid=" + ProcessHandle.current().pid() + "\n"
                + "acquiredAt=" + Instant.now() + "\n"
                + "resource=" + resourceId + "\n";
        Files.writeString(lockPath, metadata, StandardCharsets.UTF_8,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING);

        performProtectedOperation();
        return true;
    } catch (IOException | RuntimeException | Error failure) {
        primary = failure;
        throw failure;
    } finally {
        try {
            Files.delete(lockPath);
        } catch (IOException | RuntimeException cleanupFailure) {
            if (primary != null) {
                primary.addSuppressed(cleanupFailure);
            } else {
                throw cleanupFailure;
            }
        }
    }
}
```

`performProtectedOperation()` represents the application's read-modify-write operation. The example assumes all processes follow the rules: only the owner deletes the marker, and no process arbitrarily reclaims the marker without proving the prior owner has stopped.

If the business operation succeeds yet deleting the lock file fails, the method throws the cleanup error even though data may have been updated. Callers must not blindly retry; use an operation ID or inspect commit state to determine whether the operation completed. If the business operation already failed and cleanup also fails, the cleanup exception is attached via `getSuppressed()` so the primary error is not masked.

### Limitations of This Example

This is purely an existence-based lock. If the process is killed or the machine loses power before `finally` runs, the lock file remains. The example has no automatic stale-lock detection and should not add automatic deletion based solely on PID or file age.

Moreover, if an external actor deletes the marker while the owner is still running, a second process can create a new marker. Both will believe they own the resource. Write permissions on the lock directory must be restricted, and all cleanup tools must follow the protocol.

## 6. File Existence Does Not Equal an Active Lock

Existence-based locks have states that `Files.exists()` alone cannot distinguish:

| Actual State | Lock File | Prior Owner Still Running? | Meaning |
|---|---|---|---|
| Lock held normally | Present | Yes | Other processes must wait. |
| Process crashed before cleanup | Present | No | Stale lock; does not vanish automatically. |
| Machine lost power | May be present or absent | No | Post-reboot state depends on directory entry durability. |
| Partially written metadata | Present | Maybe | Insufficient information to determine ownership. |
| Marker deleted by mistake | Absent | Maybe | Another process can claim the lock while the old owner still works. |
| Marker replaced | Present | Maybe | Old and new owners may both run if protocol fails to prevent replacement. |

Existence is only a single status bit. It lacks automatic release on process death, stores no tie to process lifecycle, and cannot stop an old process from continuing to write after being deemed stale.

## 7. Stale Locks and Why Not to Delete by File Age

A common practice is deleting the lock file if `lastModifiedTime` is older than a threshold. This can mistakenly delete a valid lock:

- The owner is performing a very long I/O operation.
- The process was paused by a debugger, stop-the-world GC, or host overload.
- Heartbeat updates failed due to temporary filesystem disconnection.
- Clocks across machines are skewed.
- Filesystem timestamps have low resolution or delayed updates.
- A valid operation does not rewrite the lock file for an extended period.

For example: process A creates the marker and starts writing a large file. A pauses for several minutes. Process B sees an old marker, deletes it, and creates a new marker. A resumes and still believes it holds the lock. B also starts updating. Both can overwrite each other's data.

Therefore, **file age is an investigative signal, not proof that ownership ended**. Never use a simple timestamp threshold to delete locks automatically in systems requiring correctness.

## 8. Limitations of PID, Hostname, and Owner Tokens

Metadata often records PID and hostname, but understand their limits:

- A PID is meaningful only within one host and one PID namespace.
- PIDs can be reused after a process exits.
- A container can have its own PID `1` inside a separate namespace.
- Hostnames can change or collide; machine names are not immutable hardware identifiers.
- On a shared filesystem, a process inspecting the lock may run on another host and cannot inspect the owning host's PIDs.
- An owner token UUID distinguishes marker creation attempts, yet does not prove the token-holding process is still alive.

You can record `ProcessHandle.Info.startInstant()` or a platform-provided boot ID to help diagnose PID reuse/reboots. However, these fields remain observational metadata; they do not provide an atomic compare-and-delete operation on the lock file.

Never allow a process to delete a marker on a shared filesystem simply because "the PID was not found." It may be checking the wrong host or namespace.

## 9. Leases and Heartbeats

A lease attaches an expiration deadline to ownership. The owner must renew before the lease expires; contenders can treat an expired lease as a stale candidate.

Lease metadata might contain:

```text
ownerToken=...
leaseGeneration=42
leaseUntil=2026-12-09T03:20:00Z
heartbeatAt=2026-12-09T03:19:30Z
```

A lease protocol must specify:

- A reliable time source and clock-skew bounds.
- Heartbeat cadence and renewal margins.
- Grace periods when storage/network is slow.
- Behavior when renewal fails.
- How contenders claim a new lease without yielding two simultaneous owners.
- How to stop the old owner from writing after its lease expires.

Merely writing a new timestamp into the lock file is insufficient. Two contenders can both read an expired lease and attempt takeover simultaneously. Lease updates require an atomic coordination primitive such as FileLock on a stable file, compare-and-swap from a coordinator, or a protocol with fencing tokens.

### Heartbeats Do Not Prove Process Health

Heartbeats can stop because a thread deadlocked, the JVM paused, the machine suspended, or the filesystem became unreachable. A living process can miss a deadline. Conversely, a dead process can leave behind a very recent heartbeat.

Leases are safe only when there is a way to revoke the old owner's authority. If the old owner resumes after a new contender acquires the lease, fencing is required so storage rejects operations from old generations.

## 10. Fencing Tokens Prevent Old Owners from Writing

A fencing token is a monotonically increasing generation number incremented each time ownership is granted. For example:

```text
Owner A receives token 41
Lease A expires
Owner B receives token 42
Owner A resumes with token 41
Storage rejects token 41's operation because current generation is 42
```

Tokens help only if the data storage layer actually validates and rejects stale tokens. Writing a token into lock file metadata without checking it at the commit point provides no fencing.

In a simple file store, a generation counter can be kept in metadata protected by a stable coordinator lock. Every publish operation must check the current generation inside the same locking protocol before publishing. If an old owner can bypass validation and write directly, fencing has no effect.

Fencing is especially critical in multi-machine environments where one node can be partitioned from the coordinator yet retain access to storage. The old node must not be allowed to keep writing merely because it does not yet know the lease passed to a new node.

## 11. Comparing Existence-Based Locks and FileLock

Java `FileLock` uses locking mechanisms supported by the provider/operating system. The lock is bound to the channel and released on `release()`, channel close, or process exit per platform semantics. The lock file may remain on disk; its presence does not mean the lock is currently held.

| Criterion | Existence-Based Lock | `FileLock` on Stable Lock File |
|---|---|---|
| How lock is claimed | Create new name with `createFile`/`CREATE_NEW` | Request lock from `FileChannel` |
| Auto-released on process death | No | Typically released by OS/provider when channel/process exits |
| Stale state | Marker remains after crash | File remains, yet kernel lock is released; new process can lock |
| Owner metadata | Stored directly in marker | Metadata can be written while holding FileLock |
| Same-JVM thread coordination | Not provided; needs JVM lock | Needs JVM lock; overlapping regions may throw `OverlappingFileLockException` |
| Filesystem dependency | Atomic create and namespace semantics | Provider/OS/server file locking semantics |
| Safe reclaimability | Difficult if relying solely on file existence | More natural when OS manages locks, if supported properly |
| Suitable use | Simple markers, controlled environments, manual recovery | Process coordination on shared storage where FileLock is supported |

Do not delete the lock file used for `FileLock` after releasing the lock. That file is the stable object all processes lock; only the OS lock state changes.

## 12. Using FileLock on a Stable Lock File

An easier-to-recover pattern is keeping a long-lived lock file and using `FileLock` to lock it:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateWithFileLock(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        if (!lock.isValid()) {
            throw new IOException("Lock is not valid");
        }

        performProtectedOperation();
    }
}
```

After a process crash, the OS normally releases FileLock without deleting `lockPath`. The next process opens the same file and acquires the lock. No timestamp-based stale guessing is needed.

Limitations still remain:

- FileLock is usually advisory; every process must obey the protocol.
- Semantics on NFS/SMB or custom filesystems depend on the provider/server.
- Two threads in the same JVM requesting overlapping regions can hit `OverlappingFileLockException`; acquire a JVM lock first.
- Closing a channel can affect other locks on the same file depending on OS; manage channels and locks with clear single ownership.
- FileLock does not protect against logic errors, partial writes, or corrupted data; checksums and recovery are still required.

## 13. Combining Metadata Markers with FileLock

If operations teams need to see which process holds the store, combine a stable lock file for `FileLock` with a temporary owner marker:

```text
locks/
  store.guard       <- long-lived; FileLock is acquired on this file
  store.owner       <- current owner's metadata; may be stale after crash
```

Workflow:

1. Open `store.guard` and acquire an exclusive `FileLock`.
2. While holding the lock, delete any leftover `store.owner` from a previous run.
3. Create a new `store.owner` with `CREATE_NEW` and write token/PID/host/start time.
4. Perform the data operation while still holding `FileLock`.
5. Delete `store.owner` in `finally`.
6. Close `FileLock` and the channel.

If the process crashes, the OS releases FileLock. `store.owner` may remain, yet the next process deletes it only after acquiring FileLock on `store.guard`. That guarantees no protocol-compliant owner holds the lock during marker cleanup.

Implementation skeleton:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.UUID;

void updateWithOwnerMarker(Path guardPath, Path ownerPath)
        throws IOException {
    Files.createDirectories(guardPath.toAbsolutePath().getParent());

    try (FileChannel channel = FileChannel.open(
            guardPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        // Clean up old marker only after acquiring the guard lock.
        Files.deleteIfExists(ownerPath);

        String metadata = "ownerToken=" + UUID.randomUUID() + "\n"
                + "pid=" + ProcessHandle.current().pid() + "\n"
                + "acquiredAt=" + Instant.now() + "\n";
        Files.writeString(ownerPath, metadata, StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);

        try {
            performProtectedOperation();
        } finally {
            Files.deleteIfExists(ownerPath);
        }
    }
}
```

This is an illustrative skeleton; add suppressed-exception handling if both the business operation and marker cleanup fail. All processes must use the same `guardPath` and never touch data without holding FileLock. Never delete `store.guard` after each turn; only `store.owner` is a short-lived marker.

If `Files.writeString` creating the owner marker fails, the data operation must not start. If `performProtectedOperation()` succeeds yet deleting the marker fails, data may already be committed even though the method throws a cleanup error; callers need an operation ID or commit check before retrying.

## 14. Why Not Delete Stale Markers Simply by Checking the Token?

A seemingly safe approach is reading `ownerToken`, confirming it is old, and deleting the file. However, Java NIO offers no atomic compare-and-swap "delete file if contents still equal token X" operation.

A race can occur:

1. Process B reads the marker and sees A's token.
2. Another process deletes the old marker and process C creates a new marker.
3. B proceeds with `Files.delete(lockPath)` and deletes C's marker.

Reading the token and deleting are two separate operations. Tokens help diagnose ownership, yet do not create an atomic conditional delete. Allow reclamation only when an external coordination mechanism guarantees the old owner no longer holds rights—such as acquiring FileLock on a stable guard file that all owners hold throughout their critical sections.

## 15. Lock Directories Can Also Serve as Markers

Some systems use `Files.createDirectory(lockDirectory)` instead of creating a file. Creating a new directory can also serve to claim a name; if the directory already exists, contenders know the resource is busy.

```java
try {
    Files.createDirectory(lockDirectory);
    // Marker directory created.
} catch (java.nio.file.FileAlreadyExistsException busy) {
    // Directory marker already exists.
}
```

A lock directory is convenient for storing owner metadata, heartbeats, or diagnostic files inside. However, it carries the exact same core limitations:

- Process crashes can leave behind the marker directory.
- `mtime` does not prove the owner died.
- Deleting the directory while the owner runs can create two owners.
- Atomic directory creation does not create leases or fencing.

Do not confuse atomic directory creation with a complete distributed lock.

## 16. Shared Filesystems and Multiple Hosts

Existence-based locks are often used on shared directories so multiple machines see a single marker. Across multiple hosts, however, problems become harder:

- PIDs are meaningful only on the owning host.
- Machine clocks can skew.
- Clients can cache directory entries or metadata.
- Network partitions can prevent one host from seeing heartbeats while another still runs.
- The server may create the marker yet the client loses the response, leaving the client unsure whether it succeeded.
- Rename/delete/create may have semantics differing from local filesystems.

Never use lock-file existence as the sole distributed lock for critical data without documentation and testing of shared-filesystem caching/consistency. Across multiple hosts, prefer a coordinator with well-defined lock/lease/fencing primitives or a storage service offering conditional updates/transactions.

If you still use a shared filesystem, test on the exact protocol, server, mount options, and reconnect/failover scenarios. Especially define how to handle ambiguous outcomes when a client receives no response from the server.

## 17. Securing the Lock Directory

Lock files affect data availability. If untrusted users can create, delete, or replace markers, they can cause denial of service or break coordination.

Recommended protections:

- Place lock files in a directory writable only by trusted service accounts and admins.
- Never build lock names from arbitrary input; pass logical IDs through validation/encoding.
- Validate roots and path components per policy; restrict symbolic links that could be swapped.
- Do not grant unrelated processes permission to delete lock files.
- Never write secrets or sensitive business data into metadata.
- Log acquire, busy, release, stale-marker, and cleanup events.
- Maintain a controlled operational runbook for handling abandoned locks.

`normalize()` does not stop symbolic links from pointing outside the root. Control parent directory write permissions and prevent untrusted actors from altering the directory tree while the application runs.

## 18. Safe Stale-Lock Handling Procedure

If a system relies solely on existence markers, the safest policy is usually not to reclaim automatically. When a marker persists unusually long:

1. Record path, token, PID, host, creation time, and recent operation logs.
2. Identify the owning host and corresponding PID namespace.
3. Check process start time/boot ID if possible.
4. Confirm no process is executing data operations.
5. Stop or isolate any writer that might still hold rights.
6. Back up data and inspect commit state before removing the marker.
7. Audit who performed cleanup, why, and when.
8. Allow new writers to proceed only after data is verified.

If you cannot confirm the owner stopped, treat the lock as busy and escalate to operators. Automatically deleting markers to increase availability can destroy integrity.

In designs using FileLock on a stable guard file, stale owner markers can be cleaned up after the new process acquires FileLock. Then, the OS lock mechanism supplies stronger coordination evidence than timestamp guesswork.

## 19. Common Pitfalls

### Using `exists()` Before Creating

This is a two-step racy operation. Use `Files.createFile` or `CREATE_NEW` and catch `FileAlreadyExistsException`.

### Treating an Empty File as Stale

A process may have just created the marker and not finished writing metadata. An empty file or malformed metadata must be treated as unknown state, not free permission to seize the lock.

### Deleting Locks by File Age

The owner may be paused or running a long operation. Old timestamps do not prove the process stopped.

### Checking Only the PID

PIDs can be reused, isolated in namespaces, or belong to other hosts. Combining host/process start metadata aids investigation; it does not provide a conditional delete.

### Reading the Owner Token Then Deleting

Check and delete are not atomic. A new marker can be created between the two operations and mistakenly deleted.

### Assuming Lock Files Auto-Release on Process Death

Markers exist in the filesystem namespace and usually persist after a crash. Only FileLock/OS locks have lifecycles tied to channels/processes.

### Deleting a FileLock's Lock File After Release

Processes may lock different file objects with the same name if the file is replaced. Keep the guard file stable; only release FileLock.

### Using Existence Locks on Network Filesystems Without Testing

Client/server caching and semantics can affect outcomes. Test on the exact storage backend or use a dedicated coordinator.

### Retrying Business Operations Immediately on Error

Marker deletion failures can happen after data already committed. Use operation IDs/idempotency and check state before retrying.

## 20. Testing Lock Files

Tests must use multiple separate processes to accurately simulate interprocess contention. Use marker files, pipes, or sockets to synchronize timing instead of relying solely on `Thread.sleep()`.

Test cases to include:

1. Process A creates the lock file; process B tries creating the same name and receives `FileAlreadyExistsException`.
2. Two processes race at a barrier; only one succeeds in creating the marker.
3. Process A crashes after creating the marker but before writing owner metadata; process B must treat the marker as busy/unknown.
4. Process A crashes in the critical section; verify the marker remains and recovery does not auto-delete without proof.
5. Marker cleanup fails after data commits; verify callers do not blindly retry.
6. An actor attempts to delete the marker while the owner runs; verify directory permissions block the attempt.
7. Two contenders simultaneously attempt reclaiming a stale marker; verify the guard lock or coordinator lets only one proceed.
8. PID reuse or cross-host PID inspection; verify metadata is not treated as sole proof.
9. Owner pauses longer than lease; verify fencing blocks the old owner from publishing.
10. Process crashes while holding FileLock; another process can acquire the lock after OS release.
11. Run on the target network filesystem/volume and test creation, visibility, deletion, reconnect, and failover.

Never test stale-lock deletion on production data. Use temporary directories and reproducible data.

## 21. Selection Workflow

1. Determine how many processes and hosts access the data concurrently.
2. Identify whether the filesystem is local, network, container volume, or a custom storage provider.
3. If a simple marker is needed, use `createFile`/`CREATE_NEW`, never `exists()` first.
4. Name lock files stably from logical resource IDs and restrict directory permissions.
5. Write owner metadata for diagnostics, but do not treat metadata as proof of ownership.
6. Specify release and stale-lock recovery clearly; never auto-delete unless the owner is proven stopped.
7. If automatic release after process crash is needed, prefer `FileLock` on an undeleted guard file.
8. If using leases, require coordinated takeover and storage-enforced fencing tokens.
9. Across multiple hosts, evaluate a coordinator or storage with conditional operations instead of existence-only locks.
10. Test multiple processes, crashes, network partitions, cleanup, and ambiguous commit states.

## Hands-On Exercise

Write a Java program accepting a `Path lockPath`. Use `Files.createFile` to claim the lock; if the file already exists, return a BUSY status. Upon successful creation, write `ownerToken`, PID, and creation timestamp to metadata, execute an operation on a test data file, and delete the marker in `finally`. Ensure cleanup exceptions are added to the suppressed list if the primary operation also fails.

Next, run two processes contending for the same lock file. Force-kill the lock-holding process and observe the leftover marker. Write recovery logic that only reports STALE_CANDIDATE and requires manual verification; never auto-delete based on file age or PID alone.

Finally, implement a version using a stable guard file with `FileChannel.lock()`, holding FileLock throughout the critical section and using an owner marker solely for diagnostics. After a process crash, the new process acquires the guard lock and cleans up the stale marker. Compare both approaches in terms of recoverability, complexity, and portability on the target filesystem. If experimenting with leases, add a generation/fencing token and demonstrate that the old owner cannot publish data once a new token has been issued.