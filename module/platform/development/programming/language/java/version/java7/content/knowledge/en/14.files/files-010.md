# Java 7 — Files: Deleting Files and Directories with `delete` and `deleteIfExists`

## Lesson Objectives

In Java NIO.2, `java.nio.file.Files` provides two methods to **delete an entry on the file system**, available since Java 7 and still current APIs on JDK 17+:

- `Files.delete(Path path)`: requests **deleting the specified entry**; if the entry does not exist or deletion fails, the method reports failure via an exception. The method returns `void`.
- `Files.deleteIfExists(Path path)`: requests deleting **if the entry exists**; returns `true` when it deleted the entry, `false` when it could not delete because the entry did not exist. **Other I/O errors can still throw an exception**.

Both apply to regular files, symbolic links, and **empty directories**, yet **do not recursively delete a directory containing child entries**. One seemingly small difference—handling an already-missing path—shapes how cleanup, retries, idempotent logic, and multi-process contention are written.

After this lesson, you will be able to:

1. Choose properly between `delete` and `deleteIfExists` per business contract: *must exist* vs. *delete if present*.
2. Predict exceptions and return values when deleting an existing file, an already-missing file, an empty directory, and a non-empty directory.
3. Distinguish `NoSuchFileException`, `DirectoryNotEmptyException`, `AccessDeniedException`, and other `IOException` types.
4. Understand that deleting a symbolic link deletes **the link itself**, not automatically its target.
5. Avoid mistaking `deleteIfExists` for an immutable, atomic, or universally error-free operation.
6. Organize deletion order **children first, parents last**; know when to use `Files.walkFileTree` with `SimpleFileVisitor`.
7. Recognize risks of accidental data deletion from `..`, absolute paths, symbolic links, race conditions, and filesystem permissions.
8. Test using self-created temp directories, cleaning up strictly the objects inside test scope.
9. Design cleanup that neither silently masks primary errors nor deletes data belonging to other users.
10. Distinguish deleting a filename from the filesystem from guaranteeing data has been erased from the storage device.

All complete Java examples in this lesson compile/run with **`javac --release 17` on modern OpenJDK**. Snippets purely for illustration are marked clearly. The lesson focuses on **actively supported** APIs without relying on obsolete approaches.

## 1. Nature of `Path` and `Files` During Deletion

A `Path` describes a location on the filesystem:

```java
Path file = Paths.get("work", "notes.txt");
```

This is an **illustrative snippet** requiring imports for `java.nio.file.Path` and `java.nio.file.Paths`. It **does not** open, create, or delete `notes.txt`. I/O occurs only when invoking an API such as:

```java
Files.delete(file);
```

This snippet requires importing `java.nio.file.Files` and must sit in a context that handles or declares `IOException`.

A path can be **relative**, resolved against the process working directory, or **absolute**, anchored to a filesystem root. Never assume `Paths.get("work", "notes.txt")` always points to the exact same file across IDEs, terminals, services, or containers. This matters because **deletion is data-destructive**.

### 1.1. Why Use `Files` Instead of `File.delete()`?

`java.io.File.delete()` may still appear in legacy code, yet it returns a boolean and generally provides far less diagnostic error detail. `Files.delete(Path)`, the current NIO.2 API, uses `IOException` and specialized subtypes so callers can distinguish states clearly.

This is an **API difference**, not a claim that `java.io.File` no longer exists or is forbidden. For new code needing clean path, attribute, and filesystem error handling, `Path` and `Files` are usually more maintainable.

### 1.2. Deleting a File Differs from Completely Erasing Data from the Device

`Files.delete`/`deleteIfExists` ask the filesystem to remove an entry or directory link. They **do not provide a "secure erase" contract** for physical stored bytes, backups, snapshots, caches, SSD wear-leveling, or remote storage.

If the business requirement is "no longer readable at this path", these APIs satisfy it when I/O succeeds. If the requirement is "permanently wipe every copy", dedicated storage policies, encryption keys, retention, backups, and secure deletion are required; do not describe these two Java APIs as forensic wiping functions.

## 2. Quick Comparison of `delete` and `deleteIfExists`

| Aspect | `Files.delete(path)` | `Files.deleteIfExists(path)` |
| --- | --- | --- |
| Return type | `void` | `boolean` |
| Path is deletable regular file | Deletes, completes normally | Deletes, returns `true` |
| Path is deletable **empty** directory | Deletes, completes normally | Deletes, returns `true` |
| Path does not exist | Throws `IOException`; typically `NoSuchFileException` | Returns `false` when not deleted because absent |
| Non-empty directory | Fails, typically `DirectoryNotEmptyException` | Still fails, typically `DirectoryNotEmptyException` |
| Missing permissions / file in use | May throw `IOException` | May throw `IOException` |
| Path is symbolic link | Deletes link itself, not target | Deletes link itself, not target |
| Automatically deletes entire tree | No | No |
| Atomic with other filesystem operations | **Not guaranteed** | **Not guaranteed** |
| Common use case | Deleting an entry *expected to exist* | Controlled "delete if still there" cleanup or retry/best-effort |

**Two things must never be inferred:**

- `deleteIfExists` does not mean *"if deletion fails, return false"*. `false` corresponds specifically to not deleting **because the entry does not exist**; missing permissions, non-empty directories, or I/O errors can still throw exceptions.
- `delete` likewise does not mean *"also delete the directory along with all child files"*. Both act strictly on **the specified entry**, requiring directories to be empty.

### 2.1. When Should Each Method Be Used?

If code enforces a strict state transition "the file must exist before being deleted" where a missing file signals a logic bug, using `delete` to **detect missing paths** fits.

If code cleans up temp files in `finally` where already having been deleted is acceptable, `deleteIfExists` expresses that policy more cleanly. However, if cleanup cannot complete due to permissions or I/O errors, **do not swallow errors arbitrarily**.

## 3. `Files.delete`: Deleting an Entry That Must Exist

Abbreviated signature:

```java
public static void delete(Path path) throws IOException
```

Call:

```java
Files.delete(file);
```

