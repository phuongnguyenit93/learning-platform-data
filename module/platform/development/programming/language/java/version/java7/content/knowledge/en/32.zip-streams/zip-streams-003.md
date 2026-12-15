# Unicode Names, Metadata, and Interoperability Across ZIP Tools in Java 7+

## 1. Purpose and Scope

A ZIP file may extract cleanly yet have corrupted Vietnamese diacritics in filenames, shifted timestamps, or lost file attributes when transferred between Java, Windows, macOS, Linux, and various archivers. The cause usually lies in **how entry names and metadata are written**, not in the DEFLATE algorithm.

After this lesson, you will be able to:
- Create and read ZIPs containing Unicode file/directory names using `java.util.zip` APIs still used today.
- Understand the role of UTF-8, the EFS flag, metadata fields, and limitations when exchanging ZIPs across tools.
- Distinguish **entry name** encoding errors from **file content** encoding errors, test interoperability, and safely handle path names during extraction.

Constructors accepting `Charset` appeared in Java 7 and remain useful in modern Java. The complete example below runs on Java 17+; `ZipEntry`'s `FileTime` timestamp APIs appeared in Java 8 and are explicitly noted to avoid confusion with APIs available in Java 7.

## 2. Entry Names in ZIP: Java Strings vs. Bytes Stored in the Archive

A ZIP is a container of **entries** (files or directories). Each entry has a name and metadata in its *local file header*; at the end of the archive is the *central directory* for looking up entries. Names are stored as **bytes**, whereas `ZipEntry.getName()` returns a Unicode `String` after the library decodes those bytes.

For example, the name `báo cáo/Đà Nẵng-📄.txt` contains accented characters, a space, and an emoji. If the writer encodes the name as UTF-8 but the reader interprets it using a different charset, the file content may remain intact while the displayed name is garbled. Changing the **content** reading charset will not fix this error.

### The EFS Flag (general-purpose bit flag, bit 11)

According to the ZIP specification, when **bit 11/EFS is enabled**, the entry name and associated comment must be encoded in UTF-8. When this bit is not set, you cannot tell for certain which charset created the archive just by inspecting the decoded name; in practice, archives from various tools use the encoding of their creation environment.

In Java:
- `new ZipOutputStream(out)` and `new ZipOutputStream(out, StandardCharsets.UTF_8)` use UTF-8 for names and comments. With UTF-8, the JDK writes the appropriate UTF-8 language encoding flag.
- `new ZipInputStream(in)` and `new ZipFile(file)` read names using UTF-8 by default.
- `ZipInputStream(in, charset)` and `ZipFile(file, charset)` let you choose the charset for entries **without EFS enabled**. When an entry has EFS enabled, the passed charset **does not override UTF-8**. The `Charset` overloads were added in Java 7.
- The entry name charset is **independent** of the payload charset: inner text must still be written/read with its own charset, such as `StandardCharsets.UTF_8`.

**Recommended convention for new ZIPs:** UTF-8 + EFS, naming entries as relative paths with `/`. Only configure a different charset when you have evidence of the archive source and its actual encoding; do not use the OS default charset as a general assumption.

### Unicode Path/Comment Extra Fields

Some tools write `0x7075` (Info-ZIP Unicode Path) or `0x6375` (Unicode Comment) extra fields to store UTF-8 names/comments alongside a differently encoded name field. These are **extra fields**, distinct from the EFS flag. `java.util.zip` recognizes EFS but does not automatically use these Info-ZIP Unicode fields to fix names; consequently, a ZIP that displays properly in one archiver may still show garbled names when opened with `ZipFile`. If an integration pipeline must handle such ZIPs, clarify interoperability requirements and use a library with explicit support (such as Apache Commons Compress), rather than guessing encodings.

You do not need to proactively generate Unicode extra fields when already using UTF-8 names and EFS, unless a verified partner system requirement demands it. Nor does EFS specify file content encoding or validate data integrity.

## 3. Which API for Which Case?

| API | When to Use | Notes on Names and Metadata |
| --- | --- | --- |
| `ZipOutputStream` | Writing a ZIP sequentially to an `OutputStream` | Uses UTF-8; `putNextEntry` / `closeEntry` per entry. |
| `ZipInputStream` | Reading a ZIP when you only have an `InputStream` (upload, network) | Reads local headers sequentially; cannot be treated as a complete source for central-directory-only metadata, especially entry comments. |
| `ZipFile` | Reading a ZIP already in a file when lookup or iteration is needed | Reads the central directory, which is better when names, comments, sizes, and lookup by name are needed. Must call `close()` after use. |
| `ZipEntry` | Represents name, method, size, CRC, comment, timestamp, extra data | Not a complete replica of all OS-level attributes of the original file. |
| ZIP File System Provider (`jdk.zipfs`) | Manipulating entries via `Path`/`Files` | Supports an `encoding` property (UTF-8 default); verify attribute saving/reading on actual JDKs and tools. |

