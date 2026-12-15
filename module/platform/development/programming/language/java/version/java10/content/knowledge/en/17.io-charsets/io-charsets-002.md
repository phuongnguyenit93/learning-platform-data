# `StandardCharsets` and Explicit Charset Selection in I/O (Java 10+)

## 1. The Problem: Why Can the Same Text Look Corrupted When Read Back?

When an application reads or writes text, Java must convert between **characters** and **bytes**. A Java string such as `"Tiếng Việt: cà phê ☕"` is text data; meanwhile, files, sockets, and many I/O protocols transmit **byte sequences**. The conversion depends on a **charset** (*character encoding*), such as UTF-8, ISO-8859-1, or UTF-16.

If the writer uses UTF-8 but the reader decodes using ISO-8859-1, the bytes may be interpreted as different characters. The result is text with corrupted accents (*mojibake*), even though the file is not damaged at the storage layer.

Example:

```java
byte[] bytes = "café".getBytes(
        java.nio.charset.StandardCharsets.UTF_8);

String correct = new String(
        bytes, java.nio.charset.StandardCharsets.UTF_8);

String wrong = new String(
        bytes, java.nio.charset.StandardCharsets.ISO_8859_1);

System.out.println("café".equals(correct)); // true
System.out.println("café".equals(wrong));   // false
```

The first and last bytes of the UTF-8 encoded string follow distinct rules; the letter `é` is encoded into two bytes `C3 A9`. If those two bytes are decoded under ISO-8859-1, each byte becomes a separate character, no longer matching `é`.

**Core takeaway:** at every **text ↔ bytes** conversion boundary, specify the charset according to the **data contract**. When you control the choice, **UTF-8** is usually an appropriate design default; when exchanging with a system/format that mandates another charset, use **the exact mandated charset**, without forcing every source to UTF-8.

`java.nio.charset.StandardCharsets` is a set of `Charset` constants available since **Java 7**, continuing to apply unchanged in Java 10 and current Java releases. It is **not a feature newly introduced in Java 10**, but it is essential foundational knowledge when working with I/O in the Java 10 module.

## 2. Understanding `Charset`, Characters, and Bytes Precisely

Three concepts to keep separate:

| Concept | Example | Role |
| --- | --- | --- |
| Text/`String` | `"Xin chào"` | Sequence of characters in the program; should not be equated with a file's UTF-8 bytes |
| `Charset` | `StandardCharsets.UTF_8` | Defines the mapping when encoding characters to bytes and decoding bytes to characters |
| Byte sequence | `byte[]`, file contents, network stream contents | The actual values stored or transmitted at the I/O boundary |

Two conversion directions:

```text
                 encoding
String/chars  --------------> byte[] / file / network
              <--------------
                 decoding
                   Charset
```

- **Encode:** `text.getBytes(StandardCharsets.UTF_8)` converts text into UTF-8 bytes.
- **Decode:** `new String(bytes, StandardCharsets.UTF_8)` converts UTF-8 bytes into a Java string.
- **Agreement:** both sides use a charset compatible with how the data was created.
- **Not guesswork:** `StandardCharsets.UTF_8` does not automatically detect whether a file was actually encoded in UTF-8.

With UTF-8, a single Unicode character can occupy **1–4 bytes**. Therefore, you must not infer that `string.length()` equals the number of bytes to write to a file or send over the network. `String.length()` counts **UTF-16 code units**, not UTF-8 bytes, and does not always equal the number of user-perceived characters.

For example, `"A"` takes one UTF-8 byte, whereas `"é"` takes two UTF-8 bytes. Emojis or various other symbols can require four bytes. To determine the exact size of the encoded payload, inspect `bytes.length` after encoding with the charset actually used.

## 3. What Constants Does `StandardCharsets` Provide?

`java.nio.charset.StandardCharsets` provides `public static final Charset` constants for standard encodings. Common constants:

| Constant | Standard Charset Name | Use Case |
| --- | --- | --- |
| `StandardCharsets.UTF_8` | `UTF-8` | General Unicode text, JSON, service payloads, and modern text files |
| `StandardCharsets.US_ASCII` | `US-ASCII` | Protocols or formats **allowing only 7-bit ASCII** |
| `StandardCharsets.ISO_8859_1` | `ISO-8859-1` | Interoperating with explicitly specified Latin-1 formats/data sources |
| `StandardCharsets.UTF_16` | `UTF-16` | UTF-16 data with byte-order detection via BOM depending on content |
| `StandardCharsets.UTF_16BE` | `UTF-16BE` | UTF-16 with big-endian byte order, without automatically adding a BOM when encoding with this constant |
| `StandardCharsets.UTF_16LE` | `UTF-16LE` | UTF-16 with little-endian byte order, without automatically adding a BOM when encoding with this constant |

Some newer Java versions include additional standard charsets; the table above **is not an exhaustive list of fields across all versions**. All constants listed above have long been guaranteed and remain used in modern Java.

Example:

```java
import java.nio.charset.StandardCharsets;

var charset = StandardCharsets.UTF_8;
System.out.println(charset.name()); // UTF-8
```

**Prefer constants over string names** for standard charsets:

```java
var bytes = "Xin chào".getBytes(StandardCharsets.UTF_8);
```

Instead of using:

```java
var bytes = "Xin chào".getBytes("UTF-8");
```

Both can encode UTF-8, yet the `Charset` overload avoids string name lookups and the `UnsupportedEncodingException` of the `String` overload. The code is also easier to read, checked by the compiler for constant names, and free from author-typed aliases.

When the charset **genuinely must be chosen from configuration** by name, you can use `Charset.forName(name)` and handle invalid/unsupported names; do not hardcode `forName("UTF-8")` instead of the standard constant without reason.

## 4. Specifying Charset When Converting Between `String` and `byte[]`

### 4.1. Explicit Encoding

```java
import java.nio.charset.StandardCharsets;

String message = "Tiếng Việt";
byte[] payload = message.getBytes(StandardCharsets.UTF_8);
```

`payload` contains UTF-8 bytes. This is appropriate if a protocol, service, or file format specifies UTF-8 text content.

### 4.2. Explicit Decoding

```java
String restored = new String(payload, StandardCharsets.UTF_8);
System.out.println(message.equals(restored)); // true
```

Here the decoding side knows precisely that the bytes are read as UTF-8. If the data actually uses a different charset, you must **pick that exact charset**, rather than trying random encodings without knowing the contract.

### 4.3. Do Not Rely on the Default Charset Across Boundaries

```java
// Avoid when the payload/file specifies a charset:
byte[] bytes = message.getBytes();
String text = new String(bytes);
```

These two overloads use the **default charset**. They may happen to work on one machine yet produce different data under another runtime or encoding setting, especially on Java 10–17.

**Fix with an explicit contract:**

```java
byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
String text = new String(bytes, StandardCharsets.UTF_8);
```

In many cases, decoding with the wrong charset **raises no error** if the byte sequence happens to be valid under the chosen charset. The result can be garbled accents without any exception. Hence, **round-trip** testing and inspecting actual data matter more than merely checking whether the code throws.

## 5. Default Charset in Java 10 and Modern Java

This section specifically requires distinguishing **Java versions**.

### 5.1. Java 10–17: Default Charset Can Depend on the Environment

On JDK 17 and earlier (including Java 10), the default charset of many traditional APIs may be determined by the operating system, locale, and configuration at JVM startup.

```java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset());
```

This call reports the default charset used by the **current runtime**. **Do not hardcode its stdout** in cross-platform tests, because on Java 10–17 it can vary across machines.

A program calling `new String(bytes)` or `getBytes()` without arguments can depend on that setting. Differences typically show up when data contains Vietnamese accents, European diacritics, or non-ASCII characters.

### 5.2. Since JDK 18: JEP 400 Makes UTF-8 the Default Charset

**JEP 400 — UTF-8 by Default** took effect in **JDK 18**. Under the default configuration of affected Java SE APIs, `Charset.defaultCharset()` uses UTF-8 instead of the OS codepage.

However, this **does not mean every I/O API in every scenario ignores specialized charsets**:

- Compatibility mechanisms such as `-Dfile.encoding=COMPAT` on supporting JDKs can restore environment-dependent behavior. Do not treat `file.encoding` as a way to design inter-application data exchange protocols.
- `System.in`, `System.out`, and `System.err` have their own charset rules tied to the console/host environment; **do not assume they always equal `Charset.defaultCharset()`**.
- Certain APIs/formats have **encoding rules specified separately in their specifications**, independent of the default charset—for example, `Properties.load(InputStream)` uses ISO-8859-1.
- Pre-existing data saved in a Windows codepage or Latin-1 **does not automatically convert to UTF-8** simply because the application upgrades to JDK 18+.

