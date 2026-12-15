# Distinguishing the In-Memory Representation of `String` in Java from the Charset Used at I/O Boundaries

## 1. Objective and Practical Problem

When a Java program reads a CSV file, receives an HTTP payload, writes logs, or exchanges data with another service, there are two completely different questions:

1. **In what form is text handled inside Java?** Within a program, a `String` represents a sequence of Unicode character units according to the Java API contract.
2. **By what rule is text converted to bytes when entering or leaving the program?** At an input/output (I/O) boundary, a `Charset` determines how bytes are decoded into text and how text is encoded into bytes.

Java 18 made **UTF-8 the default charset** via **JEP 400**, reducing dependence on the operating system and locale. However, this change **does not turn `String` into “a UTF-8 byte array”** and **does not guarantee that every byte received from outside is actually UTF-8**.

This lesson belongs to the **UTF-8 by Default** chapter of the `JAVA_VERSION_JAVA18` module and focuses on API contracts that remain valid on modern JDKs. After this lesson, you will be able to identify where to specify a charset explicitly, read byte–text conversion diagrams, and verify encoding bugs in real programs.

## 2. Mental Model: Text Inside the Application and Bytes Outside

```mermaid
flowchart LR
    A["File / HTTP / socket<br/>Byte sequence"] -->|"decode with Charset"| B["Java String<br/>UTF-16 code unit sequence per API"]
    B -->|"encode with Charset"| C["File / HTTP / socket<br/>Byte sequence"]
```

- **Decode:** `byte[]` → `String`. You must know the encoding used by the sender.
- **Encode:** `String` → `byte[]`. You must choose the encoding expected by the receiver.
- **Charset:** a bidirectional mapping between byte sequences and character sequences. Common options: `StandardCharsets.UTF_8`, `StandardCharsets.ISO_8859_1`, `StandardCharsets.UTF_16LE`, etc.
- **Data contract:** the encoding specification of a file, HTTP payload, message queue, or protocol. This contract takes precedence over the host machine's default charset.

Example with the text `"Cà 🙂"`:

| Perspective | Result | Meaning |
| --- | --- | --- |
| `String s = "Cà 🙂";` | Text value in the program | Does not attach a “UTF-8” or “ISO-8859-1” label to the `String` object. |
| `s.length()` | `5` | Number of **UTF-16 code units**: `C`, `à`, space, and two code units for `🙂`. |
| `s.codePointCount(0, s.length())` | `4` | Number of Unicode code points in this string. |
| `s.getBytes(UTF_8).length` | `8` | Number of **UTF-8 bytes** when exporting data. |
| `s.getBytes(UTF_8)` in hex | `43 C3 A0 20 F0 9F 99 82` | Specific byte representation when using UTF-8. |

**Do not infer byte count from `String.length()`.** Byte count depends on the charset. In UTF-8, ASCII typically takes one byte, Vietnamese accented letters usually require more than one byte, and an emoji like `🙂` requires four bytes.

## 3. `String` Has UTF-16 Semantics, Yet Is a Text Object

### 3.1. API Contract to Understand Correctly

`java.lang.String` is an **immutable** sequence of characters. Per the Java API, `String` represents data as a **sequence of UTF-16 code units**; Unicode characters outside the Basic Multilingual Plane (BMP) are represented by a *surrogate pair*, occupying two `char` positions.

This is reflected in its methods:

- `length()` returns the number of **UTF-16 code units**, not bytes or visible characters on screen.
- `charAt(index)` returns a `char`, meaning **a 16-bit code unit**.
- `substring(begin, end)` and many other indices operate on code unit positions.
- `codePoints()` and `codePointAt(index)` support working with Unicode code points.

```java
String text = "Cà 🙂";

System.out.println(text.length()); // 5 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 4 code points

String emoji = "🙂";
System.out.println(emoji.length()); // 2
System.out.println(Character.isSurrogate(emoji.charAt(0))); // true
System.out.printf("U+%X%n", emoji.codePointAt(0)); // U+1F642
```

The UTF-16 semantics of `String` **do not promise how the JVM stores the object in RAM**. Modern JVMs may optimize internal representation, such as using *compact strings* with different storage formats. That is an implementation detail; programs must not depend on internal byte layout or attempt to use reflection to extract internal bytes from `String` for data exchange.

### 3.2. `char` Is Not Synonymous with a Visible Character

