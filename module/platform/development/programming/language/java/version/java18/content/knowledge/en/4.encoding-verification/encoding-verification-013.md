# Determining the Charset from a Contract or Metadata Instead of Guessing from Visual Appearance

## 1. Charset Is Part of the Data Contract

Bytes do not carry a charset name inside themselves. A byte sequence can be interpreted as text only when the program knows the byte-to-character mapping rule. The exact same byte sequence can produce different strings under UTF-8, ISO-8859-1, Windows-1252, or another charset.

Therefore, when receiving a file, HTTP response, queue message, or device payload, the first question is not "what charset does the displayed text look like?" The proper question is **which encoding did the data producer commit to, and where is that commitment recorded?**

Sources that determine the charset include:

- Protocol or file format specifications.
- Metadata accompanying the payload, such as HTTP `Content-Type` or an XML encoding declaration.
- Explicit configuration agreed upon between sender and receiver.
- Byte Order Mark (BOM), when permitted by the format and no higher-priority metadata overrides it.
- Documentation of the file-producing system or data-providing API.

Visual appearance is merely a symptom to investigate. It does not prove that bytes were decoded accurately.

```text
Data source
    |
    v
Locate contract / metadata / format
    |
    +--> Charset identified? ---- No ----> Stop, request metadata or verify source
    |          |
    |         Yes
    |          v
    |     Select explicit Charset
    |          |
    |          v
    |     Controlled decoding
    |          |
    |          v
    |     Verify content / structure
    |          |
    |          v
    |     Business processing
    |
    +--> BOM or detector is only supporting evidence, not a contract substitute
```

In Java 18, JEP 400 makes UTF-8 the JVM's typical default charset. That change makes the Java environment more consistent, yet does not replace the encoding contract of individual protocols, files, or APIs.

## 2. Precedence Order When Determining a Charset

When multiple signals exist, apply a clear precedence rule. The order below is a practical guideline; the specific format's specification always holds final authority.

| Priority | Information source | How to use |
| --- | --- | --- |
| 1 | Authoritative protocol/format specification | Follow the mandatory charset or self-identification rule of the format |
| 2 | Metadata published by the sender per contract | Use the charset in metadata after validating syntax and scope |
| 3 | Agreed integration configuration | Use the charset configured for the specific endpoint, partner, or source |
| 4 | BOM or format signature | Use when allowed by the format and consistent with authoritative metadata |
| 5 | Encoding detection tools | Treat purely as a probabilistic hint requiring further verification |
| 6 | Visual appearance | Use only to spot symptoms, never as a basis for decisions |

For instance, JSON exchanged between systems follows UTF-8 rules in RFC 8259; XML can declare encoding in an XML declaration and is also subject to transport-layer precedence rules. A plain CSV file has no universal charset implied merely by its `.csv` extension; you need a contract from the exporting system or accompanying metadata.

If metadata conflicts with a BOM, do not automatically pick whichever signal "looks more reasonable." Check the format specification and its precedence rules. If the conflict cannot be resolved, reject processing or ask the sender to confirm.

## 3. Why You Cannot Always Infer the Charset from Bytes

Several charsets share overlapping byte ranges. ASCII is an obvious example: bytes `41 42 43` represent `ABC` in UTF-8, ISO-8859-1, and many other charsets. Inspecting bytes alone cannot tell which charset the source intended.

Even when bytes form valid UTF-8, that still does not prove UTF-8 was the original encoding. For example:

| Bytes | UTF-8 decode | ISO-8859-1 decode |
| --- | --- | --- |
| `43 61 66 C3 A9` | `Café` | `CafÃ©` |
| `41 42 43` | `ABC` | `ABC` |

The sequence `C3 A9` is valid UTF-8 for `é`, yet also two valid ISO-8859-1 bytes. If the file producer intentionally wrote the two characters `Ã` and `©` in Latin-1, a UTF-8 decoder can still read them as `é` without throwing any error.

Consequently:

- "Decoding as UTF-8 without errors" proves only that bytes are valid UTF-8.
- It is not absolute proof that the producer committed to UTF-8.
- "Decoding into readable text" is even less proof of the true encoding.
- Trying multiple charsets in turn and picking whichever looks plausible is a heuristic, not contract verification.

