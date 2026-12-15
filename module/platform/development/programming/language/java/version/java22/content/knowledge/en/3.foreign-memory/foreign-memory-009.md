# Slicing, Copying, Filling Data, and Converting Between MemorySegment, Arrays, and ByteBuffer

The Foreign Function & Memory API (FFM API) provides controlled ways to work with memory both inside and outside the Java heap. The central component is @@BT@@MemorySegment@@BT@@: an object describing a contiguous memory region with size bounds, lifetime, and access permissions.

In Java 22, the FFM API was finalized under JEP 454 and resides in package @@BT@@java.lang.foreign@@BT@@. This article focuses on common data-processing operations: slicing, copying, filling values, and exchanging data with primitive arrays or @@BT@@ByteBuffer@@BT@@. The examples use the standard API stabilized since Java 22.

## 1. Distinguishing Views and Copies

Before choosing a method, determine whether the operation creates an independent data region or merely creates another view over the same memory.

| Operation | Typical method | Memory region | Copies bytes? |
|---|---|---|---|
| Create a slice | @@BT@@asSlice(...)@@BT@@ | Shares the original segment's memory | No |
| Wrap a primitive array | @@BT@@MemorySegment.ofArray(array)@@BT@@ | Shares the array's memory | No |
| Wrap a @@BT@@ByteBuffer@@BT@@ | @@BT@@MemorySegment.ofBuffer(buffer)@@BT@@ | Shares the buffer's memory | No |
| Create a @@BT@@ByteBuffer@@BT@@ from a segment | @@BT@@segment.asByteBuffer()@@BT@@ | Shares the segment's memory | No |
| Copy | @@BT@@MemorySegment.copy(...)@@BT@@, @@BT@@copyFrom(...)@@BT@@ | Writes data to destination region | Yes |
| Create a new array | @@BT@@segment.toArray(layout)@@BT@@ | Independent array | Yes |
| Fill bytes | @@BT@@segment.fill(value)@@BT@@ | Modifies the current segment itself | Does not create a copy |

A *view* allows multiple objects to access the same data region. Therefore, writing through a view is visible from the original object. A *copy* operation creates data in a destination region; modifying the source afterward does not automatically update the copy.

Distinguishing these two types of operations helps avoid unnecessary copying and prevents mistaking a view for an independent copy.

## 2. Slicing a MemorySegment with asSlice

@@BT@@asSlice(offset, size)@@BT@@ creates a new @@BT@@MemorySegment@@BT@@ describing a portion of the original memory. Both @@BT@@offset@@BT@@ and @@BT@@size@@BT@@ are measured in bytes.

For example, splitting a 64-byte memory region into a 16-byte header and a 48-byte payload:

@@BT@@@@BT@@@@BT@@java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment packet = arena.allocate(64, ValueLayout.JAVA_INT.byteAlignment());

    MemorySegment header = packet.asSlice(0, 16, ValueLayout.JAVA_INT.byteAlignment());
    MemorySegment payload = packet.asSlice(16, 48, ValueLayout.JAVA_INT.byteAlignment());

    header.set(ValueLayout.JAVA_INT, 0, 0x5041434B);
    payload.fill((byte) 0);
}
@@BT@@@@BT@@@@BT@@

@@BT@@header@@BT@@ and @@BT@@payload@@BT@@ share memory with @@BT@@packet@@BT@@. Writing to a slice also modifies the corresponding memory in the original segment. @@BT@@asSlice@@BT@@ does not allocate a new data memory region and does not copy content.

A slice has tighter bounds than the original segment:

- Only bytes within the slice's range can be accessed. Out-of-bounds accesses are rejected.
- A slice inherits the scope and lifetime of the original segment. When the @@BT@@Arena@@BT@@ managing the memory is closed, the slice also becomes inaccessible.
- If the original segment is read-only, the slice is also read-only.
- The @@BT@@asSlice(offset, size)@@BT@@ overload is equivalent to setting the slice's alignment to 1 byte. When reading or writing values with larger alignment requirements, use @@BT@@asSlice(offset, size, byteAlignment)@@BT@@ or @@BT@@asSlice(offset, layout)@@BT@@ and ensure the offset is appropriate.
- Read/write operations must still satisfy the alignment requirements of the @@BT@@ValueLayout@@BT@@.

