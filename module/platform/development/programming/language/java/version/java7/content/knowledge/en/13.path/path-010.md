# Java 7 — Path: Syntax and Provider Differences Across Platforms

## 1. Objective and Big Picture

`java.nio.file.Path` (part of NIO.2, since Java 7) is the interface describing **the location of a file or directory within a specific file system**. On the surface, Path objects share familiar methods like `getRoot()`, `getFileName()`, `resolve()`, `normalize()`, `toUri()`, and `toAbsolutePath()`. However, **the same character sequence is not necessarily the same path on Windows, Linux, macOS, or another file system provider**.

Two sources of differences must be kept distinct:

1. **File system path syntax and semantics:** separators, roots, drives, UNC network paths, letter casing, forbidden names, symbolic links, `.` and `..` names, and how relative/absolute paths are interpreted.
2. **File system provider (*FileSystemProvider*):** the Java code that creates, parses, and performs I/O for a Path. A single program can use the **default `file` provider** alongside another provider, such as **`jar`/ZIP filesystem** within the same JVM. Not every Path maps directly to a file on an OS disk.

Practical goal: write portable, safe Java 17+ code using `Path`, understand when an assumption about Windows/Linux **is invalid**, know how to obtain a Path from the right provider, and recognize the limits of path comparisons/joins/conversions.

**Version information:** `Path`, `FileSystem`, `FileSystems`, and `FileSystemProvider` have been Java APIs since Java 7 and still apply today. Modern convenience factories like `Path.of(...)` were added in **Java 11**, `Map.of(...)` in Java 9, and `Files.readString/writeString` in Java 11. Main examples require **Java 17+**; reverting to older JDKs is not encouraged.

## 2. Path Is a Structure Belonging to a FileSystem, Not Merely a String

A path can have a **root** and **name elements**:

```text
UNIX-style example: /home/app/data/report.txt
  root:       /
  name[0]:    home
  name[1]:    app
  name[2]:    data
  name[3]:    report.txt

Relative example: data/reports/q1.csv
  root:       null
  name[0]:    data
  name[1]:    reports
  name[2]:    q1.csv
```

This illustrates **structure** under a UNIX-style provider; Windows has its own root/drive/UNC rules.

A Path is tied to a `FileSystem`, accessible via:

```java
Path path = Path.of("data", "reports", "q1.csv");

FileSystem fs = path.getFileSystem();
System.out.println(fs.provider().getScheme());
```

This is a **snippet inside a method** with imports for `java.nio.file.Path` and `java.nio.file.FileSystem`. On a typical default filesystem, the provider scheme is `file`. If the Path comes from a ZIP filesystem, the scheme may be `jar`. **You cannot deduce the provider solely from the `Path` class name**, because `Path` is an interface and implementations are created by providers.

Key traits of `Path`:

- **Immutable:** `resolve`, `normalize`, `relativize`, etc., return a resulting Path without altering the source Path.
- **Does not require the file to exist:** `Path.of("missing.txt")` creates a Path object even when no file exists.
- **Does not perform I/O automatically:** creating/joining Paths is normally a syntactic operation; `Files.readString`, `Files.copy`, `Files.move`, and `toRealPath` access the filesystem and can fail.
- **Provider-dependent syntax:** name splitting, root formatting, equality/ordering rules, and some resolution rules can differ.
- **The provider is part of the contract:** not every Path can convert to `java.io.File` or support the same set of filesystem attributes.

## 3. How to Create Portable Paths from Components

On JDK 17+:

```java
Path report = Path.of("workspace", "reports", "2026", "q1.csv");
```

This is a snippet inside a method with `import java.nio.file.Path`. Passing **individual components** to `Path.of(first, more...)` lets the default provider choose the right separator. Code avoids fragile string gluing:

```java
String fragile = "workspace" + "/" + "reports" + "/" + "2026" + "/" + "q1.csv";
```

String concatenation can produce a path not interpreted by the provider as expected, especially when bringing Windows syntax onto UNIX or joining ZIP paths with the host OS's `File.separator`.

**Practical rules:**

