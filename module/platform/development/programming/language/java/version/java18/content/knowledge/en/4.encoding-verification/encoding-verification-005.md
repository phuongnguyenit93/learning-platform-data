# Distinguishing Wrong Charset Reads, Wrong Charset Writes, and Double Encoding

## 1. Objective: Pinpointing Which Step Corrupted the Data

In the **JAVA_VERSION_JAVA18** module, Java 18 standardizes UTF-8 as the default charset for affected Java APIs under [JEP 400](https://openjdk.org/jeps/400). This gives new programs more consistent behavior across operating systems. However, an application can still read bytes using the wrong charset, write text in a charset that violates the contract, or turn an already misdecoded string into a new UTF-8 byte sequence.

This lesson belongs to the **Encoding Verification** chapter. We will distinguish three bugs commonly lumped together as "encoding errors":

1. **Wrong charset on read:** the source bytes are intact, yet converting bytes to a String uses the wrong charset, so the in-memory content is already wrong.
2. **Wrong charset on write:** the in-memory String is right, yet encoding it into bytes uses a charset that does not match the target format.
3. **Double encoding (in the common sense of the term):** byte data is misinterpreted into wrong characters, and that wrong string is then encoded into new bytes. The result may be completely valid UTF-8 while misrepresenting the original content.

After this lesson, you will be able to use hex bytes, code points, and charset contracts to find the exact source of a bug; explain why round-trips sometimes still pass; and choose fixes without corrupting the data further.

## 2. Distinguishing the Three Error Types with One Example

Use the short string **café**. Precomposed **é** is U+00E9. Its UTF-8 representation consists of two bytes **C3 A9**; ISO-8859-1 represents U+00E9 as a single byte **E9**.

| State | String / code points | Hex bytes | Notes |
| --- | --- | --- | --- |
| Original text | **café** — U+0063 U+0061 U+0066 U+00E9 | UTF-8: **63 61 66 C3 A9** | Canonical string and bytes under the UTF-8 contract. |
| UTF-8 read as ISO-8859-1 | U+0063 U+0061 U+0066 U+00C3 U+00A9 | Source bytes still **63 61 66 C3 A9** | Bytes unchanged; String is already wrong due to misdecoding. |
| Original string written as ISO-8859-1 | **café** — U+0063 U+0061 U+0066 U+00E9 | **63 61 66 E9** | String is right; bytes violate the UTF-8 contract. |
| Misread string re-encoded as UTF-8 | U+0063 U+0061 U+0066 U+00C3 U+00A9 | **63 61 66 C3 83 C2 A9** | The wrong string has been turned into a new UTF-8 sequence, valid yet wrong in content. |

The table lists code points to avoid depending on how fonts render mojibake characters.

### 2.1. Wrong Charset on Read

The byte stream was created in UTF-8, yet the receiver uses ISO-8859-1:

```java
byte[] source = "café".getBytes(StandardCharsets.UTF_8);

// Wrong: UTF-8 bytes interpreted as ISO-8859-1.
String wrong = new String(source, StandardCharsets.ISO_8859_1);

// Right: use the charset committed by the sender.
String correct = new String(source, StandardCharsets.UTF_8);
```

Key point: **source still holds the original UTF-8 bytes**. The divergence occurs at the step that constructs the String. ISO-8859-1 maps every byte to a character, so it throws no error; it produces a different, yet valid, Java string.

If the source bytes are still available, the proper fix is to re-decode those exact bytes using the specified charset. Do not patch mojibake strings heuristically, because those characters might be genuine data in another case.

### 2.2. Wrong Charset on Write

In the reverse direction, the String can be completely right while the written bytes use the wrong format:

```java
String text = "café";

// Wrong if the file or protocol requires UTF-8.
byte[] wrongOutput = text.getBytes(StandardCharsets.ISO_8859_1);

// Right per the UTF-8 contract.
byte[] correctOutput = text.getBytes(StandardCharsets.UTF_8);
```

In this example, the ISO-8859-1 bytes are **63 61 66 E9**, whereas UTF-8 is **63 61 66 C3 A9**. If the receiver expects UTF-8, the standalone byte E9 is not a valid UTF-8 sequence and a strict decoder will fail.

A write bug can go unnoticed when data consists solely of ASCII: ASCII characters share the exact same bytes in UTF-8 and many common charsets. Therefore, a test containing only **Hello 123** is insufficient to verify a UTF-8 contract; include Vietnamese, accented characters, or emoji.

### 2.3. Double Encoding After a Wrong Read

A common workflow is:

```text
Original UTF-8 bytes:       63 61 66 C3 A9
       |
       | misdecoded as ISO-8859-1
       v
Wrong String:               U+0063 U+0061 U+0066 U+00C3 U+00A9
       |
       | wrong String encoded as UTF-8
       v
New UTF-8 bytes:            63 61 66 C3 83 C2 A9
       |
       | decoded properly as UTF-8
       v
Text is still wrong:        U+0063 U+0061 U+0066 U+00C3 U+00A9
```

The new byte sequence is valid UTF-8. Therefore, a strict UTF-8 decoder **cannot detect that the original content was misread**. It confirms only that the new bytes are valid UTF-8.

The phrase "double encoding" is sometimes used imprecisely. Calling `getBytes(UTF_8)` twice does not by itself corrupt a String: each encoding of the same valid String produces the exact same bytes. The bug usually happens when bytes from a prior encoding are converted back into a String with the wrong charset, or when an intermediate layer treats bytes as text and re-encodes them.

## 3. Java Example Reproducing and Measuring Bytes at Each Step

Save the class below as **CharsetMistakeLab.java** in UTF-8. The program prints the string, code points, and hex bytes for all three cases. Strict encode/decode operations use `CodingErrorAction.REPORT` to detect data that cannot be represented in the chosen charset.

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import java.util.Locale;

public final class CharsetMistakeLab {
    public static void main(String[] args) throws Exception {
        String original = "café";
        byte[] utf8 = encodeStrict(original, StandardCharsets.UTF_8);

        // 1. Wrong charset on read: bytes remain unchanged, String changes meaning.
        String wrongRead = decodeStrict(utf8, StandardCharsets.ISO_8859_1);

        // 2. Wrong charset on write: original String is right, bytes are not UTF-8.
        byte[] wrongWrite = encodeStrict(
                original, StandardCharsets.ISO_8859_1);

        // 3. Re-encoding the mojibake String into UTF-8.
        byte[] reencodedMojibake = encodeStrict(
                wrongRead, StandardCharsets.UTF_8);

        show("ORIGINAL_TEXT", original);
        show("ORIGINAL_CODE_POINTS", codePoints(original));
        show("ORIGINAL_UTF8", hex(utf8));

        show("WRONG_READ_TEXT", wrongRead);
        show("WRONG_READ_CODE_POINTS", codePoints(wrongRead));
        show("SOURCE_BYTES_UNCHANGED", hex(utf8));

        show("WRONG_WRITE_BYTES_ISO_8859_1", hex(wrongWrite));
        show("WRONG_WRITE_STRING_UNCHANGED", codePoints(original));

        show("REENCODED_MOJIBAKE_UTF8", hex(reencodedMojibake));
        show("REENCODED_TEXT_CODE_POINTS", codePoints(wrongRead));

        // Strict UTF-8 decoder rejects standalone E9 byte in this example.
        try {
            decodeStrict(wrongWrite, StandardCharsets.UTF_8);
            throw new AssertionError("Did not expect byte E9 to be valid UTF-8");
        } catch (CharacterCodingException expected) {
            show("WRONG_WRITE_AS_UTF8", "REJECTED");
        }

        // Recovery demonstration: safe only when you know for certain the wrong read
        // charset was ISO-8859-1 and the byte <-> character mapping preserved every byte.
        byte[] recoveredBytes = encodeStrict(
                wrongRead, StandardCharsets.ISO_8859_1);
        String recoveredText = decodeStrict(
                recoveredBytes, StandardCharsets.UTF_8);
        show("RECOVERED_TEXT", recoveredText);
        show("RECOVERY_MATCHES_ORIGINAL", original.equals(recoveredText));
    }

    private static byte[] encodeStrict(String text, Charset charset)
            throws CharacterCodingException {
        ByteBuffer buffer = charset.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(text));

        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return bytes;
    }

    private static String decodeStrict(byte[] bytes, Charset charset)
            throws CharacterCodingException {
        return charset.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
    }

    private static String hex(byte[] bytes) {
        return HexFormat.ofDelimiter(" ").withUpperCase().formatHex(bytes);
    }

    private static String codePoints(String text) {
        StringBuilder result = new StringBuilder();
        text.codePoints().forEach(cp -> {
            if (result.length() > 0) result.append(' ');
            result.append(String.format(Locale.ROOT, "U+%04X", cp));
        });
        return result.toString();
    }

    private static void show(String label, String value) {
        System.out.println(label + "=" + value);
    }
}
```

Compile and run on JDK 18 or newer:

```bash
javac -encoding UTF-8 CharsetMistakeLab.java
java CharsetMistakeLab
```

Key outputs to verify:

| Label | Expected output |
| --- | --- |
| `ORIGINAL_UTF8` | `63 61 66 C3 A9` |
| `WRONG_READ_CODE_POINTS` | `U+0063 U+0061 U+0066 U+00C3 U+00A9` |
| `WRONG_WRITE_BYTES_ISO_8859_1` | `63 61 66 E9` |
| `REENCODED_MOJIBAKE_UTF8` | `63 61 66 C3 83 C2 A9` |
| `WRONG_WRITE_AS_UTF8` | `REJECTED` |
| `RECOVERY_MATCHES_ORIGINAL` | `true` |

The recovery example in the program demonstrates only the specific ISO-8859-1 case. Do not apply it blindly to user data or data that has passed through multiple systems.

## 4. Identifying the Bug at the Right Boundary

| Question | Wrong charset on read | Wrong charset on write | Double encoding after mojibake |
| --- | --- | --- | --- |
| String before the buggy step | Being constructed from source bytes | Correct | Already wrong from a prior decoding step |
| Bytes at input | May conform to the contract | Not the focus; String is already right | May initially be right, then replaced with new bytes |
| Faulty step | `new String(bytes, wrongCharset)` or Reader with wrong charset | `getBytes(wrongCharset)`, Writer with wrong charset | Re-encoding a mojibake String, usually as UTF-8 |
| Byte signature | Original bytes right, String/code points wrong | Output bytes differ from target format | New bytes may be valid UTF-8 yet longer |
| How to fix | Re-read original bytes with the right charset | Re-write the right String with the required target charset | Fix at the first read step; if recovery is needed, prove exact invertibility |

### 4.1. Wrong Charset on Read Does Not Always Trigger Decoder Errors

A common misconception: `REPORT` mode reports errors only when bytes are **invalid under the chosen charset**. It cannot tell that the programmer picked the wrong charset.

For example, the UTF-8 bytes `C3 A9` are also two valid bytes in ISO-8859-1. An ISO-8859-1 decoder has no technical reason to throw an error; it maps each byte to U+00C3 and U+00A9. This is a contract/interpretation error, not a byte-syntax error.

Conversely, if the byte `E9` is passed to a strict UTF-8 decoder, the decoder reports malformed input because a standalone continuation byte cannot start a UTF-8 sequence. This evidence detects that the byte is invalid as UTF-8, but by itself does not identify whether the true charset is ISO-8859-1 or something else.

### 4.2. You Cannot Automatically Guess the Charset from Arbitrary Bytes Alone

- ASCII bytes are typically valid under many charsets, so they cannot distinguish UTF-8 from ISO-8859-1 or other ASCII-compatible charsets.
- A byte sequence may be valid under multiple charsets while carrying different meanings.
- BOMs, HTTP headers, file-format declarations, database metadata, or API documentation can provide clues; follow the rules of the specific format.
- Without metadata or a sender contract, charset guessing is probabilistic inference, not definitive proof.

## 5. Fixing Properly by Error Type

### 5.1. If Source Bytes Remain Intact: Re-Decode Right at the Read Boundary

When the source bytes are intact, use the exact charset mandated by the sender or data format:

```java
byte[] sourceBytes = Files.readAllBytes(Path.of("input.txt"));

