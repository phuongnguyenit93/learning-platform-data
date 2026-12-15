# Java 7 — FileSystem and ZIP: Closing a FileSystem and the Lifecycle of Related Paths

## 1. Lesson Objectives

In NIO.2, `java.nio.file.FileSystem` is not merely a "path"—it is **an open file system** managed by a `FileSystemProvider`. A `FileSystem` creates `Path` objects, provides APIs for accessing entries, and has a clear **lifecycle**: open, use, and then close if it is a closeable `FileSystem`.

Specifically, Java can **mount a ZIP or JAR file as a `FileSystem`** via the `jdk.zipfs` provider. You can then manipulate entries inside the archive using `Files.createDirectories`, `Files.writeString`, `Files.copy`, `Files.readString`, `Files.walk`, and many regular NIO.2 APIs, provided the `FileSystem` owning those `Path`s remains open.

A common mistake is:

1. Create a ZIP `FileSystem` inside `try-with-resources`.
2. Obtain a `Path` to an entry inside the ZIP.
3. Exit the `try` block, closing the `FileSystem`.
4. Continue using the old `Path` with `Files.readString` or `Files.newInputStream`.
5. Encounter **`ClosedFileSystemException`** even though the `Path` object still exists in Java.

This lesson focuses on how to **close a `FileSystem` and understand the lifecycle of related `Path`s**, not just how to zip/unzip files. The core concepts date from **Java 7** and remain applicable in **Java 17+**; examples use modern APIs such as `Path.of`, `Files.writeString`, and `Map.of`.

After this lesson, you will be able to:

- Distinguish the **default `FileSystem`** from an **application-mounted `FileSystem`**.
- Identify who **owns the responsibility to close** versus who only **borrows** a `FileSystem`.
- Use `try-with-resources` to avoid leaking ZIP `FileSystem`s, channels, and streams.
- Recognize `ClosedFileSystemException` and the effect of closing on old `Path`s.
- Reopen a ZIP and create **fresh `Path`s** instead of reusing `Path`s from a closed instance.
- Understand `FileSystems.newFileSystem(...)`, `FileSystems.getFileSystem(URI)`, and mount conflicts.
- Design APIs that return durable data rather than returning `Path`s with unclear lifetimes.
- Handle close errors, concurrency, cross-provider copying, and test portability.

## 2. Model: `FileSystem`, `FileSystemProvider`, and `Path`

Relationship structure:

```text
FileSystems.getDefault()
    └── Default FileSystem (file:///, OS provider)
          ├── Path.of("C:/data/report.txt") or Path.of("/data/report.txt")
          ├── Files.newInputStream(path)
          └── Always open; must never be closed with close()

FileSystems.newFileSystem(jarUri, env)
    └── ZIP FileSystem (jar:..., jdk.zipfs provider)
          ├── zip.getPath("/docs/readme.txt") ──► ZIP Path
          ├── zip.getPath("/images/logo.png")  ──► ZIP Path
          ├── DirectoryStream/Stream/Channel from ZIP Path
          └── zip.close() ──► FileSystem closed
                                   └── I/O from old ZIP Paths is no longer usable
```

`FileSystem` is a factory for `Path`, `PathMatcher`, views/stores, and other objects, while `Files` executes operations via the `Path`'s provider.

### 2.1. A `Path` Is Always Bound to One `FileSystem`

```java
Path local = Path.of("notes.txt");
FileSystem localFs = local.getFileSystem();
```

This is a **snippet inside a method** importing `java.nio.file.Path` and `java.nio.file.FileSystem`. `local` belongs to the default `FileSystem` in normal environments.

For a ZIP:

```java
Path entry = zipFs.getPath("/notes.txt");
FileSystem entryFs = entry.getFileSystem();
```

This is a snippet with an open `FileSystem zipFs` variable. `entryFs == zipFs` indicates the entry belongs to that ZIP `FileSystem`. Identical strings `"/notes.txt"` do not mean two `Path`s from two different providers point to the same object.

### 2.2. A `Path` Is an Object, Not an Open File Descriptor

A `Path` **represents an address** under the rules of the `FileSystem` it belongs to. It does not automatically open the file or snapshot file contents at creation time.

For example:

```java
Path entry = zipFs.getPath("/docs/readme.txt");
System.out.println(entry.getFileSystem() == zipFs);
```

This is a snippet requiring an open `zipFs`. When the ZIP `FileSystem` closes, the `entry` variable **does not automatically turn `null` or get immediately collected by the Java garbage collector**. Yet the old `Path` object remains bound to the **closed `FileSystem`**, and accessing the filesystem through it must respect the closed state.

This differs from `Path`s of the default `FileSystem`: closing **a ZIP** does not invalidate `Path.of(...)` objects belonging to the default `FileSystem`.

## 3. What Java SE 17 Guarantees When Closing a `FileSystem`

The `FileSystem.close()` Javadoc specifies:

1. **A newly created `FileSystem` starts in the open state.**
2. After a `FileSystem` closes, further attempts to access that filesystem via its methods or objects bound to it throw **`ClosedFileSystemException`**.
3. If the `FileSystem` is **already closed**, calling `close()` again **has no effect**.
4. Closing a `FileSystem` closes any **channels, directory streams, watch services, and other closeable resources** associated with that `FileSystem`.
5. `close()` may throw **`IOException`**.
6. **The default `FileSystem` cannot be closed**; attempting to call `close()` may throw `UnsupportedOperationException`.
7. A `FileSystem` may be used by multiple threads, though how concurrent closing while another thread accesses it is handled is **provider-specific** — there is no guarantee of immediate termination or non-blocking behavior.

### 3.1. Checking State with `isOpen()`

```java
boolean currentlyOpen = zipFs.isOpen();
```

This is a snippet with `FileSystem zipFs`. `isOpen()` reads the current state. However, **checking beforehand does not guarantee the next operation will succeed** if another thread can close the `FileSystem` right after the check.

If code requires "open for the entire working duration," **manage ownership/lifetime** across threads rather than relying solely on a boolean check.

### 3.2. `close` Affects More Than Just the `FileSystem` Object

Several resources can be linked:

```text
Open ZIP FileSystem
├── ZIP Path A
├── ZIP Path B
├── SeekableByteChannel created from Path A
├── DirectoryStream iterating a folder inside the ZIP
└── Stream<Path> created from Files.walk(...)
```

When the `FileSystem` closes, linked resources may be closed per contract. Reusing them after the `FileSystem` closes will fail or become invalid. Do not promise code can still read remaining buffered data after `close`: low-level/method-specific behavior is implementation-dependent and not an I/O contract to rely on.

### 3.3. `close` Can Perform Real I/O

With the JDK's ZIP `FileSystem`, closing can involve **finalizing changes in the archive**. Disk write errors, running out of space, permission loss, or provider failures can cause `close()` to throw `IOException`. Thus, do not treat "exited the `try` body" as meaning the final archive is guaranteed valid in all cases.

Never open a ZIP as a `FileSystem` and forget to close it, as that can leak resources and delay/prevent archive finalization. Conversely, **do not close too early** while operations using ZIP `Path`s are still pending.

## 4. The Default `FileSystem` Differs from a ZIP-Mounted `FileSystem`

### 4.1. The Default `FileSystem` Is Always Open

```java
FileSystem defaultFs = FileSystems.getDefault();
System.out.println(defaultFs.isOpen()); // true
```

This is a Java 17+ snippet inside a method importing `FileSystem`/`FileSystems`. Per the Java SE 17 contract, the `FileSystem` created by the default provider is **always open**. Never write:

```java
try (FileSystem fs = FileSystems.getDefault()) {
    // Do not treat the default FS as a resource you own.
}
```

This is an **anti-pattern** to recognize. Try-with-resources will attempt to call `close()` upon exit, yet the default `FileSystem` **does not support closing** and `UnsupportedOperationException` may be thrown. Never add a "catch and ignore" workaround to legitimize improper ownership.

### 4.2. ZIP/Custom `FileSystem`s Usually Need to Be Closed

```java
URI archiveUri = URI.create("jar:" + archivePath.toUri());

try (FileSystem zipFs = FileSystems.newFileSystem(
        archiveUri, Map.of())) {
    Path entry = zipFs.getPath("/docs/readme.txt");
    String text = Files.readString(entry, StandardCharsets.UTF_8);
    System.out.println(text);
}
```

This is a snippet **inside a method**, requiring `Path archivePath` pointing to an **existing** ZIP/JAR, the `jdk.zipfs` provider available, imports for `URI`, `FileSystem`, `FileSystems`, `Files`, `Path`, `Map`, `StandardCharsets`, and `IOException` handling. The ZIP `FileSystem` was **created in this scope**, so it should be **closed in this same scope**.

### 4.3. Why Do the Two Cases Have Different Lifecycles?

The default `FileSystem` is the JVM's shared I/O environment. Regular `Path.of(...)` calls are managed by the default provider; if anyone could close it at will, the JVM could no longer use regular file paths. Therefore, the contract forbids closing the default FS.

By contrast, a mounted ZIP/custom `FileSystem` has **dedicated resources and scope**. You can have one ZIP `FileSystem` instance for archive A and another instance for archive B. When work on archive A completes, closing instance A releases its resources; archive B and the default `FileSystem` are unaffected.

**Distinguish clearly:** "the `FileSystem`'s provider" and "a `FileSystem` instance object" are not the same. Closing one ZIP `FileSystem` does not destroy the global provider class; you can create new instances per provider policy.

## 5. ZIP `FileSystem`: Mounting a ZIP File as a `Path` Tree

In JDK 17, the **`jdk.zipfs`** module supplies the ZIP/JAR `FileSystem` provider. It presents entries inside an archive as a file system; the URI scheme identifying the provider is **`jar`**.

### 5.1. URI for a ZIP `FileSystem`

```java
Path archive = Path.of("data", "lessons.zip").toAbsolutePath();
URI uri = URI.create("jar:" + archive.toUri());
```

This is a snippet inside a method importing `Path` and `URI`. For example, `archive.toUri()` may return `file:///.../lessons.zip`, yielding the ZIP `FileSystem` URI `jar:file:///.../lessons.zip`.

**Do not confuse the URI of the whole `FileSystem` with the URI of a single entry** inside the ZIP. An entry can be represented by a URI like `jar:file:///.../lessons.zip!/docs/readme.txt`, depending on the provider. When creating a `FileSystem` from a URI, pass the **archive URI** in the exact format required by the provider.

### 5.2. Creating a New ZIP with `create=true`

```java
Path workDir = Files.createTempDirectory("zip-demo-");
Path archive = workDir.resolve("lesson.zip"); // Does not exist yet.
URI uri = URI.create("jar:" + archive.toUri());

try (FileSystem zipFs = FileSystems.newFileSystem(
        uri, Map.of("create", "true"))) {
    Path entry = zipFs.getPath("/docs/readme.txt");
    Files.createDirectories(entry.getParent());
    Files.writeString(entry, "hello zip", StandardCharsets.UTF_8);
}
```

This is a **snippet inside a method** importing `FileSystem`, `FileSystems`, `Files`, `Path`, `URI`, `Map`, `StandardCharsets`, and handling `IOException`. Use a **non-existent** ZIP `Path`; the `"create"="true"` property asks the ZIP provider to create the archive if absent. Afterward, clean up `archive` and `workDir` in an appropriate scope/`finally`.

**Common mistake:** creating a file via `Files.createTempFile("...", ".zip")` (which produces an **already-existing** empty file) and thinking `"create"="true"` always turns that empty file into a valid ZIP. With the ZIP provider, an existing file that is not a valid archive can be rejected; create a temporary directory first, then pick a **non-existent archive name**.

### 5.3. Opening an Existing ZIP

```java
try (FileSystem zipFs = FileSystems.newFileSystem(
        archiveUri, Map.of())) {
    Path entry = zipFs.getPath("/docs/readme.txt");
    System.out.println(Files.readString(entry));
}
```

This is a snippet where `archiveUri` is a valid `jar:...` URI and the ZIP already exists. `Map.of()` is an environment that does not request creating a new archive. If the archive is corrupt, unreadable, or the provider is missing, mounting can fail.

### 5.4. Which Properties Are Provider-Specific?

`"create"`, `"encoding"`, and other ZIP properties are documented in the `jdk.zipfs` module documentation. They are **not universal properties across every `FileSystemProvider`**. A custom provider may use different configuration keys or reject those keys.

A custom JDK runtime packaged with `jlink` might **exclude the `jdk.zipfs` module**. Without a provider supporting the `jar` scheme, `FileSystems.newFileSystem(archiveUri, env)` can throw `ProviderNotFoundException`. Never hardcode an assumption that every Java runtime definitely includes the ZIP provider.

## 6. Complete Java 17+ Program — Close, Old `Path`, Reopen

The following example creates an archive in a temporary directory; while the ZIP `FileSystem` is open, it writes and reads an entry. It attempts to mount a **duplicate URI** to demonstrate conflict, then closes the `FileSystem` and shows that the old `Path` cannot be read. Finally, it reopens the archive to obtain a **fresh `Path`** and reads the persisted content.

