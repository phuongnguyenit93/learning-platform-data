# Copying Text with `Reader.transferTo` and Explicit Charsets (Java 10+)

## 1. Hands-on Problem: Copying Text Preserving Characters and Encoding

A Java application needs to copy documents, logs, CSV files, templates, or configuration files from a source file to a target file. Files may contain Vietnamese text, Unicode characters outside the BMP (such as emoji), the `€` symbol, and Windows `\r\n` or Unix `\n` line endings. Both files may share the **same encoding** or require **transcoding** from ISO-8859-1 to UTF-8.

This is a **text** problem, distinct from byte-level file copying:

- A **Reader** reads bytes from the source after **decoding** them into Java `char`s.
- A **Writer** accepts those `char`s and **encodes** them into output bytes.
- `Reader.transferTo(Writer)` connects both streams to transfer **all remaining characters** without writing a manual `read`/`write` loop.
- **Charsets must be specified explicitly on both source and target**, such as `StandardCharsets.UTF_8`.
- Reader/Writer must be closed properly, transcoding errors checked, and an explicit policy defined when the target file already exists.

`Reader.transferTo(Writer)` appeared in **Java 10** and **continues to be supported in current JDKs**. This lesson uses **Java 17+** for immediately compilable and runnable examples, matching the requirement to use currently applicable knowledge.

**Basic pattern:**

```java
try (Reader in = Files.newBufferedReader(
             source, StandardCharsets.UTF_8);
     Writer out = Files.newBufferedWriter(
             target, StandardCharsets.UTF_8)) {

    long characters = in.transferTo(out);
}
```

This snippet belongs **inside a method**, importing `Reader`, `Writer`, `Files`, `StandardCharsets` and declaring `source`/`target` as `Path`. The call does not embed a charset label inside the file: the two `UTF_8` arguments control how input is decoded and output is encoded.

**Warning:** the `Files.newBufferedWriter` overload without open options defaults to **creating the file if absent and truncating an existing file**. If the application must not overwrite, choose a safe open option like `CREATE_NEW`. The full hands-on demo uses `CREATE_NEW` to avoid data loss.

## 2. Exact Contract of `Reader.transferTo(Writer)`

API signature:

```java
public long transferTo(Writer out) throws IOException
```

Per Java SE 25/26 Javadoc:

1. Reads **all remaining characters** from the Reader's current position.
2. Writes those characters to the Writer **in the order read**.
3. On normal completion, the Reader is at **end of stream**.
4. Returns the number of **`char`s (UTF-16 code units)** transferred as a `long`.
5. **Does not close either Reader or Writer**.
6. Throws `IOException` on read/write error; throws `NullPointerException` if `out` is `null`.
7. If an error occurs midway, **partial data may have been transferred**; stream positions and the target file may be left inconsistent.
8. Operations may **block** on I/O; behavior when a stream is asynchronously closed or a thread is interrupted depends on the implementation.

**This is not a byte-identical "raw file copy"**: decoding and encoding can change output bytes relative to input bytes, especially when the two charsets differ.

### Transferring from the Current Position

```java
try (Reader reader = new StringReader("ABCD");
     Writer writer = new StringWriter()) {

    reader.read();                      // consumed 'A'
    long count = reader.transferTo(writer);
    // count == 3; writer.toString().equals("BCD")
}
```

This illustrative snippet belongs inside a method; import `StringReader`, `StringWriter`, `Reader`, and `Writer`. It shows `transferTo` **does not rewind the Reader**, transferring only the unread portion.

### `transferTo` Does Not Close Streams

```text
Reader (open)
   |
   | reader.transferTo(writer)
   v
Writer (open)
   |
   +--> After transfer completes, the caller remains
        responsible for closing both Reader and Writer.
```

In the main example, `try-with-resources` closes both streams, **even on exception**. Never assume returning a `long` means the Writer is already flushed or closed safely. **Use `try-with-resources` and check errors on close too**, especially with a `BufferedWriter` or encoder that may surface errors during flush/close.

## 3. Why Declare Charsets for Both Reader and Writer?

A file stores bytes, not Java `String` objects. Handling text requires two steps:

```text
Source file (bytes)
      |
      | Decode using sourceCharset
      v
Reader -> UTF-16 char stream in Java
      |
      | Reader.transferTo(Writer)
      v
Writer
      |
      | Encode using targetCharset
      v
Target file (bytes)
```

Common charsets in Java:

| Charset | Java constant | Example usage |
| --- | --- | --- |
| UTF-8 | `StandardCharsets.UTF_8` | Modern text with Vietnamese, emoji, interchange data |
| ISO-8859-1 | `StandardCharsets.ISO_8859_1` | Text from Latin-1 systems |
| US-ASCII | `StandardCharsets.US_ASCII` | ASCII-only content |
| UTF-16 | `StandardCharsets.UTF_16` | Certain interchange formats using UTF-16 with BOM |
| UTF-16LE | `StandardCharsets.UTF_16LE` | Output with little-endian byte order per contract |
| UTF-16BE | `StandardCharsets.UTF_16BE` | Big-endian output per contract |

**Falsehood:** "Java automatically knows which encoding a file uses." A byte stream **is not guaranteed** to carry encoding metadata; most APIs simply use the caller-supplied charset or a default. To copy accurately, you must know the **actual format and encoding of the source** from integration contracts, trusted metadata, or validated ingestion workflows.

Using the wrong charset can cause:

- **Mojibake:** garbled characters without any exception.
- Replacement characters if the API uses `REPLACE` error handling.
- `MalformedInputException` if byte sequences are invalid under the declared charset.
- `UnmappableCharacterException` if the target charset cannot represent a character.
- Different content in the target file even though the copy "succeeded."

Do not fix encoding problems by mutating `System.setProperty("file.encoding", "...")` after startup. Specifying the charset **explicitly at the read/write site** is clearer and reproducible.

## 4. Currently Applicable Text Read/Write APIs

### `Files.newBufferedReader(Path, Charset)`

```java
Reader reader = Files.newBufferedReader(
        sourcePath, StandardCharsets.UTF_8);
```

Opens a file for reading text, decoding bytes per the specified charset, and returns a `BufferedReader`. Oracle documentation states **malformed or unmappable input bytes** are reported via `IOException` during reading, rather than silently treating all bytes as valid characters.

### `Files.newBufferedWriter(Path, Charset, OpenOption...)`

```java
Writer writer = Files.newBufferedWriter(
        targetPath,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE);
```