`"🙂"` is one Unicode code point but occupies two `char`s. The precomposed letter `"ắ"` has one code point, while the same letter written as `"a\u0306\u0301"` consists of three code points. An emoji joined with a ZWJ character can also contain multiple code points while usually being viewed by users as a single character.

These differences relate to character counting, string slicing, and text editing. They are **not a charset issue**: whether you choose UTF-8 or UTF-16LE when writing a file, the rules for `String.length()` remain unchanged.

### 3.3. `String` Does Not Remember the Bytes Used to Create It

Two different sources can produce the same `String` value:

```java
import java.nio.charset.StandardCharsets;

String a = new String(
        new byte[] {0x43, (byte) 0xC3, (byte) 0xA0},
        StandardCharsets.UTF_8); // "Cà"

String b = new String(
        new byte[] {0x43, (byte) 0xE0},
        StandardCharsets.ISO_8859_1); // "Cà"

System.out.println(a.equals(b)); // true
```

Once decoded successfully, both are `"Cà"`. The `String` object retains no information about whether it was “read from UTF-8” or “read from ISO-8859-1.” To write it out in a particular encoding, **you must choose the encoding when exporting the data**.

Conversely, two identical byte sequences can yield two different `String`s when different charsets are applied. Thus, **you cannot reliably guess the right charset from byte contents alone in every case**.

## 4. Where Does `Charset` Take Effect?

`Charset` represents the mapping between **UTF-16 code units** and **bytes**. Java provides standard charsets through the `java.nio.charset.StandardCharsets` class.

| API | Conversion direction | Charset used |
| --- | --- | --- |
| `text.getBytes(StandardCharsets.UTF_8)` | `String` → `byte[]` | Explicit UTF-8 |
| `new String(bytes, StandardCharsets.UTF_8)` | `byte[]` → `String` | Explicit UTF-8 |
| `text.getBytes()` | `String` → `byte[]` | `Charset.defaultCharset()` |
| `new String(bytes)` | `byte[]` → `String` | `Charset.defaultCharset()` |
| `new InputStreamReader(input, UTF_8)` | Byte stream → character stream | Explicit UTF-8 |
| `new OutputStreamWriter(output, UTF_8)` | Character stream → byte stream | Explicit UTF-8 |
| `Files.readString(path, UTF_8)` | File bytes → `String` | Explicit UTF-8 |
| `Files.writeString(path, text, UTF_8)` | `String` → file bytes | Explicit UTF-8 |
| `Files.readString(path)`, `Files.writeString(path, text)` | Read/write file bytes | **UTF-8 by API contract**, independent of the default charset |
| `new FileReader(file)`, `new FileWriter(file)` | File byte ↔ character stream | Default charset if using a constructor without a charset |

**Distinction to remember:** some APIs *use the default charset*, some *have always fixed UTF-8*, and some *require the caller to specify a charset*. Do not assume that every text read/write operation in Java depends on JEP 400.

### 4.1. Encoding and Decoding Must Match

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

String source = "Cà 🙂";
byte[] utf8 = source.getBytes(StandardCharsets.UTF_8);
String restored = new String(utf8, StandardCharsets.UTF_8);

System.out.println(HexFormat.of().withUpperCase().formatHex(utf8));
// 43C3A020F09F9982
System.out.println(source.equals(restored)); // true
```

If the sender produces bytes in UTF-8, the receiver must decode them using UTF-8 per the data contract. Decoding with the wrong charset can cause corrupted characters or data loss. In the reverse direction, calling `getBytes(...)` creates a **new byte array**; it does not mutate the contents of `source`.

### 4.2. Why Does `new String(bytes)` Require Caution?

`new String(bytes)` **does not automatically detect the charset of the bytes**. It simply applies the JVM's default charset. If the actual bytes are ISO-8859-1, defaulting to UTF-8 can corrupt the data:

```java
import java.nio.charset.StandardCharsets;

byte[] latin1 = {0x43, (byte) 0xE0}; // "Cà" in ISO-8859-1

String correct = new String(latin1, StandardCharsets.ISO_8859_1);
String wrong = new String(latin1, StandardCharsets.UTF_8);

