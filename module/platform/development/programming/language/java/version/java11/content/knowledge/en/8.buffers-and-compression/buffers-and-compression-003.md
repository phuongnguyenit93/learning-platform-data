# Java 11 — position, limit, and remaining Data

**Topic:** Java 11 → Buffers and Compression. This lesson explains how Java NIO manages written, read, and unprocessed data regions using the three properties `position`, `limit`, and `capacity`; why `remaining()` is the number of elements **available to read/write in the current window**; and how to avoid losing, duplicating, or writing excess data when transferring files, using I/O channels, or processing GZIP streams. The APIs presented are available in JDK 11 and remain foundational knowledge in modern Java applications.

**Expected outcomes:** Learners will be able to explain `ByteBuffer` states accurately, compute `remaining()` after each operation, choose `flip`/`clear`/`rewind`/`compact` for the right purpose, manage partial reads/writes, and handle the **exact number of bytes actually received** during decompression or data transfer.

## 1. A Buffer Is a Data Container with State Cursors

In `java.nio`, a `Buffer` stores a finite sequence of elements of the same type. `ByteBuffer` represents **bytes**; classes like `CharBuffer`, `IntBuffer`, or `LongBuffer` use their respective element types. A buffer has **content** and properties that **control the access window**. Content may still reside in memory even when the state does not permit reading up to it.

| Property | Exact meaning | Does it change? |
| --- | --- | --- |
| `capacity()` | Maximum number of elements a buffer **instance** can hold, measured in bytes for `ByteBuffer`. | Fixed for the lifetime of the instance. |
| `limit()` | Index of the **first element that must not be accessed** by relative operations; the valid region ends right before `limit`. | Mutable, from 0 to capacity. |
| `position()` | Index of the **next** element that a relative `get` or `put` operation will use. | Automatically increments by the number of elements transferred; can also be set explicitly. |
| `remaining()` | Number of elements from position to limit, **excluding limit**. | Recomputed from current state. |
| `hasRemaining()` | Is there at least one element left in the `position..limit` range? | Equivalent to `remaining() > 0`. |
| `mark()/reset()` | Marks a position to return to later when parsing or probing reads. | The mark can be discarded on state transitions. |

Invariants always enforced by the API:

~~~text
0 <= position <= limit <= capacity
remaining = limit - position
hasRemaining = (remaining > 0)
~~~

When a mark is defined, `0 <= mark <= position`. The mark **may be unset**; calling `reset()` when no mark is set throws `InvalidMarkException`.

Visualizing the access window of a `ByteBuffer` with capacity 8, position 2, limit 6:

~~~text
Index:        0   1  |2   3   4   5|  6   7
                     ^position       ^limit  ^capacity=8
Already passed: [0,2)
Remaining:      [2,6) = 4 bytes
Beyond limit:   [6,8) cannot be relative-get/put at this time
~~~

**Key point:** `remaining()` **is not the total useful bytes sitting in memory**, nor is it always the number of "unwritten" bytes. Its business meaning depends on whether the buffer is currently being **written into** or **read from**.

## 2. Writing and Reading Use the Same State with Different Interpretations

### 2.1. A new buffer: window for writing

~~~java
ByteBuffer buf = ByteBuffer.allocate(8);
~~~

Right after `allocate(8)`:

~~~text
position=0, limit=8, capacity=8, remaining=8
~~~

The buffer is ready for `put` operations. Here `remaining() == 8` means **there are 8 slots available to write**, not that 8 valid payload bytes have been supplied. The memory region is initialized with zero bytes, but those **do not automatically become payload the application intends to send**.

After `buf.put(new byte[]{65,66,67,68,69})` (corresponding to ASCII `ABCDE`), position is 5, limit is still 8, and remaining is 3. The remaining three slots are **free space to write more**. If you immediately call `get()` without changing state, you start reading at index 5, which is outside the data just written.

### 2.2. `flip()` switches the window to reading

~~~java
buf.flip();
~~~

`flip()` sets:

~~~text
limit = previous position = 5
position = 0
remaining = 5
~~~

Now `remaining() == 5` means **there are 5 bytes available to read**, from index 0 to 4. After calling `buf.get()` twice, position becomes 2 and remaining becomes 3: the three unread bytes at indices 2, 3, and 4 are `CDE`.

