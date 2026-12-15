# Absolute Bulk Put and Preserving Source and Destination Buffer Positions

Java 16 added a `ByteBuffer` overload that copies a region of data from a source buffer to a destination buffer using absolute indices. Calling `put(index, src, offset, length)` writes `length` bytes into the destination buffer at `index`, reading from the source buffer at `offset`, and **does not change the position of either buffer**. This API is useful when assembling packets, updating a region inside a buffer, or copying data while other parts of the program rely on the current positions.

Remember that `index` and `offset` are measured from the start of their respective buffers, while valid bounds are checked against `limit`, not `capacity` or `remaining`. This is a key difference from relative bulk put, which starts at `position` and advances `position` after copying.

## 1. The New Overload in Java 16

API signature:

~~~java
ByteBuffer put(int index, ByteBuffer src, int offset, int length)
~~~

The method copies `length` bytes:

- Reads from `src` starting at `offset`.
- Writes into the destination buffer starting at `index`.
- Does not change the `position` of `src`.
- Does not change the `position` of the destination buffer.
- Does not change the `limit` of either buffer.

The method returns the destination buffer itself so calls can be chained. This is an absolute bulk put operation and was added in Java 16.

Example:

~~~java
ByteBuffer source = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40, 50});
ByteBuffer target = ByteBuffer.allocate(8);

target.put(2, source, 1, 3);
~~~

This copies bytes at source indices 1, 2, and 3 into target indices 2, 3, and 4. Target contents become:

~~~text
index:  0   1   2   3   4   5   6   7
value:  0   0  20  30  40   0   0   0
~~~

The positions of both `source` and `target` remain 0.

## 2. Comparing Absolute Bulk Put and Relative Bulk Put

`ByteBuffer` offers two buffer-to-buffer copy approaches that should be clearly distinguished:

| Characteristic | Relative put: put(src) | Absolute bulk put: put(index, src, offset, length) |
|---|---|---|
| Source read position | Starts at src.position() | Starts at offset |
| Destination write position | Starts at dst.position() | Starts at index |
| Byte count | Entire src.remaining() | Caller-specified length |
| Source position | Advances by bytes copied | Unchanged |
| Destination position | Advances by bytes copied | Unchanged |
| Capacity condition | Based on remaining() of both buffers | Based on limit() and absolute indices |
| When destination lacks space | BufferOverflowException | IndexOutOfBoundsException |
| Self-copy with same buffer | IllegalArgumentException | Handled per overlapping-memory rules of the absolute method |

Relative put fits sequential data consumption and advancing read/write cursors. Absolute bulk put fits updating a known region without altering position state managed by the caller.

### Relative Put

~~~java
ByteBuffer source = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40, 50});
source.position(1);
source.limit(4);

ByteBuffer target = ByteBuffer.allocate(8);
target.position(2);

target.put(source);
~~~

`source` has 3 bytes remaining from position 1 up to limit 4. Calling `put(source)` copies bytes 20, 30, and 40 into `target` starting at position 2. Afterward:

- `source.position()` equals 4.
- `target.position()` equals 5.
- Limits remain unchanged.

### Absolute Bulk Put

~~~java
ByteBuffer source = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40, 50});
source.position(1);
source.limit(4);

ByteBuffer target = ByteBuffer.allocate(8);
target.position(6);

target.put(2, source, 1, 3);
~~~

The call still copies 20, 30, and 40 into `target` indices 2, 3, and 4, while `source.position()` stays 1 and `target.position()` stays 6. Positions do not determine the copy region of the absolute overload.

## 3. Index and Offset Are Checked Against limit, Not remaining

This is the most important rule when calling the new overload:

- `index` must be non-negative and less than `dst.limit()`.
- `offset` must be non-negative and less than `src.limit()`.
- `length` must be non-negative.
- `length` must not exceed `dst.limit() - index`.
- `length` must not exceed `src.limit() - offset`.

The equivalent range conditions can be written as:

~~~java
length <= dst.limit() - index
length <= src.limit() - offset
~~~

The method checks these conditions before copying. Do not use `capacity` to decide valid bounds if `limit` has been set lower than `capacity`.

Example:

~~~java
ByteBuffer source = ByteBuffer.allocate(16);
source.position(2);
source.limit(8);

