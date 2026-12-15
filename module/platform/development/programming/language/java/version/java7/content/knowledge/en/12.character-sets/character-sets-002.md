# Choosing UTF-8 or an Explicit Character Set by Data Format in Java

**Topic:** Java 7 — Character Sets  
**Lesson:** Choosing UTF-8 or an explicit character set by data format  
**Practice Environment:** Java 17+; presents APIs still used in modern JDKs, where `StandardCharsets` has existed since Java 7, `Files.readString/writeString` since Java 11, and `HexFormat` since Java 17.

A Java `String` represents Unicode text, whereas files, network packets, message queues, and many I/O APIs exchange **bytes**. Converting back and forth requires a **character encoding (charset)**. If the two sides do not agree on the character set, the program may still read the full number of bytes, yet the text becomes garbled — a phenomenon called *mojibake* — or loses characters due to replacement rules.

**General rule:**

> For new text formats under your control, **prefer UTF-8 and declare it explicitly**. For formats, protocols, or legacy data that already have a specified character set, **follow that exact character set**, rather than forcing UTF-8 by renaming or guessing by intuition.

This lesson explains why these two choices do not contradict each other, how to apply Java APIs accurately, and how to test Vietnamese text, non-BMP Unicode characters, files with other encodings, and decoding error scenarios.

## 1. Character, Code Point, String, and Byte Are Not the Same

An example:

```text
Logical text        "A€🌿"
       |
       | encode with UTF-8
       v
Byte sequence       41 E2 82 AC F0 9F 8C BF
       |
       | decode with UTF-8
       v
Logical text        "A€🌿"
```

- **Unicode code point:** a Unicode character identifier value, for example `U+0041` (A), `U+20AC` (€), `U+1F33F` (🌿).
- **Java String:** represents Unicode as **UTF-16 units**. A code point outside the Basic Multilingual Plane usually takes **two `char`s** (a surrogate pair).
- **Charset:** the rules for **encoding** text into bytes and **decoding** bytes into text, such as UTF-8, UTF-16LE, or ISO-8859-1.
- **Byte:** the unit of files/network data. A byte does not label itself as “I am UTF-8” or “I am Windows-1252”.
- **Grapheme cluster:** a user-perceived character may consist of multiple code points (such as a base letter and combining diacritics). The number of visible characters does not necessarily equal the number of code points either.

Key point to remember: `String.length()` counts **UTF-16 units**, not the number of UTF-8 bytes or code points. When enforcing a protocol length limit (in bytes), you must **encode using the specific charset and then count bytes**, rather than substituting `String.length()`.

### 1.1. Runnable Example: UTF-8 Byte Count Differs from Char Count

Create the file `Utf8ContractDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public class Utf8ContractDemo {
    public static void main(String[] args) {
        String text = "A€🌿";
        byte[] encoded = text.getBytes(StandardCharsets.UTF_8);
        String decoded =
                new String(encoded, StandardCharsets.UTF_8);

        System.out.println(
                "utf8-hex="
                + HexFormat.of().withUpperCase()
                            .formatHex(encoded));
        System.out.println(
                "utf16-units=" + text.length());
        System.out.println(
                "code-points="
                + text.codePointCount(0, text.length()));
        System.out.println(
                "utf8-bytes=" + encoded.length);
        System.out.println(
                "roundtrip=" + text.equals(decoded));

        String vietnamese = "Tiếng Việt";
        byte[] vietnameseBytes =
                vietnamese.getBytes(StandardCharsets.UTF_8);
        System.out.println(
                "vietnamese-roundtrip="
                + vietnamese.equals(
                    new String(vietnameseBytes,
                               StandardCharsets.UTF_8)));
    }
}
```

Compile and run with Java 17+:

```bash
javac -encoding UTF-8 -Xlint:all Utf8ContractDemo.java
java Utf8ContractDemo
```

**Exact stdout:**

```text
utf8-hex=41E282ACF09F8CBF
utf16-units=4
code-points=3
utf8-bytes=8
roundtrip=true
vietnamese-roundtrip=true
```

In `"A€🌿"`, there are **3 code points**, **4 UTF-16 units** (the emoji uses a surrogate pair), and **8 UTF-8 bytes**. Encoding/decoding with the **same** `StandardCharsets.UTF_8` preserves the string. The example uses `HexFormat` to print bytes in ASCII so stdout does not depend on the terminal's Unicode rendering capabilities.

**However:** a successful round-trip on a test string **does not prove** that an external file is also UTF-8. The charset of incoming data must be determined from the source contract, BOM/format rules, or reliable metadata, not inferred solely because a local test succeeds.

## 2. UTF-8 Is a Good Default Choice for New Data

