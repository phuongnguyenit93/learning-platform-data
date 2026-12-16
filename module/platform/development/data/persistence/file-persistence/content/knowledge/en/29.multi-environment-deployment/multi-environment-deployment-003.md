# Evaluating File Behavior Differences Between Windows and Linux

A file store written in Java can run smoothly on a developer machine yet fail when deployed to another operating system. The root cause usually lies not in file read or write syntax, but in filesystem semantics: whether filenames are case-sensitive, whether permissions are expressed as POSIX modes or Windows ACLs, whether an open file can be deleted, whether rename atomically replaces the destination, whether locks are shared across processes, and whether directory metadata is durably flushed after a crash.

Windows and Linux should not be treated as two fixed filesystems. Windows commonly uses NTFS or ReFS; Linux may use ext4, XFS, Btrfs, tmpfs, or NFS. A Java application also runs through a `FileSystem` provider, JDK version, mount options, container volumes, and possibly SMB/NFS. Therefore, the design must separate portable components from capabilities that must be verified in the deployment environment.

The goal is to preserve file persistence invariants across every supported environment: data is not unintentionally overwritten, commits can recover after a crash, processes coordinate locks properly, paths cannot escape the storage root, and the application reports clear errors when a filesystem fails to meet the durability contract.

## Overview

| Topic | Common on Windows | Common on Linux | Implication for Java file store |
|---|---|---|---|
| Case sensitivity | NTFS is typically case-preserving and case-insensitive by default; per-directory case sensitivity can be enabled | ext4/XFS are typically case-sensitive | Do not create two names differing only by case |
| Path syntax | Drive letters, UNC, backslashes, device names, and reserved names | Single `/` root; `/` is separator, backslash is typically a filename character | Use `Path`, avoid string path concatenation |
| Permissions | ACLs and inheritance | owner/group/mode, ACLs, and umask | Do not assume POSIX attributes exist on Windows |
| Deleting open files | Often blocked if handle does not allow delete sharing | Can unlink name while handle remains open | Close channels before cleanup; test separately |
| Rename/replace | May fail due to sharing modes, antivirus, or open target | Same-filesystem rename typically replaces name atomically | Use `ATOMIC_MOVE` and test the provider |
| Locking | File locks via provider/OS; sharing modes depend on implementation | `fcntl`/`flock` and advisory semantics depend on provider | All processes must follow the same protocol |
| Directory durability | Java has no portable API to flush directory entries | Directories can be fsynced via native/file channel depending on provider | Distinguish forcing a file from forcing its name in a directory |
| Symlinks | Symlinks, junctions, reparse points | Symlinks, bind mounts, hard links | `NOFOLLOW_LINKS` does not detect every alias |
| Timestamps | NTFS often has high resolution; APIs may round | Resolution depends on filesystem/mount | Do not use `mtime` as the source of truth |
| Watch service | Typically based on Windows directory notifications | Typically based on `inotify` | Events can coalesce or drop; rescan needed |

The rows above are common tendencies, not guarantees for every filesystem. Verify on the exact JDK, filesystem, and mount options that will run in production.

## Paths, Separators, and Path Representation

Windows commonly has paths such as:

~~~text
C:\app\data\store\CURRENT
\\server\share\app-data\store\CURRENT
~~~

Linux commonly uses:

~~~text
/var/lib/app/store/CURRENT
~~~

A `Path` belongs to a `FileSystem` provider. `Path.of` uses the JVM's default provider; separators and root interpretation depend on that provider. Do not concatenate paths using `root + slash + name`, and do not manually replace backslashes with forward slashes.

~~~java
Path root = Path.of(configuredRoot);
Path manifest = root.resolve("manifests").resolve("CURRENT");
~~~

This snippet preserves provider-specific path resolution. However, if names originate from untrusted input, they must still be validated before calling `resolve`.

### Absolute and Relative Paths

