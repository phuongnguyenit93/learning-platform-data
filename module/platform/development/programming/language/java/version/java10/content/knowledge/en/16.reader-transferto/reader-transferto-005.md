# Responsibility for Choosing Encoding at Outer Read/Write Layers When Using `Reader.transferTo`

*Parent topic: `Reader.transferTo` — Java 10 onward. This article distinguishes byte streams, character streams, and where `Charset` is chosen; it relies solely on principles and APIs still suitable for modern Java. Complete programs run on JDK 17 or higher.*

## 1. The Most Important Point

`Reader.transferTo(Writer)` **transfers characters already read by a `Reader` into a `Writer`**, in the order read. This method **has no charset parameter** and **does not decide on its own whether to use UTF-8, ISO-8859-1, UTF-16, or another encoding**.

Encoding or decoding occurs at the **boundary between bytes and characters**:

- **Read side:** bytes from a file, network, or `InputStream` must be **decoded** into characters via `InputStreamReader`, `Files.newBufferedReader`, or a reader configured with a known charset.
- **In the middle:** `Reader.transferTo(Writer)` reads and writes **`char`s**, without handling bytes directly.
- **Write side:** when the destination is a file or `OutputStream`, `OutputStreamWriter` or `Files.newBufferedWriter` **encodes** characters into bytes using the chosen charset.
- If the destination is a `StringWriter`, data goes only into an in-memory character buffer; **there is no byte-encoding step at that destination**.

Diagram:

```text
Input bytes                Java characters              Output bytes
[file, InputStream]        [Reader / Writer]            [file, OutputStream]
       |                         |                              ^
       |   decode with           |  Reader.transferTo(Writer)   | encode with
       +--> InputStreamReader -->+------------------------------+--> OutputStreamWriter
            + Charset                                         + Charset

           Choose charset at outer wrappers, NOT in transferTo
```

Java 17+ example:

```java
// Illustrative snippet; input and output are existing InputStream/OutputStream:
try (var reader = new java.io.InputStreamReader(
             input, java.nio.charset.StandardCharsets.UTF_8);
     var writer = new java.io.OutputStreamWriter(
             output, java.nio.charset.StandardCharsets.UTF_8)) {
    long charactersTransferred = reader.transferTo(writer);
    // charactersTransferred is the number of char units transferred, not bytes.
}
```

Here `StandardCharsets.UTF_8` is specified **twice at the two boundaries**: decoding input and encoding output. It is not because `transferTo` needs to know UTF-8; it has no awareness of which charset is in use.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Read the signature `long Reader.transferTo(Writer out) throws IOException` accurately.
2. Identify which layer is responsible for **bytes → chars** and which is responsible for **chars → bytes**.
3. Choose `StandardCharsets.UTF_8` explicitly when the file/protocol contract requires UTF-8, or pick another charset **only when the source/destination truly has that encoding contract**.
4. Distinguish **`char` unit count**, **Unicode code point count**, and **byte count**; avoid using the return value to infer file size.
5. Understand that `transferTo` does not auto-close or flush every layer; use `try-with-resources` properly.
6. Avoid errors from reading with the wrong encoding, writing to a charset that cannot represent characters, mishandling malformed input bytes, and misunderstandings about default charset.
7. Write code that preserves text content across two different encodings; distinguish that from **byte-exact file copying**.
8. Test data containing Vietnamese diacritics, emojis, empty files, newlines, malformed bytes, and real I/O paths.

## 3. What Contract Does `Reader.transferTo` Have?

Java API signature:

```java
public long transferTo(Writer out) throws IOException
```

*This signature is for API reference only; it is not a standalone method declaration to place outside a class.*

The `Reader.transferTo` method was added in **Java 10** and continues to be used in modern Java. It reads remaining characters from the Reader, writes them to the Writer in the order read, returns a `long` as the **number of characters transferred**, and leaves the Reader at end of stream (EOF) upon success.

| Aspect | Contract to remember |
| --- | --- |
| Input | Open `Reader`, at its current read position |
| Output | A non-`null` `Writer` |
| Transfers what? | Characters/`char` units of a text stream |
| Has a `Charset` parameter? | **No** |
| Return value | `long`, number of characters transferred, **not bytes** |
| Ordering | Preserves order of characters read |
| Reader position on completion | At the end of the remaining data |
| Auto-closes Reader/Writer? | **No** |
| Guarantees flushing every Writer? | **Must not be assumed**; control via `flush`/`close` |
| On read/write error | `IOException`, may have transferred partially |
| If `out == null` | `NullPointerException` |

`transferTo` does not need to know whether the Reader is a `StringReader`, `BufferedReader`, or `InputStreamReader`. Nor does it need to know whether the Writer is a `StringWriter`, `BufferedWriter`, or `OutputStreamWriter`. **The concrete class and how it was constructed** determine whether conversion between bytes and characters occurs.

### 3.1. `transferTo` does not guarantee byte-identical file copying

Text may be preserved at the character level while **output bytes differ from input bytes** if charsets differ, if normalization/transformation exists outside `transferTo`, or if data representation rules differ.

