# Java 7 — Character Sets: The Role of StandardCharsets in Text Processing

## 1. Why Is StandardCharsets Needed?

Text in a Java program is a `String`, but files, network packets, and many external APIs transmit **bytes**. To convert between these two forms, a program must choose the right **charset (character set)**. If the writer uses UTF-8 while the reader decodes using a different charset, Vietnamese text may be displayed incorrectly, lose diacritics, or turn into replacement characters.

Since **Java 7**, `java.nio.charset.StandardCharsets` provides `Charset` constants guaranteed to be available on the Java platform. Instead of relying on the machine's default charset or a charset name written as a string, you can explicitly specify:

`�``java
byte[] data = text.getBytes(StandardCharsets.UTF_8);
String restored = new String(data, StandardCharsets.UTF_8);
`�``

These are **two illustrative lines inside a method**, requiring a `String text` variable and importing `java.nio.charset.StandardCharsets`. The first line performs **encoding** (characters → bytes); the second performs **decoding** (bytes → characters). Both ends use the same charset, so valid text is restored accurately.

**The value of StandardCharsets** lies in clarity and reproducibility: the source code expresses the byte contract of the data, rather than "guessing the encoding based on the machine". This class remains useful on JDK 17+; the lesson's knowledge does not require running the outdated JDK 7.

## 2. Unicode, Java String, UTF-8, and Charset Are Different Concepts

- **Unicode code point** is the identifier value of a character, for example `U+00E0` for “à”, `U+2615` for “☕”.
- **String in Java** has the semantics of a sequence of UTF-16 code units; Unicode characters outside the BMP can occupy **two `char`s**. This does not mean Java always outputs UTF-16 bytes when writing files.
- **Charset** defines the conversion between character sequences and bytes. `UTF-8`, `UTF-16`, `ISO-8859-1`, and `US-ASCII` are different charsets.
- **Encoding** converts a String into bytes. **Decoding** converts bytes into a String. The charset must match the actual data format.

`�``text
Java String
   │ encode with StandardCharsets.UTF_8
   ▼
byte[]  ───── write file / send HTTP / transmit over network ─────► byte[]
                                                                     │ decode UTF-8
                                                                     ▼
                                                                 Java String
`�``

For example, the character “à” is encoded in UTF-8 as `C3 A0`, whereas in ISO-8859-1 it is `E0`. If two UTF-8 bytes are decoded as ISO-8859-1, “Ã” and a special whitespace character may appear instead of “à”. This is a **charset error** and cannot be reliably fixed by changing the font.

`String.length()` measures the number of UTF-16 code units, **not the number of UTF-8 bytes or the number of Unicode code points**. A single character may require multiple bytes depending on the charset.

## 3. Standard Charset Constants and Version Scope

On **Java 17**, there are six `Charset` constants in `StandardCharsets`:

| Constant | Meaning | Use case |
| --- | --- | --- |
| `UTF_8` | Unicode in UTF-8 form | **Preferred for new text** when there are no other constraints |
| `UTF_16` | UTF-16 with BOM/byte order rules | Files or protocols that specify UTF-16 |
| `UTF_16BE` | Big-endian UTF-16 | Formats specifying BE byte order |
| `UTF_16LE` | Little-endian UTF-16 | Formats specifying LE byte order |
| `ISO_8859_1` | Latin-1, representing U+0000..U+00FF | Legacy data or protocols that truly use Latin-1 |
| `US_ASCII` | 7-bit ASCII | Formats that only allow ASCII |

Using `StandardCharsets.UTF_8` instead of an arbitrary string helps avoid typos in the name and eliminates the need to handle the case where Java does not support UTF-8. In JDK 17, all six charsets above are guaranteed to be available.

**Update note:** Since **JDK 22**, `StandardCharsets` added `UTF_32`, `UTF_32BE`, and `UTF_32LE`. These are real APIs on newer JDKs, but **must not be used directly in code compiled with `--release 17`**. Distinguish between "current API" and "API available in the target release".

`StandardCharsets` **does not auto-detect** the charset from bytes. It only provides constants so the program uses a known charset according to a file specification, protocol, or reliable configuration.

## 4. UTF-8 Is a Common Choice, but You Must Understand the Default Charset

