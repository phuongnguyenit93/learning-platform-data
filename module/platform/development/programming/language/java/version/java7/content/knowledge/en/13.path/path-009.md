# Interoperating with File at Library Boundaries: Safely Bridging Path and java.io.File

**Topic:** Java 7 — Path  
**Lesson:** Interoperating with File at library boundaries  
**Practice environment:** Java 17+; principles involving `java.nio.file.Path`, `java.io.File`, `Files`, `URI`, and filesystem providers remain applicable in modern Java.

## 1. Problem: New Code Uses Path, While Libraries Still Accept File

In a modern Java application, most file processing should be designed around `java.nio.file.Path` and `java.nio.file.Files`: they separate location description from I/O operations, work with providers, and provide read/write, copy, move, and attribute methods with clear exceptions.

Yet many libraries, including current JDK APIs, still have signatures accepting `java.io.File`:

- `javax.imageio.ImageIO.read(File)` and `ImageIO.write(..., File)`.
- `java.util.zip.ZipFile(File)`.
- `new FileInputStream(File)` or `new FileOutputStream(File)`.
- `ProcessBuilder.directory(File)`.
- SDKs, plugins, document/image processing libraries, and build tools with APIs accepting `File` per their contracts.

**`File` is not a removed or unusable type.** "Preferring `Path`" in new code does not mean rewriting every external library API.

The key questions are: **how to convert representations at the boundary, when the conversion is valid, and who owns the lifecycle and safety of the resource?**

A maintainable design typically looks like:

```text
Input/Domain/Application                 Adapter                 Library
Path, Files, metadata, validation --> path.toFile() --> API accepting File
                                  <-- file.toPath() <-- API returning File

Note: converting to File works only for Paths belonging to the default filesystem.
```

Keep `Path` in the application core and convert to `File` **at the library call site**. Seeing `File` in one method does not mean the entire application must switch to `File`.

## 2. Three Types to Distinguish: File, Path, and URI

| Type | Role | Core capabilities | Limitations |
| --- | --- | --- | --- |
| `java.io.File` | Represents an **abstract pathname** of a file/directory in the default filesystem | Fits library APIs accepting `File`; has `toPath()` | Cannot directly represent `Path`s of ZIP/other providers; many older APIs only return boolean |
| `java.nio.file.Path` | Represents a path belonging to a specific `FileSystem` | `resolve`, `normalize`, `relativize`, `toUri`; used with `Files` | Not every `Path` can be converted to `File` |
| `java.net.URI` | Represents a resource name using **URI scheme and syntax** | `file:`, `jar:`, `https:`, percent-encoding | Not every URI is a file path; `https:` is not a local file |

**These three objects primarily describe a location, not an open data stream.** Creating `new File("data.txt")` or `Path.of("data.txt")` does not create a file, open a file descriptor, or guarantee the file exists.

A program can hold both a `Path` and a `File` pointing to the **same location** while no real file exists yet. File access occurs at `Files.readString`, `FileInputStream`, `ImageIO.read`, `ZipFile`, or the actual I/O API.

### 2.1. The key conversion pair

```java
Path path = Path.of("documents", "report.txt");

File file = path.toFile(); // Only when path belongs to the default filesystem.
Path again = file.toPath();
```

This is an illustrative snippet inside a method with `java.io.File` and `java.nio.file.Path` imported.

- `Path.toFile()` creates a `File` object corresponding to the path **when the Path belongs to the default filesystem**. If the Path belongs to another filesystem, it can throw `UnsupportedOperationException`.
- `File.toPath()` creates a `Path` belonging to the **default filesystem** corresponding to the pathname held by `File`.
- Neither conversion **reads contents**, alters encodings, or grants file access permissions.
- Nor do they convert a relative path to a canonical path or eliminate symbolic links.

**Do not turn type conversion into a security check:** `path.toFile()` can succeed even if the file does not exist, lies in a forbidden business area, or throws `AccessDeniedException` when opened later.

## 3. First Example: File and Path Pointing to the Same Location

Create `FilePathRoundTripDemo.java`:

```java
import java.io.File;
import java.net.URI;
import java.nio.file.Path;

public class FilePathRoundTripDemo {
    public static void main(String[] args) {
        Path relative = Path.of(
                "documents", "báo cáo 2026.txt");
        File legacy = relative.toFile();
        Path fromLegacy = legacy.toPath();

        Path absolute =
                relative.toAbsolutePath().normalize();
        URI fileUri = absolute.toUri();
        Path fromUri = Path.of(fileUri);
        File fileFromUri = new File(fileUri);

        System.out.println(
                "relative=" + !relative.isAbsolute());
        System.out.println(
                "path-file-path="
                + relative.equals(fromLegacy));
        System.out.println(
                "uri-scheme=" + fileUri.getScheme());
        System.out.println(
                "uri-roundtrip=" + absolute.equals(fromUri));
        System.out.println(
                "file-uri-roundtrip="
                + fileFromUri.toPath().equals(absolute));
        System.out.println(
                "escaped-space="
                + fileUri.toASCIIString().contains("%20"));
        System.out.println(
                "escaped-unicode="
                + fileUri.toASCIIString().contains("%C3%A1"));
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all FilePathRoundTripDemo.java
java FilePathRoundTripDemo
```

