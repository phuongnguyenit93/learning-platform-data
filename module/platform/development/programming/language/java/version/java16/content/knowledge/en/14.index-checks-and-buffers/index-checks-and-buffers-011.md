# Bulk Put on CharBuffer, ShortBuffer, and IntBuffer

Java 16 added an absolute bulk put overload to copy a slice of data directly from a source buffer to a destination buffer. This overload is available on `CharBuffer`, `ShortBuffer`, and `IntBuffer`:

```java
destination.put(index, source, offset, length);
```

The method writes `length` elements from `source`, starting at `offset`, into `destination` starting at `index`. Notably, **the position of neither buffer changes**. This is useful when writing into a specified region while preserving the sequential read/write state of both buffers.

This is the absolute buffer-to-buffer overload added in Java 16. Array-based bulk put overloads and relative put operations existed in earlier versions; do not confuse them with this new API.

## 1. What Is Bulk Put?

Bulk put is an operation that writes multiple elements in a single call. Instead of looping element by element:

```java
for (int i = 0; i < length; i++) {
    destination.put(destinationIndex + i, source.get(sourceOffset + i));
}
```

you can use a single call:

```java
destination.put(destinationIndex, source, sourceOffset, length);
```

Both approaches share the goal of copying a slice of elements. Bulk put validates parameters upfront and can be implemented more efficiently than a manual loop.

The buffers discussed are primitive typed buffers:

| Buffer | Element type | Corresponding array type |
|---|---|---|
| `CharBuffer` | `char` | `char[]` |
| `ShortBuffer` | `short` | `short[]` |
| `IntBuffer` | `int` | `int[]` |

Elements are copied in units of the buffer's element type. For example, `IntBuffer` copies `int` values; the method performs no byte-order conversion or character encoding.

## 2. New Signatures Since Java 16

The three methods share the same parameter shape:

```java
CharBuffer put(int index, CharBuffer src, int offset, int length)

ShortBuffer put(int index, ShortBuffer src, int offset, int length)

IntBuffer put(int index, IntBuffer src, int offset, int length)
```

Parameter meanings:

| Parameter | Meaning |
|---|---|
| `index` | Index in the destination buffer where the first element is written |
| `src` | Source buffer containing the data to copy |
| `offset` | Index in the source buffer of the first element to read |
| `length` | Number of elements to copy |

Example with `IntBuffer`:

```java
import java.nio.IntBuffer;

IntBuffer source = IntBuffer.wrap(new int[] {10, 20, 30, 40});
IntBuffer destination = IntBuffer.allocate(8);

destination.put(2, source, 1, 2);
```

The call copies two elements from index 1 of `source` to index 2 of `destination`:

- Reads `source.get(1)` and `source.get(2)`.
- Writes to `destination.put(2, ...)` and `destination.put(3, ...)`.
- Destination contents at indices 2 and 3 become 20 and 30.

There is no need to alter `position` of either `source` or `destination` to specify the copy region.

## 3. Both Buffers' Positions Are Preserved

This is the most important difference between the new overload and relative bulk put.

```java
import java.nio.CharBuffer;

CharBuffer source = CharBuffer.wrap(new char[] {'A', 'B', 'C', 'D'});
source.position(1);

CharBuffer destination = CharBuffer.allocate(8);
destination.position(2);

destination.put(1, source, 0, 3);

System.out.println(source.position());      // 1
System.out.println(destination.position()); // 2

System.out.println(destination.get(1)); // A
System.out.println(destination.get(2)); // B
System.out.println(destination.get(3)); // C
```

`source` has `position` 1, yet `offset` is 0, so reading begins at absolute index 0 of `source`. `destination` has `position` 2, yet `index` is 1, so data is written starting at absolute index 1 of `destination`.

After the call, the two positions remain 1 and 2, respectively. The `get(index)` calls in the example are also absolute gets and do not change `position`.

This allows updating a destination region independently of where the rest of the program is sequentially reading or writing.

## 4. Index and Offset Are Absolute Indices Within Each Buffer

`index` and `offset` are measured in each buffer's own index space, starting from 0 and bounded by its respective `limit`.

