# Java 7 — FileSystem and ZIP: Default Provider and Additional File Systems

## Goals and Scope

Java NIO.2 does not restrict `Path` and `Files` to the operating system's disk drives. Starting in **Java 7**, the `java.nio.file` architecture allows multiple **file-system providers** to coexist: a default provider serving the machine's file system, and additional providers that can map a ZIP/JAR, runtime image, memory, or specialized data store into distinct `FileSystem`s.

This lesson focuses specifically on **"Default Provider and Additional File Systems"**, under the **"FileSystem and ZIP"** group:

1. Clearly distinguish `FileSystemProvider`, `FileSystem`, `Path`, `Files`, and `FileStore`.
2. Identify the **default file system** using `FileSystems.getDefault()`, its provider, the `file` scheme, and its corresponding paths.
3. List the providers actually installed using `FileSystemProvider.installedProviders()`; do not assume every JDK/provider has the same set of schemes.
4. Understand that a provider is identified by a **URI scheme** and discovered through the service-provider mechanism.
5. Distinguish `FileSystems.newFileSystem(...)` (creating/opening a new instance) from `FileSystems.getFileSystem(URI)` (obtaining a reference to an existing instance).
6. Create and open a **ZIP file system** with the `jdk.zipfs` provider, the `jar` scheme, and the environment `Map.of("create","true")`, then read/write entries using regular `Files` APIs.
7. Use proper **ZIP-internal Paths** from `zipFs.getPath(...)` instead of taking paths from the default filesystem and joining them mistakenly.
8. Understand **provider mismatch**, when `Files.copy` works across providers, and why `Path.toFile()` is not portable.
9. Manage lifecycle: a ZIP `FileSystem` must be closed, whereas **the default file system must not be closed**.
10. Interpret `ProviderNotFoundException`, `FileSystemAlreadyExistsException`, `FileSystemNotFoundException`, `ClosedFileSystemException`, `ProviderMismatchException`, and `IOException` accurately by root cause.
11. Inspect attributes, supported file-attribute views, and limitations of ZIP filesystems.
12. Design applications safely for ZIPs from untrusted sources, avoiding mixing paths across providers, ZIP bomb/path traversal exploits, and leaked resources.
13. Distinguish **APIs introduced in Java 7** from overloads and utilities added in Java 9, 11, and 13 that the Java 17 examples use.

**Module Special Note:** Use only knowledge that remains applicable today; do not rely on outdated/legacy recommendations. Complete examples compile with `javac --release 17` and run on modern JDKs. Version milestones are explicitly noted so learners do not confuse Java 7 NIO.2 APIs with overloads introduced later.

## 1. The NIO.2 Model: Five Distinct Concepts

### 1.1. `FileSystemProvider`: The Implementation Provider

`java.nio.file.spi.FileSystemProvider` is the abstract class that concrete providers extend to implement filesystem operations. It defines how to read, write, create, delete, retrieve attributes, and construct one or more file systems.

A provider is identified by a **URI scheme**, via `provider.getScheme()`. For example:

- The default provider uses the **`file`** scheme.
- The ZIP file-system provider in the `jdk.zipfs` module uses the **`jar`** scheme.
- A Java runtime may provide the **`jrt`** scheme to access the runtime image.
- Third-party library providers may define custom schemes such as `memory` or `s3`; those are merely examples of extensibility, **not providers guaranteed by standard Java**.

**A single provider does not necessarily correspond to exactly one `FileSystem` object.** It can create multiple `FileSystem` instances—for instance, each ZIP archive gets its own separately opened instance.

### 1.2. `FileSystem`: An Instance of a File System

`java.nio.file.FileSystem` represents a file system with its own rules for paths, roots, separators, stores, attribute views, and lifecycle.

Typical API:

```java
FileSystem fs = FileSystems.getDefault();
FileSystemProvider provider = fs.provider();
String separator = fs.getSeparator();
boolean open = fs.isOpen();
boolean readOnly = fs.isReadOnly();
Set<String> views = fs.supportedFileAttributeViews();
```

This is an **illustrative snippet**, requiring imports for `FileSystems`, `FileSystem`, `FileSystemProvider`, and `Set`. Values may vary by provider, especially `separator` and supported views.

**Do not equate `FileSystem` with a physical disk drive**: a `FileSystem` can expose multiple roots/stores, or represent just a single ZIP file.

### 1.3. `Path`: A Path Tightly Bound to a `FileSystem`

A `Path` is a value describing a location **inside the `FileSystem` that created it**. Two paths with the same string `"/docs/a.txt"` do not necessarily point to the same resource if they belong to two different providers.

```java
Path local = Path.of("archive.zip");          // Default filesystem.
Path inside = zipFs.getPath("/docs/a.txt");   // ZIP filesystem.
```

This is an **illustrative snippet**; `zipFs` must be an open ZIP `FileSystem`. `Path.of` appeared in Java 11, while `FileSystem.getPath` is an NIO.2 API from Java 7.

**Core principle:** `local.getFileSystem()` and `inside.getFileSystem()` differ; path strings cannot be arbitrarily interchanged.

### 1.4. `Files`: The Façade Operating on `Path`

Methods in `Files` typically **delegate** execution to the provider bound to the `Path`:

```java
Files.exists(path);
Files.readString(path);
Files.createDirectories(path);
Files.copy(source, target);
Files.readAttributes(path, BasicFileAttributes.class);
```

This is an illustrative snippet requiring valid `Path`s and imports. `Files.readString` was added in Java 11; the other APIs were introduced in Java 7.

The same `Files.readString` method can read a file on disk **or** an entry inside a ZIP: the difference lies in `path`'s provider. That makes NIO.2 useful for code independent of a specific file system.

### 1.5. `FileStore`: The Underlying Storage Pool

`FileStore` describes a storage area, and can report capacity metrics and supported attribute views. One `FileSystem` can provide **multiple `FileStore`s**. Do not treat `FileStore` as a synonym for `FileSystem` or `FileSystemProvider`.

For example:

```java
FileStore store = Files.getFileStore(path);
boolean supportsBasic =
        store.supportsFileAttributeView("basic");
```

This is an illustrative snippet. Some capabilities are optional; on ZIP or special filesystems, capacity/attribute details may differ from an OS filesystem.

## 2. Relationship Between Provider, `FileSystem`, `Path`, and `Files`

Conceptual diagram:

```text
Java application
      |
      | Path p1          Path p2
      |    |                |
      v    v                v
  java.nio.file.Files  (dispatcher/delegation)
      |                |
      v                v
Default provider     ZIP provider
scheme = "file"      scheme = "jar"
      |                |
      v                v
FileSystem A         FileSystem B (archive.zip)
      |                |
      v                v
Path C:\...          Path /docs/hello.txt
      |                |
      v                v
OS files/directories ZIP/JAR entries
```

Key points to remember:

- `FileSystemProvider`: **who executes**.
- `FileSystem`: **scope and rules**.
- `Path`: **a location within that scope**.
- `Files`: **how code requests operations**.
- `FileStore`: **metadata about the underlying storage**.

This is an object-oriented and service-provider architecture relationship, not a promise that every provider supports every operation identically.

## 3. Default FileSystem: `FileSystems.getDefault()`

`FileSystems.getDefault()` returns the JVM's default instance, normally enabling interaction with the OS filesystem according to the application's environment.

```java
FileSystem fs = FileSystems.getDefault();
String scheme = fs.provider().getScheme();  // "file".
```

The default provider is identified by the **`file`** scheme. By default it is usually the system provider, though Java has a specialized configuration mechanism via the system property `java.nio.file.spi.DefaultFileSystemProvider` for a wrapper provider. In ordinary code, **do not arbitrarily replace the default provider in production** just to process ZIPs; create an additional `FileSystem` for the ZIP instead.

### 3.1. Ways to Create a `Path` on the Default Filesystem

```java
Path a = Path.of("data", "report.txt");
Path b = FileSystems.getDefault().getPath("data", "report.txt");
Path c = Paths.get("data", "report.txt");
```

This is an **illustrative snippet**. `Path.of` is from Java 11; `Paths.get` and `getDefault().getPath` are from Java 7. They target the default filesystem in this case.

**Do not use `Path.of("docs", "hello.txt")` to obtain a ZIP entry.** That creates a path in the default `FileSystem`. For a ZIP, you must use `zipFs.getPath("/docs/hello.txt")` or an appropriate URI for the open ZIP provider.

### 3.2. How Many Default `FileSystem`s Does a JVM Have?

By the `FileSystems.getDefault` contract, the first call initializes the default filesystem and subsequent calls return that same instance. A JVM has one **default** at this API level, yet it can have **multiple additional `FileSystem`s** simultaneously.

For example, you can open:

```text
Default FileSystem     → scheme file
ZIP FileSystem #1      → archive-a.zip
ZIP FileSystem #2      → archive-b.zip
ZIP FileSystem #3      → report.jar
Additional provider    → another scheme (if installed)
```

You do not need to replace the default filesystem to open ZIP #1 or #2.

### 3.3. The Default `FileSystem` Must Not Be Closed

`FileSystem` implements `Closeable`, but the Java documentation specifies that **the `FileSystem` created by the default provider cannot be closed**. Do not write:

```java
try (FileSystem defaultFs = FileSystems.getDefault()) {
    // Do not manage the default filesystem this way.
}
```

