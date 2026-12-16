# Designing Multi-Line Records and Escaping Rules

A text-based storage file typically contains many records, each composed of multiple fields. Trouble arises when a field's value contains the very character used to separate fields or records: a comma in CSV, a pipe in a custom format, double quotes, backslashes, or newline characters. If the parser cannot distinguish data characters from structural characters, it may split fields incorrectly, merge two records, or lose content.

Format design must clearly define three things: record boundaries (framing), field boundaries (delimiters), and how special characters inside values are represented (escaping or quoting). For durable persistence, these rules must also be reversible, versioned, size-bounded, and deterministic when encountering malformed data or truncated records.

## 1. Logical Records vs. Physical Lines

A physical line is a sequence of bytes or characters ending with a newline marker in the file. A logical record is a unit of data that the application wants to read and process together. These two concepts do not necessarily coincide.

Example of a CSV record whose note field contains a newline:

```csv
transactionId,accountId,note,amount
tx-001,acct-7,"Customer requested
receipt via email",250000
```

The second record spans two physical lines yet remains a single logical record. If the application calls `BufferedReader.readLine()` and treats each result as one record, the content will be split erroneously.

Conversely, a format can require each logical record to stay on a single physical line by encoding embedded newlines inside fields as escape sequences, such as `\n`. The parser can then read line by line to retrieve one record per line.

Before choosing a format, clarify:

- Can a record span multiple physical lines?
- Which character separates fields?
- Which character terminates records?
- Can values contain delimiters, quotes, backslashes, CR, or LF?
- Do empty values, null values, and missing fields have distinct meanings?
- Is data exchanged with tools outside Java or used strictly internally?

## 2. Three Mechanisms to Distinguish

### 2.1. Framing: Defining Record Boundaries

Framing answers the question "where does a record start and end?". Common approaches:

| Mechanism | How It Works | Suitable When |
|---|---|---|
| Line terminator | Each record ends with LF or CRLF. | Record content has no raw newlines or parser understands quoting. |
| Stateful quoting | Newlines end a record only when the parser is outside a quoted field. | CSV or text formats with multi-line fields. |
| Length-prefix | A header declares the byte length of the following payload. | Binary data, arbitrary payloads, or character-independent framing. |
| Start/end markers | Records are wrapped in dedicated markers. | Log formats or protocols with clearly escaped markers. |
| Fixed length | Every record occupies a fixed byte count. | Indexes or fixed-schema binary records. |

Never choose newline framing while allowing raw newlines inside values without quoting or escaping rules. The parser will be unable to tell whether a newline is data or a record boundary.

### 2.2. Delimiter: Separating Fields

A delimiter is a character or sequence separating fields, such as comma, tab, or `|`. If values are allowed to contain the delimiter, the format must define how that delimiter is represented inside a field.

### 2.3. Escaping and Quoting

- **Escaping:** replacing a special character with an alternative sequence, e.g., newline as the two characters `\` and `n`.
- **Quoting:** enclosing the entire field in a quote character; delimiters and newlines inside quotes are treated as data. For example, CSV uses `"` and represents internal quotes as `""`.

Escaping and quoting belong to each individual format. Never mix syntaxes from CSV, JSON, and custom formats. Standard CSV does not use backslashes for escaping by default; JSON uses backslash escapes; a custom `|`-delimited format might define `\|`.

## 3. Principles of a Good Escaping Rule

An escaping scheme used for storage should satisfy:

1. **Unambiguous:** every valid byte sequence has only one interpretation under the defined grammar.
2. **Reversible:** `decode(encode(value))` must return the exact original value per contract.
3. **Escape the escape character itself:** if backslash is the escape character, literal backslashes in data must also be escaped.
4. **Reject unknown escapes:** undefined escape sequences must raise an error or be handled under an explicit version rule.
5. **Check termination:** a dangling backslash or unclosed quote at EOF must be detected as incomplete data.
6. **Bounded:** bound record size, field count, field length, and nesting depth before allocating memory.
7. **Stable across versions:** grammar changes require versioning or explicit compatibility rules.

