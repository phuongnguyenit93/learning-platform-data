# Independence of In-Memory UTF-16 from External File Encodings

## 1. String in Java and bytes in files are two different layers

A `String` in Java is text data manipulated through the string API. When reading or writing files, text data must go through a conversion step between strings and bytes using a character encoding (charset).

These two concepts are related yet not identical:

- **String representation in Java:** the `String` API defines operations in UTF-16 code units. `charAt()` returns a `char`, `length()` counts code units, and code point APIs support combining surrogate pairs.
- **File encoding:** files store bytes. A charset specifies how to convert text values into bytes and how to decode bytes back into text.
- **Bytes do not inherently carry a charset name:** the same sequence of bytes can be decoded into different text if a different charset is chosen.
- **Reading and writing must agree on a contract:** writer and reader must use the charset specified by the file format or protocol.

For example, the string `"Java"` is the same text value in the program, yet the bytes written out differ among UTF-8, UTF-16BE, and UTF-16LE.

This lesson belongs to the **Unicode** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on the independence between `String`'s UTF-16 model and file encoding, the role of `Charset`, UTF-8/UTF-16, byte order mark (BOM), charset-based read/write APIs, malformed input errors, round-trip verification, and rules to maintain in modern Java applications.

## 2. String's UTF-16 model is an API contract

Java uses the UTF-16 model for string operations at the API level:

- `char` is a 16-bit UTF-16 code unit.
- `String.length()` returns the number of code units.
- `String.charAt(index)` accesses one code unit.
- Supplementary code points are represented by a surrogate pair.
- `codePointAt()` and related APIs help process code points instead of individual code units.

Example:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

System.out.println(text.length()); // 4
System.out.println(text.codePointCount(0, text.length())); // 3
~~~

The string has three code points yet four UTF-16 code units. This is a rule observable through the API, not a claim that every JVM version always stores every `String` using a `char[]` array.

### Physical storage can be optimized by the JVM

Since Java 9, Compact Strings allows some `String`s to be physically stored using a byte array with an appropriate coder, such as Latin-1 or UTF-16. This is an implementation detail aimed at saving memory. It does not change the API contract regarding UTF-16 indexes, `length()`, `charAt()`, or how applications choose a charset when writing files.

Therefore, one must distinguish:

| Layer | What is specified |
|---|---|
| String API model | Operations by UTF-16 code unit |
| How the JVM stores String objects | Implementation detail, can be optimized by version |
| Charset during I/O | Rules to convert text into bytes and vice versa |
| File/protocol format | Specific charset and byte rules that both sides must follow |

Do not try to access the internal structure of `String` to infer a file's encoding. To know the output bytes, look at the charset used at the I/O step.

## 3. Charset is a mapping between text and bytes

`Charset` describes a character set and how to encode/decode between character sequences and byte sequences. A charset can map a code point to one or more bytes, depending on the encoding.

Example with the same character `A`:

| Charset | Bytes in hexadecimal |
|---|---|
| UTF-8 | `41` |
| UTF-16BE | `00 41` |
| UTF-16LE | `41 00` |

With supplementary code point `U+1F600`:

| Charset | Bytes in hexadecimal |
|---|---|
| UTF-8 | `F0 9F 98 80` |
| UTF-16BE | `D8 3D DE 00` |
| UTF-16LE | `3D D8 00 DE` |

The source string has the same Unicode content, yet the bytes differ. Therefore, one cannot look at a few bytes and assume they are UTF-8 or UTF-16 without a format contract.

Common charsets in applications:

- **UTF-8:** encodes Unicode using one to four bytes for each valid code point; usually the default choice for new files and protocols.
- **UTF-16BE:** UTF-16 with big-endian byte order.
- **UTF-16LE:** UTF-16 with little-endian byte order.
- **UTF-16:** UTF-16 encoding with a mechanism to determine byte order via BOM when present; when absent, the charset's rule determines the default order.

