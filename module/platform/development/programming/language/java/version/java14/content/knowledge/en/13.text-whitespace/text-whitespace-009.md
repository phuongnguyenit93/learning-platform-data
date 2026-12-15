# Distinguishing Text Normalization from Charset Selection When Writing Files in Java

## 1. Two Distinct Questions: What Content Is in the String, and What Bytes Are in the File?

When creating a text file in Java, there are at least **two independent decisions**:

1. **Text normalization**: What should the characters in the `String` be? Do you need to strip indentation white space, unify `\r\n` to `\n`, keep or remove a trailing newline, or apply Unicode NFC/NFD normalization?
2. **Charset selection (character encoding)**: When writing that `String` to a file, which **character → byte** rule should be used—for example, `StandardCharsets.UTF_8` or `UTF_16LE`?

A concise diagram:

~~~text
Data source / text block / network input
             |
             v
      String in Java
             |
    (normalize content per policy)
             v
      Desired String
             |
     (encode with Charset)
             v
        Byte sequence
             |
       write to file
~~~

**Normalization does not choose the charset; choosing a charset does not normalize white space.** This is an essential distinction when working with text blocks and Vietnamese data.

Consider two strings:

~~~java
String a = "Hello\n";
String b = "Hello\r\n";
~~~

`a` and `b` differ in **characters**: one has LF (U+000A), while the other has CR (U+000D) followed by LF. Even when both are written using UTF-8, they still produce **different byte sequences**. Switching from UTF-8 to UTF-16LE does not make `a.equals(b)` true either.

Conversely, **the same String** written with UTF-8 and UTF-16LE usually produces **different bytes**, yet reading them back **with their respective charsets** reconstructs the exact same String.

## 2. Three Layers to Keep Separate in Your Mental Model

| Layer | Data being handled | Typical Java tools | What the tool does |
| --- | --- | --- | --- |
| Character content | `String` consisting of characters, spaces, line breaks | `stripIndent()`, `strip()`, `replace()`, `Normalizer.normalize()` | Can alter the String's character sequence |
| Encoding/decoding | Relationship between characters and bytes | `Charset`, `StandardCharsets.UTF_8`, `Files.writeString/readString` | Converts String to bytes or bytes to String |
| Storage | Actual byte sequence in a file | `Path`, `Files.write`, `Files.readAllBytes` | Reads/writes bytes; file paths or `.txt` extensions do not determine charset |

**Example:** If `text` holds `"A\nB\n"`, UTF-8 encodes these ASCII characters into bytes `41 0A 42 0A` (hexadecimal). UTF-16LE encodes the same String as `41 00 0A 00 42 00 0A 00`. Both preserve the LF line-break meaning; they differ only in byte representation.

Do not say "normalize to UTF-8" when you mean stripping spaces or converting CRLF to LF. UTF-8 is a **charset**, whereas stripping white space or converting CRLF is a **content-transformation policy**.

## 3. White-Space Normalization: Operations That Actually Change Characters

### 3.1. Incidental indentation in text blocks

With a Java text block:

~~~java
String html = """
    <p>Hello</p>
      <p>World</p>
    """;
~~~

The String value takes the form:

~~~java
String html = "<p>Hello</p>\n  <p>World</p>\n";
~~~

The compiler stripped **incidental indentation** according to text block rules, while preserving the two intentional spaces before the second line and keeping the trailing LF because the closing `"""` is on its own line.

Text blocks have been a standard language feature since **Java 15**, so examples in this lesson use **Java 17+**. In source code, a text block's line terminators are normalized to LF, then incidental white space is stripped, and then escape sequences are decoded. These steps happen when creating the **String value**, before the program selects a charset to write to a file.

Therefore **a text block does not automatically "save as UTF-8"**. It creates a String; outputting bytes happens in the I/O API.

### 3.2. Normalizing line-ending forms

Common line-ending characters:

- `\n` (LF, U+000A): common in protocols and files on Unix/Linux, and also the result of line-terminator normalization in text blocks.
- `\r\n` (CRLF, U+000D U+000A): common in text from Windows or certain formats/protocols.
- `\r` (CR): a legacy line-ending form, still occasionally encountered in data.

If the data contract requires **every line ending to be LF**, you can use:

~~~java
static String toLf(String text) {
    return text.replace("\r\n", "\n").replace('\r', '\n');
}
~~~

