# Creating a File System with `FileSystems.newFileSystem` in Java

## 1. Problem Statement: Viewing a ZIP File as a File System

A `.zip` or `.jar` file is essentially a *container*: inside it are many entries, which can be directories or files. To read/write entries, you can use `ZipInputStream` or `ZipFile`. However, Java NIO.2 also lets you **mount a ZIP's contents as a `FileSystem`**, and then work with entries inside the ZIP using familiar APIs like `Path` and `Files`.

The official approach is:

~~~java
try (FileSystem zipfs = FileSystems.newFileSystem(
        archive, Map.of("create", "true"))) {
    Path entry = zipfs.getPath("/docs/hello.txt");
    Files.createDirectories(entry.getParent());
    Files.writeString(entry, "Hello ZIP", StandardCharsets.UTF_8);
}
~~~

This is an **illustrative snippet**: it requires a `Path archive` pointing to a valid ZIP name, importing the relevant classes, and handling `IOException`. When `archive` does not yet exist, the ZIP provider option `"create"="true"` instructs it to create the archive. When the block ends, the `FileSystem` is **closed**, allowing the ZIP provider to finalize writing. This is **not** how you initialize `FileSystems.getDefault()` or create a new physical disk drive.

**Topic:** "Creating a file system with `FileSystems.newFileSystem`", under the "FileSystem and ZIP" group.

This lesson helps you:

1. Distinguish an existing `FileSystem` from a new `FileSystem` opened from a ZIP/JAR.
2. Know the currently supported `FileSystems.newFileSystem(...)` overloads and choose `Path` or `URI` appropriately.
3. Use `jdk.zipfs`, the `jar:` scheme, the `create` environment property, and ZIP provider options.
4. Create a new ZIP, write a file into the ZIP, close, reopen, read, and copy an entry to the default filesystem.
5. Understand which `Path` belongs to which provider, cross-provider issues, and the `FileSystem.close()` lifecycle.
6. Handle provider errors, path errors, invalid ZIP files, closed resources, overwrites, encoding, and concurrency.
7. Avoid treating ZIP FS as a sandbox; recognize ZIP Slip, ZIP bombs, untrusted data, and archive update limitations.
8. Test on Java 21 with real compilable and runnable programs.

**Version note per Special Note:** the NIO.2 foundation and the `FileSystems.newFileSystem(URI, Map)` overload date back to **Java 7**. The convenient `FileSystems.newFileSystem(Path, Map)` overload was added later, available in **Java 13 and above**, and is used in the **Java 21** example. `jdk.zipfs` is the official provider module in modern JDKs; custom runtime images must include this module/provider. This lesson focuses on knowledge **that still applies today**, avoiding legacy recommendations.

## 2. `FileSystem`, `Path`, and `FileSystemProvider` Are Different Objects

Java NIO.2 separates these concepts:

| Component | Java Type | Role |
| --- | --- | --- |
| `FileSystem` | `java.nio.file.FileSystem` | Path namespace, file stores, and resources for accessing a file system |
| `Path` | `java.nio.file.Path` | Path **inside a specific `FileSystem`** |
| `FileSystemProvider` | `java.nio.file.spi.FileSystemProvider` | Implements file system access operations for a scheme/provider |
| `FileSystems` | `java.nio.file.FileSystems` | Factories/getters to obtain the default FS or create additional FSs |
| `Files` | `java.nio.file.Files` | Read, write, copy, move, list, directory creation operations on `Path` |

For a ZIP:

~~~text
Default file system (scheme "file")
└── /home/user/data/example.zip        Path pointing to the archive FILE on disk
        |
        | FileSystems.newFileSystem(archive, env)
        v
ZIP file system (provider scheme "jar")
└── /                            Root path INSIDE the ZIP
    └── docs/
        └── hello.txt            A ZIP entry, not a standalone file on disk
~~~

This is a **conceptual diagram**; real paths on Windows/Linux differ. `example.zip` is a file belonging to the default filesystem, whereas `/docs/hello.txt` is obtained from `zipfs.getPath(...)` and belongs to the ZIP filesystem.

**Key point:** two `Path` objects may display the same string yet belong to **two different providers**. `Path.of("/docs/hello.txt")` creates a path in the default filesystem; it does **not** automatically know to read `docs/hello.txt` inside the open archive. To access a ZIP entry, call `zipfs.getPath("/docs/hello.txt")`.

### 2.1. Creating an FS Is Not Like Creating a Directory

`Files.createDirectory(path)` creates a directory inside an **existing** filesystem. By contrast, `FileSystems.newFileSystem(...)` asks a provider to create **a new `FileSystem` object** to access a storage source—here, a ZIP/JAR. Once the ZIP FS is open, `Files.createDirectory`/`Files.writeString` operations inside it act on ZIP entries.

Not every call to `newFileSystem` creates a new ZIP file: if opening an **already existing archive** without requesting creation, the call creates a **`FileSystem` instance to access that archive**, not a second archive. The word "new" only refers to the `FileSystem` instance being created.

## 3. Relevant `FileSystems.newFileSystem` Overloads

On Java SE 21, the available forms are:

~~~java
FileSystems.newFileSystem(uri, env);
FileSystems.newFileSystem(uri, env, loader);

FileSystems.newFileSystem(archive);
FileSystems.newFileSystem(archive, loader);
FileSystems.newFileSystem(archive, env);
FileSystems.newFileSystem(archive, env, loader);
~~~

