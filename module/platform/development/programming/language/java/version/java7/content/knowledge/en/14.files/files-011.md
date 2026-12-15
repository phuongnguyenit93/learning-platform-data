# Specific Exceptions and Path Details When `Files` Operations Fail in Java

## 1. Why Must File System Errors Be Distinguished?

A seemingly simple file operation can fail for many different reasons:

- The source file was deleted or a parent directory does not exist.
- The target path already holds a file, while the application only permits creating a new one.
- A directory still contains entries so it cannot be deleted normally.
- Permissions do not allow reading, writing, renaming, or deleting.
- The path string is invalid during parsing, before any I/O occurs.
- The file system, storage device, network, provider, or requested capability encounters an error.
- Two paths have an incompatible relationship for the operation (e.g., atomic move is unsupported).

If an application writes only:

```java
try {
    Files.readAllBytes(path);
} catch (IOException ex) {
    System.out.println("File error");
}
```

then users and operators do not know **which file, which operation, why it failed, and what action comes next**. The snippet above is illustrative code inside a method with `path` and `import java.nio.file.Files; import java.io.IOException;`; it is intentionally oversimplified and not an error-handling template to copy verbatim.

Since **Java 7**, Java NIO.2 has provided `java.nio.file.Files` along with **specific exceptions** in `java.nio.file`. They enable precise handling instead of string matching on `IOException.getMessage()`. These APIs **remain current on Java 17+ and modern Java**.

Lesson objectives:

1. Recognize common exceptions when reading, writing, creating, deleting, copying, or moving files.
2. Understand type relationships among `IOException`, `FileSystemException`, and specialized exceptions.
3. Extract `getFile()`, `getOtherFile()`, and `getReason()` with proper `null` checks.
4. Order `catch` blocks properly and distinguish I/O errors from `Path` parsing errors.
5. Write reproducible failure tests that do not depend on OS-specific error message strings.
6. Design user-facing messages and technical logs that are informative without leaking sensitive data.

## 2. Exception Hierarchy Related to `Files`

Specialized Java NIO.2 exceptions have roughly this type hierarchy:

```text
java.lang.Exception
└── java.io.IOException                       (checked)
    └── java.nio.file.FileSystemException      (checked)
        ├── NoSuchFileException
        ├── FileAlreadyExistsException
        ├── AccessDeniedException
        ├── DirectoryNotEmptyException
        ├── NotDirectoryException
        ├── FileSystemLoopException
        └── AtomicMoveNotSupportedException

java.lang.RuntimeException                     (unchecked)
├── java.nio.file.InvalidPathException
├── java.io.UncheckedIOException
└── other API/argument usage errors depending on operation
```

This is a **conceptual diagram**, not executable Java code. All named classes exist in modern Java APIs. Other related exceptions are not necessarily subclasses of `FileSystemException`, yet can still arise during I/O or file-tree traversal.

Key takeaways:

- `IOException` is a **checked exception**. When a `Files` method declares it can throw it, Java code must catch it or declare `throws IOException`.
- `FileSystemException` extends `IOException` and adds path-information fields.
- `NoSuchFileException`, `FileAlreadyExistsException`, `AccessDeniedException`, etc. extend `FileSystemException`.
- `InvalidPathException` is an **unchecked exception** thrown when a string cannot be parsed into a `Path` under provider rules. It is **not** a subclass of `IOException`.
- `UncheckedIOException` wraps an `IOException` in unchecked form, notably relevant when lazy/stream APIs perform I/O during traversal.
- The actual exception thrown depends on **operation type, options, provider, and file system state**. Not every provider is required to throw the exact same subclass for every error; always keep a general `IOException` handling path.

## 3. Error Identification Table by Operation

| Exception | Typical Scenario | Handling Approach to Consider |
| --- | --- | --- |
| `NoSuchFileException` | Reading a missing file; a required path component does not exist | Validate input name, check whether resource is mandatory, do not auto-create by default |
| `FileAlreadyExistsException` | `Files.createFile(path)` or `CREATE_NEW` encounters an existing entry | Rename, reject duplicate, or adjust overwrite policy per business rules |
| `DirectoryNotEmptyException` | Deleting a directory that still contains entries | Delete recursively only when **explicitly authorized**, or require clearing contents first |
| `AccessDeniedException` | Read/write/delete rejected by permissions or filesystem policy | Check permission configuration; do not elevate privileges or retry infinitely |
| `NotDirectoryException` | A component expected to be a directory is not | Check path structure and entry type |
| `FileSystemLoopException` | Traversing a tree encounters a link cycle while following symlinks | Review link-following policy, detect cycles, avoid infinite traversal |
| `AtomicMoveNotSupportedException` | Requested `ATOMIC_MOVE` when unsupported by system | Decide whether non-atomic fallback is acceptable or fail |
| `FileSystemException` (base class) | Provider error not mapped to a more specific subclass | Inspect path/reason info, preserve cause, handle I/O appropriately |
| `IOException` (other cases) | Read/write, device, stream, or other I/O failures | Do not guess error type from message; report and preserve cause |
| `InvalidPathException` | Path string contains illegal characters/syntax | Validate input, skip I/O, provide safe error message |