// If input.txt's contract is UTF-8:
String text = decodeStrict(sourceBytes, StandardCharsets.UTF_8);
```

For streams, specify the charset immediately when constructing the Reader:

```java
try (var reader = new java.io.InputStreamReader(
        Files.newInputStream(Path.of("input.txt")),
        StandardCharsets.UTF_8)) {
    // Read characters from Reader.
}
```

Do not fix mojibake after converting to a String if you can go back to the original bytes. Reading cleanly from the start preserves evidence and avoids another potentially lossy conversion.

### 5.2. If the String Is Right: Encode According to the Target Contract

When the file format is UTF-8, use an API with an explicit charset:

```java
Path output = Path.of("output.txt");
Files.writeString(output, text, StandardCharsets.UTF_8);

String restored = Files.readString(output, StandardCharsets.UTF_8);
if (!text.equals(restored)) {
    throw new IllegalStateException("File content does not match");
}
```

`Files.writeString(Path, CharSequence)` and `Files.readString(Path)` have fixed UTF-8 rules since Java 11. Using the overload taking `Charset` makes the contract visible at the call site, especially when a project handles multiple file formats.

For HTTP, send bytes encoded in the charset specified by the media type and API, and declare matching metadata when the format requires it. For child processes, use the charset the child commits to on stdin/stdout. Do not assume every external protocol or tool accepts UTF-8 just because the current JVM uses UTF-8 by default.

### 5.3. If You Already Have a Mojibake String: Recover Only When Invertibility Is Proven

In the ISO-8859-1 example, every byte maps one-to-one to characters U+0000 through U+00FF. If the corrupted String was produced **strictly** by decoding the source bytes as ISO-8859-1, you can encode that String back as ISO-8859-1 to recover the bytes and then decode those bytes as UTF-8:

```java
String mojibake = new String(originalUtf8Bytes, StandardCharsets.ISO_8859_1);

