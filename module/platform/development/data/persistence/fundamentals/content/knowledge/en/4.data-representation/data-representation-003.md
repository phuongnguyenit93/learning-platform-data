# Text Formats, Binary Formats, and Record Structure

## 1. From Java Objects to Durably Persistable Data

An `Order` object living on the JVM heap does not automatically survive after the application stops. To save it, the system must transform business-meaningful state into **a representation that can be written, read, and reinterpreted**. That representation might be UTF-8 text, a binary byte sequence, columns in a relational table, or records in a log file.

This lesson belongs to the **Data Representation** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. The focus is understanding how choices of **text formats, binary formats, and record structure** affect data accuracy, schema design, queries/indexes, Java persistence boundaries, transactions, write/read failures, concurrency, security, backups, and performance.

Let us start with a practical question:

> When writing `"Order paid"` today, how can another application or next year's software version accurately read the **ID**, **amount**, **timestamp**, and **status** of that same order?

If the format fails to specify charset, numeric types, record delimiters, and schema version, the exact same byte sequence can be interpreted differently.

### Running Scenario

Suppose order `42` has status `PAID`, total `125000.50 VND`, creation time `2026-11-21T09:30:00Z`, and note `"Giao hàng: Hà Nội"`. The Java application needs to:

1. Save the order in a transactional DB for business processing.
2. Export data to a reporting service in text or binary form.
3. Write an event record to an outbox in the same transaction as the state transition.
4. Retain the ability to read old data after new fields are added to the schema.
5. Detect truncated, misencoded, or out-of-bounds data before using it.

Four aspects must be separated cleanly:

| Concept | Question It Answers | Example |
| --- | --- | --- |
| Data model | What are the entities, relationships, and rules? | An order has an ID, status, and amount |
| Schema | Which fields, which types, required or optional? | `id: long`, `total: decimal`, `status: enum` |
| Format/encoding | How are values turned into bytes? | UTF-8 JSON, length-prefixed binary record |
| Storage mechanism | Where are bytes or fields placed and durably written? | PostgreSQL table, object storage, log file |

**Format alone does not determine transactional correctness.** JSON does not automatically guarantee atomicity; binary does not automatically guarantee durability; choosing a good schema does not replace DB concurrency controls.

## 2. Basic Units: Bytes, Characters, Fields, and Records

### 2.1. Bytes Are Not Characters

Computers store and transmit **bytes**. Text requires a **character encoding** to map characters to bytes.

For example, the string `"Hà Nội"` contains Unicode characters; when UTF-8 encoded, some characters occupy more than one byte. Writing in UTF-8 and reading with another encoding causes display corruption. Never use `String.length()` to compute exact byte allocation size: `String.length()` counts Java UTF-16 code units, not Unicode code points or UTF-8 bytes.

```java
import java.nio.charset.StandardCharsets;

String text = "Hà Nội";
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

System.out.println(text.length());  // UTF-16 code unit count
System.out.println(bytes.length);   // actual byte count in UTF-8
```

For text exchanged across systems, UTF-8 is typically a convenient default; **the encoding name must be stated in the data contract**. When reading legacy data with an unknown encoding, do not guess and silently overwrite the original data.

### 2.2. Fields, Records, and Record Sets

- **Field:** a meaningful data element, such as `orderId` or `total`.
- **Value:** the content of a field at a point in time, such as `42`.
- **Record:** a group of fields describing one logical unit, such as an order.
- **Record set:** multiple orders in a DB table, CSV file, NDJSON stream, or sequence of binary frames.
- **Metadata:** information that aids reading and managing records: schema version, timestamp, units, checksum, data source, or partition key.

A Java object, a SQL row, and a file record **do not inherently share the same structure**. In Java, a property may be `BigDecimal`; in the DB it may be `NUMERIC(18,2)`; in JSON, to prevent rounding across heterogeneous consumers, the system might choose the string `"125000.50"`.

### 2.3. Visualizing the Encoding and Decoding Flow

```mermaid
flowchart LR
    A[Java business object] --> B[Validate schema and invariants]
    B --> C[Encoder/Serializer]
    C --> D[Bytes per format and version]
    D --> E[(DB, file, or object store)]
    E --> F[Decoder/Deserializer]
    F --> G[Validate length, schema, integrity]
    G --> H[Readable value in application]
```

On the read path, if data is malformed or fails validation, **fail in a controlled manner**. Never construct a "plausible-looking" business object from bad bytes by auto-filling default values for missing fields.

## 3. Text Representation: Human-Readable, Yet Rules Are Mandatory

Text formats contain characters encoded under an agreed charset. Their big advantage is that operators can inspect them with familiar tools and trace them easily in logs, HTTP payloads, or export files. The trade-off is the cost of parsing, handling special characters, and converting back into typed values.

### 3.1. JSON — Records with Named Fields

A JSON representation for an order:

```json
{
  "schemaVersion": 1,
  "orderId": 42,
  "status": "PAID",
  "currency": "VND",
  "total": "125000.50",
  "createdAt": "2026-11-21T09:30:00Z",
  "note": "Giao hàng: Hà Nội",
  "discountCode": null
}
```

Several decisions are explicit here:

