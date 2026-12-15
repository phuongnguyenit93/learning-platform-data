# String.getBytes() and new String(byte[]): Identifying Dependency on the Default Charset

## 1. Problem: Why Can the Same String Produce Different Bytes?

In Java, `String` represents Unicode text; `byte[]` holds only binary data. When writing text to a file, sending it over a network, or reading data from another system, a program must decide on a **charset** (the set of rules mapping characters ↔ bytes).

Two very common operations have an *implicit* parameter:

````java
String original = "café";
byte[] bytes = original.getBytes(); // String -> byte[]: encode using the default charset
String decoded = new String(bytes); // byte[] -> String: decode using the default charset
````

That implicit parameter is `Charset.defaultCharset()`. Therefore, these two calls may work when interacting with one environment but fail when exchanging data with a system that uses a different encoding convention. This is a **data format contract** issue, even when the application runs on a modern JDK.

### Learning Objectives

- Distinguish between `String`, bytes, and charset; recognize API calls that depend on the default charset.
- Understand the change that remains in effect from **Java 18 / JEP 400: UTF-8 by Default**, along with the limits of this change.
- Choose a charset according to the file, protocol, or partner specification; explicitly specify the charset during both encoding and decoding.
- Detect invalid input data, handle encoding errors, and audit programs when upgrading the JDK.

## 2. What Is the Actual API Contract?

| Call | Task | Charset Used |
| --- | --- | --- |
| `text.getBytes()` | Encode `String` to `byte[]` | `Charset.defaultCharset()` |
| `new String(bytes)` | Decode entire `byte[]` to `String` | `Charset.defaultCharset()` |
| `new String(bytes, offset, length)` | Decode a slice of `byte[]` | `Charset.defaultCharset()` |
| `text.getBytes(StandardCharsets.UTF_8)` | Encode with UTF-8 | UTF-8, explicitly specified |
| `new String(bytes, StandardCharsets.UTF_8)` | Decode with UTF-8 | UTF-8, explicitly specified |
| `new String(bytes, offset, length, charset)` | Decode a slice, with charset | The `charset` passed in |

There are two processing directions:

````text
Text in String ── encode(charset A) ──> byte[]
Text in String <── decode(charset B) ── byte[]

To preserve the content accurately, A and B must match the same data format.
````

You cannot determine the charset from the `byte[]` type alone. For example, the character `é` has two different representations:

| Text | UTF-8 (hex) | ISO-8859-1 (hex) |
| --- | --- | --- |
| `café` | `63 61 66 C3 A9` | `63 61 66 E9` |

If the UTF-8 bytes `63 61 66 C3 A9` are decoded as ISO-8859-1, the result is `cafÃ©` instead of `café`. This is an example of *mojibake*: valid bytes were read using the wrong rules.

> The byte count does not necessarily equal `String.length()`. UTF-8 uses a varying number of bytes depending on the Unicode code point, whereas `String.length()` counts UTF-16 code units. Do not use the character count to infer the payload size.

## 3. What Did Java 18 Change, and What Still Needs Attention?

**JEP 400**, effective from Java 18, specifies **UTF-8 as the default charset by default** for Java SE APIs that use the default charset. This still applies on modern JDKs: in standard configurations, `Charset.defaultCharset()` returns UTF-8, making behavior more consistent across operating systems and locales.

````java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset()); // Typically: UTF-8 on JDK 18+
````

However, two points must be understood accurately:

1. **The default charset is still part of the runtime configuration.** According to the `Charset.defaultCharset()` specification, a JDK may support configuration at startup, such as `-Dfile.encoding=COMPAT` to determine the charset from the operating system environment as prior to Java 18. In that case, `getBytes()` and `new String(bytes)` still depend on the runtime environment.
2. **UTF-8 by default does not convert legacy data to UTF-8.** A file or message originally encoded in ISO-8859-1, Windows-1252, or a custom-specified charset must still be decoded according to that format. Changing the default charset cannot automatically detect the actual encoding of the data.

Therefore, the durable best practice on JDK 18 and newer JDKs is: **at text input/output boundaries, explicitly pass the charset according to the data contract**, even if the application currently reports UTF-8 as the default charset.

## 4. Runnable Verification Program on Java 18+

````java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public class DefaultCharsetDemo {
    public static void main(String[] args) {
        String original = "café";

        byte[] implicit = original.getBytes();
        byte[] explicit = original.getBytes(StandardCharsets.UTF_8);

        System.out.println("Default charset: " + Charset.defaultCharset());
        System.out.println("getBytes():       " + HexFormat.of().formatHex(implicit));
        System.out.println("getBytes(UTF_8):  " + HexFormat.of().formatHex(explicit));

        String restored = new String(explicit, StandardCharsets.UTF_8);
        System.out.println("Restored:         " + restored);
    }
}
````

