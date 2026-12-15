# `ByteBuffer.put(index, src, offset, length)` Added in Java 16

Java 16 added the `ByteBuffer.put(int index, ByteBuffer src, int offset, int length)` overload to copy a region of bytes from a source buffer into a specified position of a destination buffer. This is an *absolute bulk put* operation: both the write position in the destination buffer and the read position in the source buffer are passed explicitly, so the method does not alter the `position` of either buffer.

This API is useful when handling packets, headers, frames, or structured data regions where a slice of bytes must be copied while preserving the current read/write state of both buffers. Keep in mind that `index` and `offset` are absolute indices measured from the start of each buffer and valid ranges are bounded by `limit()`, not `capacity()` or `remaining()`.

## 1. Signature and Parameter Meanings

```java
public ByteBuffer put(int index, ByteBuffer src, int offset, int length)
```

| Parameter | Meaning |
| --- | --- |
| `index` | Index of the first byte to be written in the destination buffer (`this`). |
| `src` | Source buffer providing bytes. Must not be the destination buffer itself. |
| `offset` | Index of the first byte to be read in the source buffer. |
| `length` | Number of bytes to copy. |

For example, the call:

```java
destination.put(2, source, 4, 3);
```

reads three bytes at indices `4`, `5`, and `6` of `source`, and writes them into indices `2`, `3`, and `4` of `destination`.

The method returns the destination buffer itself, enabling method chaining if needed. It does not allocate an intermediate `byte[]` in application code and may be optimized by the implementation more effectively than a byte-by-byte copy loop. However, the API does not guarantee zero-copy; data is still copied from the source region to the destination region.

## 2. Basic Example: Copying a Byte Slice Without Changing Positions

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

class AbsoluteBulkPutExample {
    public static void main(String[] args) {
        ByteBuffer source = ByteBuffer.wrap(
            "ABCDEF".getBytes(StandardCharsets.US_ASCII)
        );
        source.position(4);

        ByteBuffer destination = ByteBuffer.allocate(8);
        destination.position(6);

        destination.put(1, source, 1, 3);

        System.out.println((char) destination.get(1)); // B
        System.out.println((char) destination.get(2)); // C
        System.out.println((char) destination.get(3)); // D
        System.out.println(source.position());         // 4
        System.out.println(destination.position());    // 6
    }
}
```

The call copies bytes at indices `1` through `3` of `source`—corresponding to `B`, `C`, `D`—into indices `1` through `3` of `destination`. Even though `source.position()` is `4` and `destination.position()` is `6`, neither value participates in determining the copy region and neither changes after the call.

This is very helpful when one component manages `position` for sequential reading or writing while a secondary operation needs to update a fixed region elsewhere in the buffer.

## 3. `offset` Is Not `source.position()` and `index` Is Not `destination.position()`

This is the most important difference of the new overload. The `index` and `offset` parameters are absolute indices:

- `offset` is measured from index `0` of the source buffer, not from `source.position()`.
- `index` is measured from index `0` of the destination buffer, not from `destination.position()`.
- Copying does not advance the position of either source or destination.

In the previous example, `source.position()` was `4`, but the passed `offset` was `1`. Thus the first byte read was `source.get(1)`, which is `B`, rather than the byte at the current position `E`.

If you want to copy data starting from the source's current position, pass that position explicitly as `offset`:

```java
import java.nio.ByteBuffer;

int sourceOffset = source.position();
int count = source.remaining();
int destinationIndex = 0;

destination.put(destinationIndex, source, sourceOffset, count);
```

This snippet copies the currently remaining region of `source` to the start of the destination buffer while leaving both buffers' positions unchanged. If you need to consume the source in the usual sequential way, use the relative `destination.put(source)` overload instead of the absolute one.

Because destination's position does not advance, do not call `flip()` assuming it will automatically detect the region written by absolute put. For instance, if a buffer has position `0` and you write at index `5`, calling `flip()` immediately afterward sets limit to `0`; the byte region at index `5` cannot be read via relative operations. Set the read region explicitly:

```java
import java.nio.ByteBuffer;

ByteBuffer view = destination.duplicate();
view.position(destinationIndex);
view.limit(destinationIndex + length);

