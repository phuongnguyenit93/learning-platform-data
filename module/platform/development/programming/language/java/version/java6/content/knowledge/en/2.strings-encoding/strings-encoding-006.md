# Avoiding Reliance on the Default Charset When Exchanging Data

## 1. Charset Is a Contract Between Parties, Not a Property of the Sender's Machine

One program outputs text as bytes to send over a network or save to a file. Another program receives those bytes and reconstructs characters. Both steps must follow the same convention.

```text
sender:   String -> encoder -> bytes
                                 |
                           file/protocol
                                 |
receiver: String <- decoder <- bytes
```

If the sender uses one charset and the receiver picks a different default charset, the transport may preserve every single byte yet the content will still be wrong. This is a bug at the character–byte conversion boundary, not necessarily a network or font issue.

The design rule is: **choose the charset according to the format/protocol and ensure both ends enforce that exact contract**. Do not treat the sender machine's default charset as something the receiver is supposed to guess.

This lesson uses modern APIs on Java 17+, focusing on data exchange practices applicable today.

## 2. UTF-8 as Default Does Not Make a Data Contract Redundant

Starting in JDK 18, UTF-8 is the default charset for Java SE APIs that rely on the default charset. This reduces cross-platform differences, yet you still must know exactly which APIs use the default and how external data was produced.

An implementation may support compatibility flags such as `-Dfile.encoding=COMPAT`; non-Java software may also follow different conventions. Upgrading the JDK does not automatically convert existing files or change a partner's protocol. See [the JDK migration guide on default charset](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html) and [Charset.defaultCharset](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html#defaultCharset()).

Two assumptions to avoid:

- "Every Windows system today uses the same non-UTF-8 charset."
- "Since we run a modern JDK, every file, library, and terminal definitely understands UTF-8."

Both ignore the actual contract and environment. The reading/writing behavior of any specific API must be verified from that API's documentation.

## 3. Locate the Conversion Boundaries in the Data Flow

Before editing code, sketch the short path of the data:

```text
text source -> file export -> upload -> read in service -> send message -> recipient
```

At every point where conversion between characters and bytes occurs, record:

| Detail to Know | Question |
| --- | --- |
| Byte producer | Which API is called, and is the charset specified? |
| Format | What charset does the specification require, and does metadata express it? |
| Byte consumer | Which decoder is used, and does it receive the right charset information? |
| Errors | Are malformed bytes or unmappable characters reported as errors or replaced? |
| Intermediate conversions | Is data read into a String and re-written using a different charset? |
| Verification | Are there test samples with expected bytes and content well beyond ASCII? |

Fixing only a `getBytes` call is not enough if the reading side still uses a different decoder. Conversely, changing the decoder at the end cannot recover data that was already replaced by different characters in an earlier step.

## 4. Writing Code with Explicit Charsets at Boundaries

### Byte Arrays

Illustrative example, assuming `String text` and `byte[] payload` already exist:

```java
byte[] encoded = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
String decoded = new String(payload, java.nio.charset.StandardCharsets.UTF_8);
```

Do not pick an arbitrary shared charset merely so two lines "match each other"; the charset must also match the rest of the system. If the contract specifies UTF-8, then using it on both lines is the right implementation.

### Character Streams

When receiving an `InputStream` containing UTF-8 text, construct the reader with the agreed charset:

```java
var reader = new java.io.InputStreamReader(
        input, java.nio.charset.StandardCharsets.UTF_8);
```

This snippet belongs where an `input` variable already exists. It does not yet show the read loop or resource management. When you own the stream, the using scope must close it properly; if the stream is owned by another party, respect the ownership contract rather than closing it unilaterally.

`InputStreamReader(input)` without specifying a charset uses the default charset. The constructor taking `Charset` states the data convention explicitly. See [InputStreamReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html).

### Text Files

For files that the application defines as UTF-8:

```java
java.nio.file.Files.writeString(
        path, text, java.nio.charset.StandardCharsets.UTF_8);
String loaded = java.nio.file.Files.readString(
        path, java.nio.charset.StandardCharsets.UTF_8);
```

