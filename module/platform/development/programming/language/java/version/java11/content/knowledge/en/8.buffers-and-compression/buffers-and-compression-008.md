# Byte Order, Direct Buffers, and Heap Buffers in Java 11

**Parent topic:** Buffers and Compression  
**Scope:** Multi-byte binary data representation, byte order (endianness), heap vs. direct `ByteBuffer`, `position/limit/capacity` state, memory sharing, and choosing the right buffer for I/O.

`java.nio.ByteBuffer` is the central data type for byte manipulation in Java NIO. It remains widely used when interacting with `FileChannel`/`SocketChannel`, parsing binary file structures, encoding/decoding data frames, and interoperating with native libraries. All knowledge in this lesson applies in Java 11 and remains valid in modern Java releases. **This is not a new feature introduced specifically in Java 11**: most of the `ByteBuffer` API existed in earlier releases, yet it remains essential foundational knowledge when developing on Java 11+.

It is crucial to distinguish that **byte order describes how bytes of a multi-byte value are arranged**, whereas **heap/direct describes how memory is allocated and accessed**. These are two orthogonal properties: a direct buffer can be big-endian or little-endian, and so can a heap buffer.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain `BIG_ENDIAN`, `LITTLE_ENDIAN`, and why reading the same four bytes in different orders yields different `int` values.
2. Use `ByteBuffer.order(ByteOrder)` with `getShort/putShort`, `getInt/putInt`, `getLong/putLong`, and other multi-byte types.
3. Distinguish `ByteBuffer.allocate`, `allocateDirect`, and `wrap`; check `isDirect()`, `hasArray()`, and the limitations of `array()`.
4. Use `position`, `limit`, `capacity`, `flip`, `clear`, and `compact` to read/write exact byte counts and avoid overflow/underflow.
5. Understand that `duplicate`, `slice`, `asReadOnlyBuffer`, and typed views (such as `asIntBuffer`) **share data** while maintaining independent cursor state; avoid bugs from losing byte order on new views.
6. Choose direct buffers based on I/O patterns, memory cost, and benchmarks rather than assuming they are always faster than heap buffers.
7. Write byte-by-byte tests for binary formats so they behave consistently across operating systems and CPU architectures.

## 2. Byte Order: Same Number, Different Byte Ordering

A Java `int` is 32 bits, or **4 bytes**. For the hexadecimal value `0x12345678`, the byte ordering in storage depends on endianness:

| Byte order | Byte at offset 0 | Offset 1 | Offset 2 | Offset 3 |
|---|---|---|---|---|
| `ByteOrder.BIG_ENDIAN` | `12` | `34` | `56` | `78` |
| `ByteOrder.LITTLE_ENDIAN` | `78` | `56` | `34` | `12` |

Values in the table are written in **hexadecimal**, each cell holding one byte. In big-endian, the most significant byte comes first; in little-endian, the least significant byte comes first.

Byte-level example:

```text
Logical value: 0x12345678 (32-bit)

BIG_ENDIAN:
offset    0    1    2    3
byte     12   34   56   78

LITTLE_ENDIAN:
offset    0    1    2    3
byte     78   56   34   12
```

**Note:** endianness does not change the mathematical value of a number. It only determines how **a number is encoded into bytes and how bytes are interpreted back into a number**. If the same buffer is written as little-endian yet read as big-endian, the value gets byte-swapped unexpectedly.

### 2.1 Default value of Java ByteBuffer

`ByteBuffer.allocate(...)`, `ByteBuffer.allocateDirect(...)`, and `ByteBuffer.wrap(...)` all initialize with a **default byte order of `BIG_ENDIAN`**. This is part of the `ByteBuffer` contract and **does not depend** on the CPU's native byte order.

You can change it directly with:

```java
ByteBuffer buffer = ByteBuffer.allocate(8)
        .order(ByteOrder.LITTLE_ENDIAN);
```

This is a **snippet** requiring `import java.nio.ByteBuffer` and `java.nio.ByteOrder`. Calling `order(...)` sets how **multi-byte** operations interpret bytes on this buffer instance. Byte order does not change the behavior of single-byte `put(byte)` or `get()`.

