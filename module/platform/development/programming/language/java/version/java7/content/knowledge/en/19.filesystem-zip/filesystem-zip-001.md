# Relationship Between `Path`, `FileSystem`, and `FileSystemProvider` in Java NIO.2

> **Goal:** Understand clearly how a `Path` belongs to a `FileSystem`, how a `FileSystem` is implemented by a `FileSystemProvider`, and how `Files` performs I/O across different filesystems. This lesson uses NIO.2 APIs from Java 7 that remain useful in Java 17+, especially the default filesystem and the ZIP filesystem provided by the `jdk.zipfs` module. Eight standalone programs were compiled and run with JDK 17. Newer helpers such as `Map.of` (Java 9), `Path.of` and `Files.readString/writeString` (Java 11), as well as certain `newFileSystem(Path,...)` overloads (Java 13) are explicitly noted so they are not mistaken for Java 7 APIs.

## 1. The Big Picture

```text
           java.nio.file.Files
                    |
              operates on
                    |
                    v
               Path object
                    |
        path.getFileSystem()
                    |
                    v
           FileSystem instance
                    |
              fs.provider()
                    |
                    v
           FileSystemProvider
             URI scheme / SPI

Provider "file"
  +-- default FileSystem
         +-- Path on host disk, mount, or volume

Provider "jar"
  +-- ZIP FileSystem A (a.zip)
  |      +-- /docs/readme.txt
  +-- ZIP FileSystem B (b.zip)
         +-- /docs/readme.txt
```

A single provider can supply multiple `FileSystem` instances. Two ZIP `Path`s that both print `/docs/readme.txt` do not necessarily refer to the same file: each `Path` belongs to its own archive/instance.

| Object | Nature | Relationship API | What Not to Confuse |
| --- | --- | --- | --- |
| `Path` | Path within a namespace | `path.getFileSystem()` | Does not necessarily represent an existing file |
| `FileSystem` | Instance with roots, `Path` factories, and capabilities | `fs.getPath()`, `fs.provider()` | Not always a physical drive |
| `FileSystemProvider` | SPI/factory implementing filesystem operations | `provider.getScheme()` | One provider does not have only one FS |
| `FileSystems` | Static factories/lookup | `getDefault()`, `newFileSystem()` | Not an instance |
| `Files` | Static I/O utilities | `copy()`, `readAttributes()` | Not limited to the host filesystem |
| `FileStore` | Storage area information | `Files.getFileStore(path)` | Not a provider |

From an existing `Path`:

```java
FileSystem fs = path.getFileSystem();
java.nio.file.spi.FileSystemProvider provider = fs.provider();
String scheme = provider.getScheme();
```

This is a **snippet**, not a standalone runnable class. It only retrieves object relationships and does not need to create a file.

## 2. `Path`: Path and Namespace, Not an Open File

`Path` is an interface. It can represent a file name, directory, or symbolic link, even when the actual entry **does not yet exist**.

```java
Path p = Path.of("reports", "2026", "summary.txt");
Path parent = p.getParent();
Path name = p.getFileName();
Path next = p.resolveSibling("summary-new.txt");
```

This is a snippet requiring `import java.nio.file.Path`; it performs no I/O. `Path.of` has existed since Java 11. If targeting Java 7, use `Paths.get("reports","2026","summary.txt")`.

### 2.1. `Path` Methods and I/O Are Two Different Groups

| Method | Meaning | Requires a Real File? |
| --- | --- | --- |
| `getFileName()`, `getParent()` | Inspect name components | No |
| `resolve()`, `resolveSibling()` | Combine names | No |
| `normalize()` | Remove `.` and `..` syntactically | No |
| `relativize()` | Compute a relative path | No, but requires compatible `Path`s |
| `isAbsolute()` | Check whether the `Path` has a root | No |
| `toAbsolutePath()` | Produce an absolute path based on FS/context | Not necessarily |
| `toUri()` | Convert to a URI according to the provider | Not necessarily |
| `toRealPath()` | Verify and resolve the real path | **Performs I/O** |
| `Files.readString()` | Read actual bytes/text | **Performs I/O** |
| `Files.readAttributes()` | Read metadata | **Performs I/O** |

`normalize()` does not resolve symlinks, does not guarantee the path exists, and is insufficient to prevent path traversal/TOCTOU.

### 2.2. Creating a `Path` in the Right Filesystem

- `Path.of("a.txt")` → default FS, Java 11+.
- `Paths.get("a.txt")` → default FS, Java 7+.
- `FileSystems.getDefault().getPath("a.txt")` → default FS.
- `zipFs.getPath("/docs/a.txt")` → the selected ZIPFS instance.
- `root.resolve("child.txt")` → a `Path` belonging to `root`'s filesystem.

A library accepting `Path root` that wants to support both host and ZIP should use `root.resolve("child.txt")`. Calling `Path.of("child.txt")` midway switches back to the default FS, which can cause I/O operations to target the wrong namespace.

### 2.3. Do Not Use a `Path` Name as a Global File Identity

Two different ZIP archives can both contain `/same.txt`, or the host and a ZIP can both have `/docs/readme.txt`. Identical strings do not mean the same object. You must consider which `FileSystem` instance the `Path` belongs to, its URI/provider, and the semantics of the operation.

## 3. `FileSystem`: Source of `Path`s and Manager of Capabilities/Lifecycle

`java.nio.file.FileSystem` provides:
- `getPath(String,String...)`: `Path` factory within that namespace.
- `provider()`: the provider managing the instance.
- `getSeparator()`, `getRootDirectories()`: path/root structure.
- `getFileStores()`: information about storage areas according to the provider.
- `supportedFileAttributeViews()`: readable attribute views.
- `getPathMatcher()`, `newWatchService()`: pattern matching and watch service if supported.
- `isOpen()`, `isReadOnly()`, `close()`: lifecycle and state.

