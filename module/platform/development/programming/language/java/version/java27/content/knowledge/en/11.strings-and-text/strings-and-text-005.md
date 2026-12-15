# Charsets, UTF-8, and Converting Between Bytes and Text

## 1. Why Must We Distinguish Bytes from Text?

In a Java 27 application, text data frequently crosses many boundaries: files, sockets, HTTP, message brokers, databases, other processes, or terminals. At those boundaries, the program receives or sends **bytes**. Inside Java source code, developers typically handle text with **String**.

These two forms are not identical:

- **String** is a sequence of Unicode characters represented via UTF-16 code units in Java APIs. It carries no label saying "this is UTF-8" or "this is ISO-8859-1."
- **byte[]** is a sequence of bytes, each element 8 bits wide. A byte sequence alone cannot tell whether it contains text, an image, compressed data, or a binary file.
- **Charset** defines the mapping rules between characters and byte sequences. Converting **String → byte[]** is called *encoding*; the reverse direction **byte[] → String** is called *decoding*.

~~~mermaid
flowchart LR
    A["String / Unicode text"] -->|"Encode with Charset"| B["Byte sequence"]
    B -->|"Transmit / store"| C["File, HTTP, socket, message"]
    C -->|"Receive byte sequence"| D["Byte sequence"]
    D -->|"Decode with matching Charset"| E["String / Unicode text"]
~~~

**Most important rule:** Both sides exchanging data must agree on the encoding. If one side writes bytes in UTF-8 while the reading side interprets them under a different charset, accented letters can turn into garbled characters (*mojibake*) even when no data was corrupted in transit.

## 2. Charset, Character Encoding, and Unicode

**Unicode** is a standard encoding character concepts as *code points*—for example, **A** is U+0041, **€** is U+20AC, and emoji **😀** is U+1F600. **UTF-8** and **UTF-16** are ways of representing those code points as concrete storage units.

| Concept | Role | Example |
|---|---|---|
| Unicode code point | Identifies a Unicode code point | U+0041, U+20AC, U+1F600 |
| UTF-8 | Encodes Unicode into variable-length bytes | **A** = 41; **€** = E2 82 AC |
| UTF-16 | Represents via 16-bit code units, possibly using surrogate pairs | **😀** needs two UTF-16 code units |
| Charset in Java | Object describing character/byte mapping | **StandardCharsets.UTF_8** |
| String | Text value inside a Java application | **"Hello Java"** |
| byte[] | Actual bytes written or transmitted | Result of **text.getBytes(UTF_8)** |

UTF-8 is the standard choice and should be preferred for new text data because it supports all of Unicode, is ASCII-compatible for ASCII characters, and needs no byte-order convention.

Other charsets can still appear when integrating external systems. For example, **ISO-8859-1** uses one byte per character in the Latin-1 table; it cannot represent many Vietnamese characters or emojis. **UTF-16LE** and **UTF-16BE** specify the byte order of UTF-16 code units. These charsets must never be treated as interchangeable.

## 3. Standard Charsets to Use in Java

The **java.nio.charset.StandardCharsets** class provides standard Charset constants, preventing typos and avoiding manual charset lookups by string name.

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

Charset utf8 = StandardCharsets.UTF_8;
Charset ascii = StandardCharsets.US_ASCII;
Charset latin1 = StandardCharsets.ISO_8859_1;
Charset utf16le = StandardCharsets.UTF_16LE;

System.out.println(utf8.name()); // UTF-8
~~~

Common choices:

| Charset | When to use | Notes |
|---|---|---|
| **UTF_8** | Writing new text files, service data exchange, Unicode content | Preferred default choice for new data contracts |
| **US_ASCII** | Protocols strictly restricted to the ASCII range | Cannot represent accented Vietnamese characters |
| **ISO_8859_1** | External systems or data formats specifying Latin-1 | Does not support full Unicode |
| **UTF_16** | Protocols/files requiring UTF-16 and its corresponding byte-order handling | Must understand BOM and byte-order rules |
| **UTF_16LE**, **UTF_16BE** | Formats explicitly specifying little-endian/big-endian | Not equivalent to UTF-8 |

When a charset is supplied via external configuration, you can use **Charset.forName(name)** and handle **UnsupportedCharsetException** or **IllegalCharsetNameException**. Do not accept arbitrary charset names from untrusted input if the system contract only supports a finite list; validate against an allowlist.

