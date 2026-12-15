# Choosing Between `ZipFile` and ZIP Read/Write Streams in Java

## 1. Purpose and Scope

ZIP is an archive format consisting of multiple *entries* (files or directories), where each entry can be compressed individually. When working with ZIP in Java, choose the API based on the **data source** and **required access pattern**, rather than just the `.zip` file extension.

This lesson uses `java.util.zip`, `java.io`, and `java.nio.file`, which remain supported in modern Java; the complete example runs on **Java 17 or later**. The `ZipFile`, `ZipInputStream`, `ZipOutputStream`, and `ZipEntry` APIs remain appropriate for new applications. Do not use internal `sun.*` libraries, leak-prone manual resource closing, or obsolete techniques.

After this lesson, you should be able to distinguish reading a ZIP by entry name from sequential reading, understand I/O and memory costs, create a ZIP with an output stream, handle charsets, close resources properly, and protect your application when receiving ZIPs from external sources.

## 2. Choosing an API by Scenario

| Requirement | Recommended Choice | Reason |
| --- | --- | --- |
| You have a **ZIP file on disk** and want to look up `images/logo.png` by name, pick a few entries, or access entries repeatedly | `ZipFile` | Reads the ZIP central directory and retrieves entries by name; no need to sequentially decompress every preceding entry |
| You have an **`InputStream`** from an HTTP upload, network, or one-way data source; processing entries in order | `ZipInputStream` | Reads ZIP sequentially from a byte stream; does not require a ZIP file on disk |
| You want to **create a new ZIP** to write to disk or send over HTTP | `ZipOutputStream` | Writes each `ZipEntry`, compresses data, and finalizes the ZIP structure when closed |
| You need to traverse, copy, or modify archive contents like a file system | Consider the ZIP File System (`FileSystems.newFileSystem`) | Uses the `Path`/`Files` interface when file-system operations make more sense; unnecessary for simply reading a few entries |

**Rule of thumb:** need random access from a *file* → `ZipFile`; need to process an input *stream* sequentially → `ZipInputStream`; need to *create* a ZIP → `ZipOutputStream`. There is no single best API for all cases.

A ZIP can contain directory entries (usually with names ending in `/`) and file entries. `ZipEntry` provides the name, directory flag, and metadata such as size and CRC; it **does not hold all decompressed bytes in advance**.

## 3. `ZipFile`: Reading Entries from an Existing ZIP File

`ZipFile` opens a ZIP file on the file system and uses the directory at the end of the archive to locate entries. Typical operations:

- `getEntry("path/in/zip.txt")`: looks up by name, returning `null` if not found.
- `entries()` or `stream()`: lists entries; this iterates over **metadata**, and does not mean all inner file contents have been read.
- `getInputStream(entry)`: opens a stream to read the decompressed bytes of that specific entry.
- `close()`: releases resources and closes associated entry streams.

`ZipFile` is convenient when an application reads a configuration file inside a very large ZIP, needs to display a file listing, or repeatedly accesses multiple entries. Random access here is **by entry**; it does not mean you can seek to an arbitrary position within the *decompressed* content of a single entry.

Common pattern:

```java
try (ZipFile zip = new ZipFile(zipPath.toFile(), StandardCharsets.UTF_8)) {
    ZipEntry entry = zip.getEntry("config/app.properties");
    if (entry == null || entry.isDirectory()) {
        throw new FileNotFoundException("Missing config/app.properties in ZIP");
    }
    try (InputStream in = zip.getInputStream(entry)) {
        // Read the entry using a buffer or transfer it to an OutputStream.
        in.transferTo(destination);
    }
}
```

This is an **illustrative snippet**, assuming `zipPath` and `destination` are already declared, and `destination` is managed by the caller. When reading untrusted data, you must limit the number of decompressed bytes; `transferTo` does not enforce a limit on its own.

