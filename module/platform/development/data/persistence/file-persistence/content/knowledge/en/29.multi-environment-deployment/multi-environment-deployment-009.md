# Checking Capacity Quotas, Permissions, and Storage Mount Options

A Java application may run correctly on a developer workstation yet fail immediately upon deployment because the storage area is mounted differently than expected. A container may accidentally write to its writable layer instead of a persistent volume; a service account may be able to read a directory without being able to create or rename files; a filesystem may have total free space remaining while the user or project quota is exhausted; or a volume may be mounted read-only or lack support for atomic moves as required by the storage engine.

For file persistence, storage configuration checks must happen before the application accepts write requests. Validation must cover usable capacity, quotas and inodes, permissions of the exact process identity, the ability to execute real file operations, filesystem/volume identity, and mount options that affect semantics. Values such as `Files.isWritable()` or `FileStore.getUsableSpace()` are useful diagnostics, but they do not substitute for probing real operations and handling runtime errors.

This article explains how to design storage preflight across Java deployment environments: personal workstations, VMs, containers, Kubernetes, local filesystems, and network filesystems. We will build a validator using `Path`, `Files`, `FileStore`, and `FileChannel`, then combine it with quota monitoring, POSIX/ACL permissions, volume markers, mount options, readiness checks, and failure testing. The goal is to ensure the application writes to the intended configured storage area, with the right permissions, and with sufficient headroom for durable operations.

## 1. Why Must Storage Areas Be Checked at Startup?

A storage root is typically supplied via configuration such as `/var/lib/app-data`, `D:\app-data`, or a container mount path. The exact same path string can point to vastly different storage backends depending on the environment:

- A directory on a developer machine's local filesystem.
- A VM's virtual disk.
- A container's ephemeral writable layer.
- A persistent volume attached by an orchestration system.
- An NFS/SMB share mounted from another machine.
- A filesystem provided by FUSE or a storage gateway.

Identical path names do not mean identical semantics. One environment may support `ATOMIC_MOVE`, file locking, and `force()` as expected; another may reject atomic moves, exhibit different caching, or lack inter-process locking compatible with the application's protocol.

If startup checks only `Files.exists(root)` before serving requests, the application might:

- Create a new directory on the container layer when the real volume is unmounted.
- Write to a read-only filesystem.
- Hit a quota before physical disk space runs out.
- Fail to create temp files during safe replacement.
- Fail to atomically rename files within the same storage area.
- Fail to delete old files due to missing directory permissions.
- Fail to acquire locks, or allow multiple replicas to write to the same store.
- Lack enough space for compaction to retain inputs and outputs simultaneously.

Storage preflight catches checkable errors before accepting writes. It cannot guarantee space will never run out later, because quotas, free space, and permissions can change while the application runs. Runtime error handling and monitoring remain mandatory.

## 2. Defining a Per-Environment Storage Contract

Before writing a validator, define the storage contract. Code should never guess the intended volume from a default path.

A contract may include:

| Property | Example | Meaning |
|---|---|---|
| `storageRoot` | `/var/lib/orders` | Root data directory of the application. |
| `expectedVolumeId` | `orders-prod-data-v3` | Provisioning-created marker identifying the volume. |
| `expectedStoreTypes` | `ext4`, `xfs` | Filesystem types allowed in deployment. |
| `minimumUsableBytes` | 20 GiB | Minimum headroom required at startup. |
| `requiredOperations` | create, write, force, rename, delete | Operations needed by the storage engine. |
| `requireAtomicMove` | `true` | Safe replace requires atomic move within the same filesystem. |
| `requireFileLock` | `true` | Writer locking required per protocol. |
| `allowedSymlinkPolicy` | reject | Disallow storage root being an unexpected symlink. |
| `expectedAccess` | read/write/create/delete | Permissions needed by the service identity. |
| `backupRoot` | `/mnt/backup/orders` | Backup area in an independent failure domain. |

Actual values must come from managed deployment configuration. Never hardcode one filesystem type across all environments if dev, staging, and production are permitted to use different filesystem types.

### 2.1. Distinguishing Configuration from Runtime Observation

The validator should gather two sets of data:

- **Expected:** storage root, volume marker, filesystem type allowlist, minimum headroom, operation requirements.
- **Observed:** real path, `FileStore.name()`, `FileStore.type()`, read-only flag, total space, usable space, attribute views, and operation probe results.

Compare both sets to detect drift. Log both expected and observed values without exposing secrets or credentials. Never use `FileStore.name()` as the sole volume ID, as it can vary across OSes, providers, container runtimes, or mount methods.

## 3. Checking Usable Space and Quotas

Java NIO exposes space metrics via `FileStore`:

~~~java
FileStore store = Files.getFileStore(storageRoot);
long total = store.getTotalSpace();
long usable = store.getUsableSpace();
long unallocated = store.getUnallocatedSpace();
boolean readOnly = store.isReadOnly();
~~~

These three capacity values have distinct meanings:

| API | Practical meaning | Caveat |
|---|---|---|
| `getTotalSpace()` | Total filesystem size reported by the provider. | May reflect the entire volume rather than the application's dedicated quota. |
| `getUsableSpace()` | Space the provider reports as usable by this JVM. | May reflect permissions/quotas on some systems, but is not guaranteed to reflect all user/group/project/container quotas. |
| `getUnallocatedSpace()` | Unallocated filesystem space per the provider. | Not necessarily space the process is permitted to consume. |

Use `getUsableSpace()` as an initial headroom signal while monitoring quotas at the OS or storage platform level. Never derive remaining quota as `total - used` without knowing the quota scope.

### 3.1. Physical Free Space Does Not Equal Available Quota

A volume may have 100 GiB free while the user running the JVM has only 2 GiB of quota left. Similarly, a project directory may have a project quota, a container may have an `ephemeral-storage` limit, or a PVC may have its own cap. When writes exceed quota, operations fail with disk-full-like errors even though `getUsableSpace()` still reports plenty of bytes.

Quotas to consider:

- User quota: limits per UID/user.
- Group quota: limits per group/GID.
- Project/directory quota: limits per directory tree or project ID.
- Container ephemeral storage: limits on writable layers and runtime-accounted ephemeral folders.
- Persistent volume quota: limits enforced by the CSI/backend/storage platform.
- Network storage quota: limits enforced on the server or share.

Java NIO lacks a portable API to read all quota types. Use OS, container runtime, CSI driver, or storage platform telemetry/agents to track them. Record quota type, scope, and units to avoid apples-to-oranges comparisons.

### 3.2. Budgeting Headroom by Workload, Not Just Current Files

A file store can need significant temporary space during updates. For instance, compaction may keep input runs and output runs simultaneously; snapshots may write a new generation before publishing the manifest; backups may stage files prior to upload.

One budgeting formula:

\[
requiredHeadroom =
peakCompactionOutput +
snapshotStaging +
backupStaging +
journalGrowth +
recoveryReserve +
safetyReserve
\]

Components must be computed at maximum concurrency, accounting for shared usage. If snapshot and compaction can run simultaneously, do not size for individual job peaks while ignoring their combined concurrent peak.

Define:

- Minimum headroom required for the service to start.
- Warning threshold to throttle concurrency or emit alerts.
- Critical threshold to reject jobs generating large temporary data.
- Emergency reserve dedicated to journal recovery, manifests, and cleanup operations.

Never consume the emergency reserve for new writes. If storage lacks space to commit metadata or recover, the application can enter a hard-to-recover state.

### 3.3. Free Space Is a Point-in-Time Snapshot

Checking `getUsableSpace()` before writing does not eliminate races between check and write:

1. Process A observes 5 GiB free.
2. Process B writes 4 GiB.
3. Process A starts writing a 3 GiB output.
4. A's write fails midway.

This is TOCTOU (time-of-check to time-of-use). Use headroom checks for admission/concurrency decisions, while always handling `IOException`/`FileSystemException` during writes, forces, renames, or file creation. Never treat preflight as a space reservation.

### 3.4. Monitoring Inodes and File Counts

A filesystem can exhaust inodes before running out of bytes. This happens often when an application creates numerous small segment files, temp files, checkpoints, lock files, or backup chunks.

Java `FileStore` has no portable API to read remaining inodes. On Linux, track inodes via metrics systems or tools such as `df -i`; inode quotas must also be monitored separately. On Windows and other storage backends, use the corresponding volume/provider tools.

Also monitor:

- File count in the data directory.
- Temp/orphan file count.
- Uncleaned segment count.
- Generations pinned by readers.
- Files in the backup chain.
- File creation rate versus cleanup rate.

A system with plenty of bytes remaining but zero free inodes can still fail to create a manifest or temp file.

## 4. Checking Permissions Under the Actual Service Identity

Access permissions depend on the running process's user, groups, ACLs, mount options, and security policies. Testing under an administrator account and deploying under a different service account does not prove the application has sufficient permissions.

### 4.1. Required Directory Permissions

On POSIX filesystems:

| Permission | Effect |
|---|---|
| Read (`r`) on directory | Lists entry names in the directory. |
| Write (`w`) on directory | Creates, deletes, or renames directory entries when combined with needed permissions. |
| Execute/search (`x`) on directory | Traverses and accesses entries by name. |
| Read/write on data files | Reads or updates file contents. |

An application may be able to write to an existing file yet fail to create a temp file if write/execute on the directory is missing. Safe replacement also requires permission to rename and unlink old files. Hence, read/write access on existing files is not enough to prove a storage root is usable.

