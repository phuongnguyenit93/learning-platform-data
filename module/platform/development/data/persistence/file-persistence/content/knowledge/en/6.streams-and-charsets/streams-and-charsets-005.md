# Choosing an Explicit Charset When Persisting Text

A text file is a sequence of bytes interpreted according to a character encoding (charset). A Java `String` stores a sequence of characters in memory; when writing to a file, the application must encode the string into bytes. When reading, the application must decode bytes using the exact charset used during writing. If the two sides use different charsets, content may suffer corrupted diacritics, show replacement characters, or fail to decode.

In persistent storage applications, the charset is part of the data format. Never let encoding depend on the locale, operating system, or default configuration of the host running the application. Choose an explicit charset, document that convention in the format contract, apply the same convention for both reads and writes, and define how invalid data is handled.

## 1. Strings in Java and bytes on disk

Java represents text in a `String` using UTF-16 code units. A file on the filesystem contains only bytes. A charset defines how to convert between strings and bytes.

```text
Java String
    |
    | encode with Charset
    v
Byte sequence in file
    |
    | decode with same Charset
    v
Java String
```

For example, the character `ế` is a Unicode value. When UTF-8 encoded, it is represented by multiple bytes. If those bytes are read using a different charset, the application may receive different characters or a decoding error.

Three concepts to distinguish:

| Concept | Role | Example |
|---|---|---|
| Unicode | Standard defining characters and code points. | `U+1F642` is a code point. |
| Charset | Rules mapping characters to bytes and back. | UTF-8, UTF-16, Windows-1252. |
| Encoding/decoding | The concrete conversion operation. | Encoding a string into bytes or decoding bytes into a string. |

Unicode is not a single charset. Both UTF-8 and UTF-16 can encode Unicode code points, yet they produce different byte sequences. Unicode normalization forms NFC/NFD are a separate concern: they specify how equivalent code point sequences are represented, not how strings are converted to bytes.

## 2. Why specify the charset explicitly?

If a program calls APIs that rely on the default charset, the exact same source code can produce different bytes across Java environments or runtime configurations. This causes subtle bugs:

- A file written on one machine is read incorrectly on another.
- Vietnamese text or non-ASCII languages suffer corrupted diacritics.
- A JDK upgrade or environment configuration change alters the file format.
- A backup created on machine A cannot have its checksum or content compared with a restore on machine B.
- Legacy data is decoded under a new charset and rewritten, destroying the original information.

Starting with Java 18, UTF-8 is the default charset per JEP 400 in standard configurations. Earlier versions often depended on the host environment; compatibility flags or specialized deployments can also affect it. Even so, a storage format should never depend on `Charset.defaultCharset()`. Specifying the charset in code clarifies the data contract and keeps behavior consistent across environments.

Do not attempt to mutate `file.encoding` at runtime to fix default-API behavior. Pass the charset directly into the read/write APIs.

## 3. Choosing UTF-8 for new text data

For most new text formats, UTF-8 is the practical choice:

- Full Unicode support.
- Broad compatibility with modern tools, protocols, and systems.
- ASCII characters keep their exact ASCII bytes, keeping many configuration and technical formats readable.
- No need to specify byte order as with UTF-16.

Java provides standard constants in `StandardCharsets`, avoiding string-based charset names:

```java
import java.nio.charset.StandardCharsets;

var charset = StandardCharsets.UTF_8;
```

Other standard constants include `US_ASCII`, `ISO_8859_1`, `UTF_16`, `UTF_16BE`, and `UTF_16LE`. For new text formats, use a charset other than UTF-8 only when specific compatibility requirements or a format specification mandate it.

### 3.1. Writing text with Files.writeString

`Files.writeString` was introduced in Java 11 and accepts a charset directly:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveText(Path path, String text) throws IOException {
    Files.writeString(
            path,
            text,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE);
}
```

The options in the example have clear semantics:

- `CREATE`: creates the file if it does not exist.
- `TRUNCATE_EXISTING`: clears existing content if the file already exists.
- `WRITE`: opens for writing.

When persisting critical data, using `TRUNCATE_EXISTING` directly on the target file can leave an empty or half-written file if the operation fails. Write to a temporary file, synchronize, and publish using the application's atomic-write protocol.

### 3.2. Reading text with Files.readString

`Files.readString` was also introduced in Java 11:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String loadText(Path path) throws IOException {
    return Files.readString(path, StandardCharsets.UTF_8);
}
```

