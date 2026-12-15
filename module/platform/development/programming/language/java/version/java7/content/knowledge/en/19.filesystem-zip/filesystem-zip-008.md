# Provider Mismatch or Closed File System Errors in Java NIO.2

**Topic:** Java 7 — FileSystem and ZIP  
**Lesson:** Provider mismatch or closed file system errors  
**Environment:** Java 17+ with NIO.2 (`java.nio.file`). ZIP examples use the ZIP filesystem provider (`jdk.zipfs`), included in many full JDK distributions yet potentially absent in custom runtimes. The APIs `Path`, `FileSystem`, `Files`, `FileSystems`, `ProviderMismatchException`, and `ClosedFileSystemException` remain current.

## 1. Two Similar-Looking Errors with Completely Different Causes

When Java treats a ZIP file as a filesystem, you can operate on ZIP contents with `Path` much like a normal directory. However, a `Path` is not just a filename. It is always bound to **one `FileSystem`**, and a `FileSystem` is bound to **one `FileSystemProvider`**.

Two central errors:

- **`ProviderMismatchException`:** a method on an object created by **provider A** is passed an argument created by **provider B**, when the method requires an object from a compatible provider. For instance, calling `zipPath.resolve(defaultPath)` where `zipPath` belongs to a ZIP filesystem and `defaultPath` belongs to the default filesystem.
- **`ClosedFileSystemException`:** an operation requiring file access is invoked through a `Path` belonging to a **`FileSystem` that has already closed**. For instance, returning a `Path` inside a ZIP out of a `try-with-resources` block and then calling `Files.readString(path)`.

Identification guide:

| Aspect | `ProviderMismatchException` | `ClosedFileSystemException` |
| --- | --- | --- |
| Direct cause | Mixing objects from different providers in an operation that forbids mixing | Using a closed filesystem to perform file operations |
| Superclass | `IllegalArgumentException` | `IllegalStateException` |
| Checked? | **No**, runtime exception | **No**, runtime exception |
| Relation to ZIP | Common when mixing default FS `Path.of(...)` with `zipFs.getPath(...)` | Common after `zipFs.close()` or after leaving TWR |
| Fundamental fix | Create component paths from the **right `FileSystem`** | Keep filesystem open for the entire I/O lifetime; or reopen and obtain a **fresh `Path`** |
| Blind retry? | No: usually an object-passing bug | No: fix ownership/lifecycle; do not reuse the old `Path` |

**Not every operation involving two `Path`s from different providers throws `ProviderMismatchException`.** `Files.copy(source, target)` and `Files.move(source, target)` have contracts supporting source and target from different providers within specific boundaries. Conversely, `Path.resolve(Path)`, `relativize(Path)`, and many path-name operations require the same provider/filesystem. This lesson distinguishes them with runnable code.

Both errors originated in Java 7 and **remain in use** in Java 17/21+. Do not replace NIO.2 with an older API simply to avoid understanding lifecycles.

## 2. `FileSystem`, Provider, and `Path` Form an Ownership Relationship

Three concepts:

1. **`FileSystemProvider`:** implementation supplying file operations—e.g., the `file` provider for the default filesystem or `jar` for ZIP/JAR filesystems.
2. **`FileSystem`:** a concrete filesystem object. One provider can create **multiple filesystem instances**, such as two separate ZIP archives.
3. **`Path`:** a path pointing to a file or directory **within a specific filesystem**.

Relationship:

```text
Java process
  ├── default provider ("file")
  │     └── default FileSystem
  │           ├── Path: C:\data\notes.txt   (Windows example)
  │           └── Path: /srv/data/notes.txt (Unix example)
  │
  └── ZIP provider ("jar", if present in runtime)
        ├── FileSystem of archive-a.zip
        │     ├── Path: /docs/readme.md
        │     └── Path: /config.json
        └── FileSystem of archive-b.zip
              └── Path: /docs/readme.md
```

The name `/docs/readme.md` in two ZIP archives looks identical, yet **is not the same file**, because each belongs to a different `FileSystem`.

Non-file-opening queries:

```java
FileSystem owner = path.getFileSystem();
FileSystemProvider provider = owner.provider();
String scheme = provider.getScheme();
boolean open = owner.isOpen();
```

This is a snippet; import `Path`, `FileSystem`, `FileSystemProvider` with variable `path`. `isOpen()` is an observation of the filesystem's state when queried, **not a lock** guaranteeing the filesystem stays open when the next I/O operation runs on another thread.

### 2.1. ZIP Paths Must Be Created from the ZIP `FileSystem`

With a successfully mounted ZIP filesystem:

```java
Path insideZip = zipFs.getPath("/docs/readme.md");
Path local = Path.of("docs", "readme.md");
```

These two `Path`s are objects of **two different filesystems** despite similar name descriptions.

- Standard string-based `Path.of(...)`/`Paths.get(String, ...)` uses the **default filesystem**.
- `zipFs.getPath(...)` creates a `Path` belonging to the newly opened ZIP filesystem.
- `insideZip.getFileSystem()` returns the ZIP filesystem object owning `insideZip`.
- `Files.readString(insideZip)` routes the operation to `insideZip`'s provider while the filesystem remains open.

**Never try to convert a `Path` from one filesystem to another by casting.** If you only need to keep an entry's name, extract `getFileName().toString()` and build a new `Path` using the **target filesystem's factory**, validating structure/names if the data is untrusted.

### 2.2. Runnable Example: Identifying the Providers of Two `Path`s

Create `ZipProviderIdentityDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class ZipProviderIdentityDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("zip-id-");
        Path archive = dir.resolve("example.zip");
        Path local = dir.resolve("outside.txt");

        try {
            Files.writeString(
                    local, "OUTSIDE", StandardCharsets.UTF_8);

            try (FileSystem zipFs =
                    FileSystems.newFileSystem(
                        archive, Map.of("create", "true"))) {
                Path inner = zipFs.getPath("/inside.txt");
                Files.writeString(
                        inner, "INSIDE", StandardCharsets.UTF_8);

                System.out.println(
                        "local-scheme="
                        + local.getFileSystem()
                            .provider().getScheme());
                System.out.println(
                        "zip-scheme="
                        + inner.getFileSystem()
                            .provider().getScheme());
                System.out.println(
                        "providers-differ="
                        + (local.getFileSystem().provider()
                            != inner.getFileSystem().provider()));
                System.out.println(
                        "inner-text="
                        + Files.readString(
                            inner, StandardCharsets.UTF_8));
                System.out.println(
                        "zip-open=" + zipFs.isOpen());
            }
        } finally {
            Files.deleteIfExists(local);
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ZipProviderIdentityDemo.java
java ZipProviderIdentityDemo
```

**stdout when the ZIP provider is available:**

```text
local-scheme=file
zip-scheme=jar
providers-differ=true
inner-text=INSIDE
zip-open=true
```

**Explanation:**

