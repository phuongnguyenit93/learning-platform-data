# Copying Overlapping Buffer Regions and Verifying Data

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Index Checks and Buffers. Java 16 added absolute bulk copy between two `ByteBuffer` regions via `put(int index, ByteBuffer src, int offset, int length)`. This API is useful when source and destination are two views sharing a memory region and copy areas overlap. The contract guarantees the result behaves as if source bytes were snapshotted into an intermediate area before writing. This lesson explains how to define regions, copy in both directions, understand `duplicate` and `slice`, use `compact` in I/O streams, and verify data after copying.

## Objectives

After this lesson, you will be able to:

- Explain `position`, `limit`, `capacity`, and absolute indices of `ByteBuffer`.
- Recognize that two views can share the same backing memory even as distinct objects.
- Use absolute bulk put added in Java 16 to copy overlapping buffer regions.
- Distinguish absolute copy from relative `put(ByteBuffer src)`.
- Use `duplicate()` and `slice()` without confusing each view's coordinate system.
- Explain `compact()` and how unprocessed data is preserved.
- Verify the destination region, neighboring bytes, `position`, and `limit` after copying.
- Test range errors, read-only buffers, and insufficient source/destination capacity cases.

## 1. Data Regions in ByteBuffer

`ByteBuffer` manages a byte region along with key bounds:

- **capacity:** maximum number of bytes the buffer can hold; immutable after creation.
- **limit:** boundary that read/write operations must not cross.
- **position:** index of the next byte in relative operations.
- **remaining:** number of remaining bytes, equal to `limit - position`.

An absolute operation such as `get(index)` or `put(index, value)` uses the index passed directly and does not alter `position`. Relative operations such as `get()` and `put(value)` use the current `position` and then advance `position`.

Example:

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put(new byte[] { 10, 20, 30, 40 });
System.out.println(buffer.position()); // 4
System.out.println(buffer.limit());    // 8

buffer.flip();
System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 4

byte first = buffer.get(0); // Absolute read, position stays 0
byte next = buffer.get();  // Relative read, position becomes 1
```

`flip()` switches the buffer from write mode to read mode: `limit` is set to the current `position`, and `position` returns to 0. After reading the data to be retained, `compact()` or `clear()` can prepare the buffer for the next write, depending on the goal.

### 1.1. Absolute Indices Are Checked Against limit

For absolute `ByteBuffer` operations, valid indices must lie before `limit`, not merely before `capacity`. For example, if a buffer has capacity 16 yet limit 8, `get(9)` is invalid.

For a region copy operation:

```java
destination.put(index, source, offset, length);
```

- `index` is the write start index in `destination`'s coordinate system.
- `offset` is the read start index in `source`'s coordinate system.
- `length` is the number of bytes to copy.
- The destination region must fit within `destination`'s `limit`.
- The source region must fit within `source`'s `limit`.

Do not confuse `offset` with `source`'s `position`. It is an absolute index in the source view, even if `source`'s `position` sits elsewhere.

## 2. Why Can Buffer Regions Overlap?

Two buffers do not necessarily own separate memory areas. Methods `duplicate()` and `slice()` create new views that share content with the original buffer. Writing to one view becomes visible from the other.

Example:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

byte[] bytes = "ABCDEFGH".getBytes(StandardCharsets.US_ASCII);

ByteBuffer original = ByteBuffer.wrap(bytes);
ByteBuffer view = original.duplicate();

view.put(0, (byte) 'Z');

System.out.println(new String(bytes, StandardCharsets.US_ASCII));
// ZBCDEFGH
```

`original` and `view` are distinct objects referencing the same byte content. Their `position`, `limit`, and `mark` are independent, while content is shared.

Consequently, a copy operation can read and write overlapping address ranges. If copied byte by byte in the wrong direction, newly written bytes can overwrite bytes not yet read.

### 2.1. Example Bug When Copying Byte by Byte Forward

Suppose the initial region is:

```text
Index:   0 1 2 3 4 5 6 7
Data:    A B C D E F G H
```

To shift the 6 bytes in source region `[0, 6)` to destination region `[2, 8)`, the right result must be:

```text
Index:   0 1 2 3 4 5 6 7
Data:    A B A B C D E F
```

If you manually write an increasing-index loop:

```java
for (int i = 0; i < 6; i++) {
    buffer.put(2 + i, buffer.get(i));
}
```

then on the first iteration, byte `A` is written to index 2, erasing the original byte `C` before the loop reads index 2. The result will be wrong.

This is the classic overlapping memory move problem: all original source values must be preserved until they are read.

### 2.2. Why Reverse Copying Sometimes Looks Right Yet Is a Poor Contract

In the case where destination starts after source, a tail-to-head loop can avoid overwriting unread data. Yet if destination precedes source, the needed copy direction flips. Code would have to compute directions manually, manage ranges, and handle every view type.

A copy API with an overlap-safe contract eliminates hand-rolled copy-direction logic. Java 16 added the absolute overload of `ByteBuffer.put` to handle this situation directly.

## 3. Absolute Bulk Put Added in Java 16

Java 16 added the method:

```java
ByteBuffer put(int index, ByteBuffer src, int offset, int length)
```

The method copies `length` bytes from `src`, starting at `offset`, into the destination buffer at `index`. This is an absolute bulk put:

- Destination `position` does not change.
- Source `position` does not change.
- Regions are validated before copying.
- If `source` and `destination` share a backing array or memory, the result behaves as if `source` were copied to an intermediate area before writing to `destination`.
- The method returns `destination` to allow call chaining.

This contract covers cases where `source` and `destination` are overlapping views of the same memory region.

### 3.1. Copying an Overlapping Region Using duplicate

Complete example:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public class OverlappingCopyDemo {
    public static void main(String[] args) {
        byte[] storage =
                "ABCDEFGH".getBytes(StandardCharsets.US_ASCII);

        ByteBuffer destination = ByteBuffer.wrap(storage);
        ByteBuffer source = destination.duplicate();

        destination.put(2, source, 0, 6);

        System.out.println(
                new String(storage, StandardCharsets.US_ASCII)
        ); // ABABCDEF

        System.out.println(destination.position()); // 0
        System.out.println(source.position());      // 0
    }
}
```

`source` and `destination` share the same byte array. `source` spans `[0, 6)`, and `destination` writes to `[2, 8)`. Even though the regions overlap, the result is `ABABCDEF` as if the six original source bytes were snapshotted before writing.

There is no need to manually copy from back to front. The method contract handles overlap in either direction.

### 3.2. Copying in the Opposite Direction

If the destination region starts before the source region, the method still preserves the original source data:

```java
byte[] storage =
        "ABCDEFGH".getBytes(StandardCharsets.US_ASCII);

ByteBuffer destination = ByteBuffer.wrap(storage);
ByteBuffer source = destination.duplicate();

destination.put(0, source, 2, 6);

System.out.println(new String(storage, StandardCharsets.US_ASCII));
// CDEFGHGH
```

Source is `CDEFGH` at `[2, 8)`, and destination is `[0, 6)`. Trailing bytes outside the destination region remain untouched. The method does not require the caller to reverse copy direction based on relative positions of the two regions.

### 3.3. Unchanged Position Does Not Mean Unchanged Content

Absolute put does not modify `position`, `limit`, or `mark` of either view. However, content in the destination region does change, and other views sharing that memory observe the new content.

| Property | After absolute put |
|---|---|
| Destination region content | Written with source bytes |
| Non-overlapping source content | Unchanged |
| Overlapping source content | May change because it is also the destination region |
| Destination position | Unchanged |
| Source position | Unchanged |
| Limits of both buffers | Unchanged |
| Mark | Not altered by this absolute operation |

Do not use `position` to infer which region was just copied. Use the absolute indices passed in or inspect destination content directly.

## 4. Distinguishing Absolute Put and Relative Put

`ByteBuffer` has two buffer-to-buffer copy mechanisms.

### 4.1. Relative put(ByteBuffer)

`dst.put(src)` transfers all remaining bytes of `source`:

- Starts reading at `src.position()`.
- Starts writing at `dst.position()`.
- Number of bytes copied equals `src.remaining()`.
- Both buffers' positions advance by the number of bytes copied.
- If destination lacks sufficient `remaining`, throws `BufferOverflowException` and copies no bytes.
- Source cannot be the destination object itself.

If both buffers share the same backing array or memory, the API likewise specifies the result as if source elements were copied to an intermediate area before writing.

Example:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

ByteBuffer destination = ByteBuffer.allocate(8);
destination.position(2);

ByteBuffer source = ByteBuffer.wrap(
        "ABCD".getBytes(StandardCharsets.US_ASCII)
);
source.position(1);

destination.put(source);

System.out.println(destination.position()); // 5
System.out.println(source.position());      // 4
```

