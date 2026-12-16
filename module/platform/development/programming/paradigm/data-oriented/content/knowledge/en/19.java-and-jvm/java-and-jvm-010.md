# ByteBuffer: Binary Data, Byte Order, and Positional Access

In the **Java and JVM** chapter of **Data-Oriented Programming (DOP)**, data representation does not stop at objects, records, or collections. When data crosses networks, binary files, shared buffers, or native libraries, applications must work with a **sequence of bytes governed by an explicit layout and read/write contract**. `java.nio.ByteBuffer` is a core JVM tool for that need.

Suppose a service receives packets containing **a magic identifier, version, flags, payload length, and payload bytes**. If each side guesses how to interpret the bytes, an integer can be misread due to byte order; an unchecked length field can trigger absurd allocations; or a partial read can be mistaken for a complete record. `ByteBuffer` lets you read and write primitive types using a **stateful cursor**, yet the application must still design the **protocol, bounds, ownership, and validation**.

This lesson focuses on:

- distinguishing **`capacity`, `position`, `limit`, and `mark`**;
- understanding **relative** and **absolute** operations;
- interpreting **big-endian/little-endian** per contract;
- using `allocate`, `allocateDirect`, `wrap`, `slice`, `duplicate`, and controlled views;
- building a Java codec for binary packets and handling partial reads;
- recognizing pitfalls around aliasing, incomplete frames, direct memory, and concurrency;
- connecting binary layout to **SoA/AoS, batch processing, locality, ECS, and measured optimization**.

DOP thinking emphasizes **defining explicit data contracts, bounding mutable state, and separating processing from storage**. DOD guides when a contiguous binary layout fits better than regular objects. **Never replace every Java object with `ByteBuffer` expecting automatic speedups**; benefits depend on workload and conversion overhead.

## 1. What Is `ByteBuffer` and Which Problem Does It Solve?

`ByteBuffer` is an abstract class in `java.nio` representing a **byte sequence accessed via cursor-controlled operations**. It supports:

- reading and writing individual `byte`s or primitives like `short`, `int`, `long`, `float`, `double`;
- sequential cursor access or absolute index access;
- bounding an active readable region;
- choosing byte order for multi-byte primitives;
- creating views over shared memory, or moving between heap buffers and direct memory;
- working with channel I/O APIs such as `FileChannel` and `SocketChannel`.

Practical use cases:

| Scenario | Role of `ByteBuffer` | Additional Requirements |
|---|---|---|
| Network packets | Encode/decode headers and payloads | Framing, length limits, partial reads |
| Binary files | Read records at defined offsets | Schema versions, corruption handling, byte order |
| Native interop | Represent contiguous byte layouts | ABI, alignment, lifetime, ownership |
| Numeric batches | Read fixed-stride record sequences | Types, offsets, locality, benchmarks |
| ECS/engines | Store or serialize components in binary | IDs, schemas, snapshots, structural changes |
| Zero-copy / fewer copies | Pass views to suitable consumers | Never reuse backing memory while readers hold views |

**`ByteBuffer` is not an automatic serializer.** It does not know how many fields a packet has, which fields are unsigned, or which protocol versions are compatible. Those decisions belong to the application-defined **data contract**.

## 2. Four Core State Properties: `capacity`, `position`, `limit`, `mark`

Every buffer tracks:

- **`capacity`**: maximum bytes the buffer can hold; immutable for that buffer's lifetime.
- **`position`**: index of the next byte to read or write in relative operations.
- **`limit`**: **exclusive** upper bound of the active data region.
- **`mark`**: optional saved position to return to via `reset()`.

Invariant:

\[
0 \le \mathrm{position} \le \mathrm{limit} \le \mathrm{capacity}
\]

`remaining()` equals `limit() - position()`, while `hasRemaining()` reports whether any bytes remain before `limit`.

```text
ByteBuffer capacity = 12, position = 4, limit = 9

offset:    0  1  2  3 | 4  5  6  7  8 | 9 10 11
           already    |  remaining    | past limit
           traversed  ^                ^
                   position          limit

remaining = 9 - 4 = 5 bytes
```

**`limit` does not automatically equal the number of bytes written since allocation.** `allocate(12)` starts with `position=0, limit=12, capacity=12`, even though no valid packet has been written yet. The application must manage transitions into read mode.

### Reading State Example

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocate(12);
System.out.println(buffer.capacity());   // 12
System.out.println(buffer.position());   // 0
System.out.println(buffer.limit());      // 12

buffer.put((byte) 10);
buffer.put((byte) 20);
buffer.put((byte) 30);
System.out.println(buffer.position());   // 3
System.out.println(buffer.remaining());  // 9: writable space left

buffer.flip();
System.out.println(buffer.position());   // 0
System.out.println(buffer.limit());      // 3
System.out.println(buffer.remaining());  // 3: meaningful bytes to read
```

Crucially, **the exact same `remaining()` property means different things depending on mode**. In write mode, it is remaining writable capacity; in read mode, it is unread data between `position` and `limit`.

## 3. Switching Between Write and Read: `flip`, `clear`, `rewind`, `compact`

Many `ByteBuffer` bugs stem from forgetting a mode-transition call.

| Method | Cursor Effect | When to Use |
|---|---|---|
| `flip()` | `limit = position`, `position = 0`, discards mark | Finished writing; preparing to read written bytes |
| `clear()` | `position = 0`, `limit = capacity`, discards mark | Preparing to overwrite buffer from scratch |
| `rewind()` | `position = 0`, keeps `limit`, discards mark | Re-reading current active region from start |
| `compact()` | Shifts unread bytes to start; `position = remaining`, `limit = capacity` | Finished partial read; preparing to append more bytes |
| `mark()` | Records current `position` | Want to return cursor after speculative reads |
| `reset()` | Restores `position` to `mark` | Rolling back to marked point if mark is still valid |

```mermaid
flowchart LR
    W["Write mode<br/>position = bytes written"] -->|"flip()"| R["Read mode<br/>[position,limit) is data awaiting read"]
    R -->|"compact()"| W
    R -->|"clear() logically discards unread data"| W
    R -->|"rewind() re-read"| R
```

### Example: Why Use `compact` Instead of `clear`?

Suppose a buffer received 10 bytes, the parser consumed 6 bytes, and 4 bytes of the next packet remain:

```text
Before compact (read mode):
capacity=16, position=6, limit=10

[read 6 bytes][4 unread bytes][unused space]
              ^
           position

After compact (write mode):
[4 unread bytes][space to receive 12 more bytes]
                ^
             position=4