### 2.3. Do not use capacity in place of limit

Wrong:

~~~java
byte[] data = new byte[buf.capacity()];
buf.get(data);
~~~

If the buffer is in read mode with `position=2`, `limit=5`, `capacity=8`, `get(data)` requests 8 bytes when only 3 remain; `BufferUnderflowException` will be thrown. Even when space exists in the backing array, **limit is the boundary of the active window**.

Correct when you want to read exactly the unread portion:

~~~java
byte[] data = new byte[buf.remaining()];
buf.get(data);
~~~

This is an **illustrative snippet**, assuming `buf` is already in read mode. After `get(data)`, position increases by the exact length of `data` and typically reaches limit. For large data, avoid allocating arrays of unbounded `remaining()` size if the sender controls the size; process in chunks and enforce capacity limits.

## 3. Easily Confused State-Transition Operations

| Operation | New position | New limit | Does it move bytes? | When to use |
| --- | --- | --- | --- | --- |
| `flip()` | 0 | Previous position | No | Done with a batch of `put`/channel-read, ready to `get`/channel-write. |
| `clear()` | 0 | Capacity | No | Old data is processed or disposable; want to write again from the start. |
| `rewind()` | 0 | Keeps current limit | No | Want to re-read the same established window. |
| `ByteBuffer.compact()` | Remaining element count before compact | Capacity | **Yes**, shifts unconsumed bytes to the start | Need to preserve unread/unsent data while appending more writes. |
| `position(n)` | n | Keeps limit | No | Move cursor within valid window. |
| `limit(n)` | At most n; if old position > n, reduced to n | n | No | Shrink or expand valid window within capacity. |

`flip`, `clear`, `rewind`, and `compact` all discard any existing mark. **`clear()` does not zero out bytes in memory**, nor is it a security operation to wipe sensitive data; it only resets the cursor and limit.

Example after writing `ABCDE` and reading `AB`:

~~~text
Before compact:
buffer:  A  B | C  D  E | ?  ?  ?
position=2, limit=5, capacity=8, remaining=3

After compact:
buffer:  C  D  E | (region available for further writes)
position=3, limit=8, capacity=8, remaining=5

After put('F') then flip():
read buffer: C  D  E  F
position=0, limit=4, capacity=8, remaining=4
~~~

`compact()` preserves **exactly the 3 unread bytes** and opens space to append more data. Conversely, calling `clear()` while `CDE` remains allows overwriting them and can lose an incomplete message.

**Rule of thumb:** `put → flip → get → compact/clear → put more`. `compact` is only needed when **remaining data must be preserved**; if everything was consumed, `clear` is simpler. Calling `compact` on a read-only buffer throws `ReadOnlyBufferException`.

## 4. Complete Java 11 Program: Every Number Is Verifiable

The following program checks buffer state after writes, reads, compaction, and creating views. It requires no Internet, external libraries, or filesystem access. Save as **`BufferRemainingDemo.java`**:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class BufferRemainingDemo {
    private BufferRemainingDemo() {
    }

    private static void state(String name, ByteBuffer b) {
        System.out.printf(
            "%s: position=%d limit=%d capacity=%d remaining=%d%n",
            name, b.position(), b.limit(), b.capacity(), b.remaining());
    }

    public static void main(String[] args) {
        ByteBuffer b = ByteBuffer.allocate(8);
        state("new", b);

        b.put("ABCDE".getBytes(StandardCharsets.US_ASCII));
        state("put5", b);

        b.flip();
        state("flip", b);

        byte[] first = new byte[2];
        b.get(first);
        System.out.println("first=" +
            new String(first, StandardCharsets.US_ASCII));
        state("read2", b);

        b.compact();
        state("compact", b);

        b.put((byte) 'F');
        state("putF", b);

        b.flip();
        byte[] rest = new byte[b.remaining()];
        b.get(rest);
        System.out.println("remaining-data=" +
            new String(rest, StandardCharsets.US_ASCII));
        state("finish", b);

        byte[] source = {10, 20, 30, 40, 50, 60};
        ByteBuffer wrapped = ByteBuffer.wrap(source, 2, 3);
        state("wrap-window", wrapped);

        ByteBuffer view = wrapped.slice();
        state("slice", view);

        byte[] copy = new byte[view.remaining()];
        view.get(copy);
        System.out.println("slice-bytes=" + Arrays.toString(copy));
        state("original-window", wrapped);
    }
}
~~~

