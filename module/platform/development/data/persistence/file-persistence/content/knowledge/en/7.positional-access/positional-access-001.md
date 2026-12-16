# When to Use Random Access Instead of Sequential Reading

When working with files, an application can read sequentially from start to end or jump directly to a data region in the middle of the file. The first approach is **sequential access**; the second is **random access** (or positional access). The right choice depends on how the application locates data, file size, record format, access frequency, and update requirements.

Sequential reading is generally efficient when most or all of the file needs to be processed, because the operating system and storage device can read ahead contiguous regions. Random access is useful when the application only needs a few records at known positions, such as reading an account by ID, looking up an entry in an index file, or updating a fixed-size field. With random access, the application needs a way to determine the offset and length of the data; without an index or a supporting format, finding a record may still require a sequential scan.

In Java, `FileChannel` supports reading and writing at a specific position without changing the channel's current position. `RandomAccessFile` provides a `seek()` operation based on a shared pointer. `Path` and `Files` remain useful for managing paths, metadata, and common file operations. This lesson explains when to use each access pattern, how to design offsets and indexes, and the performance and consistency risks involved.

## 1. Sequential Access and Random Access

### Sequential Access

Sequential access reads data in positional order, typically from the beginning of the file to the end. The application reads a block, processes it, and then reads the next block. This approach fits:

- Scanning an entire log or event file.
- Copying, compressing, encrypting, or computing a checksum for the whole file.
- Reading line-oriented data such as CSV, JSON Lines, or logs.
- Rebuilding an index by iterating over all records.
- Streaming data processing without holding the entire file in RAM.

### Random Access

Random access jumps to the read or write location based on a byte offset. The application can read a region near the start of the file, and then a region near the end of the file without reading all the bytes in between. This approach fits:

- Looking up a record by ID when an index maps IDs to offsets.
- Reading a page or block in a structured file format.
- Accessing a fixed-size record via position calculation.
- Updating a small data region inside a large file.
- Sampling or reading a subset of scattered entries.

| Criterion | Sequential | Random |
|---|---|---|
| Access order | In positional order | Can jump to any offset |
| Data read | Usually most or all of the file | Only selected regions |
| Supporting structure | May only need record boundaries | Usually needs offsets, an index, or fixed records |
| Read-ahead utilization | Generally good | Can be poor if positions are scattered |
| Complexity | Generally simpler | Requires managing indexes, offsets, and update synchronization |
| Typical use cases | Log scanning, copying, import/export | Key lookup, block reading, in-place updates |

The two patterns are not mutually exclusive. An application can read sequentially to build an index, then use the index for random access. A file-based database can also use random access for queries and sequential access for backups or compaction.

## 2. Choosing an Access Pattern by Workload

Start with the question: does the application need to process most bytes in the file or only a small fraction?

| Workload Pattern | Usually Suitable Choice | Reason |
|---|---|---|
| Computing a hash for the entire file | Sequential | Every byte must be read |
| Replaying an entire journal | Sequential | Events must be applied in order |
| Finding a record by ID with an existing index | Random | The index provides the offset for direct reading |
| Reading the Nth fixed-size record | Random | The offset can be computed via multiplication and addition |
| Filtering all records by an unindexed condition | Sequential | Every record still has to be inspected |
| Updating a field in a fixed-size record | Random, controlled | Only the byte range that changes needs to be written |
| Exporting all data | Sequential | Ordered reads help coalesce I/O |
| Reading several nearby blocks | Grouped random or sequential within a region | Offsets can be sorted to reduce seeks |

If there is only a single random access but building the index requires scanning the entire file, the cost of building the index can exceed scanning directly. Conversely, if the same file is looked up thousands of times, the cost of creating and maintaining the index is typically amortized across many reads.

## 3. Sequential Reading with Buffered Streams

For whole-file scans, `BufferedInputStream` can be used to read in blocks. The following example counts total bytes read without loading the entire file into memory:

```java
import java.io.BufferedInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static long countBytes(Path path) throws IOException {
    byte[] buffer = new byte[64 * 1024];
    long total = 0;

    try (InputStream in = new BufferedInputStream(
            Files.newInputStream(path), 64 * 1024)) {
        int count;
        while ((count = in.read(buffer)) != -1) {
            total += count;
            processBlock(buffer, count);
        }
    }

    return total;
}
```