For an archive already on disk where metadata inspection is required, `ZipFile` is usually better suited than `ZipInputStream`. If data arrives as a stream, `ZipInputStream` still works, but you should not expect entry comments or central-directory-only fields to be present.

### Directory Names and Paths

- Use `/` as the path separator inside a ZIP, even when creating on Windows; do not blindly copy the host `Path` separator into entry names.
- Directory entries usually end with `/`; `ZipEntry.isDirectory()` checks that convention. Having a separate `docs/` entry is not always required to represent `docs/a.txt`, though it helps many tools display empty directories clearly.
- Entry names should be **relative**: `docs/readme.txt`, never absolute paths, drive letters, or `../secret.txt`.
- Even when names look identical, Unicode can represent them with different code point sequences: e.g., precomposed `é` differs from `e` + combining accent. Java provides `java.text.Normalizer` (e.g., NFC), but ZIP does not automatically normalize names. If your application normalizes names, it must detect collisions after normalization; also consider case-insensitive file systems.

## 4. What Metadata Exists in ZIP and How Reliable Is It?

| Metadata | Java API | What to Remember |
| --- | --- | --- |
| Entry name and comment | `getName()`, `getComment()`, `setComment()` | Comment is an optional description, not reliable business data; entry comments reside mainly in the central directory. |
| Archive comment | `ZipFile.getComment()`, `ZipOutputStream.setComment()` | Distinct from per-entry comments. |
| Size | `getSize()`, `getCompressedSize()` | In bytes; may return `-1` if unknown, especially during streaming reads. ZIP64 may be required for large data. |
| CRC-32 | `getCrc()`, `setCrc()` | Detects accidental data corruption from transfer/storage errors; **not** a digital signature or tamper-proofing guarantee. |
| Compression method | `getMethod()`, `setMethod()` | Standard API primarily supports `DEFLATED` and `STORED`; do not assume support for every advanced compression/encryption scheme of third-party tools. |
| Basic modification time | `getTime()`, `setTime(long)` | Predates Java 7; maps to DOS time fields with limited precision and timezone rules. |
| Extended timestamps | `getLastModifiedTime()`, `setLastModifiedTime(FileTime)`, `getLastAccessTime()`, `getCreationTime()` | Available since Java 8; uses optional extended timestamps when possible. Other tools may not preserve or emit all of these fields. |
| Extra fields | `getExtra()`, `setExtra(byte[])` | Binary data formatted per extension; do not modify/strip arbitrarily as it may hold timestamps, ZIP64, or tool-specific metadata. |

**On timestamps:** traditional DOS date/time fields have 2-second resolution and no explicit timezone information. `setLastModifiedTime(FileTime)` lets the JDK write an extended timestamp with UTC representation, yet when exchanging with applications that only understand DOS fields or file systems with different granularity, timestamps may drift. When comparing timestamps, use an explicit UTC convention, treat metadata as potentially missing, and run *round-trip* tests.

Common extra fields to **recognize** (do not hand-roll unless required): `0x5455` (extended timestamp), `0x0001` (ZIP64), `0x7075` (Unicode Path), and `0x6375` (Unicode Comment). POSIX permissions, ownership, ACLs, symbolic links, and OS-specific attributes may be stored under varying conventions; `java.util.zip.ZipEntry` has no general API guaranteeing full restoration. If those are business requirements, choose a tool/library that supports the corresponding metadata and verify on the target OS.

**On size and method:** when writing a `STORED` (uncompressed) entry, you normally must provide a valid size and CRC upfront. For `DEFLATED` entries, `ZipOutputStream` can compute them while writing. Do not guess size/CRC in advance; read the full payload before concluding actual data validity.

## 5. Runnable Example: Unicode + Comment + mtime + UTF-8 Content

This example uses Java 17+ to create a ZIP containing a directory and a file with a Vietnamese name and emoji, sets a comment and UTC modification time, and then reads it back with `ZipFile`. This is a standalone program requiring no external libraries.

**File `ZipUnicodeDemo.java`:**

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

public class ZipUnicodeDemo {
    private static final String ENTRY_NAME = "báo cáo/Đà Nẵng-📄.txt";

