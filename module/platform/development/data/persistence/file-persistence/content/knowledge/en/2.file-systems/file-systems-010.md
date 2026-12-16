# Operating System Differences to Check When Designing Storage

A Java program can run on Windows, Linux, and macOS, but that does not mean every file operation yields the same result. Actual behavior also depends on the mounted file system, mount configuration, process permissions, Java FileSystem provider, and whether the data resides on a local drive or over a network.

When designing file-based persistent storage, check these differences before deciding how to name files, create directories, perform atomic writes, lock files, back up data, and recover. The goal is for the application to preserve accurate data and report handleable errors in the actual deployment environment.

This lesson falls within the scope of **DATA_PERSISTENCE_FILE_PERSISTENCE**: using **Path**, **Files**, record formats, and directory organization in Java, while examining operating system conditions affecting atomic writes, data synchronization, cross-process locking, integrity control, and crash recovery.

## 1. The Operating System Alone Does Not Determine File Behavior

Do not infer that an operating system always exhibits a single uniform file behavior. For example, Windows commonly uses NTFS yet can also access FAT/exFAT, SMB network shares, or removable devices. Linux can use ext4, XFS, Btrfs, NFS, or many other file systems. macOS commonly uses APFS yet can also work with volumes formatted differently.

| Aspect | Potential differences | What the application needs to do |
|---|---|---|
| Case sensitivity | Some file systems distinguish Data and data; others treat them as the same name | Use safe identifiers; avoid differing only by letter case |
| File name characters | Windows restricts many characters and device names; POSIX has different rules | Generate file names from validated codes; do not use user-entered names directly |
| Access permissions | POSIX typically uses mode bits and umask; Windows typically uses ACLs | Check attribute view types and configure permissions per platform |
| Symbolic links | Creation methods, creation privileges, and link resolution differ | Explicitly decide whether symbolic links are accepted |
| Deleting or renaming open files | POSIX typically allows unlinking an open file name; Windows may deny depending on handle sharing mode | Close streams/channels before deleting or renaming |
| File locking | Locking mechanisms and enforcement depend on OS, provider, and file system | Test on the real environment; all writers must follow the same convention |
| Atomic moves | Not every provider or location pair supports ATOMIC_MOVE | Handle AtomicMoveNotSupportedException and define policy when unsupported |
| Crash durability | Caches, devices, file systems, and directory metadata affect outcomes | Use force appropriately and test recovery on deployment hardware |
| Timestamps and space | Time resolution, quotas, and usable space behave differently | Do not use timestamps as exact clocks; always handle write errors |
| Change watching | WatchService may use native events or polling mechanisms | Treat events as signals to re-check state, not a complete journal |

Descriptions such as "Linux is case-sensitive" or "Windows cannot delete open files" are only common tendencies, not contracts guaranteed for every volume and every open mode. Check the **actual file system** and the behavior of the running Java provider.

## 2. Constructing Paths with Path

Do not manually assemble paths using slashes. Use **Path.resolve** to join components; Java applies the rules of the corresponding provider.

~~~java
import java.nio.file.Path;

Path dataRoot = Path.of("data").toAbsolutePath().normalize();
Path recordsDir = dataRoot.resolve("records");
Path recordFile = recordsDir.resolve("user-1001.dat");
~~~

**normalize()** removes syntactically redundant components such as single dots and reducible double-dot pairs. It does not access the file system and does not detect symbolic links leading outside the root directory.

Pay attention to Windows-specific path forms. For example, the Java string `"C:\\data\\records"` represents an absolute path with a drive letter, whereas `"C:data\\records"` is relative to the current directory on drive C. UNC paths such as `"\\\\server\\share\\folder"` follow their own rules. Applications should receive an explicit root directory from configuration, convert it to an absolute path, and avoid interpreting path strings through manual slicing.

If an application accepts paths from configuration or users, specify clearly which directory those paths are relative to. Never assume the current working directory is always the application installation directory; the working directory can change when launched via a service manager, IDE, container, or scheduled task.

## 3. File Naming Rules and Unicode

### 3.1. Case Sensitivity