Compile and run with JDK 11 or later, with the source file saved in UTF-8:

~~~bash
javac -encoding UTF-8 BufferRemainingDemo.java
java BufferRemainingDemo
~~~

**Exact stdout:**

~~~text
new: position=0 limit=8 capacity=8 remaining=8
put5: position=5 limit=8 capacity=8 remaining=3
flip: position=0 limit=5 capacity=8 remaining=5
first=AB
read2: position=2 limit=5 capacity=8 remaining=3
compact: position=3 limit=8 capacity=8 remaining=5
putF: position=4 limit=8 capacity=8 remaining=4
remaining-data=CDEF
finish: position=4 limit=4 capacity=8 remaining=0
wrap-window: position=2 limit=5 capacity=6 remaining=3
slice: position=0 limit=3 capacity=3 remaining=3
slice-bytes=[30, 40, 50]
original-window: position=2 limit=5 capacity=6 remaining=3
~~~

**Output explanation:**

1. `new`: all 8 slots are in the write window, even though no payload has been written yet.
2. `put5`: five bytes `ABCDE` are written, position advances to 5, leaving 3 slots for further writes.
3. `flip`: limit drops to 5; readable byte count becomes 5.
4. `get(first)` reads two bytes `AB`, position advances to 2; three bytes `CDE` remain unread.
5. `compact` shifts `CDE` to indices 0..2, setting position=3, limit=capacity=8.
6. `putF` writes at index 3; `flip` and `get(rest)` output `CDEF`, finishing at position=limit=4.
7. `ByteBuffer.wrap(source, 2, 3)` **does not create a buffer of capacity 3**: capacity remains `source.length=6`, with position=2, limit=5, remaining=3. `slice()` creates a view of the remaining region with position=0, limit=capacity=3, sharing bytes with independent cursors. Consuming `view` does not change `wrapped`'s position.

Do not infer from `Arrays.toString(source)` or `ByteBuffer.toString()` that every byte in the backing array is validated payload; it may contain stale bytes outside the current bounds.

## 5. Relative vs. Absolute get/put and Boundary Errors

`ByteBuffer` has two access modes:

- **Relative**: `get()`, `put(byte)`, `get(byte[])`, `put(byte[])`, and offset/length variants operate starting at the **current position**, then advance position by the number of elements transferred.
- **Absolute**: `get(index)`, `put(index, byte)`, `getInt(index)`... access by index and **do not change position**. The index must lie within the valid range relative to limit, not merely capacity.

Example:

~~~java
ByteBuffer b = ByteBuffer.wrap(new byte[]{10, 20, 30});
System.out.println(b.get(1));        // 20, position remains 0.
System.out.println(b.get());         // 10, position becomes 1.
System.out.println(b.remaining());   // 2.
~~~

This is an **illustrative snippet**, requiring `import java.nio.ByteBuffer`.

To read a 4-byte `int` with `getInt()`, check `remaining() >= Integer.BYTES`. `getInt()` advances position by 4 bytes, and numeric interpretation depends on `ByteOrder` (default for byte buffers is big-endian; little-endian can be selected via `order(ByteOrder.LITTLE_ENDIAN)`). Even if `capacity() >= 4`, if `remaining() < 4` there is not enough data for the read.

Exceptions to understand:

| Exception | When it occurs |
| --- | --- |
| `BufferUnderflowException` | Relative `get` requests more elements than `remaining`. |
| `BufferOverflowException` | Relative `put` requires more slots than `remaining`. |
| `IndexOutOfBoundsException` | Invalid index, offset, or length in absolute/bulk operations. |
| `ReadOnlyBufferException` | Write/compact attempted on a read-only buffer. |
| `InvalidMarkException` | `reset()` called when no valid mark exists. |
| `IllegalArgumentException` | Invalid position/limit specified. |

A bulk `put` into a buffer without enough room fails rather than auto-expanding capacity. When larger data is needed, size the buffer appropriately, split into chunks, or design pooling/streaming instead of expecting `ByteBuffer` to grow dynamically.

### 5.1. Destination array bounds