Java also supports additional charsets beyond the standard constants, though availability can vary across runtimes. For new protocols, avoid creating unnecessary dependencies on non-standard charsets.

## 4. Converting a String to UTF-8 Bytes

The most common method:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

String text = "A€😀";
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

System.out.println(HexFormat.of().formatHex(bytes));
// 41e282acf09f9880
~~~

Meaning of the byte sequence:

| Character | Code point | UTF-8 in hex | Byte count |
|---|---|---|---:|
| A | U+0041 | **41** | 1 |
| € | U+20AC | **E2 82 AC** | 3 |
| 😀 | U+1F600 | **F0 9F 98 80** | 4 |
| **Total** | | **41 E2 82 AC F0 9F 98 80** | **8** |

UTF-8 bytes greater than 0x7F appear as negative values when inspected directly as Java **byte** values, because **byte** is a signed integer type from -128 to 127. This **does not mean the data is corrupted**. When displaying hex or unsigned values, use **HexFormat** or mask with **byteValue & 0xFF**.

~~~java
for (byte value : bytes) {
    System.out.printf("%02X ", value & 0xFF);
}
~~~

Never cast individual **char** characters to **byte** to manufacture UTF-8 manually. Such a cast only truncates numeric bits, does not apply Unicode encoding rules, and easily loses data.

## 5. Converting UTF-8 Bytes to a String

When you know a byte array is UTF-8, use the constructor taking a Charset:

~~~java
import java.nio.charset.StandardCharsets;

byte[] payload = {
    (byte) 0xE2, (byte) 0x82, (byte) 0xAC
};

String decoded = new String(payload, StandardCharsets.UTF_8);
System.out.println(decoded); // €
~~~

A basic *round-trip*:

~~~java
String original = "Hello Java ☕";
byte[] encoded = original.getBytes(StandardCharsets.UTF_8);
String restored = new String(encoded, StandardCharsets.UTF_8);

System.out.println(original.equals(restored)); // true
~~~

The condition for a round-trip to preserve text is that the input data is valid for encoding and the same charset is used in both directions. UTF-8 can encode any valid Unicode sequence. However, a Java String can technically contain **unpaired surrogates**; convenience encoding calls may replace malformed input. When strict data preservation is required, use **CharsetEncoder** and **CharsetDecoder** in error-reporting mode.

The forms **new String(bytes)** and **text.getBytes()** omit an explicit charset. Although Java now defaults to UTF-8 in most APIs, it is best practice to specify **StandardCharsets.UTF_8** at every storage or communication boundary so data contracts stay readable, testable, and independent of runtime configuration.

## 6. Byte Size Does Not Equal Character Count

Java String indexes by **UTF-16 code units**, so **String.length()** does not return the UTF-8 byte count and does not always equal the Unicode code point count.

~~~java
import java.nio.charset.StandardCharsets;

String sample = "A€😀";

System.out.println(sample.length()); // 4 UTF-16 code units
System.out.println(sample.codePointCount(0, sample.length())); // 3 code points
System.out.println(sample.getBytes(StandardCharsets.UTF_8).length); // 8 bytes
~~~

In the example:

- **A** has one UTF-16 code unit and one UTF-8 byte.
- **€** has one UTF-16 code unit and three UTF-8 bytes.
- **😀** has two UTF-16 code units (a surrogate pair) and four UTF-8 bytes.

Also distinguish **code points** from **grapheme clusters** (user-perceived characters). An accented letter is sometimes stored as a base letter plus a combining mark, comprising multiple code points while displaying as one grapheme. When slicing strings, limiting UI lengths, or marking selection ranges, never assume each **char** element corresponds to one visible character.

## 7. Notable Addition in Java 27: String.encodedLength

**Java 27** adds **String.encodedLength(Charset)** to obtain the length of a string after encoding with a Charset without allocating a byte array solely to measure its size.

~~~java
import java.nio.charset.StandardCharsets;

String value = "A€😀";

int utf8Bytes = value.encodedLength(StandardCharsets.UTF_8);
System.out.println(utf8Bytes); // 8
~~~

The length is computed according to the same malformed-input replacement rules as **getBytes(Charset)**, so:

~~~java
int length = value.encodedLength(StandardCharsets.UTF_8);
int actualLength = value.getBytes(StandardCharsets.UTF_8).length;

System.out.println(length == actualLength); // true
~~~