ByteBuffer target = ByteBuffer.allocate(20);
target.position(0);
target.limit(10);

target.put(4, source, 3, 5);
~~~

The source range is `[3, 8)`, within `source.limit()` of 8. The destination range is `[4, 9)`, within `target.limit()` of 10. The call is valid even though `source`'s position is 2.

If `length` is changed to 6, the source range ends at 9, exceeding `source.limit()` of 8 and throwing `IndexOutOfBoundsException`. Increasing `capacity` without increasing `limit` does not make the call valid either.

Do not check using addition `index + length` if there is any risk of integer overflow. The subtraction check `length <= limit - index` is safer once `index` is confirmed to be within bounds.

## 4. Example Copying and Verifying Position and Limit

The following example illustrates `source` having a non-zero position and `target` also having a non-zero position, while the copy region is still determined solely by `index` and `offset`:

~~~java
import java.nio.ByteBuffer;

public class AbsoluteBulkPutExample {
    public static void main(String[] args) {
        ByteBuffer source = ByteBuffer.wrap(
                new byte[] {10, 20, 30, 40, 50});
        source.position(2);
        source.limit(4);

        ByteBuffer target = ByteBuffer.allocate(8);
        target.position(6);

        target.put(1, source, 1, 3);

        System.out.println(source.position()); // 2
        System.out.println(source.limit());    // 4
        System.out.println(target.position()); // 6
        System.out.println(target.limit());    // 8

        System.out.println(target.get(1));     // 20
        System.out.println(target.get(2));     // 30
        System.out.println(target.get(3));     // 40
    }
}
~~~

The final `get(index)` calls are also absolute gets, so they do not alter `target.position()`. If replaced with unindexed `get()`, the operation would read at the current position 6 rather than the region just written at index 1.

## 5. Position, Mark, and Limit Are Preserved

In `Buffer`, `position` is the cursor for relative operations, `limit` defines the access boundary, and `mark` is a saved position for `reset`. Absolute bulk put does not move the position of either source or destination, so any valid mark on either buffer is not discarded by this operation.

Example with mark:

~~~java
ByteBuffer source = ByteBuffer.wrap(
        new byte[] {1, 2, 3, 4, 5});
source.position(2);
source.mark();

ByteBuffer target = ByteBuffer.allocate(8);
target.position(5);
target.mark();

target.put(1, source, 0, 3);

source.reset();
target.reset();

System.out.println(source.position()); // 2
System.out.println(target.position()); // 5
~~~

`reset()` succeeds because the marks were not invalidated. Both buffers' limits remain unchanged as well.

This differs from relative put, because relative put advances `position` and can discard the mark if the new position surpasses it. If subsequent code depends on a previously established mark or position, absolute bulk put avoids disturbing that state.

## 6. Copy Regions and Buffer Views

`ByteBuffer` can create views via `duplicate()`, `slice()`, or `asReadOnlyBuffer()`. Views have independent `position`, `limit`, and `mark`, while potentially sharing the same backing memory with the original buffer.

Absolute bulk put operates in the index space of the passed-in buffer, not the global index space of the underlying memory:

- For `duplicate()`, index 0 corresponds to index 0 of the original buffer at the time of duplication.
- For `slice()`, index 0 corresponds to the start of the remaining region at the time the slice was created.
- For a view created from a buffer with a non-zero position, do not manually add the old position to the view's index.

Example:

~~~java
ByteBuffer original = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40, 50, 60});
original.position(2);
original.limit(5);

ByteBuffer slice = original.slice();
// slice index 0 corresponds to original index 2

ByteBuffer source = ByteBuffer.wrap(
        new byte[] {7, 8, 9});

slice.put(1, source, 1, 2);
~~~

After the call, the contents of `original` are:

`slice` writes indices 1 and 2 of the view itself, corresponding to `original` indices 3 and 4. Therefore, `original` becomes:

~~~text
[10, 20, 30, 8, 9, 60]
~~~

Content modifications are visible across views sharing the memory region, while each view's `position` and `limit` remain independent.

## 7. Copying When Source and Destination Share Memory

Two buffers can share a backing array or native memory region, such as a `duplicate` and `slice` of the same buffer. Absolute bulk put is specified to behave as if the source data were copied to an intermediate area before writing to the destination. Therefore, overlapping source and destination regions are handled with safe copy semantics rather than depending on a naive byte-by-byte loop order.