For new Unicode data, UTF-8 has many advantages: compatibility with basic ASCII bytes, full Unicode representation, and widespread use in data exchange. Use UTF-8 if the system does not require another charset.

However, do not misunderstand the default rules:

- **JDK 17 and earlier:** `Charset.defaultCharset()` usually depends on the environment, locale, or operating system.
- **JDK 18 and later:** JEP 400 makes UTF-8 the **default charset of Java SE APIs that depend on the default charset**. There are cases where it runs under compatibility configurations or custom settings.
- Some APIs, such as `Files.readString(path)` and `Files.writeString(path,text)` since JDK 11, **are already specified to use UTF-8** when no Charset is passed, rather than using the default charset.
- Do not assume every terminal, console, driver, database, or network protocol automatically uses UTF-8. Those boundaries have their own contracts.

The following two examples **do not have the same guarantee**:

`�``java
byte[] explicit = text.getBytes(StandardCharsets.UTF_8);
byte[] implicit = text.getBytes(); // Runtime default charset.
`�``

This is a snippet inside a method that has `String text`. For files and protocols specified as UTF-8, prefer the `explicit` version. Changing the default charset can cause hard-to-reproduce bugs if you rely on `getBytes()`, `new String(bytes)`, or `new InputStreamReader(in)` without passing a charset.

Using `Charset.defaultCharset()` is not always wrong: it makes sense for code that **intentionally operates according to the environment's encoding** or for diagnostics. However, it cannot replace charset metadata for external data.

## 5. Complete Java 17+ Program and Exact Output

The program uses `HexFormat` (available since Java 17) to display bytes in hex without depending on the terminal's font. It tests UTF-8, Latin-1, ASCII, UTF-16 BOM encoding/decoding, invalid byte handling, and round-trip through a temporary file.

Create the file **`StandardCharsetsDemo.java`**:

`�``java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HexFormat;
import java.util.Locale;

public class StandardCharsetsDemo {
    public static void main(String[] args) throws Exception {
        String text = "Ch\u00E0o \u2615";
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);

        System.out.println("UTF-8 bytes = " +
                HexFormat.of().formatHex(utf8));
        System.out.println("UTF-8 round-trip = " +
                text.equals(new String(utf8, StandardCharsets.UTF_8)));

        System.out.println("Latin-1 bytes = " +
                HexFormat.of().formatHex(
                        "caf\u00E9".getBytes(StandardCharsets.ISO_8859_1)));
        System.out.println("ASCII fallback = " +
                HexFormat.of().formatHex(
                        "caf\u00E9".getBytes(StandardCharsets.US_ASCII)));
        System.out.println("UTF-16 bytes = " +
                HexFormat.of().formatHex(
                        "A".getBytes(StandardCharsets.UTF_16)));

        byte[] invalidUtf8 = {(byte) 0xC3, (byte) 0x28};
        String lenient = new String(invalidUtf8, StandardCharsets.UTF_8);
        System.out.println("Lenient first = U+" +
                String.format(Locale.ROOT, "%04X", lenient.codePointAt(0)));

        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(invalidUtf8));
        } catch (CharacterCodingException ex) {
            System.out.println("Strict error = " +
                    ex.getClass().getSimpleName());
        }

        Path temp = Files.createTempFile("standard-charsets-demo-", ".txt");
        try {
            Files.writeString(temp, text, StandardCharsets.UTF_8);
            String loaded = Files.readString(temp, StandardCharsets.UTF_8);
            System.out.println("File round-trip = " + text.equals(loaded));
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
`�``

Compile and run:

`�``bash
javac --release 17 StandardCharsetsDemo.java
java StandardCharsetsDemo
`�``

**Exact stdout:**

`�``text
UTF-8 bytes = 4368c3a06f20e29895
UTF-8 round-trip = true
Latin-1 bytes = 636166e9
ASCII fallback = 6361663f
UTF-16 bytes = feff0041
Lenient first = U+FFFD
Strict error = MalformedInputException
File round-trip = true
`�``

**Explanation:**

