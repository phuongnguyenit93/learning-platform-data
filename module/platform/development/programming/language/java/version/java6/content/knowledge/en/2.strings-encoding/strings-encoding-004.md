# String.getBytes with an Explicit Charset

## 1. Going from String to Bytes Requires a Convention

`String` holds character data in Java. Files, packets, and many protocols operate on bytes. To convert from a string to bytes, you must choose how characters are represented as byte values — that is the role of the **character set (`Charset`)**.

```text
String --encode using Charset--> byte[]
byte[] --decode using Charset--> String
```

Both sides must agree on the charset according to the data contract. Using the same string with different charsets can produce different byte sequences; using the right bytes but decoding with the wrong charset can also produce wrong content.

Here, "encoding" means converting character representations, not security encryption. `getBytes` does not obscure content, does not hash, and does not produce Base64.

This lesson uses Java 17+ to illustrate practices that remain relevant today. The overload taking `Charset` has existed since Java 6; `StandardCharsets` has existed since Java 7 and is the convenient approach in modern Java.

## 2. Using the Overload Taking Charset

Example where a `String text` variable already exists:

```java
byte[] bytes = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

This states explicitly that the output data uses UTF-8. The receiver reconstructs the string using the same convention:

```java
String restored = new String(bytes, java.nio.charset.StandardCharsets.UTF_8);
```

`getBytes(Charset)` returns a new byte array; it does not modify the `String` content. If `text` is `null`, the instance call throws `NullPointerException`. Passing a `null` `Charset` does not mean "use default" either.

Constants such as `StandardCharsets.UTF_8`, `US_ASCII`, or `ISO_8859_1` avoid writing charset names as strings everywhere. These standard charsets are guaranteed to be supported by the Java platform. See [StandardCharsets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html).

There is no need to catch `UnsupportedEncodingException` for the call taking `Charset`. If a charset name comes from external configuration, validate it using the appropriate lookup API and handle invalid/unsupported names at the configuration boundary; do not silently fall back to another charset.

## 3. Why Still Specify the Charset Explicitly?

The no-argument call:

```java
byte[] implicit = text.getBytes();
```

uses the JVM's default charset. Modern Java defaults to UTF-8, yet variation across implementations and environments must be checked against the actual JDK.

Being explicit remains valuable even when the default is also UTF-8:

- The file/protocol contract is visible directly in the code.
- It does not depend on a default setting elsewhere.
- Reading it back or integrating with another system shares the same clear convention.
- Maintainers do not have to infer behavior from the host machine or JDK version.

Do not claim that `getBytes()` always uses some legacy Windows-specific charset, nor claim that everything in Java uses the same charset just because the JVM defaults to UTF-8. Those are overly broad statements. See [default Charset](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html#defaultCharset()).

The choice of charset must follow the format/protocol. UTF-8 is usually appropriate for Unicode text, but if you are communicating with a format that requires a specific charset, comply with that requirement rather than changing it based on one side's preference.

## 4. Byte Count Does Not Equal String Length

In Java APIs, `String.length()` counts UTF-16 code units, not UTF-8 bytes, and not necessarily the number of characters the user sees.

Consider the string with content `Aé😀`:

| Element | Code Point | UTF-16 Unit Count | UTF-8 Bytes |
| --- | --- | --- | --- |
| `A` | U+0041 | 1 | `41` |
| `é` | U+00E9 | 1 | `C3 A9` |
| `😀` | U+1F600 | 2 | `F0 9F 98 80` |

The entire string has 4 UTF-16 units, 3 code points, and 7 UTF-8 bytes.

Therefore:

- Do not allocate a byte buffer sized solely by `text.length()` and assume it is always enough.
- If a protocol requires payload length in bytes, measure `bytes.length` of the actual data sent.
- Do not arbitrarily slice a UTF-8 sequence between the bytes of a single character.
- Do not cast each `char` to `byte` as a substitute for an encoder.

Internal storage optimizations the JVM uses for `String` do not change the `length()` contract or output charset rules. Do not treat `getBytes(UTF_8)` as directly grabbing the object's internal memory.

## 5. Choosing the Right Charset Is Not Enough if Data Is Unrepresentable

UTF-8 can represent valid Unicode characters. US-ASCII only represents a narrower set, so characters like `é` or emoji cannot be encoded faithfully as ASCII.

An easily overlooked point: `String.getBytes(Charset)` replaces malformed or unmappable input with the charset's replacement byte(s). It does not automatically throw an error for every case of data loss.

Illustrative example:

```java
byte[] bytes = text.getBytes(java.nio.charset.StandardCharsets.US_ASCII);
```

If `text` contains non-ASCII characters, the call can still return a byte array, yet it no longer represents the original content intact. Decoding it back with ASCII cannot recover the replaced characters.

Even a `String` itself can contain invalid lone surrogates, such as a high surrogate without an accompanying low surrogate. When such cases must be detected, do not merely pick UTF-8 and assume all input data is valid.

For the error-replacement contract, see [String.getBytes(Charset)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#getBytes(java.nio.charset.Charset)).

### When Is CharsetEncoder Needed?

If data must be preserved or invalid input must be rejected, use `CharsetEncoder` with a report error policy:

```java
var encoder = java.nio.charset.StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
        .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT);
