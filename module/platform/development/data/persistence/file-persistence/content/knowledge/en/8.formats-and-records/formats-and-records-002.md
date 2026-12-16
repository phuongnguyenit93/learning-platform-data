# Choosing JSON, CSV, or Custom Formats by Access Pattern

A file format should be chosen based on how the application reads, writes, and updates data. JSON is convenient for structured and nested data; CSV fits row-and-column tables and exchange with analytics tools; a custom format can optimize for offset-based access, fixed-size records, or exact byte control. Each choice carries costs in memory usage, parsing speed, interoperability, and maintenance complexity.

No format automatically makes data durable. Durability also depends on write procedures, flush/force, version publishing, concurrency locking, integrity checks, backups, and recovery. A JSON file overwritten in place can still be truncated mid-write; a fast binary format can still become unreadable after schema changes if versioning and compatibility rules are missing.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable storage using `Path`, `Files`, record formats, and directory organization. Java examples target Java 11 or later. Java SE does not provide a general-purpose JSON or CSV API out of the box; examples for those two formats require suitable parser/serializer libraries, whereas the binary section is demonstrated with standard Java APIs.

## Objectives

After this lesson, you can:

- Analyze sequential, append, random-access, and in-place update patterns before choosing a format.
- Compare JSON, CSV, and custom formats in structure, interoperability, memory usage, and processing cost.
- Choose between a single large JSON document and JSON Lines (NDJSON) for different workloads.
- Identify dialect, quoting, charset, and data-type issues when using CSV.
- Design headers, versions, length prefixes, record layouts, and indexes for custom formats.
- Handle schema evolution, validation, partial writes, checksums, and recovery.
- Establish criteria and tests to verify that a format matches real workloads.

## 1. Start from Access Patterns

Before choosing JSON, CSV, or a custom format, describe how the application uses the data. The same dataset may suit JSON when exchanged between services, CSV when exporting reports, and a binary format when looking up records by offset.

| Access Pattern | Question to Answer | Format Implications |
|---|---|---|
| Whole-file read | Is the file small with a bounded size? | A single JSON or CSV document can be simple; watch heap usage when parsing. |
| Sequential scan | Does the application read from start to end once? | JSON Lines, CSV, or a record stream can process one record at a time. |
| Append-only | Are records frequently added at the end? | NDJSON, single-header CSV, or a record-oriented journal can fit. |
| Random access | Do you need to read the N-th record without scanning from the start? | Requires deterministic offsets, a secondary index, or a custom format. |
| In-place update | Do you modify one record without rewriting the entire file? | Fixed-size records or indexes/slots may work; JSON/CSV usually require rewriting or creating a new generation. |
| Data interchange | Do multiple systems or languages read the data? | Prefer ubiquitous formats, documented schemas, and clear encoding rules. |
| Long-term archival | Must data remain readable years later across many app versions? | Requires versions, schemas, format documentation, checksums, and a migration strategy. |

Also record typical and maximum file sizes, record counts, record lengths, update frequencies, concurrent readers/writers, search requirements, recovery time, and acceptable data loss. These requirements form the basis for the decision.

## 2. JSON: Structured and Nested Data

JSON represents objects, arrays, strings, numbers, booleans, and null. It suits structured data, optional fields, and nested relationships. Field names make content readable, easier to debug, and portable across languages.

Example JSON document:

```json
{
  "formatVersion": 2,
  "generatedAt": "2026-12-09T03:00:00Z",
  "customers": [
    {
      "id": "C-1001",
      "name": "Nguyen An",
      "active": true,
      "tags": ["priority", "online"]
    },
    {
      "id": "C-1002",
      "name": "Tran Binh",
      "active": false,
      "tags": []
    }
  ]
}
```

### Advantages

- Naturally expresses objects, arrays, and nested data.
- Field names make content more self-describing than positional columns.
- Rich parser/serializer ecosystem across many languages.
- Allows adding new fields while keeping many readers working if unknown fields are ignored and the schema is well-managed.
- Fits configuration, small/medium snapshots, interchange payloads, and structured business data.