Without a specification, metadata, configuration, or reliable source to establish the charset, record the status as undetermined instead of picking a charset arbitrarily.

## 4. BOM Is a Useful Signal, Not Universal Metadata

A Byte Order Mark is a byte sequence at the start of some Unicode texts. A BOM can help identify encoding or byte order, yet its usage depends on the format.

| BOM | Hex bytes | Common meaning |
| --- | --- | --- |
| UTF-8 | `EF BB BF` | UTF-8 with BOM marker |
| UTF-16 big-endian | `FE FF` | UTF-16 BE |
| UTF-16 little-endian | `FF FE` | UTF-16 LE |
| UTF-32 big-endian | `00 00 FE FF` | UTF-32 BE |
| UTF-32 little-endian | `FF FE 00 00` | UTF-32 LE |

When inspecting BOMs manually, check UTF-32 patterns before UTF-16 patterns. The UTF-32 LE BOM begins with `FF FE`, matching the first two bytes of the UTF-16 LE BOM; checking UTF-16 first can misclassify the file.

Points to remember:

- UTF-8 does not require a BOM. Lacking a BOM does not mean a file is not UTF-8.
- Some protocols forbid BOMs; others allow them or define specific handling rules.
- A BOM does not override metadata when the format designates another charset source.
- Not every Java API strips BOMs automatically before content.
- The byte sequence `FF FE` may be a UTF-16 LE BOM, yet in another format it can mean something else; consider the context.

For UTF-8, the `StandardCharsets.UTF_8` decoder decodes a BOM into the leading character `U+FEFF`; it is not a general-purpose API for automatically stripping BOMs from all formats. If the format requires stripping a BOM, detect and remove only the first three bytes prior to decoding after confirming it is a contract-allowed UTF-8 BOM.

### 4.1. Checking BOM on Input Bytes

Example reading a small file into a byte array and checking for a UTF-8 BOM:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

byte[] bytes = Files.readAllBytes(Path.of("input.txt"));

boolean hasUtf8Bom =
        bytes.length >= 3
        && (bytes[0] & 0xFF) == 0xEF
        && (bytes[1] & 0xFF) == 0xBB
        && (bytes[2] & 0xFF) == 0xBF;

byte[] payload = hasUtf8Bom
        ? Arrays.copyOfRange(bytes, 3, bytes.length)
        : bytes;
```

This example fits files small enough for memory. For large files, inspect a small prefix via `InputStream` or `PushbackInputStream`, then continue streaming. Never call `readAllBytes()` on unbounded files.

Do not delete the first three bytes just because they "look like" a BOM inside a binary payload. Perform this step only when the text format allows BOMs and the encoding has already been established.

## 5. Common Metadata Across Formats

Metadata can reside outside the payload or inside the content itself. Read metadata strictly per the format's specification.

| Source | Metadata or rule to check |
| --- | --- |
| HTTP response | `Content-Type` and the `charset` parameter if defined/used by the media type; media-type specification |
| XML | XML declaration, BOM, and XML encoding rules; also consider transport-layer metadata |
| JSON | JSON encoding rules per RFC 8259; JSON exchanged between systems must use UTF-8 |
| Database | Database charset/collation, column types, driver, and connection configuration |
| Message queue | Schema registry, message attributes, content type, or topic contract |
| Application-exported file | Export settings, product documentation, or accompanying metadata |
| Properties | Specific contract of the API used to read; do not infer from `.properties` extension |

Not every format carries a `charset` field. Where metadata is absent, the specification may mandate a fixed encoding. For example, modern JSON has its own UTF-8 rule; there is no need to guess encoding from a terminal.

### 5.1. HTTP Content-Type

A response may provide metadata such as:

```http
Content-Type: text/plain; charset=UTF-8
```

Once the server and client APIs agree on the charset, read the header via the HTTP client and resolve the charset label into a `Charset` after validation. Do not parse the header naively by searching for a `charset=` substring anywhere; media types have their own syntax, quoted strings, whitespace, and parameter rules.

The snippet below assumes the HTTP layer has already extracted and validated a charset label from the header:

```java
import java.nio.charset.Charset;

String charsetLabel = metadataCharset;
Charset charset = Charset.forName(charsetLabel);
String canonicalName = charset.name();

