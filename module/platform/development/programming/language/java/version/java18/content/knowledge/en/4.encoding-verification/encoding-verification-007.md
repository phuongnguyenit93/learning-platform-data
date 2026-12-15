# Verifying Differences Between Replacement APIs and Exception-Reporting APIs

## 1. Objective: Knowing Whether an API Replaces, Drops, or Rejects Data

In the **JAVA_VERSION_JAVA18** module, Java 18 standardizes UTF-8 as the default charset for many Java APIs under [JEP 400](https://openjdk.org/jeps/400). This gives source code and text data more consistent behavior on modern JDKs. However, UTF-8 by default neither makes all bytes valid nor guarantees that every Java character can be represented in every target charset.

This lesson belongs to the **Encoding Verification** chapter. The focus is on distinguishing two groups of APIs:

- **String convenience APIs** such as `new String(bytes, charset)` and `text.getBytes(charset)` replace invalid byte sequences or unmappable characters with the charset's default replacement value. They do not throw `CharacterCodingException` to signal that content was altered.
- **Controlled NIO Charset APIs** such as `CharsetDecoder` and `CharsetEncoder` let you choose `REPORT`, `REPLACE`, or `IGNORE`. When set to `REPORT`, errors are surfaced as `CharacterCodingException` (or a subclass) so the application decides how to handle them.

Three issues must be kept separate:

1. **Malformed input:** input data does not form a valid code sequence in the charset. For example, UTF-8 bytes `C3 28`, or a Java `String` containing a lone high surrogate.
2. **Unmappable character:** source data is valid, yet the target charset cannot represent that character. For example, encoding emoji `🚀` into ISO-8859-1.
3. **Replacing or ignoring data:** an API may silently substitute a replacement character/byte (`REPLACE`) or drop the invalid portion (`IGNORE`). This is intentional policy behavior, not proof that the original data was preserved.

After this lesson, you will be able to identify when an API replaces automatically versus when it throws an exception, inspect replacement values, and choose the right policy for your data contract.

## 2. Two Conversion Directions and Two Error Categories

### 2.1. Decoding: Bytes to String

In the decoding direction, the source is `byte[]` and the target is `String`:

```text
byte[]  ── CharsetDecoder ──>  String
  │                              │
  │ malformed byte sequence      │ decoded code points
  │                              │
  └──── REPORT / REPLACE / IGNORE┘
```

For instance, `C3 A9` is valid UTF-8 for U+00E9 (`é`). However, `C3 28` is invalid: `C3` starts a two-byte sequence, whereas `28` is not a continuation byte.

### 2.2. Encoding: String to Bytes

In the encoding direction, the source is `String` (UTF-16 code units) and the target is `byte[]`:

```text
String  ── CharsetEncoder ──>  byte[]
  │                              │
  │ lone surrogate               │ character absent in target charset
  │                              │
  └──── REPORT / REPLACE / IGNORE┘
```

Two distinct scenarios exist:

- **Malformed UTF-16 input:** the String contains an unpaired high or low surrogate. For example, a standalone high surrogate U+D800.
- **Unmappable character:** the String holds a valid code point, yet the target charset has no representation for it. For example, `🚀` is valid U+1F680 yet cannot be represented in ISO-8859-1.

Do not lump these two errors together: `CharsetEncoder` provides separate settings via `onMalformedInput` and `onUnmappableCharacter`.

## 3. String APIs Silently Replace Invalid Data

### 3.1. `new String(bytes, charset)`

This constructor decodes bytes using the specified charset. Upon encountering malformed or unmappable input, it replaces the invalid portion with the charset's default replacement string. For UTF-8, the default replacement character is U+FFFD (REPLACEMENT CHARACTER, typically rendered as `�`).

```java
import java.nio.charset.StandardCharsets;

byte[] malformed = {(byte) 0xC3, 0x28};

// Convenience API: replaces invalid byte with U+FFFD, then continues with '('.
String replaced = new String(malformed, StandardCharsets.UTF_8);

// Expected code points: U+FFFD U+0028
System.out.println(replaced.codePoints()
        .mapToObj(cp -> String.format("U+%04X", cp))
        .toList());
```

The result is a usable String, yet it no longer faithfully represents the input bytes. If you merely print the string to a terminal, `�` may render as a box or be obscured by the font; inspecting code points is much clearer.

### 3.2. `String.getBytes(charset)`

This method encodes a String using the specified charset. If a character cannot be encoded or the string contains invalid surrogates, the API replaces the invalid part with the charset's default replacement byte sequence.

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

String rocket = "🚀";

// ISO-8859-1 cannot represent U+1F680.
byte[] replacedBytes = rocket.getBytes(StandardCharsets.ISO_8859_1);

System.out.println(HexFormat.of().formatHex(replacedBytes));
System.out.println(HexFormat.of().formatHex(
        StandardCharsets.ISO_8859_1.newEncoder().replacement()));
```

With the standard ISO-8859-1 encoder on modern JDKs, the default replacement byte is typically `3f` (the `?` character). The example prints both the output bytes and the encoder's replacement to verify the active policy instead of guessing from terminal output.

`String.getBytes(charset)` offers no parameter to request throwing an exception. When unrepresentable data must be rejected, use `CharsetEncoder` configured with `REPORT`.

### 3.3. Replacement Differs from Preservation

Suppose UTF-8 input is `C3 28`. After `new String(bytes, UTF_8)`, the application receives U+FFFD and `(`. If it writes this String out as UTF-8, it produces valid UTF-8 bytes for U+FFFD and `(`; the original invalid bytes are gone.

Similarly, if an emoji is encoded to ISO-8859-1 with `getBytes`, the character may be replaced with `?`. Reading back byte `3F` offers no way to tell whether the original character was `🚀`, `漢`, or some other code point. **A single replacement can cause irreversible information loss.**

## 4. `CharsetDecoder` and `CharsetEncoder`: Choosing Policies Explicitly

Decoder/encoder instances provide three error actions:

| Policy | Behavior | When appropriate |
| --- | --- | --- |
| `CodingErrorAction.REPORT` | Reports errors; decoding/encoding stops with `CharacterCodingException` | Data validation, imports, protocols, data requiring preservation |
| `CodingErrorAction.REPLACE` | Substitutes the invalid portion with a replacement value | Display systems or pipelines with an approved replacement policy |
| `CodingErrorAction.IGNORE` | Drops the invalid portion and continues | Only when the contract permits losing invalid data |

Newly created `CharsetDecoder` and `CharsetEncoder` instances default to `REPORT`. Even so, configure policies explicitly in critical code so readers know how errors are handled.

### 4.1. Strict Decoding with `REPORT`

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

`decode(ByteBuffer)` decodes the entire buffer as complete input. If malformed input exists and the policy is `REPORT`, it throws `MalformedInputException` (a subclass of `CharacterCodingException`). Data is not silently replaced with U+FFFD.

### 4.2. Strict Encoding with `REPORT`

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static byte[] encodeStrict(String text)
        throws CharacterCodingException {
    ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(text));

    byte[] bytes = new byte[encoded.remaining()];
    encoded.get(bytes);
    return bytes;
}
```

With UTF-8, every Unicode scalar value is representable. Still, a Java `String` may contain a lone surrogate, which does not form a valid Unicode scalar value. A strict encoder reports `MalformedInputException` instead of replacing that character.

If ISO-8859-1 is used to encode `🚀`, the encoder throws `UnmappableCharacterException`: the source code point is valid, yet the target charset cannot represent it.

## 5. Program Verifying Both Replacement and Exceptions

The class below reproduces three cases: malformed UTF-8 bytes, a character unmappable in ISO-8859-1, and a lone surrogate in a String. The program requires no external libraries and uses APIs available long before Java 18 that still apply on modern JDKs.

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.charset.UnmappableCharacterException;
import java.util.HexFormat;
import java.util.Locale;

public final class CodingErrorPolicyLab {
    public static void main(String[] args) throws Exception {
        byte[] malformedUtf8 = {(byte) 0xC3, 0x28};

        // String API replaces invalid bytes with the replacement character.
        String viaString = new String(
                malformedUtf8, StandardCharsets.UTF_8);
        show("STRING_DECODE_CODE_POINTS", codePoints(viaString));

        // REPORT decoder rejects the exact same bytes.
        try {
            decodeStrict(malformedUtf8, StandardCharsets.UTF_8);
            throw new AssertionError("Strict decoder accepted invalid bytes");
        } catch (MalformedInputException expected) {
            show("DECODER_REPORT", "MALFORMED_INPUT");
        }

        // REPLACE and IGNORE decoders demonstrate two distinct policies.
        String withReplace = decodeWithAction(
                malformedUtf8, CodingErrorAction.REPLACE);
        String withIgnore = decodeWithAction(
                malformedUtf8, CodingErrorAction.IGNORE);
        show("DECODER_REPLACE", codePoints(withReplace));
        show("DECODER_IGNORE", codePoints(withIgnore));

        // Valid character that cannot be represented in ISO-8859-1.
        String rocket = "🚀";
        byte[] viaGetBytes = rocket.getBytes(StandardCharsets.ISO_8859_1);
        show("GET_BYTES_REPLACEMENT", hex(viaGetBytes));
        show("ISO_ENCODER_REPLACEMENT",
                hex(StandardCharsets.ISO_8859_1.newEncoder().replacement()));

        try {
            encodeStrict(rocket, StandardCharsets.ISO_8859_1);
            throw new AssertionError("Strict encoder encoded rocket");
        } catch (UnmappableCharacterException expected) {
            show("ENCODER_REPORT", "UNMAPPABLE_CHARACTER");
        }

        // String containing a high surrogate without an accompanying low surrogate.
        String loneSurrogate = String.valueOf((char) 0xD800);
        byte[] surrogateReplacement =
                loneSurrogate.getBytes(StandardCharsets.UTF_8);
        show("SURROGATE_GET_BYTES_REPLACEMENT",
                hex(surrogateReplacement));

        try {
            encodeStrict(loneSurrogate, StandardCharsets.UTF_8);
            throw new AssertionError("Strict encoder accepted lone surrogate");
        } catch (MalformedInputException expected) {
            show("SURROGATE_ENCODER_REPORT", "MALFORMED_INPUT");
        }
    }

    private static String decodeStrict(byte[] bytes, Charset charset)
            throws CharacterCodingException {
        return charset.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    private static String decodeWithAction(byte[] bytes,
            CodingErrorAction action) throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(action)
                .onUnmappableCharacter(action)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    private static byte[] encodeStrict(String text, Charset charset)
            throws CharacterCodingException {
        ByteBuffer encoded = charset.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(text));

        byte[] bytes = new byte[encoded.remaining()];
        encoded.get(bytes);
        return bytes;
    }

    private static String codePoints(String text) {
        StringBuilder result = new StringBuilder();
        text.codePoints().forEach(cp -> {
            if (result.length() > 0) result.append(' ');
            result.append(String.format(Locale.ROOT, "U+%04X", cp));
        });
        return result.toString();
    }

    private static String hex(byte[] bytes) {
        return HexFormat.of().withUpperCase().formatHex(bytes);
    }

    private static void show(String key, String value) {
        System.out.println(key + "=" + value);
    }
}
```

Compile and run on JDK 18 or newer:

```bash
javac -encoding UTF-8 CodingErrorPolicyLab.java
java CodingErrorPolicyLab
```

Outputs to compare:

| Label | Meaning |
| --- | --- |
| `STRING_DECODE_CODE_POINTS` | Contains U+FFFD and U+0028: String constructor replaced invalid byte. |
| `DECODER_REPORT` | Strict decoder threw `MalformedInputException`. |
| `DECODER_REPLACE` | Decoder replaced invalid portion with replacement string. |
| `DECODER_IGNORE` | Decoder dropped invalid bytes, potentially losing content. |
| `GET_BYTES_REPLACEMENT` | Replacement byte when `🚀` cannot be represented in ISO-8859-1. |
| `ENCODER_REPORT` | Strict encoder threw `UnmappableCharacterException`. |
| `SURROGATE_ENCODER_REPORT` | Strict encoder rejected lone surrogate with `MalformedInputException`. |

The program prints each charset's actual replacement bytes instead of assuming every charset uses the same replacement sequence.

## 6. Properly Understanding Both Encoder and Decoder Exceptions

### 6.1. `MalformedInputException`

This exception occurs when input is invalid in the representation expected by the decoder/encoder:

- UTF-8 decoder receives `C3 28`: a two-byte leading byte followed by a non-continuation byte.
- UTF-8 encoder receives a `String` containing a standalone high surrogate U+D800: UTF-16 sequence lacks a valid surrogate pair.

Both are malformed input, yet one fails at the byte level and the other at the UTF-16 code-unit level.

### 6.2. `UnmappableCharacterException`

This exception occurs when an encoder receives a valid source character that the target charset cannot represent. For instance, `🚀` is a valid Unicode scalar value, yet ISO-8859-1 has no corresponding byte.

Do not use `MalformedInputException` to describe every encoding failure. The two exceptions separate corrupted source data from target charset limitations.

### 6.3. Why Does a UTF-8 Decoder Typically Report Malformed Rather Than Unmappable?

UTF-8 can represent all Unicode scalar values. For a UTF-8 decoder, structurally invalid byte sequences are `malformed input`. For a UTF-8 encoder, a valid character cannot be unmappable; the problem is instead malformed UTF-16 such as a lone surrogate.

`UnmappableCharacterException` is more readily observed when choosing a target charset with a limited character repertoire, such as ISO-8859-1.

## 7. When Should You Use REPLACE, REPORT, or IGNORE?

| Context | Appropriate policy | Reason |
| --- | --- | --- |
| Receiving data from APIs or files needing preservation | `REPORT` | Reject invalid data so content is not silently altered. |
| User input needing readable display | `REPLACE` with tracking | Can show valid portions, yet must notify or record that replacement occurred. |
| Logs/telemetry with an explicit drop-invalid-bytes policy | `IGNORE` only when approved | Dropping data is lossy; do not use as a general default. |
| Converting to a restricted target charset | `REPORT` or specified fallback rules | Avoid silently turning characters into `?`. |
| Validating a file/protocol with a UTF-8 contract | `REPORT` | Confirm bytes truly conform to UTF-8. |

`REPLACE` is useful when a product has a policy for displaying corrupted data, yet log the replacement count or error positions if auditing is needed. `IGNORE` is usually riskier because content vanishes while the final output may still look valid.

Do not pick `REPORT` mechanically for every display flow if the product already defines a replacement policy. What matters is that behavior is intentional and tested, rather than relying on a convenience overload the author barely noticed.

## 8. Verifying Bytes and Strings After Error Handling

When an API performs replacement, comparing the final String against the source may not show which portion was replaced. Keep the original bytes and inspect the result's code points.

Example with malformed bytes:

```java
byte[] source = {(byte) 0xC3, 0x28};
String result = new String(source, StandardCharsets.UTF_8);

System.out.println(HexFormat.of().formatHex(source)); // c328
System.out.println(result.codePoints()
        .mapToObj(cp -> String.format("U+%04X", cp))
        .toList()); // [U+FFFD, U+0028]
```

The source bytes remain `C3 28`; the decoded String contains U+FFFD and an opening parenthesis. This is proof that the API altered the data. If you retain only the post-processed String, you can no longer tell which bytes were invalid.

With an encoder, retain the source String and compare the generated bytes against the target charset. When using `REPORT`, proceed only if encoding succeeds. When using `REPLACE`, log replacement bytes and unrepresentable positions/characters if business traceability requires it.

A round-trip check proves only that post-processed data can travel through the same pipeline without further change. It does not prove the original bytes were never replaced.

## 9. Exercises and Completion Criteria

1. **Replacing decoder:** decode bytes `C3 28` using `new String(bytes, UTF_8)`. Inspect code points and identify where U+FFFD appears.
2. **Exception-reporting decoder:** use `CharsetDecoder` with `REPORT` on the same bytes. Confirm `MalformedInputException`.
3. **Replacing encoder:** encode `🚀` to ISO-8859-1 using `getBytes`. Compare the output bytes against `ISO_8859_1.newEncoder().replacement()`.
4. **Exception-reporting encoder:** use a `REPORT` encoder with the same string. Confirm `UnmappableCharacterException`.
5. **Lone surrogate:** create `String.valueOf((char) 0xD800)`. Compare `getBytes(UTF_8)` with a strict encoder; identify this as malformed UTF-16 input.
6. **IGNORE:** decode invalid bytes with `CodingErrorAction.IGNORE`, then pinpoint which characters vanished relative to the source bytes.
7. **Data contract:** pick a UTF-8 file or HTTP payload. Choose `REPORT`, `REPLACE`, or `IGNORE` and explain its impact on content, logs, and recoverability.

**Completion criteria:** you can distinguish data-replacing String APIs from exception-reporting decoders/encoders; classify `MalformedInputException` vs. `UnmappableCharacterException`; inspect replacement strings/bytes; and choose `REPORT`, `REPLACE`, or `IGNORE` according to the application's contract. This skill continues to apply on modern JDKs even after UTF-8 became the default charset in Java 18.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change since Java 18.
- [Java SE String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): replacement behavior of decoding constructors and `getBytes(Charset)`.
- [Java SE CharsetDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html): malformed/unmappable input policies and replacement string.
- [Java SE CharsetEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): malformed/unmappable input policies and replacement bytes.
- [Java SE CodingErrorAction](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CodingErrorAction.html): `REPORT`, `REPLACE`, and `IGNORE`.
