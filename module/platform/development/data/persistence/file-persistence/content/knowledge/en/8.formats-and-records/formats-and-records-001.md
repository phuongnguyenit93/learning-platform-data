# Choosing Text, Binary, and Structured Formats

When persisting data to files, an application must choose how to represent state in bytes. It can write text for human readability, write binary data for control over size and encoding, or use a structured format to describe fields, data types, and record boundaries. Each choice affects data interchangeability, read/write speed, positional access, schema evolution, and crash recovery.

There is no single best format for every kind of data. A small configuration file usually needs to be easy to inspect and edit; an event log requires sequential appends and detection of an incomplete tail; a large data store may need binary records with length, sequence, and checksum; data exchanged across multiple systems requires a clear schema and compatibility rules.

In Java, `Path` and `Files` manage file locations and file operations; `InputStream`, `OutputStream`, `Reader`, `Writer`, `DataInputStream`, `DataOutputStream`, `ByteBuffer`, and `FileChannel` provide ways to convert data into bytes. They do not decide the application's schema on their own. Schema, framing, versioning, and validation rules must be designed at the format layer.

## 1. Three Concepts to Separate

When designing a storage format, distinguish three concepts:

1. **Representation:** how values are encoded into bytes, for example a 32-bit big-endian integer, a UTF-8 string, or a decimal number in text form.
2. **Structure (schema):** which fields the data contains, their types, which fields are required, which can be missing, and how fields relate to one another.
3. **Record framing:** how to identify where one record starts and ends in a byte stream, for example a line, a delimiter, a length field, or a fixed size.

A file can contain JSON and still need framing rules if it holds multiple objects. A binary file can have a clear structure yet fail to recover if the record length is unknown. Conversely, having line boundaries does not mean the data has a sufficiently strict schema.

| Concept | Question to Answer | Examples |
|---|---|---|
| Representation | How does a value become bytes? | UTF-8, IEEE 754, big-endian |
| Schema | What fields and rules does a record have? | `id: long`, `balance: decimal`, `revision: long` |
| Framing | How far to read before a record ends? | Newline, length prefix, fixed-size record |

These three parts need to be documented as a specification. Relying only on the implicit serialization of a single program version can make data hard to read or incompatible when the application is upgraded.

## 2. Comparing Text, Binary, and Structured Formats

### Text

Text formats represent data using characters in a defined charset, usually UTF-8. Examples include `.txt`, `.properties`, CSV, JSON, JSON Lines, and XML. Humans can open the file in an editor, search with command-line tools, and compare versions with diff.

Advantages:

- Easy to inspect, diagnose, and edit when necessary.
- Convenient for interchange across programming languages and operating systems.
- Common tools can be used to filter, search, and process the data.
- Usually easy to extend with optional fields if the schema is well-defined.

Limitations:

- Data is usually larger than the equivalent binary representation.
- Requires string parsing and type conversion; decimal numbers, dates/times, and null values need consistent rules.
- Characters have variable byte lengths in UTF-8, so byte offsets cannot be derived directly from character counts.
- Escaping and delimiters can become complex, especially with CSV or multi-line text.

### Binary

Binary formats represent data directly in bytes according to defined rules. Examples include records written with `ByteBuffer`, `DataOutputStream`, custom block formats, or standard formats such as Protocol Buffers, Avro, and CBOR.

Advantages:

- Precise control over field size and representation.
- Often reduces text parsing overhead and storage space.
- Can support positional access with fixed-size records or indexes.
- Can provide explicit framing using length, sequence, and checksum.

Limitations:

- Hard to inspect visually without decoding tools.
- Byte order, length, signedness, encoding, and version must all be specified.
- A corrupted length field can misalign the read position of subsequent records.
- Schema changes require compatibility planning and migration.

### Structured Formats

Structured formats describe data as fields, arrays, objects, or messages according to a schema. They can be text-based like JSON/XML or binary like Protocol Buffers/Avro. "Structured" describes how data is organized, whereas "text/binary" describes how bytes are represented.

Structured formats help programs know which field belongs to which object and which field is a number, string, or list. However, you still have to choose the schema, versioning rules, and file- or record-level framing.

| Criterion | Text | Binary | Structured |
|---|---|---|---|
| Human readability | Usually high | Low | Depends on format; high for JSON/XML |
| Size | Usually larger | Can be compact | Depends on encoding and schema |
| Parsing | Convert from characters | Read bytes by layout | Parse fields by schema |
| Compatibility | Can be easy with clear field rules | Requires strict management | Can support compatibility with well-designed schema |
| Positional access | Requires index or framing | Can be convenient | Depends on format and index |
| Manual diagnosis | Easier | Harder | Easy for JSON/XML; hard for binary |