Each `read` call may return fewer bytes than the array capacity. Only `buffer[0]` through `buffer[count - 1]` hold valid new data. Buffering reduces small read calls, while `processBlock` handles each chunk as soon as it arrives. This approach suits large files because memory usage does not grow with the total file size.

If the data is text, use `BufferedReader` with an explicitly specified charset. If the data is record-structured, the parser must retain incomplete data across reads; never assume each `read` returns exactly one record.

## 4. Positional Access with `FileChannel`

`FileChannel` provides read and write methods that accept a position parameter:

- `read(ByteBuffer dst, long position)` reads at the specified offset.
- `write(ByteBuffer src, long position)` writes at the specified offset.

These methods do not modify the channel's current position. This is an important difference from `read(ByteBuffer)` and `write(ByteBuffer)`, which use the current position and update it after the operation.

Example of reading a byte range from a file:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readRange(Path path, long offset, int length)
        throws IOException {
    if (offset < 0 || length < 0) {
        throw new IllegalArgumentException("Invalid offset or length");
    }

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long size = channel.size();
        if (offset > size || length > size - offset) {
            throw new EOFException("Requested range exceeds file size");
        }

        ByteBuffer buffer = ByteBuffer.allocate(length);
        long position = offset;
        int zeroReads = 0;

        while (buffer.hasRemaining()) {
            int count = channel.read(buffer, position);
            if (count < 0) {
                throw new EOFException("Unexpected end of file");
            }
            if (count == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("Read made no progress");
                }
                Thread.yield();
                continue;
            }

            zeroReads = 0;
            position += count;
        }

        return buffer.array();
    }
}
```

The function validates offset and length before allocating, avoiding integer overflow in `offset + length` by comparing `length > size - offset`. The loop continues until enough bytes are received because a single read does not necessarily fill the buffer. For a normal file channel, reads usually make progress; limiting zero-byte returns avoids an infinite loop under an unusual provider.

Offsets in the API are byte counts from the beginning of the file, not character counts, line numbers, or record numbers. If a file uses UTF-8, you cannot multiply a character count by a constant to get an offset because each code point may occupy a different number of bytes.

## 5. `RandomAccessFile` and the Shared Pointer

`RandomAccessFile` provides `seek(long)` to set the read/write pointer at a position:

```java
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Path;