**Exact stdout:**

```text
relative=true
path-file-path=true
uri-scheme=file
uri-roundtrip=true
file-uri-roundtrip=true
escaped-space=true
escaped-unicode=true
```

Explanation:

1. `relative` has no root, so it is a relative path.
2. `relative.toFile().toPath()` still describes the same path name in the default filesystem.
3. `toAbsolutePath().normalize()` produces an absolute path against the working directory, yet **does not verify** that the file exists.
4. `absolute.toUri()` creates a `file:` URI. `Path.of(fileUri)` and `new File(fileUri)` are ways to convert an **appropriate file URI** back into a default filesystem path.
5. `URI.toASCIIString()` applies percent-encoding to spaces and non-ASCII characters; the example checks `%20` and `%C3%A1` without depending on a specific working directory path.
6. The program **creates no files on disk**. All results here belong to path conversions/representations.

**Distinction:** `new File(URI)` imposes preconditions on `file` URIs (e.g., it rejects an `https` URI). `new File(String)` takes a **path name**, not a URI string. Do not use `new File(uri.toString())` as a `URI → File` conversion.

## 4. Choosing Where to Place the Adapter When a Library Requires File

Suppose your application only wants to pass around `Path`:

```java
public void exportReport(Path output, String content)
        throws IOException {
    thirdPartyExporter.write(output.toFile(), content);
}
```

This is a **snippet**; `thirdPartyExporter` is a hypothetical library object. The `toFile()` call site is the **boundary adapter**. It is cleaner than changing all service and domain parameters to `File` just because a bottom-layer library takes that type.

Separate responsibilities:

- **Core/application:** uses `Path` to define locations, configuration, resolve directories, and decide permitted files.
- **Adapter:** converts to `File` when the provider allows, enforces policy, and invokes the library.
- **Library:** handles contents per the `write(File,...)` API contract.
- **Caller/owner:** decides when to clean up temp files and close open handles per contract.

Avoid repeatedly converting `File` back to `Path` and back to `File` across multiple layers. If a library returns a `File`, normally **convert via `file.toPath()` once at the return boundary** and continue using `Files`.

### 4.1. Complete example: adapter for a File-only library

To demonstrate without external dependencies, the program creates a **simulated File-only library** using a signature common in real libraries.

Create `LegacyFileAdapterDemo.java`:

```java
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class LegacyFileAdapterDemo {
    static final class FileOnlyLibrary {
        static void write(File target, String content)
                throws IOException {
            try (Writer writer = new OutputStreamWriter(
                    new FileOutputStream(target),
                    StandardCharsets.UTF_8)) {
                writer.write(content);
            }
        }
    }

    // Application still exposes Path, converting only at the boundary.
    static void export(Path destination, String content)
            throws IOException {
        Files.createDirectories(destination.getParent());
        FileOnlyLibrary.write(destination.toFile(), content);
    }

    public static void main(String[] args)
            throws IOException {
        Path temp = Files.createTempDirectory(
                "file-path-adapter-");
        Path destination = temp.resolve("out")
                .resolve("report.txt");

        try {
            export(destination, "Xin chào Java");
            System.out.println(
                    "file-created="
                    + Files.isRegularFile(destination));
            System.out.println(
                    "content-ok="
                    + Files.readString(
                        destination, StandardCharsets.UTF_8)
                            .equals("Xin chào Java"));
            System.out.println(
                    "path-preserved="
                    + destination.toFile().toPath()
                            .equals(destination));
        } finally {
            Files.deleteIfExists(destination);
            Files.deleteIfExists(destination.getParent());
            Files.deleteIfExists(temp);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LegacyFileAdapterDemo.java
java LegacyFileAdapterDemo
```

```text
file-created=true
content-ok=true
path-preserved=true
```

**Analysis:** `export(Path, String)` keeps a modern public API, creates parent directories via `Files`, and **only at the library call** converts `destination.toFile()`. The library opens and closes its own writer in `try-with-resources`. The caller remains responsible for cleaning up **temporary file paths** after work finishes.

In real applications:

- Do not silently change charset in the adapter if the library/format prescribes its own encoding. For new text you design, UTF-8 is a solid choice.
- If the library writes asynchronously, `write(File)` may **return before writing completes**. In that case, do not delete the temporary file early; follow the actual lifecycle published by the library.
- If the library creates directories/files itself, avoid redundant logic. This example controls the directory to make the I/O step explicit.
- Test failure paths too: disk full, missing permissions, library errors, and ensuring resource/file cleanup runs at the right time.

**The name `LegacyFileAdapterDemo` merely describes an API accepting `File`**, without concluding that `File` APIs are deprecated or must be replaced by nonexistent methods.

## 5. File Is Not a Handle: Ownership and Lifecycle Still Belong to the Library

A `File` variable only holds a path. It is **not** an open `InputStream`, `ZipFile`, or `FileSystem`. It does not implement `AutoCloseable`, and you do not put the `File` object itself into `try-with-resources`.

Only objects **holding real resources** have explicit close lifecycles:

| Object type | Holds a handle to close? | Notes |
| --- | --- | --- |
| `File` | No, only a pathname | No `close()`; may point to a nonexistent file |
| `Path` | No, only a pathname in a provider | No `close()`; use `Files` for I/O |
| `FileInputStream` / `FileOutputStream` | Yes | Close with TWR; has constructors accepting `File` |
| `BufferedReader` / `BufferedWriter` | Yes | Close per scope; wrappers normally close underlying source |
| `ZipFile` | Yes | Close after reading entries to release archive handle |
| `FileSystem` from ZIP provider | Yes | `close()` when internal `Path`/streams are no longer used |
| An SDK object storing `File` for later use | Depends on library contract | Do not delete source before the SDK finishes processing |

This helps avoid two opposite bugs:

- **Resource leak:** thinking that once `Path`/`File` goes out of scope, the stream closes automatically.
- **Premature deletion:** a library API keeps a reference to `File` for deferred processing, yet the application deletes the file as soon as the method returns.

### 5.1. Example calling FileInputStream at a boundary

```java
try (InputStream input =
        new FileInputStream(path.toFile())) {
    byte[] firstBytes = input.readNBytes(16);
    // Process firstBytes...
}
```

This is a **snippet**, assuming `path` belongs to the default filesystem, with `FileInputStream`/`InputStream` imported and `IOException` handled. `try-with-resources` closes the **`InputStream`**, not `File`.

If you only need to read contents from a `Path`, it is usually simpler to use `Files.newInputStream(path)` or `Files.readString(path, charset)` **without converting to File**. Only use an adapter when an API genuinely requires `File`.

## 6. File and Path Boundaries Do Not Change I/O Semantics

Even after converting `File → Path`, the same decisions remain:

- Could the file not exist?
- When reading, must a specific charset be used to decode?
- Should writing create a new file, overwrite, or append?
- How are permissions, symbolic links, and concurrent writers handled?
- Should specific I/O errors be reported to the caller?
- Is the path permitted to lie outside an expected directory?

Switching representation objects does not solve these questions. For example, `Files.readString(path, UTF_8)` can throw `NoSuchFileException`, `AccessDeniedException`, or other `IOException`s even though `path.toFile()` succeeded.

### 6.1. Comparing File and Files APIs

| Scenario | API on File | Usually preferred API on Path |
| --- | --- | --- |
| Check existence | `file.exists()` | `Files.exists(path)` (both limited when state is indeterminate) |
| Check regular file | `file.isFile()` | `Files.isRegularFile(path)` |
| Get size | `file.length()` (may return 0 when missing or on error) | `Files.size(path)`, throws `IOException` |
| Delete | `file.delete()` returns boolean | `Files.delete(path)` throws I/O error, or `Files.deleteIfExists(path)` returns boolean and can still throw I/O |
| Rename/move | `file.renameTo(dest)` returns boolean with OS-dependent limits | `Files.move(source, target, options...)` has clearer exceptions |
| List directory | `file.listFiles(...)` can return `null` | `Files.list(path)` returns a stream that must be closed, throws `IOException` at appropriate steps |
| Read UTF-8 text file | Requires appropriate stream/reader | `Files.readString(path, UTF_8)` for appropriately sized files |
| Read attributes | Basic `File` APIs | `Files.readAttributes`, `Files.getLastModifiedTime` |

Not every `Files` API has identical semantics or race-free guarantees. For example, `Files.exists` can return false when status **cannot be determined**; using it as "create if not exists" still carries TOCTOU risk. For writes, use options such as `CREATE_NEW` when refusing to overwrite existing files, relying on provider-guaranteed atomicity.

### 6.2. Runnable example: boolean vs IOException

Create `FileApiBehaviorDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

public class FileApiBehaviorDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory(
                "file-api-behavior-");
        Path path = dir.resolve("not-yet-created.txt");

        try {
            System.out.println(
                    "file-exists=" + path.toFile().exists());
            System.out.println(
                    "nio-exists=" + Files.exists(path));

            try {
                Files.readString(
                        path, StandardCharsets.UTF_8);
                System.out.println("unexpected-read");
            } catch (NoSuchFileException ex) {
                System.out.println("read-error=NoSuchFile");
            }

            Files.writeString(
                    path, "ABC", StandardCharsets.UTF_8);
            System.out.println(
                    "file-is-file=" + path.toFile().isFile());
            System.out.println(
                    "nio-size=" + Files.size(path));

            Files.delete(path);
            System.out.println(
                    "after-delete=" + Files.notExists(path));
        } finally {
            Files.deleteIfExists(path);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FileApiBehaviorDemo.java
java FileApiBehaviorDemo
```

```text
file-exists=false
nio-exists=false
read-error=NoSuchFile
file-is-file=true
nio-size=3
after-delete=true
```

Results come from a newly created temporary directory, so `not-yet-created.txt` initially does not exist. `File.exists()`/`Files.exists` return false, yet only `Files.readString` raises the specific read exception. After writing `"ABC"` in UTF-8, the file is 3 bytes.

**Do not generalize this example into a rule:** in production, `exists()==false` is neither absolute proof the file is absent on every filesystem nor a lock against concurrent changes. Prefer **performing the required operation directly and handling exceptions**.

## 7. File Returned by a Library: How to Convert Back to Path?

An API may return `File`:

```java
File outputFile = library.getOutputFile();
Path outputPath = outputFile.toPath();
```

