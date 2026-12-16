# Evaluating Network Filesystems Before Sharing Data

When multiple machines or containers access a data store via file paths, successfully mounting a shared directory proves only that clients see a common namespace. It does not prove that two machines read the same content, that file locks work across hosts, that renames are atomic, or that data is durably persisted once the server acknowledges a write.

A file store designed for a single JVM may rely on assumptions such as one writer at a time, `FileLock` protecting critical sections, `ATOMIC_MOVE` publishing new files, and `FileChannel.force(true)` flushing data to storage. When moving to NFS, SMB, container volumes, or network-mounted storage, each assumption must be verified with the exact client, server, protocol version, and deployment configuration. Client-side caching, leases, failovers, and network partitions can alter observable behavior.

This lesson belongs to module **DATA_PERSISTENCE_FILE_PERSISTENCE**, focusing on durable file-based storage using Java `Path`, `Files`, record formats, and directory organization. Learners practice atomic writes, `fsync`, inter-process locking, integrity checks, crash recovery, backups, and testing to protect data when applications fail. Examples use Java 11 or later.

## Objectives

After this lesson, you can:

- Distinguish mountability from the semantics required to share data safely.
- Identify failure domains, client/server topologies, and actual filesystem configurations.
- Evaluate read/write visibility, cache coherency, renames, locking, and durability.
- Understand verifiable differences among NFS, SMB, network volumes, and cloud storage.
- Design a qualification test suite running from at least two independent clients.
- Test `FileLock`, atomic move, concurrent reads/writes, and `force` on the target provider.
- Rehearse server failover, network interruption, process crashes, and stale handles.
- Evaluate identity, ACLs, path mapping, and security across multiple accessing hosts.
- Set acceptance or rejection criteria for shared file stores based on measured results.
- Choose alternative architectures when a filesystem fails to meet the application contract.

## 1. A Successful Mount Does Not Mean Safe Sharing

A successfully mounted filesystem may permit:

- Listing directories.
- Creating and reading files.
- Writing bytes.
- Deleting or renaming files.

Yet a durable file store requires stronger guarantees:

- When Client A finishes writing and commits, Client B must observe the right new generation per the consistency contract.
- Two writers must never pass through the same exclusive lock simultaneously.
- Readers must never observe a new file containing only partial content.
- Rename/publish must carry semantics compatible with the commit protocol.
- After write/`force` returns, data must meet the durability contract agreed with storage.
- After failover or reconnect, a client must not continue writing with an invalidated handle/lease.
- Cleanup must not delete data still used by another client.

These properties are independent. A share may deliver good visibility while locks fail to coordinate across hosts. A provider may support atomic rename while metadata caching causes other clients to observe changes late. A write may be acknowledged by the server while bytes remain in cache uncommitted to durable media.

Therefore, filesystem evaluation must be grounded in the application's contract and tested from independent clients, rather than merely checking that `Files.exists()` returns `true`.

## 2. Identify Topology and Failure Domains

Before testing, document the actual topology:

~~~text
Application host A                  Application host B
JVM A                               JVM B
  |                                   |
  | mount /data/shared               | mount /data/shared
  +------------------+----------------+
                     |
                     v
              Network filesystem
                     |
                     v
             Storage server/cluster
                     |
                     v
              Persistent devices
~~~

Collect at minimum:

| Component | Details to record |
|---|---|
| Client host | OS, kernel, JVM, mount path, and mount options. |
| Container | Runtime, volume driver, CSI driver, mount propagation, and node placement. |
| Network | Protocol, DNS/IP, routing, latency, timeouts, and firewalls. |
| Storage server | OS/appliance, protocol version, cluster mode, and failover configuration. |
| Filesystem | NFS/SMB or specific provider, version, cache/lease options. |
| Identity | UID/GID, SID, domain, service account, ACL mapping, and credentials. |
| Failure domain | Device, controller, host, rack, site, region, and administrative account. |

