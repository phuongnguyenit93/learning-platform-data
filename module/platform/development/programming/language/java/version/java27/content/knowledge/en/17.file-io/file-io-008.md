# Handling Paths, Symbolic Links, and Resource Limits When Reading Files

In Java 27, the `java.nio.file` API is the foundation for representing paths, operating on files and directories, reading metadata, and working with symbolic links. A seemingly simple feature like "read a file by a user-supplied name" often involves three simultaneous challenges:

1. **Paths:** is the filename relative or absolute, how is it combined with the root directory, and does it contain `.` or `..` components?
2. **Symbolic links:** a path on disk can point to a file or directory elsewhere, even outside the directory the application is allowed to access.
3. **Resource limits:** reading an entire huge file into memory, traversing an unbounded directory tree, or forgetting to close streams can exhaust the heap, file descriptors, or processing time.

This lesson belongs to the **File and I/O** chapter in the **Java 27 and Related Topics** module. It uses current Java SE 27 APIs—especially `Path`, `Files`, `LinkOption`, `InputStream`, `BufferedReader`, `FileVisitor`, and `SecureDirectoryStream`. The examples require no Preview features and avoid deprecated I/O mechanisms.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Create and manipulate `Path` objects using `Path.of`, `resolve`, `relativize`, `normalize`, `toAbsolutePath`, and `toRealPath`.
- Understand the difference between a **syntactic path** and an **actual location on the file system**.
- Identify when an API follows symbolic links and how to apply `LinkOption.NOFOLLOW_LINKS` where supported.
- Explain how `..`, absolute paths, and symbolic links can cause **path traversal**.
- Understand the limits of "check path then open" against **TOCTOU** (*time of check to time of use*) risks.
- Stream files and enforce actual read-byte thresholds to avoid loading unbounded data into RAM.
- Distinguish limits on line count, per-line size, total bytes, directory depth, and entry count.
- Properly close `InputStream`, `DirectoryStream`, and streams returned by `Files.list`/`Files.walk`/`Files.lines`.

## 2. Path Represents a Path, Not File Contents

### 2.1. Creating a Path

~~~java
import java.nio.file.Path;

Path relative = Path.of("documents", "report.txt");
Path absolute = Path.of("/srv/app/data/report.txt");
~~~

`Path` is an abstraction representing a location in a file system, usually consisting of a root and name elements. `Path.of` only creates a path object; **it does not require the file to exist** and does not open the file.

The absolute path `/srv/app/data/report.txt` is an example for Unix-like systems. On Windows, root/drive syntax differs and details depend on the file system provider.

Working with `Path` is preferable to concatenating path strings with `"/"` or `"\\"` because `Path` respects the path rules of the corresponding file system provider.

### 2.2. Basic Components

~~~java
Path path = Path.of("logs", "2026", "app.log");

System.out.println(path.getFileName()); // app.log
System.out.println(path.getParent());   // logs/2026 (on Unix)
System.out.println(path.getNameCount()); // 3
System.out.println(path.isAbsolute());   // false
~~~

`getFileName` returns the final name element, `getParent` returns the parent portion if present, and `getRoot` returns the root component if the path has one. `Path.toString()` formats according to the provider/OS; do not hardcode separator checks in tests to infer which directory a path belongs to.

### 2.3. resolve: Combining Paths

~~~java
Path base = Path.of("workspace");
Path target = base.resolve("documents").resolve("report.txt");
~~~

`resolve` combines paths based on elements. With the default provider, if the resolved argument is an absolute path, the result is that absolute path, no longer under `base`.

~~~java
Path base = Path.of("/srv/app/data");
Path input = Path.of("/etc/passwd");

// On Unix: no longer inside base.
Path resolved = base.resolve(input);
~~~

Therefore, **never assume `base.resolve(userInput)` will stay inside `base`**. If the system permits only relative paths, check `input.isAbsolute()` before combining.

### 2.4. relativize: Computing a Relative Path

~~~java
Path root = Path.of("/srv/app");
Path file = Path.of("/srv/app/data/report.txt");

Path relative = root.relativize(file);
// On Unix: data/report.txt
~~~

`relativize` derives a relative path from one `Path` to another per provider semantics. Watch compatibility between absolute/relative paths and roots; incompatible paths can throw `IllegalArgumentException`.

