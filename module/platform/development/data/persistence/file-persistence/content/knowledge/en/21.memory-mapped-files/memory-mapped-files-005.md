# Windowed Mapping for Large Files

Memory mapping lets an application access file contents through virtual memory rather than manually reading blocks with standard I/O calls. For small files, the entire file can be mapped into a single buffer. However, when files grow to many gigabytes or terabytes, mapping the whole file with one `MappedByteBuffer` is not suitable: this buffer uses `int` indexing, a single mapping has a size limit, and holding too many mappings at once can put pressure on address space, the page cache, and operating system resources.

**Windowed memory mapping** is the technique of mapping only a small region of the file at a time. The application uses a `long` offset to locate the region across the whole file, while `int` indices are used only inside the current window. Once finished, the application advances to the next window. This approach keeps resource usage bounded while still allowing processing of files larger than a single buffer's limit.

This lesson focuses on Java NIO `FileChannel`, `MappedByteBuffer`, choosing window sizes, handling records that cross window boundaries, managing mapping lifetimes, and testing on large files. `MappedByteBuffer` examples assume Java 17 or later; the `MemorySegment` section uses the Foreign Function & Memory API standardized in Java 22.

## 1. Why Is Windowing Needed?

A memory mapping does not mean the entire file is loaded into RAM immediately. The operating system maps a file region into the virtual address space; data pages are typically loaded into the page cache when accessed by the application. Mapping lets the OS manage paging data in and out of memory, but does not eliminate page faults, physical I/O costs, or address space limits.

There are three main reasons to use windowing.

### `MappedByteBuffer` Limitations

`MappedByteBuffer` extends `ByteBuffer`, which has `int` capacity and access positions. `FileChannel.map(MapMode, long, long)` takes offset and size as `long`, but the returned region is still a buffer whose size is bounded by `Integer.MAX_VALUE`. A single `MappedByteBuffer` cannot arbitrarily represent a region larger than this limit.

Even when a file is smaller than the limit, mapping the whole file may be unsuitable if the application only needs to scan part of it or wants to bound its working set. Partitioning the file into small regions lets you reuse the same algorithm on very large files.

### System Resource Limits

Each mapping occupies a virtual address range and carries management overhead. Creating thousands of tiny mappings can add overhead; creating one gigantic mapping can increase pressure on address space and the page cache. Window size must balance mapping count, access locality, and available resources.

### Separating File-Wide Position from Buffer Position

A large file requires a `long` global offset, whereas a `MappedByteBuffer` window only allows access via `int` indices.

Example:

~~~text
File: 9 GiB

Global offset (long)
0                256 MiB          512 MiB          768 MiB
|----------------|----------------|----------------|
|   window 0     |   window 1     |   window 2     | ...

Window 1:
  fileOffset = 268,435,456
  windowLength = 268,435,456
  local index = 0 .. 268,435,455
~~~

When switching windows, the global offset increases; the buffer's local index starts back at 0. Never cast a global offset to `int`.

## 2. Basic Concepts and Formulas

A mapping window is defined by three values:

| Value | Recommended type | Meaning |
|---|---|---|
| `fileSize` | `long` | File size at the time the operation starts |
| `windowOffset` | `long` | Starting position of the window in the file |
| `windowLength` | `int` for `MappedByteBuffer` | Number of bytes mapped in the window |
| `localIndex` | `int` | Byte position inside the buffer |
| `globalOffset` | `long` | Byte position in the entire file |

The window uses a half-open interval:

\[
[windowOffset,\ windowOffset + windowLength)
\]

The byte at `localIndex` corresponds to the global byte:

\[
globalOffset = windowOffset + localIndex
\]

Given target window size `windowSize`, current offset `offset`, and file size `fileSize`:

\[
windowLength = \min(windowSize,\ fileSize - offset)
\]

After processing completes:

\[
offset_{next} = offset + windowLength
\]

Using `fileSize - offset` after verifying `offset` is in range avoids potential overflow in `offset + windowSize`. Before each map, verify `0 <= offset <= fileSize` and `windowLength > 0`.

### The Last Window Is Usually Smaller

If the file size is not divisible by the window size, the final window maps only the remaining bytes.

Example 610 MiB file with 256 MiB windows:

| Window | Offset | Length |
|---|---:|---:|
| 0 | 0 MiB | 256 MiB |
| 1 | 256 MiB | 256 MiB |
| 2 | 512 MiB | 98 MiB |

Never try to map 256 MiB starting at offset 512 MiB because that range extends past EOF.

### Empty Files

A file of size 0 has no byte range to process. Skip the mapping loop when `fileSize == 0`; there is no need to create an empty mapping just to receive a buffer containing no data.

## 3. Choosing a Window Size

There is no single optimal window size for every application. It depends on workload type, RAM capacity, address space, filesystem, platform, thread count, and record size.

Some starting points for benchmarking:

| Window size | Characteristics |
|---|---|
| 4–16 MiB | Small mappings, frequent window switches |
| 32–64 MiB | Conservative starting point for many workloads |
| 128–256 MiB | Fewer map calls, suits sequential scans if working set allows |
| 512 MiB and above | Requires real measurement; can increase memory and mapping pressure |

These figures are experimental starting points, not fixed limits or recommendations. With `MappedByteBuffer`, each window must be less than or equal to `Integer.MAX_VALUE`; in practice, keep it substantially lower to avoid creating huge buffers and to retain tunability.

### Influencing Factors

- **Sequential access:** larger windows can reduce map/unmap calls, though gains depend on OS page cache and prefetching.
- **Random access:** mapping a large region does not mean all pages are read; index design and locality are needed to avoid scattered page faults.
- **Record size:** for fixed-size records, the window should be a multiple of record size to prevent records from being split across two windows.
- **Thread count:** many threads holding mappings concurrently increase the total number of mapped regions.
- **System resources:** address space limits, page tables, file descriptors, and OS caching policies all matter.
- **Mapping lifetime:** if old buffers remain referenced, mappings can stay alive; do not rely solely on the loop moving on to a new window.

### Measure Instead of Guessing

Benchmark multiple window sizes with the same data and workload. Record throughput, latency, page faults if measurable, concurrent mapping count, resident memory, and window open/close overhead. Compare against `FileChannel.read` using standard `ByteBuffer`; memory mapping is not always faster than buffered I/O.

## 4. Mapping Window by Window with `FileChannel`

With `MappedByteBuffer`, each window needs an `int` size while the file offset stays `long`.

Example mapping helper:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;

static MappedByteBuffer mapReadOnlyWindow(
        FileChannel channel,
        long fileSize,
        long offset,
        int windowSize) throws IOException {

    if (offset < 0 || offset > fileSize) {
        throw new IllegalArgumentException("offset out of file range");
    }
    if (windowSize <= 0) {
        throw new IllegalArgumentException("windowSize must be greater than 0");
    }
    if (offset == fileSize) {
        throw new IllegalArgumentException("no bytes to map");
    }

    long remaining = fileSize - offset;
    int length = (int) Math.min((long) windowSize, remaining);

    return channel.map(
        FileChannel.MapMode.READ_ONLY,
        offset,
        length
    );
}
~~~

The helper assumes `fileSize` was captured at the start and the file is not truncated or structurally altered during processing. For files actively updated by a writer, a separate synchronization protocol is required; see the consistency section below.

### Sequential Scan of an Entire File

The following example opens each window, processes bytes in that window, and advances to the next region. `processWindow` is where the application parses or computes.

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void scanFile(Path path, int windowSize) throws IOException {
    if (windowSize <= 0) {
        throw new IllegalArgumentException("windowSize must be greater than 0");
    }

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {

        long fileSize = channel.size();
        long offset = 0;

        while (offset < fileSize) {
            MappedByteBuffer window = mapReadOnlyWindow(
                channel,
                fileSize,
                offset,
                windowSize
            );

            processWindow(window, offset);

            offset += window.capacity();
        }
    }
}

static void processWindow(
        MappedByteBuffer window,
        long fileOffset) {

    for (int i = 0; i < window.limit(); i++) {
        byte value = window.get(i);
        consumeByte(fileOffset + i, value);
    }
}

static void consumeByte(long absoluteOffset, byte value) {
    // Replace with application logic.
}
~~~

In the example, `window.capacity()` is an `int` added to a `long` offset. `window.get(i)` uses absolute access, leaving the buffer position unchanged. If positional reads are needed, manage `position`/`limit` explicitly and never share a mutable cursor across threads.

### Do Not Keep All Windows in a List

Avoid accumulating every `MappedByteBuffer` in a `List`. Doing so retains references to old mappings and can elevate mapping resource consumption until the entire list is freed. Once a window is processed, drop references and move on; unmap management differs between older and newer APIs, as covered later.

## 5. Mapping Files with Headers and Data Starting at Non-Zero Offsets

Many file formats have a header containing magic, version, record size, or index offsets. If records begin at `dataStart`, do not assume the first record's offset is 0.

Example:

~~~text
0                 64
|-----------------|
| header (64 B)   | record 0 | record 1 | ...
                  ^
                  dataStart
~~~

If each record is 24 bytes long, the starting position of the $n$-th record is:

\[
recordOffset(n) = dataStart + n \times recordSize
\]

Check that multiplication/addition does not overflow and stays within `fileSize`. `Math.multiplyExact` and `Math.addExact` can be used when computing offsets from record counts.

### Validate the Header Before Mapping Data

Safe sequence:

1. Read the small header via `FileChannel.read` or map a dedicated header region.
2. Verify magic bytes and version.
3. Check record size, `dataStart`, and offsets in the header.
4. Confirm values are non-negative and lie within the file.
5. Only then map data windows.

Never trust an offset or length from a header before validating it; a corrupted file can hold values that cause the application to map out-of-range regions or allocate oversized buffers.

## 6. Fixed-Size Records and Window Boundaries

