# Distinguishing Bad Bytes, Invalid Characters, and Malformed Data

When reading a data file, a Java application typically passes through multiple layers: reading bytes from the filesystem, decoding bytes into characters, parsing characters according to a format, and validating the data's meaning. A file can succeed at one layer and fail at the next. For example, all bytes may read cleanly yet form an invalid UTF-8 sequence; or UTF-8 may be valid while the JSON syntax is broken; or the JSON syntax may be valid while the `pageSize` field is negative.

Therefore, do not lump every read failure into a single "corrupted file" bucket. Distinguish **byte or I/O errors**, **character decoding errors**, **application character-rule violations**, **format syntax errors**, and **semantic errors**. Proper separation helps the application report errors accurately, avoid silently mutating data, and choose the right recovery path.

## 1. The data processing pipeline has multiple layers

A UTF-8 text file typically passes through the following stages:

```mermaid
flowchart TD
    A[Read bytes from file] --> B{Valid I/O read and framing?}
    B -- No --> E[I/O error or incomplete record]
    B -- Yes --> C[Decode with charset]
    C --> D{Valid byte sequence?}
    D -- No --> F[Character decoding error]
    D -- Yes --> G[Unicode string]
    G --> H{Characters satisfy app policy?}
    H -- No --> I[Character content error]
    H -- Yes --> J[Parse format]
    J --> K{Valid syntax?}
    K -- No --> L[Parser or schema syntax error]
    K -- Yes --> M[Validate semantics and invariants]
    M --> N{Valid data?}
    N -- No --> O[Validation error]
    N -- Yes --> P[Accept data into application]
```

Each stage answers a different question:

| Layer | Question | Error examples |
|---|---|---|
| Bytes and I/O | Were enough bytes read from the source? | `IOException`, `EOFException`, truncated file |
| Charset decoding | Is the byte sequence valid for the chosen charset? | UTF-8 with invalid continuation byte, invalid UTF-16 sequence |
| Character rules | Are the decoded characters allowed by business rules? | NUL in names, forbidden control characters, unpaired surrogates |
| Format syntax | Does the text match JSON, CSV, XML, or custom structure? | Missing brace, wrong delimiter, missing binary field |
| Semantics | Are values within domain bounds and business invariants? | Negative quantity, duplicate ID, unsupported version |

An error at a later layer does not mean an earlier layer failed. Syntactically invalid JSON can still be a completely valid UTF-8 file. Conversely, a broken UTF-8 byte sequence can prevent the parser from ever receiving a string to parse.

## 2. The byte layer: reading bytes does not guarantee complete data

`InputStream` reads data as bytes. It has no notion of letters, punctuation, or Unicode characters. A single read may return fewer bytes than requested; with streams, keep reading until enough data is gathered or EOF is reached.

Example of reading an exact fixed-length structure:

```java
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;

static byte[] readExactly(InputStream source, int length) throws IOException {
    if (length < 0) {
        throw new IllegalArgumentException("length must be non-negative");
    }

    byte[] result = new byte[length];
    DataInputStream input = new DataInputStream(source);
    input.readFully(result); // throws EOFException if bytes are insufficient
    return result;
}
```

In this example, `EOFException` means the source ended before supplying enough bytes for the expected structure. It is not a charset error. If the data is a length-prefixed record, the application must validate the length before allocating memory:

```java
import java.io.DataInputStream;
import java.io.IOException;

static byte[] readLengthPrefixed(DataInputStream input, int maxRecordBytes)
        throws IOException {
    if (maxRecordBytes < 0) {
        throw new IllegalArgumentException("maxRecordBytes must be non-negative");
    }

    int firstHeaderByte = input.read();
    if (firstHeaderByte == -1) {
        // No header byte present: clean EOF right at record boundary.
        return null;
    }

    byte[] remainingHeader = new byte[3];
    input.readFully(remainingHeader); // EOF here means truncated header
    int length = (firstHeaderByte << 24)
        | ((remainingHeader[0] & 0xff) << 16)
        | ((remainingHeader[1] & 0xff) << 8)
        | (remainingHeader[2] & 0xff);

    if (length < 0 || length > maxRecordBytes) {
        throw new IOException("Invalid record length: " + length);
    }

    byte[] bytes = new byte[length];
    input.readFully(bytes); // EOF here means truncated record
    return bytes;
}
```

In real protocols, distinguish EOF at a record boundary from EOF in the middle of a header or payload. The example assumes a 4-byte big-endian integer header: EOF before the first header byte signals normal end of stream; EOF after the first byte but before the remaining three bytes is a truncated header. EOF inside `readFully(bytes)` indicates an incomplete payload.

