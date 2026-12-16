# Testing Across Target Operating Systems and Filesystems

A Java program can invoke identical `Path`, `Files`, and `FileChannel` APIs on Windows, Linux, and macOS, yet that does not mean every operation shares identical semantics. Permissions, symbolic links, file locks, renames, deleting open files, atomic moves, metadata caching, `force`, and pathnames depend on the filesystem provider, operating system, mount options, and how volumes are provisioned.

Consequently, file persistence testing needs two layers: logic tests against the application's contract and integration tests on the actual supported operating systems and filesystems. Unit tests passing on a developer laptop do not prove the application behaves identically on NTFS, ext4, APFS, NFS, SMB, or container volumes. Conversely, avoid branching code solely by OS name when what really matters is whether the provider supports a capability.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file storage in Java via `Path`, `Files`, record formats, and directory organization. Cross-platform testing must verify atomic writes, `force`, inter-process locks, integrity controls, backups, recovery, and cleanup on the real deployment filesystems.

After this lesson, learners can:

- Distinguish Java API contracts from provider- and filesystem-dependent behavior.
- Design a test matrix covering OSes, filesystems, mounts, and runtimes.
- Probe `FileStore` and `FileAttributeView` capabilities.
- Test path syntax, case sensitivity, Unicode handling, and name limits.
- Verify symbolic links, POSIX/ACL permissions, and file identities.
- Test atomic moves, file locks, deleting open files, and `force`.
- Evaluate differences among local, network, removable, and container filesystems.
- Organize tests by capability rather than OS assumptions.
- Execute multi-process, crash, and recovery tests on target environments.
- Document support limits and verification evidence for every platform.

## 1. Same Java API does not mean identical filesystem semantics

Java NIO offers a unified API layer. `Path`, `Files`, `FileChannel`, and `FileStore` reduce dependence on native syntax, yet providers translate calls onto underlying filesystem and OS capabilities.

Observable differences include:

- Windows generally uses ACLs and sharing modes; Unix-like systems use owner/group/mode bits.
- Common Linux filesystems are typically case-sensitive; macOS and Windows volumes are often configured case-insensitive, though exceptions exist.
- Deleting an open file generally succeeds on Unix-like systems; Windows may reject it depending on sharing modes.
- Atomic moves are guaranteed only where supported by the provider and filesystem within required boundaries.
- File locks may be advisory and carry different semantics on network filesystems.
- Forcing file data does not automatically make directory entries durable across all platforms.

Never turn an observation from a personal machine into an assumption for all of production.

## 2. Four layers shaping behavior

When a test fails, identify which layer is responsible:

| Layer | Examples | How to verify |
| --- | --- | --- |
| Java API | `Path`, `Files.move`, `FileChannel.force` | Read contracts and exceptions |
| `FileSystemProvider` | Default provider, ZIP FS, custom providers | Inspect provider and capabilities |
| OS and filesystem | NTFS, ext4, APFS, XFS | Integration tests on real hosts/volumes |
| Deployment environment | ACLs, mount options, containers, networks, quotas | Test in production-like configurations |

Unit tests using Jimfs or ZIP filesystems help verify `Path` logic, yet prove nothing about NTFS or ext4 behavior. Test doubles verify application logic; integration tests verify real semantics.

## 3. Capture the test's real environment

Every test run should record:

- Java runtime and version.
- OS name, version, and architecture.
- `FileSystemProvider` class.
- `FileStore` name and type.
- Root or mount point used.
- Supported attribute views.
- Container/VM vs. bare metal.
- Local, network, removable, or memory-backed storage.
- Mount options and quotas where known.

Do not record only OS name. Two Linux machines can use different filesystems, mount options, and storage stacks; even two volumes on the same host can exhibit different semantics.

Example diagnostic probe:

    Path root = testRoot.toAbsolutePath().normalize();
    FileStore store = Files.getFileStore(root);

    System.out.println(root.getFileSystem().provider().getClass().getName());
    System.out.println(store.name());
    System.out.println(store.type());
    System.out.println(store.supportsFileAttributeView("posix"));
    System.out.println(store.supportsFileAttributeView("acl"));