System.out.println(correct);              // Cà
System.out.println(correct.equals(wrong)); // false
```

In UTF-8, the standalone byte `E0` is not a complete UTF-8 sequence, so the `String(byte[], Charset)` constructor handles it via its **malformed-input replacement mechanism**. The value of `wrong` is no longer the original string.

**Practical rule:** the charset must be determined by the **file format, protocol configuration, or trusted metadata**; do not pick it simply because the current machine uses that charset.

## 5. JEP 400 Affects the Default Charset, Not `String`

**JEP 400: UTF-8 by Default** was implemented in **JDK 18** and continues to apply on modern JDKs. In standard startup configurations, `Charset.defaultCharset()` consistently returns `UTF-8` across operating systems.

Before JDK 18, the default charset was often influenced by the runtime environment. Consequently, calls such as `String#getBytes()` and `new String(byte[])` could produce different results between a developer machine and a server. Since JDK 18, they typically use UTF-8 thanks to the standardized default charset.

However, JEP 400 **does not**:

- Change the meaning of `String`, `char`, or `String.length()`.
- Automatically convert existing legacy files to UTF-8.
- Make programs outside Java automatically understand UTF-8.
- Cause all APIs to use the default charset; APIs with fixed UTF-8 keep their own contracts.
- Guarantee that terminal encodings, `System.in`, `System.out`, and `System.err` match the JVM's default charset.

### 5.1. Supported Startup Configurations

When testing the impact on legacy code, JDK 18+ officially supports two values for the `file.encoding` startup property:

```bash
java -Dfile.encoding=UTF-8 MyApplication
java -Dfile.encoding=COMPAT MyApplication
```

- `UTF-8`: sets the default charset to UTF-8.
- `COMPAT`: selects the environment-dependent charset using the pre-JDK 18 compatibility mechanism, useful when investigating applications that originally relied on the host encoding.

Other values of `file.encoding` are **not supported configurations under the JEP 400 specification**. Calling `System.setProperty("file.encoding", "...")` after the JVM is already running is **not a supported way to change the default charset** for APIs.

You can print the values during inspection:

```java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset());
System.out.println(System.getProperty("file.encoding"));
System.out.println(System.getProperty("native.encoding"));
```

`native.encoding` reports the host environment's charset and may differ from UTF-8. Do not treat it as a data-exchange standard between systems.

### 5.2. Standard Streams Are a Notable Exception

`System.in`, `System.out`, and `System.err` are typically tied to the console or runtime environment encoding. They may use settings such as `stdin.encoding`, `stdout.encoding`, and `stderr.encoding` that differ from `Charset.defaultCharset()`.

For example, `System.out.println("Cà 🙂")` receives a valid `String`, yet the terminal may display it incorrectly due to charset or font issues. Do not use console display output as the sole proof of the actual UTF-8 bytes written to a file or sent over the network.

More importantly, calling `new InputStreamReader(System.in, StandardCharsets.UTF_8)` is **only right** when the input source truly sends UTF-8. For a terminal using a different encoding, apply the source's encoding, or rely on the console API when appropriate for the application.

## 6. Java 18+ Example: Verifying from `String` to File and Back

The standalone program below checks three layers of data:

1. The `String` value and number of UTF-16 code units.
2. The bytes after UTF-8 encoding.
3. The bytes in the file and the content after UTF-8 decoding.

Save the source as `StringCharsetBoundaryDemo.java` in UTF-8:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HexFormat;

public class StringCharsetBoundaryDemo {
    public static void main(String[] args) throws Exception {
        String message = "Cà 🙂";
        byte[] utf8 = message.getBytes(StandardCharsets.UTF_8);

        System.out.println("Default charset: " + Charset.defaultCharset());
        System.out.println("UTF-16 units: " + message.length());
        System.out.println("Unicode code points: "
                + message.codePointCount(0, message.length()));
        System.out.println("UTF-8 bytes: " + utf8.length);
        System.out.println("UTF-8 hex: "
                + HexFormat.of().withUpperCase().formatHex(utf8));

        Path file = Path.of("message-utf8.txt");
        Files.writeString(file, message, StandardCharsets.UTF_8);

        byte[] diskBytes = Files.readAllBytes(file);
        String readBack = Files.readString(file, StandardCharsets.UTF_8);

        System.out.println("File size: " + Files.size(file));
        System.out.println("Bytes preserved: "
                + java.util.Arrays.equals(utf8, diskBytes));
        System.out.println("Text preserved: " + message.equals(readBack));
    }
}
```

Compile and run on JDK 18+:

```bash
javac -encoding UTF-8 StringCharsetBoundaryDemo.java
java StringCharsetBoundaryDemo
```

Expected output in a normal default configuration:

```text
Default charset: UTF-8
UTF-16 units: 5
Unicode code points: 4
UTF-8 bytes: 8
UTF-8 hex: 43C3A020F09F9982
File size: 8
Bytes preserved: true
Text preserved: true
```

The file `message-utf8.txt` is eight bytes long and **does not automatically append a newline**. The `String` length remains five UTF-16 code units. Even when tested on a JDK launched with `-Dfile.encoding=COMPAT`, the file operations in this example still use UTF-8 because the charset is passed explicitly.

**Pay attention to the two checks:**

- `Bytes preserved` compares the originally encoded byte sequence against the bytes in the file. This verifies the I/O operation.
- `Text preserved` compares the text value before encoding and after decoding. This verifies the Unicode data.

These two checks answer two different questions; use both when verifying a text storage protocol.

## 7. Reading and Writing Streams Properly

For large data or network connections, you usually do not want to load an entire file into a `byte[]`. Java provides **readers/writers** as bridges between bytes and characters.

```mermaid
flowchart LR
    subgraph IN["Read"]
      A["InputStream<br/>byte"] --> B["InputStreamReader<br/>decode: UTF-8"]
      B --> C["Reader / BufferedReader<br/>char"]
    end
    subgraph OUT["Write"]
      D["Writer<br/>char"] --> E["OutputStreamWriter<br/>encode: UTF-8"]
      E --> F["OutputStream<br/>byte"]
    end