Opens a buffered Writer with an encoder for the target charset. When a character cannot be encoded, `IOException` may occur during `write`, `flush`, or `close` due to buffering.

**Meaning of open options:**

| Open option | Effect |
| --- | --- |
| `CREATE_NEW` | Create new file only; **fails if target already exists** |
| `CREATE` | Create if absent; **does not protect against existing files** |
| `TRUNCATE_EXISTING` | Truncate existing file to zero bytes when opened for writing |
| `WRITE` | Open for write access |
| `APPEND` | Append to end instead of replacing contents (not a fresh copy) |

If **no open options are passed**, `Files.newBufferedWriter` defaults to `CREATE`, `TRUNCATE_EXISTING`, and `WRITE` for regular files.

In this safe hands-on implementation, we use **`CREATE_NEW` + `WRITE`**. It forbids overwriting an existing file, reducing accidental data loss. Still, if writing **creates the new file and then fails**, that new file may contain **partial** data; `CREATE_NEW` does not turn the operation into a transaction.

### Why Choose Buffered Streams?

`Reader.transferTo` streams characters; `Files.newBufferedReader/newBufferedWriter` already add appropriate buffering to reduce small I/O calls. There is no need for `Files.readString` to load the entire file into one large string just to copy it.

**Never claim buffering always delivers peak throughput on every storage system or file size.** Measure when processing huge files or many files concurrently.

## 5. Minimal Pattern with Explicit Charset

When the application is allowed to create/truncate the target file, a short method:

```java
import java.io.IOException;
import java.nio.charset.Charset;
import java.nio.file.Files;
import java.nio.file.Path;

static long copyText(Path from, Path to, Charset cs)
        throws IOException {
    try (var reader = Files.newBufferedReader(from, cs);
         var writer = Files.newBufferedWriter(to, cs)) {
        return reader.transferTo(writer);
    }
}
```

**This method is an example inside a class.** It illustrates the core of `Reader.transferTo`, yet **lacks overwrite protection** and uses the same charset for both source and target.

For production utilities, consider:

- Should the target file be allowed to exist before copying?
- Could input and output refer to **the same file** (including aliases/hard links/symlinks)?
- Is transcoding between two different charsets required?
- If an exception happens mid-copy, is a half-written target file acceptable?
- Must timestamps, permissions, and file metadata be preserved? `Reader.transferTo` transfers only **characters**, not file attributes.
- Is the file **genuinely text** or a binary/byte-exact format?

The full example below addresses many of these common failure modes explicitly.

## 6. Complete Java 17+ Program: Copying, Transcoding, and Error Testing

Create **`TransferTextDemo.java`** with the complete code below. The program **does not touch user files as input**: it creates a temporary directory, writes fixtures with explicit charsets, executes copies, verifies results, and cleans up. That lets learners run it safely without risking production data.

### 6.1. Full Source `TransferTextDemo.java`

```java
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.io.StringReader;
import java.io.StringWriter;
import java.nio.charset.Charset;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.charset.UnmappableCharacterException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.Comparator;

public final class TransferTextDemo {

    static long copyText(Path source, Path target,
            Charset sourceCharset, Charset targetCharset)
            throws IOException {

        if (Files.exists(target)
                && Files.isSameFile(source, target)) {
            throw new IllegalArgumentException(
                    "Source and target refer to the same file");
        }

        try (Reader reader = Files.newBufferedReader(
                     source, sourceCharset);
             Writer writer = Files.newBufferedWriter(
                     target, targetCharset,
                     StandardOpenOption.CREATE_NEW,
                     StandardOpenOption.WRITE)) {

            return reader.transferTo(writer);
        }
    }

    static final class TrackingReader extends StringReader {
        boolean closed;

        TrackingReader(String text) {
            super(text);
        }

        @Override
        public void close() {
            closed = true;
            super.close();
        }
    }

    static final class TrackingWriter extends StringWriter {
        boolean closed;

        @Override
        public void close() {
            closed = true;
        }
    }

    static void require(boolean pass, String why) {
        if (!pass) {
            throw new AssertionError(why);
        }
    }

    public static void main(String[] args)
            throws Exception {

        Path folder = Files.createTempDirectory(
                "text-transfer-demo-");

        try {
            Path utf8Source =
                    folder.resolve("source-utf8.txt");
            Path utf8Target =
                    folder.resolve("copy-utf8.txt");

            String content =
                    "Xin ch\u00E0o \uD83C\uDF0D!\r\n"
                    + "D\u00F2ng 2: \u20AC v\u00E0 \u6F22\u5B57\n";

            Files.writeString(
                    utf8Source, content, StandardCharsets.UTF_8);

            long copied = copyText(
                    utf8Source, utf8Target,
                    StandardCharsets.UTF_8,
                    StandardCharsets.UTF_8);

            boolean sameText = Files.readString(
                    utf8Target, StandardCharsets.UTF_8)
                    .equals(content);

            boolean sameBytes = Arrays.equals(
                    Files.readAllBytes(utf8Source),
                    Files.readAllBytes(utf8Target));

            int codePoints = content.codePointCount(
                    0, content.length());

            System.out.println("utf8.chars=" + copied);
            System.out.println(
                    "utf8.codePoints=" + codePoints);
            System.out.println(
                    "utf8.sameText=" + sameText);
            System.out.println(
                    "utf8.sameBytes=" + sameBytes);
            System.out.println(
                    "utf8.crlfPreserved="
                    + Files.readString(
                            utf8Target, StandardCharsets.UTF_8)
                            .contains("\r\n"));

            Path latin1Source =
                    folder.resolve("latin1.txt");
            Path latin1Target =
                    folder.resolve("converted-utf8.txt");

            String latin1 = "caf\u00E9\r\n";

            Files.writeString(
                    latin1Source, latin1,
                    StandardCharsets.ISO_8859_1);

            long converted = copyText(
                    latin1Source, latin1Target,
                    StandardCharsets.ISO_8859_1,
                    StandardCharsets.UTF_8);

            boolean transcodeText = Files.readString(
                    latin1Target, StandardCharsets.UTF_8)
                    .equals(latin1);

            System.out.println(
                    "transcode.chars=" + converted);
            System.out.println(
                    "transcode.sourceBytes="
                    + Files.size(latin1Source));
            System.out.println(
                    "transcode.targetBytes="
                    + Files.size(latin1Target));
            System.out.println(
                    "transcode.sameText=" + transcodeText);

            Path badSource =
                    folder.resolve("invalid-utf8.txt");
            Path badTarget =
                    folder.resolve("invalid-output.txt");

            Files.write(
                    badSource,
                    new byte[] {(byte) 0xC3, (byte) 0x28});

            boolean malformedRejected = false;
            try {
                copyText(badSource, badTarget,
                        StandardCharsets.UTF_8,
                        StandardCharsets.UTF_8);
            } catch (MalformedInputException expected) {
                malformedRejected = true;
            }
            System.out.println(
                    "malformed.rejected="
                    + malformedRejected);

            Path asciiTarget =
                    folder.resolve("ascii-output.txt");
            boolean unmappableRejected = false;
            try {
                copyText(utf8Source, asciiTarget,
                        StandardCharsets.UTF_8,
                        StandardCharsets.US_ASCII);
            } catch (UnmappableCharacterException expected) {
                unmappableRejected = true;
            }
            System.out.println(
                    "unmappable.rejected="
                    + unmappableRejected);

            boolean sameFileRejected = false;
            try {
                copyText(utf8Source, utf8Source,
                        StandardCharsets.UTF_8,
                        StandardCharsets.UTF_8);
            } catch (IllegalArgumentException expected) {
                sameFileRejected = true;
            }
            System.out.println(
                    "sameFile.rejected="
                    + sameFileRejected);

            boolean existingTargetRejected = false;
            try {
                copyText(utf8Source, utf8Target,
                        StandardCharsets.UTF_8,
                        StandardCharsets.UTF_8);
            } catch (FileAlreadyExistsException expected) {
                existingTargetRejected = true;
            }
            System.out.println(
                    "existingTarget.rejected="
                    + existingTargetRejected);

            TrackingReader probeReader =
                    new TrackingReader("OK");
            TrackingWriter probeWriter =
                    new TrackingWriter();

            long probeCount =
                    probeReader.transferTo(probeWriter);

            boolean stayedOpen = !probeReader.closed
                    && !probeWriter.closed
                    && probeCount == 2;

            probeWriter.write("!");

            boolean writableAfterTransfer =
                    "OK!".equals(probeWriter.toString());

            probeReader.close();
            probeWriter.close();

            System.out.println(
                    "transfer.keptStreamsOpen="
                    + stayedOpen);
            System.out.println(
                    "transfer.writerUsable="
                    + writableAfterTransfer);

            require(copied == content.length(),
                    "UTF-16 character count");
            require(codePoints < copied,
                    "Supplementary Unicode count");
            require(sameText && sameBytes,
                    "UTF-8 content and byte comparison");
            require(converted == latin1.length()
                    && transcodeText
                    && Files.size(latin1Source) == 6
                    && Files.size(latin1Target) == 7,
                    "ISO-8859-1 to UTF-8 conversion");
            require(malformedRejected && unmappableRejected,
                    "Encoding errors must be rejected");
            require(sameFileRejected
                    && existingTargetRejected,
                    "Unsafe overwrite must be rejected");
            require(stayedOpen && writableAfterTransfer,
                    "transferTo must not close streams");

            System.out.println("tests=PASS");
        } finally {
            try (var paths = Files.walk(folder)) {
                for (var path : paths
                        .sorted(Comparator.reverseOrder())
                        .toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
```

