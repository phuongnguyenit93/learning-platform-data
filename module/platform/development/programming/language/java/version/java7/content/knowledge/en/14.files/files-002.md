# `Files` in Java: Creating Temporary Files and Managing Cleanup

## 1. Goal: Temporary Resources Must Have a Clear Lifecycle

Java applications need temporary files when generating intermediate content before exporting reports, handling uploads, extracting archives in an isolated workspace, preparing data for libraries that only accept file paths, or running tests involving I/O operations. A temporary file is still **a real file on the file system**—it can consume disk space, contain sensitive data, and remain behind if the program does not clean it up.

Java provides the standard APIs in `java.nio.file.Files`:

- `Files.createTempFile(prefix, suffix)`: creates an **empty file** with a provider-generated name in the default temporary directory.
- `Files.createTempFile(dir, prefix, suffix)`: creates a temporary file **inside the specified directory**.
- `Files.createTempDirectory(prefix)`: creates an **empty temporary directory** in the default temporary directory.
- `Files.createTempDirectory(dir, prefix)`: creates an empty temporary directory inside `dir`.
- `Files.delete(path)`: deletes the specified entry; throws an error if deletion fails.
- `Files.deleteIfExists(path)`: deletes if it exists; returns `false` if it does not exist, yet **can still throw `IOException`** if deletion fails.

**What determines correctness:** `createTempFile`/`createTempDirectory` **do not automatically schedule deletion when the method returns or when the JVM stops**. Code that creates files must have a cleanup plan **for both success and failure paths**.

Lifecycle mental model example:

```text
Create temporary file/workspace
        ↓
Write / read / process data
        ↓
Close all open streams, channels, readers, writers
        ↓
Delete child files and subdirectories (if any)
        ↓
Delete the root temporary directory
        ↓
Verify clean state or report cleanup error
```

In this lesson, examples run on **Java 17+**, using only the standard JDK. `Files.createTempFile`, `createTempDirectory`, `delete`, and `walkFileTree` have existed since Java 7 and are still used in modern Java; `Files.writeString`/`readString` are utilities added in Java 11.

## 2. Creating a Temporary File with `Files.createTempFile`

### 2.1. Creating in the Default Temporary Directory

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path temp = Files.createTempFile("report-", ".txt");
```

This is **illustrative code inside a method with `IOException` handling**. If successful, `temp` represents an **actual created empty file** whose name starts with `report-` and ends with `.txt` according to provider rules.

Example of a name that may appear:

```text
/tmp/report-482173106824536789.txt
```

**No fixed name is guaranteed to match the example:** the generated portion is an implementation detail, and the temporary directory path depends on the operating system and environment configuration. When writing tests, inspect properties (such as `Files.isRegularFile(temp)`), rather than hard-coding the entire generated path.

Parameters:

| Parameter | Example | Role |
| --- | --- | --- |
| `prefix` | `"report-"` | Filename prefix hint to identify purpose |
| `suffix` | `".txt"` | Filename suffix or extension hint |
| `dir` (depending on overload) | `Path` to an existing directory | Where to create the temporary file |
| `attrs` (depending on overload) | `FileAttribute<?>...` | Attributes to set upon creation, if supported by provider |

According to the `Files` API, `prefix` can be `null` and `suffix` can be `null` (if `suffix` is `null`, the default is typically `.tmp`); specific naming constraints depend on the file-system provider. Do not confuse this with certain legacy requirements of `java.io.File.createTempFile`, where the prefix had to be at least three characters long.

`Files.createTempFile` creates a new file that did not exist prior to that call. **There is no need to generate a random name yourself and call `Files.exists` before creating**: the "check-then-create" approach is not atomic, introduces race conditions between processes, and risks name collisions.

### 2.2. Creating in an Application-Controlled Directory

When you need a temporary file in the same working area or on the same filesystem as the target data:

```java
Path workDir = Path.of("work-area");
Files.createDirectories(workDir);

Path temp = Files.createTempFile(
        workDir, "render-", ".partial");
```

This is an **illustrative snippet** with imports for `java.nio.file.Files` and `Path`, not a standalone runnable program.

Points to distinguish:

- `Files.createDirectories(workDir)` creates the parent directory tree if needed, but **does not turn `workDir` itself into a temporary resource** and does not auto-clean the directory.
- `Files.createTempFile(workDir, ...)` **immediately creates** a new file inside `workDir`. Do not append `.resolve("render.tmp")` and overwrite a shared fixed name.
- Creating an intermediate file on the same filesystem as the target file can be useful for workflows moving files via `Files.move`; however, **whether `ATOMIC_MOVE` is supported still depends on the provider/filesystem**, and errors must be handled.
- If the directory resides in an area used by other components, delete **only the exact path you own**—do not recklessly delete the entire `workDir`.

### 2.3. Prefix/Suffix Are Not a Security Policy

Choosing descriptive prefixes like `"upload-"` or `"invoice-"` makes logs easier to read, but you should not embed **passwords, customer IDs, tokens, emails, or sensitive information** into filenames. Names and paths may appear in logs, directory listings, error messages, or monitoring tools.

New files do not necessarily have identical access permissions across all operating systems; per the API, `Files.createTempFile` may apply stricter default permissions than some older file-creation approaches. However, **do not treat that as an absolute promise that every temporary file is readable only by the application by default**. When handling sensitive data, inspect actual permissions and configure the temporary location per the OS/provider.

## 3. Creating a Dedicated Temporary Directory for an Entire Task

### 3.1. Why Not Just Create Individual Files in the Global Temp Directory?

A task may produce multiple output files, auxiliary records, subdirectories, images, or extracted contents. If every file sits together in the OS temp directory, determining **which file belongs to which task** easily goes wrong.

A clearer solution is usually:

```java
Path workspace = Files.createTempDirectory("job-");