**Important:** "Typical" does not mean "every machine throws that exact subclass". Different providers may throw a general `FileSystemException` or another `IOException`. Error-handling code should target specific types **when applicable**, while keeping a fallback branch for uncategorized errors.

## 4. `FileSystemException`: Important Path Information

`FileSystemException` carries up to three pieces of structured information:

```java
String file = ex.getFile();
String otherFile = ex.getOtherFile();
String reason = ex.getReason();
```

This snippet assumes `ex` is a `FileSystemException`.

| Getter | Meaning | Nullable? |
| --- | --- | --- |
| `getFile()` | File path related to the exception, as a string | Yes |
| `getOtherFile()` | Second path, if the operation involved two paths such as copy/move | Yes |
| `getReason()` | Detailed reason supplied by provider or exception creator | Yes |
| `getMessage()` | Human-readable message string, potentially combining paths and reason | Do not rely on structure as stable for parsing |

Note: These getters return **`String`**, **not** `Path` objects. `getFile()` and `getOtherFile()` may be incomplete or absent; `getReason()` may be missing or contain OS-dependent explanations.

### 4.1. Extract Data via Getters, Do Not Parse `getMessage()`

Example constructing an exception to illustrate structure **without causing a real I/O failure**:

```java
import java.nio.file.FileSystemException;

FileSystemException ex =
        new FileSystemException("source.bin", "target.bin", "demo");

System.out.println(ex.getFile());      // source.bin
System.out.println(ex.getOtherFile()); // target.bin
System.out.println(ex.getReason());    // demo
```

This is illustrative code inside a method. A **manually constructed** exception only teaches the getters; it **does not prove** a real `Files.copy` call populates all fields on every provider.

During a failed operation, `getMessage()` can include full paths, OS-localized messages, or internal codes. **Never branch business logic on English message text** such as `message.contains("Permission denied")`: messages are not structured APIs and vary across platforms.

### 4.2. Example Extracting Info with `null` Checks

```java
import java.nio.file.FileSystemException;

static void inspect(FileSystemException ex) {
    String source = ex.getFile() == null ? "(unknown)" : ex.getFile();
    String destination = ex.getOtherFile() == null
            ? "(not supplied)" : ex.getOtherFile();
    String detail = ex.getReason() == null
            ? "(no provider reason)" : ex.getReason();

    System.err.println("type=" + ex.getClass().getSimpleName());
    System.err.println("source=" + source);
    System.err.println("other=" + destination);
    System.err.println("reason=" + detail);
}
```

This is an **illustrative method for internal technical logs**, meant to reside in a class. Do not copy raw paths and reasons verbatim into public responses: paths can expose usernames, network shares, private directories, or server layout.

It is better to provide an **operation ID, task name, and stable error code** to end users, keeping technical details access-controlled and redacted per policy. For a failed upload, you can display "Cannot save file because the target file already exists" instead of exposing full server paths.

### 4.3. When Only One Path Is Involved

Errors like `NoSuchFileException` when reading a file or `FileAlreadyExistsException` on duplicate creation usually populate `getFile()` yet **do not necessarily** populate `getOtherFile()`. Therefore, never call `getOtherFile().isEmpty()` without checking for `null` first.

### 4.4. When an Operation Involves Two Paths

Operations such as:

```java
Files.copy(source, destination);
Files.move(source, destination);
```

involve both source and destination. When `FileSystemException` occurs, the provider may populate one or both paths. **Never assume `getFile()` is always source and `getOtherFile()` is always destination** across every error type/provider. Applications should record their own known `operation`, `source`, and `destination` context (redacted per logging access rules), treating exception getters as supplemental data.

## 5. `NoSuchFileException`: Path Does Not Lead to the Required Resource

A common case is reading a required file that does not exist:

```java
Path path = Path.of("missing.txt");
Files.readAllBytes(path);
```

This is a **snippet intentionally capable of throwing an I/O error** if the file is absent, inside a method declaring `throws IOException`. The default provider typically throws `NoSuchFileException`; `getFile()` can help identify the path involved.

### When to Fail vs. When to Skip?

- If the file is a **required input**, missing is an operation failure: report clearly and terminate/recover in a controlled way.
- If intended behavior is **delete if present**, `Files.deleteIfExists(path)` expresses that intent cleanly, returning `false` when the target does not exist.
- If a file may legitimately be generated when absent, use the proper creation API—**do not auto-create arbitrary paths merely from catching `NoSuchFileException`**.
- Never call `Files.exists(path)` and assume the next read is guaranteed to succeed: the file may be deleted/renamed between calls.

Example:

```java
boolean deleted = Files.deleteIfExists(path);
```

If the file does not exist, `deleted` is `false`. If it exists yet deletion fails due to permissions, non-empty directory, or other error, the method can still throw an exception; "IfExists" **does not mean swallowing all errors**.

### `NoSuchFileException` Is Not Always "Wrong Final Filename"

An intermediate path component might be missing. For example, `data/2026/report.bin` fails because directory `data/2026` does not exist yet, not necessarily because `report.bin` is wrong. Inspect the known path, requested operation, and provider information.

**Do not parse `getMessage()` to guess which exact component is missing** when the API provides no structured data for it.

## 6. `FileAlreadyExistsException`: Name Conflict When Creating New Entries