**Design highlights of the program:**

1. `copyText` takes **two independent `Charset`s**, supporting both UTF-8 → UTF-8 copies and ISO-8859-1 → UTF-8 **transcoding**.
2. `Files.newBufferedReader` performs strict decoding per the supplied charset.
3. `Files.newBufferedWriter` performs encoding per the target charset and reports errors when characters cannot be represented.
4. `CREATE_NEW` protects existing target files rather than truncating them.
5. `Files.isSameFile` checks whether both paths point to the same file when the target exists (covering certain aliases/hard links/symlinks).
6. `try-with-resources` closes both Reader and Writer; the Writer closes **after the transfer ends**, flushing/finalizing data.
7. All inputs live in a temporary directory; tests never touch application files.
8. `TrackingReader` and `TrackingWriter` confirm `transferTo` **does not auto-close** source or target.
9. `require` checks turn the demo into a conditional PASS/FAIL test rather than unverified printing.
10. Cleanup runs in `finally` to avoid leaving test files behind. If the OS locks a temp file via another process, cleanup errors should be handled explicitly in production tools.

**Warning:** `Files.isSameFile` + `CREATE_NEW` guards suit demos and many normal scenarios, yet do not create an **atomic transaction** against every race or symlink swap by untrusted actors. When the target directory is shared or untrusted, stronger filesystem/permissions policies and safe writing techniques are required.

### 6.2. Compile and Run

Use JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 TransferTextDemo.java
java TransferTextDemo
```

`-encoding UTF-8` sets the encoding of **the Java source code in the `javac` command**, completely distinct from `sourceCharset`/`targetCharset` of the **files copied at runtime**.

The Java program deliberately uses Unicode escapes in fixture strings to avoid terminal encoding issues; generated files still use explicit charsets.

### 6.3. Verified Stdout on OpenJDK 24 HotSpot

```text
utf8.chars=30
utf8.codePoints=29
utf8.sameText=true
utf8.sameBytes=true
utf8.crlfPreserved=true
transcode.chars=6
transcode.sourceBytes=6
transcode.targetBytes=7
transcode.sameText=true
malformed.rejected=true
unmappable.rejected=true
sameFile.rejected=true
existingTarget.rejected=true
transfer.keptStreamsOpen=true
transfer.writerUsable=true
tests=PASS
```

The output above was captured from **actually compiling and running the program** on JDK 24 with a temp directory created at runtime, not guessed log text.

The test verifies **Java API contracts** in a deterministic environment. Production programs also need resource limits, controlled logging, path/charset validation, recovery strategies, and I/O measurements.

## 7. Explaining Each Test Branch and Result

### 7.1. UTF-8 → UTF-8, Preserving Characters and Line Endings

Source in the program corresponds to:

```text
Xin chào 🌍!
Dòng 2: € và 漢字
```

The first line ends with **CRLF** (`\r\n`), and the second line ends with **LF** (`\n`).

Using:

```java
long copied = copyText(
        utf8Source, utf8Target,
        StandardCharsets.UTF_8,
        StandardCharsets.UTF_8);