Conversely, if you want a **byte-identical copy** (such as images, ZIPs, binary data, or text that must preserve every byte), use a byte-oriented API like `InputStream.transferTo(OutputStream)` or `Files.copy`, rather than decoding and re-encoding through Reader/Writer.

## 4. `Reader` and `Writer` Operate at the Character Layer

Java distinguishes:

| API group | Primary working unit | Aware of charset? |
| --- | --- | --- |
| `InputStream` / `OutputStream` | Byte | Does not convert bytes to text automatically |
| `Reader` / `Writer` | `char` character | Abstract classes themselves define no charset |
| `InputStreamReader` | Bytes → characters | Takes `Charset` / `CharsetDecoder` at construction |
| `OutputStreamWriter` | Characters → bytes | Takes `Charset` / `CharsetEncoder` at construction |
| `Files.newBufferedReader(path, cs)` | Reads characters from file | Charset is explicitly specified |
| `Files.newBufferedWriter(path, cs)` | Writes characters to file | Charset is explicitly specified |
| `StringReader` / `StringWriter` | In-memory character strings | No byte encoding/decoding |
| `BufferedReader` / `BufferedWriter` | Character buffering | Does not change the charset of the wrapped layer |

When you write:

```java
var reader = new java.io.InputStreamReader(
        inputStream,
        java.nio.charset.StandardCharsets.UTF_8);
```

`InputStreamReader` decodes **bytes** from `inputStream` as UTF-8. Thereafter `reader.read(...)` returns decoded `char` units. A `BufferedReader` wrapping the reader only makes character reading efficient or adds convenience APIs; it does not inspect or change the encoding.

Similarly:

```java
var writer = new java.io.OutputStreamWriter(
        outputStream,
        java.nio.charset.StandardCharsets.UTF_8);
```

`OutputStreamWriter` accepts `char` units and encodes them as UTF-8 when writing to `outputStream`. A `BufferedWriter` wrapping the writer holds characters in a buffer without choosing a new encoding.

**Rule:** Encoding errors must be handled where bytes meet characters, **not** by imagining extra parameters on `transferTo`.

## 5. Example 1 — UTF-8 at Both Ends

Create file **`CharsetBoundaryDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class CharsetBoundaryDemo {
    public static void main(String[] args) throws Exception {
        // Represent "Café 🌱" with Unicode escapes so source code is ASCII.
        var text = "Caf\u00e9 \uD83C\uDF31";
        var inputBytes = text.getBytes(StandardCharsets.UTF_8);
        var destination = new ByteArrayOutputStream();

        long characters;
        try (var reader = new InputStreamReader(
                     new ByteArrayInputStream(inputBytes),
                     StandardCharsets.UTF_8);
             var writer = new OutputStreamWriter(
                     destination,
                     StandardCharsets.UTF_8)) {
            characters = reader.transferTo(writer);
        }

        var outputBytes = destination.toByteArray();

        System.out.println("sameText="
                + text.equals(new String(outputBytes,
                        StandardCharsets.UTF_8)));
        System.out.println("chars=" + characters);
        System.out.println("codePoints="
                + text.codePointCount(0, text.length()));
        System.out.println("inputBytes=" + inputBytes.length);
        System.out.println("outputBytes=" + outputBytes.length);
        System.out.println("sameBytes="
                + Arrays.equals(inputBytes, outputBytes));
    }
}
```

Compile and run:

```bash
javac --release 17 CharsetBoundaryDemo.java
java CharsetBoundaryDemo
```

Exact stdout:

```text
sameText=true
chars=7
codePoints=6
inputBytes=10
outputBytes=10
sameBytes=true
```

Explanation:

1. `text` contains the characters representing `Café 🌱`; `\u00e9` produces `é`, and the pair `\uD83C\uDF31` represents the emoji `🌱` as a UTF-16 surrogate pair.
2. This string has **7 UTF-16 `char` units**, **6 Unicode code points**, yet when encoded as UTF-8 uses **10 bytes**.
3. The Reader decodes 10 UTF-8 bytes into 7 `char` units; `transferTo` returns `7`, not `10`.
4. The Writer encodes the character units back to UTF-8 so output has 10 bytes, matching the input byte sequence in this example.
5. `sameText=true` confirms character content is right. `sameBytes=true` holds only because both ends use the same encoding and no other transformations occur in the example.

**Do not equate `transferTo`'s return value with `String.codePointCount` or `byte[].length`.** These concepts can yield three different numbers when text contains non-BMP characters, Vietnamese diacritics, or multi-byte encodings.

### 5.1. Why close the Writer before retrieving bytes?

In the code, `try-with-resources` closes `writer` before reading `destination.toByteArray()`. `OutputStreamWriter` can hold bytes waiting to be written in an encoding buffer; closing or flushing the Writer according to its proper lifecycle pushes data down into the byte stream before checking the result.

Do not mistakenly assume `reader.transferTo(writer)` itself always calls `writer.flush()`. The `transferTo` API does not promise to close Reader/Writer; the application must manage write completion.