In addition to passing offset and size, you can use @@BT@@asSlice(offset)@@BT@@ to get the remainder from the offset to the end of the segment, or @@BT@@asSlice(offset, layout)@@BT@@ to create a slice sized and aligned according to a @@BT@@MemoryLayout@@BT@@.

For example, when working with an array of @@BT@@int@@BT@@ elements, the offset must be converted from element index to bytes:

@@BT@@@@BT@@@@BT@@java
long intSize = ValueLayout.JAVA_INT.byteSize();
MemorySegment thirdAndFourth = segment.asSlice(
    2 * intSize, 2 * intSize, ValueLayout.JAVA_INT.byteAlignment()
);
@@BT@@@@BT@@@@BT@@

Here the slice starts at byte 8 and is 8 bytes long if @@BT@@JAVA_INT@@BT@@ is 4 bytes in size. @@BT@@asSlice@@BT@@ takes an offset in bytes, not an element index.

## 3. Copying Data Between MemorySegments

@@BT@@MemorySegment.copy(...)@@BT@@ is a static method used to copy data between two segments. The simplest overload accepts offsets and a byte count:

@@BT@@@@BT@@@@BT@@java
MemorySegment.copy(
    source, sourceOffset,
    destination, destinationOffset,
    byteCount
);
@@BT@@@@BT@@@@BT@@

The method copies the exact bytes from the source region to the destination region. It does not interpret the data as @@BT@@int@@BT@@, @@BT@@long@@BT@@, or another element type. This is the right choice when you need to copy a block of bytes verbatim.

If the destination is a segment meant to receive the entire contents of the source segment starting at offset 0, you can use @@BT@@destination.copyFrom(source)@@BT@@. The destination segment must be large enough; data is written from the start of the destination segment.

### Copying by Element and Byte Order

When data consists of typed elements, overloads taking @@BT@@ValueLayout@@BT@@ describe how to interpret the source and destination data:

@@BT@@@@BT@@@@BT@@java
MemorySegment.copy(
    source, ValueLayout.JAVA_INT, 0,
    destination, ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN), 0,
    elementCount
);
@@BT@@@@BT@@@@BT@@

Both layouts must have the same element size. If their byte orders differ, the API swaps bytes accordingly for each element during the copy. This differs from the overload taking only a byte count: the raw-byte overload preserves the byte sequence verbatim without converting numeric representations.

When copying between overlapping memory segments, the API behaves as if the source region were copied to a temporary area first before writing to the destination. Nevertheless, you must ensure the offsets and byte counts are within the bounds of both segments, both segments are alive and accessible from the current thread, and the destination segment is not read-only.

## 4. Filling Data with fill

@@BT@@fill(byte value)@@BT@@ writes the same byte value to every position in the segment:

@@BT@@@@BT@@@@BT@@java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment buffer = arena.allocate(32);

    buffer.fill((byte) 0);       // Set all bytes to 0.
    buffer.asSlice(8, 8).fill((byte) 0x7F);
}
@@BT@@@@BT@@@@BT@@

After the operations above:

- The first 8 bytes have value 0.
- The next 8 bytes have value @@BT@@0x7F@@BT@@.
- The last 16 bytes have value 0.

@@BT@@fill@@BT@@ repeats a byte pattern across the entire memory region; it does not fill a typed value into each element. For example, @@BT@@fill((byte) 1)@@BT@@ sets every byte to 1; it does not mean every @@BT@@int@@BT@@ in the region takes the numeric value 1.

This method is useful for zero-initializing memory, setting a test byte pattern, or resetting memory to a deterministic state before reuse. You cannot call @@BT@@fill@@BT@@ on a read-only segment. The segment must also be alive and the calling thread must have access permission.

## 5. Converting Between MemorySegment and Primitive Arrays

The FFM API supports two ways to exchange data with arrays: creating a view that shares memory or copying data.

### Creating a Heap Segment Sharing an Array

@@BT@@MemorySegment.ofArray(array)@@BT@@ creates a heap segment backed by the exact primitive array passed in. No data copy occurs:

@@BT@@@@BT@@@@BT@@java
int[] values = {10, 20, 30, 40};

