# Explicit Charsets When Converting Bytes to Text

Data in files, sockets, or HTTP bodies typically arrives as bytes. To turn bytes into Java characters, a program must know the **charset (character encoding)** used to encode the data. Conversely, when writing text out as bytes, the program must also choose a charset so readers can decode it properly.

Java provides `java.nio.charset.Charset`, `CharsetDecoder`, `CharsetEncoder`, and standard constants in `StandardCharsets`. Specify the charset according to the file or protocol contract. UTF-8 is the common choice for new text data, but you must never blindly assume every data source uses UTF-8.

## Objectives

- Distinguish bytes, characters, and charsets.
- Perform bidirectional conversion with `String`, `InputStreamReader`, and `OutputStreamWriter` using explicit charsets.
- Use `StandardCharsets` and `Files` APIs to read and write text.
- Understand the risks of relying on the environment's default charset.
- Detect invalid byte sequences using `CharsetDecoder` and `CharsetEncoder`.
- Choose a reading approach suitable for data size and handle conversion errors explicitly.

## 1. Bytes Do Not Carry Charset Information

A `byte[]` is just a sequence of byte values. It does not indicate on its own whether those bytes represent text in UTF-8, UTF-16, ISO-8859-1, or another charset.

The same bytes can represent different characters depending on the charset. Decoding with the wrong charset can produce wrong characters, the replacement character `�`, or lost data. Even decoding without throwing an exception does not prove the chosen charset is correct.

Conversion flow:

~~~text
Java text (String)
        | encode with Charset
        v
      byte[]
        | decode with the same charset
        v
Java text (String)
~~~

A charset is a mapping rule between character sequences and byte sequences. `CharsetEncoder` handles characters to bytes; `CharsetDecoder` handles bytes to characters.

### 1.1. UTF-8 and Standard Charsets

`StandardCharsets` provides standard constants that every Java implementation must support:

| Constant | Meaning |
| --- | --- |
| `StandardCharsets.UTF_8` | UTF-8; variable-length Unicode encoding from 1 to 4 bytes per code point |
| `StandardCharsets.UTF_16` | UTF-16 |
| `StandardCharsets.UTF_16BE` | UTF-16 big-endian |
| `StandardCharsets.UTF_16LE` | UTF-16 little-endian |
| `StandardCharsets.US_ASCII` | ASCII |
| `StandardCharsets.ISO_8859_1` | ISO-8859-1 |

Prefer these constants when the protocol or format specifies one of the standard charsets. If the charset name comes from configuration, you can use `Charset.forName(name)`; an unsupported name causes `UnsupportedCharsetException`.

Do not choose a charset based solely on the machine's locale or the language a user is using. The charset is part of the data contract and must be agreed upon between writer and reader.

## 2. Converting Bytes to String and String to Bytes

`String` provides overloads taking a charset for explicit conversion:

- `new String(byte[], Charset)` decodes bytes into text.
- `String.getBytes(Charset)` encodes text into bytes.

~~~java
String message = "Xin chào";
byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
String restored = new String(bytes, StandardCharsets.UTF_8);

System.out.println(restored); // Xin chào
~~~

The same charset must be used in both directions to restore the text accurately. If the sender uses UTF-8 but the receiver decodes with another charset, the result may be corrupted.

### 2.1. Avoid Overloads Relying on the Default Charset

Calls like `new String(bytes)` and `text.getBytes()` use the JVM's default charset. The result can therefore depend on configuration or the runtime environment.

Java 9 can still run with an environment-dependent default charset. Since Java 18, UTF-8 has been standardized as the default charset in the JDK's default mode. That change improves consistency, but it does not replace the contract of external data: legacy files, network protocols, or other systems may still specify a particular charset.

Therefore, specify the charset explicitly at I/O boundaries, even when that charset matches the default charset on the current machine.

### 2.2. String Length Is Not Byte Length

`String.length()` returns the number of UTF-16 code units, not the number of encoded bytes. A string can take different numbers of bytes depending on the charset.