- For application-defined component names, use `Path.of("dir","file.txt")` or `base.resolve("file.txt")`.
- For a Path already belonging to another provider, continue building components from **that `FileSystem` itself**: `zipFs.getPath("docs","info.txt")`, or `zipRoot.resolve("docs").resolve("info.txt")`.
- Do not assume `/` and `\` are interchangeable separators on **every provider**.
- Do not pass a user-controlled absolute path into `trustedRoot.resolve(userPath)` thinking it is "confined" under root: given an absolute argument, `resolve` usually returns the argument itself.

### 3.1. Path.of and Paths.get were introduced in different releases

`Path.of("a", "b")` appeared in **Java 11**. On Java 7–10, the standard factory was:

```java
Path p = java.nio.file.Paths.get("a", "b");
```

This is an illustrative snippet. Both forms remain valid on Java 17+, though new code can prefer `Path.of`. You do not need an old Java 7 runtime to understand standard `Path` behavior.

## 4. Separators: '/' and '\\' Are Not Equivalent Across Platforms

A common mistake is hardcoding `\` because an application was developed on Windows, or assuming `/` means the same thing on every provider.

| Platform/provider | Common separator | `Path.of("a", "b")` typically displays | Notes |
| --- | --- | --- | --- |
| Windows default filesystem | `\` | `a\b` | Many path inputs also accept `/`, yet Windows strings should not be used cross-platform |
| Linux default filesystem | `/` | `a/b` | `\` is normally a valid character inside a **filename**, not a separator |
| macOS default filesystem | `/` | `a/b` | May differ in case sensitivity, Unicode normalization, and volumes |
| ZIP filesystem provider (`jdk.zipfs`) | `/` | `a/b` | Path syntax inside archive, not OS drives/paths |

Recommended style:

```java
Path images = Path.of("app", "assets").resolve("logo.png");
```

Avoid code requiring Windows to parse paths on Linux:

```java
Path suspicious = Path.of("C:\\data\\report.txt");
```

This snippet is **not a portable way to create a Path**. On Windows, it may parse as a drive absolute path, whereas on the Linux default provider, `\` and `:` have no Windows drive semantics; they may just be characters inside a single name element. Thus **do not assume `suspicious.isAbsolute()` returns the same value on every OS**.

`FileSystems.getDefault().getSeparator()` gives the separator of the **default filesystem**. When working with Paths from ZIP or other providers, use `path.getFileSystem().getSeparator()`; do not use the host OS's `File.separator` to join paths inside an archive.

### 4.1. Portable log printing differs from creating portable Paths

To display examples in documentation, you can replace `\` with `/` in **log strings**:

```java
static String display(Path path) {
    return path.toString().replace('\\', '/');
}
```

This is an **illustrative method** inside a class with `Path` imported. It **must not** be used to convert real Windows paths into Linux paths or as a security validation step. If a valid filename on Linux contains a literal `\` character, replacing slashes in logs can obscure the actual name. In real tests, prefer comparing `Path` objects or individual name elements rather than altering `toString()`.

## 5. Roots, Absolute, and Relative: How Windows Differs from UNIX

### 5.1. UNIX/POSIX-style paths

On UNIX-style providers:

- `/var/log/app.log` is an **absolute** path with root `/`.
- `var/log/app.log` is **relative**, interpreted against the working directory when accessing the default filesystem.
- `./report.csv` is relative with a `.` component.
- `../archive/file.txt` is relative with a `..` component.
- `/` may be the root of a volume/mount hierarchy, yet **does not imply** every file resides on the same physical device.

### 5.2. Windows and special root forms

Common Windows syntax examples:

```text
C:\work\report.txt       Absolute path with drive/root.
C:work\report.txt        Drive-relative, NOT equivalent to C:\work\report.txt.
\work\report.txt         Root-relative on current drive; not fully absolute.
\\server\share\file.txt  UNC path referencing a network share.
report.txt               Relative name.
```

**This is purely text illustrating Windows syntax, not Java code to run on Linux.**

On Windows, `C:work\report.txt` is **drive-relative**: it can depend on the drive's current working directory, rather than being a fixed absolute path. `\work\report.txt` is **root-relative**: specifying only a drive root without identifying the full drive. A UNC network path includes `\\server\share` in its root. Do not use string concatenation or pure POSIX logic to infer `getRoot()` or `isAbsolute()` for these forms.

**In portable code**, use directly:

```java
Path p = Path.of("workspace", "report.txt");
System.out.println(p.isAbsolute());
System.out.println(p.getRoot());
System.out.println(p.toAbsolutePath());
```

This is a snippet inside a method. The first two lines show the Path's relativity and root, while `toAbsolutePath()` creates an absolute representation per **current file system/provider and environment**. The printed absolute line depends on the working directory, so it is unsuitable as fixed cross-machine stdout.

### 5.3. Not every absolute path points to an existing file

`path.isAbsolute()` speaks about **syntactic completeness**, not whether a file exists. `toAbsolutePath()` usually converts a relative path using the working directory, **without requiring the file to exist**. When you need to verify the real path of an existing file, use `toRealPath()` with `IOException` handling and an explicit symbolic link policy.

## 6. Case Sensitivity, Unicode, Filenames, and Filesystem Attributes

### 6.1. Case sensitivity is not determined by OS name alone

- Linux on typical filesystems normally **distinguishes** `Report.txt` and `report.txt`.
- Windows on NTFS in common configurations normally **ignores** letter case during lookup, though per-directory settings or other providers may behave differently.
- macOS can use either **case-insensitive** or **case-sensitive** volumes depending on format/configuration; never assume all Macs share the same rule.

Therefore, do not claim `Path.of("A").equals(Path.of("a"))` has one universal result across all platforms. Per Javadoc, `Path.equals` has **implementation-dependent comparison rules**. When you need to check whether two paths point to the **same real file**, APIs like `Files.isSameFile(a, b)` are more appropriate, though they access the filesystem, can throw `IOException`, and still require symlink awareness.

### 6.2. Valid filenames differ across providers

- Certain characters/names may be valid on Linux yet rejected by the Windows default provider, such as separators and reserved device names.
- A colon `:` has drive or alternate data stream meaning on Windows; on many UNIX filesystems it can be an ordinary filename character.
- Rules for trailing dots/spaces, control characters, filename length, and Unicode normalization can vary by filesystem.
- A string valid in JSON or a database **is not guaranteed** to be valid as a filename on the target machine.

When parsing an invalid name, `Path.of(...)` can throw `InvalidPathException`. However, **succeeding at parsing does not prove valid I/O**: permissions, reserved names, lengths, mounts, filesystem capabilities, or existing files also matter.

### 6.3. Unicode normalization

Two visually identical names can have **different code point sequences** (e.g., composed vs decomposed accented characters). Filesystems or applications may normalize or compare them differently. Do not rely on `String.toLowerCase()` or manually altering Unicode accents to infer Path equivalence across OSes.

When storing filenames for cross-system synchronization, define an explicit naming/normalization policy matching the product and real filesystems. If exact file identity comparison is needed, rely on filesystem APIs and test on target volumes rather than String comparisons.

## 7. FileSystem and FileSystemProvider: Who Understands Path and Who Performs I/O?

In Java NIO.2:

- **`Path`:** a path created by a filesystem; holds names/root and provides syntactic operations.
- **`FileSystem`:** represents a filesystem instance, constructs Paths via `getPath(...)`, and provides separators, root directories, attribute views, `PathMatcher`, and `WatchService` depending on capabilities.
- **`FileSystemProvider`:** abstract class in `java.nio.file.spi`; performs underlying filesystem operations such as access checks, file opening, reading attributes, creating directories, and copy/move/delete.
- **`FileSystems`:** factory for obtaining the default filesystem, opening new filesystems via URI or Path, or referencing already-open filesystems.

A Path always has the relationship:

```text
Path
  └── getFileSystem() → FileSystem instance
                         └── provider() → FileSystemProvider
                                           └── getScheme() → "file" / "jar" / ...
