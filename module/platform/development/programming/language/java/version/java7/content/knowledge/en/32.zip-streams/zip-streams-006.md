# Managing ZIP Resources with try-with-resources

## Objective

In Java, reading and writing ZIPs typically holds OS resources such as file handles and I/O streams. If an error occurs mid-processing and streams are not closed, a program can leak resources or produce an incomplete ZIP file. `try-with-resources`, introduced in Java 7 and still recommended today, automatically closes `AutoCloseable` objects when exiting the `try` block.

This lesson focuses on safely using `ZipInputStream`, `ZipOutputStream`, and `ZipFile`, distinguishing closing a single entry from closing the entire ZIP, understanding exceptions during resource closing, and applying basic safeguards when extracting ZIPs. The sample programs run on **JDK 17+** and use APIs appropriate for modern Java.

## 1. Distinguishing ZIP Resources from ZipEntry

| Object | When to Use? | Lifecycle Management |
| --- | --- | --- |
| `ZipInputStream` | Reading entries of a ZIP **sequentially** from an `InputStream`, including ZIPs from a network or stream. | Implements `Closeable`: place in `try (...)`; `close()` also closes the underlying source owned by the wrapper. |
| `ZipOutputStream` | Writing entries one by one to create a ZIP. | Implements `Closeable`: `close()` finalizes the ZIP structure and closes the underlying destination stream. |
| `ZipFile` | Opening a ZIP file on disk, looking up entries by name, or iterating entries. | Implements `Closeable`: place `ZipFile` in `try (...)`; close each entry's individual input stream when finished. |
| `ZipEntry` | Holds name, entry type, size, CRC, timestamps, and related metadata. | Does not implement `AutoCloseable`, so **do not place it** in the `try` resource list. |
| Content `InputStream`/`OutputStream` | Reading entry data or writing data to a file. | Close with `try-with-resources` if the method creates and owns the stream. |

Two commonly confused calls:

- `closeEntry()`: finishes only the **currently active entry**. For `ZipInputStream`, unread bytes of the current entry are skipped before advancing to the next entry; for `ZipOutputStream`, the current entry is finalized.
- `close()`: closes the **ZIP object**. For `ZipOutputStream`, this also writes the final archive directory records. `flush()` or `closeEntry()` does not replace calling `close()` on the entire ZIP.

`ZipInputStream`/`ZipOutputStream` are *wrapper streams*. When writing `new ZipInputStream(Files.newInputStream(path))`, normally place **ZipInputStream** in `try-with-resources`; closing the wrapper closes the wrapped file stream, so you do not need to declare that same stream again just to close it. If the input stream is owned by the caller, clearly agree on who is responsible for closing it before wrapping it in a ZIP stream.

## 2. How Does try-with-resources Work?

Syntax:

```java
try (ZipInputStream zip = new ZipInputStream(Files.newInputStream(zipPath))) {
    // Read entries.
} // zip.close() runs automatically even if the try block throws an exception.
```

The snippet above is **illustrative code inside a method** that already has a `Path zipPath` variable and handles or declares `throws IOException`.

- Resource objects must implement `AutoCloseable`. Upon leaving the `try` block, Java automatically calls `close()` whether execution finishes normally, hits `return`, or throws an exception.
- Multiple resources declared in the same `try` are **closed in reverse order**: with `try (A a = ...; B b = ...)`, `b` is closed first, then `a`.
- When both the `try` body and `close()` throw errors, the body's error is the primary exception; the closing error becomes a *suppressed exception*, accessible via `getSuppressed()`. If the body succeeds but `close()` fails, the closing error is thrown normally.
- `catch` and `finally` blocks on a `try-with-resources` statement execute after all resources have been closed.
- Java 7 required declaring resources directly inside the `try` parentheses. Since Java 9, previously declared variables may be used if they are `final` or `effectively final`. Both forms remain supported today.

`try-with-resources` only handles **closing resources**; it does not handle `IOException` itself. Methods must still catch or propagate exceptions as required.

## 3. Complete Example: Creating a ZIP and Reading It Back

The file **`ZipResourcesDemo.java`** below creates a temporary ZIP containing `docs/` and `docs/hello.txt`, reads it sequentially with `ZipInputStream`, reads by name with `ZipFile`, and then deletes the temporary file. Code runs on JDK 17+.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