**Cross-version practical conclusion:** when reading/writing files, HTTP payloads, message queues, or protocols with a defined charset, **pass the charset explicitly**, even on JDK 18+. That keeps results independent of runtime defaults and easy to verify during code review.

## 6. Choosing an Explicit Charset When Reading and Writing Files

### 6.1. `Files.newBufferedReader` and `newBufferedWriter` APIs

Example of reading/writing a UTF-8 file using `java.nio.file.Files`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("notes.txt");

try (var writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("Xin chào Việt Nam");
}

try (var reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    System.out.println(reader.readLine());
}
```

This is a **code snippet placed inside a method that handles or declares `IOException`**, with corresponding imports. `Path.of` was added in Java 11; if a codebase must run on Java 10, use `Paths.get("notes.txt")`. `Files.newBufferedReader/Writer(Path, Charset)` existed before Java 10.

Why use `try-with-resources`? It ensures the reader/writer is closed after processing, even if an exception occurs. A writer must be closed or flushed per its contract before another party expects to read all written bytes.

**Note:** the `Files.newBufferedReader(path)` and `newBufferedWriter(path)` overloads **without a Charset parameter** were already specified to use **UTF-8** prior to JEP 400. Even so, passing `StandardCharsets.UTF_8` explicitly helps readers immediately see the encoding policy at the call site.

### 6.2. `Files.readString` and `writeString` (Java 11+)

For small or medium files, string APIs can be used:

```java
Files.writeString(path, "Xin chào", StandardCharsets.UTF_8);
String content = Files.readString(path, StandardCharsets.UTF_8);
```

These two methods exist since **Java 11** and cannot be used if you must **compile with `--release 10`**. They are convenient, but `Files.readString` loads the entire contents into memory and is not the default choice for very large files. For large files, use a reader/buffered stream to process incrementally.

In `Files.readString`/`Files.writeString`, the overloads without a Charset parameter are specified to use UTF-8. This **differs** from legacy overloads that used `defaultCharset`.

### 6.3. `InputStreamReader` and `OutputStreamWriter`

When you have a **byte stream** (file, socket, or library stream), use explicit-charset bridge classes:

```java
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;

// 'in' is an InputStream obtained from an appropriate byte source.
var reader = new InputStreamReader(in, StandardCharsets.UTF_8);

// 'out' is an appropriate destination OutputStream.
var writer = new OutputStreamWriter(out, StandardCharsets.UTF_8);
```

This is an expression example inside a method with existing `in`/`out`; a complete program must create/receive and manage the lifecycle of both streams. **Do not open a byte stream only to bounce through `String.getBytes()` and forget the charset on the read side.**

When line-by-line processing is desired, wrap it:

```java
var buffered = new java.io.BufferedReader(
        new InputStreamReader(in, StandardCharsets.UTF_8));
```

When writing, `BufferedWriter` wrapping `OutputStreamWriter` reduces the number of write calls. Close resources according to stream ownership conventions: for network or framework streams, clarify who is responsible for closing to avoid accidentally closing a resource the caller still needs.

### 6.4. Distinguishing Text from Binary Data

PNG, ZIP, ciphertext, images, or arbitrary protocol bytes **are not automatically UTF-8**. `new String(binaryBytes, UTF_8)` is not a byte-preserving conversion step for binary data.

- **Text with known charset:** use Reader/Writer or encode/decode with Charset.
- **Binary:** use `InputStream`/`OutputStream`, `Files.readAllBytes`, `Files.write`, `ByteBuffer`, or an appropriate binary format API—do not round-trip through `String`.
- **A protocol combining headers and payload:** follow the protocol format; do not blindly apply UTF-8 to the whole byte frame.

Choosing `StandardCharsets` is a decision **appropriate for text**, not a transformation applicable to arbitrary bytes.

## 7. Wrong Charset Can Cause Mojibake Without Any Exception

A directly verifiable example:

```java
import java.nio.charset.StandardCharsets;

