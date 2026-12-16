# Handling BOM, Line Endings, and Final Newlines

When reading or writing text data in Java, picking the right charset only solves how bytes map to characters. A file may also begin with a BOM (Byte Order Mark), use LF, CRLF, or CR line endings, and end either with a trailing newline or immediately after the last content character. These differences can cause a parser to misread the first character, alter file contents on rewrite, or merge two records onto a single line when appending.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, applications must preserve data across runs and recover records when failures occur. Therefore, when working with `InputStream`, `OutputStream`, `Reader`, `Writer`, `Path`, and `Files`, explicitly define the charset, BOM handling, line-ending standard, and final-newline policy. These rules are part of the storage format and should never depend arbitrarily on the machine running the application.

## 1. Bytes, characters, and charsets are three distinct layers

Files on a filesystem contain bytes. When reading a text file, the program decodes bytes into characters using a charset. When writing, the program encodes characters into bytes using the chosen charset.

In Java:

- `InputStream` and `OutputStream` operate on bytes.
- `Reader` and `Writer` operate on characters.
- `InputStreamReader` and `OutputStreamWriter` bridge byte streams and character streams; they require a charset to decode or encode.
- `BufferedReader` and `BufferedWriter` add buffering and convenience operations such as reading line by line or writing line separators.

For example, two files can render the exact same Vietnamese text while having different bytes if one uses UTF-8 and the other uses UTF-16. Conversely, the same sequence of bytes can yield different characters if decoded with the wrong charset.

