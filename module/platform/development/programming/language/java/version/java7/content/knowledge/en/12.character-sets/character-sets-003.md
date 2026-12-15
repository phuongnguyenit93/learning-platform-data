# Converting Between Bytes and Characters in Java: Character Sets, UTF-8, and Error Handling

> **Context:** This lesson belongs to the **Character Sets** topic of Java 7. Converting data from characters into bytes is called **encoding**; converting bytes back into characters is called **decoding**. In modern Java, actively specify `Charset` at every file, network, database, or system-communication boundary. `java.nio.charset.StandardCharsets` was introduced in Java 7 and remains the standard API on Java 17+. The lesson uses examples compiled with JDK 17, while clearly noting utilities introduced in newer versions.

## 1. Distinguishing Text Data from Binary Data

A Java string represents text on the program side; a `byte[]` array holds **8-bit values**. When saved to a file or transmitted over a network, characters must be represented as bytes according to **a specific character encoding (charset)**.

The conceptually correct workflow:

`�``text
Java text (String, UTF-16 code units)
           |
           | encode with a chosen Charset
           v
      byte[] (data for storage/transmission)
           |
           | decode with the same compatible Charset
           v
Restored Java text (String)
`�``

For example, the Latin character `A` has Unicode code point `U+0041` and in UTF-8 is stored as **one byte `0x41`**. The character `é` (`U+00E9`) requires **two bytes `C3 A9`** in UTF-8. The character `中` (`U+4E2D`) requires **three bytes `E4 B8 AD`**. The emoji `🙂` (`U+1F642`) requires **four bytes `F0 9F 99 82`**.

Therefore, you cannot always apply the formula “one character = one byte”. The conversion result depends on **the specified character encoding**, not just the String content.

### 1.1. Key Terminology to Remember

| Term | Meaning | Example |
| --- | --- | --- |
| **Unicode code point** | Abstract character identifier value in Unicode | `U+0041`, `U+00E9`, `U+1F642` |
| **UTF-16 code unit** | 16-bit unit that Java uses for a `char` | `char` is 16-bit; an emoji may require two `char`s |
| **Charset / character encoding** | Rules mapping text to bytes and vice versa | UTF-8, UTF-16LE, ISO-8859-1 |
| **Encode** | `String`/characters → bytes | `text.getBytes(UTF_8)` |
| **Decode** | bytes → `String`/characters | `new String(bytes, UTF_8)` |
| **Malformed input** | Byte or UTF-16 unit sequence that does not conform to the encoding structure | UTF-8 lead byte missing a continuation byte |
| **Unmappable character** | Valid character that cannot be represented in the target encoding | `é` in US-ASCII |
| **Replacement** | Replacement character/byte when choosing a continue policy | `U+FFFD` when decoding broken UTF-8 |
| **Mojibake** | Garbled text caused by using the wrong character encoding | UTF-8 decoded as ISO-8859-1 |

**Do not confuse signed bytes with Unicode codes.** `byte` in Java has the value range `-128..127`. When printing an array containing byte `0xC3`, the displayed signed number is `-61`. This does not mean the byte is corrupted or that the character has a negative code point.

## 2. `char` Is Not Always a Complete “Character”

Java `char` is a **16-bit UTF-16 code unit**, not a byte, nor does it necessarily correspond to a full Unicode code point.

For `String text = "Aé中🙂"`, the measurements are:

- **4 Unicode code points**: `U+0041`, `U+00E9`, `U+4E2D`, `U+1F642`.
- **5 UTF-16 code units**: the first three characters take one code unit each; the emoji `🙂` requires **a surrogate pair** (two `char`s).
- **10 UTF-8 bytes**: `1 + 2 + 3 + 4` bytes respectively.

`String.length()` counts **UTF-16 code units**, not Unicode code points and not UTF-8 bytes. To count code points in a string, you can use:

`�``java
int count = text.codePointCount(0, text.length());
`�``

This is an illustrative snippet, assuming an existing `String text`. When traversing a non-BMP character, `charAt(index)` returns only half of a surrogate pair at that position; `codePointAt(index)` or `text.codePoints()` is more appropriate if you want to work by Unicode code point.

**One more level:** what a user perceives as *one displayed character* (*grapheme cluster*) can consist of **multiple code points**, such as a letter with combining marks or an emoji sequence with joiner characters. Therefore, neither `String.length()` nor `codePointCount()` is always the number of “visible characters” in the UI.

## 3. Standard Charsets in Java 7+

To write code that behaves consistently across different machines, prefer constants from `java.nio.charset.StandardCharsets`:

`�``java
import java.nio.charset.StandardCharsets;

byte[] data = text.getBytes(StandardCharsets.UTF_8);
String restored = new String(data, StandardCharsets.UTF_8);
`�``

This is a **snippet** with an existing `String text`. `StandardCharsets` was introduced in Java 7 and continues to support standard encodings:

| Constant | Common Meaning |
| --- | --- |
| `StandardCharsets.UTF_8` | UTF-8, a very common Unicode encoding for modern APIs, JSON, files, and protocols |
| `StandardCharsets.UTF_16` | UTF-16 with rules and BOM/byte order defined by the charset |
| `StandardCharsets.UTF_16LE` | Little-endian UTF-16, used when specified by the protocol |
| `StandardCharsets.UTF_16BE` | Big-endian UTF-16, used when specified by the protocol |
| `StandardCharsets.ISO_8859_1` | 8-bit character encoding for the Latin-1 character set |
| `StandardCharsets.US_ASCII` | 7-bit ASCII; does not represent all of Unicode |