- `FileSystems.newFileSystem(archive, Map.of("create", "true"))` asks to create/open a ZIP filesystem at a **non-existent** ZIP pathname.
- `local` belongs to the default provider, while `inner` belongs to the ZIP provider.
- Both share the Java type `Path` yet **are not interchangeable** across all `Path` methods.
- `try (FileSystem zipFs = ...)` ensures closing the ZIP filesystem after finishing.
- Demo files are created inside a temporary directory and deleted **only after the ZIP filesystem closes**, which is especially important on Windows.

The `FileSystems.newFileSystem(Path, Map)` overload is from **Java 13**; completely valid for Java 17+ guidance. Java 7 already had the `newFileSystem(URI, Map)` factories, and `Path`/`FileSystem`/both core exceptions originated in Java 7. No outdated syntax or library is needed.

**If the ZIP module/provider is absent**, opening can throw `ProviderNotFoundException`; do not assume every Java runtime supplies ZIPFS. A runtime built with `jlink` can omit the `jdk.zipfs` module. When ZIPFS is functionally required, verify the runtime is configured properly rather than catching and faking results.

## 3. When Does `ProviderMismatchException` Occur?

Per the Javadoc, `ProviderMismatchException` is an unchecked exception thrown when **a method on an object of one provider** is passed an **argument from another provider** while requiring a compatible parameter.

Commonly confused operations:

```java
Path zipDir = zipFs.getPath("/docs");
Path localName = Path.of("readme.txt");

// Improper: zipDir and localName belong to different providers.
Path bad = zipDir.resolve(localName);

// Correct if you want a child named readme.txt inside the ZIP:
Path good = zipDir.resolve("readme.txt");
```

This is an illustrative snippet with an open `zipFs`. `resolve(String)` constructs the component pathname using the **receiver's filesystem**, avoiding passing a default-provider `Path` into `zipDir.resolve(Path)`.

### 3.1. Methods Must Be Evaluated Individually

| API | Reasonable Expectation with Different-Provider `Path` |
| --- | --- |
| `zipPath.resolve(defaultPath)` | May throw `ProviderMismatchException` |
| `zipPath.relativize(defaultPath)` | May throw `ProviderMismatchException` |
| `zipPath.compareTo(defaultPath)` | May throw `ClassCastException` or `ProviderMismatchException` depending on contract/implementation; never use to sort cross-provider paths |
| `zipPath.startsWith(defaultPath)` | For different providers, Javadoc permits **returning `false`**; do not assert every comparison throws |
| `zipPath.endsWith(defaultPath)` | May return `false`; does not imply same-provider relation |
| `zipPath.resolve("child.txt")` | Uses string overload, belongs to `zipPath`'s provider |
| `zipFs.getPath("child.txt")` | Creates a `Path` in the proper ZIP filesystem |
| `Files.copy(zipPath, localPath)` | **Designed for cross-provider copying** when operations are supported |
| `Files.move(zipPath, localPath)` | May move across providers within limits; **does not promise atomic move** |

Do not write a generic catch handler for all `IllegalArgumentException`s and declare "provider mismatch." Specific exception types and operations carry distinct meanings. If an input is an invalid mode/path string, `IllegalArgumentException` may stem from another issue.

### 3.2. Runnable Example: Comparing `Path`s from ZIP and Default FS

Create `ZipPathMismatchDemo.java`:

```java
import java.io.IOException;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.ProviderMismatchException;
import java.util.Map;

public class ZipPathMismatchDemo {
    static boolean mismatched(Runnable task) {
        try {
            task.run();
            return false;
        } catch (ProviderMismatchException ex) {
            return true;
        }
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("zip-mismatch-");
        Path archive = dir.resolve("example.zip");

        try {
            try (FileSystem zipFs =
                    FileSystems.newFileSystem(
                        archive, Map.of("create", "true"))) {
                Path zipPath = zipFs.getPath("/docs");
                Path defaultChild = Path.of("child.txt");

                System.out.println(
                        "resolve-mismatch="
                        + mismatched(
                            () -> zipPath.resolve(defaultChild)));
                System.out.println(
                        "relativize-mismatch="
                        + mismatched(
                            () -> zipPath.relativize(defaultChild)));
                System.out.println(
                        "compare-mismatch="
                        + mismatched(
                            () -> zipPath.compareTo(defaultChild)));

                Path correct = zipPath.resolve("child.txt");
                System.out.println(
                        "correct-provider="
                        + (correct.getFileSystem() == zipFs));
                System.out.println(
                        "correct-name="
                        + correct.getFileName());
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ZipPathMismatchDemo.java
java ZipPathMismatchDemo
```

**stdout on the standard JDK ZIP provider:**

```text
resolve-mismatch=true
relativize-mismatch=true
compare-mismatch=true
correct-provider=true
correct-name=child.txt
```

Each call is tested individually and **does not modify the ZIP archive**. They use two real providers (`jar`/`file`). With custom providers, exact exceptions for comparison/path operations can differ; consult each method's contract instead of generalizing across all providers.

**Crucial difference:** some predicates like `startsWith(Path)` may return `false` for incompatible filesystems instead of throwing. Therefore, never write a test expecting "every mixed-`Path` operation must throw `ProviderMismatchException`." Verify the exact operations your application actually uses.

## 4. Fix: Always Create Component `Path`s Using the Right `FileSystem`

Bugs often originate from defaulting to `Path.of(...)` inside a utility handed a ZIP `Path`:

```java
static Path faultyChild(Path parent, String name) {
    return parent.resolve(Path.of(name));
}
```

This is a snippet. If `parent` belongs to ZIPFS while `Path.of(name)` belongs to default FS, `resolve(Path)` risks `ProviderMismatchException`.

Two fixes:

```java
static Path childByString(Path parent, String name) {
    return parent.resolve(name);
}

static Path childBySameFileSystem(
        Path parent, String name) {
    Path child = parent.getFileSystem().getPath(name);
    return parent.resolve(child);
}
```

These are also snippets. They ensure the component pathname is built via `parent`'s own filesystem. **However:** for user-submitted names, validate names/paths and security boundaries; fixing provider mismatch **does not prevent path traversal**.

### 4.1. Do Not Use `Path.toString` as a Universal "Converter"

A tempting workaround:

```java
Path copied = Path.of(zipEntry.toString());
```

This creates a `Path` belonging to the **default filesystem** with the ZIP `Path`'s string representation; `"/docs/a.txt"` can now refer to a file on the real disk rather than the ZIP entry. This is **not an identity-preserving file conversion**.

When you need to use a name from a ZIP:

```java
String name = zipEntry.getFileName().toString();
Path destination = trustedOutputDir.resolve(name);
```

This snippet is for when you **intentionally** take a **single filename** to construct a destination in the default filesystem. You must guard against collisions, invalid characters/length, case sensitivity, traversal, OS reserved names, symbolic links, and permitted contents.

**When you want to preserve the file:** use `Files.copy(source, target)` with source/destination on their proper providers — do not "convert" the source `Path` to the default provider and try `Files.readString` on the new path.

### 4.2. Checking Before Combining `Path`s

```java
if (left.getFileSystem() != right.getFileSystem()) {
    throw new IllegalArgumentException(
            "Paths belong to different FileSystem instances");
}
```

