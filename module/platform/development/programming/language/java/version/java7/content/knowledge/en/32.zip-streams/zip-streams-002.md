# Specifying ZIP Entry Name Encoding with Charset (Java 7+)

## 1. Purpose and Practical Problem

In a ZIP file, each entry (`ZipEntry`) has a **path name** such as `docs/giới-thiệu.txt` and may have a **comment**. ZIP stores names and comments as bytes; Java must use a character encoding (`Charset`) to convert bytes to a `String` when reading, or convert a `String` to bytes when writing. If the wrong charset is chosen, accented names can be corrupted, entries cannot be found via `getEntry(name)`, or reading fails.

After this lesson, you will be able to:
- Choose a `Charset` for ZIP entry names when reading with `ZipFile` or `ZipInputStream`.
- Specify a `Charset` when creating a ZIP with `ZipOutputStream`, preferring UTF-8 for new data.
- Distinguish **entry name encoding** from **file content encoding**, understand the ZIP UTF-8 flag, and handle non-UTF-8 ZIPs when verified information is available.

The `Charset`-accepting overloads of these three classes have existed since Java 7 and **remain supported in modern JDKs**. The complete example below uses Java 17+.

## 2. Which Parts of a ZIP Does Charset Affect?

Suppose a ZIP contains an entry named `báo-cáo.txt`, whose content is a text file. There are two independent encoding concerns:

| Component | How Java Handles It | What to Remember |
| --- | --- | --- |
| ZIP entry path name and comment | `ZipFile`, `ZipInputStream`, `ZipOutputStream` use the entry name charset | This is the scope of the `Charset` parameter in ZIP constructors |
| Entry content bytes | `ZipFile.getInputStream(...)` or `ZipInputStream.read(...)` returns decompressed bytes | If the content is text, decode bytes yourself using the **inner file's** charset, such as `StandardCharsets.UTF_8` |
| Compression structure / checksum | Handled by the ZIP API | Changing charset does not alter the compression algorithm or automatically transcode content |

A ZIP typically marks UTF-8 entry names using **general purpose bit flag, bit 11** (also called the *language encoding flag* or *EFS*). When this flag is set, Java's standard ZIP API decodes names as **UTF-8**, even if you pass a different `Charset` to the constructor. Therefore, this parameter is mainly needed for entries **not marked as UTF-8**.

For new ZIPs produced by modern systems, **prefer UTF-8** and keep writer and reader consistent. Do not use `Charset.defaultCharset()` or the operating system charset as an implicit default.

## 3. Constructors to Know

| API | Example | Purpose |
| --- | --- | --- |
| `ZipFile(File, Charset)` | `new ZipFile(file, StandardCharsets.UTF_8)` | Opens a ZIP file and decodes entry names/comments; supports lookup by name and listing traversal |
| `ZipFile(String, Charset)` | `new ZipFile("data.zip", charset)` | Same purpose, passing the path as a `String` |
| `ZipInputStream(InputStream, Charset)` | `new ZipInputStream(input, charset)` | Reads entries sequentially from a ZIP stream without random access |
| `ZipOutputStream(OutputStream, Charset)` | `new ZipOutputStream(output, charset)` | Writes entry names and comments when creating a ZIP |

`Charset` is chosen for the **ZIP object**; this high-level API does not offer a separate charset per `ZipEntry`. Constructors without a `Charset` parameter use UTF-8 in modern JDKs, but passing `StandardCharsets.UTF_8` explicitly makes the encoding contract easy to audit across systems.

**Choosing a reader class:** `ZipFile` is appropriate when the ZIP is already on disk and you need to look up or inspect entries; `ZipInputStream` is appropriate when receiving a ZIP as an `InputStream` and processing sequentially. Both must be closed with `try-with-resources`.

## 4. Complete Example: Writing and Reading Vietnamese Names with UTF-8

Create **`ZipCharsetDemo.java`** with the following Java 17+ code. The program creates `demo-utf8.zip` containing an entry with a Vietnamese name, then reads it back through two different APIs. Note the two uses of `StandardCharsets.UTF_8`: once for the **ZIP entry name**, and once for the **inner text**.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