### Limitations

- Field names and delimiters make content larger than compact binary formats.
- JSON numbers do not specify exact integer/decimal types at the schema level; applications must define mapping and limits.
- Large JSON documents often require streaming parsers or in-memory data structures; deserializing entirely into an object graph can consume much more heap than the file size.
- Standard JSON has no comments; custom extensions can hurt interoperability.
- A single JSON document is inconvenient for safely appending individual records, because appending to an array usually requires modifying closing brackets and potentially rewriting the document.

### Single JSON Document or JSON Lines?

A JSON document normally contains one complete JSON value, such as an object or array. JSON Lines (often called NDJSON) is a convention storing each line as an independent JSON value. NDJSON is not a single JSON array document.

```text
{"id":"E-001","type":"CREATED","amount":120}
{"id":"E-002","type":"PAID","amount":120}
{"id":"E-003","type":"REFUNDED","amount":30}
```

An NDJSON file suits sequential reads, per-event processing, and record appends. Each line can be parsed independently, so the application does not need to load the entire file onto the heap. However, a record can still be partially written at the end of the file if the process stops mid-write; startup must define how to detect and handle an incomplete trailing line.

### Example: Reading NDJSON Line by Line with Jackson

Java SE lacks a general-purpose JSON parser. A library such as Jackson Databind can parse line by line. The following snippet illustrates line-by-line streaming processing; `Event` is an application POJO:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

void readEvents(Path path, ObjectMapper mapper) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        long lineNumber = 0;
        while ((line = reader.readLine()) != null) {
            lineNumber++;
            if (line.isBlank()) {
                continue;
            }
            try {
                Event event = mapper.readValue(line, Event.class);
                validate(event);
                process(event);
            } catch (IOException | IllegalArgumentException ex) {
                throw new IOException("Invalid event at line " + lineNumber, ex);
            }
        }
    }
}
```

`Event`, `validate`, and `process` are defined by the application. If processing must continue past an invalid record, define an explicit skip/quarantine and error-logging policy; never silently discard data. For a large JSON array, use the library's streaming parser instead of `readAllBytes` and full deserialization when memory is constrained.

## 3. CSV: Tabular Data

CSV (Comma-Separated Values) stores data in rows and columns. Each row typically corresponds to a record and each column to an attribute. CSV is easy to open in spreadsheets, BI tools, analytics languages, and ETL pipelines.

Example:

```csv
customer_id,display_name,active,credit_limit
C-1001,"Nguyen An",true,1200.50
C-1002,"Tran Binh",false,0
C-1003,"Pham, Chi",true,500.00
```

The `display_name` field in the last row contains a comma, so it is enclosed in double quotes. If a value contains a double quote, CSV typically escapes it by doubling the quote inside a quoted field, e.g., `"He said ""hello"""`.

### Advantages

- Simple for flat, tabular data.
- Can be read sequentially row by row without loading the entire file.
- Easy to exchange with spreadsheets, reporting systems, and data tools.
- New rows can be appended at the end if writers coordinate properly and follow the dialect.
- Users can inspect the data in a text editor.

### Limitations

- Does not naturally represent nested objects; complex data needs multiple files or additional conventions.
- CSV lacks a uniform data-type schema. Values are usually text, and the application must convert and validate numbers, dates, booleans, and nulls.
- Different systems may use commas, semicolons, tabs, differing quote rules, newlines, and headers.
- CSV does not inherently distinguish empty strings, null values, missing fields, and the literal text `NULL` without an explicit convention.
- Data containing newlines, delimiters, or quotes requires a compliant parser; splitting lines with `readLine()` and `split(",")` is not a complete CSV parser.

### Dialect and Quoting

Before exchanging CSV, agree on:

- Delimiter: comma, semicolon, or another character.
- Quote character and how internal quotes are escaped.
- Whether a header is present; column names and order.
- Charset, typically UTF-8, with explicit BOM conventions if any.
- Newline rules and handling fields containing newlines inside quotes.
- Date/time formats, timezone, decimal separator, and boolean representation.
- How null, empty strings, and missing fields are represented.

Do not assume every `.csv` file uses the same dialect. Files exported from spreadsheets may use `;` as a delimiter depending on locale. Use a proven CSV library to parse and serialize; never split manually with `String.split` when fields may contain quotes or delimiters.

### Example: Reading CSV

Using Apache Commons CSV, you can configure delimiter, header, and quoting according to the data contract. The snippet below iterates through records; the exact library version should be chosen and pinned in the project's dependency management:

```java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Files;
import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVParser;
import org.apache.commons.csv.CSVRecord;