```

Concrete example:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("input-utf8.txt");
Path target = Path.of("output-utf8.txt");

try (var input = Files.newInputStream(source);
     var reader = new BufferedReader(
             new InputStreamReader(input, StandardCharsets.UTF_8));
     var output = Files.newOutputStream(target);
     var writer = new BufferedWriter(
             new OutputStreamWriter(output, StandardCharsets.UTF_8))) {

    String line;
    while ((line = reader.readLine()) != null) {
        writer.write(line);
        writer.newLine();
    }
}
```

`InputStreamReader` determines how **input bytes** become `char`s; `OutputStreamWriter` determines how **output `char`s** become bytes. The pattern above illustrates line-by-line conversion; it **can normalize line endings** because `readLine()` strips line terminators while `newLine()` uses the system's line separator. Therefore, **this is not an exact byte-for-byte copy** and is unsuitable if you must preserve the original file identically.

When simply working with UTF-8 text files, a more concise API is usually:

```java
try (var reader = Files.newBufferedReader(source, StandardCharsets.UTF_8);
     var writer = Files.newBufferedWriter(target, StandardCharsets.UTF_8)) {
    // Process text line by line or in small chunks.
}
```

For **binary** data such as images, ZIPs, or PDFs, use `InputStream` / `OutputStream` or `Files.copy` at the byte level. Never pass binary data through a `String` because decoding it as characters can lose information.

## 8. When the Charset Is Wrong or Bytes Are Invalid

At least three error categories must be distinguished:

| Symptom | Typical cause | How to handle |
| --- | --- | --- |
| `cafÃ©` instead of `café` | UTF-8 bytes decoded as ISO-8859-1 or a similar charset | Identify the **original** charset and re-decode from the untouched bytes |
| Replacement character `�` | Bytes invalid for the chosen charset; decoding allowed replacement | Read with the right charset or use a decoder configured to report errors |
| `?` after writing | Target charset cannot represent the character; the encoder replaced it | Use UTF-8 if the protocol supports it, or configure the encoder to report errors |

### 8.1. Example Where Misdecoding Still Looks Like Valid Output

```java
import java.nio.charset.StandardCharsets;

byte[] bytes = "café".getBytes(StandardCharsets.UTF_8);

System.out.println(new String(bytes, StandardCharsets.UTF_8));
// café

System.out.println(new String(bytes, StandardCharsets.ISO_8859_1));
// cafÃ©
```

In this example, ISO-8859-1 maps every byte to a code point, so the program **raises no error**. Yet the data is semantically wrong. This is why checking “decoding did not throw an exception” is not enough to prove the charset is correct.

### 8.2. Strict Decoder for Data That Must Be Valid

The `new String(bytes, Charset)` constructor **replaces** malformed bytes with the charset's default replacement string. If the data contract mandates valid UTF-8, you can use a `CharsetDecoder` with `CodingErrorAction.REPORT` to catch errors.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

byte[] invalidUtf8 = {(byte) 0xC3, (byte) 0x28};

String withReplacement =
        new String(invalidUtf8, StandardCharsets.UTF_8);