`ByteOrder.nativeOrder()` returns the native byte order of the hardware running the JVM. It is useful in certain native/direct I/O optimizations, **not as an automatic default for file formats or network protocols**. File format specs, wire protocols, and API documentation dictate whether `BIG_ENDIAN` or `LITTLE_ENDIAN` is required.

### 2.2 Example 1 — Writing and reading an int in both endiannesses

Save the following complete program as **`EndiannessDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public class EndiannessDemo {
    static String bytes(ByteBuffer buffer) {
        StringBuilder hex = new StringBuilder();
        for (int i = 0; i < buffer.limit(); i++) {
            if (i > 0) hex.append(" ");
            hex.append(String.format("%02X",
                    Byte.toUnsignedInt(buffer.get(i))));
        }
        return hex.toString();
    }

    public static void main(String[] args) {
        ByteBuffer big = ByteBuffer.allocate(4);
        ByteBuffer little = ByteBuffer.allocate(4)
                .order(ByteOrder.LITTLE_ENDIAN);

        big.putInt(0x12345678).flip();
        little.putInt(0x12345678).flip();

        System.out.println("default-order=" + big.order());
        System.out.println("big-bytes=" + bytes(big));
        System.out.println("little-bytes=" + bytes(little));
        System.out.printf("big-value=%08X%n", big.getInt(0));
        System.out.printf("little-value=%08X%n", little.getInt(0));

        ByteBuffer duplicate = little.duplicate();
        System.out.println("duplicate-order=" + duplicate.order());
        System.out.printf("little-read-as-big=%08X%n",
                duplicate.getInt(0));
    }
}
```

Run on JDK 11 or a newer JDK supporting `--release 11`:

```bash
javac --release 11 -encoding UTF-8 EndiannessDemo.java
java EndiannessDemo
```

Verified output:

```text
default-order=BIG_ENDIAN
big-bytes=12 34 56 78
little-bytes=78 56 34 12
big-value=12345678
little-value=12345678
duplicate-order=BIG_ENDIAN
little-read-as-big=78563412
```

Explanation:

- `big` and `little` hold the **same logical int value**, encoded differently.
- `getInt(0)` reads **at byte offset 0** without modifying `position`; because each buffer reads using its own order, both yield `0x12345678`.
- `little.duplicate()` in Java 11 shares the same data, yet the new buffer defaults to **`BIG_ENDIAN`**. Reading without resetting `LITTLE_ENDIAN` interprets the four bytes `78 56 34 12` as `0x78563412`.
- `Byte.toUnsignedInt(...)` turns a signed Java byte (`-128` to `127`) into `0..255` for accurate hex printing. Never infer from a negative `byte` value that binary data is corrupted.

Lesson from this example: **writer and reader must agree on endianness**, and never assume a new buffer view inherits a previously configured byte order.

## 3. Byte Order Applies Only When Interpreting Multi-Byte Values

`ByteBuffer` has several API groups:

| API group | Examples | Does byte order apply? |
|---|---|---|
| Single-byte read/write | `get()`, `get(index)`, `put(byte)` | No |
| Multi-byte integer read/write | `getShort/putShort`, `getInt/putInt`, `getLong/putLong` | Yes |
| Floating-point read/write | `getFloat/putFloat`, `getDouble/putDouble` | Yes, on the floating-point bit representation |
| Java `char` read/write | `getChar/putChar` | Yes, `char` is 2 bytes |
| Raw byte slice read/write | `get(byte[])`, `put(byte[])` | Does not swap bytes inside the array |
| Typed views | `asIntBuffer()`, `asLongBuffer()`... | View captures the byte order active at creation time |

**The index in `getInt(int index)` is a byte offset**, not "the index-th int element". Thus `getInt(4)` reads four bytes starting at byte offset 4. In an `IntBuffer` created via `asIntBuffer()`, element indices are counted in 4-byte `int` units.

Example reading a two-field binary header:

```java
ByteBuffer header = ByteBuffer.wrap(rawHeader)
        .order(ByteOrder.BIG_ENDIAN);
int signature = Short.toUnsignedInt(header.getShort());
int version = Byte.toUnsignedInt(header.get());
```