For example, if `\n` means newline without defining how to represent a literal backslash followed by `n`, the original value `\n` becomes indistinguishable from an escaped newline. Therefore, backslashes must be encoded as `\\` before other escapes are decoded.

## 4. CSV and Multi-Line Fields

CSV is a common tabular text format. RFC 4180 describes standard rules: fields are separated by commas; fields containing commas, quotes, or newlines are enclosed in double quotes; quotes inside quoted fields are written as two consecutive double quotes.

Example:

```csv
id,name,note,amount
tx-001,"Nguyen, An","Call back at 9 AM",250000
tx-002,"Tran Binh","Line 1
Line 2 with ""quote""",125000
```

In record `tx-002`, the newline inside `note` does not terminate the record because the parser is inside a quoted field. Two consecutive quotes represent a literal quote character.

### 4.1. CSV Quoting Rules

- Commas separate fields when outside a quoted field.
- Double quote `"` opens a quoted field when at the start of a field.
- Double quotes inside a quoted field are represented as `""`.
- CR or LF inside a quoted field is field content.
- CRLF outside a quoted field terminates the record under standard RFC 4180 conventions.
- Whitespace is data; parsers should not automatically trim unless the schema requires it.
- Backslash has no special escape meaning in standard CSV.

Some CSV systems allow variations such as different delimiters, different quote characters, or LF line endings. Document the exact configuration instead of merely saying "a CSV file."

### 4.2. Writing a CSV Field

Example helper formatting a field under common quoting rules:

```java
static String csvField(String value) {
    if (value == null) {
        throw new IllegalArgumentException(
                "Null handling must be defined by the schema");
    }

    boolean needsQuotes = value.indexOf(',') >= 0
            || value.indexOf('"') >= 0
            || value.indexOf('\r') >= 0
            || value.indexOf('\n') >= 0
            || value.startsWith(" ")
            || value.endsWith(" ");

    if (!needsQuotes) {
        return value;
    }

    return "\"" + value.replace("\"", "\"\"") + "\"";
}
```

This method demonstrates quoting a single field; a complete serializer also joins fields with the delimiter and ends records with the chosen line ending. If strict compatibility with RFC 4180 or spreadsheet apps is needed, use a tested CSV library rather than hand-rolling parsers and serializers for every variant.

### 4.3. Why CSV Cannot Be Parsed with `split`

The following code is not a valid CSV parser:

```java
String[] fields = line.split(",");
```

It splits commas inside quoted fields, fails to unescape doubled quotes, and cannot handle embedded newlines. Likewise, `readLine()` followed by `split(",")` cannot reassemble a record whose quoted field spans multiple physical lines.

A CSV parser must maintain state across characters and physical lines. At minimum, distinguish:

| State | Meaning |
|---|---|
| Start of field | No data characters read yet for the current field. |
| Unquoted field | Delimiter ends the field; newline ends the record. |
| Inside quoted field | Delimiters and newlines are data. |
| After closing quote | Only delimiter, record terminator, or end-of-input is allowed per grammar. |

If EOF occurs while still inside a quoted field, the last record is incomplete and must report an error. Never append a closing quote or silently treat EOF as a closing quote.

### 4.4. CSV and Nulls

CSV has no single universal null convention across systems. An empty field can mean an empty string, an unknown value, or null depending on the schema. If you must distinguish them:

- Use an explicitly escaped/quoted null marker that cannot collide with real data.
- Or add a dedicated null-flag column.
- Or pick a typed format such as JSON or a binary schema.

Never assume `,,` means null and `""` means empty string across every tool. Define the rule and test against real parsers.

## 5. JSON and String Escaping Rules

JSON uses double quotes around strings and backslashes to escape special characters. Standard escapes include:

| Character in Value | Written in JSON String |
|---|---|
| Double quote `"` | `\"` |
| Backslash `\` | `\\` |
| Backspace | `\b` |
| Form feed | `\f` |
| Newline | `\n` |
| Carriage return | `\r` |
| Tab | `\t` |
| Other control characters | `\uXXXX` |

A JSON string must not contain raw control characters U+0000 through U+001F. Newlines inside values must be escaped as `\n`, never inserted raw between quotes.

For example, JSON can be pretty-printed across multiple lines:

```json
{
  "id": "tx-002",
  "note": "Line 1\nLine 2 with \"quote\"",
  "amount": 125000
}
```

Formatting newlines between `{`, fields, and `}` are structural JSON whitespace. Newlines belonging to `note` are escaped inside the string. JSON parsers must understand JSON grammar; do not split objects by counting lines.

### 5.1. JSON Lines (NDJSON)

JSON Lines specifies that each physical line is one complete JSON value. Newlines inside strings must be escaped as `\n`. Example:

```text
{"id":"tx-001","note":"Received"}
{"id":"tx-002","note":"Line 1\nLine 2"}
```

With this format, `BufferedReader.readLine()` can extract each JSON text and pass it to a JSON parser. Each line must be validated independently; blank lines, truncated lines, and invalid JSON need explicit policies.

JSON Lines is not a pretty-printed JSON document containing multiple objects in an array. Pick one framing style and document it in the schema.

## 6. Custom Delimiter Formats with Backslash Escaping

If an internal application wants one record per line in a simple format, you can define a `|` delimiter and a small escape set. Example:

```text
tx-001|acct-7|Normal note|250000
tx-002|acct-8|Line 1\nLine 2 with \| and backslash \\ plus tab \t|125000
```

Example convention:

| Data | Representation |
|---|---|
| Backslash `\` | `\\` |
| Delimiter `|` | `\|` |
| Line feed | `\n` |
| Carriage return | `\r` |
| Tab | `\t` |

Each record ends with a physical newline. Embedded newlines or CRs are encoded into two-character escapes so records are never split. This rule is a custom application format, not CSV or JSON.

### 6.1. Encoding a Field

```java
static String escapeField(String value) {
    if (value == null) {
        throw new IllegalArgumentException(
                "Null handling must be defined by the schema");
    }

    StringBuilder out = new StringBuilder(value.length());
    for (int i = 0; i < value.length(); i++) {
        char ch = value.charAt(i);
        switch (ch) {
            case '\\' -> out.append("\\\\");
            case '|'  -> out.append("\\|");
            case '\n' -> out.append("\\n");
            case '\r' -> out.append("\\r");
            case '\t' -> out.append("\\t");
            default -> {
                if (Character.isISOControl(ch)) {
                    throw new IllegalArgumentException(
                            "Unsupported control character");
                }
                out.append(ch);
            }
        }
    }
    return out.toString();
}
```

This example uses switch expression/arrow syntax requiring Java 14+. If the module must target Java 8 or 11, replace `case ... ->` with `case ...: ...; break;`.

`List.copyOf` in the parser example requires Java 10+. For Java 8, return `Collections.unmodifiableList(new ArrayList<>(fields))`. The writer/reader snippets using `var` also require Java 10+; replace with explicit `BufferedWriter` and `BufferedReader` types if needed.

The escape function handles only record syntax, not full Unicode string validation. A Java `String` can contain lone surrogates; if data must be preserved strictly in UTF-8, use a `CharsetEncoder` with `CodingErrorAction.REPORT` to reject invalid strings rather than letting the encoder silently replace them.

### 6.2. Decoding a Record

The parser must process escapes before treating `|` as a delimiter. You cannot use `split("\\|")`, because it cannot tell which `|` characters were escaped.

```java
import java.util.ArrayList;
import java.util.List;