**Limitation:** `ZipFile` requires a file to open (via `File` or a string path) and does not directly accept an arbitrary `InputStream`; it is also not an API for adding entries and rewriting a ZIP.

## 4. `ZipInputStream`: Sequential Reading from a Byte Stream

`ZipInputStream` wraps an `InputStream` containing ZIP-formatted content. In each loop iteration:

1. `getNextEntry()` advances to the next entry; returns `null` when exhausted.
2. Check `entry.isDirectory()` before processing file data.
3. Call `read(...)` to read the **content of the current entry** until `-1`; pass the bytes to processing or storage.
4. `closeEntry()` finishes the current entry before moving on.

The key point is that `ZipInputStream` **cannot look up directly by name**. To find `config/app.properties`, you must iterate through entries until you encounter it; preceding entries are still read/skipped in order. If your requirement involves repeatedly querying multiple entries in the same file, `ZipFile` is usually better.

During sequential reading, entry metadata may be **incomplete**: `getSize()` and `getCompressedSize()` may return `-1` because the information is not present in the header currently being read. Do not rely on these values as the sole security limit; **count the actual decompressed bytes** while reading.

`ZipInputStream` is especially useful when a server receives a ZIP via an `InputStream` and processes each file once, or when the data source does not support random access. If the business logic needs to look up multiple entries by name or reuse the archive, you can save the input stream to a **size-bounded** temporary file and then open it with `ZipFile`.

## 5. `ZipOutputStream`: Creating a ZIP Entry by Entry

`ZipOutputStream` wraps a destination `OutputStream`. For each file to include in the archive:

1. Create a `ZipEntry` with a **relative path inside the ZIP**, preferring `/`.
2. Call `putNextEntry(entry)`.
3. Write bytes with `write(...)` or `InputStream.transferTo(zipOut)`.
4. Call `closeEntry()`; repeat for other entries.
5. Call `close()` (via try-with-resources) to write the complete ZIP structure and release resources.

Examples of valid entry names: `docs/readme.txt`, `photos/2026/photo.jpg`. Entry names are **not** absolute destination paths; avoid putting server paths or secrets into the archive.

`ZipOutputStream` does not modify an open `ZipFile` in place. When you need to change a ZIP's contents, the simple, safe approach is to create a new ZIP with the desired entries, verify it, and then replace the old archive; or consider the ZIP File System if requirements and environment fit.

Closing `ZipOutputStream` also closes the wrapped `OutputStream`. If the caller still owns and needs to continue using the underlying stream (for example, a response stream), design a clear resource management contract; do not close a stream managed by another component by default.

## 6. Runnable Example: Creating a ZIP and Reading It Two Ways

The following program creates a small archive, reads an entry directly by name with `ZipFile`, and then reads sequentially from the same file with `ZipInputStream`. It uses `readAllBytes()` **only to print a very small string**; for large data, read in chunks as shown in the next section.

Save as **`ZipChoiceDemo.java`**:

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