public class ZipResourcesDemo {
    public static void main(String[] args) throws IOException {
        Path zipPath = Files.createTempFile("zip-resources-", ".zip");
        try {
            writeZip(zipPath);
            readSequentially(zipPath);
            readByName(zipPath);
        } finally {
            Files.deleteIfExists(zipPath);
        }
    }

    private static void writeZip(Path zipPath) throws IOException {
        try (ZipOutputStream zip = new ZipOutputStream(
                Files.newOutputStream(zipPath), StandardCharsets.UTF_8)) {
            ZipEntry dir = new ZipEntry("docs/");
            dir.setMethod(ZipEntry.STORED);
            dir.setSize(0);
            dir.setCrc(0);
            zip.putNextEntry(dir);
            zip.closeEntry();

            zip.putNextEntry(new ZipEntry("docs/hello.txt"));
            zip.write("Hello ZIP!".getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();
        }
        System.out.println("ZIP created");
    }

    private static void readSequentially(Path zipPath) throws IOException {
        try (ZipInputStream zip = new ZipInputStream(
                Files.newInputStream(zipPath), StandardCharsets.UTF_8)) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if (!entry.isDirectory()) {
                    String text = new String(zip.readAllBytes(), StandardCharsets.UTF_8);
                    System.out.println("Sequential read: " + entry.getName() + " = " + text);
                }
                zip.closeEntry();
            }
        }
    }

    private static void readByName(Path zipPath) throws IOException {
        try (ZipFile archive = new ZipFile(zipPath.toFile(), StandardCharsets.UTF_8)) {
            ZipEntry entry = archive.getEntry("docs/hello.txt");
            if (entry == null) {
                throw new IOException("Missing docs/hello.txt");
            }
            try (InputStream input = archive.getInputStream(entry)) {
                String text = new String(input.readAllBytes(), StandardCharsets.UTF_8);
                System.out.println("Direct read: " + text);
            }
        }
    }
}
```

Compile and run (save source file as UTF-8):

```bash
javac -encoding UTF-8 ZipResourcesDemo.java
java ZipResourcesDemo
```

Output when the terminal displays UTF-8:

```text
ZIP created
Sequential read: docs/hello.txt = Hello ZIP!
Direct read: Hello ZIP!
```

### Explaining Each Resource

1. In `writeZip`, `ZipOutputStream` owns the `OutputStream` returned by `Files.newOutputStream`. `closeEntry()` finishes the directory entry and then the file entry; upon exiting `try`, `zip.close()` finalizes the archive and closes the underlying output stream. The directory entry is marked `STORED` with size and CRC 0 to avoid compressing empty content.
2. In `readSequentially`, `getNextEntry()` advances through each entry in order, returning `null` at the end. After reading, `closeEntry()` marks the end of the current entry. Upon exiting `try`, both `ZipInputStream` and the file source are closed.
3. In `readByName`, `ZipFile` looks up `docs/hello.txt` directly; the stream obtained from `getInputStream(entry)` is closed in a nested `try` **before** `ZipFile` closes. `ZipFile.close()` also closes entry streams it created, but explicitly closing each stream makes the lifecycle clear and releases it sooner.
4. `Files.createTempFile` avoids filename collisions; `finally` in `main` cleans up the **temporary file**, not as a replacement for `try-with-resources` closing streams.

In this example, `readAllBytes()` is reasonable because the content is short and self-generated. **Do not use unbounded `readAllBytes()`** to extract large payloads or ZIPs from untrusted sources: use a buffer and limits as shown in the next section. Java 17+ has `InputStream.readAllBytes()` and `Path.of(...)`; those APIs were not in original Java 7, though they are widely used in modern Java.

### Choosing an API by Need

- **ZipInputStream:** need sequential reading or the ZIP source is a stream.
- **ZipFile:** ZIP is already on disk and you need to retrieve an entry by name or access non-sequentially.
- **ZipOutputStream:** creating an archive. Only use the output ZIP file after the `try` block finishes successfully.

## 4. Exceptions, Stream Ownership, and Partially Written Files

### Avoiding Losing the Root Error

```java
try (ZipFile archive = new ZipFile(zipPath.toFile())) {
    // Process ZIP.
} catch (IOException e) {
    System.err.println("Cannot read ZIP: " + e.getMessage());
    for (Throwable suppressed : e.getSuppressed()) {
        System.err.println("Additional error while closing: " + suppressed);
    }
    throw e;
}
```

This is an **illustrative snippet inside a method** with `zipPath` and `throws IOException`. When an error occurs, never use `catch (Exception e) { }` to swallow the exception and report success. Report or propagate it so the caller can handle it, and log `getSuppressed()` when helpful.

When closing a `ZipInputStream` or `ZipOutputStream`, the wrapper typically closes the underlying source/destination stream too. An API receiving an external `InputStream` must state *ownership* clearly: if the caller expects to keep using the stream after the method returns, do not close it unilaterally; redesign the ownership boundary or use an appropriate wrapper.

**Note when creating ZIPs:** `try-with-resources` ensures streams are closed, but if a disk error or source-data error occurs mid-write, the output ZIP file may still be invalid. For important data, write to a temporary file on the same filesystem, publish/rename only after the `try` block succeeds, and delete the temporary file on error. If atomic replacement is needed, also handle filesystems that do not support `Files.move(..., ATOMIC_MOVE)`.

## 5. Safe Extraction with try-with-resources

Properly closing streams is not enough when a ZIP comes from users or untrusted sources. Watch out for:

- **ZIP Slip:** entries like `../outside.txt` or absolute paths can write outside the destination directory. Always `resolve`, `normalize`, check `startsWith(root)`, and account for symlinks/races.
- **ZIP bomb:** a ZIP can decompress into vast amounts of data. Count entries and actual bytes, limiting per-file and total size. `ZipEntry.getSize()` may return `-1` or be untrustworthy; do not rely solely on metadata.
- **Overwrites:** avoid writing over existing files unless there is an explicit policy; extracting into a new trusted directory is safer.
- **Memory:** copy using a small buffer rather than holding entire contents in RAM.

Example **`SafeZipExtract.java`** (JDK 17+) extracts into a **new, non-existent directory** under a trusted parent directory that cannot be modified concurrently by others. It demonstrates closing each `OutputStream` individually and then closing `ZipInputStream`, capping extracted counts/sizes, and rejecting dangerous paths.

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public class SafeZipExtract {
    private static final int MAX_ENTRIES = 1_000;
    private static final long MAX_FILE_BYTES = 20L * 1024 * 1024;
    private static final long MAX_TOTAL_BYTES = 100L * 1024 * 1024;

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            System.err.println("Usage: java SafeZipExtract archive.zip new-directory");
            return;
        }
        extract(Path.of(args[0]), Path.of(args[1]));
        System.out.println("Extraction complete");
    }

    static void extract(Path zipPath, Path outputDir) throws IOException {
        Path root = outputDir.toAbsolutePath().normalize();
        Files.createDirectory(root); // New directory under a trusted parent.

        long totalBytes = 0;
        int entryCount = 0;
        byte[] buffer = new byte[8192];

        try (ZipInputStream zip = new ZipInputStream(
                Files.newInputStream(zipPath), StandardCharsets.UTF_8)) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if (++entryCount > MAX_ENTRIES) {
                    throw new IOException("Too many entries in ZIP");
                }
                String name = entry.getName();
                if (name.isBlank() || name.indexOf('\\') >= 0) {
                    throw new IOException("Invalid entry name: " + name);
                }
                Path target = root.resolve(name).normalize();
                if (!target.startsWith(root) ||
                        (target.equals(root) && !entry.isDirectory())) {
                    throw new IOException("Blocked ZIP Slip: " + name);
                }

                if (entry.isDirectory()) {
                    Files.createDirectories(target);
                } else {
                    Files.createDirectories(target.getParent());
                    long fileBytes = 0;
                    try (OutputStream out = Files.newOutputStream(
                            target, StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE)) {
                        int count;
                        while ((count = zip.read(buffer)) != -1) {
                            if (count > MAX_FILE_BYTES - fileBytes ||
                                    count > MAX_TOTAL_BYTES - totalBytes) {
                                throw new IOException("Extraction limit exceeded");
                            }
                            out.write(buffer, 0, count);
                            fileBytes += count;
                            totalBytes += count;
                        }
                    }
                }
                zip.closeEntry();
            }
        }
    }
}
```