This is a **snippet** requiring `ByteBuffer` and `ByteOrder` imports and a `byte[]` `rawHeader` of at least 3 bytes. `getShort()` consumes two bytes, and `get()` consumes one byte. `Short.toUnsignedInt` lets you interpret a 16-bit unsigned protocol field; Java `short` itself is signed. If the header specification uses little-endian, switch to `order(ByteOrder.LITTLE_ENDIAN)` before reading.

**There is no universal endianness for "all UTF-8 data"**: UTF-8 encodes text into bytes according to its encoding rules; you must never reverse UTF-8 byte sequences the way you flip byte order of an `int`. When working with compressed data (`gzip`, `deflate`...), byte order of metadata fields must follow the **compression format specification**, while the compressed byte stream itself must not be arbitrarily byte-swapped. Endianness in this lesson mainly concerns **multi-byte binary numeric fields**.

## 4. How Do Heap Buffers and Direct Buffers Differ?

`ByteBuffer` comes in two broad categories: **non-direct** (typically heap-backed) and **direct**.

| Property | `ByteBuffer.allocate(n)` — heap | `ByteBuffer.allocateDirect(n)` — direct |
|---|---|---|
| `isDirect()` | `false` | `true` |
| Allocation | Backed by a `byte[]` on the Java heap | Storage may reside outside the ordinary GC-managed heap |
| `hasArray()` on original writable buffer | `true` | **Do not assume**; always check `hasArray()` |
| `array()` | Backing array accessible when `hasArray() == true` | Must not be called without checking `hasArray()` |
| Allocation/reclamation cost | Usually lower for small, short-lived buffers | Usually higher; more complex memory management |
| Native I/O | May require copying through an intermediate buffer | JVM attempts to avoid some intermediate copies |
| Default byte order | `BIG_ENDIAN` | `BIG_ENDIAN` |
| Best-fit workloads | In-memory processing, small buffers, array manipulation | Substantial native I/O, longer-lived buffers, measurable gain |

**Technical conclusion:** Direct does not mean "always off-heap via one fixed VM mechanism" or "always zero-copy". Java documentation only guarantees that the JVM **makes a best effort** to use direct buffers efficiently for native I/O; allocation cost, direct usability, and performance gains depend on JDK, OS, channel type, and workload.

### 4.1 Creating buffers

```java
ByteBuffer heap = ByteBuffer.allocate(8192);
ByteBuffer direct = ByteBuffer.allocateDirect(8192);
ByteBuffer wrapped = ByteBuffer.wrap(new byte[]{1, 2, 3});
```

This is a **snippet** requiring `import java.nio.ByteBuffer`. `allocate` and `allocateDirect` return new buffers with `position = 0`, `limit = capacity`, bytes initialized to 0, and `order = BIG_ENDIAN`. `wrap(byte[])` creates a buffer **sharing** the supplied array; mutating the buffer mutates the array and vice versa.

A direct buffer is **not** a plain `byte[]` accessible directly via `array()`. Java does not guarantee that `allocateDirect` exposes an accessible backing array, so general-purpose code must write:

```java
if (buffer.hasArray()) {
    byte[] backing = buffer.array();
    int firstRemainingByte = buffer.arrayOffset()
            + buffer.position();
    // Only use the remaining() window and carefully manage array edits.
} else {
    // Read via get(...) or pass the ByteBuffer directly to NIO APIs.
}
```

This is a **snippet** where `buffer` must be a valid `ByteBuffer`. `array()` returns the entire backing array, **without slicing** to `position/limit`; remaining data starts at `arrayOffset() + position()` for length `remaining()`. For read-only buffers, `hasArray()` can return `false` even when the underlying buffer was allocated on the heap. Thus `hasArray()` and `isDirect()` are **two distinct questions**.

### 4.2 When to choose direct buffers?

Direct buffers are usually worth considering when these conditions align: sustained I/O over NIO channels, sizable and/or reused buffers, profiling reveals copy overhead as a bottleneck, and the application tracks its memory budget.

Heap buffers generally suit small or short-lived data, `byte[]`-heavy code, pure in-JVM processing, or cases where benchmarks show no benefit from direct buffers.

