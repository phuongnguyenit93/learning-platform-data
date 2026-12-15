# Testing Vietnamese Text, Supplementary Characters, and Multi-OS Data in Java

## 1. Objectives and Scope

A Vietnamese string may look right on a developer's machine yet break when read from a file, transferred across Windows/Linux/macOS, or displayed in a terminal. Common causes include: **charset mismatch**, **slicing inside a surrogate pair**, **confusing byte count with character count**, **different NFC/NFD forms**, **CRLF/LF line endings**, **UTF-8 BOM**, **corrupted byte data**, or **OS-dependent file paths**.

This lesson builds a modern test suite for the **Character Sets** topic, using Java 17+ to demonstrate each phenomenon with standalone programs. Java 7 already introduced `java.nio.file` and `StandardCharsets.UTF_8`; APIs used in examples such as `Files.readString/writeString` (Java 11+) and `String.codePoints()` (Java 8+) are explicitly noted. Unicode, charset, and portability knowledge remains directly applicable in modern Java.

After this lesson, you will be able to:

1. Test the **String → UTF-8 bytes → file → String** round-trip and compare both text and bytes.
2. Distinguish **UTF-8 bytes**, **UTF-16 code units (`char`)**, **Unicode code points**, and **grapheme clusters**.
3. Handle supplementary characters like emojis without slicing between high/low surrogates.
4. Test Vietnamese text in Unicode **NFC/NFD** forms and know when normalization is appropriate.
5. Detect **malformed UTF-8**, test REPORT/REPLACE decoders, and encode Strings with invalid surrogates.
6. Test **CRLF/LF**, **BOM**, and the difference between visually identical text and identical bytes.
7. Write file operations using `Path.resolve` and explicit charsets, instead of hardcoded separators or the default charset.
8. Build a **Windows, Linux, macOS** test matrix without mistaking a run on one machine for proof across all OSes.

**Verification scope:** All eight illustrative programs were compiled with `javac -encoding UTF-8 --release 17` and run with stdout matching the results shown in this lesson in the test environment. They are designed to be portable across multiple OSes; we do not claim they have been executed on all of Windows, Linux, and macOS. Confirming cross-OS behavior requires running CI on real runners.

## 2. Character and Byte Layers Are Not the Same

~~~text
Logical Unicode data
        |
        v
java.lang.String (UTF-16 code units in the API)
        |
        | Encode with an explicit charset
        v
UTF-8 bytes -> file / network / queue
        |
        | Decode with the same charset
        v
java.lang.String on the receiving side
        |
        | If required by contract: normalize NFC
        v
Comparison, storage, search, display
~~~

**Three types of checks to separate:**

- **String equality:** do the original text and read-back text satisfy `equals()`?
- **Byte equality:** do stored/transmitted bytes match the specification, including BOM and newlines?
- **Canonical equivalence:** do two Unicode strings that look equivalent yet have different code points need normalization before comparison?

A font lacking an emoji does not make the UTF-8 file wrong. Conversely, two files that look identical can differ in bytes due to NFC/NFD or CRLF/LF.

| Concept | Meaning | How to check |
| --- | --- | --- |
| UTF-8 byte | Octet unit of files/protocols; one code point can take 1–4 bytes | `text.getBytes(UTF_8).length` |
| UTF-16 code unit | 16-bit `char` unit in the `String` API | `text.length()` |
| Unicode code point | Value such as `U+0111` or `U+1F680` | `text.codePointCount(0,text.length())` |
| Grapheme cluster | User-perceived “character”, sometimes spanning multiple code points | Requires a grapheme segmentation API |
| Charset | Rules encoding and decoding bytes ↔ characters | `StandardCharsets.UTF_8` |
| Normalization | Canonical/compatibility transform, e.g., NFC/NFD | `java.text.Normalizer` |
| Line ending | Line-break characters in data | `\n`, `\r\n`, `\r` |
| UTF-8 BOM | Leading byte signature (if present in format) | `EF BB BF` → may appear as U+FEFF |

Fixture suites should not contain only ASCII. For Vietnamese, include samples with `ă â ê ô ơ ư đ`, acute/grave/hook/tilde/dot-below tone marks, uppercase letters, combining-mark forms, and a few emojis.

## 3. Explicit Charset: The First Principle

With Java 17+:

~~~java
Files.writeString(file, text, StandardCharsets.UTF_8);
String restored = Files.readString(file, StandardCharsets.UTF_8);
~~~

This is a snippet inside a method with `file` of type `Path`, `text` of type `String`, and appropriate imports.