This API is helpful when estimating payload size, checking byte-based size limits, or sizing buffers. It does not validate whether a string is valid under *strict encoding*, nor does it produce the byte payload; to send or write data, you still must encode or write through a Writer.

**Version note:** **String.encodedLength(Charset)** was introduced in Java 27. If a library must compile/run on Java 25 or earlier versions, do not use this API directly in code shared with those versions.

## 8. Default Charset in Java 27 and JEP 400

Since Java 18, **JEP 400 — UTF-8 by Default** specifies UTF-8 as the default charset of relevant Java SE APIs across all operating systems, instead of depending on the machine's code page or locale as in many Java 17 and earlier environments.

You can check it at runtime:

~~~java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset());
~~~

The result is normally **UTF-8**. However, the JDK still provides a compatibility mechanism for migrating legacy systems. Oracle documents the launch value **-Dfile.encoding=COMPAT** to restore the pre-JDK 18 default charset selection; **-Dfile.encoding=UTF-8** sets UTF-8 as the default. Other values are not supported as a standard default charset configuration mechanism.

Do not change **file.encoding** in code via **System.setProperty** and assume it alters `Charset.defaultCharset()` for the running process. The default charset is determined during JVM startup; relying on such runtime changes is unreliable.

More importantly, not *every* I/O path necessarily uses **Charset.defaultCharset()**. Certain APIs specify their own charset, and terminals and standard streams may use different encoding mechanisms. For instance, **Files.readString(path)** is specified to read UTF-8 even when the default charset has a different compatibility configuration.

**Design recommendation:** Treat the charset as part of the data contract and write UTF-8 explicitly at conversion boundaries. Use **COMPAT** only for testing and migrating systems tied to legacy encodings, not as a long-term solution for new data.

## 9. Reading and Writing UTF-8 Files with Files

For moderately sized text files, **java.nio.file.Files** provides direct APIs:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("notes.txt");

Files.writeString(path, "Hello Java 27\n", StandardCharsets.UTF_8);
String text = Files.readString(path, StandardCharsets.UTF_8);

System.out.print(text);
~~~

The overloads **Files.writeString(path, text)** and **Files.readString(path)** also use UTF-8 per specification. Writing **StandardCharsets.UTF_8** explicitly still helps readers see the encoding contract immediately.

**Files.writeString** creates the file by default if it does not exist and replaces existing file content. Consider **StandardOpenOption.APPEND** when appending instead of overwriting. For business data, also consider write permissions, concurrent writes, and atomic write requirements, which are orthogonal to charset choice.

**Files.readString** loads the entire file into memory. For very large files, use streaming APIs and process in chunks or line by line. When bytes in a file are invalid for the chosen charset, **Files.readString** can throw an **IOException** for decoding errors; this differs from directly using the **new String(bytes, charset)** constructor, which can replace invalid bytes.

Example reading text line by line:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

try (var reader = Files.newBufferedReader(
        Path.of("events.log"), StandardCharsets.UTF_8)) {

    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}
~~~

**readLine()** strips the line-ending characters of each line when returning results. Therefore, when exact original line endings must be preserved, avoid reading line by line and writing back without explicit handling rules.

## 10. Reading and Writing via Byte Streams: InputStreamReader and OutputStreamWriter

When data arrives from a byte stream (file stream, socket, response body, or another InputStream), you can attach a byte ↔ character conversion layer right at the boundary.

~~~mermaid
flowchart TD
    A[InputStream - bytes] -->|InputStreamReader UTF-8| B[Reader - chars]
    B --> C[BufferedReader]
    D[Writer - chars] -->|OutputStreamWriter UTF-8| E[OutputStream - bytes]
~~~

Example reading a file with an explicit charset:

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

try (var input = Files.newInputStream(Path.of("messages.txt"));
     var reader = new BufferedReader(
         new InputStreamReader(input, StandardCharsets.UTF_8))) {

    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}
~~~

Example writing UTF-8 through OutputStreamWriter:

~~~java
import java.io.BufferedWriter;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

try (var output = Files.newOutputStream(Path.of("export.txt"));
     var writer = new BufferedWriter(
         new OutputStreamWriter(output, StandardCharsets.UTF_8))) {

    writer.write("Unicode data");
    writer.newLine();
}
~~~

For resource streams owned by the program itself, use **try-with-resources** to guarantee closing. Do not arbitrarily close **System.out** or **System.err** in library code because they are process-wide shared streams.