Do not mistake `relativize` for a security check. The result can contain `..`; the calculation itself does not verify that the actual file sits inside a safe area.

## 3. How Do normalize, toAbsolutePath, and toRealPath Differ?

### 3.1. normalize Only Handles Syntax

~~~java
Path raw = Path.of("files", ".", "images", "..", "report.txt");
Path normalized = raw.normalize();

// files/report.txt (on '/' systems)
~~~

`normalize` removes `.` elements and lexically collapsible `name/..` pairs. It **does not access the file system**, does not require the file to exist, does not check permissions, and **does not resolve symbolic links**.

Hence, a successful `normalize` call cannot be taken as proof that a path is safe or that a file is real.

### 3.2. toAbsolutePath Does Not Mean Real Path

~~~java
Path input = Path.of("data", "report.txt");

Path absolute = input.toAbsolutePath();
Path normalizedAbsolute = input.toAbsolutePath().normalize();
~~~

`toAbsolutePath` builds an absolute path per provider semantics (typically against the process working directory if relative). The file does not have to exist, and symbolic links remain unresolved.

The working directory is also not guaranteed to be the directory holding source code, the JAR, or the executable. In services launched from an IDE, container, system service, or scheduled job, that location can differ. Configure root directories explicitly rather than relying on implicit defaults.

### 3.3. toRealPath Accesses the File System

~~~java
Path file = Path.of("data", "report.txt");
Path real = file.toRealPath();
~~~

`toRealPath()` requires the path to be resolvable on the file system; it returns an absolute path with redundant elements resolved and **follows symbolic links by default** to the final target.

The method can throw `IOException` if the path does not exist, cannot be accessed, or an I/O operation fails.

~~~java
Path realWithoutFollowing =
        file.toRealPath(java.nio.file.LinkOption.NOFOLLOW_LINKS);
~~~

With `NOFOLLOW_LINKS`, `toRealPath` does not resolve symbolic links per this option. Exact behavior when `..` interacts with links may depend on the provider. More importantly: passing `NOFOLLOW_LINKS` to `toRealPath` **is not a guarantee that subsequent file opens will avoid following links**.

### 3.4. Comparison Table

| Method | Requires file to exist? | Follows symbolic links? | Purpose |
|---|---|---|---|
| `normalize()` | No | Does not access file system | Syntactically simplifies path elements |
| `toAbsolutePath()` | No | Does not resolve links | Converts to an absolute path |
| `toAbsolutePath().normalize()` | No | No | Basis for lexical checks |
| `toRealPath()` | Yes | Yes, by default | Resolves actual location at query time |
| `toRealPath(NOFOLLOW_LINKS)` | Yes | Does not resolve links per option | Resolves real path under no-follow policy |

### 3.5. Why Can normalize Change Meaning When Links Exist?

Suppose:

~~~text
/allowed/
    shortcut -> /external/folder/
    report.txt
~~~

The path `/allowed/shortcut/../secret.txt` may be interpreted differently by the OS than the lexical path after collapsing `shortcut/..`. If `shortcut` is a symlink, traversing through it can alter where `..` resolves.

Thus, `normalize()` is only suitable for cleaning up name components; **it does not accurately simulate every real path resolution across symlinks**. Do not rely on `normalize` as the sole defense against path traversal.

## 4. Symbolic Links: A Name Pointing Elsewhere

### 4.1. What Is a Symbolic Link?

A symbolic link is a file system entry referencing a target path. When many APIs open or inspect a link path, the file system provider may follow the link and act on the target object.

A symlink can:

- Point to a file or directory.
- Point using an absolute or relative path.
- Point to a nonexistent target (*dangling/broken symlink*).
- Form link chains or cycles.

Support for creating and handling symbolic links depends on the file system, permissions, and OS. On some Windows configurations, creating symbolic links may require elevated privileges or specific system settings.

### 4.2. Creating a Symbolic Link

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class LinkExample {
    static void createLink(Path link, Path target) throws IOException {
        Files.createSymbolicLink(link, target);
    }
}
~~~

`link` is the path of the symlink entry to create; `target` is the target path stored inside the link. If `target` is a **relative** path, it is interpreted relative to the **directory containing the link**, not automatically relative to the process working directory.

`Files.createSymbolicLink` can fail if the link already exists, the provider does not support it, or the caller lacks permissions. Do not assume the example will succeed on every machine.