System.out.println(canonicalName);
```

`Charset.forName` can throw `IllegalCharsetNameException` or `UnsupportedCharsetException`. Do not silently substitute an unsupported charset with the default charset. Report a configuration error or handle it according to the endpoint's contract.

### 5.2. XML and JSON

For XML, do not look solely at the `.xml` filename. Encoding can be declared in the XML declaration; BOMs and transport-layer metadata may also apply per XML rules. Use a specification-compliant XML parser to handle encoding instead of manually slicing headers and decoding the body with a guessed charset.

For JSON under RFC 8259, JSON text exchanged between systems must be encoded in UTF-8. When receiving JSON over HTTP, still respect the media type and API contract, rather than picking Windows-1252 merely because a terminal misrenders characters.

## 6. JEP 400: UTF-8 by Default Does Not Replace the Payload Contract

JEP 400 took effect in Java 18 and makes UTF-8 the typical default charset for Java SE. APIs that genuinely rely on `Charset.defaultCharset()` are affected by this change.

Examples of APIs relying on the default charset:

```java
import java.nio.charset.Charset;

byte[] bytes = {0x41, 0x42, 0x43};
String text = "ABC";
String fromBytes = new String(bytes);
byte[] toBytes = text.getBytes();

System.out.println(Charset.defaultCharset());
```

To avoid depending on the default charset, use overloads accepting a charset:

```java
import java.nio.charset.StandardCharsets;

byte[] bytes = {0x41, 0x42, 0x43};
String text = "ABC";
String fromUtf8 = new String(bytes, StandardCharsets.UTF_8);
byte[] utf8Bytes = text.getBytes(StandardCharsets.UTF_8);
```

However, use UTF-8 because the payload contract specifies UTF-8, not merely because Java 18 chose UTF-8 as the default.

Certain JDK compatibility settings can make the default charset differ from UTF-8, such as `COMPAT` mode supported via `file.encoding`. Do not set `file.encoding` in an application to "patch" a specific payload. Choose the charset directly at the API reading or writing that data.

### 6.1. APIs with Dedicated Charset Contracts

You cannot deduce every API's charset purely from the Java version:

| API | Charset when omitted |
| --- | --- |
| `Files.readString(path)` | UTF-8 per Files API contract |
| `Files.newBufferedReader(path)` | UTF-8 per Files API contract |
| `new String(bytes)` | JVM default charset |
| `text.getBytes()` | JVM default charset |
| `Properties.load(InputStream)` | ISO-8859-1 per Properties contract |
| `PropertyResourceBundle(InputStream)` | UTF-8 first; falls back to ISO-8859-1 by default on malformed/unmappable input; `java.util.PropertyResourceBundle.encoding` can lock one encoding |
| `new InputStreamReader(input)` | JVM default charset |

The Properties example shows that even with the same `.properties` extension, different APIs enforce different byte contracts. Identify the exact API being called rather than applying one blanket rule to all text files.

With `PropertyResourceBundle(InputStream)`, the system property `java.util.PropertyResourceBundle.encoding` is read when the class initializes. If you need a fixed UTF-8 or ISO-8859-1 setting for the process, set the property before the class is loaded; if individual files have distinct encodings, construct a `Reader` with the appropriate charset.

## 7. Validating Charset Labels and Selecting `Charset` in Java

After extracting a label from metadata or configuration, resolve it to a `Charset` object once at the ingestion boundary:

```java
import java.nio.charset.Charset;

static Charset resolveCharset(String label) {
    if (label == null || label.isBlank()) {
        throw new IllegalArgumentException("Missing charset in metadata");
    }

    return Charset.forName(label);
}

Charset payloadCharset = resolveCharset("UTF-8");
```

Key facts:

- `Charset.forName(label)` accepts canonical names and aliases supported by providers.
- `charset.name()` returns the canonical name of the charset object.
- `Charset.isSupported(label)` checks whether a charset is supported.
- `StandardCharsets.UTF_8`, `ISO_8859_1`, `US_ASCII`, and other standard constants are always available in Java.
- Invalid names throw `IllegalCharsetNameException`; syntactically valid yet unsupported names throw `UnsupportedCharsetException`.

Do not silently fall back from an unknown label to UTF-8. If the contract demands a charset unavailable in the runtime, fail loudly so configuration or dependencies can be fixed.

### 7.1. Missing or Conflicting Metadata

You can model a resolution result with explicit provenance instead of returning a bare default charset:

```java
import java.nio.charset.Charset;