Identical mount paths on two machines do not prove they point to the same storage object. Conversely, different paths can be aliases to the same server export/share. Verify through deployment configuration and a unique probe file created from Client A and read from Client B.

If the application runs across multiple hosts, document storage failover topologies as well. Clients may reconnect to another server node after a fault; post-failover semantics must be covered in qualification tests.

## 3. Turn Application Requirements into a Storage Contract

Do not evaluate with generic questions like "does the filesystem support NFS/SMB?". Write down the exact requirements the file store needs:

| Property | Question to answer |
|---|---|
| Read-after-write | After A writes and closes a file, how soon does B see the new content? |
| Metadata visibility | When does B see new files, sizes, and modification times? |
| Atomic create | If two clients create the same name with `CREATE_NEW`, does strictly one succeed? |
| Atomic replace | Do readers see either the full old file or the full new file? |
| Directory rename | Are directory renames atomic and consistently observed? |
| File locking | Does an exclusive lock prevent other clients from acquiring the same lock? |
| Lock recovery | How are locks released when a client crashes or disconnects? |
| Append | Can multi-byte records from different writers interleave? |
| Durability | After `force`/close and server acknowledgement, which failures does data survive? |
| Failover | How do handles, locks, caches, and pending writes behave when the server switches nodes? |
| Security | Do ACLs and identities mean the same thing across all clients? |
| Performance | Do latency, throughput, and tail latency satisfy real workloads? |

Specify acceptance thresholds for each property. For example, a rebuildable cache might tolerate several seconds of delayed visibility; a `CURRENT` manifest deciding committed data may require much stronger consistency.

Do not extrapolate a passing result on one property to others. Good read-after-close does not prove sound locking; atomic rename does not prove durability; `FileLock` succeeding on one host does not prove cross-host locking.

## 4. Storage Categories Do Not Share the Same Semantics

| Storage type | Characteristics to note | What must be verified |
|---|---|---|
| Local filesystem | Client and storage typically share host/device path | Filesystem, mount options, caching, write barriers, and crash recovery. |
| NFS | Network filesystem with client/server and client-side caching | Protocol version, locking, close-to-open behavior, attribute/data caching, server failover. |
| SMB | File sharing protocol with share modes, byte-range locks, and caching leases/oplocks | Dialect, server configuration, lease/oplock breaks, durable handles, and reconnect. |
| Container network volume | Semantics depend on CSI/driver and backend | Node attach/mount, multi-writer access mode, fencing, detach/reattach, and failover. |
| Cloud sync folder | File sync via background agent or service | Conflict copies, eventual sync, rename propagation; typically unsuitable as a transactional shared store. |
| Object storage mount/gateway | Object API exposed as filesystem or FUSE | Renames are often copy-then-delete; locks and POSIX semantics may be incomplete. |

Product or protocol names are insufficient to draw conclusions. Two systems both running NFS or SMB can differ substantially in version, server, mount options, identity mapping, and cache settings.

## 5. NFS: Items to Verify

NFS is a family of protocols with multiple versions and state management models. Never assume all NFS mounts share identical lock, cache, or failover behavior.

### Version and Client/Server Configuration

Record NFS version, transport, mount options, server export options, and failover setup. Some configurations use a separate locking service or stateful protocol mechanisms; locking working locally is insufficient to verify locking on the real export.

### Close-to-Open and Caching

NFS clients can cache file data and attributes. Close-to-open consistency mechanisms help clients check for changes upon reopening files, though this should not be interpreted as every client immediately seeing every write in all situations. Attribute caches, data caches, delegations, and protocol versions affect observation timing.

Tests should reopen files from another client after commit, check both content and metadata, and measure the delay until changes appear. If the application keeps channels open long-term, test reading both through open handles and through fresh opens.

### Locking

Test `FileLock` from two different hosts. Verify the server/clients coordinate locks properly, locks release after client crashes, and test behavior during network partitions. Do not extrapolate from two processes on the same host.