**File: `ZipLifecycleDemo.java`**

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.ClosedFileSystemException;
import java.nio.file.FileSystem;
import java.nio.file.FileSystemAlreadyExistsException;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class ZipLifecycleDemo {
    public static void main(String[] args) throws IOException {
        Path temporaryDirectory = Files.createTempDirectory("zip-lifecycle-demo-");
        Path archive = temporaryDirectory.resolve("lessons.zip");
        URI archiveUri = URI.create("jar:" + archive.toUri());
        FileSystem original = null;
        Path oldEntry = null;

        try {
            try (FileSystem zip = FileSystems.newFileSystem(
                    archiveUri, Map.of("create", "true"))) {
                original = zip;
                oldEntry = zip.getPath("/docs/readme.txt");
                Files.createDirectories(oldEntry.getParent());
                Files.writeString(oldEntry, "hello zip", StandardCharsets.UTF_8);

                System.out.println("zip open = " + zip.isOpen());
                System.out.println("entry content = " +
                        Files.readString(oldEntry, StandardCharsets.UTF_8));
                System.out.println("entry belongs to zip = " +
                        (oldEntry.getFileSystem() == zip));
                System.out.println("lookup returns same mount = " +
                        (FileSystems.getFileSystem(archiveUri) == zip));
                try {
                    FileSystems.newFileSystem(archiveUri, Map.of());
                    System.out.println("second mount = unexpected");
                } catch (FileSystemAlreadyExistsException expected) {
                    System.out.println("second mount = FileSystemAlreadyExistsException");
                }
            }

            System.out.println("original zip closed = " + !original.isOpen());
            try {
                Files.readString(oldEntry, StandardCharsets.UTF_8);
                System.out.println("old path read = unexpected");
            } catch (ClosedFileSystemException expected) {
                System.out.println("old path read = ClosedFileSystemException");
            }

            System.out.println("archive exists on default = " +
                    Files.isRegularFile(archive));
            try (FileSystem reopened = FileSystems.newFileSystem(
                    archiveUri, Map.of())) {
                Path freshEntry = reopened.getPath("/docs/readme.txt");
                System.out.println("reopened reads = " +
                        Files.readString(freshEntry, StandardCharsets.UTF_8));
                System.out.println("fresh entry belongs to reopened = " +
                        (freshEntry.getFileSystem() == reopened));
                System.out.println("old path still closed = " +
                        !oldEntry.getFileSystem().isOpen());
            }
            System.out.println("default filesystem open = " +
                    FileSystems.getDefault().isOpen());
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(temporaryDirectory);
        }
    }
}
```

Compile and run with JDK 17+ (with the `jdk.zipfs` module):

```bash
javac --release 17 ZipLifecycleDemo.java
java ZipLifecycleDemo
```

**Stdout tested on Windows/JDK 24 with the ZIP provider available:**

```text
zip open = true
entry content = hello zip
entry belongs to zip = true
lookup returns same mount = true
second mount = FileSystemAlreadyExistsException
original zip closed = true
old path read = ClosedFileSystemException
archive exists on default = true
reopened reads = hello zip
fresh entry belongs to reopened = true
old path still closed = true
default filesystem open = true
```

**Step-by-step explanation of the results:**

1. `zip open = true` — the ZIP `FileSystem` instance is open inside try-with-resources.
2. `entry content = hello zip` — a `Path` belonging to the ZIP `FileSystem` can read/write the entry while the filesystem remains open.
3. `entry belongs to zip = true` — `oldEntry.getFileSystem()` is the `zip` object itself.
4. `lookup returns same mount = true` — in the JDK ZIP provider for the mounted URI, `FileSystems.getFileSystem(archiveUri)` returns the **already-open instance**, without creating a new `FileSystem`.
5. `second mount = FileSystemAlreadyExistsException` — trying `newFileSystem` with **the same URI while the old mount is still active** is rejected. Do not use exceptions as an uncoordinated ownership-sharing mechanism.
6. After leaving the `try` block, `original zip closed = true`.
7. The `oldEntry` object still exists, yet `Files.readString(oldEntry)` throws `ClosedFileSystemException`, which is caught and printed.
8. `archive exists on default = true` — the ZIP **remains a real archive file** on the default filesystem; closing the ZIP view does not delete the archive.
9. `reopened reads = hello zip` — reopening the archive creates a new ZIP `FileSystem` and reads back the written data accurately.
10. `fresh entry belongs to reopened = true` — the new `Path` belongs to the **new `FileSystem`**.
11. `old path still closed = true` — reopening the archive **does not revive the old `Path`**; it remains bound to the closed object.
12. `default filesystem open = true` — closing the ZIP has no effect on the default filesystem.

**Note on test scope:** The program used the **JDK 24 ZIP provider** on Windows. The general `FileSystem` contract states that closing causes I/O on old `Path`s to fail; duplicate URI and URI lookup details were verified with the ZIP provider in the test environment, and post-close URI lookup behavior is **provider-dependent**. If the ZIP provider is missing, temp-dir write permission is lacking, or the archive is corrupt, the program may fail during mount/read/write/close.

### 6.1. Why Does the Code Keep `original` and `oldEntry` Outside the `try` Block?

It **intentionally retains references** to the `FileSystem` and `Path` past the closing scope in order to demonstrate the lifecycle error. This is **not** a recommended design pattern for production apps; section 10 presents better patterns.

### 6.2. Why Does `archive` Differ from `oldEntry`?

`archive` is a `Path` belonging to the **default filesystem**, pointing to the ZIP file on disk. `oldEntry` is a `Path` belonging to the **ZIP `FileSystem`**, pointing to an entry inside the archive. Closing the ZIP `FileSystem` terminates entry access via `oldEntry`, yet **does not** stop the default filesystem's `archive` `Path` from working.

### 6.3. Why Does `finally` Delete After Closing the Mounts?

If you delete a ZIP archive while a ZIP `FileSystem` is still open, some OSes reject the deletion due to an active handle; others permit it with different semantics. The example deletes the archive **after** the TWR blocks have closed. The `finally` block deletes only the temporary directory/file created by the program itself, never user data.

## 7. After Closing: `Path` Remains an Object Without Provider Access

**Core point:** The Java `Path` object has no `close()` method, and GC does not automatically turn every `Path` of a closed `FileSystem` into `null`. However, the `Path` is **bound to the old provider object**, so I/O through it is no longer valid.

```java
Path stale;
FileSystem opened = FileSystems.newFileSystem(zipUri, Map.of());
try {
    stale = opened.getPath("/data/items.txt");
} finally {
    opened.close();
}
Files.readString(stale); // May throw ClosedFileSystemException.
```

This is a snippet **intentionally demonstrating failure behavior**, assuming an existing ZIP and `IOException` handling. Do not use this structure in an app if you still need to read the file after closing.

### 7.1. Which Operations Must Not Be Called After `close`?

Do not use a `Path` from a closed `FileSystem` for:

- `Files.readString`, `Files.writeString`, `Files.newInputStream`, `Files.newOutputStream`.
- `Files.newByteChannel`, `Files.copy`, `Files.move`, `Files.delete`.
- `Files.list`, `Files.walk`, `Files.newDirectoryStream`.
- `Files.readAttributes` or obtaining attribute views/stores of the closed file system.
- Opening a `WatchService` bound to the closed `FileSystem`.

Per the contract, operations that **access the filesystem** on objects bound to a closed instance throw `ClosedFileSystemException`. Purely syntactic/string operations on `Path`, such as `getFileName` or `toString`, may still succeed in some implementations, yet **do not restore I/O capability** and must not be used as proof the `FileSystem` is still open.

### 7.2. Do Not Use `Files.exists` to Distinguish Closed from Missing

```java
boolean exists = Files.exists(stalePath);
```

This is an illustrative snippet with `Path stalePath`. `Files.exists` can return `false` **when existence cannot be determined**, not only when the file genuinely does not exist. Hence, never use `Files.exists(stalePath) == false` to conclude an entry was deleted; with a closed ZIP `FileSystem`, lifecycle state must be checked via `stalePath.getFileSystem().isOpen()` along with proper I/O exception handling.

**Do not silently turn `ClosedFileSystemException` into "file not found."** This exception usually indicates an API returned a `Path` beyond the `FileSystem`'s lifetime or another component closed a shared mount.

### 7.3. Closing and Reopening Does Not Revive a Stale `Path`

```java
Path oldPath = firstZip.getPath("/data/items.txt");
firstZip.close();

