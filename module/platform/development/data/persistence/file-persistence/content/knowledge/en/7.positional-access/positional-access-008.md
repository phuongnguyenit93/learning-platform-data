# Resizing Files and Checking Access Bounds

## Lesson Objectives

When storing data in files, an application sometimes needs to read or write a specific byte range, update a record at a known location, trim old trailing data, or expand a file to reserve space for new content. These operations require understanding current position, file size, valid bounds, and behavior when accessing past end of file.

Java NIO provides FileChannel for positional file operations. Beyond sequential reading and writing through the channel's current position, FileChannel offers positional read/write methods that accept an explicit position. This lets an application access a data region without modifying the channel's shared position pointer.

In module DATA_PERSISTENCE_FILE_PERSISTENCE, positional access is useful for storing fixed-size records, updating part of a header, reading a data region by offset, or managing log files. However, writing at the right offset does not automatically ensure atomic or consistent data. Applications still need bounds checking, concurrent access coordination, and a recovery strategy when operations fail.

This lesson covers:

- Distinguishing current position, offset, and file size.
- Positional reading and writing with FileChannel.
- Checking byte ranges using the half-open interval convention.
- Avoiding integer overflow when computing offsets and lengths.
- Distinguishing truncation from file expansion.
- Handling EOF and writing past end of file.
- Synchronizing access when multiple threads or processes modify a file.
- Testing bounds and error cases.

## 1. Position, Offset, and File Size

A file can be viewed as a sequence of bytes indexed starting from 0. If the file size is 8 bytes, offsets containing data are 0 through 7; position 8 is immediately after the last byte.

~~~text
Offset:   0   1   2   3   4   5   6   7
Data:    [A] [B] [C] [D] [E] [F] [G] [H]
EOF:                                      ^
                                          8
Size = 8 bytes
~~~

Three concepts to distinguish:

| Concept | Meaning | Java API |
|---|---|---|
| Current position | The position where the next sequential operation will read or write | FileChannel.position() |
| Offset | The specific position used by a positional read/write operation | The position parameter of read/write |
| File size | The current logical byte count in the file | FileChannel.size() or Files.size(path) |

An offset is a position measured from the beginning of the file, not a record sequence number unless specified by the format. To convert a record index to an offset, the application must know the header size, record size, and mapping formula.

### Logical Size vs. Physical Allocation

Files.size(path) and FileChannel.size() return the logical file size in bytes. This number does not necessarily equal the bytes physically allocated on storage. A sparse file may have a large logical size with only some regions physically allocated.

When checking read bounds, use the logical size. Do not infer EOF from allocated disk blocks.

## 2. Sequential Position and Positional Access

### Sequential Position

FileChannel maintains a current position. When reading or writing sequentially, the position updates by the number of bytes processed.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void readSequentially(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ)) {
        ByteBuffer buffer = ByteBuffer.allocate(1024);

        int count;
        while ((count = channel.read(buffer)) != -1) {
            buffer.flip();
            processBytes(buffer);
            buffer.clear();
        }
    }
}
~~~

Each read continues from the current position. This is convenient when traversing an entire file in order.

### Positional Access

FileChannel provides overloads that accept a specific position:

- read(ByteBuffer dst, long position)
- write(ByteBuffer src, long position)

These methods use the passed-in offset and do not alter the channel's current position. This allows multiple independent reads/writes without constantly calling position() to mutate a shared pointer.

~~~java
int count = channel.read(buffer, 128L);
~~~

The statement above reads from offset 128. The channel's sequential position is unchanged by this positional read.

Calling channel.position(128) only moves the sequential position; it does not lengthen the file. If the position is beyond EOF, the next sequential read encounters EOF. A file grows in size only when a write creates bytes at new positions.

However, positional I/O does not automatically resolve data conflicts. Two threads writing to the same region can overwrite each other; a thread reading while another truncates can receive shorter data than expected. A coordination protocol is still required when data regions are related.

## 3. Byte Range Convention: Half-Open Interval [start, end)