For fixed-size records, the simplest approach is picking a window size that is a multiple of `recordSize`. Each window, except when trailing data is an incomplete record, then ends cleanly on a record boundary.

Example 16-byte records and 64 MiB target window:

\[
windowSize = \left\lfloor \frac{targetSize}{recordSize} \right\rfloor \times recordSize
\]

If `targetSize` is already divisible by `recordSize`, no rounding is needed. With a header, compute alignment from `dataStart`; the first window must start right at the first record, not always at offset 0.

### Example Reading 16-Byte Records

Suppose each record contains `long id` and `long value`, in big-endian byte order:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void scanFixedRecords(
        Path path,
        int targetWindowSize) throws IOException {

    final int recordSize = 16;

    if (targetWindowSize < recordSize) {
        throw new IllegalArgumentException(
            "window must hold at least one record"
        );
    }

    int windowSize =
        (targetWindowSize / recordSize) * recordSize;

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {

        long fileSize = channel.size();

        if (fileSize % recordSize != 0) {
            throw new IOException("File ends with an incomplete record");
        }

        long offset = 0;

        while (offset < fileSize) {
            long remaining = fileSize - offset;
            int length = (int) Math.min(
                (long) windowSize,
                remaining
            );

            MappedByteBuffer window = channel.map(
                FileChannel.MapMode.READ_ONLY,
                offset,
                length
            );
            window.order(ByteOrder.BIG_ENDIAN);

            for (int local = 0;
                    local < length;
                    local += recordSize) {

                long id = window.getLong(local);
                long value = window.getLong(local + Long.BYTES);

                processRecord(offset + local, id, value);
            }

            offset += length;
        }
    }
}

static void processRecord(
        long absoluteOffset,
        long id,
        long value) {
    // Replace with business logic.
}
~~~

Because `fileSize` must be divisible by `recordSize` and all windows prior to the last have a length that is a multiple of `recordSize`, the final window also ends on a record boundary. The example omits a header; if a header is present, verify `fileSize - dataStart` is divisible by `recordSize` and start mapping at `dataStart`.

### When Record Size Does Not Divide Window Size

If a 64 MiB window is used for 20-byte records, the remainder can split the last record of a window in half. Do not parse the leading portion in the current window and treat the remainder in the next window as a new record.

Two strategies:

- Adjust the window size to a multiple of record size.
- Retain the incomplete trailing bytes, prepend them to the leading bytes of the next window, and then parse.

For fixed-size records, the first strategy is usually simpler and less error-prone.

## 7. Variable-Length Records and Data Crossing Window Boundaries

Variable-length records usually have a header containing length followed by payload:

~~~text
[length: 4 bytes][payload: length bytes]
[length: 4 bytes][payload: length bytes]
...
~~~

A record can start at the end of the current window and finish in the next window. The parser must know which offset the record starts at and whether all its bytes are available; never assume each window is a self-contained data unit.

### Carry-Over Strategy

Retain trailing bytes that do not yet form a complete record, and combine them with the beginning of the next window:

1. Put the carry from the previous iteration at the start of a temporary buffer.
2. Append bytes from the current window.
3. Parse complete records according to framing.
4. Retain trailing bytes insufficient for a header or payload.
5. Pass the carry to the next iteration.
6. After the final window, if carry is non-empty, report a truncated record or handle per format rules.

Logic example:

~~~text
carry = empty

for each mapped window:
    input = carry + bytes(window)
    cursor = start(input)

    while input contains complete header:
        length = readLength(input, cursor)
        validate 0 <= length <= MAX_RECORD_SIZE

        if input does not contain the whole payload:
            break

        parseRecord(input, cursor, length)
        cursor = cursor + headerSize + length

    carry = input[cursor .. end]

after last window:
    if carry is not empty:
        report incomplete trailing record
~~~

Bound `MAX_RECORD_SIZE` before allocating or retaining carry. If the format has no record limit, a single record could be nearly as large as the file; in that case, design a streaming parser or use temporary disk staging instead of holding unbounded payloads in RAM.

### Avoid Re-Processing Overlap Regions

A variant is mapping windows with an overlap region. If the next window re-reads trailing bytes of the previous window, the parser must only process records whose start offset falls within the new portion of the current window. Otherwise, records in the overlap region will be processed twice.

Carry-over is usually easier to reason about when parsers read sequentially. Overlap can be useful for pattern-matching algorithms needing a fixed lookahead.

## 8. Offset Alignment and Operating System Granularity

Some native operating system APIs require mapping offsets to be aligned to allocation granularity. Windows and POSIX systems have different granularity rules. When calling native mapping APIs directly via JNI or custom FFM native calls, the application may need to round the offset down to a supported boundary and add the delta back to find the actual data position.

With Java `FileChannel.map`, pass the logical file offset; the JDK implementation handles the necessary alignment details at the OS layer. Do not round offsets manually in the application and forget to add the delta back, as that can cause the parser to read the wrong starting bytes. Only align manually when using a native API whose contract explicitly requires it.