~~~java
byte[] destination = new byte[16];
int count = Math.min(buffer.remaining(), destination.length);
buffer.get(destination, 0, count);
~~~

This is an illustrative snippet with `buffer` already in read mode. `get(destination, 0, count)` reads only `count` bytes and advances position accordingly. If `count=0`, no data is extracted. In the reverse direction, `buffer.put(source, offset, count)` must likewise ensure sufficient `remaining()` space in the write window.

**Do not reach for `buffer.array()` to save a `get` call when state is unclear**: the array may be larger than the active window; direct or read-only buffers may deny backing-array access. For sliced buffers, the offset into the array need not match the view's index. Use `get`/`put`, or check `hasArray()` and `arrayOffset()` when optimization is genuinely required.

### 5.2. mark/reset to attempt a partial parse

~~~java
buffer.mark();
if (buffer.remaining() >= 4) {
    int length = buffer.getInt();
    // Use length after validating business bounds.
} else {
    buffer.reset();
    // Wait for additional data before parsing again.
}
~~~

This is an **illustrative snippet** with `buffer` in read mode, assuming that when fewer than 4 bytes are available you want to preserve position to retry later. In the example, because `get` is not called when fewer than 4 bytes exist, `reset` is not strictly required, yet it illustrates position restoration. For a real parser that already consumed part of a header, mark/reset returns position to the start of the incomplete frame, and `compact` preserves it. Never let an untrusted `length` drive unbounded memory allocation.

Calling `clear`, `flip`, `rewind`, `compact`, or changing position/limit discards the mark, so do not rely on `reset` to "restore" prior state afterward; track business boundaries explicitly if needed.

## 6. FileChannel and SocketChannel: One Read/Write May Not Be Enough

A Java NIO channel uses a buffer at its **current position**. `channel.read(buffer)` may perform a partial read and return the actual byte count `n` (or -1 at stream end depending on context); `channel.write(buffer)` may write fewer bytes than initial `remaining()`. You must use the return value, position, and limit to drive loops.

### 6.1. Reading from FileChannel into ByteBuffer

~~~java
try (FileChannel channel =
         FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer buf = ByteBuffer.allocate(4096);
    while (true) {
        int n = channel.read(buf);
        if (n == -1) {
            break;
        }
        if (n == 0) {
            continue; // For non-blocking channels, wait for readiness instead of spinning.
        }

        buf.flip();
        while (buf.hasRemaining()) {
            byte value = buf.get();
            process(value);
        }
        buf.clear();
    }
}
~~~

This is an **illustrative snippet**, assuming `path` is a `Path`, `process(byte)` is defined, and the content is a **byte stream** processable one byte at a time; it requires importing `java.nio.ByteBuffer`, `java.nio.channels.FileChannel`, `java.nio.file.StandardOpenOption`, and `java.io.IOException`. Here every byte after `flip` is consumed, so `clear` is appropriate. With non-blocking channels, reading 0 can mean no data is currently available: integrate a `Selector`/appropriate readiness mechanism rather than busy-spinning.

**If each message has a length or header and lacks enough bytes to parse completely:** do not consume or discard the partial data. After processing complete frames, leave position pointing to the start of the incomplete portion, then call `compact`. Unread bytes shift to the start of the buffer, and the next `channel.read` appends after them. Calling `clear` here would destroy the partially read header.

### 6.2. Writing to FileChannel must account for partial writes

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE)) {
    ByteBuffer source = StandardCharsets.UTF_8.encode("Xin chào");
    while (source.hasRemaining()) {
        channel.write(source);
    }
}
~~~

This is an **illustrative snippet** given a `Path` `path` with valid write permissions; it requires importing `FileChannel`, `ByteBuffer`, `StandardOpenOption`, `StandardCharsets`, and handling `IOException`. `StandardCharsets.UTF_8.encode` returns a `ByteBuffer` already in **read mode**, so **do not call `flip()` again**. The loop runs until `source.remaining() == 0`; calling `write` once and assuming everything was written can leave the file missing bytes.

With a non-blocking `SocketChannel`, `write` can return 0; do not create a hot loop burning CPU. Register interest in `OP_WRITE`/readiness and manage the buffer across sends. For typical HTTP applications, prefer maintained clients/frameworks to handle low-level I/O details; learning `ByteBuffer` remains valuable when analyzing performance, framing, and data bugs.

