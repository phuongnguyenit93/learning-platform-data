# FileSystem and ZIP in Java: Creating, Reading, and Updating Entries in a ZIP Archive

## 1. Lesson Objectives

A Java application may need to create `report.zip`, place documents and images inside it, reopen it to read contents, update a configuration file, or rename or delete an outdated entry. Using `java.util.zip.ZipOutputStream`, the application processes entries as a stream; when you want to modify arbitrary entries inside an existing archive, that approach requires manually rewriting the ZIP archive.

Since Java 7, NIO.2 offers another way: treating a **ZIP file as a file system (`FileSystem`)** through the ZIP file system provider (`ZipFS`). In modern JDKs, the `jdk.zipfs` module supplies this implementation. Once a ZIP archive is mounted as a `FileSystem`, you can use current standard APIs:

- `FileSystems.newFileSystem(...)`: open or create a ZIP filesystem.
- `FileSystem.getPath(...)`: obtain a path **inside** the archive.
- `Files.createDirectories(...)`: create directory paths inside the archive.
- `Files.writeString(...)`, `Files.write(...)`: add new entries or update existing ones.
- `Files.readString(...)`, `Files.newInputStream(...)`: read entries.
- `Files.list(...)`, `Files.walk(...)`: list archive contents.
- `Files.copy(...)`: transfer data from regular files into the ZIP and vice versa.
- `Files.move(...)`: rename or move an entry inside the ZIP.
- `Files.delete(...)`: delete an entry.
- `FileSystem.close()`: release the ZIP filesystem and finalize writing per the provider.

**This technique remains valid on Java 17+**; it is neither a removed API nor something you must always replace with a third-party library. However, there are important caveats: a `Path` inside a ZIP differs from a host `Path`, an archive update is **not automatically atomic**, closing the `FileSystem` is essential, and **an untrusted ZIP must never be extracted blindly** to the real filesystem.

In this lesson, a standalone Java example creates an isolated temporary workspace, creates an archive, adds text and binary files, updates, renames, and deletes entries, copies data in both directions, reopens the ZIP, and verifies it using `java.util.zip.ZipFile`. The program was compiled/run with `javac` and `java` on JDK 17+.

## 2. Understanding Three Path Layers: Outer ZIP File, ZIP `FileSystem`, and Entry Inside ZIP

A ZIP archive is a file on the machine's filesystem that also contains an **entry structure**. Separate three objects:

```text
Regular filesystem (file:)
└── /workspace/lesson.zip     ← Outer Path, holding the entire archive
              |
              | FileSystems.newFileSystem("jar:file:...", env)
              v
       ZIP FileSystem (jar:)
       /
       ├── docs/
       │   ├── readme.txt     ← Path inside ZIP
       │   └── notes.txt
       └── assets/
           └── payload.bin    ← Path inside ZIP
```

- **`archivePath`**: path to the outer `lesson.zip` file, managed by the regular filesystem.
- **`zipFs`**: the `FileSystem` object representing the **contents** of the opened ZIP file.
- **`zipFs.getPath("/docs/readme.txt")`**: entry path **inside the ZIP**; not the `/docs/readme.txt` file on the machine.

Illustrative code:

```java
Path archivePath = Path.of("lesson.zip").toAbsolutePath();
URI uri = URI.create("jar:" + archivePath.toUri());

try (FileSystem zipFs =
        FileSystems.newFileSystem(uri, Map.of("create", "true"))) {

    Path internalFile = zipFs.getPath("/docs/readme.txt");
    // internalFile belongs to the ZIP filesystem, not the host filesystem.
}
```

This is **illustrative code inside a method** declaring `throws IOException`; import `java.net.URI`, `java.nio.file.*`, and `java.util.Map`.

### 2.1. Why Does the URI Start with `jar:` When the File Ends in `.zip`?

The `jdk.zipfs` module defines the `jar` URI scheme for the ZIP filesystem. `jar` is the **provider's scheme name**; it does not mean the file must be a class-containing JAR. ZipFS works with ZIP or JAR archives subject to provider limits.

A typical URI:

```text
jar:file:///workspace/lesson.zip
```

Host paths may contain spaces or Unicode characters. Use `archivePath.toUri()` to build a valid file URI rather than concatenating `"jar:file:" + archivePath.toString()`, which can cause separator and escaping errors across Windows/Linux.

### 2.2. Do Not Use `Path.of("/docs/readme.txt")` for a ZIP Entry

`Path.of(...)` uses the default filesystem provider, whereas `zipFs.getPath(...)` returns a path belonging to the ZIP filesystem. Two paths may display identically yet **belong to two different providers**.

```java
Path inHost = Path.of("/docs/readme.txt");
Path inZip  = zipFs.getPath("/docs/readme.txt");
```

To read a ZIP entry, call `Files.readString(inZip)`. To read a local machine file, call `Files.readString(inHost)`. Never confuse these two paths.

Some operations mixing paths from different providers work intentionally (such as `Files.copy(hostPath, zipPath)`); however, not every provider-specific operation accepts mixed-provider paths, and comparisons/`relativize` calls can throw `ProviderMismatchException`.

## 3. Creating a New ZIP Archive with `FileSystems.newFileSystem`

### 3.1. Creating a Non-Existent ZIP File

The official `jdk.zipfs` approach opens a `FileSystem` with a URI and environment map:

```java
Path archive = Path.of("lesson.zip").toAbsolutePath();
URI jarUri = URI.create("jar:" + archive.toUri());

try (FileSystem zip = FileSystems.newFileSystem(
        jarUri,
        Map.of("create", "true"))) {

    // Create entries inside zip.
}
```

`Map.of("create", "true")` is a **ZIP provider property** requesting creation of a ZIP/JAR **if the archive does not yet exist**. It is not a universal option for every `FileSystemProvider`.

**Notes:**

- The outer parent directory of `lesson.zip` must exist and the app must have write permission.
- `create=true` does not wipe an existing archive. If opening an existing archive, understand you are accessing an existing store.
- `FileSystems.newFileSystem` can throw `IOException`, `ProviderNotFoundException`, `FileSystemAlreadyExistsException`, or other errors depending on the case.
- Use `try-with-resources` to **close the ZIP filesystem**. Do not leave a ZIP filesystem open longer than necessary.
- If the app requires **never touching an old archive**, generate a unique archive name and verify ownership rather than relying solely on the `create` flag.

### 3.2. When the ZIP Provider Is Unavailable