You must replace `\r\n` **before** `\r` so you do not turn one CRLF into two LFs. The method performs only the defined rule; it does not remove blank lines or other white space.

Changing String content with `toLf` is **different** from calling `Files.writeString(..., StandardCharsets.UTF_8)`. The file-writing API encodes **whatever line endings are already in the String**, and does not automatically convert `\r\n` to `\n` just because UTF-8 was selected.

**Warning:** do not convert every `\r` mechanically if standalone CR characters have special meaning in the input data. Before normalizing, confirm the file's format and contract.

### 3.3. Stripping indentation and white space

APIs that are easily confused:

| API | Primary purpose | Consequences to watch |
| --- | --- | --- |
| `stripIndent()` (Java 15+) | Strips incidental indentation across multiple lines, preserving relative indentation | Can strip trailing white space from each line and normalize line endings to LF |
| `indent(int)` (Java 12+) | Adds or removes indentation per line | Normalizes line endings; can affect the trailing newline |
| `strip()` (Java 11+) | Removes Unicode white space at the **beginning and end of the entire String** | Can delete a trailing LF or intentional blank lines |
| `stripLeading()`, `stripTrailing()` | Removes white space at the start or end of the entire String | Not equivalent to stripping margins **per line** |
| `trim()` | Removes characters at both ends using the method's historical threshold | Differs from `strip()`'s Unicode white-space criteria; not a general Unicode normalization |
| `replace("\r\n", "\n")` | Converts one line-ending form to another | Does not strip indentation or choose encoding |
| `String.lines()` | Splits into a stream of lines **without line terminators** | When rejoining, delimiter and trailing newline must follow a defined policy |

**Do not overuse `strip()` to "clean" every payload:** in SQL, Markdown, digitally signed JSON, fixed-layout structures, or snapshot tests, leading/trailing white space can be valid data. If you need to keep exactly one trailing LF, handle it with an explicit rule instead of expecting `strip()` to do so.

`stripIndent()` has its own indentation-calculation rules (including the effect of a blank final line), so it does not always match what the compiler produces for a text block with a closing delimiter on its own line. **Verify the actual result** against source data instead of claiming the two mechanisms are always identical for every layout.

## 4. Choosing a Charset: How Is a String Encoded into Bytes?

Java's `String` represents character content; the `Charset` API decides how those characters are represented as bytes when written to a file:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("output.txt");
String content = "Xin chào\n";

Files.writeString(path, content, StandardCharsets.UTF_8);
~~~

The snippet above is an **integration** example, not a complete class. It writes the String as UTF-8. If the file already exists, by default `Files.writeString` creates/truncates and writes (per default open options); keep this in mind when working with real data.

**UTF-8 is the preferred choice in most new systems**, unless the receiving contract requires another encoding. `StandardCharsets.UTF_8` is built into Java and does not depend on extra machine charset installations.

Several other standard charsets:

- `StandardCharsets.UTF_16LE`: UTF-16 little-endian encoding; typically needed when explicitly specified by a format/protocol, not the default for modern text files.
- `StandardCharsets.UTF_16BE`: UTF-16 big-endian.
- `StandardCharsets.UTF_16`: UTF-16 with byte-order mark handling rules; when exact bytes are required without a BOM, choose LE/BE per contract.
- `StandardCharsets.ISO_8859_1`, `US_ASCII`: use only when required by a format; **cannot** represent all Vietnamese characters.

Changing the charset **does not** fix a String containing unwanted LFs, extra indentation, or un-normalized Unicode combining marks. Conversely, normalizing white space **does not** enable a restricted charset to represent characters outside its repertoire.

## 5. Files.writeString Has Defaulted to UTF-8 Since Java 11

The following two statements are equivalent in charset when no special open options are used:

~~~java
Files.writeString(path, content);

Files.writeString(path, content, StandardCharsets.UTF_8);
~~~

`Files.writeString(Path, CharSequence, OpenOption...)` **mandates UTF-8 by default in the API itself** since its introduction in Java 11. This holds even when running on **Java 17** where the operating system's overall default charset may be a different code page.

However, do not infer that **every Java 17 API defaults to UTF-8**.

### Historical distinction to understand accurately