## 6. The Right Charset on the Read Side Matters First

Suppose source bytes are genuinely UTF-8, yet are mistakenly decoded as ISO-8859-1:

```java
var utf8 = "Caf\u00e9".getBytes(
        java.nio.charset.StandardCharsets.UTF_8);

// Wrong if the source contract is UTF-8:
var wrongReader = new java.io.InputStreamReader(
        new java.io.ByteArrayInputStream(utf8),
        java.nio.charset.StandardCharsets.ISO_8859_1);
```

`wrongReader` receives the bytes and produces **wrong characters** (mojibake). `transferTo` merely copies those wrong characters to the Writer; it **cannot deduce** that the user meant to decode them as UTF-8. Writing out as UTF-8 after decoding wrongly will encode a corrupted string into valid UTF-8 bytes — the original data remains semantically wrong.

Points to remember:

- Choose the read charset based on the **contract of the input bytes**: file format spec, HTTP `Content-Type`/charset when appropriate, exchange configuration, or verified metadata.
- Do not guess charset by "still looks readable" on a few ASCII samples. Many encodings share bytes for basic ASCII letters while differing on accented characters.
- A string decoded incorrectly is not automatically "cured" merely by choosing UTF-8 for the Writer.
- If data comes from a third party that does not declare its encoding, an explicit detection/validation policy is required. `Reader.transferTo` **is not a charset detection API**.

**Do not recommend defaulting to ISO-8859-1 or locale-dependent encodings for all data.** UTF-8 is the common choice for modern text data when the source/destination contract is indeed UTF-8; for historical data or protocols with another charset, choose the exact specified charset.

## 7. The Charset on the Write Side Must Also Be Intentional

Even if the Reader decoded correctly, the Writer can lose data if the destination encoding cannot represent certain characters. For example, ISO-8859-1 cannot represent the emoji `🌱`. Under default encoder settings, some classes may substitute a replacement character for unrepresentable data; this must not be treated as lossless conversion.

Two cases:

```java
// Read UTF-8 data and write out as UTF-8 (correct if destination requires UTF-8):
var safeWriter = new java.io.OutputStreamWriter(
        output,
        java.nio.charset.StandardCharsets.UTF_8);

// Use only when destination genuinely requires ISO-8859-1:
var latin1Writer = new java.io.OutputStreamWriter(
        output,
        java.nio.charset.StandardCharsets.ISO_8859_1);
```

The lines above are separate illustrations; `output` is an existing `OutputStream`. Do not create two Writers operating on the same OutputStream and interleave them without lifecycle management.

If the destination requires ISO-8859-1, input containing unrepresentable characters needs a **policy**: reject the data, apply an allowed business-level conversion, or pick another target format/charset if the system permits. Do not silently turn every foreign character into a question mark `?` because that loses information.

## 8. Example 2 — Intentional Transcoding from ISO-8859-1 to UTF-8

Create **`ReencodingDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;

public class ReencodingDemo {
    public static void main(String[] args) throws Exception {
        // "Café déjà" uses only characters representable in ISO-8859-1.
        var text = "Caf\u00e9 d\u00e9j\u00e0";

        var latinBytes = text.getBytes(StandardCharsets.ISO_8859_1);
        var target = new ByteArrayOutputStream();

        long characters;
        try (var reader = new InputStreamReader(
                     new ByteArrayInputStream(latinBytes),
                     StandardCharsets.ISO_8859_1);
             var writer = new OutputStreamWriter(
                     target,
                     StandardCharsets.UTF_8)) {
            characters = reader.transferTo(writer);
        }

        System.out.println("latinBytes=" + latinBytes.length);
        System.out.println("characters=" + characters);
        System.out.println("utf8Bytes=" + target.size());
        System.out.println("correctText="
                + text.equals(new String(
                        target.toByteArray(), StandardCharsets.UTF_8)));
    }
}
```

Run:

```bash
javac --release 17 ReencodingDemo.java
java ReencodingDemo
```

Stdout:

```text
latinBytes=9
characters=9
utf8Bytes=12
correctText=true
```

This is **transcoding** (changing byte representation via characters):

1. The Reader is initialized with `ISO_8859_1` because source bytes are formatted in ISO-8859-1.
2. `transferTo` transfers **9 `char` units** regardless of how bytes will be encoded.
3. The Writer is initialized with `UTF_8` because the destination needs UTF-8.
4. Output has **12 bytes**, unequal to the 9 input bytes, yet character content is accurately restored when read back as UTF-8.

**Do not treat a change in byte count as an error.** The difference is the normal outcome when two encodings represent the same text using different byte counts.

## 9. Files API: Specify Charset When Opening Reader/Writer

For text files, use methods with an explicit `Charset` parameter:

```java
// Illustrative snippet inside a method with throws IOException:
try (var reader = java.nio.file.Files.newBufferedReader(
             sourcePath, java.nio.charset.StandardCharsets.UTF_8);
     var writer = java.nio.file.Files.newBufferedWriter(
             targetPath, java.nio.charset.StandardCharsets.UTF_8)) {
    long chars = reader.transferTo(writer);
}
```