A data region should be represented by a starting offset and a length, or as a half-open interval [start, end). This interval includes start and excludes end.

For example, the range [2, 5) contains bytes at offsets 2, 3, and 4:

~~~text
Offset:       0   1   2   3   4   5   6   7
Data:        [A] [B] [C] [D] [E] [F] [G] [H]
Range:                |-------|
Included:             [C] [D] [E]
Start = 2, End = 5, Length = 3
~~~

Formulas:

- end = start + length
- length = end - start
- a valid range has start >= 0 and length >= 0
- end must not exceed file size if the operation requires reading existing data

For a file with size = 8:

| Request | Result |
|---|---|
| offset 0, length 8 | Reads the entire file |
| offset 7, length 1 | Reads the last byte |
| offset 8, length 0 | Empty range right at EOF |
| offset 8, length 1 | Exceeds EOF, insufficient data |
| offset 9, length 0 | Offset lies past EOF |
| offset -1, length 1 | Invalid offset |
| offset 3, length -1 | Invalid length |

Allowing an empty range at offset equal to size represents a zero-byte operation at the end of the file. This rule does not mean one byte can be read starting at EOF.

## 4. Bounds Checking Without Integer Overflow

A common mistake is checking offset + length <= size. If the addition overflows `long`, the result can become negative or smaller than expected.

Do not write:

~~~java
if (offset + length > size) {
    throw new EOFException();
}
~~~

Validate each component first, then use subtraction:

~~~java
import java.io.EOFException;

static void checkRange(long offset, long length, long size)
        throws EOFException {
    if (offset < 0 || length < 0) {
        throw new IllegalArgumentException(
            "Offset and length must be non-negative"
        );
    }

    if (offset > size || length > size - offset) {
        throw new EOFException("Requested range exceeds end of file");
    }
}
~~~

Because offset is confirmed non-negative and offset <= size, the subtraction size - offset cannot be negative or overflow. Comparing length against the remaining space avoids adding offset + length.

Distinguish two error categories:

- Negative offset or length is invalid input, typically throwing IllegalArgumentException.
- A requested range exceeding available data is EOF or a format error, depending on the API contract.

If an API accepts end instead of length, also verify end >= start before computing end - start.

### Memory Allocation Limits

Even when offset and length fall within file size, never allocate an enormous array simply because a file is large. Enforce an upper bound on read region sizes or process with small buffers.

For example, a region-reading API can cap each call at 16 MiB. This is an illustrative policy; systems should choose limits based on record sizes and memory budgets.

## 5. Reading a Byte Region with FileChannel

The following example reads a region of known length. The method checks bounds before allocating, then loops positional reads until enough bytes arrive.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static final int MAX_REGION_BYTES = 16 * 1024 * 1024;

static byte[] readRegion(
        FileChannel channel,
        long offset,
        int length) throws IOException {

    if (offset < 0 || length < 0) {
        throw new IllegalArgumentException("Invalid offset or length");
    }

    if (length > MAX_REGION_BYTES) {
        throw new IllegalArgumentException("Read region exceeds allowed limit");
    }

    long size = channel.size();

    if (offset > size || (long) length > size - offset) {
        throw new EOFException("Read region exceeds file size");
    }

    ByteBuffer target = ByteBuffer.allocate(length);
    long position = offset;

    while (target.hasRemaining()) {
        int count = channel.read(target, position);

        if (count == -1) {
            throw new EOFException("File was shortened during read");
        }

        if (count == 0) {
            throw new IOException("Read made no progress");
        }

        position += count;
    }

    return target.array();
}
~~~

The result is an array containing exactly `length` bytes. If `length` is 0, the buffer has no bytes to read and returns an empty array.

Calling example:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void readHeaderAndRecord(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ)) {
        byte[] header = readRegion(channel, 0, 32);
        byte[] record = readRegion(channel, 128, 256);
    }
}
~~~

In the example above, header and record are two independent regions. Reading the second region does not require altering the channel's sequential position.

### Why Still Check for EOF Inside the Loop?