Compile and run (`extracted-new` must **not exist yet**, while its parent directory must exist):

```bash
javac -encoding UTF-8 SafeZipExtract.java
java SafeZipExtract archive.zip extracted-new
```

**Why do these checks matter?** `Files.createDirectory(root)` rejects an existing target; `CREATE_NEW` rejects overwrites; `normalize()/startsWith()` blocks paths escaping root; quota counters update on each `read(buffer)` call rather than relying on byte counts declared in the ZIP. When an entry fails, the inner `try` still closes the output file; finally, the outer `try` closes the ZIP.

This example assumes a **trusted parent directory with controlled permissions**. If another party can create/modify symlinks or directories concurrently, comparing `normalize()/startsWith()` alone is not enough to prevent symlink or race attacks; isolate the extraction directory, restrict OS permissions, and consider `SecureDirectoryStream` where supported. If extraction fails, the new directory may hold **partially written** files: treat the run as failed, clean up the temp area, and publish data only after full processing. In production, tune entry/byte limits to system resources; disk quotas and timeouts may also be required.

`java.util.zip` handles standard ZIPs; do not assume it supports every password/encryption scheme. ZIP contents are not authenticated by CRC checks alone: for distribution packages with trust requirements, verify origin/signatures/trusted checksums before use.

## 6. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Calling only `closeEntry()`, not closing the whole ZIP | Stream leaks; output ZIP may lack terminating central directory. | Place `ZipInputStream`/`ZipOutputStream` in `try-with-resources`. |
| Putting `ZipEntry` inside `try (...)` | `ZipEntry` is not `AutoCloseable`. | Manage only the ZIP object and actually opened streams. |
| Reading large ZIPs with `readAllBytes()` | Can exhaust RAM. | Copy with a buffer and cap decompressed bytes. |
| Getting remaining bytes via `ZipInputStream.available()` | `available()` is not the remaining data size. | Read until `read(...)` returns `-1`. |
| Concatenating `entry.getName()` directly onto the destination path | Can enable path traversal. | Normalize and validate paths; control symlinks. |
| Closing `ZipFile` before entry streams | Entry streams can no longer be read. | Nest the entry stream's `try` **inside** `ZipFile`'s `try`. |
| Ignoring `IOException` and close errors | Can mask a corrupt ZIP. | Handle or propagate errors; inspect `suppressed` errors when needed. |
| Treating `flush()` as finalizing the ZIP | Missing archive finalization step. | Close `ZipOutputStream` or call `finish()` per ownership rules. |
| Arbitrarily closing a caller-supplied stream | Caller may need to keep using the stream. | Define ownership and closing responsibility explicitly. |