- `schemaVersion` identifies the data interpretation contract.
- `orderId` is an integer identifying the order; numbers exceeding the safe integer range of certain consuming environments may require a different representation convention.
- `total` is emitted as a **decimal string** to avoid precision loss when consumers use binary floating-point. The contract must require parsers to convert that string into an exact decimal type.
- `currency` is separated from `total`. Software must never infer currency from the server's environment.
- `createdAt` uses ISO 8601 with `Z` denoting UTC, eliminating ambiguity of timezone-less timestamps.
- `discountCode: null` differs from `discountCode` being completely absent if the contract defines those two cases differently.

JSON supports nested objects and arrays, making it well-suited for API payloads or events. However, field names and enum values are part of the contract. Changing `status` from `"PAID"` to `"SETTLED"` without compatible reading logic can break older consumers.

### 3.2. CSV — Flat Tabular Records

```csv
order_id,status,currency,total,created_at,note
42,PAID,VND,125000.50,2026-11-21T09:30:00Z,"Giao hàng: Hà Nội"
43,NEW,VND,0.00,2026-11-21T10:00:00Z,"Người nhận nói: ""gọi trước"""
```

CSV is useful for exchanging tabular data and importing/exporting via spreadsheets. Even so, it carries less type metadata than JSON; `42` could be a number or a string, and `2026-11-21T...` remains plain text until converted by a parser.

CSV also has rules that are easily overlooked:

- Commas inside fields must be enclosed in quotes per the dialect.
- Double quotes inside a quoted field are typically doubled.
- Quoted fields can contain **literal newlines**, so **one file line is not necessarily one CSV record**.
- Delimiter, charset, newline style, null marker, and headers must be specified, especially across systems.
- When exporting CSV for spreadsheet programs, user data starting with characters interpreted as formulas can create *CSV formula injection* risks. Handle according to the consuming application and export policy.

Never assemble a CSV record with `String.join(",")` if values might contain delimiters, quotes, or newlines. Use a CSV library with an explicitly configured dialect.

### 3.3. NDJSON — Multiple JSON Records One per Line

```jsonl
{"orderId":42,"status":"PAID","total":"125000.50"}
{"orderId":43,"status":"NEW","total":"0.00"}
```

NDJSON (*newline-delimited JSON*) dictates that each line is an independent JSON value; newlines inside string values must be escaped as `\n` rather than creating physical line breaks mid-record. It works well for structured logs, streaming, and batch ingestion because you do not have to load an entire JSON array into memory.

However, a file can end mid-line if a process crashes while writing. Readers must detect incomplete trailing lines and distinguish valid records from malformed ones. If detecting dropped middle records or guaranteeing ordering is required, include sequence numbers, record IDs, and clear write/recovery protocols.

### 3.4. XML, YAML, and Custom Text Formats

XML provides namespaces, attributes, tree structures, and a schema/validation ecosystem; it sometimes fits enterprise contracts or legacy integrations. Parsers must be hardened against untrusted XML, especially external entity mechanisms. YAML is readable for configuration files, but has complex syntax and typing rules; do not assume it is an optimal production data-interchange format in all cases.

An ad-hoc format like `id|status|total` only looks simple at first. Once data contains `|`, newlines, escape characters, or new fields, parsing becomes ambiguous unless escaping, framing, and versioning are explicitly defined.

## 4. Binary Representation: Bit/Byte Conventions and Schemas Are Mandatory

Binary formats encode values directly into bytes under deterministic rules without turning everything into human-readable text. For instance, a 64-bit integer, an epoch timestamp, and a string length can be written as bytes at well-defined positions.

**Binary does not mean security encryption.** Anyone with file read access who knows the format can still decode it. If confidentiality is required, design encryption, key management, and access controls separately. Likewise, **binary does not automatically guarantee smaller size or faster speed** than text in every scenario; size and speed depend on schema, data, libraries, compression, and read patterns.

### 4.1. Numeric Types and Byte Order

| Concern | What Must Be Specified | Common Pitfall |
| --- | --- | --- |
| Integer | 8/16/32/64-bit width, signed or unsigned | Overflow when converting between `long` and `int` |
| Endianness | Big-endian or little-endian for multi-byte numbers | Reading the same four bytes as a different value |
| Exact decimal | Scale and unscaled integer, or defined decimal format | Using `double` for money and accumulating errors |
| Floating point | IEEE 754 standard if used, handling of NaN/Infinity | Two systems disagreeing on special values |
| Timestamp | Seconds/milliseconds/microseconds unit, epoch origin, UTC vs. timezone | Off by 1,000x or timezone drift |
| String | Encoding, byte count, length and null conventions | Splitting mid-character in multi-byte UTF-8 |
| Boolean/enum | Value codes and unknown states | Misinterpreting a newly added enum value |

For example, `DataOutputStream.writeLong(...)` in Java writes 8 bytes in big-endian. `ByteBuffer` also defaults to big-endian but can be switched via `order(ByteOrder.LITTLE_ENDIAN)`. Writers and readers must share the **same contract**, rather than relying on hardware default byte order.

For currency, a common approach is using integer minor units **when currency rules allow**; another is writing decimals as `unscaledValue` and a bounded `scale`. Currency codes and rounding rules must be specified. Never assume every currency has two decimal places.