This is a **strict guard**, helpful when your API requires two paths belonging to the **exact same `FileSystem` instance**. It is not required for `Files.copy`, nor is it sufficient alone to guarantee an operation is valid (e.g., an absolute path and a relative path cannot always be passed to `relativize`).

**One provider can have multiple filesystem instances.** Two paths from two ZIP archives can both have `provider().getScheme() == "jar"` yet belong to **different `FileSystem`s**, so comparing the `"jar"` scheme does not prove they can be resolved/relativized together.

## 5. `Files.copy` Behaves Differently from `Path.resolve`

`Files.copy(Path source, Path target, CopyOption...)` permits `target` to belong to a different provider than `source`. This is a **feature of `Files.copy`**, not a secret exception in `Path.resolve(Path)`.

Cross-provider copying can use streams/transfers underneath, with caveats such as:

- Not an overall atomic operation.
- May consume memory/I/O depending on implementation and size.
- If an error occurs midway, the destination may remain **incomplete**.
- Some attributes may not copy completely/identically across providers.
- `REPLACE_EXISTING` must be evaluated if the destination exists; never overwrite files casually.
- ZIPFS may have its own rules for directories, attributes, case sensitivity, and compressed storage.

### 5.1. Runnable Example: Two-Way Copy Across Providers

Create `ZipCrossProviderCopyDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class ZipCrossProviderCopyDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("zip-copy-");
        Path archive = dir.resolve("storage.zip");
        Path source = dir.resolve("source.txt");
        Path extracted = dir.resolve("extracted.txt");

        try {
            Files.writeString(
                    source, "FROM-LOCAL",
                    StandardCharsets.UTF_8);

            try (FileSystem zipFs =
                    FileSystems.newFileSystem(
                        archive, Map.of("create", "true"))) {
                Path zipped = zipFs.getPath("/inside.txt");

                Files.copy(source, zipped);
                Files.copy(zipped, extracted);

                System.out.println(
                        "zip-copy="
                        + Files.readString(
                            zipped, StandardCharsets.UTF_8));
                System.out.println(
                        "local-copy="
                        + Files.readString(
                            extracted, StandardCharsets.UTF_8));
                System.out.println(
                        "different-provider="
                        + (source.getFileSystem().provider()
                            != zipped.getFileSystem().provider()));

                Files.writeString(
                        extracted, "CHANGED",
                        StandardCharsets.UTF_8);
                System.out.println(
                        "copy-independent="
                        + Files.readString(
                            zipped, StandardCharsets.UTF_8)
                            .equals("FROM-LOCAL"));
            }
        } finally {
            Files.deleteIfExists(extracted);
            Files.deleteIfExists(source);
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ZipCrossProviderCopyDemo.java
java ZipCrossProviderCopyDemo
```

```text
zip-copy=FROM-LOCAL
local-copy=FROM-LOCAL
different-provider=true
copy-independent=true
```

Both directions of `Files.copy` work on the standard JDK ZIP provider, whereas `Path.resolve(Path)` with a different-provider `Path` in the earlier demo threw mismatch. This is the exact **API boundary** to remember.

**Do not use `Files.move(..., ATOMIC_MOVE)` as a default path between ZIPFS and the real filesystem.** `Files.move` may support moving across providers, yet `ATOMIC_MOVE` is typically unavailable when copy/delete is required and throws `AtomicMoveNotSupportedException`. If a non-atomic move fails, source/target state can be indeterminate per contract. For important documents/backups, copy to a temporary pathname, validate, then publish under the destination filesystem's policy and delete the source only once validly committed.

## 6. `ClosedFileSystemException`: `Path` Remains, Yet `FileSystem` Closed

A ZIP filesystem is not just a string object; it holds the archive's lifecycle. When `FileSystem.close()` is called:

- ZIPFS ends its lifecycle, potentially flushing changes into the archive.
- I/O operations on `Path`s belonging to the closed ZIPFS no longer work as when open; they may throw `ClosedFileSystemException`.
- Old `Path` objects **do not automatically transfer** to a new ZIPFS when the archive is reopened.
- `FileSystem.isOpen()` returns `false` after close.
- To continue reading, **open a new filesystem and create a fresh `Path` from that filesystem**.

Error pattern:

```java
Path retained;

try (FileSystem zipFs =
        FileSystems.newFileSystem(archive, Map.of())) {
    retained = zipFs.getPath("/report.txt");
}

// ZIP filesystem is already closed:
String text = Files.readString(retained); // Wrong lifecycle.
```

This is a snippet illustrating the bug, not a standalone runnable program. The exception is typically `ClosedFileSystemException` per the ZIP provider.

**Trap:** `retained != null` and `retained.toString()` can still work after close. Some **purely syntactic** operations such as `getFileName()` or `resolve("child")` may succeed because they do not touch storage. Therefore, **never use `toString`/`resolve` working as proof that the filesystem is still open**.

### 6.1. Runnable Example: Closing and Reopening Properly

Create `ClosedZipFileSystemDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.ClosedFileSystemException;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class ClosedZipFileSystemDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("zip-close-");
        Path archive = dir.resolve("example.zip");
        Path retained;
        FileSystem previous;

        try {
            try (FileSystem zipFs =
                    FileSystems.newFileSystem(
                        archive, Map.of("create", "true"))) {
                previous = zipFs;
                retained = zipFs.getPath("/data.txt");
                Files.writeString(
                        retained, "HELLO", StandardCharsets.UTF_8);
                System.out.println(
                        "inside-open=" + zipFs.isOpen());
            }

            System.out.println(
                    "after-close-open=" + previous.isOpen());

            try {
                Files.readString(
                        retained, StandardCharsets.UTF_8);
                System.out.println("unexpected-read");
            } catch (ClosedFileSystemException ex) {
                System.out.println(
                        "retained-path-rejected=true");
            }

            try (FileSystem reopened =
                    FileSystems.newFileSystem(
                        archive, Map.of())) {
                Path fresh = reopened.getPath("/data.txt");
                System.out.println(
                        "reopened-text="
                        + Files.readString(
                            fresh, StandardCharsets.UTF_8));
                System.out.println(
                        "fresh-filesystem="
                        + (fresh.getFileSystem() == reopened));
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ClosedZipFileSystemDemo.java
java ClosedZipFileSystemDemo
```

```text
inside-open=true
after-close-open=false
retained-path-rejected=true
reopened-text=HELLO
fresh-filesystem=true
```

This example is especially important: **reopening does not revive the old `Path`**. `reopened.getPath("/data.txt")` creates a new `Path` bound to the open filesystem. Because the archive was closed/flushed before reopening, the `HELLO` content can be read back.

**Ownership takeaway:** `Path` has no `close()` method of its own. You must manage the lifecycle of the **`FileSystem`** — and of every stream, channel, and reader/writer using that filesystem.

## 7. Default `FileSystem` Differs from ZIP `FileSystem` Regarding Closing

The default filesystem:

```java
FileSystem defaultFs = FileSystems.getDefault();
```

lives alongside the JVM's default provider. By contract, it cannot be closed like a separately opened ZIP filesystem; calling `defaultFs.close()` can throw `UnsupportedOperationException`.