```

the run produced:

```text
utf8.chars=30
utf8.codePoints=29
utf8.sameText=true
utf8.sameBytes=true
utf8.crlfPreserved=true
```

This proves:

- All characters are read and written in exact order.
- The Unicode string decoded as UTF-8 **equals the original string identically**.
- In this valid UTF-8 fixture, source and target bytes match.
- CRLF line endings **were not normalized** to LF, because `Reader.transferTo` does not process line by line.
- Transferred `char` count differs from Unicode code point count due to the supplementary-plane emoji.

**Do not overgeneralize "UTF-8 → UTF-8 always makes every file byte-identical."** If the input contains malformed bytes, decoding can fail; if a replacement/drop policy is used, output differs. BOMs, Unicode normalization, or extra processing layers can also alter bytes. Here the fixture is valid UTF-8 with no transformation beyond Reader → Writer.

### 7.2. ISO-8859-1 → UTF-8: Text Preserved, Bytes Changed

Fixture:

```java
String latin1 = "caf\u00E9\r\n";

Files.writeString(
        latin1Source,
        latin1,
        StandardCharsets.ISO_8859_1);

long converted = copyText(
        latin1Source, latin1Target,
        StandardCharsets.ISO_8859_1,
        StandardCharsets.UTF_8);
```

Result:

```text
transcode.chars=6
transcode.sourceBytes=6
transcode.targetBytes=7
transcode.sameText=true
```

Explanation: in ISO-8859-1, **`é`** takes one byte; in UTF-8, **`é`** encodes as two bytes. Therefore the target file is **1 byte larger** even though the text matches identically.

**Never assume the `long` returned by `transferTo` is the byte count copied**, nor use byte size to predict the character count of a Unicode file.

### 7.3. Invalid UTF-8 Input Must Be Rejected

Fixture bytes:

```java
Files.write(
        badSource,
        new byte[] {(byte) 0xC3, (byte) 0x28});
```

Byte `0xC3` starts a two-byte UTF-8 sequence, but the next byte `0x28` is not a valid continuation byte. With `Files.newBufferedReader(..., UTF_8)`, the test catches:

```text
malformed.rejected=true
```

This is **fail-closed decoding behavior** per the API contract used, not an automatic charset-detection feature. If input is actually Latin-1 yet mistakenly read as UTF-8, an error may occur; the right fix is determining the source charset from the data contract.

### 7.4. ASCII Output Cannot Encode Vietnamese, Euro, or Emoji

The input contains non-ASCII characters; the target uses `StandardCharsets.US_ASCII`. When encoding, `Files.newBufferedWriter` cannot represent them, so the test catches:

```text
unmappable.rejected=true
```

`UnmappableCharacterException` may surface only during Writer **flush/close** due to buffering; `try-with-resources` covers that phase as well.

**Operational note:** do not casually switch to replacing characters with `?` if business rules require preserving content. When the target needs full Unicode, use a suitable charset like UTF-8 per system contract.

### 7.5. Source and Target Must Not Be the Same File

The program calls `copyText(utf8Source, utf8Source,...)` and gets:

```text
sameFile.rejected=true
```

Without checking, opening a Writer in default `TRUNCATE_EXISTING` mode could truncate the source file **before the Reader even reads it**. That is a classic data-loss bug when "copying" without confirming two distinct paths.

### 7.6. Do Not Overwrite an Existing Target

Because `CREATE_NEW` is chosen, copying again to the same target file is rejected:

```text
existingTarget.rejected=true
```

This is **not a failure** of `Reader.transferTo`, but an intentional **OpenOption policy** designed by the application to avoid deleting existing contents.

### 7.7. Reader/Writer Are Not Closed by `transferTo`

`TrackingReader` and `TrackingWriter` set a `closed` flag when `close` is called. After `transferTo`, tests verify both flags remain `false`, and the Writer can still write `"!"`:

```text
transfer.keptStreamsOpen=true
transfer.writerUsable=true
```

That is why `try-with-resources` or an explicit close policy remains mandatory. **Never** rely on `transferTo` to close or flush the Writer; its contract carries no such responsibility.

## 8. `char` Count, Unicode Code Points, and Byte Count Are Three Different Quantities

A Java `char` is a **16-bit UTF-16 code unit**, not always equivalent to one Unicode code point. The emoji 🌍 is represented by **two consecutive `char`s** (a surrogate pair).

Example:

```java
String s = "\uD83C\uDF0D"; // 🌍