This API suits moderately sized files where loading the entire content into memory is appropriate. For large files, use streams or readers to process incrementally. When reading data with strict encoding-error requirements, configure an explicit `CharsetDecoder` as shown below.

### 3.3. Java 8 compatibility

In Java 8, use `Files.newBufferedWriter` and `Files.newBufferedReader` with an explicit charset:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveTextJava8(Path path, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        writer.write(text);
    }
}

static String loadTextJava8(Path path) throws IOException {
    StringBuilder result = new StringBuilder();
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        char[] buffer = new char[4096];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            result.append(buffer, 0, count);
        }
    }
    return result.toString();
}
```

`try-with-resources` ensures the reader/writer is closed and the write buffer is flushed on close. Closing a writer is not equivalent to `fsync`; if durability across power loss is required, combine it with an appropriate file and metadata synchronization protocol.

## 4. Default charsets and error-prone APIs

Several APIs have overloads that use the default charset or are commonly misused out of legacy habit:

| API | Problem | Recommended usage |
|---|---|---|
| `new FileReader(file)` | Uses the JVM default charset. | Use a constructor taking a charset if your Java version supports it, or `Files.newBufferedReader(path, charset)`. |
| `new FileWriter(file)` | Uses the JVM default charset. | Use a constructor taking a charset or `Files.newBufferedWriter`. |
| `new InputStreamReader(input)` | Uses the default charset. | Pass `StandardCharsets.UTF_8` or a `CharsetDecoder`. |
| `new OutputStreamWriter(output)` | Uses the default charset. | Pass a charset or a `CharsetEncoder`. |
| `String.getBytes()` | Encodes using the default charset. | Use `getBytes(StandardCharsets.UTF_8)` when UTF-8 bytes are needed. |
| `new String(bytes)` | Decodes using the default charset. | Use `new String(bytes, StandardCharsets.UTF_8)` when the data is defined as UTF-8. |
| `Charset.defaultCharset()` | Reflects the JVM default charset. | Use only when intentionally interacting with environment-dependent formats. |

Example of avoiding charset-less overloads:

```java
// Unclear what charset the produced bytes use:
byte[] bytes = text.getBytes();
String restored = new String(bytes);

// Explicit UTF-8 contract:
byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
String restoredUtf8 = new String(utf8, StandardCharsets.UTF_8);
```

Do not use `new String(bytes, UTF_8)` to "check whether bytes are valid UTF-8" when strict validation is required. That constructor defaults to replacement decoding for malformed byte sequences. To detect invalid data, use a decoder configured with `CodingErrorAction.REPORT`.

## 5. Handling invalid data during decode or encode

A byte sequence may be invalid for the chosen charset. Conversely, a Java `String` may contain unpaired surrogates or characters unrepresentable in the target charset.

Java provides `CharsetDecoder` and `CharsetEncoder` to control error handling:

| Policy | Behavior | When to use |
|---|---|---|
| `CodingErrorAction.REPORT` | Throws an exception on malformed or unmappable data. | Persistent data requiring integrity; prevents silent alteration. |
| `CodingErrorAction.REPLACE` | Substitutes erroneous sequences with a replacement character or byte. | Display-only content where information loss is acceptable. |
| `CodingErrorAction.IGNORE` | Drops erroneous data. | Only when the business specification explicitly permits dropping it. |

For authoritative persisted data, `REPORT` is usually the safest choice to catch format errors early. `REPLACE` can turn original data into `�` (U+FFFD); if the replaced text is written back, the original bytes cannot be recovered. `IGNORE` is even riskier because it silently drops data.

### 5.1. Strict decoding with CharsetDecoder

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.charset.CharsetDecoder;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8Strict(Path path) throws IOException {
    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    StringBuilder text = new StringBuilder();
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(Files.newInputStream(path), decoder))) {
        char[] buffer = new char[4096];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            text.append(buffer, 0, count);
        }
    }
    return text.toString();
}
```