1. `"Ch\u00E0o \u2615"` is “Chào ☕”. “à” becomes `C3 A0`, and “☕” becomes `E2 98 95` in UTF-8. The entire byte sequence is `4368c3a06f20e29895`.
2. The round-trip uses the same `UTF_8`, so `text.equals(restored)` returns true.
3. “é” is `E9` in ISO-8859-1 but **cannot be represented in US-ASCII**; the `getBytes(Charset)` overload uses a replacement byte, so `caf?` becomes `6361663f`.
4. When encoding “A”, `UTF_16` uses big-endian with a BOM `FE FF`, producing `FE FF 00 41`.
5. `C3 28` is not a valid UTF-8 sequence. The `String(byte[], UTF_8)` constructor replaces the invalid part with U+FFFD, while a strict decoder with `REPORT` throws `MalformedInputException`.
6. Reading/writing a temporary file with the same UTF-8 succeeds. The `finally` block cleans up the file. In real applications, `IOException` must be handled according to the contract; `throws Exception` on `main` is only for brevity in the demo program.

Use Java 17 or higher to run the code above. The core parts of `StandardCharsets` have existed since Java 7, while `HexFormat` and `Files.readString/writeString` are newer APIs and are all suitable for JDK 17+.

## 6. Reading and Writing Text Files with the Right Charset

### 6.1. Small Files: Files.readString / Files.writeString

`�``java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("notes.txt");
Files.writeString(path, "Nội dung tiếng Việt", StandardCharsets.UTF_8);
String contents = Files.readString(path, StandardCharsets.UTF_8);
`�``

This is a Java 17+ snippet inside a method that handles `IOException`. For large files, avoid loading the entire content into RAM. This API does not automatically guarantee that writes are atomic transactions; if you are creating critical configuration files, design error handling and safe writes separately.

### 6.2. Large Files: newBufferedReader/newBufferedWriter

`�``java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
`�``

This is a snippet inside a method with `Path path`, a `process` method, imports, and `IOException` handling. `var` has been available since Java 10. TWR closes the reader even if an error occurs. For writing multiple lines:

`�``java
try (var writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    writer.write("Dòng 1");
    writer.newLine();
    writer.write("Dòng 2");
}
`�``

This snippet also requires `Path path` and IOException handling. Passing an explicit charset is especially important when files must be read across different operating systems or services.

### 6.3. Converting Byte Streams to Character Streams

`�``java
Reader reader = new InputStreamReader(inputStream, StandardCharsets.UTF_8);
Writer writer = new OutputStreamWriter(outputStream, StandardCharsets.UTF_8);
`�``

This is a snippet with `InputStream inputStream`, `OutputStream outputStream`, and `import java.io.*`. Wrappers convert between bytes ↔ characters; closing a reader/writer may also close the underlying stream, so you must determine **who owns the stream**. If the caller still needs to use the stream after the method, do not close it arbitrarily.

For new Unicode files/protocols, you should not choose the `new InputStreamReader(in)` or `new OutputStreamWriter(out)` overloads without a charset when the actual requirement is UTF-8.

## 7. Choosing the Right API; Not Every Overload Has the Same Default

| API | When no Charset is passed | When UTF-8 is explicitly required |
| --- | --- | --- |
| `text.getBytes()` | Uses the runtime's default charset | `text.getBytes(StandardCharsets.UTF_8)` |
| `new String(bytes)` | Uses the runtime's default charset | `new String(bytes, StandardCharsets.UTF_8)` |
| `new InputStreamReader(in)` | Uses the default charset | `new InputStreamReader(in, StandardCharsets.UTF_8)` |
| `new OutputStreamWriter(out)` | Uses the default charset | `new OutputStreamWriter(out, StandardCharsets.UTF_8)` |
| `Files.readString(path)` | **UTF-8 per Java 11+ API specification** | `Files.readString(path, StandardCharsets.UTF_8)` |
| `Files.writeString(path, text)` | **UTF-8 per Java 11+ API specification** | `Files.writeString(path, text, StandardCharsets.UTF_8)` |
| `Files.newBufferedReader(path)` | **UTF-8 per API specification** | `Files.newBufferedReader(path, StandardCharsets.UTF_8)` |

Do not state rules like "all Java APIs depend on `Charset.defaultCharset()`" or "all Java APIs always use UTF-8"; both are wrong if you do not consider the exact overload and JDK version.

## 8. Replace Characters or Reject Invalid Data?

Convenience overloads on `String`:

`�``java
String decoded = new String(bytes, StandardCharsets.UTF_8);
byte[] encoded = decoded.getBytes(StandardCharsets.US_ASCII);
`�``