static List<String> parseEscapedRecord(String line) {
    List<String> fields = new ArrayList<>();
    StringBuilder field = new StringBuilder();

    for (int i = 0; i < line.length(); i++) {
        char ch = line.charAt(i);

        if (ch == '|') {
            fields.add(field.toString());
            field.setLength(0);
            continue;
        }

        if (ch == '\\') {
            if (i + 1 >= line.length()) {
                throw new IllegalArgumentException(
                        "Trailing escape character");
            }
            char escaped = line.charAt(++i);
            switch (escaped) {
                case '\\' -> field.append('\\');
                case '|'  -> field.append('|');
                case 'n'  -> field.append('\n');
                case 'r'  -> field.append('\r');
                case 't'  -> field.append('\t');
                default -> throw new IllegalArgumentException(
                        "Unknown escape: \\" + escaped);
            }
            continue;
        }

        if (Character.isISOControl(ch)) {
            throw new IllegalArgumentException(
                    "Unescaped control character");
        }
        field.append(ch);
    }

    fields.add(field.toString());
    return List.copyOf(fields);
}
```

This parser preserves empty fields at the start, middle, and end of a record. For example, `a||c|` yields four fields: `a`, empty string, `c`, empty string. Invalid escapes or a trailing backslash at end of line reject the record rather than guessing.

### 6.3. Serializing a Full Record

```java
import java.util.List;