```

The default provider is identified by URI scheme **`file`**. `jdk.zipfs` supplies the ZIP/JAR filesystem provider using scheme **`jar`** in JDKs that include this module. Other providers may come from libraries/applications to support in-memory filesystems, alternate storage, or specialized APIs. Do not assume every minimal runtime includes the `jar` provider: if a runtime is built with `jlink` excluding `jdk.zipfs`, ZIP filesystem support may be unavailable.

### 7.1. Creating Paths with the right provider

```java
FileSystem defaultFs = FileSystems.getDefault();
Path p = defaultFs.getPath("docs", "guide.txt");
```

This is a snippet inside a method with `java.nio.file.FileSystem`, `FileSystems`, and `Path` imported. On the default provider, `Path.of("docs","guide.txt")` produces a Path with the same semantics. However, with an opened ZIP filesystem:

```java
Path entry = zipFs.getPath("/docs/guide.txt");
```

This is a snippet within scope of `FileSystem zipFs`, not standalone runnable code. It creates a Path inside the archive, **not** `/docs/guide.txt` on the machine's disk. To access the entry, pass that Path to `Files` while the ZIP filesystem remains open.

### 7.2. The provider also determines API support

A filesystem may not support certain metadata (POSIX permissions, DOS attributes, links, file locking, watch services, file stores, or atomic moves) the same way another provider does.

Ask the right questions:

- Which provider owns the Path?
- What is the scheme? Is the FileSystem currently open or closed?
- Which attribute views are supported? E.g., `fs.supportedFileAttributeViews()`.
- Is the intended operation genuinely supported by the provider?
- How do the provider's docs specify atomicity, consistency, symbolic links, and permissions?

Do not assume every virtual filesystem behaves like a local disk with full POSIX/NTFS attributes.

## 8. Complete Java 17+ Program: Default File and ZIP Providers

The following example illustrates **the same `Path` interface across two different providers** in the same JVM. The ZIP is a temporary file created, given an entry, read back, and deleted in `finally`. The program requires JDK 17+ **with module `jdk.zipfs`**, as in typical full JDKs; stripped runtimes or missing temp-directory permissions may prevent running it.

Create the file **`PathPlatformDemo.java`**:

```java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class PathPlatformDemo {
    private static String slash(Path path) {
        return path.toString().replace('\\', '/');
    }

    public static void main(String[] args) throws Exception {
        FileSystem defaultFs = FileSystems.getDefault();
        Path relative = Path.of("project", "assets", "logo.png");
        Path fromFileSystem = defaultFs.getPath("project", "assets", "logo.png");

        System.out.println("default scheme = " + defaultFs.provider().getScheme());
        System.out.println("same default path = " + relative.equals(fromFileSystem));
        System.out.println("default separator nonempty = " +
                !defaultFs.getSeparator().isEmpty());
        System.out.println("relative = " + !relative.isAbsolute());
        System.out.println("name count = " + relative.getNameCount());
        System.out.println("last name = " + relative.getFileName());
        System.out.println("parent = " + slash(relative.getParent()));
        System.out.println("resolved = " +
                slash(relative.getParent().resolve("backup.png")));
        System.out.println("normalized = " +
                slash(Path.of("project", ".", "assets", "..", "docs").normalize()));

        Path archive = Files.createTempFile("path-platform-demo-", ".zip");
        try {
            Files.delete(archive);
            URI archiveUri = URI.create("jar:" + archive.toUri());
            try (FileSystem zipFs = FileSystems.newFileSystem(
                    archiveUri, Map.of("create", "true"))) {
                Path entry = zipFs.getPath("/docs/info.txt");
                Files.createDirectories(entry.getParent());
                Files.writeString(entry, "provider demo", StandardCharsets.UTF_8);
                System.out.println("zip scheme = " + zipFs.provider().getScheme());
                System.out.println("zip root = " + entry.getRoot());
                System.out.println("zip path = " + slash(entry));
                System.out.println("zip content = " +
                        Files.readString(entry, StandardCharsets.UTF_8));
                System.out.println("different providers = " +
                        !relative.getFileSystem().provider().getScheme()
                                .equals(zipFs.provider().getScheme()));
                try {
                    entry.toFile();
                    System.out.println("zip toFile = supported");
                } catch (UnsupportedOperationException expected) {
                    System.out.println("zip toFile = unsupported");
                }
            }
        } finally {
            Files.deleteIfExists(archive);
        }
    }
}
```

Compile and run on JDK 17+ with `jdk.zipfs`:

```bash
javac --release 17 PathPlatformDemo.java
java PathPlatformDemo
```

**Verified stdout with the Windows default provider and JDK ZIP provider:**

```text
default scheme = file
same default path = true
default separator nonempty = true
relative = true
name count = 3
last name = logo.png
parent = project/assets
resolved = project/assets/backup.png
normalized = project/docs
zip scheme = jar
zip root = /
zip path = /docs/info.txt
zip content = provider demo
different providers = true
zip toFile = unsupported
```

Step-by-step explanation:

1. `FileSystems.getDefault().provider().getScheme()` returns `file`, the standard scheme of the default provider. Implementation class names are omitted because they can vary across OS/JDKs.
2. `Path.of(...)` and `defaultFs.getPath(...)` create Paths from the default filesystem; having the same components, `equals` returns true on typical default providers.
3. `relative` is not absolute, has three name elements, and ends in `logo.png`. Replacing slashes in `slash` is **for display only**.
4. `normalize()` strips `.` and `assets/..` lexically, producing `project/docs` without touching real files.
5. The ZIP file is opened with `FileSystems.newFileSystem(archiveUri, Map.of("create","true"))`; the provider has scheme `jar`, and the Path inside the ZIP uses root `/` and entry `/docs/info.txt`.
6. `Files.createDirectories` and `Files.writeString` receive the **ZIP provider's Path**, so data goes **inside the archive**, not to `/docs/info.txt` on the OS disk.
7. `entry.toFile()` is unsupported for non-default provider Paths; thus `UnsupportedOperationException` is expected. This illustrates that `Path` is not merely a wrapper equivalent to `java.io.File`.
8. `try (FileSystem zipFs = ...)` closes the ZIP filesystem; `finally` deletes the temporary archive file. Once the filesystem closes, Paths from it can no longer be used normally for I/O.
9. The demo uses current Java 17+ APIs and compiles with `--release 17`. If an application uses a custom runtime lacking the ZIP provider, the module/provider must be included before running.

**Do not infer from this example that every provider supports opening/closing, temp file ops, `toFile`, encoding, or metadata the same way the ZIP provider does.** Read the actual provider's documentation.

## 9. ZIP Filesystem: A Path Can Live Inside an Archive

If you have an `archive.zip` file on the default filesystem, there are two distinct layers:

```text
Outer layer (default provider "file")
  C:\storage\archive.zip   or   /storage/archive.zip
  └── Is a ZIP file on the OS disk

