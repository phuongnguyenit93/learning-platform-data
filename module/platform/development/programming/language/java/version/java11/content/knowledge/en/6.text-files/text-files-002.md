# Relative Paths, Absolute Paths, and File System Providers in Java 11+

## 1. Why Must You Understand Paths Properly When Working with Text Files?

When a program reads or writes a file, the string `"notes.txt"` is not enough to determine where the file is located: the result also depends on the **file system**, the **working directory**, and how the path is interpreted. Java NIO.2 represents paths with `java.nio.file.Path`, providing operations such as `resolve`, `normalize`, `toAbsolutePath`, and `toRealPath`.

Three core concepts:

- **Relative path:** Does not have a complete root; must be combined with a base location to locate the file.
- **Absolute path:** Has a root according to the rules of the corresponding file system. It describes a location without needing to append a base path, but **does not guarantee the file exists**.
- **File System Provider:** The component that provides how Java creates, understands, and operates on a file system. For example, the default file system typically uses the `file` scheme; the ZIP/JAR provider has the `jar` scheme and allows viewing the contents of a ZIP/JAR file as a directory tree.

In Java 11, prefer `Path.of(...)` to create paths on the default file system, and `Files` to perform I/O. These APIs remain maintained in modern Java versions; there is no need to manually concatenate entire paths with strings.

## 2. Distinguishing Relative and Absolute Paths

Example on a Unix-like system:

~~~text
Relative:  docs/readme.txt
Absolute: /home/app/project/docs/readme.txt
~~~

Example on a Windows system:

~~~text
Relative:  docs\readme.txt
Absolute: C:\work\project\docs\readme.txt
~~~

The two absolute paths above are only **syntax examples**, not paths guaranteed to exist on your machine. Rules for distinguishing roots, separators, drives, network paths, and case sensitivity depend on the file-system provider and platform. On Windows there are also forms like `C:notes.txt` that are drive-relative; **do not infer absoluteness merely by seeing `:` or `/`**.

Use the API to check:

~~~java
Path relative = Path.of("docs", "readme.txt");
System.out.println(relative.isAbsolute());  // false on a typical default FS

Path absolute = relative.toAbsolutePath();
System.out.println(absolute.isAbsolute());  // true
~~~

This is an **illustrative snippet** and must be placed inside a Java class/method with `import java.nio.file.Path` to run standalone.

### The working directory is not the source code directory

With `Path.of("docs", "readme.txt")`, Java interprets the relative path in the context of the **default file system and the running process**. In common situations, it relates to the working directory (`user.dir`), where the program was launched.

~~~java
System.out.println(System.getProperty("user.dir"));
Path file = Path.of("docs", "readme.txt");
System.out.println(file.toAbsolutePath());
~~~

The result depends on the host machine, IDE configuration, terminal, container, or service. A relative directory **is not implicitly the directory containing the `.java`, `.class`, or `.jar` file**. Running the same program from two different working directories can make it look for two different files.

**A controllable design:** Receive a `Path baseDir` from configuration or program arguments and compute `baseDir.resolve("docs").resolve("readme.txt")`. When building a library, accepting a `Path` from the caller preserves the exact file system the caller is using, instead of silently calling `Path.of(String)` and defaulting to the host machine's file system.

## 3. `Path` Operations to Master

| API | Meaning | Accesses the real file? |
| --- | --- | --- |
| `Path.of("docs", "readme.txt")` | Creates a `Path` on the default file system (Java 11+) | No |
| `path.isAbsolute()` | Checks whether the path has a complete root according to the provider | No |
| `base.resolve(child)` | Appends a child path onto a base path | No |
| `base.relativize(target)` | Computes a path from base to target (if compatible) | No |
| `path.normalize()` | Removes redundant `.`/`..` components according to path rules | No |
| `path.toAbsolutePath()` | Converts to an absolute path according to the file system | Usually does not check file existence |
| `path.toRealPath()` | Finds the real path of an **existing file** | Yes; can throw `IOException` |
| `path.getFileSystem()` | Returns the `FileSystem` that created the `Path` | No |
| `path.toUri()` | Represents the address as a provider-defined URI | Provider-dependent |

### `resolve`: combining a path with a base location

~~~java
Path base = Path.of("workspace");
Path file = base.resolve(Path.of("docs", "notes.txt"));
// Logical path: workspace/docs/notes.txt (separator depends on OS)
~~~