### 4.3. Detecting and Reading Link Targets

~~~java
Path link = Path.of("data", "latest");

if (Files.isSymbolicLink(link)) {
    Path storedTarget = Files.readSymbolicLink(link);
    System.out.println("Link target: " + storedTarget);
}
~~~

`Files.isSymbolicLink(link)` checks whether the named entry itself is a symlink. `Files.readSymbolicLink(link)` returns the **target path value stored in the link**, which is not necessarily normalized, absolute, or pointing to an existing file.

To resolve the actual accessible target, use `link.toRealPath()` when policy permits following links.

### 4.4. exists and isRegularFile Can Follow Links

~~~java
import static java.nio.file.LinkOption.NOFOLLOW_LINKS;

boolean targetExists = Files.exists(link);
boolean linkEntryExists = Files.exists(link, NOFOLLOW_LINKS);
boolean regularTarget = Files.isRegularFile(link);
boolean linkItselfRegular = Files.isRegularFile(link, NOFOLLOW_LINKS);
~~~

By default, checks such as `Files.exists` and `Files.isRegularFile` follow symbolic links where applicable. With `NOFOLLOW_LINKS`, they inspect the link entry rather than its target.

For example, when a symlink is broken:

- `Files.exists(link)` can be `false` because the target does not exist.
- `Files.exists(link, NOFOLLOW_LINKS)` can be `true` because the link entry itself exists.
- `Files.isSymbolicLink(link)` can be `true`.

Also note: `Files.exists` and `Files.notExists` are **not necessarily strict complements**. If existence cannot be determined due to I/O or permission errors, both may return `false`.

### 4.5. NOFOLLOW_LINKS Is Not Universal Across All APIs

`LinkOption.NOFOLLOW_LINKS` applies to methods with overloads or option sets supporting it. You cannot pass this option to a method that takes no options, such as `Files.readString(path)`.

To reject a symlink at the **final path component** when opening a byte channel, you can use:

~~~java
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Set;

class ChannelExample {
    static void inspect(Path file) throws java.io.IOException {
        try (SeekableByteChannel channel = Files.newByteChannel(
                file, Set.of(StandardOpenOption.READ,
                             LinkOption.NOFOLLOW_LINKS))) {
            System.out.println(channel.size());
        }
    }
}
~~~

Under the API contract, `NOFOLLOW_LINKS` in this call requests not following a symlink on the opened file entry; exact behavior depends on the provider. It **does not guarantee** that all parent directory components are safe if an attacker can alter them. Binding every component safely requires a more controlled traversal and open strategy.

## 5. Path Traversal: Validating User-Supplied Paths

### 5.1. Typical Scenario

Suppose an API may only read files in `/srv/app/uploads` while accepting names from an HTTP request:

~~~text
uploads/report.txt
uploads/2026/summary.txt
../../etc/passwd
/srv/app/secrets/credentials.txt
images/link-to-outside/private.txt
~~~

Two distinct risks:

1. `..` or absolute paths escaping the root directory by path name.
2. A path that **looks inside the root directory** yet contains a symlink pointing elsewhere.

Therefore, distinguish **lexical validation** from **actual target validation**.

### 5.2. Lexical Validation with Path.startsWith

Example validating a relative path:

~~~java
import java.nio.file.Path;

static Path resolveLexically(Path root, String userValue) {
    Path relative = Path.of(userValue);

    if (relative.isAbsolute()) {
        throw new IllegalArgumentException(
                "Absolute paths are not accepted");
    }

    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path candidate = normalizedRoot.resolve(relative).normalize();

    if (!candidate.startsWith(normalizedRoot)
            || candidate.equals(normalizedRoot)) {
        throw new IllegalArgumentException(
                "Path outside allowed directory");
    }

    return candidate;
}
~~~

`Path.startsWith(Path)` compares **path elements**, not character prefixes in a `String`. For instance, `/srv/app/uploads-copy` is not considered inside `/srv/app/uploads` merely due to sharing a string prefix.

Still, this pattern **is not a file system sandbox**. It only blocks certain syntactic escapes; symlinks inside `root` can still point outside. Furthermore, the file system can change after the check.

### 5.3. Checking the Real Path at Query Time

