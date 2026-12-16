# Framing Records with Delimiters, Length Prefixes, or Fixed Sizes

A file can hold a single object or multiple records stored sequentially. When reading a file with multiple records, the program must know exactly which bytes belong to the current record and where the next record begins. The rule defining these boundaries is called **record framing**.

Three common approaches are delimiters (or terminators), prefixing content with its length (length-prefixed), or requiring all records to share the same size (fixed-size). Each approach has strengths and limitations. Choosing poorly can cause records to merge erroneously, make recovery from truncated files difficult, or prevent fast offset-based record lookup.

Within the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, records are persisted via `Path`, `Files`, streams, or `FileChannel`. Framing must fit the data format, append vs. sequential vs. positional access needs, and enable detecting partially written records after a crash.

## 1. Why Are Record Framing Rules Needed?

Suppose a file contains three text records:

```text
customer-01
customer-02
customer-03
```

A reader can treat each line as a record because newline characters separate them. However, if a file contains binary bytes or fields that themselves contain newlines, boundaries are no longer obvious.

For example, concatenating two payloads directly:

```text
payload A = 01 02 03
payload B = 04 05
file      = 01 02 03 04 05
```

When reading back, the program cannot know that the first three bytes are one record and the next two are another without additional rules. File size alone does not indicate record count or individual record positions.

A record format must answer at least three questions:

1. **Where does a record begin?** Immediately after the previous terminator, after a length field, or at a multiple of a fixed size.
2. **Where does a record end?** Based on a delimiter, a declared byte count, or a fixed size.
3. **How is an incomplete record detected?** Rules for handling EOF, invalid lengths, checksum failures, or missing bytes.

## 2. Approach 1: Delimiter-Based Framing

With this approach, each record ends with a predefined marker. The marker may be a newline in text files, a `0x00` byte in a binary format, or a special sequence like `END`.

Example text file using LF:

```text
record-001\n
record-002\n
record-003\n
```

Advantages:

- Easy to inspect and read with text tools when the payload is text.
- Does not require knowing the record size up front.
- New records can be appended by writing content followed by the delimiter.
- Readers can process sequentially without loading the entire file into memory.

Limitations:

- The delimiter cannot appear freely in the payload unless escaping or quoting rules exist.
- The reader must define how to handle the final record if the file does not end with a delimiter.
- For large inputs, the parser still needs a maximum record-size limit so a missing delimiter cannot grow memory unboundedly.
- Does not support jumping directly to the N-th record without an index or scanning from the start.

### Delimiters Must Be Protected from Payload Content

If newline is the terminator but data fields can contain newlines, splitting with `readLine()` breaks one record into multiple pieces. You can solve this in one of several ways:

- Escape delimiters inside content, while also defining how to escape the escape character itself.
- Use quoting rules such as CSV, where embedded newlines inside fields are enclosed in quotes and the parser fully understands quote state.
- Encode payloads into a delimiter-free representation, such as URL-safe Base64, before writing lines.
- Choose length-based framing if payloads may contain arbitrary bytes and escaping is undesirable.

Do not use `String.split(",")` for general CSV parsing because commas can appear inside quoted fields, and quotes can be escaped per format rules.

### Example: One Record per Line with Base64 Payload

The example below uses a tab to separate ID from payload, LF to terminate records, and URL-safe Base64 so the payload never contains tabs or newlines. IDs are restricted to safe ASCII characters.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Base64;

static void appendRecord(Path file, String id, byte[] payload) throws IOException {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid ID");
    }

    String encoded = Base64.getUrlEncoder().withoutPadding().encodeToString(payload);
    String line = id + "\t" + encoded + "\n";
    Files.writeString(
            file,
            line,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND);
}