This is a **condensed signature list**; variables `uri`, `env`, `archive`, and `loader` are undeclared. `uri` is `URI`; `env` is `Map<String, ?>`; `archive` is `Path`; `loader` is `ClassLoader` (which can be `null` on appropriate overloads). Each method returns a `FileSystem` or throws an exception per contract.

| Form | When Appropriate | Key Distinction |
| --- | --- | --- |
| `newFileSystem(URI, Map)` | When the provider scheme is known, e.g. `jar:` | Provider is selected by URI scheme; available since Java 7 |
| `newFileSystem(URI, Map, ClassLoader)` | When provider lookup also needs a class loader | Usually unnecessary when the ZIP provider is installed |
| `newFileSystem(Path)` | Opening an **existing** archive, auto-detecting file type | Does not pass `create`; available on modern JDKs |
| `newFileSystem(Path, ClassLoader)` | Opening from a file with a class loader to locate the provider | Distinct from the `Map` overload; avoid ambiguous `null` |
| `newFileSystem(Path, Map)` | Opening/creating an archive with a path and provider options | Available since Java 13; main examples use Java 21 |
| `newFileSystem(Path, Map, ClassLoader)` | File-based provider with environment and loader | When integrating specialized providers |

**`env` is not a universal property list across all file systems.** Keys such as `"create"` are **conventions of the ZIP provider**; other providers may use different keys or none at all.

### 3.1. `FileSystems.getDefault()` Is Not `newFileSystem(...)`

~~~java
FileSystem defaultFs = FileSystems.getDefault();
~~~

This call returns the JVM's default filesystem. It **does not open a ZIP** and does not need to be closed by your code. `Path.of("example.zip")` belongs to the default FS, while a ZIP entry must be created from `zipfs.getPath(...)`.

### 3.2. `FileSystems.getFileSystem(uri)` Differs from `newFileSystem(uri, env)`

`getFileSystem(URI)` asks the provider to return an **already existing instance** for the URI. It **does not open/create a new one** in place of `newFileSystem`; if no matching instance exists, it may throw `FileSystemNotFoundException`.

`newFileSystem(URI, env)` requests **creating a new instance**; with a URI provider, it may throw `FileSystemAlreadyExistsException` if the same identifier is already open and the provider disallows a second instance. Reopening after `close()` and caching behavior are **provider-dependent**; do not infer a single universal rule for every FS.

In particular, do not mix `newFileSystem(Path, Map)` and `getFileSystem(URI)` assuming they share the same caching rules. Code should hold the **`FileSystem` variable returned by the factory**, use it within the resource-owning block, close it at the right time, and reopen only when needed.

## 4. Official ZIP Provider: The `jdk.zipfs` Module

The JDK provides the `jdk.zipfs` module, a `FileSystemProvider` that presents ZIP/JAR contents as a file system. It uses the scheme:

~~~text
jar
~~~

A ZIP FS URI can look like:

~~~text
jar:file:/home/user/data/example.zip
~~~

This is an example URI, **not a universal absolute path across all OSes**.

Characteristics:

- The provider understands ZIP/JAR archives and presents entries as `Path`s.
- You can traverse, read, and write entries using many `Files` methods.
- You can create an archive by passing `"create"="true"` in the environment.
- Whether the module/provider is present in a runtime image is **not guaranteed** if the app runs on an image stripped down with a custom packaging tool.
- The provider model has **limitations**: certain file attributes, operations, security features, or special ZIP structures may not be supported the same way as an OS filesystem.

In Java SE 21, the `jdk.zipfs` module documentation lists current features; therefore, do not copy old ZIP FS guides from Java 8 and assume every property or behavior remains identical.

### 4.1. The Provider Detects Format, Not Simply File Extension

With overloads taking a `Path`, installed providers are probed for their ability to handle the file. A name ending in `.zip` **does not turn garbage data into a valid ZIP**. If the file contains non-ZIP data, opening may fail due to invalid format even when the extension is correct.

`FileSystems.newFileSystem(archive, Map.of())` is for an **existing, valid archive**. If the file is missing, `NoSuchFileException`/`IOException` may occur depending on the provider; if the ZIP is corrupt, `ZipException` or another I/O error may occur. To create a new ZIP, pass `"create"="true"` when using the ZIP provider.

## 5. The `env` Map and Common ZIP Options

Creating a new archive using `Path`:

~~~java
Map<String, String> env = Map.of("create", "true");

try (FileSystem fs = FileSystems.newFileSystem(archive, env)) {
    Path root = fs.getPath("/");
    // Create directory/file entries in the ZIP here.
}
~~~

This is illustrative code with `Path archive` pointing to a **non-existent** ZIP file on a normal filesystem in a JVM with the ZIP provider.

**Important:** the `"create"` property **does not mean "require a brand-new archive exclusively."** Per the ZIP provider, when `"create"=true` and the archive **does not exist**, the provider creates it; when a valid archive already exists, the provider can open it. If business logic requires "the ZIP file name must not exist yet and no one used it beforehand," you must implement separate conflict/ownership control; do not treat `create=true` as proof of exclusivity.

ZIP FS properties currently documented in Java SE 21:

| Property | Supported Types | Meaning / Notes |
| --- | --- | --- |
| `"create"` | `String` or `Boolean` | Create archive if missing; defaults to `false` |
| `"encoding"` | `String` | Charset for **entry names** inside the ZIP, defaults to UTF-8; not the file content charset |
| `"compressionMethod"` | `String` | `"DEFLATED"` by default, or `"STORED"` to leave new entries uncompressed |
| `"enablePosixFileAttributes"` | `String` or `Boolean` | Enables provider-supported POSIX view; does not mean the OS enforces those permissions |
| `"defaultOwner"` / `"defaultGroup"` | `UserPrincipal`/`GroupPrincipal` or `String` | Default owner/group values when using POSIX view; this metadata is not stored as real OS owners in ZIP |
| `"defaultPermissions"` | `Set<PosixFilePermission>` or permission string | Defines default permissions if using POSIX view |
| `"releaseVersion"` | `String` or `Integer` | Selects multi-release JAR view if needed; **not required for regular ZIPs** |

**Do not confuse the two kinds of encoding.** The ZIP provider's `"encoding"` controls **how entry names are decoded/written** in the archive. `StandardCharsets.UTF_8` passed to `Files.writeString`/`readString` controls **content bytes**. Readable entry names do not prove that file contents are UTF-8.

### 5.1. Creating an Archive and Writing a New File