static String serializeRecord(List<String> fields) {
    StringBuilder line = new StringBuilder();
    for (int i = 0; i < fields.size(); i++) {
        if (i > 0) {
            line.append('|');
        }
        line.append(escapeField(fields.get(i)));
    }
    return line.toString();
}
```

When writing to a file, specify UTF-8 explicitly and write exactly one physical newline after each record:

```java
try (var writer = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE)) {
    writer.write(serializeRecord(fields));
    writer.write('\n');
}
```

This snippet assumes the file already ends on a record boundary before appending. After a crash, if the final record was truncated, scan and trim the invalid tail or recover per protocol before appending the next record; otherwise, the new record would concatenate onto the corrupted tail.

The append snippet above demonstrates framing, not a complete durable commit protocol. It does not lock multiple writers, call `force`, or guarantee the entire record is written atomically. Critical journals require locking, full-byte writes, checksum/sequence fields, and durability syncing per policy.

### 6.4. Reading Each Physical Record

```java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        List<String> fields = parseEscapedRecord(line);
        // Validate field count, data types, and business invariants.
    }
}
```

`BufferedReader.readLine()` treats LF, CRLF, and CR as line terminators and strips them. The writer example uses LF. If the format strictly requires LF or CRLF and must reject bare CR, use a byte-level parser or a reader that retains terminators for validation.

## 7. Choosing a Format Based on Usage

| Need | Typically Suitable Choice | Points to Watch |
|---|---|---|
| Tabular data exchanged with spreadsheets | CSV | Multi-line quoted fields, quote doubling, nulls, and spreadsheet formulas. |
| Nested structures, clear types | JSON | Use a standard parser, escape strings per spec, manage schema/version. |
| One JSON record per line | JSON Lines/NDJSON | Never pretty-print individual objects across multiple physical lines. |
| Simple internal file, one record per line | Custom delimiter + escape | Grammar must be documented and parser must reject unknown escapes. |
| Arbitrary or binary payloads | Length-prefix or binary framing | Validate length before allocation, version, and checksum. |

No format is best for every situation. Prefer well-specified formats with reliable libraries when exchanging data with external systems. Define a custom format only for concrete reasons and when you can maintain its parser across versions.

## 8. Rules for Null, Empty, and Missing

These three states are frequently conflated:

- **Missing:** the field does not appear or the record has fewer fields than expected.
- **Null:** the field is present but explicitly has no value per schema.
- **Empty:** the field is present with a zero-length string.

Example in a three-field schema:

```text
id|comment_is_null|comment|status
1|false||ACTIVE
2|true||ACTIVE
3|false|0|ACTIVE
```

This example uses a `comment_is_null` column to distinguish null from empty string. That avoids reserving a sentinel string that might collide with real user input; if using a sentinel, the grammar must define how the parser distinguishes the sentinel from identical literal user input.

Parsers should verify the exact expected field count. Never silently fill missing fields with empty strings unless the schema explicitly specifies doing so. For critical data, a missing field may indicate a malformed record or an older schema version requiring migration.

## 9. Versioning and Compatibility

A record format should define how its version is identified. Options include:

- A shared file header: magic bytes, format version, charset, record framing.
- A version field at the start of each record.
- A manifest specifying version and generation of the data file.

When adding new fields, decide how older parsers handle them:

- Reject unsupported versions.
- Ignore extension fields if the format allows and field names do not alter semantics.
- Apply documented defaults for new fields when reading older versions.
- Convert via a tested migration with backups.

Never arbitrarily change delimiters, escape characters, null rules, or line endings within the same version. For instance, if version 1 uses `\n` for newline and version 2 changes it to `\\n`, older data can be decoded completely differently.

## 10. Size Bounds and Input Validation

Files can contain huge records or escape sequences crafted to exhaust memory and CPU. Parsers should bound:

- Maximum file size.
- Maximum bytes or characters per record.
- Maximum fields per record.
- Maximum length per field.
- Declared payload length in length-prefixes.
- Repetition counts or nesting depth in structured formats.

Do not read an unbounded record with `readLine()` on untrusted input; a single massive line can spike heap usage. For multi-line CSV, enforce bounds across the entire logical record, not just each physical line.

Checking byte length and character length are distinct operations. If storage limits are measured in bytes, measure after encoding in the specified charset. If business limits are measured in code points, count code points rather than `String.length()`.

## 11. Parser Errors and Recovery Strategies

Parsers should not "helpfully fix" malformed data by guessing. Common errors:

| Error | Example | Proper Handling |
|---|---|---|
| Unclosed quote | CSV ends while still inside a quoted field. | Flag final record incomplete; do not apply. |
| Dangling escape | Record ends with `\`. | Reject record; do not drop backslash. |
| Unknown escape | `\x` when grammar does not define `x`. | Report format error or delegate to known version. |
| Wrong field count | Schema requires 4 fields, record has 3. | Reject or migrate by version; do not guess. |
| Truncated record | EOF mid-payload or before commit newline. | Recover only up to prior complete record if framing permits. |
| Charset error | Invalid UTF-8 byte sequence. | Quarantine and preserve raw bytes for investigation. |
| Checksum mismatch | Record content changed or partially written. | Do not apply record; halt or recover per policy. |

For append-only journals, a parser may accept a valid prefix of complete records, but must distinguish a trailing-tail error from a mid-file error. A corrupted record in the middle followed by later records can indicate data loss or corruption; never skip it and keep replaying as if there were no gap.

## 12. Durable Record Writing

A good format does not protect against partial writes or crashes on its own. For text journals, a record should only be considered valid once complete framing and required checks pass.

An envelope might look like:

```text
sequence|recordLength|escapedPayload|checksum
```

Or in a binary format:

```text
magic | version | payloadLength | payload | checksum
```

The write procedure should:

1. Validate business data and serialize according to the right version.
2. Escape or quote using the format's single canonical serializer.
3. Encode with a fixed charset, usually UTF-8.
4. Write all bytes; handle partial writes.
5. Call `FileChannel.force(true)` per the durability contract.
6. Confirm commit only after framing and required sync steps complete.
7. On startup, re-parse and verify checksum, sequence, and business invariants.

If newline terminates each record, a crash can leave a trailing fragment without a newline. The parser can discard that tail if the format specifies newline as the record commit marker. Even when the newline is present, if checksum or content is incomplete per format, other checks must still run before applying.

For full snapshots replacing entire contents, use temporary files, `force`, atomic move, and platform-appropriate directory metadata syncing. For append journals, add writer locking, sequence/idempotency, and truncated-tail recovery rules.

## 13. Security When Serializing Untrusted Data

Escaping prevents data from altering record structure when parser and serializer follow the same grammar. However, escaping does not replace validation or context-specific output controls.

- **CSV injection:** fields starting with `=`, `+`, `-`, or `@` can be interpreted as formulas by spreadsheets. CSV quoting does not necessarily prevent this. When producing files for spreadsheet users, apply a safe export policy; never mutate canonical stored data.
- **Log injection:** newlines in log values can forge fake entries or spoof events. Encode/escape per log format or use structured logging.
- **Delimiter injection:** never build records with manual string concatenation; always use the format's serializer.
- **Unicode control characters:** bidirectional or zero-width control characters can mislead human display. Escape them when displaying or logging.
- **Resource exhaustion:** bound records and fields before allocating or running complex regexes.
- **Path confusion:** never use parsed data fields directly as file paths without naming policies and boundary checks.

Never use simple regular expressions to parse CSV or stateful/nested-quote formats. A linear state-machine parser is easier to reason about and avoids catastrophic backtracking.

## 14. Testing Escaping and Framing Rules

Tests should cover encoding, decoding, and failure paths:

| Input | Expected Round-Trip Behavior |
|---|---|
| Normal string | Preserved intact. |
| Empty string | Distinguished from missing/null per schema. |
| Contains delimiter | Does not create extra fields. |
| Contains escape character | Not misinterpreted as another escape. |
| Contains quotes | Doubled or escaped per grammar. |
| Contains LF and CRLF | Preserved or normalized per contract. |
| Contains tabs | Does not alter columns or layout. |
| Contains non-ASCII Unicode | Round-trips accurately through UTF-8. |
| Unknown or dangling escape | Parser reports error. |
| Unclosed quote | Parser reports incomplete record. |
| Oversized record | Rejected before consuming excessive memory. |

Properties to verify:

- `decode(encode(value)) == value` for all valid values.
- Every serialized record parses back with the exact field count and contents.
- Values containing delimiters never increase field count.
- Values containing newlines never increase record count in line-oriented formats.
- Parser rejects all undefined escapes.
- Malformed records never mutate committed business state.
- Truncating a file at every possible byte boundary yields only complete preceding records during recovery.

Use property-based testing to randomly generate strings with delimiters, quotes, backslashes, CR, LF, tabs, and Unicode. Add crash/fault-injection tests across header, payload, checksum, newline, force, and publish steps.

## 15. Multi-Line Record Design Checklist

- [ ] Distinguished logical records from physical lines.
- [ ] Defined framing, delimiters, and escaping/quoting separately.
- [ ] Escaping rules are reversible and escape the escape character itself.
- [ ] Parser rejects unknown escapes, unclosed quotes, and malformed records.
- [ ] Explicitly chose CSV, JSON, JSON Lines, or a custom format.
- [ ] Never used `split` or `readLine` as a multi-line CSV parser.
- [ ] Defined the semantics of null, empty, and missing.
- [ ] Documented charset, line endings, and format version.
- [ ] Enforced byte, character, field, and record limits.
- [ ] Used a single canonical serializer across all write paths.
- [ ] Added checksum/sequence and truncated-tail recovery rules.
- [ ] Appends are locked and synced per durability contract.
- [ ] Tested round-trips, malformed inputs, crashes, and multiple writers.
- [ ] Applied safe export policies for CSV/spreadsheets and logs.

## Conclusion

Multi-line records require a grammar clear enough for parsers to distinguish when newlines, delimiters, or quotes are structural versus data. CSV uses quoted fields and quote doubling; JSON uses backslash escapes in strings; JSON Lines places one JSON value per line; custom formats may use custom delimiters and escapes if thoroughly documented.

For durable persistence, treat framing, escaping, charset, versioning, and bounds as part of the schema. Parsers must reject ambiguous or incomplete data, serializers must guarantee round-trip accuracy, and write protocols must combine locking, checksums, sequences, `force`, and recovery. That preserves multi-line content and special characters without corrupting record boundaries or business state.