The function checked channel.size() before reading. However, another process could truncate the file after the size check and before or during the read. Positional reading can then hit EOF before receiving all data.

The initial size check rejects requests already out of bounds at check time. Checking inside the loop catches changes occurring afterward. To protect the entire operation against concurrent updates, use appropriate locking or snapshot protocols.

## 6. Writing a Byte Region Positionally

Positional write writes starting at the specified offset. A single write may consume only part of the ByteBuffer, so loop until the buffer is empty.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFullyAt(
        FileChannel channel,
        ByteBuffer source,
        long offset) throws IOException {

    if (offset < 0) {
        throw new IllegalArgumentException("Offset must not be negative");
    }

    long remaining = source.remaining();

    if (remaining > Long.MAX_VALUE - offset) {
        throw new IllegalArgumentException("Write region exceeds offset limit");
    }

    long position = offset;

    while (source.hasRemaining()) {
        int count = channel.write(source, position);

        if (count == 0) {
            throw new IOException("Write made no progress");
        }

        position += count;
    }
}
~~~

Checking remaining <= Long.MAX_VALUE - offset ensures advancing position after each write does not overflow. The function allows writing past EOF; FileChannel extends the file as needed.

Example updating a field:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateStatus(Path file) throws IOException {
    byte[] encodedStatus = new byte[] { 1, 0, 0, 0 };

    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        writeFullyAt(channel, ByteBuffer.wrap(encodedStatus), 64);
    }
}
~~~

This snippet writes four bytes starting at offset 64. Before using it in an application, verify that offset 64 is indeed the status field location in the file format.

### Writing All Bytes Does Not Mean an Atomic Update

If the process stops after writing only partially, the record may be left in a mixed state of old and new data. The loop ensures writing continues when the API returns short writes; it does not protect against crashes or I/O errors between writes.

If a record must be published as a single unit, consider writing to a temporary file and atomically replacing, or using a journal, double-buffering, generations, or checksums to detect incomplete updates. The choice depends on the format and the scope of data that must commit together.

## 7. Accessing Fixed-Size Records

When all records have the same size, a record's offset can be calculated from its index.

Assume:

- Header takes H bytes.
- Each record takes R bytes.
- Record indices start at 0.

Offset of record i:

\[
offset(i) = H + i \times R
\]

Example with 64-byte header and 128-byte records:

| Index | Offset | Range |
|---:|---:|---|
| 0 | 64 | [64, 192) |
| 1 | 192 | [192, 320) |
| 2 | 320 | [320, 448) |
| 3 | 448 | [448, 576) |

Use Math.multiplyExact and Math.addExact to detect overflow:

~~~java
static long recordOffset(
        long recordIndex,
        long headerSize,
        long recordSize) {

    if (recordIndex < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid positional parameters");
    }

    try {
        long relative = Math.multiplyExact(recordIndex, recordSize);
        return Math.addExact(headerSize, relative);
    } catch (ArithmeticException e) {
        throw new IllegalArgumentException("Record offset overflowed", e);
    }
}
~~~

After computing the offset, still verify that the entire record region falls within file size. Do not check only the first byte.

~~~java
static byte[] readFixedRecord(
        FileChannel channel,
        long index,
        int headerSize,
        int recordSize) throws IOException {

    if (headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid sizes");
    }

    long offset = recordOffset(index, headerSize, recordSize);
    return readRegion(channel, offset, recordSize);
}
~~~

This model is convenient for direct access by sequence number. However, if a record changes size, subsequent offsets become invalid. When variable-length records are needed, use an index, length prefix, or an appropriate paged structure.

## 8. Changing File Length with truncate

FileChannel.truncate(newSize) shortens a file. If newSize is smaller than the current size, data after position newSize is discarded. If newSize is equal to or greater than the current size, the method does not expand the file.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;

static void shrinkTo(FileChannel channel, long newSize)
        throws IOException {

    if (newSize < 0) {
        throw new IllegalArgumentException("Size must not be negative");
    }

    long currentSize = channel.size();

    if (newSize > currentSize) {
        throw new IllegalArgumentException(
            "truncate is not used to expand a file"
        );
    }

    channel.truncate(newSize);
}
~~~