### 4.2. Fixed Layout, Length-Prefixed Fields, and TLV

A binary record may use:

- **Fixed layout:** every field sits at a fixed offset and width. Direct reads are fast, but adding fields or variable-length strings is hard.
- **Length-prefixed:** a byte count precedes a string or byte block, allowing the parser to find its end.
- **Tagged fields/TLV:** field *tag*, *length*, *value*; typically supports skipping unknown fields and smoother schema evolution when well-designed.
- **Schema-driven encoding:** writers and readers share an externally managed schema; saves bytes by omitting repeated field names in every record.

Writing `id` followed immediately by `title` without storing `title`'s length or a defined terminator leaves the reader unable to tell where the record ends.

### 4.3. Common Binary Formats

| Format / Format Family | Typical Characteristics | Typical Use Cases |
| --- | --- | --- |
| Protocol Buffers | Numbered fields, schema describes messages, supports skipping unknown fields via wire types | Service-to-service communication and compact message storage |
| Apache Avro | Schema-based encoding; commonly uses writer/reader schema resolution for evolving data | Events, data files, pipelines |
| Apache Parquet | Columnar format, per-column compression/encoding and metadata for selective column scans | Batch analytics over large datasets |
| Custom binary record | Full control over layout, headers, and versioning | Internal protocols with specialized requirements |

Using a maintained library and documented format is usually safer than inventing a complex wire format. Even with standard libraries, however, you must define schema evolution rules, compatibility levels, size limits, read permissions, and recovery strategies.

## 5. Structure of a Reliable Binary Record

For files containing multiple records, a reader must know **where a record starts**, **which version it belongs to**, **how long it is**, and **whether it was corrupted during writing or transit**.

An illustrative frame:

```text
+--------------------+----------------------+-----------------------+
| Header             | Payload              | Next record ...       |
+--------------------+----------------------+-----------------------+

Header (14 bytes):
  magic             4 bytes   "DPF1"
  schemaVersion     2 bytes   unsigned, big-endian
  payloadLength     4 bytes   signed int, big-endian; bounded before allocation
  payloadCrc32c     4 bytes   CRC32C of payload

Version 1 payload:
  id                8 bytes   signed long, big-endian
  statusCode        4 bytes   signed int, big-endian
  updatedAtMillis   8 bytes   signed long, epoch milliseconds UTC
  titleByteLength   4 bytes   signed int, big-endian
  title             N bytes   UTF-8
```

Total length for a `title` of N bytes is `14 + 24 + N` bytes. This example has no padding, no line delimiters, and no null support; supporting nulls requires an explicit convention. `magic` only helps identify the frame type; it does not authenticate the data source.

Required checks:

1. `magic` matches the expected value.
2. `schemaVersion` is supported by the program.
3. `payloadLength` is non-negative and within configured limits.
4. Exactly the declared number of payload bytes is available; truncated files must error.
5. Payload CRC32C matches the header value.
6. Field types and string lengths are valid and do not overflow the payload.
7. UTF-8 strings decode cleanly and data satisfies business constraints.
8. No undefined trailing bytes remain inside the payload.

**CRC32C detects accidental data corruption, not cryptographic tampering.** Anyone able to modify the content can also recompute the CRC. For tamper-resistant data, use authentication mechanisms such as digital signatures or MACs with proper key management.

## 6. Java Example: Writing and Reading a Versioned, Length-Checked, Checksummed Binary Record

This example uses standard Java 17 classes with no external serialization libraries. It constructs a frame in memory before writing; this suits **small records with clear bounds**. For large payloads, use streaming/chunking to avoid holding everything in RAM.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.zip.CRC32C;

record TicketRecord(
        long id,
        int statusCode,
        long updatedAtEpochMillis,
        String title
) {}

public final class TicketBinaryCodec {
    private static final int MAGIC = 0x44504631; // ASCII "DPF1"
    private static final int VERSION = 1;
    private static final int MAX_TITLE_BYTES = 64 * 1024;
    private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

    private TicketBinaryCodec() {}

    public static void write(TicketRecord record, OutputStream stream)
            throws IOException {
        Objects.requireNonNull(record, "record");
        Objects.requireNonNull(stream, "stream");
        Objects.requireNonNull(record.title(), "title");

        if (record.id() <= 0 || record.statusCode() < 1
                || record.statusCode() > 3) {
            throw new IllegalArgumentException("Invalid business field");
        }

        byte[] titleBytes =
                record.title().getBytes(StandardCharsets.UTF_8);
        if (titleBytes.length > MAX_TITLE_BYTES) {
            throw new IOException("Title exceeds limit");
        }

        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream payloadWriter = new DataOutputStream(buffer);
        payloadWriter.writeLong(record.id());
        payloadWriter.writeInt(record.statusCode());
        payloadWriter.writeLong(record.updatedAtEpochMillis());
        payloadWriter.writeInt(titleBytes.length);
        payloadWriter.write(titleBytes);
        payloadWriter.flush();

        byte[] payload = buffer.toByteArray();
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IOException("Payload exceeds limit");
        }

        CRC32C crc = new CRC32C();
        crc.update(payload, 0, payload.length);