System.out.println(withReplacement); // �(

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    decoder.decode(ByteBuffer.wrap(invalidUtf8));
    throw new AssertionError("Should have detected invalid UTF-8 bytes");
} catch (CharacterCodingException expected) {
    System.out.println("Invalid UTF-8 data detected");
}
```

The byte pair `C3 28` is not a valid UTF-8 sequence: `C3` starts a two-byte character, but `28` is not a continuation byte. `CharsetDecoder` prevents **silently accepting corrupted data**.

By API contract, `Files.readString(path, UTF_8)` can also throw an I/O error upon encountering malformed or unmappable bytes. Error-reporting and replacement policies can vary across APIs: always verify the contract of the specific overload you use rather than assuming identical behavior just because they share the same charset.

### 8.3. Encoding into a Charset That Cannot Represent the Character

For instance, ISO-8859-1 does not contain the `🙂` emoji. Calling:

```java
byte[] latin1 = "🙂".getBytes(StandardCharsets.ISO_8859_1);
```

`String#getBytes(Charset)` **replaces unmappable characters** with the charset's replacement byte(s); the written bytes no longer preserve the emoji. If data loss is unacceptable, use `CharsetEncoder` with `CodingErrorAction.REPORT`, analogous to `CharsetDecoder`, to detect failures early.

Be careful to distinguish: wrongly decoded bytes, invalid bytes, and characters unrepresentable in the target charset are three different scenarios, even though all three superficially look like “garbled text.”

## 9. HTTP, JSON, Database, and File Boundaries

In real applications, **each boundary can have its own encoding contract**:

### 9.1. HTTP and JSON Payloads

When an application builds a JSON payload as a `String`, it must be encoded into bytes according to the protocol and receiver expectations. For JSON exchanged outside closed ecosystems, UTF-8 is the standard choice and aligns with IETF specifications for JSON on the wire.

Example of creating a UTF-8 body with `java.net.http.HttpClient`:

```java
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

String json = "{\"message\":\"Cà 🙂\"}";

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8);
// BodyPublisher is responsible for converting the String into UTF-8 bytes.
```

When manually decoding a returned response body, rely on the response format and metadata. Simply having `String json` in code does not mean the HTTP bytes are automatically UTF-8: the **body-building API and selected charset** determine that.

### 9.2. Text Files

A file contains only bytes. Extensions like `.txt`, `.csv`, or `.log` **do not guarantee** an encoding. When a program writes files for exchange, declare the charset in the specification and use an explicit API:

```java
Files.writeString(path, content, StandardCharsets.UTF_8);
String value = Files.readString(path, StandardCharsets.UTF_8);
```

When importing files produced by legacy software in another encoding, read them using the source encoding before rewriting in UTF-8. Upgrading the JDK or changing the default charset **does not automatically transcode** existing files.

### 9.3. Databases and JDBC

JDBC APIs can read and write character columns via `String`, while the driver, connection protocol, and DB column definition/collation govern conversion and storage outside the application. **Do not manually convert every `String` into UTF-8 bytes before sending** if the JDBC driver already provides `setString` / `getString` by contract.

Example:

```java
// Within an existing PreparedStatement and ResultSet:
statement.setString(1, "Cà 🙂");
String text = resultSet.getString("note");
```

If results are corrupted, inspect the database configuration, driver, column type, collation, and original data. The JVM's `Charset.defaultCharset()` is not a blanket fix for every Unicode issue at the DB layer.

### 9.4. Binary Payloads, Base64 Encoding, and Hash Functions

Base64 only converts **bytes into ASCII text representing those bytes**; it does not define the encoding of the original `String`. To hash a string per a protocol, you must specify which bytes are being hashed:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

