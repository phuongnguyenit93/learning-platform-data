# Designing Record Access by Byte Offset

When a file contains millions of records, scanning sequentially from the beginning of the file every time a record is needed can take a long time. If an application knows the exact byte position of a record, it can jump straight to that location and read only the required data. This approach is called **positional access**.

In Java, **FileChannel** supports reading and writing at a specific byte offset without changing the channel's current position. To use it effectively, an application must design the record format, offset calculation rules, data validation, and coordination mechanisms when multiple parties access the file concurrently. An offset off by just a few bytes can cause the application to misread records or overwrite adjacent data.

This lesson focuses on organizing records by position in persistent data files: when to use fixed records, when an index is needed for variable-length records, how to use ByteBuffer and FileChannel, and how to protect data against partial writes or concurrent access.

## 1. Sequential Access and Positional Access

With sequential access, the application reads from the beginning of the file, parsing each record until it finds the target record. This is simple and fits whole-file processing, but search time grows with the number of records traversed.

With positional access, the application calculates the record's offset and reads directly at that position. If every record has the same size, the offset can be computed from the record index without scanning preceding records.

~~~text
File with fixed-size records

Header       Record 0       Record 1       Record 2       Record 3
+----------+--------------+--------------+--------------+--------------+
| 16 bytes |   24 bytes   |   24 bytes   |   24 bytes   |   24 bytes   |
+----------+--------------+--------------+--------------+--------------+
             ^                             ^
             |                             |
        offset(0)                      offset(2)

offset(i) = HEADER_SIZE + i * RECORD_SIZE
~~~

Positional access is especially useful when an application frequently reads or updates individual records, such as looking up a profile by ID, updating an inventory slot, or reading a data page in an index file.

| Characteristic | Sequential | Positional |
|---|---|---|
| How records are found | Read and skip preceding records | Compute offset or look up index |
| Best suited for | Full scans, import/export, journal replay | Random lookups, updating a region |
| Format requirements | Delimiters may suffice | Requires reliable positions or index |
| Main risks | Scan cost grows with data size | Wrong offsets, overlapping writes, partially written data |

The two approaches are not mutually exclusive. An application can use a sequential scan to build an index at startup, then use positional access for subsequent lookup requests.

## 2. Designing File Layout Before Computing Offsets

Offsets are meaningful only when the file format is clearly defined. A binary format should describe at least:

- File header: magic number, format version, record size, or parameters needed to read the file.
- Byte order (endianness) for integers and floating-point numbers.
- Size and position of each field within a record.
- Rules for representing strings, null values, optional fields, and reserved space.
- Corruption detection mechanisms: checksum, length, version, or markers.
- Format extension rules and backward compatibility strategies.

For example, a file has a 16-byte header followed by fixed 24-byte records. Each record has the layout:

| Offset in Record | Size | Field | Meaning |
|---:|---:|---|---|
| 0 | 4 bytes | magic | Identifies the record type |
| 4 | 4 bytes | version | Record structure version |
| 8 | 8 bytes | id | Record identifier |
| 16 | 4 bytes | quantity | Quantity |
| 20 | 4 bytes | CRC32C | Verifies the first 20 bytes |
| | **24 bytes** | **Total** | Fixed size |

This is an illustrative example; real applications must select fields and limits per business needs. Before releasing a format, document how reserved bytes, unsupported versions, and file upgrades are handled.

### Choosing Byte Order

ByteBuffer defaults to BIG_ENDIAN. Even so, set byte order explicitly so the format does not rely on implicit assumptions:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(24)
        .order(ByteOrder.BIG_ENDIAN);
~~~

BIG_ENDIAN stores the most significant byte first; LITTLE_ENDIAN stores the least significant byte first. What matters is that all readers and writers follow the same rule. Never use native CPU byte order as the file format if data must be read consistently across different platforms.

### Do Not Treat Character Length as a Byte Offset

FileChannel offsets are measured in bytes. In UTF-8 text, one character can occupy anywhere from one to several bytes. Therefore, String.length() or character counts do not tell you the byte position of a record in the file.