Specify the charset explicitly:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        StringBuilder result = new StringBuilder();
        String line;
        while ((line = reader.readLine()) != null) {
            result.append(line).append('\n');
        }
        return result.toString();
    }
}
```

This example reads UTF-8 and reconstructs content using LF. It is useful when the application intentionally normalizes line endings, but it does not preserve the original line-ending style or whether the file originally had a trailing newline. The sections below analyze this distinction.

Do not rely on the machine's default charset to read persisted data. Choose the charset according to the file format or published configuration. For new data exchanged across multiple operating systems, UTF-8 is usually the right choice.

## 2. What is a BOM?

A BOM is a marker at the beginning of a byte stream used to identify byte order in certain encodings and sometimes to signal encoding to reading software. In Unicode, the BOM corresponds to the character U+FEFF once decoded as a character. In UTF-8 files, a BOM is optional; in UTF-16, a BOM is commonly used to indicate byte order.

Common byte signatures:

| Encoding | Leading BOM bytes | Meaning |
|---|---|---|
| UTF-8 | `EF BB BF` | UTF-8 signature; not needed to determine byte order |
| UTF-16BE | `FE FF` | Most significant byte first |
| UTF-16LE | `FF FE` | Least significant byte first |
| UTF-32BE | `00 00 FE FF` | UTF-32 big-endian signature |
| UTF-32LE | `FF FE 00 00` | UTF-32 little-endian signature |

UTF-32LE starts with the two bytes `FF FE`, sharing a prefix with the UTF-16LE BOM. Therefore, if an application supports both encodings, it must check the longer UTF-32 signature before checking UTF-16. The Java examples in this lesson support UTF-8 and UTF-16 with BOM while rejecting UTF-32 to prevent misdecoding.

A BOM only acts as an identifier at the start of the file. A U+FEFF character appearing anywhere else can be legitimate content and should not be stripped indiscriminately.

## 3. When to keep or strip a BOM?

The decision depends on the format and the systems that will read the file:

- If the format specifies UTF-8 without BOM, write UTF-8 bytes directly without prepending `EF BB BF`.
- If an import tool requires a UTF-8 BOM to recognize the encoding, write the BOM once at the start of the file.
- When reading a UTF-8 file with a BOM, the application should usually strip the marker before passing content to a parser or business logic, unless the format requires keeping U+FEFF.
- For UTF-16, determine the byte order. You may rely on a BOM if the format allows it; if no BOM is present, use a known encoding convention.
- Never guess the charset from a few content bytes. Multiple encodings can decode the same byte sequence in different ways.

A common bug is reading UTF-8 with `StandardCharsets.UTF_8` and then comparing the first character against `{`, `[`, `#`, or a column header name. If the file starts with a BOM, the first decoded character will be U+FEFF, causing the comparison or parser to fail even though the rest of the content is valid.

For UTF-8, a simple approach when the charset is known for certain is:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8RemovingBom(Path path) throws IOException {
    String text = Files.readString(path, StandardCharsets.UTF_8);
    if (!text.isEmpty() && text.charAt(0) == '\uFEFF') {
        return text.substring(1);
    }
    return text;
}
```

This snippet only strips a UTF-8 BOM that has already been decoded as a leading U+FEFF. It does not detect UTF-16 or UTF-32, nor does it validate input bytes using a custom error policy. If the format permits multiple encodings, inspect the BOM on raw bytes before decoding.

## 4. Detecting the BOM before decoding

To select the right charset, read the leading bytes first, identify supported signatures, skip the BOM bytes themselves, and decode the rest. If no BOM is present, fall back to the default charset specified for the format; the example below defaults to UTF-8.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

record DecodedText(String text, Charset charset, boolean hadBom) {}

final class TextFileReader {
    static DecodedText read(Path path) throws IOException {
        byte[] bytes = Files.readAllBytes(path);
        int offset = 0;
        Charset charset;

        // Check UTF-32 before UTF-16 because UTF-32LE BOM shares the FF FE prefix.
        if (startsWith(bytes, 0x00, 0x00, 0xFE, 0xFF)
                || startsWith(bytes, 0xFF, 0xFE, 0x00, 0x00)) {
            throw new IOException("File uses UTF-32, which is not supported by this reader");
        } else if (startsWith(bytes, 0xEF, 0xBB, 0xBF)) {
            charset = StandardCharsets.UTF_8;
            offset = 3;
        } else if (startsWith(bytes, 0xFE, 0xFF)) {
            charset = StandardCharsets.UTF_16BE;
            offset = 2;
        } else if (startsWith(bytes, 0xFF, 0xFE)) {
            charset = StandardCharsets.UTF_16LE;
            offset = 2;
        } else {
            charset = StandardCharsets.UTF_8;
        }

        CharsetDecoder decoder = charset.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);
        String text = decoder.decode(
                ByteBuffer.wrap(bytes, offset, bytes.length - offset)).toString();
        return new DecodedText(text, charset, offset != 0);
    }

    private static boolean startsWith(byte[] bytes, int... signature) {
        if (bytes.length < signature.length) {
            return false;
        }
        for (int i = 0; i < signature.length; i++) {
            if ((bytes[i] & 0xFF) != signature[i]) {
                return false;
            }
        }
        return true;
    }
}
```

This example requires Java 17 because it uses `record`. `Files.readAllBytes(...)` suits small or medium files; do not load a very large file completely into the heap. For large files, read the first few bytes with an `InputStream` or `PushbackInputStream`, identify the BOM, and pass the remaining stream through an `InputStreamReader` with the selected charset.

`CodingErrorAction.REPORT` instructs the decoder to throw an exception on malformed byte sequences or unmappable characters. This detects corrupted data rather than silently substituting replacement characters. Depending on product requirements, an application may choose `REPLACE`, but it must account for the fact that the content was altered during decoding.

## 5. Common line-ending styles

Line endings are control characters in text content. Three common forms:

| Name | Notation | Bytes in UTF-8 | Where commonly found |
|---|---|---|---|
| LF | `\n` (U+000A) | `0A` | Linux, modern macOS, and many text formats |
| CRLF | `\r\n` (U+000D U+000A) | `0D 0A` | Windows |
| CR | `\r` (U+000D) | `0D` | Some legacy files, notably classic Mac systems |

These are common conventions, not a guarantee that every file on an operating system uses the same style. A file may have been created by another tool, copied from another machine, or contain mixed line endings.

In UTF-16, line-ending characters are encoded as multiple bytes according to byte order; therefore, the UTF-8 byte table above does not apply directly to UTF-16. Always decode using the charset before analyzing line-ending characters.

## 6. How Java reads lines

`BufferedReader.readLine()` recognizes LF, CRLF, and CR. It returns the line's content without the line terminator. Once you use `readLine()`, the program no longer knows whether the original line ended with LF or CRLF.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void printLines(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            System.out.println("Line: " + line);
        }
    }
}
```

`Files.readAllLines(path, charset)` also returns a list of lines without line terminators. `Files.lines(path, charset)` returns a `Stream<String>`; the stream must be closed, typically with `try-with-resources`:

```java
try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(System.out::println);
}
```

Line-reading APIs are appropriate when the application only needs each record's content. If you must preserve exact byte formatting, distinguish CRLF from LF, or know whether the file ends with a trailing newline, read the full text or process the character stream without stripping terminators.

## 7. Normalizing line endings on read and write

A data repository should generally pick a canonical line-ending style to avoid differences across environments. For text files exchanged across platforms, LF is a common choice. When reading legacy data, you can normalize CRLF and CR to LF:

```java
static String normalizeLineEndings(String text) {
    return text.replace("\r\n", "\n").replace('\r', '\n');
}
```

Replacement order matters. Replace CRLF first, then standalone CR. If you replace CR first, a CRLF pair becomes two consecutive LFs.

On write, `Files.writeString(...)` writes the exact characters in the string using the chosen charset; it does not rewrite newlines to the host OS convention. `BufferedWriter.newLine()` and `PrintWriter.println(...)` write the host platform's line separator. If a format mandates LF on all operating systems, write `\n` explicitly.

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeCanonicalLf(Path path, Iterable<String> lines) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        for (String line : lines) {
            writer.write(line);
            writer.write('\n');
        }
    }
}
```