while (view.hasRemaining()) {
    byte value = view.get();
    // Process byte
}
```

`duplicate()` provides an independent position and limit while sharing content with `destination`. Thus, iterating `view` does not modify the original buffer's position.

## 4. Ranges Are Checked Against limit, Not capacity

A `ByteBuffer` has three state properties:

| Property | Meaning |
| --- | --- |
| `capacity` | Maximum number of bytes the buffer can hold; immutable after creation. |
| `limit` | Boundary index that read/write operations must not exceed. |
| `position` | Index where the next relative operation will read or write. |

With `put(index, src, offset, length)`, both regions must lie within their active limits:

```text
Source buffer:      [0 ........ offset ........ offset + length ........ limit]
                                      |<--- length --->|

Destination buffer: [0 ........ index .......... index + length ........ limit]
                                      |<--- length --->|
```

Practical conditions:

- `index` and `length` must define a region within `[0, destination.limit())`.
- `offset` and `length` must define a region within `[0, source.limit())`.
- `length` must not be negative.
- Do not rely solely on `capacity()`: a buffer may have been constrained by a `limit()` smaller than its capacity.

For example, a buffer with capacity 16 but limit 8 only allows a write region ending at or before index 8. Writing at index 10 is still invalid even though the underlying buffer memory has enough capacity.

```java
import java.nio.ByteBuffer;

ByteBuffer destination = ByteBuffer.allocate(16);
destination.limit(8);

ByteBuffer source = ByteBuffer.wrap(new byte[] { 1, 2, 3, 4 });

destination.put(5, source, 0, 3); // Valid: destination region [5, 8)
// destination.put(6, source, 0, 3); // IndexOutOfBoundsException: [6, 9) exceeds limit 8
```

## 5. How the Absolute Method Differs from Relative `put(ByteBuffer src)`

The two overloads serve different state-management models:

```java
destination.put(source);
```

Relative `put(source)` copies the remaining bytes from `source.position()` to `source.limit()` into the current position of `destination`. On success, the positions of both buffers increase by the number of bytes copied.

Conversely:

```java
destination.put(destinationIndex, source, sourceOffset, length);
```

The absolute overload copies the exact specified region, independent of current positions and leaving both buffers' positions unchanged.

| Criterion | `put(ByteBuffer src)` | `put(index, src, offset, length)` |
| --- | --- | --- |
| Source region determination | From `src.position()` to `src.limit()` | From `offset` with length `length` |
| Destination region determination | Starting at `this.position()` | Starting at `index` |
| Changes source position | Yes, advances by bytes read | No |
| Changes destination position | Yes, advances by bytes written | No |
| Use when | Consuming data sequentially | Copying a fixed region while preserving buffer state |

Choose the overload matching the semantics of your operation. Do not replace `put(source)` with the absolute overload if code relies on positions advancing to track consumed data.

## 6. Application: Inserting a Payload into a Fixed Packet Region

Suppose a destination buffer reserves the first eight bytes for a header and the payload starts at offset 8. A source buffer holds multiple fields, yet the current packet only needs to copy a sub-region:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

class PacketBuilder {
    static ByteBuffer build(ByteBuffer payloadSource, int payloadOffset, int payloadLength) {
        int headerLength = 8;
        ByteBuffer packet = ByteBuffer.allocate(headerLength + payloadLength);

        packet.put(0, (byte) 0x50); // Magic byte
        packet.put(1, (byte) 0x01); // Version
        packet.put(2, (byte) (payloadLength >>> 8));
        packet.put(3, (byte) payloadLength);

        packet.put(headerLength, payloadSource, payloadOffset, payloadLength);

        return packet;
    }

    public static void main(String[] args) {
        ByteBuffer source = ByteBuffer.wrap(
            "prefix:HELLO:suffix".getBytes(StandardCharsets.US_ASCII)
        );

        ByteBuffer packet = build(source, 7, 5);

        System.out.println((char) packet.get(8));  // H
        System.out.println((char) packet.get(12)); // O
        System.out.println(source.position());     // 0
    }
}
```

`PacketBuilder` writes the header with single-byte absolute puts and inserts the payload using absolute bulk put. The position of `payloadSource` remains untouched so the caller can keep reading or use the buffer for another operation. This example only illustrates byte layout; a real protocol must fully define header size, byte order, length checks, and data validation rules.

## 7. Exceptions to Handle

The method validates source and destination regions before copying. Key errors:

| Exception | Condition |
| --- | --- |
| `IndexOutOfBoundsException` | `index`, `offset`, or `length` is negative; or the source/destination region exceeds `limit()`. |
| `ReadOnlyBufferException` | Destination buffer is read-only. A read-only source buffer can still be read normally. |
| `IllegalArgumentException` | `src` is the exact same object as the destination buffer (`src == this`). |