limit=16
```

Calling `clear()` immediately loses track of those four unread bytes—**not necessarily zeroing RAM**, yet marking that region overwritable on the next read. `clear()` only resets cursor state; **it does not zero-fill, protect secrets, or invalidate old aliases**.

### `mark` and `reset` Operations

```java
ByteBuffer b = ByteBuffer.wrap(new byte[] {10, 20, 30});

int first = Byte.toUnsignedInt(b.get()); // 10, position=1
b.mark();                                // mark=1
int second = Byte.toUnsignedInt(b.get()); // 20, position=2
b.reset();                               // position=1
int again = Byte.toUnsignedInt(b.get());  // 20
```

`reset()` throws `InvalidMarkException` if no mark was set or if the mark was invalidated. In binary parsers handling partial reads, using `duplicate()` as a trial cursor and committing `position` only once a full frame is available is usually easier to reason about than managing `mark` across error branches.

## 4. Relative Access vs. Absolute Access

**Relative access** reads/writes at `position` and advances `position`:

```java
ByteBuffer b = ByteBuffer.allocate(8);
b.putInt(42);          // Writes 4 bytes, position 0 -> 4.
b.putShort((short) 7); // Writes 2 bytes, position 4 -> 6.
b.flip();              // position=0, limit=6.

int id = b.getInt();         // 42, position=4.
short status = b.getShort(); // 7, position=6.
System.out.println(b.hasRemaining()); // false.
```

**Absolute access** takes an explicit byte index and **does not modify `position`**:

```java
ByteBuffer b = ByteBuffer.allocate(12);
b.putInt(0, 1001); // Bytes [0..4).
b.putInt(4, 2002); // Bytes [4..8).
b.putInt(8, 3003); // Bytes [8..12).

System.out.println(b.position()); // 0.
System.out.println(b.getInt(4));  // 2002.
System.out.println(b.position()); // Still 0.
```

Absolute access is very useful for **fixed-offset record fields** or patching a header field after writing the body. However:

- `index` is a **byte offset**, not an `int` element index;
- `getInt(i)` requires bytes `[i, i+4)` within accessible bounds;
- relative `getInt()` requires at least 4 bytes `remaining()`;
- absolute `get`/`put` **do not advance the written data boundary**: if you write via absolute puts and call `flip()` while `position` is still `0`, `limit` becomes `0`!

### Pitfall: Absolute Writes Followed by `flip`

```java
ByteBuffer header = ByteBuffer.allocate(8);
header.putInt(0, 0x01020304);
header.putInt(4, 99);

// Do not flip immediately: position is still 0.
header.position(8); // Declare that the first 8 bytes are populated.
header.flip();      // position=0, limit=8.
```

When using absolute access in multiple places, establish a **clear contract for the populated data range**. Otherwise, mixing logical length with cursor state causes dropped frames or out-of-bounds reads.

## 5. Byte Order: Big-Endian and Little-Endian

A multi-byte integer can be stored in two common byte orders:

- **Big-endian:** most significant byte comes first.
- **Little-endian:** least significant byte comes first.

For the 32-bit integer `0x01020304`:

```text
Value: 0x01020304

Big-endian bytes:     01 02 03 04
Little-endian bytes:  04 03 02 01

Reading the same sequence 01 02 03 04:
  big-endian    → 0x01020304
  little-endian → 0x04030201
```

A newly created `ByteBuffer` defaults to `ByteOrder.BIG_ENDIAN` for multi-byte types; **never rely on the CPU's native byte order when designing protocols**. To use little-endian, call `order(ByteOrder.LITTLE_ENDIAN)` on the buffer instance performing reads/writes.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer b = ByteBuffer.allocate(4);
b.order(ByteOrder.BIG_ENDIAN);
b.putInt(0x01020304);

System.out.printf("%02X %02X %02X %02X%n",
    b.get(0) & 0xFF,
    b.get(1) & 0xFF,
    b.get(2) & 0xFF,
    b.get(3) & 0xFF);
// 01 02 03 04

b.flip();
System.out.printf("BE: %08X%n", b.getInt());
// 01020304

b.rewind();
b.order(ByteOrder.LITTLE_ENDIAN);
System.out.printf("LE: %08X%n", b.getInt());
// 04030201
```

**Byte order affects multi-byte types** (`short/int/long/float/double`), not single bytes. Reading with the wrong endianness yields a **type-valid but numerically wrong** value—unlike underflow bugs which fail loudly with exceptions.

### How to Choose Byte Order

| Context | Recommended Rule |
|---|---|
| Custom network protocol | Fix **one endianness** in the specification, typically big-endian |
| Existing binary file format | Follow the endianness specified by the file format |
| Cross-platform headers | Document endianness per field; never infer from OS |
| Native interop | Match the native ABI/contract; `ByteOrder.nativeOrder()` only when explicitly permitted |
| Mixed-endian formats | Set `order` explicitly on each view/section; avoid implicit order mutations mid-parse |

**`ByteOrder.nativeOrder()` is not a safe default for persisted files or network wire formats**: the same file must decode identically across architectures.

## 6. Java `byte` Is Signed: Handling Unsigned Fields

In Java, `byte` ranges `-128..127` and `short` ranges `-32768..32767`. In wire protocols, an **unsigned 8-bit** field holds `0..255`, and an unsigned 16-bit field holds `0..65535`.

```java
ByteBuffer b = ByteBuffer.allocate(3);
b.put((byte) 0xFF);
b.putShort((short) 0xCAFE);
b.flip();

int u8 = Byte.toUnsignedInt(b.get());         // 255.
int u16 = Short.toUnsignedInt(b.getShort());  // 51966.
```

Common conversions:

| Wire Type | ByteBuffer Read | Safe Java Representation |
|---|---|---|
| Signed 8-bit | `get()` | `byte` or widen to `int` |
| Unsigned 8-bit | `Byte.toUnsignedInt(get())` | `int` |
| Signed 16-bit | `getShort()` | `short` or `int` |
| Unsigned 16-bit | `Short.toUnsignedInt(getShort())` | `int` |
| Signed 32-bit | `getInt()` | `int` |
| Unsigned 32-bit | `Integer.toUnsignedLong(getInt())` | `long` |
| Signed 64-bit | `getLong()` | `long` |

For unsigned 64-bit values, Java `long` cannot represent all non-negative values in `0..2^64-1`; use a convention like `BigInteger` or two 32-bit words. **Changing Java types never changes the wire format.**

Size, count, index, and version fields must have **domain validation** before allocating, slicing, advancing `position`, or dispatching to business logic.

## 7. Fixed-Offset Binary Record Layouts

Suppose a sensor reading consists of:

| Field | Wire Type | Offset | Size |
|---|---|---:|---:|
| `sensorId` | Signed int32 | 0 | 4 bytes |
| `timestampMs` | Signed int64 | 4 | 8 bytes |
| `temperature` | IEEE-754 float32 | 12 | 4 bytes |
| **Total** |  |  | **16 bytes** |