`sourcePath` and `targetPath` are existing `Path` variables. When using `newBufferedReader`, it opens the byte source, decodes per your chosen charset, and returns a `BufferedReader`. With `newBufferedWriter`, characters are encoded into bytes per the specified charset.

Why specify `StandardCharsets.UTF_8` twice?

- Reading the source code immediately reveals the encoding contract of both source and destination.
- Code does not depend on which constructor default someone picked or how the runtime is configured.
- Easy to change one side if **intentional transcoding** is needed rather than byte copying.
- Easy to review when handling Vietnamese data, network data, or files exported for other systems.

**Modern Java detail to know:** the `Files.newBufferedReader(path)` and `Files.newBufferedWriter(path)` overloads **without a charset parameter** still use **UTF-8 per the Files API's own contract**, even in Java 17. Hence you should not claim every charset-omitting call is "unspecified." Nevertheless, writing the charset explicitly makes the contract readily visible and consistent with other APIs that use the default charset.

## 10. Example 3 — Copying a UTF-8 Text File with `Reader.transferTo`

Create **`FileCharsetTransferDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileCharsetTransferDemo {
    public static void main(String[] args) throws Exception {
        var directory = Files.createTempDirectory("reader-transfer-demo-");
        var source = directory.resolve("source.txt");
        var target = directory.resolve("target.txt");

        try {
            // "Café 🌱", newline, "Java", newline.
            var text = "Caf\u00e9 \uD83C\uDF31\nJava\n";
            Files.writeString(source, text, StandardCharsets.UTF_8);

            long characters;
            try (var reader = Files.newBufferedReader(
                         source, StandardCharsets.UTF_8);
                 var writer = Files.newBufferedWriter(
                         target, StandardCharsets.UTF_8)) {
                characters = reader.transferTo(writer);
            }

            var copiedText = Files.readString(
                    target, StandardCharsets.UTF_8);

            System.out.println("sameText=" + text.equals(copiedText));
            System.out.println("chars=" + characters);
            System.out.println("utf8Bytes=" + Files.size(target));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(directory);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 FileCharsetTransferDemo.java
java FileCharsetTransferDemo
```

Stdout:

```text
sameText=true
chars=13
utf8Bytes=16
```

The program creates a temporary directory and two temporary files, **without overwriting project data**, and cleans them up in `finally`. The original content has **13 `char` units** (including newlines and the emoji surrogate pair), whereas the UTF-8 file has **16 bytes**.

In a real application, there is no need to create temporary files manually if you already have `sourcePath` and `targetPath`. Decide the **overwrite or fail-if-exists** rule before opening the Writer: `Files.newBufferedWriter` accepts `OpenOption` values for this purpose. If no option is specified, it generally creates the file if absent and overwrites existing content from the start; if you need to reject overwriting, choose `StandardOpenOption.CREATE_NEW` along with appropriate options.

### 10.1. Choosing the copy method by requirement

| Goal | Appropriate API | Why |
| --- | --- | --- |
| Preserve all **bytes** without interpreting text | `Files.copy` or `InputStream.transferTo(OutputStream)` | No decoding/encoding; works for binary files too |
| Read text in one charset, write text in another | `Reader.transferTo(Writer)` with charset-configured Reader/Writer | Allows transcoding at the two boundaries |
| Only want result as an in-memory `String` | `Reader.transferTo(new StringWriter())` | No byte output/charset on the `StringWriter` side |
| Need line-by-line or content transformation | `BufferedReader`, process strings/lines, then write | `transferTo` does not split/modify lines automatically |
| Need byte-identical file replacement | `Files.copy(source, target, ...)` with appropriate target policy | Clear byte-copy intent, avoids mis-decoding text |

Do not use Reader/Writer to copy images, ZIPs, or any binary content: those byte sequences may not represent valid text under whichever charset you selected.

## 11. Default Charset: What to Understand Accurately Between Java 17 and Modern Java

There are two separate points:

1. Certain **constructors/APIs** use `Charset.defaultCharset()` when you omit a charset.
2. Certain **Files APIs** have their own contract of UTF-8 even without a charset argument.

On **JDK 17 and earlier**, the JVM default charset usually depends on environment/locale at startup. **From JDK 18**, JEP 400 makes UTF-8 the default charset for relevant Java SE APIs, with documented compatibility mechanisms and console I/O exceptions. That makes behavior more consistent, yet **does not mean every input file in the world is UTF-8**.

Comparison:

```java
// Choose charset per file contract, clear across every JDK supporting the API:
new java.io.InputStreamReader(
        inputStream,
        java.nio.charset.StandardCharsets.UTF_8);

// If using constructor without Charset,
// behavior depends on API/JDK default charset:
new java.io.InputStreamReader(inputStream);

// Files.newBufferedReader(path) uses UTF-8 per Files API contract:
java.nio.file.Files.newBufferedReader(path);
```

These are illustrative lines inside a method with existing `inputStream`/`path`; not a standalone program. For exchanged data or files with a specified charset, **pass the charset explicitly**, even when the current environment defaults to UTF-8.