On Windows, permissions are governed by ACLs. The service identity needs appropriate create/write/rename/delete rights on directories and files. Never assume POSIX mode bits fully capture Windows ACLs.

### 4.2. Inspecting POSIX and ACL Attributes

You can check which attribute views the provider supports:

~~~java
FileStore store = Files.getFileStore(storageRoot);
boolean posix = store.supportsFileAttributeView("posix");
boolean acl = store.supportsFileAttributeView("acl");
~~~

If POSIX view is supported:

~~~java
Set<PosixFilePermission> permissions =
        Files.getPosixFilePermissions(storageRoot);
~~~

If ACL view is supported:

~~~java
AclFileAttributeView aclView =
        Files.getFileAttributeView(storageRoot, AclFileAttributeView.class);
if (aclView != null) {
    List<AclEntry> entries = aclView.getAcl();
}
~~~

These snippets only read permission metadata. They do not prove the process can execute every needed operation. ACLs may involve inheritance, deny entries, group memberships, or external policies that simple inspection does not fully capture.

### 4.3. Why `Files.isWritable()` Is Insufficient

`Files.isReadable()`, `Files.isWritable()`, and `Files.isExecutable()` are useful helpers, yet their results reflect only an access check at call time and can change right afterward. Nor do they exercise the storage engine's full sequence of operations.

For instance, `Files.isWritable(root)` may return `true`, yet:

- Quota is exhausted when creating a new file.
- The directory is remounted read-only after the check.
- ACLs forbid rename or delete.
- The provider rejects `ATOMIC_MOVE`.
- File locking does not obey required semantics.

Execute real operations in a controlled probe directory while still handling errors during normal runtime.

### 4.4. Never Use Overly Broad Permissions to Fix Errors

Do not solve permission failures by setting `777` on the entire data directory. Broad permissions increase the risk that other processes modify, replace, or delete data. Configure permissions for the service user/group:

- Data directories grant access only to the service identity and required operational groups.
- Newly created files inherit intended modes/ACLs.
- Backup credentials have only the permissions needed on backup targets.
- Never store executable files inside data areas.
- Prevent untrusted users from holding write access on parent directories.

Verify `umask`, group ownership, ACL inheritance, and `runAsUser`/`runAsGroup` in the deployment environment. If using `fsGroup`, verify that the CSI driver and volume apply group ownership/permissions as expected.

## 5. Probing Real File Operations

Storage preflight should exercise the exact operations the protocol requires. For a store using safe replace and journals, probes can include:

1. Create a new file inside the storage root.
2. Write bytes.
3. Call `FileChannel.force(true)`.
4. Rename the file within the same directory using `ATOMIC_MOVE` if required by protocol.
5. Read back contents after rename.
6. Delete the probe file.
7. Test lock capabilities if the application relies on `FileLock`.

Probes must use random names, never touch real data files, never write secrets, and clean up afterward. If cleanup fails, log the remaining probe path clearly so operations can handle it per policy.

### 5.1. Java Startup Validator

The example below uses Java 17. It requires the storage root to be pre-provisioned, checks read-only status/headroom, and exercises create/write/force/atomic move/read/delete inside that exact directory.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

record StorageReport(
        Path realRoot,
        String storeName,
        String storeType,
        long totalBytes,
        long usableBytes,
        boolean atomicMoveSupported) {}

