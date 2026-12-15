# Java 7 — Files: Creating Files, Directories, and Parent Directories

## Objectives and Scope

When working with Java NIO.2, you may have a `Path` representing `reports/2026/summary.txt`, but that **does not mean** the file already exists. To create an **empty file**, a **single directory**, or **an entire missing parent directory tree**, you need to call the appropriate methods on `java.nio.file.Files`.

The three central methods, available since Java 7 and **still used on Java 17+**, are:

- `Files.createFile(Path file)` — creates **a new, initially empty file**. If the target already exists, an error is thrown; the method **does not automatically create parent directories**.
- `Files.createDirectory(Path dir)` — creates **a new single-level directory**. The parent directory must already exist, and the target must not be occupied by another entry.
- `Files.createDirectories(Path dir)` — creates **the target directory and any missing parent directories**. If the target directory already exists as an actual directory, the method can complete normally.

Their syntax looks similar, but **their contracts when the target already exists, when parent directories are missing, and when a creation step fails are very different**. In addition, creating an empty file is not the same as writing data to a file; many applications that want to write content immediately upon creation will choose `Files.write`, `Files.newBufferedWriter`, or `Files.writeString` with appropriate open options.

After this lesson, you will know how to:

1. Distinguish a `Path` (path representation) from an actual file/directory.
2. Choose the right method among `createFile`, `createDirectory`, and `createDirectories` based on your goal.
3. Handle `FileAlreadyExistsException`, missing parent directories, missing permissions, and file/directory conflicts.
4. Explain why `createFile` is an **atomic check-and-create** operation by contract, whereas `createDirectories` is not an atomic transaction for the entire tree.
5. Create parent directories before writing a file, avoiding opening a file in a way that erases existing content.
6. Use `CREATE_NEW`, `CREATE`, and `TRUNCATE_EXISTING` for their intended purposes.
7. Create temporary resources using `Files.createTempFile` and `Files.createTempDirectory` and clean them up within the proper scope.
8. Understand the relationship between relative paths, working directory, portability, and filesystem access permissions.
9. Assess risks of path traversal, symlinks, TOCTOU, and granting file-creation permissions when input comes from external sources.
10. Test both success and failure paths using temporary directories instead of modifying real project files.

All complete programs in this lesson compile with **`javac --release 17 -encoding UTF-8`** and have been tested on a modern Windows/JDK system. Utilities introduced after Java 7 have their **version explicitly noted** and are not misrepresented as already existing in Java 7.

## 1. A Path Is Not a Resource Creation Operation

`Path` was introduced in NIO.2 to represent an address in a file system. For example:

```java
Path file = Paths.get("reports", "2026", "summary.txt");
Path dir = file.getParent();
```

This is an **illustrative snippet** requiring imports for `java.nio.file.Path` and `java.nio.file.Paths`. It only creates two objects representing paths and **does not yet create a file or directory on disk**.

- `Paths.get(...)` constructs a `Path` using the default filesystem.
- `Path.getParent()` returns the parent directory path **syntactically**; it does not check whether the directory exists.
- `Files.createFile(file)` actually requests the file system to create a new file.
- `Files.createDirectory(dir)` actually requests creating a directory.
- `Files.createDirectories(dir)` can create multiple directories along the parent → child chain.

`Path.of(...)` is a convenient factory method also widely used in modern Java, but it was added in **Java 11**. When studying the NIO.2 features specifically from Java 7, `Paths.get(...)` is the choice that reflects the original syntax. Both work properly when compiling with `--release 17`.

### 1.1. Files and Directories Are Both Filesystem Entries

A name such as `"report.txt"` **does not force** the created entry to be a regular file just because of the `.txt` extension. The creation method itself determines the entry type:

- `Files.createFile(path)` requests creating a regular file.
- `Files.createDirectory(path)` requests creating a directory.
- `Files.createDirectories(path)` requests creating a directory and any missing parent directories.

Although you can choose a `.txt` extension for a directory name, that does not turn it into a regular file. Conversely, `createFile` cannot create a new regular file at a path where a directory with the same name already exists.

### 1.2. Java Uses IOException, Not Legacy Success/Failure Booleans

The creation methods on `Files` return the `Path` representing the created/requested entry, and use **checked `IOException`** or related exceptions when the operation cannot be completed. Do not interpret them like APIs returning `true`/`false`; for example:

```java
try {
    Files.createFile(path);
} catch (FileAlreadyExistsException e) {
    // A target entry already exists; handle according to the application contract.
}
```

This is an **illustrative snippet**: `path` must be defined, `Files`/`FileAlreadyExistsException` imported, and other `IOException` instances handled at an appropriate layer. `FileAlreadyExistsException` is a subtype of `IOException`, not a boolean status name.

## 2. Quick Decision Table

| Need | Suitable API | Missing parent directory? | Target already exists? |
| --- | --- | --- | --- |
| Create an **empty** regular file, must be new | `Files.createFile(file)` | Error, does not create parents | Error, typically `FileAlreadyExistsException` |
| Create a **single** directory, must be new | `Files.createDirectory(dir)` | Error, does not create parents | Error if an entry already exists |
| Ensure parent directory tree and target directory exist | `Files.createDirectories(dir)` | Automatically creates missing parents | No error just because target directory already exists |
| Create a **new file and write text**, no overwrite | `Files.writeString(file, text, UTF_8, CREATE_NEW, WRITE)` | Error if parent does not exist | Error if it already exists |
| Create/open a file for writing, allowing updates per contract | `Files.write` / `newBufferedWriter` with appropriate options | Requires parent to already exist | Depends on `CREATE`, `TRUNCATE_EXISTING`, `APPEND`, etc. |
| Create a new temporary file name chosen by the system | `Files.createTempFile(...)` | Containing directory must be valid | API chooses a new name, avoiding collisions per contract |
| Create a new temporary directory chosen by the system | `Files.createTempDirectory(...)` | Containing directory must be valid | API chooses a new name |

**Key takeaway:** `createDirectories` does **not** create the final file. If `target` is `data/reports/summary.txt`, do not pass all of `target` to `createDirectories` expecting a file; it will attempt to create **a directory named `summary.txt`**.

## 3. `Files.createFile` — Creating an Empty File Without Overwriting

API form:

```java
Path created = Files.createFile(file);
```

This is an illustrative snippet requiring `Path file` to be already created and `Files` imported.

Essential guarantees of `createFile`:

- On success, creates a **new, initially empty regular file**.
- If an entry with the same name already exists, the operation fails rather than deleting or overwriting the old content.
- **Checking existence and creating the new entry is an atomic operation** with respect to other filesystem activities, according to the Java contract and provider capability.
- It does **not** find and create any parent directories.
- Has an overload with `FileAttribute<?>... attrs` allowing initial attributes to be requested upon creation; attribute support depends on the provider.
- Does not write any line of text automatically; the initial size of the regular file in the example is 0 bytes.