Direct buffers can raise the process memory footprint in ways that **heap used** metrics do not capture. Avoid allocating unbounded direct buffers per request and expecting GC to reclaim them immediately; consider bounded reuse, size/count caps, monitoring native/direct memory metrics, and verifying behavior on the target JDK. Avoid relying on internal, non-standard cleanup APIs not guaranteed by standard Java APIs.

**Do not switch to direct just because you heard it is "faster"**. A reliable benchmark must compare equal data sizes, buffer reuse strategies, channel types, JVM warm-up, end-to-end throughput/latency, and total process memory—not merely the micro-time of `allocateDirect()`.

## 5. Buffer State: capacity, position, limit, and remaining

A `ByteBuffer` is a **memory region plus state cursors**. Core properties:

- `capacity()`: total number of bytes the buffer can hold; fixed for that buffer's lifetime.
- `position()`: index of the next relative `get()/put()` operation.
- `limit()`: **exclusive** boundary for relative reads or writes. Valid positions satisfy `0 <= position <= limit <= capacity`.
- `remaining()`: equals `limit - position`; `hasRemaining()` indicates whether bytes remain in the active region.

Key state-mutating methods:

| Method | Effect | When to use |
|---|---|---|
| Relative `put(...)` | Writes starting at `position`, then advances `position` | Producing data |
| Relative `get(...)` | Reads starting at `position`, then advances `position` | Consuming data |
| `put(index, ...)` / `get(index)` | Accesses at absolute offset, **without** changing `position` | Fixed-offset header fields |
| `flip()` | `limit = position`, `position = 0`, clears mark | Switching from writing to reading newly written bytes |
| `clear()` | `position = 0`, `limit = capacity`, clears mark | Preparing to overwrite the whole region |
| `rewind()` | `position = 0`, keeps `limit` | Re-reading the already bounded region |
| `compact()` | Shifts **unread** bytes to start, `position = remaining`, `limit = capacity` | Appending more writes while unread data remains |
| `mark()` / `reset()` | Saves and restores position when needed | Parsers needing to backtrack within the buffer |

**Important:** `clear()` **does not erase bytes** in storage, and `flip()` does not copy data. They only adjust state so subsequent operations know which range can be read or written. Reading past `limit` can throw `BufferUnderflowException`; writing past limit throws `BufferOverflowException`. Never use `capacity()` as the valid byte count after writing fewer bytes than capacity.

### Typical cycle when sending data through a channel

```java
ByteBuffer buffer = ByteBuffer.allocateDirect(8192);
buffer.put(payload);      // payload is a byte[] that fits capacity
buffer.flip();            // ready to read the written bytes
while (buffer.hasRemaining()) {
    channel.write(buffer);
}
buffer.clear();           // ready to reuse for the next write
```

This is a **snippet** inside a method, requiring `payload` to be a `byte[]` within capacity, `channel` an open channel with `write(ByteBuffer)`, and proper `IOException` handling. When writing to a channel, a single `write` **may consume fewer bytes** than `remaining()`; loop until empty or handle non-blocking readiness if the channel can return 0. On a non-blocking `SocketChannel`, never busy-spin when `write` returns 0; use selector/readiness notification or proper scheduling.

## 6. Example 2 — heap/direct, flip, and compact

Save the following program as **`BufferLifecycleDemo.java`**:

```java
import java.nio.ByteBuffer;

public class BufferLifecycleDemo {
    public static void main(String[] args) {
        ByteBuffer heap = ByteBuffer.allocate(8);
        ByteBuffer direct = ByteBuffer.allocateDirect(8);

        System.out.println("heap-isDirect=" + heap.isDirect());
        System.out.println("heap-hasArray=" + heap.hasArray());
        System.out.println("direct-isDirect=" + direct.isDirect());
        System.out.println("direct-slice-isDirect="
                + direct.slice().isDirect());

        heap.put(new byte[]{10, 20, 30, 40});
        System.out.println("write-position=" + heap.position());
        heap.flip();
        System.out.println("read-limit=" + heap.limit());
        System.out.println("first=" + Byte.toUnsignedInt(heap.get()));
        System.out.println("second=" + Byte.toUnsignedInt(heap.get()));

        heap.compact();
        System.out.println("compact-position=" + heap.position());
        heap.put((byte) 50);
        heap.flip();

        System.out.println("remaining="
                + Byte.toUnsignedInt(heap.get()) + ","
                + Byte.toUnsignedInt(heap.get()) + ","
                + Byte.toUnsignedInt(heap.get()));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 BufferLifecycleDemo.java
java BufferLifecycleDemo
```