If a file contains text, the application must compute offsets from encoded bytes or build an index while scanning the file. For data requiring frequent random access, a binary format with explicit length fields or a separate byte index is usually easier to control.

## 3. Computing Offsets for Fixed-Size Records

If the header occupies H bytes and each record occupies R bytes, the record at index i starts at:

\[
offset(i) = H + i \times R
\]

Indices start at 0. Example with a 16-byte header and 24-byte records:

| Record Index | Starting Offset |
|---:|---:|
| 0 | 16 |
| 1 | 40 |
| 2 | 64 |
| 3 | 88 |

Do not compute offsets with ordinary multiplication and addition while ignoring overflow. For large files, indices and offsets must use `long`. Java provides Math.multiplyExact and Math.addExact to detect overflow:

~~~java
static final long HEADER_SIZE = 16L;
static final int RECORD_SIZE = 24;

static long offsetOf(long recordIndex) {
    if (recordIndex < 0) {
        throw new IllegalArgumentException("Invalid record index");
    }

    long relative = Math.multiplyExact(recordIndex, (long) RECORD_SIZE);
    return Math.addExact(HEADER_SIZE, relative);
}
~~~

If data comes from a user or a potentially corrupted index, also validate the domain range of recordIndex before computing the offset. Overflow detection does not replace checking whether the offset falls within the file size.

Before reading a complete record, verify:

1. The header exists and is valid.
2. The offset is non-negative and within numeric bounds.
3. The entire range from offset to offset + RECORD_SIZE lies inside the file.
4. The data section size after the header is divisible by RECORD_SIZE if the format requires the file to contain only complete records.

Do not add offset + size without considering overflow. You can check by comparing offset against fileSize - RECORD_SIZE after confirming fileSize is large enough.

## 4. Reading at an Offset with FileChannel

FileChannel provides positional read/write methods:

- read(ByteBuffer dst, long position) reads from the specified offset.
- write(ByteBuffer src, long position) writes from the specified offset.

These methods do not modify the channel's current position. That allows multiple operations to use the same channel without repeatedly calling position(offset) before reading or writing. However, it does not automatically synchronize multiple threads or protect data from concurrent updates.

A single read call does not necessarily fill the buffer. Loop until the buffer is full or EOF is reached:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFully(
        FileChannel channel, ByteBuffer destination, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("Negative offset");
    }

    long position = offset;
    while (destination.hasRemaining()) {
        int count = channel.read(destination, position);
        if (count < 0) {
            throw new EOFException("File ended mid-record");
        }
        if (count == 0) {
            throw new IOException("File read made no progress");
        }
        position = Math.addExact(position, count);
    }
}
~~~

After a successful read, the buffer is filled and its position sits at the end of the data. Before decoding, call flip() to switch the buffer to read mode:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE);
readFully(channel, buffer, offset);
buffer.flip();
~~~

For regular files, FileChannel reads normally make progress when the buffer has remaining space. The loop must still handle EOF and never assume a single read returns the entire requested byte count.

## 5. Writing at an Offset with FileChannel

Similarly, a single positional write may write only part of the buffer. Loop until all data is written:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(
        FileChannel channel, ByteBuffer source, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("Negative offset");
    }

    long position = offset;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("File write made no progress");
        }
        position = Math.addExact(position, count);
    }
}
~~~

Once writing finishes, the buffer has been fully consumed. For data that must request synchronization to storage, call channel.force(true) per the application's durability policy. force requests synchronization of file contents and metadata; actual guarantees still depend on the OS, filesystem, storage device, and hardware caches.

Successfully writing the whole buffer only confirms that the write calls completed per the API. It does not guarantee a record is updated atomically across power loss or process termination between writes. Integrity checks and recovery are covered in subsequent sections.

## 6. Encoding and Decoding Records with ByteBuffer

A fixed format needs a single authoritative definition of field sizes and order. The example below uses a 24-byte record containing magic, version, ID, quantity, and CRC32C. The CRC checks the first 20 bytes, helping detect many forms of data corruption.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