void importCustomers(Path path) throws IOException {
    CSVFormat format = CSVFormat.RFC4180.builder()
            .setHeader()
            .setSkipHeaderRecord(true)
            .build();

    try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
         CSVParser parser = CSVParser.parse(reader, format)) {
        for (CSVRecord row : parser) {
            String id = row.get("customer_id");
            String name = row.get("display_name");
            boolean active = Boolean.parseBoolean(row.get("active"));
            validateCustomer(id, name, active);
            saveCustomer(id, name, active);
        }
    }
}
```

`validateCustomer` and `saveCustomer` are defined by the application. `Boolean.parseBoolean` returns `true` only for case-insensitive `"true"`; invalid input such as `"yes"` becomes `false`, so for untrusted inputs check allowed values before converting types. Likewise, parse numbers and dates using an explicit locale/format rather than host defaults.

### CSV Risk When Opened in Spreadsheets

Some spreadsheet programs interpret cells beginning with `=`, `+`, `-`, or `@` as formulas. If CSV contains user-supplied data and is opened in a spreadsheet, CSV formula injection can occur. When exporting for users, apply a policy to neutralize dangerous values appropriate for the target tool; do not silently alter the canonical stored data.

## 4. Custom Formats: Controlling Byte Structure

A custom format is a data structure designed by the application, typically binary or text with a custom grammar. It fits when standard formats fail to meet access-pattern, size, speed, compactness, or specialized compatibility requirements.

A binary format might begin with a header:

```text
+----------------+----------------+----------------+----------------+
| Magic (4 byte) | Version (2 B)  | Flags (2 B)    | Record count   |
+----------------+----------------+----------------+----------------+
| Index offset / metadata                                            |
+--------------------------------------------------------------------+
| Record 0 | Record 1 | Record 2 | ...                               |
+--------------------------------------------------------------------+
```

The header helps identify the file and choose the right parser version. Fields can hold format version, byte order, record count, index position, checksums, or flags. Exactly document lengths, numeric types, signed/unsigned semantics, byte order, encoding, and compatibility rules.

### Advantages

- Full control over byte layout, offsets, sizes, and encoding.
- Optimizable for fixed-size records, positional I/O, or updating specific regions.
- Reduces overhead compared to JSON/CSV in some workloads.
- Can directly embed checksums, sequence numbers, compression, or indexes.
- Fits large datasets requiring partial reads without parsing the entire file.

### Limitations

- Must design and maintain parser, serializer, validation, versioning, and debugging tools yourself.
- Easy to introduce compatibility bugs when changing layout without versioning.
- Hard to inspect visually and hard to exchange with systems lacking the corresponding library.
- A buggy parser can allocate excessively or read wrong offsets if inputs are not validated.
- Requires testing across multiple application versions and legacy data.

### Fixed-Length Records

If every record has the same size, offsets can be computed directly:

\[
\text{offset}(i) = \text{headerSize} + i \times \text{recordSize}
\]

For example, with a 32-byte header and 64-byte records: record 0 starts at offset 32, record 1 at offset 96, record 2 at offset 160. `FileChannel.read(buffer, offset)` can read the target record without scanning earlier records.

The strength is simple random access and minimal metadata overhead. The limitation is that variable-length fields must be capped or padded; adding fields can change record size and require migration or a new version.

### Variable-Length Records

For records of varying lengths, a length prefix can be used:

```text
+----------------+-----------------------------------------+
| Length (4 B)   | Payload (Length bytes)                 |
+----------------+-----------------------------------------+
| Length (4 B)   | Payload (Length bytes)                 |
+----------------+-----------------------------------------+
```

A length prefix lets the parser know record boundaries and skip unneeded fields or payloads. Always validate length before allocating: non-negative, within configured limits, within remaining file bytes, and free of integer overflow when calculating offsets.

If random access to variable-length records is needed, maintain an index mapping record ID or ordinal to offset. An index can be rebuilt by scanning the file, but if stored separately it must be published and backed up consistently with the payload.

## 5. Example: Length-Prefixed Binary Records

The following example writes UTF-8 records, placing the byte length before each payload. It uses `DataOutputStream` to write big-endian integers and payloads; on read, it validates length before allocating arrays.

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeRecords(Path path, Iterable<String> records) throws IOException {
    try (DataOutputStream out = new DataOutputStream(
            new BufferedOutputStream(Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE)))) {
        for (String record : records) {
            byte[] payload = record.getBytes(StandardCharsets.UTF_8);
            if (payload.length > 1_000_000) {
                throw new IOException("Record exceeds maximum size");
            }
            out.writeInt(payload.length);
            out.write(payload);
        }
    }
}

void readRecords(Path path) throws IOException {
    try (DataInputStream in = new DataInputStream(
            new BufferedInputStream(Files.newInputStream(path)))) {
        while (true) {
            int firstByte = in.read();
            if (firstByte == -1) {
                break; // Clean EOF at record boundary
            }
            byte[] remainingHeader = new byte[3];
            try {
                in.readFully(remainingHeader);
            } catch (EOFException truncatedHeader) {
                throw new IOException("Truncated record length header", truncatedHeader);
            }
            int length = (firstByte << 24)
                    | ((remainingHeader[0] & 0xff) << 16)
                    | ((remainingHeader[1] & 0xff) << 8)
                    | (remainingHeader[2] & 0xff);

            if (length < 0 || length > 1_000_000) {
                throw new IOException("Invalid record length: " + length);
            }

            byte[] payload = new byte[length];
            try {
                in.readFully(payload);
            } catch (EOFException truncated) {
                throw new IOException("Truncated record payload", truncated);
            }

            String record = new String(payload, StandardCharsets.UTF_8);
            processRecord(record);
        }
    }
}
```