Path first = Files.createTempFile(
        workspace, "input-", ".dat");

Path nested = Files.createTempDirectory(
        workspace, "images-");

Path second = Files.createTempFile(
        nested, "preview-", ".png");
```

This is an **illustrative snippet**, which should be wrapped in a cleanup mechanism presented below.

Benefits:

- Each task gets its own **dedicated root** (named by `Files`).
- All child files reside under the task-owned root, making deletion scope easy to determine.
- No need to search and delete using wildcards in the shared OS temporary directory.
- Concurrent tasks have much lower risk of filename collisions.
- Data can be organized into a subtree, provided there is a **recursive** cleanup strategy.

**Do not confuse `Files.createTempDirectory(...)` with "creating a directory that vanishes automatically when the task finishes".** It creates **exactly one new directory** and does not manage its subsequent lifecycle.

### 3.2. The Parent Temp Directory Must Exist When Using `dir` Overloads

`Files.createTempFile(dir, prefix, suffix)` and `Files.createTempDirectory(dir, prefix)` require `dir` to be an existing usable directory according to the filesystem provider. They do not replace `Files.createDirectories(dir)` to automatically build missing parent directories.

Passing a non-existent `dir`, lacking permissions, or encountering concurrent modification can throw `IOException`. Do not use fixed path names in a shared directory and assume the task directory creation will always succeed.

## 4. Minimal Correct Pattern: `try`/`finally` and `deleteIfExists`

If there is only **a single temporary file** and simple work, a readable pattern is:

```java
Path temp = Files.createTempFile("notes-", ".txt");

try {
    Files.writeString(
            temp, "Temporary content", StandardCharsets.UTF_8);

    String text = Files.readString(
            temp, StandardCharsets.UTF_8);

    System.out.println(text);
} finally {
    Files.deleteIfExists(temp);
}
```

This is **illustrative code inside a method** with `throws IOException` or appropriate error handling; it requires imports for `Files`, `Path`, and `StandardCharsets`.

- If file creation **fails**, the program does not yet have a successfully created path to delete. If creation succeeds, `temp` already holds the exact path of the new file.
- Statements **inside `try`** can complete normally or throw an exception; `finally` still executes per Java semantics when control leaves the block normally.
- `deleteIfExists` makes cleanup code more tolerant if the file was already removed beforehand, but **does not turn permission errors, locked files, or I/O failures into false successes**. If deletion fails, it can throw `IOException`.
- Do not "clean up" by guessing the temporary filename again. Delete **only the exact `Path` returned by the creation API**.

**Limitation:** If work inside `try` throws error A and `Files.deleteIfExists` inside `finally` throws error B, B can **mask exception A**. For applications that need to preserve all errors for diagnostics, use an owned resource class closed via `AutoCloseable` or handle suppressed exceptions intentionally (Section 7).

### 4.1. `delete` or `deleteIfExists`?

| API | If path does not exist | If deletion succeeds | If deletion fails due to I/O/permissions |
| --- | --- | --- | --- |
| `Files.delete(path)` | Throws `NoSuchFileException` or equivalent error | Returns normally | Throws `IOException` |
| `Files.deleteIfExists(path)` | Returns `false` | Returns `true` | **Can still throw `IOException`** |

Use `delete` when **a missing file** is an invariant violation that must be detected; use `deleteIfExists` when the file already having disappeared is an acceptable case. **Do not ignore deletion results/errors** if clean removal is an important application requirement.

### 4.2. Do Not Confuse Deleting a Path with Closing a Stream

`Path` only represents a **path name** and **does not implement `AutoCloseable`**. Therefore:

```java
// Invalid: Path is not AutoCloseable
// try (Path temp = Files.createTempFile("a-", ".tmp")) { ... }
```

If you open an `InputStream`, `OutputStream`, or `BufferedReader` on the file, `try-with-resources` will **close the stream** on exit, but **does not automatically delete the file**:

```java
Path temp = Files.createTempFile("data-", ".txt");

try {
    try (var writer = Files.newBufferedWriter(
            temp, StandardCharsets.UTF_8)) {
        writer.write("hello");
    }
    // writer is closed, but the temp file still exists.
} finally {
    Files.deleteIfExists(temp);
}
```

This is a Java 17+ illustrative snippet with `var` and appropriate imports. Even if the stream's `close()` throws an error, `finally` still **attempts to delete** the file. If both closing the stream and deleting the file fail, manage exceptions as described in Section 7 to preserve the primary cause.

## 5. Temporary Directories with Content: Delete from Child Files to Parent Directories

### 5.1. Why `Files.deleteIfExists(workspace)` Is Usually Not Enough

`Files.delete` and `deleteIfExists` **do not recursively delete a directory that has contents**. When `workspace` still contains files or subdirectories, you may receive `DirectoryNotEmptyException` or an equivalent `IOException`.

Wrong in intent:

```java
Path workspace = Files.createTempDirectory("job-");
Files.writeString(workspace.resolve("result.txt"), "done");