**For new text content, UTF-8 is usually the sensible choice.** However, if you must read a file/protocol specifying UTF-16LE or ISO-8859-1, you must use the **exact encoding used by the data source**. You cannot “fix garbled Vietnamese font issues” by randomly trying charsets at the UI layer.

### 3.1. Is `Charset.forName` Still Needed?

`Charset.forName("UTF-8")` is still a valid API. When the encoding is known at coding time, `StandardCharsets.UTF_8` is clearer, avoids typos, and skips dynamic name lookup. `Charset.forName(name)` is useful when `name` comes from configuration/protocol, though unsupported values must be handled.

### 3.2. Why Always Write the Charset Explicitly?

Overloads like `text.getBytes()` and `new String(bytes)` use the **default charset of the Java environment**. The default policy was standardized to UTF-8 in Java 18 (JEP 400), but an application may run on older versions, special configurations, or integrate with systems using other conventions. Persistent data and protocols should not depend on this implicit behavior.

Therefore prefer:

`�``java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
`�``

instead of:

`�``java
byte[] bytes = text.getBytes(); // Implicitly uses the default charset.
String decoded = new String(bytes); // May not match the source.
`�``

The two snippets are **mutually alternative snippets**. The overloads without an explicit charset **have not been removed**, but they are less clear for data that needs to be exchanged. Modern code requires making the data contract explicit at boundaries.

## 4. Executable Example: `String` ↔ `byte[]` with UTF-8

Save the complete program as `Utf8RoundTripDemo.java`:

`�``java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public class Utf8RoundTripDemo {
    public static void main(String[] args) {
        String text = "A\u00E9\u4E2D\uD83D\uDE42";
        byte[] encoded = text.getBytes(StandardCharsets.UTF_8);
        String decoded = new String(encoded, StandardCharsets.UTF_8);

        System.out.println("chars=" + text.length());
        System.out.println("codePoints=" + text.codePointCount(0, text.length()));
        System.out.println("bytes=" + encoded.length);
        System.out.println("hex=" + HexFormat.ofDelimiter(" ").withUpperCase()
                .formatHex(encoded));
        System.out.println("equal=" + text.equals(decoded));
        System.out.println("sameObject=" + (text == decoded));
    }
}
`�``

**Note:** `\u00E9`, `\u4E2D`, and `\uD83D\uDE42` are Unicode escapes in Java source to make the code points easily reproducible. They correspond to `é`, `中`, and `🙂`. `HexFormat` is an API introduced in **Java 17**, so the build command below targets `--release 17`.

`�``bash
javac -encoding UTF-8 --release 17 Utf8RoundTripDemo.java
java Utf8RoundTripDemo
`�``

Stdout **compiled and verified**:

`�``text
chars=5
codePoints=4
bytes=10
hex=41 C3 A9 E4 B8 AD F0 9F 99 82
equal=true
sameObject=false
`�``

### 4.1. Explaining the Actual Bytes

Each Unicode code point is encoded into the number of bytes required by UTF-8:

| Code point | UTF-8 (hex) | Byte count |
| --- | --- | --- |
| `U+0041` = A | `41` | 1 |
| `U+00E9` = é | `C3 A9` | 2 |
| `U+4E2D` = 中 | `E4 B8 AD` | 3 |
| `U+1F642` = 🙂 | `F0 9F 99 82` | 4 |
| **Total** | `41 C3 A9 E4 B8 AD F0 9F 99 82` | **10** |

`chars=5` because the emoji takes two UTF-16 code units, while `codePoints=4` because the emoji is one code point. `bytes=10` is the UTF-8 representation length, not directly derived from the previous two numbers.

`equal=true` means the restored text content matches the original when encoded and decoded with UTF-8. `sameObject=false` means these are not the same **String reference**; do not use the `==` operator to check text content. In Java, use `String.equals` when comparing values.

### 4.2. `byte` Is Signed, but Hex Can Be Printed Accurately

If printed directly with `Arrays.toString(encoded)`, some bytes with the highest bit set will display as negative numbers. To inspect **byte patterns**, output hex such as with `HexFormat` in Java 17. If targeting an older Java release than 17, you can format each byte via the mask `b & 0xFF` and format `%02X`, while the core conversion remains `getBytes`/`new String` with `Charset`.

**Do not confuse `javac -encoding UTF-8` with `String.getBytes(UTF_8)`.** The `-encoding` option only tells the **compiler** how to read `.java` source files; `getBytes(StandardCharsets.UTF_8)` specifies how the program converts a **runtime String** into bytes. Those are two independent boundaries.

## 5. Why Does Decoding with the Wrong Charset Produce Garbled Text?

Encoding and decoding must use **compatible rules**. If the source produces UTF-8 bytes but the destination program decodes them as ISO-8859-1, a byte sequence may still be treated as valid, yet turn into unintended code points.

For example `café`: UTF-8 produces bytes `63 61 66 C3 A9`. When `C3` and `A9` are interpreted as two separate Latin-1 characters, the program produces `U+00C3` and `U+00A9` instead of one `U+00E9`.

Save as `CharsetMismatchDemo.java`:

`�``java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.stream.Collectors;

public class CharsetMismatchDemo {
    public static void main(String[] args) {
        String expected = "caf\u00E9";
        byte[] bytes = expected.getBytes(StandardCharsets.UTF_8);
        String wrong = new String(bytes, StandardCharsets.ISO_8859_1);
        String restored = new String(bytes, StandardCharsets.UTF_8);

        System.out.println("bytes=" + Arrays.toString(bytes));
        System.out.println("wrongCodePoints=" + wrong.codePoints()
                .mapToObj(cp -> String.format("%04X", cp))
                .collect(Collectors.joining(" ")));
        System.out.println("wrongEqual=" + expected.equals(wrong));
        System.out.println("correctEqual=" + expected.equals(restored));
    }
}
`�``

`�``bash
javac -encoding UTF-8 --release 17 CharsetMismatchDemo.java
java CharsetMismatchDemo
`�``

Verified stdout:

`�``text
bytes=[99, 97, 102, -61, -87]
wrongCodePoints=0063 0061 0066 00C3 00A9
wrongEqual=false
correctEqual=true
`�``

**Takeaways:**

- Bytes `0xC3` and `0xA9` display as `-61` and `-87` in Java `byte[]`. The actual byte pattern is unchanged.
- `wrongCodePoints` has **5 code points** (two code points at the end), whereas the original string has 4 code points.
- Decoding with ISO-8859-1 does not necessarily throw an exception: this encoding maps all byte values, so it can produce **wrong text that is still valid under that encoding**.
- Decoding properly with UTF-8 yields `correctEqual=true`.

**When debugging Vietnamese text issues:** first determine where data turns into bytes, where bytes turn into a String, the charset of database/HTTP/file/console, and whether some layer decoded wrongly and then re-encoded. Do not call `new String(text.getBytes(...), ...)` with random trial charsets as a generic “font fix”.

## 6. Invalid Byte Data and Error-Handling Policies

A byte sequence may **not be valid UTF-8**. For example, byte `C3` is the start of a two-byte UTF-8 sequence, but byte `28` is not a valid continuation byte.

There are two common options:

1. **Replace to continue:** convenience APIs like `new String(bytes, StandardCharsets.UTF_8)` use a replacement character when encountering corrupted data; errors can be masked.
2. **Report errors explicitly:** use `CharsetDecoder` with `CodingErrorAction.REPORT` to detect malformed or unmappable data, then handle it at the data-ingestion boundary.

For legally binding data, digital signatures, strict binary protocols, or user input requiring integrity checks, **do not accept character replacement by default** if it alters the content.

### 6.1. Distinguishing Malformed from Unmappable

- **Malformed input** is a sequence of bytes (when decoding) or UTF-16 code units (when encoding) whose structure is invalid under the encoding. For example, UTF-8 with a lead byte missing a continuation byte.
- **Unmappable character** occurs when the input is valid as characters, but the target encoding has no representation for it. For example, `é` has no corresponding byte in US-ASCII.

`CharsetDecoder` handles bytes → chars; `CharsetEncoder` handles chars → bytes. Both have `onMalformedInput(...)` and `onUnmappableCharacter(...)` configuration methods.

### 6.2. Runnable Example: REPORT vs REPLACE

Save as `StrictCodingDemo.java`:

`�``java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.*;
import java.util.Arrays;

public class StrictCodingDemo {
    public static void main(String[] args) {
        byte[] malformed = {(byte) 0xC3, 0x28};
        String replacement = new String(malformed, StandardCharsets.UTF_8);

        System.out.println("replacementCodePoints=" +
                Arrays.toString(replacement.codePoints().toArray()));

        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(malformed));
        } catch (CharacterCodingException error) {
            System.out.println("decodeError=" + error.getClass().getSimpleName());
        }

        String source = "caf\u00E9";
        System.out.println("asciiReplace=" +
                Arrays.toString(source.getBytes(StandardCharsets.US_ASCII)));

        try {
            StandardCharsets.US_ASCII.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(source));
        } catch (CharacterCodingException error) {
            System.out.println("encodeError=" + error.getClass().getSimpleName());
        }
    }
}
`�``

`�``bash
javac -encoding UTF-8 --release 17 StrictCodingDemo.java
java StrictCodingDemo
`�``

Verified stdout:

`�``text
replacementCodePoints=[65533, 40]
decodeError=MalformedInputException
asciiReplace=[99, 97, 102, 63]
encodeError=UnmappableCharacterException
`�``

**Explaining each result:**

- `replacementCodePoints=[65533,40]` corresponds to `U+FFFD` (replacement character) and `U+0028` (left parenthesis). Lead byte `C3` cannot be decoded properly with `28`.
- `decodeError=MalformedInputException` confirms that the strict decoder reports an error instead of automatically substituting characters.
- When encoding `café` with `US_ASCII` via the convenience `getBytes` API, `é` cannot be represented, so that part is replaced with byte `63` (the `?` character).
- With `CharsetEncoder` configured for REPORT, Java throws `UnmappableCharacterException` for `é` instead of silently substituting `?`.

**How to choose by product needs:** Invalid data can be tolerated **only if** the contract specifies that replacement is acceptable (for example, a display-only preview that does not affect decisions). For identifiers, accounts, critical data, or protocols requiring accuracy, report and handle in a controlled way.