This data aids test reporting rather than serving as an exhaustive capability check. Individual capabilities must be verified through their APIs and may still depend on active permissions.

## 4. Test by capability rather than OS name alone

Avoid writing:

    if (osName.contains("Windows")) {
        assumeNoAtomicMove();
    }

An OS name does not prove whether a specific volume supports an operation. Instead:

- Check `supportsFileAttributeView` when POSIX or ACL views are needed.
- Attempt symlink creation inside a sandbox and handle `UnsupportedOperationException`/`IOException`.
- Test atomic move on the same filesystem and classify `AtomicMoveNotSupportedException`.
- Check whether the provider supports `SecureDirectoryStream`.
- Run integration tests for file locks and `force` on the target volume.

Capability detection does not replace behavioral tests. For example, `supportsFileAttributeView("posix")` indicates only that the provider exposes the view; setting permissions can still fail due to privileges or policy.

## 5. Path syntax and path identity

Never concatenate paths as raw strings:

    String fileName = root.toString() + "/" + childName;

Use `Path.resolve()`:

    Path file = root.resolve(childName);

Separators, drive letters, UNC paths, roots, and normalization rules vary across providers. `Path` is bound to a provider; do not convert to `String` and split on slashes manually.

`Path.normalize()` resolves `.` and `..` lexically. It does not resolve symbolic links and does not prove a path resides under a real root. When verifying identity, use appropriate `Path`/`Files` APIs instead of naive string comparisons.

## 6. Case sensitivity and filenames

Case sensitivity cannot be safely inferred from OS name alone:

- `ext4` and most Linux filesystems are typically case-sensitive.
- NTFS preserves case while defaulting to case-insensitive in many setups, yet per-directory case sensitivity can be enabled.
- APFS volumes can be formatted either case-sensitive or case-insensitive.
- Network shares may enforce server-side semantics.

If a storage format uses IDs as filenames, restrict them to a stable alphabet and never rely solely on case differences. For instance, `Record-A` and `record-a` are distinct files on one volume yet collide on another.

Run probes only inside an isolated test directory:

    Path upper = testRoot.resolve("CaseProbe");
    Path lower = testRoot.resolve("caseprobe");
    Files.createFile(upper);
    boolean lowerResolves = Files.exists(lower);

This reports only the volume's behavior at test time. Never use runtime probes to alter naming policies of a live store.

## 7. Unicode normalization and filenames

Two Unicode strings can render identically while using distinct code-point sequences. Filesystems or network servers may normalize, compare, or persist names under proprietary rules.

Never use raw user-supplied filenames as durable identities. Instead:

- Normalize identifiers at the application layer under a fixed policy.
- Encode IDs into a filename-safe representation.
- Store display names inside metadata rather than paths.
- Test names containing diacritics, combining marks, emojis, and non-BMP characters if supported by the product.
- Never assume on-disk byte representations of filenames match across OSes.

## 8. Path lengths and name limits

Limits on component lengths, total path lengths, file counts per directory, and subdirectory counts vary across filesystems and OS configurations. Windows has multiple long-path modes; network shares and external tools impose their own limits.

Design guidelines:

- Keep filenames short with clear upper bounds.
- Shard directories by hash/ID when directories hold high file counts.
- Avoid packing lengthy metadata into filenames.
- Test paths near the actual limits of supported environments.
- Handle `IOException` cleanly rather than hardcoding one universal byte threshold across all filesystems.

## 9. Symbolic links and link traversal

`Files.exists(path)` follows symbolic links by default. On a dangling symlink, `exists()` may return `false` even though the directory entry exists. Pass `NOFOLLOW_LINKS` when inspecting the link itself:

    boolean entryExists = Files.exists(
        path, LinkOption.NOFOLLOW_LINKS
    );
    boolean symbolic = Files.isSymbolicLink(path);

`Files.walkFileTree()` does not follow symbolic links unless `FOLLOW_LINKS` is passed. Still, that does not eliminate TOCTOU: an entry can be swapped after checking.