They are not:

- The buffer's current `position`.
- `arrayOffset()` of a backing array.
- The absolute index of a parent buffer if the current buffer is a slice.
- A byte offset in memory.

If a buffer was created via `slice()`, index 0 of the slice is the first element of the sliced region. The bulk put call uses indices relative to that slice.

Example:

```java
import java.nio.IntBuffer;

IntBuffer parent = IntBuffer.wrap(new int[] {10, 20, 30, 40, 50});
parent.position(1);
parent.limit(4);

IntBuffer sourceSlice = parent.slice();

IntBuffer destination = IntBuffer.allocate(6);
destination.put(1, sourceSlice, 0, 2);
```

`sourceSlice` sees the region containing values 20, 30, and 40. Index 0 of the slice corresponds to value 20 in the parent buffer. Thus, the call copies 20 and 30 into `destination` at indices 1 and 2.

Do not pass parent index 1 as `offset` for `sourceSlice` if the target is the first element of the slice.

## 5. Validity Conditions for index, offset, and length

Per the API contract, the required conditions are:

```text
index >= 0
index < destination.limit()

offset >= 0
offset < source.limit()

length >= 0
length <= destination.limit() - index
length <= source.limit() - offset
```

In other words, the destination must have enough space starting at `index` and the source must have enough elements starting at `offset`. Bounds are measured against `limit`, not `capacity`.

Example:

```java
import java.nio.IntBuffer;

IntBuffer source = IntBuffer.wrap(new int[] {1, 2, 3, 4, 5});
source.limit(4);

IntBuffer destination = IntBuffer.allocate(8);
destination.limit(6);

destination.put(2, source, 1, 3);
```

`source` allows reading indices 1, 2, and 3. `destination` allows writing indices 2, 3, and 4. Both regions fit within their respective limits.

Note that the API documentation requires `index` to be strictly less than destination's `limit` and `offset` to be strictly less than source's `limit`. Do not infer that merely because `length == 0`, `index` or `offset` may equal `limit`. Fully adhere to the documented preconditions for this overload.

## 6. Distinguishing limit and capacity

`capacity` is the maximum number of elements a buffer can contain. `limit` is the active boundary that read/write operations must respect.

Example:

```java
import java.nio.IntBuffer;

IntBuffer destination = IntBuffer.allocate(10);
destination.position(2);
destination.limit(6);

System.out.println(destination.capacity()); // 10
System.out.println(destination.limit());    // 6

destination.put(4, IntBuffer.wrap(new int[] {7, 8}), 0, 2);
```

The call writes to indices 4 and 5, which is valid because the region lies before `limit` 6. Positions 6 through 9 remain within `capacity` yet cannot be written by this operation while `limit` is 6.

If the destination region exceeds `limit`, the method throws `IndexOutOfBoundsException` even when `capacity` has sufficient space.

## 7. Example with CharBuffer

`CharBuffer` fits operations on character sequences or character data. For instance, you can copy a slice of characters from a source buffer to a specific location in a destination buffer:

```java
import java.nio.CharBuffer;

CharBuffer source = CharBuffer.wrap("Java NIO buffer");

CharBuffer destination = CharBuffer.allocate(24);
destination.put("Header: ");

destination.put(8, source, 5, 3);

System.out.println(destination.get(8));  // N
System.out.println(destination.get(9));  // I
System.out.println(destination.get(10)); // O
System.out.println(destination.position()); // 8
```

`source` holds `"Java NIO buffer"`. Offset 5 points to `N`; length 3 selects `N`, `I`, `O`. `destination` writes at index 8, overwriting the three positions starting there.

The call `destination.put("Header: ")` is a relative put, advancing `destination`'s position to 8. The subsequent absolute bulk put does not alter `position`, so `position` remains 8.

This example shows you can construct a prefix with relative put and then populate another region with absolute bulk put without manually saving and restoring `position`.

## 8. Example with ShortBuffer

`ShortBuffer` is typically used for 16-bit integer data. Bulk put can copy a sample slice from a source buffer into a destination region:

```java
import java.nio.ShortBuffer;

ShortBuffer source = ShortBuffer.wrap(
    new short[] {100, 200, 300, 400, 500}
);
source.position(2);
source.limit(5);

ShortBuffer destination = ShortBuffer.allocate(8);
destination.position(1);

destination.put(3, source, 1, 2);

System.out.println(destination.get(3)); // 200
System.out.println(destination.get(4)); // 300

System.out.println(source.position());      // 2
System.out.println(destination.position()); // 1
```

`offset` is 1, so the operation reads elements at source indices 1 and 2, regardless of `source`'s current position of 2. `destination` begins writing at index 3.

If you want to copy from the source's current position, pass `source.position()` explicitly as `offset`. The absolute overload does not automatically substitute `position` for `offset`.

## 9. Example with IntBuffer

`IntBuffer` suits 32-bit integer data, such as elements of a data block or computation results:

```java
import java.nio.IntBuffer;

IntBuffer source = IntBuffer.wrap(
    new int[] {10, 20, 30, 40, 50, 60}
);
source.position(2);
source.limit(5);

IntBuffer destination = IntBuffer.allocate(10);
destination.position(4);

destination.put(1, source, 0, 3);

System.out.println(destination.get(1)); // 10
System.out.println(destination.get(2)); // 20
System.out.println(destination.get(3)); // 30

System.out.println(source.position());      // 2
System.out.println(destination.position()); // 4
```

Even though `source` has position 2, `offset` 0 requests copying from the first element in the source region. The three values 10, 20, and 30 are written into destination indices 1, 2, and 3.

If data should be written at the destination's current position, relative put is more suitable. If data must be written at a specific index while keeping positions intact, use the absolute overload.

## 10. Comparing Absolute Bulk Put with Relative Bulk Put

The two buffer-to-buffer overloads serve different purposes:

| Characteristic | Relative `put(src)` | Absolute `put(index, src, offset, length)` |
|---|---|---|
| Source region | From `src.position()` to `src.limit()` | From `offset` to `offset + length` |
| Destination region | From `destination.position()` | From `index` |
| Destination position | Advances by elements written | Unchanged |
| Source position | Advances by elements read | Unchanged |
| Destination space check | `remaining()` | `limit() - index` |
| Insufficient destination space | `BufferOverflowException` | `IndexOutOfBoundsException` |
| Since | Original buffer API | Java 16 |

Relative put example:

```java
import java.nio.IntBuffer;

IntBuffer source = IntBuffer.wrap(new int[] {1, 2, 3});
IntBuffer destination = IntBuffer.allocate(5);

destination.position(1);
destination.put(source);

System.out.println(source.position());      // 3
System.out.println(destination.position()); // 4
```

Relative put consumes the remainder of `source` and advances both buffers' positions.

With relative `put(src)`, the contract requires that `source` is not the destination buffer itself; passing the same object throws `IllegalArgumentException`. Absolute bulk put has its own contract for index ranges and overlapping memory: when two buffers share backing memory, the result is defined as if source data were temporarily copied before writing.

With absolute bulk put:

```java
IntBuffer source = IntBuffer.wrap(new int[] {1, 2, 3});
IntBuffer destination = IntBuffer.allocate(5);

destination.put(1, source, 0, 3);

System.out.println(source.position());      // 0
System.out.println(destination.position()); // 0
```

The absolute call copies the specified region and keeps both positions unchanged.

## 11. Distinguishing Array Bulk Put from the New Buffer Overload

Typed buffers also provide bulk puts from arrays. Several absolute array overloads have existed since Java 13, for example:

```java
destination.put(index, sourceArray, offset, length);
```

This overload copies from an array into the buffer and keeps the destination buffer's position unchanged. It is not the new overload added in Java 16.

The new overload in Java 16 accepts a buffer of the same type:

```java
destination.put(index, sourceBuffer, offset, length);
```

Key differences:

| Source | Signature | Version |
|---|---|---|
| Array | `put(int index, char[] src, int offset, int length)` | Java 13 |
| CharBuffer | `put(int index, CharBuffer src, int offset, int length)` | Java 16 |
| Array | `put(int index, short[] src, int offset, int length)` | Java 13 |
| ShortBuffer | `put(int index, ShortBuffer src, int offset, int length)` | Java 16 |
| Array | `put(int index, int[] src, int offset, int length)` | Java 13 |
| IntBuffer | `put(int index, IntBuffer src, int offset, int length)` | Java 16 |