When the file already exists and policy allows following links as long as the resolved target stays inside the root directory:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path resolveExistingWithin(Path root, String userValue)
        throws IOException {

    Path trustedRoot = root.toRealPath();
    Path relative = Path.of(userValue);

    if (relative.isAbsolute()) {
        throw new IOException("Absolute path rejected");
    }

    Path lexical = trustedRoot.resolve(relative).normalize();
    if (lexical.equals(trustedRoot)
            || !lexical.startsWith(trustedRoot)) {
        throw new IOException("Lexical path escape rejected");
    }

    Path actual = lexical.toRealPath(); // follows links
    if (!actual.startsWith(trustedRoot)
            || !Files.isRegularFile(actual)) {
        throw new IOException("Resolved target is not an allowed file");
    }

    return actual;
}
~~~

This snippet:

- Anchors the root via `toRealPath()`.
- Rejects absolute input.
- Constrains the lexical path under the root.
- Resolves symlinks to the real file.
- Verifies that the real file remains under the root and is a regular file.

**Important limitation:** the `toRealPath` check, `isRegularFile` check, and subsequent `open/read` operation are **separate steps**. If an adversary can modify directories or symlinks, they can alter the file system between steps (*TOCTOU*). Thus, this example is suitable for **explaining principles and handling relatively trusted file sources**, not as a security guarantee against an adversary actively mutating the directory tree concurrently.

### 5.4. Time of Check to Time of Use (TOCTOU)

~~~text
T1: App checks /uploads/user.txt -> inside allowed area
T2: Attacker swaps an intermediate directory/link
T3: App opens /uploads/user.txt -> may reach a different target
~~~

This vulnerability arises when the checked object and the used object are no longer the same. Calling `Files.exists`, `Files.isSymbolicLink`, or `toRealPath` prior to opening **does not close** the race window if the file system is modified concurrently.

To protect against untrusted data in environments with active attackers, combine:

- File system/OS permissions preventing other users or processes from modifying sensitive directory trees.
- Opening files relative to a secure directory handle and validating each component where supported by the provider.
- Refusing to follow symlinks on disallowed components via the actual open options.
- Limiting data scope and privileges of the application's runtime account.
- Re-verifying assumptions about threat models and platform support.

### 5.5. SecureDirectoryStream Is an Advanced Tool

`SecureDirectoryStream<Path>` provides operations relative to an open directory stream to reduce races when paths change during access.

~~~java
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;

static void checkSupport(Path directory) throws java.io.IOException {
    try (DirectoryStream<Path> stream =
                 Files.newDirectoryStream(directory)) {
        if (stream instanceof SecureDirectoryStream<Path>) {
            System.out.println("SecureDirectoryStream supported");
        } else {
            System.out.println("SecureDirectoryStream unavailable");
        }
    }
}
~~~

`SecureDirectoryStream` enables operations such as `newDirectoryStream` and `newByteChannel` relative to a directory handle; the API supports `NOFOLLOW_LINKS` in corresponding operations.

**Not every file system provider supports** `SecureDirectoryStream`. An `instanceof` check only detects API availability; it **does not by itself implement** a traversal-safe reader. Using it safely with multi-component paths requires opening each subdirectory relative to its parent directory handle, enforcing policy at each step, and closing resources properly. Systems must explicitly define how to behave when a provider lacks support, rather than silently falling back to race-prone path opening.

## 6. Choosing File Reading APIs Based on Data Size

### 6.1. Convenience APIs for Reading Everything

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("notes.txt");

byte[] bytes = Files.readAllBytes(file);
String text = Files.readString(file, StandardCharsets.UTF_8);
~~~

Both are appropriate when **the file is known to be small** and fits memory budgets. `readAllBytes` returns all content in one array; `readString` decodes all content into a `String`.

They are **unsuitable** for files of unknown or potentially huge size. The `Files.readAllBytes` documentation explicitly notes it is intended for simple cases, not large files; allocating the array can trigger `OutOfMemoryError`.

`Files.readString(Path)` defaults to UTF-8. Decoding can throw `IOException` on invalid byte sequences for the specified charset; never assume a text file is valid UTF-8 just because its extension is `.txt`.

### 6.2. Why Is Files.size Not a Safe Limit by Itself?

~~~java
long size = Files.size(file);
if (size > MAX_BYTES) {
    throw new java.io.IOException("File too large");
}

byte[] data = Files.readAllBytes(file);
~~~