This is an illustrative snippet requiring `file` of type `Path` and `IOException` handling. On success, it returns no boolean to inspect `true` or `false`: **no return value**.

### 3.1. First Deletion vs. Second Deletion

For an existing regular file with delete permission:

1. The first `Files.delete(file)` succeeds and the file disappears from the path.
2. The second call with the same path has no entry left to delete; on the default filesystem it typically throws `NoSuchFileException`.
3. To tolerate the entry already being absent, use `Files.deleteIfExists(file)` and inspect the boolean.

How specific the exception subtype is depends on the filesystem provider. The `delete` contract is to fail when unable to delete, while `NoSuchFileException` is an **optional specific exception** per the Java API.

## 4. Program A — Deleting a File Once and Testing Missing Path

Save complete file **`DeleteFileDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

public final class DeleteFileDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("delete-file-demo-");
        Path file = root.resolve("notes.txt");

        try {
            Files.writeString(file, "data", StandardCharsets.UTF_8);
            System.out.println("before=" + Files.isRegularFile(file));

            Files.delete(file);
            System.out.println("after=" + Files.exists(file));

            try {
                Files.delete(file);
                System.out.println("missing=unexpected");
            } catch (NoSuchFileException ex) {
                System.out.println("missing=NoSuchFileException");
            }

            System.out.println("ifMissing=" + Files.deleteIfExists(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 DeleteFileDemo.java
java DeleteFileDemo
```

**Observed stdout on tested Windows/JDK:**

```text
before=true
after=false
missing=NoSuchFileException
ifMissing=false
```

### 4.1. Explaining Each Result

- `Files.createTempDirectory` creates an **isolated** temp directory, so the example never deletes any project files.
- `Files.writeString` creates and writes the file before deletion. This method was added in **Java 11**, still supported on JDK 17+. The `Files.delete` topic exists since Java 7.
- `before=true`: before deletion, `Files.isRegularFile(file)` reports the entry is a regular file under test conditions.
- `Files.delete(file)` deletes the file.
- `after=false`: `Files.exists(file)` observes the file is no longer at that path in the test.
- The second `Files.delete(file)` receives `NoSuchFileException` on the tested provider.
- `Files.deleteIfExists(file)` returns `false` because the file is gone.
- `finally` cleans up proactively if needed, then removes the temp root; `deleteIfExists` fits because the file may already have been deleted in the main block.

### 4.2. Checking `exists` Is Only Observation, Not a Guarantee

In the example, `Files.exists(file)` helps illustrate the outcome. However, in concurrent applications, the moment of `exists` and the moment of `delete` are distinct: another thread can move, delete, or replace that entry in between.

Do not rely on the pattern:

```java
if (Files.exists(file)) {
    Files.delete(file);
}
```

as a guaranteed exception-avoidance mechanism. Instead, choose `delete` or `deleteIfExists` per contract and **handle `IOException`**.

## 5. `Files.deleteIfExists`: "Delete If Present", Not "Never Errors"

Abbreviated signature:

```java
public static boolean deleteIfExists(Path path) throws IOException
```

Rule for reading the result:

- `true`: the method reports it deleted the entry.
- `false`: the method could not delete because the entry did not exist.
- `IOException`: an I/O error occurred that the API does not resolve as an absent entry.

### 5.1. What Does Idempotency in Cleanup Mean?

"Running cleanup repeatedly with the final state being the entry's absence" is a common goal. `deleteIfExists` helps there: once the file is gone, subsequent calls return `false` instead of throwing an error just for being missing.

However, **idempotency of desired state** is not a promise that the whole file system is static or that the call cannot fail. A directory may be non-empty, a file may be locked by another process, permissions may change, or the provider may encounter errors.