A Reader/Writer bridges bytes and characters; a *buffered* layer reduces the number of I/O calls. Do not confuse **BufferedInputStream** (still operates on bytes) with **BufferedReader** (already operates on characters).

## 11. Convenience Conversion Modes Can Replace Malformed Data

Some convenience APIs choose to continue processing when encountering invalid input:

~~~java
import java.nio.charset.StandardCharsets;

byte[] invalidUtf8 = {(byte) 0xC3, (byte) 0x28};
String text = new String(invalidUtf8, StandardCharsets.UTF_8);

System.out.println(text); // (
~~~

Byte **C3** here starts a UTF-8 sequence needing a valid continuation byte, but **28** is not a continuation byte. The **String(byte[], Charset)** constructor replaces the invalid sequence with the charset's replacement string rather than throwing an error by default.

In the reverse direction, **String.getBytes(Charset)** can also replace characters that cannot be represented in the target charset:

~~~java
String vietnamese = "Tiếng Việt";
byte[] ascii = vietnamese.getBytes(StandardCharsets.US_ASCII);
System.out.println(new String(ascii, StandardCharsets.US_ASCII));
// Characters are replaced; Vietnamese text is not preserved
~~~

This is valid when the system **accepts** character replacement; it is unsuitable when preserving bytes and user information is required. Do not assume that a successful conversion means the original data was completely valid.

Three common error-handling policies in **CodingErrorAction**:

| Policy | Meaning | When to use |
|---|---|---|
| **REPORT** | Reports malformed/unmappable errors | Data must be exact; controlled data imports |
| **REPLACE** | Replaces invalid sequences with a replacement string or byte | Displaying faulty text while wanting to continue |
| **IGNORE** | Skips invalid sequences | Only when an explicit decision accepts data loss |

## 12. Strict UTF-8 Decoding with CharsetDecoder

When data must be **valid UTF-8**, use **CharsetDecoder** and configure error reporting:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {

    var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    return decoder.decode(ByteBuffer.wrap(bytes)).toString();
}
~~~

Example catching malformed input:

~~~java
byte[] invalid = {(byte) 0xC3, (byte) 0x28};

try {
    String result = decodeUtf8Strict(invalid);
    System.out.println(result);
} catch (java.nio.charset.CharacterCodingException exception) {
    System.err.println("Invalid UTF-8 input");
}
~~~

**CharsetDecoder** is configured with **REPORT** by default, yet explicitly setting both actions makes processing intent clear. Conversion methods taking ByteBuffer/CharBuffer used for large data or streaming may require managing **decode**, **flush**, and **reset** states; the **decode(ByteBuffer)** method in the example is a convenient all-in-one operation.

A decoder is created for a single conversion cycle and should not be shared across multiple unsynchronized threads. If the system processes concurrently, create a decoder per operation or manage independent conversion sessions.

**Important limitation:** A strict UTF-8 decoder only detects byte sequences that are **invalid under UTF-8**. If a byte sequence actually used another charset yet happens to form valid UTF-8, the decoder cannot tell that the content was mislabeled. Choosing the right source charset must still rely on metadata, protocols, or data contracts.

## 13. Strict Encoding with CharsetEncoder

Similarly, **CharsetEncoder** lets you request error reporting instead of replacing unrepresentable characters.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static byte[] encodeLatin1Strict(String text)
        throws CharacterCodingException {

    var encoder = StandardCharsets.ISO_8859_1.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    ByteBuffer encoded = encoder.encode(CharBuffer.wrap(text));
    byte[] bytes = new byte[encoded.remaining()];
    encoded.get(bytes);

    return bytes;
}
~~~

When passing **"Café"**, Latin-1 can encode it validly. When passing **"Tiếng Việt"** or an emoji, the target charset cannot represent certain characters; the strict encoder reports an error instead of silently losing information.

With UTF-8, every valid Unicode scalar value can be encoded. However, a String containing a lone surrogate does not form a valid UTF-16 sequence and can trigger a **MalformedInputException** in a strict encoder. Thus strict encoding is useful even when the target charset is UTF-8.

If you need to encode large data incrementally, use stateful encode APIs or a Writer with a configured encoder rather than allocating unnecessarily large byte arrays.

## 14. BOM, Byte Order, and Leading Text Markers

A **Byte Order Mark (BOM)** is a marker at the beginning of certain Unicode text representations. In UTF-8, the byte sequence **EF BB BF** corresponds to U+FEFF.