byte[] recoveredBytes = encodeStrict(
        mojibake, StandardCharsets.ISO_8859_1);

String recovered = decodeStrict(
        recoveredBytes, StandardCharsets.UTF_8);
```

Do this only when you know for sure which charset was misapplied, the mapping neither replaced nor dropped characters, and no intermediate editing/normalization occurred. If an earlier decoder or encoder replaced unrepresentable characters with `?` or U+FFFD, the original bytes may be permanently lost.

Also distinguish ISO-8859-1 from Windows-1252: byte range 80–9F maps differently. Do not use ISO-8859-1 to invert data originally read as Windows-1252, or vice versa, and assume the result is accurate.

## 6. Java APIs That Require Explicit Charsets on Modern JDKs

| API / call | Behavior | Recommendation |
| --- | --- | --- |
| `new String(bytes, charset)` | Decodes bytes using the specified charset | Use the format's or sender's charset. |
| `new String(bytes)` | Uses the JVM's default charset | Avoid in contract-bound data code; use only when default is truly desired. |
| `text.getBytes(charset)` | Encodes String using the specified charset | Use the mandated target charset. |
| `text.getBytes()` | Uses the JVM's default charset | Avoid depending on runtime configuration. |
| `Files.readString(path, charset)` | Reads file using the specified charset | Suitable for text files with known encoding. |
| `Files.writeString(path, text, charset)` | Writes file using the specified charset | Suitable for text files with known encoding. |
| `InputStreamReader(input, charset)` | Wraps byte stream as a Reader | Specify charset directly at the stream boundary. |
| `OutputStreamWriter(output, charset)` | Converts characters into a byte stream | Specify charset directly at the output boundary. |

Since Java 18, `Charset.defaultCharset()` is UTF-8 under JEP 400 in typical configurations. That makes default-reliant APIs more consistent on modern JDKs, yet **does not replace the data's charset contract**. Code using explicit charsets is easier to read, easier to review, and less coupled to the runtime environment.

When handling untrusted data or needing to detect invalid characters, use `CharsetDecoder`/`CharsetEncoder` with `CodingErrorAction.REPORT`. For data whose charset is clearly specified yet contains bytes valid under multiple charsets, you still need metadata or canonical sample bytes to catch misinterpretation.

## 7. Verification Workflow in a Real Application

When encountering a mojibake string, do not edit the string directly before identifying the faulty step. Gather evidence in order:

1. **Identify the source contract:** did the original data come from a file, HTTP, database, classpath, or child process? Where is the charset specified?
2. **Capture bytes before decoding:** log hex or save a copy of bytes at the receiving boundary.
3. **Inspect the String immediately after decoding:** use `codePoints()` to see the actual in-memory content.
4. **Capture bytes at the write boundary:** verify whether the encoder charset and output bytes match the target contract.
5. **Compare against golden bytes or canonical content:** do not merely check that both sides share the same charset assumption.
6. **Look for repeated conversion steps:** check whether anything turns bytes into a String with the wrong charset and then encodes it to UTF-8.

Fault-localization diagram:

```text
Do source bytes match the contract?
   |-- No --> Bug in sender or data-generation layer.
   |
   +-- Yes
        |
        v