int utf16Units = s.length();                  // 2
int codePoints = s.codePointCount(0, s.length()); // 1
int utf8Bytes = s.getBytes(StandardCharsets.UTF_8).length; // 4
```

This is an **illustrative snippet inside a method**. `transferTo` reads/writes `char`s, so its `long` matches `String.length()` when streaming a whole string via `StringReader`, **not** code points or UTF-8 bytes.

In the test:

| Metric | Result | Meaning |
| --- | ---: | --- |
| `utf8.chars` | 30 | Number of `char`/UTF-16 code units transferred |
| `utf8.codePoints` | 29 | Number of Unicode code points in the string |
| `transcode.chars` | 6 | UTF-16 chars when converting Latin-1 → UTF-8 |
| `transcode.sourceBytes` | 6 | Bytes in ISO-8859-1 |
| `transcode.targetBytes` | 7 | Bytes after UTF-8 encoding |

If you need the **byte count** processed, check `Files.size` before/after all Writers close, or wrap a counting byte stream. If you need the **code point count**, decode and count Unicode code points rather than reading `transferTo`'s return value directly.

**Note:** if a file contains unpaired UTF-16 surrogates or a charset cannot represent a character, encoding/decoding can fail per error policy. No counting method turns invalid data into valid data.

## 9. Preserving CRLF/LF: Why `transferTo` Differs from `readLine`

`Reader.transferTo` transfers characters **verbatim across the stream**, including line-break control characters. It does not automatically convert `\r\n` to `\n`.

By contrast, line-by-line loops strip line separators and re-append the OS's line separator:

```java
String line;
while ((line = reader.readLine()) != null) {
    writer.write(line);
    writer.write(System.lineSeparator());
}
```

This snippet is **illustrative only** when `reader` is a `BufferedReader`; it is not a byte/text-equivalent copy: `readLine` removes the original separator, and `System.lineSeparator()` may differ from the OS or source file's line endings.

If the requirement is "copy text **without altering line endings**," `Reader.transferTo` fits far better than a `readLine` + `newLine` loop. If business rules intentionally require normalizing line endings, that is a **separate text-transformation task**, not `transferTo`'s default behavior.

**Caveat:** if Reader/Writer wrap a custom transform/filter modifying newlines, output can differ. CRLF preservation applies when using standard file Readers/Writers with no extra transforms, as tested in this lesson.

## 10. Text Copy vs. `Files.copy` and `InputStream.transferTo`

Pick the tool by the **unit of data you want to preserve**:

| Goal | API to consider | Reason |
| --- | --- | --- |
| Exact byte copy regardless of text/binary | `Files.copy(Path, Path, ...)` | No decoding/encoding; preserves exact content bytes |
| Transfer bytes from `InputStream` to `OutputStream` | `InputStream.transferTo(OutputStream)` | Byte stream; performs no charset conversion |
| Copy text with explicit charset | **`Reader.transferTo(Writer)`** | Transfers decoded characters |
| Convert ISO-8859-1 to UTF-8 | **UTF-8 Reader? No: Latin-1 Reader, UTF-8 Writer** | Source and target charsets differ |
| Change line endings per policy | Intentional text-transform loop | `transferTo` does not normalize lines |
| Safely replace a production file | Write to temp file, validate, move per policy | Avoids partial target file on failure |

Example for **exact byte copy** without transcoding:

```java
Files.copy(source, target);
```

Per the API, if `target` exists without a replace option, it throws `FileAlreadyExistsException`. `Files.copy` is not always atomic and has attribute/symlink policies to review per application; do not equate it with a transactional backup.

Example for a byte stream:

```java
try (var in = Files.newInputStream(source);
     var out = Files.newOutputStream(
             target, StandardOpenOption.CREATE_NEW)) {
    long byteCount = in.transferTo(out);
}
```

This is a **byte copy**, so `byteCount` differs from `Reader.transferTo` whenever multi-byte Unicode characters exist. **Never use `Reader` for images, ZIPs, PDFs, encrypted data, or binary formats**; decoding will corrupt or lose data.

## 11. Same-File Target Behavior and Truncation Risk

Common dangerous pattern:

```java
try (var in = Files.newBufferedReader(path, UTF_8);
     var out = Files.newBufferedWriter(path, UTF_8)) {
    in.transferTo(out);
}
```

**Never use** this code. Opening the Writer on the same `Path` with default `TRUNCATE_EXISTING` can truncate the source to zero bytes, causing data loss.

Determine:

- Do the two `Path`s resolve to the same absolute path?
- Could symlink/hardlink aliases point to the same file?
- Does the target exist and does policy permit overwriting?
- Could another actor alter a `Path` between check time and open time?

In the demo, `Files.exists(target) && Files.isSameFile(source,target)` detects existing same-file collisions, and `CREATE_NEW` rejects any existing target. Still, this does not defend against **race/symlink attacks** in uncontrolled shared directories.

When handling paths from untrusted users, enforce filesystem security policies: controlled target directories, path validation, restricted permissions, and symlink-traversal defenses where high security is required.

## 12. Mid-Transfer Errors: Partial Data May Already Be Written

`Reader.transferTo` offers no "all-or-nothing" guarantee on the target file. When an `IOException` occurs:

- The Reader may have consumed only part of the characters.
- The Writer may have written **partial** data.
- The Writer may hold unflushed buffered data.
- The target file may already exist with **incomplete** contents.
- If a character cannot be encoded, the error may surface only when the Writer **closes**.
- If `transferTo` returns normally yet `close`/`flush` fails, the entire operation must still be treated as **failed**.

Therefore, design explicit policies:

**For a new target file where failure is permitted:**

- Use `CREATE_NEW`.
- On error, log and delete the incomplete target **when certain the application owns that file**.
- Do not advertise the file as complete before the Writer closes cleanly.

**For an important existing target file:**

- Never write directly to the target using `TRUNCATE_EXISTING`.
- Create a temporary file in the **same target directory/filesystem**.
- Write and close cleanly, validating contents/encoding and metadata policies if needed.
- Use `Files.move` with `ATOMIC_MOVE` when supported by the filesystem, alongside an explicit policy for existing targets.
- If atomic move is unsupported, **do not silently downgrade guarantees**: fail or follow an explicitly product-approved fallback procedure.

**Note:** `ATOMIC_MOVE` depends on the filesystem/provider, and behavior when the target exists is implementation-specific per API docs. Never claim "adding two open options makes every overwrite an atomic transaction." Critical data requiring power-loss durability also involves **fsync/directory sync**, filesystem behavior, and storage policies.

In the demo, `invalid-output.txt` and `ascii-output.txt` may already have been created before the encoding exception fires. The program **deletes the entire temporary folder** in `finally` so partial outputs are never mistaken for valid results.

## 13. Explicit Charsets Are Not Enough Without Knowing Source Encoding

Suppose a file is actually **ISO-8859-1**, yet you use:

```java
Files.newBufferedReader(path, StandardCharsets.UTF_8);
```

Two outcomes are possible:

1. An invalid UTF-8 byte sequence → throws `MalformedInputException` on read.
2. Bytes happen to be valid UTF-8 → produces **corrupted text** with no exception, i.e., mojibake.

**There is no "try reading as UTF-8 and fall back to Latin-1" heuristic that is always right.** Because Latin-1 accepts nearly any byte sequence, fallback proves nothing about the intended encoding. Rely on **data contracts**: validated metadata, source configuration, protocol specs, or agreed ingestion rules.

For CSV:

- Charset is part of the format; content may include delimiters and newlines.
- `transferTo` only copies text; it **does not parse CSV** or handle quoting.
- Valid encoding does not imply valid CSV schema/escaping.
- To validate or canonicalize CSV, use a proper standard parser and encoder rather than hand-rolled comma splitting.

For JSON:

- UTF-8 is typically the right interchange choice.
- `transferTo` does not validate JSON syntax or schema.
- If a file holds untrusted contents, validate per application contract beyond copying.

## 14. How Charset Encoders/Decoders Handle Errors

A subtle mistake is assuming **every API taking a `Charset` handles byte errors identically**.

### `Files.newBufferedReader` and `Files.newBufferedWriter`

Per `Files` Javadoc:

- `newBufferedReader(path, cs)` reports `IOException` when input bytes are malformed or unmappable.
- `newBufferedWriter(path, cs, ...)` reports `IOException` when characters cannot be encoded, sometimes during `flush` or `close`.

That is why the test catches `MalformedInputException` and `UnmappableCharacterException`.

### `InputStreamReader` / `OutputStreamWriter` Convenience Constructors

Convenience constructors `InputStreamReader(InputStream, Charset)` and `OutputStreamWriter(OutputStream, Charset)` use a **replacement strategy for invalid data** per API/implementation rules; notably, `OutputStreamWriter`'s Javadoc states it replaces malformed surrogate and unmappable sequences with the charset's default substitution. When fail-closed behavior is required, **do not assume those convenience constructors match `Files`'s strict methods**.

You can use `CharsetDecoder` and `CharsetEncoder` to **explicitly specify error policies**. Two configurations:

```java
var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