If the data contains an invalid UTF-8 byte sequence, the decoder throws an error instead of silently substituting characters. The caller can mark the file as "invalid," quarantine it, and preserve the original bytes for investigation.

### 5.2. Strict encoding with CharsetEncoder

```java
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.charset.CharsetEncoder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeUtf8Strict(Path path, String text) throws IOException {
    CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    try (Writer writer = new OutputStreamWriter(
            Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE),
            encoder)) {
        writer.write(text);
    }
}
```

UTF-8 can represent every Unicode scalar value, yet a Java `String` can still hold an unpaired surrogate that does not form a valid pair. Configuring the encoder with `REPORT` catches this case instead of writing replacement bytes. The example above still writes directly to the target file; for critical snapshots, combine it with temporary files and atomic commits.

### 5.3. Distinguishing malformed and unmappable

- **Malformed input:** a byte sequence that violates the charset's structural rules. For instance, a UTF-8 leading byte for a multi-byte sequence without the required continuation bytes.
- **Unmappable character:** a valid character in the source string that cannot be represented in the target charset. For example, a Vietnamese character that does not exist in US-ASCII.

Both can corrupt data if an encoder or decoder silently replaces or drops them without the application knowing.

## 6. Charsets for legacy data and existing formats

Not every text file is UTF-8. Legacy systems may use Windows-1252, ISO-8859-1, Shift_JIS, GBK, or another charset defined by the software that produced the file.

If a legacy format documents its charset, use that exact charset when reading. Example:

```java
import java.nio.charset.Charset;
import java.nio.file.Files;
import java.nio.file.Path;

Charset legacy = Charset.forName("windows-1252");
String text = Files.readString(Path.of("legacy-export.txt"), legacy);
```

`Charset.forName` can throw `IllegalCharsetNameException` or `UnsupportedCharsetException` if the name is invalid or the JVM does not support that charset. For standard charsets, prefer constants in `StandardCharsets`.

### 6.1. You cannot reliably determine charset just by looking at bytes

Multiple charsets can decode the same byte sequence without error. A byte sequence that is valid UTF-8 does not prove the file was intentionally written as UTF-8; similarly, data may be valid across multiple single-byte charsets.

Without metadata or a specification, charset detection is guesswork. Encoding-detection libraries return candidates with confidence scores, not absolute proof. For important data:

- Prefer charset information from the protocol, headers, or source documentation.
- Keep the original bytes before converting.
- Verify with known sample data and confirm with the producing system.
- Never automatically overwrite the original file based on a guessed encoding.

### 6.2. Migrating legacy formats to UTF-8

A migration workflow should separate reading from writing:

1. Determine the source charset from a contract or reliable metadata.
2. Read the original bytes and decode using a `REPORT` decoder.
3. Verify the content and business invariants.
4. Encode into UTF-8 using a `REPORT` encoder.
5. Write to a new file or new generation, synchronize, and verify checksums.
6. Publish the new version only after verification succeeds.
7. Retain the original according to the backup/retention policy.

Never read legacy data using the default charset and rewrite it as UTF-8. If the read step decoded incorrectly, writing UTF-8 merely locks in the corrupted text.

## 7. BOM and byte order mark

A BOM (Byte Order Mark) is a byte marker at the start of a file used to indicate byte order in some encodings or hint at the encoding to reading software. Usage depends on the charset and format.

| Form | Leading bytes | Notes |
|---|---|---|
| UTF-8 BOM | `EF BB BF` | Unnecessary for byte order; some tools add it, while some protocols do not expect it. |
| UTF-16BE BOM | `FE FF` | Marks big-endian. |
| UTF-16LE BOM | `FF FE` | Marks little-endian. |

Java's `StandardCharsets.UTF_8` does not automatically emit a BOM when encoding. When decoding UTF-8, three BOM bytes if present are decoded as character U+FEFF at the start of the string; the application must decide whether to retain or strip it according to the format specification. Do not blindly strip U+FEFF everywhere inside the content.

If a format specifies UTF-8 without a BOM, test the leading bytes to ensure the writer does not emit a BOM. If the format permits a BOM, handle it consistently on both reads and writes. Do not rely on a BOM in place of explicit charset metadata when you control the format.