static int readIntAt(Path path, long offset) throws IOException {
    try (RandomAccessFile file = new RandomAccessFile(
            path.toFile(), "r")) {
        file.seek(offset);
        return file.readInt();
    }
}
```

Common constructor modes are `"r"` for read-only and `"rw"` for read/write. `seek` mutates the object's pointer. Therefore, if multiple threads share a single `RandomAccessFile`, a `seek` followed by `read` sequence can interleave and read from the wrong position. You must lock around the entire operation sequence or use `FileChannel` positional operations to avoid sharing a current pointer.

`RandomAccessFile.getChannel()` returns a `FileChannel` that shares its file position with the `RandomAccessFile`. Do not assume the two objects have independent pointers. If using both APIs, unify position management and synchronization.

`RandomAccessFile` is convenient for simple examples or legacy formats. For modern NIO designs, `FileChannel` is usually more flexible because it supports positional read/write, file locking, and buffer operations.

## 6. Fixed-Size Records

If every record has the same byte size, the position of the `n`th record can be calculated directly:

\[
offset(n) = headerSize + n \times recordSize
\]

For example, a file has a 64-byte header and each record is 128 bytes long. The record at index 10 starts at offset `64 + 10 * 128 = 1344`.

```java
static long recordOffset(long index, long headerSize, long recordSize) {
    if (index < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record layout");
    }

    return Math.addExact(
            headerSize,
            Math.multiplyExact(index, recordSize));
}
```

`Math.multiplyExact` and `Math.addExact` detect numeric overflow instead of silently producing a wrong offset. After computing the offset, you still need to check that the data range lies within the file size and that the record matches the expected format version.

Fixed records are convenient for direct access, but require a clear byte representation:

- Use fixed-size integers, such as 4-byte `int` or 8-byte `long`.
- Choose an explicit byte order, such as big-endian or little-endian.
- Specify text field lengths and padding rules; do not use character length in place of byte length.
- Include a version, status, or checksum field if the format needs to detect corruption.
- Do not change record size across versions without a migration mechanism.

A record containing a variable-length UTF-8 name field is no longer a fixed-size record just because the number of business fields is the same. To keep a fixed size, allocate a fixed byte region for that field and define how overflow is handled.

## 7. Variable-Length Records Require an Index

With records of varying sizes, you cannot compute offsets with a simple multiplication. For example, one JSON record is 80 bytes long, the next is 230 bytes, and the third is 120 bytes. To read the third record, the application needs to know where it starts.

An index can store a mapping:

| Key | Offset | Length | Revision |
|---|---:|---:|---:|
| `user-17` | 64 | 80 | 3 |
| `user-42` | 144 | 230 | 8 |
| `user-91` | 374 | 120 | 2 |

Lookup workflow:

1. Find the key in the in-memory index or index file.
2. Retrieve the record's offset and length.
3. Verify that offset/length fall within the file bounds.
4. Use a positional read to read the exact byte range.
5. Decode and verify version and checksum before returning the data.

An index can be a hash index for key lookups, a B-tree for ordered queries, or a sparse index for sorted files. A sparse index only stores one milestone every group of records; the application jumps to the nearest milestone and sequentially scans a short segment. This reduces index size while preserving most of the benefits of random access.

If the index resides only in RAM, startup may have to scan the entire file to rebuild it. For large files, you can persist the index or an index snapshot with version and checksum, provided there is a way to verify it matches the primary data.

## 8. Example: Reading a Fixed-Size Record by Offset

Suppose each record consists of two fields `long id` and `long balance`, both 8-byte big-endian, totaling 16 bytes. The file header is 32 bytes long.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

record Account(long id, long balance) {}

static Account readAccount(Path path, long index) throws IOException {
    final long headerSize = 32;
    final int recordSize = 16;
    long offset = recordOffset(index, headerSize, recordSize);

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        if (offset > channel.size() || recordSize > channel.size() - offset) {
            throw new EOFException("Account record is outside the file");
        }

        ByteBuffer buffer = ByteBuffer.allocate(recordSize)
                .order(ByteOrder.BIG_ENDIAN);
        long position = offset;
        int zeroReads = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer, position);
            if (count < 0) {
                throw new EOFException("Incomplete account record");
            }
            if (count == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("Read made no progress");
                }
                Thread.yield();
                continue;
            }
            zeroReads = 0;
            position += count;
        }

        buffer.flip();
        return new Account(buffer.getLong(), buffer.getLong());
    }
}
```

The example assumes the header has already been verified and `recordOffset` is the offset calculation helper from earlier. In production code, limit zero-progress reads as in the `readRange` example, check header magic/version, and verify the checksum if the format includes one. `record` here is a Java record, requiring Java 16 or newer; for older Java versions, a regular class can be used.

Random access lets you read a single record without reading preceding records. However, if thousands of consecutive records must be read, reading each record individually can generate many small operations; reading a contiguous region or grouping nearby offsets can be more efficient.

## 9. Positional Writing and In-Place Update Risks

`FileChannel.write(buffer, position)` allows writing at a specific offset. For example, rewriting the balance field in a fixed record:

```java
static void writeBalance(
        Path path, long recordIndex, long newBalance)
        throws IOException {
    final long headerSize = 32;
    final int recordSize = 16;
    final int balanceOffset = 8;

    long position = Math.addExact(
            recordOffset(recordIndex, headerSize, recordSize),
            balanceOffset);

    ByteBuffer value = ByteBuffer.allocate(Long.BYTES)
            .order(ByteOrder.BIG_ENDIAN)
            .putLong(newBalance);
    value.flip();

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.WRITE)) {
        long size = channel.size();
        if (position > size || Long.BYTES > size - position) {
            throw new IOException("Account record is outside the file");
        }

        int zeroWrites = 0;
        while (value.hasRemaining()) {
            int count = channel.write(value, position);
            if (count == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("Write made no progress");
                }
                Thread.yield();
                continue;
            }
            zeroWrites = 0;
            position += count;
        }
        channel.force(true);
    }
}
```