Do not try to "fix" wrong encoding by changing `file.encoding` across the whole JVM as a first resort. Start from the **source/destination contract** and choose the proper Reader/Writer.

## 12. Responsibilities Across Layers of a Real Application

### 12.1. File input

If the provider says the file is UTF-8:

```java
try (var reader = java.nio.file.Files.newBufferedReader(
        path, java.nio.charset.StandardCharsets.UTF_8)) {
    // Read or reader.transferTo(writer)
}
```

If the file is ISO-8859-1 per contract, pass `StandardCharsets.ISO_8859_1` instead of guessing UTF-8. Extensions like `.txt`, `.csv`, or filenames are insufficient proof of charset.

### 12.2. Network input

When you have an `InputStream` from HTTP or another protocol, decide the charset based on **message format and trustworthy metadata**. Some formats mandate UTF-8; some protocols provide charset in headers; some places require handling BOM or codec-specific metadata. Do not assume all network data is UTF-8 or look solely at `Content-Type` while ignoring the format specification.

Boundary-layer example:

```java
var reader = new java.io.InputStreamReader(
        networkInputStream, selectedCharset);
```

`selectedCharset` must come from proper contract/configuration/validation logic. `Reader.transferTo` cannot determine the origin of that choice.

### 12.3. File or network output destination

The output layer determines the charset per the **recipient's contract**:

```java
var writer = new java.io.OutputStreamWriter(
        networkOutputStream, targetCharset);
```

If the contract requires UTF-8, use `StandardCharsets.UTF_8`; if the recipient requires another encoding, use that encoding and check for unrepresentable characters. The snippets in this section illustrate boundaries and will not compile standalone without declaring variables and handling stream closing.

### 12.4. Ownership boundary

Reader/Writer are closed when needed depending on who **owns** the stream:

- If a method opens a file/stream and owns the entire lifecycle, `try-with-resources` is the standard choice.
- If a caller passes in a caller-owned Writer expecting to keep using it, do not close the Writer arbitrarily inside a helper unless the helper's contract states so.
- `reader.transferTo(writer)` **closes neither** Reader nor Writer; closing Reader/Writer must be decided at the resource-management layer.

Do not write a helper calling `transferTo` and blindly think "once copied, every layer closes automatically."

## 13. When Encoding or Input Bytes Are Invalid

### 13.1. Wrong-charset decoding does not always throw an exception

For example, reading UTF-8 as ISO-8859-1 usually still yields a character string (albeit wrong), because bytes 0x00–0xFF all map in ISO-8859-1. Thus, no exception **does not mean the text is right**.

A proper data test suite should compare against the contract/trusted source and include test cases with accented letters, symbols, or characters actually supported by real data.

### 13.2. Decoders can replace characters or report errors

For invalid bytes under the selected charset, behavior depends on how the decoder is constructed and its error policy. When invalid data must be explicitly rejected, use `CharsetDecoder` with `CodingErrorAction.REPORT`.

### 13.3. Encoders can also reject unrepresentable characters

ISO-8859-1 output cannot represent every Unicode character. When data loss is unacceptable, use `CharsetEncoder` with `CodingErrorAction.REPORT` to detect out-of-range characters.

Create **`StrictCodingDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.io.StringReader;
import java.io.StringWriter;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.charset.UnmappableCharacterException;

public class StrictCodingDemo {
    public static void main(String[] args) throws Exception {
        var malformed = new byte[] {
                (byte) 0xC3, (byte) 0x28
        };

        var decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT);

        try (var reader = new InputStreamReader(
                     new ByteArrayInputStream(malformed), decoder);
             var writer = new StringWriter()) {
            reader.transferTo(writer);
        } catch (MalformedInputException ex) {
            System.out.println("malformed="
                    + ex.getClass().getSimpleName());
        }

        var output = new ByteArrayOutputStream();
        var encoder = StandardCharsets.ISO_8859_1.newEncoder()
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        // "Café 🌱" has an emoji unrepresentable in ISO-8859-1.
        try (var reader = new StringReader("Caf\u00e9 \uD83C\uDF31");
             var writer = new OutputStreamWriter(output, encoder)) {
            reader.transferTo(writer);
        } catch (UnmappableCharacterException ex) {
            System.out.println("unmappable="
                    + ex.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac --release 17 StrictCodingDemo.java
java StrictCodingDemo
```

Stdout:

```text
malformed=MalformedInputException
unmappable=UnmappableCharacterException
```

The first part simulates bytes that cannot form a valid UTF-8 sequence. The second attempts to encode an emoji character into ISO-8859-1, a charset unable to represent it.

**Practical notes:**

- In production code, consider both `onMalformedInput` and `onUnmappableCharacter` depending on charset, input error types, and data policy. Here they are configured just enough to demonstrate these two specific errors.
- Do not catch broad `IOException` and ignore truncated data; when `transferTo` fails, Reader/Writer may have transferred **part** of the text.
- If the destination is an actual file, decide whether to delete the partial file, write to a temp file and replace atomically, or report the error with context. `transferTo` does not auto-rollback Writer content on error.
- Erroneous data can be due to **wrong encoding**, not only corrupted content; check the charset contract before arbitrarily replacing characters.