UTF-8 is a variable-length Unicode encoding: a code point can require from 1 to 4 bytes. ASCII characters are represented by a single ASCII-compatible byte; accented Vietnamese letters and many other characters require more bytes.

**Choose UTF-8 when:**

- Defining new text files, interchange formats, or APIs where you control both sides.
- Reading/writing logs, configurations, documents, or new CSVs explicitly specified by the system as UTF-8.
- Building most modern integrations using JSON according to the format's rules.
- Transmitting internationalized content (Vietnamese, Japanese, emoji) without wanting to be restricted to a single-byte character set.
- Needing a consistent policy across local, CI, containers, and servers.

**The contract must cover both sides:** “writing UTF-8” solves only half the problem if the receiver guesses another character set. Explicitly state the encoding in the format/schema, API documentation, metadata fields, or protocol rules. Verify with tests containing **non-ASCII** characters; a test using only `"hello"` can pass even when the two sides use different character sets, hiding bugs.

### 2.1. UTF-8 Is Not a Fix for Data Already Read Wrongly

If the actual bytes are ISO-8859-1 but you call `new String(bytes, UTF_8)`, decoding has already misinterpreted them. **Re-writing that wrong string in UTF-8 does not automatically recover the original source bytes.**

The right conversion path:

```text
Source bytes --decode with source charset--> Unicode String
Unicode String --encode with UTF-8--> Target bytes
```

Do not do the following:

```java
// Semantically wrong if sourceBytes are actually ISO-8859-1:
// String text = new String(sourceBytes, StandardCharsets.UTF_8);
// byte[] output = text.getBytes(StandardCharsets.UTF_8);
```

The snippet above is **illustrative logic-bug code**, not a standalone program. It is only syntactically consistent, while the input decoding already used the wrong charset.

## 3. Use StandardCharsets Instead of Scattered Charset Names

Java 7 provides `java.nio.charset.StandardCharsets` with standard charset constants:

| Constant | Meaning | When to use |
| --- | --- | --- |
| `StandardCharsets.UTF_8` | UTF-8 | Preferred choice for new text formats |
| `StandardCharsets.US_ASCII` | 7-bit ASCII | Legacy protocols requiring strict ASCII |
| `StandardCharsets.ISO_8859_1` | Latin-1 | Only when the source/target format declares ISO-8859-1 |
| `StandardCharsets.UTF_16` | UTF-16 with byte-order mark handling per charset rules | When the contract requires UTF-16 |
| `StandardCharsets.UTF_16LE` | Little-endian UTF-16 | When the format requires specific LE byte order |
| `StandardCharsets.UTF_16BE` | Big-endian UTF-16 | When the format requires specific BE byte order |

Java SE requires support for the charsets above. Do not turn this list into a suggestion to “use Latin-1/UTF-16 instead of UTF-8 for all files”; **the format contract decides**.

Preferred style:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String result = new String(bytes, StandardCharsets.UTF_8);
```

This is a **snippet inside a method** with `import java.nio.charset.StandardCharsets`, and suitable `text` and `bytes`. Using constants prevents typos, clarifies intent for reviewers, and avoids handling unrecognized charset names.

### 3.1. When a Format Requires a Charset Not in StandardCharsets

Some legacy systems specify `windows-1252`, `Shift_JIS`, `GB18030`, or another character set. In such cases, **do not** switch to `ISO_8859_1` just because it is “similar”. For example, Windows-1252 and ISO-8859-1 differ in certain byte ranges; choosing the wrong one corrupts characters or control meanings.

```java
import java.nio.charset.Charset;