Example:

~~~text
Before:
[A][B][C][D][E][F][G][H]   size = 8

truncate(5)

After:
[A][B][C][D][E]             size = 5
                           EOF
~~~

Bytes from offset 5 onward no longer belong to the file. If the channel's current sequential position is greater than the new size, FileChannel adjusts the position to the new size.

### When Should You Truncate?

- Removing an incomplete trailing log entry after recovery.
- Deleting old data at the end of a file per a retention policy.
- Shrinking a file after relocating active records.
- Resetting a temporary file before rewriting complete contents.

Do not truncate before accurately determining the last valid offset. For important data, keep backups or a journal so you can investigate and recover if offset computation was wrong.

## 9. Expanding a File: truncate Does Not Do This

If truncate is called with a size larger than the current size, the file is not expanded. To grow the size, the application must write data at a new position past EOF or sequentially write the additional bytes.

For example, writing one byte at position targetSize - 1 can raise the logical size to targetSize:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void extendByWritingLastByte(
        FileChannel channel,
        long targetSize) throws IOException {

    if (targetSize < 0) {
        throw new IllegalArgumentException("Size must not be negative");
    }

    long currentSize = channel.size();

    if (targetSize <= currentSize) {
        return;
    }

    ByteBuffer lastByte = ByteBuffer.wrap(new byte[] { 0 });
    writeFullyAt(channel, lastByte, targetSize - 1);
}
~~~

Understand the limits of this approach: when writing at a position past EOF, the file grows to accommodate the new byte, yet the values of the gap between the old EOF and the new byte are not guaranteed by Java to be zero on all implementations. Some filesystems use sparse allocation and return zeros when reading a hole, but do not rely on that behavior if the format explicitly requires zero bytes.

### Expanding and Explicitly Filling with Zeros

If the format requires every new byte to be 0, write the entire expanded region:

The example assumes no other writer changes file size while running. In multi-process applications, invoke under an agreed locking protocol.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void extendWithZeros(
        FileChannel channel,
        long targetSize) throws IOException {

    if (targetSize < 0) {
        throw new IllegalArgumentException("Size must not be negative");
    }

    long position = channel.size();

    if (targetSize <= position) {
        return;
    }

    ByteBuffer zeros = ByteBuffer.allocate(8192);

    while (position < targetSize) {
        zeros.clear();

        int chunk = (int) Math.min(
            (long) zeros.capacity(),
            targetSize - position
        );
        zeros.limit(chunk);

        while (zeros.hasRemaining()) {
            int written = channel.write(zeros, position);

            if (written == 0) {
                throw new IOException("Zero-fill write made no progress");
            }

            position += written;
        }
    }
}
~~~

This method writes zeros in 8 KiB chunks instead of allocating an array as large as the entire expansion region. It can still leave the file partially expanded if an error occurs mid-way. If the new size must be published atomically, create a complete new file and replace the existing file using a safe protocol.

## 10. Checking EOF During Positional Access

With positional reading, offset is the starting read position. If the buffer has space and offset is at or beyond EOF, FileChannel typically returns -1. If the buffer has no space left, the operation may return 0 because no read is needed.

Cases to distinguish:

| State | Result or Handling |
|---|---|
| Offset inside file with data available | Reads partial or full data |
| Offset equals size, buffer has space | EOF, typically returns -1 |
| Offset greater than size, buffer has space | EOF, typically returns -1 |
| Buffer has no space left | No read needed, returns 0 |
| Checked size, then file concurrently truncated | Read may end earlier than expected |

If the format requires a full region, EOF mid-region is an incomplete-data error. If the API allows reading up to the bytes available, a shorter result may be valid. The method's contract should state clearly which cases are acceptable.

### Reading Up to a Region

An API may return the actual number of bytes received rather than requiring the full count. In that case, the caller must track count and avoid processing unfilled buffer slots.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);
int count = channel.read(buffer, offset);