When wanting to create a file only if absent:

```java
Path target = Path.of("result.bin");
Files.createFile(target);
```

If `target` already exists, the default provider typically throws `FileAlreadyExistsException`. Similarly, with an output stream:

```java
Files.newOutputStream(target,
        java.nio.file.StandardOpenOption.CREATE_NEW,
        java.nio.file.StandardOpenOption.WRITE);
```

These are illustrative statements in a context with `IOException` handling; when actually opening an output stream, close it with `try-with-resources`.

### Why Is `CREATE_NEW` Better Than Checking First?

Common pattern that suffers from a race:

```java
if (!Files.exists(target)) {
    Files.createFile(target);
}
```

Another process can create the file after `exists` and before `createFile`. This is a *time-of-check to time-of-use* (TOCTOU) issue. Creating with "fail if already exists" semantics embeds the requirement into **the creation operation itself**, fitting a no-overwrite policy far better.

**Never handle `FileAlreadyExistsException` by immediately deleting the existing file.** That file may belong to another user, hold important data, or represent a concurrent session. Handling should follow the business contract: report conflict, pick a new name, perform conditional updates, or use a safe file-replacement workflow.

### `Files.createDirectories` Differs from `Files.createDirectory`

- `Files.createDirectory(path)` attempts to create **one directory**; if target already exists, an error typically occurs.
- `Files.createDirectories(path)` creates missing parent directories and **does not error solely because the target path is already an existing directory**.
- If a component expected to be a directory is actually a regular file, `createDirectories` can still fail, typically with `FileAlreadyExistsException` or an appropriate file-system exception.

Not every "ignore if already exists" directory creation is safe if the path can be controlled by an adversarial user: permissions, symbolic links, and root boundaries must be examined.

## 7. `DirectoryNotEmptyException`: Deleting a Directory with Contents

`Files.delete(path)` does not automatically delete an entire directory tree:

```java
Files.delete(directory);
```

If `directory` contains files or subdirectories, the default provider typically throws `DirectoryNotEmptyException`. This helps avoid accidentally wiping deep trees of data.

**Distinguish two intents:**

1. **Delete strictly an empty directory:** `Files.delete(directory)` or `Files.deleteIfExists(directory)` is the right choice; "not empty" is an error to handle.
2. **Recursively delete the entire tree:** requires a dedicated workflow with `Files.walkFileTree`, authorization, and safety checks. Never catch `DirectoryNotEmptyException` and blindly delete everything underneath unless the user and business rules **explicitly authorized that destructive behavior**.

`Files.deleteIfExists(directory)` avoids errors only for **non-existent paths** per contract; **it does not delete recursively** and can still throw `DirectoryNotEmptyException`.

A test scenario:

```java
Path dir = Files.createTempDirectory("not-empty-");
Path child = Files.createFile(dir.resolve("child.txt"));

try {
    Files.delete(dir); // Intentionally fails: directory still contains child.
} finally {
    Files.deleteIfExists(child);
    Files.deleteIfExists(dir);
}
```

This is an illustrative snippet inside a method declaring `throws IOException`. It does not specifically catch `DirectoryNotEmptyException` here, so the exception propagates out after `finally` attempts to clean up the file/directory. The complete program in Section 14 shows catching and printing the exact exception class name.

## 8. `AccessDeniedException`: Access Rejected

When filesystem permissions or environment policies forbid an operation, the provider may throw `AccessDeniedException`:

```java
try {
    Files.readAllBytes(source);
} catch (java.nio.file.AccessDeniedException ex) {
    System.err.println("Cannot access required input");
    throw ex;
}
```

This is an illustrative snippet inside a method declaring `throws IOException`, with `Path source`. This exception can occur during read, create, write, delete, or other file operations, though **not every permission error on every OS is reported with this exact subclass**.

### Do Not Guess the Root Cause Solely from the Exception Class

The actual cause can involve ACLs, OS user account privileges, protected directories, locks held by another program, or provider behavior. Sometimes a provider throws a general `FileSystemException` with a `reason` instead of `AccessDeniedException`.

Do not assume:

- The file definitely exists merely because access was denied.
- The application user definitely lacks business-level permissions.
- Re-running with administrator privileges is the proper fix.
- Raw server paths can be included in user-facing error messages.

A helpful approach is recording operation, exception type, environment/permission configuration, and then returning user guidance or a stable error code. Avoid trying to force `AccessDeniedException` by mutating directory permissions in cross-OS unit tests: such tests are brittle across CI runners and privileged accounts.

## 9. Other Specialized Exceptions Worth Knowing

### 9.1. `NotDirectoryException`

When an operation requires a path or component to be a **directory**, yet the actual object is not a directory, the provider may throw `NotDirectoryException`.

For example, the application attempts to access `data/file.txt/child.bin` while `data/file.txt` is a regular file, not a directory. This is distinct from a plain missing input file. Not every provider is required to distinguish it with the exact same subclass; keep a fallback `IOException` branch.

### 9.2. `FileSystemLoopException`

When traversing a directory tree and **following symbolic links**, a link cycle may be encountered. APIs such as `Files.walkFileTree` with `FileVisitOption.FOLLOW_LINKS` can report `FileSystemLoopException` for the failed traversal step.