static final int RECORD_MAGIC = 0x52454331;
static final int RECORD_VERSION = 1;

static byte[] encodeRecord(long id, int quantity) {
    ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE)
            .order(ByteOrder.BIG_ENDIAN);

    buffer.putInt(RECORD_MAGIC);
    buffer.putInt(RECORD_VERSION);
    buffer.putLong(id);
    buffer.putInt(quantity);

    CRC32C crc = new CRC32C();
    crc.update(buffer.array(), 0, 20);
    buffer.putInt((int) crc.getValue());

    return buffer.array();
}

static InventoryRecord decodeRecord(byte[] bytes) throws IOException {
    if (bytes.length != RECORD_SIZE) {
        throw new IOException("Invalid record size");
    }

    CRC32C crc = new CRC32C();
    crc.update(bytes, 0, 20);
    int expectedCrc = ByteBuffer.wrap(bytes, 20, 4)
            .order(ByteOrder.BIG_ENDIAN)
            .getInt();

    if ((int) crc.getValue() != expectedCrc) {
        throw new IOException("Invalid record checksum");
    }

    ByteBuffer buffer = ByteBuffer.wrap(bytes)
            .order(ByteOrder.BIG_ENDIAN);

    int magic = buffer.getInt();
    int version = buffer.getInt();
    long id = buffer.getLong();
    int quantity = buffer.getInt();

    if (magic != RECORD_MAGIC) {
        throw new IOException("Invalid magic number");
    }
    if (version != RECORD_VERSION) {
        throw new IOException("Unsupported record version");
    }
    if (quantity < 0) {
        throw new IOException("Invalid quantity");
    }

    return new InventoryRecord(id, quantity);
}
~~~

In the example, InventoryRecord is the application's data type, which can be declared as a class or a record depending on the Java version. CRC32C is available in the JDK starting with Java 9. If a project targets Java 8, select a compatible algorithm or library and keep the format's checksum rules consistent.

Checksums detect corrupted data; they cannot repair data and are not an authentication mechanism against intentional tampering. If tamper resistance is required, use a MAC or digital signature with protected keys.

## 7. Reading a Complete Fixed-Size Record

Combine offset calculation, readFully, and decodeRecord to read a record:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static InventoryRecord readRecord(
        FileChannel channel, long recordIndex) throws IOException {
    long offset = offsetOf(recordIndex);
    long fileSize = channel.size();

    if (fileSize < HEADER_SIZE
            || offset > fileSize - RECORD_SIZE) {
        throw new EOFException("Record lies outside file bounds");
    }

    ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE);
    readFully(channel, buffer, offset);
    return decodeRecord(buffer.array());
}
~~~

This snippet assumes the header was already read and validated earlier, and that offsetOf and RECORD_SIZE share the same format definition. If the file has an invalid header, do not proceed to compute offsets as if the header size were valid.

When opening the file:

~~~java
try (FileChannel channel = FileChannel.open(
        dataFile, StandardOpenOption.READ)) {
    InventoryRecord record = readRecord(channel, 125L);
}
~~~

A read-only channel cannot update records. When reading and writing are needed, open with both READ and WRITE; filesystem permissions must still permit those operations.

## 8. Updating a Record in Place

If records have a fixed size, you can encode the new version and write it at the corresponding offset:

~~~java
static void updateRecord(
        FileChannel channel,
        long recordIndex,
        long id,
        int quantity) throws IOException {
    long offset = offsetOf(recordIndex);
    long fileSize = channel.size();

    if (fileSize < HEADER_SIZE
            || offset > fileSize - RECORD_SIZE) {
        throw new EOFException("Record slot to update does not exist");
    }

    byte[] bytes = encodeRecord(id, quantity);
    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    writeFully(channel, buffer, offset);
    channel.force(true);
}
~~~

This snippet illustrates how to write; before using it in a multi-process application, wrap the operation in a suitable locking protocol. Verify the existing record's ID and business rules before replacing it. If record index is derived from ID, the application needs an index mapping IDs to offsets instead of assuming the ID itself equals recordIndex.