**Do not equate `FileSystem` with `FileStore`.** A single default `FileSystem` on Windows can access multiple volumes, whereas a ZIP `FileSystem` represents a single archive as its own namespace.

`FileSystem` is a closeable resource. However, **do not close the default `FileSystem`**: the JVM manages it. For a ZIPFS opened by the application itself, use try-with-resources to close it when finished; a `Path` bound to a closed instance can no longer be safely used for I/O.

## 4. `FileSystemProvider`: SPI and Filesystem Factory

`java.nio.file.spi.FileSystemProvider` is the Service Provider Interface providing operations to create/open filesystems, query `Path`s, and perform I/O. A provider has a URI scheme, for example:
- `file`: the default provider.
- `jar`: the ZIPFS provider supplied by the JDK `jdk.zipfs` module when present in the runtime.
- Custom providers: virtual filesystems or other storage services, with their own semantics.

A provider can:
1. Create/look up a `FileSystem` via `newFileSystem(URI,Map)` and `getFileSystem(URI)`.
2. Return a `Path` for a URI in a format accepted by the provider.
3. Support I/O, metadata, and directory operations via `Files` and related APIs.
4. Signal unsupported optional operations with an appropriate exception.

### 4.1. Information About Installed Providers

`FileSystemProvider.installedProviders()` returns the list of providers in the current runtime. On a full-module JDK, `file` and `jar` are typically present; a minimized runtime built with `jlink` might lack `jdk.zipfs`. **Do not guess capabilities solely from the OS name.**

### 4.2. You Usually Do Not Need to Write Your Own Provider

To read from the host or a ZIP, an application only needs `Path`/`Files`/`FileSystems`. Writing a new provider is infrastructure work requiring the implementation of many operations and contracts; it is not a routine task for NIO.2 users.

## 5. `Files`: Static Utility Class Performing I/O on `Path`

`Files` provides methods such as:

```java
Files.writeString(path, "hello");
String value = Files.readString(path);
long size = Files.size(path);
```

This is a Java 11+ snippet inside a method handling `IOException`. `Files` applies the operation to `path` using its corresponding provider. If `Path` is inside a ZIPFS, it operates on a ZIP entry; if in the default FS, it operates on a host file.

Not all providers support the same features: symlinks, POSIX permissions, watch services, atomic moves, and metadata views can all differ.

## 6. Default FileSystem

`FileSystems.getDefault()` returns the JVM's default FS; the default provider uses the `file` scheme. `Path.of(String...)` and `Paths.get(String...)` obtain `Path`s from this filesystem.

### 6.1. Program 1 — `Path` → FS → Provider

Save as `ProviderLayersDemo.java`:

```java
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.nio.file.spi.FileSystemProvider;

public class ProviderLayersDemo {
    public static void main(String[] args) {
        FileSystem system = FileSystems.getDefault();
        Path relative = Path.of("project", "report.txt");
        FileSystemProvider provider = system.provider();

        System.out.println("pathUsesDefault=" + (relative.getFileSystem() == system));
        System.out.println("providerMatches=" +
                (relative.getFileSystem().provider() == provider));
        System.out.println("defaultScheme=" + provider.getScheme());
        System.out.println("relativePath=" + !relative.isAbsolute());
        System.out.println("defaultOpen=" + system.isOpen());
        System.out.println("fileProviderInstalled=" +
                FileSystemProvider.installedProviders().stream()
                        .anyMatch(p -> p.getScheme().equalsIgnoreCase("file")));
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ProviderLayersDemo.java
java ProviderLayersDemo
```

Stdout tested on JDK 17:

```text
pathUsesDefault=true
providerMatches=true
defaultScheme=file
relativePath=true
defaultOpen=true
fileProviderInstalled=true
```

The output proves that a `Path` from `Path.of` belongs to the default FS and the `file` provider. It does not create an actual `project/report.txt` file. `relativePath=true` because there is no absolute root in the example.

### 6.2. Program 2 — Do Not Close the Default FS

Save as `DefaultFileSystemLifetimeDemo.java`:

```java
import java.io.IOException;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;

public class DefaultFileSystemLifetimeDemo {
    public static void main(String[] args) throws IOException {
        FileSystem fs = FileSystems.getDefault();
        System.out.println("defaultOpenBefore=" + fs.isOpen());
        try {
            fs.close();
            System.out.println("defaultClose=UNEXPECTED");
        } catch (UnsupportedOperationException expected) {
            System.out.println("defaultClose=UnsupportedOperationException");
        }
        System.out.println("defaultOpenAfter=" + fs.isOpen());
    }
}
```

```bash
javac -encoding UTF-8 --release 17 DefaultFileSystemLifetimeDemo.java
java DefaultFileSystemLifetimeDemo
```

Verified stdout:

```text
defaultOpenBefore=true
defaultClose=UnsupportedOperationException
defaultOpenAfter=true
```

The program demonstrates the contract of the default provider: closing is not supported this way, and the FS remains open. In real code, **never call `close` on the default FS**, and especially do not close `path.getFileSystem()` when the `Path` was passed in by a caller.

## 7. `FileSystems` Is a Factory Class, Not an Instance

Important static methods:

| API | Function |
| --- | --- |
| `FileSystems.getDefault()` | Get the default `FileSystem` |
| `FileSystems.getFileSystem(URI)` | Look up an existing `FileSystem` by URI |
| `FileSystems.newFileSystem(URI,Map)` | Create/mount a `FileSystem` by provider URI scheme |
| `FileSystems.newFileSystem(URI,Map,ClassLoader)` | Includes a class loader to locate the provider |
| `FileSystems.newFileSystem(Path,ClassLoader)` | Ask providers to open a file as a filesystem |
| `FileSystems.newFileSystem(Path)` | Convenience overload available since Java 13 |
| `FileSystems.newFileSystem(Path,Map)` | Overload since Java 13 accepting options |