An array of `N` records theoretically takes `16 × N` bytes if the format inserts no padding. `ByteBuffer` does not automatically insert alignment padding for `putInt`/`putLong`/`putFloat`; **alignment and layout must be stated explicitly in the contract**.

```text
Record 0: [sensorId 4][timestamp 8][temperature 4]
Record 1: [sensorId 4][timestamp 8][temperature 4]
Record 2: [sensorId 4][timestamp 8][temperature 4]

Offset of record i = i * 16
```

### Encoding and Decoding by Absolute Offset

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class ReadingLayout {
  private ReadingLayout() {}

  public record Reading(int sensorId, long timestampMs, float temperature) {}
  public static final int STRIDE = 16;

  public static ByteBuffer encodeReadings(Reading[] values) {
    int bytes = Math.multiplyExact(values.length, STRIDE);
    ByteBuffer out = ByteBuffer.allocate(bytes)
                               .order(ByteOrder.LITTLE_ENDIAN);

    for (int i = 0; i < values.length; i++) {
        int base = i * STRIDE;
        Reading r = values[i];
        out.putInt(base, r.sensorId());
        out.putLong(base + 4, r.timestampMs());
        out.putFloat(base + 12, r.temperature());
    }

    // Absolute writes only: explicitly publish bytes written.
    out.position(bytes);
    out.flip();
    return out;
  }

  public static Reading decodeReading(ByteBuffer source, int index) {
    if (index < 0 ||
        (long) index * STRIDE + STRIDE > source.limit()) {
        throw new IndexOutOfBoundsException("Record does not exist");
    }
    // Set endianness at the read site rather than relying on
    // order state from a view created in another module.
    ByteBuffer b = source.duplicate().order(ByteOrder.LITTLE_ENDIAN);
    int base = index * STRIDE;
    return new Reading(
        b.getInt(base),
        b.getLong(base + 4),
        b.getFloat(base + 12)
    );
  }
}
```

**Properties of this code:** absolute access leaves `source.position()` untouched. `Math.multiplyExact` prevents overflow when computing buffer size; the `long` comparison during decode prevents overflow when checking the record's end offset. The example assumes the source buffer starts **record 0 at byte index 0** with `limit` set to the valid data length.

**Limitations to document:** `temperature` is float32; if source values need higher precision, narrowing to float32 alters values. If `Reading[]` contains a null element, encoding throws; the business boundary must specify whether null, `NaN`, or `Infinity` are allowed.

### Row-Wise vs. Column-Wise Access

The layout above is **binary AoS**: each record packs its three fields adjacently. If a kernel scans only `temperature`, consecutive values sit 16 bytes apart. An **SoA** binary layout separating `sensorId[]`, `timestamp[]`, and `temperature[]` makes temperature scans contiguous, yet conversion costs and multi-field reads must be measured.

Crucially, **layout depends on access patterns**. A contiguous `ByteBuffer` does not automatically optimize every loop: stride, alignment, fields read, and working set still govern locality.

## 8. `allocate`, `allocateDirect`, and `wrap`: Where Does the Backing Memory Live?

Three common ways to obtain a buffer:

```java
ByteBuffer heap = ByteBuffer.allocate(1024);
ByteBuffer direct = ByteBuffer.allocateDirect(1024);
byte[] raw = new byte[1024];
ByteBuffer wrapped = ByteBuffer.wrap(raw);
```

| Option | Characteristics | When Suitable |
|---|---|---|
| `allocate(n)` | Allocates a heap byte buffer | Small/medium data, simple lifecycle, direct array access if needed |
| `allocateDirect(n)` | Direct backing storage outside standard Java heap | Certain I/O or native paths may benefit; weigh allocation and deallocation costs |
| `wrap(byte[])` | Creates buffer **sharing existing byte array** | Adapting existing `byte[]` without copying when contracts permit |

### `wrap` Does Not Create an Independent Snapshot

```java
byte[] raw = {1, 2, 3, 4};
ByteBuffer view = ByteBuffer.wrap(raw);

view.put(0, (byte) 9);
System.out.println(raw[0]); // 9.

raw[1] = 8;
System.out.println(view.get(1)); // 8.
```

`ByteBuffer.wrap(raw)` sets `position=0`, `limit=raw.length`, and `capacity=raw.length`. Meanwhile, `wrap(raw, offset, length)` sets **`position=offset, limit=offset+length`**, while `capacity` remains the full array length; it **does not create a zero-based buffer starting at `offset`**. If you want a zero-based view of that slice, explicitly examine `slice()`.

### Direct Buffers Are Not "Always Faster"

`allocateDirect` can avoid extra copies on certain channel/native I/O paths, yet generally carries **higher allocation overhead** and ties memory lifetime to JVM native-resource management. It does **not** make every `getInt` faster than a heap buffer, nor guarantee memory is reclaimed the instant a Java variable leaves scope.

When benchmarking, include **buffer creation/reuse, copying, I/O, footprint, and GC/direct-memory pressure**. A direct buffer pool needs strict ownership contracts, especially when views outlive handlers.

## 9. `slice`, `duplicate`, and `asReadOnlyBuffer`: Shared-Backing Views

These methods create **a new buffer object with an independent cursor**, while sharing underlying physical bytes.

### `slice()`: Remaining Region as a Zero-Based View

```java
ByteBuffer original = ByteBuffer.wrap(
    new byte[] {10, 20, 30, 40, 50}
);
original.position(1);
original.limit(4);

ByteBuffer slice = original.slice();
System.out.println(slice.capacity()); // 3.
System.out.println(slice.position()); // 0.
System.out.println(slice.limit());    // 3.
System.out.println(slice.get(0));     // 20.

slice.put(0, (byte) 99);
System.out.println(original.get(1));  // 99: shared backing data.
System.out.println(original.position()); // Still 1.
```

### `duplicate()`: Same Backing Region, Independent Cursor

```java
ByteBuffer original = ByteBuffer.wrap(new byte[] {1, 2, 3, 4});
original.position(2);
ByteBuffer copyCursor = original.duplicate();

copyCursor.get();                // Reads byte 3, copyCursor position = 3.
System.out.println(original.position()); // Still 2.
copyCursor.put(0, (byte) 9);
System.out.println(original.get(0));      // 9: bytes remain shared.
```

### `asReadOnlyBuffer()`: Blocks Writes **Through That View**, Does Not Freeze the Source

```java
ByteBuffer original = ByteBuffer.wrap(new byte[] {5, 6, 7});
ByteBuffer readOnly = original.asReadOnlyBuffer();
System.out.println(readOnly.isReadOnly()); // true.