This example writes each element as an LF-terminated line and always places a newline after the final line. If the format requires no trailing newline, or only adds a newline when the list is non-empty, express that policy in the writer function instead of relying on `newLine()`.

Each element of `lines` in the example should be a logical line containing no line-ending characters. If an element already contains `\n` or `\r`, the writer still writes those characters and appends another LF after the element.

Newline normalization alters file bytes even when each line's text is unchanged. Never apply it automatically to binary data, digitally signed files, files with checksums over raw bytes, or formats where CR and LF carry distinct semantics.

## 8. Final lines and trailing newlines

A file can end in two ways:

```text
File A: alpha LF beta
File B: alpha LF beta LF
```

In File A, the final byte belongs to the content `beta`. In File B, a line terminator follows `beta`. Both produce the exact same two logical lines when read with `BufferedReader.readLine()`, because the method strips line terminators and returns `null` when data runs out.

A final newline can matter when:

- Appending records: if the old file lacks a final newline, the new record can merge onto the end of the previous line.
- Comparing versions or generating patches: diff tools distinguish files with and without a final newline.
- Reading with line parsers: some parsers accept an unterminated final line, while others require a delimiter.
- Exchanging text files: many project conventions require a trailing newline so line-oriented tools behave consistently.

Once the full text is read, you can check for a trailing CR/LF terminator:

```java
static boolean hasFinalLineTerminator(String text) {
    if (text.isEmpty()) {
        return false;
    }
    char last = text.charAt(text.length() - 1);
    return last == '\n' || last == '\r';
}
```

This function recognizes LF, CRLF, and CR at the end of a decoded string. It does not treat other Unicode line separators such as U+2028 as newlines of the format under consideration; if your format supports them, extend the rule.

To write a string with an explicit final-newline policy:

```java
static String withFinalLf(String text) {
    String normalized = normalizeLineEndings(text);
    if (normalized.isEmpty() || normalized.endsWith("\n")) {
        return normalized;
    }
    return normalized + "\n";
}
```

The function above normalizes all line endings to LF and appends an LF if the content is non-empty and does not already end with one. If the content is empty, the result stays an empty file; if business logic requires a single blank line, represent it explicitly as `"\n"`.

## 9. Detecting line-ending styles and mixed files

When diagnosing files from external systems, you can count the different newline forms after decoding:

The snippet uses `record`, so it requires Java 16 or later (Java 17 is a common LTS choice).