Inner layer (ZIP provider "jar")
  /
  └── docs/
      └── info.txt
  └── Path "/docs/info.txt" lives inside the ZIP FileSystem
```

Calling `Path.of("/docs/info.txt")` on the Linux default provider **does not** automatically point inside the archive. To get the Path of a ZIP entry, obtain it from the **specific ZIP FileSystem instance**.

### 9.1. Opening an existing ZIP

An application can open a ZIP archive using `FileSystems` factories:

```java
Path archive = Path.of("data", "archive.zip");

try (FileSystem zipFs = FileSystems.newFileSystem(archive)) {
    Path entry = zipFs.getPath("/docs/info.txt");
    if (Files.exists(entry)) {
        String content = Files.readString(entry, StandardCharsets.UTF_8);
        System.out.println(content);
    }
}
```

This is a **snippet inside a method** with imports for `FileSystems`, `FileSystem`, `Path`, `Files`, and `StandardCharsets`, plus `IOException` handling. Code assumes the archive exists and the ZIP provider is available. Do not try to use the ZIP Path to read contents **after** `zipFs.close()`.

### 9.2. The ZIP provider is not a full POSIX filesystem

A ZIP file stores its own entries/paths and metadata. The `jdk.zipfs` provider has specific attributes and limitations; do not assume every `Files.setPosixFilePermissions` call, symbolic link, or atomic rename behaves like a native Linux filesystem. For operations relying on filesystem attribute views, check provider capabilities. If reading archives from untrusted sources, also cap entry size, entry count, extraction paths, and processing resources; valid Path syntax alone does not protect against zip-slip or zip-bombs.

## 10. Joining, Comparing, and Analyzing Paths from Different Providers

### 10.1. Do not arbitrarily mix Paths across providers

A `Path` created by the default provider and a `Path` created by the ZIP provider **do not share the same coordinate system**. Operations like `compareTo`, `relativize`, or certain forms of `resolve(Path)` may require Paths from the same provider; mixing them can cause `ClassCastException`, `IllegalArgumentException`, or implementation-specific behavior.

Per Javadoc, **`Path.compareTo(other)` must not be used across two different providers** and can throw `ClassCastException`. Do not use a Path comparator across multiple providers as if they formed a single global filename space.

```java
Path diskPath = Path.of("docs", "info.txt");
Path zipPath = zipFs.getPath("/docs/info.txt");