Tests should cover:

- Valid symlinks inside the storage root.
- Dangling symlinks.
- Symlinks escaping outside the root.
- Cyclic symlinks.
- Directories replaced by symlinks between inventory and open.
- Providers lacking symbolic link support.

If untrusted users can mutate the storage root concurrently, lock down directory permissions or use safe directory-relative operations where supported by the provider.

## 10. File attributes and file identity

`BasicFileAttributes` exposes size, timestamps, file type, and `fileKey`. `fileKey` may be `null` or carry differing semantics across providers.

Never use `lastModifiedTime` as a sole version identifier. Timestamps may have coarse granularity, shift on copy/restore, or be altered externally.

For file generations, rely on immutable IDs in manifests and content checksums. `fileKey` can supplement detection of a path swapped to a different file object on supporting providers, yet is not a universally portable identity.

## 11. POSIX permissions and Windows ACLs

POSIX models access via owner, group, and read/write/execute bits. Windows uses ACLs, tokens, and inheritance. Identical Java calls may lack views on certain providers.

Probe capabilities:

    FileStore store = Files.getFileStore(directory);
    boolean hasPosix = store.supportsFileAttributeView("posix");
    boolean hasAcl = store.supportsFileAttributeView("acl");

When using `PosixFileAttributeView` or `AclFileAttributeView`, verify view availability first and handle `null`/unsupported cleanly. Never assume `setReadable(false)` builds an accurate ACL or simulates all effective permissions.

Run permission tests under accounts equivalent to the production service account. Root/Administrator accounts bypass constraints that restrict normal service accounts.

## 12. Directory permissions differ from file permissions

On POSIX, reading a file requires read permission on the file plus search/execute permission on parent directories. Creating or deleting directory entries depends on appropriate parent-directory permissions. Windows ACLs evaluate permissions based on inheritance and object type.

Test separately:

- File readable, yet parent directory lacks traverse permission.
- File lacks write permission.
- Directory disallows creating files.
- Directory allows creating files, yet disallows deleting/renaming.
- ACL modified while the process is running.

Never collapse all scenarios into a single read-only test.

## 13. Creating new files and CREATE_NEW

`CREATE_NEW` requires creating a fresh file and fails if the path exists. It is effective for preventing generation-name collisions:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writeFully(channel, payload);
        channel.force(true);
    }

Test on the target provider:

- Two processes concurrently creating the same path.
- File already exists.
- Parent directory missing.
- Parent directory read-only.
- Symlink already exists at target.
- Name collision caused by case insensitivity.

At most one creator succeeds per the provider's `CREATE_NEW` semantics. After failure, verify no partial file is mistaken for a valid generation.

## 14. Rename, replace, and ATOMIC_MOVE

`Files.move()` can publish new files. `ATOMIC_MOVE` requests an atomic filesystem move or throws `AtomicMoveNotSupportedException`. Never assume every filesystem supports it.

When `ATOMIC_MOVE` is requested, other options may be ignored; if the target exists, replacing vs. failing can be provider-dependent. Thus, tests and protocols should prefer unique destination names or a pointer file with verified replacement rules.

Test:

- Source and target on the same `FileStore`.
- Target does not exist.
- Target already exists.
- Source and target on separate filesystems.
- Atomic move unsupported.
- Process crash before/after move.
- Directory metadata after move.

Never fall back to copy-then-delete while still claiming atomicity. If a fallback is needed, build an explicit transaction/generation protocol.

## 15. Cross-filesystem moves

Moving across two `FileStore`s cannot generally be guaranteed atomic. Providers may throw `IOException` or require a copy/delete approach.

When transferring data across volumes:

1. Copy to staging on the destination volume.
2. Verify size and checksum.
3. Force destination data per contract.
4. Publish destination metadata/pointer.
5. Retire source only after destination commits.

This is copy-verify-publish, not an atomic cross-filesystem rename. Tests must inject crashes at each stage and prove the source remains intact until destination commit.

## 16. Open files: delete and rename differ across OSes