`getFileSystem` only looks up an instance; it does not auto-mount a ZIP. `newFileSystem` asks a provider to create an instance. If the provider is absent, `ProviderNotFoundException` is thrown. If a URI is already mounted and the provider does not allow duplicate mounts, `FileSystemAlreadyExistsException` may be thrown.

### 7.1. Selecting a Provider by URI Scheme

When opening a ZIP/JAR, use a `jar:` URI, not the host `file:` URI:

```java
Path archive = Path.of("archive.zip");
URI zipUri = URI.create("jar:" + archive.toUri());
FileSystem zipFs =
        FileSystems.newFileSystem(zipUri, Map.of("create","true"));
```

This is a snippet requiring `import java.net.URI`, `java.nio.file.*`, and `java.util.Map` inside a method handling `IOException`. `Map.of("create","true")` is an option of the **ZIP provider**, not a universal option for all `FileSystemProvider`s.

Use `archive.toUri()` to get proper encoding of the host path (especially spaces/Unicode), avoiding manual concatenation of raw Windows paths into a URI.

### 7.2. A URI Scheme Is Not the Full `FileSystem` Identity

`jar` identifies the ZIP-type provider; the URI also contains the archive address. Two URIs corresponding to `a.zip` and `b.zip` can open two independent FS instances. A ZIPFS does not become a new host volume simply because it has a different scheme.

## 8. ZIP FileSystem Provided by the `jdk.zipfs` Module

The modern JDK module `jdk.zipfs` presents a ZIP/JAR archive as a filesystem with root `/`:

```text
Host default FS ("file"):
  /tmp/bundle.zip   <-- host Path

ZIPFS ("jar") mounted from bundle.zip:
  /
  /docs/
  /docs/readme.txt  <-- ZIP Path
```

`archive` is a host `Path` to the **ZIP file**, whereas `zipFs.getPath("/docs/readme.txt")` is a `Path` belonging to the **archive namespace**, not the host path `/docs/readme.txt`.

### 8.1. Opening/Writing a ZIP with try-with-resources

```java
Path archive = Path.of("bundle.zip");
URI uri = URI.create("jar:" + archive.toUri());

try (FileSystem zipFs =
        FileSystems.newFileSystem(uri, Map.of("create","true"))) {
    Path entry = zipFs.getPath("/docs/readme.txt");
    Files.createDirectories(entry.getParent());
    Files.writeString(entry, "IN ZIP");
}
```

This is a Java 17 snippet in a method handling `IOException`. `create` tells the provider to create the archive if it does not yet exist. Closing the `FileSystem` may be needed to persist changes; **`close` can throw `IOException`**. A ZIPFS is opened from a host archive file, but ZIP entries are not separate host files.

### 8.2. API Usage Across Versions

- Java 7: `Path`, `Files`, `FileSystem`, `FileSystems`, `FileSystemProvider`, `newFileSystem(URI,Map)`.
- Java 9: `Map.of` and the `jdk.zipfs` module architecture.
- Java 11: `Path.of`, `Files.readString`, `Files.writeString`.
- Java 13: `FileSystems.newFileSystem(Path)` / `newFileSystem(Path,Map)` convenience overloads.
- Java 17+: all of the modern APIs above remain useful; examples use `--release 17`.

Do not misattribute newer convenience APIs to Java 7, and do not label the NIO.2 core as legacy.

## 9. Program 3 — Comparing `file` and `jar`

Save as `ZipProviderDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.*;
import java.nio.file.spi.FileSystemProvider;
import java.util.Map;

public class ZipProviderDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("zip-provider-");
        Path archive = dir.resolve("bundle.zip");
        URI zipUri = URI.create("jar:" + archive.toUri());
        try {
            try (FileSystem zipFs =
                    FileSystems.newFileSystem(zipUri, Map.of("create", "true"))) {
                Path inside = zipFs.getPath("/docs/readme.txt");
                Files.createDirectories(inside.getParent());
                Files.writeString(inside, "ZIPFS");

                System.out.println("defaultScheme=" +
                        FileSystems.getDefault().provider().getScheme());
                System.out.println("zipScheme=" + zipFs.provider().getScheme());
                System.out.println("pathUsesZip=" + (inside.getFileSystem() == zipFs));
                System.out.println("fsDifferent=" +
                        (inside.getFileSystem() != archive.getFileSystem()));
                System.out.println("jarProviderInstalled=" +
                        FileSystemProvider.installedProviders().stream()
                                .anyMatch(p -> p.getScheme().equalsIgnoreCase("jar")));
                System.out.println("insideUriScheme=" + inside.toUri().getScheme());
                System.out.println("content=" + Files.readString(inside));
            }
            System.out.println("archiveRemains=" + Files.exists(archive));
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ZipProviderDemo.java
java ZipProviderDemo
```

Stdout tested on JDK 17 with `jdk.zipfs`:

```text
defaultScheme=file
zipScheme=jar
pathUsesZip=true
fsDifferent=true
jarProviderInstalled=true
insideUriScheme=jar
content=ZIPFS
archiveRemains=true
```

**Interpretation:**
- `defaultScheme=file` and `zipScheme=jar` are the schemes of the two providers.
- `pathUsesZip=true` proves the ZIP `Path` returns the right FS instance.
- `fsDifferent=true`: the host archive `Path` and the ZIP entry belong to two different FSs.
- `jarProviderInstalled=true` holds for the tested JDK, not guaranteed on a custom runtime stripped of modules.
- `insideUriScheme=jar`: the URI generated by the provider for the ZIP entry has the `jar` scheme.
- `archiveRemains=true`: closing the ZIPFS does not delete the host archive file; the demo deletes it separately in `finally`.