### Record Alignment vs. OS Alignment

The two alignments solve different problems:

- **OS mapping alignment:** requirement for native mappings to start at a supported offset.
- **Record alignment:** ensures windows start/end on data format record boundaries.

Java `FileChannel` handles OS alignment; the application still needs to handle record alignment. For fixed-size records, choose `dataStart` and `windowSize` so windows fall on record boundaries.

### Overflow-Checked Offset Calculation Example

When calculating record position by index:

~~~java
static long recordOffset(
        long dataStart,
        long recordNumber,
        long recordSize) {

    if (dataStart < 0 || recordNumber < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("invalid offset arguments");
    }

    long relative = Math.multiplyExact(recordNumber, recordSize);
    return Math.addExact(dataStart, relative);
}
~~~

`Math.multiplyExact` and `Math.addExact` throw `ArithmeticException` if the calculation overflows `long`. Convert this error to `IOException` or a format error depending on the application layer.

## 9. Random Access Using Windows

For random access, the application can compute which window contains a global offset:

\[
windowIndex = \left\lfloor \frac{absoluteOffset}{windowSize} \right\rfloor
\]

\[
windowStart = windowIndex \times windowSize
\]

\[
localIndex = absoluteOffset - windowStart
\]

Example:

~~~text
windowSize = 64 MiB
absoluteOffset = 150 MiB

windowIndex = 2
windowStart = 128 MiB
localIndex = 22 MiB
~~~

`localIndex` fits in `int` because it is smaller than `windowSize`. However, verify `absoluteOffset` lies in `[0, fileSize)` before computing.

### Window Caching

If the same regions are accessed repeatedly, a bounded cache of active windows can be kept. The cache needs an eviction policy and mapping lifecycle management:

- Bound the number of windows or total mapped capacity.
- Do not evict a window currently used by another thread.
- Do not retain references to evicted mappings if you want mappings released.
- Avoid mapping the same region multiple times due to races; use locks or atomic cache population.
- For random access, benchmark cache hit rates and page faults, not just `map` call counts.

Do not create one mapping per record. Overly frequent map/unmap cycles can cost more than memory mapping saves. Map regions large enough around data with locality.

### Primitives Crossing Window Boundaries

Values such as a `long` or multi-byte header can start in the final bytes of a window. Before calling `getLong(localIndex)`, verify `localIndex + Long.BYTES` does not exceed `limit`. If it does, read the remaining bytes from the current window and the rest from the next window, or use a small buffer to assemble the bytes.

Do not assume every offset in the file is aligned to primitive size. `ByteBuffer` can read primitives at arbitrary offsets if enough bytes exist, though the application must respect the format and check bounds.

## 10. Byte Order and Reading Data

`ByteBuffer` defaults to `BIG_ENDIAN`. The file format must specify byte order explicitly; do not rely on the host machine's CPU architecture.

~~~java
window.order(ByteOrder.LITTLE_ENDIAN);
long id = window.getLong(localOffset);
int flags = window.getInt(localOffset + Long.BYTES);
~~~

If each window is freshly created, set byte order on every buffer. If using `duplicate` or `slice`, check the view's byte order rules and set `order` explicitly after creating the view instead of assuming the setting is preserved as desired.

Absolute reads like `getInt(index)` and `getLong(index)` do not modify `position`. This helps when multiple code paths read one window. Conversely, relative `get()` mutates cursor state; never share a mutable cursor across threads without synchronization.

### Bounds Checking Before Parsing

For an $n$-byte primitive:

~~~java
static void requireRange(
        int index,
        int length,
        int capacity) {

    if (index < 0 || length < 0 || index > capacity - length) {
        throw new IndexOutOfBoundsException("read range exceeds window");
    }
}
~~~

The formula `index > capacity - length` avoids potential overflow in `index + length`. Read data only after checking. If bytes are missing at the end of a window, the parser must switch to cross-window logic rather than reading out of bounds.

## 11. Choosing `MapMode` and Understanding Write Semantics

`FileChannel` supports three common mapping modes:

| MapMode | Meaning | Writing via buffer |
|---|---|---|
| `READ_ONLY` | Read-only mapping | Writes disallowed |
| `READ_WRITE` | Mapping shared with file | Changes can be written back to file |
| `PRIVATE` | Copy-on-write | Changes are not written to source file and not shared like `READ_WRITE` |

For scanning data only, prefer `READ_ONLY`. To update a file via mapping, open `FileChannel` with matching `READ` and `WRITE` permissions, map `READ_WRITE`, and then call `force` per the durability protocol.

### `force` Is Not a Transaction

`MappedByteBuffer.force()` requests writing mapping changes to the storage device per the API contract. However:

- `force` does not make multiple write regions an atomic transaction.
- `force` does not guarantee related files have been committed.
- `force` does not replace WAL, checksums, or commit markers.
- Ordering of `force` across data, manifests, and directory metadata still needs design.
- Final durability behavior also depends on the filesystem, device, and platform.