On Unix-like systems, unlinking an open file removes the directory entry while processes holding open descriptors continue reading/writing that file object. On Windows, delete or rename may fail depending on sharing modes when another handle stays open.

Never depend on this difference for correctness. Use generation pins/leases to protect readers; close channels/mappings before cleanup; test behavior on every target OS.

With `MappedByteBuffer`, closing the `FileChannel` does not guarantee immediate unmapping. Live mappings can hold resources or block deletes/renames on some platforms. Never rely on `System.gc()` for timely mapping release.

## 17. File locks and process coordination

`FileChannel.lock()` exposes file locking whose semantics depend on OS/provider:

- File locks are often advisory on many systems.
- Locks are tracked per JVM; two threads in one JVM can hit `OverlappingFileLockException` instead of blocking like a mutex.
- Non-conforming processes ignoring the protocol can still mutate the file.
- Network filesystems can impose distinct limits or lock behaviors compared to local filesystems.
- Deleting and recreating a lock file can leave processes locking different underlying file objects.

Maintain one stable lock file and one unified protocol across all processes. Never delete a lock file to "unlock" it. Test using two separate JVMs rather than just two threads.

## 18. Testing FileLock across multiple processes

An integration test should:

1. Create the store and lock file inside a temp root.
2. Launch Process A, acquire an exclusive lock, and hold it for a controlled window.
3. Launch Process B and attempt to acquire the same lock.
4. Verify B blocks or receives the designed API/policy outcome.
5. Let A exit or close its channel.
6. Verify B proceeds.
7. Repeat when A is terminated abnormally.

Use `ProcessBuilder` to launch separate JVMs and enforce test timeouts. Never rely on fixed `Thread.sleep()` calls as synchronization proof; use pipes, localhost test sockets, or timed marker files/conditions to confirm exact process states.

## 19. FileChannel.force and durability

`FileChannel.force(false)` requests flushing modified file contents; `force(true)` requests flushing both contents and metadata per API/provider semantics. Local storage offers stronger API contracts; on non-local storage, Java does not guarantee equivalent durability.

Forcing a file does not automatically sync directory entries created by create, rename, or delete. Java provides no guaranteed portable API for directory `fsync` across all providers.

Tests must distinguish:

- Write succeeded, not yet forced.
- Force succeeded.
- Force failed.
- Close failed.
- Move/publish succeeded, yet directory metadata not synced per protocol.
- Process crash vs. power-loss simulation where supported by the environment.

Never infer power-loss durability from process-kill tests alone. Kernel and device caches can keep flushing after process death.

## 20. Atomicity and durability are separate properties

Atomic move addresses whether pathname observers see old or new state across a publish step. Durability addresses whether committed state survives crashes or power loss.

An operation can be atomic to running processes while its directory update is not yet power-loss durable. Conversely, forcing file data does not make pointer replacement atomic.

Tests need separate assertions for:

- Never observing partial target files.
- Manifest/`CURRENT` pointing strictly to validated generations.
- Recovery choosing a valid generation after restart.
- Claimed durability matching verified filesystem semantics.

## 21. Local filesystems vs. network filesystems

Local filesystems generally differ in latency, caching, and lock behavior from NFS/SMB or object-backed mounts.

Network filesystems can exhibit:

- Metadata and attribute caches.
- Network partitions or server failovers.
- Lock leases and recovery after client restarts.
- Stale views across clients.
- Variable latency.
- Rename and close-to-open semantics different from local storage.

Never assume `Files.exists()` on Client B immediately reflects an action just completed on Client A. If multi-client consistency is required, verify server/mount contracts and use protocols with explicit fencing/versioning.

## 22. Containers, overlay filesystems, and ephemeral storage

Containers may run on overlay filesystems, bind mounts, named volumes, or orchestrator-provisioned volumes. Each varies in durability and performance:

- Writable container layers can be lost when containers are replaced.
- Overlay copy-up can alter write/rename performance characteristics.
- Bind mounts inherit host filesystem semantics.
- Ephemeral volumes can vanish with pods/containers.
- `tmpfs` resides in RAM and vanishes when hosts/containers stop.
- Persistent volumes may be network-attached storage with distinct lock/`force` semantics.