Exact output:

```text
heap-isDirect=false
heap-hasArray=true
direct-isDirect=true
direct-slice-isDirect=true
write-position=4
read-limit=4
first=10
second=20
compact-position=2
remaining=30,40,50
```

State walkthrough:

1. `heap.put` writes four bytes `10,20,30,40`, so `position = 4`; `capacity = 8`.
2. `flip()` sets `limit = 4` and `position = 0`, allowing reading of the exact four written bytes.
3. Two `get()` calls consume 10 and 20; `position = 2`, leaving two unread bytes `30,40`.
4. `compact()` shifts `30,40` to the front; `position = 2` and `limit = 8`, ready for appending.
5. `put((byte)50)` appends byte 50; `flip()` lets us read `30,40,50` contiguously.

**Scope note:** `direct-slice-isDirect=true` is guaranteed by the API: `slice()` of a direct buffer is also direct. The example omits `direct.hasArray()` because the specification does not mandate a uniform answer across all implementations; check `hasArray()` at runtime if you need a backing array.

## 7. slice, duplicate, read-only, and Typed Views: Controlled Data Sharing

When creating a buffer view, the essential questions are: **is content copied or shared, and are the state cursors independent?**

| API | Backing data | Position/limit/mark | Byte order of new view in Java 11 |
|---|---|---|---|
| `duplicate()` | Shares entire content with parent | Initially matches parent, then independent | `BIG_ENDIAN` |
| `slice()` | Shares region from parent's current `position` to `limit` | `position = 0`; `limit = capacity = remaining` of parent | `BIG_ENDIAN` |
| `asReadOnlyBuffer()` | Shares data; view cannot be written | Initially matches parent, then independent | `BIG_ENDIAN` |
| `asIntBuffer()` | Shares data viewed as 4-byte `int` elements | Independent state; indexed in `int` elements | Captures parent's order **at view creation time** |

The Java 11 specification defines that `ByteBuffer` views from `duplicate/slice/asReadOnlyBuffer` start with `BIG_ENDIAN` order; if little-endian is needed, **reset `order(ByteOrder.LITTLE_ENDIAN)` on the new view** before reading or writing multi-byte values. Typed views like `IntBuffer` retain the order active when created; changing `parent.order(...)` later does not alter the typed view's captured order.

**None of these views deep-copy data by default.** Modifying the parent makes the change visible in the shared region of the view. Modifying a writable view is visible in the parent. `asReadOnlyBuffer()` only blocks writes **through that view**, rather than making backing storage immutable if the parent remains writable.

### Example 3 — Byte order effects and content sharing

Save as **`BufferViewsDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.IntBuffer;

public class BufferViewsDemo {
    public static void main(String[] args) {
        ByteBuffer bytes = ByteBuffer.allocate(8)
                .order(ByteOrder.LITTLE_ENDIAN);
        bytes.putInt(0x01020304).putInt(0x05060708);
        bytes.flip();

        IntBuffer ints = bytes.asIntBuffer();
        bytes.order(ByteOrder.BIG_ENDIAN);

        System.out.println("view-order=" + ints.order());
        System.out.printf("view-first=%08X%n", ints.get(0));
        System.out.printf("parent-first-big=%08X%n", bytes.getInt(0));
        System.out.println("parent-position=" + bytes.position());

        bytes.order(ByteOrder.LITTLE_ENDIAN).position(4);
        ByteBuffer slice = bytes.slice();
        ByteBuffer duplicate = bytes.duplicate();

        System.out.println("slice-capacity=" + slice.capacity());
        System.out.println("slice-order=" + slice.order());
        System.out.println("duplicate-order=" + duplicate.order());

        slice.put(0, (byte) 0x7F);
        System.out.printf("shared-byte=%02X%n",
                Byte.toUnsignedInt(bytes.get(4)));
        duplicate.position(0);
        System.out.println("parent-position-after-duplicate="
                + bytes.position());

        ByteBuffer readOnly = bytes.asReadOnlyBuffer();
        System.out.println("read-only=" + readOnly.isReadOnly());
        System.out.println("read-only-has-array=" + readOnly.hasArray());
    }
}
```