original.put(0, (byte) 42);
System.out.println(readOnly.get(0)); // 42: same physical bytes.
// readOnly.put((byte) 1) throws ReadOnlyBufferException.
```

**Common traps:**

- Views **do not copy data**; they can keep a huge backing buffer alive in memory.
- `position`/`limit`/`mark` of views are independent, yet **backing content is shared**.
- A read-only view is not an immutable snapshot if another reference can still write to the source.
- Certain view-creation operations follow **API- and Java-version-specific byte-order rules**; when reading multi-byte fields on a view, **set `order(...)` explicitly** at the point of use rather than assuming it inherited the source's order.
- Never retain a view past the point where the producer calls `clear`/`compact` and reuses the buffer if contracts expect stable data.

## 10. Typed Numeric Views: `asIntBuffer`, `asLongBuffer`, and Position Units

`ByteBuffer` can produce views interpreting bytes as multi-byte elements, such as `asIntBuffer()`. Once created, **the view's index and position units shift from bytes to `int`s**.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.IntBuffer;

ByteBuffer bytes = ByteBuffer.allocate(16)
                             .order(ByteOrder.LITTLE_ENDIAN);
IntBuffer ints = bytes.asIntBuffer();

ints.put(0, 100);
ints.put(1, 200);

System.out.println(bytes.getInt(0)); // 100.
System.out.println(bytes.getInt(4)); // 200.
System.out.println(ints.capacity()); // 4 ints, not 16 ints.
```

An `IntBuffer` uses the **`ByteBuffer`'s byte order at the moment the view was created**. If you later call `bytes.order(...)`, do not assume `ints` changes endianness; create a fresh view with the desired order.

**Note:** `asIntBuffer()` covers the `ByteBuffer`'s **`remaining`** bytes when created, so `position` and `limit` on the source buffer must be set correctly. The view's element capacity is integer division `remaining / 4`:

```java
ByteBuffer b = ByteBuffer.allocate(12);
b.position(2);
b.limit(11);  // remaining = 9 bytes.
IntBuffer numbers = b.order(ByteOrder.BIG_ENDIAN).asIntBuffer();
System.out.println(numbers.capacity()); // 2 ints.
```

Never mix byte offsets and element indexes when switching between `ByteBuffer` and typed views. For unaligned data, access support and performance vary by implementation and architecture; never guess from the API name alone.

## 11. Complete Example: Binary Packet Codec with Explicit Contracts

We define a small protocol:

| Field | Byte Offset | Length | Contract |
|---|---:|---:|---|
| Magic | 0 | 2 | Unsigned 16-bit, value `0xCAFE` |
| Version | 2 | 1 | Unsigned 8-bit, currently supports `1` |
| Flags | 3 | 1 | Unsigned 8-bit |
| Payload length | 4 | 4 | Signed int32, **non-negative**, max 1 MiB |
| Payload | 8 | N | Exactly N bytes |

The header is **8 bytes**, with all multi-byte fields **big-endian**. Length specifies **payload** length excluding the header. We use `byte[]` for payload at the application boundary to provide an independent snapshot, intentionally prioritizing **clear ownership** over absolute zero-copy.

### 11.1. Java 17 Codec (Can Be Placed in `PacketCodec.java`)

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Objects;
import java.util.Optional;

public final class PacketCodec {
    private PacketCodec() {}

    public static final int HEADER_BYTES = 8;
    public static final int MAGIC = 0xCAFE;
    public static final int VERSION = 1;
    public static final int MAX_PAYLOAD = 1024 * 1024;

    // Arrays are mutable at runtime: clone at constructor
    // and accessor boundaries so Packet never leaks mutable buffers.
    public record Packet(int version, int flags, byte[] payload) {
        public Packet {
            payload = Objects.requireNonNull(payload, "payload").clone();
        }

        @Override
        public byte[] payload() {
            return payload.clone();
        }
    }

    public static ByteBuffer encode(Packet packet) {
        Objects.requireNonNull(packet, "packet");
        if (packet.version() != VERSION) {
            throw new IllegalArgumentException("Unsupported version");
        }
        if (packet.flags() < 0 || packet.flags() > 255) {
            throw new IllegalArgumentException("Flags outside uint8");
        }
        byte[] payload = packet.payload();
        if (payload.length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Payload too large");
        }

        ByteBuffer out = ByteBuffer.allocate(
            HEADER_BYTES + payload.length
        ).order(ByteOrder.BIG_ENDIAN);

        out.putShort((short) MAGIC);
        out.put((byte) packet.version());
        out.put((byte) packet.flags());
        out.putInt(payload.length);
        out.put(payload);
        out.flip(); // Ready to send/read.
        return out;
    }

    /**
     * Input must be in READ mode.
     * If less than one full frame is available, returns Optional.empty()
     * and leaves input position unchanged.
     * If a full valid frame is present, consumes exactly one frame.
     */
    public static Optional<Packet> tryDecode(ByteBuffer input) {
        Objects.requireNonNull(input, "input");
        ByteBuffer cursor = input.duplicate()
                                 .order(ByteOrder.BIG_ENDIAN);
        if (cursor.remaining() < HEADER_BYTES) {
            return Optional.empty();
        }

        int magic = Short.toUnsignedInt(cursor.getShort());
        int version = Byte.toUnsignedInt(cursor.get());
        int flags = Byte.toUnsignedInt(cursor.get());
        int length = cursor.getInt();

        if (magic != MAGIC) {
            throw new IllegalArgumentException("Invalid magic");
        }
        if (version != VERSION) {
            throw new IllegalArgumentException("Unsupported version");
        }
        if (length < 0 || length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Invalid payload length");
        }
        if (cursor.remaining() < length) {
            return Optional.empty(); // Incomplete payload.
        }

        byte[] body = new byte[length];
        cursor.get(body);
        // Commit input position ONLY after a complete frame is decoded.
        input.position(cursor.position());
        return Optional.of(new Packet(version, flags, body));
    }
}
```

### Why Is the Codec Split into Two Functions?

- `encode` takes domain data (`version/flags/payload`) and returns a buffer in **read mode**, ready for a channel.
- `tryDecode` takes a `ByteBuffer` in **read mode**, agnostic to whether it came from a socket, file, or unit test.
- `cursor = input.duplicate()` allows **speculative parsing without altering `input`'s position** when a frame is incomplete.
- `order(BIG_ENDIAN)` is set explicitly inside encode/decode instead of relying on caller state.
- `length` is validated **before allocating** the payload array.
- `input.position(cursor.position())` executes only after the entire frame succeeds.
- Internal buffers and sensitive ownership do not leak into business logic: `Packet` clones the array at constructor and accessor boundaries.

**Note on copying:** `tryDecode` allocates `body`, `Packet`'s constructor clones it for ownership safety, and `encode` clones via `packet.payload()`. This is an intentional cost for a safe contract. When profiling identifies copying as a bottleneck, you can design an API taking a lifetime-bounded view or transferring ownership without copying—never remove copies silently while keeping the same immutability promises.

**Error rule:** when magic, version, or length is invalid, the parser throws an exception and **leaves `input`'s position unchanged** because reads happened on the duplicate. Callers must decide whether to close the connection, quarantine the file, report an error, or execute a specified resynchronization policy; never arbitrarily discard bytes and pretend the stream stayed synchronized.

## 12. Handling Incomplete Reads: Decoding Across Incremental Reads

A single `read` from a socket or channel **never guarantees** returning all 8 header bytes, let alone the full payload. TCP is a byte stream: read boundaries **do not align** with application packet boundaries.

Therefore:

1. Read incoming bytes into the staging buffer in **write mode**.
2. Call `flip()` to switch to read mode.
3. Parse **as many complete frames** as are currently available.
4. If a trailing partial frame remains, **do not consume its leading bytes**.
5. Call `compact()` to preserve trailing partial bytes and make room for more incoming data.

```mermaid
flowchart TD
    A["Receive more bytes into staging (write mode)"] --> B["flip() → read mode"]
    B --> C{"Enough header + payload for one frame?"}
    C -->|"Yes"| D["Decode + consume one frame"]
    D --> C
    C -->|"Not yet"| E["compact() preserves unprocessed bytes"]
    E --> A
    C -->|"Invalid protocol frame"| F["Report error / close stream per policy"]