~~~java
String text = "é";
System.out.println(text.length());
System.out.println(text.getBytes(StandardCharsets.UTF_8).length);
~~~

In the example above, `String.length()` is `1`, whereas UTF-8 requires `2` bytes. If you need to know the size of transmitted or written data, measure the bytes after encoding with the exact charset.

## 3. Reading and Writing Text with Reader/Writer

In Java I/O, `InputStream` and `OutputStream` work with bytes. `Reader` and `Writer` work with characters. Bridge classes convert between these two domains.

### 3.1. InputStreamReader

`InputStreamReader` converts bytes from an `InputStream` into characters. Use the constructor accepting a `Charset` to specify how to decode:

~~~java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(inputStream, StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

`BufferedReader` adds buffering and the `readLine()` utility. When the reader is closed, the underlying byte stream is also closed; therefore, manage ownership of `inputStream` clearly and avoid closing the same resource in multiple places unnecessarily.

### 3.2. OutputStreamWriter

`OutputStreamWriter` converts Java characters into bytes using the chosen charset:

~~~java
try (BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(outputStream, StandardCharsets.UTF_8))) {
    writer.write("Xin chào");
    writer.newLine();
}
~~~

When the writer is closed, buffered data is flushed and the underlying byte stream is also closed. If you need to continue using `outputStream` after writing, design clearly who owns and closes the resource; closing the writer closes the underlying stream.

### 3.3. Closing Resources

Readers/Writers may hold file descriptors, sockets, or other I/O resources. Use try-with-resources to close them even if reading/writing throws an exception. The charset passed to the constructor only controls byte/character conversion; it does not manage the stream's lifecycle.

## 4. Using Explicit Charsets with java.nio.file.Files

`Files` provides convenient APIs for text:

| API | Purpose |
| --- | --- |
| `Files.newBufferedReader(path, charset)` | Opens a buffered reader to read a text file |
| `Files.newBufferedWriter(path, charset, options...)` | Opens a buffered writer to write a text file |
| `Files.readAllLines(path, charset)` | Reads all lines into a `List<String>` |
| `Files.write(path, lines, charset, options...)` | Writes text lines using the charset |
| `Files.readAllBytes(path)` | Reads raw bytes; requires separate decoding with a charset |
| `Files.write(path, byte[])` | Writes already-encoded raw bytes |

`Files.newBufferedReader(path, charset)` and `Files.newBufferedWriter(path, charset, ...)` make the charset visible right where the file is opened.

~~~java
Path path = Paths.get("message.txt");

try (BufferedWriter writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("Dữ liệu tiếng Việt");
}

try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    System.out.println(reader.readLine());
}
~~~

The example uses `Paths.get()` for Java 9 compatibility. APIs like `Files.readString()` and `Files.writeString()` were only added in Java 11, so they are not used in examples required to compile on Java 9.

### 4.1. When to Read All Bytes?

`Files.readAllBytes(path)` is suitable when the data is small and you need to work with raw bytes directly. Then decode with the known charset:

~~~java
byte[] bytes = Files.readAllBytes(path);
String text = new String(bytes, StandardCharsets.UTF_8);
~~~

For large files, do not load the entire file into memory just to read text. Use `Files.newBufferedReader()` or `InputStreamReader` to process in a streaming fashion.

### 4.2. Binary Data Is Not Text

Do not convert images, binary PDFs, compressed archives, or binary protocol data into `String` just to store or forward them. A charset decoder can replace or reinterpret bytes into characters without preserving the original data. Keep binary data as `byte[]`, `ByteBuffer`, `InputStream`, or `OutputStream`.

## 5. Handling Invalid Data

Not every byte sequence is valid under the chosen charset. For example, a UTF-8 leading byte may be missing continuation bytes or be followed by an invalid byte.

### 5.1. Behavior of the String Constructor

`new String(bytes, charset)` is a convenience API. When a byte sequence is invalid or unmappable, the decoder uses replacement characters per the API's contract rather than providing detailed error reporting to the caller.