### Server Restart and Failover

Test client reconnection, stale file handles, lock reclaim/recovery, in-flight writes, and caching after failover. If a client can keep running with stale lock state, require fencing or a mechanism stopping old writers from publishing.

## 6. SMB: Items to Verify

SMB includes share modes, byte-range locks, oplocks/leases, and durable handles. Their interaction depends on dialect, server, and client configuration.

- **Share modes** control concurrent opens by read/write/delete access.
- **Byte-range locks** protect byte ranges according to server-supported semantics.
- **Oplocks/leases** let clients cache or coordinate caches; the server can break a lease when another client accesses the file.
- **Durable/persistent handles** assist reconnection in certain scenarios, but do not replace application transactions or fencing.

Test behavior when Client A holds a file open while Client B replaces or reads it. Test sharing violations, lock conflicts, lease breaks, reconnects after network drops, and ACLs when accessed by service accounts.

Never assume Java `FileLock` maps identically to byte-range locks or share modes across all SMB servers. Observe results via Java APIs on the actual client/server being deployed.

## 7. Cloud Sync and Object Storage Mounts Are Not Default Shared Filesystems

A folder synced by a cloud agent typically keeps a local working copy on each machine. Two clients writing the same filename can create conflict copies or sync out of order. This is not equivalent to a shared namespace with locks and atomic transactions.

Object storage generally operates on object keys via APIs like GET/PUT/LIST. A gateway may emulate `Path` and `Files`, yet:

- Rename may be copy-then-delete.
- Directories may be virtual prefixes only.
- Lock files may be unsupported or uncoordinated.
- Metadata listings may have distinct consistency semantics.
- `FileChannel.force` may not mean committing the object to durable storage.

If the backend is object storage, use the backend's own API and consistency contract or an appropriate transaction coordinator. Never rely on a FUSE mount to infer full POSIX semantics without testing.

## 8. Containers and Network Volumes

In container environments, `ReadWriteMany` or similar access mode names describe only mount capability per driver/platform. They do not prove the application gets the locking, atomic rename, or durability it needs.

Verify:

- Are two Pods truly running on two independent nodes?
- Is the volume mounted read-write concurrently, or is the driver serializing attachments?
- When a Pod is killed, how are mounts and locks released?
- Can a disconnected node whose Pod is still running keep writing?
- Does CSI detach/attach fence the old node?
- Does remounting after failover preserve the same namespace and committed data?
- Are file permissions and UID/GID identical across containers?

If storage allows only one writer node at a time, never deploy multiple writer processes relying on a `ReadWriteMany` label from another layer. Inspect the full path from container to backend.

## 9. Atomic Create and Atomic Replace

A file store may rely on `CREATE_NEW` to claim unique names and `ATOMIC_MOVE` to publish complete files. Verify on the provider:

- Two clients calling `CREATE_NEW` on the same path: strictly one succeeds.
- Is renaming temp to target genuinely atomic?
- How does the provider handle an already existing target?
- Does renaming within the same directory differ from renaming across directories?
- Are renames across two mount points rejected or converted into copy/delete?
- Do other clients see the old or new target during replacement?

`StandardCopyOption.ATOMIC_MOVE` asks the provider to perform an atomic move if capable. If unsupported, Java can throw `AtomicMoveNotSupportedException`. Never fall back to copy-then-delete while still claiming atomicity.

Per the Java NIO contract, when `ATOMIC_MOVE` is requested, other options are ignored; if the target exists, replacement versus failure is implementation-dependent. Therefore, separately test both target-absent and target-existing cases on the real provider. If the protocol requires guaranteed replacement, do not infer it merely from adding `REPLACE_EXISTING`.

Keep staging on the same filesystem as the target if the commit protocol requires atomic rename. Test with two independent clients; a single process reading right after renaming itself only verifies the local path.

## 10. Locking: Must Be Tested Across Hosts

