# Path, Files, and File and Directory Operations with NIO.2

When a Java application works with configuration files, reports, uploaded data, or storage directories, the challenge goes beyond reading and writing strings. The application needs to build paths correctly across multiple operating systems, choose file creation/writing modes, handle I/O errors, close resources, and avoid false assumptions about symbolic links or directory traversal order.

In Java 27, the two foundational **NIO.2** APIs in the `java.nio.file` package remain:

- `Path`: describes a path inside a file system, supporting combining, decomposing, normalizing, and converting to an absolute path.
- `Files`: a collection of static methods to **act on the file system**: inspect attributes, create, read, write, copy, move, delete, and traverse directories.

NIO.2 was introduced in Java 7 and remains a current, supported API in Java 27. Several utilities such as `Path.of`, `Files.readString`, and `Files.writeString` were added later, and all are stable features. This article focuses on modern usage of the API, without relying on legacy behavior or preview features.

## 1. Distinguishing Path and Files

`Path` describes the **logical location** of a file or directory. Creating a `Path` object usually **does not** create a file on disk and does not require the target to exist.

```java
import java.nio.file.Path;

Path report = Path.of("data", "reports", "summary.txt");

System.out.println(report.getFileName()); // summary.txt
System.out.println(report.getParent());   // data/reports (on Unix systems)
```

When you need to actually create or access a file, use `Files`:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.io.IOException;

Path report = Path.of("data", "reports", "summary.txt");

Files.createDirectories(report.getParent());
Files.writeString(report, "Java 27 Report\n", StandardCharsets.UTF_8);

String content = Files.readString(report, StandardCharsets.UTF_8);
System.out.println(content);
```

This snippet creates any missing parent directories and then writes UTF-8 text. **Note:** this example affects the `data/reports` directory relative to the process's *working directory*. Choose an appropriate storage location, control write permissions, and avoid accidentally overwriting business files.

`Path` is not equivalent to `String`. It has component rules and path separators that depend on the file system. You should pass `Path` objects across code layers instead of manually concatenating path strings with `/` or `\\`.

### Common API Groups

| Task | API |
|---|---|
| Create a path object | `Path.of(...)` |
| Combine paths | `resolve(...)`, `resolveSibling(...)` |
| Extract components | `getFileName()`, `getParent()`, `getRoot()` |
| Normalize syntax | `normalize()` |
| Get absolute path | `toAbsolutePath()` |
| Get real path of an existing file | `toRealPath(...)` |
| Check files and directories | `Files.isRegularFile(...)`, `Files.isDirectory(...)` |
| Read/write small text files | `Files.readString(...)`, `Files.writeString(...)` |
| Traverse directories | `Files.list(...)`, `Files.walk(...)`, `Files.walkFileTree(...)` |
| Copy, move, delete | `Files.copy(...)`, `Files.move(...)`, `Files.delete(...)` |

## 2. Creating and Analyzing Paths

You can create a path from one or more strings:

```java
Path root = Path.of("workspace");
Path logs = Path.of("workspace", "logs");
Path today = logs.resolve("app.log");

System.out.println(today.getFileName()); // app.log
System.out.println(today.getParent());   // workspace/logs (on Unix)
```

Using `Path.of("workspace", "logs", "app.log")` lets the API choose the separator of the corresponding file system. The printed string representation may differ between Windows and Linux/macOS; do not write tests assuming `/` is always used.

A `Path` can be:

- **Relative**, for example `Path.of("logs", "app.log")`, resolved against the working directory when accessed.
- **Absolute**, for example `Path.of("/opt/app/data")` on a Unix system. Absolute path syntax is platform-dependent; a Unix path on Windows should not be assumed to have the same meaning.

Inspection methods:

```java
Path file = Path.of("incoming", "2026", "orders.csv");