This is useful when the application accepts replacing malformed data. However, if data must be validated strictly—such as configuration files, interchange data, or content with integrity requirements—use `CharsetDecoder` and select an explicit error policy.

### 5.2. CharsetDecoder and CodingErrorAction

`CharsetDecoder` lets you configure how malformed or unmappable data is handled:

| Policy | Behavior |
| --- | --- |
| `CodingErrorAction.REPORT` | Reports an error via `CharacterCodingException` |
| `CodingErrorAction.REPLACE` | Replaces invalid data with the replacement string |
| `CodingErrorAction.IGNORE` | Skips invalid data |

Example requiring valid UTF-8:

~~~java
byte[] bytes = ...;
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

String text = decoder.decode(ByteBuffer.wrap(bytes)).toString();
~~~

`decode()` can throw `CharacterCodingException`. The caller must decide whether to report an error, reject the data, or apply a recovery policy. Do not silently ignore errors if corrupted data can alter business meaning or introduce security risks.

### 5.3. CharsetEncoder When Writing

Encoding can also encounter characters that cannot be represented in the chosen charset. For example, ASCII cannot represent `é`. `CharsetEncoder` allows reporting an error instead of silently replacing:

~~~java
CharsetEncoder encoder = StandardCharsets.US_ASCII.newEncoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

ByteBuffer encoded = encoder.encode(CharBuffer.wrap("café"));
~~~

The snippet above throws `CharacterCodingException` because `é` is not in ASCII. If you use a charset that supports the full content, such as UTF-8, that character can be encoded.

### 5.4. Choosing a Policy Based on Data

- Use `REPORT` when invalid data must be rejected or investigated.
- Use `REPLACE` when business logic accepts replacement characters and partial loss of information is intentional.
- Use `IGNORE` only when the data contract permits dropping invalid parts; this option easily loses information and requires careful consideration.

Do not use `IGNORE` to hide encoding errors in data requiring integrity. Log sufficient context while avoiding logging sensitive data content.

## 6. Charsets and External Data

The charset must come from the data source's contract:

- File format specifying encoding: use the exact encoding in the file specification or metadata.
- Network protocol: use the charset specified by the protocol or payload headers.
- Database or message queue: align encoding between producer and consumer.
- Application-generated data: choose an explicit charset, usually UTF-8, and document it in the exchange format.

Do not try multiple charsets until the output "looks readable" and treat that as proof. A byte sequence can decode validly under several charsets, yet only one charset matches the data source.

### 6.1. BOM and Byte Signatures

Some formats may use a BOM (*byte order mark*) or metadata to indicate encoding or byte order. How a BOM is handled depends on the format and file contract. `Charset` does not replace a format parser: if the protocol specifies that a BOM must be checked or stripped, handle it according to the specification.

### 6.2. Unicode Normalization Is a Separate Issue

Two strings can look identical while using different code point sequences—for example, an accented character represented as a single precomposed code point versus a base letter followed by a combining mark. A charset converts between characters and bytes; it does not perform Unicode normalization.

If business logic needs to compare text in a normalized form, use `java.text.Normalizer` with the required normalization form. Do not confuse Unicode normalization with choosing a charset.

## 7. Complete Example Running on Java 9

This example performs three tasks: encoding and decoding a string with UTF-8; writing bytes to a file and reading them back with an explicit-charset reader; and rejecting an invalid byte sequence using a decoder in `REPORT` mode.