is a snippet inside a method that has `byte[] bytes`. According to the Javadoc, both decode and encode with these `Charset`-accepting overloads may **replace malformed/unmappable data** with the default replacement character/byte. If used for content validation or formats requiring absolute accuracy, silent replacement can mask errors.

### 8.1. Strict UTF-8 Decoding

`�``java
static String strictUtf8(byte[] source)
        throws java.nio.charset.CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(java.nio.ByteBuffer.wrap(source))
            .toString();
}
`�``

This is an illustrative method inside a class that imports `StandardCharsets` and `CodingErrorAction`. For invalid UTF-8 bytes, the decoder can throw `MalformedInputException`. Use `REPORT` when a payload/configuration must be valid UTF-8. Do not use `IGNORE` just to keep the application running unless there is a clear business requirement.

### 8.2. Strict Encoding When the Target Cannot Represent Characters

`�``java
static java.nio.ByteBuffer strictEncode(
        String text, java.nio.charset.Charset charset)
        throws java.nio.charset.CharacterCodingException {
    return charset.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(java.nio.CharBuffer.wrap(text));
}
`�``

This is an illustrative method using `CodingErrorAction` inside a class. If encoding “é” with US-ASCII, the REPORT option throws `UnmappableCharacterException` instead of silently turning it into a question mark. The result is a `ByteBuffer`; valid data lies between `position` and `limit`, so do not assume every byte in capacity is payload.

**Distinction:** `malformed` means a byte/code unit that is invalid according to the charset rules; `unmappable` means a valid character that the target charset has no way to represent. `Charset` is immutable and safe to share; `CharsetDecoder/Encoder` are stateful and should not be shared concurrently across multiple threads.

## 9. UTF-16, Byte Order, and BOM

The term “UTF-16” must be understood together with byte order (*endianness*), because each UTF-16 code unit consists of two bytes.

- `StandardCharsets.UTF_16` uses **big-endian** when encoding and writes the **BOM `FE FF`**. When decoding, it recognizes the BOM if present and defaults to big-endian if absent.
- `StandardCharsets.UTF_16BE` uses fixed big-endian and does not automatically generate a BOM when encoding.
- `StandardCharsets.UTF_16LE` uses fixed little-endian and does not automatically generate a BOM when encoding.

Example “A” (U+0041):

| Charset | Hex when encoded |
| --- | --- |
| `UTF_8` | `41` |
| `UTF_16` | `FE FF 00 41` |
| `UTF_16BE` | `00 41` |
| `UTF_16LE` | `41 00` |

**A BOM is not a universal requirement for every Unicode file.** UTF-8 generally does not need a BOM. If a UTF-8 file starts with the three bytes `EF BB BF`, do not assume all readers will automatically strip them; they may be decoded as the character `U+FEFF` at the beginning of the string. When data may carry a BOM, specify and test the policy for accepting or stripping the BOM.

Do not confuse the fact that Java `String` has UTF-16 semantics with needing to write files in UTF-16. If the protocol specifies UTF-8, use `UTF_8` even though Java uses UTF-16 code units in its character APIs.

## 10. ISO-8859-1, US-ASCII, and Other Charsets

**ISO-8859-1** represents a limited Latin-1 character set. It is suitable when a file/protocol is **truly encoded in ISO-8859-1**, and is not suitable for most modern Unicode/Vietnamese text.

**US-ASCII** represents only 7-bit characters. It is reasonable for protocols that allow only ASCII, such as certain technical identifiers. If receiving free-form user text, validate it instead of silently converting non-ASCII characters into question marks.

**Windows-1252 is not ISO-8859-1**, even though many bytes match. If partner data requires a charset other than the six constants above:

`�``java
java.nio.charset.Charset sourceCharset =
        java.nio.charset.Charset.forName("windows-1252");
String content = new String(bytes, sourceCharset);
`�``

This is a snippet inside a method that has `byte[] bytes`. `Charset.forName(name)` can throw `IllegalCharsetNameException` or `UnsupportedCharsetException` if the name is invalid/unsupported. Use it when the charset is genuinely dictated by an external format; do not unnecessarily replace `StandardCharsets.UTF_8` with `Charset.forName("UTF-8")`.

