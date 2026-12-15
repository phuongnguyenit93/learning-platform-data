# Unicode Files, Wrong Encodings, and Oversized Data (Testing and Optimization — Java 11)

A text file is **a sequence of bytes**, whereas a Java `String` represents **a Unicode sequence in UTF-16 code units**. Between these two worlds there is always a **charset/encoding** and decoding rules. Using the wrong charset can turn a file containing “Tiếng Việt — café 😀” into garbled text (*mojibake*); if a file contains corrupted UTF-8, the decoder may throw an error or silently insert the replacement character `U+FFFD` depending on the API/configuration. For large files, seemingly convenient approaches like `Files.readString` or `readAllLines` can also exhaust the heap.

The lesson **“Unicode Files, Wrong Encodings, and Oversized Data”** in the **Testing and Optimization** group focuses on a sustainable strategy on **Java 11 and modern JDKs**:

1. **Explicitly specify the charset in the data contract** (prefer UTF-8 if you control the format).
2. **Detect bad bytes using a strict decoder**; do not silently lose information.
3. **Distinguish malformed bytes from data decoded with the wrong charset that is still valid**.
4. **Handle UTF-8 BOM, newlines, Unicode normalization, and supplementary code points** intentionally.
5. **Enforce resource limits and stream data** for large/untrusted files: byte limit, line limit, record count, output size, timeout, and cancellation policy.
6. **Test with byte-level fixtures and boundary data**, rather than only an ASCII string like `"hello"`.
7. Transcode using `CharsetDecoder` / `CharsetEncoder`, close streams properly, and publish results only after success.

All complete examples below use APIs available in **Java 11**, compiled with `javac --release 11` and run on a modern JDK. Outdated alternatives, relying on the platform default charset, or loading entire files into RAM unnecessarily are avoided.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the differences between **byte**, **charset**, **Unicode code point**, **UTF-16 code unit**, and displayed character (*grapheme cluster*).
- Understand why `new String(bytes, UTF_8)` and `CharsetDecoder.onMalformedInput(REPORT)` behave differently on bad bytes.
- Use `Files.readString(path, UTF_8)` for small, bounded files; know that it can throw `IOException` on invalid byte sequences and `OutOfMemoryError` when the file is too large.
- Distinguish **malformed UTF-8** from **mojibake** caused by using the wrong encoding, even when `U+FFFD` is absent.
- Handle the UTF-8 BOM `EF BB BF` corresponding to `U+FEFF` at the beginning of text; do not mistakenly strip `U+FEFF` characters in the middle of content.
- Know when `Normalizer.Form.NFC` is needed and why `String.length()` is not the number of Unicode code points.
- Use `InputStreamReader` + `CharsetDecoder` and `BufferedReader` with byte/line limits to avoid loading the entire file.
- Read `CRLF`, `LF`, `CR`; clearly state line-counting rules and UTF-16 unit limits.
- Stream-transcode UTF-16LE → UTF-8, handle encode/decode errors, and avoid publishing a partially written target file.
- Design a test matrix for empty files, corrupted bytes, BOM, complex Unicode, very long lines, files exceeding limits, files changing mid-read, output failures, and untrusted inputs.

## 2. From Bytes to Characters in Java

```text
FILE ON DISK
byte[]: EF BB BF 54 69 E1 BA BF 6E 67 20 56 69 E1 BB 87 74 ...
         |
         | CharsetDecoder UTF-8
         v
Unicode text in Java String (UTF-16 code units)
         |
         +--> check BOM / newline / normalization / parsing
         |
         | CharsetEncoder UTF-8 or target charset
         v
OUTPUT BYTES (file / socket / response)
```

Choosing the wrong charset turns the same byte sequence into **different text** or a decoding error. Java **cannot automatically know a file's origin** merely from `.txt` or `.csv` extensions. For production data, encoding must be part of the **file format, protocol, schema, metadata, or import configuration**.

### Easily Confused Concepts

| Concept | Example | Note |
| --- | --- | --- |
| Byte | `0xC3` | Storage unit in files/networks |
| Charset | `StandardCharsets.UTF_8` | How Unicode maps to bytes and vice versa |
| Unicode code point | `U+1F600` (😀) | A logical Unicode value |
| UTF-16 code unit | Java `char` (16-bit) | Code points outside BMP may use **2 code units** |
| Grapheme cluster | A letter with combining diacritics or ZWJ emoji | May consist of **multiple code points** |
| BOM | `EF BB BF` at start of UTF-8 | May appear in files; not mandatory in UTF-8 |
| Replacement character | `U+FFFD` | Often appears when replacing bad bytes; does not by itself prove the source charset |
| Unicode normalization | NFC/NFD | Two visually identical strings can have different code points |
| Line terminator | `\n`, `\r\n`, `\r` | Differs across inputs/platforms |

A brief example: the character `é` can be represented by the code point `U+00E9` or the sequence `e` + combining acute accent `U+0301`. Both usually look identical, yet `String.equals` initially returns `false`. If a data format requires canonical equivalence comparison, **define a normalization policy** (e.g., NFC) and apply it consistently; do not arbitrarily normalize secrets, hash inputs, identifiers, or digital signatures when the contract forbids it.

## 3. Default Charset Changes Across JDK Versions

**Java 11 does not guarantee that the platform default charset is UTF-8** for APIs that use the default charset. For instance, `new FileReader(file)` or `new InputStreamReader(in)` without a charset argument can use the runtime/OS/locale default charset. A UTF-8 file from Linux read on Windows with a legacy charset can produce mojibake.

**Starting in JDK 18, JEP 400 switched the default charset of relevant Java SE APIs to UTF-8 by default.** However, this **does not fix input data encoded in another charset**. Moreover, if the project must run on Java 11, the safe practice remains **always passing the charset explicitly**.