If the argument passed to `resolve` **is an absolute path**, the API may return that absolute path itself, ignoring `base`; therefore, never use `resolve` as a guarantee that the result always stays under `base`. You must validate and handle inputs according to file access policy.

### `normalize`: lexical transformation, not a live state check

~~~java
Path path = Path.of("docs", "..", "docs", ".", "notes.txt");
Path normalized = path.normalize();
// Logical path: docs/notes.txt
~~~

`normalize()` removes redundant segments **syntactically**, does not access disk, does not confirm existence, does not "fix" symbolic links, and does not verify access permissions. If `docs` or an intermediate directory is a symbolic link, dropping `..` can lead to a different location than how the real file system interprets the original path.

Do not confuse `Path.normalize()` with **Unicode normalization of file contents** (for example `java.text.Normalizer`). One operates on **path structure**, while the other operates on **text strings**.

### How do `toAbsolutePath` and `toRealPath` differ?

~~~java
Path candidate = Path.of("docs", "notes.txt");
Path absolute = candidate.toAbsolutePath();  // Existence not required.
Path real = candidate.toRealPath();          // Must exist; may throw IOException.
~~~

The snippet above is **illustrative code**: to run without error on `toRealPath()`, you must create the file first or point to a file that actually exists.

- `toAbsolutePath()` converts the path to an absolute form, usually based on the default file system's working directory. It **does not guarantee** that a file exists at that location.
- `toRealPath()` requires accessing the file system, normalizes the real path, and by default **follows symbolic links** to determine the final target; it can report `NoSuchFileException`, `AccessDeniedException`, or another `IOException`.
- If you call `toRealPath(LinkOption.NOFOLLOW_LINKS)`, Java is instructed **not to follow symbolic links** when determining the real path. Exact semantics still depend on the provider; this is not an automatic solution to all symlink-related risks.
- `Path.equals` compares path objects according to provider rules; two differently written paths may still point to the same file. When the file actually exists and you need to check real identity, consider `Files.isSameFile(a, b)` and handle `IOException`.

### `relativize`: deriving a path from one location to another

~~~java
Path base = Path.of("workspace", "docs");
Path target = Path.of("workspace", "images", "logo.png");
Path rel = base.relativize(target);
// Component-wise result: ../images/logo.png
~~~

`relativize` is a path computation and does not require the file to exist. It requires two `Path` objects compatible in provider and root type. You cannot arbitrarily invoke it between a relative path and an absolute path, or between the default file system and a ZIP file system; incompatible cases can throw `IllegalArgumentException` or a corresponding provider error.

## 4. File System Provider: Which File System Does a Path Belong To?

In Java NIO.2:

~~~text
FileSystemProvider (implements file system operations)
        |
        v
FileSystem (specific file system, with its own lifecycle)
        |
        v
Path (address within that file system)
        |
        v
Files.readString / writeString / copy / move / ...
        |
        v
Provider executes the appropriate operation
~~~

Important classes/types:

- `java.nio.file.spi.FileSystemProvider`: the SPI (*Service Provider Interface*) class representing how a file system is accessed, identified by a **URI scheme** such as `file` or `jar`.
- `java.nio.file.FileSystem`: a path namespace with roots, separators, attributes, read/write support, and a lifecycle; one provider can supply one or more `FileSystem` instances.
- `java.nio.file.Path`: a path object created by a `FileSystem`; `path.getFileSystem().provider()` identifies the corresponding provider.
- `java.nio.file.Files`: high-level I/O operations. Many operations are delegated to the `Path`'s provider. Providers may have their own restrictions on supported attributes or operations.

Examples of two useful schemes:

| Provider/file system | Common scheme | How to create a `Path` | Purpose |
| --- | --- | --- | --- |
| Operating system's default provider | `file` | `Path.of("docs", "notes.txt")` or `FileSystems.getDefault().getPath(...)` | Directories/files on the OS disk |
| JDK's ZIP/JAR file system (`jdk.zipfs` module) | `jar` | Open a `FileSystem` via `FileSystems.newFileSystem(...)`, then `zipfs.getPath("/docs/notes.txt")` | Read/write ZIP/JAR contents via the `Files` API |

**A path like `/docs/notes.txt` inside a ZIP belongs to the ZIP file system, not the `/docs` root on disk.** Two `Path` instances can have similar display names yet belong to different file namespaces. Always keep the right `FileSystem` when operating on files.

For library code that needs to work across multiple providers, accept an input `Path` and use `basePath.resolve("child")` or `basePath.getFileSystem().getPath(...)`. This preserves the provider context. `Path.of(String)` uses the default provider and **does not** automatically jump into an open ZIP file system.