Path name = file.getFileName();  // orders.csv
Path parent = file.getParent();  // incoming/2026 (on Unix)
int components = file.getNameCount(); // 3
```

`getParent()` or `getRoot()` can return `null` if the path does not have that component. For instance, a relative path consisting only of a file name typically has no parent.

### Combining Paths with resolve

```java
Path base = Path.of("data");
Path path = base.resolve("exports").resolve("report.csv");
```

`resolve` treats the path on the left as the base to append the relative path on the right. **If the right-hand argument is an absolute path**, the default file system rules may cause it to replace the left-hand side instead of being appended to the base. Therefore, never pass an untrusted path verbatim into `resolve` and assume it will always stay inside the allowed directory.

`resolveSibling` creates a new path at the same level as the original path:

```java
Path original = Path.of("reports", "draft.txt");
Path renamed = original.resolveSibling("final.txt");
// reports/final.txt (on Unix)
```

Merely creating a new `Path` does not rename the file. To actually rename it, use `Files.move(original, renamed)`.

## 3. normalize, toAbsolutePath, and toRealPath: Three Different Operations

These three methods look similar but have very different meanings.

```java
Path raw = Path.of("reports", ".", "2026", "..", "summary.txt");

System.out.println(raw.normalize());
// reports/summary.txt (on Unix)
```

`normalize()` is a **syntactic** operation: it removes redundant elements such as `.` and collapsible `name/..` pairs. It does not check whether the file exists, does not read the disk, and does not resolve symbolic links.

```java
Path relative = Path.of("reports", "summary.txt");
Path absolute = relative.toAbsolutePath();
```

`toAbsolutePath()` returns an absolute path according to the file system context, usually based on the working directory. It **does not** guarantee that the file exists or that symbolic links have been resolved.

```java
import java.io.IOException;

Path existing = Path.of("reports", "summary.txt");

try {
    Path real = existing.toRealPath();
    System.out.println(real);
} catch (IOException exception) {
    System.err.println("Could not obtain real path: " + exception.getMessage());
}
```

`toRealPath()` accesses the file system, requires the target to exist, and by default resolves symbolic links to find the actual path. It can throw `IOException`.

| Method | Accesses file system? | Requires file to exist? | Purpose |
|---|---|---|---|
| `normalize()` | No | No | Syntactically simplifies path components |
| `toAbsolutePath()` | Typically no existence check needed | No | Obtains an absolute representation |
| `toRealPath()` | Yes | Yes | Determines the real path according to provider rules |

Do not treat `normalize()` as a security mechanism against path traversal. If a component is a symbolic link, pure syntactic `..` collapsing may not correspond to actual traversal through that link.

### relativize: Getting a Relative Path Between Two Locations

```java
Path base = Path.of("reports");
Path file = Path.of("reports", "2026", "summary.csv");

Path relativeToBase = base.relativize(file);
// 2026/summary.csv (on Unix)
```

The two paths must be compatible for relativization according to the file system/provider rules. Mixing paths from different providers or mixing a relative path with an absolute path can throw `IllegalArgumentException`.

## 4. Creating Files and Directories

### createDirectory and createDirectories

```java
Path dir = Path.of("output", "2026", "reports");

// Creates the entire chain of missing parent directories:
Files.createDirectories(dir);
```

`Files.createDirectory(dir)` creates only a single directory and normally requires the parent to already exist. If the target already exists, it fails. `Files.createDirectories(dir)` creates any missing parents and succeeds even if the target path is already a suitable directory.

```java
Files.createDirectories(Path.of("output", "2026"));
Files.createDirectory(Path.of("output", "2026", "archive"));
```

`createDirectories` is not a transaction: if an error occurs halfway through, some parent directories may have already been created. In addition, if a regular file blocks the path, the operation may fail.

### createFile and Creating Without Overwriting

```java
Path file = Path.of("output", "new.txt");
Files.createDirectories(file.getParent());
Files.createFile(file);
```

`createFile` creates an empty file and fails if the target already exists. Checking for existence before creating is a pattern prone to a **race condition**:

```java
// DO NOT rely on the following pattern to guarantee exclusive creation:
// if (Files.notExists(file)) {
//     Files.createFile(file);
// }
```

Between the check and the creation step, another process may create the same file. Call `Files.createFile` directly or use `CREATE_NEW`, then handle `FileAlreadyExistsException`.

```java
import static java.nio.file.StandardOpenOption.CREATE_NEW;
import static java.nio.file.StandardOpenOption.WRITE;
import java.nio.charset.StandardCharsets;