String token = "Cà 🙂";
byte[] payload = token.getBytes(StandardCharsets.UTF_8);
byte[] sha256 = MessageDigest.getInstance("SHA-256").digest(payload);
```

If two systems hash the same “visible string” but encode it into different bytes, the resulting hashes can differ. Likewise, Unicode normalization (NFC/NFD) is a rule about **the text's code point sequence** and cannot replace charset rules at I/O.

## 10. Choosing the Right API for Each Goal

| Goal | Recommended approach | Why |
| --- | --- | --- |
| Write small UTF-8 text content | `Files.writeString(path, text, UTF_8)` | Explicit encoding and simple |
| Read small UTF-8 text content | `Files.readString(path, UTF_8)` | Decoding with a UTF-8 contract |
| Stream large UTF-8 text | `Files.newBufferedReader(path, UTF_8)` / `newBufferedWriter` | Avoids holding the entire text in RAM |
| Convert a text payload to bytes | `text.getBytes(UTF_8)` | Precisely defined output |
| Create text from bytes known to be UTF-8 | `new String(bytes, UTF_8)` | Environment-independent |
| Strictly reject malformed UTF-8 bytes | `UTF_8.newDecoder()` + `REPORT` | Detects corrupted data |
| Copy binary files | `Files.copy(...)` or byte streams | Avoids any transcoding |
| Assess JDK 18+ upgrade risks | Check `Charset.defaultCharset()` and test `COMPAT` | Identifies calls relying on the default charset |

`UTF_8` in the table assumes `StandardCharsets.UTF_8` has been imported.

### Design Mistakes to Avoid

1. **Assuming a `String` has a “UTF-8 encoding” upon creation:** `String` is a text value; byte encoding happens at boundaries.
2. **Using `new String(bytes)` to guess an encoding:** that constructor simply uses the default charset.
3. **Using `String.length()` to limit the byte size of an HTTP body:** you must measure or limit bytes in the chosen charset.
4. **Treating binary data as text:** passing it through `String` can lose bytes.
5. **Treating a successful write as proof of zero character loss:** some encoders replace unrepresentable characters.
6. **Using `-Dfile.encoding=COMPAT` to avoid explicit file contracts:** that flag is for compatibility diagnostics, while applications should specify charsets at I/O sites.

## 11. Self-Check Exercises

**Exercise 1 — Double Encoding.** Two `String` variables contain the same `"Cà"`. One was created from UTF-8, the other from ISO-8859-1. When calling `getBytes(StandardCharsets.UTF_8)` on each, will the results be identical?

**Answer:** Yes, if the two `String` values are truly equal. `getBytes(UTF_8)` encodes the **current text value**; it neither knows nor depends on the charset originally used to construct the object.

**Exercise 2 — Unit Counts.** `String value = "Cà 🙂";`. What is `value.length()`? What is `getBytes(UTF_8).length`?

**Answer:** `5` UTF-16 code units and `8` UTF-8 bytes. The code point count is `4`. Do not use `length()` as the byte length in network messages.

**Exercise 3 — Upgrading the JDK.** A service receives an old file containing bytes `43 E0` (the string `"Cà"` in ISO-8859-1), but calls `new String(Files.readAllBytes(file))`. On JDK 18+ with UTF-8 by default, what can happen?

**Answer:** The file is decoded using the default UTF-8; the standalone `E0` byte is invalid, so the string may receive replacement characters and corrupt the data. Fix it by confirming the source charset and using `new String(bytes, StandardCharsets.ISO_8859_1)` or `Files.readString(file, StandardCharsets.ISO_8859_1)`.

**Exercise 4 — Line Reading vs. Exact Byte Copy.** Can `BufferedReader.readLine()` followed by `BufferedWriter.newLine()` guarantee that the output file matches the input file byte-for-byte?

**Answer:** No. Line-based reading strips original line endings and writes the system's line separator instead; additionally, a decode/encode step occurs. If an exact byte copy is required, use a byte-oriented API such as `Files.copy`.

**Exercise 5 — Decoder.** An API receiving JSON must reject invalid UTF-8 payloads instead of silently replacing them with `�`. Which API should be used when managing byte decoding manually?

**Answer:** `CharsetDecoder` with `CodingErrorAction.REPORT` for malformed input and unmappable characters, catching `CharacterCodingException` and returning an appropriate error response. You must still validate the remaining JSON format rules after decoding.

## 12. Key Takeaways

**`String` is text inside Java; `Charset` is the rule for converting text to bytes and bytes to text.** Java 18 standardized UTF-8 as the default charset for APIs relying on the default charset, making I/O behavior more consistent. On modern JDKs, the reliable practice is to **use `StandardCharsets.UTF_8` explicitly at boundaries** when the format specifies UTF-8, validate input data, and configure error reporting when information loss is unacceptable.

When encountering garbled Vietnamese text or emojis, trace the path **source bytes → decoding charset → `String` → encoding charset → destination bytes**. Identifying the faulty boundary is far more valuable than altering JVM-wide settings.

### Official References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [Oracle Java SE 27 — `java.lang.String`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html).
- [Oracle Java SE 27 — `Charset`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html).
- [Oracle Java SE 27 — `CharsetDecoder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html).
- [Oracle Java SE 27 — `Files`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html).
- [Oracle Java SE 27 — Migration Guide: Default Charset](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).