If the application modifies multiple windows or multiple files, a separate transaction protocol is required. For example, write the WAL first, force the WAL per the write-ahead rule, apply data mapping edits, force data, and only then publish the commit/checkpoint per design. Do not use a single `force` call to declare the entire operation atomic.

### Avoid Writing Through Mappings While File Structure Changes

Mapped files work best when the size and layout of the processed region are stable. Do not truncate a file while mappings are still in use. If another process truncates or alters the file underneath a mapping, accessing the truncated region can be undefined or cause OS-dependent errors.

For frequently changing data, immutable generations or new files with atomic publish are usually easier to control than mutating the structure of a mapped file.

## 12. `MemorySegment` and `long`-Sized Mappings Starting in Java 22

Since Java 22, `FileChannel` provides a `map` overload taking an `Arena` and returning a `MemorySegment`. `MemorySegment` supports `long` sizes and offsets, so it is not bound by `MappedByteBuffer`'s `int` indexing limit. This allows representing a mapped region larger than 2 GiB if the OS, JVM, and address space permit.

However, reasons to window still exist even when using `MemorySegment`:

- Keep working set and mapping lifetimes bounded.
- Release mappings deterministically by closing the `Arena`.
- Limit the number of pages touched in a phase.
- Fit sequential processing, checkpointing, and per-region retries.
- Avoid relying on the ability to map one huge region on all platforms.

### Example Scanning Window by Window with `MemorySegment`

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void scanWithMemorySegment(
        Path path,
        long windowSize) throws IOException {

    if (windowSize <= 0) {
        throw new IllegalArgumentException("windowSize must be greater than 0");
    }

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {

        long fileSize = channel.size();
        long offset = 0;

        while (offset < fileSize) {
            long length = Math.min(windowSize, fileSize - offset);

            try (Arena arena = Arena.ofConfined()) {
                MemorySegment window = channel.map(
                    FileChannel.MapMode.READ_ONLY,
                    offset,
                    length,
                    arena
                );

                for (long local = 0;
                        local < window.byteSize();
                        local++) {

                    byte value = window.get(
                        ValueLayout.JAVA_BYTE,
                        local
                    );

                    consumeByte(offset + local, value);
                }
            }

            offset += length;
        }
    }
}
~~~

Each window has its own `Arena`. When exiting the try-with-resources block, the `Arena` is closed and the `MemorySegment` is no longer accessible; the next iteration creates a new mapping. This manages lifetimes much more explicitly than traditional `MappedByteBuffer`.

This remains a simple byte-scanning example. For records, apply the same fixed-size alignment or carry-over principles explained above. `MemorySegment` has `long` indexing, but does not eliminate bounds checks, record framing, byte order, or data consistency checks.

### Which API to Use?

| Criterion | `MappedByteBuffer` | `MemorySegment` with `Arena` |
|---|---|---|
| Java version | Long-standing | Java 22 and later |
| Access index | `int` | `long` |
| Single region size | Limited by `Integer.MAX_VALUE` | Can exceed 2 GiB if platform allows |
| Lifetime management | Mapping typically freed when buffer is unreachable and GC processes it | Closing `Arena` ends lifetime deterministically |
| Legacy ecosystem | Broad compatibility | Requires newer runtime |
| Windowing | Required for files exceeding buffer limit | Still useful to bound working set and lifetime |

Do not upgrade the API solely to avoid windowing. If the requirement is bounding resources and processing retryable regions, windowing remains a sound design on both APIs.

## 13. Managing Mapping Lifetimes

Mapping lifetime differs from `FileChannel` lifetime. Closing `FileChannel` does not mean `MappedByteBuffer` instances created from that channel are immediately unmapped; mappings can remain valid while buffers are still held.

### `MappedByteBuffer` and Releasing Mappings

With traditional `MappedByteBuffer`:

- Holding a reference to the buffer means the mapping can remain alive.
- Dropping references does not guarantee immediate unmapping; timing depends on the garbage collector.
- Java provides no universal public API to unmap a `MappedByteBuffer` immediately.
- Do not rely on `System.gc()` to free mappings on a deadline.
- Avoid using reflection, `Unsafe`, or internal JDK APIs to force unmapping; they are not portable contracts and can break across Java versions.

Therefore, design so the number of concurrently live mappings stays small. Process one window, drop references when done, and do not keep old buffers in unbounded caches.

If deterministic unmapping timing is needed, consider `FileChannel.map` with `Arena` and `MemorySegment` starting in Java 22.

### Closing the Channel Does Not Replace Mapping Lifetime

`FileChannel` can be closed after mapping while already-created mappings remain accessible per the `MappedByteBuffer` contract. That does not mean the channel should be closed prematurely; the channel still needs to stay open to map subsequent windows and perform other I/O operations.

Typical workflow:

1. Open `FileChannel`.
2. Read file size or needed metadata.
3. Map one window.
4. Process the window.
5. Drop references to the window when no longer needed.
6. Map the next window.
7. Close the channel when no more I/O operations remain.
8. With `Arena`, close the `Arena` after all accesses to the segment finish.