This is a **snippet**. For a received `File`, `toPath()` is always the sensible way to enter NIO. Still, check the contract:

- Can `library.getOutputFile()` return `null`? If so, check `null` before calling `toPath()`.
- Could the path be **relative**? `file.toPath().isAbsolute()` can be false.
- Has the library finished writing yet, or did it return a location that will be written later?
- Who is responsible for **deleting** the file or cleaning up the temp directory?
- Is the library-supplied file trusted to read/write, or must root/permissions be verified?

Application normalization example:

```java
Path resolved = outputFile.toPath()
        .toAbsolutePath()
        .normalize();
```

However, `toAbsolutePath().normalize()` is still a syntactic path transformation. It **does not** ensure the file exists, resolve symbolic links, or grant access permissions.

**Do not delete a file just provided by a library** merely because your application finished its own task; know the ownership of that directory/file. If another party holds a handle or is writing asynchronously, deleting early can break the workflow.

## 8. Provider Boundary: Path Cannot Always Be Converted to File

This is the most important limitation of `Path.toFile()`.

`java.io.File` is designed around pathnames of the **default filesystem**. Meanwhile, `Path` is an interface belonging to a `FileSystem` supplied by a provider. For example, the ZIP/JAR provider treats an archive as its own filesystem:

```text
Default filesystem: /tmp/archive.zip
ZIP filesystem:     /docs/report.txt  (inside the archive)
```

Both can be represented as `Path`, yet `/docs/report.txt` in the ZIP filesystem **is not a separate file path on the default disk**. Therefore `zipEntry.toFile()` cannot produce an equivalent default `File` for that entry.

**Java contract:** `Path.toFile()` is supported only if the path belongs to the **default provider**; otherwise, `UnsupportedOperationException` is the expected behavior.

### 8.1. Proper approach when a library only accepts File yet data lives in a ZIP

If the library truly only accepts a default-filesystem `File`:

1. Keep the `Path` inside the ZIP filesystem to locate the entry.
2. Create a **temporary file** in the default filesystem using `Files.createTempFile` or an appropriate temp path.
3. Copy the **contents** of the ZIP entry to the temporary file with `Files.copy`.
4. Pass `tempPath.toFile()` at the adapter and invoke the library.
5. Keep the temporary file alive **until the library finishes using it**.
6. Clean up the temporary file and close the ZIP `FileSystem` when ownership ends.

This is **materialization**, not a "path cast". A provider or library may offer an overload working directly with `Path` or `InputStream`; prefer that overload when available to avoid unnecessary copies.

### 8.2. Runnable example: ZIP Path.toFile() is rejected

Create `ZipFileBoundaryDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class ZipFileBoundaryDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory(
                "zip-file-boundary-");
        Path archive = dir.resolve("archive.zip");
        Path extracted = dir.resolve("extracted.txt");

        try {
            URI zipUri = URI.create(
                    "jar:" + archive.toUri().toASCIIString());

            try (FileSystem zip = FileSystems.newFileSystem(
                    zipUri, Map.of("create", "true"))) {
                Path inside = zip.getPath(
                        "/docs", "note.txt");
                Files.createDirectories(inside.getParent());
                Files.writeString(
                        inside, "inside zip",
                        StandardCharsets.UTF_8);

                System.out.println(
                        "nondefault="
                        + (inside.getFileSystem()
                            != FileSystems.getDefault()));

                try {
                    inside.toFile();
                    System.out.println("unexpected-to-file");
                } catch (UnsupportedOperationException ex) {
                    System.out.println("to-file-rejected");
                }

                System.out.println(
                        "uri-path-roundtrip="
                        + Path.of(inside.toUri()).equals(inside));

                Files.copy(inside, extracted);
                System.out.println(
                        "extracted-is-file="
                        + Files.isRegularFile(
                            extracted.toFile().toPath()));
                System.out.println(
                        "content-ok="
                        + Files.readString(
                            extracted, StandardCharsets.UTF_8)
                            .equals("inside zip"));
            }
        } finally {
            Files.deleteIfExists(extracted);
            Files.deleteIfExists(archive);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ZipFileBoundaryDemo.java
java ZipFileBoundaryDemo
```

```text
nondefault=true
to-file-rejected
uri-path-roundtrip=true
extracted-is-file=true
content-ok=true
```

**Explanation:**

- `inside` belongs to the ZIP provider, not the default filesystem; `inside.toFile()` intentionally fails.
- `Path.of(inside.toUri())` works in the example **while the ZIP FileSystem is open** and the provider is available.
- `Files.copy(inside, extracted)` transfers the entry's **content** to a path on the default filesystem. Now `extracted.toFile()` is valid and can be handed to a library API accepting `File`.
- The ZIP `FileSystem` is closed in TWR. Temporary files are cleaned up in `finally` upon completion.
- The ZIP filesystem mechanism requires a suitable ZIP provider in the runtime. Common full JDKs include this provider; custom runtime images might omit it.

**Safety with untrusted ZIPs:** the example uses a fixed code-created entry name. When extracting arbitrary entries to the default filesystem, guard against *Zip Slip* (entries with `..`, absolute paths, or targets escaping the destination directory), and limit extracted size, entry count, and symlinks. `Files.copy` does not automatically make client-controlled extraction paths safe.