Container tests must document volume types and lifecycles. Never conclude data is durable merely because `Files.write()` succeeded inside a container.

## 23. Removable media, cloud mounts, and special filesystems

USB/removable media can disconnect mid-write. Cloud-sync folders can upload asynchronously or generate conflict files. Special FUSE/custom providers may lack complete lock, atomic move, or attribute support.

If the product supports these environments:

- Test disconnect/unmount mid-read/write.
- Test reconnect and recovery.
- Verify files are never declared durable merely because a client cache accepted bytes.
- Test conflicts when multiple clients edit the same path.
- Document unsupported capabilities explicitly.

If unsupported, fail fast or reject the configuration rather than silently degrading durability.

## 24. Sparse files, hard links, and allocation semantics

Some filesystems support sparse files, hard links, copy-on-write, or transparent compression; other providers omit or implement them differently.

Never infer physical disk usage from `Files.size()`, which generally reports logical size. Never assume file copies create independent physical blocks or that backups/restores preserve hard links.

If formats or capacity planning rely on sparse allocation or hard links:

- Probe exact capabilities.
- Measure physical usage with OS tools.
- Test copy, backup, and restore.
- Verify modifying one link never corrupts another link's data.
- Provide safe fallbacks when providers lack support.

## 25. Testing capacity and quotas per FileStore

`FileStore.getUsableSpace()` and `getTotalSpace()` offer point-in-time estimates. They do not reserve space and may omit user/project quotas or metadata capacity.

Test:

- Data block exhaustion.
- Inode/metadata exhaustion.
- User or project quotas.
- Read-only volumes.
- Temp directory and target sitting on distinct `FileStore` instances.
- Free space dropping between preflight checks and writes.

Never fill production disks. Use isolated volumes/VMs/quotas and document test bounds.

## 26. Testing path separators and root types

Paths can take many forms:

- Unix absolute paths rooted at `/`.
- Windows drive paths.
- UNC paths.
- Relative paths.
- Provider-specific URI paths.

Never validate containment via string prefix matching, since `/data/store2` starts with `/data/store` as a string without lying inside that directory. Use `Path.normalize()`, `Path.startsWith()` on matching providers, and check real paths/symlinks per threat model.

Tests should cover:

- Relative paths containing `.` and `..`.
- Different Windows drives.
- UNC paths.
- Root paths and empty paths.
- Mixed separators.
- Path components containing symlinks.
- Case/Unicode collisions.

## 27. Testing atomic replace on the destination filesystem

Do not test `ATOMIC_MOVE` only on the system temp directory and assume the production data volume supports it. The temp directory and store often sit on separate filesystems.

Tests must place staging and target inside the exact destination directory or `FileStore`. Verify:

- Writer A publishes a new generation.
- Readers observe the manifest/pointer per protocol.
- Crashes injected before and after commit points.
- Old target never lost before new target validates.
- Unsupported atomic move handled cleanly.
- Restart recovery never picks temp files.

If production uses network shares or persistent volumes, run contract tests on that exact volume class.

## 28. Testing metadata caching and visibility

On certain network filesystems, metadata caching can delay visibility of changes to other clients. Multi-client test:

1. Client A creates and publishes a generation.
2. Client B reads `CURRENT`/manifest.
3. Client A replaces the generation per protocol.
4. Client B reopens and checks the version.
5. Check for stale reads, cache invalidation, and fencing.

If the protocol requires immediate visibility that the filesystem cannot provide, redesign or place authoritative metadata in a system offering the required consistency.

## 29. Capability-based tests with JUnit