When the source is already a typed buffer, the new overload lets you copy directly from a region of the source buffer without extracting a backing array. This is also helpful for direct buffers or read-only source buffers where an array cannot be accessed normally.

## 12. Copying Between Buffers Sharing Memory

Two buffers can share backing storage, for instance one created via `duplicate()` or `slice()`. When source and destination regions overlap, the absolute bulk put contract specifies the result as if source elements were copied to an intermediate area before writing to destination.

Example:

```java
import java.nio.IntBuffer;
import java.util.Arrays;

int[] values = {10, 20, 30, 40, 50};

IntBuffer source = IntBuffer.wrap(values);
IntBuffer destination = source.duplicate();

destination.put(1, source, 0, 3);

System.out.println(Arrays.toString(values));
// [10, 10, 20, 30, 50]
```

If copying sequentially by reading and writing without a temporary area, overwriting elements could corrupt data read in later steps. Bulk put defines the result as if `source` were snapshotted before writing, so overlapping regions produce stable results per the contract.

Do not replace this operation with a simple forward loop when source and destination can share memory. If implementing a custom copy algorithm, you must handle overlapping regions properly.

## 13. Read-Only Destination and Read-Only Source

Bulk put is a write operation on the destination buffer. If the destination is read-only, the method throws `ReadOnlyBufferException`.

```java
import java.nio.IntBuffer;

IntBuffer source = IntBuffer.wrap(new int[] {1, 2, 3});
IntBuffer writable = IntBuffer.allocate(5);
IntBuffer readOnlyDestination = writable.asReadOnlyBuffer();

readOnlyDestination.put(0, source, 0, 2);
// ReadOnlyBufferException
```

A read-only source can still be read for copying. The read-only check applies to the destination buffer because that is where content is modified.

```java
IntBuffer readOnlySource =
    IntBuffer.wrap(new int[] {7, 8, 9}).asReadOnlyBuffer();

IntBuffer destination = IntBuffer.allocate(5);

destination.put(1, readOnlySource, 0, 3);
```

This example is valid: the source is only read, while the destination is writable.

## 14. Exceptions to Distinguish

The absolute buffer-to-buffer overload can throw:

| Exception | Cause |
|---|---|
| `IndexOutOfBoundsException` | `index`, `offset`, or `length` fails range conditions |
| `ReadOnlyBufferException` | Destination buffer does not permit writes |
| `NullPointerException` | Source reference is null |

Specifically, if the destination region lacks room from the given `index`, the absolute overload reports `IndexOutOfBoundsException` per its parameter contract. Do not confuse this with `BufferOverflowException` from relative put when `remaining()` is insufficient.

Example:

```java
import java.nio.IntBuffer;

IntBuffer source = IntBuffer.wrap(new int[] {1, 2, 3});
IntBuffer destination = IntBuffer.allocate(4);
destination.limit(3);

destination.put(2, source, 0, 2);
// IndexOutOfBoundsException: limit - index is only 1, while length is 2.
```

If using relative put with destination position 2 and remaining 1 while source has 3 elements left, the corresponding error would be `BufferOverflowException`.

## 15. Using Objects.checkFromIndexSize to Validate Regions Before Copying

When building wrapper APIs around buffers, you can validate destination and source regions before invoking bulk put. This is helpful if the same regions will be used across multiple processing steps.

```java
import java.nio.IntBuffer;
import java.util.Objects;

static void copy(
    IntBuffer destination,
    int destinationIndex,
    IntBuffer source,
    int sourceOffset,
    int length
) {
    Objects.checkFromIndexSize(
        destinationIndex, length, destination.limit()
    );

    Objects.checkFromIndexSize(
        sourceOffset, length, source.limit()
    );

    destination.put(destinationIndex, source, sourceOffset, length);
}
```