```java
record LineEndingCounts(int crlf, int lf, int cr) {}

static LineEndingCounts countLineEndings(String text) {
    int crlf = 0;
    int lf = 0;
    int cr = 0;

    for (int i = 0; i < text.length(); i++) {
        char current = text.charAt(i);
        if (current == '\r') {
            if (i + 1 < text.length() && text.charAt(i + 1) == '\n') {
                crlf++;
                i++;
            } else {
                cr++;
            }
        } else if (current == '\n') {
            lf++;
        }
    }

    return new LineEndingCounts(crlf, lf, cr);
}
```

The loop treats CRLF as a single terminator by advancing `i` to skip the following LF. If more than one count is non-zero, the file uses mixed line endings. The application can reject, normalize, or preserve them per requirements; never silently rewrite them if original bytes must be preserved.

When a format requires preserving every terminator verbatim, store both the line content and its terminator type, or process the character stream at a lower level than `readLine()`. Storing only a list of split lines discards this information.

## 10. Appending records and final newlines

For one-record-per-line log files, writers typically append a newline after each record. However, if the existing file does not end with a newline, the first append can concatenate the new record onto the same line.

A format-safe append procedure should:

1. Identify the file's charset, such as UTF-8.
2. Check whether the file exists and whether its final byte/character is a terminator.
3. If the file is non-empty and lacks a trailing terminator, write an LF before the new record.
4. Write the new record and a trailing LF per the chosen format.
5. Coordinate writers if multiple threads or processes may append concurrently.

The simple example below illustrates writing a new record once the application already knows the final-newline status. In real applications, checking that status and appending must be coordinated under the same lock if multiple writers exist:

This example assumes a log file with a UTF-8 and LF contract.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendRecord(Path path, String record, boolean needsSeparator)
        throws IOException {
    String prefix = needsSeparator ? "\n" : "";
    Files.writeString(
            path,
            prefix + record + "\n",
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND,
            StandardOpenOption.WRITE);
}
```

The `needsSeparator` parameter must be computed from the file's state read with the proper charset and newline rules. This snippet does not inspect or lock the file itself; two processes could observe the same state and race to append. For critical data, use `FileLock` or a single-writer mechanism and verify behavior on the target deployment filesystem.

Never write a BOM on every append. A BOM belongs only at the very start of the file; inserting a BOM before each record embeds U+FEFF inside the content and can break parsers.

## 11. Writing UTF-8 with or without a BOM

`Files.writeString(..., StandardCharsets.UTF_8, ...)` encodes strings to UTF-8 without adding a BOM. Example of writing a UTF-8 file without a BOM:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeUtf8WithoutBom(Path path, String content) throws IOException {
    Files.writeString(
            path,
            content,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE);
}
```

If the format mandates a UTF-8 BOM, write the three BOM bytes once before the content:

```java
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeUtf8WithBom(Path path, String content) throws IOException {
    try (OutputStream output = Files.newOutputStream(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        output.write(new byte[] {(byte) 0xEF, (byte) 0xBB, (byte) 0xBF});
        output.write(content.getBytes(StandardCharsets.UTF_8));
    }
}
```

Both functions above write content with the proper charset and open options, but do not yet perform atomic writes, `fsync`, locking, or integrity checks. For critical data, write to a temporary file in the same directory, synchronize as required, and publish the version via your atomic-write workflow. BOM and newline policies must be applied to the content before publishing.

## 12. Separating text normalization from byte persistence

A maintainable design can separate responsibilities into stages:

```mermaid
flowchart TD
    A[Bytes in file] --> B[Detect BOM / select charset]
    B --> C[Decode bytes to characters]
    C --> D[Check newlines and final newline]
    D --> E[Parse records]
    E --> F[Update data in application]
    F --> G[Select charset and newline policy]
    G --> H[Encode to bytes]
    H --> I[Write file via persistence workflow]
```

Each stage has a distinct responsibility:

- BOM detection and charset selection determine how bytes are decoded.
- Newline handling determines how lines are split or normalized.
- The parser determines which content forms valid records.
- The writer determines output byte layout, BOM, and final newline.
- Persistence determines whether writes are atomic, synchronized, and coordinated with other processes.

Do not let the parser guess encodings or let business logic append OS-dependent separators. Keep text-format configuration in one place shared by both reader and writer.