Choose the encoding according to the specification of the data-receiving system, not by intuition or by the configuration of the running machine.

## 4. UTF-8 and UTF-16 encode the same code point differently

UTF-8 encodes Unicode scalar values using a variable number of bytes according to the value:

- U+0000 to U+007F uses one byte.
- Larger values use two, three, or four bytes according to UTF-8 ranges.
- Supplementary code points are encoded using four bytes.

UTF-16 uses one code unit for code points in the BMP outside the surrogate range, and one surrogate pair for supplementary code points. Each code unit occupies two bytes when written as UTF-16; byte order depends on UTF-16BE or UTF-16LE.

Example `U+1F600`:

- In Java's UTF-16 model: high surrogate `D83D` and low surrogate `DE00`.
- In UTF-8: bytes `F0 9F 98 80`.
- In UTF-16BE: bytes `D8 3D DE 00`.
- In UTF-16LE: bytes `3D D8 00 DE`.

Surrogate pairs are a UTF-16 representation detail. Do not write the two surrogate code units directly as UTF-8 bytes; the encoder converts the corresponding code point to the standard UTF-8 byte sequence.

## 5. Do not confuse byte length with String.length()

`String.length()` returns the number of UTF-16 code units. Byte length after encoding depends on the charset and content.

~~~java
import java.nio.charset.StandardCharsets;

String value = "A" + new String(Character.toChars(0x1F600));

byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
byte[] utf16be = value.getBytes(StandardCharsets.UTF_16BE);

System.out.println(value.length()); // 3
System.out.println(utf8.length);    // 5
System.out.println(utf16be.length); // 6
~~~

The string has three UTF-16 code units: `A` and two code units of the supplementary character. In UTF-8, `A` occupies one byte and the emoji occupies four bytes, totaling five bytes. In UTF-16BE, three code units occupy six bytes.

Do not use `String.length()` to compute network payload sizes or file storage capacity. If a byte limit is needed, encode with the actual charset first and measure byte length or use an encoder in a manner suitable for the data stream.

## 6. Charset.defaultCharset() and environment dependency risks

Some older APIs use the environment's default charset if the caller does not specify a charset:

~~~java
byte[] bytes = text.getBytes();
String decoded = new String(bytes);
~~~

These two calls use the JVM's default charset. If writer and reader run in two environments with different default charsets, data can suffer from mojibake (garbled text).

`Charset.defaultCharset()` indicates the default charset currently used by the JVM. In JDKs prior to Java 18, the value typically depended on the runtime environment and system configuration. Since JDK 18, UTF-8 became the default charset in standard configurations per JEP 400, yet applications should still specify a charset when the data format requires a specific encoding.

Practical rules:

- For files created and read back by the application, choose an explicit charset.
- For protocols or file formats, follow the specification.
- For user-supplied data from a source with a specified encoding, use that exact encoding.
- Only use the default charset when the API contract genuinely requires environment dependence.

Do not take the fact that a current machine defaults to UTF-8 as proof that all legacy files or all external systems use UTF-8.

## 7. Specifying charsets explicitly in Java 5 and modern Java

`Charset` has been in the standard library since Java 1.4, so Java 5 can already select charsets explicitly via `Charset.forName()`:

~~~java
import java.nio.charset.Charset;

Charset utf8 = Charset.forName("UTF-8");
~~~

Overloads accepting a charset name in `String` and I/O streams can also be used:

~~~java
String text = new String(bytes, "UTF-8");
byte[] bytes = text.getBytes("UTF-8");
~~~

Overloads using a charset name may require handling `UnsupportedEncodingException`. For standard charsets supported by Java runtimes, the name `UTF-8` is a common choice.

Since Java 7, `StandardCharsets` provides type-safe constants for standard charsets:

~~~java
import java.nio.charset.StandardCharsets;

byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
~~~