## 14. BOM and Risks Beyond Charset

Some text formats have a **Byte Order Mark (BOM)** or specific rules for newlines, Unicode normalization, and data structure. `Reader.transferTo` does not decide on its own whether to keep, strip, or add a BOM.

- For UTF-16, choosing `UTF_16`, `UTF_16LE`, or `UTF_16BE` carries different byte-order/BOM rules. Choose the exact charset and format per file convention.
- For UTF-8, a BOM if present must be handled according to the specific format/Reader requirements. Do not assume `transferTo` acts as a BOM stripper.
- `Reader.transferTo` preserves the character sequence read (does not turn `\r\n` into `\n`, does not `trim`, does not normalize NFC/NFD). If changes are needed, implement explicitly described transformations and test them.
- `BufferedReader.readLine()` **strips line-ending characters** from its return value; that is the behavior of `readLine`, not `transferTo`.

**Do not confuse "chose the right charset" with "validated business text properly."** A CSV requires delimiter/quote handling, JSON requires a parser, and Unicode data may need specific normalization/collation rules. Copying characters accurately does not automatically guarantee the output file is valid for another system's parser.

## 15. `Reader.transferTo` Does Not Auto-Close; Do Not Reuse Source After EOF

Create **`ReaderWriterOwnershipDemo.java`**:

```java
import java.io.StringReader;
import java.io.StringWriter;

public class ReaderWriterOwnershipDemo {
    public static void main(String[] args) throws Exception {
        var reader = new StringReader("ABC");
        var writer = new StringWriter();

        var first = reader.transferTo(writer);
        var second = reader.transferTo(writer);

        // Writer remains usable after transferTo.
        writer.write("!");

        System.out.println("first=" + first);
        System.out.println("second=" + second);
        System.out.println("output=" + writer.toString());

        reader.close();
        writer.close();
    }
}
```

Run:

```bash
javac --release 17 ReaderWriterOwnershipDemo.java
java ReaderWriterOwnershipDemo
```

Stdout:

```text
first=3
second=0
output=ABC!
```

The first call transfers three `char`s and leaves the Reader at EOF. The second call has no remaining characters and returns 0. The Writer still accepts `write("!")` after `transferTo`, showing `transferTo` **does not close** the Writer.

`StringReader` and `StringWriter` do not involve bytes, so this example **does not choose a Charset**. This is further proof that choosing encoding is not the responsibility of `transferTo`.

With other Readers, `mark/reset` may be used if the implementation supports it and logic fits, yet **you must not assume every Reader can rewind**. When a file needs to be copied again, typically open a new Reader from the source.

## 16. Errors and Exceptions Related to `transferTo`

### 16.1. `null` destination

```java
var reader = new java.io.StringReader("Hello");
// reader.transferTo(null); // Throws NullPointerException
```

`Writer out` is a required non-null parameter. Unrelated to input encoding.

### 16.2. I/O error mid-transfer

Per the API, `transferTo` can throw `IOException` while reading the Reader or writing to the Writer. Partial data may already have been written before the failure, so do not assume the Reader stays at its old position or the Writer wrote nothing.

Use `try-with-resources` to close application-owned resources. If atomicity is required when outputting files, write to a temporary file and swap the destination file using an appropriate strategy; do not treat `transferTo` as a transactional operation.

### 16.3. Reader without EOF in a long-lived open source

`Reader.transferTo` reads **until EOF**; with a continuous network/pipe source that has not closed or signaled completion, the call can wait for data a very long time. This is not an API that imposes timeouts or copies exactly N characters. If data limits are needed, control the Reader/connection, establish termination points, or write a bounded read loop yourself.

Especially avoid calling `transferTo` blindly on untrusted sources when the application needs input size limits: it can keep writing data until EOF without any character limit you set.

## 17. Comparing `Reader.transferTo` and `InputStream.transferTo`

| Aspect | `Reader.transferTo(Writer)` | `InputStream.transferTo(OutputStream)` |
| --- | --- | --- |
| Unit | Java character | Byte |
| Introduced | Java 10 | Java 9 |
| Return value | Number of characters transferred | Number of bytes transferred |
| Decodes/encodes inside method? | No; depends on wrapping Reader/Writer | No; transfers bytes |
| Used to transcode ISO-8859-1 → UTF-8 | Yes, via two appropriate charset wrappers | Does not transcode automatically |
| Used for binary files | Should not | Suitable |
| Auto-closes source/destination? | No | No |
| Atomicity on I/O error | Not guaranteed | Not guaranteed |

Example when only byte copying is needed:

```java
// Illustrative snippet inside a method with throws IOException:
try (var input = java.nio.file.Files.newInputStream(sourcePath);
     var output = java.nio.file.Files.newOutputStream(targetPath)) {
    long bytesTransferred = input.transferTo(output);
}
```

**Do not mix up the two APIs just because both are named `transferTo`.** If data is text requiring interpretation under a charset and possible transcoding, use the character layer. If the goal is preserving every byte, use the byte layer.