    public static void main(String[] args) throws IOException {
        Path archive = Path.of("unicode-demo.zip");
        FileTime modified = FileTime.from(Instant.parse("2024-05-01T12:34:56Z"));

        try (ZipOutputStream out = new ZipOutputStream(
                Files.newOutputStream(archive), StandardCharsets.UTF_8)) {
            out.putNextEntry(new ZipEntry("báo cáo/"));
            out.closeEntry();

            ZipEntry entry = new ZipEntry(ENTRY_NAME);
            entry.setComment("UTF-8 Document");
            entry.setLastModifiedTime(modified);
            out.putNextEntry(entry);
            out.write("Hello ZIP!".getBytes(StandardCharsets.UTF_8));
            out.closeEntry();
        }

        try (ZipFile zip = new ZipFile(archive.toFile(), StandardCharsets.UTF_8)) {
            ZipEntry entry = zip.getEntry(ENTRY_NAME);
            if (entry == null) {
                throw new IOException("Entry not found");
            }
            System.out.println("Name: " + entry.getName());
            System.out.println("Comment: " + entry.getComment());
            System.out.println("Modified: " + entry.getLastModifiedTime().toInstant());
            try (InputStream in = zip.getInputStream(entry)) {
                System.out.println("Text: " +
                        new String(in.readAllBytes(), StandardCharsets.UTF_8));
            }
        }
    }
}
~~~

Compile with UTF-8 source encoding:

~~~bash
javac -encoding UTF-8 ZipUnicodeDemo.java
java ZipUnicodeDemo
~~~

Stdout when the terminal renders Unicode properly:

~~~text
Name: báo cáo/Đà Nẵng-📄.txt
Comment: UTF-8 Document
Modified: 2024-05-01T12:34:56Z
Text: Hello ZIP!
~~~

Running this also creates `unicode-demo.zip` in the working directory. `ZipEntry.setLastModifiedTime` uses `FileTime` (Java 8+), while `Path.of` and `InputStream.readAllBytes` are newer Java APIs; **this snippet intentionally targets Java 17+**, whereas specifying `Charset` on ZIP streams dates from Java 7. If the terminal shows `?` or strange characters, check the terminal encoding before concluding the ZIP entry name is broken; you can verify the name using another archiver or by inspecting bytes/metadata.

In the example, `entry.setComment` writes a **file-level** comment, while `new String(..., UTF_8)` decodes the **payload**. Both choices are independent of how Java reads the **entry name**.

## 6. Receiving ZIPs from Other Tools: Workflow for Handling Garbled Names

1. **Confirm the symptom.** Is the entry name wrong while content is intact? Or is text content garbled due to payload charset? Or does an error happen right when opening the ZIP? These are three distinct layers.
2. **Check the producer and encoding parameters.** Prefer ZIPs with EFS/UTF-8. If an entry lacks EFS and the producer specifies the exact charset, open with the corresponding `ZipFile(file, charset)` or `ZipInputStream(in, charset)`. Do not swap charsets by trial and error and silently rename files.
3. **Assess extra field support needs.** If the archive relies on Info-ZIP Unicode Path (`0x7075`), JDK's `java.util.zip` does not automatically use it as the Unicode name source; consider Apache Commons Compress configured to support these fields.
4. **Validate decoded names.** Apply valid-naming policies, relative path checks, and Unicode normalization when needed; detect name collisions on the destination file system.
5. **Read and verify payload and required metadata.** Test the archive with the actual tool used by your partner rather than only testing Java-write followed by Java-read.

**Configuration example (illustrative snippet; use only when the provider confirms the charset and EFS is not set):**

~~~java
// Only an example of configuring an archive from a source with confirmed encoding.
// Not the default approach for new ZIPs.
try (ZipFile zip = new ZipFile(
        Path.of("partner.zip").toFile(),
        java.nio.charset.Charset.forName("windows-1258"))) {
    zip.stream().forEach(e -> System.out.println(e.getName()));
}
~~~

If EFS is enabled, `Charset.forName("windows-1258")` will not alter UTF-8 name decoding. Changing the charset also will not resolve corrupted headers, unsupported compression methods, or Unicode extra field metadata that the library does not interpret.

## 7. Practical Interoperability Between Java and Other Tools

| Scenario | Reliable Testing Approach |
| --- | --- |
| Java creates ZIP; 7-Zip/Windows/macOS/Linux opens | Use UTF-8 + EFS; verify accented/emoji names, directories, comments, and extracted data on the **target tool version**. |
| External tool creates ZIP; Java reads | Inspect names via `ZipFile`, verify EFS/source charset and extra fields; do not conclude success just because the archive opens. |
| Filenames colliding after normalization/case folding | Test NFC/NFD pairs, upper/lower case, and combining accents; detect and resolve collisions before writing to disk. |
| Preserving timestamps, permissions, symlinks | Compare metadata before/after extraction on the target OS; choose an appropriate library or format if high fidelity is required. |
| Large ZIPs or streaming | Test ZIP64, size limits, unknown size/CRC cases, and target tool support. |
| Encrypted ZIPs or special compression methods | Verify actual reader support; `java.util.zip` is not a universal multi-format/encrypted ZIP decoder. |

