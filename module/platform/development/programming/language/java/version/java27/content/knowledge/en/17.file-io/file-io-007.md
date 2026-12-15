# Reading and Writing ZIP Archives and Using the ZIP File System in Java 27

ZIP is an *archive* file format capable of storing multiple files, directories, and associated metadata inside a single file. In Java 27, there are two main API groups for working with ZIP:

- **`java.util.zip`**: reads and writes entries sequentially as streams, inspects contents, and accesses individual entries.
- **ZIP File System Provider (`jdk.zipfs`)**: treats the contents of a ZIP archive as a file system, letting you use modern **`java.nio.file`** APIs such as `Files.copy`, `Files.walk`, `Files.readString`, and `Files.writeString`.

Each option has different strengths. This lesson belongs to the **File and I/O** chapter and covers choosing the right API, creating and reading ZIPs, modifying contents with ZIP FileSystem, handling encodings, managing resources, and protecting applications against untrusted ZIP archives. The examples use APIs that remain supported in Java SE 27.

## 1. Understanding the Structure of a ZIP File

A ZIP file contains **entries**. Each entry usually represents a file or directory and has a name relative to the archive root.

Example:

~~~text
backup.zip
├── config.properties
├── docs/
│   ├── readme.txt
│   └── guide.txt
└── images/
    └── logo.png
~~~

Corresponding entry names:

~~~text
config.properties
docs/
docs/readme.txt
docs/guide.txt
images/
images/logo.png
~~~

Key characteristics:

- Entry names in ZIP use forward slashes (`/`) as path-level separators.
- Directory entries typically end with `/`, such as `docs/`.
- A ZIP can contain file entries without explicit parent directory entries.
- Entries may include uncompressed size, compressed size, CRC-32 checksum, modification time, and other metadata.
- ZIP supports uncompressed and compressed storage methods, with Java's `ZipOutputStream` typically defaulting to **DEFLATED**.

ZIP differs from **GZIP**. ZIP packages multiple entries; `GZIPInputStream` and `GZIPOutputStream` primarily operate on a single GZIP-compressed data stream and do not provide a list of subfiles like ZIP.

A JAR file also uses the ZIP structure, adding Java-specific conventions such as a manifest and extra metadata. For specialized JAR handling, Java also provides `java.util.jar`.

## 2. Choosing the Right API

| Need | API to consider | Points to remember |
|---|---|---|
| Create a new ZIP by writing entries sequentially | `ZipOutputStream` | Sequential writes, manage `putNextEntry` / `closeEntry` |
| Read a ZIP sequentially from start to finish | `ZipInputStream` | Forward-only; suitable for streams and network inputs |
| Look up an entry by name in an on-disk ZIP | `ZipFile` | Selective entry access, reads ZIP directory structure |
| Traverse directories, add, edit, or delete entries with NIO | `FileSystems.newFileSystem(...)` with ZIPFS | ZIP treated as a `FileSystem`; remember to close |
| Extract a ZIP to an OS directory | `ZipInputStream` / `ZipFile` + `Files` | **Must** validate entry names and enforce resource limits |
| Read many arbitrary files inside a ZIP like a directory tree | ZIPFS | Uses familiar `Path` and `Files` APIs |
| Decrypt password-protected ZIPs or features outside standard APIs | Vetted third-party library | `java.util.zip` provides no API to decrypt password-protected ZIPs |

**`ZipInputStream` is not `ZipFile`**: one reads sequentially over a stream, while the other operates on a complete ZIP file for random entry lookup. **ZIPFS is not just another syntax for `ZipInputStream`**: it implements a virtual file system with `Path`-based read/write semantics.

## 3. Core Classes in java.util.zip

Common classes:

| Class | Role |
|---|---|
| `ZipEntry` | Represents metadata for a ZIP entry |
| `ZipOutputStream` | Writes a multi-entry ZIP to an `OutputStream` |
| `ZipInputStream` | Reads entries sequentially from an `InputStream` |
| `ZipFile` | Opens a ZIP file to list entries and retrieve entries by name |
| `ZipException` | Exception related to invalid ZIP archives or ZIP processing errors |
| `CRC32` | Computes CRC-32 checksums, useful when writing STORED entries |
| `Deflater` | Tunes compression level where appropriate |

These APIs belong to the **`java.base`** module and require no external dependencies.

In new code, combine them with `Path`, `Files`, `StandardCharsets.UTF_8`, and **try-with-resources**. Avoid loading an entire archive or a large entry into memory when streaming is possible.

## 4. Creating a Simple ZIP with ZipOutputStream

Basic steps to write a ZIP:

1. Open an `OutputStream` to the target file.
2. Wrap it with `ZipOutputStream`.
3. For each entry: create a `ZipEntry`, call `putNextEntry`, write data, and call `closeEntry`.
4. Close `ZipOutputStream` to finish the archive and release resources.

Example creating two text files inside a ZIP:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