This is only an **early check**. `Files.size` reflects metadata at query time; file contents can change before or during `readAllBytes`. Size is also not a reliable representation for all special or virtual files.

To genuinely limit total bytes received, **count bytes while reading** and stop immediately when the budget is exceeded.

### 6.3. Streaming Reads with a Bounded Buffer

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static long countBytes(Path file) throws IOException {
    byte[] buffer = new byte[8192];
    long count = 0;

    try (InputStream in = Files.newInputStream(file)) {
        int n;
        while ((n = in.read(buffer)) != -1) {
            count += n;
        }
    }

    return count;
}
~~~

This reading approach avoids pulling the entire file into a single array. The temporary buffer is only around 8 KiB, yet the sample **does not yet** bound **total time** or **total bytes read**: if the data source never ends, the loop can run indefinitely. Add byte budgets, deadlines, or cancellation policies as required.

### 6.4. Limiting Actual Bytes Read

The example below returns at most `maxBytes` of data; if the file contains more than the limit, it throws `IOException` rather than continuing to accumulate in memory.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static byte[] readAtMost(Path file, int maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must not be negative");
    }

    byte[] buffer = new byte[8192];
    int total = 0;

    try (InputStream in = Files.newInputStream(file);
         ByteArrayOutputStream out = new ByteArrayOutputStream()) {

        int n;
        while ((n = in.read(buffer)) != -1) {
            if (n > maxBytes - total) {
                throw new IOException(
                        "File exceeds " + maxBytes + " bytes");
            }

            out.write(buffer, 0, n);
            total += n;
        }
        return out.toByteArray();
    }
}
~~~

`maxBytes - total` stays non-negative during valid execution because `total` is incremented only when data stays within budget. If `maxBytes=0`, an empty file succeeds while any single byte is rejected.

This ensures **accumulated bytes never exceed `maxBytes`**. However, `ByteArrayOutputStream` and `toByteArray()` can create extra buffers or copies; peak RAM is not strictly equal to `maxBytes`. Even so, memory stays bounded at `O(maxBytes)` and unbounded loading is prevented.

If you only need to compute a hash, verify a signature, or forward data, it is better to **process each chunk and discard it** rather than holding the full content in RAM.

## 7. Memory Limits Do Not Mean Time Limits

An application reading untrusted files typically needs independent budgets:

| Resource | Risk | How to control |
|---|---|---|
| Total data bytes | Huge file or abnormal data | Count bytes inside the read loop; stop when limit exceeded |
| Heap | `readAllBytes`, `readAllLines`, or collecting everything | Process by chunks; retain only what is needed |
| Length of each line | A single multi-GB line | Use a reader enforcing character/byte limits; `readLine` imposes no limit |
| Line count | Millions of lines | Stop after N lines; do not collect all |
| Time | Very slow reads or non-terminating special files | Deadlines/cancellation per architecture and data source |
| File descriptors | Forgetting to close streams/channels | `try`-with-resources |
| Directory tree depth | Deeply nested trees or symlink cycles | Bound `maxDepth`; avoid `FOLLOW_LINKS` unless needed |
| Entries in tree | Very wide directories | Count visited entries; stop traversal when exceeding threshold |
| Decompressed data | Zip bombs, small input expanding massively | Bound **post-decompression** data separately from source bytes |

No single `maxBytes` parameter solves all of these risks on its own. For user-uploaded files, combine size limits, content validation, timeouts, and runtime resource constraints.

## 8. Reading Text Line by Line: Conveniences and Pitfalls

### 8.1. BufferedReader

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void printFirstLines(Path path, int maxLines)
        throws IOException {

    if (maxLines < 0) {
        throw new IllegalArgumentException("maxLines must be nonnegative");
    }

    try (BufferedReader reader =
                 Files.newBufferedReader(path, StandardCharsets.UTF_8)) {

        for (int i = 0; i < maxLines; i++) {
            String line = reader.readLine();
            if (line == null) {
                break;
            }
            System.out.println(line);
        }
    }
}
~~~

`BufferedReader` works well when simply reading line by line. However, `readLine()` constructs a `String` containing the **entire line**. A file with a single enormous line can still consume vast memory even when `maxLines=1`.

For untrusted inputs, enforce a file/byte size limit first or use a parser that bounds per-line length while reading sequentially by character or byte.