`StandardCharsets.UTF_8`, `UTF_16`, `UTF_16BE`, and `UTF_16LE` help avoid charset name typos and eliminate handling checked exceptions solely because a charset name is unsupported.

The overloads `String.getBytes(Charset)` and `new String(byte[], Charset)` exist since Java 6. Thus, Java 5 uses overloads accepting charset names; Java 6 can pass `Charset`; Java 7+ can combine these overloads with `StandardCharsets`.

When writing Java 5 compatible content, use `Charset.forName("UTF-8")` or charset name overloads. In modern code, prefer `StandardCharsets`.

## 8. Converting String to byte[] using getBytes()

`String.getBytes(Charset)` (available since Java 6) converts a string to bytes using the chosen charset. Example:

~~~java
import java.nio.charset.StandardCharsets;

String message = "Xin chào";
byte[] payload = message.getBytes(StandardCharsets.UTF_8);
~~~

There is no single byte representation for every string. Choose UTF-8, UTF-16BE, UTF-16LE, or another charset according to the data contract.

If using the overload without passing a charset:

~~~java
byte[] payload = message.getBytes();
~~~

the application depends on the default charset. This can make results differ across environments or runtime versions.

With Java 5, one can write:

~~~java
import java.io.UnsupportedEncodingException;

try {
    byte[] payload = message.getBytes("UTF-8");
} catch (UnsupportedEncodingException e) {
    throw new IllegalStateException("UTF-8 không được hỗ trợ", e);
}
~~~

For new applications, avoid repeating string-based charset names if `StandardCharsets.UTF_8` can be used.

## 9. Converting byte[] to String using the corresponding charset

When decoding, one must use the charset matching the encoding that produced the bytes. The constructor `String(byte[], Charset)` exists since Java 6; in Java 5 use the overload accepting a charset name:

~~~java
import java.nio.charset.StandardCharsets;

byte[] payload = message.getBytes(StandardCharsets.UTF_8);
String decoded = new String(payload, StandardCharsets.UTF_8);

System.out.println(message.equals(decoded)); // true
~~~

If the actual bytes are UTF-8 yet the caller decodes with UTF-16LE, the result can be nonsensical characters, replacement characters, or unexpected data. Producing a `String` does not mean the decoder chose the right charset.

With Java 5, use the charset name:

~~~java
String decoded = new String(payload, "UTF-8");
~~~

The charset name overload can throw `UnsupportedEncodingException`. When decoding bytes from files or networks, the charset must come from a specification, metadata, or a trusted protocol, not guessed from the first few bytes.

## 10. Reading files with InputStreamReader and Charset

`InputStream` provides bytes. `InputStreamReader` is the bridge converting bytes into characters according to a charset:

~~~java
import java.io.BufferedReader;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.nio.charset.Charset;

Charset charset = Charset.forName("UTF-8");

BufferedReader reader = new BufferedReader(
    new InputStreamReader(
        new FileInputStream("messages.txt"),
        charset
    )
);

try {
    String line;

    while ((line = reader.readLine()) != null) {
        process(line);
    }
} finally {
    reader.close();
}
~~~

This example uses APIs existing prior to Java 5 and specifies the charset explicitly. `InputStreamReader` performs byte decoding; `BufferedReader` supports reading line by line efficiently.

Do not use default `FileReader` if the file has a known encoding and the constructor being used does not allow specifying a charset. A clear alternative is wrapping `FileInputStream` with `InputStreamReader` with an explicit charset.

In modern applications, NIO.2 APIs can be used to read files with an explicitly passed charset; the following section presents APIs added across versions.

## 11. Writing files with OutputStreamWriter and Charset

`OutputStream` writes bytes. `OutputStreamWriter` converts characters into bytes according to the chosen charset:

~~~java
import java.io.BufferedWriter;
import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.Charset;

Charset charset = Charset.forName("UTF-8");

BufferedWriter writer = new BufferedWriter(
    new OutputStreamWriter(
        new FileOutputStream("messages.txt"),
        charset
    )
);