if (count == -1) {
    // No data available at offset.
} else {
    buffer.flip();
    processBytes(buffer, count);
}
~~~

If all 1024 bytes are required, use a loop as shown earlier. Never make one read call and assume the buffer is full.

## 11. Checking Bounds When Updating a Record

Suppose a fixed record is 128 bytes at offset 256. Before updating, confirm the entire range [256, 384) exists:

~~~java
import java.io.EOFException;

long offset = 256;
long recordLength = 128;
long size = channel.size();

if (offset < 0 || offset > size || recordLength > size - offset) {
    throw new EOFException("Record does not lie completely within file");
}
~~~

After verifying, you can perform a positional write. However, add format-level checks as well:

- Does the record have the expected version?
- Does the internal ID match the target object intended for update?
- Is the old checksum valid?
- Does the payload size match the layout?
- Must reserved fields be preserved?

If the record has a checksum covering the whole record, recompute the checksum after modifying a field. If the checksum sits at the end of the record, do not forget to update that region.

### Avoiding Half-Old, Half-New Records

A positional write can write in parts. If a crash occurs after writing data fields but before writing the checksum, the record can become invalid. Several options exist:

- Write the entire new record to a temporary file or new generation.
- Use two slots A/B and a metadata pointer to select the valid slot.
- Use a journal to record intent first and commit later.
- Add sequence/version and checksum to detect partially written state.

Choose a mechanism suited to data criticality and write overhead.

## 12. Concurrent Access and Resizing

One thread can call size(), verify a valid range, and begin reading. Meanwhile, another process truncates the file. The initial check does not lock the file size for the duration of the operation.

Similarly, one process can verify an offset is inside the file while another process expands or alters contents at that region before the write. This is a race condition.

### Using a Locking Protocol

For data shared across multiple processes, use FileChannel.lock() to lock the region across the entire check-and-operate cycle:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateUnderLock(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        long size = channel.size();

        // Check byte range and perform operation while holding the lock.
    }
}
~~~

Whole-file locking can reduce parallelism but is easy to reason about. When locking by range, all participants must agree on how lock ranges map to data regions. FileLock varies across operating systems and filesystems; on many platforms, locks are advisory, so non-compliant processes can still modify the file.

Within the same JVM, also coordinate across threads. Overlapping locks in the same JVM can throw OverlappingFileLockException; do not assume calling lock() from multiple threads queues automatically like ReentrantLock.

### Hold the Lock Across Checking and Operating

Do not do this:

1. Lock.
2. Read size.
3. Unlock.
4. Positional write.

Because between steps 3 and 4, another actor can alter the file. The lock must span the entire protected cycle: reading metadata, checking bounds, reading or writing data, updating checksums, and publishing state.

If backups or restores also need protection, clearly specify which operations participate in the locking protocol.

## 13. FileChannel.position() and Positional I/O Across Threads

Positional read/write methods do not alter the shared sequential position. This is an advantage when multiple threads access independent regions:

~~~java
// Thread A
channel.read(bufferA, 0L);

// Thread B
channel.read(bufferB, 4096L);
~~~

The two operations use different offsets. Nonetheless, if two threads write to the same region, results depend on write ordering and extent. If one thread reads while another writes, the reader may observe before, after, or intermediate states depending on implementation and synchronization.

Do not treat positional I/O as a transaction mechanism. It only removes dependence on the channel's current position pointer.

## 14. Sparse Files and Holes

When writing at an offset beyond the current size, the system may create a hole between the old EOF and the write position. The file has a logical size up to the new last byte, without necessarily allocating physical storage for the entire gap.

Points to remember:

- Files.size() reflects the logical size.
- Physical space consumed can be much smaller than logical size.
- Contents read from a hole should not be assumed from one filesystem's behavior if not guaranteed by the Java contract.
- A sparse file still carries a large logical size and can impact backups, copies, or quotas.
- Applications requiring explicit zero bytes must write zeros explicitly.