public class ZipChoiceDemo {
    public static void main(String[] args) throws IOException {
        Path archive = Files.createTempFile("zip-choice-", ".zip");

        try {
            // A. Create a ZIP containing one directory and one file.
            try (ZipOutputStream out = new ZipOutputStream(
                    Files.newOutputStream(archive), StandardCharsets.UTF_8)) {
                out.putNextEntry(new ZipEntry("docs/"));
                out.closeEntry();

                out.putNextEntry(new ZipEntry("docs/readme.txt"));
                out.write("Hello ZIP!\n".getBytes(StandardCharsets.UTF_8));
                out.closeEntry();
            }

            // B. Read an entry directly by name.
            try (ZipFile zip = new ZipFile(archive.toFile(), StandardCharsets.UTF_8)) {
                ZipEntry entry = zip.getEntry("docs/readme.txt");
                if (entry == null) {
                    throw new IOException("docs/readme.txt not found");
                }
                try (InputStream in = zip.getInputStream(entry)) {
                    String text = new String(in.readAllBytes(), StandardCharsets.UTF_8);
                    System.out.println("ZipFile: " + text.strip());
                }
            }

            // C. Read sequentially from an InputStream containing a ZIP.
            try (ZipInputStream in = new ZipInputStream(
                    Files.newInputStream(archive), StandardCharsets.UTF_8)) {
                ZipEntry entry;
                while ((entry = in.getNextEntry()) != null) {
                    if (!entry.isDirectory()) {
                        String text = new String(in.readAllBytes(), StandardCharsets.UTF_8);
                        System.out.println("ZipInputStream: "
                                + entry.getName() + " -> " + text.strip());
                    }
                    in.closeEntry();
                }
            }
        } finally {
            Files.deleteIfExists(archive);
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 ZipChoiceDemo.java
java ZipChoiceDemo
```

Expected output:

```text
ZipFile: Hello ZIP!
ZipInputStream: docs/readme.txt -> Hello ZIP!
```

In step B, `getEntry` locates the entry directly via the archive directory. In step C, the program passes `docs/` before reaching `docs/readme.txt` in stream order. Both decompress content only when actually read; there is no need to extract the entire ZIP to a directory beforehand.

## 7. Reading Large Data Without Holding Everything in RAM

For large entries, avoid `readAllBytes()` and avoid converting all content into a `String`. Use a fixed-size buffer, for example:

```java
// Snippet: in is the InputStream of the current entry,
// out is an already-open destination OutputStream; the caller manages closing both streams.
byte[] buffer = new byte[8192];
int n;
while ((n = in.read(buffer)) != -1) {
    out.write(buffer, 0, n);
}
```

This pattern applies to both `ZipFile.getInputStream(entry)` and `ZipInputStream` while inside an entry. An ~8 KiB buffer avoids allocating based on file size; memory consumption **does not scale linearly with entry size** if the destination itself also processes data in a streaming manner.

Before choosing an API, consider I/O and read counts:

- Only need one entry in a ZIP on disk: `ZipFile` usually avoids scanning unrelated entries.
- Want to process all entries **once** as data arrives over the network: `ZipInputStream` is more natural and may avoid saving a temporary archive.
- Need to generate a downloadable file: `ZipOutputStream` writes the ZIP directly to the destination, though you must consider what happens if an error occurs mid-way or the receiver disconnects.
- When sizes are large: all three can be combined with `InputStream`/`OutputStream` and buffering, as long as you do not accumulate all bytes in memory.

## 8. Safety and Correctness with Untrusted ZIPs

### 8.1. Blocking Zip Slip Before Extracting to Disk

`ZipEntry` names are controlled by the sender. If `../../outside.txt` is joined directly to the destination directory, the program may write outside the permitted directory. Validate paths **before creating files/directories**:

```java
// Snippet: destinationRoot and entry are available in the extraction method.
// Only handles path names; see symlink notes below.
Path root = destinationRoot.toAbsolutePath().normalize();
Path output = root.resolve(entry.getName()).normalize();
if (!output.startsWith(root)) {
    throw new IOException("ZIP entry is outside destination directory: " + entry.getName());
}
```

This check is **necessary but not sufficient** when the destination directory contains existing symbolic links or can be modified by another process. For untrusted archives, extract into a fresh, isolated directory, control symlinks and write permissions, avoid overwriting existing files, and only then move verified files to their final destination. You must also account for absolute paths, special characters, duplicate names, and differences in the target operating system.

### 8.2. Resource Limits to Mitigate ZIP Bombs

A small compressed ZIP can expand into massive amounts of data. Enforce business-appropriate limits on **entry count**, **total input bytes**, **decompressed bytes per entry**, **total decompressed bytes**, and processing time. Count bytes **while reading** rather than relying solely on `entry.getSize()` (which may be unknown or untrustworthy), and abort and clean up temporary files when limits are exceeded. For network streams, also enforce application-layer request/timeout limits.

When a corrupt archive is detected, do not accept partially extracted output as valid data. Use a temporary directory and only publish results after reading and verification succeed completely.

### 8.3. Charset, Entry Names, and Stream Ownership

- The modern default is **UTF-8** for entry names; you can pass `StandardCharsets.UTF_8` explicitly when reading/writing. If receiving an archive created with another encoding, only choose the corresponding `Charset` when you actually know the source encoding; some ZIPs set the UTF-8 flag, causing the custom charset not to be used for entry names.
- **Entry names and entry contents are two separate encoding concerns.** A `.txt` file inside may use its own charset; `ZipInputStream`/`ZipFile` does not automatically transcode content.
- Use **try-with-resources** with `ZipFile`, `ZipInputStream`, and `ZipOutputStream`. Closing a ZIP stream closes the wrapped underlying stream; make it clear who is responsible for closing.
- Check `getEntry(...) == null`, distinguish directory entries, handle `IOException`/`ZipException`, and do not assume every `.zip` file is valid.
- Standard `java.util.zip` serves ordinary ZIPs; do not assume these APIs natively support opening/writing password-protected ZIP archives. If your product requires encryption support, evaluate a well-maintained library and specific security requirements.

## 9. Common Mistakes

| Mistake | How to Fix |
| --- | --- |
| Using `ZipInputStream` to look up arbitrary entry names repeatedly | Switch to `ZipFile` if the archive is on disk and needs lookup by name |
| Using `ZipFile` directly when you only have an `InputStream` | Process sequentially with `ZipInputStream`, or save to a size-bounded temporary file and open `ZipFile` |
| Thinking `ZipEntry` already holds the entire content | Open the stream and read the actual bytes; metadata only describes the entry |
| Using `readAllBytes()` for an archive/entry of unknown size | Use a buffer loop with a byte limit |
| Assuming `getSize()` is always positive and accurate while streaming | Expect `-1`; measure actual size during decompression |
| Appending `entry.getName()` directly to the destination path | Check for traversal, symlinks, overwrites, and restrict write permissions |
| Forgetting `closeEntry()`, `close()`, or failing to finalize output ZIP | Use try-with-resources, close each entry, and handle errors explicitly |
| Using Windows `\`-dependent entry names | Normalize relative names inside ZIP with `/` |
| Assuming ZIP implies trusted or encrypted content | Verify source, quotas, content, and choose a dedicated encryption solution if needed |

## 10. Scenarios to Test Your Choice

1. **A service receives a ZIP via request body**, each entry is a record to import, processed once: choose **`ZipInputStream`**, process sequentially, and enforce quotas.
2. **A desktop application has a `manuals.zip` file** and only wants `vi/intro.md` by name: choose **`ZipFile`** and `getEntry`.
3. **An API needs to package multiple reports into one downloadable file**: choose **`ZipOutputStream`**, call `putNextEntry`, and write each report.
4. **A system needs to read multiple entries from an uploaded ZIP**, without needing to write to disk yet: if sequential processing works, use `ZipInputStream`; if random lookups by name are needed, consider a quota-bounded temp file and then `ZipFile`.
5. **A user-uploaded ZIP will be extracted to a directory**: choosing the read API is only the first step; you must combine path checks, symlink control, byte/entry quotas, and handling of incomplete results.

## 11. Official API Documentation

- [`ZipFile` — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/ZipFile.html)
- [`ZipInputStream` — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/ZipInputStream.html)
- [`ZipOutputStream` — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/ZipOutputStream.html)
- [`ZipEntry` — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/ZipEntry.html)

**Decision criteria:** whether the source is a *file or stream*; whether you need *lookup by name or single-pass processing*; whether the goal is *reading or creating a ZIP*. Once chosen, any path handling external ZIP data must still control resources, path names, and I/O lifecycle.