- Before **Java 18**, APIs **relying on the runtime's default charset** could vary by OS, locale, or configuration—for example, certain constructors of `FileWriter`, `InputStreamReader`, or the no-argument `String.getBytes()`.
- Starting in **Java 18**, **JEP 400** specifies UTF-8 as the default charset for Java SE APIs that depend on the default charset, unless the environment configures a documented compatibility mode/exception.
- **`Files.writeString` is an important distinction:** it already used UTF-8 prior to Java 18, independently of JEP 400.

Whether running JDK 17, 21, or newer, write **explicit charsets** for interchange data so readers and test suites clearly see the contract:

~~~java
Files.writeString(path, content, StandardCharsets.UTF_8);
String readBack = Files.readString(path, StandardCharsets.UTF_8);
~~~

**Do not depend on `Charset.defaultCharset()`** for files with fixed requirements, even if the current machine reports UTF-8.

## 6. Complete Java 17+ Program: Same Content, Different Encodings

The example below tests **three independent ideas**:

1. A text block and an external string have equal content after normalization.
2. Writing the same String with UTF-8 and UTF-16LE produces different byte sizes, yet reading with the matching charset restores identical content.
3. Unicode NFC normalization is **yet another character transformation**, which does not happen automatically when writing UTF-8.

Save as **`TextNormalizationVsCharsetDemo.java`**, with UTF-8 source encoding:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;
import java.util.Arrays;

public class TextNormalizationVsCharsetDemo {

    static String normalizeLf(String text) {
        return text.replace("\r\n", "\n")
                   .replace('\r', '\n');
    }