Do not arbitrarily convert every `Path` to `java.io.File`: `Path.toFile()` is suitable for the default provider, but may **not be supported** by providers such as ZIP/JAR.

## 5. Standalone Runnable Example: Reading/Writing UTF-8 Across Two Providers

The following example creates a temporary directory, writes a text file on the default file system, creates a ZIP file system using the `jar` provider, reads back data from both, and then cleans up the exact temporary files it created.

**Requirements:** JDK 11 or later, with the `jdk.zipfs` module (normally included in a full JDK; a runtime built with `jlink` might omit this module). The temporary file system must permit creating, reading, and deleting files.

Create the file **PathProviderLesson.java**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class PathProviderLesson {
    public static void main(String[] args) throws IOException {
        Path relative = Path.of("docs", "..", "docs", "note.txt");
        System.out.println("relative=" + !relative.isAbsolute());
        System.out.println("normalized=" +
                relative.normalize().equals(Path.of("docs", "note.txt")));

        Path root = Files.createTempDirectory("path-provider-demo-");
        try {
            Path note = root.resolve(relative.normalize());
            Files.createDirectories(note.getParent());
            Files.writeString(note, "Xin chào Java 11", StandardCharsets.UTF_8);

            System.out.println("absolute=" + note.toAbsolutePath().isAbsolute());
            System.out.println("fileScheme=" +
                    note.getFileSystem().provider().getScheme());
            System.out.println("realSame=" +
                    Files.isSameFile(note, note.toRealPath()));
            System.out.println("readMatch=" +
                    Files.readString(note, StandardCharsets.UTF_8)
                            .equals("Xin chào Java 11"));

            Path archive = root.resolve("notes.zip");
            URI jarUri = URI.create("jar:" + archive.toUri());
            try (FileSystem zipfs = FileSystems.newFileSystem(
                    jarUri, Map.of("create", "true"))) {
                Path inZip = zipfs.getPath("/docs/note.txt");
                Files.createDirectories(inZip.getParent());
                Files.writeString(inZip, "Trong ZIP", StandardCharsets.UTF_8);
                System.out.println("zipScheme=" +
                        inZip.getFileSystem().provider().getScheme());
                System.out.println("zipReadMatch=" +
                        Files.readString(inZip, StandardCharsets.UTF_8)
                                .equals("Trong ZIP"));
                System.out.println("differentFS=" +
                        !note.getFileSystem().equals(inZip.getFileSystem()));
                System.out.println("zipAbsolute=" + inZip.isAbsolute());
            }
        } finally {
            Files.deleteIfExists(root.resolve("notes.zip"));
            Files.deleteIfExists(root.resolve("docs").resolve("note.txt"));
            Files.deleteIfExists(root.resolve("docs"));
            Files.deleteIfExists(root);
        }
    }
}
~~~

Compile with a JDK supporting Java 11, then run:

~~~bash
javac --release 11 PathProviderLesson.java
java PathProviderLesson
~~~

**Exact stdout when the conditions above are met:**

~~~text
relative=true
normalized=true
absolute=true
fileScheme=file
realSame=true
readMatch=true
zipScheme=jar
zipReadMatch=true
differentFS=true
zipAbsolute=true
~~~

The code above has been verified with a modern JDK using the `--release 11` compiler option. The output only prints boolean checks and URI schemes, not the temporary directory path (which varies by machine).

**Key points to note in the example:**

1. `relative` has no root; `relative.normalize()` removes the `docs/..` segment and yields the name `docs/note.txt`. This method does not access disk.
2. `Files.createTempDirectory(...)` allocates a temporary working directory on the default file system; using `root.resolve(...)` provides an explicit path and avoids depending on the launch directory for the written file.
3. `Files.createDirectories(note.getParent())` creates the required parent directories; if a directory already exists, the API remains safe to use per its contract.
4. `Files.writeString(..., StandardCharsets.UTF_8)` and `Files.readString(..., StandardCharsets.UTF_8)` write/read text explicitly with UTF-8; you should not rely on the default charset when the data contract requires UTF-8.
5. `note.toRealPath()` succeeds because the file has already been created. `Files.isSameFile(...)` confirms that the two paths in the example point to the same file.
6. `URI.create("jar:" + archive.toUri())` creates a URI for the ZIP provider; `Map.of("create", "true")` requests creating a new ZIP. This ZIP URI syntax and option belong to `jdk.zipfs`.
7. `zipfs.getPath("/docs/note.txt")` creates a path **inside the ZIP**. `Files.writeString` and `readString` still work thanks to the ZIP provider.
8. `try (FileSystem zipfs = ...)` ensures the ZIP file system is closed. Closing frees resources and completes operations the provider needs to perform on the archive.
9. The `finally` block deletes the temporary file names created by the example; in real applications, manage cleanup and error handling according to system requirements, and do not arbitrarily delete user data.