// Files.deleteIfExists(workspace); // usually fails: directory not empty
```

This is an illustrative snippet. Even with `Files.deleteIfExists(workspace)` in `finally`, **calling it once on the root does not automatically delete the entire directory tree**.

To delete safely following parent/child relationships, you must delete **the files first**, then **their containing directories**. Java provides `Files.walkFileTree` for this purpose.

### 5.2. Using `Files.walkFileTree` with `SimpleFileVisitor`

```java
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
                Path dir, IOException error)
                throws IOException {
            if (error != null) {
                throw error;
            }

            Files.delete(dir);
            return FileVisitResult.CONTINUE;
        }
    });
}
```

This is an **illustrative method inside a class**, requiring imports for `java.nio.file.Files`, `Path`, `SimpleFileVisitor`, `FileVisitResult`, `java.nio.file.attribute.BasicFileAttributes`, and `java.io.IOException`. The standalone program in Section 10 uses this same logic.

Mechanism:

1. `walkFileTree` traverses the directory tree according to the API-defined traversal order.
2. `visitFile` is called when encountering a file; the callback deletes the file and returns `CONTINUE`.
3. `postVisitDirectory` runs after processing child entries; the callback deletes the directory **once it is empty**.
4. If an error occurs while traversing the directory, the `error` parameter can be non-`null`; it must be handled or rethrown—**do not treat the result as successful when full traversal is uncertain**.
5. If deleting an entry fails, `Files.delete` throws `IOException`; cleanup may stop and **leave a partial tree behind**.

**Do not manually write `Files.list(root)` and delete root first**, or just sort path strings by length assuming it is always right; tree structure and traversal errors must be handled properly.

### 5.3. Controlling Deletion Scope: Delete Only Your Own Workspace

`deleteTree(root)` is a **data-destructive** operation. Do not call it on:

- The OS shared temporary directory (for example, the entire default temp directory).
- `Path.of(".")` or the current working directory.
- A path assembled from unverified user data.
- A project directory containing content not created by the task.
- A directory that may be owned by another process.

**Safe model:** `Files.createTempDirectory("job-")` creates an isolated root; pass **that exact returned `Path`** to the lifecycle manager; delete only that root when the task ends. For concurrent tasks, each task gets its own root.

### 5.4. Symbolic Links and Files Outside the Root

The standard overload `Files.walkFileTree(root, visitor)` **does not enable `FOLLOW_LINKS`**, so it does not automatically follow symbolic links pointing to external directories as subtrees to traverse. When encountering a symbolic link in the tree, the visitor treats **the link as a file entry**, and calling `Files.delete(link)` deletes the link itself, not the target object.

This behavior is helpful for workspace cleanup, but **does not turn the operation into a sandbox impervious to all attacks**: files or symlinks can be modified by another process during traversal; permissions or providers can also affect behavior. For workspaces holding untrusted data or undergoing concurrent changes, appropriate security policies and OS/permission mechanisms are required. **Do not enable `FOLLOW_LINKS` indiscriminately during recursive deletion.**

## 6. Combining with `try-with-resources` to Close Resources and Clean Up Files

### 6.1. `try-with-resources` Manages `AutoCloseable`, Not `Path`

In Java:

```java
try (InputStream in = Files.newInputStream(path)) {
    // Read bytes...
}
```

This construct **closes `in`**, while **`path` still represents the file on the file system**. If the file is temporary and the method owns it, it must be **deleted separately** after the stream is closed.

Closing handles first and then deleting is the more portable strategy; on some operating systems, an open file cannot be deleted, or deleting an open file behaves in an implementation-dependent way.

### 6.2. Creating a Resource That Owns the Temporary Directory

To avoid forgetting cleanup on an exception or `return`, you can wrap the temporary directory in an `AutoCloseable` object:

```java
static final class TempWorkspace implements AutoCloseable {
    final Path root;

    TempWorkspace() throws IOException {
        root = Files.createTempDirectory("lesson-work-");
    }