```bash
javac --release 11 -encoding UTF-8 BufferViewsDemo.java
java BufferViewsDemo
```

Verified output:

```text
view-order=LITTLE_ENDIAN
view-first=01020304
parent-first-big=04030201
parent-position=0
slice-capacity=4
slice-order=BIG_ENDIAN
duplicate-order=BIG_ENDIAN
shared-byte=7F
parent-position-after-duplicate=4
read-only=true
read-only-has-array=false
```

**Key inferences:**

- `asIntBuffer()` was created while parent was `LITTLE_ENDIAN`, so the view retains `LITTLE_ENDIAN`. After switching parent to `BIG_ENDIAN`, `parent.getInt(0)` reads the same four bytes in big-endian order, yielding `0x04030201`.
- `getInt(0)` is an absolute access, so parent remains at `position = 0` afterward.
- Setting parent `position = 4` then calling `slice()` creates a view of the last four bytes with `capacity = 4`. `slice.put(0, ...)` modifies byte offset 4 of the parent.
- Changing `duplicate.position(0)` does not alter `parent.position()` (still 4), even though both look at the same backing data.
- The read-only view has `isReadOnly() = true` and `hasArray() = false` here. Even though parent is heap-backed, code cannot obtain its backing array via the read-only view.

**Sharing warning:** A view can keep a large backing buffer alive after the parent reference is dropped. If a small view references a huge buffer, do not expect the large memory block to be freed early. Never allow multiple threads to read/write shared mutable storage without synchronization or explicit ownership.

## 8. Wrap and arrayOffset: When a Buffer Does Not Start at the Beginning of an Array

With `ByteBuffer.wrap(array, offset, length)`, the initial values are easy to misunderstand:

- `capacity = array.length`, not `length`.
- `position = offset`.
- `limit = offset + length`.
- The buffer shares content directly with `array`; the wrapper's initial `arrayOffset()` is 0.
- If you want a view with `position = 0` and `capacity = length`, call `slice()` on the bounded window. The new view still shares the array, and its `arrayOffset()` can become non-zero.

Example:

```java
byte[] raw = {10, 20, 30, 40, 50};
ByteBuffer region = ByteBuffer.wrap(raw, 1, 3);
System.out.println(region.position());  // 1
System.out.println(region.limit());     // 4
System.out.println(region.capacity());  // 5

ByteBuffer view = region.slice();
System.out.println(view.position());    // 0
System.out.println(view.capacity());    // 3
System.out.println(view.arrayOffset()); // 1
```

This is a **snippet** requiring `import java.nio.ByteBuffer`. Use `region.remaining()` to see the three bytes `20,30,40` ready for relative operations. Passing `region.array()` to another API without offset/length may cause that API to process **all five bytes**, including bytes outside the intended record. Similarly, reading `view.array()` without `view.arrayOffset()` reads from the wrong starting byte.

For APIs that accept `ByteBuffer` directly, prefer passing the buffer with properly set `position/limit`. Only access the array directly when `hasArray()` guarantees access and you explicitly handle `arrayOffset()+position()` and `remaining()`.

## 9. Choosing Buffers in NIO Channels and Binary Pipelines

### 9.1 When heap buffers are good enough

- Small files or packets processed in memory, with data already in `byte[]`.
- Parsers doing heavy array manipulation where copying is not a measured bottleneck.
- Numerous short-lived buffers allocated and collected rapidly.
- Typical binary parsing in applications without special native I/O demands.

### 9.2 When to consider direct buffers

- Relatively large data streams flowing frequently through `FileChannel`/`SocketChannel`.
- Buffers reused over a well-defined lifecycle rather than allocated per request.
- Profiling and benchmarks show intermediate-buffer copying is a significant cost.
- Proper monitoring of direct/native memory when running in containers or quota-restricted environments.