On Windows, absolute paths may contain drive letters (`C:\...`), UNC paths (`\\server\share\...`), or drive-relative root forms. On Linux, absolute paths typically begin with `/`. A string with colons or backslashes can be interpreted differently across providers.

If an API only needs an ID or child filename, do not accept an arbitrary path. Validate the ID against an allowlist and construct the name yourself:

~~~java
static Path recordPath(Path storageRoot, String recordId) throws IOException {
    if (recordId == null
            || !recordId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IOException("Invalid Record ID");
    }
    Path root = storageRoot.toRealPath();
    return root.resolve("records")
        .resolve("record-" + recordId + ".dat");
}
~~~

If multi-level relative paths are genuinely needed, parse using the target provider, reject absolute/rooted paths, reject `.` and `..`, normalize, and then verify `startsWith(root)`. Syntactic checks do not protect against symlinks in parent directories; when directories can be modified concurrently, operate relative to a directory handle or protect directory permissions.

Do not use `String.startsWith` for containment checks. For example, `/srv/data-evil` shares a character prefix with `/srv/data` without being a subdirectory of it. Use `Path.startsWith` on the same provider.

## Case Sensitivity and Filename Collisions

NTFS generally preserves filename casing while performing case-insensitive comparisons by default. Linux on ext4/XFS is generally case-sensitive: `Record.dat` and `record.dat` are two distinct names. Windows can enable per-directory case sensitivity; Linux also has filesystems or sharing layers that differ from the default.

Consequences:

- Two distinct files on Linux can collide when backed up/restored to Windows.
- A catalog may contain two distinct keys while the target filesystem allows only one entry.
- A file created with an uppercase name may be opened via a lowercase name on a case-insensitive filesystem.
- String comparison using `equalsIgnoreCase` does not faithfully emulate the semantics of every filesystem and locale.

Choose portable naming rules: lowercase ASCII letters, digits, hyphens, and underscores; application-generated names; never distinguish object IDs solely by case. Before restoring or migrating, detect collisions on the destination and abort rather than overwriting.

You can probe the deployment directory's behavior using a temporary directory probe:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

static boolean isCaseSensitive(Path directory) throws IOException {
    Path lower = Files.createTempFile(directory, "case-probe-a", ".tmp");
    Path upper = lower.resolveSibling(
        lower.getFileName().toString().toUpperCase(Locale.ROOT));
    try {
        return !Files.exists(upper);
    } finally {
        Files.deleteIfExists(lower);
        if (!lower.equals(upper)) {
            Files.deleteIfExists(upper);
        }
    }
}
~~~

A probe only reflects a specific directory and must run inside an application-managed temporary area. Do not use it as a substitute for a portable naming policy.

## Reserved Names, Forbidden Characters, and Unicode

Windows has device/reserved names such as `CON`, `PRN`, `AUX`, `NUL`, `COM1`, and `LPT1`, including with extensions under certain Win32 access paths. Filenames are also restricted by characters such as less-than, greater-than, colon, double-quote, forward slash, backslash, vertical bar, question mark, and asterisk, plus rules regarding trailing dots/spaces. Linux allows far more characters; `/` and the `NUL` byte are the main pathname restrictions.

Unicode can have multiple sequences that render identically. Some filesystems or sync tools normalize names to NFC/NFD; others preserve raw bytes/strings. Therefore:

- Use stable ASCII IDs as physical filenames.
- Store display names in metadata rather than using them directly in paths.
- If Unicode filenames must be supported, specify the normalization form in the application contract.
- When importing data, detect two names normalizing to the same key.
- Do not lowercase using the default locale; if a canonical key is needed, use `Locale.ROOT` and a versioned rule.

Do not assume a name that succeeds on Linux can be created on Windows.

## Path and Filename Length Limits