In a full JDK distribution, `jdk.zipfs` is normally present. In a custom Java runtime built with `jlink` or an environment stripped of modules, the `jar` provider may be absent.

If the provider is not supplied, `FileSystems.newFileSystem(jarUri, ...)` can throw `ProviderNotFoundException`. Check the actual runtime rather than assuming every custom JRE includes the ZIP provider.

An application release can declare/bundle the needed module in its build configuration if it genuinely relies on the ZIP FileSystem.

## 4. Creating Directories and Writing Text Entries

### 4.1. Root Path Inside a ZIP

```java
Path root = zip.getPath("/");
Path docs = zip.getPath("/docs");
Path readme = zip.getPath("/docs/readme.txt");
```

In a ZIP filesystem, `/` represents the root and entry hierarchy. These are **ZIP provider paths**, not instructions to create `/docs` on the host.

### 4.2. Creating Directories

```java
Files.createDirectories(zip.getPath("/docs"));
Files.createDirectories(zip.getPath("/assets"));
```

`Files.createDirectories` creates missing directory entries along the path. If an entry already exists as a regular file or the provider disallows creation, the operation can throw `IOException`.

When updating a nested entry like `/reports/2026/november/summary.txt`, create its parent directory path first:

```java
Path entry = zip.getPath(
        "/reports/2026/november/summary.txt");

Files.createDirectories(entry.getParent());
```

Do not assume `Files.writeString(entry, ...)` automatically creates missing parent directories: file-writing APIs do not replace `createDirectories`.

### 4.3. Adding a New Text File

```java
Path entry = zip.getPath("/docs/readme.txt");

Files.writeString(
        entry,
        "Xin chào ZIP!\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE);
```

This is illustrative; import `java.nio.charset.StandardCharsets` and `java.nio.file.StandardOpenOption`.

`CREATE_NEW` requires creating a new entry; if an entry with the same name exists, the operation normally throws `FileAlreadyExistsException` instead of silently overwriting. This is appropriate when business rules forbid losing existing data.

With `Files.writeString(path, text, charset)` without options, the method uses default open options that create the file if missing, write, and **truncate existing content** if the file exists. Therefore, do not omit options when the intent is "create-only."

### 4.4. Writing Binary Bytes

```java
Path binary = zip.getPath("/assets/image.bin");
Files.write(binary, new byte[]{1, 2, 3, 4});
```

Never pass images/videos/PDFs through `String` to store them in a ZIP. Binary data must be written via `byte[]`, streams, or `Files.copy`.

For large files, use `Files.copy(hostFile, zipEntry)` or streams to avoid `Files.readAllBytes` loading the entire file into RAM.

## 5. Reading Entries from a ZIP

### 5.1. Reading Text with `Files.readString`

```java
Path readme = zip.getPath("/docs/readme.txt");

String text = Files.readString(
        readme, StandardCharsets.UTF_8);
```

`Files.readString` has existed since Java 11. It reads the **text content of an entry** using the specified charset—not the mechanism for decoding **entry names** inside the ZIP file (which is a separate layer).

Only read entries **sized appropriately for memory** with `readString`. For large files, prefer `Files.newBufferedReader` or `Files.newInputStream` inside `try-with-resources`.

### 5.2. Reading Binary Data and Streams

```java
Path payload = zip.getPath("/assets/payload.bin");

try (InputStream in = Files.newInputStream(payload)) {
    // Read in chunks and process data.
}
```

This is illustrative inside a method declaring `throws IOException`; import `java.io.InputStream`.

If the file is small:

```java
byte[] data = Files.readAllBytes(payload);
```

However, never use `readAllBytes` on an archive supplied by someone else without checking decompression limits or logical length: a ZIP can be tiny when compressed yet expand into a massive data block.

### 5.3. Checking Whether an Entry Exists

```java
boolean exists = Files.exists(
        zip.getPath("/docs/readme.txt"));

boolean regular = Files.isRegularFile(
        zip.getPath("/docs/readme.txt"));
```

Both calls return status **at the time of the check**, with no guarantee the entry remains unchanged when read next if another actor modifies the archive. In concurrent apps, manage ownership/serialization of the ZIP filesystem and handle errors directly on the read operation.

### 5.4. Reading an Existing Archive

If the ZIP already exists and you are **only opening it**, use an empty environment:

```java
Path archive = Path.of("lesson.zip").toAbsolutePath();
URI uri = URI.create("jar:" + archive.toUri());

try (FileSystem zip =
        FileSystems.newFileSystem(uri, Map.of())) {

    Path entry = zip.getPath("/docs/readme.txt");
    String text = Files.readString(
            entry, StandardCharsets.UTF_8);
    System.out.println(text);
}
```

Without `create=true`, the provider is not asked to create a missing archive. If the archive does not exist or is not a valid ZIP, the operation fails rather than returning an empty ZIP.

**Distinguish permissions:** a non-writable environment may still allow reading a ZIP depending on provider, file permissions, and filesystem. Do not treat `create=true` as a read-only flag; it only controls **creating a missing archive**.

## 6. Listing and Walking All Entries

### 6.1. Listing Direct Entries with `Files.list`

```java
Path docs = zip.getPath("/docs");

try (Stream<Path> stream = Files.list(docs)) {
    stream
        .map(p -> p.getFileName().toString())
        .sorted()
        .forEach(System.out::println);
}
```

Import `java.util.stream.Stream`.

`Files.list` reads only **direct entries** in the directory, without recursing. `Stream<Path>` can hold resources and should be closed with `try-with-resources`.

### 6.2. Walking Everything with `Files.walk`

```java
Path root = zip.getPath("/");

try (Stream<Path> walk = Files.walk(root)) {
    walk.filter(Files::isRegularFile)
        .map(p -> root.relativize(p).toString())
        .sorted()
        .forEach(System.out::println);
}
```

Example output from the practice exercise:

```text
assets/payload.bin
docs/readme.txt
```

`Files.walk` traverses directory entries and files inside the ZIP. `filter(Files::isRegularFile)` keeps only regular files. `sorted()` ensures deterministic output since provider iteration order should not be assumed.

**Do not confuse "path names inside the ZIP" with paths on the outside machine.** An entry named `docs/readme.txt` is still data inside `lesson.zip`; `root.relativize(p)` simply returns a **ZIP-internal** relative path.

### 6.3. Applying Glob/Regex in a ZIP Filesystem