try (FileSystem secondZip = FileSystems.newFileSystem(zipUri, Map.of())) {
    Path newPath = secondZip.getPath("/data/items.txt");
    // Only use newPath within the scope where secondZip is open.
}
```

This is a snippet inside a method where `FileSystem firstZip` is initially open, `URI zipUri` is valid, and the ZIP exists. If the provider allows reopening the same URI, `newPath` belongs to the new instance; `oldPath` remains bound to the closed instance.

`Path`s with identical display strings do not mean identical filesystem identity. `Path.equals` and `Path.compareTo` are not reliable ways to prove two entries in two different `FileSystem` instances represent the same data object.

## 8. Ownership Rules: Who Is Allowed to Close a `FileSystem`?

### 8.1. Whoever Creates the Resource Usually Owns It

A simple rule:

- A function that directly **calls `newFileSystem`** is normally the **owner** and is responsible for closing it.
- A function that receives a `FileSystem` or `Path` as a parameter normally **borrows** it for use while the caller keeps the resource alive.
- A function calling `FileSystems.getFileSystem(uri)` normally obtains a **reference to an existing instance**, and does not automatically gain the right to close it.
- The default `FileSystem` is the JVM's **shared singleton**, which nobody should close.

Interface example:

```java
static String readEntry(FileSystem archive, String name) throws IOException {
    Path entry = archive.getPath(name);
    return Files.readString(entry);
}
```

This is a **complete method inside a class** importing `FileSystem`/`Path`/`Files`/`IOException`. The method **does not call `archive.close()`** because it only borrows the `FileSystem`. The caller must keep `archive` open for the entire time `readEntry` runs.

### 8.2. Closing a Shared `FileSystem` Breaks Other Consumers

Suppose service A mounts an archive and shares `FileSystem zip` with services B and C. If B closes `zip` after finishing one request, C may be mid-read on a ZIP `Path` and encounter unexpected failures. The `FileSystem` Javadoc allows concurrent use across threads, yet closing concurrently with active operations is **provider-specific** and can block/wait or cause other failures.

To prevent this:

1. Define mount ownership at a high layer, e.g., `ArchiveManager`.
2. Give all workers an explicit **lease/lifetime scope**, forbidding them from closing the shared `FileSystem`.
3. The owner closes only after no workers remain active; use synchronization or ref-counting/leases per your design.
4. Do not pass a borrowed `Path` onto an asynchronous queue without keeping the `FileSystem` alive long enough.
5. Do not try to "fix" concurrency by calling `zip.isOpen()` right before each operation; a race still exists between check and use.

### 8.3. When Should You Avoid Sharing a `FileSystem`?

If you only read one file from an archive and return a `String`, the simplest approach is **short mount, immediate read, return data**, closing within the same method. For applications reading many entries sequentially, a shared mount can work if lifecycle is centrally managed.

Never pick a shared mount just to "save one `try` line" without a clear owner and shutdown contract.

## 9. Anti-Pattern: Returning a `Path` and Closing Before the Caller Uses It

**Wrong:**

```java
static Path findEntry(URI archiveUri) throws IOException {
    try (FileSystem fs = FileSystems.newFileSystem(
            archiveUri, Map.of())) {
        return fs.getPath("/docs/readme.txt");
    }
}
```

The method returns a `Path` and closes `fs` **before the caller receives the result**. The caller gets a Java-type-valid `Path`, yet `Files.readString(result)` cannot access the archive because the `FileSystem` is already closed.

This is an **anti-pattern** example, not a usable helper for reading files after return.

### 9.1. Correct Pattern: Return Already-Read Data

```java
static String readArchiveText(URI archiveUri, String entryName)
        throws IOException {
    try (FileSystem fs = FileSystems.newFileSystem(
            archiveUri, Map.of())) {
        Path entry = fs.getPath(entryName);
        return Files.readString(entry, StandardCharsets.UTF_8);
    }
}
```

This is a **standalone Java 17+ method inside a class** importing `URI`, `FileSystem`, `FileSystems`, `Files`, `Path`, `StandardCharsets`, `Map`, and `IOException`. The caller receives a **`String` read before closing**, not a `Path` dependent on an already-closed mount.

### 9.2. Correct Pattern: Accept a Callback/Consumer Within the Open Scope

```java
static <T> T withZip(URI uri, Function<FileSystem, T> action)
        throws IOException {
    try (FileSystem fs = FileSystems.newFileSystem(uri, Map.of())) {
        return action.apply(fs);
    }
}
```

This is an **illustrative method** importing `java.util.function.Function` and NIO types. The callback runs **synchronously** inside the scope; it must not leak borrowed `Path`/`Stream`/channel objects outside if the resource is still needed. Because `Function` cannot throw checked `IOException`, real APIs often define a custom functional interface declaring `throws IOException`.

### 9.3. Correct Pattern: Return Self-Owned Data

If the caller needs deferred reading, consider these options:

- Return `byte[]` or `String` after completing the read (for moderately sized data).
- Copy the entry to a **temporary file in the default filesystem** before closing the ZIP; the caller manages cleanup of the temp file per contract.
- Return an object holding **archive URI + entry name**, paired with an `open/read` method that mounts within a fresh scope when needed.
- Return an **`AutoCloseable` handle object** created by a management layer, wrapping the `FileSystem` alongside a lease and explicit close control. Exercise caution when multiple callers share it.
- If returning a `Stream` or channel, keep the `FileSystem` alive at least until the `Stream`/channel closes; never close `fs` inside a stream-creating method and return a "live" stream.

The choice depends on data size, read frequency, memory budget, safety requirements, and resource-sharing needs.

## 10. Can an Old `Path` Be Cached for Later Use?

### 10.1. Do Not Cache ZIP `Path`s Across Mount Lifetimes

Wrong:

```java
Map<String, Path> cachedEntries = new HashMap<>();
try (FileSystem zip = FileSystems.newFileSystem(uri, Map.of())) {
    cachedEntries.put("readme", zip.getPath("/docs/readme.txt"));
}
// cachedEntries holds a Path belonging to a closed zip!
```

This is an illustrative snippet with `URI uri` and imports for `Map`/`HashMap`/`FileSystem`/`FileSystems`/`Path`. This cache causes lifecycle errors when accessed outside the scope.

### 10.2. Cache the Address Descriptor Instead of the `Path` Object

For an entry inside an archive, you can cache metadata such as:

```text
archiveUri: "jar:file:///.../lessons.zip"
entryName:  "/docs/readme.txt"
```

When reading is needed, open the ZIP `FileSystem` per owner policy and create `zipFs.getPath(entryName)` **inside the new scope**. If using `FileSystems.getFileSystem(uri)` to retrieve an existing mount, guarantee that the instance is managed by an owner and never closed by borrowing code.

**Be careful:** Caching the path does not guarantee the archive has not changed on disk. If content must match a specific version, track a checksum, signature, version ID, or immutable snapshot.

### 10.3. Do Not Reconstruct a ZIP `Path` via `Path.of(String)`

```java
Path wrong = Path.of("/docs/readme.txt");
```

This is an illustrative snippet. `Path.of` uses the **default filesystem** in ordinary contexts; it does **not** create a `Path` inside a ZIP merely because the string looks like a ZIP path. The right way is:

```java
Path insideZip = zipFs.getPath("/docs/readme.txt");
```

with `zipFs` open. A `Path` carries **provider identity**, not just a text string. Converting a ZIP `Path` to a `String` and passing it to `Path.of` loses the provider and can read the wrong local file or act in the wrong place.

## 11. `FileSystems.newFileSystem(URI, env)` and `getFileSystem(URI)`

### 11.1. `newFileSystem`: Creating a New Mount

```java
FileSystem zipFs = FileSystems.newFileSystem(
        archiveUri, Map.of());