This is an example of positional write, not yet a safe update transaction. If the process stops mid-write, the field may be only partially updated. If multiple processes update the record concurrently, two writes can overwrite each other. `force(true)` requests synchronization of the file's data and metadata after the operation; it does not turn multiple writes into an atomic transaction and does not resolve concurrent conflicts.

The example checks size before writing because the goal is updating an existing record. If writing at a position past the current size, the file may be extended; the contents of the gap between the old EOF and the new offset should not be assumed to be zero bytes. If business logic requires allocating a new region, initialize that region according to the format and update the index/metadata using a recoverable protocol.

For critical data, you can use a write-ahead log, append a new versioned record and update the index, or write a new snapshot file and publish it via a manifest. For fixed records, you can add a checksum, sequence, and commit status to detect partially written records. Choose the approach based on acceptable data loss and recovery cost.

## 10. Current Position and Positional I/O with Multiple Threads

`FileChannel` has methods that use the current position:

```java
channel.position(offset);
channel.read(buffer);
```

These two calls use the channel's position state. If two threads concurrently change `position` and then read, operations can interleave and read unintended regions. You can synchronize around the sequence or use a positional read:

```java
channel.read(buffer, offset);
```

Positional read does not alter the channel's current position, so multiple threads can request different regions without contending on a shared pointer. Even so, it does not automatically guarantee data immutability during the read. If another thread is writing or replacing the file, the application still needs locking, snapshots, or a versioning protocol to ensure readers see a consistent state.

Positional write also does not alter the current position, but two threads writing to the same byte range can still conflict. Synchronization per record or data region is required, such as `FileLock`, an in-JVM lock, or a single writer. `FileLock` often has OS-dependent semantics and may be advisory; all processes must follow the same protocol.

## 11. Random Access and Device Characteristics

Random access is not always faster than sequential reading.

- **HDD:** moving the read head between positions incurs seek cost and rotational latency. Many small reads at scattered positions can be significantly slower than a single sequential read.
- **SSD/NVMe:** without a mechanical head, random reads are typically less costly than on HDDs, but still incur I/O overhead, queueing, controller latency, and metadata handling. Sequential reads can still achieve higher throughput.
- **Network filesystems:** each read can incur network and protocol latency. Coalescing nearby regions or caching the index can matter more than increasing the number of positional reads.
- **Page cache:** if data is already in RAM, random reads can be fast; warm benchmarks can mask true device access costs.

If multiple offsets must be read, consider coalescing nearby requests into larger regions, sorting by offset, and reading sequentially within each region. However, if result ordering is semantically meaningful, preserve the original keys or positions to return results in the requested order.

## 12. Memory-Mapped Files for Repeatedly Accessed Regions