    @Override
    public void close() throws IOException {
        deleteTree(root);
    }
}
```

This is an **illustrative component**, not a standalone program. It holds only **the root created by its constructor**. When placed in `try-with-resources`:

```java
try (TempWorkspace workspace = new TempWorkspace()) {
    Path file = Files.createTempFile(
            workspace.root, "stage-", ".txt");

    Files.writeString(
            file, "intermediate", StandardCharsets.UTF_8);

    // Process data...
}
```

Java invokes `workspace.close()` upon exiting the block, so cleanup is **attempted across success, exception, and return paths**. The snippets above must reside in a class containing `deleteTree(...)` and the corresponding imports; Section 10 provides a complete program.

**This is no magic bullet:** If `close()` fails because a file is in use or permissions are missing, the program must still handle the exception and data may remain on disk. The class's responsibility is to **execute cleanup and report errors**, not to promise that I/O failures can never happen.

### 6.3. Why Does a Custom `AutoCloseable` Help Preserve Exceptions?

Suppose the work throws `IOException("operation-failed")`, and then cleanup inside `close()` also throws `IOException("cleanup-failed")`. Under `try-with-resources`:

- The error from the `try` body is the **primary** exception.
- The `close()` error is added to `getSuppressed()` on the primary exception.
- The caller can inspect **both** for diagnostics.

Conversely, simply putting `Files.delete(...)` in `finally` without extra handling can let the deletion error mask the original exception. Therefore, **closing resources with `try-with-resources` is a sound choice when you want to leverage Java's suppressed-exception mechanism**.

### 6.4. What If You Don't Want to Create a Custom Wrapper?

For a very simple single file, `try/finally` remains a good solution. You are not required to create an entire class for every file.

Choose according to requirements:

- **One file and short operation:** `try/finally` with `Files.deleteIfExists`.
- **Multiple files and subdirectories:** an explicitly owned temporary workspace paired with recursive cleanup.
- **Streams:** `try-with-resources` for the stream; clean up the file after the stream closes.
- **Need to protect the primary exception:** a custom `AutoCloseable` for cleanup or careful suppressed-exception handling.
- **File still needed after the method returns:** do not delete at the end of the method; transfer ownership and cleanup timing explicitly to the caller.

## 7. Cleanup Errors: Do Not Swallow Them, Do Not Accidentally Mask Business Errors

### 7.1. When `finally` Also Fails

```java
try {
    doWork();
} finally {
    Files.deleteIfExists(temp);
}
```

This is an **illustrative snippet**, with `doWork()` and `temp` already declared. If `doWork()` throws error A but deleting `temp` throws error B, Java may propagate B outward and the caller no longer receives A directly as desired.

An improvement is placing the cleanup operation in `AutoCloseable` and using `try-with-resources` so Java manages **primary/suppressed** automatically. For code that cannot use that approach, handle the deletion error and attach it explicitly to the primary exception if required by the system. Never catch and completely ignore the exception just because "it's only a temp file": leaked files can exhaust disk space or leave sensitive data behind.

### 7.2. A Cleanup Error Does Not Always Mean Discarding the Primary Result

Depending on business requirements, a cleanup error can be:

- **Propagated** to the caller when clean removal is mandatory.
- **Attached as suppressed** to the primary exception if the work itself also failed.
- **Logged and scheduled for retry per operational policy**, when the system decides cleanup failure must not fail the primary job result.

The policy must be explicitly defined: a report-export job that succeeds yet fails to delete a sensitive intermediate file can be a **critical error**, and should not routinely be logged only at debug level.

### 7.3. Test the Failure Path, Not Only the Success Path

At minimum, include a test that:

1. Creates the temporary file successfully.
2. Writes intermediate content.
3. Throws a simulated `IOException` from the task body.
4. Verifies the task-owned root has been cleaned up after the exception propagates.
5. Verifies the original exception is preserved intact.
6. If `close()`/cleanup also fails, checks `getSuppressed()`.

Do not test by leaving a **real** temp file locked long-term or breaking permissions on user directories. For exception logic, a fake `AutoCloseable` whose `close()` throws an error verifies behavior cleanly and safely.

## 8. `DELETE_ON_CLOSE`: Convenient, Not an Absolute Guarantee

`StandardOpenOption.DELETE_ON_CLOSE` (Java 7+) asks the provider to **attempt to delete** the file when the handle opened with that option is closed. Example:

```java
Path temp = Files.createTempFile("stream-", ".bin");