## 10. Creating/Transforming `Path`s Inside a ZIP

`zipFs.getPath("/")` is the root of the ZIPFS, not the host root. Operations like `relativize` and `normalize` process names according to ZIPFS semantics.

```java
Path root = zipFs.getPath("/");
Path file = zipFs.getPath("/docs/readme.txt");
Path relative = root.relativize(file);
Path normalized = zipFs.getPath("/docs/../readme.txt").normalize();
```

This is a snippet. `relative` is typically `docs/readme.txt` and `normalized` is `/readme.txt`. Normalize **does not create a file**, does not prove the entry exists, and is not a security check for paths with symbolic links.

### 10.1. Program 4 — `Path` Operations in ZIPFS

Save as `ZipPathOperationsDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.*;
import java.util.Map;

public class ZipPathOperationsDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("zip-path-");
        Path archive = dir.resolve("data.zip");
        URI uri = URI.create("jar:" + archive.toUri());
        try {
            try (FileSystem fs = FileSystems.newFileSystem(
                    uri, Map.of("create", "true"))) {
                Path file = fs.getPath("/docs/readme.txt");
                Files.createDirectories(file.getParent());
                Files.writeString(file, "HI");
                Path raw = fs.getPath("/docs/../readme.txt");

                System.out.println("zipRoot=" + fs.getPath("/"));
                System.out.println("insideAbsolute=" + file.isAbsolute());
                System.out.println("relative=" + fs.getPath("/").relativize(file));
                System.out.println("normalize=" + raw.normalize());
                System.out.println("zipReal=" + file.toRealPath());
                System.out.println("zipContent=" + Files.readString(file));
                System.out.println("zipFileStores=" +
                        fs.getFileStores().iterator().hasNext());
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ZipPathOperationsDemo.java
java ZipPathOperationsDemo
```

Verified stdout:

```text
zipRoot=/
insideAbsolute=true
relative=docs/readme.txt
normalize=/readme.txt
zipReal=/docs/readme.txt
zipContent=HI
zipFileStores=true
```

**Note:** `zipReal` is still a ZIPFS `Path`, not a separate `/docs/readme.txt` file on the host. `getFileStores` provides a storage abstraction per provider; it does not prove the archive is a new physical volume.

## 11. Two ZIP `FileSystem`s Can Share a Provider Without Sharing Data

A single `jar` ZIP provider can create instances A and B for two archives. Two `Path`s can both have the name `/same.txt` yet hold different data.

### 11.1. A Caveat with `resolve(Path)`

According to the `Path.resolve(Path other)` Javadoc, if `other` is **absolute**, `resolve` returns `other`. Therefore, a foreign absolute `Path` can yield a result belonging to another FS even though the base belongs to the current FS.

If `other` is a relative `Path` belonging to another filesystem, the provider may:
- throw `ProviderMismatchException`;
- or extract components from `other` and interpret them in the base's namespace.

Do not assume `resolve` is a "function that forces any `Path` into the left-hand side's namespace." When you want to create a child of `base`, use `base.resolve("child.txt")` or `base.getFileSystem().getPath("child.txt")`.

## 12. Program 5 — Two ZIPs with the Same Provider, Different Instances

Save as `TwoZipFileSystemsDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.*;
import java.util.Map;

public class TwoZipFileSystemsDemo {
    public static void main(String[] args) throws IOException {
        Path folder = Files.createTempDirectory("two-zipfs-");
        Path aZip = folder.resolve("a.zip");
        Path bZip = folder.resolve("b.zip");
        try {
            URI aUri = URI.create("jar:" + aZip.toUri());
            URI bUri = URI.create("jar:" + bZip.toUri());
            try (FileSystem a = FileSystems.newFileSystem(aUri, Map.of("create", "true"));
                 FileSystem b = FileSystems.newFileSystem(bUri, Map.of("create", "true"))) {
                Path pa = a.getPath("/same.txt");
                Path pb = b.getPath("/same.txt");
                Files.writeString(pa, "A");
                Files.writeString(pb, "B");

                System.out.println("providerSame=" + (a.provider() == b.provider()));
                System.out.println("filesystemDifferent=" + (a != b));
                System.out.println("pathNamesEqual=" + pa.toString().equals(pb.toString()));
                System.out.println("pathObjectsEqual=" + pa.equals(pb));
                System.out.println("aContent=" + Files.readString(pa));
                System.out.println("bContent=" + Files.readString(pb));

                Path relativeFromB = b.getPath("nested.txt");
                Path joined = pa.getParent().resolve(relativeFromB);
                System.out.println("joinedUsesA=" + (joined.getFileSystem() == a));
                System.out.println("joinedPath=" + joined);

                Path absoluteFromB = b.getPath("/absolute.txt");
                Path result = pa.getParent().resolve(absoluteFromB);
                System.out.println("absoluteUsesB=" + (result.getFileSystem() == b));
            }
        } finally {
            Files.deleteIfExists(aZip);
            Files.deleteIfExists(bZip);
            Files.deleteIfExists(folder);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 TwoZipFileSystemsDemo.java
java TwoZipFileSystemsDemo
```

Verified stdout:

```text
providerSame=true
filesystemDifferent=true
pathNamesEqual=true
pathObjectsEqual=false
aContent=A
bContent=B
joinedUsesA=true
joinedPath=/nested.txt
absoluteUsesB=true
```

### 12.1. Meaning of the Comparisons

`providerSame=true`: same `jar` provider. `filesystemDifferent=true`: two separate instances. `pathNamesEqual=true` only compares name strings, whereas `pathObjectsEqual=false` shows that the `Path` objects belong to two different ZIP archives. Different A/B contents prove independent namespaces.

### 12.2. Why Does `resolve` Produce Surprising Results?

