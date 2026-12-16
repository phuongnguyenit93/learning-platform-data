# Reading and Writing with RandomAccessFile and the File Pointer

`RandomAccessFile` allows Java to read and write data at multiple positions within the same file. Instead of only reading from start to finish, an application can move a pointer to an offset, read the needed record, modify a data region, or append content. This access style is useful for files with fixed-length records, simple data tables, offset indexes, or binary formats requiring random access.

The ability to jump to any position does not by itself make data safe. The application must define record structure, calculate offsets accurately, check for EOF, coordinate threads/processes, and protect data when a write operation is interrupted. A sequence of consecutive multi-field writes is not an atomic transaction; if the process stops mid-operation, a record can end up only partially updated.

## What is RandomAccessFile?

`java.io.RandomAccessFile` provides an interface for positional reading and writing in a file. It implements `DataInput` and `DataOutput`, so it can read/write primitive types such as `int`, `long`, `double`, `boolean`, API-formatted strings, and byte arrays.

A `RandomAccessFile` instance has a **file pointer**. The pointer is the byte position where the next read or write operation will begin. After a successful read or write, the pointer normally advances forward by the number of bytes processed.

```java
Path path = Path.of("data", "orders.dat");
Files.createDirectories(path.getParent());

try (RandomAccessFile file = new RandomAccessFile(path.toFile(), "rw")) {
    System.out.println("Length: " + file.length());
    System.out.println("Pointer: " + file.getFilePointer());
}
```

`RandomAccessFile` takes a `File` in its constructor, so the example converts `Path` to `File` using `toFile()`. This works with the default file system; a `Path` from a custom provider such as ZIP or an in-memory file system might not support `toFile()`.

## File Open Modes

The `RandomAccessFile(File, String)` constructor supports four main modes:

| Mode | Permissions and Behavior | Use Case |
|---|---|---|
| `"r"` | Read-only; file must exist | Reading data, lookups, and analysis |
| `"rw"` | Read and write; creates file if it does not exist | Updating records or creating data files |
| `"rwd"` | Read and write; content updates requested to synchronize to storage | When content must be synced after each update per mode semantics |
| `"rws"` | Read and write; content and metadata updates requested to synchronize | When both content and metadata must be synced |

`"rwd"` and `"rws"` can make write operations significantly slower. They do not turn a sequence of `writeInt`, `writeLong` calls into an atomic transaction, and do not replace journal design, checksums, or recovery procedures. Final guarantees depend on the operating system, filesystem, and storage device.

```java
try (RandomAccessFile reader = new RandomAccessFile("orders.dat", "r")) {
    // Read-only.
}

try (RandomAccessFile writer = new RandomAccessFile("orders.dat", "rw")) {
    // Read and write.
}
```

Always use try-with-resources to close the file even when reads/writes throw exceptions. Closing the file releases system resources; it does not guarantee that multiple records were written as a single logical transaction.

## File Pointer and Positioning Operations

Three basic methods:

- `getFilePointer()` returns the current byte offset as a `long`.
- `seek(long position)` moves the pointer to a non-negative byte offset.
- `length()` returns the file size in bytes.

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    long current = file.getFilePointer();
    long size = file.length();

    file.seek(128);                 // Move to byte 128.
    System.out.println(file.getFilePointer());

    file.seek(size);                // Move to end of file to append.
    System.out.println(current);
}
```

Offsets start at 0. `seek(0)` moves the pointer to the start of the file; `seek(file.length())` moves the pointer to EOF for sequential appending. `seek()` allows setting the pointer past EOF. Reading at a position with no data hits EOF; writing past EOF extends the file, and the gap in between has undefined contents per the API/filesystem contract.

The pointer is a byte position, not a character position. If the file contains UTF-8, one character can take multiple bytes. Do not use a `String` character count to compute byte offsets.

### `skipBytes()` and `seek()`

`skipBytes(n)` attempts to skip a number of bytes from the current position, but may skip fewer than requested if EOF is encountered. When jumping to a specific offset, `seek()` is clearer.

```java
file.seek(recordOffset);
```

When an offset is calculated from external data, verify it is non-negative, does not overflow, and stays within file bounds before reading or writing.

## Reading Data

`RandomAccessFile` supports reading primitive types and bytes:

```java
try (RandomAccessFile file = new RandomAccessFile("record.bin", "r")) {
    int id = file.readInt();
    long createdAt = file.readLong();
    double amount = file.readDouble();
    boolean active = file.readBoolean();
}
```

Methods like `readInt()`, `readLong()`, and `readDouble()` read the exact number of bytes specified by `DataInput` in big-endian byte order. Files produced by other applications using little-endian must be decoded appropriately; do not assume every binary format shares the same byte order.

### Reading a Full Byte Range with `readFully()`

`readFully(byte[])` attempts to fill the entire array. If there are not enough bytes before EOF, it throws `EOFException`. This is suitable when a record requires a payload of known size.

```java
byte[] payload = new byte[256];
file.readFully(payload);
```

Unlike `read(byte[])`, `readFully()` does not return a shorter byte count for the caller to handle; it either reads the full amount or signals EOF. For variable-length data, read the length field first, validate bounds, and then allocate the array.

### Detecting EOF

Single-byte read methods like `read()` return `-1` when no data remains. Primitive read methods like `readInt()` or `readLong()` throw `EOFException` if fewer bytes remain than required to complete the value.

```java
try {
    int value = file.readInt();
} catch (EOFException endOfFile) {
    // Fewer than 4 bytes available for an int.
}
```

Do not treat `file.length() > file.getFilePointer()` as a guarantee that the next read will succeed. Another process may alter the file after the check; handle `EOFException` or read results directly.

## Writing Data

Methods such as `writeInt`, `writeLong`, `writeDouble`, `writeBoolean`, and `write(byte[])` write data at the current pointer and advance the pointer forward.

```java
try (RandomAccessFile file = new RandomAccessFile("record.bin", "rw")) {
    file.seek(0);
    file.writeInt(42);
    file.writeLong(System.currentTimeMillis());
    file.writeDouble(125.75);
}
```

Writing at a position inside the file overwrites the corresponding bytes. If the write extends past existing data, the file grows. If the write is shorter than the old record, trailing leftover bytes are not automatically erased; the format must include a length field or a rule to mark unused space to avoid misreading stale data.

### Writing Strings: `writeUTF()` and `readUTF()`

`writeUTF()` writes strings in Java's **Modified UTF-8** with a 2-byte length prefix. `readUTF()` reads that exact format. This is not standard UTF-8 that all external tools can read directly.

```java
file.writeUTF("Order number 42");
file.seek(0);
String text = file.readUTF();
```

Because the length is encoded in a 2-byte field, this method has a string data size limit. For a widely interoperable exchange format, define the encoding explicitly—for example UTF-8—together with an explicit length field:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
file.writeInt(bytes.length);
file.write(bytes);
```

When reading, verify that the length is non-negative and within application limits before allocating the array; then use `readFully()` to read all bytes and decode with `StandardCharsets.UTF_8`.

Avoid using `readLine()` for modern Unicode text. It reads bytes without decoding a UTF-8 charset as expected, which can corrupt multi-byte characters. For text, use an explicitly specified encoding and an appropriate text-reading API.

## Resizing with `setLength()`

`setLength(long newLength)` changes the file size:

- If the new length is smaller than the current length, the tail of the file is truncated.
- If the new length is larger than the current length, the file is extended; the contents of the new region are undefined.
- If the pointer is past the new EOF due to truncation, the pointer is not automatically moved back to EOF; subsequent reads may hit EOF until the pointer is moved.

```java
try (RandomAccessFile file = new RandomAccessFile("cache.bin", "rw")) {
    file.setLength(0); // Clear contents by truncating the file to 0 bytes.
    file.seek(0);
}
```

`setLength(0)` destroys all existing contents. Use it only when the application genuinely intends to empty the file and has coordinated writers/readers. Do not use `setLength()` to delete a record in the middle of a file without redesigning offsets and the remaining records' structure.

## Organizing Fixed-Length Records

Positional access is simplest when all records have the same size. If each record occupies `RECORD_SIZE` bytes and there is no header, the offset of record `index` is:

\[
\text{offset} = \text{index} \times \text{RECORD\_SIZE}
\]

If there is a header of `HEADER_SIZE` bytes, add the header size. `index` is 0-based. The formula must be consistent across all application versions that read/write the file.

Example of a simple record:

| Field | Type | Size |
|---|---|---:|
| `id` | `int` | 4 bytes |
| `createdAt` | `long` | 8 bytes |
| `amount` | `double` | 8 bytes |
| **Total** | | **20 bytes** |

The illustrative code below uses a Java record (Java 16+). `writeInt`, `writeLong`, and `writeDouble` all write in big-endian, totaling 20 bytes:

```java
record OrderRecord(int id, long createdAt, double amount) {}

static final int RECORD_SIZE = Integer.BYTES + Long.BYTES + Double.BYTES;

static long offsetOf(long index) {
    if (index < 0) {
        throw new IllegalArgumentException("index must be non-negative");
    }
    return Math.multiplyExact(index, RECORD_SIZE);
}

static void writeRecord(
        RandomAccessFile file,
        long index,
        OrderRecord record) throws IOException {
    file.seek(offsetOf(index));
    file.writeInt(record.id());
    file.writeLong(record.createdAt());
    file.writeDouble(record.amount());
}

static OrderRecord readRecord(
        RandomAccessFile file,
        long index) throws IOException {
    long offset = offsetOf(index);
    long end = Math.addExact(offset, RECORD_SIZE);
    if (file.length() < end) {
        throw new EOFException("Incomplete record");
    }

    file.seek(offset);
    return new OrderRecord(
        file.readInt(),
        file.readLong(),
        file.readDouble()
    );
}
```

`Math.multiplyExact()` and `Math.addExact()` detect overflow instead of letting offsets turn negative or wrap around. In a real-world format, add record count bounds checks, headers, magic bytes, and versions. `file.length()` helps detect a short file before reading, but does not stop another process from truncating the file right after the check; still handle `EOFException` while reading.

A record in the middle can be updated without rewriting the entire file:

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    writeRecord(file, 25, new OrderRecord(10025, 1_800_000_000L, 250.0));
}
```

This example overwrites the exact byte region of the 25th record. It assumes the file already has space for that record and is at the expected format version. If the file does not yet contain this record, the operation can create a gap and extend the file; the application should validate append positions or allocation rules before writing.

## Appending and Validating File Structure

To append a new record to the end of the file, `length()` can be used as the starting position. For fixed-record files, verify before appending that the file size is divisible by `RECORD_SIZE`:

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    long length = file.length();
    if (length % RECORD_SIZE != 0) {
        throw new IOException("File has an incomplete trailing record");
    }

    long nextIndex = length / RECORD_SIZE;
    writeRecord(file, nextIndex,
        new OrderRecord(10026, 1_800_000_100L, 175.0));
}
```

This is a structural check prior to appending, not a safe multi-process write protocol. Two writers can read the same `length`, compute the same `nextIndex`, and overwrite each other. Locking or an application-managed atomic slot allocator is required.

## Variable-Length Records

When records vary in length, the offset of a later record depends on the sizes of all preceding records. A common approach is prefixing each payload with its length:

```text
[4 byte length][payload bytes]
[4 byte length][payload bytes]
[4 byte length][payload bytes]
```

When reading sequentially, the application reads the length, validates bounds, and reads the payload. To support random access by ID, add an index mapping IDs to offsets and lengths. If a record is modified to a longer payload, subsequent offsets can shift if overwritten in place; instead, append a new version and update the index, or compact the file via a snapshot process.

Example of writing a length-prefixed payload:

```java
static void appendPayload(
        RandomAccessFile file,
        byte[] payload) throws IOException {
    if (payload.length > 1_000_000) {
        throw new IllegalArgumentException("Payload too large");
    }

    file.seek(file.length());
    file.writeInt(payload.length);
    file.write(payload);
}

static byte[] readPayload(RandomAccessFile file) throws IOException {
    int length = file.readInt();
    if (length < 0 || length > 1_000_000) {
        throw new IOException("Invalid payload length");
    }

    byte[] payload = new byte[length];
    file.readFully(payload);
    return payload;
}
```

The example illustrates reading from the current position and assumes the caller has established the record boundary. In a durable format, add checksums, versions, and total file size bounds; when trailing data is truncated, clearly define whether to discard the incomplete record, recover from a journal, or raise an error.

## The File Pointer and `FileChannel`

`RandomAccessFile.getChannel()` returns a `FileChannel` associated with the same file. The channel's position and the `RandomAccessFile` pointer are shared: changing the position on one affects the other.

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    FileChannel channel = file.getChannel();

    file.seek(128);
    System.out.println(channel.position()); // Position is shared.

    channel.position(256);
    System.out.println(file.getFilePointer());
}
```

`FileChannel` also provides positional read/write operations such as `read(buffer, position)` and `write(buffer, position)`. These positional operations do not modify the channel's current position. They are useful when multiple tasks need to read different regions without contending on a shared pointer, though concurrent updates and data consistency still must be managed.

`RandomAccessFile` is not automatically thread-safe across multiple threads. If multiple threads share an instance, `seek()` and `read()`/`write()` calls can interleave and alter the pointer unexpectedly. Use in-JVM locking per operation sequence or design positional access through `FileChannel` on non-overlapping regions.

## Multi-Process Concurrency

Multiple processes reading/writing the same file need a coordination protocol. `RandomAccessFile` does not automatically lock the file when opened in `"rw"` mode. A lock can be acquired through the channel:

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw");
     FileLock lock = file.getChannel().lock()) {

    // Read, compute, and update inside the locked region.
}
```