**Overwrite warning:** `Files.writeString(path, text, charset)` creates the file by default if it does not exist, and if it already exists, **opens it to overwrite/truncate its contents**. When existing data must be preserved, choose appropriate `OpenOption` values (for example `StandardOpenOption.CREATE_NEW` to reject if the file already exists), and design error-safe and concurrency-safe writing mechanisms.

## 6. How Do Paths, URIs, and Providers Differ?

- **Path (`Path`):** a Java object interpreted according to a specific file system, which can be relative or absolute.
- **URI (`java.net.URI`):** an address with a scheme, such as `file:///...` or `jar:file:///...!/docs/note.txt`; a URI string is not ordinary OS path syntax.
- **Provider:** the component that binds a scheme to how file systems are created and how operations on `Path` are performed.

With the default provider, Java supports:

~~~java
Path p = Path.of("docs", "notes.txt");
URI uri = p.toUri();
Path q = Path.of(uri);
~~~

This is an illustrative snippet (requires `import java.net.URI;` and `import java.nio.file.Path;`). `p` can be relative while the URI is typically absolute; `q` can therefore be an absolute path. Do not assume `p.equals(q)` will be `true`.

For `jar:...` URIs, the corresponding provider generally requires an **open ZIP file system** before creating a path to an entry. If no file system is open or the provider is not installed, `Path.of(uri)` may throw `FileSystemNotFoundException`; open operations may report a missing provider or unsupported options. For custom file systems, URI structure and operational rules are **provider-specific**.

## 7. Common Errors, How to Identify and Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `NoSuchFileException` | Path joined with wrong base, file does not exist | Log the resolved path, check working directory and inputs |
| `AccessDeniedException` | Insufficient process permissions | Check file/directory permissions and runtime environment |
| `Path.of("notes.txt")` works in IDE but fails as a service | Different working directories | Pass `baseDir` from configuration; `resolve` against `baseDir` |
| `toAbsolutePath()` returns a path but reading still fails | Absolute does not guarantee existence or permissions | Use `Files` to access and handle `IOException` |
| `normalize()` does not "fix" the real file | It is a syntactic transformation, performing no I/O | Use `normalize` only for name operations; use `toRealPath` when checking existing files |
| `zipfs.getPath(...)` mistaken for a host machine path | The `Path` belongs to the ZIP provider | Keep paths within their proper file system |
| `Path.of(String)` points outside the ZIP | `Path.of(String)` uses the default file system | Use `zipfs.getPath(...)` or `pathInsideZip.resolve(...)` |
| `ProviderNotFoundException` / `FileSystemNotFoundException` | Corresponding provider not installed/opened | Check `jdk.zipfs` or runtime, open the file system first |
| Cannot delete or modify a ZIP file while in use | ZIP file system still open or file handle held | Use try-with-resources to close the ZIP file system and manage streams/resources |
| `ProviderMismatchException` or error on `relativize` | Using `Path`s from different providers or incompatible paths | Do not mix file systems; transfer data via `Files` if copying is intended |

Specific error messages and permission mechanisms vary by operating system and provider; do not rely on a single error string to deduce an absolute cause.

## 8. Avoiding Path Traversal and Understanding Symbolic Links Properly

If a child path comes from a user, never assume that:

~~~java
Path requested = base.resolve(userInput).normalize();
~~~

will always stay under `base`. Inputs like `../private.txt` or an absolute path can escape the intended location. Moreover, a **symlink** can lead outside even when the path string looks like it remains inside `base`.

For **existing files**, the following two-step check can be illustrated, where `base` is an existing directory and `userInput` is the input:

~~~java
Path rootReal = base.toRealPath();
Path requested = rootReal.resolve(userInput).normalize();

if (!requested.startsWith(rootReal)) {
    throw new IllegalArgumentException("path outside base");
}

Path actual = requested.toRealPath(); // Checks existence; follows symlinks.
if (!actual.startsWith(rootReal)) {
    throw new IllegalArgumentException("symlink outside base");
}
~~~