### 5.2. Program B — `DeleteIfExistsDemo.java`

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DeleteIfExistsDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("delete-if-demo-");
        Path file = root.resolve("sample.txt");

        try {
            System.out.println("initialMissing=" + Files.deleteIfExists(file));
            Files.writeString(file, "keep", StandardCharsets.UTF_8);
            System.out.println("firstDelete=" + Files.deleteIfExists(file));
            System.out.println("secondDelete=" + Files.deleteIfExists(file));
            System.out.println("noFile=" + Files.notExists(file));

            Files.createFile(file);
            System.out.println("recreate=" + Files.isRegularFile(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DeleteIfExistsDemo.java
java DeleteIfExistsDemo
```

**Exact stdout:**

```text
initialMissing=false
firstDelete=true
secondDelete=false
noFile=true
recreate=true
```

### 5.3. What Happened Step by Step?

1. `file` does not exist yet in the newly created temp directory, so `deleteIfExists(file)` returns `false`.
2. `Files.writeString` writes content to the new file.
3. `deleteIfExists(file)` deletes the file and returns `true`.
4. Calling again returns `false`; absence is not an error in "delete if present".
5. `Files.notExists(file)` observes the file is gone at that instant.
6. `Files.createFile(file)` creates a new empty file with the same name; since the path is now free, creation succeeds.

**Important:** `deleteIfExists` does not "remember" the deleted file. If another process creates a new file **with the same name** afterward, a subsequent `deleteIfExists` call can delete that new file. Therefore, never treat a path-based operation as a guarantee of deleting "only the exact old object" when other actors can swap entries.

## 6. Empty Directories vs. Non-Empty Directories

On a filesystem, a directory is an entry that can contain other entries. `Files.delete(directory)` deletes a directory per contract **only when it is empty**. If child files or subdirectories remain, deletion can fail with `DirectoryNotEmptyException`.

`Files.deleteIfExists(directory)` **does not bypass** this rule. It differs only in handling **non-existent** entries; a directory with contents still must be handled.

### 6.1. "Empty" Does Not Mean Looking Empty in an Explorer Window

A directory may contain hidden files, provider-managed metadata entries, or files just created by another process. GUI listings may not show all existing entries. When directory deletion fails, do not immediately blame Java—inspect the actual error, permissions, and filesystem state.

Not every provider throws the exact same subtype when a directory is non-empty. `DirectoryNotEmptyException` is the appropriate subtype, yet the API designates it as an **optional specific exception** in those cases.

## 7. Program C — Both APIs Reject Non-Empty Directories

Save as **`DeleteDirectoryDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.DirectoryNotEmptyException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DeleteDirectoryDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("delete-dir-demo-");
        Path childDir = root.resolve("reports");
        Path file = childDir.resolve("report.txt");

        try {
            Files.createDirectory(childDir);
            Files.createFile(file);
            try {
                Files.delete(childDir);
                System.out.println("nonempty=unexpected");
            } catch (DirectoryNotEmptyException ex) {
                System.out.println("nonempty=DirectoryNotEmptyException");
            }

            try {
                Files.deleteIfExists(childDir);
                System.out.println("ifExistsNonempty=unexpected");
            } catch (DirectoryNotEmptyException ex) {
                System.out.println("ifExistsNonempty=DirectoryNotEmptyException");
            }

            Files.delete(file);
            System.out.println("deletedFile=" + Files.notExists(file));
            Files.delete(childDir);
            System.out.println("deletedEmptyDir=" + Files.notExists(childDir));
            System.out.println("repeatDelete=" + Files.deleteIfExists(childDir));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(childDir);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DeleteDirectoryDemo.java
java DeleteDirectoryDemo
```

**Verified stdout:**

```text
nonempty=DirectoryNotEmptyException
ifExistsNonempty=DirectoryNotEmptyException
deletedFile=true
deletedEmptyDir=true
repeatDelete=false
```

### 7.1. Interpretation

- `childDir` contains `report.txt`, so neither `delete(childDir)` nor `deleteIfExists(childDir)` can delete the directory itself per contract in the test.
- Before deleting the directory, the code must **delete the child file**.
- After `Files.delete(file)`, `childDir` is empty and can be deleted.
- Calling `deleteIfExists(childDir)` once the directory is already gone returns `false`.

If child files are not owned by the application, "wiping everything clean just to delete the directory" can destroy data. Verify **ownership and scope** before writing a recursive delete routine.

### 7.2. A "Non-Empty" Directory Cannot Be Fixed by Switching APIs

Counter-example:

```java
try {
    Files.delete(dir);
} catch (DirectoryNotEmptyException ex) {
    Files.deleteIfExists(dir); // DOES NOT solve a directory with children.
}
```

This is an **anti-pattern**, not a solution. If the error was a non-empty directory, switching to `deleteIfExists` does not remove child contents; the second call can throw the exact same error.

Make an explicit **business decision**: delete only if empty, fail if data is present, or allow recursive deletion on an application-controlled tree.

## 8. Symbolic Links: Deleting the Link, Not the Target

A symbolic link is an entry pointing to another file/directory. Under the contract of `Files.delete` and `Files.deleteIfExists`: when the path to delete is a **symbolic link**, **the link itself** is deleted, **not the final target** it points to.

Meaningful example:

```text
workspace/
  original.txt       # regular file holding data
  shortcut.txt  -> original.txt   # symbolic link
```

If calling:

```java
Files.delete(Paths.get("workspace", "shortcut.txt"));
```

the intent is to delete the **`shortcut.txt` entry**, without directly deleting `original.txt`. This is an illustrative snippet; the system must support symbolic links and the real resources must exist as diagrammed.

### 8.1. Do Not Rely on `Files.exists` to Decide Deleting a Dangling Link

`Files.exists(link)` **follows links by default** when checking existence. If `link` is broken (target is gone), the query can return `false` even though **the symbolic link itself still exists**.

Thus, the pattern:

```java
if (Files.exists(link)) {
    Files.delete(link);
}
```

may fail to delete a dangling link. `Files.deleteIfExists(link)` is specified to delete **the link entry itself** if it exists; there is no need to use `exists` as a prerequisite step.

When you want to ask about the existence of **the entry itself** without following symbolic links, use:

```java
Files.exists(link, LinkOption.NOFOLLOW_LINKS);
```

This is an illustrative snippet requiring imports for `Files` and `LinkOption`. Even so, checking beforehand still does not eliminate races before the subsequent delete.

### 8.2. Symlinks Inside a Tree to Delete

If a directory contains a symbolic link pointing **outside** the tree, a recursive delete algorithm must explicitly determine whether to **follow links** or not. `Files.walkFileTree(root, visitor)` without `FOLLOW_LINKS` **does not traverse into symbolic link targets by default**; it handles the link as a visited entry.

For deletion, configuring automatic **following of symbolic links** can destroy entries outside the permitted scope. In typical programs, **do not enable `FOLLOW_LINKS` when performing recursive deletion** without a clear security design, permissions, and thorough testing.

### 8.3. Deleting a Symlink Does Not Manage Data Versions

If the target has other copies, snapshots, or hard links, deleting a symbolic link does not remove the data everywhere. Conversely, deleting a regular file may also remove only one directory entry in a filesystem with hard links.

These APIs report operations on **filesystem entries/paths**, not business policies for deleting all copies or "all references".

## 9. Exceptions Must Be Handled Per Business Contract

Common exceptions:

| Type | When Can It Occur? | Suggested Reaction |
| --- | --- | --- |
| `NoSuchFileException` | Deleting a non-existent path with `delete` | If missing is an error, report it; if allowed, consider `deleteIfExists` |
| `DirectoryNotEmptyException` | Deleting a directory with children | Decide whether to delete children or reject; do not retry with `deleteIfExists` |
| `AccessDeniedException` | Unauthorized or rejected by provider | Report/log appropriately; check permissions, file in use, config |
| `FileSystemException` | Filesystem errors related to name/path/state | Log sufficient non-sensitive diagnostics; do not guess cause from name alone |
| `IOException` | Uncategorized application-level I/O error | Propagate, translate with cause, or handle per policy |
| `SecurityException` | Some runtimes/providers have Java-level security checks | Distinguish unchecked security errors from checked I/O; do not rely on this legacy mechanism as a security boundary |

**Note:** `NoSuchFileException` and `DirectoryNotEmptyException` are **optional specific exceptions** per API specification. Different providers may throw another `IOException` instead of the subtype observed on Windows/Linux. Code must include a sensible fallback path.

### 9.1. Specific Error-Handling Pattern

```java
try {
    Files.delete(target);
} catch (NoSuchFileException ex) {
    // Handle missing entry as a logic/business error if that is the contract.
    throw ex;
} catch (DirectoryNotEmptyException ex) {
    // Must not auto-delete entire tree without authorization.
    throw ex;
} catch (IOException ex) {
    // Other permission/I/O/provider error.
    throw ex;
}
```

This is an **illustrative snippet** with `Path target`, requiring exception imports and `IOException` handling in the caller. The branches rethrow here to illustrate classification; real applications can wrap in domain errors preserving `cause`, log safely, and handle at a defined boundary.

### 9.2. Do Not Turn Every `IOException` into "File Already Gone"

Anti-pattern:

```java
try {
    Files.delete(target);
} catch (IOException ignored) {
    // Wrong: file may still remain due to missing permission or being in use.
}
```

Catching all errors and ignoring them leads the caller to believe deletion completed while data remains. For cleanup workflows allowed to skip missing paths, use `deleteIfExists` or skip only the exact contract-defined error—never swallow `IOException` arbitrarily.

### 9.3. `deleteIfExists` Can Still Throw Errors When the Name Seems Absent

In real multi-threaded/multi-process systems, changes can occur between lookup and deletion. The Java API explicitly warns `deleteIfExists` is **not necessarily atomic with respect to other filesystem operations**. Never write an assertion like "with 8 threads, exactly 1 true and 7 false, never an exception" as a portable requirement.

In tested Windows/JDK environments, concurrent delete calls can yield `AccessDeniedException` or varying counts of `true` depending on timing. This observation **does not replace the official contract**; it illustrates why compare-and-swap atomic semantics must not be imposed onto `deleteIfExists`.

**Useful contrast:** `Files.createFile` is specified as an atomic check-and-create operation, whereas `Files.delete`/`deleteIfExists` **lack an equivalent atomicity guarantee**. Do not infer CAS semantics from "IfExists" in the name.

## 10. Deleting a File in Use: Dependent on OS and Provider

A file may be kept open by Java, an editor, antivirus software, another service, or a process on a network filesystem.

- On some operating systems, deleting the name of an open file is rejected until the handle closes.
- On other filesystems/OSes, unlinking a directory entry can succeed even while an open process holds a handle; open-resource semantics differ in that case.
- Java `Files.delete` and `deleteIfExists` do not promise **every open file can be deleted immediately**.
- Races, ACL permissions, sharing modes, mounts, and drivers can affect results.

If you opened an `InputStream`/`OutputStream`/`FileChannel` on the file, **close** the resource when done, preferring try-with-resources. Closing your own resource still does not guarantee another process has finished using the file.

### 10.1. Do Not Retry Blindly

Some file-in-use errors are transient, whereas permission denied or bad paths will not clear regardless of retries. If retrying:

1. Classify errors and identify which are genuinely retryable on the application's provider.
2. Bound retry counts/duration and use backoff.
3. Preserve the original error if retries fail.
4. Consider whether the entry was recreated between attempts.
5. Do not auto-retry deleting user data or critical data when ownership is uncertain.

## 11. No Automatic "Recursive Delete": Use `walkFileTree` When Truly Needed

When a directory contains files, deleting **the entire tree** requires traversing in the right order: delete child files/entries first, and delete parent directories **only after all children are gone**.

Java NIO.2 provides `Files.walkFileTree` and `SimpleFileVisitor<Path>`. Common pattern:

- `visitFile`: delete the file (and symlinks visited as files when not following links).
- `postVisitDirectory`: after traversing children, check for errors and delete the directory.
- `visitFileFailed`: handle/propagate errors per policy; never skip an entry and claim clean deletion.

**This lesson is mainly about `delete`/`deleteIfExists`**; `walkFileTree` merely shows how to coordinate them when a requirement **genuinely needs** multi-level directory deletion. Never use recursive deletion as a knee-jerk reaction whenever `DirectoryNotEmptyException` appears.

### 11.1. Program D — Deleting a Temporary Tree of Known Structure

File **`WalkDeleteDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.concurrent.atomic.AtomicInteger;

public final class WalkDeleteDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("walk-delete-demo-");
        Path job = root.resolve("job");
        Path work = job.resolve("work");
        Path nested = work.resolve("nested");
        AtomicInteger filesDeleted = new AtomicInteger();
        AtomicInteger directoriesDeleted = new AtomicInteger();

        try {
            Files.createDirectories(nested);
            Files.writeString(job.resolve("root.txt"), "r",
                    StandardCharsets.UTF_8);
            Files.writeString(work.resolve("input.txt"), "i",
                    StandardCharsets.UTF_8);
            Files.writeString(nested.resolve("output.txt"), "o",
                    StandardCharsets.UTF_8);

            Files.walkFileTree(job, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attributes)
                        throws IOException {
                    Files.delete(file);
                    filesDeleted.incrementAndGet();
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult postVisitDirectory(
                        Path directory, IOException error) throws IOException {
                    if (error != null) {
                        throw error;
                    }
                    Files.delete(directory);
                    directoriesDeleted.incrementAndGet();
                    return FileVisitResult.CONTINUE;
                }
            });

            System.out.println("filesDeleted=" + filesDeleted.get());
            System.out.println("directoriesDeleted=" +
                    directoriesDeleted.get());
            System.out.println("jobMissing=" + Files.notExists(job));
            System.out.println("rootStillExists=" + Files.isDirectory(root));
        } finally {
            Files.deleteIfExists(root);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 WalkDeleteDemo.java
java WalkDeleteDemo
```

**Verified stdout:**

```text
filesDeleted=3
directoriesDeleted=3
jobMissing=true
rootStillExists=true
```

### 11.2. Reading the Deletion Order

Inside the temp root, the program creates:

```text
root/
  job/
    root.txt
    work/
      input.txt
      nested/
        output.txt
```

`walkFileTree(job, visitor)` traverses the `job` tree without touching the temp root outside `job`. There are three regular files: `root.txt`, `input.txt`, `output.txt`. There are three directories in the deleted tree: `job`, `work`, `nested`. Hence the counters are 3 and 3.

- `visitFile` calls `Files.delete(file)` to remove each visited file entry.
- `postVisitDirectory` deletes the directory **after** processing its child entries.
- If `IOException error` occurred while traversing children, the example rethrows instead of pretending deletion succeeded.
- Finally `jobMissing=true` and `rootStillExists=true`: the targeted tree is gone, while the test-owned temp root remains until `finally`.
- `finally` cleans up the temp root after the tree is handled.

### 11.3. Why Should `visitFileFailed` Not Be Ignored?

`SimpleFileVisitor` rethrows many I/O errors by default inside `visitFileFailed`. The example relies on that default instead of intentionally skipping a denied file and claiming cleanup completed.

If building a cleanup tool with a **best-effort** policy, you can collect errors and continue with valid files. However, you must report accurately **which entries remain undeleted**, never swallowing errors and returning `"SUCCESS"`.

### 11.4. Do Not Enable `FOLLOW_LINKS` Automatically

`Files.walkFileTree(job, visitor)` does not pass `FileVisitOption.FOLLOW_LINKS`; by default, it does not traverse into symlink targets. This is a critical safeguard when cleaning temp trees. If enabling link following, understand cycle risks and paths escaping scope.

In untrusted environments, even traversal without following links requires evaluating races and filesystem permissions. An attacker can modify directory entries between traversal and deletion; do not treat the algorithm above as a general-purpose sandbox/security boundary.

## 12. Safety When Selecting Paths to Delete

Unlike reading a file, deleting the wrong file causes immediate data loss. If a path comes from a user request, it usually must be constrained inside an application-managed allowed directory.

A basic **lexical** check:

```java
Path base = Paths.get("storage").toAbsolutePath().normalize();
Path input = Paths.get("reports", "output.txt");

if (input.isAbsolute()) {
    throw new IllegalArgumentException("Absolute input rejected");
}
Path candidate = base.resolve(input).normalize();
if (!candidate.startsWith(base)) {
    throw new IllegalArgumentException("Path escapes allowed base");
}
Files.deleteIfExists(candidate);
```

This is an **illustrative snippet**, not a complete safety solution. Requires imports for `Path`, `Paths`, `Files`, and `IOException` handling.

### 12.1. Why Is `String.startsWith` Insufficient?

The string `"sandbox-evil"` has the prefix `"sandbox"`, yet is **not a subdirectory** of `sandbox`. `Path.startsWith` compares by **path components** per provider, making it better suited for lexical checks.

Nevertheless, `Path.startsWith` does not solve symlinks, junctions, mounts, or TOCTOU. If the threat model includes actors able to modify the filesystem between check and delete, use access controls, directory handles, or appropriate confinement mechanisms.

### 12.2. Why Is Absolute Input Dangerous?

With `base.resolve(input)`, if `input` is an absolute path, `resolve` on the default filesystem returns **the absolute input** instead of forcing it under `base`. Deleting without checking can affect paths outside the intended scope.

### 12.3. Why Is `..` Dangerous?

`base.resolve(Path.of("..", "outside.txt")).normalize()` can point to a file **outside `base`**. Using `normalize` exposes purely lexical traversals, yet does not replace filesystem-level protection.

## 13. Program E — Checking Lexical Scope Before Deleting a Test File

Complete file **`SafeDeleteDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class SafeDeleteDemo {
    public static void main(String[] args) throws IOException {
        Path base = Files.createTempDirectory("safe-delete-demo-")
                .toAbsolutePath().normalize();
        Path reports = base.resolve("reports");
        Path file = reports.resolve("report.txt");

        try {
            Files.createDirectory(reports);
            Files.createFile(file);
            Path relative = Path.of("reports", "report.txt");
            Path candidate = base.resolve(relative).normalize();

            System.out.println("isRelative=" + !relative.isAbsolute());
            System.out.println("lexicallyInside=" + candidate.startsWith(base));
            System.out.println("trustedDeleted=" +
                    Files.deleteIfExists(candidate));
            System.out.println("escapeInside=" +
                    base.resolve(Path.of("..", "outside.txt"))
                            .normalize().startsWith(base));
            Path absoluteInput = base.getRoot().resolve("elsewhere.txt");
            System.out.println("absoluteInput=" + absoluteInput.isAbsolute());
            System.out.println("stringPrefixTrap=" +
                    "sandbox-evil".startsWith("sandbox"));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(reports);
            Files.deleteIfExists(base);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SafeDeleteDemo.java
java SafeDeleteDemo
```

**Exact stdout:**

```text
isRelative=true
lexicallyInside=true
trustedDeleted=true
escapeInside=false
absoluteInput=true
stringPrefixTrap=true
```

### 13.1. Analysis

- `isRelative=true`: `Path.of("reports","report.txt")` is not an absolute path.
- `lexicallyInside=true`: the valid target resolves beneath `base`.
- `trustedDeleted=true`: the file created by the test itself was deleted.
- `escapeInside=false`: if child is `../outside.txt`, normalizing reveals it lexically escapes `base`.
- `absoluteInput=true`: a path starting from `base`'s root is absolute; contracts accepting only relative input must reject this form.
- `stringPrefixTrap=true`: string prefix matching falsely accepts `sandbox-evil`.

**Limitation to remember:** These booleans are structural checks; they **do not** prove symlinks, reparse points, or races cannot swap the final target. Any system deleting untrusted paths requires safety design beyond this example.

### 13.2. `Path.of` Is a Java 11+ Utility, Not a Java 7 API

The example uses `Path.of(...)` because it runs on Java 17+. If a codebase must compile specifically on Java 7, use `Paths.get(...)` with the same components. `Files.delete` and `deleteIfExists` themselves were introduced in NIO.2 in Java 7.

## 14. Filesystem Security: Symlinks, Hard Links, TOCTOU, and Permissions

### 14.1. A Path Is Not an Immutable File Identity

A `Path` is an address. Between two Java statements, another process can:

- Delete an existing entry.
- Create a new entry with the same name.
- Move the file elsewhere.
- Replace a directory with a symbolic link (where OS permits).
- Adjust permissions or ACLs.

Therefore, `Files.isRegularFile(path)` followed by `Files.delete(path)` **does not guarantee you deleted the exact object the query just observed**.

### 14.2. `toRealPath` Helps, Yet Does Not Solve Every Race

`Path.toRealPath()` can resolve the real location of an existing path on the filesystem, following symlinks by default, yet between obtaining the real path and calling `delete`, a window remains for directory entries to change.

Do not design sensitive file deletion purely around "normalize → realPath → startsWith → delete" and claim TOCTOU is eliminated. Consider directory-relative operations (`SecureDirectoryStream` when supported by the provider), restricting permissions on `base`, and limiting an attacker's ability to replace entries.

### 14.3. Do Not Follow Symlinks Unnecessarily

When cleaning an application-created temp tree, you usually want to delete the links and files inside that tree, **not** follow link targets outside. `Files.delete(link)` deletes the link itself; `walkFileTree` does not follow links by default. Never alter this design just to "make sure everything gets deleted".

### 14.4. File Permissions and Directory Permissions Differ

Deletion rights depend on the provider, permissions on the containing directory, and filesystem attributes—not merely `Files.isWritable(file)`. On some systems a file can be deleted even without write permission on the file itself; on others, an open handle or ACL policy causes deletion to fail.

Do not use a single permission query to predict deletion success with certainty. Attempt the operation within authorized boundaries and handle exceptions.

## 15. Cleanup in `finally` and try-with-resources

A real-world workflow might use a temp file:

```java
Path temp = Files.createTempFile("export-", ".tmp");
try {
    // Write, verify, and use the temp file.
} finally {
    Files.deleteIfExists(temp);
}
```

This is an **illustrative snippet** requiring `Path` and `Files` imports plus `IOException` handling. Clean up only files the application **genuinely owns**; never use an arbitrary path that another party could have replaced.

### 15.1. Cleanup Exceptions Can Mask the Primary Error

If the `try` block already threw a business exception, and then `deleteIfExists(temp)` in `finally` also throws `IOException`, pay attention to exception ordering and how a cleanup error can **mask** the earlier failure depending on structure.

For resources like streams/channels, try-with-resources closes resources and manages **suppressed exceptions** via Java's built-in mechanism. However, `Files.deleteIfExists` is a separate I/O operation and is **not automatically invoked by try-with-resources** unless you design a resource wrapper with an appropriate contract.

Choose a policy:

- For critical cleanup, propagate `IOException` appropriately while preserving primary error info.
- For best-effort cleanup, log the cleanup error without claiming the file is gone.
- For post-crash cleanup, consider managing temp directories per session/job, retention policies, and controlled sweeper jobs.

### 15.2. Never Blindly Delete Directories Outside Test Scope

In the runnable examples, all paths reside under a root granted by `Files.createTempDirectory`, and the program deletes strictly what it created. Never run recursive deletes on `home`, drive roots, source repositories, or locations holding user documents.

If a workflow needs to wipe an entire job-owned directory, create a **dedicated directory for that job** from the start and never share that tree with independent workflows.

## 16. Difference Between Deleting, Moving to "Trash", and Safe Archival

`Files.delete`/`deleteIfExists` are not "move to Recycle Bin/Trash" APIs. They request deleting the filesystem entry per contract and have no Undo interface. If users expect recovery capabilities:

- Design **soft delete** at the application layer.
- Move files to a quarantine/retention area before purging.
- Record audit logs, deletion timestamp, and actor/permissions.
- Support backups, versioning, or snapshots per data policy.
- Purge physically only when business conditions are met.

This is a product/architecture decision, not an automatic toggle achieved by switching `delete` to `deleteIfExists`.

### 16.1. When Is Atomic Move Needed Instead of Direct Delete?

If the goal is replacing an existing file without exposing half-written data, write a temp file and call `Files.move` per an appropriate contract rather than deleting the old file first and writing anew at the same name.

Still, atomic move depends on filesystem/provider and `ATOMIC_MOVE` rules; do not assume it works everywhere. That is a **data publishing** problem, distinct from deleting an existing entry. Do not combine delete and write as a transaction when the API provides no such transaction.

## 17. Common Errors and Fixes

### 17.1. Calling `delete` Multiple Times and Misunderstanding the Error

If a file was already deleted, `delete` reports missing per the provider. Determine whether absence is valid: if valid, `deleteIfExists` expresses it better; if invalid, treat the exception as a logic error signal.

### 17.2. Thinking `deleteIfExists` Returns `false` When Lacking Permission

False. `deleteIfExists` can throw `AccessDeniedException` or `IOException`. `false` is not a catch-all return value for every failure.

### 17.3. Using `deleteIfExists` to Delete a Directory with Children

It does not automatically delete child files; it can throw `DirectoryNotEmptyException` just like `delete`. Deleting a tree requires authorization and proper traversal.

### 17.4. Using `exists` Before `delete` to "Eliminate Races"

Check-then-act is not atomic. If absence is acceptable, use `deleteIfExists`, while still handling other I/O/concurrency errors.

### 17.5. Thinking `deleteIfExists` Is an Atomic Compare-and-Delete

No. The Java API explicitly states deletion may need to inspect the entry to determine its type, so it is not necessarily atomic with respect to other filesystem operations.

### 17.6. Deleting a Symbolic Link and Thinking the Target Was Deleted

No. Deleting a link deletes the link entry, not the target file/directory it points to.

### 17.7. Ignoring Dangling Symbolic Links Because `Files.exists` Returns False

When `exists` follows links, a missing target makes the query return `false` while the link itself remains. Understand `NOFOLLOW_LINKS` when checking links and use delete APIs per contract without relying on prechecks.

### 17.8. Uncontrolled Recursive Delete Using `FOLLOW_LINKS`

Can delete or traverse outside the intended tree. Never enable link following by default in cleanup tools.

### 17.9. Deleting a Directory Before Deleting Child Files

Non-empty directories cannot be deleted. When deleting a tree, process files first and directories afterward in `postVisitDirectory`.

### 17.10. Swallowing All `IOException`s in `finally`

Can leave junk files, sensitive files, or lock files behind. Define a cleanup policy and log/propagate so errors are never lost silently.

### 17.11. Assuming `Files.delete` Guarantees Secure Erase

No. The API deletes an entry; it does not guarantee erasing physical copies/backups.

### 17.12. Passing User-Supplied Absolute Paths to `base.resolve`

Can escape outside `base`. Validate path type and enforce real confinement.

### 17.13. Using `String.startsWith` for Filesystem Containment

`"sandbox-evil".startsWith("sandbox")` returns `true`. Use `Path.startsWith` for lexical checks, while still accounting for symlinks/races.

### 17.14. Believing an Open File Can Always Be Deleted

Depends on OS/provider. Close application handles, anticipate `AccessDenied`/file-in-use, and never claim deletion succeeded before the API returns.

### 17.15. Deleting an "Old File" by Path Without Considering Replacement

A path can be rebound to a different file between check and delete. If identity matters, design filesystem-level synchronization/ownership; a prior query does not lock the entry.

## 18. Testing Matrix for Both APIs

| Scenario | `delete` | `deleteIfExists` | What to Verify |
| --- | --- | --- | --- |
| Existing regular file | Succeeds | `true` if deleted | File no longer exists at path |
| File never existed | Errors, typically `NoSuchFileException` | `false` | Missing case handled differently |
| File deleted in prior call | Errors when deleted again | `false` | Idempotent cleanup |
| Empty directory | Succeeds | `true` if deleted | Empty directory |
| Non-empty directory | Errors, typically `DirectoryNotEmptyException` | Still errors | Non-recursive |
| Symbolic link | Deletes link | Deletes link, typically `true` | Target is not deleted |
| Dangling symbolic link | Deletes link if permitted | Deletes link if permitted | `Files.exists` may return false when following |
| File open by another process | Provider-dependent | Provider-dependent | `IOException` can still occur |
| Missing permissions | I/O or security error | I/O or security error | Does not return false universally for all errors |
| Two threads deleting same path | No general atomicity guarantee | No general atomicity guarantee | Never assert immutable "one true, many false" |
| Permissions change between check and delete | May error | May error | Do not use precheck for synchronization |
| Path outside base via `..` | Could delete wrong file if unvalidated | Could delete wrong file | Security/ownership |
| File behind symlink inside tree | Depends on real path and traversal | Same | Do not confuse link with target |

### 18.1. Choosing Tests Matching the API's Nature

Tests should include at least:

1. New file, call `delete` once.
2. File gone, call `delete` to verify error path.
3. Missing file, `deleteIfExists` returns `false`.
4. Existing file, `deleteIfExists` returns `true`.
5. Empty directory, deletes successfully.
6. Directory containing a file, both APIs reject deletion per contract.
7. Delete child file, then parent directory.
8. If filesystem supports it, create a symbolic link to a target and verify only the link is deleted.
9. Repeated cleanup, ensuring nothing outside test scope is deleted.
10. Permission/file-in-use tests where CI environment allows, without hardcoding a single subtype across all OSes.

### 18.2. Do Not Assert Fixed Stdout for Unspecified Concurrency Tests

When multiple threads/processes call `deleteIfExists` concurrently, **the specification makes no atomicity guarantee**. Counts of `true`/`false` can depend on provider and scheduling; some runs may throw `IOException`. When writing concurrency tests, assert invariants guaranteed by your application contract and allow valid error outcomes—**never demand a fixed boolean pattern on every machine**.

In the runnable examples above, all deletions run deterministically in a controlled temp directory to produce reproducible stdout.

## 19. Safe Implementation Workflow

When a feature needs to "delete a stored document", follow this workflow:

1. **Determine business requirements:** mandatory delete, delete if present, move to app trash, or soft-delete.
2. **Determine authority:** does the user/service have permission to delete this item?
3. **Restrict scope:** target must derive from validated identifiers/paths, never directly from unverified raw input.
4. **Determine object type:** regular file, empty directory, symbolic link, or directory tree.
5. **If directory tree:** delete recursively only when explicitly authorized and the tree belongs strictly to the application.
6. **Choose API:** `delete` when missing is an error; `deleteIfExists` when missing is acceptable.
7. **Do not precheck to fake atomicity:** avoid relying on `exists` followed by `delete`.
8. **Handle errors:** missing, directory-not-empty, permission, file-in-use, provider I/O.
9. **Mitigate TOCTOU/symlinks:** enforce confinement/permissions using suitable filesystem design.
10. **Audit if required:** log actor, resource ID, timestamp, outcome, without logging confidential content.
11. **Clean up own temp files:** track ownership and bound cleanup scope.
12. **Test on temp files and real deployment environments:** Windows/Linux/providers differ in exception subtypes and open-handle behavior.
13. **Do not equate API success with secure erasure:** retention, backups, and recovery require separate design.

### Code Review Checklist

- [ ] `delete` and `deleteIfExists` are distinguished according to the missing-path contract.
- [ ] Not expecting `Files.delete` to return a boolean; it is `void`.
- [ ] Not treating `false` from `deleteIfExists` as "any deletion error".
- [ ] Handled `IOException`/subtypes per business rules.
- [ ] Non-empty directories are not blindly deleted; recursive deletion has clear scope.
- [ ] Understood that deleting a symbolic link removes the link, not its target.
- [ ] Defined policy for dangling links and `NOFOLLOW_LINKS` during checks.
- [ ] Not relying on atomicity when multiple threads/processes delete concurrently.
- [ ] Not using `exists`/`isRegularFile` before `delete` as a lock.
- [ ] Deletion cannot occur outside the authorized base.
- [ ] Considered symlinks, TOCTOU, path traversal, mounts, and permissions.
- [ ] Tested empty/non-empty directories and pre-deleted files.
- [ ] Tested cleanup inside a temp root without altering user files.
- [ ] Did not confuse deleting an entry with secure erase or soft delete.
- [ ] Documented Java 7 APIs vs. Java 11+ conveniences used in examples.

## 20. Practice Exercises

**Exercise 1 — Identifying the API.** A file `report.txt` must exist before transitioning state from "published" to "removed". Choose `delete` or `deleteIfExists` and explain why absence is an error or an allowed state.

**Exercise 2 — Idempotent Cleanup.** Create a file in a temp directory, then call `deleteIfExists` twice. Predict both booleans; verify using `DeleteIfExistsDemo`.

**Exercise 3 — Missing File.** Call `Files.delete` on an uncreated path. Observe the exception on your provider. Why shouldn't you catch all `IOException`s and declare "does not exist"?

**Exercise 4 — Non-Empty Directory.** Create directory `reports`, add `a.txt`, and call both delete APIs on the directory. Why can both throw `DirectoryNotEmptyException`?

**Exercise 5 — Deletion Order.** Given tree `job/a/b/c.txt`, write a child-first, parent-last deletion plan; then verify using `walkFileTree` inside a temp root.

**Exercise 6 — Dangling Link.** On a symlink-supporting filesystem, create a symbolic link to a target and then delete the target. How can `Files.exists(link)` and `Files.exists(link, NOFOLLOW_LINKS)` differ? How do you delete the link itself?

**Exercise 7 — Permissions.** A process lacks permission to delete a file. Is `deleteIfExists` allowed to simply return `false` instead of throwing? State the meaning of `false` in the API.

**Exercise 8 — Concurrency.** Two threads concurrently call `deleteIfExists`. Can you guarantee one returns `true`, the other returns `false`, and neither throws? Check the Java API to explain.

**Exercise 9 — Name Reuse.** A file is deleted, then a different file with the same name is created. What can happen if an old cleanup task proceeds to call `deleteIfExists` on that path?

**Exercise 10 — Path Traversal.** A user inputs `../secret.txt` in an API restricted to deleting files under `base`. Write a lexical check and explain why it is insufficient against symlink races.

**Exercise 11 — String Prefix Trap.** Why does `"sandbox-evil".startsWith("sandbox")` return `true` yet not prove the file belongs inside directory `sandbox`? Fix it with `Path.startsWith` for lexical checks.

**Exercise 12 — Deleting an Open File.** While a `FileChannel` reads a file, another process deletes it. Why does behavior depend on OS/provider? What testing/exception handling is needed?

**Exercise 13 — Cleanup Exception.** Inside `finally`, delete fails while `try` already threw another exception. Design how to report the cleanup error without accidentally losing the primary error.

**Exercise 14 — Soft Delete.** The application requires users to be able to recover documents for 30 days. Why does calling `Files.delete` immediately fall short? Design an appropriate status/retention model.

**Exercise 15 — Portable Tests.** Convert a test currently deleting `C:\Users\Developer\Desktop\temp.txt` into a test using `Files.createTempDirectory`, proving cleanup never reaches outside the temp root.

**Exercise 16 — Hard Links and Backups.** After `Files.delete(path)` succeeds, can you conclude every copy of the data has been physically erased? Why distinguish delete, unlink, backups, and secure erase?

### Short Answer Hints

- **Exercise 1:** `delete` detects missing paths via exception, fitting when absence is a business error.
- **Exercise 2:** For a newly created file without contention, first `true`, second `false`.
- **Exercise 3:** On many providers it is `NoSuchFileException`; do not swallow every `IOException`.
- **Exercise 4:** `deleteIfExists` differs only on *non-existence*, lacking recursive semantics.
- **Exercise 5:** Delete files first, then directories in post-order.
- **Exercise 6:** `exists` can return `false` for a dangling link when following; delete via `deleteIfExists` or `delete` on the link itself.
- **Exercise 7:** No; permission failures are generally reported via `IOException`.
- **Exercise 8:** No; the spec states the method is not guaranteed atomic with other filesystem operations.
- **Exercise 9:** Path-based cleanup can affect the new object if the name was reused.
- **Exercise 10:** Checking relative/normalize/`Path.startsWith` is a lexical layer; filesystem-level confinement is still required.
- **Exercise 11:** Path prefix compares path components; String prefix compares raw text.
- **Exercise 12:** File-in-use policies vary across OSes/providers; handle errors per contract.
- **Exercise 13:** Consider suppressed exceptions, logging, or propagating while preserving `cause`.
- **Exercise 14:** Soft delete/quarantine with retention is needed instead of immediate entry deletion.
- **Exercise 15:** Isolated temp roots constrain ownership and avoid deleting real user files.
- **Exercise 16:** No; the API does not guarantee secure erasure or removing all copies.

## 21. Official Documentation and Points to Verify When Using

- [Java SE 17 — `java.nio.file.Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): contracts for `delete(Path)` and `deleteIfExists(Path)`, entry types, symbolic links, empty directories, potential non-atomicity, and I/O exceptions.
- [Java SE 17 — `java.nio.file.Path`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `resolve`, `normalize`, `isAbsolute`, `startsWith`, and filesystem-provider paths.
- [Java SE 17 — `java.nio.file.NoSuchFileException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/NoSuchFileException.html): a subtype when the entry does not exist.
- [Java SE 17 — `java.nio.file.DirectoryNotEmptyException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/DirectoryNotEmptyException.html): subtype when a directory is non-empty.
- [Java SE 17 — `java.nio.file.AccessDeniedException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/AccessDeniedException.html): access denied during operation.
- [Java SE 17 — `java.nio.file.FileVisitOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileVisitOption.html): `FOLLOW_LINKS` for tree traversal.
- [Java SE 17 — `java.nio.file.SimpleFileVisitor`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): callback pattern for traversing files/directories and handling traversal errors.
- [Java SE 17 — `java.nio.file.LinkOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` when inspecting entries.
- [Java SE 17 — `java.nio.file.SecureDirectoryStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-relative API that can mitigate certain races on supporting providers.

**Conclusion:** `Files.delete` requests deleting an entry where absence is reported as an error; `Files.deleteIfExists` accommodates absence via a boolean. **Neither deletes recursively, neither guarantees atomicity with other filesystem operations, both can still throw `IOException`, and both delete symbolic links rather than targets.** Delete strictly within authorized scope, handle exceptions per business rules, use post-order traversal when tree deletion is genuinely required, and never equate path deletion with wiping all copies of data on storage.