`joinedUsesA=true` is the behavior of the JDK 17 ZIP provider when receiving a relative `Path` from another ZIPFS and joining its components onto A's base. `absoluteUsesB=true` reflects the rule that an absolute argument is returned directly. **Do not infer that all providers perform foreign relative `resolve` the same way.** Proactively construct `Path`s in the intended namespace.

## 13. Cross-Provider I/O: `Files.copy` Differs from `Path.resolve`

`Files.copy` can copy content between different filesystems when both source and target providers support the required operations. It does not share the same meaning as `Path.resolve`.

| Situation | What to Do |
| --- | --- |
| Copy a host file into a ZIP | `Files.copy(hostPath, zipFs.getPath("/a.txt"))` |
| Copy a ZIP entry out to the host | `Files.copy(zipEntry, hostDir.resolve("a.txt"))` |
| Create a child `Path` inside a ZIP | `zipFs.getPath("/dir").resolve("a.txt")` |
| Create a child `Path` on the host | `hostDir.resolve("a.txt")` |
| Read attributes of a ZIP entry | `Files.readAttributes(zipEntry, ...)` |
| Read bytes of the host ZIP archive | Perform I/O on `archive` belonging to the default FS |

With `copy`, you must define an overwrite policy, permissions, size limits, and error recovery. `COPY_ATTRIBUTES` does not guarantee that all POSIX/ACL metadata will match identically across providers.

## 14. Program 6 — Copy host → ZIP → host

Save as `CrossProviderCopyDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.*;
import java.util.Map;

public class CrossProviderCopyDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("cross-provider-");
        Path input = dir.resolve("input.txt");
        Path archive = dir.resolve("data.zip");
        Path restored = dir.resolve("restored.txt");
        try {
            Files.writeString(input, "HELLO ZIP");
            URI zipUri = URI.create("jar:" + archive.toUri());
            try (FileSystem zipFs =
                    FileSystems.newFileSystem(zipUri, Map.of("create", "true"))) {
                Path zipped = zipFs.getPath("/payload.txt");
                Files.copy(input, zipped);
                Files.copy(zipped, restored);

                System.out.println("inputContent=" + Files.readString(input));
                System.out.println("zipContent=" + Files.readString(zipped));
                System.out.println("restoredContent=" + Files.readString(restored));
                System.out.println("differentFileSystems=" +
                        (input.getFileSystem() != zipped.getFileSystem()));
                try {
                    input.getParent().resolve(zipped);
                    System.out.println("resolveForeign=UNEXPECTED");
                } catch (ProviderMismatchException expected) {
                    System.out.println("resolveForeign=ProviderMismatchException");
                }
            }
        } finally {
            Files.deleteIfExists(restored);
            Files.deleteIfExists(input);
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 CrossProviderCopyDemo.java
java CrossProviderCopyDemo
```

Stdout from running:

```text
inputContent=HELLO ZIP
zipContent=HELLO ZIP
restoredContent=HELLO ZIP
differentFileSystems=true
resolveForeign=ProviderMismatchException
```

### 14.1. Explanation

Cross-provider `Files.copy` handles data read/written by the providers, so the test successfully transfers the string through the ZIP and back to the host. However, `input.getParent().resolve(zipped)` is a **name-joining** operation, not a copy, and the default provider rejected the ZIP `Path` with `ProviderMismatchException`.

This is the behavior of the tested pair of providers; it does not contradict `TwoZipFileSystemsDemo`, where two ZIPFS instances from the same provider may handle foreign relative paths differently. In portable code, identify the `Path`'s filesystem and call the appropriate API for the task.

## 15. ZIP `FileSystem` Lifecycle and Ownership

Use try-with-resources when the application **creates** a ZIPFS:

```java
try (FileSystem zipFs = FileSystems.newFileSystem(uri, Map.of())) {
    Path path = zipFs.getPath("/message.txt");
    String message = Files.readString(path);
}
```

This is a snippet with an existing ZIP archive inside a method handling `IOException`.

After closing:
- `zipFs.isOpen()` is `false`.
- The host ZIP file still exists unless deleted separately.
- The old `Path` remains a Java object, but it cannot be reliably used for I/O; it may throw `ClosedFileSystemException`.
- Reopening the archive creates a new instance; obtain a new `Path` from that instance.

**Anti-pattern:**

```java
Path brokenApi(URI uri) throws IOException {
    try (FileSystem fs = FileSystems.newFileSystem(uri, Map.of())) {
        return fs.getPath("/data.txt");
    }
}
```

This snippet illustrates **what not to do**. The method returns a `Path` belonging to a closed `FileSystem`. Fixes: return independent data read inside the block; or return an object managing `FileSystem` + `Path` + ownership; or use a callback that executes within the lifetime.

### 15.1. Do Not Close a Caller's Filesystem

If a method receives `Path input` supplied by a caller, by default it **does not own** `input.getFileSystem()`. Do not call `input.getFileSystem().close()` after reading; doing so could close a ZIPFS someone else is using or attempt to close the default FS.

## 16. Program 7 — Closed ZIP `Path` and Reopening

Save as `ZipFileSystemLifecycleDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.*;
import java.util.Map;

public class ZipFileSystemLifecycleDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("zip-lifecycle-");
        Path archive = dir.resolve("data.zip");
        URI uri = URI.create("jar:" + archive.toUri());
        Path oldPath;
        try {
            try (FileSystem zipFs =
                    FileSystems.newFileSystem(uri, Map.of("create", "true"))) {
                oldPath = zipFs.getPath("/message.txt");
                Files.writeString(oldPath, "PERSISTED");
                System.out.println("duringOpen=" + zipFs.isOpen());
                System.out.println("duringRead=" + Files.readString(oldPath));
            }
            System.out.println("afterCloseOpen=" + oldPath.getFileSystem().isOpen());
            try {
                Files.readString(oldPath);
                System.out.println("oldPathRead=UNEXPECTED");
            } catch (ClosedFileSystemException expected) {
                System.out.println("oldPathRead=ClosedFileSystemException");
            }
            try (FileSystem reopened = FileSystems.newFileSystem(uri, Map.of())) {
                System.out.println("reopenedRead=" +
                        Files.readString(reopened.getPath("/message.txt")));
            }
            System.out.println("archiveExists=" + Files.exists(archive));
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ZipFileSystemLifecycleDemo.java
java ZipFileSystemLifecycleDemo
```