// Illustrative code at charset configuration site:
Charset legacy = Charset.forName("windows-1252");
```

If the requested charset is not supported by the runtime, `Charset.forName` can throw a runtime exception. An application accepting charset names from configuration should **validate against an allowlist** of charsets that truly belong to the integration contract and handle misconfiguration explicitly. Do not allow clients to arbitrarily control the charset of every parser without bounds, as that can cause data corruption or unexpected compatibility issues.

**Do not use display names like “ANSI”** as a charset contract. “ANSI” in some software refers to a local code page that varies by machine. Specify an exact, documented charset name such as `windows-1252` or `ISO-8859-1`, matching the source system.

## 4. Why Should You Not Rely on the Default Charset?

Some Java APIs have overloads that **do not accept a charset**:

```java
byte[] encoded = text.getBytes();
String decoded = new String(bytes);
```

This is an illustrative snippet; those overloads use the **default charset of the Java environment**, not a value declared by the data format.

Historically:

- **Before JDK 18**, the default charset often depended on the operating system, locale, and runtime configuration. The same bytes/file could produce different results when moved to another machine.
- **Since JDK 18**, JEP 400 makes UTF-8 the default charset for covered Java SE APIs, with compatibility/configuration mechanisms for certain environments. **Do not use that change as a reason to omit explicit charsets at data boundaries.**
- `Charset.defaultCharset()` reports the default charset **of the current runtime**; it does not prove the true charset of a legacy file or a packet sent by a partner.
- Using the default charset to decode **external data** can still be wrong even if it is UTF-8, because the source might be ISO-8859-1 or Windows-1252.
- The encoding of **Java source files** and the encoding of **program data** are two different contracts. Using `javac -encoding UTF-8` when building UTF-8 source avoids relying on default compiler/configuration settings.

**Recommendation:** declare `StandardCharsets.UTF_8` or the protocol-required charset at every critical I/O boundary. You may leave defaults in operations strictly serving local interactive user interaction per the API, but do not rely on defaults to define durable storage formats.

### 4.1. Do Not Rely on the Default to Detect Source Charset

Logging `Charset.defaultCharset()` only helps investigate the environment; it is not a tool for **auto-detecting the encoding of `byte[]`**. One file may contain pure ASCII and be valid under many charsets; another file may contain invalid UTF-8 bytes. Automatic guessing can often be wrong, especially on short files.

If the format has a charset field or a valid HTTP `Content-Type`, read **reliable metadata according to protocol rules**. If the format does not specify it, ask the source to provide the information or clarify the import policy; do not try to recover using a heuristic like “if decoding throws no error, it must be right”.

## 5. When Forced to Read Latin-1 Data: Decode Properly Before Converting to UTF-8

Suppose a file contains the bytes:

```text
43 61 66 E9
```

In ISO-8859-1, these bytes correspond to `"Café"`. The byte `E9` on its own is **not** a valid UTF-8 sequence; the letter `é` in UTF-8 consists of two bytes `C3 A9`.

Create `LegacyDecodeDemo.java`:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.StandardCharsets;

public class LegacyDecodeDemo {
    public static void main(String[] args) {
        byte[] legacy = {
            0x43, 0x61, 0x66, (byte) 0xE9
        };

        String correct = new String(
                legacy, StandardCharsets.ISO_8859_1);
        String wrong = new String(
                legacy, StandardCharsets.UTF_8);

        System.out.println(
                "correct-final-codepoint="
                + correct.codePointAt(3));
        System.out.println(
                "wrong-has-replacement="
                + wrong.contains("\uFFFD"));
        System.out.println(
                "utf8-byte-length="
                + correct.getBytes(
                    StandardCharsets.UTF_8).length);
        System.out.println(
                "latin1-byte-length=" + legacy.length);

        CharsetDecoder strict =
                StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        try {
            strict.decode(ByteBuffer.wrap(legacy));
            System.out.println("unexpected-valid-utf8");
        } catch (CharacterCodingException ex) {
            System.out.println(
                "strict-error="
                + ex.getClass().getSimpleName());
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LegacyDecodeDemo.java
java LegacyDecodeDemo
```

**Exact stdout:**

```text
correct-final-codepoint=233
wrong-has-replacement=true
utf8-byte-length=5
latin1-byte-length=4
strict-error=MalformedInputException
```

Explanation:

1. Byte `E9` in ISO-8859-1 decodes to code point **U+00E9 = 233**.
2. `new String(legacy, UTF_8)` has a policy of **replacing invalid byte sequences** with the Unicode replacement character `U+FFFD`; the program may continue running, but the text is already corrupted.
3. Re-encoding `"Café"` in UTF-8 yields **5 bytes** instead of 4 Latin-1 bytes. This is proper transcoding, not arbitrary growth/shrinkage of String length.
4. `CharsetDecoder` configured with `CodingErrorAction.REPORT` rejects invalid UTF-8 data with `MalformedInputException`. This is suitable when you want to **detect bad data** rather than automatically replacing characters.
5. `new String(byte[], Charset)` is a convenience API, **not a strict parser** for all data; you should intentionally choose a decoding error policy when data must be strictly accurate.

**For legacy data:** you must know the true character set. Many Vietnamese text characters cannot be represented in ISO-8859-1, so the `é` example only illustrates a valid Latin-1 byte, **not a recommendation to use ISO-8859-1 for Vietnamese**.

## 6. Reading and Writing Text Files with a Specific Charset

Since Java 11, `Files.readString`/`Files.writeString` support an explicit charset, convenient for small/medium files when you want to read/write the entire text:

```java
Path path = Path.of("message.txt");

Files.writeString(path, "Xin chào",
                  StandardCharsets.UTF_8);
String text = Files.readString(path,
                               StandardCharsets.UTF_8);
```