Files.writeString(
    Path.of("output", "report.txt"),
    "New report\n",
    StandardCharsets.UTF_8,
    CREATE_NEW, WRITE
);
```

`CREATE_NEW` checks for existence and creates the file as an atomic operation under the API contract; this is better suited to preventing data overwrites than checking first and then opening the file.

## 5. Reading and Writing Text with UTF-8

For small or medium-sized text files, `Files.readString` and `Files.writeString` are simple choices:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path notes = Path.of("notes.txt");

Files.writeString(notes, "Hello Java 27\n", StandardCharsets.UTF_8);
String content = Files.readString(notes, StandardCharsets.UTF_8);
```

The overloads of `readString`/`writeString` without a charset parameter default to **UTF-8**, not the operating system's default charset. Even so, specifying `StandardCharsets.UTF_8` explicitly makes the data contract clearer, especially when exchanging data with other systems.

`readString` preserves line terminators in the content. `writeString` does not automatically append a newline character: if you want `LF`, you must include `"\n"` in the string.

### File Open Modes When Writing

By default, `Files.writeString(path, text)` creates the file if it does not exist and overwrites the contents of an existing file (opened for writing with `CREATE` and `TRUNCATE_EXISTING`). When different behavior is needed, supply `StandardOpenOption`:

| Option | Common meaning |
|---|---|
| `CREATE` | Create the file if it does not exist |
| `CREATE_NEW` | Create exclusively; fail if the file already exists |
| `TRUNCATE_EXISTING` | Truncate existing content when opened for writing |
| `APPEND` | Append writes to the end of the file |
| `WRITE` | Open for writing |
| `READ` | Open for reading in compatible APIs |
| `SYNC`, `DSYNC` | Request synchronization of certain changes to the storage device per the provider contract |

Example of appending to an **existing** file:

```java
import static java.nio.file.StandardOpenOption.APPEND;
import static java.nio.file.StandardOpenOption.WRITE;

Files.writeString(notes, "Next line\n",
                  StandardCharsets.UTF_8, APPEND, WRITE);
```

If you want to create the file when it does not exist *and* append if it already exists:

```java
import static java.nio.file.StandardOpenOption.CREATE;

Files.writeString(notes, "New line\n",
                  StandardCharsets.UTF_8, CREATE, APPEND, WRITE);
```

Do not confuse `APPEND` with `TRUNCATE_EXISTING`. Choose the write contract explicitly—create new, replace, or append—especially for configuration files, logs, and reports.

### Reading Line by Line and Memory Limits

`Files.readAllLines(path, charset)` returns a `List<String>`; `Files.readString` returns the entire content as a `String`. Both can consume a large amount of memory if the file is large.

To process many lines without loading them all into a list:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path log = Path.of("app.log");

try (var lines = Files.lines(log, StandardCharsets.UTF_8)) {
    long errorCount = lines
        .filter(line -> line.contains("ERROR"))
        .count();

    System.out.println("Error lines: " + errorCount);
}
```

`Files.lines` returns a `Stream<String>` that reads data lazily as the stream is consumed and **must be closed** using try-with-resources. I/O errors during lazy reading may be wrapped in an `UncheckedIOException`.

If you need structured parsing or finer control over each line:

```java
try (var reader = Files.newBufferedReader(
        log, StandardCharsets.UTF_8)) {

    for (String line; (line = reader.readLine()) != null; ) {
        System.out.println(line);
    }
}
```

`BufferedReader` must be closed. Try-with-resources ensures it is closed when exiting the block even if an exception occurs, helping avoid holding onto file handles unnecessarily.

## 6. Binary Files and Stream-Based I/O

Do not arbitrarily decode binary data (images, PDFs, ZIPs) into a `String`. Use byte-oriented APIs:

```java
Path source = Path.of("picture.png");

// Only suitable if the file is small enough to fit in memory:
byte[] bytes = Files.readAllBytes(source);
System.out.println(bytes.length);
```

For large data, use streams:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path input = Path.of("large-input.bin");
Path output = Path.of("large-output.bin");

try (InputStream in = Files.newInputStream(input);
     OutputStream out = Files.newOutputStream(output)) {

    in.transferTo(out);
}
```

`InputStream.transferTo` transfers bytes from input to output; streams must be closed after use. `Files.newOutputStream(output)` by default creates the file if it does not exist and overwrites existing content if it does, so do not use it on an important path unless replacement is intended.