```

This is a snippet with an existing ZIP archive and a valid URI. It asks the provider to create a new `FileSystem` per the API contract. In the JDK's ZIP provider, if the same ZIP URI **is already mounted by an instance**, a duplicate call normally throws `FileSystemAlreadyExistsException`.

### 11.2. `getFileSystem`: Obtaining an Existing Reference

```java
FileSystem existing = FileSystems.getFileSystem(archiveUri);
```

This is a snippet inside a method. It **does not create a new `FileSystem`**, instead asking the provider to look up an existing instance. If none matches, it may throw `FileSystemNotFoundException`. If the provider is not installed, it may throw `ProviderNotFoundException`.

**Who closes?** If a caller only obtains a reference via `getFileSystem`, do not treat that reference as automatic ownership. Closing it can break `Path`s/streams held by other components borrowing the same mount.

### 11.3. What Happens to Lookups After `close`?

The `FileSystems.getFileSystem(URI)` Javadoc states that after a `FileSystem` closes, whether the provider returns the closed instance or throws `FileSystemNotFoundException` is **provider-dependent**. If the provider supports reopening the same URI, calling `getFileSystem` after `close` (before a new mount exists) throws the corresponding exception.

**Do not enforce a rigid rule across all providers.** With current `jdk.zipfs`, users typically observe the mount removed from the registry upon `close`, allowing a subsequent `newFileSystem` on that URI; portable code, however, must rely on the provider's contract and handle exceptions gracefully.

### 11.4. What If Multiple Requests Try to Mount the Archive Simultaneously?

Two requests may invoke `newFileSystem(archiveUri, env)` at the same time:

- One request creates the mount successfully.
- The other request may hit `FileSystemAlreadyExistsException`.
- If the second request calls `getFileSystem` to borrow it, it must not close the instance owned by the first request.
- If the first request closes before the second finishes, the second request may hit `ClosedFileSystemException`.

Consequently, multi-request servers usually need a **mount manager or lock/lease**, not an unowned "try new, catch already exists, get, finally close" chain.

## 12. `Path` Overload vs `URI` Overload: Same Goal, Different Registry Semantics

Java SE 17 offers multiple factory methods:

```java
FileSystems.newFileSystem(URI uri, Map<String, ?> env);
FileSystems.newFileSystem(Path path, Map<String, ?> env);
FileSystems.newFileSystem(Path path);
```

These are **API description signatures**, not methods to declare in your code. They differ in how they select providers and manage instances.

### 12.1. `URI`-Based `FileSystem`

`newFileSystem(URI, env)` selects a provider by URI scheme, such as `jar` for the ZIP provider. With ZIP/JAR, this explicitly maps a URI to a mount that `getFileSystem(URI)` can look up in the provider's registry.

### 12.2. `Path`-Based `FileSystem`

`newFileSystem(Path, env)` looks for a provider that can interpret an **existing file** (e.g. a ZIP) as a `FileSystem`. This factory is convenient for opening archives by path, yet **do not assume `getFileSystem(URI)` returns an instance created via the `Path` overload**.

The `FileSystemProvider.getFileSystem(URI)` Javadoc specifies looking up `FileSystem`s created by the URI factory by scheme/URI; a `FileSystem` created via the `Path` factory is **not guaranteed to be returned by that lookup**.

### 12.3. Do Not Mix Both Factories to "Work Around" Duplicate Mounts

If an application uses the `Path` factory in one component and the `URI` factory in another, they may follow different ownership/registry rules. Do not treat being able to open via one overload as proof that two instances can safely modify the same archive concurrently. Multiple writers on the same ZIP file risk overwrites, races, or lost data.

**Principle:** pick **one opening mechanism + one owner** per archive for your application scope, and document the lifecycle.

## 13. Closing a `FileSystem` and Child Resources: Proper Closing Order

A ZIP `FileSystem` can supply:

- `InputStream`/`OutputStream` via `Files.newInputStream/newOutputStream`.
- `SeekableByteChannel` via `Files.newByteChannel`.
- `DirectoryStream<Path>` via `Files.newDirectoryStream`.
- `Stream<Path>` via `Files.list/walk/find`.
- Other provider-specific resources.

**The proper pattern is to close inner resources first**, and then close the outer `FileSystem`.

```java
try (FileSystem zip = FileSystems.newFileSystem(uri, Map.of())) {
    Path entry = zip.getPath("/docs/readme.txt");
    try (InputStream input = Files.newInputStream(entry)) {
        byte[] firstBytes = input.readNBytes(128);
        // Process firstBytes here.
    }
}
```

This is a snippet **inside a method** importing `java.io.InputStream`, `FileSystem`, `FileSystems`, `Files`, `Path`, `Map`; handle `IOException`. Try-with-resources closes `input` before closing `zip`.

### 13.1. With `Files.walk`, You Must Close `Stream<Path>`

```java
try (FileSystem zip = FileSystems.newFileSystem(uri, Map.of())) {
    Path root = zip.getPath("/");
    try (Stream<Path> paths = Files.walk(root)) {
        long count = paths.count();
        System.out.println(count);
    }
}
```

This is a snippet importing `java.util.stream.Stream` and handling `IOException`/`UncheckedIOException` as needed. `Files.walk` can hold directory resources open, so close the `Stream` with TWR **before** the ZIP `FileSystem` closes.

### 13.2. Wrong: Returning `Stream<Path>` While Closing the FS

```java
static Stream<Path> broken(URI uri) throws IOException {
    try (FileSystem zip = FileSystems.newFileSystem(uri, Map.of())) {
        return Files.walk(zip.getPath("/"));
    }
}
```

This is an **anti-pattern**. The method returns a `Stream` bound to ZIP `Path`s, yet the filesystem closes before the caller executes a terminal operation. This can trigger `ClosedFileSystemException` or closed-stream failures; never design APIs like this without also transferring resource ownership and lifetime.

### 13.3. If Closing the FS Closes Child Resources, Should You Still Close Them Separately?

**Yes.** Even though `FileSystem.close` closes associated resources per specification, you should still:

- Close channels/streams immediately when finished with them.
- Use try-with-resources for each `AutoCloseable` resource.
- Never keep streams open across requests outside their scope.
- Have a policy for handling close exceptions.
- Close the `FileSystem` only after child resources and workers finish.

This makes ownership and execution order explicit, reducing risks of late flushing/cleanup or depending on how providers handle concurrent closing.

## 14. `FileSystem.close()` and Finalization of a ZIP Archive

The JDK's ZIP provider lets you edit entries like a filesystem. When the `FileSystem` closes, the provider must finalize close work and archive changes per its implementation. That is why best practice is to **close first before treating the archive as a published ZIP**.

### 14.1. Do Not Treat `close` as a Universal Transactional Commit

Even though the ZIP provider typically writes to the archive during the close phase, `FileSystem.close` **is not a standardized transactional commit API** across all `FileSystem`s. Do not assume:

- A ZIP write + close is atomic across all entries.
- A power loss right after `close` always leaves a valid/durable archive at every storage layer.
- Closing a ZIP always rolls back all changes if writing one entry fails.
- Other readers see an "all-before or all-after" consistent snapshot.
- `FileSystem.close` performs `fsync` on the ZIP file and parent directory on every OS.

When publishing integrity-sensitive archives, write to a **temporary file in an appropriate directory/volume**, close and verify the archive/checksum, and then publish via `Files.move(..., ATOMIC_MOVE)` **if supported by the provider**, with an explicit fallback and durability policy.

### 14.2. Avoid Deleting/Overwriting an Archive While Mounted

If one process mounts an archive while another process replaces the ZIP file on disk, outcomes vary by OS/provider (handle errors, swapped file, stale/new data). Never build a system that "mounts read-write while replacing the archive externally" without locks/ownership.

**Sensible practice:** finish all entry I/O, close the ZIP FS, verify the artifact, and then proceed to publishing/backing up/reading the new archive.

### 14.3. `close` Can Fail

```java
try (FileSystem zip = FileSystems.newFileSystem(uri, env)) {
    // Write entries inside the ZIP.
}
```

Try-with-resources can throw `IOException` **on `close`** even if the block body threw no error. Callers must catch/propagate this error. If business logic records completion, mark success only after **the entire scope (including `close`) has finished** and required integrity checks pass.

## 15. Exceptions to Recognize Accurately

| Situation | Common Exception | Proper Handling |
| --- | --- | --- |
| I/O on a `Path` from a closed `FileSystem` | `ClosedFileSystemException` | Check lifetime/owner; reopen and create a fresh `Path` |
| Closing the default `FileSystem` | `UnsupportedOperationException` | Do not call `close`; default is a shared resource |
| Mounting a URI when an instance already exists | `FileSystemAlreadyExistsException` | Use owner/lease; do not close someone else's instance |
| Looking up a URI with no active mount | `FileSystemNotFoundException` | Create/mount per policy or report absence |
| Scheme/provider not installed (e.g., missing `jdk.zipfs`) | `ProviderNotFoundException` | Verify runtime modules/providers; provide explicit fallback |
| ZIP archive missing and `create` disabled | `NoSuchFileException`/`IOException` | Verify `Path` and create/open intent |
| ZIP archive exists but is invalid | `IOException`, e.g., ZIP format error | Do not turn into "file does not exist" |
| Opening a read-only ZIP and trying to write | `ReadOnlyFileSystemException` or matching I/O error | Respect read-only provider/file store |
| `close` fails before flush completes or storage errors | `IOException` | Do not mark job successful |
| Cross-provider or unsupported operation | `UnsupportedOperationException` / `IOException` | Check capabilities of the actual provider |
| Using `Files.walk` without closing `Stream` | Can hold resources until FS closes | Use separate TWR for the `Stream` |
| Another thread closes FS mid-read | `ClosedFileSystemException`, I/O error, or blocking per provider | Manage ownership and synchronization |
| Deleting an archive while mounted | `AccessDeniedException` or other I/O error on some OSes | Close resources before cleanup |

Some of the exceptions above are **unchecked**, while others are `IOException`. Never catch all `Exception`s and return `null` or `false`: doing so hides the fact that the true bug is ownership/lifetime.

### 15.1. `IOException` During `close` and Suppressed Exceptions

Try-with-resources handles the case where both the block body and `close` throw exceptions. If the body already threw the primary error, the `close` error is attached under `Throwable.getSuppressed()`. When diagnosing ZIP corruption or storage failures, do not log only the primary exception and ignore suppressed errors.

### 15.2. Is a Second `close()` "Safe" for Retrying Operations?

The contract states calling `close` again on an **already-closed** `FileSystem` has no effect. However, this **does not** permit:

- Reusing old `Path`s after a second `close`.
- Treating a failed mid-way `close` as a successful commit.
- Calling `close` repeatedly instead of managing ownership.
- Sharing a `FileSystem` and letting every component close it whenever convenient.

TWR is a good default to ensure closing happens exactly once at the owner's scope.

## 16. Concurrency: Closing and Open Streams Across Multiple Threads

`FileSystem` is designed to be **thread-safe for general operations**, yet the Javadoc does not standardize asynchronous closing details. When one thread calls `close()` while another uses a `Path` of that `FileSystem`, the provider may block/wait or throw appropriate I/O/lifecycle errors.

```text
Thread A (owner)                     Thread B (consumer)
    open ZIP FS
    share Path ----------------------> Files.newInputStream(entry)
    ...                                reading data
    close ZIP FS  -------------------> resource may close / read fails