- `Files.writeString/readString` use the specified charset; they do not rely on the machine's default encoding.
- The overloads of **these specific two APIs** without a charset parameter also use UTF-8 by contract since Java 11. Passing it explicitly still makes code clearer.
- Since Java 18, JEP 400 applies UTF-8 by default to Java SE APIs within its scope, though compatibility flags and documented exceptions still exist.
- On JDK 17 and earlier, the default charset can depend on OS/locale. Do not assume an external file automatically becomes UTF-8 simply because the runtime is a newer JDK.
- File charset is **different** from `.java` source-file reading encoding at compile time and also different from terminal display encoding/fonts.

Save source files containing Vietnamese/emojis in UTF-8 and compile with `javac -encoding UTF-8`. If a protocol fixes UTF-8, declare the charset at every I/O boundary. Use another charset only when an external data contract genuinely requires it.

Sources: [Files Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html), [StandardCharsets Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html), [JEP 400](https://openjdk.org/jeps/400).

## 4. Example 1: Round-Tripping Vietnamese Through a Real File

Create `VietnameseRoundTripDemo.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public class VietnameseRoundTripDemo {
    public static void main(String[] args) throws Exception {
        String original =
                "Tiếng Việt: Trường, Nguyễn, ă â ê ô ơ ư đ, 🚀";
        Path file = Files.createTempFile("unicode-roundtrip-", ".txt");

        try {
            Files.writeString(file, original, StandardCharsets.UTF_8);
            String restored = Files.readString(file, StandardCharsets.UTF_8);
            byte[] disk = Files.readAllBytes(file);

            System.out.println("sameText=" + original.equals(restored));
            System.out.println("sameBytes=" + Arrays.equals(disk,
                    original.getBytes(StandardCharsets.UTF_8)));
            System.out.println("containsVietnamese=" +
                    restored.contains("Nguyễn"));
            System.out.println("containsRocket=" +
                    restored.contains("🚀"));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 VietnameseRoundTripDemo.java
java VietnameseRoundTripDemo
~~~

Verified stdout:

~~~text
sameText=true
sameBytes=true
containsVietnamese=true
containsRocket=true
~~~

Explanation:

1. The temporary file is created via the API, without hardcoding Windows or Unix paths.
2. `writeString` converts the String to UTF-8; `readString` decodes with UTF-8.
3. `equals` compares the actual full content, rather than just checking whether Vietnamese diacritics print in the terminal.
4. `Files.readAllBytes` reads the actual bytes on disk; `Arrays.equals` compares against expected bytes from `original.getBytes(UTF_8)`.
5. The two `contains` checks confirm the test vector genuinely contains Vietnamese text and a non-BMP character.
6. `finally` cleans up the file; random temporary paths are not printed to stdout because they vary by machine.

**Limitation:** Round-tripping between an encoder and decoder using the same implementation can still miss a bug shared by both. For formats needing byte precision, add **canonical byte fixtures** verified independently (such as expected hex or a checksum-verified file), rather than relying solely on `writeString` followed by `readString` from the same library.

### 4.1. Recommended Test Dataset

| Category | Example | Purpose |
| --- | --- | --- |
| ASCII | `Hello 123` | Baseline |
| NFC Vietnamese | `Tiếng Việt, Trường, Nguyễn` | Accented letters |
| Upper/Lowercase | `ĐẮK LẮK / đắk lắk` | Tone marks and Đ |
| Combining marks | `a + U+0306 + U+0301` | NFD/canonical equivalence |
| Supplementary characters | `🚀` U+1F680 | Surrogate pair and 4 UTF-8 bytes |
| ZWJ-joined emoji | One emoji with multiple code points | Grapheme differs from code point |
| Empty string | `""` | Zero-length |
| Line endings | LF, CRLF, CR | Different bytes despite identical logical lines |
| Invalid bytes | `C3 28` | Decode REPORT/REPLACE |
| UTF-8 BOM | `EF BB BF` | U+FEFF policy |
| Lone surrogate | High surrogate without low surrogate | Malformed encode |

If files are read from a partner, also add fixtures from real bytes provided by that partner and preserve format/charset per contract.

## 5. Example 2: Supplementary Characters Are Not a Single `char`

Java strings are indexed by UTF-16 code units. Emoji `🚀` is **one code point** U+1F680, yet requires **two code units**: a high surrogate and a low surrogate.

For `"A🚀đ"`:

| Part | UTF-16 units | Code points | UTF-8 bytes |
| --- | ---: | ---: | ---: |
| `A` | 1 | 1 | 1 |
| `🚀` | 2 | 1 | 4 |
| `đ` | 1 | 1 | 2 |
| **Total** | **4** | **3** | **7** |

Create `SupplementaryCodePointsDemo.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.stream.Collectors;

public class SupplementaryCodePointsDemo {
    public static void main(String[] args) {
        String text = "A🚀đ";

        System.out.println("utf16Units=" + text.length());
        System.out.println("codePoints=" +
                text.codePointCount(0, text.length()));
        System.out.println("utf8Bytes=" +
                text.getBytes(StandardCharsets.UTF_8).length);
        System.out.println("highSurrogate=" +
                Character.isHighSurrogate(text.charAt(1)));
        System.out.println("lowSurrogate=" +
                Character.isLowSurrogate(text.charAt(2)));
        System.out.println("rocketCodePoint=" +
                String.format("U+%04X", text.codePointAt(1)));
        System.out.println("afterSecondCp=" +
                text.offsetByCodePoints(0, 2));
        System.out.println("stream=" + text.codePoints()
                .mapToObj(cp -> String.format("U+%04X", cp))
                .collect(Collectors.joining(",")));
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 SupplementaryCodePointsDemo.java
java SupplementaryCodePointsDemo
~~~

Stdout:

~~~text
utf16Units=4
codePoints=3
utf8Bytes=7
highSurrogate=true
lowSurrogate=true
rocketCodePoint=U+1F680
afterSecondCp=3
stream=U+0041,U+1F680,U+0111
~~~

- `charAt(1)` and `charAt(2)` are the two halves of the surrogate pair, not two emojis.
- `codePointAt(1)` returns the full U+1F680.
- The first two code points occupy three UTF-16 units, so `offsetByCodePoints(0,2)==3`.
- `String.codePoints()` returns an `IntStream` since Java 8.
- A code point is **not yet a grapheme cluster**: letters with combining marks and ZWJ emojis can comprise multiple code points yet one user-perceived character.

### 5.1. Avoid Slicing Inside a Surrogate Pair

Code **at risk of corrupting Unicode**:

~~~java
String text = "A🚀đ";
String broken = text.substring(1, 2); // Only a high surrogate.
~~~

This is a snippet inside a method, not a standalone file. Proper way to extract the second code point:

~~~java
int from = text.offsetByCodePoints(0, 1);
int to = text.offsetByCodePoints(0, 2);
String rocket = text.substring(from, to);
~~~

Validate code point counts/bounds if offsets come from external data. When splitting long strings for storage/transmission, likewise avoid slicing inside a surrogate pair. If a UI limit is measured in displayed **graphemes**, use an appropriate Unicode segmentation tool instead of only `length()`/`codePointCount()`.

Sources: [String Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html), [Character Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html).

## 6. Example 3: Vietnamese NFC/NFD Forms and `String.equals()`

The Vietnamese character `ắ` can be:

- Composed **NFC**: one code point `U+1EAF`.
- Decomposed **NFD**: `a` U+0061 + breve U+0306 + acute U+0301.

Two strings can look identical, yet their **code points and UTF-8 bytes differ**. `String.equals()` does not perform Unicode normalization automatically. UTF-8 encoders do not normalize text either.

Create `VietnameseNormalizationDemo.java`:

~~~java
import java.text.Normalizer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class VietnameseNormalizationDemo {
    public static void main(String[] args) {
        String nfc = "\u1EAF";
        String nfd = "a\u0306\u0301";

        System.out.println("visuallySameButEquals=" + nfc.equals(nfd));
        System.out.println("nfcCodePoints=" +
                nfc.codePointCount(0, nfc.length()));
        System.out.println("nfdCodePoints=" +
                nfd.codePointCount(0, nfd.length()));
        System.out.println("sameAfterNfc=" +
                Normalizer.normalize(nfd, Normalizer.Form.NFC).equals(nfc));
        System.out.println("sameAfterNfd=" +
                Normalizer.normalize(nfc, Normalizer.Form.NFD).equals(nfd));
        System.out.println("rawBytesEqual=" + Arrays.equals(
                nfc.getBytes(StandardCharsets.UTF_8),
                nfd.getBytes(StandardCharsets.UTF_8)));
        System.out.println("normalizedBytesEqual=" + Arrays.equals(
                Normalizer.normalize(nfc, Normalizer.Form.NFC)
                        .getBytes(StandardCharsets.UTF_8),
                Normalizer.normalize(nfd, Normalizer.Form.NFC)
                        .getBytes(StandardCharsets.UTF_8)));
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 VietnameseNormalizationDemo.java
java VietnameseNormalizationDemo
~~~

Stdout:

~~~text
visuallySameButEquals=false
nfcCodePoints=1
nfdCodePoints=3
sameAfterNfc=true
sameAfterNfd=true
rawBytesEqual=false
normalizedBytesEqual=true
~~~

**Choose an explicit policy:**

1. If the application needs search/comparison under **canonical equivalence**, normalize to NFC at defined boundaries and apply it consistently on both sides.
2. If you need to store original bytes, compute checksums, or verify digital signatures, **do not silently normalize** and claim the data is unaltered.
3. Do not arbitrarily substitute NFKC/NFKD for NFC: compatibility normalization can erase character/formatting distinctions that business logic needs to keep.
4. Do not impose a normalization rule on **file content** based on the OS. Filesystem **filenames** may have their own rules, but file content is a separate data path.

Sources: [Normalizer Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html) and [Unicode normalization FAQ](https://www.unicode.org/faq/normalization.html).

## 7. Example 4: Testing CRLF and LF Line Endings

Three common sequences:

| Form | Characters | UTF-8/ASCII Bytes |
| --- | --- | --- |
| LF | `\n` | `0A` |
| CRLF | `\r\n` | `0D 0A` |
| CR | `\r` | `0D` |

An LF file and a CRLF file can look like the exact same two lines, yet **their bytes and hashes differ**.

Create `LineEndingRoundTripDemo.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class LineEndingRoundTripDemo {
    public static void main(String[] args) throws Exception {
        String lf = "dong1\ndong2\n";
        String crlf = "dong1\r\ndong2\r\n";
        Path file = Files.createTempFile("line-endings-", ".txt");

        try {
            Files.writeString(file, crlf, StandardCharsets.UTF_8);
            String restored =
                    Files.readString(file, StandardCharsets.UTF_8);

            System.out.println("exactCrlf=" + restored.equals(crlf));
            System.out.println("sameAsLf=" + restored.equals(lf));
            System.out.println("crlfCount=" + restored.lines().count());
            System.out.println("lfCount=" + lf.lines().count());

            String canonical = restored
                    .replace("\r\n", "\n")
                    .replace("\r", "\n");
            System.out.println("normalizedEqualsLf=" +
                    canonical.equals(lf));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 LineEndingRoundTripDemo.java
java LineEndingRoundTripDemo
~~~

Stdout:

~~~text
exactCrlf=true
sameAsLf=false
crlfCount=2
lfCount=2
normalizedEqualsLf=true
~~~

**Key points to remember:**

- `Files.readString` preserves the line separators in the file; it does not convert CRLF to LF.
- `String.lines()` from Java 11 splits into logical lines without preserving separators inside the lines, so byte-different inputs still yield the same line count.
- If a format requires **canonical LF**, normalize intentionally by replacing CRLF first and then CR, as in the example. If the format requires preserving them, **do not normalize**.
- `System.lineSeparator()` depends on the environment; do not use it as a rule to emit fixed LF.
- Some *lines*-writing overloads use the platform separator. Read each method's exact contract rather than assuming all `Files.write` overloads behave alike.
- In repositories that convert line endings on checkout, protect byte fixtures; byte-exact tests cannot rely on files being silently rewritten by editors or VCS.

## 8. Example 5: Invalid UTF-8 — REPORT or REPLACE?

Bytes `C3 28` are invalid in UTF-8: `C3` starts a multi-byte sequence, yet `28` is not a valid continuation byte.

Three selectable policies:

- `CodingErrorAction.REPORT`: reports an error so the system handles/rejects bad data.
- `CodingErrorAction.REPLACE`: replaces the invalid segment with `U+FFFD`; content is **no longer original**.
- `CodingErrorAction.IGNORE`: drops the invalid segment; use only under an intentional contract because it can lose content.

Create `MalformedUtf8Demo.java`:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class MalformedUtf8Demo {
    public static void main(String[] args) throws Exception {
        byte[] invalid = {(byte) 0xC3, (byte) 0x28};
        Path file = Files.createTempFile("invalid-utf8-", ".txt");

        try {
            Files.write(file, invalid);

            try {
                Files.readString(file, StandardCharsets.UTF_8);
                System.out.println("readString=accepted");
            } catch (java.io.IOException ex) {
                System.out.println("readString=" +
                        ex.getClass().getSimpleName());
            }

            try {
                StandardCharsets.UTF_8.newDecoder()
                        .onMalformedInput(CodingErrorAction.REPORT)
                        .decode(ByteBuffer.wrap(invalid));
                System.out.println("strict=accepted");
            } catch (CharacterCodingException ex) {
                System.out.println("strict=" +
                        ex.getClass().getSimpleName());
            }

            String replacement = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPLACE)
                    .decode(ByteBuffer.wrap(invalid)).toString();

            System.out.println("replacementFirstCp=" +
                    String.format("U+%04X", replacement.codePointAt(0)));
            System.out.println("replacementSecond=" +
                    replacement.charAt(1));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MalformedUtf8Demo.java
java MalformedUtf8Demo
~~~

Verified stdout:

~~~text
readString=MalformedInputException
strict=MalformedInputException
replacementFirstCp=U+FFFD
replacementSecond=(
~~~

Interpretation: `Files.write(file, invalid)` writes **raw bytes** to the file. `Files.readString(...,UTF_8)` in this case throws an `IOException` of subclass `MalformedInputException`. The strict REPORT decoder rejects; the REPLACE decoder inserts U+FFFD and continues reading `(` from the valid byte.

**Do not use `new String(bytes,UTF_8)` as a strict validator** if the contract is to catch every invalid byte: convenience overloads may replace malformed bytes without throwing. When data quality matters, record the error and ask the source to send the right encoding instead of guessing another charset.

Sources: [CharsetDecoder Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html) and [CodingErrorAction Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CodingErrorAction.html).

## 9. Example 6: Unpaired Surrogate During Encoding

A `String` can contain a high surrogate without a matching low surrogate, for instance from slicing inside an emoji with `substring`. When strictly encoding to UTF-8, that string must be treated as malformed Unicode input.

Create `UnpairedSurrogateDemo.java`:

~~~java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class UnpairedSurrogateDemo {
    public static void main(String[] args) {
        String broken = "\uD83D";

        System.out.println("units=" + broken.length());
        System.out.println("unpairedHigh=" +
                Character.isHighSurrogate(broken.charAt(0)));

        try {
            StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(broken));
            System.out.println("strict=accepted");
        } catch (CharacterCodingException ex) {
            System.out.println("strict=" +
                    ex.getClass().getSimpleName());
        }

        byte[] replaced = broken.getBytes(StandardCharsets.UTF_8);
        System.out.println("convenienceBytes=" + replaced.length);
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 UnpairedSurrogateDemo.java
java UnpairedSurrogateDemo
~~~

Stdout:

~~~text
units=1
unpairedHigh=true
strict=MalformedInputException
convenienceBytes=1
~~~

**Do not mistake** `convenienceBytes=1` for preserved Unicode data. The convenience API used a replacement byte for the malformed input; the original emoji cannot be recovered from the lone surrogate half. When data accuracy is required, avoid splitting strings across surrogate pairs and enforce strict encoding checks where appropriate.

Source: [CharsetEncoder Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetEncoder.html).

## 10. Example 7: UTF-8 BOM

A UTF-8 BOM is the three bytes `EF BB BF` at the beginning of some files. When decoded by certain APIs, it can become a `U+FEFF` character **at the start of the String**, causing literal comparisons to fail. UTF-8 does not need a BOM to determine byte order; whether to accept or strip a BOM depends on the format/protocol contract.

Create `Utf8BomDemo.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class Utf8BomDemo {
    public static void main(String[] args) throws Exception {
        String content = "Xin chào";
        byte[] payload = content.getBytes(StandardCharsets.UTF_8);
        byte[] withBom = new byte[payload.length + 3];

        withBom[0] = (byte) 0xEF;
        withBom[1] = (byte) 0xBB;
        withBom[2] = (byte) 0xBF;
        System.arraycopy(payload, 0, withBom, 3, payload.length);

        Path file = Files.createTempFile("bom-", ".txt");
        try {
            Files.write(file, withBom);
            String read = Files.readString(file, StandardCharsets.UTF_8);

            System.out.println("hasLeadingBom=" +
                    (!read.isEmpty() &&
                     read.charAt(0) == '\uFEFF'));
            System.out.println("equalsWithoutHandling=" +
                    content.equals(read));

            String stripped = read.startsWith("\uFEFF")
                    ? read.substring(1) : read;
            System.out.println("equalsAfterExplicitStrip=" +
                    content.equals(stripped));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 Utf8BomDemo.java
java Utf8BomDemo
~~~

Verified stdout with `Files.readString(..., UTF_8)`:

~~~text
hasLeadingBom=true
equalsWithoutHandling=false
equalsAfterExplicitStrip=true
~~~

**Right policy:** If the format allows stripping a BOM, process the marker only **at the start of the stream**. Do not mechanically strip every U+FEFF inside text. If byte preservation or digital signatures are required, do not alter the file and claim the data is unchanged. Test with actual CSV/JSON/XML parsers: each format/library may have its own BOM rules.

Source: [Unicode BOM FAQ](https://www.unicode.org/faq/utf_bom.html).

## 11. Example 8: Portable File Paths with `Path.resolve`

File **content** encoding differs from how **paths** are written. Do not hardcode a path like `"data\\reports\\text.txt"` and assume backslash is the separator on every OS. With NIO, use `Path.resolve`:

~~~java
Path file = root.resolve("data").resolve("sample.txt");
~~~

This is an illustrative snippet with `root` of type `Path`.

Create `CrossPlatformPathDemo.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public class CrossPlatformPathDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("portable-text-");
        Path child = root.resolve("data");
        Path file = child.resolve("sample.txt");
        String original = "Lập trình Java - 😃";

        try {
            Files.createDirectories(child);
            Files.writeString(file, original, StandardCharsets.UTF_8);

            System.out.println("exists=" + Files.isRegularFile(file));
            System.out.println("name=" + file.getFileName());
            System.out.println("textEqual=" +
                    original.equals(Files.readString(file,
                            StandardCharsets.UTF_8)));
            System.out.println("bytesEqual=" +
                    Arrays.equals(original.getBytes(StandardCharsets.UTF_8),
                            Files.readAllBytes(file)));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(child);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 CrossPlatformPathDemo.java
java CrossPlatformPathDemo
~~~

Stdout when the filesystem permits creating temporary directories/files:

~~~text
exists=true
name=sample.txt
textEqual=true
bytesEqual=true
~~~

The program does not print random absolute paths, so test output is independent of temporary directory names and separators. Cleanup deletes the file first, child directory next, and parent directory last.

**Portability limitation:** `Path.resolve` does not guarantee that all filesystems share the same rules for Unicode filenames, reserved names, case sensitivity, filename normalization, permissions, path length, or space limits. If storing **Vietnamese/emoji filenames** is required, run real filename creation/read tests on Windows/Linux/macOS and the specific filesystems. Do not infer file-content behavior from how an OS normalizes filenames.

Source: [Path Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html).

## 12. Designing a Cross-Platform Test Matrix

A passing result on one machine proves only that the code works **in that environment**. To claim support for Windows/Linux/macOS, run the same test/fixture suite on real runners.

| Test Suite | Windows | Linux | macOS | What to compare |
| --- | --- | --- | --- | --- |
| Vietnamese UTF-8 + emoji | Run CI | Run CI | Run CI | String and byte equality |
| Code points/surrogates | Run | Run | Run | 4 UTF-16 units, 3 code points, 7 bytes |
| Unicode NFC/NFD | Run | Run | Run | Raw differs, NFC canonical equal |
| Malformed UTF-8 | Run | Run | Run | REPORT rejects, REPLACE U+FFFD |
| Unpaired surrogate | Run | Run | Run | Strict encoder rejects |
| CRLF/LF | Run | Run | Run | Literal bytes and canonicalization match |
| BOM | Run | Run | Run | U+FEFF per reader/format |
| Temp path/file | Run | Run | Run | Created, bytes read, deleted |
| Filenames with accents/emoji | Test real filesystem | Test real filesystem | Test real filesystem | Success/error handling policy |
| CLI and terminal | Target terminals | Target locales | Target fonts/terminals | Separate glyph display from bytes |
| JDK release | Minimum and current | Minimum and current | Minimum and current | Compile/test with right APIs |

### 12.1. Which Expectations Should Not Be Hardcoded?

Do not require the following values in stdout to be identical across every OS:

- `System.getProperty("os.name")` or `file.separator`.
- `System.lineSeparator()`.
- `Charset.defaultCharset()` when JDK/configuration is uncontrolled.
- Paths returned by `Files.createTempFile` or `createTempDirectory`.
- Exact compiler/JVM error message text.
- How fonts and terminals directly render emojis/Vietnamese diacritics.

**Keep stable** assertions on bytes, code points, boolean equality, and expected error branches for the same fixture. This pinpoints data bugs instead of confusing them with display differences.

### 12.2. Storing Fixtures Properly in a Project

- Use byte-verified UTF-8 files, without relying on editors rewriting them.
- Add separate LF and CRLF fixtures; beware checkout/Git settings that rewrite line endings automatically.
- Use raw byte fixtures for malformed and BOM cases, rather than generating them with a writer and calling them canonical bytes circularly.
- When using checksums, verify them from reviewed canonical data.
- Record JDK, OS, locale, filesystem, and charset info when a test fails.
- Limit logging of sensitive data: do not print full user input merely to debug encoding.

### 12.3. Source, File, and Terminal Are Different Boundaries

- **Source:** Java files encoded in UTF-8 and `javac -encoding UTF-8`.
- **File/network:** `StandardCharsets.UTF_8` or the contract charset.
- **Terminal:** stdout configuration, console code page, and fonts affect rendering. A file with valid bytes whose console lacks glyphs does not mean content is corrupted.

JEP 400 in JDK 18 does not let you conclude that every terminal/console will always render emojis properly. Test CLIs separately if the product depends on terminal output.

## 13. When Data Passes Through HTTP, CSV, JSON, and Databases

Charset is only **one layer** of a protocol. To preserve Vietnamese across a system:

**HTTP/JSON:** Know the exact encoding and media type; use a proper JSON parser/serializer to handle escaping and structure. Do not concatenate arbitrary strings and treat the result as valid JSON.

**CSV:** Charset does not solve quoting. Vietnamese fields containing commas, quotes, or newlines require a format-compliant CSV parser/serializer. Explicitly choose separator and newline per the interchange format.

**Database:** Driver, column type, and collation must support Unicode. Do not patch mojibake with arbitrary `getBytes`/`new String` loops lacking provenance. DB normalization and string comparison rules may differ from Java's policies.

**Hashes/signatures:** NFC/NFD, BOM, and CRLF/LF can change bytes and therefore change digests. Define canonicalization before computing hashes/signatures; do not modify after signing.

**Maximum length:** If the network limits **bytes**, count `getBytes(UTF_8).length`; if counting **code points**, use `codePointCount`; if counting user-perceived characters/glyphs, use grapheme segmentation. Do not use one length function for all three.

**Large files:** `Files.readString` reads everything into a String; for large files use `Files.newBufferedReader(path, UTF_8)` and stream line by line, keeping in mind that line-by-line reading does not preserve exact separators if byte-exact round-tripping is the goal.

## 14. Common Mistakes

| Misconception | Correct conclusion |
| --- | --- |
| “Modern Java defaults to UTF-8, so we don't need to know external data encodings.” | Protocol charset must be determined separately; JEP 400 does not fix legacy files. |
| “Text looks nice, so the file bytes must be right.” | Verify UTF-8 bytes and content. |
| “`String.length()` is the number of visible characters.” | Counts UTF-16 units, not graphemes. |
| “An emoji is always one `char`.” | Supplementary characters need a surrogate pair. |
| “Slicing at any UTF-16 offset is safe.” | Can create an unpaired surrogate. |
| “Two Vietnamese letters that look alike must be `equals`.” | NFC/NFD can differ in string/bytes. |
| “The UTF-8 encoder normalizes Unicode automatically.” | No. Choose normalization explicitly. |
| “Normalizing does not alter signed data.” | It can change bytes and hashes. |
| “`new String(bytes,UTF_8)` always throws an error on malformed bytes.” | It may replace; strict decoders use REPORT. |
| “If the encoder outputs one byte, the original surrogate was preserved.” | It may be a replacement. |
| “CRLF and LF have the same bytes.” | CRLF uses two bytes, LF one byte. |
| “`String.lines()` proves line separators are preserved.” | It splits logical lines and strips separators. |
| “UTF-8 BOM should be stripped anywhere it appears.” | Handle only at the start of the stream per contract. |
| “Joining paths with `\\` always works on Unix.” | Use `Path.resolve`. |
| “File contents on macOS are always NFD.” | Filenames and file contents are two separate layers. |
| “Testing on one OS means cross-platform tested.” | Must run on target OSes. |
| “Terminal not rendering emojis means corrupted bytes.” | May simply be missing glyphs/fonts or output settings. |

## 15. Pull Request Checklist

1. Do tests cover full Vietnamese diacritics, NFC/NFD, emojis, unpaired surrogates, invalid bytes, BOM, and LF/CRLF?
2. Are Java source files saved in UTF-8 and does the build specify the right encoding?
3. Do file/network/DB boundaries use contract charsets without unexpected default dependence?
4. Do tests compare both Strings and bytes when lossless round-tripping is required?
5. Does the code distinguish bytes / UTF-16 units / code points / graphemes when checking lengths?
6. Is slicing inside surrogate pairs avoided?
7. Is there an explicit NFC normalization or raw-preservation policy?
8. Are line endings preserved where needed and normalized only where required?
9. Is leading-file BOM handled per contract?
10. Do strict decoders report errors instead of silently losing information?
11. Are large files read as streams when needed?
12. Are paths built with `Path` and tested with real Unicode filenames if the product requires them?
13. Has CI run on Windows/Linux/macOS on the target JDK?
14. Are there independent byte fixtures so writer/reader bugs cannot mask each other in passing tests?
15. Are console glyph checks separated from byte-data checks?
16. Are OS/JDK/charset details recorded in failing test reports?
17. Are temporary files/directories cleaned up and IOExceptions handled properly?
18. Is sensitive data kept out of logs when reporting Unicode errors?
19. Are real CSV/JSON parsers/serializers used instead of merely changing charsets?
20. Is it clearly reported **which environments were actually run** and **which are only planned**?

## 16. Self-Check Questions

**1.** What is `"A🚀đ".length()`?  
**Answer:** 4 UTF-16 code units; 3 code points, 7 UTF-8 bytes.

**2.** Why is slicing `substring(1,2)` wrong in this example?  
**Answer:** It takes only the emoji's high surrogate, creating an invalid UTF-16 string.

**3.** Do NFC `"ắ"` and NFD `"a\u0306\u0301"` have the same bytes?  
**Answer:** No. Only after consistent NFC normalization do they yield the same canonical form.

**4.** Does UTF-8 encoding automatically normalize all Vietnamese characters?  
**Answer:** No. UTF-8 is a byte encoding; normalization is a separate operation.

**5.** Are bytes `C3 28` valid under UTF-8?  
**Answer:** No. Strict decoder REPORT rejects them; REPLACE can produce U+FFFD.

**6.** Can an unpaired high surrogate be strictly UTF-8 encoded without loss?  
**Answer:** No. The encoder reports malformed input.

**7.** Does `Files.readString` preserve CRLF when a file contains CRLF?  
**Answer:** Yes; it does not automatically convert all newlines to LF.

**8.** Why is `String.lines()` insufficient for verifying newline bytes?  
**Answer:** It represents logical lines and strips the original separators.

**9.** Which bytes compose a UTF-8 BOM?  
**Answer:** `EF BB BF` at the beginning of a file, which can become U+FEFF after decoding.

**10.** Should every U+FEFF in a file be removed?  
**Answer:** No. Handle BOM only at the beginning per spec, or preserve it if exact bytes are required.

**11.** Why use `Path.resolve`?  
**Answer:** Avoids hardcoding OS-specific separators; the provider handles paths appropriately.

**12.** Does Java 18 defaulting to UTF-8 guarantee every console prints emojis cleanly?  
**Answer:** No. Terminal/font/output encoding is a separate layer.

**13.** Is `javac -encoding UTF-8` for source files or runtime output files?  
**Answer:** For the compiler reading Java source files.

**14.** If a file is very large, is `Files.readString` always good?  
**Answer:** No; use a buffered reader/streaming to bound memory.

**15.** Does passing once on Windows prove it works on Linux/macOS?  
**Answer:** No. Real runners on each supported OS are required.

## 17. Official Sources

- [Java SE 26 — StandardCharsets](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8 and required charsets.
- [Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): readString/writeString, byte I/O, newlines, decode errors.
- [Java SE 26 — String](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): UTF-16 units, surrogates, and code points.
- [Java SE 26 — Character](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html): code points and surrogate pairs.
- [Java SE 26 — Normalizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): NFC/NFD.
- [Java SE 26 — CharsetDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html): decoding error policies.
- [Java SE 26 — CharsetEncoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetEncoder.html): strict encoding and unpaired surrogates.
- [Java SE 26 — CodingErrorAction](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CodingErrorAction.html): REPORT, REPLACE, IGNORE.
- [Java SE 26 — Path](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html): provider-aware path handling.
- [Java SE 7 — StandardCharsets](https://docs.oracle.com/javase/7/docs/api/java/nio/charset/StandardCharsets.html): milestone introducing `UTF_8` in Java 7, not to replace current API docs.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): change since JDK 18.
- [Unicode — Normalization FAQ](https://www.unicode.org/faq/normalization.html): Unicode canonical forms.
- [Unicode — BOM FAQ](https://www.unicode.org/faq/utf_bom.html): BOM and U+FEFF.
- [Oracle — Migrating from JDK 8](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html): charset defaults and JDK upgrades.

**Takeaway:** Portable text data is not just “it renders fine on my machine”. Specify **UTF-8 at byte boundaries**, distinguish **UTF-16/code points/graphemes**, test **NFC/NFD**, invalid data, BOM, and CRLF/LF, use the **Path API**, and run a fixed fixture suite on **Windows/Linux/macOS**. Report a platform as PASSED only after tests have genuinely been executed on that platform.