Never let a thread continue reading a buffer after the managing thread closes the `MemorySegment`'s `Arena`.

## 14. Thread Safety and Inter-Process Locking

`MappedByteBuffer` is a stateful buffer with `position`, `limit`, and `mark`. These states can be mutated by relative operations like `get()`, `put()`, or `position()`. Multiple threads must not share a mutable cursor without synchronization.

Options:

- Use absolute `get(index)`/`put(index)` to leave shared position untouched.
- Create per-thread `duplicate` or `slice` views for independent `position`/`limit`; underlying bytes still reference the same mapped region.
- Partition non-overlapping byte ranges across writers.
- Synchronize with locks or a transaction manager if multiple threads update the same record.
- Do not assume `FileLock` automatically locks all memory-mapped accesses; processes must follow the same locking protocol.

### `FileLock` Is Not an Automatic Memory Lock

`FileLock` coordinates file access across processes via operating system mechanisms. Whether it is advisory or mandatory depends on the platform; design for advisory semantics to remain portable. A process that skips acquiring the lock can still access the mapping if it ignores the protocol. Locks are only effective when all participants obey them.

`FileLock` also does not replace in-JVM thread locks: a file lock is held on behalf of the JVM, not as a primitive to serialize threads. Use `ReentrantLock`, `ReadWriteLock`, or a transaction manager for internal synchronization; use `FileLock` as part of an inter-process protocol when needed.

If concurrent writes are needed:

1. Identify the protected byte range or record.
2. Acquire locks in a consistent order to prevent deadlocks.
3. Verify version/sequence before modifying.
4. Write data and metadata per the transaction protocol.
5. `force` when durability is needed.
6. Release locks after the state is published.

If multiple processes write concurrently, add inter-process integration tests. Thread synchronization inside one JVM does not protect against other processes.

## 15. Files Modified While Mapped

Windowed mapping requires a clear assumption about file stability. The simplest and safest approach is mapping an immutable generation: writers create a new file/generation, `force` it, and publish new metadata; readers continue reading the old generation until finished.

If reading a changing file is unavoidable, define the protocol:

- Is file size fixed while readers process, or can it grow?
- Do writers only append, or are they allowed to modify old bytes?
- Can readers see partially written records?
- When is a record considered committed?
- Are sequences/versions/checksums present to detect records changing mid-read?
- When is a writer permitted to truncate or replace the file?

### Do Not Truncate Regions Currently Mapped

Truncating a file while a mapping is active can make accessing the truncated region undefined or cause platform-dependent errors. Never use `truncate` to reclaim space while readers still hold mappings.

To replace data:

1. Create a new file in the same store.
2. Write complete contents and metadata.
3. `force` the file per the durability protocol.
4. Publish the new pointer/generation using a suitable atomic protocol.
5. Wait for old readers to finish.
6. Only then clean up old files/generations per retention.

### Snapshot `fileSize` Once or Re-Read?

For scanning immutable files, read `channel.size()` once and process up to that exact range. If a file can be appended during scanning, explicitly define whether to process up to the starting size or chase new data. Never blindly grow the loop bound without committed-record rules.

## 16. Errors and Boundary Conditions to Handle

Mapping can fail due to invalid arguments, missing channel permissions, unsupported filesystems, or insufficient system resources. Never map a region past the verified `fileSize`: under some modes/open options, mapping past EOF may extend the file with undefined new contents rather than merely failing.

| Case | Handling |
|---|---|
| Empty file | Do not create a mapping |
| Negative offset or exceeding `fileSize` | Reject before calling `map` |
| Window size 0 or negative | Reject |
| Last window shorter than target | Map only the remaining byte count |
| Unexpected file size change | Stop or handle per defined growth protocol |
| File truncated while mapped | Treat as assumption violation; stop accessing truncated region |
| Channel lacks read/write permissions | Open channel with proper options or fail |
| Map range past EOF | Do not call `map`; compute length from `fileSize - offset` to avoid unintended file growth |
| Exhausted address space/mapping resources | Reduce window size, reduce concurrent mappings, or use standard I/O |
| Incomplete trailing record | Report corruption/truncation or handle per format |
| Offset arithmetic overflow | Use `Math.addExact`/`multiplyExact` and report error |
| Bad record checksum | Do not consume record as valid data |

Do not catch every `RuntimeException` or `OutOfMemoryError` and silently shrink window sizes. Pick a bounded window size from the start, catch recoverable I/O errors, and report severe resource errors clearly. If one mapping fails, never continue from the next offset as that would skip data.

## 17. Testing Windowed Mapping

Testing should focus on offset calculations, window boundaries, end-of-file data, and mapping lifetimes. A small file checks basic logic, but does not prove the application handles offsets past 2 GiB properly. Include tests using large sparse files to avoid writing many gigabytes of real data.

### Test Matrix