## 9. A Real JDK Library That Still Accepts File: ImageIO

`javax.imageio.ImageIO` has overloads accepting `File` to read/write images. This is a natural example of a **current library API** where application code can continue using `Path` everywhere else.

### 9.1. Runnable example: Path → File at the ImageIO boundary

Create `ImageIoFileBoundaryDemo.java`:

```java
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.imageio.ImageIO;

public class ImageIoFileBoundaryDemo {
    public static void main(String[] args)
            throws IOException {
        Path imagePath = Files.createTempFile(
                "imageio-file-boundary-", ".png");

        try {
            BufferedImage source = new BufferedImage(
                    2, 3, BufferedImage.TYPE_INT_RGB);

            boolean written = ImageIO.write(
                    source, "png", imagePath.toFile());
            if (!written) {
                throw new IOException(
                        "No PNG ImageIO writer available");
            }

            BufferedImage decoded = ImageIO.read(
                    imagePath.toFile());

            System.out.println("written=" + written);
            System.out.println(
                    "image-size="
                    + decoded.getWidth()
                    + "x" + decoded.getHeight());
            System.out.println(
                    "path-roundtrip="
                    + imagePath.toFile().toPath()
                            .equals(imagePath));
        } finally {
            Files.deleteIfExists(imagePath);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ImageIoFileBoundaryDemo.java
java ImageIoFileBoundaryDemo
```

```text
written=true
image-size=2x3
path-roundtrip=true
```

Here the application allocates the temp file via `Files` and hands **only the File object** to `ImageIO.write/read`. The real file can still be managed via `Path`. The example runs on a full JDK with module `java.desktop` and an ImageIO PNG reader/writer.

**Limitation to remember:** `ImageIO.read` can return `null` when no suitable reader exists for the content; application code must handle that case. This example creates a valid PNG file immediately before reading, so it expects an image back.

If a library API offers overloads accepting `InputStream`/`OutputStream` or `ImageInputStream`/`ImageOutputStream`, you can consider them to process data **outside the default filesystem** without materializing the entire file. However, make sure you understand **ownership, stream closing, and seek requirements** per the library's Javadoc.

## 10. Listing Directories: FileFilter and Files.list

A library may require `File` or return a `File[]` array from `listFiles`. New code can keep using `Path` and convert at the adapter.

Two common styles:

```java
File[] files = dir.toFile().listFiles(
        (parent, name) -> name.endsWith(".txt"));
```

and:

```java
try (Stream<Path> entries = Files.list(dir)) {
    // filter, map, collect...
}
```

These are snippets; `dir` belongs to the default provider, with appropriate imports. Key differences:

- `File.listFiles` can return **`null`** if not a directory or an I/O error occurs; do not dereference the array unchecked.
- `Files.list` can throw `IOException` on open; the returned stream holds a filesystem resource, so it must be **closed** via TWR.
- Listing order is **not guaranteed** in all cases; if stable results are needed, sort explicitly.
- Calling `listFiles` or `Files.list` in multi-threaded/multi-process environments can observe changing directory state. Do not treat the list as a transactional snapshot.

### 10.1. Runnable example: two APIs producing the same result

Create `DirectoryFileAdapterDemo.java`:

```java
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;

public class DirectoryFileAdapterDemo {
    public static void main(String[] args)
            throws IOException {
        Path dir = Files.createTempDirectory(
                "directory-file-adapter-");
        Path a = dir.resolve("a.txt");
        Path b = dir.resolve("b.txt");
        Path other = dir.resolve("ignore.csv");

        try {
            Files.writeString(a, "A", StandardCharsets.UTF_8);
            Files.writeString(b, "B", StandardCharsets.UTF_8);
            Files.writeString(
                    other, "skip", StandardCharsets.UTF_8);

            File[] fromFile = dir.toFile().listFiles(
                    (parent, name) -> name.endsWith(".txt"));
            if (fromFile == null) {
                throw new IOException("Cannot list directory");
            }

            List<String> legacyNames =
                    Arrays.stream(fromFile)
                    .map(File::getName)
                    .sorted()
                    .toList();

            List<String> nioNames;
            try (Stream<Path> entries = Files.list(dir)) {
                nioNames = entries
                        .filter(Files::isRegularFile)
                        .map(p -> p.getFileName().toString())
                        .filter(name -> name.endsWith(".txt"))
                        .sorted()
                        .toList();
            }

            System.out.println(
                    "file-names=" + legacyNames);
            System.out.println(
                    "path-names=" + nioNames);
            System.out.println(
                    "same=" + legacyNames.equals(nioNames));
        } finally {
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(other);
            Files.deleteIfExists(dir);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DirectoryFileAdapterDemo.java
java DirectoryFileAdapterDemo
```

```text
file-names=[a.txt, b.txt]
path-names=[a.txt, b.txt]
same=true
```

**Points to understand:**