### 6.3. Strict Decoder for Application Use

Example method converting a byte array into a String while explicitly declaring the checked exception:

`�``java
static String decodeUtf8Strict(byte[] bytes)
        throws java.nio.charset.CharacterCodingException {
    java.nio.charset.CharsetDecoder decoder =
            java.nio.charset.StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
            .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT);

    return decoder.decode(java.nio.ByteBuffer.wrap(bytes)).toString();
}
`�``

This is a **method snippet** that must be placed inside a class, with `bytes` as a parameter. `CharacterCodingException` is a checked exception; the caller must catch or declare it. Use a new decoder for each independent task, or manage the decoder's lifecycle and state per the API. Do not share a stateful instance to process multiple data streams concurrently without coordination.

**Do not use `catch(Exception)` to turn all decoding errors into an empty string**: input errors will lose visibility, easily creating bad records or silently dropping unintended data.

## 7. UTF-8 Data Arriving in Multiple Byte Chunks: Do Not Decode Arbitrary Fragments

UTF-8 is a **variable-length** encoding; a code point can be 1–4 bytes long. When reading from a network or file in blocks, **block boundaries do not necessarily align with character boundaries**.

If `é` is encoded into two bytes `C3 A9`, but the input is split into block 1 containing `C3` and block 2 containing `A9`, calling `new String(block1, UTF_8)` and then `new String(block2, UTF_8)` separately breaks character continuity.

### 7.1. Program Verifying Split UTF-8

Save as `SplitUtf8Demo.java`:

`�``java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class SplitUtf8Demo {
    public static void main(String[] args) {
        byte[] first = {(byte) 0xC3};
        byte[] second = {(byte) 0xA9};
        String incorrectlySeparated =
                new String(first, StandardCharsets.UTF_8)
              + new String(second, StandardCharsets.UTF_8);
        byte[] together = {(byte) 0xC3, (byte) 0xA9};
        String correct = new String(together, StandardCharsets.UTF_8);

        System.out.println("separate=" +
                Arrays.toString(incorrectlySeparated.codePoints().toArray()));
        System.out.println("combined=" +
                Arrays.toString(correct.codePoints().toArray()));
    }
}
`�``

`�``bash
javac -encoding UTF-8 --release 17 SplitUtf8Demo.java
java SplitUtf8Demo
`�``

Verified stdout:

`�``text
separate=[65533, 65533]
combined=[233]
`�``

`65533` is `U+FFFD`; `233` is `U+00E9`. When decoding each fragment separately, each fragment lacks the required structure, so Java applies replacement twice. When combining the full `C3 A9` sequence before decoding, the result is properly `é`.

### 7.2. Proper Handling for Data Streams

For text data arriving as a byte stream, a common option is `InputStreamReader`/`BufferedReader` (see section 8) so the decoder retains the necessary state between reads. If low-level NIO streaming is required, use `CharsetDecoder` according to its incremental decode/state protocol, handling `CoderResult`, `endOfInput`, and `flush` accurately.

Do not manually split a `byte[]` into fixed-size chunks and decode each chunk into an independent String unless the protocol guarantees chunks end on code point boundaries. That is a common source of replacement characters `�` at block boundaries even when the full data is completely valid.

## 8. Reading and Writing Text Files with an Explicit Charset

For files, use the `Reader`/`Writer` API instead of manually combining bytes and chars by casting.

- `Reader` works with UTF-16 `char`s.
- `Writer` accepts `char`s and encodes them according to the writer's charset at the I/O boundary.
- `InputStream`/`OutputStream` work with raw bytes and do not automatically know whether they are UTF-8, ISO-8859-1, or binary data.
- `BufferedReader`/`BufferedWriter` add buffering for character operations and must be closed properly with `try-with-resources` when they own the resource.

### 8.1. Complete Example: UTF-8 File via `Files.newBufferedReader`/`newBufferedWriter`

Save as `ReaderWriterCharsetDemo.java`:

`�``java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReaderWriterCharsetDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("charset-demo-", ".txt");
        String source = "caf\u00E9";
        try {
            try (BufferedWriter out =
                    Files.newBufferedWriter(file, StandardCharsets.UTF_8)) {
                out.write(source);
            }

            String loaded;
            try (BufferedReader in =
                    Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                loaded = in.readLine();
            }

            System.out.println("roundTrip=" + source.equals(loaded));
            System.out.println("fileBytes=" + Files.size(file));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
`�``

`�``bash
javac -encoding UTF-8 --release 17 ReaderWriterCharsetDemo.java
java ReaderWriterCharsetDemo
`�``

Stdout when the machine has permission to create temporary files:

`�``text
roundTrip=true
fileBytes=5
`�``

**Explanation:**

- The writer encodes `café` into UTF-8, so the file has 5 bytes.
- After the writer closes, the reader opens the file with the **same UTF-8 charset**, restoring an equivalent String; `roundTrip=true`.
- `Files.newBufferedWriter` and `Files.newBufferedReader` along with NIO.2 were introduced in **Java 7** and remain applicable today.
- `try-with-resources` ensures the writer/reader is closed when the scope ends, even if an IOException occurs.
- `finally` only cleans up the **temporary file created by the program**, not to manually close the writer/reader.
- Printing `roundTrip=true` checks the text, while `Files.size(file)` checks the **byte size on disk**; the two values answer two different questions.