**Do not write `try (FileSystem fs = FileSystems.getDefault())` as a universal cleanup pattern.** `try-with-resources` belongs on filesystems that a component **actually creates/opens and owns**, such as a ZIPFS via `newFileSystem`.

A dedicated ZIP filesystem:

```java
try (FileSystem zipFs =
        FileSystems.newFileSystem(zipPath, Map.of())) {
    Path entry = zipFs.getPath("/docs/file.txt");
    // Read/write here.
}
```

When code closes a ZIPFS, do not return `entry`, `Stream<Path>`, or an `InputStream` dependent on that ZIPFS for callers to use outside the scope. **Materialize independent results** (strings, bounded bytes, DTOs) or expose filesystem ownership through an API where the caller must `close` at the right time.

### 7.1. When Multiple Components Share One ZIPFS

Suppose a service caches a `FileSystem` to serve multiple requests:

```text
ArchiveManager
  ├── owns zipFs of archive X
  ├── Request A -> reads /docs/a.md
  ├── Request B -> reads /docs/b.md
  └── shutdown -> closes zipFs after active requests complete
```

If Request A calls `zipFs.close()` while Request B is reading, Request B may hit `ClosedFileSystemException` or invalid-lifecycle I/O errors. **Never let individual requests close a shared filesystem.**

Design ownership clearly:

- The component that creates the filesystem owns closing it.
- If shared, use a properly designed lifecycle manager/ref-count/lease; never just share a global variable.
- Reject new tasks when shutdown begins.
- Await/cancel existing tasks per policy, then close.
- If the ZIP file changes externally while the filesystem is open, do not assume the provider reloads automatically; design controlled reopening/versioning.
- Never keep a `Path` in a permanent cache without tracking the version/lifecycle of its owning filesystem.

### 7.2. `isOpen()` Does Not Solve Concurrent Races

The following code **is not an atomically usable check**:

```java
if (zipFs.isOpen()) {
    Files.readString(zipFs.getPath("/docs/a.md"));
}
```

Another thread can close `zipFs` **after** `isOpen()` yet **before** `Files.readString`. In concurrent systems, use proper ownership/leases and synchronization, while still handling `ClosedFileSystemException`/`IOException` at the I/O boundary.

Never catch `ClosedFileSystemException` and sleep/retry **on the same `Path`**: a closed filesystem cannot be revived by waiting. Fix the lifecycle or open a new session, then obtain a fresh `Path`.

## 8. `FileSystemNotFoundException` and `FileSystemAlreadyExistsException`: Two Other Distinct Errors

Two exceptions related to finding/mounting a `FileSystem` **are not the same** as `ClosedFileSystemException`:

- **`FileSystemNotFoundException`:** requested to look up a filesystem by URI, yet no matching instance exists within the provider's management scope. For instance, calling `FileSystems.getFileSystem(jarUri)` before mounting.
- **`FileSystemAlreadyExistsException`:** attempted to create/mount a filesystem with a URI that already has an open instance per provider contract.
- **`ClosedFileSystemException`:** you hold a `Path` of an already-closed filesystem and continue performing I/O with it.
- **`ProviderNotFoundException`:** no provider found supporting the scheme/file for the invoked factory. Can occur if the runtime lacks `jdk.zipfs`.

Never log all of these as "ZIP corrupt." A lifecycle/registration error is completely different from a corrupt archive or insufficient permissions.

### 8.1. `jar` URIs and Mount Operations

A ZIP/JAR URI typically has the form:

```text
jar:file:///.../archive.zip
```

An entry's URI can append `!/entry/path`:

```text
jar:file:///.../archive.zip!/docs/readme.md
```

A **`URI`** is not `Path.of("...")`. Choose the API for the job:

- `FileSystems.newFileSystem(jarUri, env)`: create/mount an instance when supported by the provider.
- `FileSystems.getFileSystem(jarUri)`: look up an **already-created** instance.
- `Path.of(entryUri)`: asks the provider to resolve an entry URI; for ZIPFS on the JDK, the corresponding filesystem instance usually must already exist.
- `zipFs.getPath("/docs/readme.md")`: the most direct way to obtain a `Path` when you already hold a ZIPFS instance.

Opening via URI has been available since Java 7; Java 17+ also supports convenient `Path`-based opening overloads.

### 8.2. Runnable Example: Unmounted, Duplicate Mount, and Unmounted Again

Create `ZipUriMountDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystemAlreadyExistsException;
import java.nio.file.FileSystemNotFoundException;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class ZipUriMountDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("zip-uri-");
        Path archive = dir.resolve("data.zip");
        URI jarUri = URI.create("jar:" + archive.toUri());
        URI entryUri = URI.create(
                jarUri + "!/message.txt");

        try {
            try {
                FileSystems.getFileSystem(jarUri);
                System.out.println("unexpected-mounted");
            } catch (FileSystemNotFoundException ex) {
                System.out.println("before-mount=NOT_FOUND");
            }

            try (FileSystem mounted =
                    FileSystems.newFileSystem(
                        jarUri, Map.of("create", "true"))) {
                Path item = mounted.getPath("/message.txt");
                Files.writeString(
                        item, "URI", StandardCharsets.UTF_8);

                System.out.println(
                        "mounted=" + mounted.isOpen());
                System.out.println(
                        "entry-scheme="
                        + Path.of(entryUri)
                            .getFileSystem().provider().getScheme());

                try (FileSystem duplicate =
                        FileSystems.newFileSystem(
                            jarUri, Map.of())) {
                    System.out.println(
                            "unexpected-second="
                            + duplicate.isOpen());
                } catch (FileSystemAlreadyExistsException ex) {
                    System.out.println("second-mount=ALREADY_EXISTS");
                }
            }

            try {
                FileSystems.getFileSystem(jarUri);
                System.out.println("unexpected-after-close");
            } catch (FileSystemNotFoundException ex) {
                System.out.println("after-close=NOT_FOUND");
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ZipUriMountDemo.java
java ZipUriMountDemo
```

**stdout on the standard JDK ZIP provider:**

```text
before-mount=NOT_FOUND
mounted=true
entry-scheme=jar
second-mount=ALREADY_EXISTS
after-close=NOT_FOUND
```

**Purpose:** explains URI-based lookup and mount lifecycles. Because the ZIP name in the temp directory is new, before the first `newFileSystem` no mount exists for that URI. Inside the TWR block, the provider manages one instance, so attempting to mount the same URI again reports already exists. After `close`, lookup no longer finds the mount.

**Do not turn this example into "system-wide shared ZIP mounting."** Instance lifetime is managed within the runtime/provider; another Java process will not see the same `FileSystem` object.

Some `newFileSystem(Path, Map)` overloads create instances differently from **URI-based lookup**, so do not assume every provider maps both opening styles to the same registry key. For an application, choose one consistent mount mechanism and manage ownership clearly.

## 9. Do Not Return `Path`/`Stream` from an Already-Closed ZIPFS

A problem that frequently appears when writing helpers:

```java
static Path getReportPath(Path archive)
        throws IOException {
    try (FileSystem fs =
            FileSystems.newFileSystem(archive, Map.of())) {
        return fs.getPath("/reports/latest.csv");
    }
}
```