static void readRecords(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            String[] fields = line.split("\\t", 2);
            if (fields.length != 2 || !fields[0].matches("[A-Za-z0-9_-]{1,64}")) {
                throw new IOException("Malformed record");
            }
            byte[] payload;
            try {
                payload = Base64.getUrlDecoder().decode(fields[1]);
            } catch (IllegalArgumentException exception) {
                throw new IOException("Invalid Base64 payload", exception);
            }
            // Process fields[0] and payload here.
        }
    }
}
```

This example illustrates simple framing and appending. It assumes every line is a complete record. If the format requires every record to end with LF, the reader must inspect the final byte of the file rather than relying solely on `readLine()`, because `readLine()` does not indicate whether the final line had a terminator. In real applications, enforce line length limits, handle duplicate IDs, lock for multiple writers, and apply an appropriate durable write workflow.

### Final Record Missing a Delimiter

Suppose the application stops while appending:

```text
record-001\n
record-002-partial
```

If the trailing delimiter is mandatory, `record-002-partial` must be treated as an incomplete record. The reader may reject the whole file, ignore the tail, or recover by truncating the incomplete portion, depending on the format and storage policy. Never assume the final line is valid if the delimiter acts as the completion marker.

If the format permits the final record to omit the delimiter, the reader may accept EOF as an end marker. In that case, a missing delimiter alone cannot prove truncation; you need checksums, field lengths, payload structure, or another verification mechanism.

## 3. Approach 2: Length-Prefixed Framing

With length-prefixed framing, each record begins with a field specifying the byte count of the payload that follows. The reader reads the length field first, then reads that exact number of bytes.

Example format using a 32-bit big-endian integer:

```text
+----------------------+---------------------------+
| length: 4 bytes      | payload: length bytes     |
+----------------------+---------------------------+
```

If the payload is 5 bytes, the record is 4 + 5 = 9 bytes. The next record begins immediately after the 9th byte.

Advantages:

- Payloads can contain any byte value, including `0x00`, CR, or LF.
- The reader knows exactly how many bytes to read for a record.
- A record can be skipped by advancing to the next offset once the length is verified.
- Fits binary payloads or text data that may contain delimiters.

Limitations:

- The length header can be corrupted; an invalid number can cause excessive allocation or misalign all subsequent records.
- A truncated final record must be detected by comparing bytes actually read against the declared length.
- Readers must enforce size bounds before allocating memory.
- Accessing the N-th record still requires scanning prior lengths or maintaining an offset index.

### Length Must Be Counted in Bytes

For UTF-8 text, `String.length()` returns the number of UTF-16 code units, not UTF-8 bytes. Therefore, never write `text.length()` as the length prefix for UTF-8 encoded content.

```java
byte[] payload = text.getBytes(StandardCharsets.UTF_8);
int lengthInBytes = payload.length;
```

A length prefix must always clearly define its unit: bytes, characters, elements, or another unit. For byte-oriented files and `ByteBuffer`, the standard choice is byte count.

### Example: Writing and Reading Length-Prefixed Records

This example uses `DataOutputStream.writeInt(...)` to write a 4-byte big-endian length followed by the payload. The reader uses `readNBytes(...)` to distinguish a clean EOF at a record start from a truncated header or payload.

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static final int MAX_RECORD_BYTES = 16 * 1024 * 1024;

static void appendLengthPrefixed(Path file, byte[] payload) throws IOException {
    if (payload.length > MAX_RECORD_BYTES) {
        throw new IOException("Record exceeds allowed limit");
    }

    try (DataOutputStream out = new DataOutputStream(Files.newOutputStream(
            file,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND))) {
        out.writeInt(payload.length); // 4 bytes, big-endian
        out.write(payload);
    }
}

static byte[] readNextRecord(DataInputStream in) throws IOException {
    byte[] header = in.readNBytes(Integer.BYTES);
    if (header.length == 0) {
        return null; // Clean EOF at record boundary
    }
    if (header.length != Integer.BYTES) {
        throw new EOFException("Truncated length header");
    }

    int length = ByteBuffer.wrap(header)
            .order(ByteOrder.BIG_ENDIAN)
            .getInt();
    if (length < 0 || length > MAX_RECORD_BYTES) {
        throw new IOException("Invalid record length: " + length);
    }

    byte[] payload = in.readNBytes(length);
    if (payload.length != length) {
        throw new EOFException("Truncated payload: expected " + length
                + " bytes, read only " + payload.length);
    }
    return payload;
}
```

`readNBytes(int)` is available since Java 9. Calling `readNextRecord` in a loop until it returns `null` accepts clean EOF only when zero bytes of a new header remain. A header shorter than 4 bytes or a payload shorter than its declared length indicates incomplete data.

The example uses `MAX_RECORD_BYTES` to prevent untrusted lengths from triggering huge allocations. The limit must suit the format and application resources. For very large payloads, read in buffer chunks and stream to a temporary destination instead of allocating a single array sized for the whole record.

### Adding a Checksum to Length-Prefixed Records

Length only tells how many bytes to read; it does not prove the payload is intact. A checksum can follow the payload:

```text
+----------------+----------------------+------------------+
| length: 4 bytes| payload: length bytes| CRC32C: 4 bytes  |
+----------------+----------------------+------------------+
```