Using `allocateDirect` does not alter endianness. If a binary protocol specifies little-endian, construct:

```java
ByteBuffer packet = ByteBuffer.allocateDirect(4096)
        .order(ByteOrder.LITTLE_ENDIAN);
```

**Reading from a channel:** `channel.read(buffer)` returns the number of bytes read, or `-1` at EOF for applicable channels; a single read does not guarantee a complete packet. On non-blocking channels, the byte count may be 0. Parsers must therefore track header/body completeness and read incrementally per the protocol.

**Writing to a channel:** `channel.write(buffer)` can write partially; preserve `position/limit` and resume when the channel is ready. `flip` before writing, and `compact` when unprocessed bytes remain and more input must be appended.

**Do not rely on `nativeOrder` when writing files:** if a file format specifies big-endian, write big-endian even on little-endian CPUs. Changing hardware or JVM must never alter file bytes or wire protocols.

### 9.3 Relationship to data compression

Buffers often sit before or after a compression layer:

```text
ByteBuffer holding raw payload
   -> compression codec
   -> ByteBuffer/byte[] holding compressed bytes
   -> channel or storage
```

A compressed payload is a **byte sequence defined by the codec specification**; choosing direct or heap affects memory placement and I/O interfacing, while byte order only affects reading/writing **multi-byte binary numeric fields** defined by the container format. Never byte-swap a compressed payload when switching between `BIG_ENDIAN` and `LITTLE_ENDIAN`.

If a compression library accepts only `byte[]`, a direct buffer may have to be copied into an array to invoke that API, leaving no reason to assume direct is faster. When a codec API accepts `ByteBuffer`, verify whether it respects `position/limit` and whether it requires a direct buffer.

## 10. Practical Testing and Common Pitfalls

A binary parser test should verify **raw bytes**, **decoded values**, **byte order**, **remaining bytes**, and **insufficient-byte cases**. Example matrix:

| Case | Input / state | Expected |
|---|---|---|
| Big endian | Bytes `12 34 56 78`, order BIG | `getInt(0) == 0x12345678` |
| Little endian | Bytes `78 56 34 12`, order LITTLE | `getInt(0) == 0x12345678` |
| Wrong order read | Bytes `78 56 34 12`, order BIG | Value `0x78563412` |
| Sufficient bytes | `remaining() == 4`, call `getInt()` | Succeeds; `position` advances by 4 |
| Insufficient bytes | `remaining() < 4`, call `getInt()` | `BufferUnderflowException` |
| Write past limit | `remaining() < 4`, call `putInt(...)` | `BufferOverflowException` |
| Signed byte in Java | `buffer.get() == (byte)0xFF` | `Byte.toUnsignedInt(...) == 255` |
| Shared slice | Modify `slice.put(0, ...)` | Parent sees the modified byte |
| Independent cursor | Modify `duplicate.position(...)` | Parent position unchanged |
| Read-only | Call `put(...)` on read-only view | `ReadOnlyBufferException` |
| Heap backing | `ByteBuffer.allocate(8).hasArray()` | `true` |
| Direct flag | `ByteBuffer.allocateDirect(8).isDirect()` | `true` |

**Common pitfalls and fixes:**

1. **Using `ByteOrder.nativeOrder()` for network/file formats.** Native order is platform-dependent; follow the data specification instead.
2. **Writing little-endian yet reading big-endian.** Values silently corrupt without throwing an exception; test with asymmetric bytes like `12 34 56 78`.
3. **Forgetting `flip()` after writing.** `position` remains at the end of written data; consumers may read unwritten bytes or see missing payload.
4. **Thinking `clear()` erases data.** It only resets state; old bytes remain in memory and can leak if serialized beyond the valid region.
5. **Using `capacity()` instead of `remaining()`.** Risks sending trailing garbage or reading past `limit`; rely on `position/limit`.
6. **Calling `array()` on every buffer.** Direct/read-only buffers may prohibit array access; check `hasArray()` and `arrayOffset()`.
7. **Assuming `slice/duplicate` deep-copy.** Views share memory; copy explicitly when an independent snapshot is required.
8. **Forgetting to set byte order on new views.** For `duplicate/slice/asReadOnlyBuffer` in Java 11, reset order as needed before multi-byte reads.
9. **Assuming direct is always faster than heap.** Allocation and lifecycle costs can be significant; benchmark your actual workload and manage memory budgets.
10. **Returning buffers with sensitive data straight to a pool without scrubbing.** `clear` does not wipe content; apply an explicit zeroing/overwrite policy on reuse so data from an earlier request is never leaked.
11. **Sharing a mutable buffer across threads.** Position/limit and contents will race; enforce clear ownership or synchronization.
12. **Assuming a single `channel.read/write` handles a whole packet.** Channels can perform partial reads/writes; track `remaining()` and handle I/O statefully.