var encoder = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
```

This is an **illustrative snippet inside a method** importing `CodingErrorAction`. It explicitly specifies "**report errors instead of replacing characters**."

Using `InputStreamReader`/`OutputStreamWriter` directly with those decoder/encoder objects:

```java
try (Reader reader = new BufferedReader(
             new InputStreamReader(
                     Files.newInputStream(source), decoder));
     Writer writer = new BufferedWriter(
             new OutputStreamWriter(
                     Files.newOutputStream(
                             target, StandardOpenOption.CREATE_NEW),
                     encoder))) {
    long copied = reader.transferTo(writer);
}
```

This snippet belongs inside a method with `source`, `target`, `decoder`, `encoder`, and imports defined. It clarifies error-action control. Still, for **ordinary text file copying**, `Files.newBufferedReader/newBufferedWriter` with explicit `Charset` is shorter, easier to review, and already enforces error reporting as shown in the lab.

**Never silently ignore malformed input with `CodingErrorAction.IGNORE`** when data integrity matters; doing so drops characters without proving the output is valid.

## 15. Byte-Order Marks (BOM) and Unicode Normalization

Some UTF files include a **Byte Order Mark (BOM)**; handling varies by charset:

- For `UTF-16`, a BOM indicates byte order, and encoders may emit a BOM per charset rules.
- For `UTF-16LE`/`UTF-16BE`, byte order is fixed by the charset name; BOM reading/writing follows charset rules.
- For UTF-8, a BOM is unnecessary for byte order and may decode as **`U+FEFF`**; never assume every Reader strips a BOM automatically.
- `Reader.transferTo` **is not a BOM sanitizer**, nor does it convert Unicode between NFC and NFD.

If a file is expected to be "a text copy without a BOM" or "NFC-normalized," add an **explicit text-transformation step** before writing. Once transformed, stop claiming the output is a verbatim character copy.

Two visually identical texts need not share the same code points or bytes if Unicode normalization differs. `transferTo` forwards the `char`s yielded by the Reader without checking linguistic equivalence.

## 16. Copying Files with Different Encodings While Preserving Text

A reusable method taking **two charsets** as in the demo:

```java
static long transcode(Path source, Path target,
        Charset sourceCharset, Charset targetCharset)
        throws IOException {

    try (Reader reader =
                 Files.newBufferedReader(source, sourceCharset);
         Writer writer =
                 Files.newBufferedWriter(
                         target,
                         targetCharset,
                         StandardOpenOption.CREATE_NEW,
                         StandardOpenOption.WRITE)) {

        return reader.transferTo(writer);
    }
}
```

This method sits in a class; it **lacks an explicit same-file guard**, though `CREATE_NEW` rejects an existing target. In production APIs, add path/ownership validation like `copyText` in the demo.

Example:

```java
long chars = transcode(
        inputLatin1,
        outputUtf8,
        StandardCharsets.ISO_8859_1,
        StandardCharsets.UTF_8);
```

If `source` contains Unicode characters unrepresentable in the Writer's charset, an error occurs. Alternative strategies like substituting `?` fit only when **explicit business rules permit lossy conversion** with clear logging/QA.

**Avoid `String.getBytes` paired with `new String(bytes, charset)` to convert huge files** when streaming Reader/Writer handles the job. Reading an entire file into a byte array and `String` consumes memory proportional to file size.

## 17. When Should You Not Use `Reader.transferTo`?

**Do not use it for:**

- `.png`, `.jpg` images, video, or audio.
- `.zip`, `.jar`, `.pdf`, compressed, or binary formats.
- Encrypted data or digital signatures computed over raw bytes.
- Files requiring absolute **byte identity** when encoding is unknown.
- Cases needing **line-based transformations** or content normalization; `transferTo` alone is insufficient.
- Untrusted streams lacking time/resource bounds that may block indefinitely, unless orchestration enforces timeouts/cancellation.
- Pipelines requiring stronger transactional durability than direct file writes.

For files genuinely requiring **exact byte copies**, use `Files.copy` or `InputStream.transferTo`.

**Still use `Reader.transferTo`** when the core task is **charset-aware text transfer**, especially for streaming, preserving line endings, and transcoding between two encodings.

## 18. Comparison with Manual Reader/Writer Loops

Before Java 10, or when per-chunk logic is needed, developers wrote:

```java
char[] buffer = new char[8192];
int n;
long total = 0;

while ((n = reader.read(buffer)) != -1) {
    writer.write(buffer, 0, n);
    total += n;
}
```

This is an **illustrative pattern** inside a method with `reader` and `writer`. The loop allocates a `char[]` and copies chunks, requiring manual management of counts, errors, and resources.

With Java 10+:

```java
long total = reader.transferTo(writer);
```

Advantages:

- Eliminates boilerplate and offset/length mistakes.
- Returns total `char`s transferred.
- Streams data without loading whole files into a `String`.
- Pairs cleanly with charsets specified when creating Reader/Writer.

However, when the application must **filter characters, inspect lines, normalize text, checksum converted output, or report granular progress**, a loop, wrapper reader, or custom pipeline may be needed. `transferTo` prioritizes **verbatim character transfer** without per-chunk callbacks.

**Never replace it with a custom "optimized" loop in high-throughput systems without benchmarking**, yet do not cling to legacy loops merely out of habit before `Reader.transferTo` existed if they add no needed capability.

## 19. Boundary and Error Tests Worth Having in CI

A solid test suite for a text-copy function should include at least:

| Case | Input/Output | What to verify |
| --- | --- | --- |
| Empty file | UTF-8 → UTF-8 | `transferTo` returns `0`, empty target file |
| ASCII only | UTF-8 → UTF-8 | Output characters and bytes match |
| Vietnamese text | UTF-8 → UTF-8 | No mojibake |
| Supplementary emoji | UTF-8 → UTF-8 | UTF-16 count differs from `codePointCount` |
| Mixed CRLF and LF | UTF-8 → UTF-8 | Line endings preserved |
| Latin-1 with `é` | ISO-8859-1 → UTF-8 | Same text, different byte counts |
| Malformed UTF-8 input | Invalid byte sequence | **Fail closed**, do not mark output valid |
| US-ASCII output with non-ASCII chars | Unmappable | **Fail closed**, clean up partial output |
| Target exists | `CREATE_NEW` | Not overwritten |
| Source == target | Same file/alias | Rejected before data corruption |
| Missing source file | Invalid input path | Appropriate `IOException` |
| Insufficient permissions | OS-denied file/dir | Exception reported; no forced overwrite |
| Disk full/quota | Writer fails midway | Output not published as complete |
| Writer close fails | Flush/finalization error | Treated as copy failure |
| Concurrent modification | Source mutated during read | Explicit consistency/snapshot policy |
| Very large file | Streaming | Does not load entire file onto heap |
| Unexpected target symlink/hardlink | Untrusted destination | Prevent writing outside allowed scope |

The demo tests most core logic branches. Branches involving disk-full, permissions, concurrency, and symlink races **were not run against a restricted filesystem**, as those are side-effecting integration tests requiring dedicated environments.

**Do not assert exact wording of exception messages in unit tests**: messages depend on OS and provider. Assert the primary exception class or invariants; in many systems, inspect the exception cause chain.

## 20. Production Batch Import/Export Workflow

A text pipeline can be structured in stages:

```text
Input Path + source Charset from data contract
        |
        v