The snippet above **is an anti-pattern**. Conversely, additional filesystems such as ZIP **must be closed** when finished using try-with-resources.

## 4. Program A — Verifying the Default Provider

Save **`DefaultProviderDemo.java`**:

```java
import java.net.URI;
import java.nio.file.*;
import java.nio.file.spi.FileSystemProvider;

public final class DefaultProviderDemo {
    public static void main(String[] args) throws Exception {
        FileSystem fs = FileSystems.getDefault();
        Path p = Path.of("sample.txt");

        System.out.println("scheme=" + fs.provider().getScheme());
        System.out.println("pathOnDefault=" +
                (p.getFileSystem() == fs));
        System.out.println("fileUriReturnsDefault=" +
                (FileSystems.getFileSystem(URI.create("file:///")) == fs));
        System.out.println("defaultOpen=" + fs.isOpen());
        System.out.println("defaultReadOnly=" + fs.isReadOnly());
        System.out.println("defaultProviderFirst=" +
                (FileSystemProvider.installedProviders().get(0) ==
                        fs.provider()));
        System.out.println("defaultRootCountAtLeastOne=" +
                fs.getRootDirectories().iterator().hasNext());
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DefaultProviderDemo.java
java DefaultProviderDemo
```

**Stdout measured on tested Windows/JDK:**

```text
scheme=file
pathOnDefault=true
fileUriReturnsDefault=true
defaultOpen=true
defaultReadOnly=false
defaultProviderFirst=true
defaultRootCountAtLeastOne=true
```

### 4.1. Analysis

- `scheme=file`: the default provider uses the standard `file` scheme.
- `pathOnDefault=true`: `Path.of(...)` returns a path belonging to the default `FileSystem`.
- `fileUriReturnsDefault=true`: for the `file:///` URI accepted by the default provider, `getFileSystem` retrieves the same instance in the test.
- `defaultOpen=true`: the default filesystem is active.
- `defaultReadOnly=false` only reflects the tested filesystem; **do not promise that every filesystem is always writable**.
- `defaultProviderFirst=true`: the `installedProviders()` contract states the default provider comes first in the list.
- `defaultRootCountAtLeastOne=true` is an observation on the test machine, **not a portable root count**.

Do not print internal provider class names because Java implementations/OSes can differ. **Rely on the public API `getScheme()`**, not hardcoded internal `sun.nio.fs.*` class names.

### 4.2. Do Not Use a Provider's `toString()` as a Contract

A provider on Windows can have a different class name than on Linux, and JDK internal classes are not APIs for an application to depend upon. Check `getScheme()` along with capability methods when needed.

## 5. Provider Discovery: `FileSystemProvider.installedProviders()`

Java NIO.2 uses the service-provider mechanism to locate file system implementations.

```java
List<FileSystemProvider> providers =
        FileSystemProvider.installedProviders();

for (FileSystemProvider p : providers) {
    System.out.println(p.getScheme());
}
```

This is an **illustrative snippet**, requiring imports for `List` and `FileSystemProvider`. The returned list is **unmodifiable** and contains **at least the default provider**.

### 5.1. Availability of Common Schemes

| Scheme | Meaning | Guaranteed in Every Java Runtime? |
| --- | --- | --- |
| `file` | Default filesystem | Default provider guaranteed by contract |
| `jar` | ZIP/JAR filesystem via ZIP provider | Only when an appropriate provider is present, e.g. `jdk.zipfs` module |
| `jrt` | Java runtime image (Java 9+) | Depends on runtime/build/modules |
| Third-party schemes | Custom filesystems | Only if the app/runtime installs and loads that provider |

**Do not infer that `jar` is always available just because you call Java NIO.2.** A minimal runtime image or module configuration may exclude `jdk.zipfs`. In modular/`jlink` apps, verify that the module/provider is packaged properly.

### 5.2. `ServiceLoader` and Provider Registration

The `FileSystems` documentation explains that additional providers are discovered through the service-provider mechanism. On the classpath, a provider can be registered via the file:

```text
META-INF/services/java.nio.file.spi.FileSystemProvider
```

with contents listing the fully qualified name of the class extending `FileSystemProvider`.

With Java modules, registering a provider via a `provides ... with ...` declaration in the module descriptor is part of the service loading system.

This is an **architectural description**, not a requirement for learners to build custom providers or depend on internal JDK classes. If a library promises a memory filesystem or cloud filesystem, read **that library's own documentation** for its scheme, dependencies, registration, security, and environment options.

### 5.3. When Are Providers Discovered?

Calling `FileSystemProvider.installedProviders()` loads installed providers if not already loaded. Factory methods in `FileSystems` can also trigger provider discovery per the contract.

Do not:

- Re-scan providers on every request to solve something that can be cached/configured once.
- Rely on the ordering of additional providers beyond the rule that the default provider is first.
- Expect two providers declaring the same scheme to both be retained; Java handles duplicate schemes during provider loading.
- Depend on a provider present on a dev machine but missing from the deployment runtime.

## 6. Program B — Listing Installed Providers

Save **`ProviderCatalogDemo.java`**:

```java
import java.nio.file.*;
import java.nio.file.spi.FileSystemProvider;
import java.util.*;

public final class ProviderCatalogDemo {
    public static void main(String[] args) {
        List<FileSystemProvider> providers =
                FileSystemProvider.installedProviders();

        List<String> schemes = new ArrayList<>();
        for (FileSystemProvider provider : providers) {
            schemes.add(provider.getScheme());
        }
        Collections.sort(schemes);

        System.out.println("schemes=" + String.join(",", schemes));
        System.out.println("hasFile=" + schemes.contains("file"));
        System.out.println("hasJar=" + schemes.contains("jar"));
        System.out.println("providerCount=" + providers.size());
        System.out.println("uniqueSchemes=" +
                (new HashSet<>(schemes).size() == schemes.size()));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ProviderCatalogDemo.java
java ProviderCatalogDemo
```

**Stdout verified on Windows JDK 24 running code compiled with `--release 17`:**

```text
schemes=file,jar,jrt
hasFile=true
hasJar=true
providerCount=3
uniqueSchemes=true
```

### 6.1. Which Outputs Are Invariant and Which Depend on the Runtime?

- `hasFile=true`: the default provider always has the `file` scheme.
- `uniqueSchemes=true`: the discovery mechanism deduplicates discovered providers with the same scheme.
- `schemes=file,jar,jrt`, `hasJar=true`, `providerCount=3`: **QA environment observations**, not a default list promised for all JDKs/custom runtimes.
- `Collections.sort` only stabilizes display order alphabetically; it does not change the original list order or provider priority.

If running on a runtime without the ZIP provider packaged, `jar` may be absent. In that case, supply the right module/dependency rather than modifying code to invent a fake scheme.

### 6.2. Java 7 vs Utilities Used in the Example

`FileSystemProvider.installedProviders()`, `ArrayList`, and `Collections.sort` have been available since Java 7 or earlier. `String.join` was added in Java 8; this article targets Java 17 so it is valid. If writing a genuinely Java 7-compatible program, replace `String.join` with an appropriate builder/formatter.

## 7. URI Schemes: `file:`, `jar:`, and Paths Inside an Archive

A URI with a scheme designates a provider for a filesystem:

```text
file:///C:/data/report.txt
jar:file:///C:/data/archive.zip
jar:file:///C:/data/archive.zip!/docs/hello.txt
```

These strings are **purely illustrative of Windows structure**. In portable code, do not concatenate `"file:/..."` from a path containing spaces or special characters. Obtain the outer filesystem URI from `zipPath.toUri()`:

```java
Path zipPath = Path.of("archive.zip").toAbsolutePath();
URI zipUri = URI.create("jar:" + zipPath.toUri());
```

This is an illustrative snippet requiring `URI` and `Path` imports. `Path.toUri()` handles path URI encoding far better than manually assembling drive letters, slashes, and spaces.

### 7.1. Two Identification Levels: Archive Container and Entry Inside

For a ZIP:

- `zipPath` on the default filesystem points to the **`archive.zip` file**.
- `zipUri` with `jar:` identifies the ZIP filesystem to open.
- `zipFs.getPath("/docs/hello.txt")` points to an **entry** inside the ZIP.
- `entry.toUri()` can produce a URI using the `jar` scheme and the `!/` separator; the exact format follows the provider.
- `Path.of(entryUri)` may require the ZIP filesystem to already be open; there is no guarantee the provider always auto-creates an instance.

**A ZIP container is not equivalent to a directory of the default filesystem.** It is a regular file to the `file` provider yet can be a file tree to the `jar` provider.

### 7.2. `Path.toString` Does Not Carry Enough Provider Identity

A ZIP path might print as `/docs/hello.txt`. If you pass that string into:

```java
Path incorrect = Path.of("/docs/hello.txt");
```

you have created a path belonging to the default filesystem, **with no knowledge of which archive it came from**. Do not serialize/convert `Path`s across providers via `toString()` and expect them to still point to the same resource.

## 8. Creating an Additional `FileSystem`

Core factory methods:

| API | What It Does | Key Notes |
| --- | --- | --- |
| `FileSystems.getDefault()` | Get the default FS | Does not create a ZIP FS |
| `FileSystems.getFileSystem(URI)` | Get an **existing** FS by URI | May throw `FileSystemNotFoundException` |
| `FileSystems.newFileSystem(URI, Map)` | Create/open an FS instance by URI scheme/provider | Since Java 7, provider-specific env |
| `FileSystems.newFileSystem(URI, Map, ClassLoader)` | Create FS with provider lookup via class loader | Since Java 7; use when truly needed |
| `FileSystems.newFileSystem(Path, ClassLoader)` | Open file-as-filesystem via path/provider | Since Java 7 |
| `FileSystems.newFileSystem(Path, Map)` | Open file-as-filesystem via `Path` + env | **Since Java 13** |
| `FileSystems.newFileSystem(Path)` | Open file-as-filesystem with empty env | **Since Java 13** |
| `FileSystems.newFileSystem(Path, Map, ClassLoader)` | Open via `Path` + env + class loader | **Since Java 13** |

**Do not confuse overloads:** Snippets using `FileSystems.newFileSystem(zipPath, Map.of())` are Java 13+ code in this lesson. When illustrating APIs available since Java 7, `FileSystems.newFileSystem(zipUri, env)` is the factory that existed, given an appropriate provider.

### 8.1. How Does `newFileSystem` Differ from `getFileSystem`?

`FileSystems.newFileSystem(uri, env)` asks the provider to **create an instance**. If a corresponding instance is already open and the provider disallows a second instance for the same URI, you may get `FileSystemAlreadyExistsException`.

`FileSystems.getFileSystem(uri)` only **retrieves an existing instance**; it does not create a new one. If no instance exists, you may get `FileSystemNotFoundException`. If the scheme has no provider, you get `ProviderNotFoundException` instead.

After a `FileSystem` is closed, whether `getFileSystem(uri)` returns a closed reference or throws an exception depends on the provider. In the tested ZIP provider, after closing, lookup throws `FileSystemNotFoundException`.

### 8.2. The Environment Map Depends on the Provider

`env` in `newFileSystem` has no single "Java-wide" schema. For example, with the ZIP provider:

```java
Map<String, String> env = Map.of("create", "true");
FileSystem zipFs = FileSystems.newFileSystem(zipUri, env);
```

`create=true` is an option of the **ZIP filesystem provider**; it does not mean `FileSystems.newFileSystem` with every provider accepts the `"create"` key.

Other environment properties are likewise defined by each provider. Read the provider's official documentation and do not stuff every config option into all file systems.

## 9. ZIP/JAR as a `FileSystem`: `jdk.zipfs` Remains Current

Modern Java provides the **`jdk.zipfs`** module implementing the ZIP/JAR filesystem provider. This module maps the contents of a ZIP/JAR to a **`FileSystem`** where you can use `Files` and `Path`.

- Module: `jdk.zipfs`.
- Provider scheme: `jar`.
- Open an existing archive or create a new archive via `FileSystems.newFileSystem`.
- Read file entries with `Files.readString`, `Files.newInputStream`, or `Files.readAllBytes`.
- Create directory entries with `Files.createDirectories`.
- Write entries with `Files.writeString`, `Files.write`, or streams/channels per provider capabilities.
- Traverse with `Files.walk`/`Files.walkFileTree` where appropriate.
- Close the instance via `FileSystem.close()`/try-with-resources.

**Version note:** The `FileSystemProvider` API and `FileSystems` architecture originated in Java 7. The module name `jdk.zipfs` belongs to the **Java 9+** module system. Do not claim the Java 9 module existed under that exact name/module system in Java 7; likewise, do not treat the ZIP filesystem provider as deprecated on Java 17+.

### 9.1. `jdk.zipfs` Is Not Guaranteed in Every Runtime Image

A full JDK typically bundles the ZIP provider, but a runtime built with `jlink`/module selection might exclude `jdk.zipfs`. In that case:

- The `jar` scheme may be absent from `installedProviders()`.
- `FileSystems.newFileSystem(jarUri, env)` may throw `ProviderNotFoundException`.
- You must package the runtime with the right module/provider, or use a product-supported strategy.

**Do not use internal `jdk.nio.zipfs.*` classes as application API.** Portable code should rely on `FileSystems`, `Files`, and public provider/zipfs documentation.

### 9.2. A ZIP Is Treated as a File Tree, Not an Ordinary OS Directory

When a ZIP is open:

```text
archive.zip  (regular file on default FS)
   |
   +-- /docs
   |    |
   |    +-- hello.txt
   |
   +-- /images
        |
        +-- logo.png
```

`zipFs.getPath("/")` is the archive's root, not `C:\` or `/` of the default OS filesystem. The string `"/"` may appear in both filesystems, but they belong to **different namespaces**.

## 10. Program C — Creating a ZIP, Writing an Entry, Closing, and Reopening

Save **`ZipCreateDemo.java`**:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Map;

public final class ZipCreateDemo {
    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("zip-create-");
        Path zip = dir.resolve("archive.zip");
        URI uri = URI.create("jar:" + zip.toUri());