If the goal is simply to copy an entire file, `Files.copy(source, output)` is usually more direct; opening two streams is useful when you need to inspect or transform the byte stream.

### Decoding Bytes as Text

If a file uses an encoding other than UTF-8, specify the actual charset:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

String utf8 = Files.readString(Path.of("utf8.txt"),
                              StandardCharsets.UTF_8);

// Only when the file is genuinely encoded in ISO-8859-1:
String latin1 = Files.readString(
    Path.of("latin1.txt"), StandardCharsets.ISO_8859_1);
```

Do not guess charsets by trial-and-error and assume a "readable" string is correct. A wrong encoding can lose or corrupt data. Formats such as JSON, XML, or CSV also have their own rules for escaping, structure, and delimiters.

## 7. Checking Existence and Reading Metadata

`Files` provides several methods to inspect files:

```java
Path path = Path.of("data", "report.csv");

boolean exists = Files.exists(path);
boolean regularFile = Files.isRegularFile(path);
boolean directory = Files.isDirectory(path);
boolean readable = Files.isReadable(path);
```

**Important note:** `Files.exists(path)` and `Files.notExists(path)` are **not exact logical negations** of each other. If Java cannot determine the status (for example, due to an access error), **both can return `false`**.

Furthermore, check results reflect only a single point in time. A file may be created, modified, deleted, or replaced immediately afterward. For critical operations, call the actual API and handle exceptions rather than assuming `exists`/`isWritable` guarantees the subsequent operation will succeed.

### BasicFileAttributes

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

Path file = Path.of("data", "report.csv");

BasicFileAttributes attrs =
    Files.readAttributes(file, BasicFileAttributes.class);

System.out.println(attrs.isRegularFile());
System.out.println(attrs.size());
System.out.println(attrs.lastModifiedTime());
```

`BasicFileAttributes` provides basic information such as file type, size, creation time, modification time, and `fileKey()` (if supported by the provider). Some timestamp values or attribute resolutions may vary across file systems.

`Files.size(path)` also returns the file size in bytes; do not use it to infer the number of Unicode characters in text. For symbolic links, if you need to inspect the link itself, pass `LinkOption.NOFOLLOW_LINKS` to APIs that support it.

Access permissions are also platform-dependent. For example, `Files.getPosixFilePermissions` is only suitable for file stores that support POSIX attributes; do not assume all Windows file systems support it.

## 8. Traversing Directories with list, walk, and find

### Files.list: Listing One Level

```java
Path directory = Path.of("reports");

try (var entries = Files.list(directory)) {
    entries
        .map(path -> path.getFileName().toString())
        .sorted()
        .forEach(System.out::println);
}
```

`Files.list` returns a stream of **direct** entries in the directory without descending into subdirectories. Traversal order is not guaranteed, so this example uses `sorted()` for stable output.

Because the stream holds an open directory resource, it **must be closed** with try-with-resources or an equivalent mechanism. Do not return a stream from `Files.list` outside the closed resource scope and try to consume it later.

### Files.walk: Multi-Level Directory Tree Traversal

```java
Path root = Path.of("reports");

try (var paths = Files.walk(root)) {
    var files = paths
        .filter(Files::isRegularFile)
        .filter(path -> path.getFileName().toString().endsWith(".csv"))
        .sorted()
        .toList();

    files.forEach(System.out::println);
}
```

`Files.walk` traverses the tree depth-first and by default **does not follow symbolic links to target directories**. The stream includes `root` itself. Use `Files.walk(root, maxDepth)` to limit depth when needed.

If you enable `FileVisitOption.FOLLOW_LINKS`, consider access permissions, the possibility of traversing outside the intended tree, and symbolic link cycles. For large datasets, `.toList()` in the example also holds all results in memory; replace it with sequential stream processing if you do not need to retain the list.

### Files.find and walkFileTree

`Files.find` lets you search for files using a predicate that receives both `Path` and `BasicFileAttributes`:

```java
try (var found = Files.find(
        root,
        3,
        (path, attrs) -> attrs.isRegularFile()
            && path.getFileName().toString().endsWith(".log"))) {

    found.forEach(System.out::println);
}
```