// Do not assume diskPath.compareTo(zipPath) is valid.
// Do not treat diskPath.equals(zipPath) as identical just because the filename matches.
```

This is an **illustrative snippet** requiring `FileSystem zipFs`. Also avoid relying on `path.toString()` as a unique key across two filesystems: both Paths could have identical text while pointing to completely different data sources. If you need a durable identifier, store the **scheme, filesystem identity/URI, and internal path** in a provider-supported format, accounting for filesystem lifecycle.

### 10.2. Comparing Path.equals and Files.isSameFile

`Path.equals(other)` compares Paths per provider rules, usually **without accessing the filesystem**. Two Paths with different strings pointing to the same file via symbolic links/hard links may not be equal.

`Files.isSameFile(a,b)` checks **file identity** via the filesystem per contract and can throw `IOException`. Providers may implement this check differently. Do not use `String.equalsIgnoreCase` on paths to simulate a case-insensitive filesystem; that ignores how the provider handles Unicode, volumes, and roots.

### 10.3. Files.copy and Files.move across providers

`Files.copy(source, target, options...)` supports copying Paths across different filesystems, yet **not** every metadata item, attribute, permission, or capability transfers intact; handle `IOException` and verify outcomes.

`Files.move(source, target, options...)` between two different filesystems may work via copy/delete per the API contract and **must not be assumed atomic**. If an application requires an atomic move, check the provider, file store, and `ATOMIC_MOVE`; `AtomicMoveNotSupportedException` may be thrown.

**Do not use `Path.resolve` to "turn" a ZIP Path into a disk Path**: `resolve` joins names, not contents. To extract an entry, read from the ZIP Path, validate the target location, and use `Files.copy` or appropriate streaming operations.

## 11. toFile, toUri, and Path.of(URI): Compatibility Boundaries

### 11.1. toFile is guaranteed only for the default provider

Per the `Path.toFile()` Javadoc, Paths belonging to the default provider can convert to `java.io.File`; Paths from other providers **may throw `UnsupportedOperationException`**. The ZIP demo in section 8 tested this directly.

Do not write:

```java
java.io.File file = zipEntry.toFile();
```

to access a ZIP entry as a `File`. That is an **illustrative anti-pattern** for a ZIP Path, not a recommendation. Instead, use `Files.newInputStream(zipEntry)`, `Files.readString(zipEntry, UTF_8)`, or NIO APIs accepting `Path`.

### 11.2. toUri is not always a `file:` URI

`Path.toUri()` produces a URI representing the Path per provider. For the default provider, it typically uses scheme `file`; for ZIP, it may use scheme `jar` with a combined archive/entry URI structure. Do not assume ZIP URI formatting is identical across all providers or round-trips across every version.

`Path.of(URI)` (since Java 11) requires a provider supporting the URI scheme and **the corresponding filesystem existing or being creatable per provider policy**. It can throw `FileSystemNotFoundException` if the ZIP filesystem has not been opened yet, or if the provider is not installed. Keep the filesystem open within the scope of needed operations.

### 11.3. String arguments do not replace FileSystem identity

`zipFs.getPath("/docs/a.txt")` and `Path.of("/docs/a.txt")` can have the same `toString()` on UNIX yet belong to different filesystems. Therefore, when designing APIs handling multiple providers, pass the original **`Path`** to NIO APIs, or pass `FileSystem` to construct Paths. Do not convert to String and then call `Path.of(string)`, because the latter **reverts to the default provider** and loses the original context.

## 12. normalize, toAbsolutePath, toRealPath: Three Distinct Levels

| Method | Operation | Requires file to exist? | Notes |
| --- | --- | --- | --- |
| `normalize()` | Strips redundant `.` and `name/..` pairs per lexical rules | **No** | Meaning can change when symbolic links exist |
| `toAbsolutePath()` | Creates an absolute path per provider/default directory | Usually **no** | Environment/provider dependent; special failures possible |
| `toRealPath()` | Gets real path of an existing file | **Yes** | Can follow symbolic links; can throw `IOException` |

Example:

```java
Path raw = Path.of("project", "assets", "..", "docs");
Path normalized = raw.normalize();
Path absolute = normalized.toAbsolutePath();