        DataOutputStream writer = new DataOutputStream(stream);
        writer.writeInt(MAGIC);
        writer.writeShort(VERSION);
        writer.writeInt(payload.length);
        writer.writeInt((int) crc.getValue());
        writer.write(payload);
        writer.flush();
    }

    public static TicketRecord read(InputStream stream)
            throws IOException {
        Objects.requireNonNull(stream, "stream");
        DataInputStream reader = new DataInputStream(stream);

        if (reader.readInt() != MAGIC) {
            throw new IOException("Invalid magic");
        }

        int version = reader.readUnsignedShort();
        if (version != VERSION) {
            throw new IOException("Unsupported version " + version);
        }

        int payloadLength = reader.readInt();
        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
            throw new IOException("Invalid payload length");
        }

        int expectedChecksum = reader.readInt();
        byte[] payload = new byte[payloadLength];
        reader.readFully(payload); // EOFException if truncated

        CRC32C crc = new CRC32C();
        crc.update(payload, 0, payload.length);
        if ((int) crc.getValue() != expectedChecksum) {
            throw new IOException("Checksum mismatch");
        }

        DataInputStream fields =
                new DataInputStream(new ByteArrayInputStream(payload));
        long id = fields.readLong();
        int status = fields.readInt();
        long updatedAt = fields.readLong();
        int titleLength = fields.readInt();

        if (id <= 0 || status < 1 || status > 3) {
            throw new IOException("Invalid business field");
        }
        if (titleLength < 0 || titleLength > MAX_TITLE_BYTES
                || titleLength > fields.available()) {
            throw new IOException("Invalid title length");
        }

        byte[] titleBytes = new byte[titleLength];
        fields.readFully(titleBytes);
        if (fields.available() != 0) {
            throw new IOException("Trailing bytes in payload");
        }

        String title;
        try {
            title = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(titleBytes))
                    .toString();
        } catch (CharacterCodingException ex) {
            throw new IOException("Title is not valid UTF-8", ex);
        }

        return new TicketRecord(id, status, updatedAt, title);
    }
}
```

### What the Example Demonstrates

- `DataOutputStream` and `DataInputStream` use big-endian for numeric types; writer and reader share the same rule.
- `DataOutputStream.writeUTF` **is not used** here because it applies Java's *modified UTF-8* with its own length convention, differing from standard UTF-8 in this contract.
- The reader checks lengths **before allocating**. Without bounds, a forged header claiming gigabytes could exhaust memory.
- `readFully` reads the exact byte count or throws an error; never assume a single `InputStream.read` call receives all bytes.
- UTF-8 is decoded in strict error-reporting mode for invalid bytes rather than silently substituting replacement characters.
- The codec does not close the caller-provided `stream`. The caller manages file/connection lifecycle, closing, and data syncing per policy.
- The writer currently uses `String.getBytes(UTF_8)`, which may replace invalid UTF-16 surrogates in input. If the contract requires **never silently altering data**, the writer should also use a `CharsetEncoder` with `CodingErrorAction.REPORT`, matching the decoder policy.
- The codec actively rejects versions other than `1`. When supporting old/new versions is needed, write explicit decoding logic per version rather than loosely interpreting remaining bytes.

This example only illustrates **frame encoding and verification**. It does not provide multi-frame corruption recovery, DB transactions, cryptographic encryption, or crash-safe durability across power loss.

### Using with Files

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("ticket-42.bin");

try (OutputStream out = Files.newOutputStream(file)) {
    TicketBinaryCodec.write(
            new TicketRecord(42, 2, 1795253400000L, "Đã tiếp nhận"),
            out);
}

try (InputStream in = Files.newInputStream(file)) {
    TicketRecord restored = TicketBinaryCodec.read(in);
    System.out.println(restored);
}
```

The timestamp in this example is an illustrative epoch milliseconds value; real applications should obtain it from `Instant`, such as `instant.toEpochMilli()`, and align units with the contract. Note that `Files.newOutputStream(file)` with default options can create or overwrite a file; **do not** use this same pattern to replace an important saved file while another service is reading without a safe file-replacement procedure.

## 7. Record Structure in Files: Identifying Boundaries and Recovery

A file containing multiple records can be organized in three common ways:

| Organization | Characteristics | Risks or Mitigations |
| --- | --- | --- |
| Text lines | Newline-delimited, e.g., NDJSON | Must escape newlines in values and detect truncated trailing lines |
| Length-prefixed frames | Header holds payload size, as in the binary example | A corrupted header can lose the offset of the next record |
| Append-only log | Appends new records/events without modifying old ones in place | Needs checkpoints, idempotency, compaction, and handling for a corrupted tail |

With an **append-only log**, state updates can be represented by new records:

```text
seq=100: ORDER_CREATED  orderId=42
seq=101: ORDER_PAID     orderId=42
seq=102: ORDER_REFUNDED orderId=42
```

Event records capture changes; current state is computed from the sequence of valid events. This is not a mandatory requirement of persistence; relational tables typically store **current state**, whereas event logs store **changes over time**. Relying on events to rebuild state requires additional schema design, ordering, reconciliation, and retention policies.

### 7.1. Power Loss or Crash Mid-Write