`Files.find` can avoid re-reading attributes compared to calling `Files.walk(...).filter(path -> Files.readAttributes(...))` for every element.

When you need per-directory error handling, depth limits, and pre/post-directory callbacks, use `Files.walkFileTree` with `FileVisitor`/`SimpleFileVisitor`:

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

Path tree = Path.of("reports");

Files.walkFileTree(tree, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
            throws IOException {
        if (attrs.isRegularFile()) {
            System.out.println(file);
        }
        return FileVisitResult.CONTINUE;
    }
});
```

If the task is simply to retrieve a few file names directly inside a directory, `Files.list` is simpler. If you need complex tree traversal or per-entry error handling, `walkFileTree` expresses it more clearly.

## 9. Copying, Moving, and Renaming

### Files.copy

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path source = Path.of("data", "source.txt");
Path backup = Path.of("backup", "source.txt");

Files.createDirectories(backup.getParent());
Files.copy(source, backup);
```

By default, `Files.copy` fails if the target already exists (unless source and target are the same file according to API rules). If you intentionally want to replace the target file:

```java
Files.copy(source, backup, StandardCopyOption.REPLACE_EXISTING);
```

You can request copying compatible attributes with `COPY_ATTRIBUTES`, though the exact set of attributes and timestamp precision copied depends on the file system.

**Copying a directory does not mean recursive copying:** `Files.copy` on a directory path only creates the directory entry at the destination per the API contract, without copying child files. To copy an entire tree, implement an appropriate algorithm or use `walkFileTree`.

### Files.move

```java
Path draft = Path.of("data", "draft.txt");
Path finalName = Path.of("data", "final.txt");

Files.move(draft, finalName);
```

`Files.move` renames or moves a file; the old path generally no longer points to that file after a successful move. Moving across two different file stores may have different limitations than renaming within the same file store.

```java
Files.move(
    draft,
    finalName,
    StandardCopyOption.REPLACE_EXISTING
);
```

Only use `REPLACE_EXISTING` when you intentionally allow replacing data at the target.

### ATOMIC_MOVE and Its Limitations

```java
Files.move(
    draft,
    finalName,
    StandardCopyOption.ATOMIC_MOVE
);
```

`ATOMIC_MOVE` requests an atomic move operation from the file system. If the provider does not support it, `AtomicMoveNotSupportedException` may be thrown. Do not assume every file system, every drive, and every file type supports it.

When `ATOMIC_MOVE` is specified, other options may be ignored per the specification; in particular, handling of an **existing target** is implementation-dependent. You cannot rely on combining `ATOMIC_MOVE` with `REPLACE_EXISTING` as a guarantee of atomic replacement across all operating systems.

## 10. Deleting Files and Directories Safely

```java
Files.delete(Path.of("data", "obsolete.txt"));
```

`delete` throws an exception if the target does not exist or cannot be deleted. `deleteIfExists` returns `false` if the target does not exist, but can still throw `IOException` in other situations.

```java
boolean removed = Files.deleteIfExists(
    Path.of("data", "obsolete.txt")
);
```

To delete a directory with `Files.delete`, the directory must usually be **empty**. If the directory is not empty, the system may throw `DirectoryNotEmptyException`. There is no default `Files.deleteDirectoryRecursively` method to prevent users from accidentally wiping data.

When you genuinely need to delete a directory tree, you must write recursive logic or use `walkFileTree` to delete child files before deleting parent directories. Only perform this operation on data areas **definitely identified and owned by the application**. For user-supplied paths, strictly guard against path traversal and symbolic links.

If a `Path` points to a symbolic link, `Files.delete` deletes **the link itself**, not the target file the link references.

## 11. Symbolic Links and Common Pitfalls

A symbolic link is a file system entry pointing to another location. Depending on the method and options, the API may act on the link or on the target object.

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

Path link = Path.of("data", "current");

boolean isLink = Files.isSymbolicLink(link);

boolean targetIsDirectory = Files.isDirectory(link);
// By default, typically follows the symbolic link.

boolean entryItselfIsDirectory =
    Files.isDirectory(link, LinkOption.NOFOLLOW_LINKS);