A solid interoperability test suite should include at least `ascii.txt`, `Tiếng Việt.txt`, `emoji-📄.txt`, names with combining accents, empty directories, comments, fixed mtime, and UTF-8 content. Test **both directions**: created by Java → opened by external tools, and created by external tools → opened by Java. Record the exact tool version, OS, and sample ZIP to reproduce failures when they occur.

### Security Notes When Extracting

ZIP entry names are **untrusted data**. Never do `outputDir.resolve(entry.getName())` and write directly: an entry can contain `../`, absolute paths, non-standard separators, or colliding names on the file system. Before extracting:
- Decode names according to a verified policy, rejecting absolute paths, drive letters, and `..` segments; accept paths only if they remain inside the destination directory after `normalize()` and a `startsWith(root)` check.
- Handle symlinks inside the destination tree and inside the archive under an explicit policy; string path checks/`normalize()` **are not enough** if an existing symlink points outside the root.
- Enforce limits on entry count, total decompressed bytes, directory depth, compression ratio, time, and resources to prevent ZIP bombs. Check for name collisions before overwriting.
- Do not treat CRC-32 as protection against an attacker; verify file origin or trusted signatures/checksums according to your security requirements.

## 8. Common Mistakes and How to Fix Them

- **Garbled accents when reading names:** inspect EFS, actual name charset, and Unicode extra fields; do not change the payload charset to fix entry names.
- **Java reads it fine, but the target tool displays garbled text:** test against the target tool version; avoid assuming every extractor supports metadata identically.
- **Comment is `null` when using `ZipInputStream`:** entry comments live in the central directory; read with `ZipFile` if that metadata is needed.
- **Timestamps shifted or lost:** distinguish DOS timestamps from UTC extended timestamps and verify target tool support; never use timestamps as a unique content identifier.
- **Duplicate filenames after extraction:** watch for normalization, case sensitivity, and target file system naming rules; check for collisions before creating files.
- **Metadata lost after round-trip:** `ZipEntry` does not automatically preserve all file system permissions, owners, or symlinks; write tests and pick a suitable library.
- **Guessing CRC/size with `STORED`:** compute them accurately before writing, or use `DEFLATED` for safer streaming in common cases.
- **Correctly decoded names, unsafe extraction:** check for path traversal, symlinks, name collisions, and resource limits before writing.

## 9. Checklist for an Interoperable ZIP Pipeline

- [ ] New ZIPs write entry names/comments in UTF-8 with EFS; file content charset is chosen independently.
- [ ] Entry names are relative paths with `/`; normalization and collision policies are clearly defined.
- [ ] Reader class matches the input source: `ZipFile` for files and central metadata, `ZipInputStream` for streams.
- [ ] Required metadata to preserve is explicitly specified (mtime, comment, permissions, symlinks, etc.) and round-trip tested on target tools/OSes.
- [ ] No reliance on default charset, no encoding guesses when EFS is absent, and no expectation that Java automatically interprets `0x7075`.
- [ ] Path validation, symlink handling, entry counts, and total decompressed size limits are enforced for untrusted ZIPs.
- [ ] Test suite includes Vietnamese names, combining Unicode, emoji, empty directories, large ZIPs (if needed), and tests both interoperability directions.

### Reference Documentation

- [Oracle JDK 21 — `ZipOutputStream`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipOutputStream.html), [`ZipInputStream`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipInputStream.html), [`ZipFile`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipFile.html), [`ZipEntry`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipEntry.html).
- [PKWARE — APPNOTE ZIP File Format Specification](https://support.pkware.com/pkzip/appnote) (Language Encoding/EFS, extra fields, central directory).
- [Apache Commons Compress — ZIP package and interoperability](https://commons.apache.org/proper/commons-compress/zip).
- [Oracle — ZIP File System Provider properties](https://docs.oracle.com/javase/8/docs/technotes/guides/io/fsp/zipfilesystemproviderprops.html).

**Remember:** file data, Unicode names, and metadata are three parts that must be verified independently. Writing ZIPs with UTF-8/EFS, reading with the source's true encoding, and testing with target tools makes ZIP pipelines far more reliable.