**Caution with untrusted files:** data may contain invalid bytes; set a decoding error policy appropriate to your application's responsibilities. Do not assume that opening a reader with a charset automatically validates that the file belongs to that charset in all cases.

### 8.2. Utilities from Java 11

If you want to read/write the entire content of a small file as a single String, Java 11 added:

`�``java
String content = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, content, StandardCharsets.UTF_8);
`�``

This is a **snippet** with `Path path`, `Files`, and `StandardCharsets` imported. These methods make code more concise and manage the underlying resource internally, but they are unsuitable when files are too large to load entirely into RAM.

**Versions:** `try-with-resources` and `StandardCharsets` have existed since Java 7; `Files.readString/writeString` since Java 11. This lesson uses JDK 17+, so both styles of API can be used. Do not confuse “Java 7 lesson” with “every API in the examples appeared in Java 7”.

## 9. `InputStreamReader` and `OutputStreamWriter`: The Byte ↔ Char Bridge

When the source/destination is not a file path but a stream — such as a socket, HTTP body, or stream from a library — you can use:

`�``java
try (java.io.Reader reader =
         new java.io.InputStreamReader(
             inputStream, java.nio.charset.StandardCharsets.UTF_8)) {
    // Read chars from the byte stream through the UTF-8 decoder.
}
`�``

and:

`�``java
try (java.io.Writer writer =
         new java.io.OutputStreamWriter(
             outputStream, java.nio.charset.StandardCharsets.UTF_8)) {
    // Write chars through the UTF-8 encoder into the byte stream.
}
`�``

These are **snippets** with pre-existing `inputStream`/`outputStream`; not two standalone programs. `InputStreamReader` decodes bytes into UTF-16 code units; `OutputStreamWriter` encodes UTF-16 code units into bytes according to the specified charset. `BufferedReader`/`BufferedWriter` can wrap them further to reduce I/O calls or provide line operations.

### 9.1. Resource Ownership

When placing a wrapper inside `try-with-resources`, the wrapper's `close()` typically also closes the wrapped stream per the API contract. This is right if the current scope **owns** the stream, but wrong if the stream is **borrowed** from a caller or framework that expects to continue using it.

For example with `System.in`: do not casually create a reader and close it inside a small method if subsequent features still need to read standard input. Agree on ownership and resource lifetime.

### 9.2. Choosing Strict Decoding When Needed

If you want corrupted byte errors reported explicitly instead of replacing characters, you can pass a `CharsetDecoder` configured with REPORT to the `InputStreamReader(InputStream, CharsetDecoder)` constructor. For large streams, this approach preserves proper decoding across boundaries between reads. `CharsetDecoder` is stateful; do not reuse a single stateful instance concurrently across multiple unsynchronized threads.

### 9.3. Do Not Assume `Reader.read()` Returns “One Complete Unicode Character”

`Reader.read()` and `Reader.read(char[])` operate on **UTF-16 code units** and do not automatically return a complete grapheme cluster/code point in a single read. For emojis or supplementary characters, the two surrogate code units can span across read calls. If you need to iterate by code point, handle UTF-16 surrogate pairing properly after retrieving the text data.

## 10. `Charset.encode`/`decode` with NIO Buffers

Besides `String.getBytes`/constructors, `Charset` provides convenience operations that work with `CharBuffer` and `ByteBuffer`:

`�``java
java.nio.ByteBuffer bytes =
    java.nio.charset.StandardCharsets.UTF_8.encode(
        java.nio.CharBuffer.wrap(text));

java.nio.CharBuffer chars =
    java.nio.charset.StandardCharsets.UTF_8.decode(bytes);
`�``

This is a snippet with an existing `String text`. Points to understand:

- `CharBuffer` holds **UTF-16 code units**; `ByteBuffer` holds bytes.
- `Charset.encode(...)`/`decode(...)` may use replacement when encountering invalid data per the convenience API; use `newEncoder`/`newDecoder` configured with REPORT when strict checking is needed.
- Only the **remaining** region of the buffer is relevant data; do not assume the entire `capacity()` is written content.
- The buffer's `position`/`limit` state determines the readable slice of data. When copying to an array, use `remaining()` and `get(...)` appropriately instead of accessing `buffer.array()` directly and assuming the array has the exact length or zero offset.
- `ByteOrder.BIG_ENDIAN`/`LITTLE_ENDIAN` primarily describes the byte order of **multi-byte numeric** reads/writes on a ByteBuffer; it does not replace choosing `UTF_8` or `UTF_16LE` when encoding/decoding text.

### 10.1. Choose Charset According to the External Specification

If a system specifies “UTF-16LE”, use `StandardCharsets.UTF_16LE`. If a system specifies “UTF-8”, use `StandardCharsets.UTF_8`. These variants **are not equivalent** just because they both encode Unicode: they produce different bytes.

When working with binary data containing both numbers and text, separately agree on:
- Endianness for integers/memory fields.
- Charset for the text portion.
- How string length is represented (byte length or code point/UTF-16 unit count).
- How markers/BOMs are recognized and the error policy.

Do not lump all of these issues into a single “encoding” option.

## 11. BOM (Byte Order Mark) and Leading File Bytes

Some Unicode data may contain a **BOM** (byte order mark), such as the UTF-8 byte sequence `EF BB BF` corresponding to the character `U+FEFF` at the beginning of the text.