Some volumes distinguish Account.dat and account.dat; other volumes treat those two names as the same file. macOS's default configuration is typically case-insensitive, yet volumes can still be formatted in case-sensitive mode. Therefore, never deduce this property solely from the operating system name.

If business record IDs are converted directly into file names, two IDs differing only in case can collide in some environments. A simple approach is normalizing IDs according to business rules before saving or using a technical identifier with a stable alphabet such as lowercase hex UUIDs and hyphens.

Do not blindly convert all names to lowercase if business IDs are case-sensitive. Define the normalization rule once in the domain layer, then apply it identically during creation, reading, updating, and deletion.

### 3.2. Restricted Characters and Reserved Names

On POSIX systems, a file name component cannot contain a forward slash or the NUL character. Windows additionally restricts characters such as less-than, greater-than, colon, double quote, forward slash, backslash, vertical bar, question mark, asterisk, and control characters, and typically rejects trailing periods or spaces. Windows also reserves device names such as CON, PRN, AUX, NUL, COM1, and LPT1 across many naming forms.

To minimize cross-platform differences, do not use user display names as file names. Use an identifier validated against a narrow character set, and store the display name inside the record content.

~~~java
static String recordFileName(String id) {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid record ID");
    }
    return id + ".dat";
}
~~~

This pattern eliminates many characters that cause issues on common systems. If the system must preserve Unicode codes or user-chosen names, establish explicit rules for reserved names, Unicode normalization, lengths, and post-normalization collisions.

### 3.3. Unicode Normalization and Length

Two visually identical strings can be represented by different Unicode code sequences; for instance, a character may be a precomposed code point or a base character followed by a combining mark. Some file systems or providers normalize names in their own way; never assume all systems store the exact same byte sequence for identical-looking display names.

If Unicode names are part of a business key, define Unicode normalization in the application layer and store the normalized value in data. Avoid silently normalizing file names without a collision policy, because two distinct input names could normalize to the same name.

The maximum length of a single name component or an entire path depends on the file system, OS APIs, configuration, and encoding. Never assume everywhere accepts the same character limit. Use short names, keep directory trees moderately shallow, and test with long paths in the target environment.

## 4. Access Permissions: POSIX Modes and Windows ACLs

On many POSIX systems, access permissions are typically represented by read, write, and execute bits for owner, group, and others. Default permissions on file creation are also influenced by umask and permissions inherited from directories.

Windows typically uses Access Control Lists (ACLs), where permissions can be inherited from parent directories and assigned to specific users or groups. A permission string like `rw-------` cannot fully express the Windows ACL model.

Java NIO supports multiple attribute views. Before using a permission type, check whether the provider supports it:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

static void restrictOwnerAccess(Path file) throws IOException {
    FileStore store = Files.getFileStore(file);

    if (store.supportsFileAttributeView("posix")) {
        Files.setPosixFilePermissions(
            file,
            PosixFilePermissions.fromString("rw-------")
        );
    } else if (store.supportsFileAttributeView("acl")) {
        // Need to configure ACL matching deployment policy.
        // Cannot substitute an ACL with a POSIX mode-bit string.
    } else {
        throw new UnsupportedOperationException(
            "File system does not provide a suitable attribute view"
        );
    }
}
~~~

This snippet illustrates checking support rather than configuring Windows ACLs automatically. For sensitive data, configure ACLs during deployment or use `AclFileAttributeView` with explicit principals and permissions. Check parent directory permissions as well, because directory permissions govern listing, creating, renaming, and deleting child entries.

Several design points to keep in mind:

- Do not assume `Files.setPosixFilePermissions` works on every file system; the provider may throw `UnsupportedOperationException`.
- Permissions of a new file can be affected by the parent directory, umask, or inherited ACLs.
- Reading a file and traversing its parent directory are two separate permission requirements.
- Run the application under a service account with the minimum required privileges.
- Do not write secret data into shared temporary directories without controlling access permissions.

## 5. Symbolic Links and Path Control

Symbolic links can make a path look textually inside the data directory while actually pointing elsewhere. Therefore, `normalize()` and `startsWith()` checks are necessary but insufficient if directories can be modified by others.