**Important warning:** these snippets work with raw bytes and do not automatically delimit UTF-8 characters. If a Vietnamese character or emoji is split across two `read` calls, individual bytes or chunks may not form a valid standalone string; retain incomplete bytes or use a stateful `CharsetDecoder`.

## 7. Slice, duplicate, read-only, and Remaining Data

`ByteBuffer.wrap(array)` wraps an existing array without copying its content. `wrap(array, offset, length)` sets **position=offset**, **limit=offset+length**, and **capacity=array.length**. It does **not** mean the new buffer starts at position 0 with capacity equal to length; see `wrap-window` in the complete example.

`slice()` in Java 11 creates a view from **current position to limit**: new position is 0, new limit=capacity equals the original buffer's remaining. Both buffers **share bytes**, while position, limit, and mark are independent. Therefore:

- `slice.get()` advances the slice's position; it **does not automatically advance** the original buffer's position.
- Modifying content via the slice changes the bytes seen by the original buffer; this is not a deep copy.
- If passing a view to an asynchronous consumer, manage data lifetimes; the producer must not reuse backing storage before the consumer finishes.
- `duplicate()` also shares content, with an independent state window initially copying position/limit; do not mistake it for cloning data.
- `asReadOnlyBuffer()` only forbids modification **through that read-only view**, not through other views sharing the same backing storage. The read-only view's position/limit can still change.

Buffers and views in general **are not guaranteed thread-safe**. Do not pass the same buffer with mutating position across two threads concurrently without clear synchronization or ownership.

A safe pattern to pass just the remaining region without advancing the original buffer:

~~~java
ByteBuffer window = original.slice();
consumer.accept(window);
~~~

This is an illustrative snippet with `original` in read mode and `consumer` accepting a `ByteBuffer`; how long the consumer may retain the view must be agreed upon. If isolation is needed before handing off to another thread, make a bounded copy instead of assuming `slice()` copied the bytes.

## 8. Connecting to GZIP Compression: Actual Byte Count Always Matters

`java.util.zip.GZIPOutputStream` and `GZIPInputStream` remain standard APIs in Java 11 for writing and reading the GZIP format. `GZIPInputStream.read(byte[])` returns the actual number of **decompressed** bytes placed into the array in that read, or -1 at end of stream; it does not guarantee filling the array. This is where position/limit/remaining helps process only the valid portion.

Suppose a reusable array is 4096 bytes long, but `read` returns `n=137`. Only bytes in `[0,137)` are newly received valid data from that call; the rest may hold stale data. Wrapping it via `ByteBuffer.wrap(chunk, 0, n)` gives:

~~~text
position=0, limit=137, capacity=4096, remaining=137
~~~

After `get(new byte[remaining])`, only 137 bytes are forwarded. Using `chunk.length` or `capacity()` as the payload length would append garbage bytes, corrupting the decompressed file or string.

**GZIP does not automatically turn a ByteBuffer into a "compressed buffer".** GZIP streams handle the compression format; ByteBuffer/byte arrays control the **byte window** passed between steps. Compressed byte counts and decompressed byte counts differ and have no one-to-one chunk correspondence.

### 8.1. Java 11 GZIP program handling partial chunks

Save file **`GzipRemainingDemo.java`**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public final class GzipRemainingDemo {
    private GzipRemainingDemo() {
    }

    public static void main(String[] args) throws IOException {
        String message = "Xin chào Java 11";
        byte[] original = message.getBytes(StandardCharsets.UTF_8);

        ByteArrayOutputStream compressed = new ByteArrayOutputStream();
        try (GZIPOutputStream out = new GZIPOutputStream(compressed)) {
            out.write(original);
        }

        ByteArrayOutputStream restored = new ByteArrayOutputStream();
        byte[] reusable = new byte[5];
        try (GZIPInputStream in = new GZIPInputStream(
                new ByteArrayInputStream(compressed.toByteArray()))) {
            int n;
            while ((n = in.read(reusable)) != -1) {
                ByteBuffer valid = ByteBuffer.wrap(reusable, 0, n);
                byte[] part = new byte[valid.remaining()];
                valid.get(part);
                restored.write(part);
            }
        }

        String result = new String(
            restored.toByteArray(), StandardCharsets.UTF_8);
        System.out.println("roundtrip=" + result);
        System.out.println("equal=" + message.equals(result));
    }
}
~~~