In UTF-8, a BOM is **unnecessary** for determining byte order; you should not add a BOM for a protocol specifying only “UTF-8” unless the specification says so. When receiving external data, a BOM may or may not be present; define a clear policy for accepting, stripping, or treating it as content.

### 11.1. Verifying with a UTF-8 String

Save as `Utf8BomDemo.java`:

`�``java
import java.nio.charset.StandardCharsets;

public class Utf8BomDemo {
    public static void main(String[] args) {
        byte[] withBom = {(byte)0xEF, (byte)0xBB, (byte)0xBF, 0x41};
        String decoded = new String(withBom, StandardCharsets.UTF_8);
        System.out.println("chars=" + decoded.length());
        System.out.println("firstCodePoint=" +
                String.format("%04X", decoded.codePointAt(0)));
        System.out.println("endsWithA=" + decoded.endsWith("A"));
    }
}
`�``

`�``bash
javac -encoding UTF-8 --release 17 Utf8BomDemo.java
java Utf8BomDemo
`�``

Verified stdout:

`�``text
chars=2
firstCodePoint=FEFF
endsWithA=true
`�``

**Key takeaway:** when decoding with `new String(bytes, UTF_8)`, the three BOM bytes in the example **become the character `U+FEFF` inside the String**, and are not automatically removed. The String has two code units: `U+FEFF` and `A`. If the application's file format allows a BOM without treating it as content, handle it **at the reading boundary** under explicit rules; do not strip every `U+FEFF` appearing anywhere in the text.

For UTF-16, the BOM plays a role related to byte order depending on the charset and protocol. When a protocol explicitly specifies `UTF_16LE` or `UTF_16BE`, do not casually substitute `UTF_16` and assume identical results across all sources.

## 12. Unicode Normalization Is a Different Problem from Encoding

Two Strings can **look identical** yet have different Unicode code point sequences. For instance, the letter `é` can be represented by:
- `U+00E9` (a precomposed code point), or
- `U+0065` followed by `U+0301` (letter `e` and combining acute accent).

Both can be validly encoded in UTF-8, yet their bytes and `String.equals` results differ. `Charset` **does not automatically normalize Unicode** during encoding/decoding.

If an application genuinely needs to compare or normalize text under a Unicode normalization rule, Java provides `java.text.Normalizer`:

`�``java
String normalized =
    java.text.Normalizer.normalize(text, java.text.Normalizer.Form.NFC);
`�``

This is a snippet with an existing `String text`. Choose normalization intentionally for searching, storage, identifiers, or comparison; **do not** use normalization to “fix a wrong charset”. Normalization and character encoding are two independent processing layers.

## 13. Common Mistakes When Converting Between Bytes and Characters

| Mistake | Why it easily causes bugs | Correct approach |
| --- | --- | --- |
| Directly casting `(char) someByte` to decode UTF-8 | A UTF-8 character can span multiple bytes | `new String(bytes, UTF_8)` or a decoder |
| Casting `(byte) someChar` to encode | Loses data beyond 8 bits | `String.getBytes(charset)` |
| Using `String.length()` as byte count | `length` counts UTF-16 code units | `getBytes(charset).length` if byte count is needed |
| Treating a `char` as a complete code point | Non-BMP characters need a surrogate pair | `codePoints()` or `codePointAt` |
| Using `getBytes()` and `new String(bytes)` without a charset | Depends on environment and implicit contracts | Specify `StandardCharsets.UTF_8` or the proper charset |
| Encoding UTF-8, decoding Latin-1 | Can produce garbled text without throwing an error | Use compatible charsets |
| Using a convenience decoder for data requiring strict accuracy | May silently replace bad data with `U+FFFD` | `CharsetDecoder` + `CodingErrorAction.REPORT` |
| Assuming every character can be represented in ASCII | ASCII has a limited character set | UTF-8 or intentional unmappable checking |
| Decoding each network chunk separately | Can cut mid-sequence of a multi-byte code point | Use a streaming decoder/Reader |
| Seeing negative bytes and thinking data is corrupted | Java `byte` is signed | Print hex or `b & 0xFF` |
| Confusing `javac -encoding` with runtime charset | One reads source code, the other processes runtime data | Configure at each boundary |
| Assuming `ByteBuffer.array()` always contains exact payload | Buffers have position/limit/offset/capacity | Use `remaining` and read the active slice |
| Blindly removing every `U+FEFF` | `U+FEFF` can be genuine content in some contexts | Handle BOM per file/protocol rules |
| Thinking normalization and encoding are the same | Normalization changes code point forms; encoding converts to bytes | Handle independently per requirements |
| Exposing raw stack traces to users on decode failure | Leaks details and is hard to understand | Return structured data errors |
| Using `new String(rawBytes)` to “inspect” arbitrary binary data | Arbitrary binary may not be text | Decode only when there is a clear text format |

### 13.1. Why Is `(char) (byte)0xC3` Not `é`?

`0xC3` is the **first byte** of the two UTF-8 bytes representing `é`. An integer-to-`char` cast lacks enough information to recognize the code point because byte `0xA9` is missing. It applies neither a state machine nor UTF-8 structure. That is why a real decoder is required.

### 13.2. Why Does a “Successful Round-Trip” Not Prove Data Is Right?