Example checking a read-only destination buffer:

```java
import java.nio.ByteBuffer;
import java.nio.ReadOnlyBufferException;

ByteBuffer source = ByteBuffer.wrap(new byte[] { 10, 20, 30 });
ByteBuffer destination = ByteBuffer.allocate(8).asReadOnlyBuffer();

try {
    destination.put(0, source, 0, 3);
} catch (ReadOnlyBufferException exception) {
    System.out.println("Destination buffer does not allow writing");
}
```

Do not use exceptions as normal control flow. Validate buffer sizes and state before copying if data comes from untrusted input.

## 8. Checking Length Before Copying

With data coming from networks or files, payload lengths may be invalid. Validate using overflow-safe arithmetic with `limit()` as the boundary:

```java
import java.nio.ByteBuffer;

class BufferCopy {
    static void copyRange(
            ByteBuffer destination,
            int destinationIndex,
            ByteBuffer source,
            int sourceOffset,
            int length) {

        if (length < 0
                || destinationIndex < 0
                || sourceOffset < 0
                || destinationIndex > destination.limit() - length
                || sourceOffset > source.limit() - length) {
            throw new IllegalArgumentException("Invalid copy region");
        }

        destination.put(destinationIndex, source, sourceOffset, length);
    }
}
```

In the example, checking `length < 0` before subtraction prevents negative numbers from skewing boundary conditions. After the check, the API still validates its own invariants, including read-only destination and source being the same object as destination.

If input data can be modified concurrently by another thread, checking before copying does not by itself produce a consistent snapshot. You must synchronize buffer ownership or copy from a protected data region.

## 9. Heap, Direct, Slice, and Duplicate Buffers

This overload works on `ByteBuffer`, so it supports both heap and direct buffers:

```java
import java.nio.ByteBuffer;

ByteBuffer heap = ByteBuffer.allocate(1024);
ByteBuffer direct = ByteBuffer.allocateDirect(1024);

direct.put(0, heap, 0, 128);
```

`allocateDirect()` can be helpful for certain native I/O or workloads looking to reduce intermediate copying overhead, though it is not faster by default in all cases. Benchmark on real workloads; the `put()` API does not guarantee zero-copy.

`slice()` and `duplicate()` create new buffer objects that can share memory with the original buffer. `slice()` has index 0 corresponding to the original buffer's position at creation time; `duplicate()` preserves the same content and initial state while having an independent position and limit.

Because views can share memory, be careful if source and destination regions overlap. The Javadoc specifies the result as equivalent to an absolute byte-by-byte read-and-write loop; therefore do not assume this operation has `memmove()` semantics when memory regions overlap. If a safe snapshot is required, copy the source region into an independent temporary buffer first:

```java
import java.nio.ByteBuffer;

class OverlapSafeCopy {
    static void copyThroughTemporary(
            ByteBuffer destination,
            int destinationIndex,
            ByteBuffer source,
            int sourceOffset,
            int length) {

        if (length < 0
                || destinationIndex < 0
                || sourceOffset < 0
                || destinationIndex > destination.limit() - length
                || sourceOffset > source.limit() - length) {
            throw new IndexOutOfBoundsException("Invalid copy region");
        }

        ByteBuffer sourceView = source.duplicate();
        sourceView.position(sourceOffset);
        sourceView.limit(sourceOffset + length);

        ByteBuffer snapshot = ByteBuffer.allocate(length);
        snapshot.put(sourceView);
        snapshot.flip();

        destination.put(destinationIndex, snapshot, 0, length);
    }
}
```

The temporary buffer ensures source data is captured before writing to the destination region. Validate the range before setting `sourceView`'s position/limit and before writing to `destination`.

## 10. Byte Order Does Not Alter Copied Bytes

`put(index, src, offset, length)` copies bytes verbatim. `ByteOrder.BIG_ENDIAN` or `ByteOrder.LITTLE_ENDIAN` does not reverse bytes during this copy operation. Byte order affects how multi-byte typed read/write operations such as `getInt()`, `putInt()`, and `getLong()` interpret data.

For example, copying four bytes from a source buffer to a destination buffer does not convert byte order:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer source = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN);
source.putInt(0, 0x01020304);

ByteBuffer destination = ByteBuffer.allocate(4).order(ByteOrder.BIG_ENDIAN);
destination.put(0, source, 0, 4);