### 8.2. Files.lines Is a Stream and Must Be Closed

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static void showLines(Path path) throws java.io.IOException {
    try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        lines.limit(20).forEach(System.out::println);
    }
}
~~~

`Files.lines` returns a stream of lines read lazily; it keeps holding the underlying file resource until closed. Use `try`-with-resources to guarantee resource release.

`limit(20)` bounds the **number of lines emitted**; it does not ensure each line is small, does not bound input bytes, and is not a timeout. Avoid pipelines like `Files.lines(path).toList()` on large files because all lines are retained in memory.

### 8.3. Charset and Malformed Data

For text, choose an explicit charset:

~~~java
String text = Files.readString(path, StandardCharsets.UTF_8);
~~~

`Files.readString` is a convenience for small files. To strictly validate UTF-8 content when using a byte-bounded reader, decode with `CharsetDecoder` and `CodingErrorAction.REPORT` to catch invalid byte sequences instead of letting defaults substitute replacement characters.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeStrictUtf8(byte[] bytes)
        throws java.nio.charset.CharacterCodingException {

    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
~~~

Distinguish byte limits (storage size) from Unicode character / code point limits. A single character can take multiple UTF-8 bytes; some Unicode characters are represented by two UTF-16 code units in Java. Bounding by bytes is not identical to bounding by user-perceived character count.

## 9. Directory Traversal: Depth, Entry Count, and Symbolic Links

### 9.1. Files.list Lists One Level Only

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static void printEntries(Path dir) throws IOException {
    try (Stream<Path> entries = Files.list(dir)) {
        entries.limit(100).forEach(System.out::println);
    }
}
~~~

`Files.list` returns a stream of entries in the directory without descending into subdirectories. The stream must be closed. When traversal hits an I/O error after the stream opens, stream APIs may wrap `IOException` in `UncheckedIOException`; account for that error path during traversal.

### 9.2. Files.walk Has maxDepth

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static void scanShallow(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root, 2)) {
        paths.limit(200).forEach(System.out::println);
    }
}
~~~

`maxDepth` bounds search depth. `limit(200)` bounds the number of elements processed by the consumer in the pipeline; it does not replace timeouts or internal filesystem provider limits.

By default, `Files.walk` **does not follow symbolic links**. If `FileVisitOption.FOLLOW_LINKS` is specified, following links can escape `root` or hit cycles. Do not enable `FOLLOW_LINKS` unless the feature genuinely requires it.

### 9.3. FileVisitor for Finer Stopping Control

When you need control over total visited entries, depth, file types, and visited branches, `Files.walkFileTree` with `SimpleFileVisitor`/`FileVisitResult` is usually clearer.

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

static int countUpTo(Path root, int maxEntries)
        throws IOException {

    if (maxEntries < 0) {
        throw new IllegalArgumentException("maxEntries must be >= 0");
    }

    final int[] count = {0};

    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult preVisitDirectory(
                Path dir, BasicFileAttributes attrs) {

            if (count[0] >= maxEntries) {
                return FileVisitResult.TERMINATE;
            }
            count[0]++;
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) {

            if (count[0] >= maxEntries) {
                return FileVisitResult.TERMINATE;
            }
            count[0]++;
            return FileVisitResult.CONTINUE;
        }
    });

    return count[0];
}
~~~

This example illustrates stopping after an entry threshold (counting directories as well); `FileVisitor` still needs an appropriate error-handling policy and a depth limit if inputs can be deeply nested. To limit depth, use the `walkFileTree(start, options, maxDepth, visitor)` overload.

When `FOLLOW_LINKS` is enabled, a symbolic link cycle can be reported via `FileSystemLoopException` during traversal. Define how `visitFileFailed` handles it rather than ignoring all errors.

## 10. Complete Example: Reading a Byte-Bounded UTF-8 File

The following snippet is a standalone console application that can be saved as `BoundedFileReaderDemo.java`. It:

1. Accepts a root directory and a caller-supplied **relative** path.
2. Lexically checks that the path does not escape the root directory.
3. Resolves the real path and verifies the actual location at check time.
4. Verifies the target is a regular file.
5. Reads chunk by chunk and rejects files exceeding **1 MiB**.
6. Decodes UTF-8 in strict error-reporting mode on invalid data.
7. Closes `InputStream` via `try`-with-resources.