        try {
            try (FileSystem archive =
                         FileSystems.newFileSystem(
                                 uri, Map.of("create", "true"))) {
                Path folder = archive.getPath("/docs");
                Files.createDirectory(folder);
                Path entry = folder.resolve("hello.txt");
                Files.writeString(
                        entry, "alpha", StandardCharsets.UTF_8);

                System.out.println("insideScheme=" +
                        archive.provider().getScheme());
                System.out.println("innerRoot=/" +
                        (entry.getRoot() != null));
                System.out.println("innerIsRegular=" +
                        Files.isRegularFile(entry));
                System.out.println("innerContent=" +
                        Files.readString(
                                entry, StandardCharsets.UTF_8));
                System.out.println("insidePathDefault=" +
                        (entry.getFileSystem() ==
                                FileSystems.getDefault()));
                System.out.println("insideSize=" + Files.size(entry));
            }

            System.out.println("zipExistsAfterClose=" +
                    Files.isRegularFile(zip));

            try (FileSystem archive =
                         FileSystems.newFileSystem(zip, Map.of())) {
                System.out.println("reopenContent=" +
                        Files.readString(
                                archive.getPath("/docs/hello.txt"),
                                StandardCharsets.UTF_8));
            }
        } finally {
            Files.deleteIfExists(zip);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile/run:

```bash
javac --release 17 -encoding UTF-8 ZipCreateDemo.java
java ZipCreateDemo
```

**Stdout verified on Windows JDK 24, compiled with `--release 17`:**

```text
insideScheme=jar
innerRoot=/true
innerIsRegular=true
innerContent=alpha
insidePathDefault=false
insideSize=5
zipExistsAfterClose=true
reopenContent=alpha
```

### 10.1. Why `insideScheme=jar`?

`archive.provider().getScheme()` indicates that the provider creating the ZIP `FileSystem` is the `jar` provider. It does not turn the ZIP file into a `file:` directory; the archive container remains a file on the default filesystem.

### 10.2. What Does `innerRoot=/true` Mean?

The example prints the literal string `"innerRoot=/"` concatenated with the boolean expression `entry.getRoot() != null`. Thus stdout is indeed **`innerRoot=/true`**, not the root's `toString()` value. The purpose is to confirm the ZIP entry was created from an absolute internal path; the root lies inside the archive.

### 10.3. Why `insidePathDefault=false`?

`entry` was created by `archive.getPath(...)` and belongs to the ZIP `FileSystem`. It differs from the default `FileSystem`, even though its internal path has the familiar `"/docs/hello.txt"` form.

### 10.4. Why Use `try-with-resources`?

A ZIP `FileSystem` is a resource that must be closed. Closing concludes interaction with the archive and lets the provider finalize necessary operations; only afterward does the program reopen it to verify the data was saved.

Do not assume a modified ZIP is already durable/transactionally committed on every provider before `close`. If an I/O error occurs on `close`, code must handle it. **Closing a ZIP `FileSystem` is not a rollback/commit transaction with default atomic guarantees.**

### 10.5. Why Does the Example Use Both the URI and Path Overloads?

- Creating a new ZIP file: `FileSystems.newFileSystem(uri, Map.of("create","true"))` — URI factory available since Java 7.
- Opening an existing archive: `FileSystems.newFileSystem(zip, Map.of())` — `Path, Map` overload available since **Java 13**.

This intentionally illustrates two valid ways to access archives in Java 17+, **without conflating when the two overloads appeared**.

### 10.6. Why Delete Only Temporary Files Created by the Test?

`Files.createTempDirectory` creates an isolated test location, and `archive.zip` is created inside it. `finally` deletes **only that archive container and folder**, without touching personal ZIPs or real documents.

## 11. URI and `Path` Factory: When Can `Path.of(URI)` Be Used?

Suppose a ZIP instance has already been opened with:

```java
URI zipUri = URI.create("jar:" + zipPath.toUri());
FileSystem zipFs = FileSystems.newFileSystem(zipUri, Map.of());
```

This is an illustrative snippet requiring a real ZIP; to get an entry:

```java
Path inner = zipFs.getPath("/docs/hello.txt");
```

An entry URI has a provider-specific format:

```text
jar:file:///somewhere/archive.zip!/docs/hello.txt
```

And can be converted back into a `Path` when the provider/instance is ready:

```java
Path inner = Path.of(
        URI.create(zipUri.toString() + "!/docs/hello.txt"));
```

This is an **illustrative snippet**: `zipUri` must match the ZIP provider's format; if the instance is not open yet, `Path.of(URI)` may reject it or attempt automatic creation depending on the provider. Do not treat `Path.of(jarUri)` as a general substitute for the `newFileSystem` lifecycle.

### 11.1. Understanding `FileSystems.getFileSystem` Properly

`FileSystems.getFileSystem(zipUri)` looks up an **existing instance**. It does not automatically create a ZIP file when missing.

When designing a library with multiple callers:

- Determine **who owns** the ZIP `FileSystem`.
- Decide whether a single layer creates/closes the instance or there is a shared ownership contract.
- Layers using `getFileSystem` must be aware the instance might be closed by its owner.
- Do not assume "get" always succeeds simply because the ZIP container file exists.
- If needing to open per call in a short scope, choose the creation factory and handle `AlreadyExists` explicitly.

### 11.2. Race Between Multiple Threads Calling `newFileSystem`

Two threads creating an instance for the same archive URI simultaneously can race. One thread succeeds while the other receives `FileSystemAlreadyExistsException`; how to handle it depends on your ownership design. Do not catch the exception and arbitrarily close an instance that another layer may be using.

## 12. Program D — Looking Up an Open ZIP, Duplicates, and Closing

Save **`ZipUriLifecycleDemo.java`**:

```java
import java.net.URI;
import java.nio.file.*;
import java.util.Map;

public final class ZipUriLifecycleDemo {
    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("zip-uri-");
        Path zip = dir.resolve("named.zip");
        URI uri = URI.create("jar:" + zip.toUri());

        try {
            FileSystem fs = FileSystems.newFileSystem(
                    uri, Map.of("create", "true"));
            try {
                Files.writeString(fs.getPath("/hello.txt"), "OK");

                System.out.println("getExistingMatches=" +
                        (FileSystems.getFileSystem(uri) == fs));

                System.out.println("getFromJarPath=" +
                        Files.readString(Path.of(
                                URI.create(
                                        uri.toString() + "!/hello.txt"))));

                try {
                    FileSystems.newFileSystem(uri, Map.of());
                    System.out.println("duplicateRejected=false");
                } catch (FileSystemAlreadyExistsException expected) {
                    System.out.println("duplicateRejected=true");
                }
            } finally {
                fs.close();
            }

            System.out.println("closed=" + !fs.isOpen());

            try {
                FileSystems.getFileSystem(uri);
                System.out.println("closedMissing=false");
            } catch (FileSystemNotFoundException expected) {
                System.out.println("closedMissing=true");
            }
        } finally {
            Files.deleteIfExists(zip);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile/run:

```bash
javac --release 17 -encoding UTF-8 ZipUriLifecycleDemo.java
java ZipUriLifecycleDemo
```

**Verified stdout:**

```text
getExistingMatches=true
getFromJarPath=OK
duplicateRejected=true
closed=true
closedMissing=true
```

### 12.1. Analysis

- `getExistingMatches=true`: `getFileSystem(uri)` returns the same open instance.
- `getFromJarPath=OK`: while the ZIP instance exists, `Path.of(jarUriWithEntry)` points to the right entry.
- `duplicateRejected=true`: the tested ZIP provider rejects creating a second instance for the same URI while one is open.
- `closed=true`: after `close()`, the instance is no longer open.
- `closedMissing=true`: the tested ZIP provider does not return a closed instance when looked up by URI.

**Do not overgeneralize:** The Java API states that `getFileSystem(uri)` behavior after `close` is **provider-dependent**. A custom provider may have a different contract. Always record what was verified in the test environment and cross-check the actual provider.

### 12.2. Why Not "Solve" Duplicates by Always Getting and Closing?

An instance may be shared by multiple components. If you see `FileSystemAlreadyExistsException`, fetch the existing instance, and close it unilaterally, another layer using it may hit `ClosedFileSystemException`. A clear ownership/lifetime contract is required.

## 13. Provider Mismatch: Not All `Path`s Can Be Combined

One of the biggest risks when using multiple `FileSystem`s is mixing `Path`s that **do not share the same provider**.

```java
Path osFile = Path.of("source.txt");       // Default FS.
Path zipEntry = zipFs.getPath("/copy.txt"); // ZIP FS.
```

Calling `Path` methods that require operands from the same provider, such as `zipEntry.resolve(osFile)`, can throw `ProviderMismatchException`. This is an unchecked exception, a subclass of `IllegalArgumentException`.

**Having "identical-looking" path strings is not enough.** Provider identity is part of a `Path`'s semantics.

### 13.1. Proper Usage: Create `Path`s in Their Respective Filesystems

- Local source: `Path.of(...)` or `FileSystems.getDefault().getPath(...)`.
- ZIP target: `zipFs.getPath("/...")`.
- Join a ZIP path with **a string or a ZIP-relative `Path` from the same ZIP filesystem**.
- Do not use `osPath.resolve(zipEntry)` or `zipEntry.resolve(osPath)` as a provider conversion operation.
- When transferring data across providers, use an API supporting cross-provider copy or streams.

### 13.2. `Files.copy` Can Copy Across Providers

Unlike `Path.resolve`, `Files.copy(source, target)` is designed to operate on two paths, and Java `Files` has a mechanism supporting copying when providers differ.

However:

- It can copy **regular file contents** between the default and ZIP providers.
- It does not promise to preserve all metadata, permissions, symlink semantics, or attribute views automatically.
- Options like `COPY_ATTRIBUTES`, `REPLACE_EXISTING`, or `NOFOLLOW_LINKS` have specific meanings and may encounter unsupported operation errors.
- Moving across file stores/providers is not guaranteed to be atomic.
- If copying an entire directory, you must traverse/copy children according to your policy; a single directory copy command does not copy the whole tree recursively.
- Exceptions or partial states can occur if I/O fails.

`Files.copy` is suitable when you understand source/target and have tested the real provider, not as a generic "migration transaction."

### 13.3. `Path.toFile()` Is Not Portable

`java.io.File` primarily interacts with the default filesystem. `Path.toFile()` can throw `UnsupportedOperationException` if the path does not belong to the default provider, such as a ZIP `Path` in the QA program.

Therefore, a library API that only accepts `java.io.File` cannot be used directly with ZIP entries. Consider APIs accepting `Path` or `InputStream`/`OutputStream`, depending on provider capabilities and business needs.

## 14. Program E — Copying from Default FS into ZIP FS

Save **`CrossProviderCopyDemo.java`**:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Map;

public final class CrossProviderCopyDemo {
    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("cross-provider-");
        Path source = dir.resolve("source.txt");
        Path zip = dir.resolve("store.zip");
        URI uri = URI.create("jar:" + zip.toUri());

        try {
            Files.writeString(
                    source, "COPY", StandardCharsets.UTF_8);

            try (FileSystem archive = FileSystems.newFileSystem(
                    uri, Map.of("create", "true"))) {
                Path entry = archive.getPath("/copy.txt");
                Files.copy(source, entry);

                System.out.println("copiedText=" +
                        Files.readString(entry));
                System.out.println("differentProviders=" +
                        (source.getFileSystem().provider() !=
                                entry.getFileSystem().provider()));

                try {
                    entry.resolve(source);
                    System.out.println("mixedResolveRejected=false");
                } catch (ProviderMismatchException expected) {
                    System.out.println("mixedResolveRejected=true");
                }

                try {
                    entry.toFile();
                    System.out.println("zipToFileUnsupported=false");
                } catch (UnsupportedOperationException expected) {
                    System.out.println("zipToFileUnsupported=true");
                }

                System.out.println("zipEntryIsAbsolute=" +
                        entry.isAbsolute());
            }

            System.out.println("sourceRemains=" +
                    Files.isRegularFile(source));
        } finally {
            Files.deleteIfExists(source);
            Files.deleteIfExists(zip);
            Files.deleteIfExists(dir);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CrossProviderCopyDemo.java
java CrossProviderCopyDemo
```

**Verified stdout:**

```text
copiedText=COPY
differentProviders=true
mixedResolveRejected=true
zipToFileUnsupported=true
zipEntryIsAbsolute=true
sourceRemains=true
```

### 14.1. Explanation

- `Files.copy(source, entry)` copies the local file's contents into the ZIP entry.
- `differentProviders=true` confirms the two paths have different providers.
- `entry.resolve(source)` is rejected with `ProviderMismatchException`; Java does not treat joining a ZIP path with a default FS path as a namespace conversion.
- `entry.toFile()` throws `UnsupportedOperationException` on a ZIP `Path`.
- `entry.isAbsolute()` is `true` **within the ZIP FS namespace**.
- `sourceRemains=true`: copying does not delete the source.

**Be careful:** The code copies a 4-byte file. Do not extrapolate that copying a directory copies all nested entries, or that `Files.move` across providers has the same atomicity/metadata behavior.

## 15. Closing a `FileSystem`: Affects Created `Path`s Too

An additional `FileSystem` has a clear lifecycle:

```text
newFileSystem(...) → open
    |
    +-- getPath(...)
    +-- Files.read/write/copy(...)
    +-- open streams/channels/iterators
    |
close() → closed
    |
    +-- I/O operations on Paths belonging to that FS may fail
```

The Java documentation specifies that once a `FileSystem` is closed, further attempts to access objects belonging to it may throw `ClosedFileSystemException`.

### 15.1. A `Path` Object Can Remain in Memory After `close`

A `Path` variable does not vanish when the FS closes. However, **it no longer has access to a live filesystem**. For example:

```java
Path entry;
try (FileSystem fs = FileSystems.newFileSystem(zip, Map.of())) {
    entry = fs.getPath("/docs/a.txt");
}
// Do not read entry with Files.readString(entry) here.
```

This is an **illustrative snippet**; `zip` must be a real ZIP. After the scope exits, the file system is closed. Do not return a `Path` belonging to a just-closed FS to a caller expecting them to read it.

### 15.2. Ownership Patterns

If a method returns a `Path` to a ZIP entry:

- Either **the caller keeps the FS open** for the entire duration the path is used.
- Or the method returns **already-read data** (`byte[]`/managed stream) instead of a `Path`.
- Or a service layer manages a **shared FS lifetime** with explicit reference counting/ownership.
- Do not close the FS prematurely while streams, channels, directory streams, or workers are still using the archive.

### 15.3. Closing Is Not a Rollback Transaction

With a ZIP, the provider may perform write/finalization work on the container during `close`. Nevertheless, the API does not promise an **atomic transaction** across a batch of archive operations. If the process crashes or storage fails midway, the archive can be corrupted or fail to reflect all changes.

Applications requiring high safety can write the archive to a **temporary file**, verify it, and then replace the target container via an appropriate protocol, considering `ATOMIC_MOVE` support and error fallbacks. Do not write "close succeeded = every layer fsynced and committed atomically" without such guarantees.

## 16. Program F — `Path` Belonging to a Closed `FileSystem`

Save **`ClosedFileSystemDemo.java`**:

```java
import java.net.URI;
import java.nio.file.*;
import java.util.Map;

public final class ClosedFileSystemDemo {
    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("zip-closed-");
        Path zip = dir.resolve("archive.zip");
        Path path;

        FileSystem archive = FileSystems.newFileSystem(
                URI.create("jar:" + zip.toUri()),
                Map.of("create", "true"));

        try {
            path = archive.getPath("/x.txt");
            Files.writeString(path, "OK");
            archive.close();

            System.out.println("fsClosed=" + !archive.isOpen());

            try {
                Files.readString(path);
                System.out.println("pathReadRejected=false");
            } catch (ClosedFileSystemException expected) {
                System.out.println("pathReadRejected=true");
            }

            System.out.println("zipContainerExists=" +
                    Files.exists(zip));
        } finally {
            archive.close();
            Files.deleteIfExists(zip);
            Files.deleteIfExists(dir);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ClosedFileSystemDemo.java
java ClosedFileSystemDemo
```

**Stdout:**

```text
fsClosed=true
pathReadRejected=true
zipContainerExists=true
```

### 16.1. Analysis

- `Files.writeString(path,"OK")` succeeds while the ZIP FS is open.
- After `archive.close()`, `isOpen()` is `false`.
- `Files.readString(path)` on the retained `Path` throws `ClosedFileSystemException` in the tested ZIP provider.
- The `archive.zip` file on the default FS still exists: **closing the filesystem does not delete the container**.
- `finally` deletes only the files created by the test.
- In real projects, prefer try-with-resources for ZIP FS instead of calling `close` manually across branches; the demo calls it explicitly to illustrate the behavior.

### 16.2. Avoid Hard-to-Control Lifecycles

Do not populate a `static Map<String, Path>` with ZIP paths and then close all ZIP `FileSystem`s right after building the map. When callers use those `Path`s later, they will be inaccessible. If caching metadata, store the needed values and archive identity; if caching live resources, manage ownership and shutdown separately.

## 17. Important Exceptions When Using Multiple Providers

| Exception | When Commonly Encountered | Handling Approach |
| --- | --- | --- |
| `ProviderNotFoundException` | URI scheme has no provider, or no provider recognizes the file type | Check runtime/modules/SPI/config |
| `FileSystemNotFoundException` | Provider exists, but instance for URI does not exist / cannot be looked up | Distinguish `get` vs `new`, manage lifecycle |
| `FileSystemAlreadyExistsException` | Requesting to create an instance when one for the URI is already open | Do not open duplicates arbitrarily; define ownership |
| `ClosedFileSystemException` | Using a `Path`/operation bound to a closed FS | Keep FS open within usage scope |
| `ProviderMismatchException` | Joining/comparing via APIs that disallow `Path`s from different providers | Create `Path`s from the same FS or use copy/streams |
| `ReadOnlyFileSystemException` | Attempting to write to a read-only `FileSystem` | Respect read-only state; do not try to bypass |
| `UnsupportedOperationException` | Provider does not support an operation (e.g., ZIP `Path.toFile()`) | Choose portable APIs/fallbacks |
| `IOException`, `ZipException` | Invalid archive, permissions, I/O error, corrupt data, missing file | Classify error and do not report false success |
| `FileAlreadyExistsException` | Creating an existing entry or copying without replace | Clear overwrite policy |
| `ServiceConfigurationError` | Misconfigured provider service loading | Check build/module/service metadata |

Exceptions under `java.nio.file` have many subtypes; **do not catch-all and treat every error as "ZIP does not exist."**

### 17.1. `ProviderNotFound` vs `FileSystemNotFound`

- **`ProviderNotFound`:** No provider found for the scheme/file type.
- **`FileSystemNotFound`:** A matching provider exists for the scheme, but the specific instance is not open or cannot be retrieved by URI.
- **`FileSystemAlreadyExists`:** Attempting to create an instance that already exists.
- **`ClosedFileSystem`:** You hold a `Path`/`FS` object, but it has been closed.

These are four distinct causes requiring different messages. A logging system should record the scheme, provider, and error type (without exposing sensitive paths).

### 17.2. The JDK ZIP Provider May Be Absent in a Custom Runtime

If `jar` is missing, do not "fix" it by writing a `file:` URI and calling `getFileSystem` hoping to read ZIP entries automatically. You must package the appropriate provider or use another ZIP library through an API with its own contract.

## 18. Program G — Unknown URI Scheme

Save **`UnknownSchemeDemo.java`**:

```java
import java.net.URI;
import java.nio.file.*;
import java.util.Map;

public final class UnknownSchemeDemo {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("nonexistingfs:///data");

        try {
            FileSystems.newFileSystem(uri, Map.of());
            System.out.println("newRejected=false");
        } catch (ProviderNotFoundException expected) {
            System.out.println("newRejected=true");
        }

        try {
            FileSystems.getFileSystem(uri);
            System.out.println("lookupRejected=false");
        } catch (ProviderNotFoundException expected) {
            System.out.println("lookupRejected=true");
        }
    }
}
```

Compile/run:

```bash
javac --release 17 -encoding UTF-8 UnknownSchemeDemo.java
java UnknownSchemeDemo
```

**Stdout on the tested runtime:**

```text
newRejected=true
lookupRejected=true
```

### 18.1. Analysis and Limitations

- `nonexistingfs` was chosen so it does not collide with providers present in the QA environment.
- `newFileSystem` finds no matching provider → `ProviderNotFoundException`.
- `getFileSystem` also lacks a provider → same error type in the test.
- An application could intentionally install a custom provider using that scheme; in that case, output would differ. **The error is not because the URI string is "hard-banned by Java"**, but because no supporting provider exists in the current runtime.

Lesson: handle provider discovery at deployment time rather than assuming "Java automatically understands every scheme."

## 19. Attribute Views Differ by `FileSystem`

A `FileSystem` advertises the attribute views it supports:

```java
Set<String> names = fs.supportedFileAttributeViews();
```

On the OS default provider, the set may include `basic` along with views like `dos`, `acl`, and `posix` depending on the filesystem. The ZIP provider in `jdk.zipfs` supports `basic` and `zip`, where `zip:permissions` describes optional permissions stored in ZIP metadata.

### 19.1. ZIP `zip:permissions` Is Not an Authorization Policy

The `jdk.zipfs` documentation describes the `zip` view as exposing a `permissions` attribute of type `Set<PosixFilePermission>`. The ZIP provider **does not enforce** permissions stored on ZIP entries the way an OS filesystem enforces permissions. Consequently:

- Permission metadata can be stored/read inside an archive.
- Those permission bits must not be treated as a user-isolation mechanism inside a ZIP.
- Read/write access to the archive container remains governed by the external OS/provider.
- When extracting to a destination filesystem, applying permission metadata must follow an explicit policy.

### 19.2. The POSIX View in ZIP Is Not Enabled by Default

Per Java 17 documentation, a ZIP filesystem can support `PosixFileAttributeView` when created with the property:

```java
Map<String, String> env =
        Map.of("enablePosixFileAttributes", "true");
```

This is an **illustrative snippet** about provider config, not a recommendation to enable it everywhere. ZIP owner/group info has persistence limitations; permission bits have their own contract. Enable it only when the app requires it and you have verified the semantics/provider.

### 19.3. Do Not Infer Access Rights from Provider-Level Capabilities

`supportedFileAttributeViews().contains("basic")` indicates that the FS advertises the view; it does **not** mean the caller is permitted to read/write every path inside.

`fs.isReadOnly() == false` likewise does not guarantee a specific file is writable under current conditions. Permissions, locks, file state, and I/O errors can still deny an operation.

## 20. Program H — Basic Metadata and the `zip` View

Save **`FileSystemViewsDemo.java`**:

```java
import java.net.URI;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Map;

public final class FileSystemViewsDemo {
    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("zip-views-");
        Path zip = dir.resolve("archive.zip");

        try {
            try (FileSystem archive = FileSystems.newFileSystem(
                    URI.create("jar:" + zip.toUri()),
                    Map.of("create", "true"))) {
                Path inner = archive.getPath("/entry.txt");
                Files.writeString(inner, "XYZ");

                BasicFileAttributes attrs = Files.readAttributes(
                        inner, BasicFileAttributes.class);

                System.out.println("innerRegular=" +
                        attrs.isRegularFile());
                System.out.println("innerSize=" + attrs.size());
                System.out.println("supportsBasic=" +
                        archive.supportedFileAttributeViews()
                                .contains("basic"));
                System.out.println("supportsZipView=" +
                        archive.supportedFileAttributeViews()
                                .contains("zip"));
                System.out.println("separator=" +
                        archive.getSeparator());
                System.out.println("openDuringUse=" + archive.isOpen());
            }

            System.out.println("containerSizePositive=" +
                    (Files.size(zip) > 0));
        } finally {
            Files.deleteIfExists(zip);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile/run:

```bash
javac --release 17 -encoding UTF-8 FileSystemViewsDemo.java
java FileSystemViewsDemo
```

**Stdout verified with `jdk.zipfs`:**

```text
innerRegular=true
innerSize=3
supportsBasic=true
supportsZipView=true
separator=/
openDuringUse=true
containerSizePositive=true
```

### 20.1. Why Do the Two Metadata Layers Differ?

- `attrs.size() == 3` is the size of the `XYZ` entry's content.
- `Files.size(zip) > 0` measures the size of the outer **ZIP container**, typically larger due to ZIP headers/central directory and metadata.
- `archive.supportedFileAttributeViews()` declares the capabilities of the ZIP `FileSystem`.
- `archive.getSeparator() == "/"` on the ZIP provider in the example; the default OS filesystem may use a different separator.
- `archive.isOpen() == true` inside the try-with-resources scope.

Do not sum entry sizes and assume the total equals the container's byte size. Compression, metadata, directory entries, and ZIP structure affect the outcome.

## 21. `FileSystem` APIs: Choosing by Provider Capability

| Scenario | Common API | What Must Be Verified |
| --- | --- | --- |
| Working with regular OS files | `FileSystems.getDefault()`, `Path.of`, `Files.*` | Filesystem permissions, charset, symlinks |
| Listing available providers | `FileSystemProvider.installedProviders()` | Which schemes are actually packaged |
| Creating/opening a ZIP by URI | `FileSystems.newFileSystem(jarUri, env)` | `jar` provider, `create` env, archive path |
| Opening an existing ZIP by Path (Java 13+) | `FileSystems.newFileSystem(zipPath, Map.of())` | Runtime/API version and provider file support |
| Getting an open ZIP instance | `FileSystems.getFileSystem(jarUri)` | Instance in registry; lifetime |
| Getting an entry inside a ZIP | `zipFs.getPath("/...")` | Use the right ZIP `FileSystem` |
| Reading/writing entries | `Files.newInputStream`, `Files.write`, `Files.readString` | Features/provider/permissions |
| Copying local → ZIP | `Files.copy(localPath, zipEntry)` | Target absent, copy options, I/O |
| Traversing a ZIP | `Files.walkFileTree` or `Files.walk` | Close stream when using `walk`, depth limits |
| Checking metadata | `Files.readAttributes` | Supported views, timestamp/permission semantics |
| Finishing with a ZIP | `zipFs.close()` | Close streams/consumers, handle close error |
| Calling an API needing `java.io.File` | Suitable only for default FS or via adapter | ZIP `Path.toFile` may be unsupported |

### 21.1. When to Use `java.util.zip` Instead of ZIP `FileSystem`?

`java.util.zip.ZipFile` / `ZipInputStream` / `ZipOutputStream` remain valid, current APIs. ZIP `FileSystem` fits when you want to work with entries **as a `Path` tree** using NIO.2, whereas ZIP stream APIs fit when you want to process entries as a data stream, stream sequentially, or integrate with a lower-level archive pipeline.

Do not judge the two APIs as "old = deprecated" based solely on release history. Choose according to need:

- Need paths, copy, attributes, directory traversal: ZIP `FileSystem`.
- Need sequential streaming, archive entries, and compressed data handling: ZIP stream APIs.
- Need ZIP features not supported by `jdk.zipfs`: consider a maintained library and check security and licensing.

### 21.2. ZIP FS Does Not Automatically Extract Everything to Disk

`FileSystems.newFileSystem` opens a view into an archive. `Files.readString(zipEntry)` reads one entry's contents; only `Files.copy(zipEntry, localTarget)` transfers contents out to an OS file for that specific copy operation. Do not confuse "open ZIP FS" with "extract all entries."

## 22. Working with Multiple ZIPs Simultaneously

An application may need to open two different ZIPs:

```java
try (FileSystem left = FileSystems.newFileSystem(leftZip, Map.of());
     FileSystem right = FileSystems.newFileSystem(rightZip, Map.of())) {
    Path a = left.getPath("/config/app.json");
    Path b = right.getPath("/config/app.json");
    // a and b have the same internal string yet belong to two different FileSystems.
}
```

This is a **Java 13+ illustrative snippet**, requiring `leftZip`/`rightZip` to be real ZIP archives and handling `IOException`.

Do not store `a.toString()` and use it to uniquely identify an entry, because two archives can share the same internal path. A logical identifier needs **archive identity + internal entry path** — for instance, an object holding the URI/container ID and internal path, paired with a security policy.

### 22.1. When Multiple Requests Process One ZIP

If you open a ZIP per request in a server, you can encounter duplicate instances or I/O contention. Two common patterns:

- **Dedicated scope:** A task opens, works, and closes within a single block, ensuring no other task uses the same archive instance.
- **Shared manager:** One component opens the instance and grants controlled access, closing only when no consumers remain.

Do not mix both patterns and catch `FileSystemAlreadyExistsException` as control flow so "anyone can close." Ownership must be defined by contract.

### 22.2. A ZIP Being Written by Another Process

`FileSystem` does not automatically solve every consistency race. If an external process modifies the ZIP container while the provider has it open, behavior can become inconsistent or fail. Use a temporary-archive creation + publish-on-completion workflow, or appropriate locking/coordination if the system has multiple writers.

## 23. URI Encoding, `!/`, and Separators

ZIP URIs often appear in the form:

```text
jar:file:///some/path/archive.zip!/docs/hello.txt
```

However, do not assemble file names containing spaces/Unicode characters by concatenating `"jar:file:" + rawFilePath` because URI escaping can break.

Better:

```java
URI jarFsUri = URI.create("jar:" + zipPath.toUri());
FileSystem zipFs = FileSystems.newFileSystem(jarFsUri, Map.of());
Path entry = zipFs.getPath("/docs/hello.txt");
```

This is an **illustrative snippet**, requiring an existing archive and lifecycle handling. When converting an entry path to a URI, you can use `entry.toUri()` and handle it according to the provider's contract.

**Do not confuse the ZIP-internal path separator `/` with the OS separator**: that is a rule of the ZIP filesystem, not a requirement to hardcode `/` for all OS paths.

### 23.1. When a Resource Path Contains Special Characters

`Path.toUri` produces a URI representing the path according to the provider; then `URI.create("jar:"+uri)` feeds the ZIP provider. For internal entry names, use `zipFs.getPath` so the provider parses according to ZIP path rules rather than building a "jar URI" from raw untrusted string input.

If an application accepts archive URIs from users, do not blindly open remote/local resources just because they have a `jar:` prefix. Whitelist schemes, authorities, allowed containers, and access policies.

## 24. Runtime Errors and Tricky Scenarios

### 24.1. `ProviderNotFoundException`

Causes may include a runtime missing the `jdk.zipfs` module, a wrong scheme, or a custom provider not installed/registered. Inspect `installedProviders`, module packaging, classpath/module path, and logs.

### 24.2. `FileSystemAlreadyExistsException`

The same archive URI is already open; avoid re-creating it or unilaterally closing an instance owned by another component. Manage lifecycle explicitly.

### 24.3. `FileSystemNotFoundException`

Calling `getFileSystem(jarUri)` when the provider has no instance. The existence of `archive.zip` on the OS does not make it an open ZIP FS instance.

### 24.4. `ClosedFileSystemException`

Retaining a ZIP `Path` after try-with-resources closes the ZIP. Move read/write operations inside the scope, or return data read before closing.

### 24.5. `ProviderMismatchException`

`Path.resolve(otherPath)` with `Path`s from different providers. To copy data, use `Files.copy` or streams rather than resolving across two namespaces.

### 24.6. `UnsupportedOperationException`

Can occur when converting a ZIP `Path` to `File` or calling an operation unsupported by the provider. Use public capability checks and appropriate fallbacks.

### 24.7. `ZipException` or `IOException` on Invalid Archives

Corrupt ZIPs, non-ZIP files, abnormal entry metadata, denied permissions, files modified concurrently, or storage errors can cause open/read/close to fail. Do not catch all errors and log "empty archive"; classify and clearly report unreadable data.

### 24.8. `ReadOnlyFileSystemException`

A filesystem can be read-only. `fs.isReadOnly()` provides filesystem-level info, though it does not replace actual permissions on files/entries/containers. On a read-only provider, do not attempt writes or bypasses.

### 24.9. Expecting Every ZIP File to Be Openable

Java 17's `jdk.zipfs` documentation states the provider does not support opening an existing ZIP containing entries with `"."` or `".."` name components. Do not assume an archive from an untrusted source will always parse into a valid path tree. Handle input errors and apply safe policies.

## 25. Security When Handling ZIP/JARs from Untrusted Sources

### 25.1. ZIP Slip and Path Traversal

A malicious archive can contain unusual entry names, such as `../../outside.txt`. If an application iterates archive entries and writes them to the filesystem by naively joining names, it risks writing outside the target directory.

Extraction approach:

1. Select an authorized base directory.
2. For each entry name, reject absolute/root/`..` and invalid path components.
3. Resolve + normalize within the base, checking containment lexically.
4. Do **not** rely solely on lexical `startsWith` against intermediate directory symlinks or races.
5. Consider APIs relative to directory handles when the threat model includes an attacker controlling entries.
6. Do not automatically apply ZIP permissions/owners to escalate privileges unintentionally.
7. Only create/write files within the allowed scope.

`jdk.zipfs` refuses to open existing ZIPs with `"."` or `".."` name components per Java 17 docs, but this **does not replace a complete security policy** for custom providers, other ZIP libraries, symlinks, absolute paths, conflicting paths, or OS file extraction.

### 25.2. ZIP Bombs and Resource Exhaustion

A ZIP can be tiny when compressed yet decompress to massive data volumes. Before extracting/reading into memory, enforce limits:

- Total entry count.
- Uncompressed size per entry and overall.
- Processing time and thread count.
- Directory tree depth.
- Total bytes read/written to output.
- Number of concurrently open archive instances.
- Remaining disk space and business quotas.

Do not call `Files.readAllBytes(zipEntry)` on a large entry of unchecked size believing a small archive container is safe.

### 25.3. Do Not Trust Archive Metadata and File Types

A JAR may contain executable bytecode or sensitive resources. An entry named `readme.txt` does not guarantee safe text content. If files from an archive must be parsed, extracted, compiled, or executed, validate format, charset, trusted source, hash/signature, and caller permissions.

### 25.4. Do Not Treat ZIP Permissions as an Authorization System

ZIP metadata permissions may be stored, but ZIP FS does not enforce those permission bits like OS ACLs. Access restrictions must come from the system/application and permissions on containers/outputs.

## 26. Runtime Packaging Checklist

Especially for minimal runtimes or modular applications:

- [ ] Know whether the app uses `file`, `jar`, or a third-party library scheme.
- [ ] Verify `jdk.zipfs` is present in the runtime if ZIP FS is needed.
- [ ] Do not use internal JDK classes `jdk.nio.zipfs.*`.
- [ ] Verify third-party providers are registered via the proper service mechanism.
- [ ] Test `installedProviders()` in the **deployed runtime**, not only the dev JDK.
- [ ] Check that invoked overloads exist at the target Java level.
- [ ] Use `--release 17` to catch APIs incompatible with Java 17 target.
- [ ] Do not assume `Path.of` (Java 11) or `newFileSystem(Path,Map)` (Java 13) exist in Java 7.
- [ ] Handle missing providers explicitly rather than faking ZIP `Path`s with default paths.
- [ ] Close ZIP FS instances and streams; do not close the default FS.
- [ ] Test ZIPs with paths containing spaces/Unicode characters.
- [ ] Test read-only archives, corrupted ZIPs, empty archives, and nested entries.
- [ ] Test provider mismatch when using `Path`/`Files` APIs.
- [ ] Limit resources when reading untrusted archives.

## 27. Practice Exercises

**Exercise 1 — Five concepts.** Distinguish `FileSystemProvider`, `FileSystem`, `Path`, `Files`, and `FileStore`. Point out which object represents a URI scheme.

**Exercise 2 — Default.** Print `FileSystems.getDefault().provider().getScheme()`, then check `Path.of("test.txt").getFileSystem() == FileSystems.getDefault()`.

**Exercise 3 — Provider list.** Use `FileSystemProvider.installedProviders()` to print schemes alphabetically. Why can't you hardcode that there are always exactly three providers?

**Exercise 4 — ZIP module.** Which module provides the ZIP provider on modern JDKs? What is its scheme? What can happen when a `jlink` runtime omits that module?

**Exercise 5 — Create ZIP.** Create a new archive in a temp directory using `FileSystems.newFileSystem(URI.create("jar:"+zip.toUri()), Map.of("create","true"))`, create `/docs`, and write `hello.txt`.

**Exercise 6 — Reopen.** After closing the ZIP, reopen it via `FileSystems.newFileSystem(zipPath, Map.of())` and verify the entry. Which Java version introduced this overload?

**Exercise 7 — URI.** For an archive at a path containing spaces, why use `zipPath.toUri()` instead of concatenating `"jar:file:"` with the raw path?

**Exercise 8 — Lookup.** Compare `getFileSystem(uri)` with `newFileSystem(uri,env)`. If the ZIP container exists on disk but no instance is open yet, is `getFileSystem` guaranteed to succeed?

**Exercise 9 — Duplicate.** With the same archive URI already open, call `newFileSystem(uri,Map.of())` again. Which exception is observed with the ZIP provider? Should you close an instance that other code is using?

**Exercise 10 — Path identity.** Two different ZIPs both contain `/docs/config.yaml`. Why is `Path.toString()` insufficient as an entry identifier key?

**Exercise 11 — Provider mismatch.** Why can `zipEntry.resolve(localPath)` throw `ProviderMismatchException`? How do you copy a local file's contents into a ZIP?

**Exercise 12 — `java.io.File`.** Is `zipEntry.toFile()` always supported? Which APIs are better suited when a library needs to read an entry inside a ZIP?

**Exercise 13 — Close.** Retain a `Path` inside a closed ZIP `FileSystem` and then call `Files.readString`. What happens in the demo? How do you design an API to return data without returning a dead `Path`?

**Exercise 14 — Default close.** Why shouldn't `FileSystems.getDefault()` be placed in a try-with-resources block like a ZIP FS?

**Exercise 15 — Basic attrs.** Read `BasicFileAttributes` from a ZIP entry and compare the entry's `size()` with `Files.size(zipContainer)`. Why do the two sizes differ?

**Exercise 16 — ZIP permission.** If the ZIP view contains `zip:permissions`, are those bits ACLs enforced by the ZIP provider?

**Exercise 17 — Read-only.** Why does `fs.isReadOnly()==false` not guarantee writing a specific entry will succeed?

**Exercise 18 — Unknown scheme.** For `URI.create("nonexistingfs:///data")`, how will `newFileSystem` respond when no provider exists?

**Exercise 19 — Versions.** Distinguish the introduction dates of `FileSystems.newFileSystem(URI,Map)`, the `jdk.zipfs` module, and the `newFileSystem(Path,Map)` overload.

**Exercise 20 — Remote provider.** A third-party provider announces a new scheme. What should be checked before the app uses `Files.copy` with `Path`s from that provider?

**Exercise 21 — ZIP Slip.** Why does checking `normalize().startsWith(base)` still not guarantee absolute safety if an attacker can replace a parent directory with a symlink?

**Exercise 22 — ZIP bomb.** List the limits needed before reading/extracting a ZIP from an external source.

**Exercise 23 — Reopen.** One component closed a ZIP FS while another kept a `Path`. Should you catch `ClosedFileSystemException` and automatically reuse that same `Path`? Why or why not?

**Exercise 24 — Multi-provider unit tests.** Add tests for missing provider, duplicate instance, closed FS, cross-provider copy, unsupported `toFile`, and invalid ZIP.

### Suggested Answers

- **1:** Provider executes and owns the scheme; `FileSystem` is the instance; `Path` is a location belonging to an instance; `Files` dispatches operations; `FileStore` describes storage.
- **2:** Default scheme is `file`; `Path.of` creates a default path.
- **3:** Runtime/module/provider configurations vary; the list is not fixed.
- **4:** `jdk.zipfs`, scheme `jar`; missing provider can throw `ProviderNotFoundException`.
- **5:** Use `jar:` URI, env `create=true`; manipulate entries via `zipFs.getPath` and `Files`.
- **6:** Close then reopen via `Path`; the `Path, Map` overload is from **Java 13**.
- **7:** `Path.toUri` handles URI encoding and OS path formatting.
- **8:** `getFileSystem` retrieves an existing instance; it does not auto-create.
- **9:** `FileSystemAlreadyExistsException` with the tested ZIP provider; do not close unowned instances.
- **10:** Archive identity + internal path is needed, not just a string.
- **11:** The two `Path`s belong to different providers; use `Files.copy(local,zipEntry)` if providers support it.
- **12:** Not portable; use `Path` or streams.
- **13:** The ZIP demo throws `ClosedFileSystemException`; manage lifetime or return data before closing.
- **14:** The default FS cannot be closed per contract.
- **15:** Entry size differs from ZIP container size due to compression/metadata/central directory.
- **16:** No; ZIP FS does not enforce ZIP permission bits.
- **17:** Provider/OS/permissions/I/O still govern the actual operation.
- **18:** `ProviderNotFoundException` if the scheme is not installed.
- **19:** URI factory NIO.2 Java 7; `jdk.zipfs` module Java 9+; `Path/Map` factory Java 13.
- **20:** Scheme/discovery, supported methods, security, metadata, lifecycle, and runtime deployment.
- **21:** Intermediate symlinks/races are not eliminated solely by lexical `normalize`/`startsWith`.
- **22:** Quotas for entry count, total/uncompressed size, time, depth, threads, and disk.
- **23:** No; the `Path` remains bound to the closed FS—you need an open FS and a newly created `Path`.
- **24:** Test against contracts, without depending on OS implementation class names.

## 28. Common Pitfalls

### 28.1. Thinking `Files` Only Works on Physical Drives

False. `Files` delegates to the provider bound to the `Path`; ZIP entries can be read with `Files`.

### 28.2. Thinking `FileSystemProvider` and `FileSystem` Are the Same Object

A provider is the implementation/factory; a `FileSystem` is an instance with its own lifecycle. One provider can create multiple instances.

### 28.3. Using `Path.of("/docs/a.txt")` to Refer to a ZIP Entry

That creates a default path, not a ZIP entry. Use `zipFs.getPath(...)`.

### 28.4. Thinking the `jar` Scheme Must Exist in Every Custom Runtime

No. Modules/providers can be omitted; check `installedProviders()`.

### 28.5. Hardcoding `sun.nio.fs.*` or `jdk.nio.zipfs.*` Class Names

Those are not portable application APIs. Rely on public `FileSystems`/`FileSystemProvider`.

### 28.6. Thinking `FileSystems.getFileSystem` Auto-Opens a ZIP

It looks up an existing instance. If not open, it typically throws `FileSystemNotFoundException` for an applicable provider.

### 28.7. Opening the Same URI Multiple Times Without Managing Ownership

This can trigger `FileSystemAlreadyExistsException`. Do not unilaterally close a shared FS belonging to another caller.

### 28.8. Closing a ZIP and Returning Its `Path` Out of Scope

The `Path` still exists, yet I/O may throw `ClosedFileSystemException`.

### 28.9. Closing the Default `FileSystem` Like a ZIP FS

The default `FileSystem` cannot be closed. Only manage the lifecycle of additional FSs per contract.

### 28.10. Using `zipEntry.resolve(localPath)` to Transfer Data

`Path.resolve` does not copy files and can throw `ProviderMismatchException` when operands come from different providers.

### 28.11. Treating Cross-Provider `Files.copy` as Atomic and Metadata-Preserving

No universal guarantee exists. File content can be copied, but attributes/options/atomicity depend on the provider.

### 28.12. Calling `zipEntry.toFile()`

This can throw `UnsupportedOperationException`; use `Path`/`Files` or streams.

### 28.13. Confusing ZIP Container Size with Uncompressed Entry Sizes

`Files.size(zipContainer)` measures bytes of the archive; `BasicFileAttributes.size` of an entry measures the entry's content size.

### 28.14. Assuming `zip:permissions` Blocks Read/Write Access Automatically

The ZIP provider does not enforce those permission bits; protection must come from the OS/application.

### 28.15. Ignoring Untrusted ZIP Data

ZIP slip/bombs/unusual entries/I/O overflow can cause path escape, resource exhaustion, or corrupt files. Enforce limits and validation.

### 28.16. Using a File Path String as an ID Across Multiple Archives

The same internal path can exist in multiple ZIP FSs, each bound to a different instance. Include archive identity.

### 28.17. Confusing Java Versions

`Map.of` is from Java 9, `Path.of` and `Files.readString/writeString` from Java 11, and `newFileSystem(Path,Map)` from Java 13. The original NIO.2 architecture dates to Java 7, which does not mean every overload used in this lesson dates to Java 7.

### 28.18. Thinking Closing a ZIP Rolls Back All Changes

There is no full transactional contract. Design publishing/backup/verification when integrity matters.

### 28.19. Failing to Close a `Files.walk` Stream

`Files.walk` returns a resource-backed stream that must be closed with try-with-resources. This is a Java 8+ API, whereas `Files.walkFileTree` uses a visitor (Java 7).

### 28.20. Ignoring Provider-Specific Constraints on Unusual ZIPs

`jdk.zipfs` rejects certain invalid entry names; other providers may differ. Catch read/parse errors and do not generalize portability from one small archive.

## 29. Recommended QA Matrix

| Test | Expected Check | Caveat |
| --- | --- | --- |
| Default FS | Scheme `file`, path belongs to default FS | Read-only/separator/roots depend on OS |
| `installedProviders` | Default first, unique schemes | Provider list differs across runtimes |
| ZIP provider | Scheme `jar` if `jdk.zipfs` present | `jlink`/custom runtime may lack module |
| ZIP create | Creates container when `create=true` | Never write outside temp directory |
| ZIP write/read | Entry writes and reads exact bytes | Open/close I/O can fail |
| ZIP close/reopen | Contents persist after reopening | Do not assume transaction/atomicity |
| URI lookup | `get` returns same instance while open | Post-close behavior is provider-specific |
| ZIP duplicate | Duplicate instance creation rejected on ZIP provider | Never fetch and close a shared FS |
| Cross-provider copy | Copies local file contents into archive | Metadata/symlinks/options differ |
| Provider mismatch | Mixed resolve rejected | Do not mix `Path`s from different namespaces |
| ZIP `toFile` | Unsupported on QA provider | `java.io.File` is not portable |
| After close | `Path` read rejected | Resource ownership must be clear |
| Unknown scheme | `ProviderNotFound` when not installed | Custom providers can alter result |
| ZIP attrs | `basic` view supported, `zip` view in JDK ZIP provider | POSIX view only with appropriate property |
| Untrusted ZIP | Reject malformed/path traversal or limit extraction | Zip bombs/symlinks/races |
| Java version | Compiles with `javac --release 17` | Do not assume all overloads exist in Java 7 |
| Windows/Linux | Independent of provider class names/OS separators | Cross-platform CI needs flexible assertions |

### 29.1. Tested Real Outputs

The eight standalone programs in this lesson were compiled with **`javac --release 17 -encoding UTF-8`** on a modern JDK running on Windows. Environment-specific results (such as `schemes=file,jar,jrt` or `defaultReadOnly=false`) are noted as **observations**, not contracts applying to every Java runtime.

For portable CI, assert invariants using public Java APIs rather than asserting the exact class name of the default provider, number of file stores, or ZIP permissions across all OSes.

### 29.2. Criteria to Report "PASS"

- Standalone code compiles without duplicate class/file names.
- No APIs beyond the Java 17 target are used when compiling with `--release 17`.
- Temporary files are cleaned up in `finally`.
- ZIP reads/writes occur strictly within the open filesystem scope.
- Provider/closed/duplicate/mismatch exceptions are handled.
- Demo results clearly distinguish platform observations from API guarantees.
- Documentation does not confuse Java 7 NIO.2 with Java 9–13 overloads.

## 30. Applicable Official Documentation

- [Java SE 17 — `FileSystems`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): default FS, `getFileSystem`, `newFileSystem` URI/Path, service provider discovery, `Since: 13` for the new `Path` factories.
- [Java SE 17 — `FileSystem`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): lifecycle, path factory, provider, roots, separator, stores, attributes, and `close`.
- [Java SE 17 — `FileSystemProvider`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html): filesystem provider, scheme, `installedProviders`, and SPI.
- [Java SE 17 — `Path`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `Path` bound to `FileSystem`, URI, `resolve`, `toFile`/interoperability.
- [Java SE 17 — `Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): operations delegated by `Path`/provider; copy, read/write, attributes.
- [Java SE 17 — `jdk.zipfs` module](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.zipfs/module-summary.html): ZIP/JAR provider, `jar` scheme, environment properties, file attribute views, ZIP entry restrictions.
- [Java SE 17 — `ProviderMismatchException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/ProviderMismatchException.html): error when mixing objects from different providers.
- [Java SE 17 — `ClosedFileSystemException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/ClosedFileSystemException.html): accessing a closed file system.
- [Java SE 17 — `FileSystemAlreadyExistsException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystemAlreadyExistsException.html): creating a duplicate instance.
- [Java SE 17 — `FileSystemNotFoundException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystemNotFoundException.html): instance not found.
- [Java SE 17 — `ProviderNotFoundException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/ProviderNotFoundException.html): missing provider for scheme/file type.

**Conclusion:** `FileSystems.getDefault()` returns the `FileSystem` of the default provider with scheme `file`; `FileSystemProvider.installedProviders()` reveals which additional providers are actually present. To treat a ZIP/JAR as a file tree, an application can open a `FileSystem` using the `jar` provider from the `jdk.zipfs` module, create entry paths with `zipFs.getPath(...)`, operate on them via `Files`, and **close the ZIP filesystem when finished**. Do not mix `Path`s across providers, do not treat `newFileSystem` and `getFileSystem` as identical, and do not treat the ZIP provider, metadata, or `close` as a transaction or security boundary. Recognizing the exact API versions (NIO.2 Java 7; `jdk.zipfs` module Java 9+; `Path` factories Java 13+) and properly managing providers, lifetimes, errors, and untrusted archives form the foundation for extending file systems safely in modern Java.