### Recommended Writing Style

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("example.txt");
String text = Files.readString(path, StandardCharsets.UTF_8);
```

This is a **snippet** inside a method declaring/handling `IOException`. Java 11 provides `Files.readString`, and its no-charset overload **already defaults to UTF-8**, unlike APIs relying on `Charset.defaultCharset()`.

When writing small files:

```java
Files.writeString(path, text, StandardCharsets.UTF_8);
```

`Files.writeString` is also available since Java 11. Choose the charset according to the contract; do not treat the OS default as an "encoding detection method". For Unicode files shared across systems, **UTF-8 without BOM** is usually the most compatible choice, though you must follow the specific format if the recipient requires a BOM or UTF-16.

### APIs to Distinguish

| API | Charset Used | Suitable Scope |
| --- | --- | --- |
| `Files.readString(path)` | **UTF-8**, Java 11+ | Small files with known bounds |
| `Files.readString(path, cs)` | Specified charset | Small files, clear format |
| `Files.readAllLines(path, cs)` | Specified charset | Small/medium files needing all lines in a List |
| `Files.lines(path, cs)` | Specified charset | Lazy line reading; **must close Stream** |
| `Files.newBufferedReader(path, cs)` | Specified charset | Streaming read |
| `new InputStreamReader(in, decoder)` | **Custom-configured decoder** | Controlling malformed/unmappable behavior |
| `new String(bytes, cs)` | Specified charset | Converting an in-RAM byte array; errors are typically **replaced**, not fail-fast |
| `new FileReader(path)` on Java 11 | Overload uses **default charset** | Avoid when format must be cross-environment stable |

**Do not rely on `-Dfile.encoding` as the primary fix in an application.** It affects the runtime environment and does not distinguish files with different encodings; passing the specific charset at each I/O boundary is easier to test and maintain.

## 4. Two Kinds of Encoding Errors That Must Be Tested Separately

### 4.1. Truly Malformed UTF-8 Byte Sequences

Example bytes:

```text
C3 28
```

`0xC3` starts a two-byte UTF-8 sequence, but `0x28` is not a valid continuation byte. This is **malformed UTF-8**.

With `CharsetDecoder`:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
```

This snippet requires importing `CharsetDecoder`, `StandardCharsets`, and `CodingErrorAction`. Choosing `REPORT` makes the decoder throw `MalformedInputException` / `UnmappableCharacterException` when used with convenience decode or a suitable Reader.

Three error-handling policies:

| `CodingErrorAction` | Behavior | Risk / Use Case |
| --- | --- | --- |
| `REPORT` | Reports decoding error | Suitable for imports requiring data preservation |
| `REPLACE` | Uses replacement, typically `U+FFFD` | Acceptable in previews, but loses original data |
| `IGNORE` | Drops corrupted bytes | Generally unsuitable for important data due to silent data loss |

`new String(invalidBytes, UTF_8)` is a convenience conversion that can replace malformed sequences; **do not treat the returned string as proof that input bytes were valid**. In contrast, `Files.readString` in Java 11 is specified to throw `IOException` on malformed/unmappable bytes, which is very useful for small files.

### 4.2. Wrong Charset Where Bytes Remain Valid

When UTF-8 bytes are **mistakenly decoded as ISO-8859-1**, that decoder maps every byte 0..255 to Unicode without throwing an error. The result is **mojibake**, potentially without any `U+FFFD`. Saving that "garbled text" as UTF-8 later still creates a **valid UTF-8 file**, so a strict UTF-8 decoder downstream **cannot tell on its own that the text's meaning has been corrupted**.

```text
UTF-8 bytes of valid data
           |
           v
Decoded with ISO-8859-1 -> WRONG yet valid Unicode string
           |
           v
Re-encode that WRONG string as UTF-8 -> VALID UTF-8 bytes
           |
           v
Strict UTF-8 decode still succeeds,
but cannot recover the original meaning.
```

**No charset guessing works reliably for every file lacking metadata.** You can use BOMs, contracts, file headers, locale, heuristics, and content checks to issue warnings, but when accuracy matters, require the data provider to **declare the encoding**. Never silently try multiple charsets and accept the first one that does not throw an exception.

## 5. Example 1 — Valid UTF-8, Malformed Bytes, Mojibake, BOM, and NFC

The program **`UnicodeCodecDemo.java`** creates test files in a temporary directory and checks:
- UTF-8 round-trip with Vietnamese text, diacritics, and emoji.
- `REPORT` decoder and `Files.readString` on invalid byte sequences.
- Wrongly decoding with `ISO_8859_1` **without** producing replacement characters.
- Leading UTF-8 BOM becoming `U+FEFF` in the decoded string.
- Unicode NFC and UTF-16 code-unit length.

Create the file:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;