If you decoded with the wrong charset, then encoded and decoded again with **that same wrong charset**, the text may still round-trip successfully while having been corrupted since receipt. Good tests should use **canonical byte test vectors or expected code point values** from the external contract, rather than only checking an implementation's output against itself.

### 13.3. Note on Encoding Invalid Java Characters

A Java String can contain an **unpaired surrogate** — a UTF-16 code unit that cannot form a complete Unicode code point. With convenience encoders, malformed data may be replaced; with a strict `CharsetEncoder` using `REPORT`, an error can be raised. Do not assume every String can be accurately encoded into UTF-8 simply because its type is `String`.

## 14. Clean API Design: Raw Bytes or Text?

When writing a method, determine **what the parameter represents**.

**Accept text when the caller has already decoded validly:**

`�``java
void acceptMessage(String message) {
    // Process text already converted by the caller.
}
`�``

**Accept bytes and a charset if the method is responsible for decoding:**

`�``java
String decodeMessage(byte[] input, java.nio.charset.Charset charset) {
    java.util.Objects.requireNonNull(input, "input required");
    java.util.Objects.requireNonNull(charset, "charset required");
    return new String(input, charset);
}
`�``

Both are **snippets** in a suitable class. The second version uses convenience decoding with a replacement policy; if this is a boundary requiring exact data, replace it with a strict `CharsetDecoder`.

### 14.1. When to Use `byte[]` Only?

If the data is an image, PDF, ZIP file, checksum, encrypted payload, or other binary protocol bytes, do not turn it into a `String` just to pass it around. There is no “UTF-8 String” that guarantees round-tripping arbitrary random bytes under text interpretation; malformed errors and replacement will corrupt data.

Only choose `String` when the input is defined as **text with a charset**. When binary data must pass through JSON/XML, use a specified binary representation such as Base64 (not a text character encoding). `Base64` has been in `java.util` since Java 8 and remains useful, but it does not replace UTF-8 for text content.

### 14.2. Contracts Between Layers

A solid boundary should specify:
- The character encoding used, e.g., `UTF-8`.
- Whether a BOM is present.
- Policy for invalid data: report or replacement.
- Byte/char/code point limits if required by the application.
- Whether a normalization step is applied.
- Who is responsible for closing the Reader/Writer and handling I/O errors.
- Size measurement method: byte count, UTF-16 code units, or code points.
- If text travels over HTTP, which part of the content type/protocol holds the charset and whether both sides follow it.

Do not bundle everything into a `convert(byte[])` function with no charset parameter and no documented error behavior.

## 15. Testing Transcoding: What Should Be Tested?

A solid test suite for text input/output APIs should cover:

1. **Simple ASCII:** `"Hello"` → 5 bytes in UTF-8; normal round-trip.
2. **Non-ASCII Latin characters:** `"café"` where `é` is 2 UTF-8 bytes long.
3. **CJK:** `中` is 3 UTF-8 bytes long.
4. **Non-BMP Unicode:** emoji `🙂` is 4 UTF-8 bytes long, yet 2 Java `char`s.
5. **Empty string:** encodes to `byte[0]`, decodes to `""`.
6. **Malformed UTF-8 bytes:** strict decoder must report an error; convenience decoder may apply replacement.
7. **Unmappable target:** `é` cannot be represented in US-ASCII without replacement.
8. **Chunk boundary:** split a multi-byte UTF-8 character across two reads and verify correct streaming.
9. **Charset mismatch:** UTF-8 bytes decoded as Latin-1 must be caught by expected code points.
10. **BOM:** decide whether to accept/strip leading `U+FEFF`.
11. **Source code encoding:** test compiling with `javac -encoding UTF-8` when source contains Vietnamese text.
12. **File I/O:** close resources and handle IOException, not just comparing Strings.

**For untrusted external payloads:** also check size limits, avoid excessively large parses, do not log raw private data, and handle decode errors explicitly. The difference between displaying garbled text with replacement and critical data requiring accuracy should be reflected directly in tests.

### 15.1. Shared Compile/Run Commands for the Examples

Each `*.java` program in this lesson has a `public class` matching its filename. If you save all six files in one directory, you can compile them together with JDK 17:

`�``bash
javac -encoding UTF-8 --release 17 Utf8RoundTripDemo.java CharsetMismatchDemo.java StrictCodingDemo.java ReaderWriterCharsetDemo.java Utf8BomDemo.java SplitUtf8Demo.java
`�``

Then run each class individually with `java <ClassName>` as instructed in each section. `--release 17` allows the `HexFormat` example to compile against the exact Java 17 API. If a project targets Java 8 or 11, replace utilities added after the target version (such as `HexFormat`), while the `StandardCharsets` encode/decode principles remain identical.

## 16. Practice Questions and Solutions

**Q1.** How do `String.length()` and `String.getBytes(StandardCharsets.UTF_8).length` differ?  
**Answer:** `String.length()` counts UTF-16 code units; the array length counts UTF-8 bytes. Non-ASCII characters can occupy multiple bytes, and non-BMP characters require two code units.

**Q2.** Is the sequence `C3 A9` one or two characters when properly decoded as UTF-8?  
**Answer:** One code point `U+00E9` (`é`), represented by two bytes.

**Q3.** Why does Java print byte `0xC3` as `-61`?  
**Answer:** `byte` is a signed 8-bit integer. The value -61 and the hex byte C3 share the same bit pattern.