Compile/run commands:

~~~bash
javac -encoding UTF-8 GzipRemainingDemo.java
java GzipRemainingDemo
~~~

**Exact stdout** when the program runs successfully in a standard Unicode output environment:

~~~text
roundtrip=Xin chào Java 11
equal=true
~~~

**Key points:**

1. `GZIPOutputStream` must be **closed** before extracting complete compressed data; closing writes the GZIP stream trailer. `ByteArrayOutputStream` holds the compressed bytes for this small example.
2. Each time `GZIPInputStream.read(reusable)` returns `n`, use only `n` bytes. `wrap(reusable, 0, n)` sets window `[0,n)`, `remaining()==n`, and `get(part)` avoids copying stale data past limit.
3. A UTF-8 character can be split across two 5-byte chunks. The example **collects all bytes before constructing the String**, preventing broken characters. For large data, use `InputStreamReader` or a streaming `CharsetDecoder` to preserve decoding state across chunks.
4. The example uses memory to simplify the demo. **In production, cap total decompressed bytes** and time/resources; a tiny compressed file can expand into massive data (a "decompression bomb"). Write output to a controlled sink rather than accumulating all bytes in RAM.
5. Corrupt/truncated GZIP can throw `ZipException`/`IOException`. Do not treat a `read` returning fewer bytes than the array size as an error: that is normal behavior. Do not retry indefinitely on malformed compressed data.

### 8.2. Diagnosing bugs at compression and buffer boundaries

| Symptom | What to check |
| --- | --- |
| Decompressed file has garbage bytes at the end of each chunk | Did you use `reusable.length`/capacity instead of `n`/limit? |
| End of stream is missing | Did you skip the partial final chunk or forget to close `GZIPOutputStream`? |
| A segment of data is duplicated | Did you `rewind` or `compact` incorrectly and resend processed bytes? |
| Data lost between two reads | Did you call `clear` while the buffer still held an unparsed partial frame? |
| Vietnamese text turns into replacement characters | Did you decode UTF-8 independently per chunk instead of keeping decoder state? |
| Out of data yet still trying to read integer/header | Did you check `remaining() >= required bytes`? |
| Out of memory decompressing untrusted input | Did you limit decompressed byte count and record sizes? |
| High CPU on non-blocking send | Are you retrying in a `while` loop when `write()==0` instead of waiting for readiness? |

## 9. ByteBuffer Is Not Synonymous with Backing byte[]

Common creation methods:

| Factory | Characteristics | Notes on remaining data region |
| --- | --- | --- |
| `ByteBuffer.allocate(n)` | New heap-backed buffer; position=0, limit=capacity=n. | remaining=n in write mode. |
| `ByteBuffer.wrap(bytes)` | Shares existing array; position=0, limit=capacity=length. | Must know how many valid bytes the array already holds. |
| `ByteBuffer.wrap(bytes, off, len)` | Shares array, position=off, limit=off+len, capacity=bytes.length. | remaining=len; do not treat offset as arrayOffset. |
| `ByteBuffer.allocateDirect(n)` | Direct buffer, helpful for some I/O to reduce copies. | position/limit/remaining API is identical to heap buffers; not automatically faster. |
| `buffer.slice()` | Shared-content view from position to limit. | New view has remaining equal to original buffer's remaining at creation time. |
| `buffer.duplicate()` | Shared-content view with independent cursors. | Initially keeps the same position/limit as original buffer. |

Direct buffers typically have higher allocation/reclamation costs and may use memory outside the Java heap. Choose them based on **performance measurements** for suitable I/O workloads rather than switching all buffers to direct out of habit. The `position/limit/remaining` concepts **remain unchanged** between direct and heap buffers.

`ByteBuffer` does not auto-grow capacity. For multi-message protocols, design quotas, pooling/lifetimes, or streaming pipelines, especially when the sender can supply untrusted lengths. Avoid allocating `byte[remaining()]` from unvalidated input; for large sizes, transfer data in chunks.

## 10. Common Mistakes