> **Security scope:** this example illustrates path validation and resource bounds, **not** a sandbox against an adversary mutating symlinks/directories concurrently. If an attacker can alter the directory tree during access, use directory-handle-safe opening and OS permissions as discussed in Section 5.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class BoundedFileReaderDemo {

    private static final int MAX_BYTES = 1024 * 1024;

    private static Path resolveAllowedFile(Path root, String supplied)
            throws IOException {

        Path realRoot = root.toRealPath();
        Path relative = Path.of(supplied);

        if (relative.isAbsolute()) {
            throw new IOException("Absolute path is not allowed");
        }

        Path lexical = realRoot.resolve(relative).normalize();
        if (lexical.equals(realRoot)
                || !lexical.startsWith(realRoot)) {
            throw new IOException("Path escapes allowed directory");
        }

        Path realFile = lexical.toRealPath(); // follows symbolic links

        if (!realFile.startsWith(realRoot)
                || !Files.isRegularFile(realFile)) {
            throw new IOException("Resolved file is outside allowed area"
                    + " or is not regular");
        }

        // TOCTOU caution: the file may change after these checks.
        return realFile;
    }

    private static byte[] readAtMost(Path path, int maxBytes)
            throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes < 0");
        }

        byte[] buffer = new byte[8192];
        int total = 0;

        try (InputStream input = Files.newInputStream(path);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {

            int n;
            while ((n = input.read(buffer)) != -1) {
                if (n > maxBytes - total) {
                    throw new IOException("File size exceeds limit");
                }

                output.write(buffer, 0, n);
                total += n;
            }
            return output.toByteArray();
        }
    }

    private static String decodeStrictUtf8(byte[] bytes)
            throws java.nio.charset.CharacterCodingException {

        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            System.err.println("Usage: java BoundedFileReaderDemo"
                    + " <root-directory> <relative-file>");
            return;
        }

        Path root = Path.of(args[0]);
        Path allowedFile = resolveAllowedFile(root, args[1]);
        byte[] data = readAtMost(allowedFile, MAX_BYTES);
        String text = decodeStrictUtf8(data);

        // Do not log arbitrary file contents.
        System.out.println("UTF-8 chars read: " + text.length());
        System.out.println("Bytes read: " + data.length);
    }
}
~~~

Compile and run on a system with a suitable JDK:

~~~bash
javac BoundedFileReaderDemo.java
java BoundedFileReaderDemo /srv/app/data reports/summary.txt
~~~

The command example uses Unix-style path syntax. On Windows, replace `/srv/app/data` with your system's directory path.

**Limitations to keep in mind:** the example uses `ByteArrayOutputStream`, so memory still scales with the 1 MiB limit (plus extra copies and the `String`); it sets no deadline; and opening via `Files.newInputStream` still leaves a TOCTOU window after the validation steps. For truly security-critical tasks, design the trust model and file-opening strategy around your specific file system.

## 11. Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| `Path.of(...)` checks whether the file exists | It only creates a path without accessing file contents |
| `normalize` resolves symbolic links | `normalize` handles path syntax only |
| `toAbsolutePath` is the same as `toRealPath` | Absolute paths do not prove existence; real path accesses the file system |
| `path.startsWith(root)` is a completely safe sandbox | It is a lexical check; symlinks and TOCTOU remain risks |
| `String.startsWith(rootString)` prevents path traversal | String prefixes can match sibling directory names; use `Path.startsWith` with an appropriate root |
| `Files.exists(path) == false` proves the file is absent | Existence may be unknown due to I/O or permission errors |
| `Files.isSymbolicLink(path) == false` guarantees no parent symlinks | It checks only the named entry, not the whole parent chain |
| `NOFOLLOW_LINKS` works with every Files method | Only APIs accepting the option support it |
| `toRealPath` followed by `readString` eliminates races | The file system can change between check and open |
| `Files.size` before `readAllBytes` is a hard bound | Size can change; count actual bytes read |
| `readAllLines` and `readAllBytes` suit any file | They load data into memory and are unsuitable for very large files |
| `Files.lines(...).limit(5)` limits each line's size | It limits only the number of lines processed |
| `Files.lines` closes automatically when `forEach` finishes | Close the stream with `try`-with-resources |
| `Files.walk(root, 2)` guarantees few elements | It bounds depth, not the number of entries in the tree |
| `FOLLOW_LINKS` is always safe when traversing trees | It can leave root or encounter link cycles |
| `ByteArrayOutputStream` with maxBytes uses exactly maxBytes RAM | Extra allocations/copies can occur; treat memory as proportional to the bound |