Never write manual loops following symbolic links without cycle detection and depth limits. In environments with untrusted paths, decide in advance whether links are followed at all.

### 9.3. `AtomicMoveNotSupportedException`

When requesting an **atomic** move via:

```java
Files.move(source, destination,
        java.nio.file.StandardCopyOption.ATOMIC_MOVE);
```

if the provider cannot perform an atomic move per contract, it can throw `AtomicMoveNotSupportedException`.

This **differs** from target name collisions, missing source, or denied permissions. If the application requires atomicity to prevent partial states, never silently fall back to a non-atomic move just to keep running. Define the fallback policy explicitly, verify deployment environments, and handle failures.

### 9.4. General `FileSystemException`

Some errors are not represented by a specialized subclass, or the provider cannot supply a specific reason. A general `FileSystemException` can still carry `file`, `otherFile`, and `reason`. A `catch (FileSystemException ex)` branch after specific subclasses can log additional details, while **still avoiding parsing `getReason()` text for hard business logic**.

## 10. `InvalidPathException`: Name Parsing Error, Not a File-Read Error

`InvalidPathException` does not extend `IOException`. It occurs when a string cannot be converted to a path under `FileSystem` rules:

```java
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

try {
    Path.of(String.valueOf((char) 0));
} catch (InvalidPathException ex) {
    System.out.println("Invalid path input");
}
```

This illustrative snippet runs on typical default file systems where the NUL character is illegal in path names. Other providers may have different parsing rules. `Path.of` was added in **Java 11**; creating a `Path` via `Paths.get` from Java 7 can likewise throw `InvalidPathException`.

`InvalidPathException` exposes `getInput()`, `getReason()`, and `getIndex()`, unlike `FileSystemException.getFile/getOtherFile`. `getIndex()` can be `-1` if no specific error index is available.

**Do not catch only `IOException` and think all path errors are covered.** If the application accepts path strings from external APIs, place proper validation/`InvalidPathException` handling at the input boundary. In public error responses, do not echo raw `getInput()`, as it may contain sensitive data or control characters that corrupt logs.

### Some Non-`IOException` Errors

Depending on APIs/arguments, `IllegalArgumentException`, `UnsupportedOperationException`, or other unchecked errors may also occur. For example, an option unsupported by a provider can raise a different error from a missing file. **Never write an overarching `catch (Exception)` and translate everything into "file not found".**

## 11. Ordering `catch` Blocks Properly and Preserving `cause`

Because `NoSuchFileException`, `FileAlreadyExistsException`, and `AccessDeniedException` are subclasses of `FileSystemException`, which in turn extends `IOException`, `catch` blocks must go **from most specific to most general**.

Example of a required-read helper:

```java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.FileSystemException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static byte[] loadRequired(Path path) throws IOException {
    try {
        return Files.readAllBytes(path);
    } catch (NoSuchFileException ex) {
        System.err.println("Required file is missing");
        throw ex;
    } catch (AccessDeniedException ex) {
        System.err.println("Access to required file was denied");
        throw ex;
    } catch (FileSystemException ex) {
        System.err.println("Filesystem failure: "
                + ex.getClass().getSimpleName());
        throw ex;
    }
}
```

This is a **method to place inside a class**. Any `IOException` types outside those branches still propagate because the method declares `throws IOException`. The code avoids collapsing all causes into one generic error type.

### Why Must `catch(IOException)` Follow Subclasses?

The following is an **intentionally non-compiling example**:

```java
try {
    Files.readAllBytes(path);
} catch (IOException ex) {
    // Catches all IOExceptions first.
} catch (NoSuchFileException ex) {
    // Unreachable: subclass already covered by catch above.
}
```

For two classes in a parent–child relationship, the compiler rejects unreachable child catch clauses. In real code, place multiple specific subclass branches before a final `catch(IOException ex)`, or declare `throws IOException` to let callers handle it if the current layer cannot recover meaningfully.

### When to Use Multi-Catch?

When multiple errors share the same handling policy, you can write:

```java
try {
    Files.copy(source, destination);
} catch (NoSuchFileException | AccessDeniedException ex) {
    System.err.println("Copy cannot proceed: "
            + ex.getClass().getSimpleName());
    throw ex;
}
```

This snippet is inside a method declaring `throws IOException` with two `Path` variables and matching imports. Java allows multi-catch among types not in a direct subtype relationship with each other. You cannot place both `FileSystemException` and `NoSuchFileException` in **the same multi-catch**, because one is the superclass of the other.

### Never Drop the Original Exception

Wrong for diagnostics:

```java
catch (IOException ex) {
    throw new IllegalStateException("Cannot read file");
}
```

This drops the **`cause`**. When translating error layers, preserve the causal chain:

```java
catch (IOException ex) {
    throw new IllegalStateException("Cannot read required input", ex);
}
```

In both snippets above, the `catch` block is an illustration inside a valid `try` construct. At application boundaries, whether to throw checked or unchecked exceptions and what message to use must follow the API contract. If type conversion is unnecessary, **rethrowing the original exception** preserves specialized metadata better.

## 12. Path Information and Log Security

An exception may contain:

- Home directory names, OS usernames, or internal mount paths.
- Network/UNC paths, hostnames, or protected directories.
- User-supplied filenames containing control characters or private info.
- Provider reasons exposing deployment system details.

Therefore, two audiences need different information:

| Audience | What to Provide | What to Avoid |
| --- | --- | --- |
| End user | Description of failed action, high-level reason, lookup error code | Full server absolute paths, stack traces, internal system details |
| Access-controlled technical logs | Exception class, operation, correlation ID, redacted source/target, cause, timestamp | Logging unescaped user input or secrets in unrestricted locations |
| Monitoring systems | Structured error class and operation group, error rate, environment | Using unstable `getMessage()` strings as metric keys |
| Automated tests | Exception class, pre/post file state, relevant getter values | Exact matching on OS/locale-dependent error strings |

### Operation-Context Thinking Pattern

For an operation:

```java
Files.copy(source, destination);
```

keep **`operation = COPY`** and application-resolved paths separately, then upon failure inspect:

- `ex.getClass().getSimpleName()` — exception type, useful for classification.
- `ex.getFile()` — is there an associated path?
- `ex.getOtherFile()` — is there a second path?
- `ex.getReason()` — is there a provider-specific explanation?
- `ex.getCause()` and suppressed exceptions if any — is there another underlying error?

**Do not conclude** that a single `getMessage()` string suffices for all diagnostics. In production code, logs should carry request ID, operation, business state, and redaction policies; avoid duplicating identical logs at every layer once an error is logged cleanly at the boundary.

### Path Names Are Not Automatically Safe to Display

Even if you only want to show the final filename to users, remember it could be user-supplied and hold sensitive data. Calling `Path.of(ex.getFile())` to extract the filename works only when the string is **non-null** and valid for the default provider. On custom providers, paths might not parse under default `Path.of`; it is safer to retain a **trusted application resource label** beforehand.

## 13. Reading/Writing with Streams: Errors Can Happen Late

Errors do not always happen on the line that opens the file. With:

```java
try (var input = Files.newInputStream(path)) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        consume(buffer, count);
    }
}
```

this is an illustrative snippet inside a method declaring `throws IOException`; `consume` is an application method to define. An exception can occur when **opening**, **reading a later chunk**, or **closing the stream**. If partial data has already been processed, the caller must know whether to discard intermediate results or mark the task failed.

### `try-with-resources` and Errors During Close

`try-with-resources` invokes `close()` automatically even when the `try` body throws an exception. If both the body and resource closing fail, Java preserves the close failure as a **suppressed exception** on the primary error, inspectable via `ex.getSuppressed()`. This prevents silently losing close-failure diagnostics.

Never just catch `IOException`, print "closed", and assume written contents are complete. With buffered `OutputStream`s, errors can surface during flush/close; the target file may hold only **partial bytes**. For critical files, use a temp-file, verify, and replace workflow.

### `UncheckedIOException` in Lazy APIs

Some stream-returning APIs, such as `Files.lines` or `Files.walk`, can raise `UncheckedIOException` during processing **after the stream has been created**:

```java
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countLines(Path path) throws java.io.IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.count();
    } catch (UncheckedIOException ex) {
        throw ex.getCause();
    }
}
```

This is a **Java method to place inside a class**. `UncheckedIOException.getCause()` returns an `IOException`. In real applications, account for how much I/O occurred before the failure. Never leave `Files.lines` or `Files.walk` streams unclosed; they hold open file-system resources.

**Distinction:** `InvalidPathException` is unchecked due to **invalid path syntax**; `UncheckedIOException` is an unchecked wrapper for a **real I/O error**. Never translate both into the same "file does not exist" message without inspecting the cause.

## 14. Standalone Java 17+ Program: Testing Specific Errors and Metadata

The following example creates a temporary directory and intentionally triggers **reproducible** scenarios:

1. Reading a missing `missing.txt` → `NoSuchFileException`.
2. Re-creating an existing `existing.txt` → `FileAlreadyExistsException`.
3. Deleting a directory still holding `existing.txt` → `DirectoryNotEmptyException`.
4. Calling `deleteIfExists` on a missing file → returns `false` instead of throwing.
5. Constructing an illustrative `FileSystemException` to read `getFile/getOtherFile/getReason` independently of OS.
6. Attempting to construct a `Path` containing NUL → `InvalidPathException` on typical default providers.
7. Cleaning up sample files/directory after testing.

These scenarios were tested on **JDK 17**. We intentionally **do not force the OS to raise `AccessDeniedException` by modifying permissions**, because results depend on CI privileges, Windows/Linux differences, and providers.