| Scenario | What to verify |
|---|---|
| Empty file | `map` is not called and scan completes normally |
| File smaller than one window | Only one mapping with exact length |
| Size equals exactly one window | No empty trailing window created |
| Size exceeds window by one byte | Last window has length 1 |
| Multiple windows and short tail | No skipped or duplicated bytes |
| Offset exceeding `Integer.MAX_VALUE` | Global offsets remain accurate `long`s |
| Fixed-size records dividing window | Each record parsed exactly once |
| Variable-length record crossing window | Carry/overlap handled properly, no duplicate records |
| Truncated trailing record | Format error or incomplete tail reported |
| Header contains invalid offset | Rejected before mapping data |
| Non-default byte order | Values parsed accurately per format |
| File modified or truncated during map | Detected/protocol enforced, no silent data skip |
| `READ_WRITE` and `force` | Changes read back per durability contract |
| Multi-threaded access | No unsynchronized shared mutable cursors |
| `MemorySegment` and `Arena` | No segment access after `Arena` closes |

### Creating a Sparse File to Test Large Offsets

On filesystems supporting sparse files, you can seek the channel to a large offset and write one byte. The filesystem may create a logical gap without writing every byte in between. Actual behavior and disk usage depend on the filesystem.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void createSparseTestFile(
        Path path,
        long finalOffset) throws IOException {

    if (finalOffset < 0) {
        throw new IllegalArgumentException("negative finalOffset");
    }

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        channel.position(finalOffset);
        channel.write(ByteBuffer.wrap(new byte[] { 0x5A }));
        channel.force(true);
    }
}
~~~

Then verify the file size is `finalOffset + 1`, scan the windows, and verify the trailing byte is read correctly. For files larger than 2 GiB, the test must confirm the final offset remains `long` and is not cast to `int`.

### Testing the Last Window and No Duplicate Reads

Create a small file with recognizable byte contents, choose a window size that does not divide the file size evenly, scan, and record every `absoluteOffset` read. Expected results:

- Every offset from `0` to `fileSize - 1` appears exactly once.
- No offset is negative or greater than `fileSize - 1`.
- Total bytes processed equal `fileSize`.
- The final window does not read past EOF.

### Testing `force` with Writable Mappings

Use a temporary file and a `FileChannel` opened with `READ`, `WRITE`. Map a small region `READ_WRITE`, write a value, call `force()`, close resources, and reopen the file with `FileChannel.read` to verify contents. This test verifies behavior on the test runtime environment; it does not prove all devices/filesystems provide identical power-loss guarantees.

### Testing Across Multiple Operating Systems

Run mapping, file replacement, locking, and cleanup tests on Windows and Linux/macOS if the application supports those platforms. Delete/rename behavior on mapped files, resource limits, and unmap timing can differ across operating systems. Do not rely on behavior observed on one platform as a portable contract.

## 18. Performance and When Not to Use Memory Mapping

Memory mapping can be helpful for random access, large data structures, and repeatedly read files. However, it is not automatically faster than `FileChannel.read`.

### When Windowed Mapping Fits

- Random reads at many locations in a file with stable structure.
- Sequential scans of large regions where copying across multiple buffer layers should be avoided.
- Files larger than a single `MappedByteBuffer` limit.
- Data divisible into partitions or offset-addressable records.
- Mapping lifetimes and file consistency can be controlled.

### When `FileChannel.read` May Be Better

- One-pass sequential read tasks needing no random access.
- Applications needing explicit control over bytes read into buffers.
- Files frequently written/truncated.
- Streaming pipelines needing backpressure.
- Mapping incurs page faults or resource overhead outweighing benefits.
- Processing data over networks/filesystems where mapping is not supported efficiently.

### Metrics to Monitor

- Total scan duration and throughput.
- P50/P95/P99 latency for random access.
- Mapping creation rate and live mapping count.
- Page faults and resident set size if provided by the platform.
- CPU time in parsers and I/O wait time.
- Cache hit ratio if using a window cache.
- `force` duration and publish latency if writing.
- Difference between cold-cache and warm-cache runs.

Do not optimize solely on average throughput. A large window may improve sequential scans while increasing latency or memory pressure when multiple workers run concurrently.

## 19. Implementation Checklist

Before mapping:

- Snapshot `fileSize` or clearly define policy if the file can grow.
- Verify file header, format version, and `dataStart`.
- Determine record size, byte order, and record limits.
- Choose a window size smaller than `Integer.MAX_VALUE` if using `MappedByteBuffer`.
- Check offsets, lengths, and `long` arithmetic for overflow.
- Never map regions exceeding the verified `fileSize`.

During processing:

- Use `long` for file-wide offsets.
- Use `int` only for indices inside `MappedByteBuffer`.
- Calculate the final window's length from remaining bytes.
- Handle boundary-crossing records via alignment, carry-over, or controlled overlap.
- Do not parse a record before having complete header and payload.
- Do not retain old mappings in an unbounded cache.
- Set byte order explicitly.
- Do not share mutable `position`/`limit` across threads.
- Synchronize writers and never truncate mapped files.