## 3. Choosing a Format by Purpose

Choose based on how the data is created, read, exchanged, and recovered:

| Need | Typically Suitable Choice | Reason |
|---|---|---|
| Small config needing manual edits | Properties, JSON, or YAML with an appropriate parser | Easy to view and modify |
| Data exchange with other services | JSON or a standard binary schema | Interoperability rules and widespread libraries |
| Tabular data export | CSV with clear quoting rules | Easy to use with spreadsheets and analytics tools |
| Append-only log | JSON Lines or binary framing | Records can be read individually and truncated tails detected |
| Full state snapshot | JSON or versioned binary format | Read and verified as a single unit |
| Large file needing ID lookup | Structured records with an index | Locate offsets without scanning the entire file |
| High-volume data, stable schema | Schema-based binary format | Reduces storage size and parsing cost |
| Data needing direct inspection | Text with a clear schema | Easy to inspect during operations |

Do not choose binary merely assuming it is always faster. If the application has to perform complex decoding, update indexes, and convert schemas, total overhead can exceed JSON. Likewise, do not choose JSON for every case if file size, parsing cost, or positional access is the primary constraint.

## 4. Text Requires an Explicit Charset and Value Rules

A text file is a sequence of bytes decoded according to a charset. Always specify the charset explicitly—usually UTF-8—rather than relying on the host machine's default charset.

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeText(Path path, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        writer.write(text);
    }
}