Windows traditionally imposes a `MAX_PATH` limit in certain APIs, often cited as 260 characters, though actual behavior depends on long-path policy, manifests, JDK, and the API used. Modern Windows versions support long paths under appropriate configuration. Linux typically has per-component and total pathname limits set by the kernel/filesystem; `NAME_MAX` and `PATH_MAX` can vary per mount.

Do not hardcode a single limit for every environment. Design accordingly:

- Keep filenames short and structured.
- Avoid unnecessarily deep directory nesting.
- Use hashes/shortened IDs for physical names while keeping mappings in the manifest.
- Test maximum lengths on the target filesystem.
- Return categorized errors when `createFile` or `open` fails.

Do not truncate names arbitrarily because that can introduce collisions. If shortening is needed, use a unique encoding and keep the full logical name in metadata.

## Access Permissions: POSIX Mode and Windows ACLs

Linux typically uses owner, group, and mode bits (`rwx`), affected by `umask` at file creation. POSIX ACLs can add fine-grained permissions. Windows typically uses Access Control Lists (ACLs), inheritance, and security descriptors; effective permissions cannot be deduced from an `rwx` string alone.

Java NIO provides distinct views:

- `PosixFileAttributeView` for owner/group/permissions on POSIX-capable providers.
- `AclFileAttributeView` for ACLs on ACL-capable providers.
- `Files.getFileAttributeView` returns `null` if the view is unsupported.

~~~java
PosixFileAttributeView posix = Files.getFileAttributeView(
    path, PosixFileAttributeView.class, LinkOption.NOFOLLOW_LINKS);
if (posix != null) {
    Set<PosixFilePermission> permissions =
        posix.readAttributes().permissions();
    // Apply POSIX policy if supported by the filesystem/provider.
}

AclFileAttributeView acl = Files.getFileAttributeView(
    path, AclFileAttributeView.class, LinkOption.NOFOLLOW_LINKS);
if (acl != null) {
    List<AclEntry> entries = acl.getAcl();
    // Inspect or set ACLs per Windows policy.
}
~~~

Do not assume `setPosixFilePermissions` works on Windows. Do not assume `chmod` inside a container behaves as expected on SMB/NFS volumes. Test effective permissions by running under the actual service account, creating/opening/deleting test files in the store directory, and verifying the outcome.

For file stores, parent directories also matter: write permission on a directory can allow creating, deleting, or renaming entries even when the existing file is read-only. Protect the storage root and all ancestors from untrusted users.

## Symlinks, Junctions, Reparse Points, and Mounts

Linux commonly uses symbolic links and may have bind mounts/hard links. Windows supports symbolic links, junctions, and various types of reparse points. `Files.isSymbolicLink` detects symbolic links on the inspected entry; it is not a universal detector for all junctions, mount points, or hard links.

Rules:

- Disallow arbitrary input paths from callers.
- Verify paths stay inside the storage root per policy.
- Use `NOFOLLOW_LINKS` when rejecting symlinks on the final entry.
- Control write permissions on parent directories.
- When the threat model includes concurrent parent modification, prefer `SecureDirectoryStream` if supported by the provider.
- Check `FileStore`/mount boundaries if the store forbids data spanning another volume.
- Do not follow links during tree cleanup unless explicitly required by policy.

Some providers do not support `SecureDirectoryStream`; do not silently fall back to check-then-open while still claiming TOCTOU protection.

## File Creation, Rename, and Atomic Move

A file store often writes a temporary file and publishes via rename/move. This can provide atomic visibility if source and target reside on the same filesystem and the provider supports atomic move. Important differences still exist:

- `ATOMIC_MOVE` may throw `AtomicMoveNotSupportedException`.
- Moving across filesystems/volumes is usually non-atomic.
- When the target already exists, replacement behavior with `ATOMIC_MOVE` may be provider-specific; other options may not apply as the caller expects.
- Windows may reject rename/delete if another process holds the file open without delete sharing.
- Antivirus, indexers, or backup agents can temporarily hold handles, causing sharing violations.
- Same-filesystem Linux rename is typically atomic at the namespace level, but power-loss durability still depends on syncing both file data and the directory.