`FileLock` in Java is managed by the OS/provider with filesystem-dependent semantics. Within one JVM, overlapping lock regions can raise `OverlappingFileLockException`; thus code typically needs a JVM lock to serialize threads before acquiring a `FileLock` for other processes.

Locks may be advisory or mandatory depending on OS and filesystem. With advisory locks, a process ignoring the protocol can still write; with mandatory locking, access may be blocked by the OS under specific rules. Either way, all application components must use the same locking protocol. Never treat lock file existence as proof of an active lock, and never delete a stable lock file while another process might hold it open.

A cross-host test requires:

1. Client A opens the shared lock path and acquires an exclusive lock.
2. A confirms holding the lock over a separate control channel.
3. Client B opens the exact same lock path via B's mount and attempts to acquire the lock.
4. B must observe the lock as busy per contract.
5. A releases the lock or terminates.
6. B retries and acquires the lock.

The control channel should be SSH, a test controller, or an independent orchestrator. Do not rely solely on a marker file on the share itself to confirm A acquired the lock, since markers are subject to the same filesystem caching and visibility semantics under test.

If B acquires an exclusive lock while A still holds it, the provider fails the application's single-writer requirement. Halt shared-writer deployment until configuration or architecture is fixed and retested.

## 11. Locks Do Not Replace Fencing

A network partition can leave Client A disconnected while process A stays alive. The storage server may expire its lease or revoke lock state; Client A might not know yet and continue acting on stale ownership.

If Client B then acquires the lock and publishes new data, A risks returning and overwriting B unless the protocol uses fencing.

A fencing token is a monotonically increasing number issued by an authoritative coordinator. Every commit must prove its token remains valid. The storage commit layer rejects tokens lower than the highest accepted token.

An ordinary lock file does not generate fencing tokens. If the filesystem does not provide lock/lease semantics strong enough to exclude stale writers, consider:

- A single-writer service owning storage.
- A coordinator/lock service issuing fencing tokens.
- Generation compare-and-swap enforced at an authoritative layer.
- Each host storing locally and syncing via a merge protocol with conflict detection.

Never use a client machine's timestamp as a fencing token because clocks can drift or jump.

## 12. Read-After-Write and Cache Coherency

Visibility tests should separate cases:

- A writes a file and keeps the channel open; B reads via a new channel.
- A writes, forces, and closes the channel; B opens the file afterward.
- A atomically replaces a path; B already holds an old handle.
- B reads a path once, then A replaces the file, and B reopens the path.
- A and B concurrently read/write directory metadata.

A client can hold an open handle to the old object after the path has been replaced. Thus comparing `Files.readAllBytes(path)` on a fresh open differs from reading a channel opened prior to rename.

With a `CURRENT` manifest, readers should read the pointer once, resolve the immutable generation, and open all files belonging to that generation. Never read the pointer multiple times within one request and mix files from two generations.

## 13. Append and Positional I/O on Network Filesystems

Do not assume appending a multi-byte record is atomic simply because the channel was opened with `APPEND`. Semantics depend on the provider and protocol. Two writers can interleave writes or produce an order different from the application's expected commit order.

For append-only logs:

- Serialize writers via a cross-host verified lock or use a single writer.
- Include record length, sequence, and checksum on each record.
- Force/commit on an explicit batch policy.
- Have recovery detect incomplete tails.
- Test scanning the entire log after multiple writers to detect duplicate, missing, or interleaved records.

Positional I/O lets you specify offsets, but does not resolve two writers writing overlapping ranges. Partition offsets independently or lock regions under a verified protocol.

## 14. Durability and What `force` Means

`FileChannel.force(true)` requests updating file content and metadata per Java/provider semantics. On network filesystems, do not assume the call returning guarantees data rests on durable media at the storage server.

Ask the vendor and test:

- Does client `force` wait for server acknowledgement of stable writes?
- Does the server acknowledge after writing to cache or after committing to power-protected devices?
- Does the storage controller have battery-backed/write-through cache?
- Is replication synchronous or asynchronous?
- Does a failover node see all acknowledged writes?
- Do directory metadata/renames carry separate durability guarantees?

Durability tests must distinguish:

1. Client process killed.
2. Client host rebooted.
3. Network disconnected.
4. Storage service restarted/failed over.
5. Storage node or device fault.
6. Power loss in an authorized test environment.

Do not use process kills to conclude power-loss safety. Nor should you cut power on storage holding real data.

## 15. What Do `FileStore` and Java NIO Tell Us?

Java can expose some provider descriptors:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

void printStorageInfo(Path configuredRoot) throws IOException {
    Path root = configuredRoot.toRealPath();
    FileStore store = Files.getFileStore(root);

    System.out.println("Root: " + root);
    System.out.println("FileStore name: " + store.name());
    System.out.println("FileStore type: " + store.type());
    System.out.println("Read-only: " + store.isReadOnly());
    System.out.println("Total bytes: " + store.getTotalSpace());
    System.out.println("Usable bytes: " + store.getUsableSpace());
}
~~~

`FileStore.name()` and `type()` are useful for environment logging, but insufficient to identify servers, protocol versions, backing devices, failure domains, or locking semantics. Providers may return generic names/types. Gather mount options and configuration from the OS, container runtime, and storage platform as well.

Do not use `FileStore` output as the sole criterion to automatically enable multi-writer mode.

## 16. Verifying Two Clients Share the Same Namespace

Basic probe:

1. Client A creates a test directory with a unique ID.
2. A writes a file containing a random nonce, size, and checksum.
3. A forces the file and closes the channel.
4. Client B opens the configured path and verifies nonce/checksum.
5. B creates a response file.
6. A reopens and reads the response.
7. Both clients log path, host ID, and observation timestamp.

This probe verifies only basic visibility. It does not prove locking, atomic replacement, or durability. Run tests in a dedicated directory and clean up afterward; never write into active data directories.

## 17. Example: Probing Atomic Replace

The writer writes a temp file in the same directory, forces it, and requests an atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

void publishProbe(Path target, String payload) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    Files.createDirectories(parent);
    Path temp = parent.resolve(
            target.getFileName() + "." + UUID.randomUUID() + ".part");
    byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);

    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        try {
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException(
                    "Provider does not support required atomic replace",
                    unsupported);
        }
    } finally {
        Files.deleteIfExists(temp);
    }
}
~~~

Run the writer on Client A while readers continuously open `target` from Client B. Each payload should carry a generation ID, length, and checksum. Readers must observe only one complete payload from either the old or new generation.

This example tests only API/provider atomic move. It does not by itself prove directory entries survive power loss, does not test every existing-target race across all providers, and does not create multi-file transactions.

## 18. Example: Testing `FileLock` Across Independent Processes

Run the same Java class on two hosts. On Client A use mode `hold`; on Client B use mode `try` against the same lock path:

~~~java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class NetworkLockProbe {
    public static void main(String[] args) throws Exception {
        Path lockPath = Path.of(args[0]);
        String mode = args[1];

        try (FileChannel channel = FileChannel.open(
                lockPath, StandardOpenOption.CREATE,
                StandardOpenOption.WRITE)) {
            if ("hold".equals(mode)) {
                try (FileLock lock = channel.lock()) {
                    System.out.println("LOCK_ACQUIRED");
                    System.out.flush();
                    Thread.sleep(30_000);
                }
            } else if ("try".equals(mode)) {
                try (FileLock lock = channel.tryLock()) {
                    if (lock == null) {
                        System.out.println("LOCK_BUSY");
                    } else {
                        System.out.println("LOCK_ACQUIRED_UNEXPECTED");
                    }
                }
            } else {
                throw new IllegalArgumentException("Mode must be hold or try");
            }
        }
    }
}
~~~