`destination` writes `BCD` starting at position 2. `source` is completely read so its position reaches limit 4.

### 4.2. Absolute put(index, src, offset, length)

Use the Java 16 overload when you need to copy a specific region without altering the read/write state of either buffer:

```java
destination.put(destinationIndex, source, sourceOffset, byteCount);
```

| Criterion | Relative put(src) | Absolute put(index, src, offset, length) |
|---|---|---|
| Source range | `src.position()` to `src.limit()` | `offset` to `offset + length` |
| Destination location | `dst.position()` | `index` |
| Position change | Advances positions of both | Does not change positions |
| Byte count selection | Entire `src.remaining()` | Caller specifies `length` |
| Same-memory overlap | Temporary-source semantics | Temporary-source semantics |
| Version | Available since early NIO versions | Available since Java 16 |

Absolute copy is not always better. When streaming data sequentially through a pipeline, relative put is often more natural. When operating on explicitly indexed byte regions, absolute put expresses exact source and destination regions clearly.

## 5. duplicate and slice: Same Data, Different Coordinate Systems

`duplicate()` creates a view with initial `position`, `limit`, and `capacity` matching the original buffer, while these state fields are independent. Absolute indices in a duplicate correspond to the same indices in the original buffer.

`slice()` creates a view starting at the original buffer's current `position`, with `capacity` equal to the original buffer's `remaining`. Index 0 of the slice corresponds to `position` at the moment the slice was created.

Example:

```java
byte[] storage =
        "ABCDEFGH".getBytes(StandardCharsets.US_ASCII);

ByteBuffer parent = ByteBuffer.wrap(storage);
ByteBuffer window = parent.duplicate();

window.position(2);
window.limit(6);

ByteBuffer slice = window.slice();

System.out.println(slice.position()); // 0
System.out.println(slice.limit());    // 4
System.out.println((char) slice.get(0)); // C
```

`slice.get(0)` reads byte `C` because the slice begins at index 2 of the original memory. When using `slice` as source for absolute put, `offset` is measured in `slice`'s coordinate system, not `parent`'s.

### 5.1. Copying from a Slice Back to Parent

Example copying four bytes from a slice to the start of parent:

```java
byte[] storage =
        "ABCDEFGH".getBytes(StandardCharsets.US_ASCII);

ByteBuffer parent = ByteBuffer.wrap(storage);
ByteBuffer sourceView = parent.duplicate();

sourceView.position(2);
sourceView.limit(6);

ByteBuffer slice = sourceView.slice();

// slice indices 0..4 correspond to parent indices 2..6.
parent.put(0, slice, 0, 4);

System.out.println(new String(storage, StandardCharsets.US_ASCII));
// CDEFEFGH
```

The source region in `slice` is `CDEF`; the destination region in `parent` is `[0, 4)`. The result is `CDEFEFGH`. Positions and limits of `parent`, `sourceView`, and `slice` do not change due to absolute put.

When reading code with multiple views, always keep clear track of each buffer's coordinate system. Index 0 may refer to the first byte of a slice rather than the first byte of the underlying array.

## 6. Using compact to Preserve Unprocessed Bytes

`compact()` is a buffer operation useful in partial I/O processing. It copies remaining bytes from `position` through `limit - 1` to the beginning of the buffer, then:

- Sets `position` to the number of retained bytes.
- Sets `limit` to `capacity`.
- Discards any previously set `mark`.
- Preserves remaining bytes in their original order.

Even when source and destination regions overlap, `compact()` performs the shift according to its contract. The caller does not need to copy bytes manually.

### 6.1. Example After an Incomplete Read/Write

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public class CompactBufferDemo {
    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocate(8);

        buffer.put("ABCDEF".getBytes(StandardCharsets.US_ASCII));
        buffer.flip();

        buffer.position(2); // A, B processed; C, D, E, F remain.
        buffer.compact();

        System.out.println(buffer.position()); // 4
        System.out.println(buffer.limit());    // 8

        buffer.put("GH".getBytes(StandardCharsets.US_ASCII));
        buffer.flip();

        byte[] result = new byte[buffer.remaining()];
        buffer.get(result);

        System.out.println(new String(result, StandardCharsets.US_ASCII));
        // CDEFGH
    }
}
```

After `compact()`, the four bytes `CDEF` are shifted to the front of the buffer. `position` becomes 4 so the next write continues immediately after the remaining data. After writing `GH` and flipping, the buffer holds `CDEFGH` for further processing.

This pattern is common when reading from one channel and a write to another channel only completes partially. After writing the processed portion, `compact` preserves the unwritten portion for the next I/O pass.

### 6.2. Choosing compact or absolute put

Use `compact()` when the goal is to keep all remaining bytes and prepare the buffer for subsequent writes. Use absolute put when you need to move a specific region without changing `position`/`limit`.

Do not call `clear()` if you need to preserve unprocessed bytes: `clear` only resets `position` and `limit`; it does not erase content, yet causes the buffer state to treat the entire `capacity` as writable.

## 7. Verifying Data After Copying

A successful copy call does not by itself prove the destination region contains the expected bytes. Verification should compare the outcome against a snapshot taken before writing.

A reliable procedure:

1. Identify exact source range and destination range.
2. Snapshot source bytes into a temporary array before copying.
3. Perform the copy.
4. Read back the destination region using absolute indices or a separate view.
5. Compare actual bytes with the snapshot.
6. Check neighboring regions were not overwritten out of bounds.
7. Check whether `position` and `limit` uphold the contract.

Example using a temporary array:

```java
byte[] expected = new byte[length];

for (int i = 0; i < length; i++) {
    expected[i] = source.get(sourceOffset + i);
}

destination.put(destinationIndex, source, sourceOffset, length);

byte[] actual = new byte[length];

for (int i = 0; i < length; i++) {
    actual[i] = destination.get(destinationIndex + i);
}

if (!java.util.Arrays.equals(expected, actual)) {
    throw new IllegalStateException("Buffer copy verification failed");
}
```

The snapshot must be taken before copying. If `expected` is created after memory has already been overwritten, a test might compare data against the corrupted result itself.

### 7.1. Checking the Destination Region and Neighboring Bytes

Beyond the destination region, you can check bytes immediately before and after the written area to detect overruns:

```java
byte before = destination.get(destinationIndex - 1);
byte after = destination.get(destinationIndex + length);

destination.put(destinationIndex, source, sourceOffset, length);