```

### 12.1. Testing a Packet Split Across Two Reads

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Optional;

var original = new PacketCodec.Packet(
    1, 3, "abc".getBytes(StandardCharsets.UTF_8)
);
ByteBuffer encoded = PacketCodec.encode(original);
byte[] wire = new byte[encoded.remaining()];
encoded.get(wire);

ByteBuffer inbound = ByteBuffer.allocate(wire.length + 4);
inbound.put(wire, 0, 3);  // Only 3 header bytes arrived.
inbound.flip();

int initialPosition = inbound.position();
Optional<PacketCodec.Packet> incomplete =
    PacketCodec.tryDecode(inbound);
if (incomplete.isPresent() ||
    inbound.position() != initialPosition) {
    throw new AssertionError("Incomplete frame was consumed");
}

inbound.compact(); // Preserves the first 3 bytes at [0..3).
inbound.put(wire, 3, wire.length - 3);
inbound.flip();

PacketCodec.Packet parsed = PacketCodec.tryDecode(inbound)
    .orElseThrow(() -> new AssertionError("Missing frame"));
if (parsed.flags() != 3 ||
    !Arrays.equals(parsed.payload(), original.payload()) ||
    inbound.hasRemaining()) {
    throw new AssertionError("Decoded packet mismatch");
}
```

This test uses in-memory bytes without sockets and proves **partial-read preservation** and `compact`/`flip` behavior. You should still test two back-to-back frames in one buffer, empty payloads, max-size payloads, and headers with negative lengths.

### 12.2. Channel Read Loop: Operational Pattern

```java
// Java pseudocode, not a standalone program.
// staging starts in write mode with capacity >= max frame size.
for (;;) {
    int read = channel.read(staging);  // May return partial bytes.
    staging.flip();

    while (true) {
        var next = PacketCodec.tryDecode(staging);
        if (next.isEmpty()) break;
        handlePacket(next.get());
    }

    boolean incomplete = staging.hasRemaining();
    staging.compact();

    if (read == -1) {
        if (incomplete) throw new EOFException("Truncated frame");
        break;
    }
    if (read == 0 && channelIsNonBlocking) {
        // Return to event loop/selector to wait for next readable event.
        break;
    }
}
```

**Preconditions for this pseudocode:** `staging` must have enough capacity for the maximum allowed frame; if the buffer fills while the parser still sees an incomplete frame, reject the frame or resize within a strict cap rather than spinning forever. Never busy-spin when `read == 0` on a non-blocking channel. When a handler throws, ensure cleanup and clear stream-continuation/closure decisions. When EOF arrives after a complete frame, the inner parse loop processes that frame first and then checks for trailing truncated bytes.

This lesson does not build a full event loop with selectors, TLS, cancellation, or timeouts; those belong to the application's I/O architecture.

## 13. Channel Writes Can Also Be Partial

Likewise, a `WritableByteChannel.write(buffer)` call may consume only **a portion** of `remaining()` bytes. Never assume one `write` call transmits the entire frame.

### For Blocking Channels Making Progress

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.WritableByteChannel;

static void writeFullyBlocking(
    WritableByteChannel channel,
    ByteBuffer frame
) throws IOException {
    while (frame.hasRemaining()) {
        int written = channel.write(frame);
        if (written < 0) {
            throw new IOException("Channel closed during write");
        }
        if (written == 0) {
            // Avoid busy-spin; for non-blocking channels,
            // register write readiness and resume later.
            throw new IOException("Write made no progress");
        }
    }
}
```

The channel advances `ByteBuffer.position()` by the number of bytes written, so the next write resumes at the **exact remaining byte**. In non-blocking applications, `write` returning `0` is not necessarily an error: retain the buffer and resume on write readiness (e.g., `Selector.OP_WRITE`) rather than forcing the blocking helper above as a universal solution.

**Never reuse or mutate the backing buffer before the entire frame finishes sending.** If another thread mutates payload bytes while a channel reads the buffer, corrupted data goes on the wire.

## 14. Avoiding Limit, Bounds, and External-Size Bugs

`ByteBuffer` performs bounds checks, yet does not replace application-level validation.

| Situation | Typical Behavior | What to Do |
|---|---|---|
| Relative `getInt()` with fewer than 4 bytes left | `BufferUnderflowException` | Check `remaining() >= 4` before reading |
| Relative `putInt()` when out of space | `BufferOverflowException` | Check capacity/remaining or allocate enough space |
| Absolute `getInt(index)` past `limit` | `IndexOutOfBoundsException` | Validate index and field length |
| Writing through a read-only buffer | `ReadOnlyBufferException` | Enforce valid owner and write path |
| Wrong byte order | Reads a valid-type wrong number **without throwing** | Fix explicit endianness per protocol |
| Negative or huge payload length | Causes allocation errors or unbounded RAM use if unchecked | Validate bounds before allocating or slicing |
| Calling `clear()` with a partial frame left | Unread logical bytes risk being overwritten | Use `compact()` per protocol |
| Calling `flip()` after absolute writes at position 0 | `limit` becomes 0, frame looks empty | Publish logical length via `position(...)` before `flip()` |

### Arithmetic Validation Before Computing Offsets

For counts supplied by external clients, never write:

```java
// Risk of int overflow if count is large:
int bytes = count * recordSize;
```

Replace with explicit bounds:

```java
if (count < 0 || count > MAX_RECORDS) {
    throw new IllegalArgumentException("Invalid record count");
}
int bytes = Math.multiplyExact(count, recordSize);
// Only then check memory budgets and allocate.
```

Similarly, before calling `position(position + length)`, ensure addition cannot overflow and the range stays within `limit`. In zero-copy parsers, a view may have a non-zero physical base offset; interpret all indexes relative to **the active buffer/view**, not blindly the raw backing array.

## 15. `ByteBuffer` and DOP Boundaries: Parse Once, Return Meaningful Data

A maintainable design does not force business functions to know that `flags` sits at offset 3, `length` at offset 4, or that the protocol uses big-endian.

```mermaid
flowchart LR
    A["Socket / file / binary input"] --> B["Validation + ByteBuffer codec"]
    B --> C["Packet / domain DTO"]
    C --> D["Business processing with explicit data"]
    D --> E["Serialize adapter"]
    E --> F["ByteBuffer / channel"]
