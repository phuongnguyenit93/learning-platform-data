# The Boundary Between Bytes, Characters, and Text Data

A file or packet carries bytes. An application that wants to read text must interpret those bytes according to an encoding rule. Once you have a `String`, you work with code units and code points, not directly with the byte count on the wire.

Recognizing this boundary prevents corrupted Vietnamese text, broken emoji, and data loss when turning binary content into strings.

## 1. Three Layers to Distinguish

```text
byte[] in file/on the wire
        |
        | decode using charset
        v
String: sequence of UTF-16 code units
        |
        | interpret code points and text
        v
content used by the program/user
```

The reverse direction is encoding: `String` is converted into bytes using the chosen charset.

| Layer | Common Units | Appropriate Question |
| --- | --- | --- |
| Binary data | Byte | How many bytes have been received? |
| Java String | UTF-16 code unit, Unicode code point | Where does the String index point? |
| Displayed text | User-perceived character cluster | How many characters does the user see? |

A byte has 8 bits. Java's `byte` type is signed, yet when inspecting encoded data it is typically shown in hex to clearly see each 8-bit pattern. A negative value when printing a `byte[]` element does not mean the encoded data is corrupted.

Java's `char` is a UTF-16 code unit and does not always correspond to a complete Unicode character. A code point outside the BMP, such as the emoji in the example, requires a surrogate pair of two `char`s.

See [String representation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html) and [Charset concepts](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html).

## 2. Do Not Attach One "Length" Number to Every Layer

Consider a string of three code points:

```text
A
ế  (U+1EBF)
😀 (U+1F600)
```

With the proper representation of those code points:

| Measurement | Result |
| --- | --- |
| Number of String UTF-16 code units | `4` |
| Number of Unicode code points | `3` |
| Number of bytes when UTF-8 encoded | `8` |

UTF-8 breakdown:

```text
A    -> 41
ế    -> e1 ba bf
😀   -> f0 9f 98 80
```

Therefore:

```java
text.length()
```

is not the number of bytes that `text.getBytes(StandardCharsets.UTF_8)` produces.

Even the code point count does not always equal the number of user-perceived characters. An accented letter can be represented by a precomposed code point or a base letter followed by combining marks. That belongs to a higher text-processing layer; you should not use `length()` to enforce every UI limit without defining the unit.

The UTF-16 descriptions here describe the API-level contract, not a claim that every JDK must store every `String` with the same internal array layout.

## 3. Charset Lives at the Conversion Boundary

Two operations have opposite directions:

```java
byte[] encoded = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(encoded, StandardCharsets.UTF_8);
```

This is an illustrative snippet assuming `text` already exists; the full program is below.

- `getBytes` encodes a string into bytes.
- The `String(byte[], Charset)` constructor decodes bytes into a string.
- The charset name must match the contract of the writer/sender.

A `byte[]` does not carry an inherent label saying "this is UTF-8". The contract may live in a file format, protocol, or configuration. Do not infer the charset solely from a file extension or from whether one decoding attempt throws an exception.

Once converted to a `String`, the content has no "original charset" attribute you can extract to undo everything that happened. A charset will again need to be chosen when writing the string out to a new byte representation.

## 4. Complete Example: Measuring and Checking Each Boundary

Create the file `TextBoundaryDemo.java`:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import java.util.stream.Collectors;

public class TextBoundaryDemo {
    public static void main(String[] args) throws Exception {
        String text = "A\u1EBF\uD83D\uDE00";
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
        System.out.println("utf16.units=" + text.length());
        System.out.println("code.points=" + text.codePointCount(0, text.length()));
        System.out.println("utf8.bytes=" + utf8.length);
        System.out.println("utf8.hex=" + HexFormat.ofDelimiter(" ").formatHex(utf8));
        String decoded = new String(utf8, StandardCharsets.UTF_8);
        System.out.println("decoded.points=" + points(decoded));
        System.out.println("roundtrip=" + text.equals(decoded));

        String wrong = new String(utf8, StandardCharsets.ISO_8859_1);
        System.out.println("wrong.length=" + wrong.length());
        System.out.println("wrong.points=" + points(wrong));

        byte[] malformed = {(byte) 0xC3, 0x28};
        System.out.println("replacement.points="
                + points(new String(malformed, StandardCharsets.UTF_8)));
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(malformed));
        } catch (CharacterCodingException e) {
            System.out.println("strict=" + e.getClass().getSimpleName());
        }

        StringBuilder result = new StringBuilder();
        try (Reader reader = new InputStreamReader(
                new ByteArrayInputStream(utf8), StandardCharsets.UTF_8)) {
            char[] buffer = new char[2];
            int count;
            while ((count = reader.read(buffer)) != -1) {
                result.append(buffer, 0, count);
            }
        }
        System.out.println("reader.roundtrip=" + text.contentEquals(result));
    }

    private static String points(String text) {
        return text.codePoints()
                .mapToObj(cp -> String.format("U+%04X", cp))
                .collect(Collectors.joining(" "));
    }
}
```

The code uses Unicode escapes so the example source does not depend on typing emoji directly. The code point and hex output also uses ASCII characters, making it easy to verify even when the terminal does not render Vietnamese properly.

Auxiliary APIs in the example such as `HexFormat` belong to modern JDKs; this lesson practices the concepts on JDK 17+ rather than claiming all of the code is Java 6 syntax/API.

### Compile and Run

Save the file as UTF-8 without BOM. Open a terminal in the directory containing the code, with `javac` and `java` in `PATH`:

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -d out TextBoundaryDemo.java
java -cp out TextBoundaryDemo
```

Verified stdout on Microsoft OpenJDK 21.0.9:

```text
utf16.units=4
code.points=3
utf8.bytes=8
utf8.hex=41 e1 ba bf f0 9f 98 80
decoded.points=U+0041 U+1EBF U+1F600
roundtrip=true
wrong.length=8
wrong.points=U+0041 U+00E1 U+00BA U+00BF U+00F0 U+009F U+0098 U+0080
replacement.points=U+FFFD U+0028
strict=MalformedInputException
reader.roundtrip=true
```

## 5. Interpreting Three Types of Decoding Results

### 5.1. Right Charset, Valid Bytes

`roundtrip=true` shows that the sample string encoded as UTF-8 and decoded back as UTF-8 yields the original content.

This is evidence for the example's valid input, not a law that every `String → byte → String` conversion is lossless. The target charset may not be able to represent the content, or the `String` may contain invalid surrogate units.

### 5.2. Wrong Charset Yet Still Produces a String

`wrong.length=8` and the `wrong.points` list prove that the same eight bytes were interpreted as different content when ISO-8859-1 was chosen.

This pass did not throw an error. Technical success in decoding does not prove you chose the right charset. A character map may accept those bytes as valid while producing text that does not match the sender's intent.

If text displays incorrectly, inspect the very first byte-to-string boundary. Do not arbitrarily convert through multiple charsets in sequence without identifying which step went wrong and whether the original bytes are still preserved.

### 5.3. Bytes Invalid for the Chosen Charset

The sequence `c3 28` is not valid UTF-8: the first byte requires a continuation byte, which the second byte does not satisfy.

The `String(byte[], Charset)` constructor replaces malformed input with the replacement character. In stdout:

```text
U+FFFD U+0028
```

U+FFFD is REPLACEMENT CHARACTER, while U+0028 is the left parenthesis.

When malformed data must be detected, use `CharsetDecoder` with the `REPORT` action. The example receives `MalformedInputException` instead of silently introducing replacement characters into the data. See [CharsetDecoder and error-handling policies](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html).

Two kinds of issues must be distinguished: bytes invalid under the charset, and valid bytes interpreted under a charset that disagrees with the contract. Strict mode detects the first kind; it cannot verify the textual meaning of the second kind.

## 6. Stream Read Boundaries Are Not Character Boundaries

A UTF-8 character can consist of multiple bytes. Each read from a file or network may end in the middle of the byte sequence of a single code point.

An error-prone approach:

```text
read first byte chunk -> new String(chunk 1, UTF_8)
read second byte chunk -> new String(chunk 2, UTF_8)
concatenate the two strings
```

If the split falls inside a UTF-8 sequence, each independent decode may treat the incomplete portion as an error. Concatenating the strings afterward does not recover bytes that were already replaced.

`InputStreamReader` in the program acts as a bridge with a decoder between a byte stream and a character stream. It preserves decoding state across read calls. See [InputStreamReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html).

The `char[2]` buffer in the example does not promise that each read yields a complete word, line, code point, or character cluster. The loop appends the exact number of units received to keep the string intact. If you need to process per code point or per line, choose the appropriate step after the decoding boundary.

When using `CharsetDecoder` directly across multiple `ByteBuffer`s, retain unprocessed trailing bytes and follow the full decode/end-of-input/flush lifecycle. Do not treat each buffer as a separate document when they are simply parts of the same stream.

## 7. Text Also Has Structure Above the Encoding Layer

Only after decoding correctly can you interpret text according to its format:

```text
HTTP/file bytes
    -> decode
    -> String/characters
    -> parse JSON, CSV, or another format
    -> business data
```

The charset answers "which characters do these bytes represent?". The format parser answers "which fields and values do these characters form?". A document can be valid UTF-8 yet syntactically invalid JSON; a valid JSON document can also contain invalid business values.

Likewise, escapes inside JSON and UTF-8 encoding are two separate layers. Do not fix decoding bugs by arbitrarily altering backslashes or format escapes.

## 8. Binary Data Does Not Automatically Become Text

Images, ZIP archives, compressed data, and hash digests can be arbitrary byte sequences. Calling `new String(bytes, UTF_8)` on them does not create a guaranteed recoverable storage format.

When binary data must pass through a text channel, use a representation designed for that purpose, such as hex or Base64, and decode it back according to the same convention. Base64 is a data representation, not security encryption.

Hex in the program lets us see exact UTF-8 bytes; it does not change the charset of the original content.

## 9. Applying at I/O Boundaries

| Scenario | Rule to Lock Down |
| --- | --- |
| Reading a text file | File charset and policy for malformed bytes |
| Sending text as bytes | Output charset and content representability |
| Packet size limits | Count bytes after encoding, do not use String.length |
| Slicing strings by index | Know indices are UTF-16 units; avoid splitting surrogates |
| Processing network data chunks | Preserve decoding state across chunk boundaries |
| Storing binary bytes in a text field | Use an appropriate binary-to-text representation |

For APIs with overloads that omit the charset, read the contract to see what default they choose. At data boundaries with a clear convention, passing an explicit charset lets readers see the contract immediately and makes results reproducible.

Source file charset, application data charset, and terminal stdout rendering are three configurations that can differ. A display issue alone is not enough to conclude the in-memory `String` is wrong; printing code points/hex as in the example helps isolate the layer.

## 10. Self-Check

1. Why does the sample string have `length()=4` while its UTF-8 encoding has `8` bytes?
2. Why does decoding with ISO-8859-1 throw no error yet still produce wrong content?
3. Where does U+FFFD in the example come from, and why should you preserve original bytes when investigating?
4. Why should you not decode each byte chunk read from the network independently?
5. What must be clarified before implementing a "100-character" limit?

At every step, name the right unit and conversion: **bytes are decoded into characters; characters are parsed into text data; text is encoded into bytes when output externally**.
