# Checking Against limit Instead of Looking Only at capacity

> **Chapter:** Index Checks and Buffers  
> **Scope:** Understand how `ByteBuffer` manages `position`, `limit`, and `capacity`; determine correct bounds for relative and absolute read/write operations. Content focuses on the buffer lifecycle, sub-regions, and channel I/O using current NIO APIs.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `position`, `limit`, and `capacity`.
2. Apply the invariant `0 <= position <= limit <= capacity`.
3. Explain why absolute access must be checked against `limit`, not just `capacity`.
4. Distinguish exceptions thrown by relative and absolute read/write operations.
5. Use `flip()`, `clear()`, `rewind()`, and `compact()` properly.
6. Understand the bounds of `slice()`, `duplicate()`, and array-wrapped buffers.
7. Handle buffers properly when reading/writing through a `Channel`.

## 1. Three State Indices of a Buffer

`ByteBuffer` inherits its state model from `Buffer`. Each buffer has three critical values:

- `capacity`: total number of elements the buffer can hold; immutable after creation.
- `limit`: first position outside the region currently readable or writable.
- `position`: position of the next element to be read or written by a relative operation.

The invariant always holds:

\[
0 \le position \le limit \le capacity
\]

For example, a buffer with `capacity = 8`, `limit = 5`, `position = 2`:

| Index region | Meaning |
| --- | --- |
| 0 to 1 | Already before `position` |
| 2 to 4 | Remaining region readable/writable by relative operations |
| 5 to 7 | Past `limit`, not part of the current accessible region |

`capacity` describes maximum storage. `limit` describes the active boundary. `position` describes the next relative operation point.

## 2. Why Must You Check Against limit?

A common mistake is checking only that an index is less than `capacity`. That is insufficient. For `Buffer` access operations, `limit` is the active upper bound.

Example:

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.put(new byte[] {10, 20, 30, 40, 50});

System.out.println(buffer.position()); // 5
System.out.println(buffer.limit());    // 8
System.out.println(buffer.capacity()); // 8

buffer.flip();

System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 5
System.out.println(buffer.capacity()); // 8

System.out.println(buffer.get(4));     // 50
// buffer.get(5) throws IndexOutOfBoundsException
```

After `flip()`, the buffer switches to reading the data just written. Although `capacity` is still 8, only indices 0 through 4 lie before `limit` and are accessible. Index 5 is less than `capacity` yet equals `limit`, making it invalid.

Condition for an absolute index:

\[
0 \le index < limit
\]

Do not use `index < capacity` to assume a `get(index)` or `put(index, value)` operation is valid.

## 3. Relative and Absolute Operations

`ByteBuffer` provides two groups of read/write operations.

| Group | Examples | Which bound applies? | Changes position? |
| --- | --- | --- | --- |
| Relative | `get()`, `put(byte)` | `remaining()` must be sufficient | Yes |
| Absolute | `get(index)`, `put(index, byte)` | `0 <= index < limit` | No |

### Relative Read

`get()` reads at `position`, then increments `position` by one:

```java
ByteBuffer buffer = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40}
);

byte first = buffer.get();
byte second = buffer.get();

System.out.println(first);             // 10
System.out.println(second);            // 20
System.out.println(buffer.position()); // 2
```

Relative operations take no index. They require at least one element in `[position, limit)`. If none remain, `get()` throws `BufferUnderflowException`.

### Absolute Read

`get(index)` reads at the specified index and keeps `position` unchanged:

```java
ByteBuffer buffer = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40}
);

byte value = buffer.get(2);

System.out.println(value);             // 30
System.out.println(buffer.position()); // 0
```

The index must be strictly less than `limit`, even when the buffer has a capacity larger than `limit`. A negative index or an index equal to or past `limit` throws `IndexOutOfBoundsException`.

### Relative and Absolute Write

The same rules apply to `put`:

```java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.limit(4);

buffer.put((byte) 11);          // Writes at position 0, position becomes 1
buffer.put(3, (byte) 44);       // Writes at index 3, position stays 1