This snippet assumes `path` is a `Path` and is placed where `IOException` is handled. The API's default write behavior may create or overwrite an existing file; in real usage, choose appropriate open options.

Do not conclude "omitting the charset parameter means using the JVM default charset" for every API. For example, `Files.readString(path)` and `Files.writeString(path, text)` specify UTF-8 directly in their contract. The parameterized form can still be used to make the convention explicit at a data exchange point. See [Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html).

## 5. Align Both Actual Bytes and Descriptive Metadata

Two things must match:

1. **Byte content:** which charset does the encoder actually use to produce the byte sequence?
2. **Convention/metadata:** which charset is the receiver told to use to decode those bytes?

Changing only a metadata label to "UTF-8" does not convert legacy bytes into UTF-8. Similarly, calling `getBytes(UTF_8)` does not automatically attach charset info to every message type.

For HTTP, CSV files, or other formats, follow the exact rules of the media type/protocol in use. There is no single generic way to attach `charset` across all formats. If a format has a fixed rule, follow that rule rather than inventing a custom variant.

In addition, message boundaries and charsets are two separate issues. Sending chunks over a network does not guarantee a single read corresponds to a complete character sequence. When reading in chunks, the reader/decoder must maintain the required state; do not blindly call `new String(chunk, UTF_8)` per chunk if a chunk may cut across a multi-byte character.

## 6. Runnable Experiment: Right Bytes, Wrong Decoder

This example simulates two sides in one program: the sender produces UTF-8; the first receiver uses UTF-8, while the second intentionally uses ISO-8859-1.

File `WireCharsetDemo.java`:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import java.util.stream.Collectors;

public final class WireCharsetDemo {
    public static void main(String[] args) {
        String original = "caf\u00E9";
        byte[] wire = original.getBytes(StandardCharsets.UTF_8);

        String correct = new String(wire, StandardCharsets.UTF_8);
        String wrong = new String(wire, StandardCharsets.ISO_8859_1);

        System.out.println("defaultCharset=" + Charset.defaultCharset().name());
        System.out.println("wireHex="
                + HexFormat.ofDelimiter(" ").withUpperCase().formatHex(wire));
        System.out.println("correctEquals=" + original.equals(correct));
        System.out.println("wrongEquals=" + original.equals(wrong));
        System.out.println("originalCodePoints=" + codePoints(original));
        System.out.println("wrongCodePoints=" + codePoints(wrong));
    }

