# `Files` in Java: Copying Attributes and Limitations Across File Systems

## 1. The Problem: Copying Content Does Not Mean Copying the Whole File

When a Java application transfers documents from one directory to another, from local disk to a shared drive, or from a regular filesystem into a ZIP filesystem, developers often expect **the target file to match the source file**. Yet "matching" has several levels:

- **Content:** are the bytes inside the file identical?
- **Basic attributes:** do last-modified time, last-access time, creation time, file type, and provider-supplied attributes match?
- **Access permissions:** are read/write/execute rights, owner, and ACLs preserved?
- **Filesystem structure:** are symbolic links, hard links, subdirectories, extended attributes, sparse files, and special files preserved?
- **Atomicity and consistency:** during the copy or if copying fails, is the target data in a complete state?

`java.nio.file.Files.copy(Path, Path, CopyOption...)` is the standard API since Java 7 and is still used in Java 17+. It allows copying between paths belonging to **different filesystem providers**, yet **attribute** copying behavior depends on the actual capabilities of source, target, and providers.

Minimal example:

```java
Path result = Files.copy(source, target);
```

Here `source` and `target` are declared `Path` objects; the method can throw `IOException`.

By default, a regular file is copied for **content**, while copying attributes is **not required**. To request attempting to copy attributes:

```java
Files.copy(source, target, StandardCopyOption.COPY_ATTRIBUTES);
```

**Most important point:** `COPY_ATTRIBUTES` means **"attempt to copy supported attributes"**, not a promise that all metadata matches the source across every disk, operating system, and filesystem provider.

In this lesson, we distinguish the effects of `COPY_ATTRIBUTES`, `REPLACE_EXISTING`, `NOFOLLOW_LINKS`, attribute-inspection APIs, cross-filesystem limitations, directory copying, error handling, and testing workflows. All concepts are valid in modern Java; standalone examples use JDK 17+.

## 2. `Files.copy` Syntax and Three Common Options

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Files.copy(source, target);

Files.copy(
        source,
        target,
        StandardCopyOption.COPY_ATTRIBUTES);

Files.copy(
        source,
        target,
        StandardCopyOption.REPLACE_EXISTING,
        StandardCopyOption.COPY_ATTRIBUTES);
```

These are **illustrative calls**, which must be placed inside a method handling `IOException`. Both `Path` objects must refer to locations accessible to their providers; the target is not automatically treated as a "parent directory", but as the **full target file/directory name**.

| Option | API Meaning | Not Guaranteed |
| --- | --- | --- |
| No option passed | Copy file; if target already exists, normally fails (exception if source and target are the same file) | No guarantee of copying metadata |
| `StandardCopyOption.COPY_ATTRIBUTES` | Request copying file-related attributes | No guarantee all attributes/timestamp precision are preserved |
| `StandardCopyOption.REPLACE_EXISTING` | Allow replacing existing target, under API conditions | Does not make the operation atomic |
| `LinkOption.NOFOLLOW_LINKS` | Do not follow source symbolic link; when source is a link, attempt to copy **the link itself** | No guarantee the target provider supports links/link metadata |

`NOFOLLOW_LINKS` belongs to `LinkOption`, yet can be passed to `Files.copy(...)` because `LinkOption` implements `CopyOption`. Import `java.nio.file.LinkOption` when using it.

**Example of a clear-intent statement:**

```java
Files.copy(
        source,
        target,
        StandardCopyOption.REPLACE_EXISTING,
        StandardCopyOption.COPY_ATTRIBUTES);
```

This statement says: **allow replacing the existing target and attempt to copy attributes**. It does *not* say: "every ACL, owner, POSIX permission, timestamp, and extended attribute definitely matches" or "nobody will see a half-written state".

### 2.1. `copy` Overloads Differ

`Files` also provides:

```java
Files.copy(sourcePath, outputStream);
Files.copy(inputStream, targetPath);
```

These overloads operate between **byte streams** and files. They serve to transfer byte contents; you cannot assume they carry full metadata of a source `Path`, and their options/capabilities are not identical to `copy(Path, Path, CopyOption...)`.

When the goal includes both **content and attributes**, use the `Path → Path` overload and explicitly verify target attributes. Never apply `COPY_ATTRIBUTES` to a call that only has an `InputStream` and expect the stream to supply POSIX/ACL metadata.

## 3. What Does `COPY_ATTRIBUTES` Actually Promise?

The official `Files.copy(Path, Path, CopyOption...)` documentation specifies:

- `COPY_ATTRIBUTES` requests an **attempt**: Java attempts to copy relevant file attributes.
- **The exact set of attributes copied depends on platform and filesystem**, and is not fixed by specification.
- At minimum, the **last-modified-time** attribute is copied if **both source and target file stores support it**.
- **Timestamp precision may decrease** when transferring between file stores.
- For a **symbolic link** copied as the link itself, `COPY_ATTRIBUTES` may be ignored for link metadata, depending on implementation.

This is especially important when copying across NTFS, ext4, FAT/exFAT, network filesystems, ZIP filesystems, or custom providers. **Two filesystems both being able to store files** does not mean they share the same metadata model.

### 3.1. Attributes Often Desired to Preserve

| Group | Example Attributes | What Can Reasonably Be Expected |
| --- | --- | --- |
| **Basic** | `lastModifiedTime`, `lastAccessTime`, `creationTime` | Being able to read an attribute does not mean all are copied |
| **POSIX** | `rwxr-x---`, group, owner | Exists only on `posix`-supporting providers; copy does not guarantee every permission is retained |
| **DOS** | readonly, hidden, system, archive | Not modeled identically across all filesystems |
| **ACL** | Access control entry lists, principals/identities | Depends on provider, identities, privileges, and access policy |
| **User-defined** | Extended attributes / application-stored metadata | Not supported by all filesystems; not copied by default |
| **Links** | Symbolic link, hard link, link target | Copying a file does not preserve all link relationships in the original filesystem's sense |

**At minimum `last-modified-time`** is a conditional specification requirement. Nothing in the API states `COPY_ATTRIBUTES` will definitely copy **all** POSIX/ACL/DOS attributes.

### 3.2. Example Requesting Timestamp Copying

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.FileTime;
import java.time.Instant;

Files.setLastModifiedTime(
        source,
        FileTime.from(Instant.parse("2024-01-02T03:04:06Z")));

Files.copy(
        source,
        target,
        StandardCopyOption.COPY_ATTRIBUTES);
```