System.out.println(buffer.position()); // 1

// Index 4 is less than capacity 8 yet equals limit, so it is invalid:
// buffer.put(4, (byte) 55);
```

Relative `put()` throws `BufferOverflowException` if no space remains before `limit`. Absolute `put(index, value)` throws `IndexOutOfBoundsException` if `index` is not within `[0, limit)`. If the buffer is read-only, write operations can also throw `ReadOnlyBufferException`.

## 4. remaining and hasRemaining

The number of elements left in the active region is:

\[
remaining = limit - position
\]

`hasRemaining()` returns `true` when `position < limit`.

```java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.put(new byte[] {1, 2, 3});
buffer.flip();

while (buffer.hasRemaining()) {
    System.out.println(buffer.get());
}
```

The loop reads only the available data region. It automatically stops when `position` reaches `limit`, even if the buffer has more capacity behind it.

For batch operations, check remaining elements before reading/writing:

```java
int bytesNeeded = 4;

if (buffer.remaining() >= bytesNeeded) {
    // Enough bytes exist before limit for this operation.
}
```

Do not use `capacity - position` in place of `remaining()`. That expression includes the region after `limit`, which is not part of the active access region.

## 5. Four Important State-Transition Operations

`flip()`, `clear()`, `rewind()`, and `compact()` are commonly used in the buffer read/write lifecycle.

| Method | Position after call | Limit after call | Purpose |
| --- | ---: | ---: | --- |
| `flip()` | 0 | old position | Switch from writing to reading what was just written |
| `clear()` | 0 | capacity | Prepare to overwrite the entire region |
| `rewind()` | 0 | unchanged | Re-read from the beginning of the current region |
| `compact()` | remaining byte count | capacity | Keep unread bytes and open space for further writing |

### flip(): Written Data Becomes Data to Read

```java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.put(new byte[] {10, 20, 30});

// Before flip: position=3, limit=8, capacity=8
buffer.flip();
// After flip: position=0, limit=3, capacity=8
```

`flip()` sets `limit` to the old `position` and resets `position` to 0. Thus the readable region matches the exact number of elements just written.

### clear(): Reopen Entire Capacity for Writing

```java
buffer.clear();
// position=0, limit=capacity
```

`clear()` does not erase old bytes. It only updates state so the full capacity region can be written again. Old content remains in memory and should not be treated as valid new data.

### rewind(): Re-read from the Start Without Expanding Limit

```java
buffer.rewind();
// position=0, limit unchanged
```

Use `rewind()` when you want to re-read the same data region. If `limit` is 3, `rewind()` keeps `limit` at 3; it does not make bytes beyond `limit` accessible.

### compact(): Keep Remaining Data for Further Writing

```java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.put(new byte[] {10, 20, 30, 40, 50});
buffer.flip();

buffer.get(); // Reads 10
buffer.get(); // Reads 20

buffer.compact();
// The three remaining bytes are moved to the start of the buffer.
// position=3, limit=8, capacity=8
```

After `compact()`, unread bytes sit at the beginning of the buffer; `position` is placed right after them so the application can write subsequent new data. When ready to read the entire accumulated region, call `flip()` again.

## 6. Buffer State When Reading/Writing Through a Channel

A `Channel` reads data into a buffer from `position` to `limit`. It does not write past `limit` merely because `capacity` has room.

Example reading from `ReadableByteChannel`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ReadableByteChannel;

static int readOnce(ReadableByteChannel channel, ByteBuffer buffer)
        throws IOException {
    buffer.clear();
    int bytesRead = channel.read(buffer);
    buffer.flip();
    return bytesRead;
}
```

After `channel.read(buffer)` writes bytes into the buffer, `position` advances by the number of bytes read. Call `flip()` to set `limit` at that point and reset `position` to 0 before the application reads the data.

With non-blocking channels or loop reads, handle `0` and `-1` return values according to the channel contract. `-1` indicates EOF; do not continue processing the buffer as if new data arrived.