1. **Forgetting `flip()` after `put`:** reads unwritten regions or hits underflow; move limit to the end of written payload before calling `get`.
2. **Calling `flip()` twice in a row:** the second call sets limit to position=0, creating an empty window. Check state before switching modes.
3. **Using `clear()` when unprocessed bytes remain:** remaining data can be overwritten; use `compact()` if unread bytes must be preserved.
4. **Assuming `clear()` erases data:** old content can still sit in backing storage; do not use `clear` to scrub secrets.
5. **Using `capacity()` as available byte count:** risks sending garbage bytes or underflow; use `remaining()` in read mode.
6. **Using `remaining()` in write mode to report "payload size":** that is remaining writable space, not the amount written.
7. **Calling `channel.write` only once:** partial writes can truncate the payload; use a loop/readiness handling.
8. **Forwarding the whole reusable array after `read`:** unwritten tail slots may contain bytes from an earlier chunk; forward only `n` bytes.
9. **Reading a message/header when `remaining()` is insufficient:** wait for more data or design an incremental parser.
10. **Decoding bytes as standalone UTF-8 characters:** multi-byte characters can be split across chunks; use a streaming decoder or reassemble bytes properly.
11. **Treating `slice/duplicate` as independent copies:** backing bytes are still shared, causing races or unexpected mutations.
12. **Calling `buffer.array()` on direct/read-only buffers:** may be unsupported; use `get/put` operations or check `hasArray`.
13. **Using the same buffer concurrently across threads without coordination:** position/limit mutations race; enforce ownership and synchronization.
14. **Unbounded decompression:** small compressed input can produce huge uncompressed output; set resource budgets.

## 11. Testing position, limit, and remaining Behavior

Beyond inspecting stdout, you can write unit tests targeting these invariants and edge cases:

| Case | Setup | Assertion |
| --- | --- | --- |
| New buffer | `allocate(8)` | position=0, limit=8, capacity=8, remaining=8. |
| Write 5 bytes | `put(new byte[5])` | position=5, limit=8, remaining=3. |
| Switch to read | `flip()` | position=0, limit=5, remaining=5. |
| Partial read | `get(new byte[2])` | position=2, remaining=3, unread data is 3 bytes. |
| Preserve remainder | `compact()` | position=3, limit=8, unread bytes keep their order. |
| Read completely | `get(new byte[remaining])` | position=limit, hasRemaining=false. |
| Insufficient data | `getInt()` when remaining<4 | `BufferUnderflowException`. |
| Insufficient write space | `put` exceeding remaining | `BufferOverflowException`. |
| View | `slice()` after setting position/limit | view remaining equals original remaining, view cursor is independent. |
| Final chunk | GZIP read returns n<array.length | Only n bytes forwarded, no garbage bytes. |

If using a JDK 11-compatible version of JUnit Jupiter, the following test can be placed in `BufferRemainingTest.java` (JUnit must be configured in Maven/Gradle; it is not bundled in the JDK):

~~~java
import java.nio.ByteBuffer;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BufferRemainingTest {
    @Test
    void compactKeepsUnreadBytes() {
        ByteBuffer b = ByteBuffer.allocate(5);
        b.put(new byte[]{1, 2, 3});
        b.flip();
        assertEquals(1, b.get());
        assertEquals(2, b.remaining());
        b.compact();
        assertEquals(2, b.position());
        assertEquals(5, b.limit());
        b.flip();
        assertEquals(2, b.get());
        assertEquals(3, b.get());
        assertFalse(b.hasRemaining());
    }

    @Test
    void sliceKeepsIndependentPosition() {
        ByteBuffer b = ByteBuffer.wrap(new byte[]{10, 20, 30, 40});
        b.position(1);
        b.limit(3);
        ByteBuffer s = b.slice();
        assertEquals(2, s.remaining());
        assertEquals(20, s.get());
        assertEquals(1, b.position());
    }
}
~~~

The first test proves bytes 2 and 3 are preserved after `compact`, and the second proves `slice` has an independent cursor. They verify observable API behavior without mimicking `ByteBuffer` internals.

For real I/O, add integration tests with files/channels and inputs split at **every chunk boundary**, especially between header and payload or between bytes of a UTF-8 character. Use small test data to verify correctness before optimizing with direct buffers or buffer pooling.