Do not force UTF-8 onto a legacy file confirmed to use another charset and then conclude the file is corrupted when decoding fails.

## 11. Charsets in HTTP, JSON, CSV, and JDBC

**HTTP and APIs:** the charset must follow the media type standard and endpoint contract. A new JSON payload typically uses UTF-8; the code should make the bytes explicit when creating the body:

`�``java
String json = "{\"message\":\"Xin chào\"}";
byte[] body = json.getBytes(StandardCharsets.UTF_8);
`�``

This is an illustrative snippet. It is not a complete JSON serializer; for real data, use a JSON library to escape/serialize properly. Data charset cannot replace checking headers, content type, and schema.

**CSV:** CSV describes how rows/columns are separated, and does not guarantee a charset on its own. You need to know whether a partner exports CSV in UTF-8, UTF-16, or another encoding before parsing.

**JDBC:** database drivers and configurations usually handle mapping Java `String` to text columns. Do not manually convert a String into bytes and stuff it into a text column without a reason tied to a binary contract; `StandardCharsets.UTF_8` does not fix an incorrect DB charset/collation.

**Console/logs:** if bytes round-trip correctly but the terminal displays garbled text, inspect the console/font/encoding configuration separately. Do not alter protocol bytes just to make one terminal look right.

## 12. Identifying and Fixing Corrupted Accented Text (Mojibake)

Symptoms like “ChÃ o”, the replacement character `�`, or question marks may result from choosing the wrong charset, or because the data **was irreversibly altered** at an earlier step.

Debugging procedure:

1. **Find the first boundary that went wrong**: String before encoding, bytes in file, bytes upon receipt, String after decoding, or UI.
2. **Inspect the actual bytes in hex** in a safe test environment. Do not log full personal/secret data in production.
3. **Find the true charset** from metadata/protocol/partner; do not treat the machine's default charset as proof.
4. **Decode from the original bytes using the right charset**, verifying the result against a known sample.
5. **Check for repeated conversions**: some systems decode wrongly and then re-encode the wrong result as UTF-8; in that case the new bytes may still be valid UTF-8, while the content remains corrupted.
6. **Check for replacement**: if the original characters already turned into `?` or U+FFFD at an earlier step, changing the charset afterward cannot guarantee recovery.
7. **Add regression tests** with Vietnamese text, non-BMP characters, malformed data, files with BOM, and files without BOM.

Using a strict decoder with `REPORT` helps detect invalid UTF-8 bytes early. However, **valid UTF-8 does not mean the data has passed security checks, is Unicode normalized, or matches the schema**. Those require separate validation.

## 13. Checklist for Reviewing Text-Processing Code

- [ ] Identify where conversion between `String` and `byte[]` occurs.
- [ ] Take the charset from the **data contract**, not by guessing from the machine.
- [ ] Use UTF-8 for new data when there are no other constraints.
- [ ] Pass explicit charsets to `getBytes`, `String` constructors, and reader/writer calls where needed.
- [ ] Distinguish APIs that default to UTF-8 from APIs that use `Charset.defaultCharset()`.
- [ ] Read/write large files using buffered streams/readers instead of always loading the whole file into RAM.
- [ ] Close resources with try-with-resources and handle `IOException`.
- [ ] Check malformed/unmappable behavior; intentionally choose `REPORT` or `REPLACE`.
- [ ] Do not use US-ASCII or Latin-1 if full Vietnamese/Unicode must be preserved.
- [ ] For UTF-16, clearly determine BOM, BE/LE, and test actual bytes.
- [ ] If input may have a UTF-8 BOM, decide how to handle it and test explicitly.
- [ ] Review file permissions, data size limits, and schema in addition to charset selection.
- [ ] Test round-trips and compare hex rather than relying solely on console display.
- [ ] Verify target JDK: StandardCharsets since Java 7, `Files.readString` since Java 11, `HexFormat` since Java 17, UTF-32 constants since JDK 22.

## 14. Common Misconceptions and Pitfalls

**“StandardCharsets automatically detects what encoding a file uses.”** False. It provides built-in charsets and has no mechanism to reliably detect encoding from arbitrary bytes.

**“Since JDK 18, passing a charset is no longer needed.”** False for external APIs/protocols. Default UTF-8 reduces environment differences, but data contracts should still be explicit.