1. `FileFilter`/`FilenameFilter` are still functional Java APIs. Do not "ban File" solely because new code prefers `Path`.
2. `Files.list` produces a stream that must be closed. In the example, `try-with-resources` protects the stream even if filtering/collecting throws.
3. Compare results after sorting so you do not depend on filesystem iteration order.
4. `Files.isRegularFile` in the predicate also accepts options regarding symbolic links. Production code should decide whether to follow links, skip them, or reject them.
5. `Files.list` does not surface all exceptions occurring **while iterating the stream** as checked `IOException`; some I/O errors during traversal are wrapped in `UncheckedIOException`. Do not prepare error handling only for opening the stream.

## 11. File URIs and File Paths: Do Not Mix Strings Manually

`File.toURI()` returns a URI describing the file's location, while `File.toPath()` returns a `Path`. When you already have a `Path` and want a URI, use `path.toUri()`.

```java
File file = Path.of(
        "documents", "annual report.txt").toFile();

URI uri = file.toURI();
Path fromUri = Path.of(uri);
```

This is a snippet. Do not write:

```java
// Avoid:
// File wrong = new File(uri.toString());
// Path wrongPath = Path.of("file:///tmp/annual%20report.txt");
```

The `String` overload treats the string as a pathname under the default provider, **not parsing a URI by scheme**. A real filename containing `%` is not the same as a `%20` escape sequence in a URI.

### 11.1. Runnable example: file URI vs web URI

Create `FileUriBoundaryDemo.java`:

```java
import java.io.File;
import java.net.URI;
import java.nio.file.Path;

public class FileUriBoundaryDemo {
    public static void main(String[] args) {
        Path path = Path.of(
                "documents", "annual report.txt")
                .toAbsolutePath().normalize();
        URI fileUri = path.toUri();
        File file = new File(fileUri);

        System.out.println(
                "scheme=" + fileUri.getScheme());
        System.out.println(
                "escaped-space="
                + fileUri.toASCIIString().contains("%20"));
        System.out.println(
                "file-meaning-preserved="
                + file.toPath().equals(path));

        URI webUri = URI.create(
                "https://example.org/annual%20report.txt");
        try {
            new File(webUri);
            System.out.println("unexpected-web-file");
        } catch (IllegalArgumentException ex) {
            System.out.println("web-uri-rejected");
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FileUriBoundaryDemo.java
java FileUriBoundaryDemo
```

```text
scheme=file
escaped-space=true
file-meaning-preserved=true
web-uri-rejected
```

An `https` URI needs an appropriate HTTP client to download data; `new File(webUri)` and `Path.of(webUri)` are not ways to fetch HTTP resources. When a library returns a URL-shaped string, do not rush to construct a `File` from that string without knowing whether the API defines it as a **path name** or a **URI**.

## 12. Controlling Permissions and Path Traversal Before Passing to a Library

When a library receives a `File`, it will typically open/write the file at the passed path. If the path originates from untrusted input, converting `Path → File` **does not filter dangerous data**.

Example:

```java
File destination = storageRoot
        .resolve(userInput)
        .toFile();
```

This is a snippet; if `userInput` contains `..`, is an absolute path, or points through a symlink, the code can read/write the wrong location. Never treat `resolve` or `toFile` as a security verification step.

An initial **syntactic** check layer should:

1. Resolve the trusted root directory into an absolute, normalized `Path`.
2. Accept only relative paths per policy; reject absolute paths.
3. `resolve` under root and `normalize()`.
4. Confirm `startsWith(root)` by **Path components**, without using String prefixes.
5. For real operations, additionally handle symbolic links, permissions, race/TOCTOU, and filesystem rules.

### 12.1. Runnable example: lexical boundary check

Create `SafeFileBoundaryDemo.java`:

```java
import java.nio.file.Path;

public class SafeFileBoundaryDemo {
    static Path withinRoot(Path trustedRoot, String input) {
        Path relative = Path.of(input);
        if (relative.isAbsolute()) {
            throw new IllegalArgumentException(
                    "absolute-path");
        }

        Path root = trustedRoot.toAbsolutePath().normalize();
        Path candidate = root.resolve(relative).normalize();

        if (!candidate.startsWith(root)) {
            throw new IllegalArgumentException(
                    "outside-root");
        }
        return candidate;
    }

    public static void main(String[] args) {
        Path root = Path.of("storage", "uploads");

        Path valid = withinRoot(
                root, "photos/avatar.png");
        Path normalized = withinRoot(
                root, "tmp/../photos/avatar.png");

        System.out.println(
                "under-root="
                + valid.startsWith(
                    root.toAbsolutePath().normalize()));
        System.out.println(
                "same-normalized="
                + valid.equals(normalized));

        try {
            withinRoot(root, "../secret.txt");
            System.out.println("unexpected-traversal");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "traversal-rejected="
                    + ex.getMessage());
        }

        try {
            withinRoot(
                    root, root.toAbsolutePath()
                            .resolve("secret.txt").toString());
            System.out.println("unexpected-absolute");
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "absolute-rejected="
                    + ex.getMessage());
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all SafeFileBoundaryDemo.java
java SafeFileBoundaryDemo
```

```text
under-root=true
same-normalized=true
traversal-rejected=outside-root
absolute-rejected=absolute-path
```

**Security warning:** this is only **lexical validation**. If `storage/uploads/photos` is a symbolic link pointing outside root or another actor alters directories between check time and open time, `normalize + startsWith` does not guarantee the final file lies beneath the trusted directory.