Common byte-layer errors include:

- File truncated because a process stopped mid-write.
- Header declares a length larger than the actual payload.
- Lost record framing or wrong byte order per protocol.
- Checksum mismatch caused by altered or corrupted data.
- Device, permission, or connection failures while reading the stream.

Checksums should be verified over the exact byte sequence defined by the format, typically before decoding. CRC detects accidental corruption; if origin authentication or tamper resistance is needed, use a MAC or digital signature. Never treat a successful parse as a substitute for byte-integrity verification.

## 3. The charset layer: decoding bytes to Unicode

A **Charset** defines how byte sequences map to characters. UTF-8, UTF-16, and ISO-8859-1 are distinct charsets. The same sequence of bytes can yield different results when decoded under different charsets.

For instance, bytes `C3 A9` are the UTF-8 encoding of `é`. Interpreted as ISO-8859-1, those two bytes yield the two characters `Ã` and `©`. This is mojibake: the byte sequence is valid in the selected charset, yet that charset is not the one used by the writer.

A decoder cannot always detect a "wrong charset choice." If the byte sequence is valid under the configured charset, the decoder succeeds even though the meaning is wrong. Therefore, storage formats must explicitly mandate a charset; for new text data, UTF-8 is typically the most compatible choice.

### Malformed byte sequences

In UTF-8, a character can be encoded using one to four bytes. Continuation bytes, sequence length, and code point values must obey UTF-8 rules. For example, a standalone continuation byte or a truncated multi-byte sequence at the end of a file is invalid data.

If a decoder is configured to report errors, Java can throw `MalformedInputException` upon encountering an invalid byte sequence. `UnmappableCharacterException` represents data that cannot be mapped in the target charset; in practice, unmappable errors usually arise when encoding characters into bytes, such as writing non-ASCII characters in US-ASCII.

### Strict decoder configuration

When data represents critical records, configure the decoder to report errors instead of silently replacing or dropping bytes:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8Strict(Path path) throws IOException {
    var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    try (Reader reader = new BufferedReader(
            new InputStreamReader(Files.newInputStream(path), decoder))) {
        StringBuilder text = new StringBuilder();
        char[] buffer = new char[8192];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            text.append(buffer, 0, count);
        }
        return text.toString();
    }
}
```

`CodingErrorAction.REPORT` instructs the decoder to raise an exception on malformed input or unmappable characters. `InputStreamReader` connects the byte stream to the decoder; `BufferedReader` reads characters efficiently. `try-with-resources` ensures both reader and underlying stream are closed when finished or on error.

For large files, process via streaming or record by record instead of calling `Files.readAllBytes` and building a huge `String`. Whether reading all at once or streaming, the principle remains: specify the charset explicitly and define how bad bytes are handled.

### `REPORT`, `REPLACE`, and `IGNORE`

`CodingErrorAction` offers three options:

| Policy | Behavior | Risk or use case |
|---|---|---|
| `REPORT` | Throws an error on invalid data | Fits persisted storage, interchange formats, and data requiring integrity |
| `REPLACE` | Substitutes invalid data with a replacement character, typically `U+FFFD` on decode | Acceptable for displaying non-critical content, though the result loses information |
| `IGNORE` | Drops invalid data | Easily mutates content without trace; rarely suitable for business data |

Replacement configuration example:

```java
var displayDecoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPLACE)
    .onUnmappableCharacter(CodingErrorAction.REPLACE);