try {
    writer.write("Xin chào");
    writer.newLine();
} finally {
    writer.close();
}
~~~

`OutputStreamWriter` is the encoding conversion class. `BufferedWriter` reduces small writes and provides `newLine()`.

Close the writer to flush data remaining in the buffer and release the stream. In the example, the method owning the file should close the writer. If the stream is owned by the caller, follow the ownership contract so as not to close the resource prematurely.

Do not use `FileOutputStream` to write characters directly by casting each `char` to byte. That approach ignores charset and corrupts data outside the ASCII range.

## 12. Modern NIO APIs for reading and writing text

Java 7 added NIO.2 with `Path`, `Files`, and `StandardCharsets`. One can read line by line with:

~~~java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

Path path = Paths.get("messages.txt");

try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;

    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

Content can be written:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

Path path = Paths.get("messages.txt");

Files.write(
    path,
    "Xin chào".getBytes(StandardCharsets.UTF_8)
);
~~~

Java 11 added `Files.readString(path, charset)` and `Files.writeString(path, text, charset, options...)` to read/write entire text files more conveniently:

~~~java
String content = Files.readString(path, StandardCharsets.UTF_8);

Files.writeString(
    path,
    content,
    StandardCharsets.UTF_8
);
~~~

`readString` reads the entire content into memory, so only use it for files of appropriate size. For large files or when streaming processing is needed, use buffered readers/writers.

Distinguishing API versions:

| API | Version |
|---|---|
| `Charset`, `InputStreamReader`, `OutputStreamWriter` | Existed before Java 5 |
| `StandardCharsets`, `Path`, `Files.newBufferedReader` | Java 7 |
| `Files.readString`, `Files.writeString` | Java 11 |

This preserves the Java 5 foundation of the lesson while pointing out convenient options in modern Java.

## 13. BOM and byte order of UTF-16

BOM (Byte Order Mark) is a marker at the beginning of a byte stream. In UTF-16, a BOM can indicate byte order:

- `FE FF` indicates big-endian.
- `FF FE` indicates little-endian.

The `UTF-16` charset can use a BOM to determine byte order. When there is no BOM, UTF-16 defaults to big-endian. `UTF-16BE` and `UTF-16LE` specify the byte order explicitly in the charset name.

UTF-8 does not need a BOM to identify the encoding. Some tools still write three bytes `EF BB BF` at the start of a file as an identification mark. When reading with a standard UTF-8 decoder, the BOM may be retained as character `U+FEFF` at the beginning of the content; do not assume every Java API strips it automatically.

If a file format allows a BOM, handle the BOM per the format specification. Do not delete every `U+FEFF` character at arbitrary positions in the text because it can also be a meaningful content character in data.

## 14. Charset does not automatically normalize Unicode

Two strings can look identical yet have different code point sequences. For example, an accented letter can be represented by:

- A precomposed code point (composed form).
- A base letter plus combining marks (decomposed form).

UTF-8 or UTF-16 encoding only converts existing code points into bytes. It does not automatically normalize both forms into the same code point sequence.

In Java 6+, `java.text.Normalizer` supports Unicode normalization:

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
    input,
    Normalizer.Form.NFC
);
~~~

Choose NFC, NFD, NFKC, or NFKD according to the data contract and comparison requirements. Do not arbitrarily normalize all data if the system must preserve the original input form, digital signatures, or original bytes.

Charset solves encoding; normalization solves equivalent representation forms of text. Both steps may appear together in a processing pipeline yet have different goals.

## 15. Malformed input and unmappable characters

There are two common types of issues during conversion:

- **Malformed input:** a byte sequence or UTF-16 code unit invalid under the charset in use, such as structurally invalid UTF-8 bytes or a high surrogate without a corresponding low surrogate.
- **Unmappable character:** a valid character in text that cannot be represented in the target charset, such as a Unicode character absent from an older single-byte charset.