public class ZipCharsetDemo {
    public static void main(String[] args) throws IOException {
        Path archive = Paths.get("demo-utf8.zip");
        Charset entryCharset = StandardCharsets.UTF_8;
        String entryName = "docs/giới-thiệu.txt";

        try (ZipOutputStream out =
                new ZipOutputStream(Files.newOutputStream(archive), entryCharset)) {
            out.putNextEntry(new ZipEntry(entryName));
            out.write("Hello from ZIP\n".getBytes(StandardCharsets.UTF_8));
            out.closeEntry();
        }

        try (ZipFile file = new ZipFile(archive.toFile(), entryCharset)) {
            ZipEntry entry = file.getEntry(entryName);
            if (entry == null) {
                throw new IOException("Entry not found: " + entryName);
            }
            try (InputStream in = file.getInputStream(entry)) {
                String text = new String(in.readAllBytes(), StandardCharsets.UTF_8).strip();
                System.out.println("ZipFile: " + entry.getName());
                System.out.println("Content: " + text);
            }
        }

        try (ZipInputStream in =
                new ZipInputStream(Files.newInputStream(archive), entryCharset)) {
            ZipEntry entry = in.getNextEntry();
            if (entry != null) {
                System.out.println("ZipInputStream: " + entry.getName());
                in.closeEntry();
            }
        }
    }
}
```

Compile and run in the directory containing the source code (with the Java file saved as UTF-8):

```bash
javac --release 17 -encoding UTF-8 ZipCharsetDemo.java
java ZipCharsetDemo
```

Stdout output:

```text
ZipFile: docs/giới-thiệu.txt
Content: Hello from ZIP
ZipInputStream: docs/giới-thiệu.txt
```

Step-by-step explanation:
1. `ZipOutputStream(..., entryCharset)` encodes the entry name `docs/giới-thiệu.txt` into ZIP bytes with UTF-8; `putNextEntry`, `write`, and `closeEntry` finish writing the entry.
2. `ZipFile(..., entryCharset)` decodes the entry name, so `getEntry(entryName)` finds the right entry. `getInputStream` retrieves the **content bytes**, and then `new String(..., UTF_8)` decodes the text.
3. `ZipInputStream(..., entryCharset)` reads sequentially; `getNextEntry()` returns the current entry, and `getName()` provides the decoded name. `closeEntry()` ends the entry.
4. `try-with-resources` closes the ZIP streams and files even when an exception occurs. The program deliberately recreates `demo-utf8.zip` in the working directory on each run.

`InputStream.readAllBytes()` and `String.strip()` are utilities newer than Java 7; they are used here to keep the Java 17+ example readable. **The ZIP constructors accepting `Charset` are the capability introduced in Java 7 and remain usable today.**

## 5. Reading ZIPs Without the UTF-8 Flag: Choosing Charset from Actual Source

Some archives produced by existing software or partners still have entry names without the UTF-8 flag set. When you **know for certain** the partner uses IBM437 (CP437), you can specify it explicitly:

```java
Charset entryNames = Charset.forName("IBM437");
try (ZipFile zip = new ZipFile(new java.io.File("archive-from-partner.zip"), entryNames)) {
    java.util.Enumeration<? extends ZipEntry> items = zip.entries();
    while (items.hasMoreElements()) {
        System.out.println(items.nextElement().getName());
    }
}
```

This is an **illustrative snippet** placed inside a method declaring `throws IOException`; you need to import `Charset`, `ZipFile`, and `ZipEntry` as in the previous example. IBM437 is just one example of a charset you might encounter, **not the right choice for every legacy ZIP or every ZIP without the UTF-8 flag**. For other sources, the confirmed charset name may differ; use `Charset.forName("...")` only when that charset is available in the runtime.

A sensible workflow:
1. **Identify the ZIP source** and the conventions of the system that created it; ask the partner or inspect interface docs/sample files containing non-ASCII names.
2. **Check the UTF-8 flag.** For entries marked UTF-8, the passed `Charset` will not override Java's UTF-8 decoding.
3. **Select the right charset for names/comments**, reopen the ZIP via a `Charset`-accepting constructor, and verify `getName()` and `getEntry(name)` with accented names.
4. **Inspect the content separately** according to the conventions of the inner file itself; do not assume it uses the same charset as the entry name.
5. If a ZIP mixes multiple charsets across entries or has conflicting metadata, fix it at the ZIP producer or use a tool/library capable of inspecting the appropriate headers. A single global `Charset` parameter cannot solve all such cases.

Do not attempt to fix names via operations like `new String(entry.getName().getBytes(...), ...)` after misreading them; that depends on whether bytes were preserved and can corrupt the data further. Fix the decoding configuration **at the time you open the ZIP** or request a properly exported UTF-8 ZIP.

## 6. Common Errors and Application Notes

- **Confusing entry names with content:** passing `UTF_8` to `ZipFile` does not convert file contents from another encoding to UTF-8. When reading text files, decode content with the separately agreed charset; for images/PDFs, treat them as binary data.
- **OS dependency:** avoid picking a charset based on the host machine. A ZIP should read identically across Windows, Linux, containers, and CI.
- **Guessing charsets at random:** a short ASCII name can appear valid under many charsets and does not prove the real encoding. Test with accented names and verified test data.
- **Trying to force a charset when the UTF-8 flag is set:** Java's API prioritizes UTF-8 for entries with EFS; if headers/names are inconsistent, fix the ZIP producer.
- **Not closing resources:** `ZipFile`, `ZipInputStream`, and `ZipOutputStream` hold I/O resources; always use `try-with-resources`.
- **Extracting paths without validation:** `ZipEntry` names are untrusted input and must never be concatenated directly to write files. When extracting, normalize paths, ensure they remain inside the destination directory, guard against symlinks/path traversal, and enforce size limits against ZIP bombs. Choosing the right charset is necessary, not a substitute for these security checks.

## 7. Pre-Production Checklist

- When **creating new ZIPs**, standardize on UTF-8 for entry names; use `ZipOutputStream(..., StandardCharsets.UTF_8)`.
- When **reading ZIPs from a known source**, use `ZipFile` or `ZipInputStream` with the source's actual charset; follow ZIP rules for the UTF-8 flag.
- When **processing text inside a ZIP**, determine the content charset independently from the entry name charset.
- Write round-trip tests with accented/Unicode names, covering both `getEntry` and content reads; also test with real sample files from partners.
- Close streams, validate extraction paths, and bound untrusted input data.

**Remember:** The ZIP API's `Charset` parameter handles encoding/decoding **ZIP entry names and comments**. Use UTF-8 for new ZIPs; when integrating ZIPs not marked UTF-8, choose the exact charset according to actual conventions rather than guessing from the OS.

### Official API Documentation

- [Java SE 21 — ZipFile](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipFile.html)
- [Java SE 21 — ZipInputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipInputStream.html)
- [Java SE 21 — ZipOutputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipOutputStream.html)