## 12. Diagnosing Bugs in Applications

When suspecting missing, duplicated, or garbled data in an NIO or decompression pipeline:

1. Log **`position, limit, capacity, remaining`**, the upcoming operation, how many bytes `read/write` returned, and cumulative bytes processed at each boundary.
2. Verify current **mode**: was `flip` called after `put`? After `get`, was `compact` or `clear` used? Could `flip` have been called twice?
3. Cross-check **byte counts**, not array/buffer sizes: total bytes sent must match total valid bytes generated; after decompression, compare against expected byte count when available.
4. For parsers, check **frame boundaries**: are incomplete headers or partially read payloads preserved for the next iteration?
5. For UTF-8, retain decoder state or reassemble bytes before decoding; do not "fix" errors by dropping incomplete bytes.
6. For GZIP, verify the stream was properly closed/flushed, input is not corrupt, and output is bounded; distinguish compression format errors from buffer errors.
7. For concurrent I/O, determine who owns the buffer and for how long; could a producer reuse a shared view's data before the consumer finishes?
8. Write reproduction tests with chunk sizes of 1, 2, 3, 5... to expose false assumptions about read/write sizes.

Do not log raw payloads or sensitive data purely for debugging; limit log volume and use request/operation IDs when correlating processing steps. Metrics can track input/output bytes, parse/decompression error counts, and duration with bounded-cardinality labels.

## 13. Practice Exercises

**Exercise 1 — State calculation:** A buffer of capacity 12 is in write mode, position 7, limit 12. Compute remaining. After `flip` then `get` 3 bytes, compute the new position/limit/remaining. **Reference answer:** before flip remaining=5 writable slots; after flip position=0, limit=7, remaining=7 readable bytes; after 3 bytes position=3, limit=7, remaining=4 unread bytes.

**Exercise 2 — Operation choice:** You received 10 bytes, parsed 6 bytes, and 4 bytes remain forming the start of an incomplete frame. Should you use `clear()` or `compact()` before the next read? Explain where the 4 bytes end up after the operation. **Answer:** `compact()` keeps the 4 bytes at the front, position=4, limit=capacity; the next write appends after them.

**Exercise 3 — Bug spotting:** A compressed file sender reads into an 8192-byte array; on the last iteration it receives only 41 bytes and sends the entire array. State why the file gets corrupted and how to fix it with `n`/`remaining()`.

**Exercise 4 — Debugging views:** Given `ByteBuffer.wrap(new byte[]{1,2,3,4,5}, 1, 3)`, find capacity, position, limit, remaining; if `slice()` is called, what is the slice's state? **Answer:** original cap=5, pos=1, lim=4, rem=3; slice cap=lim=3, pos=0, rem=3.

**Exercise 5 — Streaming:** Use `FileChannel` to write a UTF-8 file; implement the `while (buffer.hasRemaining())` loop. Describe what must be done differently when a non-blocking socket write returns 0. Ensure no busy-spin occurs.

**Exercise 6 — UTF-8 and GZIP:** Using the GZIP demo, reduce the chunk array size to 1 byte. Observe that it still decodes properly **after reassembling all bytes**; explain why you cannot call `new String(chunk, 0, n, UTF_8)` separately on each chunk.

## 14. Official Documentation

- [Java SE 11 — Buffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/Buffer.html): definitions of capacity, limit, position, mark, remaining, and state transition operations.
- [Java SE 11 — ByteBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html): get/put, wrap, slice, duplicate, compact, direct buffers, byte order.
- [Java SE 11 — FileChannel](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/FileChannel.html): reading/writing via ByteBuffer.
- [Java SE 11 — GZIPInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/GZIPInputStream.html): reading decompressed data and receiving actual byte counts.
- [Java SE 11 — GZIPOutputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/GZIPOutputStream.html): writing GZIP streams.

**Takeaway:** `capacity` indicates buffer size; `limit` is the valid boundary; `position` is the next index; **`remaining = limit - position`** is the amount still available to process in the current window. When **reading**, remaining is unread bytes; when **writing**, remaining is free slots. `flip` switches to reading, `compact` preserves unprocessed data, and `clear` starts fresh writes without erasing bytes. In compression and block I/O, always transfer the exact number of bytes actually received or still unsent.