### Writing a Buffer to WritableByteChannel

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.WritableByteChannel;

static void writeFully(WritableByteChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
```

A channel may write fewer bytes than remain. Looping on `hasRemaining()` ensures progress continues until `[position, limit)` is fully written when the write can make progress, such as on a blocking channel. With a non-blocking channel, do not use this busy-wait loop: write only when the channel is ready, keep the buffer if bytes still remain, and register interest in future write readiness.

## 7. Slice and Duplicate Have Independent State

`slice()` and `duplicate()` create new buffers with `position`/`limit` state independent of the original buffer, while sharing underlying content memory.

| Method | New buffer's capacity | Initial position | Initial limit | Content |
| --- | --- | ---: | ---: | --- |
| `slice()` | Remaining element count of original buffer | 0 | New capacity | Shares remaining region |
| `duplicate()` | Equal to original buffer's capacity | Equal to original position | Equal to original limit | Shares content |

Example:

```java
ByteBuffer original = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40, 50}
);
original.position(1);
original.limit(4);

ByteBuffer slice = original.slice();

System.out.println(slice.position()); // 0
System.out.println(slice.limit());    // 3
System.out.println(slice.capacity()); // 3
System.out.println(slice.get(0));     // 20
```

`slice` has index 0 mapped to position 1 of the original buffer. Absolute indices on `slice` must be less than `slice`'s `limit`, not the original buffer's `capacity` or `limit`.

### Using slice to Constrain a Data Region

```java
ByteBuffer original = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40, 50}
);
original.position(1);
original.limit(4);

ByteBuffer region = original.slice();
region.put(0, (byte) 99);

System.out.println(original.get(1)); // 99: content is shared
System.out.println(region.position()); // 0: region's position is independent
```

Writing through a slice updates the shared memory content without altering the original buffer's position.

### duplicate Keeps the Same Bounds with Independent State

```java
ByteBuffer original = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40}
);
original.position(1);
original.limit(3);

ByteBuffer copyOfState = original.duplicate();
copyOfState.get();

System.out.println(original.position());    // 1
System.out.println(copyOfState.position()); // 2
```

The name `duplicate()` does not mean copying bytes into new memory. Both buffers share content while having separate `position`, `limit`, and `mark`.

## 8. ByteBuffer.wrap with offset and length

`ByteBuffer.wrap(array, offset, length)` creates a buffer with `capacity` equal to the full array length, `position` equal to `offset`, and `limit` equal to `offset + length`.

```java
byte[] bytes = {10, 20, 30, 40, 50, 60};
ByteBuffer wrapped = ByteBuffer.wrap(bytes, 2, 3);

System.out.println(wrapped.position()); // 2
System.out.println(wrapped.limit());    // 5
System.out.println(wrapped.capacity()); // 6
```

Note carefully: the initial `position` is 2, yet absolute operations still index in the buffer's full coordinate system and only check `index < limit`. Thus `get(1)` can still access the byte at array position 1, even though it lies before the initial position.

If you want to create a sub-buffer whose index starts at 0 and sees only `[offset, offset + length)`, set `position`/`limit` and call `slice()`:

```java
byte[] bytes = {10, 20, 30, 40, 50, 60};

ByteBuffer region = ByteBuffer.wrap(bytes);
region.position(2);
region.limit(5);

ByteBuffer isolatedView = region.slice();

System.out.println(isolatedView.position()); // 0
System.out.println(isolatedView.limit());    // 3
System.out.println(isolatedView.capacity()); // 3
System.out.println(isolatedView.get(0));     // 30
```

`isolatedView` restricts access to the selected region, even though content is still shared with the original array.

## 9. Read-Only Buffers and Access Limits

`asReadOnlyBuffer()` creates a read-only view. Index bounds still depend on `limit`, and all write operations are rejected:

```java
ByteBuffer writable = ByteBuffer.wrap(
        new byte[] {10, 20, 30}
);
ByteBuffer readOnly = writable.asReadOnlyBuffer();