```

Replacement can be useful for logs or UI views that should display as much readable text as possible. However, never read business data with `REPLACE` and write the replaced string back as authoritative data. Bad bytes have been converted into other characters; saving them back destroys evidence of corruption and makes the original content unrecoverable.

Similarly, the `new String(bytes, charset)` constructor replaces malformed byte sequences with replacement characters. When error detection is needed, use `CharsetDecoder` with `REPORT` instead of relying on that constructor.

## 4. Character errors after decoding

Even if the decoder completes successfully, the application holds a Java string—which does not yet prove every character satisfies business rules.

A Java `String` stores UTF-16 code units. It can contain valid surrogate pairs representing code points outside the BMP, but it can also contain unpaired surrogates if constructed from in-memory data or string manipulations. Some charset decoders reject invalid UTF-16 surrogates as malformed; however, strings can arrive from other sources and still require validation.

An application may also forbid certain control characters, NUL, delimiters, or characters disallowed in filenames. These are application content rules, not necessarily charset errors.

Example checking surrogate pairs and control characters:

```java
static void validateTextCharacters(String value) {
    for (int i = 0; i < value.length();) {
        char current = value.charAt(i);

        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= value.length()
                    || !Character.isLowSurrogate(value.charAt(i + 1))) {
                throw new IllegalArgumentException("Unpaired high surrogate");
            }
            int codePoint = Character.toCodePoint(current, value.charAt(i + 1));
            if (Character.isISOControl(codePoint)) {
                throw new IllegalArgumentException("Control character is not allowed");
            }
            i += 2;
        } else if (Character.isLowSurrogate(current)) {
            throw new IllegalArgumentException("Unpaired low surrogate");
        } else {
            if (Character.isISOControl(current)
                    && current != '\n' && current != '\r' && current != '\t') {
                throw new IllegalArgumentException("Control character is not allowed");
            }
            i++;
        }
    }
}
```

This example illustrates one policy. An application might allow tabs or newlines in description fields while forbidding them in IDs, filenames, or single-line fields. Never forbid all non-ASCII characters; Vietnamese text and many languages require valid Unicode code points.

### Unicode normalization is a separate concern

Two strings can look identical while having different code point representations. For instance, an accented letter can be represented as a precomposed code point or a base letter plus a combining mark. If strings are used as lookup keys, filenames, or identifiers, decide whether to normalize Unicode, typically considering NFC for text data.

Normalization does not repair bad bytes and does not replace decoding. It is a string-canonicalization rule applied after successful decoding. Apply it only to fields where business rules allow it; never arbitrarily normalize binary content or fields where exact original representation matters.

## 5. Format syntax errors: valid string, broken structure

After decoding, the application may parse text as JSON, CSV, XML, properties, or a custom format. Here, the parser verifies the data's structural grammar.

For example, the following content is a valid ASCII/UTF-8 string, yet is syntactically invalid JSON:

```json
{
  "theme": "dark",
  "pageSize":
}
```

The decoder has no reason to fail because every byte is valid. The JSON parser is the component that detects the missing `pageSize` value.

Other syntax error examples:

- CSV with an opening quote that is never closed.
- XML with mismatched opening and closing tags.
- A properties file containing an invalid escape sequence under the application's rules.
- A binary format declaring a 100-byte field when only 20 bytes remain in the record.
- A header whose magic number or version does not match the expected format.

Formats must specify encoding, delimiters, escaping rules, field lengths, byte order, versioning, and how unknown extension fields are handled. Parsers should cap input length, nesting depth, and element counts to prevent excessive resource consumption from untrusted input.

## 6. Semantic errors: valid syntax, invalid data

A parser can succeed in constructing an object while the values still violate business rules.

JSON example:

```json
{
  "userId": "u-42",
  "theme": "dark",
  "pageSize": -5
}
```

This is valid JSON. However, if `pageSize` must lie between 1 and 200, the data is invalid at the semantic layer.

Common semantic checks:

- Required fields are neither missing nor blank.
- Numbers lie within allowed ranges without overflow on type conversion.
- Enums or statuses belong to known values.
- IDs are unique and references point to existing entities.
- Timestamps, versions, and event ordering obey rules.
- Related fields satisfy business invariants.

Never treat successful parsing as proof that data is safe to ingest. Separate parse errors from validation errors so you can report either the syntax location or the violating field clearly.

## 7. Wrong charset vs. corrupted bytes

This distinction is easily overlooked. Suppose a file was written in UTF-8, yet the application reads it as ISO-8859-1. Every byte sequence may be completely valid under ISO-8859-1, so the decoder raises no error. The result is simply garbled text.

Conversely, if the application selects UTF-8 and the file contains invalid byte sequences, a strict decoder throws an error. The two situations call for different fixes:

| Scenario | Can the decoder detect it? | Handling |
|---|---|---|
| Byte sequence invalid under chosen charset | Yes, if using `REPORT` | Flag malformed data, preserve original bytes, and handle per error policy |
| Wrong charset chosen, yet bytes remain valid | Not necessarily | Fix the encoding contract, configuration, or metadata; verify data source |
| File truncated mid-ASCII record | Decoder may still succeed | Parser/framing detects missing fields or missing record terminator |
| File truncated mid-UTF-8 multi-byte sequence | Strict decoder typically reports malformed at end of input | Suspect partial write or file truncation |
| Valid UTF-8 but invalid JSON syntax | No | JSON parser reports syntax error |
| Valid JSON but out-of-range value | No | Business validation rejects it |

If the format supports BOMs, specify how they are handled. A UTF-8 BOM decodes to `U+FEFF`; the UTF-8 decoder does not automatically enforce a BOM-stripping policy for the application. The parser may accept or reject a BOM according to the format contract.

## 8. Categorizing errors in a Java application

Avoid catching every exception and returning a generic message such as "cannot read file." Preserve the error category:

| Error | Category | Response guidance |
|---|---|---|
| `NoSuchFileException` | Path/file | Check whether the file is required to exist |
| `AccessDeniedException` | I/O permissions | Check service account, ACLs, and read-only mounts |
| `EOFException` | Framing/missing bytes | Determine clean EOF vs. truncated record |
| `MalformedInputException` | Charset decoding | Preserve original bytes, reject decoding, or quarantine |
| `UnmappableCharacterException` | Charset mapping, typically on encode | Choose an appropriate charset or reject data loss |
| Parser error | Format syntax | Log format type, location, and offending record |
| Validation error | Semantics | Report violating field and rule |
| Checksum mismatch | Byte integrity | Reject record; recover from replica or trusted source |

When logging, include the file path or record ID, byte offset if known, charset, format version, and error category. Avoid logging full contents if the file contains personal data, secrets, or credentials.

## 9. Recovery strategies for invalid data

The appropriate response depends on the role of the data:

**Mandatory configuration files.** If bytes or syntax are invalid, typically fail startup with a clear message or fall back to a verified backup configuration. Never silently replace bad characters and overwrite the original configuration.

**Business records.** Reject the corrupted record, preserve original bytes for investigation, and flag the record for recovery. If the format supports multiple independent records, you may continue past the bad record following defined framing rules; never guess the next offset heuristically.

**Logs or display data.** You may choose `REPLACE` to display as much readable text as possible, but mark the output as substituted and never persist that string back as authoritative data.

**Snapshots or critical state.** Verify checksums, version, and invariants before publishing. If a file is invalid, retain the previous version or restore from a verified snapshot/backup.

A safe pipeline typically follows: read bytes, verify length/checksum, decode strictly, parse, validate, and only then publish data into active application state. With file persistence, write processed output to a staging area and replace the live version only after all checks pass.

## 10. Testing each error layer

Tests should construct targeted inputs for every layer to confirm the application identifies the exact root cause:

| Test input | Expected outcome |
|---|---|
| Valid UTF-8 file with Vietnamese text | Decodes successfully, preserving diacritics |
| Standalone UTF-8 continuation byte | Strict decoder throws `MalformedInputException` |
| Multi-byte UTF-8 sequence truncated at EOF | Strict decoder reports malformed input at end of input |
| Same bytes decoded with another charset | May not throw; test verifies the charset contract |
| File ends mid-length-prefixed header or payload | Framing reports EOF or incomplete record |
| JSON missing a value or brace | Parser reports syntax error |
| Valid JSON syntax with out-of-range number | Validation reports field error |
| Modified byte causing checksum mismatch | Integrity check rejects record |
| String containing NUL or forbidden control char | Character validator rejects |
| String with non-canonical Unicode form | Normalization rules handle consistently |

An essential test verifies that malformed data is not silently converted into `U+FFFD` or dropped when running in strict mode. Also verify that the original file is never overwritten when reading or validation fails.

## 11. Checklist when reading data from files

- Does the format mandate a specific charset, such as UTF-8?
- Is data read as bytes or characters? How are record boundaries defined?
- Are length, EOF, and checksums verified before decoding?
- Does the decoder use `CodingErrorAction.REPORT` for data requiring integrity?
- Are byte errors, charset errors, syntax errors, and validation errors kept distinct?
- Are policies for BOM, control characters, surrogates, and Unicode normalization clear?
- Are limits enforced on record size, parse depth, and element counts?
- Is invalid data preserved for investigation or recovery?
- Does the application avoid overwriting valid files with replaced or partially parsed content?
- Do logs include sufficient diagnostics without exposing sensitive content?

## Conclusion

Successfully reading bytes does not guarantee valid text; successfully decoding text does not guarantee valid syntax; valid syntax does not guarantee business validity. Process data in distinct layers: verify bytes and framing, decode with an explicit charset and appropriate error policy, check characters, parse the format, and validate semantics. For critical persisted data, strict decoding and integrity checks detect errors early, preserve original evidence, and prevent the application from silently turning corrupted input into seemingly valid state.