## 13. Testing BOM, newlines, and final lines

Test cases should cover both input byte layout and decoded character results:

1. UTF-8 file without BOM containing ASCII and Vietnamese characters.
2. UTF-8 file with BOM; verify leading U+FEFF is stripped exactly once if policy requires.
3. UTF-16BE and UTF-16LE files with BOM; verify correct byte order selection.
4. File with a UTF-32 BOM; verify the reader either supports it explicitly or rejects it instead of misdecoding as UTF-16.
5. File with invalid UTF-8 bytes; verify `REPORT`/`REPLACE` policy works as designed.
6. Files using LF, CRLF, and CR individually.
7. Files mixing multiple newline styles; verify preserve, normalize, or reject policy.
8. Empty file, single blank-line file, multi-line file, and files with/without a final newline.
9. Appending to a file with a final newline and to one without a final newline.
10. Writing UTF-8 with BOM and without BOM; verify leading bytes match policy.
11. Read-modify-write round-trip; verify newlines and content are preserved or normalized per the format contract.
12. Concurrent writers appending; verify records do not merge or interleave unexpectedly.

When exact byte verification is needed, use `Files.readAllBytes(...)` in tests on small files and compare against expected bytes. When testing line logic, assert both the list of logical lines and the final-newline status separately; these two checks catch different bugs.

## 14. Common misconceptions

| Misconception | Reality |
|---|---|
| UTF-8 always has a BOM | UTF-8 BOM is optional; many UTF-8 files have no BOM |
| Selecting `StandardCharsets.UTF_8` strips BOM automatically | A UTF-8 BOM can be decoded as a leading U+FEFF |
| Without a BOM you can reliably guess the charset | Bytes alone do not reliably identify encoding in all cases |
| `readLine()` preserves original line endings | It strips CR, LF, and CRLF when returning line content |
| `Files.writeString()` adds a trailing newline automatically | It writes the exact string passed to it |
| `BufferedWriter.newLine()` always writes LF | It uses the runtime platform's line separator |
| A file without a trailing newline is corrupted | That is a format choice; the parser must specify whether to accept it |
| You can prepend a BOM before each append | A BOM belongs only at the start of a file, never before every record |
| Normalizing newlines does not alter data | It alters bytes and can affect checksums, signatures, or sensitive formats |

## 15. Design checklist

- [ ] Specify an explicit charset for all text read/write operations.
- [ ] Define whether files allow a BOM and handle leading BOMs properly.
- [ ] If supporting multiple encodings, inspect BOM bytes before decoding and check UTF-32 before UTF-16.
- [ ] Never guess charset when no BOM is present; use configuration or format contracts.
- [ ] Choose the decoding error policy: `REPORT` or `REPLACE`.
- [ ] Specify canonical line endings: LF, CRLF, or preserve original.
- [ ] Avoid `readLine()` when original terminator styles must be retained.
- [ ] Define whether a final newline is mandatory.
- [ ] When appending, check final-newline status and coordinate writers.
- [ ] Never write a BOM when appending records.
- [ ] Separate text normalization from atomic writes, synchronization, and file locking.
- [ ] Test actual bytes, line contents, and final newlines across target environments.

## 16. Self-check

1. What bytes make up a UTF-8 BOM, and why can a UTF-8 decoder return U+FEFF at the start of a string?
2. Why must UTF-32 BOMs be checked before UTF-16 BOMs during encoding detection?
3. What is the difference between LF, CRLF, and CR?
4. Why cannot `BufferedReader.readLine()` tell you whether the original file used CRLF or LF?
5. How do `Files.writeString()` and `BufferedWriter.newLine()` differ when writing newlines?
6. Why can two files with identical logical text lines still differ due to the final newline?
7. What can happen when appending a record to a file that lacks a final newline?
8. Why must a BOM not be written before each append?

A durable text format must specify both encoding and line-boundary representation. A BOM helps identify certain encodings when handled at the proper position; LF, CRLF, and CR govern line separation; and the final newline affects appending and file comparisons. When readers and writers adhere to the same charset, BOM, and newline contract, data can be exchanged and recovered consistently across different environments.