- UTF-8 **needs no BOM** to determine byte order; generally produce UTF-8 files **without BOM**, unless the receiving system requires otherwise.
- Real-world data sources may include a BOM; during ordinary UTF-8 decoding, this marker can appear as the character U+FEFF at the start of the String.
- In UTF-16, a BOM can convey byte-order information. Do not mechanically apply UTF-8 BOM rules to UTF-16LE/UTF-16BE.

Example handling a UTF-8 BOM when the source protocol defines it as a file-start marker:

~~~java
String text = java.nio.file.Files.readString(
    java.nio.file.Path.of("incoming.csv"),
    java.nio.charset.StandardCharsets.UTF_8
);

if (text.startsWith("\uFEFF")) {
    text = text.substring(1);
}
~~~

Remove U+FEFF only when the file contract specifies it as a strippable BOM. Do not automatically strip every U+FEFF appearing anywhere; modifying text indiscriminately can lose data or alter meaning.

When working with CSV and JSON files from multiple sources, document each format's charset, BOM policy, and line endings rather than relying on reader guesswork.

## 15. Transcoding Between Two Charsets

A common task when integrating legacy systems is receiving data encoded in an older charset, decoding it into a Unicode String, and then writing it out as UTF-8.

Example where the source is **confirmed to be ISO-8859-1**:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("legacy-latin1.txt");
Path target = Path.of("converted-utf8.txt");

byte[] legacyBytes = Files.readAllBytes(source);
String text = new String(legacyBytes, StandardCharsets.ISO_8859_1);
Files.writeString(target, text, StandardCharsets.UTF_8);
~~~

~~~text
ISO-8859-1 bytes -> decode ISO-8859-1 -> String -> encode UTF-8 -> UTF-8 bytes
~~~

In this example, the filename indicates the known source encoding. Do not apply ISO-8859-1 to every unreadable file, because single-byte encodings can decode every byte into a character while still producing garbled content.

**Re-labeling bytes directly by changing a charset label does not transcode data.** Transcoding requires decoding with the source charset, then encoding with the target charset. If a file is extremely large, use a Reader with the source charset and a Writer with the target charset to convert incrementally without loading the whole file into RAM.

## 16. Encoding Mismatches and Mojibake

For example, the letter **é** encoded in UTF-8 is two bytes **C3 A9**. If those two bytes are mistakenly decoded as ISO-8859-1, they become the two characters **Ã©** instead of one **é**.

~~~java
import java.nio.charset.StandardCharsets;

byte[] utf8 = "é".getBytes(StandardCharsets.UTF_8);
String wrong = new String(utf8, StandardCharsets.ISO_8859_1);
String correct = new String(utf8, StandardCharsets.UTF_8);

System.out.println(wrong);   // Ã©
System.out.println(correct); // é
~~~

The issue is not that Java "does not support Vietnamese." The issue is that the data was **decoded using the wrong encoding**. To fix it:

1. Determine the encoding from the interface contract, HTTP headers, file metadata, source configuration, or protocol specification.
2. Re-read the **original unconverted bytes**.
3. Decode using the accurate charset.
4. Encode to UTF-8 at the destination boundary if needed.

Avoid fixing mojibake via manual string replacement while the original bytes are still available; that approach easily turns a simple mismatch into irreversible data loss.

## 17. Unicode Normalization Is Not Charset Conversion

Two Strings can display the same character yet contain different code points. For example, **é** can be a single code point U+00E9, or the letter **e** U+0065 combined with an acute accent U+0301.

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false
~~~

Encoding both in UTF-8 still produces **two different byte sequences** because the code point sequences differ. If the system needs normalization for comparison, use **java.text.Normalizer**:

~~~java
import java.text.Normalizer;

String left = Normalizer.normalize(composed, Normalizer.Form.NFC);
String right = Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(left.equals(right)); // true
~~~

**Normalization** and **charset encoding** are two distinct concerns:

- Normalization transforms or standardizes **how Unicode is represented** according to a specific policy.
- Encoding converts **a Unicode String into bytes** according to a charset.

Do not normalize all text blindly. For digital signatures, hashes, identifiers, legal documents, or payloads that must preserve exact bytes, altering normalization can change verification results.

## 18. Text Differs from Binary: When to Use Base64?

Not every **byte[]** is text. PNG images, PDFs, ZIP archives, encrypted data, and compressed data do not necessarily form valid UTF-8 bytes.