static String readText(Path path) throws IOException {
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

The example uses UTF-8 explicitly for both reading and writing. For large files, you should not always assemble the entire content into a `StringBuilder`; process line by line or chunk by chunk to bound RAM usage.

A text format specification should define:

- Charset, typically UTF-8.
- Whether a BOM is present and how to handle it if encountered.
- Line ending rules: LF or CRLF; the parser may accept both if needed.
- Rules for representing numbers, decimal separators, and units.
- How dates and times are represented, preferably a standard format with timezone or UTC.
- How missing fields, empty strings, and `null` are distinguished.
- How delimiters, quotes, and newline characters are escaped.

Do not use the default locale to parse numbers or dates/times in a storage format. For example, `1,25` and `1.25` can be interpreted differently depending on locale. Use an invariant format, such as `BigDecimal` with decimal strings using a dot separator per schema, and ISO-8601 for instants.

## 5. CSV: Suitable for Tabular Data, Needs a Proper Parser

CSV represents data in rows and columns. One row is a record, and fields are separated by a delimiter, usually a comma. CSV is easy to exchange with spreadsheets, but it does not self-describe data types, primary keys, null, or schema versions.

Example:

```csv
id,name,balance,active
101,"Nguyen, An",1250.50,true
102,"Tran ""Binh""",0.00,false
```

In CSV, fields containing delimiters, quotes, or newlines must be quoted and escaped according to rules. Using `line.split(",")` is not a valid CSV parser because commas can appear inside quoted fields. A field may contain a newline, so one physical line is not always one complete CSV record.

If using CSV, define:

- Whether a header is required and whether column names are case-sensitive.
- Whether column order is fixed; whether the parser is allowed to read unknown columns.
- Delimiter, quoting, and escaping rules.
- How null, empty strings, and missing values are represented.
- Data types, units, precision, and timezone.
- How to handle rows with the wrong column count or invalid values.

In Java, prefer a CSV library that supports standard quoting rather than splitting strings manually. If you do not want to add a library, only write a custom parser when the subset format is strictly bounded and tested for delimiters, quotes, CRLF, embedded newlines, and malformed data.

## 6. JSON and JSON Lines

### JSON for Snapshots or Single Documents

JSON describes objects, arrays, strings, numbers, booleans, and null. It is readable, supports nested structures, and is handled by many languages. A snapshot can include a format version and sequence:

```json
{
  "formatVersion": 2,
  "sequence": 781,
  "accounts": [
    {
      "id": "acct-17",
      "balanceMinorUnits": 125050,
      "currency": "VND",
      "revision": 8
    }
  ]
}
```

Storing currency in minor units as integers avoids binary floating-point errors from `float`/`double`. If the domain requires arbitrary decimal numbers, use `BigDecimal` and specify encoding, scale, rounding, and precision limits.

JSON does not enforce a schema on its own. The application must validate required fields, types, size limits, enum values, and business invariants after parsing. Never assume that successful parsing means valid data.

### JSON Lines for Logs

JSON Lines stores one JSON value per physical line, typically with the `.jsonl` extension:

```text
{"type":"PUT","sequence":780,"key":"acct-17","revision":7}
{"type":"DELETE","sequence":781,"key":"acct-17","revision":8}
```

This format suits append-only logs because records can be read and processed individually. It must be agreed that each record ends with a newline and the serializer produces no raw newlines inside a record. If the process stops mid-write on the last line, that final line may lack a newline or fail to parse; recovery must detect the incomplete tail and stop at the last valid record.

Do not skip a corrupted line in the middle of a file and continue applying subsequent lines if events have ordering dependencies. A mid-log error can make subsequent state unreliable. Preserve the file for investigation and follow the defined recovery policy.

## 7. XML and Schema-Based Text Formats

XML represents tree-structured data using elements and attributes. It can fit when namespaces, schema validation, or integration with existing XML systems is needed. However, syntax and parsing are more complex than JSON in many cases. When reading XML from untrusted sources, configure the parser securely—disabling external entities and external resource access according to policy—to prevent XXE and unintended file reads.

Formats like Java Properties work well for simple key-value configuration. They do not replace a schema for complex business data. Whichever format is chosen, specify how to handle duplicate keys, missing values, escape characters, and encoding.

## 8. Binary Formats: Precise Byte Control

Binary formats require an explicit layout specification. For example, a header may consist of:

```text
+------------+---------+-------------+------------+
| magic (4B) | version | recordCount | flags      |
+------------+---------+-------------+------------+
```

Records follow the header. A good specification should define:

- Byte order: big-endian or little-endian.
- Size of each field in bytes.
- Signed or unsigned, and valid value ranges.
- String representation: charset and byte length.
- Fixed or variable length.
- Alignment/padding if any.
- Version, magic bytes, flags, and checksum.
- Length and record-count limits to guard against excessive allocation.

Example of writing a simple record with `ByteBuffer`:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

static byte[] encodeRecord(long id, long revision, int status) {
    ByteBuffer buffer = ByteBuffer.allocate(
            Long.BYTES + Long.BYTES + Integer.BYTES);
    buffer.order(ByteOrder.BIG_ENDIAN);
    buffer.putLong(id);
    buffer.putLong(revision);
    buffer.putInt(status);
    return buffer.array();
}
```

`ByteBuffer` defaults to big-endian, but setting `order` explicitly makes the specification easier to read and avoids implicit assumptions. When decoding, use the exact same byte order and field order. Never write an object's `hashCode()` directly as a durable identifier because it is not designed to be a stable storage key.

### Using `DataOutputStream` and `DataInputStream`

These classes are convenient for primitive fields and strings under certain Java conventions:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeRecord(Path path, long id, int state)
        throws IOException {
    try (DataOutputStream out = new DataOutputStream(
            Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING))) {
        out.writeLong(id);
        out.writeInt(state);
    }
}

static long[] readRecord(Path path) throws IOException {
    try (DataInputStream in = new DataInputStream(
            Files.newInputStream(path))) {
        long id = in.readLong();
        int state = in.readInt();
        return new long[] { id, state };
    }
}
```

Methods such as `writeInt`, `writeLong`, and corresponding primitives write in the byte order defined by the API, which is big-endian. `DataOutputStream.writeUTF()` uses modified UTF-8 with a 2-byte length field, not standard UTF-8 for arbitrary strings; it has length limits and encodes differently from `StandardCharsets.UTF_8`. If the format requires standard UTF-8 or arbitrarily long strings, write the byte length explicitly followed by UTF-8 bytes.

The `readRecord` example assumes the file contains exactly one record with enough bytes. Real formats need a header, version, EOF checks, length limits, and handling for unexpected trailing data.

## 9. Framing: Defining Record Boundaries

If a file contains multiple records, the reader must know where each record starts and ends. Common framing techniques include:

### Fixed-Size Records

Every record has the same byte count, e.g., 32 bytes. The offset of the `n`-th record can be computed as `headerSize + n * recordSize`. This makes random access easy, though variable-length fields are harder to accommodate.

### Delimiter or Newline

Each record ends with a separator character, such as a newline in JSON Lines. This is easy to read sequentially, but delimiters inside data must be escaped or handled per format rules. You cannot naively use newline as a CSV delimiter if quoted fields may contain newlines.

### Length-Prefix

Each record begins with a length field, followed by the payload:

```text
+----------------+--------------------+
| length (4 byte)| payload (length B) |
+----------------+--------------------+
```

The reader reads the full length field, verifies it is within limits, and then reads that exact number of payload bytes. You must specify that length is measured in bytes, the byte order of the length field, and whether header/checksum bytes are included in length.

### Length-Prefix Combined with Checksum

A checksum can be added to detect corrupted payloads:

```text
+----------+---------+----------------+----------+
| magic    | version | payload length | payload  |
+----------+---------+----------------+----------+
| checksum |
+----------+
```

A checksum helps detect accidental corruption or incomplete writes. It does not repair data and cannot protect against someone intentionally modifying both payload and checksum. If source authentication or tamper resistance is needed, use an HMAC or digital signature with proper key management.

## 10. Lengths, Data Types, and Safety Limits

Never trust a length field in a file simply because it was read successfully. A corrupted value of several gigabytes can cause the program to allocate excessive RAM. Enforce specification limits before creating arrays or buffers.

```java
static int checkedLength(int length, int maxLength) throws IOException {
    if (length < 0 || length > maxLength) {
        throw new IOException("Invalid record length: " + length);
    }
    return length;
}
```

When validating offsets and lengths, avoid adding two numbers that could overflow. If `fileSize` is the file size and `offset` has been verified non-negative, check `offset <= fileSize` and then `length <= fileSize - offset`. This avoids overflow in `offset + length`.

For integers, explicitly specify 32-bit or 64-bit, signed or unsigned. Java lacks general unsigned primitive types for all widths; if a format contains an unsigned 32-bit value, read it as `int` and convert to `long` via `Integer.toUnsignedLong`. For money, avoid `float`/`double` when exact decimals are required; use integer minor units or `BigDecimal` with clear scale rules.

For dates and times, distinguish calendar dates (`LocalDate`), absolute instants (`Instant`), and zoned local date-times (`ZonedDateTime`). Storage formats should record a timezone or UTC when storing an instant. Never store dates/times as strings dependent on the host machine's default locale or timezone.

## 11. Schema and Versioning

A schema describes data structure and meaning. It needs versioning because programs evolve while old files remain on disk.

A snapshot file might start with:

```json
{
  "formatVersion": 3,
  "createdAt": "2026-12-09T03:00:00Z",
  "sequence": 781,
  "records": []
}
```

`formatVersion` tells the parser which rules to apply. `sequence` indicates up to which change the snapshot state includes. When reading, the application should reject unsupported versions with a clear error rather than guessing a similar structure.

### Compatibility Changes

Common changes include:

- **Adding an optional field:** older readers can ignore it if the format allows; newer readers need a default value when reading older files.
- **Adding a required field:** requires migration or default rules so older data remains readable.
- **Renaming a field:** usually incompatible unless the old name is supported during a transition period.
- **Changing type or unit:** can alter data semantics even if the field name stays the same; requires a new version and migration.
- **Removing a field:** safe only when no reader needs it anymore or data has been upgraded.
- **Changing byte order or framing:** usually a major format change; requires explicit versioning.

A safe migration strategy reads the old format, converts to the current in-memory model, validates invariants, writes to a new file in the new format, verifies the new file, and only then publishes it. Retain the old version or backup until the process completes per policy.

### Read and Write Compatibility

Determine whether newer readers can read older writers (*backward compatibility*), and whether older readers can read data produced by newer writers (*forward compatibility*). When multiple program versions run concurrently or backups are retained for years, both directions can matter.

Schema-based formats like Protocol Buffers or Avro provide specific rules for adding/removing fields and numbering fields. Even with standard libraries, never reuse retired field numbers in a way that causes old data to be misinterpreted. Follow the compatibility guidelines of the exact format and library version.

## 12. Java Native Serialization Is Not the Default Choice

Java Object Serialization allows writing an object graph via `ObjectOutputStream` and reading it back via `ObjectInputStream`. This can seem convenient, but it creates tight coupling to classes, `serialVersionUID`, object structure, and Java implementation details. It is not a cross-language interchange format and can complicate model evolution.

In particular, never deserialize untrusted data with `ObjectInputStream` without restrictions. Deserialization can instantiate objects and trigger behavior in classes; crafted data can pose security risks. If you must use it, apply class allowlists/filters via `ObjectInputFilter`, limit depth, reference count, and array sizes, and read only from controlled sources.

For long-term durable storage, an explicit format such as schema-backed JSON or versioned binary is usually easier to manage and inspect than directly serializing application object graphs.

## 13. Data Integrity: Checksums, Hashes, and Authentication

Integrity checks serve different goals:

| Mechanism | Purpose | Limitations |
|---|---|---|
| Length and framing | Detect truncated or out-of-bounds records | Does not detect every byte modification |
| CRC32/CRC32C | Detect accidental byte corruption | Does not resist intentional tampering |
| SHA-256 | Content identification and copy verification | Does not authenticate source if hash can be modified with data |
| HMAC | Integrity and authentication with a secret key | Requires key management, rotation, and protection |
| Digital signature | Verify signer source using a public key | Requires certificate and key lifecycle management |

For a binary record, a checksum can be computed over the header and payload according to specific rules. The specification must state which bytes are included, which algorithm is used, and where the checksum is located. If versions use different algorithms, store an algorithm ID or tie the algorithm to `formatVersion`.

If a checksum is used to identify an exact file, compute it over the stored bytes or define a canonical serialization form. Parsing JSON and re-serializing it can produce different bytes due to field order, whitespace, or number formatting even when logical data is identical. Both sides can compare hashes only after agreeing on the exact hash input.

Never use `String.hashCode()` or `Object.hashCode()` as a storage checksum. They are not cryptographic integrity algorithms and are not designed to stably identify file bytes across versions.

## 14. Choosing Formats for Recoverability

A format should help the application distinguish valid data, partially written records, and committed data.

### Snapshots

A snapshot is usually a complete document. It can use JSON or binary with a header, version, sequence, and checksum. When updating, write the new snapshot to a temporary file, sync, verify, and publish via an atomic rename if supported by the filesystem. Do not overwrite the sole snapshot in place if the application must preserve the prior state when crashing mid-write.

### Append-Only Journals

A journal can use JSON Lines or binary framing. Each record should include a sequence and boundary information. If a transaction spans multiple records, a commit marker or transaction-level framing is needed so recovery knows which transactions completed.

On startup, the reader checks each record. If the tail is truncated, it can stop at the last valid record per policy. If an error occurs in the middle of the journal, do not skip it and apply later records if they depend on lost state.

### Indexes

An index can store key, offset, length, revision, and sequence. It must be tied to the data version or watermark it describes. If the index is corrupted or out of sync with the journal, there must be a way to rebuild it from the authoritative source.

## 15. Writing Text Files Safely

Even when choosing JSON or text, the write procedure determines recoverability. Writing directly to an active file can lose prior content if the process crashes mid-write. A typical snapshot flow uses a temporary file:

1. Build the new content and validate the schema in memory.
2. Create a temporary file in the same directory as the target file.
3. Write all UTF-8 or binary bytes.
4. Call `FileChannel.force(true)` if required to request syncing file content and metadata.
5. Close the file and move the temporary file to the target name using `ATOMIC_MOVE` if supported.
6. Confirm the new snapshot only after publishing succeeds.

The following snippet illustrates writing pre-serialized bytes to a temporary file:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceFile(Path target, byte[] encoded)
        throws IOException {
    Path absolute = target.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, "snapshot-", ".tmp");
    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(encoded);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(temp, absolute,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (IOException | RuntimeException error) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupError) {
            error.addSuppressed(cleanupError);
        }
        throw error;
    }
}
```

The method receives `encoded` that was created per schema and validated beforehand. `ATOMIC_MOVE` is guaranteed only when supported by the provider; if atomicity is mandatory, handle `AtomicMoveNotSupportedException` as an error rather than silently falling back to copy-and-delete. `force(true)` syncs file content and metadata per Java's contract, while syncing directory entries after rename is a separate, platform-dependent concern. Final guarantees also depend on the OS, filesystem, and storage hardware.

When combining `ATOMIC_MOVE` with `REPLACE_EXISTING`, behavior when the target already exists can be provider-dependent; test on the deployment filesystem. If atomically replacing an existing file is mandatory, verify that behavior in the target environment before committing the application to it.

## 16. Hardening Parsers and Bounding Inputs

Files may be corrupted by crashes or produced by untrusted sources. Parsers should bound:

- Maximum accepted file size.
- Record count, field count, and nesting depth.
- String and payload lengths.
- Numeric ranges, enums, and valid data domains.
- Allowed processing time or resource consumption.
- Supported format versions and algorithms.

Do not parse a very large JSON file into an object graph if you only need to read records one by one. Use a streaming parser or JSON Lines. For binary formats, check length before allocating. For XML, configure the parser not to load external entities. For CSV, bound field sizes and column counts.

After parsing, verify business invariants. For instance, `balance` must not be negative if disallowed by business rules, `revision` must be positive, and IDs must be unique. Successful parsing only proves valid syntax, not valid business state.

## 17. Format Selection and Specification Workflow

Before implementing, write a short specification covering:

1. **Purpose:** configuration, snapshot, journal, export, index, or cross-system interchange.
2. **Representation:** UTF-8 or binary bytes; byte order and number encoding.
3. **Schema:** fields, types, required/optional, units, and invariants.
4. **Framing:** newline, delimiter, length-prefix, or fixed size.
5. **Versioning:** reading older versions, rejecting newer versions, and migration.
6. **Integrity:** length checks, checksum/hash, and covered byte range.
7. **Limits:** maximum sizes, record counts, and parser limits.
8. **Recovery:** detecting partial records, commits, snapshots, and recovery sources.
9. **Concurrency:** writer count, locking, and index update rules.
10. **Retention:** retention period, backups, and handling deleted data.

The specification should include valid byte or text examples, error examples, and compatibility rules. For binary formats, an offset diagram and field-size table help prevent divergent interpretations across program versions.

## 18. Testing Formats and Migrations

Tests should cover normal cases, edge cases, and failure cases:

| Case | What to Verify |
|---|---|
| Valid file of current version | All fields and invariants are read correctly |
| File of older version | Migration or default values work properly |
| Unsupported newer version | Clear error reported, file not overwritten |
| Missing optional field | Correct schema default applied |
| Missing required field or wrong type | Data rejected |
| Unicode and multi-byte UTF-8 strings | Round-trip with no character loss |
| Delimiter or newline inside CSV field | Parser decodes accurately |
| Negative/oversized length-prefix | Rejected before allocation |
| Truncated final record | Stops at valid boundary per policy |
| Checksum mismatch | Error detected and data not applied |
| Crash while writing snapshot | Prior snapshot still selected or recovered per protocol |
| Failed migration | Original remains intact for retry |

Include round-trip tests: construct data, encode, write, read back, decode, and compare the business model. For multi-version formats, keep fixtures from old versions to verify newer readers still read them properly. For critical data, test restoring from actual backups rather than just checking that the backup file exists.

## 19. Decision Example for a File Data Store

Suppose an application stores accounts and needs three operations: loading state at startup, continuously recording changes, and looking up accounts by ID.

A reasonable design could include:

- **Schema-backed JSON or binary snapshot:** holds full state, `formatVersion`, and the last applied sequence.
- **JSON Lines or length-prefixed binary journal:** records `PUT`/`DELETE` events by sequence, with checksums and commit boundaries.
- **Index:** maps account ID to segment, offset, length, and revision for random lookup.
- **Backup:** retains verified snapshots along with sequence metadata and journals needed for recovery.

At startup, the application reads the snapshot, checks version and integrity, and replays the journal after the snapshot's sequence. On lookup, it uses the index to locate the offset and read the record. During backup or compaction, it scans valid records sequentially. The index can be rebuilt from the journal if corrupted.

This design has more moving parts than a single JSON file. Use it only when append writes, ID lookups, and sequence-based recovery are needed. If data is small, updates are rare, and only full config loading is needed, an atomically written JSON snapshot can be simpler and more reliable.

## 20. Final Checklist

Before choosing text, binary, or structured formats, ask yourself:

- Do operators need to read or edit the file manually?
- Is data exchanged across multiple languages or systems?
- Are size and parsing speed actual bottlenecks?
- Are ID lookups or offset-based accesses required?
- Might the schema change over the storage lifecycle?
- Are record boundaries clearly defined?
- Are charset, byte order, numbers, and dates/times specified?
- Does the parser bound sizes and validate data?
- Is there an appropriate checksum or authentication mechanism?
- Can partial writes be detected and recovered after a crash?
- Are old-version fixtures and migration tests in place?

Text is suitable when readability, diagnosis, and interchange are priorities. Binary is suitable when byte control, size, or positional access is needed. Structured formats fit when data has a schema and requires explicit field rules; they can be represented as text or binary. Whichever you choose, specify representation, schema, and framing alongside versioning, integrity, and recovery. When these rules are clearly defined, data can outlive the program version that created it while remaining readable, verifiable, and recoverably managed.