All processes must follow the same protocol and lock the same lock file/lock object. `FileLock` may be advisory on the system, which does not prevent uncooperative processes from modifying data. Overlapping locks within the same JVM can throw `OverlappingFileLockException`; add `synchronized`, `ReentrantLock`, or in-JVM synchronization when multiple threads share the resource.

Whole-file locking is simple but reduces parallelism. Range locking (`lock(position, size, shared)`) allows byte-range coordination when supported by the filesystem, but the application must ensure record regions do not overlap and all processes follow the same convention. Locking does not make multiple writes transactional; if a process dies mid-record, data can still be left incomplete.

## Data Durability and Safe Writing

`RandomAccessFile` writes directly to the file. If updating a multi-field record, the OS or process can stop after only some bytes have been written. For example, `writeInt(id)` succeeds while `writeLong(timestamp)` does not complete, leaving the record with part new values and part old data.

Measures to consider:

- **Error-detecting format:** add magic bytes, version, length, checksum, or sequence number.
- **Log before applying:** write a journal describing the change, ensure the log is durable, and then update the primary data region; on startup, replay or undo according to the protocol.
- **Copy-on-write records:** write the new version to another region, verify it, and then update the index or version pointer.
- **Sync when needed:** use `"rwd"`/`"rws"` mode or `file.getFD().sync()` to request data synchronization; weigh the cost and platform guarantees.
- **Lock writers:** prevent cooperating processes from updating the same byte range concurrently.
- **Crash testing:** stop the process at various points during writing, then verify detection and recovery of incomplete records.

Example of calling file synchronization after a series of writes:

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    file.seek(0);
    file.writeInt(42);
    file.writeLong(System.currentTimeMillis());
    file.getFD().sync();
}
```

`FileDescriptor.sync()` requests synchronization of the file's data and attributes to the storage device. It does not make the three write operations above atomic. To recover accurately if interrupted between operations, you still need a format capable of detecting incomplete records or a journal/snapshot protocol.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing byte pointer with character position | Wrong offsets when using UTF-8 | Calculate using encoded bytes |
| Not checking offsets and multiplications | Overflow or reading/writing out of record bounds | Use `long`, `Math.multiplyExact()`, and bounds checks |
| Assuming `readInt()` always has enough data | Can hit EOF mid-record | Handle `EOFException`, validate length before reading |
| Writing multi-field records without recovery | Record can be partially updated | Checksums, journal, copy-on-write, or snapshots |
| Treating `writeUTF()` as standard UTF-8 | Other tools decode it incorrectly | Write UTF-8 bytes with an explicit length |
| Sharing one `RandomAccessFile` across threads | Pointer gets modified in interleaved order | Synchronize or use positional I/O |
| Multiple processes appending based on `length()` | Two writers may write at the same offset | Lock or coordinate offset allocation |
| Assuming `"rws"` is a transaction | Multiple fields can still be partially written | Design a journal and commit points |

## When to Use RandomAccessFile?

`RandomAccessFile` fits when an application needs a simply structured binary format, fixed records, or operations at specific offsets. It is easy to understand and convenient for small tools, local data, or learning file organization.

When more efficient positional access, multiple independent read/write regions, or buffer integration is needed, `FileChannel` can be a better fit. When complex queries, multi-record transactions, dynamic indexes, and multiple writers are required, consider an embedded database or a database management system instead of building many mechanisms on a single file.

## Positional Access Design Workflow

1. **Choose the format:** fixed or variable-length records; define byte order, encoding, and version.
2. **Compute offsets:** define headers, record sizes, and numbering rules; use overflow-checked arithmetic.
3. **Validate inputs:** verify index, offset, length, and maximum size before allocating or operating.
4. **Read completely:** use `readFully()` for known-length payloads and handle EOF for all reads.
5. **Write with control:** decide between overwrite, append, or copy-on-write; avoid relying on an implicit pointer for complex operations.
6. **Coordinate writers:** use in-JVM and inter-process locking under a stable protocol.
7. **Protect integrity:** add checksums, sequences, or a journal to detect and recover incomplete records.
8. **Test failures:** test empty files, truncated trailing records, invalid offsets, concurrent writers, and mid-write process termination.

## Conclusion

`RandomAccessFile` provides positional access via a byte pointer, `seek()`, `getFilePointer()`, and `length()`. With fixed records, offsets can be computed directly to read or modify a record without scanning the entire file. With variable-length records, a length field and usually an offset index are required. For durable data, validate offsets/EOF, specify encoding, coordinate writers, synchronize when needed, and design mechanisms to detect and recover from partial writes; file sync modes do not replace atomic transactions.