byte[] utf8 = "café".getBytes(StandardCharsets.UTF_8);

String correct = new String(utf8, StandardCharsets.UTF_8);
String incorrect = new String(utf8, StandardCharsets.ISO_8859_1);

System.out.println("café".equals(correct));   // true
System.out.println("café".equals(incorrect)); // false
```

The UTF-8 bytes of `café` are:

```text
63 61 66 C3 A9
```

`63 61 66` are the ASCII bytes for `c`, `a`, `f`; `C3 A9` encodes `é` in UTF-8. ISO-8859-1 decodes each byte individually, so the last two bytes do not produce `é`.

**Do not "fix" data by repeatedly encoding/decoding arbitrarily** before identifying the original encoding. If a file has ISO-8859-1 bytes and we read it as UTF-8, we may hit an exception or replacement character; if UTF-8 bytes are read as ISO-8859-1, it produces wrong text that is still syntactically valid under that charset.

Diagnostic workflow:

1. Identify the **data source and specified format**, without relying on how an editor displays it.
2. Inspect the actual bytes or charset metadata declared by the format/protocol.
3. Decode with the confirmed Charset.
4. If converting to UTF-8 is needed, **decode using the original charset and then encode using UTF-8**, rather than merely labeling old bytes as UTF-8.
5. Verify accented strings, emojis, and non-ASCII characters with tests.

## 8. When a Charset Cannot Represent a Character: Replace or Report?

UTF-8 can represent all valid Unicode scalar values; however, `US_ASCII` only covers 7-bit ASCII and `ISO_8859_1` only represents the Latin-1 set. Several Vietnamese letters and symbols like `€` do not exist in ISO-8859-1.

### 8.1. `String.getBytes(Charset)` Has a Default Replacement Policy

```java
byte[] encoded = "€".getBytes(StandardCharsets.ISO_8859_1);
```

`€` cannot be represented in ISO-8859-1. The `String.getBytes(Charset)` overload is specified to **replace** unrepresentable characters with the charset's default replacement byte, rather than throwing an error automatically. In the example tested on the JDK, the resulting byte has hex value `3f` (the `?` character).

This matters greatly if data needs **strict preservation**: merely calling `getBytes(ISO_8859_1)` can silently lose characters without the program noticing.

### 8.2. Use `CharsetEncoder` When You Want Explicit Failure

```java
import java.nio.CharBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var encoder = StandardCharsets.ISO_8859_1.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

// encoder.encode(CharBuffer.wrap("€"));
// Throws UnmappableCharacterException because ISO-8859-1 cannot represent €.
```

The `encode` method can throw `CharacterCodingException`, specifically `UnmappableCharacterException` in the case above.

Common error-handling actions:

| `CodingErrorAction` | Effect |
| --- | --- |
| `REPORT` | Reports an error, allowing the app to reject invalid or unencodable data |
| `REPLACE` | Substitutes the charset's replacement character/byte |
| `IGNORE` | Skips erroneous data, which can cause content loss |

**Recommendation:** for data requiring integrity (records, signed exchanges, data contracts), consider `REPORT` and handle errors properly; do not default to `IGNORE` or silent replacement without notification.

### 8.3. Decoding Invalid UTF-8 Bytes Can Also Trigger Replacement

```java
byte[] invalid = {(byte) 0xC3, (byte) 0x28};
String lenient = new String(invalid, StandardCharsets.UTF_8);
```

This is an invalid UTF-8 byte sequence; the `new String(byte[], Charset)` constructor **replaces malformed byte sequences** with the charset's replacement character instead of having to throw an exception. In the tested example, `lenient` contains the Unicode replacement character `U+FFFD`.

If corrupted data must not be accepted, use a strict `CharsetDecoder`:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

// decoder.decode(ByteBuffer.wrap(invalid));
// Throws MalformedInputException for the byte sequence in the example.
```

`Files.newBufferedReader(path, charset)` and `Files.readString(path, charset)` are contracted to report read errors when encountering bytes that cannot be validly decoded. **Do not assume every overload of every Java API shares the same replacement/reporting policy**: read the exact API being used.

## 9. UTF-16, Byte Order, and BOM

UTF-8 is usually suitable when designing new text formats. However, a file or protocol may specify **UTF-16BE**, **UTF-16LE**, or **UTF-16**.