While A prints `LOCK_ACQUIRED`, B must receive `LOCK_BUSY` per the single-writer contract. After A releases the lock, run B again and confirm B acquires the lock.

Run the test on two independent hosts against the same export/share and exact lock path. Two processes on one host are insufficient to prove cross-host locking. If B acquires the lock while A holds it, mark the provider/configuration unsuitable for multi-writer use.

## 19. Testing Caching, Open Handles, and Metadata Visibility

Do not test solely by opening a fresh file on every read. Real applications may hold channels, directory streams, or metadata caches longer.

Build a test matrix:

| Action by A | Observation from B |
|---|---|
| Create new file | `Files.exists`, directory listing, and fresh open. |
| Append bytes and close | Content and size when B reopens. |
| Replace via atomic move | New path and channel B opened previously. |
| Rename directory | Directory listing and relative paths. |
| Delete file open in B | Existing handle and fresh open. |
| Modify ACL/permissions | Subsequent open/read/write. |

Record the elapsed time from A completing the operation to B observing the change. If the application requires strong read-after-write while the provider offers only delayed visibility due to caching policies, the architecture must add version checks/retries or reject using a shared file store.

## 20. Testing Server Failover and Network Partitions

A test suite that runs only on stable networks misses the greatest risk of network storage.

In a test environment:

- Disconnect Client A while A holds a lock.
- Kill process A while writing a temp file.
- Restart or fail over the storage service.
- Pause the network and then restore it.
- Have Client B continue reading/writing while A reconnects.
- Check stale handles, lock reclamation, duplicate publishing, and checksums.
- Verify an old writer cannot overwrite a newer generation after its lease/lock expires.

Do not assume every network error throws `IOException` immediately. Some operations can block until timeout, retry at the protocol layer, or fail late at flush/close. Set application-level timeouts and specify whether commit state may already be indeterminate.

## 21. Stale Handles and Retrying After Ambiguous Errors

A write may be committed by the server while the response is lost on the network. The client receives an exception and does not know whether the operation succeeded. Blindly retrying can create duplicate records or overwrite a newer generation.

Mitigations:

- Every operation carries a durable ID/idempotency key.
- Manifests carry generation and checksum.
- After an ambiguous error, read authoritative state before retrying.
- Never reuse a channel/handle after the provider reports an invalid handle error.
- Reopen resources only through a defined recovery protocol.
- If commit outcome cannot be determined, mark the store as needing reconciliation and block further writes.

Never use `Files.exists()` to decide whether an operation committed. A file may exist from an older generation or stale metadata cache.

## 22. Security and Identity Mapping

Multiple hosts may access the same data under different identities. Verify:

- UID/GID or SID mappings.
- Domain membership and service accounts.
- ACL inheritance and default permissions.
- File owner/group after creation from each client.
- Rename/delete permissions versus write permissions.
- Credential rotation and reconnection.
- Root/superuser squashing if using NFS.
- SMB share permissions combined with NTFS ACLs.
- `umask`, `setgid` directories, and permission inheritance.

A file created from Client A may receive a different owner/group than one created from B. Cleanup running on Host B might fail to delete staging created by A, or conversely gain broader deletion privileges than intended.

Never grant overly broad permissions just to "make tests pass". Fix identity/ACLs according to least privilege and test under the actual application service account.

## 23. Paths, Case Sensitivity, and Filenames

Clients may differ in:

- Name case sensitivity.
- Unicode normalization.
- Path separators.
- Reserved names and illegal characters.
- Symbolic links and reparse points.
- Path length limits.
- Rules for trailing dots/spaces.

For instance, two names differing only by case can be distinct files on one filesystem yet collide on another. An application deriving keys from user input can suffer collisions or open the wrong file in cross-OS deployments.

Normalize data IDs to a narrow alphabet, use application-generated path segments, and enforce containment within the root. Never accept arbitrary paths from requests or manifests and concatenate them directly onto the storage root.