```

**Benefits of this boundary:**

1. **Centralized contract:** one place owns endianness, field offsets, versioning, and limits.
2. **Processing decoupled from storage:** business logic receives a `Packet` or named-field record rather than cryptic byte offsets.
3. **Reduced hidden mutation:** mutable `ByteBuffer` stays inside the codec/I/O layer; domain objects can use immutable types or snapshots.
4. **Easier testing:** test codecs with fixed byte arrays and business rules with structured data, without opening sockets.
5. **Easier evolution:** changing binary layout or adding versions does not force every consumer to rewrite field offsets.

You do not have to copy at every layer if performance requires otherwise. However, if returning `ByteBuffer.slice()` out of a codec, the contract must specify **who owns the backing memory, when it is valid, and whether reuse is permitted**.

### Explicit Protocol Versioning

A decoder must never interpret a version 2 header using version 1 layout unchecked. When evolving schemas, you can:

- keep a fixed header where `version` selects the matching codec;
- use length-delimited fields or extensions with explicit skip rules;
- define explicit backward/forward compatibility policies;
- add checksums or signatures if threat models or integrity requirements demand them.

**Magic bytes are not security authentication**, and a valid length field does not prove payload contents are domain-valid. Binary framing validation and business validation are **two distinct steps**.

## 16. Mutable Buffers, Aliasing, and Snapshot Lifetimes

In Java, passing a `ByteBuffer` across modules shares **both cursor and backing content** if the same object is passed; `duplicate()` separates cursors without separating content.

Example:

```java
ByteBuffer source = ByteBuffer.wrap(new byte[] {1, 2, 3, 4});
ByteBuffer duplicate = source.duplicate();

duplicate.position(2);
System.out.println(source.position()); // 0: independent cursor.

duplicate.put(0, (byte) 99);
System.out.println(source.get(0)); // 99: shared content.
```

This leads to strict principles:

- Only one owner may **write** to a mutable region at a time, or explicit synchronization is required.
- Readers holding views **must not assume data is immutable** if an owner can still mutate it.
- Producer `clear()` and `compact()` calls can overwrite bytes still visible through old consumer views.
- When a durable snapshot is required, **copy the retained bytes** or transfer ownership cleanly.
- With buffer pools, enforce a strict **return-to-pool rule** only after every consumer finishes; never return a buffer merely because the parse call returned.

### Conditional Zero-Copy Views

A zero-copy codec might return:

```java
// Illustrative snippet when source is in read mode
// with sufficient data, after offset/length validation.
ByteBuffer payloadView = source.slice();
payloadView.limit(payloadLength);
payloadView = payloadView.asReadOnlyBuffer();
```

The view shares backing memory. `asReadOnlyBuffer()` prevents callers from writing through that view, **but does not stop another owner from mutating the source**. True immutability requires exclusive read ownership, reference counting, snapshot copies, or versioning/synchronization protocols. "Zero-copy" only pays off when the entire path avoids copies; if a downstream consumer ends up copying into its own structure anyway, the benefit disappears.

## 17. `ByteBuffer` Across Multiple Threads

Buffers with mutable cursors **are not designed for multiple threads freely mutating `position/limit` concurrently**. Sharing one `ByteBuffer` and invoking relative `get()/put()` from multiple threads corrupts cursors and reads/writes wrong offsets.

Organizational patterns:

| Organization | Advantage | Requirement to Maintain |
|---|---|---|
| Single thread owns I/O buffer | Simple, zero cursor contention | Hand data off to workers via messages/snapshots |
| Dedicated buffer per worker | Clear ownership, easy debugging | Account for copy/transfer cost |
| Multiple views over disjoint write partitions | Enables contiguous batch processing | Shared backing; ensure no writer steps outside its partition |
| Synchronized shared direct/heap backing | Reduces copies in specialized pipelines | Java Memory Model barriers, atomicity, and lifetime rules |
| Application-level immutability | Multiple concurrent readers | Zero hidden write paths into backing storage |

**Absolute `putInt(index)` does not make writes atomic or thread-safe.** Having multiple threads write disjoint byte ranges can work under a clear partitioning protocol, yet still requires safe publication before the next phase reads complete data. For cross-thread sharing, use proper Java concurrency primitives (`java.util.concurrent`, locks, barriers, or `VarHandle` for atomic/memory-ordering semantics); never treat `ByteBuffer.order()` as synchronization.

### Phased Ownership Contract Example

```text
Phase A:
  Thread 0 writes records[0..1000)
  Thread 1 writes records[1000..2000)
  Neither thread writes into the other's range.

Barrier: both writers finish and publish data.

Phase B:
  Readers scan records[0..2000) from the completed snapshot.