## 11. Practice Questions with Answers

**1.** How is `0x01020304` written in little-endian bytes?  
**Answer:** `04 03 02 01`. If those bytes are read as big-endian, the result is `0x04030201`.

**2.** What is the default byte order of a direct buffer?  
**Answer:** `BIG_ENDIAN`, the same as a new heap buffer; direct/heap does not dictate endianness.

**3.** Why is `ByteBuffer.wrap(raw, 2, 4).capacity()` not necessarily 4?  
**Answer:** This overload sets capacity to `raw.length`, `position = 2`, and `limit = 6`; call `slice()` if you need a separate view whose capacity is 4.

**4.** Why is `ByteBuffer.allocateDirect(4096).array()` unreliable?  
**Answer:** The API does not guarantee that a direct buffer exposes an accessible backing array. Check `hasArray()` or use `get/put` and NIO channels directly.

**5.** `asIntBuffer()` is created while the parent is `LITTLE_ENDIAN`. Afterward the parent switches to `BIG_ENDIAN`. Which order does the view use?  
**Answer:** The typed view retains `LITTLE_ENDIAN` from creation time; the updated parent uses `BIG_ENDIAN` for its own `getInt` calls.

**6.** After `put(new byte[]{1,2,3})` into a buffer of capacity 8, what ensures the consumer reads only three bytes?  
**Answer:** Call `flip()` so `limit = 3` and `position = 0`; do not read up to capacity 8.

**7.** After consuming two of four bytes, you need to receive more bytes while keeping the two unprocessed bytes. What should you call?  
**Answer:** `compact()` shifts the two remaining bytes to the start and places position right after them; then continue `put` and `flip` before the next read pass.

**8.** Is `asReadOnlyBuffer()` a copy of data safe from all mutations?  
**Answer:** No; it shares memory and only prevents writes through the read-only view itself. The parent can still modify the content.

**9.** Why can `ByteBuffer.get()` print a negative number when the binary byte is `FF`?  
**Answer:** Java's `byte` type is signed. Use `Byte.toUnsignedInt(buffer.get())` to get `255` when interpreting unsigned bytes.

**10.** In a system using many short-lived direct buffers, what should you do before replacing all heap buffers with direct ones?  
**Answer:** Benchmark under the same workload, measuring allocation/reclamation cost, I/O throughput/latency, native memory, and GC; adopt direct buffers only when gains are proven and memory budgets are controlled.

## 12. Standard API Reference

- [Java SE 11 — ByteBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html): `allocate`, `allocateDirect`, `wrap`, `order`, `get/put`, `slice`, `duplicate`, typed views, direct vs. non-direct.
- [Java SE 11 — ByteOrder](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteOrder.html): `BIG_ENDIAN`, `LITTLE_ENDIAN`, `nativeOrder()`.
- [Java SE 11 — Buffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/Buffer.html): `position`, `limit`, `capacity`, `flip`, `clear`, `rewind`, `remaining`.
- [Java SE 11 — IntBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/IntBuffer.html): typed view and operations on `int` elements.
- [Java SE 11 — FileChannel](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/channels/FileChannel.html): reading/writing `ByteBuffer`s via channel I/O.
- [Java SE 11 — Byte](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Byte.html) and [Short](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Short.html): unsigned conversions when reading binary structures.

**Guiding principle:** Determine **the data's byte format first**, then select the buffer type and lifecycle. Endianness must come from the format specification; heap vs. direct must come from real I/O needs and measurements. When sharing views, manage byte order, valid bounds, and mutation rights explicitly.