```

This is an encoder setup snippet, not a standalone program. `MalformedInput` refers to malformed character data; `UnmappableCharacter` refers to valid characters that the target charset cannot represent.

An encoder is stateful and must not be shared concurrently across threads by default. `Charset` can be shared, whereas encoders must be managed appropriately. See [CharsetEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html).

## 6. Complete Example: Bytes, Round-Trip, and Encoding Errors

File `ExplicitCharsetDemo.java`:

```java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public final class ExplicitCharsetDemo {
    public static void main(String[] args) {
        String text = "A\u00E9\uD83D\uDE00";
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);

        System.out.println("utf16Units=" + text.length());
        System.out.println("codePoints=" + text.codePointCount(0, text.length()));
        System.out.println("utf8Bytes=" + utf8.length);
        System.out.println("hex="
                + HexFormat.ofDelimiter(" ").withUpperCase().formatHex(utf8));
        System.out.println("utf8RoundTrip="
                + text.equals(new String(utf8, StandardCharsets.UTF_8)));
        System.out.println("wrongCharsetRoundTrip="
                + text.equals(new String(utf8, StandardCharsets.ISO_8859_1)));

        byte[] ascii = text.getBytes(StandardCharsets.US_ASCII);
        System.out.println("asciiRoundTrip="
                + text.equals(new String(ascii, StandardCharsets.US_ASCII)));

        reportStrict("asciiStrict", text, StandardCharsets.US_ASCII);
        reportStrict("malformedStrict", "\uD800", StandardCharsets.UTF_8);
    }

    private static void reportStrict(String label, String text, Charset charset) {
        try {
            charset.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(text));
            System.out.println(label + "=OK");
        } catch (CharacterCodingException failure) {
            System.out.println(label + "=" + failure.getClass().getSimpleName());
        }
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 ExplicitCharsetDemo.java
java ExplicitCharsetDemo
```

Stdout:

```text
utf16Units=4
codePoints=3
utf8Bytes=7
hex=41 C3 A9 F0 9F 98 80
utf8RoundTrip=true
wrongCharsetRoundTrip=false
asciiRoundTrip=false
asciiStrict=UnmappableCharacterException
malformedStrict=MalformedInputException
```

The string is written with Unicode escapes so it does not depend on how an editor saves `é` and emoji characters. The runtime content is still `Aé😀`.

Explanation of each group:

1. **Sizes:** 4 UTF-16 units, 3 code points, yet 7 UTF-8 bytes.
2. **Same charset:** encoding and decoding with UTF-8 restores the exact valid original string.
3. **Wrong charset:** reading UTF-8 bytes as ISO-8859-1 produces different content; a decoding operation that throws no exception can still violate the contract.
4. **Data loss:** encoding with ASCII via `getBytes(Charset)` fails to preserve the original string.
5. **Strict error reporting:** the ASCII encoder rejects unmappable characters; the UTF-8 encoder rejects a lone surrogate.

`HexFormat` only helps display bytes as hex numbers and plays no part in character encoding. The program prints only ASCII/hex output so verifying stdout does not depend on the terminal's ability to render emoji.

## 7. Applying at File and Network Boundaries

### When You Have a String and Need Bytes

```java
byte[] payload = message.getBytes(java.nio.charset.StandardCharsets.UTF_8);
output.write(payload);
```

This illustrative snippet assumes `String message` and an `OutputStream output` already exist. It does not open or close the stream itself. The calling scope must determine who owns the stream, when to flush/close, and how to handle I/O errors.

If a protocol has a charset field, the declared value must match the actual bytes. `getBytes(UTF_8)` does not automatically attach an HTTP header or charset metadata to any format.

### When Writing Large Text

`getBytes` allocates an array holding the entire result. For very large text or data arriving incrementally, you may need streaming write/encode mechanisms instead of creating another large array for the entire content.

A `Writer` or encoder also needs an appropriate charset and error policy; switching to another API does not eliminate this decision. When using an encoder incrementally, respect its state and input boundaries rather than encoding isolated chunks arbitrarily.

### When the Data Is Actually Binary

Do not turn an image, ZIP archive, or arbitrary bytes into a `String` using UTF-8 merely to hold it, expecting `getBytes(UTF_8)` to recover the exact bytes. Binary data may not be valid UTF-8 sequences and may be altered by replacement during decoding.

Keep binary data as bytes; if a text representation is required for it, choose an appropriate format such as Base64 per the transmission contract. Charset and Base64 solve two different problems.

## 8. Common Mistakes and Warning Signs

| Mistake | Consequence / How to Check |
| --- | --- |
| Encoding as UTF-8 but decoding with another charset | Wrong content even though every step completes; compare hex bytes and charsets on both sides |
| Using `text.length()` as byte length | Wrong when multi-byte characters exist; measure from the encoded payload |
| Using ASCII for text needing accents/emoji | Characters can be replaced; use a reporting encoder when data loss is forbidden |
| Calling `bytes.toString()` to read content | Does not decode the byte array; use `new String(bytes, charset)` for text |
| Calling `getBytes` on null | `NullPointerException`; define the missing-data policy beforehand |
| "Fixing garbled text" by guessing encodes/decodes across multiple charsets | Can further corrupt data; locate the exact step using the wrong charset |
| Assuming an explicit charset normalizes Unicode | Different code point sequences can still produce different bytes even when they look alike |

If bytes have already lost information due to replacement, switching to UTF-8 at the final step cannot recover the original data. You must fix the boundary where the wrong conversion occurred and re-read intact source data if available.

A successful round-trip is useful evidence for the test string under the chosen charset; it does not prove that all future data, all Unicode forms, or every communicating party follows the contract.

## 9. Self-Practice

1. Change the string to `"ABC"`; predict `length()` and the UTF-8 byte count, then run to confirm.
2. Keep the accented/emoji string, change the target charset to ASCII, and explain why `getBytes` still returns a result.
3. For a protocol with a payload length field, state whether to use `String.length()` or `byte[].length` and at what stage.
4. Distinguish three errors: wrong charset, unmappable character, and malformed surrogate input.
5. Choose an error policy for exporting data that must be preserved: replace, ignore, or report; explain your decision.