    private static String codePoints(String value) {
        return value.codePoints()
                .mapToObj(point -> String.format("U+%04X", point))
                .collect(Collectors.joining(" "));
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 WireCharsetDemo.java
java WireCharsetDemo
```

On Zulu OpenJDK 24.0.2 in the test environment, stdout:

```text
defaultCharset=UTF-8
wireHex=63 61 66 C3 A9
correctEquals=true
wrongEquals=false
originalCodePoints=U+0063 U+0061 U+0066 U+00E9
wrongCodePoints=U+0063 U+0061 U+0066 U+00C3 U+00A9
```

The original string is `café`. The first three letters are ASCII, so they share the same bytes in both tested charsets. The character `é` becomes two bytes `C3 A9` in UTF-8. When reading those two bytes as ISO-8859-1, the receiver produces two different code points: U+00C3 and U+00A9.

This is why data containing only `ABC` can hide a charset bug: several charsets share identical bytes in the ASCII range, yet diverge on accented letters or other characters.

Instead of printing the garbled string directly to the terminal, the program prints code points, distinguishing actual character content from console rendering capabilities.

### Inspecting the Default Without Changing the Data Contract

On JDK 18 and later, the corresponding flags are supported:

```shell
java -Dfile.encoding=UTF-8 WireCharsetDemo
java -Dfile.encoding=COMPAT WireCharsetDemo
```

These flags are for exploration, not launch requirements for the program. Because the program specifies UTF-8 explicitly on the valid exchange path, the byte sequence and the correct comparison do not depend on `Charset.defaultCharset()`.

In the test environment above, both commands printed `defaultCharset=UTF-8` and identical remaining lines. Do not infer that `COMPAT` always differs from UTF-8, nor treat this test as having verified two operating systems with different charsets. To verify multiple real environments, run inside those actual environments.

ISO-8859-1 in the error branch is an **intentionally contract-violating** choice to reproduce the bug in a controlled manner; it is not a recommendation to change the system default to that charset.

## 7. Wrong Charset May Not Throw an Exception

A decoder can accept the entire byte sequence yet interpret it as different characters. The ISO-8859-1 branch in the example proves this: the code finishes running, yet `wrongEquals=false`.

There are also situations where bytes are invalid for the chosen charset. Some convenience APIs replace malformed data; if strict preservation is required, use a decoder with a report policy:

```java
var decoder = java.nio.charset.StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
        .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT);
String text = decoder.decode(java.nio.ByteBuffer.wrap(payload)).toString();
```

This snippet belongs where `payload` already exists and `CharacterCodingException` is handled. The decoder is stateful; do not share it concurrently across multiple threads.

Strict reporting detects bytes that are invalid for UTF-8, yet does not prove the chosen charset matches the sender's intent. A byte sequence can be valid under multiple conventions while yielding different meanings. See [CharsetDecoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html).

Therefore, you need both a source data contract and an error policy, not merely a decoder that throws no exception.

## 8. How to Verify a Real Exchange Flow

A test dataset should include:

- ASCII text to check the baseline path.
- Vietnamese with diacritics.
- Supplementary characters such as emoji.
- Empty data and multi-line data if the format allows them.
- Malformed bytes to test the reject/replace policy.
- Sufficient size to span multiple reads if processed as a stream.

For each case, check both content and bytes:

1. Record the expected input string.
2. Capture a byte sample immediately after the encoder on the sender side.
3. Confirm the charset convention/metadata is transmitted accurately.
4. Compare the receiver's bytes before the decoder.
5. Compare the decoded string by actual content/code points as needed, not just by looking at screenshots.

If the sender's and receiver's bytes match while the strings differ, focus investigation on the decoder and subsequent processing steps. If the bytes already differ, inspect transcoding steps or intermediate processing.

Do not log full sensitive user data merely to diagnose charset issues. Use controlled test samples, lengths, and representative byte excerpts as needed.

## 9. Fixing a System That Relies on Defaults

Do not mass-switch everything to UTF-8 without classifying existing data. A file properly encoded under a declared charset differs from a file with the same name that was mistakenly encoded.

A sound process:

1. Inventory byte creation/reading points and their current contracts.
2. Identify which data is genuinely UTF-8 and which follows another convention.
3. Replace default dependencies with explicit appropriate charsets at each boundary.
4. Test with accented/emoji samples and error cases.
5. If stored data must be migrated, keep backups and read with the known source charset before writing with the target charset.
6. Verify output with consumers before replacing live data.

Do not use the formula "encode with charset A then decode with charset B" as a universal trick for repairing every broken string. It can only recover data in certain specific conversion histories where enough information remains; if replacement characters or byte loss already occurred, recovery may be impossible.

Do not mutate `file.encoding` globally mid-program and expect every existing reader/writer to switch conventions. Changing the system property is not a reliable mechanism for changing the charset of an already-created object. Specify the charset explicitly when constructing conversion points.

## 10. Boundaries Not to Conflate

| Concern | Why It Is Different |
| --- | --- |
| Charset of Java source files | Affects how the compiler reads source code; does not define runtime payload charset |
| JVM default charset | Only used by APIs whose contracts depend on that value |
| Terminal charset | Affects console display/input; does not reflect bytes sent over a protocol |
| String content | Character data; does not carry a "UTF-8 encoded" label like a byte array does |
| Unicode normalization | A decision about character forms; does not happen automatically just by choosing UTF-8 |

Self-practice:

1. Change the test data to pure ASCII and explain why the wrong-reader branch may not reveal the bug.
2. Using a Vietnamese sample, compare bytes before/after exchange and code points after decoding.
3. Find an API that takes no charset parameter yet has a fixed UTF-8 contract; distinguish it from an API that uses the default charset.
4. State two distinct situations: bytes malformed for UTF-8, and valid bytes read under the wrong charset.
5. Write a short contract for an exported file: charset, line endings, error handling, and how the receiver confirms the convention.