For systems handling sensitive uploads/documents:

- Prefer **server-generated filenames/opaque IDs**, not letting clients choose arbitrary paths.
- Restrict filesystem permissions for the process and target directory.
- Define policies for symbolic links, filesystem mounts, Windows junctions/reparse points, and path aliases.
- Consider `SecureDirectoryStream` where supported by the provider for directory-handle-relative operations, along with TOCTOU mitigations.
- Use `CREATE_NEW`/appropriate options if existing files must not be overwritten, handling errors when filesystem state changes.
- For external file URIs, verify scheme/authority and permit only policy-allowed locations; do not assume URL-encoding prevents traversal.

If a library provides a method accepting `InputStream` instead of `File`, sometimes the adapter can open the stream under its own controls. Still, verify that the library **does not require a real path** for random access and clarify who closes the stream.

## 13. No Need to Force Every API to File

Several design options avoid creating a `File`:

- If a library **accepts `Path` directly**, use `Path`; there is no reason to create an intermediate `File`.
- If a library accepts `InputStream` and data can be streamed, use `Files.newInputStream(path)` and manage closing per contract.
- If a library accepts `ByteBuffer`/`byte[]` and data is small, read bytes under size limits; avoid loading arbitrarily huge files into memory.
- If data comes from ZIP/JAR/cloud/non-default providers, prefer `Path` or stream overloads instead of materializing a file if available.
- If only storing an **identifier** for a document, the application can store an ID or URI rather than always passing a local file path.
- If only reading small-to-medium text contents, `Files.readString(path, StandardCharsets.UTF_8)` is simpler than opening a `FileInputStream` just to wrap it in a reader.

**When is `File` still needed?** When it is the library's actual contract signature and the input resides on the default filesystem. At that boundary, `path.toFile()` is standard API, not a hack.

### 13.1. APIs accepting File vs APIs accepting Path

A library may offer both overloads:

```java
void process(File file) throws IOException;
void process(Path path) throws IOException;
```

These are **illustrative signatures**. When providing both overloads, library authors should document:

- Does the `Path` overload support non-default providers, or does it just call `path.toFile()` internally?
- Symlink semantics, directory vs regular file, exceptions.
- Who creates/deletes output files, and who closes streams?
- Does it require seek/random access or a file descriptor on the default filesystem?
- Will it use the path **asynchronously** after the method returns?
- Charset, size limits, and data formats.

Merely having a `Path` overload **does not guarantee** the library works with a ZIP filesystem. If it internally calls `path.toFile()`, the provider limitation still exists — APIs should state this clearly.

## 14. Testing at the Library Boundary

Tests should focus on the **communication contract**, not just whether the conversion compiles:

| Case | Verification goal |
| --- | --- |
| Default filesystem `Path` → `File` → `Path` | Preserves pathname meaning |
| Relative Path | Adapter does not assume it is already absolute; clarifies working directory |
| File path with spaces and Unicode | Does not manually construct URI strings or escape incorrectly |
| Nonexistent file | Conversion succeeds, while I/O reports appropriate errors |
| File inside ZIP provider | `toFile` is rejected; materialization/stream fallback works |
| File-only library | Boundary adapter converts at the right place without leaking library types into domain |
| Async library processing | Temporary file is not deleted before completion |
| Stream/ZipFile/FileSystem | Closed by proper owner without handle leaks |
| Output file under allowed root | Lexical validation plus symlink/race policy |
| Directory listing | Null check on `listFiles`; close `Files.list` stream; sort when stability is needed |
| File move/delete | Distinguish boolean failure from specific `IOException` |
| Large files or bad charset data | Avoid unbounded full reads; enforce size limits and encoding contract |

**Test on target OSes** if supporting Windows/macOS/Linux. The same path logic can encounter differing separators, case sensitivity, UNC, drive letters, permissions, and symbolic links. Never hardcode `C:\...` in unit tests meant to run on Linux too.

### 14.1. Rules to avoid flaky tests

- Use `Files.createTempDirectory`/`Files.createTempFile` instead of fixed directories inside the repo.
- Do not assert exact full absolute paths in stdout, since working directories and drives vary.
- Use `Files.deleteIfExists` in `finally`, while ensuring all streams/providers are closed before deleting.
- Test encoding via equality/bytes rather than relying on whether a terminal renders accented characters properly.
- For programs using temp files and directory listings, sort output before comparing.
- When testing symlinks, run only if the environment's filesystem/permissions support them; do not assume one uniform outcome across every OS.
- Test false/`IOException` on real conditions; do not misuse `File.exists` to simulate "permission denied" when the environment does not enforce it.

## 15. Common Mistakes