## 24. Symbolic Links and Path Traversal on Shared Storage

A client permitted to create symlinks can trick another client into reading/deleting paths outside the intended root if link handling is unsafe.

Verify:

- Are symlinks supported, and how do other clients observe them?
- Does `Files.walkFileTree` follow links under the active options?
- Does cleanup delete the link or traverse into its target?
- Can an actor swap a directory into a symlink between validation and deletion?
- Is the root writable by untrusted users?

Do not enable `FOLLOW_LINKS` for routine cleanup. Use `NOFOLLOW_LINKS`, tight directory permissions, and path/identity checks. `normalize()` handles only `.`/`..` segments; it does not prevent symlink races or TOCTOU.

## 25. Performance and Tail Latency

Network filesystems add network round trips and server queues. Measure on production-like workloads:

- P50/P95/P99 latencies for open, read, write, `force`, rename, and lock.
- Sequential and random throughput.
- Large files versus millions of small files.
- Large directories and metadata listings.
- Lock contention on a hot file.
- Multiple concurrent clients.
- Cold cache and warm cache.
- Steady load and failover conditions.

Do not measure only MB/s. File stores typically issue many small metadata operations; P99 latency of `open`, `stat`, `rename`, or locks can dominate request latency.

Bound concurrency, batch metadata operations, and avoid tight polling. Never drop required `force`, checksums, or locks just to raise throughput if that breaks the durability/correctness contract.

## 26. Qualification Test Matrix

Run at least the following tests against the exact planned client/server and mount options:

| Group | Test | Observable criterion |
|---|---|---|
| Namespace | A creates file, B reads, and vice versa | Same object, consistent path mapping. |
| Visibility | A writes/closes, B reopens | New content appears within agreed bound. |
| Metadata | A creates/renames/deletes, B lists/stats | No stale state exceeding consistency contract. |
| Create | Two clients call `CREATE_NEW` simultaneously | Strictly one client succeeds for the same name. |
| Lock | A holds, B tries on another host | B cannot acquire exclusive lock while A holds. |
| Lock release | A exits/disconnects | Lock is reclaimed within defined timeout/lease. |
| Atomic move | A replaces, B reads continuously | B observes only complete old or new file. |
| Append | Multiple writers write framed records | No interleaved bytes, losses, or duplicates outside contract. |
| Durability | `force`/close then failover test | All contractually acknowledged writes remain recoverable. |
| Recovery | Kill client at each commit point | No partial generation published. |
| Failover | Node restart/network reconnect | No split-brain, stale writer, or corruption. |
| Security | Create/read/rename/delete as service account | Consistent ACLs/identities and least privilege. |
| Performance | Mixed workload and tail latency | Meets SLO under contention and failover. |

Store results alongside OS, kernel, JVM, provider, protocol version, mount options, server configuration, client host IDs, and run timestamps. A passing test on a different configuration does not substitute for production qualification.

## 27. Acceptance Criteria for a Shared File Store

Enable multi-writer only when every mandatory requirement is verified:

1. All clients access the exact same namespace and same generation.
2. Visibility satisfies the read consistency contract.
3. `CREATE_NEW`/claim semantics prevent two writers from owning the same resource.
4. Exclusive locks coordinate across hosts.
5. Lock release/reclaim after crashes and partitions has known behavior.
6. Atomic publish and read behavior satisfy the commit protocol.
7. Durability after `force`/acknowledgement is vendor-confirmed and tested in a suitable environment.
8. Recovery prevents stale writers from overwriting newer generations.
9. ACL/identity/path semantics are consistent.
10. Performance and tail latency meet SLOs.
11. Monitoring and runbooks detect stale mounts, lock failures, and failover.

If any core requirement remains unproven, the status must be **unqualified**. Never interpret "no errors seen yet" as "proven safe".

## 28. When the Filesystem Fails to Meet Requirements

Choose an architecture matching how the workload actually coordinates:

| Option | Suitable when | Trade-offs |
|---|---|---|
| Single-writer service | Many apps need the same data but can route writes through one owner | Adds a service and network hop; simplifies file ownership. |
| Per-host store + replication | Each host can write locally with a conflict/merge protocol | Must handle conflicts, versioning, and replication lag. |
| Database/transactional store | Transactions, concurrency control, and multi-host access needed | Adds operational system and migrations. |
| Object storage API | Immutable objects/generations, no POSIX locks needed | Design commits/conditional writes around object APIs. |
| Distributed lock/coordinator | Cross-host fencing and ownership needed | Must operate coordinator and manage availability. |
| Dedicated storage appliance/service | Vendor-supported semantics desired for the workload | Depends on vendor configuration, SLA, and contract. |

Do not force a filesystem to behave like a database when the workload needs multi-record transactions, conditional updates, or distributed consensus.

## 29. Backups Do Not Replace Consistency and Replication

Backups restore an earlier state. They do not stop two writers from overwriting each other while running. Replication provides copies or availability, yet can propagate accidental deletes and corrupted data too.

For shared file stores:

- Backups must reside in an independent failure domain.
- Backup captures must pin generations or use application-consistent snapshots.
- Never prune WAL/checkpoints before the backup chain is verified.
- Restores must verify checksums, manifests, and dependencies.
- Rehearse restores after server failover or site loss.

Do not treat two mount paths on the same backend as two independent backups.

## 30. Operational Monitoring

Track:

- Mount availability and reconnect duration.
- Read/write/`force`/rename latencies, especially P95/P99.
- Lock acquisition latency, timeouts, and lock errors.
- Stale handles, stale file handle errors, and reconnect errors.
- Checksum mismatches and recovery counts.
- On-disk generation versus in-memory generation.
- Outstanding temp files and staging generations.
- Server failovers, lease reclaims, and client remounts.
- Capacity, inode/file counts, and quotas.
- ACL/permission failures.

Alert when locks remain unacquirable unusually long, generations regress, clients observe checksum mismatches, mounts turn read-only, or server failover breaks publishing. Log host ID, store ID, generation, and operation ID; avoid logging sensitive payloads.

## 31. Pre-Deployment Qualification Procedure

1. Write down the application's consistency, locking, atomicity, and durability contract.
2. Document client/server topology, protocol version, mount options, and identities.
3. Create an isolated test share; never use production data directories.
4. Run basic namespace/visibility tests from two hosts.
5. Run atomic create, rename, and reader/writer tests.
6. Run `FileLock` hold/try/release from two independent hosts.
7. Run append, multi-file generation, and cleanup race tests.
8. Run `force`/close and failover/crash tests in an authorized environment.
9. Run security/ACL/path tests under the real service account.
10. Measure performance and tail latency under mixed workloads.
11. Score each requirement as pass/fail/unsupported/unknown.
12. Enable multi-writer only after all mandatory requirements pass and runbooks are ready.

## Hands-On Exercise

Design a file store with `CURRENT`, generation directories, manifests, data files, and a lock file. Write a qualification plan for two independent application hosts mounting a shared network share. Specify the OS, JVM, protocol/version, mount options, service identities, and failure domains that must be documented.

Implement Java 11 probes for basic visibility, `CREATE_NEW`, atomic replace, and `FileLock`. Run the lock holder on Host A and the lock contender on Host B; demonstrate that B cannot acquire the exclusive lock while A holds it. Run a writer on A and multiple readers on B to confirm B observes only complete old or new payloads. Measure elapsed time from write/close to visibility.

In a test environment, kill the writer between staging and publish, drop the network while holding a lock, then restore connectivity or fail over the storage server. Verify recovery, lock reclamation, generation, and checksums. Record pass/fail/unknown results for each contract item. If the provider fails a mandatory requirement, propose a single-writer service, a replicated per-host store, or another suitable storage API.
