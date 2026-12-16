# Avoiding Dependence on OS Separators and Path Conventions

A path can be written as a character string, yet how the operating system interprets that string depends on the file system and platform rules. Windows typically displays backslashes (`\`), whereas Linux and macOS typically display forward slashes (`/`). Beyond separators, platforms also differ in allowed name characters, letter case sensitivity, drives, root directories, and symbolic links.

If a Java application manually concatenates path strings or assumes every machine uses the same convention, data can be created in the wrong location, fail to open after deployment to another OS, or inadvertently escape the intended storage directory. The `java.nio.file.Path`, `Files`, and `FileSystem` APIs enable programs to work according to the rules of the active file system.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, data files, metadata, temporary files, and backups must be located consistently across deployment environments. Therefore, paths must be created and processed with provider-appropriate APIs; strings should only be used at configuration or display boundaries.

Examples using `Path.of(...)` require Java 11 or later. For Java 8 projects, `Path.of(...)` can be replaced with `Paths.get(...)`; the principles regarding `Path`, `resolve`, and providers remain the same.

## 1. Path Separators Vary by File System

A textual path typically contains directory components and a file name. On Windows, a path is usually displayed like `D:\app-data\records\record-42.bin`; on Linux or macOS, it is usually displayed like `/var/lib/example/records/record-42.bin`.

Java exposes the default file system's separator via `File.separator` or `FileSystems.getDefault().getSeparator()`:

```java
import java.io.File;
import java.nio.file.FileSystems;

System.out.println(File.separator);
System.out.println(FileSystems.getDefault().getSeparator());
```

On Windows, the result is typically `\`; on Unix-like systems, it is typically `/`. This value is helpful when interacting with legacy string-based APIs or displaying information using file system conventions. However, there is no need to insert separators manually when building a `Path`.

Avoid writing:

```java
String fileName = root + "\\records\\record-42.bin";
```

The snippet above assumes Windows. On Linux or macOS, `\` can be treated as an ordinary character inside a component name, causing the path to lack the intended structure.

## 2. Using Path.resolve Instead of String Concatenation

`Path` represents paths according to a `FileSystem`'s rules. Create separate components and use `resolve(...)` to combine them:

```java
import java.nio.file.Path;

Path root = Path.of("D:/app-data/example"); // Example absolute root on Windows
Path records = root.resolve("records");
Path record = records.resolve("record-42.bin");

System.out.println(record);
```

When running on Windows, the default provider displays the path using Windows conventions. On Linux or macOS, the root must be configured to a valid location for that platform, while the way components are joined stays the same:

```java
Path root = Path.of(configuredAbsoluteRoot);
Path record = root.resolve("records").resolve("record-42.bin");
```

`resolve` lets the API select the appropriate separator. It also makes the structure explicit: `root` is the root directory, `records` is a subdirectory, and `record-42.bin` is the file name.

When using `java.io.File` in legacy code, the parent-and-child constructor also combines path components, though `Path` is the recommended modern API for file system operations:

```java
import java.io.File;

File record = new File(new File("D:/app-data/example", "records"), "record-42.bin");
```

Do not mix creating `Path` instances with string-level slicing or separator replacement. For instance, `replace("\\", "/")` does not turn a Windows path into a valid path on every system; it merely swaps characters in a string without addressing drives, UNC paths, providers, or naming rules.

## 3. Path Belongs to a FileSystem Provider

`Path` is not an abstract string independent of any file system. Each `Path` belongs to a `FileSystem` and its corresponding provider. `Path.of(...)` creates paths on the JVM's default file system:

```java
Path defaultPath = Path.of("records", "record-42.bin");
System.out.println(defaultPath.getFileSystem().provider().getScheme());
```

The default file system typically uses the `file` scheme. However, Java also supports other providers, such as ZIP/JAR file systems. A path belonging to a ZIP file system must be created from that file system itself; do not arbitrarily combine it with a `Path` from the default file system.

Illustrative example with a ZIP file system:

```java
import java.net.URI;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.util.Map;

URI zipUri = URI.create("jar:file:/opt/app/archive.zip");
try (FileSystem zipFs = FileSystems.newFileSystem(zipUri, Map.of())) {
    Path entry = zipFs.getPath("records", "record-42.bin");
    System.out.println(entry);
}
```

`entry` belongs to `zipFs`; operations on it must use the corresponding provider, and the file system must remain open. This example requires the ZIP file to exist and the ZIP provider to be available at runtime. You cannot assume a `Path` inside a ZIP can be used directly like an ordinary file path.

When building a storage library, if an API accepts a `Path`, keep the provider consistent across combined paths. You can inspect the file system via `path.getFileSystem()` when the design needs to support providers beyond the default file system.

## 4. Relative Paths, Absolute Paths, and Root Directories

A relative path has no root; it requires a base to be interpreted. An absolute path has a root according to file system rules.

```java
Path relative = Path.of("records", "record-42.bin");
Path absolute = relative.toAbsolutePath();

System.out.println(relative.isAbsolute());
System.out.println(absolute.isAbsolute());
System.out.println(absolute.getRoot());
```

`toAbsolutePath()` relies on the default file system's context when the path is relative; it does not choose a stable storage root for the application. If the storage location must be independent of the working directory, obtain the root from a chosen absolute configuration and then `resolve` child components.

On Windows, pay attention to the difference between a rooted path and a drive-relative path. For example, `C:\data\records` is an absolute path rooted on drive C, whereas `C:data\records` is a relative path relative to the current directory of drive C. Do not infer an absolute path merely because a string begins with a drive letter and a colon; use `Path.isAbsolute()` and inspect the root per the provider.

Windows also supports UNC paths such as `\\server\share\folder\file.bin`, where the root can include the server name and share. Linux/macOS typically use `/` as the root. `Path.getRoot()` and `Path.getFileSystem()` indicate how the provider represents the root; do not manually split strings to extract drives or shares.

## 5. Using Path Operations for Their Intended Purpose

Common `Path` methods have distinct purposes:

| Method | Purpose | Limitations to remember |
|---|---|---|
| `resolve(other)` | Joins a component or child path | If `other` is an absolute path, the result can be `other` itself, no longer under the original root |
| `resolveSibling(other)` | Replaces the final component with another name in the same parent directory | Does not verify permissions or existence |
| `getFileName()` | Gets the final component of the path | Can return `null` for some roots |
| `getParent()` | Gets the parent directory | Can return `null` if there is no parent |
| `getRoot()` | Gets the root per provider | Representation varies across file systems |
| `normalize()` | Collapses `.` and `..` components syntactically | Does not access the file system, does not resolve symbolic links |
| `toAbsolutePath()` | Creates an absolute path | Relative paths are anchored to the provider's current context |
| `toRealPath()` | Resolves an existing path on the file system | Performs I/O, usually follows symbolic links, and can throw `IOException` |
| `relativize(other)` | Creates a relative path from one path to another | Can fail if the two paths do not share the same file system or compatible roots |

Example:

```java
Path root = Path.of("/var/lib/example");
Path file = root.resolve("records").resolve("record-42.bin");

System.out.println(file.getFileName()); // record-42.bin
System.out.println(file.getParent());   // /var/lib/example/records
System.out.println(file.normalize());
```

The root in the example above is for a Unix-like file system. When writing cross-platform code, obtain the absolute root from configuration rather than hard-coding `/var/lib/...` or `D:/...` in business logic.

### Preventing resolve from Unintentionally Accepting Absolute Paths

If `child` is an absolute path, `root.resolve(child)` can return `child`. Therefore, do not pass an arbitrary user-supplied string directly to `resolve` and assume the result always stays inside the root.

```java
static Path resolveFileName(Path root, String fileName) {
    if (root == null || !root.isAbsolute()) {
        throw new IllegalArgumentException("root must be an absolute path");
    }
    if (fileName == null || fileName.isBlank()) {
        throw new IllegalArgumentException("File name cannot be blank");
    }

    Path name = root.getFileSystem().getPath(fileName);
    if (name.isAbsolute() || name.getNameCount() != 1
            || name.getParent() != null || name.toString().isEmpty()
            || name.toString().equals(".") || name.toString().equals("..")) {
        throw new IllegalArgumentException("Only a single file name component is accepted");
    }

    Path normalizedRoot = root.normalize();
    Path candidate = normalizedRoot.resolve(name).normalize();
    if (!candidate.startsWith(normalizedRoot)) {
        throw new SecurityException("Path lies outside the root directory");
    }
    return candidate;
}
```

The snippet above illustrates syntactic control for a single file name. In a real system, `root` should be an initialized and verified absolute storage root; avoid calling `toAbsolutePath()` in multiple places and implicitly relying on the working directory. `Path`-level `startsWith` checks also do not handle symbolic links pointing outside the root, so control directory permissions and verify real paths where appropriate.

## 6. File Naming Conventions Differ Across Operating Systems

Even when separators are handled properly, file names can still be non-portable. Common differences include:

- Windows disallows certain characters in name components such as `<`, `>`, `:`, `"`, `/`, `\\`, `|`, `?`, `*`, and control characters.
- Windows has reserved device names such as `CON`, `PRN`, `AUX`, `NUL`, `COM1` through `COM9`, and `LPT1` through `LPT9`; these names can remain reserved when an extension is added, e.g., `CON.txt`.
- Windows is typically case-insensitive in common default configurations, whereas many Unix-like file systems are case-sensitive. However, case sensitivity is a property of the file system and volume configuration, and should not be assumed strictly from OS name alone.
- Windows typically does not accept trailing dots or spaces in name components. Some file systems have differing name or path length limits.
- Unicode normalization rules and name comparison behavior can differ. Two visually identical Unicode strings can be represented by different code point sequences.

Consequently, do not use raw user-entered names directly as file names if a store must be portable across operating systems. Two common approaches are:

1. Use internal IDs with a restricted character set for file names; store the original display name in metadata.
2. If business requirements dictate that file names reflect user names, define a normalization rule and reject invalid names; do not arbitrarily rename without preserving a mapping.

Example creating a safe file name from an ID:

```java
import java.nio.file.Path;
import java.util.Locale;
import java.util.Set;

static String portableRecordFileName(String id) {
    if (id == null || !id.matches("[A-Za-z0-9][A-Za-z0-9_-]{0,63}")) {
        throw new IllegalArgumentException("ID may only contain ASCII letters, digits, _ or -");
    }

    String upper = id.toUpperCase(Locale.ROOT);
    Set<String> reserved = Set.of("CON", "PRN", "AUX", "NUL");
    if (reserved.contains(upper) || upper.matches("COM[1-9]")
            || upper.matches("LPT[1-9]")) {
        throw new IllegalArgumentException("ID collides with a Windows reserved device name");
    }

    return id + ".bin";
}

static Path recordPath(Path root, String id) {
    return root.resolve("records").resolve(portableRecordFileName(id));
}
```

This is a narrow naming convention that is easy to move across common file systems; it is not an exhaustive list of every file system's limits. If IDs are auto-generated as UUIDs, the UUID string can be used as the file name while user-chosen labels are stored in metadata.

## 7. Unicode Normalization and Name Comparison

Unicode allows a character to be represented by multiple visually equivalent code point sequences. For example, an accented letter can be encoded as a precomposed character or a base character combined with a diacritic mark. Some file systems normalize names according to their own rules; others preserve strings verbatim.

If an application uses display names as business keys, define a normalization rule at the application layer—such as NFC—and apply the same rule when creating, looking up, and comparing:

```java
import java.text.Normalizer;

static String canonicalDisplayName(String value) {
    return Normalizer.normalize(value, Normalizer.Form.NFC);
}
```

NFC unifies Unicode representations at the application layer, though it does not guarantee every file system will treat all normalized names identically. If case-insensitive lookups are needed, specify letter-case normalization rules separately and check for conflicts. Do not rely solely on `String.equalsIgnoreCase()` to fully emulate file system naming rules.

A safe design separates three values: a stable internal ID, the original display name, and a normalized search key. Physical file names are generated from the ID; display names are kept in metadata; search keys apply application rules to prevent creating two duplicate logical records.

## 8. Distinguishing Path from URI and URL

`Path` is a path belonging to a file system provider. `URI` is a resource identifier following URI syntax; `URL` describes a resource address that can be opened over a protocol. They are not directly interchangeable.

To convert a `Path` from the default file system to a URI:

```java
import java.net.URI;
import java.nio.file.Path;

Path path = Path.of("data", "records", "record 42.bin").toAbsolutePath();
URI uri = path.toUri();
System.out.println(uri);
```

`toUri()` creates a URI with an appropriate scheme, usually `file`, and escapes characters according to URI syntax. When you have a `file` URI compatible with an installed provider, `Path.of(uri)` converts it back:

```java
Path restored = Path.of(uri);
```

Do not manually replace spaces with `%20`, replace `\\` with `/`, or treat download URLs as local paths. If a configuration contains a URI, inspect its scheme and select the appropriate provider. `Path.of(URI)` can throw an error if no installed provider supports that scheme or the URI is invalid for the provider.

## 9. Separating OS Rules from Storage Logic

A storage class should accept a configured `Path` rather than building OS-specific path strings itself. Example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class RecordStore {
    private final Path recordsDirectory;

    RecordStore(Path storageRoot) throws IOException {
        if (!storageRoot.isAbsolute()) {
            throw new IllegalArgumentException("storageRoot must be absolute");
        }
        this.recordsDirectory = storageRoot.normalize().resolve("records");
        Files.createDirectories(recordsDirectory);
    }

    Path pathFor(String recordId) {
        return recordsDirectory.resolve(portableRecordFileName(recordId));
    }
}
```

In this example, `portableRecordFileName` is the ID-validation helper from the earlier section. `RecordStore` does not need to know whether the separator is `\\` or `/`; `Path`'s provider handles that. The bootstrap layer is responsible for choosing the right storage root for Windows, macOS, Linux, or server/container environments.

Avoid calling `File.separator` inside every repository to concatenate strings. When displaying paths, use `path.toString()`; when persisting portable configuration, store explicit configuration rules and avoid assuming a display string will be interpreted identically across every provider.

## 10. Testing Portability

A program running on a developer machine does not prove paths will work in deployment environments. Test against target providers and file systems.

Cases to test:

1. Creating directories and files via `Path.resolve(...)` on Windows, Linux, and macOS if the product supports those platforms.
2. File names with spaces, Vietnamese diacritics, combining Unicode, dots, and extensions.
3. Names with Windows-forbidden characters or reserved device names.
4. Two names differing only in letter case on both case-sensitive and case-insensitive file systems.
5. Relative paths, absolute paths, file system roots, and UNC paths if Windows network shares must be supported.
6. Paths on different drives when calling `relativize(...)`.
7. Symbolic links inside the data directory and paths containing `..`.
8. Temporary files, renames, and `ATOMIC_MOVE` on actual deployment file systems.
9. Non-default providers if the library supports ZIP or custom providers.

In unit tests, use JUnit's `@TempDir` to provide temporary directories and construct paths with the API. Do not compare `Path.toString()` strings against a fixed separator; compare `Path` objects or test read/write behavior instead. If the product supports multiple operating systems, run CI tests on each target OS.

## 11. Common Mistakes

| Error-prone practice | Issue | Resolution |
|---|---|---|
| Concatenating `root + "\\records\\x.bin"` | Assumes Windows separator | Use `root.resolve("records").resolve(name)` |
| Concatenating `root + "/records/" + name` | Assumes slashes are interpreted identically by all providers | Use `Path` and `resolve` |
| Using `File.separator` to build all paths | Separators do not address roots, providers, or valid names | Let `Path` perform path joining |
| Replacing `\\` with `/` for cross-platform support | Fails to handle drives, UNC paths, and provider semantics | Parse config per platform and build `Path` with the right provider |
| Assuming `C:data` is absolute | It is drive-relative on Windows | Check `isAbsolute()` and root |
| Using raw usernames directly as file names | Can contain forbidden chars, reserved names, or case collisions | Use safe IDs and store display names in metadata |
| Using `normalize()` to block symlinks | `normalize()` only processes syntax | Verify real paths and control directory permissions |
| Comparing paths as strings | Different separators or formatting can break comparisons | Use appropriate `Path` APIs and `Files.isSameFile()` to check same object |
| Using default `Path` with a ZIP file system | The two paths belong to different providers | Create and manipulate paths from the same `FileSystem` |

## 12. Design Checklist

- [ ] Use `Path` instead of string concatenation to construct paths.
- [ ] Use `resolve(...)` to join directories and file names.
- [ ] Do not assume Windows, Linux, or macOS separators.
- [ ] Use `File.separator` or `FileSystem.getSeparator()` only when displaying or interfacing with legacy string APIs.
- [ ] Select an absolute storage root from stable configuration.
- [ ] Check `isAbsolute()`, `getRoot()`, and provider when handling varied roots.
- [ ] Do not treat `normalize()` as file system resolution or symbolic link protection.
- [ ] Do not pass arbitrary absolute paths into `resolve` when confining under a root.
- [ ] Use file IDs with a portable character set; store display names separately in metadata.
- [ ] Define rules for Unicode, letter case, and reserved names.
- [ ] Distinguish `Path`, `URI`, and `URL`.
- [ ] Test on all operating systems and providers the application supports.

## 13. Self-Check

1. Why is `root.resolve("records").resolve("record.bin")` safer and easier to maintain than manual separator string concatenation?
2. What information do `File.separator` and `FileSystems.getDefault().getSeparator()` provide?
3. Why should a `Path` belonging to a ZIP file system not be joined with a `Path` belonging to the default file system?
4. On Windows, what is the difference between `C:\data\file.bin` and `C:data\file.bin`?
5. Why might a user-entered file name work on Linux yet fail on Windows?
6. How does `normalize()` differ from `toRealPath()`?
7. When should a `Path` be converted to a URI, and why should you not manually replace separators to do so?

For persistent storage across multiple operating systems, applications must treat paths as objects governed by file system rules rather than manually concatenated strings. `Path.resolve()` handles component structure; providers handle separators and roots; portable naming rules prevent issues when moving data; and cross-platform testing verifies real behavior. Separating these rules from business logic lets a data store be opened and managed consistently across diverse deployment environments.