Some convenience APIs may replace erroneous data with a replacement character per default policy. If data must be preserved or rejected on error, use `CharsetEncoder`/`CharsetDecoder` and set `CodingErrorAction.REPORT`.

Example of a strict encoder:

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    ByteBuffer bytes = encoder.encode(CharBuffer.wrap(text));
    // ghi bytes sau khi encoding thành công
} catch (CharacterCodingException e) {
    // từ chối hoặc báo lỗi dữ liệu đầu vào
}
~~~

A strict decoder uses a similar configuration:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

String decoded = decoder.decode(ByteBuffer.wrap(bytes)).toString();
~~~

`decode()` can throw `CharacterCodingException`. Choose `REPORT` when needing to detect erroneous data; choose `REPLACE` only when product requirements permit substitution and data loss is acceptable.

## 16. Round-trip: encoding then decoding must use the same charset

For a well-formed string and a charset capable of fully representing the data, encoding then decoding with the same charset must restore the original content:

~~~java
import java.nio.charset.StandardCharsets;

String original = "Xin chào " + new String(Character.toChars(0x1F600));

byte[] bytes = original.getBytes(StandardCharsets.UTF_8);
String restored = new String(bytes, StandardCharsets.UTF_8);

System.out.println(original.equals(restored)); // true
~~~

Conditions for a round-trip to preserve equality:

- Encoder and decoder use the same charset and same byte order convention.
- The charset can represent the content.
- There is no unintended normalization or content transformation step.
- There is no malformed input being replaced.
- No BOM is stripped or added contrary to the file contract.

If encoded with one charset and decoded with another, the result is not guaranteed. If the target encoding cannot represent a character, the bytes may contain a replacement per API policy or a strict encoder will report an error.

Do not merely check whether the file was created. Read it back using the specified charset and compare content when needing to verify an I/O pipeline.

## 17. Source code encoding differs from runtime data encoding

The encoding of a Java source code file is a different concern from the encoding of data files read/written by the program.

For example, a `.java` file can be saved in UTF-8 and the compiler needs to know how to decode the source:

~~~text
javac -encoding UTF-8 Example.java
~~~

Meanwhile, the program may read a data file using UTF-16LE or write a protocol using UTF-8. Saving source code in UTF-8 does not automatically force every runtime file to use UTF-8, and vice versa.

In modern builds, configure source encoding explicitly in the build tool and ensure IDE/CI use the same rule. For runtime files, pass the charset explicitly into I/O APIs.

Do not rely on the default encoding of an editor or build machine to determine the encoding of production data.

## 18. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking String is UTF-8 bytes | Misreads the data model | Distinguish String and byte[] |
| Thinking JVM always stores String using char[] | Relies on implementation details | Use the UTF-16 API contract, do not rely on internal layout |
| Using getBytes() without passing a charset | Result depends on default charset | Pass charset per specification |
| Using new String(bytes) without passing a charset | Can decode data wrongly | Use the charset used during encoding |
| Decoding UTF-8 with UTF-16 | Mojibake or replacement characters | Synchronize charset between both sides |
| Using String.length() to calculate bytes | Wrong payload limit | Encode then measure bytes or use an encoder |
| Writing each char directly as a byte | Loses Unicode data | Use Writer/CharsetEncoder |
| Not distinguishing UTF-16BE and UTF-16LE | Swaps bytes in each code unit | Choose byte order per format |
| Automatically stripping every U+FEFF | Accidentally deletes content characters | Handle BOM at start of file per specification |
| Thinking UTF-8 needs a BOM | Creates unnecessary dependency | Use UTF-8 without BOM unless format requires it |
| Thinking encoding automatically normalizes diacritics | String comparison fails expectations | Use Normalizer per contract |
| Ignoring malformed input | Data is silently replaced | Use strict encoder/decoder when needed |
| Thinking source encoding dictates runtime file encoding | Reads/writes production files with wrong charset | Configure separately for source and I/O |