If a process dies after writing the header but before writing the full payload, the reader will encounter EOF or a checksum mismatch. In an append-only log, an **incomplete tail** can be identified and discarded during recovery, but only if the format and recovery procedure allow it; never silently drop a corrupted record in the middle of already-committed data.

A common approach for replacing a snapshot file:

1. Write the entire snapshot to a **temporary file on the same filesystem**.
2. Flush the contents and, when durability across power loss is required, sync to the storage device using an appropriate mechanism.
3. Verify that the temporary file is complete and passes format/checksum checks.
4. Replace the target filename using an atomic rename/move operation **if supported by the filesystem**; otherwise, use a fallback protocol.
5. When strict durability is needed, consider syncing directory/metadata according to OS and filesystem capabilities.

**Atomic rename does not equal durability across power loss.** Atomically swapping a filename while the system is running does not by itself prove data and metadata reached durable storage media. For transactional business workloads, using a DB with WAL and properly configured commits is usually better than building a custom transactional file store.

### 7.2. Ordering, Uniqueness, and Idempotency

If a consumer receives the same record again due to retries, a valid checksum only confirms the bytes are intact; it does not prove the record has not already been processed. You need a logical key such as `recordId` or `eventId` to prevent duplicate processing.

If processing order matters, include a `sequenceNumber` or entity version to detect missing or out-of-order events. Never rely solely on timestamps to infer global ordering across multiple machines.

## 8. Row-Oriented vs. Column-Oriented: Same Data, Different Read Patterns

**Record structure** also relates to how databases and storage formats arrange data.

### Row-Oriented Storage

```text
[order #42: id | status | total | created_at]
[order #43: id | status | total | created_at]
[order #44: id | status | total | created_at]
```

Row-oriented storage is convenient when applications fetch or update many fields of a specific order. Transactional databases typically support row-level reads/writes, indexes, MVCC, and transactions; the on-disk byte structure is an engine implementation detail—**do not infer a fixed physical layout from SQL column order**.

### Column-Oriented Storage

```text
[id:         42, 43, 44, ...]
[status:     PAID, NEW, ...]
[total:      125000.50, 0.00, ...]
[created_at: ..., ..., ...]
```

Column-oriented storage pays off when scanning many records while reading only a few fields, such as daily total revenue. Formats like Parquet carry per-column metadata and encoding, enabling strong analytics performance and compression across many datasets. However, frequent single-order updates are poorly suited to immutable columnar analytics files.

### Do Not Confuse Row/Column Layout with Text/Binary

UTF-8 JSON is text yet still holds a set of rows; Parquet is binary and column-oriented. A relational database can present identical SQL queries to users regardless of whether the engine implements row or column storage underneath. These are two **independent design axes**:

- Text vs. binary answers: **how does a value turn into bytes?**
- Row vs. column answers: **by what access unit are multiple values grouped?**

## 9. When Representing Data in a DB: Column Types Still Matter

Do not dump a JSON string into a single `TEXT` column simply because it is quick to create. For data requiring constraints, filtering, joins, indexes, and transactions, strongly typed columns generally allow the DB to validate and optimize much more effectively.

Example schema for orders:

```sql
CREATE TABLE orders (
    id         BIGINT PRIMARY KEY,
    status     VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    currency   CHAR(3) NOT NULL,
    total      NUMERIC(18, 2) NOT NULL CHECK (total >= 0),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
```

With Java/JDBC, map semantics accurately:

| Java Model | Typical SQL Type | When Exporting Text / Binary |
| --- | --- | --- |
| `long id` | `BIGINT` | Integer with documented range |
| `BigDecimal total` | `NUMERIC(18,2)` | Decimal string or scaled binary decimal |
| `String status` / stable-code enum | `VARCHAR` + `CHECK` / lookup table | String/code with documented allowed values |
| `Instant createdAt` | Corresponding point-in-time timestamp type | ISO 8601 UTC or epoch + unit |
| `String note` | `TEXT` | UTF-8 with defined null/length/escaping rules |
| Small binary data | `BYTEA` or `BLOB` per DB | Formatted and versioned bytes |

Note that PostgreSQL `TIMESTAMPTZ` stores an instant per engine rules and **does not preserve the original time zone name**. If preserving the user's chosen time zone is needed, store a valid timezone ID separately, such as `Asia/Ho_Chi_Minh`, and understand its purpose.

### 9.1. JSON in the DB Can Be Useful When Intentional

A JSON/JSONB column can suit flexible extra attributes, events, or payloads rarely joined on. However:

- Schema must be validated in the application and/or DB layer.
- Querying many fields inside JSON may require specialized indexes; it is not as fast by default as normalized columns.
- Renaming a field across millions of legacy payloads requires migration or compatible readers.
- Native JSON types like `JSONB` have their own storage, key ordering, and comparison semantics; do not assume the DB preserves exact original JSON bytes.

If you need to search orders by `status` and `created_at` every second, placing them in controlled columns with appropriate indexes is usually far easier to operate than extracting them from a large blob.

### 9.2. Large Bytes: BLOBs, Object Storage, and Streaming

Images, PDFs, or attachments can be huge. Putting all of them inside table rows can inflate backup, replication, and list-query costs. Depending on transactional and security requirements, store content as BLOBs in the DB or in object storage while keeping metadata/URIs in the DB.