| Mistake | Why it is wrong | Right approach |
| --- | --- | --- |
| "`File` is obsolete so it cannot be used" | Many current libraries/JDK APIs still take `File` | Keep `Path` in core, use `toFile` at boundaries where needed |
| "Every `Path` has `toFile()`" | Paths from non-default providers may fail conversion | Use stream/Path APIs or materialize data |
| "`new File(pathString)` creates a file" | Only constructs an abstract pathname | Use I/O APIs to open/create files |
| "`Path.toFile()` already checks file existence" | Performs no I/O validation | Call appropriate `Files` operations and handle exceptions |
| "`new File(uri.toString())` equals `new File(uri)`" | A URI string is not a pathname string | Use `new File(fileUri)` per contract or `Path.of(fileUri)` |
| "`Path.of(httpsUri)` downloads the file" | Not an HTTP client | Use a proper client/network API |
| "Put adapters at every layer to be safe" | Spreads unnecessary File/Path conversions | Centralize conversion at the boundary |
| "`file.exists()` prevents races" | State can change right after checking | Pick atomic/provider-aware operations and handle exceptions |
| "`file.delete()` explains deletion failures" | Returns boolean with minimal error detail | Use `Files.delete` when clear I/O errors are needed |
| "`File.length()` is always reliable" | Can return 0 when file is missing/errors occur | Use `Files.size` and handle `IOException` |
| "Returning a File means async writing is finished" | Library may use the pathname later | Follow library lifecycle/contract |
| "ZIP entry Path is a local File" | ZIP is a separate filesystem provider | Materialize or use stream/Path overloads |
| "`normalize().startsWith(root)` is sufficient security" | Symlinks, junctions, TOCTOU, mount points | Strengthen filesystem and permission controls |
| "`Files.list` is a pure Stream, no close needed" | Stream holds a directory handle | Use TWR |
| "Converting to File changes charset" | Charset belongs to encode/decode I/O, not path names | Specify charset explicitly at the I/O boundary |
| "Every file returned by a library can be deleted by caller" | Ownership may belong to framework/SDK | Follow contract and cleanup policy |

## 16. Practice Exercises

**Exercise 1 — Conversion.** Run `FilePathRoundTripDemo`. Try a name with `#` and spaces, observing `toASCIIString()`. Explain why `File.toPath` differs from parsing URI text.

**Exercise 2 — Real adapter.** Run `LegacyFileAdapterDemo`. Define a `ReportExporter` interface accepting `Path` and an implementation calling a File-only API; write a unit test proving application logic does not depend on `File`.

**Exercise 3 — Files vs File.** Run `FileApiBehaviorDemo`. Try reading a nonexistent file, change the path to a directory, and handle each operation's failure without using `exists` to guess every failure reason.

**Exercise 4 — ZIP provider.** Run `ZipFileBoundaryDemo`. Why does `inside.toFile()` fail? Write an adapter accepting any `Path`: if it belongs to the default filesystem pass `toFile` directly, otherwise materialize into a temp file. Do not delete the temp file before the library finishes processing.

**Exercise 5 — ImageIO.** Run `ImageIoFileBoundaryDemo`. Replace `ImageIO.read(File)` with a stream overload and determine who closes the stream; compare cost/capabilities with ZIP Paths.

**Exercise 6 — Directory listing.** Run `DirectoryFileAdapterDemo`. Try case-insensitive extension filtering while clarifying locale/filename rules; check that `listFiles` can be null and ensure the `Files.list` stream is closed.

**Exercise 7 — Path security.** Run `SafeFileBoundaryDemo`. Test `"../../outside.txt"` and an absolute path. List three risks that lexical checks do not solve when symlinks or concurrent directory changes exist.

**Exercise 8 — Contract.** Write Javadoc for `Path export(Path target)` and an adapter `File toLibraryFile(Path input)`. Specify temporary file ownership, handle closing times, supported providers, and whether async processing occurs.

**Exercise 9 — Cross-platform testing.** Design tests without hardcoding `/tmp` or `C:\temp`: create temp paths, convert File/Path, write/read, use URIs, and verify bytes rather than relying on displayed text.

## 17. Conclusion

- **Both `File` and `Path` remain valid**. `Path` suits new internal APIs; `File` continues as input/output for many current libraries.
- **`file.toPath()`** converts a `File`'s pathname into a `Path` on the default filesystem.
- **`path.toFile()`** converts a default-filesystem `Path` into a `File`; for ZIP/JAR or non-default providers, it can throw `UnsupportedOperationException`.
- **Converting representations performs no I/O, changes no charset, opens/closes no resources, and verifies no permissions.**
- When a library requires `File` while data comes from another provider, **use Path/stream overloads or materialize contents to a local file** and clean up after the library finishes using it.
- **Do not confuse URIs with pathnames**: `new File(fileUri)`/`Path.of(fileUri)` differs from `new File(uri.toString())`, and `https:` is not a local file path.
- **Ownership and security are still essential**: keep I/O properly scoped, close streams/providers, do not delete temp files prematurely, validate inputs, and guard against symlinks/races.
- With Java 17+, this is the practical way to **interoperate with File-only libraries without sacrificing NIO.2 benefits**.

## Official Documentation

- [Path — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html): `toFile()`, `toUri()`, `resolve()`, and provider limitations.
- [File — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/File.html): `toPath()`, `toURI()`, constructors, `listFiles`, `delete`, and `renameTo`.
- [Files — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): `readString`, `writeString`, `copy`, `move`, `list`, I/O exceptions.
- [FileSystems — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/FileSystems.html): creating/opening filesystems and providers.
- [ImageIO — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.desktop/javax/imageio/ImageIO.html): current `read(File)`/`write(...,File)` overloads.
- [URI — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): schemes, percent-encoding, converting URIs for file paths.