## 7. Practice Exercises

1. Add `docs/readme.txt` in `ZipResourcesDemo`, and observe the `getNextEntry()` loop print both files. Explain why each file has its own `closeEntry()` while the whole ZIP closes only once.
2. After `putNextEntry(...)`, intentionally throw an `IOException`. Verify resources still close on error and explain why an incomplete ZIP must not be published.
3. Look up a second entry with `ZipFile`, use `try (InputStream input = archive.getInputStream(entry))`, and analyze the close order of `input` and `archive`.
4. Create a test ZIP containing an entry `../outside.txt`; confirm `SafeZipExtract` rejects it. Use a **new target directory** for each run.
5. Lower `MAX_FILE_BYTES` below an entry's size. Observe the error and propose how to clean up partially extracted files.

## 8. Current Reference Documentation

- [Java SE 21 — ZipInputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipInputStream.html): `getNextEntry()`, `closeEntry()`, `read(...)`, `close()`.
- [Java SE 21 — ZipOutputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipOutputStream.html): `putNextEntry()`, `closeEntry()`, `finish()`, `close()`.
- [Java SE 21 — ZipFile](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipFile.html): `getEntry()`, `getInputStream()`, and closing a ZIP.
- [Java Language Specification 14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20.3): resource-closing rules and suppressed exceptions.

**Remember:** `try-with-resources` manages the lifecycle of the **entire ZIP object**; `closeEntry()` manages **each entry**. For untrusted ZIPs, combine resource closing, path validation, and decompressed data limits.