This is only **illustrative code showing how to detect directory-escape cases at check time**. It is **not enough to guarantee safety when another process modifies symbolic links/directories concurrently** (*time-of-check/time-of-use* risk). For real I/O driven by untrusted paths, the design must restrict OS permissions, drop process privileges, apply appropriate file-opening mechanisms, and consider `SecureDirectoryStream` where supported by the provider. For **files about to be newly created**, `toRealPath()` on a non-existent file will fail, requiring a different strategy handling the parent directory and race conditions.

**Do not compare paths by string prefix** such as `requested.toString().startsWith(base.toString())`: `/data/users` is also a string prefix of `/data/users2`. When you need to compare path structure, use `Path.startsWith(Path)` on the same file system, and still address symlinks/races according to security requirements.

## 9. Practical Scenario When Reading a Text File

Suppose a program must read `config/settings.txt` inside a directory managed by the application. Avoid writing:

~~~java
String text = Files.readString(Path.of("config/settings.txt"));
~~~

if you do not know the process's working directory at runtime. Replace it with an explicit root:

~~~java
Path appDataRoot = Path.of("/path/to/app-data"); // Must be configured per OS.
Path file = appDataRoot.resolve("config").resolve("settings.txt");
String text = Files.readString(file, StandardCharsets.UTF_8);
~~~

This is an **illustrative pattern**, not a standalone program. `/path/to/app-data` is an example path placeholder; in a real application, you must pass the directory path from configuration and verify access permissions. On Windows, replace the root with a valid Windows path.

If you only need to read a classpath resource packaged inside a JAR, `Path.of("...")` on the host machine does not mean an entry inside the JAR; use the class loader's resource reading mechanism (`getResourceAsStream`) when appropriate. Reading a ZIP file system via `jdk.zipfs` is an option when you need to treat an archive as a file system, not a requirement for every read of packaged resources.

A text file reading workflow can proceed in order: receive an explicit `baseDir` → construct a `Path` with the right provider → validate input/restrict access if needed → read with `Files.readString(..., UTF_8)` → handle I/O errors → close any manually opened resources. For large files, do not use `readString` to load the whole file into RAM unnecessarily; use a streaming reader (`Files.newBufferedReader`) or an appropriate processing stream.

## 10. Knowledge Checklist to Remember

1. **A `Path` is an address within a specific `FileSystem`**, not merely a character string.
2. **Relative** paths need a base to determine location; **absolute** paths have a full root but do not prove existence.
3. With Java 11+, `Path.of(...)` creates a path on the default file system; to keep another provider's context, use `fileSystem.getPath(...)` or `existingPath.resolve(...)`.
4. `resolve` joins paths, `relativize` computes a relative path, and `normalize` processes lexical structure.
5. `toAbsolutePath` does not check existence; `toRealPath` accesses the file system and usually follows symlinks by default.
6. `path.getFileSystem().provider().getScheme()` identifies the provider (for example `file` and `jar`).
7. `Files.readString/writeString` support UTF-8 text; pay attention to overwrite policy, I/O errors, and large files.
8. Paths inside a ZIP/JAR do not belong to the default file system; `jdk.zipfs` is needed when using the ZIP provider.
9. Do not rely on `normalize` or `startsWith` alone as a trustworthy anti-path-traversal measure under symlink/race conditions.
10. Configure base directories explicitly, handle separators via `Path`, and close `FileSystem`/streams properly over their lifecycle.

**Conclusion:** In Java 11 and current Java versions, model file locations with `Path`, distinguish syntactic operations from existence checks, and preserve the path's file-system provider when reading/writing text. Doing so makes programs clearer about file locations, supports both the default file system and specialized providers, and reduces errors caused by working directories or arbitrary path conversions.

## Current Official Documentation

- [Oracle Java SE 25 — `Path`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html): `Path.of`, `resolve`, `normalize`, `toAbsolutePath`, `toRealPath`, `getFileSystem`.
- [Oracle Java SE 25 — `Files`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): read/write/copy/move operations, I/O handling.
- [Oracle Java SE 25 — `FileSystems`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileSystems.html): default file system, loading providers, and creating a `FileSystem`.
- [Oracle Java SE 25 — `FileSystemProvider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html): SPI role and the `file` scheme.
- [Oracle Java SE 25 — `jdk.zipfs` module](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.zipfs/module-summary.html): ZIP/JAR file system and the `jar` scheme.

All examples use still-supported APIs, preferring `Path.of` (Java 11+) and current NIO.2 features; no legacy technology or removed APIs are required.