Validate path, permissions, metadata, expected size
        |
        v
Decode via Reader (explicit charset)
        |
        +-- if malformed -> FAIL, quarantine source
        |
        v
transferTo(Writer)
        |
        +-- if unmappable -> FAIL, do not publish output
        |
        v
Close Writer cleanly (flush/encoding completed)
        |
        v
Validate output content / appropriate checksum
        |
        v
Publish via approved move/commit policy
        |
        v
Record char count, byte count, charsets, duration, outcome
```

**Meaningful logging without leaking content:**

- Authorized path/identifier, never sensitive file contents.
- Source charset and target charset.
- UTF-16 `char` count reported by `transferTo`.
- Source and target byte sizes after closing.
- Success/failure status, exception type, and failing stage.
- Processing duration if tracking throughput.
- Byte hashes when **byte equality** is genuinely required, keeping in mind hashes before and after transcoding differ even when text is identical.

When **text equivalence** must be verified, decode both source and target with their respective charsets and compare strings or compute a digest over a canonical text representation. For huge inputs, stream the comparison rather than loading everything into memory. Never treat differing byte counts after transcoding as an error.

## 21. Performance and Scalability Notes

`Reader.transferTo` is convenient, yet does not eliminate underlying costs:

- **Decoding** bytes → chars.
- **Encoding** chars → bytes.
- Buffered filesystem I/O.
- Detecting malformed/unmappable sequences.
- Slow storage, remote mounts, or very large files.

With streaming, pipeline memory stays relatively bounded to buffer sizes (unlike `Files.readString`, which scales with file size). Still, **do not promise "O(1) memory for every Reader/Writer"**, since custom implementations can buffer more and the JVM has other allocations.

When copying many files:

- Bound concurrent I/O tasks to match storage, CPU, and memory.
- Manage open file descriptors.
- Avoid throwing thousands of files blindly into a parallel stream.
- Keep each Reader/Writer within its proper thread/lifecycle without unsynchronized sharing.
- When cancellation or timeouts are needed, handle them at the orchestration/stream layer; `Reader.transferTo` can block and has no built-in timeout parameter.

**Never treat the `long` return value as proof that bytes are durably persisted to disk.** With `BufferedWriter`, closing cleanly indicates API-level completion, while crash durability requires explicit fsync/filesystem guarantees.

## 22. Common Misconceptions

| Misconception | Why it is wrong | Correct approach |
| --- | --- | --- |
| "`transferTo` returns byte count." | `Reader` transfers `char`s, not raw bytes | Count UTF-16 units; measure bytes separately |
| "Java 10 `Reader.transferTo` is obsolete." | Still present in Java SE 25/26 | Use for text copying |
| "`transferTo` auto-closes both streams." | `Reader` Javadoc says **does not close** | Use `try-with-resources` |
| "`transferTo` always flushes/closes the Writer." | No such contract | Close/flush explicitly and check errors |
| "Returning `long` guarantees a complete file." | `close`/`flush` may still fail or publishing isn't done | Check the entire I/O lifecycle |
| "Default charset is safe enough for any file." | May violate source contract | Specify `Charset` explicitly |
| "All `Charset` overloads handle bad bytes identically." | `Files.*` report errors; convenience constructors differ | Choose strict APIs / coder policies |
| "UTF-8 → UTF-8 is always byte-identical." | Malformed input, transforms, or BOMs can differ | Verify per requirements |
| "`String.length()` equals Unicode code points." | Emoji use surrogate pairs | Use `codePointCount` when needed |
| "Text copied via `Reader` preserves file attributes." | `Reader` transfers only characters | Manage metadata separately |
| "`readLine` + `newLine` equals `transferTo`." | Can change CRLF ↔ LF | Use `transferTo` to preserve line endings |
| "Use `Reader.transferTo` to copy ZIP/PDF." | Text decoding corrupts binary files | Use `Files.copy` or byte streams |
| "`CREATE_NEW` means no partial file on error." | New file may already be created and half-written | Clean up or use staged publishing |
| "`Files.isSameFile` eliminates all races." | Check and open are separate steps | Control filesystem/untrusted paths |
| "Different file size after Latin-1 → UTF-8 is a bug." | Bytes per character can differ | Compare decoded text |
| "Changing `file.encoding` after startup fixes files." | Not a per-file charset setting | Pass `Charset` to Reader/Writer |
| "Malformed input bytes can simply be ignored." | Causes silent data loss or corruption | Fail closed per data contract |
| "Calling `transferTo` alone updates production files safely." | Mid-write failures leave partial output | Stage, validate, publish per policy |
| "Target file existing means PASS." | A partial file may also exist | Publish only after close and QA |

## 23. Self-Check Questions and Exercises

### Q1. How does `Reader.transferTo` differ from `InputStream.transferTo`?

**Answer:** `Reader` transfers **characters** and returns UTF-16 `char` count; `InputStream` transfers **bytes** and returns byte count. Use `Reader` for charset handling/transcoding; use `InputStream` or `Files.copy` to preserve raw bytes.

### Q2. Why are two `Charset`s needed?

**Answer:** Input needs to know how to **decode** bytes; output needs to know how to **encode** characters. ISO-8859-1 → UTF-8 is an example with two distinct charsets. Declaring only one while letting the other default makes results unintentionally environment-dependent.

### Q3. Do 30 chars equal 30 code points?

**Answer:** No. In the fixture with emoji 🌍, `Reader.transferTo` returned `30` UTF-16 units while `String.codePointCount` returned `29` code points. The emoji uses two UTF-16 units.

### Q4. Why is Latin-1 to UTF-8 6 source bytes and 7 target bytes?

**Answer:** `"café\r\n"` has six UTF-16 units; `é` takes one byte in Latin-1 and two bytes in UTF-8. Text stays unchanged while byte count increases.

### Q5. How do you avoid overwriting an existing file?

**Answer:** Open the target with `StandardOpenOption.CREATE_NEW`, rather than the default Writer overload that truncates existing files. Also define cleanup for partial output if an exception occurs.

### Q6. Is it safe for source and target to have the same `Path`?

**Answer:** No. A Writer in truncate mode can wipe the file before reading happens. Guard against same-file paths and use non-destructive open policies; in environments with symlinks/races, apply stronger directory and filesystem controls.

### Q7. An exception occurs when closing the Writer, not during `transferTo`: should QA mark PASS?

**Answer:** No. Buffered Writers/encoders may detect errors only during `flush` or `close`. The entire `try-with-resources` block must complete without error before considering the copy successful.

### Q8. What happens when reading bytes `0xC3 0x28` with `Files.newBufferedReader(path, UTF_8)`?

**Answer:** That is malformed UTF-8; the API throws `MalformedInputException` when reading. Do not switch to Latin-1 just to silence the exception without a contract confirming the true charset.

### Q9. Does `transferTo` preserve CRLF?

**Answer:** With standard file Readers/Writers without text transforms, **yes**, because `\r` and `\n` are transferred verbatim. A `readLine` + `newLine` loop can alter separators.

### Q10. Can `Reader.transferTo` copy a PDF?

**Answer:** No. PDF is a binary/byte format; use `Files.copy` or byte streams to avoid text-decoding corruption.

### Q11. What can `CharsetDecoder`/`CharsetEncoder` be used for?

**Answer:** Explicitly defining policies for malformed/unmappable sequences, such as `CodingErrorAction.REPORT` to fail rather than silently substituting. For `Files.newBufferedReader`/`newBufferedWriter`, Javadoc already specifies reporting I/O errors on invalid data for the charset.

## 24. Pre-Production Checklist for Using `Reader.transferTo`

1. Is the source file genuinely **text** rather than binary?
2. Where is the source charset specified? Is it trusted and stored with metadata/config?
3. Does the target charset match the receiving system?
4. Are **`StandardCharsets` constants** used rather than guessing a default charset?
5. Are Reader/Writer closed with **try-with-resources**, including handling close errors?
6. Is it understood that the returned `long` is **UTF-16 `char` units**, not bytes or code points?
7. Are malformed input and unmappable output handled **per data policy**?
8. Are accidental **overwrites/truncations** of the target prevented?
9. Are same-file/symlink cases and permissions checked in the real environment?
10. On error, are **partial outputs** or staging files cleaned up?
11. If replacing an existing file, is there a **validate-then-publish** policy with atomic move where supported?
12. Are CRLF/LF preservation and any normalization requirements clearly distinguished?
13. Are BOMs or Unicode normalization needed, with dedicated tests if so?
14. If byte identity is required, did you switch to **`Files.copy`**?
15. For large files, is streaming used rather than loading the entire file onto the heap?
16. Are concurrent tasks and file descriptors bounded appropriately?
17. Are character counts and byte counts logged as **two distinct metrics**?
18. Are emoji, Vietnamese text, Latin-1 → UTF-8, and fail-closed branches tested?
19. Is the file guaranteed not to be published as successful **before Writer close and QA**?
20. Does it run on a **maintained JDK/runtime** in the actual deployment container/image?

## Conclusion

`Reader.transferTo(Writer)` is an API **from Java 10 that remains applicable** for transferring **all remaining characters** from a Reader to a Writer in order and returning the **number of UTF-16 `char` units transferred**. It **does not** close either stream; callers must manage `try-with-resources` and I/O errors.

The right approach for text is opening source and target with **explicit `Charset`s**, such as `Files.newBufferedReader(source, UTF_8)` and `Files.newBufferedWriter(target, UTF_8, CREATE_NEW, WRITE)`. When converting ISO-8859-1 → UTF-8, text content stays identical while byte counts change. Malformed UTF-8, unmappable characters, and same-file or existing-target collisions must be handled **intentionally**.

The Java 17+ test suite compiled and ran with **`tests=PASS`** across Unicode, line endings, transcoding, and fail-closed branches. This forms a solid foundation for safe text copy/transcoding pipelines; when byte-perfect backups or binary files are needed, **`Files.copy` or byte streams** are the right APIs.

## Official Current References

- [Oracle Java SE 25 — `Reader.transferTo(Writer)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html#transferTo(java.io.Writer)): transferring all characters, returning char count, not closing streams, I/O errors, and `since 10`.
- [Oracle Java SE 25 — `Files.newBufferedReader`, `Files.newBufferedWriter`, `Files.copy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): explicit charsets, encoding errors, and open options.
- [Oracle Java SE 25 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): `UTF_8`, `ISO_8859_1`, `US_ASCII`, `UTF_16`, `UTF_16LE`/`BE`.
- [Oracle Java SE 25 — `CharsetDecoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): decoding error handling, default `REPORT`.
- [Oracle Java SE 25 — `CharsetEncoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): encoding error handling, default `REPORT`.
- [Oracle Java SE 25 — `CodingErrorAction`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE`, and `IGNORE`.
- [Oracle Java SE 25 — `OutputStreamWriter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStreamWriter.html): character-to-byte encoding and substitution/surrogate notes.
- [Oracle Java SE 25 — `InputStreamReader`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html): byte-to-char decoding with `Charset` or `CharsetDecoder`.
- [Oracle Java SE 25 — `StandardOpenOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/StandardOpenOption.html): `CREATE_NEW`, `CREATE`, `TRUNCATE_EXISTING`, `WRITE`, `APPEND`.
- [Oracle Java SE 25 — `String.length()` and `codePointCount`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): Unicode UTF-16 code units and code points.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): context on default charset in modern JDKs; explicit charsets remain best practice when file contracts require them.