```

Do not try to solve this with:

```java
if (zipFs.isOpen()) {
    Files.readString(entry); // Could be closed right after isOpen().
}
```

This snippet illustrates a **race**. You must guarantee **lifetime** through synchronization, ref-counting/leases, or a single-owner architecture. For asynchronous workflows, define a shutdown deadline and how active tasks are cancelled.

### 16.1. A Reasonable Way to Structure Ownership

In a multi-request server, instead of opening and closing ZIP mounts in random handlers:

- An `ArchiveSession` or `ArchiveManager` owns mounting and closing.
- Consumers acquire a session lease or execute a callback within the lease scope.
- The session closes only when no active consumers remain, under synchronization.
- Mount/close errors are reported, never hidden behind `getFileSystem`.
- If each request is independent and the archive is small, you can **mount/close per request** with proper locking/coordination, avoiding shared mutable ZIPs and duplicate-URI collisions.

This is an application-layer design suggestion; Java NIO.2 **does not supply a generic ref-count manager for all providers**.

### 16.2. Do Not Keep a `Path` in a Task Running After the Scope Closes

```java
try (FileSystem zip = FileSystems.newFileSystem(uri, Map.of())) {
    Path entry = zip.getPath("/docs/readme.txt");
    executor.submit(() -> Files.readString(entry));
} // The ZIP may close before the scheduler runs the task.
```

This is an **illustrative anti-pattern**, assuming `ExecutorService executor`, `URI uri`, and proper imports/exception handling. It contains a race: the task can execute after TWR exits and hit `ClosedFileSystemException`. Fix it by **awaiting the `Future` before closing**, or keeping a session lease valid for the task's entire run.

## 17. Cross-Provider `Path`s and Copying Between Default FS and ZIP FS

A `Path` from a ZIP and a `Path` from the default `FileSystem` can be used with `Files.copy`:

```java
Path localFile = Path.of("data", "source.txt");
try (FileSystem zip = FileSystems.newFileSystem(uri, Map.of())) {
    Path zipEntry = zip.getPath("/assets/source.txt");
    Files.createDirectories(zipEntry.getParent());
    Files.copy(localFile, zipEntry);
}
```

This is a snippet inside a method where `localFile` and the ZIP archive exist and `uri` is valid; import `FileSystem`/`FileSystems`/`Files`/`Path`/`Map` and handle `IOException`. Cross-provider copying is supported per `Files` contracts, though attribute preservation and atomicity depend on the providers.

**Important:** To use `zipEntry` after `zip` closes, code must **reopen the ZIP and obtain a fresh `Path`**. By contrast, `localFile` belongs to the default FS and is unaffected by closing the ZIP `FileSystem`.

### 17.1. Do Not Compare `Path`s by String Alone

`zipEntry.toString()` may return `"/assets/source.txt"`, while `Path.of("/assets/source.txt")` is a local file on Linux/Unix or follows Windows syntax. Two `Path`s look identical yet belong to **two different providers**.

Do not use a map key consisting only of `path.toString()` to identify resources across multiple `FileSystem`s if names can collide. Use a composite key containing **archive URI + entry path**, plus version/checksum if needed.

### 17.2. When Extraction Requires Security Review

If a program reads entry names from an untrusted ZIP and copies them out to the default filesystem, check:

- Could the entry have an absolute path or `..` segments?
- Does the resolved/normalized target stay inside the permitted root?
- Could parent directories of the target be symbolic links?
- Could another process race to swap entries after the check?
- Are total bytes, file count, depth, and compression ratio capped to prevent zip bombs?
- Are permissions/overwrite policies enforced and sensitive paths protected?

Do not assume `Path.normalize()` or a single `startsWith(root)` solves all symlink/traversal risks. Note that the current `jdk.zipfs` provider **does not support opening existing ZIPs whose entry names contain `.` or `..` components**, yet that does not replace validating your application's own export/copy logic or other providers.

## 18. ZIP `FileSystem` Is Not `ZipFile`/`ZipInputStream`

NIO/Java offers multiple APIs for working with ZIPs:

| API | Usage Model | Lifecycle |
| --- | --- | --- |
| `FileSystems.newFileSystem(jarUri, env)` | Mount ZIP/JAR as a `Path` tree and use `Files` | **Close `FileSystem`** |
| `ZipFile` | Open ZIP and access entries via `java.util.zip` APIs | **Close `ZipFile`** |
| `ZipInputStream` | Read entries sequentially from an `InputStream` | **Close `Stream`** |
| `ZipOutputStream` | Write ZIP entries sequentially to an `OutputStream` | **Finish/close `Stream`** |

This lesson focuses on **`FileSystem` and `Path`**, as that is where `ClosedFileSystemException` arises when ownership is mishandled. Do not apply `ZipFile.getEntry`/`ZipInputStream.getNextEntry` mental models verbatim to ZIP `Path`s from `jdk.zipfs`.

### 18.1. When to Use ZIP `FileSystem`?

Appropriate when:

- You want to manipulate entries uniformly via `Files` and `Path` APIs.
- You need to create/modify multiple entries in an archive within a controlled scope.
- Existing code already uses NIO utilities for directory creation, file copying, and metadata reading.

When you only need sequential streaming ZIP reads/writes, `ZipInputStream`/`ZipOutputStream` can be simpler. **Whichever API you choose, the resource owner must still close properly** and inspect close/flush errors according to data needs.

## 19. Invalidity Is Different from Data Loss

Distinguish several situations:

### 19.1. The Old `Path` Is Unusable, Yet the Archive Still Exists

After `zip.close()`:

```java
boolean closed = !zip.isOpen();
boolean archiveStillExists = Files.isRegularFile(archivePath);
```

This is a snippet with a closed `zip` and `Path archivePath` on the default filesystem. If closing and archive writing succeeded, `archiveStillExists` can be `true`. That does not mean `oldEntry` is still usable: the ZIP file on disk and the mounted `FileSystem` are **two separate layers**.

### 19.2. `Path` Remains an Object, Yet Holds No Cached Data

A `Path` object does not store a copy of the file's contents. Do not expect `oldEntry.toString()` or `oldEntry.getFileName()` to recover contents. You must reopen the filesystem, verify the archive, and read again using a **`Path` from the new instance**.

### 19.3. The Archive Can Change After Closing

If another process replaces the ZIP file between two mounts, an entry with the same name may contain different data. If you must read a specific version, attach a checksum/hash, version identifier, or use immutable snapshots. **Reopening the same URI does not imply reopening the same data version.**

### 19.4. Not All Providers Allow Reopening

The `FileSystems.newFileSystem(URI,...)` specification states that whether a `FileSystem` can be recreated for the same URI after the old instance closes is **provider-dependent**. Current `jdk.zipfs` allows it as shown in the demo, yet do not treat this as a universal guarantee for custom/remote/virtual providers.

## 20. Common Mistakes and Fixes

**Mistake 1 — Returning a ZIP `Path` from `try-with-resources`.** The old `Path` is bound to a closed filesystem. Return data or an ownership-bearing session object instead.

**Mistake 2 — Caching `Path`s across multiple mount cycles.** Do not. Cache the archive URI + entry name, then obtain a fresh `Path` upon remounting.

**Mistake 3 — Calling `FileSystems.getDefault().close()`.** The default filesystem cannot be closed; never do this.

**Mistake 4 — Closing a `FileSystem` borrowed via `getFileSystem(uri)`.** This can break other consumers. Establish ownership.

**Mistake 5 — Treating `isOpen()` as sufficient against concurrent close.** That suffers from a TOCTOU race; synchronize lease/lifetime instead.

**Mistake 6 — Treating `Files.exists(stale) == false` as proof the ZIP entry was deleted.** Existence may simply be indeterminable. Distinguish closed filesystems from missing entries.

**Mistake 7 — Creating a ZIP `Path` with `Path.of("/docs/readme.txt")`.** That creates a default-provider `Path`, not a ZIP `Path`. Use `zipFs.getPath(...)`.

**Mistake 8 — Calling `newFileSystem(uri)` redundantly when mounted and "fixing" it by closing someone else's instance.** Causes duplicate-mount errors or breaks someone else's ownership.

**Mistake 9 — Reopening the ZIP and continuing to use the old `Path`.** Reopening creates a new `FileSystem`; obtain a fresh `Path`.

**Mistake 10 — Forgetting to close the ZIP `FileSystem`.** Can leak handles and prevent timely archive finalization.

**Mistake 11 — Thinking leaving the `try` body guarantees the archive committed cleanly.** `close` can throw `IOException`. Success must include the `close` outcome.

**Mistake 12 — Using `Files.walk` without closing the `Stream`.** Use try-with-resources for child resources too.

**Mistake 13 — Closing the ZIP while another worker is still reading.** Risks I/O exceptions or blocking depending on the provider; synchronize lifetimes.

**Mistake 14 — Returning `Stream<Path>` from a function that closes the ZIP FS.** The stream may be consumed later; keep the mount alive or collect data.

**Mistake 15 — Pre-creating an empty ZIP file, passing `create=true`, and expecting a valid ZIP.** Let the ZIP provider create a **non-existent** archive.

**Mistake 16 — Assuming `newFileSystem(Path)` can be retrieved via `getFileSystem(URI)` like a URI-based mount.** The two factories do not share the same registry contract.

**Mistake 17 — Testing only the default filesystem and skipping checks for the `jdk.zipfs` module.** Custom runtimes can omit this module.

**Mistake 18 — Treating `FileSystem.close` as a durability transaction for every provider.** No such universal contract exists.

**Mistake 19 — Using only path text as a cache key across ZIP/local providers.** Names can collide and target the wrong filesystem.

**Mistake 20 — Catching every `IOException`/`RuntimeException` and returning "file not found."** Masks close/lifetime bugs, mount conflicts, and permission errors.

**Mistake 21 — Using relative entry paths without clarity on the ZIP root.** `zip.getPath("docs/readme.txt")` is relative syntax; `zip.getPath("/docs/readme.txt")` is clearer when targeting an absolute location in the archive.

**Mistake 22 — Deleting the archive file while a mount is still open.** Can cause permission/locking errors; close before cleanup.

**Mistake 23 — Ignoring archive changes between mounts.** The same URI does not prove identical content/version.

**Mistake 24 — Taking a `FileSystem` from another provider and applying ZIP assumptions.** ZIP-specific properties/URI semantics do not necessarily hold for custom providers.

## 21. Code Review Checklist for `FileSystem` and ZIP Lifecycle

- [ ] Have you identified which `FileSystem` is the **default** and which are **created/mounted** by the application?
- [ ] Have you separated the **resource creator (owner)** from **borrowers**?
- [ ] Does every `FileSystems.newFileSystem(...)` have an explicit closing scope, preferring `try-with-resources`?
- [ ] Do you avoid calling `close()` on `FileSystems.getDefault()`?
- [ ] Do you avoid closing a `FileSystem` fetched from `FileSystems.getFileSystem(uri)` if you do not own it?
- [ ] Are all ZIP `Path`s created via `zipFs.getPath(...)` from the proper instance?
- [ ] Do you avoid returning a ZIP `Path`/`Stream`/channel from a method that already closed the ZIP `FileSystem`?
- [ ] Do you avoid holding old ZIP `Path`s in caches/queues after the mount closes?
- [ ] When reopening a ZIP, does code obtain a **fresh `Path`** from the new instance?
- [ ] Do you distinguish `ClosedFileSystemException` from `NoSuchFileException`?
- [ ] Do you handle `FileSystemAlreadyExistsException` when a URI is already mounted?
- [ ] Do you handle `FileSystemNotFoundException` when a lookup finds no mount?
- [ ] Have you verified the runtime includes the `jdk.zipfs` module/provider when needed?
- [ ] When using `create=true`, is the archive `Path` intentionally absent beforehand?
- [ ] When a ZIP already exists, do you avoid accidentally overwriting it via a "create new archive" policy?
- [ ] Do you close `InputStream/OutputStream/Channel/DirectoryStream/Files.walk Stream` before closing the ZIP?
- [ ] Do you handle `IOException` on `close()`, including suppressed exceptions?
- [ ] Do you record success only after `close` finishes with no error?
- [ ] Could **another thread close** the FS during `Path` usage, and is lifecycle synchronized?
- [ ] If multiple requests share an archive, is there an owner/lease or mount manager?
- [ ] When crossing between ZIP and local filesystems, does code preserve provider identity?
- [ ] When copying/exporting ZIPs, are metadata/atomicity/durability policies and result verification in place?
- [ ] For user-supplied archives, are size limits, path traversal checks, and zip bomb defenses enforced?
- [ ] When the `FileSystem` closes, are out-of-scope resources (workers/tasks) guaranteed finished?
- [ ] Do tests verify `isOpen()`, stale `Path` I/O, reopening, and fresh `Path`s?
- [ ] Do you test the actual ZIP provider/runtime on Windows/Linux/deployment targets?
- [ ] Do you clean up temporary files **after** closing associated mounts and streams?
- [ ] If exact versions matter, do you use checksums/versions instead of assuming a URI never changes?

## 22. Self-Check Questions

**1.** What is a `FileSystem`? — An object managed by a provider that creates `Path`s, exposes access to a file system, and has an open/close lifecycle.

**2.** Does a `Path` belong to a specific `FileSystem`? — **Yes**, accessed via `path.getFileSystem()`.

**3.** Is ZIP `FileSystem` a new API replacing NIO.2? — **No**, `jdk.zipfs` is a current provider implementing `FileSystem` to access ZIP/JAR archives using NIO.2.

**4.** What does `FileSystems.newFileSystem(jarUri, env)` return? — A new `FileSystem` for the corresponding provider, if URI, configuration, and capabilities are valid.

**5.** What does `"create"="true"` mean in the ZIP provider? — Create the ZIP/JAR if the archive file does not yet exist, per the `jdk.zipfs` property.

**6.** Why shouldn't you create an empty ZIP file first and expect `create=true` to fix it? — An existing file that is not a valid ZIP may fail to mount.

**7.** Can `FileSystem.close()` throw a checked exception? — **Yes**, `IOException`.

**8.** Does `FileSystem.close()` close associated channels/streams? — **Yes** per contract; you should still close child resources in their own scope.

**9.** Does closing a ZIP delete `lessons.zip` on the default filesystem? — **No**, closing the mount does not delete it.

**10.** After closing a ZIP, does `Path oldEntry` automatically become `null`? — **No**, yet I/O through it is no longer valid.

**11.** Which error typically occurs when reading a stale ZIP `Path`? — `ClosedFileSystemException`.

**12.** Does reopening a ZIP reactivate an old `Path`? — **No**, you must create a fresh `Path` from the new `FileSystem`.

**13.** Can `FileSystems.getDefault()` be closed? — **No**, the default `FileSystem` is always open and closing is unsupported.

**14.** Does `getFileSystem(uri)` create a new mount or fetch an existing one? — **Fetches an existing reference**; it does not create a new one.

**15.** Why shouldn't you unilaterally close an instance fetched from `getFileSystem`? — It may be a shared resource used by another component.

**16.** What error can occur when creating a `FileSystem` for a URI that is already mounted? — `FileSystemAlreadyExistsException`.

**17.** What error can occur when calling `getFileSystem` before any mount exists? — `FileSystemNotFoundException`.

**18.** Is `getFileSystem(uri)` behavior after `close` identical across all providers? — **No**, it is provider-dependent.

**19.** Is `Path.of("/docs/readme.txt")` a `Path` inside a ZIP? — **No**, it is normally a default-filesystem `Path`.

**20.** After `Files.walk(zipPath)`, what must be closed first? — Close `Stream<Path>` first, then the ZIP `FileSystem` via nested TWR.

**21.** If Thread A closes a ZIP while Thread B is reading, is it guaranteed to never block and never fail? — **No**, async close behavior is provider-dependent.

**22.** Does checking `zip.isOpen()` before reading avoid a race if another thread closes? — **No**, lifecycle synchronization is needed.

**23.** Why is returning a `Path` from a ZIP TWR block an anti-pattern? — The caller receives a `Path` object bound to an already-closed `FileSystem`.

**24.** What is a better API design than returning a ZIP `Path`? — Return a `String`/`byte[]`, copy to an independent file, or return a session handle with clear ownership/lifetime.

**25.** Is an instance from `FileSystems.newFileSystem(Path, Map)` guaranteed to be findable via `getFileSystem(URI)`? — **No**, the `Path` factory's registry differs from the URI factory's.

**26.** Why doesn't `Files.exists(zipPath) == false` prove the entry is missing? — Indeterminable state can return `false`, including lifecycle/provider errors.

**27.** Is there a contradiction if the ZIP file remains while the old ZIP `Path` stops working? — **No**: the archive file and the mounted `FileSystem` are two separate layers.

**28.** Is closing a ZIP sufficient as a crash-safe transaction in every situation? — **No**, dedicated integrity/durability design is required.

**29.** When multiple requests access an archive concurrently, who closes it? — **The designated owner/manager**, after all borrowers finish using it.

**30.** Why must `IOException` from `close` never be ignored? — The archive may not have finalized cleanly; write success must include `close`'s outcome.

## Current Official Documentation

- [Java SE 17 — FileSystem](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): lifecycle, `close()`, `isOpen()`, uncloseable default `FileSystem`, resource closing, and concurrency.
- [Java SE 17 — FileSystems](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): `getDefault()`, `newFileSystem(URI/Path)`, `getFileSystem(URI)`, duplicates/lookup/reopen.
- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `getFileSystem()`, `toUri()`, `getPath()`, provider identity, and path operations.
- [Java SE 17 — ClosedFileSystemException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/ClosedFileSystemException.html): error when accessing a closed filesystem.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `readString/writeString`, `copy`, `walk`, `newDirectoryStream`, `isRegularFile`.
- [Java SE 17 — ZIP FileSystem provider (jdk.zipfs)](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.zipfs/module-summary.html): `jar` URI scheme, `create` property, opening/creating ZIPs, and provider limits.
- [Java SE 17 — FileSystemProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html): factories, URI-based registry/`Path`-based construction, and provider-specific semantics.
- [Java SE 17 — Stream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html): `AutoCloseable` and closing streams backed by I/O resources.

**Key Takeaway:** A `FileSystem` has **its own lifecycle**, and a `Path` is always bound to the **`FileSystem` that created it**. For an application-mounted ZIP/custom `FileSystem`, use `try-with-resources`, close child streams/channels first, and **never use old `Path`s after closing**. Reopening a ZIP creates a new `FileSystem` and requires obtaining **fresh `Path`s**. The default `FileSystem` **cannot be closed**, and shared `FileSystem`s require explicit **ownership/leases**. When operations need high reliability, handle `close()` errors and design integrity/durability explicitly instead of treating `close` as an absolute transaction.