For instance, an application intends to read `data/records/user-1001.dat`, yet the `records` directory could be replaced by a symbolic link pointing outside the data directory. The open operation would then access an unintended location.

By default, Java often follows symbolic links when inspecting attributes. You can request not following links in certain operations using `LinkOption.NOFOLLOW_LINKS`:

~~~java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

if (Files.isSymbolicLink(recordFile)) {
    throw new SecurityException("Symbolic links are not accepted for records");
}

boolean regularFile = Files.isRegularFile(
    recordFile,
    LinkOption.NOFOLLOW_LINKS
);
~~~

This check is helpful yet still susceptible to race conditions: another process could alter the path after the check and before opening. For data directories writable by other users, restrict directory modification rights, use directory-handle relative operations when the provider supports `SecureDirectoryStream`, or design a data area where only the owning service account has modification privileges.

Do not call `toRealPath()` as a one-size-fits-all solution. That method resolves paths through the file system and follows symbolic links by default, yet does not eliminate the window between checking and subsequent operations.

## 6. Deleting and Renaming Open Files

Behavior when an open file is deleted or renamed differs across operating systems and handle sharing modes.

On many POSIX systems, deletion removes the file name from the directory. If a process still holds an open file descriptor, that process can continue accessing contents until it closes the descriptor. On Windows, deletion or renaming can fail if another handle has the file open without allowing delete or rename sharing.

This directly affects temporary-file update workflows. An application can run smoothly on Linux yet encounter `AccessDeniedException` or I/O errors when replacing a file on Windows because another reader still keeps the file open.

Principles to apply:

1. Use `try-with-resources` to close `Reader`, `Writer`, `InputStream`, `OutputStream`, and `FileChannel`.
2. Do not hold handles open longer than necessary.
3. Before deleting or replacing a file, ensure streams opened by the application itself are closed.
4. If multiple threads read and write concurrently, coordinate with application-level locks to avoid replacing a file while readers still depend on the old file.
5. Treat delete or rename failures as possible outcomes; do not assume they can never occur.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readText(Path file) throws IOException {
    try (var reader = Files.newBufferedReader(
            file, StandardCharsets.UTF_8)) {
        StringBuilder text = new StringBuilder();
        String line;
        while ((line = reader.readLine()) != null) {
            text.append(line).append('\n');
        }
        return text.toString();
    }
}
~~~

This example closes the reader before returning. For large files, process line by line or block by block instead of accumulating the entire content into one string; the key point here is scoping the handle lifetime within the resource block.

## 7. Atomic Moves and Record Replacement

Writing directly over an existing file risks leaving half-written contents if the process stops mid-write. A common approach is writing the new version to a temporary file in the same directory, syncing the temporary file's content, and moving it to the primary name.

The temporary file should sit in the same directory as the target file because atomic operations usually require both paths to belong to the same file system. Never assume `java.io.tmpdir` resides on the same volume as the data directory; the system temporary directory may be on a different drive or mount.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeTempFile(Path temp, String content) throws IOException {
    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }
}

static void moveAtomically(Path temp, Path target) throws IOException {
    Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
}
~~~

This is the core of the workflow, assuming the temporary file was safely created in the target directory. When using `ATOMIC_MOVE`, understand the API's limits:

- The provider may throw `AtomicMoveNotSupportedException` if it does not support atomic moves.
- Moving across two different file systems usually cannot be performed atomically.
- When `ATOMIC_MOVE` is present, other options such as `REPLACE_EXISTING` are implementation-specific per the API contract; if the target already exists, whether it replaces or fails depends on the implementation.
- Do not assume `ATOMIC_MOVE` means data is durable across power loss.
- Behavior on network file systems or special volumes must be tested separately.

If the application needs to replace an existing target file, define a clear policy per provider. You can use immutable versioned names and update a small manifest or pointer through a tested workflow. If the provider cannot satisfy required atomicity, the application should report an error and retain the old copy rather than silently falling back to a riskier write method.

## 8. File Locking and Cross-Process Coordination