**“Every API that omits a charset uses the default charset.”** False. Several `Files` APIs are specified to use UTF-8.

**“Whenever it's Unicode, use UTF-16LE.”** False. Unicode is a set of code points, while files/protocols must choose UTF-8 or a specific UTF-16 variant.

**“Using ISO-8859-1 and converting back will always preserve Vietnamese.”** False. Many Vietnamese characters cannot be represented in Latin-1.

**“For ASCII, you just cast `char` to `byte`.”** False for non-ASCII characters; you must encode with the proper charset and error policy.

**“`new String(bytes, UTF_8)` always throws an error if UTF-8 is invalid.”** False. This overload replaces malformed input by default; use `CharsetDecoder` with `REPORT` when strictness is required.

**“If the charset is wrong, changing the font fixes it.”** Not necessarily. First inspect the bytes and how they are decoded.

**“UTF_16, UTF_16BE, and UTF_16LE are equivalent constants.”** False, they have different byte orders/BOM behavior.

**“Having `Charset.defaultCharset() == UTF-8` means all program output is UTF-8.”** Not necessarily. Terminals, libraries, protocols, and special APIs may have different rules.

**“`String.length()` is the number of bytes after encoding.”** False. It is the number of UTF-16 code units.

**“`StandardCharsets.UTF_32` has existed since Java 7.”** False. The three UTF-32 constants were added in JDK 22.

## 15. Self-Check Questions

**1.** What is the type of `StandardCharsets.UTF_8`? — **`Charset`**, not String or enum.

**2.** Since when has StandardCharsets existed? — **Java 7**, and it is still used on Java 17+.

**3.** Which call encodes a String into UTF-8 bytes? — `text.getBytes(StandardCharsets.UTF_8)`.

**4.** Which call decodes UTF-8 bytes into a String? — `new String(bytes, StandardCharsets.UTF_8)`, or a strict decoder if the data may be invalid.

**5.** Why does “à” take two bytes in UTF-8 but one byte in Latin-1? — Because **the character sets differ**, so the same character is represented by different byte sequences.

**6.** Does encoding “é” with US-ASCII preserve it? — No; the convenience API may replace it with `?`; use a strict encoder to reject it.

**7.** Which charset does `Files.readString(path)` on JDK 17 use if none is passed? — **UTF-8 per specification**.

**8.** Is the no-arg `getBytes()` always UTF-8 on JDK 17? — **No**. It depends on the default charset.

**9.** How did JDK 18 change the default charset? — Under JEP 400, **UTF-8 is the default for Java SE APIs that depend on the default charset**, with compatibility configuration options.

**10.** What can a strict UTF-8 decoder throw when encountering the bytes `C3 28`? — **`MalformedInputException`**.

**11.** Why does `"A".getBytes(UTF_16)` produce `FE FF 00 41`? — Because of the big-endian BOM and the UTF-16 code for “A”.

**12.** Does `UTF_16LE` automatically write a BOM like `UTF_16` does? — **No**, according to this Java charset contract.

**13.** A UTF-8 CSV file read as Latin-1 displays garbled text: where should it be fixed? — **Decode as UTF-8 at the reading boundary**; verify the original bytes and the partner contract.

**14.** Does JDK 17 have `StandardCharsets.UTF_32`? — **No**. The constant was added in JDK 22.

**15.** Does the right charset guarantee the data is security-safe? — **No**, validation, size limits, and permission checks are still required.

## Official Documentation

- [Java SE 17 StandardCharsets](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charset constants available since Java 7.
- [Java SE 17 Charset](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/Charset.html): charset rules, UTF-16, BOM, and charset names.
- [Java SE 17 String](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): `getBytes(Charset)`, `String(byte[],Charset)`, and replacement behavior.
- [Java SE 17 CharsetDecoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetDecoder.html) and [CharsetEncoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetEncoder.html): controlling malformed/unmappable input.
- [Java SE 17 Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): reading and writing files with charsets.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change in JDK 18.
- [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22all-relnotes.html): new UTF-32 constants in StandardCharsets.

**Takeaway:** The role of `StandardCharsets` is to make explicit and fix the **charset at the text ↔ byte boundary**. Use UTF-8 for new data when appropriate, respect the actual encoding of legacy data, avoid relying on the default charset in protocols, and reject malformed data if character replacement is unacceptable.