This is a **snippet inside a method**, requiring imports for `Path`, `Files`, `StandardCharsets`, and handling `IOException`. If the file is large, do not automatically load it all into a single `String`; use a reader/stream to process incrementally.

### 6.1. Runnable Example: UTF-8 and Legacy Files

Create `FileCharsetDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileCharsetDemo {
    public static void main(String[] args)
            throws IOException {
        Path temp = Files.createTempFile(
                "charset-demo-", ".txt");

        try {
            String source = "Tiếng Việt 🌿";
            Files.writeString(
                    temp, source, StandardCharsets.UTF_8);

            String restored = Files.readString(
                    temp, StandardCharsets.UTF_8);
            System.out.println(
                    "utf8-file-equal="
                    + source.equals(restored));

            byte[] legacy = {
                0x43, 0x61, 0x66, (byte) 0xE9
            };
            Files.write(temp, legacy);

            String latin1 = Files.readString(
                    temp, StandardCharsets.ISO_8859_1);
            System.out.println(
                    "latin1-final-codepoint="
                    + latin1.codePointAt(3));

            try {
                Files.readString(
                        temp, StandardCharsets.UTF_8);
                System.out.println("unexpected-valid-file");
            } catch (MalformedInputException ex) {
                System.out.println(
                    "utf8-file-error="
                    + ex.getClass().getSimpleName());
            }
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FileCharsetDemo.java
java FileCharsetDemo
```

```text
utf8-file-equal=true
latin1-final-codepoint=233
utf8-file-error=MalformedInputException
```

The example creates a temporary file with `Files.createTempFile`, writes/reads UTF-8, and then **replaces its content** with 4 Latin-1 bytes to test decoding failure. The file is deleted using `Files.deleteIfExists` in `finally`. `Files.readString` with a charset can **throw `MalformedInputException`** on invalid byte sequences — unlike the convenience `new String(bytes, Charset)` constructor that replaced invalid data in the previous example.

**Key learning point:** Choosing the right charset is part of the data contract, and **the policy when data has the wrong encoding** must also be defined. For external files, a strict program can reject explicitly, helping catch input errors early rather than storing wrong strings that cause corruption in later steps.

### 6.2. BufferedReader / BufferedWriter on Java 17+

For large files or line-by-line reading, use NIO with a specific charset:

```java
try (BufferedReader reader =
         Files.newBufferedReader(path,
                                 StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

This is **illustrative code**, assuming imports and `process`. For line-by-line writing:

```java
try (BufferedWriter writer =
         Files.newBufferedWriter(path,
                                 StandardCharsets.UTF_8)) {
    writer.write("Dữ liệu");
    writer.newLine();
}
```

`Files.newBufferedReader`/`newBufferedWriter` have existed since Java 7. Use `try-with-resources` to close the reader/writer immediately when done; do not wait for the garbage collector. `newLine()` uses the platform line terminator and is **not** the charset's responsibility: if a protocol requires exact LF `\n`, write the character `'\n'` explicitly.

**Separate two kinds of normalization:** Charset selects the byte encoding, while **line endings (LF/CRLF)**, BOM, CSV delimiters, escaping, and Unicode normalization are separate format properties. “UTF-8” by itself **does not** guarantee those properties.

## 7. Stream I/O: Specify the Charset at the Byte ↔ Character Conversion Layer

For APIs using `InputStream`/`OutputStream`, place the codec at the corresponding boundary:

- `InputStream` reads bytes; `InputStreamReader(stream, charset)` **decodes** them into characters.
- `OutputStream` writes bytes; `OutputStreamWriter(stream, charset)` **encodes** characters.
- `BufferedReader`/`BufferedWriter` add buffering/line reading; they **do not** decide the charset if the underlying object is already a `Reader`/`Writer`.
- Closing a writer in TWR finishes flushing buffered data per the contract. However, close/flush **is not equivalent** to guaranteeing fsync, transaction commit, or peer receipt.

### 7.1. Runnable Example: Same Charset on Both Sides

Create `StreamCharsetDemo.java`:

```java
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;