The reader validates length, reads the full payload, reads the checksum, and recomputes CRC32C. If they disagree, the record has an integrity error. CRCs catch random corruption well, but are not tamper-proof; when authentication is required, use a MAC or digital signature with proper key management.

## 4. Approach 3: Fixed-Size Records

With fixed-size framing, every record occupies the same number of bytes. If record size is `R`, the record at index `i` begins at offset:

\[
offset(i) = baseOffset + i \times R
\]

For example, if each record is 32 bytes, record 0 begins at offset 0, record 1 at offset 32, and record 2 at offset 64. The reader can compute offsets directly without scanning preceding records.

Advantages:

- Simple and fast random access to the N-th record.
- No per-record delimiter or length field required.
- Easy to compute minimum file size from record count.
- Well-suited to fixed-schema data tables, storage slots, or fixed-width indexes.

Limitations:

- Variable-length content requires padding, field limits, or references to external data areas.
- Schema changes can alter record size and impact compatibility.
- Truncated data often leaves a trailing remainder not divisible by record size.
- Space can be wasted if many fields are much shorter than fixed bounds.

### Example 28-Byte Record Structure

Suppose each record consists of:

| Field | Size | Rule |
|---|---:|---|
| `id` | 16 bytes | ASCII, remainder padded with `0x00` |
| `createdAt` | 8 bytes | 64-bit big-endian integer |
| `status` | 4 bytes | 32-bit big-endian integer |
| **Total** | **28 bytes** | Fixed |

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

static final int ID_BYTES = 16;
static final int RECORD_SIZE = 28;

static ByteBuffer encodeFixedRecord(String id, long createdAt, int status) {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,16}")) {
        throw new IllegalArgumentException("ID must be 1-16 safe ASCII characters");
    }

    byte[] idBytes = id.getBytes(StandardCharsets.US_ASCII);
    ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE).order(ByteOrder.BIG_ENDIAN);
    buffer.put(idBytes);
    while (buffer.position() < ID_BYTES) {
        buffer.put((byte) 0);
    }
    buffer.putLong(createdAt);
    buffer.putInt(status);
    buffer.flip();
    return buffer;
}

record FixedRecord(String id, long createdAt, int status) {}

static FixedRecord decodeFixedRecord(ByteBuffer buffer) {
    if (buffer.remaining() != RECORD_SIZE) {
        throw new IllegalArgumentException("Buffer does not contain exactly one record");
    }

    buffer.order(ByteOrder.BIG_ENDIAN);
    byte[] idField = new byte[ID_BYTES];
    buffer.get(idField);

    int idLength = 0;
    while (idLength < idField.length && idField[idLength] != 0) {
        idLength++;
    }
    String id = new String(idField, 0, idLength, StandardCharsets.US_ASCII);
    long createdAt = buffer.getLong();
    int status = buffer.getInt();
    return new FixedRecord(id, createdAt, status);
}
```

This example requires Java 16+ for `record`. Padding with `0x00` works only because IDs are constrained to exclude NUL characters. If a text field uses UTF-8, cap it by encoded byte length rather than `String.length()`, and define a rule to separate payload bytes from padding.

### Reading Fixed Records by Offset

`FileChannel` supports reading at a specific position. The example below reads one 28-byte record:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static ByteBuffer readFixedRecord(FileChannel channel, long index)
        throws IOException {
    if (index < 0) {
        throw new IllegalArgumentException("index must be non-negative");
    }

    long offset = Math.multiplyExact(index, (long) RECORD_SIZE);
    ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE);
    int totalRead = 0;

    while (buffer.hasRemaining()) {
        long position = Math.addExact(offset, totalRead);
        int count = channel.read(buffer, position);
        if (count < 0) {
            break;
        }
        if (count == 0) {
            throw new IOException("Read made no progress at offset " + position);
        }
        totalRead += count;
    }

    if (totalRead == 0) {
        return null; // No more records at this index
    }
    if (totalRead != RECORD_SIZE) {
        throw new EOFException("Truncated fixed record at end of file");
    }

    buffer.flip();
    return buffer;
}
```

`Math.multiplyExact` and `Math.addExact` catch overflow when computing offsets. If `totalRead` is 0, the offset lies at or beyond EOF. If a partial read yields fewer than 28 bytes, the file has an incomplete tail and must not be decoded as a valid record.

## 5. Comparing the Three Approaches