public class CreateSimpleZip {
    public static void main(String[] args) throws IOException {
        Path zipPath = Path.of("example.zip");

        try (ZipOutputStream zip = new ZipOutputStream(
                Files.newOutputStream(zipPath),
                StandardCharsets.UTF_8)) {

            zip.putNextEntry(new ZipEntry("docs/"));
            zip.closeEntry();

            zip.putNextEntry(new ZipEntry("docs/readme.txt"));
            zip.write("Java 27 Guide\n"
                    .getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();

            zip.putNextEntry(new ZipEntry("config.txt"));
            zip.write("mode=demo\n"
                    .getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();
        }

        System.out.println("Created: " + zipPath.toAbsolutePath());
    }
}
~~~

The result is `example.zip` containing the `docs/` directory, `docs/readme.txt`, and `config.txt`.

### 4.1. ZIP Path Separators

An entry name should be written like:

~~~java
new ZipEntry("docs/readme.txt");
~~~

Do not build entry names by directly joining `Path.toString()` strings on Windows: OS paths may use `\`, whereas ZIP names should use `/`.

When putting a relative path into a ZIP, convert it to an entry name:

~~~java
Path relative = Path.of("docs", "readme.txt");
String entryName = relative.toString().replace('\\', '/');
~~~

Apply this only to **controlled relative paths**. Never take raw absolute paths or user-submitted names and put them into a ZIP without validation.

### 4.2. Closing an Entry vs. Closing the Stream

- `closeEntry()` finishes the current entry so the next entry can begin.
- `close()` on `ZipOutputStream` finalizes the ZIP and closes the underlying stream.
- `finish()` finalizes the ZIP structure without closing the underlying stream; use it only when you genuinely need that stream lifecycle management.

In most ZIP-writing code, try-with-resources is the clearest choice. If an exception occurs while writing, the ZIP may be incomplete; do not treat that file as a valid archive to publish.

## 5. Compressing an Entire Directory with Files.walkFileTree

When packaging a directory tree, `Files.walkFileTree` enables structured traversal and `IOException` handling without holding the entire file list in memory.

The example below:

- Preserves relative paths inside the ZIP.
- Adds directory entries, including empty directories.
- Does not include the root directory itself as a mandatory prefix.
- Does not follow symbolic links during tree traversal.
- Packages only **regular files**, skipping symbolic links and special file types.
- Refuses to place the output ZIP inside the source directory to avoid accidentally compressing the ZIP being written.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

public class ZipDirectoryExample {
    static void zipDirectory(Path directory, Path outputZip)
            throws IOException {

        Path source = directory.toAbsolutePath().normalize();
        Path archive = outputZip.toAbsolutePath().normalize();

        if (!Files.isDirectory(source)) {
            throw new IllegalArgumentException(
                    "Not a source directory: " + source
            );
        }

        if (archive.startsWith(source)) {
            throw new IllegalArgumentException(
                    "Output ZIP must lie outside the source directory"
            );
        }

        Files.createDirectories(archive.getParent());

        try (ZipOutputStream zip = new ZipOutputStream(
                Files.newOutputStream(
                        archive,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE
                ),
                StandardCharsets.UTF_8)) {

            Files.walkFileTree(source, new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes attrs)
                        throws IOException {

                    if (!dir.equals(source)) {
                        String name = source.relativize(dir)
                                .toString().replace('\\', '/') + "/";

                        zip.putNextEntry(new ZipEntry(name));
                        zip.closeEntry();
                    }

                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs)
                        throws IOException {

                    if (!attrs.isRegularFile()) {
                        // Skip symbolic links and special file types.
                        return FileVisitResult.CONTINUE;
                    }

                    String name = source.relativize(file)
                            .toString().replace('\\', '/');

                    zip.putNextEntry(new ZipEntry(name));
                    Files.copy(file, zip);
                    zip.closeEntry();

                    return FileVisitResult.CONTINUE;
                }
            });
        }
    }

    public static void main(String[] args) throws IOException {
        Path root = Path.of("input");

        Files.createDirectories(root.resolve("docs"));
        Files.writeString(
                root.resolve("docs/readme.txt"),
                "Learning ZIP on Java 27\n",
                StandardCharsets.UTF_8
        );
        Files.writeString(
                root.resolve("config.properties"),
                "enabled=true\n",
                StandardCharsets.UTF_8
        );

        zipDirectory(root, Path.of("output.zip"));
        System.out.println("Created output.zip");
    }
}
~~~

**Note when re-running:** `StandardOpenOption.CREATE_NEW` refuses to overwrite if `output.zip` already exists. This is intentional to prevent losing old data. Choose a new destination name or manage archive replacement per business rules.

This example assumes the source directory is controlled by the application and not continuously modified by an untrusted process during packaging. If the source can be modified concurrently, a snapshot or synchronization mechanism is needed for consistency.

## 6. Compression Methods: DEFLATED and STORED

`ZipEntry` has two common methods in the standard ZIP API:

- **`ZipEntry.DEFLATED`**: data is compressed with DEFLATE; this is `ZipOutputStream`'s default.
- **`ZipEntry.STORED`**: data is stored uncompressed.

DEFLATED suits text or compressible data. STORED is useful when data is already compressed or when avoiding extra compression overhead.

### 6.1. Setting Compression Level

~~~java
import java.util.zip.Deflater;

zip.setLevel(Deflater.BEST_SPEED);
// Or Deflater.DEFAULT_COMPRESSION / BEST_COMPRESSION.
~~~

This snippet assumes `zip` is an open `ZipOutputStream`. The compression level trades off CPU speed against output size; **BEST_COMPRESSION does not guarantee the smallest ZIP** for all inputs.

### 6.2. STORED Requires Accurate Size and CRC-32

For STORED entries, `ZipOutputStream` needs to know the size, compressed size, and CRC-32 before writing the entry.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;

byte[] data = "Already compressed".getBytes(StandardCharsets.UTF_8);

CRC32 crc = new CRC32();
crc.update(data);

ZipEntry entry = new ZipEntry("stored.txt");
entry.setMethod(ZipEntry.STORED);
entry.setSize(data.length);
entry.setCompressedSize(data.length);
entry.setCrc(crc.getValue());

zip.putNextEntry(entry);
zip.write(data);
zip.closeEntry();
~~~

This example uses a small `byte[]` to illustrate setting metadata. For large files, compute size and CRC-32 in a buffered first pass, then open a second read pass to write the content without holding the entire file in RAM.

If the declared size or CRC mismatches the written data, the ZIP operation can fail. CRC-32 is a checksum for detecting accidental corruption; it is **not a digital signature and does not prove an archive is trustworthy**.

## 7. Reading a ZIP Sequentially with ZipInputStream

`ZipInputStream` is suitable when ZIP data comes from an `InputStream` or when reading every entry sequentially.

Workflow:

1. Create a `ZipInputStream`.
2. Call `getNextEntry()` to advance to the next entry; returns `null` when none remain.
3. Read bytes of the current entry.
4. Call `closeEntry()` before moving to the next entry.
5. Close the stream when finished.

Example listing entries and reading text from an archive:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public class ReadZipSequentially {
    public static void main(String[] args) throws IOException {
        Path archive = Path.of("output.zip");

        try (ZipInputStream zip = new ZipInputStream(
                Files.newInputStream(archive),
                StandardCharsets.UTF_8)) {

            ZipEntry entry;
            byte[] buffer = new byte[8192];

            while ((entry = zip.getNextEntry()) != null) {
                System.out.println("Entry: " + entry.getName());

                if (!entry.isDirectory()) {
                    long bytesRead = 0;
                    int count;

                    while ((count = zip.read(buffer)) != -1) {
                        bytesRead += count;
                    }

                    System.out.println(
                            "Decompressed bytes: " + bytesRead
                    );
                }

                zip.closeEntry();
            }
        }
    }
}
~~~

This snippet only counts decompressed bytes without storing content. Alternatively, if you know an entry holds small UTF-8 text, you can read the bytes and convert to a string. For large or untrusted entries, **do not call `readAllBytes()` or `readNBytes` with excessively high limits** without calculating your memory budget.

### 7.1. Reading Stops at the End of the Current Entry

While positioned on an entry, `zip.read(...)` returns `-1` once all content of that entry has been read. After `closeEntry()`, call `getNextEntry()` to advance to the next entry.

This allows processing multi-entry ZIPs with a fixed-size buffer without loading the entire archive into memory.

### 7.2. Metadata May Be Incomplete Until Reading Finishes

In ZIP, certain metadata may be written after entry content or known only when consulting the archive's central directory. Consequently, when using `ZipInputStream`, methods like `entry.getSize()` or `entry.getCompressedSize()` may return `-1` if unknown at that point.

**Do not rely on declared metadata sizes as your sole safety limit.** For untrusted ZIPs, measure the actual number of decompressed bytes.

### 7.3. Why Not Use ZipInputStream to Find an Entry at the End of an Archive?

`ZipInputStream` must walk through entries in stream order. If you frequently access specific entries, this may require scanning the archive repeatedly.

For a ZIP file already on disk requiring selective access, `ZipFile` is usually more convenient.

## 8. Accessing Entries by Name with ZipFile

`ZipFile` reads the archive structure and provides APIs to look up entries:

- `getEntry(name)`: finds an entry by name.
- `entries()`: lists entries via an `Enumeration`.
- `stream()`: provides a stream of `ZipEntry` objects.
- `getInputStream(entry)`: opens a stream to read an entry's contents.

Example retrieving a text file inside a ZIP:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public class ReadZipByName {
    public static void main(String[] args) throws IOException {
        Path archive = Path.of("output.zip");

        try (ZipFile zip = new ZipFile(
                archive.toFile(),
                StandardCharsets.UTF_8)) {

            ZipEntry entry = zip.getEntry("docs/readme.txt");

            if (entry == null) {
                throw new IOException("ZIP does not contain docs/readme.txt");
            }

            try (InputStream input = zip.getInputStream(entry)) {
                // Only suitable when the entry is known to be small text.
                String text = new String(
                        input.readAllBytes(),
                        StandardCharsets.UTF_8
                );

                System.out.println(text);
            }
        }
    }
}
~~~

In this example, `readAllBytes()` is used only because the task assumes a **known, small entry**. For large data, use a fixed buffer, `transferTo`, or a bounded line-reading API.

### 8.1. Listing Entries and Metadata

~~~java
try (ZipFile zip = new ZipFile(
        Path.of("output.zip").toFile(),
        StandardCharsets.UTF_8)) {

    zip.stream().forEach(entry -> {
        System.out.println(entry.getName());
        System.out.println("Directory: " + entry.isDirectory());
        System.out.println("Size: " + entry.getSize());
        System.out.println("Compressed: " + entry.getCompressedSize());
        System.out.println("CRC: " + entry.getCrc());
    });
}
~~~

Some fields may return unknown values depending on the entry and archive. Metadata read from a ZIP should never be treated as security proof or a guarantee that contents are valid.

### 8.2. Resource Management

`ZipFile` holds resources for accessing the archive. Each `getInputStream(entry)` also returns a stream that must be closed. Therefore, use **nested try-with-resources** as shown above.

Do not return an `InputStream` obtained from `ZipFile` outside the scope where `ZipFile` has already been closed and expect to keep reading from it.

## 9. Comparing ZipInputStream and ZipFile

| Criterion | ZipInputStream | ZipFile |
|---|---|---|
| Source | Any suitable `InputStream` | A ZIP file |
| Traversal | Sequential from start to finish | Can select entries by name |
| Entry lookup | Must scan until found | `getEntry(name)` |
| Best suited for | Streaming/downloading archives or single-pass processing | On-disk ZIPs with selective multi-entry reads |
| Entry size known upfront | May be unknown | Usually available from the central directory |
| Writing new entries | No | No |
| Resource management | Close `ZipInputStream` | Close `ZipFile` and entry input streams |

Both APIs read and decompress entry contents. Do not choose solely by class name; check whether the source is a stream or a file and whether random access is needed.

## 10. ZIP FileSystem: Treating a ZIP as a File System

Java NIO.2 supports different `FileSystemProvider` implementations. The **ZIP File System Provider** implements a storage file system inside a ZIP archive.

Once opened, you can work as follows:

~~~text
Archive on disk:     backups/data.zip
                           |
                           v
                    ZIP FileSystem
                           |
                       getPath("/")
                           |
           +---------------+---------------+
           |                               |
       /docs/readme.txt                /config.txt
           |                               |
       Files.readString                 Files.copy
~~~

The difference is that `Path` objects from ZIPFS **belong to the ZIP file system**, not the operating system's default file system.

### 10.1. The jdk.zipfs Module

In a standard JDK, this provider resides in the **`jdk.zipfs`** module. It is a service-provider module offering a file-system provider, **not a third-party ZIP library dependency**.

However, when packaging a custom runtime image with `jlink`, do not assume this module is always present. If your application needs ZIPFS, ensure the runtime includes the appropriate provider; otherwise, opening a ZIP via `FileSystems` may throw `ProviderNotFoundException`.

The `java.util.zip` APIs live in `java.base` and do not require the ZIPFS provider to operate.

## 11. Creating a ZIP with FileSystems.newFileSystem

Example creating a new ZIP via `Path`/`Files` APIs:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public class CreateZipFileSystem {
    public static void main(String[] args) throws IOException {
        Path zipPath = Path.of("via-zipfs.zip");

        try (FileSystem zipfs = FileSystems.newFileSystem(
                zipPath,
                Map.of("create", "true"))) {

            Path docs = zipfs.getPath("/docs");
            Files.createDirectories(docs);

            Path readme = zipfs.getPath("/docs/readme.txt");
            Files.writeString(
                    readme,
                    "Data inside ZIPFS\n",
                    StandardCharsets.UTF_8
            );

            Path config = zipfs.getPath("/config.properties");
            Files.writeString(
                    config,
                    "active=true\n",
                    StandardCharsets.UTF_8
            );
        }

        System.out.println("Created ZIP via FileSystem");
    }
}
~~~

Explanation:

- `zipPath` is the ZIP path on the host file system.
- Environment `Map.of("create", "true")` instructs the provider to create the archive if it does not exist.
- `zipfs.getPath("/docs")` creates a path **inside the ZIP**.
- `Files.createDirectories` and `Files.writeString` operate on ZIPFS `Path` instances.
- Calling `close()` on `FileSystem` is vital to finalize the archive and release provider resources.

ZIPFS may need to rewrite or restructure the archive when closing or committing updates. Do not assume ZIP modification operations are atomic like a database transaction.

### 11.1. Creating New vs. Opening Existing ZIPs

For an **existing** ZIP, open without requesting creation:

~~~java
Path zipPath = Path.of("via-zipfs.zip");

try (FileSystem zipfs = FileSystems.newFileSystem(
        zipPath,
        Map.of())) {

    Path readme = zipfs.getPath("/docs/readme.txt");

    String text = Files.readString(
            readme,
            StandardCharsets.UTF_8
    );

    System.out.println(text);
}
~~~

For a nonexistent archive, `Map.of()` does not ask to create it. When running these examples, distinguish:

- The path to the archive on the real host file system.
- Paths inside the archive starting at the ZIPFS root, such as `/docs/readme.txt`.

### 11.2. Opening with a jar: URI

Besides the `Path` overload, you can use a URI with the `jar:` scheme for ZIP/JAR files:

~~~java
import java.net.URI;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.util.Map;

Path zip = Path.of("via-zipfs.zip").toAbsolutePath();
URI uri = URI.create("jar:" + zip.toUri());

try (FileSystem zipfs = FileSystems.newFileSystem(
        uri,
        Map.of())) {

    System.out.println(zipfs.getPath("/docs/readme.txt"));
}
~~~

The `Path` overload is usually simpler when you already have a `Path` to the ZIP file.

When using a URI, reopening a file system that is already open in the same runtime may throw `FileSystemAlreadyExistsException`. Manage lifecycles carefully, reuse when appropriate, and close in the right place.

## 12. Traversing, Reading, Editing, and Deleting with ZIPFS

Once ZIPFS is open, many familiar NIO operations apply.

### 12.1. Listing Files with Files.walk

~~~java
import java.io.IOException;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.stream.Stream;

public class ListZipFiles {
    public static void main(String[] args) throws IOException {
        try (FileSystem zipfs = FileSystems.newFileSystem(
                Path.of("via-zipfs.zip"),
                Map.of())) {

            Path root = zipfs.getPath("/");

            try (Stream<Path> paths = Files.walk(root)) {
                paths.filter(Files::isRegularFile)
                        .forEach(System.out::println);
            }
        }
    }
}
~~~

`Files.walk` returns a resource-backed `Stream<Path>`; close the stream with try-with-resources. Do not close only ZIPFS while ignoring the `Files.walk` stream if traversal is still active.

### 12.2. Copying a File from the Host File System into a ZIP

~~~java
import java.nio.file.StandardCopyOption;

Path destination = zipfs.getPath("/docs/notes.txt");

Files.createDirectories(destination.getParent());
Files.copy(
        Path.of("notes.txt"),
        destination,
        StandardCopyOption.REPLACE_EXISTING
);
~~~

This snippet assumes `zipfs` is open and `notes.txt` exists on the default file system.

### 12.3. Copying a File Out of a ZIP

~~~java
Path source = zipfs.getPath("/docs/readme.txt");
Path destination = Path.of("exported-readme.txt");

Files.copy(
        source,
        destination,
        StandardCopyOption.REPLACE_EXISTING
);
~~~

For a **known and trusted** ZIPFS path, this copy is straightforward. If the destination path is constructed from an **untrusted entry name**, validate against path traversal before writing to the host file system.

### 12.4. Moving and Deleting Entries

~~~java
Path oldFile = zipfs.getPath("/docs/notes.txt");
Path newFile = zipfs.getPath("/docs/notes-renamed.txt");

Files.move(
        oldFile,
        newFile,
        StandardCopyOption.REPLACE_EXISTING
);

Files.deleteIfExists(newFile);
~~~

Capabilities of `Files.move`, `Files.delete`, and metadata may depend on the provider. Do not assume all attributes, link types, or atomic-move guarantees of the default file system work identically in ZIPFS.

### 12.5. ZIPFS Is a View, Not an Extracted Directory

~~~text
Regular file:         C:\data\backup.zip
ZIPFS path:           /docs/readme.txt
Real file system:     C:\data\exported-readme.txt
~~~

Two `Path` objects can look like similar path strings yet belong to different providers. When constructing paths inside ZIPFS, use `zipfs.getPath(...)` rather than `Path.of(...)` on the default file system.

## 13. Encoding of Entry Names vs. File Contents

ZIP involves at least **two independent encoding concerns**:

1. **Entry names** such as `docs/giới-thiệu.txt`.
2. **Entry byte contents**, such as UTF-8 text.

When reading or writing entry names with `ZipInputStream`, `ZipOutputStream`, or `ZipFile`, Java provides constructors accepting a `Charset`.

Example:

~~~java
ZipOutputStream output = new ZipOutputStream(
        Files.newOutputStream(Path.of("documents.zip")),
        StandardCharsets.UTF_8
);
~~~

And when reading:

~~~java
ZipInputStream input = new ZipInputStream(
        Files.newInputStream(Path.of("documents.zip")),
        StandardCharsets.UTF_8
);
~~~

Modern Java defaults to UTF-8 for entry names in common ZIP constructors that do not specify a charset. For archives created by older tools using another code page, you may need to pass the appropriate charset. However, if an archive marks entry names as UTF-8 using the ZIP format's flag, Java honors that flag; passing a different charset does not always override the archive's encoding flag.

**The entry-name charset does not automatically transcode file contents.**

For example, decoding the name `docs/readme.txt` properly does not guarantee its contents are UTF-8. When reading text, know or determine the content's encoding:

~~~java
String text = new String(data, StandardCharsets.UTF_8);
~~~

For binary data like images, PDFs, or executables, **never convert through String**. Copy bytes via `InputStream` and `OutputStream`.

## 14. Safe Extraction: Zip Slip (Path Traversal)

A common security vulnerability arises when an application takes a ZIP entry name and uses it directly as an output path.

Suppose a ZIP contains an entry:

~~~text
../../outside.txt
~~~

If extracted without validation, this path can escape the target directory and overwrite files outside the intended area. This vulnerability is commonly called **Zip Slip**.

### 14.1. Bad Example to Avoid

~~~java
// UNSAFE: entry name may contain "../".
Path output = destinationDirectory.resolve(entry.getName());
Files.copy(zipInput, output);
~~~

Never trust that a ZIP archive was produced by a well-behaved tool or that entry names are sanitized.

### 14.2. Path Validation Principle

Assume `destinationDirectory` is an extraction directory controlled by the application:

~~~java
Path root = destinationDirectory
        .toAbsolutePath()
        .normalize();

String name = entry.getName();

Path target = root.resolve(name).normalize();

if (target.equals(root) || !target.startsWith(root)) {
    throw new IOException("Entry name escapes target directory");
}
~~~

This rule is the **minimum baseline**, yet is not enough to defeat all attack forms: a subpath might be an existing symbolic link pointing outside the target directory, or might be swapped by another process between checking and file creation.

For inputs from untrusted sources, also consider:

- Rejecting absolute entry names and names containing unexpected separators.
- Checking path components, especially pre-existing symbolic links.
- Using a fresh, private destination directory that untrusted actors cannot modify during extraction.
- Refusing to overwrite existing files unless business rules permit it.
- When defending against concurrent symbolic-link or race-condition attacks, using file-descriptor-relative directory access such as checking provider support for `SecureDirectoryStream` and designing operations accordingly.

## 15. Bounded Extraction for Size and Entry Count

Beyond Zip Slip, applications must account for **ZIP bombs**: archives that are tiny when compressed yet expand into massive amounts of data or contain excessive entry counts.

**Do not rely solely on `ZipEntry.getSize()` or declared compression ratios.** Count actual decompressed bytes and enforce appropriate bounds.

The example below demonstrates extracting a ZIP with `ZipInputStream` into a **trusted destination directory not concurrently modified by another actor**, while:

- Rejecting entry names that escape `root`.
- Rejecting backslash characters in entry names to avoid platform ambiguity.
- Checking for symbolic links along components inside the managed `root`.
- Using `CREATE_NEW` to prevent overwriting existing files.
- Limiting entry count, bytes per entry, and total decompressed bytes.

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public class BoundedZipExtractor {
    private static final int MAX_ENTRIES = 10_000;
    private static final long MAX_ENTRY_BYTES = 50L * 1024 * 1024;
    private static final long MAX_TOTAL_BYTES = 200L * 1024 * 1024;

    static void ensureNoSymlinks(Path root, Path target)
            throws IOException {
        if (Files.isSymbolicLink(root)) {
            throw new IOException("Root is a symbolic link: " + root);
        }

        Path cursor = root;
        for (Path component : root.relativize(target)) {
            cursor = cursor.resolve(component);
            if (Files.isSymbolicLink(cursor)) {
                throw new IOException(
                        "Path contains a symbolic link: " + cursor
                );
            }
        }
    }

    static void extract(Path sourceZip, Path destination)
            throws IOException {

        Path root = destination.toAbsolutePath().normalize();

        // Application must own root and prevent other processes
        // from modifying the target tree during extraction.
        Files.createDirectories(root);
        ensureNoSymlinks(root, root);

        int entries = 0;
        long totalBytes = 0;

        try (ZipInputStream zip = new ZipInputStream(
                Files.newInputStream(sourceZip),
                StandardCharsets.UTF_8)) {

            ZipEntry entry;
            byte[] buffer = new byte[8192];

            while ((entry = zip.getNextEntry()) != null) {
                if (++entries > MAX_ENTRIES) {
                    throw new IOException("ZIP has too many entries");
                }

                String name = entry.getName();

                if (name.isBlank()
                        || name.startsWith("/")
                        || name.indexOf('\\') >= 0) {
                    throw new IOException(
                            "Unacceptable entry name: " + name
                    );
                }

                Path target = root.resolve(name).normalize();
                if (target.equals(root) || !target.startsWith(root)) {
                    throw new IOException(
                            "Entry escapes root: " + name
                    );
                }

                if (entry.isDirectory()) {
                    ensureNoSymlinks(root, target);
                    Files.createDirectories(target);
                    ensureNoSymlinks(root, target);

                    // Valid directory entries contain no data.
                    // Avoid closeEntry() on unverified payload.
                    if (zip.read(buffer) != -1) {
                        throw new IOException(
                                "Directory entry contains data: " + name
                        );
                    }
                } else {
                    Path parent = target.getParent();

                    ensureNoSymlinks(root, parent);
                    Files.createDirectories(parent);
                    ensureNoSymlinks(root, parent);
                    ensureNoSymlinks(root, target);

                    if (Files.exists(
                            target, LinkOption.NOFOLLOW_LINKS)) {
                        throw new IOException(
                                "Path already exists: " + target
                        );
                    }

                    long entryBytes = 0;

                    try (OutputStream output = Files.newOutputStream(
                            target,
                            StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE)) {

                        int read;
                        while ((read = zip.read(buffer)) != -1) {
                            entryBytes += read;
                            totalBytes += read;

                            if (entryBytes > MAX_ENTRY_BYTES
                                    || totalBytes > MAX_TOTAL_BYTES) {
                                throw new IOException(
                                        "Decompression limit exceeded"
                                );
                            }

                            output.write(buffer, 0, read);
                        }
                    }
                }

                zip.closeEntry();
            }
        }
    }

    public static void main(String[] args) throws IOException {
        extract(
                Path.of("output.zip"),
                Path.of("unzipped")
        );
    }
}
~~~

These limits are illustrative, **not Java's default policy**. Production systems must choose quotas fitting data volumes, file counts, and system resources.

### 15.1. Limitations of the Basic Safety Example

This function assumes the **root path and its parent components are trusted** and that no adversarial process modifies paths during extraction. Calling `Files.isSymbolicLink` alone **does not eliminate race conditions** between checking and opening a file.

In addition:

- When an entry exceeds a limit, the partially written file may remain on disk.
- Limiting actual decompressed bytes does not automatically bound CPU time or deeply nested directory structures.
- A ZIP with duplicate entry names will be rejected because `CREATE_NEW` forbids overwriting.
- Critical systems should also bound name lengths, path depth, disk space, timeouts, extraction attempts, symbolic-link policies, and overall resource usage.
- For transaction-like behavior, extract into an **isolated, protected** temporary directory, validate completely, and then move results into place via an appropriate deployment strategy.

This does not contradict the example's purpose: it demonstrates necessary protective checks without claiming to be an unconditionally safe extractor for every threat model.

## 16. ZIPFS and Path Safety

ZIP FileSystem is convenient because it provides `Path`, yet that does not mean every file name from a ZIP is trustworthy.

If an application takes externally controlled entry names and builds paths on the real file system, apply the same root/normalize validation, symbolic-link checks, and size limits as with `ZipInputStream`.

With ZIPFS, reading inside an archive like:

~~~java
try (FileSystem zipfs = FileSystems.newFileSystem(
        Path.of("input.zip"), java.util.Map.of())) {

    Path candidate = zipfs.getPath("/docs/readme.txt");

    if (Files.isRegularFile(candidate)) {
        System.out.println(
                Files.readString(candidate, StandardCharsets.UTF_8)
        );
    }
}
~~~

is an example handling a **fixed path specified by the application**. If exporting all entries to the host, never turn arbitrary entry names into destination paths without validation.

Furthermore, a ZIPFS directory or a ZIP file opened for editing should not be concurrently modified on disk by multiple uncoordinated processes. Close the file system and verify the updated archive before publishing.

## 17. Memory Management, Reliability, and Performance

### 17.1. Stream Processing Instead of Loading Entire Files

For large files, replace:

~~~java
// Only suitable when content is known to be small:
byte[] bytes = input.readAllBytes();
~~~

with:

~~~java
try (InputStream input = zipFile.getInputStream(entry);
     OutputStream output = Files.newOutputStream(target)) {

    input.transferTo(output);
}
~~~

This snippet assumes `zipFile`, `entry`, and `target` are already validated, and is **not an example of extracting untrusted archives**. When you need to limit actual byte counts, use a buffered read loop with counters as shown in the previous section.

`InputStream.transferTo` streams bytes directly, avoiding holding the entire content in application memory.

### 17.2. Avoid Creating Archives Inside the Scanned Directory

If you are zipping `reports/` and simultaneously creating `reports/backup.zip`, traversal may encounter the archive being written, causing unexpected results or errors.

Place the output ZIP **outside the source tree**, or explicitly exclude the destination archive.

### 17.3. Closing Resources in the Proper Order

Per API:

- `ZipOutputStream`: close after finishing all entries.
- `ZipInputStream`: close when finished reading.
- `ZipFile`: close after all entry input streams have finished.
- ZIPFS `FileSystem`: close after all operations on `Path` inside the archive are done.
- `Files.walk(...)`: close the returned `Path` stream.

Using try-with-resources guarantees closing even on exceptions, avoiding leaked file handles or unfinalized archives.

### 17.4. CRC Does Not Replace Source Authentication

ZIP stores checksums to detect certain data errors. CRC-32 does not defend against an attacker deliberately tampering with contents.

If an application receives ZIPs for software updates or sensitive data, use proper source authentication such as digital signatures, cryptographic checksums from a trusted channel, or dedicated verification workflows. Never treat "decompression succeeded" as proof of safe content.

### 17.5. Scale and ZIPFS Updates

ZIPs can contain many entries. Full traversal, directory construction, or updating large archives can carry significant I/O and memory overhead.

For very large workloads:

- Measure compression and decompression times on real data.
- Use buffers and resource limits.
- Consider single-pass streaming if only sequential reading is needed.
- Consider `ZipFile` when only a subset of entries is needed.
- Use ZIPFS when tree-style manipulation genuinely adds value.
- Avoid assuming updating an entry via ZIPFS always takes constant time or is atomic.

## 18. Common Exceptions and Issues

| Symptom / exception | Possible cause | Resolution |
|---|---|---|
| `NoSuchFileException` | ZIP file or source file does not exist | Verify `Path` and file creation steps |
| `FileAlreadyExistsException` | Using `CREATE_NEW` when target file already exists | Choose another name or apply an intentional replacement policy |
| `ZipException` | Invalid ZIP, duplicate entry name on write, or corrupt metadata | Inspect the archive and writing flow |
| `ProviderNotFoundException` | No ZIP FileSystem provider in runtime | Check `jdk.zipfs` module and runtime image configuration |
| `FileSystemAlreadyExistsException` | File system URI already open in the same JVM | Reuse or manage ZIPFS lifecycle |
| `UnsupportedOperationException` | Provider does not support an operation or attribute | Choose operations supported by the provider |
| `AccessDeniedException` | Insufficient permissions on file/archive | Check permissions and file state |
| `SecurityException` | Environment access policy denies operation | Handle per environment security model |
| Output ZIP cannot be read | Stream not closed or failed mid-write | Ensure archive is finalized and clean up on failure |
| Garbled Vietnamese entry names | Entry-name encoding mismatch | Use UTF-8 for new ZIPs; determine charset of legacy ZIPs |
| Extraction writes outside directory | Path traversal / Zip Slip | Validate root, normalize, check symlinks, and restrict write permissions |
| Out of disk/RAM while extracting | ZIP bomb, oversized data, unbounded reads | Count actual decompressed bytes, bound entries/totals, quotas, and timeouts |

In typical ZIP code, handle `IOException` and appropriate specific exceptions from the invoked APIs. Never ignore error causes or treat a half-written archive as a valid result.

## 19. Practical Selection and Implementation Workflow

~~~text
                         Need to process ZIP?
                                |
                   +------------+------------+
                   |                         |
              Create ZIP               Read / edit ZIP
                   |                         |
           New ZIP from data          +------+------+
                   |                  |             |
           ZipOutputStream       Read stream   Existing ZIP file
                                      |             |
                               ZipInputStream   +---+--------+
                                                |            |
                                          Single entries  Tree ops
                                                |            |
                                             ZipFile       ZIPFS
~~~

A practical workflow:

1. **Identify source and trust level**: ZIP from users, the Internet, or application-generated files?
2. **Choose the right API**: sequential, entry lookup, or file-system style.
3. **Decide encoding**: default to UTF-8 for new ZIPs; verify text content encoding.
4. **Control paths**: reject absolute paths or `..` from untrusted inputs.
5. **Enforce resource limits**: entry count, decompressed bytes, depth, and archive size.
6. **Stream large data** instead of buffering everything.
7. **Close resources** with try-with-resources.
8. **Handle errors and cleanup**: never publish incomplete ZIP files or partially extracted directories.
9. **Test edge cases**: Unicode names, empty directories, duplicate entry names, corrupt ZIPs, huge payloads, and intentionally malicious archives.
10. **Do not conflate checksums with authentication**: evaluate digital signatures or source verification when required.

## 20. Putting It Together: Creating a ZIP, Reading Content, and Adding a File via ZIPFS

The following example demonstrates three ways of operating on the **same archive** in one program:

1. Creating a ZIP with `ZipOutputStream`.
2. Reading an entry with `ZipFile`.
3. Adding an entry via ZIPFS and verifying the result.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

public class ZipEndToEndDemo {
    public static void main(String[] args) throws IOException {
        Path archive = Path.of("end-to-end.zip");

        // 1. Create a new ZIP.
        try (ZipOutputStream zip = new ZipOutputStream(
                Files.newOutputStream(archive),
                StandardCharsets.UTF_8)) {

            zip.putNextEntry(new ZipEntry("docs/"));
            zip.closeEntry();

            zip.putNextEntry(new ZipEntry("docs/hello.txt"));
            zip.write("Hello Java 27\n"
                    .getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();
        }

        // 2. Read the required entry.
        try (ZipFile zip = new ZipFile(
                archive.toFile(),
                StandardCharsets.UTF_8)) {

            ZipEntry entry = zip.getEntry("docs/hello.txt");

            if (entry == null) {
                throw new IOException("Missing required entry");
            }

            try (InputStream input = zip.getInputStream(entry)) {
                String text = new String(
                        input.readAllBytes(),
                        StandardCharsets.UTF_8
                );
                System.out.print(text);
            }
        }

        // 3. Open existing ZIP as a FileSystem and add a file.
        try (FileSystem zipfs = FileSystems.newFileSystem(
                archive,
                Map.of())) {

            Path note = zipfs.getPath("/docs/note.txt");

            Files.writeString(
                    note,
                    "Written via ZIPFS\n",
                    StandardCharsets.UTF_8
            );
        }

        // 4. Confirm the new entry exists after closing ZIPFS.
        try (ZipFile zip = new ZipFile(
                archive.toFile(),
                StandardCharsets.UTF_8)) {

            System.out.println(
                    zip.getEntry("docs/note.txt") != null
            ); // true
        }
    }
}
~~~

Expected output:

~~~text
Hello Java 27
true
~~~

This example opens the ZIP via `Files.newOutputStream(archive)`, so if the file already exists, old content may be overwritten. In real applications, explicitly choose an overwrite policy or use `CREATE_NEW`/temporary files when data loss is unacceptable.

The program handles only small entries it created itself; do not use this code directly to extract untrusted archives.

## 21. Key Takeaways

- ZIP contains multiple **entries**; entry names should be relative paths using `/`.
- Use `ZipOutputStream` to create ZIPs, `ZipInputStream` for sequential reading, and `ZipFile` to fetch entries by name.
- Use **ZIPFS** when you want to apply `Path` and `Files` directly to ZIP contents.
- ZIPFS typically requires the `jdk.zipfs` provider in the runtime; custom runtime images may omit it.
- Properly close streams and file systems; a ZIP may only be finalized once the writer/file system closes.
- Use UTF-8 consistently when writing new ZIPs; distinguish entry-name encoding from entry-content encoding.
- STORED requires accurate size and CRC-32; CRC is not proof of authenticity.
- Do not load huge entries into RAM when buffered or streaming processing works.
- For untrusted ZIPs, defend against **Zip Slip**, symbolic links, and **ZIP bombs** via validation, byte limits, entry limits, and safe file-creation policies.
- ZIPFS does not automatically make extracting or writing to the host file system safe.
- Pick the API that fits the need rather than assuming one API is best everywhere.

## Official References

- [ZipInputStream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/ZipInputStream.html)
- [ZipOutputStream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/ZipOutputStream.html)
- [ZipFile — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/ZipFile.html)
- [ZipEntry — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/ZipEntry.html)
- [CRC32 — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/CRC32.html)
- [FileSystems — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystems.html)
- [FileSystem — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystem.html)
- [Files — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html)
- [SecureDirectoryStream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/SecureDirectoryStream.html)
- [Zip File System Provider (jdk.zipfs) — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.zipfs/module-summary.html)