Java provides `FileChannel.lock()` and `tryLock()` to acquire locks on a region of a file. However, lock enforcement depends on the operating system and file system. Some environments use advisory (cooperative) locks while others apply different handling; a program ignoring the convention can still write data.

A common pattern is keeping a stable lock file beside each record:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withRecordLock(Path dataFile, IoAction action)
        throws IOException {
    Path lockFile = dataFile.resolveSibling(
        dataFile.getFileName().toString() + ".lock"
    );

    try (FileChannel channel = FileChannel.open(
             lockFile,
             StandardOpenOption.CREATE,
             StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
~~~

The example illustrates lock scope; reading, checking, modifying, and writing the record must occur inside `action`. In real applications, clearly decide between per-record locks and store-wide locks.

Limitations to remember:

- Every process updating the same record must use the exact same lock file and convention.
- Do not delete the lock file after each use. Deleting and recreating it can cause two processes to hold locks on two different file objects.
- File locks do not replace thread synchronization inside the same JVM; two threads can encounter `OverlappingFileLockException` when requesting overlapping lock ranges.
- Closing the channel releases locks tied to that channel.
- On NFS, SMB, or distributed file systems, test locking behavior, disconnects, and recovery; do not extrapolate from local drive results.

If you cannot ensure all writers honor the lock, use a single service process owning the data or switch to a management system with proper transaction mechanisms.

## 9. `force`, `fsync`, and Limits of Durability

`FileChannel.force(true)` requests syncing file content and metadata according to the capabilities of the operating system and storage device. Under Java's contract, the strongest guarantee applies when the file sits on a local storage device; remote devices lack the same level of guarantee. This is an important part of a durable write workflow, yet not a hardware-independent promise that all data survives every kind of power loss.

Three things must be distinguished:

- **Writing to a channel:** data moves from application memory through OS buffer layers.
- **Forcing file contents:** requests pushing content updates and, when `true` is passed, file metadata to the storage device.
- **Durability of renaming:** file names and directory entries are also metadata. Syncing a temporary file does not automatically guarantee the directory entry after renaming is durable on every platform.

Some POSIX systems provide directory-sync operations to strengthen durability of name changes. Java NIO does not provide a uniform directory-sync mechanism across all providers and operating systems; opening a channel on a directory may not be supported. If strict power-loss recovery is required, identify the supported platform and file system, test the workflow on the exact hardware, and consider platform-specific solutions.

Never claim that `force(true)` guarantees power-loss protection in every scenario. Device caches, storage controllers, mount options, and how the file system implements syncing all influence the outcome.

## 10. Timestamps, Listing Order, and Change Watching

File modification times do not share the same resolution across all file systems. Some systems store high-resolution timestamps, whereas others round or update in coarser steps. Thus, two consecutive writes can have identical timestamps.

Do not use `lastModifiedTime()` as a version number, synchronization lock, or sole proof to conclude data changed. Store a version counter, sequence number, or checksum inside the record if the application needs to detect changes.

The order returned by `Files.list()` or `Files.walk()` is not guaranteed to be name order, time order, or creation order. If business logic requires deterministic ordering, sort explicitly after listing.

`WatchService` helps receive notifications of directory changes, yet implementation details vary by provider. Events may be coalesced, delayed, or overflow the queue; the application must handle `OVERFLOW` by rescanning the directory and reconciling state. Use watchers to reduce change-detection latency, not as a replacement for a durable transaction journal.

## 11. Space, Quotas, and Network File Systems

A free-space check before writing does not guarantee the next write will succeed. Another process may consume space, user quotas may be reached, or the file system may switch to read-only.

`FileStore` lets you query information about the storage location:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void logStore(Path directory) throws IOException {
    FileStore store = Files.getFileStore(directory);

    System.out.println("Name: " + store.name());
    System.out.println("Type: " + store.type());
    System.out.println("Usable bytes: " + store.getUsableSpace());
    System.out.println("Total bytes: " + store.getTotalSpace());
}
~~~

This information is useful for diagnostics and monitoring, yet usable space is only a point-in-time snapshot. Always handle `IOException` when writing, even if space previously appeared sufficient.

With network storage, you can also encounter disconnects, latency, client-side caching, mount errors, and differences in how locking or renaming is enforced. Never assume an operation succeeding on local ext4 or NTFS shares identical semantics on NFS or SMB. If a product supports network shares, document which configurations are supported and run integration tests against the exact protocol, server version, and client version.

## 12. Checking FileStore and Provider Capabilities at Runtime

Java lets you inspect certain properties at runtime instead of inferring solely from the operating system name:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectStorage(Path directory) throws IOException {
    FileStore store = Files.getFileStore(directory);

    System.out.println("File store: " + store.name());
    System.out.println("Type: " + store.type());
    System.out.println("POSIX view: "
        + store.supportsFileAttributeView("posix"));
    System.out.println("ACL view: "
        + store.supportsFileAttributeView("acl"));
    System.out.println("Basic view: "
        + store.supportsFileAttributeView("basic"));
}
~~~

The results help the application select appropriate branches, such as setting POSIX permissions only when that view is supported. However, `FileStore` is not an exhaustive test for every characteristic such as case sensitivity, power-loss durability, network locking behavior, or atomic replacement support. Those properties require functional tests on the target volume.

File system information can be recorded in startup logs to aid incident investigation. Avoid logging sensitive information such as paths containing account names or customer data to public logs.

## 13. Pre-Deployment Testing Matrix

Run the same lifecycle test suite across every environment the product claims to support. A matrix can be organized as follows:

| Test group | Scenario | Expected verification |
|---|---|---|
| Paths | Relative paths, absolute paths, different working directories | Data always stays under the configured root directory |
| File names | Upper/lower case, trailing spaces, special characters, Unicode, long names | Names rejected or mapped consistently without overwriting other records |
| Permissions | Missing read, write, create, or delete permissions | Application reports clear errors and never claims success |
| Symbolic links | Record path is a link or parent directory replaced by a link | Application enforces policy allowing or rejecting links |
| Open handles | One reader holds a file while a writer replaces or deletes it | Behavior is controlled and errors are handled |
| Atomic move | Temporary file in same directory, different volume, existing target | Supported cases, failure cases, and replacement policy are verified |
| Locking | Two processes update the same record concurrently | No lost updates when both follow the locking protocol |
| Crashes | Terminating process during temp write, force, and move steps | On restart, state is detected and recovered per policy |
| Space | Out of space or quota hit during write | Old primary file remains preserved per design; error is logged |
| Network | Share disconnected during read, write, and lock | Application reports errors; never mistakes unknown state for success |
| Timestamps | Multiple writes within a short interval | Versioning logic does not depend on timestamp resolution |
| Watcher | Rapid burst of changes and queue overflow | Application rescans to synchronize state |

Not every product needs to support every type of volume. Define the supported platform matrix, such as Windows with local NTFS, Linux with ext4 or XFS, and macOS with APFS. If removable drives or network shares are also supported, add them as dedicated test environments.

## 14. Portable Design Process

When designing a file-based data store, follow this sequence:

1. **Define supported environments:** operating systems, Java versions, file systems, local vs. network drives, and the runtime account.
2. **Choose naming structure:** use safe identifiers, short names, case-insensitive safety, and never use display names as file names.
3. **Choose root directory:** explicit configuration, create parent directories with `Files.createDirectories`, and control access permissions.
4. **Specify format:** charset, version, required fields, checksums, and migration strategy for old data.
5. **Design writes:** use `CREATE_NEW` for new records; for updates, use a temporary file in the same directory, `force`, and an explicit `ATOMIC_MOVE` policy.
6. **Design synchronization:** define lock scope, stable lock files, and mandatory conventions for all writers.
7. **Design recovery:** decide how to handle leftover temporary files, corrupted records, backups, and post-unknown-error states.
8. **Test on real volumes:** verify permissions, renames, locks, timestamps, space limits, and disconnect behavior.

A Java application achieves strong portability when it relies on API contracts, checks provider capabilities, limits assumptions about the file system, and maintains tests for each supported environment. This helps keep data better protected when moving from a developer laptop to servers or to another file system.