If binary data must be placed in a text field where permitted by a protocol, use **Base64** instead of **new String(binary, UTF_8)**:

~~~java
import java.util.Base64;

byte[] binary = {(byte) 0x00, (byte) 0xFF, (byte) 0x80};

String base64 = Base64.getEncoder().encodeToString(binary);
byte[] restored = Base64.getDecoder().decode(base64);

System.out.println(java.util.Arrays.equals(binary, restored)); // true
~~~

Base64 turns bytes into an ASCII character string capable of traveling over text-based channels. It is **not a charset for decoding natural language**, nor is it an encryption or sensitive-data obfuscation mechanism. When a protocol supports transmitting raw bytes directly, Base64 is unnecessary.

## 19. Charsets in HTTP, Databases, and Subprocesses

When systems communicate, determine precisely which layer handles encoding/decoding.

**HTTP and APIs:** Agree on payload charset per protocol specifications and relevant headers. For modern JSON APIs communicating over the network, UTF-8 is typically standard. Do not force every response body into a String before checking response metadata or confirming the payload is actually text.

**Databases:** Prefer drivers and data-access APIs with Unicode support. With JDBC, use parameter binding operations such as **PreparedStatement.setString(...)** instead of manually converting Strings to bytes to insert into text columns when the driver already handles that data type.

**Child processes:** When Java reads stdout from an external command, do not assume the command always outputs UTF-8, especially when tools run across multiple operating systems or locales. Determine the output charset from the process contract and use an appropriate **InputStreamReader(process.getInputStream(), charset)**.

**Terminals:** Printing Unicode strings to **System.out** also depends on standard output encoding and the terminal's font rendering capability. Encoding payloads properly does not guarantee every terminal will display glyphs correctly. When producing machine-readable data, specify UTF-8 explicitly at the output boundary and configure the receiving side accordingly.

## 20. Complete Demo: Round-Trip and Rejecting Malformed UTF-8

The following code is a standalone example using stable APIs on Java 27. Save it as **Utf8RoundTripDemo.java**.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HexFormat;

public class Utf8RoundTripDemo {
    private static String decodeStrict(byte[] bytes)
            throws CharacterCodingException {

        var decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

        return decoder.decode(ByteBuffer.wrap(bytes)).toString();
    }