record EncodingDecision(Charset charset, String source) {}

static EncodingDecision fromContract(Charset charset, String source) {
    if (charset == null || source == null || source.isBlank()) {
        throw new IllegalArgumentException("Missing charset or confirmation source");
    }
    return new EncodingDecision(charset, source);
}
```

Example:

```java
import java.nio.charset.StandardCharsets;

EncodingDecision decision =
        fromContract(StandardCharsets.UTF_8, "HTTP API contract v2");

System.out.println(decision.charset().name());
System.out.println(decision.source());
```

Retaining the confirmation source lets you trace why a payload was decoded with that charset. In production systems, you may also record the endpoint, schema name, contract version, or configuration key; avoid logging sensitive payload contents.

## 8. Strict Decoding Once the Charset Is Determined

Once the charset is known, the next step is deciding how to handle invalid bytes. For data requiring accuracy, use `CharsetDecoder` and set both malformed input and unmappable characters to `REPORT`.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;

static String decodeStrict(byte[] bytes, Charset charset)
        throws CharacterCodingException {
    var decoder = charset.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    return decoder.decode(ByteBuffer.wrap(bytes)).toString();
}
```

Example using contract-mandated UTF-8:

```java
import java.nio.charset.StandardCharsets;

String text = decodeStrict(payloadBytes, StandardCharsets.UTF_8);
```

If bytes are invalid under UTF-8, the decoder throws `MalformedInputException` or an appropriate coding exception. This signals that the data violates the chosen encoding. Do not catch the error and try other charsets one by one unless the protocol explicitly specifies a fallback.

`new String(bytes, charset)` is convenient yet uses replacement behavior for malformed/unmappable bytes; it does not let you configure `CodingErrorAction.REPORT`. When invalid data must be rejected, use a decoder.

### 8.1. Streaming Decode for Large Files

For large files, avoid reading the whole file into `byte[]`. Create a strict `CharsetDecoder` and pass it to `InputStreamReader`:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (var reader = new BufferedReader(new InputStreamReader(
        Files.newInputStream(Path.of("large-input.txt")), decoder))) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

The decoder processes data incrementally as the Reader reads. Byte errors may surface on a later `read()` call, so the application must handle `IOException` throughout the entire read loop rather than only when opening the file.

If the source is a UTF-8 file and custom `CodingErrorAction` configuration is unnecessary, `Files.newBufferedReader(path, StandardCharsets.UTF_8)` is a concise alternative; the Files API contract likewise specifies failing on malformed or unmappable bytes.

## 9. Distinguishing Decode Errors from Display Errors

A misrendered string can originate from several distinct layers:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `Tiáº¿ng Viá»‡t` or `cafÃ©` | UTF-8 bytes decoded using another charset | Inspect raw bytes and charset at the decode boundary |
| `�` (U+FFFD) | Decoder replaced malformed/unmappable bytes | Re-decode original bytes with a `REPORT` decoder |
| Boxes or missing-glyph symbols | Font/terminal lacks the glyph | Print code points or view in a supporting font |
| Characters right in log file yet wrong on terminal | Terminal/stdout charset differs from file encoding | Check output stream charset and terminal charset |
| Diacritics lost after saving | Encoder replaced or dropped unrepresentable characters | Check target charset and actual written bytes |

Distinguish three stages:

1. **Decode:** bytes are mapped into a Java string.
2. **Encode:** the Java string is converted into bytes for a file/socket/terminal.
3. **Render:** the terminal, font, or UI draws glyphs on screen.

If the Java string is right while the terminal lacks glyphs, changing the file's decode charset will not fix it. If bytes were misdecoded from the start, switching fonts will not repair an already corrupted string.

Starting in Java 18, you can query each `PrintStream`'s charset via `charset()`. The charset of `System.out`/`System.err` may differ from `Charset.defaultCharset()`, because standard streams have their own encoding configuration:

```java
import java.nio.charset.Charset;

System.out.println("JVM default: " + Charset.defaultCharset());
System.out.println("stdout: " + System.out.charset());
System.out.println("stderr: " + System.err.charset());
```