Byte order is a real difference:

```java
byte[] bigEndian = "A".getBytes(StandardCharsets.UTF_16BE);
byte[] littleEndian = "A".getBytes(StandardCharsets.UTF_16LE);
```

In the two bytes representing `A` (U+0041):

```text
UTF-16BE: 00 41
UTF-16LE: 41 00
```

`UTF_16` is a charset supporting byte-order detection via a BOM (*byte-order mark*). When **encoding** with `StandardCharsets.UTF_16` in Java, the string `"A"` in the example produces bytes `FE FF 00 41` (big-endian BOM followed by `A`). Do not equate `UTF_16` with `UTF_16LE` or `UTF_16BE` when a protocol demands exact bytes.

**Do not assume every UTF-8 file must have a BOM**, or that `String.getBytes(StandardCharsets.UTF_8)` will automatically prepend one. With Java's standard UTF-8, encoding does not add a leading BOM. If a protocol mandates a BOM, handle it **strictly per the format**.

In byte-level tests, always compare bytes in hex rather than trying to print raw binary bytes directly to the console.

## 10. Format Exceptions to Remember

### 10.1. `Properties.load(InputStream)` Uses ISO-8859-1 by Its Own Contract

An important exception to the notion "modern JDK means all text is automatically UTF-8" is:

```java
var properties = new java.util.Properties();
try (var input = java.nio.file.Files.newInputStream(path)) {
    properties.load(input);
}
```

For `Properties.load(InputStream)`, the format is specified to use **ISO-8859-1**, and characters outside that range may be represented using Unicode escapes. **JEP 400 did not change this overload's contract to UTF-8.**

If your application's `.properties` file is genuinely maintained in UTF-8 and you want to decode it as UTF-8, choose the `load(Reader)` overload with an explicit-charset Reader:

```java
var properties = new java.util.Properties();
try (var reader = java.nio.file.Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

Both snippets are **code placed inside a method** with a `path` variable of type `Path`, handling or declaring `IOException`, along with appropriate imports. Even though both files share the `.properties` extension, **the API overload is what determines how decoding works in the example**.

### 10.2. The Console Is Not an Ordinary Text File

`System.out`, `System.err`, and console streams may use a charset determined by the terminal environment. Writing a file in UTF-8 does not guarantee a given terminal will **display** Vietnamese diacritics properly if the output environment uses another encoding.

When debugging display issues:

- Inspect the file's bytes and read/write charsets separately.
- Inspect the charset of the console and display tool separately.
- Do not rush to change how the file is saved just because a terminal displays it incorrectly.

A program can **save exact UTF-8 bytes** to a file while logging directly to the console shows garbled text due to different output conventions. Conversely, a console looking fine does not prove the file was encoded properly.

### 10.3. Charset and Unicode Normalization Are Two Different Problems

Two strings can represent visually identical characters with different Unicode code point sequences—for instance, accented letters in *composed* vs. *decomposed* form. Converting both to UTF-8 **does not automatically make them equal** under `String.equals`. When an application needs Unicode normalization for comparison/lookup, consider `java.text.Normalizer` according to business policy, **separate** from encoding/decoding with `StandardCharsets`.

Similarly, **charset** does not define line endings (LF/CRLF). Using `UTF_8` does not automatically unify `\n` and `\r\n` inside a file.

## 11. Complete Java 17+ Program and Verification

Save the following in **`CharsetExplicitDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HexFormat;

public class CharsetExplicitDemo {
    public static void main(String[] args) throws Exception {
        String text = "Tiếng Việt: cà phê ☕";
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
        String restored = new String(utf8, StandardCharsets.UTF_8);

        System.out.println("charset=" + StandardCharsets.UTF_8.name());
        System.out.println("roundTrip=" + text.equals(restored));
        System.out.println("utf8Length=" + utf8.length);
        System.out.println("cafeHex=" + HexFormat.of().formatHex(
                "café".getBytes(StandardCharsets.UTF_8)));

        byte[] cafeBytes = "café".getBytes(StandardCharsets.UTF_8);
        String mojibake = new String(
                cafeBytes, StandardCharsets.ISO_8859_1);
        System.out.println(
                "wrongDecoderMatches=" + "café".equals(mojibake));

        System.out.println("latin1EuroHex=" + HexFormat.of().formatHex(
                "€".getBytes(StandardCharsets.ISO_8859_1)));

        var strictEncoder = StandardCharsets.ISO_8859_1.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);
        try {
            strictEncoder.encode(CharBuffer.wrap("€"));
        } catch (CharacterCodingException ex) {
            System.out.println(
                    "strictEncode=" + ex.getClass().getSimpleName());
        }