    public static void main(String[] args) throws Exception {
        String original = "Hello — 😀";
        byte[] encoded = original.getBytes(StandardCharsets.UTF_8);

        System.out.println("Hex: " + HexFormat.of().formatHex(encoded));
        System.out.println("Byte length: " + encoded.length);
        System.out.println("Java 27 encodedLength: "
            + original.encodedLength(StandardCharsets.UTF_8));

        String decoded = decodeStrict(encoded);
        Path target = Path.of("utf8-roundtrip.txt");

        Files.writeString(target, decoded, StandardCharsets.UTF_8);
        String loaded = Files.readString(target, StandardCharsets.UTF_8);

        System.out.println("Round-trip equal: " + original.equals(loaded));

        byte[] invalidUtf8 = {(byte) 0xC3, (byte) 0x28};
        try {
            decodeStrict(invalidUtf8);
            throw new AssertionError("Invalid bytes should fail");
        } catch (CharacterCodingException expected) {
            System.out.println("Invalid UTF-8 detected");
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 Utf8RoundTripDemo.java
java Utf8RoundTripDemo
~~~

Key output lines:

~~~text
Round-trip equal: true
Invalid UTF-8 detected
~~~

The **Java 27 encodedLength** line must equal the **Byte length** value of the same string when encoded as UTF-8; the **Hex** line displays the exact byte sequence. The program creates a **utf8-roundtrip.txt** file in the working directory.

If compiling on a JDK prior to 27, the call to **String.encodedLength** will be invalid; that reflects the version requirement, not an encoding concept error.

## 21. Common Mistakes and Fixes

| Symptom | Common cause | Solution |
|---|---|---|
| Vietnamese letters turn into strange characters | Bytes were decoded with the wrong charset | Identify the source charset and re-decode from original bytes |
| Negative bytes when printing an array | Java byte is a signed numeric type | Display hex or use **value & 0xFF** |
| **String.length()** does not equal byte length | UTF-16 code units differ from UTF-8 bytes | Use **getBytes(UTF_8).length** or **encodedLength(UTF_8)** from Java 27 |
| Corrupted data throws no exception | String constructor uses replacement mode | Use **CharsetDecoder** with **REPORT** |
| Writing ASCII drops diacritics | Target charset cannot represent Vietnamese characters | Use UTF-8 or a strict encoder to detect |
| File has an invisible character at the start | UTF-8 BOM was retained as U+FEFF | Handle BOM according to source contract |
| Reading large files runs out of memory | **readString/readAllBytes** loads entire content | Use BufferedReader and streaming Reader/Writer |
| Characters render wrongly in terminal | Standard output and terminal encodings disagree | Check terminal, stdout, and font configuration |
| JSON/HTTP receives garbled data | Charset not agreed upon at network boundary | Determine encoding from protocol/headers and check payload |
| Converting binary to String loses data | Binary bytes are not UTF-8 text | Keep as bytes or use Base64 per contract |
| Identical-looking text fails equals | Different Unicode normalization forms | Apply Normalizer when comparison policy allows |
| Transcoding still fails after renaming file | Only renamed/relabeled without decoding and encoding | Decode with accurate source charset, then encode with target charset |

## 22. Practice Exercises

**Exercise 1 — Byte counting:** Given a string containing ASCII letters, Vietnamese characters, a currency symbol, and an emoji, print **length()**, **codePointCount(...)**, UTF-8 byte length, and the hex representation of the payload. Explain why the four results can differ.

**Exercise 2 — Strict decoding:** Create a valid **byte[]** from a Vietnamese String, then alter a UTF-8 continuation byte to an invalid value. Compare the results of **new String(bytes, UTF_8)** and **CharsetDecoder** with **REPORT**.

**Exercise 3 — Transcoding with metadata:** Create an ISO-8859-1 file containing a string compatible with that encoding, then convert it to UTF-8 using a Reader and Writer. After conversion, verify that the Unicode content remains equivalent.

**Exercise 4 — UTF-8 BOM:** Create a file starting with the three bytes **EF BB BF** followed by UTF-8 content. Read it into a String, inspect the first character, and write a function that strips the BOM only when permitted by the source protocol.

**Exercise 5 — Java 27 practice:** Write a method that checks whether a payload exceeds a **4 KiB UTF-8** limit using **String.encodedLength(StandardCharsets.UTF_8)**. Compare with allocating a byte array. Note why this counter does not replace a strict encoder when malformed Strings must be rejected.

## 23. Checklist for Designing Text-Processing Applications

- [ ] Every byte ↔ text boundary has an explicitly defined **Charset**.
- [ ] Prefer **UTF-8** for new text data unless a protocol mandates another charset.
- [ ] Use **StandardCharsets.UTF_8** rather than relying implicitly on the default charset.
- [ ] Do not confuse UTF-16 code units, Unicode code points, and byte length.
- [ ] Use **String.encodedLength(Charset)** only when targeting Java 27 or later and appropriate to requirements.
- [ ] Use **CharsetDecoder/CharsetEncoder** with **REPORT** if silent data replacement is unacceptable.
- [ ] Stream large files; cap file/payload sizes when loading in full.
- [ ] Do not guess charsets from content when the source contract can provide accurate metadata.
- [ ] Handle BOM and Unicode normalization according to explicit rules.
- [ ] Do not convert binary bytes to text arbitrarily.
- [ ] Test accented Vietnamese, emojis, empty strings, malformed surrogates, and invalid UTF-8 bytes.
- [ ] Define encodings for logs, terminals, HTTP, and child processes according to real boundaries.

A reliable text-processing system aligns **charsets at data boundaries**, preserves content across byte conversions, and chooses error policies matching business requirements. In Java 27, **StandardCharsets**, **Files**, **Reader/Writer**, **CharsetDecoder/CharsetEncoder**, and **String.encodedLength** provide current tools to achieve this clearly, efficiently, and testably.

## References

- [Java SE 27 — String API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): getBytes(Charset), decoding constructors, encodedLength(Charset) since Java 27.
- [Java SE 27 — Charset API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html): Charset, default charset, and text conversion.
- [Java SE 27 — CharsetDecoder API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html): REPORT/REPLACE/IGNORE and decoding lifecycle.
- [Java SE 27 — CharsetEncoder API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetEncoder.html): error policies during encoding.
- [Java SE 27 — Files API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): readString, writeString, buffered readers and writers.
- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): UTF-8 by default and COMPAT mode.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): rationale and scope of default UTF-8 since JDK 18.
