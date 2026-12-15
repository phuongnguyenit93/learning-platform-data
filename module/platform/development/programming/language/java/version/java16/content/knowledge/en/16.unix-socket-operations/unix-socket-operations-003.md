# Avoiding Accidental Endpoint Deletion When Multiple Processes Start Simultaneously

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Socket Operations  
**Applies to:** Java 16 and later; pathname and socket metadata examples focus on modern Linux/POSIX.

Unix-domain sockets use a filesystem pathname for clients to locate the server. When multiple instances start simultaneously, they may all see that the pathname exists, conclude it is an old socket, and delete it. One instance can accidentally delete the endpoint that another instance just bound or is currently serving.

This is a race condition between the check, delete, and bind steps (*check-then-act*). Merely checking a PID, calling `Files.exists()`, or catching bind errors is not enough to determine who owns the pathname.

A safe design needs clear ownership rules:

1. Every instance of the same service must acquire the same exclusive lock before inspecting or modifying the socket pathname.
2. Only the instance holding the lock may inspect stale paths, bind, serve, and clean up.
3. The lock must be held for the entire lifecycle of the listener, not just during a few lines of startup.
4. Only delete a pathname that the instance itself successfully bound or a stale socket verified according to platform policy.
5. The runtime directory must be managed by the service and must not allow untrusted processes to replace entries.

## 1. Why can check-then-delete break a running endpoint?

Suppose two instances A and B both use `/run/myapp/service.sock`:

| Time | Instance A | Instance B |
| --- | --- | --- |
| T1 | Checks pathname, sees it exists | |
| T2 | | Checks the same pathname, sees it exists |
| T3 | Concludes it is an old file and deletes it | |
| T4 | Binds pathname successfully, starts listening | |
| T5 | | Deletes pathname based on stale check result |
| T6 | Listener A is still open, but pathname is gone | Binds new pathname successfully |

After T5, A may still keep its channel open, but new clients can no longer find A via the pathname. Meanwhile, B creates another endpoint with the same name. Which endpoint a client connects to depends on the filesystem state at the time of connection.

The problem lies in the fact that check and delete do not form an atomic transaction. An instance does not have the right to delete a pathname merely because it existed when that instance checked.

## 2. Use a shared lock file for all instances

Java NIO provides `FileChannel` and `FileLock` for processes to coordinate ownership of a file or byte region. For a service using a fixed pathname, you can create a separate lock file in the runtime directory:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static FileLock acquireInstanceLock(FileChannel channel)
        throws IOException {
    try {
        FileLock lock = channel.tryLock();
        if (lock == null) {
            throw new IOException("Another service instance is starting or running");
        }
        return lock;
    } catch (OverlappingFileLockException alreadyLockedInThisJvm) {
        throw new IOException(
            "Another thread in this JVM already owns the service lock",
            alreadyLockedInThisJvm
        );
    }
}

static void runWithLock(Path runtimeDir) throws IOException {
    Path lockPath = runtimeDir.resolve("service.lock");

    try (FileChannel lockChannel = FileChannel.open(
             lockPath,
             StandardOpenOption.CREATE,
             StandardOpenOption.WRITE
         )) {
        FileLock lock = acquireInstanceLock(lockChannel);
        try (lock) {
            // Only perform socket startup/cleanup while holding the lock.
            runSocketLifecycle(runtimeDir);
        }
    }
}