`PathMatcher` also makes sense on ZIP `Path`s:

```java
PathMatcher textNames =
        zip.getPathMatcher("glob:*.txt");

try (Stream<Path> walk = Files.walk(zip.getPath("/"))) {
    walk.filter(Files::isRegularFile)
        .filter(p -> textNames.matches(p.getFileName()))
        .forEach(System.out::println);
}
```

This example filters only the **final name**. Matching `glob:*.txt` directly against a multi-segment path `/docs/readme.txt` may not behave as expected because `*` does not cross separators. To match full paths, define the appropriate pattern and understand ZIP provider semantics.

## 7. Updating the Contents of an Existing Entry

### 7.1. Overwriting Contents with `TRUNCATE_EXISTING`

```java
Path readme = zip.getPath("/docs/readme.txt");

Files.writeString(
        readme,
        "Phiên bản mới\n",
        StandardCharsets.UTF_8,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE);
```

`TRUNCATE_EXISTING` clears previous contents when opened for writing, then writes the new content. If you want to **update only an already-existing entry**, do not pass `CREATE` or `CREATE_NEW` here; when the entry does not exist, the operation fails.

**Do not confuse updating an entry with appending to the outer ZIP:** `Files.writeString` operates on a `Path` inside the ZIP filesystem; the ZIP provider is responsible for reorganizing archive data. It does not simply append raw bytes to the end of `lesson.zip`.

### 7.2. Adding Instead of Updating

To prevent overwriting:

```java
Files.writeString(
        zip.getPath("/docs/new-note.txt"),
        "Tệp mới",
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE);
```

If the entry already exists, the operation fails and the application can inform the user properly. Avoid using `CREATE_NEW` when an in-place update is intended.

### 7.3. Syntax Notes for `CREATE`, `CREATE_NEW`, and `TRUNCATE_EXISTING`

| Open Option | Common Meaning | Use Case |
| --- | --- | --- |
| `CREATE_NEW` | Create only if entry does not exist | Avoid overwriting existing files |
| `CREATE` | Create if missing; do not require new | Policy-based upsert |
| `TRUNCATE_EXISTING` | Truncate existing file when opened for write | Replace contents completely |
| `WRITE` | Open for write access | Combined with create/update options |
| `APPEND` | Append to end when provider supports it | Intentional data appending |

Do not assume every combination of open options is supported on every filesystem provider. For ZIPs, a clear pattern for "replace content" is `WRITE + TRUNCATE_EXISTING`, and for "create new without touching existing" is `CREATE_NEW + WRITE`.

### 7.4. Re-reading While the ZIP Is Still Open

```java
String updated =
        Files.readString(readme, StandardCharsets.UTF_8);
```

Re-reading confirms the content in the currently open filesystem's view. However, checking after **`close` then `reopen`** is even more valuable because it confirms the archive persists on disk in a readable ZIP format after ending the session.

## 8. Renaming, Moving, Deleting, and Copying Entries

### 8.1. Renaming an Entry Within the Same ZIP

```java
Path oldName = zip.getPath("/docs/notes.txt");
Path newName = zip.getPath("/docs/renamed.txt");

Files.move(oldName, newName);
```

`Files.move` operates through the path's filesystem provider. If the target exists, the provider may reject the move to avoid overwriting unless other options/contracts are requested and supported.

Renaming is not done by modifying `Path.toString()` or editing raw archive header bytes; use the `Files.move` API.

### 8.2. Deleting an Entry

```java
Files.delete(zip.getPath("/docs/renamed.txt"));
```

`Files.delete` throws an error if the entry does not exist or cannot be deleted. `Files.deleteIfExists` returns a boolean if the entry is missing. Choose clearly between "delete must succeed" and "delete if present."

**Deleting a non-empty directory** is generally invalid with `Files.delete`; if business logic genuinely needs to delete a directory tree inside a ZIP, delete children before parents (for example, `Files.walkFileTree` with `postVisitDirectory`). Never apply recursive deletion routines from a practice exercise to user-supplied paths without verifying ownership.

### 8.3. Copying from Host Into ZIP

```java
Path hostFile = Path.of("assets", "logo.png");
Path zipFile = zip.getPath("/assets/logo.png");

Files.copy(hostFile, zipFile);
```

Preconditions: source file exists, `/assets` directory exists, destination entry does not exist unless overwriting is chosen.

This is a case where **`Files.copy` supports source and target from different providers**. The API coordinates reading/writing automatically; there is no need to call `Files.readAllBytes(hostFile)` for large files.

### 8.4. Copying from ZIP Out to Host

```java
Path zipFile = zip.getPath("/assets/logo.png");
Path destination = Path.of("exported-logo.png");

Files.copy(zipFile, destination);
```

**Warning:** When `destination` is built from an **untrusted** entry name, you must validate path traversal and symlink policy before creating host files. This is the source of **Zip Slip** vulnerabilities in naive extractors.

For apps reading archives from unknown origins, never blindly run `dest.resolve(entryName)`.

### 8.5. `REPLACE_EXISTING` Is a Destructive Option

```java
Files.copy(
        hostFile,
        zipFile,
        StandardCopyOption.REPLACE_EXISTING);
```

This option permits replacing an existing destination entry when supported by the provider. Use it only when allowed by business rules and paired with error recovery; do not add `REPLACE_EXISTING` to every copy out of habit.

**Similarly, do not assume moving a ZIP entry is atomic.** `Files.move(..., ATOMIC_MOVE)` may throw `AtomicMoveNotSupportedException` depending on the provider and storage conditions.

## 9. `close()`, Committing, and Re-readability of a ZIP Archive

### 9.1. Why Is `try-with-resources` a Mandatory Part of the Example?

A `FileSystem` created by `newFileSystem` is a closeable resource:

```java
try (FileSystem zip =
        FileSystems.newFileSystem(uri, Map.of("create", "true"))) {
    // Add, edit, and delete entries.
}
// The ZIP filesystem is closed here.
```

With the ZIP provider, changes are managed by the provider and the archive may be **updated/rewritten when closing the ZIP filesystem**. Thus, to confirm that results are persisted in the outer ZIP file:

1. Close all open entry read/write streams.
2. Close the `FileSystem` via `try-with-resources`.
3. Reopen the archive with `FileSystems.newFileSystem(uri, Map.of())` or `ZipFile`.
4. Read and inspect the contents to verify.

Do not hold onto a ZIP `Path` and continue calling `Files.readString` after closing: it may throw `ClosedFileSystemException`.