try (OutputStream out = Files.newOutputStream(
        temp,
        StandardOpenOption.WRITE,
        StandardOpenOption.DELETE_ON_CLOSE)) {
    out.write(new byte[]{1, 2, 3});
}
```

This is an **illustrative snippet** with imports for `java.nio.file.Files`, `Path`, `StandardOpenOption`, and `java.io.OutputStream`. The file was already created beforehand, so `CREATE_NEW` is not used for this write open; if you need to overwrite all data, choose `TRUNCATE_EXISTING` explicitly.

Java API documentation explicitly notes:

- This is **best effort**, with many implementation details depending on the provider.
- Its primary intent is work files for **a single JVM**; it should not be used when the file is opened concurrently by multiple entities.
- If `close()` is not called, the provider may attempt deletion upon JVM termination, **with no guarantee** of success.
- Concurrent file replacement, symlinks, or security conditions can introduce risks; do not rely on it as an absolute data-protection mechanism.
- The option may not be supported by some file systems/providers. Consult the docs and handle `IOException`/`UnsupportedOperationException` appropriately.

**When is it reasonable?** A very short-lived file, accessed solely through the **exclusively held handle**, with no need to reopen by path after the handle closes, on a supporting provider.

**When should it be avoided?** A pipeline that must close the stream and **then reopen the file in a later step**, or when the file must be passed to another library. In those cases, explicit deletion after all consumers finish is easier to control.

## 9. `File.deleteOnExit()` Is Not a Primary Cleanup Policy

Java still supports:

```java
Path temp = Files.createTempFile("process-", ".txt");
temp.toFile().deleteOnExit();
```

However, this is **not the right default choice in long-running applications**:

- `deleteOnExit()` requests the JVM to attempt file deletion **when the JVM terminates normally**, not when the method/task finishes.
- If the process is killed, power fails, or the runtime terminates abnormally, you cannot rely on cleanup occurring.
- Registration has no **unregister** mechanism in that API. In a process creating many temp files, the list of registered paths can grow memory usage over the JVM's lifetime.
- For directories containing content, this call does not recursively delete like `walkFileTree`. Registering child files and parent directories must consider proper ordering, while still retaining the limitations above.
- Registration does not resolve open files, access permissions, or I/O errors.

**Preferred option:** clean up in `finally` or `close()` when **the task finishes**. Consider `deleteOnExit()` only as a supplemental mechanism when its limitations are well understood, never as a replacement for scoped cleanup.

Similarly, JVM shutdown hooks only run under specific conditions, and do not guarantee deletion on every crash or when a host container is forcefully stopped. A system requiring high-reliability cleanup may need a **dedicated operational mechanism** to scan and remove expired temp files in an application-managed directory.

## 10. Complete Java 17+ Program: Success, Failure, and Recursive Cleanup

The following program operates strictly within **temporary files/directories freshly created by itself**, without touching project directories or user files. All random paths are used internally only, so stdout **does not depend on OS-generated filenames**.

Four test cases:

1. A single temp file: write/read UTF-8 content, then delete in `finally`.
2. A temp directory with files and subdirectories: delete **bottom-up from children to parent** using `walkFileTree`.
3. Task body throws `IOException`: `AutoCloseable` still cleans up the root; the primary exception retains the exact object.
4. A fake resource whose `close()` also fails: demonstrates `getSuppressed()` retains the cleanup error while the body's exception remains primary.

Create file **`TempCleanupDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