**File:** `ExplicitCharsetDemo.java`

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ExplicitCharsetDemo {
    public static void main(String[] args) throws IOException {
        String message = "Xin chào – Java";
        byte[] encoded = message.getBytes(StandardCharsets.UTF_8);
        String decoded = new String(encoded, StandardCharsets.UTF_8);
        System.out.println("round-trip: " + decoded);

        Path file = Files.createTempFile("explicit-charset-", ".txt");
        try {
            Files.write(file, encoded);
            try (BufferedReader reader =
                    Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                System.out.println("file: " + reader.readLine());
            }

            byte[] malformedUtf8 = {(byte) 0xC3, (byte) 0x28};
            try {
                StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(malformedUtf8));
                throw new AssertionError("Invalid UTF-8 was accepted");
            } catch (CharacterCodingException expected) {
                System.out.println("malformed UTF-8 rejected");
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 ExplicitCharsetDemo.java
java ExplicitCharsetDemo
~~~

Output:

~~~text
round-trip: Xin chào – Java
file: Xin chào – Java
malformed UTF-8 rejected
~~~

The temporary file is deleted in `finally`. The reader is closed with try-with-resources. The same UTF-8 charset is used for encoding and decoding, so the text is restored accurately.

## 8. Common Mistakes

| Mistake | Cause | How to fix |
| --- | --- | --- |
| Using `new String(bytes)` or `getBytes()` | Relies on JVM default charset | Pass an explicit charset |
| Decoding UTF-8 with another charset | Writer and reader do not use the same encoding contract | Determine charset from format or protocol |
| Thinking `String.length()` is the byte count | `length()` counts UTF-16 code units | Count bytes after encoding with the actual charset |
| Using `new String()` to validate invalid data | Convenience API can replace malformed data | Use `CharsetDecoder` with `REPORT` |
| Writing characters outside the charset's range | Target charset cannot represent the character | Use a suitable charset or `CharsetEncoder` with an explicit error policy |
| Reading large files with `readAllBytes()` | Loads entire data into memory | Use a buffered reader and process as a stream |
| Converting binary data to String | Charset decoding alters byte interpretation | Keep binary data as bytes/streams |
| Thinking a charset strips BOM or normalizes Unicode | Encoding and format/normalization are separate steps | Follow the format contract and use `Normalizer` when needed |
| Closing InputStream separately while Reader is still in use | Reader manages the underlying byte stream | Establish one owner to close the resource |

## 9. Best Practices

1. Determine the charset from the file or protocol contract before decoding bytes.
2. Specify the charset explicitly at every byte/text conversion boundary.
3. Prefer `StandardCharsets.UTF_8` when the format specifies UTF-8; do not assume every source uses UTF-8.
4. Use `InputStreamReader`/`OutputStreamWriter` with a clear charset for stream I/O.
5. Use `Files.newBufferedReader(path, charset)` and `Files.newBufferedWriter(path, charset)` for text files.
6. Use buffered readers/writers for large data; avoid loading entire files into memory unnecessarily.
7. Use `CharsetDecoder` or `CharsetEncoder` with `REPORT` when data must be strictly valid.
8. Only use `REPLACE` or `IGNORE` when business logic accepts replacement or data loss.
9. Keep binary data in byte form; do not convert it to String for storage or forwarding.
10. Distinguish encoding, BOM, and Unicode normalization; handle each according to its specification.
11. Manage Readers/Writers and underlying streams with try-with-resources and clear ownership.

## 10. Self-Check

- Why is `byte[]` not enough to restore text? Because bytes do not carry charset information; you must know the source's encoding rules.
- What is `StandardCharsets.UTF_8` used for? Explicitly specifying UTF-8 when encoding or decoding.
- Does `new String(bytes)` use an explicit charset? No, it uses the JVM's default charset.
- Why pass a charset even when modern JDKs default to UTF-8? Because external files or protocols may specify a different charset, and the data contract should be explicit.
- What does `InputStreamReader` do? Converts bytes from an InputStream into characters according to a charset.
- What does `OutputStreamWriter` do? Converts characters into bytes according to a charset.
- When should `CharsetDecoder` with `REPORT` be used? When malformed or unmappable bytes must be detected and rejected.
- Is `new String(bytes, charset)` a strict encoding validation option? No; use a decoder with `REPORT` when errors must be raised.
- Why does `String.length()` not give the UTF-8 byte count? Because it counts UTF-16 code units; byte count depends on the charset and content.
- Should images or compressed files be converted to String? No; keep binary data as bytes or streams.

Core takeaway: **the charset is part of the data contract**. Choose the right charset on both reading and writing, use a decoder/encoder with an appropriate error policy, and manage streams clearly to avoid text corruption or data loss.