public final class UnicodeCodecDemo {
    private static String strict(byte[] bytes, Charset charset)
            throws CharacterCodingException {
        return charset.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes)).toString();
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("unicode-codec-");
        Path good = dir.resolve("good.txt");
        Path bad = dir.resolve("bad.txt");
        Path bom = dir.resolve("bom.txt");
        try {
            String original = "Tiếng Việt — café 😀";
            byte[] utf8 = original.getBytes(StandardCharsets.UTF_8);
            Files.write(good, utf8);
            System.out.println("UTF-8 round trip: " +
                    Files.readString(good, StandardCharsets.UTF_8)
                            .equals(original));
            System.out.println("Strict UTF-8 matches: " +
                    strict(utf8, StandardCharsets.UTF_8).equals(original));

            String wrong = strict(utf8, StandardCharsets.ISO_8859_1);
            System.out.println("Wrong Latin-1 equals original: " +
                    wrong.equals(original));
            System.out.println("Wrong Latin-1 has replacement char: " +
                    (wrong.indexOf('\uFFFD') >= 0));
            System.out.println("Mojibake can still be valid UTF-8: " +
                    strict(wrong.getBytes(StandardCharsets.UTF_8),
                            StandardCharsets.UTF_8).equals(wrong));

            byte[] invalid = {(byte) 0xC3, (byte) 0x28};
            Files.write(bad, invalid);
            boolean strictRejected = false;
            try {
                strict(invalid, StandardCharsets.UTF_8);
            } catch (CharacterCodingException e) {
                strictRejected = true;
            }
            System.out.println("Strict decoder rejects malformed: " +
                    strictRejected);
            boolean fileRejected = false;
            try {
                Files.readString(bad, StandardCharsets.UTF_8);
            } catch (IOException e) {
                fileRejected = true;
            }
            System.out.println("Files.readString rejects malformed: " +
                    fileRejected);
            System.out.println("Replacing decoder inserts U+FFFD: " +
                    (new String(invalid, StandardCharsets.UTF_8)
                            .indexOf('\uFFFD') >= 0));

            byte[] withBom = new byte[utf8.length + 3];
            withBom[0] = (byte) 0xEF;
            withBom[1] = (byte) 0xBB;
            withBom[2] = (byte) 0xBF;
            System.arraycopy(utf8, 0, withBom, 3, utf8.length);
            Files.write(bom, withBom);
            String decodedBom = Files.readString(bom, StandardCharsets.UTF_8);
            System.out.println("UTF-8 BOM appears as U+FEFF: " +
                    decodedBom.startsWith("\uFEFF"));

            String composed = "\u00e9";
            String decomposed = "e\u0301";
            System.out.println("Canonically equivalent raw strings differ: " +
                    !composed.equals(decomposed));
            System.out.println("NFC normalized strings equal: " +
                    Normalizer.normalize(composed, Normalizer.Form.NFC)
                            .equals(Normalizer.normalize(decomposed,
                                    Normalizer.Form.NFC)));
            System.out.println("UTF-16 units exceed code points: " +
                    (original.length() > original.codePointCount(
                            0, original.length())));
        } finally {
            Files.deleteIfExists(good);
            Files.deleteIfExists(bad);
            Files.deleteIfExists(bom);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile and run:

```sh
javac --release 11 -encoding UTF-8 UnicodeCodecDemo.java
java UnicodeCodecDemo
```

**Verified exact stdout:**

```text
UTF-8 round trip: true
Strict UTF-8 matches: true
Wrong Latin-1 equals original: false
Wrong Latin-1 has replacement char: false
Mojibake can still be valid UTF-8: true
Strict decoder rejects malformed: true
Files.readString rejects malformed: true
Replacing decoder inserts U+FFFD: true
UTF-8 BOM appears as U+FEFF: true
Canonically equivalent raw strings differ: true
NFC normalized strings equal: true
UTF-16 units exceed code points: true
```

### Explaining Each Group of Results

- **Round trip true:** with the same UTF-8 bytes/charset, Unicode is preserved.
- **Latin-1 false yet no U+FFFD:** ISO-8859-1 decodes a sequence of bytes into the wrong meaning while remaining valid. The absence of `U+FFFD` does **not** prove the data is correct.
- **Mojibake valid UTF-8 true:** bytes emitted after re-encoding garbled text can be completely valid; a strict decoder checks **encoding syntax**, not **Vietnamese semantics**.
- **Strict decoder rejects / readString rejects:** both mechanisms reject the byte sequence `C3 28`. Suitable for imports needing fail-fast behavior.
- **Replacing decoder inserts U+FFFD:** `new String(invalid, UTF_8)` is not a strict validator.
- **BOM appears as U+FEFF:** with `Files.readString(path, UTF_8)`, a leading UTF-8 BOM is read as the `U+FEFF` character; Java does not automatically strip it in this example.
- **NFC normalization:** the two strings representing the same `é` become equal after canonical normalization.
- **UTF-16 units exceed code points:** supplementary emoji outside BMP use two `char`s in Java. `String.length()` does not count code points, let alone user-perceived characters.

**Note:** this test creates files in a temporary directory and deletes them in `finally`; it never writes to any real files.

## 6. UTF-8 BOM and Unicode Normalization Must Follow a Contract

### UTF-8 BOM

The UTF-8 BOM consists of the three bytes `EF BB BF`. It does not indicate little/big endian because UTF-8 has no byte-order issue like UTF-16. Many UTF-8 files do not have a BOM. If the input format allows a BOM and you want to remove it, handle only **a single leading `U+FEFF`**:

```java
if (!text.isEmpty() && text.charAt(0) == '\uFEFF') {
    text = text.substring(1);
}
```

This is a snippet for small files already read into `text`. For large files, handle the BOM at **the start of the stream** without loading the whole file; the second program does that. Do not call `trim()` or `strip()` to "remove the BOM" as it is not a clear contract; also **never delete every `U+FEFF` in the middle of the content**.

### UTF-16BE/UTF-16LE

If the file is UTF-16:
- `StandardCharsets.UTF_16LE`: specifies **little-endian** byte order.
- `StandardCharsets.UTF_16BE`: specifies **big-endian** byte order.
- `StandardCharsets.UTF_16`: reads a leading BOM to select byte order, and has default behavior when a BOM is absent.

**Avoid confusion:** `UTF_16LE` and `UTF_16BE` do not automatically interpret a BOM to switch endianness. If the input has a BOM, determine the policy from the contract; for instance, the transcoding example at the end produces **BOM-less** UTF-16LE in Java code to avoid ambiguity.

### Normalization Can Alter Bytes and Keys

`Normalizer.normalize(text, Normalizer.Form.NFC)` is useful when comparing or looking up canonically equivalent Unicode data. However, it can change code point representations and thus alter encoded bytes. Therefore:
- If the format must **preserve verbatim text**: do not normalize.
- If searching names or display identifiers requires a canonical policy: normalize **once at a defined boundary**.
- For digital signatures, hashes/canonical JSON, tokens, and secrets: strictly follow the **protocol's canonicalization standard**; never modify bytes before verifying.

`NFC` is not a spell-checker or a universal fix for encoding bugs. It cannot turn mojibake back into the original content.

## 7. Oversized Files: Do Not Turn All Data Into a Single `String`

`Files.readString(path, UTF_8)` and `Files.readAllLines(path, UTF_8)` are convenient for small files. However, they require holding **the entire content** in memory:
- `readString` creates a String containing the file content, which can consume substantial RAM.
- `readAllLines` creates a List of many Strings plus List/object overhead.
- When a file is very large, per the Java 11 Javadoc `readString` may throw `OutOfMemoryError`, e.g., for files over 2 GB.
- `Files.readAllBytes` also materializes all bytes; avoid it if the file is large or unbounded.

### Does `Files.lines` Solve Everything?

```java
try (java.util.stream.Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.count();
}
```

This snippet requires `Path path`, imports for `Files`/`StandardCharsets`, and `IOException` handling. `Files.lines` reads lazily and **does not load the whole file upfront**; however, it must be closed in `try-with-resources` because it holds a file handle. I/O errors occurring **while consuming the stream** can surface as `UncheckedIOException`.

**Important:** both `Files.lines` and `BufferedReader.readLine` allocate **one `String` per line**. A file with a single line hundreds of MB long can still spike the heap abnormally. Reading line by line is better than reading the whole file, yet it **does not protect against extremely long lines**. For untrusted input, bound both **total bytes** and **the length of a single record/line**, or parse in chunks.

### Resource Control Sequence

```text
Authorized source path
     |
     v
Check format, max size, and quota
     |
     v
Open InputStream with byte budget
     |
     v
CharsetDecoder REPORT (UTF-8 per contract)
     |
     v
Buffered Reader / scanner with line-unit limit
     |
     v
Process records in place; do not retain all records
     |
     v
Close stream, record metrics/counts, and output result
```

**Input read limits must apply to actual data read**, rather than solely trusting `Files.size(path)` or HTTP `Content-Length`: a file may change after the check, a stream may be a pipe/network socket, or gzip/zip data may expand dramatically upon decompression. Set **limits on both compressed and decompressed bytes** when handling compressed streams.

## 8. Example 2 — Scanner with Byte Limit, Line Limit, BOM, Newline, and Strict UTF-8

The program **`BoundedUtf8ScannerDemo.java`** illustrates reading **without keeping the whole file or an entire line in memory**. It:
- Checks `Files.size` to reject early when a file exceeds quota.
- Uses `ByteLimitInputStream` as an ongoing check layer **during reading**, mitigating the risk of a file growing after the initial check.
- Uses `InputStreamReader` with `CharsetDecoder.REPORT`.
- Reads `Reader.read()` in UTF-16 code units through a small buffer.
- Accepts only a leading BOM `U+FEFF`; counts `CRLF` as one newline while also handling `LF` and `CR`.
- Bounds the number of **UTF-16 code units per line without constructing an oversized String**.
- Tests malformed bytes, oversized files, and oversized lines.

**Explicit definition:** `lineLimit` measures **UTF-16 code units**, not code points or displayed character count. The emoji 😀 consumes two units. For protocols requiring limits in UTF-8 bytes, code points, or grapheme clusters, write a counter matching that contract.

Create the file:

```java
import java.io.BufferedReader;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class BoundedUtf8ScannerDemo {
    private static final class ByteLimitInputStream
            extends FilterInputStream {
        private final long maximum;
        private long consumed;

        ByteLimitInputStream(InputStream source, long maximum) {
            super(source);
            this.maximum = maximum;
        }

        private void count(long amount) throws IOException {
            consumed += amount;
            if (consumed > maximum) {
                throw new IOException("Input byte limit exceeded");
            }
        }

        @Override
        public int read() throws IOException {
            int value = in.read();
            if (value >= 0) {
                count(1);
            }
            return value;
        }

        @Override
        public int read(byte[] data, int off, int len) throws IOException {
            int n = in.read(data, off, len);
            if (n > 0) {
                count(n);
            }
            return n;
        }
    }

    private static final class Summary {
        final long lines;
        final long utf16Units;
        final boolean hadBom;

        Summary(long lines, long utf16Units, boolean hadBom) {
            this.lines = lines;
            this.utf16Units = utf16Units;
            this.hadBom = hadBom;
        }
    }

    private static Summary scan(Path path, long byteLimit, int lineLimit)
            throws IOException {
        if (byteLimit <= 0 || lineLimit <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }
        if (Files.size(path) > byteLimit) {
            throw new IOException("Input byte limit exceeded");
        }

        long lines = 0L;
        long units = 0L;
        int currentLineUnits = 0;
        boolean first = true;
        boolean hadBom = false;
        boolean afterCr = false;
        boolean endedWithSeparator = false;

        InputStream bounded = new ByteLimitInputStream(
                Files.newInputStream(path), byteLimit);
        try (Reader reader = new BufferedReader(new InputStreamReader(
                bounded,
                StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT)
                        .onUnmappableCharacter(CodingErrorAction.REPORT)),
                4096)) {
            int ch;
            while ((ch = reader.read()) != -1) {
                if (first) {
                    first = false;
                    if (ch == '\uFEFF') {
                        hadBom = true;
                        continue;
                    }
                }
                if (ch == '\r') {
                    lines++;
                    currentLineUnits = 0;
                    afterCr = true;
                    endedWithSeparator = true;
                } else if (ch == '\n') {
                    if (afterCr) {
                        afterCr = false;
                        continue;
                    }
                    lines++;
                    currentLineUnits = 0;
                    endedWithSeparator = true;
                } else {
                    afterCr = false;
                    currentLineUnits++;
                    if (currentLineUnits > lineLimit) {
                        throw new IOException("Line UTF-16 unit limit exceeded");
                    }
                    units++;
                    endedWithSeparator = false;
                }
            }
        }

        if (!endedWithSeparator && currentLineUnits > 0) {
            lines++;
        }
        return new Summary(lines, units, hadBom);
    }

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("bounded-utf8-");
        Path valid = dir.resolve("valid.txt");
        Path huge = dir.resolve("huge.txt");
        Path longLine = dir.resolve("longline.txt");
        Path broken = dir.resolve("broken.txt");
        try {
            String text = "\uFEFFA😀\r\nB\nC\rD";
            Files.write(valid, text.getBytes(StandardCharsets.UTF_8));
            Summary s = scan(valid, 1024, 10);
            System.out.println("Logical lines: " + s.lines);
            System.out.println("UTF-16 content units: " + s.utf16Units);
            System.out.println("Leading UTF-8 BOM removed: " + s.hadBom);

            Files.write(huge, new byte[2000]);
            boolean hugeRejected = false;
            try {
                scan(huge, 64, 10);
            } catch (IOException e) {
                hugeRejected = true;
            }
            System.out.println("Oversized input rejected: " + hugeRejected);

            Files.write(longLine,
                    "ABCDE".getBytes(StandardCharsets.UTF_8));
            boolean longLineRejected = false;
            try {
                scan(longLine, 1024, 4);
            } catch (IOException e) {
                longLineRejected = true;
            }
            System.out.println("Oversized line rejected: " +
                    longLineRejected);

            Files.write(broken, new byte[]{
                    (byte) 0xC3, (byte) 0x28});
            boolean malformedRejected = false;
            try {
                scan(broken, 1024, 10);
            } catch (MalformedInputException e) {
                malformedRejected = true;
            }
            System.out.println("Malformed UTF-8 rejected: " +
                    malformedRejected);
        } finally {
            Files.deleteIfExists(valid);
            Files.deleteIfExists(huge);
            Files.deleteIfExists(longLine);
            Files.deleteIfExists(broken);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile and run:

```sh
javac --release 11 -encoding UTF-8 BoundedUtf8ScannerDemo.java
java BoundedUtf8ScannerDemo
```

**Verified exact stdout:**

```text
Logical lines: 4
UTF-16 content units: 6
Leading UTF-8 BOM removed: true
Oversized input rejected: true
Oversized line rejected: true
Malformed UTF-8 rejected: true
```

### Analyzing Tricky Details

**4 lines:** the content is `A😀\r\nB\nC\rD` after stripping the leading BOM. `\r\n` counts as **one** line break; standalone `\n` and `\r` are handled.

**6 content UTF-16 units:** `A` is 1, 😀 is 2, `B` is 1, `C` is 1, `D` is 1. Newlines and BOM are excluded from `utf16Units`. If code point or grapheme cluster counts are needed, define another rule.

**Oversized input rejected:** the `2000 bytes` file is rejected when the budget is only `64 bytes`. `Files.size` is a **fast precheck**; `ByteLimitInputStream` enforces the quota along the actual read path. `InputStreamReader` may read ahead by one buffer, so "limit" here means **refusing to process beyond the quota**, not guaranteeing the OS never reads a byte past the limit.

**Oversized line rejected:** a line with 5 ASCII units is rejected when `lineLimit = 4`, without constructing a huge String. Especially useful when parsing a file containing an abnormally long line.

**Malformed UTF-8 rejected:** the `REPORT` decoder detects bad bytes and throws `MalformedInputException` through the Reader; no replacement character is silently inserted.

**Resource cleanup:** `try-with-resources` closes the Reader and input stream on success or error. Test files are deleted in `finally`.

### Demo Limitations and Production Upgrades

- This program **only counts** characters/lines and does not parse CSV/JSON/records. In real usage, bound **record count**, nesting depth, field counts, field sizes, and total output.
- Do not use an `int` counter for unbounded amounts; apply quotas and appropriate numeric types.
- If parsing CSV with fields containing newlines inside quotes, **logical records do not equal physical lines**. Use a reliable CSV parser with record/field limits and proper quoting.
- When reading HTTP or compressed streams, enforce quotas for **raw/decompressed bytes**, timeouts, cancellation, and backpressure. Never trust file length alone before opening.
- If another process modifies the file while it is being read, results can be inconsistent; for data requiring integrity, use snapshots/immutable inputs or atomic file handoffs.
- Byte limits and line limits must come from contracts/business SLAs; do not copy the example's `1024`/`10` values into production.
- The scanner counts empty lines terminated by separators according to the convention for actual terminated lines; **a trailing newline does not automatically create an extra empty record** in this count. Align the definition with consumers.

## 9. Transcoding Files with Streaming Decoder and Encoder

An import file may **genuinely be encoded in UTF-16LE**. You should not "fix" it by decoding as UTF-8 and finding/replacing garbled characters, since information may already be lost by then. The right path:

```text
UTF-16LE bytes (declared source charset)
         |
         v
CharsetDecoder UTF-16LE + REPORT
         |
         v
Reader -> small char[] buffer -> Writer
         |
         v
CharsetEncoder UTF-8 + REPORT
         |
         v
Write staging file, close and flush successfully
         |
         v
Move to target filename after conversion completes
```

Use `CharsetEncoder.onMalformedInput(REPORT)` and `onUnmappableCharacter(REPORT)` to avoid **silent replacement** while writing. Note that **the correct method name is `onMalformedInput`**, not `onMalformedCharacter`.

### Example 3 — Converting UTF-16LE to UTF-8

Create the file **`StreamingTranscodeDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public final class StreamingTranscodeDemo {
    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("transcode-");
        Path source = dir.resolve("source-utf16le.txt");
        Path target = dir.resolve("result-utf8.txt");
        Path staging = null;
        try {
            String expected = "Đường phố: Hà Nội 😀\r\nDòng hai\n";
            Files.write(source, expected.getBytes(StandardCharsets.UTF_16LE));

            // Production: validate source size and contract up front.
            if (Files.size(source) > 1024 * 1024) {
                throw new IllegalArgumentException("Input too large");
            }
            staging = Files.createTempFile(dir, "pending-", ".tmp");
            try (Reader input = new BufferedReader(new InputStreamReader(
                    Files.newInputStream(source),
                    StandardCharsets.UTF_16LE.newDecoder()
                            .onMalformedInput(CodingErrorAction.REPORT)
                            .onUnmappableCharacter(CodingErrorAction.REPORT)));
                 Writer output = new BufferedWriter(new OutputStreamWriter(
                    Files.newOutputStream(staging),
                    StandardCharsets.UTF_8.newEncoder()
                            .onMalformedInput(CodingErrorAction.REPORT)
                            .onUnmappableCharacter(CodingErrorAction.REPORT)))) {
                char[] buffer = new char[2048];
                int n;
                while ((n = input.read(buffer)) != -1) {
                    output.write(buffer, 0, n);
                }
            }
            Files.move(staging, target,
                    StandardCopyOption.REPLACE_EXISTING);
            staging = null;

            String actual = Files.readString(target, StandardCharsets.UTF_8);
            System.out.println("Transcode preserves Unicode text: " +
                    actual.equals(expected));
            System.out.println("CRLF preserved: " +
                    actual.contains("\r\n"));
            System.out.println("UTF-8 output starts with BOM: " +
                    actual.startsWith("\uFEFF"));
            System.out.println("Output valid UTF-8: true");
        } finally {
            if (staging != null) {
                Files.deleteIfExists(staging);
            }
            Files.deleteIfExists(source);
            Files.deleteIfExists(target);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile and run:

```sh
javac --release 11 -encoding UTF-8 StreamingTranscodeDemo.java
java StreamingTranscodeDemo
```

**Verified exact stdout:**

```text
Transcode preserves Unicode text: true
CRLF preserved: true
UTF-8 output starts with BOM: false
Output valid UTF-8: true
```

### Why Is This Example Suitable for Larger Files?

- Converts via `char[2048]`, **without** needing to allocate a String holding the whole file during transcoding.
- `InputStreamReader` uses the exact **UTF-16LE** decoder rather than relying on the default charset.
- The strict UTF-8 encoder writes bytes and can report errors if input UTF-16 units are invalid.
- `CRLF` is preserved because the example transcodes directly instead of using `readLine` and re-attaching new line endings.
- UTF-8 output has no BOM because the `UTF_8` encoder **does not add a BOM automatically** in this usage.
- Uses a `staging` temporary file and **only moves to the target name after the converter closes successfully**, preventing users from mistaking a partially written target file for a complete result.
- The test uses `Files.readString` to verify the **small file** created by the program itself; do not use `readString` in a production file-processing path.

**Limitation to note:** `Files.move(staging, target, REPLACE_EXISTING)` **does not guarantee an atomic rename**. If the product requires atomic handoff, consider `StandardCopyOption.ATOMIC_MOVE` on filesystems that support it and handle `AtomicMoveNotSupportedException` according to policy; also pay attention to fsync/durability if crash safety against power loss is required.

The demo checks `Files.size` once on an input it created itself. **For sources that can change or are untrusted**, combine an in-stream byte limit like `ByteLimitInputStream` from Example 2, add an **output bytes** limit, and handle input cancellation. If output exceeds quota, discard the staging file instead of moving it to target. Avoid creating temp files in shared directories with inappropriate permissions.

## 10. Large Files and Compressed Content: Limit at the Right Layer

### File Size Is Not Total Parser Cost

A 10 MB file can:
- Contain a single 10 MB line.
- Contain millions of tiny lines causing List/String allocation overhead.
- Contain Unicode characters outside BMP requiring more UTF-16 units.
- Contain a deeply nested or huge JSON/CSV field.
- Be a compressed file expanding to many GB.
- Contain millions of values causing the application to build an object graph many times larger than the file on disk.

Therefore, design quotas across **multiple layers**:

| Layer | Suggested Limit | Reason |
| --- | --- | --- |
| Raw input bytes | Limit actual bytes read | Prevent oversized files or changing inputs |
| Decompressed bytes | Upper bound on unzip/gzip output | Prevent zip/decompression bombs |
| Line / record size | UTF-8 bytes, UTF-16 units, or code points per contract | Prevent a single overly long line |
| Record count | Maximum number of records | Prevent unbounded objects or DB writes |
| Nesting depth | JSON/XML/recursive format depth | Prevent stack overflow/CPU blowup |
| Output size | Byte budget for staging/output | Prevent full disk |
| Wall-clock duration | Timeout/cancellation | Prevent hanging files, slow producers |
| Parallelism | Number of concurrent files/chunks | Prevent multiplying memory and file handles |

**Important:** `Files.size` is point-in-time metadata (time-of-check). A file object may be modified afterward; enforcing limits while reading is the primary line of defense. In systems needing consistent snapshots, use immutable files/atomic producer handoffs or proper locking/versioning.

### Why Is mmap Not Magic?

`FileChannel.map` can help certain random-access workloads, but:
- Mapping a huge file does not automatically solve memory pressure or parser object allocations.
- You must manage file offsets, mapping ranges, lifecycle, and byte/char boundaries.
- Splitting buffers mid-**UTF-8 multi-byte sequence** or UTF-16 surrogate pair can break decoders unless state is maintained.
- Never map an untrusted file and cast its `long` size to `int` without checking.

For sequential text processing, **a streaming decoder + fixed-size buffer** is a simpler, safer, and more testable foundation.

### Practical Performance

- Choose a sensible buffer size and benchmark on real workloads; buffers that are too small cause excessive I/O, while overly large buffers multiply memory across concurrent files.
- Do not build an unbounded `StringBuilder` for an entire file or line.
- Avoid `String.concat` in per-character read loops when incremental processing is possible.
- Reading in chunks handles multibyte encodings correctly **when using a stateful decoder**, rather than calling `new String(chunk, UTF_8)` independently on each chunk.
- If integrity is required, compute checksums/hashes over **raw bytes** while streaming; to verify canonical text, define normalization and encoding policies.
- When an encoding error occurs, prefer returning diagnostics with filename, byte offset, or record location (without logging raw secrets) rather than guessing repairs.

## 11. Test Matrix for Unicode and Large Files

A solid test suite should cover **positive**, **negative**, **boundary**, and **resource-limit** cases:

| Case | Input / Condition | Expected Result |
| --- | --- | --- |
| Empty file | `byte[0]` | Reads successfully, 0 lines per scanner policy |
| ASCII | `abc\n` | No errors; newlines handled correctly |
| Vietnamese | “Tiếng Việt” UTF-8 | Accurate round-trip |
| Supplementary Unicode | Emoji outside BMP | Correct code points, `String.length` exceeds code points |
| Combining marks | `e + U+0301` and `U+00E9` | May differ on raw equality; equal after NFC |
| UTF-8 BOM | `EF BB BF` + content | Per policy: detect/strip **leading BOM** |
| Embedded U+FEFF | `U+FEFF` mid-file | Not stripped indiscriminately |
| Malformed UTF-8 | `C3 28` | `REPORT` decoder rejects |
| Truncated UTF-8 | Missing trailing continuation bytes | Rejected |
| Wrong charset yet valid | UTF-8 bytes decoded as ISO-8859-1 | Mojibake, not necessarily an exception |
| Valid legacy charset | File declared as ISO-8859-1/UTF-16LE | Decoded with the right source charset |
| CRLF | `\r\n` | One separator per line policy |
| CR / LF | `\r` / `\n` | Counted accurately and distinguished if business rules require |
| Trailing newline | `a\n` | Does not create an extra empty record outside policy |
| Very long line | Exceeds `lineLimit` | Rejected before allocating unbounded String |
| Oversized file | `Files.size > byteLimit` or file grows | Rejected |
| Byte boundary | UTF-8 code point split across buffer boundary | Stateful decoder stays accurate |
| Two files concurrently | Separate files, shared quota | Do not share mutable decoders across threads |
| Truncated UTF-16 | Missing half of final code unit | Strict decoder rejects |
| Output failure | No space/permission/encoder failure | Incomplete staging not published |
| Compressed bomb | Decompressed data exceeds cap | Aborted, staging cleaned up |
| Partial/changed file | Source modified mid-read | Clear integrity/snapshot policy |

**Note on the "byte boundary" experiment:** reading independent chunks and calling `new String(chunk, UTF_8)` can insert replacements when a code point is split across two chunks. `InputStreamReader`/`CharsetDecoder` preserves state across reads and handles this properly. When writing a custom `ByteBuffer` parser, follow the `CharsetDecoder` `decode(..., endOfInput)` and `flush` protocol, retaining unconsumed bytes.

## 12. How to Test to Avoid "Passing Tests, Failing in Production"

### Build Fixtures **from Bytes**, Not Just from Strings

If a test must verify malformed UTF-8, construct **real invalid `byte[]`** such as `C3 28`. Once passed through a `String` using replacement, the test may only be checking data **after modification**, no longer testing the decoder on failure.

When testing valid Unicode, use:
- A string containing Vietnamese, emoji, and combining marks.
- Encode with the right charset via `getBytes(StandardCharsets.UTF_8)`.
- Read back and check equality/code points.
- Check BOM, line breaks, and normalized form **per contract**.

### Do Not Treat Overly Broad Catches as Correct

If testing for `MalformedInputException` with `catch (Exception)`, a `NoSuchFileException` or permission error will produce a false "pass". In Demo 2, the malformed case catches **`MalformedInputException` specifically**. In Demo 1, `Files.readString` catches `IOException` because that is the API contract and the test created the file, while the strict decoder explicitly catches `CharacterCodingException`. In production test suites, assert the appropriate **error type and cause**.

### Avoid Relying on Console Encoding

Windows/CI consoles may render Unicode differently depending on terminal/font/output encoding, even when **file bytes are right**. Verify **byte arrays and String equality**, rather than relying solely on terminal screenshots. All three demos print **ASCII labels and booleans** so verification depends minimally on the console.

### Do Not Draw Conclusions from One Performance Measurement

For large files:
- Measure throughput MB/s, CPU, allocation rate, peak used heap, and GC pauses.
- Try multiple file sizes and line-length distributions.
- Compare `readString`/`readAllLines` **only on safely sized files**, and streaming on bounded workloads.
- Warm up or at least separate startup/JIT effects.
- Account for disk cache, SSD/HDD, and filesystem impact.
- Enforce clear quotas before benchmarking untrusted inputs.

**Do not generate multi-GB files on production disks just to "test things out".** You can construct chunked fixtures with small limits in a test environment and simulate boundary/large-line cases without wasting real disk space.

## 13. Common Pitfalls to Avoid

**Pitfall 1 — Using `new FileReader(path)` on Java 11 and assuming it is always UTF-8.** Wrong: default-charset APIs depend on the runtime prior to JDK 18.

**Pitfall 2 — Assuming every `String` has a length equal to user-perceived characters.** Wrong: UTF-16 code units differ from code points/grapheme clusters.

**Pitfall 3 — Using `new String(bytes, UTF_8)` and concluding the bytes are valid.** Wrong: replacements may have occurred.

**Pitfall 4 — Thinking no `U+FFFD` means no encoding bug.** Wrong: mojibake can still be valid Unicode.

**Pitfall 5 — Fixing garbled text with NFC.** NFC only performs canonical normalization; it does not restore the wrong source charset.

**Pitfall 6 — Guessing encoding from `.txt`/`.csv` extensions.** File extensions do not carry a reliable charset contract.

**Pitfall 7 — Always stripping BOM by deleting every `U+FEFF`.** Only handle a **leading BOM** when the format allows it.

**Pitfall 8 — Reading very large files with `Files.readString`.** Risks heap spikes/OOME.

**Pitfall 9 — Assuming `Files.lines` always uses constant memory.** A single massive line can still allocate a massive String.

**Pitfall 10 — Forgetting to close `Stream<String>` from `Files.lines`.** File handles can leak.

**Pitfall 11 — Calling `new String(chunk, UTF_8)` per chunk.** Code points split across boundaries can break.

**Pitfall 12 — Relying solely on `Files.size` without limiting actual bytes read.** Files can change or streams may lack metadata.

**Pitfall 13 — Limiting only compressed size without limiting decompressed bytes.** Vulnerable to decompression bombs.

**Pitfall 14 — Using `BufferedReader.readLine` without bounding record length.** Can allocate huge Strings.

**Pitfall 15 — Catching `Exception` and treating any error as malformed Unicode.** Masks I/O/permission failures.

**Pitfall 16 — Decoding with the wrong charset where data still decodes without content checks.** A common source of mojibake.

**Pitfall 17 — Writing directly to the target file while transcoding, leaving partial output.** Use staging and publish only upon success.

**Pitfall 18 — Assuming `Files.move(..., REPLACE_EXISTING)` is always atomic.** There is no such guarantee.

**Pitfall 19 — Splitting Unicode strings mid-surrogate pair to shard output.** Can produce malformed UTF-16 during encoding.

**Pitfall 20 — Using `String.toLowerCase()` with the default locale for all identifiers.** Locale-independent case folding needs an appropriate policy such as `Locale.ROOT`, and not all Unicode equality is case-insensitive.

**Pitfall 21 — Assuming JDK 18's UTF-8 default automatically fixes legacy Windows source files.** Wrong: you must know the file's real charset.

**Pitfall 22 — Assuming one ASCII test covers Unicode.** You need Vietnamese, emoji, combining marks, BOM, malformed bytes, and boundary splits.

## 14. Practice Exercises

### Exercise 1 — Distinguishing Malformed and Mojibake

Run `UnicodeCodecDemo.java`. Why is `Wrong Latin-1 has replacement char: false` while `Wrong Latin-1 equals original: false`? Can a strict UTF-8 decoder automatically detect text that became mojibake during an earlier import?

### Exercise 2 — Creating Additional Bad Bytes

Add a UTF-8 fixture missing its trailing continuation byte at EOF. Use `CharsetDecoder.REPORT` and check the specific exception. Compare with `new String(bytes, UTF_8)` using replacement behavior.

### Exercise 3 — BOM

Insert `U+FEFF` in the middle of file content after a letter. Why should a parser only strip a **leading** `U+FEFF` when permitted by the contract, instead of stripping all occurrences?

### Exercise 4 — Unicode Counting

Use a `String` containing emoji and `e\u0301`. Compare `length()`, `codePointCount(...)`, and user-perceived character count. Why does the scanner's `lineLimit` count **UTF-16 units** rather than automatically counting "characters"?

### Exercise 5 — Newlines

Run `BoundedUtf8ScannerDemo.java`. Check the results with `A\r\nB\nC\rD`, an empty file, a file containing only `\n`, and a file containing `A\n`. State the scanner's line-counting rules without relying on the OS default newline.

### Exercise 6 — Long Line and Byte Limit

Expand the `ABCDE` line to 10,000 characters. With a limit of 100 UTF-16 units, does the application allocate a 10,000-character String before rejecting? If a file grows during scanning, why are both a metadata check and an in-stream byte counter needed?

### Exercise 7 — Transcoding

Run `StreamingTranscodeDemo.java`. Change the source to UTF-16BE and the decoder to `StandardCharsets.UTF_16BE`, then check the output. Next, intentionally use the wrong decoder and explain why the code may throw an error or produce wrong content.

### Exercise 8 — Partial Output

Have the transcoding program read a truncated file or lack write permission. Design a test ensuring **no incomplete target file is published**. If atomic handoff is needed, how should `ATOMIC_MOVE` not being supported by the filesystem be handled?

### Exercise 9 — Compressed Data

A 5 MB gzip file can decompress to 2 GB. Propose two separate quotas for compressed and decompressed bytes, line/record limits, and how to close streams on rejection.

### Exercise 10 — Proper Benchmarking

Compare reading a safe 10 MB file via `Files.readString` versus a streaming parser. Measure allocation, CPU, wall time, peak heap, GC, and line count. Why can you not pick a solution based on a single run?

### Completion Checklist

- [ ] Understand bytes ↔ charset ↔ Unicode String and code points/UTF-16 units.
- [ ] Specify charsets explicitly without relying on Java 11 defaults.
- [ ] Know that Java 11's `Files.readString` defaults to UTF-8 yet suits only small files.
- [ ] Distinguish malformed UTF-8 from valid-byte mojibake.
- [ ] Use `CharsetDecoder.REPORT` and `CharsetEncoder.REPORT` when fail-fast is needed.
- [ ] Understand UTF-8 BOM, UTF-16LE/BE BOM behavior, and NFC normalization.
- [ ] Know that `Files.lines` must be closed and a single huge line can still create memory pressure.
- [ ] Enforce byte limits, line limits, stream closure, and decompression/output quotas.
- [ ] Run the three Java 11 programs and verify stdout.
- [ ] Never write incomplete output files to production locations.
- [ ] Test boundary cases, not just the ASCII happy path.

## 15. Official, Currently Applicable References

1. [Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): `readString`, `writeString`, `newBufferedReader`, `lines`, resource handling, and very-large-file caveats.
2. [Java SE 11 — CharsetDecoder](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/CharsetDecoder.html): malformed/unmappable bytes, `REPORT`, `REPLACE`, `IGNORE`, and stateful decoding.
3. [Java SE 11 — CharsetEncoder](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/CharsetEncoder.html): strict encoding, UTF-16 surrogate errors, and `onMalformedInput`.
4. [Java SE 11 — CodingErrorAction](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/CodingErrorAction.html): the three error-handling actions.
5. [Java SE 11 — StandardCharsets](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard UTF-8, UTF-16, UTF-16LE/BE, ISO-8859-1, and ASCII.
6. [Java SE 11 — InputStreamReader](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStreamReader.html): byte-to-character bridge, charset/decoder, and read-ahead.
7. [Java SE 11 — Normalizer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/text/Normalizer.html): NFC/NFD and normalization forms.
8. [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400): change from JDK 18, not retroactively applied to all default-dependent APIs on Java 11.
9. [Unicode Consortium — UTF & BOM FAQ](https://www.unicode.org/faq/utf_bom.html): BOM bytes, UTF-8/UTF-16 rules, and U+FEFF.
10. [Java SE 11 — Files.move / StandardCopyOption](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/StandardCopyOption.html): `REPLACE_EXISTING` and `ATOMIC_MOVE`.
11. [Java SE 25 — Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): cross-check of read/write APIs maintained on modern JDKs.
12. [Java SE 11 — String](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html): UTF-16 units, `length`, and `codePointCount`.

**Conclusion:** handling Unicode files properly requires **explicit contract charsets, strict decoders, tests built from raw bytes, and deliberate BOM/normalization handling**. When files are too large, **stream and bound resources at the right layers** — do not use `readString`/`readAllLines` on unbounded inputs, do not assume `readLine` protects against huge lines, and do not trust `Files.size` alone. When transcoding, **strict decode → strict encode → publish via staging**, testing both data and error paths to maintain correctness and operability on Java 11 as well as modern JDKs.