Example using the same buffer:

~~~java
ByteBuffer buffer = ByteBuffer.wrap(
        new byte[] {1, 2, 3, 4, 5});

buffer.put(1, buffer, 0, 4);
~~~

The result is equivalent to:

~~~text
[1, 1, 2, 3, 4]
~~~

The original source bytes at indices 0 through 3 are treated as a region to be copied before writing into indices 1 through 4. The result is not a repeated sequence of `1`s caused by sequential overwrites altering bytes yet to be read.

This contract also applies when two distinct buffer objects share a backing array or memory. This is helpful when working with `duplicate`/`slice`, though it does not mean the operation is safe when multiple threads concurrently modify the same memory. Synchronization or clear ownership rules are still required under concurrent access.

## 8. Heap Buffers, Direct Buffers, and Read-Only Buffers

Absolute bulk put works with `ByteBuffer` regardless of whether it was created via `allocate` or `allocateDirect`:

~~~java
ByteBuffer heapSource = ByteBuffer.allocate(16);
ByteBuffer directTarget = ByteBuffer.allocateDirect(32);

directTarget.put(4, heapSource, 0, 8);
~~~

A few points to check:

- Heap buffers can expose their backing array if `hasArray()` returns `true`.
- Direct buffers do not necessarily have an accessible backing array.
- Buffer-to-buffer `put` does not require callers to obtain `array()` or a native address manually.
- A read-only source can still serve as a read source.
- A read-only destination cannot be written to and throws `ReadOnlyBufferException`.

Example:

~~~java
ByteBuffer source = ByteBuffer.wrap(
        new byte[] {1, 2, 3, 4});
ByteBuffer readOnlyTarget = ByteBuffer.allocate(8)
        .asReadOnlyBuffer();

readOnlyTarget.put(0, source, 0, 4);
// ReadOnlyBufferException
~~~

Do not assume direct buffers are always faster than heap buffers for every copy. Performance depends on size, implementation, subsequent usage, and allocation/memory management overhead. Benchmark on realistic workloads.

## 9. Exception Handling and Input Validation

Absolute bulk put does not use `BufferOverflowException` when `index`, `offset`, or `length` exceeds bounds. Key cases:

| Situation | Exception |
|---|---|
| Negative index or index not less than destination limit | IndexOutOfBoundsException |
| Negative offset or offset not less than source limit | IndexOutOfBoundsException |
| Negative length | IndexOutOfBoundsException |
| Source region exceeds source limit | IndexOutOfBoundsException |
| Destination region exceeds destination limit | IndexOutOfBoundsException |
| Destination is read-only | ReadOnlyBufferException |
| Source is read-only | No error merely for being read-only; source is only read from |

Example validating range before calling:

~~~java
static void copyRange(
        ByteBuffer destination,
        int destinationIndex,
        ByteBuffer source,
        int sourceOffset,
        int length) {

    if (destinationIndex < 0
            || destinationIndex >= destination.limit()
            || sourceOffset < 0
            || sourceOffset >= source.limit()
            || length < 0
            || length > destination.limit() - destinationIndex
            || length > source.limit() - sourceOffset) {
        throw new IllegalArgumentException("Invalid buffer range");
    }

    destination.put(destinationIndex, source, sourceOffset, length);
}
~~~

This is an example of input validation for an application-layer API. If you want to match the method's exact conditions, note that the Javadoc requires `index` to be less than destination limit and `offset` to be less than source limit; for `length == 0`, do not assume any index equal to limit is accepted. The simplest approach is to let the standard JDK method perform the final check or enforce the corresponding strict conditions in the wrapper.

No separate `capacity` check is needed because the method relies on `limit`. If you want to write up to the entire allocated region, adjust `limit` first with `clear()` or `limit(capacity())` according to the desired buffer state.

## 10. Assembling Packets Without Altering Payload Position

A practical scenario is building a packet consisting of a header and a payload. The payload may have its position managed by another part of the program; absolute bulk put allows copying the needed region without consuming the payload.

~~~java
import java.nio.ByteBuffer;