    public static void main(String[] args) throws IOException {
        String fromTextBlock = """
                Alpha
                  Beta
                """;

        // Input data contains CRLF and four spaces of indentation.
        String external = "    Alpha\r\n      Beta";

        // Example's policy:
        // CRLF/CR -> LF; strip common margin; append one trailing LF.
        String normalized = normalizeLf(external)
                .stripIndent() + "\n";

        // String containing an accented letter to illustrate UTF-8 size.
        String payload = normalized + "Caf\u00E9\n";

        System.out.println(
                "same-text=" + fromTextBlock.equals(normalized)
        );
        System.out.println(
                "source-has-cr=" + external.contains("\r")
        );
        System.out.println(
                "normalized-has-cr=" + normalized.contains("\r")
        );
        System.out.println(
                "normalized-final-lf=" + normalized.endsWith("\n")
        );
        System.out.println("payload-chars=" + payload.length());

        Path utf8File = Files.createTempFile("lesson-utf8-", ".txt");
        Path utf16File = Files.createTempFile("lesson-utf16-", ".txt");

        try {
            Files.writeString(
                    utf8File, payload, StandardCharsets.UTF_8
            );
            Files.writeString(
                    utf16File, payload, StandardCharsets.UTF_16LE
            );

            byte[] utf8Bytes = Files.readAllBytes(utf8File);
            byte[] utf16Bytes = Files.readAllBytes(utf16File);

            System.out.println("utf8-bytes=" + utf8Bytes.length);
            System.out.println("utf16le-bytes=" + utf16Bytes.length);
            System.out.println(
                    "same-file-bytes="
                        + Arrays.equals(utf8Bytes, utf16Bytes)
            );
            System.out.println(
                    "utf8-roundtrip="
                        + payload.equals(Files.readString(
                                utf8File, StandardCharsets.UTF_8))
            );
            System.out.println(
                    "utf16le-roundtrip="
                        + payload.equals(Files.readString(
                                utf16File, StandardCharsets.UTF_16LE))
            );
        } finally {
            Files.deleteIfExists(utf8File);
            Files.deleteIfExists(utf16File);
        }

        String composed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println(
                "unicode-raw-equal=" + composed.equals(decomposed)
        );
        System.out.println(
                "unicode-utf8-bytes-equal="
                    + Arrays.equals(
                            composed.getBytes(StandardCharsets.UTF_8),
                            decomposed.getBytes(StandardCharsets.UTF_8))
        );
        System.out.println(
                "unicode-nfc-equal="
                    + composed.equals(Normalizer.normalize(
                            decomposed, Normalizer.Form.NFC))
        );
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 TextNormalizationVsCharsetDemo.java
java TextNormalizationVsCharsetDemo
~~~

**Standard output, independent of temporary paths created by the OS:**

~~~text
same-text=true
source-has-cr=true
normalized-has-cr=false
normalized-final-lf=true
payload-chars=18
utf8-bytes=19
utf16le-bytes=36
same-file-bytes=false
utf8-roundtrip=true
utf16le-roundtrip=true
unicode-raw-equal=false
unicode-utf8-bytes-equal=false
unicode-nfc-equal=true
~~~

**Key explanations:**

- `fromTextBlock` is `"Alpha\n  Beta\n"` after text block indentation processing and keeping the trailing LF. `external` holds `"    Alpha\r\n      Beta"` (with no trailing LF). `normalizeLf`, `stripIndent()`, and appending one trailing LF according to the **example's policy** produce the exact same String as the text block.
- `payload` is `"Alpha\n  Beta\nCafé\n"`. It has **18 UTF-16 code units**: 13 for `"Alpha\n  Beta\n"`, plus 5 for `"Café\n"`. There are no supplementary characters outside the Basic Multilingual Plane in this payload.
- UTF-8 requires **19 bytes**: ASCII characters and LFs take one byte each; `é` (U+00E9) requires two bytes. UTF-16LE requires **36 bytes** for 18 code units, two bytes per code unit. `UTF_16LE` does not automatically prepend a BOM.
- The two files have **different bytes**, yet reading back with the **file's matching charset** returns the same String. This proves the encoder/decoder does not perform white-space normalization.
- `"\u00E9"` and `"e\u0301"` normally display the same `é` glyph yet are two different Unicode character sequences. Writing both in UTF-8 **does not** make them equal. `Normalizer.normalize(..., NFC)` is the explicit Unicode normalization step.
- Both files are created in the temporary directory for demonstration and deleted in `finally`. Do not adapt this example to overwrite user files outside a practice environment.

**Note on `javac -encoding UTF-8`:** this flag only tells the compiler to **read `.java` source files as UTF-8**. It **does not** choose the charset of `.txt` files created by the program; that happens in `Files.writeString(..., Charset)`.

## 7. Three Decisions Not to Mix into One Variable

A clean design separates the steps:

~~~java
String original = loadIncomingText();

String normalized = normalizeLf(original);

Files.writeString(
        targetPath,
        normalized,
        StandardCharsets.UTF_8
);
~~~

This is an **illustrative snippet**, requiring definitions for `loadIncomingText()` and `targetPath` in a real program.

Read the code in order:

1. **Receive data:** the incoming String may contain CRLF, white space, and differently composed Unicode forms.
2. **Apply normalization policy:** in this example, only line endings are unified to LF; any other transformation must have an explicit requirement.
3. **Choose file-writing charset:** pick UTF-8 to encode the **finalized String** into bytes.
4. **Write the file:** choosing create/truncate/append behavior is a separate I/O concern, not String content or charset.

If you need **strict preservation** of input content, do not normalize just "to make it clean." Use the original input String and exact contract charset; if input arrives as **bytes**, you may need to preserve the raw bytes without passing through String to avoid unintended changes.

## 8. Distinguishing File-Writing APIs

| API | Charset / line ending | Best suited for |
| --- | --- | --- |
| `Files.writeString(path, text)` | UTF-8 per API spec; preserves line separators in text, appends nothing | Writing whole short/medium Strings with exact content |
| `Files.writeString(path, text, UTF_8)` | Explicit UTF-8; preserves characters in String | Preferred for clear contracts |
| `Files.writeString(path, text, UTF_16LE)` | UTF-16LE, does not convert CRLF/LF | Receiving system requires UTF-16LE |
| `Files.newBufferedWriter(path, UTF_8)` + `writer.write(text)` | UTF-8, writes exact characters requested | Line/stream writing for larger data |
| `writer.newLine()` | Appends **platform-dependent line separator** | Use only if the contract explicitly requires the host separator |
| `Files.write(path, lines, UTF_8)` | Writes lines and adds line separators per the API's mechanism | Not the first choice when original line terminators must be preserved exactly |
| `Files.write(path, bytes)` | Writes pre-encoded bytes; no charset selection | When already encoded or when raw bytes must remain unchanged |
| `new FileWriter(path)` on JDK 17 | Can use the system default charset | Avoid if contract mandates a fixed charset; use overloads taking `Charset` or NIO APIs |

Note: `Files.writeString` **does not append a trailing newline**. If a trailing LF is wanted, it must be in the String. If a trailing CRLF is wanted, the String must contain `\r\n` or be normalized according to the appropriate rule before writing.

Buffered example with fixed LF:

~~~java
try (var writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("first");
    writer.write("\n");
    writer.write("second");
    writer.write("\n");
}
~~~

This snippet sits inside a method handling or declaring `IOException`; it **does not** depend on `System.lineSeparator()`. Using `writer.newLine()` could cause the line separator to vary by runtime environment.

## 9. UTF-8 Cannot Fix Corrupted Characters Caused by Wrong Decoding

A file containing bytes **encoded as UTF-8** must be read as UTF-8:

~~~java
String text = Files.readString(path, StandardCharsets.UTF_8);
~~~

If another system wrote a file using a different charset and you attempt to read it as UTF-8, decoding errors or garbled characters can occur. Calling `strip()`, `stripIndent()`, or `Normalizer.normalize()` on an **already mis-decoded** string usually cannot recover the original data.

**Encoding bugs must be fixed at the byte → character boundary**, i.e., choosing the right decoder/charset when reading the file. **White-space bugs must be fixed at the character → character boundary**, once you already have a valid String.

Mental model:

~~~text
UTF-8 bytes -> decode with UTF-8 -> valid String -> (optional) normalize -> write UTF-8
UTF-8 bytes -> decode wrongly    -> broken String -> stripIndent() does not fix encoding
~~~

In other words, before "fixing Vietnamese text," check **the source file's charset** and how it is read. Never assume every legacy file is UTF-8, especially when integrating with older software.

### When a charset cannot represent all characters

Some charsets such as US-ASCII cannot represent all of Unicode. Converting from Unicode to an unsupported charset can fail or substitute replacement characters depending on the API and encoder policy. With `Files.writeString(path, text, charset)`, unrepresentable characters can result in an `IOException`. Do not treat "writing succeeded with no exception" across arbitrary APIs as proof that data was preserved; when it matters, **read it back with the exact charset and compare the String**.

If you need explicit control over encoding errors, use `CharsetEncoder` with `CodingErrorAction.REPORT` instead of silently replacing unsupported characters with question marks.

## 10. Unicode Normalization Differs from Both White Space and Charset

There are **three operations** easily lumped together under the word "normalization":

1. **White-space normalization:** converting `\r\n` to `\n`, stripping indentation margins, deciding on the trailing LF.
2. **Unicode normalization:** unifying equivalent Unicode representations such as precomposed characters versus base character + combining mark, typically via NFC or NFD.
3. **Encoding:** turning code points/code units in a String into bytes via UTF-8, UTF-16LE, etc.

Example:

~~~java
import java.text.Normalizer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String precomposed = "\u00E9";       // é, one code point.
String decomposed = "e\u0301";       // e + combining acute.

System.out.println(precomposed.equals(decomposed)); // false

String canonical = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC
);
System.out.println(precomposed.equals(canonical));  // true

System.out.println(
        Arrays.equals(
                precomposed.getBytes(StandardCharsets.UTF_8),
                decomposed.getBytes(StandardCharsets.UTF_8))
); // false
~~~

This is a snippet inside a method body; the complete program in Section 6 implements and prints equivalent results.

**Writing UTF-8 does not automatically apply Unicode NFC normalization.** Both strings are valid UTF-8, yet their bytes differ. If a system requires matching names, normalizing keys, or generating identifiers in a single Unicode form, choose an **explicit policy**, considering security, language rules, and legacy data compatibility.

Specifically for **digital signatures, hashes, or byte-for-byte file comparisons**, define clearly whether Unicode or white-space normalization occurs before signing; every party must apply the exact same policy. Never modify a string after computing a hash and expect the digest to stay unchanged.

## 11. BOM, File Extensions, and Line-Ending Characters

### 11.1. BOM is not white-space normalization

Some UTF-16 layouts use a BOM to indicate byte order, whereas UTF-8 usually does not need a BOM. `StandardCharsets.UTF_8` used with `Files.writeString` does not need a manually added BOM for a valid file. `UTF_16LE` is a charset explicitly specifying little-endian and does not automatically add a BOM; with `UTF_16`, BOM behavior follows that charset's rules.

**Never add or strip a BOM as a "trim white space" step.** A BOM is a byte/encoding format and receiver-compatibility concern, not leading white space.

### 11.2. Filenames do not choose charsets

A file named `report.txt`, `output.csv`, or `config.json` carries no intrinsic guarantee forcing every reader to use UTF-8. Format, protocol, metadata, or inter-system contracts determine that. A file ending in `.txt` may contain UTF-8 or UTF-16LE.

### 11.3. Line breaks remain characters inside the String

`Files.writeString(path, "A\n", UTF_8)` writes byte `41` and byte `0A`. Replacing it with `"A\r\n"` yields UTF-8 bytes `41 0D 0A`. The charset does not turn `0D 0A` into `0A`.

Exporting a file that mandates CRLF should be an **intentional line-ending normalization** step before calling the encoder. For example, if a String is already consistently LF:

~~~java
String withCrLf = normalized.replace("\n", "\r\n");
Files.writeString(path, withCrLf, StandardCharsets.UTF_8);
~~~

This is a snippet; `normalized` must **truly contain only LF** so you do not accidentally generate `\r\r\n` if the input already contained CRLF. Specialized policies may be needed for systems requiring fixed line endings.

## 12. Safe File Writing: Concerns Beyond Charset and White Space

- **Prevent accidental overwrites:** `Files.writeString` without options creates/truncates the file per API rules. When refusing overwrites is needed, pass an option like `StandardOpenOption.CREATE_NEW`. This is an **I/O** decision, not encoding.
- **Do not assume writes are atomic:** when writing critical files, consider writing to a temporary file first and then renaming/moving according to filesystem capabilities and application rules; do not assume `Files.writeString` provides transactional safety.
- **Large data:** for large contents, use `BufferedWriter` or streaming instead of holding the whole file in RAM; the charset must still be specified explicitly.
- **Write then read back:** compare Strings with the right charset (checking **characters**) and/or compare bytes/hashes (checking **bytes**). The two checks serve different purposes.
- **Error reporting:** `IOException` can arise from missing permissions, disk full, invalid paths, or encoding errors; do not label all of them as "Unicode errors."
- **The console is not a file:** `System.out`/terminal encoding has its own policy. If the console renders Vietnamese incorrectly, that does not prove the generated UTF-8 file has wrong bytes; inspect the bytes or read the file back with the right charset.
- **Java source code is not the output file:** `javac -encoding UTF-8` governs how the compiler reads source; it does not replace `StandardCharsets.UTF_8` in file-writing APIs.

## 13. Decision Workflow Before Writing a File

**Step 1 — Define the output contract.** Does the receiver expect UTF-8 or another encoding? LF, CRLF, or preserved verbatim? Is a trailing LF, fixed space count, NFC, or original-byte preservation required?

**Step 2 — Inspect the data source.** If incoming from bytes or another file, **decode with the right source charset** first. If originating from a Java text block, remember the compiler already normalized line terminators and stripped incidental indentation.

**Step 3 — Perform only required character transformations.** For example:
- LF policy: `replace("\r\n","\n").replace('\r','\n')`.
- Indentation policy: `stripIndent()` or a tested domain-specific algorithm.
- NFC policy: `Normalizer.normalize(text, Normalizer.Form.NFC)`.
- Trailing newline policy: check `endsWith("\n")` and apply the exact rule rather than calling `strip()` unconditionally.

**Step 4 — Select the charset via I/O APIs.** Prefer `Files.writeString(path, text, StandardCharsets.UTF_8)` for modern text files; use another encoding only when explicitly required.

**Step 5 — Test at both levels:** does the String have the expected value after normalization? After writing and reading back with the chosen charset, does the String match? If the file must be byte-for-byte compatible, do the bytes match the golden fixture?

## 14. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Writing UTF-8 automatically converts CRLF to LF." | No. That is a separate String content transformation. |
| "Once `stripIndent` is called, the file is definitely UTF-8." | No. `stripIndent` only processes characters; it does not choose a charset. |
| "Text blocks save UTF-8 directly to disk." | No. Text blocks produce a String; I/O APIs perform encoding and writing. |
| "Every API in Java 17 defaults to UTF-8." | No. `Files.writeString` has defaulted to UTF-8 since Java 11; APIs relying on the system charset in Java 17 can differ. |
| "Since Java 18, all encoding issues are gone." | No. External data can use other charsets; the default charset has configurable exceptions, and protocols still require explicit contracts. |
| "You can use `strip` to remove white space without losing data." | `strip` can delete valid leading/trailing newlines. |
| "Simply using `FileWriter(path)` is always portable." | On JDK 17 it can depend on the default charset; use overloads declaring `Charset` or NIO APIs. |
| "Identical-looking glyphs are always the same String." | Unicode can have multiple equivalent code point sequences; to compare by NFC, normalize explicitly. |
| "`.txt` or `.csv` filenames determine the encoding." | No. Contracts/metadata and matching charsets are required. |
| "Garbled characters only need a different encoding when writing." | If decoded wrongly on read, the String data may already be corrupted; fix it at the byte-reading boundary. |
| "`Files.writeString` automatically appends a trailing newline." | The API writes the exact characters supplied, without adding a newline. |
| "A BOM is leading file white space and should be trimmed." | A BOM is an encoding/byte-order convention; do not handle it with arbitrary `strip` calls. |
| "Looking right in the console means the file bytes are right." | Console and files can use different charset rules; inspect the file itself. |

## 15. Checklist When Reviewing Java Text-Processing Code

1. Does the `String` have the right **content**, including spaces, tabs, blank lines, CR/LF, and trailing newline?
2. If using text blocks, do you account for the three steps **normalize line terminators → strip indentation → translate escapes**?
3. Are you calling `strip()` or `stripIndent()` on data where white space carries meaning?
4. If data enters from bytes, does the read step declare the right source charset?
5. When writing, did you select `StandardCharsets.UTF_8` or the exact charset the receiver requires?
6. Are you confusing `Files.writeString` (UTF-8 by default since Java 11) with pre-Java-18 default-charset APIs?
7. Do `LF/CRLF`, `BOM`, and Unicode NFC normalization need separate handling?
8. Could the file be truncated or overwritten accidentally? Is `CREATE_NEW` or a safe write strategy needed?
9. Do tests distinguish **character equality** from **byte equality**?
10. When Vietnamese text is involved, do tests actually include accented characters and verify readback using the right charset?

## 16. Practice Exercises

**Exercise 1 — Change content, keep charset.** Given `String text = "A\r\nB\r\n";`, normalize it to `"A\nB\n"`, then write both the original and normalized versions with UTF-8. Prediction: the two files have **different bytes** despite sharing the same charset. The byte count of `"A\r\nB\r\n"` is **6**, and `"A\nB\n"` is **4**.

**Exercise 2 — Change charset, keep String.** Write `"A\n"` to two files using `UTF_8` and `UTF_16LE`. Answer: UTF-8 has **2 bytes** (`41 0A`), UTF-16LE has **4 bytes** (`41 00 0A 00`). Reading back with the respective charset yields `"A\n"` in both cases.

**Exercise 3 — Text blocks and closing delimiters.** Write two text blocks with the same `"one"` content: one with the closing delimiter on its own line and one with the delimiter right after `one`. Use `endsWith("\n")` to verify. Expected: the own-line version usually has a trailing LF; the inline version has no trailing LF unless another escape is used.

**Exercise 4 — Unicode normalization.** Compare `"\u00E9"` against `"e\u0301"` with `equals` and UTF-8 bytes. Then convert both to NFC with `Normalizer` and check again. Explain why **merely choosing UTF-8** does not make the Strings equal.

**Exercise 5 — Pinpoint the source of the bug.** A Vietnamese file is written with `Files.writeString(path, text, UTF_8)` while the receiving application reads it using a legacy charset. Users see garbled characters. Fix the **decoder on the reading side** or align the charset contract between both systems, rather than calling `stripIndent` arbitrarily.

**Exercise 6 — Write a file without a trailing LF.** Given `String s = "A\nB\n";` and a contract requiring exact `"A\nB"`, remove **only one trailing LF** if present, instead of calling `strip()` (which could remove other valid white space). Example:

~~~java
String result = s.endsWith("\n")
        ? s.substring(0, s.length() - 1)
        : s;
~~~

Answer: `"A\nB"`. If the data ends with CRLF or multiple LFs, clarify the policy before implementing.

## 17. Official Documentation

- [Oracle — Programmer's Guide to Text Blocks (Java 17)](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): order of normalizing line terminators, stripping incidental white space, escapes, and final newlines.
- [Oracle — String API (Java 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): `stripIndent()`, `strip()`, `indent()`, `lines()`.
- [Oracle — Files API (Java 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `writeString/readString`, the API's default UTF-8 charset, and preserving line separators in Strings.
- [Oracle — StandardCharsets (Java 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets, especially UTF-8 and UTF-16LE.
- [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): text blocks as a standard feature since Java 15.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change for default-dependent Java SE APIs since Java 18, distinct from `Files.writeString`.
- [Oracle — Normalizer API (Java 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): Unicode NFC/NFD normalization.