## 19. Practical example: reading and writing UTF-8 text

The example uses modern NIO APIs, specifying UTF-8 in both directions:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class Utf8FileExample {

    public static void main(String[] args) throws IOException {
        Path path = Paths.get("message.txt");

        String content = "Xin chào "
            + new String(Character.toChars(0x1F600))
            + System.lineSeparator();

        Files.writeString(
            path,
            content,
            StandardCharsets.UTF_8
        );

        String restored = Files.readString(
            path,
            StandardCharsets.UTF_8
        );

        if (!content.equals(restored)) {
            throw new IllegalStateException("Round-trip không khớp");
        }

        System.out.println("Đã ghi và đọc lại UTF-8 thành công");
    }
}
~~~

`Files.writeString` and `Files.readString` require Java 11+. For Java 7 through Java 10, use `Files.newBufferedWriter` and `Files.newBufferedReader` with `StandardCharsets.UTF_8`. For Java 5, use `OutputStreamWriter` and `InputStreamReader` with `Charset.forName("UTF-8")` as in previous sections.

The example illustrates the text flow; real applications must define overwrite/append policies, permissions, file size limits, and error handling per requirements.

## 20. Self-check exercises

### Exercise 1 — String and bytes

Does `String.length()` return the number of UTF-8 bytes when writing a file?

**Answer:** No. It returns the number of UTF-16 code units per the String API. The number of bytes depends on the charset and content.

### Exercise 2 — Same content, different bytes

Why does `"A"` have UTF-8 byte `41` yet UTF-16BE bytes `00 41`?

**Answer:** UTF-8 and UTF-16BE are two different encodings for the same code point. The charset determines byte count and byte order.

### Exercise 3 — Default charset

Why shouldn't `getBytes()` be used for a file whose format specifies UTF-8?

**Answer:** This overload uses the JVM's default charset. UTF-8 must be passed explicitly for consistent results.

### Exercise 4 — UTF-16 byte order

How do `UTF-16BE` and `UTF-16LE` differ?

**Answer:** They specify the byte order within each UTF-16 code unit: big-endian and little-endian.

### Exercise 5 — BOM

Does UTF-8 require a BOM for a decoder to recognize the encoding?

**Answer:** No. UTF-8 determines its byte structure intrinsically. Some formats or tools may add a BOM by their own convention.

### Exercise 6 — Strict decoding

When needing to reject malformed UTF-8 bytes instead of replacing them with a replacement character, which policy should be used?

**Answer:** Configure `CharsetDecoder` with `CodingErrorAction.REPORT`.

### Exercise 7 — Normalization

Can two visually identical strings still differ even when both are encoded in UTF-8?

**Answer:** Yes. One string may use a precomposed code point, while the other uses a base character plus combining marks. Charsets do not automatically normalize; use `Normalizer` if the contract requires it.

### Exercise 8 — Source and runtime

Does saving a Java source file in UTF-8 force runtime files to also be UTF-8?

**Answer:** No. Source encoding and runtime data charset are two independent configurations.

## 21. Takeaways for application in modern Java

**`String` and file bytes belong to two different layers.** Java String has a UTF-16 code unit API model, while a charset specifies how text is encoded into bytes. The JVM can optimize how String is physically stored, yet that does not determine the file's encoding.

Always choose a charset according to the data contract. Use `Charset.forName("UTF-8")` with Java 5 APIs, `StandardCharsets.UTF_8` from Java 7 onward, and modern `Files` APIs when appropriate. Specify the charset on both read and write sides; avoid relying on the default charset. UTF-8 does not need a BOM, while UTF-16 has byte order rules that must be specified clearly.

When data must be preserved, use encoders/decoders with `CodingErrorAction.REPORT` to detect malformed or unmappable input. Verify round-trip using the exact charset, handle BOM according to format, and remember normalization is a separate step from encoding. These principles keep Unicode data consistent across memory, files, deployment environments, and interchange systems.