On JDK 18+ with the standard default configuration, both hex lines are `636166c3a9`. If run in a compatibility configuration with a different default charset, **only** the `getBytes()` line may change; `getBytes(UTF_8)` still produces the deterministic UTF-8 bytes.

You should not write tests assuming that `getBytes()` is *always* identical to UTF-8 in every deployment configuration. For data transmitted between processes, expected results should derive from the agreed charset, not from the settings on the test runner machine.

## 5. Identifying Errors When Reading External Data

Suppose a partner still sends product names in ISO-8859-1; the four bytes `63 61 66 E9` correspond to `café`:

````java
import java.nio.charset.StandardCharsets;

byte[] input = {
    (byte) 0x63, (byte) 0x61, (byte) 0x66, (byte) 0xE9
};

// Unsafe: interpretation depends on the JVM's default charset.
String inferred = new String(input);

// Wrong format: byte E9 alone is invalid in UTF-8.
String wrong = new String(input, StandardCharsets.UTF_8);

// Matches sender contract: bytes are defined as ISO-8859-1.
String correct = new String(input, StandardCharsets.ISO_8859_1);
System.out.println(correct); // café
````

In this example, `new String(input, StandardCharsets.UTF_8)` replaces the invalid UTF-8 byte sequence with the replacement character (usually displayed as `�`), so the letter `é` cannot be recovered by re-encoding the result. For `new String(input)`, the Javadoc specifies that **the behavior when bytes are invalid in the default charset is unspecified**; do not rely on a specific replacement character from the no-charset call.

Signs worth investigating include:

- Vietnamese characters lose diacritics, turn into `�`, or appear as forms like `Ã`, `Â` after exchanging files or messages.
- Results differ between developer machines, CI, containers, and deployment environments.
- A stream receives UTF-8 but the program uses `new String(bytes)`, or the program emits bytes with `getBytes()` while the receiver requires a specific charset.
- Tests use only ASCII and fail to catch bugs: basic ASCII characters share the same bytes in UTF-8 and many common charsets.

**Important:** Do not use `new String(bytes)` to "peek at" the contents of arbitrary binary data, such as compressed files, images, or ciphertext. Only decode when the bytes are actually defined as text and their charset is known.

## 6. Fixing Code at the Right Data Boundary

When the format is UTF-8, the contract can be expressed directly in code:

````java
import java.nio.charset.StandardCharsets;

static byte[] encodePayload(String message) {
    return message.getBytes(StandardCharsets.UTF_8);
}

static String decodePayload(byte[] payload) {
    return new String(payload, StandardCharsets.UTF_8);
}
````

If the input format specifies a different charset, use **that exact charset** instead of applying UTF-8 everywhere. For example, an API receiving `byte[]` from a legacy system with an ISO-8859-1 contract should call `new String(payload, StandardCharsets.ISO_8859_1)`; if the protocol specifies UTF-8, use UTF-8.

For stream-based I/O, the same principle applies when creating a reader or writer:

````java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;

// input and output are streams provided by the I/O layer.
InputStreamReader reader = new InputStreamReader(input, StandardCharsets.UTF_8);
OutputStreamWriter writer = new OutputStreamWriter(output, StandardCharsets.UTF_8);
````

For text file operations on modern JDKs, you can use `Files.readString(path, StandardCharsets.UTF_8)` and `Files.writeString(path, text, StandardCharsets.UTF_8)`. Note that the overloads `Files.readString(path)` and `Files.writeString(path, text)` **already default to UTF-8 by their own API contract**, and are not typical examples of depending on `Charset.defaultCharset()`. When auditing code, check each API's specification instead of assuming all overloads without a charset behave the same way.

### Decision Table for Calls Missing a Charset

| Context | How to Handle |
| --- | --- |
| Serializing text under a UTF-8 protocol | Use `getBytes(StandardCharsets.UTF_8)`. |
| Parsing a UTF-8 payload from network, queue, or database driver | Use `new String(payload, StandardCharsets.UTF_8)` if the input is actually text bytes. |
| Reading a partner file with a declared charset other than UTF-8 | Decode using the declared charset; do not guess from the JVM default. |
| Data with an unknown charset | Check the contract, metadata, or data source; do not guess by default. |
| Input must be strictly validated | Use `CharsetDecoder` with `CodingErrorAction.REPORT` to detect invalid bytes. |

## 7. When You Need to Reject Corrupted Data Instead of Silently Replacing It