This reveals how `PrintStream` encodes characters into bytes. An external terminal or UI still must decode and render those bytes properly.

### 9.1. Inspecting Code Points Instead of Looking Only at Glyphs

Print a string's code points to see which characters Java actually holds:

```java
String value = "Tiếng Việt";

value.codePoints().forEach(cp ->
        System.out.printf("U+%04X%n", cp));
```

If the output matches the expected code points while the terminal displays boxes, check font/rendering. If code points already turned into `U+FFFD` or mojibake sequences, the bug occurred before rendering.

Do not treat a terminal screenshot as sole proof of a charset. Verify raw bytes, code points, and the encoding contract.

## 10. Charset Detection Tools: Strictly Heuristic

When a file lacks metadata, an encoding detector may suggest a charset based on byte statistics, language patterns, or probabilistic models. Results carry a confidence score, not a mathematical proof.

Limitations of automatic detection:

- ASCII is identical across many charsets.
- A byte sequence can be valid under multiple charsets.
- Short files lack sufficient statistical data.
- Rare or mixed-language content lowers confidence.
- A file may contain sections generated by different sources.
- Some single-byte charsets can decode virtually every byte without raising errors.

If you are forced to use a detector:

1. Sample a sufficiently large, representative portion, not just the first few bytes.
2. Check BOMs and metadata first.
3. Use the detector to produce candidate charsets, rather than blindly trusting the top hit.
4. Verify against format structure, schema, checksums, or by checking with the producer.
5. Record the chosen charset and rationale.
6. If confidence is low or candidates conflict, ask for confirmation instead of silently decoding.

No standard API in Java SE can accurately identify the charset of arbitrary byte arrays. `Charset.availableCharsets()` lists supported charsets; it does not detect the charset of a payload.

## 11. Practical Example: Processing a Partner-Delivered File

Suppose a partner sends `daily-export.csv` alongside metadata in integration settings. The contract specifies UTF-8. Do not infer the charset from the `.csv` extension or from whether Excel renders it cleanly.

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("daily-export.csv");

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (BufferedReader reader = new BufferedReader(new InputStreamReader(
        Files.newInputStream(file), decoder))) {
    String line;
    while ((line = reader.readLine()) != null) {
        processCsvRecord(line);
    }
}
```

When a custom strict decoder is needed, wrap `InputStreamReader` as in Section 8.1. If the file contains a UTF-8 BOM and partner conventions require stripping it, handle the BOM at the byte layer before feeding the payload to the decoder.

When the decoder reports an error, record the file, sender, contract charset, and processing step. Request that the partner resend or fix their export pipeline. Do not try Windows-1252, ISO-8859-1, and UTF-16 until a "nice-looking" rendering appears.

## 12. Practical Example: Inspecting HTTP Metadata Before Decoding

Suppose the HTTP client layer has read response headers and extracted a charset label per the API contract. The snippet below illustrates only charset selection and decoding; header parsing should be handled by the HTTP client or an appropriate media-type parser.

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

static Charset charsetForResponse(String declaredCharset) {
    if (declaredCharset == null || declaredCharset.isBlank()) {
        // This policy is valid only if the endpoint contract specifies UTF-8
        // when charset is absent; do not use as a general HTTP fallback.
        return StandardCharsets.UTF_8;
    }
    return Charset.forName(declaredCharset);
}
```

If the endpoint contract mandates UTF-8 when the header omits a charset, you may apply that policy. If the endpoint does not specify one, missing metadata must be handled per the media type and specific contract; do not automatically fall back to `Charset.defaultCharset()`.

When the charset label is invalid or unsupported, return a clear integration error. Do not decode using the default charset and continue processing corrupted data.

## 13. Testing Encoding Consistency

A thorough test should verify multiple independent layers:

- The chosen charset matches the contract.
- Input bytes are valid under the chosen charset.
- Decoded Unicode content matches expected data.
- Re-encoded output bytes match the declared encoding.
- Metadata, BOM, and format rules do not conflict.

Example testing UTF-8 using bytes and a strict decoder. The snippet assumes `decodeStrict` from Section 8 is declared:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String expected = "Café - Tiếng Việt 🌍";
byte[] bytes = expected.getBytes(StandardCharsets.UTF_8);