Note: range-checking helpers can accept an empty range starting right at `limit`. The Javadoc for the absolute bulk put overload explicitly states that `index` and `offset` must be less than `limit`. Therefore, if validating upfront with a helper, ensure your wrapper's contract does not relax the final operation's precondition, especially when `length` is 0.

If calling bulk put just once, repeating all checks via a helper is usually unnecessary; the method itself validates its parameters. Explicit pre-validation makes sense when a custom API needs to produce custom messages or validate multiple regions before mutating data.

## 16. When Should You Use Absolute Bulk Put?

Use the new overload when:

- You need to copy a specific slice from a source buffer to a specific location in a destination buffer.
- You want to preserve the `position` of both buffers.
- You are manipulating multiple independent data regions within the same buffer.
- The source is a typed buffer, including direct buffers or read-only buffers.
- You need to copy between buffers sharing memory and want to rely on the API's overlap semantics.

Use relative `put(src)` when:

- You want to consume the entire remaining portion of the source.
- You want both buffers' positions to advance automatically after copying.
- Your pipeline processes data sequentially by current position.

Use array bulk put when the source is an array and there is no need to wrap it as a buffer.

Do not pick an overload just because its name contains "bulk". Choose based on the data source, write target location, and position state expected by the rest of the program.

## 17. Common Mistakes

**Thinking offset is source.position.** `offset` is an explicitly passed absolute index. To start from the current position, pass `source.position()`.

**Thinking index is destination.position.** `index` is the absolute position of the first written element. Destination `position` plays no role in determining the write region.

**Expecting both positions to advance after the call.** The new overload preserves both source and destination positions. Only relative `put(src)` consumes remaining elements and advances positions.

**Using capacity to determine valid regions.** Indices are bounded by `limit`. Having a `capacity` larger than `limit` does not make regions past `limit` valid.

**Confusing IndexOutOfBoundsException with BufferOverflowException.** Absolute bulk put reports bounds errors via `IndexOutOfBoundsException`; relative put reports insufficient `remaining` via `BufferOverflowException`.

**Confusing array overloads with the new buffer overload.** Absolute array bulk put was added in Java 13; buffer-to-buffer absolute bulk put was added in Java 16.

**Writing a manual loop when two buffers might overlap.** A forward copy can overwrite unread source data. Bulk put defines the outcome as if the source region were temporarily copied first.

**Writing to a read-only destination.** A read-only source buffer can still be read; a read-only destination buffer throws `ReadOnlyBufferException`.

**Assuming bulk put is always faster in every case.** The API enables faster implementations than loops, yet actual performance depends on the implementation, buffer type, and workload. Measure when performance is a real requirement.

## 18. Key Takeaways

- Java 16 added `put(int index, XxxBuffer src, int offset, int length)` for `CharBuffer`, `ShortBuffer`, and `IntBuffer`.
- The method copies `length` elements from source `offset` to destination `index`.
- Positions of both buffers remain unchanged.
- `index` and `offset` are absolute indices per buffer, bounded by `limit`.
- Destination must have sufficient room from `index`; source must have sufficient elements from `offset`.
- Source and destination regions can share backing memory; the outcome is defined as if source were copied to a temporary region first.
- A read-only destination throws `ReadOnlyBufferException`; invalid range parameters throw `IndexOutOfBoundsException`.
- Relative `put(src)` has different semantics: it copies remaining elements and advances both buffers' positions.
- Absolute bulk put from arrays existed since Java 13; the buffer-to-buffer overload is a Java 16 addition.
- Do not assume the operation is always faster than a loop or has zero internal overhead.
- Choose the overload according to the data region to copy and the position state your application needs to preserve.

Absolute bulk put enables copying a typed buffer region without altering current read/write positions. Once you understand `index`, `offset`, `length`, `limit`, and the exceptions, you can apply the same pattern consistently across `CharBuffer`, `ShortBuffer`, and `IntBuffer` in modern Java code.

## References

- [Java SE 16 API – CharBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/CharBuffer.html)
- [Java SE 16 API – ShortBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ShortBuffer.html)
- [Java SE 16 API – IntBuffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/IntBuffer.html)
- [Java SE API – Buffer](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/Buffer.html)