JUnit 5 example testing POSIX views when supported by the provider:

    @Test
    void posixPermissionsWhenSupported() throws Exception {
        Path file = Files.createTempFile(testRoot, "perm-", ".bin");
        FileStore store = Files.getFileStore(file);

        Assumptions.assumeTrue(
            store.supportsFileAttributeView("posix"),
            "Filesystem does not support POSIX attributes"
        );

        PosixFileAttributeView view = Files.getFileAttributeView(
            file, PosixFileAttributeView.class,
            LinkOption.NOFOLLOW_LINKS
        );
        Assertions.assertNotNull(view);
    }

This checks only capability and view presence. To test effective permissions, run read/write operations under an appropriate account. Never report assumptions as passing tests; reports must distinguish skipped from passed.

## 30. Conditional symlink tests

    @Test
    void symbolicLinkBehaviorWhenSupported() throws Exception {
        Path target = Files.createFile(testRoot.resolve("target.bin"));
        Path link = testRoot.resolve("link.bin");

        try {
            Files.createSymbolicLink(link, target.getFileName());
        } catch (UnsupportedOperationException | IOException e) {
            Assumptions.assumeTrue(
                false, "Symlinks unavailable on runner: " + e
            );
            return;
        }

        Assertions.assertTrue(Files.isSymbolicLink(link));
        Assertions.assertTrue(Files.exists(link));
        Assertions.assertTrue(Files.exists(
            link, LinkOption.NOFOLLOW_LINKS
        ));
    }

In real tests, separate lack of symlink permissions from unsupported providers. Never convert every `IOException` into a skip when the error could indicate an application bug or broken CI setup.

## 31. Treating lock, atomic move, and force tests as integration contracts

Test doubles simulate exceptions without proving kernel and filesystem behavior. For critical capabilities, write contract tests on target environments:

- Two JVMs locking the same lock file.
- `ATOMIC_MOVE` inside the store's real directory.
- `FileChannel.force` on a real volume.
- Delete/rename while handles stay open.
- ACLs/modes under the service account.
- Crash/restart with manifest and WAL.

Power-loss durability requires an environment capable of storage-stack fault testing; process termination verifies only process crashes.

## 32. Organizing test suites by tier

| Tier | Scope | Cadence |
| --- | --- | --- |
| Unit | `Path` logic, parsers, error mapping, state machines | Every commit |
| Provider contract | Capabilities and API behavior on chosen providers | Every commit or nightly |
| OS integration | Permissions, locks, atomic moves, deletes, `force` | OS-specific runners |
| Network/volume integration | NFS/SMB/container/persistent volumes | Nightly or pre-release |
| Crash/recovery | Halting processes at commit boundaries and restarting | Nightly/release |
| Operational drill | Backups/restores and simulated production incidents | Scheduled operations |

Keep unit tests fast and deterministic. Offload tests requiring admin privileges, quotas, or special volumes to dedicated runners.

## 33. Target OS and filesystem matrix

Sample matrix for a multi-environment product:

| OS/runtime | Filesystem/volume | Focus |
| --- | --- | --- |
| Windows Server | NTFS | ACLs, sharing modes, open-file rename/delete, long paths |
| Linux | `ext4` or `XFS` | POSIX modes, directory sync, locks, inodes/space |
| macOS | APFS | Case modes, Unicode behavior, atomic replace |
| Linux VM/container | OverlayFS + bind/persistent volume | Copy-up, ephemeral layers, volume lifecycles |
| Linux/Windows clients | NFS or SMB | Locks, metadata caches, reconnects, stale views |
| Test runtime | ZIP FS / custom provider | Path/provider logic; never replaces OS integration |

This matrix is illustrative, not a claim that every configuration is supported. Target the exact OS versions, filesystems, mount options, and Java runtimes in the product's support policy.

## 34. Running tests on real runners

CI should provide suitable runners or jobs:

- Windows runner under an unprivileged service account.
- Linux runner on supported local filesystems.
- macOS runner if shipping for macOS.
- Dedicated runner/volume for NFS, SMB, or persistent volumes.
- Container tests using production-matched volume types.

Record provider, `FileStore`, filesystem type, and capabilities in test artifacts. If a job skips because a runner lacks ACL or symlink support, reports must display `skipped` with reasons rather than counting skips as verified.