This snippet illustrates a design flaw. When the method returns, `fs` is already closed; the caller receives a `Path` unusable for I/O.

**Similarly wrong:** returning a `Stream<Path>` created by `Files.walk(fs.getPath("/"))` while closing `fs` before the caller runs a terminal operation. Java streams are often **lazy** and hold their own resources that must be closed.

Fix according to **data-return responsibility**:

- If the method returns content, perform `Files.readString`/**streaming read** inside TWR, then return an independent object.
- If the method returns a listing, traverse and materialize `List<String>` while open; close `Stream<Path>` and ZIPFS before returning.
- If an API must return lazy paths/streams, design an `AutoCloseable` wrapper with explicit ownership so the caller keeps the filesystem alive and closes it.
- If the caller needs to update ZIPFS, accept a callback/function executed inside a service-managed scope; never let the caller keep `Path`s past that scope.

### 9.1. Runnable Example: Materializing a Listing Before Closing ZIPFS

Create `ZipScopedListingDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

public class ZipScopedListingDemo {
    static List<String> listFiles(Path archive)
            throws IOException {
        try (FileSystem zipFs =
                FileSystems.newFileSystem(
                    archive, Map.of())) {
            try (Stream<Path> entries =
                    Files.walk(zipFs.getPath("/"))) {
                return entries
                        .filter(Files::isRegularFile)
                        .map(Path::toString)
                        .sorted()
                        .toList();
            }
        }
    }

    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory("zip-list-");
        Path archive = dir.resolve("docs.zip");

        try {
            try (FileSystem zipFs =
                    FileSystems.newFileSystem(
                        archive, Map.of("create", "true"))) {
                Files.createDirectory(zipFs.getPath("/docs"));
                Files.writeString(
                        zipFs.getPath("/readme.txt"),
                        "ROOT", StandardCharsets.UTF_8);
                Files.writeString(
                        zipFs.getPath("/docs/guide.txt"),
                        "GUIDE", StandardCharsets.UTF_8);
            }

            List<String> names = listFiles(archive);
            System.out.println("names=" + names);
            System.out.println("count=" + names.size());

            try {
                names.add("/extra.txt");
                System.out.println("unexpected-mutable");
            } catch (UnsupportedOperationException ex) {
                System.out.println("immutable=true");
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ZipScopedListingDemo.java
java ZipScopedListingDemo
```

```text
names=[/docs/guide.txt, /readme.txt]
count=2
immutable=true
```

**Why is this right?** `Files.walk` creates a `Stream<Path>` that must be closed; the inner TWR in `listFiles` closes the stream **before** the ZIP filesystem. `toList()` creates an unmodifiable list containing **`String`s**, retaining no I/O-bound `Path`s. When the caller receives the list, the ZIPFS is closed yet the strings remain completely independent.

**Memory warning:** `toList()` materializes all filenames. If a ZIP contains millions of entries, use an in-scope streaming consumer, proper pagination, or enforce entry-count quotas; never call unbounded `toList()` on untrusted ZIPs.

### 9.2. `close` Can Throw `IOException`

`FileSystem.close()` comes from `Closeable`; the ZIP provider can encounter I/O errors when finalizing/flushing the archive. `try-with-resources` guarantees calling `close` and preserves **suppressed exceptions** per Java semantics, yet does not guarantee `close` always succeeds.

When ZIP updates require high reliability:

- Report success only after TWR finishes without error.
- If close/flush fails, assume the archive may be incompletely written.
- Do not delete temporary backups until confirming the outcome.
- Never catch `IOException` and return success simply because `Files.writeString` inside ZIPFS returned.
- For sensitive archives, use staging and real-filesystem publishing policies rather than overwriting production archives directly.

## 10. Classifying ZIP Filesystem Exceptions Accurately

| Exception | Kind | Usually Occurs When |
| --- | --- | --- |
| `ProviderMismatchException` | Unchecked, `IllegalArgumentException` | Passing a different-provider `Path` to an operation forbidding mixing |
| `ClosedFileSystemException` | Unchecked, `IllegalStateException` | Performing file operations via a `Path` from a closed `FileSystem` |
| `FileSystemNotFoundException` | Unchecked | Looking up a filesystem/URI not mounted or no longer registered |
| `FileSystemAlreadyExistsException` | Unchecked | Creating the same active `FileSystem` URI |
| `ProviderNotFoundException` | Unchecked | No provider for the scheme/file type to open |
| `AtomicMoveNotSupportedException` | Checked, subclass of `IOException` | Requested atomic move cannot be performed |
| `ReadOnlyFileSystemException` | Unchecked | Attempting writes on a read-only filesystem |
| `UnsupportedOperationException` | Unchecked | Provider does not support the operation/option |
| `NoSuchFileException` | Checked, subclass of `IOException` | File/entry not found for operation |
| `FileAlreadyExistsException` | Checked, subclass of `IOException` | Creating a target that already exists |
| `FileSystemException`/`IOException` | Checked | Corrupt ZIP, permissions, I/O, invalid filesystem state, or provider-specific failure |
| `InvalidPathException` | Unchecked, `IllegalArgumentException` | Path string invalid for the provider |

**Never catch `RuntimeException` and convert everything into `IOException`.** `ProviderMismatchException` indicates an API/path-construction bug; `ClosedFileSystemException` indicates a lifecycle bug. If wrapping to standardize boundaries, preserve the **cause** and log context clearly without masking the root cause as "file not found."

### 10.1. Runnable Example: Taxonomy Using Simulated Exceptions

Create `ZipExceptionTaxonomyDemo.java`:

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.ClosedFileSystemException;
import java.nio.file.FileSystemAlreadyExistsException;
import java.nio.file.FileSystemNotFoundException;
import java.nio.file.ProviderMismatchException;
import java.nio.file.ProviderNotFoundException;

public class ZipExceptionTaxonomyDemo {
    static String category(Throwable failure) {
        if (failure instanceof ProviderMismatchException) {
            return "PROVIDER_MISMATCH";
        }
        if (failure instanceof ClosedFileSystemException) {
            return "CLOSED_FILE_SYSTEM";
        }
        if (failure instanceof FileSystemNotFoundException) {
            return "NOT_MOUNTED";
        }
        if (failure instanceof FileSystemAlreadyExistsException) {
            return "ALREADY_MOUNTED";
        }
        if (failure instanceof ProviderNotFoundException) {
            return "PROVIDER_MISSING";
        }
        if (failure instanceof AtomicMoveNotSupportedException) {
            return "NO_ATOMIC_MOVE";
        }
        if (failure instanceof IOException) {
            return "IO_FAILURE";
        }
        return "OTHER_FAILURE";
    }

    public static void main(String[] args) {
        System.out.println(
                "mismatch="
                + category(new ProviderMismatchException()));
        System.out.println(
                "closed="
                + category(new ClosedFileSystemException()));
        System.out.println(
                "notfound="
                + category(new FileSystemNotFoundException()));
        System.out.println(
                "already="
                + category(new FileSystemAlreadyExistsException()));
        System.out.println(
                "provider="
                + category(new ProviderNotFoundException()));
        System.out.println(
                "atomic="
                + category(new AtomicMoveNotSupportedException(
                    "from", "to", "different file systems")));
        System.out.println(
                "io=" + category(new IOException("ZIP error")));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ZipExceptionTaxonomyDemo.java
java ZipExceptionTaxonomyDemo
```

```text
mismatch=PROVIDER_MISMATCH
closed=CLOSED_FILE_SYSTEM
notfound=NOT_MOUNTED
already=ALREADY_MOUNTED
provider=PROVIDER_MISSING
atomic=NO_ATOMIC_MOVE
io=IO_FAILURE
```

This is a **taxonomy unit test**, performing no filesystem operations. Its value lies in avoiding bad error policies: never retry provider mismatch like a network glitch, never reuse a `Path` after FS close, and never treat a missing provider as an "empty" archive.

## 11. Common Design Mistakes

### 11.1. Mixing `Path`s from Utilities Written for the Default Filesystem

A utility takes `Path directory` yet internally always writes:

```java
Path child = directory.resolve(Path.of("settings.json"));
```

This is an error-prone snippet. When `directory` belongs to ZIPFS, `Path.of("settings.json")` is created by the default provider. **Fix:** `directory.resolve("settings.json")` or `directory.resolve(directory.getFileSystem().getPath("settings.json"))`.

### 11.2. Passing `Path.getFileName()` Directly Into Another Provider's `Path`

```java
Path sourceName = zipEntry.getFileName();
Path output = localDir.resolve(sourceName);
```

With `zipEntry` on ZIPFS and `localDir` on default FS, `resolve(Path)` can mismatch. If intending to place output under the filename, validate the name and use `localDir.resolve(sourceName.toString())`; that creates a child belonging to **`localDir`'s provider**.

**Never use this trick to transfer an entire ZIP path tree blindly.** For nested entries, validate names, roots, `..`, and symlinks; see the security section below.

### 11.3. Assuming All Providers Have Identical Path Name Semantics

`Path.of("config/app.yml")` uses default OS syntax; `zipFs.getPath("/config/app.yml")` uses ZIPFS syntax. A path with `\` on Windows and a path inside a ZIP do not share completely identical semantics.

Do not assume `Path.toString` is a canonical storage format across all providers. When compatible URIs exist, use provider URI contracts; when moving bytes across providers, use `Files.copy` or streaming I/O.

### 11.4. Closing the Filesystem Inside a Helper and Returning a `Path`

`getEntry(Path archive)` opens ZIPFS, returns `Path`, and closes. The caller later calls `Files.readString` and gets `ClosedFileSystemException`. **Fix:** return independent content/DTOs or pass explicit ownership to the caller.

### 11.5. Closing a Shared Filesystem Prematurely

One request closes a shared ZIPFS that other requests are still using. **Fix:** centralize lifecycle in a single owner, manage usage counts, shutdown, and ZIP version handling per transaction/lease. Do not simply catch exceptions and hope retries clear them.

### 11.6. Using `exists(Path)` to Check Whether a `FileSystem` Is Open

`Files.exists(path)` is a boolean method that can return `false` when file state cannot be determined; it is not a complete exception diagnostic. To inspect lifecycle, check `path.getFileSystem().isOpen()` alongside real operations and reported errors. **Still never** use `isOpen()` as synchronization against concurrent close.

### 11.7. Opening the Same ZIP URI Twice and Catching Wrongly

`FileSystemAlreadyExistsException` means an instance already exists for that URI per provider—not that the ZIP file is corrupt. You may look up an open filesystem if **ownership and app policy permit**, yet **never close an instance owned by another component**.

### 11.8. Assuming `Files.copy` Handles Everything Atomically

Cross-provider copying can work, yet it is **not atomic** and does not preserve all metadata. When source/destination lie on different providers, design staging, checksum/validation, conflict handling, and cleanup rather than merely catching `IOException` and assuming archive integrity.

## 12. ZIP-Processing Service Architecture: Managing Sessions Instead of Permanent `Path` Caches

A clean API with clear ownership:

```java
public static String readArchiveEntry(
        Path archive, String entryName) throws IOException {
    try (FileSystem fs =
            FileSystems.newFileSystem(archive, Map.of())) {
        Path entry = fs.getPath(entryName);
        return Files.readString(entry);
    }
}
```

This is an illustrative method requiring imports `Path`, `IOException`, `FileSystem`, `FileSystems`, `Files`, `Map`. **For untrusted input**, validate `entryName`, limit content size, read only permitted entries, and control resources. The method returns an independent **`String`** rather than a `Path` from a closed filesystem.

For ZIPs with many entries, opening/closing the filesystem per entry is inefficient. Open **once** within a scope and process all entries before closing. If multiple threads must share the same archive, create a session/service with clear ownership and lifetime instead of calling `newFileSystem` in every method or sharing an unsynchronized variable.

### 12.1. Clear Ownership: Caller or Callee?

Two API styles:

**Service owns ZIPFS:** the service accepts a ZIP pathname, opens and closes within a single method or transaction; the caller receives only materialized data.

**Caller owns ZIPFS:** the caller opens the `FileSystem`, passes `Path`/`FileSystem` to helpers, and ensures helpers never close the resource. The caller closes after all operations finish. Type contracts should document that the resource remains open during calls.

**Never mix both styles in one helper**: if a helper closes a filesystem managed by the caller, the caller will hit `ClosedFileSystemException`.

### 12.2. A `FileSystem` Living Across Multiple Workers

If an async workflow must read a ZIP across different workers:

```text
ZIP session owner
  ├── acquire lease -> worker A
  ├── acquire lease -> worker B
  ├── release A
  ├── release B
  └── close ZIP filesystem when no leases remain and no new jobs are accepted
```

This is a logical design; Java NIO.2 **does not provide** a built-in lease/ref-count system. You must implement it per your concurrency model. Checking `FileSystem.isOpen()` before an operation is insufficient against mid-flight close races.

If only a single task is needed, the simplest solution remains TWR. Do not build a complex session manager without a real need.

## 13. Testing Across Multiple Providers: Unit, Integration, and Lifecycle

**Unit tests should verify:**

- Using `Path`s from two providers in `Path.resolve(Path)` yields the expected error on JDK ZIPFS.
- `resolve(String)` or `getFileSystem().getPath(...)` creates components in the right provider.
- `ProviderMismatchException` differs from `ClosedFileSystemException` in both cause and superclass.
- Predicates like `startsWith` do not necessarily throw on different providers.
- Classifiers preserve the taxonomy without collapsing every error into one generic code.

**Integration tests should verify:**

- The ZIPFS provider is present in the expected runtime.
- Creating a temp ZIP (non-existent name), writing contents, closing, reopening, and reading exact bytes.
- `Files.copy` from default FS into ZIP and from ZIP out to default FS.
- `Files.move` with `ATOMIC_MOVE` when source/target span providers: handle failure per contract without asserting success.
- Same URI already mounted: application detects already exists per opening mechanism.
- `FileSystems.getFileSystem(jarUri)` before mounting: not found.
- `Files.readString` on a closed ZIP `Path`: closed FS error.
- Internal ZIP paths from an old filesystem do not become valid again after reopening.
- `Files.walk`, `Files.list` on ZIPFS: close `Stream` before ZIPFS.
- Two different ZIP archives: never mix `Path`s just because both share the `jar` scheme.

**Failure and operational tests:**

- Corrupt/truncated ZIP: opening may throw `IOException`; do not lump with provider mismatch.
- Read-only filesystem/ACL: writing may throw `ReadOnlyFileSystemException`/`IOException`.
- Missing `jdk.zipfs` module in custom JRE: provider unavailable error.
- Archive modified externally while session is open: explicit reload/reopen policy.
- Close or flush failure: never report committed without verification.
- ZIP with massive entry count or decompressed size: enforce resource limits.
- Entry names containing `..`, absolute paths, cross-OS separators: guard against Zip Slip when extracting.
- Two workers reopening/mounting a shared URI concurrently: manage ownership and conflicts.
- Default FS multiple volumes/file stores: distinguish **different file stores** from **different providers**.

### 13.1. Different Providers Is Not the Same as Different `FileStore`s

**Provider** defines implementation/`Path` semantics; **`FileStore`** represents a storage/volume exposed by a filesystem. Two `Path`s on two physical drives can both belong to the default `file` provider, so `resolve(Path)` need not throw `ProviderMismatchException` — yet atomic moves may still be unavailable across two file stores.

Conversely, ZIPFS and default FS have different providers even when the ZIP file is stored **on the exact same physical drive**. This is an abstraction-layer difference, not merely physical distance.

### 13.2. Provider Mismatch Is Not a ZIP Encoding Issue

Vietnamese characters or Unicode filenames inside a ZIP do not cause `ProviderMismatchException`. If you encounter entry-name encoding errors on a specific archive, that is a separate issue: ZIP provider charset policy, entry metadata, input format, or corrupt data. Never try to fix `ProviderMismatchException` by tweaking UTF-8 or filename formatting when the true cause is passing a `Path` from the wrong provider.

## 14. Security and Untrusted ZIP Data

A ZIP may contain entries meant for **reading or extraction**. Even after fixing providers and keeping filesystems open, you must validate data:

- **Zip Slip/path traversal:** entry names with `..` or absolute paths can escape the extraction directory if joined carelessly.
- **Symbolic links/junctions:** lexical `normalize().startsWith(root)` is only one layer and does not prevent escapes if parent directories are links or swapped concurrently.
- **Resource exhaustion:** ZIP bombs, tiny compressed files expanding hugely, millions of entries, zip64, or deep nesting.
- **Data validation:** verify checksums, file formats, content types, schemas, sizes, and integrity as required.
- **Filesystem permissions:** write only into service-controlled directories with least privilege.
- **Overwrites:** use unique destinations or collision policies; never let user-supplied names overwrite critical files.
- **Information disclosure:** exception logs can leak ZIP/local paths; sanitize log contents.

A syntactic path guard:

```java
Path root = trustedDestination.toAbsolutePath().normalize();
Path candidate = root.resolve(entryName).normalize();
if (!candidate.startsWith(root)) {
    throw new IllegalArgumentException(
            "Archive entry escapes destination");
}
```

This is an **illustrative lexical guard snippet, not a complete sandbox**. Untrusted `entryName`s must be validated structurally, and filesystem operations need symlink/TOCTOU defenses, quotas, and explicit overwrite policies.

**Provider mismatch and closed FS are technical bugs**, whereas archive boundary security is an independent problem. Never treat code that avoids those two exceptions as proof of safe ZIP handling.

## 15. Common Errors and Remediation Guide

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `zipDir.resolve(Path.of("a.txt"))` throws ProviderMismatch | Child `Path` belongs to default FS | Use `zipDir.resolve("a.txt")` |
| `zipPath.relativize(localPath)` fails | Two `Path`s have different providers/filesystems | Relativize only compatible paths; do not convert blindly via string |
| `zipPath.compareTo(localPath)` fails | Ordering across providers is undefined | Sort by domain key/strings if appropriate; never mix `Path`s |
| `zipPath.startsWith(localPath)` returns `false` | Two paths do not share a provider | Check provider and boundaries separately |
| `Files.copy(zipPath, localPath)` succeeds | Copy API supports different providers | Valid behavior; still handle partial copies |
| `Files.move(..., ATOMIC_MOVE)` fails | Different providers/file stores, non-atomic | Use staging/publish policy or fail explicitly |
| `Files.readString(inner)` after `try` throws Closed FS | ZIPFS closed while caller kept `Path` | Read inside scope or reopen and get a fresh `Path` |
| `inner.toString()` still works after close | Lexical operation needing no I/O | Never use to infer FS is alive |
| `FileSystems.getFileSystem(jarUri)` throws NotFound | Not mounted or no longer registered | Create/mount per ownership policy |
| `newFileSystem(jarUri,...)` throws AlreadyExists | URI already has an active mount | Reuse under control or avoid duplicate mounts |
| `newFileSystem(...)` throws ProviderNotFound | Missing provider/module | Add ZIPFS to runtime or choose another ZIP handler |
| ZIP written but empty/corrupt after crash | Close/flush failed, interrupted write | Never report commit before close; use staging, verify |
| `FileSystem.close` called inside a worker | Broken shared resource ownership | Owner closes after workers finish |
| Cached ZIPFS `Path` still used after reopen | `Path` belongs to old instance | Recreate `Path` from the new filesystem |
| Default FS `close()` fails | Not a closeable resource like ZIPFS | Never wrap `FileSystems.getDefault()` in TWR |
| `Path.of(zipEntry.toString())` reads wrong local file | Converted pathname across providers via string | Use original ZIP `Path` for I/O, `Files.copy` to transfer data |
| ZIP name with `../` writes outside root | Zip Slip | Validate entry names, root, symlinks, quotas |
| `FileSystems.newFileSystem` opens existing archive with wrong `create` env | Inappropriate factory/provider options | Distinguish creating new ZIP vs opening existing ZIP |
| Passes on full JDK yet fails on custom runtime | `jdk.zipfs` module missing | Test module/provider in deployed runtime |

## 16. Code Review Checklist

1. Which `FileSystem` does each `Path` belong to? What is the provider scheme?
2. Are you mixing default-provider `Path.of(...)` into `resolve(Path)` on a ZIP `Path`?
3. When only a child name is needed, did you use `resolve(String)`/`getFileSystem().getPath`?
4. When operating on two `Path`s together, does the contract allow cross-provider use?
5. Do you understand how `Files.copy` differs from `Path.resolve(Path)` regarding cross-provider support?
6. Do you distinguish **same provider** from **same `FileSystem` instance**?
7. Do you avoid misusing `Path.toString` to convert file identity across providers?
8. Is it clear which component owns the `FileSystem` and is responsible for closing it?
9. Do you use TWR for dedicated ZIPFSs while never closing the default `FileSystem`?
10. Do you close `Files.walk/list` streams before closing ZIPFS?
11. Do you avoid returning ZIPFS-bound `Path`/`Stream<Path>` after ZIPFS closes?
12. Could another thread close ZIPFS while I/O is running?
13. Do you recognize that `isOpen()` is non-atomic with respect to closing?
14. When reopening a ZIP, do you obtain a fresh `Path` rather than using a retained `Path`?
15. Do you distinguish `ProviderMismatchException` from `ClosedFileSystemException` by superclass and root cause?
16. Do you distinguish `FileSystemNotFoundException`, `FileSystemAlreadyExistsException`, and `ProviderNotFoundException`?
17. With `FileSystems.getFileSystem(jarUri)`, is the URI already mounted in the runtime/provider?
18. Do you handle missing `jdk.zipfs` in custom JRE/`jlink` runtimes?
19. With cross-provider `Files.move`, do you avoid expecting atomicity?
20. With `Files.copy`, do you handle partial destinations and metadata loss?
21. Do you wait for close/flush to succeed before declaring an archive committed?
22. Do you create new ZIPs at **non-existent** paths when using `create` env?
23. Do tests avoid touching real archives or project sources when only demos are needed?
24. Do you validate untrusted ZIP inputs: path traversal, symlinks, zip bombs, quotas?
25. Do you avoid exposing full sensitive paths/metadata in logs?
26. Do you test across providers/file stores/runtime modes rather than only the local default FS?
27. Do you avoid converting all runtime exceptions into generic `IOException`s?
28. Do you test real error conditions rather than just checking `Path.toString` after close?
29. Do you account for each filesystem's case-sensitivity and path-separator semantics?
30. Have you documented the API's lifetime contract for callers and background workers?

## 17. Practice Exercises

**Exercise 1 — Provider identity.** Run `ZipProviderIdentityDemo`. Write code printing `getFileSystem()`/`provider()` and explain why `file` and `jar` are two distinct `Path` origins.

**Exercise 2 — Mismatch.** Run `ZipPathMismatchDemo`. Try adding `zipPath.startsWith(defaultChild)` and observe its behavior. Why might a method return `false` instead of throwing?

**Exercise 3 — Fix `Path`.** Write `safeChild(Path parent, String name)` based on `parent.resolve(name)`. Add validation rejecting absolute names or `..` when the root is server-managed.

**Exercise 4 — Cross-provider copy.** Run `ZipCrossProviderCopyDemo`. Compare `Files.copy` with `zipPath.resolve(defaultPath)`. Why is copy valid while resolve mismatches?

**Exercise 5 — Reopen.** Run `ClosedZipFileSystemDemo`. Keep `Path retained` after close, try `getFileName()`, then try `Files.readString`. Explain the difference between lexical and I/O operations.

**Exercise 6 — URI mount.** Run `ZipUriMountDemo`. Predict the outcomes of `getFileSystem(jarUri)` before/after mounting and `newFileSystem(jarUri)` while the URI is active.

**Exercise 7 — Ownership.** Run `ZipScopedListingDemo`. Try modifying `listFiles` to return `Stream<Path>` after TWR and explain why that design is broken; redesign using a callback or DTO.

**Exercise 8 — Exception taxonomy.** Run `ZipExceptionTaxonomyDemo`. Why shouldn't you retry `ProviderMismatchException` without fixing path construction? When does `ProviderNotFoundException` signal a runtime configuration error?

**Exercise 9 — Different `FileSystem`s, same provider.** Create two open ZIP archives and compare `getFileSystem()`, schemes, and `Path` names. Why does sharing `jar` not prove two paths can be combined?

**Exercise 10 — Cross-provider move.** Try `Files.move(local, zipEntry, ATOMIC_MOVE)` in a sandbox. Handle `AtomicMoveNotSupportedException` and design a fallback with clear staging/checksum/commit.

**Exercise 11 — Corrupt ZIP.** Create an empty `bad.zip` file and try opening `newFileSystem(badZip, Map.of())`. Distinguish `IOException` from a corrupt ZIP versus `ProviderNotFoundException`/`ClosedFileSystemException`.

**Exercise 12 — Runtime.** Use a full JDK and a suitable custom runtime to test the `jdk.zipfs` module. Show how to report a configuration error if ZIPFS is required.

**Exercise 13 — Multi-threaded.** Design a manager with leases/ref-counts so one worker cannot close a filesystem another worker is using. Explain why checking `isOpen()` alone is insufficient.

**Exercise 14 — Cross-archive.** Compare `/docs/readme.md` across two different ZIPs. Define a logical document ID distinguishing archive identity and entry name.

**Exercise 15 — Security.** Create a ZIP containing `../../escape.txt` in a valid test environment and design root-controlled extraction. Explain the limits of lexical checks when the target directory contains symlinks.

## 18. Conclusion

- A `Path` is bound to **one `FileSystem`**, not just a string. A `FileSystem` is bound to a **provider**; default filesystem and ZIPFS usually differ (`file` vs `jar`).
- **`ProviderMismatchException`** is an unchecked `IllegalArgumentException`, occurring when an API forbids mixing objects from different providers. Use `resolve(String)`/`fs.getPath` to build children from the right filesystem.
- **`ClosedFileSystemException`** is an unchecked `IllegalStateException`, occurring when performing I/O through a closed filesystem. Reopen ZIPFS and create a **fresh `Path`**, never reusing a `Path` kept from an old instance.
- **Do not treat all two-`Path` operations alike:** `Files.copy` works across providers, while `Path.resolve(Path)` is incompatible. Cross-provider `Files.move` does not guarantee atomicity.
- **ZIPFS must have a clear lifecycle:** TWR, ownership, closing streams before the filesystem, and never returning filesystem-bound `Path`/`Stream`s outside a closed scope.
- **`FileSystemNotFoundException`, `FileSystemAlreadyExistsException`, and `ProviderNotFoundException`** reflect mount/provider mechanics distinct from the two central errors.
- **The default `FileSystem` must not be closed like a ZIPFS**, and `isOpen()` does not solve concurrent races by itself.
- **Test against a real ZIP provider**, read data back after close/reopen, and verify the runtime includes `jdk.zipfs` when required.
- **ZIP security** requires defending against traversal, symlinks, unbounded decompression, and partial copies; fixing provider mismatch does not solve those issues.
- All guidance uses **Java 17+ and still-current NIO.2**, without relying on legacy approaches.

## Official Documentation

- [ProviderMismatchException — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/ProviderMismatchException.html): definition and inheritance hierarchy.
- [ClosedFileSystemException — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/ClosedFileSystemException.html): operations on closed filesystems.
- [FileSystem — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileSystem.html): ownership, `isOpen`, `close`, and paths.
- [FileSystems — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileSystems.html): `newFileSystem`, `getFileSystem`, providers, and URIs.
- [Path — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html): `resolve`, `relativize`, `startsWith`, and filesystem association.
- [Files — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): cross-provider copy/move, `readString`, `walk`/`list`, and I/O errors.
- [FileSystemProvider — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html): provider contract, scheme, and implementation differences.
- [JDK ZIP File System Provider](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jar.html): JAR/ZIP tool reference; for ZIPFS configuration, consult the `jdk.zipfs` module documentation of your running JDK distribution.