Verified stdout:

```text
duringOpen=true
duringRead=PERSISTED
afterCloseOpen=false
oldPathRead=ClosedFileSystemException
reopenedRead=PERSISTED
archiveExists=true
```

### 16.1. Why Can the Old `Path` No Longer Be Read?

The `Path` holds a reference to the **old ZIPFS instance**. Reopening the ZIP file does not "revive" the closed `FileSystem`; the new instance has new `Path`s. Consequently, `oldPathRead` receives `ClosedFileSystemException`. `reopenedRead=PERSISTED` proves the host ZIP file still contains the content after a successful close.

### 16.2. When Closing Fails

`FileSystem.close()` can throw `IOException`. In try-with-resources, if the body already threw an error and `close` also fails, the `close` exception may be recorded as suppressed. Production code should handle I/O errors and archive state appropriately, and not treat `close` as an ACID transaction.

## 17. `getFileSystem(URI)` vs `newFileSystem(URI,Map)`

- `getFileSystem(uri)`: looks up an instance; does not create a new one.
- `newFileSystem(uri,env)`: asks the provider to open/create an instance.

With the JDK ZIP provider:
- Not yet mounted → lookup may throw `FileSystemNotFoundException`.
- Currently mounted → lookup returns the corresponding instance.
- Attempting to mount the same URI again → may throw `FileSystemAlreadyExistsException`.
- Already closed → lookup typically throws `NotFound`, though the Javadoc leaves some open/close details provider-dependent.

## 18. Program 8 — Lookup and Duplicate Mount

Save as `ZipUriLookupDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.file.*;
import java.util.Map;

public class ZipUriLookupDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("zip-uri-");
        Path archive = dir.resolve("data.zip");
        URI uri = URI.create("jar:" + archive.toUri());
        try {
            try {
                FileSystems.getFileSystem(uri);
                System.out.println("beforeMount=UNEXPECTED");
            } catch (FileSystemNotFoundException expected) {
                System.out.println("beforeMount=FileSystemNotFoundException");
            }
            try (FileSystem zip = FileSystems.newFileSystem(
                    uri, Map.of("create", "true"))) {
                System.out.println("lookupSame=" + (FileSystems.getFileSystem(uri) == zip));
                try {
                    FileSystems.newFileSystem(uri, Map.of());
                    System.out.println("duplicateMount=UNEXPECTED");
                } catch (FileSystemAlreadyExistsException expected) {
                    System.out.println("duplicateMount=FileSystemAlreadyExistsException");
                }
            }
            try {
                FileSystems.getFileSystem(uri);
                System.out.println("afterClose=UNEXPECTED");
            } catch (FileSystemNotFoundException expected) {
                System.out.println("afterClose=FileSystemNotFoundException");
            }
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 ZipUriLookupDemo.java
java ZipUriLookupDemo
```

Stdout verified with JDK 17 ZIPFS:

```text
beforeMount=FileSystemNotFoundException
lookupSame=true
duplicateMount=FileSystemAlreadyExistsException
afterClose=FileSystemNotFoundException
```

**Do not equate** `FileSystemNotFoundException` with `archive.zip` not existing on the host: it describes a mounted-instance lookup, not necessarily a missing file. In fact, the archive can exist on disk yet not be mounted.

## 19. Converting a URI to a `Path` and Version Semantics

Factories:
- `Path.of(String...)`: default FS, Java 11+.
- `Paths.get(String...)`: default FS, Java 7+.
- `Path.of(URI)`: finds provider by scheme, Java 11+.
- `Paths.get(URI)`: usage available since Java 7.
- `FileSystem.getPath(String...)`: creates a `Path` **within the selected FS instance**.

`Path.of(URI)` does not guarantee auto-mounting a ZIPFS if no corresponding instance exists; it may throw `FileSystemNotFoundException`. For application-managed ZIPFS, it is clearer to do: `newFileSystem` → `fs.getPath` → I/O → `close`.

### 19.1. Limitations of `Path.toFile()`

`Path.toFile()` is mainly interoperable with the host default provider. `zipEntry.toFile()` on the tested JDK 17 ZIP provider **throws `UnsupportedOperationException`**. Thus, a library that accepts `Path` but converts it to `java.io.File` limits its own ability to support ZIP/virtual providers. Use `Files` streams/channels directly when appropriate.

### 19.2. ZIP `FileStore` and Attribute Views

`fs.supportedFileAttributeViews()` reports the views supported by the provider. ZIPFS has the `zip` view, and can have a POSIX view when the `enablePosixFileAttributes` property is enabled. Do not treat permission metadata inside a ZIP as OS-enforced ACLs; the ZIP provider does not guarantee permission enforcement like a host filesystem.

## 20. ZIP Provider Options and Limitations

According to JDK 17's `jdk.zipfs` module:

| Option | Meaning |
| --- | --- |
| `create` | Creates the archive if absent, when `true` |
| `encoding` | Charset for entry names, defaults to UTF-8 |
| `enablePosixFileAttributes` | Enables the POSIX attribute view if needed |
| `compressionMethod` | `DEFLATED` (default) or `STORED` |
| `releaseVersion` | Handles versioned entries when reading a multi-release JAR |
| `defaultOwner`, `defaultGroup`, `defaultPermissions` | Default metadata values when supported by the view |