// Bytes are copied verbatim: 04 03 02 01
```

If a protocol requires a specific byte order, set the appropriate byte order before reading or writing numeric values. Do not expect a bulk byte copy to convert endianness automatically.

## 11. Testing Position, Byte Regions, and Exceptions

JUnit 5 can verify the key guarantees of this overload:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.ByteBuffer;
import java.nio.ReadOnlyBufferException;
import org.junit.jupiter.api.Test;

class AbsoluteBulkPutTest {
    @Test
    void copiesSelectedRangeWithoutChangingPositions() {
        ByteBuffer source = ByteBuffer.wrap(new byte[] { 10, 20, 30, 40, 50 });
        source.position(4);

        ByteBuffer destination = ByteBuffer.allocate(8);
        destination.position(6);

        destination.put(2, source, 1, 3);

        assertEquals(4, source.position());
        assertEquals(6, destination.position());
        assertArrayEquals(new byte[] { 20, 30, 40 }, new byte[] {
            destination.get(2), destination.get(3), destination.get(4)
        });
    }

    @Test
    void rejectsDestinationRangeBeyondLimit() {
        ByteBuffer source = ByteBuffer.wrap(new byte[] { 1, 2, 3 });
        ByteBuffer destination = ByteBuffer.allocate(8);
        destination.limit(4);

        assertThrows(IndexOutOfBoundsException.class,
            () -> destination.put(2, source, 0, 3));
    }

    @Test
    void rejectsReadOnlyDestination() {
        ByteBuffer source = ByteBuffer.wrap(new byte[] { 1 });
        ByteBuffer destination = ByteBuffer.allocate(4).asReadOnlyBuffer();

        assertThrows(ReadOnlyBufferException.class,
            () -> destination.put(0, source, 0, 1));
    }

    @Test
    void rejectsTheSameBufferAsSourceAndDestination() {
        ByteBuffer buffer = ByteBuffer.allocate(4);

        assertThrows(IllegalArgumentException.class,
            () -> buffer.put(1, buffer, 0, 2));
    }
}
```

These tests verify public behavior: the byte region is copied, positions remain unchanged, limits are enforced, and invalid cases are rejected. Do not test internal buffer implementation classes.

## 12. Common Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Passing `source.position()` assuming `offset` is relative to position | May copy the wrong data region. | Compute offset explicitly; the parameter is an absolute index. |
| Using `destination.position()` assuming the API advances position | Writes to the wrong region or corrupts buffer state. | Pass `index` explicitly and manage position manually if needed. |
| Checking against `capacity()` instead of `limit()` | May attempt to write past the active bound. | Check both source and destination regions against `limit()`. |
| Expecting `put(index, src, offset, length)` to consume source | Subsequent reads still see the old position. | Use relative `put(src)` if data consumption is desired. |
| Passing a read-only destination buffer | Throws `ReadOnlyBufferException`. | Use a writable buffer. |
| Passing the destination buffer itself as the source | Throws `IllegalArgumentException`. | Use a separate source buffer; be careful with views sharing memory. |
| Expecting byte order to convert data during copy | Bytes are still copied verbatim. | Convert values with typed get/put if the protocol requires it. |
| Assuming the API guarantees zero-copy | Misunderstands cost and performance. | Treat it as a bulk copy that can be optimized; benchmark on real workloads. |

## 13. Key Points to Remember

- The `put(int index, ByteBuffer src, int offset, int length)` overload was added in Java 16.
- `index` and `offset` are absolute indices, not measured from position.
- The copy range must lie within `limit()` for both the source and destination buffers.
- The method does not change the position of either buffer.
- Relative `put(ByteBuffer src)` consumes the remaining part and advances the position of both buffers.
- A read-only destination buffer throws `ReadOnlyBufferException`; source cannot be the destination itself.
- Bytes are copied verbatim without byte-order conversion.
- Be careful with `slice`/`duplicate` sharing memory and overlapping copy regions.
- The API supports efficient bulk copying but does not promise zero-copy.

Use absolute bulk put when you need to copy a specific byte region without disturbing the sequential read/write state of the buffers. When consuming data sequentially by position, use the relative overload; when handling overlapping memory regions, create a temporary snapshot and validate bounds before copying.

## References

- [ByteBuffer.put(int, ByteBuffer, int, int) – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html#put(int,java.nio.ByteBuffer,int,int))
- [ByteBuffer – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html)
- [Buffer – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/Buffer.html)
- [ByteOrder – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteOrder.html)