You do not need the entire matrix on every commit. Split into frequent smoke tests, nightly contract tests, and pre-release recovery tests; ensure every documented supported environment has a verification cadence.

## 35. Property tests and repeated runs

Some bugs surface only after many create, rename, crash, and cleanup cycles. Use repeated or property-based tests:

- Generate generations with varied names and increasing manifest versions.
- Interleave reads, writes, replacements, and cleanup.
- Inject faults across write/publish steps.
- Restart processes and run recovery.
- Verify `CURRENT` always points to checksum-valid files.
- Verify active files are never deleted.
- Verify unreferenced files are eventually reclaimed.

Save random seeds to reproduce failures. Enforce timeouts and file/disk bounds so tests never exhaust runner capacity.

## 36. Cleanup and teardown per OS

Teardown also behaves differently across OSes:

- Windows may reject deleting files with open handles.
- Unix-like systems allow unlinking open files while removing their directory entries.
- Symlinks may be mistakenly followed if cleanup lacks a `NOFOLLOW` policy.
- Network mounts can return transient errors or stale metadata.

Close managed channels, streams, `FileLock`s, and mappings before cleanup. Because legacy `MappedByteBuffer` APIs lack portable deterministic unmapping, avoid keeping mappings alive when deleting files and document runtime constraints.

Never write recursive teardown targeting unverified paths. Each test must delete strictly the sandbox root it created.

## 37. Reporting failures by capability and environment

A solid test report records:

- Test ID and operation.
- OS/runtime/provider/`FileStore`.
- Expected capability vs. observed capability.
- Sanitized path/relative path free of sensitive details.
- Exception type and cause chain.
- File/manifest state before and after failure.
- Whether the test passed, failed, or skipped.
- Whether observed behavior falls outside the support policy.

Never log secrets or full file payloads. When a test fails on only one provider, retain minimal reproduction artifacts and classify the cause as an application bug, provider limitation, or environment misconfiguration.

## 38. Defining the support policy

The product should publish:

- Supported OSes and versions.
- Supported filesystems/volumes.
- Required capabilities: atomic move, locks, `force`, attributes, symbolic links if needed.
- Which network filesystems are supported or unsupported.
- Policies for container volumes and ephemeral storage.
- Verified path/name/size limits.
- Committed durability levels.

If an environment lacks a mandatory capability, fail fast with a clear error or use a designed, tested fallback. Never silently downgrade atomicity/durability while maintaining the same user-facing promises.

## 39. Cross-platform testing checklist

- [ ] Record OS, JDK, provider, `FileStore`, and mount/volume type.
- [ ] Separate API contract tests from OS/filesystem integration tests.
- [ ] Probe capabilities rather than inferring from OS name alone.
- [ ] Test path syntax, case sensitivity, Unicode, and path lengths.
- [ ] Test symbolic links, dangling links, and traversal.
- [ ] Test POSIX attributes and Windows ACLs under a service account.
- [ ] Test `CREATE_NEW` and concurrent creation.
- [ ] Test atomic move on the real target `FileStore`.
- [ ] Test cross-filesystem moves and fallback protocols.
- [ ] Test file locks across multiple JVMs.
- [ ] Test delete/rename while files or mappings remain open.
- [ ] Test `force`, `close`, and crash recovery.
- [ ] Test network metadata caching and reconnects if supported.
- [ ] Test container/ephemeral/persistent volume lifecycles.
- [ ] Test quotas, free-space races, and metadata exhaustion.
- [ ] Test safe cleanup/teardown on each OS.
- [ ] Distinguish `PASS`, `FAIL`, and `SKIPPED`.
- [ ] Archive evidence and update support policies whenever environments change.

Testing across target operating systems and filesystems must verify the true semantics of the providers and volumes the application will run on. Separate logic unit tests from integration tests for permissions, locks, atomic moves, `force`, deletes, and recovery; check capabilities before running conditional tests; and execute matrices across all claimed supported environments. Armed with per-OS/filesystem evidence, engineering teams can make clear durability and compatibility commitments instead of relying on assumptions from a single developer workstation.