## 18. Choosing the Simplest API Sufficient for the Goal

Not every case needs `Reader.transferTo`:

| Scenario | Suggested API |
| --- | --- |
| Read a small text file into a string | `Files.readString(path, charset)` |
| Write an entire string to a text file | `Files.writeString(path, content, charset)` |
| Copy a file byte-for-byte | `Files.copy` |
| Stream text from a Reader into a Writer without keeping all in RAM | `Reader.transferTo(writer)` |
| Process line by line / transform before writing | `BufferedReader.readLine()` or `Files.lines` with proper resource closing |
| Transcode between known charsets | Reader/Writer with different Charsets, optionally using `transferTo` |
| Strict detection of malformed data required | `CharsetDecoder`/`CharsetEncoder` with `REPORT` |
| Need byte or character limits | Read/write loop designed with explicit bounds and validation |

`Files.readString` is convenient for small files; for large files, loading all content into a String can consume much memory. `transferTo` is a streaming solution at the character layer. However, streaming does not automatically enforce size limits or overload protection; handling code must be designed around the source and resource constraints.

## 19. Common Misunderstandings

| Misunderstanding | Correct understanding |
| --- | --- |
| "`Reader.transferTo` uses UTF-8 by default." | No: it has no charset; outer Reader/Writer wrappers decide |
| "Just setting UTF-8 on Writer fixes wrong input text." | No: the Reader decoded wrongly earlier and produced bad characters |
| "Reader/Writer text copy must keep the same byte count." | No: transcoding can change the byte count |
| "`transferTo` returns bytes written." | False: returns Java character count, normally counted as UTF-16 `char` units |
| "One emoji is always one `char`." | No: many emojis are surrogate pairs of two `char`s |
| "`InputStreamReader(input)` is always UTF-8 on every JDK." | False on JDK 17 and some compatibility configs; specify Charset when contract requires |
| "`Files.newBufferedReader(path)` depends on OS default charset in JDK 17." | False: the no-Charset overload of Files uses UTF-8 per API |
| "`transferTo` auto-closes Reader and Writer." | False: caller manages lifecycle |
| "Once `transferTo` finishes, Writer is definitely fully flushed." | Cannot be assumed; flush/close at owning layer |
| "No exception means the charset is definitely right." | False: wrong decoding can produce technically valid mojibake |
| "Writing ISO-8859-1 automatically keeps all emojis." | False: this charset cannot represent every Unicode character |
| "All encoding errors must turn into `?`." | No: `CharsetDecoder`/`CharsetEncoder` can be configured to `REPORT` |
| "`transferTo` automatically adds/removes newlines or BOM." | No: such changes belong to Reader/Writer/extra logic or file format |
| "Copying text with Reader preserves original file bytes." | Not necessarily, even if text characters remain identical |
| "`Reader.transferTo` can never block for long." | Can block if EOF has not arrived or destination Writer is slow |
| "Setting Charset on `BufferedReader` suffices without checking `InputStreamReader`." | BufferedReader only wraps a Reader; the underlying decoder determines bytes→chars |

## 20. Exercises with Answers

### Exercise 1 — Where is the Charset chosen?

```java
try (var reader = new InputStreamReader(input, StandardCharsets.UTF_8);
     var writer = new OutputStreamWriter(output, StandardCharsets.UTF_8)) {
    reader.transferTo(writer);
}
```

**Answer:** `InputStreamReader` selects UTF-8 to decode input bytes. `OutputStreamWriter` selects UTF-8 to encode characters to bytes. `transferTo` does not choose a charset; it only transfers characters.

### Exercise 2 — How is a character count calculated?

```java
var source = new java.io.StringReader("A\uD83C\uDF31");
var sink = new java.io.StringWriter();
var transferred = source.transferTo(sink);
```

**Answer:** `transferred == 3` because the string has `A` as one `char` and the emoji `🌱` as two UTF-16 `char`s. The Unicode code point count is 2. Byte count cannot be deduced solely from `transferred`.

### Exercise 3 — Different encodings at the two ends

Source is ISO-8859-1, destination requires UTF-8. Where should encodings be placed?

**Answer:** Create `InputStreamReader(input, StandardCharsets.ISO_8859_1)` and `OutputStreamWriter(output, StandardCharsets.UTF_8)`. Then call `reader.transferTo(writer)`; byte counts may differ yet characters can be preserved if validly representable.

### Exercise 4 — Read wrong, then write right

A UTF-8 file was read using ISO-8859-1 and written out using UTF-8. Has the output been fixed correctly?

**Answer:** **No.** The Reader already produced wrong characters from UTF-8 bytes; the Writer merely encoded those wrong characters into UTF-8. You must re-read from the source bytes using the proper charset per contract.

### Exercise 5 — Large file, avoiding loading all into RAM

Is `Files.readString(source)` followed by `Files.writeString(target, ...)` required?

**Answer:** Not necessary. You can open `Files.newBufferedReader(source, charset)` and `Files.newBufferedWriter(target, charset)` and call `transferTo`. Streaming avoids loading all content at once; data limits, error handling, and ownership still need consideration.

