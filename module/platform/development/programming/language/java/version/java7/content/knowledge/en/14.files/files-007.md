# Copying Files and Target-Exists Policies with `Files.copy`

**Topic:** Java 7 — `Files`  
**Lesson:** Copying Files and Target-Exists Policies  
**Environment:** Java 17+; `java.nio.file.Files.copy` and `CopyOption` remain current standard Java APIs. This article uses explicit UTF-8, temporary directories for hands-on examples, and does not rely on OS-specific details not guaranteed by the API.

## 1. The Real Problem: Copy Succeeding vs. Being Allowed to Replace

There are two **distinct** questions when copying a file:

1. Where are source and target, and is the data copied?
2. **If the target already exists**, must the program **fail**, **replace**, **keep the existing file**, or switch to a different filename?

This lesson focuses on the second question. It is a major business decision: silently overwriting can destroy user data, while rejecting every duplicate filename can break config updates or report exports.

**Default behavior of `Files.copy(Path, Path)`:** if the target already exists and source/target are not recognized as the same file, the operation normally **fails with `FileAlreadyExistsException`**. It **does not automatically overwrite**.

To allow replacing the target file, pass `StandardCopyOption.REPLACE_EXISTING`. This is an **explicit** choice with consequences for old data and must be backed by application policy.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

// Copy and reject if target already exists:
Files.copy(source, target);

// Intentionally replace existing target:
Files.copy(source, target, StandardCopyOption.REPLACE_EXISTING);
```

This is a **snippet** inside a method that declares/handles `IOException`; `source` and `target` are `Path` variables. Creating a `Path` does not create a file. `Files.copy` performs the actual I/O.

> **Design rule:** do not turn every copy call into `REPLACE_EXISTING` "just to avoid errors". Choose the policy based on ownership, user expectations, idempotency, data versioning, and acceptable data-loss tolerance.

## 2. API Signatures and Related `CopyOption` Values

Common overloads of `java.nio.file.Files`:

```java
// Source and target paths:
static Path copy(Path source, Path target, CopyOption... options)
        throws IOException;

// Data from an InputStream to a Path:
static long copy(InputStream in, Path target, CopyOption... options)
        throws IOException;

// Data from a Path to an OutputStream:
static long copy(Path source, OutputStream out)
        throws IOException;