## 8. Charsets do not govern line endings or Unicode normalization

A charset only defines how characters map to bytes. Other text conventions must be defined separately.

### 8.1. Line endings

Operating systems and formats use different line terminators:

- LF: `\n` (common on Unix/Linux and many network formats).
- CRLF: `\r\n` (common on Windows).
- CR: `\r` (found in some legacy formats).

`BufferedWriter.newLine()` writes the platform's line separator. If a file format mandates LF so output is identical across machines, write `\n` explicitly. `BufferedReader.readLine()` reads a line and strips the line terminator, so if you need to preserve exact bytes or distinguish CRLF from LF, process raw bytes or use a dedicated parser.

### 8.2. Unicode normalization

NFC and NFD determine how equivalent Unicode character sequences are represented. UTF-8 determines how those sequences are encoded as bytes. Two files can both be UTF-8 while storing strings in different normalization forms.

Do not automatically normalize content if the format requires preserving exact code points, digital signatures, checksums, or original bytes. If business rules require normalization, perform it at the data layer and document the rule in the schema.

## 9. Specific APIs and formats to watch out for

### 9.1. Properties

`Properties` has historical rules that often cause confusion:

- `Properties.load(InputStream)` reads according to ISO-8859-1 conventions, with out-of-range characters represented via Unicode escapes.
- `Properties.load(Reader)` reads characters from a reader configured with the caller's charset.
- `Properties.store(OutputStream, ...)` writes according to ISO-8859-1 conventions and escapes characters as needed.
- `Properties.store(Writer, ...)` writes through a writer whose charset is chosen by the caller.

If you want a UTF-8 properties file, use `Reader`/`Writer` with `StandardCharsets.UTF_8` rather than the `InputStream`/`OutputStream` overloads:

```java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties properties = new Properties();
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}

try (Writer writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    properties.store(writer, "Application settings");
}
```

### 9.2. DataInputStream.readUTF and Modified UTF-8

`DataInputStream.readUTF()` and `DataOutputStream.writeUTF()` use Java's Modified UTF-8, not the standard UTF-8 used in ordinary text files. The payload also includes an API-specific length prefix and encoded length limit.

If a storage format needs compatibility with tools outside Java, do not assume bytes from `writeUTF()` are standard UTF-8. Define explicit framing and charset, such as writing a byte-length prefix followed by a UTF-8 payload.

### 9.3. CSV, JSON, and interchange formats

A format name does not automatically guarantee every encoding detail across all tools. Read the specification and configure the charset explicitly. For modern JSON interchange, UTF-8 is the universal standard required for open interchange. For CSV, align on charset, BOM, delimiter, quoting rules, and line endings because spreadsheet applications handle them differently.

## 10. Tying the charset to a persistent storage format

If an application stores multiple text artifacts, document the charset in the format contract or metadata for each file type. Example manifest:

```json
{
  "format": "account-snapshot",
  "version": 3,
  "charset": "UTF-8",
  "bom": false,
  "lineEnding": "LF",
  "normalization": "NFC",
  "generation": 42
}
```

Each field serves a distinct role:

- `charset`: how characters are encoded to bytes.
- `bom`: whether a BOM appears at the start of the file.
- `lineEnding`: line-termination convention.
- `normalization`: string normalization rule if required by the format.
- `version` and `generation`: schema version and data generation.

Not every file needs to embed all fields. What matters is that every convention affecting readability is defined and recoverable. If the charset is constant for the format, it can live in schema documentation rather than being repeated in every file.

### 10.1. Combining encoding with atomic writes

When saving a text snapshot, the workflow can be:

1. Serialize state to a `String` per the schema.
2. Encode using the specified charset, typically UTF-8.
3. Write bytes to a temporary file in the same directory as the target file.
4. Call `FileChannel.force(true)` per the durability contract.
5. Publish the file via an atomic move if the filesystem supports it.
6. Synchronize directory metadata using platform mechanisms if rename durability is required.
7. When reading back, use the same charset and verify version, checksum, and business invariants.