This is an **illustrative snippet inside a method** handling `IOException`. Setting timestamps via `Files.setLastModifiedTime` also depends on permissions/file store. The example uses a fixed timestamp for easy testing instead of the current clock time.

To inspect the result:

```java
FileTime sourceTime = Files.getLastModifiedTime(source);
FileTime targetTime = Files.getLastModifiedTime(target);

System.out.println(sourceTime);
System.out.println(targetTime);
```

**Do not write a unit test asserting exact microsecond/nanosecond precision across all filesystems.** On some providers, timestamps are rounded/truncated to lower resolution. What should be verified is **preservation within the target's actual contract**, plus a clear policy when the system requires higher precision than storage supports.

### 3.3. Does Copying Preserve All Source Attributes?

No. `Files.copy` may create a new file with permissions/owner determined by the target directory, default ACL, umask, or provider, and then attempt to apply selected source attributes. If security policy requires a specific ACL, the application must **set and verify target ACLs/permissions explicitly**, rather than treating `COPY_ATTRIBUTES` as a complete security audit.

Attempting to preserve source permissions may even be **inappropriate** for target policies (e.g., a private file from machine A needing protection under machine B's policies). The right choice is not always "copy as much metadata as possible"; start from permission, audit, and data-format requirements.

## 4. Inspecting Attributes with `BasicFileAttributes` and `FileTime`

### 4.1. Reading Basic Attributes

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

BasicFileAttributes info = Files.readAttributes(
        path, BasicFileAttributes.class);

System.out.println(info.isRegularFile());
System.out.println(info.size());
System.out.println(info.lastModifiedTime());
System.out.println(info.lastAccessTime());
System.out.println(info.creationTime());
```

This is an **illustrative snippet** inside a method handling `IOException`, with `path` declared.

`BasicFileAttributes` describes basic metadata supplied by the provider. Some filesystems do not fully support every field's semantics. Specifically, **creation time** may lack a reliable distinct timestamp; some implementations supply a substitute value per the attribute view contract. Code must therefore not assume all file stores have identical creation-time timestamp accuracy.

### 4.2. File Size Is Not the Whole Story

`BasicFileAttributes.size()`/`Files.size(path)` typically expresses the **logical** size in bytes. It does not guarantee identical physical disk allocation when copying sparse files, compressed files, deduplicating filesystems, or custom metadata.

For **content** copying requirements, compare bytes or checksums from opened/read data. For preserving sparse allocation or specialized storage layouts, `Files.copy` does not promise to do so across every provider.

### 4.3. Verifying Source and Target with Reliable Information

After copying, check:

```java
boolean sameLogicalSize =
        Files.size(source) == Files.size(target);
```

This is helpful, yet **does not prove the two files have the same bytes**. Two files with completely different contents can have the exact same length.

For small files:

```java
boolean equalBytes = java.util.Arrays.equals(
        Files.readAllBytes(source),
        Files.readAllBytes(target));
```

For large files, compare/stream in chunks or use `MessageDigest` to check SHA-256 of the content per policy. **Checksums** verify content under the application's trust assumptions, yet **do not verify** ACLs, owner, or all timestamps.

Java 12+ offers `Files.mismatch(path1, path2)` to locate the first differing byte without loading both files into RAM; a value of `-1L` means no differing byte was detected between the two compared files. This remains within Java 17+ scope.

## 5. Specific Permissions and Attributes: POSIX, DOS, ACL, and User Metadata

### 5.1. Attribute View APIs Are Not Always Available

The JDK includes these interfaces:

- `BasicFileAttributeView` and `BasicFileAttributes`: basic attributes.
- `PosixFileAttributeView`: POSIX-style permissions, owner/group.
- `DosFileAttributeView`: DOS-style metadata flags.
- `AclFileAttributeView`: ACL entry lists on supporting providers.
- `UserDefinedFileAttributeView`: user/application-defined extended attributes.

`Files.getFileAttributeView(path, PosixFileAttributeView.class)` can return `null` if the provider **does not support** that view. Do not take success on Linux and assume a ZIP filesystem or Windows exposes `posix` with the same semantics.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;

PosixFileAttributeView view =
        Files.getFileAttributeView(
                path, PosixFileAttributeView.class);

if (view != null) {
    // Can read POSIX attributes per current permissions.
    System.out.println(view.readAttributes().permissions());
} else {
    System.out.println("POSIX view is not supported");
}
```

This is an illustrative snippet inside a method handling `IOException`. Having a **view** does not mean the caller has permission to **write all attributes**; setting owner, group, or ACLs can be rejected by the OS.

### 5.2. Checking FileStore Capabilities

```java
import java.nio.file.FileStore;
import java.nio.file.Files;

FileStore store = Files.getFileStore(path);

boolean posix = store.supportsFileAttributeView("posix");
boolean dos = store.supportsFileAttributeView("dos");

System.out.println("posix=" + posix);
System.out.println("dos=" + dos);
```

**Output varies across environments**, so this lesson does not claim `posix=true` or `dos=false` for every JDK. Each file store/provider may support different attribute sets.

Also distinguish **an advertised supported attribute view** from **reading/writing a specific attribute succeeding with permissions**. Catch `IOException`, `SecurityException`, or appropriate API exceptions when actually using them.

### 5.3. When a Specific Attribute Must Be Copied

If business requirements specify: "the new file must have the exact `lastModifiedTime`" or "the file must be readable only by owner", do not stop at `COPY_ATTRIBUTES` assuming it is done.

You can:

1. Read the source attribute via the appropriate view.
2. Create/copy the target.
3. Check whether the target provider supports the required view.
4. Attempt to set the target attribute via `Files.setLastModifiedTime` or the appropriate attribute view.
5. Read back and compare within **acceptable precision**.
6. If unsupported, handle per contract: **fail, refuse to publish, or store metadata in a separate format**.

Do not blindly copy **source-machine owner/ACL** to a destination machine where user identities do not match; copying a technical metadata value does not necessarily make sense for security.

## 6. Copying Between Two Filesystem Providers

### 6.1. `Files.copy` Allows Source and Target on Different Providers

Contrary to the assumption "must be on the same drive", `Files.copy(Path, Path, ...)` accepts `Path` instances from **different filesystem providers**. The official API explicitly states `target` may be associated with a different provider from `source`.

Conceptual example:

```text
source: Path on default filesystem (file on disk)
target: Path inside ZIP filesystem provided by JDK

Files.copy(source, target, StandardCopyOption.COPY_ATTRIBUTES)
```

When source/target use different providers, content transfers through the implementation path supported by both providers, while metadata must be **translated** according to the destination's capabilities. There is no universal mechanism making POSIX owners, Windows ACLs, and ZIP metadata completely equivalent.

### 6.2. ZIP Filesystem Example (Java 17+)

`jdk.zipfs` is the provider for working with ZIP contents as a filesystem. On a full JDK containing that module, we can open a new ZIP archive:

```java
Path zipFile = workspace.resolve("archive.zip");

try (FileSystem zip = FileSystems.newFileSystem(
        zipFile, Map.of("create", "true"))) {

    Path insideZip = zip.getPath("/copied.txt");
    Files.copy(
            source,
            insideZip,
            StandardCopyOption.COPY_ATTRIBUTES);
}
```

This is an **illustrative snippet inside a method**, with imports for `java.nio.file.FileSystem`, `java.nio.file.FileSystems`, `java.util.Map`, `Path`, `Files`, and `StandardCopyOption`; `workspace` and `source` are already created.

The target ZIP file must **not exist yet** or must match the filesystem creation API state in that environment. In the complete example in Section 11, `zipFile` is a **not-yet-created path** inside a dedicated temporary directory.

**Notes:**

- If a custom runtime image strips out `jdk.zipfs`, opening the ZIP filesystem may fail; that is a missing provider, not a sign `Files.copy` lacks cross-provider support.
- Even when `copy` succeeds, do not infer all metadata/permissions are preserved when transferring from the default filesystem to ZIP.
- When `try-with-resources` exits, `FileSystem.close()` closes the ZIP filesystem; manage its lifecycle and handle close errors.
- Do not assume the ZIP provider shares the same `PosixFileAttributeView`, ACLs, or timestamp storage as the origin filesystem.

### 6.3. Do Not Generalize One Provider's Test Results to All Providers

The API specification permits different behaviors: one provider may copy only a subset of attributes, while another may reject a specific copy option or fail on access permissions.

If an application supports saving to SFTP mounts, cloud file gateways, network shares, or ZIPs, write **dedicated integration tests for those actual providers**. Unit tests on the default filesystem cannot verify all those boundaries.

## 7. Copying Directories: `Files.copy` Creates Only an Empty Target Directory

A common misconception:

```java
Path sourceDir = Path.of("project");
Path targetDir = Path.of("backup");

Files.copy(sourceDir, targetDir);
```

When source is a **directory**, per the `Files.copy(Path, Path, ...)` specification, the operation **creates an empty directory** at target; **child entries are not copied**. No `COPY_ATTRIBUTES` option turns that single call into a whole-tree copy.

### 7.1. Recursive Copying Requires Walking the Tree

Use `Files.walkFileTree` with `SimpleFileVisitor<Path>`:

```java
static void copyTree(Path sourceRoot, Path targetRoot)
        throws IOException {
    Files.walkFileTree(sourceRoot, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult preVisitDirectory(
                Path dir, BasicFileAttributes attributes)
                throws IOException {
            Path relative = sourceRoot.relativize(dir);
            Path destination = targetRoot.resolve(relative);

            Files.createDirectories(destination);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attributes)
                throws IOException {
            Path relative = sourceRoot.relativize(file);
            Path destination = targetRoot.resolve(relative);

            Files.copy(
                    file,
                    destination,
                    StandardCopyOption.COPY_ATTRIBUTES);

            return FileVisitResult.CONTINUE;
        }
    });
}
```

This is an **illustrative method** intended for trusted sources and non-existent targets, requiring imports for `Path`, `Files`, `SimpleFileVisitor`, `FileVisitResult`, `BasicFileAttributes`, `StandardCopyOption`, and `IOException`. A production application also needs handling for symbolic links, pre-existing targets, errors, security permissions, target inside source, quotas, and structural verification.

**Important point:** When creating target directories via `Files.createDirectories`, attributes of the source directories **are not automatically preserved**. To preserve directory timestamps, attributes typically must be applied **after** child contents are copied; creating new entries can update the parent directory's timestamp.

### 7.2. Never Place `targetRoot` Inside `sourceRoot`

If copying a tree from `project/` to `project/backup/` without guards, traversal can encounter the newly created target tree itself, causing recursion loops or filling disk space. Ensure target **is not a descendant** of source under the path model in use, and watch out for symlinks/races.

This is a **directory tree** design problem, not just a matter of `COPY_ATTRIBUTES`; design it clearly before invoking `walkFileTree`.

## 8. Symbolic Links: Copying Link Target vs. the Link Itself

### 8.1. By Default `Files.copy` Follows Source Links

When source is a symbolic link and the provider supports it, `Files.copy` **follows the link by default** and copies **the file the link points to**. The target is normally a content copy of the link's target file, **not a symbolic link itself**.

If the goal is to copy **the symlink itself**, pass:

```java
Files.copy(
        sourceLink,
        targetLink,
        LinkOption.NOFOLLOW_LINKS);
```

This is an illustrative snippet on a symlink-supporting filesystem. With `NOFOLLOW_LINKS`, the source link is copied as a link if supported by the provider; if combined with `COPY_ATTRIBUTES`, copying link metadata **may be ignored** depending on implementation.

### 8.2. Target May No Longer Point to the Same Place

A symbolic link can store a **relative** target. If the link itself is copied elsewhere, its target string stays the same yet **is resolved relative to the new location**, potentially becoming a broken link or pointing somewhere else.

Therefore, "successfully copying a symlink" **does not mean** preserving physical reference semantics. When moving entire filesystem trees, explicitly decide whether to preserve links, follow links, or skip links.

### 8.3. `REPLACE_EXISTING` Encountering a Target Symlink

If target is already a symbolic link, `REPLACE_EXISTING` replaces **the link entry itself** per specification, rather than overwriting the physical file the link points to. This differs from assuming "writing to a link path modifies the link's target file".

For paths from untrusted sources, assess symlink traversal and race conditions rather than treating `NOFOLLOW_LINKS` as a universal sandbox for the entire I/O pipeline.

## 9. `REPLACE_EXISTING` Does Not Mean Atomic Copy

### 9.1. By Default, an Existing Target Fails the Copy

```java
Path result = Files.copy(source, target);
```

If target already exists, `Files.copy` fails by default (except when source and target are determined to be **the same file**, in which case copying can complete as a no-op). On standard filesystems you may see `FileAlreadyExistsException`, though the API designates that specific class as an **optional specific exception**; handle general `IOException` per contract.

### 9.2. With `REPLACE_EXISTING`, the Old Target May Be Replaced

```java
Files.copy(
        source,
        target,
        StandardCopyOption.REPLACE_EXISTING);
```

If target is a **non-empty directory**, the provider generally cannot replace it with a file and may throw `DirectoryNotEmptyException` or another `IOException`. Do not use `REPLACE_EXISTING` without overwrite controls when target holds important data.

For security, target selection must use authorized paths; `REPLACE_EXISTING` can delete/replace entries at the destination per provider rules.

### 9.3. File Copy Is Not Atomic

The Java API states clearly:

- `Files.copy(Path,Path,...)` is **not an atomic operation**.
- If copy throws `IOException`, target **may already have been created incompletely**, or some metadata may remain uncopied.
- With `REPLACE_EXISTING`, checking existence and creating the replacement target **may not be atomic** with respect to other filesystem operations.
- There is no promise that readers only ever observe "all old content" or "all new content" while copying is in progress.

**Operational consequence:** when copying critical config files or files read by other processes, use a consistent publish/replace workflow rather than simply adding `COPY_ATTRIBUTES` and `REPLACE_EXISTING`.

## 10. Safer Copy Design: Staging, Verification, and Publishing

When users must never see a partially written target file, consider:

1. Create a **temp file in the same directory / same filesystem** as target via `Files.createTempFile(...)`.
2. Copy source data into staging with appropriate metadata options.
3. Verify required content/attributes. If source can mutate concurrently, use a snapshot strategy or appropriate logical locking.
4. Move staging to target via `Files.move(..., StandardCopyOption.ATOMIC_MOVE)` **if supported by the provider**.
5. If the provider does not support atomic move, pick a fallback policy **explicitly marked non-atomic**, or fail if atomicity is mandatory.
6. When copy/move fails, clean up the task-owned staging file without ignoring cleanup errors.

### 10.1. Conceptual Pattern

```java
Path parent = target.toAbsolutePath().getParent();
Path staging = Files.createTempFile(
        parent, ".copy-", ".partial");

try {
    Files.copy(
            source,
            staging,
            StandardCopyOption.REPLACE_EXISTING,
            StandardCopyOption.COPY_ATTRIBUTES);

    // Verify content/attributes per contract here.

    Files.move(
            staging,
            target,
            StandardCopyOption.ATOMIC_MOVE);
} finally {
    Files.deleteIfExists(staging);
}
```

This is **illustrative code, not a complete production utility**. Preconditions: `target` belongs to a real directory with permission to create staging; `source` and `target` are validated, and both exceptions and cleanup must be properly managed.

Key points to understand:

- The newly created `staging` file **already exists**, which is why the example uses `REPLACE_EXISTING` when copying source into staging. Creating it first and calling `copy(source,staging)` without options would fail because target already exists.
- `ATOMIC_MOVE` can throw `AtomicMoveNotSupportedException`, e.g., across file stores or providers. Atomicity and how an already-existing target is handled depend on implementation per spec.
- When `ATOMIC_MOVE` is passed, other move options **are ignored** per the Java API; do not assume adding `REPLACE_EXISTING` alongside `ATOMIC_MOVE` establishes a universal overwrite rule on all providers.
- If `ATOMIC_MOVE` fails, the illustrative snippet propagates the error rather than silently falling back to a non-atomic move.
- `finally` may encounter an error deleting staging, so real applications need exception/suppressed management if both publishing and cleanup fail.
- `Files.move` is not identical to `Files.copy`: moving content and metadata has its own contract, and cross-provider moves have distinct limitations.

### 10.2. Cross-Provider Copies Cannot Be Made Atomic by an Option Alone

`ATOMIC_MOVE` is an option for `Files.move`, **not `Files.copy`**. There is no universal `ATOMIC_COPY` option for `Files.copy(Path,Path,...)` in the standard Java API.

Copying from filesystem A to B may require streaming actual data between two storage locations. During that time, readers on B cannot be assumed immune from seeing an incomplete target file.

Staging **directly on the target filesystem**, verifying, and then publishing narrows the incomplete-file window seen by normal readers. However, that strategy provides atomicity only if **the publish step is supported atomically by the provider per contract** and specific conditions are met.

## 11. Complete Java 17+ Program: Two Providers and Real Limits

This example creates a **dedicated temporary directory**, copies on the default filesystem, and then creates a ZIP filesystem via `FileSystems.newFileSystem` to copy to a different provider. It uses strictly **self-created** paths; after the ZIP filesystem closes, the entire temporary workspace is deleted.

Behaviors verified by the program:

1. Same-filesystem copy has equal content and preserves `lastModifiedTime` in the **test environment**.
2. Copying without options to an existing target is rejected; with `REPLACE_EXISTING`, replacement succeeds.
3. Source and ZIP target belong to **different providers**, yet file contents still copy.
4. `BasicFileAttributes` can be read on the ZIP file; the program **does not claim all POSIX/ACL attributes exist** in ZIP.
5. Calling `Files.copy(sourceDirectory, targetDirectory)` creates an empty target directory **without copying child files**.
6. All key logic assertions end with `checks=PASS`.

Create file **`CopyAttributesDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.*;
import java.time.Instant;
import java.util.Arrays;
import java.util.Map;

public final class CopyAttributesDemo {

    static void check(boolean ok, String detail) {
        if (!ok) throw new AssertionError(detail);
    }

    static boolean sameBytes(Path a, Path b) throws IOException {
        return Arrays.equals(
                Files.readAllBytes(a),
                Files.readAllBytes(b));
    }

    static void deleteTree(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs)
                    throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException problem)
                    throws IOException {
                if (problem != null) throw problem;
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws IOException {
        Path workspace =
                Files.createTempDirectory("copy-attrs-");

        try {
            Path source = workspace.resolve("source.txt");
            Files.writeString(
                    source, "hello UTF-8",
                    StandardCharsets.UTF_8);

            Files.setLastModifiedTime(
                    source,
                    FileTime.from(Instant.parse(
                            "2024-01-02T03:04:06Z")));

            Path same = workspace.resolve("same.txt");
            Files.copy(
                    source,
                    same,
                    StandardCopyOption.COPY_ATTRIBUTES);

            boolean sameContent = sameBytes(source, same);
            boolean sameTime =
                    Files.getLastModifiedTime(source).equals(
                            Files.getLastModifiedTime(same));

            System.out.println("same.content=" + sameContent);
            System.out.println("same.lastModified=" + sameTime);

            boolean existingRejected = false;
            try {
                Files.copy(source, same);
            } catch (IOException expected) {
                existingRejected = true;
            }
            System.out.println(
                    "existing.rejected=" + existingRejected);

            Files.writeString(
                    same, "old", StandardCharsets.UTF_8);

            Files.copy(
                    source,
                    same,
                    StandardCopyOption.REPLACE_EXISTING);

            System.out.println(
                    "replaced.content=" + sameBytes(source, same));

            Path zipLocation =
                    workspace.resolve("archive.zip");

            try (FileSystem zipFs = FileSystems.newFileSystem(
                    zipLocation, Map.of("create", "true"))) {

                Path zipTarget = zipFs.getPath("/copied.txt");

                Files.copy(
                        source,
                        zipTarget,
                        StandardCopyOption.COPY_ATTRIBUTES);

                boolean distinctProvider =
                        !source.getFileSystem().provider().getClass()
                            .equals(
                              zipTarget.getFileSystem().provider().getClass());

                System.out.println(
                        "different.provider=" + distinctProvider);
                System.out.println(
                        "cross.content=" + sameBytes(source, zipTarget));

                BasicFileAttributes attrs = Files.readAttributes(
                        zipTarget,
                        BasicFileAttributes.class);

                System.out.println(
                        "cross.regularFile=" + attrs.isRegularFile());

                Path sourceDirectory = Files.createDirectory(
                        workspace.resolve("folder"));

                Files.writeString(
                        sourceDirectory.resolve("child.txt"),
                        "child",
                        StandardCharsets.UTF_8);

                Path zipDirectory = zipFs.getPath("/folder");
                Files.copy(sourceDirectory, zipDirectory);

                System.out.println(
                        "directory.created="
                                + Files.isDirectory(zipDirectory));
                System.out.println(
                        "directory.childCopied="
                                + Files.exists(
                                     zipDirectory.resolve("child.txt")));

                check(distinctProvider
                        && sameContent
                        && sameTime
                        && existingRejected
                        && sameBytes(source, zipTarget)
                        && attrs.isRegularFile()
                        && Files.isDirectory(zipDirectory)
                        && !Files.exists(
                                zipDirectory.resolve("child.txt")),
                      "copy checks failed");
            }

            System.out.println("checks=PASS");
        } finally {
            deleteTree(workspace);
        }
    }
}
```

Compile and run with JDK 17+ containing the ZIP filesystem provider (e.g., full JDK):

```bash
javac -encoding UTF-8 CopyAttributesDemo.java
java CopyAttributesDemo
```

**Verified stdout on the test filesystem:**

```text
same.content=true
same.lastModified=true
existing.rejected=true
replaced.content=true
different.provider=true
cross.content=true
cross.regularFile=true
directory.created=true
directory.childCopied=false
checks=PASS
```

### 11.1. Do Not Overgeneralize the Output to Every Filesystem

- `same.content=true`: the two small files have identical bytes in the test. This checks **content**, not metadata.
- `same.lastModified=true`: the default filesystem on the **test run** preserved the timestamp value when copying with `COPY_ATTRIBUTES`. The API still permits **precision loss** on other file stores; running on another provider could print `false` without necessarily violating the spec.
- `existing.rejected=true`: default copy to an existing target is rejected. The code catches general `IOException` instead of asserting every provider throws the same specific subclass.
- `replaced.content=true`: `REPLACE_EXISTING` permits replacing existing target content in this scenario.
- `different.provider=true`: source `Path` and ZIP `Path` belong to different provider classes.
- `cross.content=true`: copying through the ZIP provider preserves bytes. No output line claims **all attributes** also match.
- `cross.regularFile=true`: basic attributes can be read and confirm the entry is a regular file in ZIP; this does not mean POSIX permissions or ACLs match the source disk.
- `directory.created=true` / `directory.childCopied=false`: proves directory copy **does not automatically traverse and copy child files**.
- `checks=PASS`: key conditions were asserted; OS-generated temporary filenames **are not printed**.

**Environment note:** The code needs permissions to create/delete temporary directories and an active ZIP provider. It does not prove every volume/network drive/permission set allows `Files.copy` or `Files.setLastModifiedTime` to succeed. On custom Java runtime images missing `jdk.zipfs`, run on a JDK containing this provider.

### 11.2. Why Not Print a Fixed `lastModifiedTime` from ZIP?

The goal is to prove **files can be copied across providers** and **exact metadata equality must not be assumed**. Printing `zipTarget.lastModifiedTime == source.lastModifiedTime` and asserting `true` would turn a capability/precision detail of the ZIP provider into a false universal rule. The example checks only what **the API actually guarantees and the test provider satisfies**.

## 12. When Must Metadata Be Copied Manually?

Ask based on actual requirements, not by the sheer number of attributes the source machine exposes.

### 12.1. Long-Term Archival Backups

If this is a backup requiring full restoration, metadata may be business data:

- Timestamps and precision per contract.
- Permissions/ACLs/owners or identity mappings between two systems.
- Symlinks, directory structures, and relative paths.
- Extended attributes, application metadata, and checksums.
- Hard links and restoring multi-name references to the same inode/file.
- Versioning/consistency when source changes concurrently.

`Files.copy(...COPY_ATTRIBUTES)` is **not a complete backup solution** in all the senses above. Design backup formats, metadata manifests, and restore mechanisms per platform/target storage.

### 12.2. Publishing Config Files / Assets

If the primary need is producing a UTF-8 config file, you may only need **accurate content** and target permissions applied per policy. Copying source owner/ACL may be **unnecessary or undesirable**.

Stage in the target directory, verify bytes, set needed permissions, and publish via move if supported. When copying fails, never leave a half-written file visible to other components.

### 12.3. Transferring Files to ZIP or Object Storage

ZIP has its own metadata; object storage may lack POSIX permissions, directory entries, or symlinks in the same sense. If business rules require retaining metadata, store it separately in a **manifest** (e.g., JSON with explicit key/type/timestamp/permission mappings) and inspect destination capabilities on extraction/restore.

**Never serialize platform-specific attribute strings and claim they apply intact across all OSes.** For instance, a POSIX permission string does not automatically map to a Windows ACL under a single universal standard.

## 13. Error Handling: Do Not Confuse "Copy Finished" with "Met Requirements"

### 13.1. Typical Failures

| Scenario | Possible Behavior | Recommended Handling |
| --- | --- | --- |
| Source missing | `NoSuchFileException` or equivalent `IOException` | Report source error; do not create fake output |
| Target exists without replace | `FileAlreadyExistsException` (provider-dependent) | Stop or overwrite per confirmed policy |
| Target is non-empty directory | `DirectoryNotEmptyException`/`IOException` | Do not overwrite directory tree unintentionally |
| Insufficient write permission | `AccessDeniedException` or other `IOException` | Check permissions, do not ignore error |
| Copy attributes unsupported at target | Attributes may copy partially, or error may occur depending on case | Re-read critical metadata; provide intentional fallback |
| Cross-provider unsupported option | `UnsupportedOperationException` or equivalent error | Detect capability, do not assume support |
| Source mutates during copy | Content/metadata may not come from same snapshot | Design snapshot/locking if consistency is required |
| I/O interrupted mid-way | Target may exist with incomplete bytes | Do not publish; inspect and clean staging |
| Symlink mutated concurrently | May affect actual file read/written | Control root, permissions, and races |
| Missing ZIP provider | Cannot open ZIP filesystem | Use JDK/runtime with provider or choose other storage |

### 13.2. Preserving Original Error When Cleanup Also Fails

If copying into staging fails, deleting staging inside `finally` can also throw `IOException`. Without careful handling, the cleanup error can mask the primary copy failure.

You can wrap staging in an `AutoCloseable` owning the temp file and use `try-with-resources` so Java attaches `close()` errors to `getSuppressed()` of the primary exception. Or handle cleanup with equivalent structure, never swallowing critical errors without an explicit policy.

**Do not treat `Files.deleteIfExists` as proof that "cleanup cannot fail"**: it ignores only the path-not-found case; other I/O errors can still occur.

## 14. Security and Target Attributes

### 14.1. `COPY_ATTRIBUTES` Is Not an Access-Control Security Mechanism

A source file with broad permissions or metadata from another machine should not be blindly carried over to production. Define **least privilege** and owner mappings for the target environment.

If a file must be private, set permissions at creation/write time or right before publish as supported by the provider; **do not rely on public temp directories**, and do not trust `COPY_ATTRIBUTES` to adjust every ACL properly.

### 14.2. Race Conditions on Source/Target

If source or target resides in a directory others can modify, `Files.exists` followed by `Files.copy` does not form an atomic transaction. Symlinks can switch targets or entries can be swapped between steps.

With untrusted data, control root directories, normalize/validate paths per policy, restrict OS permissions, and consider race-resistant APIs (like `SecureDirectoryStream` when supported by the provider). `NOFOLLOW_LINKS` on **source copy** does not solve all target-path safety issues.

### 14.3. When Content Integrity Verification Is Needed

Use `Files.mismatch` or checksums read from the **completed target file**, while recognizing the source could change during verification. For cross-machine transfers or remote storage, use a manifest/checksum over a fixed snapshot and compare results after copying.

**Distinguish:** verified bytes ≠ verified metadata; verified metadata ≠ verified permissions; and verified permissions ≠ race-free execution.

## 15. Test Suite Needed Before Production Use

### 15.1. Matrix by File Store / Provider

| Test Case | What Must Be Proven? |
| --- | --- |
| Same filesystem, new target | Content copies; required metadata is verified |
| Target exists, no replace | Error reported; old target not deleted against policy |
| Target exists, replace allowed | Replacement works per provider; not assumed atomic |
| `COPY_ATTRIBUTES` on same provider | Last-modified-time within supported resolution |
| `COPY_ATTRIBUTES` across providers | Attribute availability/precision verified |
| Source is a directory | Target directory created empty, entries not auto-copied |
| Tree copy via `walkFileTree` | Tree and critical metadata per contract preserved |
| Default symlink | Target file copied, not confused with link |
| `NOFOLLOW_LINKS` | Link entry copied if provider supports; link target meaningful |
| Source mutated | Clear snapshot/retry/abort policy |
| Target disk full | No half-written file published; proper staging cleanup |
| Unsupported POSIX/ACL attributes | Error reported or fallback used; copy success not treated as complete |
| Large or sparse files | Verify bytes, quotas, performance, and logical size |
| Real ZIP/file store/network | Integration tests on every provider the product supports |

### 15.2. Do Not Write Tests Relying on Unspecified Provider Details

A test asserting "copying into ZIP must preserve `creationTime` to the exact microsecond" easily becomes a **wrong-contract** test.

Better test:

1. Identify the application's **mandatory metadata set**.
2. Check whether both file stores **can store/read** that metadata.
3. Copy with `COPY_ATTRIBUTES`.
4. Read back **each mandatory attribute**, comparing within supported precision and semantics.
5. If unsupported, verify the application **does not silently report full success**, instead failing or applying an appropriate fallback.

**Avoid a single boolean `copied=true` covering content, permissions, and ACLs.** A result object holding separate flags `contentCopied`, `metadataVerified`, and `permissionsVerified` is clearer when the system genuinely requires multi-dimensional guarantees.

## 16. Common Mistakes

| Mistake | Why Is It Wrong? | How to Fix |
| --- | --- | --- |
| Thinking `Files.copy` copies all attributes by default | API does not require copying attributes by default | Pass `COPY_ATTRIBUTES` when needed and verify |
| Assuming `COPY_ATTRIBUTES` preserves all ACLs/owners | Supported attributes depend on filesystem/provider | Check capabilities and actual target attributes |
| Comparing exact timestamps across different volumes | Precision can be lost | Define tolerance/precision per contract |
| Thinking a successful file copy is atomic | `Files.copy` is not atomic | Staging + publish move if provider supports |
| Thinking `REPLACE_EXISTING` means atomic replace | Replacing a file is not guaranteed atomic | Do not use for transactional needs without publish step |
| Thinking copying a directory copies all child files | Only creates an empty directory | Use `Files.walkFileTree` and a visitor |
| Treating `NOFOLLOW_LINKS` + `COPY_ATTRIBUTES` as a symlink metadata guarantee | Copying link attributes may be skipped | Verify provider/symlink behavior per contract |
| Confusing stream-copy with path-copy | Streams carry no source file metadata | Use the `Path→Path` overload |
| Returning success even though required attribute copy failed | App violates metadata contract | Read back each critical attribute |
| Assuming ZIP entry paths follow Unix semantics | ZIP is a provider with its own limits | Test real capabilities instead of guessing from names |
| Comparing only `Files.size` to conclude equal bytes | Two files with different content can have equal size | Compare bytes / `mismatch` / checksum |
| Leaving source with mutable symlinks uncontrolled | Races and inconsistent data | Snapshot/permissions/path policy |
| Copying a tree into a child of the source itself | Risk of loops or overflow | Validate roots and topology |
| Cleaning staging in `finally` and losing copy error | Cleanup exception can mask primary error | Use suppressed exceptions / appropriate policy |
| Never running cross-provider tests | Behavior known only on one volume | Test all supported real volumes/providers |

## 17. Review Questions

**Question 1.** Does `Files.copy(source, target)` always copy `lastModifiedTime`?  
**Answer:** No. To request copying metadata, use `StandardCopyOption.COPY_ATTRIBUTES`; even then, capability and precision depend on the source/target stores.

**Question 2.** With `COPY_ATTRIBUTES`, what is specified at minimum?  
**Answer:** Attempt to copy `last-modified-time` if both source and target support it. Other attributes and timestamp precision depend on the provider/file store.

**Question 3.** When is `NOFOLLOW_LINKS` used?  
**Answer:** When you want to copy **the symbolic link itself** instead of the file it points to, provided the provider supports it.

**Question 4.** Can `COPY_ATTRIBUTES` automatically translate Windows ACLs to POSIX or vice versa?  
**Answer:** There is no general guarantee. Permission mapping, view support, and separate security policies are required.

**Question 5.** Does `Files.copy` copy directory trees?  
**Answer:** No. For a directory source, a single call creates an **empty** target directory; copying a tree requires `walkFileTree` and handling each entry.

**Question 6.** Why doesn't `REPLACE_EXISTING` eliminate the risk of half-written files?  
**Answer:** File copying is not atomic; I/O failures can leave target incomplete in bytes or missing metadata. Replace is only a policy toward an existing target.

**Question 7.** When copying through a ZIP provider, do matching bytes prove metadata is also intact?  
**Answer:** No. You must read back required metadata in the ZIP and determine which attributes are supported.

**Question 8.** Can `ATOMIC_MOVE` be used on `Files.copy` itself?  
**Answer:** No. `ATOMIC_MOVE` is a `Files.move` option; it can be used during the staging publish step if supported by the provider.

**Question 9.** What should be done if `FileStore.supportsFileAttributeView("posix")` returns false?  
**Answer:** Do not perform operations requiring the POSIX view while assuming success; choose a documented fallback, alternative mapping, or fail per contract.

**Question 10.** Does the Java API allow copying a file from source to a target on a different provider?  
**Answer:** Yes. `Files.copy(Path,Path,...)` allows target to belong to a different provider, though supported attributes/options may differ.

## 18. Pre-Deployment Checklist

- [ ] Distinguished **copying bytes** from **copying metadata/permissions/symlinks**.
- [ ] Used the right `Files.copy(Path, Path, CopyOption...)` overload.
- [ ] Verified whether target may already exist and whether replacement is allowed.
- [ ] If metadata is needed, requested `COPY_ATTRIBUTES` and **read back** mandatory attributes.
- [ ] Accounted for differing timestamp resolutions across file stores.
- [ ] Checked `BasicFileAttributes` and provider POSIX/DOS/ACL capabilities if business rules require them.
- [ ] Did not treat a single successful copy boolean as proof all metadata matches.
- [ ] Defined policy when an attribute view is unsupported or caller lacks permission to set attributes.
- [ ] If copying directories, implemented custom traversal; never assumed automatic recursion.
- [ ] Decided whether to copy symlinks or follow symlinks; considered new resolution of relative links.
- [ ] Handled `IOException` and partially copied target states.
- [ ] If atomic publish is needed, used staging on target filesystem and checked `ATOMIC_MOVE`.
- [ ] Did not rely on `REPLACE_EXISTING` to guarantee atomicity.
- [ ] Enforced path-input, root, symlink, and race protections per trust model.
- [ ] Tested on same filesystem and **real cross-providers** supported by the product.
- [ ] Properly closed and cleaned up staging/ZIP filesystems/streams across their lifecycles.

## 19. Conclusion and Official Documentation

**`Files.copy(source, target, COPY_ATTRIBUTES)` is a request to attempt preserving attributes, not a promise to clone every aspect of a file across all file systems.** A file may copy its contents while losing ACLs, owner, timestamp precision, or specialized properties when moving to another provider.

To use it correctly: define which attributes are genuinely mandatory, inspect source/target providers, copy and **read back target**, handle unsupported metadata gracefully, and remember `Files.copy` is **neither atomic nor recursive on directories**. For data requiring high consistency, build a staging/verify/publish workflow grounded in the target filesystem's real capabilities.

### Current Oracle/OpenJDK Reference Documentation

- [Java SE 17 — `java.nio.file.Files.copy(Path,Path,CopyOption...)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#copy(java.nio.file.Path,java.nio.file.Path,java.nio.file.CopyOption...)): `REPLACE_EXISTING`, `COPY_ATTRIBUTES`, `NOFOLLOW_LINKS`, directory copy, symlinks, and non-atomic copy.
- [Java SE 17 — `java.nio.file.StandardCopyOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardCopyOption.html): enum of `REPLACE_EXISTING`, `COPY_ATTRIBUTES`, `ATOMIC_MOVE`.
- [Java SE 17 — `java.nio.file.FileStore`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html): verifying file store capabilities, `supportsFileAttributeView`.
- [Java SE 17 — `java.nio.file.attribute.BasicFileAttributes`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): basic metadata and support conditions.
- [Java SE 17 — `java.nio.file.attribute.FileTime`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/FileTime.html): file timestamps and resolution.
- [Java SE 17 — `Files.move`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#move(java.nio.file.Path,java.nio.file.Path,java.nio.file.CopyOption...)): `ATOMIC_MOVE` and limits during publish/replace.
- [Java SE 17 — `FileSystems.newFileSystem`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): creating a filesystem from ZIP/JAR via installed providers.