```

With `ByteBuffer`, compute **`byteOffset = recordIndex × STRIDE`**, verify fields never overlap across partition boundaries, and keep record/struct alignment consistent at the application level. If ordering or updates have global dependencies, a barrier and separate snapshot may still be required even when write ranges are disjoint.

## 18. Locality, ECS, and Batch Processing: When Does Binary Layout Help?

A core DOD benefit is **choosing representations aligned with how systems actually access data**.

### Reading Full Records

If handlers routinely read `sensorId`, `timestamp`, and `temperature` together, a 16-byte-per-record layout keeps each record's fields adjacent.

### Scanning One Field Across Millions of Records

If a batch only averages `temperature`, an SoA layout with a contiguous float column cuts irrelevant bytes pulled through caches. However, converting AoS → SoA requires an extra pass and buffer, so evaluate how many scans amortize conversion.

### ECS

An ECS can store `Position`/`Velocity` in primitive columns or binary chunks. `MovementSystem` reads only the components it needs without dragging UI strings or metadata along. Still, **chunk offsets are not entity IDs**: adding/removing components or compacting must update `ID → offset` mappings. `ByteBuffer` does not maintain those invariants automatically.

### Batch Processing

Reading and writing thousands of contiguous records amortizes call overhead, I/O syscalls, and object allocations. Conversely, overly large batches increase peak memory and tail latency before outputs emit. Tune batch sizes based on measured latency, throughput, and memory footprint.

### SIMD

`ByteBuffer` is **a contiguous binary representation**, not SIMD execution. Never assume a `getFloat(i * STRIDE)` loop will auto-vectorize. Compiler/JIT behavior, byte order, alignment, stride, branches, dependencies, and data structures determine vectorization feasibility. For pure numeric kernels, `float[]` or specialized vector APIs often fit better than a general binary I/O wrapper.

## 19. Performance Measurement: Heap, Direct, Copying, and Positional Access

There is no universally fastest choice among `byte[]`, `ByteBuffer.allocate`, `allocateDirect`, objects/records, or primitive arrays. Formulate specific hypotheses:

| Question | Appropriate Measurement |
|---|---|
| Heap vs. direct better for I/O? | End-to-end channel read/write including allocation and reuse |
| Relative vs. absolute access faster? | Microbenchmark with identical semantics, layout, and bounds |
| AoS vs. SoA better for single-field queries? | Identical workload scan including conversion costs |
| Is cloning payloads too expensive? | Throughput, GC, retained memory, p95/p99 |
| Does `compact()` copy too much? | Varying frame sizes, chunking, and parsing time |
| Does a buffer pool help? | Allocation rate, direct-memory pressure, and lifetime bugs |
| Does byte order affect speed? | Compare exact target formats without shifting contracts |
| Do multiple workers beat a single thread? | Dispatch, copy, barrier, memory bandwidth, and total time |

**Never draw conclusions from buffer size alone.** Small buffers may fit in cache; large buffers may saturate RAM bandwidth; direct buffers may accelerate specific I/O paths while lagging in compute loops; JIT warms up over time. Always report JDK version, hardware, data characteristics, and methodology.

### End-to-End Cost Formula

For a binary pipeline:

\[
T_{\mathrm{total}} =
T_{\mathrm{read}} +
T_{\mathrm{parse}} +
T_{\mathrm{validate}} +
T_{\mathrm{transform}} +
T_{\mathrm{serialize}} +
T_{\mathrm{write}}.
\]

If switching to a direct `ByteBuffer` lowers `T_read` while inflating `T_transform` or lifecycle overhead, total time may not drop. If `T_parse` is only 5% of a request, doubling parser speed barely moves end-to-end latency. Profile before trading maintainability for layout-coupled code everywhere.

## 20. Testing Codecs: Golden Bytes, Round-Trips, and Boundary Cases

Binary tests must verify against **exact wire bytes**, not just Java object round-trips. If encoder and decoder share the same endian bug, round-trip tests still pass while external packets fail to interoperate.

### 20.1. Golden Bytes for an Empty-Payload Packet

Per Section 11's protocol, `version=1, flags=2, payload=[]` must produce:

```text
CA FE   01   02   00 00 00 00
magic  ver flags length = 0 (big-endian)
```

```java
import java.util.Arrays;
import java.nio.ByteBuffer;

ByteBuffer encoded = PacketCodec.encode(
    new PacketCodec.Packet(1, 2, new byte[0])
);
byte[] actual = new byte[encoded.remaining()];
encoded.get(actual);

byte[] golden = {
    (byte) 0xCA, (byte) 0xFE,
    0x01, 0x02,
    0x00, 0x00, 0x00, 0x00
};
if (!Arrays.equals(actual, golden)) {
    throw new AssertionError("Wire bytes violate protocol");
}
```

### 20.2. Round-Trip Test

```java
import java.util.Arrays;

byte[] payload = {0, 1, (byte) 0xFF, 42};
var packet = new PacketCodec.Packet(1, 255, payload);
var encoded = PacketCodec.encode(packet);
var decoded = PacketCodec.tryDecode(encoded)
    .orElseThrow(() -> new AssertionError("Failed to decode"));