Create file **`FilesFailureDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryNotEmptyException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.FileSystemException;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class FilesFailureDemo {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("files-errors-");
        Path existing = dir.resolve("existing.txt");
        Path missing = dir.resolve("missing.txt");

        try {
            Files.writeString(existing, "data", StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);

            try {
                Files.readAllBytes(missing);
                throw new AssertionError("expected NoSuchFileException");
            } catch (NoSuchFileException ex) {
                check(ex.getFile() != null, "missing getFile");
                check("missing.txt".equals(
                        Path.of(ex.getFile()).getFileName().toString()),
                        "missing file name");
                System.out.println("read = "
                        + ex.getClass().getSimpleName());
                System.out.println("read file = "
                        + Path.of(ex.getFile()).getFileName());
            }

            try {
                Files.createFile(existing);
                throw new AssertionError("expected FileAlreadyExistsException");
            } catch (FileAlreadyExistsException ex) {
                System.out.println("create = "
                        + ex.getClass().getSimpleName());
                System.out.println("create file = "
                        + Path.of(ex.getFile()).getFileName());
            }

            try {
                Files.delete(dir);
                throw new AssertionError("expected DirectoryNotEmptyException");
            } catch (DirectoryNotEmptyException ex) {
                System.out.println("delete = "
                        + ex.getClass().getSimpleName());
            }

            System.out.println("delete missing = "
                    + Files.deleteIfExists(missing));

            FileSystemException example =
                    new FileSystemException("source.bin",
                                            "target.bin", "demo");
            System.out.println("example source = "
                    + example.getFile());
            System.out.println("example target = "
                    + example.getOtherFile());
            System.out.println("example reason = "
                    + example.getReason());

            try {
                Path.of(String.valueOf((char) 0));
                throw new AssertionError("expected InvalidPathException");
            } catch (InvalidPathException ex) {
                System.out.println("parse = "
                        + ex.getClass().getSimpleName());
            }
        } finally {
            Files.deleteIfExists(existing);
            Files.deleteIfExists(missing);
            Files.deleteIfExists(dir);
        }
        System.out.println("cleanup = done");
    }
}
```