static void runSocketLifecycle(Path runtimeDir) throws IOException {
    // Check stale path, bind, serve, and clean up here.
}
```

Every instance must use the same `service.lock` and the same locking convention. If an instance bypasses the lock, the lock cannot prevent that instance from modifying the pathname.

`tryLock()` returns `null` when another process holds the corresponding lock region. If the same JVM already holds an overlapping lock region, the call can throw `OverlappingFileLockException`; therefore, both cases must be handled. Do not treat `null` as a signal to delete the old socket: it is a signal that the current instance does not have permission to continue startup.

## 3. Hold the lock throughout the entire socket lifecycle

Do not release the lock immediately after binding. If A binds and then releases the lock, B can acquire the lock, see that the pathname exists, and delete the endpoint A is still using.

The lock must cover:

- Verifying or cleaning up an old pathname.
- Binding the server channel.
- The entire time the listener is active.
- Closing the channel and deleting the current instance's pathname.

Structural example:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runSingleInstance(Path runtimeDir) throws IOException {
    Path lockPath = runtimeDir.resolve("service.lock");
    Path socketPath = runtimeDir.resolve("service.sock");

    try (FileChannel lockChannel = FileChannel.open(
             lockPath,
             StandardOpenOption.CREATE,
             StandardOpenOption.WRITE
         )) {
        FileLock lock = acquireInstanceLock(lockChannel);
        try (lock) {
            removeVerifiedStaleSocket(socketPath);

            boolean bound = false;
            try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
                server.bind(UnixDomainSocketAddress.of(socketPath));
                bound = true;

                serve(server);
            } finally {
                if (bound) {
                    Files.deleteIfExists(socketPath);
                }
            }
        }
    }
}

static void serve(ServerSocketChannel server) throws IOException {
    // Accept loop and request processing.
}

static void removeVerifiedStaleSocket(Path socketPath)
        throws IOException {
    // Only delete after verifying according to platform policy.
}
```

The resource closing order is: the server channel closes first, the pathname is cleaned up in `finally`, and then the lock is released when exiting `try (lock)`. Another instance can only acquire the lock after the current instance's cleanup has completed.

If `bind()` fails, `bound` remains `false`, so `finally` does not delete a pathname that the current instance did not create. This is a critical condition to avoid deleting another process's endpoint when startup fails.

In production, ensure cleanup errors do not mask the primary exception. If server processing has already failed and deleting the pathname also fails, attach the cleanup error to the primary exception via `addSuppressed()` and log it for operations to handle.

## 4. A lock file left after a crash is not a stale lock

A `service.lock` file may still exist after a process terminates. This is normal:

- `FileLock` is a lock state managed by the operating system, not marker content inside the file.
- When the process or channel holding the lock terminates, the operating system releases the lock according to platform mechanisms.
- The pathname `service.lock` may still exist and be reopened by the next instance to acquire the same lock.

Do not delete the lock file after releasing the lock. If A is locking the old file object, and a process deletes the pathname and creates a new file for B to lock, A and B may end up locking two different file objects despite having the same pathname. At that point, the single-instance mechanism is split in two.

Keep the lock file stable in the runtime directory. Only clean up the entire directory when certain no instance or process can use it.

## 5. FileLock is a coordination mechanism, not an absolute security boundary

File locks are typically advisory on common operating systems: processes following the same lock protocol coordinate with one another. It does not automatically prevent an uncooperative process from deleting or replacing the socket pathname.

Limitations to understand:

- Every instance of the service must lock the exact same file and lock region.
- A process that ignores the lock can still modify the socket path if filesystem permissions allow.
- The filesystem or deployment environment may have limitations regarding file lock support; check for errors when acquiring the lock.
- `OverlappingFileLockException` can occur between threads within the same JVM.
- Do not use file locks on a file that gets deleted and recreated while instances are coordinating.

If the filesystem does not support reliable locking, or if the service runs across multiple hosts/volumes with unsuitable semantics, use a singleton coordination mechanism provided by a service manager or orchestration system. Do not fall back to unlocked pathname deletion.

## 6. Protect the runtime directory to reduce out-of-protocol races

A lock is only effective if other processes cannot replace the lock file or socket pathname outside the protocol. Place both in a dedicated runtime directory:

- The directory is owned by the service account.
- Only the service account or trusted administrators have directory write permission.
- The client group only has traverse permission if it needs to connect via a known pathname.
- Unrelated users have no permission to create, delete, rename, or replace entries.
- All instances use the same runtime directory and the same lock file.

Linux example:

```sh
sudo install -d -o appsvc -g appclients -m 2710 /run/myapp
```

In this example, the owner `appsvc` has full permission to manage entries. The `appclients` group only has traverse permission, with no directory write permission. The `service.lock` file should only be writable by the service account; the socket file is granted connect permissions per a separate group/ACL policy.