Does the String right after decode have the right code points?
   |-- No --> Wrong charset on read / faulty decode step.
   |
   +-- Yes
        |
        v
Do the bytes after encode match the target contract?
   |-- No --> Wrong charset on write / faulty encode step.
   |
   +-- Yes
        |
        v
Does the consumer decode with the same charset?
   |-- No --> Bug on the receiving side.
   |
   +-- Yes --> Check business transformations or display rendering.
```

A system may have multiple consecutive boundaries. Inspect bytes and Strings at each boundary rather than checking only the initial input and final output; otherwise, bugs in two different steps can mask each other.

## 8. Exercises and Completion Criteria

1. **Reproduce a read error:** generate UTF-8 bytes for `café`, decode them with ISO-8859-1, and print the resulting String's code points. Verify that the original bytes remain `63 61 66 C3 A9`.
2. **Reproduce a write error:** encode the String `café` with ISO-8859-1 and try decoding the bytes with strict UTF-8. Verify that byte `E9` is rejected as UTF-8.
3. **Reproduce double encoding:** encode the mojibake String as UTF-8. Verify that the new bytes `63 61 66 C3 83 C2 A9` are valid UTF-8 yet the code points no longer match the original string.
4. **Try controlled recovery:** invert the exact misapplied ISO-8859-1 step and decode the bytes as UTF-8. Compare the result with the original String.
5. **Try an inconclusive case:** use an ASCII-only string. Explain why ASCII bytes are insufficient to tell which charset a system uses for reading/writing.
6. **Audit a real boundary:** pick a file or HTTP payload, record source bytes, post-decode String, and output bytes; pinpoint which exact step risks using the wrong charset.

**Completion criteria:** you can distinguish wrong reads, wrong writes, and double encoding; identify which bytes remain intact and which String is already corrupted; explain why strict UTF-8 does not catch every wrong-charset read; and recover mojibake only when the reverse conversion is proven lossless. This skill is essential for adopting Java 18's default UTF-8 while maintaining accurate data contracts on modern JDKs.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope of default charset changes since Java 18.
- [Java SE Charset](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html): charsets, encoders, and decoders.
- [Java SE CharsetDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html) and [CharsetEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): `REPORT` policy for invalid bytes or characters.
- [Java SE StandardCharsets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets built into Java.