// Use only when the target file actually exists:
Path real = absolute.toRealPath();
```

This is an illustrative snippet; the final line **can throw IOException** when the path does not exist. All three operations follow provider semantics. Do not treat `normalize()` or `toAbsolutePath()` as security or real-accessibility checks.

**Symlink warning:** for example, `a/link/../target` may not be physically equivalent to `a/target` when `link` points to another directory. Lexical normalization prior to real-path inspection must align with business requirements and symbolic link policies.

## 13. Security and Cross-Platform Path Traversal

A path supplied by a user or partner may contain:

- `..` causing the result to escape the allowed directory.
- An absolute path overriding `base` during `resolve`.
- Drive-relative or root-relative syntax on Windows.
- `\` characters that UNIX parsers treat as ordinary characters yet Windows parsers treat as separators.
- UNC paths pointing to network shares instead of local directories.
- Symlinks redirecting a lexically "inside" path to an "outside" physical object.
- Characters, Unicode forms, or reserved names interpreted differently across providers.

An example with lexical checking (only **one defense layer**, not a filesystem sandbox against symlinks/races):

```java
static Path insideRootLexically(Path root, Path input) {
    if (input.isAbsolute()) {
        throw new IllegalArgumentException("Absolute paths not allowed");
    }
    Path allowed = root.toAbsolutePath().normalize();
    Path candidate = allowed.resolve(input).normalize();
    if (!candidate.startsWith(allowed)) {
        throw new IllegalArgumentException("Escapes allowed directory");
    }
    return candidate;
}
```

This is an **illustrative method** inside a class with `Path` imported. For applications allowing only a **single filename** (no subpaths), additionally verify that input has exactly one name element, is not `.`, `..`, drive syntax, or a root path on the target provider, and enforce an explicit filename policy.

**Critically important:** `startsWith` on `Path` is a **lexical check**; it does not resolve symbolic links, TOCTOU races, or mount changes. With untrusted data, you must evaluate OS permissions, symlink policies, real paths, safe operation mechanisms like `SecureDirectoryStream` (where supported by provider), and restrict access right at the root. Do not treat `normalize().startsWith(root)` as complete filesystem isolation.

### 13.1. Do not use String prefixes to check roots

`"/safe/data-other".startsWith("/safe/data")` is string-true, yet **is not** a child of `/safe/data`. `Path.startsWith(Path)` compares path components per provider, though it remains a lexical check and does not replace real permission checks.

### 13.2. Validate paths against the provider that will **actually be used**

If an application accepts filenames from a Windows machine and serves them on Linux, or extracts ZIPs onto Windows, validate **on the target system and real provider**. A name valid at the source can hold dangerous separators/semantics at the destination. Do not assume sanitizing with `replace("../", "")` handles `..\`, UNC, drive-relative paths, Unicode, or other normalization forms.

## 14. Provider Capabilities: Attributes, Links, Watch, Locks, and Atomicity

NIO APIs share the same signatures, yet providers can differ in capabilities:

| Feature | Default filesystem | ZIP/other providers |
| --- | --- | --- |
| Separators/roots | OS-dependent | Provider-dependent (ZIP typically `/`) |
| POSIX permissions | Common on UNIX, still filesystem-dependent | May be absent or use custom views |
| DOS attributes | Common on Windows | May be unsupported |
| Symbolic links | Depends on OS/volume/permissions | Not supported by default |
| WatchService | Usually available, with provider limits | May be unsupported or have different semantics |
| `toFile()` | Supported for default Paths | Usually not; may throw `UnsupportedOperationException` |
| `Files.move(..., ATOMIC_MOVE)` | Depends on file store/OS | Depends on provider; never assume atomic |
| Case sensitivity / Unicode | Depends on FS, volume, and configuration | Depends on provider/format |
| File locks and file metadata | Depends on filesystem | May be restricted |
| When data is persisted | Depends on OS and I/O calls | ZIP filesystem may flush archive updates on close |

To inspect supported attribute views:

```java
FileSystem fs = path.getFileSystem();
System.out.println(fs.supportedFileAttributeViews());
```

This is a snippet inside a method with `Path path` and `FileSystem` imported. The list depends on provider and machine, so **there is no fixed stdout**. Check API support and handle errors rather than turning one development machine's behavior into a permanent cross-system assumption.

A `FileSystem` opened via `FileSystems.newFileSystem(...)` generally needs timely closing, such as with **`try-with-resources`**. Do not return a Path from a closed ZIP filesystem and expect callers to keep reading normally.

## 15. Choosing Portable Designs for Real Applications

**Scenario A — Application stores files beneath a configured directory.** Use a server-configured root and `root.resolve("reports").resolve(name)` with a validated filename. Avoid string concatenation with hardcoded `C:\...` or `/home/...` when running across multiple OSes.

**Scenario B — Tool reads documents from ZIP archives.** Open the ZIP through an available FileSystem provider, create internal Paths via `zipFs.getPath(...)`, and call `Files` APIs on those Paths. Never call `zipEntry.toFile()`.

**Scenario C — Application handles both local files and virtual filesystems.** Your APIs should accept the appropriate `Path`/`FileSystem` and track scheme/provider; do not convert every Path to String and reconstruct via default `Path.of(...)`.

**Scenario D — System exchanges filenames between Windows and Linux.** Store **logical names or segments** under a clearly defined schema, validate them on the receiving side, and build Paths via the target provider. Never feed raw Windows path strings into a UNIX parser expecting drive semantics to survive.

**Scenario E — Need to sync or detect the same file.** Compare Paths per provider or use `Files.isSameFile` when real file identity on an existing filesystem is truly needed; do not rely on lowercasing/normalizing Strings.

**Scenario F — File creation/renaming must be atomic.** That is an I/O requirement, not an automatic property of `Path`. Research `Files.move`, `ATOMIC_MOVE`, file store/provider capabilities, and fallback plans when unsupported.

## 16. Practical Question Reference Table

| Question | Correct answer |
| --- | --- |
| Does `Path.of("a","b")` use the same separator on Windows and Linux? | No; the default provider decides. |
| Does `Path.of("C:\\work\\a.txt")` on Linux recognize drive C? | No, not like the Windows default provider. |
| Does `Path.of("a","b")` create a real file yet? | No, only a Path object. |
| Is `Path.of("x").isAbsolute()` identical on every OS? | Usually false for relative names; call the API on the real provider to be sure. |
| Is `Path.equals` always case-sensitive? | No; depends on provider/filesystem implementation. |
| Do `getFileName()` and `getRoot()` have identical semantics across providers? | Same API contract, yet root/name syntax varies by provider. |
| Is ZIP entry `/docs/a.txt` a file at the OS root? | No; it belongs to the ZIP FileSystem instance. |
| Does `Path.of("/docs/a.txt")` automatically point into an open ZIP? | No; the default factory does not switch providers. |
| Does `zipPath.toFile()` always work? | No; non-default providers can throw `UnsupportedOperationException`. |
| Should you call `compareTo` on Paths from different providers? | No; Javadoc forbids mixing, may throw `ClassCastException`. |
| Does `normalize()` resolve symlinks? | No; it is lexical normalization. |
| Can `toRealPath()` throw IOException? | Yes; requires existing file and filesystem access. |
| Does `Files.copy` across providers always preserve all metadata? | No; handle per provider capabilities and options. |
| Is `Files.move` always atomic? | No; depends on provider/file store. |

## 17. Common Mistakes When Porting Applications Across Platforms

**Mistake 1 — Hardcoding `"\\"` in all paths.** On UNIX, `\` can be part of a filename; use `Path.of(segments...)` or `resolve`.

**Mistake 2 — Assuming `"C:\\"` strings are absolute on every OS.** That is Windows syntax, not a universal path language.

**Mistake 3 — Confusing `C:docs\\a.txt` with `C:\\docs\\a.txt`.** The first is drive-relative, the second is drive-absolute under Windows rules.

**Mistake 4 — Assuming macOS is always case-insensitive.** Volumes can be formatted case-sensitive; name logic must reflect the actual FS.

**Mistake 5 — Using `path.toString()` as a global file identifier key.** Two providers can produce identical path Strings pointing to different data.

**Mistake 6 — Creating a Path from a ZIP path String via `Path.of(string)`.** That reverts to the default provider; use `zipFs.getPath(...)`.

**Mistake 7 — Calling `zipPath.toFile()`.** Non-default Paths are not guaranteed to convert to `java.io.File`.

**Mistake 8 — Using a ZIP Path after closing its FileSystem.** Keep the filesystem open until needed operations complete.

**Mistake 9 — Mixing Paths from two providers in `compareTo`/`relativize`.** Invalid or implementation-dependent; operate only when providers are compatible.

**Mistake 10 — Treating `normalize()` as traversal protection.** It resolves neither symlinks nor races and checks no permissions.

**Mistake 11 — Using `String.startsWith` for directory boundaries.** Can be fooled by similar name prefixes; check Path components and enforce safety at the I/O layer.

**Mistake 12 — Thinking a Path object implies the file exists.** `Path.of` does no I/O; verify via `Files` or real I/O operations.

**Mistake 13 — Assuming identical POSIX, DOS, and symbolic link attributes across providers.** Each provider has distinct capabilities.

**Mistake 14 — Assuming `Files.move` across filesystems is always atomic.** No; handle unsupported cases.

**Mistake 15 — Constructing URLs with FileSystem Path APIs.** URLs/URIs have their own encoding and rules, distinct from OS paths.

**Mistake 16 — Assuming every Java runtime includes `jdk.zipfs`.** Minimal custom runtimes may lack the module; verify target runtime components.

**Mistake 17 — Manually lowercasing Unicode filenames for comparison.** Can break on locales, normalization, and provider case policies; do not replace filesystem rules manually.

## 18. Code Review Checklist for Multi-Filesystem Java Code

1. **Identify where Paths are created:** `Path.of` (default provider), `FileSystem.getPath` (specific provider), or received from a library?
2. **Do not concatenate Strings with OS separators** unless a data format strictly requires it; use Path segments.
3. **Track provider scheme and filesystem identity** when handling Paths that may come from archives or alternate storage.
4. **Account for absolute vs relative, roots, UNC/drive-relative, and empty names** on the target system.
5. **Do not reconstruct Paths from `toString` via the default provider** if intending to preserve the original provider.
6. **Do not call `toFile` on non-default Paths**; prefer `Files` APIs.
7. **Do not rely on `Path.equals` to check same physical file**; use the appropriate API when needed.
8. **When comparing or resolving two Paths**, verify they belong to compatible providers or convert deliberately via a protocol.
9. **Check supported attribute views and capabilities** before using POSIX/DOS/watch/atomic operations.
10. **Manage FileSystem open lifecycles properly**; close opened provider filesystems when done.
11. **For untrusted input, validate names/segments against the target provider**, restricting absolute paths and traversal.
12. **Do not treat lexical normalization as a sandbox**; evaluate symlinks, races, permissions, and filesystem boundaries.
13. **Test on target OSes and real filesystem setups**: Windows/Linux/macOS, case sensitivity, filenames, Unicode, and UNC if applicable.
14. **Test the ZIP provider if the project requires it**: entry paths, read/write, close, unsupported `toFile`, and runtime modules.
15. **Match the JDK target**: `Path` from Java 7, `Path.of` from Java 11; Java 17+ examples require `jdk.zipfs`.

## 19. Self-Check Questions

**1.** Can the same string `"a\\b"` parse differently on Windows and Linux? — **Yes.** Windows usually treats `\` as a separator, while UNIX treats it as a filename character.

**2.** What is the advantage of `Path.of("a","b")`? — The default provider selects separator syntax automatically, avoiding manual string concatenation.

**3.** Is `Path.of("C:\\x")` on Linux a path on drive C? — **No**, because the Linux default provider has no Windows drives.

**4.** What is `FileSystems.getDefault().provider().getScheme()` normally? — **`file`**.

**5.** What scheme does `FileSystem zipFs` have with `jdk.zipfs`? — **`jar`**.

**6.** Why is `zipFs.getPath("/docs/a.txt")` not the same as `Path.of("/docs/a.txt")`? — Because they belong to **two different FileSystems/providers**.

**7.** Should you call `zipPath.toFile()`? — **No**, non-default providers typically throw `UnsupportedOperationException`.

**8.** Are macOS filenames always case-insensitive? — **No**, it depends on the volume/configuration.

**9.** Does `Path.equals` check file existence and follow symlinks? — **No**, it is a provider-level comparison. `Files.isSameFile` checks real file identity per contract.

**10.** Does `normalize()` access the filesystem? — **No**; it collapses lexical components.

**11.** How does `toRealPath()` differ from `toAbsolutePath()`? — `toRealPath` requires the file to exist and determines the real path under link policies, whereas `toAbsolutePath` mainly produces an absolute representation from the environment.

**12.** Can `Path.compareTo` be used with one ZIP Path and one default Path? — **No**; different providers can throw `ClassCastException`.

**13.** Once a ZIP FileSystem is closed, should an entry Path be kept for reading later? — **No**; keep the FileSystem scoped until reading finishes.

**14.** Can `Files.move` across two providers be assumed atomic? — **No**, check specific support and handle errors.

**15.** What is a portable filename? — A name/segment defined and validated to fit **every supported target system**, not a path String that happens to work on one machine.

**16.** Why are tests on real Windows/Linux still necessary despite using `Path`? — Because casing, Unicode, names, drives, symlinks, permissions, and filesystem capabilities still differ.

## Official Documentation Still Applicable

- [Java SE 17 — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): Path properties, provider dependence, `getRoot`, `resolve`, `normalize`, `toRealPath`, `toUri`, `toFile`, and `compareTo`.
- [Java SE 17 — FileSystem](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): creating Paths, separators, capabilities, and filesystem lifecycle.
- [Java SE 17 — FileSystems](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): default filesystem and factories for opening other filesystems.
- [Java SE 17 — FileSystemProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html): provider SPI, schemes, and I/O operations.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): I/O operations on Paths and cross-provider limits.
- [JDK 17 — jdk.zipfs](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.zipfs/module-summary.html): ZIP/JAR filesystem provider, `jar` URI scheme, `create` config, and file attribute views.
- [Java SE 17 — SecureDirectoryStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html): directory-handle-relative operations when supported by provider, useful for reducing race risks.

**Remember:** `Path` is not merely a "String with separators". Every Path belongs to **a FileSystem/provider**; Windows, Linux, macOS, and ZIP can differ in **roots, separators, case sensitivity, valid names, and features**. Construct paths using segments/`resolve` within the right provider, never convert Paths through `toString` and rebuild casually, distinguish lexical from real paths, and **verify capabilities and safety on the actual target systems**.