In JDBC, APIs like `setBinaryStream`/`getBinaryStream` support streaming bytes depending on the driver. Enforce upload size limits, allowed formats, access permissions, checksums, and cleanup of unreferenced data. If files live outside the DB, **a JDBC transaction does not automatically roll back an object upload**, so workflows and reconciliation must be designed.

## 10. Schema Evolution: How to Read Data from a Year Ago?

Persistent data outlives any single application release. Suppose order record version 1 has only `id`, `status`, and `total`; version 2 adds `paymentMethod`.

### 10.1. Potentially Compatible Changes

| Change | Behavior to Consider | Handling Strategy |
| --- | --- | --- |
| Add optional field | Old readers can ignore if format/decoder supports it | Define defaults, handle legacy records |
| Add required field | v1 data lacks a value | Migration/backfill or phased schema upgrade |
| Rename JSON field | Old readers do not see new name | Support aliases/dual mapping during transition |
| Change enum code | Can break old consumer logic | Plan mapping and transition rollout |
| Widen `int` to `long` | Old readers may overflow if still reading narrow type | Check value range and format compatibility rules |
| Change timestamp unit | Can shift time by orders of magnitude | Version the schema and specify units explicitly |
| Change encoding | Legacy bytes misread | Attach metadata, conversion tools, test historical data |
| Alter unversioned binary format | Readers struggle to know layout | Always include version/schema ID from the start |

**Backward compatibility** generally means new readers can read data created by old writers. **Forward compatibility** generally means old readers can read data created by new writers. Whether a system needs both depends on deployment strategy, message retention, and replay requirements.

### 10.2. Versioned JSON Transition Example

```json
{
  "schemaVersion": 2,
  "orderId": 42,
  "status": "PAID",
  "currency": "VND",
  "total": "125000.50",
  "paymentMethod": "BANK_TRANSFER",
  "createdAt": "2026-11-21T09:30:00Z"
}
```

A v2 reader can support v1 by interpreting an absent `paymentMethod` as `UNKNOWN` **if** business rules allow. Do not assume all legacy orders were paid by a specific method. Distinguish `null`, absent, and unknown in the contract.

In tagged formats like Protobuf, compatibility rules depend on field numbers, wire types, and default semantics; never arbitrarily reuse a retired tag number for a different meaning. In Avro, verify resolution rules between writer schema and reader schema. With custom fixed-layout records, separate per-version decoders are typically required.

### 10.3. Migration and Backfill

When changing formats, roll out in phases:

1. Update readers to understand both old and new versions.
2. Roll out new writers in a controlled scope.
3. Monitor decoding errors and reconcile results across versions.
4. Backfill old data in batches if needed, using checkpoints and idempotency.
5. Remove old readers only after proving no legacy data remains to be read, including in backups, archives, and replayable queues.

Never delete old decoders just because the hot DB uses the new schema. Backups, cold archives, or old events can resurface years later.

## 11. Transactions, Connection Failures, and Format Limitations

### 11.1. Frame Validity Differs from Transaction Atomicity

A frame with a valid checksum proves the payload passed a specific integrity check. It does not indicate whether the record has **committed**, does not prevent duplicate event delivery, and does not lock two transactions modifying the same order concurrently.

Conversely, a DB transaction can commit two rows together, yet if one row contains a JSON payload with an unvalidated bad schema, the application may still fail to read it later.

You must coordinate:

- DB constraints and write-time validation.
- Type/encoding and decode checks on read.
- Transactions when multiple changes must succeed together.
- Optimistic/pessimistic locking or conditional updates for concurrency.
- Idempotency when requests retry after timeouts or network failures.
- Auditing/logging and monitoring when bad data arrives or discrepancies appear.

### 11.2. Uncertain Commit Outcomes

Suppose a Java application saves an order and an outbox row in the same transaction. If the network drops while sending `COMMIT`, the client cannot safely conclude the DB rolled back. The outbox event format may be completely valid; what is missing is **knowing whether the business outcome actually committed**.

Use a unique `request_id` and look up by that request before recreating; on consumers, use `event_id` or business keys to prevent duplicate application. When files or objects are written outside DB transactions, use stateful workflows, stable keys, checksums, and reconciliation to handle partial failures.

### 11.3. Partial, Duplicate, and Stale Data

| Scenario | Format-Layer Measure | Persistence / Business-Layer Measure |
| --- | --- | --- |
| Truncated file | Length prefix, `readFully`, checksum | Recovery, do not mark committed before durable write |
| Corrupted bytes | Checksum and encoding checks | Restore from clean copy, alert, reconcile |
| Duplicate event | Record/event ID | Idempotent consumer, unique keys/checkpoints |
| Out-of-order events | Aggregate version/sequence | Ordering handling or recompute from source |
| Concurrent row updates | Version field in exchanged record | `UPDATE ... WHERE version = ?`, transactions/locks |
| Misread schema | Schema version / schema ID | Registry management and compatible readers |
| Valid bytes, invalid business state | Types and validation | DB constraints, state transition rules, authorization |

## 12. Security When Storing and Decoding Data