Compile and run:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 FilesFailureDemo.java
java FilesFailureDemo
```

**Verified stdout on Windows default file system with Java 17:**

```text
read = NoSuchFileException
read file = missing.txt
create = FileAlreadyExistsException
create file = existing.txt
delete = DirectoryNotEmptyException
delete missing = false
example source = source.bin
example target = target.bin
example reason = demo
parse = InvalidPathException
cleanup = done
```

### 14.1. What Was Verified

- `NoSuchFileException` populates `getFile()` pointing to the relevant path; the code prints only the **final filename** from the default provider's path.
- `Files.createFile(existing)` fails with `FileAlreadyExistsException`, rather than silently overwriting.
- `Files.delete(dir)` does not delete recursively; a directory still holding a file throws `DirectoryNotEmptyException`.
- `Files.deleteIfExists(missing)` returns `false` when the file does not exist.
- `FileSystemException` was **explicitly** constructed with both paths and a reason, so all three getters return the supplied strings.
- `InvalidPathException` is an error constructing a `Path` containing NUL, occurring prior to any file open.
- `finally` attempts to delete temporary entries regardless of whether steps in `try` succeeded or failed.

### 14.2. Limitations of the Example

Do not treat error message strings or a provider's choice of subclass as a **cross-OS guarantee**. On another file system/provider, an operation might throw a general `IOException` or another specific exception. Production code must therefore have fallback branches and tests against deployment environments.

The `InvalidPathException` check uses NUL, which is rejected on common default file systems. On custom providers with different rules, do not treat this example as an absolute condition for every provider.

The temp directory requires permissions to create/delete files. If disk is full, permissions are blocked, or external actors interfere, the program can fail due to environment issues rather than differences in exception inheritance rules.

## 15. Designing Failure Tests Without Depending on OS Messages

### 15.1. Check Exception Class Rather Than Matching Error Strings

Do not write unit tests like:

```java
// Unstable across platforms:
assertTrue(ex.getMessage().contains("No such file or directory"));
```

This is unit-test-style pseudocode requiring a test framework to run. Across Windows, Linux, or different providers, messages vary or may not contain the expected English wording.

Instead, when the test environment contract matches:

```java
try {
    Files.readAllBytes(missing);
    throw new AssertionError("expected missing file");
} catch (NoSuchFileException ex) {
    if (ex.getFile() == null) {
        throw new AssertionError("expected file metadata");
    }
}
```

This snippet belongs inside a method declaring `throws IOException`, with `Path missing`. It tests **the exception type and relevant metadata** without relying on message strings.

For applications running across multiple providers, separate **per-provider integration tests** and check the fallback `IOException` class instead of forcing arbitrary providers to emit the exact same subclass.

### 15.2. Recommended Test Case Table

| Operation | Scenario Setup | Core Expectation |
| --- | --- | --- |
| `readAllBytes` on missing file | Ensure target does not exist in temp dir | Cannot read; default provider usually throws `NoSuchFileException` |
| `createFile` when target exists | Create a file beforehand | `FileAlreadyExistsException` on supporting providers, no overwrite |
| `delete` non-empty directory | Create a child file | `DirectoryNotEmptyException` commonly thrown |
| `deleteIfExists` on missing file | Target does not exist | Returns `false` |
| `CREATE_NEW` on existing target | Create target beforehand | Creation is rejected |
| `Path.of` with invalid input | String containing NUL on default provider | `InvalidPathException`, not `IOException` |
| Read/write without permission | Controlled test fixture/permissions | `AccessDeniedException` or appropriate provider error |
| Copy/move involving two paths | Control source and target | Track operation, path context; `getOtherFile` may be `null` |
| `ATOMIC_MOVE` on unsupported provider | Integration test in suitable environment | `AtomicMoveNotSupportedException` |
| Traversing symlink cycle | Fixture where links can be created and provider follows links | Verify cycle error/visitor callback without hanging |

**Caution:** Never alter ACLs or create/delete directory trees outside temporary areas just to force an exception in CI. Permission, lock, network, and symlink scenarios should be tested separately in authorized environments, without making demo programs destructive.

### 15.3. Tests Must Verify Post-Failure State

Checking just the exception name is not enough. For example:

- After `FileAlreadyExistsException`, does the old file still hold its exact content?
- After a mid-copy/mid-write error, does the target file exist with partial data?
- After failed directory deletion, are the directory and its entries still intact?
- After a `Path` parsing error, were all file-open operations avoided?
- After exception handling, are cause, redacted paths, and correlation ID preserved in telemetry?

Good tests reflect **the application's contract** for data safety, not merely exception types.

## 16. Recovery Strategies by Error Type

A service or CLI tool can generally attach a matching recovery policy:

| Error Type | Should You Retry Immediately? | Better Action |
| --- | --- | --- |
| `NoSuchFileException` on required input | Usually no unless waiting for a producer | Report missing input; if workflow expects arrival, use a bounded wait schedule |
| `FileAlreadyExistsException` with `CREATE_NEW` | Never loop infinitely with the same name | Reject conflict or pick a new name per contract |
| `DirectoryNotEmptyException` | Never auto-delete all data | Require handling contents or confirming recursive delete authorization |
| `AccessDeniedException` | Do not retry blindly | Check permissions, operators, and security configuration |
| `AtomicMoveNotSupportedException` | Do not retry identically hoping for atomicity | Decide between supported fallback or failing |
| `InvalidPathException` | Do not retry the same input | Require a valid path per provider |
| `IOException` from transient device/network error | May consider under bounded policy | Cap attempts, backoff, ensure idempotence, fail upon exhaustion |

A partially written output file **is not necessarily safe to retry with `APPEND`**: retrying can duplicate bytes. When idempotence is needed, write a separate temporary file, complete and verify it, and transition state via an appropriate operation.

For deletion or file-replacement operations, verify **ownership** and content criticality before attempting automatic recovery. Never turn an error into data-destructive behavior.

## 17. Common Confusions

| Mistake | Harm | Fix |
| --- | --- | --- |
| Catching only `IOException` and printing "unknown error" | Loses root-cause context | Catch specific classes when distinct actions apply; keep fallback |
| Placing `catch(IOException)` before subclasses | Subclass branches become unreachable | Catch from specific to general |
| Detecting errors via `getMessage().contains(...)` | Dependent on OS/locale/provider | Use exception types and getters |
| Assuming `getReason()` is always non-null | May be `null` | Check for `null` |
| Assuming `getOtherFile()` is always populated on copy/move | Provider may omit it | Record application context separately |
| Printing raw paths and reasons to all users | Leaks system structure or private data | Restrict logs and redact details |
| Thinking `InvalidPathException` is an `IOException` | I/O catch misses parse errors | Catch separately at input boundary |
| Assuming `deleteIfExists` deletes any directory even with children | Does not delete recursively | Define tree deletion policy explicitly |
| Handling `FileAlreadyExistsException` by deleting old file | Can destroy data or violate permissions | Reject duplicate or generate new name safely |
| Relying on `Files.exists` before `createFile` to prevent collisions | TOCTOU | Use atomic creation operations per contract |
| Thinking `AccessDeniedException` always has one cause | Providers, permissions, and locks differ | Diagnose per environment |
| Forcing permission errors by modifying system-wide permissions | Unstable/dangerous tests | Use controlled fixtures and integration tests |
| Treating `toAbsolutePath` as proof the file exists | Operates only on path syntax | Perform actual I/O check and handle errors |
| Catching and dropping `cause` when wrapping exceptions | Breaks investigation trail | Rethrow or pass original exception as `cause` |
| Believing try-with-resources cannot fail on close | Can raise `IOException`/suppressed | Account for close failures and data-completion policies |
| Retrying copy/append without inspecting partially written target | Can duplicate or corrupt data | Design atomicity or temp files |
| Treating two `Path`s with different strings as different files | Symlinks/hard links | Use `Files.isSameFile` when needed and applicable |
| Assuming specific subclasses are guaranteed on every provider | May receive another `IOException` | Maintain fallback branches per contract |
| Catching `Exception` and treating all failures as missing file | Masks programming and input bugs | Separate checked/unchecked handling at proper layers |

## 18. Self-Practice Exercises and Answers

### Exercise 1 — Naming the Exception Type

A program calls `Files.readAllBytes` on a file deleted just beforehand. On typical default providers, which exception class usually appears?

**Answer:** `NoSuchFileException`, a subclass of `FileSystemException` and `IOException`. Understand providers may throw another error; keep a fallback `IOException` handler.

### Exercise 2 — Why Not Rely on `getMessage()`?

In production code, a developer uses `ex.getMessage().contains("Permission denied")` to decide whether to show "You lack permission". Why is this unstable?

**Answer:** Messages have no stable structural contract; they vary by OS/language/provider and can leak paths. Use specific exception types when available, store operation context and business permissions separately, and protect technical logs.

### Exercise 3 — Which Field Might Be Missing?

`FileSystemException` has three getters: `getFile`, `getOtherFile`, `getReason`. Can you call `getReason().trim()` directly?

**Answer:** No. `getReason()` can be `null`; check first. The two path getters can also be `null`. Returned values are strings, not `Path` objects.

### Exercise 4 — Target File Collision

An application needs to create a new report without overwriting an existing name. Should it call `Files.exists` then `Files.write` without options, or use `CREATE_NEW`?

**Answer:** Use `CREATE_NEW` with the appropriate write/create call. Checking existence first and writing without options risks a race and can truncate the existing file.

### Exercise 5 — Non-Empty Directory

`Files.deleteIfExists(dir)` is called on a directory holding files. Will it definitely return `true`?

**Answer:** No. It can throw `DirectoryNotEmptyException`; `deleteIfExists` only makes an absent path a normal return case. It does not delete recursively.

### Exercise 6 — Catch Order

```java
try {
    Files.readAllBytes(path);
} catch (IOException ex) {
    // ...
} catch (FileSystemException ex) {
    // ...
}
```

**Question:** Does this compile?

**Answer:** No: the `catch(FileSystemException)` branch is unreachable because the preceding `IOException` covers it. Place `FileSystemException` and specialized subclasses before `IOException`.

### Exercise 7 — Path Parsing Error

`Path.of(String.valueOf((char)0))` throws `InvalidPathException` on typical default providers. Will `catch(IOException)` catch it?

**Answer:** No. `InvalidPathException` is an unchecked exception and does not extend `IOException`. Catch it separately at the path-string input boundary if the application wants to report invalid input.

### Exercise 8 — Reading Two Paths in an Error

`Files.move(source,destination)` fails with `FileSystemException`. Should you assume `getFile()` is always `source` and `getOtherFile()` is always `destination`?

**Answer:** Do not assume that rigidly across all providers and error types. Store the application-known **`operation`, `source`, `destination` context**, then attach whichever exception fields are populated. Remember to redact paths in logs and public messages.

### Exercise 9 — Error Closing a Stream

A stream fails while reading, and then `close()` also fails. What should be investigated?

**Answer:** Preserve the primary exception, inspect `getSuppressed()` when using `try-with-resources`, and determine how much data was processed. Do not just print "file error" and assume written results are intact.

### Exercise 10 — Should You Retry Every `IOException`?

An append operation fails after writing some bytes. The system plans to immediately repeat the entire append.

**Answer:** Unsafe without knowing target state and idempotence. Retrying can duplicate data. Use verification, temp files, record boundaries, logical transactions, or business-driven recovery.

### Exercise 11 — `FileAlreadyExistsException` and Deleting Data

If `CREATE_NEW` reports a name collision, why shouldn't you immediately delete the existing file and retry creating?

**Answer:** The existing file may be data from another task, an important document, or the output of a concurrent operation. The exception type merely signals conflict; it grants neither permission nor a mandate to delete. Resolution must follow application policy and ownership.

## 19. Checklist When Implementing `Files` Error Handling

- [ ] Identify **operation** and involved `Path`s right at the call site.
- [ ] Catch specific exception types when distinct actions apply; keep an `IOException` fallback for the rest.
- [ ] Order `catch` blocks from subclass to superclass, avoiding unreachable branches.
- [ ] Use `getFile/getOtherFile/getReason` with `null` checks rather than parsing `getMessage()` for control flow.
- [ ] Distinguish `InvalidPathException` during `Path` construction from `IOException` during I/O.
- [ ] Do not assume providers always report the exact same specialized subclass.
- [ ] Use `CREATE_NEW` when no-overwrite is required; avoid two-step `Files.exists` then write.
- [ ] Understand `deleteIfExists` does not delete recursively and does not swallow all error types.
- [ ] Define policies for partially written files, logical rollback, cleanup, and idempotent retries.
- [ ] Use `try-with-resources` and preserve cause/suppressed exceptions for investigation.
- [ ] Separate **technical log details** from end-user messages; redact sensitive paths.
- [ ] With lazy streams/traversal, account for `UncheckedIOException` during processing.
- [ ] Test missing file, duplicate name, non-empty directory, invalid path, permissions, and provider-specific cases.
- [ ] Never modify ACLs, delete directory trees, or run destructive commands solely to create a test.
- [ ] Note APIs by version: `Files` and specific exceptions (Java 7), `Files.writeString` and `Path.of` (Java 11), with complete runnable examples targeting Java 17+.

## 20. Summary

When working with `java.nio.file.Files`, a bare `IOException` often lacks enough detail to decide how to recover. Java NIO.2 provides specialized classes—**`NoSuchFileException`, `FileAlreadyExistsException`, `DirectoryNotEmptyException`, `AccessDeniedException`** and more. They extend **`FileSystemException`**, offering structured info about **the associated path, a second path if applicable, and a provider reason**.

Rely on **exception types** instead of parsing message strings, **check for `null`** before reading metadata, preserve **operation context** and **`cause`**, separate **`Path` parsing errors** from actual I/O errors, and design recovery so data is never lost. The Java 17+ code in this lesson directly demonstrates three file system exceptions and reading their getters; these principles remain relevant in modern Java projects across diverse file systems and providers.