### Exercise 6 — Can the default charset be trusted?

Why is specifying `StandardCharsets.UTF_8` still valuable if JDK 18+ picks UTF-8 by default?

**Answer:** Code expresses the data contract clearly, runs consistently when JDK 17 or APIs with different rules must be supported, and avoids dependence on environment config. More importantly, you must choose the **exact charset of the file/protocol**, not rely on the JVM default out of convenience.

### Exercise 7 — Does the Writer auto-close?

```java
var reader = new java.io.StringReader("ABC");
var writer = new java.io.StringWriter();
reader.transferTo(writer);
writer.write("!");
```

**Answer:** Valid, because `transferTo` does not close the Writer. The result in the Writer is `ABC!`. However, Readers/Writers owning system resources must still be closed according to the application lifecycle.

### Exercise 8 — Strict encoding errors

A file has an invalid byte sequence under UTF-8 and the application refuses replacement characters. What should be done?

**Answer:** Use `CharsetDecoder` with `onMalformedInput(CodingErrorAction.REPORT)` (and `onUnmappableCharacter(REPORT)` per contract), then open a Reader from that decoder. Do not use `transferTo` as a charset validation tool; errors originate from the decoding layer.

### Exercise 9 — When to choose `InputStream.transferTo`?

**Answer:** When needing to copy bytes (e.g., images, ZIPs, or text whose exact original bytes must be preserved) rather than reading/writing characters. If converting text from ISO-8859-1 to UTF-8 is required, you must have a decoder and encoder on either side; `InputStream.transferTo` does not perform that itself.

### Exercise 10 — Encoding is not validation

Suppose UTF-8 is already used properly on a CSV file, yet the parser reports a delimiter error. Can `Reader.transferTo` fix it?

**Answer:** No. Charset solves bytes ↔ characters; CSV has its own syntax and escape/quote rules. You need a format-aware parser/validator or to fix the source data, not change charsets arbitrarily.

## 21. Practical Application Checklist

Before deploying code that uses `Reader.transferTo`:

1. **Is the source text or binary?** If binary, use byte-oriented copy.
2. **Which charset do the source bytes actually use?** Per specification or verified metadata, do not guess from file extension.
3. **Which Reader performs decoding?** `InputStreamReader` or `Files.newBufferedReader` with a concrete Charset parameter.
4. **Which charset does the destination require?** Per recipient contract; `OutputStreamWriter` or `Files.newBufferedWriter` must match.
5. **Are you expecting `transferTo` to choose the encoding automatically?** If so, the design places responsibility in the wrong layer.
6. **Have you tested accented characters, emojis, and newlines?** Pure ASCII does not expose charset mistakes.
7. **Do you check byte count separately?** `transferTo` returns characters; use `Files.size` or byte-layer counting for bytes.
8. **Can malformed bytes or unrepresentable characters occur?** Choose `REPORT`/replacement policy per contract and test failure cases.
9. **Are there BOMs or special text format rules?** Separate them from `transferTo`'s responsibility.
10. **Who owns Reader and Writer?** Use `try-with-resources` when the method is responsible for opening/closing.
11. **Is flush/close needed before reading results?** Do not depend on `transferTo` to perform them.
12. **Could the source be unbounded or huge?** Control EOF, timeouts, data limits, and resources.
13. **If an error occurs mid-transfer, could the destination file be partial?** Handle rollback/file replacement according to application needs.
14. **Is absolute byte preservation required?** If so, choose `Files.copy`/`InputStream.transferTo`.
15. **Have you distinguished JDK default charset from Files API defaults?** Choose APIs by real contract, not guesswork.
16. **Are different charsets needed between the two ends?** For intentional transcoding, specify each side separately.
17. **Do tests depend on terminal/console encoding?** Prefer comparing bytes or re-reading Strings with an explicit charset rather than relying on display output.

## 22. Summary

**`Reader.transferTo(Writer)` is a character-transfer operation, not an encoding selector.** On the read side, `InputStreamReader` or `Files.newBufferedReader` converts bytes → characters using the chosen Charset. On the write side, `OutputStreamWriter` or `Files.newBufferedWriter` converts characters → bytes using the chosen Charset. Both sides can use UTF-8, or differ when the application must transcode.

The returned `long` counts **Java character units** rather than bytes; non-BMP Unicode such as emojis can require two `char`s. The method does not auto-close Reader/Writer, does not automatically guarantee flushing every layer, and does not replace validation, malformed-input handling policies, or I/O error management.

When writing modern code, **select the charset at the byte–character boundary**, state source and destination contracts explicitly, use `try-with-resources`, test non-ASCII data, and pick byte-copy if verbatim byte preservation is needed. That is how to leverage `Reader.transferTo` from Java 10 onward without assigning encoding responsibilities to an API that works strictly with characters.

### API Reference Documentation

- [Reader.transferTo — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Reader.html)
- [Files.newBufferedReader / newBufferedWriter — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
- [StandardCharsets — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400)