// Checks the entry itself without following the link.
```

Use `Files.readSymbolicLink(link)` to retrieve the target path stored inside the link when supported by the provider; the returned path may be relative and the target is not guaranteed to exist.

Do not use `Path.normalize()` as a guarantee that a file lies within a safe directory. For example:

```java
Path base = Path.of("uploads").toAbsolutePath().normalize();
Path candidate = base.resolve(userSuppliedName).normalize();

if (!candidate.startsWith(base)) {
    throw new IllegalArgumentException("Path is outside the allowed area");
}
```

This is a useful **syntactic boundary check** in some processing flows, but it is not sufficient as a security boundary for untrusted input: a symbolic link inside `uploads` can still lead outside, and the file system can change between the check and opening the file.

For high-security requirements, design access mechanisms around trusted directories, OS permissions, symbolic link restrictions, and consider `SecureDirectoryStream` when supported by the provider. Do not claim that a `startsWith` check completely solves directory traversal or TOCTOU.

## 12. I/O Errors and try-with-resources

Most operations that actually access the file system can fail: the file is deleted, permissions are insufficient, disk space is full, the file type is wrong, an option is unsupported, or the path is invalid.

Common exceptions:

| Exception | Situation |
|---|---|
| `NoSuchFileException` | A required source or target path does not exist |
| `FileAlreadyExistsException` | Creating a new file when the target already exists |
| `AccessDeniedException` | The file system denies access |
| `DirectoryNotEmptyException` | Deleting a directory that still contains entries |
| `AtomicMoveNotSupportedException` | Requested atomic move is not supported |
| `FileSystemException` | File system error with details about the file and reason |
| `IOException` | General I/O error, including the specific errors above |

Example distinguishing a missing file from other errors:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;

Path config = Path.of("config", "app.properties");

try {
    String text = Files.readString(config, StandardCharsets.UTF_8);
    System.out.println(text);
} catch (NoSuchFileException exception) {
    System.err.println("Configuration file not found: " + exception.getFile());
} catch (IOException exception) {
    System.err.println("Could not read configuration: " + exception.getMessage());
    throw exception;
}
```

Do not catch `IOException` and arbitrarily return an empty string if an empty string could be misinterpreted as valid data. When an error is meaningful for the caller to handle, propagate it or convert it into a result type matching the application contract.

**Try-with-resources** should be used for `InputStream`, `OutputStream`, `BufferedReader`, `BufferedWriter`, and streams returned by `Files.list`, `Files.walk`, `Files.find`, and `Files.lines`. By contrast, `readString`/`writeString` manage their internal I/O resources themselves and do not require the caller to close the returned object.

## 13. Replacing a File: Avoiding Partial Content