If data is backed up using tools that preserve sparse extents, logical size can be preserved without allocating every byte. If a tool does not preserve sparse metadata, the copy may occupy significantly more physical space.

## 15. Testing Resizing and Bounds

Test both before and after states for every operation, not merely that the API throws no exceptions.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Initial size | New empty file | size equals 0 |
| Read bounds | Read first and last byte | Receives exact data |
| Empty range | offset equals size, length equals 0 | Returns empty array |
| Beyond EOF | offset equals size, length equals 1 | Signals EOF or contract-defined result |
| Negative offset | offset less than 0 | Input rejected |
| Negative length | length less than 0 | Input rejected |
| Overflow | offset near Long.MAX_VALUE, positive length | Detected before access |
| Short read | Source returns only partial buffer | Loop completes full read or reports EOF |
| Short write | Buffer written across multiple calls | All bytes written at exact positions |
| Truncate smaller | Shrink size from 100 to 60 | New size is 60, tail discarded |
| Truncate larger | Call truncate with size larger than current | File is not expanded |
| Expand via positional write | Write at offset past EOF | size grows enough to hold new bytes |
| Zero fill | Expand with zero-fill | Every new byte reads back as 0 |
| Sparse file | Write at offset far past EOF | Logical size accurate; physical size system-dependent |
| Concurrent updates | One process truncates while another reads | Error or proper coordination per locking protocol |
| Record integrity | Stop mid-record update | Incomplete record detected via version/checksum/journal |
| Reopen | Close and reopen file | Size and data match committed state |

Tests should use temporary directories and isolated files. Never run truncation or test writes against real data. For concurrency tests, use barriers or latches to control operation ordering instead of relying on random timing.

## 16. Positional Operation Design Workflow

Before implementing positional I/O for a file format, follow this sequence:

1. Define the layout: header, records, index, checksum, and byte order.
2. Choose offset and length conventions; use half-open intervals to avoid off-by-one errors on the last byte.
3. Validate offset, length, and memory limits before allocating.
4. Use positional read/write when access must be independent of current position.
5. Loop until all data is read/written; handle EOF and no-progress conditions.
6. Specify whether operations may expand the file or only update existing regions.
7. When truncating, compute the final valid offset before discarding data.
8. When expanding, decide whether new regions must contain zeros or may be holes.
9. Coordinate locks when size or contents can change concurrently.
10. Design journals, checksums, or generations if updates must survive crashes.
11. Test boundaries, overflow, EOF, short I/O, and the deployment environment.

## Design Checklist

Before putting positional operations into use, verify:

- Are offsets measured from the start of the file or from a base region?
- Are byte ranges represented as [start, end) or offset and length?
- Are negative offsets and lengths checked?
- Is overflow-prone addition avoided when validating bounds?
- Is logical size obtained from FileChannel.size() or Files.size()?
- Does the API require reading all requested bytes or up to available bytes?
- Are positional read/write used when avoiding changes to current position?
- Are short reads and short writes handled in loops?
- Is truncate properly understood to only shorten files?
- Does expanding a file require explicit zero-filling?
- Are sparse regions and logical capacity limits checked?
- Are size checks and data access protected against concurrent modifications?
- Can updating a record leave half-old, half-new data?
- Are appropriate checksums, journals, generations, or backups in place?
- Have EOF, overflow, end-of-file boundaries, and failure recovery been tested?

## Conclusion

Positional access lets an application read and write specific byte ranges without depending on FileChannel's sequential pointer. To use it safely, explicitly define offsets, lengths, and data region boundaries; check sizes before accessing; prevent numeric overflow; and handle short I/O and EOF properly.

FileChannel.truncate only shortens files. To expand a file, the application must write at a new position or explicitly write the entire additional region. Writing past EOF can have filesystem-dependent gap behavior; write zeros explicitly whenever the format requires zero contents.

Finally, positional I/O does not create transactions. When multiple threads or processes modify data concurrently, coordinate with locks and protect the entire check-and-operate cycle. For important data, combine integrity checks, journals, or generations to detect and recover from partial writes.