### 9.2. `close` Does Not Mean an Atomic Transaction

Even if every statement inside `try` succeeds, the Java API does not promise the entire archive updates **all-or-nothing** upon process kill, disk full, power loss, or provider failure. When replacing a critical ZIP in production, use a **temporary archive** owned by the application:

```text
current primary archive
        |
Read/copy data into new staging.zip
        |
Update entries in staging.zip
        |
Close ZipFS and verify staging.zip
        |
Publish staging.zip per filesystem contract
        |
Clean up staging on failure
```

If atomic publishing is required, you can attempt `Files.move(staging, destination, ATOMIC_MOVE)` when source and target share the same file store and the provider supports it. The API can throw `AtomicMoveNotSupportedException`; do not silently fall back to a non-atomic move if business requirements prohibit it.

**Do not assume that finishing `Files.writeString` on one entry means the outer archive is guaranteed durable.** Clearly distinguish flushing/closing, re-readability, atomicity, and durability as separate guarantee levels.

### 9.3. Opening the Same Archive Multiple Times

If the same ZIP filesystem URI is already mounted, calling `FileSystems.newFileSystem(uri, ...)` again **may throw `FileSystemAlreadyExistsException`**.

If multiple parts of an app share one ZIP filesystem, manage **ownership**: who creates it, who may close it, and which threads are processing entries. Do not call `FileSystems.getFileSystem(uri)` and unilaterally close an object another subsystem is still using.

In the complete example, only **one ZIP filesystem is open at a time**. The program closes the first session before reopening to verify contents.

## 10. Differences Between ZipFS and `java.util.zip`

Java has two active API families:

### 10.1. `ZipFile`, `ZipInputStream`, `ZipOutputStream`

- `java.util.zip.ZipFile`: opens an existing ZIP archive and reads entries via `ZipEntry`/streams; suited for **primarily reading** and working directly with the ZIP format.
- `ZipInputStream`: reads ZIP entries sequentially from a stream; suited for streaming workflows and input streams.
- `ZipOutputStream`: writes entries one by one into an archive being created; suited when **creating a ZIP from scratch** sequentially.

These APIs are **not deprecated** and remain appropriate. Do not convert all code to ZipFS if you only need to write a new archive sequentially.

### 10.2. `ZipFS`

ZipFS fits when you want a **path-oriented API**:

- List directories structurally.
- Create directories and files via `Path`.
- Read/modify entries by name.
- Copy/move/delete entries.
- Reuse `Files.walk`, `Files.readString`, `Files.copy`, `PathMatcher`.

This convenience comes with costs: you must manage the ZIP filesystem lifecycle and understand the archive may be rewritten; not every file store/attribute view matches the default filesystem.

### 10.3. Do Not Edit the Same Archive Concurrently via Multiple Independent APIs

An application should not simultaneously open a ZIP through ZipFS for **writing** and modify the same archive file on the host through another tool without synchronization. Handles/mappings can observe inconsistent states, and one side's changes risk overwriting or breaking the other.

The lesson example uses `ZipFile` **after ZipFS has closed**, solely to verify the standard archive contains the expected entries.

## 11. What Options Does the `jdk.zipfs` Provider Have?

The `jdk.zipfs` module in Java SE 17 documents environment map properties. Key properties include:

| Property | Type/Values | Effect |
| --- | --- | --- |
| `create` | String or boolean `true`/`false` | Create ZIP/JAR if absent |
| `encoding` | Charset name, defaults to `UTF-8` | Decode/encode **entry names** |
| `compressionMethod` | `DEFLATED` or `STORED` | Choose compression for written entries |
| `enablePosixFileAttributes` | `true`/`false` | Enable provider POSIX view support |
| `releaseVersion` | Java version or `runtime` | Entry selection in **multi-release JARs** |

Example:

```java
Map<String, String> options = Map.of(
        "create", "true",
        "encoding", "UTF-8",
        "compressionMethod", "DEFLATED");

try (FileSystem zip = FileSystems.newFileSystem(uri, options)) {
    // Add entries.
}
```

Per provider docs, `compressionMethod` defaults to `DEFLATED`; `STORED` keeps entries uncompressed. Invalid values can cause the factory to throw `IllegalArgumentException`.

**Note:** `encoding` applies to **entry names** inside the ZIP, and does not automatically determine the charset of `notes.txt`'s contents. Text contents must be read/written with their own charset, such as `StandardCharsets.UTF_8`. For legacy ZIPs with non-UTF-8 entry names, define an explicit policy and test against the real provider; do not alter charsets to "fix" binary content.

### 11.1. Attribute Views and POSIX Permissions

The ZIP provider supports an attribute view named `zip`, in which `zip:permissions` can exist. Java 17 ZipFS can also support `PosixFileAttributeView` when the `enablePosixFileAttributes` property is enabled.

However, **do not infer that a ZIP enforces POSIX access permissions** like a host filesystem. Documentation states ZipFS does not enforce permissions stored in entries; owner/group in the provider's POSIX view have their own storage limits.

If business rules require preserving ACLs, executable bits, owners, timestamps, or symlinks, check the exact ZIP format, provider, and truly supported attribute views, then verify with target tools/OSes. Do not assume `Files.copy(..., COPY_ATTRIBUTES)` guarantees full metadata preservation across providers.

### 11.2. Multi-Release JARs Are a Specialized Case

`releaseVersion` controls how ZipFS resolves entries in a **multi-release JAR**, not a feature needed to create or modify an ordinary data ZIP. Do not set it unless actually working with multi-release JARs and understanding `META-INF/versions`.

For signed JARs, modifying entries can invalidate signatures/metadata. A generic "edit any ZIP" program should not assume modifying signed JARs is automatically safe.

## 12. Security: Zip Slip, ZIP Bombs, and Untrusted Input Paths

### 12.1. Zip Slip When Extracting to the Host

An entry created by someone else might have names such as:

```text
../../outside.txt
/absolute/path.txt
docs/../../secret.txt
```

If an extraction program joins paths and writes without checking, it can write outside the permitted directory.

**Important:** Java 17 `jdk.zipfs` documentation states the provider **does not support opening an existing archive containing entry names with `.` or `..` segments**. This is a provider limitation, **not a guarantee that every ZIP API or ZIP file is safe**. Programs using `ZipInputStream`/`ZipFile` must still guard when extracting entries to the host.

A basic lexical check when building the target path:

```java
Path trustedRoot = extractionDirectory
        .toAbsolutePath().normalize();

Path candidate = trustedRoot.resolve(entryName).normalize();

if (!candidate.startsWith(trustedRoot)) {
    throw new SecurityException("Entry outside extraction root");
}
```

This is **illustrative code, not a complete safe extractor**. `entryName` must be checked as relative; OS-specific separators or absolute-path conventions must be handled explicitly, and **symlinks in parent directories plus TOCTOU modifications** can bypass lexical checks. For untrusted inputs, enforce no-follow-symlink policies, protected roots, and safe I/O under your threat model—not just a single `normalize()/startsWith()` check.

### 12.2. Preventing Unusual Entry Names When the Application Creates a ZIP

The complete example includes a `safeEntry` helper:

```java
static Path safeEntry(FileSystem zip, String name) {
    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("Empty entry");
    }

    Path relative = zip.getPath(name);

    if (relative.isAbsolute()) {
        throw new IllegalArgumentException("Absolute entry");
    }

    for (Path part : relative) {
        if (part.toString().equals(".")
                || part.toString().equals("..")) {
            throw new IllegalArgumentException("Dot segment");
        }
    }

    Path root = zip.getPath("/");
    Path result = root.resolve(relative).normalize();

    if (result.equals(root) || !result.startsWith(root)) {
        throw new IllegalArgumentException("Outside ZIP root");
    }

    return result;
}
```

This helper **guards against certain internal naming errors when the app itself builds a ZIP**: rejecting blank names, absolute paths, and dot segments. It **does not** replace a full security validator for untrusted entry names: names with alternative separators, control characters, special names, abnormal lengths, duplicate/case collisions, and file-type policies still must be handled.

**Key distinction:** The helper above only constructs a `Path` inside ZipFS; it **does not write directly to the host**. When extracting to the host, a separate set of checks tailored to the host filesystem and symlink policy is required.

### 12.3. ZIP Bombs and Resource Limits

A ZIP can be tiny on disk yet contain entries with **massive decompressed sizes**. When reading/extracting a ZIP from an untrusted source, limit:

- Total number of entries.
- Total decompressed bytes (counted **while reading the stream**, not merely trusting metadata).
- Maximum size per entry.
- Path/name depth.
- Processing time and CPU usage.
- Number of files/directories created.
- Staging space and destination quotas.
- Policy for special files, duplicate paths, or unsupported content.

Do not call `Files.readAllBytes` on an untrusted entry without a cap, as it can exhaust the heap. For large files, read in stream chunks and abort when limits are exceeded.

### 12.4. A ZIP Is Not an Isolated Security Sandbox

A ZIP `FileSystem` provides an API for working with entries, yet **does not automatically provide an access-control sandbox**, protection against malicious content, or archive integrity verification. Verifying file origin, entry types, quotas, and publishing permissions must still be designed explicitly.

## 13. Standalone Java 17+ Example: Create, Read, Update, Move, Delete, and Reopen

The example creates an **isolated workspace** with `Files.createTempDirectory`, without modifying any user files. Steps:

1. Create an outer `payload.bin` containing the four bytes `01 02 03 04`.
2. Create `lesson.zip` using a `jar:` URI and `create=true`.
3. Create directory entries `/docs` and `/assets`.
4. Create `/docs/readme.txt` with `CREATE_NEW` and text `first`.
5. Update that entry to `updated` via `TRUNCATE_EXISTING + WRITE` and read it back.
6. Create `notes.txt`, rename it to `renamed.txt`, and then delete the new entry.
7. Copy `payload.bin` from the host into `/assets/payload.bin`, copy it back to the host, and verify bytes with `Files.mismatch`.
8. Test that `../outside.txt` and `/absolute.txt` are rejected by the helper.
9. List regular files in the ZIP: only `assets/payload.bin` and `docs/readme.txt` remain.
10. Close the ZIP filesystem, **reopen** it, and read text and bytes of entries after closing.
11. Open the archive with standard `ZipFile` to confirm added/removed entries actually exist/vanished as expected.
12. Clean up the isolated workspace using `Files.walkFileTree`.

Create **`ZipFileSystemCreateReadUpdateDemo.java`**:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import java.util.zip.ZipFile;

public final class ZipFileSystemCreateReadUpdateDemo {

    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static Path safeEntry(FileSystem zip, String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Empty entry");
        }
        Path relative = zip.getPath(name);

        if (relative.isAbsolute()) {
            throw new IllegalArgumentException("Absolute entry");
        }
        for (Path part : relative) {
            if (part.toString().equals(".")
                    || part.toString().equals("..")) {
                throw new IllegalArgumentException("Dot segment");
            }
        }

        Path root = zip.getPath("/");
        Path resolved = root.resolve(relative).normalize();