MemorySegment view = MemorySegment.ofArray(values);
view.set(ValueLayout.JAVA_INT, ValueLayout.JAVA_INT.byteSize(), 99);

System.out.println(values[1]); // 99
@@BT@@@@BT@@@@BT@@

Changes through @@BT@@view@@BT@@ are visible in the @@BT@@values@@BT@@ array because both access the same data region. Conversely, modifying @@BT@@values[1]@@BT@@ makes the new value visible when reading through the segment.

@@BT@@ofArray@@BT@@ overloads are available for @@BT@@byte[]@@BT@@, @@BT@@char[]@@BT@@, @@BT@@short[]@@BT@@, @@BT@@int[]@@BT@@, @@BT@@float[]@@BT@@, @@BT@@long[]@@BT@@, and @@BT@@double[]@@BT@@. These are heap segments; the data remains in the Java heap and is managed by the array's lifetime.

### Copying from an Array to a Segment and Vice Versa

When independent data in native memory is needed, allocate a segment with @@BT@@Arena@@BT@@ and use @@BT@@MemorySegment.copy@@BT@@:

@@BT@@@@BT@@@@BT@@java
int[] source = {10, 20, 30, 40};

try (Arena arena = Arena.ofConfined()) {
    long byteSize = (long) source.length * ValueLayout.JAVA_INT.byteSize();

    MemorySegment nativeData = arena.allocate(
        byteSize,
        ValueLayout.JAVA_INT.byteAlignment()
    );

    // Copy the entire array into the native segment.
    MemorySegment.copy(
        source, 0,
        nativeData, ValueLayout.JAVA_INT, 0,
        source.length
    );

    // Modify the data copy in native memory.
    nativeData.set(ValueLayout.JAVA_INT, 0, 99);

    // Create a new Java array from the segment.
    int[] result = nativeData.toArray(ValueLayout.JAVA_INT);
    System.out.println(result[0]); // 99
    System.out.println(source[0]); // 10
}
@@BT@@@@BT@@@@BT@@

@@BT@@MemorySegment.copy(array, ...)@@BT@@ accepts a starting array index, destination element layout, destination byte offset, and element count. In the reverse direction, there is an overload @@BT@@MemorySegment.copy(segment, layout, offset, array, index, count)@@BT@@ to copy a portion of a segment into an existing array.

@@BT@@toArray(layout)@@BT@@ is a convenient way to create a new array from an entire segment. The segment size must fit the layout's element size; for instance, a segment for @@BT@@int[]@@BT@@ must have a byte count divisible by the size of @@BT@@JAVA_INT@@BT@@.

The copy overloads between arrays and segments support @@BT@@byte[]@@BT@@, @@BT@@char[]@@BT@@, @@BT@@short[]@@BT@@, @@BT@@int[]@@BT@@, @@BT@@float[]@@BT@@, @@BT@@long[]@@BT@@, and @@BT@@double[]@@BT@@. The array element type must match the layout's carrier type. If the layout's byte order differs from native order, the API can swap bytes element by element during conversion.

## 6. Converting Between MemorySegment and ByteBuffer

@@BT@@ByteBuffer@@BT@@ remains common in Java NIO. The FFM API provides two methods to bridge the two memory models without copying data.

### Creating a ByteBuffer View from a MemorySegment

Call @@BT@@segment.asByteBuffer()@@BT@@ to obtain a @@BT@@ByteBuffer@@BT@@ view over the same memory:

@@BT@@@@BT@@@@BT@@java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(16, ValueLayout.JAVA_INT.byteAlignment());

    ByteBuffer buffer = segment.asByteBuffer()
                               .order(ByteOrder.nativeOrder());

    buffer.putInt(0x12345678);

    int value = segment.get(
        ValueLayout.JAVA_INT.withOrder(ByteOrder.nativeOrder()),
        0
    );

    System.out.println(Integer.toHexString(value)); // 12345678
}
@@BT@@@@BT@@@@BT@@

Writing through @@BT@@buffer@@BT@@ modifies the memory described by @@BT@@segment@@BT@@. There is no intermediate byte copy.

Some characteristics to keep in mind:

- The new @@BT@@ByteBuffer@@BT@@ has @@BT@@position@@BT@@ equal to 0, while @@BT@@capacity@@BT@@ and @@BT@@limit@@BT@@ equal the segment size.
- If the segment is a native segment, the returned buffer is a direct buffer.
- If the segment is read-only, the buffer is also read-only.
- The default byte order of the buffer is @@BT@@BIG_ENDIAN@@BT@@. Set @@BT@@order(...)@@BT@@ explicitly if the data requires native order or another byte order.
- The buffer's lifetime and thread restrictions are tied to the source segment. If the segment belongs to a closed arena, the buffer view also becomes inaccessible.
- @@BT@@ByteBuffer@@BT@@ has an @@BT@@int@@BT@@ capacity, so a buffer cannot be created from a segment larger than @@BT@@Integer.MAX_VALUE@@BT@@ bytes. Certain heap segments, such as segments backed by @@BT@@int[]@@BT@@, also cannot be converted directly into a @@BT@@ByteBuffer@@BT@@.

### Creating a MemorySegment View from a ByteBuffer

Call @@BT@@MemorySegment.ofBuffer(buffer)@@BT@@ to create a segment sharing the buffer's memory:

@@BT@@@@BT@@@@BT@@java
ByteBuffer buffer = ByteBuffer.allocateDirect(32);
buffer.position(8);
buffer.limit(24);

MemorySegment remaining = MemorySegment.ofBuffer(buffer);

System.out.println(remaining.byteSize()); // 16
@@BT@@@@BT@@@@BT@@

The segment covers only the data from the current @@BT@@position@@BT@@ (inclusive) to @@BT@@limit@@BT@@ (exclusive). Thus, in the example, the segment is 16 bytes long. A direct buffer yields a native segment; a heap buffer yields a heap segment. If the buffer is read-only, the resulting segment is also read-only.

If the buffer was created from @@BT@@MemorySegment.asByteBuffer()@@BT@@, the segment converted back via @@BT@@ofBuffer@@BT@@ retains the same scope as the original segment. For other buffers, the segment's automatic scope keeps the buffer reachable while the segment is in use.

Treat these as two views of the same memory. Data updates through @@BT@@ByteBuffer@@BT@@ can be read through @@BT@@MemorySegment@@BT@@ and vice versa. Changes to the buffer's @@BT@@position@@BT@@ and @@BT@@limit@@BT@@ define the range at segment creation time; they do not turn this operation into a copy.

## 7. Combining Operations in a Workflow

The following example copies data from an array into native memory, creates a slice to process a sub-region, fills that region with zero bytes, and transfers the result back to a Java array:

@@BT@@@@BT@@@@BT@@java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class SegmentTransform {

    public static int[] transform(int[] input) {
        int[] result = new int[input.length];
        if (input.length == 0) {
            return result;
        }

        try (Arena arena = Arena.ofConfined()) {
            long intSize = ValueLayout.JAVA_INT.byteSize();
            long byteSize = input.length * intSize;

            MemorySegment data = arena.allocate(
                byteSize,
                ValueLayout.JAVA_INT.byteAlignment()
            );

            MemorySegment.copy(
                input, 0,
                data, ValueLayout.JAVA_INT, 0,
                input.length
            );

            if (input.length >= 3) {
                // Skip the first element and take the rest.
                MemorySegment tail = data.asSlice(intSize);

                // Set the first 2 elements of tail to 0.
                long clearBytes = 2 * intSize;
                tail.asSlice(0, clearBytes).fill((byte) 0);
            }

            MemorySegment.copy(
                data, ValueLayout.JAVA_INT, 0,
                result, 0, result.length
            );
        }

        return result;
    }
}
@@BT@@@@BT@@@@BT@@

This workflow illustrates the following points:

1. @@BT@@Arena@@BT@@ allocates native memory and defines the memory's lifetime.
2. @@BT@@MemorySegment.copy@@BT@@ transfers elements from the array into the segment.
3. @@BT@@asSlice@@BT@@ creates a view restricted to a portion of the segment.
4. @@BT@@fill@@BT@@ modifies bytes in the sub-region.
5. @@BT@@MemorySegment.copy@@BT@@ copies the result back into a Java array before the arena closes.