public class PacketAssembler {
    public static ByteBuffer assemble(
            byte[] header,
            ByteBuffer payload) {

        int payloadOffset = payload.position();
        int payloadLength = payload.remaining();
        int totalLength = header.length + payloadLength;

        ByteBuffer packet = ByteBuffer.allocate(totalLength);
        if (header.length > 0) {
            packet.put(0, header, 0, header.length);
        }
        if (payloadLength > 0) {
            packet.put(header.length, payload,
                    payloadOffset, payloadLength);
        }

        // packet.position() remains 0 because both puts are absolute.
        // payload.position() remains payloadOffset.
        ByteBuffer outbound = packet.duplicate();
        outbound.position(0);
        outbound.limit(totalLength);
        return outbound;
    }
}
~~~

In the example:

- The `put(index, byte[], offset, length)` array overload has existed since Java 13.
- The `put(index, ByteBuffer, offset, length)` overload was added in Java 16.
- The payload is read from its current position up to before its limit.
- Payload position does not change.
- Packet position does not advance by the number of bytes written.
- The returned buffer is a duplicate with position 0 and limit equal to total packet length.

The duplicate shares content with `packet` while maintaining its own position and limit. The caller can write `outbound` to a channel without altering the original packet's position.

## 11. Absolute Put Does Not Prepare a Buffer for Channel Writes

Channel operations such as `SocketChannel.write(ByteBuffer)` read from the buffer's remaining region, from `position` to `limit`. Absolute bulk put does not change `position`, so bytes just written by index may lie outside the current remaining region.

Example:

~~~java
ByteBuffer packet = ByteBuffer.allocate(32);
packet.position(20);
packet.put(0, header, 0, header.length);
~~~

After `put`, `packet.position()` is still 20. If you call `channel.write(packet)`, the channel begins reading from index 20 rather than returning to index 0 to send the header.

There are two ways to prepare the write region:

~~~java
ByteBuffer outbound = packet.duplicate();
outbound.position(0);
outbound.limit(header.length);

while (outbound.hasRemaining()) {
    channel.write(outbound);
}
~~~

Or if you do not need to keep the old position on `packet`, set `position` and `limit` directly on `packet`:

~~~java
packet.position(0);
packet.limit(header.length);
~~~

Duplicates are useful when multiple parts of a program need independent buffer state. Remember that a duplicate shares content, so byte updates remain visible on both buffers.

Do not call `flip()` mechanically after an absolute put. `flip()` sets `limit` to the current `position` and resets `position` to 0; because absolute put does not advance `position`, `flip` has no knowledge of which region was just written. Explicitly set `position` and `limit` for the data region to be read or written.

## 12. Comparison with Byte-by-Byte Operations

You can simulate absolute bulk put with a loop:

~~~java
for (int i = 0, j = destinationIndex;
        i < length;
        i++, j++) {
    destination.put(j, source.get(sourceOffset + i));
}
~~~

This loop demonstrates the absolute meaning of `index` and `offset`, yet writing loops manually risks missing bounds checks, overlapping-memory semantics, and implementation optimizations. The bulk API validates parameters upfront and can use a more efficient copy path.

Do not replace bulk APIs with loops just to avoid a method call. If performance needs to be measured, benchmark with the corresponding buffer sizes, buffer types, and runtime; do not infer performance from line counts.

## 13. Testing Position, Limit, Mark, and Data

Tests should verify both the copied content and the state of both buffers:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.ByteBuffer;
import org.junit.jupiter.api.Test;

class AbsoluteBulkPutTest {
    @Test
    void copiesBytesWithoutChangingBufferState() {
        ByteBuffer source = ByteBuffer.wrap(
                new byte[] {10, 20, 30, 40, 50});
        source.position(2);
        source.limit(4);
        source.mark();

        ByteBuffer target = ByteBuffer.allocate(8);
        target.position(6);
        target.mark();

        target.put(1, source, 1, 3);

        assertEquals(2, source.position());
        assertEquals(4, source.limit());
        assertEquals(6, target.position());
        assertEquals(8, target.limit());

        assertEquals(20, target.get(1));
        assertEquals(30, target.get(2));
        assertEquals(40, target.get(3));

        source.reset();
        target.reset();
        assertEquals(2, source.position());
        assertEquals(6, target.position());
    }
}
~~~

This test checks:

- Bytes are read according to source offset, not source position.
- Bytes are written according to destination index, not destination position.
- Position and limit of both buffers remain unchanged.
- Marks can still be reset.
- Absolute get calls used to verify content also leave position unchanged.