if (decoded.version() != 1 ||
    decoded.flags() != 255 ||
    !Arrays.equals(decoded.payload(), payload)) {
    throw new AssertionError("Round-trip mismatch");
}
```

### 20.3. Boundary Test Matrix

| Case | Verification |
|---|---|
| 0–7 header bytes | Returns incomplete; input position untouched |
| Complete header, partial payload | Returns incomplete; consumes zero bytes |
| Multiple concatenated frames in one buffer | Decodes each frame with exact cursor progression |
| Empty payload | Length 0 accepted if permitted by contract |
| Oversized payload | Rejected before allocating memory |
| Negative length | Rejected; never used as array size |
| Invalid magic | Rejected per policy |
| Unsupported version | Never silently decoded using old schema |
| Flags `0xFF` | Read as unsigned `255`, not `-1` |
| Multi-endian golden bytes | Encodes/decodes matching exact specified endianness |
| Invalid absolute field offset | Catches off-by-one or overlapping field writes |
| `slice/duplicate` | Independent cursors, shared backing content |
| Read-only view | Writes via view rejected; mutable source still visible |
| EOF mid-frame | Reports truncated frame per contract |
| Non-blocking `read/write` returning `0` | No busy-spin or lost data |
| Buffer pool reuse | Never overwrites data still held by active consumers |

Where high reliability is required, add **fuzz testing** with random binary inputs, bounded memory/CPU budgets, and crash-recovery checks. Never rely solely on happy-path round-trips; malformed inputs expose validation and buffer-lifecycle bugs.

## 21. Common Misconceptions

**"`capacity` is the number of valid bytes."** No. It is the maximum capacity of the buffer; valid data spans `position` to `limit` per application contract.

**"`flip()` clears the buffer."** No. It switches from write mode to read mode by adjusting `position` and `limit`; it erases nothing.

**"`clear()` wipes all bytes."** No. It resets cursors and marks space overwritable; never use it to erase secrets.

**"Absolute `putInt(0, x)` advances `position`."** No. It leaves `position` unchanged; publish logical length explicitly before `flip()`.

**"Protocol byte order can just follow the CPU."** No. Protocols and file formats must specify endianness; native order destroys cross-platform compatibility.

**"Java `get()` returns an unsigned byte."** No. Use `Byte.toUnsignedInt` or appropriate bitmasks.

**"`ByteBuffer.wrap(array)` makes a copy."** No. It shares the underlying array.

**"`slice/duplicate/asReadOnlyBuffer` create independent data."** No. They share backing content; a read-only view does not make the backing source immutable.

**"`allocateDirect` is guaranteed faster than `allocate`."** No. Direct buffers carry overhead and help only on specific I/O or native paths; measure first.

**"One `channel.read` always returns a complete packet."** No. Framing, partial-read handling, and `compact()` are required.

**"One `channel.write` always sends the whole frame."** No. Handle partial writes and preserve the buffer until sending finishes.

**"`ByteBuffer` makes concurrent memory access thread-safe."** No. Mutable cursors and backing memory still require ownership and synchronization.

**"Contiguous binary layout guarantees automatic SIMD."** No. Types, stride, JIT, and CPU ISA determine vectorization.

**"Passing round-trip tests proves the protocol is right."** No. Encoder and decoder can share identical bugs; verify against independent golden bytes.

## 22. Practice Scenarios

### Scenario A — Forgotten `flip`

A function writes 12 bytes via `put` and passes the `ByteBuffer` to `FileChannel.write` without calling `flip()`. What happens?

> **Hint:** `position` is at 12 and `limit` still equals `capacity`; the channel reads starting at byte 12 rather than the header. Switch to read mode with `flip()` before sending.

### Scenario B — Misreading a Little-Endian File

A file contains `04 03 02 01` for a uint32 field specified as little-endian. The decoder uses the default big-endian and returns the wrong number. How do you fix it?

> **Hint:** Create a view/decoder with `order(ByteOrder.LITTLE_ENDIAN)` before calling `getInt`; for unsigned values, convert via `Integer.toUnsignedLong`. Verify with golden bytes.

### Scenario C — Parsing a 1 MiB Packet

The header declares a 1,000,000-byte payload, yet the first read delivered only 16 bytes. Should you immediately call `get(new byte[1_000_000])`?

> **Hint:** No. Validate limits and check `remaining()`; if insufficient, return incomplete and wait for more bytes. Allocate the payload only once enough bytes arrive, or use a bounded streaming parser.

### Scenario D — Absolute Writes Then `flip`

Code runs `putInt(0, 123)` and `putInt(4, 456)` on an 8-byte buffer, calls `flip()`, and sees `limit == 0`. Why?

> **Hint:** Absolute puts do not advance `position`. Explicitly set `position(8)` before `flip()`, or use relative puts from the start.

### Scenario E — View Data Unexpectedly Mutates

A parser passes `payloadView = source.slice()` to an async handler, then calls `compact()` and reads the next frame into the same buffer. The consumer sees corrupted payloads. What went wrong?

> **Hint:** The view shares backing memory; the producer overwrote it before the consumer finished. Copy payloads, transfer buffer ownership, or use lifetime/reference-counting protocols.

### Scenario F — Converting AoS to SoA in Batch Processing

One million sensor records use the 16-byte layout from Section 7. A kernel only sums temperatures. Should you convert to a `float[]` column?

> **Hint:** It is a strong candidate to measure because temperature scans become contiguous. However, conversion takes a pass and extra buffer; if scanned only once, direct scanning may be enough. Benchmark end-to-end on real data.

### Scenario G — Two Threads Sharing One `ByteBuffer`

Two threads call relative `putInt` on the same `ByteBuffer`. Each thinks it is writing a logically separate range, yet data occasionally corrupts. Why?

> **Hint:** `position` is shared mutable state; concurrent calls interleave and shift cursors. Assign disjoint owners/ranges, use `duplicate()` for independent cursors if backing rules allow, and add proper synchronization/barriers.

### Scenario H — Direct Buffers Are Not Automatically Better

Benchmarks show `allocateDirect` runs slower per small request than heap buffers; the team still wants direct buffers everywhere because "off-heap is always faster." What should you do?

> **Hint:** Measure each stage: allocation, channel I/O, copying, parsing, GC, and tail latency. Pooling direct buffers may pay off on heavy I/O paths, but is unnecessary for tiny messages.

### Scenario I — Matching Endian Bugs Still Pass Round-Trips

The encoder writes little-endian despite a big-endian protocol spec; the decoder also reads little-endian, so round-trip tests pass. How do you catch this?

> **Hint:** Test with golden bytes defined independently of the implementation. Specifically verify `0x01020304` encodes as `01 02 03 04` in big-endian.

## 23. Checklist for Designing Safe, Optimizable `ByteBuffer` Code

1. **Specify the binary schema:** magic, version, endianness, field offsets, widths, and signed/unsigned types.
2. **Enforce resource limits:** max frame size, record counts, memory budgets, and timeouts.
3. **Choose memory backing:** `byte[]`, heap buffer, direct buffer, objects, or typed primitive arrays per workload.
4. **Keep cursor states clear:** where writes happen, where `flip` runs, where reads happen, and where `compact` runs.
5. **Separate relative and absolute access:** byte offsets and current cursor position are distinct.
6. **Set byte order explicitly:** especially after creating views or receiving buffers from other modules.
7. **Check unsigned values and overflow:** length fields, flags, counts, and offset arithmetic.
8. **Parse transactionally:** never consume partial-frame headers before a complete frame arrives.
9. **Handle partial I/O:** read and write loops must handle arbitrary byte counts and EOF.
10. **Respect view lifetimes:** `wrap/slice/duplicate` alias backing data.
11. **Define ownership:** who may write, who reads, and when buffers may be reused.
12. **Isolate codecs from domain logic:** return named-field structures; never leak raw offsets across the codebase.
13. **Design versioning:** reject or handle unsupported versions per explicit policy.
14. **Test golden bytes:** never rely exclusively on round-trips.
15. **Test boundaries and fuzz:** truncated frames, negative/oversized lengths, bad magic, and back-to-back frames.
16. **Benchmark end-to-end:** allocation, copies, parsing, writes, GC, direct memory, and p95/p99.
17. **Isolate optimized paths:** use specialized layouts only at measured hotspots.
18. **Ensure concurrency correctness:** never mix cursors, backing memory, or snapshots across uncoordinated owners.

## Conclusion

**`ByteBuffer` is a tool for representing and manipulating byte-level binary data**, with clear contracts covering `capacity`, `position`, `limit`, `mark`, byte order, and access bounds. Proper use of `flip`/`compact` handles streaming partial reads; separating relative from absolute access prevents cursor drift; explicit big-endian/little-endian ensures cross-platform interoperability; and validating lengths, offsets, versions, and signed/unsigned types prevents critical binary parser bugs.

In DOP, isolate `ByteBuffer` at **data boundaries**, pass explicitly contracted structures inward/outward, and control mutation, aliasing, and lifetimes. In DOD, contiguous layouts, SoA, ECS, or batching can optimize hot access paths when measurements justify them—yet **neither `ByteBuffer`, direct memory, nor zero-copy automatically makes an application faster or safer**. Good design ensures **bytes are decoded accurately, incomplete data is never treated as complete, and optimization costs are proven on real workloads**.