if (destination.get(destinationIndex - 1) != before
        || destination.get(destinationIndex + length) != after) {
    throw new IllegalStateException("Copy modified bytes outside destination range");
}
```

Only perform this check when those neighboring indices are within `limit` and do not belong to another region allowed to change. In a test that also snapshots the destination region, invoke the copy once and check both expected bytes and neighboring bytes together.

### 7.2. Do Not Depend on array()

Not every buffer exposes an accessible backing array. Direct buffers and read-only buffers may not support `array()` or `arrayOffset()`. When writing code shared across heap/direct buffers, verify data using `get(index)`, `duplicate()`, or by copying the region under test into a separate array.

Do not treat `array()` as a mandatory requirement of a copy algorithm. Absolute put operates via the `ByteBuffer` contract without requiring callers to access the underlying array directly.

## 8. Testing Overlap with JUnit 5

Tests should verify both copied bytes and buffer state. Example:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class OverlappingBufferCopyTest {
    @Test
    void copiesForwardOverlappingRegionFromOriginalSourceBytes() {
        byte[] storage =
                "ABCDEFGH".getBytes(StandardCharsets.US_ASCII);

        ByteBuffer destination = ByteBuffer.wrap(storage);
        ByteBuffer source = destination.duplicate();

        byte[] expected = new byte[6];
        for (int i = 0; i < expected.length; i++) {
            expected[i] = source.get(i);
        }

        int destinationPosition = destination.position();
        int sourcePosition = source.position();
        int destinationLimit = destination.limit();
        int sourceLimit = source.limit();

        destination.put(2, source, 0, expected.length);

        assertArrayEquals(
                expected,
                Arrays.copyOfRange(storage, 2, 8)
        );
        assertArrayEquals(
                "ABABCDEF".getBytes(StandardCharsets.US_ASCII),
                storage
        );

        assertEquals(destinationPosition, destination.position());
        assertEquals(sourcePosition, source.position());
        assertEquals(destinationLimit, destination.limit());
        assertEquals(sourceLimit, source.limit());
    }
}
```

The test snapshots six source bytes before copying, then verifies whether the destination region contains those exact six initial bytes. It also verifies that `position` and `limit` on both views remain unchanged.

### 8.1. Testing Reverse Overlap

```java
@Test
void copiesBackwardOverlappingRegion() {
    byte[] storage =
            "ABCDEFGH".getBytes(StandardCharsets.US_ASCII);

    ByteBuffer destination = ByteBuffer.wrap(storage);
    ByteBuffer source = destination.duplicate();

    destination.put(0, source, 2, 6);

    assertArrayEquals(
            "CDEFGHGH".getBytes(StandardCharsets.US_ASCII),
            storage
    );
}
```

This method is an additional test in the same `OverlappingBufferCopyTest` class. It verifies the case where destination precedes source.

### 8.2. Testing Invalid Ranges

The copy region must lie completely within `limit` of both buffers. If destination lacks space or source range exceeds `limit`, absolute put throws `IndexOutOfBoundsException`.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.ByteBuffer;
import org.junit.jupiter.api.Test;

class BufferRangeValidationTest {
    @Test
    void rejectsDestinationRangeBeyondLimit() {
        ByteBuffer destination = ByteBuffer.allocate(8);
        ByteBuffer source = ByteBuffer.wrap(new byte[] { 1, 2, 3, 4, 5 });

        assertThrows(
                IndexOutOfBoundsException.class,
                () -> destination.put(5, source, 0, 4)
        );
    }
}
```

Destination limit is 8; starting at index 5 and copying 4 bytes exceeds limit. The method rejects the range before copying.

### 8.3. Testing Read-Only Destination

Absolute put is a write operation. If destination is a read-only buffer, the method throws `ReadOnlyBufferException`:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.ByteBuffer;
import java.nio.ReadOnlyBufferException;
import org.junit.jupiter.api.Test;

class ReadOnlyBufferCopyTest {
    @Test
    void rejectsReadOnlyDestination() {
        ByteBuffer source = ByteBuffer.wrap(new byte[] { 1, 2, 3 });
        ByteBuffer destination = ByteBuffer.allocate(3).asReadOnlyBuffer();

        assertThrows(
                ReadOnlyBufferException.class,
                () -> destination.put(0, source, 0, 3)
        );
    }
}
```

`source` can be read-only because the operation only reads data from `source`. Writability is checked on `destination`.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Manually copying forward byte by byte in an overlapping region | Source bytes get overwritten before being read | Use Java 16 absolute bulk put or a temporary snapshot |
| Thinking `duplicate` creates an independent copy of content | Writes in one view appear in the other | Remember `duplicate` shares backing memory |
| Using parent indices for a `slice` | Reads/writes wrong location because slice has its own coordinate system | Compute indices relative to the passed view |
| Thinking absolute put changes `position` | Subsequent read logic becomes misaligned | Absolute put does not change position |
| Using `capacity` to validate ranges | May attempt to write past `limit` | Validate `index`/`offset`/`length` against `limit` |
| Calling `array()` on direct/read-only buffers | May encounter `UnsupportedOperationException` | Use `get(index)` or a view to verify |
| Using `clear()` when wanting to keep unprocessed data | Buffer state loses remaining boundary | Use `compact()` |
| Checking only total byte count or checksum | May miss swapped byte positions in some cases | Compare exact destination bytes against a snapshot |
| Assuming overlap-safe means thread-safe | Another thread can still read/write concurrently | Synchronize or transfer buffer ownership |