| Criterion | Delimiter | Length-Prefixed | Fixed Size |
|---|---|---|---|
| Boundary detection | Scan for delimiter | Read length prefix | Compute from index and record size |
| Arbitrary byte payloads | Requires escaping or encoding | Yes | Yes, within schema bounds |
| Record size | Variable | Variable | Constant |
| Sequential reading | Natural | Natural | Natural |
| Accessing N-th record | Needs scan or index | Needs scan or index | Direct offset calculation |
| Framing overhead | Delimiter/escape | Length header | No per-record header needed |
| Detecting truncated final record | Mandatory delimiter or checksum | Compare actual bytes vs. length | Check remainder against record size |
| Suitable use cases | Text logs, data lines | Variable-length payloads, binary data | Fixed-record tables, slots, indexes |

No single method is optimal for every store. Choose based on payload characteristics and how the application accesses data.

## 6. Choosing by Need

### Choose Delimiters When

- Data is text or can be encoded into delimiter-free text.
- Operators need to read the file with text utilities.
- The application primarily scans sequentially and appends.
- Clear rules exist for escaping, trailing delimiters, and incomplete final records.

Example: an event log storing one JSON object per line, where payloads contain no raw newlines and the format specifies newline as the record boundary.

### Choose Length Prefix When

- Payloads vary in length and may contain any byte values.
- Files contain binary content or arbitrary encoded strings.
- Readers need to know record size before allocating or reading payload.
- Size bounds and header verification can be enforced prior to processing.

Example: a small object store where each object is stored as length prefix plus payload, optionally followed by a checksum.

### Choose Fixed Size When

- Fields are fixed in size or can be bounded/padded reasonably.
- The application requires random access by index.
- Schemas change infrequently or have clear versioning mechanisms.
- Padding space overhead is an acceptable trade-off for simple offset math.

Example: a file of device status slots, where each slot stores fixed-width ID, timestamp, and status flags.

## 7. Combining Framing with Versioning and Integrity Checks

Record boundaries indicate where a payload begins and ends, but not which schema the payload belongs to or whether it has been altered. Durable formats typically include several fields:

- **Magic number:** identifies file or record type.
- **Format version:** determines schema and decoding logic.
- **Record type:** distinguishes different record kinds within the same file.
- **Length:** bounds payload or extension regions.
- **Checksum:** detects corrupted data.
- **Sequence/generation:** detects missing, duplicate, or out-of-order records.

Example binary frame:

```text
+----------+---------+----------+----------------+----------+
| magic    | version | type     | length         | payload  |
| 4 bytes  | 2 bytes | 2 bytes  | 4 bytes        | N bytes  |
+----------+---------+----------+----------------+----------+
```

All multi-byte fields must specify byte order. Readers must verify magic, version, type, and length before allocating the payload. If a checksum is included, define which bytes it covers: header, payload, or both.

## 8. Recovering Partially Written Records

When a process terminates abruptly, the final record may be only partially written. Detection depends on framing:

| Framing | Detectable Signal | Common Recovery Action |
|---|---|---|
| Delimiter | Final record missing mandatory delimiter | Discard incomplete tail or reject file per policy |
| Length prefix | Truncated header or payload shorter than length | Flag final record truncated; never read past EOF |
| Fixed size | File size past header not divisible by record size | Quarantine or trim remainder if append-only format allows |

Automatically trimming the tail is safe only when the format guarantees preceding records are independent and verified. For files with in-place updates or multiple writers, invalid trailing bytes might not be the only affected region.

A recovery procedure might:

1. Open the file read-only and verify header and format version.
2. Scan records sequentially, verifying framing, length, and checksums.
3. Record the end offset of the last valid record.
4. If policy allows, back up the file before modifying it.
5. Trim the incomplete tail using `FileChannel.truncate(validEndOffset)`.
6. Sync changes per durability requirements and log recovery results.

Never modify the original file before identifying the format and securing a safe copy. If a manifest or index exists, update or rebuild it for the same generation after recovery.

## 9. Appending and Multiple Writers

Appending a record is more than writing bytes to the end of a file. Writers must respect framing and coordinate with other writers. If two processes compute the end offset and write concurrently, records may interleave or headers and payloads may separate.

Design options include:

- Use a single designated writer process or thread (single writer).
- Use inter-process locking via `FileLock` and require all writers to follow the same protocol.
- Write new generations or segments and publish via a manifest/marker.
- Use a journal with sequence numbers and explicit recovery rules.

`FileLock` does not automatically wrap computing offset, writing header, writing payload, and updating an index into a transaction. Locks must cover the entire application-level atomic operation. Locking behavior also depends on the OS and filesystem.

## 10. When Is an Index Needed?

Delimiters and length prefixes suit sequential scans, but fast lookup by ID or index may require an index mapping keys or ordinals to file offsets.