Upon completion:

- `force` writable mappings per durability protocol if needed.
- Close `FileChannel` and `Arena` instances according to lifecycle.
- Do not rely on `System.gc` to unmap `MappedByteBuffer`.
- Clean up/replace old files only when no readers are still using them.
- Re-verify checksums, lengths, or versions if required by the protocol.
- Log mapping errors and failed offsets for investigation.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Mapping a multi-gigabyte file into one `MappedByteBuffer` | Exceeds buffer limit or exhausts mapping resources | Split into bounded windows |
| Using `int` for file-wide offsets | Overflow when files exceed 2 GiB | Use `long` for global offsets |
| Casting `long` length to `int` before clamping | Overflow or negative length | Take `min` with `windowSize` before casting |
| Mapping final window at full target size past EOF | Mapping error or invalid region access | Use `min(windowSize, fileSize - offset)` |
| Failing to handle empty files | Unnecessary mapping or broken loop | Skip mapping when `fileSize == 0` |
| Assuming records never cross boundaries | Mis-parsed or dropped bytes | Align to records or carry data over |
| Relying on default byte order | Misread values on formats with different endianness | Set `ByteOrder` per format |
| Adding offsets with unchecked arithmetic | Overflow on very large files | Use `Math.addExact`/`multiplyExact` |
| Keeping all `MappedByteBuffer`s in a `List` | Mappings stay alive and consume resources | Bound concurrent mappings |
| Thinking closing `FileChannel` unmaps buffers | Old mappings can stay alive | Manage references; consider `Arena`/`MemorySegment` |
| Calling `System.gc` to unmap | Non-deterministic and GC-dependent | Design lifetimes; use `Arena` for deterministic close |
| Truncating a file while mapped | Access to truncated region may fail or be undefined | Immutable generations and cleanup after readers finish |
| Using `force` as atomic commit | Multiple files/records can still be partial | Use a WAL and transaction protocol |
| Sharing `position` across threads | Cursor race and reading wrong bytes | Absolute access or separate `duplicate`/`slice` |
| Thinking `FileLock` automatically protects all mappings | Non-compliant processes can still write | Unified inter-process locking protocol |
| Picking window size based only on RAM | Can increase page faults or map count | Benchmark per workload and OS |

## 21. Key Principles to Remember

- Windowed mapping maps file regions incrementally rather than creating one buffer for the whole file.
- Global offsets must use `long`; indices within `MappedByteBuffer` use `int`.
- Each `MappedByteBuffer`'s size must not exceed `Integer.MAX_VALUE`; choose substantially smaller sizes.
- The final window maps only the remaining bytes.
- Empty files need no mapping.
- Align windows to record formats; `FileChannel` handles OS mapping alignment details.
- Variable-length records need carry-over or controlled overlap.
- Set byte order explicitly and check bounds before parsing.
- `MappedByteBuffer` has no public deterministic unmap; Java 22+ can use `MemorySegment` and `Arena`.
- Closing `FileChannel` does not mean old mappings are immediately released.
- Never truncate a file while mappings are still in use.
- `force` aids writing mapping data but does not replace transactions/WAL.
- `FileLock` is effective only when all processes obey the same protocol.
- Benchmark against `FileChannel.read` and multiple window sizes before deciding.
- Test sparse files over 2 GiB, final windows, boundary-crossing records, and concurrent file changes.

## Self-Check Exercises

1. Why is `MappedByteBuffer` unsuitable for representing an entire multi-gigabyte file?
2. Why do file-wide offsets require `long` while local indices in the buffer use `int`?
3. How is the length of the final window computed to avoid mapping past EOF?
4. Why should `map` not be called when `fileSize` is 0?
5. How does window size affect mapping count and working set?
6. Why should windows for fixed-size records be a multiple of `recordSize`?
7. If a variable-length record crosses two windows, what must the parser do?
8. How does Java `FileChannel.map` handle OS mapping alignment?
9. Why must `ByteOrder` be set explicitly?
10. Why must `absoluteOffset` never be cast to `int`?
11. How does `MemorySegment` with `Arena` from Java 22 differ from `MappedByteBuffer`?
12. Why does closing `FileChannel` not guarantee `MappedByteBuffer` is immediately unmapped?
13. Why is `System.gc` not a mapping lifetime management solution?
14. What does `MappedByteBuffer.force()` not guarantee?
15. Why is truncating a file while mappings are active dangerous?
16. Does `FileLock` automatically prevent another process from writing to a mapping?
17. What tests are needed to verify offsets larger than `Integer.MAX_VALUE`?
18. When might `FileChannel.read` be more suitable than memory mapping?

Windowing enables handling large files by separating global offsets from local indices and bounding the mapped region at any time. Proper design is not merely picking a window size number; it also requires ensuring record boundaries, byte order, mapping lifetimes, writer synchronization, and durability protocols. Once these conditions are clearly specified and tested on real large files, windowed mapping becomes a useful technique without turning memory limits or OS behaviors into unpredictable sources of bugs.