System.out.println(readOnly.get(2)); // 30
// readOnly.put(1, (byte) 99);       // ReadOnlyBufferException
```

`ReadOnlyBufferException` is checked independently of bounds checks. An index within `limit` does not make a write valid if the buffer is read-only.

## 10. Choosing the Right Exception per Operation

| Operation | Violation condition | Common exception |
| --- | --- | --- |
| Relative `get()` | `remaining() == 0` | `BufferUnderflowException` |
| Absolute `get(index)` | Negative index or `index >= limit` | `IndexOutOfBoundsException` |
| Relative `put(byte)` | `remaining() == 0` | `BufferOverflowException` |
| Absolute `put(index, byte)` | Negative index or `index >= limit` | `IndexOutOfBoundsException` |
| Writing to a read-only buffer | Buffer does not permit writes | `ReadOnlyBufferException` |
| Setting invalid position/limit invariant | Value outside valid range | `IllegalArgumentException` |

Do not catch a broad exception and swallow all errors. Handle errors according to the operation's contract and determine whether the buffer is in read, write, or read-only mode.

## 11. Checklist Before Accessing a Buffer

| Question | How to verify |
| --- | --- |
| Is the index negative? | Index must be 0 or greater |
| Is the index less than limit? | Check `index < buffer.limit()` |
| Does a relative operation have elements left? | Use `hasRemaining()` or `remaining()` |
| Are we reading or writing? | Check state conventions and positions before operating |
| Was `flip()` or `compact()` just called? | Inspect `position`/`limit` after state transitions |
| Is a `slice` being used? | Use the slice's `limit`, not the original `limit` |
| Is it a read-only buffer? | Check how the buffer was obtained before writing |
| Working with a channel? | Read/write within `[position, limit)` |
| Need to preserve old data? | Use `compact()` instead of `clear()` |
| Tempted to use capacity as access bound? | Use `capacity` only for total capacity; use `limit` to validate indices |

## 12. Practice Exercises

### Exercise 1 — Capacity Larger Than Limit

Create a buffer with capacity 10, write 4 bytes, and call `flip()`. Determine `position`, `limit`, and `capacity`. Try `get(3)` and `get(4)`, and explain the results.

### Exercise 2 — Relative and Absolute

Read one byte with `get()`, then read index 3 with `get(3)`. Record `position` after each operation and explain why only the relative operation advances `position`.

### Exercise 3 — Writing Against Limit

Create a buffer of capacity 8 and set `limit` to 3. Try `put(2, value)` and `put(3, value)`. Why is index 3 invalid even though it is less than capacity?

### Exercise 4 — Buffer Lifecycle

Write data, call `flip()`, read part of it, call `compact()`, write more, and `flip()` again. Track `position`, `limit`, and `capacity` after every step.

### Exercise 5 — Slice

Create an original buffer, select a region using `position`/`limit`, and call `slice()`. Demonstrate that the slice starts at index 0, has its own limit, and shares content.

### Exercise 6 — Channel

Read data from a `ReadableByteChannel` into a buffer. Call `flip()` before reading bytes; after processing, choose `clear()` or `compact()` depending on whether unprocessed bytes must be kept.

## Official Documentation

- [Java SE 16 — Buffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/Buffer.html) — invariants, position, limit, capacity, and state-transition operations.
- [Java SE 16 — ByteBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html) — relative/absolute read/write, slice, duplicate, and read-only views.
- [Java SE 16 — ByteBuffer.wrap](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html#wrap(byte%5B%5D,int,int)) — position/limit/capacity state when wrapping an array region.
- [Java SE 25 — Buffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/Buffer.html) — confirms the buffer model remains supported in modern JDKs.
- [Java SE 25 — ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html) — current NIO API.

**Rule of practice:** `capacity` is maximum storage, `limit` is the active access bound, and `position` is the next relative operation location. Always check indices against `limit`, use `remaining()` for relative operations, and transition buffer state properly across the read/write cycle.