~~~java
try (FileSystem fs = FileSystems.newFileSystem(
        archive, Map.of("create", "true"))) {
    Path folder = fs.getPath("/docs");
    Files.createDirectories(folder);
    Files.writeString(folder.resolve("hello.txt"), "Hello ZIP",
            StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
}
~~~

This is an illustrative snippet; import `StandardOpenOption`. `CREATE_NEW` in `Files.writeString` requires **the entry not to exist yet**, preventing accidental overwrites of an existing entry. However, `CREATE_NEW` on an entry **does not make** archive creation and all archive updates an atomic transaction.

### 5.2. Do Not Create an Empty ZIP File and Expect ZipFS to Treat It as Valid

An easy mistake:

~~~java
Path archive = Files.createTempFile("example-", ".zip");
try (FileSystem fs = FileSystems.newFileSystem(
        archive, Map.of("create", "true"))) {
    // Not guaranteed to open because the ZIP file already exists yet may just be empty.
}
~~~

This is a **counterexample**. A file created by `Files.createTempFile` can be a **0-byte file** lacking ZIP structure. `"create"` only creates a ZIP when the archive **does not yet exist**; it does not turn every empty/corrupt file into a valid archive.

**Good pattern in runnable lessons:** create a **dedicated temporary directory**, then use `workspace.resolve("example.zip")` to pick a **non-existent ZIP path**. That avoids touching other people's files and lets the ZIP provider create the archive per contract.

## 6. Complete Java 21 Program: Both Overloads, Writing/Reading/Copying ZIPs

The following exercise can be run on a full JDK 21 with `jdk.zipfs`:

1. Create a **dedicated temporary directory**.
2. Call `FileSystems.newFileSystem(archive, Map.of("create","true"))`.
3. Create `/docs/hello.txt` **inside the ZIP** and write a UTF-8 string.
4. Close the ZIP FS using `try-with-resources`.
5. Use `FileSystems.newFileSystem(archive, Map.of())` to **reopen the archive** and read the entry.
6. Copy the file inside the ZIP to `extracted.txt` in the default filesystem.
7. Create a second ZIP using `FileSystems.newFileSystem(URI.create("jar:" + uriArchive.toUri()), env)` to contrast the URI overload.
8. Close both ZIP FSs and clean up temporary resources.

The output avoids printing absolute temporary paths so it can be compared easily across Windows/Linux. The program writes simple ASCII content so output does not depend on locale, though `Files.writeString` supports UTF-8 as shown.

Create `src/main/java/demo/ZipFileSystemsExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Map;

public final class ZipFileSystemsExample {
    private ZipFileSystemsExample() {}

    public static void main(String[] args) throws IOException {
        Path workspace = Files.createTempDirectory("zipfs-lesson-");
        Path archive = workspace.resolve("example.zip");
        Path extracted = workspace.resolve("extracted.txt");
        Path uriArchive = workspace.resolve("uri-example.zip");
        try {
            try (FileSystem zipfs = FileSystems.newFileSystem(
                    archive, Map.of("create", "true"))) {
                Path docs = zipfs.getPath("/docs");
                Files.createDirectories(docs);
                Path inside = docs.resolve("hello.txt");
                Files.writeString(inside, "Hello ZIP", StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);

                System.out.println("zip-scheme=" + zipfs.provider().getScheme());
                System.out.println("entry-is-zip-path="
                        + (inside.getFileSystem() == zipfs));
                System.out.println("entry-exists=" + Files.exists(inside));
                System.out.println("entry-content="
                        + Files.readString(inside, StandardCharsets.UTF_8));
            }

            System.out.println("archive-exists-after-close="
                    + Files.isRegularFile(archive));

            try (FileSystem reopened = FileSystems.newFileSystem(
                    archive, Map.of())) {
                Path inside = reopened.getPath("/docs/hello.txt");
                System.out.println("reopened-entry="
                        + Files.readString(inside, StandardCharsets.UTF_8));

                Files.copy(inside, extracted);
                System.out.println("copied-to-default="
                        + Files.readString(extracted, StandardCharsets.UTF_8));
                System.out.println("different-providers="
                        + (inside.getFileSystem().provider()
                                != extracted.getFileSystem().provider()));
            }

            URI uri = URI.create("jar:" + uriArchive.toUri());
            try (FileSystem fromUri = FileSystems.newFileSystem(
                    uri, Map.of("create", "true"))) {
                Path entry = fromUri.getPath("/entry.txt");
                Files.writeString(entry, "URI entry", StandardCharsets.UTF_8);
                System.out.println("uri-entry="
                        + Files.readString(entry, StandardCharsets.UTF_8));
            }
            System.out.println("uri-archive-exists-after-close="
                    + Files.isRegularFile(uriArchive));
        } finally {
            Files.deleteIfExists(extracted);
            Files.deleteIfExists(archive);
            Files.deleteIfExists(uriArchive);
            Files.deleteIfExists(workspace);
        }
    }
}
~~~

Compile and run from the directory containing `src/`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/ZipFileSystemsExample.java
java -cp out demo.ZipFileSystemsExample
~~~

**Exact stdout tested with JDK 21 and the `jdk.zipfs` ZIP provider:**

~~~text
zip-scheme=jar
entry-is-zip-path=true
entry-exists=true
entry-content=Hello ZIP
archive-exists-after-close=true
reopened-entry=Hello ZIP
copied-to-default=Hello ZIP
different-providers=true
uri-entry=URI entry
uri-archive-exists-after-close=true
~~~

### 6.1. Detailed Result Analysis

**`zip-scheme=jar`:** in the test environment, `FileSystem.provider().getScheme()` of the ZIP FS is `"jar"`. This reflects the ZIP provider being used; it does not turn `example.zip` into a Java module or make it self-executable like an application.

**`entry-is-zip-path=true`:** `Path inside` was obtained from `zipfs.getPath(...)` and belongs to that exact `zipfs` instance. It is not an OS default path.

**`entry-exists=true`:** `Files.exists(inside)` confirms the entry existed at the time of the check. Do not treat this boolean as a guarantee about operations after the FS closes.

**`entry-content=Hello ZIP`:** `Files.readString` reads the entry contents through the ZIP filesystem while open.

**`archive-exists-after-close=true`:** after the first block finishes and the ZIP FS closes successfully, the archive file exists on the default filesystem.

**`reopened-entry=Hello ZIP`:** the overload taking `Path` and an empty env reopens the existing ZIP, allowing the same entry to be read from the archive.

**`copied-to-default=Hello ZIP`:** `Files.copy(inside, extracted)` copies the file from the ZIP FS to a `Path` belonging to the default FS. Source and target have different providers, yet `Files.copy` has a contract supporting cross-provider copies under suitable conditions.

**`different-providers=true`:** the ZIP entry's provider differs from `extracted.txt`'s provider. That is why the proper path must be obtained for each side.

**`uri-entry=URI entry`:** `FileSystems.newFileSystem(uri, Map.of("create","true"))` opens another ZIP FS using the `jar` scheme and writes an entry.

**`uri-archive-exists-after-close=true`:** the second ZIP is written/closed and exists as an archive on disk in the test environment.

### 6.2. Does the Program Overwrite User Files?

No. It creates a new temporary directory prefixed `zipfs-lesson-`, placing the ZIP files and `extracted.txt` **inside that private directory**. It uses `CREATE_NEW` for the first entry, and `Files.copy` to a non-existent target.

Upon completion, the program closes the ZIP FS **before** deleting the physical ZIP files and finally deleting the workspace. It never writes directly to repository files or existing out-of-scope ZIP directories.

### 6.3. What About Failure Cases?

`try/finally` ensures a cleanup attempt for operations inside the workspace. However, I/O can always fail, including during `close` or `delete`; if cleanup throws `IOException`, the exception should be handled/logged per real application policy. This example does not claim cleanup can never fail on any OS.

## 7. Opening a ZIP Using a `URI` with the `jar:` Scheme

When you want to specify a URI for the ZIP provider, use:

~~~java
URI uri = URI.create("jar:" + archive.toUri());

try (FileSystem zipfs = FileSystems.newFileSystem(
        uri, Map.of("create", "true"))) {
    Path entry = zipfs.getPath("/report.txt");
    Files.writeString(entry, "report", StandardCharsets.UTF_8);
}
~~~

This is an **illustrative snippet** with `Path archive` pointing to the target path to create, requiring imports for `URI`, `Map`, `FileSystems`, `FileSystem`, `Files`, `Path`, and `StandardCharsets`. Calling `archive.toUri()` produces a standard URI for the file path on the current platform, including escaping special characters. Prepending `"jar:"` produces the scheme understood by the ZIP provider.

**Do not hand-write** strings like `"jar:file:/C:/Program Files/..."` while ignoring space encoding. Use `Path.toUri()` when building a URI from an actual or intended path.

### 7.1. A ZIP URI Is Not an HTTP URL to an External Service

An example `jar:file:/...` references an archive file handled by a provider in the JVM. `FileSystems.newFileSystem` does not download ZIPs from the Internet. To work with a downloaded file, download/store it per policy first, then pass it to the appropriate provider. Do not expect `newFileSystem(URI.create("https://..."), env)` to be accepted by the ZIP provider.

### 7.2. When to Use `Path`, When to Use `URI`?

**Choose `Path + Map`** for Java 13+ applications when you already have a local file path and want concise code:

~~~java
FileSystems.newFileSystem(archive, Map.of("create", "true"));
~~~

**Choose `URI + Map`** when working explicitly by provider URI scheme, or when you need code compatible with NIO.2 APIs available since Java 7:

~~~java
FileSystems.newFileSystem(
        URI.create("jar:" + archive.toUri()), Map.of("create", "true"));
~~~

These are merely **call patterns**, not advice to ignore FS lifetimes. Always manage `FileSystem.close()` and handle exceptions.

## 8. `FileSystem` Lifecycle: `close`, `isOpen`, and ZIP Data

New `FileSystem` instances created by `newFileSystem` typically **own resources** such as archive handles, internal caches, and update state. With ZIP FS, the provider may perform archive finalization work on `close`.

Proper management pattern:

~~~java
try (FileSystem zipfs = FileSystems.newFileSystem(zip, Map.of())) {
    Path entry = zipfs.getPath("/hello.txt");
    String content = Files.readString(entry, StandardCharsets.UTF_8);
    System.out.println(content);
}
~~~

This is an illustrative snippet requiring `zip` to be an existing valid archive and the entry to exist.

**Do not keep a ZIP `Path` and use it unconditionally after `close`:**

~~~java
Path inside;
try (FileSystem fs = FileSystems.newFileSystem(zip, Map.of())) {
    inside = fs.getPath("/hello.txt");
}
// inside's FS is closed:
Files.readString(inside); // May throw ClosedFileSystemException.
~~~

This is a **counterexample**. `Path` may still exist in RAM, yet the backing provider is closed, so I/O on that path is no longer valid. To continue, open a new `FileSystem` and recreate the `Path` **from the new instance**.

`FileSystem.isOpen()` can reflect whether the FS is still open, but do not use a single boolean check in place of I/O error handling in multithreaded code or when another party can close the FS concurrently.

### 8.1. Do Not Close `FileSystems.getDefault()`

`FileSystems.getDefault()` is the JVM's shared default file system. The application does not own its lifecycle the way it owns a newly created ZIP FS. **Do not call `close()` on the default FS** for resource cleanup; use try-with-resources for specialized FSs opened by the application.

### 8.2. Close Failure and Data Durability

Writing multiple entries into a ZIP, closing the FS, and seeing the ZIP file appear afterward is a **workflow**, not a guarantee that the entire archive modification is a crash-safe transaction.

- When `close`/writing fails, the archive may be in an undesired state; handle `IOException` and have a recovery plan.
- Do not assume metadata/bytes are durable against power loss merely because a write call returned successfully.
- When updating a critical ZIP that others are using, build a new archive in a separate area, verify it, and then deploy a replace/move according to business requirements.
- `StandardCopyOption.ATOMIC_MOVE` is a capability of the destination filesystem when supported; it does not make the entire ZIP creation/writing process an absolute transaction.

### 8.3. Concurrent Updates to a ZIP

Two processes or threads modifying the same archive concurrently can cause races and lost updates, even if each uses its own `FileSystem` instance. Do not assume the ZIP provider offers cross-process locking or automatic change merging.

A service updating ZIPs should have a process to **serialize writes**, dedicated ownership, version/source checks, and a conflict policy. When only reading is needed, consider storage read-only permissions, while still accounting for lifecycle and I/O.

## 9. `Path` Inside a ZIP: Familiar Operations, Different Provider

Once the ZIP FS is open:

~~~java
Path root = zipfs.getPath("/");
Path docs = zipfs.getPath("/docs");
Path entry = docs.resolve("hello.txt");

Files.createDirectories(docs);
Files.writeString(entry, "Hello ZIP", StandardCharsets.UTF_8);
boolean exists = Files.exists(entry);
~~~

This is illustrative code with an open `FileSystem zipfs`; code must handle `IOException` and note that default `writeString` can **create or truncate the entry**, so use it only when business logic permits.

Standard `Files` APIs can be used:

| Need | Example | Notes |
| --- | --- | --- |
| Create directory | `Files.createDirectories(zipfs.getPath("/docs"))` | Directories/entries belong to ZIP FS |
| Create file | `Files.writeString(entry, contents, UTF_8)` | May create/truncate; pick explicit options |
| Read file | `Files.readString(entry, UTF_8)` | Content must use matching charset |
| List | `Files.list(directory)` | Returns a stream that must be closed |
| Walk tree | `Files.walk(root)` | Returns a stream holding I/O resources |
| Check existence | `Files.exists(entry)` | Only an observation at the time of call |
| Copy ZIP → disk | `Files.copy(zipEntry, diskPath)` | Source/target have different providers |
| Copy disk → ZIP | `Files.copy(diskPath, zipEntry)` | Subject to permissions and target |
| Delete one entry | `Files.delete(entry)` | Not "deleting the physical ZIP archive" |
| Delete archive itself | `Files.delete(archivePath)` | Only after closing the ZIP FS properly |

### 9.1. Listing with try-with-resources

~~~java
try (Stream<Path> entries = Files.walk(zipfs.getPath("/"))) {
    List<String> paths = entries.map(Path::toString)
            .sorted()
            .toList();
    System.out.println(paths);
}
~~~

This is an illustrative snippet with `zipfs` still open, importing `Stream`/`List`. `Files.walk` can hold directory resources; **close the stream** even when used once or if the terminal operation fails.

### 9.2. Do Not Use `Path.of` for ZIP Entries

`Path.of("/docs/hello.txt")` comes from the default filesystem. Do not compare a ZIP FS path with an OS path via `equals` or call `resolve(Path)` between two providers expecting a valid result. Many path-combining operations throw `ProviderMismatchException`; even when they do not throw, path strings do not map directly across filesystems.

To copy across providers, use **`Files.copy(source, target)`** with each path belonging to its own FS, as the complete program tested.

### 9.3. ZIP Root and Relativity

`zipfs.getPath("/")` is the ZIP root. `zipfs.getPath("/docs/hello.txt")` is an absolute path inside the ZIP FS. `zipfs.getPath("docs/hello.txt")` is a relative path **inside the ZIP FS**, not a file in the default FS.

If applying `normalize()` to a path, remember it only handles **path syntax**—it does not verify whether an entry is permitted, lock the archive, or eliminate path traversal on untrusted data.

## 10. Exceptions and Cases to Control

| Situation | Possible Exception / Behavior | Handling |
| --- | --- | --- |
| No ZIP provider in runtime | `ProviderNotFoundException` | Check runtime/modules and provider installation |
| FS-identifying URI already open | `FileSystemAlreadyExistsException` | Retain open instance per lifecycle or design open/close cleanly |
| Querying non-existent FS | `FileSystemNotFoundException` from `getFileSystem(URI)` | Do not confuse getter with factory |
| Archive missing and create disabled | `IOException` / `NoSuchFileException` | Enable `create` when genuinely intending to create new |
| Existing file is not a valid ZIP | `ZipException` or `IOException` | Do not trust `.zip` extension alone |
| No permission to write archive | `AccessDeniedException` or `IOException` | Report actual permissions; do not elevate privileges |
| Using ZIP `Path` after `close` | `ClosedFileSystemException` | Use only within open FS lifecycle |
| Different providers when combining `Path`s | `ProviderMismatchException` | Obtain paths from the right FS; use `Files.copy` to transfer files |
| Invalid `env` option | `IllegalArgumentException` | Use properties documented as supported by the ZIP provider |
| Entry path does not exist | `NoSuchFileException` | Check structure and handle exception |
| Entry already exists with `CREATE_NEW` | `FileAlreadyExistsException` | Do not overwrite; rename or report conflict |
| Archive close/write fails | `IOException` | Do not assume data is durable; have recovery/cleanup |
| Untrusted ZIP input | May fail decompression, exhaust memory, overload I/O | Enforce entry count/size limits and validation |

**Catch errors according to business logic.** A program receiving `ZipException` should not pretend the archive is "empty"; the archive may be corrupt or use a format/metadata rejected by the provider. Never create a new ZIP overwriting an existing file when the input cannot be read.

### 10.1. Should Checked Exceptions Be Handled?

`FileSystems.newFileSystem(...)` and `Files` operations typically declare `IOException`. Using `throws IOException` in learning examples keeps them simple; in real applications, catch errors at file-operation boundaries to report accurately which file, which operation, and whether retry/recovery is possible.

Do not catch `Exception` and continue silently, because after a failed open there may be **no valid `FileSystem`** to retrieve entries from.

### 10.2. Minimal Runtime / Modular Application

When packaging an image with `jlink` or deploying a minimal runtime, the `jdk.zipfs` module may be omitted from the image. Then the ZIP overload may fail to find a provider even if the program compiled cleanly with Java 21.

For applications intending to support ZIP FS, **verify the runtime includes the `jdk.zipfs` module and that the provider service is recognized**, rather than assuming every Java distribution matches a full JDK. Do not use `--add-opens` or reflection to force access to internal implementations when public APIs suffice.

## 11. Security When Processing Untrusted ZIPs

A user-uploaded ZIP can contain huge numbers of entries, abnormal names, extremely high compression ratios, or metadata the program is unprepared to handle.

### 11.1. ZIP Slip / Path Traversal

If a custom extractor writes:

~~~java
Path output = outputRoot.resolve(entryName).normalize();
~~~

That is only **one syntactic step** in handling an entry name, **insufficient** for building a safe extractor when an attacker can manipulate symlinks/directories or supply abnormal paths. You must check that the path lies within the allowed root via `Path.startsWith(Path)`, validate path segments and symbolic link policies, create directories/write files using race-resistant mechanisms, and avoid overwriting sensitive files.

Notably, Java SE 21 `jdk.zipfs` documentation states the provider **does not support opening an existing ZIP containing entries with `"."` or `".."` name components**. Still, do not treat the provider rejecting one class of ZIPs as a **comprehensive security solution** for all extract/copy risks. Extraction code must still enforce clear boundaries and access controls.

### 11.2. ZIP Bombs and Resource Limits

A small archive can decompress to massive amounts of data, or contain millions of entries. If scanning/reading/copying every entry automatically:

- Limit the number of entries and total decompressed bytes.
- Limit individual entry size, path depth, total CPU/processing time, and memory.
- Do not load an entire entry into a `String` if it could be huge; use bounded streaming I/O.
- Verify source, checksums/signatures when workflows require it.
- Reject/limit archives with invalid or excessive metadata before feeding them into production pipelines.

`FileSystems.newFileSystem(...)` **does not automatically provide an anti-ZIP-bomb policy** for your business logic.

### 11.3. A ZIP Is Not an Access-Control Sandbox

An entry `/docs/hello.txt` in ZIP FS has its own path, yet the ZIP file itself still resides on the physical filesystem. Do not treat the `"/"` root inside a ZIP as a process security boundary; mounting a ZIP via the API does not isolate the application's read/write permissions from other files on the OS.

NIO.2 provides a **convenient access structure**, not a "security container" or virtual machine. Filesystem permissions, validation, and application policies remain foundational.

## 12. Choosing Between `FileSystems.newFileSystem` and `ZipFile`

Different Java APIs solve different goals:

| Need | Suitable Approach | Why |
| --- | --- | --- |
| Only reading entry listings in a ZIP | `ZipFile` or ZIP FS | `ZipFile` is direct; ZIP FS unifies with `Files/Path` |
| One-pass reading of a ZIP from a stream | `ZipInputStream` | Fits sequential stream processing without mounting an FS |
| Creating/editing multiple files/dirs in a ZIP | `FileSystems.newFileSystem` with ZIP provider | Familiar `Files` operations on ZIP entries |
| Wanting `Files.walk`, `Files.copy` inside a ZIP | ZIP FS | Avoids writing manual entry-name mapping layers |
| Needing provider-specific configuration | `newFileSystem(URI/Path, env)` | Provider-driven environment |
| Needing byte/metadata-exact artifact packaging | Consider `ZipOutputStream` or dedicated build tools | ZIP FS does not guarantee entry order, metadata, compression, or reproducibility for all needs |
| Accessing JAR resource URLs | `ClassLoader.getResource` or resource APIs | No need to mount a ZIP manually when loading classpath resources |

`ZipFile` and `ZipInputStream` **are not obsolete APIs**; they remain very useful. You do not have to use ZIP FS for every case, but ZIP FS is a great choice when the primary task is **`Path`/`Files` operations inside an archive**.

## 13. Testing ZIP Filesystem Creation Properly

To avoid tests that depend on the environment or user directories:

1. Create a fresh temporary directory using `Files.createTempDirectory(...)`.
2. Choose a **non-existent** `example.zip` name inside this directory.
3. Open with `FileSystems.newFileSystem(zip, Map.of("create","true"))`.
4. Create entries inside the ZIP and read them back while the FS is open.
5. Close the FS via try-with-resources; confirm the ZIP file exists on the default FS.
6. Reopen with `FileSystems.newFileSystem(zip, Map.of())` and read the entry.
7. Copy an entry out to a new path on the default FS and compare bytes or strings.
8. Exercise the `URI` overload using a **different** ZIP name.
9. Clean up all temporary files after closing resources.
10. Test exception cases in dedicated test cases—e.g., corrupt archive, existing entry, missing provider, path after close.

**Never test against a production archive and overwrite it.** ZIP FS can rewrite the archive on close, so testing on user files is dangerous.

### 13.1. Testing Duplicate-Entry Creation Failure

To test `CREATE_NEW`, create an entry and then attempt to write the same name with `CREATE_NEW` in a separate test expecting `FileAlreadyExistsException`. Do not alter the main runnable demo to rely on exceptions as part of normal flow.

### 13.2. Testing Invalid ZIPs

You can create a text file with a `.zip` extension in a temp directory and attempt to open it; you should **expect opening to fail**, and never use `"create"=true` to silently overwrite it. Whether the exact error is `ZipException` or another `IOException` subtype depends on the provider.

### 13.3. Cross-Platform Output

In the main example, we print the scheme and logical booleans rather than printing absolute workspace paths; this keeps stdout stable. Results were tested on a full JDK 21, but on a runtime missing `jdk.zipfs`, FS creation can legitimately fail. A good tutorial distinguishes **verified outputs in a test environment** from **API guarantees across all providers**.

## 14. Exercises with Answers

**Exercise 1.** What type of object do `Path.of("example.zip")` and `zipfs.getPath("/docs/a.txt")` both refer to?

**Answer:** Both are `Path`s, but they belong to **two different filesystems**. The first path is the ZIP file on the default FS; the second path is an entry inside the ZIP FS.

**Exercise 2.** Under what condition does `FileSystems.newFileSystem(zip, Map.of("create","true"))` create an archive?

**Answer:** With the ZIP provider, when the archive **does not yet exist**. If a valid ZIP already exists, `create=true` does not imply exclusive creation; conflicts must be handled separately.

**Exercise 3.** Why shouldn't you call `Files.createTempFile("x", ".zip")` and automatically open a ZIP FS with `create=true`?

**Answer:** The newly created empty file **already exists** yet is not a valid ZIP archive. `create=true` does not promise to fix empty/corrupt files.

**Exercise 4.** `FileSystems.newFileSystem(URI, Map)` has existed since Java 7; what about `FileSystems.newFileSystem(Path, Map)`?

**Answer:** The `Path + Map` overload was added later (Java 13) and is present in Java 21. This is an important version distinction when studying a Java 7 topic on a modern JDK.

**Exercise 5.** Does `"encoding"` in the ZIP env determine the charset of `Files.readString`?

**Answer:** No. It governs **entry names**; text content must specify a charset when reading/writing if explicitness is desired.

**Exercise 6.** Should `FileSystems.getDefault()` be closed at the end of a ZIP-reading helper?

**Answer:** No. Only a separately opened ZIP `FileSystem` should be managed/closed according to the application's lifecycle.

**Exercise 7.** Can you continue calling `Files.readString(inside)` after closing the ZIP FS that created `inside`?

**Answer:** You should not. The path's filesystem is closed; I/O may throw `ClosedFileSystemException`. Reopen and create a new path.

**Exercise 8.** How do you copy `/a.txt` inside a ZIP to `a.txt` on the default filesystem?

**Answer:** Create `Path source = zipfs.getPath("/a.txt")`, `Path destination = outputDir.resolve("a.txt")`, and then call `Files.copy(source, destination)` while the FS is open, handling permissions/name collisions.

**Exercise 9.** Does `FileSystems.getFileSystem(uri)` create a new ZIP when the archive is not yet open?

**Answer:** No. It looks up an existing `FileSystem` by URI; `newFileSystem` is the factory that creates a new instance.

**Exercise 10.** What is the difference between `FileSystemAlreadyExistsException` and `FileSystemNotFoundException`?

**Answer:** The first can occur when **creating an instance that already exists** for the URI/provider; the second occurs when **fetching a non-existent instance** via the getter.

**Exercise 11.** Does mounting a ZIP as a `FileSystem` turn it into a sandbox?

**Answer:** No. A ZIP filesystem is a provider representing archive contents as paths; it does not replace OS permissions or untrusted entry-name validation.

**Exercise 12.** When extracting millions of entries from a heavily compressed ZIP, does `FileSystems.newFileSystem` automatically cap total decompressed bytes?

**Answer:** There is no such business-level guarantee. The application must enforce resource limits, path checks, and error handling to prevent ZIP bombs.

**Exercise 13.** Why must you close the ZIP FS before deleting the physical archive during cleanup?

**Answer:** The `FileSystem` may hold handles and need to finalize writes on close. Deleting the archive while open can fail or jeopardize data integrity, especially on Windows.

**Exercise 14.** Can `Path.of("/docs/hello.txt")` be used instead of `zipfs.getPath("/docs/hello.txt")`?

**Answer:** Not if you want the ZIP entry. `Path.of` targets the default filesystem, which may find a completely different file or nothing at all.

**Exercise 15.** If `report.zip` is corrupt, should a program catch `IOException` and recreate an empty archive with the same name?

**Answer:** Not automatically. Doing so could destroy data. Report the error and follow an explicit backup/recovery policy.

## 15. Code Review Checklist

- [ ] Clearly distinguish the ZIP archive **file path** in the default FS from the **entry path** in the ZIP FS.
- [ ] Select the appropriate `FileSystems.newFileSystem` overload for your JDK/needs.
- [ ] Use env `"create"="true"` only when intending for the ZIP provider to create a missing archive.
- [ ] Do not treat `create=true` as an "exclusive archive-name creation" or a transaction.
- [ ] Obtain entry `Path`s via `zipfs.getPath(...)`, not `Path.of(...)`.
- [ ] Use try-with-resources for `FileSystem`s opened by the application.
- [ ] Do not perform I/O through a ZIP FS path after closing it.
- [ ] When listing/walking entries, close `Stream<Path>` properly.
- [ ] For text files, separate the entry-name charset `"encoding"` from the content charset.
- [ ] Use `CREATE_NEW` if overwriting existing entries is disallowed.
- [ ] Verify the `jdk.zipfs` provider/module when running on custom runtimes.
- [ ] Handle `ProviderNotFoundException`, `IOException`, `FileSystemAlreadyExistsException`, and other errors semantically.
- [ ] For critical archives, plan write/staging/recovery and manage concurrent writers.
- [ ] Limit entry count/decompressed bytes and validate paths when reading untrusted ZIPs.
- [ ] Do not treat ZIP FS as a sandbox; enforce OS permissions and security policies.
- [ ] Test against dedicated temporary archives, verifying reopening and contents after close.
- [ ] Apply only ZIP/NIO.2 knowledge still supported on modern Java, avoiding legacy APIs.

## 16. Official Documentation (Java SE 21)

- [FileSystems](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileSystems.html): `newFileSystem` factories, `getDefault`, `getFileSystem`, `URI` and `Path` overloads.
- [FileSystem](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileSystem.html): provider, `getPath`, `close`, `isOpen`, `isReadOnly`.
- [Path](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html): path binding to filesystem and relative/absolute paths.
- [Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): read/write/copy/list/walk and resource rules.
- [Module `jdk.zipfs`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.zipfs/module-summary.html): ZIP provider, `jar` scheme, `create`, `encoding`, `compressionMethod`, POSIX attribute options, and ZIP entry limits.
- [FileSystemProvider](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html): provider model and FS creation.
- [ProviderNotFoundException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/ProviderNotFoundException.html): provider missing.
- [FileSystemAlreadyExistsException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileSystemAlreadyExistsException.html): instance conflict.
- [ClosedFileSystemException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/ClosedFileSystemException.html): using a closed file system.

**Conclusion:** `FileSystems.newFileSystem` is not just for "creating a ZIP file"—it opens a **new `FileSystem` space through a provider**. With `jdk.zipfs`, a program can use `Path` and `Files` to read/write archive contents, close to finalize work, and then reopen. Using the right API is only the first step: you must choose the overload for your version, understand provider properties, distinguish ZIP paths from OS paths, manage `close`, and handle untrusted ZIPs safely.