`processRecord` is defined by the application. The example reads the first header byte separately to distinguish a clean EOF at a record boundary from a truncated header; the remaining three bytes must be read completely. The byte shift assembly interprets length as big-endian, matching `DataOutputStream.writeInt()`.

`new String(payload, UTF_8)` replaces invalid UTF-8 byte sequences with replacement characters. If the format requires rejecting malformed encodings, use `StandardCharsets.UTF_8.newDecoder()` with `CodingErrorAction.REPORT` for both malformed input and unmappable characters, and handle `CharacterCodingException`.

This illustrative format lacks a magic number, format version, checksum, or commit mechanism. Do not use this prototype as-is for critical data without adding those safeguards. If the process stops after writing length but before writing the full payload, the reader detects a truncated record and must apply a recovery policy.

## 6. Random Access and Indexing

JSON and CSV are typically streamed from start to finish. Near-random access can be achieved using a secondary index, but the index and payload must be designed as a consistent unit.

Common approaches include:

- **Fixed-size records**: compute offset directly from ordinal; fits when all records share the same size.
- **Offset index**: store `recordId -> offset, length`; reader looks up the index and reads payload at offset.
- **Sparse index**: store offsets every N records; reader jumps to the nearest point and scans a short range.
- **Partitioning**: split data by date, tenant, or key; locate the right file before scanning.
- **Sidecar index**: store index separately so it can be rebuilt; must link version/checksum or generation with the payload.

Example positional read for fixed-size records:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