## 10. Notes on Correctness and Concurrency

Overlap-safe is a guarantee about the result of a copy operation when source and destination share memory. It does not mean the operation is atomic with respect to other threads, nor does it make `ByteBuffer` thread-safe.

If multiple threads access the memory region:

- Use synchronization or explicit ownership rules.
- Do not let one thread mutate `source` while another thread is copying.
- Do not assume checking a checksum after copying substitutes for memory synchronization.
- For memory shared via direct buffers or memory-mapped buffers, define clearly who owns reads, writes, and memory lifecycle.

Byte copying also does not interpret bytes as numbers. When copying multi-byte binary data, byte order is preserved verbatim; `ByteOrder` only affects how typed operations like `getInt()` or `putLong()` interpret/write multi-byte values.

### 10.1. What Role Does a Checksum Play?

Checksums or hashes can be helpful when verifying large payloads across I/O or storage boundaries. However, for unit tests of small copy regions, byte-by-byte or byte-array comparison is usually more direct and easier to diagnose.

A checksum only verifies a data digest under the chosen algorithm; a checksum does not prove data came from a trusted source. If integrity against intentional tampering is required, use an authentication mechanism such as a MAC or appropriate digital signature.

## 11. Overlapping Buffer Copy Checklist

Before copying, verify:

1. Can `source` and `destination` share the same backing memory?
2. Are indices properly computed in each view's coordinate system?
3. Does the source range fit within source `limit`?
4. Does the destination range fit within destination `limit`?
5. Do you need relative put or absolute put?
6. If absolute region copy is needed, is the runtime Java 16 or later?
7. Do `position` and `limit` need to stay unchanged?
8. Is `destination` read-only?
9. Did you snapshot expected bytes before the operation for verification?
10. Have you tested forward overlap, backward overlap, and neighboring bytes?
11. Could any buffer be accessed concurrently by another thread?
12. Does data need exact byte comparison or additional semantics verification like encoding/byte order?

## 12. Practice Exercises

**Exercise 1 — Forward copy:** Create a buffer containing `ABCDEFGH`. Use `duplicate()`, then call `put(2, source, 0, 6)`. Predict and verify the final content.

**Exercise 2 — Backward copy:** Use the same data but copy region `[2, 8)` to `[0, 6)`. Write assertions for the entire backing array.

**Exercise 3 — Slice indices:** Create a duplicate, set position 2 and limit 6, then create a slice. Copy four bytes from the slice back to parent. Draw the index mapping table between parent and slice.

**Exercise 4 — compact:** Create a buffer with six bytes, read or mark the first two bytes as processed, call `compact`, then write two more bytes. Verify data ordering after `flip`.

**Exercise 5 — Range verification:** Write tests for source range exceeding limit, destination range exceeding limit, and read-only destination. Verify content remains unchanged when the range is invalid.

---

## References

- [ByteBuffer — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html): absolute bulk `put(int, ByteBuffer, int, int)`, overlap semantics, `duplicate`, `slice`, and `compact`.
- [Buffer — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/Buffer.html): position, limit, capacity, remaining, and buffer state.
- [ByteBuffer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html): confirms absolute bulk put and overlap semantics remain present in modern Java.
- [Buffer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/Buffer.html): current buffer API and index rules.

---

**Key Takeaway:** Java 16 added absolute bulk `ByteBuffer.put(index, src, offset, length)`. When source and destination share memory, the outcome behaves as if source were snapshotted into a temporary area before writing, making overlapping copies safe without manually picking copy direction. Absolute put preserves `position` and `limit`; verify the destination region with byte snapshots and always calculate indices according to the exact view being used.