Writing directly to a file that holds important data using `TRUNCATE_EXISTING` can leave the file truncated and only partially written if the process fails. A common strategy is to write to a **temporary file in the same directory**, then move it to the target:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceText(Path target, String content) throws IOException {
    Path absolute = target.toAbsolutePath();
    Path parent = absolute.getParent();

    Files.createDirectories(parent);

    Path temporary = Files.createTempFile(parent, ".saving-", ".tmp");
    try {
        Files.writeString(
            temporary,
            content,
            StandardCharsets.UTF_8,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING
        );

        try {
            Files.move(
                temporary,
                absolute,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException exception) {
            Files.move(
                temporary,
                absolute,
                StandardCopyOption.REPLACE_EXISTING
            );
        }
    } finally {
        Files.deleteIfExists(temporary);
    }
}
```

This is an **illustrative pattern** for controlled file replacement, not a complete transaction. When the provider supports `ATOMIC_MOVE`, how an existing target is handled can vary across file systems; the call may fail instead of replacing. The fallback branch using `REPLACE_EXISTING` **no longer guarantees atomicity**.

Furthermore, an atomic rename does not equate to power-loss recovery; if durability guarantees are required, data and directory synchronization must be designed around the operating system and storage requirements. For configurations involving multiple files updated together, a single move does not create a multi-file transaction either.

If another system can modify `target` concurrently, additional coordination or version control strategies are needed beyond merely using a temporary file.

## 14. Complete Practice Program

The following program creates its own **dedicated temporary directory**, writes two UTF-8 lines, copies and renames a file, lists the directory, compares file contents, and cleans up only the temporary directory tree it created. This lets you practice without touching existing business files.

Save as `Nio2FileDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Comparator;

public class Nio2FileDemo {

    public static void main(String[] args) throws IOException {
        Path root = Files.createTempDirectory("java27-nio2-");

        try {
            Path reports = Files.createDirectories(root.resolve("reports"));
            Path source = reports.resolve("notes.txt");

            Files.writeString(
                source,
                "Hello Java 27\n",
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
            );

            Files.writeString(
                source,
                "Second line\n",
                StandardCharsets.UTF_8,
                StandardOpenOption.APPEND,
                StandardOpenOption.WRITE
            );

            String content = Files.readString(source, StandardCharsets.UTF_8);
            System.out.println("Line count: " + content.lines().count());

            Path copied = reports.resolve("copy.txt");
            Files.copy(source, copied);

            Path archived = reports.resolve("archived.txt");
            Files.move(copied, archived);

            try (var entries = Files.list(reports)) {
                var names = entries
                    .map(path -> path.getFileName().toString())
                    .sorted()
                    .toList();
                System.out.println("Files: " + names);
            }

            System.out.println(
                "Same content: " + (Files.mismatch(source, archived) == -1L)
            );
        } finally {
            // root was created by this program; do not replace with an
            // external path or an untrusted user-supplied path.
            try (var paths = Files.walk(root)) {
                var ownedEntries = paths
                    .sorted(Comparator.reverseOrder())
                    .toList();

                for (var path : ownedEntries) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
```

Run with JDK 27:

```shell
javac Nio2FileDemo.java
java Nio2FileDemo
```

Expected output:

```text
Line count: 2
Files: [archived.txt, notes.txt]
Same content: true
```

`Files.mismatch(a, b)` returns `-1` if the two files have identical byte contents; if they differ, it returns the position of the first mismatching byte. In `finally`, paths are sorted in reverse order so files and subdirectories are deleted before their parent directories. This cleanup snippet is safe only because `root` was created by `Files.createTempDirectory` within the program itself; **do not** copy this snippet as-is to delete an arbitrary path.

If the cleanup operation also fails, an `IOException` will be propagated to the caller. In production systems, consider how to log exceptions, retain files for investigation, and ensure cleanup errors do not mask information about the primary error.

## 15. Choosing APIs and Avoiding Common Misconceptions

| Need | Suitable choice | Things to remember |
|---|---|---|
| Build file-system-compatible paths | `Path.of` and `resolve` | Do not manually concatenate `/` strings |
| Create multi-level directories | `Files.createDirectories` | Does not guarantee rolling back all directories on error |
| Create a file without overwriting | `Files.createFile` or `CREATE_NEW` | Avoid checking `exists` before creating |
| Read small UTF-8 text files | `Files.readString` | Loads entire content into memory |
| Write text content | `Files.writeString` | Explicitly choose CREATE_NEW/APPEND/TRUNCATE |
| Read large log files | `Files.lines` or `newBufferedReader` | Close the stream/reader properly |
| Copy an entire file | `Files.copy` | Does not recursively copy a directory tree |
| Rename or move | `Files.move` | Check replacement policy and atomicity |
| List one level | `Files.list` | No ordering guarantee; must close stream |
| Traverse multiple levels | `Files.walk`, `walkFileTree` | Be careful with symbolic links and permissions |
| Inspect file metadata | `Files.readAttributes` | Attributes depend on the file store |
| Delete an entry | `Files.deleteIfExists` | Directories must usually be empty |
| Temporary files | `Files.createTempFile/Directory` | Plan lifecycle and cleanup |
| Untrusted input | Path validation + file-system-aware measures | `normalize` alone does not prevent symlinks/races |

### Checklist Before Shipping I/O Features to Production

1. **Where do paths come from?** Working directory, trusted configuration, or user input?
2. **Could files be very large?** Should you stream instead of calling `readString`/`readAllBytes`?
3. **Is the charset explicitly defined?** For text, UTF-8 is usually a good choice; do not rely on the machine's default encoding.
4. **What if the file already exists?** Reject, append, replace, or create a new version?
5. **What level of atomicity or durability is required?** Atomic move does not mean transaction or durability.
6. **Which resources must be closed?** Readers, writers, input/output streams, directory streams.
7. **Are there symbolic links, path traversal, race conditions, or file system permission concerns?**
8. **Is a stable display order needed?** List files and `sorted` them instead of relying on file system order.
9. **When errors occur, what should the caller know?** Preserve the `IOException` cause; do not swallow errors.
10. **If temporary files are created, who is responsible for cleanup?** Only delete data within areas owned by the application.

## 16. Self-Check Exercises

**Exercise 1 — Directory structure:** Starting from `Path.of("storage")`, build `storage/2026/reports/monthly.txt` using `resolve`; create parent directories with `Files.createDirectories`; write a UTF-8 string without overwriting an existing file.

**Exercise 2 — Count log lines:** Write a method taking a `Path` and returning the number of lines containing `WARN` using `Files.lines`. Use try-with-resources and declare `throws IOException`.

**Exercise 3 — Rename a file:** Assume `draft.txt` exists. Write `Files.move` to rename it to `final.txt` in the same directory without overwriting the target. If `final.txt` already exists, what do you expect?

**Exercise 4 — Path normalization:** Compare `Path.of("a", "b", "..", "c").normalize()` with `toRealPath()`. Which case requires accessing the file system?

**Exercise 5 — Symbolic links:** Why is `base.resolve(input).normalize().startsWith(base)` insufficient to protect file uploads? Give at least one scenario involving a symbolic link.

**Exercise 6 — Large files:** A log file is several GBs long. Why is `Files.readAllLines` unsuitable? Name an appropriate sequential reading API.

### Suggested Answers

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path base = Path.of("storage");
Path monthly = base.resolve("2026")
    .resolve("reports")
    .resolve("monthly.txt");

Files.createDirectories(monthly.getParent());
Files.writeString(
    monthly, "Monthly summary\n", StandardCharsets.UTF_8,
    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE
);

static long countWarnings(Path file) throws IOException {
    try (var lines = Files.lines(file, StandardCharsets.UTF_8)) {
        return lines.filter(line -> line.contains("WARN")).count();
    }
}
```

For Exercise 3, call `Files.move(draft, finalName)` without passing `REPLACE_EXISTING`; if the target exists, the operation fails by default instead of overwriting. For Exercise 4, `normalize` only simplifies the path syntactically, whereas `toRealPath` accesses the file system and requires the target to exist. Exercise 5 requires recognizing that a symbolic link inside `base` can point to a file outside `base`. Exercise 6 uses `Files.lines` or `Files.newBufferedReader` to read incrementally instead of loading everything into memory.

## 17. Summary

In Java 27, `Path` is the modern representation of paths, while `Files` provides NIO.2 file and directory operations. When designing I/O, clearly distinguish **describing a path** from **accessing the file system**, and choose appropriate file open modes, charsets, resource management, and error policies.

The most important principles are: use `Path.of`/`resolve` to build paths; use `Files` for actual operations; read sequentially for large files; always close streams/readers and directory streams; do not assume traversal order; do not treat `Files.exists` or `Path.normalize` as security guarantees; and explicitly define when replacing, moving, or deleting data is permitted. Following these principles keeps I/O code maintainable and reliable across file systems.

## References

- [Java SE 27 API — Path](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html): creating, splitting, combining, normalizing, `toAbsolutePath`, and `toRealPath`.
- [Java SE 27 API — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): creating files/directories, `readString`/`writeString`, copy/move/delete, `list`/`walk`/`find`, metadata.
- [Java SE 27 API — StandardOpenOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardOpenOption.html): `CREATE_NEW`, `CREATE`, `APPEND`, `TRUNCATE_EXISTING`, `SYNC`, and `DSYNC`.
- [Java SE 27 API — StandardCopyOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardCopyOption.html): `REPLACE_EXISTING`, `COPY_ATTRIBUTES`, and `ATOMIC_MOVE`.
- [Java SE 27 API — LinkOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` and symbolic link semantics.
- [Java SE 27 API — BasicFileAttributes](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): basic file attributes.
- [Java SE 27 API — SimpleFileVisitor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/SimpleFileVisitor.html): handling files and directories during tree traversal.
- [Java SE 27 API — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-entry-relative operations to reduce certain race condition risks when supported by the provider.
- [Java SE 27 API — StandardCharsets](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets, including UTF-8.