## 12. Practical File-Reading API Design Checklist

Before shipping a file-reading feature:

1. **Path scope:** which root is trusted, and may callers supply only filenames or also absolute paths?
2. **Syntax parsing:** handle `InvalidPathException` and reject absolute paths when only relative ones are allowed.
3. **Component validation:** use `Path.resolve` and `Path.normalize` for lexical checks, never string-prefix comparisons.
4. **Symlink policy:** are links permitted or forbidden? Inspect the link or the target? Do open APIs support `NOFOLLOW_LINKS`?
5. **Threat model:** could another party swap a symlink or directory between check and open? If yes, use directory-handle techniques and OS permissions.
6. **Volume:** bound actual bytes read rather than relying solely on `Files.size`.
7. **Content type:** binary or UTF-8? What is the policy for invalid bytes?
8. **Memory:** is reading the entire file truly necessary, or can you process in chunks?
9. **Time bounds:** could reading block forever on special sources or run abnormally slowly?
10. **Directory traversal:** limit depth, entry count, and `FOLLOW_LINKS` policy.
11. **Cleanup:** close `InputStream`, `Channel`, `DirectoryStream`, and streams returned by `Files.lines`/`walk`/`list`.
12. **Error handling:** distinguish not-found, access denied, size limit exceeded, malformed UTF-8, and concurrent file system changes.
13. **Testing:** cover empty files, exact-threshold files, one-byte-over-threshold files, very long single lines, broken symlinks, symlinks escaping root, and files changing mid-read.
14. **Operations:** restrict service account privileges and monitor file descriptor counts, I/O duration, and RAM usage.

## 13. Self-Check Questions

1. Does `Path.of("a/b")` check whether the file exists?
2. Why is `normalize()` insufficient for checking a path that involves symbolic links?
3. When does `toRealPath()` throw `IOException`?
4. What is the difference between `Files.exists(path)` and `Files.exists(path, NOFOLLOW_LINKS)` on a broken symlink?
5. Does `Files.readSymbolicLink` always return a normalized absolute target path?
6. Why might `base.resolve(userInput)` not lie inside `base`?
7. Compare `Path.startsWith(Path)` and `String.startsWith(String)` when validating a root directory.
8. Can path traversal happen even when the path string contains no `..`?
9. Why does calling `toRealPath` before opening a file still leave a TOCTOU window?
10. Which scenarios does `SecureDirectoryStream` help with, and why can't you assume it is always available?
11. Why is `Files.size` not a hard bound if a file can change?
12. What happens if a huge file is passed to `Files.readAllBytes`?
13. Does `Files.lines(path).limit(10)` prevent a single line hundreds of MBs long?
14. Why is `try`-with-resources needed for `Files.walk` and `Files.lines`?
15. Which two distinct problems do `maxDepth` and `maxEntries` address?
16. What does `BoundedFileReaderDemo` bound, and what does it **not** guarantee?

## 14. Official Java SE 27 References

- [Java SE 27 API — Path](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html): creating, combining, simplifying, converting to absolute/real paths, and comparing path components.
- [Java SE 27 API — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): inspecting files, symbolic links, opening files, `readString`, `readAllBytes`, `lines`, `list`, `walk`, and `walkFileTree`.
- [Java SE 27 API — LinkOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/LinkOption.html): semantics of `NOFOLLOW_LINKS`.
- [Java SE 27 API — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-handle-relative operations to reduce races in supported scenarios.
- [Java SE 27 API — FileVisitor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileVisitor.html): controlled tree traversal and error handling.
- [Java SE 27 API — FileVisitOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileVisitOption.html): the `FOLLOW_LINKS` option.
- [Java SE 27 API — InputStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/InputStream.html): sequential byte reading and stream lifecycle management.
- [Java SE 27 API — BufferedReader](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/BufferedReader.html): reading text line by line.
- [Java SE 27 API — CharsetDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html): controlling text decoding error handling.
- [Java SE 27 API — ByteArrayOutputStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ByteArrayOutputStream.html): accumulating bytes in memory with reasonable bounds.