String decoded = decodeStrict(bytes, StandardCharsets.UTF_8);

if (!expected.equals(decoded)) {
    throw new AssertionError("Decoded content differs");
}

byte[] encodedAgain = decoded.getBytes(StandardCharsets.UTF_8);
if (!Arrays.equals(bytes, encodedAgain)) {
    throw new AssertionError("UTF-8 bytes differ");
}
```

Round-tripping is a useful check, yet does not replace metadata. If both encoding and decoding use the same wrong charset, a round-trip can still succeed. Therefore, verify bytes against the contract or an independent known fixture.

### 13.1. Recommended Test Matrix

| Case | What to confirm |
| --- | --- |
| Pure ASCII | Do not conclude a charset solely from matching results |
| UTF-8 with Vietnamese/emoji | Strict decode handles UTF-8 cleanly |
| Malformed UTF-8 | `REPORT` decoder rejects input |
| UTF-8 with BOM | Handle BOM per format rules without letting U+FEFF leak as unintended data |
| UTF-16 with BOM | Respect BOM and format rules |
| Metadata vs. BOM conflict | Halt and apply published precedence rules |
| Unsupported charset label | Report configuration error without silent fallback |
| Latin-1 bytes accidentally valid as UTF-8 | Verify via contract rather than relying solely on successful decode |
| Terminal missing glyphs | Separate render errors from decode errors |

## 14. Recording Encoding Decisions for Traceability

In integrated systems, retaining only the decoded `String` can lose provenance about the encoding decision. For incident investigation, log safe metadata about the decoding decision:

- Source or payload type.
- Chosen charset and canonical name (`charset.name()`).
- Decision source: protocol, header, file format, config, or BOM.
- Contract/schema version.
- Validation outcome (strict decode succeeded or failed).
- Whether a BOM was present, if the format tracks it.

Storing raw payloads is unnecessary when data is sensitive. You can store hashes, byte lengths, error codes, and source identifiers for correlation. If raw payloads must be retained for investigation, follow system security and retention policies.

A small data type can prevent the codebase from losing decision provenance:

```java
import java.nio.charset.Charset;

record DecodingContext(
        Charset charset,
        String source,
        String contractVersion,
        boolean hadBom) {
}
```

Passing the context along the processing pipeline ensures logs and telemetry record a single consistent decision, rather than each layer choosing its own charset.

## 15. Common Misconceptions

- **"Java 18 defaults to UTF-8 so every payload is UTF-8."** False. The JVM default charset does not replace file, protocol, or API contracts.
- **"Error-free UTF-8 decoding proves the source sent UTF-8."** False. Some byte sequences are valid in multiple charsets; you need metadata or a contract.
- **"No BOM means not UTF-8."** False. UTF-8 does not require a BOM.
- **"Always strip the first three bytes when a BOM appears."** False. A BOM may belong to format rules; determine encoding and handling rules first.
- **"The charset that renders nicest is the right charset."** False. A wrong charset can yield plausible-looking text; visual output is merely an investigative clue.
- **"Square boxes always mean bad decoding."** False. The font or terminal may simply lack glyphs.
- **"High detector confidence is conclusive proof."** False. Detection remains probabilistic, especially on short or ASCII-heavy inputs.
- **"A passing round-trip proves the original encoding was right."** False. Encoding and decoding with the same wrong charset can still round-trip consistently.
- **"When charset metadata is missing, use the host's default charset."** Unsafe. Follow the media type specification or ask the producer to confirm.
- **"One fallback charset works for all files."** False. Fallbacks must be defined by the specific format/API, never applied arbitrarily.

## 16. Official References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope of the default charset since Java 18 and compatibility mode.
- [Charset — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/Charset.html): charset names, aliases, `defaultCharset()`, `forName()`, and supported charsets.
- [CharsetDecoder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html): decoding bytes and malformed/unmappable policies.
- [StandardCharsets — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard Java charsets.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): UTF-8 rules and BOM handling for JSON exchanged between systems.
- [XML 1.0 — Encoding Declaration](https://www.w3.org/TR/xml/#charencoding): XML encoding determination rules.
- [Files — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): file-reading APIs with explicit charsets.