Do not grant `w+x` on the socket directory to clients just because they need to connect. Directory write permission allows modifying entries and can break endpoint ownership.

## 7. Only clean up stale sockets after acquiring the lock

After acquiring an exclusive lock, the instance knows that no other cooperative instance holds the lock. If the socket pathname still exists, it may be an entry left behind by a crashed previous run.

A safe procedure requires the following conditions:

1. The lock was acquired successfully.
2. The runtime directory is dedicated to the service and is not writable by untrusted users.
3. The pathname is inside the configured runtime directory, not arbitrarily received from a request.
4. The existing entry is a socket file according to platform metadata.
5. The owner is the expected service account.
6. Deployment policy ensures every instance of the same service obeys the lock.
7. If any condition cannot be verified, halt startup and require operational intervention; do not delete.

Portable Java NIO provides `BasicFileAttributes.isOther()`, but this method only indicates that the entry is not a regular file, directory, or symbolic link. It does not confirm the entry is a Unix socket; FIFOs and other special files can also be classified as `other`.

On Linux, you can check the file type using the Unix-specific attribute `unix:mode`. The example below is only for Linux/Unix filesystems that support this attribute:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static void removeVerifiedStaleSocketLinux(
        Path socketPath,
        int expectedServiceUid
) throws IOException {
    try {
        int mode = (Integer) Files.getAttribute(
            socketPath,
            "unix:mode",
            LinkOption.NOFOLLOW_LINKS
        );
        int ownerUid = (Integer) Files.getAttribute(
            socketPath,
            "unix:uid",
            LinkOption.NOFOLLOW_LINKS
        );

        int fileType = mode & 0170000;
        int socketType = 0140000;

        if (fileType != socketType) {
            throw new IOException("Existing path is not a Unix socket");
        }
        if (ownerUid != expectedServiceUid) {
            throw new IOException("Socket owner does not match service account");
        }

        Files.delete(socketPath);
    } catch (NoSuchFileException alreadyAbsent) {
        // No stale entry; safe to proceed with bind.
    }
}
```

The constants `0170000` and `0140000` are Unix mode bit masks/file types on Linux: the mask extracts the file type portion, and the socket value denotes a Unix socket. This is a platform-specific check, not a portable Java API. Verify directory ownership and acquire the lock before calling; checking metadata alone does not eliminate TOCTOU in a directory writable by other processes.

On other operating systems, use the corresponding administrative/metadata mechanism. If there is no reliable way to verify socket type and owner, do not automatically delete an entry based solely on `isOther()`.

## 8. PID files and health checks do not replace locks

PID files are useful for operations, but they are not sufficient proof of pathname ownership:

- A PID can be reused after the old process terminates.
- A PID inside a container or namespace can differ from the PID visible from the host.
- A PID file can be left behind after a crash or partially written.
- Checking that a process is still alive does not prove that process holds the expected socket pathname.

A health check by connecting to the socket can confirm there is a responding endpoint at the time of the check. However, a failed connection does not always prove the socket is stale: the server may be starting up, the backlog may be full, access may be denied, or the endpoint may be temporarily unavailable. Even a successful connection does not identify whether the endpoint belongs to the right instance if the protocol does not authenticate identity.

Use a lock as the coordination mechanism for cooperative instances; use PIDs, health checks, and logs as supplementary diagnostic data. Do not use them as the sole reason to delete a pathname.

## 9. Handling multiple instances in the same JVM

If an application starts multiple server instances in the same JVM, `FileChannel.tryLock()` on a region already locked by another thread in the JVM can throw `OverlappingFileLockException` instead of returning `null`.

This should not be ignored. There are two design options:

- Allow only one server instance in the JVM and report a clear error when a second instance starts.
- Use a JVM-level coordination mechanism, such as `synchronized`, `ReentrantLock`, or a singleton lifecycle manager, combined with `FileLock` to coordinate across other processes as well.

Do not simply catch the exception and continue binding. If a second thread ignores a lock failure, the application itself breaks its own single-instance rule.

## 10. When to use a service manager or orchestration?

For production services, an external instance management mechanism can be simpler and more reliable:

| Environment | Suitable mechanism |
| --- | --- |
| Single Linux service on one host | A single systemd unit, runtime directory, and clear owner/group permissions. |
| Multiple container replicas on one node | Orchestrator manages replicas; each instance has its own socket path/runtime directory if sharing the host namespace. |
| Multiple hosts | Do not share Unix socket pathnames over the network; use an appropriate IPC/network abstraction or a coordination service. |
| Multiple instances in the same JVM | JVM-level lifecycle manager plus inter-process lock if needed. |

Do not let two replicas share one socket pathname in a shared volume without a clear ownership/locking design. Unix-domain sockets are local endpoints of the kernel and filesystem namespace; do not treat a socket file like an ordinary data file that can be shared across hosts.

## 11. Common misconceptions to avoid

| Statement | True or false? | Explanation |
| --- | --- | --- |
| Checking `Files.exists()` and then deleting is safe enough. | **False** | Another process can bind or replace the pathname between the two operations. |
| Only the instance that acquires the lock may clean up a stale socket. | **True** | The lock is the shared coordination point for cooperative instances. |
| Holding the lock only during binding is sufficient. | **False** | Another instance could delete the endpoint while the listener is still running. |
| A lock file remaining after a crash proves the lock is still held. | **False** | The file can exist; the lock state is managed by the OS and released when the process ends. |
| You can delete the lock file after each shutdown. | **False** | Deleting/recreating the file can cause processes to lock different file objects. |
| `FileLock` prevents even uncooperative processes from altering the pathname. | **False** | File locks are typically advisory; filesystem directory protection is required. |
| A PID file is enough to prove a server owns the socket. | **False** | PIDs can be stale, reused, or belong to another namespace. |
| `BasicFileAttributes.isOther()` proves an entry is a socket. | **False** | It only classifies special entries, not specifically Unix sockets. |
| Failing to acquire the lock means you should delete the old socket and retry. | **False** | The current instance does not have the right to alter the endpoint. |

## 12. Multi-process startup checklist

1. Do all instances use the same lock file in the same runtime directory?
2. Is the lock acquired before checking, deleting, or binding the socket pathname?
3. Is the lock held until after the server channel is closed and cleanup completes?
4. Does `tryLock()` handle both `null` and `OverlappingFileLockException`?
5. Is the lock file kept stable, without being deleted/recreated while the service runs?
6. Does the target filesystem support the locking semantics the application requires?
7. Is the runtime directory writable only by the service account or trusted administrators?
8. Is a stale path verified for file type and owner according to the OS?
9. Do you avoid treating `isOther()`, PID files, or health checks as sole proof?
10. If the pathname cannot be verified, does the service fail safely and report a clear error?
11. Is the pathname cleaned up only if the current instance's bind succeeded?
12. Can a service manager/orchestrator manage singletons or assign separate paths per replica?

**Key takeaway:** To avoid accidentally deleting an endpoint when multiple processes start, acquire a shared exclusive lock before touching the socket pathname and hold the lock until cleanup finishes. Only the instance holding the lock may verify stale paths, bind, and delete the pathname it owns. Combine locking with a dedicated runtime directory, platform-specific owner/file-type checks, and a single-instance rule. PIDs, health checks, and `Files.exists()` are only supplementary signals; do not use them to decide endpoint deletion.

## Official documentation

- [Java SE 26 API — `FileChannel.tryLock`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileChannel.html#tryLock()).
- [Java SE 26 API — `FileLock`, scope and file locking semantics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileLock.html).
- [Java SE 26 API — `OverlappingFileLockException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/OverlappingFileLockException.html).
- [Java SE 26 API — `Files.getAttribute` and `LinkOption.NOFOLLOW_LINKS`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#getAttribute(java.nio.file.Path,java.lang.String,java.nio.file.LinkOption...)).
- [Java SE 26 API — `BasicFileAttributes.isOther`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html#isOther()).
- [Java SE 26 API — `ServerSocketChannel.bind`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html#bind(java.net.SocketAddress,int)).
- [JEP 380 — Unix-Domain Socket Channels, Java 16](https://openjdk.org/jeps/380).