Do not change record size arbitrarily. If the new record is longer than the slot, it can overwrite the next record. If it is shorter, leftover old bytes may be misinterpreted as valid data. With a fixed format, encode all RECORD_SIZE bytes, including reserved fields or padding.

## 9. Variable-Length Records Require an Index

If records vary in length, offsets cannot be computed with a fixed multiplication. For example, one JSON record may be 80 bytes, the next 240 bytes, and the following 115 bytes. To find the nth record, the application must:

- Scan from the start and read the length field of each preceding record; or
- Maintain an index storing each record's offset and length; or
- Use a page/slot structure with an internal index to locate records.

A variable-length record frame often looks like:

~~~text
+-------------+-----------+-------------------+--------------+
| Length      | Version   | Payload           | Checksum     |
| 4 bytes     | 4 bytes   | N bytes           | 4 bytes      |
+-------------+-----------+-------------------+--------------+
~~~

Readers must verify that length is non-negative, within configured limits, and that the entire frame fits within file size before allocating buffers. Without bounding length, a corrupted file could declare an enormous size and cause the application to over-allocate memory.

A simple index can map IDs to offsets:

| ID | Byte Offset | Length | Version |
|---:|---:|---:|---:|
| 1001 | 16 | 92 | 1 |
| 1002 | 112 | 240 | 1 |
| 1003 | 356 | 115 | 1 |

When updates or compaction move record positions, the index must also be updated consistently. You can rewrite the index via replacement writes, use a journal for recovery, or rebuild the index by scanning valid frames in the data file.

For large datasets, an index can be a fixed offset table, a sparse index, or a multi-level structure. A sparse index stores an offset for every group of records, reducing index size while still requiring only a short scan from the nearest checkpoint.

## 10. Positional Reading and Writing Do Not Replace Locking

Positional I/O does not use the channel's current position, yet two processes can still read or write the same byte range concurrently. While one side updates a record, the other may read it when only part of the new data has been written.

Coordination strategies:

- Use a single writer and funnel update requests through a queue.
- Use FileLock on a data region or the entire file; all processes must obey the same protocol.
- Use in-JVM locking to coordinate threads within the same process, combined with FileLock for cross-process coordination.
- Use snapshots or copy-on-write so readers continue reading a stable version while writers prepare a new one.

FileLock is an OS-managed lock. Whether it is advisory or mandatory, and how it behaves on network filesystems, depends on the platform. On many systems, other processes must voluntarily honor the lock. Within the same JVM, overlapping locks can throw OverlappingFileLockException; FileLock does not replace mutexes for threads inside a process.

Example of locking the entire file during an update:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateWithFileLock(
        Path file, long index, long id, int quantity)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
                 file, StandardOpenOption.READ, StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        updateRecord(channel, index, id, quantity);
    }
}
~~~

The example assumes all relevant reading/writing processes follow the same lock. If multiple threads in one JVM call this method concurrently, add an internal lock such as ReentrantLock to prevent overlapping lock conflicts. Whole-file locking is simple but limits concurrency; region locking can improve parallelism, though it must be designed carefully so updated regions never overlap.

If readers must avoid reading a record while it is being modified, readers must participate in the locking protocol or use an appropriate versioning mechanism. Locking only writers is insufficient if readers lack coordination rules.

## 11. In-Place Writes Can Be Partial: Checksums Are Not Transactions

A 24-byte record may be written over multiple OS operations. If the process stops mid-way, part of the new bytes may have replaced old bytes. CRC32C detects an invalid record on subsequent reads, but cannot know how to restore the old bytes.

For critical data, choose one of the following strategies:

1. **Write-ahead log:** write enough information to redo or undo into a journal and sync the journal before updating the primary data region; on startup, replay incomplete transactions by sequence or transaction ID.
2. **Two alternating slots:** keep two copies of a state, each with a generation and checksum; write the inactive copy, force, validate, and mark the new generation valid.
3. **Copy-on-write:** write the new version to another region, sync the data, and update a pointer or manifest to publish the version.
4. **Append-only:** never modify old records; append new events at the end of the file and reconstruct state via replay, combined with periodic snapshots.