These are **provider-specific properties**; do not pass ZIP options to the default or a custom FS expecting them to always be accepted.

The provider also has limitations with existing ZIPs containing entry names with `.` or `..` components. It does not promise to open every malformed archive or edit every kind of metadata.

## 21. Security When Handling User-Submitted ZIPs

### 21.1. Preventing Zip Slip

When copying entries from a ZIP to the host, you must validate the **output path**. A malicious entry name could contain `..` or an absolute path to write outside the target directory.

```java
Path base = outputDirectory.toAbsolutePath().normalize();
Path target = base.resolve(relativeEntryName).normalize();
if (!target.startsWith(base)) {
    throw new SecurityException("Archive entry escapes output");
}
```

This is a **snippet**, not a complete extractor. Lexical containment checks alone do not handle symlink ancestors, TOCTOU, permissions, special names, and races during extraction. Use directory permissions, authorization, and handle-relative mechanisms when high security is required.

### 21.2. ZIP Bombs and Resource Limits

A small compressed ZIP can contain a large number of entries or a huge total uncompressed size. For untrusted input:
- Limit the number of entries, individual file size, total bytes, path depth, and processing time.
- Do not blindly read entire large entries into RAM.
- Have policies for overwrites, permissions, file types, and partial failures.
- Do not extract to a user-supplied host path without validation.
- Clean up the application's own temporary data and close the ZIPFS under proper ownership.
- If an archive is corrupt or extraction fails midway, do not report extraction as complete.

### 21.3. ZIPFS Is Not a Transactional Database

Closing a ZIPFS may finalize archive updates, but it does not provide multi-file ACID transactions, rollback, atomic publishing, or absolute protection against power loss. If the application requires high integrity, it must use a staging, backup, verification, and publishing model suited to the file store.

## 22. Important Exceptions

| Exception | Indication | Appropriate Handling |
| --- | --- | --- |
| `ProviderNotFoundException` | No provider for the scheme | Check modules/runtime |
| `FileSystemNotFoundException` | URI lookup found no instance | Open FS if ownership permits |
| `FileSystemAlreadyExistsException` | Duplicate mount on URI | Reuse existing instance or manage lifetime |
| `ClosedFileSystemException` | Using a `Path` of a closed FS | Create `Path` from an open FS |
| `ProviderMismatchException` | API rejects incompatible provider `Path` | Create `Path` in the right namespace |
| `NoSuchFileException` | Host file or ZIP entry missing | Distinguish host vs ZIP path |
| `FileAlreadyExistsException` | Target already exists | Apply overwrite policy |
| `AccessDeniedException` | Insufficient read/write permissions | Do not confuse with unsupported |
| `UnsupportedOperationException` | Operation/provider not supported | Explicit capability check/fallback |
| `InvalidPathException` | `Path` string invalid for provider syntax | Validate input |
| `IOException` | I/O, archive, or close error | Report error, perform controlled cleanup |

**Do not use** a catch-all and treat every error as "file does not exist." Missing provider, closed FS, missing entry, and lack of permissions are distinct states with distinct remedies.

## 23. Common Conceptual Mistakes

| Mistake | How to Fix It |
| --- | --- |
| Treating `Path` as just a `String` | A `Path` has a `FileSystem` owner |
| Treating `FileSystem` as a provider | A provider can create multiple instances |
| Treating `FileSystem` as a host volume | ZIPFS is a virtual namespace |
| Using `Path.of` to create a ZIP entry | Use `zipFs.getPath` or `zipBase.resolve(String)` |
| Treating two `/same.txt` paths as the same file | Check instance/provider and identity |
| Assuming `resolve` always keeps the base's FS | An absolute foreign `Path` may be returned as-is |
| Assuming every cross-provider operation fails | `Files.copy` can copy data |
| Assuming every cross-provider `resolve` succeeds | Default provider may throw mismatch |
| Using `getFileSystem(uri)` to open a ZIP for the first time | Use `newFileSystem` when opening |
| Treating an existing ZIP file as mounted | Those are two distinct states |
| Using a `Path` after ZIPFS closes | Reopen the FS and get a new `Path` |
| Closing the default FS | Never close the default FS |
| Returning a closed ZIPFS `Path` to callers | Manage owner/lifetime |
| Converting a ZIP `Path` to `java.io.File` | Use `Files` APIs |
| Treating `normalize` as sufficient against path traversal | Need security policy and TOCTOU protection |
| Assuming ZIPFS supports all permissions | Check provider-specific views/options |
| Assuming ZIPFS exists in every custom Java runtime | Check `jdk.zipfs` |
| Treating closing ZIPFS as an ACID transaction | Use separate staging/verification |

## 24. Implementation Checklist

1. Which `FileSystem` does each `Path` belong to?
2. Did you accidentally use `Path.of(String)` instead of `zipFs.getPath`?
3. Have you distinguished the provider scheme from the `FileSystem` instance?
4. Have you checked capabilities and the provider module on the target runtime?
5. Is the ZIP URI built from `archive.toUri()` to avoid escaping bugs?
6. Do you understand that `getFileSystem` only looks up and does not auto-mount?
7. Is ZIPFS closed with try-with-resources in the proper scope?
8. Are you returning or retaining a `Path` from a closed FS?
9. Do you avoid closing a caller's FS?
10. When joining `Path`s, are absolute/foreign arguments accounted for?
11. Have you defined cross-provider copy policy, overwrite, metadata, and partial failure handling?
12. Do you avoid using `toString()` as a global file key?
13. Do you avoid converting a ZIP `Path` to `java.io.File`?
14. Do you inspect attribute views instead of assuming OS semantics?
15. Do you clearly separate the host archive `Path` from the ZIP entry `Path`?
16. For untrusted ZIPs, are entry/byte quotas and containment enforced?
17. Are provider unavailable, already mounted, closed FS, and `IOException` handled distinctly?
18. Do examples/tests create and delete only temp files owned by the program itself?
19. Have you tested on both a JDK with `jdk.zipfs` and the target custom runtime?
20. Does documentation distinguish core Java 7 APIs from Java 9/11/13 helpers?