If @@BT@@input@@BT@@ has at least three elements, the two elements at indices 1 and 2 will be set to 0. The remaining elements stay unchanged. The input array itself is not modified because the data was copied into a native segment.

## 8. Constraints to Verify

All of the operations above perform safety checks, yet the program must still supply valid ranges and layouts:

- **Bounds:** slice offsets and sizes must fall within @@BT@@byteSize()@@BT@@ of the segment. Offsets in @@BT@@MemorySegment@@BT@@ are measured in bytes; array indices are measured in elements.
- **Alignment:** accesses using @@BT@@ValueLayout@@BT@@ must satisfy the layout's alignment. When data is packed unaligned, consider corresponding layouts such as @@BT@@ValueLayout.JAVA_INT_UNALIGNED@@BT@@.
- **Byte order:** element-based copy overloads can convert byte order when source and destination layouts differ. Raw-byte copy overloads preserve bytes verbatim. @@BT@@ByteBuffer@@BT@@ defaults to @@BT@@BIG_ENDIAN@@BT@@, whereas @@BT@@ValueLayout.JAVA_INT@@BT@@ uses native order.
- **Read-only:** you cannot write through a read-only segment, call @@BT@@fill@@BT@@ on a read-only segment, or use it as a copy destination.
- **Lifetime:** native segments and their views may be used only while the scope is alive. Do not return a slice or buffer view outside a @@BT@@try (Arena ...)@@BT@@ block if the arena will close before the recipient finishes using it.
- **Thread access:** native segments using @@BT@@Arena.ofConfined()@@BT@@ are restricted to the thread owning the arena. If multi-threaded access is needed, consider @@BT@@Arena.ofShared()@@BT@@ and still synchronize when threads read/write the data region concurrently.
- **ByteBuffer size:** @@BT@@asByteBuffer()@@BT@@ does not support segments larger than @@BT@@Integer.MAX_VALUE@@BT@@ or segments that cannot be represented as a @@BT@@ByteBuffer@@BT@@.

## 9. Choosing the Right Operation

| Goal | API to use | Notes |
|---|---|---|
| Access part of a segment without copying | @@BT@@asSlice(offset, size)@@BT@@ | Offset and size are in bytes |
| Copy a block of bytes | @@BT@@MemorySegment.copy(src, srcOffset, dst, dstOffset, bytes)@@BT@@ | Preserves bytes verbatim |
| Copy data by element | @@BT@@MemorySegment.copy(...)@@BT@@ with two @@BT@@ValueLayout@@BT@@s | Can swap bytes according to byte order |
| Set an entire memory region to a byte pattern | @@BT@@fill(byte)@@BT@@ | Repeats the byte across the entire segment |
| Create a view from a primitive array | @@BT@@MemorySegment.ofArray(array)@@BT@@ | Shares memory with the array |
| Create a new array from a segment | @@BT@@toArray(layout)@@BT@@ | Copies all data |
| Copy array to segment or segment to array | @@BT@@MemorySegment.copy(...)@@BT@@ overloads taking an array | Distinguish array index from byte offset |
| Create a ByteBuffer view from a segment | @@BT@@asByteBuffer()@@BT@@ | Shares memory, subject to ByteBuffer size limits |
| Create a segment view from a ByteBuffer | @@BT@@MemorySegment.ofBuffer(buffer)@@BT@@ | Covers only the region from position to limit |

## Conclusion

@@BT@@MemorySegment@@BT@@ provides clear operations for both views and copies. Use @@BT@@asSlice@@BT@@, @@BT@@ofArray@@BT@@, and @@BT@@ByteBuffer@@BT@@ conversion methods when you need to share the same memory region. Use @@BT@@MemorySegment.copy@@BT@@ or @@BT@@toArray@@BT@@ when you need independent data. Use @@BT@@fill@@BT@@ when you want to write a byte pattern over an entire region or slice.

When working with these APIs, always verify byte offsets, sizes, alignment, byte order, write permissions, and segment lifetimes. Those principles help you use the FFM API safely and effectively in modern Java applications.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [Java SE 22 API — MemorySegment](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [Java SE 22 API — Arena](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Arena.html)
- [Java SE 22 API — ByteBuffer](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java SE 26 API — MemorySegment](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/MemorySegment.html)