Prefer immutable, non-existent generation names published via atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishNewImmutableFile(
        Path parent,
        String targetName,
        byte[] content) throws IOException {

    Path realParent = parent.toRealPath();
    if (targetName == null
            || !targetName.matches("[a-z0-9_-]{1,100}\\.dat")) {
        throw new IOException("Target name is not in allowlist");
    }
    Path target = realParent.resolve(targetName);
    if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
        throw new FileAlreadyExistsException(target.toString());
    }

    Path temp = Files.createTempFile(realParent, ".write-", ".tmp");
    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        // Use a unique, non-existent target; do not rely on replace-existing.
        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } catch (AtomicMoveNotSupportedException unsupported) {
        throw new IOException(
            "Filesystem does not support atomic move required by durability policy",
            unsupported);
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

This example is for an immutable file with a unique target. The parent directory must be managed by a trusted service so other processes cannot create competing entries; the target name is generated by the application from a unique ID. Checking existence prior to moving does not prevent TOCTOU if an attacker can write to the parent. In production, verify parent/target share the same `FileStore` and that paths are validated. If the target is a current pointer like `CURRENT` that must replace an existing file, implement a dedicated publish adapter, test replace semantics on each provider, or use an appropriate versioned pointer protocol. Do not assume `ATOMIC_MOVE` combined with `REPLACE_EXISTING` behaves identically on Windows and Linux.

If atomic move is unsupported when atomicity is required, fail closed. Never fall back to copy-then-delete, as readers could observe a partial file or lose both source and target mid-operation.

## Deleting Open Files

On Linux, unlinking a pathname generally succeeds even while another process holds an open file descriptor; the inode remains until the last handle closes. The process holding the handle can continue reading/writing through it while the filename is gone.

On Windows, deleting/renaming an open file depends on the share mode chosen when the handle was opened. In many cases Java channels open files without delete sharing, causing `Files.delete` to fail with access denied or a sharing violation until the handle closes.

Therefore:

- Close channels/streams before deleting or replacing files.
- Do not rely on Linux allowing unlinks of open files to design a portable lifecycle.
- Do not delete lock files while a process might still hold a handle.
- Use backoff retries during cleanup for transient Windows errors, while verifying the file is still a valid candidate.
- Do not retry endlessly on every `AccessDeniedException`; it may indicate a bad ACL or a held file.

## File Locking and Process Coordination

Java `FileChannel.lock()`/`tryLock()` offers a common API, though final semantics depend on the provider and OS:

- On Linux, `FileLock` is typically mapped to OS file-region locking mechanisms such as POSIX record locks; advisory nature and interaction with non-Java tools depend on the mechanism/provider.
- On Windows, file-region locks map to OS mechanisms; non-conforming accesses may be blocked or not depending on the API and share mode.
- Within the same JVM, overlapping locks may throw `OverlappingFileLockException`.
- Shared locks may be unsupported or handled differently by the provider.
- NFS/SMB and distributed filesystems can exhibit different semantics, caching, and failure modes than local disks.

Design:

1. Use a stable, pre-created/provisioned lock file.
2. Never delete or recreate the lock file while processes may hold handles.
3. All writers, recovery, GC, and maintenance tools must use the same protocol.
4. Record owner ID, operation ID, and epoch/fencing token if available.
5. Use deadlines on lock waits and measure wait/hold durations.
6. Across multiple hosts, use a coordinator with fencing if `FileLock` cannot satisfy requirements.

`FileLock` does not automatically provide fencing tokens. If an old process pauses and later resumes, the storage layer must reject writes carrying an old epoch.

## Durability: Forcing Files and Syncing Directory Entries

`FileChannel.force(true)` requests flushing file contents and associated file metadata to the storage device per the provider's contract. It does not guarantee that a newly created or renamed filename in the parent directory is durable across power loss.

On Linux/POSIX, a durability protocol commonly requires:

1. Write the temp file.
2. `force(true)` the temp file.
3. Rename within the same filesystem.
4. `fsync` the parent directory to persist namespace changes when power-loss durability is required.

Java NIO provides no portable API guaranteed to open and fsync directories across every OS and provider. Some Linux providers allow `FileChannel.open(directory, READ).force(true)`; others may reject it. Windows generally does not permit opening a directory that way via standard `FileChannel`. Therefore, if the durability contract requires directory flushing, use a platform-specific adapter or verified native helper; never ignore the error and still report durable.

Distinguish:

- **Visibility:** other processes observe the new name/file.
- **Atomicity:** readers observe either the old or new state, never a half-written state.
- **Durability:** after crash/power loss, committed changes survive.

`Files.move` returning successfully does not by itself prove all three properties.

## File Attributes and Timestamps

`BasicFileAttributes.lastModifiedTime` can differ in resolution and semantics across filesystems. Copying, restoring, archive extraction, or clock adjustments can alter timestamps. Windows and Linux also differ in metadata such as creation time, change time, birth time, or ctime; Java's portable API does not represent every concept identically.

Do not use `mtime` as the sole evidence to detect changes or decide whether a file is safe to delete. Use manifest generations, sequences, digests, and provider file identities. `fileKey` may be `null` or unstable across providers; use it only as a supplementary signal.

If timestamps must be preserved during backup, document which timestamp types are retained and what resolution is accepted. Avoid comparing `FileTime` assuming nanosecond resolution is always supported.

## Encoding, Line Endings, and Filenames

Windows commonly uses CRLF for text files; Linux commonly uses LF. `System.lineSeparator` returns the platform separator. If a file is an interchange format or hashed metadata, specify line endings and encoding explicitly:

~~~java
byte[] metadata = json.getBytes(StandardCharsets.UTF_8);
~~~

Never use the JVM's default charset to serialize persistent data. For binary formats, write bytes according to the defined specification rather than using `DataOutputStream.writeUTF` if the wire format requires standard UTF-8 length prefixes; `writeUTF` uses modified UTF-8.

If hashing/checksumming text files, different line endings yield different digests even when visible text looks identical. Standardize serialization at the format layer rather than relying on editors or the OS.

## File Watching and Detecting External Changes

`WatchService` can emit create/modify/delete events, but it is not a source of truth:

- Events can be coalesced.
- The queue can overflow (`OVERFLOW`).
- Recursive watching usually requires registering each directory.
- Some network filesystems have incomplete support.
- Windows and Linux use different kernel mechanisms.
- A modify event does not prove a file has finished writing or forcing.

Upon receiving `OVERFLOW`, rescan directories and reconcile against the manifest/catalog. If the file store is managed by a service, ideally all changes go through the transaction API; watchers serve only to detect out-of-band modifications.

## Network Filesystems and Container Volumes

An application running in a Linux container writing to an SMB share does not get local ext4 disk semantics. Similarly, a Windows service might write to NFS or a cloud-attached volume. Verify:

- Lock propagation across clients/hosts.
- Caching and close-to-open consistency.
- Atomic rename within the same share.
- Flush/force durability.
- File timestamps and file identities.
- Behavior during network partitions or server failover.
- Permission mapping between UID/GID and Windows ACLs.

If the file store requires atomic commits, interprocess locks, and strong `fsync`, do not assume a network share provides them. Run integration tests on the exact storage type and production mount configuration.

## Cross-Platform Testing in Java

Unit tests using temporary directories can run on both Windows and Linux, though tests should be categorized by capability. Some tests are only valid on providers supporting POSIX permissions, symbolic links, or directory channels.

Example checking case behavior:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileSystemBehaviorTest {
    @TempDir
    Path temp;

    @Test
    void reportsCaseSensitivityOfThisDirectory() throws Exception {
        Path lower = temp.resolve("probe-a.txt");
        Path upper = temp.resolve("PROBE-A.TXT");
        Files.writeString(lower, "x");
        boolean caseSensitive = !Files.exists(upper);

        // Record capability only; do not assume every OS gives the same result.
        if (!caseSensitive) {
            assertTrue(Files.isSameFile(lower, upper));
        } else {
            assertFalse(Files.exists(upper));
        }
    }

    @Test
    void pathResolveUsesProviderSeparators() {
        Path child = temp.resolve("records").resolve("item-1.dat");
        assertEquals("item-1.dat", child.getFileName().toString());
        assertEquals(temp.getFileSystem(), child.getFileSystem());
    }
}
~~~

The case-sensitivity test is simply a probe and should be structured as a utility returning the capability; never assert a fixed value based on OS name. If the filesystem is case-insensitive, `upper` can refer to the same file as `lower`.

### Recommended Test Matrix

| Category | Test | What to verify |
|---|---|---|
| Path | Separators, drives, UNC, absolute/relative | No string concatenation; reject out-of-policy inputs |
| Naming | Case collisions, Unicode, reserved names | Restore does not overwrite colliding names |
| Permissions | Create/read/write/delete under service account | Correct ACLs/modes on directories and files |
| Symlink | Links at leaf and parent; junctions if present | No escape from storage root |
| Atomic move | Temp and target on same `FileStore`; new/existing target | Provider supports exact contract |
| Open handle | Delete/rename while file is open | App closes handles and retries properly |
| Lock | Two threads, two processes, owner restart | Single writer per protocol |
| Durability | Force file, rename, crash/power-loss simulation | Recovery observes valid commit boundary |
| Timestamp | Copy/restore, resolution | `mtime` is not used as source of truth |
| WatchService | Create/modify/delete/overflow | Rescan after overflow |
| Network storage | SMB/NFS or production volume | Lock, rename, cache, and force semantics |
| Path length | Paths near environment limits | Errors categorized, names never truncated |

### Running Tests in CI

Have at least one Windows runner and one Linux runner with the same JDK major version. If production supports multiple JDKs, add all versions in the support matrix.

Capability-dependent tests should:

- Detect features by testing in a temporary directory.
- Skip with an explicit reason when the provider does not support them; never skip unexpected failures.
- Record OS, filesystem/provider, JDK version, and capabilities in the test report.
- Separate local filesystem tests from SMB/NFS integration tests.
- Keep fixtures and filenames consistent across both runners.

Do not merely verify that code compiles on Windows. Critical bugs often appear only when actually creating, renaming, deleting, locking, or forcing on that OS's filesystem.

## Building Capability-Based Abstractions

Do not scatter OS-name checks throughout the codebase. OS names do not tell you which filesystem is mounted, whether the provider supports atomic move, or whether directory sync works.

Build a capability profile during store initialization:

| Capability | Verification method | If unsupported |
|---|---|---|
| Atomic move | Attempt moving temp within same `FileStore` | Fail startup if commit requires atomicity |
| Replace existing atomically | Test existing target separately | Use versioned pointers or another protocol |
| Directory sync | Adapter/provider test | Do not claim power-loss durability if policy requires it |
| POSIX permissions | Check attribute view | Use ACLs or deployment policy |
| `SecureDirectoryStream` | Check stream instance | Fail closed if threat model requires it |
| File locking | Test process contention | Use another coordinator or reject multi-process |
| Symlink | Test create/read/no-follow | Disable feature or use platform adapter |

The profile should be logged at startup along with `FileStore.name`, `FileStore.type`, provider scheme, OS/JDK versions, and verified capabilities. Do not infer capabilities solely from the names Windows or Linux.

## Deployment and Operations Workflow

1. **Choose the storage target:** local NTFS/ext4/XFS or SMB/NFS; document volume type in the deployment spec.
2. **Define the contract:** atomicity, durability, locking, permissions, and naming.
3. **Use portable APIs:** `Path`, `Files`, `FileChannel`, UTF-8, and application-generated filenames.
4. **Isolate capability adapters:** atomic replace, directory sync, ACLs, and secure directory operations.
5. **Probe on startup:** verify the filesystem meets policy before opening the store.
6. **Run cross-platform CI:** run the same test suite on Windows and Linux.
7. **Run integration tests on real volumes:** especially when using containers or network shares.
8. **Monitor runtime:** lock timeouts, atomic move failures, `AccessDeniedException`, force latency, and recovery failures.
9. **Test cross-OS restore:** backups from one OS must restore on the other if cross-OS portability is a supported goal.
10. **Document limitations:** state which filesystems/providers are supported and which capabilities are mandatory.

## Diagnosing Common Errors

| Error | Possible cause | Remediation |
|---|---|---|
| `AccessDeniedException` on delete on Windows | Open handle, ACL, or antivirus holding file | Close handles, check ACLs, bounded retry |
| Filename collision when restoring to Windows | Two names differ only by case | Detect collisions prior to restore |
| `AtomicMoveNotSupportedException` | Different `FileStore` or unsupported provider | Use same filesystem or fail per policy |
| Lock timeout on NFS/SMB | Lock service/cache/network issue | Test mount; use appropriate coordinator |
| POSIX attribute unsupported | Filesystem/provider lacks POSIX view | Use ACLs/deployment security policy |
| Invalid path on Windows | Reserved name, illegal char, or path too long | Generate portable names, bound lengths |
| Digest differs after text copy | Charset or line ending altered | Serialize with fixed UTF-8/format |
| Missing watch events | Queue overflow or provider limitation | Rescan and reconcile against manifest |
| `CURRENT` lost after power loss | Directory entry not durable | Add directory sync adapter or adjust contract |

Do not turn every `AccessDeniedException` into a retry. Errors can indicate wrong permissions, held files, read-only volumes, or security policies. Log error codes and pseudonymized resource details for investigation.

## Checklist Before Supporting Windows and Linux

- [ ] Filenames do not depend on case and avoid reserved names.
- [ ] Physical IDs use only a portable allowlist.
- [ ] Paths are constructed via `Path.resolve`, not string concatenation.
- [ ] Path traversal and parent/leaf symlinks are controlled.
- [ ] POSIX permissions are not assumed to exist on every provider.
- [ ] Storage root and parent directories have proper ACLs/ownership.
- [ ] Atomic move is checked on the same `FileStore`.
- [ ] Replace-existing is tested separately.
- [ ] No copy/delete fallback when atomicity is required.
- [ ] Channels are closed before cleanup/replacement.
- [ ] Lock files have stable identities and unified process protocols.
- [ ] File force is distinguished from directory entry durability.
- [ ] Format encoding and line endings are explicitly defined.
- [ ] Timestamps are never used as the source of truth for integrity.
- [ ] `WatchService` overflow triggers a rescan.
- [ ] CI has both Windows and Linux runners.
- [ ] Integration tests run on actual production volumes.
- [ ] Capability profile is logged and policy fails closed when needed.

## Conclusion

Cross-platform portability does not come from swapping path slashes. Windows and Linux can differ in case sensitivity, filenames, path roots, permissions, symlinks/junctions, deleting open files, renames, locking, timestamps, and directory entry durability; specific filesystems and mounts widen those differences further. Use Java NIO to handle `Path` and bytes, choose portable physical names, keep generation files immutable, verify atomic move/locking/permissions on real providers, and isolate platform-specific capabilities into adapters. Run the same test suite on Windows, Linux, and production volumes. If a filesystem does not meet mandatory atomicity or durability contracts, refuse to start or choose another protocol rather than silently weakening guarantees.