`FileChannel.map()` maps a region of a file into memory and returns a `MappedByteBuffer`. The application can access bytes through the buffer like a memory region, which is useful for large structured files with repeated access patterns.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileChannel.MapMode;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte readMappedByte(Path path, long offset) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        if (offset < 0 || offset >= channel.size()) {
            throw new IndexOutOfBoundsException("Offset outside file");
        }

        ByteBuffer mapped = channel.map(
                MapMode.READ_ONLY, offset, 1);
        return mapped.get(0);
    }
}
```

The example maps only a single byte to illustrate the API. In practice, map larger regions to avoid creating a mapping per byte. Mapping size and address limits depend on the JVM, operating system, and Java version; for very large files, it is often necessary to map sliding windows instead of the entire file at once.

Memory mapping does not mean all data is immediately loaded into RAM. The OS faults pages into memory as the application accesses them. `MappedByteBuffer.force()` can request flushing changes in the mapped region to the device, but does not replace transaction design or guarantee atomicity for a multi-field record. Mapping lifecycle and release must also be considered because unmapping lacks a uniform, direct, simple API across all Java versions.

For small or infrequent random accesses, `FileChannel.read(buffer, offset)` is usually easier to manage. For large data regions accessed repeatedly, memory mapping may be worth evaluating after benchmarking.

## 13. Keeping the Index Consistent with Data

Random access is only useful when the index points to valid data. If a record is written but the index is not yet updated, lookups may miss the new record. If the index is updated before the data is durable, the index may point to an incompletely written region.

An append workflow can proceed as follows:

1. Allocate a sequence number and build the new record with key, length, payload, and checksum.
2. Write the record to the journal or data file at the determined offset.
3. Synchronize the data at the required commit boundary.
4. Update the index to map the key to the new offset.
5. Publish the new index with a safe snapshot/manifest if the index is stored in a separate file.

If a crash occurs between steps, the next startup must know which index state was confirmed and be able to rebuild missing entries from the journal. Do not update two independent files and assume they always change simultaneously. A common approach is treating the journal as the source of truth and the index as derived data that can be regenerated.

For a separately stored index, you can write the new version to a temporary file, verify its checksum, synchronize it, and then rename it or update a manifest. Keep the old index until the new version is published. If the index can be rebuilt within acceptable time, recovery can delete a corrupted index and recreate it by sequentially scanning the primary data.

## 14. When to Combine Both Approaches?

Many real-world systems use a hybrid strategy:

- Sequentially scan the journal to restore state or rebuild the index.
- Use the index for random lookup of frequently requested records.
- Coalesce nearby offsets into block reads instead of issuing thousands of tiny I/Os.
- Use sequential access for backups, exports, checksums, and compaction.
- Use random access for lookups, single-record updates, and reading specific pages.

For example, a data store appends records sequentially into segments. An in-RAM index maps keys to segment ID, offset, and length. On lookup, the application finds the offset in the index and performs a positional read on the exact region. On restart, the application reads a persisted index snapshot and replays the journal from the last sequence to bring the index up to date. During compaction, the application sequentially scans live records and writes them to a new segment.

A hybrid strategy fits workloads with frequent key queries that also need periodic full-data operations. However, it adds index maintenance, versioning, and recovery overhead; implement it only when actual access patterns justify it.

## 15. Benchmarking and Testing

To compare sequential and random access, use the same data and conditions. A benchmark can measure:

- Time to sequentially scan the entire file.
- Time to randomly read a single record via the index.
- Time to randomly read many records across different offset distributions.
- Performance when offsets are clustered versus spread across the entire file.
- p50, p95, p99 latencies, throughput, and IOPS.
- Index memory footprint and startup index rebuild cost.
- Warm cache versus cold cache performance.

Do not compare one cold sequential scan against thousands of warm random reads and draw general conclusions. Separate index construction time from lookup time, or report both. For frequently changing data, also measure index update and synchronization overhead.

Key test scenarios:

| Scenario | What to Verify |
|---|---|
| Negative offset or exceeding file size | Rejected before reading/writing |
| Read range partially past EOF | Signals EOF or handles per explicit policy |
| `read` returns fewer bytes than requested | Loop continues until complete or EOF is reached |
| Write at offset extends the file | Size and gap region handled properly per format |
| Index points to wrong offset | Checksum, key, or revision detects data mismatch |
| Process stops between data write and index update | Recovery rebuilds index from authoritative source |
| Two threads read/write the same record | Locking or versioning prevents observing inconsistent state |
| File replaced while in use | Snapshot/locking mechanism determines which version readers use |

## 16. Access Pattern Selection Checklist

Before choosing an API, answer:

- What percentage of the file's data does the application need?
- Are reads ordered or focused on specific keys?
- Is there a reliable index or offset calculation?
- Are records fixed-size or variable-length?
- Are offsets and lengths bounds-checked and overflow-checked?
- Do multiple threads share a pointer or write to the same data region?
- How is the index updated and recovered if the process stops mid-operation?
- Is the target storage an HDD, SSD, NVMe, or network filesystem?
- Does the benchmark represent realistic offset distributions and cache states?

Choose sequential reading when processing most of the data or when no useful index exists. Choose random access when the application already knows the positions to read, has an offset-friendly format, or has a reliable index. Use `FileChannel` positional I/O when accessing multiple regions without sharing a current pointer; use `RandomAccessFile` when a simple `seek` model fits and concurrency is controlled. For systems that perform both key lookups and full scans, combining an index with sequential operations is usually the practical choice.

Random access reduces the amount of data read when positions are known, but requires extra structure to locate and verify those positions. Sequential access is simple and leverages block reads well, but may scan unnecessary data. The right decision comes from access patterns, file layout, recovery requirements, and measurements in the deployment environment.