final class StoragePreflight {
    static StorageReport validate(
            Path configuredRoot,
            long minimumUsableBytes,
            boolean requireAtomicMove) throws IOException {

        if (minimumUsableBytes < 0) {
            throw new IllegalArgumentException(
                    "minimumUsableBytes must be non-negative");
        }

        Path absoluteRoot = configuredRoot.toAbsolutePath().normalize();
        if (Files.isSymbolicLink(absoluteRoot)) {
            throw new IOException("Storage root must not be a symlink");
        }
        if (!Files.isDirectory(absoluteRoot, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Storage root is missing or is not a directory: " + absoluteRoot);
        }

        Path realRoot = absoluteRoot.toRealPath();
        FileStore store = Files.getFileStore(realRoot);
        if (store.isReadOnly()) {
            throw new IOException("Storage filesystem is read-only: " + realRoot);
        }

        long usableBytes = store.getUsableSpace();
        if (usableBytes < minimumUsableBytes) {
            throw new IOException(
                    "Insufficient usable space: " + usableBytes
                    + " bytes; required at least " + minimumUsableBytes);
        }

        boolean atomicMove = probeWriteForceMoveDelete(realRoot);
        if (requireAtomicMove && !atomicMove) {
            throw new IOException(
                    "Storage provider does not support required ATOMIC_MOVE");
        }

        return new StorageReport(
                realRoot,
                store.name(),
                store.type(),
                store.getTotalSpace(),
                usableBytes,
                atomicMove);
    }

    private static boolean probeWriteForceMoveDelete(Path root)
            throws IOException {
        Path source = Files.createTempFile(root, ".storage-probe-", ".tmp");
        Path target = root.resolve(source.getFileName() + ".renamed");

        try {
            try (FileChannel channel = FileChannel.open(
                    source, StandardOpenOption.WRITE)) {
                ByteBuffer bytes = ByteBuffer.wrap(
                        new byte[] {0x53, 0x54, 0x4F, 0x52, 0x45});
                while (bytes.hasRemaining()) {
                    int written = channel.write(bytes);
                    if (written <= 0) {
                        throw new IOException("Probe write made no progress");
                    }
                }
                channel.force(true);
            }

            try {
                Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException unsupported) {
                return false;
            }

            try (FileChannel channel = FileChannel.open(
                    target, StandardOpenOption.READ)) {
                ByteBuffer actual = ByteBuffer.allocate(5);
                while (actual.hasRemaining()) {
                    int count = channel.read(actual);
                    if (count <= 0) {
                        throw new IOException(
                                "Probe read ended before all bytes were returned");
                    }
                }
                byte[] expected = new byte[] {
                        0x53, 0x54, 0x4F, 0x52, 0x45
                };
                if (!java.util.Arrays.equals(actual.array(), expected)) {
                    throw new IOException("Probe read-back mismatch");
                }
            }
            return true;
        } finally {
            Files.deleteIfExists(source);
            Files.deleteIfExists(target);
        }
    }
}
~~~

This is a minimal probe, not absolute proof of power-loss durability. `force(true)` confirms the provider accepts the force request under current conditions; it does not prove controllers, hypervisors, network servers, or physical devices respect all write ordering. Java NIO also has no portable directory `fsync` across all providers.

The code intentionally avoids creating the storage root. This is deliberate: if the expected mount has not appeared, `Files.createDirectories()` could create the directory on a parent filesystem (such as a container writable layer), tricking the application into thinking it is writing to a persistent volume. Provision/mount first, verify volume identity, and only then create application-owned subdirectories.

`StorageReport` returns observed data; the higher configuration layer must compare `storeType` against the environment's allowlist and call `verifyVolumeMarker()` with the expected ID. Keeping policy in the caller allows the same validator to serve environments with different filesystem types.

In production, wrap cleanup so that if probe deletion fails, both the primary error and cleanup error are logged without masking the original error. Run probes under the application's actual UID/GID or Windows service account.

### 5.2. Checking Lock Capability

If the storage protocol uses `FileLock`, test acquiring a lock on a separate probe file:

~~~java
Path lockProbe = Files.createTempFile(realRoot, ".lock-probe-", ".tmp");
try {
    try (FileChannel channel = FileChannel.open(
            lockProbe,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        try (var lock = channel.tryLock()) {
            if (lock == null) {
                throw new IOException("Could not acquire storage probe lock");
            }
        }
    }
} finally {
    Files.deleteIfExists(lockProbe);
}
~~~

This probe proves only that the current process can lock a test file. It does not prove two processes on two nodes observe identical locking on a network filesystem. If deployment allows multiple writer processes, run multi-process/multi-node integration tests on the exact volume type and mount options. Nor does `FileLock` replace fencing tokens when leases exist or old workers can revive.

`FileLock` is typically advisory with provider/OS-dependent semantics. Two threads or channels within the same JVM can hit `OverlappingFileLockException` rather than blocking like two independent processes. A single-process probe thus tests only basic capability; ownership tests must open the same lock path from independent subprocesses and verify the second process cannot write while the first holds the lock.

### 5.3. Probes Must Be Bounded and Controlled

Do not run probes on every request. Once at startup plus lightweight periodic checks suffice. Use dedicated prefixes, limit concurrent probes, clean up after every run, and never delete files solely by prefix without verifying ownership. If multiple replicas share a volume, give probe files UUIDs to prevent collisions.

## 6. Identifying the Right Mount and Volume

One of the most dangerous deployment bugs occurs when a mount is missing while the mount point directory still exists. The application creates files there and runs normally; data resides on the parent filesystem and disappears when the container is replaced.

### 6.1. Inspecting the Filesystem Hosting the Storage Root

After resolving the storage root, call:

~~~java
Path realRoot = configuredRoot.toRealPath();
FileStore store = Files.getFileStore(realRoot);
System.out.println("root=" + realRoot);
System.out.println("storeName=" + store.name());
System.out.println("storeType=" + store.type());
System.out.println("readOnly=" + store.isReadOnly());
~~~

Record these values in startup diagnostics. Compare `store.type()` against the allowlist when deployment specifies an explicit contract. However, name and type are not always enough to distinguish two different volumes sharing the same filesystem type.

The earlier probe renames to a non-existent target. If the storage protocol replaces an existing manifest/pointer, separately test `ATOMIC_MOVE` with an existing target and `REPLACE_EXISTING` on the exact provider. Behavior when the target exists can be implementation-dependent; do not extrapolate from basic absent-target rename tests.

### 6.2. Using a Provisioning-Created Volume Marker

Place a static marker on the volume during provisioning, such as `.storage-volume-id` containing `orders-prod-data-v3`. The application reads and compares the marker against `expectedVolumeId` from configuration.

~~~java
static void verifyVolumeMarker(Path root, String expectedId)
        throws IOException {
    Path marker = root.resolve(".storage-volume-id");
    if (!Files.isRegularFile(marker, LinkOption.NOFOLLOW_LINKS)
            || Files.isSymbolicLink(marker)) {
        throw new IOException("Storage volume marker is missing or invalid");
    }

    if (Files.size(marker) > 256) {
        throw new IOException("Storage volume marker is unexpectedly large");
    }
    String actual = Files.readString(
            marker, java.nio.charset.StandardCharsets.UTF_8).trim();
    if (!expectedId.equals(actual)) {
        throw new IOException(
                "Unexpected storage volume: expected " + expectedId
                + " but found " + actual);
    }
}
~~~

The marker should be created by provisioning/administrators with restricted write permissions. The application must never auto-create the marker when missing, as that would turn a bad mount into a "valid" one. Markers identify logical volumes; combine them with mount configuration and `FileStore` checks for higher confidence.

### 6.3. Checking Paths and Symbolic Links

The storage root should live beneath a directory tree controlled by administrators. If the root or an ancestor can be replaced with a symlink by an untrusted user, an attacker could redirect writes elsewhere.

Principles:

- Normalize configured paths with `toAbsolutePath().normalize()`.
- Verify the root exists and is a directory per policy.
- Resolve the real path before use.
- Reject symlinks at the root when disallowed by contract.
- Never concatenate user input directly into file paths.
- When creating child files, verify paths remain beneath the real root.
- Restrict write permissions on parent directories.

`normalize()` resolves only `.` and `..` segments; it does not resolve symlinks. `toRealPath()` resolves filesystem links yet remains vulnerable to races if an attacker can mutate directories. Under threat models where attackers can write to parent directories, enforce secure directory permissions and consider `SecureDirectoryStream` where supported by the provider.

## 7. Mount Options Affecting File Persistence

Mount options can alter writability, security, performance, and filesystem semantics. They must be treated as part of the storage contract.

Java NIO offers no portable API to enumerate all mount options. Read them from deployment configuration or OS/storage platform tooling, and reconcile against the contract. `FileStore.name()` and `FileStore.type()` do not reveal options like `noexec`, `nosuid`, caching, or NFS lock settings.

### 7.1. Read-Only and Read-Write

- `ro`: read-only filesystem. The application cannot create journals, temp files, manifests, or lock files.
- `rw`: filesystem allows writes at the mount level; user/ACL permissions and quotas can still reject writes.

Never assume `rw` means the service account has write access. Nor should you rely solely on `FileStore.isReadOnly()`; run an operation probe.

### 7.2. Security Options for Data Areas

On Linux, for data-only volumes, options such as `nodev`, `nosuid`, and `noexec` reduce attack surface:

- `nodev`: do not interpret device nodes on the mount as devices.
- `nosuid`: ignore `setuid`/`setgid` bits during execution.
- `noexec`: disallow direct binary execution from that filesystem.

Enable only per application and platform policy. `noexec` suits data-only directories; if the application intentionally executes plugins or scripts from the volume, evaluate that design separately. Data files never need execute bits simply because Java traverses directories.

### 7.3. `atime` and Performance

`noatime`, `relatime`, and variants control access-time updates. They can reduce metadata writes during heavy reads. They do not replace `force()` and do not govern commit protocols. Choose based on workload and system policy; never use `atime` as proof a file was read or backed up.

### 7.4. `sync`/`async` and Write Durability

Some filesystems offer mount options controlling synchronous writes or caching. Never rely on `sync` as a substitute for `FileChannel.force()` or storage engine write ordering. `sync` can severely degrade throughput while actual semantics still depend on filesystem, kernel, server, and hardware.

Designs must explicitly force data/metadata per protocol. Mount options are an execution-environment variable to test, not a shortcut replacing durability design.

### 7.5. Network Filesystems

NFS, SMB, and filesystem gateways may involve:

- Client-side caching.
- Server-side write caches.
- Lock managers or version/configuration-dependent lock semantics.
- Atomic rename differing from local filesystems.
- Network latency and errors blocking syscalls.
- Server-enforced quotas.

Never assume `FileLock`, `ATOMIC_MOVE`, `force()`, or cross-client visibility match local ext4/XFS/NTFS semantics. Run multi-process tests on the exact server, protocol version, mount options, and failure scenarios. If the protocol cannot guarantee multi-writer safety, use a single-writer service or suitable storage backend.

## 8. Deploying in Containers and Kubernetes

In containers, distinguish writable layers, ephemeral volumes, and persistent volumes.

| Storage type | Lifecycle | Suitable for persistent data? |
|---|---|---|
| Container writable layer | Bound to container instance. | Should not be used for data needing to survive replacement/recreation. |
| `emptyDir` | Lives for Pod lifecycle; disk- or memory-backed. | Use only for rebuildable staging/caches, unless loss is contractually acceptable. |
| PersistentVolumeClaim | Managed by storage backend per volume lifecycle. | Suitable for data if semantics and access mode fit the protocol. |
| `hostPath` | Bound to a node path. | Use only with strict operational policy; tied to node and scheduling. |

### 8.1. Volume Configuration Example

A Pod can mount a PVC at the exact storage root:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
  containers:
    - name: file-store
      image: example/file-store:1.0
      securityContext:
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: data
          mountPath: /var/lib/file-store
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: file-store-data
~~~

This is an illustrative example. `fsGroup` and ownership changes depend on the CSI driver, volume type, and cluster policy. Verify effective permissions inside the container under the actual UID/GID. With `readOnlyRootFilesystem`, all directories the application writes to—data, temp, or logs—must be mounted separately or routed to managed destinations.

### 8.2. Detecting Missing Mounts

Never auto-create `/var/lib/file-store` when the PVC is unmounted. Provisioning should place the volume marker; startup validators must check the marker, `FileStore`, and operation probes. If the marker mismatches, the storage root is absent, or the mount is read-only, the application should fail startup/readiness per policy instead of silently falling back to the writable layer.

### 8.3. Access Modes Are Not Locking Protocols

PVC access modes like `ReadWriteOnce` or `ReadWriteMany` describe how a volume can be attached/mounted per platform semantics. They do not automatically ensure a single JVM writer. `ReadWriteOnce` usually restricts to a single node, not necessarily one process or Pod; multiple processes on the same node can still access concurrently.

`ReadWriteMany` allows multi-node read-write mounting when supported by the backend, yet does not prove file locks, atomic renames, or cache coherence meet the storage protocol. If multiple replicas share one data directory, require a tested writer ownership protocol or isolate each replica into its own storage root.

### 8.4. Ephemeral Storage and Staging

If using `emptyDir` for staging, Pod/node ephemeral storage limits can cause copies/compactions to fail before the persistent volume fills up. Track separately:

- Persistent volume usable space/quota.
- Container writable layer usage.
- `emptyDir` usage.
- Node ephemeral storage.
- Memory-backed volume usage when `emptyDir.medium: Memory`.

Never put journals or sole manifests on `emptyDir` if data must outlive Pod replacement.

## 9. Permissions and Mounts in Windows Environments

Java NIO hides some OS differences, yet does not unify permission models.

On Windows:

- Verify which account the service runs under.
- Verify ACLs on the storage root and parent directories.
- Grant Modify rights as appropriate for create/write/rename/delete.
- Confirm the volume/drive letter or mounted folder matches configuration.
- Ensure the volume is neither offline nor read-only.
- Do not rely on POSIX permission views if unsupported by the provider.

Interactive user drive mappings may not exist inside a Windows service session. Use volume paths or mounted folders configured for the service identity and test from the actual service process.

For network shares, verify the credentials/security context used by the service. A share accessible in Explorer under an interactive user does not prove the service account has access.

## 10. Startup Policy: Fail Fast, Degrade, or Read-Only?

Not all storage errors warrant the same response.

| Condition | Recommended behavior |
|---|---|
| Missing storage root or wrong volume marker | Fail startup; never create a fallback directory. |
| Read-only filesystem for a writable service | Fail readiness/startup. |
| Missing required create/write/rename/delete permissions | Fail startup. |
| Unsupported atomic move when required by protocol | Fail startup or select a configured, tested fallback protocol. |
| Headroom below safe minimum | Stop accepting new writes/jobs; alert and follow policy. |
| Headroom below emergency reserve | Reject space-growing jobs; protect journals/recovery. |
| Backup volume failure while data volume is healthy | May continue serving if backup policy allows, while alerting and limiting exposure. |
| Quota nearing exhaustion | Throttle concurrency/ingest or enter degraded state per policy. |

Readiness and liveness serve different purposes. Readiness should report unready when storage violates the write contract. Liveness should not fail continuously simply because disk is nearly full, as restart loops can worsen conditions without freeing space. Use alerts, admission control, and remediation for capacity pressure.

If the application supports read-only mode, enable it only with explicit semantics: no write paths, background compactions, or cleanups quietly mutate storage. Read-only mode must still verify read permissions, manifest integrity, and recovery state.

## 11. Periodic Checks While Running

Startup preflight cannot catch subsequent runtime changes. Mounts can remount read-only, quotas can shrink, volumes can fill, ACLs can change, or network shares can disconnect.

Monitor:

| Metric | Source | Purpose |
|---|---|---|
| Usable bytes | `FileStore.getUsableSpace()` | Provider-reported headroom. |
| Total bytes | `FileStore.getTotalSpace()` | Volume capacity context. |
| Quota bytes/inodes | OS/storage platform | Detect user/group/project/PVC limits. |
| Inodes free/used | OS metrics | Detect inode exhaustion. |
| Write/force errors | Application metrics/logs | Detect runtime failures. |
| Atomic move failures | Application metrics | Detect mount/provider drift. |
| Permission failures | Application logs | Detect ACL/identity drift. |
| Volume identity | Marker + `FileStore` | Detect wrong/replaced mounts. |
| Temp/orphan bytes | File inventory | Detect cleanup backlogs. |

Do not run heavy operation probes every few seconds. Poll cheap metrics periodically; controlled operation probes can run at startup or in an infrequent health check with unique temp names and cleanup.

### 11.1. Responding to `ENOSPC` or Quota Errors During Writes

When encountering out-of-space/quota errors:

1. Halt or throttle admission for workloads that allocate more files.
2. Preserve journals/manifests and emergency reserves needed for recovery.
3. Never delete current files or files referenced by readers/backups.
4. Classify the error: volume bytes, inodes, user/group/project quota, or ephemeral storage.
5. Log job ID, stage, relative path, requested bytes, and filesystem identity.
6. After operators free space or raise quotas, re-run validation before resuming.

Never delete old data files solely by age. Cleanup must obey manifest references, reader leases, backup catalogs, and retention policies.

## 12. Testing the Storage Contract in CI and Deployment

Unit tests on temporary directories verify Java logic but cannot simulate every filesystem and mount option. Use multiple layers:

### 12.1. Unit/Integration Tests on Local Filesystems

- Missing storage root: validator fails per policy.
- Root is a file instead of a directory: validator fails.
- Root is a symlink when policy rejects: validator fails.
- Usable space below minimum: validator fails.
- Read-only filesystem: validator fails.
- Create/write/force/rename/read/delete probe succeeds.
- `ATOMIC_MOVE` unsupported: fails if required.
- Probe files cleaned up on both success and failure.
- Missing or wrong volume marker: validator fails.

### 12.2. Tests Under the Actual Service Identity

Run tests under the same UID/GID or Windows service account as production:

- Missing create permission.
- Write permission on existing file without permission to create new files.
- Missing rename/delete permission.
- Unexpected ACL inheritance.
- Parent directory lacking traverse permission.
- `umask` or group ownership making new files unreadable by required processes.

Never run all permission tests as root/admin and declare the deployment valid.

### 12.3. Tests on Real Filesystems/Mounts

For each storage class/environment, test:

- `FileStore.type()` and volume marker.
- `isReadOnly()` and operation probes.
- `ATOMIC_MOVE` within the same directory.
- `FileLock` across two processes.
- Concurrent reader/writer and post-rename visibility.
- `force` latency and behavior during server/network drops.
- Quota bytes and inode exhaustion.
- Remounting read-only or revoking permissions mid-run.

If production uses NFS/SMB/CSI backends, include tests against those exact backend types and mount options. Laptop ext4 tests do not prove network volume semantics.

### 12.4. Container Deployment Tests

- Omit mount or attach wrong PVC: marker check must fail.
- Mount volume read-only: write probe must fail.
- Run under wrong UID/GID: permission test must fail.
- Replace Pod: data must survive on the persistent volume.
- Write staging to `emptyDir`: verify ephemeral limits independently.
- Two replicas mounting together: verify writer lock/ownership protocol.
- Swap volume: marker must detect the new volume identity.

## 13. Runbook When Storage Preflight Fails

When the application fails to start due to storage validation, gather:

1. Configured storage root and resolved real path.
2. Expected vs. actual volume marker.
3. `FileStore.name()`, `type()`, read-only flag.
4. Total/usable/unallocated bytes.
5. Process UID/GID or service account.
6. Required POSIX permissions or ACLs.
7. Results of each operation probe.
8. Quota bytes/inodes and ephemeral storage usage from the platform.
9. Mount options and volume access mode from deployment manifests.
10. Root error, exception class, and stage.

Troubleshooting by symptom:

| Symptom | First check |
|---|---|
| `AccessDeniedException` creating probe | Service identity, directory ACL/mode, read-only mount. |
| `FileSystemException: No space left` | Byte capacity, inodes, quota scope, and ephemeral limit. |
| `AtomicMoveNotSupportedException` | Are source/target on the same filesystem? Do provider and mount support it? |
| `OverlappingFileLockException` | Is another lock held in the same JVM or is lock lifecycle broken? |
| `tryLock()` returns `null` | Another process holds the lock or the provider cannot grant locks. |
| Marker mismatch | Wrong mount, wrong PVC, or replaced volume. |
| Slow force probe | Disk latency, network storage, hypervisor, and device health. |
| Fails only inside container | UID/GID, `fsGroup`, read-only root, mount path, and writable layer fallback. |

Never delete a lock file to release a lock; locks are managed by channels/OS. Never run broad `chmod`/`chown` without confirming the required service identity and permissions.

## 14. Common Mistakes

| Mistake | Why it is insufficient | Right approach |
|---|---|---|
| Checking only `Files.exists()` | Directory may sit on parent filesystem or container layer. | Check real path, `FileStore`, and volume marker. |
| Using only `Files.isWritable()` | Does not prove create/rename/delete/force. | Run operation probes under service identity. |
| Using `getTotalSpace()` as quota | Total volume is not the process quota. | Monitor user/group/project/container/PVC quotas. |
| Tracking only bytes | Inodes can exhaust before bytes. | Track inodes and file counts. |
| Auto-creating storage root when mount missing | Can write to ephemeral filesystem. | Provision mount beforehand and fail on bad marker. |
| Assuming `rw` means service can write | ACLs, UID/GID, and quotas can still block. | Probe real create/write/rename/delete. |
| Setting `777` to fix permissions | Exposes write/delete rights to unnecessary users. | Grant least privilege to service identity. |
| Treating PVC `ReadWriteOnce` as single-writer | Multiple processes on the same node can still access. | Use writer ownership/locking/fencing protocol. |
| Treating `ReadWriteMany` as guaranteed locks/atomic rename | Access modes do not specify full filesystem semantics. | Test on actual backend and mount options. |
| Using `sync` instead of `force()` | Does not replace commit protocols and hurts throughput. | Force in proper order and test durability. |
| Testing only on a laptop | Production filesystems can behave completely differently. | Run deployment tests per storage class. |
| Deleting old files when space runs low | Can delete current or referenced files. | Rely on manifests, leases, backup catalogs, and retention. |

## 15. Multi-Environment Deployment Checklist

- [ ] Storage root and expected volume identity are explicitly configured.
- [ ] Volumes are mounted/provisioned before the application starts.
- [ ] Startup never creates fallback roots when mounts are missing.
- [ ] Real paths and `FileStore` are recorded.
- [ ] Volume markers are created during provisioning and checked by the validator.
- [ ] Read-only state is detected.
- [ ] `getUsableSpace()` is compared against minimum headroom.
- [ ] User/group/project/PVC/container quotas are monitored separately.
- [ ] Inode usage and file counts are monitored.
- [ ] Headroom accounts for compaction, snapshots, backup staging, and recovery reserves.
- [ ] Service runs under the proper UID/GID or Windows service account.
- [ ] Directories have proper traverse/create/write/rename/delete permissions.
- [ ] POSIX permissions or ACLs are verified per provider.
- [ ] Operation probes test create/write/force/rename/read/delete.
- [ ] `ATOMIC_MOVE` is tested if required by the storage protocol.
- [ ] `FileLock` is tested; multi-process/multi-node tests run on real volumes.
- [ ] Symlinks and parent directories are protected per threat model.
- [ ] Mount options are reviewed for security and durability requirements.
- [ ] Container data resides on persistent volumes when required to survive Pod/container replacement.
- [ ] `emptyDir` and writable layers hold only rebuildable data or controlled staging.
- [ ] PVC access modes are not mistaken for writer locks.
- [ ] Readiness reflects the storage write contract; liveness avoids capacity-pressure restart loops.
- [ ] Runtime `ENOSPC`/quota/permission errors are handled and alerted.
- [ ] Tests run on production-representative filesystems, mount options, and service identities.

## Conclusion

Multi-environment storage verification must simultaneously validate capacity, quotas, inodes, process permissions, real file operations, volume identity, and mount semantics. `FileStore.getUsableSpace()` reveals part of headroom; it does not reliably represent all quotas. `Files.isWritable()` reflects a point-in-time access check; it does not prove the storage engine can create, force, rename, and delete.

Define a per-environment storage contract, mount volumes before startup, check markers and `FileStore`, and run safe probes under the actual service identity. Monitor quotas and inodes at runtime, reserve capacity for compaction/recovery, and test atomic moves/locking on the real production filesystem. If mounts are wrong, read-only, or lack mandatory permissions, fail readiness/startup rather than silently writing to an ephemeral filesystem. In doing so, the application accepts writes only when storage meets verified deployment requirements.