**Q4.** Does `new String(bytes, ISO_8859_1)` always throw an error if the bytes are actually UTF-8?  
**Answer:** No. It can produce a String that is completely valid in Latin-1 yet wrong in terms of the original text meaning.

**Q5.** For the String `"Aé中🙂"`, how many UTF-16 code units, code points, and UTF-8 bytes are there?  
**Answer:** 5 code units, 4 code points, 10 bytes.

**Q6.** When decoding broken UTF-8, do `new String(bytes, UTF_8)` and a `CharsetDecoder` configured with REPORT behave differently?  
**Answer:** Yes. The convenience constructor can replace malformed byte sequences with `U+FFFD`; the strict decoder throws `MalformedInputException`.

**Q7.** Why can encoding `é` with US-ASCII produce the byte `?`?  
**Answer:** That character is not in the ASCII set. The convenience encoder replaces unrepresentable values; a strict encoder with REPORT throws `UnmappableCharacterException`.

**Q8.** Why shouldn't two blocks `{C3}` and `{A9}` be decoded separately into Strings and concatenated?  
**Answer:** Each block is an incomplete piece of a multi-byte character. Retain decoder state or assemble the full bytes before decoding.

**Q9.** Does the `-encoding UTF-8` option of `javac` make every `new String(bytes)` in the program use UTF-8?  
**Answer:** No. It only controls how the compiler reads `.java` files. Runtime encoding is still determined by the API being called.

**Q10.** How do `InputStream` and `InputStreamReader` differ?  
**Answer:** InputStream supplies bytes, while InputStreamReader uses a charset to decode bytes into UTF-16 code units for the Reader API.

**Q11.** Is the UTF-8 BOM `EF BB BF` guaranteed to be stripped automatically when using `new String(bytes, UTF_8)`?  
**Answer:** No. The lesson's example shows it can become `U+FEFF` inside the String; decide whether to strip or preserve it according to the protocol.

**Q12.** If two Strings look identical yet `equals` returns false, must it be due to using the wrong charset?  
**Answer:** No. It may be due to different Unicode normalization forms, control characters, whitespace characters, or other reasons. Inspect code points and the encoding at each boundary.

**Q13.** Should `new String(rawBinary, UTF_8)` be used to hold ZIP/image data and convert back to bytes?  
**Answer:** No. Binary data is not necessarily valid UTF-8; replacement can corrupt data. Keep `byte[]` or use a specified binary representation.

**Q14.** Is reading a 100 MB file with `Files.readString` always better than Reader streaming?  
**Answer:** No. Choose based on memory capacity and processing requirements: for large files, Reader streaming is usually more appropriate.

**Practice Exercise A — Code points:** Modify `Utf8RoundTripDemo` to add Vietnamese characters and another emoji, predicting `length`, `codePointCount`, and byte count before running.

**Practice Exercise B — Wrong encoding:** In `CharsetMismatchDemo`, switch the decoder to `US_ASCII` and test the data under the REPORT policy; explain the difference between malformed input and unmappable characters.

**Practice Exercise C — Strict decoder:** Add the valid UTF-8 byte sequence `E4 B8 AD` for `中` and a sequence missing a continuation byte. Confirm the strict decoder accepts only the valid sequence.

**Practice Exercise D — Files:** Replace `source` in `ReaderWriterCharsetDemo` with a string containing ASCII, Vietnamese, and emoji. Measure the file size and verify that the read text equals the source.

**Practice Exercise E — Stream chunks:** Simulate receiving a UTF-8 string in small blocks, then use `InputStreamReader` or a stateful `CharsetDecoder` to reconstruct the String accurately without silently replacing characters.

**Practice Exercise F — BOM and formats:** Read a UTF-8 file with a BOM created by another tool, check the first code point, and decide the policy per the file specification rather than stripping BOM everywhere.

## 17. Official Java Documentation

- [Java SE 17 — Charset](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/Charset.html): encoding/decoding and character set lookup.
- [Java SE 17 — StandardCharsets](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8, UTF-16, ISO-8859-1, US-ASCII.
- [Java SE 17 — CharsetDecoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetDecoder.html) and [CharsetEncoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetEncoder.html): error actions and strict transcoding APIs.
- [Java SE 17 — String](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): `getBytes(Charset)`, constructors from byte arrays, `codePointCount`.
- [Java SE 17 — InputStreamReader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStreamReader.html) and [OutputStreamWriter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/OutputStreamWriter.html): bridges between byte streams and character streams.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): reading/writing files with charsets.
- [JEP 400 — UTF-8 by Default, Java 18](https://openjdk.org/jeps/400): default charset policy since Java 18 and why explicit charsets should still be specified at boundaries.
- [Java SE 17 — HexFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html): formatting hex bytes when debugging.

**Takeaway:** `byte[]` is just bytes; `String` is text in UTF-16 code units; `Charset` is the **mandatory rule** to convert meaningfully between them. Encode with `text.getBytes(StandardCharsets.UTF_8)` and decode with `new String(bytes, StandardCharsets.UTF_8)` when the contract is UTF-8; for data requiring strict accuracy, use strict encoders/decoders. Do not confuse byte counts with `char`/code point counts, do not decode UTF-8 in chunks that cut across characters, and do not rely on the implicit default charset when exchanging data across systems.