Each option has trade-offs in storage space, complexity, and recovery time. Choose based on data criticality, update frequency, and filesystem limits.

## 12. File Expansion and Data Region Checks

When writing at an offset beyond EOF, some filesystems allow creating a hole or extending the file. Unwritten bytes in that gap must not be treated as valid records. Never use writes at arbitrary offsets to create new records without updating the header, record count, and index.

For a fixed-record file, valid size typically has the form:

\[
fileSize = HEADER\_SIZE + recordCount \times RECORD\_SIZE
\]

When opening the file, check:

- File size is at least the header size.
- Header contains supported magic, version, and record size.
- The data section after the header does not contain a trailing fragment smaller than a record, unless the format defines explicit handling rules.
- recordCount and offsets do not overflow.
- Required checksums or markers are valid before trusting records.

If an incomplete trailing fragment is detected, truncate only when the format and recovery protocol confirm it is the final incomplete write. A checksum failure in the middle of the file may indicate severe data corruption; never automatically truncate everything after it, as that can destroy many valid records.

## 13. Text Files and Byte Offsets

Positional access can still be used with text files, but care is required with encoding. In UTF-8, a character can occupy multiple bytes; an offset in the middle of a byte sequence may not fall on a valid character boundary.

If a text file has one record per line:

- Perform one pass over the byte stream to build an index of line-start byte offsets.
- When reading at an offset, use a properly configured charset decoder and verify record boundaries.
- Never use character count, String char indices, or line numbers as byte offsets.
- If content can contain newline characters inside a record, use a format-aware parser instead of assuming every line is one record.

For files requiring frequent random updates, a binary structure with explicit sizes and fields is usually better suited than direct text editing. Inserting or deleting characters in a text file shifts the byte offsets of all subsequent content.

## 14. Testing Positional Access

Tests should cover offset formulas, formats, and failure behaviors:

- Reading the first record, middle records, last record, and negative indices.
- Reading at exact EOF, one byte past EOF, and files truncated mid-record.
- Passing large indices that cause offset multiplication or addition to overflow.
- Corrupting magic bytes, version, data fields, and checksums to verify readers reject invalid data.
- Writing records with boundary values, reading them back, and comparing every field.
- Running concurrent readers and writers; verifying locking prevents overlapping updates and readers never observe partial records.
- Terminating the process mid-write; checking the journal, dual slots, or chosen recovery mechanism.
- Testing empty files, invalid headers, incompatible record sizes, and incomplete tails.
- Running on real filesystems, including network filesystems if used in deployment.

Include round-trip tests: encode a record to bytes, write at an offset, read back the exact byte count, decode, and compare with original data. Also test against directly mutated file bytes to ensure checksums and format constraints are enforced.

## 15. Recommended Design Workflow

When building a positionally accessed data store, follow this sequence:

1. Define the workload: random read/write ratio, file size, record count, and concurrent processes.
2. Choose fixed or variable-length records. Choose fixed if field sizes are predetermined; choose variable-length when space savings or highly variable content is required.
3. Define header, version, byte order, field sizes, checksum, and data limits.
4. Define the offset formula or index structure; verify overflow protection and file bounds.
5. Use FileChannel positional read/write with complete-read/complete-write loops; never rely on a single call.
6. Design locking and reader/writer coordination rules.
7. Select a recovery strategy for partial updates: journal, dual slots, copy-on-write, or append-only.
8. Test corrupted data, mid-operation crashes, contention, and recovery on the target filesystem.

## Conclusion

Accessing records by byte offset enables fast data lookup when an application has a well-defined format and index. With fixed records, offsets can be computed as header plus index times record size; with variable-length records, scanning or index lookups are needed. FileChannel positional I/O and ByteBuffer provide direct read/write primitives, yet the application must still enforce bounds checks, byte order, versioning, checksums, locking, and recovery. Good design makes offsets a controlled part of the file format rather than ad-hoc numbers scattered through source code.