public final class TempCleanupDemo {

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static final class TempWorkspace implements AutoCloseable {
        final Path root;

        TempWorkspace() throws IOException {
            root = Files.createTempDirectory("lesson-work-");
        }

        @Override
        public void close() throws IOException {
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
                        Path dir, IOException error)
                        throws IOException {
                    if (error != null) {
                        throw error;
                    }
                    Files.delete(dir);
                    return FileVisitResult.CONTINUE;
                }
            });
        }
    }

    static void singleFile() throws IOException {
        Path temp = Files.createTempFile("lesson-note-", ".txt");
        check(Files.isRegularFile(temp), "temp file not created");

        try {
            Files.writeString(
                    temp, "Xin chao", StandardCharsets.UTF_8);

            check(Files.readString(
                    temp, StandardCharsets.UTF_8).equals("Xin chao"),
                    "content mismatch");

            System.out.println("single.content=true");
        } finally {
            Files.deleteIfExists(temp);
        }

        System.out.println(
                "single.cleaned=" + !Files.exists(temp));
    }

    static void nestedSuccess() throws IOException {
        Path savedRoot;

        try (TempWorkspace workspace = new TempWorkspace()) {
            savedRoot = workspace.root;

            Path nested = Files.createTempDirectory(
                    workspace.root, "nested-");

            Path one = Files.createTempFile(
                    workspace.root, "item-", ".tmp");

            Path two = Files.createTempFile(
                    nested, "child-", ".txt");

            Files.writeString(one, "A", StandardCharsets.UTF_8);
            Files.writeString(two, "B", StandardCharsets.UTF_8);

            check(Files.isRegularFile(one)
                    && Files.isRegularFile(two),
                    "expected both files");

            System.out.println("nested.files=true");
        }

        System.out.println(
                "nested.cleaned=" + !Files.exists(savedRoot));
    }

    static void failure() throws IOException {
        Path savedRoot = null;
        IOException original = new IOException("job-failed");

        try (TempWorkspace workspace = new TempWorkspace()) {
            savedRoot = workspace.root;

            Path file = Files.createTempFile(
                    workspace.root, "intermediate-", ".dat");

            Files.writeString(
                    file, "partial", StandardCharsets.UTF_8);

            throw original;
        } catch (IOException caught) {
            check(caught == original,
                    "must preserve original");

            System.out.println(
                    "failure.primary=" + caught.getMessage());
            System.out.println(
                    "failure.suppressed="
                            + caught.getSuppressed().length);
        }

        System.out.println(
                "failure.cleaned=" + !Files.exists(savedRoot));
    }

    static void suppressed() throws IOException {
        IOException original =
                new IOException("operation-failed");

        try (AutoCloseable resource = () -> {
            throw new IOException("cleanup-failed");
        }) {
            throw original;
        } catch (Exception caught) {
            check(caught == original,
                    "must preserve primary exception");
            check(caught.getSuppressed().length == 1,
                    "expect suppressed cleanup");

            System.out.println(
                    "suppressed.primary=" + caught.getMessage());
            System.out.println(
                    "suppressed.cleanup="
                            + caught.getSuppressed()[0].getMessage());
        }
    }

    public static void main(String[] args) throws Exception {
        singleFile();
        nestedSuccess();
        failure();
        suppressed();
        System.out.println("checks=PASS");
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 TempCleanupDemo.java
java TempCleanupDemo
```

**Exact stdout when the file system permits creating/deleting temp files:**

```text
single.content=true
single.cleaned=true
nested.files=true
nested.cleaned=true
failure.primary=job-failed
failure.suppressed=0
failure.cleaned=true
suppressed.primary=operation-failed
suppressed.cleanup=cleanup-failed
checks=PASS
```

### 10.1. How to Read the Results

- `single.content=true`: the newly created file can be written/read like a normal file.
- `single.cleaned=true`: after `finally`, the created path no longer exists.
- `nested.files=true`: files located at both root and a subdirectory were created successfully.
- `nested.cleaned=true`: `walkFileTree` deletes files first, then subdirectories and root.
- `failure.primary=job-failed`: the simulated work error remains the primary exception.
- `failure.suppressed=0`: in this run workspace cleanup succeeded, so there is no suppressed error.
- `failure.cleaned=true`: failing in the task body does not skip cleanup.
- `suppressed.primary=operation-failed` and `suppressed.cleanup=cleanup-failed`: the test with a fake `AutoCloseable` confirms the cleanup error **is retained** rather than replacing the primary error.
- `checks=PASS`: key assertions ran; if any assertion failed it would throw `AssertionError`.

**Design note:** `TempWorkspace.close()` uses `walkFileTree` to delete **all contents** inside the root it owns. Do not reuse this class with a root supplied by a user or another process without redesigning the safety policy. The class only generates a new root inside its constructor.

### 10.2. Scope of the Example

The example is designed **not to print random paths** and needs no test framework outside the JDK. It cannot prove that any arbitrary file system will always allow file deletion, cannot simulate every permission/file-lock error, and does not solve the JVM being killed mid-execution. Those require integration tests and appropriate operational policies.

When replacing the deletion logic with an implementation that can throw real errors, always inspect exceptions from `close()` and `getSuppressed()` when diagnosing issues. Do not treat success on one machine as proof for every provider.

## 11. Security, Sensitive Data, and Portability

### 11.1. Auto-Generated Filenames Are Not Passwords

`Files.createTempFile` avoids name collisions and creates new files properly via the API, but **a random name does not replace permissions and data protection**. Avoid placing sensitive content in prefixes, suffixes, displayed paths, or log messages.

If holding tokens, personal information, keys, or copies of internal data:

- Choose a temporary directory within an application-managed area with an appropriate access-control policy.
- Do not write that data to logs or exception messages unnecessarily.
- Keep the file only for as long as truly needed.
- Clean up the file even when the task terminates abnormally.
- Consider encryption/storage per security requirements and protect keys separately if the format demands it.
- Do not rely on normal deletion as a guarantee of unrecoverable physical erasure across all disk types/SSDs/snapshots.

### 11.2. File Attributes: Use When Supported by the Provider

Some Unix/POSIX systems allow setting permissions at creation time:

```java
// Illustrative only; applies to file systems supporting POSIX attributes.
var attrs = PosixFilePermissions.asFileAttribute(
        Set.of(PosixFilePermission.OWNER_READ,
               PosixFilePermission.OWNER_WRITE));

Path temp = Files.createTempFile(
        "private-", ".dat", attrs);
```

This is a **non-standalone illustrative snippet**, requiring imports for `java.nio.file.attribute.PosixFilePermissions`, `PosixFilePermission`, `java.util.Set`, `Files`, and `Path`. On Windows or providers that do not support POSIX, `UnsupportedOperationException` may occur. Do not assume POSIX permissions carry universal meaning across all OSes.

Specify desired permissions and test your implementation on the environments the product supports; do not create the file first and change permissions in a later step if security requirements demand setting attributes **at creation time**.

### 11.3. Safe Deletion and Symbolic Links

`walkFileTree` does not follow symbolic links by default, yet environments where multiple processes write concurrently still carry a **race condition** risk: a file can be modified or renamed between traversal and deletion.

For untrusted workloads, do not use a `Path.normalize()` or `startsWith(root)` call as a complete guarantee against symlinks and concurrent modification. Consider filesystem permissions, dedicated unshared directories, least privilege, race-mitigating APIs such as `SecureDirectoryStream` when supported by the provider, or isolating the task inside a sufficiently strong sandbox.

Never delete via shell commands constructed from user-input strings as a "simpler" workaround: spaces, metacharacters, wrong paths, and shell permissions can turn a cleanup operation into a dangerous exploit.

### 11.4. Disk Space, Quotas, and Dead Processes

Temporary files can fill up a disk or temp partition; creating too many small directories also increases I/O overhead. For long-running services:

- Bound the count, size, and age of temporary files according to business limits.
- Close handles promptly; do not keep files open beyond the needed scope.
- If the application may crash, consider an **operational cleanup job** for application-managed roots that verifies age/ownership and does not delete data of still-running jobs.
- Add metrics/alerts when deletions fail or temp storage grows abnormally.
- Avoid assuming the OS will clean temp storage "within a few minutes"; each environment has different policies.

## 12. Testing Temporary Files: Avoiding Fixed Paths and Polluted Tests

### 12.1. Unit Tests Should Not Leave Junk Files Behind

In a test verifying file-writing code:

```java
Path temp = Files.createTempFile("test-", ".txt");

try {
    Files.writeString(
            temp, "hello", StandardCharsets.UTF_8);

    if (!Files.readString(temp, StandardCharsets.UTF_8)
            .equals("hello")) {
        throw new AssertionError("wrong content");
    }
} finally {
    Files.deleteIfExists(temp);
}
```

This is an **illustrative snippet inside a test method**. Only use fixed names like `"test-output.txt"` in the working directory when strictly required and isolation is guaranteed; otherwise, two parallel test runs can overwrite each other.

### 12.2. In JUnit Jupiter, `@TempDir` Reduces Boilerplate

If the project uses **JUnit Jupiter** and already has the corresponding test dependencies/engine, `@TempDir` provides a framework-managed temporary directory:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.*;

class ExportTest {
    @TempDir
    Path tempDir;

    @Test
    void writesFile() throws Exception {
        Path file = tempDir.resolve("export.txt");

        Files.writeString(
                file, "ok", StandardCharsets.UTF_8);

        assertEquals("ok", Files.readString(
                file, StandardCharsets.UTF_8));
    }
}
```

This is a **JUnit Jupiter example** and cannot be run with plain `javac` without JUnit. Cleanup is performed by the framework's extension according to `@TempDir`'s policy, not automatically applied by Java SE to every `Path`.

You may need to configure JUnit's cleanup mode if you want to retain files for debugging when a test fails. Do not mix the framework's responsibility with manually deleting its directory in a way that causes races. When you need to test the **application's** cleanup logic, test the resource-owning object directly rather than relying solely on the framework deleting the directory at the end of the test.

### 12.3. Branches That Should Be Tested

| Scenario | Expectation |
| --- | --- |
| File created successfully | New path, regular file, initially empty content |
| Write and read file | Data matches, streams closed |
| Task throws exception | Cleanup is still attempted; primary exception is not lost |
| Cleanup throws exception | Error is propagated/logged per policy, suppressed if appropriate |
| Workspace has subdirectories | Files deleted first, directories afterward |
| File deleted elsewhere before cleanup | `deleteIfExists` can return `false` |
| File locked/insufficient permissions | `IOException` occurs, cleanup is not claimed successful |
| Multiple concurrent tasks | Distinct temp names/roots, no accidental cross-deletion |
| Symlink inside workspace | Not followed outside by default; extra security checks applied |
| JVM crash or kill | Do not treat `finally`/`deleteOnExit()` as guaranteed to run |
| Sensitive files | Permissions and lifecycle enforced per contract |

## 13. Common Mistakes

| Mistake | Why Is It Wrong? | How to Fix |
| --- | --- | --- |
| Manually constructing `/tmp/data.tmp` and writing directly | Collisions, overwrites, not portable | `Files.createTempFile` |
| Using `Files.exists` then creating a file with a guessed name | Race window between check and create | Atomic file-creation APIs |
| Assuming `createTempFile` deletes itself when the method ends | It only creates the file, does not manage lifecycle | `finally`, custom `AutoCloseable`, or clear policy |
| Thinking `try (InputStream in = ...)` deletes the file | It only closes the stream | Delete `Path` after closing handles |
| Putting `Path` directly into `try-with-resources` | `Path` is not `AutoCloseable` | Manage the stream or a path-owning wrapper |
| Calling `deleteIfExists(root)` once on a directory with files | Non-empty directories are not deleted recursively | `Files.walkFileTree` deleting children before parents |
| Ignoring all `IOException` on delete | Junk files keep consuming space or hold sensitive data | Preserve/log errors per policy |
| Cleaning up via `finally` without considering a second error | Can mask the original business error | Use `try-with-resources`/suppressed |
| Using `deleteOnExit` to clean up after every HTTP request | Only runs on normal JVM exit | Scope cleanup to the request/job |
| Forgetting to close streams before deleting | Provider/OS may refuse deleting an open file | Close handles via `try-with-resources` |
| Deleting the entire OS temp directory | Can delete data belonging to other processes | Delete only the new root owned by the job |
| Enabling `FOLLOW_LINKS` during tree deletion without understanding it | Risk of traversing outside the root | Do not follow links by default; assess security |
| Relying on random filenames as the sole security measure | Does not replace permissions and data policies | Set permissions, restrict access, limit file lifetime |
| Assuming `DELETE_ON_CLOSE` always deletes reliably | API promises best effort only | Evaluate provider/OS and handle errors |
| Not testing the failure path | Leaks may happen when exceptions occur | Test failure/cleanup/suppressed paths |

## 14. Self-Check Questions

**Question 1.** Does `Files.createTempFile("job-", ".txt")` create a real file immediately?  
**Answer:** Yes. If the call returns normally, a new file has been created on the filesystem and a corresponding `Path` is returned.

**Question 2.** When the method finishes, is the new file automatically deleted?  
**Answer:** No. `createTempFile` does not schedule deletion automatically; cleanup must be designed according to ownership.

**Question 3.** Is `try (OutputStream out = Files.newOutputStream(temp))` enough to delete the temp file?  
**Answer:** No. That construct closes `out`, and does not delete the file referenced by `temp`.

**Question 4.** Does `Files.deleteIfExists(path)` guarantee "never throwing an error" because of "IfExists" in its name?  
**Answer:** No. It returns `false` if the path does not exist, but permission, lock, or I/O errors can still cause `IOException`.

**Question 5.** Why must child files be deleted before deleting the temp directory?  
**Answer:** Because `Files.delete(dir)` does not recursively delete a directory with contents; all contents typically must be deleted before the root.

**Question 6.** Why should you not delete the entire OS temporary directory?  
**Answer:** It is commonly shared by many programs. Delete only the files/root created and owned by the job itself.

**Question 7.** If both the `try` body and `close()` throw exceptions, how are both preserved?  
**Answer:** `try-with-resources` keeps the body's exception as primary and attaches the `close()` error via `getSuppressed()`.

**Question 8.** Is `File.deleteOnExit()` suitable as the main cleanup mechanism for an HTTP request in a server running for days?  
**Answer:** No. It only cleans up upon JVM termination under supported conditions, not immediately at the end of a request; it also has memory growth limits when registering very many paths.

**Question 9.** Does `DELETE_ON_CLOSE` guarantee deletion on every provider?  
**Answer:** No. The documentation describes it as best effort with many implementation-dependent details.

**Question 10.** Is a file with sensitive content safe simply because its name has a random string?  
**Answer:** No. Proper permissions, retention time, directory location, handle management, and cleanup error handling are needed.

**Question 11.** Does `Files.createTempDirectory` automatically track child files created inside it for cleanup?  
**Answer:** No. You need a workspace lifecycle with clear ownership, such as an `AutoCloseable` calling `walkFileTree`.

**Question 12.** Why is a test with a fake exception useful?  
**Answer:** It forces the code through the failure branch to catch leftover files and verify primary/suppressed exceptions, instead of testing only the happy path.

## 15. Application Implementation Checklist

- [ ] Temporary files are created with `Files.createTempFile` or temporary directories with `Files.createTempDirectory`.
- [ ] No hardcoded names that could collide across jobs.
- [ ] A defined **owner** is responsible for cleaning up the file/root.
- [ ] The temp directory is created by the job itself, not a shared directory that must retain data.
- [ ] Used `try-with-resources` to close streams/channels/readers/writers promptly.
- [ ] Handled `finally` or `AutoCloseable.close()` to delete temporary files.
- [ ] For directory trees, deleted from child files up to parent directories.
- [ ] Do not follow symbolic links arbitrarily during cleanup.
- [ ] Deletion failures are reported/logged; never silently ignored.
- [ ] If both work and cleanup fail, the primary exception is preserved.
- [ ] Do not rely on `deleteOnExit()` as the primary cleanup mechanism.
- [ ] If using `DELETE_ON_CLOSE`, checked provider limits and whether the file is needed after closing.
- [ ] Considered permissions, sensitive data, quotas, and leftover data on JVM crash.
- [ ] Tested success path, business failure, cleanup failure, and nested trees.
- [ ] If using JUnit Jupiter, distinguished the framework's `@TempDir` from application cleanup.
- [ ] Never delete files or directories outside the scope owned by the application.

## 16. Conclusion and Authoritative Official Documentation

**Creating temporary files with `Files` only solves generating names and new files more safely than guessing names manually. Managing cleanup is a separate responsibility that must be designed proactively.**

For **a single file**, `try/finally` plus `Files.deleteIfExists` is usually clear enough. For **a workspace containing multiple files/directories**, use a dedicated root and `Files.walkFileTree` deleting bottom-up from children to parents. To preserve the primary exception if cleanup also fails, wrap the workspace as an `AutoCloseable` and use `try-with-resources`. Do not confuse **closing a stream** with **deleting a file**, never delete shared directories, and do not rely on `deleteOnExit` or `DELETE_ON_CLOSE` as absolute guarantees.

Standard documentation:

- [Java SE 17 API — `java.nio.file.Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `createTempFile`, `createTempDirectory`, `delete`, `deleteIfExists`, `walkFileTree`.
- [Java SE 17 API — `SimpleFileVisitor`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): `visitFile`, `postVisitDirectory`, handling traversal errors.
- [Java SE 17 API — `StandardOpenOption.DELETE_ON_CLOSE`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardOpenOption.html): best-effort mechanism and usage limits.
- [Java SE 17 API — `java.io.File.deleteOnExit`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/File.html#deleteOnExit()): deletion request upon JVM exit and its limitations.
- [Java SE 17 API — `AutoCloseable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract, exception handling in `try-with-resources`.
- [Dev.java — Walking the File Tree](https://dev.java/learn/api/io/java-io/file-system/walking-tree/): visitor guide for processing child files and parent directories.
- [JUnit Jupiter User Guide — `@TempDir`](https://docs.junit.org/current/user-guide/#writing-tests-built-in-extensions-TempDirectory): temporary directory mechanism in tests when the project uses JUnit Jupiter.