        byte[] invalidUtf8 = {(byte) 0xC3, (byte) 0x28};
        String replaced = new String(
                invalidUtf8, StandardCharsets.UTF_8);
        System.out.println(
                "lenientHasReplacement=" + replaced.contains(String.valueOf((char) 0xFFFD)));

        var strictDecoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);
        try {
            strictDecoder.decode(ByteBuffer.wrap(invalidUtf8));
        } catch (CharacterCodingException ex) {
            System.out.println(
                    "strictDecode=" + ex.getClass().getSimpleName());
        }

        Path path = Files.createTempFile("charset-demo-", ".txt");
        try {
            try (BufferedWriter writer =
                    Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
                writer.write(text);
            }
            try (BufferedReader reader =
                    Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
                System.out.println("bufferedFileRoundTrip=" +
                        text.equals(reader.readLine()));
            }

            Files.writeString(path, text, StandardCharsets.UTF_8);
            System.out.println("stringFileRoundTrip=" +
                    text.equals(Files.readString(
                            path, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(path);
        }

        System.out.println("utf16Hex=" + HexFormat.of().formatHex(
                "A".getBytes(StandardCharsets.UTF_16)));
        System.out.println("utf16LeHex=" + HexFormat.of().formatHex(
                "A".getBytes(StandardCharsets.UTF_16LE)));
    }
}
```

Compile and run on **JDK 17+**:

```bash
javac --release 17 -encoding UTF-8 CharsetExplicitDemo.java
java CharsetExplicitDemo
```

**Exact stdout of the program:**

```text
charset=UTF-8
roundTrip=true
utf8Length=28
cafeHex=636166c3a9
wrongDecoderMatches=false
latin1EuroHex=3f
strictEncode=UnmappableCharacterException
lenientHasReplacement=true
strictDecode=MalformedInputException
bufferedFileRoundTrip=true
stringFileRoundTrip=true
utf16Hex=feff0041
utf16LeHex=4100
```

### Result Analysis

1. `roundTrip=true`: Vietnamese text and the coffee symbol are encoded and decoded using **the same UTF-8**, so they match.
2. `utf8Length=28`: actual total bytes of the UTF-8 string, **not** taken from `String.length()`.
3. `cafeHex=636166c3a9`: `café` has three ASCII bytes plus two bytes for `é`.
4. `wrongDecoderMatches=false`: the same bytes decoded under ISO-8859-1 yield different text.
5. `latin1EuroHex=3f`: `getBytes(ISO_8859_1)` uses the replacement byte for the unencodable `€` character.
6. `strictEncode=UnmappableCharacterException`: an encoder configured with `REPORT` rejects unrepresentable characters instead of silently substituting.
7. `lenientHasReplacement=true` and `strictDecode=MalformedInputException`: two handling policies for **the exact same invalid UTF-8 bytes**.
8. Both `bufferedFileRoundTrip` and `stringFileRoundTrip` are `true` because both writer and reader specify UTF-8; the program creates a temporary file and deletes it in `finally`.
9. `utf16Hex=feff0041` and `utf16LeHex=4100`: the byte-order mark and byte order can produce different output bytes even for the same original character `A`.

**Regarding versions:** `HexFormat` and `Files.readString/writeString` are APIs from JDKs newer than Java 10 (`HexFormat` from Java 17; `readString/writeString` from Java 11). They are used to make a complete **Java 17+** example; the core `StandardCharsets`, `String.getBytes(Charset)`, and `Files.newBufferedReader/Writer` work on **Java 10**. No preview flags are needed.

## 12. Real-World Scenarios and How to Apply Them

### 12.1. Configuration Files and Data Files Exchanged Between Services

When you own the format:

```java
try (var writer = Files.newBufferedWriter(
        outputPath, StandardCharsets.UTF_8)) {
    writer.write(content);
}
```

This illustrates code inside a method: `outputPath` is a `Path`, `content` is a `String`, with appropriate imports/exception handling. The key rule is to **document the encoding explicitly in the file contract**. Readers must use the exact charset per that contract.

### 12.2. Reading Legacy Data According to Its Declared Encoding

If a legacy system delivers an ISO-8859-1 file per contract:

```java
String text = Files.readString(
        legacyPath, StandardCharsets.ISO_8859_1);
```

Do not "modernize" it to UTF-8 if the source bytes have not been transcoded. When converting to the new format:

```java
String text = Files.readString(
        legacyPath, StandardCharsets.ISO_8859_1);

Files.writeString(
        targetPath, text, StandardCharsets.UTF_8);
```

This is a **transcoding workflow**: decode under the old charset, then encode to UTF-8. Both snippets assume Java 11+ and `IOException` handling.

### 12.3. HTTP or Queue Payloads

If the protocol/metadata specifies UTF-8, write:

```java
byte[] requestBody = jsonText.getBytes(StandardCharsets.UTF_8);
```

For received bytes:

```java
String responseBody = new String(
        responseBytes, StandardCharsets.UTF_8);
```

This illustrates the concept; real applications must **follow the format specification and appropriate Content-Type/encoding metadata**, bound payload sizes, and properly handle streams and errors. Do not guess the charset just from a file name or a hunch that the content "looks like JSON".

### 12.4. When Performance Matters

When reading large files, do not load the entire file into a `String` just to transcode it. Use Reader/Writer with an explicit charset, process in chunks or line by line, and bound resources. These choices affect performance and memory usage; `StandardCharsets.UTF_8` only governs **encoding rules**, not replacing streaming/buffering.

## 13. Common Mistakes

**Mistake 1 — Calling parameterless `getBytes()`/`new String(bytes)` at data boundaries.**  
Can depend on the default charset or runtime settings. Fix with `getBytes(StandardCharsets.UTF_8)` and `new String(bytes, StandardCharsets.UTF_8)` per the contract.

**Mistake 2 — Thinking that since Java 18 every input byte is UTF-8.**  
No. JEP 400 changes the default charset of affected APIs; it **does not transcode legacy files** or alter format-specific charsets.

**Mistake 3 — Using `ISO_8859_1` or `US_ASCII` for full Vietnamese text.**  
Those charsets cannot represent all characters. `String.getBytes(Charset)` may **silently replace** them; if data preservation is needed, pick UTF-8 or a strict encoder that reports errors.

**Mistake 4 — Treating bytes valid under some charset as valid content.**  
UTF-8 bytes decoded under ISO-8859-1 can produce mojibake without throwing an exception. You must know the original charset.

**Mistake 5 — Confusing Unicode normalization with charset.**  
UTF-8 encode/decode does not turn Unicode normalization variants into the same character sequence; that is a separate processing step when needed.

**Mistake 6 — Using `Files.readString` in code that must run on Java 10.**  
This API starts in Java 11. If Java 10 compatibility is required, use `Files.newBufferedReader(path, StandardCharsets.UTF_8)`, `InputStreamReader`, or suitable existing APIs.

**Mistake 7 — Opening a file with `newBufferedReader` without a Charset and thinking it uses the platform charset.**  
The `Files.newBufferedReader(Path)` overload is specified to use UTF-8, **unlike** traditional APIs that rely on the default charset. Do not equate overloads simply because they share the goal of reading a file.

**Mistake 8 — Treating UTF-16LE and UTF-16BE as equivalent at the byte level.**  
Wrong: their byte orders differ. If a protocol has a BOM or requires specific endianness, use the right charset and verify bytes.

**Mistake 9 — Passing binary through `new String(..., UTF_8)` for safe storage.**  
Does not preserve non-text byte sequences. Binary data must be handled via byte-stream APIs.

**Mistake 10 — Determining a file's encoding solely from the console.**  
The console has its own charset; a file can be valid UTF-8 while logs display garbled text. Inspect file bytes and output settings separately.

## 14. Self-Check Questions

**Question 1.** Why write `text.getBytes(StandardCharsets.UTF_8)` instead of `text.getBytes()` when saving files exchanged between machines?  
**Answer:** Because the codec is explicitly specified, independent of whatever default charset the runtime uses. The reader can follow the same contract.

**Question 2.** Since JDK 18, the default charset is usually UTF-8. Do we still need to write `StandardCharsets.UTF_8` explicitly?  
**Answer:** Strongly recommended whenever there is a data contract. It makes the code self-documenting, avoids relying on compatibility flags, and prevents confusion with APIs that have their own charset rules.

**Question 3.** Why can `new String(utf8Bytes, ISO_8859_1)` corrupt accents without throwing an exception?  
**Answer:** ISO-8859-1 defines a character for every single byte value; multi-byte UTF-8 sequences are interpreted as multiple separate Latin-1 characters.

**Question 4.** Does `"€".getBytes(StandardCharsets.ISO_8859_1)` always throw because `€` cannot be encoded?  
**Answer:** No. `getBytes(Charset)` uses replacement when a character cannot be encoded; use `CharsetEncoder` with `CodingErrorAction.REPORT` if you want an exception.

**Question 5.** Does `Files.readString(path)` use the platform default charset like `new String(byte[])` on Java 10–17?  
**Answer:** No. `Files.readString` only appeared in Java 11, and its no-Charset overload is specified to use UTF-8. `new String(byte[])` uses the runtime's default charset.

**Question 6.** Does `Properties.load(InputStream)` switch to UTF-8 just because it runs on JDK 18+?  
**Answer:** No. The `InputStream` overload has its own ISO-8859-1 contract. To read UTF-8 properties, use `load(Reader)` with a Reader decoding explicitly as UTF-8.

**Question 7.** If the input is ZIP data, can you use `new String(zipBytes, UTF_8)` and then `getBytes(UTF_8)` to preserve it unchanged?  
**Answer:** No. ZIP is binary; arbitrary bytes may not be valid UTF-8. Use appropriate byte/binary APIs.

**Question 8.** Why does `utf8Bytes.length` differ from `string.length()`?  
**Answer:** `String.length()` counts UTF-16 code units in a Java string; UTF-8 encodes Unicode into a variable number of bytes per character.

## 15. Key Takeaways

1. **`StandardCharsets` is a set of standard `Charset` constants, stable since Java 7 and still applicable in Java 10+.** Use `StandardCharsets.UTF_8` when the data contract requires UTF-8.
2. At every **text ↔ bytes** boundary, specify the exact format-matching charset for both encode and decode. Never assume external bytes are automatically UTF-8.
3. **JDK 18+** applies JEP 400 to the default charset of many Java SE APIs; Java 10–17 can depend on the environment. This **does not** alter the actual encoding of existing files, the console, or APIs with their own rules.
4. The no-Charset overloads of `Files.newBufferedReader/Writer` are specified to use UTF-8; `Files.readString/writeString` appeared in Java 11 and also use UTF-8 by default.
5. `String.getBytes(Charset)` and `new String(bytes, Charset)` can **replace invalid data**. When you need to reject invalid bytes or characters, use `CharsetEncoder`/`CharsetDecoder` with `CodingErrorAction.REPORT` or an I/O API with an appropriate error-reporting contract.
6. UTF-8, ISO-8859-1, ASCII, and UTF-16 variants **cannot be swapped arbitrarily**. For UTF-16, pay attention to endianness/BOM; for binary data, do not use String as a byte container.
7. **Charset, Unicode normalization, line endings, and console encoding** are separate layers of concerns. Address each layer properly for reliable, maintainable code.

## Official Documentation Still Applicable

- Java SE 26 API — `StandardCharsets`, standard `Charset` constants: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html
- Java SE 26 API — `Charset`, standard charsets and encode/decode rules: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/Charset.html
- Java SE 26 API — `String.getBytes(Charset)` and `String(byte[], Charset)`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html
- Java SE 26 API — `Files.newBufferedReader`, `newBufferedWriter`, `readString`, and `writeString`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html
- Java SE 26 API — `CharsetEncoder`, `CharsetDecoder`, and `CodingErrorAction`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CodingErrorAction.html
- OpenJDK JEP 400 — UTF-8 by Default (Java 18): https://openjdk.org/jeps/400
- Oracle JDK 26 Internationalization Guide — default charset and console: https://docs.oracle.com/en/java/javase/26/intl/internationalization-guide.pdf
- Java SE 26 API — `Properties.load(InputStream)`/`load(Reader)`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Properties.html