Example:

```text
records.dat:
  [length][payload][length][payload][length][payload]...

index:
  record-001 -> offset 0
  record-002 -> offset 148
  record-003 -> offset 291
```

When reading via an index, the application must verify the offset lies within the file bounds and points to a valid record boundary. Indexes can become corrupted or stale after appends, truncates, or compactions; therefore, associate a generation or version linking the index to the corresponding data file version. If the index can be rebuilt by scanning the data file, treat it as derived data and specify a rebuild workflow.

Fixed-size records allow direct offset computation by index without a separate offset table, though an index by business ID may still be needed.

## 11. Testing Framing

A strong test suite should verify both valid data and edge cases:

1. Empty files and header-only files.
2. Single record and multiple consecutive records.
3. Empty payloads if permitted by the format.
4. Payloads containing delimiters, NUL bytes, CR/LF, or Unicode data.
5. Zero length, negative length, oversized length, and lengths causing offset overflow.
6. Length headers truncated at every possible byte position.
7. Payloads truncated before reaching declared byte counts.
8. Delimiter-framed final record missing mandatory terminator.
9. Fixed-size file with trailing remainder smaller than one record.
10. Wrong byte order or unsupported format version.
11. Checksum mismatches and indexes pointing to wrong offsets.
12. Concurrent appends by two writers and process stop mid-header or mid-payload.
13. Tail recovery verifying all preceding valid records remain readable.

For small test files, generate exact expected byte sequences and compare directly. For failure tests, construct files in intermediate states rather than testing only completed writes. Simulated process stops do not replace real power-loss testing or verifying filesystem and hardware guarantees.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using delimiters that appear unescaped in payload | Single record splits into false records | Escape, quote, or switch to length prefix |
| Using `split()` for nested-quote formats | Mis-parses fields containing delimiters | Use a spec-compliant parser |
| Using `String.length()` as UTF-8 length prefix | Reader reads too few or too many bytes | Use `payload.length` after encoding |
| Trusting unbounded length prefixes | Excessive allocation or resource exhaustion | Validate length and bounds before allocating |
| Treating EOF mid-payload as normal EOF | Silently accepts corrupted record | Throw truncated-record error |
| Defining fixed-size records by char count | Records have non-constant byte length | Specify sizes in encoded bytes |
| Multiplying offsets without overflow checks | Integer overflow and wrong read/write positions | Use `Math.multiplyExact`/`addExact` |
| Ignoring partial reads/writes | Records missing bytes | Loop until complete, EOF, or zero-progress error |
| Updating index out of sync with data | Index points to wrong generation | Use generation/commit protocol and rebuild |
| Allowing unlocked concurrent appends | Interleaved headers and payloads | Single writer or locking protocol |

## 13. Framing Selection Checklist

- [ ] Determined whether data is text, binary, or mixed.
- [ ] Chose delimiters only if delimiters can be protected from payloads.
- [ ] Explicitly specified whether the final delimiter is mandatory.
- [ ] For length prefixes, specified byte width, byte order, and max payload bounds.
- [ ] Computed lengths in bytes after encoding.
- [ ] For fixed-size records, specified exact byte widths and padding per field.
- [ ] Checked for overflow in offset calculations.
- [ ] Implemented rules to detect truncated headers, payloads, and records.
- [ ] Added checksums or verification when data integrity matters.
- [ ] Defined versioning rules for schema changes.
- [ ] Designed locking or single-writer coordination for concurrent appends.
- [ ] Defined index rebuild and incomplete-tail recovery workflows.
- [ ] Tested both valid byte layouts and incomplete write states.

## 14. Self-Check Questions

1. Why does concatenating binary payloads without framing prevent a reader from finding record boundaries?
2. When does delimiter framing require escaping or quoting?
3. Why must a length prefix store byte counts rather than `String.length()`?
4. What should a reader do if only 2 of 4 bytes of a length header are available?
5. What is the main advantage of fixed-size records for random access?
6. Why must fixed-size records specify sizes in bytes and define byte order?
7. Can corrupted file tails always be safely truncated across all formats? Why or why not?
8. How does an index help with length-prefixed files, and how should it be tied to generations?

The three framing methods solve the same problem under different contracts. Delimiters fit sequential data when delimiters are protected; length prefixes fit variable-length payloads containing arbitrary bytes; fixed sizes fit direct offset computation. A durable format must specify byte order, size bounds, truncated-record detection, and recovery procedures. When these rules are consistently implemented across readers, writers, indexes, and tests, an application can read data back accurately even after an interrupted write.