        if (resolved.equals(root) || !resolved.startsWith(root)) {
            throw new IllegalArgumentException("Outside ZIP root");
        }
        return resolved;
    }

    static String regularEntries(FileSystem zip) throws IOException {
        try (Stream<Path> stream = Files.walk(zip.getPath("/"))) {
            return stream.filter(Files::isRegularFile)
                    .map(p -> zip.getPath("/").relativize(p).toString())
                    .sorted()
                    .collect(Collectors.joining(", "));
        }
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
                    Path dir, IOException cause)
                    throws IOException {
                if (cause != null) throw cause;
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws IOException {
        Path workspace =
                Files.createTempDirectory("zipfs-lesson-");

        try {
            Path archive = workspace.resolve("lesson.zip");
            Path source = workspace.resolve("payload.bin");

            Files.write(source, new byte[]{1, 2, 3, 4});
            URI zipUri = URI.create("jar:" + archive.toUri());

            boolean blockedTraversal;
            boolean blockedAbsolute;
            boolean copiedEqual;
            String entries;
            String updated;
            boolean moved;
            boolean removed;

            try (FileSystem zip = FileSystems.newFileSystem(
                    zipUri, Map.of("create", "true"))) {

                Path docs = zip.getPath("/docs");
                Path assets = zip.getPath("/assets");

                Files.createDirectories(docs);
                Files.createDirectories(assets);

                Path readme = safeEntry(zip, "docs/readme.txt");

                Files.writeString(
                        readme, "first\n", StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE);

                Files.writeString(
                        readme, "updated\n", StandardCharsets.UTF_8,
                        StandardOpenOption.TRUNCATE_EXISTING,
                        StandardOpenOption.WRITE);

                updated = Files.readString(
                        readme, StandardCharsets.UTF_8).strip();

                Path temp = safeEntry(zip, "docs/notes.txt");
                Files.writeString(
                        temp, "notes\n", StandardCharsets.UTF_8);

                Path renamed = safeEntry(zip, "docs/renamed.txt");
                Files.move(temp, renamed);

                moved = Files.exists(renamed)
                        && !Files.exists(temp);

                Files.delete(renamed);
                removed = !Files.exists(renamed);

                Path asset = safeEntry(zip, "assets/payload.bin");
                Files.copy(source, asset);

                Path extracted =
                        workspace.resolve("exported.bin");

                Files.copy(asset, extracted);

                copiedEqual =
                        Files.mismatch(source, extracted) == -1L;

                try {
                    safeEntry(zip, "../outside.txt");
                    blockedTraversal = false;
                } catch (IllegalArgumentException expected) {
                    blockedTraversal = true;
                }

                try {
                    safeEntry(zip, "/absolute.txt");
                    blockedAbsolute = false;
                } catch (IllegalArgumentException expected) {
                    blockedAbsolute = true;
                }

                entries = regularEntries(zip);
            }

            String reopened;
            boolean reopenedBinary;

            try (FileSystem zip = FileSystems.newFileSystem(
                    zipUri, Map.of())) {

                reopened = Files.readString(
                        zip.getPath("/docs/readme.txt"),
                        StandardCharsets.UTF_8).strip();

                reopenedBinary = Files.mismatch(
                        source,
                        zip.getPath("/assets/payload.bin")) == -1L;
            }

            boolean archiveExists =
                    Files.isRegularFile(archive)
                    && Files.size(archive) > 0;

            boolean standardZipReader;

            try (ZipFile zip = new ZipFile(
                    archive.toFile(), StandardCharsets.UTF_8)) {

                standardZipReader =
                        zip.getEntry("docs/readme.txt") != null
                        && zip.getEntry("assets/payload.bin") != null
                        && zip.getEntry("docs/notes.txt") == null
                        && zip.getEntry("docs/renamed.txt") == null;
            }

            System.out.println(
                    "archive.created=" + archiveExists);
            System.out.println(
                    "entry.updated=" + updated);
            System.out.println(
                    "entry.moved=" + moved);
            System.out.println(
                    "entry.deleted=" + removed);
            System.out.println(
                    "copy.bytesEqual=" + copiedEqual);
            System.out.println(
                    "entry.traversalRejected=" + blockedTraversal);
            System.out.println(
                    "entry.absoluteRejected=" + blockedAbsolute);
            System.out.println(
                    "zip.files=" + entries);
            System.out.println(
                    "reopen.updated=" + reopened);
            System.out.println(
                    "reopen.binaryEqual=" + reopenedBinary);
            System.out.println(
                    "standardZipReader.valid=" + standardZipReader);

            check(archiveExists
                    && updated.equals("updated")
                    && moved && removed && copiedEqual
                    && blockedTraversal && blockedAbsolute
                    && entries.equals(
                            "assets/payload.bin, docs/readme.txt")
                    && reopened.equals("updated")
                    && reopenedBinary && standardZipReader,
                    "ZIP operations");

            System.out.println("checks=PASS");
        } finally {
            deleteTree(workspace);
        }

        System.out.println(
                "workspace.cleaned=" + !Files.exists(workspace));
    }
}
```

Run with **JDK 17+**:

```bash
javac -encoding UTF-8 ZipFileSystemCreateReadUpdateDemo.java
java ZipFileSystemCreateReadUpdateDemo
```

**Exact stdout verified on a JDK with the `jdk.zipfs` module:**

```text
archive.created=true
entry.updated=updated
entry.moved=true
entry.deleted=true
copy.bytesEqual=true
entry.traversalRejected=true
entry.absoluteRejected=true
zip.files=assets/payload.bin, docs/readme.txt
reopen.updated=updated
reopen.binaryEqual=true
standardZipReader.valid=true
checks=PASS
workspace.cleaned=true
```

### 13.1. Meaning of the Output Lines

- `archive.created=true`: `lesson.zip` on the host exists and has positive size after the ZIP filesystem closes.
- `entry.updated=updated`: `docs/readme.txt` content was replaced with the new text.
- `entry.moved=true`: `notes.txt` was renamed to `renamed.txt` in the ZipFS view, and the old name is gone.
- `entry.deleted=true`: the renamed entry was deleted; the final ZIP does not contain it.
- `copy.bytesEqual=true`: the binary file copied from host into ZIP and back out **matches byte-for-byte** via `Files.mismatch`.
- `entry.traversalRejected=true` and `entry.absoluteRejected=true`: the helper rejected both invalid names per the example policy.
- `zip.files=...`: sorted list of regular files inside the ZIP by relative name, excluding directory entries.
- `reopen.updated=updated` and `reopen.binaryEqual=true`: after **closing and reopening the ZIP**, contents are preserved in the test.
- `standardZipReader.valid=true`: standard `ZipFile` finds expected entries and confirms deleted entries are absent.
- `checks=PASS`: all primary assertions of the example passed.
- `workspace.cleaned=true`: the private workspace was deleted after successful completion.

### 13.2. Why Not Print the Temporary Directory Name?

`Files.createTempDirectory` creates random names in OS-specific locations. Printing only statuses and relative entry names inside the ZIP keeps stdout comparable without depending on `C:\...` or `/tmp/...`.

### 13.3. Which Results Depend on the Environment?

If the runtime lacks `jdk.zipfs`, the host filesystem is not writable, permissions to create/delete temp directories are missing, the archive is modified concurrently, or the provider encounters I/O errors, the program can throw an exception. `checks=PASS` is the result of the **test run**, not a promise every environment will always succeed.

### 13.4. How Is Example Data Deleted?

The program creates its own **new temporary workspace**, never accepting user-supplied paths for deletion. `deleteTree` deletes recursively and is used only on that workspace. **Do not copy this recursive deletion call onto user-supplied paths** without an explicit ownership/authorization contract.

## 14. Common I/O Errors and Concurrency Issues

### 14.1. `ProviderNotFoundException`

Can occur when the runtime lacks the ZIP file system provider. For custom JDKs, verify the `jdk.zipfs` module is packaged properly. If using a custom filesystem plugin, check its provider registration.

### 14.2. `FileSystemAlreadyExistsException`

Can occur when the same URI is already mounted and code calls `newFileSystem` again. Do not try **opening a second time and closing the shared filesystem yourself** without clear ownership; manage one open session by lifecycle and synchronize access.

### 14.3. `NoSuchFileException` and `FileAlreadyExistsException`

- Reading/updating a non-existent entry: can throw `NoSuchFileException`.
- Creating with `CREATE_NEW` when the entry exists: can throw `FileAlreadyExistsException`.
- Copying onto an existing entry name without replace: can throw `FileAlreadyExistsException`.

These exceptions reflect **specific write contracts**; do not catch them all and switch blindly to `REPLACE_EXISTING`.

### 14.4. `ZipException`, Corrupt Archives, or Unsupported Formats

A file ending in `.zip` is not necessarily a valid ZIP. It may have a corrupt central directory, entries using formats/methods unsupported by the ZIP provider, or entry names rejected by the provider.

For untrusted archives, opening must handle `IOException` and appropriate subclasses (potentially including `ZipException`). Never assume you will always get a usable ZIP filesystem just because the filename ends in `.zip`.

### 14.5. `ClosedFileSystemException`

After a `FileSystem` closes, old `Path`s belonging to the ZIP filesystem can no longer perform I/O. To read again, open a new session and obtain a path from the new `FileSystem` object:

```java
try (FileSystem reopened =
        FileSystems.newFileSystem(uri, Map.of())) {
    Path readme = reopened.getPath("/docs/readme.txt");
    System.out.println(Files.readString(readme));
}
```

This is an illustrative snippet inside a method handling `IOException`.

### 14.6. Running Out of Disk Space While Updating an Archive

The provider may use temporary space or reorganize the archive during updates, so space requirements **can exceed** the size of the entry being changed. `Files.getFileStore(archivePath).getUsableSpace()` only provides a hint about storage; it does not guarantee an update will succeed. On disk full, the ZIP may be left partially updated or `close` may fail.

For important data, use isolated staging and publish only after closing/verifying, with explicit error cleanup and backup management.

### 14.7. Concurrent Edits

Two threads or processes updating an archive without coordination can cause races, overwrites, or errors. A `FileSystem` object does not establish **transaction isolation** across business operations, and multiple processes opening an archive with different tools have no guaranteed automatic locking.

A service can use a per-archive queue/mutex, a single ZipFS session owner, and new output versions instead of editing a shared archive directly from multiple places at once.

## 15. When to Use ZipFS Instead of Alternatives?

| Need | Often Suitable Approach |
| --- | --- |
| Creating a new ZIP sequentially from multiple streams | `ZipOutputStream` |
| Reading entries from an existing archive | `ZipFile` or ZipFS |
| Reading a ZIP from a continuous `InputStream` | `ZipInputStream` |
| Updating, renaming, deleting entries via `Path` | **ZipFS** |
| Walking internal directories with `Files.walk` | **ZipFS** |
| Moving files between host and ZIP | `Files.copy` across providers |
| Needing strict ZIP transactions/atomic updates | Staging, verify, publish per storage capabilities |
| Very large archives or untrusted files | Streaming/limits/quotas, benchmarks, and security checks |
| Updating a signed JAR | Do not edit arbitrarily; account for JAR integrity/signatures |

No single choice fits every workload. When simply streaming a fresh ZIP in an HTTP response, `ZipOutputStream` can be more direct and concise. When manipulating many entries across a directory hierarchy, ZipFS lets you reuse most of NIO.2.

## 16. Testing Checklist for ZIP-Handling Applications

### 16.1. Happy-Path Cases

- [ ] Creating a ZIP at a non-existent path with `create=true`.
- [ ] Reopening an existing ZIP **without** `create`.
- [ ] Creating parent directories and child files.
- [ ] Writing Unicode text with UTF-8.
- [ ] Writing binary data without converting through `String`.
- [ ] `CREATE_NEW` rejects an existing entry.
- [ ] `TRUNCATE_EXISTING` replaces an existing entry's content.
- [ ] `Files.move` renames an entry and the old name disappears.
- [ ] `Files.delete` removes an entry as requested.
- [ ] `Files.list`/`Files.walk` produce accurate listings.
- [ ] Copying host → ZIP and ZIP → host preserves exact bytes.
- [ ] Closing and **reopening** the ZIP still reads the content.
- [ ] Standard `ZipFile` verifies the archive is valid.
- [ ] Correct policy when target exists or replace is desired.

### 16.2. Error, Security, and Limit Cases

- [ ] Archive does not exist when opened read-only.
- [ ] Corrupt ZIP, wrong format, unsupported entry compression method.
- [ ] Runtime missing the `jdk.zipfs` module.
- [ ] Same URI mounted twice with unclear ownership.
- [ ] Disk space exhausted during update/close.
- [ ] Missing parent directory for archive or entry.
- [ ] Missing read/write permissions or read-only external file.
- [ ] Input containing `..` or absolute paths.
- [ ] ZIP bomb / entry with excessive decompressed size.
- [ ] Symlinks and host paths modified during extraction.
- [ ] Long entry names, Unicode, special characters, or case-folding collisions.
- [ ] Two tasks modifying one archive concurrently.
- [ ] Close failure; staging/backup handled per policy.
- [ ] ZIP containing critical metadata/permissions.
- [ ] Cross-platform Windows/Linux tests against the real ZIP provider.

**Do not simulate "disk full" by filling up the user's shared drive.** Use a dedicated quota-limited test filesystem or mocking/fault injection for these cases.

## 17. Common Mistakes and How to Fix Them

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Using `Path.of("/docs/readme.txt")` to read a ZIP entry | Targets the host filesystem | `zipFs.getPath("/docs/readme.txt")` |
| Concatenating `"jar:file:"+rawPath` manually | Breaks URIs on Windows/escaping | `URI.create("jar:" + archive.toUri())` |
| Forgetting `create=true` when the ZIP does not exist | No archive to open | Use appropriate provider env |
| Thinking `create=true` deletes old archives | Unexpectedly modifies existing archive | Verify ownership and fresh path |
| Forgetting to create entry parent directories | Cannot write deeply nested files | `Files.createDirectories(parent)` |
| Using default `writeString` when intending create-new | May truncate existing entries | `CREATE_NEW + WRITE` |
| Using `CREATE_NEW` when intending to update | Throws `FileAlreadyExistsException` | `WRITE + TRUNCATE_EXISTING` |
| Failing to close the ZIP filesystem | Writes may not finalize / resources leaked | `try-with-resources` |
| Using a ZIP `Path` after `close` | `ClosedFileSystemException` | Reopen FS and get a new `Path` |
| Assuming ZIP updates are atomic | Risk of partial archive on failure | Staging, verify, publish |
| Adding `REPLACE_EXISTING` unnecessarily | Loses previous entries | Explicit overwrite policy |
| Converting binary data via a text charset | Corrupts data | `Files.copy`/byte streams |
| Reading every entry with `readAllBytes` | Can exhaust heap | Bounded streaming |
| Treating untrusted entry names as safe host paths | Zip Slip/path traversal | Validate paths, symlinks, root |
| Relying solely on `normalize/startsWith` for security | Symlinks/races still possible | Security policy and race-safe I/O |
| Not guarding against ZIP bombs | Decompression can exhaust RAM/disk | Quotas, size/count/time limits |
| Writing the same archive via ZipFS and `ZipFile` concurrently | Races/state corruption | Single writer owner, verify after close |
| Treating ZIP permissions as enforced host ACLs | Broken security model | Check provider/metadata policy |
| Assuming ZipFS can open any ZIP file | Format/provider limits apply | Handle `IOException`/`ZipException` |
| Skipping verification on the reopened ZIP | Only observes pre-close view | Close, reopen, verify |
| Using `Files.walk` without closing the stream | Resource leak | `try-with-resources` |

## 18. Review Questions

**Q1.** How does a ZIP filesystem differ from the outer ZIP file?  
**Answer:** The ZIP file resides on the host filesystem, whereas ZipFS is a provider exposing **entries inside** the archive as `Path`s.

**Q2.** Why does a ZipFS URI start with `jar:` even if the file ends with `.zip`?  
**Answer:** `jar` is the URI scheme of the JDK's ZIP provider; it does not require the archive to be a class-containing JAR.

**Q3.** When a ZIP does not exist yet, what is needed for the provider to create the file?  
**Answer:** Environment property `"create"` set to `"true"` (or boolean `true` per provider) and permission to create the outer archive.

**Q4.** To create `/docs/guide.txt`, must `/docs` be created first?  
**Answer:** Yes, if the parent directory does not yet exist, create it with `Files.createDirectories`.

**Q5.** Is `zipFs.getPath("/a.txt")` the same as `Path.of("/a.txt")`?  
**Answer:** No. They belong to different filesystem providers, even though they can share the same display string.

**Q6.** Which open options update `readme.txt` by replacing its entire content?  
**Answer:** `WRITE + TRUNCATE_EXISTING` on an existing entry; do not use `CREATE_NEW` when updating.

**Q7.** To create a new entry without overwriting an existing name, what should you use?  
**Answer:** `CREATE_NEW + WRITE`.

**Q8.** Why must the ZIP `FileSystem` be closed after updating?  
**Answer:** So the provider can finalize resources and the archive update process. Closing and reopening verifies the persisted result can be read back.

**Q9.** Does `close()` guarantee the archive updates atomically across a power outage?  
**Answer:** No. Applications need staging/verify/publish and must account for file store capabilities when atomicity/durability is required.

**Q10.** When copying a binary file into a ZIP, should you call `new String(bytes)` first?  
**Answer:** No. Use byte streams or `Files.copy` to preserve exact bytes.

**Q11.** For an entry `../../etc/config` from an untrusted archive, can you join it directly to the target directory?  
**Answer:** No. Prevent Zip Slip by checking absolute/dot segments, path containment, and symlinks/races on the host.

**Q12.** Can ZipFS open every ZIP archive?  
**Answer:** No. The provider has format and entry-name limits; in Java 17 it does not support existing ZIPs with `.`/`..` segments in entry names.

**Q13.** When might `ZipOutputStream` fit better than ZipFS?  
**Answer:** When you only need to generate a new archive sequentially as a stream, without modifying arbitrary entries via `Path`.

**Q14.** What does `encoding` in ZipFS env specify?  
**Answer:** The charset for **entry names** in the ZIP; text contents must still specify their own read/write charset.

**Q15.** How do you verify an archive after updating it?  
**Answer:** Close ZipFS, reopen with ZipFS or `ZipFile`, and verify entries and bytes/contents/metadata per contract.

## 19. Conclusion and Current Official Documentation

When you need to **create, read, and update entries in a ZIP archive**, you can treat the archive as a `FileSystem` via the `jdk.zipfs` module and use NIO.2:

1. Identify the `Path` of the **outer archive** and build a valid `jar:` URI.
2. Use `FileSystems.newFileSystem(uri, Map.of("create","true"))` when creating a new ZIP.
3. Obtain **entry paths** via `zipFs.getPath("/...")`.
4. Use `Files.createDirectories`, `Files.writeString`, `Files.readString`, `Files.copy`, `Files.move`, and `Files.delete` to manipulate entries.
5. Use `Files.list/walk` to traverse; close streams and the ZIP filesystem.
6. Close the ZIP and **reopen** it to verify archive contents.
7. For critical archives, use staging/verification and atomic publish policies when supported by the provider.
8. For untrusted inputs, block path traversal, ZIP bombs, and any writes outside the allowed region.

This technique **remains applicable in Java 17+**, while `ZipFile`/`ZipInputStream`/`ZipOutputStream` still retain their rightful roles.

### Official Documentation

- [Oracle Java SE 17 — Module `jdk.zipfs`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.zipfs/module-summary.html): ZIP provider, `jar` URI scheme, `create`, `encoding`, `compressionMethod`, and limitations.
- [Oracle Java SE 17 — `FileSystems`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): `newFileSystem(URI,Map)` and overloads.
- [Oracle Java SE 17 — `FileSystem`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): `getPath`, `getPathMatcher`, `close` lifecycle.
- [Oracle Java SE 17 — `Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `writeString`, `readString`, `copy`, `move`, `delete`, `list`, `walk`.
- [Oracle Java SE 17 — `StandardOpenOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardOpenOption.html): `CREATE_NEW`, `CREATE`, `WRITE`, `TRUNCATE_EXISTING`.
- [Oracle Java SE 17 — `ZipFile`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/ZipFile.html): standard reading of archives by ZIP entries.
- [Oracle Java SE 17 — `ZipInputStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/ZipInputStream.html) and [`ZipOutputStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/ZipOutputStream.html): stream-based alternatives that remain current.