Whether data is text or binary does not determine its safety. Both can hold secrets and both can carry malicious input.

Necessary controls:

1. **Length and depth limits:** bound payload size, record count, JSON/XML depth, array element counts, and allowed allocation size. Beware compressed payloads with extreme expansion ratios.
2. **Validating parsers:** reject malformed structures, missing required fields, invalid UTF-8 bytes, and out-of-range numbers.
3. **Never trust Java native serialization from untrusted sources:** `ObjectInputStream` and arbitrary object deserialization pose security risks and tightly couple data to class structures. Use only with strict class allowlists and trusted sources; for service communication, prefer schema-backed formats and maintained parsers.
4. **Prevent injection:** use `PreparedStatement` for SQL; use proper encoders/parsers for JSON/XML/CSV instead of manual string concatenation. For XML, disable or restrict external entities per library capabilities.
5. **Encryption and authenticated integrity:** use TLS in transit, encryption at rest as required, key management, and access controls. CRC32C does not protect against attackers modifying data.
6. **Segregate sensitive data:** keep passwords, tokens, payment credentials, or unnecessary private data out of events, logs, snapshots, and export files.
7. **Retention/deletion policies:** records may persist in backups, archives, and search indexes after hot DB deletion. Track where copies exist, how long they are kept, and who can decrypt them.

A human-readable JSON file can leak data if directory or bucket permissions are misconfigured; an opaque binary file does not hide data from someone with a decoder.

## 13. Performance: Measure Access Patterns Instead of Guessing

Format choice affects CPU, RAM, network, storage size, and query patterns.

| Criterion | Text (JSON/CSV/NDJSON) | Record-Oriented Binary | Column-Oriented Binary |
| --- | --- | --- | --- |
| Manual inspection | Easier, can open in an editor | Requires a decoder | Usually requires specialized tools |
| Field-name overhead | JSON often repeats names; CSV less so | Can be reduced via schema/tags | Columnar metadata and encoding |
| Parse/serialize | Character, number, and escaping overhead | Can reduce type conversion steps | Optimized for columnar scans/analytics |
| Selective column queries on big data | Often parses more data than needed | Depends on layout and indexes | Often advantageous for scanning few columns |
| Schema evolution | JSON is flexible but needs contracts | Depends on encoding and reader/writer rules | Requires clear metadata/schema strategy |
| Small event streams | NDJSON/JSON convenient to inspect | Protobuf/Avro can save bytes | Usually not the first choice |
| Per-record updates | Depends on storage engine, not format alone | Depends on file/DB design | Analytics files usually suit batch workflows |

When benchmarking, hold data and goals constant:

- Total bytes on disk/network, **compressed and uncompressed**.
- Encode/decode time and records per second.
- Peak memory, allocations, and GC pressure in Java.
- p95/p99 latency at realistic record sizes.
- Compression/decompression cost, CPU, and bandwidth.
- Cost of reading one field, a full record, and batch scans.
- Backup, replication, and long-term recovery costs.

Do not compare only a single small sample record's raw size. JSON compresses very well when field names repeat; binary has header/tag overhead; Parquet shines when enough data is present for columnar compression. Base conclusions on tests under matching workloads.

### Indexes Drive Queries, Not File Extensions

A SQL table with properly typed columns and indexes can filter `status` quickly without reading entire payloads. A large JSON file without auxiliary indexes generally must be scanned and parsed to find values. Conversely, analytics engines reading Parquet can skip blocks or columns using metadata and predicate pushdown.

Therefore, evaluate **format + access engine + indexes + data model** as a unified design. Switching JSON to Protobuf while still scanning an entire file may not solve slow queries.

## 14. Backups, Cold Archives, and Future Decodability

Durable data is only useful if it remains **readable** when recovery is needed. A backup full of binary files without schema documentation or decryption keys can become useless.

For long-lived stored formats, retain:

- Documentation of layout, endianness, charset, versions, and field meanings.
- Schema files or contract definitions, along with sample fixtures for testing.
- Metadata on compression, encryption, checksum algorithms, and valid keys/key retrieval.
- Compatible conversion tool or reader versions.
- Restoration procedures and post-restore validation, including record reconciliation.
- Retention policies and expiration/deletion rules.

For cold archives, write a manifest recording stable IDs, format, schema version, checksum, size, retention timestamp, and storage location. Periodically test **reading back an archive sample**, not merely verifying the file exists.

Backing up a transactional DB and storing external files may happen at different times. To restore a globally consistent state, define recovery boundaries for metadata and objects, as well as reconciliation for in-flight writes. RPO (acceptable data loss) and RTO (recovery time) must be set and measured separately.

## 15. Choosing Formats in a Java Application

A practical decision flow:

1. **Identify entities and invariants:** what does the data represent, which IDs are stable, and which fields require exact values?
2. **Identify access patterns:** single-record lookup, scanning millions of records, updating single fields, filtering by column, or exchanging messages?
3. **Identify consumers:** same JVM, polyglot services, BI tools, or external apps? Is visual inspection needed for debugging?
4. **Identify data lifespan:** read after seconds or after years? What schema versioning and migration are required?
5. **Define transaction boundaries:** DB tables, files, or objects; where is ACID required and where are workflows needed?
6. **Design framing and validation:** size bounds, nulls, encoding, optional fields, checksums/validity checks.
7. **Handle errors and security:** timeouts, retries, idempotency, access control, safe parsers, sensitive data.
8. **Measure and test recovery:** latency, CPU/RAM, storage size, load delay, ability to read historical data.