```

These are **abbreviated API signatures**, not a standalone Java file. The three overloads do not share the exact same set of options or the same stream-ownership contract. `Path → Path` is the lesson's focus; stream variants are explained in Section 8.

### 2.1. Three Main Options for `Path → Path`

| Option | Meaning | Notes |
| --- | --- | --- |
| No option passed | Do not allow replacing an existing target in standard cases | When target exists, typically throws `FileAlreadyExistsException` |
| `StandardCopyOption.REPLACE_EXISTING` | If target exists, allow replacement per provider contract | Can still fail, notably for non-empty directories, permissions, locks, or I/O errors |
| `StandardCopyOption.COPY_ATTRIBUTES` | Request copying supported file attributes | Exact attribute set varies by provider; do not assume all metadata copies on all systems |
| `LinkOption.NOFOLLOW_LINKS` | When source is a symbolic link, do not follow the link; may copy the link itself | Support/creation of links depends on filesystem; needs a separate security policy |

`CopyOption` is a marker interface for options supported by copy operations; `StandardCopyOption` and `LinkOption` are used according to the specific API. **Not every option is valid on every overload**: for instance, `COPY_ATTRIBUTES` is not an option designed for `Files.copy(InputStream, Path, ...)` the way it is for `Path → Path`.

### 2.2. Why Is There No `COPY_IF_ABSENT` Option?

**Omitting `REPLACE_EXISTING`** is the natural way to request **not replacing an existing file**. If code wants to treat "already exists" as a valid state, catch `FileAlreadyExistsException` and verify business requirements rather than wishing for a hypothetical `CopyOption` like `COPY_IF_ABSENT`.

**There is no `ATOMIC_COPY` option in `Files.copy`.** `StandardCopyOption.ATOMIC_MOVE` is for `Files.move`, not a general option for copying. Passing `ATOMIC_MOVE` to `Files.copy` can cause `UnsupportedOperationException` or another provider error.

## 3. Copy New and Copy Replace: Standalone Example

Create file `CopyExistingPolicyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class CopyExistingPolicyDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("copy-policy-");
        Path source = dir.resolve("source.txt");
        Path target = dir.resolve("target.txt");

        try {
            Files.writeString(
                    source, "alpha", StandardCharsets.UTF_8);
            Path returned = Files.copy(source, target);

            System.out.println(
                    "returned-target=" + returned.equals(target));
            System.out.println(
                    "first-content="
                    + Files.readString(
                        target, StandardCharsets.UTF_8));

            Files.writeString(
                    source, "beta", StandardCharsets.UTF_8);

            try {
                Files.copy(source, target);
                System.out.println("unexpected-overwrite");
            } catch (FileAlreadyExistsException ex) {
                System.out.println("existing-rejected=true");
            }

            System.out.println(
                    "target-preserved="
                    + Files.readString(
                        target, StandardCharsets.UTF_8));

            Files.copy(
                    source, target,
                    StandardCopyOption.REPLACE_EXISTING);

            System.out.println(
                    "replaced="
                    + Files.readString(
                        target, StandardCharsets.UTF_8));
            System.out.println(
                    "source-still="
                    + Files.readString(
                        source, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all CopyExistingPolicyDemo.java
java CopyExistingPolicyDemo
```

**Exact stdout:**

```text
returned-target=true
first-content=alpha
existing-rejected=true
target-preserved=alpha
replaced=beta
source-still=beta
```

**Step-by-step reading:**

1. `Files.createTempDirectory` creates an isolated test area, avoiding overwriting files used in the project.
2. Initially `target` does not exist, so `Files.copy(source,target)` creates the target file and returns `target` itself.
3. After updating source to `"beta"`, copying **without `REPLACE_EXISTING`** fails because `target` already exists; target content stays `"alpha"` in this test case.
4. Adding `REPLACE_EXISTING` permits replacement; target becomes `"beta"`.
5. Copy **does not delete source**. `Files.move` is the API for moving; do not confuse it with copy.
6. Cleanup uses `finally` and deletes target/source before deleting the directory. The example code never touches user files outside the temporary directory.

**Do not turn illustrative stdout into a guarantee for every failure case:** an in-progress copy can fail midway, leaving a newly created target file with incomplete content. `Files.copy` **does not guarantee atomicity** for the entire copy operation, especially when reading/writing many bytes.

## 4. Distinguishing `FileAlreadyExistsException` from Other Errors

In a real system, a copy call can fail for many reasons:

| Error or Condition | Example |
| --- | --- |
| `FileAlreadyExistsException` | Target already exists in no-replace mode |
| `NoSuchFileException` | Source does not exist or a path component is missing |
| `AccessDeniedException` | Insufficient permissions to read source or write target |
| `DirectoryNotEmptyException` | Attempting to replace/delete a non-empty target directory when provider rejects it |
| Other `FileSystemException` / `IOException` | I/O error, read-only filesystem, resource in use/locked, out of disk space |
| `SecurityException` | Security policy in certain environments |
| `UnsupportedOperationException` | Unsupported copy option or capability |

`FileAlreadyExistsException` extends `FileSystemException` → `IOException`. When implementing a "fail on duplicate if exists" policy, catch the **specific** type first, then let other I/O errors be handled/propagated at the right layer.

Do not catch every `IOException` and treat it as "target file already exists":

```java
try {
    Files.copy(source, target);
} catch (FileAlreadyExistsException ex) {
    // Policy: report name already in use, return HTTP 409 if appropriate.
} catch (IOException ex) {
    // Policy: report other I/O error, preserve cause and let system handle it.
}
```

This is a snippet inside a method that has the appropriate variables and imports. `HTTP 409 Conflict` is just one example of mapping a domain error to HTTP, not a mandatory rule of the `Files` API.

### 4.1. Distinguishing "Do Not Overwrite" from "Skip"

By default, `Files.copy` **does not silently skip** when the target file collides; it throws an error. If business rules specify "if it already exists, consider it a success", clarify: **what already exists?**

- Does the target have the same checksum/content?
- Does the target have the same version and schema?
- Is the source newer data?
- Could two processes concurrently modify the target file?
- Do you need to prevent accidentally skipping a different file with the same name?

A `catch (FileAlreadyExistsException ignored) {}` handler can be valid for a content-addressed cache with proper verification mechanisms. However, it should **not** be applied by default to mutable data needing updates; it can mask a serious divergence.

## 5. Existence Policies: Fail, Replace, Versioned, Verify

Policies should be given clear names at the application layer:

| Policy | Meaning | Example |
| --- | --- | --- |
| **Fail if exists** | Existing target is an error | Fresh upload, creating backups with unique IDs |
| **Replace existing** | Target content is allowed to be replaced | Regenerating application-owned artifacts |
| **Versioned target** | Create a new name/version instead of overwriting | Report history and snapshots |
| **Verify and reuse** | Treat "already exists" as valid only when content and required metadata match | Hash-keyed cache or immutable artifacts |
| **User-confirmed replace** | Requires explicit user/transaction policy decision | Overwriting user documents |
| **Staged replace** | Copy to a temporary file first; only after success move to target | Reducing window of incomplete target during updates |

`REPLACE_EXISTING` implements **only one part** of a replacement policy: it allows the operation to attempt replacing the target. It does not automatically provide versioning, backups, audit trails, rollback, or checksum verification.

### 5.1. Example Expressing Policy as Readable API

Create file `NamedCopyPolicyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class NamedCopyPolicyDemo {
    enum ExistingPolicy {
        FAIL_IF_EXISTS,
        REPLACE_EXISTING
    }

    static Path copy(Path source, Path target,
            ExistingPolicy policy) throws IOException {
        return switch (policy) {
            case FAIL_IF_EXISTS ->
                    Files.copy(source, target);
            case REPLACE_EXISTING ->
                    Files.copy(
                        source, target,
                        StandardCopyOption.REPLACE_EXISTING);
        };
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("named-copy-");
        Path source = dir.resolve("source.txt");
        Path target = dir.resolve("target.txt");

        try {
            Files.writeString(
                    source, "v1", StandardCharsets.UTF_8);
            copy(source, target, ExistingPolicy.FAIL_IF_EXISTS);
            System.out.println(
                    "created="
                    + Files.readString(
                        target, StandardCharsets.UTF_8));

            Files.writeString(
                    source, "v2", StandardCharsets.UTF_8);

            try {
                copy(source, target,
                     ExistingPolicy.FAIL_IF_EXISTS);
            } catch (FileAlreadyExistsException ex) {
                System.out.println("fail-policy=conflict");
            }

            copy(source, target,
                 ExistingPolicy.REPLACE_EXISTING);
            System.out.println(
                    "replace-policy="
                    + Files.readString(
                        target, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all NamedCopyPolicyDemo.java
java NamedCopyPolicyDemo
```

```text
created=v1
fail-policy=conflict
replace-policy=v2
```

**Benefit:** the enum name states caller intent clearly. When adding a `VERSIONED` or `VERIFY_SAME_CONTENT` policy, code must build its own flow instead of trying to "invent" a `CopyOption` that does not exist in Java.

In public APIs, you can also choose **not to expose policy** and always enforce no-overwrite if that is an invariant requirement. When replacement is needed, provide a method named `replaceReport(...)` and enforce higher authorization.

## 6. `REPLACE_EXISTING` Does Not Mean "Always Able to Overwrite"

When passing `REPLACE_EXISTING`, you ask `Files` to attempt replacing the target **per provider capability**. Success is not guaranteed in these cases:

- Target is a non-empty directory that cannot be replaced under filesystem rules.
- The process lacks write permission or permission to modify entries in the parent directory.
- The file is open/locked by another application, especially where the OS enforces strict sharing/locking.
- Source is unreadable or source is a special file/provider with different semantics.
- Parent path does not exist or is altered mid-operation.
- Data exceeds quota/disk space or the filesystem encounters an error.
- The option is unsupported by the current provider.

**Do not handle this by deleting the target first and then copying in two separate operations** if you want to preserve old data when source fails:

```java
// Do not do this if the old file must be preserved:
// Files.deleteIfExists(target);
// Files.copy(source, target);
```

If `copy` fails after deletion, the old file is already gone. `REPLACE_EXISTING` avoids having to delete beforehand yourself, yet **`Files.copy` itself still does not promise atomic replace or rollback**. For high integrity needs, apply staging/validation before moving to target (Section 12).

### 6.1. Do Not Check `exists` First and Trust the Result Forever

Pattern:

```java
if (!Files.exists(target)) {
    Files.copy(source, target);
}
```

still suffers from a **TOCTOU race**: another thread/process can create `target` between `exists` and `copy`. Therefore:

- To avoid overwriting, call `Files.copy(source,target)` **directly** and catch `FileAlreadyExistsException`.
- To allow replacement, call `Files.copy(source,target,REPLACE_EXISTING)` and handle real exceptions.
- Pre-checks can serve UX/diagnostics, but do not replace the final operation with the right policy.
- For stronger security/transactions, control filesystem permissions and concurrency too; do not expect a single copy API to solve all races.

## 7. Copying a Directory Is Not Recursive

A common mistake: `Files.copy(sourceDir,targetDir)` **does not** automatically traverse the directory tree and copy all child files.

When source is a directory, the operation creates a **new directory at target**; **entries inside are not copied** by that single call.

Create file `CopyDirectoryNonRecursiveDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class CopyDirectoryNonRecursiveDemo {
    public static void main(String[] args)
            throws IOException {
        Path workspace =
                Files.createTempDirectory("copy-dir-");
        Path source = workspace.resolve("source");
        Path target = workspace.resolve("target");
        Path child = source.resolve("nested.txt");

        try {
            Files.createDirectory(source);
            Files.writeString(
                    child, "payload", StandardCharsets.UTF_8);

            Files.copy(source, target);

            System.out.println(
                    "target-is-dir="
                    + Files.isDirectory(target));
            System.out.println(
                    "source-child="
                    + Files.exists(child));
            System.out.println(
                    "target-child="
                    + Files.exists(target.resolve("nested.txt")));
            System.out.println(
                    "source-content="
                    + Files.readString(
                        child, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(child);
            Files.deleteIfExists(source);
            Files.deleteIfExists(workspace);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CopyDirectoryNonRecursiveDemo.java
java CopyDirectoryNonRecursiveDemo
```

```text
target-is-dir=true
source-child=true
target-child=false
source-content=payload
```

**Key takeaway:** `target-child=false` is the intended behavior, not a bug. If recursive copying is genuinely needed, use `Files.walkFileTree` with a `FileVisitor`, create corresponding target directories, and copy each file. Additional policies must be defined:

- If target already exists, reject, merge, or replace?
- Follow symbolic links or not?
- Detect symlink cycles?
- Copy file attributes?
- Handle individual errors or abort the whole operation?
- Roll back if only part of the tree was copied?
- Prevent source/target from overlapping or target from sitting inside source?

**Do not write `Files.copy(sourceDir, targetDir, REPLACE_EXISTING)` expecting tree merging.** `REPLACE_EXISTING` handles existence **of the target entry**, not turning the operation into a recursive copy. Replacing a non-empty target directory can also fail.

## 8. `InputStream` and `OutputStream` Overloads: Do Not Confuse Ownership

Beyond `Path → Path`, `Files.copy` also has:

- `Files.copy(InputStream in, Path target, CopyOption... options)`: reads bytes from an `InputStream` and writes to the target file, returning **the number of bytes copied (`long`)**.
- `Files.copy(Path source, OutputStream out)`: reads bytes from `source` and writes to an existing `OutputStream`, returning the byte count.

**There is no charset encoding/decoding in these overloads.** They copy **bytes**, without transcoding UTF-8 ↔ UTF-16 or interpreting file contents. If data is text and needs charset conversion, decode with the source charset and encode with the target charset using Reader/Writer or an appropriate codec.

**Ownership:** `Files.copy` does not automatically close the `InputStream`/`OutputStream` passed in by the caller. Whoever creates/owns the stream is responsible for closing or managing its scope per contract.

### 8.1. When Input Is `InputStream`, What If Target Exists?

`Files.copy(in,target)` rejects by default when target already exists, matching the no-overwrite policy. `StandardCopyOption.REPLACE_EXISTING` is an allowed option for the stream → path overload.

Do not carry all `CopyOption` values from `Path → Path` over to this overload: `COPY_ATTRIBUTES` and `NOFOLLOW_LINKS` **do not have the same meaning** when the source is a stream rather than a `Path` with filesystem attributes or symlinks.

### 8.2. Runnable Example: Stream Is Not Closed by `Files.copy`

Create `CopyInputStreamDemo.java`:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class CopyInputStreamDemo {
    static final class ProbeStream
            extends ByteArrayInputStream {
        boolean closed;

        ProbeStream(byte[] bytes) {
            super(bytes);
        }

        @Override
        public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("copy-in-");
        Path target = dir.resolve("target.txt");

        try {
            try (ProbeStream input = new ProbeStream(
                    "alpha".getBytes(StandardCharsets.UTF_8))) {
                long bytes = Files.copy(input, target);
                System.out.println("bytes=" + bytes);
                System.out.println(
                        "closed-by-files=" + input.closed);
            }

            System.out.println(
                    "first-text="
                    + Files.readString(
                        target, StandardCharsets.UTF_8));

            try (ProbeStream updated = new ProbeStream(
                    "beta".getBytes(StandardCharsets.UTF_8))) {
                Files.copy(
                        updated, target,
                        StandardCopyOption.REPLACE_EXISTING);
                System.out.println(
                        "replace-closed-by-files="
                        + updated.closed);
            }

            System.out.println(
                    "after-replace="
                    + Files.readString(
                        target, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CopyInputStreamDemo.java
java CopyInputStreamDemo
```

```text
bytes=5
closed-by-files=false
first-text=alpha
replace-closed-by-files=false
after-replace=beta
```

`Files.copy` does not close `input` internally. Here TWR actively closes `ProbeStream` on exiting the `try` block. `closed-by-files=false` is printed **before TWR closes**, specifically to distinguish ownership between the library operation and the caller.

In real applications, if the source is a network stream or an input tied to a file descriptor, forgetting `close()` can leak resources. Conversely, if a stream is merely **borrowed** from a framework, a helper method must not close it unless ownership was transferred.

### 8.3. Runnable Example: `Path → OutputStream`

Create `CopyOutputStreamDemo.java`:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class CopyOutputStreamDemo {
    static final class ProbeOutputStream
            extends ByteArrayOutputStream {
        boolean closed;

        @Override
        public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("copy-out-");
        Path source = dir.resolve("source.txt");

        try {
            Files.writeString(
                    source, "hello", StandardCharsets.UTF_8);

            try (ProbeOutputStream output =
                    new ProbeOutputStream()) {
                long bytes = Files.copy(source, output);
                System.out.println("bytes=" + bytes);
                System.out.println(
                        "closed-by-files=" + output.closed);
                System.out.println(
                        "payload="
                        + output.toString(StandardCharsets.UTF_8));
            }
        } finally {
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CopyOutputStreamDemo.java
java CopyOutputStreamDemo
```

```text
bytes=5
closed-by-files=false
payload=hello
```

With `Files.copy(Path,OutputStream)`, the API **has no destination path** to check whether it already exists; destination state is decided by the caller when **opening the stream** (e.g., opening a file append/truncate/no-overwrite), and copying simply writes into the supplied stream.

If the output is `FileOutputStream` or `Files.newOutputStream`, specify `OpenOption` explicitly when opening. `Files.copy` does not override `OutputStream` settings just because the source is a `Path`.

## 9. `COPY_ATTRIBUTES`: Requesting Metadata Preservation, Not an Absolute Clone

By default, metadata attributes such as last-modified time, permissions, owner, or ACLs **should not be assumed to match identically** between source and target.

With `Path → Path`, you can request:

```java
Files.copy(
        source, target,
        StandardCopyOption.COPY_ATTRIBUTES);
```

This is a snippet inside a method with `IOException` handling. `COPY_ATTRIBUTES` tells the provider to attempt copying a set of attributes; **the exact attribute set depends on the implementation and provider**.

Distinguish:

- **File contents:** bytes copied from source.
- **Basic file attributes:** some timestamps and basic properties may transfer per provider contract.
- **Permissions/owner/ACL/extended attributes:** not guaranteed to copy completely and uniformly across every filesystem.
- **File system identity:** two distinct entries, not the same inode/file ID by default just from copying.
- **Hard links/symlinks:** have their own semantics; do not treat all link types as equivalent.
- **Security metadata:** inspect results and policies if access permissions are a critical part of requirements.

### 9.1. Standalone Example: Requesting Attribute Copying

Create `CopyAttributesDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class CopyAttributesDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("copy-attrs-");
        Path source = dir.resolve("source.txt");
        Path target = dir.resolve("target.txt");

        try {
            Files.writeString(
                    source, "metadata", StandardCharsets.UTF_8);

            Files.copy(
                    source, target,
                    StandardCopyOption.COPY_ATTRIBUTES);

            System.out.println(
                    "content-same="
                    + Files.readString(
                        source, StandardCharsets.UTF_8)
                    .equals(Files.readString(
                        target, StandardCharsets.UTF_8)));
            System.out.println(
                    "size-same="
                    + (Files.size(source) == Files.size(target)));
            System.out.println(
                    "two-paths=" + !source.equals(target));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CopyAttributesDemo.java
java CopyAttributesDemo
```

```text
content-same=true
size-same=true
two-paths=true
```

The example asserts only **content/size** and that the copy takes place across two distinct paths, **without hardcoding** that `lastModifiedTime` or ACLs must match across all systems. To verify metadata, use `Files.readAttributes` on each supported environment and define what truly must be preserved.

**When copying across different providers**, attributes unsupported on the target may not copy or the operation may fail. Never "catch all exceptions and still report success" if a backup requires full metadata.

## 10. Symbolic Links: Following Source Links by Default vs. `NOFOLLOW_LINKS`

`Files.copy(source,target)` normally **follows a symbolic link at source** to copy the file the link points to. To copy **the symbolic link itself** as an entry, pass `LinkOption.NOFOLLOW_LINKS`:

```java
Files.copy(
        sourceLink, targetLink,
        LinkOption.NOFOLLOW_LINKS);
```

This is a snippet with two `Path` variables. When `sourceLink` is a symbolic link, the option asks **not to resolve it to the target file** during copy. Exact behavior and ability to create symbolic links at the destination depend on provider/permissions. On Windows, creating symlinks can depend on configuration/privileges and policy, so do not force a uniform stdout across all machines for symlink tests.

A sound workflow for linked resources must define:

1. Do you want to copy the content of **the pointed-to file**, or create a **new symlink**?
2. Are symlinks pointing outside trusted directories permitted?
3. Could source be replaced between inspection and opening?
4. If target is already a symlink, `REPLACE_EXISTING` may replace **the link target entry itself**, and should not be assumed to write through the link into the linked data.
5. Does the backup recipient need the real file or just a symlink that might break when moved to another machine?

**Do not treat `NOFOLLOW_LINKS` as a complete anti-traversal solution.** It only adjusts how **the final source** is handled per contract; parent directory components, race/TOCTOU, mount points, Windows reparse points, and access permissions still need proper controls.

If you want to reject all untrusted links completely, you typically need to validate roots and traversal against the real file system, run under restricted permissions, and avoid non-atomic check/write steps where external actors can mutate entries.

## 11. When Target Is a Directory or Locked File

If target already exists and is a **directory**, `REPLACE_EXISTING` is not equivalent to "delete the whole old tree and copy the new tree". Specifically, if the target directory is **non-empty**, the operation normally fails because it cannot be replaced like a regular file.

If target is an open file, behavior depends on OS, provider, and how processes opened their handles. One system may permit an operation where another rejects it due to a sharing violation. Test on the actual deployment platform.

**Operational tips:**

- When exporting into an existing directory, ensure the target is a **file path** (do not accidentally pass the directory).
- When **subdirectories** need to be created, call `Files.createDirectories` first; `Files.copy` does not automatically create missing parent directories.
- On `FileSystemException`, log the message/cause and relevant paths (with sensitive parts redacted) to distinguish permission errors, disk full, and sharing violations.
- Do not automatically retry infinitely. For locked files, use a bounded retry policy, backoff, and appropriate business context.
- Do not use `Files.exists(target)` to conclude "no file exists, safe to overwrite without options".

## 12. Copy to Temp Then Replace Target: Staged Replacement

`Files.copy(source,target,REPLACE_EXISTING)` may operate directly on the target path. If an error occurs mid-write, the API does not guarantee the target stays in either a complete old or complete new state.

A common strategy when updating important documents:

1. Determine the trusted target and parent directory.
2. Create a temporary file **in the same target directory**.
3. Copy source content into the temporary file.
4. Optionally verify size, checksum, schema, or signature before publishing.
5. Once ready, **move the temp file** to replace the target under a defined policy.
6. Clean up the temp file if errors occur.

**Very important:** staged replacement only narrows the window that can affect the target. If calling `Files.move(stage,target,REPLACE_EXISTING)`, Java **does not promise the move is always atomic**. You can try `ATOMIC_MOVE` if supported by the provider, though semantics when target already exists in atomic move mode **depend on implementation**; never claim portable atomic overwrite just by adding two flags.

### 12.1. Runnable Example: Stage Then Replace (Without Claiming Atomic)

Create `StagedCopyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public class StagedCopyDemo {
    static void stagedReplace(Path source, Path target)
            throws IOException {
        Path parent = target.toAbsolutePath().getParent();
        if (parent == null) {
            throw new IllegalArgumentException("target has no parent");
        }

        Path staging = Files.createTempFile(
                parent, ".stage-", ".tmp");
        try {
            Files.copy(
                    source, staging,
                    StandardCopyOption.REPLACE_EXISTING);

            Files.move(
                    staging, target,
                    StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(staging);
        }
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("stage-copy-");
        Path source = dir.resolve("source.txt");
        Path target = dir.resolve("target.txt");

        try {
            Files.writeString(
                    source, "version-2", StandardCharsets.UTF_8);
            Files.writeString(
                    target, "version-1", StandardCharsets.UTF_8);

            stagedReplace(source, target);

            System.out.println(
                    "target="
                    + Files.readString(
                        target, StandardCharsets.UTF_8));
            System.out.println(
                    "source="
                    + Files.readString(
                        source, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all StagedCopyDemo.java
java StagedCopyDemo
```

```text
target=version-2
source=version-2
```

**Why does copying into `staging` require `REPLACE_EXISTING`?** `Files.createTempFile` already **created an actual entry**. Calling `Files.copy(source, staging)` without options causes `staging` itself to trigger `FileAlreadyExistsException`! Here `staging` is a file the application just created and owns, so allowing replacement of it is intentional.

**Remaining limitations:**

- `Files.copy` into `staging` can still be interrupted, though before `move` the old `target` has not been touched by the copy. On failure, `finally` attempts to delete `staging`.
- `Files.move(..., REPLACE_EXISTING)` can fail depending on provider and target state. Do not claim "atomic rollback" without specific guarantees.
- If **atomic publish** is needed, verify provider support for `ATOMIC_MOVE`, handle `AtomicMoveNotSupportedException`, and define a separate policy when target already exists. Combining `ATOMIC_MOVE` with `REPLACE_EXISTING` does not automatically yield portable atomic overwrite.
- **Durability** after crash also depends on flushing/syncing data and directory metadata, filesystem, and OS. Even an atomic rename does not automatically mean data is safe on disk after power loss.
- With multiple writers, design version checks/concurrency control; "copy then move" does not decide which update wins.
- The target file should only be replaced if policy/permissions allow; staging is not a way to bypass security checks.

## 13. Copying and Integrity Verification

After copying, the application may need to verify the data copied properly.

**Different verification levels:**

- `Files.size(source) == Files.size(target)`: verifies size, **does not prove identical bytes**.
- `Files.mismatch(source,target) == -1`: on Java 12+, indicates no differing byte was found between the two files during that scan. Sources may change concurrently, so this is **not a transactional snapshot**.
- Cryptographic hashes like `SHA-256`: useful when digests are needed, but verify timing/policy and ensure source data is trusted. Two files having identical hashes is very strong evidence of identical content, yet does not verify origin/signature on its own.
- Metadata comparison: `COPY_ATTRIBUTES` and relevant file attributes; do not equate metadata with byte content.
- Schema/format validation: valid JSON/CSV/archive files need appropriate parsers/validators; identical bytes do not guarantee valid business content.

### 13.1. Runnable Example: `Files.mismatch`

Create `CopyVerifyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class CopyVerifyDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("copy-verify-");
        Path source = dir.resolve("source.txt");
        Path target = dir.resolve("target.txt");

        try {
            Files.writeString(
                    source, "abc", StandardCharsets.UTF_8);
            Files.copy(source, target);

            System.out.println(
                    "size-equal="
                    + (Files.size(source) == Files.size(target)));
            System.out.println(
                    "bytes-equal="
                    + (Files.mismatch(source, target) == -1L));

            Files.writeString(
                    target, "abd", StandardCharsets.UTF_8);
            System.out.println(
                    "same-size="
                    + (Files.size(source) == Files.size(target)));
            System.out.println(
                    "bytes-after-change="
                    + (Files.mismatch(source, target) == -1L));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CopyVerifyDemo.java
java CopyVerifyDemo
```

```text
size-equal=true
bytes-equal=true
same-size=true
bytes-after-change=false
```

**Do not compare only size.** Two 3-byte files with different content obviously have equal sizes. `Files.mismatch` reads contents and returns the 0-based index of the first differing byte or `-1L` when no mismatch is found during the read.

**A difference to remember:** `Files.mismatch` is from Java 12, making it a modern API in Java 17+. It is not an option for code required to run on Java 7; this lesson targets JDK 17+ per module notes.

## 14. Copy vs. Move, Create, Backup, and Sync

| Operation | Primary Meaning | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| `Files.copy(source,target)` | Create a copy of source at target | Does not delete source, not atomic, not recursive on directories |
| `Files.copy(...,REPLACE_EXISTING)` | Allow attempting to replace old target | No default rollback or atomic replace |
| `Files.move(source,target)` | Move/relocate entry | Not a copy leaving two independent copies |
| `Files.writeString(path,text,...)` | Write encoded text content | Does not copy another file's metadata, no automatic backups |
| `Files.createFile(path)` | Create new file, error if already exists | Does not populate content from a source |
| `Files.createTempFile(...)` | Create new temp file managed by application | Does not auto-delete upon leaving scope |
| `Files.mismatch(source,target)` | Compare byte content at execution time | Does not prove transactional atomicity or immutable source |
| `Files.copy(InputStream,target)` | Consume stream and write target | Does not close caller's stream, does not convert charsets |

**A common misunderstanding:** `Files.copy` is not a full backup tool if backups require consistent snapshots, interrelated files, security metadata, permissions, recovery history, and durability. For those needs, dedicated backup/transactional designs must be considered.

## 15. Security: Root, Symbolic Links, and Untrusted Target Files

A service accepting filenames from users must never do this directly:

```java
Path target = uploadRoot.resolve(userFileName);
Files.copy(source, target,
           StandardCopyOption.REPLACE_EXISTING);
```

This is a snippet. If input contains `..` or an absolute path, the path can escape the intended directory. If `REPLACE_EXISTING` is enabled without policy, other data in the application area can be overwritten.

An initial **lexical check**:

```java
static Path lexicalTarget(Path trustedRoot, String relativeName) {
    Path relative = Path.of(relativeName);
    if (relative.isAbsolute()) {
        throw new IllegalArgumentException("absolute path");
    }
    Path root = trustedRoot.toAbsolutePath().normalize();
    Path target = root.resolve(relative).normalize();
    if (!target.startsWith(root)) {
        throw new IllegalArgumentException("outside root");
    }
    return target;
}
```

The snippet is a complete method requiring `Path` imported in its class. **This is not complete protection**: symbolic links, junctions/reparse points, mount points, and concurrent modifications can cause the real file to lie outside `root` even when lexical `startsWith` passes.

**For untrusted data, enforce stricter policies:**

- Restrict permissions of the process and target directory.
- Prefer server-generated filenames, opaque IDs, and per-tenant directories.
- Do not let users arbitrarily overwrite system files or other users' files.
- Limit file types, sizes, and total storage/quotas before and during data receipt.
- Define symbolic link handling; `NOFOLLOW_LINKS` does not resolve every path component.
- Evaluate primitives like `SecureDirectoryStream` if supported by the provider, combining directory-handle operations to limit TOCTOU.
- Maintain audit logs/transaction policies when replacing files has business consequences.
- Validate target contents by schema/antivirus if accepting external uploads; exact byte copying does not mean data is safe.

**Especially with `REPLACE_EXISTING`:** permission to replace a file is usually more sensitive than permission to create a new name. Model that permission in your API and check authorization separately, rather than routing all requests through a generic copy method with overwrite enabled.

## 16. Common Errors

| Error | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| Assuming `Files.copy` always overwrites | Rejects existing targets by default | Add `REPLACE_EXISTING` only when policy permits |
| Catching all `IOException` and ignoring | May be permission, disk full, or incomplete data | Catch `FileAlreadyExistsException` separately; report others clearly |
| Deleting target before copying | If copy fails, old version is lost | Consider staged update, explicit replace policy |
| Using `REPLACE_EXISTING` as an atomic guarantee | Copy API is not atomic | If atomic publish is needed, design separately and check provider |
| Expecting directory copy to be recursive | Single copy does not traverse subtrees | Use `Files.walkFileTree` with clear policy |
| Copying and assuming source disappears | Copy does not move | Use `Files.move` if moving is truly intended |
| Using `COPY_ATTRIBUTES` and assuming all metadata matches | Provider-dependent | Read back and verify required attributes |
| Copying symlinks without policy | Follows source link by default | Decide whether to follow or copy link, and check security |
| Treating `NOFOLLOW_LINKS` as a complete solution | Does not prevent parent traversal or TOCTOU | Check filesystem and access permissions |
| Passing `COPY_ATTRIBUTES` to `InputStream` overload | No `Path` metadata from stream | Use only options supported by the overload |
| Thinking `Files.copy` closes streams automatically | Caller still owns the stream | Use TWR at the owner |
| Using `Files.size` to prove data equality | Equal sizes can still have differing bytes | Use `Files.mismatch`/checksum if needed |
| Building target name from input with overwrite enabled | Risks writing wrong area/permissions | Validate target and permissions at boundary |
| Checking `Files.exists(target)` before copy and trusting no race | Check and action are separate | Handle conflict directly at copy |
| Copying source into a created temp file without `REPLACE_EXISTING` | Temp entry already exists | Allow replacing **owned temp** or choose another temp approach |
| Using `ATOMIC_MOVE` as an option to `Files.copy` | Option belongs to move | Use staged copy, then move per contract |
| Thinking close/flush after copy guarantees fsync | Close does not mean disk durability | Use sync mechanisms and system guarantees if required |

## 17. PR Review Checklist

1. Are source and target on the same provider? If cross-provider, are permissions, metadata, and copy support checked?
2. Is an existing target a **conflict** or a **replace** per domain rules?
3. If replacing, who is authorized and is backup/versioning needed?
4. Could source and target be the same file/alias/symlink?
5. Does the target's parent directory exist? Should it be created or rejected?
6. Is `FileAlreadyExistsException` caught specifically rather than swallowing all `IOException`?
7. Is `Files.exists` being misused as a pre-copy "lock"?
8. Could source/target be a symbolic link? What is the link-following policy?
9. Is `COPY_ATTRIBUTES` needed, and is truly important metadata verified afterward?
10. Is a directory being copied with the expectation that the entire tree is copied?
11. Could data exceed quotas, disk space, or maximum allowed size?
12. If copying fails midway, how are target and staging cleaned up?
13. If integrity is needed, are hashes/`Files.mismatch`/validation applied per contract?
14. If using stream overloads, does the caller close streams per ownership?
15. If using staged replace, is it understood that `Files.move(REPLACE_EXISTING)` does not automatically guarantee atomicity?
16. Are tests run on target filesystems/OSes, especially with links, ACLs, locks, and differing providers?
17. Are audit logs needed per data policy, and do logs avoid exposing sensitive paths?

## 18. Exercises

**Exercise 1 — No-overwrite:** run `CopyExistingPolicyDemo`, predict the results of the three copy calls. Change `"alpha"` to a Vietnamese string; check bytes and text with UTF-8.

**Exercise 2 — Choosing policy:** run `NamedCopyPolicyDemo`. Add a `VERIFY_AND_REUSE` policy: if target already exists, use `Files.mismatch` to check whether content matches source; if different, throw a domain-specific conflict.

**Exercise 3 — Directory copy:** run `CopyDirectoryNonRecursiveDemo`. Design a `SimpleFileVisitor<Path>` that creates target directories and copies each file, paying attention to existing target directories and cycles/links.

**Exercise 4 — Stream ownership:** run `CopyInputStreamDemo` and `CopyOutputStreamDemo`. Identify exactly when `closed` flips from `false` to `true`. Explain why borrowed streams from a framework should not be closed.

**Exercise 5 — Attributes:** run `CopyAttributesDemo` and read `Files.getLastModifiedTime` of source/target. Test on another filesystem and note differences when metadata is not fully preserved.

**Exercise 6 — Staging:** run `StagedCopyDemo`, intentionally using a missing source to observe staging cleanup; verify the old target is untouched before the move phase. Never claim atomic overwrite without provider evidence.

**Exercise 7 — Verify bytes:** run `CopyVerifyDemo`. Try changing the target file to `"abd"` to observe that sizes remain equal while `Files.mismatch` detects content divergence.

**Exercise 8 — Security:** add an endpoint accepting a target name. Prove `"../outside.txt"` must be rejected; explain why symlink/TOCTOU protection is still required alongside lexical checks.

**Exercise 9 — Product design:** write a policy table for three use cases: user document upload, build artifact regeneration, backup history storage. Choose Fail/Replace/Versioned and explain permissions, data-loss risks, and recovery strategies.

## 19. Summary

- **`Files.copy(Path,Path)` does not overwrite an existing target by default**; conflict normally raises `FileAlreadyExistsException`.
- **`StandardCopyOption.REPLACE_EXISTING`** permits attempting to replace target, yet can fail and **does not automatically guarantee atomic replace, backup, or rollback**.
- **`COPY_ATTRIBUTES`** requests copying provider-supported metadata; **`NOFOLLOW_LINKS`** adjusts behavior for source symbolic links.
- **A single directory copy is not recursive**; use `walkFileTree` when controlled tree copying is needed.
- **Stream overloads return byte counts and do not automatically close caller streams**; supported options depend on the overload.
- **Staged copy** helps avoid touching target directly until staging data is ready, though the publish step still requires separate concurrency, atomicity, and durability policies.
- **`Files.mismatch`** verifies byte contents more strongly than comparing size alone, though it is still not a transactional snapshot.
- **Path security and overwrite permissions** must be enforced at the application layer, not handled automatically by `Files.copy`.

## Official Documentation

- [Files.copy — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#copy(java.nio.file.Path,java.nio.file.Path,java.nio.file.CopyOption...)): `Path → Path` overload, links, attributes, and exceptions.
- [Files.copy — InputStream → Path](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#copy(java.io.InputStream,java.nio.file.Path,java.nio.file.CopyOption...)): options and stream lifecycle.
- [Files.copy — Path → OutputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#copy(java.nio.file.Path,java.io.OutputStream)): copied byte count and ownership.
- [StandardCopyOption — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardCopyOption.html): `REPLACE_EXISTING`, `COPY_ATTRIBUTES`, `ATOMIC_MOVE`.
- [LinkOption — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS`.
- [Files.mismatch — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html#mismatch(java.nio.file.Path,java.nio.file.Path)): byte comparison.