public class StreamCharsetDemo {
    public static void main(String[] args)
            throws IOException {
        String source = "Xin chào 🌿";
        ByteArrayOutputStream sink =
                new ByteArrayOutputStream();

        try (Writer writer = new OutputStreamWriter(
                sink, StandardCharsets.UTF_8)) {
            writer.write(source);
        }

        byte[] payload = sink.toByteArray();
        String restored;

        try (BufferedReader reader =
                new BufferedReader(
                    new InputStreamReader(
                        new ByteArrayInputStream(payload),
                        StandardCharsets.UTF_8))) {
            restored = reader.readLine();
        }

        System.out.println(
                "stream-roundtrip="
                + source.equals(restored));
        System.out.println(
                "utf8-payload-not-empty="
                + (payload.length > 0));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all StreamCharsetDemo.java
java StreamCharsetDemo
```

```text
stream-roundtrip=true
utf8-payload-not-empty=true
```

**Analysis:**

1. `OutputStreamWriter` selects UTF-8 **when encoding** the String into bytes.
2. When TWR closes the writer, data has been written to `ByteArrayOutputStream`; this is an **in-memory** stream, not a demonstration of fsync/network acknowledgement.
3. `InputStreamReader` selects the **same UTF-8** to decode the payload; the result matches the original.
4. If the source contains multiple lines, use a `readLine()` loop. However, `readLine()` strips line terminators; if you need to preserve the original file byte-for-byte, do not round-trip via line reading without defining newline rules.
5. For payloads from external systems, determine the charset from metadata/protocol rather than blindly copying `UTF_8` from an example.

### 7.2. Choose REPORT Instead of REPLACE When Error Detection Is Required

Convenience overloads taking a `Charset` may replace invalid bytes with a replacement character. If invalid data must be rejected, you can configure a dedicated `CharsetDecoder`:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Reader reader = new InputStreamReader(stream, decoder)) {
    // Reading will report an error when encountering invalid bytes.
}
```

This is **illustrative code** with imports for `CharsetDecoder`, `CodingErrorAction`, `Reader`, `InputStreamReader`, and a `stream` variable. Do not assume every method returning a String has the same default error policy; check the Javadoc of the **actual API being used**.

**Malformed input** is a sequence of bytes/code units that is invalid under the encoding. **Unmappable character** is a valid character that **cannot be represented** in the target charset. These are two distinct error types and may require separate policies.

## 8. Choose a Strict Encoder to Prevent Character Loss

An easily overlooked bug: exporting Japanese/Vietnamese data to a character set that cannot hold those characters. Some convenience overloads **replace unmappable characters**, allowing the program to keep running while data becomes question marks or other replacement characters.

If the data serves as an identifier, contract number, critical message, or an export requiring absolute preservation, **do not silently replace content**. You can use a `CharsetEncoder` with `CodingErrorAction.REPORT`.

### 8.1. Runnable Example: Rejecting Unrepresentable Characters

Create `StrictEncoderDemo.java`:

```java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.StandardCharsets;

public class StrictEncoderDemo {
    public static void main(String[] args) {
        String source = "東京";

        byte[] lossy = source.getBytes(
                StandardCharsets.ISO_8859_1);
        String restored = new String(
                lossy, StandardCharsets.ISO_8859_1);

        System.out.println(
                "lossless=" + source.equals(restored));
        System.out.println(
                "lossy-byte-count=" + lossy.length);

        CharsetEncoder strict =
                StandardCharsets.ISO_8859_1
                .newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        try {
            strict.encode(CharBuffer.wrap(source));
            System.out.println("unexpected-encodable");
        } catch (CharacterCodingException ex) {
            System.out.println(
                "strict-error="
                + ex.getClass().getSimpleName());
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all StrictEncoderDemo.java
java StrictEncoderDemo
```

```text
lossless=false
lossy-byte-count=2
strict-error=UnmappableCharacterException
```

`String.getBytes(ISO_8859_1)` returns a **lossy** representation for the two Kanji characters not present in Latin-1. When converted back, the string does not equal the original. The strict `CharsetEncoder` reports `UnmappableCharacterException`, matching the requirement “cannot export if characters exceed the character set”.

**Distinguishing the two policies:**

- **REPORT:** preferred for critical data, strict schemas, and integrations needing encoding verification; surfaces clear errors to callers or error-handling workflows.
- **REPLACE:** only when the format/task accepts partial data loss and the replacement behavior is documented. Do not use it as a mindless default for imports/exports requiring accuracy.

Not every lost character is replaced with the same character across all charsets/APIs; therefore, test **content preservation**, rather than hardcoding an assumption about a particular replacement character.

## 9. Byte Order Mark (BOM): Charset Is Not the Entire Format

**BOM (byte order mark)** is a byte marker that can appear at the start of some files. For UTF-8, the familiar BOM byte sequence is:

```text
EF BB BF
```

UTF-8 does not need a BOM to determine byte order; a BOM may be used by some applications as a signature. Another system may treat it as the character `U+FEFF` inside the content or reject the BOM according to format rules.

- **UTF-8:** prefer not adding a BOM when creating new formats unless specifically required; follow the format/consumer. For instance, JSON exchanged under RFC 8259 **must not add a BOM when sending**.
- **UTF-16:** byte order may involve a BOM or be specified by a concrete charset `UTF_16LE`/`UTF_16BE` and format rules.
- **UTF-8 readers in Java:** do not assume by default that every decoder/reader **automatically strips the UTF-8 BOM**. If a protocol allows a BOM and requires stripping this marker, handle it properly at the **start of the file** according to the spec.
- **CSV:** there is no single uniform charset/BOM contract across all systems; when integrating with spreadsheet software, explicitly agree on encoding, BOM (if needed), delimiter, quoting, and newline in the exchange contract.

### 9.1. Runnable Example: BOM Is Still Read as U+FEFF

Create `Utf8BomDemo.java`:

```java
import java.nio.charset.StandardCharsets;

public class Utf8BomDemo {
    public static void main(String[] args) {
        byte[] payload = {
            (byte) 0xEF, (byte) 0xBB, (byte) 0xBF,
            0x41, 0x42
        };

        String decoded = new String(
                payload, StandardCharsets.UTF_8);

        System.out.println(
                "starts-with-bom="
                + decoded.startsWith("\uFEFF"));
        System.out.println(
                "first-codepoint="
                + decoded.codePointAt(0));
        System.out.println(
                "decoded-length=" + decoded.length());

        String withoutLeadingBom =
                decoded.startsWith("\uFEFF")
                ? decoded.substring(1) : decoded;
        System.out.println(
                "clean-content=" + withoutLeadingBom);
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all Utf8BomDemo.java
java Utf8BomDemo
```

```text
starts-with-bom=true
first-codepoint=65279
decoded-length=3
clean-content=AB
```

`U+FEFF` has decimal value `65279`. The example strips only **a single leading BOM**, without removing every `U+FEFF` character anywhere in the data. If the format forbids a BOM, the application can choose to **report an error** instead of automatically stripping it.

**Do not confuse a BOM with a charset error:** a valid UTF-8 file with a BOM still decodes to Unicode, but the consumer must define whether to keep or remove that leading code point. This issue is separate from misdecoding ISO-8859-1 bytes as UTF-8.

## 10. Charset Is Part of the Communication Contract

Choose the encoding based on the **format and receiver**, not just the Java library.

| Data/Format | How to choose charset |
| --- | --- |
| New text files designed by your own team | Specify UTF-8 in the spec, read/write explicitly |
| JSON exchanged between systems per RFC 8259 | **UTF-8** for exchange outside closed ecosystems, without emitting a leading BOM |
| CSV files imported from a partner system | Obtain from the partner's contract: may be UTF-8 or a legacy charset; agree separately on delimiter, quote, newline, and BOM |
| Files accurately labeled ISO-8859-1 | Decode as `ISO_8859_1`, then convert to UTF-8 if storing in a new format |
| Files specifying `windows-1252` | Use `Charset.forName("windows-1252")` when supported by runtime; do not assume it equals `ISO_8859_1` |
| XML / HTML | Follow the encoding determination rules of **the format itself** and transport metadata, rather than choosing arbitrarily in a way that may conflict |
| Raw byte protocols | Do not turn every payload into a String; only decode fields **defined as text** |
| Content received over HTTP | Inspect media type, `charset` parameter when meaningful, and standard rules of the media type; do not infer from terminal encoding |
| Database/text columns | Check driver API, connection/database encoding, and collation; **collation is not synonymous with charset** |
| Java source files | Standardize on UTF-8 source encoding and pass `javac -encoding UTF-8` in the build for consistency |

**Do not guess encoding solely from file extensions** `.txt`/`.csv`/`.json` in all cases. One format may dictate a charset (such as standard interchange JSON), while another leaves the answer up to the vendor's contract.

### 10.1. JSON and CSV Do Not Follow the Same Rules

JSON exchanged outside closed ecosystems per RFC 8259 must be UTF-8 encoded. A JSON parser may handle a BOM in a standard-compliant manner, but **generators should not add a BOM**. JSON essentially has its own escaping, syntax, and Unicode rules; merely using UTF-8 does not make a text file valid JSON.

CSV has no single character set across all variants and consumers. For CSV, you must specify:

- Charset (for example UTF-8 or the exact legacy character set).
- Whether a BOM is present.
- Column delimiter (comma, semicolon, tab ...).
- Escaping rules for quotes/delimiters and newlines.
- Header, line ending encoding, and data schema.

These details are **independent** of the `StandardCharsets.UTF_8` choice in Java, yet all must be agreed upon for data interoperability.

### 10.2. Do Not Use Charset as a Text Normalization Tool

Two Unicode strings that look identical can use different code point sequences, such as precomposed characters versus combining marks. **Encoding both in UTF-8** does not normalize two strings into the same form. If business logic needs consistent equality/search, consider `java.text.Normalizer` (such as NFC) with a clear policy before storing/comparing.

Similarly, **case folding**, locale, collation, grapheme clustering, and slicing strings by user-perceived characters are separate problems. UTF-8 only defines how Unicode strings are turned into bytes.

## 11. Practical Example: Charset Policy Selected from Schema

An application may export two formats: a modern UTF-8 format and a legacy Latin-1 format. Instead of relying on a machine-dependent default charset, define the mapping with an enum/format contract.

Create `FormatPolicyDemo.java`:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public class FormatPolicyDemo {
    enum Format {
        MODERN_UTF8,
        LEGACY_LATIN1
    }

    static Charset charsetFor(Format format) {
        return switch (format) {
            case MODERN_UTF8 ->
                    StandardCharsets.UTF_8;
            case LEGACY_LATIN1 ->
                    StandardCharsets.ISO_8859_1;
        };
    }

    static byte[] encode(String value, Format format) {
        return value.getBytes(charsetFor(format));
    }

    static String decode(byte[] bytes, Format format) {
        return new String(bytes, charsetFor(format));
    }

    public static void main(String[] args) {
        String source = "Café";

        byte[] modern =
                encode(source, Format.MODERN_UTF8);
        byte[] legacy =
                encode(source, Format.LEGACY_LATIN1);

        System.out.println(
                "modern-bytes=" + modern.length);
        System.out.println(
                "legacy-bytes=" + legacy.length);
        System.out.println(
                "modern-roundtrip="
                + source.equals(
                    decode(modern, Format.MODERN_UTF8)));
        System.out.println(
                "legacy-roundtrip="
                + source.equals(
                    decode(legacy, Format.LEGACY_LATIN1)));
        System.out.println(
                "wrong-format-equal="
                + source.equals(
                    decode(modern, Format.LEGACY_LATIN1)));
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:all FormatPolicyDemo.java
java FormatPolicyDemo
```

```text
modern-bytes=5
legacy-bytes=4
modern-roundtrip=true
legacy-roundtrip=true
wrong-format-equal=false
```

`switch` expressions are stable modern syntax on Java 17. Mapping with an enum **does not** mean letting every customer pick whatever character set they like: it makes **the contract explicit and testable**. Unicode data outside Latin-1 still requires a strict encoder when zero character loss must be guaranteed; the `encode` method above uses the convenience API to illustrate the mapping, **not as a strict export gate**.

**Better design for multi-format applications:** validate the format at the boundary, permit only supported values, encapsulate `Charset` alongside the format handler, and test with real byte fixtures instead of only round-tripping self-generated data. Do not use a free-form charset label from the user to “guess” every file.

## 12. Security and Data Integrity Warnings

Choosing the wrong charset does not just cause garbled text display. It can impact:

- **User identifiers/business keys:** replaced characters cause distinct identifiers to collide or fail lookups.
- **Digital signatures, MACs, hashes:** algorithms operate on **exact bytes**; encoding with different charsets yields different bytes and different hashes/signatures. Both sides must agree on the charset and normalization if the protocol requires it.
- **Log analysis and auditing:** if invalid bytes are decoded into replacement characters and saved, it becomes very difficult to recover original evidence.
- **Line splitting/delimiter parsing:** a misinterpreted byte stream can cause parsers to misread structure, especially with multi-byte encodings or special formats.
- **CSV/API integrations:** corrupted characters in names, addresses, or products can cause downstream system failures even when the initial request raises no exception.

**How to prevent this:** when receiving external data, validate the charset against the spec, use a decoder with `REPORT` at strict boundaries, bound payload sizes, log errors with appropriate source/offset info, and avoid writing raw sensitive data to logs. You may retain source bytes under security/retention policies if needed for investigation and permitted.

Successfully creating a Unicode string **does not mean** the input bytes were valid under the expected charset. The `new String(bytes,Charset)` constructor can replace invalid bytes; use the right strict API when integrity is required.

## 13. Code Review Checklist

When reviewing a PR that manipulates Strings/bytes/files:

1. **Where is the boundary?** Are bytes read from a file, HTTP, socket, DB, message queue, or from an API already returning String?
2. **Where is the charset defined?** In an RFC/protocol, schema, content-type, file metadata, or partner agreement?
3. **Is this a new or legacy format?** New formats should generally choose UTF-8; legacy formats must follow the exact source character set.
4. **Are any APIs implicitly using the default charset?** Look for `getBytes()`, `new String(byte[])`, `FileReader`/`FileWriter` without a charset, or Reader/Writer constructors missing a charset.
5. **Are encode/decode symmetric per the format?** Test with byte fixtures and non-ASCII text.
6. **When input bytes are invalid, what is the behavior?** Reject with `REPORT` or intentionally use `REPLACE`?
7. **When characters cannot be encoded, what is the behavior?** Avoid silent data loss on critical data; use a strict encoder when needed.
8. **Is there a BOM?** Does the format allow, forbid, or require it? If handled, only at the specified position and scope.
9. **Does it depend on newlines/CSV delimiters/normalization?** Charset does not solve those rules.
10. **Are source and terminal encodings being confused?** Garbled stdout display does not prove file bytes are wrong; test bytes independently.
11. **Is an overly large file loaded all at once?** Switch to streams/buffers with an explicit charset and appropriate size limits.
12. **Is charset auto-detection used?** If so, verify the algorithm, uncertainty, and policy when detection is not confident enough.
13. **Is a client-supplied charset name used?** Validate against an allowlist; do not accept arbitrarily outside the contract.
14. **Are there multi-environment integration tests?** Include Vietnamese data, emoji, legacy bytes, malformed UTF-8, BOM, and trailing newlines.

## 14. Exercises

**Exercise 1 — Bytes and characters:** run `Utf8ContractDemo`, explain why there are 3 code points yet 4 UTF-16 units and 8 UTF-8 bytes. Replace the text with `"Tiếng Việt"` and observe how UTF-8 bytes differ from the `char` count.

**Exercise 2 — Wrong charset:** run `LegacyDecodeDemo`, determine what byte `E9` means in ISO-8859-1 and why it is invalid alone in UTF-8. Compare convenience decoding and strict decoding.

**Exercise 3 — Strict file:** run `FileCharsetDemo`, replace the Latin-1 payload with valid UTF-8 and confirm `Files.readString(..., UTF_8)` succeeds. Write the original Latin-1 text with `Files.writeString(..., ISO_8859_1)` and compare the actual bytes.

**Exercise 4 — Streams:** run `StreamCharsetDemo`, replace the source with a string containing newlines. Write a `BufferedReader.readLine()` loop and explain why round-tripping does not preserve the original line endings if you rejoin lines arbitrarily.

**Exercise 5 — Character loss:** run `StrictEncoderDemo`, test a Vietnamese string containing characters outside Latin-1. Observe how `getBytes(ISO_8859_1)` and a `CharsetEncoder` with `REPORT` react differently.

**Exercise 6 — BOM:** run `Utf8BomDemo`, explain why `decoded.length()==3` even though the visible content is only `AB`. Choose between rejecting the BOM or stripping a leading BOM under two hypothetical contracts.

**Exercise 7 — Format contract:** run `FormatPolicyDemo` and add a `Format` that uses only UTF-16LE if a partner actually requires it. Test byte order, round-trip, and determine whether BOM/metadata is needed per format.

**Exercise 8 — Integration:** design a CSV import pipeline with an explicit charset, explicit delimiter/quote rules, and a size limit. Write tests reading files with UTF-8, a legacy encoding, and invalid bytes; distinguish encoding errors from CSV structural errors.

**Exercise 9 — Review:** find overloads without a charset in a project, classify them into “intentional default dependency” and “storing/transmitting a format that must be fixed”. Fix only what is needed according to the contract, avoiding blind bulk replacements without considering the data source.

## 15. Quick Takeaways

- **UTF-8** is the preferred choice for **new text formats** and international compatibility; **formats with a specified character set must be followed strictly**.
- **Character sets live at the byte ↔ String boundary**. A Java `String` does not carry a label of the charset used to create it.
- `StandardCharsets.UTF_8`, `ISO_8859_1`, `UTF_16LE`, etc. are clearer and more reliable than depending on the default charset.
- **JDK 18+ defaults to UTF-8 for many APIs** under JEP 400, but that **does not turn all incoming bytes into UTF-8**; data contracts still need to be explicit.
- **Do not take `String.length()` as the UTF-8 byte count.** UTF-16 code units, Unicode code points, grapheme clusters, and bytes are different measurements.
- **Do not use the wrong charset to “temporarily read” and then rewrite as UTF-8**; decode with the source charset properly first.
- **Malformed/unmappable data may be replaced** by some convenience APIs; use `CharsetDecoder`/`CharsetEncoder` with `CodingErrorAction.REPORT` when integrity is needed.
- **BOM, newlines, CSV quoting, and Unicode normalization** are separate format aspects and are not solved merely by choosing UTF-8.
- **Self-constructed round-trips are not enough** to prove the charset of partner data; test with byte fixtures and actual contracts.

## Essential Official Documentation

- [StandardCharsets — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/StandardCharsets.html): supported standard charset constants.
- [Charset / CharsetDecoder / CharsetEncoder — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/Charset.html): encode/decode mechanisms and error handling.
- [Files — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): reading/writing text with explicit charsets.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset since JDK 18.
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): UTF-8 requirement for JSON exchanged between systems.