`new String(bytes, charset)` explicitly specifies that it will **replace** malformed or unmappable byte sequences with the default replacement string. This suits some text display scenarios, but it can hide data errors during imports or system integrations.

If the input must be valid UTF-8, use a reporting decoder:

````java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] input) throws CharacterCodingException {
    return StandardCharsets.UTF_8
            .newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(input))
            .toString();
}
````

For example, `decodeUtf8Strict(new byte[] {(byte) 0xE9})` throws `MalformedInputException` (a `CharacterCodingException`) because `E9` on its own is not a valid UTF-8 sequence. Handle the exception according to the system contract: reject the record, report an error to the sender, or log the event; do not arbitrarily assign a different charset to "fix" the data without evidence.

The encoding direction also carries a risk of data loss: `getBytes(charset)` replaces characters that cannot be represented in the target charset. When character loss must be forbidden, use `CharsetEncoder` with `CodingErrorAction.REPORT`, similar to the decoder above.

## 8. Checking Configuration and Code Audit Plan

To verify which charset the application is running with, you can log information at startup:

````java
import java.nio.charset.Charset;

System.out.println("Java: " + Runtime.version());
System.out.println("Default charset: " + Charset.defaultCharset());
System.out.println("file.encoding: " + System.getProperty("file.encoding"));
System.out.println("native.encoding: " + System.getProperty("native.encoding"));
````

`file.encoding` and `native.encoding` are useful for **diagnostics**; `Charset.defaultCharset()` is the proper way to query the default charset the JVM is using. Do not build solutions around calling `System.setProperty("file.encoding", "...")` after the JVM has started: this is not a safe mechanism for migrating API encoding contracts. The compatibility setting `-Dfile.encoding=COMPAT`, if supported by the JDK, is a tool for analyzing environment differences rather than a long-term fix for an unspecified data format.

When upgrading a project to JDK 18+ or auditing an existing system:

1. Find `getBytes()`, `new String(bytes)`, and `new String(bytes, offset, length)` in code that converts between text and bytes.
2. Trace the source and destination of each `byte[]`: who writes it, who reads it, what is the encoding contract, and can the data contain Vietnamese or non-ASCII characters?
3. Choose `StandardCharsets.UTF_8` or the charset matching the **actual format**; fix both sending and receiving sides when you own the protocol.
4. Write test cases with `café`, `Tiếng Việt`, non-BMP characters like `😀`, as well as a payload with the wrong encoding or invalid bytes; test both hex bytes and restored content.
5. For legacy data, use byte samples taken from the real source and confirm the charset before converting or migrating.

### Example Test Independent of the Default Charset

````java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String value = "café";
byte[] expected = {
    (byte) 0x63, (byte) 0x61, (byte) 0x66,
    (byte) 0xC3, (byte) 0xA9
};

byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
if (!Arrays.equals(encoded, expected)) {
    throw new AssertionError("UTF-8 bytes do not match the protocol");
}

String decoded = new String(expected, StandardCharsets.UTF_8);
if (!value.equals(decoded)) {
    throw new AssertionError("UTF-8 round-trip failed");
}
````

This test verifies the specific UTF-8 byte contract and continues to remain valid when changing the OS, locale, or JDK. In a real system, add error tests for invalid bytes and data paths through the I/O layers.

## 9. Common Misconceptions

- **"Java 18 uses UTF-8 by default, so omitting the charset everywhere is safe."** False. The default charset can be configured and external systems may use other encodings; specify the charset explicitly at data boundaries.
- **"If you read with the wrong encoding, re-encoding recovers it."** Not necessarily. Some decode or encode steps replace invalid characters, causing original information to be lost.
- **"`String.getBytes()` returns one byte per character."** False. Byte size depends on the charset and the content.
- **"Every Java API that does not take a charset uses the JVM default charset."** False. You must check each API's specific contract; for instance, `Files.readString` overloads without a charset already define UTF-8.
- **"Printing correctly to the console proves the bytes on the wire are right."** False. Terminal display also depends on output configuration; check the actual hex bytes and the charset required by the receiver.

## 10. References

- [JEP 400 — UTF-8 by Default (OpenJDK)](https://openjdk.org/jeps/400): the change from Java 18 and the scope of impact of the default charset.
- [`String` API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): contracts for `getBytes()`, `getBytes(Charset)`, `String(byte[])`, `String(byte[], Charset)`.
- [`Charset` API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html): `defaultCharset()`, UTF-8 by default rules, and `file.encoding=COMPAT` information.
- [JDK 18 Release Notes — JEP 400 (Oracle)](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html): official record of the change from JDK 18.