byte[] readFixedRecord(FileChannel channel, long index,
                       int headerSize, int recordSize) throws IOException {
    if (index < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record coordinates");
    }

    long offset;
    try {
        offset = Math.addExact(headerSize,
                Math.multiplyExact(index, (long) recordSize));
    } catch (ArithmeticException overflow) {
        throw new IOException("Record offset overflow", overflow);
    }

    ByteBuffer buffer = ByteBuffer.allocate(recordSize)
            .order(ByteOrder.BIG_ENDIAN);
    long position = offset;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, position);
        if (count < 0) {
            throw new EOFException("Record is outside the file");
        }
        if (count == 0) {
            throw new IOException("Read made no progress");
        }
        position += count;
    }
    return buffer.array();
}
```

The example assumes `channel` is open for reading and the record layout is fixed. `Math.multiplyExact` and `Math.addExact` catch arithmetic overflow when computing offsets. Real applications must also verify that `index` is below the published record count, validate the header, and ensure the file is not modified while reading.

When using JSON or CSV and fast record access is needed, you can build a sidecar index storing the byte offset of each record. However, never calculate offsets using Java character counts: UTF-8 uses variable bytes per character. A CSV parser must also understand quotes and newlines inside fields, so physical lines cannot always be treated as individual CSV records. Indexes must be constructed using the exact parser and encoding rules of the format.

## 7. Append-Only and In-Place Updates

Formats suitable for append-only workloads differ from those suited to random updates.

| Format | Append Record | Modify a Mid-File Record | Notes |
|---|---|---|---|
| JSON document (object/array) | Inconvenient; usually requires rewriting structure | Usually requires parsing and re-serializing | Good for small/medium snapshots. |
| NDJSON | Convenient when writing one JSON value per line | Usually requires rewriting or creating a new generation | Suits sequential event logs; must handle truncated last line. |
| CSV | Convenient when appending rows in the right dialect | Usually requires rewriting file or partition | Header written once; records may embed newlines in quotes. |
| Binary length-prefixed | Convenient for appending at the end | Not simple if size changes | Supports sequential scanning and truncated-tail detection. |
| Binary fixed-size | Can append new slots | Can overwrite fixed-offset slots | Fits positional I/O, but requires locking and commit protocol. |

### Append Does Not Automatically Guarantee Concurrency Safety

Two processes appending simultaneously can interleave writes or create incomplete records depending on open mode, provider, and write sizes. `StandardOpenOption.APPEND` is neither an inter-process lock nor a transaction across multiple write calls for a single record. With multiple writers, use a single writer, a stable lock file, or a queue/coordination protocol.

### Updating via New Generations

For large JSON documents or CSV files, a safe approach is writing a new version to a temporary file, validating content, calling force as required, and replacing the active file via atomic move if supported by the provider. For large datasets, write new partitions or generations rather than rewriting the entire store. Keep the prior version for rollback and apply retention after old readers finish.

For binary formats allowing positional record overwrites, a positional write can still write partially before failing. If a record spans multiple fields or regions, checksums, sequence/versions, commit markers, journals, or copy-on-write are needed so readers never accept half-old, half-new state.

## 8. Schema Evolution and Version Compatibility

Data on disk can outlive the application version that created it. Therefore, a format must identify its version and define rules when schemas change.

### JSON

- Adding optional fields is usually compatible if older readers ignore unknown fields.
- Renaming or changing field types can break old or new readers.
- Define default values when fields are missing and distinguish missing from `null`.
- Use `formatVersion` or a schema identifier to select the right migration or parser.

### CSV

- Adding, removing, or reordering columns breaks position-based readers.
- Headers support column-name mapping, though column names still need versioning and alias rules.
- Dates, decimals, booleans, and nulls must have explicit formats.
- Version info can live in the filename, companion metadata, or a dedicated metadata line per agreed dialect.

### Custom Formats

- Use a magic number to identify file type and a version to select layout.
- Specify byte order, numeric widths, signedness, charset, and alignment.
- Reserve flags or extension fields if evolution is expected.
- Readers must reject unsupported versions with a clear error rather than guessing layout.
- Provide migrations that produce new generations and keep old copies during rollback windows.

Never reuse a version number for two different layouts. If a change causes readers to interpret bytes differently, increment the format version or introduce a new schema identifier.

## 9. Validation, Integrity, and Input Safety

A syntactically valid file is not guaranteed to be valid business data. Every read path should apply appropriate validation layers:

1. **Resource limits**: file size, record count, string lengths, JSON nesting depth, column count, and payload size.
2. **Structure**: JSON parses cleanly; CSV matches expected header/column counts; binary has valid magic, version, length, and offsets.
3. **Data types**: numbers in range, dates/times formatted properly, valid charset, enums in allowed sets.
4. **Business rules**: unique IDs, valid references, legal states, and satisfied invariants.
5. **Integrity**: file size and checksum/hash match a trusted manifest or header.

Never trust lengths, offsets, or record counts read from a file prior to validation. Do not allocate arrays for arbitrary lengths. For JSON, enforce depth and token limits if the library supports them. For CSV, cap field lengths and column counts. Across all formats, handle encoding errors according to a defined policy.

Checksums like SHA-256 detect bytes differing from a reference digest. If someone modifying the payload can also update the manifest containing the digest, hashing does not prove origin. When tamper-resistant authentication is required, use HMAC or digital signatures with separately protected keys.

## 10. Durable Writing and Format-Specific Recovery

The format dictates how truncated records are detected and how reading resumes after failure:

| Format | Signals to Detect Errors | Common Recovery Strategy |
|---|---|---|
| JSON document | Parser hits EOF/syntax error; missing closing brace or required fields | Retain old snapshot; write new copy to temp and publish after validation. |
| NDJSON | Last line fails to parse or lacks required terminating newline | Accept only complete lines; quarantine/truncate tail per policy. |
| CSV | Final row missing columns, unclosed quote, or invalid type | Retain prior valid rows if allowed; log row error and re-ingest from checkpoint. |
| Binary length-prefixed | Length header present but payload lacks bytes | Stop at last complete record; verify checksum/commit marker. |
| Binary fixed-size | File length mismatches header/count or record checksum fails | Skip/quarantine bad record, recover from journal/backup or prior generation. |

For snapshots, write to a temporary file on the same filesystem, close/force, verify, and publish with atomic move if supported. For append logs, enforce record boundaries, sequence numbers, and commit detection. Across multiple files such as payload and index, use a manifest or generation pointer to publish them as a consistent bundle; two separate move calls do not form an atomic transaction.

## 11. Workload Selection Matrix

| Workload | Starting Choice | Why | What to Add |
|---|---|---|---|
| Small, nested app configuration | JSON document | Readable, easy to review, supports nesting | Schema/version, validation, temp write and publish. |
| Report export for spreadsheets | CSV | Widely supported for tabular data | Dialect, UTF-8, quoting, null and formula injection policy. |
| Append-only event log, sequential read | NDJSON | Independent events, easy line-by-line handling | Sequence IDs, truncated-tail handling, writer coordination and rotation. |
| Large tabular data import/export | Streaming CSV | Avoids keeping entire file in heap | Standards-compliant parser, field limits, checkpoints, row-level errors. |
| Small/medium object snapshot | JSON document | Self-describing, easy to debug | Atomic publish, checksums, and backups. |
| Fixed-size records, index access | Binary fixed-size | Direct offset math, positional I/O | Header/version, bounds checks, locks, and commit protocol. |
| Variable-length records, sequential scan | Binary length-prefixed | Parser finds each record's boundary | Length limits, checksum, version, and tail recovery. |
| Large data, key-based lookup | Binary or container + index | Reads targeted regions instead of full parsing | Consistent index, generation, checksum, and rebuild strategy. |
| Cross-system exchange with untrusted peers | Contracted JSON or CSV | Broad ecosystem support | Schema contract, encoding, compatibility tests. |

These are starting points. If a common format meets the workload at acceptable cost, prefer it to minimize maintenance burden. Build a custom format only for concrete requirements that standard formats cannot satisfy well.

## 12. Decision Workflow

1. **Describe access patterns**: whole-file read, sequential scan, append, random access, or in-place update.
2. **Set bounds**: file size, record count, field lengths, and max memory.
3. **Identify consumers**: Java-only or multiple systems, languages, and spreadsheet tools.
4. **Choose structure**: JSON document/NDJSON, CSV with an explicit dialect, or custom binary/text format.
5. **Define schema**: field names, types, encoding, version, and compatibility rules.
6. **Define failure behavior**: truncated records, invalid fields, checksum mismatches, unsupported versions, and recovery behavior.
7. **Define writes**: truncate/append/positional updates, atomic publish, force, and concurrency locks.
8. **Measure on realistic workloads**: throughput, latency, heap, CPU, disk usage, and recovery time.
9. **Test legacy and new data**: migrations, rollbacks, multi-version readers/writers, and backup restores.

## 13. Common Mistakes

### Using `split(",")` to Parse CSV

CSV fields can contain delimiters, quotes, and newlines. Use a dialect-compliant parser rather than manual string splitting.

### Parsing Huge JSON into an Object Graph

For large datasets, this causes heavy heap pressure. Use a streaming parser or NDJSON if the data model allows.

### Treating NDJSON as a JSON Array

NDJSON consists of independent JSON values, one per line. Parse line by line and define handling for the final line.

### Using CSV for Nested Data Without a Contract

CSV has no object/array hierarchy. If JSON must be embedded in a cell or split across related files, explicitly document schemas and relationships.

### Designing a Custom Binary Format Just to Save a Few Bytes

Custom formats entail parsers, versioning, migrations, debugging tools, and compatibility tests. Choose them only for measurable gains or genuine access-pattern requirements.

### Failing to Version the Format

New code can misread old bytes or vice versa. Put a format version in the header/manifest and reject unsupported versions.

### Assuming Append Is Atomic

Appending does not automatically solve concurrent writers, partial records, or crashes. You need locks/writer coordination and incomplete-record detection.

### Trusting Unprotected Checksums

A checksum stored next to a payload can be modified alongside the payload. Use a trusted digest source or MAC/signatures when authentication is required.

## 14. Testing Formats and Access Patterns

Create sample datasets with expected outcomes and test:

- Empty files, single records, many records, and files near size limits.
- Vietnamese Unicode, non-BMP characters, commas, quotes, newlines, and empty strings.
- JSON missing fields, extra fields, wrong types, excessive nesting, and truncated JSON.
- CSV missing/extra columns, unclosed quotes, embedded delimiters, embedded newlines, and differing dialects.
- Binary invalid magic, unsupported versions, negative/oversized lengths, offset overflows, and truncated payloads.
- Two writers appending concurrently, crash mid-record, and startup retry.
- Old readers reading new data, new readers reading old data, and migration/rollback.
- Checksum mismatches, out-of-sync indexes, backup/restore, and recovery of prior generations.

Benchmarks must use identical data and identical business operations. Measure parse/serialize times, read/write I/O, heap, CPU, storage footprint, and force cost if enabled. Do not compare deserializing an entire JSON file against reading a single binary field and conclude binary is always faster; workloads must be equivalent.

## Practice Exercise

Design an event store containing `eventId`, `eventType`, `occurredAt`, and `payload`. Implement three variants: a JSON document containing an array, NDJSON with one event per line, and CSV for flat fields. Measure sequential read performance, append performance, and memory usage with the same number of events.

Next, design a length-prefixed binary format with a magic number and format version. Write a Java writer/reader, validate length before allocating, detect a truncated trailing record, and compute a payload checksum. Add an index mapping `eventId` to offset to read a single event without scanning the entire file.

Finally, simulate a crash mid-append, a schema change, and a restore from backup. Produce a decision matrix stating which format fits each access pattern, memory constraint, interoperability need, maintenance cost, and recovery procedure.