A correct charset ensures bytes are interpreted accurately as text. It does not by itself guarantee all bytes were written, durably synced, or atomically published.

## 11. Testing charsets

A test that only writes ASCII is insufficient to verify UTF-8 works properly, because ASCII has identical bytes across many charsets. Use test data containing diverse character types:

- Vietnamese diacritics: `Tiếng Việt – dữ liệu bền vững`.
- Non-BMP characters: emoji or historical scripts.
- Combining characters: both NFC and NFD forms of the same character.
- Format-significant characters: quotes, delimiters, tabs, and newlines.
- Strings with unpaired surrogates to confirm a `REPORT` encoder rejects them.
- Malformed UTF-8 byte sequences to confirm a `REPORT` decoder catches them.

Key test cases:

| Test | Expectation |
|---|---|
| Encode then decode UTF-8 with valid string | Resulting string matches original under the chosen normalization policy. |
| Read UTF-8 file on a JVM with a different default charset | Content remains accurate because APIs specify UTF-8. |
| Read malformed bytes with `REPORT` decoder | Throws appropriate `CharacterCodingException` instead of silently replacing. |
| Encode invalid surrogate with `REPORT` encoder | Fails rather than writing replacement characters. |
| Read UTF-8 with BOM | Keeps or strips U+FEFF strictly per specification. |
| Read and write line endings | Preserves or normalizes per the format contract. |
| Migration from legacy charset | Converted content matches verified original data. |
| Write snapshot and recover | Bytes, checksum, charset, and schema are all verified. |

Test on supported Java versions and real target filesystems. Do not rely solely on a development machine whose locale and settings happen to match the current environment.

## 12. Common mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Calling parameterless `getBytes()` | Depends on default charset. | Use `getBytes(StandardCharsets.UTF_8)`. |
| Calling `new String(bytes)` | Decodes with default charset and may replace invalid bytes. | Pass explicit charset or a `REPORT` decoder. |
| Using UTF-8 to read every legacy file | Source file may use another charset. | Identify source charset from the format contract. |
| Using `REPLACE` for authoritative data | Corrupted bytes become replacement characters. | Use `REPORT` and quarantine invalid data. |
| Assuming UTF-8 automatically adds or strips BOM | Java UTF-8 adds no BOM; input BOM becomes U+FEFF. | Specify BOM policy in the format and handle explicitly. |
| Assuming charset dictates line endings | Line endings are a separate convention. | Define LF/CRLF independently of charset. |
| Equating UTF-8 with NFC | One is an encoding; the other is normalization. | Specify both properties separately. |
| Using `writeUTF` for standard UTF-8 | API uses Modified UTF-8. | Use a UTF-8 encoder and explicit format framing. |
| Overwriting the live snapshot directly | Mid-write failure leaves partial data. | Write temporary file, force, and publish per protocol. |

## 13. Charset selection checklist

- [ ] The text format publishes an explicit charset.
- [ ] New data uses UTF-8 unless compatibility requires otherwise.
- [ ] Every read/write API receives an explicit charset.
- [ ] Storage formats do not depend on `Charset.defaultCharset()`.
- [ ] Legacy data is read using a verified charset.
- [ ] Malformed/unmappable policy is defined; authoritative data prefers `REPORT`.
- [ ] BOM is explicitly permitted or forbidden.
- [ ] Line endings and Unicode normalization are specified independently.
- [ ] Special APIs such as `Properties` and `readUTF` follow their specific rules.
- [ ] Critical text writes go through temporary files, sync, and a publishing protocol.
- [ ] Tests cover round-trip, malformed input, non-ASCII characters, and differing default-charset environments.

## Conclusion

A charset is part of the data format, not a cosmetic setting of the runtime environment. In Java, use `StandardCharsets.UTF_8` or the specification-mandated charset for reads and writes; use `CharsetDecoder`/`CharsetEncoder` with explicit error policies when data integrity must be preserved; and define BOM, line-ending, and normalization rules separately.

For durable persistence, preserve original bytes when encoding is unknown, verify migrations, and ensure text file writes still follow atomic write, force, checksum, and recovery protocols. When the charset is explicit in both writer and reader, data can be exchanged and recovered reliably across Java versions, operating systems, and configurations.