## 25. Review Questions

**1.** What does `Path.getFileSystem()` return? — The **`FileSystem` instance** that the `Path` belongs to.

**2.** What does `FileSystem.provider()` return? — The **`FileSystemProvider`** managing the instance.

**3.** What scheme does the ZIP provider use? — **`jar`**, when the `jdk.zipfs` module is present.

**4.** What scheme does the default provider use? — **`file`**.

**5.** Can two different ZIP archives share the same provider? — **Yes**, but with separate `FileSystem` instances.

**6.** Are two `Path`s from different FSs with the same `toString()` the same object? — **Cannot be concluded**.

**7.** Does `Path.of("abc")` create a ZIP `Path`? — **No**, the `String` factory uses the default FS.

**8.** What should you use to get a `Path` inside a ZIP? — **`zipFs.getPath(...)`**.

**9.** Does `getFileSystem(uri)` create a new filesystem? — **No**.

**10.** Can `Files.copy` copy from host into a ZIP? — **Yes, when the providers support it**, as tested.

**11.** Is `resolve(Path absoluteFromOtherFs)` guaranteed to return a `Path` from the base FS? — **No**, the absolute argument may be returned directly.

**12.** Can a ZIP `Path` be used to keep reading after ZIPFS closes? — **No**, it may throw `ClosedFileSystemException`.

**13.** Does closing a ZIPFS delete the host archive? — **No**.

**14.** Should you close the default `FileSystem`? — **No**.

**15.** Does `toFile()` always work on a ZIP `Path`? — **No**, JDK 17 ZIPFS does not support it.

**16.** Is ZIPFS POSIX metadata identical to host permissions? — **Not by default**; check the provider/view.

**17.** Was `newFileSystem(Path)` introduced in Java 7? — **No**, that convenience overload is from Java 13; the core URI factory is from Java 7.

**18.** Which Java version introduced `Path.of` and `Files.writeString`? — **Java 11**.

**19.** Why is protection needed when extracting a ZIP? — **Zip Slip, quotas, overwrites, resource exhaustion, and permissions**.

**20.** May a method that only receives a `Path` close `path.getFileSystem()` on its own? — **No**, unless an ownership transfer contract is explicit.

## 26. Practice Exercises

### A. Trace the Three Layers

Run `ProviderLayersDemo` and check whether a path created with `FileSystems.getDefault().getPath("a","b")` shares the same FS as `Path.of("a","b")`.

### B. Add Entries to a ZIP

Modify `ZipProviderDemo` to create two files `/docs/a.txt` and `/docs/b.txt`, then read their contents while the ZIPFS is open.

### C. Same-Named Paths in Two Namespaces

Run `TwoZipFileSystemsDemo`, change the contents of files A and B, and verify same provider, different FS, same-looking paths, different content.

### D. Cross-Provider Copy

Run `CrossProviderCopyDemo`, distinguish `Files.copy` I/O from `Path.resolve`; try targeting a ZIP entry inside a directory that has not been created yet and handle the `IOException`.

### E. ZIPFS Lifecycle

Run `ZipFileSystemLifecycleDemo`, verify that `oldPath` fails after close and that a new `Path` from the reopened FS reads successfully.

### F. Mount/Lookup

Run `ZipUriLookupDemo` and explain the behavior before mount, while mounted, and after close under the JDK 17 provider.

### G. Provider Capabilities

Print `FileSystemProvider.installedProviders()` and `fs.supportedFileAttributeViews()`, comparing default FS and ZIPFS in a real environment.

### H. Securing ZIP Input

Design a ZIPFS extractor that limits entry/byte counts, validates relative output paths, and prevents overwriting outside the allowed root; do not run learning examples on real data directories.

### I. Path-to-File Interoperability

Try `zipFs.getPath("/docs/a.txt").toFile()` inside a `try/catch`, and compare it with `Files.readString(zipEntry)`.

### J. Ownership

Design a method that accepts `Path input` and reads its content **without** calling `input.getFileSystem().close()`. Explain why the method does not own the passed-in resource.

## 27. Official Documentation

- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `getFileSystem`, `resolve`, `normalize`, `toRealPath`, and URI.
- [Java SE 17 — FileSystem](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): `getPath`, provider, lifecycle, capabilities.
- [Java SE 17 — FileSystems](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): factories, URI lookup, and exceptions.
- [Java SE 17 — FileSystemProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html): SPI, schemes, and installed providers.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): operations on `Path` and cross-provider copy.
- [JDK 17 — jdk.zipfs](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.zipfs/module-summary.html): ZIP provider, `jar` URI scheme, and provider-specific options.
- [Java SE 17 — FileStore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html): storage data and capabilities.
- [Java SE 17 — ProviderMismatchException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/ProviderMismatchException.html): `Path` incompatible with provider.
- [Java SE 17 — ClosedFileSystemException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/ClosedFileSystemException.html): `FileSystem` already closed.
- [Dev.java — File System](https://dev.java/learn/api/io/java-io/file-system/): up-to-date NIO.2 documentation.

**Key Takeaway:** A `Path` always belongs to a `FileSystem`, a `FileSystem` is implemented by a `FileSystemProvider`, and `Files` performs operations on resources via `Path`. ZIPFS uses `jar` and can have multiple independent instances, while the default filesystem uses `file`. Using the right `Path` factory, managing the ZIPFS lifecycle, understanding cross-provider limits, and explicitly handling exceptions and capabilities will keep modern Java code both portable and testable.