### Starting Suggestions by Need

| Need | Reasonable Starting Choice | Additional Checks Needed |
| --- | --- | --- |
| Business data with relationships and transactions | SQL tables with explicit types/constraints | Queries, indexes, isolation, migrations |
| Observable REST APIs | UTF-8 JSON | Decimals, timestamps, nulls, schema compatibility |
| Tabular data exchange | UTF-8 CSV or appropriate table format | Dialect, escaping, formula injection, types |
| Streamable text logs/events | NDJSON | Framing, missing/duplicate/reordered records, retention |
| Compact schema-backed inter-service messages | Protobuf or Avro | Schema registry, compatibility, bounds, idempotency |
| Selective-column analytical scans | Parquet | Batch size, partitioning, schema, pipeline |
| Custom snapshots with special requirements | Versioned binary framed record or standard format | Checksums, crash recovery, long-term readers |
| Large files rarely queried internally | Object storage + DB metadata | Permissions, integrity, metadata/file sync |

No single format is best for every layer. An order may be stored in relational columns, served over a JSON API, emitted as an Avro/Protobuf event, and later analyzed in Parquet. Those representations must align on **meaning**, **identifiers**, **versions**, and **business rules**.

## 16. Capstone Practice Exercise

Build a small Java application that stores and reads support tickets or orders in **two formats**: UTF-8 JSON and a binary framed record. Use a relational DB as the constrained source of truth, then export and import a sample record set.

### Part A — Contract Design

Specify for each field: name, type, required or optional, unit, default value, max length, and validation rules. Include at minimum:

- `id`: positive 64-bit integer.
- `status`: status code with documented values.
- `amount` or `title`: field requiring exact currency or UTF-8 preservation.
- `updatedAt`: absolute point in time, specifying UTC and unit.
- `schemaVersion`: data interpretation version.

Address `null`, absent fields, Unicode, large numbers, and unknown versions before writing the encoder.

### Part B — Encoding and Decoding

1. Create records containing Vietnamese text and multi-byte Unicode characters.
2. Export UTF-8 JSON, re-import it, and compare every field semantically.
3. Use the sample binary codec to write/read records; compare ID, status, timestamp, and title.
4. Inject faults: flip one payload byte, truncate the file, alter magic, change version, declare an oversized length. The decoder must reject them without unbounded allocation.
5. For CSV, test fields containing commas, quotes, and newlines; ensure re-imported records are not split erroneously.
6. If using money, test `0.1 + 0.2` in `double` vs. `BigDecimal` from string input; explain why binary floats cannot determine exact monetary totals.

### Part C — Transactions and Recovery

1. Insert an order into the DB and create an outbox record containing `eventId` and a schema-defined payload **in the same transaction**.
2. Simulate a failure between the two `INSERT` statements; verify rollback and zero orphaned events.
3. Simulate a worker redelivering the same event; the consumer must deduplicate by ID.
4. Write a snapshot to a temporary file and verify its checksum before replacing the old snapshot using filesystem-supported mechanisms.
5. Move to `schemaVersion = 2` by adding an optional field; verify the new reader still reads v1 records.
6. Save a record to a test cold archive with schema version/checksum; rehearse restoration and verify content afterwards.

### Part D — Measurement

Generate a test dataset with realistic field types and sizes. Compare JSON, the binary codec, and if suitable a standard format across:

| Measurement | Recorded Observation |
| --- | --- |
| Average size / record | Byte count and compression ratio |
| Read/write speed | Records/second under test conditions |
| Peak memory | Frame-by-frame reading vs. loading entire file |
| Error detection cost | Time to detect corrupted or truncated records |
| Compatibility | Reading v1 records with a v2 reader |
| Recoverability | Read results from backups/archives |

### Self-Assessment Questions

1. Why does `String.length()` not give the UTF-8 byte count needed for storage?
2. Which missing metadata allows the same byte sequence to be misinterpreted?
3. Why is JSON convenient yet in need of explicit rules for money, time, and very large integers?
4. Why can a CSV file contain a single record spanning multiple physical lines?
5. When should you pick length-prefix vs. tagged schemas, and what must be checked before allocating buffers?
6. What types of errors does CRC32C detect? Why cannot it replace digital signatures or MACs?
7. True or false: binary is always faster, smaller, and safer than text? What must you measure to answer?
8. Why is row-oriented vs. column-oriented an orthogonal question to text vs. binary?
9. How do DB transactions, checksums, and idempotency keys protect **three different concerns**?
10. If data has been stored for ten years without a surviving reader or schema, can that archive truly be called recoverable?

Completing this lesson means you can describe a record in terms of both **logical structure and byte structure**, select formats based on access patterns, recognize each format's limits, and verify that data remains accurately interpreted after errors, schema changes, or restoration. Reliable representation requires alignment across **schema, encoding, framing, transactions, security, and read-back procedures**, rather than a single file-write call or object-to-JSON conversion.