### 3.1. Why Isn't "Check First, Then Create" Equivalent?

The following snippet has a race condition:

```java
if (Files.notExists(file)) {
    Files.createFile(file);
}
```

This is an **illustrative snippet that should not be used as a collision-prevention protocol**. Between `notExists` and `createFile`, another thread/process can still create an entry with the same name. `Files.createFile` already performs an atomic check-and-create, so when you need "create only if absent", it is usually better to **attempt creation directly and handle the exception** rather than treating a prior check as a solid guarantee.

Nor is this a general-purpose file locking mechanism. Creating a marker file and using that name as a locking protocol can leave stale files when the application crashes or create complex race handling. If locking is needed, examine dedicated locking mechanisms such as `FileChannel.lock` based on your specific requirements.

### 3.2. Program A: `CreateFileDemo.java`

```java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class CreateFileDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("files-create-file-");
        Path file = root.resolve("note.txt");
        Path parent = root.resolve("missing");
        Path nested = parent.resolve("child.txt");

        try {
            Files.createFile(file);
            System.out.println("created=" + Files.isRegularFile(file));
            System.out.println("sizeZero=" + (Files.size(file) == 0));

            try {
                Files.createFile(file);
                System.out.println("duplicate=unexpected");
            } catch (FileAlreadyExistsException ex) {
                System.out.println("duplicate=FileAlreadyExistsException");
            }

            try {
                Files.createFile(nested);
                System.out.println("missingParent=unexpected");
            } catch (IOException ex) {
                System.out.println("missingParentRejected=true");
            }

            Files.createDirectories(parent);
            Files.createFile(nested);
            System.out.println("nestedCreated=" + Files.isRegularFile(nested));
        } finally {
            Files.deleteIfExists(nested);
            Files.deleteIfExists(parent);
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 CreateFileDemo.java
java CreateFileDemo
```

**Verified stdout:**

```text
created=true
sizeZero=true
duplicate=FileAlreadyExistsException
missingParentRejected=true
nestedCreated=true
```

### 3.3. Explaining the Output

1. `Files.createTempDirectory` creates a **real directory** with a unique temporary name per the API; the program only operates inside it.
2. `Files.createFile(file)` creates `note.txt` and `Files.isRegularFile(file)` returns `true`.
3. `Files.size(file)==0` shows the file is initially empty.
4. The second `createFile(file)` call is rejected with `FileAlreadyExistsException` on the tested filesystem.
5. `nested` has a parent `missing` that does not exist yet. `createFile(nested)` does not create the parent; the program catches `IOException` and prints a generic result to avoid depending on provider-specific subtype names.
6. After `Files.createDirectories(parent)`, calling `createFile(nested)` succeeds.
7. `finally` cleans up exactly the entries the example created, in child-first, parent-last order.

**Remember:** `catch (IOException)` where the missing-parent test is performed is used to keep the example portable across filesystem providers. In production code, do not catch every `IOException` and ignore it, because a permission, quota, or other I/O error must be handled according to contract.

## 4. `Files.createDirectory` — Creating Only a Single Current-Level Directory

If you need **one new directory** and are certain the parent directory already exists, use:

```java
Files.createDirectory(path);
```

This call does not walk up to create missing parents. Nor does it become a no-op when the target directory itself already exists: that is what distinguishes it from `Files.createDirectories`.

Questions to determine:

- Does the parent directory already exist?
- Is the target path already occupied by a file, directory, or another entry?
- Do you have permission to create a directory under the parent?
- Do you need to set file attributes upon creation?
- Does the application want to **fail if the directory already exists**, or just **ensure the directory exists**?

If the requirement is "create new, fail if it exists", `createDirectory` fits. If it is "ensure the directory structure is set up", `createDirectories` is usually more suitable.

### 4.1. Program B: `CreateDirectoryDemo.java`

```java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class CreateDirectoryDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("files-create-dir-");
        Path single = root.resolve("single");
        Path nested = root.resolve("new-parent").resolve("child");

        try {
            Files.createDirectory(single);
            System.out.println("singleCreated=" + Files.isDirectory(single));

            try {
                Files.createDirectory(single);
                System.out.println("duplicate=unexpected");
            } catch (FileAlreadyExistsException ex) {
                System.out.println("duplicate=FileAlreadyExistsException");
            }

            try {
                Files.createDirectory(nested);
                System.out.println("missingParent=unexpected");
            } catch (IOException ex) {
                System.out.println("missingParentRejected=true");
            }

            System.out.println("parentAutoCreated=" +
                    Files.exists(nested.getParent()));
            Files.createDirectory(nested.getParent());
            Files.createDirectory(nested);
            System.out.println("manualHierarchyCreated=" +
                    Files.isDirectory(nested));
        } finally {
            Files.deleteIfExists(nested);
            Files.deleteIfExists(nested.getParent());
            Files.deleteIfExists(single);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CreateDirectoryDemo.java
java CreateDirectoryDemo
```

**Verified stdout:**

```text
singleCreated=true
duplicate=FileAlreadyExistsException
missingParentRejected=true
parentAutoCreated=false
manualHierarchyCreated=true
```

### 4.2. Analysis

- `singleCreated=true` shows that `Files.createDirectory(single)` created the directory.
- Calling it again with the same path receives `FileAlreadyExistsException` on the tested provider.
- `nested` has a parent `new-parent` that does not exist yet, so the first `createDirectory(nested)` fails.
- `parentAutoCreated=false` confirms the single-level method **does not create parent directories**.
- After creating `new-parent` first, creating `child` succeeds.

### 4.3. When Should You Avoid Calling Single-Level Creation?

For a multi-level structure, manually writing a loop to create `a`, `b`, `c` in sequence is both verbose and requires handling already-existing directories at each level. `Files.createDirectories` is designed for that requirement. However, it has semantics that **do not fail when the target is already a directory**, so if the contract must guarantee the directory is *brand new*, do not replace `createDirectory` with `createDirectories` without accounting for the behavioral difference.

## 5. `Files.createDirectories` — Creating Missing Parent Directories

Example:

```java
Path folder = Paths.get("data", "reports", "2026");
Files.createDirectories(folder);
```

This is an illustrative snippet requiring `Path`, `Paths`, and `Files` imports along with `IOException` handling.

If `data`, `data/reports`, and then `data/reports/2026` need to be created sequentially, `Files.createDirectories(folder)` requests creating the missing directories. Existing parent directories **do not need to be re-created**.

Key differences:

- **Idempotent regarding the goal of creating the directory tree:** repeated calls when the directory already exists do not fail solely because it already exists.
- If a component to traverse through is a **regular file** instead of a directory, creating children beneath it will fail.
- If an error occurs midway, **some parent directories may already have been created** before failure. This is **not** an "all or nothing" transaction.
- The target must be a directory; this method does not produce a regular file.
- `FileAttribute<?>... attrs` applies to newly created directories per contract, and is not a tool to automatically change permissions on all pre-existing directories.
- Does not guarantee you ultimately have full read/write permissions for files inside the directory; permissions, ACLs, mounts, and filesystem state still determine that.

### 5.1. Program C: `CreateDirectoriesDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class CreateDirectoriesDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("files-many-dirs-");
        Path first = root.resolve("a");
        Path second = first.resolve("b");
        Path third = second.resolve("c");
        Path blocker = root.resolve("blocker");

        try {
            Files.createDirectories(third);
            System.out.println("allParentsExist=" +
                    (Files.isDirectory(first)
                    && Files.isDirectory(second)
                    && Files.isDirectory(third)));

            Files.createDirectories(third);
            System.out.println("repeatedCallWorks=" +
                    Files.isDirectory(third));

            Files.createFile(blocker);
            try {
                Files.createDirectories(blocker.resolve("child"));
                System.out.println("fileAsParent=unexpected");
            } catch (IOException ex) {
                System.out.println("fileAsParentRejected=true");
            }

            System.out.println("blockerStillFile=" +
                    Files.isRegularFile(blocker));
        } finally {
            Files.deleteIfExists(blocker);
            Files.deleteIfExists(third);
            Files.deleteIfExists(second);
            Files.deleteIfExists(first);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CreateDirectoriesDemo.java
java CreateDirectoriesDemo
```

Output:

```text
allParentsExist=true
repeatedCallWorks=true
fileAsParentRejected=true
blockerStillFile=true
```

### 5.2. Explanation

1. `third` represents `root/a/b/c`. `Files.createDirectories(third)` creates all three missing subdirectories.
2. The second call does not fail merely because `c` already exists.
3. `blocker` is created as a **regular file**.
4. `blocker.resolve("child")` is a syntactically valid `Path`, but the filesystem cannot create a directory beneath an existing regular file.
5. The program catches `IOException` and prints `fileAsParentRejected=true`. The reported subtype may vary by provider; do not rely on a single specific exception class across all environments.
6. `blockerStillFile=true`: the failed operation does not automatically turn the regular file into a directory.

### 5.3. Idempotent Does Not Mean Safe Against Every Input

If the path `data/reports/2026` actually is an existing **directory**, `createDirectories` can complete normally. However:

- If `data` is a regular **file**, creating `data/reports` fails.
- If you lack permission to create entries under `data`, it fails even if the path is written properly.
- If `2026` is already a regular file rather than a directory, the operation cannot treat "already exists" as a success.
- If part of the tree was created and then an error occurred, the application must decide whether to keep the created parts or clean up only what **it actually owns**.
- If multiple threads/processes work concurrently, other directories may appear between steps; handle filesystem errors properly instead of assuming a static snapshot.

### 5.4. Be Careful with `getParent()`

Pattern for creating a file along with its parent directory:

```java
Path target = Paths.get("data", "reports", "summary.txt");
Path parent = target.getParent();
if (parent != null) {
    Files.createDirectories(parent);
}
Files.createFile(target);
```

This is an **illustrative snippet**, not a complete program. `getParent()` can be `null` if the path is just a single name like `"note.txt"`. When aiming to create a file in the current working directory, there is no reason to force creating a "null parent". Do not call `Files.createDirectories(target)` because that would create a **directory named `summary.txt`** instead of a regular file.

**Concurrency note:** The pattern above ensures the parent exists at creation time, but does not prevent filesystem changes between the two operations, especially when the directory is controlled by a third party. For untrusted input, consider additional filesystem-level security measures.

## 6. Creating an Empty File vs. Creating and Writing Content

A common source of confusion:

```java
Files.createFile(file);
```

This call creates an **empty file**. It does **not** write `"Hello"` and does not automatically open a text writer. If you want to write content, a separate operation is needed. In modern Java, for example:

```java
Files.writeString(file, "Hello", StandardCharsets.UTF_8);
```

This is an **illustrative snippet**, requiring `file`, `Files`/`StandardCharsets` imports, and `IOException` handling. `Files.writeString` was introduced in **Java 11**, **not** Java 7. In Java 7, you can use `Files.write(Path, byte[], OpenOption...)` or `Files.newBufferedWriter(...)`; those APIs still work well on Java 17+.

Not every scenario requires `createFile` followed immediately by `write`. If the contract is **"create new and write data, do not touch an existing file"**, you can open the file directly with `CREATE_NEW`, avoiding a redundant step between creation and writing.

### 6.1. Important `StandardOpenOption` Choices

| Option | Meaning | What to watch out for |
| --- | --- | --- |
| `CREATE_NEW` | Create a new file; fail if target already exists; atomic check-and-create | Use for creating new files **without overwriting** |
| `CREATE` | Create file if absent; if present, open according to other options | Does **not** guarantee an existing file is preserved |
| `WRITE` | Open for writing | Must be coordinated with create/truncate/append behavior |
| `TRUNCATE_EXISTING` | If opening an existing file for writing, set length to 0 | Can **lose old data** if misused |
| `APPEND` | Append to the end of the file per provider capability | Do not treat as a safe multi-process logging mechanism on its own |
| `READ` | Open for reading | Not a file-creation option |

`Files.writeString(path, text, charset)` when **no options are specified** has create-or-truncate semantics under its contract. Therefore, for important data, never assume calling `writeString` will "only create if absent". Specify options **intentionally**.

### 6.2. Program D: `WriteNewFileDemo.java`

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class WriteNewFileDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("files-write-new-");
        Path data = root.resolve("data");
        Path folder = data.resolve("2026");
        Path file = folder.resolve("message.txt");
        Path empty = folder.resolve("empty.txt");

        try {
            Files.createDirectories(folder);
            Files.writeString(file, "first", StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            System.out.println("initialContent=" +
                    Files.readString(file, StandardCharsets.UTF_8));

            try {
                Files.writeString(file, "other", StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
                System.out.println("overwrite=unexpected");
            } catch (FileAlreadyExistsException ex) {
                System.out.println("overwritePrevented=true");
            }

            System.out.println("stillFirst=" + Files.readString(file,
                    StandardCharsets.UTF_8).equals("first"));

            Files.createFile(empty);
            System.out.println("emptyFileSize=" + Files.size(empty));
            Files.writeString(empty, "ready", StandardCharsets.UTF_8);
            System.out.println("updatedEmpty=" + Files.readString(empty,
                    StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(empty);
            Files.deleteIfExists(file);
            Files.deleteIfExists(folder);
            Files.deleteIfExists(data);
            Files.deleteIfExists(root);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 WriteNewFileDemo.java
java WriteNewFileDemo
```

**Exact stdout:**

```text
initialContent=first
overwritePrevented=true
stillFirst=true
emptyFileSize=0
updatedEmpty=ready
```

### 6.3. What Was Demonstrated

- `Files.createDirectories(folder)` creates the two missing parent levels.
- `writeString(..., CREATE_NEW, WRITE)` creates a new file and writes `"first"`, without needing to call `createFile` beforehand.
- Repeating with `CREATE_NEW` when the file already exists is rejected; the old content remains `"first"`.
- `Files.createFile(empty)` creates an empty file; `Files.size(empty)==0`.
- `Files.writeString(empty,"ready",UTF_8)` then writes the content according to this overload's default semantics.

**Do not turn one successful test into a guarantee that all I/O completes intact under every failure.** When writing large data or encountering a mid-write error, a file created with `CREATE_NEW` may already exist with only **partial** content. If you need all-or-nothing file publishing, consider writing completely to an appropriate temporary file and then moving it to the target with the required contract and options; atomic move also depends on the provider and filesystem.

### 6.4. If the Project Still Targets Java 7

You can write this using the `Files.newBufferedWriter` API, which has existed in NIO.2 from the beginning:

```java
try (BufferedWriter writer = Files.newBufferedWriter(
        file,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    writer.write("first");
}
```

This is an **illustrative snippet** requiring `file` to be defined, imports for `java.io.BufferedWriter`, `Files`, `StandardCharsets`, `StandardOpenOption`, and `IOException` handling. For Java 17+, both `newBufferedWriter` and `writeString` remain applicable knowledge.

## 7. Creating Temporary Resources: Do Not Invent Fixed Names in Shared Directories

Applications often need temporary files to process intermediate data, buffer exports, or build artifacts before moving them to their final location. Do not use a fixed name like `"/tmp/report.tmp"` and assume it does not exist yet. Multiple processes can collide; a shared directory may contain files owned by other users.

`Files` provides dedicated factory methods:

- `Files.createTempFile(prefix, suffix)` — creates a new empty regular file in the default temporary area.
- `Files.createTempFile(dir, prefix, suffix)` — creates it **inside the specified directory**.
- `Files.createTempDirectory(prefix)` — creates a new temporary directory in the default area.
- `Files.createTempDirectory(dir, prefix)` — creates a new temporary directory inside the specified directory.

Overloads accepting `FileAttribute<?>... attrs` also allow requesting initial attributes when supported by the provider. **Do not assume the temporary directory always has the same path on every OS**; use the `Path` returned by the API.

### 7.1. Program E: `TempResourcesDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class TempResourcesDemo {
    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("files-temp-");
        Path first = null;
        Path second = null;
        Path child = null;

        try {
            first = Files.createTempFile(root, "job-", ".tmp");
            second = Files.createTempFile(root, "job-", ".tmp");
            child = Files.createTempDirectory(root, "results-");

            System.out.println("uniqueNames=" + !first.equals(second));
            System.out.println("firstIsFile=" + Files.isRegularFile(first));
            System.out.println("secondIsFile=" + Files.isRegularFile(second));
            System.out.println("childIsDirectory=" + Files.isDirectory(child));
            System.out.println("emptyFile=" + (Files.size(first) == 0));
            System.out.println("underRoot=" +
                    (first.getParent().equals(root)
                    && second.getParent().equals(root)
                    && child.getParent().equals(root)));
        } finally {
            if (first != null) Files.deleteIfExists(first);
            if (second != null) Files.deleteIfExists(second);
            if (child != null) Files.deleteIfExists(child);
            Files.deleteIfExists(root);
        }
    }
}
```

Command:

```bash
javac --release 17 -encoding UTF-8 TempResourcesDemo.java
java TempResourcesDemo
```

Output:

```text
uniqueNames=true
firstIsFile=true
secondIsFile=true
childIsDirectory=true
emptyFile=true
underRoot=true
```

### 7.2. Lifecycle Analysis

- `createTempDirectory` allocates a new directory; the actual name is generated by the API, and the program avoids printing it so the output stays environment-independent.
- Two `createTempFile` calls with the same prefix/suffix yield two distinct files in the test.
- Temporary files are initially empty.
- All entries are created inside the example's own temporary directory.
- `finally` deletes the created files/directories and deletes `root` only after all child entries are removed.

**Note:** `Files.createTempFile` does not automatically delete the file when the program exits. If cleanup is required, establish a clear lifecycle. `deleteOnExit` is another mechanism, but it should not be relied upon as the sole solution for long-running processes, numerous temporary files, or abnormal crashes.

### 7.3. Do Not Use Temp Files in Untrusted Directories Without Considering Permissions

For sensitive data, choose a temporary directory with appropriate protection and review initial permissions/attributes. A temp file does not automatically mean "readable only by owner" on every provider. If writing sensitive data, design permissions/ACLs and cleanup properly from creation time, rather than just using a `.tmp` extension.

## 8. Race Conditions: Why `createFile` Has Its Own Distinct Value

Two concurrently running threads can both observe `Files.notExists(target) == true` and then both decide to create the file. Thus, the check-then-create pattern does not guarantee only one thread wins. `Files.createFile(target)` performs an atomic check-and-create by contract, meaning that **at the same path**, only one creation call succeeds; the other calls observe that the path is already occupied and must handle the failure.

To observe this without depending on scheduling luck, test multiple threads simultaneously creating **the same filename** in a temporary directory.

### 8.1. Program F: `AtomicCreateDemo.java`

```java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class AtomicCreateDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException, ExecutionException {
        Path root = Files.createTempDirectory("files-atomic-");
        Path target = root.resolve("one-winner.txt");
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<Boolean>> results = new ArrayList<>();
            for (int i = 0; i < 8; i++) {
                results.add(pool.submit(() -> {
                    start.await();
                    try {
                        Files.createFile(target);
                        return true;
                    } catch (FileAlreadyExistsException ex) {
                        return false;
                    }
                }));
            }

            start.countDown();
            int winners = 0;
            for (Future<Boolean> result : results) {
                if (result.get()) winners++;
            }
            System.out.println("successfulCreates=" + winners);
            System.out.println("alreadyExisted=" + (8 - winners));
            System.out.println("finalFilePresent=" +
                    Files.isRegularFile(target));
        } finally {
            pool.shutdownNow();
            Files.deleteIfExists(target);
            Files.deleteIfExists(root);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 AtomicCreateDemo.java
java AtomicCreateDemo
```

**Stdout on the tested filesystem:**

```text
successfulCreates=1
alreadyExisted=7
finalFilePresent=true
```

### 8.2. Lessons from the Contention Experiment

- Eight tasks wait on a `CountDownLatch` before calling `createFile(target)`.
- One task successfully creates the file.
- The remaining tasks receive `FileAlreadyExistsException` on the tested provider and return `false`.
- `main` collects results via `Future`; if any other uncaught error occurs, the exception from the task surfaces via `ExecutionException` instead of being silently treated as a "valid failure".
- `finally` shuts down the executor and cleans up the file in the temporary directory.
- This result reflects the atomic check-and-create contract of `createFile` on the tested filesystem; it **does not prove** the application has a distributed locking system, timeout mechanism, or atomic full-file publishing transaction.

**Recommendation:** When the business rule is "create exactly once if absent", use an atomic creation mechanism instead of combining `exists` + `create`. However, when the goal is to **write full content** and then publish it, you also need to address partial writes, recovery, retries, and visibility.

## 9. Every Creation Operation Can Throw IOException: Handle Errors Intentionally

Creation methods can fail for many reasons beyond a name already existing:

- The parent directory does not exist.
- Insufficient access or write permissions.
- A path component is a regular file instead of a directory.
- The target file/directory already exists.
- The file system is full or quota is exceeded.
- The path name is invalid according to the provider.
- The file is locked or blocked by an OS-specific policy.
- A target on a network filesystem suffers an I/O error or state change between operations.
- Another entry/symlink appears during the operation.

### 9.1. Table of Common Exceptions

| Exception | Common Meaning | Handling Approach |
| --- | --- | --- |
| `FileAlreadyExistsException` | An entry already occupies the name to be created | If `CREATE_NEW` was intentional, report conflict; do not overwrite automatically |
| `NoSuchFileException` | A required component/file does not exist | Check parent, path, and directory creation logic |
| `AccessDeniedException` | Access was denied | Check permissions, ACLs, and running account |
| `NotDirectoryException` | A component expected to be a directory is not | Check path and entry type |
| `DirectoryNotEmptyException` | Deleting a non-empty directory | Clean up only child entries owned by the application |
| Other `IOException` | General I/O error or provider condition not mapped to a specific subtype | Log/propagate per contract, do not guess |

These specific subtypes are **optional depending on the filesystem provider in many cases**. Do not write business logic assuming every OS throws the exact same subtype for "parent missing" or "file in the middle of the path". For cross-platform tests, you can verify **rejection behavior** while checking specific exceptions on the providers you support.

### 9.2. Do Not Swallow Errors Just to Keep the Program "Running"

```java
try {
    Files.createDirectories(dir);
} catch (IOException ignored) {
    // Not recommended: unknown whether the directory exists or not.
}
```

This is an **anti-pattern snippet**. If the actual failure is missing permissions or disk full, subsequent file-write steps may fail in confusing ways. Instead of ignoring it:

- Handle only errors the caller can actually recover from.
- If the goal is "existing directory is fine", rely on `createDirectories` semantics; do not use a catch-all to fake idempotency.
- For unrecoverable errors, propagate or translate the exception along with its `cause` at the application boundary.
- Do not automatically retry every `IOException` infinitely; for permission errors or invalid paths, retrying will not make the problem go away.

## 10. Do Not Try to Use `Files.exists` as a Synchronization Protocol

`Files.exists(path)` checks state at **the moment of inspection**, but does not eliminate races with other operations. Even `Files.exists(path)==false` does not always prove "the file definitely does not exist"; when permissions are lacking or state is indeterminate, both `exists` and `notExists` may fail to confirm what you need.

Example not to rely on:

```java
if (!Files.exists(target)) {
    Files.writeString(target, "data", StandardCharsets.UTF_8);
}
```

This is an **incorrect illustrative snippet for a "never overwrite" requirement**, because another process may create the file after `exists`. Moreover, the `writeString` overload without explicit options has create/truncate semantics, creating an overwrite risk under a race.

If the goal is to write only when absent:

```java
Files.writeString(target, "data", StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
```

This is an illustrative snippet requiring imports for `Files`, `StandardCharsets`, `StandardOpenOption`, and `IOException` handling. For Java 7, use `newBufferedWriter` or `Files.write` with the `CREATE_NEW` option instead of `writeString`, which was added in Java 11.

## 11. Path Safety: Creating Resources in the Allowed Directory

When a path comes from a user request/API, the danger is not only whether it already exists. If a service expects to create files only inside directory `base`, but allows `../secret.txt` or an untrusted **absolute path**, it could write a file outside its intended scope.

A basic lexical check:

```java
Path base = Paths.get("storage").toAbsolutePath().normalize();
Path requested = Paths.get("reports", "summary.txt");

if (requested.isAbsolute()) {
    throw new IllegalArgumentException("Absolute path not allowed");
}
Path target = base.resolve(requested).normalize();
if (!target.startsWith(base)) {
    throw new IllegalArgumentException("Path escapes base");
}
Files.createDirectories(target.getParent());
Files.createFile(target);
```

This is an **illustrative snippet**, not a complete security boundary. It can block some purely lexical `..` cases, but it is **not sufficient** against symlinks/reparse points, mounts, races, and filesystem permissions.

### 11.1. Program G: `SafeBaseDemo.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class SafeBaseDemo {
    public static void main(String[] args) throws IOException {
        Path base = Files.createTempDirectory("files-safe-base-")
                .toAbsolutePath().normalize();
        Path relative = Path.of("reports", "2026", "data.txt");
        Path parent = base.resolve("reports");
        Path nested = parent.resolve("2026");
        Path target = base.resolve(relative).normalize();

        try {
            System.out.println("relativeIsAbsolute=" + relative.isAbsolute());
            System.out.println("goodWithinBase=" + target.startsWith(base));
            Files.createDirectories(target.getParent());
            Files.createFile(target);
            System.out.println("createdWithinBase=" +
                    Files.isRegularFile(target));

            Path escape = Path.of("..", "outside.txt");
            System.out.println("escapeAllowed=" +
                    base.resolve(escape).normalize().startsWith(base));
            Path absoluteInput = base.getRoot().resolve("elsewhere.txt");
            System.out.println("absoluteInputRejected=" +
                    absoluteInput.isAbsolute());
            System.out.println("stringPrefixIsDangerous=" +
                    "sandbox_evil".startsWith("sandbox"));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(nested);
            Files.deleteIfExists(parent);
            Files.deleteIfExists(base);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 SafeBaseDemo.java
java SafeBaseDemo
```

Output:

```text
relativeIsAbsolute=false
goodWithinBase=true
createdWithinBase=true
escapeAllowed=false
absoluteInputRejected=true
stringPrefixIsDangerous=true
```

### 11.2. Why This Test Is Useful and Its Limitations

- `Path.of(...)` is from **Java 11**, still suitable in Java 17+; if targeting Java 7 code, use `Paths.get(...)`.
- `goodWithinBase=true`: A path combined via `resolve` and `normalize` remains beneath `base` in terms of path components.
- `escapeAllowed=false`: The path `../outside.txt` is lexically detected as escaping `base`.
- `absoluteInputRejected=true` shows that absolute input requires an explicit policy instead of trusting `resolve` to force it inside `base`.
- `"sandbox_evil".startsWith("sandbox")` returns `true` on **`String`**, proving that text prefix comparison cannot replace `Path.startsWith`.
- Successfully creating a file in a temp `base` **does not prove** a sandbox is genuinely safe against symlinks and race conditions.

If the application processes untrusted input, consider a directory-relative design with provider-appropriate symlink/TOCTOU protection, proper OS permissions, a `base` directory attackers cannot modify, and APIs such as `SecureDirectoryStream` when supported by the filesystem. Do not advertise `normalize()+startsWith()` as a comprehensive solution.

## 12. Permissions and Initial Attributes

`Files.createFile`, `createDirectory`, `createDirectories`, and certain temp factories have overloads accepting `FileAttribute<?>... attrs`. These attributes are set when creating the **new entry** according to provider capability, avoiding certain time windows caused by "create first, then `setPermissions`".

Illustrative example on a filesystem supporting **POSIX file permissions**:

```java
FileAttribute<Set<PosixFilePermission>> ownerOnly =
        PosixFilePermissions.asFileAttribute(
                PosixFilePermissions.fromString("rwx------"));
Files.createDirectory(directory, ownerOnly);
```

This is an **illustrative snippet**, requiring imports for `java.nio.file.attribute.FileAttribute`, `PosixFilePermission`, `PosixFilePermissions`, and `java.util.Set`, along with `Files` and a `directory` definition. **This is not portable across all filesystems**: for instance, the Windows default provider typically does not support this style of POSIX attributes and may reject it. You must verify the actual provider, policy, and permission contract, or use ACLs/appropriate security measures.

### 12.1. Parent Permissions Matter

To create `base/child/file.txt`, permission to create entries under `base/child` affects the outcome. `createDirectories` is not a tool to "elevate privileges" or bypass ACLs. In containerized environments, a service account may only be able to write to mounted or explicitly granted directories; correct source code alone is not enough.

### 12.2. Attributes of Existing Directories Are Not Reapplied Automatically

If `Files.createDirectories(dir, attrs)` encounters an already existing parent directory, do not treat that call as a command to "update every directory to `attrs` permissions". Attributes apply when creating new entries according to the provider; changing permissions on an existing entry is a separate operation requiring explicit authorization.

## 13. Cleanup and Partial Failure: Always Know Which Entries You Own

Many real-world bugs occur during rollback:

- `createDirectories` creates `a` and `a/b`, then fails at `a/b/c`.
- The application catches the exception and recursively deletes `a`, even though `a` may already have existed and contained data owned by someone else.
- Another task just created a file inside the directory the application intends to delete.
- Cleanup begins after a file write fails, but the application fails to distinguish a pre-existing file from one it just created.

**Do not delete a directory merely because you called `createDirectories` on that path.** This method might not have created the target directory at all (because it already existed), and might have created only some intermediate parents along the way.

### 13.1. How to Test Safely

In the programs above:

1. Create a dedicated temporary directory with `Files.createTempDirectory`.
2. Operate strictly inside that directory.
3. Track every file/directory that will be created.
4. Use `try/finally`.
5. Delete files first, then subdirectories, and finally the root.
6. Never touch pre-existing paths outside the test scope.

`Files.deleteIfExists(path)` deletes only the specified entry if applicable; it does not recursively delete an entire directory. If the directory is non-empty, the operation may throw `DirectoryNotEmptyException`. That helps prevent a single call from accidentally wiping an entire data tree.

### 13.2. Automated Cleanup via Tree Walk Requires Clear Constraints

For a temporary tree **completely owned by the test**, you can walk depth-first and delete each entry. However, do not turn a recursive delete routine into the default method for directories coming from user input. With symlinks, races, or shared directories, an uncontrolled recursive delete function can cause severe damage.

The safest approach for learning examples is to **create a dedicated temp root** and clean up strictly the entries created by the example. In real applications, clearly define ownership, retention, and how to handle cleanup failures.

## 14. Relative Paths and Working Directory When Creating Resources

Example:

```java
Files.createDirectories(Paths.get("logs", "2026"));
```

This is an **illustrative snippet** requiring `Paths`/`Files` imports and `IOException` handling. If the path is relative, the actual location depends on the process's **working directory** and provider.

Do not assume:

- Relative paths always start from the source directory.
- Relative paths always start from the project root.
- Relative paths always start from the directory containing the JAR.
- The IDE and container use the same working directory.
- Windows and Linux accept the same path syntax containing `\` characters.

When directories must exist at a specific location, pass the base explicitly:

```java
Path base = Paths.get("application-data").toAbsolutePath().normalize();
Path reports = base.resolve("reports").resolve("2026");
Files.createDirectories(reports);
```

This is an **illustrative snippet**. In deployed systems, it is better to obtain the base from configuration, CLI arguments, an OS-provided directory, or a well-defined dependency, rather than implicitly forcing everything to depend on the working directory.

### 14.1. Do Not Confuse Resources Inside a JAR with Files on the Filesystem

`src/main/resources/config.json` is a path in the source tree during development. Once packaged into a JAR, a resource file may no longer be a **regular file** that can be created/deleted with `Files.createFile` on the default filesystem. If you want to **read packaged resources**, use the appropriate classpath resource API, such as `getResourceAsStream`.

If you need to **create and modify configuration files at runtime**, choose a writable directory outside the JAR, rather than attempting to create files inside the archive or source tree.

## 15. Common Misconceptions

### 15.1. "createFile automatically creates parent directories"

No. `Files.createFile(root.resolve("a/b/file.txt"))` can fail if `a` or `b` does not exist yet. To ensure parents exist, call `createDirectories(file.getParent())` first, with a `null` check and proper input validation.

### 15.2. "createDirectories also creates the final file if the name has a .txt extension"

No. `createDirectories` only creates **directories**, even if the last segment is `file.txt`. If you need a file, create its parent first, then create the file.

### 15.3. "createDirectory and createDirectories differ by just one letter s"

Wrong. `createDirectory` creates **one level** and fails if the target already exists. `createDirectories` creates **necessary parents** and does not error solely because the target directory already exists.

### 15.4. "If the directory already exists, createDirectories always succeeds"

If the target directory truly exists and there are no other filesystem issues, the call can complete. But if a component to traverse is a **regular file**, permissions are denied, or an I/O error occurs, it still fails. Idempotent does not mean ignoring all errors.

### 15.5. "createFile can overwrite an old file to produce an empty file"

No. `createFile` uses create-new semantics, not replace-existing-content semantics. If an old file with the same name exists, handle the conflict according to contract rather than automatically deleting the old file.

### 15.6. "Files.writeString never overwrites by default"

False. The default overload has create-or-truncate semantics per contract. When you need to create a new file without overwriting, choose `CREATE_NEW` and handle the exception.

### 15.7. "Checking exists first makes creating new files safe under concurrency"

No. Check-then-act has a race condition. `CREATE_NEW` or `createFile` is the right tool when you need atomic create-if-absent per the filesystem contract.

### 15.8. "createDirectories creates everything or creates nothing"

No. An error can occur after some parent directories have already been created. Do not roll back by deleting the entire tree if part of it already belonged to someone else beforehand.

### 15.9. "Files.exists returning false proves no entry exists"

Not always. If the filesystem cannot verify the state, the query may not give definitive proof. If you need to perform an operation, attempt the operation and handle `IOException`.

### 15.10. "Files.createTempFile automatically deletes itself after the program finishes"

There is no such guarantee. A created temp file is a real file; retention/cleanup must be managed. In case of process crash or changed permissions, cleanup may not succeed.

### 15.11. "normalize + startsWith is a complete security sandbox"

No. Lexical checks ignore the semantics of symlinks and certain filesystem races. If untrusted paths are used, appropriate access control and filesystem operations must be designed.

### 15.12. "Having permission to create a file means having permission to create all parent directories"

No. Permission to create an entry depends on the parent directory, ACLs, and provider policies. `createDirectories` does not elevate privileges.

### 15.13. "Creating a file successfully means the data has been durably written"

`createFile` only creates an empty file. `Files.write`/`writeString` still carry possibilities of partial writes or I/O errors; durability/publish semantics are a separate concern. Do not use a boolean `Files.exists` to claim content has been safely written and synced to storage.

### 15.14. "Simply deleting the directory after an error is proper rollback"

If the directory existed previously, or contains data created by another party, deleting it can destroy data. Track ownership of each entry instead of blindly deleting the whole tree.

## 16. Testing Matrix

| Scenario | API | Expectation |
| --- | --- | --- |
| Create a new regular file | `Files.createFile(file)` | File exists and is initially empty |
| Create again with the same name | `Files.createFile(file)` | Fails, typically `FileAlreadyExistsException` |
| File's parent does not exist | `Files.createFile(nested)` | Fails, does not create parent automatically |
| Create a single-level directory | `Files.createDirectory(dir)` | Succeeds if parent exists and target does not |
| Create the single-level directory again | `Files.createDirectory(dir)` | Fails because it already exists |
| Parent directory does not exist | `Files.createDirectory(nested)` | Fails, does not create parent automatically |
| Multi-level parent directories missing | `Files.createDirectories(deep)` | Creates missing levels |
| Call `createDirectories` a second time | Same `deep` | Completes normally if it is a directory |
| A parent component is a file | `createDirectories(file.resolve("child"))` | Fails |
| Create new and write text | `writeString(..., CREATE_NEW, WRITE)` | Creates file and writes content |
| Create new on an existing file | `writeString(..., CREATE_NEW, WRITE)` | Fails, does not overwrite |
| Create temp file twice | `createTempFile` | Different names; separate files created |
| Temp directory | `createTempDirectory` | Directory is actually created |
| Eight threads creating the same file | `createFile` | Only one call succeeds on the test FS |
| Input contains `..` | `base.resolve(input).normalize()` | May escape base; must be checked |
| Input is absolute | `base.resolve(input)` | May lie outside base |
| Symlink pointing outside base | Lexical check alone | Insufficient; must check at filesystem level |

### 16.1. Tests Should Use Temporary Directories

Do not test by running `Files.createFile("README.md")` or `Files.createDirectories("src/main/resources")` inside a real repository. Instead, create a root with `Files.createTempDirectory`, create entries only under that root, print boolean/size properties rather than machine-dependent absolute names, and clean up after the test.

### 16.2. Testing Failure Paths Beyond Just Checking Catch

For a duplicate file case, verify **the old content was not altered**. For a file sitting in the middle of a directory tree, verify **the blocker file still remains**. For a missing parent case, verify the method did not silently create the parent. For `createDirectories`, verify repeated calls do not fail when the directory already exists with the right type.

### 16.3. Tests Do Not Replace Security Audits

Testing lexical traversal is just one layer. For user-supplied paths in applications handling real data, test symlinks/reparse points, permissions, mount points, and concurrency if they fall within your threat model.

## 17. Application Usage Workflow

When you need to create `data/reports/summary.txt`:

1. **Determine the writable root/base** explicitly via configuration.
2. **Determine whether a file or directory** is the final target.
3. **Define the already-exists policy**: fail-if-exists, reuse directory, append, overwrite, or versioned filename.
4. **Validate input**: relative/absolute, `..` components, valid filename, character limits, and path limits.
5. **Create parent directories** using `Files.createDirectories(parent)` if the contract allows existing directories.
6. **Create the file** via `Files.createFile` or open a writer with `CREATE_NEW` if overwriting is forbidden.
7. **Write content** using explicit APIs and charset when needed, without confusing empty file creation with file writing.
8. **Handle errors selectively**: duplicate, missing permissions, invalid parent, quota/I/O, symlinks.
9. **Close streams/writers** with try-with-resources; do not leave resources open after completion.
10. **Manage rollback/cleanup** strictly on entries actually owned by the application.
11. **For untrusted input**, add filesystem access controls, symlink policies, and race mitigation at the appropriate boundary.
12. **Test cross-platform** using a temporary test root and both initial states: entry absent and entry already present.

### Pre-merge Checklist

- [ ] Chosen the right method among `createFile`, `createDirectory`, `createDirectories` for the desired behavior.
- [ ] Did not call `createDirectories` on a path ending in a **file**.
- [ ] Did not assume `createFile` or `createDirectory` automatically creates parent directories.
- [ ] Checked `getParent() == null` when the path could be a single name.
- [ ] Did not rely on `exists` + `create` to guarantee no overwrite under concurrency.
- [ ] When creating a new file with content, used `CREATE_NEW` with the appropriate writer/`Files` call.
- [ ] Did not use `TRUNCATE_EXISTING` if old data must be preserved.
- [ ] Handled checked `IOException` and useful subtypes without swallowing errors.
- [ ] Included tests for existing file, existing directory, missing parent, and file-as-parent.
- [ ] Did not assume `createDirectories` is a full-tree atomic transaction.
- [ ] Did not delete a directory that may have pre-existed or be in use by another party.
- [ ] Did not hardcode a developer's filesystem path; preferred a configured base.
- [ ] Did not confuse classpath/JAR resources with directly writable regular files.
- [ ] Applied permission constraints and threat modeling if input comes from users.
- [ ] If using `Files.writeString`/`Path.of`, verified they were added in Java 11 and are supported by the runtime.
- [ ] Managed temporary file lifecycles and scoped cleanup properly.

## 18. Exercises and Guided Answers

**Exercise 1 — Distinguishing APIs.** You have a `Path` to `reports/2026/result.csv`, and the `reports` directory does not exist yet. Among the three methods `createFile`, `createDirectory`, and `createDirectories`, determine the call order to create an **empty file** in the right place.

**Exercise 2 — Duplicate.** Create `notes.txt` with `Files.createFile`, call it a second time, and observe the exception. What happens to the content already in the file?

**Exercise 3 — Single-Level vs. Multi-Level.** Write a program to create `a/b/c` in a temporary root: try `createDirectory(c)` first, then use `createDirectories(c)`. How do the two outcomes differ?

**Exercise 4 — Idempotency.** Create `a/b/c` with `createDirectories`, then call it again on the same path. Why is the second call's behavior desirable during application structure initialization?

**Exercise 5 — Entry Type Conflict.** Create a regular file named `blocker`; try to create a directory `blocker/child`. Catch the error and verify `blocker` is still a file.

**Exercise 6 — CREATE_NEW.** Write `"first"` into a new file using `Files.writeString(..., CREATE_NEW, WRITE)`. Call again with `"second"`. Verify the file still holds `"first"`.

**Exercise 7 — Temporary Files.** Create a temp directory and two temp files with the same prefix/suffix. Print booleans comparing names, file/directory types, and clean up everything in `finally`.

**Exercise 8 — Race.** Have eight threads create the same file concurrently. Why does `Files.createFile` ensure only one call succeeds better than check-then-create? Why does that result not prove the atomicity of a **multi-byte file write**?

**Exercise 9 — Missing Parent.** Write a method taking `Path target`, creating parent directories if needed, then creating the file. For a single-name path `"note.txt"`, what can `getParent()` return?

**Exercise 10 — Rollback.** `createDirectories` fails after creating several parents. Explain why you must not automatically delete every directory along the creation path without knowing which directories existed beforehand.

**Exercise 11 — Path Traversal.** An API receives `"../outside.txt"` and an absolute path. Propose a lexical check step, then list at least two limitations regarding symlinks/races.

**Exercise 12 — Permissions.** If the application has permission to create files in `/app/data` but lacks permission to create `/app/system`, will `createDirectories` automatically bypass permissions to succeed? Should the fix be in deployment or on the filesystem?

**Exercise 13 — Java 7 vs. Modern Java.** Why is `Files.createDirectories` a Java 7 API while `Files.writeString` is Java 11+? If you must compile with `--release 7`, how would you use `Files.write` or `newBufferedWriter`?

**Exercise 14 — Resources.** Why does `Paths.get("src/main/resources/config.json")` not guarantee reading the resource after JAR packaging? If you need to create a runtime config file, where should it be placed?

**Exercise 15 — Portable Tests.** Convert a test currently writing to `C:\Users\developer\Desktop` to a test creating a temporary directory. Compare stability across IDE, CI, Windows, and Linux runs.

### Short Answers

- **Exercise 1:** Obtain `target.getParent()`, call `Files.createDirectories` on the parent if valid; then call `Files.createFile(target)`.
- **Exercise 2:** The second call is rejected; `createFile` does not have overwrite semantics for existing files.
- **Exercise 3:** `createDirectory` does not create parents automatically; `createDirectories` creates missing levels.
- **Exercise 4:** Directory tree setup can re-run without failing merely because directories already exist.
- **Exercise 5:** A file cannot serve as a parent directory for children; `blocker` remains intact.
- **Exercise 6:** `CREATE_NEW` fails when the name already exists; previous content is preserved.
- **Exercise 7:** Temp APIs create new entries; cleaning up files/directories remains the program's responsibility.
- **Exercise 8:** Atomic check-and-create of a file differs from atomic publishing of full file contents.
- **Exercise 9:** `getParent()` can be `null`; do not pass `null` to `createDirectories`.
- **Exercise 10:** You cannot infer which directories you created from the overall result; cleanup must be based on ownership.
- **Exercise 11:** Verify relative path and lexical containment; filesystem-level protections against symlinks/TOCTOU are still needed.
- **Exercise 12:** No; missing permissions must be resolved via permissions/deployment or choosing an appropriately permitted path.
- **Exercise 13:** `writeString` is a modern convenience; Java 7 already had `newBufferedWriter` and `Files.write`.
- **Exercise 14:** Classpath resources may reside inside a JAR; modifiable configuration requires an external directory.
- **Exercise 15:** A dedicated temp directory reduces environment coupling and avoids altering user files.

## 19. Official Documentation Still Applicable

- [Java SE 17 — `java.nio.file.Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): contracts for `createFile`, `createDirectory`, `createDirectories`, `createTempFile`, `createTempDirectory`, `write`, `writeString`, `deleteIfExists`, and exceptions.
- [Java SE 17 — `java.nio.file.Path`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `getParent`, `resolve`, `normalize`, `startsWith`, and filesystem provider semantics.
- [Java SE 17 — `java.nio.file.StandardOpenOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardOpenOption.html): `CREATE_NEW`, `CREATE`, `WRITE`, `TRUNCATE_EXISTING`, `APPEND`.
- [Java SE 17 — `java.nio.file.FileAlreadyExistsException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileAlreadyExistsException.html): common checked exception when creating an entry that already exists.
- [Java SE 17 — `java.nio.file.NoSuchFileException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/NoSuchFileException.html): missing required entry.
- [Java SE 17 — `java.nio.file.attribute.PosixFilePermissions`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/PosixFilePermissions.html): POSIX permission attributes when supported by the provider.
- [Java SE 17 — `java.nio.file.SecureDirectoryStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-relative operation model reducing certain races on supporting providers.
- [Java SE 17 — `java.nio.charset.StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): explicit UTF-8 when writing text.

**Conclusion:** `Files.createFile` creates a **new empty file** without overwriting; `Files.createDirectory` creates **a single new directory level**; `Files.createDirectories` creates **missing parent directory trees** and accepts already-existing directories. When you want to create a new file and write data, use `CREATE_NEW` with the corresponding write API. Always determine the base path, access permissions, already-exists policy, concurrent access risks, and cleanup responsibility. Creating correctly is only the first step; content integrity and security boundaries must be designed separately.