### Testing Bounds

~~~java
@Test
void rejectsRangeBeyondSourceLimit() {
    ByteBuffer source = ByteBuffer.allocate(8);
    source.limit(4);
    ByteBuffer target = ByteBuffer.allocate(8);

    assertThrows(IndexOutOfBoundsException.class,
            () -> target.put(0, source, 2, 3));
}

@Test
void rejectsRangeBeyondDestinationLimit() {
    ByteBuffer source = ByteBuffer.wrap(new byte[] {1, 2, 3});
    ByteBuffer target = ByteBuffer.allocate(8);
    target.limit(2);

    assertThrows(IndexOutOfBoundsException.class,
            () -> target.put(0, source, 0, 3));
}
~~~

### Testing Read-Only Destination

~~~java
@Test
void rejectsReadOnlyDestination() {
    ByteBuffer source = ByteBuffer.wrap(new byte[] {1, 2});
    ByteBuffer target = ByteBuffer.allocate(4).asReadOnlyBuffer();

    assertThrows(ReadOnlyBufferException.class,
            () -> target.put(0, source, 0, 2));
}
~~~

### Testing Overlapping Memory

~~~java
@Test
void copiesOverlappingRegionAsIfUsingTemporaryStorage() {
    ByteBuffer buffer = ByteBuffer.wrap(
            new byte[] {1, 2, 3, 4, 5});

    buffer.put(1, buffer, 0, 4);

    assertEquals(1, buffer.get(0));
    assertEquals(1, buffer.get(1));
    assertEquals(2, buffer.get(2));
    assertEquals(3, buffer.get(3));
    assertEquals(4, buffer.get(4));
}
~~~

## 14. Common Mistakes

| Mistake | Why it is wrong | How to handle |
|---|---|---|
| Using position instead of index | Absolute methods do not use position as the starting point | Pass index and offset explicitly |
| Checking capacity instead of limit | A region can exceed limit while still within capacity | Check against limit |
| Expecting source.position() to advance | Absolute bulk put keeps source position unchanged | Update position manually if subsequent logic must consume source |
| Expecting destination.position() to advance | Absolute bulk put keeps destination position unchanged | Set position/limit before the next relative operation |
| Calling flip() right after absolute put | Position stays at its old value, so flip can produce a wrong remaining region | Set position and limit for the region actually written |
| Calling channel.write() without adjusting view | Channel only writes from position to limit | Create a duplicate and configure the write region |
| Using an index past limit even if within capacity | Absolute operations check limit | Raise limit validly or use an index within limit |
| Using a read-only destination | Cannot write to a read-only buffer | Use a writable buffer |
| Writing a manual copy loop for overlapping regions | May overwrite data needed by later reads | Use the bulk API with defined overlap semantics |

## 15. Key Takeaways

- The `ByteBuffer.put(index, src, offset, length)` overload was added in Java 16.
- The method copies `length` bytes from source `offset` to destination `index`.
- Positions of both source and destination remain unchanged; limits and marks are preserved as well.
- `index`, `offset`, and `length` are checked against `limit`, not `capacity` or `remaining`.
- Relative `put(src)` starts from `position` and advances both buffers' positions.
- Absolute bulk put works with heap and direct buffers; read-only sources are readable, while read-only destinations cannot be written to.
- When source and destination share backing memory, the result behaves as if source data were copied through an intermediate area before writing.
- Indices on `slice`/`duplicate` are view-local indices, not global indices of the original buffer.
- After absolute put, channels still read according to current `position`/`limit`; use `duplicate` and set the write region when needed.
- Do not call `flip()` unless you have verified the current position actually marks the end of data to read.

Absolute bulk put enables precise data-region copying without disturbing the state of either buffer. Once you understand `index`, `offset`, `length`, and `limit` bounds, you can use this API to assemble packets, update buffer views, and transfer data cleanly across memory regions on Java 16 and later.

## References

- [Java SE 16 ByteBuffer API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html) — `put(int, ByteBuffer, int, int)` overload and position state.
- [Java SE 26 ByteBuffer API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html) — current API contract, bounds checks, and shared-memory handling.
- [Java SE 26 Buffer API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/Buffer.html) — meaning of position, limit, and mark.
